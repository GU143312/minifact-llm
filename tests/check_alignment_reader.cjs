/* Local offline check. Exit nonzero on any data disagreement, failed tab or network request. */
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const { chromium } = require('playwright');
const here = path.resolve(__dirname, '..', 'reports', 'alignment_20261216');
const target = process.argv[2] || path.join(here, 'inspection.html');

(async () => {
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.MINIFACT_BROWSER || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
  });
  const errors = [], forbidden = [];
  let comparisons = 0;
  try {
    for (const [width, theme] of [[1240, 'light'], [768, 'dark'], [390, 'light'], [320, 'dark']]) {
      const p = await browser.newPage({ viewport: {width, height:905}, offline:true, colorScheme:theme });
      p.on('pageerror', e => errors.push(e.message));
      p.on('request', r => { if (!r.url().startsWith('file:')) forbidden.push(r.url()); });
      await p.goto(pathToFileURL(target).href);
      const data = JSON.parse(await p.locator('#data').textContent());
      assert.equal(data.sets.length, 15);
      assert.equal(data.sets.filter(x=>x.edit).length,2);
      for (const [i, entry] of data.sets.entries()) {
        const tab = p.locator('#groups button').nth(i);
        await tab.click();
        assert.equal(await tab.getAttribute('aria-pressed'), 'true');
        assert.equal(await p.locator('#topic').textContent(), entry.title);
        for (const method of entry.options) {
          await p.selectOption('#method', method);
          assert.equal(await p.locator('#other').textContent(), data.labels[method]);
          assert.equal(await p.locator('.measure').count(), 4);
          const result = await p.locator('.measure .now small').allTextContents();
          const b = entry.totals[method];
          assert.deepEqual(result, [b.correct+' / '+b.n, b.strict+' / '+b.f, b.missed+' / '+b.f, b.fp+' / '+b.t]);
          assert.ok((await p.locator('#headline').innerText()).includes('答对 '+b.correct+' 条'));
          assert.equal(await p.locator('#detail p').count(), entry.details[method].length);
          const gapText=await p.locator('#moves').innerText();
          assert.ok(gapText.includes('至少需答对'));
          if(i===0 && method==='score'){
            assert.ok(gapText.includes('至少需答对 244 条'));
            assert.ok(gapText.includes('假判真少 16 条、未检出少 9 条、真判假少 16 条'));
          }
          if (i === 13 || i === 14) {
            assert.deepEqual([b.t,b.f,b.n],[84,84,168]);
            const text = await p.locator('#detail').innerText();
            assert.ok(text.includes('八项都正确') && text.includes('至少需要 76'));
            assert.equal(text.includes('读错字段'),method!=='C');
          }
          if (i === 0) {
            const text = await p.locator('#detail p').first().innerText();
            assert.ok(text.includes('49 条') && text.includes('240 条') && text.includes('事后补读'));
            if (method === 'score') assert.ok(text.includes('答对 40 条') && text.includes('186 条'));
          }
          const layout = await p.evaluate(() => ({
            wider:document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
            clipped:Array.from(document.querySelectorAll('.measure>div:not(.track), button, select, #detail'))
              .filter(x=>x.scrollWidth>x.clientWidth+2).map(x=>x.className || x.id),
            invalid:/NaN|undefined|Infinity|__ALIGNMENT_DATA__/.test(document.body.innerText)
          }));
          assert.deepEqual(layout, {wider:false,clipped:[],invalid:false}, JSON.stringify({width,i,method,layout}));
          comparisons++;
        }
      }
      await p.locator('details summary').click();
      assert.ok(await p.locator('details p').first().isVisible());
      await p.close();
    }
  } finally {
    await browser.close();
  }
  assert.deepEqual(errors, []);
  assert.deepEqual(forbidden, []);
  console.log(JSON.stringify({widths:4, views:15, comparisons, errors:errors.length, network:forbidden.length}));
})().catch(e=>{ console.error(e); process.exitCode=1; });
