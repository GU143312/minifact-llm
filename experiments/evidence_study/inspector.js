'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('data').textContent);
const display = {T:'支持', F:'反驳', U:'不足', '?':'无输出'};
const methods = {D:'D 直判', C:'C 混合', D_math:'D 加算式', C_math:'C 加算式',
  calc:'独立核算', direct_calc:'可算时覆盖 D', P:'P 只增判假', M:'M 重训', L:'L 加词汇', A:'A 加数量',
  V:'V 只用数量', G:'G 双阈值', B:'B 双分数', raw:'原检索',full:'完整补充',context:'三项全遮',
  no_value:'遮数值',no_unit:'遮单位',no_year:'遮年份',
  '0':'原表',Y:'年份',U:'单位',N:'算术',YU:'年份、单位',YN:'年份、算术',UN:'单位、算术',YUN:'三项全开'};
const pct=(x,n)=>(100*x/n).toFixed(1)+'%';
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const caption = (a,t) => `<p class="small">${a}　${t}</p>`;
function table(head,rows) {
  const scope=head.map(k=>`<th scope="col">${esc(k)}</th>`).join('');
  const body=rows.map(([active,...cells])=>`<tr class="${active?'sel':''}">${cells.map((c,i)=>
    i?`<td>${esc(c)}</td>`:`<th scope="row">${esc(c)}</th>`).join('')}</tr>`).join('');
  return `<table><thead><tr>${scope}</tr></thead><tbody>${body}</tbody></table>`;
}
const headings = {false_alarm:'判假的真例中，只有 19 条能直接从材料得到支持。',undecided:'这 21 条弃答也失分，和判假分开计数。',
  loss:'将判假与弃答合并，真例中有 122 条失分。',control:'对照样本按失分的来源比例抽取。答对也可能缺少依据。',
  false_accepted:'这 60 条反例被放过。其中 24 条已能看出明确冲突。'};
const dimensions = {numeric:'数字、单位、年份三类合计',N:'数值、范围与运算',U:'单位和计量口径',Y:'时间和参照点',
  G:'对象、群体与分母',C:'原因、条件和程序',L:'逻辑限定与复合主张',E:'缺相关材料或只有复述',Q:'发言归属和意图',D:'普通直接陈述'};
let focused='numeric';
function audit() {
  const key=$('panel').value, p=data.panels[key], t=p.total;
  const meter=(k,name)=>`<div class="meter"><span>${name}</span><i><i style="width:${pct(t[k],t.n)}"></i></i><b>${t[k]}</b></div>`;
  $('relation').innerHTML=`<div class="take"><span class="big">${t.I} / ${t.n}</span>　材料不足
    <p>${headings[key]}</p></div><div>${meter('I','材料不足以判定')}${meter('S','材料支持整句')}${meter('A','原句有歧义')}${meter('R','存在明确反驳')}</div>`;
  const a={numeric:p.numeric,...p.by_focus};
  $('focus').innerHTML=Object.keys(dimensions).map(k=>`<button data-k="${k}" aria-pressed="${k===focused}" class="topic">${dimensions[k]}<b>${a[k].n}</b></button>`).join('');
  showFocus();
}
function showFocus() {
  const p=data.panels[$('panel').value], s=focused==='numeric'?p.numeric:p.by_focus[focused];
  $('focusText').textContent=`${dimensions[focused]}共 ${s.n} 条。材料支持 ${s.S} 条，不足 ${s.I} 条，有歧义 ${s.A} 条，反驳 ${s.R} 条。`;
  document.querySelectorAll('#focus button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.k===focused));
}
$('focus').onclick=e=>{const b=e.target.closest('button'); if(b){focused=b.dataset.k;showFocus();}};
$('panel').onchange=()=>{focused='numeric';audit();};
function compareDefault() {
  const panel=$('basePanel').value, direction=$('baseDirection').value;
  const z=data.default_read[panel], c=z.C[direction], other=c.by_other;
  const d=z.D[direction].summary.all, a=c.summary.all;
  const same=other[{rejected:'F',undecided:'U',approved:'T'}[direction]].all;
  const row=(name,x,active=false)=>[active,name,x.n,x.S,x.I,x.R,x.A,x.skipped];
  const text=direction==='undecided'?
    'D 弃答的真新闻有 '+d.n+' 条。换成 C 后，'+z.D.undecided.by_other.T.all.n+' 条答对，'+
    z.D.undecided.by_other.F.all.n+' 条被判假，余下 '+same.n+' 条仍然弃答。':
    'C 的 '+a.n+' 条'+(direction==='approved'?'假判真':'真判假')+'里，D 原本答对 '+
    other[direction==='approved'?'F':'T'].all.n+' 条，另有 '+other.U.all.n+
    ' 条原本弃答。这批弃答中有 '+other.U.all.I+' 条材料不足。';
  $('baseTable').innerHTML=caption(panel==='history'?'旧组有 547 条真例和 547 条反例。':'新组有 200 条真例和 200 条反例。',
    'D 是默认 3B 直判，C 是混合分类器。')+
    table(['判断','条数','支持','不足','反驳','歧义','未评'],
      [row('D 直判',d),row('C 混合',a),row('两者重合',same,true)])+'<div class="note">'+text+'</div>';
}
$('basePanel').onchange=compareDefault;$('baseDirection').onchange=compareDefault;
compareDefault();
function compareRates(){
  const label=$('rateLabel').value, kind=$('rateKind').value, isTrue=label==='true', aligned=isTrue?'S':'R';
  const z=data.rates[label], code=isTrue?'F':'T', names={S:'支持',R:'反驳',I:'不足',A:'歧义'};
  const risk=kind==='wrong'?(isTrue?'真判假':'假判真'):(isTrue?'真例失分':'反例未检出');
  const bad=r=>r[code]+(kind==='lost'?r.U+r.invalid:0);
  const prop=r=>bad(r)/r.n;
  const fmt=r=>bad(r)+' / '+r.n+'（'+(100*prop(r)).toFixed(1)+'%）';
  const diff=x=>(x>0?'+':'')+(100*x).toFixed(2);
  const body=[aligned,'I','A'].map(k=>[k==='I',names[k],fmt(z.D.counts[k]),fmt(z.C.counts[k])]);
  const gap=m=>diff(prop(z[m].counts.I)-prop(z[m].counts[aligned]));
  const d=z.D[kind].site_focus, c=z.C[kind].site_focus;
  $('rateTable').innerHTML=caption('查看 200 条'+(isTrue?'真例':'反例')+'的'+risk+'。','每行的分母是这一类材料的全部新闻。')+
    table(['材料','D 直判','C 混合'],body)+
    '<div class="note">不足组减去'+names[aligned]+'组，差值以百分点计。D 为 '+gap('D')+'，C 为 '+gap('C')+
    '。<br>只在同一核查网站、同一类核验点内比较，D 为 '+diff(d.gap)+'，C 为 '+diff(c.gap)+
    '。能比较的只剩 '+d.sites+' 个网站的 '+d.insufficient_n+' 条不足和 '+d.aligned_n+' 条'+names[aligned]+'。</div>';
}
$('rateLabel').onchange=compareRates;$('rateKind').onchange=compareRates;
compareRates();
const kinds = {
  point_change:['百分点差','用期末百分数减期初百分数。'],
  relative_change:['相对增幅','先相减，再除以起点，乘以 100。起点为 0 时不能算。'],
  reference:['参照年份','先找原句指定的起点，不能拿隔年的近似值顶替。'],
  last_year:['去年是哪年','从发言日期向前推一个日历年。'],
  conversion:['长度与重量换算','千米和米、吨和千克可以换算，量纲不同则不能比较。'],
  count_unit:['人数与次数','人数、户数和剂数不能直接画等号。'],
  denominator:['每户与每人','先对齐分母，即使钱数相同也要核对每户或每人。'],
  magnitude:['数量级与币种','百万要先乘 1,000,000。币种不同需要另有汇率依据。'],
  threshold:['严格超过与至少','“超过”不含相等，“至少”允许相等。'],
  rounding:['近似与数据冲突','本题将“约”定义为上下 5%。同年有相互矛盾的读数时不能任选一个。'],
  decrease:['降幅','用起点减终点，再除以起点，乘以 100。'],
  absolute_delta:['增加量','要比较增加了多少，先算终点减起点。']
};
const units = {pp:'个百分点','%':'%',m:'米',kg:'千克',persons:'人',doses:'剂',jobs:'个职位',households:'户',
  hours:'小时',USD:'美元',EUR:'欧元',GBP:'英镑',liters:'升',km2:'平方千米'};
const scopeName=s=>({resident:'人',household:'户'}[s]||s);
const reason={dimension_mismatch:'给出的单位和主张不能直接换算。',missing_reference:'缺少指定起点年的读数。',missing_target:'没有指定目标年的读数。',
  nonpositive_base:'起点为零，不能用作分母。',different_scope:'分母不同，不能直接比较。',conflicting_observations:'同一项观测有相互冲突的值。',different_units_between_years:'两个年份的计量对象不同。'};
const unit=u=>units[u]||u;
const kind=$('kind'), example=$('example');
Object.entries(kinds).forEach(([k,a])=>kind.add(new Option(a[0],k)));
let y='F';
function explain(k,g) {
  const rate=g.qty+unit(g.unit);
  const place=g.entity, year=g.target, years=g.base+' 年到 '+year+' 年';
  const row={
    threshold:year+' 年的空缺岗位'+(g.op==='gt'?'超过':'至少有')+g.qty+' 个。',
    rounding:year+' 年新登记的家庭约有 '+g.qty+' 户。',
    magnitude:year+' 年的交通预算为 '+g.qty+' 美元。',
    conversion:year+' 年的'+(g.unit==='kg'?'货运量':'轨道长度')+'换算后为 '+rate+'。',
    count_unit:year+' 年服务覆盖了 '+rate+'。',
    denominator:year+' 年用水补贴为每'+scopeName(g.scope)+' '+rate+'。',
    point_change:years+'，入学率提高了 '+rate+'。',
    relative_change:years+'，就业率相对增长 '+rate+'。',
    decrease:years+'，处理时间缩短了 '+rate+'。',
    absolute_delta:years+'，招聘岗位增加了 '+g.qty+' 个。',
    reference:year+' 年图书馆经费比 '+g.base+' 年增加了 '+rate+'。',
    last_year:'去年有 '+g.qty+' 户获得家庭援助。'
  };
  return place+' 在'+row[k];
}
function nextKind() {
  example.replaceChildren();
  data.examples[kind.value].forEach((d,i)=>example.add(new Option(String(i+1).padStart(2,'0')+' · '+d.entity,i)));
  lab();
}
function lab() {
  const k=kind.value, g=data.examples[k][+example.value], x=g.cases[y];
  $('asof').textContent='发言日期　'+g.date;
  $('statement').textContent=g.text;
  $('plain').textContent=explain(k,g);
  $('task').textContent=kinds[k][1];
  document.querySelectorAll('button[data-y]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.y===y));
  const rows=x.rows.map(([who,metric,basis,yr,value,u,f])=>[f,who,yr,value,unit(u)+(basis?' / '+scopeName(basis):'')]);
  $('records').innerHTML=caption(esc(g.metric),'绿色行参与核对，保留表中干扰项。')+
    table(['地点','年份','数值','单位'],rows);
  const op=({eq:'=',gt:'>',ge:'≥',lt:'<',le:'≤'})[g.op];
  const condition=`${g.base?g.base+' → ':''}${g.target} 年　${op} ${g.qty}${g.tol!=='0'?' ± '+g.tol:''} ${unit(g.unit)}${g.scope?' / '+scopeName(g.scope):''}`;
  const text=x.math ? `<div class="calc">${esc(x.math[0]===x.math[1]?'实际为 '+x.math[1]:x.math.join(' = '))} ${esc(unit(g.unit))}</div>` : `<p>${esc(reason[x.why])}</p>`;
  $('equation').innerHTML=`<div>核对条件　${esc(condition)}</div>${text}<strong>核算结果　${display[y]}</strong>`;
  const answer=i=>display[x.answers[i]]+(x.answers[i]===y?' ✓':' ×');
  $('answers').innerHTML=table(['判断器','原证据','再给算式'],[[false,'3B 直判',answer(0),answer(1)],[false,'混合分类器',answer(2),answer(3)]])+
    `<p class="small">本题若只在算出真假时覆盖 3B，最终回答为 <b>${answer(5)}</b>。</p>`;
  $('answers').querySelectorAll('td').forEach(d=>d.className=d.textContent.endsWith('✓')?'ok':'bad');
}
kind.onchange=nextKind; example.onchange=lab;
$('evidence').onclick=e=>{if(e.target.dataset.y){y=e.target.dataset.y;lab();}};
$('controls').innerHTML=table(['方法','正确 / 360','三题全对 / 120','假判真 / 120','真判假 / 120'],
  Object.entries(data.controls).map(([name,v])=>[name==='calc',methods[name],v.correct,v.all_three,v.strict,v.fp]));
function newsTable(arms,small,mark) {
  return table(small?['方法','假判真','未检出','弃答']:['方法','答对','假判真','未检出','真判假','弃答'],Object.entries(arms).map(([name,v])=>
    small?[name===mark,methods[name],v.strict,v.missed,v.abstain]:[name===mark,methods[name],v.correct,v.strict,v.missed,v.fp,v.abstain]));
}
const selectedFocus=new Set(['N','U','Y']);
function ceilings(){
  const extra=$('cohort').value==='extra';
  $('limitBlock').hidden=extra;
  $('taskBlock').hidden=extra;
  if(extra)return;
  const name=$('limitMethod').value, v=data.ceilings[name], raw=data.news.main[name];
  const sum=field=>[...selectedFocus].reduce((n,key)=>n+v[key][field],0);
  const correct=raw.correct+sum('lost'), strict=raw.strict-sum('strict');
  const missed=raw.missed-sum('missed'), fp=raw.fp-sum('fp');
  const row=(a,b,c,d,label,on)=>[on,label,a,pct(a,400),b,c,d];
  const tableRows=[
    row(raw.correct,raw.strict,raw.missed,raw.fp,'实测',false),
    row(correct,strict,missed,fp,'假设上限',true),
    [false,'本组目标','≥321','>80%','≤12','≤30','≤50']
  ];
  const need=correct<321?'严格超过 80% 还需净多对 '+(321-correct)+' 条。':'准确率点值超过 80%。';
  const constraints=[[strict-12,'假判真'],[missed-30,'含弃答未检出'],[fp-50,'真判假']]
    .filter(v=>v[0]>0).map(v=>v[1]+'还需减少 '+v[0]+' 条');
  $('upperBound').innerHTML='<p class="small">已选择 '+sum('n')+' 条，其中 '+sum('lost')+' 条原先失分。</p>'+
    table(['条件','正确数','准确率','假判真','未检出','真判假'],tableRows)+
    '<div class="note">'+need+(constraints.length?constraints.join('，')+'。':'三项风险的点值在目标内。')+
    '假判真已包含在未检出中。假判真要同时不高于 D，因此至多 12 条。</div>';
  document.querySelectorAll('#toggles button').forEach(b=>b.setAttribute('aria-pressed',selectedFocus.has(b.dataset.key)));
}
function initCeilings(){
  for(const key of ['C','D','P','M','L','A','V','G','B']){
    $('limitMethod').add(new Option(methods[key],key));
  }
  for(const [k,title] of Object.entries({N:'数值',U:'单位',Y:'时间'})){
    const choice=document.createElement('button');
    choice.type='button';
    choice.dataset.key=k;
    choice.textContent=title+' · '+data.ceilings.C[k].n+' 条';
    choice.onclick=()=>{
      if(selectedFocus.has(k))selectedFocus.delete(k);
      else selectedFocus.add(k);
      ceilings();
    };
    $('toggles').append(choice);
  }
  $('limitMethod').onchange=ceilings;
}
initCeilings();
let followUp=[];
function presentTask() {
  const no=$('taskItem').selectedIndex,t=followUp[no];
  if(!t){
    $('taskView').innerHTML='<p class="small">没有符合这两个条件的失分样本，可换一个筛选条件。</p>';
    return;
  }
  const truth={T:'真',F:'假',U:'弃答'}, basis={S:'支持',R:'反驳',I:'材料不足',A:'有歧义'};
  const shown=[true,'原检索',basis[t.before],truth[t.original],truth[t.truth]];
  const rows=[shown];
  if(t.supplied)rows.push([false,'补充后',basis[t.after],truth[t.modified],truth[t.truth]]);
  $('taskView').innerHTML=caption('第 '+(no+1)+' / '+followUp.length+' 条','编号 '+t.id+' · '+dimensions[t.focus])+
    '<h4>原材料的问题</h4><p>'+esc(t.problem)+'</p><div class="result"><b>建议补查</b>　'+esc(t.action)+'</div>'+
    table(['条件','材料核读','C 判决','作者标签'],rows)+
    (t.supplied?'':'<p class="small">本条没有符合筛选条件的补充句。</p>');
}
function filterTasks(){
  const g=$('taskGroup').value,k=$('taskDirection').value, list=$('taskItem');
  followUp=data.tasks.filter(t=>(g==='*'||g===t.focus)&&(k==='*'||k===t.truth+t.original));
  list.replaceChildren();
  followUp.forEach((t,i)=>list.add(new Option((i+1)+' · '+t.title,t.id)));
  list.closest('.caseSwitch').hidden=!followUp.length;
  for(const id of ['taskNext','taskBack'])$(id).disabled=followUp.length<2;
  presentTask();
}
$('taskGroup').onchange=filterTasks;$('taskDirection').onchange=filterTasks;
$('taskItem').onchange=presentTask;
for(const [id,step] of [['taskNext',1],['taskBack',-1]]){
  $(id).onclick=()=>{
    const list=$('taskItem');
    if(list.length)list.selectedIndex=(list.selectedIndex+step+list.length)%list.length;
    presentTask();
  };
}
filterTasks();
function news() {
  const key=$('cohort').value, small=key==='extra';
  $('newsIntro').textContent=small?'反例共 300 条，单独核对漏检，不报告准确率。':'准确率分母为 400 条，漏检与误报分母各为 200 条。弃答计入总数。绿色行为事先选定的方案。';
  $('newsTable').innerHTML=newsTable(data.news[key],small,'P');
  $('decision').textContent=small?'P 相对 D 少放过 2 条，包含弃答的未检出少了 9 条。':'P 多答对 9 条，全部来自检出反例。D 只判对 36 条真新闻。如果只允许新增判假，即使 200 条反例全对，也只有 59%。';
  ceilings();
  explainCoverage();
  indexChanges();
  if(!data.supplement)return;
  const a=data.supplement[key];
  $('coverage').textContent=`${a.n} 条中有 ${a.available} 条加入一到两句，其余使用原判。下表保留全部 ${a.n} 条。只遮某类时，没遇到该类信息的补充句原样保留。`;
  $('ablation').innerHTML=newsTable(a.scores[$('newsModel').value],small,'full');
  showBasis(small,$('newsModel').value);
}
$('cohort').onchange=news; $('newsModel').onchange=news;
function annualTable(a,mark,keys=Object.keys(a)) {
  return table(['方法','三类答对','二类答对','假判真','未检出','真判假'],keys.map(k=>{
    const x=a[k];return [k===mark,methods[k],x.correct,x.correct_binary,x.strict,x.missed,x.fp];
  }));
}
function series(){
  if(!data.series)return;
  const s=data.series,r=s.outcomes.D;
  $('real').innerHTML=`<h3>${s.n_tri} 条可评分的新闻中，程序解析了 ${s.n_routed} 条</h3>
    <p class="small">来自 280 条真实新闻。排除同文或近似项后有 ${s.n} 条，其中 ${s.excluded_conflicting} 条互有冲突，三类计分 ${s.n_tri} 条。二类包含真例 ${r.supported} 条和反例 ${r.refuted} 条，共 ${s.n_binary} 条。</p>`+
    annualTable(s.outcomes,'direct_calc',['D','direct_calc','D_math','C','C_math'])+
    `<p class="note">解析成功也可能缺数据。可以给出确定真假的有 ${s.n_computed} 条，其中 ${s.n_bin_computed} 条属于二类题。其余保留 3B 原判，无法自动处理的输入仍在分母。</p>`;
  if(data.factorial) $('factorial').innerHTML=caption('分别加入年份提示、单位信息、算术结果。','三类与二类分母和上表相同。')+
    annualTable(data.factorial[$('seriesModel').value],'YUN',['0','Y','U','N','YU','YN','UN','YUN']);
}
$('seriesModel').onchange=series;
let choice='U';
data.walkthrough.forEach((s,i)=>$('pair').add(new Option(String(i+1).padStart(2,'0')+' · '+s.title,i)));
function reference(){
  const ex=data.walkthrough[+$('pair').value], w=ex.options[choice];
  $('refDate').textContent='发言日期　'+ex.date;
  $('refClaim').textContent=ex.statement;
  $('translation').textContent=ex.translation;
  $('refData').innerHTML=table(['地点','年份','观测值','单位'],w.records.map(row=>[false,...row]));
  document.querySelectorAll('#variants button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.v===choice));
  $('checkData').innerHTML=w.checks.map(s=>'<p class="observation">'+esc(s)+'</p>').join('')+
    '<p class="decision">整句结论　'+(choice==='U'?'证据不足':display[choice])+'</p>';
  $('howTo').textContent=ex.principle;
}
$('pair').onchange=reference;
$('variants').onclick=e=>{if(e.target.dataset.v){choice=e.target.dataset.v;reference();}};
function navigate() {
  const allowed=['audit','lab','news','series','reference','revisions','tool'];
  const id=allowed.includes(location.hash.slice(1))?location.hash.slice(1):'audit';
  allowed.forEach(key=>{$(key).hidden=key!==id;});
  document.querySelectorAll('nav a').forEach(a=>{
    if(a.hash==='#'+id)a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  });
  window.scrollTo(0,0);
}
window.addEventListener('hashchange',navigate);
window.addEventListener('load',()=>requestAnimationFrame(()=>window.scrollTo(0,0)));


const original=data.unanimous.original, changed=data.unanimous.amended;
$('three').innerHTML=table(['旧组 1,094 条','答对','假判真','未检出','真判假'],
  [original,changed].map((r,i)=>[!i,i?'双向采纳一致意见':'原 C',r.correct,r.strict,r.missed,r.fp]));
function numericErrors(){
  if(!data.triage)return;
  $('numericBlock').hidden=false;
  const group=$('numbersGroup').value,key=$('numbersDirection').value;
  const results=data.triage[group][key],n=results.numeric;
  const names={N:'数值与运算',U:'计量口径',Y:'时间参照',numeric:'三项合计',other:'其他问题'};
  const rows=Object.entries(names).map(([k,label])=>{
    const v=results[k], r=v.relation;
    return [k==='numeric',label,v.n,r.S,r.I,r.A,r.R];
  });
  const supported=key==='rejected'?'支持原句':'反驳原句';
  const intro=caption('共 '+results.all.n+' 条。','原始材料与原句的关系如下。');
  const narrative='三项合计的 '+n.n+' 条中，原 D 和 C 同样判错 '+n.same_both+' 条，D 弃答 '+n.D.U+' 条，D 原本正确 '+n.d_correct+' 条。原材料能'+supported+'的有 '+n.aligned+' 条。';
  const addon=group==='new'?'补充数字句后，C 有 '+n.supplement.correct+' 条转为判对，其中有依据的为 '+n.supplement.aligned_correct+' 条。':
    (n.aligned?'只保留核读者选定的引文后，这 '+n.aligned+' 条中 C 答对 '+n.aligned_cited_correct+' 条。':'');
  $('numbersTable').innerHTML=intro+table(['核验点','条数','支持','不足','歧义','反驳'],rows)+'<div class="note">'+narrative+addon+'</div>';
}
$('numbersGroup').onchange=numericErrors;$('numbersDirection').onchange=numericErrors;
function pieces(){
  if(!data.piece)return;
  $('pieceBlock').hidden=false;
  const x=data.piece[$('editGroup').value][$('editModel').value], m=x.view;
  const names={raw:'原材料',cited:'仅留引用',rest:'去掉引用',swap:'换成其他题材料',empty:'材料留空'};
  const subset=['raw','cited','rest','swap','empty'].filter(k=>m[k]);
  const grid=table(['材料','判真','判假','弃答','无效'],subset.map(k=>[k==='raw',names[k],m[k].T,m[k].F,m[k].U,m[k].invalid]));
  const others=m.cited?`有 ${x.proper_subset} 条只用了部分材料作引文。`:'本组包含无法核实的题目，只做错配与留空。';
  $('pieceSummary').innerHTML=caption('同一批 '+x.n+' 条。',others)+grid;
}
$('editGroup').onchange=pieces;$('editModel').onchange=pieces;
function showProspect(){
  const {directions,total,assumptions}=data.opportunity;
  const names={rejected:'真判假',approved:'假判真',true_abstained:'真例弃答',false_abstained:'反例弃答'};
  const rows=Object.entries(names).map(([k,name])=>{
    const v=directions[k];
    return [false,name,v.n,v.quantitative,v.candidate,v.overlap];
  });
  rows.push([true,'总失分',total.n,total.quantitative,total.candidate,total.overlap]);
  $('opportunity').innerHTML=table(['类型','失分','数量三类','同向线索','两者重合'],rows);
  const option=$('fixScope').value;
  const a=assumptions[option],gain=a.correct-assumptions.raw.correct;
  const threshold=321-assumptions.raw.correct;
  const note=gain>=threshold?'即便不伤到任何答对的题，也要救回至少 '+threshold+' / '+gain+' 条才能超过 80%。':
    '严格超过 80% 仍需净多对 '+(threshold-gain)+' 条。';
  $('prospectScore').innerHTML=table(['C','正确','假判真','未检出','真判假'],
    [[false,option==='raw'?'实测':'假设',a.correct+' / 400',a.strict,a.missed,a.fp],
     [false,'目标','≥321','≤12','≤30','≤50']])+
    '<div class="note">'+note+' 假判真计入未检出，三个风险上限也要同时满足。</div>';
}
$('fixScope').onchange=showProspect;
showProspect();
function explainCoverage(){
  const extra=$('cohort').value==='extra',k=extra?'extra':$('coverageGroup').value;
  $('coverageGroup').parentElement.hidden=extra;
  $('prospect').hidden=extra;
  const p=data.coverage[k];
  const labels=[['complete','已给全部不同段'],['screened_only','仅余疑似线索'],['expanded','放宽筛选还有段']];
  const bars=labels.map(([f,title])=>`<div class="meter"><span>${title}</span><i><i style="width:${pct(p[f],p.n)}"></i></i><b>${p[f]}</b></div>`).join('');
  const intro={
    rejected:'79 条误报中，原检索有据支持 1 条。扩大检索文件里的保留范围，复读可增加内容的 16 条，没有新增充分支持。',
    approved:'30 条假判真中，原检索未见整句反驳。扩大保留范围后，复读可补段落的 6 条，没有新增充分反驳。',
    main:'原检索中有据支持 22 条，有据反驳 9 条。可以增加内容的 52 条里，复读 51 条，另有 1 条未评。',
    extra:'这里只核对文件中的段落数量。300 条反例没有另做材料充分性核读。'
  };
  $('sourcePool').innerHTML=`<div class="sourceRows"><div><p class="small">${intro[k]}</p><b>${p.complete} / ${p.n}</b> 已给全部不同段</div><div>${bars}</div></div>`;
  const a=data.matched.rejected,b=data.matched.correct;
  $('comparison').innerHTML=k==='rejected'?table(['按数字题型配平后','误报组 71 条有支持','判对组 71 条有支持'],[
    [true,'原检索',a.raw,b.raw],[false,'另外加至多两句',a.full,b.full],[false,'另读核查稿短摘录',a.support,b.support]
  ])+'<p class="foot">一条对照未复核，配平时同步移去一条同题型误报。最后一行另读了原稿的有限摘录，可能带裁决措辞，未交给模型。不能把它看作普通的检索表现。</p>':
  '<p class="foot">按题内完全相同去重。疑似裁决线索也包括网址和普通词。700 条中没有一条仅因已保留三段而丢掉其他合格片段。</p>';
}
$('coverageGroup').onchange=explainCoverage;
function indexChanges(){
  if(!data.query_check)return;
  $('queryBlock').hidden=false;
  const extra=$('cohort').value==='extra';
  $('indexGroup').parentElement.hidden=extra;
  const b=data.query_check[$('indexModel').value][extra?'extra':$('indexGroup').value];
  const names={R:'原材料',H:'索引全部隐藏',O:'其他题对照词',W:'只列原句实词',N:'实词和数值',U:'实词和单位',Y:'实词和年份',A:'索引全部显示'};
  const labels=b.counts.R.truths||0;
  const hasTrue=labels>0,hasFalse=labels<b.n;
  const rows=Object.entries(names).map(([key,header])=>{
    const p=b.counts[key];return [key==='W',header,p.yes,p.no,p.abstain+p.invalid,
      hasFalse?p.strict:'—',hasFalse?p.missed:'—',hasTrue?p.fp:'—'];
  });
  const x=b.effects;
  const score=x.ci95?'判真比例的变化为 '+(100*x.yes_change).toFixed(2)+' 个百分点，按网站重抽的 95% 区间为 '+
    x.ci95.map(v=>(100*v).toFixed(2)).join(' 至 ')+' 个百分点。':'';
  const risks=(hasFalse?'新增假判真 '+x.new_strict+' 条，减少 '+x.removed_strict+' 条。':'')+
    (hasTrue?'新增真判假 '+x.new_fp+' 条，减少 '+x.removed_fp+' 条。':'');
  $('indexResult').innerHTML=caption('同样的 '+b.n+' 条，真例 '+labels+'，反例 '+(b.n-labels)+'。','从对照词换成本题实词，两边均隐藏数值、单位和年份。')+
    table(['输入','判真','判假','未答','假判真','未检出','真判假'],rows)+
    '<div class="note">换词后共 '+x.changed+' 条改变判断。其中 '+x.into_true+' 条转为真，'+x.out_of_true+' 条从真转走。'+risks+score+'</div>'+
    '<p class="small">未答包含弃答和无效输出。横线表示没有该类样本。</p>';
}
$('indexGroup').onchange=indexChanges;$('indexModel').onchange=indexChanges;
function showBasis(extra,method){
  const key=extra?'extra':'main',scores=data.supplement[key].scores[method],x=scores.raw,y=scores.full;
  const start=extra?'额外反例组':`主组答对数从 ${x.correct} 变为 ${y.correct}。`;
  $('riskNote').textContent=start+`假判真 ${x.strict} → ${y.strict}，含弃答未检出 ${x.missed} → ${y.missed}。`+
    (method==='C'?'同一改动在主组和额外反例组方向相反，不能直接采用。':'D 仍有大量弃答。');
  const line=(k,title)=>{const v=data.proven[k][method];return [k==='full',title,v.aligned,v.insufficient,v.ambiguous,v.opposite]};
  $('provenance').innerHTML=extra?'':'<h4>按作者标签答对的新闻里，依据怎样？</h4>'+
    table(['输入','同向有据','材料不足','有歧义','方向相反'],[line('raw','原检索'),line('full','补充后')])+
    '<p class="small">真例要求整句有支持，反例要求至少一项可比事实有反驳。仍是同一 Agent 核读。</p>';
}
const jointLabels={'00':'原输入','01':'原输入，移去联合特征','11':'加提示，超长缺失','10':'加提示，保留原联合特征'};
$('limits').innerHTML=table(['输入','三类答对','二类答对','假判真','未检出','真判假'],
  ['00','01','11','10'].map(k=>{const x=data.joint[k];return [k==='10',jointLabels[k],x.tri,x.binary,x.strict,x.missed,x.fp]}));
function referenceReport(){
  if(!data.reference)return;
  $('boundBlock').hidden=false;
  const group=$('sourceSeries').value, p=data.reference[group];
  const d=p.counts.D, exp=p.rules.explicit;
  const labels={D:'原 D',legacy:'旧程序接手 D',explicit:'新程序接手 D',C:'原 C'};
  $('newResult').innerHTML=caption(`全部 ${p.n} 条中，三类计分 ${p.scored} 条，二类 ${d.n_binary} 条。`,
    `真例 ${d.truths}，反例 ${d.falsehoods}，不足 ${d.unknown}。`)+
    table(['判断器','三类答对','二类答对','假判真','未检出','真判假'],['D','legacy','explicit','C'].map(k=>{
      const r=p.counts[k];return [k==='explicit',labels[k],r.correct,r.correct_binary,r.strict,r.missed,r.fp]}))+
    `<div class="note">能匹配到至少一条观测的有 ${p.observations} 条。新程序解析 ${exp.routed} 条，能直接判真的或判假的有 ${exp.binary} 条，其中 ${exp.correct} 条符合原标签。全组分母保留未接手的题。</div>`;
}
$('sourceSeries').onchange=referenceReport;
const checks=[
  ['严格的时间边界','“在 1995 年以前”不包含 1995 年。两个年份相同，条件仍不成立。'],
  ['较早的一年','1994 在界线之前，没有数值冲突。程序不负责证明整条新闻。'],
  ['建造和维修','维修日期没有给出建造日期。需要继续查证，不能因为出现了 1996 就判假。'],
  ['严格超过','40 没有超过 40。即使两个数完全相同，也能发现冲突。'],
  ['至少','“至少 40”包括 40。数字和边界条件相容。'],
  ['不是同一年','2019 年有 39 个职位，无法排除 2020 年有更多。'],
  ['可换算的单位','10 吨是 10,000 千克，换算后两个数相等。'],
  ['可比的反证','买入的 8,500 千克只有 8.5 吨，小于所说的 10 吨。'],
  ['购买和售出','动词不同，买入和售出的重量可能不相等。'],
  ['重量和容量','升是容量单位。没有额外信息不能换算成吨。'],
  ['两种下界','“至少 35”与“多于 40”有重合，可以同时成立。'],
  ['多个来源','一段与原句冲突，另一段没有冲突。程序保留每段的检查，不直接接手。']
];
checks.forEach((x,i)=>$('checkChoice').add(new Option(String(i+1).padStart(2,'0')+' · '+x[0],i)));
function showCheck(){
  const i=+$('checkChoice').value,v=data.check_examples[i];
  const emphasis=(s,span)=>span?esc(s.slice(0,span[0]))+'<mark>'+esc(s.slice(...span))+'</mark>'+esc(s.slice(span[1])):esc(s);
  $('pairedText').innerHTML=`<h4>原句</h4><p lang="en">${emphasis(v.text,v.checks[0]?.claim)}</p><h4>材料</h4>`+
    v.evidence.map((t,j)=>`<p lang="en">${emphasis(t,v.checks.find(x=>x.segment===j+1)?.evidence)}</p>`).join('')+
    `<div class="result ${v.veto?'conflict':''}"><b>${v.veto?'有可比冲突，提议拦截':'保留原判'}</b>　${checks[i][1]}</div>`;
}
$('checkChoice').onchange=showCheck;
function revisions(){
  if(!data.revision)return;
  $('revisionBlock').hidden=false;$('carryBlock').hidden=false;
  const name=$('editTopic').value,block=data.revision[name], a=block.arms,r=a.C,n=a.C_check;
  const keys=['D','D_check','C','C_check','C_date','C_value','C_literal'];
  const labels={D:'原 D',D_check:'D 加检查',C:'原 C',C_check:'C 加检查',C_date:'C 仅限时间',C_value:'C 仅限数值',C_literal:'C 数字缺字面对应就拦'};
  const absence=name==='missing';
  const header=absence?['方法','整对答对','单条答对','不足判真','不足判假','真判假']:['方法','整对答对','单条答对','假判真','未检出','真判假'];
  const intro=name==='development'?'开发题已看过结果，仅供回归。':(absence?'一例支持，另一例材料不足。':'一例支持，另一例反驳。');
  $('editResult').innerHTML=caption(`${r.pairs} 对，${r.n} 份输入。`,intro)+table(header,keys.map(k=>{
    const x=a[k];return [k==='C_check',labels[k],x.both,x.correct,absence?x.nei_to_true:x.strict,absence?x.nei_to_false:x.missed,x.fp];
  }))+
    `<div class="note">C 加检查后多答对了 ${n.pair_gain} 对，原来答对的损失 ${n.pair_loss} 对。${absence?'有 '+n.nei_shift+' 条本应弃答的材料从判真转为判假，仍然错误。':'挽回 '+n.caught+' 条假判真，新增 '+n.rejected+' 条真判假。'}单条正确率 ${pct(r.correct,r.n)} → ${pct(n.correct,n.n)}。</div>`;
  if(name==='main'){
    const span=n.unscaled_joint_change95.map(x=>(100*x/r.pairs).toFixed(2)).join(' 至 ');
    const delta=(100*(n.both-r.both)/r.pairs).toFixed(2);
    $('editResult').innerHTML+='<p class="small">整对答对率变化 '+delta+' 个百分点，按完整修订对重抽的 95% 区间为 '+span+
       ' 个百分点。单条答对与整对答对使用不同分母。</p>';
  }
  const replay={history:'旧 1,094 条',news:'新 400 条',extra:'额外 300 条反例'};
  $('carry').innerHTML=table(['新闻组','共改判','纠正假判真','新增真判假'],Object.keys(replay).map(k=>{
    const v=data.revision[k].arms.C_check;return [false,replay[k],v.changed,v.caught,k==='extra'?'无真例':v.rejected];
  }));
}
$('editTopic').onchange=revisions;
const safeNames=['年初之前','恰在同一年','年末以后','早于所说界限','小于给定预算','超出预算上界','面积比界限大','面积不到下界','公元前年份','另一种纪年写法','总数和子集','同一售票口径','缺少参照年','全职与全部','截至和当年','吨和千克不相等','单位换算后相等','购买与出售','人数和剂数','同一指标不同年','宣布与实际发生','约在某年','年末以前','数量词在后','不同计费周期','同一计费周期'];
safeNames.forEach((name,i)=>$('safeChoice').add(new Option(String(i+1).padStart(2,'0')+' · '+name,i)));
function showSafe(){
  const v=data.safe_examples[$('safeChoice').selectedIndex], pair=v.checks[0];
  const text=(s,o)=>o?esc(s.slice(0,o[0]))+'<mark>'+esc(s.slice(...o))+'</mark>'+esc(s.slice(o[1])):esc(s);
  const action=v.veto?'仍建议拦截':v.original?'撤回拦截':v.reason==='review'?'仅提示复核':'保留原判';
  $('safeText').innerHTML='<h4>原句</h4><p lang="en">'+text(v.text,pair?.claim)+'</p>'+
    '<h4>材料</h4><p lang="en">'+text(v.evidence[0],pair?.evidence)+'</p>'+
    '<div class="result '+(v.veto?'conflict':'')+'"><b>第一版'+(v.original?'建议拦截':'未拦截')+' → 第二版'+action+
    '</b><br>'+esc(v.explanation)+'</div>';
}
function guard(){
  if(!data.guard)return;
  $('guardReport').hidden=false;
  const set=$('guardSet').value, absence=set==='missing', model=$('guardModel').value;
  const a=data.guard[set][model], j=a.J, x=a.from_K;
  const arm={raw:model+' 原判断',K:'加第一版 K',J:'加第二版 J'};
  const body=Object.entries(arm).map(([k,name])=>{
    const v=a[k];return [k==='J',name,v.both,v.correct,absence?v.nei_to_true:v.strict,absence?v.nei_to_false:v.missed,v.fp];
  });
  const title=['条件','整对','单侧',absence?'不足判真':'假判真',absence?'不足判假':'未检出','真判假'];
  const trade=absence?'另有 '+x.nei_preserved_true+' 条材料不足的输入因撤回而保留判真，仍然失分。':
             (x.missed_again?'多放过 '+x.missed_again+' 条反例。':'没有新增放过的反例。');
  const rescued=x.restored_true?'第二版比第一版少误报 '+x.restored_true+' 条真例。':'第二版和第一版的误报数相同。';
  $('guardTable').innerHTML=caption(j.pairs+' 对，共 '+j.n+' 份输入。','整对和单侧均列答对数。同一主张的两份材料都判对才算整对答对。')+
    table(title,body)+'<div class="note">'+rescued+trade+
    '整对由错转对 '+x.gain+' 对，由对转错 '+x.loss+' 对。</div>';
}
$('safeChoice').onchange=showSafe;$('guardModel').onchange=guard;$('guardSet').onchange=guard;
showSafe();guard();
audit();numericErrors();pieces();nextKind();news();series();reference();referenceReport();showCheck();revisions();navigate();
