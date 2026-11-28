/* KCS Members - single-page app (no build step). Path routes; CloudFront serves index.html for app paths. */
(function () {
  "use strict";

  // ---------------- i18n ----------------
  const STR = {
    en: {
      brand: "Kyiv Cinema Society",
      "nav.calendar": "Calendar", "nav.archive": "Archive", "nav.profile": "Profile", "nav.admin": "Admin",
      "nav.signin": "Sign in", "nav.signout": "Sign out",
      "footer.main": "kyivcinemasociety.org",
      "cal.title": "Upcoming screenings",
      "cal.lead": "Reserve your seat on the main site. Attendance counts toward your member badge.",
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
      "prof.name": "Name", "prof.email": "Email", "prof.telegram": "Telegram (optional)",
      "prof.since": "Member since", "prof.save": "Save", "prof.saved": "Saved.",
      "prof.badTelegram": "Telegram handle: 5–32 letters, digits or underscores.",
      "prof.attended": "Screenings attended", "prof.attendedSoon": "Attendance and badges arrive in a later update.",
      "adm.title": "Admin", "adm.lead": "Screenings, ticket imports and member credits.",
      "adm.denied": "This page is for KCS admins.",
      "adm.soon": "Admin tools arrive in the next update.",
      "in.title": "Sign in", "in.lead": "No password. We'll email you a one-time code.",
      "in.email": "Email", "in.send": "Email me a code", "in.code": "Code from the email",
      "in.codeSent": "We sent a code to {email}. It's valid for a few minutes.",
      "in.verify": "Sign in", "in.other": "Use a different email",
      "in.badCode": "That code didn't work. Check it, or request a new one.",
      "in.expired": "That code has expired. Request a new one.",
      "in.tooMany": "Too many attempts. Wait a few minutes and try again.",
      "in.notReady": "Email sign-in is being set up and will be available shortly.",
      "in.badEmail": "Enter a valid email address.",
      "in.error": "Something went wrong. Please try again.",
      "loading": "Loading…", "err.load": "Couldn't load this page. Please refresh.",
    },
    uk: {
      brand: "Kyiv Cinema Society",
      "nav.calendar": "Календар", "nav.archive": "Архів", "nav.profile": "Профіль", "nav.admin": "Адмін",
      "nav.signin": "Увійти", "nav.signout": "Вийти",
      "footer.main": "kyivcinemasociety.org",
      "cal.title": "Найближчі покази",
      "cal.lead": "Бронюйте місце на основному сайті. Відвідування зараховуються до вашого значка учасника.",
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
      "prof.name": "Ім’я", "prof.email": "Email", "prof.telegram": "Telegram (необов’язково)",
      "prof.since": "Учасник з", "prof.save": "Зберегти", "prof.saved": "Збережено.",
      "prof.badTelegram": "Нік у Telegram: 5–32 латинські літери, цифри або підкреслення.",
      "prof.attended": "Відвідані покази", "prof.attendedSoon": "Відвідування та значки з’являться в одному з наступних оновлень.",
      "adm.title": "Адмін", "adm.lead": "Покази, імпорт квитків і зарахування учасникам.",
      "adm.denied": "Ця сторінка для адміністраторів KCS.",
      "adm.soon": "Інструменти адміністратора з’являться в наступному оновленні.",
      "in.title": "Вхід", "in.lead": "Без пароля. Ми надішлемо одноразовий код на вашу пошту.",
      "in.email": "Email", "in.send": "Надіслати код", "in.code": "Код із листа",
      "in.codeSent": "Ми надіслали код на {email}. Він дійсний кілька хвилин.",
      "in.verify": "Увійти", "in.other": "Інша адреса",
      "in.badCode": "Код не підійшов. Перевірте його або запросіть новий.",
      "in.expired": "Термін дії коду минув. Запросіть новий.",
      "in.tooMany": "Забагато спроб. Зачекайте кілька хвилин і спробуйте ще раз.",
      "in.notReady": "Вхід через email налаштовується і незабаром запрацює.",
      "in.badEmail": "Введіть дійсну адресу email.",
      "in.error": "Щось пішло не так. Спробуйте ще раз.",
      "loading": "Завантаження…", "err.load": "Не вдалося завантажити сторінку. Оновіть її.",
    },
  };
  let lang = "en";
  try { lang = localStorage.getItem("kcs.lang") === "uk" ? "uk" : "en"; } catch (e) { /* ignore */ }
  const t = (k, vars) => {
    let s = (STR[lang] && STR[lang][k]) || STR.en[k] || k;
    if (vars) for (const v in vars) s = s.replace("{" + v + "}", vars[v]);
    return s;
  };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const locale = () => (lang === "uk" ? "uk-UA" : "en-GB");
  const asDate = (ymd) => new Date(ymd + "T12:00:00Z");
  const fmtDay = (ymd, opts) => { try { return asDate(ymd).toLocaleDateString(locale(), Object.assign({ timeZone: "UTC" }, opts)); } catch (e) { return ymd; } };
  const fmtLong = (ymd) => fmtDay(ymd, { weekday: "long", year: "numeric", month: "long", day: "numeric" });
  const fmtShort = (ymd) => fmtDay(ymd, { year: "numeric", month: "short", day: "numeric" });
  const fmtDate = (iso) => { try { return new Date(iso).toLocaleDateString(locale(), { year: "numeric", month: "long", day: "numeric" }); } catch (e) { return iso; } };
  const fmtNum = (n) => Number(n).toLocaleString(locale());
  const todayKyiv = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Kyiv" }).format(new Date());

  function applyStatic() {
    document.documentElement.lang = lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    document.querySelectorAll("[data-lang]").forEach((b) => b.classList.toggle("on", b.dataset.lang === lang));
    const link = document.getElementById("signin-link");
    if (auth.session()) { link.textContent = t("nav.signout"); link.href = "/signout"; }
    else { link.textContent = t("nav.signin"); link.href = "/signin"; }
  }

  // ---------------- config + catalog ----------------
  let CFG = null;
  async function loadConfig() {
    const r = await fetch("/config.json", { cache: "no-store" });
    CFG = await r.json();
    if (CFG.build) document.getElementById("build").textContent = CFG.build;
  }

  let CAT = null;
  async function catalog() {
    if (CAT) return CAT;
    const r = await fetch("/catalog.json", { cache: "no-cache" });
    if (!r.ok) throw new Error("catalog " + r.status);
    const c = await r.json();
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
    const KEY = "kcs.auth";
    let mem = null;
    const read = () => { if (mem) return mem; try { mem = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { mem = null; } return mem; };
    const write = (v) => { mem = v; try { v ? localStorage.setItem(KEY, JSON.stringify(v)) : localStorage.removeItem(KEY); } catch (e) { /* ignore */ } };

    async function call(target, body) {
      const r = await fetch("https://cognito-idp." + CFG.region + ".amazonaws.com/", {
        method: "POST",
        headers: { "Content-Type": "application/x-amz-json-1.1", "X-Amz-Target": "AWSCognitoIdentityProviderService." + target },
        body: JSON.stringify(body),
      });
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
    function store(res, email, prevRefresh) {
      write({ email: email, idToken: res.IdToken, refreshToken: res.RefreshToken || prevRefresh, exp: jwtExp(res.IdToken) });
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

    async function idToken() {
      const s = read();
      if (!s) return null;
      if (s.exp - 120 > Date.now() / 1000) return s.idToken;
      try {
        const r = await call("InitiateAuth", { ClientId: CFG.clientId, AuthFlow: "REFRESH_TOKEN_AUTH", AuthParameters: { REFRESH_TOKEN: s.refreshToken } });
        store(r.AuthenticationResult, s.email, s.refreshToken);
        return read().idToken;
      } catch (e) {
        if (e.type === "NotAuthorizedException") write(null);
        return null;
      }
    }

    async function signOut() {
      const s = read();
      write(null);
      if (s && s.refreshToken) {
        try { await call("RevokeToken", { ClientId: CFG.clientId, Token: s.refreshToken }); } catch (e) { /* ignore */ }
      }
    }

    return { start, verify, idToken, signOut, session: read, pending: () => pending, reset: () => { pending = null; } };
  })();

  // ---------------- API ----------------
  async function api(method, path, body) {
    const headers = { "content-type": "application/json" };
    const tok = await auth.idToken();
    if (tok) headers.authorization = "Bearer " + tok;
    const r = await fetch(CFG.apiUrl + path, { method: method, headers: headers, body: body ? JSON.stringify(body) : undefined });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(data.error || "http_" + r.status); e.status = r.status; e.code = data.error; throw e; }
    return data;
  }

  let ME = null;
  async function loadMe() {
    ME = null;
    if (!auth.session()) return null;
    try { ME = (await api("GET", "/me")).member; } catch (e) { if (e.status === 401) await auth.signOut(); }
    document.getElementById("nav-admin").hidden = !(ME && ME.isAdmin);
    return ME;
  }

  // ---------------- shared view bits ----------------
  const view = document.getElementById("view");
  const header = (title, lead) => `<h1>${esc(t(title))}</h1><p class="lead">${esc(t(lead))}</p>`;
  const empty = (a, b) => `<div class="empty"><strong>${esc(t(a))}</strong>${esc(t(b))}</div>`;
  const setTitle = (s) => { document.title = s ? s + " · KCS Members" : "KCS Members"; };

  function poster(f, cls) {
    return f.poster
      ? `<img class="${cls || "poster"}" src="${esc(f.poster)}" alt="" loading="lazy" decoding="async">`
      : `<div class="${cls || "poster"} poster-blank"><span>${esc(f.title)}</span></div>`;
  }

  function card(c, f, dateLabel, extra) {
    return `<a class="card-film" href="/film/${encodeURIComponent(f.slug)}" data-link>
      ${poster(f)}
      <span class="cf-title">${esc(f.title)}</span>
      <span class="cf-meta">${esc(f.year || "")}${dateLabel ? " · " + esc(dateLabel) : ""}${extra ? " · " + esc(extra) : ""}</span>
    </a>`;
  }

  function grid(c, slugs, today) {
    return `<div class="film-grid">${slugs.map((s) => {
      const f = c.films[s];
      const past = (c.byFilm[s] || []).filter((x) => x.date < today);
      const d = lastDate(c, s, today) || lastDate(c, s);
      const extra = past.length > 1 ? t("arc.screenedTimes", { n: past.length }) : "";
      return card(c, f, d ? fmtShort(d) : "", extra);
    }).join("")}</div>`;
  }

  // ---------------- views ----------------
  const VIEWS = {
    async calendar() {
      setTitle(t("nav.calendar"));
      const c = await catalog();
      const today = todayKyiv();
      const up = c.screenings.filter((s) => s.date >= today);
      if (!up.length) { view.innerHTML = header("cal.title", "cal.lead") + empty("cal.empty", "cal.emptyHint"); return; }
      view.innerHTML = header("cal.title", "cal.lead") + `<div class="cal-list">${up.map((s) => {
        const f = c.films[s.slug] || { slug: s.slug, title: s.title };
        return `<article class="cal-item">
          <a href="/film/${encodeURIComponent(s.slug)}" data-link class="cal-poster">${poster(f)}</a>
          <div class="cal-body">
            <p class="cal-date">${esc(fmtLong(s.date))}</p>
            <h2><a href="/film/${encodeURIComponent(s.slug)}" data-link>${esc(s.title)}</a></h2>
            <p class="hint">${esc([f.year, ((f.crew || {}).director || []).map((d) => d.n).join(", ")].filter(Boolean).join(" · "))}</p>
            ${s.note && s.note !== "Upcoming" ? `<p class="cal-note">${esc(s.note)}</p>` : ""}
            <div class="cal-actions">
              <a class="btn" href="${esc(s.reserveUrl || c.defaultReserveUrl)}" target="_blank" rel="noopener">${esc(t("cal.reserve"))}</a>
              <a class="btn btn-ghost" href="/film/${encodeURIComponent(s.slug)}" data-link>${esc(t("cal.details"))}</a>
            </div>
          </div>
        </article>`;
      }).join("")}</div>`;
    },

    async archive() {
      setTitle(t("nav.archive"));
      const c = await catalog();
      const today = todayKyiv();
      const pastSlugs = [];
      c.screenings.filter((s) => s.date < today).forEach((s) => { if (!pastSlugs.includes(s.slug)) pastSlugs.push(s.slug); });
      pastSlugs.sort((a, b) => lastDate(c, b, today).localeCompare(lastDate(c, a, today)));

      const q = new URLSearchParams(location.search);
      const st = { q: q.get("q") || "", year: q.get("year") || "", genre: q.get("genre") || "", country: q.get("country") || "", decade: q.get("decade") || "" };
      const years = [...new Set(c.screenings.filter((s) => s.date < today).map((s) => s.date.slice(0, 4)))].sort().reverse();
      const opts = (type) => {
        const m = {};
        pastSlugs.forEach((s) => filmTags(c.films[s]).filter((x) => x.type === type).forEach((x) => { m[x.s] = x.n; }));
        return Object.entries(m).sort((a, b) => a[1].localeCompare(b[1]));
      };
      const sel = (name, label, items) => `<label class="filter">${esc(t(label))}<select name="${name}">
        <option value="">${esc(t("arc.any"))}</option>${items.map(([v, n]) => `<option value="${esc(v)}"${st[name] === v ? " selected" : ""}>${esc(n)}</option>`).join("")}</select></label>`;

      view.innerHTML = header("arc.title", "arc.lead") + `
        <form class="filters" id="af" role="search">
          <label class="filter filter-search">${esc(t("arc.search"))}<input type="search" name="q" value="${esc(st.q)}" autocomplete="off"></label>
          ${sel("year", "arc.yearScreened", years.map((y) => [y, y]))}
          ${sel("genre", "arc.genre", opts("genre"))}
          ${sel("country", "arc.country", opts("country"))}
          ${sel("decade", "arc.decade", opts("decade"))}
          <button class="btn btn-ghost btn-small" type="reset">${esc(t("arc.clear"))}</button>
        </form>
        <p class="hint arc-count" id="ac"></p>
        <div id="ag"></div>
        <p class="arc-browse"><a href="/tags" data-link>${esc(t("arc.browse"))}</a></p>`;

      const form = document.getElementById("af");
      const norm = (s) => String(s || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();
      function apply() {
        const needle = norm(st.q.trim());
        const list = pastSlugs.filter((s) => {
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
      if (!f) { setTitle(t("film.notFound")); view.innerHTML = `<p><a href="/archive" data-link>${esc(t("film.back"))}</a></p>` + empty("film.notFound", ""); return; }
      setTitle(f.title);
      const today = todayKyiv();
      const shows = c.byFilm[slug] || [];
      const crew = f.crew || {};
      const row = (label, items, type) => items && items.length ? `<dt>${esc(t(label))}</dt><dd>${items.map((x) => tagLink(type, x)).join(" ")}</dd>` : "";
      view.innerHTML = `
        <p><a href="/archive" data-link class="back">${esc(t("film.back"))}</a></p>
        <article class="film">
          <div class="film-poster">${poster(f, "poster poster-lg")}</div>
          <div class="film-main">
            <div class="badges">${[...new Set(shows.map((s) => s.series))].map((s) => `<span class="badge">${esc(s)}</span>`).join("")}</div>
            <h1>${esc(f.title)} ${f.year ? `<span class="film-year">${esc(f.year)}</span>` : ""}</h1>
            ${(crew.director || []).length ? `<p class="film-by">${crew.director.map((d) => tagLink("director", d)).join(", ")}</p>` : ""}
            ${f.rating ? `<p class="rating"><a href="${esc(f.letterboxdUrl)}" target="_blank" rel="noopener" title="${esc(t("film.rating"))}">★ ${esc(Number(f.rating).toFixed(2))} / 5</a>${f.ratingCount ? ` <span class="hint">(${esc(t("film.ratings", { n: fmtNum(f.ratingCount) }))})</span>` : ""}</p>` : ""}
            ${f.tagline ? `<p class="tagline">${esc(f.tagline)}</p>` : ""}
            ${f.synopsis ? `<p class="synopsis">${esc(f.synopsis)}</p>` : ""}
            <dl class="kv facts">
              ${f.runtime ? `<dt>${esc(t("film.length"))}</dt><dd>${esc(t("film.runtime", { n: f.runtime }))}</dd>` : ""}
              ${row("film.countries", f.countries, "country")}
              ${row("film.languages", f.languages, "language")}
              ${row("film.genres", f.genres, "genre")}
              ${f.decade ? `<dt>${esc(t("film.decade"))}</dt><dd>${tagLink("decade", { s: f.decade, n: f.decade })}</dd>` : ""}
            </dl>
            <h2>${esc(t("film.screened"))}</h2>
            <ul class="shows">${shows.map((s) => `<li>
              <span class="show-date">${esc(fmtLong(s.date))}</span>
              ${s.note && s.note !== "Upcoming" ? `<span class="hint"> — ${esc(s.note)}</span>` : ""}
              ${s.date >= today ? ` <span class="badge badge-up">${esc(t("film.upcoming"))}</span> <a class="btn btn-small" href="${esc(s.reserveUrl || c.defaultReserveUrl)}" target="_blank" rel="noopener">${esc(t("cal.reserve"))}</a>` : ""}
            </li>`).join("")}</ul>
            ${CREW_ROLES.some((r) => (crew[r] || []).length) ? `<h2>${esc(t("film.crew"))}</h2><dl class="kv">${CREW_ROLES.map((r) => (crew[r] || []).length ? `<dt>${esc(t("role." + r))}</dt><dd>${crew[r].map((p) => tagLink(r, p)).join(", ")}</dd>` : "").join("")}</dl>` : ""}
            ${(f.cast || []).length ? `<h2>${esc(t("film.cast"))}</h2><ul class="cast">${f.cast.slice(0, 8).map((p) => `<li>${tagLink("actor", p)}${p.c ? ` <span class="hint">${esc(p.c)}</span>` : ""}</li>`).join("")}</ul>` : ""}
          </div>
        </article>`;
    },

    async tag(type, slug) {
      const c = await catalog();
      const e = c.tags[type + "/" + slug];
      const today = todayKyiv();
      if (!e) { setTitle(t("tag.notFound")); view.innerHTML = `<p><a href="/tags" data-link class="back">← ${esc(t("tags.title"))}</a></p>` + empty("tag.notFound", ""); return; }
      setTitle(e.n);
      const slugs = [...e.films].sort((a, b) => lastDate(c, b).localeCompare(lastDate(c, a)));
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

    profile() {
      setTitle(t("nav.profile"));
      if (!auth.session() || !ME) {
        view.innerHTML = header("prof.title", "prof.lead") + `<div class="card"><p>${esc(t("prof.signedOut"))}</p><a class="btn" href="/signin" data-link>${esc(t("nav.signin"))}</a></div>`;
        return;
      }
      view.innerHTML = header("prof.title", "prof.lead") + `
        <div class="card">
          <form class="stack" id="pf">
            <label>${esc(t("prof.name"))}<input name="name" maxlength="80" autocomplete="name" value="${esc(ME.name)}"></label>
            <label>${esc(t("prof.telegram"))}<input name="telegram" maxlength="33" placeholder="@username" value="${esc(ME.telegram)}"></label>
            <dl class="kv"><dt>${esc(t("prof.email"))}</dt><dd>${esc(ME.email)}</dd>
            <dt>${esc(t("prof.since"))}</dt><dd>${esc(fmtDate(ME.createdAt))}</dd></dl>
            <div id="pf-msg" aria-live="polite"></div>
            <div><button class="btn" type="submit">${esc(t("prof.save"))}</button></div>
          </form>
        </div>
        <h2>${esc(t("prof.attended"))}</h2>
        ${empty("prof.attended", "prof.attendedSoon")}`;
      const f = document.getElementById("pf");
      f.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const msg = document.getElementById("pf-msg");
        const btn = f.querySelector("button"); btn.disabled = true;
        try {
          ME = (await api("PUT", "/me", { name: f.name.value, telegram: f.telegram.value })).member;
          msg.innerHTML = `<div class="msg ok">${esc(t("prof.saved"))}</div>`;
        } catch (e) {
          msg.innerHTML = `<div class="msg err">${esc(t(e.code === "bad_telegram" ? "prof.badTelegram" : "in.error"))}</div>`;
        } finally { btn.disabled = false; }
      });
    },

    admin() {
      setTitle(t("nav.admin"));
      if (!ME || !ME.isAdmin) { view.innerHTML = header("adm.title", "adm.lead") + `<div class="card">${esc(t("adm.denied"))}</div>`; return; }
      view.innerHTML = header("adm.title", "adm.lead") + empty("adm.title", "adm.soon");
    },

    signin() {
      setTitle(t("in.title"));
      const p = auth.pending();
      if (!p) {
        view.innerHTML = header("in.title", "in.lead") + `
          <div class="card"><form class="stack" id="sf" novalidate>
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
          go("/profile");
        } catch (e) {
          document.getElementById("cf-msg").innerHTML = `<div class="msg err">${esc(t(errKey(e)))}</div>`;
          if (e.type === "NotAuthorizedException" || e.type === "ExpiredCodeException") { auth.reset(); }
          btn.disabled = false;
        }
      });
    },

    async signout() { await auth.signOut(); ME = null; document.getElementById("nav-admin").hidden = true; go("/", true); },
  };

  function errKey(e) {
    switch (e.type) {
      case "CodeMismatchException": return "in.badCode";
      case "ExpiredCodeException": case "NotAuthorizedException": return "in.expired";
      case "LimitExceededException": case "TooManyRequestsException": case "TooManyFailedAttemptsException": return "in.tooMany";
      case "InvalidParameterException": case "InvalidEmailRoleAccessPolicyException": return CFG.emailReady ? "in.error" : "in.notReady";
      default: return "in.error";
    }
  }

  // ---------------- router ----------------
  function route() {
    // Old hash links (#/archive) keep working.
    if (location.hash.startsWith("#/")) history.replaceState(null, "", location.hash.slice(1));
    const parts = location.pathname.replace(/^\/+|\/+$/g, "").split("/").map(decodeURIComponent);
    const [a, b, c] = parts;
    if (!a) return ["calendar"];
    if (a === "film" && b) return ["film", b];
    if (a === "tag" && b && c) return ["tag", b, c];
    if (["archive", "tags", "profile", "admin", "signin", "signout"].includes(a)) return [a];
    return ["calendar"];
  }
  const NAV_FOR = { film: "archive", tag: "archive", tags: "archive" };
  async function render() {
    const [name, ...args] = route();
    const navName = NAV_FOR[name] || name;
    document.querySelectorAll(".nav a").forEach((x) => x.classList.toggle("active", x.dataset.route === navName));
    applyStatic();
    try { await VIEWS[name](...args); } catch (e) { view.innerHTML = `<div class="msg err">${esc(t("err.load"))}</div>`; }
    applyStatic();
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
    if (url.pathname + url.search !== location.pathname + location.search) go(url.pathname + url.search);
  });
  window.addEventListener("popstate", render);

  document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", () => {
    lang = b.dataset.lang;
    try { localStorage.setItem("kcs.lang", lang); } catch (e) { /* ignore */ }
    render();
  }));

  (async function boot() {
    view.innerHTML = `<p class="hint">${esc(t("loading"))}</p>`;
    try { await loadConfig(); } catch (e) { view.innerHTML = `<div class="msg err">${esc(t("err.load"))}</div>`; return; }
    await loadMe();
    render();
  })();
})();
