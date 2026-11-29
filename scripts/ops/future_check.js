// Live check of Future Films as an anonymous visitor (no sign-in, no personal data). Prints counts only.
const { chromium } = require('playwright');
const SITE = process.env.SITE || 'https://members.kyivcinemasociety.org';
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await (await b.newContext({ viewport: { width: 1280, height: 1000 } })).newPage();
  p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(SITE + '/candidates', { waitUntil: 'networkidle' });
  console.log('redirected to /future:', new URL(p.url()).pathname === '/future');
  console.log('heading:', (await p.textContent('h1')).trim());
  console.log('count line:', (await p.textContent('#fc')).trim(), '| cards on first page:', await p.locator('#fg .cand-card').count());
  await p.waitForTimeout(2500);
  const imgs = await p.$$eval('#fg img.poster', (xs) => xs.slice(0, 24).map((i) => i.complete && i.naturalWidth > 0));
  console.log(`posters loaded (first 24): ${imgs.filter(Boolean).length}/${imgs.length}`);
  await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await p.waitForTimeout(1500);
  console.log('cards after scrolling:', await p.locator('#fg .cand-card').count());
  await p.fill('#ff input[name=q]', 'kurosawa'); await p.waitForTimeout(400);
  console.log('search "kurosawa":', (await p.textContent('#fc')).trim(), '-', (await p.locator('#fg .cf-title').allTextContents()).slice(0, 4).join(' | '));
  await p.fill('#ff input[name=q]', 'bogart'); await p.waitForTimeout(400);
  console.log('search "bogart" (cast):', (await p.textContent('#fc')).trim());
  await p.fill('#ff input[name=q]', ''); await p.selectOption('#ff select[name=sort]', 'rating'); await p.waitForTimeout(400);
  console.log('top by Letterboxd rating:', (await p.locator('#fg .cf-title').allTextContents()).slice(0, 3).join(' | '));
  await p.screenshot({ path: 'future.png' });
  await p.goto(SITE + '/film/seven-samurai', { waitUntil: 'networkidle' });
  console.log('candidate page:', (await p.textContent('h1')).replace(/\s+/g, ' ').trim(), '| director:', (await p.textContent('.film-by')).trim(),
    '| poster:', await p.$eval('.film-poster img', (i) => i.naturalWidth > 0).catch(() => false));
  await p.screenshot({ path: 'candidate.png' });
  console.log('page errors:', errs.length);
  await b.close();
})();
