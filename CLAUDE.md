# kcs-members — KCS Members site

Members site for the Kyiv Cinema Society at https://members.kyivcinemasociety.org.
The main site and ticket sales stay on Squarespace (kyivcinemasociety.org, store page "Reserve Seat").
This project never handles payments.

## Layout
- `infra/template.yml` — one CloudFormation stack `kcs-members` (us-east-1): S3 site bucket + CloudFront (OAC),
  DynamoDB table `kcs-members`, Cognito user pool (Essentials tier, passwordless email one-time code),
  SES domain identity for kyivcinemasociety.org, Lambda `kcs-members-api` (Python 3.12) behind an HTTP API
  with a Cognito JWT authorizer (`GET /public/*` anonymous, everything else needs the id token).
- `backend/` — `lambda_function.py` (router) + `kcs/` package. Tests: `python3 -m unittest discover -s backend/tests`.
- `web/` — static SPA, no build step (path routes). `config.json` is written by the deploy; never commit one.
- `config/admin_email_hashes.txt` — sha256 of lowercase bootstrap admin emails (Chad's gmail and graciafilms addresses). Extra admins live in DynamoDB (`ADMIN#<email>`).

## Deploy
- `.github/workflows/deploy.yml` on push to `main` (or manual run). Assumes `arn:aws:iam::271378210266:role/kcs-members-deploy`
  (OIDC, trust limited to `repo:chadgracia/kcs-members:ref:refs/heads/main`; policy = `infra/deploy-role-policy.json`).
- Each run: ensures the ACM cert, checks SES verification, deploys the stack (custom domain alias only once the cert is
  ISSUED; email OTP only once SES is verified), uploads Lambda code, syncs `web/`, invalidates CloudFront, and prints the
  DNS records in the job summary.
- Fresh after a deploy (2026-12-24): index.html, app.js and styles.css are `no-cache`, and index.html asks for `app.js?v=<build>` /
  `styles.css?v=<build>` (added by the deploy's Site step, never in the repo). An ordinary refresh is enough.

## Films data (Stage 2a)
- `data/screenings.csv` = source of truth for screenings (one row per film per screening; optional `reserve_url`
  column overrides the default https://www.kyivcinemasociety.org/reserve). Its rating/year/runtime/director are fallback.
- `scripts/enrich_letterboxd.py` (workflow `enrich.yml`, Mondays 03:17 UTC + manual) scrapes letterboxd.com/film/{slug}/
  into `data/films.json` (a failed film keeps its previous entry), commits only if changed, then dispatches deploy.
  The sandbox cannot reach letterboxd.com; it works from GitHub runners (61/61 on first run).
- `data/film_text.json` {slug: {tagline?, synopsis?}} = Chad's own wording, applied last by build_catalog (`apply_film_text`),
  so the weekly Letterboxd enrichment never overwrites it; "" hides the field. In the Mood for Love fixed 2026-12-10 (TMDB
  tagline was lurid; its synopsis claimed the pair "agree to keep their bond platonic", which the film leaves ambiguous).
- Deploy runs `scripts/build_catalog.py --bucket ...`: merges CSV + films.json into `web/catalog.json` (generated,
  gitignored) and copies posters to `s3://<site bucket>/media/posters/<slug>-<hash>.jpg` (never hotlinked).
- Frontend uses path routes (`/archive`, `/film/{slug}`, `/tag/{type}/{slug}`, `/tags`); CloudFront's 403/404 ->
  /index.html mapping serves deep links, so every asset path in index.html must be absolute. Upcoming = date >= today
  in Europe/Kyiv. Tag types: director, writer, cinematography, composer, editor, producer, actor (top 8), genre,
  country, language, studio, decade.
- Tests: `python3 -m unittest discover -s scripts/tests` (parser test needs beautifulsoup4, else skipped).

## Auth
- API routes: one authorized route PER METHOD (GET/POST/PUT/DELETE /{proxy+}), never `ANY`: an ANY route with the JWT
  authorizer also catches the browser's CORS preflight and answers 401, so every signed-in call fails in the browser
  (the 2026-11-29 "sign-in loop"). Guarded by `backend/tests/test_infra.py` and the deploy's live preflight check.
- If `/me` fails for any reason other than 401, the app keeps the session and shows "couldn't load your account";
  only a 401 signs the member out.
- Session safety (2026-12-04 fix): the token refresh is single-flight; a network failure while refreshing NEVER signs out
  (before, `api()` then sent the request without a token, got 401 and `signOut()` revoked the 365-day refresh token).
  `api()` never calls the API without the token while a session exists; on a 401 it refreshes once and retries. Only
  Cognito answering NotAuthorizedException to the refresh ends a session, locally (`auth.forget()`); RevokeToken is sent
  only by the explicit Sign out. (A code on a NEW device / browser / in-app browser is expected: storage is per browser.)
- "Continue with Google" (2026-12-04; Apple dropped): Cognito federation through the domain
  `kyivcinemasociety.auth.us-east-1.amazoncognito.com` (UserPoolDomain in infra/template.yml). Admin -> Sign-in
  (`GET/POST /admin/google {clientId, clientSecret}`): write-only, saved to Secrets Manager `kcs-members/google-oauth`
  and applied at once: Cognito IdP "Google" (scopes openid email profile; maps ONLY custom:google_email / custom:google_verified, see below) + a separate
  PUBLIC app client `kcs-members-web-google` (code flow + PKCE, callback https://members.kyivcinemasociety.org/auth/callback,
  1 h tokens, 365-day refresh), created by the API Lambda, id stored in CONFIG/AUTH (CloudFormation never touches it).
  `GET /public/auth` = {google, clientId, domain, redirectUri}. Frontend: `auth.google(next)` -> /oauth2/authorize
  (identity_provider=Google) -> /auth/callback -> /oauth2/token -> same session storage as email sign-in (records which
  client issued it, so refresh / revoke use that client). Buttons on /signin (above the email form), the signed-out
  ticket box and RSVP box.
- Same account, always: Cognito pre-sign-up trigger Lambda `kcs-members-auth-trigger` (`backend/auth_trigger.py`, code
  uploaded by the deploy). On a first Google sign-in with a VERIFIED email it links Google (AdminLinkProviderForUser) to the
  member's own email user, creating a confirmed one first if none exists (so email-code and Google are one account; same
  sub = same tickets/credits/badges), then stops with "LINKED"; /auth/callback restarts Google once and lands signed in.
  Unverified Google email -> refused ("use your email"). Google setup values for Chad are on the Admin -> Sign-in page.
- Trigger fixes (2026-12-03, Chad's first try failed): Cognito passes the username LOWERCASED ("google_<id>") but
  AdminLinkProviderForUser needs the configured provider name "Google" (`PROVIDERS` map). Account match = the site's member
  records first (sign-in or admin-linked email, GSI1 `EMAIL#`; trigger has dynamodb:Query + env TABLE_NAME), then Cognito
  emails; both Gmail-normalised (`email_key`: case, dots, +suffix ignored; also used by `store.member_by_email`). A user
  the trigger created is deleted if the link fails. Workflow `ops-google-diag.yml` = masked trigger/API logs + user summary.
- Sign-in LOOP fix (2026-12-03, 2nd try): (1) the API's JWT authorizer listed only the email app client, so every Google
  token got 401 -> loop. Template parameter `GoogleClientId` (deploy reads CONFIG/AUTH googleClientId) adds it to the
  Audience; a NEW Google client (first save in Admin -> Sign-in) needs one deploy before it works. (2) Google's mapping onto
  `email` overwrote the linked member's sign-in email with their Gmail on every Google sign-in: mapping is now
  `custom:google_email` / `custom:google_verified` only (`GOOGLE_ATTR_MAPPING`, `ensure_google_attrs`); the trigger reads
  those (falls back to `email`). ops-google-diag `repair=1` re-applies the mapping and restores linked users' Cognito email
  from their member profile. (3) Callback loop guard: max 2 automatic restarts in 5 min (`kcs.gauto`), and a Google
  sign-in the site refuses shows an error instead of bouncing to /signin.
- Deploy step "Sign-in configuration" (`scripts/ops/check_auth_config.py`, live AWS, fails the deploy): every pool provider
  survives the trigger's lowercase round trip (`PROVIDERS`), the deployed trigger code = backend/auth_trigger.py and has
  TABLE_NAME, the pre-sign-up trigger is attached, EVERY pool app client is an audience of the API's JWT authorizer, the
  Google mapping never targets `email` / `email_verified` and has custom:google_email / custom:google_verified, and the
  Google client offers Google with <site>/auth/callback. Pure checks unit-tested in scripts/tests/test_check_auth_config.py.
  Confirmed working end to end by Chad 2026-12-03 18:08 Kyiv.
- `scripts/ops/diagnose_auth.py` (workflow `diagnose.yml`, manual): pool/client settings, user statuses (no addresses),
  API errors, and an end-to-end + real-browser check with a throwaway user that is deleted afterwards.
- Sign-in page: SignUp (no password) -> new user gets a confirmation code; existing user -> InitiateAuth USER_AUTH
  with EMAIL_OTP. One code box either way. Refresh token 365 days, stored in localStorage; id token refreshed silently.
- Cognito email OTP requires SES (DEVELOPER sending). SES must be out of the sandbox to email arbitrary members.

## Data model (single table; see `backend/kcs/store.py` docstring)
- credit.source = ticket | honor | qr | admin | manual. Reserved prefixes for later: VOTE#, INTERMISSION#, COMMENT#. DISCUSS# = film discussion board.
- Screening id (sid) = `<date>_<letterboxd slug>`; screenings come only from `data/screenings.csv`. Deploy copies
  `web/catalog.json` into the Lambda zip (`backend/catalog.json`, gitignored) so the API can validate sids.

## Member hub + credits (Stage 2b)
- `/` = member hub when signed in (badge + progress, next screening, "My screenings", recently screened), else
  calendar + archive with a sign-in prompt. `/calendar` = full upcoming list.
- "I was there" (`POST /me/claims {screeningId, attended}`): past screenings only (date < today Europe/Kyiv), one per
  screening, refused if a ticket credit already covers it. A ticket credit imported later deletes the honor claim.
- Request credit (2026-11-29): only members with an imported ticket purchase on record (`store.has_ticket_history`, any
  ticket credit) get the instant honor credit. Others get `result: "pending"`: `MEMBER#<sub>/CLAIMREQ#<sid>` (GSI1
  `CLAIMREQS`), NOT a credit, so no voting threshold, badges, recap, films seen or rating until approved. Admin tab
  "Pending credits" (`GET/POST /admin/claims {action: approve|reject, items}`; batch approve); approve = honor credit.
  A ticket import or admin-granted attendance for that screening clears the request. `/me` credits.pendingClaims +
  ticketHistory; film page shows "Request credit" / "Pending approval" (Очікує підтвердження) + Cancel request.
  Existing honor credits from before the rule were kept. Tests patch has_ticket_history=True except test_request_credit.
- Orders import (admin "Ticket import" tab): Squarespace orders CSV parsed server-side (`kcs/orders.py`). Product key =
  `sku:<sku>` or `name:<name | variant>`; admin maps each key to a sid or "-" (ignore) once (`PRODUCTMAP`). Line id =
  Order ID + index within the order; `ORDERLINE#` marker makes re-uploads idempotent. Refunded/void/cancelled lines are
  skipped; unmapped lines are not marked, so they import after mapping. One credit per ticket (n = quantity).
  Unregistered emails -> `PENDING#<email>`, moved to the member on first `/me` (profile creation).
- Real export quirks (`kcs/orders.py`): 2nd+ line items repeat the Order ID with EMPTY Email / Financial Status /
  Cancelled at -> forward-filled from the order's first row (refunded or cancelled = skipped). Product key =
  `name:<Lineitem name>` (whitespace collapsed, curly quotes straightened, lowercased), NEVER the SKU: Squarespace reused
  SKUs across renamed products (SQ0440235 = Do the Right Thing AND High Noon).
- Seed mapping `data/product_map.csv` (lineitem_name,screening_date | IGNORE; bundled as `product_map.csv`): a date with one
  screening -> that sid; several (LOTR 2025-11-29) -> `date:<d>` = a credit for every screening that day. Mappings saved in
  the admin tab (`PRODUCTMAP`) override the seed. Tickets for upcoming screenings are stored but count (credits, attended,
  achievements) only once the date passes (`store.counts_now`).
- Import is CHUNKED (2026-11-29: the real 1,525-line file did ~5 DynamoDB calls per line in one request, hit the 29 s
  Lambda/API Gateway limit -> http_503 after 1,125 lines). `POST /admin/orders/import {csv, start}` processes blocks of
  100 lines (one BatchGetItem for markers, member lookups cached per email, batched writes) until a 12 s budget, then
  returns `next`; the browser loops with a progress line. Credits/pending are flushed before their ORDERLINE markers, so an
  interrupted run only ever leaves credits without markers, which a re-import rewrites under the same key (idempotent).
  Workflow `ops-import.yml` (manual) prints long/timed-out invocations and table counts (no addresses).
- Badge = highest tier with min <= total credits (`CONFIG/BADGES`, defaults 1/5/10/25/50, EN + UK names).
- Admin tabs: Ticket import, Members (detail, manual +/- credits, delete a credit), Badges, Admins.
- Tests: `backend/tests/test_api.py` runs the real handler against moto DynamoDB + S3 (`pip install "moto[dynamodb,s3]" boto3`).
- Test clock (2026-12-06): `test_api.py` setUp travels the WHOLE clock (time.time, datetime.now, every now_kyiv) to
  TODAY 12:00 Kyiv with `time-machine` (deploy.yml installs it). Never compare fixed fixture dates to the real clock: the
  nightly deploy failed on 2026-12-06 when a poll closing "2026-12-05" became past (KeyError 'id').

## Stage 2c: credits, achievements, photos
- Credits = ONE per member per screening (`store.credit_total`: distinct screening ids across ticket/honor/qr) + manual n.
  Totals are computed on read, so older multi-ticket credits are already counted once. New ticket credits store n=1
  and keep the quantity as `tickets`.
- `data/screenings.csv` columns `venue` and `event` (`countryside` = Zubyria Theater, Litochki; `intermission`;
  `special`). Zubyria (confirmed by Chad): 2025-05-24 Cinema Paradiso (Spring Picnic, moved from 2025-04-12),
  2025-09-06 Ghostbusters, 2025-09-13 The Russian Woodpecker (birthday screening), 2025-11-01 Casablanca,
  2025-12-25 It's a Wonderful Life, 2026-04-25 The Blues Brothers, 2026-07-18 Coco (Spicy Food & Film Festival – Mexico).
  Il Sorpasso 2026-07-15 was cancelled (removed). Dog Day Afternoon 2026-09-23 never screened (removed 2026-12-05; its Squarespace product -> IGNORE). LOTR marathon 2025-11-29 venue = Budynok Kino.
- PRIVATE SCREENINGS (internal key: CSV series=Intermission, event=intermission; venue "Private screening"). Shown on the
  site ONLY as "Private screening" / «Приватний показ» (film-page tag, calendar, recap, admin). PRIVACY RULE (2026-11-30):
  never say who hosts them or where they happen (no names, residence, address or area) anywhere: site text, badges,
  tooltips, data, config, docs, EN and UK; and no "hosted by" line on these rows. Seats by invitation: no
  Reserve Seat link. `build_catalog.split_public` keeps UPCOMING Intermission screenings (and
  films only shown there) out of the public `web/catalog.json`; the full catalog goes only into the Lambda zip
  (`backend/catalog.json`, flagged `private`) and signed-in members fetch them from `GET /me/private-screenings`.
  Deploy also runs nightly (cron 22:07, 23:07, 00:07, 01:07, 03:07 UTC: GitHub delays scheduled runs by hours, so five
  tries) so a past Intermission screening joins the public archive the next day.
  Attendance: "I was there" claims or admin screening credits (`POST /admin/credits {sub, screeningId}`, source
  `admin`); no Squarespace tickets. Counts for credits, films seen and the Intermission Insider badge ("Attended a private screening" / «Відвідав приватний показ»).
- Zubyria in Ukrainian: «Зубирія» («в театрі Зубирія в Літочках»). Achievements: Country Air (1 Zubyria screening),
  Zubyria Regular (3).
- `event = special` (e.g. 2026-02-02 Groundhog Day at a member's house): stays in the archive and can be claimed, but
  never counts toward credits, tiers, achievements, streaks or leaderboards (`screenings.is_special`).
  A film shown twice = two separate screenings (each counts once).
- Achievements: rules in `config/achievements.json` (bundled into the Lambda as `achievements.json`); admin
  "Achievements" tab renames / disables via `CONFIG/ACHIEVEMENTS` overrides. Computed in `backend/kcs/achievements.py`
  from attended screenings + catalog (directors, countries, decades). Streak = consecutive past KCS screening dates.
- Avatars: browser crops to a 512 px square (webp/jpeg); API checks magic bytes (jpg/png/webp) and <= 5 MB, stores at
  `media/avatars/<random>.<ext>` in the site bucket (public via CloudFront; key not derived from the member id).
  No upload = illustrated preset (`web/avatars/*.svg`, 8 original characters; default picked from a hash of sub).
- Private photos: `s3://kcs-members-private-<acct>/members/<sub>/photo` (no CloudFront, public access blocked).
  `GET /admin/member` returns it as a data: URL. ADMIN SEES REAL IDENTITY (Chad 2026-12-04): every Admin list (RSVPs,
  Tickets buyers + waiting list, Members, Pending credits, poll voters, admin member header) shows the uploaded photo
  instead of the cartoon avatar (`admin_ident` -> `photo` = 1-hour presigned S3 link via `photos.private_url`; which subs
  have one = one ListObjects cached 60 s, cleared on upload) and the internal (real) name next to the display name
  (`adminPic` / `realName` in app.js). Never in /me, member profiles or any public response.
  Leaderboard + Cinema Twin (Chad 2026-12-30): an ADMIN viewer also gets `photo` + `internalName` (`admin_faces`, added per
  request, never cached); for members the keys are absent. Guarded by test_leaderboard_and_twins_show_private_photo_to_admins_only.

## Films seen + "Seen elsewhere"
- `credits.filmsSeen` {seen,total,kcs,elsewhere,pct} in /me and claim/seen responses (`films_seen`): total = distinct films
  with a past screening (`screenings.archive_slugs`); KCS attendance wins over "seen elsewhere" for the same film.
- `POST /me/seen {slug, seen}` stores `SEEN#<slug>` under the member. NEVER a credit: no effect on credits, tiers,
  achievements, streaks or screening counts. UI: toggle on film pages + archive cards ("✓ Seen at KCS" mark when
  attended), films-seen box on hub + profile, archive filter `?seen=yes|no` (signed-in only).

## Admin shell + page loading (Chad 2026-12-24: "clunky, boxy, hard to navigate"; "Couldn't load this page. Please refresh.")
- `body.adm` (set by `admSide()` in render() on /admin and the admin member page only) scopes the whole admin look at the end of
  styles.css: system text face, white surfaces without outlines, grouped side menu `#adm-side` (outside `#view`; a <select> on
  phones). Member pages never get the class. Menu = `ADM_TABS`; `ADM_N` = counts beside a tab (`admCount`).
- /admin opens on Overview (`ADMIN.overview`: "Needs you" = overbooked, seat requests, credit requests, waiting list with free
  seats; then the next 10 screenings with seat bars). Stripe + morning-after switch moved from Tickets to `?tab=payments`
  (`GET /admin/tickets?part=settings`, no screenings). Tickets / Intermission = one fold-out row per screening (`lineT` / `lineR`),
  `&sid=` opens one. Give every <details> inside them a `data-d` name: `keepOpen` re-opens those after a save.
- LOADING: `GEN` counts pages shown. `api()` GETs that belong to a page already left never resolve, and render() ignores a failure
  from an old page. (Cause of the "Please refresh" error: an abandoned tab finished after the next was on screen, crashed on its missing
  elements and replaced the new page.) GETs retry twice on network / 429 / 5xx; writes never retry. A real failure shows "Try again".
- Speed: `pmap` (6 threads, each with its OWN DynamoDB resource: `store.use_resource`; a shared one corrupts queries) loads the per-screening admin lists in parallel; Lambda 1024 MB. Requests over 1.5 s log
  "slow: <method> <path> <ms>"; workflow `ops-api-health.yml` prints durations, errors and slow paths (counts only).
- VENUE: a blank CSV venue on an ordinary public KCS screening = Kino42 (`venue_of` in build_catalog.py; Chad confirmed 2024-08-14 and 2024-09-11 too); special and private never.

## Member pages (Chad 2026-12-24)
- Phones (<= 720px): one slim header row; `.botbar` (index.html) = Home / Calendar / Films (/future, with `filmTabs` Future Films | Archive) / Profile.
  Club-group icons, language and Sign out are in the footer / Profile -> Settings (signed out: language + Sign in stay in the header).
- PRIVATE SCREENINGS IN LISTS = VIP ONLY: Home, /calendar and tag pages use `upcoming()` / `seesPrivate()`: VIPs (`c.pin`), admins, and anyone who
  already has a request / seat / +1 / personal invitation. Never signed out. Direct links (/intermission, film page, invite links) work as before.
- Home = next screening, one-line "Also coming up" rows (2 public + every private one the member sees), ONE prompt, open poll, badges, recap, leaderboard...
  "You have N tickets" replaces Buy via GET /me/tickets (`fillTickets`, after every render). Notes clamp to 2 lines (`clampNotes`).
- ONE PROMPT (`nudge`): last film attended in 21 days -> rate -> one line -> discussion; otherwise (fewer than 3 hearts, may vote, no open poll) Future
  Films. "Not now" is remembered per film in the browser (`kcs.nudge`). Never add a second prompt box.
- Profile = `/profile?s=tickets|films|settings` (only that part is rendered); #tickets, #achievements, #club, #about, #pfwa open the right part.
- After sign-in the default page is Home. /rate (morning-after email) also offers one line (`POST /public/rate {t, stars, text?}`, members only) and the
  discussion; email ratings are logged in Activity (they weren't before 2026-12-24).
- Future Films crashed for signed-in members below the voting threshold (suggest box without a form) until 2026-12-24: test with a brand-new member too.
- Fonts: reading text = IBM Plex Sans (`--sans`); IBM Plex Mono (`--mono`) only for dates, labels, buttons, menus.

## Look (matches kyivcinemasociety.org)
- CSS variables in `web/styles.css` `:root`: header #8EB6DC, page #EAEAEE, accent fills #1470AF, text links #0F64A0
  (#1470AF is 4.4:1 on the page, just under AA), text #000, buttons black with #8EB6DC text. No dark mode.
- Fonts: `--display` = Fraunces 600 (condensed via wdth) standing in for the main site's Adobe "new-spirit-condensed"
  (licensed to Squarespace only: never hotlink; to switch, add an Adobe Fonts kit link and put it first in `--display`).
  `--mono` = IBM Plex Mono 400/500 for dates, labels, nav and buttons, letter-spacing -0.04em; body text = IBM Plex Sans.
- Favicon: workflow `favicon.yml` (manual) fetches https://www.kyivcinemasociety.org/favicon.ico (webp) and commits
  web/favicon.ico, favicon-32.png and apple-touch-icon.png (180 px, on #8EB6DC).

## Telegram handle
- `PUT /me {telegram}` normalises (`normalize_telegram`): strips @, t.me / telegram.me links and query, lowercases; must be
  5-32 chars [a-z0-9_] starting with a letter, else 400 bad_telegram. Stored without @, shown as `@name` (`show_telegram`,
  also fixes legacy values). Profile shows only a hint under the field ("Optional, helps us recognise you." /
  «Необовʼязково, допомагає нам вас впізнати.»): Chad dropped the first-sign-in prompt and reminders. Admin Members has a
  "No Telegram" filter (no highlighting). No Telegram sign-in.

## Display name, internal name, leaderboard
- Display name is the member's own and REQUIRED: `PUT /me {name: ""}` -> 400 name_required. BLOCKING since 2026-12-04:
  a signed-in member without one sees only the name box (`needsName()` in render(): no view renders) until they save
  one; Sign out still works; no "Not now". Hint: "Shown to other members. A first name or nickname is fine." / «Видно іншим учасникам. Досить імені або нікнейму.»
- Internal name (admin only): `POST /admin/member/profile {sub, internalName}`; shown in Admin member panel + members list
  (searchable); never in /me, public pages, reviews or the leaderboard; never overwrites the display name. Workflow
  `ops-internal-name.yml` sets one by email hash prefix (name read from the event file, masked in logs).
- Leaderboard (signed-in hub, `GET /me/leaderboard?period=all|year`): top 10 by credited screenings
  (`store.screenings_attended`; year = this calendar year in Kyiv), rank / avatar / display name exactly as written /
  tier / count, never email or Telegram. Ties share a rank (1,1,3). Admins excluded unless their Admin -> Admins row has
  "Show on leaderboard" (`ADMINS/<email>.onBoard`, default off; `POST /admin/admins {email, action: board, on}`;
  bootstrap admins = Chad always off; on for Anya since 2026-12-04 via ops-ticket-setup MODE=board). Profile checkbox "Show me on the
  leaderboard" (`leaderboard`, default on) opts out. Viewer outside the top 10 gets their own rank line. Cached 60 s,
  cleared on opt-out/in.

## Member profiles, "me too" hearts, Cinema Twin
- Profiles `/member/<pid>` (`GET /me/member?id=`; signed-in only, never public): VISIBLE BY DEFAULT since 2026-11-30;
  Profile checkbox "Hide my profile" (`profileHidden`, default off; the owner can still preview). The old `profilePublic`
  field is ignored, so every existing member became visible. Also a "Films seen at KCS" poster grid (`films`: every
  credited past screening, one per film, newest first, slugs only: no dates, no venues; no separate hide option). pid = sha256("kcs-member|"+sub)[:12] (never the Cognito sub). Shows display name, avatar, tier,
  screening count, earned badges, bio (`bio` <= 160), up to 4 `favourites` (screened films or candidates), Future Films
  hearts. Never email, Telegram, internal name, ratings or attendance dates. Leaderboard / twin rows carry pid unless hidden.
- "Me too": hearts on a profile use the viewer's own `POST /me/want` (same 3-screening rule).
- Cinema Twin (`GET /me/twins`; Home under the leaderboard): opt-in `twinOptIn` (default off) on BOTH sides; >= 5 films
  rated by both; score = round(100 * (1 - mean|a-b| / 4.5)); top 3 with % in sync, 3 most-agreed films, biggest
  disagreement. Films only, never star values. Messages: opt in / rate 5 (you've rated N) / not enough members (< 2
  qualified opted-in members). Ratings of opted-in members cached 60 s, cleared on rating or opt change.

## Badges page + chips
- `/badges` (`GET /me/badges`, signed-in): tier ladder (`#tiers`) and every achievement (`#<id>`) with icon, name, how to earn
  it, holder counts (all members via the real achievement code, cached 5 min; counts only) and the viewer's progress; the
  #target is highlighted. Names/descriptions come from config + admin overrides (Admin Achievements tab now also edits
  descriptions EN/UK; blank = config text).
- Every badge / tier chip (hub strip + tier, Profile grid, leaderboard tiers, member profiles, recap) is a link to
  /badges#<id> or /badges#tiers with a CSS tooltip (`data-tip`, hover + keyboard focus; hidden on touch screens so a tap
  navigates). Tier tip: "Regular: 5+ screenings. Next: Cinephile at 10." from TIERS (admin badge config).

## Member ratings
- `POST /me/rating {slug, rating: 0.5..5 half steps | null}`: only for films with a counting KCS credit (ticket, honor,
  admin; past screening) -> 403 `not_attended`; "seen elsewhere" never qualifies. Stored `MEMBER#<sub>/RATING#<slug>`
  (h = half-stars), GSI1 `RATINGS` / `<slug>#<sub>`. `/me` returns the member's own `myRatings` only.
- `GET /public/ratings` = averages for films with 3+ ratings (`{slug: {avg, n}}`, cached 60 s per container); individual
  ratings are never returned. UI: "KCS members ★ 4.2 (17)" on cards and film pages, archive sort `?sort=rated`, hub
  "Members' top 10" strip and "Rate it" box (attended, unrated films, newest 3).
- Ratings never affect credits/tiers/streaks; only the `critic` achievement (type `ratings`, 10 films), shown as
  "Rater" / «Оцінювач» (renamed 2026-11-29 so it doesn't clash with The Critic / «Критик», which is for 10 reviews).

## Linked emails, candidates, watchlist, polls, reviews, recap
- Linked emails (admin only, member page "Link another email"): `MEMBER#<sub>/EMAIL#<email>` with GSI1 `EMAIL#<email>/MEMBER`,
  so `member_by_email` (ticket import) finds the member by any address; linking moves held `PENDING#<email>` credits.
  An address that is another member's sign-in or linked email -> 409. Admin link wins if both exist.
- Linked emails (2026-11-29): Chad's gmail held 9 imported ticket lines (6 screenings, 2024); linked to his account via
  workflow `ops-link.yml` (scripts/ops/member_link_state.py: hash prefixes + counts only, APPLY=1 uses store.link_email).
  His 9 gmail lines = 6 screenings, all 2024. NOTE: config/admin_email_hashes.txt's gmail hash is NOT chadgracia@gmail.com.
- Future Films (`/future`; `/candidates` redirects): `data/candidates.csv` (title,year,letterboxd_slug; Chad's 991 films from
  the 1001 Movies list) + admin overrides in DynamoDB `CANDIDATE/<slug>` {added,title,year | removed | confirmed}.
  `scripts/candidate_overrides.py` dumps them to data/candidate_overrides.json (gitignored) in deploy + enrich.
  build_catalog `build_candidates` writes LIGHT records to `web/candidates.json` (lazy-loaded by the page; NOT in
  catalog.json) and the Lambda catalog; a slug with any screening leaves the list (build time and `cand_index()`).
  Enrichment is cached: full runs refresh screened films + fetch only uncached candidates at ~1 req/s; deploy runs
  `enrich_letterboxd.py --new-only` so admin-added films get poster/details on the next deploy. Posters copied with boto3
  in 8 threads. `GET /public/future` = wants + removed/confirmed/added. Page: Coming up (confirmed + poll), Most wanted
  (top 12), full grid (daily seeded shuffle, 48 per page + infinite scroll, decade/search title-director-actor/sort),
  My list tab. Admin tab "Future Films": add by Letterboxd URL, confirmed/removed lists, most wanted, polls; candidate
  pages have admin Confirm/Remove buttons.
- MEMBER SUGGESTIONS (Chad 2026-12-14): "Suggest a film" box at the top of /future. `POST /me/candidates/add {url}`
  (Letterboxd link): voteMinScreenings members only (403 not_eligible), settings `memberFilmsPerWeek` (3) per rolling 7
  days (`MEMBER#<sub>/CANDADD#<iso>#<slug>`; 429 weekly_limit), Letterboxd rating >= `memberFilmMinRating` (3.5) read live
  by `letterboxd_info` / `parse_letterboxd` (422 low_rating {rating, min} / no_rating). Refused: already_screened,
  already_listed, already_pending, not_allowed (an admin removed it). OK -> CANDIDATE/<slug> {added, source "member",
  addedBySub, addedAt, rating (string), title, year}: live at once. Letterboxd unreachable from the Lambda -> `pending`
  (hidden from Future Films); deploy step `scripts/resolve_member_films.py` (after enrich --new-only, which fetches it from
  the runner) shows it (rating >= 3.5) or sets removed + `rejected` low_rating / no_rating (lookup_failed after 7 days:
  may be re-added). Rejected films aren't in the admin Removed list. Credit "Suggested by <name>" on cards + film page via
  `GET /me/future-credits` (signed-in only; hidden profile = "a member"). Admin: Remove on every Future Films card and the
  film page with an inline confirm (no dialog); tab "Future Films" has "Member suggestions" (status, rating, who, when,
  Remove / Restore). Removal is QUIET: no email, no notice to the member. Nothing here sends email.
  TITLE SEARCH (Chad 2026-12-14, members are mostly on phones): the box searches by title first (`GET /me/film-search?q=`,
  signed-in; `kcs/filmsearch.py`): Wikidata wbsearchentities (en; Cyrillic -> uk, then ru) -> wbgetentities -> films with a
  Letterboxd ID (P6127) + year (P577) + director (P57), "Title 1979" / "(1979)" ranks that year first, cached 10 min,
  503 search_failed if Wikidata is down. Each result has `status` (ok | listed | screened | pending | unavailable |
  low_rating | no_rating); "Add" posts the letterboxd.com/film/<slug>/ URL to /me/candidates/add (same rules). The link
  form stays under "Or paste a Letterboxd link" and accepts boxd.it short links (the Letterboxd app's Share link;
  `resolve_boxd` reads the redirect; 400 short_link_failed). Verified in a browser 2026-12-14: Perfect Days, In the Mood for
  Love, Stalker, «Тіні забутих предків» all resolve to the right Letterboxd slugs.
- CLUB GROUPS (Chad 2026-12-14, the club's main channels): header icons (web/index.html `.social`, before the language switch) + footer links for WhatsApp https://chat.whatsapp.com/KLU4uFl7S0NBnQhRrOD6Vj and Telegram https://t.me/kyivcinema (same as the email footer). Instagram https://www.instagram.com/kyivcinemasociety_org/ (`.soc-ig`, header + footer). Labels `soc.*` EN/UK via `data-i18n-label` (aria-label + title). The old footer link to kyivcinemasociety.org was replaced (the domain now 301-redirects here via a Cloudflare redirect rule; Squarespace website plan cancelled, ends 2027-08-08; domain registration stays at Squarespace, DNS on Cloudflare).
- /join (Chad 2027-01-02) = where the PRINTED QR CODE lands (flyers, screen backdrops: https://www.kyivcinemasociety.org/join; printed blue ticket cards: .../poster, same page; Cloudflare rule "QR codes: /join and /poster to the join page", placed first, sends both). ONLY the three
  channels: never films, tickets or sign-in there. Never rename or remove the route; the deploy prints where the old address ends up.
- MEMBER ACTIVITY (Chad 2026-12-14; `backend/kcs/activity.py`, data model in its docstring): one log of what members did, for
  admins only. Logged in `_handle` after a 2xx answer to member POSTs in `ACTIVITY_ROUTES` (want, vote, rating, review,
  discussion, seen, claims, rsvp, candidates/add, waitlist, cant-come, bring, plusone, club-emails, invite; admins' own actions
  skipped), plus `joined` (store.ensure_profile, new profile) and `ticket` (fulfil_session, paid order). Items
  `ACTIVITY#<Kyiv day>/<iso>#<hex>`, no TTL. Admin tab "Activity" (`GET /admin/activity?days=7|30`; filters by group; member
  link + real photo/name; film link). DAILY EMAIL to settings rsvpNotify ONLY (`activity_digest_tick` in tickets_tick): the
  first tick after 08:00 Kyiv sends yesterday's list once (`ACTDIGEST/<day>`), nothing when there was no activity; on by
  default, checkbox in the tab (`POST /admin/activity {digest}` -> CONFIG/ACTDIGEST.off). Never emails members.
  BACKFILL (`POST /admin/activity {backfill: days, cursor}`, chunked scan, `activity_backfill`): rebuilds entries from stored
  timestamps (PROFILE.createdAt, WANT/SEEN/RATING/reviewAt, honor CREDIT, CLAIMREQ, RSVP, BRING, RSVPGUEST, CANDADD, VOTE#,
  DISCUSS posts, TORDER, WAIT#) up to ACT_LIVE_SINCE (live logging start); fixed keys (`backfill: true`) so re-runs never
  duplicate; admins skipped. Run for 30 days on 2026-12-14. Sends nothing.
- Admin "Ticket import" tab REMOVED from the menu 2026-12-14 (Chad: all Squarespace orders imported, Squarespace closed); /admin opens on Members; `ADMIN.orders` + `POST /admin/orders/import` still exist if ever needed.
- FIRST SCREENINGS CORRECTED (Chad 2026-12-15, from his 2024-08-27 confirmation email + photos): 2024-08-28 = A Woman Under
  the Influence (sold as "August 28, 2024 Event and Screening at Kino42" / "Aug 28 Screening", same SKU; the title was kept off
  the ticket over screening-rights nerves); sex, lies, and videotape = 2024-08-14, the FIRST KCS screening (before Squarespace:
  store order #00001 is 2024-08-18, so no ticket credits; Natalia Libet attended, admin credit); 2024-09-11 American Movie (birthday) and 2024-09-25
  Paris, Texas (Marc hosting) confirmed. Credits etc. moved with workflow `ops-move-screening.yml`
  (`scripts/ops/move_screening.py` FROM/TO sid, dry run by default; rewrites every item mentioning the old sid).
- Rogue One 2026-05-04 ("May the 4th") = event special (Chad 2026-12-14): stays in the archive, counts for nothing.
- Voting rule: `config/settings.json` `voteMinScreenings` (3; bundled into the Lambda as settings.json, sent to the browser
  in /public/future) = attended screenings (ticket / admin / "I was there", one per screening, past, specials excluded;
  `store.screenings_attended`) needed to heart or vote. API: `POST /me/want` (want=true) and `POST /me/vote` -> 403
  `not_eligible {have, need}`; un-hearting always allowed. Want counts, Most wanted, admin ranking and poll results count
  only eligible members (`eligible_voters()`, one credit scan cached 60 s). `/me` credits.voting {have, need, eligible};
  ineligible members see disabled hearts / vote buttons with "Attend 3 screenings to vote (you have N)".
- Candidate pages list who wants to see the film (`GET /me/wanters?slug=`, signed-in only): eligible hearts only, newest
  first, avatar + display name linking to the profile; hidden profiles = avatar + "A member" with no name and no link
  (the API never returns their name). First 12, then a "+N more" toggle; refreshed after your own heart.
- "You asked for this" achievement (`asked_for_this`, type `asked`): hearted films that have a past screening. Recap
  `fromList` = hearted films screened that year.
- Rating stars on past films a member isn't credited for are shown locked and explain why ("Mark I was there…").
- Silent / black-and-white: `silent` and `bw` columns ("1" or blank) in data/screenings.csv and data/candidates.csv (Letterboxd
  has no field; filled from knowledge by scripts/silent_bw_flags.py, borderline calls in its UNSURE dict). Admin override per
  film on film/candidate pages (`POST /admin/film-flags {slug, silent?, bw?}` -> DynamoDB `FILMFLAG/<slug>`, cached 60 s;
  `GET /public/flags`; candidate overrides also in /public/future). Film pages show Silent / Black & white chips; Future
  Films has a Type filter (`?type=silent|bw`).
- Badges added 2026-11-29 (config/achievements.json): bergman_believer (3 Bergman), silence_is_golden (1 silent),
  shades_of_grey (5 B&W), truths_a_second (3 Letterboxd Documentary), sensei (4 Kurosawa; replaced kurosawa_fan),
  wim_wanderer (3 Wenders; replaced wenders_fan), passport_stamped (10 countries), time_traveller (6 decades), iron_bladder
  (runtime > 180), founding_audience (any 2024 screening; replaced early_bird), the_critic (10 one-line reviews),
  contrarian (a rating >= 2 stars from the Letterboxd average). New rule types: flag, genre, runtime_over, reviews,
  contrarian. Workflow `ops-badges.yml` prints members per badge (counts only).
- Admin-granted attendance: `POST /admin/attendance {sub, grant[], revoke[], note}` (past screenings; source=admin credits
  `CREDIT#<sid>#admin#-`, untouched by ticket imports; revoke removes only the admin credit). Admin member page has a
  Attendance section (redesigned 2026-11-29): summary line (attended N: by ticket / I was there / admin / pending), an
  "Attended" table (one row per credited past screening, source labels; ticket rows have no controls; admin and I-was-there
  rows have Remove), pending requests with Approve/Reject inline, and a collapsed "Add attendance (no ticket)" checklist of
  screenings with no credit. `GET /admin/member` includes pendingClaims. Chad (host, buys no tickets) has admin attendance for every past screening except Badlands and
  Picnic at Hanging Rock, granted via workflow `ops-attendance.yml` (scripts/ops/grant_attendance.py, also verifies
  /me, films seen, achievements, recaps through the real handlers; counts only).
- "I MISSED IT" (Chad 2026-12-28): a ticket / approved seat counts as attended once the date passes, so a no-show got the film. `POST /me/missed
  {screeningId, missed}` sets `missed` on the member's CREDIT items (kept on record, undoable). `store.credits(sub)` and every scan leave
  missed items out, so films, badges, leaderboard, votes all follow; an RSVP's `noShow` follows too. Button on the film page, the Home "rate it" prompt and
  the rate list; `/me` credits.missed; admin member page lists them. New code reading CREDIT items directly must skip `missed`.
- ONE SCREENING IS ENOUGH TO VOTE (Chad 2026-12-28; was 3): `voteMinScreenings` = 1 covers the Screen Test, hearts and polls. Suggesting a film stays at 3
  (`suggestMinScreenings`, `/me` credits.suggesting), because a suggestion goes straight onto the shortlist. Every "3 screenings" to vote / heart below is now 1.
- SCREEN TEST / «Кінопроби» (Chad 2026-12-28; `backend/kcs/screentest.py`): replaced the "Most wanted" row on /future, because showing
  the leaders with their counts kept them in the lead. Each eligible member (1 screening) gets their OWN random ten a day (Kyiv; dealt once,
  a refresh never rerolls; fewest-answered films first), "I'd come" / "Not for me". Shortlist (`screen_test_pool`) = films the OWNER hearted +
  member suggestions + films with 3+ other members' hearts; not confirmed films, not films still without a poster. Never dealt twice once
  answered, nor to its suggester. `GET /me/screen-test`, `POST /me/screen-test {slug, want: true|false|null}` (only films dealt today or
  yesterday: 409 not_dealt). Cards show no rating, no "Suggested by", no counts. RANKING = share of yes among 8+ answers (never the total),
  owner's answers excluded; Admin -> Future Films, OWNER only. Hearts = a personal list, not votes.
- HEART COUNTS ARE THE OWNER'S ONLY (Chad 2026-12-28; `is_owner` = bootstrap admin, not extra admins, who vote too): no public count
  endpoint (`/public/wants` removed, no `wants` in /public/future), `count` in POST /me/want, `wants` in GET /me/future-credits, `GET /me/wanters`
  (403 owner_only) and the admin Most wanted table are owner-only. The owner's hearts aren't shown on his profile to others. Overrides older notes below / above.
- Watchlist: `POST /me/want {slug, want}` (candidates only), `MEMBER#<sub>/WANT#<slug>` GSI1 `WANTS`; `GET /public/wants`
  (removed 2026-12-28, see SCREEN TEST); admin tab "Candidates" = Screen Test ranking + polls.
- Polls (members' vote, 2026-12-03): admin `POST /admin/polls {options: 3-4 Future Films slugs, closesAt: YYYY-MM-DDTHH:MM
  Kyiv, target: YYYY-MM-DD}` (older polls: `closes` date = end of that day), `POST /admin/polls/delete`; `GET /me/polls`
  (open + last closed; `closesEpoch` for the countdown), `POST /me/vote` (3+ screenings, changeable until close). Results
  HIDDEN from members until close (admins always); counts = eligible voters only. Closed: `winners` (ties = several).
  Home shows the open poll with a countdown, else "Members chose: X" for 45 days; Future Films shows open or last closed.
  At close the tick (`polls_tick`) emails totals once to settings rsvpNotify (`closedMailAt`). Admin "Create screening"
  (`POST /admin/polls/screening {id, slug?, date?}`, tie = pick) writes `SCREENINGADD/<date>_<slug>`; deploy's
  candidate_overrides.py dumps them to data/screening_additions.json and build_catalog `load_additions` adds them
  (screenings.csv wins for the same date+slug), so the screening appears after the next deploy (nightly or manual).
  Tastemaker (`asked_for_this`, type asked) = hearted films later screened PLUS films you voted for that won a poll
  (`poll_wins`). No Kingmaker badge (dropped by Chad).
- One-line reviews: `POST /me/review {slug, text}` (<=280, needs your rating; "" deletes), stored on the rating item;
  `GET /me/reviews?slug=` (signed-in only) returns display name + avatar + text, NEVER the star value; admin
  `POST /admin/reviews/hide {sub, slug, hidden}` (hidden ones only shown to admins and the author).
- Discussion board (2026-12-10, Chad): one thread per film with a past screening, section `#discussion` on the film page
  (below one-liners). Items `DISCUSS#<slug>/POST#<id>` {sub, text, parent, at, editedAt, pinned, hidden, deleted, byAdmin},
  GSI1 `DISCUSSIONS / <at>#<slug>#<id>`; rate `MEMBER#<sub>/DISCUSSRATE#<UTC hour>` (10 posts/hour -> 429 rate_limited).
  `GET /me/discussion?slug=` (signed-in only; signed out sees just a sign-in link) = pinned first, then oldest first, replies
  under their post (ONE level: a reply to a reply -> 400 bad_parent), display name + avatar + pid (none if profile hidden),
  never email / Telegram / internal name / ratings; `canPost`. `POST /me/discussion {slug, text <= 4000, parentId?}`: ANY
  signed-in member (Chad 2026-12-10; was attended-only the first hour). Author: `POST
  /me/discussion/edit|delete {slug, id}`. A deleted post with replies stays as "[deleted]" (replies kept), otherwise it is
  removed. Admin: `POST /admin/discussion {slug, id, action: pin | hide | delete, on}` (pin = top-level only; an admin's
  pinned post shows "Host notes"); `GET /admin/discussion` = latest 50 (Admin -> Discussions tab). Plain text: the browser
  escapes everything and links only http(s) URLs (`linkify`, rel noopener nofollow ugc). NO EMAIL, NO NOTIFICATIONS.
- Recap: `/recap/<year>` (`GET /me/recap?year=`): films that year, % of the year's counted screenings, top pick (own highest
  rating), Zubyria / Intermission counts, tier at year end, achievements first earned that year. PUBLIC BY DEFAULT
  (Chad 2026-12-03, no per-recap checkbox): a recap is public exactly when the profile is (profiles are public by
  default); "Hide my profile" makes it private. `GET /me/recap` creates the unguessable token on first view
  (`ensure_recap_share`) -> `/recap/<year>/<token>` (`GET /public/recap?token=`, 404 only when the profile is hidden; the
  owner signed in still sees their own view via the token link). The old `public` flag / `POST /me/recap/share` are
  ignored. Share button next to the download buttons (navigator.share, else copy link + "Link copied."), "Download for Stories" 1080x1920 (screenings, films seen, top badge = tier,
  top Cinema Twin, top pick, posters, members.kyivcinemasociety.org footer) and the 1080x1350 image, all canvas-drawn.
- Recap link previews: CloudFront behavior `/recap/*` -> API origin (execute-api, AllViewerExceptHostHeader, no cache) ->
  route `GET /recap/{proxy+}` (no auth) -> `recap_page`: the site bucket's index.html (cached 5 min) + og:/twitter: tags.
  Public + not hidden = "<name>'s <year> at Kyiv Cinema Society", stats, og:image = the owner's uploaded preview
  (`POST /me/recap/image`, 1200x630 jpeg/png drawn by the owner's browser, at most once a day, `media/recaps/<random>`,
  key on the RECAP item); otherwise generic tags. Errors fall back to a 302 to /.
- Recap email: admin block on the admin's own /recap/<year> page. `POST /admin/recap-mail {year, mode}`: status /
  preview (one "[Preview]" to settings rsvpNotify) / all (refused until a preview of that year exists; second button +
  confirm; chunked 12 s with `next`; `RECAPMAILLOG#<year>/<sub>` = once per member; skips newsOff and members with no
  screenings that year). Claude never sends the all-members email.
- KCS news opt-out: profile checkbox "Email me KCS news" (`newsEmails`, stored as `newsOff`), respected by the Cinephile
  heads-up and the recap email. There was no opt-out before 2026-12-03.

## Weekly newsletter on our own SES list (2026-12-04; Mailchimp cancelled, its sync code removed)
- `backend/kcs/newsletter.py` (data model in its docstring): contacts `NLCONTACT/<email>` status subscribed | pending |
  unsubscribed | cleaned | bounced | complained (+ first/last, tags, signupAt/optinAt, source, sub, unsubscribe token GSI1
  `NLTOKEN#`). SUPPRESSED (unsubscribed / cleaned / bounced / complained) are NEVER emailed; ticking the box again only sends a
  double-opt-in confirm link (`mail_newsletter_confirm`, MAIL_FROM, max 1 per 24 h; site page `/newsletter/confirm?t=` with a
  button -> `POST /public/newsletter/confirm`). Never IPs, locations or other merge fields (identity rule).
- Checkbox (`nl.label`, ticked by default on the name prompt, Profile and next to Buy; paid orders only) -> `nl_join`. Profile
  untick = unsubscribed. `/me` newsletterStatus = the contact's status.
- Admin -> Newsletter: import Mailchimp's export .zip / CSVs (`POST /admin/newsletter/import`: dry run = counts per status, member
  matches, conflicts, digest; commit needs confirm + the same digest; suppression always wins; also adds members / paid guest
  buyers who ticked the box earlier). Composer (subject, EN + UK markdown subset: headings, bold/italic, links, `![](https://img)`,
  `[[Button|https://...]]`, optional upcoming public screenings block with ticket links; images uploaded to site bucket
  `media/news/`), KCS-branded HTML + text. Send rules: "[Preview]" to settings rsvpNotify first (`/admin/newsletter/preview`;
  any edit clears it), then `POST /admin/newsletter/send {confirm, count=N}` (refused if N changed) or with `sendAt` (Kyiv) =
  scheduled; chunked 12 s with a per-campaign lease, once per recipient (`NLSENT#<cid>`), <= min(10, 0.7 x SES max rate)/s.
  The tick (`newsletter_tick`) starts due schedules, continues sending campaigns, and every 10 min reads the SES account
  suppression list (`sync_suppressions`: bounces / complaints -> contact suppressed + campaign counters via `NLMSG#<messageId>`).
  NO SNS: the deploy role has no `sns:*` (real-time bounce events would need it). Contacts CSV: `GET /admin/newsletter/csv`.
- Sending: SES `send_raw_email` from `NEWS_FROM` (news@kyivcinemasociety.org) through configuration set `kcs-newsletter`
  (template `NewsConfigSet`, suppression BOUNCE + COMPLAINT), headers List-Unsubscribe (API `POST /public/newsletter/unsubscribe
  ?t=&c=`, accepts the form-encoded one-click body) + List-Unsubscribe-Post; footer link = site `/unsubscribe?t=&c=` (button page).
- SES (checked 2026-12-04): production access, 50,000 / 24 h, 14/s, account suppression BOUNCE + COMPLAINT, MailType
  TRANSACTIONAL, domain DKIM verified, no custom MAIL FROM domain.
- Separate from "Email me KCS news" (`newsOff`: Cinephile heads-up, recap).
- AUTO NEWSLETTER (2026-12-04, replaces the free-form composer as the default): campaign `kind: "auto"` = subject (default
  "Kyiv Cinema Society: upcoming screenings"), plain-text greeting EN (+ optional UK, 600 chars each), signature (defaults to the
  admin's display name) + generated sections (`newsletter.render_auto`, data `nl_auto_data`): upcoming PUBLIC screenings (never
  Intermission / special; poster, title/year/director, EN + UK date, venue address + map, host, button Buy ticket / Join waiting
  list / Sold out / Details and seats -> film page, sign-in required), Future Films + the open poll, last 3 past public
  screenings with "Rate it" (film page). EN with UK lines below each part (no per-subscriber language: none is stored).
  Optional "Advanced" fold = the old Markdown extra text (`bodyEn` / `bodyUk`). `POST /admin/newsletter/render` = live preview
  (sends nothing; Phone 375 / Desktop 600 toggle). "Send test to me" = `/admin/newsletter/preview` to the clicking admin, any
  number of times, subject "[Test] ...". Sending to all still needs a test of the current content (saving identical content
  keeps it) + confirm with N. Ops: ops-ticket-setup MODE=nltest = one test to rsvpNotify.

## Email look + start times (2026-12-04)
- ONE look for every site email (`kcs/mailhtml.py`, from the old Mailchimp newsletters): Arial / Helvetica (never monospace),
  page #eaece2, white card, tan #d2c3b1 header band + dividers, green #2f481b headings and pill buttons (border-radius 50px),
  16px text, Ukrainian lines smaller + grey, footer with site + Telegram group https://t.me/kyivcinema. `mailer.send` adds a
  branded HTML part to every plain-text email (`mailhtml.from_text`: sections split by "---", later ones grey) and logs the
  SES message id. Newsletter = greeting, "Next screening" feature (260x390 poster, synopsis, Get Tickets), "Also coming up"
  rows (64x96 thumbs), tan "Help choose" block, "Rate what you've seen" linked titles. Images: absolute https on our own
  domain with width/height/alt. Ops MODE=nltest = render + image HEAD checks + screenshots artifact + one test to rsvpNotify.
- EVERY KCS SCREENING STARTS AT 19:00 (Chad 2026-12-04): `settings.json screeningTime` = fallback in `ticket_conf` for any
  public screening without a saved time; ticketDefaults.time = 19:00; `/public/tickets` `times` {sid: HH:MM} -> calendar,
  Home and film pages show ", 19:00" after the date. Ops MODE=timefix (HOST=apply sets saved non-19:00 TKCONF times; counts
  emails that showed 19:30). MODE=sesdiag = suppression / identity / DNS / log check for the admin address (no address printed).

## Content notes (Chad 2026-12-28: "yes, no lecturing")
- One short factual line above the ticket button on the film page: `data/film_text.json` contentNote {en, uk} -> `note` in ticketBox(). ONLY for
  really disturbing content (Chad 2026-12-28; he declined one for Kind Hearts and Coronets' brief racist language). Default = no note; no plot, no ratings, no
  "warning". Check facts first (BBFC content advice). A new note = show Chad the wording. First four: Ghost in the Shell, Persona, Unforgiven, The Jazz Singer.

## EMAIL POSTERS — MANDATORY (Chad 2026-12-28: "never email racy or disturbing posters, there are alternatives")
- Emails use a film's `emailPoster`, NEVER `poster`. build_catalog sets it only for a picture somebody looked at: `data/email_posters.json`
  {slug: poster id}, or our own version `web/posters/email/<slug>.jpg` (wins). Unchecked or changed picture = no picture in the email (fails safe).
- Whenever a public screening is added or a poster changes: run `ops-poster-sheet.yml`, LOOK at the sheet, then list the id, or (nudity, sex, gore,
  corpses, graphic horror) make / find a decent alternative. The site itself may keep the original poster.

## EMAIL RULE — MANDATORY (Chad, 2026-12-03)
- NEVER send any email to members, or to anyone other than chad@graciafilms.com, without Chad's explicit approval. This
  covers Claude, workflows, tests and scripts. "[Preview]" emails to chad@graciafilms.com (settings.json rsvpNotify) are fine.
- Member-facing email may go out ONLY as the result of Chad's own action in Admin (a send button with a confirm step, or
  setting a screening's announcement time; RSVP approve / decline; refunds) or the transactional ticket emails a buyer
  triggers themselves (purchase confirmation, refund, waiting list, "I can't come"). Nothing on deploy, on a schedule
  without an admin-set time, or as a backfill for past screenings / past announcements.
- Enforced in code: `kcs/mailer.restrict()`. Ops Lambda invocations add top-level `"kcsQuiet": true` (the HTTP API never
  produces it) and ops scripts that import the Lambda code set `KCS_OPS=1`: both can email only rsvpNotify and the SES
  mailbox simulator. Tests never send (no MAIL_FROM; moto). `MailRuleTests.test_every_email_sender_is_reviewed` lists every
  function that calls mailer.send with its trigger: a new sender fails it until reviewed against this rule.
- Ops output: member emails / internal names never in public workflow logs; email them to the admin address instead
  (e.g. ops-leaderboard-audit.yml).
- EXCEPTION approved by Chad (2026-12-04): the MORNING-AFTER email ("How was <film>?") sends AUTOMATICALLY, 10:00 Kyiv the
  day after every screening (public ticket holders; Intermission = approved seats), once per person, opt-outs excluded.
  Admin -> Tickets has a global off switch and a per-screening "skip" (also in the RSVP admin box).
- "[Preview]" emails go to the email of the admin who clicks (Chad 2026-12-04: Anya handles the newsletter), not only rsvpNotify.

## SECURITY RULES — MANDATORY (read before any change)

This repo is PUBLIC, and so are its GitHub Actions logs. Secrets have leaked from Chad's repos 5-6 times. Never again.

1. No secret value ever goes in code, tests, docs, comments, commit messages, PR text or logs. That includes API keys, admin keys, HMAC/signing secrets, tokens, passwords, and any URL containing `key=`, `token=` or `sso=`. Secrets come from `os.environ[...]` (Lambda environment variables), AWS Secrets Manager (`kcs-members/*`) or `s3://pipeline-token/` only. Tests use obvious fakes like `"test-key"`.
2. Every `aws lambda ...` command in a workflow must end with `> /dev/null`. Lambda API responses include every environment variable, and the logs are public. Never print the environment (`printenv`, `env`, `set -x`, or `print(os.environ)`).
3. Never log or print a secret, even partially, or a request URL that carries one.
4. `.github/scripts/secret_guard.py` runs automatically before every `git commit` and `git push` (via `.claude/settings.json`), and again in CI. If it blocks you, remove the secret and move the value to an environment variable. NEVER bypass, weaken, delete or skip the guard, and never use `--no-verify` or `secret-guard: allow` to get past it without Chad's explicit approval.
5. A new secret needs Chad to add it first (Lambda env var or Secrets Manager). Tell him the exact name. Code that reads it ships after that.
6. Before finishing, run `python3 .github/scripts/secret_guard.py --tree` and report the result.
7. NEVER build anything that asks for, collects, uploads, stores, emails or processes client identity data — tax IDs, SSNs, passports, driver's licenses, other government IDs, or dates of birth. If a task seems to need it, stop and ask Chad.

## RSVPs for private (Intermission) screenings (2026-12-02; replaced Chad's Google Form)
- `backend/kcs/rsvp.py` + handlers in lambda_function.py. Signed-in members see upcoming Intermission screenings (via
  `GET /me/private-screenings`, which now carries `rsvp` = {sid: {time, closes, open, status?, note?}}; never details or
  counts) with "Request a seat" / «Запитати місце» + optional note (<= 280). `POST /me/rsvp {screeningId, note}` /
  `{screeningId, cancel: true}`: Intermission + upcoming only, new requests refused after the closing time (`rsvp_closed`),
  declined can't re-request (409 `declined`); repeat = note update. Each new request emails `settings.json rsvpNotify`;
  an approved member cancelling emails it too.
- Statuses: requested / approved / declined; members see "waitlist" for a requested item while approved >= seats.
  Admin list order (2026-12-04): undecided first (oldest first), then waitlist, approved, declined (`RSVP_ORDER`).
- Decision note (2026-12-04): optional "Note to the member" box above the list; applies to the next approve / decline
  click (one or bulk): `POST /admin/rsvps {..., note}` (<= 600) -> stored as `decisionNote` on the RSVP (shown in Admin
  only) and added to that email ("A note from us:" / «Наша примітка:») only when the email is sent.
- 2046 2026-12-10 (Thursday, 19:00, requests close 18:00) added same day by Chad. Sleuth 2026-12-06 seats = 12 (ops-ticket-setup MODE=rsvpseats, 2026-12-04; nobody auto-approved, no emails).
- Past Intermission attendance backfill (2026-12-04) from Chad's sheet "Intermission - seat requests": workflow
  `ops-intermission-backfill.yml` (`scripts/ops/intermission_backfill.py`): MODE=export dumps the member directory
  ENCRYPTED to a one-off RSA public key (log = ciphertext only; matching done offline), MODE=apply GRANTS="sid:sub,..."
  adds admin attendance credits (note "Intermission seat sheet") only where none exist. No emails, no accounts, guests
  never credited.
- Admin: tab "Intermission" (label renamed from "RSVPs" 2026-12-10; URL still ?tab=rsvps) (`GET /admin/rsvps`: Intermission screenings upcoming + last 60 days) and the same block on the film
  page (`?sid=`). `POST /admin/rsvps {action: approve|decline|noshow|attended, items, email}`;
  `POST /admin/rsvp-config {screeningId, seats, time HH:MM, closes YYYY-MM-DDTHH:MM (Kyiv), details}` -> `RSVPCONF/<sid>`.
  Defaults: `settings.json rsvpDefaults` (Sleuth seats 10), closes = 1 hour before the start time (saved time, else 19:00; `rsvp.default_closes`, Chad 2026-12-10; was screening day 12:00). A saved closing time still wins. Full screenings keep taking requests as waitlist until then.
- PRIVATE DETAILS (address, arrival notes) live only in `RSVPCONF/<sid>.details`: returned only by admin endpoints and
  put only in the approval email. Never in catalog files, member responses or the site.
- DEFAULT DETAILS (Chad 2026-12-17): `CONFIG/RSVPDETAILS.text`, set in Admin -> Intermission (top box; `POST
  /admin/rsvp-default-details {details}`, `GET /admin/rsvps` defaultDetails) = text added to EVERY approval email after the
  screening's own details (`rsvp.approval_details`: skipped when the saved details already contain it). Chad's address link
  lives only there (DynamoDB), never in this public repo. Decline emails never carry it.
- Emails (`kcs/mailer.py`, SES from MAIL_FROM no-reply@kyivcinemasociety.org, plain text EN + UK in one mail, best effort):
  approve = film/date/time + details; decline = polite, no details. Not sent for past screenings.
- Approve writes an admin attendance credit (`CREDIT#<sid>#admin#-`, note "RSVP"), which counts only after the date
  (counts_now). After the date the admin block shows "Attended" checkboxes: untick = no-show (credit removed).
- `/intermission` (SPA route) = next upcoming Intermission screening's film page `#rsvp`; signed out -> /signin with
  sessionStorage `kcs.next`, and sign-in returns there.
- Since 2026-12-02 Intermission screenings (past AND upcoming) are in the PUBLIC catalog again (Chad: signed-out visitors
  may see film, date, "Private screening"); `split_public` sets private=False for all, so /me/private-screenings returns
  no screenings, only `rsvp`. Signed out, every action goes to sign-in and back (`kcs.next`): Request a seat, hearts,
  stars, any /signin link (`/signin?next=` supported).
- Contact rule: a seat request needs a display name AND Telegram or WhatsApp (400 `contact_required`). The form shows
  them pre-filled; name / telegram / whatsapp sent with the request are validated (`contact_fields`, shared with PUT /me)
  and saved to the profile.
- WhatsApp (2026-12-02, libphonenumber): optional profile field. API `normalize_whatsapp(v, whatsappCountry)` uses
  `phonenumbers` (phonenumberslite, pinned in backend/requirements.txt; the deploy pip-installs it into backend/vendor and
  zips it at the Lambda root; tests install it too): only `is_valid_number` numbers are accepted (else 400 `bad_whatsapp`),
  stored E.164. `whatsapp_fields` adds `whatsappDisplay` (country's international format, e.g. +1 703-411-9506,
  +380 98 395 0448) and `whatsappInvalid` (computed on read, never stored) to /me and admin views. An invalid stored
  number doesn't satisfy the contact rule. UI: `waField` / `bindWa` = searchable country-code picker (flag, localized
  name, dial code; pinned UA, US/Canada, GB, PL, DE, FR; UA default) + number box, validated with the vendored
  `web/vendor/libphonenumber-max-1.13.16.js` (libphonenumber-js, global `libphonenumber`); a hidden input carries E.164.
  Invalid stored numbers: red "Check number" in Admin RSVPs, the admin member page and the Members filter
  "WhatsApp to check"; the member's Profile shows a fix-it banner. `scripts/ops/whatsapp_check.py` (workflow
  `ops-whatsapp-check.yml`) re-validates all stored numbers (counts in the log; the invalid list is emailed to rsvpNotify).
  Admin-only like email: only in the member's own /me and admin views, never profiles / leaderboard.
  Admin RSVP rows show display + internal name, Telegram (t.me link), WhatsApp (wa.me link), email.
- +1 guest: `guest` = name (max one, no account, no credit) on the RSVP item, editable by the member only while
  requested (409 `guest_locked` after). Seats: 1 per member + 1 per guest (`seats_taken`; admin shows "N of M seats");
  waitlist when the seats a request needs aren't free. Admin "Approve" or "Approve without guest" (`approve_solo`: guest
  moved to `guestDropped`); the approval email names the guest (or says it couldn't be fitted).
- ONE admin member page (2026-12-02, replaced the Admin -> Members expanding panel and the earlier profile panel): when an
  admin opens `/member/<pid>` the SPA renders `adminMember(pid)` from `GET /admin/member?pid=` (or `?sub=`), never from
  `/me/member` (which sends nothing admin-only to anyone). Sections: header (avatar, name, tier, count, joined, last visit),
  Contact (mailto / t.me / wa.me, internal name, linked emails + "Link another email"), Admin notes (`adminNotes`, <= 4000,
  autosave via `POST /admin/member/profile {sub, adminNotes}`), Photos (public avatar + private photo), Attendance (summary,
  Attended with Remove, collapsed Add attendance, pending requests), RSVPs, Films seen, Achievements (earned + collapsed
  full grid), Ratings and reviews, Public profile (hidden flag, bio, favourites, hearts), collapsed Credit history + manual
  adjustments. Admin -> Members rows, RSVP names and leaderboard names link there (leaderboard gives admins `pid` even for
  hidden profiles; `/admin?tab=members&sub=` redirects). `lastSeenAt` is written by GET /me at most once per hour.
- Admin edits any member field (2026-12-02) in "Edit member details" on the admin member page: `POST /admin/member/edit
  {sub, name, email, telegram, whatsapp (+whatsappCountry), bio, favourites, profileHidden, leaderboard, twinOptIn,
  avatarPreset}` validates with `profile_fields` (the SAME function as the member's PUT /me) and logs every change to
  `MEMBER#<sub>/EDIT#<ts>#<n>` {by, field, old, new} (booleans on/off), shown in "Edit history". `POST /admin/member/avatar
  {sub, image | clear}` = upload (same checks) / reset. Sign-in email change: refused if another member or Cognito user has
  it; Cognito updated first (`cognito_set_email`: ListUsers by sub, AdminUpdateUserAttributes email + email_verified=true;
  env USER_POOL_ID + IAM on the pool in infra/template.yml), then the profile (`store.set_profile_email`, sets
  `emailSetAt`); the old address becomes a linked email (ticket imports). `ensure_profile(sub, email, iat)` ignores the
  token email when the token was issued before `emailSetAt`, so the member's old token can't switch it back.
  Tests use moto cognito-idp (`moto[dynamodb,s3,cognitoidp]`).
- Admin RSVP requests are compact cards (`.ra-req` grid, stacked under 760px), no table / no sideways scroll; contact
  lines never break mid-word (long email = ellipsis + title). WhatsApp shown formatted by `fmtPhone` (+380 98 395 0448).
- `a.badge.chip-tip { color: #fff }`: tier chips are links and `.chip-tip` inherits text colour (was black on blue).

## Ticket sales via Stripe (2026-12-03; LIVE switch on since 2026-12-03 evening: the saved key decides test vs live)
- `backend/kcs/stripe_api.py` (standard library only: form-encoded REST calls, webhook signature check HMAC-SHA256 over
  "<t>.<raw body>", 5 min tolerance) and `backend/kcs/tickets.py` (TKCONF / SEATS / HOLD# / TORDER# / TPI items; see docstrings).
- Keys ONLY in AWS Secrets Manager `kcs-members/stripe` {secret_key, webhook_secret, webhook_id}. Admin -> Tickets has a
  write-only key form (`POST /admin/stripe/key`, checked against Stripe, never returned; only type/mode/last 4 shown) and
  "Create webhook endpoint" (`POST /admin/stripe/webhook`: creates the endpoint at https://<API host>/public/stripe/webhook
  for checkout.session.completed / async_payment_succeeded / async_payment_failed / expired and charge.refunded, stores its
  secret). Lambda IAM: Create/Put/DescribeSecret on kcs-members/stripe*. `settings.json ticketsLive` (true since go-live):
  when false, live keys are refused and live webhook events ignored. Saving a key of the other mode clears the stored webhook
  (test and live have separate endpoints): click "Create webhook endpoint" again after switching keys.
- Admin per public screening (`POST /admin/tickets/config`): on/off, price (major units -> minor), currency (ISO), capacity,
  start time, venue, sales open/close (Kyiv; close defaults to the start time, else 23:59). Default price/currency = the
  newest paid screening ticket in a Squarespace orders import (`remember_ticket_price`, CONFIG/LASTTICKETPRICE; re-uploading
  an already imported CSV sets it, lines stay duplicates). The Squarespace import is otherwise unchanged (history).
- Buy (`POST /me/tickets/checkout {screeningId, qty 1-4, guests}`, signed in): atomic seat counter (SEATS.taken never above
  capacity) + a 15-min hold; hosted Stripe Checkout (locale auto; cards + Apple Pay / Google Pay per the Dashboard's payment
  methods), session expires_at 31 min (Stripe minimum 30), our sweep (`sweep_holds`, on every checkout / admin load) expires
  the session at 15 min and frees the seats; a session Stripe already completed keeps them ('completing'). Back via cancel
  URL -> `POST /me/tickets/release`. Webhook (`POST /public/stripe/webhook`, separate unauthenticated API route, signature
  required) fulfils idempotently: order + code KCS-XXXX-XXXX (internal only: never in member responses, the site or emails; Admin -> Tickets + CSV only, no door check) + attendance credit CREDIT#<sid>#ticket#stripe-<session>
  (counts after the date, once per member) + SES ticket email EN/UK. Paid after the hold was released and sold out ->
  automatic refund + apology. Refund (admin button or a full refund in the Stripe Dashboard via charge.refunded) -> order
  refunded, seats back, credit removed unless another paid order covers it, refund email.
- Member: "Buy ticket" on film page + calendar (signed out -> sign in and back), Profile "My tickets" (`GET /me/tickets`).
  Admin tab "Tickets": Stripe status, settings, sales (buyer -> admin member page, qty, amount, code, Stripe link), totals,
  seats left / held, Refund, Close sales, CSV export (`GET /admin/tickets/csv`). Workflow `ops-ticket-check.yml` = live smoke test.
- GO-LIVE (2026-12-03): settings.json `ticketsLive` = true (live keys + live webhook events accepted). Saved key decides:
  test key -> admin-only sales (below); live key -> every signed-in member sees Buy (signed out -> sign in and back).
  `ticketDefaults` {from 2027-01-01, on, 5 USD, capacity 45, venue Kino42, time 19:30} = settings for public screenings
  dated on/after `from` with no saved TKCONF (`get_conf(defaults=...)`, `fromDefaults`); earlier screenings (Dec 2026)
  keep the Squarespace Reserve link. Metropolis saved with 19:00.
  "Hosted by" (2026-12-03): TKCONF.host, set in Admin -> Tickets settings (public screenings only; Intermission refused by
  sellable()); a save without the field keeps it. `GET /public/tickets` `hosts` {sid: name} (past too, sales on or off);
  the SPA appends "Hosted by <name>" / «Веде показ: <name>» to the screening note line (calendar + film page, `showNote`,
  skipped when the CSV note already says "hosted by", e.g. Paris, Texas) and the ticket email has the line in EN + UK.
  Discreet Charm 2027-01-06 host = Yulia Makogon (ops-ticket-setup MODE=host). Venue address (2026-12-03): TKCONF.address / addressUk / mapUrl (https only;
  a save without the fields keeps them), admin "Venue address" fieldset next to Venue; blank = `settings.json venues`
  default for the venue name (Kino42 = Kostiantynivska St 11B, Bursa hotel basement, Podil + Google Maps search link;
  `addressDefault` flags it). Public screenings only (sellable()). Shown in the ticket box head (before and after purchase)
  and My tickets as "Wed 6 Jan 2027, 19:30" + address + Map link (`fmtWhenShort`, `whereHtml`; My tickets uses the
  CURRENT screening settings, not the order snapshot), and at the top of the ticket email (When / Where / Map, Коли / Де /
  Мапа). The 4 Jan/Feb 2027 Kino42 screenings were saved with it via ops-ticket-setup MODE=address. Where Stripe sells, the Squarespace Reserve link is
  never shown (members in test mode see neither). After a purchase the ticket box shows "You have N ticket(s)" + "2 tickets · US$10.00 · Paid" + guests (no codes)
  first and a small "Buy more tickets" link (form hidden until clicked). Admin sales list labels test-mode orders.
- WAITING LIST (2026-12-03, public ticketed screenings; `kcs/tickets.py` docstring has the items). ONE seat counter
  SEATS/<sid> {taken, sold, resale}: taken = paid + checkout holds + waiting-list offers (atomic, never > capacity);
  sold = paid unreleased seats; resale = released, not yet resold. Join (`POST /me/tickets/waitlist {screeningId, qty 1-4}`,
  signed in, only when fewer seats are free than wanted; `{leave: true}` leaves / declines an offer) -> WAIT#<sid>/<sub>
  waiting|offered|bought|expired|left|removed. `process_waitlist` (after refunds, capacity saves, released holds, leaving,
  "I can't come", and the tick) expires overdue offers and offers free seats in queue order to the first request that fits
  (a bigger request keeps its place): seats reserved first (`_add_taken` with capacity), then waiting -> offered + email EN/UK
  (link = film page #tickets, sign-in required). Offer hold = 12 h, 2 h within 48 h of the start, 30 min on screening day,
  capped at sales close. Offer checkout (`offer: true`, qty <= offered): the OFFER holds the seats (hold item `offer`,
  releasing it frees nothing); an offer in an open checkout isn't expired. Unbought offered seats go back on purchase.
  Admin -> Tickets per screening: waiting list rows, Offer now (out of order, only if free; no auto-run first) / Remove.
- Tick: `tickets_tick` = sweep holds + process_waitlist for every upcoming ticketed screening. Runs from
  `.github/workflows/ticket-tick.yml` (cron */5, `aws lambda invoke {"kcsTick": true}`; the HTTP API can't send that event)
  and on page loads (`maybe_tick`, once a minute per container). An EventBridge rule would be more punctual but the deploy
  role has no events:* permission (granting it from CI was refused as self-escalation); Chad can add it in IAM if wanted.
- "I can't come" (`POST /me/tickets/cant-come {screeningId, orderId}`, paid, own, before sales close): order resale=listed,
  seats move taken/sold -> resale and are offered on. A purchase that makes sold + resale > capacity consumes resale seats
  (oldest listing first; `take_resale` + `allocate_resale`, conditional updates) and refunds the lister per seat (Stripe
  partial refund; last seat = the remainder; full = order refunded "resale" BEFORE Stripe so charge.refunded changes no
  seats; credit removed). Genuinely free seats sell first. Unsold = no refund, ticket and credit stay. No undo.
  NON-REFUNDABLE (Chad 2026-12-23): "I can't come" = the buyer DONATES the ticket, a courtesy. Orders released since then have
  `donated: True`: seats are offered on as before, but nobody is ever refunded and no "resold" email goes out (`resale_refund`);
  the credit goes once all its seats are taken. Only listings from before that date still refund per resold seat. Wording
  everywhere = non-refundable (ticket step, Terms, release email). The admin Refund button stays (Chad's call; a cancelled
  screening is refunded). Signed-out ticket box links "Already have a ticket? Sign in ..."; signed in with no order for it =
  `tk.notHere` (Squarespace tickets have no button).
- GUEST CHECKOUT (2026-12-03): `POST /public/tickets/checkout` (signed out; live key only; 6/IP/hour, `RATE` items) -> Stripe
  Checkout without customer_email, metadata guest=1. Webhook: buyer email -> `store.member_by_email` (sign-in or linked,
  Gmail-normalised) -> normal member order + credit; else order sub "" (GSI1 GUESTTICKETS#<email_key>) + PENDING#<email_key>
  credit (ref stripe-<session>; `claim_pending` now checks exact + email_key). GET /me/tickets attaches GUESTTICKETS orders of the
  member's emails. Cancel = `POST /public/tickets/release` (guest holds only). Ticket email adds the "See your badges ...
  sign in ... with this email or Google." line (EN/UK) for guest purchases. Waiting list and "I can't come" need sign-in.
  Admin sales rows: "Guest" badge + email.
- TEST MODE = ADMINS ONLY (2026-12-03): while the saved Stripe key isn't live, `GET /public/tickets` returns `testMode: true`,
  the site shows ticket boxes / Buy only to admins (`tkFor`), and `POST /me/tickets/checkout` refuses non-admins (403
  `test_mode_admin_only`). Members see the screening and the old Squarespace Reserve link as before.
- Workflow `ops-ticket-setup.yml` (`scripts/ops/ticket_ops.py`, temporary extra admin, removed afterwards): MODE=read (stored
  settings), setup (apply price/currency/capacity/time/venue to screenings), purchase (real test-mode Checkout paid with
  card 4242 by Playwright `scripts/ops/stripe_checkout_pay.js`, buyer = SES mailbox simulator address, waits for the webhook,
  checks order/admin list, refunds, deletes the test items).
- CINEPHILE HEADS-UP (2026-12-03; NOT a sales gate: checkout, holds and guest checkout never check it). Admin -> Tickets
  per screening "Public announcement (Kyiv)" (`announceAt` on TKCONF). `announce_tick` (in tickets_tick) sends once per
  screening when now is within 24 h before the announcement and sales are open (`send_headsup`: conditional HEADSUP/<sid>
  claim, SES EN/UK "You get first pick: <film>, <when>. Tickets are on sale now." + buy link, to Cinephile+ members =
  credit total >= the "Cinephile" tier min from the badge config (`cinephile_min`), minus newsOff; log
  HEADSUPLOG#<sid>/<sub>; Admin shows sent time + count). Saved < 24 h before the announcement -> warning
  `headsup_too_late`, HEADSUP.skipped = that time, never sent (a later time >= 24 h ahead re-arms it). Past announcement
  = never sent. Ticket box + ticket email line "Cinephiles (N+ screenings) hear about new screenings 24 hours early."
  (N from config; /public/tickets `cinephileMin`). `GET /admin/cinephiles/csv` (button in each screening's settings) =
  all Cinephile+ emails, name, credits, heads-up on/off.

## "Hosted by" (2026-12-04)
- TKCONF `host` (name shown) + optional `hostSub` (linked member). Any public screening, past or upcoming: admin box on the film
  page (`POST /admin/screening-host {screeningId, host, sub?, unlink?}`; same name saved again keeps the link; renaming in Admin ->
  Tickets drops it) with member search (`GET /admin/member-search?q=` name / internal name / email / Telegram). A host-only TKCONF
  item never turns off ticketDefaults. Never shows the internal name (a member with no display name needs a typed name).
- `/public/tickets` hosts {sid: name} + hostPids {sid: pid}; `hostHtml()` shows "Hosted by <name>" (linked to /member/<pid>)
  on the calendar (and Home next), film page, ticket box; archive cards show it as text; ticket email adds the profile link.
- HOST SEES THEIR SALES (Chad 2026-12-28): the member LINKED as host (hostSub; a plain typed name isn't enough) gets a "Your screening: tickets sold"
  box on the film page (`GET /me/host-sales?sid=`, 403 not_host for anyone else): sold / capacity + who (buyer name, guests, quantity), Stripe orders and
  Squarespace imports; "I can't come" buyers listed apart, not counted. NAMES ONLY: never email, phone, Telegram, amounts, codes, internal name.
- `/member/<pid>`: the profile shows About me + "Screenings hosted"; signed out or hidden profile -> `GET /public/host?id=` minimal
  host view (name, avatar, About me, hosted screenings) for members linked as a host only.
- About me: `bio` + optional `bioUk` (600 chars each, paragraphs kept), Profile (`/profile#about`) and admin "Edit member details".
- Hosts set 2026-12-04: Discreet Charm = Yulia Makogon, Metropolis = Dmytro Soloviov, Chungking Express = Asa, High Noon = Alberto,
  The Court Jester = Dasha Kov; The Third Man blank (ops-ticket-setup MODE=hosts / hostfind).

## Sign-in required to buy, two-step checkout, order fixes, morning-after (2026-12-04)
- SIGN-IN REQUIRED (Chad 2026-12-04, members club): `POST /public/tickets/checkout` = 401 sign_in_required. Signed out, the
  ticket box shows "Sign in to buy tickets" + "Members only: sign in once, stays signed in for a year" + full-width Continue with
  Google (next = the film page #tickets) + "or get a code by email" (/signin?next=). Legacy guest orders (sub "") still fulfil,
  attach to accounts by email (GUESTTICKETS#, PENDING# credits) and appear in My tickets; Admin -> Tickets has an
  "Orders without an account" filter. The guest "Why join" email section and the Guests view were removed.
- Step 1 of 2 (`.tk-step1`): full name (prefilled display name, required -> 400 name_required; sets the display name if the
  account has none), "Ticket goes to your account email", optional Telegram / WhatsApp (validated by `contact_fields`, saved to
  the profile), quantity, guests, newsletter box, "Continue to payment". Step 2 = Stripe Checkout with `customer_email` = the
  account email (locked) and metadata buyerName / contact; no Stripe custom fields. Order: `buyerName`, `contact`
  (`checkout_name` only as a fallback for old sessions). Sign-in page email field has a typo check ("Did you mean ...?",
  `TYPO_DOMAINS` / `emailTypo` in app.js).
- Ticket email (plain text) says "Ticket for <name>, sent to <email>." (EN/UK) and "Wrong email or name? Message us on Telegram:
  <link>" ONLY when `settings.json contactTelegram` is set (empty: no KCS Telegram contact link exists yet). No Reply-To (Chad
  must approve one). `POST /admin/tickets/preview-email {screeningId}` = [Preview] to the clicking admin.
- Order fixes (Admin -> Tickets, each order): "Edit buyer name/email" (`POST /admin/tickets/order {screeningId, orderId,
  buyerName?, email?, sub?}`: keeps `emailWas`; links to the member with that email or the given sub, moving the credit; guest
  pending credit moved to the new email; Stripe customer email updated when the PaymentIntent has a customer, else
  "no_customer" (receipt_email is never set: Stripe would send a receipt)) and "Resend ticket email" (`POST
  /admin/tickets/resend`, only to the order's current email, only on click; `resentAt`).
- Ticket swap (2026-12-16): workflow `ops-swap-order.yml` (`scripts/ops/swap_order.py` FROM, TO, MATCH buyer name/email, dry run
  by default) moves ONE paid order to another screening at the same price (TORDER, TPI, credit, hold; SEATS on both). No Stripe
  call, sends nothing. ORDER=<number> instead of MATCH moves a Squarespace ticket (imported credit on FROM -> paid order
  "sqsp-<number>" + seat + credit on TO; no Stripe payment behind it). Schedule change 2026-12-16: Metropolis moved 2027-01-20 -> 2027-10-27 (ops-move-screening, 10 orders,
  host Dmytro Soloviov moved with it); Ghost in the Shell on 2027-01-20; Oct 2027 = weekly 1927 month.
- "My ticket is missing": `ops-ticket-setup` MODE=buyercheck (read-only; HASH + SID + PUBKEY, details encrypted).
- One member, two accounts: `ops-merge-accounts.yml` (KEEP / DROP email hashes, dry run by default; deletes the near-empty account, the kept one
  takes its email + number; refuses if the dropped one holds anything). "Link another email" can't do this (409 in use).
- Ops: `ops-ticket-setup` MODE=orderfix (hash inputs only, see ticket_ops.py). Quiet ops invokes may carry `kcsAllow` = ONE
  extra address Chad approved for that request (used only for that resend).
- 2026-12-04 typo case: Koyaanisqatsi order bought with a mistyped .con address; fixed and resent to the buyer's own address
  (Chad approved) via MODE=orderfix.
- Morning-after (`kcs/morning.py` docstring has the items; `morning_tick` in tickets_tick): ON unless CONFIG/MORNING.off.
  Screenings 1-3 days old (day 1 only from 10:00 Kyiv), not skipped, re-checked hourly so late Squarespace imports still get
  one; MASENT#<sid>/<email_key> = once per person. Recipients (`morning_recipients`): public = members with a ticket credit
  (Stripe or Squarespace), guest Stripe buyers without an account, PENDING# imported tickets; Intermission = approved RSVPs
  (not no-show), worded only as "private screening". Excluded: newsletter unsubscribed/cleaned/bounced/complained, newsOff.
  Email: 1-5 star links `/rate?t=<token>&s=N` (MATOKEN, 45 days, random token: no secret needed) + "Help choose what we watch
  next" -> /future (+ the open poll for eligible voters) + "Read more about the film, including members' comments:" ->
  /film/<slug>#discussion (EN + UK; added 2026-12-10). `POST /public/rate {t, stars}`: member -> their rating (no attended
  check: the ticket proves it); no account -> PENDING#<email_key>/RATING#<slug>, moved by store.claim_pending on sign-up
  (never overwrites their own). Preview tokens never save. Admin: `POST /admin/morning {off}` | `{screeningId, skip}` |
  `{screeningId, action: preview}` (clicking admin) | `{..., action: send, confirm, count}` (past, after a preview, once).
- Members (2026-12-06): an approved member can drop their +1 ("My guest can't come", guest -> "", NOT guestDropped) but never
  add / rename one (409 guest_locked). The admin address gets `mail_seat_change` (seat count + who is waiting, oldest first)
  when a confirmed member cancels, drops their +1, or changes their note. No auto-approval from the waitlist: an approval
  email carries the private details, so it stays Chad's click.
- WHAT TO BRING (Chad 2026-12-10; `backend/kcs/bring.py`, data model in its docstring): Chad orders the main dish; guests
  bring sides. Fixed catalog `bring.CATALOG` (8 categories, ~55 items, EN + UK, each under about $10; keep item ids stable).
  Admin RSVP box "What guests bring" (top of each upcoming screening's box) (`POST /admin/rsvp-bring {screeningId, items: {id: qty <= 6}, custom: [{id?, label,
  qty}] (<= 12), note <= 600}` -> `BRINGCONF/<sid>`; `rsvp_admin_screening.bring` = conf, left, who brings what, catalog).
  Approved guests only (`/me/private-screenings` rsvp[sid].bring = note, still-free items, mine) pick ONE item: `POST /me/bring
  {screeningId, item | ""}`; a slot `BRING#<sid>/<item>#<n>` + `MEMBER#<sub>/BRING#<sid>` written in one conditional
  transaction (409 taken / already_picked). A picked slot disappears for everyone else; members never see who brings what.
  Cancel / decline / party 0 releases the pick (`bring.release` in rsvp.py). The approval email adds the note + "Pick one
  thing" link to /film/<slug>#bring when anything is asked for; already-approved guests: "Message everyone coming" has an
  "Insert 'bring something' message" button (Chad still sends it himself). Sends no email by itself.
- INVITE-ONLY private screenings (Chad 2026-12-12): `data/screenings.csv` column `invite_only` = "1" (Intermission rows).
  While upcoming, `split_public` marks them `private` (kept out of web/catalog.json; after the date they join the archive
  like any other). Invite list `RSVPINVITE#<sid>/<sub>` (`rsvp.invited / set_invite / can_see`): only invited members, or
  members with an RSVP item for it (e.g. added by the admin), get it from `/me/private-screenings`, see it in the RSVP view
  or can `POST /me/rsvp` (others: 400 bad_screening, as if it didn't exist). Admins see all. Admin RSVP box "Invite only"
  (`inviteOnly`, `invited`) with member search; `POST /admin/rsvp-invite {screeningId, sub, invite}` sends NOTHING (Chad sends
  the /film/<slug> link himself). PRIVATE INVITE LINK (Chad 2026-12-12, his preferred way): `/invite/<token>` (SPA route;
  signed out -> sign-in and back via kcs.next) -> `POST /me/invite {token}` puts the member on the invite list (upcoming
  invite-only only; 404 invite_invalid otherwise) -> film page #rsvp; they still request and Chad approves. Token items
  `RSVPINVLINK/<sid>` + `RSVPINVTOKEN/<token>`, created on first admin view (`inviteToken` in the admin box, Copy / Reset);
  `POST /admin/rsvp-invite-link {screeningId, reset}` = new token, old link dead. Sends nothing. Readable link name: `POST /admin/rsvp-invite-link {screeningId, name}` (e.g. christmas-feast-2026; `rsvp.set_invite_token`, `^[a-z0-9][a-z0-9-]{3,39}$`, not a route name; 409 token_taken), served at /<name> (SPA `vanity` route -> `GET /public/invite-check?t=` {ok} -> /invite/<name>; otherwise home). First one: 2026-12-25 A Christmas Carol (1951; Letterboxd slug scrooge-1951, UK title "Scrooge": NEVER call it Scrooge on the site, Chad 2026-12-12), catered Christmas dinner, link /christmas-feast-2026, 12 seats, arrive 18:00 / film 18:30 sharp / dinner ~20:00 (CSV note). Second: 2026-12-31 New Year's Eve Pre-Party (The Gold Rush), /new-years-eve-2026, arrive 19:30 / film 20:00; name set with ops-ticket-setup MODE=invitelink (SID, HOST = name; sends nothing).
- CLUB EMAILS = MEMBERSHIP (Chad 2026-12-12): ONE switch replaces the newsletter checkbox + "Email me KCS news". `/me`
  clubEmails = ok (newsletter contact subscribed) | off | blocked (bounced / complained / cleaned). `POST /me/club-emails
  {on}`: on = `newsletter.member_rejoin` (signed in = address proven: NO confirm email; blocked -> 409 club_email_blocked)
  + newsletter True + newsOff False; off = unsubscribed + newsOff True. GATE (`club_gate`, admins exempt): a NEW seat request,
  a +1 accept, ticket checkout and a waiting-list join need clubEmails ok -> else 409 club_emails_required /
  club_email_blocked. Note edits, cancels, "I can't come" are never gated. SPA `clubCheck()` pop-up (<dialog>) before those
  actions ("Turn club emails on and continue"; blocked -> change email on /profile#club) + `clubErr()` for the server's 409.
  Name prompt shows the membership line and joins never-listed addresses (no checkbox); the ticket step has no newsletter
  box. Unsubscribe page says it means leaving the club; the email unsubscribe link (and one-click header) also sets newsOff
  on the member; a confirm click sets newsOff False. Tests patch `lf.club_status` to "ok" (test_club_emails_gate stops it).
- +1 = ACCOUNT ONLY (Chad 2026-12-12): typed-in guest names are refused (`POST /me/rsvp` guest name != the current one ->
  400 guest_account_required; older requests keep theirs; removing is fine). A member with a pending request gets a
  single-use "+1 link" (`POST /me/rsvp-guest-link {screeningId, reset?}` -> token; /plusone/<token> SPA route, signed out ->
  sign-in and back). The guest (own account, contact rule) opens it: `POST /me/plusone {token}` = preview, `{token, accept}`
  = join (host RSVP item guest = their display name + guestSub; pointer `MEMBER#<guest>/RSVPGUEST#<sid>`; token deleted;
  refused: own_link, has_own_request, already_guest). Seats work as before (guest = 2nd seat). Approve -> guest also gets
  an admin credit ("RSVP guest") and the same approval email (`mail_decision(..., guest_of=host)`), from Chad's click.
  Guest view: rsvp[sid].guestOf {name, status} + "I can't come" (`{screeningId, leave}`; host keeps their seat; admin
  told if approved). Host cancel / drop guest / approve without guest / party size < 2 unlink the guest (credit removed).
  Linked guests can see invite-only screenings, pick "what to bring", and are included in "Message everyone coming" and
  the morning-after email. Admin card shows the +1 as a member link + contacts.
- NOTE LINKS (2027-01-02): a CSV `note` may link another film page as `[Title](/film/slug)` (`noteHtml` in app.js; nothing else is parsed). First use: My Dinner with Andre
  2027-01-03 ("The Appetizer", 10 seats, doors 18:30, film 19:00) <-> Discreet Charm 2027-01-06.
- EVENT TITLE (Chad 2026-12-12): optional `data/screenings.csv` column `event_title` = the SCREENING's own title (calendar,
  admin, emails use screening `title`); the film keeps its title; the film page shows the part before ":" above the film title
  while upcoming. `data/film_text.json` may also set a film `title` (beats Letterboxd: scrooge-1951 = "A Christmas Carol").
  Christmas 2026-12-25 = "Catered Christmas Dinner & Film: The Thin Man" (Chad swapped it in for A Christmas Carol that morning; data moved with ops-move-screening).
- /intermission PAGE (Chad 2026-12-15): permanent link listing EVERY upcoming private screening the member may see (calendar rows
  with Request a seat; signed out -> sign-in and back). VIP members also get the same list at the top of Home: `/me/private-screenings`
  returns `pin: true` for VIPs (only the flag, never the tier). Hold / ordinary members: no Home box.
- Hold / VIP (Chad 2026-12-07): admin-only member flag `MEMBER#<sub>/RSVPTIER {tier}` set by the Hold / VIP buttons on each
  RSVP card (`POST /admin/rsvp-tier {sub, tier: hold|vip|""}`, sends nothing). Hold = the member always SEES "waitlist" for a
  request (never told, no email; Chad can still approve by hand). VIP = a new request is approved at once WITH the normal
  approval email (address) when the seats it needs are free (`rsvp_new_request`; Chad approved this automatic email); full =
  stays a request. The admin request email notes HOLD / VIP. The admin member page has the VIP button too (2026-12-26; plus
  "Hold (undo)" when the member is on Hold; `GET /admin/member` member.tier). Tier is never in /me or any member-facing response.
