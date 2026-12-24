// Optional offline test of the self-contained reader. Run with Node and Playwright installed.
const { chromium } = require('playwright')
const { pathToFileURL } = require('node:url')
const path = require('node:path')
const assert = require('node:assert/strict')

async function verify(page, file) {
  await page.goto(pathToFileURL(file).href)
  await page.waitForSelector('#results .measure')
  const checks=await page.evaluate(()=>{
  const must=(cond,context)=>{if(!cond)throw Error(context)}
  const ref=id=>document.getElementById(id)
  const data=JSON.parse(ref('data').textContent)
  const clickSel=(k,v)=>{ref(k).value=v;ref(k).dispatchEvent(new Event('change'))}
  let comparisons=0, questions=0, citations=0, intervals=0, joint=0
  for (const [panel,expected] of Object.entries({main:4,extra:2,binary:4,nei:4})){
   document.querySelector('[data-key="'+panel+'"]').click()
   for(const a of Array.from(ref('base').options))for(const b of Array.from(ref('candidate').options)){
    clickSel('base',a.value); clickSel('candidate',b.value)
    const res=ref('results')
    must(res.querySelectorAll('.measure').length===expected,'fields '+panel)
    must(!/undefined|NaN|Infinity|null/.test(res.textContent),'undefined '+panel+' '+a.value+' '+b.value)
    const limits=res.querySelectorAll('#boundary tbody tr')
    const expectedLimits=data.limits[panel]
    must(limits.length===(expectedLimits?5:0),'threshold coverage')
    for(const [i,limit] of [...limits].entries()){
     const z=Object.values(expectedLimits)[i]
     must(limit.cells[1].textContent.startsWith(z.upper+'/') && limit.cells[3].textContent===(z.safe_upper??'无解').toString(),'bound')
    }
    const printed=res.querySelectorAll('.ci tbody tr')
    const paired=data.intervals[panel]?.[a.value+'-'+b.value]
    must(printed.length===(paired?expected:0),'intervals '+panel)
    if(paired){
      must(printed[0].textContent.includes((100*Object.values(paired.row)[0][0]).toFixed(1).replace('-0.0','0.0')),'interval sign')
      intervals++
    }
    const q=data.joint[panel]?.[b.value]
    if(q!==undefined){must(res.textContent.includes('有 '+q+' 条'),'matched evidence');joint++}
    const pairs=[...res.querySelectorAll('em')].map(e=>e.innerText.trim().split(' · ')[0])
    for(const [side,k] of [a.value,b.value].entries()){
     const t=data.labels[panel],n=t.length,Y=t.filter(r=>r.y==='S'),N=t.filter(r=>r.y==='R')
     const ct=(s,fn)=>s.filter(fn).length
     let stats=panel==='nei'?[ct(t,r=>r[k]==='I'),ct(t,r=>r[k]==='S'),ct(t,r=>r[k]==='R'),ct(t,r=>['S','R'].includes(r[k]))].map(x=>x+'/'+n):[ct(N,r=>r[k]==='S')+'/'+N.length,ct(N,r=>r[k]!=='R')+'/'+N.length]
     if(Y.length)stats=[ct(t,r=>r[k]===r.y)+'/'+n,...stats,ct(Y,r=>r[k]==='R')+'/'+Y.length]
     must(stats.every((w,i)=>w===pairs[i*2+side]),'arithmetic '+panel+' '+k)
    }
    comparisons++
   }
  }
  must(intervals===9&&comparisons===892,'panel coverage')
  for(const judge of ['C','D'])for(const level of ['0','2','3']){
    clickSel('judge',judge); clickSel('votes',level)
    const v=ref('voting')
    must(!/undefined|NaN/.test(v.textContent),'vote labels')
    if(level==='0'){
      const values=[...v.querySelectorAll('td')].map(t=>t.textContent.split(' · ')[0])
      const expected=['no_vote','minority_or_half','majority'].flatMap(k=>{
        const group=data.voting[k]
        return ['kept','both'].map(s=>group[judge][s]+'/'+group.n)
      })
      must(values.length===6&&values.every((x,i)=>x===expected[i]),'vote subgroups')
    }else must(v.innerText.includes(level==='2'?'2 / 55':'0 / 13'),'reading')
  }
  for (const id of ['direction','length','votes','judge'])for(const b of ref(id).options){
   clickSel(id,b.value);must(!/undefined|NaN|Infinity/.test(ref('cross').innerText+ref('compete').innerText),'control '+id)
  }
  for(const [k,expected] of Object.entries({'':39,NUY:36,N:13,U:7,Y:16,D:3})){
   clickSel('type',k);must(ref('list').children.length===expected,'subset '+k)
  }
  ref('clear').click()
  for(const [k,expected] of Object.entries({'':39,direct:7,needs:16,open:16,conflict:3,none:1})){
   clickSel('filter',k);must(ref('list').children.length===expected,'filter '+k+' '+ref('list').children.length)
  }
  ref('clear').click()
  for(const item of data.cards){
   const out=ref('detail')
   must(out.innerText.includes(item.prompt)&&out.innerText.includes(item.id)&&out.innerText.includes(item.title),'missing question '+item.id)
   must(out.querySelectorAll('.src').length===item.citations.length && out.querySelectorAll('td').length===10,'sources')
   must([...out.querySelectorAll('a')].every(a=>a.href.startsWith('https://')&&a.rel.includes('noopener')),'source link')
   citations+=item.citations.length
   questions++
   ref('next').click()
  }
  must(questions===39&&citations===61&&ref('next').disabled,'eof')
  ref('prev').click();must(ref('detail').innerText.includes(data.cards.at(-2).id),'prev')
  let pairDisplays=0
  for(const v of ['D','C'])for(const a of ['X','AB','BA']){
    clickSel('bindModel',v)
    clickSel('bindInput',a)
    data.probes.items.forEach((row,i)=>{
      clickSel('bindCase',String(i))
      const out=ref('bindDisplay')
      must(!/NaN|undefined/.test(out.innerText),'invalid grid value')
      must(out.querySelectorAll('td').length===6,'six variants')
      must(out.querySelector('a').hash==='#r'+row.source,'anchored attribution')
      must(out.querySelector('details').textContent.includes(row.values[0]),'number from cited note')
      pairDisplays++
    })
  }
  must(pairDisplays===114,'missing probe')
  return {comparisons,questions,citations,pairDisplays,intervals,joint}
  })
  console.log(checks)
  await page.locator('[data-key="main"]').click()
  await page.locator('#boundary summary').click()
  assert.match(await page.locator('#boundary tbody').innerText(),/287\/400/)
  await page.locator('#boundary summary').click()
  await page.fill('#query','nothingXYZ');assert.equal(await page.locator('#list button').count(),0)
  await page.fill('#query','年薪');assert.match(await page.locator('#detail').innerText(),/590146/)
  await page.locator('#clear').click()
  await page.goto(pathToFileURL(file).href+'#r05e59f')
  await page.waitForFunction(()=>document.getElementById('query').value==='05e59f')
  assert.equal(await page.locator('#list button').count(),1)
  for(const width of [320,360,392,500,631,768,930,1100,1440]){
   await page.setViewportSize({width,height:850})
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'horizontal overflow at '+width)
  }
  console.log('hash, keyword, screens 320-1440 passed')
}

async function main() {
  const file = path.resolve(process.argv[2] || path.join(__dirname, '../reports/retrieval_20261215/inspection.html'))
  const options = process.env.EDGE_PATH ? {executablePath: process.env.EDGE_PATH} : {}
  const browser = await chromium.launch({headless:true, ...options})
  try {
    const page = await browser.newPage({viewport:{width:1100,height:800}, offline:true})
    const network = [], errors = []
    page.on('request', r => { if (!r.url().startsWith('file:')) network.push(r.url()) })
    page.on('pageerror', e => errors.push(e.message))
    await verify(page, file)
    assert.deepEqual(network, [])
    assert.deepEqual(errors, [])
    console.log('offline and error checks passed')
  } finally {
    await browser.close()
  }
}
main().catch(e => {console.error(e); process.exitCode = 1})
