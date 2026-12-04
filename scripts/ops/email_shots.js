// Screenshot an email HTML file at phone (375) and desktop (800) widths, and report sideways overflow.
// usage: node scripts/ops/email_shots.js <file.html> <outdir>
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [file, out] = process.argv.slice(2);
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  for (const [name, w, dpr] of [['phone', 375, 2], ['desktop', 800, 2]]) {
    const p = await b.newPage({ viewport: { width: w, height: 900 }, deviceScaleFactor: dpr });
    await p.goto('file://' + require('path').resolve(file), { waitUntil: 'networkidle' });
    const o = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    const broken = await p.evaluate(() => [...document.images].filter((i) => !i.complete || !i.naturalWidth).length);
    console.log(name, 'overflow px', o, '| images', await p.evaluate(() => document.images.length), 'broken', broken);
    await p.screenshot({ path: `${out}/newsletter-${name}.png`, fullPage: true });
    if (process.env.SHOTS_B64) {  // artifact downloads can be blocked for the session: also print a JPEG (public newsletter content only)
      const j = await p.screenshot({ type: 'jpeg', quality: 72, fullPage: true });
      console.log(`SHOT-BEGIN ${name}`);
      const b64 = j.toString('base64');
      for (let i = 0; i < b64.length; i += 4000) console.log('SHOT ' + b64.slice(i, i + 4000));
      console.log(`SHOT-END ${name}`);
    }
  }
  await b.close();
})();
