/* The buying week, run inside the real app (Anvil App Server) by tools/ui_test.py through tools/live/drive.mjs. Resolves to {ok, log}.
   Visitor pastes an ad (a clean one and a scam) -> account -> the draft is still there -> saved with its deal check -> two more ads ->
   the ads behind the price -> a price drop noted -> inspection with a note and a cost -> offer sheet -> rating together: one side
   as the member, the other without an account; nothing shows before both are done; ending the round closes the link. */
(async function () {
  const log = [], t0 = Date.now();
  const say = (m) => log.push(((Date.now() - t0) / 1000).toFixed(1) + 's ' + m);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 25000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what);
  }
  const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s));
  const vis = (e) => e && e.getBoundingClientRect().width > 0;
  const btn = (re, root) => Array.from((root || document).querySelectorAll('button, a')).find((b) => vis(b) && re.test(b.textContent.trim()));
  const ok = (c, m) => { if (!c) throw new Error('FAILED: ' + m); say('ok   ' + m); };
  function type(input, value) {
    input.focus(); input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  async function page(hash, ready) {
    if (location.hash !== hash) window.UI_READY = false;
    location.hash = hash;
    await until(() => window.UI_READY && location.hash === hash && (!ready || ready()), hash, 40000);
    await sleep(400);
  }
  const text = (s) => ($$(s).filter(vis).map((e) => e.textContent).join(' ')).replace(/\s+/g, ' ');
  const AD = '2021 Toyota RAV4 XLE AWD\n$29,500 CAD\n61,000 km\nPrivate sale, one owner, no accidents. Winter tyres included.';
  const SCAM = '2022 Honda CR-V\n$9,900\nI am out of the country, my shipper delivers the car. Pay a deposit with gift cards first.';
  try {
    try { localStorage.removeItem('cc.picks'); } catch (e) {}
    // ---- a visitor checks an ad
    await page('#paste', () => $('.bw-form textarea'));
    type($('.bw-form textarea'), SCAM); btn(/^Read it$/).click();
    await until(() => $$('.bw-sign').filter(vis).length >= 2, 'warning signs');
    ok(/gift card/i.test(text('.bw-sign')), 'paste: scam words are shown with a reason (' + $$('.bw-sign').length + ' signs)');
    type($('.bw-form textarea'), AD); type($('.bw-form input'), 'https://www.kijiji.ca/v-cars/ville/toyota-rav4/123'); btn(/^Read it$/).click();
    await until(() => /Read 5 of 5/.test(text('.bw-result')), 'five facts read');
    ok(/Toyota RAV4/.test(text('.bw-read')) && /29,500/.test(text('.bw-read')) && /61,000/.test(text('.bw-read')), 'paste: car, price and distance read with their words');
    btn(/Create a free account to save it/).click();
    await until(() => window.UI_READY && $$('.au-card input').filter(vis).length >= 3, 'sign-up form', 40000);
    const i = $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]').filter(vis);
    type(i[0], 'Robin Week'); type(i[1], 'week' + Date.now() + '@example.com'); type(i[2], 'Hb-' + Math.random().toString(36).slice(2) + '-Kq7');
    const tick = $('.au-card input[type=checkbox]'); if (tick && !tick.checked) tick.click();
    btn(/^Create account$/, $('.anvil-role-btn-block')).click();
    await until(() => location.hash === '#paste' && window.UI_READY && /Read 5 of 5/.test(text('.bw-result')), 'the draft came along', 60000);
    ok(true, 'paste: the draft is still there after signing up');
    // ---- save three ads
    btn(/Save it and run the deal check/).click();
    await until(() => $$('.add-listing input').some(vis), 'the filled dialog');
    ok($('.add-listing input[placeholder="27500"]').value === '29500' && $('.add-listing input[placeholder="2022"]').value === '2021', 'paste: the dialog is filled in');
    await sleep(500); $('.add-listing .anvil-role-btn-primary button').click();
    await until(() => $$('.deal-check').some(vis), 'the deal check opens', 30000);
    ok(true, 'paste: saved, and the deal check opens');
    await sleep(700); btn(/^(Close|Cancel|Done|Not now)/, $('.deal-check')).click();
    await until(() => /^#listings/.test(location.hash) && window.UI_READY && $$('.ls-row').length === 1, 'listings', 30000);
    ok(/Not enough data|Save \d|more/i.test(text('.ls-row')), 'listings: one ad says there is not enough data');
    for (const [price, km] of [['31900', '40000'], ['27900', '82000']]) {
      btn(/Type one in/).click();
      const url = await until(() => $$('.add-listing input[placeholder="https://..."]').find(vis), 'dialog');
      type(url, 'https://www.autotrader.ca/a/' + price);
      const dd = $$('.add-listing select').find((s) => Array.from(s.options).some((o) => /Toyota RAV4/.test(o.textContent)));
      if (dd && !/RAV4/.test(dd.options[dd.selectedIndex].textContent)) { dd.selectedIndex = Array.from(dd.options).findIndex((o) => /Toyota RAV4$/.test(o.textContent.trim())); dd.dispatchEvent(new Event('change', { bubbles: true })); }
      type($('.add-listing input[placeholder="27500"]'), price); type($('.add-listing input[placeholder="2022"]'), '2021'); type($('.add-listing input[placeholder="45000"]'), km);
      const cur = $$('.add-listing select').find((s) => Array.from(s.options).some((o) => /CAD/.test(o.textContent)));
      if (cur) { cur.selectedIndex = Array.from(cur.options).findIndex((o) => /CAD/.test(o.textContent)); cur.dispatchEvent(new Event('change', { bubbles: true })); }
      await sleep(300); $('.add-listing .anvil-role-btn-primary button').click();
      await until(() => !$$('.add-listing').some(vis), 'saved'); await sleep(500);
    }
    await page('#home'); await page('#listings', () => $$('.ls-row').length === 3);
    btn(/See the ads behind it/).click();
    await until(() => $$('.bw-comp').filter(vis).length === 3, 'the comparables');
    ok(/On par/.test(text('.bw-comp')) && /Not enough data yet: this total appears/.test(text('.bw-dlg, .ui.dlg')), 'comparables: three ads evened out; the total of all members stays closed below its number');
    btn(/^(Close|Done)/, $$('.ui.dlg').find(vis)).click();
    await until(() => !$$('.bw-comp').some(vis), 'closed'); await sleep(500);
    // ---- watch: the price went down
    btn(/Look again/).click();
    const w = await until(() => $$('.bw-watch').find(vis), 'watch dialog');
    btn(/^New price$/, w).click();
    const np = await until(() => $$('.bw-newprice input').find(vis), 'price box');
    const before = parseInt(text('.bw-watch .anvil-role-bw-price').replace(/[^0-9]/g, ''), 10);
    type(np, String(before - 700)); btn(/^Save the price$/).click();
    await until(() => /700/.test(text('.bw-dlg .bw-line, .bw-dlg')) && new RegExp(String(before - 700).replace(/(\d)(\d{3})$/, '$1,$2')).test(text('.bw-dlg')), 'the lower price in the history');
    ok(true, 'watch: a lower price is one tap and one number, and stays in the history');
    btn(/^Done$/, $$('.bw-dlg').find(vis)).click(); await sleep(900);
    // ---- inspection: typing alone is enough to keep a note
    const insp = $$('.ls-next a').find((a) => /inspect/.test(a.getAttribute('href'))).getAttribute('href');
    const lid = insp.split('/')[2];
    await page(insp, () => $$('.bw-point').length > 20);
    const pts = $$('.bw-point').slice(-24);
    pts.slice(0, 6).forEach((p) => p.querySelector('.t-ok').click());
    const brakes = $$('.bw-point').find((p) => /Brakes straight/.test(p.textContent));
    brakes.querySelector('.t-bad').click();
    const f = await until(() => { const x = Array.from(brakes.querySelectorAll('.bw-more input')); return vis(x[0]) && x; }, 'the note fields');
    type(f[0], 'Front pads nearly gone'); type(f[1], '450');
    await until(() => /in your account/.test(text('.anvil-role-bw-net')), 'saved to the account', 20000);
    // ---- the offer
    await page('#sheet/' + lid, () => $$('.bw-gate, .bw-two').some(vis));
    const free = btn(/Use it for this ad/); if (free) free.click();
    await until(() => $$('.bw-two').some(vis), 'the sheet');
    ok(/brakes that shake, pull or make noise, Front pads nearly gone \(about .*450/.test(text('.anvil-role-bw-asks')), 'offer: the brakes are a reason, with the note and the cost');
    const n = $$('.anvil-role-bw-huge').filter(vis).map((e) => parseInt(e.textContent.replace(/[^0-9]/g, ''), 10));
    ok(n.length === 2 && n[0] > 0 && n[0] <= n[1], 'offer: the opening (' + n[0] + ') is not above the walk-away price (' + n[1] + ')');
    // ---- together
    await page('#explore', () => $$('.cx-table tbody tr[data-id]').length > 20);
    for (let k = 0; k < 3; k++) {   // cars that aren't picked yet; the ad's own car may already be in the five
      const have = $$('.tr-slot:not(.empty)').length;
      $$('.cx-star[aria-pressed="false"]').find(vis).click();
      await until(() => $$('.tr-slot:not(.empty)').length === have + 1, 'star');
    }
    await page('#couple', () => $$('.bw-start').some(vis));
    btn(/Start with/).click();
    await until(() => /^#couple\/.+/.test(location.hash) && $$('.bw-rate').length >= 3, 'cards', 40000);
    const link = location.hash, cars = $$('.bw-rate').length;
    async function rate(stars) {
      $$('.bw-rate').forEach((c, k) => c.querySelector('[data-n="' + stars[k % stars.length] + '"]').click());
      const done = await until(() => { const b = btn(/^I'm done$/); return b && !b.disabled && b; }, 'I am done');
      await sleep(1200); done.click();
      const sure = await until(() => $$('.modal-content button, .app-dialog button').find((b) => vis(b) && /^I'm done$/.test(b.textContent.trim())), 'the question');
      await sleep(500); sure.click();
    }
    await rate([5, 2, 4]);
    await until(() => /Your answers are in/.test(text('.anvil-role-bw-h1')), 'my side done');
    ok(!$$('.bw-agree').some(vis), 'together: no results while the other person is not done');
    $('.anvil-role-avatar button').click(); await sleep(400); btn(/^Sign out$/).click();
    await until(() => location.hash === '#landing' && window.UI_READY, 'signed out', 30000);
    await page(link, () => $$('.bw-rate').length === cars);
    ok(/Robin/.test(text('.anvil-role-bw-lead')) && !/@/.test(text('.bw-page')) && !/finished|is done/i.test(text('.anvil-role-bw-lead').replace(/both done/, '')), 'together: the other person needs no account, sees the first name, not the answers');
    await rate([3, 5, 4]);
    await until(() => $$('.bw-agree').filter(vis).length === cars, 'results', 30000);
    ok(/Where you agree/.test(text('.anvil-role-bw-h1')), 'together: both done, the results open');
    say('PASSED');
    return { ok: true, log: log };
  } catch (e) {
    say(String(e && e.message || e) + ' @ ' + location.hash.slice(0, 40) + ' :: ' + text('.anvil-role-toast, .modal-content').slice(0, 160));
    return { ok: false, log: log };
  }
})();
