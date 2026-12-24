// Signed-in /recap/2026 in a real browser (session in localStorage): reports the visible controls, clicks Share (Linux
// Chromium has no Web Share, so this exercises the copy-link fallback) and reads the admin recap-email help text.
// Opens the share link signed out too. Never clicks the recap email buttons. Prints no addresses or tokens.
const { chromium } = require('playwright');
const fs = require('fs');
const redact = (s) => String(s).replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '<email>').replace(/\/recap\/2026\/[\w-]+/g, '/recap/2026/<token>');
(async () => {
  const sess = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const site = process.argv[3];
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1200, height: 900 } });
  await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: site });
  await ctx.addInitScript((s) => { localStorage.setItem('kcs.auth', JSON.stringify(s)); localStorage.setItem('kcs.nameAsked', '1'); }, sess);
  const p = await ctx.newPage();
  const errors = [];
  p.on('console', (m) => { if (m.type() === 'error') errors.push(redact(m.text()).slice(0, 200)); });
  await p.goto(site + '/', { waitUntil: 'networkidle' });
  await p.waitForTimeout(1500);
  const card = await p.locator('.recap-card').innerText().catch(() => '(no card)');
  const cardHref = await p.locator('.recap-card a').getAttribute('href').catch(() => '');
  const pos = await p.evaluate(() => { const c = document.querySelector('.recap-card'); const t = document.querySelector('.hub-top'); return c && t ? (c.compareDocumentPosition(t) & Node.DOCUMENT_POSITION_FOLLOWING ? 'above the badge/next-screening boxes' : 'below') : 'n/a'; });
  console.log('HOME card:', JSON.stringify(card.replace(/\s+/g, ' ')), '| link:', cardHref, '|', pos);
  await p.goto(site + '/profile?s=films', { waitUntil: 'networkidle' });
  await p.waitForTimeout(1500);
  const links = await p.locator('.recap-links a').evaluateAll((as) => as.map((a) => a.textContent.trim() + ' -> ' + a.getAttribute('href'))).catch(() => []);
  console.log('PROFILE recap links:', JSON.stringify(links));
  await p.evaluate(() => { try { localStorage.setItem('kcs.lang', 'uk'); } catch (e) {} });
  await p.goto(site + '/', { waitUntil: 'networkidle' });
  await p.waitForTimeout(1200);
  console.log('HOME card (UK):', JSON.stringify((await p.locator('.recap-card').innerText().catch(() => '(no card)')).replace(/\s+/g, ' ')));
  await p.evaluate(() => { try { localStorage.setItem('kcs.lang', 'en'); } catch (e) {} });
  await p.goto(site + '/recap/2026', { waitUntil: 'networkidle' });
  await p.waitForSelector('.recap', { timeout: 20000 });
  await p.waitForTimeout(1500);
  const vis = async (sel) => (await p.locator(sel).count()) > 0 && (await p.locator(sel).first().isVisible());
  console.log('RECAP: "Make this recap public" checkbox present:', (await p.locator('#rc-pub').count()) > 0,
    '| any text "Make this recap public":', (await p.content()).includes('Make this recap public'));
  console.log('RECAP: Share button visible:', await vis('#rc-share'), '| Stories visible:', await vis('#rc-story'), '| 1080x1350 visible:', await vis('#rc-img'));
  const row = await p.evaluate(() => { const s = document.getElementById('rc-share'); return s ? [...s.parentElement.querySelectorAll('button')].map((x) => x.textContent.trim()) : []; });
  console.log('RECAP: buttons in the Share row:', JSON.stringify(row));
  const link = await p.evaluate(() => { const a = document.querySelector('.recap-link a'); return a ? a.href : ''; });
  console.log('RECAP: share link shown:', !!link);
  await p.click('#rc-share');
  await p.waitForTimeout(800);
  console.log('RECAP: after Share click:', JSON.stringify(await p.locator('#rc-msg').innerText()));
  const clip = await p.evaluate(() => navigator.clipboard.readText().catch(() => ''));
  console.log('RECAP: clipboard holds the share link:', !!link && clip === link);
  await p.waitForSelector('#rcm h2', { timeout: 15000 }).catch(() => {});
  const help = await p.locator('#rcm .hint').first().innerText().catch(() => '(no admin block)');
  console.log('ADMIN BLOCK help:', JSON.stringify(redact(help)), '| contains "{y}":', help.includes('{y}'));
  await p.screenshot({ path: 'recap-check.png', fullPage: false });
  // signed out: the share link must show the recap (public by default)
  const ctx2 = await b.newContext();
  const q = await ctx2.newPage();
  await q.goto(link, { waitUntil: 'networkidle' });
  await q.waitForTimeout(2000);
  const h1 = await q.locator('.recap h1').innerText().catch(() => '(none)');
  console.log('SIGNED OUT share link: heading:', JSON.stringify(h1));
  const og = await q.evaluate(() => [...document.querySelectorAll('meta[property^="og:"]')].map((m) => m.getAttribute('property') + '=' + m.content));
  console.log('SIGNED OUT share link: og tags:', JSON.stringify(og.map((x) => redact(x)).filter((x) => /og:(title|description)/.test(x))));
  console.log('console errors:', errors.slice(0, 4).join(' || ') || '(none)');
  await b.close();
})();
