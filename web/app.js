/* KCS Members - single-page app (no build step). Path routes; CloudFront serves index.html for app paths. */
(function () {
  "use strict";

  // ---------------- i18n ----------------
  const STR = {
    en: {
      brand: "Kyiv Cinema Society",
      "nav.films": "Films", "film.coming": "Coming up", "cal.more": "more", "cal.less": "less",
      "hub.also": "Also coming up", "hub.badges": "Your badges",
      "pt.tickets": "Tickets", "pt.films": "Films and badges", "pt.settings": "Settings", "pt.public": "Your public profile", "pt.past": "Past tickets ({n})",
      "pt.seats": "Private screenings", "pt.lang": "Language", "pt.groups": "Club groups", "pt.badges": "All badges and how to earn them",
      "nd.rate": "How was {f}?", "nd.rateHint": "Tap a star. Only the average is shown.",
      "nd.line": "{f} in one line?", "nd.lineHint": "Members see your line and name, never your stars.", "nd.linePh": "One line is enough",
      "nd.talk": "Talk about {f}", "nd.talkHint": "A thought, a question, a favourite scene.", "nd.talkBtn": "Join the discussion",
      "nd.heart": "What should we screen next?", "nd.heartHint": "Ten films are auditioning for our screen today. Which would you come to see?", "nd.heartBtn": "Take the Screen Test", "nd.skip": "Not now",
      "rate.line": "Say it in one line?", "rate.lineSaved": "Your line is on the film page.",
      "nav.calendar": "Calendar", "nav.archive": "Archive", "nav.profile": "Profile", "nav.admin": "Admin",
      "nav.signin": "Sign in", "nav.signout": "Sign out",
      "soc.wa": "Join our WhatsApp group for updates", "soc.tg": "Join our Telegram channel for updates", "soc.ig": "Follow us on Instagram",
      "join.title": "Join the Kyiv Cinema Society", "join.lead": "World cinema classics in the original language, on a big screen in Kyiv, with good company. Pick a channel and you'll hear about every screening.",
      "join.waBtn": "Join on WhatsApp", "join.waHint": "Our group chat", "join.tgBtn": "Join on Telegram", "join.tgHint": "News and conversation", "join.igBtn": "Follow on Instagram", "join.igHint": "@kyivcinemasociety_org",
      "join.foot": "One is enough. Join all three if you like.",
      "footer.main": "kyivcinemasociety.org", "footer.privacy": "Privacy", "footer.terms": "Terms",
      "cal.title": "Upcoming screenings",
      "cal.lead": "Every screening you attend counts toward your member badge.",
      "cal.empty": "No screenings scheduled yet", "cal.emptyHint": "Check back soon.",
      "cal.reserve": "Reserve Seat", "cal.details": "About the film",
      "arc.title": "Archive",
      "arc.lead": "Every film the society has screened.",
      "arc.empty": "No films match", "arc.emptyHint": "Try clearing a filter.",
      "arc.search": "Search title or person", "arc.yearScreened": "Year screened", "arc.genre": "Genre",
      "arc.country": "Country", "arc.decade": "Decade", "arc.any": "All", "arc.clear": "Clear",
      "arc.count": "{n} films", "arc.count1": "1 film", "arc.browse": "Browse directors, actors and countries →",
      "arc.screenedTimes": "screened {n}×",
      "film.screened": "Screened", "film.upcoming": "Upcoming", "film.rating": "Letterboxd rating",
      "film.ratings": "{n} ratings", "film.runtime": "{n} min", "film.length": "Runtime", "film.cast": "Cast", "film.crew": "Crew",
      "film.countries": "Country", "film.languages": "Language", "film.genres": "Genre", "film.decade": "Decade",
      "film.notFound": "Film not found", "film.back": "← Archive",
      "role.director": "Director", "role.writer": "Writer", "role.cinematography": "Cinematography",
      "role.composer": "Composer", "role.editor": "Editor", "role.producer": "Producer",
      "tag.director": "Director", "tag.writer": "Writer", "tag.cinematography": "Cinematographer",
      "tag.composer": "Composer", "tag.editor": "Editor", "tag.producer": "Producer", "tag.actor": "Actor",
      "tag.genre": "Genre", "tag.country": "Country", "tag.language": "Language", "tag.decade": "Decade",
      "tag.studio": "Studio", "tag.notFound": "No KCS films with this tag",
      "tags.title": "Tags", "tags.lead": "Who and what the society has screened most.",
      "tags.directors": "Directors", "tags.actors": "Actors", "tags.countries": "Countries",
      "prof.title": "Your profile",
      "prof.lead": "Your name, contact and attendance.",
      "prof.signedOut": "Sign in to see your profile and badge.",
      "prof.name": "Name", "prof.email": "Email", "prof.telegram": "Telegram", "prof.telegramHint": "Optional, helps us recognise you.", "mem.noTelegram": "No Telegram",
      "prof.since": "Member since", "prof.save": "Save", "prof.saved": "Saved.",
      "prof.badTelegram": "Telegram: enter @username or a t.me link (5–32 letters, digits or underscores, starting with a letter).",
      "prof.attended": "Screenings attended", "prof.attendedSoon": "Attendance and badges arrive in a later update.",
      "adm.tab.overview": "Overview",
      "adm.tab.payments": "Payments",
      "adm.g.screenings": "Screenings",
      "adm.g.people": "People",
      "adm.g.comms": "Email",
      "adm.g.settings": "Settings",
      "adm.jump": "Admin section",
      "adm.d.overview": "What needs you, and what's coming up.",
      "adm.d.tickets": "Sales, buyers and waiting lists for public screenings.",
      "adm.d.rsvps": "Seat requests and guests for private screenings.",
      "adm.d.candidates": "Suggestions, confirmed films and polls.",
      "adm.d.members": "Everyone with an account. Click a row to open it.",
      "adm.d.claims": "Members asking for credit for a screening they attended.",
      "adm.d.activity": "What members have been doing.",
      "adm.d.discussions": "The latest posts on film pages.",
      "adm.d.newsletter": "Write, test and send the club newsletter.",
      "adm.d.badges": "Membership tiers and how many screenings each needs.",
      "adm.d.achievements": "Names and descriptions of the badges members can earn.",
      "adm.d.admins": "Who can use this area.",
      "adm.d.payments": "Stripe connection and automatic emails.",
      "adm.d.signin": "Google sign-in setup.",
      "ov.todo": "Needs you",
      "ov.clear": "All clear. Nothing is waiting for you.",
      "ov.next": "Coming up",
      "ov.requests": "{n} seat requests to answer", "ov.requests1": "1 seat request to answer",
      "ov.over": "Overbooked by {n}",
      "ov.claims": "{n} credit requests to approve", "ov.claims1": "1 credit request to approve",
      "ov.wait": "Waiting list: {n}. Free seats: {l}",
      "ov.all": "All ticketed screenings",
      "ov.sold": "{n} of {m} seats",
      "ov.soldN": "{n} seats",
      "ov.noSales": "Not sold here",
      "ov.fail": "Couldn't load {x}.",
      "adm.upcoming": "Upcoming",
      "adm.pastH": "Past",
      "adm.film": "Open film page",
      "ra.toAnswer": "{n} to answer",
      "ra.reqH": "Requests and guests",
      "ra.noteOpen": "Add a note to the email",
      "ra.over": "over by {n}",
      "ra.defTitle": "Text added to every approval email",
      "ta.waitN": "{n} waiting",
      "err.retry": "Try again",
      "err.loadNow": "This page didn't load. The connection may have dropped for a moment.",
      "adm.title": "Admin", "adm.lead": "Screenings, ticket imports and member credits.",
      "adm.denied": "This page is for KCS admins.",
      "adm.soon": "Admin tools arrive in the next update.",
      "in.title": "Sign in", "in.lead": "No password. We'll email you a one-time code.",
      "in.google": "Continue with Google", "in.or": "or use your email", "in.googleErr": "Google sign-in didn't work. Please try again, or use your email.", "in.googleLinked": "Google is now linked to your account. Signing you in…",
      "in.googleUnverified": "Google hasn't confirmed this email address. Please use your email instead.", "in.signingIn": "Signing you in…",
      "in.email": "Email", "in.send": "Email me a code", "in.code": "Code from the email",
      "in.codeSent": "We sent a code to {email}. It's valid for a few minutes.",
      "in.verify": "Sign in", "in.other": "Use a different email",
      "in.badCode": "That code didn't work. Check it, or request a new one.",
      "in.expired": "That code has expired. Request a new one.",
      "in.tooMany": "Too many attempts. Wait a few minutes and try again.",
      "in.notReady": "Email sign-in is being set up and will be available shortly.",
      "in.badEmail": "Enter a valid email address.",
      "in.error": "Something went wrong. Please try again.",
      "nav.home": "Home",
      "home.promptTitle": "Sign in to see your history",
      "home.promptText": "Members see the screenings they've attended, their badge and progress to the next tier.",
      "home.filter": "Search and filter →",
      "hub.title": "My KCS", "hub.hi": "Hi, {name}", "hub.welcome": "Welcome to KCS",
      "hub.addName": "Add your name to your profile →",
      "hub.badge": "Your badge", "hub.noBadge": "No badge yet",
      "hub.credits": "{n} screenings attended", "hub.credits1": "1 screening attended",
      "hub.toNext": "{n} more to {tier}", "hub.toNext1": "1 more to {tier}", "hub.topTier": "Top tier reached. Thank you!",
      "iv.title": "Intermission: private screenings", "iv.lead": "Small private screenings for members. Request a seat; every request is confirmed by the host.",
      "hub.next": "Next screening", "hub.allUpcoming": "All upcoming screenings ({n}) →",
      "hub.mine": "My screenings", "hub.noneYet": "No screenings yet",
      "hub.noneHint": "Ticket purchases are added by the organisers. Been to one already? Open the film and press “I was there”.",
      "hub.recent": "Recently screened", "hub.allFilms": "All films in the archive →",
      "hub.ticket": "ticket", "hub.honor": "I was there",
      "film.iWasThere": "I was there", "film.wasThere": "✓ I was there", "film.ticketed": "✓ Ticket",
      "film.signInToMark": "Sign in to mark the screenings you attended.",
      "film.claimErr": "Couldn't save. Please try again.",
      "adm.tab.orders": "Ticket import", "adm.tab.members": "Members", "adm.tab.badges": "Badges", "adm.tab.admins": "Admins",
      "ord.how": "Upload the orders export from Squarespace (Commerce → Orders → Download CSV). Re-uploading the same file is safe: each order line is credited once.",
      "ord.file": "Orders CSV", "ord.tooBig": "That file is over 5 MB.",
      "ord.counts": "{lines} line items: {new} new, {already} already imported, {refunded} refunded, {no_email} without an email.",
      "ord.products": "Products", "ord.mapHelp": "Choose the screening each product is a ticket for. You only need to do this once per product.",
      "ord.product": "Product", "ord.lines": "Lines / tickets", "ord.new": "New", "ord.screening": "Screening",
      "ord.unmapped": "— choose a screening —", "ord.ignore": "Not a ticket (ignore)",
      "ord.saveMap": "Save mapping", "ord.import": "Save mapping and import", "ord.saved": "Mapping saved.",
      "ord.result": "Imported {tickets} ticket(s): {credited} order line(s) credited to {members} member(s), {held} held until those emails sign up. Skipped: {duplicates} already imported, {unmapped} not mapped, {ignored} ignored, {refunded} refunded.",
      "ord.unmappedList": "Not imported because the product isn't mapped yet:",
      "mem.summary": "{n} members. {p} ticket credit(s) waiting for their email to sign up.",
      "mem.search": "Search name, email or Telegram", "mem.name": "Name", "mem.email": "Email", "mem.telegram": "Telegram",
      "mem.credits": "Credits", "mem.badge": "Badge", "mem.joined": "Joined",
      "mem.history": "Credit history", "mem.date": "Screening", "mem.source": "Source", "mem.details": "Details",
      "mem.delete": "Delete", "mem.confirmDelete": "Delete this credit?",
      "mem.adjust": "Adjust credits", "mem.n": "Credits (+/-)", "mem.note": "Reason", "mem.add": "Add adjustment",
      "mem.none": "No credits yet.",
      "src.ticket": "Ticket", "src.honor": "I was there", "src.qr": "QR check-in", "src.manual": "Manual",
      "bdg.help": "A member's badge is the highest tier whose minimum they've reached. One credit per ticket or “I was there”.",
      "bdg.min": "From (credits)", "bdg.en": "Name (EN)", "bdg.uk": "Name (УК)", "bdg.add": "Add tier", "bdg.remove": "Remove",
      "bdg.save": "Save tiers", "bdg.saved": "Tiers saved.", "bdg.bad": "Each tier needs a unique minimum of 1 or more and an English name.",
      "adm2.help": "Admins can import tickets, edit badges and adjust credits.",
      "adm2.bootstrap": "{n} built-in admin(s) from the site configuration (can't be removed here).",
      "adm2.email": "Email", "adm2.add": "Add admin", "adm2.remove": "Remove", "adm2.cantSelf": "You can't remove yourself.",
      "adm2.board": "Show on leaderboard", "adm2.orderMail": "Email me new orders", "adm2.replyTo": "Ticket replies go to me",
      "adm2.flagSaved": "Saved. \"Ticket replies go to me\" = Reply-To on every ticket email (one admin at a time).", "adm2.boardSaved": "Saved. Admins are off the leaderboard unless this is ticked (bootstrap admins always off).",
      "adm.saveErr": "Couldn't save: {e}",
      "film.special": "Special screening (not counted toward badges)", "hub.special": "special",
      "film.invitation": "Private screening", "film.private": "Private screening", "film.credited": "✓ Attended", "miss.btn": "I missed it", "miss.did": "You missed this one", "miss.undo": "I was there after all", "miss.err": "That didn't save. Please try again.", "miss.admin": "Said they missed: {f}", "src.admin": "Added by admin",
      "mem.creditShow": "Credit a screening", "mem.pickShow": "Choose a screening", "mem.addShow": "Add attendance",
      "ach.title": "Achievements", "ach.earned": "{n} of {m} earned", "ach.locked": "Locked",
      "ach.progress": "{v} / {t}", "ach.seeAll": "See all achievements →",
      "ach.statFilms": "Films seen", "ach.statCountries": "Countries", "ach.statDecades": "Decades",
      "av.title": "Your picture", "av.help": "Upload a photo (JPG, PNG or WebP, up to 5 MB). We crop it to a square. Or pick one of our illustrated characters.",
      "av.upload": "Upload a photo", "av.reset": "Use the default", "av.pick": "Or choose a character",
      "av.saved": "Picture updated.", "av.badType": "Use a JPG, PNG or WebP image.", "av.tooBig": "That image is over 5 MB.",
      "av.err": "Couldn't update your picture. Please try again.", "av.working": "Uploading…",
      "av.projectionist": "Projectionist", "av.usher": "Usher", "av.director": "Director", "av.critic": "Film critic",
      "av.screenwriter": "Screenwriter", "av.starlet": "Starlet", "av.cinematographer": "Cinematographer", "av.popcorn": "Popcorn seller",
      "pp.title": "Private photo (admins only)", "pp.help": "Only admins can see this photo. It is never shown to the member or on the public site.",
      "pp.upload": "Upload private photo", "pp.replace": "Replace", "pp.remove": "Remove", "pp.none": "No private photo yet.",
      "pp.confirm": "Remove this private photo?",
      "adm.tab.achievements": "Achievements",
      "ach2.help": "Rules (thresholds, directors, dates) live in config/achievements.json. Here you can rename or switch achievements off.",
      "ach2.on": "On", "ach2.rule": "Rule", "ach2.save": "Save achievements", "ach2.saved": "Achievements saved.",
      "err.account": "You're signed in, but we couldn't load your account just now. Please refresh the page in a minute.",
      "seen.elsewhere": "Seen elsewhere", "seen.elsewhereOn": "✓ Seen elsewhere", "seen.kcs": "✓ Seen at KCS",
      "seen.title": "Films seen", "seen.of": "{n} of {m} films ({p}%)", "seen.split": "{k} at KCS · {e} elsewhere",
      "seen.filter": "Seen", "seen.yes": "Seen", "seen.no": "Not seen yet", "seen.notYet": "See what you haven't seen yet",
      "seen.hint": "“Seen elsewhere” counts toward this % only, never toward credits, badges or achievements.",
      "seen.err": "Couldn't save. Try again.",
      "ord.allOnDate": "all {n} screenings that day", "ord.progress": "Importing… {n} of {m} lines done",
      "rt.members": "KCS members ★ {a} ({n})", "rt.letterboxd": "Letterboxd ★ {a}", "rt.yours": "Your rating",
      "rt.remove": "Remove", "rt.clear": "Clear", "rt.rateN": "Rate {n} of 5", "rt.saved": "Saved ✓", "rt.cleared": "Rating removed", "rt.youRated": "You rated", "rt.only": "Members who attended a KCS screening of this film can rate it.",
      "rt.star": "{n} stars", "rt.err": "Couldn't save your rating. Try again.", "rt.rateIt": "Rate it",
      "rt.rateLead": "How was it? Only averages are shown; your rating stays private.",
      "rt.top": "Members' top 10", "rt.sort": "Sort", "rt.sortRecent": "Recently screened", "rt.sortRated": "Highest rated by members",
      "nav.candidates": "Next films", "cand.title": "Films we haven't screened yet", "cand.lead": "Candidates for future KCS screenings. Tick the ones you want to see.",
      "cand.want": "Want to see", "cand.wantOn": "✓ Want to see", "cand.wants": "{n} want to see", "cand.wants1": "1 wants to see",
      "cand.empty": "No candidates yet", "cand.badge": "Candidate", "cand.signIn": "Sign in to mark the films you want to see.",
      "poll.title": "Vote: what should we screen next?", "poll.closes": "Voting closes {d}", "poll.vote": "Vote", "poll.yours": "Your vote",
      "poll.change": "You can change your vote until it closes.", "poll.closed": "Poll closed {d}", "poll.votes": "{n} votes", "poll.votes1": "1 vote", "poll.signIn": "Sign in to vote.",
      "poll.results": "Results", "poll.lastResult": "Last vote",
      "adm.tab.candidates": "Future Films", "admc.wanted": "Most wanted", "admc.film": "Film", "admc.n": "Want to see",
      "admc.newPoll": "New poll", "admc.pick": "Pick 3 or 4 candidates", "admc.closes": "Closes (last voting day)", "admc.create": "Create poll",
      "admc.polls": "Polls", "admc.open": "open", "admc.closedLbl": "closed", "admc.delete": "Delete", "admc.confirm": "Delete this poll and its votes?",
      "admc.created": "Poll created.", "admc.pickErr": "Pick 3 or 4 films and a closing date (today or later).",
      "rv.title": "Members' one-liners", "rv.yours": "Your one-liner (optional, max 280 characters)", "rv.save": "Save", "rv.delete": "Delete",
      "rv.saved": "Saved.", "rv.none": "No one-liners yet.", "rv.member": "KCS member", "rv.hidden": "Hidden by an admin", "rv.hide": "Hide",
      "rv.unhide": "Show", "rv.err": "Couldn't save. Try again.", "rv.rateFirst": "Rate the film first, then add a one-liner.",
      "dc.title": "Discussion", "dc.lead": "Notes, links and thoughts from KCS members.", "dc.empty": "No posts yet. Start the conversation.",
      "dc.placeholder": "Share your thoughts, notes or links…", "dc.post": "Post", "dc.reply": "Reply", "dc.replyPh": "Write a reply…",
      "dc.cancel": "Cancel", "dc.edit": "Edit", "dc.save": "Save", "dc.delete": "Delete", "dc.confirmDelete": "Delete this post?",
      "dc.edited": "edited", "dc.deleted": "[deleted]", "dc.hostNotes": "Host notes", "dc.hidden": "Hidden by an admin",
      "dc.pin": "Pin", "dc.unpin": "Unpin", "dc.hide": "Hide", "dc.unhide": "Show", "dc.member": "KCS member",
      "dc.locked": "Mark “I was there” above to join the discussion.", "dc.signIn": "Sign in to read the discussion.",
      "dc.err_rate_limited": "You've posted a lot in the last hour. Please try again a bit later.", "dc.err_too_long": "That's too long (max {n} characters).",
      "dc.err_empty": "Write something first.", "dc.err": "Couldn't save. Try again.",
      "adm.tab.activity": "Activity", "act.digestOn": "Daily email to {to}: yesterday's activity, after {h}:00 Kyiv", "act.last": "Last sent: {d} ({n} actions)",
      "act.none": "Nothing that day.", "act.all": "All", "act.g.tickets": "Tickets", "act.g.seats": "Private screenings", "act.g.future": "Future Films",
      "act.g.films": "Ratings, reviews, posts", "act.g.attendance": "I was there", "act.g.members": "Members", "act.g.other": "Other",
      "act.days": "Show", "act.d7": "7 days", "act.d30": "30 days", "act.lead": "What members did on the site (admins' own actions aren't listed).",
      "adm.tab.discussions": "Discussions", "ad.none": "No posts yet.", "ad.film": "Film", "ad.author": "Author", "ad.post": "Post", "ad.when": "When", "ad.reply": "reply", "ad.pinned": "pinned",
      "em.title": "Emails", "em.signin": "Sign-in email", "em.linked": "Linked emails", "em.none": "No linked emails.", "em.add": "Link another email",
      "em.link": "Link", "em.remove": "Unlink", "em.help": "Tickets bought with a linked email (and any held for it) count for this member.",
      "em.inUse": "That email belongs to another member.", "em.bad": "That doesn't look like an email address.",
"poll.endsIn": "Closes in {t}", "poll.hiddenRes": "Results are revealed when voting closes.", "poll.target": "The winner screens on {d}.", "poll.chose": "Members chose: {f}", "poll.tie": "Members' vote tied: {f}", "poll.noVotes": "No votes were cast.", "cd.d": "{n}d", "cd.h": "{n}h", "cd.m": "{n}m", "cd.soon": "less than a minute",
      "admc.closesAt": "Voting closes (Kyiv time)", "admc.target": "Target screening date for the winner", "admc.createScreening": "Create screening: {f} on {d}", "admc.screeningAdded": "Screening added ({s}). It appears on the site after the next deploy (nightly, or run Deploy).", "admc.mailSent": "Results emailed {d}", "admc.winner": "Winner: {f}", "admc.tiePick": "Tie: create the screening for", "admc.date": "Date", "admc.err_bad_closes": "Pick a closing time in the future.", "admc.err_bad_target": "The target date must be on or after the closing date.",
      "ta.announce": "Public announcement (Kyiv; Cinephiles get a heads-up email 24 hours before)", "ta.hsSent": "Cinephile heads-up sent {d} to {n} member(s).", "ta.hsSkipped": "No Cinephile heads-up: the announcement was less than 24 hours away when saved.", "ta.hsPending": "Cinephile heads-up goes out {d} (if sales are open then).", "ta.hsSending": "Cinephile heads-up is sending…", "ta.warn_headsup_too_late": "Saved. The announcement is less than 24 hours away, so no Cinephile heads-up will be sent.", "ta.cinephiles": "Export Cinephiles CSV (Mailchimp)",
      "nl.label": "Send me the weekly KCS newsletter (screenings and events). Unsubscribe anytime.", "club.join": "Kyiv Cinema Society is a members' club. Membership includes club emails: screenings, Intermission invitations and a weekly note.", "club.switch": "Club emails (screenings, Intermission invitations, weekly note)", "club.switchHelp": "Part of membership. Turning them off means leaving the club: you won't be able to request Intermission seats or buy tickets until you turn them back on.", "club.offConfirm": "Turn off club emails? That means leaving the club: you won't be able to request Intermission seats or buy tickets until you turn them back on.", "club.on": "Club emails are on. Welcome back!", "club.off": "Club emails are off.", "club.gateTitle": "Club emails are part of membership", "club.gateText": "Kyiv Cinema Society is a members' club, and club emails (screenings, Intermission invitations and a weekly note) come with membership. Yours are turned off at the moment. Turn them back on to continue.", "club.gateBtn": "Turn club emails on and continue", "club.notNow": "Not now", "club.blocked": "Emails to {e} can't be delivered (the address bounced or was marked as spam). Please change your email on your profile, then try again.", "club.toProfile": "Go to my profile", "club.err": "Couldn't turn club emails on. Please try again.",
      "nl.kept": "This address was unsubscribed earlier. We've emailed you a link: click it to confirm and you're back on the list.",
      "adm.tab.newsletter": "Newsletter", "nla.title": "Newsletter list", "nla.empty": "No contacts yet: import the Mailchimp export below.",
      "nla.st.subscribed": "Subscribed", "nla.st.pending": "Waiting to confirm", "nla.st.unsubscribed": "Unsubscribed", "nla.st.cleaned": "Cleaned (bad address)",
      "nla.st.bounced": "Bounced", "nla.st.complained": "Marked as spam", "nla.sender": "Sender", "nla.prod": "Production access", "nla.sandbox": "Sandbox",
      "nla.quota": "Sent in the last 24 h: {s} of {m} · max {r}/s", "nla.lastImport": "Last import", "nla.csv": "Download contacts (CSV)",
      "nla.rules": "Only people who opted in get the newsletter. Unsubscribed, cleaned, bounced and spam-complaint addresses are never emailed, even if they tick the box again: they get a confirmation link and only come back if they click it. Every email has a one-click unsubscribe link.",
      "nla.impTitle": "Import Mailchimp export", "nla.impHelp": "Upload Mailchimp's audience export (.zip) or its CSV files (subscribed / unsubscribed / cleaned). You see a dry run first; nothing is saved and nobody is emailed. Only email, names, tags, status and dates are kept (no IP addresses or locations).",
      "nla.impFiles": "Export .zip or CSV files", "nla.impPreview": "Dry run", "nla.dry": "Dry run (nothing saved yet)", "nla.matched": "{n} match a member account",
      "nla.dryMore": "Already on our list: {a}. Site sign-ups that will join too: {s}. Invalid rows skipped: {i}.", "nla.ignored": "Ignored files: {f}.",
      "nla.conflicts": "{n} conflict(s): suppression always wins.", "nla.noConflicts": "No conflicts.", "nla.site": "Site", "nla.result": "Result",
      "nla.impCommit": "Import {n} contacts", "nla.impConfirm": "Import {n} contacts now? This sends no email.", "nla.imported": "Imported {n} contacts; {s} site sign-ups added.",
      "nla.newTitle": "New newsletter", "nla.editTitle": "Newsletter draft", "nla.subject": "Subject", "nla.bodyEn": "English", "nla.bodyUk": "Ukrainian",
      "nla.mdHelp": "Formatting: # Heading, ## Subheading, **bold**, *italic*, [link text](https://...), - list item, ![](https://image) on its own line, [[Button text|https://...]] on its own line for a button.",
      "nla.image": "Insert image", "nla.uploading": "Uploading…", "nla.imgDone": "Image inserted.", "nla.imgFail": "Couldn't upload that image.",
      "nla.screenings": "Add the upcoming screenings (with ticket links)", "nla.save": "Save draft", "nla.saved": "Draft saved.", "nla.delete": "Delete draft", "nla.delConfirm": "Delete this draft?",
      "nla.preview": "Send [Preview] to {to}", "nla.previewSent": "Preview sent to {to}.", "nla.previewed": "Preview sent {d}. Any change needs a new preview.",
      "nla.previewFirst": "Send yourself a preview first; then you can send it to everyone.", "nla.sendN": "Send to {n} subscribers",
      "nla.sendConfirm": "Send \"{s}\" to {n} subscribers now? This can't be undone.", "nla.countChanged": "The number of subscribers changed. Check the new number and click Send again.",
      "nla.at": "or at (Kyiv)", "nla.schedule": "Schedule", "nla.schedConfirm": "Schedule this newsletter for {d} (Kyiv) to the subscribers at that time (now {n})?", "nla.scheduled": "Scheduled.",
      "nla.scheduledFor": "Scheduled for {d} ({n} subscribers when scheduled).", "nla.unschedule": "Cancel schedule",
      "nla.progress": "Sending… {s} sent, {r} to go. Keep this page open (if you close it, sending continues every 5 minutes).", "nla.done": "Sent to {n} subscribers.",
      "nla.sendingNow": "Sending \"{s}\": {n} of {t}.", "nla.resume": "Continue sending", "nla.sending": "sending",
      "nla.past": "Past newsletters", "nla.when": "Sent", "nla.sent": "Delivered to SES", "nla.bounces": "Bounces", "nla.complaints": "Spam reports", "nla.unsubs": "Unsubscribes",
      "nla.failed": "{n} failed", "nla.none": "None yet.", "nla.statsHelp": "Bounces and spam reports come from SES's suppression list and are checked every 10 minutes.",
      "amn.title": "Newsletter", "amn.choice": "Choice", "amn.yes": "Opted in", "amn.no": "Opted out", "amn.unset": "Never chose", "amn.status": "List status", "amn.notIn": "Not on the list", "amn.mc": "Mailchimp export",
      "tk.cinephile": "Cinephiles ({n}+ screenings) hear about new screenings 24 hours early.", "prof.news": "Email me KCS news (Cinephile heads-ups, my yearly recap)",
      "rcc.title": "Your {y} at KCS", "rcc.count": "{n} screenings this year", "rcc.count1": "1 screening this year", "rcc.none": "Your year in film, badges and favourites.", "rcc.btn": "See your year →", "rcc.profile": "Your {y} recap", "rcc.profileTitle": "Your year at KCS",
      "rc.share": "Share", "rc.stories": "Download for Stories (1080×1920)", "rc.shareText": "My {y} at Kyiv Cinema Society", "rc.hiddenNote": "Your profile is hidden, so this link only works for you. Turn off “Hide my profile” in Profile to share it.", "rc.twin": "Cinema Twin", "rc.films2": "films seen", "rc.topBadge": "Top badge",
      "rcm.title": "Admin: recap email", "rcm.help": "Step 1 sends a [Preview] to your own address. Step 2 appears after that and sends the {y} recap to every member with {y} screenings (members who turned off KCS news are skipped; nobody gets it twice).", "rcm.preview": "Send [Preview] to me", "rcm.previewSent": "Preview sent {d}. Check it, then:", "rcm.all": "Send to all members", "rcm.confirm": "Send the {y} recap email to all members now? This can't be undone.", "rcm.progress": "Sending… {s} sent so far", "rcm.done": "Sent to {n} member(s), finished {d}.",
      "rc.title": "Your {y} at KCS", "rc.titleOf": "{name}'s {y} at KCS", "rc.link": "Your {y} recap →", "rc.screenings": "screenings",
      "rc.pct": "of the year's screenings", "rc.films": "Films", "rc.top": "Top pick", "rc.zub": "at Zubyria", "rc.inter": "private screenings",
      "rc.badge": "Badge", "rc.badges": "Achievements earned", "rc.none": "No KCS screenings this year yet.",
      "rc.public": "Make this recap public", "rc.publicHelp": "Off by default. When on, anyone with the link can see this page (name, avatar and the films above).",
      "rc.shareLink": "Share link", "rc.copy": "Copy link", "rc.copied": "Link copied.", "rc.image": "Download image (1080×1350)",
      "rc.notFound": "This recap isn't public.", "rc.newBadge": "New this year",
      "nav.future": "Future Films", "fut.title": "Future Films", "fut.lead": "Films KCS hasn't screened yet. Help choose what's next in the Screen Test, and heart films to keep your own list.",
      "fut.coming": "Coming up", "fut.comingLead": "Confirmed for a future KCS screening (tickets not on sale yet).", "fut.mostWanted": "Most wanted",
      "st.title": "Screen Test", "st.lead": "Ten films are auditioning for our screen today. Which would you come to see?",
      "st.from": "Chosen from our shortlist and members' suggestions. You get your own random ten every day.",
      "st.yes": "I'd come", "st.no": "Not for me", "st.progress": "{n} of {t}", "st.done": "That's a wrap for today. Ten new films tomorrow.",
      "st.finished": "You've seen every film on the shortlist. New ones appear as members suggest them.", "st.err": "That didn't save. Please try again.",
      "st.signIn": "Sign in to take the Screen Test", "st.owner": "Only you see this: your answers aren't counted, because your hearts choose the shortlist.",
      "st.ranking": "See the ranking", "sta.title": "Screen Test ranking", "sta.help": "Share of members who'd come, once a film has {min} answers. Only you see this. {n} films on the shortlist; your own answers aren't counted.",
      "sta.pct": "Would come", "sta.answers": "Answers", "sta.why": "On the shortlist because", "sta.owner": "your heart", "sta.member": "suggested", "sta.hearts": "3+ hearts",
      "sta.none": "No film has {min} answers yet.", "sta.waiting": "Not enough answers yet ({n})",
      "fut.all": "All films", "fut.mine": "My list", "fut.mineEmpty": "Nothing on your list yet. Tap ♥ on any film.", "fut.signInMine": "Sign in to keep your own list.",
      "fut.search": "Search title, director or actor", "fut.decade": "Decade", "fut.sort": "Sort", "fut.sortRandom": "Shuffle (new every day)",
      "fut.sortWanted": "Most wanted", "fut.sortYearNew": "Year (newest)", "fut.sortYearOld": "Year (oldest)", "fut.sortRating": "Letterboxd rating",
      "fut.count": "{n} films", "fut.more": "Show more", "fut.heart": "Want to see", "fut.heartOn": "On your list", "fut.badge": "Future Films",
      "fut.confirmedBadge": "Coming up", "fut.adminConfirm": "Mark as coming up", "fut.adminUnconfirm": "Unmark coming up", "fut.adminRemove": "Remove from Future Films",
      "fut.removed": "Removed.", "fut.pending": "Poster and details arrive with the next deploy.",
      "fs.title": "Suggest a film", "fs.hint": "Paste a Letterboxd film link. Films rated {r}+ on Letterboxd, up to {n} a week.",
      "fs.listed": "Already on Future Films.", "fs.listedHeart": "Already on Future Films. Tap ♡ to add it to your list.", "fs.listedMine": "Already on Future Films, and you've hearted it.",
      "fs.screenedNote": "KCS has already screened this one.", "fs.view": "View film",
      "fs.hint2": "Type a film's title (English or Ukrainian). Films rated {r}+ on Letterboxd, up to {n} a week.", "fs.q": "Film title", "fs.search": "Search",
      "fs.searching": "Searching…", "fs.none": "No films found. Try adding the year (e.g. Stalker 1979), or paste a Letterboxd link below.",
      "fs.more": "Not the one? Add the year to your search, or paste a Letterboxd link below.", "fs.orLink": "Or paste a Letterboxd link",
      "fs.add": "Add", "fs.st_listed": "On Future Films", "fs.st_screened": "Already screened", "fs.st_pending": "Waiting for rating check",
      "fs.st_unavailable": "Can't be added", "fs.st_low_rating": "Letterboxd rating below {r}", "fs.st_no_rating": "No Letterboxd rating yet",
      "fs.err_search_failed": "Search isn't working right now. Try again in a minute, or paste a Letterboxd link.",
      "fs.err_short_link_failed": "Couldn't open that short link. Search by title instead.",
      "fs.url": "Letterboxd link", "fs.btn": "Add to Future Films", "fs.locked": "Attend {need} screenings to suggest films (you have {have}).",
      "fs.added": "Added: {t}. Poster and details arrive with the next site update.",
      "fs.pendingOk": "Thanks! We couldn't reach Letterboxd just now, so we'll check the rating of {t} overnight. If it's {r} or higher, it appears on Future Films.",
      "fs.err_bad_url": "Paste a letterboxd.com/film/... link.", "fs.err_already_screened": "KCS has already screened that film.",
      "fs.err_already_listed": "That film is already on Future Films.", "fs.err_already_pending": "That film is already waiting for its rating check.",
      "fs.err_not_allowed": "That film can't be added.", "fs.err_weekly_limit": "You've added {n} films this week. Try again in a few days.",
      "fs.err_low_rating": "Letterboxd rating {a}: below the club's {r} minimum.", "fs.err_no_rating": "That film has no Letterboxd rating yet, so it can't be added.",
      "fs.by": "Suggested by {n}", "fs.byMember": "a member", "fs.rm": "Remove", "fs.rmQ": "Remove this film?", "fs.rmYes": "Yes, remove", "fs.cancel": "Cancel",
      "admf.sugg": "Member suggestions", "admf.suggNew": "{n} added in the last 7 days", "admf.suggBy": "By", "admf.suggWhen": "Added", "admf.suggStatus": "Status",
      "admf.st_live": "On Future Films", "admf.st_pending": "Waiting for rating check", "admf.st_removed": "Removed", "admf.st_rejected": "Rejected",
      "admf.rej_low_rating": "rating too low", "admf.rej_no_rating": "no rating", "admf.rej_lookup_failed": "Letterboxd unreachable",
      "admf.add": "Add a film", "admf.url": "Letterboxd URL (e.g. https://letterboxd.com/film/perfect-days-2023/)", "admf.addBtn": "Add",
      "admf.added": "Added: {t}", "admf.badUrl": "Paste a letterboxd.com/film/... link.", "admf.screened": "KCS has already screened that film.",
      "admf.confirmed": "Coming up (confirmed)", "admf.removed": "Removed films", "admf.restore": "Restore", "admf.pollSearch": "Add another film to the poll",
      "rt.locked": "Mark “I was there” (or link your ticket) to rate this film.", "rt.lockedShort": "Mark “I was there” first", "rt.signIn": "Sign in to rate films you saw at KCS.",
      "rc.fromList": "from your Future Films list screened",
      "att.title": "Attendance (admin-granted)", "att.help": "Tick screenings this member attended without a ticket (hosts, guests, comps). Separate from tickets; re-imports never change it.",
      "att.all": "Tick all", "att.none": "Untick all", "att.save": "Save attendance", "att.saved": "Saved: {g} granted, {r} revoked.", "att.ticket": "ticket", "att.honor": "I was there",
      "vote.locked1": "Come to one screening and you can vote.", "vote.locked": "Attend {need} screenings to vote (you have {have})",
      "req.request": "Request credit", "req.pending": "Pending approval", "req.cancel": "Cancel request",
      "req.help": "No ticket on record yet, so an admin confirms attendance first.", "rt.pending": "Your credit for this film is pending approval; you can rate it once it's confirmed.",
      "rt.request": "Request credit for a screening first; you can rate once an admin confirms it.",
      "adm.tab.claims": "Pending credits", "pc.none": "No pending credit requests.", "pc.member": "Member", "pc.screening": "Screening", "pc.asked": "Requested",
      "pc.approve": "Approve", "pc.reject": "Reject", "pc.approveSel": "Approve selected", "pc.rejectSel": "Reject selected", "pc.done": "Done: {n}.",
      "flag.silent": "Silent", "flag.bw": "Black & white", "flag.admin": "Admin: film flags (used by badges and Future Films filters)",
      "fut.flagAny": "Any", "fut.flagFilter": "Type", "fut.onlySilent": "Silent films", "fut.onlyBw": "Black & white",
      "att2.title": "Attendance", "att2.summary": "Attended {n} screenings: {x} by ticket, {y} I was there, {z} admin-granted, {p} pending",
      "att2.attended": "Attended", "att2.none": "No attended screenings yet.", "att2.ticket": "Ticket", "att2.honor": "I was there", "att2.admin": "Admin",
      "att2.remove": "Remove", "att2.confirmRemove": "Remove this attendance credit?", "att2.upcoming": "Tickets for upcoming screenings (count once the date passes): {n}",
      "att2.pending": "Pending requests", "att2.add": "Add attendance (no ticket)", "att2.addHelp": "Screenings this member has no credit for. Tick the ones they attended without a ticket (hosts, guests, comps) and save.",
      "att2.allAttended": "This member has a credit for every past screening.", "att2.save": "Save", "att2.saved": "Added {n}.",
      "mn.title": "Name", "mn.save": "Save name", "mn.saved": "Name saved.",
      "lb.title": "Leaderboard", "lb.all": "All time", "lb.year": "This year", "lb.screenings": "screenings", "lb.member": "KCS member",
      "lb.you": "You", "lb.yourRank": "Your rank: #{r} with {n} screenings", "lb.empty": "No one on the leaderboard yet.",
      "lb.optedOut": "You're hidden from the leaderboard (Profile).", "lb.optIn": "Show me on the leaderboard",
      "lb.optHelp": "Shows your first name, last initial, avatar, badge and screening count to signed-in members.",
      "dn.title": "Choose a display name", "dn.hint": "Shown to other members. A first name or nickname is fine.", "dn.save": "Save",
      "dn.later": "Not now", "dn.block": "Please choose a display name to continue. You can change it later on your Profile.", "dn.required": "Please enter a display name.", "in.internal": "Internal name (admin only)",
      "in.internalHelp": "Only admins see this. It never replaces the member's own display name.", "in.saved": "Internal name saved.",
      "mp.section": "Your public profile", "mp.hide": "Hide my profile", "mp.publicHelp": "Your profile is visible to signed-in members only, never public: display name, avatar, badge, screening count, badges, bio, favourite films, Future Films hearts and the films you've seen at KCS. Your yearly recap is also shareable: anyone with its link can see it. Tick to hide both.", "mp.films": "Films seen at KCS",
      "mp.bio": "About me", "mp.bioUk": "About me in Ukrainian (optional)", "mp.bioUkAdd": "Add a Ukrainian version (optional)", "mp.bioUkHelp": "Shown to people browsing the site in Ukrainian. Leave it empty and they see the text above.", "mp.bioHelp": "Up to 600 characters. Shown on your member profile (and next to screenings you host).", "mp.hosted": "Screenings hosted", "mp.hostView": "Host", "mp.favs": "Favourite films (up to 4)", "mp.favAdd": "Add a film (KCS screenings or Future Films)", "mp.favRemove": "Remove",
      "mp.view": "View my profile", "mp.twin": "Find my Cinema Twin", "mp.twinHelp": "Compares your ratings with other members who also opted in. Only the films are shown, never your star ratings.",
      "mp.screenings": "screenings", "mp.badges": "Badges", "mp.hearts": "Wants to see", "mp.preview": "Your profile is hidden: only you can see this (Profile).",
      "mp.notFound": "This profile isn't available.", "mp.bioTooLong": "Bio: 160 characters at most.", "mp.badFavs": "Favourites: up to 4 different films.",
      "tw.title": "Cinema Twin", "tw.sync": "{p}% in sync", "tw.shared": "{n} films you both rated", "tw.agree": "You agree on", "tw.disagree": "Biggest disagreement",
      "tw.optIn": "Turn on “Find my Cinema Twin” in your Profile to see who rates films like you.", "tw.rateMore": "Rate at least 5 films to find your Cinema Twin (you've rated {n}).",
      "tw.notEnough": "Not enough members yet, check back soon.", "tw.none": "No twin yet: nobody who opted in shares 5 rated films with you.",
      "bg.title": "Badges", "bg.lead": "How to earn every badge, and how many members hold each one.", "bg.tiers": "Tiers", "bg.tiersLead": "Your tier goes up with the number of KCS screenings you've attended.",
      "bg.min": "{n}+ screenings", "bg.holders": "{n} members", "bg.holders1": "1 member", "bg.you": "You", "bg.yourTotal": "You've attended {n} screenings.",
      "bg.achievements": "Achievements", "bg.earned": "Earned", "bg.link": "Badges →", "bg.descEn": "Description (EN)", "bg.descUk": "Description (UK)",
      "tip.tier": "{name}: {min}+ screenings.", "tip.next": "Next: {name} at {min}.", "tip.top": "Top tier.",
      "wt.title": "Want to see", "wt.member": "A member", "wt.more": "+{n} more", "wt.less": "Show fewer", "wt.you": "you",
      "rv.title": "Private screening", "rv.request": "Request a seat", "rv.note": "Note for the host (optional)", "rv.noteHint": "Up to 280 characters, e.g. dietary needs or arriving late.",
      "rv.cancel": "Cancel request", "rv.saveNote": "Update note", "rv.requested": "Requested", "rv.waitlist": "Waitlist", "rv.approved": "Approved", "rv.declined": "Declined", "rv.cancelled": "Cancelled",
      "rv.helpCancelled": "Your seat was cancelled. If you can come after all, request a seat again.", "po.bring": "Bring someone (+1)", "po.bringHelp": "Your +1 needs their own account. Tap below to get a link, send it to them, and they join your request after signing in. The link works once.", "po.newHint": "Bringing someone? Request your seat first: you'll then get a +1 link to send them (they need their own account).", "po.linkHelp": "Send this link to your guest. They sign in (or make an account) and join your request as your +1. It works once.", "po.copy": "Copy link", "po.copied": "Link copied.", "po.cancelLink": "Cancel link", "po.guest": "Your +1: {g}", "po.remove": "Remove guest", "po.confirmRemove": "Remove your guest from this request?", "po.waiting": "Waiting for your guest to open the link.", "po.asGuest": "You're coming as {h}'s +1.", "po.asGuestHelp": "{h}'s request covers you both. You'll get your own email when it's confirmed.", "po.leave": "I can't come", "po.confirmLeave": "Drop out as {h}'s +1? They keep their own seat.", "po.title": "You're invited as a +1", "po.invite": "{h} wants to bring you as their +1 to the private screening of {f} on {d}.", "po.accept": "Join as {h}'s +1", "po.acceptHelp": "Your seat is confirmed together with theirs by the host; you'll get your own email with the details.", "po.err_guest_link_invalid": "This +1 link isn't valid any more. Ask your friend to send a new one.", "po.err_own_link": "This is your own +1 link: send it to the person you're bringing.", "po.err_has_own_request": "You already have your own seat request for this screening. Cancel it first if you'd rather come as a guest.", "po.err_already_guest": "You're already someone's +1 for this screening.", "po.err": "Something went wrong. Please try again.", "rv.err_guest_account_required": "Guests need their own account now: use the +1 link instead.", "ra.guestLinked": "+1 (member): {g}", "ra.guestLinkOut": "+1 link sent, not used yet",
      "rv.help": "Seats are limited and every request is confirmed by email. The address is sent only to approved guests.",
      "rv.helpRequested": "We'll email you once your seat is confirmed.", "rv.helpWaitlist": "Every seat is taken for now. You're on the waitlist and we'll email you if one frees up.",
      "rv.helpApproved": "Your seat is confirmed. The address and arrival details are in your confirmation email.",
      "br.title": "What to bring", "br.ask": "Could you bring something? Pick one thing: once you pick it, it's off the list for everyone else, so nothing doubles up.", "br.pick": "I'll bring this", "br.mine": "You're bringing: {i}", "br.change": "Change", "br.none": "Not this time", "br.allTaken": "Everything on the list is covered. Thank you!", "br.err_taken": "Someone just picked that. Please choose another.", "br.err": "Couldn't save. Try again.", "br.choose": "Choose one",
      "bra.title": "What guests bring", "bra.help": "Tick what you need this time (and how many). Approved guests pick one thing each; a picked item disappears for everyone else. Every catalog item costs under about $10.", "bra.note": "Note to guests (shown above the list and in the approval email)", "bra.notePh": "I'll be serving Moroccan-inspired food, but would love it if you could bring something.", "bra.custom": "Your own items", "bra.customPh": "e.g. Mint tea", "bra.save": "Save list", "bra.who": "Who's bringing what", "bra.nobody": "Nobody has picked anything yet.", "bra.left": "{n} left", "bra.qty": "How many", "bra.insert": "Insert “bring something” message", "bra.msg": "{note}Could you bring something? Pick one thing from the list (once picked, it's off the list): {link}", "bra.saved": "Saved.", "bra.count": "{n} item(s) asked for",
      "rv.helpDeclined": "Sorry, we couldn't offer you a seat this time.", "rv.closed": "Requests for this screening are closed.",
      "rv.closes": "Requests close {d}.", "rv.signIn": "Sign in to request a seat", "rv.confirmCancel": "Cancel your seat request?",
      "rv.err": "Couldn't save your request. Please try again.", "rv.none": "No upcoming private screenings right now.", "rv.time": "at {t}",
      "adm.tab.rsvps": "Intermission", "ra.none": "No private screenings in the last 60 days or coming up.", "ra.defDetails": "Added to every approval email (e.g. your address link)", "ra.defDetailsHint": "Goes only into approval emails, after the screening's own details. Never shown on the site.", "ra.defSave": "Save", "ra.approvedOf": "{n} of {m} approved", "ra.approvedN": "{n} approved",
      "ra.requests": "{n} requests", "ra.open": "Open for requests", "ra.closed": "Closed for requests", "ra.settings": "Screening settings",
      "ra.seats": "Seats (blank = no limit)", "ra.time": "Start time (Kyiv)", "ra.closes": "Requests close (Kyiv; blank = 1 hour before the start)",
      "ra.details": "Private details (admin only)", "ra.detailsHelp": "Address and arrival notes. Never shown on the site; sent only in approval emails.",
      "ra.save": "Save settings", "ra.saved": "Settings saved.", "ra.member": "Member", "ra.credits": "Credits", "ra.telegram": "Telegram", "ra.note": "Note",
      "ra.status": "Status", "ra.asked": "Requested", "ra.approve": "Approve", "ra.decline": "Decline", "ra.approveSel": "Approve selected", "ra.declineSel": "Decline selected",
      "ra.email": "Email the member about approvals / declines",
      "ra.note": "Note to the member (optional)", "ra.notePh": "e.g. Sorry, we're full this time, you're first in line next week.",
      "ra.noteHelp": "Added to the approval / decline email for whoever you approve or decline next (one or selected). Only sent when you click.", "ra.noteSent": "Note", "ra.done": "Done: {n} ({e} emailed).", "ra.noRequests": "No requests yet.", "ra.attended": "Attended",
      "ra.attHelp": "Approved guests get attendance credit automatically. Untick no-shows.", "ra.noDetails": "No private details yet: approval emails will say the address follows separately.",
      "ra.link": "Share link", "ra.past": "Past",
      "tk.title": "Tickets", "tk.content": "Content:", "tk.buy": "Buy ticket", "tk.buyN": "Buy {n} tickets", "tk.signIn": "Sign in to buy tickets", "tk.qty": "Tickets",
      "tk.guest": "Guest name for ticket {n} (optional)", "tk.left": "{n} seats left", "tk.soldOut": "Sold out", "tk.closed": "Ticket sales are closed",
      "tk.price": "{p} per ticket", "tk.at": "at {t}", "tk.pay": "You'll pay on Stripe's secure page (card, Apple Pay or Google Pay). Seats are held for 15 minutes.",
      "tk.paid": "Payment received. Your ticket email is on its way; your tickets are listed below and in your Profile.",
      "tk.paidWait": "Payment received. Your ticket is being issued: refresh in a moment if it isn't listed yet.",
      "tk.cancelled": "Checkout cancelled: nothing was charged and your seats were released.", "tk.err": "Couldn't start the payment. Please try again.",
      "tk.err_sold_out": "Not enough seats left for that many tickets.", "tk.err_sales_closed": "Ticket sales for this screening are closed.",
      "tk.err_stripe_not_configured": "Online ticket sales aren't available yet.", "tk.yours": "Your tickets", "tk.code": "Code",
      "tk.mine": "My tickets", "tk.none": "No tickets yet.", "tk.refunded": "Refunded", "tk.paidBadge": "Paid", "tk.guests": "Guests: {g}",
      "tk.qtyN": "{n} tickets", "tk.testOnly": "Test mode: admins only", "tk.have1": "You have 1 ticket", "tk.haveN": "You have {n} tickets", "tk.more": "Buy more tickets", "ta.testOrder": "test", "tk.err_test_mode_admin_only": "Ticket sales are being tested and aren't open to members yet.", "tk.qty1": "1 ticket",
      "adm.tab.tickets": "Tickets", "ta.stripe": "Stripe", "ta.mode": "Mode", "ta.test": "TEST", "ta.live": "LIVE", "ta.notSet": "Not connected",
      "ta.key": "Secret or restricted key", "ta.keyHelp": "Saved only in AWS Secrets Manager, never shown again. Test keys start with sk_test_ or rk_test_.",
      "ta.saveKey": "Save key", "ta.keySaved": "Key saved ({m} mode).", "ta.webhook": "Webhook", "ta.webhookOn": "Connected", "ta.webhookOff": "Not set up",
      "ta.webhookBtn": "Create webhook endpoint", "ta.webhookRe": "Recreate webhook endpoint", "ta.webhookDone": "Webhook endpoint created.",
      "ta.url": "Webhook URL", "ta.liveOff": "Live payments are switched off: only test keys are accepted.", "ta.defaults": "Default price (last Squarespace ticket): {p}",
      "ta.noDefaults": "No Squarespace price on record yet: re-upload the latest orders CSV in Ticket import to set the default.",
      "ta.on": "Selling tickets", "ta.price": "Price per ticket", "ta.currency": "Currency (ISO, e.g. UAH)", "ta.capacity": "Capacity (seats)",
      "tk.soldOutWl": "Sold out · waiting list", "tk.guestHint": "No account needed: your ticket goes to the email above. Have an account?", "tk.signInShort": "Sign in", "wl.title": "Sold out: join the waiting list", "wl.help": "If seats free up, we offer them in waiting-list order by email and hold them for you for a while (12 hours; 2 hours in the last 2 days; 30 minutes on the day).", "wl.seats": "Seats wanted", "wl.join": "Join waiting list", "wl.signIn": "Sign in to join the waiting list", "wl.waiting": "You're #{p} on the waiting list ({n} seat(s)).", "wl.leave": "Leave the waiting list", "wl.offerTitle": "Seats are held for you", "wl.offer": "{n} seat(s) held for you until {d}. If you don't buy by then, they go to the next person.", "wl.decline": "I don't need them", "wl.confirmLeave": "Leave the waiting list?", "wl.inList": "Waiting list", "wl.offeredShort": "Seats held for you until {d}", "wl.err_not_sold_out": "Seats are available: buy them above.", "wl.err_already_waiting": "You're already on the waiting list.", "tk.cantCome": "I can't come", "tk.cantComeConfirm": "Give up your ticket(s)?\n\nTickets are non-refundable: you won't get your money back. Your seat(s) will go to someone else who'd like to come. This can't be undone.", "tk.cantComeRule": "Can't come? Please let us know, so someone else can have your seat. Tickets are non-refundable, so you're donating your ticket. Thank you!", "tk.released": "Released to the waiting list · {s} of {n} resold", "tk.releasedHint": "You're refunded per seat when someone buys it. Unsold seats stay yours, with no refund.", "tk.cantComeSignIn": "Already have a ticket? Sign in with the email you bought it with to see it, or to tell us you can't come.", "tk.donated": "Ticket donated", "tk.donatedHint": "Thank you for letting us know! Your seat can go to someone else.", "tk.notHere": "Have a ticket but don't see it here? You may have used another email, or bought it on our old site. If you can't come, just send us a message.", "tk.nonRefund": "Tickets are non-refundable. If you can't come, you can donate your ticket on this page.", "tk.paidGuest": "Payment received. Your ticket email is on its way.", "ta.waitlist": "Waiting list", "ta.wlNone": "Nobody on the waiting list.", "ta.wlWaiting": "waiting (#{p})", "ta.wlOffered": "offered until {d}", "ta.wlBought": "bought {n}", "ta.wlExpired": "expired", "ta.wlLeft": "left", "ta.wlRemoved": "removed", "ta.wlOffer": "Offer now", "ta.wlRemove": "Remove", "ta.wlSeats": "{n} seat(s)", "ta.wlConfirmRemove": "Remove {b} from the waiting list?", "ta.guest": "Guest", "ta.seatsLine": "Offers holding {o} seat(s) · released, not yet resold: {r}", "ta.err_not_enough_free": "Not enough free seats for this request.", "ta.time": "Start time (Kyiv)", "ta.address": "Venue address (film page, My tickets and ticket email)", "ta.addressDefault": "(default for this venue)", "ta.mapUrl": "Google Maps link (https://)", "tk.map": "Map", "ta.venue": "Venue (shown in the ticket email)", "ta.host": "Hosted by (name; shown on the film page, calendar and ticket email; blank = none)", "film.hostedBy": "Hosted by {n}", "ta.hostShort": "Hosted by", "tk.signinHead": "Sign in to buy tickets", "tk.membersOnly": "Members only: sign in once, stays signed in for a year. Then you come straight back here.", "tk.emailCode": "or get a code by email", "tk.emailIs": "Ticket goes to your account email:", "ta.noAccount": "Show only orders without an account", "in.once": "Sign in once and you stay signed in for a year on this device.", "nla.autoTitle": "Newsletter", "nla.autoHelp": "Write a short greeting; everything else is built automatically from the site: upcoming public screenings (poster, date, venue, host, Buy ticket / Join waiting list / Sold out), Future Films and the open poll, and the last 3 screenings to rate. Private screenings are never included. Nothing goes to subscribers without your confirm click.", "nla.defSubject": "Kyiv Cinema Society: upcoming screenings", "nla.greetEn": "Personal greeting (English)", "nla.greetUk": "Personal greeting (Ukrainian)", "nla.greetPh": "Thanks for making 2026 a great one, happy holidays and see you in 2027!", "nla.signature": "Signed", "nla.advanced": "Advanced: extra text (optional)", "nla.advHelp": "Shown after the greeting.", "nla.testMe": "Send test to me ({to})", "nla.tested": "Test sent {d}.", "nla.testFirst": "Send a test to yourself first; then “Send to {n} subscribers” appears here.", "nla.testSent": "Test sent to {to}.", "nla.changedTestAgain": "You changed the email since the last test. Send a test again first.", "nla.livePreview": "Live preview", "nla.noPic": "No picture in the email for: {f}. Posters are checked before they go in emails, and this one hasn't been yet.", "nla.phone": "Phone", "nla.desktop": "Desktop", "tk.step1": "Step 1 of 2: Your details", "tk.name": "Full name", "tk.contact": "Telegram or WhatsApp", "tk.optional": "(optional)", "tk.continue": "Continue to payment", "tk.step2": "Step 2 of 2: Payment on Stripe's secure page (card, Apple Pay or Google Pay). Your name and email go with it; you won't type them again. Seats are held for 15 minutes.", "tk.err_name_required": "Please enter your full name.", "tk.email": "Email for your ticket", "tk.email2": "Type your email again", "tk.didYouMean": "Did you mean {e}?", "tk.useIt": "Use {e}", "tk.keepMine": "No, my address is right", "tk.err_bad_email": "Please enter a valid email address: your ticket is sent there.", "tk.err_email_mismatch": "The two email addresses don't match.", "tk.err_email_typo": "Please check your email address.", "ta.editBuyer": "Edit buyer name/email", "ta.resend": "Resend ticket email", "ta.buyerName": "Buyer name", "ta.buyerEmail": "Buyer email", "ta.saveBuyer": "Save", "ta.confirmResend": "Send the ticket email again to {e}?", "ta.resent": "Ticket email sent to {e}.", "ta.buyerSaved": "Saved.{l}", "ta.linkedNote": " Linked to the member account with that email.", "ta.emailWas": "was: {e}", "ta.checkoutName": "Name at checkout: {n}", "ta.previewTicket": "[Preview] ticket email to me", "ma.title": "Morning-after email", "ma.on": "Send morning-after emails (10:00 Kyiv the day after each screening)", "ma.help": "“How was [film]?” with one-tap star ratings and a link to Future Films, to everyone who had a ticket (private screenings: approved seats), once per person. Unsubscribed / bounced addresses and members with KCS news off are skipped. Previews go to {to}.", "ma.autoOn": "Morning-after emails are on.", "ma.autoOff": "Morning-after emails are off for every screening.", "ma.block": "Morning-after email", "ma.sentLine": "Sent {d} to {n} ({m}).", "ma.mode.auto": "automatic", "ma.mode.manual": "sent by an admin", "ma.skipped": "Skipped for this screening.", "ma.recipients": "Recipients: {n}", "ma.auto": "Goes out automatically at 10:00 Kyiv the day after.", "ma.previewed": "preview sent {d}", "ma.preview": "[Preview] to me", "ma.skip": "Skip this screening", "ma.send": "Send now to {n}", "ma.confirmSend": "Send the morning-after email for {f} to {n} people now?", "ma.sentN": "Sent to {n}.", "ma.previewSent": "[Preview] sent to {to}.", "ma.err_preview_first": "Send a [Preview] first.", "ma.err_already_sent": "Already sent for this screening.", "ma.err_count_changed": "The number of recipients changed. Reload and check again.", "ma.err_not_past": "The screening hasn't happened yet.", "tg.title": "Guests (bought without an account)", "tg.help": "People who bought through guest checkout: name at checkout, email, screenings, newsletter, and when they registered (if they have since).", "tg.load": "Show guests", "tg.name": "Name", "tg.email": "Email", "tg.bought": "Screenings", "tg.news": "Newsletter", "tg.registered": "Registered", "tg.ticked": "Ticked at checkout", "tg.unticked": "Not ticked", "tg.notYet": "Not yet", "tg.none": "No guest purchases yet.", "rate.title": "Rate the film", "rate.how": "How was {f}?", "rate.expired": "This link has expired.", "rate.err": "Something went wrong. Please try again.", "rate.preview": "Preview: this rating isn't saved.", "rate.saved": "Saved: {n} of 5. Tap another star to change it.", "rate.heldForEmail": "Your rating is saved to your email and joins your account when you sign up with it.", "rate.choose": "Help choose what we watch next", "rate.chooseHelp": "Ten films audition for our screen every day. Tell us which ones you'd come to see.", "rate.future": "Open Future Films", "rate.seeFilm": "See the film page", "rate.joinTitle": "Join KCS (free)", "rate.join": "Vote on what we screen next, rate films, get badges and your year recap, and hear about new screenings early. Your tickets are saved to your email and show up when you sign in.", "rate.emailSignIn": "Sign in with email",
      "nlu.title": "Leave club emails?", "nlu.ask": "Kyiv Cinema Society is a members' club, and club emails come with membership. Unsubscribing means leaving the club: you won't be able to request Intermission seats or buy tickets. You can rejoin anytime from your profile.", "nlu.btn": "Unsubscribe and leave the club", "nlu.done": "Done: you won't get club emails any more. To rejoin, turn club emails back on in your profile.", "nlu.bad": "This link isn't valid (or was already used).",
      "nlc.title": "Confirm newsletter", "nlc.ask": "Get the Kyiv Cinema Society newsletter again at this address?", "nlc.btn": "Yes, subscribe me", "nlc.done": "Confirmed: you're back on the list.", "nlc.bad": "This link isn't valid (or was already used).",
      "ha.linked": "Linked to a member account: they can see who bought tickets.", "hs.title": "Your screening: tickets sold", "hs.lead": "Only you and the organisers see this.", "hs.of": "{n} of {c} sold", "hs.n": "{n} sold", "hs.none": "No tickets sold yet.", "hs.guests": "with {g}", "hs.unnamed": "+ {n} bought on the old site (no name on record)", "hs.released": "Can't come (seat offered to others)", "hs.err": "Couldn't load ticket sales. Refresh to try again.", "ha.plain": "Plain name, no account linked. Link one to let the host see who bought tickets.", "ha.unlink": "Unlink", "ha.find": "Link a member:",
      "ha.findPh": "Name, email or Telegram", "ha.none": "No member found.", "ha.needName": "This member has no display name yet: type the name to show first.", "ha.useName": "Show the name as \"{n}\"? (Cancel keeps the name you typed.)", "ta.opens": "Sales open (Kyiv; blank = now)", "ta.closes": "Sales close (Kyiv; blank = start time)",
      "ta.imported": "{n} imported from Squarespace ({o} orders; not counted in seats here)", "ta.save": "Save", "ta.saved": "Saved.", "ta.close": "Close sales", "ta.csv": "Export CSV", "ta.sold": "{t} tickets sold · {a} · {l} seats left · {h} held in checkout",
      "ta.soldNoCap": "{t} tickets sold · {a}", "ta.refund": "Refund", "ta.confirmRefund": "Refund {a} to {b} and release {n} seat(s)?", "ta.refunded": "Refunded",
      "ta.noSales": "No sales yet.", "ta.none": "No upcoming public screenings.", "ta.stripeLink": "Stripe", "ta.open": "On sale", "ta.closedNow": "Not on sale",
      "adm.tab.signin": "Sign-in", "gs.on": "On", "gs.off": "Not set up", "gs.origin": "Authorised JavaScript origin", "gs.redirect": "Authorised redirect URI",
      "gs.help": "\"Continue with Google\" on the sign-in page. Paste these two values into the Google OAuth client, then save its Client ID and secret here.",
      "gs.clientId": "Client ID", "gs.secret": "Client secret", "gs.secretHelp": "Saved to AWS Secrets Manager and Cognito only; never shown again.",
      "gs.save": "Save and turn on", "gs.saved": "Saved: Continue with Google is on.", "gs.err_bad_client_id": "That doesn't look like a Google Client ID (…apps.googleusercontent.com).",
      "gs.err_bad_client_secret": "That doesn't look like a Google client secret.",
      "ame.title": "Edit member details", "ame.edit": "Edit details", "ame.email": "Sign-in email",
      "ame.emailWarn": "Changing this changes how they sign in: their one-time codes go to the new address. The old address stays linked for ticket imports.",
      "ame.confirmEmail": "Change the sign-in email from {old} to {new}? They will sign in with the new address from now on.",
      "ame.save": "Save changes", "ame.saved": "Saved: {f}.", "ame.nothing": "No changes to save.", "ame.cognito": "Couldn't update the sign-in email ({e}). Nothing was changed.",
      "ame.avatar": "Public avatar", "ame.upload": "Upload new avatar", "ame.reset": "Reset to default", "ame.lb": "Show on the leaderboard", "ame.hidden": "Hide profile from other members",
      "ame.twin": "Cinema Twin (opted in)", "ame.history": "Edit history", "ame.noHistory": "No admin edits yet.", "ame.avSaved": "Avatar updated.",
      "am.back": "← Admin → Members", "am.notes": "Admin notes", "am.notesHelp": "Only admins see this. Saves automatically.",
      "am.saving": "Saving…", "am.saved": "Saved.", "am.unsaved": "Unsaved changes…", "am.photos": "Photos", "am.public": "Public profile", "am.allAch": "All achievements and progress", "am.avatar": "Public avatar",
      "am.ratings": "Ratings and reviews", "am.noRatings": "No ratings yet.", "am.hiddenReview": "hidden by admin", "am.history": "Credit history and manual adjustments",
      "ap.title": "Admin", "ap.only": "Only admins see this panel.", "ap.email": "Email", "ap.joined": "Joined", "ap.lastVisit": "Last visit",
      "ap.never": "not recorded yet", "ap.credits": "Credits", "ap.creditsLine": "{n} total · {s} screenings", "ap.manual": "manual {n}", "ap.pending": "pending {n}",
      "ap.linked": "Linked emails", "ap.rsvps": "RSVPs", "ap.noRsvps": "No RSVPs.", "ap.ratings": "Ratings / reviews", "ap.hidden": "Profile hidden",
      "ap.hiddenYes": "Yes: other members can't see this profile", "ap.no": "No", "ap.open": "Open in Admin → Members", "ap.noShow": "no-show",
      "rv.contact": "So we can reach you about the screening", "rv.contactNeed": "Add your Telegram or WhatsApp (at least one).",
      "rv.guest": "Bringing a guest (+1)", "rv.guestName": "Guest's name", "rv.guestShown": "Guest: {g}", "rv.dropGuest": "My guest can't come", "rv.confirmDropGuest": "Your guest can't come? Their seat will go to someone else.", "rv.guestDropped": "Your guest ({g}) couldn't be fitted in this time.",
      "rv.guestHint": "One guest per member. Guests use a seat but don't need an account.", "rv.save": "Save changes",
      "rv.signedOut": "Sign in to request a seat", "prof.whatsapp": "WhatsApp number", "prof.whatsappHint": "Optional. Only admins see it.",
      "wa.country": "Country code", "wa.search": "Search country or code", "wa.pinned": "Common", "wa.all": "All countries", "wa.none": "No matches",
      "wa.bad": "That isn't a valid number for {c}. Check the country code and the number.", "wa.ok": "✓ {n}", "wa.usca": "United States / Canada",
      "wa.fix": "Your saved WhatsApp number doesn't look right. Please choose the country and enter it again.", "wa.check": "Check number", "mem.badWa": "WhatsApp to check",
      "prof.badWhatsapp": "Check your WhatsApp number: choose the country and enter a valid number.", "ra.seatsOf": "{n} of {m} seats", "ra.seatsN": "{n} seats taken",
      "ra.approveSolo": "Approve without guest", "ra.selectAll": "Select all", "ra.guest": "+1: {g}", "ra.email2": "Email", "ra.whatsapp": "WhatsApp", "ra.contact": "Contact",
      "ra.tier_hold": "Hold", "ra.tier_vip": "VIP", "ra.tierOff_hold": "Hold ✓ (undo)", "ra.tierOff_vip": "VIP ✓ (undo)",
      "ra.tierHelp_hold": "Always sees the waitlist; never approved unless you approve them. They are not told.",
      "ra.tierHelp_vip": "Approved automatically (with the address email) whenever a seat is free when they request.",
      "ra.party": "Seats", "ra.party0": "0 (cancelled)", "ra.partyHelp": "Change seats any time (0 = they dropped out). No email is sent.",
      "ra.walkins": "Added by you (not members)", "ra.add": "Add someone", "ra.addSearch": "Search members by name, email or Telegram",
      "ra.addNone": "No members found.", "ra.addMember": "Add", "inv.title": "Invite only", "inv.help": "Only the members on this list (and anyone you add as a guest below) can see this screening or request a seat. Nobody else sees it anywhere on the site. Adding someone sends nothing: send them the link yourself.", "inv.none": "Nobody invited yet.", "inv.search": "Invite a member: search by name, email or Telegram", "inv.add": "Invite", "inv.remove": "Remove", "inv.link": "Link for invited members", "inv.added": "Invited.", "inv.removed": "Removed from the invite list.", "inv.count": "{n} invited", "inv.plink": "Private invite link: send it to anyone you want to invite. Opening it (signed in) adds them to the list; they then request a seat and you approve as usual.", "inv.copy": "Copy link", "inv.copied": "Link copied.", "inv.reset": "Reset link", "inv.resetConfirm": "Make a new link? The old one stops working (people already on the list stay).", "inv.reset_ok": "New link made. The old one no longer works.", "inv.opening": "Opening your invitation…", "inv.bad": "This invitation link isn't valid any more. Please ask the host for a new one.", "inv.signin": "Sign in to open your invitation.", "inv.name": "Readable link name (lowercase letters, numbers, dashes)", "inv.nameSave": "Use this name", "inv.nameSaved": "Link renamed. The old link no longer works.", "ra.walkHelp": "Not a member? Add them here (no account, no email):",
      "ra.walkName": "Name", "ra.walkWa": "WhatsApp (with +country code)", "ra.walkAdd": "Add walk-in", "ra.remove": "Remove",
      "ra.confirmRemove": "Remove {n} from the list?", "ra.added": "Added.", "ra.changed": "Seats updated.",
      "ra.msgTitle": "Message everyone coming", "ra.msgPh": "e.g. See you soon! Pizza at 6:30 and the movie right after.",
      "ra.msgHelp": "Type once, then click WhatsApp or Telegram for each person. Each opens the chat in one WhatsApp Web / Telegram Web tab that is reused for everyone (WhatsApp fills in the text; Telegram copies it, so paste and send). Close any other WhatsApp Web tab first. \"app\" opens the desktop app instead. Or email everyone at once.",
      "ra.msgApp": "app", "ra.msgDone": "opened",
      "ra.msgCopy": "Telegram", "ra.msgCopied": "Copied: paste it in the Telegram chat.", "ra.msgNone": "Nobody is confirmed yet.",
      "ra.msgEmail": "Email {n} people", "ra.msgConfirm": "Send this email to {n} people now?", "ra.msgAgain": "You already sent this exact text a few minutes ago. Send it again?",
      "ra.msgSent": "Emailed {n} people.", "ra.msgNoEmail": "no email",
      "rv.err_contact_required": "Please add your display name and Telegram or WhatsApp.", "rv.err_guest_name_required": "Please enter your guest's name.",
      "rv.err_bad_telegram": "That Telegram handle doesn't look right (5-32 letters, digits or _).", "rv.err_guest_locked": "Your request is already approved: the guest can't be changed now.",
      "loading": "Loading…", "err.load": "Couldn't load this page. Please refresh.",
    },
    uk: {
      brand: "Kyiv Cinema Society",
      "nav.films": "Фільми", "film.coming": "Незабаром", "cal.more": "більше", "cal.less": "менше",
      "hub.also": "Також незабаром", "hub.badges": "Ваші значки",
      "pt.tickets": "Квитки", "pt.films": "Фільми та значки", "pt.settings": "Налаштування", "pt.public": "Ваш публічний профіль", "pt.past": "Минулі квитки ({n})",
      "pt.seats": "Приватні покази", "pt.lang": "Мова", "pt.groups": "Групи клубу", "pt.badges": "Усі значки та як їх отримати",
      "nd.rate": "Як вам «{f}»?", "nd.rateHint": "Торкніться зірки. Показуємо лише середню оцінку.",
      "nd.line": "«{f}» одним рядком?", "nd.lineHint": "Учасники бачать ваш рядок та імʼя, але не вашу оцінку.", "nd.linePh": "Одного рядка досить",
      "nd.talk": "Поговоримо про «{f}»?", "nd.talkHint": "Думка, запитання, улюблена сцена.", "nd.talkBtn": "До обговорення",
      "nd.heart": "Що показати далі?", "nd.heartHint": "Сьогодні кінопроби проходять десять фільмів. На які з них ви б прийшли?", "nd.heartBtn": "До кінопроб", "nd.skip": "Не зараз",
      "rate.line": "А одним рядком?", "rate.lineSaved": "Ваш рядок уже на сторінці фільму.",
      "nav.calendar": "Календар", "nav.archive": "Архів", "nav.profile": "Профіль", "nav.admin": "Адмін",
      "nav.signin": "Увійти", "nav.signout": "Вийти",
      "soc.wa": "Приєднуйтеся до нашої групи у WhatsApp, щоб отримувати новини", "soc.tg": "Приєднуйтеся до нашого Telegram-каналу, щоб отримувати новини", "soc.ig": "Ми в Instagram",
      "join.title": "Приєднуйтеся до Kyiv Cinema Society", "join.lead": "Класика світового кіно мовою оригіналу, на великому екрані в Києві та в гарній компанії. Оберіть зручний канал, і ви знатимете про кожен показ.",
      "join.waBtn": "Приєднатися у WhatsApp", "join.waHint": "Наш груповий чат", "join.tgBtn": "Приєднатися в Telegram", "join.tgHint": "Новини та спілкування", "join.igBtn": "Стежити в Instagram", "join.igHint": "@kyivcinemasociety_org",
      "join.foot": "Досить одного. А можна й усі три.",
      "footer.main": "kyivcinemasociety.org", "footer.privacy": "Конфіденційність", "footer.terms": "Умови",
      "cal.title": "Найближчі покази",
      "cal.lead": "Кожен відвіданий показ зараховується до вашого значка учасника.",
      "cal.empty": "Покази ще не заплановані", "cal.emptyHint": "Зазирніть трохи згодом.",
      "cal.reserve": "Забронювати місце", "cal.details": "Про фільм",
      "arc.title": "Архів",
      "arc.lead": "Усі фільми, які показувало товариство.",
      "arc.empty": "Нічого не знайдено", "arc.emptyHint": "Спробуйте скинути фільтр.",
      "arc.search": "Пошук за назвою або людиною", "arc.yearScreened": "Рік показу", "arc.genre": "Жанр",
      "arc.country": "Країна", "arc.decade": "Десятиліття", "arc.any": "Усі", "arc.clear": "Скинути",
      "arc.count": "Фільмів: {n}", "arc.count1": "Фільмів: 1", "arc.browse": "Режисери, актори та країни →",
      "arc.screenedTimes": "показано {n}×",
      "film.screened": "Покази", "film.upcoming": "Незабаром", "film.rating": "Рейтинг Letterboxd",
      "film.ratings": "оцінок: {n}", "film.runtime": "{n} хв", "film.length": "Тривалість", "film.cast": "У ролях", "film.crew": "Знімальна група",
      "film.countries": "Країна", "film.languages": "Мова", "film.genres": "Жанр", "film.decade": "Десятиліття",
      "film.notFound": "Фільм не знайдено", "film.back": "← Архів",
      "role.director": "Режисер", "role.writer": "Сценарій", "role.cinematography": "Оператор",
      "role.composer": "Композитор", "role.editor": "Монтаж", "role.producer": "Продюсер",
      "tag.director": "Режисер", "tag.writer": "Сценарист", "tag.cinematography": "Оператор",
      "tag.composer": "Композитор", "tag.editor": "Монтажер", "tag.producer": "Продюсер", "tag.actor": "Актор",
      "tag.genre": "Жанр", "tag.country": "Країна", "tag.language": "Мова", "tag.decade": "Десятиліття",
      "tag.studio": "Студія", "tag.notFound": "Фільмів KCS із цим тегом немає",
      "tags.title": "Теги", "tags.lead": "Кого і що товариство показувало найчастіше.",
      "tags.directors": "Режисери", "tags.actors": "Актори", "tags.countries": "Країни",
      "prof.title": "Ваш профіль",
      "prof.lead": "Ваше ім’я, контакти та відвідування.",
      "prof.signedOut": "Увійдіть, щоб побачити свій профіль і значок.",
      "prof.name": "Ім’я", "prof.email": "Email", "prof.telegram": "Telegram", "prof.telegramHint": "Необовʼязково, допомагає нам вас впізнати.", "mem.noTelegram": "Без Telegram",
      "prof.since": "Учасник з", "prof.save": "Зберегти", "prof.saved": "Збережено.",
      "prof.badTelegram": "Telegram: введіть @нік або посилання t.me (5–32 латинські літери, цифри чи підкреслення, першою — літера).",
      "prof.attended": "Відвідані покази", "prof.attendedSoon": "Відвідування та значки з’являться в одному з наступних оновлень.",
      "adm.tab.overview": "Огляд",
      "adm.tab.payments": "Оплата",
      "adm.g.screenings": "Покази",
      "adm.g.people": "Люди",
      "adm.g.comms": "Листи",
      "adm.g.settings": "Налаштування",
      "adm.jump": "Розділ адмінки",
      "adm.d.overview": "Що потребує вашої уваги та що попереду.",
      "adm.d.tickets": "Продажі, покупці та черги на публічні покази.",
      "adm.d.rsvps": "Запити на місця та гості приватних показів.",
      "adm.d.candidates": "Пропозиції, підтверджені фільми та голосування.",
      "adm.d.members": "Усі, хто має обліковий запис. Натисніть рядок, щоб відкрити.",
      "adm.d.claims": "Учасники, які просять зарахувати показ, на якому були.",
      "adm.d.activity": "Що роблять учасники.",
      "adm.d.discussions": "Останні дописи на сторінках фільмів.",
      "adm.d.newsletter": "Напишіть, перевірте й надішліть клубну розсилку.",
      "adm.d.badges": "Рівні членства та скільки показів потрібно для кожного.",
      "adm.d.achievements": "Назви й описи відзнак, які можуть отримати учасники.",
      "adm.d.admins": "Хто має доступ до цього розділу.",
      "adm.d.payments": "Підключення Stripe та автоматичні листи.",
      "adm.d.signin": "Налаштування входу через Google.",
      "ov.todo": "Потребує вас",
      "ov.clear": "Усе гаразд. Ніщо на вас не чекає.",
      "ov.next": "Незабаром",
      "ov.requests": "Запитів на місце без відповіді: {n}", "ov.requests1": "1 запит на місце без відповіді",
      "ov.over": "Перевищено на {n}",
      "ov.claims": "Запитів на зарахування: {n}", "ov.claims1": "1 запит на зарахування",
      "ov.wait": "У черзі: {n}, вільних місць: {l}",
      "ov.all": "Усі покази з квитками",
      "ov.sold": "{n} з {m} місць",
      "ov.soldN": "Місць: {n}",
      "ov.noSales": "Продаж не тут",
      "ov.fail": "Не вдалося завантажити: {x}.",
      "adm.upcoming": "Майбутні",
      "adm.pastH": "Минулі",
      "adm.film": "Сторінка фільму",
      "ra.toAnswer": "без відповіді: {n}",
      "ra.reqH": "Запити й гості",
      "ra.noteOpen": "Додати примітку до листа",
      "ra.over": "понад ліміт: {n}",
      "ra.defTitle": "Текст, що додається до кожного листа з підтвердженням",
      "ta.waitN": "у черзі: {n}",
      "err.retry": "Спробувати ще раз",
      "err.loadNow": "Сторінка не завантажилася. Можливо, зв'язок ненадовго перервався.",
      "adm.title": "Адмін", "adm.lead": "Покази, імпорт квитків і зарахування учасникам.",
      "adm.denied": "Ця сторінка для адміністраторів KCS.",
      "adm.soon": "Інструменти адміністратора з’являться в наступному оновленні.",
      "in.title": "Вхід", "in.lead": "Без пароля. Ми надішлемо одноразовий код на вашу пошту.",
      "in.google": "Продовжити з Google", "in.or": "або через email", "in.googleErr": "Вхід через Google не вдався. Спробуйте ще раз або увійдіть через email.", "in.googleLinked": "Google привʼязано до вашого акаунта. Входимо…",
      "in.googleUnverified": "Google не підтвердив цю адресу. Будь ласка, увійдіть через email.", "in.signingIn": "Вхід…",
      "in.email": "Email", "in.send": "Надіслати код", "in.code": "Код із листа",
      "in.codeSent": "Ми надіслали код на {email}. Він дійсний кілька хвилин.",
      "in.verify": "Увійти", "in.other": "Інша адреса",
      "in.badCode": "Код не підійшов. Перевірте його або запросіть новий.",
      "in.expired": "Термін дії коду минув. Запросіть новий.",
      "in.tooMany": "Забагато спроб. Зачекайте кілька хвилин і спробуйте ще раз.",
      "in.notReady": "Вхід через email налаштовується і незабаром запрацює.",
      "in.badEmail": "Введіть дійсну адресу email.",
      "in.error": "Щось пішло не так. Спробуйте ще раз.",
      "nav.home": "Головна",
      "home.promptTitle": "Увійдіть, щоб побачити свою історію",
      "home.promptText": "Учасники бачать відвідані покази, свій значок і прогрес до наступного рівня.",
      "home.filter": "Пошук і фільтри →",
      "hub.title": "Мій KCS", "hub.hi": "Привіт, {name}", "hub.welcome": "Вітаємо в KCS",
      "hub.addName": "Додайте своє ім’я в профілі →",
      "hub.badge": "Ваш значок", "hub.noBadge": "Значка ще немає",
      "hub.credits": "Відвіданих показів: {n}", "hub.credits1": "Відвіданих показів: 1",
      "hub.toNext": "Ще {n} до рівня «{tier}»", "hub.toNext1": "Ще 1 до рівня «{tier}»", "hub.topTier": "Найвищий рівень. Дякуємо!",
      "iv.title": "Intermission: приватні покази", "iv.lead": "Камерні приватні покази для учасників. Запитайте місце; кожен запит підтверджує організатор.",
      "hub.next": "Наступний показ", "hub.allUpcoming": "Усі найближчі покази ({n}) →",
      "hub.mine": "Мої покази", "hub.noneYet": "Показів поки немає",
      "hub.noneHint": "Куплені квитки додають організатори. Уже були на показі? Відкрийте фільм і натисніть «Я там був(-ла)».",
      "hub.recent": "Нещодавно показані", "hub.allFilms": "Усі фільми в архіві →",
      "hub.ticket": "квиток", "hub.honor": "я там був(-ла)",
      "film.iWasThere": "Я там був(-ла)", "film.wasThere": "✓ Я там був(-ла)", "film.ticketed": "✓ Квиток",
      "film.signInToMark": "Увійдіть, щоб позначити покази, які ви відвідали.",
      "film.claimErr": "Не вдалося зберегти. Спробуйте ще раз.",
      "adm.tab.orders": "Імпорт квитків", "adm.tab.members": "Учасники", "adm.tab.badges": "Значки", "adm.tab.admins": "Адміністратори",
      "ord.how": "Завантажте експорт замовлень зі Squarespace (Commerce → Orders → Download CSV). Повторне завантаження того самого файлу безпечне: кожен рядок замовлення зараховується один раз.",
      "ord.file": "CSV замовлень", "ord.tooBig": "Файл більший за 5 МБ.",
      "ord.counts": "Рядків: {lines}. Нових: {new}, уже імпортовано: {already}, повернено: {refunded}, без email: {no_email}.",
      "ord.products": "Товари", "ord.mapHelp": "Оберіть показ, квитком на який є кожен товар. Це потрібно зробити один раз для кожного товару.",
      "ord.product": "Товар", "ord.lines": "Рядки / квитки", "ord.new": "Нові", "ord.screening": "Показ",
      "ord.unmapped": "— оберіть показ —", "ord.ignore": "Не квиток (ігнорувати)",
      "ord.saveMap": "Зберегти відповідність", "ord.import": "Зберегти й імпортувати", "ord.saved": "Відповідність збережено.",
      "ord.result": "Імпортовано квитків: {tickets}. Рядків зараховано: {credited} (учасників: {members}); відкладено до реєстрації email: {held}. Пропущено: уже імпортовано {duplicates}, без відповідності {unmapped}, ігноровано {ignored}, повернено {refunded}.",
      "ord.unmappedList": "Не імпортовано, бо товар ще не зіставлено з показом:",
      "mem.summary": "Учасників: {n}. Зарахувань, що чекають реєстрації email: {p}.",
      "mem.search": "Пошук за ім’ям, email або Telegram", "mem.name": "Ім’я", "mem.email": "Email", "mem.telegram": "Telegram",
      "mem.credits": "Зарахування", "mem.badge": "Значок", "mem.joined": "З нами з",
      "mem.history": "Історія зарахувань", "mem.date": "Показ", "mem.source": "Джерело", "mem.details": "Деталі",
      "mem.delete": "Видалити", "mem.confirmDelete": "Видалити це зарахування?",
      "mem.adjust": "Коригування", "mem.n": "Зарахування (+/-)", "mem.note": "Причина", "mem.add": "Додати коригування",
      "mem.none": "Зарахувань ще немає.",
      "src.ticket": "Квиток", "src.honor": "Я там був(-ла)", "src.qr": "QR-реєстрація", "src.manual": "Вручну",
      "bdg.help": "Значок учасника — найвищий рівень, мінімум якого досягнуто. Одне зарахування за квиток або «Я там був(-ла)».",
      "bdg.min": "Від (зарахувань)", "bdg.en": "Назва (EN)", "bdg.uk": "Назва (УК)", "bdg.add": "Додати рівень", "bdg.remove": "Прибрати",
      "bdg.save": "Зберегти рівні", "bdg.saved": "Рівні збережено.", "bdg.bad": "Кожен рівень потребує унікального мінімуму від 1 і англійської назви.",
      "adm2.help": "Адміністратори можуть імпортувати квитки, редагувати значки та коригувати зарахування.",
      "adm2.bootstrap": "Вбудованих адміністраторів із конфігурації сайту: {n} (тут їх не можна прибрати).",
      "adm2.email": "Email", "adm2.add": "Додати адміністратора", "adm2.remove": "Прибрати", "adm2.cantSelf": "Не можна прибрати себе.",
      "adm2.board": "Показувати в рейтингу", "adm2.orderMail": "Надсилати мені нові замовлення", "adm2.replyTo": "Відповіді щодо квитків — мені",
      "adm2.flagSaved": "Збережено. «Відповіді щодо квитків — мені» = Reply-To у кожному листі про квитки (лише один адміністратор).", "adm2.boardSaved": "Збережено. Адміністратори не потрапляють до рейтингу, якщо це не позначено (основні адміністратори — ніколи).",
      "adm.saveErr": "Не вдалося зберегти: {e}",
      "film.special": "Спецпоказ (не зараховується до значків)", "hub.special": "спецпоказ",
      "film.invitation": "Приватний показ", "film.private": "Приватний показ", "film.credited": "✓ Відвідано", "miss.btn": "Я пропустив(-ла)", "miss.did": "Ви пропустили цей показ", "miss.undo": "Я все-таки був(-ла)", "miss.err": "Не вдалося зберегти. Спробуйте ще раз.", "miss.admin": "Кажуть, що пропустили: {f}", "src.admin": "Додано адміністратором",
      "mem.creditShow": "Зарахувати показ", "mem.pickShow": "Оберіть показ", "mem.addShow": "Додати відвідування",
      "ach.title": "Досягнення", "ach.earned": "Отримано {n} з {m}", "ach.locked": "Ще не отримано",
      "ach.progress": "{v} / {t}", "ach.seeAll": "Усі досягнення →",
      "ach.statFilms": "Фільмів переглянуто", "ach.statCountries": "Країн", "ach.statDecades": "Десятиліть",
      "av.title": "Ваше зображення", "av.help": "Завантажте фото (JPG, PNG або WebP, до 5 МБ). Ми обріжемо його до квадрата. Або оберіть одного з наших ілюстрованих персонажів.",
      "av.upload": "Завантажити фото", "av.reset": "Стандартне зображення", "av.pick": "Або оберіть персонажа",
      "av.saved": "Зображення оновлено.", "av.badType": "Використайте зображення JPG, PNG або WebP.", "av.tooBig": "Зображення більше за 5 МБ.",
      "av.err": "Не вдалося оновити зображення. Спробуйте ще раз.", "av.working": "Завантаження…",
      "av.projectionist": "Кіномеханік", "av.usher": "Білетерка", "av.director": "Режисерка", "av.critic": "Кінокритик",
      "av.screenwriter": "Сценаристка", "av.starlet": "Кінозірка", "av.cinematographer": "Оператор", "av.popcorn": "Продавець попкорну",
      "pp.title": "Приватне фото (лише для адміністраторів)", "pp.help": "Це фото бачать тільки адміністратори. Його ніколи не показують учаснику чи на публічному сайті.",
      "pp.upload": "Завантажити приватне фото", "pp.replace": "Замінити", "pp.remove": "Прибрати", "pp.none": "Приватного фото ще немає.",
      "pp.confirm": "Прибрати це приватне фото?",
      "adm.tab.achievements": "Досягнення",
      "ach2.help": "Правила (пороги, режисери, дати) зберігаються в config/achievements.json. Тут можна перейменувати або вимкнути досягнення.",
      "ach2.on": "Увімк.", "ach2.rule": "Правило", "ach2.save": "Зберегти досягнення", "ach2.saved": "Досягнення збережено.",
      "err.account": "Ви увійшли, але зараз не вдалося завантажити ваш акаунт. Оновіть сторінку за хвилину.",
      "seen.elsewhere": "Бачили деінде", "seen.elsewhereOn": "✓ Бачили деінде", "seen.kcs": "✓ Бачили в KCS",
      "seen.title": "Переглянуті фільми", "seen.of": "{n} з {m} фільмів ({p}%)", "seen.split": "{k} у KCS · {e} деінде",
      "seen.filter": "Переглянуті", "seen.yes": "Переглянуті", "seen.no": "Ще не бачили", "seen.notYet": "Що ви ще не бачили",
      "seen.hint": "«Бачили деінде» рахується лише в цей відсоток, не в кредити, значки чи досягнення.",
      "seen.err": "Не вдалося зберегти. Спробуйте ще раз.",
      "ord.allOnDate": "усі {n} покази цього дня", "ord.progress": "Імпорт… оброблено {n} з {m} рядків",
      "rt.members": "Учасники KCS ★ {a} ({n})", "rt.letterboxd": "Letterboxd ★ {a}", "rt.yours": "Ваша оцінка",
      "rt.remove": "Прибрати", "rt.only": "Оцінити фільм можуть учасники, які були на його показі в KCS.",
      "rt.star": "{n} зірок", "rt.clear": "Очистити", "rt.rateN": "Оцінка {n} з 5", "rt.saved": "Збережено ✓", "rt.cleared": "Оцінку видалено", "rt.youRated": "Ваша оцінка", "rt.err": "Не вдалося зберегти оцінку. Спробуйте ще раз.", "rt.rateIt": "Оцініть",
      "rt.rateLead": "Як вам? Показуємо лише середні оцінки; ваша залишається приватною.",
      "rt.top": "Топ-10 учасників", "rt.sort": "Сортування", "rt.sortRecent": "Нещодавно показані", "rt.sortRated": "Найвище оцінені учасниками",
      "nav.candidates": "Наступні фільми", "cand.title": "Фільми, яких ми ще не показували", "cand.lead": "Кандидати на майбутні покази KCS. Позначте ті, що хочете подивитися.",
      "cand.want": "Хочу подивитися", "cand.wantOn": "✓ Хочу подивитися", "cand.wants": "Хочуть подивитися: {n}", "cand.wants1": "Хоче подивитися: 1",
      "cand.empty": "Кандидатів поки немає", "cand.badge": "Кандидат", "cand.signIn": "Увійдіть, щоб позначити фільми, які хочете подивитися.",
      "poll.title": "Голосування: що покажемо далі?", "poll.closes": "Голосування до {d}", "poll.vote": "Голосувати", "poll.yours": "Ваш голос",
      "poll.change": "Голос можна змінити до завершення.", "poll.closed": "Голосування завершено {d}", "poll.votes": "Голосів: {n}", "poll.votes1": "Голосів: 1", "poll.signIn": "Увійдіть, щоб проголосувати.",
      "poll.results": "Результати", "poll.lastResult": "Минуле голосування",
      "adm.tab.candidates": "Майбутні фільми", "admc.wanted": "Найбажаніші", "admc.film": "Фільм", "admc.n": "Хочуть подивитися",
      "admc.newPoll": "Нове голосування", "admc.pick": "Оберіть 3 або 4 кандидати", "admc.closes": "Завершення (останній день)", "admc.create": "Створити",
      "admc.polls": "Голосування", "admc.open": "триває", "admc.closedLbl": "завершено", "admc.delete": "Видалити", "admc.confirm": "Видалити це голосування разом із голосами?",
      "admc.created": "Голосування створено.", "admc.pickErr": "Оберіть 3 або 4 фільми і дату завершення (сьогодні або пізніше).",
      "rv.title": "Коротко від учасників", "rv.yours": "Ваш відгук одним рядком (необов’язково, до 280 символів)", "rv.save": "Зберегти", "rv.delete": "Видалити",
      "rv.saved": "Збережено.", "rv.none": "Відгуків поки немає.", "rv.member": "Учасник KCS", "rv.hidden": "Приховано адміністратором", "rv.hide": "Приховати",
      "rv.unhide": "Показати", "rv.err": "Не вдалося зберегти. Спробуйте ще раз.", "rv.rateFirst": "Спершу оцініть фільм, потім додайте відгук.",
      "dc.title": "Обговорення", "dc.lead": "Нотатки, посилання й думки учасників KCS.", "dc.empty": "Дописів ще немає. Почніть розмову.",
      "dc.placeholder": "Поділіться думками, нотатками чи посиланнями…", "dc.post": "Опублікувати", "dc.reply": "Відповісти", "dc.replyPh": "Напишіть відповідь…",
      "dc.cancel": "Скасувати", "dc.edit": "Редагувати", "dc.save": "Зберегти", "dc.delete": "Видалити", "dc.confirmDelete": "Видалити цей допис?",
      "dc.edited": "змінено", "dc.deleted": "[видалено]", "dc.hostNotes": "Нотатки ведучого", "dc.hidden": "Приховано адміністратором",
      "dc.pin": "Закріпити", "dc.unpin": "Відкріпити", "dc.hide": "Приховати", "dc.unhide": "Показати", "dc.member": "Учасник KCS",
      "dc.locked": "Позначте вище «Я був(ла) там», щоб долучитися до обговорення.", "dc.signIn": "Увійдіть, щоб читати обговорення.",
      "dc.err_rate_limited": "За останню годину ви написали багато дописів. Спробуйте трохи згодом.", "dc.err_too_long": "Задовго (максимум {n} символів).",
      "dc.err_empty": "Спершу напишіть щось.", "dc.err": "Не вдалося зберегти. Спробуйте ще раз.",
      "adm.tab.activity": "Активність", "act.digestOn": "Щоденний лист на {to}: активність за вчора, після {h}:00 за Києвом", "act.last": "Останній лист: {d} ({n} дій)",
      "act.none": "Того дня нічого.", "act.all": "Усе", "act.g.tickets": "Квитки", "act.g.seats": "Приватні покази", "act.g.future": "Майбутні фільми",
      "act.g.films": "Оцінки, відгуки, дописи", "act.g.attendance": "Я там був", "act.g.members": "Учасники", "act.g.other": "Інше",
      "act.days": "Показати", "act.d7": "7 днів", "act.d30": "30 днів", "act.lead": "Що учасники робили на сайті (дії адміністраторів не показано).",
      "adm.tab.discussions": "Обговорення", "ad.none": "Дописів ще немає.", "ad.film": "Фільм", "ad.author": "Автор", "ad.post": "Допис", "ad.when": "Коли", "ad.reply": "відповідь", "ad.pinned": "закріплено",
      "em.title": "Email", "em.signin": "Email для входу", "em.linked": "Пов’язані адреси", "em.none": "Пов’язаних адрес немає.", "em.add": "Пов’язати ще одну адресу",
      "em.link": "Пов’язати", "em.remove": "Відв’язати", "em.help": "Квитки, куплені з пов’язаної адреси (і відкладені для неї), зараховуються цьому учаснику.",
      "em.inUse": "Ця адреса належить іншому учаснику.", "em.bad": "Це не схоже на адресу email.",
"poll.endsIn": "Закриється через {t}", "poll.hiddenRes": "Результати покажемо, коли голосування закриється.", "poll.target": "Переможець буде показаний {d}.", "poll.chose": "Учасники обрали: {f}", "poll.tie": "Нічия: {f}", "poll.noVotes": "Ніхто не проголосував.", "cd.d": "{n} д", "cd.h": "{n} год", "cd.m": "{n} хв", "cd.soon": "менше хвилини",
      "admc.closesAt": "Голосування закривається (за Києвом)", "admc.target": "Дата показу переможця", "admc.createScreening": "Створити показ: {f}, {d}", "admc.screeningAdded": "Показ додано ({s}). Він зʼявиться на сайті після наступного деплою (вночі або запустіть Deploy).", "admc.mailSent": "Результати надіслано {d}", "admc.winner": "Переможець: {f}", "admc.tiePick": "Нічия: створити показ для", "admc.date": "Дата", "admc.err_bad_closes": "Оберіть час закриття в майбутньому.", "admc.err_bad_target": "Дата показу має бути не раніше дати закриття.",
      "ta.announce": "Публічний анонс (Київ; Кінофіли отримають лист за 24 години до нього)", "ta.hsSent": "Лист для Кінофілів надіслано {d}, отримувачів: {n}.", "ta.hsSkipped": "Листа для Кінофілів не буде: на момент збереження до анонсу було менше 24 годин.", "ta.hsPending": "Лист для Кінофілів піде {d} (якщо продаж буде відкритий).", "ta.hsSending": "Лист для Кінофілів надсилається…", "ta.warn_headsup_too_late": "Збережено. До анонсу менше 24 годин, тож листа для Кінофілів не буде.", "ta.cinephiles": "Експорт Кінофілів CSV (Mailchimp)",
      "nl.label": "Надсилайте мені щотижневу розсилку KCS (покази та події). Відписатися можна будь-коли.", "club.join": "Kyiv Cinema Society — це клуб для учасників. Членство включає листи клубу: покази, запрошення на Intermission і щотижневу записку.", "club.switch": "Листи клубу (покази, запрошення на Intermission, щотижнева записка)", "club.switchHelp": "Це частина членства. Вимкнути їх означає вийти з клубу: ви не зможете запитувати місця на Intermission чи купувати квитки, доки не увімкнете їх знову.", "club.offConfirm": "Вимкнути листи клубу? Це означає вийти з клубу: ви не зможете запитувати місця на Intermission чи купувати квитки, доки не увімкнете їх знову.", "club.on": "Листи клубу увімкнено. З поверненням!", "club.off": "Листи клубу вимкнено.", "club.gateTitle": "Листи клубу — частина членства", "club.gateText": "Kyiv Cinema Society — клуб для учасників, і листи клубу (покази, запрошення на Intermission і щотижнева записка) йдуть разом із членством. Зараз вони у вас вимкнені. Увімкніть їх, щоб продовжити.", "club.gateBtn": "Увімкнути листи клубу і продовжити", "club.notNow": "Не зараз", "club.blocked": "Листи на {e} не доходять (адреса повернула лист або позначила його як спам). Змініть email у профілі й спробуйте ще раз.", "club.toProfile": "До мого профілю", "club.err": "Не вдалося увімкнути листи клубу. Спробуйте ще раз.",
      "nl.kept": "Ця адреса раніше відписалася. Ми надіслали вам посилання: натисніть його, щоб підтвердити, і ви знову в списку.",
      "adm.tab.newsletter": "Розсилка", "nla.title": "Список розсилки", "nla.empty": "Контактів ще немає: імпортуйте експорт Mailchimp нижче.",
      "nla.st.subscribed": "Підписані", "nla.st.pending": "Чекають підтвердження", "nla.st.unsubscribed": "Відписалися", "nla.st.cleaned": "Очищені (погана адреса)",
      "nla.st.bounced": "Повернення", "nla.st.complained": "Позначили як спам", "nla.sender": "Відправник", "nla.prod": "Робочий доступ", "nla.sandbox": "Пісочниця",
      "nla.quota": "Надіслано за 24 год: {s} з {m} · макс. {r}/с", "nla.lastImport": "Останній імпорт", "nla.csv": "Завантажити контакти (CSV)",
      "nla.rules": "Розсилку отримують лише ті, хто погодився. Відписані, очищені, повернені адреси та скарги на спам ніколи не отримують листів, навіть якщо знову поставлять позначку: вони отримують посилання для підтвердження й повертаються, лише якщо натиснуть його. У кожному листі є відписка в один клік.",
      "nla.impTitle": "Імпорт експорту Mailchimp", "nla.impHelp": "Завантажте експорт аудиторії Mailchimp (.zip) або його CSV-файли (subscribed / unsubscribed / cleaned). Спершу побачите пробний прогін; нічого не зберігається й нікому не надсилається. Зберігаються лише email, імена, теги, статус і дати (без IP-адрес і місць).",
      "nla.impFiles": "Експорт .zip або CSV-файли", "nla.impPreview": "Пробний прогін", "nla.dry": "Пробний прогін (ще нічого не збережено)", "nla.matched": "{n} збігаються з обліковими записами",
      "nla.dryMore": "Уже в нашому списку: {a}. Підписки з сайту, які теж додадуться: {s}. Пропущено некоректних рядків: {i}.", "nla.ignored": "Пропущені файли: {f}.",
      "nla.conflicts": "Конфліктів: {n}. Відписка завжди переважає.", "nla.noConflicts": "Конфліктів немає.", "nla.site": "Сайт", "nla.result": "Результат",
      "nla.impCommit": "Імпортувати {n} контактів", "nla.impConfirm": "Імпортувати {n} контактів зараз? Жодних листів не надсилається.", "nla.imported": "Імпортовано {n} контактів; додано підписок із сайту: {s}.",
      "nla.newTitle": "Нова розсилка", "nla.editTitle": "Чернетка розсилки", "nla.subject": "Тема", "nla.bodyEn": "Англійською", "nla.bodyUk": "Українською",
      "nla.mdHelp": "Форматування: # Заголовок, ## Підзаголовок, **жирний**, *курсив*, [текст посилання](https://...), - пункт списку, ![](https://зображення) окремим рядком, [[Текст кнопки|https://...]] окремим рядком для кнопки.",
      "nla.image": "Вставити зображення", "nla.uploading": "Завантаження…", "nla.imgDone": "Зображення вставлено.", "nla.imgFail": "Не вдалося завантажити зображення.",
      "nla.screenings": "Додати найближчі покази (з посиланнями на квитки)", "nla.save": "Зберегти чернетку", "nla.saved": "Чернетку збережено.", "nla.delete": "Видалити чернетку", "nla.delConfirm": "Видалити цю чернетку?",
      "nla.preview": "Надіслати [Preview] на {to}", "nla.previewSent": "Пробний лист надіслано на {to}.", "nla.previewed": "Пробний лист надіслано {d}. Після змін потрібен новий.",
      "nla.previewFirst": "Спершу надішліть собі пробний лист; потім можна надіслати всім.", "nla.sendN": "Надіслати {n} підписникам",
      "nla.sendConfirm": "Надіслати «{s}» {n} підписникам зараз? Це не можна скасувати.", "nla.countChanged": "Кількість підписників змінилася. Перевірте нове число й натисніть «Надіслати» ще раз.",
      "nla.at": "або о (Київ)", "nla.schedule": "Запланувати", "nla.schedConfirm": "Запланувати розсилку на {d} (Київ) для підписників на той момент (зараз {n})?", "nla.scheduled": "Заплановано.",
      "nla.scheduledFor": "Заплановано на {d} ({n} підписників на момент планування).", "nla.unschedule": "Скасувати план",
      "nla.progress": "Надсилання… надіслано {s}, лишилось {r}. Не закривайте сторінку (якщо закриєте, надсилання триватиме щоп’ять хвилин).", "nla.done": "Надіслано {n} підписникам.",
      "nla.sendingNow": "Надсилається «{s}»: {n} з {t}.", "nla.resume": "Продовжити надсилання", "nla.sending": "надсилається",
      "nla.past": "Минулі розсилки", "nla.when": "Надіслано", "nla.sent": "Передано в SES", "nla.bounces": "Повернення", "nla.complaints": "Скарги на спам", "nla.unsubs": "Відписки",
      "nla.failed": "помилок: {n}", "nla.none": "Ще немає.", "nla.statsHelp": "Повернення та скарги беруться зі списку блокування SES і перевіряються кожні 10 хвилин.",
      "amn.title": "Розсилка", "amn.choice": "Вибір", "amn.yes": "Погодився", "amn.no": "Відмовився", "amn.unset": "Ще не обирав", "amn.status": "Статус у списку", "amn.notIn": "Немає у списку", "amn.mc": "Експорт Mailchimp",
      "tk.cinephile": "Кінофіли ({n}+ показів) дізнаються про нові покази на 24 години раніше.", "prof.news": "Надсилати мені новини KCS (раннє сповіщення для Кінофілів, мої річні підсумки)",
      "rcc.title": "Ваш {y} у KCS", "rcc.count": "Показів цього року: {n}", "rcc.count1": "1 показ цього року", "rcc.none": "Ваш рік у кіно, значки й улюблені фільми.", "rcc.btn": "Переглянути свій рік →", "rcc.profile": "Ваші підсумки {y}", "rcc.profileTitle": "Ваш рік у KCS",
      "rc.share": "Поділитися", "rc.stories": "Завантажити для Stories (1080×1920)", "rc.shareText": "Мій {y} у Kyiv Cinema Society", "rc.hiddenNote": "Ваш профіль приховано, тож це посилання працює лише для вас. Щоб поділитися, вимкніть «Приховати мій профіль» у Профілі.", "rc.twin": "Кінодвійник", "rc.films2": "фільмів переглянуто", "rc.topBadge": "Найвищий значок",
      "rcm.title": "Адмін: лист із підсумками", "rcm.help": "Крок 1 надсилає [Preview] на вашу адресу. Крок 2 зʼявиться після цього й надішле підсумки {y} кожному учаснику з показами у {y} (хто вимкнув новини KCS, не отримає; ніхто не отримає двічі).", "rcm.preview": "Надіслати [Preview] мені", "rcm.previewSent": "Preview надіслано {d}. Перевірте його, а тоді:", "rcm.all": "Надіслати всім учасникам", "rcm.confirm": "Надіслати лист із підсумками {y} всім учасникам зараз? Це не скасувати.", "rcm.progress": "Надсилаємо… вже {s}", "rcm.done": "Надіслано {n} учасникам, завершено {d}.",
      "rc.title": "Ваш {y} у KCS", "rc.titleOf": "{y} у KCS: {name}", "rc.link": "Ваші підсумки {y} →", "rc.screenings": "показів",
      "rc.pct": "від усіх показів року", "rc.films": "Фільми", "rc.top": "Найкращий фільм", "rc.zub": "у Зубирії", "rc.inter": "приватних показів",
      "rc.badge": "Значок", "rc.badges": "Нові досягнення", "rc.none": "Цього року показів KCS поки немає.",
      "rc.public": "Зробити підсумки публічними", "rc.publicHelp": "Типово вимкнено. Якщо увімкнути, сторінку побачить кожен, хто має посилання (ім’я, аватар і фільми вище).",
      "rc.shareLink": "Посилання", "rc.copy": "Копіювати", "rc.copied": "Посилання скопійовано.", "rc.image": "Завантажити зображення (1080×1350)",
      "rc.notFound": "Ці підсумки не публічні.", "rc.newBadge": "Нове цього року",
      "nav.future": "Майбутні фільми", "fut.title": "Майбутні фільми", "fut.lead": "Фільми, яких KCS ще не показував. Допоможіть обрати наступні в «Кінопробах», а серцем позначайте фільми для власного списку.",
      "fut.coming": "Незабаром", "fut.comingLead": "Підтверджено для майбутнього показу KCS (квитки ще не в продажу).", "fut.mostWanted": "Найбажаніші",
      "st.title": "Кінопроби", "st.lead": "Сьогодні кінопроби для нашого екрана проходять десять фільмів. На які з них ви б прийшли?",
      "st.from": "З нашого короткого списку та пропозицій учасників. Щодня у вас своя випадкова десятка.",
      "st.yes": "Хочу побачити", "st.no": "Не для мене", "st.progress": "{n} з {t}", "st.done": "На сьогодні знято! Завтра ще десять фільмів.",
      "st.finished": "Ви переглянули весь короткий список. Нові фільми зʼявляться, коли їх запропонують учасники.", "st.err": "Не вдалося зберегти. Спробуйте ще раз.",
      "st.signIn": "Увійдіть, щоб узяти участь у кінопробах", "st.owner": "Це бачите лише ви: ваші відповіді не враховуються, бо ваші серця формують короткий список.",
      "st.ranking": "Переглянути рейтинг", "sta.title": "Рейтинг кінопроб", "sta.help": "Частка учасників, які б прийшли, щойно фільм набере відповідей: {min}. Це бачите лише ви. Фільмів у короткому списку: {n}; ваші відповіді не враховуються.",
      "sta.pct": "Прийшли б", "sta.answers": "Відповіді", "sta.why": "Чому в списку", "sta.owner": "ваше серце", "sta.member": "пропозиція", "sta.hearts": "3+ серця",
      "sta.none": "Жоден фільм ще не набрав відповідей: {min}.", "sta.waiting": "Ще замало відповідей ({n})",
      "fut.all": "Усі фільми", "fut.mine": "Мій список", "fut.mineEmpty": "У вашому списку ще нічого немає. Натисніть ♥ на будь-якому фільмі.", "fut.signInMine": "Увійдіть, щоб вести власний список.",
      "fut.search": "Пошук: назва, режисер або актор", "fut.decade": "Десятиліття", "fut.sort": "Сортування", "fut.sortRandom": "Перемішати (щодня інакше)",
      "fut.sortWanted": "Найбажаніші", "fut.sortYearNew": "Рік (новіші)", "fut.sortYearOld": "Рік (старші)", "fut.sortRating": "Рейтинг Letterboxd",
      "fut.count": "Фільмів: {n}", "fut.more": "Показати ще", "fut.heart": "Хочу подивитися", "fut.heartOn": "У вашому списку", "fut.badge": "Майбутні фільми",
      "fut.confirmedBadge": "Незабаром", "fut.adminConfirm": "Позначити «Незабаром»", "fut.adminUnconfirm": "Зняти «Незабаром»", "fut.adminRemove": "Прибрати з «Майбутніх фільмів»",
      "fut.removed": "Прибрано.", "fut.pending": "Постер і деталі з’являться після наступного оновлення сайту.",
      "fs.title": "Запропонувати фільм", "fs.hint": "Вставте посилання на фільм на Letterboxd. Фільми з рейтингом від {r} на Letterboxd, до {n} на тиждень.",
      "fs.listed": "Уже в «Майбутніх фільмах».", "fs.listedHeart": "Уже в «Майбутніх фільмах». Натисніть ♡, щоб додати до свого списку.", "fs.listedMine": "Уже в «Майбутніх фільмах», і ви його вже позначили.",
      "fs.screenedNote": "KCS уже показував цей фільм.", "fs.view": "Сторінка фільму",
      "fs.hint2": "Введіть назву фільму (англійською чи українською). Фільми з рейтингом від {r} на Letterboxd, до {n} на тиждень.", "fs.q": "Назва фільму", "fs.search": "Шукати",
      "fs.searching": "Шукаємо…", "fs.none": "Нічого не знайдено. Додайте рік (напр. Stalker 1979) або вставте посилання Letterboxd нижче.",
      "fs.more": "Не той фільм? Додайте рік до пошуку або вставте посилання Letterboxd нижче.", "fs.orLink": "Або вставте посилання Letterboxd",
      "fs.add": "Додати", "fs.st_listed": "Уже в «Майбутніх фільмах»", "fs.st_screened": "Уже показували", "fs.st_pending": "Чекає на перевірку рейтингу",
      "fs.st_unavailable": "Не можна додати", "fs.st_low_rating": "Рейтинг на Letterboxd нижче {r}", "fs.st_no_rating": "Ще немає рейтингу на Letterboxd",
      "fs.err_search_failed": "Пошук зараз не працює. Спробуйте за хвилину або вставте посилання Letterboxd.",
      "fs.err_short_link_failed": "Не вдалося відкрити коротке посилання. Пошукайте за назвою.",
      "fs.url": "Посилання Letterboxd", "fs.btn": "Додати до «Майбутніх фільмів»", "fs.locked": "Відвідайте {need} покази, щоб пропонувати фільми (у вас {have}).",
      "fs.added": "Додано: {t}. Постер і деталі з’являться після наступного оновлення сайту.",
      "fs.pendingOk": "Дякуємо! Зараз не вдалося зв’язатися з Letterboxd, тож рейтинг фільму {t} перевіримо вночі. Якщо він {r} або вищий, фільм з’явиться в «Майбутніх фільмах».",
      "fs.err_bad_url": "Вставте посилання letterboxd.com/film/...", "fs.err_already_screened": "KCS уже показував цей фільм.",
      "fs.err_already_listed": "Цей фільм уже є в «Майбутніх фільмах».", "fs.err_already_pending": "Цей фільм уже чекає на перевірку рейтингу.",
      "fs.err_not_allowed": "Цей фільм не можна додати.", "fs.err_weekly_limit": "Цього тижня ви вже додали {n} фільми. Спробуйте за кілька днів.",
      "fs.err_low_rating": "Рейтинг на Letterboxd {a}: нижче за мінімум клубу {r}.", "fs.err_no_rating": "У цього фільму ще немає рейтингу на Letterboxd, тож його не можна додати.",
      "fs.by": "Запропонував(ла): {n}", "fs.byMember": "учасник", "fs.rm": "Прибрати", "fs.rmQ": "Прибрати цей фільм?", "fs.rmYes": "Так, прибрати", "fs.cancel": "Скасувати",
      "admf.sugg": "Пропозиції учасників", "admf.suggNew": "Додано за останні 7 днів: {n}", "admf.suggBy": "Хто", "admf.suggWhen": "Додано", "admf.suggStatus": "Статус",
      "admf.st_live": "У «Майбутніх фільмах»", "admf.st_pending": "Чекає на перевірку рейтингу", "admf.st_removed": "Прибрано", "admf.st_rejected": "Відхилено",
      "admf.rej_low_rating": "низький рейтинг", "admf.rej_no_rating": "немає рейтингу", "admf.rej_lookup_failed": "Letterboxd недоступний",
      "admf.add": "Додати фільм", "admf.url": "Посилання Letterboxd (напр. https://letterboxd.com/film/perfect-days-2023/)", "admf.addBtn": "Додати",
      "admf.added": "Додано: {t}", "admf.badUrl": "Вставте посилання letterboxd.com/film/...", "admf.screened": "KCS уже показував цей фільм.",
      "admf.confirmed": "Незабаром (підтверджено)", "admf.removed": "Прибрані фільми", "admf.restore": "Повернути", "admf.pollSearch": "Додати інший фільм до голосування",
      "rt.locked": "Позначте «Я там був(-ла)» (або пов’яжіть квиток), щоб оцінити фільм.", "rt.lockedShort": "Спершу позначте «Я там був(-ла)»", "rt.signIn": "Увійдіть, щоб оцінювати фільми, які бачили в KCS.",
      "rc.fromList": "з вашого списку «Майбутні фільми» показано",
      "att.title": "Відвідування (від адміністратора)", "att.help": "Позначте покази, де учасник був без квитка (ведучі, гості, запрошення). Окремо від квитків; повторний імпорт цього не змінює.",
      "att.all": "Позначити всі", "att.none": "Зняти всі", "att.save": "Зберегти відвідування", "att.saved": "Збережено: додано {g}, прибрано {r}.", "att.ticket": "квиток", "att.honor": "Я там був(-ла)",
      "vote.locked1": "Приходьте на один показ, і зможете голосувати.", "vote.locked": "Відвідайте {need} покази, щоб голосувати (у вас {have})",
      "req.request": "Запросити зарахування", "req.pending": "Очікує підтвердження", "req.cancel": "Скасувати запит",
      "req.help": "Квитків у профілі ще немає, тож відвідування спершу підтверджує адміністратор.", "rt.pending": "Зарахування за цей фільм очікує підтвердження; оцінити можна буде після нього.",
      "rt.request": "Спершу запросіть зарахування показу; оцінити можна буде після підтвердження адміністратором.",
      "adm.tab.claims": "Запити на зарахування", "pc.none": "Запитів немає.", "pc.member": "Учасник", "pc.screening": "Показ", "pc.asked": "Запит",
      "pc.approve": "Підтвердити", "pc.reject": "Відхилити", "pc.approveSel": "Підтвердити вибрані", "pc.rejectSel": "Відхилити вибрані", "pc.done": "Готово: {n}.",
      "flag.silent": "Німий", "flag.bw": "Чорно-білий", "flag.admin": "Адмін: позначки фільму (для значків і фільтрів «Майбутніх фільмів»)",
      "fut.flagAny": "Будь-які", "fut.flagFilter": "Тип", "fut.onlySilent": "Німі фільми", "fut.onlyBw": "Чорно-білі",
      "att2.title": "Відвідування", "att2.summary": "Відвідано показів: {n}: за квитком {x}, «Я там був(-ла)» {y}, від адміністратора {z}, очікують {p}",
      "att2.attended": "Відвідані", "att2.none": "Відвіданих показів ще немає.", "att2.ticket": "Квиток", "att2.honor": "Я там був(-ла)", "att2.admin": "Адмін",
      "att2.remove": "Прибрати", "att2.confirmRemove": "Прибрати це зарахування?", "att2.upcoming": "Квитки на майбутні покази (зарахуються після дати): {n}",
      "att2.pending": "Запити на розгляді", "att2.add": "Додати відвідування (без квитка)", "att2.addHelp": "Покази, за які учасник ще не має зарахування. Позначте ті, де він був без квитка (ведучі, гості, запрошення), і збережіть.",
      "att2.allAttended": "Учасник має зарахування за кожен минулий показ.", "att2.save": "Зберегти", "att2.saved": "Додано: {n}.",
      "mn.title": "Ім’я", "mn.save": "Зберегти ім’я", "mn.saved": "Ім’я збережено.",
      "lb.title": "Рейтинг глядачів", "lb.all": "За весь час", "lb.year": "Цього року", "lb.screenings": "показів", "lb.member": "Учасник KCS",
      "lb.you": "Ви", "lb.yourRank": "Ваше місце: #{r}, показів: {n}", "lb.empty": "У рейтингу поки нікого немає.",
      "lb.optedOut": "Вас приховано з рейтингу (Профіль).", "lb.optIn": "Показувати мене в рейтингу",
      "lb.optHelp": "Учасники, які увійшли, бачать ваше ім’я, першу літеру прізвища, аватар, значок і кількість показів.",
      "dn.title": "Оберіть ім’я для відображення", "dn.hint": "Видно іншим учасникам. Досить імені або нікнейму.", "dn.save": "Зберегти",
      "dn.later": "Не зараз", "dn.block": "Щоб продовжити, оберіть ім’я для відображення. Змінити його можна пізніше в Профілі.", "dn.required": "Введіть ім’я для відображення.", "in.internal": "Внутрішнє ім’я (лише для адмінів)",
      "in.internalHelp": "Бачать лише адміністратори. Не замінює ім’я, яке обрав учасник.", "in.saved": "Внутрішнє ім’я збережено.",
      "mp.section": "Ваш профіль для учасників", "mp.hide": "Приховати мій профіль", "mp.publicHelp": "Ваш профіль бачать лише учасники, які увійшли, ніколи не публічно: ім’я, аватар, значок, кількість показів, досягнення, біо, улюблені фільми, серця в «Майбутніх фільмах» і фільми, які ви бачили в KCS. Ваші річні підсумки теж можна поширити: їх побачить кожен, хто має посилання. Позначте, щоб приховати і те, і інше.", "mp.films": "Фільми, переглянуті в KCS",
      "mp.bio": "Про мене", "mp.bioUk": "Про мене українською (необовʼязково)", "mp.bioUkAdd": "Додати українську версію (необовʼязково)", "mp.bioUkHelp": "Її бачать ті, хто переглядає сайт українською. Якщо порожньо, вони бачать текст вище.", "mp.bioHelp": "До 600 символів. Видно у вашому профілі (і біля показів, які ви ведете).", "mp.hosted": "Веде покази", "mp.hostView": "Ведучий", "mp.favs": "Улюблені фільми (до 4)", "mp.favAdd": "Додати фільм (покази KCS або «Майбутні фільми»)", "mp.favRemove": "Прибрати",
      "mp.view": "Переглянути мій профіль", "mp.twin": "Знайти мого Кіноблизнюка", "mp.twinHelp": "Порівнює ваші оцінки з іншими учасниками, які теж увімкнули цю опцію. Показуємо лише фільми, а не ваші зірки.",
      "mp.screenings": "показів", "mp.badges": "Досягнення", "mp.hearts": "Хоче подивитися", "mp.preview": "Ваш профіль приховано: це бачите лише ви (Профіль).",
      "mp.notFound": "Цей профіль недоступний.", "mp.bioTooLong": "Біо: щонайбільше 160 символів.", "mp.badFavs": "Улюблені: до 4 різних фільмів.",
      "tw.title": "Кіноблизнюк", "tw.sync": "Збіг {p}%", "tw.shared": "Спільно оцінених фільмів: {n}", "tw.agree": "Ви погоджуєтеся щодо", "tw.disagree": "Найбільша розбіжність",
      "tw.optIn": "Увімкніть «Знайти мого Кіноблизнюка» в Профілі, щоб побачити, хто оцінює фільми як ви.", "tw.rateMore": "Оцініть щонайменше 5 фільмів, щоб знайти Кіноблизнюка (ви оцінили {n}).",
      "tw.notEnough": "Поки замало учасників, загляньте пізніше.", "tw.none": "Кіноблизнюка ще немає: ніхто з учасників, що увімкнули опцію, не має з вами 5 спільних оцінок.",
      "bg.title": "Значки", "bg.lead": "Як отримати кожен значок і скільки учасників його мають.", "bg.tiers": "Рівні", "bg.tiersLead": "Рівень зростає з кількістю показів KCS, які ви відвідали.",
      "bg.min": "від {n} показів", "bg.holders": "Учасників: {n}", "bg.holders1": "Учасників: 1", "bg.you": "Ви", "bg.yourTotal": "Ви відвідали показів: {n}.",
      "bg.achievements": "Досягнення", "bg.earned": "Отримано", "bg.link": "Значки →", "bg.descEn": "Опис (EN)", "bg.descUk": "Опис (UK)",
      "tip.tier": "{name}: від {min} показів.", "tip.next": "Далі: {name} — від {min}.", "tip.top": "Найвищий рівень.",
      "wt.title": "Хочуть подивитися", "wt.member": "Учасник", "wt.more": "+ще {n}", "wt.less": "Згорнути", "wt.you": "ви",
      "rv.title": "Приватний показ", "rv.request": "Запитати місце", "rv.note": "Нотатка для організатора (необовʼязково)", "rv.noteHint": "До 280 символів, напр. харчові обмеження чи запізнення.",
      "rv.cancel": "Скасувати запит", "rv.saveNote": "Оновити нотатку", "rv.requested": "Запит надіслано", "rv.waitlist": "Список очікування", "rv.approved": "Підтверджено", "rv.declined": "Відхилено", "rv.cancelled": "Скасовано",
      "rv.helpCancelled": "Ваше місце скасовано. Якщо все ж зможете прийти, надішліть запит ще раз.", "po.bring": "Взяти когось (+1)", "po.bringHelp": "Вашому гостю потрібен власний акаунт. Натисніть нижче, щоб отримати посилання, надішліть його гостю, і після входу він приєднається до вашого запиту. Посилання одноразове.", "po.newHint": "Хочете взяти когось? Спершу запитайте місце: потім отримаєте посилання +1 для гостя (йому потрібен власний акаунт).", "po.linkHelp": "Надішліть це посилання гостю. Він увійде (або створить акаунт) і приєднається до вашого запиту як +1. Посилання одноразове.", "po.copy": "Копіювати посилання", "po.copied": "Посилання скопійовано.", "po.cancelLink": "Скасувати посилання", "po.guest": "Ваш +1: {g}", "po.remove": "Прибрати гостя", "po.confirmRemove": "Прибрати гостя з цього запиту?", "po.waiting": "Чекаємо, поки гість відкриє посилання.", "po.asGuest": "Ви приходите як +1 учасника {h}.", "po.asGuestHelp": "Запит {h} покриває вас обох. Коли його підтвердять, ви отримаєте власний лист.", "po.leave": "Я не зможу прийти", "po.confirmLeave": "Відмовитися бути +1 для {h}? Його місце залишиться.", "po.title": "Вас запрошено як +1", "po.invite": "{h} хоче взяти вас як +1 на приватний показ фільму {f}, {d}.", "po.accept": "Приєднатися як +1 до {h}", "po.acceptHelp": "Ваше місце господар підтверджує разом із місцем {h}; ви отримаєте власний лист з деталями.", "po.err_guest_link_invalid": "Це посилання +1 більше не дійсне. Попросіть друга надіслати нове.", "po.err_own_link": "Це ваше власне посилання +1: надішліть його тому, кого берете з собою.", "po.err_has_own_request": "У вас уже є власний запит на цей показ. Скасуйте його, якщо хочете прийти як гість.", "po.err_already_guest": "Ви вже чийсь +1 на цей показ.", "po.err": "Щось пішло не так. Спробуйте ще раз.", "rv.err_guest_account_required": "Тепер гостям потрібен власний акаунт: скористайтеся посиланням +1.", "ra.guestLinked": "+1 (учасник): {g}", "ra.guestLinkOut": "Посилання +1 надіслано, ще не використано",
      "rv.help": "Кількість місць обмежена, кожен запит підтверджуємо електронним листом. Адресу надсилаємо лише підтвердженим гостям.",
      "rv.helpRequested": "Ми напишемо вам, щойно місце буде підтверджено.", "rv.helpWaitlist": "Наразі всі місця зайняті. Ви в списку очікування, і ми напишемо, якщо місце звільниться.",
      "rv.helpApproved": "Ваше місце підтверджено. Адреса й деталі прибуття — у листі-підтвердженні.",
      "br.title": "Що принести", "br.ask": "Чи могли б ви щось принести? Оберіть одну позицію: щойно ви її оберете, вона зникне зі списку для інших, тож ніщо не повториться.", "br.pick": "Я принесу це", "br.mine": "Ви приносите: {i}", "br.change": "Змінити", "br.none": "Цього разу ні", "br.allTaken": "Усе зі списку вже розібрали. Дякуємо!", "br.err_taken": "Це щойно хтось обрав. Будь ласка, оберіть інше.", "br.err": "Не вдалося зберегти. Спробуйте ще раз.", "br.choose": "Оберіть одне",
      "bra.title": "Що приносять гості", "bra.help": "Позначте, що потрібно цього разу (і скільки). Підтверджені гості обирають по одній позиції; обране зникає для інших. Кожна позиція з каталогу коштує менше приблизно $10.", "bra.note": "Примітка для гостей (над списком і в листі-підтвердженні)", "bra.notePh": "Я готую страви в марокканському стилі, але буду радий, якщо ви щось принесете.", "bra.custom": "Власні позиції", "bra.customPh": "напр. мʼятний чай", "bra.save": "Зберегти список", "bra.who": "Хто що приносить", "bra.nobody": "Ще ніхто нічого не обрав.", "bra.left": "залишилось {n}", "bra.qty": "Скільки", "bra.insert": "Вставити повідомлення «принесіть щось»", "bra.msg": "{note}Чи могли б ви щось принести? Оберіть одну позицію зі списку (обране зникає зі списку): {link}", "bra.saved": "Збережено.", "bra.count": "Потрібно позицій: {n}",
      "rv.helpDeclined": "На жаль, цього разу ми не змогли запропонувати вам місце.", "rv.closed": "Запити на цей показ закрито.",
      "rv.closes": "Запити приймаємо до {d}.", "rv.signIn": "Увійдіть, щоб запитати місце", "rv.confirmCancel": "Скасувати запит на місце?",
      "rv.err": "Не вдалося зберегти запит. Спробуйте ще раз.", "rv.none": "Найближчим часом приватних показів немає.", "rv.time": "о {t}",
      "adm.tab.rsvps": "Intermission", "ra.none": "Приватних показів за останні 60 днів і найближчим часом немає.", "ra.defDetails": "Додається до кожного листа-підтвердження (наприклад, посилання на адресу)", "ra.defDetailsHint": "Лише в листах-підтвердженнях, після деталей самого показу. Ніколи не показується на сайті.", "ra.defSave": "Зберегти", "ra.approvedOf": "Підтверджено {n} з {m}", "ra.approvedN": "Підтверджено: {n}",
      "ra.requests": "Запитів: {n}", "ra.open": "Запити відкрито", "ra.closed": "Запити закрито", "ra.settings": "Налаштування показу",
      "ra.seats": "Місць (порожньо = без обмеження)", "ra.time": "Початок (Київ)", "ra.closes": "Запити до (Київ; порожньо = за 1 годину до початку)",
      "ra.details": "Приватні деталі (лише адмін)", "ra.detailsHelp": "Адреса та деталі прибуття. Ніколи не показуються на сайті; лише в листах-підтвердженнях.",
      "ra.save": "Зберегти", "ra.saved": "Збережено.", "ra.member": "Учасник", "ra.credits": "Зарахування", "ra.telegram": "Telegram", "ra.note": "Нотатка",
      "ra.status": "Статус", "ra.asked": "Запит", "ra.approve": "Підтвердити", "ra.decline": "Відхилити", "ra.approveSel": "Підтвердити вибрані", "ra.declineSel": "Відхилити вибрані",
      "ra.note": "Примітка для учасника (необовʼязково)", "ra.notePh": "Напр.: На жаль, цього разу місць немає, наступного тижня ви перші в черзі.",
      "ra.noteHelp": "Додається до листа про підтвердження / відмову для тих, кого ви підтвердите або відхилите наступними (одного чи вибраних). Надсилається лише після вашого кліку.", "ra.noteSent": "Примітка",
      "ra.email": "Надсилати учасникам листи про підтвердження / відмову", "ra.done": "Готово: {n} (листів: {e}).", "ra.noRequests": "Запитів ще немає.", "ra.attended": "Був(-ла)",
      "ra.attHelp": "Підтверджені гості отримують зарахування автоматично. Зніміть позначку з тих, хто не прийшов.", "ra.noDetails": "Приватних деталей ще немає: у листах буде сказано, що адресу надішлемо окремо.",
      "ra.link": "Посилання", "ra.past": "Минулий",
      "tk.title": "Квитки", "tk.content": "У фільмі:", "tk.buy": "Купити квиток", "tk.buyN": "Купити квитків: {n}", "tk.signIn": "Увійдіть, щоб купити квитки", "tk.qty": "Квитки",
      "tk.guest": "Імʼя гостя для квитка {n} (необовʼязково)", "tk.left": "Залишилось місць: {n}", "tk.soldOut": "Розпродано", "tk.closed": "Продаж квитків закрито",
      "tk.price": "{p} за квиток", "tk.at": "о {t}", "tk.pay": "Оплата на захищеній сторінці Stripe (картка, Apple Pay або Google Pay). Місця тримаємо 15 хвилин.",
      "tk.paid": "Оплату отримано. Лист із квитком уже в дорозі; квитки нижче та у вашому Профілі.",
      "tk.paidWait": "Оплату отримано. Квиток оформлюється: оновіть сторінку за хвилину, якщо його ще немає.",
      "tk.cancelled": "Оплату скасовано: кошти не списано, місця звільнено.", "tk.err": "Не вдалося почати оплату. Спробуйте ще раз.",
      "tk.err_sold_out": "Недостатньо вільних місць для такої кількості квитків.", "tk.err_sales_closed": "Продаж квитків на цей показ закрито.",
      "tk.err_stripe_not_configured": "Онлайн-продаж квитків ще недоступний.", "tk.yours": "Ваші квитки", "tk.code": "Код",
      "tk.mine": "Мої квитки", "tk.none": "Квитків ще немає.", "tk.refunded": "Повернено", "tk.paidBadge": "Оплачено", "tk.guests": "Гості: {g}",
      "tk.qtyN": "Квитків: {n}", "tk.testOnly": "Тестовий режим: лише адміни", "tk.have1": "У вас 1 квиток", "tk.haveN": "У вас квитків: {n}", "tk.more": "Купити ще квитки", "ta.testOrder": "тест", "tk.err_test_mode_admin_only": "Продаж квитків тестується й поки недоступний учасникам.", "tk.qty1": "1 квиток",
      "adm.tab.tickets": "Квитки", "ta.stripe": "Stripe", "ta.mode": "Режим", "ta.test": "ТЕСТ", "ta.live": "LIVE", "ta.notSet": "Не підключено",
      "ta.key": "Секретний або обмежений ключ", "ta.keyHelp": "Зберігається лише в AWS Secrets Manager і більше не показується. Тестові ключі починаються з sk_test_ або rk_test_.",
      "ta.saveKey": "Зберегти ключ", "ta.keySaved": "Ключ збережено (режим {m}).", "ta.webhook": "Вебхук", "ta.webhookOn": "Підключено", "ta.webhookOff": "Не налаштовано",
      "ta.webhookBtn": "Створити вебхук", "ta.webhookRe": "Перестворити вебхук", "ta.webhookDone": "Вебхук створено.",
      "ta.url": "URL вебхука", "ta.liveOff": "Реальні платежі вимкнено: приймаються лише тестові ключі.", "ta.defaults": "Ціна за замовчуванням (останній квиток Squarespace): {p}",
      "ta.noDefaults": "Ціни зі Squarespace ще немає: повторно завантажте останній CSV замовлень в «Імпорт квитків».",
      "ta.on": "Продаж увімкнено", "ta.price": "Ціна квитка", "ta.currency": "Валюта (ISO, напр. UAH)", "ta.capacity": "Місткість (місць)",
      "tk.soldOutWl": "Розпродано · черга", "tk.guestHint": "Обліковий запис не потрібен: квиток надійде на email вище. Маєте обліковий запис?", "tk.signInShort": "Увійти", "wl.title": "Розпродано: станьте в чергу", "wl.help": "Якщо місця звільняться, ми запропонуємо їх за порядком черги листом і потримаємо для вас якийсь час (12 годин; 2 години в останні 2 дні; 30 хвилин у день показу).", "wl.seats": "Скільки місць", "wl.join": "Стати в чергу", "wl.signIn": "Увійдіть, щоб стати в чергу", "wl.waiting": "Ви №{p} у черзі (місць: {n}).", "wl.leave": "Вийти з черги", "wl.offerTitle": "Місця тримаємо для вас", "wl.offer": "Місць: {n}, тримаємо для вас до {d}. Якщо ви не купите до цього часу, вони перейдуть до наступної людини.", "wl.decline": "Мені не потрібно", "wl.confirmLeave": "Вийти з черги?", "wl.inList": "Черга", "wl.offeredShort": "Місця тримаємо для вас до {d}", "wl.err_not_sold_out": "Місця є: купіть їх вище.", "wl.err_already_waiting": "Ви вже в черзі.", "tk.cantCome": "Не зможу прийти", "tk.cantComeConfirm": "Віддати квиток(и)?\n\nКвитки не підлягають поверненню: кошти не повертаються. Ваші місця дістануться тим, хто хоче прийти. Скасувати це не можна.", "tk.cantComeRule": "Не зможете прийти? Дайте нам знати, щоб ваше місце дісталося комусь іншому. Квитки не підлягають поверненню, тож ви даруєте свій квиток. Дякуємо!", "tk.released": "Звільнено для черги · продано {s} з {n}", "tk.releasedHint": "Кошти повертаються за кожне місце, яке хтось купить. Непродані місця залишаються вашими, без повернення.", "tk.cantComeSignIn": "Уже маєте квиток? Увійдіть з адресою, на яку його купували, щоб побачити його або повідомити, що не зможете прийти.", "tk.donated": "Квиток подаровано", "tk.donatedHint": "Дякуємо, що повідомили! Ваше місце може дістатися комусь іншому.", "tk.notHere": "Маєте квиток, але не бачите його тут? Можливо, ви купували його з іншою адресою або на нашому старому сайті. Якщо не зможете прийти, просто напишіть нам.", "tk.nonRefund": "Квитки не підлягають поверненню. Якщо не зможете прийти, квиток можна подарувати на цій сторінці.", "tk.paidGuest": "Оплату отримано. Лист із квитком уже в дорозі.", "ta.waitlist": "Черга", "ta.wlNone": "У черзі нікого.", "ta.wlWaiting": "чекає (№{p})", "ta.wlOffered": "запропоновано до {d}", "ta.wlBought": "купив(ла) {n}", "ta.wlExpired": "час минув", "ta.wlLeft": "вийшов(ла)", "ta.wlRemoved": "видалено", "ta.wlOffer": "Запропонувати", "ta.wlRemove": "Видалити", "ta.wlSeats": "місць: {n}", "ta.wlConfirmRemove": "Видалити {b} з черги?", "ta.guest": "Гість", "ta.seatsLine": "Пропозиції тримають місць: {o} · звільнено, ще не продано: {r}", "ta.err_not_enough_free": "Недостатньо вільних місць для цього запиту.", "ta.time": "Початок (Київ)", "ta.address": "Адреса місця (сторінка фільму, Мої квитки та лист з квитком)", "ta.addressDefault": "(типова для цього місця)", "ta.mapUrl": "Посилання на Google Maps (https://)", "tk.map": "Мапа", "ta.venue": "Місце (у листі з квитком)", "ta.host": "Веде показ (імʼя; на сторінці фільму, в календарі та в листі з квитком; порожньо = нікого)", "film.hostedBy": "Веде показ: {n}", "ta.hostShort": "Веде показ", "tk.signinHead": "Увійдіть, щоб купити квитки", "tk.membersOnly": "Лише для учасників: увійдіть один раз, і вхід збережеться на рік. Потім ви одразу повернетеся сюди.", "tk.emailCode": "або отримайте код на email", "tk.emailIs": "Квиток надійде на email вашого облікового запису:", "ta.noAccount": "Показати лише замовлення без облікового запису", "in.once": "Увійдіть один раз, і на цьому пристрої вхід збережеться на рік.", "nla.autoTitle": "Розсилка", "nla.autoHelp": "Напишіть коротке привітання; решта збирається автоматично із сайту: найближчі публічні покази (постер, дата, місце, ведучий, Купити квиток / Стати в чергу / Розпродано), «Майбутні фільми» й поточне голосування та 3 останні покази для оцінки. Приватні покази ніколи не включаються. Підписникам нічого не надходить без вашого підтвердження.", "nla.defSubject": "Kyiv Cinema Society: upcoming screenings", "nla.greetEn": "Особисте привітання (англійською)", "nla.greetUk": "Особисте привітання (українською)", "nla.greetPh": "Thanks for making 2026 a great one, happy holidays and see you in 2027!", "nla.signature": "Підпис", "nla.advanced": "Додатково: інший текст (необовʼязково)", "nla.advHelp": "Показується після привітання.", "nla.testMe": "Надіслати тест мені ({to})", "nla.tested": "Тест надіслано {d}.", "nla.testFirst": "Спершу надішліть тест собі; тоді тут зʼявиться «Надіслати {n} підписникам».", "nla.testSent": "Тест надіслано на {to}.", "nla.changedTestAgain": "Ви змінили лист після останнього тесту. Спершу надішліть тест ще раз.", "nla.noPic": "Без зображення в листі: {f}. Постери перевіряють, перш ніж додати до листів, а цей ще не перевірено.", "nla.livePreview": "Попередній перегляд", "nla.phone": "Телефон", "nla.desktop": "Компʼютер", "tk.step1": "Крок 1 з 2: Ваші дані", "tk.name": "Імʼя та прізвище", "tk.contact": "Telegram або WhatsApp", "tk.optional": "(необовʼязково)", "tk.continue": "Перейти до оплати", "tk.step2": "Крок 2 з 2: оплата на захищеній сторінці Stripe (картка, Apple Pay або Google Pay). Ваше імʼя та email передаються туди, вводити їх ще раз не потрібно. Місця тримаємо 15 хвилин.", "tk.err_name_required": "Введіть імʼя та прізвище.", "tk.email": "Email для квитка", "tk.email2": "Введіть email ще раз", "tk.didYouMean": "Можливо, {e}?", "tk.useIt": "Так, {e}", "tk.keepMine": "Ні, моя адреса правильна", "tk.err_bad_email": "Введіть правильну адресу email: на неї надійде квиток.", "tk.err_email_mismatch": "Адреси email не збігаються.", "tk.err_email_typo": "Перевірте адресу email.", "ta.editBuyer": "Змінити імʼя/email покупця", "ta.resend": "Надіслати лист із квитком ще раз", "ta.buyerName": "Імʼя покупця", "ta.buyerEmail": "Email покупця", "ta.saveBuyer": "Зберегти", "ta.confirmResend": "Надіслати лист із квитком ще раз на {e}?", "ta.resent": "Лист із квитком надіслано на {e}.", "ta.buyerSaved": "Збережено.{l}", "ta.linkedNote": " Привʼязано до облікового запису з цією адресою.", "ta.emailWas": "було: {e}", "ta.checkoutName": "Імʼя під час оплати: {n}", "ta.previewTicket": "[Preview] листа з квитком мені", "ma.title": "Лист наступного ранку", "ma.on": "Надсилати лист наступного ранку (10:00 за Києвом після кожного показу)", "ma.help": "«Як вам [фільм]?» з оцінкою в один дотик і посиланням на «Майбутні фільми», усім, хто мав квиток (приватні покази: підтверджені місця), один раз на людину. Відписані / недоставлені адреси та учасники з вимкненими новинами KCS пропускаються. Preview надходить на {to}.", "ma.autoOn": "Листи наступного ранку увімкнено.", "ma.autoOff": "Листи наступного ранку вимкнено для всіх показів.", "ma.block": "Лист наступного ранку", "ma.sentLine": "Надіслано {d}: {n} ({m}).", "ma.mode.auto": "автоматично", "ma.mode.manual": "надіслав адмін", "ma.skipped": "Для цього показу пропущено.", "ma.recipients": "Отримувачів: {n}", "ma.auto": "Надійде автоматично о 10:00 за Києвом наступного дня.", "ma.previewed": "preview надіслано {d}", "ma.preview": "[Preview] мені", "ma.skip": "Пропустити цей показ", "ma.send": "Надіслати зараз ({n})", "ma.confirmSend": "Надіслати лист наступного ранку про {f} для {n} людей зараз?", "ma.sentN": "Надіслано: {n}.", "ma.previewSent": "[Preview] надіслано на {to}.", "ma.err_preview_first": "Спершу надішліть [Preview].", "ma.err_already_sent": "Для цього показу вже надіслано.", "ma.err_count_changed": "Кількість отримувачів змінилася. Оновіть сторінку й перевірте.", "ma.err_not_past": "Показ ще не відбувся.", "tg.title": "Гості (купили без облікового запису)", "tg.help": "Ті, хто купив як гість: імʼя під час оплати, email, покази, розсилка і коли зареєструвалися (якщо вже).", "tg.load": "Показати гостей", "tg.name": "Імʼя", "tg.email": "Email", "tg.bought": "Покази", "tg.news": "Розсилка", "tg.registered": "Зареєструвалися", "tg.ticked": "Позначили під час оплати", "tg.unticked": "Не позначили", "tg.notYet": "Ще ні", "tg.none": "Гостьових покупок ще немає.", "rate.title": "Оцініть фільм", "rate.how": "Як вам «{f}»?", "rate.expired": "Термін дії посилання минув.", "rate.err": "Щось пішло не так. Спробуйте ще раз.", "rate.preview": "Preview: ця оцінка не зберігається.", "rate.saved": "Збережено: {n} з 5. Торкніться іншої зірки, щоб змінити.", "rate.heldForEmail": "Вашу оцінку збережено за вашою адресою; вона додасться до облікового запису, коли ви зареєструєтеся з нею.", "rate.choose": "Допоможіть обрати, що дивимося далі", "rate.chooseHelp": "Щодня десять фільмів проходять кінопроби. Скажіть, на які з них ви б прийшли.", "rate.future": "Відкрити «Майбутні фільми»", "rate.seeFilm": "Сторінка фільму", "rate.joinTitle": "Приєднуйтеся до KCS (безкоштовно)", "rate.join": "Голосуйте за наступні покази, оцінюйте фільми, отримуйте значки й підсумки року та дізнавайтеся про нові покази раніше. Ваші квитки збережено за вашою адресою, вони зʼявляться, коли ви увійдете.", "rate.emailSignIn": "Увійти з email",
      "nlu.title": "Відписатися від листів клубу?", "nlu.ask": "Kyiv Cinema Society — клуб для учасників, і листи клубу йдуть разом із членством. Відписатися означає вийти з клубу: ви не зможете запитувати місця на Intermission чи купувати квитки. Повернутися можна будь-коли у профілі.", "nlu.btn": "Відписатися і вийти з клубу", "nlu.done": "Готово: листів клубу більше не буде. Щоб повернутися, увімкніть листи клубу у профілі.", "nlu.bad": "Посилання недійсне (або вже використане).",
      "nlc.title": "Підтвердження розсилки", "nlc.ask": "Знову отримувати розсилку Kyiv Cinema Society на цю адресу?", "nlc.btn": "Так, підписати мене", "nlc.done": "Підтверджено: ви знову в списку.", "nlc.bad": "Посилання недійсне (або вже використане).",
      "ha.linked": "Повʼязано з обліковим записом: ведучий бачить, хто купив квитки.", "hs.title": "Ваш показ: продані квитки", "hs.lead": "Це бачите лише ви та організатори.", "hs.of": "Продано {n} з {c}", "hs.n": "Продано: {n}", "hs.none": "Квитків ще не продано.", "hs.guests": "з гостями: {g}", "hs.unnamed": "+ {n} куплено на старому сайті (імені немає)", "hs.released": "Не зможуть прийти (місце пропонується іншим)", "hs.err": "Не вдалося завантажити продажі. Оновіть сторінку.", "ha.plain": "Лише імʼя, без облікового запису. Повʼяжіть його, щоб ведучий бачив, хто купив квитки.", "ha.unlink": "Відвʼязати", "ha.find": "Повʼязати з учасником:",
      "ha.findPh": "Імʼя, email або Telegram", "ha.none": "Нікого не знайдено.", "ha.needName": "У цього учасника ще немає імені на сайті: спершу введіть імʼя для показу.", "ha.useName": "Показувати імʼя «{n}»? (Скасувати = залишити введене.)", "ta.opens": "Продаж з (Київ; порожньо = зараз)", "ta.closes": "Продаж до (Київ; порожньо = початок)",
      "ta.imported": "Імпортовано зі Squarespace: {n} ({o} замовлень; тут не входять у місця)", "ta.save": "Зберегти", "ta.saved": "Збережено.", "ta.close": "Закрити продаж", "ta.csv": "Експорт CSV", "ta.sold": "Продано квитків: {t} · {a} · вільно: {l} · в оплаті: {h}",
      "ta.soldNoCap": "Продано квитків: {t} · {a}", "ta.refund": "Повернути", "ta.confirmRefund": "Повернути {a} для {b} і звільнити місць: {n}?", "ta.refunded": "Повернено",
      "ta.noSales": "Продажів ще немає.", "ta.none": "Найближчих публічних показів немає.", "ta.stripeLink": "Stripe", "ta.open": "У продажу", "ta.closedNow": "Не продається",
      "adm.tab.signin": "Вхід", "gs.on": "Увімкнено", "gs.off": "Не налаштовано", "gs.origin": "Дозволене джерело JavaScript", "gs.redirect": "Дозволений URI переспрямування",
      "gs.help": "«Продовжити з Google» на сторінці входу. Вставте ці два значення в OAuth-клієнт Google, потім збережіть тут його Client ID і секрет.",
      "gs.clientId": "Client ID", "gs.secret": "Секрет клієнта", "gs.secretHelp": "Зберігається лише в AWS Secrets Manager і Cognito; більше не показується.",
      "gs.save": "Зберегти й увімкнути", "gs.saved": "Збережено: вхід через Google увімкнено.", "gs.err_bad_client_id": "Це не схоже на Google Client ID (…apps.googleusercontent.com).",
      "gs.err_bad_client_secret": "Це не схоже на секрет клієнта Google.",
      "ame.title": "Редагувати дані учасника", "ame.edit": "Редагувати", "ame.email": "Email для входу",
      "ame.emailWarn": "Це змінює спосіб входу: одноразові коди надходитимуть на нову адресу. Стара адреса залишиться привʼязаною для імпорту квитків.",
      "ame.confirmEmail": "Змінити email для входу з {old} на {new}? Відтепер учасник входитиме з новою адресою.",
      "ame.save": "Зберегти зміни", "ame.saved": "Збережено: {f}.", "ame.nothing": "Змін немає.", "ame.cognito": "Не вдалося змінити email для входу ({e}). Нічого не змінено.",
      "ame.avatar": "Публічний аватар", "ame.upload": "Завантажити новий аватар", "ame.reset": "Скинути до стандартного", "ame.lb": "Показувати в рейтингу", "ame.hidden": "Приховати профіль від інших учасників",
      "ame.twin": "Кіноблизнюк (увімкнено)", "ame.history": "Історія змін", "ame.noHistory": "Змін адміністратором ще не було.", "ame.avSaved": "Аватар оновлено.",
      "am.back": "← Адмін → Учасники", "am.notes": "Нотатки адміна", "am.notesHelp": "Бачать лише адміністратори. Зберігається автоматично.",
      "am.saving": "Збереження…", "am.saved": "Збережено.", "am.unsaved": "Незбережені зміни…", "am.photos": "Фото", "am.public": "Публічний профіль", "am.allAch": "Усі досягнення та прогрес", "am.avatar": "Публічний аватар",
      "am.ratings": "Оцінки та відгуки", "am.noRatings": "Оцінок ще немає.", "am.hiddenReview": "приховано адміном", "am.history": "Історія зарахувань і ручні зміни",
      "ap.title": "Адмін", "ap.only": "Цю панель бачать лише адміністратори.", "ap.email": "Email", "ap.joined": "З нами з", "ap.lastVisit": "Останній візит",
      "ap.never": "ще не записано", "ap.credits": "Зарахування", "ap.creditsLine": "Усього {n} · показів {s}", "ap.manual": "вручну {n}", "ap.pending": "очікують {n}",
      "ap.linked": "Привʼязані email", "ap.rsvps": "RSVP", "ap.noRsvps": "RSVP немає.", "ap.ratings": "Оцінки / відгуки", "ap.hidden": "Профіль приховано",
      "ap.hiddenYes": "Так: інші учасники не бачать цей профіль", "ap.no": "Ні", "ap.open": "Відкрити в Адмін → Учасники", "ap.noShow": "не прийшов(-ла)",
      "rv.contact": "Щоб ми могли звʼязатися з вами щодо показу", "rv.contactNeed": "Додайте Telegram або WhatsApp (хоча б одне).",
      "rv.guest": "Зі мною гість (+1)", "rv.guestName": "Імʼя гостя", "rv.guestShown": "Гість: {g}", "rv.dropGuest": "Мій гість не зможе прийти", "rv.confirmDropGuest": "Ваш гість не зможе прийти? Його місце отримає хтось інший.", "rv.guestDropped": "Цього разу не вдалося знайти місце для вашого гостя ({g}).",
      "rv.guestHint": "Один гість на учасника. Гість займає місце, але акаунт йому не потрібен.", "rv.save": "Зберегти зміни",
      "rv.signedOut": "Увійдіть, щоб запитати місце", "prof.whatsapp": "Номер WhatsApp", "prof.whatsappHint": "Необовʼязково. Бачать лише адміністратори.",
      "wa.country": "Код країни", "wa.search": "Пошук країни або коду", "wa.pinned": "Популярні", "wa.all": "Усі країни", "wa.none": "Нічого не знайдено",
      "wa.bad": "Це недійсний номер для країни {c}. Перевірте код країни та номер.", "wa.ok": "✓ {n}", "wa.usca": "США / Канада",
      "wa.fix": "Збережений номер WhatsApp виглядає неправильно. Оберіть країну та введіть номер ще раз.", "wa.check": "Перевірити номер", "mem.badWa": "WhatsApp на перевірку",
      "prof.badWhatsapp": "Перевірте номер WhatsApp: оберіть країну та введіть дійсний номер.", "ra.seatsOf": "Місць: {n} з {m}", "ra.seatsN": "Зайнято місць: {n}",
      "ra.approveSolo": "Підтвердити без гостя", "ra.selectAll": "Вибрати всіх", "ra.guest": "+1: {g}", "ra.email2": "Email", "ra.whatsapp": "WhatsApp", "ra.contact": "Контакти",
      "ra.tier_hold": "Пауза", "ra.tier_vip": "VIP", "ra.tierOff_hold": "Пауза ✓ (скасувати)", "ra.tierOff_vip": "VIP ✓ (скасувати)",
      "ra.tierHelp_hold": "Завжди бачить лист очікування; підтверджується лише вручну. Людині не повідомляється.",
      "ra.tierHelp_vip": "Підтверджується автоматично (з листом з адресою), якщо є вільне місце в момент запиту.",
      "ra.party": "Місця", "ra.party0": "0 (скасовано)", "ra.partyHelp": "Змінюйте кількість місць будь-коли (0 = не прийде). Лист не надсилається.",
      "ra.walkins": "Додані вами (не учасники)", "ra.add": "Додати когось", "ra.addSearch": "Пошук учасників за імʼям, email чи Telegram",
      "ra.addNone": "Учасників не знайдено.", "ra.addMember": "Додати", "inv.title": "Лише за запрошенням", "inv.help": "Цей показ бачать і можуть запросити місце лише учасники з цього списку (та ті, кого ви додали як гостей нижче). Більше ніхто на сайті його не бачить. Додавання нічого не надсилає: надішліть посилання самі.", "inv.none": "Ще нікого не запрошено.", "inv.search": "Запросити учасника: пошук за імʼям, email чи Telegram", "inv.add": "Запросити", "inv.remove": "Прибрати", "inv.link": "Посилання для запрошених", "inv.added": "Запрошено.", "inv.removed": "Прибрано зі списку запрошених.", "inv.count": "Запрошено: {n}", "inv.plink": "Приватне посилання-запрошення: надішліть його тим, кого хочете запросити. Відкривши його (після входу), людина потрапляє до списку; далі вона запитує місце, а ви підтверджуєте як зазвичай.", "inv.copy": "Копіювати посилання", "inv.copied": "Посилання скопійовано.", "inv.reset": "Нове посилання", "inv.resetConfirm": "Створити нове посилання? Старе перестане працювати (люди, вже додані до списку, залишаться).", "inv.reset_ok": "Нове посилання створено. Старе більше не працює.", "inv.opening": "Відкриваємо запрошення…", "inv.bad": "Це посилання-запрошення більше не дійсне. Попросіть у господаря нове.", "inv.signin": "Увійдіть, щоб відкрити запрошення.", "inv.name": "Зручна назва посилання (малі латинські літери, цифри, дефіси)", "inv.nameSave": "Використати назву", "inv.nameSaved": "Посилання перейменовано. Старе більше не працює.", "ra.walkHelp": "Не учасник? Додайте тут (без акаунта, без листа):",
      "ra.walkName": "Імʼя", "ra.walkWa": "WhatsApp (з +кодом країни)", "ra.walkAdd": "Додати гостя", "ra.remove": "Прибрати",
      "ra.confirmRemove": "Прибрати {n} зі списку?", "ra.added": "Додано.", "ra.changed": "Місця оновлено.",
      "ra.msgTitle": "Повідомлення всім, хто прийде", "ra.msgPh": "напр. До зустрічі! Піца о 18:30, фільм одразу після.",
      "ra.msgHelp": "Напишіть один раз, потім натисніть WhatsApp або Telegram для кожної людини. Чат відкривається в одній вкладці WhatsApp Web / Telegram Web, спільній для всіх (WhatsApp вставляє текст сам; Telegram копіює його, тож вставте й надішліть). Спершу закрийте інші вкладки WhatsApp Web. «застосунок» відкриває програму на компʼютері. Або надішліть усім email.",
      "ra.msgApp": "застосунок", "ra.msgDone": "відкрито",
      "ra.msgCopy": "Telegram", "ra.msgCopied": "Скопійовано: вставте в чат Telegram.", "ra.msgNone": "Ще ніхто не підтверджений.",
      "ra.msgEmail": "Надіслати email {n} людям", "ra.msgConfirm": "Надіслати цей лист {n} людям зараз?", "ra.msgAgain": "Ви вже надіслали цей самий текст кілька хвилин тому. Надіслати ще раз?",
      "ra.msgSent": "Надіслано {n} людям.", "ra.msgNoEmail": "без email",
      "rv.err_contact_required": "Додайте імʼя для відображення і Telegram або WhatsApp.", "rv.err_guest_name_required": "Введіть імʼя гостя.",
      "rv.err_bad_telegram": "Схоже, нік Telegram неправильний (5–32 літери, цифри або _).", "rv.err_guest_locked": "Запит уже підтверджено: гостя змінити не можна.",
      "loading": "Завантаження…", "err.load": "Не вдалося завантажити сторінку. Оновіть її.",
    },
  };
  let lang = "en";
  try { lang = localStorage.getItem("kcs.lang") === "uk" ? "uk" : "en"; } catch (e) { /* ignore */ }
  const t = (k, vars) => {
    let s = (STR[lang] && STR[lang][k]) || STR.en[k] || k;
    if (vars) for (const v in vars) s = s.split("{" + v + "}").join(vars[v]);  // every occurrence (rcm.help has {y} twice)
    return s;
  };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const locale = () => (lang === "uk" ? "uk-UA" : "en-GB");
  const asDate = (ymd) => new Date(ymd + "T12:00:00Z");
  const fmtDay = (ymd, opts) => { try { return asDate(ymd).toLocaleDateString(locale(), Object.assign({ timeZone: "UTC" }, opts)); } catch (e) { return ymd; } };
  const fmtLong = (ymd) => fmtDay(ymd, { weekday: "long", year: "numeric", month: "long", day: "numeric" });
  // "Wed 6 Jan 2027, 19:30" / "ср, 6 січ. 2027 р., 19:30"
  const fmtWhenShort = (ymd, tm) => fmtDay(ymd, { weekday: "short", year: "numeric", month: "short", day: "numeric" }).replace(/^([A-Za-z]{3}),/, "$1") + (tm ? ", " + tm : "");
  // Venue + address (address already names the venue) with a Google Maps link; public screenings only (tickets).
  const whereHtml = (x) => {
    const a = (lang === "uk" && x.addressUk) || x.address || x.venue || "";
    if (!a) return "";
    const m = /^https:\/\//.test(x.mapUrl || "") ? ` · <a href="${esc(x.mapUrl)}" target="_blank" rel="noopener">${esc(t("tk.map"))} ↗</a>` : "";
    return `<span class="tk-where">${esc(a)}${m}</span>`;
  };
  const fmtShort = (ymd) => fmtDay(ymd, { year: "numeric", month: "short", day: "numeric" });
  const fmtDate = (iso) => { try { return new Date(iso).toLocaleDateString(locale(), { year: "numeric", month: "long", day: "numeric" }); } catch (e) { return iso; } };
  const fmtNum = (n) => Number(n).toLocaleString(locale());
  const todayKyiv = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Kyiv" }).format(new Date());

  function applyStatic() {
    document.documentElement.lang = lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    document.querySelectorAll("[data-i18n-label]").forEach((el) => { el.setAttribute("aria-label", t(el.dataset.i18nLabel)); el.title = t(el.dataset.i18nLabel); });
    document.querySelectorAll("[data-lang]").forEach((b) => b.classList.toggle("on", b.dataset.lang === lang));
    const link = document.getElementById("signin-link");
    if (auth.session()) { link.textContent = t("nav.signout"); link.href = "/signout"; }
    else { link.textContent = t("nav.signin"); link.href = "/signin"; }
  }

  // ---------------- config + catalog ----------------
  let CFG = null;
  let AUTHCFG = {};  // {google, clientId, domain, redirectUri} from GET /public/auth
  async function loadConfig() {
    const r = await fetch("/config.json", { cache: "no-store" });
    CFG = await r.json();
    if (CFG.build) document.getElementById("build").textContent = CFG.build;
    try { AUTHCFG = await (await fetch(CFG.apiUrl + "/public/auth")).json(); } catch (e) { AUTHCFG = {}; }
  }

  let CAT = null;
  async function catalog() {
    if (CAT) return CAT;
    const r = await fetch("/catalog.json", { cache: "no-cache" });
    if (!r.ok) throw new Error("catalog " + r.status);
    const c = await r.json();
    if (ME) {
      // Upcoming private screenings are members-only: never in the public catalog file.
      try {
        const p = await api("GET", "/me/private-screenings");
        Object.assign(c.films, p.films || {});
        c.rsvp = p.rsvp || {};
        c.pin = !!p.pin;
        const have = new Set(c.screenings.map((x) => x.id));
        (p.screenings || []).forEach((x) => { if (!have.has(x.id)) c.screenings.push(x); });
        c.screenings.sort((a, b) => a.date.localeCompare(b.date));
      } catch (e) { /* public catalog only */ }
    }
    // per-film screenings + tag index
    c.byFilm = {};
    c.screenings.forEach((s) => { (c.byFilm[s.slug] = c.byFilm[s.slug] || []).push(s); });
    c.tags = {}; // "type/slug" -> {type, s, n, films:Set}
    Object.values(c.films).forEach((f) => filmTags(f).forEach((tg) => {
      const k = tg.type + "/" + tg.s;
      const e = c.tags[k] || (c.tags[k] = { type: tg.type, s: tg.s, n: tg.n, films: new Set() });
      e.films.add(f.slug);
    }));
    CAT = c;
    return c;
  }

  const CREW_ROLES = ["director", "writer", "cinematography", "composer", "editor", "producer"];
  function filmTags(f) {
    const out = [];
    const crew = f.crew || {};
    CREW_ROLES.forEach((r) => (crew[r] || []).forEach((p) => out.push({ type: r, s: p.s, n: p.n })));
    (f.cast || []).slice(0, 8).forEach((p) => out.push({ type: "actor", s: p.s, n: p.n }));
    (f.genres || []).forEach((g) => out.push({ type: "genre", s: g.s, n: g.n }));
    (f.countries || []).forEach((g) => out.push({ type: "country", s: g.s, n: g.n }));
    (f.languages || []).forEach((g) => out.push({ type: "language", s: g.s, n: g.n }));
    (f.studios || []).forEach((g) => out.push({ type: "studio", s: g.s, n: g.n }));
    if (f.decade) out.push({ type: "decade", s: f.decade, n: f.decade });
    return out;
  }
  const tagHref = (type, s) => "/tag/" + encodeURIComponent(type) + "/" + encodeURIComponent(s);
  const tagLink = (type, p) => `<a class="tag" href="${tagHref(type, p.s)}" data-link>${esc(p.n)}</a>`;
  const lastDate = (c, slug, before) => {
    const ds = (c.byFilm[slug] || []).map((s) => s.date).filter((d) => !before || d < before);
    return ds.length ? ds[ds.length - 1] : "";
  };

  // ---------------- auth (Cognito, passwordless email code) ----------------
  const auth = (function () {
    const KEY = "kcs.auth", LAST = "kcs.lastEmail";
    let mem = null;
    const read = () => { if (mem) return mem; try { mem = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { mem = null; } return mem; };
    const write = (v) => { mem = v; try { v ? localStorage.setItem(KEY, JSON.stringify(v)) : localStorage.removeItem(KEY); } catch (e) { /* ignore */ } };
    const lastEmail = () => { try { return localStorage.getItem(LAST) || ""; } catch (e) { return ""; } };
    const setLast = (e) => { try { e ? localStorage.setItem(LAST, e) : localStorage.removeItem(LAST); } catch (x) { /* ignore */ } };

    async function call(target, body) {
      let r;
      try {
        r = await fetch("https://cognito-idp." + CFG.region + ".amazonaws.com/", {
          method: "POST",
          headers: { "Content-Type": "application/x-amz-json-1.1", "X-Amz-Target": "AWSCognitoIdentityProviderService." + target },
          body: JSON.stringify(body),
        });
      } catch (e) { throw Object.assign(new Error("network"), { type: "Network" }); }  // offline / phone waking up: NOT signed out
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        const type = String(data.__type || "Error").split("#").pop();
        const err = new Error(data.message || type);
        err.type = type;
        throw err;
      }
      return data;
    }
    const jwtExp = (tok) => { try { return JSON.parse(atob(tok.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))).exp; } catch (e) { return 0; } };
    function store(res, email, prevRefresh, clientId) {
      const cur = read();
      write({ email: email, idToken: res.IdToken, refreshToken: res.RefreshToken || prevRefresh, exp: jwtExp(res.IdToken),
        clientId: clientId || (prevRefresh && cur && cur.clientId) || CFG.clientId });
      if (email) setLast(email);
      try { if (navigator.storage && navigator.storage.persist) navigator.storage.persist(); } catch (e) { /* ignore */ }
    }

    let pending = null; // {email, mode: "signup"|"otp", session}

    async function start(email) {
      try {
        await call("SignUp", { ClientId: CFG.clientId, Username: email, UserAttributes: [{ Name: "email", Value: email }] });
        pending = { email: email, mode: "signup" };
        return;
      } catch (e) {
        if (e.type !== "UsernameExistsException") throw e;
      }
      try {
        const r = await call("InitiateAuth", {
          ClientId: CFG.clientId, AuthFlow: "USER_AUTH",
          AuthParameters: { USERNAME: email, PREFERRED_CHALLENGE: "EMAIL_OTP" },
        });
        pending = { email: email, mode: "otp", session: r.Session };
      } catch (e) {
        if (e.type !== "UserNotConfirmedException") throw e;
        await call("ResendConfirmationCode", { ClientId: CFG.clientId, Username: email });
        pending = { email: email, mode: "signup" };
      }
    }

    async function verify(code) {
      if (!pending) throw Object.assign(new Error("no pending"), { type: "NoPending" });
      const p = pending;
      let res;
      if (p.mode === "signup") {
        const c = await call("ConfirmSignUp", { ClientId: CFG.clientId, Username: p.email, ConfirmationCode: code });
        const r = await call("InitiateAuth", { ClientId: CFG.clientId, AuthFlow: "USER_AUTH", AuthParameters: { USERNAME: p.email }, Session: c.Session });
        res = r.AuthenticationResult;
      } else {
        const r = await call("RespondToAuthChallenge", {
          ClientId: CFG.clientId, ChallengeName: "EMAIL_OTP", Session: p.session,
          ChallengeResponses: { USERNAME: p.email, EMAIL_OTP_CODE: code },
        });
        if (r.Session) p.session = r.Session;
        res = r.AuthenticationResult;
      }
      if (!res) throw Object.assign(new Error("no tokens"), { type: "CodeMismatchException" });
      store(res, p.email);
      pending = null;
    }

    // ---- "Continue with Google": Cognito OAuth (authorization code + PKCE) through the Cognito domain ----
    const rnd = (n) => { const a = new Uint8Array(n); crypto.getRandomValues(a); return btoa(String.fromCharCode(...a)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
    async function google(next) {
      const verifier = rnd(48), state = rnd(16);
      const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
      const challenge = btoa(String.fromCharCode(...new Uint8Array(hash))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
      const prev = JSON.parse(sessionStorage.getItem("kcs.oauth") || "{}");
      sessionStorage.setItem("kcs.oauth", JSON.stringify({ verifier: verifier, state: state, next: next || prev.next || "/", retried: !!prev.retrying }));
      const q = new URLSearchParams({ identity_provider: "Google", response_type: "code", client_id: AUTHCFG.clientId, redirect_uri: AUTHCFG.redirectUri,
        scope: "openid email profile", state: state, code_challenge: challenge, code_challenge_method: "S256" });
      location.href = "https://" + AUTHCFG.domain + "/oauth2/authorize?" + q.toString();
    }
    // Back on /auth/callback: returns {next} when signed in, {retry: true} after the one-time account link, or throws.
    async function googleCallback(params) {
      const saved = JSON.parse(sessionStorage.getItem("kcs.oauth") || "null");
      const err = params.get("error_description") || params.get("error");
      // diagnostics (never tokens or codes): what came back from Cognito
      console.info("[kcs google] callback:", err ? "error " + err : "code", "| state ok:", !!saved && params.get("state") === saved.state, "| verifier stored:", !!(saved && saved.verifier));
      if (err) {
        // first Google sign-in: the pre-sign-up trigger links Google to the member's account and stops with LINKED; go again once
        if (/LINKED/.test(err) && saved && !saved.retried) {
          sessionStorage.setItem("kcs.oauth", JSON.stringify(Object.assign({}, saved, { retrying: true })));
          return { retry: true, next: saved.next };
        }
        sessionStorage.removeItem("kcs.oauth");
        throw Object.assign(new Error(err), { type: /UNVERIFIED_EMAIL/.test(err) ? "GoogleUnverified" : "GoogleFailed" });
      }
      if (!saved || params.get("state") !== saved.state || !params.get("code")) throw Object.assign(new Error("state"), { type: "GoogleFailed" });
      let r;
      try {
        r = await fetch("https://" + AUTHCFG.domain + "/oauth2/token", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: new URLSearchParams({ grant_type: "authorization_code", client_id: AUTHCFG.clientId, code: params.get("code"),
            redirect_uri: AUTHCFG.redirectUri, code_verifier: saved.verifier }).toString() });
      } catch (e) { throw Object.assign(new Error("network"), { type: "Network" }); }
      const t = await r.json().catch(() => ({}));
      console.info("[kcs google] token exchange:", r.status, t.id_token ? "id token received" : "no id token " + (t.error || ""));
      sessionStorage.removeItem("kcs.oauth");
      if (!r.ok || !t.id_token) throw Object.assign(new Error(t.error || "token"), { type: "GoogleFailed" });
      let email = "";
      try { email = JSON.parse(atob(t.id_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))).email || ""; } catch (e) { /* ignore */ }
      store({ IdToken: t.id_token, RefreshToken: t.refresh_token }, email, null, AUTHCFG.clientId);
      return { next: saved.next };
    }

    // ---- session: one shared refresh; network trouble never signs anyone out ----
    let inflight = null;
    function refresh(force) {
      const s = read();
      if (!s) return Promise.resolve(null);
      if (!force && s.exp - 300 > Date.now() / 1000) return Promise.resolve(s.idToken);
      if (inflight) return inflight;
      inflight = (async () => {
        try {
          const r = await call("InitiateAuth", { ClientId: s.clientId || CFG.clientId, AuthFlow: "REFRESH_TOKEN_AUTH", AuthParameters: { REFRESH_TOKEN: s.refreshToken } });
          store(r.AuthenticationResult, s.email, s.refreshToken, s.clientId || CFG.clientId);
          return read().idToken;
        } catch (e) {
          // only Cognito saying the refresh token is invalid / revoked / expired ends the session (locally; nothing to revoke)
          if (e.type === "NotAuthorizedException") { write(null); return null; }
          throw e;  // Network / throttling / 5xx: keep the session, try again later
        } finally { inflight = null; }
      })();
      return inflight;
    }
    const idToken = () => refresh(false);

    async function signOut() {  // the explicit "Sign out" button only
      const s = read();
      write(null);
      if (s && s.refreshToken) {
        try { await call("RevokeToken", { ClientId: s.clientId || CFG.clientId, Token: s.refreshToken }); } catch (e) { /* ignore */ }
      }
    }

    return { start, verify, idToken, refresh, signOut, forget: () => write(null), session: read, pending: () => pending, reset: () => { pending = null; },
      lastEmail, setLast, store, google, googleCallback };
  })();

  // "Continue with Google" button (Google sign-in branding: white button, the multicolour G, "Continue with Google").
  const G_MARK = '<svg class="g-mark" viewBox="0 0 48 48" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>';
  const googleBtn = (next) => (AUTHCFG.google
    ? `<button type="button" class="btn-google" data-google="${esc(next || "")}">${G_MARK}<span>${esc(t("in.google"))}</span></button>` : "");
  document.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-google]");
    if (!b) return;
    e.preventDefault();
    b.disabled = true;
    let next = b.dataset.google;
    if (!next) { try { next = sessionStorage.getItem("kcs.next") || ""; } catch (x) { /* ignore */ } }
    auth.google(next || (location.pathname.startsWith("/signin") ? "/" : location.pathname + location.search + location.hash));
  });

  // Morning-after email block (Admin -> Tickets per screening, and Admin RSVPs for private screenings)
  const morningBlock = (x) => {
    const mo = x.morning || {};
    return `<div class="ta-morning"><h3>${esc(t("ma.block"))}</h3>
      ${mo.sentAt ? `<p class="hint">${esc(t("ma.sentLine", { d: fmtWhen(mo.sentAt), n: mo.sent || 0, m: t("ma.mode." + (mo.mode || "manual")) }))}</p>`
        : `<p class="hint">${esc(mo.skip ? t("ma.skipped") : mo.past ? t("ma.recipients", { n: mo.recipients || 0 }) : t("ma.auto"))}${mo.previewAt ? " · " + esc(t("ma.previewed", { d: fmtWhen(mo.previewAt) })) : ""}</p>`}
      <div class="row-actions"><button type="button" class="btn btn-small btn-ghost" data-maprev>${esc(t("ma.preview"))}</button>
        <label class="check inline"><input type="checkbox" data-maskip${mo.skip ? " checked" : ""}> ${esc(t("ma.skip"))}</label>
        ${mo.past && !mo.sentAt && !mo.skip && mo.previewAt && mo.recipients ? `<button type="button" class="btn btn-small" data-masend>${esc(t("ma.send", { n: mo.recipients }))}</button>` : ""}</div></div>`;
  };
  const bindMorning = (el, x, reload, m) => {
    el.querySelectorAll("[data-maprev], [data-masend]").forEach((b) => { b.onclick = async () => {
      const send = !!b.dataset.masend;
      if (send && !confirm(t("ma.confirmSend", { n: x.morning.recipients, f: x.title }))) return;
      b.disabled = true;
      try {
        const rr = await api("POST", "/admin/morning", send ? { screeningId: x.screeningId, action: "send", confirm: true, count: x.morning.recipients } : { screeningId: x.screeningId, action: "preview" });
        await reload(send ? okMsg("ma.sentN", { n: rr.sent }) : okMsg("ma.previewSent", { to: rr.to }));
      } catch (err) { b.disabled = false; m(STR.en["ma.err_" + err.code] ? `<div class="msg err">${esc(t("ma.err_" + err.code))}</div>` : errMsg(err)); }
    }; });
    const sk = el.querySelector("[data-maskip]");
    if (sk) sk.onchange = async () => {
      try { await api("POST", "/admin/morning", { screeningId: x.screeningId, skip: sk.checked }); await reload(okMsg("ta.saved")); }
      catch (err) { sk.checked = !sk.checked; m(errMsg(err)); }
    };
  };

  // ---------------- API ----------------
  const netErr = () => Object.assign(new Error("network"), { status: 0, code: "network" });
  // GEN = which page is on screen. render() bumps it. A page the visitor has already left must neither draw nor fail over the
  // new one (2026-12-24: clicking another admin tab before the first had loaded showed "Couldn't load this page. Please
  // refresh."), so its pending GETs simply never resolve. /me and /public/* are shared state, not page content.
  let GEN = 0;
  const never = () => new Promise(() => {});
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  async function api(method, path, body) {
    if (method !== "GET") return apiCall(method, path, body);
    const g = GEN, t0 = Date.now(), bound = path !== "/me" && !path.startsWith("/public/");
    for (let n = 0; ; n++) {
      try {
        const r = await apiCall(method, path);
        return bound && g !== GEN ? never() : r;
      } catch (e) {
        if (bound && g !== GEN) return never();
        // Reads are safe to repeat: a dropped connection (e.g. the laptop just woke up) or a server hiccup gets two more tries.
        if (n >= 2 || Date.now() - t0 > 12000 || !(e.status === 0 || e.status === 429 || e.status >= 500)) throw e;
        await wait(n ? 1500 : 400);
      }
    }
  }
  async function apiCall(method, path, body, retried) {
    const headers = { "content-type": "application/json" };
    let tok = null;
    if (auth.session()) {
      // Never call the API without the token while signed in: a 401 from that is not "signed out" (2026-12-04 fix).
      try { tok = await auth.idToken(); } catch (e) { throw netErr(); }
    }
    if (tok) headers.authorization = "Bearer " + tok;
    let r;
    try { r = await fetch(CFG.apiUrl + path, { method: method, headers: headers, body: body ? JSON.stringify(body) : undefined }); }
    catch (e) { throw netErr(); }
    if (r.status === 401 && tok && !retried) {
      // token rejected (e.g. device clock off): refresh once and retry; only Cognito rejecting the refresh token ends the session
      try { await auth.refresh(true); } catch (e) { throw netErr(); }
      if (auth.session()) return apiCall(method, path, body, true);
    }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(data.error || "http_" + r.status); e.status = r.status; e.code = data.error; e.body = data; throw e; }
    return data;
  }

  let ME = null, MYC = null, TIERS = [], ACH = null, ME_ERR = false, NEW_MEMBER = false;
  // Members' averages (only films with 3+ ratings; individual ratings are never sent to the browser).
  let RATINGS = {};
  let WANTS = {};  // heart counts: the owner only (Chad 2026-12-28); empty for everyone else
  let FLAGS = {};  // admin overrides of silent / bw: {slug: {silent?, bw?}}
  // TICKETS: {sid: {price, currency, time, venue, open, left, soldOut}} (public; buying needs sign-in); HOSTS: {sid: name}
  let TICKETS = {}, TICKETS_TEST = true, TIMES = {}, HOSTS = {}, HOST_PIDS = {}, CINE_MIN = 10;
  // The screening's note line: the CSV note (minus the "Upcoming" placeholder) plus "Hosted by <name>" from Admin -> Tickets.
  // the screening's note (CSV); "Hosted by" is separate (hostHtml) so a linked host's name can be a link
  const showNote = (s) => s.note && s.note !== "Upcoming" && !(HOSTS[s.id] && /hosted by/i.test(s.note)) ? s.note : "";
  // Notes are plain text; the one markup allowed is a link to another film page: [Title](/film/slug)
  const noteHtml = (s) => esc(showNote(s)).replace(/\[([^\[\]]+)\]\((\/film\/[a-z0-9-]+)\)/g, '<a href="$2" data-link>$1</a>');
  const hostName = (s) => HOSTS[s.id] || "";
  // "Hosted by <name>": the name links to the member's profile (or the minimal host view) when an account is linked
  const hostHtml = (s, cls) => {
    const n = hostName(s);
    if (!n) return "";
    const who = HOST_PIDS[s.id] ? `<a href="/member/${esc(HOST_PIDS[s.id])}" data-link>${esc(n)}</a>` : esc(n);
    return `<span class="${cls || "hosted-by"}">${esc(t("film.hostedBy", { n: "\u0001" })).replace("\u0001", who)}</span>`;
  };
  // While Stripe is in test mode only admins see ticket sales (members must not try a real card on a test checkout).
  const tkFor = (sid) => (TICKETS_TEST && !(ME && ME.isAdmin) ? null : TICKETS[sid]);
  const flagOf = (f, k) => { const o = FLAGS[f.slug] || {}; return k in o ? !!o[k] : !!f[k]; };
  function flagChips(f) {
    return ["silent", "bw"].filter((k) => flagOf(f, k)).map((k) => ` <span class="badge badge-flag">${esc(t("flag." + k))}</span>`).join("");
  }
  function flagAdmin(f) {
    if (!ME || !ME.isAdmin) return "";
    return `<p class="flag-admin hint">${esc(t("flag.admin"))}: ${["silent", "bw"].map((k) => `<label class="check inline"><input type="checkbox" class="film-flag" data-slug="${esc(f.slug)}" data-k="${k}"${flagOf(f, k) ? " checked" : ""}> ${esc(t("flag." + k))}</label>`).join(" ")}</p>`;
  }
  async function loadRatings() {
    const get = async (p, k) => { try { return (await (await fetch(CFG.apiUrl + p)).json())[k] || {}; } catch (e) { return {}; } };
    let tk;
    [RATINGS, FLAGS, tk] = await Promise.all([get("/public/ratings", "ratings"), get("/public/flags", "flags"),
      (async () => { try { return await (await fetch(CFG.apiUrl + "/public/tickets")).json(); } catch (e) { return {}; } })()]);
    TICKETS = tk.tickets || {};
    HOSTS = tk.hosts || {};
    TIMES = tk.times || {};
    HOST_PIDS = tk.hostPids || {};
    TICKETS_TEST = tk.testMode !== false;
    if (tk.cinephileMin) CINE_MIN = tk.cinephileMin;
  }
  async function loadMe() {
    ME = null; MYC = null; ACH = null; CAT = null; ME_ERR = false;
    if (auth.session()) {
      try { const r = await api("GET", "/me"); ME = r.member; MYC = r.credits; TIERS = r.tiers || []; ACH = r.achievements; if (r.created) NEW_MEMBER = true; }
      catch (e) {
        // 401 = the session really is invalid. Anything else (network/CORS failure, 5xx) is NOT "signed out":
        // keep the session and say so, instead of silently showing the signed-out page.
        if (e.status === 401) auth.forget(); else ME_ERR = true;  // local only: never revoke the refresh token here
      }
    }
    document.querySelectorAll(".nav-admin").forEach((x) => { x.hidden = !(ME && ME.isAdmin); });
    return ME;
  }
  const tierName = (tr) => (tr ? ((lang === "uk" && tr.uk) || tr.en) : "");
  // Films seen: KCS attendance wins; "seen elsewhere" (outside KCS) counts only toward the films-seen %.
  const kcsSeen = () => new Set(((MYC && MYC.attended) || []).map((a) => a.slug));
  const elseSeen = () => new Set((MYC && MYC.seenElsewhere) || []);
  function seenCtl(slug, big) {
    if (!ME) return "";
    if (kcsSeen().has(slug)) return `<span class="badge badge-ok seen-mark">${esc(t("seen.kcs"))}</span>`;
    const on = elseSeen().has(slug);
    return `<button type="button" class="seen-tog${on ? " on" : ""}${big ? " btn btn-small" : ""}" data-slug="${esc(slug)}" data-on="${on ? 1 : 0}" aria-pressed="${on}">${esc(t(on ? "seen.elsewhereOn" : "seen.elsewhere"))}</button>`;
  }
  function filmsBox(cr) {
    const fs = (cr && cr.filmsSeen) || { seen: 0, total: 0, kcs: 0, elsewhere: 0, pct: 0 };
    return `<div class="badge-box films-box">
      <div class="badge-medal films-medal" aria-hidden="true">${esc(fs.pct + "%")}</div>
      <div class="badge-info">
        <p class="eyebrow">${esc(t("seen.title"))}</p>
        <p class="badge-name">${esc(t("seen.of", { n: fs.seen, m: fs.total, p: fs.pct }))}</p>
        <div class="progress" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${fs.pct}"><span style="width:${fs.pct}%"></span></div>
        <p class="hint">${esc(t("seen.split", { k: fs.kcs, e: fs.elsewhere }))} · <a href="/archive?seen=no" data-link>${esc(t("seen.notYet"))}</a></p>
      </div>
    </div>`;
  }
  // ---- Future Films (candidates; lazy-loaded from /candidates.json + live overrides) ----
  let FUT = null, SUGG = {};  // SUGG: {slug: {name, pid}} who suggested member-added films (signed in)
  async function future() {
    if (FUT) return FUT;
    const [cj, live] = await Promise.all([
      fetch("/candidates.json", { cache: "no-cache" }).then((r) => r.json()).catch(() => ({ candidates: [] })),
      fetch(CFG.apiUrl + "/public/future").then((r) => r.json()).catch(() => ({})),
    ]);
    const removed = new Set(live.removed || []), confirmed = new Set(live.confirmed || []);
    const list = (cj.candidates || []).filter((f) => !removed.has(f.slug));
    const have = new Set(list.map((f) => f.slug));
    (live.added || []).forEach((a) => { if (!have.has(a.slug)) list.push({ slug: a.slug, title: a.title, year: a.year, decade: a.year ? Math.floor(a.year / 10) * 10 + "s" : "", pending: true }); });
    list.forEach((f) => { f.confirmed = confirmed.has(f.slug); });
    Object.assign(FLAGS, live.flags || {});
    FUT = { list: list, bySlug: Object.fromEntries(list.map((f) => [f.slug, f])), minRating: live.memberFilmMinRating || 3.5, perWeek: live.memberFilmsPerWeek || 3 };
    SUGG = {}; WANTS = {};
    if (ME) { try { const r = await api("GET", "/me/future-credits"); SUGG = r.credits || {}; WANTS = r.wants || {}; } catch (e) { /* credits are optional */ } }
    return FUT;
  }
  const wantsLabel = (slug) => { const n = WANTS[slug] || 0; return n ? (n === 1 ? t("cand.wants1") : t("cand.wants", { n: n })) : ""; };
  const myWants = () => new Set((MYC && MYC.myWants) || []);
  // Hearts and poll votes need settings.voteMinScreenings attended screenings (the API enforces it too).
  const voting = () => (MYC && MYC.voting) || { have: 0, need: 1, eligible: false };
  const suggesting = () => (MYC && MYC.suggesting) || { have: 0, need: 3, eligible: false };  // suggesting a film needs more
  const voteLockedMsg = () => t(voting().need === 1 ? "vote.locked1" : "vote.locked", { need: voting().need, have: voting().have });
  function wantCtl(slug, big) {
    const n = WANTS[slug] || 0;
    if (!ME) return `<a class="heart heart-ro" href="/signin" data-link title="${esc(t("nav.signin"))}">♡ <span data-want-n="${esc(slug)}">${n || ""}</span></a>`;
    const on = myWants().has(slug);
    if (!voting().eligible && !on) {
      return `<button type="button" class="heart heart-locked${big ? " heart-big" : ""}" disabled aria-disabled="true" title="${esc(voteLockedMsg())}"
        aria-label="${esc(t("fut.heart") + ". " + voteLockedMsg())}">♡ <span data-want-n="${esc(slug)}">${n || ""}</span></button>${big ? ` <span class="hint vote-locked">${esc(voteLockedMsg())}</span>` : ""}`;
    }
    return `<button type="button" class="want-tog heart${on ? " on" : ""}${big ? " heart-big" : ""}" data-slug="${esc(slug)}" data-on="${on ? 1 : 0}" aria-pressed="${on}"
      aria-label="${esc(t(on ? "fut.heartOn" : "fut.heart"))}" title="${esc(t(on ? "fut.heartOn" : "fut.heart"))}">${on ? "♥" : "♡"} <span data-want-n="${esc(slug)}">${n || ""}</span>${big ? ` <span class="heart-lbl">${esc(t(on ? "fut.heartOn" : "fut.heart"))}</span>` : ""}</button>`;
  }
  function candCard(c, f) {
    return `<div class="cf-wrap cand-card"><a class="card-film" href="/film/${encodeURIComponent(f.slug)}" data-link>
      ${poster(f)}<span class="cf-title">${esc(f.title)}</span>
      <span class="cf-meta">${esc([f.year, (f.dirs || []).slice(0, 2).join(", ")].filter(Boolean).join(" · "))}</span>
      ${f.rating ? `<span class="cf-rate">${esc(t("rt.letterboxd", { a: Number(f.rating).toFixed(2) }))}</span>` : ""}${SUGG[f.slug] ? `<span class="cf-meta cf-by">${esc(t("fs.by", { n: SUGG[f.slug].name || t("fs.byMember") }))}</span>` : ""}</a>
      <div class="cand-actions">${wantCtl(f.slug)}${ME && ME.isAdmin ? candRm(f.slug) : ""}</div></div>`;
  }
  // Admin "Remove" on a Future Films film (card or film page): inline confirm, then POST /admin/candidates/set removed.
  // Quiet: nobody is emailed or told.
  const candRm = (slug, big) => `<span class="cand-rm-wrap"><button type="button" class="${big ? "btn btn-small btn-ghost" : "rate-clear"} cand-rm" data-slug="${esc(slug)}">${esc(t(big ? "fut.adminRemove" : "fs.rm"))}</button></span>`;
  const suggByHtml = (slug) => {
    const x = SUGG[slug];
    if (!x) return "";
    const who = x.pid ? `<a href="/member/${esc(x.pid)}" data-link>${esc(x.name || t("fs.byMember"))}</a>` : esc(x.name || t("fs.byMember"));
    return `<p class="hint">${esc(t("fs.by", { n: "\u0001" })).replace("\u0001", who)}</p>`;
  };
  // Screen Test (/future; kcs/screentest.py): the member's own random ten for today. No counts, no "Suggested by", no
  // Letterboxd rating on these cards: nothing that tells people what others think.
  let ST = null;
  const stHead = () => `<h2>${esc(t("st.title"))}</h2><p class="st-lead">${esc(t("st.lead"))}</p><p class="hint">${esc(t("st.from"))}</p>`;
  const stBtns = (slug) => {
    const a = ST.answers[slug];
    return `<div class="st-btns" data-st="${esc(slug)}">${[[true, "st.yes"], [false, "st.no"]].map(([v, k]) =>
      `<button type="button" class="st-btn${a === v ? " on" : ""}" data-v="${v ? 1 : 0}" aria-pressed="${a === v}">${esc(t(k))}</button>`).join("")}</div>`;
  };
  const stStatus = () => {
    const n = ST.films.filter((s) => s in ST.answers).length;
    return n && n === ST.films.length ? `<strong>${esc(t("st.done"))}</strong>` : esc(t("st.progress", { n: n, t: ST.films.length }));
  };
  async function loadScreenTest(F) {
    const box = document.getElementById("screen-test");
    if (!box) return;
    let r;
    try { r = await api("GET", "/me/screen-test"); } catch (e) { box.remove(); return; }
    ST = { films: r.films.filter((s) => F.bySlug[s]), answers: r.answers };
    const own = r.owner ? `<p class="hint">${esc(t("st.owner"))} <a href="/admin?tab=candidates" data-link>${esc(t("st.ranking"))}</a></p>` : "";
    if (!r.voting.eligible) { box.innerHTML = stHead() + `<p class="msg vote-locked-msg">${esc(voteLockedMsg())}</p>`; return; }
    if (!ST.films.length) { if (r.finished) box.innerHTML = `<h2>${esc(t("st.title"))}</h2><p>${esc(t("st.finished"))}</p>${own}`; else box.remove(); return; }
    box.innerHTML = stHead() + own + `<div class="st-grid">${ST.films.map((s) => { const f = F.bySlug[s];
      return `<div class="st-card${s in ST.answers ? " done" : ""}"><a class="card-film" href="/film/${encodeURIComponent(s)}" data-link>${poster(f)}<span class="cf-title">${esc(f.title)}</span>
        <span class="cf-meta">${esc([f.year, (f.dirs || []).slice(0, 2).join(", ")].filter(Boolean).join(" · "))}</span></a>${stBtns(s)}</div>`; }).join("")}</div>
      <p class="st-status" aria-live="polite">${stStatus()}</p>`;
  }
  document.addEventListener("click", async (e) => {
    const b = e.target.closest(".st-btn");
    if (!b || !ME || !ST) return;
    const w = b.closest(".st-btns"), card = b.closest(".st-card"), slug = w.dataset.st, v = b.dataset.v === "1";
    const want = ST.answers[slug] === v ? null : v;  // tapping your answer again takes it back
    w.querySelectorAll("button").forEach((x) => { x.disabled = true; });
    const status = document.querySelector(".st-status");
    let ok = true;
    try {
      await api("POST", "/me/screen-test", { slug: slug, want: want });
      if (want === null) delete ST.answers[slug]; else ST.answers[slug] = want;
    } catch (err) { ok = false; }
    card.classList.toggle("done", slug in ST.answers);
    w.outerHTML = stBtns(slug);
    const again = card.querySelector(`.st-btn[data-v="${v ? 1 : 0}"]`);
    if (again) again.focus({ preventScroll: true });
    if (status) status.innerHTML = ok ? stStatus() : `<span class="st-err">${esc(t("st.err"))}</span>`;
  });
  // "Suggest a film" box on /future (signed-in members; locked below voteMinScreenings): title search (Wikidata) first,
  // Letterboxd link (incl. the app's boxd.it Share link) as a fallback.
  function suggestBox(F) {
    if (!ME) return "";
    const v = suggesting();
    return `<section class="card fut-suggest" id="fut-suggest"><h2>${esc(t("fs.title"))}</h2>
      ${v.eligible ? `<p class="hint">${esc(t("fs.hint2", { r: F.minRating, n: F.perWeek }))}</p>
      <form class="inline-form" id="fss" role="search"><label class="grow">${esc(t("fs.q"))}<input name="q" type="search" required minlength="2" autocomplete="off" enterkeyhint="search"></label>
        <button class="btn" type="submit">${esc(t("fs.search"))}</button></form>
      <div id="fsr" aria-live="polite"></div><div id="fsm" aria-live="polite"></div>
      <details class="fs-link"><summary>${esc(t("fs.orLink"))}</summary>
      <form class="inline-form" id="fsf"><label class="grow">${esc(t("fs.url"))}<input name="url" required autocomplete="off" inputmode="url" placeholder="https://letterboxd.com/film/..."></label>
        <button class="btn" type="submit">${esc(t("fs.btn"))}</button></form></details>`
      : `<p class="hint">${esc(t("fs.locked", { need: v.need, have: v.have }))}</p>`}</section>`;
  }
  function bindSuggest(F) {
    if (!document.getElementById("fss")) return;  // signed out or not enough screenings yet: the box has no form
    const msg = (html) => { document.getElementById("fsm").innerHTML = html; };
    async function add(url, btn) {
      if (btn) btn.disabled = true;
      msg("");
      try {
        const a = await api("POST", "/me/candidates/add", { url: url });
        FUT = null;
        if (a.pending) { msg(okMsg("fs.pendingOk", { t: a.title, r: F.minRating })); if (btn) btn.outerHTML = `<span class="hint">${esc(t("fs.st_pending"))}</span>`; return; }
        try { sessionStorage.setItem("kcs.fsAdded", a.title); } catch (err) { /* ignore */ }
        go("/film/" + encodeURIComponent(a.slug));
      } catch (err) {
        if (btn) btn.disabled = false;
        const k = "fs.err_" + (err.code || ""), b = err.body || {};
        msg(`<div class="msg err">${esc(t(k) !== k ? t(k, { n: b.limit || F.perWeek, a: b.rating != null ? Number(b.rating).toFixed(2) : "", r: b.min || F.minRating })
          : err.code === "not_eligible" ? t("fs.locked", { need: b.need, have: b.have }) : t("rv.err"))}</div>`);
      }
    }
    const status = (r) => r.status === "ok" ? `<button type="button" class="btn btn-small fs-add" data-slug="${esc(r.slug)}">${esc(t("fs.add"))}</button>`
      : r.status === "listed" ? `<span class="fs-listed"><span class="fs-note">${esc(t(myWants().has(r.slug) ? "fs.listedMine" : voting().eligible ? "fs.listedHeart" : "fs.listed"))}</span>
          <span class="fs-ctl">${wantCtl(r.slug)}<a href="/film/${encodeURIComponent(r.slug)}" data-link>${esc(t("fs.view"))}</a></span></span>`
      : r.status === "screened" ? `<span class="fs-listed"><span class="fs-note">${esc(t("fs.screenedNote"))}</span>
          <span class="fs-ctl"><a href="/film/${encodeURIComponent(r.slug)}" data-link>${esc(t("fs.view"))}</a></span></span>`
      : `<span class="hint">${esc(t("fs.st_" + r.status, { r: F.minRating }))}</span>`;
    document.getElementById("fss").addEventListener("submit", async (e) => {
      e.preventDefault();
      const out = document.getElementById("fsr"), btn = e.target.querySelector("button");
      msg("");
      btn.disabled = true;
      out.innerHTML = `<p class="hint">${esc(t("fs.searching"))}</p>`;
      try {
        const r = (await api("GET", "/me/film-search?q=" + encodeURIComponent(e.target.q.value.trim()))).results;
        out.innerHTML = r.length ? `<ul class="fs-results">${r.map((x) => `<li><span class="fs-film"><strong>${esc(lang === "uk" && x.titleUk ? x.titleUk : x.title)}</strong>
            <span class="hint">${esc([x.year, x.director].filter(Boolean).join(" · "))}</span></span>
            <span class="fs-act">${status(x)}</span></li>`).join("")}</ul><p class="hint">${esc(t("fs.more"))}</p>`
          : `<p class="hint">${esc(t("fs.none"))}</p>`;
      } catch (err) {
        out.innerHTML = `<div class="msg err">${esc(t(err.code === "search_failed" ? "fs.err_search_failed" : "rv.err"))}</div>`;
      }
      btn.disabled = false;
    });
    document.getElementById("fut-suggest").addEventListener("click", (e) => {
      const b = e.target.closest("button.fs-add");
      if (b) add("https://letterboxd.com/film/" + b.dataset.slug + "/", b);
    });
    document.getElementById("fsf").addEventListener("submit", (e) => { e.preventDefault(); add(e.target.url.value, e.target.querySelector("button")); });
  }  // Countdown to a Kyiv deadline (epoch seconds): "Closes in 2d 5h"; refreshed every 30 s by tickCountdowns().
  function countdownText(until) {
    const left = until - Date.now() / 1000;
    if (left <= 60) return t("cd.soon");
    const d = Math.floor(left / 86400), h = Math.floor((left % 86400) / 3600), m = Math.floor((left % 3600) / 60);
    return [d ? t("cd.d", { n: d }) : "", d || h ? t("cd.h", { n: h }) : "", d ? "" : t("cd.m", { n: m })].filter(Boolean).join(" ");
  }
  function tickCountdowns() {
    document.querySelectorAll("[data-until]").forEach((el) => {
      const u = Number(el.dataset.until);
      if (u <= Date.now() / 1000) { el.textContent = t("poll.closed", { d: "" }).trim(); return; }
      el.textContent = t("poll.endsIn", { t: countdownText(u) });
    });
  }
  setInterval(tickCountdowns, 30000);
  const pollChose = (p) => {
    const w = (p.winners || []).map((s) => (p.options.find((o) => o.slug === s) || { title: s }).title);
    return w.length === 1 ? t("poll.chose", { f: w[0] }) : w.length ? t("poll.tie", { f: w.join(" / ") }) : t("poll.noVotes");
  };
  function pollBox(c, poll, closedPoll) {
    const title = (o) => o.title;
    const res = (p) => `<ol class="poll-res">${p.options.slice().sort((a, b) => p.results[b.slug] - p.results[a.slug]).map((o) => {
      const pct = p.total ? Math.round(100 * p.results[o.slug] / p.total) : 0;
      return `<li><span class="pr-t">${esc(title(o))}${p.myVote === o.slug ? ` <span class="hint">(${esc(t("poll.yours"))})</span>` : ""}</span>
        <span class="progress"><span style="width:${pct}%"></span></span><span class="hint">${pct}% · ${p.results[o.slug]}</span></li>`; }).join("")}</ol>
      <p class="hint">${esc(t(p.total === 1 ? "poll.votes1" : "poll.votes", { n: p.total }))}</p>`;
    if (poll) {
      const until = poll.closesEpoch || 0;
      return `<section class="poll-box" id="poll"><h2>${esc(t("poll.title"))}</h2>
        <p class="hint"><strong data-until="${until}">${esc(until ? t("poll.endsIn", { t: countdownText(until) }) : t("poll.closes", { d: fmtLong(poll.closes) }))}</strong>${poll.myVote ? " · " + esc(t("poll.change")) : ""}</p>
        ${poll.target ? `<p class="hint">${esc(t("poll.target", { d: fmtLong(poll.target) }))}</p>` : ""}
        ${ME && !voting().eligible ? `<p class="msg vote-locked-msg">${esc(voteLockedMsg())}</p>` : ""}
        <div class="poll-opts">${poll.options.map((o) => {
          const f = (FUT && FUT.bySlug[o.slug]) || c.films[o.slug] || { slug: o.slug, title: o.title };
          return `<div class="poll-opt${poll.myVote === o.slug ? " on" : ""}"><a href="/film/${encodeURIComponent(o.slug)}" data-link>${poster(f)}</a>
            <span class="cf-title">${esc(o.title)}</span>
            <button type="button" class="btn btn-small poll-vote${poll.myVote === o.slug ? "" : " btn-ghost"}" data-poll="${esc(poll.id)}" data-slug="${esc(o.slug)}" aria-pressed="${poll.myVote === o.slug}"${voting().eligible ? "" : ` disabled title="${esc(voteLockedMsg())}"`}>${esc(poll.myVote === o.slug ? "✓ " + t("poll.yours") : t("poll.vote"))}</button></div>`;
        }).join("")}</div>
        ${poll.results ? `<h3>${esc(t("poll.results"))}</h3>${res(poll)}` : `<p class="hint">${esc(t("poll.hiddenRes"))}</p>`}</section>`;
    }
    if (closedPoll) return `<section class="poll-box"><h2>${esc(pollChose(closedPoll))}</h2><p class="hint">${esc(t("poll.closed", { d: fmtLong(closedPoll.closes) }))}</p>${res(closedPoll)}</section>`;
    return "";
  }
  // The linked host's view of their own screening's sales: names only (GET /me/host-sales)
  async function loadHostSales(box) {
    let r;
    try { r = await api("GET", "/me/host-sales?sid=" + encodeURIComponent(box.dataset.sid)); }
    catch (e) { box.innerHTML = `<h2>${esc(t("hs.title"))}</h2><p class="hint">${esc(t("hs.err"))}</p>`; return; }
    const s = ((await catalog()).screenings || []).find((x) => x.id === box.dataset.sid);
    const row = (b) => `<li>${b.avatar ? avatarImg(b.avatar, "avatar-xs") : ""}<span class="hs-who">${b.pid ? `<a href="/member/${esc(b.pid)}" data-link>${esc(b.name || t("lb.member"))}</a>` : esc(b.name || t("lb.member"))}
      ${b.guests.length ? `<span class="hint">${esc(t("hs.guests", { g: b.guests.join(", ") }))}</span>` : ""}</span><span class="hs-n">× ${b.qty}</span></li>`;
    const going = r.buyers.filter((b) => !b.released), rel = r.buyers.filter((b) => b.released);
    box.innerHTML = `<h2>${esc(t("hs.title"))}</h2>${s ? `<p class="hint">${esc(fmtLong(s.date))}</p>` : ""}
      <p class="hs-sum"><strong>${esc(r.capacity ? t("hs.of", { n: r.sold, c: r.capacity }) : t("hs.n", { n: r.sold }))}</strong></p>
      ${going.length ? `<ul class="hs-list">${going.map(row).join("")}</ul>` : r.unnamed ? "" : `<p>${esc(t("hs.none"))}</p>`}
      ${r.unnamed ? `<p class="hint">${esc(t("hs.unnamed", { n: r.unnamed }))}</p>` : ""}
      ${rel.length ? `<h3>${esc(t("hs.released"))}</h3><ul class="hs-list">${rel.map(row).join("")}</ul>` : ""}
      <p class="hint">${esc(t("hs.lead"))}</p>`;
  }
  // Members whose heart counts for this film (the owner only since 2026-12-28; hidden profiles = avatar + "A member", no link).
  async function loadWanters(slug, open) {
    const box = document.getElementById("wanters");
    if (!box || box.dataset.slug !== slug) return;
    let list = [];
    try { list = (await api("GET", "/me/wanters?slug=" + encodeURIComponent(slug))).members; } catch (e) { box.innerHTML = ""; return; }
    if (!list.length) { box.innerHTML = ""; return; }
    const SHOW = 12;
    const person = (x) => {
      const label = x.name || t("wt.member");
      const inner = `${avatarImg(x.avatar, "avatar-xs")}<span>${esc(label)}${x.me ? ` <span class="hint">(${esc(t("wt.you"))})</span>` : ""}</span>`;
      return `<li>${x.pid ? `<a class="wanter" href="/member/${esc(x.pid)}" data-link>${inner}</a>` : `<span class="wanter">${inner}</span>`}</li>`;
    };
    const shown = open ? list : list.slice(0, SHOW);
    box.innerHTML = `<h3>${esc(t("wt.title"))} <span class="hint">(${list.length})</span></h3><ul class="wanter-list">${shown.map(person).join("")}</ul>
      ${list.length > SHOW ? `<button type="button" class="rate-clear" id="wt-toggle">${esc(open ? t("wt.less") : t("wt.more", { n: list.length - SHOW }))}</button>` : ""}`;
    const tg = document.getElementById("wt-toggle");
    if (tg) tg.onclick = () => loadWanters(slug, !open);
  }

  function candidateFilm(c, f) {
    setTitle(f.title);
    const list = (k) => (f[k] || []).map(esc).join(", ");
    view.innerHTML = `<p><a href="/future" data-link class="back">← ${esc(t("fut.title"))}</a></p>
      <article class="film">
        <div class="film-poster">${poster(f, "poster poster-lg")}</div>
        <div class="film-main">
          <div class="badges"><span class="badge badge-invite">${esc(t("fut.badge"))}</span>${f.confirmed ? ` <span class="badge badge-ok">${esc(t("fut.confirmedBadge"))}</span>` : ""}${flagChips(f)}</div>
          <h1>${esc(f.title)} ${f.year ? `<span class="film-year">${esc(f.year)}</span>` : ""}</h1>
          ${(f.dirs || []).length ? `<p class="film-by">${list("dirs")}</p>` : ""}
          <p class="rating"><a href="https://letterboxd.com/film/${encodeURIComponent(f.slug)}/" target="_blank" rel="noopener">${f.rating ? esc(t("rt.letterboxd", { a: Number(f.rating).toFixed(2) })) : "Letterboxd"}</a></p>
          <p class="film-seen">${wantCtl(f.slug, true)} ${ME ? "" : `<a href="/signin" data-link class="hint">${esc(t("cand.signIn"))}</a>`}</p>
          ${suggByHtml(f.slug)}
          ${ME && ME.isOwner ? `<section class="wanters" id="wanters" data-slug="${esc(f.slug)}"></section>` : ""}
          ${f.pending ? `<p class="hint">${esc(t("fut.pending"))}</p>` : ""}
          ${f.tagline ? `<p class="tagline">${esc(f.tagline)}</p>` : ""}
          ${f.synopsis ? `<p class="synopsis">${esc(f.synopsis)}</p>` : ""}
          <dl class="kv facts">
            ${f.runtime ? `<dt>${esc(t("film.length"))}</dt><dd>${esc(t("film.runtime", { n: f.runtime }))}</dd>` : ""}
            ${(f.cast || []).length ? `<dt>${esc(t("film.cast"))}</dt><dd>${list("cast")}</dd>` : ""}
            ${(f.genres || []).length ? `<dt>${esc(t("film.genres"))}</dt><dd>${list("genres")}</dd>` : ""}
            ${(f.countries || []).length ? `<dt>${esc(t("film.countries"))}</dt><dd>${list("countries")}</dd>` : ""}
          </dl>
          ${flagAdmin(f)}
          ${ME && ME.isAdmin ? `<div class="row-actions admin-cand">
            <button type="button" class="btn btn-small btn-ghost" data-cand-set="confirmed" data-v="${f.confirmed ? 0 : 1}" data-slug="${esc(f.slug)}">${esc(t(f.confirmed ? "fut.adminUnconfirm" : "fut.adminConfirm"))}</button>
            ${candRm(f.slug, true)}</div>` : ""}
        </div>
      </article>`;
    if (ME && ME.isOwner) loadWanters(f.slug);
    let added = null;
    try { added = sessionStorage.getItem("kcs.fsAdded"); sessionStorage.removeItem("kcs.fsAdded"); } catch (e) { /* ignore */ }
    if (added) view.querySelector(".film-main h1").insertAdjacentHTML("beforebegin", `<div class="msg ok">${esc(t("fs.added", { t: added }))}</div>`);
  }

  // ---- one-line reviews (display name + avatar; never the star value) ----
  function myReviewForm(slug) {
    if (!myRating(slug)) return "";
    const mine = ((MYC && MYC.myReviews) || {})[slug];
    return `<form class="review-form" data-slug="${esc(slug)}"><label>${esc(t("rv.yours"))}
      <textarea name="text" maxlength="280" rows="2">${esc(mine ? mine.text : "")}</textarea></label>
      <div class="row-actions"><button class="btn btn-small" type="submit">${esc(t("rv.save"))}</button>
      ${mine ? `<button class="btn btn-small btn-ghost" type="submit" data-del="1">${esc(t("rv.delete"))}</button>` : ""}</div>
      ${mine && mine.hidden ? `<p class="hint">${esc(t("rv.hidden"))}</p>` : ""}<div class="rv-msg" aria-live="polite"></div></form>`;
  }
  async function loadReviews(slug) {
    const box = document.getElementById("reviews");
    if (!box) return;
    let list = [];
    try { list = (await api("GET", "/me/reviews?slug=" + encodeURIComponent(slug))).reviews; } catch (e) { return; }
    if (!list.length) { box.innerHTML = ""; return; }
    box.innerHTML = `<h2>${esc(t("rv.title"))}</h2><ul class="reviews">${list.map((r) => `<li class="review${r.hidden ? " is-hidden" : ""}">
      ${avatarImg(r.avatar, "avatar-sm")}<div><p class="rv-text">“${esc(r.text)}”</p>
      <p class="hint">${esc(r.name || t("rv.member"))}${r.hidden ? " · " + esc(t("rv.hidden")) : ""}
      ${ME && ME.isAdmin && r.sub ? ` <button type="button" class="rate-clear rv-hide" data-sub="${esc(r.sub)}" data-slug="${esc(slug)}" data-hidden="${r.hidden ? 1 : 0}">${esc(t(r.hidden ? "rv.unhide" : "rv.hide"))}</button>` : ""}</p></div></li>`).join("")}</ul>`;
  }

  // ---- film discussion board (signed-in read; attended members + admins post; one level of replies; never emails) ----
  // Plain text only: every piece is escaped; http(s) URLs become links (rel noopener nofollow ugc). Nothing else is HTML.
  function linkify(text) {
    return String(text || "").split(/(https?:\/\/[^\s<>"']+)/).map((part, i) => {
      if (i % 2 === 0) return esc(part);
      const m = part.match(/^(.*?)([.,;:!?)\]]*)$/);
      const url = m[1], tail = m[2];
      return `<a href="${esc(url)}" target="_blank" rel="noopener nofollow ugc">${esc(url)}</a>${esc(tail)}`;
    }).join("");
  }
  async function loadDiscussion(slug) {
    const box = document.getElementById("discussion");
    if (!box) return;
    let r;
    try { r = await api("GET", "/me/discussion?slug=" + encodeURIComponent(slug)); } catch (e) { box.innerHTML = ""; return; }
    const admin = ME && ME.isAdmin;
    const who = (p) => p.deleted ? "" : `${p.pid ? `<a href="/member/${esc(p.pid)}" data-link>${esc(p.name || t("dc.member"))}</a>` : esc(p.name || t("dc.member"))}`;
    const meta = (p) => [who(p), esc(fmtWhen(p.at)), p.edited ? esc(t("dc.edited")) : "", p.hidden ? esc(t("dc.hidden")) : ""].filter(Boolean).join(" · ");
    const tools = (p, top) => p.deleted ? "" : [
      top && r.canPost ? `<button type="button" class="linkish" data-dc="reply" data-id="${esc(p.id)}">${esc(t("dc.reply"))}</button>` : "",
      p.mine ? `<button type="button" class="linkish" data-dc="edit" data-id="${esc(p.id)}">${esc(t("dc.edit"))}</button>` : "",
      p.mine || admin ? `<button type="button" class="linkish" data-dc="delete" data-id="${esc(p.id)}">${esc(t("dc.delete"))}</button>` : "",
      admin && top ? `<button type="button" class="linkish" data-dc="pin" data-on="${p.pinned ? 0 : 1}" data-id="${esc(p.id)}">${esc(t(p.pinned ? "dc.unpin" : "dc.pin"))}</button>` : "",
      admin ? `<button type="button" class="linkish" data-dc="hide" data-on="${p.hidden ? 0 : 1}" data-id="${esc(p.id)}">${esc(t(p.hidden ? "dc.unhide" : "dc.hide"))}</button>` : ""].filter(Boolean).join(" ");
    const post = (p, top) => `<li class="dc-post${p.pinned ? " is-pinned" : ""}${p.hidden ? " is-hidden" : ""}" data-id="${esc(p.id)}">
      ${p.deleted ? `<span class="avatar avatar-sm dc-gone"></span>` : avatarImg(p.avatar, "avatar-sm")}<div class="dc-body">
        ${p.pinned && p.host ? `<span class="badge dc-host">${esc(t("dc.hostNotes"))}</span>` : ""}
        <p class="hint dc-meta">${meta(p)}</p>
        <div class="dc-text">${p.deleted ? `<em class="hint">${esc(t("dc.deleted"))}</em>` : linkify(p.text)}</div>
        <p class="dc-tools">${tools(p, top)}</p><div class="dc-slot"></div>
        ${top && (p.replies || []).length ? `<ul class="dc-replies">${p.replies.map((x) => post(x, false)).join("")}</ul>` : ""}
      </div></li>`;
    const form = (cls, ph, val, btn) => `<form class="dc-form ${cls}"><textarea name="text" rows="${cls === "dc-new" ? 4 : 3}" maxlength="${r.max}" placeholder="${esc(ph)}">${esc(val || "")}</textarea>
      <div class="row-actions"><button class="btn btn-small" type="submit">${esc(t(btn))}</button>${cls === "dc-new" ? "" : `<button class="btn btn-small btn-ghost" type="button" data-dc="cancel">${esc(t("dc.cancel"))}</button>`}</div><div class="dc-msg" aria-live="polite"></div></form>`;
    box.innerHTML = `<h2>${esc(t("dc.title"))}</h2><p class="hint">${esc(t("dc.lead"))}</p>
      ${r.posts.length ? `<ul class="dc-list">${r.posts.map((p) => post(p, true)).join("")}</ul>` : `<p class="hint">${esc(t("dc.empty"))}</p>`}
      ${r.canPost ? form("dc-new", t("dc.placeholder"), "", "dc.post") : `<p class="hint">${esc(t("dc.locked"))}</p>`}`;
    const find = (id) => { for (const p of r.posts) { if (p.id === id) return p; const x = (p.replies || []).find((y) => y.id === id); if (x) return x; } return null; };
    const fail = (f, e) => { const m = f.querySelector(".dc-msg"); const k = "dc.err_" + (e.code || ""); m.innerHTML = `<div class="msg err">${esc(t(STR.en[k] ? k : "dc.err", { n: r.max }))}</div>`; };
    const bindForm = (f, send) => f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const b = f.querySelector("button[type=submit]");
      b.disabled = true;
      try { await send(f.text.value); await loadDiscussion(slug); } catch (e) { b.disabled = false; fail(f, e); }
    });
    const nf = box.querySelector(".dc-new");
    if (nf) bindForm(nf, (text) => api("POST", "/me/discussion", { slug: slug, text: text }));
    box.querySelectorAll("[data-dc]").forEach((b) => b.addEventListener("click", async () => {
      const id = b.dataset.id, act = b.dataset.dc, li = b.closest(".dc-post");
      if (act === "cancel") { loadDiscussion(slug); return; }
      if (act === "reply" || act === "edit") {
        const slot = li.querySelector(".dc-slot");
        slot.innerHTML = act === "reply" ? form("dc-sub", t("dc.replyPh"), "", "dc.post") : form("dc-sub", "", find(id).text, "dc.save");
        const f = slot.querySelector("form");
        f.querySelector("[data-dc=cancel]").onclick = () => { slot.innerHTML = ""; };
        bindForm(f, (text) => act === "reply" ? api("POST", "/me/discussion", { slug: slug, text: text, parentId: id }) : api("POST", "/me/discussion/edit", { slug: slug, id: id, text: text }));
        f.text.focus();
        return;
      }
      if (act === "delete" && !confirm(t("dc.confirmDelete"))) return;
      b.disabled = true;
      try {
        const p = find(id);
        if (act === "delete" && p && p.mine) await api("POST", "/me/discussion/delete", { slug: slug, id: id });
        else await api("POST", "/admin/discussion", { slug: slug, id: id, action: act, on: b.dataset.on !== "0" });
        await loadDiscussion(slug);
      } catch (e) { b.disabled = false; alert(t("dc.err")); }
    }));
    if (location.hash === "#discussion" && !box.dataset.scrolled) { box.dataset.scrolled = "1"; box.scrollIntoView(); }
  }

  // ---- recap Stories image (1080x1920) and link-preview image (1200x630, uploaded for Open Graph) ----
  const loadImg = (src) => new Promise((res) => { if (!src) return res(null); const im = new Image(); im.onload = () => res(im); im.onerror = () => res(null); im.src = src; });
  function fitText(g, text, maxW) { let s = text; while (s.length > 1 && g.measureText(s).width > maxW) s = s.slice(0, -2); return s === text ? s : s.trimEnd() + "…"; }
  function wrapText(g, text, x, y, maxW, lh, maxLines) {
    const words = String(text).split(" "); let line = "", n = 0;
    for (const w of words) {
      const test = line ? line + " " + w : w;
      if (g.measureText(test).width > maxW && line) { if (++n >= maxLines) { g.fillText(fitText(g, line + " …", maxW), x, y); return y; } g.fillText(line, x, y); line = w; y += lh; } else line = test;
    }
    g.fillText(line, x, y); return y;
  }
  async function recapCanvas(c, r, ttl, W, H, twin) {
    const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    const g = cv.getContext("2d");
    try { await document.fonts.ready; } catch (e) { /* ignore */ }
    const css = getComputedStyle(document.documentElement);
    const display = css.getPropertyValue("--display").trim() || "Georgia, serif";
    const mono = css.getPropertyValue("--mono").trim() || "monospace";
    const story = H > W;
    const pad = story ? 80 : 60;
    g.fillStyle = "#EAEAEE"; g.fillRect(0, 0, W, H);
    const headH = story ? 520 : 250;
    g.fillStyle = "#8EB6DC"; g.fillRect(0, 0, W, headH);
    g.fillStyle = "#000"; g.font = `600 ${story ? 44 : 32}px ${display}`; g.fillText("Kyiv Cinema Society", pad, story ? 130 : 70);
    g.font = `600 ${story ? 92 : 58}px ${display}`;
    wrapText(g, ttl, pad, story ? 290 : 150, W - pad * 2, story ? 100 : 64, 2);
    const filmsSeen = new Set(r.films.map((a) => a.slug)).size;
    const stats = [[String(r.screenings), t("rc.screenings")], [String(filmsSeen), t("rc.films2")]];
    const big = story ? 110 : 64, small = story ? 32 : 22;
    let y = headH + (story ? 150 : 90);
    stats.forEach(([n, l], i) => {
      const x = pad + i * (story ? 470 : 300);
      g.fillStyle = "#1470AF"; g.font = `600 ${big}px ${display}`; g.fillText(n, x, y);
      g.fillStyle = "#000"; g.font = `400 ${small}px ${mono}`; g.fillText(l, x, y + (story ? 50 : 34));
    });
    if (!story && r.tier) { g.fillStyle = "#000"; g.font = `400 ${small}px ${mono}`; g.fillText(t("rc.topBadge") + ":", pad + 620, y - 34); g.font = `600 40px ${display}`; g.fillText(fitText(g, tierName(r.tier), W - pad - 620 - pad), pad + 620, y + 10); }
    if (story) {
      y += 150;
      const lines = [];
      if (r.tier) lines.push([t("rc.topBadge"), tierName(r.tier)]);
      if (twin) lines.push([t("rc.twin"), `${twin.name || t("lb.member")} · ${t("tw.sync", { p: twin.score })}`]);
      if (r.topPick) lines.push([t("rc.top"), r.topPick.title]);
      lines.forEach(([k, v]) => {
        g.fillStyle = "#000"; g.font = `400 ${small}px ${mono}`; g.fillText(k, pad, y);
        g.font = `600 56px ${display}`; g.fillText(fitText(g, v, W - pad * 2), pad, y + 66); y += 150;
      });
    }
    const films = r.films.slice(0, story ? 8 : 5);
    const cols = story ? 4 : 5, gap = story ? 24 : 16;
    const pw = Math.floor((W - pad * 2 - gap * (cols - 1)) / cols), ph = Math.round(pw * 1.5);
    const top = story ? Math.max(y, H - 150 - (ph * 2 + gap)) : H - ph - 60;
    if (!story) { /* one row along the bottom */ }
    const imgs = await Promise.all(films.map((a) => loadImg((c.films[a.slug] || {}).poster)));
    films.forEach((a, i) => {
      const x = pad + (i % cols) * (pw + gap), yy = top + Math.floor(i / cols) * (ph + gap);
      if (yy + ph > H - (story ? 130 : 20)) return;
      if (imgs[i]) g.drawImage(imgs[i], x, yy, pw, ph);
      else { g.fillStyle = "#C9CAD3"; g.fillRect(x, yy, pw, ph); g.fillStyle = "#000"; g.font = `600 ${story ? 24 : 16}px ${display}`; wrapText(g, a.title, x + 10, yy + 30, pw - 20, story ? 28 : 20, 4); }
    });
    if (story) {
      g.fillStyle = "#000"; g.fillRect(0, H - 110, W, 110);
      g.fillStyle = "#8EB6DC"; g.font = `500 40px ${mono}`;
      const u = "members.kyivcinemasociety.org"; g.fillText(u, (W - g.measureText(u).width) / 2, H - 42);
    }
    return cv;
  }
  async function recapStories(c, r, ttl, twin) {
    const cv = await recapCanvas(c, r, ttl, 1080, 1920, twin);
    const a = document.createElement("a");
    a.download = `kcs-${r.year}-stories.png`;
    a.href = cv.toDataURL("image/png");
    a.click();
  }
  async function uploadRecapPreview(c, r, ttl) {
    const k = "kcs.ogUp." + r.year, today = todayKyiv();
    try { if (localStorage.getItem(k) === today) return; } catch (e) { /* ignore */ }
    try {
      const cv = await recapCanvas(c, r, ttl, 1200, 630, null);
      await api("POST", "/me/recap/image", { year: r.year, image: cv.toDataURL("image/jpeg", 0.86) });
      try { localStorage.setItem(k, today); } catch (e) { /* ignore */ }
    } catch (e) { /* best effort: the link still works with the generic preview */ }
  }

  // ---- recap share image (1080x1350, drawn on a canvas; posters are same-origin) ----
  async function recapImage(c, r, ttl) {
    const W = 1080, H = 1350, cv = document.createElement("canvas");
    cv.width = W; cv.height = H;
    const g = cv.getContext("2d");
    try { await document.fonts.ready; } catch (e) { /* ignore */ }
    const css = getComputedStyle(document.documentElement);
    const display = css.getPropertyValue("--display").trim() || "Georgia, serif";
    const mono = css.getPropertyValue("--mono").trim() || "monospace";
    g.fillStyle = "#EAEAEE"; g.fillRect(0, 0, W, H);
    g.fillStyle = "#8EB6DC"; g.fillRect(0, 0, W, 330);
    g.fillStyle = "#000"; g.font = `600 40px ${display}`; g.fillText("Kyiv Cinema Society", 72, 96);
    g.font = `600 76px ${display}`;
    const words = ttl.split(" "); let line = "", y = 200;
    for (const w of words) { const test = line ? line + " " + w : w; if (g.measureText(test).width > W - 144) { g.fillText(line, 72, y); line = w; y += 84; } else line = test; }
    g.fillText(line, 72, y);
    const stats = [[String(r.screenings), t("rc.screenings")], [r.pct + "%", t("rc.pct")]];
    if (r.zubyria) stats.push([String(r.zubyria), t("rc.zub")]);
    if (r.intermission) stats.push([String(r.intermission), t("rc.inter")]);
    stats.slice(0, 4).forEach(([n, l], i) => {
      const x = 72 + (i % 2) * 480, yy = 430 + Math.floor(i / 2) * 150;
      g.fillStyle = "#1470AF"; g.font = `600 84px ${display}`; g.fillText(n, x, yy);
      g.fillStyle = "#000"; g.font = `400 28px ${mono}`; g.fillText(l, x, yy + 44);
    });
    const load = (src) => new Promise((res) => { const im = new Image(); im.onload = () => res(im); im.onerror = () => res(null); im.src = src; });
    const films = r.films.slice(0, 8);
    const pw = 210, ph = 315, gap = 26, top = r.zubyria || r.intermission ? 760 : 640;
    const imgs = await Promise.all(films.map((a) => { const f = c.films[a.slug]; return f && f.poster ? load(f.poster) : Promise.resolve(null); }));
    films.forEach((a, i) => {
      const x = 72 + (i % 4) * (pw + gap), yy = top + Math.floor(i / 4) * (ph + gap);
      if (yy + ph > H - 70) return;
      if (imgs[i]) g.drawImage(imgs[i], x, yy, pw, ph);
      else { g.fillStyle = "#C9CAD3"; g.fillRect(x, yy, pw, ph); g.fillStyle = "#000"; g.font = `600 24px ${display}`; g.fillText(a.title.slice(0, 16), x + 12, yy + ph - 20); }
    });
    g.fillStyle = "#000"; g.font = `400 26px ${mono}`;
    g.fillText(r.topPick ? `${t("rc.top")}: ${r.topPick.title}` : "members.kyivcinemasociety.org", 72, H - 40);
    const a = document.createElement("a");
    a.download = `kcs-recap-${r.year}.png`;
    a.href = cv.toDataURL("image/png");
    a.click();
  }

  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch (e) { /* fall back */ }
    try {
      const ta = document.createElement("textarea"); ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select(); const ok = document.execCommand("copy"); ta.remove(); return ok;
    } catch (e) { return false; }
  }
  // Recap promo: Dec 1 of year Y through Jan 31 of Y+1 shows Y's recap card on Home (Chad: 2026 card through 2027-01-31).
  function recapCardYear() {
    const d = todayKyiv(), y = Number(d.slice(0, 4));
    if (d.slice(5, 7) === "12") return y;
    if (d.slice(5, 7) === "01") return y - 1;
    return null;
  }
  const yearCount = (y) => ((MYC && MYC.attended) || []).filter((a) => String(a.date).startsWith(String(y)) && !a.special).length;
  function recapCard() {
    const y = recapCardYear();
    if (!y || !ME) return "";
    const n = yearCount(y);
    return `<section class="card recap-card"><div><h2>${esc(t("rcc.title", { y }))}</h2>
      <p class="recap-card-n">${esc(n ? t(n === 1 ? "rcc.count1" : "rcc.count", { n }) : t("rcc.none"))}</p></div>
      <a class="btn" href="/recap/${y}" data-link>${esc(t("rcc.btn"))}</a></section>`;
  }
  // Profile: a permanent link to each year's recap (2026 always; earlier years when the member has screenings then).
  function recapLinks() {
    const cur = Number(todayKyiv().slice(0, 4));
    const years = [];
    for (let y = Math.max(cur, 2026); y >= 2024; y--) if (y === 2026 || (y <= cur && yearCount(y))) years.push(y);
    return `<section class="card recap-links"><h2>${esc(t("rcc.profileTitle"))}</h2><ul class="email-list">${years.map((y) =>
      `<li><a href="/recap/${y}" data-link>${esc(t("rcc.profile", { y }))} →</a></li>`).join("")}</ul></section>`;
  }
  async function recapMailAdmin(year) {
    const box = document.getElementById("rcm");
    if (!box) return;
    let st;
    try { st = await api("POST", "/admin/recap-mail", { year, mode: "status" }); } catch (e) { box.remove(); return; }
    box.innerHTML = `<h2>${esc(t("rcm.title"))}</h2><p class="hint">${esc(t("rcm.help", { y: year }))}</p>
      ${st.doneAt ? `<p class="msg ok">${esc(t("rcm.done", { n: st.sent, d: fmtWhen(st.doneAt) }))}</p>` : `
      <div class="row-actions"><button type="button" class="btn btn-small" id="rcm-p">${esc(t("rcm.preview"))}</button></div>
      ${st.previewAt ? `<p class="hint">${esc(t("rcm.previewSent", { d: fmtWhen(st.previewAt) }))}</p>
        <div class="row-actions"><button type="button" class="btn btn-small" id="rcm-a">${esc(t("rcm.all"))}</button></div>` : ""}`}
      <div id="rcm-m" aria-live="polite"></div>`;
    const m = (h) => { document.getElementById("rcm-m").innerHTML = h; };
    const pb = document.getElementById("rcm-p");
    if (pb) pb.onclick = async () => { pb.disabled = true; try { await api("POST", "/admin/recap-mail", { year, mode: "preview" }); await recapMailAdmin(year); } catch (e) { pb.disabled = false; m(`<div class="msg err">${esc(e.code || e.message)}</div>`); } };
    const ab = document.getElementById("rcm-a");
    if (ab) ab.onclick = async () => {
      if (!confirm(t("rcm.confirm", { y: year }))) return;
      ab.disabled = true;
      let start = 0, sent = 0;
      try {
        while (start !== null) {
          const x = await api("POST", "/admin/recap-mail", { year, mode: "all", start });
          sent += x.sentNow; start = x.next; m(`<p class="hint">${esc(t("rcm.progress", { s: sent }))}</p>`);
        }
        await recapMailAdmin(year);
      } catch (e) { ab.disabled = false; m(`<div class="msg err">${esc(e.code || e.message)}</div>`); }
    };
  }

  // Leaderboard (signed-in hub): rank, avatar, first name + last initial, tier, count. Admins and opted-out members excluded.
  async function leaderboard(period) {
    const box = document.getElementById("lb");
    if (!box) return;
    let r;
    try { r = await api("GET", "/me/leaderboard?period=" + period); } catch (e) { box.innerHTML = ""; return; }
    const row = (x) => `<li class="lb-row${x.me ? " lb-me" : ""}"><span class="lb-rank">#${x.rank}</span>${adminPic(x, "avatar-sm")}
      <span class="lb-name">${x.pid ? `<a href="/member/${esc(x.pid)}" data-link>${esc(x.name || t("lb.member"))}</a>` : esc(x.name || t("lb.member"))}${x.me ? ` <span class="badge badge-ok">${esc(t("lb.you"))}</span>` : ""} ${realName(x)}</span>
      <span class="lb-tier hint">${tierChip(x.tier, "plain")}</span><span class="lb-n"><strong>${x.n}</strong> <span class="hint">${esc(t("lb.screenings"))}</span></span></li>`;
    box.innerHTML = `<div class="lb-head"><h2>${esc(t("lb.title"))}</h2><div class="lang lb-toggle" role="group">
        <button type="button" data-lb="all" class="${period === "all" ? "on" : ""}" aria-pressed="${period === "all"}">${esc(t("lb.all"))}</button>
        <button type="button" data-lb="year" class="${period === "year" ? "on" : ""}" aria-pressed="${period === "year"}">${esc(t("lb.year"))}</button></div></div>
      ${r.top.length ? `<ol class="lb-list">${r.top.map(row).join("")}</ol>` : `<p class="hint">${esc(t("lb.empty"))}</p>`}
      ${r.me ? `<p class="lb-mine">${esc(t("lb.yourRank", { r: r.me.rank, n: r.me.n }))}</p>` : ""}
      ${ME && ME.leaderboard === false ? `<p class="hint">${esc(t("lb.optedOut"))}</p>` : ""}`;
    box.querySelectorAll("button[data-lb]").forEach((b) => { b.onclick = () => leaderboard(b.dataset.lb); });
  }

  // Cinema Twin (both members opted in; films only, never star values)
  async function twins(c) {
    const box = document.getElementById("twins");
    if (!box) return;
    let r;
    try { r = await api("GET", "/me/twins"); } catch (e) { box.innerHTML = ""; return; }
    const F = await future();
    const title = (slug) => (c.films[slug] || F.bySlug[slug] || { title: slug }).title;
    const filmLink = (slug) => `<a href="/film/${encodeURIComponent(slug)}" data-link>${esc(title(slug))}</a>`;
    let body;
    if (!r.optedIn) body = `<p class="hint">${esc(t("tw.optIn"))} <a href="/profile?s=settings" data-link>${esc(t("nav.profile"))} →</a></p>`;
    else if (r.rated < r.need) body = `<p class="hint">${esc(t("tw.rateMore", { n: r.rated }))}</p>${r.enough ? "" : `<p class="hint">${esc(t("tw.notEnough"))}</p>`}`;
    else if (!r.enough) body = `<p class="hint">${esc(t("tw.notEnough"))}</p>`;
    else if (!r.twins.length) body = `<p class="hint">${esc(t("tw.none"))}</p>`;
    else body = `<ol class="twin-list">${r.twins.map((x) => `<li class="twin">${adminPic(x, "avatar-sm")}
        <div><p class="twin-head"><strong>${x.pid ? `<a href="/member/${esc(x.pid)}" data-link>${esc(x.name || t("lb.member"))}</a>` : esc(x.name || t("lb.member"))}</strong> ${realName(x)}
          <span class="badge badge-ok">${esc(t("tw.sync", { p: x.score }))}</span> <span class="hint">${esc(t("tw.shared", { n: x.shared }))}</span></p>
        <p class="hint">${esc(t("tw.agree"))}: ${x.agree.map(filmLink).join(", ")}</p>
        ${x.disagree ? `<p class="hint">${esc(t("tw.disagree"))}: ${filmLink(x.disagree)}</p>` : ""}</div></li>`).join("")}</ol>`;
    box.innerHTML = `<h2>${esc(t("tw.title"))}</h2>${body}`;
  }

  async function loadPolls() { try { return await api("GET", "/me/polls"); } catch (e) { return { open: null, closed: null }; } }

  const myRating = (slug) => ((MYC && MYC.myRatings) || {})[slug] || 0;
  function lockState(slug) {
    const pend = new Set((MYC && MYC.pendingClaims) || []);
    const c = CAT;
    if (c && (c.byFilm[slug] || []).some((s) => pend.has(s.id))) return "rt.pending";
    return MYC && !MYC.ticketHistory ? "rt.request" : "rt.locked";
  }
  function starsCtl(slug, locked) {
    const v = locked ? 0 : myRating(slug);
    if (locked) {
      // Not credited (or signed out): show the stars, and say why they can't be used instead of doing nothing.
      return `<span class="stars stars-locked">${[1, 2, 3, 4, 5].map(() => `<span class="star"></span>`).join("")}</span>
        <button type="button" class="rate-locked" data-msg="${esc(t(!ME ? "rt.signIn" : lockState(slug)))}">${esc(t(!ME ? "rt.signIn" : lockState(slug) === "rt.pending" ? "req.pending" : MYC && !MYC.ticketHistory ? "req.request" : "rt.lockedShort"))}</button>
        <span class="hint rate-locked-msg" aria-live="polite"></span>`;
    }
    return `<span class="rate-w" data-slug="${esc(slug)}">${starsInner(slug, v)}</span>`;
  }
  // Whole-star buttons (a pointer on the left half of a star = half a star). Gold on hover / focus / chosen.
  function starsInner(slug, v, note) {
    const fill = (i) => (v >= i ? "full" : v >= i - 0.5 ? "half" : "");
    const focusI = v ? Math.max(1, Math.ceil(v)) : 1;
    const stars = [1, 2, 3, 4, 5].map((i) => `<button type="button" class="star-b ${fill(i)}" role="radio" data-n="${i}"
      aria-checked="${Math.ceil(v) === i}" aria-label="${esc(t("rt.rateN", { n: i }))}" tabindex="${i === focusI ? 0 : -1}"></button>`).join("");
    return `<span class="stars stars-live" role="radiogroup" aria-label="${esc(t("rt.yours"))}" data-slug="${esc(slug)}" data-v="${v || 0}">${stars}</span>
      <span class="hint rate-val">${v ? esc(String(v).replace(/\.0$/, "")) + "/5" : ""}</span>
      ${v ? `<button type="button" class="rate-clear rate-x" data-slug="${esc(slug)}">${esc(t("rt.clear"))}</button>` : ""}
      <span class="rate-ok" aria-live="polite">${note || ""}</span>`;
  }
  function rateBox(c) {
    const rated = (MYC && MYC.myRatings) || {};
    const seen = new Set();
    const todo = ((MYC && MYC.attended) || []).filter((a) => !rated[a.slug] && !seen.has(a.slug) && seen.add(a.slug)).slice(0, 3);
    if (!todo.length) return "";
    return `<section class="rate-box"><h2>${esc(t("rt.rateIt"))}</h2><p class="hint">${esc(t("rt.rateLead"))}</p>
      ${todo.map((a) => `<div class="rate-row"><a href="/film/${encodeURIComponent(a.slug)}" data-link>${esc((c.films[a.slug] || {}).title || a.title)}</a>
        <span class="hint">${esc(fmtShort(a.date))}</span><span class="rate-ctl">${starsCtl(a.slug)}</span> ${missBtn(a.screeningId)}</div>`).join("")}</section>`;
  }
  const topRated = (c) => Object.keys(RATINGS).filter((s) => c.films[s])
    .sort((a, b) => RATINGS[b].avg - RATINGS[a].avg || RATINGS[b].n - RATINGS[a].n).slice(0, 10);
  const attendedMap = () => { const m = {}; ((MYC && MYC.attended) || []).forEach((a) => { m[a.screeningId] = a; }); return m; };

  // ---------------- shared view bits ----------------
  const view = document.getElementById("view");
  const header = (title, lead) => `<h1>${esc(t(title))}</h1><p class="lead">${esc(t(lead))}</p>`;
  const empty = (a, b) => `<div class="empty"><strong>${esc(t(a))}</strong>${esc(t(b))}</div>`;
  const GROUPS = [["WhatsApp", "https://chat.whatsapp.com/KLU4uFl7S0NBnQhRrOD6Vj"], ["Telegram", "https://t.me/kyivcinema"], ["Instagram", "https://www.instagram.com/kyivcinemasociety_org/"]];
  const filmTabs = (on) => `<nav class="tabs films-tabs">${[["future", "nav.future"], ["archive", "nav.archive"]].map(([k, l]) =>
    `<a href="/${k}" data-link class="${on === k ? "on" : ""}"${on === k ? ' aria-current="page"' : ""}>${esc(t(l))}</a>`).join("")}</nav>`;
  const setTitle = (s) => { document.title = s ? s + " · KCS Members" : "KCS Members"; };

  function poster(f, cls) {
    return f.poster
      ? `<img class="${cls || "poster"}" src="${esc(f.poster)}" alt="" loading="lazy" decoding="async">`
      : `<div class="${cls || "poster"} poster-blank"><span>${esc(f.title)}</span></div>`;
  }

  // "About me": Ukrainian when the site is in Ukrainian and the member wrote one, else English
  function bioHtml(p) {
    const b = (lang === "uk" && p.bioUk) ? p.bioUk : (p.bio || p.bioUk || "");
    return b ? `<p class="lead member-bio">${esc(b)}</p>` : "";
  }
  function hostedHtml(c, list) {
    if (!list || !list.length) return "";
    return `<h2>${esc(t("mp.hosted"))}</h2><div class="film-grid">${list.map((x) => card(c, c.films[x.slug] || { slug: x.slug, title: x.title }, fmtShort(x.date))).join("")}</div>`;
  }

  function card(c, f, dateLabel, extra) {
    return `<a class="card-film" href="/film/${encodeURIComponent(f.slug)}" data-link>
      ${poster(f)}
      <span class="cf-title">${esc(f.title)}</span>
      <span class="cf-meta">${esc(f.year || "")}${dateLabel ? " · " + esc(dateLabel) : ""}${extra ? " · " + esc(extra) : ""}</span>
      ${RATINGS[f.slug] ? `<span class="cf-rate">${esc(t("rt.members", { a: RATINGS[f.slug].avg.toFixed(1), n: RATINGS[f.slug].n }))}</span>` : ""}
    </a>`;
  }

  function grid(c, slugs, today) {
    return `<div class="film-grid">${slugs.map((s) => {
      const f = c.films[s];
      const past = (c.byFilm[s] || []).filter((x) => x.date < today);
      const d = lastDate(c, s, today) || lastDate(c, s);
      const last = past.length ? past[past.length - 1] : (c.byFilm[s] || [])[0];
      const extra = [past.length > 1 ? t("arc.screenedTimes", { n: past.length }) : "", last && hostName(last) ? t("film.hostedBy", { n: hostName(last) }) : ""].filter(Boolean).join(" · ");
      return ME ? `<div class="cf-wrap">${card(c, f, d ? fmtShort(d) : "", extra)}${seenCtl(s)}</div>` : card(c, f, d ? fmtShort(d) : "", extra);
    }).join("")}</div>`;
  }

  function badgeBox(cr) {
    const total = cr ? cr.total : 0;
    const cur = cr && cr.tier, nx = cr && cr.next;
    const lo = cur ? cur.min : 0;
    const pct = nx ? Math.max(0, Math.min(100, Math.round(((total - lo) / (nx.min - lo)) * 100))) : 100;
    return `<div class="badge-box">
      <div class="badge-medal" aria-hidden="true">${esc(String(total))}</div>
      <div class="badge-info">
        <p class="eyebrow">${esc(t("hub.badge"))}</p>
        <p class="badge-name">${cur ? tierChip(cur, "plain") : esc(t("hub.noBadge"))}</p>
        <p class="hint">${esc(total === 1 ? t("hub.credits1") : t("hub.credits", { n: total }))}</p>
        ${nx ? `<div class="progress" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><span style="width:${pct}%"></span></div>
        <p class="hint">${esc(t(nx.min - total === 1 ? "hub.toNext1" : "hub.toNext", { n: nx.min - total, tier: tierName(nx) }))}</p>` : `<p class="hint">${esc(t("hub.topTier"))}</p>`}
      </div>
    </div>`;
  }

  const PRESETS = ["projectionist", "usher", "director", "critic", "screenwriter", "starlet", "cinematographer", "popcorn"];
  const avatarSrc = (av) => (av && av.kind === "upload" ? av.url : "/avatars/" + ((av && av.id) || "projectionist") + ".svg");
  const avatarImg = (av, cls, alt) => `<img class="avatar ${cls || ""}" src="${esc(avatarSrc(av))}" alt="${esc(alt || "")}" loading="lazy">`;
  // Admin views only: the photo Chad uploaded (signed link) instead of the cartoon avatar, and the real (internal) name.
  const adminPic = (x, cls) => (x && x.photo ? `<img class="avatar avatar-photo ${cls || ""}" src="${esc(x.photo)}" alt="" loading="lazy">` : avatarImg(x && x.avatar, cls));
  const realName = (x) => (x && x.internalName && x.internalName !== x.name ? `<span class="hint am-real">${esc(x.internalName)}</span>` : "");

  // Badge / tier chips: tooltip on hover or keyboard focus, link to /badges#<id> (on touch screens a tap just follows the link).
  const achTip = (a) => `${achName(a)}: ${achDesc(a) || ""}`.replace(/: $/, "");
  function achChip(a, withName) {
    return `<a class="chip-tip ach-chip" href="/badges#${esc(a.id)}" data-link data-tip="${esc(achTip(a))}" aria-label="${esc(achTip(a))}">${esc(a.icon || "★")}${withName ? ` <span>${esc(achName(a))}</span>` : ""}</a>`;
  }
  function tierTip(tier) {
    if (!tier) return "";
    const i = TIERS.findIndex((x) => x.min === tier.min);
    const cur = i >= 0 ? TIERS[i] : tier, nx = i >= 0 ? TIERS[i + 1] : null;
    return t("tip.tier", { name: tierName(cur), min: cur.min }) + " " + (nx ? t("tip.next", { name: tierName(nx), min: nx.min }) : t("tip.top"));
  }
  function tierChip(tier, cls) {
    if (!tier) return "";
    const i = TIERS.findIndex((x) => x.min === tier.min);
    return `<a class="chip-tip ${cls || "badge"}" href="/badges#tiers" data-link data-tip="${esc(tierTip(tier))}" aria-label="${esc(tierTip(tier))}">${esc(tierName(i >= 0 ? TIERS[i] : tier))}</a>`;
  }
  function achName(a) { return lang === "uk" ? (a.uk || a.en) : a.en; }
  function achDesc(a) { return lang === "uk" ? (a.desc_uk || a.desc_en) : a.desc_en; }
  function achStats(ach) {
    const st = (ach && ach.stats) || { films: 0, countries: 0, decades: 0 };
    return `<div class="stats">
      <div><strong>${st.films}</strong><span>${esc(t("ach.statFilms"))}</span></div>
      <div><strong>${st.countries}</strong><span>${esc(t("ach.statCountries"))}</span></div>
      <div><strong>${st.decades}</strong><span>${esc(t("ach.statDecades"))}</span></div>
    </div>`;
  }
  function achGrid(ach) {
    const items = ((ach && ach.items) || []).slice().sort((a, b) => (b.earned - a.earned) || ((b.value / b.target) - (a.value / a.target)));
    if (!items.length) return "";
    const earned = items.filter((a) => a.earned).length;
    return `<p class="hint">${esc(t("ach.earned", { n: earned, m: items.length }))}</p>
      <ul class="ach-grid">${items.map((a) => {
        const pct = Math.round(Math.min(1, a.value / a.target) * 100);
        return `<li class="ach ${a.earned ? "earned" : "locked"}">
          <span class="ach-icon">${achChip(a)}</span>
          <span class="ach-body">
            <strong><a class="plain" href="/badges#${esc(a.id)}" data-link>${esc(achName(a))}</a></strong>
            <span class="hint">${esc(achDesc(a))}</span>
            ${a.earned ? "" : `<span class="progress" role="progressbar" aria-valuemin="0" aria-valuemax="${a.target}" aria-valuenow="${Math.min(a.value, a.target)}" aria-label="${esc(achName(a))}"><span style="width:${pct}%"></span></span>
            <span class="hint">${esc(t("ach.locked"))} · ${esc(t("ach.progress", { v: Math.min(a.value, a.target), t: a.target }))}</span>`}
          </span>
        </li>`;
      }).join("")}</ul>`;
  }
  function achStrip(ach) {
    const items = ((ach && ach.items) || []).filter((a) => a.earned);
    const all = ((ach && ach.items) || []).length;
    return `<div class="ach-strip">
      <span class="ach-strip-icons">${items.slice(0, 8).map((a) => achChip(a)).join("") || "—"}</span>
      <a class="hint" href="/badges" data-link>${esc(t("ach.earned", { n: items.length, m: all }))} · ${esc(t("ach.seeAll"))}</a></div>`;
  }

  // Resize/crop in the browser before upload (the server re-checks type and size).
  const IMG_TYPES = ["image/jpeg", "image/png", "image/webp"];
  async function prepareImage(file, opts) {
    if (!IMG_TYPES.includes(file.type)) throw Object.assign(new Error("bad_type"), { code: "bad_type" });
    if (file.size > 5 * 1024 * 1024) throw Object.assign(new Error("too_large"), { code: "too_large" });
    const url = URL.createObjectURL(file);
    try {
      const img = await new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = url; });
      let sx = 0, sy = 0, sw = img.naturalWidth, sh = img.naturalHeight, w, h;
      if (opts.square) {
        const side = Math.min(sw, sh); sx = (sw - side) / 2; sy = (sh - side) / 2; sw = sh = side;
        w = h = Math.min(opts.max, side);
      } else {
        const k = Math.min(1, opts.max / Math.max(sw, sh)); w = Math.round(sw * k); h = Math.round(sh * k);
      }
      const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
      cv.getContext("2d").drawImage(img, sx, sy, sw, sh, 0, 0, w, h);
      let data = cv.toDataURL("image/webp", 0.86);
      if (!data.startsWith("data:image/webp")) data = cv.toDataURL("image/jpeg", 0.88);
      return data;
    } catch (e) {
      throw Object.assign(new Error("bad_type"), { code: "bad_type" });
    } finally { URL.revokeObjectURL(url); }
  }

  function myTiles(c, cr) {
    const list = (cr && cr.attended) || [];
    if (!list.length) return `<div class="empty"><strong>${esc(t("hub.noneYet"))}</strong>${esc(t("hub.noneHint"))}</div>`;
    return `<div class="film-grid">${list.map((a) => {
      const f = c.films[a.slug] || { slug: a.slug, title: a.title };
      return card(c, f, fmtShort(a.date), a.special ? t("hub.special") : a.sources.includes("ticket") ? t("hub.ticket") : t("hub.honor"));
    }).join("")}</div>`;
  }

  // Private screenings appear in lists (Home, Calendar, tags) only for VIP members (c.pin), admins, and anyone who already has
  // a request / seat / +1 or a personal invitation. Direct links keep working for everyone (Chad 2026-12-24).
  const seesPrivate = (c, s) => {
    const r = (c.rsvp || {})[s.id];
    if (!ME || !(r || ME.isAdmin)) return false;
    if (c.pin || ME.isAdmin) return true;
    if (r.guestOf || ["requested", "waitlist", "approved"].includes(r.status)) return true;
    return !!s.inviteOnly && !r.status;
  };
  const upcoming = (c, today) => c.screenings.filter((s) => s.date >= today && (!s.invitation || seesPrivate(c, s)));
  const startTime = (c, s) => TIMES[s.id] || ((c.rsvp || {})[s.id] || {}).time || "";
  const rowCtl = (c, s, small) => `<span class="cal-ctl"${s.invitation ? "" : ` data-rc="${esc(s.id)}"`}>${reserveCtl(c, s, small)}</span>`;
  function calList(c, items) {
    return `<div class="cal-list">${items.map((s) => {
      const f = c.films[s.slug] || { slug: s.slug, title: s.title };
      const href = "/film/" + encodeURIComponent(s.slug);
      return `<article class="cal-item">
        <a href="${href}" data-link class="cal-poster" tabindex="-1" aria-hidden="true">${poster(f)}</a>
        <div class="cal-body">
          <p class="cal-date">${esc(fmtWhenShort(s.date, startTime(c, s)))}</p>
          <h2><a href="${href}" data-link>${esc(s.title)}</a></h2>
          <p class="hint">${esc([f.year, ((f.crew || {}).director || []).map((d) => d.n).join(", ")].filter(Boolean).join(" · "))}</p>
          ${s.venue ? `<p class="hint">${esc(s.venue)}</p>` : ""}
          ${showNote(s) ? `<p class="cal-note clamp">${noteHtml(s)}</p>` : ""}
          ${hostName(s) ? `<p class="hint">${hostHtml(s)}</p>` : ""}
          <div class="cal-actions">${rowCtl(c, s)}<a class="cal-about" href="${href}" data-link>${esc(t("cal.details"))}</a></div>
        </div>
      </article>`;
    }).join("")}</div>`;
  }
  // One line per screening: date, title, action (Home "Also coming up", Profile)
  function upRows(c, items) {
    return `<ul class="up-rows">${items.map((s) => `<li><span class="cal-date">${esc(fmtWhenShort(s.date, startTime(c, s)))}</span>
      <a class="up-t" href="/film/${encodeURIComponent(s.slug)}" data-link>${esc(s.title)}</a>${s.invitation ? `<span class="hint up-p">${esc(t("film.private"))}</span>` : ""}${rowCtl(c, s, true)}</li>`).join("")}</ul>`;
  }
  // After a page is drawn: "more" on notes longer than two lines; "You have 2 tickets" instead of "Buy ticket"
  function clampNotes() {
    view.querySelectorAll(".cal-note.clamp").forEach((n) => {
      if (n.dataset.m || n.scrollHeight <= n.clientHeight + 2) return;
      n.dataset.m = "1";
      n.insertAdjacentHTML("afterend", `<button type="button" class="linkish cal-more" aria-expanded="false">${esc(t("cal.more"))}</button>`);
    });
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest("button.cal-more");
    if (!b) return;
    const open = !b.previousElementSibling.classList.toggle("clamp");
    b.textContent = t(open ? "cal.less" : "cal.more");
    b.setAttribute("aria-expanded", String(open));
  });
  async function fillTickets() {
    const els = [...view.querySelectorAll("[data-rc]")];
    if (!ME || !els.length) return;
    let r;
    try { r = await api("GET", "/me/tickets"); } catch (e) { return; }  // Buy stays: the film page shows the tickets too
    els.forEach((el) => {
      const sid = el.dataset.rc, slug = sid.slice(11);
      const n = r.tickets.filter((x) => x.screeningId === sid && x.status === "paid" && !x.donated).reduce((a, x) => a + x.qty, 0);
      const w = (r.waitlist || []).find((x) => x.screeningId === sid);
      if (n || w) el.innerHTML = `<a class="badge ${n ? "badge-ok" : "badge-pending"}" href="/film/${encodeURIComponent(slug)}#tickets" data-link>${esc(n ? (n === 1 ? t("tk.have1") : t("tk.haveN", { n: n })) : t("wl.inList"))}</a>`;
    });
  }

  // ---- one gentle prompt on Home, never more: rate the film you just saw -> one line -> discussion; else Future Films ----
  const ND_KEY = "kcs.nudge";
  const ndDone = () => { try { return JSON.parse(localStorage.getItem(ND_KEY) || "{}") || {}; } catch (e) { return {}; } };
  const ndSkip = (k) => { const d = ndDone(); d[k] = Date.now(); try { localStorage.setItem(ND_KEY, JSON.stringify(d)); } catch (e) { /* ignore */ } };
  function nudge(c) {
    if (!MYC) return "";
    const done = ndDone(), from = Date.now() - 21 * 86400000;
    const last = (MYC.attended || []).filter((a) => !a.special && c.films[a.slug]).sort((a, b) => b.date.localeCompare(a.date))[0];
    const box = (kind, key, title, hint, body) => `<div class="nudge" data-kind="${kind}"><button type="button" class="linkish nd-skip" data-nd="${esc(key)}">${esc(t("nd.skip"))}</button>
      <h2>${esc(title)}</h2><p class="hint">${esc(hint)}</p>${body}</div>`;
    if (last && Date.parse(last.date) > from && !done["film:" + last.slug]) {
      const f = c.films[last.slug].title, key = "film:" + last.slug;
      if (!myRating(last.slug)) return box("rate", key, t("nd.rate", { f }), t("nd.rateHint"), `<div class="nd-stars">${starsCtl(last.slug)}</div><p>${missBtn(last.screeningId)}</p>`);
      if (!(MYC.myReviews || {})[last.slug] && !done["line:" + last.slug]) return box("line", "line:" + last.slug, t("nd.line", { f }), t("nd.lineHint"),
        `<form class="review-form nd-line" data-slug="${esc(last.slug)}"><input name="text" maxlength="280" required autocomplete="off" placeholder="${esc(t("nd.linePh"))}" aria-label="${esc(t("nd.line", { f }))}"><button class="btn" type="submit">${esc(t("dc.post"))}</button><div class="rv-msg" aria-live="polite"></div></form>`);
      return box("talk", key, t("nd.talk", { f }), t("nd.talkHint"), `<p><a class="btn" href="/film/${encodeURIComponent(last.slug)}#discussion" data-link data-nd-go="${esc(key)}">${esc(t("nd.talkBtn"))}</a></p>`);
    }
    if (voting().eligible && myWants().size < 3 && !((done.hearts || 0) > Date.now() - 30 * 86400000)) {
      return box("hearts", "hearts", t("nd.heart"), t("nd.heartHint"), `<p><a class="btn" href="/future" data-link>${esc(t("nd.heartBtn"))}</a></p>`);
    }
    return "";
  }
  const drawNudge = () => { const el = document.getElementById("nudge"); if (el && CAT) el.innerHTML = nudge(CAT); };
  document.addEventListener("click", (e) => {
    const g = e.target.closest("[data-nd-go]"); if (g) { ndSkip(g.dataset.ndGo); return; }  // opened the discussion: don't ask again
    const b = e.target.closest("button.nd-skip"); if (!b) return;
    ndSkip(b.dataset.nd); const el = document.getElementById("nudge"); if (el) el.innerHTML = "";
  });

  const interList = (c, today) => c.screenings.filter((s) => s.invitation && s.date >= today && (c.rsvp || {})[s.id]);
  const rsvpTime = (c, s) => { const r = (c.rsvp || {})[s.id]; return r && r.time ? t("rv.time", { t: r.time }) : ""; };
  const RV_STATUS = { requested: "badge-pending", waitlist: "badge-pending", approved: "badge-ok", declined: "badge-special", cancelled: "badge-special" };
  function reserveCtl(c, s, small) {
    const rv = (c.rsvp || {})[s.id];
    if (s.invitation && rv && s.date >= todayKyiv()) {
      return rv.status ? `<a class="badge ${RV_STATUS[rv.status] || ""}" href="/film/${encodeURIComponent(s.slug)}#rsvp" data-link>${esc(t("rv." + rv.status))}</a>`
        : rv.open ? `<a class="btn${small ? " btn-small" : ""}" href="/film/${encodeURIComponent(s.slug)}#rsvp" data-link>${esc(t("rv.request"))}</a>`
        : `<span class="badge badge-invite">${esc(t("film.invitation"))}</span>`;
    }
    const tk = tkFor(s.id);
    if (tk && !s.invitation && s.date >= todayKyiv()) {
      const href = "/film/" + encodeURIComponent(s.slug) + "#tickets";
      if (tk.soldOut && tk.open) return `<a class="badge badge-special" href="${href}" data-link>${esc(t("tk.soldOutWl"))}</a>`;
      if (tk.soldOut) return `<span class="badge badge-special">${esc(t("tk.soldOut"))}</span>`;
      if (!tk.open) return `<span class="badge badge-special">${esc(t("tk.closed"))}</span>`;
      // signed out too: straight to the ticket box (guest checkout)
      return `<a class="btn${small ? " btn-small" : ""}" href="${href}" data-link>${esc(t("tk.buy"))}</a>`;
    }
    if (TICKETS[s.id] && !s.invitation && s.date >= todayKyiv()) return "";  // sells via Stripe (test mode): never the Squarespace link
    if (s.invitation && !ME && s.date >= todayKyiv()) return `<a class="btn${small ? " btn-small" : ""}" href="/signin?next=${encodeURIComponent("/film/" + s.slug + "#rsvp")}" data-link>${esc(t("rv.request"))}</a>`;
    if (s.invitation) return `<span class="badge badge-invite">${esc(t("film.invitation"))}</span>`;
    if (s.soldOut) return `<span class="badge badge-special">${esc(t("tk.soldOut"))}</span>`;  // sold out on Squarespace (CSV sold_out)
    return "";  // the Squarespace store is closed: no sales link until Stripe sells it
  }

  // "I missed it": a ticket or approved seat counts as attended once the date passes; the member can say they weren't there.
  const missBtn = (sid, back) => `<button type="button" class="rate-clear miss" data-sid="${esc(sid)}" data-missed="${back ? 0 : 1}">${esc(t(back ? "miss.undo" : "miss.btn"))}</button>`;
  function claimCtl(s) {
    if (!ME) return "";
    if (((MYC && MYC.missed) || []).includes(s.id)) return ` <span class="badge">${esc(t("miss.did"))}</span> ${missBtn(s.id, true)}`;
    const a = attendedMap()[s.id];
    if (a && a.sources.includes("ticket")) return ` <span class="badge badge-ok">${esc(t("film.ticketed"))}</span> ${missBtn(s.id)}`;
    if (a && (a.sources.includes("admin") || a.sources.includes("qr"))) return ` <span class="badge badge-ok">${esc(t("film.credited"))}</span> ${missBtn(s.id)}`;
    const on = !!(a && a.sources.includes("honor"));
    if (!on && ((MYC && MYC.pendingClaims) || []).includes(s.id)) {
      return ` <span class="badge badge-pending">${esc(t("req.pending"))}</span> <button type="button" class="rate-clear claim-cancel" data-sid="${esc(s.id)}">${esc(t("req.cancel"))}</button>`;
    }
    if (!on && MYC && !MYC.ticketHistory) {
      // No ticket purchase on record: the API only accepts a request that an admin approves.
      return ` <button type="button" class="btn btn-small btn-ghost claim" data-sid="${esc(s.id)}" data-on="0" title="${esc(t("req.help"))}">${esc(t("req.request"))}</button>`;
    }
    return ` <button type="button" class="btn btn-small claim${on ? " on" : " btn-ghost"}" data-sid="${esc(s.id)}" data-on="${on ? 1 : 0}" aria-pressed="${on}">${esc(t(on ? "film.wasThere" : "film.iWasThere"))}</button>`;
  }

  const recentSlugs = (c, today) => {
    const out = [];
    c.screenings.filter((s) => s.date < today).slice().reverse().forEach((s) => { if (!out.includes(s.slug)) out.push(s.slug); });
    return out;
  };

  // ---------------- ticket sales (Stripe Checkout) ----------------
  const ZERO_DEC = ["bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga", "pyg", "rwf", "ugx", "vnd", "vuv", "xaf", "xof", "xpf"];
  function fmtMoney(minor, cur) {
    if (minor == null || !cur) return "";
    const v = ZERO_DEC.includes(cur.toLowerCase()) ? minor : minor / 100;
    try { return new Intl.NumberFormat(locale(), { style: "currency", currency: cur.toUpperCase() }).format(v); } catch (e) { return v + " " + cur.toUpperCase(); }
  }
  function ticketBox(s, film) {
    const tk = tkFor(s.id);
    const head = `<h2>${esc(t("tk.title"))}${TICKETS_TEST ? ` <span class="badge badge-pending">${esc(t("tk.testOnly"))}</span>` : ""}</h2><p class="rsvp-when"><strong>${esc(fmtWhenShort(s.date, tk.time))}</strong>${whereHtml(tk) ? "<br>" + whereHtml(tk) : ""}${hostName(s) ? "<br>" + hostHtml(s) : ""}</p>
      <p><strong>${esc(t("tk.price", { p: fmtMoney(tk.price, tk.currency) }))}</strong>${tk.left != null && tk.left <= 20 && !tk.soldOut ? ` · <span class="hint">${esc(t("tk.left", { n: tk.left }))}</span>` : ""}</p>`;
    let body;
    const next = "/film/" + s.slug + "#tickets";
    // one factual line right above the button (data/film_text.json contentNote; Chad 2026-12-28: "no lecturing")
    const cn = (film || {}).contentNote;
    const note = cn ? `<p class="hint tk-content">${esc(t("tk.content"))} ${esc((lang === "uk" && cn.uk) || cn.en)}</p>` : "";
    const qtySel = (max) => `<select name="qty">${Array.from({ length: max }, (_, i) => `<option value="${i + 1}">${i + 1}</option>`).join("")}</select>`;
    if (tk.soldOut && tk.open) {
      // waiting list (signed-in members; drawn in bindTickets once /me/tickets says where they stand)
      body = ME ? `<p><span class="badge badge-special">${esc(t("tk.soldOut"))}</span></p>${note}<div class="tk-wait"></div>`
        : `<p><span class="badge badge-special">${esc(t("tk.soldOut"))}</span></p><h3>${esc(t("wl.title"))}</h3><p class="hint">${esc(t("wl.help"))}</p>${note}
          <div class="signin-choices"><a class="btn" href="/signin?next=${encodeURIComponent(next)}" data-link>${esc(t("wl.signIn"))}</a>${googleBtn(next)}</div>`;
    } else if (tk.soldOut) body = `<p><span class="badge badge-special">${esc(t("tk.soldOut"))}</span></p>`;
    else if (!tk.open) body = `<p class="hint">${esc(t("tk.closed"))}</p>`;
    else {
      // Members club (Chad 2026-12-04): signed out = a clean sign-in step that comes back to this ticket step;
      // signed in = Step 1 of 2 on OUR page (account name + email, optional Telegram / WhatsApp), Step 2 = Stripe.
      const max = Math.max(1, Math.min(4, tk.left == null ? 4 : tk.left));
      body = !ME ? `<div class="tk-signin"><h3 class="tk-stephead">${esc(t("tk.signinHead"))}</h3><p>${esc(t("tk.membersOnly"))}</p>${note}
          ${AUTHCFG.google ? `<div class="tk-google">${googleBtn(next)}</div>` : ""}
          <p><a href="/signin?next=${encodeURIComponent(next)}" data-link class="${AUTHCFG.google ? "" : "btn btn-big"}">${esc(t("tk.emailCode"))}</a></p></div>`
        : `<div class="tk-buy tk-step1"><h3 class="tk-stephead">${esc(t("tk.step1"))}</h3>
        <label>${esc(t("tk.name"))}<input name="buyerName" autocomplete="name" maxlength="80" required value="${esc(ME.name || "")}"></label>
        <p class="tk-email">${esc(t("tk.emailIs"))} <strong>${esc(ME.email || "")}</strong></p>
        <div class="ra-grid"><label>${esc(t("prof.telegram"))} <span class="hint">${esc(t("tk.optional"))}</span><input name="telegram" maxlength="200" placeholder="@username" value="${esc(ME.telegram || "")}"></label>
        ${waField("tkwa", ME.whatsapp || "")}</div>
        <label class="tk-qty">${esc(t("tk.qty"))} ${qtySel(max)}</label>
        <div class="tk-guests"></div>
        ${note}<p class="hint">${esc(t("tk.nonRefund"))}</p>
        <button class="btn btn-big tk-continue" type="submit">${esc(t("tk.continue"))}</button>
        <p class="hint tk-step2">${esc(t("tk.step2"))}</p></div>`;
    }
    if (ME) body = `<div class="tk-offer"></div>` + body;
    else body += `<p class="tk-have-signin"><a href="/signin?next=${encodeURIComponent(next)}" data-link>${esc(t("tk.cantComeSignIn"))}</a></p>`;
    body += `<p class="hint tk-cine">${esc(t("tk.cinephile", { n: CINE_MIN }))}</p>`;
    return `<form class="card rsvp tickets" id="tickets" data-sid="${esc(s.id)}" data-slug="${esc(s.slug)}" novalidate>${head}<div class="tk-msg" aria-live="polite"></div><div class="tk-mine"></div>${body}</form>`;
  }
  async function bindTickets(slug) {
    const f = view.querySelector("form.tickets");
    const q = new URLSearchParams(location.search);
    if (q.get("ticket")) {
      // back from Stripe Checkout: clean the URL, release the hold on cancel
      history.replaceState(null, "", location.pathname + "#tickets");
      if (q.get("ticket") === "cancelled" && q.get("hold") && f) {
        try { await api("POST", ME ? "/me/tickets/release" : "/public/tickets/release", { screeningId: f.dataset.sid, hold: q.get("hold") }); } catch (e) { /* the 15-minute sweep releases it anyway */ }
        await loadRatings(); render(); setTimeout(() => { const m = view.querySelector(".tk-msg"); if (m) m.innerHTML = `<div class="msg">${esc(t("tk.cancelled"))}</div>`; }, 0);
        return;
      }
    }
    if (!f) return;
    let offer = null;
    if (!ME && q.get("ticket") === "paid") { f.querySelector(".tk-msg").innerHTML = `<div class="msg ok">${esc(t("tk.paidGuest"))}</div>`; f.scrollIntoView(); }
    if (ME) {
      let wl = [];
      const load = async () => { try { const r = await api("GET", "/me/tickets"); wl = (r.waitlist || []).filter((x) => x.screeningId === f.dataset.sid); return r.tickets.filter((x) => x.screeningId === f.dataset.sid); } catch (e) { return []; } };
      let mine = await load();
      // just back from Stripe: the ticket appears when the webhook lands (usually within seconds)
      for (let i = 0; q.get("ticket") === "paid" && i < 8 && !mine.some((x) => x.status === "paid"); i++) { await new Promise((r) => setTimeout(r, 1500)); mine = await load(); }
      const paid = mine.filter((x) => x.status === "paid");
      const n = paid.reduce((a, x) => a + x.qty, 0);
      const box = f.querySelector(".tk-mine"), buy = f.querySelector(".tk-buy");
      if (paid.length) {
        // the buyer's tickets come first; buying more is a small link that opens the form
        box.innerHTML = `<p class="tk-have"><strong>${esc(n === 1 ? t("tk.have1") : t("tk.haveN", { n: n }))}</strong></p>${myTicketList(paid)}
          ${buy ? `<p><button type="button" class="linkish tk-more">${esc(t("tk.more"))}</button></p>` : ""}`;
        if (buy) { buy.hidden = true; box.querySelector(".tk-more").onclick = (e) => { buy.hidden = false; e.target.parentElement.remove(); }; }
      } else if (!mine.length) f.insertAdjacentHTML("beforeend", `<p class="hint tk-nothere">${esc(t("tk.notHere"))}</p>`);
      if (q.get("ticket") === "paid") f.querySelector(".tk-msg").innerHTML = `<div class="msg ok">${esc(t(paid.length ? "tk.paid" : "tk.paidWait"))}</div>`;
      if (q.get("ticket")) f.scrollIntoView();
      const w = wl[0];
      const msg = (h) => { f.querySelector(".tk-msg").innerHTML = h; };
      const leave = async () => {
        if (!confirm(t("wl.confirmLeave"))) return;
        try { await api("POST", "/me/tickets/waitlist", { screeningId: f.dataset.sid, leave: true }); await loadRatings(); render(); } catch (err) { msg(errMsg(err)); }
      };
      if (w && w.status === "offered") {
        // seats held for this member: buy up to the offered number, or pass them on
        offer = w;
        const ob = f.querySelector(".tk-offer");
        const buy = f.querySelector(".tk-buy"); if (buy) buy.remove();
        const wb = f.querySelector(".tk-wait"); if (wb) wb.remove();
        ob.innerHTML = `<h3>${esc(t("wl.offerTitle"))}</h3><p><strong>${esc(t("wl.offer", { n: w.offerQty, d: fmtEpoch(w.offerExpires) }))}</strong></p>
          <div class="tk-buy"><label class="tk-qty">${esc(t("tk.qty"))} <select name="qty">${Array.from({ length: w.offerQty }, (_, i) => `<option value="${i + 1}"${i + 1 === w.offerQty ? " selected" : ""}>${i + 1}</option>`).join("")}</select></label>
          <div class="tk-guests"></div><div class="row-actions"><button class="btn" type="submit">${esc(t("tk.buy"))}</button>
          <button type="button" class="btn btn-ghost" data-decline>${esc(t("wl.decline"))}</button></div><p class="hint">${esc(t("tk.pay"))}</p></div>`;
        ob.querySelector("[data-decline]").onclick = leave;
        if (location.hash === "#tickets") f.scrollIntoView();
      } else {
        const wb = f.querySelector(".tk-wait");
        if (wb && w) {
          wb.innerHTML = `<p><strong>${esc(t("wl.waiting", { p: w.position, n: w.qty }))}</strong></p><p class="hint">${esc(t("wl.help"))}</p>
            <p><button type="button" class="btn btn-small btn-ghost" data-leave>${esc(t("wl.leave"))}</button></p>`;
          wb.querySelector("[data-leave]").onclick = leave;
        } else if (wb) {
          wb.innerHTML = `<h3>${esc(t("wl.title"))}</h3><p class="hint">${esc(t("wl.help"))}</p>
            <div class="row-actions"><label class="tk-qty">${esc(t("wl.seats"))} <select name="wlqty">${[1, 2, 3, 4].map((n) => `<option>${n}</option>`).join("")}</select></label>
            <button type="button" class="btn" data-join>${esc(t("wl.join"))}</button></div>`;
          wb.querySelector("[data-join]").onclick = async (e) => {
            e.target.disabled = true;
            if (!(await clubCheck())) { e.target.disabled = false; return; }
            try { await api("POST", "/me/tickets/waitlist", { screeningId: f.dataset.sid, qty: Number(wb.querySelector("select").value) }); await loadRatings(); render(); }
            catch (err) { e.target.disabled = false; if (clubErr(err)) return; msg(`<div class="msg err">${esc(t(STR.en["wl.err_" + err.code] ? "wl.err_" + err.code : "tk.err"))}</div>`); }
          };
        }
      }
    }
    const sel = f.querySelector("select[name=qty]");
    if (!sel) return;
    const drawGuests = () => {
      const n = Number(sel.value);
      f.querySelector(".tk-guests").innerHTML = Array.from({ length: n - 1 }, (_, i) => `<label>${esc(t("tk.guest", { n: i + 2 }))}<input name="guest" maxlength="80" autocomplete="off"></label>`).join("");
      const sb = f.querySelector("button[type=submit]");
      if (!sb.classList.contains("tk-continue")) sb.textContent = n > 1 ? t("tk.buyN", { n: n }) : t("tk.buy");
    };
    sel.onchange = drawGuests;
    drawGuests();
    bindWa(f);
    f.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = f.querySelector("button[type=submit]"); btn.disabled = true;
      try {
        const body = { screeningId: f.dataset.sid, qty: Number(sel.value), guests: [...f.querySelectorAll("input[name=guest]")].map((x) => x.value) };
        const nm = f.querySelector("input[name=buyerName]");
        if (nm) {
          const stop = (k) => { btn.disabled = false; f.querySelector(".tk-msg").innerHTML = `<div class="msg err">${esc(t(k))}</div>`; };
          if (!nm.value.trim()) { stop("tk.err_name_required"); nm.focus(); return; }
          const wa = waCheck(f.querySelector("[data-wa]"));
          if (!wa.ok) { btn.disabled = false; f.querySelector(".wa-num").focus(); return; }
          Object.assign(body, { buyerName: nm.value.trim(), telegram: f.querySelector("input[name=telegram]").value, whatsapp: wa.value });
        }
        if (offer) body.offer = true;
        const nl = f.querySelector("input[name=newsletter]");
        if (nl) body.newsletter = nl.checked;  // the buyer's choice travels with the order; acted on once paid
        if (!(await clubCheck())) { btn.disabled = false; return; }
        const r = await api("POST", "/me/tickets/checkout", body);
        location.href = r.url;  // Stripe Checkout (hosted)
      } catch (err) {
        btn.disabled = false;
        if (clubErr(err)) return;
        f.querySelector(".tk-msg").innerHTML = `<div class="msg err">${esc(t(STR.en["tk.err_" + err.code] ? "tk.err_" + err.code : "tk.err"))}</div>`;
        if (err.code === "sold_out" || err.code === "sales_closed") { await loadRatings(); }
      }
    });
  }
  const TYPO_DOMAINS = { "gmail.con": "gmail.com", "gmail.co": "gmail.com", "gmail.cm": "gmail.com", "gmail.om": "gmail.com", "gmail.cmo": "gmail.com",
    "gmail.comm": "gmail.com", "gmail.vom": "gmail.com", "gmail.xom": "gmail.com", "gmial.com": "gmail.com", "gmal.com": "gmail.com", "gamil.com": "gmail.com",
    "gnail.com": "gmail.com", "gmaill.com": "gmail.com", "gmil.com": "gmail.com", "gmali.com": "gmail.com", "gmail.ru": "gmail.com", "googlemail.con": "googlemail.com",
    "yahoo.con": "yahoo.com", "yahoo.co": "yahoo.com", "yahoo.cm": "yahoo.com", "yaho.com": "yahoo.com", "yahooo.com": "yahoo.com",
    "hotmail.co": "hotmail.com", "hotmail.con": "hotmail.com", "hotmail.cm": "hotmail.com", "hotmial.com": "hotmail.com", "hotmal.com": "hotmail.com", "hotmai.com": "hotmail.com",
    "outlook.con": "outlook.com", "outlook.co": "outlook.com", "outlok.com": "outlook.com", "icloud.con": "icloud.com", "icloud.co": "icloud.com",
    "iclod.com": "icloud.com", "icoud.com": "icloud.com", "ukr.nt": "ukr.net", "ukr.ner": "ukr.net", "urk.net": "ukr.net", "proton.me.com": "proton.me",
    "protonmail.con": "protonmail.com" };
  // same rules as email_typo() in the API: "name@gmail.con" -> "name@gmail.com", "" if nothing looks wrong
  const emailTypo = (email) => {
    const i = email.lastIndexOf("@");
    if (i < 1) return "";
    const local = email.slice(0, i), dom = email.slice(i + 1);
    let fix = TYPO_DOMAINS[dom] || "";
    if (!fix) { for (const bad of [".con", ".cmo", ".comm", ".vom", ".xom"]) { if (dom.endsWith(bad)) { fix = dom.slice(0, -bad.length) + ".com"; break; } } }
    return fix ? local + "@" + fix : "";
  };
  const fmtEpoch = (sec) => { try { return new Intl.DateTimeFormat(locale(), { timeZone: "Europe/Kyiv", weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(sec * 1000)); } catch (e) { return ""; } };
  function myTicketList(items, waits) {
    const rows = items.map((x) => `<li><a href="/film/${esc(x.slug)}" data-link><strong>${esc(x.title)}</strong></a> · ${esc(fmtWhenShort(x.date, x.time))}${whereHtml(x) ? "<br>" + whereHtml(x) : ""}<br>
      ${esc(x.qty === 1 ? t("tk.qty1") : t("tk.qtyN", { n: x.qty }))} · ${esc(fmtMoney(x.amount, x.currency))} ·
      <span class="badge ${x.status === "paid" ? "badge-ok" : "badge-special"}">${esc(t(x.status === "paid" ? "tk.paidBadge" : "tk.refunded"))}</span>
      ${x.guests.length ? `<br><span class="hint">${esc(t("tk.guests", { g: x.guests.join(", ") }))}</span>` : ""}
      ${x.donated && x.status === "paid" ? `<br><span class="badge badge-ok">${esc(t("tk.donated"))}</span> <span class="hint">${esc(t("tk.donatedHint"))}</span>` : x.resale === "listed" && x.status === "paid" ? `<br><span class="badge badge-pending">${esc(t("tk.released", { s: x.resaleSold, n: x.qty }))}</span> <span class="hint">${esc(t("tk.releasedHint"))}</span>` : ""}
      ${x.canRelease ? `<br><span class="hint">${esc(t("tk.cantComeRule"))}</span> <br><button type="button" class="btn btn-small btn-ghost tk-cant" data-cantcome="${esc(x.orderId)}" data-sid="${esc(x.screeningId)}">${esc(t("tk.cantCome"))}</button>` : ""}</li>`);
    const wrows = (waits || []).map((w) => `<li><a href="/film/${esc(w.slug)}#tickets" data-link><strong>${esc(w.title)}</strong></a> · ${esc(fmtWhenShort(w.date, ""))}<br>
      <span class="badge badge-pending">${esc(t("wl.inList"))}</span> ${esc(w.status === "offered" ? t("wl.offeredShort", { d: fmtEpoch(w.offerExpires) }) : t("wl.waiting", { p: w.position, n: w.qty }))}
      <button type="button" class="linkish" data-wleave="${esc(w.screeningId)}">${esc(t(w.status === "offered" ? "wl.decline" : "wl.leave"))}</button></li>`);
    return `<ul class="am-list tk-list">${wrows.join("")}${rows.join("")}</ul>`;
  }
  // "I can't come" + leave the waiting list, wherever a ticket list is shown (film page, Profile -> My tickets)
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button[data-cantcome], button[data-wleave]");
    if (!b) return;
    e.preventDefault();
    if (b.dataset.cantcome) {
      if (!confirm(t("tk.cantComeConfirm"))) return;
      b.disabled = true;
      try { await api("POST", "/me/tickets/cant-come", { screeningId: b.dataset.sid, orderId: b.dataset.cantcome }); }
      catch (err) { b.disabled = false; alert(t("tk.err")); return; }
    } else {
      if (!confirm(t("wl.confirmLeave"))) return;
      b.disabled = true;
      try { await api("POST", "/me/tickets/waitlist", { screeningId: b.dataset.wleave, leave: true }); }
      catch (err) { b.disabled = false; alert(t("tk.err")); return; }
    }
    await loadRatings(); render();
  });

  // ---------------- RSVPs (private screenings) ----------------
  const fmtKyiv = (v) => { const [d, tm] = String(v || "").split("T"); return d ? fmtLong(d) + (tm ? ", " + tm : "") : ""; };
  function rsvpBox(c, s) {
    const when = (rv) => fmtLong(s.date) + (rv && rv.time ? " · " + t("rv.time", { t: rv.time }) : "");
    if (!ME) {
      return `<section class="card rsvp" id="rsvp"><h2>${esc(t("rv.title"))}</h2><p class="rsvp-when">${esc(when())}</p><p class="hint">${esc(t("rv.help"))}</p>
        <div class="signin-choices"><a class="btn" href="/signin" data-link>${esc(t("rv.signedOut"))}</a>${googleBtn("/film/" + s.slug + "#rsvp")}</div></section>`;
    }
    const rv = c.rsvp[s.id] || {};
    if (rv.guestOf && !rv.status) {
      const g = rv.guestOf, gs = g.status;
      return `<form class="card rsvp" id="rsvp" data-sid="${esc(s.id)}" novalidate><h2>${esc(t("rv.title"))}</h2><p class="rsvp-when">${esc(when(rv))}</p>
        <p><span class="badge ${RV_STATUS[gs] || ""}">${esc(t("rv." + gs))}</span></p>
        <p>${esc(t("po.asGuest", { h: g.name }))}</p><p class="hint">${esc(t(gs === "approved" ? "rv.helpApproved" : "po.asGuestHelp", { h: g.name }))}</p>
        ${gs === "approved" && rv.bring ? bringBox(rv.bring) : ""}
        <div class="row-actions"><button class="btn btn-ghost po-leave" type="button" data-h="${esc(g.name)}">${esc(t("po.leave"))}</button></div>
        <div class="rv-msg" aria-live="polite"></div></form>`;
    }
    const st = rv.status;
    const editable = !st || st === "requested" || st === "waitlist" || st === "cancelled";
    const needName = !(ME.name || "").trim(), needReach = !(ME.telegram || (ME.whatsapp && !ME.whatsappInvalid));
    // Contact rule: display name + Telegram or WhatsApp. Pre-filled from the profile; saved to it with the request.
    const contact = `<fieldset class="rv-contact"><legend>${esc(t("rv.contact"))}</legend>
      <label>${esc(t("prof.name"))}<input name="name" maxlength="80" required autocomplete="nickname" value="${esc(ME.name || "")}"></label>
      <div class="ra-grid"><label>${esc(t("prof.telegram"))}<input name="telegram" maxlength="200" placeholder="@username" value="${esc(ME.telegram || "")}"${needReach ? " required" : ""}></label>
      ${waField("rvwa", ME.whatsapp || "")}</div>
      ${needReach ? `<p class="hint">${esc(t("rv.contactNeed"))}</p>` : ""}</fieldset>`;
    // +1 (Chad 2026-12-12): the guest needs their own account. New request: just a hint. Pending request: a single-use
    // "+1 link" to send them (they join after signing in), or the guest already on it with Remove.
    const guest = editable ? (!st || st === "cancelled" ? `<p class="hint">${esc(t("po.newHint"))}</p>`
      : rv.guest ? `<p>${esc(t("po.guest", { g: rv.guest }))} <button type="button" class="btn btn-small btn-ghost po-remove">${esc(t("po.remove"))}</button></p>`
      : rv.guestToken ? `<div class="po-link"><p class="hint">${esc(t("po.linkHelp"))}</p>
          <p><input class="inv-url po-url" readonly value="${esc(location.origin + "/plusone/" + rv.guestToken)}" onclick="this.select()">
          <button type="button" class="btn btn-small po-copy">${esc(t("po.copy"))}</button>
          <button type="button" class="btn btn-small btn-ghost po-remove">${esc(t("po.cancelLink"))}</button></p><p class="hint">${esc(t("po.waiting"))}</p></div>`
      : `<p><button type="button" class="btn btn-small btn-ghost po-make">${esc(t("po.bring"))}</button></p><p class="hint">${esc(t("po.bringHelp"))}</p>`)
      : (rv.guest ? `<p>${esc(t("rv.guestShown", { g: rv.guest }))} ${st === "approved" ? `<button type="button" class="btn btn-small btn-ghost rv-dropguest">${esc(t("rv.dropGuest"))}</button>` : ""}</p>` : rv.guestDropped ? `<p class="hint">${esc(t("rv.guestDropped", { g: rv.guestDropped }))}</p>` : "");
    const noteField = `<label>${esc(t("rv.note"))}<textarea name="note" maxlength="280" rows="2" aria-describedby="rv-nh">${esc(rv.note || "")}</textarea></label>
      <p class="hint" id="rv-nh">${esc(t("rv.noteHint"))}</p>`;
    let body;
    if (!st || st === "cancelled") {
      body = (st ? `<p><span class="badge ${RV_STATUS[st]}">${esc(t("rv.cancelled"))}</span></p><p class="hint">${esc(t("rv.helpCancelled"))}</p>` : "") + (rv.open ? `<p class="hint">${esc(t("rv.help"))}</p>${contact}${guest}${noteField}
        <div class="row-actions"><button class="btn" type="submit">${esc(t("rv.request"))}</button></div><p class="hint">${esc(t("rv.closes", { d: fmtKyiv(rv.closes) }))}</p>`
        : `<p class="hint">${esc(t("rv.closed"))}</p>`);
    } else {
      const help = { requested: "rv.helpRequested", waitlist: "rv.helpWaitlist", approved: "rv.helpApproved", declined: "rv.helpDeclined" }[st];
      body = `<p><span class="badge ${RV_STATUS[st] || ""}">${esc(t("rv." + st))}</span></p><p class="hint">${esc(t(help))}</p>
        ${st === "approved" && rv.bring ? bringBox(rv.bring) : ""}
        ${st === "declined" ? "" : `${guest}${noteField}<div class="row-actions"><button class="btn btn-ghost" type="submit">${esc(t(editable ? "rv.save" : "rv.saveNote"))}</button>
        <button class="btn btn-ghost rv-cancel" type="button">${esc(t("rv.cancel"))}</button></div>`}`;
    }
    return `<form class="card rsvp" id="rsvp" data-sid="${esc(s.id)}" data-new="${st && st !== "cancelled" ? 0 : 1}" data-edit="${editable ? 1 : 0}" novalidate>
      <h2>${esc(t("rv.title"))}</h2><p class="rsvp-when">${esc(when(rv))}</p>${body}<div class="rv-msg" aria-live="polite"></div></form>`;
  }
  // "What to bring" (approved guests of a private screening): one pick each; picked items vanish for everyone else.
  const L = (x, k) => (lang === "uk" ? x[k + "Uk"] || x.uk : x[k + "En"] || x.en);
  function bringBox(b) {
    const label = (x) => (lang === "uk" ? x.uk : x.en);
    const groups = [];
    b.items.filter((x) => x.id !== b.mine).forEach((x) => { const g = L(x, "cat"); let e = groups.find((y) => y.g === g); if (!e) groups.push(e = { g: g, items: [] }); e.items.push(x); });
    const list = groups.length ? `<div class="br-list">${groups.map((g) => `<fieldset class="br-cat"><legend>${esc(g.g)}</legend>
        ${g.items.map((x) => `<label class="check"><input type="radio" name="bringItem" value="${esc(x.id)}"> ${esc(label(x))}</label>`).join("")}</fieldset>`).join("")}
        <div class="row-actions"><button type="button" class="btn btn-small br-pick">${esc(t("br.pick"))}</button>
        ${b.mine ? `<button type="button" class="btn btn-small btn-ghost br-none">${esc(t("br.none"))}</button>` : ""}</div></div>`
      : `<p class="hint">${esc(t("br.allTaken"))}</p>`;
    return `<div class="bring" id="bring"><h3>${esc(t("br.title"))}</h3>
      ${b.note ? `<p class="br-note">${esc(b.note)}</p>` : ""}
      ${b.mine ? `<p class="br-mine"><strong>${esc(t("br.mine", { i: lang === "uk" ? b.mineUk : b.mineEn }))}</strong>
        ${groups.length ? `<button type="button" class="linkish br-change">${esc(t("br.change"))}</button>` : ""}</p><div class="br-more" hidden>${list}</div>`
        : `<p class="hint">${esc(t("br.ask"))}</p>${list}`}
      <div class="br-msg" aria-live="polite"></div></div>`;
  }
  function bindRsvp(c) {
    bindWa(view);
    view.querySelectorAll("form.rsvp:not(.tickets)").forEach((f) => {  // the ticket form shares the card styling only
      const sid = f.dataset.sid;
      const msg = (k) => { f.querySelector(".rv-msg").innerHTML = `<div class="msg err">${esc(t(k))}</div>`; };
      if (f.guest) f.guest.onchange = () => { const g = f.querySelector(".rv-guest"); g.hidden = !f.guest.checked; f.guestName.required = f.guest.checked; if (f.guest.checked) f.guestName.focus(); };
      const send = async (body) => {
        f.querySelectorAll("button").forEach((b) => { b.disabled = true; });
        try {
          const r = await api("POST", "/me/rsvp", Object.assign({ screeningId: sid }, body));
          c.rsvp = r.rsvp || c.rsvp;
          if (body.name !== undefined) { try { ME = (await api("GET", "/me")).member; } catch (e2) { /* keep */ } }
          render();
        } catch (e) {
          if (e.code === "rsvp_closed" || e.code === "declined") { CAT = null; render(); return; }
          if (clubErr(e)) { f.querySelectorAll("button").forEach((b) => { b.disabled = false; }); return; }
          msg({ bad_whatsapp: "prof.badWhatsapp", name_required: "dn.required" }[e.code] || (STR.en["rv.err_" + e.code] ? "rv.err_" + e.code : "rv.err"));
          f.querySelectorAll("button").forEach((b) => { b.disabled = false; });
        }
      };
      f.addEventListener("submit", async (e) => {
        e.preventDefault();
        const body = { note: f.note ? f.note.value : "" };
        if (f.dataset.new === "1") {
          const wa = waCheck(f.querySelector("[data-wa]"));
          if (!wa.ok) { f.querySelector(".wa-num").focus(); return; }
          Object.assign(body, { name: f.name.value, telegram: f.telegram.value, whatsapp: wa.value });
          if (!body.name.trim()) { msg("dn.required"); f.name.focus(); return; }
          if (!body.telegram.trim() && !body.whatsapp.trim()) { msg("rv.contactNeed"); f.telegram.focus(); return; }
          if (!(await clubCheck())) return;
        }
        if (f.dataset.edit === "1" && f.guest) {
          body.guest = f.guest.checked; body.guestName = f.guestName.value;
          if (body.guest && !body.guestName.trim()) { msg("rv.err_guest_name_required"); f.guestName.focus(); return; }
        }
        send(body);
      });
      const bx = f.querySelector(".bring");
      if (bx) {
        const pickSend = async (item) => {
          bx.querySelectorAll("button").forEach((b) => { b.disabled = true; });
          try { const r = await api("POST", "/me/bring", { screeningId: sid, item: item }); c.rsvp = r.rsvp || c.rsvp; render(); }
          catch (e) {
            bx.querySelector(".br-msg").innerHTML = `<div class="msg err">${esc(t(e.code === "taken" ? "br.err_taken" : "br.err"))}</div>`;
            if (e.code === "taken") { try { c.rsvp = (await api("GET", "/me/private-screenings")).rsvp; } catch (e2) { /* keep */ } setTimeout(render, 1500); }
            else bx.querySelectorAll("button").forEach((b) => { b.disabled = false; });
          }
        };
        const pb = bx.querySelector(".br-pick");
        if (pb) pb.onclick = () => { const x = bx.querySelector("input[name=bringItem]:checked"); if (!x) { bx.querySelector(".br-msg").innerHTML = `<div class="msg err">${esc(t("br.choose"))}</div>`; return; } pickSend(x.value); };
        const nb = bx.querySelector(".br-none");
        if (nb) nb.onclick = () => pickSend("");
        const cb = bx.querySelector(".br-change");
        if (cb) cb.onclick = () => { bx.querySelector(".br-more").hidden = false; cb.hidden = true; };
        if (location.hash === "#bring" && !bx.dataset.scrolled) { bx.dataset.scrolled = "1"; bx.scrollIntoView(); }
      }
      const poErr = (e) => { f.querySelector(".rv-msg").innerHTML = `<div class="msg err">${esc(t(STR.en["po.err_" + e.code] ? "po.err_" + e.code : "po.err"))}</div>`; f.querySelectorAll("button").forEach((b) => { b.disabled = false; }); };
      const pm = f.querySelector(".po-make");
      if (pm) pm.onclick = async () => {
        pm.disabled = true;
        try { const r = await api("POST", "/me/rsvp-guest-link", { screeningId: sid }); c.rsvp = r.rsvp || c.rsvp; render(); } catch (e) { poErr(e); }
      };
      const pc = f.querySelector(".po-copy");
      if (pc) pc.onclick = async () => {
        const u = f.querySelector(".po-url");
        try { await navigator.clipboard.writeText(u.value); } catch (e) { u.select(); document.execCommand && document.execCommand("copy"); }
        f.querySelector(".rv-msg").innerHTML = `<div class="msg ok">${esc(t("po.copied"))}</div>`;
      };
      f.querySelectorAll(".po-remove").forEach((x) => { x.onclick = () => { if (confirm(t("po.confirmRemove"))) send({ note: f.note ? f.note.value : "", guest: false, guestName: "" }); }; });
      const pl = f.querySelector(".po-leave");
      if (pl) pl.onclick = async () => {
        if (!confirm(t("po.confirmLeave", { h: pl.dataset.h }))) return;
        pl.disabled = true;
        try { const r = await api("POST", "/me/plusone", { screeningId: sid, leave: true }); c.rsvp = r.rsvp || c.rsvp; CAT = null; render(); } catch (e) { poErr(e); }
      };
      const dg = f.querySelector(".rv-dropguest");
      if (dg) dg.onclick = () => { if (confirm(t("rv.confirmDropGuest"))) send({ note: f.note ? f.note.value : "", guest: false, guestName: "" }); };
      const cx = f.querySelector(".rv-cancel");
      if (cx) cx.onclick = () => { if (confirm(t("rv.confirmCancel"))) send({ cancel: true }); };
    });
  }
  function bringAdmin(d) {
    const b = d.bring || { items: {}, custom: {}, note: "", left: {}, claims: [], catalog: [] };
    const nm = (x) => (lang === "uk" ? x.uk : x.en);
    const asked = Object.values(b.items).filter((q) => q > 0).length;
    const left = (id) => (b.items[id] ? ` <span class="hint">${esc(t("bra.left", { n: b.left[id] || 0 }))}</span>` : "");
    const customRows = Object.entries(b.custom).map(([id, lab]) => ({ id: id, lab: lab, q: b.items[id] || 1 })).concat([{ id: "", lab: "", q: 1 }, { id: "", lab: "", q: 1 }]);
    return `<details class="bra" data-d="bring"><summary>${esc(t("bra.title"))}${asked ? ` <span class="hint">· ${esc(t("bra.count", { n: asked }))} · ${b.claims.length}/${Object.values(b.items).reduce((a, q) => a + q, 0)}</span>` : ""}</summary>
      <p class="hint">${esc(t("bra.help"))}</p>
      <form class="stack bra-form">
        <label>${esc(t("bra.note"))}<textarea name="note" rows="2" maxlength="600" placeholder="${esc(t("bra.notePh"))}">${esc(b.note)}</textarea></label>
        <div class="bra-cats">${b.catalog.map((c) => `<fieldset class="br-cat"><legend>${esc(nm(c))}</legend>${c.items.map((x) => `<div class="bra-row">
          <label class="check"><input type="checkbox" class="bra-on" data-id="${esc(x.id)}"${b.items[x.id] ? " checked" : ""}> ${esc(nm(x))}</label>
          <input type="number" class="bra-q" data-id="${esc(x.id)}" min="1" max="6" value="${b.items[x.id] || 1}" aria-label="${esc(t("bra.qty"))}">${left(x.id)}</div>`).join("")}</fieldset>`).join("")}
          <fieldset class="br-cat"><legend>${esc(t("bra.custom"))}</legend>${customRows.map((x) => `<div class="bra-row">
            <input class="bra-cl" data-id="${esc(x.id)}" maxlength="60" placeholder="${esc(t("bra.customPh"))}" value="${esc(x.lab)}">
            <input type="number" class="bra-cq" min="1" max="6" value="${x.q}" aria-label="${esc(t("bra.qty"))}">${x.id ? left(x.id) : ""}</div>`).join("")}</fieldset></div>
        <div><button class="btn btn-small" type="submit">${esc(t("bra.save"))}</button></div></form>
      <h3>${esc(t("bra.who"))}</h3>${b.claims.length ? `<ul class="bra-who">${b.claims.map((x) => `<li><strong>${esc(x.label)}</strong> · <a href="/member/${esc(x.pid)}" data-link>${esc(x.name)}</a>${x.internalName && x.internalName !== x.name ? ` <span class="hint">(${esc(x.internalName)})</span>` : ""}</li>`).join("")}</ul>` : `<p class="hint">${esc(t("bra.nobody"))}</p>`}
    </details>`;
  }
  // Invite-only private screenings: the invite list (admin only; adding / removing sends nothing).
  function inviteAdmin(d) {
    if (!d.inviteOnly || d.past) return "";
    const list = (d.invited || []).map((m) => `<li class="ra-walk-row">${adminPic(m, "avatar-xs")}
      ${m.pid ? `<a href="/member/${esc(m.pid)}" data-link><strong>${esc(m.name || m.internalName || "—")}</strong></a>` : `<strong>${esc(m.name || m.internalName || "—")}</strong>`}
      ${realName(m)} <span class="hint">${esc(m.telegram || "")}</span>
      <button type="button" class="btn btn-small btn-ghost inv-del" data-sub="${esc(m.sub)}">${esc(t("inv.remove"))}</button></li>`).join("");
    return `<details class="inv-box" data-d="invite"><summary><strong>${esc(t("inv.title"))}</strong> · ${esc(t("inv.count", { n: (d.invited || []).length }))}</summary>
      <p class="hint">${esc(t("inv.help"))}</p>
      ${d.inviteToken ? `<p class="hint">${esc(t("inv.plink"))}</p>
      <p><input class="inv-url" readonly value="${esc(location.origin + (/^[a-z0-9-]+$/.test(d.inviteToken) ? "/" : "/invite/") + d.inviteToken)}" onclick="this.select()">
        <button type="button" class="btn btn-small inv-copy">${esc(t("inv.copy"))}</button>
        <button type="button" class="btn btn-small btn-ghost inv-reset">${esc(t("inv.reset"))}</button></p>
      <form class="inv-namef row-actions"><label>${esc(t("inv.name"))} <input name="linkname" maxlength="40" pattern="[a-z0-9][a-z0-9-]{3,39}" placeholder="christmas-feast-2026"></label>
        <button class="btn btn-small btn-ghost" type="submit">${esc(t("inv.nameSave"))}</button></form>` : ""}
      ${list ? `<ul class="ra-walks">${list}</ul>` : `<p class="hint">${esc(t("inv.none"))}</p>`}
      <label>${esc(t("inv.search"))}<input class="inv-q" type="search" autocomplete="off"></label><ul class="inv-res host-results"></ul></details>`;
  }

  function rsvpAdmin(box, d) { keepOpen(box, () => rsvpAdminDraw(box, d)); }
  function rsvpAdminDraw(box, d) {
    const fold = box.closest("details.scr");
    if (fold) fold.querySelector("summary").innerHTML = lineR(d);  // Admin -> Intermission: keep the row above in step
    const cf = d.conf;
    const key = (r) => r.sub;
    const count = cf.seats != null ? t("ra.seatsOf", { n: d.seatsTaken, m: cf.seats }) : t("ra.seatsN", { n: d.seatsTaken });
    // Compact request cards (no table): fits the page width at any size, no sideways scroll.
    const line = (cls, href, label, text, ext) => `<a class="ra-c ${cls}" href="${esc(href)}"${ext ? ' target="_blank" rel="noopener"' : ""} title="${esc(text)}"><span class="ra-cl">${esc(label)}</span> <span class="ra-cv">${esc(text)}</span></a>`;
    const contact = (r) => [r.telegram ? line("ra-tg", "https://t.me/" + r.telegram.slice(1), "Telegram", r.telegram, true) : "",
      r.whatsapp ? line("ra-wa" + (r.whatsappInvalid ? " ra-bad" : ""), "https://wa.me/" + r.whatsapp.replace(/\D/g, ""), "WhatsApp", r.whatsappDisplay || r.whatsapp, true)
        + (r.whatsappInvalid ? `<span class="badge badge-bad">${esc(t("wa.check"))}</span>` : "") : "",
      r.email ? line("ra-em", "mailto:" + r.email, "Email", r.email, false) : ""].join("");
    const actions = (r) => d.past
      ? (r.status === "approved" ? `<label class="check inline"><input type="checkbox" class="ra-att" data-k="${esc(key(r))}"${r.noShow ? "" : " checked"}> ${esc(t("ra.attended"))}</label>` : "")
      : [(r.status === "approved" || r.status === "cancelled") ? partySel(r) : "",
        r.status !== "approved" && r.status !== "cancelled" ? `<button type="button" class="btn btn-small" data-one="approve" data-k="${esc(key(r))}">${esc(t("ra.approve"))}</button>` : "",
        r.guest && r.status !== "approved" ? `<button type="button" class="btn btn-small btn-ghost" data-one="approve_solo" data-k="${esc(key(r))}">${esc(t("ra.approveSolo"))}</button>` : "",
        r.status !== "declined" && r.status !== "cancelled" ? `<button type="button" class="btn btn-small btn-ghost" data-one="decline" data-k="${esc(key(r))}">${esc(t("ra.decline"))}</button>` : "",
        ["hold", "vip"].map((tr) => `<button type="button" class="btn btn-small ${r.tier === tr ? "" : "btn-ghost"} ra-tier" data-k="${esc(key(r))}" data-tier="${r.tier === tr ? "" : tr}" title="${esc(t("ra.tierHelp_" + tr))}">${esc(t(r.tier === tr ? "ra.tierOff_" + tr : "ra.tier_" + tr))}</button>`).join("")].join("");
    const partySel = (r) => { const cur = r.status === "cancelled" ? 0 : r.guest ? 2 : 1, max = (r.guest || r.guestDropped) ? 2 : 1;
      return `<label class="ra-party">${esc(t("ra.party"))} <select class="ra-psel" data-k="${esc(key(r))}">${[0, 1, 2].filter((n) => n <= max).map((n) =>
        `<option value="${n}"${n === cur ? " selected" : ""}>${n ? n : esc(t("ra.party0"))}</option>`).join("")}</select></label>`; };
    const going = d.requests.filter((r) => r.status === "approved" && !r.noShow).map((r) => ({ name: r.name || r.internalName, whatsapp: r.whatsappInvalid ? "" : r.whatsapp, telegram: r.telegram, email: r.email }))
      .concat((d.walkins || []).filter((w) => w.seats > 0).map((w) => ({ name: w.name, whatsapp: w.whatsappInvalid ? "" : w.whatsapp, telegram: w.telegram, email: w.email })));
    const walkRows = (d.walkins || []).map((w) => `<li class="ra-walk-row"><strong>${esc(w.name)}</strong>
      <span class="hint">${esc([w.telegram, w.whatsappDisplay || w.whatsapp, w.email].filter(Boolean).join(" · "))}</span>
      ${d.past ? `<span>${w.seats}</span>` : `<label class="ra-party">${esc(t("ra.party"))} <select class="ra-wsel" data-w="${esc(w.id)}">${[0, 1, 2, 3, 4, 5, 6].map((n) => `<option value="${n}"${n === w.seats ? " selected" : ""}>${n ? n : esc(t("ra.party0"))}</option>`).join("")}</select></label>
      <button type="button" class="btn btn-small btn-ghost ra-wdel" data-w="${esc(w.id)}" data-n="${esc(w.name)}">${esc(t("ra.remove"))}</button>`}</li>`).join("");
    const extra = d.past ? (walkRows ? `<h3>${esc(t("ra.walkins"))}</h3><ul class="ra-walks">${walkRows}</ul>` : "") : `
      <p class="hint">${esc(t("ra.partyHelp"))}</p>
      ${walkRows ? `<h3>${esc(t("ra.walkins"))}</h3><ul class="ra-walks">${walkRows}</ul>` : ""}
      <details class="ra-addbox" data-d="add"><summary>${esc(t("ra.add"))}</summary>
        <label>${esc(t("ra.addSearch"))}<input class="ra-q" type="search" autocomplete="off"></label><ul class="ra-qres host-results"></ul>
        <p class="hint">${esc(t("ra.walkHelp"))}</p>
        <form class="ra-walkf stack"><div class="ra-grid"><label>${esc(t("ra.walkName"))}<input name="name" maxlength="80" required></label>
          <label>${esc(t("ra.party"))}<input name="seats" type="number" min="1" max="6" value="1"></label></div>
          <div class="ra-grid"><label>${esc(t("prof.telegram"))}<input name="telegram" maxlength="200" placeholder="@username"></label>
          <label>${esc(t("ra.walkWa"))}<input name="whatsapp" maxlength="40" placeholder="+380…"></label>
          <label>Email<input name="email" type="email" maxlength="200"></label></div>
          <div><button class="btn btn-small" type="submit">${esc(t("ra.walkAdd"))}</button></div></form></details>
      <details class="ra-msgbox" data-d="msg"><summary>${esc(t("ra.msgTitle"))}</summary>
        ${going.length ? `<p class="hint">${esc(t("ra.msgHelp"))}</p>
        ${d.bring && Object.keys(d.bring.items || {}).length ? `<div><button type="button" class="btn btn-small btn-ghost bra-insert">${esc(t("bra.insert"))}</button></div>` : ""}
        <textarea class="ra-mtext" rows="3" maxlength="2000" placeholder="${esc(t("ra.msgPh"))}"></textarea>
        <ul class="ra-mlist">${going.map((g, i) => `<li><strong>${esc(g.name || "—")}</strong>
          ${g.whatsapp ? `<button type="button" class="btn btn-small ra-mwa" data-wa="${esc(g.whatsapp.replace(/\D/g, ""))}">WhatsApp</button>
            <a class="hint ra-web ra-mwaapp" href="whatsapp://send?phone=${esc(g.whatsapp.replace(/\D/g, ""))}">${esc(t("ra.msgApp"))}</a>` : ""}
          ${g.telegram ? `<button type="button" class="btn btn-small btn-ghost ra-mtg" data-tg="${esc(g.telegram.slice(1))}">${esc(t("ra.msgCopy"))}</button>
            <a class="hint ra-web ra-mtgapp" href="tg://resolve?domain=${esc(g.telegram.slice(1))}">${esc(t("ra.msgApp"))}</a>` : ""}
          <span class="ra-done" hidden>✓ ${esc(t("ra.msgDone"))}</span>
          ${g.email ? "" : `<span class="hint">${esc(t("ra.msgNoEmail"))}</span>`}</li>`).join("")}</ul>
        <div><button type="button" class="btn btn-small ra-memail">${esc(t("ra.msgEmail", { n: going.filter((g) => g.email).length }))}</button></div>`
        : `<p class="hint">${esc(t("ra.msgNone"))}</p>`}</details>`;
    const rows = d.requests.map((r) => `<li class="ra-req">
      <div class="ra-x">${d.past ? "" : `<input type="checkbox" class="rax" value="${esc(key(r))}" aria-label="${esc(r.name || r.email)}">`}</div>
      <div class="ra-who">${adminPic(r, "avatar-sm")}<div class="ra-who-t">
        ${r.pid ? `<a class="ra-name" href="/member/${esc(r.pid)}" data-link>${esc(r.name || r.internalName || "—")}</a>` : `<span class="ra-name">${esc(r.name || r.internalName || "—")}</span>`}
        ${realName(r)}
        ${r.tier ? `<span class="badge ${r.tier === "vip" ? "badge-ok" : "badge-special"}">${esc(t("ra.tier_" + r.tier))}</span>` : ""}
        ${r.guest && r.guestMember ? `<strong class="ra-guest">${esc(t("ra.guestLinked", { g: "" }))}<a href="/member/${esc(r.guestMember.pid)}" data-link>${esc(r.guestMember.name || r.guest)}</a></strong>${realName(r.guestMember)}`
          : r.guest ? `<strong class="ra-guest">${esc(t("ra.guest", { g: r.guest }))}</strong>` : r.guestDropped ? `<s class="hint">${esc(t("ra.guest", { g: r.guestDropped }))}</s>` : ""}
        ${r.guestLinkOut ? `<span class="hint">${esc(t("ra.guestLinkOut"))}</span>` : ""}
        <span class="hint">${esc(t("ra.credits"))}: ${r.credits}</span></div></div>
      <div class="ra-contact">${contact(r) || "—"}${r.guestMember && r.guest && contact(r.guestMember) ? `<div class="hint">+1: ${contact(r.guestMember)}</div>` : ""}</div>
      <div class="ra-note">${r.note ? esc(r.note) : `<span class="hint">—</span>`}</div>
      <div class="ra-st"><span class="badge ${RV_STATUS[r.shown] || ""}">${esc(t("rv." + r.shown))}</span><span class="hint">${esc(fmtShort(r.at.slice(0, 10)))}</span></div>
      ${r.decisionNote ? `<div class="hint ra-dnote">${esc(t("ra.noteSent"))}: “${esc(r.decisionNote)}”</div>` : ""}
      <div class="ra-act">${actions(r)}</div></li>`).join("");
    box.innerHTML = `<div class="card rsvp-adm">
      <h2 class="ra-title">${d.slug ? `<a href="/film/${esc(d.slug)}" data-link>${esc(d.title)}</a>` : esc(d.title)} <span class="hint">${esc(fmtLong(d.date))}${cf.time ? ", " + esc(cf.time) : ""}</span></h2>
      <p><strong>${esc(count)}</strong> · ${esc(t("ra.requests", { n: d.requests.length }))} · ${esc(t(d.past ? "ra.past" : d.open ? "ra.open" : "ra.closed"))}</p>
      ${fold && d.slug ? `<p class="scr-film"><a href="/film/${esc(d.slug)}" data-link>${esc(t("adm.film"))} →</a></p>` : ""}
      ${d.past ? `<p class="hint">${esc(t("ra.attHelp"))}</p>` : ""}
      ${d.requests.length ? `${d.past ? "" : `<div class="row-actions"><button type="button" class="btn btn-small" data-bulk="approve">${esc(t("ra.approveSel"))}</button>
        <button type="button" class="btn btn-small btn-ghost" data-bulk="decline">${esc(t("ra.declineSel"))}</button>
        <label class="check inline"><input type="checkbox" class="ra-mail" checked> ${esc(t("ra.email"))}</label></div>
        <details class="ra-notefold" data-d="note"><summary>${esc(t("ra.noteOpen"))}</summary><label class="ra-notebox">${esc(t("ra.note"))}<textarea class="ra-dn" rows="2" maxlength="600" placeholder="${esc(t("ra.notePh"))}"></textarea></label>
        <p class="hint">${esc(t("ra.noteHelp"))}</p></details>`}
        ${d.past ? "" : `<label class="check inline ra-allrow"><input type="checkbox" class="ra-all"> ${esc(t("ra.selectAll"))}</label>`}
        <ul class="ra-list">${rows}</ul>`
        : `<p class="hint">${esc(t("ra.noRequests"))}</p>`}
      <div class="ra-msg" aria-live="polite"></div>
      ${extra}
      ${inviteAdmin(d)}
      ${d.past ? "" : bringAdmin(d)}
      ${morningBlock(d)}
      <details data-d="conf"><summary>${esc(t("ra.settings"))}</summary>
        <form class="stack ra-conf">
          <div class="ra-grid"><label>${esc(t("ra.seats"))}<input name="seats" type="number" min="0" max="500" value="${cf.seats == null ? "" : cf.seats}"></label>
          <label>${esc(t("ra.time"))}<input name="time" type="time" value="${esc(cf.time)}"></label>
          <label>${esc(t("ra.closes"))}<input name="closes" type="datetime-local" value="${esc(cf.closesSet ? cf.closes : "")}" placeholder="${esc(cf.closes)}"></label></div>
          <label>${esc(t("ra.details"))}<textarea name="details" rows="4" maxlength="1500" aria-describedby="ra-dh-${esc(d.screeningId)}">${esc(cf.details)}</textarea></label>
          <p class="hint" id="ra-dh-${esc(d.screeningId)}">${esc(t("ra.detailsHelp"))}${cf.details ? "" : " " + esc(t("ra.noDetails"))}</p>
          <p class="hint">${esc(t("ra.link"))}: ${esc(location.origin)}/intermission</p>
          <div><button class="btn" type="submit">${esc(t("ra.save"))}</button></div>
        </form></details></div>`;
    const msg = box.querySelector(".ra-msg");
    const reload = async (note) => { const r = await api("GET", "/admin/rsvps?sid=" + encodeURIComponent(d.screeningId)); rsvpAdmin(box, r.screenings[0]); if (note) box.querySelector(".ra-msg").innerHTML = note; };
    bindMorning(box, d, reload, (h) => { msg.innerHTML = h; });
    const decide = async (action, subs) => {
      if (!subs.length) return;
      const mail = box.querySelector(".ra-mail");
      try {
        const dn = box.querySelector(".ra-dn");
        const body = { action: action, email: !mail || mail.checked, items: subs.map((sub) => ({ sub: sub, screeningId: d.screeningId })) };
        if (dn && dn.value.trim() && !["noshow", "attended"].includes(action)) body.note = dn.value.trim();
        const r = await api("POST", "/admin/rsvps", body);
        await reload(okMsg("ra.done", { n: r.done, e: r.mailed }));
      } catch (e) { msg.innerHTML = errMsg(e); }
    };
    const all = box.querySelector(".ra-all");
    if (all) all.onchange = () => box.querySelectorAll(".rax").forEach((x) => { x.checked = all.checked; });
    box.querySelectorAll("button[data-bulk]").forEach((b) => { b.onclick = () => decide(b.dataset.bulk, [...box.querySelectorAll(".rax:checked")].map((x) => x.value)); });
    box.querySelectorAll("button[data-one]").forEach((b) => { b.onclick = () => decide(b.dataset.one, [b.dataset.k]); });
    box.querySelectorAll(".ra-att").forEach((x) => { x.onchange = () => decide(x.checked ? "attended" : "noshow", [x.dataset.k]); });
    const post = async (path, body, ok) => {
      try { const r = await api("POST", path, Object.assign({ screeningId: d.screeningId }, body)); rsvpAdmin(box, r); box.querySelector(".ra-msg").innerHTML = okMsg(ok); }
      catch (e) { msg.innerHTML = errMsg(e); }
    };
    box.querySelectorAll(".ra-tier").forEach((x) => { x.onclick = async () => {
      try { await api("POST", "/admin/rsvp-tier", { sub: x.dataset.k, tier: x.dataset.tier }); await reload(okMsg("ra.changed")); }
      catch (e) { msg.innerHTML = errMsg(e); }
    }; });
    const invite = async (sub, on) => {
      try { await api("POST", "/admin/rsvp-invite", { screeningId: d.screeningId, sub: sub, invite: on }); await reload(okMsg(on ? "inv.added" : "inv.removed")); }
      catch (e) { msg.innerHTML = errMsg(e); }
    };
    box.querySelectorAll(".inv-del").forEach((x) => { x.onclick = () => invite(x.dataset.sub, false); });
    const icp = box.querySelector(".inv-copy");
    if (icp) icp.onclick = async () => { const u = box.querySelector(".inv-url"); try { await navigator.clipboard.writeText(u.value); msg.innerHTML = okMsg("inv.copied"); } catch (e) { u.select(); } };
    const inf = box.querySelector(".inv-namef");
    if (inf) inf.addEventListener("submit", async (e) => {
      e.preventDefault();
      try { await api("POST", "/admin/rsvp-invite-link", { screeningId: d.screeningId, name: inf.linkname.value.trim().toLowerCase() }); await reload(okMsg("inv.nameSaved")); }
      catch (err) { msg.innerHTML = errMsg(err); }
    });
    const irs = box.querySelector(".inv-reset");
    if (irs) irs.onclick = async () => {
      if (!confirm(t("inv.resetConfirm"))) return;
      try { await api("POST", "/admin/rsvp-invite-link", { screeningId: d.screeningId, reset: true }); await reload(okMsg("inv.reset_ok")); }
      catch (e) { msg.innerHTML = errMsg(e); }
    };
    const iq = box.querySelector(".inv-q");
    if (iq) {
      let iqn = 0;
      iq.oninput = async () => {
        const v = iq.value.trim(), n = ++iqn, ul = box.querySelector(".inv-res");
        if (v.length < 2) { ul.innerHTML = ""; return; }
        try {
          const r = await api("GET", "/admin/member-search?q=" + encodeURIComponent(v));
          if (n !== iqn) return;
          const have = new Set((d.invited || []).map((m) => m.sub));
          ul.innerHTML = r.members.length ? r.members.map((m) => `<li><button type="button" class="host-pick inv-pick" data-sub="${esc(m.sub)}"${have.has(m.sub) ? " disabled" : ""}>
            ${avatarImg(m.avatar, "avatar-xs")} ${esc(m.name || "—")}${m.internalName && m.internalName !== m.name ? ` <span class="hint">(${esc(m.internalName)})</span>` : ""}
            <span class="hint">${esc([m.email, m.telegram].filter(Boolean).join(" · "))}</span> · ${esc(t("inv.add"))}</button></li>`).join("") : `<li class="hint">${esc(t("ra.addNone"))}</li>`;
          ul.querySelectorAll(".inv-pick").forEach((b) => { b.onclick = () => invite(b.dataset.sub, true); });
        } catch (e) { /* ignore */ }
      };
    }
    box.querySelectorAll(".ra-psel").forEach((x) => { x.onchange = () => post("/admin/rsvp-party", { sub: x.dataset.k, size: +x.value }, "ra.changed"); });
    box.querySelectorAll(".ra-wsel").forEach((x) => { x.onchange = () => post("/admin/rsvp-party", { walkinId: x.dataset.w, size: +x.value }, "ra.changed"); });
    box.querySelectorAll(".ra-wdel").forEach((x) => { x.onclick = () => { if (confirm(t("ra.confirmRemove", { n: x.dataset.n }))) post("/admin/rsvp-party", { walkinId: x.dataset.w, delete: true }, "ra.changed"); }; });
    const q = box.querySelector(".ra-q");
    if (q) {
      let qn = 0;
      q.oninput = async () => {
        const v = q.value.trim(), n = ++qn, ul = box.querySelector(".ra-qres");
        if (v.length < 2) { ul.innerHTML = ""; return; }
        try {
          const r = await api("GET", "/admin/member-search?q=" + encodeURIComponent(v));
          if (n !== qn) return;
          ul.innerHTML = r.members.length ? r.members.map((m) => `<li><button type="button" class="host-pick ra-pick" data-sub="${esc(m.sub)}">
            ${avatarImg(m.avatar, "avatar-xs")} ${esc(m.name || "—")}${m.internalName && m.internalName !== m.name ? ` <span class="hint">(${esc(m.internalName)})</span>` : ""}
            <span class="hint">${esc([m.email, m.telegram].filter(Boolean).join(" · "))}</span> · ${esc(t("ra.addMember"))}</button></li>`).join("") : `<li class="hint">${esc(t("ra.addNone"))}</li>`;
          ul.querySelectorAll(".ra-pick").forEach((b) => { b.onclick = () => post("/admin/rsvp-add", { sub: b.dataset.sub }, "ra.added"); });
        } catch (e) { /* ignore */ }
      };
    }
    const wf = box.querySelector(".ra-walkf");
    if (wf) wf.addEventListener("submit", (e) => {
      e.preventDefault();
      post("/admin/rsvp-add", { name: wf.name.value, seats: +wf.seats.value || 1, telegram: wf.telegram.value, whatsapp: wf.whatsapp.value, email: wf.email.value }, "ra.added");
    });
    const mt = box.querySelector(".ra-mtext");
    if (mt) {
      // Chad uses WhatsApp Web and Telegram Web in browser tabs (2026-12-12). Each button opens the chat in ONE named tab per
      // service that is reused for every guest (no pile of new tabs). The small "app" link opens the desktop app instead.
      const openTab = (url, name) => { const w = window.open(url, name); if (w) { try { w.focus(); } catch (e) { /* ignore */ } } };
      const done = (b) => { const li = b.closest("li"); if (!li) return; li.classList.add("ra-sent"); const m = li.querySelector(".ra-done"); if (m) m.hidden = false; };
      const sync = () => box.querySelectorAll(".ra-mwaapp").forEach((a) => { a.href = a.href.split("&")[0] + (mt.value.trim() ? "&text=" + encodeURIComponent(mt.value.trim()) : ""); });
      mt.oninput = sync;
      box.querySelectorAll(".ra-mwa").forEach((b) => { b.onclick = () => {
        const text = mt.value.trim();
        openTab("https://web.whatsapp.com/send?phone=" + b.dataset.wa + (text ? "&text=" + encodeURIComponent(text) : ""), "kcs-whatsapp");
        done(b);
      }; });
      box.querySelectorAll(".ra-mtg").forEach((b) => { b.onclick = async () => {
        const text = mt.value.trim();
        if (text) { try { await navigator.clipboard.writeText(text); msg.innerHTML = okMsg("ra.msgCopied"); } catch (e) { /* clipboard blocked: open anyway */ } }
        openTab("https://web.telegram.org/k/#@" + encodeURIComponent(b.dataset.tg), "kcs-telegram");
        done(b);
      }; });
      box.querySelectorAll(".ra-mtgapp").forEach((a) => a.addEventListener("click", async () => {
        const text = mt.value.trim();
        if (text) { try { await navigator.clipboard.writeText(text); msg.innerHTML = okMsg("ra.msgCopied"); } catch (e) { /* ignore */ } }
      }));
      box.querySelectorAll(".ra-web").forEach((a) => a.addEventListener("click", () => done(a)));
      const eb = box.querySelector(".ra-memail");
      const n = going.filter((g) => g.email).length;
      if (eb) eb.onclick = async () => {
        const text = mt.value.trim();
        if (!text) { mt.focus(); return; }
        if (!n || !confirm(t("ra.msgConfirm", { n: n }))) return;
        const send = (again) => api("POST", "/admin/rsvp-message", { screeningId: d.screeningId, text: text, confirm: true, count: n, again: again });
        try {
          let r;
          try { r = await send(false); } catch (e) { if (e.code === "already_sent" && confirm(t("ra.msgAgain"))) r = await send(true); else throw e; }
          if (r) msg.innerHTML = okMsg("ra.msgSent", { n: r.sent });
        } catch (e) { msg.innerHTML = errMsg(e); }
      };
    }
    const bf = box.querySelector(".bra-form");
    if (bf) bf.addEventListener("submit", async (e) => {
      e.preventDefault();
      const items = {};
      bf.querySelectorAll(".bra-on:checked").forEach((x) => { items[x.dataset.id] = +bf.querySelector(`.bra-q[data-id="${x.dataset.id}"]`).value || 1; });
      const custom = [...bf.querySelectorAll(".bra-cl")].map((x) => ({ id: x.dataset.id || undefined, label: x.value.trim(), qty: +x.parentNode.querySelector(".bra-cq").value || 1 })).filter((x) => x.label);
      try {
        const r = await api("POST", "/admin/rsvp-bring", { screeningId: d.screeningId, items: items, custom: custom, note: bf.note.value });
        rsvpAdmin(box, r); box.querySelector(".ra-msg").innerHTML = okMsg("bra.saved");
        const det = box.querySelector(".bra"); if (det) det.open = true;
      } catch (err) { msg.innerHTML = errMsg(err); }
    });
    const ins = box.querySelector(".bra-insert");
    if (ins && mt) ins.onclick = () => {
      const note = (d.bring && d.bring.note) ? d.bring.note + "\n\n" : "";
      mt.value = t("bra.msg", { note: note, link: location.origin + "/film/" + d.slug + "#bring" });
      mt.dispatchEvent(new Event("input"));
    };
    const f = box.querySelector(".ra-conf");
    f.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const r = await api("POST", "/admin/rsvp-config", { screeningId: d.screeningId, seats: f.seats.value, time: f.time.value, closes: f.closes.value, details: f.details.value });
        rsvpAdmin(box, r); box.querySelector(".ra-msg").innerHTML = okMsg("ra.saved");
      } catch (err) { msg.innerHTML = errMsg(err); }
    });
  }

  // ---------------- phone numbers (libphonenumber-js, vendored in /vendor) ----------------
  const LP = window.libphonenumber || null;
  const WA_PIN = ["UA", "US", "GB", "PL", "DE", "FR"];
  const flagOfCc = (cc) => String.fromCodePoint(...[...cc.toUpperCase()].map((ch) => 0x1F1E6 + ch.charCodeAt(0) - 65));
  function ccName(cc) {
    if (cc === "US") return t("wa.usca");
    try { return new Intl.DisplayNames([locale()], { type: "region" }).of(cc) || cc; } catch (e) { return cc; }
  }
  const dialOf = (cc) => { try { return LP.getCountryCallingCode(cc); } catch (e) { return ""; } };
  function parsePhone(v, cc) {
    // valid only if the full international number is valid (handles shared codes such as +44 GB/GG/JE)
    if (!LP || !v) return null;
    const x = LP.parsePhoneNumberFromString(String(v), cc || undefined);
    if (!x) return null;
    const y = LP.parsePhoneNumberFromString(x.number);
    return y && y.isValid() ? y : null;
  }
  function mainCc(x) {
    if (!x) return "UA";
    const c = x.country;
    if (["GG", "JE", "IM"].includes(c)) return "GB";
    if (c) return c;
    return x.countryCallingCode === "1" ? "US" : (LP.getCountries().find((k) => dialOf(k) === x.countryCallingCode) || "UA");
  }
  // Display: the API's whatsappDisplay when we have it (Python libphonenumber), else the JS library, else raw.
  function fmtPhone(n) { const x = parsePhone(n); return x ? x.formatInternational() : String(n || ""); }

  // WhatsApp field = searchable country-code picker + national number; a hidden input "whatsapp" carries E.164.
  function waField(uid, value, opts) {
    opts = opts || {};
    const x = parsePhone(value);
    // an invalid stored "+..." number still shows under its own country code, so the member sees what's wrong
    const y = !x && LP && /^\+/.test(value || "") ? LP.parsePhoneNumberFromString(value) : null;
    const cc = x ? mainCc(x) : y && y.countryCallingCode ? mainCc(y) : "UA";
    const national = x ? x.formatNational() : y && y.nationalNumber ? y.nationalNumber : (value || "");
    return `<div class="wa-field" data-wa data-cc="${cc}" id="${uid}"${value && !x ? ' data-bad="1"' : ""}>
      <span class="wa-label" id="${uid}-l">${esc(t("prof.whatsapp"))}</span>
      <div class="wa-row">
        <button type="button" class="wa-cc" aria-haspopup="listbox" aria-expanded="false" aria-label="${esc(t("wa.country"))}"><span class="wa-ccv">${flagOfCc(cc)} +${esc(dialOf(cc))}</span> <span aria-hidden="true">▾</span></button>
        <input class="wa-num" type="tel" inputmode="tel" autocomplete="tel" maxlength="30" aria-labelledby="${uid}-l" value="${esc(national)}"${opts.describedby ? ` aria-describedby="${opts.describedby}"` : ""}>
      </div>
      <div class="wa-pop" hidden><input type="search" class="wa-q" placeholder="${esc(t("wa.search"))}" aria-label="${esc(t("wa.search"))}" autocomplete="off">
        <ul class="wa-list" role="listbox" aria-label="${esc(t("wa.country"))}"></ul></div>
      <input type="hidden" name="whatsapp" value="${esc(x ? x.number : value || "")}">
      <p class="wa-msg" aria-live="polite">${value && !x ? `<span class="wa-err">${esc(t("wa.fix"))}</span>` : x ? esc(t("wa.ok", { n: x.formatInternational() })) : ""}</p>
    </div>`;
  }
  // -> {ok, value}: value = E.164 or "" (empty field); ok false = invalid, message shown.
  function waCheck(box, quiet) {
    const num = box.querySelector(".wa-num"), hid = box.querySelector("input[name=whatsapp]"), msg = box.querySelector(".wa-msg");
    const raw = num.value.trim();
    if (!raw) { hid.value = ""; msg.innerHTML = ""; return { ok: true, value: "" }; }
    let cc = box.dataset.cc;
    if (raw.startsWith("+") || raw.startsWith("00")) {
      const y = LP && LP.parsePhoneNumberFromString(raw.replace(/^00/, "+"));
      if (y && y.countryCallingCode) { const c = mainCc(y); if (c !== cc) setCc(box, c); cc = c; }
    }
    const x = parsePhone(raw.replace(/^00/, "+"), cc);
    if (!x) {
      hid.value = raw;
      if (!quiet) msg.innerHTML = `<span class="wa-err">${esc(t("wa.bad", { c: ccName(cc) + " +" + dialOf(cc) }))}</span>`;
      return { ok: false, value: raw };
    }
    hid.value = x.number;
    msg.textContent = t("wa.ok", { n: x.formatInternational() });
    return { ok: true, value: x.number };
  }
  function setCc(box, cc) {
    box.dataset.cc = cc;
    box.querySelector(".wa-ccv").textContent = `${flagOfCc(cc)} +${dialOf(cc)}`;
  }
  function bindWa(root) {
    if (!LP) return;
    root.querySelectorAll("[data-wa]").forEach((box) => {
      const btn = box.querySelector(".wa-cc"), pop = box.querySelector(".wa-pop"), q = box.querySelector(".wa-q"), list = box.querySelector(".wa-list"), num = box.querySelector(".wa-num");
      const all = LP.getCountries().map((c) => ({ c: c, n: ccName(c), d: dialOf(c) })).sort((a, b) => a.n.localeCompare(b.n, locale()));
      let active = 0, shown = [];
      const item = (o, i) => `<li role="option" id="${box.id}-o${i}" data-cc="${o.c}" aria-selected="${o.c === box.dataset.cc}" class="${i === active ? "on" : ""}">${flagOfCc(o.c)} <span>${esc(o.n)}</span> <span class="hint">+${esc(o.d)}</span></li>`;
      const draw = () => {
        const term = q.value.trim().toLowerCase().replace(/^\+/, "");
        const match = (o) => !term || o.n.toLowerCase().includes(term) || o.c.toLowerCase() === term || o.d.startsWith(term);
        const pinned = term ? [] : WA_PIN.map((c) => all.find((o) => o.c === c)).filter(Boolean);
        const starts = (o) => (term && (o.n.toLowerCase().startsWith(term) || o.c.toLowerCase() === term || o.d === term) ? 0 : 1);
        shown = pinned.concat(all.filter((o) => match(o) && (term || !WA_PIN.includes(o.c))).sort((a, b) => starts(a) - starts(b)));
        active = Math.min(active, Math.max(0, shown.length - 1));
        list.innerHTML = shown.length ? (pinned.length ? `<li class="wa-sep" role="presentation">${esc(t("wa.pinned"))}</li>` : "")
          + shown.map((o, i) => (pinned.length && i === pinned.length ? `<li class="wa-sep" role="presentation">${esc(t("wa.all"))}</li>` : "") + item(o, i)).join("")
          : `<li class="wa-sep" role="presentation">${esc(t("wa.none"))}</li>`;
        const on = list.querySelector("li.on");
        if (on) { on.scrollIntoView({ block: "nearest" }); q.setAttribute("aria-activedescendant", on.id); }
      };
      const open = (yes) => {
        pop.hidden = !yes; btn.setAttribute("aria-expanded", String(yes));
        if (yes) { q.value = ""; active = 0; draw(); q.focus(); }
      };
      const pick = (cc) => { setCc(box, cc); open(false); num.focus(); if (num.value.trim()) waCheck(box); };
      btn.addEventListener("click", () => open(pop.hidden));
      q.addEventListener("input", () => { active = 0; draw(); });
      q.addEventListener("keydown", (e) => {
        if (e.key === "ArrowDown") { e.preventDefault(); active = Math.min(active + 1, shown.length - 1); draw(); }
        else if (e.key === "ArrowUp") { e.preventDefault(); active = Math.max(active - 1, 0); draw(); }
        else if (e.key === "Enter") { e.preventDefault(); if (shown[active]) pick(shown[active].c); }
        else if (e.key === "Escape") { e.preventDefault(); open(false); btn.focus(); }
      });
      list.addEventListener("mousedown", (e) => { const li = e.target.closest("li[data-cc]"); if (li) { e.preventDefault(); pick(li.dataset.cc); } });
      document.addEventListener("click", (e) => { if (!pop.hidden && !box.contains(e.target)) open(false); });
      num.addEventListener("input", () => { box.querySelector(".wa-msg").innerHTML = ""; if (num.value.trim().startsWith("+")) waCheck(box, true); });
      num.addEventListener("blur", () => { if (num.value.trim()) waCheck(box); });
    });
  }


  // Admin panel on /member/<pid> (the API sends `admin` only to admins).
  const fmtWhen = (iso) => { try { return new Date(iso).toLocaleString(locale(), { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Kyiv" }); } catch (e) { return iso; } };
  let AM_FLASH = "";
  async function adminMember(pid, keepScroll) {
        const y = window.scrollY;
        const md = view;
        const attAll = (await catalog()).screenings;
        const attPast = attAll.filter((x) => x.date < todayKyiv()).slice().reverse();
        let r;
        try { r = await api("GET", "/admin/member?pid=" + encodeURIComponent(pid)); }
        catch (e) { setTitle(t("mp.notFound")); view.innerHTML = empty("mp.notFound", ""); return; }
        const m = r.member, sub = m.sub;
        const detail = () => adminMember(pid, true);
        const c = await catalog(), F = await future();
        setTitle(m.name || m.email);
        const filmCard = (slug) => c.films[slug] ? card(c, c.films[slug]) : F.bySlug[slug] ? candCard(c, F.bySlug[slug]) : card(c, { slug: slug, title: slug });
        const seen = [...new Set(r.summary.attended.map((a) => a.slug))];
        const link = (href, text, ext) => `<a href="${esc(href)}"${ext ? ' target="_blank" rel="noopener"' : ""}>${esc(text)}</a>`;
        md.innerHTML = `<p><a href="/admin?tab=members" data-link class="back">${esc(t("am.back"))}</a></p>
          <header class="recap-head am-head">${adminPic(m, "avatar-md")}<div>
            <h1>${esc(m.name || m.email)}</h1>
            <p class="hint">${r.summary.tier ? tierChip(r.summary.tier) + " " : ""}${r.summary.voting.have} ${esc(t("mp.screenings"))}${m.profileHidden ? ` <span class="badge badge-special">${esc(t("ap.hidden"))}</span>` : ""}</p>
            <p class="hint">${esc(t("ap.joined"))} ${esc(m.createdAt ? fmtDate(m.createdAt) : "—")} · ${esc(t("ap.lastVisit"))} ${esc(m.lastSeenAt ? fmtWhen(m.lastSeenAt) : t("ap.never"))}</p>
            <p class="hint">${esc(t("ap.only"))}</p>
            <p><button type="button" class="btn btn-small" id="amedit-open">${esc(t("ame.edit"))}</button>
              ${(m.tier === "hold" ? ["hold", "vip"] : ["vip"]).map((tr) => `<button type="button" class="btn btn-small ${m.tier === tr ? "" : "btn-ghost"} am-tier" data-tier="${m.tier === tr ? "" : tr}" title="${esc(t("ra.tierHelp_" + tr))}">${esc(t(m.tier === tr ? "ra.tierOff_" + tr : "ra.tier_" + tr))}</button>`).join(" ")}</p>
            <div id="amtierm" aria-live="polite"></div></div></header>
          <div id="amflash" aria-live="polite">${AM_FLASH ? okMsg("ame.saved", { f: AM_FLASH }) : ""}</div>
          <details class="card am-sec am-edit" id="amedit"><summary><strong>${esc(t("ame.title"))}</strong></summary>
            <form class="stack" id="amef" novalidate>
              <div class="am-edit-grid">
                <label>${esc(t("prof.name"))}<input name="name" maxlength="80" required value="${esc(m.name || "")}"></label>
                <label>${esc(t("ame.email"))}<input name="email" type="email" maxlength="254" required value="${esc(m.email || "")}" aria-describedby="ame-ew"></label>
              </div>
              <p class="hint" id="ame-ew">${esc(t("ame.emailWarn"))}</p>
              <div class="am-edit-grid">
                <label>${esc(t("prof.telegram"))}<input name="telegram" maxlength="200" placeholder="@username" value="${esc(r.settings.telegramRaw || "")}"></label>
                ${waField("amwa", m.whatsapp || "")}
              </div>
              <label>${esc(t("mp.bio"))}<textarea name="bio" maxlength="600" rows="5">${esc(m.bio || "")}</textarea></label>
              <p class="hint"><span id="ame-bio-n">${(m.bio || "").length}</span>/600</p>
              <label>${esc(t("mp.bioUk"))}<textarea name="bioUk" maxlength="600" rows="5">${esc(m.bioUk || "")}</textarea></label>
              <div class="fav-pick"><span class="fav-label">${esc(t("mp.favs"))}</span><ul class="fav-list" id="amfavs"></ul>
                <label>${esc(t("mp.favAdd"))}<input id="amfav-add" list="amfav-options" autocomplete="off"></label><datalist id="amfav-options"></datalist></div>
              <label class="check"><input type="checkbox" name="profileHidden"${m.profileHidden ? " checked" : ""}> ${esc(t("ame.hidden"))}</label>
              <label class="check"><input type="checkbox" name="leaderboard"${r.settings.leaderboard ? " checked" : ""}> ${esc(t("ame.lb"))}</label>
              <label class="check"><input type="checkbox" name="twinOptIn"${r.settings.twinOptIn ? " checked" : ""}> ${esc(t("ame.twin"))}</label>
              <div class="row-actions"><button class="btn" type="submit">${esc(t("ame.save"))}</button></div>
              <div id="amem" aria-live="polite"></div>
            </form>
            <h3>${esc(t("ame.avatar"))}</h3>
            <div class="am-av">${avatarImg(m.avatar, "avatar-md")}
              <div class="row-actions"><label class="btn btn-small file-btn">${esc(t("ame.upload"))}<input type="file" id="amavf" accept="image/jpeg,image/png,image/webp" hidden></label>
              <button type="button" class="btn btn-small btn-ghost" id="amavreset">${esc(t("ame.reset"))}</button></div></div>
            <div class="preset-grid" role="radiogroup" aria-label="${esc(t("av.pick"))}">${PRESETS.map((pr) => {
              const on = m.avatar.kind === "preset" && m.avatar.id === pr && m.avatar.chosen;
              return `<button type="button" class="preset${on ? " on" : ""}" role="radio" aria-checked="${on}" data-ampreset="${pr}" title="${esc(t("av." + pr))}"><img src="/avatars/${pr}.svg" alt="${esc(t("av." + pr))}"></button>`; }).join("")}</div>
            <div id="amavm" aria-live="polite"></div>
          </details>
          <div class="am-grid">
          <section class="card am-contact"><h2>${esc(t("ra.contact"))}</h2>
            <dl class="kv">
              <dt>${esc(t("ap.email"))}</dt><dd class="am-one" title="${esc(m.email)}">${m.email ? link("mailto:" + m.email, m.email) : "—"}</dd>
              <dt>${esc(t("prof.telegram"))}</dt><dd class="am-one">${m.telegram ? link("https://t.me/" + m.telegram.slice(1), m.telegram, true) : "—"}</dd>
              <dt>WhatsApp</dt><dd class="am-one">${m.whatsapp ? link("https://wa.me/" + m.whatsapp.replace(/\D/g, ""), m.whatsappDisplay || m.whatsapp, true)
                + (m.whatsappInvalid ? ` <span class="badge badge-bad">${esc(t("wa.check"))}</span>` : "") : "—"}</dd>
            </dl>
            ${(() => { const n = r.newsletter || {};
              return `<h3>${esc(t("amn.title"))}</h3><dl class="kv am-nl">
              <dt>${esc(t("amn.choice"))}</dt><dd>${esc(t(n.optIn === true ? "amn.yes" : n.optIn === false ? "amn.no" : "amn.unset"))}</dd>
              <dt>${esc(t("amn.status"))}</dt><dd>${n.status ? esc(t("nla.st." + n.status)) : esc(t("amn.notIn"))}${n.updatedAt ? ` <span class="hint">${esc(fmtWhen(n.updatedAt))}</span>` : ""}</dd>
              ${n.mcStatus ? `<dt>${esc(t("amn.mc"))}</dt><dd>${esc(t("nla.st." + n.mcStatus))}</dd>` : ""}</dl>`; })()}
            <form class="inline-form" id="mnf"><label class="grow">${esc(t("in.internal"))}<input name="internalName" maxlength="80" autocomplete="off" value="${esc(m.internalName || "")}"></label>
              <button class="btn btn-small" type="submit">${esc(t("dn.save"))}</button></form><div id="mnm" aria-live="polite"></div>
            <section class="emails"><h3>${esc(t("em.title"))}</h3>
              ${r.emails.length ? `<ul class="email-list">${r.emails.map((x) => `<li><span class="am-one" title="${esc(x)}">${link("mailto:" + x, x)}</span> <button type="button" class="btn btn-small btn-ghost" data-unlink="${esc(x)}">${esc(t("em.remove"))}</button></li>`).join("")}</ul>` : `<p class="hint">${esc(t("em.none"))}</p>`}
              <form class="inline-form" id="emf"><label class="grow">${esc(t("em.add"))}<input type="email" name="email" required maxlength="254" autocomplete="off"></label>
                <button class="btn btn-small" type="submit">${esc(t("em.link"))}</button></form>
              <p class="hint">${esc(t("em.help"))}</p><div id="emm" aria-live="polite"></div>
            </section></section>
          <section class="card"><h2>${esc(t("am.notes"))}</h2>
            <textarea id="amn" rows="7" maxlength="4000" aria-describedby="amn-st">${esc(m.adminNotes || "")}</textarea>
            <p class="hint" id="amn-st" aria-live="polite">${esc(t("am.notesHelp"))}</p></section>
          <section class="card private-photo"><h2>${esc(t("am.photos"))}</h2>
            <div class="am-photos"><figure>${avatarImg(m.avatar, "avatar-md")}<figcaption class="hint">${esc(t("am.avatar"))}</figcaption></figure>
            <figure>${r.privatePhoto ? `<img class="pp-img" src="${r.privatePhoto}" alt="${esc(t("pp.title"))}">` : `<p class="hint">${esc(t("pp.none"))}</p>`}<figcaption class="hint">${esc(t("pp.title"))}</figcaption></figure></div>
            <p class="hint">${esc(t("pp.help"))}</p>
            <div class="row-actions">
              <label class="btn btn-small file-btn">${esc(t(r.privatePhoto ? "pp.replace" : "pp.upload"))}<input type="file" id="ppf" accept="image/jpeg,image/png,image/webp" hidden></label>
              ${r.privatePhoto ? `<button type="button" class="btn btn-small btn-ghost" id="pprm">${esc(t("pp.remove"))}</button>` : ""}
            </div>
            <div id="ppm" aria-live="polite"></div></section>
          </div>
          <section class="card am-sec att" id="att">
          <h2>${esc(t("att2.title"))}</h2>
          ${(() => {
            // One row per credited past screening. Tickets are already counted (no controls); admin / I-was-there can be removed.
            const today = todayKyiv(), byId = {};
            attAll.forEach((x) => { byId[x.id] = x; });
            const per = {};
            const missedL = (r.summary.missed || []).filter((sid) => byId[sid]).map((sid) => byId[sid].title + " (" + byId[sid].date + ")");
            r.credits.forEach((x) => { if (x.screeningId && byId[x.screeningId] && !x.missed) (per[x.screeningId] = per[x.screeningId] || []).push(x); });
            const pend = new Set(r.pendingClaims || []);
            const rows = Object.keys(per).filter((sid) => byId[sid].date < today).sort().reverse();
            const upcoming = Object.keys(per).filter((sid) => byId[sid].date >= today).length;
            const has = (sid, src) => per[sid].some((x) => x.source === src);
            const x = rows.filter((sid) => has(sid, "ticket")).length;
            const y = rows.filter((sid) => !has(sid, "ticket") && has(sid, "honor")).length;
            const z = rows.filter((sid) => !has(sid, "ticket") && !has(sid, "honor") && has(sid, "admin")).length;
            const where = (sc) => [...new Set([sc.invitation ? t("film.private") : sc.venue, sc.event === "countryside" && !/Zubyria/.test(sc.venue || "") ? "Zubyria" : "", sc.invitation ? "" : sc.series && sc.series !== "KCS" ? sc.series : ""].filter(Boolean))].join(" · ");
            const label = (sid) => [has(sid, "ticket") ? "att2.ticket" : "", has(sid, "honor") ? "att2.honor" : "", has(sid, "admin") ? "att2.admin" : ""].filter(Boolean)
              .map((k) => `<span class="badge ${k === "att2.ticket" ? "badge-ok" : k === "att2.admin" ? "badge-flag" : ""}">${esc(t(k))}</span>`).join(" ");
            const removeBtns = (sid) => has(sid, "ticket") ? "" : per[sid].filter((c) => c.source === "honor" || c.source === "admin")
              .map((c) => `<button type="button" class="btn btn-small btn-ghost" data-att-rm="${esc(c.source)}" data-sid="${esc(sid)}" data-sk="${esc(c.sk)}">${esc(t("att2.remove"))}</button>`).join(" ");
            const free = attPast.filter((sc) => !per[sc.id] && !pend.has(sc.id));
            return `<p class="att-summary"><strong>${esc(t("att2.summary", { n: rows.length, x: x, y: y, z: z, p: pend.size }))}</strong></p>
              ${missedL.length ? `<p class="hint">${esc(t("miss.admin", { f: missedL.join(", ") }))}</p>` : ""}
              ${upcoming ? `<p class="hint">${esc(t("att2.upcoming", { n: upcoming }))}</p>` : ""}
              ${pend.size ? `<h4>${esc(t("att2.pending"))}</h4><div class="table-wrap"><table class="tbl"><tbody>${[...pend].sort().reverse().map((sid) => { const sc = byId[sid] || { date: sid.slice(0, 10), title: sid.slice(11) };
                return `<tr><td class="nowrap">${esc(sc.date)}</td><td>${esc(sc.title)}</td><td class="hint">${esc(where(sc))}</td><td><span class="badge badge-pending">${esc(t("req.pending"))}</span></td>
                <td class="nowrap"><button type="button" class="btn btn-small" data-pc="approve" data-sid="${esc(sid)}">${esc(t("pc.approve"))}</button>
                <button type="button" class="btn btn-small btn-ghost" data-pc="reject" data-sid="${esc(sid)}">${esc(t("pc.reject"))}</button></td></tr>`; }).join("")}</tbody></table></div>` : ""}
              <h4>${esc(t("att2.attended"))}</h4>
              ${rows.length ? `<div class="table-wrap att-table"><table class="tbl"><tbody>${rows.map((sid) => { const sc = byId[sid];
                return `<tr><td class="nowrap">${esc(sc.date)}</td><td>${esc(sc.title)}</td><td class="hint">${esc(where(sc))}</td><td>${label(sid)}</td><td class="nowrap">${removeBtns(sid)}</td></tr>`; }).join("")}</tbody></table></div>`
                : `<p class="hint">${esc(t("att2.none"))}</p>`}
              <details class="att-add"><summary>${esc(t("att2.add"))} (${free.length})</summary>
                ${free.length ? `<p class="hint">${esc(t("att2.addHelp"))}</p><form id="attf"><div class="row-actions"><button type="button" class="btn btn-small btn-ghost" data-att="all">${esc(t("att.all"))}</button>
                  <button type="button" class="btn btn-small btn-ghost" data-att="none">${esc(t("att.none"))}</button></div>
                  <div class="att-list">${free.map((sc) => `<label class="check"><input type="checkbox" name="att" value="${esc(sc.id)}"> ${esc(sc.date + " · " + sc.title)}${where(sc) ? ` <span class="hint">· ${esc(where(sc))}</span>` : ""}</label>`).join("")}</div>
                  <div class="row-actions"><button class="btn" type="submit">${esc(t("att2.save"))}</button></div></form>` : `<p class="hint">${esc(t("att2.allAttended"))}</p>`}
              </details><div id="attm" aria-live="polite"></div>`;
          })()}
          </section>
          <section class="card am-sec"><h2>${esc(t("ap.rsvps"))}</h2>
            ${r.rsvps.length ? `<ul class="am-list">${r.rsvps.map((x) => `<li>${x.slug ? `<a href="/film/${esc(x.slug)}" data-link>${esc(x.title)}</a>` : esc(x.title)} <span class="hint">${esc(fmtShort(x.date))}</span>
              <span class="badge ${RV_STATUS[x.status] || ""}">${esc(t("rv." + x.status))}</span>${x.noShow ? ` <span class="hint">${esc(t("ap.noShow"))}</span>` : ""}
              ${x.guest ? `<br><strong>${esc(t("ra.guest", { g: x.guest }))}</strong>` : x.guestDropped ? `<br><s class="hint">${esc(t("ra.guest", { g: x.guestDropped }))}</s>` : ""}
              ${x.note ? `<br><span class="hint">${esc(x.note)}</span>` : ""}</li>`).join("")}</ul>` : `<p class="hint">${esc(t("ap.noRsvps"))}</p>`}</section>
          <section class="card am-sec"><h2>${esc(t("mp.films"))} <span class="hint">(${seen.length})</span></h2>
            ${seen.length ? `<div class="film-grid">${seen.map((slug) => { const fl = c.films[slug] || { slug: slug, title: slug };
              return `<a class="card-film" href="/film/${encodeURIComponent(slug)}" data-link>${poster(fl)}<span class="cf-title">${esc(fl.title)}</span></a>`; }).join("")}</div>` : `<p class="hint">${esc(t("att2.none"))}</p>`}</section>
          <section class="card am-sec"><h2>${esc(t("ach.title"))}</h2>${badgeBox(r.summary)}${achStats(r.achievements)}
            ${r.achievements.items.some((a) => a.earned) ? `<ul class="recap-ach">${r.achievements.items.filter((a) => a.earned).map((a) => `<li>${achChip(a, true)}</li>`).join("")}</ul>` : ""}
            <details><summary>${esc(t("am.allAch"))}</summary>${achGrid(r.achievements)}</details></section>
          <section class="card am-sec"><h2>${esc(t("am.ratings"))} <span class="hint">(${r.ratings.length} / ${r.ratings.filter((x) => x.review).length})</span></h2>
            ${r.ratings.length ? `<ul class="am-list">${r.ratings.map((x) => { const fl = c.films[x.slug] || { title: x.slug };
              return `<li><a href="/film/${esc(x.slug)}" data-link>${esc(fl.title)}</a> <strong>★ ${esc(Number(x.rating).toFixed(1))}</strong>${x.review ? `<br><span>“${esc(x.review)}”</span>${x.hidden ? ` <span class="hint">(${esc(t("am.hiddenReview"))})</span>` : ""}` : ""}</li>`; }).join("")}</ul>` : `<p class="hint">${esc(t("am.noRatings"))}</p>`}</section>
          <section class="card am-sec"><h2>${esc(t("am.public"))}</h2>
            <p>${esc(t("ap.hidden"))}: <strong>${esc(t(m.profileHidden ? "ap.hiddenYes" : "ap.no"))}</strong></p>
            <h3>${esc(t("mp.bio"))}</h3>${m.bio ? `<p class="member-bio">${esc(m.bio)}</p>` : `<p class="hint">—</p>`}${m.bioUk ? `<p class="member-bio" lang="uk">${esc(m.bioUk)}</p>` : ""}
            <h3>${esc(t("mp.favs").replace(/ \(.*\)$/, ""))}</h3>${m.favourites.length ? `<div class="film-grid">${m.favourites.map(filmCard).join("")}</div>` : `<p class="hint">—</p>`}
            ${m.hearts.length ? `<h3>${esc(t("mp.hearts"))}</h3><div class="film-grid">${m.hearts.map((slug) => F.bySlug[slug] ? candCard(c, F.bySlug[slug]) : "").join("")}</div>` : ""}</section>
          <details class="card am-sec"><summary><strong>${esc(t("am.history"))}</strong></summary>
          
          ${r.credits.length ? `<div class="table-wrap"><table class="tbl"><thead><tr><th>${esc(t("mem.date"))}</th><th>${esc(t("mem.source"))}</th><th>±</th><th>${esc(t("mem.details"))}</th><th></th></tr></thead>
            <tbody>${r.credits.map((x) => `<tr><td>${x.date ? esc(x.date + " · " + x.title) : "—"}</td><td>${esc(srcLabel(x.source))}</td><td>${x.n > 0 ? "+" : ""}${x.n}</td>
              <td>${esc([x.note, x.orderId ? "#" + x.orderId : "", x.by].filter(Boolean).join(" · "))}</td>
              <td><button type="button" class="btn btn-small btn-ghost" data-sk="${esc(x.sk)}">${esc(t("mem.delete"))}</button></td></tr>`).join("")}</tbody></table></div>`
            : `<p class="hint">${esc(t("mem.none"))}</p>`}
          <h3>${esc(t("mem.adjust"))}</h3>
          <form class="inline-form" id="mf">
            <label>${esc(t("mem.n"))}<input type="number" name="n" min="-100" max="100" step="1" required></label>
            <label class="grow">${esc(t("mem.note"))}<input name="note" maxlength="200"></label>
            <button class="btn" type="submit">${esc(t("mem.add"))}</button>
          </form>
          <div id="mm" aria-live="polite"></div></details>
          <details class="card am-sec" id="amhist"${AM_FLASH ? " open" : ""}><summary><strong>${esc(t("ame.history"))}</strong> <span class="hint">(${r.edits.length})</span></summary>
            ${r.edits.length ? `<ul class="am-list">${r.edits.map((e) => `<li><span class="hint">${esc(fmtWhen(e.at))} · ${esc(e.by)}</span><br>
              <strong>${esc(e.field)}</strong>: ${esc(e.old || "—")} → ${esc(e.new || "—")}</li>`).join("")}</ul>` : `<p class="hint">${esc(t("ame.noHistory"))}</p>`}</details>`;
        AM_FLASH = "";
        if (keepScroll) window.scrollTo(0, y); else window.scrollTo(0, 0);
        // admin notes autosave
        const notes = document.getElementById("amn"), nst = document.getElementById("amn-st");
        let tmr = null, lastSaved = notes.value;
        const saveNotes = async () => {
          clearTimeout(tmr);
          if (notes.value === lastSaved) return;
          const v = notes.value; nst.textContent = t("am.saving");
          try { await api("POST", "/admin/member/profile", { sub: sub, adminNotes: v }); lastSaved = v; nst.textContent = t("am.saved"); }
          catch (err) { nst.textContent = t("adm.saveErr", { e: err.code || err.message }); }
        };
        notes.addEventListener("input", () => { clearTimeout(tmr); nst.textContent = t("am.unsaved"); tmr = setTimeout(saveNotes, 1000); });
        notes.addEventListener("blur", saveNotes);
        // ----- admin edit form (same rules as the member's Profile; API enforces them)
        const ed = document.getElementById("amedit"), ef = document.getElementById("amef");
        document.getElementById("amedit-open").onclick = () => { ed.open = true; ed.scrollIntoView({ behavior: "smooth", block: "start" }); };
        // VIP (and undo Hold) for private screenings: the same flag as on the Intermission request cards; sends nothing
        md.querySelectorAll(".am-tier").forEach((b) => { b.onclick = async () => {
          b.disabled = true;
          try { await api("POST", "/admin/rsvp-tier", { sub: sub, tier: b.dataset.tier }); await detail(); document.getElementById("amtierm").innerHTML = okMsg("ra.changed"); }
          catch (err) { b.disabled = false; document.getElementById("amtierm").innerHTML = errMsg(err); }
        }; });
        bindWa(ef);
        const favSel = [...(m.favourites || [])];
        const favFilm = (slug) => c.films[slug] || F.bySlug[slug] || { slug: slug, title: slug };
        const favLabel = (x) => x.title + (x.year ? " (" + x.year + ")" : "");
        const favOpts = new Map([...Object.values(c.films), ...F.list].map((x) => [favLabel(x), x.slug]));
        document.getElementById("amfav-options").innerHTML = [...favOpts.keys()].sort().map((l) => `<option value="${esc(l)}"></option>`).join("");
        const drawFavs = () => {
          document.getElementById("amfavs").innerHTML = favSel.map((slug) => `<li>${esc(favLabel(favFilm(slug)))} <button type="button" class="rate-clear" data-amfav-rm="${esc(slug)}">${esc(t("mp.favRemove"))}</button></li>`).join("");
          document.getElementById("amfav-add").disabled = favSel.length >= 4;
          ef.querySelectorAll("button[data-amfav-rm]").forEach((b) => { b.onclick = () => { favSel.splice(favSel.indexOf(b.dataset.amfavRm), 1); drawFavs(); }; });
        };
        drawFavs();
        const favIn = document.getElementById("amfav-add");
        favIn.addEventListener("change", () => { const slug = favOpts.get(favIn.value); if (slug && !favSel.includes(slug) && favSel.length < 4) favSel.push(slug); favIn.value = ""; drawFavs(); });
        favIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); favIn.dispatchEvent(new Event("change")); } });
        ef.bio.addEventListener("input", () => { document.getElementById("ame-bio-n").textContent = ef.bio.value.length; });
        const emsg = (h) => { document.getElementById("amem").innerHTML = h; };
        ef.addEventListener("submit", async (e) => {
          e.preventDefault();
          const wa = waCheck(ef.querySelector("[data-wa]"));
          if (!wa.ok) { emsg(`<div class="msg err">${esc(t("prof.badWhatsapp"))}</div>`); ef.querySelector(".wa-num").focus(); return; }
          const body = { sub: sub };
          const set = (k, v, was) => { if (JSON.stringify(v) !== JSON.stringify(was)) body[k] = v; };
          set("name", ef.name.value.trim(), m.name || "");
          set("email", ef.email.value.trim().toLowerCase(), m.email || "");
          set("telegram", ef.telegram.value.trim(), r.settings.telegramRaw || "");
          set("whatsapp", wa.value, m.whatsapp || "");
          set("bio", ef.bio.value, m.bio || "");
          set("bioUk", ef.bioUk.value, m.bioUk || "");
          set("favourites", favSel, m.favourites || []);
          set("profileHidden", ef.profileHidden.checked, !!m.profileHidden);
          set("leaderboard", ef.leaderboard.checked, r.settings.leaderboard);
          set("twinOptIn", ef.twinOptIn.checked, r.settings.twinOptIn);
          if (Object.keys(body).length === 1) { emsg(`<div class="msg">${esc(t("ame.nothing"))}</div>`); return; }
          if (body.email && !confirm(t("ame.confirmEmail", { old: m.email, new: body.email }))) return;
          const btn = ef.querySelector("button[type=submit]"); btn.disabled = true;
          try {
            const res = await api("POST", "/admin/member/edit", body);
            AM_FLASH = res.changed.join(", ") || t("ame.nothing");
            await adminMember(pid, true);
          } catch (err) {
            btn.disabled = false;
            const k = { name_required: "dn.required", bad_telegram: "prof.badTelegram", bad_whatsapp: "prof.badWhatsapp", bio_too_long: "mp.bioTooLong",
              bad_favourites: "mp.badFavs", bad_email: "em.bad", email_in_use: "em.inUse" }[err.code];
            emsg(`<div class="msg err">${esc(k ? t(k) : ["no_user_pool", "no_cognito_user", "cognito_failed"].includes(err.code) ? t("ame.cognito", { e: err.code }) : t("adm.saveErr", { e: err.code || err.message }))}</div>`);
          }
        });
        const avMsg = (h) => { document.getElementById("amavm").innerHTML = h; };
        const avDo = async (path, b) => {
          try { await api("POST", path, Object.assign({ sub: sub }, b)); AM_FLASH = "avatar"; await adminMember(pid, true); document.getElementById("amedit").open = true; }
          catch (err) { avMsg(`<div class="msg err">${esc(t(err.code === "too_large" ? "av.tooBig" : err.code === "bad_type" ? "av.badType" : "av.err"))}</div>`); }
        };
        document.getElementById("amavf").addEventListener("change", async (e) => { const file = e.target.files[0]; if (file) avDo("/admin/member/avatar", { image: await prepareImage(file, { square: true, max: 512 }) }); });
        document.getElementById("amavreset").onclick = () => avDo("/admin/member/avatar", { clear: true });
        ef.parentElement.querySelectorAll("button[data-ampreset]").forEach((b) => { b.onclick = () => avDo("/admin/member/edit", { avatarPreset: b.dataset.ampreset }); });
        md.querySelectorAll("button[data-att]").forEach((b) => b.addEventListener("click", () => {
          md.querySelectorAll("#attf input[name=att]").forEach((x) => { x.checked = b.dataset.att === "all"; });
        }));
        document.getElementById("mnf").addEventListener("submit", async (e) => {
          e.preventDefault();
          try { await api("POST", "/admin/member/profile", { sub: sub, internalName: e.target.internalName.value });
            document.getElementById("mnm").innerHTML = okMsg("in.saved"); }
          catch (err) { document.getElementById("mnm").innerHTML = errMsg(err); }
        });
        const attMsg = (h) => { document.getElementById("attm").innerHTML = h; };
        const attf = document.getElementById("attf");
        if (attf) attf.addEventListener("submit", async (e) => {
          e.preventDefault();
          const grant = [...e.target.querySelectorAll("input[name=att]:checked")].map((x) => x.value);
          if (!grant.length) return;
          try { const a = await api("POST", "/admin/attendance", { sub: sub, grant: grant }); await detail(); attMsg(okMsg("att2.saved", { n: a.granted })); }
          catch (err) { attMsg(errMsg(err)); }
        });
        md.querySelectorAll("button[data-att-rm]").forEach((b) => b.addEventListener("click", async () => {
          if (!confirm(t("att2.confirmRemove"))) return;
          try {
            if (b.dataset.attRm === "admin") await api("POST", "/admin/attendance", { sub: sub, revoke: [b.dataset.sid] });
            else await api("POST", "/admin/credits/delete", { sub: sub, sk: b.dataset.sk });
            await detail();
          } catch (err) { attMsg(errMsg(err)); }
        }));
        md.querySelectorAll("button[data-pc]").forEach((b) => b.addEventListener("click", async () => {
          try { await api("POST", "/admin/claims", { action: b.dataset.pc, items: [{ sub: sub, screeningId: b.dataset.sid }] }); await detail(); }
          catch (err) { attMsg(errMsg(err)); }
        }));
        const emErr = (e) => { document.getElementById("emm").innerHTML = `<div class="msg err">${esc(e.code === "email_in_use" ? t("em.inUse") : e.code === "bad_email" ? t("em.bad") : t("adm.saveErr", { e: e.code || e.message }))}</div>`; };
        document.getElementById("emf").addEventListener("submit", async (e) => {
          e.preventDefault();
          try { await api("POST", "/admin/member/emails", { sub: sub, email: e.target.email.value }); await detail(); } catch (err) { emErr(err); }
        });
        md.querySelectorAll("button[data-unlink]").forEach((b) => b.addEventListener("click", async () => {
          try { await api("POST", "/admin/member/emails", { sub: sub, email: b.dataset.unlink, action: "remove" }); await detail(); } catch (err) { emErr(err); }
        }));
        document.getElementById("ppf").addEventListener("change", async (e) => {
          const file = e.target.files[0];
          if (!file) return;
          try { await api("POST", "/admin/member/photo", { sub: sub, image: await prepareImage(file, { square: false, max: 1000 }) }); await detail(); }
          catch (err) { document.getElementById("ppm").innerHTML = `<div class="msg err">${esc(t(err.code === "too_large" ? "av.tooBig" : err.code === "bad_type" ? "av.badType" : "av.err"))}</div>`; }
        });
        const pprm = document.getElementById("pprm");
        if (pprm) pprm.onclick = async () => {
          if (!confirm(t("pp.confirm"))) return;
          try { await api("POST", "/admin/member/photo", { sub: sub, clear: true }); await detail(); } catch (err) { document.getElementById("ppm").innerHTML = errMsg(err); }
        };
        md.querySelectorAll("button[data-sk]").forEach((b) => b.addEventListener("click", async () => {
          if (!confirm(t("mem.confirmDelete"))) return;
          try { await api("POST", "/admin/credits/delete", { sub: sub, sk: b.dataset.sk }); await detail(); }
          catch (e) { document.getElementById("mm").innerHTML = errMsg(e); }
        }));
        document.getElementById("mf").addEventListener("submit", async (e) => {
          e.preventDefault();
          const f = e.target;
          try { await api("POST", "/admin/credits", { sub: sub, n: Number(f.n.value), note: f.note.value }); await detail(); }
          catch (err) { document.getElementById("mm").innerHTML = errMsg(err); }
        });
      }

  // ---------------- /privacy and /terms (linked from Google's consent screen and the footer) ----------------
  const LEGAL_UPDATED = "2026-12-04";
  const LEGAL = {
    en: {
      privacy: `<h1>Privacy</h1>
        <p class="lead">What the Kyiv Cinema Society members site stores, why, and how to have it deleted.</p>
        <h2>What we store</h2>
        <ul>
          <li><strong>Your email address</strong>, to sign you in (one-time codes or Google) and to send tickets, seat confirmations and other club emails.</li>
          <li><strong>Your display name</strong>, shown to other signed-in members, and an optional short bio and favourite films.</li>
          <li><strong>Optional contact details</strong>: Telegram username and WhatsApp number. Only the organisers see these.</li>
          <li><strong>Photos</strong>: the avatar you upload, if any (visible to members). The organisers may also keep a private photo to recognise members at the door; it is never shown on the site.</li>
          <li><strong>Tickets and seat requests</strong>: what you bought or requested, guest names you entered, and ticket codes. The host of a screening can see the names of people who bought tickets to it, never contact details.</li>
          <li><strong>Attendance</strong>: which screenings you attended (from tickets, seat approvals or your own "I was there"), with the badges and statistics built from it.</li>
          <li><strong>Your activity</strong>: ratings, one-line reviews, Future Films hearts, Screen Test answers and poll votes.</li>
        </ul>
        <h2>Signing in with Google</h2>
        <p>If you choose "Continue with Google", Google tells us your email address and name. We use them only to sign you in to your member account; we don't get your Google password or access to anything else in your Google account.</p>
        <h2>Who handles it</h2>
        <ul>
          <li><strong>Payments</strong> are processed by <strong>Stripe</strong>. Your card details go to Stripe and never reach us; we only see the amount, the date and a payment reference.</li>
          <li><strong>Emails</strong> are sent through <strong>Amazon SES</strong>.</li>
          <li>The site and its data are hosted on <strong>Amazon Web Services</strong> (sign-in, database and file storage).</li>
        </ul>
        <p>We don't sell your data or use it for advertising. Your browser keeps your sign-in session so you stay signed in; signing out removes it.</p>
        <h2>Deleting your account</h2>
        <p>Email <a href="mailto:chad@graciafilms.com">chad@graciafilms.com</a> from the address you sign in with and ask for your account to be deleted. We'll delete your account and the personal data above. Payment records that Stripe must keep for accounting stay with Stripe.</p>
        <h2>Questions</h2>
        <p>Write to <a href="mailto:chad@graciafilms.com">chad@graciafilms.com</a>.</p>`,
      terms: `<h1>Terms</h1>
        <p class="lead">Short club terms for the Kyiv Cinema Society members site.</p>
        <h2>Membership</h2>
        <p>The members site is for people who come to Kyiv Cinema Society screenings. Keep your account to yourself and your details accurate.</p>
        <h2>Tickets</h2>
        <ul>
          <li>One ticket is one seat at the screening shown on it. Bring your ticket code or email to the door.</li>
          <li>Prices are shown before you pay; payment is handled by Stripe.</li>
          <li>Tickets are non-refundable. If you can't come, please tell us on the film page: your ticket is then donated, so someone else can have your seat. If we cancel a screening, we'll refund you.</li>
          <li>Dates, times, venues and films can change; we'll let ticket holders know by email.</li>
        </ul>
        <h2>Conduct</h2>
        <p>Be respectful to other guests, the hosts and the venue. Phones silent and screens off during the film. The organisers may refuse entry or remove anyone who disrupts a screening, and may close accounts that are misused.</p>
        <h2>Private screenings</h2>
        <p>Private screenings are by invitation and seats are limited. Approval is at the organisers' discretion. The address and arrival details are sent only to approved guests: please don't share them.</p>
        <h2>Attendance, badges and ratings</h2>
        <p>Credits, badges, leaderboards and ratings are for fun. The organisers may correct attendance records.</p>
        <h2>Contact</h2>
        <p><a href="mailto:chad@graciafilms.com">chad@graciafilms.com</a>. See also our <a href="/privacy" data-link>privacy notice</a>.</p>`,
    },
    uk: {
      privacy: `<h1>Конфіденційність</h1>
        <p class="lead">Що зберігає сайт учасників Kyiv Cinema Society, навіщо і як це видалити.</p>
        <h2>Що ми зберігаємо</h2>
        <ul>
          <li><strong>Вашу електронну адресу</strong>: для входу (одноразові коди або Google) і для надсилання квитків, підтверджень місць та інших листів клубу.</li>
          <li><strong>Ваше імʼя для відображення</strong>, яке бачать інші учасники, а також необовʼязкові біо та улюблені фільми.</li>
          <li><strong>Необовʼязкові контакти</strong>: нік у Telegram і номер WhatsApp. Їх бачать лише організатори.</li>
          <li><strong>Фото</strong>: аватар, якщо ви його завантажили (бачать учасники). Організатори також можуть зберігати приватне фото, щоб упізнавати учасників на вході; на сайті воно ніколи не показується.</li>
          <li><strong>Квитки та запити на місця</strong>: що ви купили чи запитали, введені імена гостей і коди квитків. Ведучий показу бачить імена тих, хто купив на нього квитки, але не контакти.</li>
          <li><strong>Відвідування</strong>: які покази ви відвідали (за квитками, підтвердженими місцями або вашим «Я там був(-ла)»), і значки та статистика на цій основі.</li>
          <li><strong>Ваша активність</strong>: оцінки, короткі відгуки, серця в «Майбутніх фільмах», відповіді в «Кінопробах» і голоси в опитуваннях.</li>
        </ul>
        <h2>Вхід через Google</h2>
        <p>Якщо ви обираєте «Продовжити з Google», Google передає нам вашу електронну адресу та імʼя. Ми використовуємо їх лише для входу до вашого облікового запису; ми не отримуємо ваш пароль Google чи доступ до будь-чого іншого у вашому обліковому записі Google.</p>
        <h2>Хто обробляє дані</h2>
        <ul>
          <li><strong>Платежі</strong> обробляє <strong>Stripe</strong>. Дані вашої картки передаються Stripe і ніколи не потрапляють до нас; ми бачимо лише суму, дату та номер платежу.</li>
          <li><strong>Листи</strong> надсилаються через <strong>Amazon SES</strong>.</li>
          <li>Сайт і дані розміщені на <strong>Amazon Web Services</strong> (вхід, база даних і зберігання файлів).</li>
        </ul>
        <p>Ми не продаємо ваші дані й не використовуємо їх для реклами. Ваш браузер зберігає сеанс входу, щоб ви залишалися в системі; вихід його видаляє.</p>
        <h2>Видалення облікового запису</h2>
        <p>Напишіть на <a href="mailto:chad@graciafilms.com">chad@graciafilms.com</a> з адреси, з якою ви входите, і попросіть видалити обліковий запис. Ми видалимо його та наведені вище персональні дані. Платіжні записи, які Stripe має зберігати для обліку, залишаються у Stripe.</p>
        <h2>Питання</h2>
        <p>Пишіть на <a href="mailto:chad@graciafilms.com">chad@graciafilms.com</a>.</p>`,
      terms: `<h1>Умови</h1>
        <p class="lead">Короткі правила клубу для сайту учасників Kyiv Cinema Society.</p>
        <h2>Участь</h2>
        <p>Сайт учасників призначений для тих, хто приходить на покази Kyiv Cinema Society. Не передавайте свій обліковий запис іншим і вказуйте правдиві дані.</p>
        <h2>Квитки</h2>
        <ul>
          <li>Один квиток — це одне місце на зазначеному показі. Покажіть код квитка або лист на вході.</li>
          <li>Ціну видно до оплати; платіж обробляє Stripe.</li>
          <li>Квитки не підлягають поверненню. Якщо не зможете прийти, повідомте нас на сторінці фільму: тоді ви даруєте свій квиток, і місце дістанеться комусь іншому. Якщо ми скасуємо показ, ми повернемо кошти.</li>
          <li>Дати, час, місце й фільми можуть змінюватися; ми повідомимо власників квитків електронною поштою.</li>
        </ul>
        <h2>Поведінка</h2>
        <p>Поважайте інших гостей, організаторів і місце показу. Під час фільму телефони беззвучно й екрани вимкнені. Організатори можуть не впустити чи попросити піти тих, хто заважає показу, і закрити облікові записи, якими зловживають.</p>
        <h2>Приватні покази</h2>
        <p>Приватні покази — за запрошенням, кількість місць обмежена. Підтвердження — на розсуд організаторів. Адресу та деталі прибуття надсилаємо лише підтвердженим гостям: будь ласка, не поширюйте їх.</p>
        <h2>Відвідування, значки й оцінки</h2>
        <p>Зарахування, значки, рейтинги та оцінки — для задоволення. Організатори можуть виправляти записи про відвідування.</p>
        <h2>Контакти</h2>
        <p><a href="mailto:chad@graciafilms.com">chad@graciafilms.com</a>. Див. також <a href="/privacy" data-link>політику конфіденційності</a>.</p>`,
    },
  };
  const legalUpdated = () => (lang === "uk" ? "Оновлено: " : "Last updated: ") + fmtLong(LEGAL_UPDATED);

  // ---------------- views ----------------
  const VIEWS = {
    async home() {
      const c = await catalog();
      const today = todayKyiv();
      const up = upcoming(c, today);
      const recent = recentSlugs(c, today);
      if (ME) {
        setTitle(t("hub.title"));
        const first = (ME.name || "").trim().split(/\s+/)[0];
        // next screening first; then the two following public ones (VIPs: every private one too), one line each
        const pub = up.slice(1).filter((s) => !s.invitation).slice(0, 2);
        const also = up.slice(1).filter((s) => s.invitation || pub.includes(s));
        const y = todayKyiv().slice(0, 4);
        view.innerHTML = `<div class="hub-hello">${avatarImg(ME.avatar, "avatar-sm")}<h1>${esc(first ? t("hub.hi", { name: first }) : t("hub.welcome"))}</h1></div>
          <div class="hub-top">
            <div class="hub-main">
              <section class="hub-next"><h2>${esc(t("hub.next"))}</h2>
                ${up.length ? calList(c, up.slice(0, 1)) : empty("cal.empty", "cal.emptyHint")}
                ${also.length ? `<h3 class="up-h">${esc(t("hub.also"))}</h3>${upRows(c, also)}` : ""}
                ${up.length > 1 ? `<p><a class="back" href="/calendar" data-link>${esc(t("hub.allUpcoming", { n: up.length }))}</a></p>` : ""}
              </section>
              <div id="nudge">${nudge(c)}</div>
              <div id="hub-poll"></div>
            </div>
            <section class="hub-badges"><h2>${esc(t("hub.badges"))}</h2>${badgeBox(MYC)}${filmsBox(MYC)}${achStrip(ACH)}</section>
          </div>
          ${recapCard()}
          <section class="lb" id="lb"></section>
          <section class="twins" id="twins"></section>
          ${topRated(c).length ? `<h2>${esc(t("rt.top"))}</h2><div class="strip">${topRated(c).map((s) => card(c, c.films[s])).join("")}</div>` : ""}
          <h2>${esc(t("hub.recent"))}</h2>
          <div class="strip">${recent.slice(0, 12).map((s) => card(c, c.films[s], fmtShort(lastDate(c, s, today)))).join("")}</div>
          <p><a class="back" href="/archive" data-link>${esc(t("hub.allFilms"))}</a> · <a class="back" href="/recap/${y}" data-link>${esc(t("rc.link", { y: y }))}</a></p>`;
        leaderboard("all");
        twins(c);
        loadPolls().then(async (p) => {
          const recent = p.closed && (p.closed.closesEpoch || 0) > Date.now() / 1000 - 45 * 86400;  // "Members chose" for 45 days
          if (!p.open && !recent) return;
          await future(); const el = document.getElementById("hub-poll"); if (el) el.innerHTML = pollBox(c, p.open, p.open ? null : p.closed);
          const nd = p.open && document.querySelector('.nudge[data-kind="hearts"]'); if (nd) nd.remove();  // the open vote already asks
        });
        return;
      }
      setTitle("");
      if (ME_ERR) { view.innerHTML = accountErr(); return; }
      view.innerHTML = `<div class="signin-prompt">
          <div><strong>${esc(t("home.promptTitle"))}</strong><p class="hint">${esc(t("home.promptText"))}</p></div>
          <a class="btn" href="/signin" data-link>${esc(t("nav.signin"))}</a>
        </div>
        ${header("cal.title", "cal.lead")}
        ${up.length ? calList(c, up) : empty("cal.empty", "cal.emptyHint")}
        <h2 class="section-h">${esc(t("arc.title"))}</h2>
        <p class="lead">${esc(t("arc.lead"))} <a class="back" href="/archive" data-link>${esc(t("home.filter"))}</a></p>
        ${grid(c, recent.slice(0, 12), today)}
        <p><a class="back" href="/archive" data-link>${esc(t("hub.allFilms"))}</a></p>`;
    },

    async calendar() {
      setTitle(t("nav.calendar"));
      const c = await catalog();
      const today = todayKyiv();
      const up = upcoming(c, today);
      if (!up.length) { view.innerHTML = header("cal.title", "cal.lead") + empty("cal.empty", "cal.emptyHint"); return; }
      const months = [...new Set(up.map((s) => s.date.slice(0, 7)))];
      view.innerHTML = header("cal.title", "cal.lead") + months.map((m) =>
        `<h2 class="cal-month">${esc(fmtDay(m + "-01", { year: "numeric", month: "long" }))}</h2>${calList(c, up.filter((s) => s.date.startsWith(m)))}`).join("");
    },

    async archive() {
      setTitle(t("nav.archive"));
      const c = await catalog();
      const today = todayKyiv();
      const pastSlugs = [];
      c.screenings.filter((s) => s.date < today).forEach((s) => { if (!pastSlugs.includes(s.slug)) pastSlugs.push(s.slug); });
      pastSlugs.sort((a, b) => lastDate(c, b, today).localeCompare(lastDate(c, a, today)));

      const q = new URLSearchParams(location.search);
      const st = { q: q.get("q") || "", year: q.get("year") || "", genre: q.get("genre") || "", country: q.get("country") || "", decade: q.get("decade") || "", seen: ME ? (q.get("seen") || "") : "", sort: q.get("sort") === "rated" ? "rated" : "" };
      const years = [...new Set(c.screenings.filter((s) => s.date < today).map((s) => s.date.slice(0, 4)))].sort().reverse();
      const opts = (type) => {
        const m = {};
        pastSlugs.forEach((s) => filmTags(c.films[s]).filter((x) => x.type === type).forEach((x) => { m[x.s] = x.n; }));
        return Object.entries(m).sort((a, b) => a[1].localeCompare(b[1]));
      };
      const sel = (name, label, items) => `<label class="filter">${esc(t(label))}<select name="${name}">
        <option value="">${esc(t("arc.any"))}</option>${items.map(([v, n]) => `<option value="${esc(v)}"${st[name] === v ? " selected" : ""}>${esc(n)}</option>`).join("")}</select></label>`;

      view.innerHTML = filmTabs("archive") + header("arc.title", "arc.lead") + `
        <form class="filters" id="af" role="search">
          <label class="filter filter-search">${esc(t("arc.search"))}<input type="search" name="q" value="${esc(st.q)}" autocomplete="off"></label>
          ${sel("year", "arc.yearScreened", years.map((y) => [y, y]))}
          ${sel("genre", "arc.genre", opts("genre"))}
          ${sel("country", "arc.country", opts("country"))}
          ${sel("decade", "arc.decade", opts("decade"))}
          ${ME ? sel("seen", "seen.filter", [["yes", t("seen.yes")], ["no", t("seen.no")]]) : ""}
          <label class="filter">${esc(t("rt.sort"))}<select name="sort"><option value="">${esc(t("rt.sortRecent"))}</option><option value="rated"${st.sort === "rated" ? " selected" : ""}>${esc(t("rt.sortRated"))}</option></select></label>
          <button class="btn btn-ghost btn-small" type="reset">${esc(t("arc.clear"))}</button>
        </form>
        <p class="hint arc-count" id="ac"></p>
        <div id="ag"></div>
        <p class="arc-browse"><a href="/tags" data-link>${esc(t("arc.browse"))}</a></p>`;

      const form = document.getElementById("af");
      const norm = (s) => String(s || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();
      function apply() {
        const needle = norm(st.q.trim());
        const kcs = kcsSeen(), other = elseSeen();
        const list = pastSlugs.filter((s) => {
          if (st.seen && (kcs.has(s) || other.has(s)) !== (st.seen === "yes")) return false;
          const f = c.films[s];
          const tags = filmTags(f);
          if (st.year && !(c.byFilm[s] || []).some((x) => x.date < today && x.date.startsWith(st.year))) return false;
          if (st.genre && !tags.some((x) => x.type === "genre" && x.s === st.genre)) return false;
          if (st.country && !tags.some((x) => x.type === "country" && x.s === st.country)) return false;
          if (st.decade && f.decade !== st.decade) return false;
          if (needle) {
            const hay = norm([f.title].concat((c.byFilm[s] || []).map((x) => x.title), tags.filter((x) => CREW_ROLES.includes(x.type) || x.type === "actor").map((x) => x.n)).join(" | "));
            if (!hay.includes(needle)) return false;
          }
          return true;
        });
        if (st.sort === "rated") {
          const pos = new Map(pastSlugs.map((s, i) => [s, i]));
          list.sort((a, b) => (RATINGS[b] ? RATINGS[b].avg : -1) - (RATINGS[a] ? RATINGS[a].avg : -1) || pos.get(a) - pos.get(b));
        }
        document.getElementById("ac").textContent = list.length === 1 ? t("arc.count1") : t("arc.count", { n: list.length });
        document.getElementById("ag").innerHTML = list.length ? grid(c, list, today) : empty("arc.empty", "arc.emptyHint");
        const p = new URLSearchParams();
        Object.entries(st).forEach(([k, v]) => { if (v) p.set(k, v); });
        history.replaceState(null, "", "/archive" + (p.toString() ? "?" + p : ""));
      }
      form.addEventListener("input", (e) => { if (e.target.name) { st[e.target.name] = e.target.value; apply(); } });
      form.addEventListener("submit", (e) => e.preventDefault());
      form.addEventListener("reset", () => { setTimeout(() => { Object.keys(st).forEach((k) => { st[k] = ""; }); apply(); }, 0); });
      apply();
    },

    async film(slug) {
      const c = await catalog();
      const f = c.films[slug];
      if (!f) { const F = await future(); if (F.bySlug[slug]) return candidateFilm(c, F.bySlug[slug]); }
      if (!f && !ME) {
        // Upcoming private screenings are members-only: sign in, then come back here.
        try { sessionStorage.setItem("kcs.next", location.pathname); } catch (e) { /* ignore */ }
        setTitle(t("film.notFound")); view.innerHTML = `<p><a href="/archive" data-link>${esc(t("film.back"))}</a></p>` + empty("film.notFound", "") + `<p><a class="btn" href="/signin" data-link>${esc(t("rv.signIn"))}</a></p>`; return;
      }
      if (!f) { setTitle(t("film.notFound")); view.innerHTML = `<p><a href="/archive" data-link>${esc(t("film.back"))}</a></p>` + empty("film.notFound", ""); return; }
      setTitle(f.title);
      const today = todayKyiv();
      const shows = c.byFilm[slug] || [];
      const crew = f.crew || {};
      const row = (label, items, type) => items && items.length ? `<dt>${esc(t(label))}</dt><dd>${items.map((x) => tagLink(type, x)).join(" ")}</dd>` : "";
      const showRow = (s) => `<li>
              <span class="show-date">${esc(fmtLong(s.date))}${TIMES[s.id] ? ", " + esc(TIMES[s.id]) : ""}</span>
              ${showNote(s) ? `<span class="hint"> — ${noteHtml(s)}</span>` : ""}${hostName(s) ? ` <span class="hint">·</span> ${hostHtml(s)}` : ""}
              ${s.venue && !showNote(s).includes(s.venue) ? `<span class="hint"> · ${esc(s.venue)}</span>` : ""}${rsvpTime(c, s) ? `<span class="hint"> · ${esc(rsvpTime(c, s))}</span>` : ""}
              ${s.special ? ` <span class="badge badge-special">${esc(t("film.special"))}</span>` : ""}
              ${s.date < today ? claimCtl(s) : ""}
              ${ME && ME.isAdmin && s.event !== "intermission" && s.event !== "special" ? `<form class="host-admin" data-sid="${esc(s.id)}"><label>${esc(t("ta.hostShort"))} <input name="host" maxlength="80" value="${esc(HOSTS[s.id] || "")}"></label>
                <input type="hidden" name="sub" value=""><span class="host-linked hint">${HOST_PIDS[s.id] ? `${esc(t("ha.linked"))} <button type="button" class="linkish host-unlink">${esc(t("ha.unlink"))}</button>` : esc(t("ha.plain"))}</span>
                <label class="host-find">${esc(t("ha.find"))} <input name="q" autocomplete="off" placeholder="${esc(t("ha.findPh"))}"></label>
                <button class="btn-small">${esc(t("prof.save"))}</button><ul class="host-results"></ul></form>` : ""}
              ${s.date >= today ? ` <span class="badge badge-up">${esc(t("film.upcoming"))}</span> ${reserveCtl(c, s, true)}` : ""}
            </li>`;
      const next = shows.filter((s) => s.date >= today), been = shows.filter((s) => s.date < today);
      view.innerHTML = `
        <p><a href="/archive" data-link class="back">${esc(t("film.back"))}</a></p>
        <article class="film">
          <div class="film-poster">${poster(f, "poster poster-lg")}</div>
          <div class="film-main">
            <div class="badges">${[...new Set(shows.map((s) => s.invitation ? t("film.private") : s.series))].map((s) => `<span class="badge">${esc(s)}</span>`).join("")}${flagChips(f)}</div>
${(() => { const ev = shows.find((s) => s.eventTitle && s.date >= today); return ev ? `<p class="event-title">${esc(ev.eventTitle.split(":")[0])}</p>` : ""; })()}
                        <h1>${esc(f.title)} ${f.year ? `<span class="film-year">${esc(f.year)}</span>` : ""}</h1>
            ${ME ? `<p class="film-seen">${seenCtl(slug, true)}</p>` : ""}
            ${(crew.director || []).length ? `<p class="film-by">${crew.director.map((d) => tagLink("director", d)).join(", ")}</p>` : ""}
            ${shows.filter((s) => s.invitation && s.date >= today && (!ME || (c.rsvp || {})[s.id])).map((s) => rsvpBox(c, s)).join("")}
            ${shows.filter((s) => !s.invitation && s.date >= today && tkFor(s.id)).map((s) => ticketBox(s, f)).join("")}
            ${ME ? shows.filter((s) => HOST_PIDS[s.id] && HOST_PIDS[s.id] === ME.pid).map((s) => `<section class="card host-sales" data-sid="${esc(s.id)}"><h2>${esc(t("hs.title"))}</h2><p class="hint">${esc(t("loading"))}</p></section>`).join("") : ""}
            ${f.rating ? `<p class="rating"><a href="${esc(f.letterboxdUrl)}" target="_blank" rel="noopener" title="${esc(t("film.rating"))}">${esc(t("rt.letterboxd", { a: Number(f.rating).toFixed(2) }))}</a>${f.ratingCount ? ` <span class="hint">(${esc(t("film.ratings", { n: fmtNum(f.ratingCount) }))})</span>` : ""}${RATINGS[slug] ? ` <span class="members-rating">${esc(t("rt.members", { a: RATINGS[slug].avg.toFixed(1), n: RATINGS[slug].n }))}</span>` : ""}</p>` : RATINGS[slug] ? `<p class="rating"><span class="members-rating">${esc(t("rt.members", { a: RATINGS[slug].avg.toFixed(1), n: RATINGS[slug].n }))}</span></p>` : ""}
            ${ME && kcsSeen().has(slug) ? `<p class="my-rating"><span class="eyebrow">${esc(t("rt.yours"))}</span> ${starsCtl(slug)}</p>${myReviewForm(slug)}`
              : shows.some((s) => s.date < today) ? `<p class="my-rating locked"><span class="eyebrow">${esc(t("rt.yours"))}</span> ${starsCtl(slug, true)}</p>` : ""}
            ${f.tagline ? `<p class="tagline">${esc(f.tagline)}</p>` : ""}
            ${f.synopsis ? `<p class="synopsis">${esc(f.synopsis)}</p>` : ""}
            <dl class="kv facts">
              ${f.runtime ? `<dt>${esc(t("film.length"))}</dt><dd>${esc(t("film.runtime", { n: f.runtime }))}</dd>` : ""}
              ${row("film.countries", f.countries, "country")}
              ${row("film.languages", f.languages, "language")}
              ${row("film.genres", f.genres, "genre")}
              ${f.decade ? `<dt>${esc(t("film.decade"))}</dt><dd>${tagLink("decade", { s: f.decade, n: f.decade })}</dd>` : ""}
            </dl>
            <div id="shows">${next.length ? `<h2>${esc(t("film.coming"))}</h2><ul class="shows">${next.map(showRow).join("")}</ul>` : ""}
            ${been.length ? `<h2>${esc(t("film.screened"))}</h2>${ME ? "" : `<p class="hint"><a href="/signin" data-link>${esc(t("film.signInToMark"))}</a></p>`}<ul class="shows">${been.map(showRow).join("")}</ul>` : ""}</div>
            ${CREW_ROLES.some((r) => (crew[r] || []).length) ? `<h2>${esc(t("film.crew"))}</h2><dl class="kv">${CREW_ROLES.map((r) => (crew[r] || []).length ? `<dt>${esc(t("role." + r))}</dt><dd>${crew[r].map((p) => tagLink(r, p)).join(", ")}</dd>` : "").join("")}</dl>` : ""}
            ${(f.cast || []).length ? `<h2>${esc(t("film.cast"))}</h2><ul class="cast">${f.cast.slice(0, 8).map((p) => `<li>${tagLink("actor", p)}${p.c ? ` <span class="hint">${esc(p.c)}</span>` : ""}</li>`).join("")}</ul>` : ""}
            ${flagAdmin(f)}
            ${ME && ME.isAdmin ? shows.filter((s) => s.event === "intermission").map((s) => `<section class="rsvp-admin" data-sid="${esc(s.id)}"></section>`).join("") : ""}
            ${ME ? `<section id="reviews"></section>` : ""}
            ${shows.some((s) => s.date < today) ? `<section id="discussion" class="discussion">${ME ? "" : `<h2>${esc(t("dc.title"))}</h2><p class="hint"><a href="/signin?next=${encodeURIComponent("/film/" + slug + "#discussion")}" data-link>${esc(t("dc.signIn"))}</a></p>`}</section>` : ""}
          </div>
        </article>`;
      if (ME) loadReviews(slug);
      view.querySelectorAll(".host-sales").forEach(loadHostSales);
      if (ME && shows.some((s) => s.date < today)) loadDiscussion(slug);
      bindRsvp(c);
      bindTickets(slug);
      if (ME && ME.isAdmin) view.querySelectorAll(".rsvp-admin").forEach(async (box) => {
        try { const r = await api("GET", "/admin/rsvps?sid=" + encodeURIComponent(box.dataset.sid)); rsvpAdmin(box, r.screenings[0]); } catch (e) { box.innerHTML = errMsg(e); }
      });
      if (location.hash === "#rsvp") { const el = document.getElementById("rsvp"); if (el) el.scrollIntoView(); }
    },

    async future() {
      setTitle(t("fut.title"));
      const c = await catalog();
      const F = await future();
      const q = new URLSearchParams(location.search);
      const st = { tab: q.get("tab") === "mine" ? "mine" : "", q: q.get("q") || "", decade: q.get("decade") || "", type: ["silent", "bw"].includes(q.get("type")) ? q.get("type") : "", sort: q.get("sort") || "" };
      const confirmedL = F.list.filter((f) => f.confirmed);
      if (st.sort === "wanted" && !(ME && ME.isOwner)) st.sort = "";  // counts are the owner's only
      const decades = [...new Set(F.list.map((f) => f.decade).filter(Boolean))].sort();
      view.innerHTML = filmTabs("future") + header("fut.title", "fut.lead") + `<section class="stest" id="screen-test">${ME ? "" : stHead() + `<p><a class="btn" href="/signin?next=/future" data-link>${esc(t("st.signIn"))}</a></p>`}</section>` + suggestBox(F) + `
        ${confirmedL.length || ME ? `<section class="fut-coming" id="fut-coming">${confirmedL.length ? `<h2>${esc(t("fut.coming"))}</h2><p class="hint">${esc(t("fut.comingLead"))}</p>
          <div class="strip">${confirmedL.map((f) => candCard(c, f)).join("")}</div>` : ""}<div id="fut-poll"></div></section>` : ""}
        <nav class="tabs fut-tabs"><a href="/future" data-link class="${st.tab ? "" : "on"}">${esc(t("fut.all"))}</a>
          <a href="/future?tab=mine" data-link class="${st.tab ? "on" : ""}">${esc(t("fut.mine"))}${ME ? ` (${myWants().size})` : ""}</a></nav>
        <form class="filters" id="ff" role="search">
          <label class="filter filter-search">${esc(t("fut.search"))}<input type="search" name="q" value="${esc(st.q)}" autocomplete="off"></label>
          <label class="filter">${esc(t("fut.flagFilter"))}<select name="type"><option value="">${esc(t("fut.flagAny"))}</option>
            <option value="silent"${st.type === "silent" ? " selected" : ""}>${esc(t("fut.onlySilent"))}</option><option value="bw"${st.type === "bw" ? " selected" : ""}>${esc(t("fut.onlyBw"))}</option></select></label>
          <label class="filter">${esc(t("fut.decade"))}<select name="decade"><option value="">${esc(t("arc.any"))}</option>${decades.map((d) => `<option${st.decade === d ? " selected" : ""}>${esc(d)}</option>`).join("")}</select></label>
          <label class="filter">${esc(t("fut.sort"))}<select name="sort">${[["", "fut.sortRandom"], ...(ME && ME.isOwner ? [["wanted", "fut.sortWanted"]] : []), ["new", "fut.sortYearNew"], ["old", "fut.sortYearOld"], ["rating", "fut.sortRating"]]
            .map(([v, k]) => `<option value="${v}"${st.sort === v ? " selected" : ""}>${esc(t(k))}</option>`).join("")}</select></label>
        </form>
        <p class="hint arc-count" id="fc"></p><div class="film-grid" id="fg"></div>
        <p class="fut-more"><button type="button" class="btn btn-ghost" id="fmore" hidden>${esc(t("fut.more"))}</button></p>`;
      bindSuggest(F);
      if (ME) loadScreenTest(F);
      if (ME) loadPolls().then((p) => { const el = document.getElementById("fut-poll"); if (el && (p.open || p.closed)) el.innerHTML = pollBox(c, p.open, p.closed); });
      // Daily shuffle: stable within a day (seeded by today's Kyiv date), different tomorrow.
      let seed = 0;
      for (const ch of todayKyiv()) seed = (seed * 31 + ch.charCodeAt(0)) >>> 0;
      const rnd = () => { seed = (seed + 0x6D2B79F5) >>> 0; let x = seed; x = Math.imul(x ^ (x >>> 15), x | 1); x ^= x + Math.imul(x ^ (x >>> 7), x | 61); return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
      const shuffled = F.list.slice().sort((a, b) => a.slug.localeCompare(b.slug));
      for (let i = shuffled.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]]; }
      const norm = (x) => String(x || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
      const hay = new Map(F.list.map((f) => [f.slug, norm([f.title, (f.dirs || []).join(" "), (f.cast || []).join(" ")].join(" | "))]));
      const PAGE = 48;
      let rows = [], shown = 0, io = null;
      const grid = document.getElementById("fg"), more = document.getElementById("fmore");
      function page() {
        grid.insertAdjacentHTML("beforeend", rows.slice(shown, shown + PAGE).map((f) => candCard(c, f)).join(""));
        shown = Math.min(rows.length, shown + PAGE);
        more.hidden = shown >= rows.length;
      }
      function apply() {
        const needle = norm(st.q.trim());
        const mine = myWants();
        rows = shuffled.filter((f) => (!st.tab || mine.has(f.slug)) && (!st.decade || f.decade === st.decade) && (!st.type || flagOf(f, st.type))
          && (!needle || hay.get(f.slug).includes(needle)));
        const by = { wanted: (a, b) => (WANTS[b.slug] || 0) - (WANTS[a.slug] || 0), new: (a, b) => (b.year || 0) - (a.year || 0),
          old: (a, b) => (a.year || 9999) - (b.year || 9999), rating: (a, b) => (b.rating || 0) - (a.rating || 0) }[st.sort];
        if (by) rows = rows.slice().sort(by);
        document.getElementById("fc").textContent = t("fut.count", { n: rows.length });
        grid.innerHTML = "";
        shown = 0;
        if (st.tab && !ME) { grid.innerHTML = `<p class="hint"><a href="/signin" data-link>${esc(t("fut.signInMine"))}</a></p>`; more.hidden = true; }
        else if (!rows.length && st.tab) { grid.innerHTML = empty("fut.mineEmpty", ""); more.hidden = true; }
        else page();
        const p = new URLSearchParams();
        Object.entries(st).forEach(([k, v]) => { if (v) p.set(k, v); });
        history.replaceState(null, "", "/future" + (p.toString() ? "?" + p : ""));
      }
      const form = document.getElementById("ff");
      form.addEventListener("input", (e) => { if (e.target.name) { st[e.target.name] = e.target.value; apply(); } });
      form.addEventListener("submit", (e) => e.preventDefault());
      more.onclick = page;
      if ("IntersectionObserver" in window) {
        io = new IntersectionObserver((es) => { if (es.some((x) => x.isIntersecting) && !more.hidden) page(); }, { rootMargin: "600px" });
        io.observe(more);
      }
      apply();
    },

    async badges() {
      if (!ME) { go("/signin"); return; }
      setTitle(t("bg.title"));
      const r = await api("GET", "/me/badges");
      const holders = (n) => n === 1 ? t("bg.holders1") : t("bg.holders", { n: n });
      view.innerHTML = header("bg.title", "bg.lead") + `
        <section id="tiers" class="bg-section"><h2>${esc(t("bg.tiers"))}</h2><p class="hint">${esc(t("bg.tiersLead"))} ${esc(t("bg.yourTotal", { n: r.myTotal }))}</p>
          <ol class="tier-ladder">${r.tiers.map((x) => { const mine = r.myTier && r.myTier.min === x.min;
            return `<li class="${mine ? "mine" : ""}"><strong>${esc(tierName(x))}</strong> <span class="hint">${esc(t("bg.min", { n: x.min }))}</span>
              <span class="hint">${esc(holders(x.holders))}</span>${mine ? ` <span class="badge badge-ok">${esc(t("bg.you"))}</span>` : ""}</li>`; }).join("")}</ol></section>
        <section class="bg-section"><h2>${esc(t("bg.achievements"))}</h2>
          <ul class="ach-grid bg-grid">${r.achievements.map((a) => { const pct = Math.round(Math.min(1, a.value / a.target) * 100);
            return `<li class="ach ${a.earned ? "earned" : "locked"}" id="${esc(a.id)}"><span class="ach-icon" aria-hidden="true">${esc(a.icon || "★")}</span>
              <span class="ach-body"><strong>${esc(achName(a))}</strong><span class="hint">${esc(achDesc(a))}</span>
              <span class="hint">${esc(holders(a.holders))}${a.earned ? " · ✓ " + esc(t("bg.earned")) : ""}</span>
              ${a.earned ? "" : `<span class="progress" role="progressbar" aria-valuemin="0" aria-valuemax="${a.target}" aria-valuenow="${Math.min(a.value, a.target)}" aria-label="${esc(achName(a))}"><span style="width:${pct}%"></span></span>
              <span class="hint">${esc(t("ach.progress", { v: Math.min(a.value, a.target), t: a.target }))}</span>`}</span></li>`; }).join("")}</ul></section>`;
      const id = decodeURIComponent(location.hash.slice(1));
      const el = id && document.getElementById(id);
      if (el) { el.classList.add("hl"); el.scrollIntoView({ block: "center" }); }
    },

    async member(pid) {
      if (ME && ME.isAdmin) return adminMember(pid);  // admins: the one full admin view of this member
      const c = await catalog(), F = await future();
      let p;
      try {
        if (!ME) throw new Error("signed out");
        p = (await api("GET", "/me/member?id=" + encodeURIComponent(pid))).profile;
      } catch (e) {
        // signed out, or a hidden profile: the minimal host view (name, photo, About me, hosted screenings) for hosts
        let h = null;
        try { h = (await api("GET", "/public/host?id=" + encodeURIComponent(pid))).host; } catch (e2) { /* not a host */ }
        if (!h) { if (!ME) { go("/signin?next=" + encodeURIComponent(location.pathname)); return; } setTitle(t("mp.notFound")); view.innerHTML = empty("mp.notFound", ""); return; }
        setTitle(h.name);
        view.innerHTML = `<article class="member-profile">
          <header class="recap-head">${avatarImg(h.avatar, "avatar-md")}<div><h1>${esc(h.name)}</h1><p class="hint">${esc(t("mp.hostView"))}</p></div></header>
          ${bioHtml(h)}${hostedHtml(c, h.hosted)}</article>`;
        return;
      }
      setTitle(p.name || t("lb.member"));
      const film = (slug) => c.films[slug] || F.bySlug[slug] || { slug: slug, title: slug };
      const filmCard = (slug) => c.films[slug] ? card(c, c.films[slug]) : F.bySlug[slug] ? candCard(c, F.bySlug[slug]) : card(c, film(slug));
      view.innerHTML = `${p.own && !p.public ? `<p class="msg vote-locked-msg">${esc(t("mp.preview"))}</p>` : ""}
        <article class="member-profile">
          <header class="recap-head">${avatarImg(p.avatar, "avatar-md")}<div><h1>${esc(p.name || t("lb.member"))}</h1>
            <p class="hint">${p.tier ? tierChip(p.tier) + " " : ""}${p.screenings} ${esc(t("mp.screenings"))}</p></div></header>
          ${bioHtml(p)}${hostedHtml(c, p.hosted || [])}
          ${p.favourites.length ? `<h2>${esc(t("mp.favs").replace(/ \(.*\)$/, ""))}</h2><div class="film-grid">${p.favourites.map(filmCard).join("")}</div>` : ""}
          ${p.films.length ? `<h2>${esc(t("mp.films"))} <span class="hint">(${p.films.length})</span></h2><div class="film-grid">${p.films.map((slug) => { const fl = c.films[slug] || { slug: slug, title: slug };
            return `<a class="card-film" href="/film/${encodeURIComponent(slug)}" data-link>${poster(fl)}<span class="cf-title">${esc(fl.title)}</span></a>`; }).join("")}</div>` : ""}
          ${p.badges.length ? `<h2>${esc(t("mp.badges"))}</h2><ul class="recap-ach">${p.badges.map((a) => `<li>${achChip(a, true)}</li>`).join("")}</ul>` : ""}
          ${p.hearts.length ? `<h2>${esc(t("mp.hearts"))}</h2><div class="film-grid">${p.hearts.map((slug) => F.bySlug[slug] ? candCard(c, F.bySlug[slug]) : "").join("")}</div>` : ""}
        </article>`;
    },

    async recap(year, token) {
      const c = await catalog();
      let r, share = null;
      try {
        if (token) {
          try { r = (await api("GET", "/public/recap?token=" + encodeURIComponent(token))).recap; }
          catch (e) {
            // hidden profile (or private): the owner, signed in, still sees their own recap
            if (!ME) throw e;
            const b = await api("GET", "/me/recap?year=" + encodeURIComponent(year));
            if (!b.share || b.share.token !== token) throw e;
            r = b.recap; share = b.share; token = "";
          }
        } else if (ME) { const b = await api("GET", "/me/recap?year=" + encodeURIComponent(year)); r = b.recap; share = b.share; }
        else { go("/signin?next=" + encodeURIComponent("/recap/" + year)); return; }
      } catch (e) { setTitle(t("rc.notFound")); view.innerHTML = empty("rc.notFound", ""); return; }
      const ttl = token ? t("rc.titleOf", { name: r.name || t("rv.member"), y: r.year }) : t("rc.title", { y: r.year });
      setTitle(ttl);
      const link = share && share.token ? location.origin + "/recap/" + r.year + "/" + share.token : "";
      view.innerHTML = `<article class="recap">
        <header class="recap-head">${avatarImg(r.avatar, "avatar-md")}<h1>${esc(ttl)}</h1></header>
        ${r.films.length ? `<div class="recap-stats">
          <div><strong>${r.screenings}</strong><span>${esc(t("rc.screenings"))}</span></div>
          <div><strong>${r.pct}%</strong><span>${esc(t("rc.pct"))}</span></div>
          ${r.zubyria ? `<div><strong>${r.zubyria}</strong><span>${esc(t("rc.zub"))}</span></div>` : ""}
          ${r.intermission ? `<div><strong>${r.intermission}</strong><span>${esc(t("rc.inter"))}</span></div>` : ""}
          ${(r.fromList || []).length ? `<div><strong>${r.fromList.length}</strong><span>${esc(t("rc.fromList"))}</span></div>` : ""}
          ${r.tier ? `<div><strong class="recap-tier">${tierChip(r.tier, "plain")}</strong><span>${esc(t("rc.badge"))}${r.tier && (!r.tierBefore || r.tierBefore.min !== r.tier.min) ? " · " + esc(t("rc.newBadge")) : ""}</span></div>` : ""}
        </div>
        ${r.topPick ? `<h2>${esc(t("rc.top"))}</h2><div class="recap-top">${card(c, c.films[r.topPick.slug] || { slug: r.topPick.slug, title: r.topPick.title }, "★ " + r.topPick.rating.toFixed(1))}</div>` : ""}
        ${r.achievements.length ? `<h2>${esc(t("rc.badges"))}</h2><ul class="recap-ach">${r.achievements.map((a) => `<li>${achChip(a, true)}</li>`).join("")}</ul>` : ""}
        <h2>${esc(t("rc.films"))}</h2>
        <div class="film-grid">${r.films.map((a) => card(c, c.films[a.slug] || { slug: a.slug, title: a.title }, fmtShort(a.date))).join("")}</div>`
        : `<p class="lead">${esc(t("rc.none"))}</p>`}
        <div class="recap-actions">
          ${r.films.length ? `<div class="row-actions">${share && share.public && link ? `<button type="button" class="btn" id="rc-share">${esc(t("rc.share"))}</button>` : ""}
            <button type="button" class="btn btn-ghost" id="rc-story">${esc(t("rc.stories"))}</button>
            <button type="button" class="btn btn-ghost" id="rc-img">${esc(t("rc.image"))}</button></div>` : ""}
          ${share && share.hidden ? `<p class="msg">${esc(t("rc.hiddenNote"))} <a href="/profile?s=settings" data-link>${esc(t("nav.profile"))} →</a></p>` : ""}
          ${share ? `${share.public && link ? `<p class="recap-link"><span class="hint">${esc(t("rc.shareLink"))}:</span> <a href="${esc(link)}">${esc(link)}</a> <button type="button" class="btn btn-small btn-ghost" id="rc-copy">${esc(t("rc.copy"))}</button></p>` : ""}` : ""}
          <div id="rc-msg" aria-live="polite"></div>
          ${share && ME && ME.isAdmin ? `<section class="card rcm" id="rcm"></section>` : ""}
        </div></article>`;
      const shareTitle = r.name ? t("rc.titleOf", { name: r.name, y: r.year }) : ttl;
      if (share && share.public && !share.hidden && r.films.length) uploadRecapPreview(c, r, shareTitle);
      const sh = document.getElementById("rc-share");
      if (sh) sh.onclick = async () => {
        const data = { title: t("rc.shareText", { y: r.year }), text: t("rc.shareText", { y: r.year }), url: link };
        if (navigator.share) { try { await navigator.share(data); return; } catch (e) { if (e && e.name === "AbortError") return; } }
        document.getElementById("rc-msg").innerHTML = (await copyText(link)) ? okMsg("rc.copied") : `<p class="hint">${esc(link)}</p>`;
      };
      const st = document.getElementById("rc-story");
      if (st) st.onclick = async () => {
        st.disabled = true;
        let twin = null;
        if (share) { try { const tw = await api("GET", "/me/twins"); twin = (tw.twins || [])[0] || null; } catch (e) { /* no twin */ } }
        try { await recapStories(c, r, shareTitle, twin); } finally { st.disabled = false; }
      };
      if (document.getElementById("rcm")) recapMailAdmin(r.year);
      const cp = document.getElementById("rc-copy");
      if (cp) cp.onclick = async () => { document.getElementById("rc-msg").innerHTML = (await copyText(link)) ? okMsg("rc.copied") : `<p class="hint">${esc(link)}</p>`; };
      const im = document.getElementById("rc-img");
      if (im) im.onclick = () => recapImage(c, r, r.name ? t("rc.titleOf", { name: r.name, y: r.year }) : ttl);
    },

    async tag(type, slug) {
      const c = await catalog();
      const e = c.tags[type + "/" + slug];
      const today = todayKyiv();
      if (!e) { setTitle(t("tag.notFound")); view.innerHTML = `<p><a href="/tags" data-link class="back">← ${esc(t("tags.title"))}</a></p>` + empty("tag.notFound", ""); return; }
      setTitle(e.n);
      const seen = new Set(upcoming(c, today).map((s) => s.slug));
      const slugs = [...e.films].filter((x) => seen.has(x) || lastDate(c, x, today)).sort((a, b) => lastDate(c, b).localeCompare(lastDate(c, a)));
      view.innerHTML = `<p><a href="/tags" data-link class="back">← ${esc(t("tags.title"))}</a></p>
        <p class="eyebrow">${esc(t("tag." + type))}</p>
        <h1>${esc(e.n)}</h1>
        <p class="lead">${esc(slugs.length === 1 ? t("arc.count1") : t("arc.count", { n: slugs.length }))}</p>
        ${grid(c, slugs, today)}`;
    },

    async tags() {
      setTitle(t("tags.title"));
      const c = await catalog();
      const top = (type, n) => Object.values(c.tags).filter((x) => x.type === type)
        .sort((a, b) => b.films.size - a.films.size || a.n.localeCompare(b.n)).slice(0, n);
      const block = (label, type, n) => {
        const items = top(type, n);
        return items.length ? `<section class="tag-block"><h2>${esc(t(label))}</h2><ol class="tag-list">${items.map((x) =>
          `<li><a href="${tagHref(x.type, x.s)}" data-link>${esc(x.n)}</a> <span class="hint">${x.films.size}</span></li>`).join("")}</ol></section>` : "";
      };
      view.innerHTML = header("tags.title", "tags.lead") + `<div class="tag-blocks">
        ${block("tags.directors", "director", 25)}${block("tags.actors", "actor", 25)}${block("tags.countries", "country", 25)}</div>`;
    },

    async profile() {
      setTitle(t("nav.profile"));
      if (auth.session() && ME_ERR) { view.innerHTML = header("prof.title", "prof.lead") + accountErr(); return; }
      if (!auth.session() || !ME) {
        view.innerHTML = header("prof.title", "prof.lead") + `<div class="card"><p>${esc(t("prof.signedOut"))}</p><a class="btn" href="/signin" data-link>${esc(t("nav.signin"))}</a></div>`;
        return;
      }
      // Three short parts: ?s=tickets (default) | films | settings. Old #links open the right one.
      const hash = location.hash.slice(1);
      const part = { tickets: "tickets", achievements: "films", club: "settings", about: "settings", pfwa: "settings" }[hash]
        || (["films", "settings"].includes(new URLSearchParams(location.search).get("s")) ? new URLSearchParams(location.search).get("s") : "tickets");
      const top = `<div class="hub-hello">${avatarImg(ME.avatar, "avatar-md")}<div><h1>${esc(ME.name)}</h1><a class="back" href="/member/${esc(ME.pid)}" data-link>${esc(t("pt.public"))}</a></div></div>
        ${ME.whatsappInvalid ? `<div class="msg err wa-banner">${esc(t("wa.fix"))} <a href="/profile#pfwa" data-link>${esc(t("wa.check"))}</a></div>` : ""}
        <nav class="tabs prof-tabs">${["tickets", "films", "settings"].map((k) => `<a href="/profile?s=${k}" data-link class="${k === part ? "on" : ""}"${k === part ? ' aria-current="page"' : ""}>${esc(t("pt." + k))}</a>`).join("")}</nav>`;
      const jump = () => { const el = hash && document.getElementById(hash); if (el) el.scrollIntoView(); };
      if (part === "tickets") {
        const c = await catalog(), today = todayKyiv();
        const seats = c.screenings.filter((s) => s.invitation && s.date >= today && (((c.rsvp || {})[s.id] || {}).status || ((c.rsvp || {})[s.id] || {}).guestOf));
        view.innerHTML = top + `<div id="tickets"><p class="hint">${esc(t("loading"))}</p></div>${seats.length ? `<h2>${esc(t("pt.seats"))}</h2>${upRows(c, seats)}` : ""}`;
        const r = await api("GET", "/me/tickets"), el = document.getElementById("tickets");
        if (!el) return;
        const now = r.tickets.filter((x) => x.date >= today).sort((x, y) => x.date.localeCompare(y.date)), old = r.tickets.filter((x) => x.date < today);
        el.innerHTML = (now.length || (r.waitlist || []).length ? myTicketList(now, r.waitlist) : `<p class="hint">${esc(t("tk.none"))} <a href="/calendar" data-link>${esc(t("nav.calendar"))}</a></p>`)
          + (old.length ? `<details class="old-tk"><summary>${esc(t("pt.past", { n: old.length }))}</summary>${myTicketList(old)}</details>` : "");
        return;
      }
      if (part === "films") {
        const c = await catalog();
        view.innerHTML = top + `<div class="prof-two">${badgeBox(MYC)}${filmsBox(MYC)}</div><p class="hint">${esc(t("seen.hint"))}</p>
          <h2 id="achievements">${esc(t("ach.title"))}</h2>${achStats(ACH)}${achStrip(ACH)}
          ${rateBox(c)}
          <h2>${esc(t("prof.attended"))}</h2>${myTiles(c, MYC)}
          ${recapLinks()}`;
        jump();
        return;
      }
      view.innerHTML = top + `
        <div class="card avatar-card">
          <div class="avatar-current">${avatarImg(ME.avatar, "avatar-lg", t("av.title"))}</div>
          <div class="avatar-controls">
            <h2>${esc(t("av.title"))}</h2>
            <p class="hint">${esc(t("av.help"))}</p>
            <div class="row-actions">
              <label class="btn btn-small file-btn">${esc(t("av.upload"))}<input type="file" id="avf" accept="image/jpeg,image/png,image/webp" hidden></label>
              ${ME.avatar.kind === "upload" || ME.avatar.chosen ? `<button type="button" class="btn btn-small btn-ghost" id="avreset">${esc(t("av.reset"))}</button>` : ""}
            </div>
            <p class="hint">${esc(t("av.pick"))}</p>
            <div class="preset-grid" role="radiogroup" aria-label="${esc(t("av.pick"))}">${PRESETS.map((p) => {
              const on = ME.avatar.kind === "preset" && ME.avatar.id === p && ME.avatar.chosen;
              return `<button type="button" class="preset${on ? " on" : ""}" role="radio" aria-checked="${on}" data-preset="${p}" title="${esc(t("av." + p))}">
                <img src="/avatars/${p}.svg" alt="${esc(t("av." + p))}"></button>`;
            }).join("")}</div>
            <div id="avmsg" aria-live="polite"></div>
          </div>
        </div>
        <div class="card">
          <form class="stack" id="pf">
            <label>${esc(t("prof.name"))}<input name="name" maxlength="80" required autocomplete="nickname" value="${esc(ME.name)}" aria-describedby="pn-hint"></label>
            <p class="hint field-hint" id="pn-hint">${esc(t("dn.hint"))}</p>
            <label>${esc(t("prof.telegram"))}<input name="telegram" maxlength="200" placeholder="@username" value="${esc(ME.telegram)}" aria-describedby="tg-hint"></label>
            <p class="hint field-hint" id="tg-hint">${esc(t("prof.telegramHint"))}</p>
            ${waField("pfwa", ME.whatsapp || "", { describedby: "wa-hint" })}
            <p class="hint field-hint" id="wa-hint">${esc(t("prof.whatsappHint"))}</p>
            <label class="check" id="club"><input type="checkbox" name="clubEmails"${ME.clubEmails === "ok" ? " checked" : ""}> ${esc(t("club.switch"))}</label>
            <p class="hint field-hint">${esc(t("club.switchHelp"))}</p>
            ${ME.clubEmails === "blocked" ? `<p class="msg err">${esc(t("club.blocked", { e: ME.email || "" }))}</p>` : ""}<div class="club-msg" aria-live="polite"></div>
            <label class="check"><input type="checkbox" name="leaderboard"${ME.leaderboard === false ? "" : " checked"}> ${esc(t("lb.optIn"))}</label>
            <p class="hint field-hint">${esc(t("lb.optHelp"))}</p>
            <fieldset class="mp-fields"><legend>${esc(t("mp.section"))}</legend>
              <label class="check"><input type="checkbox" name="profileHidden"${ME.profileHidden ? " checked" : ""}> ${esc(t("mp.hide"))}</label>
              <p class="hint field-hint">${esc(t("mp.publicHelp"))}</p>
              <label id="about">${esc(t("mp.bio"))}<textarea name="bio" maxlength="600" rows="5">${esc(ME.bio || "")}</textarea></label>
              <p class="hint field-hint"><span id="bio-n">${(ME.bio || "").length}</span>/600 · ${esc(t("mp.bioHelp"))}</p>
              <details class="bio-uk"${ME.bioUk ? " open" : ""}><summary>${esc(t("mp.bioUkAdd"))}</summary>
                <label>${esc(t("mp.bioUk"))}<textarea name="bioUk" maxlength="600" rows="5">${esc(ME.bioUk || "")}</textarea></label>
                <p class="hint field-hint">${esc(t("mp.bioUkHelp"))}</p></details>
              <div class="fav-pick"><span class="fav-label">${esc(t("mp.favs"))}</span><ul class="fav-list" id="favs"></ul>
                <label>${esc(t("mp.favAdd"))}<input id="fav-add" list="fav-options" autocomplete="off"></label><datalist id="fav-options"></datalist></div>
              <label class="check"><input type="checkbox" name="twinOptIn"${ME.twinOptIn ? " checked" : ""}> ${esc(t("mp.twin"))}</label>
              <p class="hint field-hint">${esc(t("mp.twinHelp"))}</p>
            </fieldset>
            <dl class="kv"><dt>${esc(t("prof.email"))}</dt><dd>${esc(ME.email)}</dd>
            <dt>${esc(t("prof.since"))}</dt><dd>${esc(fmtDate(ME.createdAt))}</dd></dl>
            <div id="pf-msg" aria-live="polite"></div>
            <div><button class="btn" type="submit">${esc(t("prof.save"))}</button></div>
          </form>
        </div>
        <div class="card set-more"><h2>${esc(t("pt.lang"))}</h2><div class="lang" role="group" aria-label="Language">${[["en", "English"], ["uk", "Українська"]].map(([k, n]) => `<button type="button" data-lang="${k}" class="${lang === k ? "on" : ""}">${n}</button>`).join("")}</div>
          <h2>${esc(t("pt.groups"))}</h2><p>${GROUPS.map(([n, u]) => `<a href="${u}" target="_blank" rel="noopener">${n}</a>`).join(" · ")}</p>
          <p><a class="btn btn-ghost" href="/signout" data-link>${esc(t("nav.signout"))}</a></p></div>`;
      const avmsg = (k, ok) => { document.getElementById("avmsg").innerHTML = `<div class="msg ${ok ? "ok" : "err"}">${esc(t(k))}</div>`; };
      const avDone = async (r) => { ME = r.member; await VIEWS.profile(); avmsg("av.saved", true); };
      document.getElementById("avf").addEventListener("change", async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        avmsg("av.working", true);
        try { await avDone(await api("POST", "/me/avatar", { image: await prepareImage(file, { square: true, max: 512 }) })); }
        catch (err) { avmsg(err.code === "too_large" ? "av.tooBig" : err.code === "bad_type" ? "av.badType" : "av.err"); }
      });
      const reset = document.getElementById("avreset");
      if (reset) reset.onclick = async () => { try { await avDone(await api("POST", "/me/avatar", { clear: true })); } catch (err) { avmsg("av.err"); } };
      view.querySelectorAll(".preset").forEach((b) => b.addEventListener("click", async () => {
        try { await avDone(await api("PUT", "/me", { avatarPreset: b.dataset.preset })); } catch (err) { avmsg("av.err"); }
      }));
      jump();
      const f = document.getElementById("pf");
      // Favourite films picker: KCS screenings + Future Films, up to 4
      const favSel = [...(ME.favourites || [])];
      const cat0 = await catalog(), F0 = await future();
      const favFilm = (slug) => cat0.films[slug] || F0.bySlug[slug] || { slug: slug, title: slug };
      const favLabel = (x) => x.title + (x.year ? " (" + x.year + ")" : "");
      const favOpts = new Map([...Object.values(cat0.films), ...F0.list].map((x) => [favLabel(x), x.slug]));
      document.getElementById("fav-options").innerHTML = [...favOpts.keys()].sort().map((l) => `<option value="${esc(l)}"></option>`).join("");
      const drawFavs = () => {
        document.getElementById("favs").innerHTML = favSel.map((slug) => `<li>${esc(favLabel(favFilm(slug)))} <button type="button" class="rate-clear" data-fav-rm="${esc(slug)}">${esc(t("mp.favRemove"))}</button></li>`).join("");
        document.getElementById("fav-add").disabled = favSel.length >= 4;
        f.querySelectorAll("button[data-fav-rm]").forEach((b) => { b.onclick = () => { favSel.splice(favSel.indexOf(b.dataset.favRm), 1); drawFavs(); }; });
      };
      drawFavs();
      const favIn = document.getElementById("fav-add");
      favIn.addEventListener("change", () => { const slug = favOpts.get(favIn.value); if (slug && !favSel.includes(slug) && favSel.length < 4) favSel.push(slug); favIn.value = ""; drawFavs(); });
      favIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); favIn.dispatchEvent(new Event("change")); } });
      f.bio.addEventListener("input", () => { document.getElementById("bio-n").textContent = f.bio.value.length; });
      bindWa(f);
      const cb = f.clubEmails;
      if (cb) cb.onchange = async () => {
        const on = cb.checked, cm = view.querySelector(".club-msg");
        if (!on && !confirm(t("club.offConfirm"))) { cb.checked = true; return; }
        cb.disabled = true;
        try { ME = (await api("POST", "/me/club-emails", { on: on })).member; cm.innerHTML = `<div class="msg ok">${esc(t(on ? "club.on" : "club.off"))}</div>`; }
        catch (e) { cb.checked = !on; cm.innerHTML = `<div class="msg err">${esc(t(e.code === "club_email_blocked" ? "club.blocked" : "club.err", { e: ME.email || "" }))}</div>`; }
        finally { cb.disabled = false; }
      };
      f.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const msg = document.getElementById("pf-msg");
        const wa = waCheck(f.querySelector("[data-wa]"));
        if (!wa.ok) { msg.innerHTML = `<div class="msg err">${esc(t("prof.badWhatsapp"))}</div>`; f.querySelector(".wa-num").focus(); return; }
        const btn = f.querySelector("button[type=submit]") || f.querySelector("button"); btn.disabled = true;
        try {
          ME = (await api("PUT", "/me", { name: f.name.value, telegram: f.telegram.value, whatsapp: wa.value, leaderboard: f.leaderboard.checked,
            profileHidden: f.profileHidden.checked, twinOptIn: f.twinOptIn.checked, bio: f.bio.value, bioUk: f.bioUk.value, favourites: favSel })).member;
          f.telegram.value = ME.telegram;  // show the normalised handle (@name)
          const wb = view.querySelector(".wa-banner"); if (wb && !ME.whatsappInvalid) wb.remove();
          msg.innerHTML = `<div class="msg ok">${esc(t("prof.saved"))}</div>`;
        } catch (e) {
          msg.innerHTML = `<div class="msg err">${esc(t({ bad_telegram: "prof.badTelegram", bad_whatsapp: "prof.badWhatsapp", bio_too_long: "mp.bioTooLong", bad_favourites: "mp.badFavs", name_required: "dn.required" }[e.code] || "in.error"))}</div>`;
        } finally { btn.disabled = false; }
      });
    },

    async admin() {
      setTitle(t("nav.admin"));
      if (!ME || !ME.isAdmin) { view.innerHTML = header("adm.title", "adm.lead") + `<div class="card">${esc(t("adm.denied"))}</div>`; return; }
      // "Ticket import" (orders) tab removed 2026-12-14: Squarespace is closed and every order was imported (ADMIN.orders kept, unused)
      const tab = admTab();
      setTitle(t("adm.tab." + tab));
      view.innerHTML = `<header class="adm-head"><h1>${esc(t("adm.tab." + tab))}</h1><p class="lead">${esc(t("adm.d." + tab))}</p></header>
        <div id="adm"><div class="adm-load" role="status"><span class="sr">${esc(t("loading"))}</span><i></i><i></i><i></i></div></div>`;
      await ADMIN[tab](document.getElementById("adm"));
    },

    signin() {
      setTitle(t("in.title"));
      const sp = new URLSearchParams(location.search);
      if (sp.get("google") === "1" && AUTHCFG.google && !ME) {  // "Continue with Google" button in emails: one click
        const nx = sp.get("next") || "";
        view.innerHTML = `<p class="hint">${esc(t("in.signingIn"))}</p>`;
        auth.google(/^\/[a-z]/.test(nx) && !nx.startsWith("/signin") ? nx : "/");
        return;
      }
      const p = auth.pending();
      if (!p) {
        view.innerHTML = header("in.title", "in.lead") + `
          <div class="card"><p class="in-once">${esc(t("in.once"))}</p>${AUTHCFG.google ? `<div class="google-row">${googleBtn("")}</div><p class="or-line"><span>${esc(t("in.or"))}</span></p>` : ""}<form class="stack" id="sf" novalidate>
            <label>${esc(t("in.email"))}<input type="email" name="email" autocomplete="email" required></label>
            <div id="sf-msg" aria-live="polite">${CFG.emailReady ? "" : `<div class="msg err">${esc(t("in.notReady"))}</div>`}</div>
            <div><button class="btn" type="submit">${esc(t("in.send"))}</button></div>
          </form></div>`;
        const f = document.getElementById("sf");
        f.email.focus();
        f.addEventListener("submit", async (ev) => {
          ev.preventDefault();
          const email = f.email.value.trim().toLowerCase();
          const msg = document.getElementById("sf-msg");
          if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { msg.innerHTML = `<div class="msg err">${esc(t("in.badEmail"))}</div>`; return; }
          const sug = email === f.dataset.keep ? "" : emailTypo(email);
          if (sug) {  // gmail.con, gmial.com, yahoo.con, hotmail.co, ... -> "Did you mean ...?"
            msg.innerHTML = `<div class="msg err tk-typo-msg">${esc(t("tk.didYouMean", { e: sug }))} <button type="button" class="btn btn-small" data-use>${esc(t("tk.useIt", { e: sug }))}</button>
              <button type="button" class="linkish" data-keep>${esc(t("tk.keepMine"))}</button></div>`;
            msg.querySelector("[data-use]").onclick = () => { f.email.value = sug; msg.innerHTML = ""; f.requestSubmit(); };
            msg.querySelector("[data-keep]").onclick = () => { f.dataset.keep = email; msg.innerHTML = ""; f.requestSubmit(); };
            return;
          }
          const btn = f.querySelector("button"); btn.disabled = true;
          try { await auth.start(email); VIEWS.signin(); }
          catch (e) { msg.innerHTML = `<div class="msg err">${esc(t(errKey(e)))}</div>`; btn.disabled = false; }
        });
        return;
      }
      view.innerHTML = header("in.title", "in.lead") + `
        <div class="card"><form class="stack" id="cf" novalidate>
          <p class="hint">${esc(t("in.codeSent", { email: p.email }))}</p>
          <label>${esc(t("in.code"))}<input class="code-input" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="8" required></label>
          <div id="cf-msg" aria-live="polite"></div>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button class="btn" type="submit">${esc(t("in.verify"))}</button>
            <button class="btn btn-ghost" type="button" id="cf-other">${esc(t("in.other"))}</button>
          </div>
        </form></div>`;
      const f = document.getElementById("cf");
      f.code.focus();
      document.getElementById("cf-other").onclick = () => { auth.reset(); VIEWS.signin(); };
      f.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const btn = f.querySelector("button"); btn.disabled = true;
        try {
          await auth.verify(f.code.value.replace(/\D/g, ""));
          await loadMe();
          let next = "";
          try { next = sessionStorage.getItem("kcs.next") || ""; sessionStorage.removeItem("kcs.next"); } catch (e2) { /* ignore */ }
          go(/^\/[a-z]/.test(next) && !next.startsWith("/signin") ? next : "/");
        } catch (e) {
          document.getElementById("cf-msg").innerHTML = `<div class="msg err">${esc(t(errKey(e)))}</div>`;
          if (e.type === "NotAuthorizedException" || e.type === "ExpiredCodeException") { auth.reset(); }
          btn.disabled = false;
        }
      });
    },

    async join() {
      // The printed QR code (flyers, screen backdrops) = kyivcinemasociety.org/join. Only the three channels: no films, tickets or sign-in.
      // Links and icons are the header's own (web/index.html .social), so there is one place to change them.
      setTitle(t("join.title"));
      view.innerHTML = `<section class="join"><h1>${esc(t("join.title"))}</h1><p class="join-lead">${esc(t("join.lead"))}</p>
        <div class="join-list">${["wa", "tg", "ig"].map((k) => {
    const a = document.querySelector(".site-header .soc-" + k);
    return `<a class="join-btn join-${k}" href="${esc(a.href)}" target="_blank" rel="noopener">${a.innerHTML}<span><b>${esc(t("join." + k + "Btn"))}</b><small>${esc(t("join." + k + "Hint"))}</small></span></a>`;
  }).join("")}</div>
        <p class="hint">${esc(t("join.foot"))}</p></section>`;
    },

    async vanity(name) {
      // /<name>: a readable invite link name if it is one, else the home page.
      let ok = false;
      try { ok = (await (await fetch(CFG.apiUrl + "/public/invite-check?t=" + encodeURIComponent(name))).json()).ok; } catch (e) { /* home */ }
      if (ok) { history.replaceState(null, "", "/invite/" + encodeURIComponent(name)); return VIEWS.invite(name); }
      history.replaceState(null, "", "/");
      return VIEWS.home();
    },

    async invite(token) {
      // Private invite link for an invite-only screening: signed in -> join its invite list, then its film page.
      if (!ME) { try { sessionStorage.setItem("kcs.next", "/invite/" + encodeURIComponent(token)); } catch (e) { /* ignore */ } go("/signin", true); return; }
      view.innerHTML = `<p class="hint">${esc(t("inv.opening"))}</p>`;
      try {
        const r = await api("POST", "/me/invite", { token: token });
        CAT = null;  // the screening is now in /me/private-screenings
        history.replaceState(null, "", "/film/" + encodeURIComponent(r.slug) + "#rsvp");
        await VIEWS.film(r.slug);
        const el = document.getElementById("rsvp"); if (el) el.scrollIntoView();
      } catch (e) { view.innerHTML = `<div class="msg err">${esc(t("inv.bad"))}</div>`; }
    },

    async plusone(token) {
      // A member's +1 link: the guest (signed in, own account) joins that member's seat request.
      if (!ME) { try { sessionStorage.setItem("kcs.next", "/plusone/" + encodeURIComponent(token)); } catch (e) { /* ignore */ } go("/signin", true); return; }
      view.innerHTML = `<p class="hint">${esc(t("inv.opening"))}</p>`;
      const bad = (e) => `<div class="msg err">${esc(t(STR.en["po.err_" + (e && e.code)] ? "po.err_" + e.code : "po.err"))}</div>`;
      let info;
      try { info = await api("POST", "/me/plusone", { token: token }); } catch (e) { view.innerHTML = `<section class="card narrow"><h1>${esc(t("po.title"))}</h1>${bad(e)}</section>`; return; }
      const needReach = !(ME.telegram || (ME.whatsapp && !ME.whatsappInvalid));
      setTitle(t("po.title"));
      view.innerHTML = `<form class="card narrow rsvp" id="po-form" novalidate><h1>${esc(t("po.title"))}</h1>
        <p>${esc(t("po.invite", { h: info.host, f: info.title, d: fmtLong(info.date) }))}</p>
        <fieldset class="rv-contact"><legend>${esc(t("rv.contact"))}</legend>
          <label>${esc(t("prof.name"))}<input name="name" maxlength="80" required autocomplete="nickname" value="${esc(ME.name || "")}"></label>
          <div class="ra-grid"><label>${esc(t("prof.telegram"))}<input name="telegram" maxlength="200" placeholder="@username" value="${esc(ME.telegram || "")}"${needReach ? " required" : ""}></label>
          ${waField("powa", ME.whatsapp || "")}</div>
          ${needReach ? `<p class="hint">${esc(t("rv.contactNeed"))}</p>` : ""}</fieldset>
        <p class="hint">${esc(t("po.acceptHelp", { h: info.host }))}</p>
        <div class="row-actions"><button class="btn" type="submit">${esc(t("po.accept", { h: info.host }))}</button></div><div class="rv-msg" aria-live="polite"></div></form>`;
      bindWa(view);
      const f = document.getElementById("po-form");
      const msg = (k) => { f.querySelector(".rv-msg").innerHTML = `<div class="msg err">${esc(t(k))}</div>`; };
      f.addEventListener("submit", async (e) => {
        e.preventDefault();
        const wa = waCheck(f.querySelector("[data-wa]"));
        if (!wa.ok) { f.querySelector(".wa-num").focus(); return; }
        const body = { token: token, accept: true, name: f.name.value, telegram: f.telegram.value, whatsapp: wa.value };
        if (!body.name.trim()) { msg("dn.required"); f.name.focus(); return; }
        if (!body.telegram.trim() && !body.whatsapp.trim()) { msg("rv.contactNeed"); f.telegram.focus(); return; }
        if (!(await clubCheck())) return;
        f.querySelector("button[type=submit]").disabled = true;
        try {
          const r = await api("POST", "/me/plusone", body);
          try { ME = (await api("GET", "/me")).member; } catch (e2) { /* keep */ }
          CAT = null;
          history.replaceState(null, "", "/film/" + encodeURIComponent(r.slug) + "#rsvp");
          await VIEWS.film(r.slug);
          const el = document.getElementById("rsvp"); if (el) el.scrollIntoView();
        } catch (err) {
          if (clubErr(err)) { f.querySelector("button[type=submit]").disabled = false; return; }
          f.querySelector(".rv-msg").innerHTML = bad(err);
          if (!STR.en["po.err_" + err.code]) msg({ bad_whatsapp: "prof.badWhatsapp", bad_telegram: "rv.err_bad_telegram", contact_required: "rv.err_contact_required", name_required: "dn.required" }[err.code] || "po.err");
          f.querySelector("button[type=submit]").disabled = false;
        }
      });
    },

    async intermission() {
      // Short link for Telegram / WhatsApp: the next upcoming private screening, through sign-in if needed.
      if (!ME) { try { sessionStorage.setItem("kcs.next", "/intermission"); } catch (e) { /* ignore */ } go("/signin", true); return; }
      const c = await catalog();
      const today = todayKyiv();
      // Permanent page (Chad 2026-12-15): every upcoming private screening this member may see, each with Request a seat.
      const list = interList(c, today);
      setTitle(t("iv.title"));
      view.innerHTML = header("iv.title", "iv.lead") + (list.length ? calList(c, list) : empty("rv.none", ""));
    },

    // Newsletter footer link: a button, so link scanners never unsubscribe anyone (mail clients use the one-click header)
    unsubscribe() {
      const q = new URLSearchParams(location.search);
      setTitle(t("nlu.title"));
      view.innerHTML = `<section class="card narrow"><h1>${esc(t("nlu.title"))}</h1><p>${esc(t("nlu.ask"))}</p>
        <p><button type="button" class="btn" id="nlu">${esc(t("nlu.btn"))}</button></p><div id="nlum" aria-live="polite"></div></section>`;
      document.getElementById("nlu").onclick = async (e) => {
        e.target.disabled = true;
        try {
          const r = await api("POST", "/public/newsletter/unsubscribe?t=" + encodeURIComponent(q.get("t") || "") + "&c=" + encodeURIComponent(q.get("c") || ""), {});
          document.getElementById("nlum").innerHTML = `<div class="msg ${r.ok ? "ok" : "err"}">${esc(t(r.ok ? "nlu.done" : "nlu.bad"))}</div>`;
        } catch (err) { e.target.disabled = false; document.getElementById("nlum").innerHTML = `<div class="msg err">${esc(t("in.error"))}</div>`; }
      };
    },
    nlConfirm() {
      const tok = new URLSearchParams(location.search).get("t") || "";
      setTitle(t("nlc.title"));
      view.innerHTML = `<section class="card narrow"><h1>${esc(t("nlc.title"))}</h1><p>${esc(t("nlc.ask"))}</p>
        <p><button type="button" class="btn" id="nlcb">${esc(t("nlc.btn"))}</button></p><div id="nlcm" aria-live="polite"></div></section>`;
      document.getElementById("nlcb").onclick = async (e) => {
        e.target.disabled = true;
        try {
          const r = await api("POST", "/public/newsletter/confirm", { t: tok });
          document.getElementById("nlcm").innerHTML = `<div class="msg ${r.ok ? "ok" : "err"}">${esc(t(r.ok ? "nlc.done" : "nlc.bad"))}</div>`;
        } catch (err) { e.target.disabled = false; document.getElementById("nlcm").innerHTML = `<div class="msg err">${esc(t("in.error"))}</div>`; }
      };
    },

    // One-tap rating from the morning-after email (signed link, no sign-in): the tapped star is saved on load.
    async rate() {
      setTitle(t("rate.title"));
      const q = new URLSearchParams(location.search);
      const tok = q.get("t") || "";
      let cur = Number(q.get("s")) || 0;
      let lineMsg = "";
      const draw = (r, err) => {
        const stars = [1, 2, 3, 4, 5].map((n) => `<button type="button" class="rate-star${n <= cur ? " on" : ""}" data-n="${n}" aria-label="${n}/5">★</button>`).join("");
        const next = r && r.slug ? "/film/" + r.slug : "/profile";
        view.innerHTML = `<div class="card rate-card"><h1>${esc(r && r.title ? t("rate.how", { f: r.title }) : t("rate.title"))}</h1>
          ${err ? `<div class="msg err">${esc(t(err === "link_expired" ? "rate.expired" : "rate.err"))}</div>` : ""}
          ${r ? `<div class="rate-stars">${stars}</div><p>${esc(r.preview ? t("rate.preview") : t("rate.saved", { n: cur }))}</p>
            ${!r.preview && !r.member && !ME ? `<p class="hint">${esc(t("rate.heldForEmail"))}</p>` : ""}
            ${lineMsg || (r.member && !r.hasLine && !r.preview ? `<form class="nd-line" id="rl"><h2>${esc(t("rate.line"))}</h2><p class="hint">${esc(t("nd.lineHint"))}</p>
              <input name="text" maxlength="280" required autocomplete="off" placeholder="${esc(t("nd.linePh"))}" aria-label="${esc(t("rate.line"))}"><button class="btn" type="submit">${esc(t("dc.post"))}</button><div class="rv-msg" aria-live="polite"></div></form>` : "")}
            ${!r.preview && r.slug ? `<p><a href="/film/${esc(r.slug)}#discussion" data-link>${esc(t("nd.talkBtn"))}</a></p>` : ""}` : ""}
          <h2>${esc(t("rate.choose"))}</h2><p>${esc(t("rate.chooseHelp"))}</p><p><a class="btn" href="/future" data-link>${esc(t("rate.future"))}</a></p>
          ${ME ? "" : `<div class="rate-join"><h2>${esc(t("rate.joinTitle"))}</h2><p>${esc(t("rate.join"))}</p>
              <div class="signin-choices">${googleBtn(next)}<a class="btn btn-ghost" href="/signin?next=${encodeURIComponent(next)}" data-link>${esc(t("rate.emailSignIn"))}</a></div></div>`}</div>`;
        const rl = document.getElementById("rl");
        if (rl) rl.onsubmit = async (e) => {
          e.preventDefault(); const b = rl.querySelector("button"); b.disabled = true;
          try { const x = await api("POST", "/public/rate", { t: tok, stars: cur, text: rl.text.value }); lineMsg = `<div class="msg ok">${esc(t("rate.lineSaved"))}</div>`; draw(x); }
          catch (x) { b.disabled = false; rl.querySelector(".rv-msg").innerHTML = `<div class="msg err">${esc(t("rv.err"))}</div>`; }
        };
        view.querySelectorAll(".rate-star").forEach((b) => { b.onclick = () => { cur = Number(b.dataset.n); save(); }; });
      };
      const save = async () => {
        if (!tok || !(cur >= 1 && cur <= 5)) { draw(null, "link_expired"); return; }
        try { draw(await api("POST", "/public/rate", { t: tok, stars: cur })); }
        catch (e) { draw(null, e.code === "link_expired" ? "link_expired" : "err"); }
      };
      view.innerHTML = `<p class="hint">…</p>`;
      await save();
    },

    privacy() {
      setTitle(t("footer.privacy"));
      view.innerHTML = `<article class="legal">${(LEGAL[lang] || LEGAL.en).privacy}<p class="hint">${esc(legalUpdated())}</p></article>`;
    },
    terms() {
      setTitle(t("footer.terms"));
      view.innerHTML = `<article class="legal">${(LEGAL[lang] || LEGAL.en).terms}<p class="hint">${esc(legalUpdated())}</p></article>`;
    },

    async authCallback() {
      setTitle(t("in.title"));
      view.innerHTML = `<p class="hint">${esc(t("in.signingIn"))}</p>`;
      const params = new URLSearchParams(location.search);
      history.replaceState(null, "", "/auth/callback");  // the one-time code never stays in the address bar / history
      try {
        const r = await auth.googleCallback(params);
        if (r.retry) {
          // hard loop guard: at most 2 automatic Google restarts within 5 minutes, then a clear error (never an endless bounce)
          let g = {}; try { g = JSON.parse(sessionStorage.getItem("kcs.gauto") || "{}"); } catch (x) { /* ignore */ }
          const now = Date.now(), n = g.at && now - g.at < 300000 ? (g.n || 0) + 1 : 1;
          if (n > 2) throw Object.assign(new Error("loop"), { type: "GoogleFailed" });
          try { sessionStorage.setItem("kcs.gauto", JSON.stringify({ n: n, at: now })); } catch (x) { /* ignore */ }
          view.innerHTML = `<p class="hint">${esc(t("in.googleLinked"))}</p>`;
          auth.google(r.next); return;
        }
        try { sessionStorage.removeItem("kcs.gauto"); } catch (x) { /* ignore */ }
        await loadMe();
        // signed in with Google but the site refused the session: say so here instead of bouncing to /signin (and back)
        console.info("[kcs google] /me:", ME ? "signed in" : ME_ERR ? "network error (session kept)" : "refused (401), session dropped");
        if (!ME) throw Object.assign(new Error("session"), { type: ME_ERR ? "Network" : "GoogleFailed" });
        const next = /^\/[a-z]/.test(r.next || "") && !r.next.startsWith("/signin") && !r.next.startsWith("/auth") ? r.next : "/";
        go(next, true);
      } catch (e) {
        view.innerHTML = header("in.title", "in.lead") + `<div class="card stack"><div class="msg err">${esc(t(e.type === "GoogleUnverified" ? "in.googleUnverified" : "in.googleErr"))}</div>
          <div><a class="btn" href="/signin" data-link>${esc(t("nav.signin"))}</a></div></div>`;
      }
    },

    async signout() { await auth.signOut(); ME = null; CAT = null; document.querySelectorAll(".nav-admin").forEach((x) => { x.hidden = true; }); go("/", true); },
  };

  const accountErr = () => (ME_ERR ? `<div class="msg err">${esc(t("err.account"))}</div>` : "");

  function errKey(e) {
    switch (e.type) {
      case "CodeMismatchException": return "in.badCode";
      case "ExpiredCodeException": case "NotAuthorizedException": return "in.expired";
      case "LimitExceededException": case "TooManyRequestsException": case "TooManyFailedAttemptsException": return "in.tooMany";
      case "InvalidParameterException": case "InvalidEmailRoleAccessPolicyException": return CFG.emailReady ? "in.error" : "in.notReady";
      default: return "in.error";
    }
  }

  // ---------------- admin tabs ----------------
  function headsUpLine(x) {
    const h = x.headsUp || {}, a = x.conf.announceAt;
    if (h.sentAt) return `<p class="hint">${esc(t("ta.hsSent", { d: fmtWhen(h.sentAt), n: h.sent }))}</p>`;
    if (h.sending) return `<p class="hint">${esc(t("ta.hsSending"))}</p>`;
    if (a && h.skipped === a) return `<p class="hint">${esc(t("ta.hsSkipped"))}</p>`;
    if (a) { const d = new Date(new Date(a + ":00Z").getTime() - 864e5).toISOString().slice(0, 16).replace("T", " "); return `<p class="hint">${esc(t("ta.hsPending", { d: d + " (Kyiv)" }))}</p>`; }
    return "";
  }
  const errMsg = (e) => `<div class="msg err">${esc(t("adm.saveErr", { e: e.code || e.message }))}</div>`;
  const okMsg = (k, v) => `<div class="msg ok">${esc(t(k, v))}</div>`;
  const srcLabel = (s) => t("src." + s);

  // ---------- Admin shell: grouped side menu (a drop-down on phones). It sits outside #view, so it stays put while pages load. ----------
  const ADM_TABS = [["", ["overview"]], ["adm.g.screenings", ["tickets", "rsvps", "candidates"]], ["adm.g.people", ["members", "claims", "activity", "discussions"]],
    ["adm.g.comms", ["newsletter"]], ["adm.g.settings", ["badges", "achievements", "admins", "payments", "signin"]]];
  const ADM_N = {};  // {tab: things waiting}, filled by the pages that know
  const admTab = () => { const x = new URLSearchParams(location.search).get("tab"); return ADM_TABS.some((g) => g[1].includes(x)) ? x : "overview"; };
  function admSide(name) {
    const side = document.getElementById("adm-side");
    const on = !!(ME && ME.isAdmin) && (name === "admin" || name === "member");
    document.body.classList.toggle("adm", on);
    side.hidden = !on;
    if (!on) { side.innerHTML = ""; return; }
    const cur = name === "member" ? "members" : admTab(), n = (x) => (ADM_N[x] ? ` <b class="adm-n">${ADM_N[x]}</b>` : "");
    side.innerHTML = `<nav aria-label="${esc(t("adm.title"))}">${ADM_TABS.map(([g, xs]) => `${g ? `<p>${esc(t(g))}</p>` : ""}${xs.map((x) =>
        `<a href="/admin?tab=${x}" data-link${x === cur ? ` class="on" aria-current="page"` : ""}>${esc(t("adm.tab." + x))}${n(x)}</a>`).join("")}`).join("")}</nav>
      <select aria-label="${esc(t("adm.jump"))}">${ADM_TABS.map(([g, xs]) => { const o = xs.map((x) => `<option value="${x}"${x === cur ? " selected" : ""}>${esc(t("adm.tab." + x))}${ADM_N[x] ? ` (${ADM_N[x]})` : ""}</option>`).join("");
        return g ? `<optgroup label="${esc(t(g))}">${o}</optgroup>` : o; }).join("")}</select>`;
    side.querySelector("select").onchange = (e) => go("/admin?tab=" + e.target.value);
  }
  const admCount = (tab, n) => { if ((ADM_N[tab] || 0) !== n) { ADM_N[tab] = n; admSide(route()[0]); } };
  const seatBar = (n, max) => (max ? `<span class="bar${n > max ? " over" : n >= max ? " full" : ""}" aria-hidden="true"><i style="width:${Math.min(100, Math.round(100 * n / max))}%"></i></span>` : "");
  const scrDate = (d) => `<span class="scr-d"><b>${esc(fmtDay(d, { day: "numeric" }))}</b>${esc(fmtDay(d, { month: "short" }))}</span>`;
  const raAsk = (d) => (d.past ? 0 : d.requests.filter((r) => r.status === "requested" && r.tier !== "hold").length);
  // One line per screening; the same line heads its fold-out in Tickets and Intermission.
  const scrLine = (d, title, sub, n, max, tags) => `${scrDate(d)}<span class="scr-t"><strong>${esc(title)}</strong><span class="hint">${esc(sub)}</span></span>
    <span class="scr-tags">${tags}</span><span class="scr-n"><span>${esc(max ? t("ov.sold", { n: n, m: max }) : n == null ? t("ov.noSales") : t("ov.soldN", { n: n }))}</span>${seatBar(n, max)}</span>`;
  const tag = (cls, s) => `<span class="tagx ${cls}">${esc(s)}</span>`;
  const wday = (d) => fmtDay(d, { weekday: "long" });
  const lineR = (d) => { const m = d.conf.seats, over = m != null && d.seatsTaken > m ? d.seatsTaken - m : 0, ask = raAsk(d);
    return scrLine(d.date, d.title, [wday(d.date), d.conf.time, t("film.private")].filter(Boolean).join(" · "), d.seatsTaken, m,
      (ask ? tag("warn", t("ra.toAnswer", { n: ask })) : "") + (over && !d.past ? tag("bad", t("ra.over", { n: over })) : "")); };
  const lineT = (x) => { const w = (x.waitlist || []).filter((i) => i.status === "waiting").length, sells = x.conf.on || x.totals.tickets;
    const n = x.totals.tickets + (x.imported && x.imported.tickets || 0);
    return scrLine(x.date, x.title, [wday(x.date), x.conf.time, x.totals.amount ? fmtMoney(x.totals.amount, x.conf.currency) : ""].filter(Boolean).join(" · "),
      sells ? x.totals.tickets : n || null, sells ? x.conf.capacity : 0, (w ? tag("warn", t("ta.waitN", { n: w })) : "") + (x.past ? "" : tag(x.open ? "ok" : "", t(x.open ? "ta.open" : "ta.closedNow")))); };
  // Redraw el without closing the fold-outs the admin has open (they used to snap shut after every save).
  const keepOpen = (el, draw) => {
    const was = [...el.querySelectorAll("details[data-d]")].filter((x) => x.open).map((x) => x.dataset.d);
    draw();
    el.querySelectorAll("details[data-d]").forEach((x) => { if (was.includes(x.dataset.d)) x.open = true; });
  };

  const ADMIN = {
    async overview(box) {
      const get = (p) => api("GET", p).catch(() => null);
      const [tk, rv, cl] = await Promise.all([get("/admin/tickets"), get("/admin/rsvps"), get("/admin/claims")]);
      if (!tk && !rv && !cl) throw new Error("overview");
      const ups = ((rv && rv.screenings) || []).filter((d) => !d.past), sales = ((tk && tk.screenings) || []).filter((x) => !x.past);
      const claims = (cl && cl.claims.length) || 0, asks = ups.reduce((a, d) => a + raAsk(d), 0);
      if (rv) admCount("rsvps", asks);
      if (cl) admCount("claims", claims);
      const todo = [];
      const add = (href, a, b, cls) => todo.push(`<li><a href="${href}" data-link><i class="dot ${cls}"></i><strong>${esc(a)}</strong><span class="hint">${esc(b)}</span></a></li>`);
      ups.forEach((d) => {
        const u = "/admin?tab=rsvps&sid=" + encodeURIComponent(d.screeningId), when = d.title + " · " + fmtShort(d.date);
        if (d.conf.seats != null && d.seatsTaken > d.conf.seats) add(u, t("ov.over", { n: d.seatsTaken - d.conf.seats }), when, "bad");
        if (raAsk(d)) add(u, t(raAsk(d) === 1 ? "ov.requests1" : "ov.requests", { n: raAsk(d) }), when, "warn");
      });
      if (claims) add("/admin?tab=claims", t(claims === 1 ? "ov.claims1" : "ov.claims", { n: claims }), "", "warn");
      sales.forEach((x) => { const w = (x.waitlist || []).filter((i) => i.status === "waiting").length;
        if (w && x.left > 0) add("/admin?tab=tickets&sid=" + encodeURIComponent(x.screeningId), t("ov.wait", { n: w, l: x.left }), x.title + " · " + fmtShort(x.date), "warn"); });
      const next = ups.map((d) => [d.date, "rsvps", d.screeningId, lineR(d)]).concat(sales.map((x) => [x.date, "tickets", x.screeningId, lineT(x)]))
        .sort((a, b) => a[0].localeCompare(b[0])).slice(0, 10);
      const failed = [tk ? "" : "tickets", rv ? "" : "rsvps", cl ? "" : "claims"].filter(Boolean);
      box.innerHTML = `${failed.map((x) => `<div class="msg err">${esc(t("ov.fail", { x: t("adm.tab." + x) }))}</div>`).join("")}
        <section><h2>${esc(t("ov.todo"))}</h2>${todo.length ? `<ul class="todo panel">${todo.join("")}</ul>` : failed.length ? "" : `<p class="panel ov-clear">${esc(t("ov.clear"))}</p>`}</section>
        <section><h2>${esc(t("ov.next"))}</h2><div class="panel">${next.map((x) => `<a class="scr-row" href="/admin?tab=${x[1]}&sid=${encodeURIComponent(x[2])}" data-link>${x[3]}</a>`).join("") || `<p class="hint">${esc(t("ta.none"))}</p>`}</div>
        <p><a href="/admin?tab=tickets" data-link>${esc(t("ov.all"))} →</a></p></section>`;
    },

    async newsletter(box) {
      const r = await api("GET", "/admin/newsletter");
      const ses = r.ses || {}, cnt = r.counts || {};
      const camps = r.campaigns || [];
      const draft = camps.find((c) => c.status === "draft" || c.status === "scheduled") || null;
      const sending = camps.find((c) => c.status === "sending");
      const stat = ["subscribed", "pending", "unsubscribed", "cleaned", "bounced", "complained"].filter((k) => cnt[k]).map((k) => `${esc(t("nla.st." + k))}: <strong>${fmtNum(cnt[k])}</strong>`).join(" · ");
      box.innerHTML = `<section class="card am-sec"><h2>${esc(t("nla.title"))}</h2>
          <p>${stat || esc(t("nla.empty"))}</p>
          <dl class="kv"><dt>${esc(t("nla.sender"))}</dt><dd>${esc(r.sender || "—")}</dd>
            <dt>SES</dt><dd>${ses.production ? `<span class="badge badge-ok">${esc(t("nla.prod"))}</span>` : `<span class="badge badge-bad">${esc(t("nla.sandbox"))}</span>`}
              ${ses.max24h ? ` ${esc(t("nla.quota", { s: fmtNum(ses.sent24h || 0), m: fmtNum(ses.max24h), r: ses.rate }))}` : ""}</dd>
</dl>
          <p class="hint">${esc(t("nla.rules"))}</p>
          <p><button type="button" class="btn btn-small btn-ghost" id="nlcsv">${esc(t("nla.csv"))}</button></p></section>
        <section class="card am-sec"><h2>${esc(t("nla.autoTitle"))}</h2>
          <p class="hint">${esc(t("nla.autoHelp"))}</p>
          ${sending ? `<div class="msg">${esc(t("nla.sendingNow", { s: sending.subject, n: sending.sent || 0, t: sending.total || 0 }))} <button type="button" class="btn btn-small" id="nlresume">${esc(t("nla.resume"))}</button></div>` : ""}
          <div class="nl-compose"><form id="nlc" class="stack">
            <label>${esc(t("nla.subject"))}<input name="subject" maxlength="200" value="${esc(draft && draft.subject ? draft.subject : t("nla.defSubject"))}"></label>
            <label>${esc(t("nla.greetEn"))}<textarea name="greetingEn" rows="5" maxlength="600" placeholder="${esc(t("nla.greetPh"))}">${esc(draft ? draft.greetingEn || "" : "")}</textarea></label>
            <label>${esc(t("nla.greetUk"))} <span class="hint">${esc(t("tk.optional"))}</span><textarea name="greetingUk" rows="4" maxlength="600">${esc(draft ? draft.greetingUk || "" : "")}</textarea></label>
            <label>${esc(t("nla.signature"))}<input name="signature" maxlength="80" value="${esc(draft && draft.signature != null ? draft.signature : (ME && ME.name) || "")}"></label>
            <details class="nl-adv"${draft && (draft.bodyEn || draft.bodyUk) ? " open" : ""}><summary>${esc(t("nla.advanced"))}</summary>
              <p class="hint">${esc(t("nla.advHelp"))} ${esc(t("nla.mdHelp"))}</p>
              <label>${esc(t("nla.bodyEn"))}<textarea name="bodyEn" rows="6">${esc(draft ? draft.bodyEn || "" : "")}</textarea></label>
              <label>${esc(t("nla.bodyUk"))}<textarea name="bodyUk" rows="6">${esc(draft ? draft.bodyUk || "" : "")}</textarea></label>
              <p><label class="btn btn-small btn-ghost">${esc(t("nla.image"))}<input type="file" id="nlimg" accept="image/*" hidden></label> <span id="nlimgm" class="hint"></span></p></details>
            <div class="row-actions"><button type="button" class="btn" id="nltest">${esc(t("nla.testMe", { to: r.previewTo }))}</button>
              ${draft ? `<button type="button" class="btn btn-ghost" id="nldel">${esc(t("nla.delete"))}</button>` : ""}</div>
            <div class="nl-send">
              ${draft && draft.status === "scheduled" ? `<p class="msg">${esc(t("nla.scheduledFor", { d: fmtWhen(draft.sendAt), n: draft.total }))} <button type="button" class="btn btn-small btn-ghost" id="nlunsched">${esc(t("nla.unschedule"))}</button></p>` : ""}
              ${draft && draft.previewAt ? `<p class="hint">${esc(t("nla.tested", { d: fmtWhen(draft.previewAt) }))}</p>
                <div class="row-actions"><button type="button" class="btn" id="nlsend">${esc(t("nla.sendN", { n: fmtNum(r.subscribers) }))}</button>
                <label>${esc(t("nla.at"))} <input type="datetime-local" id="nlat"></label> <button type="button" class="btn btn-ghost" id="nlsched">${esc(t("nla.schedule"))}</button></div>`
                : `<p class="hint">${esc(t("nla.testFirst", { n: fmtNum(r.subscribers) }))}</p>`}</div>
            <div id="nlm" aria-live="polite"></div>
          </form>
          <div class="nl-live"><div class="nl-live-head"><strong>${esc(t("nla.livePreview"))}</strong>
            <span class="seg"><button type="button" class="btn btn-small" data-w="375">${esc(t("nla.phone"))}</button><button type="button" class="btn btn-small btn-ghost" data-w="600">${esc(t("nla.desktop"))}</button></span></div>
            <iframe class="nl-frame" id="nlframe" sandbox="" title="${esc(t("nla.livePreview"))}" style="width:375px"></iframe><p class="hint" id="nlnopic"></p></div></div></section>
        <section class="card am-sec"><h2>${esc(t("nla.past"))}</h2>${camps.filter((c) => !["draft", "scheduled"].includes(c.status)).length ? `<table class="nl-camps"><thead><tr>
          <th>${esc(t("nla.subject"))}</th><th>${esc(t("nla.when"))}</th><th>${esc(t("nla.sent"))}</th><th>${esc(t("nla.bounces"))}</th><th>${esc(t("nla.complaints"))}</th><th>${esc(t("nla.unsubs"))}</th></tr></thead><tbody>
          ${camps.filter((c) => !["draft", "scheduled"].includes(c.status)).map((c) => `<tr><td>${esc(c.subject)}${c.status === "sending" ? ` <span class="badge badge-pending">${esc(t("nla.sending"))}</span>` : ""}</td>
            <td>${esc(fmtWhen(c.finishedAt || c.startedAt || c.createdAt))}</td><td>${fmtNum(c.sent || 0)}${c.failed ? ` <span class="hint">(${esc(t("nla.failed", { n: c.failed }))})</span>` : ""}</td>
            <td>${fmtNum(c.bounces || 0)}</td><td>${fmtNum(c.complaints || 0)}</td><td>${fmtNum(c.unsubs || 0)}</td></tr>`).join("")}</tbody></table>` : `<p class="hint">${esc(t("nla.none"))}</p>`}
          <p class="hint">${esc(t("nla.statsHelp"))}</p></section>`;
      const msg = (h) => { document.getElementById("nlm").innerHTML = h; };
      const reload = async (flash) => { await ADMIN.newsletter(box); if (flash) document.getElementById("nlm").innerHTML = flash; };
      document.getElementById("nlcsv").onclick = async () => {
        try { const c = await api("GET", "/admin/newsletter/csv");
          const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([c.csv], { type: "text/csv" })); a.download = c.filename; a.click(); }
        catch (err) { msg(errMsg(err)); }
      };
      const f = document.getElementById("nlc");
      let lastTa = f.bodyEn;
      [f.bodyEn, f.bodyUk].forEach((ta) => ta.addEventListener("focus", () => { lastTa = ta; }));
      const body = () => ({ id: draft ? draft.id : undefined, kind: "auto", subject: f.subject.value, greetingEn: f.greetingEn.value, greetingUk: f.greetingUk.value,
        signature: f.signature.value, bodyEn: f.bodyEn.value, bodyUk: f.bodyUk.value });
      const frame = document.getElementById("nlframe");
      let liveT = 0, liveN = 0;
      const live = () => {
        clearTimeout(liveT);
        liveT = setTimeout(async () => {
          const n = ++liveN;
          try { const x = await api("POST", "/admin/newsletter/render", body()); if (n === liveN) { frame.srcdoc = x.html; document.getElementById("nlnopic").textContent = (x.noPicture || []).length ? t("nla.noPic", { f: x.noPicture.join(", ") }) : ""; } }
          catch (err) { if (n === liveN) msg(errMsg(err)); }
        }, 500);
      };
      document.getElementById("nlimg").addEventListener("change", async (e) => {
        const file = e.target.files[0], m = document.getElementById("nlimgm");
        if (!file) return;
        m.textContent = t("nla.uploading");
        try {
          const img = new Image();
          img.src = URL.createObjectURL(file);
          await img.decode();
          const w = Math.min(1200, img.naturalWidth), h = Math.round(img.naturalHeight * w / img.naturalWidth);
          const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
          const cx = cv.getContext("2d"); cx.fillStyle = "#fff"; cx.fillRect(0, 0, w, h); cx.drawImage(img, 0, 0, w, h);
          const x = await api("POST", "/admin/newsletter/image", { image: cv.toDataURL("image/jpeg", 0.85) });
          const ins = `\n![](${x.url})\n`;
          const p = lastTa.selectionStart || lastTa.value.length;
          lastTa.value = lastTa.value.slice(0, p) + ins + lastTa.value.slice(p);
          m.textContent = t("nla.imgDone");
          live();
        } catch (err) { m.textContent = t("nla.imgFail"); }
        e.target.value = "";
      });
      f.addEventListener("input", live);
      f.addEventListener("submit", (e) => e.preventDefault());
      box.querySelectorAll(".nl-live [data-w]").forEach((bt) => bt.addEventListener("click", () => {
        frame.style.width = bt.dataset.w + "px";
        box.querySelectorAll(".nl-live [data-w]").forEach((x) => x.classList.toggle("btn-ghost", x !== bt));
      }));
      live();
      const on = (id, fn) => { const el = document.getElementById(id); if (el) el.onclick = fn; };
      on("nltest", async () => {
        try {
          const c = (await api("POST", "/admin/newsletter/campaign", body())).campaign;  // the test is always of what's on screen
          const x = await api("POST", "/admin/newsletter/preview", { id: c.id });
          await reload(okMsg("nla.testSent", { to: x.to }));
        } catch (err) { msg(errMsg(err)); }
      });
      on("nldel", async () => { if (!confirm(t("nla.delConfirm"))) return; try { await api("POST", "/admin/newsletter/campaign", { id: draft.id, action: "delete" }); await reload(); } catch (err) { msg(errMsg(err)); } });
      on("nlunsched", async () => { try { await api("POST", "/admin/newsletter/campaign", { id: draft.id, action: "unschedule" }); await reload(); } catch (err) { msg(errMsg(err)); } });
      const loop = async (id, first) => {
        let x = first;
        for (let i = 0; i < 1000 && x.remaining > 0; i++) {
          msg(`<p class="hint">${esc(t("nla.progress", { s: x.campaign.sent || 0, r: x.remaining }))}</p>`);
          if (x.busy) await new Promise((ok) => setTimeout(ok, 5000));
          x = await api("POST", "/admin/newsletter/send", { id: id, action: "continue" });
        }
        await reload(okMsg("nla.done", { n: x.campaign.sent || 0 }));
      };
      on("nlsend", async () => {
        const n = r.subscribers;
        if (!confirm(t("nla.sendConfirm", { n: n, s: f.subject.value }))) return;
        try { await api("POST", "/admin/newsletter/campaign", body()); await loop(draft.id, await api("POST", "/admin/newsletter/send", { id: draft.id, confirm: true, count: n })); }
        catch (err) { if (err.code === "confirm_count") await reload(`<div class="msg err">${esc(t("nla.countChanged"))}</div>`); else if (err.code === "preview_first") await reload(`<div class="msg err">${esc(t("nla.changedTestAgain"))}</div>`); else msg(errMsg(err)); }
      });
      on("nlsched", async () => {
        const at = document.getElementById("nlat").value, n = r.subscribers;
        if (!at) return;
        if (!confirm(t("nla.schedConfirm", { n: n, d: at.replace("T", " ") }))) return;
        try { await api("POST", "/admin/newsletter/campaign", body()); await api("POST", "/admin/newsletter/send", { id: draft.id, confirm: true, count: n, sendAt: at }); await reload(okMsg("nla.scheduled")); }
        catch (err) { msg(errMsg(err)); }
      });
      on("nlresume", async () => { try { await loop(sending.id, await api("POST", "/admin/newsletter/send", { id: sending.id, action: "continue" })); } catch (err) { msg(errMsg(err)); } });
    },

    async signin(box) {
      const g = (await api("GET", "/admin/google")).google;
      const copy = (v) => `<code class="am-one" title="${esc(v)}">${esc(v)}</code>`;
      box.innerHTML = `<section class="card am-sec"><h2>${G_MARK} Google ${g.configured ? `<span class="badge badge-ok">${esc(t("gs.on"))}</span>` : `<span class="badge badge-special">${esc(t("gs.off"))}</span>`}</h2>
        <p class="hint">${esc(t("gs.help"))}</p>
        <dl class="kv"><dt>${esc(t("gs.origin"))}</dt><dd>${copy(g.origin)}</dd><dt>${esc(t("gs.redirect"))}</dt><dd>${copy(g.redirectUri)}</dd>
          ${g.saved ? `<dt>${esc(t("gs.clientId"))}</dt><dd>…${esc(g.clientIdEnd)}</dd>` : ""}</dl>
        <form class="stack" id="gsf" autocomplete="off">
          <label>${esc(t("gs.clientId"))}<input name="clientId" spellcheck="false" placeholder="1234567890-abc….apps.googleusercontent.com" required></label>
          <label>${esc(t("gs.secret"))}<input name="clientSecret" type="password" spellcheck="false" placeholder="GOCSPX-…" required></label>
          <p class="hint">${esc(t("gs.secretHelp"))}</p>
          <div><button class="btn" type="submit">${esc(t("gs.save"))}</button></div>
        </form><div id="gsm" aria-live="polite"></div></section>`;
      document.getElementById("gsf").addEventListener("submit", async (e) => {
        e.preventDefault();
        const f = e.target, m = document.getElementById("gsm");
        try {
          await api("POST", "/admin/google", { clientId: f.clientId.value, clientSecret: f.clientSecret.value });
          AUTHCFG = await (await fetch(CFG.apiUrl + "/public/auth")).json();
          await ADMIN.signin(box);
          document.getElementById("gsm").innerHTML = okMsg("gs.saved");
        } catch (err) { m.innerHTML = `<div class="msg err">${esc(STR.en["gs.err_" + err.code] ? t("gs.err_" + err.code) : t("adm.saveErr", { e: err.code || err.message }))}</div>`; }
      });
    },

    async payments(box) {
      const r = await api("GET", "/admin/tickets?part=settings");
      const st = r.stripe;
      const majorOf = (minor, cur) => (minor == null ? "" : ZERO_DEC.includes((cur || "").toLowerCase()) ? String(minor) : (minor / 100).toFixed(2).replace(/\.00$/, ""));
      box.innerHTML = `<section class="card am-sec"><h2>${esc(t("ta.stripe"))} ${st.configured ? `<span class="badge ${st.mode === "live" ? "badge-bad" : "badge-pending"}">${esc(t(st.mode === "live" ? "ta.live" : "ta.test"))}</span>` : ""}</h2>
          <dl class="kv"><dt>${esc(t("ta.mode"))}</dt><dd>${st.configured ? esc(st.keyType + " key …" + st.keyEnd + " (" + st.mode + ")") : esc(t("ta.notSet"))}</dd>
            <dt>${esc(t("ta.webhook"))}</dt><dd>${esc(t(st.webhook ? "ta.webhookOn" : "ta.webhookOff"))}${st.webhookId ? ` <span class="hint">${esc(st.webhookId)}</span>` : ""}</dd>
            <dt>${esc(t("ta.url"))}</dt><dd class="am-one"><code>${esc(st.webhookUrl)}</code></dd></dl>
          ${st.liveAllowed ? "" : `<p class="hint">${esc(t("ta.liveOff"))}</p>`}
          <form class="inline-form" id="tak"><label class="grow">${esc(t("ta.key"))}<input name="key" type="password" autocomplete="off" spellcheck="false" placeholder="sk_test_…"></label>
            <button class="btn btn-small" type="submit">${esc(t("ta.saveKey"))}</button></form><p class="hint">${esc(t("ta.keyHelp"))}</p>
          ${st.configured ? `<p><button type="button" class="btn btn-small${st.webhook ? " btn-ghost" : ""}" id="tawh">${esc(t(st.webhook ? "ta.webhookRe" : "ta.webhookBtn"))}</button></p>` : ""}
          <p class="hint">${r.defaults && r.defaults.price ? esc(t("ta.defaults", { p: fmtMoney(r.defaults.price, r.defaults.currency) })) : esc(t("ta.noDefaults"))}</p>
          <div id="tam" aria-live="polite"></div></section>
        <section class="card am-sec"><h2>${esc(t("ma.title"))}</h2>
          <label class="check"><input type="checkbox" id="ma-auto"${r.morningOff ? "" : " checked"}> ${esc(t("ma.on"))}</label>
          <p class="hint">${esc(t("ma.help", { to: r.previewTo }))}</p><div id="ma-msg" aria-live="polite"></div></section>
        `;
      const msg = (h) => { document.getElementById("tam").innerHTML = h; };
      document.getElementById("ma-auto").onchange = async (e) => {
        const on = e.target.checked;
        try { await api("POST", "/admin/morning", { off: !on }); document.getElementById("ma-msg").innerHTML = okMsg(on ? "ma.autoOn" : "ma.autoOff"); }
        catch (err) { e.target.checked = !on; document.getElementById("ma-msg").innerHTML = errMsg(err); }
      };
      document.getElementById("tak").addEventListener("submit", async (e) => {
        e.preventDefault();
        try { const x = await api("POST", "/admin/stripe/key", { secretKey: e.target.key.value }); e.target.key.value = ""; await ADMIN.payments(box); document.getElementById("tam").innerHTML = okMsg("ta.keySaved", { m: x.stripe.mode }); }
        catch (err) { msg(errMsg(err)); }
      });
      const wh = document.getElementById("tawh");
      if (wh) wh.onclick = async () => { try { await api("POST", "/admin/stripe/webhook", {}); await ADMIN.payments(box); document.getElementById("tam").innerHTML = okMsg("ta.webhookDone"); } catch (err) { msg(errMsg(err)); } };
    },

    async tickets(box) {
      const r = await api("GET", "/admin/tickets");
      const majorOf = (minor, cur) => (minor == null ? "" : ZERO_DEC.includes((cur || "").toLowerCase()) ? String(minor) : (minor / 100).toFixed(2).replace(/\.00$/, ""));
      const fold = (x) => `<details class="scr panel" data-sid="${esc(x.screeningId)}"><summary>${lineT(x)}</summary><div class="ta-scr"></div></details>`;
      const ups = r.screenings.filter((x) => !x.past), past = r.screenings.filter((x) => x.past).reverse();
      box.innerHTML = `<label class="check ta-noacct"><input type="checkbox" id="ta-noacct"> ${esc(t("ta.noAccount"))}</label>
        ${ups.map(fold).join("") || `<p class="hint">${esc(t("ta.none"))}</p>`}
        ${past.length ? `<h2>${esc(t("adm.pastH"))}</h2>${past.map(fold).join("")}` : ""}`;
      const draw = (el, x) => keepOpen(el, () => {
        el.closest("details.scr").querySelector("summary").innerHTML = lineT(x);
        const cf = x.conf, cur = cf.currency || "";
        const sold = cf.capacity != null ? t("ta.sold", { t: x.totals.tickets, a: fmtMoney(x.totals.amount, cur) || "0", l: x.left, h: x.held }) : t("ta.soldNoCap", { t: x.totals.tickets, a: fmtMoney(x.totals.amount, cur) || "0" });
        el.innerHTML = `<p class="scr-film"><a href="/film/${esc(x.slug)}" data-link>${esc(t("adm.film"))} →</a></p>
          <p><strong>${esc(sold)}</strong>${x.imported && x.imported.tickets ? ` <span class="hint">· ${esc(t("ta.imported", { n: x.imported.tickets, o: x.imported.orders }))}</span>` : ""}</p>
          ${x.orders.length ? `<ul class="ra-list">${x.orders.map((o) => `<li class="ra-req ta-order${o.sub ? " ta-has-acct" : ""}" data-oid="${esc(o.orderId)}">
              <div class="ra-x"></div>
              <div class="ra-who">${adminPic(o, "avatar-sm")}<div class="ra-who-t">${o.pid ? `<a class="ra-name" href="/member/${esc(o.pid)}" data-link>${esc(o.name || o.buyerName || o.internalName || o.email)}</a>` : `<span class="ra-name">${esc(o.buyerName || o.email)}</span>`}${o.guest ? ` <span class="badge badge-pending">${esc(t("ta.guest"))}</span>` : ""}${realName(o)}
                ${o.pid && o.buyerName && o.buyerName !== o.name ? `<span class="hint">${esc(t("ta.checkoutName", { n: o.buyerName }))}</span>` : ""}
                <span class="hint am-one" title="${esc(o.email)}">${esc(o.email)}</span>${o.contact ? `<span class="hint am-one">${esc(o.contact)}</span>` : ""}
                ${(o.emailWas || []).length ? `<span class="hint am-one">${esc(t("ta.emailWas", { e: o.emailWas.join(", ") }))}</span>` : ""}</div></div>
              <div class="ra-contact"><span>${esc(o.qty === 1 ? t("tk.qty1") : t("tk.qtyN", { n: o.qty }))} · <strong>${esc(fmtMoney(o.amount, o.currency))}</strong></span>
                <span class="hint">${esc(t("tk.code"))}: ${esc(o.code)}</span>${o.resale === "listed" ? `<span class="badge badge-pending">${esc(t("tk.released", { s: o.resaleSold, n: o.qty }))}</span>` : ""}${o.guests.length ? `<span class="hint">${esc(t("tk.guests", { g: o.guests.join(", ") }))}</span>` : ""}</div>
              <div class="ra-note">${o.stripeUrl ? `<a href="${esc(o.stripeUrl)}" target="_blank" rel="noopener">${esc(t("ta.stripeLink"))} ↗</a>` : ""}</div>
              <div class="ra-st"><span class="badge ${o.status === "paid" ? "badge-ok" : "badge-special"}">${esc(t(o.status === "paid" ? "tk.paidBadge" : "ta.refunded"))}</span>${o.mode !== "live" ? `<span class="badge badge-pending">${esc(t("ta.testOrder"))}</span>` : ""}<span class="hint">${esc(fmtWhen(o.at))}</span></div>
              <div class="ra-act">${o.status === "paid" ? `<button type="button" class="btn btn-small btn-ghost" data-oedit="${esc(o.orderId)}">${esc(t("ta.editBuyer"))}</button>
                <button type="button" class="btn btn-small btn-ghost" data-resend="${esc(o.orderId)}" data-e="${esc(o.email)}">${esc(t("ta.resend"))}</button>
                <form class="ta-oedit" data-o="${esc(o.orderId)}" hidden><label>${esc(t("ta.buyerName"))}<input name="buyerName" maxlength="80" value="${esc(o.buyerName || "")}"></label>
                  <label>${esc(t("ta.buyerEmail"))}<input name="email" type="email" maxlength="254" value="${esc(o.email)}"></label>
                  <button class="btn btn-small" type="submit">${esc(t("ta.saveBuyer"))}</button></form>` : ""}${o.status === "paid" ? `<button type="button" class="btn btn-small btn-ghost" data-refund="${esc(o.orderId)}" data-a="${esc(fmtMoney(o.amount, o.currency))}" data-b="${esc(o.name || o.email)}" data-n="${o.qty}">${esc(t("ta.refund"))}</button>` : ""}</div></li>`).join("")}</ul>`
            : `<p class="hint">${esc(t("ta.noSales"))}</p>`}
          <h3>${esc(t("ta.waitlist"))}</h3>
          ${x.offered || x.resale ? `<p class="hint">${esc(t("ta.seatsLine", { o: x.offered || 0, r: x.resale || 0 }))}</p>` : ""}
          ${(x.waitlist || []).length ? `<ul class="ra-list">${x.waitlist.map((w) => {
              const st = w.status === "waiting" ? t("ta.wlWaiting", { p: w.position }) : w.status === "offered" ? t("ta.wlOffered", { d: fmtEpoch(w.offerExpires) })
                : w.status === "bought" ? t("ta.wlBought", { n: w.boughtQty || w.qty }) : t("ta.wl" + w.status.charAt(0).toUpperCase() + w.status.slice(1));
              return `<li class="ra-req ta-order"><div class="ra-x"></div>
              <div class="ra-who">${adminPic(w, "avatar-sm")}<div class="ra-who-t"><a class="ra-name" href="/member/${esc(w.pid)}" data-link>${esc(w.name || w.internalName || w.email)}</a>${realName(w)}
                <span class="hint am-one" title="${esc(w.email)}">${esc(w.email)}</span></div></div>
              <div class="ra-contact"><span>${esc(t("ta.wlSeats", { n: w.qty }))}</span><span class="hint">${esc(fmtWhen(w.at))}</span></div>
              <div class="ra-note"></div>
              <div class="ra-st"><span class="badge ${w.status === "offered" ? "badge-ok" : w.status === "waiting" ? "badge-pending" : "badge-special"}">${esc(st)}</span></div>
              <div class="ra-act">${w.status === "waiting" ? `<button type="button" class="btn btn-small" data-woffer="${esc(w.sub)}">${esc(t("ta.wlOffer"))}</button>` : ""}
                ${w.status === "waiting" || w.status === "offered" ? `<button type="button" class="btn btn-small btn-ghost" data-wremove="${esc(w.sub)}" data-b="${esc(w.name || w.email)}">${esc(t("ta.wlRemove"))}</button>` : ""}</div></li>`; }).join("")}</ul>`
            : `<p class="hint">${esc(t("ta.wlNone"))}</p>`}
          <div class="ta-msg" aria-live="polite"></div>
          <details data-d="conf"><summary>${esc(t("ra.settings"))}</summary>
          <form class="stack ta-conf">
            <label class="check"><input type="checkbox" name="on"${cf.on ? " checked" : ""}> ${esc(t("ta.on"))}</label>
            <div class="ra-grid">
              <label>${esc(t("ta.price"))}<input name="price" inputmode="decimal" value="${esc(majorOf(cf.price, cur))}" required></label>
              <label>${esc(t("ta.currency"))}<input name="currency" maxlength="3" value="${esc(cur.toUpperCase())}" required></label>
              <label>${esc(t("ta.capacity"))}<input name="capacity" type="number" min="1" max="5000" value="${cf.capacity == null ? "" : cf.capacity}" required></label>
              <label>${esc(t("ta.time"))}<input name="time" type="time" value="${esc(cf.time || "")}"></label>
              <label>${esc(t("ta.opens"))}<input name="opens" type="datetime-local" value="${esc(cf.opens || "")}"></label>
              <label>${esc(t("ta.closes"))}<input name="closes" type="datetime-local" value="${esc(cf.closesSet ? cf.closes : "")}"></label>
            </div>
            <label>${esc(t("ta.venue"))}<input name="venue" maxlength="120" value="${esc(cf.venue || "")}"></label>
            <fieldset class="ta-addr"><legend>${esc(t("ta.address"))}${cf.addressDefault ? ` <span class="hint">${esc(t("ta.addressDefault"))}</span>` : ""}</legend>
              <label>EN<input name="address" maxlength="200" value="${esc(cf.address || "")}"></label>
              <label>UK<input name="addressUk" maxlength="200" value="${esc(cf.addressUk || "")}"></label>
              <label>${esc(t("ta.mapUrl"))}<input name="mapUrl" type="url" maxlength="500" pattern="https://.*" value="${esc(cf.mapUrl || "")}"></label></fieldset>
            <label>${esc(t("ta.host"))}<input name="host" maxlength="80" value="${esc(cf.host || "")}"></label>
            <label>${esc(t("ta.announce"))}<input name="announceAt" type="datetime-local" value="${esc(cf.announceAt || "")}"></label>
            ${headsUpLine(x)}
            <div class="row-actions"><button class="btn btn-small" type="submit">${esc(t("ta.save"))}</button>
              ${cf.on ? `<button class="btn btn-small btn-ghost" type="button" data-close>${esc(t("ta.close"))}</button>` : ""}
              <button class="btn btn-small btn-ghost" type="button" data-csv>${esc(t("ta.csv"))}</button>
              <button class="btn btn-small btn-ghost" type="button" data-cine>${esc(t("ta.cinephiles"))}</button>
              <button class="btn btn-small btn-ghost" type="button" data-tprev>${esc(t("ta.previewTicket"))}</button></div>
          </form></details>
          ${morningBlock(x)}`;
        const m = (h) => { el.querySelector(".ta-msg").innerHTML = h; };
        const reload = async (note) => { const rr = await api("GET", "/admin/tickets?sid=" + encodeURIComponent(x.screeningId)); draw(el, rr.screenings[0]); if (note) el.querySelector(".ta-msg").innerHTML = note; };
        const f = el.querySelector(".ta-conf");
        const save = async (on) => {
          try { await api("POST", "/admin/tickets/config", { screeningId: x.screeningId, on: on, price: f.price.value, currency: f.currency.value, capacity: f.capacity.value,
            time: f.time.value, opens: f.opens.value, closes: f.closes.value, venue: f.venue.value, host: f.host.value, address: f.address.value, addressUk: f.addressUk.value, mapUrl: f.mapUrl.value,
            announceAt: f.announceAt.value }).then((rr) => reload(rr.warning ? `<div class="msg err">${esc(t("ta.warn_" + rr.warning))}</div>` : okMsg("ta.saved"))); }
          catch (err) { m(errMsg(err)); }
        };
        f.addEventListener("submit", (e) => { e.preventDefault(); save(f.on.checked); });
        const cl = f.querySelector("[data-close]"); if (cl) cl.onclick = () => save(false);
        f.querySelector("[data-cine]").onclick = async () => {
          try { const c = await api("GET", "/admin/cinephiles/csv");
            const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([c.csv], { type: "text/csv" })); a.download = c.filename; a.click(); }
          catch (err) { m(errMsg(err)); }
        };
        f.querySelector("[data-tprev]").onclick = async () => {
          try { const rr = await api("POST", "/admin/tickets/preview-email", { screeningId: x.screeningId }); m(okMsg("ma.previewSent", { to: rr.to })); }
          catch (err) { m(errMsg(err)); }
        };
        bindMorning(el, x, reload, m);
        f.querySelector("[data-csv]").onclick = async () => {
          try { const c = await api("GET", "/admin/tickets/csv?sid=" + encodeURIComponent(x.screeningId));
            const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([c.csv], { type: "text/csv" })); a.download = c.filename; a.click(); }
          catch (err) { m(errMsg(err)); }
        };
        el.querySelectorAll("button[data-woffer], button[data-wremove]").forEach((b) => { b.onclick = async () => {
          const remove = !!b.dataset.wremove;
          if (remove && !confirm(t("ta.wlConfirmRemove", { b: b.dataset.b }))) return;
          b.disabled = true;
          try { await api("POST", "/admin/tickets/waitlist", { screeningId: x.screeningId, sub: b.dataset.wremove || b.dataset.woffer, action: remove ? "remove" : "offer" }); await reload(okMsg("ta.saved")); }
          catch (err) { b.disabled = false; m(err.code === "not_enough_free" ? `<div class="msg err">${esc(t("ta.err_not_enough_free"))}</div>` : errMsg(err)); }
        }; });
        el.querySelectorAll("button[data-oedit]").forEach((b) => { b.onclick = () => { const fm = el.querySelector(`form.ta-oedit[data-o="${b.dataset.oedit}"]`); fm.hidden = !fm.hidden; }; });
        el.querySelectorAll("form.ta-oedit").forEach((fm) => { fm.onsubmit = async (e) => {
          e.preventDefault();
          try { const rr = await api("POST", "/admin/tickets/order", { screeningId: x.screeningId, orderId: fm.dataset.o, buyerName: fm.buyerName.value, email: fm.email.value });
            await reload(okMsg("ta.buyerSaved", { l: rr.linked ? t("ta.linkedNote") : "" })); }
          catch (err) { m(errMsg(err)); }
        }; });
        el.querySelectorAll("button[data-resend]").forEach((b) => { b.onclick = async () => {
          if (!confirm(t("ta.confirmResend", { e: b.dataset.e }))) return;
          b.disabled = true;
          try { const rr = await api("POST", "/admin/tickets/resend", { screeningId: x.screeningId, orderId: b.dataset.resend }); await reload(okMsg("ta.resent", { e: rr.to })); }
          catch (err) { b.disabled = false; m(errMsg(err)); }
        }; });
        el.querySelectorAll("button[data-refund]").forEach((b) => { b.onclick = async () => {
          if (!confirm(t("ta.confirmRefund", { a: b.dataset.a, b: b.dataset.b, n: b.dataset.n }))) return;
          b.disabled = true;
          try { await api("POST", "/admin/tickets/refund", { screeningId: x.screeningId, orderId: b.dataset.refund }); await reload(okMsg("ta.saved")); }
          catch (err) { b.disabled = false; m(errMsg(err)); }
        }; });
      });
      const byId = Object.fromEntries(r.screenings.map((x) => [x.screeningId, x]));
      const show = (dt) => { const el = dt.querySelector(".ta-scr"); if (!el.firstChild) draw(el, byId[dt.dataset.sid]); };  // drawn on first open
      box.querySelectorAll("details.scr").forEach((dt) => dt.addEventListener("toggle", () => { if (dt.open) show(dt); }));
      document.getElementById("ta-noacct").onchange = (e) => {
        box.classList.toggle("ta-only-noacct", e.target.checked);
        if (e.target.checked) box.querySelectorAll("details.scr").forEach((dt) => { dt.open = byId[dt.dataset.sid].orders.some((o) => !o.sub); });
      };
      const want = new URLSearchParams(location.search).get("sid"), wd = want && [...box.querySelectorAll("details.scr")].find((dt) => dt.dataset.sid === want);
      if (wd) { show(wd); wd.open = true; wd.scrollIntoView({ block: "start" }); }
      // deep link from the new-order email: /admin?tab=tickets&sid=<sid>&order=<id>
      const q = new URLSearchParams(location.search), oid = q.get("order");
      const hit = oid && [...box.querySelectorAll("li[data-oid]")].find((li) => li.dataset.oid === oid);
      if (hit) { hit.classList.add("ta-hit"); hit.scrollIntoView({ block: "center" }); }
    },

    async rsvps(box) {
      const r = await api("GET", "/admin/rsvps");
      const def = `<details class="scr panel ra-defbox"><summary><strong>${esc(t("ra.defTitle"))}</strong></summary><form class="ra-default"><label>${esc(t("ra.defDetails"))}<textarea name="d" rows="2" maxlength="1500">${esc(r.defaultDetails || "")}</textarea></label>
        <p class="hint">${esc(t("ra.defDetailsHint"))}</p><button class="btn btn-small" type="submit">${esc(t("ra.defSave"))}</button><span class="ra-def-m" aria-live="polite"></span></form></details>`;
      const ups = r.screenings.filter((x) => !x.past), past = r.screenings.filter((x) => x.past);
      const want = new URLSearchParams(location.search).get("sid") || (ups[0] || {}).screeningId;
      const fold = (x) => `<details class="scr panel"${x.screeningId === want ? " open" : ""} data-sid="${esc(x.screeningId)}"><summary>${lineR(x)}</summary><section class="rsvp-admin" data-sid="${esc(x.screeningId)}"></section></details>`;
      box.innerHTML = (r.screenings.length ? ups.map(fold).join("") : `<p class="hint">${esc(t("ra.none"))}</p>`)
        + (past.length ? `<h2>${esc(t("adm.pastH"))}</h2>${past.map(fold).join("")}` : "") + `<h2>${esc(t("adm.g.settings"))}</h2>` + def;
      admCount("rsvps", ups.reduce((a, d) => a + raAsk(d), 0));
      const df = box.querySelector(".ra-default");
      df.onsubmit = async (e) => {
        e.preventDefault();
        const m = df.querySelector(".ra-def-m");
        try { await api("POST", "/admin/rsvp-default-details", { details: df.d.value }); m.innerHTML = okMsg("ta.saved"); }
        catch (err) { m.innerHTML = errMsg(err); }
      };
      const byId = Object.fromEntries(r.screenings.map((x) => [x.screeningId, x]));
      box.querySelectorAll("section.rsvp-admin").forEach((el) => rsvpAdmin(el, byId[el.dataset.sid]));
      if (new URLSearchParams(location.search).get("sid")) { const o = box.querySelector("details.scr[open]"); if (o) o.scrollIntoView({ block: "start" }); }
    },

    async claims(box) {
      const r = await api("GET", "/admin/claims");
      admCount("claims", r.claims.length);
      const key = (c) => c.sub + "|" + c.screeningId;
      box.innerHTML = r.claims.length ? `<div class="row-actions"><button type="button" class="btn btn-small" data-bulk="approve">${esc(t("pc.approveSel"))}</button>
          <button type="button" class="btn btn-small btn-ghost" data-bulk="reject">${esc(t("pc.rejectSel"))}</button></div>
        <div class="table-wrap"><table class="tbl"><thead><tr><th><input type="checkbox" id="pcall" aria-label="all"></th><th>${esc(t("pc.member"))}</th><th>${esc(t("pc.screening"))}</th><th>${esc(t("pc.asked"))}</th><th></th></tr></thead>
        <tbody>${r.claims.map((c) => `<tr><td><input type="checkbox" class="pcx" value="${esc(key(c))}"></td>
          <td><div class="ra-who">${adminPic(c, "avatar-xs")}<div class="ra-who-t">${c.pid ? `<a class="ra-name" href="/member/${esc(c.pid)}" data-link>${esc(c.name || c.internalName || c.email)}</a>` : esc(c.name || c.email)}${realName(c)}${c.name || c.internalName ? `<span class="hint">${esc(c.email)}</span>` : ""}</div></div></td><td>${esc(c.date + " · " + c.title)}</td><td>${esc(fmtDate(c.at))}</td>
          <td class="nowrap"><button type="button" class="btn btn-small" data-one="approve" data-k="${esc(key(c))}">${esc(t("pc.approve"))}</button>
          <button type="button" class="btn btn-small btn-ghost" data-one="reject" data-k="${esc(key(c))}">${esc(t("pc.reject"))}</button></td></tr>`).join("")}</tbody></table></div>
        <div id="pcm" aria-live="polite"></div>` : `<p class="hint">${esc(t("pc.none"))}</p>`;
      const send = async (action, keys) => {
        if (!keys.length) return;
        const items = keys.map((k) => { const [sub, sid] = k.split("|"); return { sub: sub, screeningId: sid }; });
        const res = await api("POST", "/admin/claims", { action: action, items: items });
        await ADMIN.claims(box);
        const m = document.getElementById("pcm") || box;
        m.insertAdjacentHTML("afterbegin", okMsg("pc.done", { n: res.done }));
      };
      const all = document.getElementById("pcall");
      if (all) all.onchange = () => box.querySelectorAll(".pcx").forEach((x) => { x.checked = all.checked; });
      box.querySelectorAll("button[data-bulk]").forEach((b) => { b.onclick = () => send(b.dataset.bulk, [...box.querySelectorAll(".pcx:checked")].map((x) => x.value)); });
      box.querySelectorAll("button[data-one]").forEach((b) => { b.onclick = () => send(b.dataset.one, [b.dataset.k]); });
    },

    async activity(box) {
      const sp = new URLSearchParams(location.search);
      let days = sp.get("days") === "30" ? 30 : 7, group = "";
      const tm = (iso) => { try { return new Date(iso).toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Kyiv" }); } catch (e) { return ""; } };
      const draw = (r) => {
        const groups = ["tickets", "seats", "future", "films", "attendance", "members", "other"];
        const all = r.days.flatMap((d) => d.rows);
        const has = groups.filter((g) => all.some((x) => x.group === g));
        box.innerHTML = `<p class="hint">${esc(t("act.lead"))}</p>
          <div class="card stack"><label class="check"><input type="checkbox" id="act-dg"${r.digest ? " checked" : ""}> ${esc(t("act.digestOn", { to: r.digestTo || "—", h: r.digestHour }))}</label>
          ${r.lastDigest && r.lastDigest.sentAt && r.lastDigest.n ? `<p class="hint">${esc(t("act.last", { d: r.lastDigest.day, n: r.lastDigest.n }))}</p>` : ""}</div>
          <div class="act-bar"><span class="hint">${esc(t("act.days"))}</span>
            <button type="button" class="btn btn-small${days === 7 ? "" : " btn-ghost"}" data-days="7">${esc(t("act.d7"))}</button>
            <button type="button" class="btn btn-small${days === 30 ? "" : " btn-ghost"}" data-days="30">${esc(t("act.d30"))}</button>
            <span class="act-sep"></span>
            <button type="button" class="btn btn-small${group ? " btn-ghost" : ""}" data-g="">${esc(t("act.all"))} (${all.length})</button>
            ${has.map((g) => `<button type="button" class="btn btn-small${group === g ? "" : " btn-ghost"}" data-g="${g}">${esc(t("act.g." + g))} (${all.filter((x) => x.group === g).length})</button>`).join("")}</div>
          ${r.days.map((d) => {
            const rows = d.rows.filter((x) => !group || x.group === group);
            return `<h2 class="act-day">${esc(fmtDay(d.day, { weekday: "long", month: "long", day: "numeric" }))}</h2>` + (rows.length ? `<ul class="act-list">${rows.map((x) => `<li>
              <span class="act-time">${esc(tm(x.at))}</span>${x.pid ? adminPic(x, "avatar-xs") : ""}
              <span class="act-txt">${x.pid ? `<a href="/member/${esc(x.pid)}" data-link>${esc(x.who)}</a>${realName(x)}` : `<strong>${esc(x.who)}</strong>`}
              ${x.slug ? `<a href="/film/${encodeURIComponent(x.slug)}" data-link class="act-what">${esc(x.text)}</a>` : `<span class="act-what">${esc(x.text)}</span>`}</span></li>`).join("")}</ul>`
              : `<p class="hint">${esc(t("act.none"))}</p>`);
          }).join("")}`;
        document.getElementById("act-dg").onchange = async (ev) => { draw(await api("POST", "/admin/activity?days=" + days, { digest: ev.target.checked })); };
        box.querySelectorAll("[data-days]").forEach((b) => { b.onclick = async () => { days = +b.dataset.days; draw(await api("GET", "/admin/activity?days=" + days)); }; });
        box.querySelectorAll("[data-g]").forEach((b) => { b.onclick = () => { group = b.dataset.g; draw(r); }; });
      };
      draw(await api("GET", "/admin/activity?days=" + days));
    },

    async discussions(box) {
      const r = await api("GET", "/admin/discussion");
      box.innerHTML = r.posts.length ? `<div class="table-wrap"><table class="tbl"><thead><tr><th>${esc(t("ad.film"))}</th><th>${esc(t("ad.author"))}</th><th>${esc(t("ad.post"))}</th><th>${esc(t("ad.when"))}</th></tr></thead>
        <tbody>${r.posts.map((p) => `<tr${p.hidden ? ` class="is-hidden"` : ""}><td><a href="/film/${esc(p.slug)}#discussion" data-link>${esc(p.title)}</a></td>
          <td><a href="/member/${esc(p.pid)}" data-link>${esc(p.name || p.internalName || t("dc.member"))}</a>${p.internalName && p.internalName !== p.name ? ` <span class="hint">(${esc(p.internalName)})</span>` : ""}</td>
          <td>${p.deleted ? `<em class="hint">${esc(t("dc.deleted"))}</em>` : esc(p.text)}${p.reply ? ` <span class="hint">· ${esc(t("ad.reply"))}</span>` : ""}${p.pinned ? ` <span class="hint">· ${esc(t("ad.pinned"))}</span>` : ""}${p.hidden ? ` <span class="hint">· ${esc(t("dc.hidden"))}</span>` : ""}</td>
          <td class="nowrap">${esc(fmtWhen(p.at))}</td></tr>`).join("")}</tbody></table></div>` : `<p class="hint">${esc(t("ad.none"))}</p>`;
    },

    async candidates(box) {
      const c = await catalog();
      const r = await api("GET", "/admin/candidates");
      const tomorrow = new Date(Date.now() + 7 * 864e5).toISOString().slice(0, 10);
      const wanted = r.wanted.filter((w) => w.n > 0);
      const confirmedL = r.wanted.filter((w) => w.confirmed);
      const sx = r.screenTest;  // owner only (null for other admins, who vote too)
      const stRanked = sx ? sx.films.filter((x) => x.ranked) : [], stRest = sx ? sx.films.filter((x) => !x.ranked) : [];
      const stPct = (x) => Math.round(100 * x.yes / x.n) + "%";
      const stRow = (x, i) => `<tr>${i == null ? "" : `<td>${i + 1}</td>`}<td><a href="/film/${encodeURIComponent(x.slug)}" data-link>${esc(x.title)}</a>${x.year ? ` <span class="hint">${esc(x.year)}</span>` : ""}</td>
        ${i == null ? "" : `<td><strong>${stPct(x)}</strong></td>`}<td>${x.n}</td><td>${esc(x.why.map((k) => t("sta." + k)).join(", "))}</td></tr>`;
      const stHtml = sx ? `<h2 id="screen-test-ranking">${esc(t("sta.title"))}</h2><p class="hint">${esc(t("sta.help", { min: sx.min, n: sx.films.length }))}</p>
        ${stRanked.length ? `<div class="table-wrap"><table class="tbl"><thead><tr><th>#</th><th>${esc(t("admc.film"))}</th><th>${esc(t("sta.pct"))}</th><th>${esc(t("sta.answers"))}</th><th>${esc(t("sta.why"))}</th></tr></thead><tbody>${stRanked.map(stRow).join("")}</tbody></table></div>` : `<p>${esc(t("sta.none", { min: sx.min }))}</p>`}
        ${stRest.length ? `<details><summary>${esc(t("sta.waiting", { n: stRest.length }))}</summary><div class="table-wrap"><table class="tbl"><thead><tr><th>${esc(t("admc.film"))}</th><th>${esc(t("sta.answers"))}</th><th>${esc(t("sta.why"))}</th></tr></thead><tbody>${stRest.map((x) => stRow(x, null)).join("")}</tbody></table></div></details>` : ""}` : "";
      const pick = [...new Map([...confirmedL, ...stRanked.slice(0, 8), ...wanted.slice(0, 12)].map((w) => [w.slug, stRanked.find((x) => x.slug === w.slug) || w])).values()];
      box.innerHTML = `${stHtml}<h2>${esc(t("admf.add"))}</h2>
        <form class="inline-form" id="faf"><label class="grow">${esc(t("admf.url"))}<input name="url" required autocomplete="off" inputmode="url"></label>
          <button class="btn" type="submit">${esc(t("admf.addBtn"))}</button></form><div id="fam" aria-live="polite"></div>
        <h2>${esc(t("admf.sugg"))}${(r.suggestions || []).filter((x) => x.recent).length ? ` <span class="badge badge-ok">${esc(t("admf.suggNew", { n: r.suggestions.filter((x) => x.recent).length }))}</span>` : ""}</h2>
        ${(r.suggestions || []).length ? `<div class="table-wrap"><table class="tbl"><thead><tr><th>${esc(t("admc.film"))}</th><th>Letterboxd</th><th>${esc(t("admf.suggBy"))}</th><th>${esc(t("admf.suggWhen"))}</th><th>${esc(t("admf.suggStatus"))}</th><th></th></tr></thead>
        <tbody>${r.suggestions.map((x) => `<tr><td>${x.status === "live" ? `<a href="/film/${encodeURIComponent(x.slug)}" data-link>${esc(x.title)}</a>` : `<a href="https://letterboxd.com/film/${encodeURIComponent(x.slug)}/" target="_blank" rel="noopener">${esc(x.title)}</a>`}${x.year ? ` <span class="hint">${esc(x.year)}</span>` : ""}</td>
          <td>${x.rating != null ? esc(Number(x.rating).toFixed(2)) : "—"}</td>
          <td>${x.pid ? `${adminPic(x, "avatar-xs")}<a href="/member/${esc(x.pid)}" data-link>${esc(x.name || x.internalName || "—")}</a>${realName(x)}` : "—"}</td>
          <td class="nowrap">${esc(x.addedAt ? fmtWhen(x.addedAt) : "")}</td>
          <td>${esc(t("admf.st_" + x.status))}${x.rejected ? ` <span class="hint">(${esc(t("admf.rej_" + x.rejected))})</span>` : ""}</td>
          <td>${x.status === "live" || x.status === "pending" ? `<button type="button" class="btn btn-small btn-ghost" data-cs="${esc(x.slug)}" data-k="removed" data-v="1">${esc(t("fs.rm"))}</button>`
            : x.status === "removed" ? `<button type="button" class="btn btn-small btn-ghost" data-cs="${esc(x.slug)}" data-k="removed" data-v="0">${esc(t("admf.restore"))}</button>` : ""}</td></tr>`).join("")}</tbody></table></div>` : `<p class="hint">—</p>`}
        <h2>${esc(t("admf.confirmed"))}</h2>
        ${confirmedL.length ? `<ul class="email-list">${confirmedL.map((w) => `<li><a href="/film/${encodeURIComponent(w.slug)}" data-link>${esc(w.title)}</a>
          <button type="button" class="btn btn-small btn-ghost" data-cs="${esc(w.slug)}" data-k="confirmed" data-v="0">${esc(t("fut.adminUnconfirm"))}</button></li>`).join("")}</ul>` : `<p class="hint">—</p>`}
        ${r.removed && r.removed.length ? `<h2>${esc(t("admf.removed"))}</h2><ul class="email-list">${r.removed.map((w) => `<li>${esc(w.title)}
          <button type="button" class="btn btn-small btn-ghost" data-cs="${esc(w.slug)}" data-k="removed" data-v="0">${esc(t("admf.restore"))}</button></li>`).join("")}</ul>` : ""}
        ${!sx ? "" : `<h2>${esc(t("admc.wanted"))}</h2>`}
        ${!sx ? "" : wanted.length ? `<div class="table-wrap"><table class="tbl"><thead><tr><th>#</th><th>${esc(t("admc.film"))}</th><th>${esc(t("admc.n"))}</th></tr></thead>
        <tbody>${wanted.slice(0, 50).map((w, i) => `<tr><td>${i + 1}</td><td><a href="/film/${encodeURIComponent(w.slug)}" data-link>${esc(w.title)}</a></td><td>${w.n}</td></tr>`).join("")}</tbody></table></div>` : `<p class="hint">—</p>`}
        <h2>${esc(t("admc.newPoll"))}</h2>
        <form class="card stack" id="pf"><fieldset class="poll-pick" id="pp"><legend>${esc(t("admc.pick"))}</legend>
          ${pick.map((w) => `<label class="check"><input type="checkbox" name="opt" value="${esc(w.slug)}"> ${esc(w.title)}${!sx ? "" : ` <span class="hint">(${w.ranked ? stPct(w) : "♥ " + (w.n || 0)})</span>`}</label>`).join("")}</fieldset>
          <label>${esc(t("admf.pollSearch"))}<input list="cand-titles" id="padd" autocomplete="off"></label>
          <datalist id="cand-titles">${r.wanted.map((w) => `<option value="${esc(w.title + (w.year ? " (" + w.year + ")" : ""))}"></option>`).join("")}</datalist>
          <div class="ra-grid"><label>${esc(t("admc.closesAt"))}<input type="datetime-local" name="closesAt" required value="${esc(tomorrow + "T20:00")}"></label>
          <label>${esc(t("admc.target"))}<input type="date" name="target"></label></div>
          <div><button class="btn" type="submit">${esc(t("admc.create"))}</button></div><div id="pfm" aria-live="polite"></div></form>
        <h2>${esc(t("admc.polls"))}</h2>
        ${r.polls.map((p) => {
          const tt = (s) => (p.options.find((o) => o.slug === s) || { title: s }).title;
          const win = p.open ? "" : (p.screeningAdded ? `<p class="msg ok">${esc(t("admc.screeningAdded", { s: p.screeningAdded }))}</p>`
            : (p.winners || []).length ? `<form class="inline-form poll-scr" data-pid="${esc(p.id)}">
                ${p.winners.length > 1 ? `<label>${esc(t("admc.tiePick"))}<select name="slug">${p.winners.map((s) => `<option value="${esc(s)}">${esc(tt(s))}</option>`).join("")}</select></label>` : `<input type="hidden" name="slug" value="${esc(p.winners[0])}">`}
                <label>${esc(t("admc.date"))}<input type="date" name="date" required value="${esc(p.target || "")}"></label>
                <button class="btn btn-small" type="submit">${esc(t("admc.createScreening", { f: p.winners.length > 1 ? "…" : tt(p.winners[0]), d: p.target || "…" }))}</button><span class="pscr-m" aria-live="polite"></span></form>` : "");
          return `<div class="card admin-poll"><p><strong>${esc(p.closesAt || p.closes)}</strong> · ${esc(t(p.open ? "admc.open" : "admc.closedLbl"))} · ${esc(t("poll.votes", { n: p.total }))}${p.target ? ` · ${esc(t("admc.target"))}: ${esc(p.target)}` : ""}
          <button type="button" class="btn btn-small btn-ghost" data-del="${esc(p.id)}">${esc(t("admc.delete"))}</button></p>
          ${p.open ? "" : `<p><strong>${esc(pollChose(p))}</strong>${p.closedMailAt ? ` <span class="hint">· ${esc(t("admc.mailSent", { d: fmtWhen(p.closedMailAt) }))}</span>` : ""}</p>`}
          <ol>${p.options.map((o) => `<li>${esc(o.title)} — ${p.results[o.slug]}${(p.voters && p.voters[o.slug] || []).length ? `<ul class="poll-voters">${p.voters[o.slug].map((v) => `<li>${adminPic(v, "avatar-xs")}<a href="/member/${esc(v.pid)}" data-link>${esc(v.name || v.internalName || "—")}</a>${realName(v)}</li>`).join("")}</ul>` : ""}</li>`).join("")}</ol>${win}</div>`; }).join("") || `<p class="hint">—</p>`}`;
      box.querySelectorAll("form.poll-scr").forEach((fm) => fm.addEventListener("submit", async (e) => {
        e.preventDefault();
        try { await api("POST", "/admin/polls/screening", { id: fm.dataset.pid, slug: fm.slug.value, date: fm.date.value }); await ADMIN.candidates(box); }
        catch (err) { fm.querySelector(".pscr-m").innerHTML = errMsg(err); }
      }));
      const byLabel = new Map(r.wanted.map((w) => [w.title + (w.year ? " (" + w.year + ")" : ""), w]));
      document.getElementById("padd").addEventListener("change", (e) => {
        const w = byLabel.get(e.target.value);
        if (!w) return;
        if (!box.querySelector(`#pp input[value="${CSS.escape(w.slug)}"]`)) document.getElementById("pp").insertAdjacentHTML("beforeend",
          `<label class="check"><input type="checkbox" name="opt" value="${esc(w.slug)}" checked> ${esc(w.title)}</label>`);
        else box.querySelector(`#pp input[value="${CSS.escape(w.slug)}"]`).checked = true;
        e.target.value = "";
      });
      document.getElementById("faf").addEventListener("submit", async (e) => {
        e.preventDefault();
        const m = document.getElementById("fam");
        try { const a = await api("POST", "/admin/candidates/add", { url: e.target.url.value }); FUT = null; await ADMIN.candidates(box); document.getElementById("fam").innerHTML = okMsg("admf.added", { t: a.title }); }
        catch (err) { m.innerHTML = `<div class="msg err">${esc(t(err.code === "already_screened" ? "admf.screened" : err.code === "bad_url" ? "admf.badUrl" : "rv.err"))}</div>`; }
      });
      box.querySelectorAll("button[data-cs]").forEach((b) => b.addEventListener("click", async () => {
        await api("POST", "/admin/candidates/set", { slug: b.dataset.cs, [b.dataset.k]: b.dataset.v === "1" }); FUT = null; await ADMIN.candidates(box);
      }));
      document.getElementById("pf").addEventListener("submit", async (e) => {
        e.preventDefault();
        const opts = [...e.target.querySelectorAll("input[name=opt]:checked")].map((x) => x.value);
        try { await api("POST", "/admin/polls", { options: opts, closesAt: e.target.closesAt.value, target: e.target.target.value }); await ADMIN.candidates(box); }
        catch (err) { document.getElementById("pfm").innerHTML = `<div class="msg err">${esc(t(err.code === "bad_closes" || err.code === "bad_target" ? "admc.err_" + err.code : "admc.pickErr"))}</div>`; }
      });
      box.querySelectorAll("button[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm(t("admc.confirm"))) return;
        await api("POST", "/admin/polls/delete", { id: b.dataset.del }); await ADMIN.candidates(box);
      }));
    },

    async orders(box) {
      const c = await catalog();
      const perDate = {};
      c.screenings.forEach((s) => { perDate[s.date] = (perDate[s.date] || 0) + 1; });
      const multi = Object.keys(perDate).filter((d) => perDate[d] > 1).sort().reverse()
        .map((d) => `<option value="date:${esc(d)}">${esc(d + " · " + t("ord.allOnDate", { n: perDate[d] }))}</option>`).join("");
      const opts = multi + c.screenings.slice().reverse().map((s) => `<option value="${esc(s.id)}">${esc(s.date + " · " + s.title)}</option>`).join("");
      box.innerHTML = `<div class="card stack-card">
          <p>${esc(t("ord.how"))}</p>
          <label>${esc(t("ord.file"))}<input type="file" id="of" accept=".csv,text/csv"></label>
          <div id="om" aria-live="polite"></div>
        </div>
        <div id="op"></div>`;
      let csv = "";
      const msg = (h) => { document.getElementById("om").innerHTML = h; };

      async function saveMap() {
        const items = [...document.querySelectorAll("#op select")].filter((x) => x.value !== x.dataset.orig)
          .map((x) => ({ key: x.dataset.key, screeningId: x.value }));
        if (items.length) await api("PUT", "/admin/product-map", { items: items });
        document.querySelectorAll("#op select").forEach((x) => { x.dataset.orig = x.value; });
      }
      async function preview() {
        const r = await api("POST", "/admin/orders/preview", { csv: csv });
        document.getElementById("op").innerHTML = `
          <p class="hint">${esc(t("ord.counts", r.counts))}</p>
          ${r.problems.length ? `<div class="msg err">${r.problems.map(esc).join("<br>")}</div>` : ""}
          ${r.products.length ? `<h2>${esc(t("ord.products"))}</h2><p class="hint">${esc(t("ord.mapHelp"))}</p>
          <div class="table-wrap"><table class="tbl"><thead><tr><th>${esc(t("ord.product"))}</th><th>${esc(t("ord.lines"))}</th><th>${esc(t("ord.new"))}</th><th>${esc(t("ord.screening"))}</th></tr></thead>
          <tbody>${r.products.map((p) => `<tr><td>${esc(p.label)}</td><td>${p.lines} / ${p.tickets}</td><td>${p.new}</td>
            <td><select data-key="${esc(p.key)}" data-orig="${esc(p.screeningId)}" aria-label="${esc(t("ord.screening"))}">
              <option value="">${esc(t("ord.unmapped"))}</option><option value="-">${esc(t("ord.ignore"))}</option>${opts}</select></td></tr>`).join("")}</tbody></table></div>
          <div class="row-actions"><button class="btn btn-ghost" type="button" id="osave">${esc(t("ord.saveMap"))}</button>
            <button class="btn" type="button" id="oimp">${esc(t("ord.import"))}</button></div>` : ""}`;
        document.querySelectorAll("#op select").forEach((x) => { x.value = x.dataset.orig; });
        const save = document.getElementById("osave"), imp = document.getElementById("oimp");
        if (save) save.onclick = async () => { try { await saveMap(); msg(okMsg("ord.saved")); } catch (e) { msg(errMsg(e)); } };
        if (imp) imp.onclick = async () => {
          imp.disabled = true;
          try {
            await saveMap();
            // The server imports as much as fits in one request and returns `next`; keep going until done.
            const sum = {}, unm = {};
            let start = 0;
            while (start !== null) {
              const r2 = await api("POST", "/admin/orders/import", { csv: csv, start: start });
              Object.entries(r2.result).forEach(([k, v]) => { if (k !== "members") sum[k] = (sum[k] || 0) + v; });
              sum.members = Math.max(sum.members || 0, r2.result.members);
              r2.unmapped.forEach((u) => { unm[u.label] = (unm[u.label] || 0) + u.lines; });
              start = r2.next;
              if (start !== null) msg(okMsg("ord.progress", { n: start, m: r2.total }));
            }
            const ul = Object.keys(unm).sort();
            msg(okMsg("ord.result", sum) + (ul.length ? `<div class="msg err">${esc(t("ord.unmappedList"))}<br>${ul.map((k) => esc(k + " (" + unm[k] + ")")).join("<br>")}</div>` : ""));
            await preview();
          } catch (e) { msg(errMsg(e)); imp.disabled = false; }
        };
      }
      document.getElementById("of").addEventListener("change", async (ev) => {
        const file = ev.target.files[0];
        msg("");
        if (!file) return;
        if (file.size > 5 * 1024 * 1024) { msg(`<div class="msg err">${esc(t("ord.tooBig"))}</div>`); return; }
        csv = await file.text();
        try { await preview(); } catch (e) { msg(errMsg(e)); }
      });
    },

    async members(box) {
      const ov = await api("GET", "/admin/overview");
      box.innerHTML = `<p class="hint">${esc(t("mem.summary", { n: ov.members.length, p: ov.pending }))}</p>
        <div class="filters"><label class="filter filter-search">${esc(t("mem.search"))}<input type="search" id="ms" autocomplete="off"></label>
        <label class="check"><input type="checkbox" id="mnotg"> ${esc(t("mem.noTelegram"))} (${ov.members.filter((m) => !m.telegram).length})</label>
        <label class="check"><input type="checkbox" id="mbadwa"> ${esc(t("mem.badWa"))} (${ov.members.filter((m) => m.whatsappInvalid).length})</label></div>
        <div class="table-wrap"><table class="tbl tbl-click"><thead><tr><th></th><th>${esc(t("mem.name"))}</th><th>${esc(t("mem.email"))}</th>
          <th>${esc(t("mem.telegram"))}</th><th>${esc(t("mem.credits"))}</th><th>${esc(t("mem.badge"))}</th></tr></thead>
        <tbody>${ov.members.map((m) => `<tr tabindex="0" data-sub="${esc(m.sub)}" data-pid="${esc(m.pid)}" data-tg="${m.telegram ? 1 : 0}" data-badwa="${m.whatsappInvalid ? 1 : 0}" data-q="${esc((m.name + " " + (m.internalName || "") + " " + m.email + " " + m.telegram).toLowerCase())}">
          <td>${adminPic(m, "avatar-xs")}</td><td>${esc(m.name || m.internalName || "—")}${m.internalName && m.internalName !== m.name ? `<br>${realName(m)}` : ""}</td><td>${esc(m.email)}</td><td>${esc(m.telegram)}${m.whatsappInvalid ? ` <span class="badge badge-bad">${esc(t("wa.check"))}</span>` : ""}</td><td>${m.total}</td><td>${esc(tierName(m.tier))}</td></tr>`).join("")}</tbody></table></div>
        `;
      const memFilter = () => {
        const q = document.getElementById("ms").value.trim().toLowerCase(), noTg = document.getElementById("mnotg").checked, badWa = document.getElementById("mbadwa").checked;
        box.querySelectorAll("tbody tr").forEach((tr) => { tr.hidden = (q && !tr.dataset.q.includes(q)) || (noTg && tr.dataset.tg === "1") || (badWa && tr.dataset.badwa !== "1"); });
      };
      document.getElementById("ms").addEventListener("input", memFilter);
      document.getElementById("mnotg").addEventListener("change", memFilter);
      document.getElementById("mbadwa").addEventListener("change", memFilter);
      const open = (tr) => go("/member/" + tr.dataset.pid);
      box.querySelectorAll("tbody tr").forEach((tr) => {
        tr.addEventListener("click", () => open(tr));
        tr.addEventListener("keydown", (e) => { if (e.key === "Enter") open(tr); });
      });
      const wantSub = new URLSearchParams(location.search).get("sub");  // old deep link: open the member page
      const hit = wantSub && ov.members.find((m) => m.sub === wantSub);
      if (hit) { go("/member/" + hit.pid, true); return; }
    },

    async badges(box) {
      const ov = await api("GET", "/admin/overview");
      let tiers = ov.tiers.map((x) => Object.assign({}, x));
      function draw(note) {
        box.innerHTML = `<p class="hint">${esc(t("bdg.help"))}</p>
          <div class="table-wrap"><table class="tbl"><thead><tr><th>${esc(t("bdg.min"))}</th><th>${esc(t("bdg.en"))}</th><th>${esc(t("bdg.uk"))}</th><th></th></tr></thead>
          <tbody>${tiers.map((x, i) => `<tr>
            <td><input type="number" min="1" step="1" data-i="${i}" data-f="min" value="${esc(x.min)}" aria-label="${esc(t("bdg.min"))}"></td>
            <td><input maxlength="40" data-i="${i}" data-f="en" value="${esc(x.en)}" aria-label="${esc(t("bdg.en"))}"></td>
            <td><input maxlength="40" data-i="${i}" data-f="uk" value="${esc(x.uk || "")}" aria-label="${esc(t("bdg.uk"))}"></td>
            <td><button type="button" class="btn btn-small btn-ghost" data-rm="${i}">${esc(t("bdg.remove"))}</button></td></tr>`).join("")}</tbody></table></div>
          <div class="row-actions"><button type="button" class="btn btn-ghost" id="badd">${esc(t("bdg.add"))}</button>
            <button type="button" class="btn" id="bsave">${esc(t("bdg.save"))}</button></div>
          <div id="bm" aria-live="polite">${note || ""}</div>`;
        box.querySelectorAll("input[data-i]").forEach((inp) => inp.addEventListener("input", () => {
          tiers[inp.dataset.i][inp.dataset.f] = inp.dataset.f === "min" ? Number(inp.value) : inp.value;
        }));
        box.querySelectorAll("button[data-rm]").forEach((b) => b.addEventListener("click", () => { tiers.splice(Number(b.dataset.rm), 1); draw(); }));
        document.getElementById("badd").onclick = () => { tiers.push({ min: (tiers.length ? Math.max(...tiers.map((x) => x.min || 0)) : 0) + 10, en: "", uk: "" }); draw(); };
        document.getElementById("bsave").onclick = async () => {
          try {
            const r = await api("PUT", "/admin/badges", { tiers: tiers });
            tiers = r.tiers; TIERS = r.tiers; await loadMe(); draw(okMsg("bdg.saved"));
          } catch (e) { document.getElementById("bm").innerHTML = `<div class="msg err">${esc(t("bdg.bad"))}</div>`; }
        };
      }
      draw();
    },

    async achievements(box) {
      let items = (await api("GET", "/admin/achievements")).achievements;
      const ruleText = (a) => [a.type, a.director || a.event || a.date || (a.from ? a.from + "–" + a.to : ""), "≥ " + a.min].filter(Boolean).join(" · ");
      function draw(note) {
        box.innerHTML = `<p class="hint">${esc(t("ach2.help"))}</p>
          <div class="table-wrap"><table class="tbl"><thead><tr><th>${esc(t("ach2.on"))}</th><th></th><th>${esc(t("bdg.en"))}</th><th>${esc(t("bdg.uk"))}</th><th>${esc(t("bg.descEn"))}</th><th>${esc(t("bg.descUk"))}</th><th>${esc(t("ach2.rule"))}</th></tr></thead>
          <tbody>${items.map((a, i) => `<tr>
            <td><input type="checkbox" data-i="${i}" data-f="enabled" ${a.enabled ? "checked" : ""} aria-label="${esc(t("ach2.on"))}"></td>
            <td aria-hidden="true">${esc(a.icon || "")}</td>
            <td><input maxlength="40" data-i="${i}" data-f="en" value="${esc(a.en)}" aria-label="${esc(t("bdg.en"))}"></td>
            <td><input maxlength="40" data-i="${i}" data-f="uk" value="${esc(a.uk || "")}" aria-label="${esc(t("bdg.uk"))}"></td>
            <td><textarea maxlength="160" rows="2" data-i="${i}" data-f="desc_en" aria-label="${esc(t("bg.descEn"))}">${esc(a.desc_en || "")}</textarea></td>
            <td><textarea maxlength="160" rows="2" data-i="${i}" data-f="desc_uk" aria-label="${esc(t("bg.descUk"))}">${esc(a.desc_uk || "")}</textarea></td>
            <td class="hint">${esc(ruleText(a))}</td></tr>`).join("")}</tbody></table></div>
          <div class="row-actions"><button type="button" class="btn" id="asave">${esc(t("ach2.save"))}</button></div>
          <div id="asm" aria-live="polite">${note || ""}</div>`;
        box.querySelectorAll("input[data-i], textarea[data-i]").forEach((inp) => inp.addEventListener("input", () => {
          items[inp.dataset.i][inp.dataset.f] = inp.type === "checkbox" ? inp.checked : inp.value;
        }));
        box.querySelectorAll("input[type=checkbox]").forEach((inp) => inp.addEventListener("change", () => { items[inp.dataset.i].enabled = inp.checked; }));
        document.getElementById("asave").onclick = async () => {
          try {
            items = (await api("PUT", "/admin/achievements", { items: items.map((a) => ({ id: a.id, en: a.en, uk: a.uk, enabled: a.enabled, desc_en: a.desc_en, desc_uk: a.desc_uk })) })).achievements;
            await loadMe(); draw(okMsg("ach2.saved"));
          } catch (e) { document.getElementById("asm").innerHTML = errMsg(e); }
        };
      }
      draw();
    },

    async admins(box) {
      const ov = await api("GET", "/admin/overview");
      let extra = ov.admins.extra, board = ov.admins.board || [], orderMail = ov.admins.orderMail || [], replyTo = ov.admins.replyTo || "";
      const take = (r) => { extra = r.extra; board = r.board; orderMail = r.orderMail || []; replyTo = r.replyTo || ""; };
      function draw(note) {
        box.innerHTML = `<p class="hint">${esc(t("adm2.help"))}</p>
          <p class="hint">${esc(t("adm2.bootstrap", { n: ov.admins.bootstrapCount }))}</p>
          <ul class="admin-list">${extra.map((e) => `<li><span>${esc(e)}</span>
            <label class="check inline"><input type="checkbox" data-board="${esc(e)}"${board.includes(e) ? " checked" : ""}> ${esc(t("adm2.board"))}</label>
            <label class="check inline"><input type="checkbox" data-flag="orderMail" data-em="${esc(e)}"${orderMail.includes(e) ? " checked" : ""}> ${esc(t("adm2.orderMail"))}</label>
            <label class="check inline"><input type="checkbox" data-flag="replyTo" data-em="${esc(e)}"${replyTo === e ? " checked" : ""}> ${esc(t("adm2.replyTo"))}</label>
            <button type="button" class="btn btn-small btn-ghost" data-rm="${esc(e)}">${esc(t("adm2.remove"))}</button></li>`).join("")}</ul>
          <form class="inline-form" id="af2">
            <label class="grow">${esc(t("adm2.email"))}<input type="email" name="email" required autocomplete="off"></label>
            <button class="btn" type="submit">${esc(t("adm2.add"))}</button>
          </form>
          <div id="am" aria-live="polite">${note || ""}</div>`;
        box.querySelectorAll("input[data-board]").forEach((x) => x.addEventListener("change", async () => {
          try { take(await api("POST", "/admin/admins", { email: x.dataset.board, action: "board", on: x.checked })); draw(okMsg("adm2.boardSaved")); }
          catch (e) { draw(errMsg(e)); }
        }));
        box.querySelectorAll("input[data-flag]").forEach((x) => x.addEventListener("change", async () => {
          try { take(await api("POST", "/admin/admins", { email: x.dataset.em, action: x.dataset.flag, on: x.checked })); draw(okMsg("adm2.flagSaved")); }
          catch (e) { draw(errMsg(e)); }
        }));
        box.querySelectorAll("button[data-rm]").forEach((b) => b.addEventListener("click", async () => {
          try { take(await api("POST", "/admin/admins", { email: b.dataset.rm, action: "remove" })); draw(); }
          catch (e) { draw(e.code === "cannot_remove_self" ? `<div class="msg err">${esc(t("adm2.cantSelf"))}</div>` : errMsg(e)); }
        }));
        document.getElementById("af2").addEventListener("submit", async (e) => {
          e.preventDefault();
          try { take(await api("POST", "/admin/admins", { email: e.target.email.value, action: "add" })); draw(); }
          catch (err) { draw(errMsg(err)); }
        });
      }
      draw();
    },
  };

  // "I was there" toggle on film pages
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button.claim");
    if (!b || !ME) return;
    b.disabled = true;
    try {
      const r = await api("POST", "/me/claims", { screeningId: b.dataset.sid, attended: b.dataset.on !== "1" });
      MYC = r.credits;
      ACH = r.achievements || ACH;
      render();
    } catch (err) {
      b.disabled = false;
      b.insertAdjacentHTML("afterend", ` <span class="hint">${esc(t("film.claimErr"))}</span>`);
    }
  });

  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button.miss");
    if (!b || !ME) return;
    b.disabled = true;
    try {
      const r = await api("POST", "/me/missed", { screeningId: b.dataset.sid, missed: b.dataset.missed === "1" });
      MYC = r.credits; ACH = r.achievements || ACH;
      render();
    } catch (err) { b.disabled = false; if (!b.nextElementSibling) b.insertAdjacentHTML("afterend", ` <span class="hint">${esc(t("miss.err"))}</span>`); }
  });

  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button.claim-cancel");
    if (!b || !ME) return;
    b.disabled = true;
    try { const r = await api("POST", "/me/claims", { screeningId: b.dataset.sid, attended: false }); MYC = r.credits; render(); }
    catch (err) { b.disabled = false; }
  });

  // ♥ Want to see (Future Films cards + candidate film pages)
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button.want-tog");
    if (!b || !ME) return;
    e.preventDefault();
    b.disabled = true;
    try {
      const r = await api("POST", "/me/want", { slug: b.dataset.slug, want: b.dataset.on !== "1" });
      MYC.myWants = r.myWants;
      if ("count" in r) WANTS[b.dataset.slug] = r.count;
      document.querySelectorAll(`button.want-tog[data-slug="${CSS.escape(b.dataset.slug)}"]`).forEach((x) => { x.outerHTML = wantCtl(x.dataset.slug, x.classList.contains("heart-big")); });
      if (document.getElementById("wanters")) loadWanters(b.dataset.slug);
      const tab = document.querySelector(".fut-tabs a:last-child");
      if (tab) tab.textContent = `${t("fut.mine")} (${myWants().size})`;
    } catch (err) { b.disabled = false; }
  });
  // Admin: "Hosted by" on any public screening, past or upcoming (film page): a name, optionally linked to a member
  const saveHost = async (f, extra) => {
    f.querySelectorAll("button").forEach((b) => { b.disabled = true; });
    try {
      const body = { screeningId: f.dataset.sid, host: f.host.value, ...extra };
      if (f.sub.value) body.sub = f.sub.value;
      const r = await api("POST", "/admin/screening-host", body);
      if (r.host) HOSTS[f.dataset.sid] = r.host; else delete HOSTS[f.dataset.sid];
      if (r.pid) HOST_PIDS[f.dataset.sid] = r.pid; else delete HOST_PIDS[f.dataset.sid];
      render();
    } catch (err) { f.querySelectorAll("button").forEach((b) => { b.disabled = false; }); alert(t("in.error")); }
  };
  document.addEventListener("submit", (e) => {
    const f = e.target.closest("form.host-admin");
    if (!f || !ME || !ME.isAdmin) return;
    e.preventDefault();
    saveHost(f, {});
  });
  let hostQ = 0;
  document.addEventListener("input", async (e) => {
    const x = e.target.closest("form.host-admin input[name=q]");
    if (!x) return;
    const f = x.form, q = x.value.trim(), n = ++hostQ;
    const ul = f.querySelector(".host-results");
    if (q.length < 2) { ul.innerHTML = ""; return; }
    try {
      const r = await api("GET", "/admin/member-search?q=" + encodeURIComponent(q));
      if (n !== hostQ) return;
      ul.innerHTML = r.members.length ? r.members.map((m) => `<li><button type="button" class="host-pick" data-sub="${esc(m.sub)}" data-name="${esc(m.name || "")}">
        ${avatarImg(m.avatar, "avatar-xs")} ${esc(m.name || "—")}${m.internalName && m.internalName !== m.name ? ` <span class="hint">(${esc(m.internalName)})</span>` : ""}
        <span class="hint">${esc([m.email, m.telegram].filter(Boolean).join(" · "))}</span></button></li>`).join("") : `<li class="hint">${esc(t("ha.none"))}</li>`;
    } catch (err) { /* ignore */ }
  });
  document.addEventListener("click", (e) => {
    const b = e.target.closest("form.host-admin .host-pick, form.host-admin .host-unlink");
    if (!b) return;
    const f = b.closest("form");
    if (b.classList.contains("host-unlink")) { saveHost(f, { unlink: true }); return; }
    f.sub.value = b.dataset.sub;
    if (b.dataset.name && (!f.host.value.trim() || (f.host.value.trim() !== b.dataset.name && confirm(t("ha.useName", { n: b.dataset.name }))))) f.host.value = b.dataset.name;
    if (!f.host.value.trim()) { alert(t("ha.needName")); f.host.focus(); return; }
    saveHost(f, {});
  });
  // Admin: silent / B&W flag toggles on film pages
  document.addEventListener("change", async (e) => {
    const x = e.target.closest("input.film-flag");
    if (!x || !ME || !ME.isAdmin) return;
    x.disabled = true;
    try {
      const r = await api("POST", "/admin/film-flags", { slug: x.dataset.slug, [x.dataset.k]: x.checked });
      FLAGS[x.dataset.slug] = r.flags;
      render();
    } catch (err) { x.checked = !x.checked; x.disabled = false; }
  });
  // Locked stars: say why instead of doing nothing
  document.addEventListener("click", (e) => {
    const b = e.target.closest("button.rate-locked, .stars-locked");
    if (b && !ME) {
      try { sessionStorage.setItem("kcs.next", location.pathname + location.search + location.hash); } catch (err) { /* ignore */ }
      go("/signin"); return;
    }
    if (!b) return;
    const p = b.closest(".my-rating");
    const btn = p.querySelector("button.rate-locked");
    p.querySelector(".rate-locked-msg").textContent = btn.dataset.msg;
    const claim = document.querySelector("#shows button.claim");
    if (claim) { claim.classList.add("pulse"); claim.focus(); setTimeout(() => claim.classList.remove("pulse"), 1600); }
    else if (!ME) go("/signin");
  });
  // Admin: Remove on Future Films cards / film pages, with an inline "Remove this film? Yes / Cancel"
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button.cand-rm, button.cand-rm-yes, button.cand-rm-no");
    if (!b || !ME || !ME.isAdmin) return;
    e.preventDefault();
    const w = b.closest(".cand-rm-wrap");
    const slug = b.dataset.slug, big = !!w.closest(".admin-cand");
    if (b.classList.contains("cand-rm")) {
      w.innerHTML = `<span class="hint">${esc(t("fs.rmQ"))}</span> <button type="button" class="btn btn-small cand-rm-yes" data-slug="${esc(slug)}">${esc(t("fs.rmYes"))}</button>
        <button type="button" class="btn btn-small btn-ghost cand-rm-no" data-slug="${esc(slug)}">${esc(t("fs.cancel"))}</button>`;
      return;
    }
    if (b.classList.contains("cand-rm-no")) { w.outerHTML = candRm(slug, big); return; }
    b.disabled = true;
    try {
      await api("POST", "/admin/candidates/set", { slug: slug, removed: true });
      FUT = null;
      if (big) { go("/future"); return; }
      const card = w.closest(".cand-card");
      document.querySelectorAll(".cand-card").forEach((c) => { if (c.querySelector(`button[data-slug="${CSS.escape(slug)}"]`) || c === card) c.remove(); });
    } catch (err) { b.disabled = false; alert(t("in.error")); }
  });
  // Admin: confirm / remove a Future Films candidate from its page
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button[data-cand-set]");
    if (!b || !ME || !ME.isAdmin) return;
    try {
      await api("POST", "/admin/candidates/set", { slug: b.dataset.slug, [b.dataset.candSet]: b.dataset.v === "1" });
      FUT = null;
      if (b.dataset.candSet === "removed") go("/future"); else render();
    } catch (err) { /* ignore */ }
  });
    // Poll votes (hub + candidates page)
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button.poll-vote");
    if (!b || !ME) return;
    const box = b.closest(".poll-box");
    box.querySelectorAll("button.poll-vote").forEach((x) => { x.disabled = true; });
    try {
      const r = await api("POST", "/me/vote", { pollId: b.dataset.poll, slug: b.dataset.slug });
      box.outerHTML = pollBox(await catalog(), r.poll, null);
    } catch (err) { render(); }
  });
  // Reviews: save / delete own, admin hide / show
  document.addEventListener("submit", async (e) => {
    const f = e.target.closest("form.review-form");
    if (!f) return;
    e.preventDefault();
    const del = e.submitter && e.submitter.dataset.del === "1";
    const msg = f.querySelector(".rv-msg");
    try {
      const r = await api("POST", "/me/review", { slug: f.dataset.slug, text: del ? "" : f.text.value });
      MYC.myReviews = r.myReviews;
      render();
    } catch (err) { msg.innerHTML = `<div class="msg err">${esc(t(err.code === "rate_first" ? "rv.rateFirst" : "rv.err"))}</div>`; }
  });
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button.rv-hide");
    if (!b || !ME || !ME.isAdmin) return;
    try { await api("POST", "/admin/reviews/hide", { sub: b.dataset.sub, slug: b.dataset.slug, hidden: b.dataset.hidden !== "1" }); loadReviews(b.dataset.slug); } catch (err) { /* ignore */ }
  });

  // Member ratings (film page + hub "Rate it"). Never a credit; individual ratings stay private.
  // Hover / focus previews in gold (the hovered star scales up), click or tap saves at once, the same value again or
  // "Clear" removes it. Keyboard: arrows preview, Enter / Space saves.
  const starVal = (b, e) => {
    const n = Number(b.dataset.n);
    if (!e || e.clientX == null || (e.type === "click" && e.detail === 0)) return n;  // keyboard: whole stars
    const r = b.getBoundingClientRect();
    return e.clientX - r.left < r.width / 2 ? n - 0.5 : n;
  };
  function paintStars(g, v, hov) {
    g.classList.toggle("previewing", hov != null);
    g.querySelectorAll(".star-b").forEach((b) => {
      const i = Number(b.dataset.n), x = hov != null ? hov : v;
      b.classList.toggle("full", x >= i);
      b.classList.toggle("half", x < i && x >= i - 0.5);
      b.classList.toggle("hot", hov != null && Math.ceil(hov) === i);
    });
  }
  document.addEventListener("pointermove", (e) => {
    const b = e.target.closest && e.target.closest(".stars-live .star-b");
    if (!b || e.pointerType === "touch") return;
    paintStars(b.parentElement, Number(b.parentElement.dataset.v), starVal(b, e));
  });
  document.addEventListener("pointerout", (e) => {
    const g = e.target.closest && e.target.closest(".stars-live");
    if (g && !(e.relatedTarget && g.contains(e.relatedTarget))) paintStars(g, Number(g.dataset.v), null);
  });
  document.addEventListener("focusin", (e) => {
    const b = e.target.closest && e.target.closest(".stars-live .star-b");
    if (b && b.matches(":focus-visible")) paintStars(b.parentElement, Number(b.parentElement.dataset.v), Number(b.dataset.n));
  });
  document.addEventListener("focusout", (e) => {
    const g = e.target.closest && e.target.closest(".stars-live");
    if (g && !(e.relatedTarget && g.contains(e.relatedTarget))) paintStars(g, Number(g.dataset.v), null);
  });
  document.addEventListener("keydown", (e) => {
    const b = e.target.closest && e.target.closest(".stars-live .star-b");
    if (!b) return;
    const n = Number(b.dataset.n);
    const to = { ArrowRight: n + 1, ArrowUp: n + 1, ArrowLeft: n - 1, ArrowDown: n - 1, Home: 1, End: 5 }[e.key];
    if (to == null) return;
    e.preventDefault();
    const nb = b.parentElement.querySelector(`.star-b[data-n="${Math.min(5, Math.max(1, to))}"]`);
    b.parentElement.querySelectorAll(".star-b").forEach((x) => { x.tabIndex = x === nb ? 0 : -1; });
    nb.focus();
    paintStars(nb.parentElement, Number(nb.parentElement.dataset.v), Number(nb.dataset.n));
  });
  const starText = (v) => "★".repeat(Math.floor(v)) + (v % 1 ? "½" : "") + "☆".repeat(5 - Math.ceil(v));
  async function saveRating(w, slug, v) {
    const g = w.querySelector(".stars-live");
    const was = Number(g.dataset.v) || 0;
    g.dataset.v = v || 0;
    paintStars(g, v || 0, null);  // fills at once (touch too), before the network
    g.classList.add("pulse");
    w.querySelectorAll("button").forEach((x) => { x.disabled = true; });
    try {
      const r = await api("POST", "/me/rating", { slug, rating: v });
      MYC = r.credits;
      ACH = r.achievements || ACH;
      loadRatings();
      if (w.closest(".nudge") && v) {  // Home prompt: confirm, then offer the one-line step
        w.innerHTML = `<span class="rate-done"><span class="rate-done-s" aria-label="${esc(t("rt.rateN", { n: v }))}">${starText(v)}</span> <span class="rate-saved">${esc(t("rt.saved"))}</span></span>`;
        setTimeout(drawNudge, 1100);
        return;
      }
      const row = w.closest(".rate-row");
      if (row && v) {  // Home "Rate it": confirm, then the film drops off the to-rate list
        row.querySelector(".rate-ctl").innerHTML = `<span class="rate-done">${esc(t("rt.youRated"))} <span class="rate-done-s" aria-label="${esc(t("rt.rateN", { n: v }))}">${starText(v)}</span> <span class="rate-saved">${esc(t("rt.saved"))}</span></span>`;
        setTimeout(() => {
          row.classList.add("rate-row-out");
          setTimeout(() => { const box = row.closest(".rate-box"); row.remove(); if (box && !box.querySelector(".rate-row")) box.remove(); }, 450);
        }, 2600);
        return;
      }
      w.innerHTML = starsInner(slug, v || 0, `<span class="rate-saved">${esc(t(v ? "rt.saved" : "rt.cleared"))}</span>`);
      const f = w.querySelector(`.star-b[tabindex="0"]`);
      if (f && document.activeElement === document.body) f.focus({ preventScroll: true });
      if (!!was !== !!v && w.closest(".my-rating")) setTimeout(() => render(), 1400);  // the review box needs a rating
    } catch (err) {
      g.dataset.v = was;
      w.innerHTML = starsInner(slug, was, `<span class="hint">${esc(t("rt.err"))}</span>`);
    }
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest("button.star-b, button.rate-x");
    if (!b || !ME) return;
    e.preventDefault();
    const w = b.closest(".rate-w");
    if (!w) return;
    if (b.classList.contains("rate-x")) return saveRating(w, w.dataset.slug, null);
    const v = starVal(b, e), cur = Number(w.querySelector(".stars-live").dataset.v) || 0;
    saveRating(w, w.dataset.slug, v === cur ? null : v);  // the same star again = remove
  });

  // "Seen elsewhere" toggle (film pages + archive cards). Not a credit.
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button.seen-tog");
    if (!b || !ME) return;
    e.preventDefault();
    b.disabled = true;
    try {
      const r = await api("POST", "/me/seen", { slug: b.dataset.slug, seen: b.dataset.on !== "1" });
      MYC = r.credits;
      ACH = r.achievements || ACH;
      if (location.pathname.startsWith("/archive")) {
        // keep scroll position and filters: just redraw this card's control (and re-apply a Seen filter)
        b.outerHTML = seenCtl(b.dataset.slug);
        const sel = document.querySelector('#af select[name="seen"]');
        if (sel && sel.value) sel.dispatchEvent(new Event("input", { bubbles: true }));
      } else render();
    } catch (err) {
      b.disabled = false;
      b.insertAdjacentHTML("afterend", ` <span class="hint">${esc(t("seen.err"))}</span>`);
    }
  });

  // ---------------- router ----------------
  function route() {
    // Old hash links (#/archive) keep working.
    if (location.hash.startsWith("#/")) history.replaceState(null, "", location.hash.slice(1));
    const parts = location.pathname.replace(/^\/+|\/+$/g, "").split("/").map(decodeURIComponent);
    const [a, b, c] = parts;
    if (!a) return ["home"];
    if (a === "film" && b === "scrooge-1951") return ["film", "the-thin-man"];  // Christmas 2026 film swapped: links in the approval emails still work
    if (a === "film" && b) return ["film", b];
    if (a === "auth" && b === "callback") return ["authCallback"];
    if (a === "recap" && /^\d{4}$/.test(b || "")) return ["recap", b, c];
    if (a === "member" && /^[0-9a-f]{12}$/.test(b || "")) return ["member", b];
    if (a === "invite" && b) return ["invite", b];
    if (a === "plusone" && b) return ["plusone", b];
    if (a === "unsubscribe") return ["unsubscribe"];
    if (a === "rate") return ["rate"];
    if (a === "newsletter" && b === "confirm") return ["nlConfirm"];
    if (a === "poster") { history.replaceState(null, "", "/join"); return ["join"]; }  // the other printed QR code (kyivcinemasociety.org/poster)
    if (a === "tag" && b && c) return ["tag", b, c];
    if (a === "candidates") { history.replaceState(null, "", "/future" + location.search); return ["future"]; }  // old URL
    if (["calendar", "archive", "tags", "profile", "admin", "signin", "signout", "future", "badges", "intermission", "privacy", "terms", "join"].includes(a)) return [a];
    if (!b && /^[a-z0-9][a-z0-9-]{3,39}$/.test(a)) return ["vanity", a];  // readable invite link, e.g. /christmas-feast-2026
    return ["home"];
  }
  const NAV_FOR = { invite: "calendar", plusone: "calendar", intermission: "calendar", film: "archive", tag: "archive", tags: "archive", recap: "profile", member: "home", badges: "profile" };  // candidate film pages highlight archive too
  function loadFailed(e, again) {
    view.innerHTML = `<div class="load-err"><p>${esc(t("err.loadNow"))}</p>
      <button type="button" class="btn" id="err-again">${esc(t("err.retry"))}</button>${ME && ME.isAdmin && e ? `<p class="hint">${esc(String(e.code || e.message || e).slice(0, 160))}</p>` : ""}</div>`;
    document.getElementById("err-again").onclick = again;
  }
  async function render() {
    const [name, ...args] = route();
    const navName = name === "member" && ME && ME.isAdmin ? "admin" : NAV_FOR[name] || name;
    document.querySelectorAll(".nav a").forEach((x) => x.classList.toggle("active", x.dataset.route === navName));
    document.querySelectorAll(".botbar a").forEach((x) => {
      const on = x.dataset.route === ({ archive: "films", future: "films" }[navName] || navName);
      x.classList.toggle("active", on); if (on) x.setAttribute("aria-current", "page"); else x.removeAttribute("aria-current");
    });
    document.body.classList.toggle("signed-in", !!auth.session());
    applyStatic();
    if (needsName()) { namePrompt(); applyStatic(); return; }  // blocking: nothing else renders until a name is saved
    const g = ++GEN;
    admSide(name);
    try { await VIEWS[name](...args); }
    catch (e) {
      if (g !== GEN) return;  // the visitor already moved on: this failure belongs to a page that is gone
      console.error("page:", name, e);
      loadFailed(e, render);
    }
    applyStatic();
    if (g === GEN) { clampNotes(); fillTickets(); }
  }
  // Club emails are part of membership (Chad 2026-12-12). Before a seat request, a +1 join, a ticket or a waiting list:
  // resolves true when they're on (or the member turns them on in this pop-up), false otherwise. Admins are never asked.
  function clubCheck() {
    if (!ME || ME.isAdmin || ME.clubEmails === "ok") return Promise.resolve(true);
    return new Promise((done) => {
      const d = document.createElement("dialog");
      d.className = "card club-dlg";
      const blocked = ME.clubEmails === "blocked";
      d.innerHTML = `<h2>${esc(t("club.gateTitle"))}</h2>
        <p>${esc(blocked ? t("club.blocked", { e: ME.email || "" }) : t("club.gateText"))}</p>
        <div class="row-actions">${blocked ? `<a class="btn" href="/profile#club" data-link>${esc(t("club.toProfile"))}</a>` : `<button type="button" class="btn club-on">${esc(t("club.gateBtn"))}</button>`}
        <button type="button" class="btn btn-ghost club-no">${esc(t("club.notNow"))}</button></div><div class="club-msg" aria-live="polite"></div>`;
      document.body.appendChild(d);
      const close = (v) => { d.close(); d.remove(); done(v); };
      d.querySelector(".club-no").onclick = () => close(false);
      d.addEventListener("cancel", (e) => { e.preventDefault(); close(false); });
      const a = d.querySelector("a[data-link]"); if (a) a.onclick = (e) => { e.preventDefault(); close(false); go("/profile#club"); };
      const on = d.querySelector(".club-on");
      if (on) on.onclick = async () => {
        on.disabled = true;
        try { ME = (await api("POST", "/me/club-emails", { on: true })).member; close(true); }
        catch (e) {
          if (e.code === "club_email_blocked") { ME.clubEmails = "blocked"; close(false); clubCheck(); return; }
          on.disabled = false; d.querySelector(".club-msg").innerHTML = `<div class="msg err">${esc(t("club.err"))}</div>`;
        }
      };
      d.showModal();
    });
  }
  // The server's gate answered (e.g. club emails turned off in another tab): refresh, show the pop-up. true = handled.
  function clubErr(err) {
    if (!err || (err.code !== "club_emails_required" && err.code !== "club_email_blocked")) return false;
    if (ME) ME.clubEmails = err.code === "club_email_blocked" ? "blocked" : "off";
    clubCheck();
    return true;
  }
  // Display name is required (Chad 2026-12-04): a signed-in member without one sees only this box until they save one.
  // Every route is blocked except sign-in / sign-out; existing nameless accounts get it on their next visit.
  const needsName = () => !!ME && !(ME.name || "").trim() && !/^\/(signin|signout|auth\/|unsubscribe|newsletter\/|rate|join|poster)/.test(location.pathname);
  function namePrompt() {
    if (!needsName()) return;
    view.innerHTML = `<form class="card name-prompt name-block" id="dnf"><h2>${esc(t("dn.title"))}</h2>
      <p class="hint">${esc(t("dn.block"))}</p>
      <label>${esc(t("prof.name"))}<input name="name" maxlength="80" required autocomplete="nickname" aria-describedby="dn-hint"></label>
      <p class="hint" id="dn-hint">${esc(t("dn.hint"))}</p>
      <p class="hint">${esc(t("club.join"))}</p>
      <div class="row-actions"><button class="btn" type="submit">${esc(t("dn.save"))}</button>
      <a class="btn btn-ghost" href="/signout" data-link>${esc(t("nav.signout"))}</a></div><div id="dnm" aria-live="polite"></div></form>`;
    const f = document.getElementById("dnf");
    f.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!f.name.value.trim()) { document.getElementById("dnm").innerHTML = `<div class="msg err">${esc(t("dn.required"))}</div>`; return; }
      const body = { name: f.name.value };
      if (ME.clubEmails !== "ok" && !ME.newsletterStatus) body.newsletter = true;  // joining = club emails (never-listed addresses only)
      try { ME = (await api("PUT", "/me", body)).member; NEW_MEMBER = false; render(); }
      catch (err) { document.getElementById("dnm").innerHTML = `<div class="msg err">${esc(t(err.code === "name_required" ? "dn.required" : "in.error"))}</div>`; }
    });
    f.name.focus();
  }
  function go(path, replace) {
    if (replace) history.replaceState(null, "", path); else history.pushState(null, "", path);
    window.scrollTo(0, 0);
    render();
  }
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-link]");
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin) return;
    e.preventDefault();
    if (url.pathname === "/signin" && !location.pathname.startsWith("/signin")) {
      // come back to this page (or the link's own ?next=) after signing in
      const next = url.searchParams.get("next") || location.pathname + location.search + location.hash;
      try { sessionStorage.setItem("kcs.next", next); } catch (err) { /* ignore */ }
      go("/signin"); return;
    }
    if (url.pathname + url.search !== location.pathname + location.search) go(url.pathname + url.search + url.hash);
    else if (url.hash) { const el = document.getElementById(url.hash.slice(1)); if (el) el.scrollIntoView(); }
  });
  window.addEventListener("popstate", render);

  document.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-lang]");
    if (!b) return;
    lang = b.dataset.lang;
    try { localStorage.setItem("kcs.lang", lang); } catch (x) { /* ignore */ }
    render();
  });

  (async function boot() {
    view.innerHTML = `<p class="hint">${esc(t("loading"))}</p>`;
    for (let n = 0; ; n++) {
      try { await loadConfig(); break; }
      catch (e) { if (n >= 2) { loadFailed(null, () => location.reload()); return; } await wait(n ? 1500 : 400); }
    }
    await Promise.all([loadMe(), loadRatings()]);
    render();
  })();
})();
