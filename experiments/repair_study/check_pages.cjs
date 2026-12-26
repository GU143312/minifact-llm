// Offline and read only. Do not print passages, claims or card identifiers.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.MINIFACT_CHROME||undefined,
     args:['--disable-gpu','--disable-sync','--disable-background-networking']});
 try{
  assert.equal(process.argv.length,4);
  for(const [ix,file] of process.argv.slice(2).entries()){
   const p=await b.newPage({offline:true,viewport:{width:1360,height:900}});
   const errors=[]; const network=[];
   p.on('pageerror',err=>errors.push(err.message));
   p.on('console',msg=>{if(msg.type()==='error')errors.push(msg.type())});
   p.on('request',r=>{if(!r.url().startsWith('file:'))network.push(r.method())});
   p.setDefaultTimeout(7500);
   await p.goto(pathToFileURL(path.resolve(file)).href);
   assert.deepEqual(errors,[]);
   const click=async t=>p.getByRole('button',{name:t,exact:true}).first().click();
   const choose=(name,key)=>p.getByRole('combobox',{name,exact:true}).selectOption(key);
   const count=async selector=>p.locator(selector).count();
   const noOverflow=async()=>assert.ok(await p.evaluate(()=>document.body.scrollWidth<=innerWidth+1));
   const check=async()=>{
    assert.equal(await count('script[src],img,iframe,link[href]'),0);
    assert.equal(await count('nav button'),7);
    assert.ok(await count('#panel .card'));
    assert.ok(await p.locator('#panel table').evaluateAll(tables=>tables.every(t=>
        [...t.rows].every(r=>r.cells.length===t.rows[0].cells.length))),'Uneven table rows');
    assert.ok(!(await p.locator('#panel').innerText()).match(/(?:undefined|NaN|Infinity)/));
    await noOverflow()
   };
   for(const width of [1360,375,768]){
    await p.setViewportSize({width,height:840});
    for(const batch of ['较早组','较晚组']){
     await click('验收');await click(batch);await check();
     assert.equal(await count('.kpi'),4);
     if(ix===0&&width===1360&&batch==='较晚组'&&process.env.MINIFACT_SCREENSHOT)
       await p.screenshot({path:process.env.MINIFACT_SCREENSHOT});
     await click('达标距离');await check();
     for(const label of ['readable','gained','relaxed','unrestricted']){
       await choose('允许哪些纠正',label);await check()
     }
     for(const rule of ['base','both']){
       await choose('比较要求',rule);await check()
     }
     await choose('漏检要求','counts');await check();
     await choose('漏检要求','bounded');await check();
     await click('同题变化');
     await choose('范围','main');await choose('参照','aligned.X');await choose('原句','number');
     await check();
     const cells=p.locator('#panel table').first().locator('button');
     if(await cells.count()){
        await cells.first().click();await check();
        await click('取消筛选')
     }
     await click('全量核读');await check();
     await choose('时间条件','assumed');await choose('改判为不足','SR');await check();
     await choose('时间条件','answer');await choose('改判为不足','R');
     await choose('指定摘录时间条件','assumed');await check();await choose('指定摘录时间条件','answer');
     await click('新增漏检');await check();
     assert.equal(await p.getByLabel('分组',{exact:true}).inputValue(),'false');
     assert.equal(await p.getByLabel('情况',{exact:true}).inputValue(),'added');
     await click('初抽与删句');await check();
     await choose('核读范围','U_R');await check();await choose('核读范围','all');
     await click('逐题查看');await click('取消筛选');
     await choose('原句条件','number');await choose('合读核查','N');await check();
     const expected=await p.evaluate(g=>JSON.parse(document.getElementById('figures').textContent)
       .items[g].filter(r=>r.tags.number&&r.audit.J==='N').length,batch==='较早组'?'early':'late');
     assert.equal(await count('.list button'),expected);
     await click('取消筛选');
     assert.equal(await p.getByLabel('合读核查',{exact:true}).inputValue(),'any');
     await choose('分组','later');
     assert.equal(await count('.list button'),520);
     if(ix){
       for(const name of ['原材料','补查材料','合在一起']){
        await click(name);await check();
        assert.equal(await count('.dataGrid .call'),name==='补查材料'?0:1)
       }
       await click('指定摘录');await check();assert.equal(await count('.piece'),1);await click('合在一起')
     }

     await click('逐题查看');await click('取消筛选');await choose('分组','reviewed');
     assert.equal(await count('.list button'),200);
     if(ix){
       for(const name of ['原材料','补查材料','合在一起']){
        await click(name);
        assert.ok(await count('.piece')>=1);
        assert.equal(await count('.statement'),1);
        assert.ok(await count('mark')>0);
        await check()
       }
     }else assert.equal(await count('.statement,mark,.piece'),0);
     await choose('原句条件','unit');await choose('合读核查','R');
     await p.getByLabel('本组题号').fill('720');await click('按题号找');
     assert.equal(await count('.list button'),720);
     assert.equal(await p.getByLabel('原句条件',{exact:true}).inputValue(),'any');
     assert.match(await p.locator('.dataGrid h2').last().innerText(),/#720/);
     await click('上一题');await check();
     await p.locator('.dataGrid summary').click();await check();
     assert.ok((await p.locator('.dataGrid details').innerText()).includes('log-probability'));
     const before=await p.locator('.dataGrid h2').last().innerText();
     await p.locator('.dataGrid h2').first().click();await p.keyboard.press('ArrowLeft');
     assert.notEqual(await p.locator('.dataGrid h2').last().innerText(),before);
     await p.keyboard.press('ArrowRight');assert.equal(await p.locator('.dataGrid h2').last().innerText(),before);
     await p.getByLabel('本组题号').focus();await p.keyboard.press('ArrowLeft');
     assert.equal(await p.locator('.dataGrid h2').last().innerText(),before);
     await click('数字试验');await choose('查看各类回答','table');await check();
     assert.equal(await p.locator('#panel table').first().locator('tbody tr').count(),10);
     await choose('查看各类回答','Y');await check();
     await choose('交换对照方法','table');await check();await choose('交换对照方法','Y')
    }
   }
   assert.deepEqual(errors,[]);assert.deepEqual(network,[]);
   console.log(ix?'Local':'Public','offline, 3 sizes, 2 cohorts, filters and all 7 sections verified');
   await p.close()
  }
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
