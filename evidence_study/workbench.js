'use strict';
// All controls use the same base-unit conversion constants as evidence_study.arithmetic.
function checkQuantity(spec,query,rows) {
  function ensure(ok,msg) { if (!ok) throw new Error(msg); }
  function rational(n,d=1n) {
    ensure(d>0n,'分母必须为正。');
    let a=n<0n?-n:n, b=d;
    while (b) [a,b]=[b,a%b];
    return {n:n/a,d:d/a};
  }
  function parse(value) {
    const s=String(value).trim();
    ensure(s.length<=64,'请把数字控制在 64 个字符以内。');
    if (/^[+-]?\d+\/[1-9]\d*$/.test(s)) {
      const [n,d]=s.split('/'); return rational(BigInt(n),BigInt(d));
    }
    ensure(/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(s),'请输入整数、有限小数或分数。不要输入单位、千位逗号或百分号。');
    const places=(s.split('.')[1]||'').length;
    return rational(BigInt(s.replace('.','')),10n**BigInt(places));
  }
  function exact(x) { return x.d===1n?String(x.n):String(x.n)+'/'+String(x.d); }
  function pretty(x) {
    if(x.d===1n)return exact(x);
    const n=x.n<0n?-x.n:x.n;
    let rest=n%x.d,part='';
    for(let i=0;rest && i<5;i++){rest*=10n;part+=String(rest/x.d);rest%=x.d;}
    const decimal=(x.n<0n?'-':'')+String(n/x.d)+'.'+part;
    return rest?exact(x)+'（约 '+decimal+'…）':decimal;
  }
  const multiply=(x,y)=>rational(x.n*y.n,x.d*y.d);
  const divide=(x,y)=>rational(x.n*y.d,x.d*y.n);
  const minus=(x,y)=>rational(x.n*y.d-y.n*x.d,x.d*y.d);
  const year=y=>Number.isInteger(y)&&y>=1&&y<=9999;
  const q=query, mode=q.mode||'level', op=q.op||'eq', sign=q.direction??1;
  const trace=[], used=[];
  const no=(reason,prompt)=>({verdict:'U',reason,prompt,trace,used});
  ensure(['level','delta','relative','points','multiple'].includes(mode)&&['eq','gt','ge','lt','le'].includes(op),'请明确比较方式。');
  ensure(sign===1||(sign===-1&&['delta','relative','points'].includes(mode)),'变化方向不明确。');
  ensure(year(q.year),'请填写目标年。');
  ensure(mode==='level'?q.start==null:year(q.start)&&q.start<q.year,'请填写早于目标年的起点年。');
  const tol=parse(q.tolerance??0), want=parse(q.value);
  ensure(tol.n>=0n && (op==='eq'||tol.n===0n),'容差不能为负，只有等值比较才可设置容差。');
  const output=spec[q.unit];
  if(!output)return no('unknown_requested_unit','缺少原句单位的换算规则。');
  for(const r of rows){ ensure(year(r.year),'请完整填写已用行的年份和数值。'); parse(r.value); }
  const matches=rows.map((r,i)=>({...r,line:i+1})).filter(r=>r.entity===q.entity&&r.metric===q.metric);
  if(!matches.length)return no('missing_subject_or_metric','还没有同一对象、同一指标的记录。');
  const selected=matches.filter(r=>(r.scope||'')===(q.scope||''));
  const scope=()=>no('different_scope','请补同一统计口径的记录。每人、每户和总量需要不同的分母。');
  if(!selected.length)return scope();
  const needed=mode==='level'?[q.year]:[q.start,q.year];
  const cells=[];
  for(const y of needed){
    const available=selected.filter(r=>r.year===y);
    if(!available.length){
      if(matches.some(r=>r.year===y))return scope();
      return no(y===q.start?'missing_reference':'missing_target','缺少'+(y===q.start?'起点':'目标')+'年 '+y+' 的记录。不能用相邻年份代替。');
    }
    const unique=new Map();
    for (const r of available) {
      const info=spec[r.unit];
      if(!info)return no('unknown_observed_unit','记录的单位暂时不能换算。');
      const value=parse(r.value), amount=multiply(value,parse(info.factor)), unit=info.group;
      unique.set(unit+':'+exact(amount),{unit,amount});
      used.push(r.line);
      trace.push(y+' 年　'+pretty(value)+' '+info.title+(unit!==r.unit?' = '+pretty(amount)+' '+spec[unit].title:''));
    }
    if(unique.size>1)return no('conflicting_observations',y+' 年存在不同数值或不同计量对象。请先查明差异，不任选其中一个。');
    cells.push([...unique.values()][0]);
  }
  let {unit,amount:raw}=cells.at(-1);
  const start=cells[0].amount,end=raw;
  if(cells[0].unit!==unit)return no('different_units_between_years','起点与终点的单位无法互换。请核实两年的计量对象。');
  if(mode!=='level'){
    if(['multiple','relative'].includes(mode)&&start.n<=0n)return no('nonpositive_base','起点小于或等于零，无法按此定义计算相对变化或倍数。');
    const pair=sign===1?[end,start]:[start,end];
    const difference=minus(...pair), a='('+pretty(pair[0])+')', b='('+pretty(pair[1])+')';
    if(mode==='multiple'){
      raw=divide(end,start);unit='factor';
      trace.push('倍数　'+a+' ÷ '+b);
    }else if(mode==='relative'){
      raw=multiply(divide(difference,start),parse(100));unit='%';
      trace.push((sign===1?'增幅':'降幅')+'　['+a+' − '+b+'] ÷ ('+pretty(start)+') × 100%');
    }else{
      if((mode==='points')!==(unit==='%'))return no('wrong_change_mode','只有两个百分数作差才能得到百分点。金额或数量请选增加量或减少量。');
      raw=difference;
      if(mode==='points')unit='pp';
      trace.push((sign===1?'期末减起点':'起点减期末')+'　'+a+' − '+b);
    }
  }
  if(unit!==output.group)return no('dimension_mismatch','记录得出的是“'+spec[unit].title+'”，原句要求“'+output.title+'”。请补同单位的材料或另给换算依据。');
  const actual=divide(raw,parse(output.factor)), diff=minus(actual,want);
  const ok={eq:(diff.n<0n?-diff.n:diff.n)*tol.d<=tol.n*diff.d,
    gt:diff.n>0n,ge:diff.n>=0n,lt:diff.n<0n,le:diff.n<=0n}[op];
  const condition={eq:'等于',gt:'超过',ge:'至少为',lt:'少于',le:'至多为'}[op];
  const prompt='实算 '+pretty(actual)+' '+output.title+'，原句要求'+condition+' '+pretty(want)+
    (tol.n?' ± '+pretty(tol):'')+' '+output.title+'。';
  return {verdict:ok?'T':'F',reason:ok?'consistent':'contradiction',computed:exact(actual),prompt,trace,used};
}

// Named conventions only. Never silently discard a comma in an unexplained format.
function decimalString(value,style='plain') {
  const text=String(value).trim();
  const formats={
    plain:/^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$/,
    grouped:/^[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?$/,
    comma:/^[+-]?(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)(?:,[0-9]+)?$/
  };
  if(!Object.hasOwn(formats,style)||text.length>64||!text)throw new Error('请填写 1 至 64 个字符的数值并指定格式。');
  if(/^[+-]?[0-9]+\/[1-9][0-9]*$/.test(text))return text;
  if(!formats[style].test(text))throw new Error('请核对小数点和千位分隔符，或按 1/4 的形式输入分数。');
  if(style==='grouped')return text.replaceAll(',','');
  if(style==='comma')return text.replaceAll('.','').replace(',','.');
  return text;
}
// Resolve a single Gregorian observation year. Never default to the current year.
// Manual values are separate, so a missing anchor cannot reuse an old year.
function resolveYears({source,spoken,lag,anchor,back,base,target,level}){
  const year=v=>/^\d{1,4}$/.test(v)?Number(v):0;
  const trace=[];
  const stop=reason=>({trace,reason});
  if(source==='manual')return {year:year(target),start:level?undefined:year(base),trace};
  if(source!=='relative')return stop('先确认统计区间和时间参照。财年或滚动期间不能直接按公历年比较。');
  if(!/^\d{4}$/.test(spoken)||!year(spoken))return stop('请填四位发言年。发言时间不明，不能默认按今天计算。');
  if(!['0','1','2'].includes(lag))return stop('请选择原句说的是当年、去年还是前年。');
  const end=Number(spoken)-Number(lag);
  if(end<1)return stop('目标年超出支持的公历范围。');
  trace.push('目标年　'+spoken+' − '+lag+' = '+end+' 年');
  if(level)return {year:end,trace};
  if(!['target','spoken','explicit'].includes(anchor))return stop('请先确认基年是从目标年、发言年倒推，还是原句直接给出的。');
  let start;
  if(anchor==='explicit'){
    start=year(base);
    if(!start)return stop('请填原句明确给出的起点年。');
    trace.push('起点年　原句给出 '+start+' 年');
  }else{
    if(!year(back))return stop('请输入正整数，说明从参照年往前几年。');
    const from=anchor==='target'?end:Number(spoken);
    start=from-year(back);
    if(start<1)return stop('起点年超出支持的公历范围。');
    trace.push('起点年　从'+(anchor==='target'?'目标年':'发言年')+'算，'+from+' − '+year(back)+' = '+start+' 年');
  }
  if(start>=end)return stop('起点必须早于目标年。请核实“之前”相对哪个时点。');
  return {year:end,start,trace};
}
if(typeof module!=='undefined'&&module.exports) {
  module.exports=checkQuantity;
  module.exports.resolveYears=resolveYears;
  module.exports.decimalString=decimalString;
}

if(typeof document!=='undefined'){
  (function initWorkbench(){
    const el=id=>document.getElementById(id);
    el('liveOutcome').onclick=e=>{e.preventDefault();el('calculation').scrollIntoView({block:'center'});};
    const model=JSON.parse(el('data').textContent).workbench;
    function options(node,values){
      for(const [code,label] of Object.entries(values))node.add(new Option(label,code));
    }
    const scopes={'':'同口径原值',household:'每户',resident:'每人'};
    const units=Object.fromEntries(Object.entries(model.units).map(([k,v])=>[k,v.title]));
    options(el('qScope'),scopes);options(el('qUnit'),units);
    const styles={plain:'小数点 1234.5',grouped:'千位逗号 1,234.5',comma:'小数逗号 1.234,5'};
    for(const node of el('notations').querySelectorAll('select'))options(node,styles);
    const lines=Array.from({length:3},(_,i)=>{
      const grid=document.createElement('div');grid.className='workGrid recordRow';
      grid.setAttribute('role','group');grid.setAttribute('aria-label','材料第 '+(i+1)+' 行');
      function add(key,title,values){
        const label=document.createElement('label');label.textContent=title;
        const node=document.createElement(values?'select':'input');
        node.id='row'+i+key;
        if(values)options(node,values);
        else {node.type='text';node.inputMode=key==='year'?'numeric':'decimal';node.maxLength=key==='year'?4:64;}
        label.append(node);grid.append(label);return node;
      }
      el('entryRows').append(grid);
      return {year:add('year','记录 '+(i+1)+' · 年份'),value:add('value','材料数值'),unit:add('unit','记录单位',units),
              scope:add('scope','统计口径',scopes)};
    });
    model.presets.forEach((r,i)=>el('preset').add(new Option(String(i+1).padStart(2,'0')+' · '+r.name,i)));
    el('preset').add(new Option('13 · 小数逗号与百万','localized'));
    el('preset').add(new Option('从空白开始','custom'));
    function show(status,title,paragraph,trace=[]){
      const box=el('calculation');
      box.className='answer_'+status;
      el('liveOutcome').className=box.className;
      el('liveOutcome').textContent=title+'　'+paragraph;
      const heading=document.createElement('h3');heading.textContent=title;
      const explanation=document.createElement('p');explanation.textContent=paragraph;
      box.replaceChildren(heading,explanation);
      if(trace.length){
        const list=document.createElement('ol');
        trace.forEach(step=>{const li=document.createElement('li');li.textContent=step;list.append(li);});
        box.append(list);
      }
    }
    function year(v){return /^\d{1,4}$/.test(v)?Number(v):0;}
    function update(){
      const val=k=>el(k).value;
      const mode=val('operation').replace('-',''),fixed={relative:'%',points:'pp',multiple:'factor'}[mode];
      const source=val('yearSource'),relative=source==='relative',level=mode==='level';
      const showStart=source==='manual'||(relative&&!level&&val('baseAnchor')==='explicit');
      el('yearGuide').hidden=!relative;
      el('targetLabel').hidden=source!=='manual';
      el('baseLabel').hidden=!showStart;
      el('baseYear').disabled=level||!showStart;
      el('targetYear').disabled=source!=='manual';
      el('baseAnchor').disabled=level;
      el('baseLag').disabled=level||!['spoken','target'].includes(val('baseAnchor'));
      const years=resolveYears({source,level,spoken:val('spoken').trim(),lag:val('targetLag'),
        anchor:val('baseAnchor'),back:val('baseLag').trim(),base:val('baseYear').trim(),target:val('targetYear').trim()});
      const output=el('calendarText');
      output.hidden=source==='manual';
      output.textContent=[...years.trace,years.reason].filter(Boolean).join('。');
      output.dataset.status=years.reason?'pending':'resolved';
      el('qUnit').disabled=!!fixed;
      if(fixed)el('qUnit').value=fixed;
      el('tolerance').disabled=val('compareOp')!=='eq';
      if(el('tolerance').disabled)el('tolerance').value='0';
      el('notationHint').textContent='';
      el('notations').dataset.invalid='false';
      if(years.reason){
        show('U','时间参照不足',years.reason,years.trace);
        return;
      }
      if(val('comparable')!=='yes'){
        show('U','先核对原句与材料',val('comparable')==='no'?
          '对象、动作或统计方法不一致，不能直接比较。请找同一件事的材料。':
          '请先确认对象、动作和统计方法一致。数字接近也不能省略这一步。');
        return;
      }
      const fields={entity:'subject',metric:'metric'};
      const q={...fields,year:years.year,mode,unit:val('qUnit'),op:val('compareOp'),
        value:val('expect'),tolerance:val('tolerance'),scope:val('qScope'),
        direction:val('operation').startsWith('-')?-1:1};
      if(mode!=='level')q.start=years.start;
      const hints=[];
      const config=el('notations');
      function convert(s,field,title){
        const style=val(field);
        try{
          const out=decimalString(s,style);
          if(style!=='plain' && s!=='0')hints.push(title+'的 '+s+' 按 '+out+' 读取');
          return out;
        }catch(error){
          if(s && /[.,，。．]/.test(s)){
            config.open=true;
            config.dataset.invalid='true';
            el('notationHint').textContent=title+'的格式尚未确认。请检查分组和小数符号。';
          }
          throw new Error(title+'　'+error.message);
        }
      }
      try{
        q.value=convert(q.value,'queryNotation','原句');
        q.tolerance=convert(q.tolerance,'queryNotation','容差');
        const records=lines.flatMap((line,i)=>{
          if(!(line.year.value.trim()||line.value.value.trim()))return [];
          return [{...fields,year:year(line.year.value.trim()),
             value:convert(line.value.value.trim(),'row'+i+'notation','记录 '+(i+1)),
             unit:line.unit.value,scope:line.scope.value}];
        });
        if(hints.length)el('notationHint').textContent=hints.join('。')+'。请核实归一后的数值。';
        const result=checkQuantity(model.units,q,records);
        show(result.verdict,({T:'数量条件成立',F:'数量条件冲突',U:'材料不足以比较'})[result.verdict],result.prompt,
             [...years.trace,...hints,...(result.trace||[])]);
      }catch(error){
        show('U','请检查输入',error.message);
      }
    }
    function reset(){
      const choice=el('preset').value;
      const template=choice==='localized'?model.localized:model.presets[choice];
      const q=template?.query||{mode:'level',unit:'persons'};
      el('notations').open=choice==='localized';
      el('queryNotation').value=q.style||'plain';
      el('yearSource').value='manual';
      for(const id of ['spoken','targetLag','baseAnchor','baseLag'])el(id).value='';
      el('comparable').value=template?'yes':'unknown';
      el('operation').value=(q.direction===-1?'-':'')+(q.mode||'level');
      for(const [id,val] of Object.entries({baseYear:q.start,targetYear:q.year,compareOp:q.op||'eq',expect:q.value,
                                            qUnit:q.unit,qScope:q.scope||'',tolerance:q.tolerance??0})){
        el(id).value=val??'';
      }
      lines.forEach((line,i)=>{
        const obs=template?.observations[i];
        const first=template?.observations[0];
        el('row'+i+'notation').value=obs?.style||'plain';
        line.year.value=obs?.year??'';line.value.value=obs?.value??'';
        line.unit.value=obs?.unit||first?.unit||'persons';
        line.scope.value=obs?.scope||first?.scope||'';
      });
      update();
    }
    el('tool').addEventListener('input',event=>{if(event.target!==el('preset'))update();});
    el('tool').addEventListener('change',event=>event.target===el('preset')?reset():update());
    el('resetTool').onclick=reset;
    el('tool').querySelectorAll('input').forEach(node=>node.autocomplete='off');
    el('clearRows').onclick=()=>{lines.forEach(r=>{r.year.value='';r.value.value='';});update();lines[0].year.focus();};
    reset();
  })();
}
