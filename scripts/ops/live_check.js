// Signed-out live check of the ticket buy flow at phone width (390 px). Public page text only; no sign-in, no purchase.
// Workflow: ops-live-check.yml (screenshots in the "shots" artifact).
const { chromium, devices } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ ...devices['iPhone 13'] });
  const p = await ctx.newPage();
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  const S = 'https://members.kyivcinemasociety.org';
  const film = process.env.FILM || 'metropolis';
  await p.goto(S + '/film/' + film, { waitUntil: 'networkidle' }); await p.waitForTimeout(2000);
  const box = p.locator('#tickets');
  console.log('ticket box present:', await box.count());
  if (await box.count()) {
    await box.scrollIntoViewIfNeeded();
    console.log('ticket box text:', (await box.innerText()).replace(/\s+/g, ' ').slice(0, 400));
    console.log('google button:', await p.locator('#tickets .btn-google').count(), 'width', await p.locator('#tickets .btn-google').first().evaluate(e => Math.round(e.getBoundingClientRect().width)).catch(() => '-'));
    console.log('email code link:', await p.locator('#tickets a.tk-email, #tickets a[href^="/signin"]').evaluateAll(a => a.map(x => x.getAttribute('href'))));
    console.log('step-1 form shown signed out (must be 0):', await p.locator('#tickets .tk-step1').count());
    await box.screenshot({ path: 'shots/ticketbox.png' });
  }
  console.log('horizontal overflow px:', await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth));
  await p.screenshot({ path: 'shots/film-phone.png', fullPage: true });
  const link = p.locator('#tickets a[href^="/signin"]').first();
  if (await link.count()) {
    await link.click(); await p.waitForTimeout(2500);
    console.log('after email link url:', p.url().replace(S, ''));
    console.log('signin page text:', (await p.locator('main, #view').first().innerText()).replace(/\s+/g, ' ').slice(0, 300));
    const em = p.locator('input[type=email]').first();
    if (await em.count()) {
      await em.fill('someone@gmail.con'); await em.blur(); await p.waitForTimeout(300);
      const f = p.locator('form').filter({ has: em }).first();
      await f.locator('button[type=submit], button').first().click(); await p.waitForTimeout(800);
      console.log('typo hint:', (await p.locator('.tk-typo-msg').allInnerTexts()).join(' | ').replace(/\s+/g, ' ').slice(0, 200) || '(none found)');
      await p.screenshot({ path: 'shots/signin-typo.png', fullPage: true });
    }
    console.log('signin overflow px:', await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth));
  }
  const r = await p.evaluate(async () => { const c = await (await fetch('/config.json')).json(); const x = await fetch(c.apiUrl.replace(/\/$/, '') + '/public/tickets/checkout', { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{"screeningId":"x","qty":1}' }); return x.status + ' ' + (await x.text()).slice(0, 80); });
  console.log('public checkout:', r);
  console.log('page errors:', errs);
  await b.close();
})();
