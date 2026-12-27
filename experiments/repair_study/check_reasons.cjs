// Offline only. Keep any snapshots restricted to the built-in fictional fixture.
const { chromium } = require('playwright');
const { pathToFileURL } = require('node:url');
const { resolve } = require('node:path');
const assert=require('node:assert/strict');
(async()=>{
 assert.ok(process.argv.length===3||process.argv.length===4);
 const demo=process.argv[3]==='fixture';
 const b=await chromium.launch({headless:true,executablePath:process.env.MINIFACT_CHROME||undefined,
   args:['--disable-gpu','--disable-sync','--disable-background-networking']});
 try {
  const p=await b.newPage({offline:true,viewport:{width:1360,height:950}});
  p.setDefaultTimeout(6000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.name));
  p.on('console',msg=>{if(msg.type()==='error')errors.push(msg.type())});
  p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('external')});
  await p.goto(pathToFileURL(resolve(process.argv[2])).href);
  const locate=s=>p.locator(s);
  const choose=(s,q)=>locate('#'+s).selectOption(q);
  const click=s=>p.getByRole('button',{name:s,exact:true}).click();
  const ok=async()=>{
   assert.deepEqual(errors,[]);
   assert.equal(await locate('script[src],img,iframe,a,link[href],style[src],form').count(),0);
   assert.equal(await locate('nav button').count(),3);
   assert.equal(await locate('nav button[aria-pressed=true]').count(),1);
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   assert.equal(await p.evaluate(()=>/undefined|NaN|Infinity|\[object Object\]/.test(document.querySelector('article').innerText)),false)
  };
  const counts=await p.evaluate(()=>{
   const r=JSON.parse(document.querySelector('#rows').textContent);
   return [r.length,r.filter(v=>v.reader).length,r.filter(v=>v.comment).length,
      r.filter(v=>v.a?.layer==='error').length,r.filter(v=>v.truth==='R'&&v.x==='S'&&v.y==='S').length]
  });
  assert.ok(counts[0]>=counts[1]&&counts[0]>=counts[2]);
  if(!demo){
   assert.equal(counts[1],432);assert.ok(counts[2]>=237);
   assert.equal(counts[3],157);assert.equal(counts[4],34)
  }
  assert.equal(await locate('.selection option').count(),counts[4]);
  const initial=await locate('h2').textContent();
  await p.keyboard.press('ArrowRight');assert.equal(await locate('.selection select').inputValue(),'1');
  await p.keyboard.press('ArrowLeft');assert.equal(await locate('h2').textContent(),initial);
  if(demo){
   assert.equal(await locate('.columns section:nth-child(2) mark').first().textContent(),'仅有计划');
   assert.ok(await p.evaluate(()=>!window.attack));
   if(process.env.MINIFACT_SCREENSHOT)await p.screenshot({path:process.env.MINIFACT_SCREENSHOT});
  }
  for(const width of [1360,375,768,320]){
   await p.setViewportSize({width,height:900});await ok();
   await click('下一题 →');await click('← 上一题');
   await click('补查前后');await ok();
   for(const label of ['first','J','W']){
    await locate('.detailbar select').selectOption(label);await ok()
   }
   await click('判决记录');assert.equal(await locate('.fact').count(),10);await ok();
   await click('正文与解释');await ok();
  }
  for(const [k,z] of [['read',2],['again',1],['wrong',3],['all',0]]){
   await choose('which',k);assert.equal(await locate('.selection option').count(),counts[z])
  }
  await choose('when','early');await ok();await choose('when','late');await ok();
  await locate('#find').fill('99999');assert.equal(await locate('.empty').count(),1);
  await click('清空筛选');assert.equal(await locate('.selection option').count(),counts[0]);
  await choose('part','risk');await ok();
  await choose('topic','V');await choose('reason','G');await click('清空筛选');
  // Exercise all union rows, including unseen, masked and multi-code-point cases.
  const result=await p.evaluate(()=>{
   const select=document.querySelector('.selection select');
   let hits=0;
   const fire=(x)=>x.dispatchEvent(new Event('change',{bubbles:true}));
   const tally=()=>{
    if(document.querySelector('.empty'))throw Error('Lost record');
    hits+=document.querySelectorAll('article mark').length;
   };
   const n=select.length;
   for(let i=0;i<n;i++){
    select.selectedIndex=i;fire(select);
    for(const b of Array.from(document.querySelectorAll('nav button')).map(x=>x.textContent)){
     const btn=Array.from(document.querySelectorAll('nav button')).find(z=>z.textContent===b);
     btn.click();tally();
     const q=document.querySelector('.detailbar select');
     if(q)for(let j=0;j<q.length;j++){q.selectedIndex=j;fire(q);tally()}
    }
   }
   return [n,hits]
  });
  assert.equal(result[0],counts[0]);assert.ok(result[1]>0);await ok();
  console.log('Offline inspection OK, cases, re-reads, explanations, errors, joint false supports:',...counts,
    'all views, 4 widths, citations and keyboard checks');
 } finally {await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
