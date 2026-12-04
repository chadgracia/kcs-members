// Screenshot an email HTML file at phone (375) and desktop (800) widths, and report sideways overflow.
// usage: node scripts/ops/email_shots.js <file.html> <outdir>
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [file, out] = process.argv.slice(2);
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  for (const [name, w, dpr] of [['phone', 375, 3], ['desktop', 800, 2]]) {
    const p = await b.newPage({ viewport: { width: w, height: 900 }, deviceScaleFactor: dpr });
    await p.goto('file://' + require('path').resolve(file), { waitUntil: 'networkidle' });
    const o = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    const broken = await p.evaluate(() => [...document.images].filter((i) => !i.complete || !i.naturalWidth).length);
    console.log(name, 'overflow px', o, '| images', await p.evaluate(() => document.images.length), 'broken', broken);
    await p.screenshot({ path: `${out}/newsletter-${name}.png`, fullPage: true });
  }
  await b.close();
})();
