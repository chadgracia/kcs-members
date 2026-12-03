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
    // The current Checkout renders the payment form inside Stripe iframes: find the frame that holds the card number.
    const NUM = 'input[name="cardNumber"], input[name="number"], input[autocomplete="cc-number"]';
    let f = null;
    for (let i = 0; i < 60 && !f; i++) {
      for (const fr of p.frames()) {
        // accordion layouts: open the Card option first
        const card = fr.locator('button:has-text("Card"), [data-testid="card-accordion-item-button"], input[value="card"]').first();
        if (await card.count()) { try { await card.click({ timeout: 1000 }); } catch (e) { /* not clickable */ } }
        if (await fr.locator(NUM).count()) { f = fr; break; }
      }
      if (!f) await p.waitForTimeout(1000);
    }
    if (!f) throw new Error('card number field not found in any frame');
    console.log('card form found in a', f === p.mainFrame() ? 'main page' : 'Stripe iframe');
    const fill = async (sel, v) => { for (const fr of p.frames()) { const l = fr.locator(sel).first(); if (await l.count()) { await l.fill(v); return true; } } return false; };
    await fill(NUM, '4242424242424242');
    await fill('input[name="cardExpiry"], input[name="expiry"], input[autocomplete="cc-exp"]', '12 / 34');
    await fill('input[name="cardCvc"], input[name="cvc"], input[autocomplete="cc-csc"]', '123');
    await fill('input[name="billingName"], input[autocomplete="cc-name"], input[name="name"]', 'Ops Test Buyer');
    await fill('input[name="billingPostalCode"], input[name="postalCode"], input[autocomplete="postal-code"]', '10001');
    let clicked = false;
    for (const fr of p.frames()) {
      const btn = fr.locator('button[type="submit"], button:has-text("Pay"), .SubmitButton').first();
      if (await btn.count()) { try { await btn.click({ timeout: 5000 }); clicked = true; break; } catch (e) { /* try next frame */ } }
    }
    if (!clicked) throw new Error('pay button not found');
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
