/* Inspect the local-only reader without logging any article, claim, note or answer text. */
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const path = require('node:path');
const {chromium} = require('playwright');
const file = process.argv[2] || path.join(process.env.MINIFACT_HOME || 'E:/MiniFact-LLM-runtime',
                                          'experiments','alignment_20261216','review','index.html');
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.MINIFACT_BROWSER ||
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
  let offline=true, errors=0, tests=0;
  try {
    for (const width of [1180, 320]) {
      const p=await browser.newPage({offline:true,viewport:{width,height:820},colorScheme:width===320?'dark':'light'});
      p.on('request',r=>{if(!r.url().startsWith('file:'))offline=false});
      p.on('pageerror',()=>{errors++});
      await p.goto(pathToFileURL(file).href);
      const sizes=await p.evaluate(()=>db.views.map(v=>v.rows.length));
      assert.deepEqual(sizes,[304,577,900,540,1728,1440,480,66,779,646,59,1150,600,720,1440,230,672]);
      for(let i=0;i<sizes.length;i++){
        await p.selectOption('#set',String(i));
        const variants=await p.locator('#variant option').evaluateAll(a=>a.map(x=>x.value));
        if(i===0){
          assert.deepEqual(await p.evaluate(()=>[
            rows.filter(r=>r.prior).length,rows.filter(r=>r.prior===false).length,
            rows.filter(r=>r.excerpt).length,rows.filter(r=>r.basis==="U").length,
            rows.filter(r=>r.truth==="T"&&r.additional==="F").length,
            rows.filter(r=>r.truth==="T"&&r.additional==="F"&&r.basis==="T").length
          ]),[60,244,144,240,39,6]);
          assert.ok(await p.locator('#why').evaluate(e=>e.textContent.includes('单个 Agent')));
          const filters=await p.locator('#filter option').allTextContents();
          for (const group of ['有支持仍被评分判假 · 6','有反证仍被评分判真 · 3','评分错题 · 缺材料 · 54',
                               '评分错题 · 缺范围或关系 · 31','评分错题 · 含数字标记 · 13']){
            assert.ok(filters.includes(group),group);
          }
        }
        if(i===6){
          assert.deepEqual(variants,['full','key','gap','restored','auto']);
          assert.ok(await p.locator('#twin').isVisible());
          const before=await p.evaluate(()=>[rows[index].pair,rows[index].short,rows[index].truth]);
          await p.click('#twin');
          const after=await p.evaluate(()=>[rows[index].pair,rows[index].short,rows[index].truth]);
          assert.ok(before[0]===after[0] && before[1]!==after[1] && before[2]!==after[2]);
          for(const v of variants){
            await p.selectOption('#variant',v);
            assert.equal(await p.evaluate(()=>rows[index].short),after[1]);
            assert.equal(await p.evaluate(()=>rows.length),96);
          }
        }else if(i===7){
          assert.deepEqual(variants,['original','extended','only']);
          assert.ok(!await p.locator('#twin').isVisible());
          for (const v of variants){
            await p.selectOption('#variant',v);
            assert.equal(await p.evaluate(()=>rows.length),v==='only'?18:24)
          }
        }else if(i===11){
          assert.deepEqual(variants,['original','changed','incomplete','changed_gap','equivalent']);
          const original=await p.evaluate(()=>rows[index].short);
          for(const v of variants){
            await p.selectOption('#variant',v);
            assert.equal(await p.evaluate(()=>rows.length),v==='equivalent'?50:275);
            assert.equal(await p.evaluate(()=>rows[index].short),original);
            if(v==='equivalent')assert.ok((await p.locator('#claim mark').count())>=2);
          }
        }else if(i===15){
          assert.deepEqual(variants,['original','changed','incomplete','changed_gap','equivalent']);
          const first=await p.evaluate(()=>rows[index].short);
          for(const v of variants){
            await p.selectOption('#variant',v);
            assert.equal(await p.evaluate(()=>rows.length),v==='equivalent'?10:55);
            assert.ok((await p.locator('#votes').innerText()).includes('原程序 B'));
            assert.ok(!(await p.locator('#votes').innerText()).includes('3B'));
            if(v==='changed'){
              assert.equal(await p.evaluate(()=>rows[index].short),first);
              assert.deepEqual(await p.evaluate(()=>[rows.filter(r=>r.vote==='F').length,
                    rows.filter(r=>r.base==='F').length]),[53,46]);
              assert.ok(await p.locator('#claim mark').count());
            }
          }
        }else if(i===16){
          const target={plain_true:"T",plain_false:"F",gap_true:"U",gap_false:"U",
            narrow:"U",whole:"T",rewrite_true:"T",rewrite_false:"F"};
          assert.deepEqual(variants,Object.keys(target));
          const first=await p.evaluate(()=>rows[index].short);
          for (const v of variants){
            await p.selectOption('#variant',v);
            const detail=await p.evaluate(()=>[rows[index].short,rows.length,new Set(rows.map(x=>x.short)).size,
                     [...new Set(rows.map(x=>x.truth))],rows.filter(r=>r.rules&&r.original3).length]);
            assert.deepEqual(detail,[first,84,84,[target[v]],84]);
            assert.equal(await p.locator('#claim mark').count(),v==='whole'||v==='narrow'?1:0);
            const strip=await p.locator('#votes').innerText();
            assert.ok(strip.includes('三问') && strip.includes('纯规则') && strip.includes('修订后'));
          }
        }else if(i===12){
          assert.deepEqual(variants,['forward','reverse','missing']);
          const before=await p.evaluate(()=>[rows[index].pair,rows[index].truth]);
          await p.click('#twin');
          const after=await p.evaluate(()=>[rows[index].pair,rows[index].truth]);
          assert.ok(before[0]===after[0]&&before[1]!==after[1]);
          for (const v of variants){
            await p.selectOption('#variant',v);
            assert.equal(await p.evaluate(()=>rows.length),200);
            assert.equal(await p.locator('.refs .selected').count(),v==='missing'?0:1);
          }
        }else{
          if(i===8||i===9){
            await p.locator('#why summary').click();
            assert.ok(await p.locator('#why details .raw').isVisible());
            assert.equal(await p.evaluate(()=>get('why').querySelector('details .raw').textContent),await p.evaluate(()=>rows[index].seed))
          }
          assert.equal(variants.length,0);
          assert.ok(!await p.locator('#twin').isVisible())
        }
        for(const v of variants.length?variants:[null]){
        if(v)await p.selectOption('#variant',v);
        const ids=await p.locator('#filter option').evaluateAll(a=>a.map(x=>x.value));
        for(const id of ids){
          await p.selectOption('#filter',id);
          const check=async()=>{
            const flags=await p.evaluate(()=>{
              const x=rows[index];
              return [
                get('claim').textContent===x.text,
                conditions[+get('filter').value][1](x),
                get('key').textContent===x.id,
                [...document.querySelectorAll('.refs .raw')].map(p=>p.textContent).join(' ')===db.texts[x.material].join(' '),
                document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,
                !/undefined|NaN/.test(get('votes').innerText),
                !document.querySelector('#claim script, #evidence script')
              ];
            });
            assert.deepEqual(flags,Array(7).fill(true),JSON.stringify({i,id,width,flags}));
            tests++;
          };
          await check();
          if(await p.locator('#next').isEnabled()){
            await p.click('#next');
            await check();
            await p.click('#prev');
            assert.ok(await p.locator('#prev').isDisabled());
          }
        }
        }
      }
      await p.close();
    }
  } finally {await browser.close()}
  assert.ok(offline && !errors);
  console.log(JSON.stringify({tests,offline,errors}));
})().catch(e=>{console.error(e.message);process.exitCode=1});
