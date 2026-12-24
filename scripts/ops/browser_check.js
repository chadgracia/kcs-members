// Real-browser check against the LIVE site: load /profile with a session already in localStorage (tokens from the
// diagnostic's throwaway user, passed via a file that is never printed) and report what a member would see.
const { chromium } = require('playwright');
const fs = require('fs');
const redact = (s) => String(s).replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '<email>').replace(/eyJ[\w-]+\.[\w-]+\.[\w-]+/g, '<jwt>');
(async () => {
  const sess = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const b = await chromium.launch();
  const ctx = await b.newContext();
  await ctx.addInitScript((s) => localStorage.setItem('kcs.auth', JSON.stringify(s)), sess);
  const p = await ctx.newPage();
  const errors = [], api = [];
  p.on('console', (m) => { if (m.type() === 'error') errors.push(redact(m.text()).slice(0, 200)); });
  p.on('requestfailed', (r) => { if (r.url().includes('execute-api')) api.push(`FAILED ${r.method()} ${new URL(r.url()).pathname} ${r.failure() && r.failure().errorText}`); });
  p.on('response', (r) => { if (r.url().includes('execute-api')) api.push(`${r.status()} ${r.request().method()} ${new URL(r.url()).pathname}`); });
  await p.goto(process.argv[3] + '/profile?s=settings', { waitUntil: 'networkidle' });
  await p.waitForTimeout(1500);
  const signedIn = await p.locator('.avatar-card').count() > 0;
  const signedOutCard = await p.locator('a[href="/signin"].btn').count() > 0;
  console.log('BROWSER: profile shows signed-in member page:', signedIn, '| shows "Sign in" prompt:', signedOutCard);
  console.log('BROWSER: API traffic:', api.join(' ; ') || '(none)');
  console.log('BROWSER: console errors:', errors.slice(0, 4).join(' || ') || '(none)');
  await b.close();
})();
