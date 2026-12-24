// Check the separate offline post-result reader. No article text is printed.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {resolve} = require('node:path');

(async()=>{
  assert.equal(process.argv.length,3);
  const browser=await chromium.launch({headless:true,executablePath:process.env.MINIFACT_CHROME||undefined,
        args:['--disable-background-networking','--disable-sync','--disable-gpu']});
  try {
    const page=await browser.newPage({offline:true});
    page.setDefaultTimeout(4500);
    const problems=[];
    page.on('pageerror',()=>problems.push('error'));
    page.on('request',r=>{if(!r.url().startsWith('file:'))problems.push('external')});
    await page.goto(pathToFileURL(resolve(process.argv[2])).href);
    assert.equal(await page.locator('script,img,link,svg,object,iframe,form').count(),0);
    assert.equal(await page.locator('a:not([href^="#"])').count(),0);
    assert.equal(await page.locator('nav a').count(),5);
    assert.equal(await page.locator('details').count(),74);
    assert.equal(await page.locator('details[open]').count(),0);
    for (const [index,expected] of [8,1,31,23,11].entries()){
      const link=page.locator('nav a').nth(index);
      await link.click();
      const target=await link.getAttribute('href');
      assert.ok(page.url().endsWith(target));
      const ids=await page.locator(target).evaluate(h=>{
        const arr=[];
        for(let el=h.nextElementSibling;el && el.tagName==='DETAILS';el=el.nextElementSibling)arr.push(el.id);
        return arr;
      });
      assert.equal(ids.length,expected);
      const trigger=page.locator('#'+ids[0]+' summary');
      await trigger.click();
      assert.equal(await page.locator('details[open] section').count(),2);
      await trigger.press('Enter');
      assert.equal(await page.locator('details[open]').count(),0);
    }
    const num=await page.locator('main').evaluate(main=>{
      const all=[...main.querySelectorAll('details')];
      for(const card of all)card.open=true;
      return new Set(all.map(x=>x.id)).size;
    });
    assert.equal(num,74);
    assert.ok(await page.locator('mark').count()>145);
    for (const width of [1420,375,320]){
      await page.setViewportSize({width,height:900});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      assert.equal(await page.locator('.grid').first().evaluate(el=>getComputedStyle(el).display),
        width>760?'grid':'block');
    }
    assert.deepEqual(problems,[]);
    console.log('74 local records, 5 sections, keyboard, 3 widths, no remote requests OK');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
