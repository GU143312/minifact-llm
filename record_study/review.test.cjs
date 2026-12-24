// Validate a synthetic questionnaire only. No simulated answers are kept for real questions.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.MINIFACT_CHROME||undefined,
        args:['--disable-gpu','--disable-sync','--disable-background-networking']});
 try{
  const root=path.resolve(process.argv[2]);
  assert.ok(path.basename(root).startsWith('fixture_'));
  for(const role of ['A','B']){
   const p=await browser.newPage({offline:true});p.setDefaultTimeout(6000);
   const errs=[];
   p.on('pageerror',e=>errs.push(e.message));
   p.on('request',r=>{if(!r.url().startsWith('file:'))errs.push('remote request')});
   await p.goto(pathToFileURL(path.join(root,role+'.html')).href);
   const f=await p.evaluate(()=>JSON.parse(document.querySelector('#form').textContent));
   assert.ok(f.items.every(x=>x.text==='示例题</script><img src=x>'));
   assert.deepEqual(Object.keys(f).sort(),['form','items','role','schema']);
   assert.equal(f.role,role);
   assert.equal(await p.locator('img,script[src]').count(),0);
   const button=t=>p.getByRole('button',{name:t,exact:true});
   const click=async t=>await button(t).click();
   assert.ok(await button('导出核读结果').isDisabled());
   await click('支持');
   await p.fill('#reason','第一段材料写明了关键事实。');
   await p.locator('[data-source="0"]').evaluate(el=>{
      const r=document.createRange();r.setStart(el.firstChild,2);r.setEnd(el.firstChild,6);
      const s=window.getSelection();s.removeAllRanges();s.addRange(r)
   });
   await click('引用选中文字');
   assert.ok((await p.locator('main').innerText()).includes('已引用材料 1'));
   const save=async t=>{
    const [file]=await Promise.all([p.waitForEvent('download'),click(t)]);
    const name=path.join(root,role+t+'.json');
    await file.saveAs(name);return name
   };
   const progress=await save('下载进度');
   await p.reload();
   assert.match(await p.locator('main').innerText(),/已完成 1 \/ 12/);
   p.once('dialog',dialog=>dialog.accept());
   await p.locator('input[type=file]').setInputFiles(progress);
   await p.waitForFunction(()=>document.querySelector('input[type=file]').files.length===0);
   for(let i=1;i<12;i++){
    await click('证据不足');
    await p.fill('#reason','虚构输入无法判断。');
    if(i!==11)await click('下一条')
   }
   assert.ok(await button('导出核读结果').isDisabled());
   await p.selectOption('#process','other');
   await save('导出核读结果');
   await p.setViewportSize({width:375,height:820});
   assert.ok(await p.evaluate(()=>document.body.scrollWidth<=innerWidth+1));
   assert.deepEqual(errs,[]);
   await p.close();
   console.log(role,'excerpt, storage, import, controls and download validated')
  }
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
