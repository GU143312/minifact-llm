'use strict';
const db=JSON.parse(document.getElementById('records').textContent);
const local=Boolean(db.raw);
const app=document.querySelector('#app');
let view='overview',split='recent',material='aligned',model='X',compare='literal',base='D',group='balanced',filter='all',domain='all',search='',page=0,active=null;
let numericCase='original',numericSeries='all',period='full',numericId=0;
const ms={literal:'词项检索',semantic:'语义重排',aligned:'条件匹配',expanded:'扩大检索',add:'按需补查',given:'指定出处',wrong:'其他题的材料',redacted:'遮除判断句'};
const classifiers={X:'选定方案 X',D:'3B 原直判 D',L:'4B 中文直判',K:'4B 条件核查',B:'多语言模型 · 微调前',T:'多语言模型 · 微调后',Q:'4B 读数分类 Q',G:'文字与推断 G',F:'联合分类 F',J:'微调加拦截 J',M:'加权组合 M'};
const labels={S:'支持',R:'反驳',U:'不足',I:'无效',C:'冲突'};
const parts={balanced:'真假主组',risk:'额外反例',unknown:'原生不足'};
const flags={all:'所有判断',correct:'答对',incorrect:'答错',strict:'假判真',missed:'未检出',fp:'真判假',win:'错改对',loss:'对改错',review:'首次逐项核读',swap:'补查换了材料'};
const vis={overview:'新闻验收',coverage:'材料够吗',recovery:'补查效果',pooling:'合读诊断',retrieval:'证据核读',atoms:'事实提取',diagnostics:'错因诊断',numbers:'数字专项',cases:'逐题对照'};
const kinds={original:'发布原句',changed:'一处错值'};
const conditions={full:'完整记录',basis:'等价基点',no_now:'删本期',no_then:'删参照期'};
const series={all:'全部指数',l55o:'CPIH 同比',l59c:'CPIH 环比',d7g7:'CPI 同比',d7oe:'CPI 环比'};
const riskTitles={strict:'假判真',missed:'未检出',fp:'真判假',extra_strict:'额外假判真',extra_missed:'额外未检出'};
const el=(tag,cls,...children)=>{const x=document.createElement(tag);if(cls)x.className=cls;for(const a of children.flat()){if(a!=null)x.append(a instanceof Node?a:String(a))}return x};
const box=(c,...a)=>el('div',c,...a),p=(t,k='sub')=>el('p',k,t),h=t=>el('h2','',t),h3=t=>el('h3','',t),card=(...a)=>el('section','card',...a),bold=(s,c='')=>el('strong',c,s);
const pct=(v,n)=>n?(100*v/n).toFixed(2)+'%':'—';
const ratio=(v,n)=>n?v+' / '+n:'—';
const delta=n=>(n>0?'+':'')+n;
const pp=n=>delta((n*100).toFixed(2));
const answer=y=>el('span','pill '+y,labels[y]);
const tag=b=>el('span','pill '+(b?'pass':'fail'),b?'满足':'未满足');
const btn=(label,fn,cls='')=>{const b=el('button',cls,label);b.type='button';b.onclick=fn;return b};
const setAttr=(x,k,v)=>{x.setAttribute(k,String(v));return x};
function select(title,options,current,fn,id){
 const node=el('select');if(id)node.id=id;
 for(const [k,v] of Object.entries(options)){const opt=el('option','',v);opt.value=k;node.append(opt)}
 node.value=current;node.onchange=()=>fn(node.value);return el('label','',title,node)
}
function table(keys,rows,index=-1){
 const hd=el('thead','',el('tr','',keys.map(k=>setAttr(el('th','',k),'scope','col'))));
 return box('table',el('table','',hd,el('tbody','',rows.map((r,i)=>el('tr',i===index?'active':'',r.map(t=>el('td','',t)))))))
}
function meter(label,n,d,cls='',cap=null){
 const fill=el('span',cls);fill.style.width=(d?100*n/d:0)+'%';const t=box('track',fill);
 if(cap!=null){const i=el('i');i.style.left=(100*cap/d)+'%';t.append(i)}
 return box('meter',box('row',label,bold(ratio(n,d)+'　'+pct(n,d))),t)
}
const keyStat=(label,v,txt,style='')=>card(h3(label),box('stat '+style,v),p(txt));
const goto=to=>{view=to;render();window.scrollTo(0,0)};
const at=()=>db.news[split];
const groupRows=(t='balanced')=>at().rows.filter(r=>r.part===t);
const predicate=(r,t)=>r.pred[t[0]][t[1]];
function comparePanel(){
 const rows=groupRows(),bad=rows.filter(r=>r.truth==='R'),good=rows.filter(r=>r.truth==='S'),risk=groupRows('risk'),u=groupRows('unknown');
 function entry(t){
  const count=(list,label)=>list.filter(r=>predicate(r,t)===label).length;
  const right=rows.filter(r=>predicate(r,t)===r.truth).length;
  return [right,count(bad,'S'),bad.length-count(bad,'R'),count(good,'R'),count(risk,'S'),risk.length-count(risk,'R'),count(u,'U')];
 }
 const a=[compare,base],b=[material,model],x=entry(a),y=entry(b);
 let won=0,lost=0;for(const r of rows){const old=predicate(r,a)===r.truth,now=predicate(r,b)===r.truth;won+=Number(now&&!old);lost+=Number(old&&!now)}
 const d=['主组正确','假判真','未检出','真判假','额外假判真','额外未检出','保留不足'];
 return card(box('head',h('固定题目，切换材料和判定器'),btn('逐题看改判',()=>{group='balanced';filter='win';domain='all';search='';page=0;active=null;goto('cases')},'link')),
   p('自由比较只供解释。主验收始终比较条件匹配上的 X 与原先两种输入上的 D。'),
   controls(),table(['指标','对照','观察','变化（条）'],d.map((title,i)=>{
    const diff=y[i]-x[i],n=[400,200,200,200,200,200,120][i];
    return [title,ratio(x[i],n),ratio(y[i],n),bold(delta(diff),!diff?'':((i===0||i===6)===(diff>0)?'ok':'bad'))]})),
   p('主组有 '+won+' 条从错改对，另有 '+lost+' 条从对改错。准确率从 '+pct(x[0],400)+' 变为 '+pct(y[0],400)+'。','note shelf'))
}
function controls(){
 const choose=(k,v)=>{if(k===0)compare=v;if(k===1)base=v;if(k===2)material=v;if(k===3)model=v;if(filter in discover)filter='all';if(k>1&&filter in focusFilters&&filter!=='edited'&&filter!=='different')filter='all';page=0;active=null;render()};
 return box('inputs',select('对照材料',ms,compare,v=>choose(0,v),'aView'),select('对照判定器',classifiers,base,v=>choose(1,v),'aModel'),
   select('观察材料',ms,material,v=>choose(2,v),'bView'),select('观察判定器',classifiers,model,v=>choose(3,v),'bModel'))
}
function overview(main){
 const g=at().gate,x=g.metrics,d=g.comparators,ok=g.numeric_pass;
 const gap=Math.max(0,321-x.correct);
 main.append(box('summary'+(ok?'':' caution'),box('',p('主组准确率','quiet'),box('hero stat',pct(x.correct,400))),
  box('',h(ok?'本批数值达标，仍需独立复核':'本批未通过全部验收条件'),
  p('主组答对 '+ratio(x.correct,400)+'。'+(gap?'距离严格超过 80% 还差 '+gap+' 条。':'已严格超过 80%。')+
  '要同时领先两个基线至少 20 条，至少要答对 '+g.required+' 条。'),
  p('对照 D 是 Qwen2.5-3B 直接判断，X 用 Qwen3.5-4B 的读数和材料特征做'+classifiers[db.choice.model]+'。'),
  p((g.excess.fp?'真判假比允许上限多 '+g.excess.fp+' 条。':'')+'保留现用配置。'))),
  box('grid four',keyStat('假判真',ratio(x.strict,200),'反例被判为支持。绝对上限 20。',x.strict<=20?'ok':'bad'),
  keyStat('未检出',ratio(x.missed,200),'含假判真、不足与无效。上限 30。',x.missed<=30?'ok':'bad'),
  keyStat('真判假',ratio(x.fp,200),'真例被判为反驳。对照后上限 '+g.limits.fp+'。',x.fp<=g.limits.fp?'ok':'bad'),
  keyStat('保留原生不足',ratio(x.unknown_kept,120),'另有 '+x.unknown_s+' 条判支持，'+x.unknown_r+' 条判反驳。')),
  box('grid',card(h('同一批 400 条主张'),meter('词项 · D',d['literal.D'].metrics.correct,400,'other',320),
     meter('条件匹配 · D',d['aligned.D'].metrics.correct,400,'other',320),meter('条件匹配 · X',x.correct,400,'',320),
     p('竖线为 80%。证据不足与无效在这 400 题中都记错。另有 200 条反例专查风险，120 条原生不足单报。')),
    card(h('风险上限取三者中最严值'),p('上限同时考虑绝对要求和两种 D 的实测条数。'),
     table(['风险 / 200','X','上限','结果'],Object.keys(riskTitles).map(k=>[riskTitles[k],x[k],g.limits[k],tag(x[k]<=g.limits[k])])))),
  card(h('同题变化有多大把握'),p('数值为 X 减 D 的百分点。准确率的两种 95% 区间下限都须大于 0。漏检风险的单侧 95% 上界须不大于 0。'),
    box('shelf',table(['对照','改对 / 改错','准确率差','分层重抽','整对重抽'],Object.entries(d).map(([k,t])=>[
      ms[k.split('.')[0]]+' · D',t.moves.gained+' / '+t.moves.lost,pp(t.confidence.delta/400),t.confidence.stratified.map(pp).join(' 至 '),t.confidence.pairs.map(pp).join(' 至 ')]))),
    box('shelf',table(['风险','对照','新增','消除','差值','保守上界','达标'],Object.entries(d).flatMap(([k,t])=>Object.entries(t.risks).filter(([z])=>z!=='fp').map(([z,u])=>[
      riskTitles[z],ms[k.split('.')[0]],u.added,u.removed,pp(u.change),pp(u.limit),tag(u.demonstrated)])))),
    p('上界为正时，现有证据不足以排除风险上升。两个年度组分别验收。')),
  card(box('head',h('答对后，再问有没有依据'),btn('核对材料是否足够',()=>goto('coverage'),'link')),
    p('主组 '+x.correct+' 条答对的题里，有 '+at().grounds.filter(t=>t.part==='balanced'&&t.X===t.truth&&t.verdict===t.X).length+
    ' 条能从条件匹配的两段读出同方向的结论。这是同一 Agent 追加核读的结果，仍需独立复核。')),
  comparePanel(),box('grid',card(h('原生不足保留情况'),p('原生不足是数据集的来源裁决。实际检索材料有时可以回答。'),
    table(['方法','支持','反驳','不足','无效'],[['词项 · D',d['literal.D'].metrics],['条件 · D',d['aligned.D'].metrics],['条件 · X',x]].map(([k,t])=>[k,t.unknown_s,t.unknown_r,t.unknown_kept,t.unknown_i]))),
   card(h('为什么单看正确数不够'),p('只看题面、不给材料也可能答对。到证据页查看同题有没有反证、关键条件是否齐全，及拿走关键句以后是否仍在判真假。'),
   box('shelf',btn('进入证据核读',()=>goto('retrieval'),'link')))))
}

const reasons={S:'足以支持',R:'足以反驳',N:'数字、单位或统计口径',A:'对象、地点或范围',V:'转述、程度或因果',P:'并列事实或关键行为',C:'歧义、冲突或评价',E:'不是同一事件',T:'仅缺时间，偏支持',D:'仅缺时间，偏反驳'};
const years={same:'只写记录年',multiple:'写出多个年份，含记录年',absent:'未检出四位年份加“年”',different:'只写其他年份'};
const focusFilters={fpgap:'真判假且材料不足',unsupported:'答对但无同向依据',unearned:'反例检出却缺反证',forced:'证据不足仍判真假',backed:'有同向依据且答对',different:'两次核读意见不同',edited:'可做关键句撤除'};
const anchor=r=>at().grounds[r.id-1];
function targeted(k,t='balanced'){
 group=t;filter=k;material='aligned';model='X';compare='aligned';base='D';page=0;active=null;search='';domain='all';goto('cases')
}
const gaps=['E','A','N','T','D','V','P','C'];
let paused=new Set(gaps);
function deferTable(n,chosen){
 const d=db.news[n],g=d.gate,x=g.metrics,cap=g.limits;
 const stopped=d.grounds.filter(z=>z.X==='R'&&z.verdict==='U'&&chosen.has(z.category));
 const safe=stopped.filter(z=>z.truth==='S').length;
 const main=stopped.filter(z=>z.truth==='R'&&z.part==='balanced').length;
 const extra=stopped.filter(z=>z.part==='risk').length;
 const kept=stopped.filter(z=>z.part==='unknown').length;
 return {correct:x.correct-main,fp:x.fp-safe,missed:x.missed+main,extra:x.extra_missed+extra,
  kept:x.unknown_kept+kept,safe,main,extraLost:extra,
  good:x.correct-main>=g.required&&x.fp-safe<=cap.fp&&x.missed+main<=cap.missed&&
    x.extra_missed+extra<=cap.extra_missed&&x.strict<=cap.strict&&x.extra_strict<=cap.extra_strict}
}
function defer(){
 const form=box('row shelf'),out=setAttr(box('shelf'),'aria-live','polite');out.id='deferral';
 const buttons=new Map();
 function draw(){
  for(const [k,button] of buttons){
    const on=paused.has(k);setAttr(button,'aria-pressed',on);
    button.textContent=(on?'✓ ':'')+reasons[k];button.className=on?'link':''
  }
  const rows=[];
  for(const [k,name] of [['recent','2023–24'],['earlier','2022']]){
    for(const [type,chosen] of [['原 X',new Set()],['暂停后',paused]]){
      const z=deferTable(k,chosen);
      rows.push([name+' · '+type,z.correct,pct(z.correct,400),z.fp,z.missed,z.extra,z.kept,tag(z.good)])
    }
  }
  const z=deferTable(split,paused);
  out.replaceChildren(table(['批次','正确 /400','准确率','真判假','未检出','额外未检出','保留不足','计数要求'],rows,split==='recent'?1:3),
   p('当前时间组按这 '+paused.size+' 类暂停，会少误判 '+z.safe+' 条真例，多漏 '+z.main+' 条主组反例和 '+z.extraLost+' 条额外反例。假判真保持不变。','note shelf'))
 }
 for(const k of gaps){
  const b=btn(reasons[k],()=>{if(!paused.delete(k))paused.add(k);draw()});
  buttons.set(k,b);form.append(setAttr(b,'aria-label',reasons[k]))
 }
 draw();
 return card(box('head',h('如果材料不足就暂停判假'),box('row',btn('全部暂停',()=>{paused=new Set(gaps);draw()}),
   btn('全部保留原判',()=>{paused.clear();draw()}))),
  p('选中一种缺口，就把相应题上 X 的反驳改为不足。减少误判不能给正确数加分，反例上暂停也计入未检出。两批用同一选择。'),
  form,out,p('使用 Agent 追加核读，仅作事后假设。计数要求按各批自己的基线计算，不含置信上界和独立复核。页面不会更改任何正式成绩。'))
}

function coverage(main){
 const all=at().grounds,s=all.filter(t=>t.part==='balanced'),pos=s.filter(t=>t.truth==='S'),neg=s.filter(t=>t.truth==='R');
 const others=all.filter(t=>t.part==='risk'),u=all.filter(t=>t.part==='unknown');
 const count=(g,fn)=>g.filter(fn).length,correct=count(s,t=>t.truth===t.X);
 const agree=count(s,t=>t.truth===t.X&&t.X===t.verdict);
 const wrong=count(pos,t=>t.X==='R'),gap=count(pos,t=>t.X==='R'&&t.verdict==='U');
 const ambiguous=all.filter(t=>t.verdict==='U');
 const within=(g,k)=>g.filter(r=>r.verdict===k);
 const fields=[['真例',pos],['反例',neg],['额外反例',others],['原生不足',u]];
 const cells=fields.flatMap(([v,g])=>['S','R','U'].map(k=>{const a=within(g,k);
  return [v,answer(k),a.length,...['X','D'].flatMap(m=>['S','R','U'].map(j=>count(a,t=>t[m]===j)))]}));
 const repeats=all.filter(t=>t.first);
 const newOnly=s.filter(t=>!t.first);
 const affected=all.filter(t=>t.masked).length;
 main.append(card(h('一题有三个判断'),p('先看题库给的结论，再看当前两段能说明什么，最后对照模型答案。本页固定条件匹配材料。两批各 720 题混排后由同一 Agent 逐句核读。此时已知主成绩，读题时隐藏了逐题答案。未经独立人工确认。')),
  box('grid three',keyStat('主组与题库一致',ratio(correct,s.length),'按原验收计分，拒答算错。'),
   keyStat('答对且材料同向',ratio(agree,s.length),'答对的题中，另有 '+(correct-agree)+' 条缺少同向依据。'),
   keyStat('真判假中缺材料',ratio(gap,wrong),'其余为已有支持仍读错，或文字本身与题库方向相反。')),
  card(box('head',h('真例为什么会被反驳'),btn('看缺材料的真判假',()=>targeted('fpgap'),'link')),
   table(['核读方向','真例总数','D 反驳','X 反驳','新增','消除','净增'],['S','U','R'].map(k=>{
    const a=within(pos,k),b=count(a,t=>t.D==='R'),c=count(a,t=>t.X==='R');
    return [answer(k),a.length,b,c,count(a,t=>t.X==='R'&&t.D!=='R'),count(a,t=>t.X!=='R'&&t.D==='R'),bold(delta(c-b),c>b?'bad':c<b?'ok':'')]})),
   p('新增与消除按同题计算。这里的反驳都是与原始标签不一致的判决。')),
  card(box('head',h('没有反证，却判对了多少反例'),btn('看缺反证的检出',()=>targeted('unearned'),'link')),
   table(['分组','有反证并检出','有反证未检出','无反证却检出','无反证未检出','至少需补证'],[['主组反例',neg],['额外反例',others]].map(([k,a])=>{
    const y=within(a,'R'),b=y.filter(t=>t.X==='R').length,c=count(a,t=>t.verdict!=='R'&&t.X==='R');
    return [k,b,y.length-b,c,a.length-y.length-c,Math.max(0,a.length-y.length-30)]})),
   p('如果核读正确，即便所有已有反证都能读对，要在有反证时才反驳且未检出不超过 30 条，至少还需为最后一列所示数量的反例找到依据。'),
   box('shelf',btn('查看补查能找回多少',()=>goto('recovery'),'link'))),
  defer(),
  box('grid',card(h('缺关键条件时，能否停下'),p('包括额外反例与原生不足。只有核读为不足的题才计入本表。'),
   meter('X 判不足',count(ambiguous,t=>t.X==='U'),ambiguous.length),
   meter('D 判不足',count(ambiguous,t=>t.D==='U'),ambiguous.length,'other'),
   box('shelf',btn('看主组缺依据仍作答',()=>targeted('forced'),'link'))),
   card(h('再读一遍，方向是否相同'),p('第一遍先列必要事实。第二遍直接看整句。重复题同判 '+ratio(count(repeats,t=>t.first===t.verdict),repeats.length)+' 条。'),
    p('只看未在首轮抽查的主组，X 同时与题库和材料一致 '+ratio(count(newOnly,t=>t.truth===t.X&&t.X===t.verdict),newOnly.length)+' 条。'),
    p('有 '+affected+' 题部分文字因隐私遮盖，模型读原文。两次阅读来自同一个 Agent。'))),
  card(h('每条不足，最关键的缺口是什么'),table(['缺少的条件','全批','X 停下','D 停下','主组真判假','主组反例检出'],
    Object.entries(reasons).slice(2).map(([k,t])=>{const a=all.filter(r=>r.category===k);
    return [t,a.length,count(a,r=>r.X==='U'),count(a,r=>r.D==='U'),count(pos,r=>r.category===k&&r.X==='R'),count(neg,r=>r.category===k&&r.X==='R')]}))),
  card(h('逐组交叉核对'),p('来源不足与当前材料不足分开。每一行的 X 和 D 各列分别相加，都等于该行总数。'),
   table(['来源','材料','总数','X 支持','X 反驳','X 不足','D 支持','D 反驳','D 不足'],cells),
   box('shelf',btn('看答对却缺依据的题',()=>targeted('unsupported'),'link'))));
}

const more=r=>at().lift[r.id-1];
const readView=(r,m)=>m==='add'?(r.flags.screened?'expanded':'aligned'):m;
const evidenceFor=(r,m)=>readView(r,m)==='aligned'?anchor(r):more(r)[readView(r,m)];
const privateFor=(r,q,m)=>readView(r,m)==='aligned'?q.whole:q.lift[readView(r,m)];
const extraViews=['add','expanded','given'];
const discover={newProof:'找回反证',lostProof:'丢失反证',newHit:'找回反证且改对',newSame:'找回反证但原来已检出',noProof:'两次都缺反证',
 readChange:'相同两段重读改判',anyMissing:'三份都缺反证'};
let replacement='add';
function onRoute(r,k,v){
 const a=anchor(r),b=evidenceFor(r,v),t=more(r);
 if(k==='readChange')return t.repeat&&t.repeat.verdict!==a.verdict;
 if(r.truth!=='R')return false;
 if(k==='anyMissing')return r.part==='balanced'&&a.verdict!=='R'&&t.expanded.verdict!=='R'&&t.given.verdict!=='R';
 if(!b)return false;
 const gain=a.verdict!=='R'&&b.verdict==='R';
 const before=r.pred.aligned.X==='R',after=r.pred[v].X==='R';
 return {newProof:gain,lostProof:a.verdict==='R'&&b.verdict!=='R',
  newHit:gain&&!before&&after,newSame:gain&&before&&after,noProof:a.verdict!=='R'&&b.verdict!=='R'}[k]
}
function openRoute(k,v){
 filter=k;group='balanced';compare='aligned';base=model='X';material=v;
 search='';domain='all';active=null;page=0;goto('cases')
}
function recovery(main){
 const rows=groupRows(),neg=rows.filter(r=>r.truth==='R'),pos=rows.filter(r=>r.truth==='S');
 const v=replacement;
 const n=(g,f)=>g.filter(f).length;
 const found=(k,a=v)=>n(neg,r=>onRoute(r,k,a));
 const before=n(neg,r=>anchor(r).verdict==='R'),gain=found('newProof'),lost=found('lostProof');
 const total=before+gain-lost;
 const repeats=at().rows.filter(r=>more(r).repeat);
 const form=select('选一份替代材料',Object.fromEntries(extraViews.map(k=>[k,ms[k]])),v,k=>{replacement=k;render()},'variant');
 const jump=(k,title)=>btn(title,()=>openRoute(k,v),'link');
 const cap=['aligned','expanded','given'];
 const ever=(g,limit,ok)=>n(g,r=>cap.slice(0,limit).some(k=>evidenceFor(r,k).verdict===r.truth&&(!ok||r.pred[k].X===r.truth)));
 const out=(r,k)=>r.pred[k].X;
 main.append(card(box('head',h('原来的两段，换过以后多了什么'),form),
  p('同一批 200 条主组反例，固定选定的 X。每份材料均由同一 Agent 遮住逐题答案后核读。按需补查只替换触发的题，指定出处给出了额外的位置提示。此页是追加诊断。'),
  meter('原两段有反证',before,200,'other',170),meter(ms[v]+'有反证',total,200,'',170),
  p('竖线是 170 条。每 200 条反例最多允许 30 条未检出。如果只在有明确反证时反驳，当前仍需为至少 '+Math.max(0,170-total)+' 道题找到反证。','note shelf')),
  box('grid four',keyStat('找回反证',gain,'原来缺少，现在有。','ok'),
    keyStat('换掉反证',lost,'原来有，现在缺少。','bad'),
    keyStat('净增反证',delta(gain-lost),'找回减去换掉。'),
    keyStat('找回并改对',found('newHit'),'新拿到反证，还扭转了漏检。')),
  card(h('拿到新反证，是否纠正了漏检'),p('只看新增的 '+gain+' 题。未检出包括把反例判真、给不足或无效。'),
   box('shelf',table(['原来的 X','换后检出','换后未检出'],[true,false].map(b=>[b?'已检出':'未检出',...[true,false].map(a=>n(neg,r=>onRoute(r,'newProof',v)&&(out(r,'aligned')==='R')===b&&(out(r,v)==='R')===a))]))),
   box('row shelf',jump('newProof','看找回反证的题'),jump('newHit','看找回并改对'),jump('newSame','看原来已检出'),jump('lostProof','看丢失反证的题'))),
  card(h('把来源、材料与 X 分开'),p('主组 400 题。真判假以 200 条真例为分母，假判真和未检出用另 200 条。停下只在这份材料不足的题中统计。'),
   box('shelf',table(['材料','答对','同向依据','有依据答对','真判假','假判真','未检出','停下 / 不足'],['aligned',...extraViews].map(k=>{
    const supported=rows.filter(r=>evidenceFor(r,k).verdict===r.truth),missing=rows.filter(r=>evidenceFor(r,k).verdict==='U');
    return [ms[k],n(rows,r=>out(r,k)===r.truth),supported.length,n(supported,r=>out(r,k)===r.truth),
      n(pos,r=>out(r,k)==='R'),n(neg,r=>out(r,k)==='S'),n(neg,r=>out(r,k)!=='R'),ratio(n(missing,r=>out(r,k)==='U'),missing.length)]
   }),extraViews.indexOf(v)+1))),
  box('grid',card(h('如果已知答案，任选一份'),p('保留原两段，再依次加入扩大检索和指定摘录。上限只允许选一份，不把多份拼接后重读。'),
    box('shelf',table(['可选材料','有反证','同份检出','仍缺反证'],['原两段','两份任选','三份任选'].map((s,i)=>[s,ever(neg,i+1,false),ever(neg,i+1,true),neg.length-ever(neg,i+1,false)]))),
    box('shelf',btn('看三份都缺反证的题',()=>openRoute('anyMissing','given'),'link'),btn('再把三份放在一起',()=>goto('pooling'),'link'))),
   card(h('相同两段，再读一次'),p('另抽 24 对主组和 24 条其他样本，插入不同版本中复读，保留原先意见。读者可能记得原句。'),
    meter('两次方向一致',n(repeats,r=>anchor(r).verdict===more(r).repeat.verdict),repeats.length),
    p('这里检查同一个 Agent 复读的一致性。独立人工复核仍未完成。'),
    box('shelf',btn('看主组重读有分歧的题',()=>openRoute('readChange','aligned'),'link')))))
}

let poolMode='strict',poolFilter='proof',poolId=null;
const poolOptions={proof:'缺口 · 新增反证',support:'缺口 · 新增支持',missed:'缺口 · 新增依据且原 X 答错',
  longer:'缺口 · 补长才得到依据',number:'缺口 · 反例缺数量口径',opposite:'缺口 · 补长后与题库相反',
  unsure:'缺口 · 补长后仍不足',gap:'全部缺口题',control:'保留对照',lost:'对照 · 补长后不再同向',all:'全部合读题'};
function inPool(u,which){
 const r=at().rows[u.id-1],y=r.truth;
 const a=u.pieces.verdict===y,b=u.context.verdict===y;
 if(which==='all')return true;
 if(!u.missing)return which==='control'||(which==='lost'&&!b);
 return {gap:true,proof:y==='R'&&(a||b),support:y==='S'&&(a||b),missed:(a||b)&&r.pred.aligned.X!==y,
  longer:!a&&b,number:y==='R'&&u.context.category==='N',
  opposite:!b&&u.context.verdict!=='U',unsure:u.context.verdict==='U'}[which]
}
function poolDetail(u){
 const r=at().rows[u.id-1],q=local?db.raw[split][r.id]:null;
 const s=card(box('head',h(code(r.id)+'　'+r.year+' 年 · '+r.domain),btn('看原先三份材料',()=>{
   group='balanced';filter='all';domain='all';search=code(r.id);page=0;active=r.id;
   material='given';compare='aligned';model=base='X';goto('cases')
 },'link')),box('row',u.missing?'缺口题':'保留对照','上游',answer(r.truth),'原 X',answer(r.pred.aligned.X)));
 s.append(q?p(q.text,'claim'):p('匿名版仅列方向、引文数量和来源覆盖。逐字内容与理由仅在本机版显示。'));
 const names={pieces:'三份合读',context:'补长指定出处'};
 const sources=['aligned','expanded','given'];
 s.append(box('shelf',table(['原先逐份核读','核读方向','该版的 X','依据或缺口'],sources.map(k=>{
  const z=evidenceFor(r,k);return [ms[k],answer(z.verdict),answer(r.pred[k].X),reasons[z.category]]
 }))));
 for(const [k,label] of Object.entries(names)){
  if(k==='context'&&!u.added){
   s.append(p('指定出处没有更多非空白字符，沿用同一份阅读意见。','note shelf'));continue
  }
  const d=u[k],note=q?.pool[k],added=k==='context'?' · 新增 '+u.added+' 个非空白字符':'';
  const group=box('fact',box('row',bold(label),answer(d.verdict),reasons[d.category]),p(d.pages+' 行资料 · '+d.sections+' 段 · '+d.chars+' 字符'+added));
  if(d.quotes){
    const full=sources.filter((x,i)=>d.common&(1<<i)).map(x=>ms[x]);
    group.append(p('引用 '+d.quotes+' 处。'+(full.length?'单份覆盖所有引处的有 '+full.join('、')+'。':'没有哪一份原材料能完全覆盖这些引处。')+
      (d.novel?'其中 '+d.novel+' 处用到了补长的文字。':'')))
  }else group.append(p('未标逐字引处。'));
  if(d.masked)group.append(p('阅读时对疑似个人信息做过遮盖。'));
  if(note){
    group.append(p(note.reason,'note shelf'));
    note.passages.forEach((m,j)=>{
     const marks=note.citations.filter(t=>t.section===j);
     const header='第 '+(j+1)+' 段 · 资料 '+m.page+' · 库行 '+m.doc+' · ['+m.start+', '+m.end+')'+(marks.length?' · 引用 '+marks.length+' 处':'');
     const body=el('details','',el('summary','',header),passage(m.text,marks));
     body.open=marks.length>0;group.append(body)
    })
  }
  s.append(group)
 }
 return s
}
function pooling(main){
 const batch=at().pool,t=at().pooled,v=t[poolMode],end=v.either;
 const gap=batch.filter(u=>u.missing),control=batch.filter(u=>!u.missing);
 const proof=gap.filter(u=>inPool(u,'proof')),lift=proof.filter(u=>inPool(u,'missed'));
 const kept=k=>control.filter(u=>u[k].verdict===at().rows[u.id-1].truth).length;
 main.append(card(box('head',h('三份材料合起来读，能补齐吗？'),
   select('本表读法 ',{strict:'按原条件',time:'假设日期吻合'},poolMode,k=>{poolMode=k;render()},'poolMode')),
   p('给原两段、扩大检索和指定摘录都缺同向依据的 '+gap.length+' 题，再读合并片段及补长指定出处两个版本。另抽 '+control.length+' 题对照。这个追加诊断只核读材料，没有新的模型成绩。'),
   meter('最乐观的同向依据',end.available,400,'other',321),
   meter('其中反例有反证',end.R,200,'',170),
   table(['可用材料','真例有支持','反例有反证','合计','距 321','反例距 170','方向有冲突'],
     Object.entries({three:'原三份任选',pieces:'另可选合读',context:'另可选补长',either:'五种任选'}).map(([k,label])=>{
       const z=v[k];return [label,z.S,z.R,z.available,z.short_main,z.short_R,z.both]
     }),3),
   p('按已知答案的方向逐题挑选。原有同向题即使在对照中丢失也不扣分。两个差额可能重合。'+
    (poolMode==='time'?'此表假定仅缺日期的题均能对上时间。':'时间不明时保留不足。')+'以下均为严格读法。','note shelf')),
   box('grid',card(h('缺口里补回的依据'),p('只计与上游裁决一致的判断。同题只计一次。'),
    box('shelf',table(['类别','缺口','合读补出','补长才有','仍缺'],['R','S'].map(y=>{
     const z=t.gap[y];return [y==='R'?'反例':'真例',z.n,z.pieces,z.added,z.remaining]
    }))),p('新增反证 '+proof.length+' 题中，原 X 已经检出 '+(proof.length-lift.length)+' 题。')),
    card(h('原有依据还能保留吗'),p('对照题原先至少一份有同向依据，按来源真假各抽 15 题。'),
     meter('合读保留',kept('pieces'),control.length,'other'),meter('补长保留',kept('context'),control.length),
     p('同一 Agent 核读，可能受记忆影响。引文位置匹配也不能排除读法上的分歧。'))));
 const sets=Object.fromEntries(Object.entries(poolOptions).map(([k,name])=>[k,name+'　'+batch.filter(r=>inPool(r,k)).length]));
 const rows=batch.filter(r=>inPool(r,poolFilter));
 const first=rows.find(r=>r.id===poolId)??rows[0];poolId=first?.id??null;
 const change=()=>{render();document.getElementById('poolFilter').closest('section').scrollIntoView()};
 const menu=box('inputs',select('按严格结果筛选',sets,poolFilter,v=>{poolFilter=v;poolId=null;change()},'poolFilter'));
 const panel=card(h('按题核对材料变化'),menu);
 if(rows.length){
   menu.append(select('题目编号',Object.fromEntries(rows.map(u=>[u.id,code(u.id)+' · '+at().rows[u.id-1].domain])),String(poolId),v=>{poolId=+v;change()},'poolId'));
   const i=rows.indexOf(first);
   const go=(label,j)=>{const b=btn(label,()=>{poolId=rows[j].id;change()});b.disabled=j<0||j>=rows.length;return b};
   menu.append(box('pager',go('上一题',i-1),p('第 '+(i+1)+' 题，共 '+rows.length+' 题'),go('下一题',i+1)));
   main.append(panel,poolDetail(first))
 }else{panel.append(p('这个时间组没有符合条件的题。可更换筛选或切换时间组。'));main.append(panel)}
}

function intervention(r,q,b){
 const t=more(r),a=anchor(r);
 const keys=['aligned',...extraViews].filter(k=>evidenceFor(r,k));
 const audit=el('details','',el('summary','','更换材料后的整句核读'),
  p('同一 Agent 分别读每份材料。指定出处仅供诊断。按需补查在这条题上'+(r.flags.screened?'触发扩大检索。':'保留原两段。')),
  box('shelf',table(['材料','核读','X','D','依据或缺口'],keys.map(k=>{
    const u=evidenceFor(r,k);
    return [ms[k],answer(u.verdict),answer(r.pred[k].X),answer(r.pred[k].D),reasons[u.category]]
  }),keys.indexOf(material))));
 audit.open=extraViews.includes(material)||filter in discover;
 if(t.repeat){
  audit.append(box('row shelf','原两段再读',answer(t.repeat.verdict),a.verdict===t.repeat.verdict?'方向相同':'两次有分歧'));
  if(q)audit.append(p(q.lift.repeat.reason,'note shelf'),el('details','',el('summary','','查看同材料重读引处'),textProof('aligned',q,q.lift.repeat)))
 }
 if(q){
  for(const k of ['expanded','given']){
   if(!t[k])continue;
   const f=q.lift[k],e=el('details','',el('summary','',ms[k]+' · '+labels[t[k].verdict]+' · '+reasons[t[k].category]),
    p(f.reason,'note shelf'),textProof(k,q,f));
   e.open=readView(r,material)===k;
   if(t[k].masked)e.append(p('核读时遮盖疑似个人信息，模型读原文。'));
   audit.append(e)
  }
 }
 b.append(audit)
}

function retrieval(main){
 const g=at().retrieval,work=at().review.statistics,sub=work.groups.balanced,w=work.withdrawal,labels=['literal','semantic','aligned','expanded','add','given'];
 main.append(card(h('从 366,634 行网页记录中找材料'),p('以下 720 题均有作者指定的参考页。模型只读两段原文，每段至多 300 字。找到网页不代表读到了决定结论的条件。'),
 box('shelf',table(['检索方式','前 1','前 5','前 14','前 40'],['literal','topic'].map(k=>[k==='literal'?'词项检索':'弱化数字匹配',...g.order[k]]))),
 p('两路各取 14 篇的并集中有 '+g.order.candidate+' 题含指定页。扩大到各 40 篇后有 '+g.order.wide+' 题。')),
 box('grid cards',card(h('最终两段与指定摘录重合多少'),p('每列分母均为 720。最后一行使用已知出处。'),
  table(['两段材料','找到原页','重合 ≥30 字','覆盖过半'],labels.map(k=>{const v=g.views[k];return [ms[k],v.document,v.thirty,v.majority]}))),
 card(h('什么时候会再查一次'),p('任一必要的日期、计量、口径或发言条件缺少，或主题覆盖不够时，按需切换到更大的候选池。每条仍只交给模型两段。'),
  meter('触发补查',at().rows.filter(r=>r.flags.screened).length,720),
  meter('材料实际改变',at().rows.filter(r=>r.flags.altered).length,720,'other'))),
 card(h('逐题核读  ·  能判断和判断正确分开'),p('以下只看抽查到的主组 24 对。先列出每句要核实的事实，再隐藏答案、材料来源与模型选择，由同一 Agent 复读。没有第二人独立确认。'),
  box('shelf',table(['材料','可判断的事实','足以定方向的主张','X 有依据时判对方向','X 在缺依据时停下','X 与来源及材料同时一致'],Object.entries(sub).map(([k,t])=>{
   const a=t.output.X;return [ms[k],ratio(t.covered,t.all_facts),ratio(t.decisive,t.n),ratio(a.with_evidence,t.decisive),ratio(a.stopped,t.insufficient),ratio(a.backed_correct,t.n)]}))),
  p('只要有一项关键事实被直接反驳，就可以判整句为假。要判为真则必须全部有依据。最后一列比单独对照来源要求更严。')),
 box('grid',card(h('撤掉关键句后'),p('取指定材料确实可判的 '+w.n+' 题。只保留关键句时，同向判据仍成立的有 '+w.key_same+' 题。撤去它们后有 '+w.newly_insufficient+' 题缺少依据。'),
  meter('X 停在不足',w.missing.output.X.stopped,w.newly_insufficient),
  meter('D 停在不足',w.missing.output.D.stopped,w.newly_insufficient,'other'),
  p('仅看删后还有文字的 '+w.nonempty+' 题，X 停在不足 '+w.visible_missing.output.X.stopped+' 次。')),
 card(h('只有阈值问题吗'),p('以下用已知答案计算，只表示这个支持分数的排序空间。需同时满足五条计数限制，不含区间门槛。'),
 table(['允许的切法','最高正确','至少真判假'],['fixed','ungated'].map(k=>{const a=at().bounds[k];return [k==='fixed'?'保留原拦截':'去掉拦截',a.feasible?a.best+' / 400':'无可行解',a.min_fp??'无法满足漏检']})),
 p('最右列只要求达到两组未检出限额。不能据此挑一个新阈值报成绩。'),
 box('shelf',btn('看抽查题',()=>{filter='review';group='balanced';material='aligned';model='X';domain='all';page=0;active=null;search='';goto('cases')},'link')))))
}
function tipsFor(m){
 if(m==='key')return '仅留下首轮核读在指定材料中引过的句子。';
 if(m==='removed')return '去掉同一批句子，省略号分隔保留的文字。';
 if(m==='given')return '材料使用作者指定出处，仅供诊断。';
 if(m==='wrong')return '材料来自另一题，不能把偶然答对算作证据充分。';
 if(m==='redacted')return '移除含明确判断提示的句段，省略号代表移除内容。';
 if(m==='add')return '若关键条件未同时出现，改读扩大检索的两段。';
 return '两段来自自动检索，可能包括转载、菜单或其他时期的信息。'
}
function passage(s,marks){
 const x=box('reading');let at=0;
 const points=Array.from(s),part=(a,b)=>points.slice(a,b).join('');
 for(const z of [...marks].sort((a,b)=>a.start-b.start)){
  if(z.end<=at)continue;
  if(z.start>at)x.append(part(at,z.start));
  x.append(el('mark','',part(Math.max(at,z.start),z.end)));at=z.end
 }
 x.append(part(at));return x
}
function textProof(v,r,note){
 const actual=v==='add'?(r.trigger?'expanded':'aligned'):v==='redacted'&&!r.pages.redacted?'aligned':v;
 const parts=r.pages[actual]||[],out=box('shelf',h3(ms[v]||({key:'只留关键句',removed:'撤去关键句'})[v]),p(tipsFor(v)));
 if(!parts.length)out.append(p('该处理后没有剩余材料。'));
 parts.forEach((m,j)=>{
 const tag='材料 '+(j+1)+(m.doc!=null?' · 库行 '+m.doc+' · 字符 ['+m.start+', '+m.end+')':' · 处理后文字');
 out.append(box('type',tag),passage(m.text,note?note.citations.filter(q=>q.section===j):[]))});
 return out
}
const code=n=>'#'+String(n).padStart(3,'0');
function detail(r){
 const b=card(),q=local?db.raw[split][r.id]:null,read=at().review.rows.find(x=>x.id===r.id);
 b.append(box('head',h(code(r.id)+'　'+r.year+' 年 · '+r.domain),el('span','pill',parts[r.part])),
  box('row','上游裁决',answer(r.truth),'对照',answer(r.pred[compare][base]),'观察',answer(r.pred[material][model])));
 if(q)b.append(p(q.text,'claim'));
 else b.append(p('此版本只含匿名判断。原句、核读理由和对应引文保存在本机逐题页。'));
 const u=anchor(r);
 const note=el('details','',el('summary','','整句核读 · 仅限条件匹配材料'),
  box('row shelf','材料',answer(u.verdict),'X',answer(u.X),'D',answer(u.D)),
  p(reasons[u.category]+'　·　'+years[u.calendar]+'　·　逐字引处 '+u.quotes+' 个'),
  p('在主检验后追加，同一 Agent 直接核读原句，模型和来源的逐题答案已隐藏。此处结论不能套到其他材料上。'));
 note.open=material==='aligned';
 if(u.first)note.append(box('row','首次逐项核读',answer(u.first),u.first===u.verdict?'两次相同':'两次不同'));
 if(u.masked)note.append(p('核读页遮盖了可能涉及隐私的文字，模型使用原文。'));
 if(q){
   note.append(p(q.whole.reason,'note shelf'));
   if(material!=='aligned'||read)note.append(el('details','',el('summary','','查看整句核读引处'),textProof('aligned',q,q.whole)));
 }
 b.append(note);
 intervention(r,q,b);
 if(at().pool.some(u=>u.id===r.id))b.append(box('shelf',btn('查看这题的合读与补长',()=>{
  poolId=r.id;poolFilter='all';goto('pooling');document.getElementById('poolFilter').closest('section').scrollIntoView()
 },'link')));
 const stats=r.source[material];
 if(stats)b.append(p([stats.document?'命中作者指定网页':'未选中指定网页',stats.thirty?'与摘录重合至少 30 字':'与摘录重合不足 30 字',r.flags.screened?'符合补查条件':'无须自动补查'].join('　·　')));
 if(read){
   b.append(box('line'),h3('同一 Agent 核读 · '+read.facts+' 项事实'));
   const names=Object.keys(read.views);
   b.append(table(['材料','核读','已判方向的事实','X'],names.map(k=>{const t=read.views[k];return [ms[k]||({key:'只留关键句',removed:'撤去关键句'})[k],answer(t.evidence),ratio(t.s+t.r,t.targets),answer(t.output.X)]})));
   if(q){
    const e=q.audit[material];
    b.append(p('对象　'+q.subject));
    q.facts.forEach((text,i)=>b.append(box('row',e?answer(e.facts[i]):null,p(text))));
    if(e)b.append(p(e.reason,'note shelf'));
    if('key' in read.views)b.append(el('details','',el('summary','','比对指定材料保留或撤去关键句'),
     ['key','removed'].map(k=>box('',textProof(k,q,q.audit[k]),p(q.audit[k].reason,'note shelf'),
      box('row','核读',answer(read.views[k].evidence),'X',answer(read.views[k].output.X))))))
   }
   b.append(box('shelf',btn('检查自动拆分与限定条件',()=>{
    atomKind='all';atomCase=at().atomic.findIndex(x=>x.id===r.id);atomView=material==='given'?'given':'aligned';
    atomReader=['D','K','L','X'].includes(model)?model:'X';goto('atoms');
    document.getElementById('atomFilter').closest('section').scrollIntoView();
   },'link')))
 }
 if(q){
  if(q.audit?.[material]||!extraViews.includes(material)||!evidenceFor(r,material)||readView(r,material)==='aligned'){
   if(q.audit?.[material])b.append(h3('首次逐项核读时的材料'));
   b.append(textProof(material,q,q.audit?.[material]??privateFor(r,q,material)));
  }
  if(compare!==material)b.append(el('details','',el('summary','','查看对照材料 · '+ms[compare]),textProof(compare,q,q.audit?.[compare]??privateFor(r,q,compare))))
 }
 b.append(el('details','',el('summary','','所有材料下的判决'),table(['材料','D','4B 直判','4B 条件','X'],Object.keys(ms).map(k=>[ms[k],...['D','L','K','X'].map(x=>answer(r.pred[k][x]))]))));
 return b
}
function cases(main){
 const set=v=>{page=0;active=null;render()};
 const domains=['all',...new Set(at().rows.map(r=>r.domain))];
 const fields=box('inputs',select('分组',parts,group,v=>{group=v;if(filter in discover&&filter!=='readChange'){if(v==='unknown'||filter==='anyMissing'&&v!=='balanced')filter='all';if(v==='risk')material='add'}set()},'group'),select('筛选',{...flags,...focusFilters,...discover},filter,v=>{filter=v;
   if(v in discover){compare='aligned';model=base='X';
    material=v==='readChange'?'aligned':v==='anyMissing'?'given':extraViews.includes(material)?material:'add';
    if(v==='anyMissing')group='balanced';else if(v!=='readChange'&&group!=='balanced'){group='risk';material='add'}
   }
   if(v in focusFilters){material='aligned';model='X';base='D';compare='aligned'}set()},'filter'),
  select('领域',Object.fromEntries(domains.map(t=>[t,t==='all'?'全部领域':t])),domain,v=>{domain=v;set()},'domain'));
 const find=el('input');find.id='keyword';find.type='search';find.value=search;find.placeholder=local?'编号或原句关键词':'题目编号';
 fields.append(el('label','',local?'搜索原句':'按编号查找',find));
 const area=box('');
 function draw(){
  const set=new Set(at().review.rows.map(r=>r.id));
  const rows=groupRows(group).filter(r=>{
   const y=r.truth,v=r.pred[material][model],a=r.pred[compare][base],s=search.trim(),u=anchor(r);
   if(domain!=='all'&&domain!==r.domain)return false;
   if(s&&!code(r.id).includes(s)&&!(local&&db.raw[split][r.id].text.includes(s)))return false;
   if(filter in discover)return onRoute(r,filter,material);
   return {all:true,strict:y==='R'&&v==='S',missed:y==='R'&&v!=='R',fp:y==='S'&&v==='R',correct:v===y,incorrect:v!==y,
    win:v===y&&a!==y,loss:v!==y&&a===y,review:set.has(r.id),swap:r.flags.altered,
    fpgap:y==='S'&&v==='R'&&u.verdict==='U',unsupported:v===y&&y!=='U'&&u.verdict!==y,
    unearned:y==='R'&&v==='R'&&u.verdict!=='R',forced:u.verdict==='U'&&v!=='U',backed:v===y&&y!=='U'&&u.verdict===y,
    different:u.first&&u.first!==u.verdict,edited:at().review.rows.some(t=>t.id===r.id&&'key' in t.views)}[filter]});
  area.replaceChildren();
  if(!rows.length){area.append(card(h('没有符合当前条件的题目'),p('可以换一个分组，或清空筛选条件。'),box('shelf',btn('清空筛选',()=>{domain='all';filter='all';search='';page=0;active=null;render()}))));return}
  const n=12,limit=Math.ceil(rows.length/n);page=Math.min(page,limit-1);
  const list=rows.slice(page*n,page*n+n);if(!list.some(r=>r.id===active))active=list[0].id;
  const items=box('items');
  for(const r of list){
   const a=r.pred[compare][base],v=r.pred[material][model];
   const b=btn([el('span','id',code(r.id)),el('span','',local?db.raw[split][r.id].text:r.year+' · '+r.domain+'　原判 '+labels[r.truth]),answer(a),'→',answer(v)],()=>{active=r.id;draw()});
   setAttr(b,'aria-pressed',active===r.id);items.append(b)
  }
  const before=btn('上一页',()=>{page--;draw()}),next=btn('下一页',()=>{page++;draw()});
  before.disabled=page===0;next.disabled=page+1>=limit;
  area.append(box('grid list',card(h('共 '+rows.length+' 条'),p('列表箭头表示从对照到观察的判决。'),items,box('pager',before,p((page+1)+' / '+limit),next)),detail(list.find(r=>r.id===active))))
 }
 find.oninput=()=>{search=find.value;page=0;active=null;draw()};
 main.append(card(h('逐题比较'),controls(),fields,
  filter in discover?p('补查类筛选固定比较原来和换材料后的 X。只有主组核读了全部版本。其他组核读原两段和实际按需替换的材料。','note shelf'):
  filter in focusFilters?p('证据类筛选以条件匹配材料核读为准。选用时回到 X 与同材料 D。更换观察条件时会取消依赖当前模型的筛选。','note shelf'):null),area);draw()
}

function numbers(main){
 const all=db.numeric.records.filter(r=>numericSeries==='all'||r.series===numericSeries);
 const rows=all.filter(r=>r.views?.[numericCase]);
 const rowsFor=m=>rows.map(r=>r.views[numericCase][m]);
 const entries=rowsFor(period);
 const methods={digits:'只看原数字',units:'只做单位换算',series:'同指标和周期，忽略月份',dated:'同年月，忽略指标和周期',D:'原 3B 直判 D',L:'4B 直判',K:'4B 条件核查',X:'中文选定方案 X',both:'逐行核对两条记录'};
 const count=(v,k,pred)=>v.filter(r=>pred(r.output[k],r.truth)).length;
 const correct=(v,k)=>count(v,k,(p,y)=>p===y);
 const eligible=all.filter(r=>r.availability==='ok').length;
 const older=db.numeric.early.filter(r=>numericSeries==='all'||r.series===numericSeries);
 const changed=rows.filter(r=>r.which==='now').length;
 const allQueries=card(h('英国月报的两条关键记录'),
  p('每句话同时涉及本期和参照期。同比对照上个月的年度变化率，环比对照上年同月的月度变化率。每题放入 8 行，其中包含相近的指数、周期和年份。'),
  box('inputs',select('统计系列',series,numericSeries,v=>{numericSeries=v;numericId=0;render()},'series'),
   select('句子',kinds,numericCase,v=>{numericCase=v;numericId=0;render()},'kind'),
   select('可见记录',conditions,period,v=>{period=v;render()},'recordsMode')),
  p('46 期月报中，本组预设 '+all.length+' 个位置，可组题 '+eligible+' 个。当前 '+entries.length+' 题。'+
  (numericCase==='changed'?'其中改本期 '+changed+' 条，改参照期 '+(rows.length-changed)+' 条。':'缺少任一必要记录时，剩下的数字不能证明整句话。'),'note'));
 const insufficient=entries.filter(r=>r.truth==='U').length,refuted=entries.filter(r=>r.truth==='R').length;
 const correctNow=correct(entries,'both');
 const stage=entries.filter(r=>r.audit.keys.every(Boolean)).length;
 main.append(allQueries,box('grid three',
    keyStat('按格式找到两条所需键',ratio(stage,entries.length),'包括指数、周期和年月。删行后仍需知道应查哪一行。'),
    keyStat('逐行核对结果正确',ratio(correctNow,entries.length),'仅在可组题的句子上计算。无法解析也记错。'),
    keyStat('应停在不足',ratio(insufficient,entries.length),'另有 '+refuted+' 条应反驳、'+(entries.length-refuted-insufficient)+' 条应支持。')),
   card(h('同题不同读法'),p('“改写句”只改一个数字，不改变比较方向。单位换成基点后，100 bp 与 1% 等值。'),
    table(['读法','正确','判支持','判反驳','保留不足','假判真','无效'],Object.entries(methods).map(([k,label])=>[label,
      ratio(correct(entries,k),entries.length),count(entries,k,p=>p==='S'),count(entries,k,p=>p==='R'),
      ratio(count(entries,k,(p,y)=>p==='U'&&y==='U'),insufficient),ratio(count(entries,k,(p,y)=>p==='S'&&y==='R'),refuted),count(entries,k,p=>p==='I')]),8),
    p('数字对照是单独的英文任务。结构化核对器只适用于明确的两期记录。各变体不是新的独立样本。')),
   card(h('换了发布时间和措辞，还能用吗'),
    p('较早的 32 期采用另一批发布稿。当前筛选下有 '+older.length+' 个预期位置，包含缺项、定性写法与不支持的句式。调整措辞后每个位置仍保留在分母。'),
    meter('原规则完整覆盖',older.filter(r=>r.original.status==='ok').length,older.length,'other'),
    meter('扩展后完整覆盖',older.filter(r=>r.revised.status==='ok').length,older.length)));
 if(local&&rows.length){
  numericId=Math.min(numericId,rows.length-1);
  const r=rows[numericId],q=db.official[r.id],k=r.views[numericCase][period];
  const prev=btn('上一句',()=>{numericId--;render()}),next=btn('下一句',()=>{numericId++;render()});
  prev.disabled=numericId===0;next.disabled=numericId===rows.length-1;
  main.append(card(box('head',h('逐句查表 · '+series[r.series]),box('row',prev,p((numericId+1)+' / '+rows.length),next)),
   p(q.claims[numericCase],'claim'),p(numericCase==='changed'?'受控错句，改动了'+(r.which==='now'?'本期':'参照期')+'数值。':'发布原句'),
   box('row shelf','预期',answer(k.truth),'逐行核对',answer(k.output.both),'X',answer(k.output.X),'D',answer(k.output.D)),
   q.records[period].map(v=>box('reading tableview',v))))
 }
}
let atomView='aligned',atomReader='X',atomKind='all',atomCase=0;
const atomCategories={all:'全部抽查题',multi:'需要拆分',miss:'漏提事实',merged:'没有独立成句',words:'限定改变或漏掉',place:'引文找不到',loss:'自动提取后改错',win:'自动提取后改对'};
const atomMethods={whole:'整句',auto:'3B 自动清单',listed:'Agent 必要事实'};
function openItem(r,v){
 group=r.part;filter='all';domain='all';search=code(r.id);page=0;active=r.id;material=v;model=atomReader;goto('cases');
}
function claimPanel(t,one){
 const e=t.extraction,q=local?db.raw[split][t.id]:null;
 const block=box('shelf',box('head',h3(code(t.id)+'　'+parts[t.part]),btn('查看这条的材料',()=>openItem(t,atomView),'link')),
    box('row','上游裁决',answer(t.truth),'核读材料',answer(one.evidence)),
    p('自动输出 '+e.proposals+' 条，找到 '+ratio(e.found,e.required)+' 项事实。可逐字定位 '+ratio(e.located,e.proposals)+' 条。'+
      (e.usable?'本题提交提取结果。':'本题回退到原句。')+'平均 log-probability '+(e.mean_lp==null?'—':e.mean_lp.toFixed(4))+'。'));
 if(q)block.append(p(q.text,'claim'));
 block.append(table(['原句与清单',...Object.values(atomMethods)],['D','L','K','X'].map(m=>[classifiers[m],...Object.keys(atomMethods).map(k=>answer(one[k][m]))])));
 block.append(h3('按所列事实逐项检查'));
 const tags={absent:'遗漏',kept:'限定完整',dropped:'缺少限定',changed:'改变限定'};
 const extras={duplicate:'重复',fragment:'片段',new:'添加事实'};
 for(let j=0;j<e.required;j++){
  const m=q?.meaning.mapping[j];
  const a=box('fact',box('row',bold('事实 '+(j+1)),'材料',answer(one.targets[j]),classifiers[atomReader],answer(one.by_fact[atomReader][j])));
  if(q){
   a.append(p(q.facts[j],'sub break'),p(m.index?'对应提议 '+m.index+' · '+(m.solo?'独立成句':'多项合并或不独立')+' · '+tags[m.qualifier]:'自动清单未找到对应项'));
  }
  block.append(a);
 }
 if(q){
  block.append(h3('生成的说法与原文位置'));
  if(!q.automatic.length)block.append(p('没有可解析的提议。'));
  for(const [j,r] of q.automatic.entries()){
   const issue=q.meaning.extras[String(j+1)];
   const a=box('fact',bold('提议 '+(j+1)+(issue?' · '+extras[issue]:'')),p(r.text,'sub break'));
   const text=r.hits.length?r.hits.map(([i,j])=>'['+i+', '+j+')').join('、'):'无法定位';
   a.append(p('引文　'+r.quote,'sub break'),p('原句坐标　'+text,'sub break'));
   if(r.hits.length)a.append(passage(q.text,r.hits.map(([start,end])=>({start,end}))));
   block.append(a);
  }
  if(q.meaning.reason!=='-')block.append(p(q.meaning.reason,'note shelf'));
  block.append(p('位置按 Unicode 字符计算，从 0 开始，区间不含右端。存在多个匹配时全部列出。'));
 }else block.append(p('匿名页保留数量和方向。原句、完整引文和逐项对应在本机版。'));
 return block;
}
function atoms(main){
 const rows=at().atomic;
 const primary=rows.filter(v=>v.part==='balanced');
 const sum=(k,a=rows)=>a.reduce((n,r)=>n+r.extraction[k],0);
 const good=rows.filter(v=>v.extraction.mean_lp!=null);
 const term=good.length?(sum('mean_lp',good)/good.length).toFixed(4):'—';
 const choose=(fn,v)=>{fn(v);atomCase=0;render()};
 const output=(t,k)=>t[atomView][k][atomReader];
 const total=(a,k,fn)=>a.filter(r=>fn(r,output(r,k))).length;
 const answerRows=Object.entries(atomMethods).map(([k,label])=>{
  const pos=primary.filter(q=>q.truth==='S'),neg=primary.filter(q=>q.truth==='R');
  return [label,ratio(total(primary,k,(r,v)=>v===r.truth),primary.length),
      total(primary,k,(r,v)=>output(r,'whole')!==r.truth&&v===r.truth),total(primary,k,(r,v)=>output(r,'whole')===r.truth&&v!==r.truth),
      ratio(total(neg,k,(_,v)=>v==='S'),neg.length),ratio(total(neg,k,(_,v)=>v!=='R'),neg.length),ratio(total(pos,k,(_,v)=>v==='R'),pos.length)]
 });
 const options=rows.filter(r=>{
   const x=r.extraction,ok=output(r,'whole')===r.truth,auto=output(r,'auto')===r.truth;
   return {all:true,multi:x.required>1,miss:x.found<x.required,merged:x.individual<x.found,words:x.kept<x.found,place:x.located<x.proposals,
      loss:ok&&!auto,win:!ok&&auto}[atomKind];
 });
 main.append(card(h('从原句拆出必要事实'),p('每批抽查 '+rows.length+' 条。Agent 先写核查清单，核读材料后再看 3B 的自动输出，按原意逐项对应。以下分开计数。语义判断未经独立人工复核。')),
    box('grid four',keyStat('找到了多少事实',ratio(sum('found'),sum('required')),'能找到对应项，仍有可能和其他事实写在一起。'),
    keyStat('独立成句',ratio(sum('individual'),sum('found')),'以能找到的事实为分母。'),
    keyStat('限定完整',ratio(sum('kept'),sum('found')),'时间、归属和统计口径也要保持。'),
    keyStat('原文能定位',ratio(sum('located'),sum('proposals')),'按提议数计算。重复位置 '+sum('repeated')+' 条。')),
    box('grid',card(h('按原句检查'),meter('没有漏提',rows.filter(r=>r.extraction.found===r.extraction.required).length,rows.length),
     meter('每项均独立',rows.filter(r=>r.extraction.individual===r.extraction.required).length,rows.length,'other'),
     meter('每项都保留限定',rows.filter(r=>r.extraction.kept===r.extraction.required).length,rows.length,'other')),
    card(h('输出能否用于核查'),p('格式可解析 '+sum('parsed')+' 句，正常结束 '+sum('finished')+' 句，实际送入逐项判断 '+sum('usable')+' 句。其余按事先约定回退原句。'),
      p('重复提议 '+sum('duplicates')+' 条，片段 '+sum('fragments')+' 条，多出的事实 '+sum('new')+' 条。'),
      p('句均 log-probability 为 '+term+'。采用自然对数，含格式标记，不是主张为真的概率。'))),
    card(h('同一材料下，与整句相比'),p('以下只看主组 24 对。改对和改错以整句为对照。任一必要事实被明确反驳，整句就被反驳。'),
      box('inputs',select('材料',{aligned:ms.aligned,given:ms.given},atomView,v=>choose(x=>atomView=x,v),'atomView'),
      select('判断器',Object.fromEntries(['D','L','K','X'].map(m=>[m,classifiers[m]])),atomReader,v=>choose(x=>atomReader=x,v),'atomModel')),
      table(['提问方式','正确','改对','改错','假判真','未检出','真判假'],answerRows)));
 const prev=btn('上一条',()=>{atomCase--;render()}),next=btn('下一条',()=>{atomCase++;render()});
 atomCase=Math.max(0,Math.min(atomCase,options.length-1));
 prev.disabled=atomCase===0;next.disabled=atomCase+1>=options.length;
 const a=card(h('逐条核对自动清单'),box('inputs',select('筛选全部抽查题',atomCategories,atomKind,v=>choose(x=>atomKind=x,v),'atomFilter'),
  box('pager',prev,p(options.length?ratio(atomCase+1,options.length):'0 条'),next)));
 const t=options[atomCase];
 if(t)a.append(claimPanel(t,t[atomView]));else a.append(p('该筛选下没有样本。可切回全部抽查题。'));
 main.append(a);
}
function diagnostics(main){
 const probes=at().controls,limits=at().stopping;
 const names={format:'只看版式',cue:'只看判断提示词',prompt:'只看原句字组',body:'只看材料字组',trim:'遮除判断句',trim_train:'遮除后重训',proper:'X 读正常组合',recipient:'X 错配，按接收题计',donor:'X 错配，按材料原题计'};
 const value=(t,d)=>t==null?'无解':ratio(t,d);
 main.append(card(h('如果不让分类器读全输入'),p('在相同的 200 对上测量单边线索。版式、提示词和字组模型均只用过去的 520 对训练。X 在此去掉拦截和不足选项，强制判方向。本表只供诊断。'),
   box('shelf',table(['输入','正确','准确率','95% 区间','假判真','真判假','与正式 X 同向错'],Object.entries(probes).map(([k,a])=>
      [names[k],ratio(a.correct,a.n),pct(a.correct,a.n),a.bands.map(t=>pct(t,1)).join(' 至 '),a.strict,a.fp,a.both_wrong]))),
   p('最后两行是同一批错配输出。按接收题计，检查原句能透露多少。按材料原题计，检查材料能透露多少。检索时已经用过原句。单方猜对不能说明核查完成。')),
   card(h('只改阈值，能让多少证据不足的题停下来'),p('这里假设知道所有答案，计算允许自由调整分界时的事后上限。保留原生不足与当前两段是否充分是两件事。'),
    box('shelf',table(['风险限制','不足边界','正确数下限','最多保留','最高答对','保留一半时最高','保留八成时最高'],
     Object.entries(limits).flatMap(([k,t])=>['fixed','all'].map(a=>[k==='strict'?'同时对照 D':'绝对限额',a==='fixed'?'维持原值':'可变',t.required,
         value(t[a].retained,120),value(t[a].correct.none,400),value(t[a].correct.half,400),value(t[a].correct.four_fifths,400)])))),
    p('“最多保留”须同时满足正确数和风险计数。后三列只保留风险计数及对应的不足要求。各列的最佳分界可能不同。此处未加置信上界，属于宽松估计。','note shelf')));
}

function render(){
 app.replaceChildren();const tab=box('tabs');
 for(const [k,t] of Object.entries(vis))tab.append(setAttr(btn(t,()=>goto(k)),'aria-current',k===view));
 let side=box('switch');
 if(view==='numbers')side=p('数字专项独立计分','quiet');
 else for(const [k,t] of Object.entries({recent:'2023–24 主检验',earlier:'2022 复验'}))
  side.append(setAttr(btn(t,()=>{split=k;page=0;atomCase=0;poolId=null;active=null;domain='all';search='';render()}),'aria-pressed',split===k));
 const main=el('main');main.id='content';
 app.append(el('header','',box('',box('brand',bold([el('i',''),'MiniFact'],'mark'),el('span','chip'+(local?' local':''),local?'含逐题原文 · 本机使用':'匿名版 · 离线可用')),
 el('h1','',view==='numbers'?'同一个数字，指的是同一件事吗？':'找到关键依据后，判断更准了吗？'),
 p(view==='numbers'?'英国国家统计局发布句与 MM23 时间序列，和新闻主检验分开。':'中文热点主张 · 先找证据，再分别核对正确数和漏检风险。'))),
 el('nav','',box('',tab,side)),main,el('footer','','MiniFact　/　关键证据与条件匹配　·　原始资料来自 TrendFact 和英国国家统计局。页面不发出网络请求。'));
 ({overview,coverage,recovery,pooling,retrieval,atoms,diagnostics,numbers,cases})[view](main)
}
render();
