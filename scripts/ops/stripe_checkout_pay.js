// Pays a TEST-mode Stripe Checkout page with the 4242 test card (ops-ticket-setup.yml, MODE=purchase).
// Reads the session URL from /tmp/checkout_url. Prints only progress lines (no URLs, no secrets).
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const url = fs.readFileSync('/tmp/checkout_url', 'utf8').trim();
  if (!url.startsWith('https://checkout.stripe.com/')) { console.log('not a Stripe Checkout URL'); process.exit(1); }
  const b = await chromium.launch();
  const p = await (await b.newContext({ locale: 'en-US', viewport: { width: 1280, height: 1000 } })).newPage();
  try {
    await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await p.waitForSelector('input[name="cardNumber"], [data-testid="card-tab-button"], button:has-text("Card")', { timeout: 60000 });
    console.log('checkout page:', (await p.title()).slice(0, 60));
    // some layouts show payment-method tabs first
    const cardTab = p.locator('[data-testid="card-tab-button"], button:has-text("Card")').first();
    if (await cardTab.count()) { try { await cardTab.click({ timeout: 3000 }); } catch (e) { /* already on card */ } }
    await p.fill('input[name="cardNumber"]', '4242424242424242');
    await p.fill('input[name="cardExpiry"]', '12 / 34');
    await p.fill('input[name="cardCvc"]', '123');
    const name = p.locator('input[name="billingName"]');
    if (await name.count()) await name.fill('Ops Test Buyer');
    const country = p.locator('select[name="billingCountry"]');
    if (await country.count()) await country.selectOption('US');
    const zip = p.locator('input[name="billingPostalCode"]');
    if (await zip.count() && await zip.isVisible()) await zip.fill('10001');
    // opt out of Stripe Link if offered
    const link = p.locator('input[name="enableStripePass"], #enableStripePass');
    if (await link.count()) { try { await link.uncheck({ timeout: 2000 }); } catch (e) { /* not shown */ } }
    await p.click('button[type="submit"], .SubmitButton');
    await p.waitForURL((u) => !u.toString().startsWith('https://checkout.stripe.com/'), { timeout: 90000 });
    const back = new URL(p.url());
    console.log('redirected back to the site:', back.hostname, back.searchParams.get('ticket'));
  } catch (e) {
    console.log('payment step failed:', e.message.split('\n')[0]);
    try {  // what the page actually shows (test-mode Checkout: nothing secret)
      console.log('page title:', await p.title(), '| host:', new URL(p.url()).hostname);
      const info = await p.evaluate(() => ({
        inputs: [...document.querySelectorAll('input, select, button')].slice(0, 40).map((x) => `${x.tagName.toLowerCase()}[name=${x.name || ''}][id=${x.id || ''}][type=${x.type || ''}]${x.tagName === 'BUTTON' ? ':' + x.innerText.trim().slice(0, 30) : ''}`),
        frames: [...document.querySelectorAll('iframe')].map((f) => (f.src || '').split('?')[0].slice(0, 80)),
        text: document.body ? document.body.innerText.replace(/\s+/g, ' ').slice(0, 400) : '' }));
      console.log('page inputs:', JSON.stringify(info.inputs));
      console.log('page frames:', JSON.stringify(info.frames));
      console.log('page text:', info.text);
    } catch (e2) { console.log('diagnostics failed:', e2.message.split('\n')[0]); }
    await p.screenshot({ path: '/tmp/checkout_fail.png', fullPage: true });
    await b.close();
    process.exit(1);
  }
  await b.close();
})();
