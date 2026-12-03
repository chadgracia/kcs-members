// Live check (ops-ticket-check.yml): the film page and calendar show "Hosted by <HOST>" for the screening's film.
const { chromium } = require('playwright');
(async () => {
  const site = 'https://members.kyivcinemasociety.org', slug = process.env.SLUG, host = process.env.HOST_NAME;
  const b = await chromium.launch();
  const p = await b.newPage();
  for (const path of [`/film/${slug}`, '/calendar']) {
    await p.goto(site + path, { waitUntil: 'networkidle' });
    await p.waitForTimeout(1500);
    const txt = await p.evaluate(() => document.body.innerText);
    const line = txt.split('\n').find((l) => l.includes('Hosted by ' + host)) || '';
    console.log(`${path}: shows "Hosted by ${host}":`, !!line, line ? `| line: ${line.trim().slice(0, 120)}` : '');
  }
  await b.close();
})();
