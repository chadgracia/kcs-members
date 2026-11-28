/* KCS Members - single-page app (no build step). */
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
      "arc.title": "Archive",
      "arc.lead": "Every film the society has screened.",
      "arc.empty": "The archive is being assembled", "arc.emptyHint": "Past screenings will appear here.",
      "prof.title": "Your profile",
      "prof.lead": "Your name, contact and attendance.",
      "prof.signedOut": "Sign in to see your profile and badge.",
      "prof.name": "Name", "prof.email": "Email", "prof.telegram": "Telegram (optional)",
      "prof.since": "Member since", "prof.save": "Save", "prof.saved": "Saved.",
      "prof.badTelegram": "Telegram handle: 5–32 letters, digits or underscores.",
      "prof.attended": "Screenings attended", "prof.attendedSoon": "Attendance and badges arrive in the next update.",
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
      "arc.title": "Архів",
      "arc.lead": "Усі фільми, які показувало товариство.",
      "arc.empty": "Архів наповнюється", "arc.emptyHint": "Минулі покази з’являться тут.",
      "prof.title": "Ваш профіль",
      "prof.lead": "Ваше ім’я, контакти та відвідування.",
      "prof.signedOut": "Увійдіть, щоб побачити свій профіль і значок.",
      "prof.name": "Ім’я", "prof.email": "Email", "prof.telegram": "Telegram (необов’язково)",
      "prof.since": "Учасник з", "prof.save": "Зберегти", "prof.saved": "Збережено.",
      "prof.badTelegram": "Нік у Telegram: 5–32 латинські літери, цифри або підкреслення.",
      "prof.attended": "Відвідані покази", "prof.attendedSoon": "Відвідування та значки з’являться в наступному оновленні.",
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
  const fmtDate = (iso) => { try { return new Date(iso).toLocaleDateString(lang === "uk" ? "uk-UA" : "en-GB", { year: "numeric", month: "long", day: "numeric" }); } catch (e) { return iso; } };

  function applyStatic() {
    document.documentElement.lang = lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    document.querySelectorAll("[data-lang]").forEach((b) => b.classList.toggle("on", b.dataset.lang === lang));
    const link = document.getElementById("signin-link");
    if (auth.session()) { link.textContent = t("nav.signout"); link.href = "#/signout"; }
    else { link.textContent = t("nav.signin"); link.href = "#/signin"; }
  }

  // ---------------- config ----------------
  let CFG = null;
  async function loadConfig() {
    const r = await fetch("config.json", { cache: "no-store" });
    CFG = await r.json();
    if (CFG.build) document.getElementById("build").textContent = CFG.build;
  }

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
      write({
        email: email,
        idToken: res.IdToken,
        refreshToken: res.RefreshToken || prevRefresh,
        exp: jwtExp(res.IdToken),
      });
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

  // ---------------- views ----------------
  const view = document.getElementById("view");
  const header = (title, lead) => `<h1>${esc(t(title))}</h1><p class="lead">${esc(t(lead))}</p>`;
  const empty = (a, b) => `<div class="empty"><strong>${esc(t(a))}</strong>${esc(t(b))}</div>`;

  const VIEWS = {
    calendar() { view.innerHTML = header("cal.title", "cal.lead") + empty("cal.empty", "cal.emptyHint"); },
    archive() { view.innerHTML = header("arc.title", "arc.lead") + empty("arc.empty", "arc.emptyHint"); },

    profile() {
      if (!auth.session() || !ME) {
        view.innerHTML = header("prof.title", "prof.lead") + `<div class="card"><p>${esc(t("prof.signedOut"))}</p><a class="btn" href="#/signin">${esc(t("nav.signin"))}</a></div>`;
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
      if (!ME || !ME.isAdmin) { view.innerHTML = header("adm.title", "adm.lead") + `<div class="card">${esc(t("adm.denied"))}</div>`; return; }
      view.innerHTML = header("adm.title", "adm.lead") + empty("adm.title", "adm.soon");
    },

    signin() {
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
          location.hash = "#/profile";
        } catch (e) {
          document.getElementById("cf-msg").innerHTML = `<div class="msg err">${esc(t(errKey(e)))}</div>`;
          if (e.type === "NotAuthorizedException" || e.type === "ExpiredCodeException") { auth.reset(); }
          btn.disabled = false;
        }
      });
    },

    async signout() { await auth.signOut(); ME = null; document.getElementById("nav-admin").hidden = true; location.hash = "#/"; },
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

  const ROUTES = { "": "calendar", archive: "archive", profile: "profile", admin: "admin", signin: "signin", signout: "signout" };
  async function render() {
    const name = ROUTES[(location.hash.replace(/^#\/?/, "").split(/[/?]/)[0])] || "calendar";
    document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("active", a.dataset.route === name));
    applyStatic();
    try { await VIEWS[name](); } catch (e) { view.innerHTML = `<div class="msg err">${esc(t("err.load"))}</div>`; }
    applyStatic();
  }

  document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", () => {
    lang = b.dataset.lang;
    try { localStorage.setItem("kcs.lang", lang); } catch (e) { /* ignore */ }
    render();
  }));
  window.addEventListener("hashchange", render);

  (async function boot() {
    view.innerHTML = `<p class="hint">${esc(t("loading"))}</p>`;
    try { await loadConfig(); } catch (e) { view.innerHTML = `<div class="msg err">${esc(t("err.load"))}</div>`; return; }
    await loadMe();
    render();
  })();
})();
