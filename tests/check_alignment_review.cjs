/* Read the actual blank material. For save, import and export use only a synthetic packet. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');
const root = process.argv[2] || path.join(process.env.MINIFACT_HOME || 'E:/MiniFact-LLM-runtime',
                                           'experiments','alignment_20261216','review','blind');
(async()=>{
  const b = await chromium.launch({headless:true,executablePath:process.env.MINIFACT_BROWSER ||
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
  let requests=0, errors=0, count=0, roundtrips=0;
  const batches={};
  try {
    for(const width of [320,1180])for(const side of ['A','B']){
      const p = await b.newPage({offline:true,viewport:{width,height:810}});
      p.on('request',r=>{if(!r.url().startsWith('file:'))requests++});
      p.on('pageerror',()=>errors++);
      const file=path.join(root,side,'index.html');
      await p.goto(pathToFileURL(file).href);
      const items=await p.evaluate(()=>data.groups.pilot.items.map(r=>[r.id,r.batch,Object.keys(r).sort()]));
      assert.equal(items.length,20);
      for(const [,,keys] of items)assert.deepEqual(keys,['batch','context','evidence','id','text']);
      batches[side]=items.map(r=>r[0]);
      assert.ok(await p.evaluate(()=>!sum() && data.reviewer===document.querySelector('#role').textContent.slice(-1)));
      assert.equal(await p.locator('#batch option').count(),4);
      for(let i=0;i<4;i++){
        await p.selectOption('#batch',String(i));
        assert.equal(await p.locator('#jump option').count(),5);
        for(let j=0;j<5;j++){
          await p.selectOption('#jump',String(j));
          assert.equal(await p.evaluate(()=>item().id),items[i*5+j][0]);
          assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth+1
            &&document.body.textContent.includes(item().text)&&item().evidence.every(e=>$('evidence').textContent.includes(e.answer))
            &&!document.querySelector('input:checked')&&!$('reason').value&&!$('origin').value));
          count++;
        }
      }
      const raw=fs.readFileSync(file,'utf8');
      const fake=JSON.parse(await p.locator('#packet').textContent());
      fake.version='TEST ONLY';
      fake.key='temporary-verification-'+side;
      fake.groups.pilot.items.forEach((v,n)=>{
        v.text='Fictional test item '+n;
        v.evidence=[{question:'',answer:'Sample material.'}];
      });
      await p.goto("about:blank");
      await p.setContent(raw.replace(/(<script type="application\/json" id="packet">)[\s\S]*?(<\/script>)/,
                               (_,start,end)=>start+JSON.stringify(fake)+end));
      assert.equal(await p.evaluate(()=>data.version),'TEST ONLY');
      await p.click('#submit');
      assert.ok((await p.locator('#backup').innerText()).includes('至少完成一条'));
      await p.check('input[value="support"]');
      await p.fill('#reason','Fictional verification only');
      await p.click('#next');
      assert.ok((await p.locator('#notice').innerText()).includes('证据'));
      await p.check('input[name="ref"]');
      await p.click('#next');
      assert.equal(await p.evaluate(()=>sum()),1);
      await p.click('#submit');
      assert.ok((await p.locator('#backup').innerText()).includes('填写方式'));
      await p.selectOption('#origin','exposed');
      const save = async id=>{
        const [f] = await Promise.all([p.waitForEvent('download'),p.click(id)]);
        const payload=fs.readFileSync(await f.path());
        assert.ok(f.suggestedFilename().startsWith('MiniFact_basis20_'+side));
        await f.delete();
        return payload;
      };
      const backup=await save('#export');
      const output=JSON.parse(await save('#submit'));
      assert.equal(output.delivery,'return');
      assert.equal(output.version,'TEST ONLY');
      assert.equal(output.pages.pilot.origin,'exposed');
      assert.equal(Object.keys(output.pages.pilot.answers).length,1);
      assert.equal(JSON.parse(backup).delivery,'backup');
      const upload=buffer=>p.setInputFiles('#file',{name:'test.json',mimeType:'application/json',buffer});
      await upload(Buffer.from(JSON.stringify({...output,reviewer:side==='A'?'B':'A'})));
      await p.waitForFunction(()=>$('backup').textContent.includes('未导入'));
      p.once('dialog',x=>x.accept());
      await upload(backup);
      await p.waitForFunction(()=>$('backup').textContent.includes('已导入'));
      assert.equal(await p.evaluate(()=>sum()),1);
      roundtrips++;
      await p.close();
    }
  } finally {await b.close()}
  assert.ok(batches.A.every((id,i)=>id!==batches.B[i]));
  assert.deepEqual([...batches.A].sort(),[...batches.B].sort());
  assert.equal(requests+errors,0);
  console.log(JSON.stringify({blank_views:count,synthetic_roundtrips:roundtrips,requests,errors}));
})().catch(e=>{console.error(e.message);process.exitCode=1});
