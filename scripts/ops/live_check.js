// Signed-out live check of "Hosted by" (calendar, film pages, archive, host view) and the newsletter unsubscribe page.
// Prints only public page text. Workflow: ops-live-check.yml.
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 1600 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  const S = 'https://members.kyivcinemasociety.org';
  const grab = async (path, sel) => { await p.goto(S + path, { waitUntil: 'networkidle' }); await p.waitForTimeout(1500); return (await p.locator(sel).allInnerTexts()).join(' | ').replace(/\s+/g,' ').slice(0, 400); };
  console.log('calendar hosted:', await grab('/calendar', '.hosted-by'));
  console.log('calendar links:', await p.locator('.hosted-by a').evaluateAll(a => a.map(x => x.getAttribute('href'))));
  console.log('metropolis film:', await grab('/film/metropolis', '#shows .hosted-by'));
  console.log('chungking film:', await grab('/film/chungking-express', '#shows'));
  console.log('court jester film:', await grab('/film/the-court-jester', '#shows'));
  console.log('third man film:', await grab('/film/the-third-man', '#shows'));
  console.log('archive card meta (chungking):', await grab('/archive', 'a[href="/film/chungking-express"] .cf-meta'));
  console.log('host view yulia:', await grab('/member/70f2c1274abe', '.member-profile'));
  await p.screenshot({ path: "shots/hostview.png" });
  console.log('host view dima:', await grab('/member/b97e8de72cb4', '.member-profile'));
  console.log('unsubscribe page:', await grab('/unsubscribe?t=x&c=y', 'main, #view'));
  await p.click('#nlu'); await p.waitForTimeout(2000);
  console.log('unsubscribe bad token result:', (await p.locator('#nlum').innerText()));
  await p.goto(S + '/film/metropolis', { waitUntil: 'networkidle' }); await p.waitForTimeout(1500);
  await p.screenshot({ path: "shots/metropolis.png" });
  console.log('page errors:', errs);
  await b.close();
})();
