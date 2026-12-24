// Optional local UI check. Pass the public and private HTML paths, in that order.
const { chromium }=require('playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.MINIFACT_CHROME||undefined,
   args:['--disable-background-networking','--disable-sync','--disable-gpu']});
 try{
  assert.equal(process.argv.length,4);
  for(const [index,name] of process.argv.slice(2).entries()){
   const p=await browser.newPage({offline:true,viewport:{width:1420,height:1000}});
   p.setDefaultTimeout(5000);
   const errors=[],remote=[];
   p.on('pageerror',e=>errors.push(e.message));
   p.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
   p.on('request',q=>{if(!q.url().startsWith('file:'))remote.push(q.url().split(':')[0])});
   const path=pathToFileURL(resolve(name)).href;
   await p.goto(path);
   const text=async()=>await p.locator('main').innerText();
   const click=async x=>await p.getByRole('button',{name:x,exact:true}).click();
   const checkWidth=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   if(errors.length)throw new Error(errors.join(', '));
   assert.equal(await p.locator('h1').count(),1);
   assert.match(await text(),/主组准确率/);
   assert.equal(await p.evaluate(()=>!!JSON.parse(document.getElementById('records').textContent).raw),Boolean(index));
   const expected=await p.evaluate(()=>JSON.parse(document.getElementById('records').textContent).news.recent.gate.metrics.correct);
   assert.match(await text(),new RegExp((expected/4).toFixed(2)+'%'));
   await checkWidth();
   await click('2022 复验');
   assert.equal(await p.locator('.switch button[aria-pressed=true]').innerText(),'2022 复验');
   await p.selectOption('#bView','given');
   await p.selectOption('#bModel','K');
   assert.equal(await p.locator('#bView').inputValue(),'given');
   await click('材料够吗');
   assert.match(await text(),/有反证未检出/);
   const activeBudget=async()=>p.locator('#deferral').innerText();
   assert.match(await activeBudget(),/主组反例和 55 条额外反例/);
   await click('全部保留原判');
   assert.match(await activeBudget(),/会少误判 0 条真例，多漏 0 条主组反例/);
   await click('数字、单位或统计口径');
   assert.match(await activeBudget(),/会少误判 7 条真例，多漏 14 条主组反例/);
   await click('全部暂停');
   const feasible=await p.evaluate(()=>{
     let r=0,e=0,b=0;
     for(let i=0;i<256;i++){
       const s=new Set(gaps.filter((k,j)=>i&(1<<j)));
       const a=deferTable('recent',s).good,c=deferTable('earlier',s).good;
       r+=Number(a);e+=Number(c);b+=Number(a&&c)
     }
     return [r,e,b]
   });
   assert.deepEqual(feasible,[2,0,0]);
   const counts=await p.evaluate(()=>{
     const rows=JSON.parse(document.getElementById('records').textContent).news.earlier.grounds;
     return [rows.filter(r=>r.truth==='S'&&r.X==='R'&&r.verdict==='U').length,
            rows.filter(r=>r.part==='balanced'&&r.truth==='R'&&r.X==='R'&&r.verdict!=='R').length];
   });
   await click('看缺材料的真判假');
   assert.match(await text(),new RegExp('共 '+counts[0]+' 条'));
   assert.equal(await p.locator('#bView').inputValue(),'aligned');
   assert.equal(await p.locator('#bModel').inputValue(),'X');
   assert.match(await text(),/整句核读/);
   await click('材料够吗');
   await click('看缺反证的检出');
   assert.match(await text(),new RegExp('共 '+counts[1]+' 条'));
   await p.selectOption('#bModel','D');
   assert.equal(await p.locator('#filter').inputValue(),'all');
   await p.selectOption('#filter','edited');
   if(index){
    await p.getByText('比对指定材料保留或撤去关键句',{exact:true}).click();
    assert.match(await text(),/仅留下首轮核读/);
   }
   const overlap=await p.evaluate(()=>[...passage('🙂香港二月',[{start:1,end:3},{start:2,end:4}]).querySelectorAll('mark')].map(m=>m.textContent).join(''));
   assert.equal(overlap,'香港二');
   await click('补查效果');
   assert.match(await text(),/是否纠正了漏检/);
   const delta=await p.evaluate(()=>{
     const a=JSON.parse(document.getElementById('records').textContent).news.earlier;
     const neg=a.rows.filter(r=>r.part==='balanced'&&r.truth==='R'&&a.grounds[r.id-1].verdict!=='R');
     return {found:neg.filter(r=>r.flags.screened&&a.lift[r.id-1].expanded.verdict==='R').length,
      absent:neg.filter(r=>a.lift[r.id-1].expanded.verdict!=='R'&&a.lift[r.id-1].given.verdict!=='R').length,
      gain:neg.filter(r=>a.lift[r.id-1].expanded.verdict==='R'&&r.pred.aligned.X!=='R'&&r.pred.expanded.X==='R').length}
   });
   await click('看找回反证的题');
   assert.match(await text(),new RegExp('共 '+delta.found+' 条'));
   assert.equal(await p.locator('#aModel').inputValue(),'X');
   assert.equal(await p.locator('#bView').inputValue(),'add');
   assert.match(await text(),/更换材料后的整句核读/);
   if(index)assert.ok(await p.locator('mark:visible').count()>0);
   else assert.equal(await p.locator('.reading').count(),0);
   await p.selectOption('#bView','literal');
   assert.equal(await p.locator('#filter').inputValue(),'all');
   await click('补查效果');
   await p.selectOption('#variant','expanded');
   await click('看找回并改对');
   assert.match(await text(),new RegExp('共 '+delta.gain+' 条'));
   await click('补查效果');
   await click('看三份都缺反证的题');
   assert.match(await text(),new RegExp('共 '+delta.absent+' 条'));
   await p.selectOption('#filter','all');
   await p.fill('#keyword','#362');
   assert.match(await text(),/共 1 条/);
   assert.equal(await p.locator('#bView').inputValue(),'given');
   if(index)assert.ok(await p.locator('mark:visible').count()>0);
   await click('合读诊断');
   assert.match(await text(),/最乐观的同向依据/);
   const outcomes=await p.evaluate(()=>{
    const a=JSON.parse(document.getElementById('records').textContent).news.earlier;
    const B=a.pool.filter(x=>x.missing&&a.rows[x.id-1].truth==='R');
    return [a.pooled.strict.either,a.pooled.time.either,B.filter(x=>x.context.verdict==='R').length,
            B.filter(x=>x.context.category==='N').length,a.pool.filter(x=>x.missing&&x.context.verdict!=='U'&&x.context.verdict!==a.rows[x.id-1].truth).length]
   });
   assert.match(await text(),new RegExp(outcomes[0].available+' / 400'));
   assert.match(await text(),new RegExp('共 '+outcomes[2]+' 题'));
   await p.selectOption('#poolMode','time');
   assert.match(await text(),new RegExp(outcomes[1].R+' / 200'));
   await p.selectOption('#poolMode','strict');
   await click('下一题');
   await click('上一题');
   await p.selectOption('#poolFilter','number');
   assert.match(await text(),new RegExp('共 '+outcomes[3]+' 题'));
   await p.selectOption('#poolFilter','opposite');
   assert.match(await text(),new RegExp('共 '+outcomes[4]+' 题'));
   await p.selectOption('#poolFilter','control');
   assert.match(await text(),/共 30 题/);
   await p.selectOption('#poolFilter','proof');
   await p.selectOption('#poolId','487');
   assert.match(await text(),/单份覆盖所有引处/);
   if(index)assert.ok((await p.locator('mark:visible').count())>0);
   else assert.equal(await p.locator('.reading').count(),0);
   await click('看原先三份材料');
   assert.equal(await p.locator('#keyword').inputValue(),'#487');
   await click('查看这题的合读与补长');
   assert.equal(await p.locator('#poolId').inputValue(),'487');
   await p.selectOption('#poolFilter','longer');
   assert.match(await text(),/处用到了补长的文字/);
   await click('2023–24 主检验');
   await p.selectOption('#poolFilter','opposite');
   await p.selectOption('#poolFilter','longer');
   await p.selectOption('#poolId','179');
   if(index)assert.ok((await p.locator('mark:visible').count())>0);
   await click('2022 复验');
   await click('逐题对照');
   await p.selectOption('#filter','newProof');
   await p.selectOption('#group','risk');
   assert.equal(await p.locator('#bView').inputValue(),'add');
   await click('证据核读');
   assert.match(await text(),/撤掉关键句/);
   await click('看抽查题');
   assert.match(await text(),/共 48 条/);
   if(index) assert.ok(await p.locator('.reading').count()>0);
   await click('检查自动拆分与限定条件');
   assert.match(await text(),/按所列事实逐项检查/);
   const original=await p.evaluate(()=>passage('🙂香港二月',[{start:1,end:3}]).querySelector('mark').textContent);
   assert.equal(original,'香港');
   await p.selectOption('#atomView','given');
   await p.selectOption('#atomModel','K');
   await click('下一条');
   await click('上一条');
   await p.selectOption('#atomFilter','place');
   await p.selectOption('#atomFilter','all');
   if(index)assert.match(await text(),/生成的说法与原文位置/);
   await click('查看这条的材料');
   assert.match(await text(),/共 1 条/);
   await click('错因诊断');
   assert.match(await text(),/最多保留/);
   assert.match(await text(),/按材料原题计/);
   await click('证据核读');
   await click('看抽查题');
   await click('下一页');
   await click('上一页');
   await p.selectOption('#filter','all');
   await p.selectOption('#group','risk');
   assert.match(await text(),/共 200 条/);
   await p.fill('#keyword','not-in-data-773578');
   await click('清空筛选');
   await p.selectOption('#group','unknown');
   assert.match(await text(),/共 120 条/);
   await p.selectOption('#bView','redacted');
   await p.locator('.items button').nth(2).click();
   await checkWidth();
   await click('数字专项');
   await p.selectOption('#series','d7oe');
   await p.selectOption('#kind','changed');
   await p.selectOption('#recordsMode','no_then');
   assert.match(await text(),/逐行核对两条记录/);
   if(index){
    assert.equal(await p.locator('.tableview').count(),2);
    await click('下一句');
    await click('上一句');
   }
   await p.setViewportSize({width:375,height:830});
   await checkWidth();
   for(const tab of ['新闻验收','材料够吗','补查效果','合读诊断','证据核读','逐题对照','事实提取','错因诊断','数字专项']){
    await click(tab);
    await checkWidth();
    assert.ok((await text()).length>100);
   }
   assert.deepEqual(remote,[]);
   assert.deepEqual(errors,[]);
   assert.equal(await p.locator('iframe,object,img,svg,form,link,script[src]').count(),0);
   await p.close();
   console.log(index?'local':'anonymous','all tabs, filters, widths, isolation OK');
  }
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
