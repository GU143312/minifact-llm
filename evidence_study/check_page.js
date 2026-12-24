'use strict';
// Optional browser regression, separate from the CPU-only replay.
const {chromium} = require('playwright');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');

async function exercise(page, file, preview) {
  const failures = [];
  page.on('pageerror', error => failures.push(error.message));
  page.on('console', message => {if (message.type()==='error') failures.push(message.text());});
  page.on('request', request => {if (!request.url().startsWith('file:')) failures.push(request.url());});
  await page.goto(pathToFileURL(file).href);
  const outcome = await page.evaluate(async preview => {
    const $ = id => document.getElementById(id);
    const all = selector => [...document.querySelectorAll(selector)];
    const assert = (condition,what) => {if(!condition) throw Error(what);};
    const frame = () => new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
    const select = (id,n,fn) => {
      const s = $(id);
      assert(s.options.length===n,id+' expected '+n+' entries, found '+s.options.length);
      for (let i=0;i<n;i++) {
        s.selectedIndex=i;
        s.dispatchEvent(new Event('change'));
        fn(i);
      }
    };
    const buttons = (id,n,fn) => {
      const list=all('#'+id+' button');
      assert(list.length===n,id+' controls');
      for (const b of list) {
        b.click();
        assert(b.getAttribute('aria-pressed')==='true' && all('#'+id+' [aria-pressed=true]').length===1,id+' selection');
        fn(b);
      }
    };
    const rows = (id,n) => {
      const count=all('#'+id+' tbody tr').length;
      assert(count===n,id+' expected '+n+' rows, found '+count);
    };
    const active = name => {
      assert(!$(name).hidden,name+' not displayed');
      assert(all('main section:not([hidden])').length===1,name+' other panels visible');
      const s = $(name).innerText;
      assert(!/undefined|NaN|\bnull\b|\[object Object\]|Infinity/.test(s),'unfilled text in '+name);
      assert(document.documentElement.scrollWidth<=innerWidth,name+' horizontal overflow at '+innerWidth);
    };
    const summary = {width:innerWidth};
    assert(all('nav a').length===7,'navigation length');
    for(const a of all('nav a')) {
      const name=a.hash.slice(1);
      a.click();
      await frame();
      assert(a.getAttribute('aria-current')==='page',name+' navigation');
      active(name);
      let count=0;
      const verify=()=>{active(name);count++;};
      if(name==='audit') {
        select('panel',5,()=>buttons('focus',10,verify));
        rows('three',2);
        select('basePanel',2,()=>select('baseDirection',3,()=>{
          rows('baseTable',3);
          const totals=all('#baseTable tbody tr').map(row=>{
            const parts=[...row.querySelectorAll('td')].map(cell=>Number(cell.textContent));
            assert(parts[0]===parts.slice(1).reduce((s,x)=>s+x,0),'material codes must sum to total');
            return parts[0];
          });
          assert(totals[2]<=Math.min(totals[0],totals[1]),'invalid intersection');
          verify();
        }));
        select('rateLabel',2,()=>select('rateKind',2,()=>{
          rows('rateTable',3);
          for(const i of [1,2]) {
            const total=all('#rateTable tbody tr').reduce((s,row)=>{
              const m=row.children[i].textContent.match(/^(\d+) \/ (\d+)（([\d.]+)%）$/);
              assert(m && (100*Number(m[1])/Number(m[2])).toFixed(1)===m[3],'conditional rate');
              return s+Number(m[2]);
            },0);
            assert(total===200,'missing outcome from risk group');
          }
          verify();
        }));
        if (!preview || !$('numericBlock').hidden) {
          assert(!$('numericBlock').hidden,'numeric cross-tab missing');
          select('numbersGroup',2,()=>select('numbersDirection',2,()=>{
            rows('numbersTable',5);verify();
          }));
        }
        if(!preview || !$('pieceBlock').hidden) {
          assert(!$('pieceBlock').hidden,'piece block missing');
          select('editGroup',10,i=>select('editModel',2,()=>{
            rows('pieceSummary',i<5?5:3); verify();
          }));
        }
      }
      if(name==='lab' || name==='reference') {
        const lab = name==='lab';
        const scenario = () => {
          const sentence = $(lab?'statement':'refClaim').innerText;
          const seen = new Set();
          buttons(lab?'evidence':'variants',3,b=>{
            assert(sentence && $(lab?'statement':'refClaim').innerText===sentence,'claim change');
            const verdict = lab?b.dataset.y:b.dataset.v;
            const result = $(lab?'equation':'checkData').innerText;
            assert(result.includes(({T:'支持',F:'反驳',U:'不足'})[verdict]),'incorrect verdict '+verdict);
            seen.add($(lab?'records':'refData').innerText);
            verify();
          });
          assert(seen.size===3,'observation table did not change for '+sentence);
        };
        if(lab) {rows('controls',6);select('kind',12,()=>select('example',10,scenario));}
        else select('pair',15,scenario);
      }
      if(name==='news') {
        select('cohort',2,i=>{
          rows('newsTable',9);
          assert($('limitBlock').hidden===!!i,'upper bound panel state');
          if(i===0){
            assert($('upperBound').textContent.includes('73.5%'),'numeric bound');
            const ids=new Set();
            select('taskItem',36,()=>{assert([1,2].includes(all('#taskView tbody tr').length),'task rows');ids.add($('taskItem').value);verify();});
            $('taskNext').click();assert($('taskItem').selectedIndex===0,'forward wrap');
            $('taskBack').click();assert($('taskItem').selectedIndex===35,'backward wrap');
            assert(ids.size===36,'missing follow-up entry');
            select('taskGroup',4,j=>select('taskDirection',5,k=>{
              const counts=[[36,19,8,7,2],[13,7,2,3,1],[7,3,3,1,0],[16,9,3,3,1]];
              assert($('taskItem').length===counts[j][k],'follow-up count');
              verify();
            }));
            select('limitMethod',9,()=>{
              const controls=all('#toggles button');
              assert(controls.length===3,'upper bound switches');
              for(const idx of [0,1,0,2,0,1,0,2]){
                controls[idx].click();rows('upperBound',3);
                const body=all('#upperBound tbody tr');
                assert(Number(body[1].children[1].textContent)>=Number(body[0].children[1].textContent),'invalid ceiling');
                verify();
              }
              assert(all('#toggles [aria-pressed=true]').length===3,'not reset');
            });
          }
          if(!preview || !$('queryBlock').hidden) {
            assert(!$('queryBlock').hidden,'query check missing');
            assert($('indexGroup').parentElement.hidden===!!i,'index selection state');
            const checkIndex=()=>select('indexModel',2,()=>{rows('indexResult',8);verify();});
            if(i===0)select('indexGroup',5,checkIndex);else checkIndex();
          }
          assert($('coverageGroup').parentElement.hidden===!!i,'group selector state');
          assert($('prospect').hidden===!!i,'lost cases state');
          if(i===0) {
            select('coverageGroup',3,verify);
            $('prospect').open=true;
            rows('opportunity',5);
            select('fixScope',4,j=>{
              rows('prospectScore',2);
              assert(all('#prospectScore tbody tr')[0].children[1].textContent===[258,294,327,348][j]+' / 400','joint ceiling');
              verify();
            });
            $('prospect').open=false;
          }
          select('newsModel',2,()=>{
            rows('ablation',6);rows('provenance',i===0?2:0); verify();
          });
        });
      }
      if(name==='series') {
        rows('real',5); rows('limits',4);
        select('seriesModel',2,()=>{rows('factorial',8);verify();});
        if(!preview || !$('boundBlock').hidden) {
          assert(!$('boundBlock').hidden,'year comparison missing');
          select('sourceSeries',2,()=>{rows('newResult',4); verify();});
        }
      }
      if(name==='revisions') {
        select('checkChoice',12,i=>{
          assert(!!document.querySelector('#pairedText .conflict')===[0,3,7].includes(i),'veto mismatch');
          verify();
        });
        select('safeChoice',26,i=>{
          assert(!!document.querySelector('#safeText .conflict')===[3,5,7,11,15,25].includes(i),'guard demonstration');
          verify();
        });
        if(!preview || !$('guardReport').hidden) {
          assert(!$('guardReport').hidden,'guard transfer missing');
          select('guardSet',5,()=>select('guardModel',2,()=>{rows('guardTable',3); verify();}));
        }
        if(!preview || !$('revisionBlock').hidden) {
          assert(!$('revisionBlock').hidden && !$('carryBlock').hidden,'revision block missing');
          select('editTopic',6,()=>{rows('editResult',7);rows('carry',3);verify();});
        }
      }
      if(name==='tool') {
        const value=(id,val)=>{
          $(id).value=val;
          $(id).dispatchEvent(new Event('change',{bubbles:true}));
        };
        const result=code=>{
          assert($('calculation').className==='answer_'+code,'unexpected calculation '+$('calculation').innerText);
          assert($('liveOutcome').className==='answer_'+code && $('liveOutcome').innerText,'stale live answer');
          verify();
        };
        for(let i=0;i<13;i++){
          value('preset',i===12?'custom':String(i));
          result('TFUUTUFUUTTTU'[i]);
        }
        value('preset','0');
        value('operation','relative');result('F');
        value('expect','25.0');result('T');
        value('baseYear','2017');result('U');
        $('resetTool').click();result('T');
        value('comparable','no');result('U');
        value('comparable','yes');result('T');
        value('row1scope','household');result('U');
        value('row1scope','');result('T');
        value('row0value','1/0');result('U');
        value('row0value','40/2');result('T');
        $('clearRows').click();result('U');
        $('resetTool').click();result('T');
        value('yearSource','relative');result('U');
        assert($('targetLabel').hidden && $('baseLabel').hidden && !$('yearGuide').hidden,'switch calendar mode');
        value('spoken','2022');value('targetLag','1');result('U');
        value('baseAnchor','target');value('baseLag','3');result('T');
        assert($('calendarText').textContent.includes('2021 − 3 = 2018'),'last year as anchor');
        value('baseAnchor','spoken');result('U');
        assert($('calendarText').textContent.includes('2022 − 3 = 2019'),'speech year as anchor');
        value('baseLag','1');result('U');
        assert($('calendarText').textContent.includes('起点必须早于'),'bad period');
        value('baseAnchor','explicit');result('T');
        assert(!$('baseLabel').hidden && $('baseLag').disabled,'absolute base');
        value('spoken','');result('U');
        value('yearSource','unknown');result('U');
        assert($('yearGuide').hidden && $('baseLabel').hidden && $('targetLabel').hidden,'suppress stale years');
        value('yearSource','manual');result('T');
        value('preset','6');value('compareOp','ge');result('T');
        assert($('spoken').value==='' && $('baseAnchor').value==='' && $('baseLag').value==='','reset dates');
        value('yearSource','relative');value('spoken','2023');value('targetLag','2');result('T');
        assert($('baseAnchor').disabled && $('baseLag').disabled,'level has no base year');
        value('spoken','2022');result('U');
        value('yearSource','manual');result('T');
        value('row1year','2021');value('row1value','99');result('U');
        value('preset','localized');result('T');
        assert($('notations').open && $('notationHint').textContent.includes('18.75'),'missing decimal hint');
        value('row0value','18.8');result('F');
        value('queryNotation','plain');result('U');
        assert($('notations').dataset.invalid==='true','invalid grouping not explained');
        value('queryNotation','grouped');result('U');
        value('queryNotation','comma');result('F');
        value('row0value','18,7');result('U');
        value('row0notation','comma');result('T');
        value('row0value','18.700.000');value('row0unit','USD');result('T');
        value('row0notation','grouped');result('U');
        value('row0value','18,700,000');result('T');
        value('row0value','18,800,000');result('F');
        value('preset','0');result('T');
        assert(!$('notations').open && $('row0notation').value==='plain' && $('notationHint').textContent==='',
          'stale number format after changing examples');
        $('liveOutcome').click();
        assert(location.hash==='#tool','jump lost the tool');
      }
      summary[name]=count;
    }
    location.hash='unrecognized';
    await frame(); active('audit');
    return summary;
  },preview);
  assert.deepEqual(failures,[]);
  return outcome;
}

(async()=>{
  const file = process.argv[2] || path.resolve(__dirname,'../reports/evidence_20261214/inspection.html');
  const browser=await chromium.launch({headless:true,executablePath:process.env.MINIFACT_BROWSER || undefined});
  try {
    for (const width of [1360,390,320]) {
      const page = await browser.newPage({viewport:{width,height:940},offline:true});
      console.log(await exercise(page,file,process.argv.includes('--preview')));
      await page.close();
    }
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
