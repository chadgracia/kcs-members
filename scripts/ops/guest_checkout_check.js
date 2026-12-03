// Live check (ops-ticket-check.yml, guest_slug): signed out, the film page shows the guest ticket box; Buy (1 ticket) goes
// to Stripe Checkout (the session is left unpaid: its 1-seat hold is released by the waiting-list tick after 15 min).
// Prints seats left before / after. No card is entered, nothing is charged.
const { chromium } = require('playwright');
(async () => {
  const site = 'https://members.kyivcinemasociety.org', slug = process.env.SLUG;
  const cfg = await (await fetch(site + '/config.json')).json();
  const left = async () => {
    const t = await (await fetch(cfg.apiUrl + '/public/tickets')).json();
    const sid = Object.keys(t.tickets).find((k) => k.endsWith('_' + slug));
    return sid ? t.tickets[sid].left : 'not on sale';
  };
  console.log('seats left before:', await left());
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto(`${site}/film/${slug}`, { waitUntil: 'networkidle' });
  await p.waitForTimeout(1500);
  const box = await p.$('#tickets');
  console.log('ticket box (signed out):', box ? JSON.stringify((await box.innerText()).slice(0, 400)) : 'none');
  const btn = await p.$('#tickets button[type=submit]');
  if (!btn) { console.log('no Buy button'); await b.close(); return; }
  await Promise.all([p.waitForURL(/checkout\.stripe\.com/, { timeout: 30000 }).catch(() => null), btn.click()]);
  console.log('after Buy: host =', new URL(p.url()).host);
  const email = await p.waitForSelector('input[type=email], input#email, input[name=email]', { timeout: 20000 }).catch(() => null);
  console.log('Stripe asks for email:', !!email);
  console.log('seats left after (1 held):', await left());
  await b.close();
})();
