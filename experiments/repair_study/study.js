(()=>{
'use strict';
const dataset=JSON.parse(document.getElementById('figures').textContent);
const app=document.getElementById('root');
const local=Boolean(dataset.cases);
const Y='joint.Y',X='aligned.X',D='aligned.D',L='literal.D',YA='original.Y',YC='supplement.Y';
const batches={late:'较晚组',early:'较早组'};
const yard={'aligned.X':'上一轮 X','aligned.D':'3B 原材料','literal.D':'3B 词项','expanded.X':'X 换材料','joint.D':'3B 合读','expanded.D':'3B 补查',
 'literal.X':'X 词项','joint.Y':'本轮 Y','original.Y':'Y 只读原材料','supplement.Y':'Y 只读补查',
 'joint.refit_A':'只用原材料重训','joint.refit_C':'只用补查重训','joint.no_links':'Y 去局部条件','joint.no_tail':'Y 去续写分',
 'joint.no_surface':'Y 去外部特征','joint.no_joint':'Y 去合读问法','joint.no_nine':'Y 去 9B','joint.add_nine':'Y 加 9B',
 'joint.joint_four':'只用合读 4B 训练','joint.joint_nine':'只用合读 9B 训练','joint.direct':'合读 4B 核支持','joint.match':'合读 4B 找反驳',
 'nine.direct':'合读 9B 核支持','nine.match':'合读 9B 找反驳','aligned.direct':'原材料 4B 直读','aligned.match':'原材料 4B 对条件',
 'expanded.direct':'补查 4B 直读','expanded.match':'补查 4B 对条件','literal.direct':'词项 4B 直读','literal.match':'词项 4B 对条件'};
const sections=['验收','同题变化','初抽与删句','数字试验','逐题查看','全量核读','达标距离'];
const rulings={S:'支持',R:'反驳',U:'不足',I:'无效'};
const truth={S:'真例',R:'反例',U:'原生不足'};
const skey={year:'时间',number:'数字',unit:'单位',speech:'转述',negation:'否定',multi:'多项'};
const causes={S:'支持整句',R:'明确反驳',U:'不足',T:'只缺日期，偏支持',D:'只缺日期，偏反驳',E:'无关或没有正文',A:'对象或事件',N:'数量或范围',V:'成立情况或归因',P:'缺重要事实',C:'歧义或冲突'};
const sources={A:'原材料',C:'补查材料',J:'合在一起',H:'指定摘录'};
const numTags={original:'原文',convert:'等值换算',magnitude:'同比幅度',unit:'金额单位',year:'年度',period:'当月与累计',entity:'交换对象',delete_false:'撤掉反证',delete_true:'撤掉支持',wrong_year:'只留上年'};
const numericNames={D:'原 3B',X:'上一轮 X',Y:'本轮 Y',table:'结构化读表',four_direct:'4B 核支持',four_match:'4B 找反驳',nine_direct:'9B 核支持',nine_match:'9B 找反驳'};
const st={part:local?4:0,group:'late',base:X,view:'J',id:1,grouping:'main',condition:'any',filter:'*',limit:'all',caseTag:'any',caseRead:'any',prob:'Y',swapMethod:'Y',time:'answer',pause:'R',reading:'all',compare:'both',mode:'unrestricted',riskBand:'bounded',excerpt:'answer'};
const el=(tag,cl,...nodes)=>{
 const t=document.createElement(tag);
 if(cl)t.className=cl;
 nodes.flat(Infinity).forEach(n=>{if(n!==null&&n!==undefined&&n!==false)t.append(n instanceof Node?n:String(n))});
 return t
};
const box=(cl,...n)=>el('div',cl,...n);
const card=(...n)=>el('section','card',...n);
const bold=t=>el('b','',t);
const note=t=>el('p','small',t);
const count=(...x)=>x.reduce((a,b)=>a+b,0);
const h=t=>el('h2','',t);
const top=(txt,...children)=>box('top',h(txt),...children);
const pill=(txt,cl='')=>el('span','tag '+cl,txt);
const pct=(v,n=1)=>n?(100*v/n).toFixed(2)+'%':'—';
const signed=v=>(v>0?'+':'')+String(v);
const pp=v=>(v>0?'+':'')+(100*v).toFixed(2);
const band=b=>b.map(pp).join(' 至 ');
const title=k=>yard[k]||k;
const subset=(ls,fn)=>ls.filter(fn).length;
function btn(t,click,active,cl=''){
 const b=el('button',cl,t);b.type='button';b.onclick=click;
 if(typeof active==='boolean')b.setAttribute('aria-pressed',String(active));
 return b
}
function pick(label,key,options){
 const s=el('select');s.setAttribute('aria-label',label);
 for(const [k,v] of Object.entries(options)){const opt=el('option','',v);opt.value=k;s.append(opt)}
 s.value=st[key];
 s.onchange=()=>{st[key]=s.value;draw()};
 return el('label','',label,s)
}
function table(cols,rows,focus=[],caption='结果明细'){
 const t=el('table');t.setAttribute('aria-label',caption);
 const head=el('tr','',cols.map(k=>el('th','',k)));
 t.append(el('thead','',head));
 const body=el('tbody');
 for(const row of rows){
   const tr=el('tr',focus.includes(row[0])?'focus':'',row.map(v=>el('td','',v)));
   body.append(tr)
 }
 t.append(body);
 const area=box('frame',t);area.tabIndex=0;return area
}
function stat(label,value,sub,positive=null){
 return box('kpi '+(positive==null?'':positive?'positive':'negative'),bold(label),el('strong','',value),el('small','',sub))
}
function bar(label,n,max,color=''){
 const fill=box('fill '+color);
 fill.style.width=(max>0?100*n/max:0)+'%';
 return box('block',box('label',label,bold(n+' / '+max)),box('rail',fill))
}
const setGroup=()=>box('pairnav',Object.keys(batches).map(g=>btn(batches[g],()=>{st.group=g;st.id=1;draw()},g===st.group)));
const intro='每组主组 200 真、200 假。另留 200 个反例查漏检，120 条原生不足查停判。三组分开看。';
const metricHeader=['系统','答对 /400','准确率','假判真','未检出','真判假','额外假判真','额外未检出','不足保留'];
const metricRow=(k,x)=>[title(k),x.correct,pct(x.correct,x.n),x.strict,x.missed,x.fp,x.extra_strict,x.extra_missed,x.unknown_kept];
function overview(n,view){
 const p=n.primary,x=n.prior,a=p.metrics,b=x.before;
 const stats=box('stats',stat('本轮主组准确率',pct(a.correct,a.n),a.correct+'/400，比 X '+signed(a.correct-b.correct)+' 条',a.correct>320&&a.correct>b.correct),
  stat('反例被判支持',a.strict+' / 200','X 为 '+b.strict+' 条，绝对上限 20',a.strict<=b.strict&&a.strict<=20),
  stat('反例没有被检出',a.missed+' / 200','X 为 '+b.missed+' 条，绝对上限 30',a.missed<=b.missed&&a.missed<=30),
  stat('真例被判反驳',a.fp+' / 200','X 为 '+b.fp+' 条，两套 D 要求至多 '+p.limits.fp,a.fp<b.fp&&a.fp<=p.limits.fp));
 const main=[L,D,X,YA,YC,Y];
 const aside=Object.keys(n.all).filter(k=>!main.includes(k));
 const numbers=table(metricHeader,main.map(k=>metricRow(k,n.all[k])),[title(Y)]);
 const comp=card(top('同一批题上的各项表现',pill(batches[st.group])),note(intro),numbers,
 note('两种漏检各以 200 个反例为分母。未检出包括判真、判不足及无效。真判假只数明确反驳。主组不足仍计错，原生不足保留以 120 条为分母。'),
 el('details','block',el('summary','','查看其余材料、模型和去掉单项信息的对照'),table(metricHeader,aside.map(k=>metricRow(k,n.all[k]))),
 note('“只读”沿用 Y 的训练结果，把剩下的一份材料同时给两个位置并去除重复。“重训”只使用单侧信息训练。')),
 box('call','Y 的单项 95% 区间为 '+p.bands.correct.map(t=>pct(t)).join(' 至 ')+'。对同题 X 的增量区间，按真假分开重抽为 '+band(x.delta.stratified)+' 个百分点，按整对重抽为 '+band(x.delta.pairs)+' 个百分点。'));
 const checks=card(top('逐项验收',pill('两批分开验收')),
   table(['比较对象','多答对','分层下限','配对下限','计数要求','漏检上界'],[L,D,X].map(k=>{
    const c=k===X?x:p.comparators[k],ds=k===X?x.delta:c.confidence;
    const known=k===X?c.passed_counts:(c.checks.not_higher&&c.checks.plus20);
    return [title(k),signed(ds.delta),pp(ds.stratified[0]),pp(ds.pairs[0]),known?'通过':'未通过',
      (k===X?c.confidence.nonincrease:c.checks.bounded)?'全部 ≤ 0':'有正值']
   })),
   note('表中下限用百分点表示。比 D 至少多答对 20 题且各项风险不高于 D。比 X 至少多答对 1 题，真判假减少，两组的两种漏检都不增加。'),
   box('box '+(!p.numeric_pass||!x.passed?'warning':''),'绝对门槛与两套 D 的要求'+(p.numeric_pass?'通过':'未全部通过')+'。相对 X 的计数和区间要求'+(x.passed?'通过':'未全部通过')+'。尚无独立人工复核结论。'));
 const risks=card(h('同一反例新增与消除的风险'),table(['参照','指标','原有','现在','新增','消除','差值','单侧上界'],
 [X,D,L].flatMap(k=>Object.entries({strict:'假判真',missed:'未检出',extra_strict:'额外假判真',extra_missed:'额外未检出'}).map(([v,t])=>{
 const z=(k===X?x:p.comparators[k]).risks[v];
 return [title(k),t,z.before,z.after,z.added,z.removed,pp(z.change),el('b',z.limit>0?'bad':'good',pp(z.limit))]}))),
 note('差值与上界都以百分点表示。新增与消除分别取单侧 97.5% 二项界，得到差值的保守单侧 95% 上界。上界为正时，仍不能排除总体风险上升。'));
 view.append(stats,comp,checks,risks)
}
function distance(view){
 const group=dataset.limits[st.group],mode=st.mode,goal=st.compare;
 const variant=group[mode],base=variant[goal],lo=base.lower_with_risk;
 const controls={base:'绝对要求和两套 3B',both:'再加上与 X 的比较'};
 const options={unrestricted:'Y 的任何错误都能纠正',readable:'只纠正合读有依据的错误',gained:'只纠正补查后才有依据的错误',
   relaxed:'合读有依据，或仅缺时间且假定吻合'};
 const metrics={correct:'答对 /400',fp:'真判假',strict:'假判真',missed:'未检出',extra_strict:'额外假判真',extra_missed:'额外未检出'};
 const g=base.minimum_counts;
 const val=(n)=>n==null?'无解':n;
 const inputs=box('line',pick('比较要求','compare',controls),pick('允许哪些纠正','mode',options));
 const bar1=card(top('保留答对的题，至少还要改对多少条？',pill('理想情形')),inputs,
   note('每条纠正都假定能直接改对，原本正确的判断全部保留。只要是假判真，也同时算一次未检出。两项所缺的次数不能简单相加。'),
   box('stats',stat('主组最少纠正',g?g.main:'不可达','只检查计数，含反例'),
     stat('主组至少纠正反例',g?g.main_false:'—','包含在主组纠正数内'),
     stat('额外反例最少纠正',g?g.extra_false:'—','单独计算'),
     stat('若全部允许项都改对',base.numeric_possible?'能达线':'仍不够','连同准确率与漏检差区间一起查',base.numeric_possible)),
   table(['指标','当前','计数要求','缺口','全改对后','剩余缺口'],Object.entries(metrics).map(([k,t])=>
       [t,variant.current[k],(k==='correct'?'≥ ':'≤ ')+base.required[k],base.short[k],variant.best[k],base.remaining[k]])),
   note('“不可达”表示在所选范围内无法同时满足全部计数要求。主组与额外组各有 200 条反例。'),
   box('box '+(base.numeric_possible?'':'warning'),lo?
     '再考虑漏检差区间，必要的纠正量下界为主组 '+lo.main+' 条、额外反例 '+lo.extra_false+' 条。这个下界不能保证所有区间同时通过。':
     '至少有一项漏检差，即使候选零漏检也无法在这批样本上达到要求。'),
   base.interval_failures.length?note('全改后区间仍未通过的项目有 '+base.interval_failures.map(([k,t])=>title(k)+' · '+(t==='accuracy'?'准确率增量':metrics[t])).join('，')+'。'):null);
 const scenarios=[['evidence_A','原材料 A'],['evidence_J','合读 J'],['assume_J','合读且假定日期吻合']];
 const bar2=card(h('如果每个正确答案都得有依据，当前材料能支撑多少题？'),
   note('对着题库答案挑出确有同向依据的题，其他题一律停判。表中缺口只考虑所选的计数条件，不用上面的纠正范围。'),
   table(['材料','主组可答对','反例可检出','额外可检出','还缺主组依据','其中至少反证','另缺额外反证'],
     scenarios.map(([k,t])=>{const a=group[k].current,v=group[k][goal].minimum_counts;
       return [t,a.correct,200-a.missed,200-a.extra_missed,val(v?.main),val(v?.main_false),val(v?.extra_false)]})),
   note('这里甚至假设读者提前知道哪边正确，只衡量这次核读中可用依据的多少。原生不足仍然不进主组。'));
 const cut=dataset.boundary,rank=cut.order[st.group];
 const span=(n,invert=false)=>n==null?'无解':n===0?'刚好达标':(invert?n>0:n<0)?'差 '+Math.abs(n)+' 条':'余 '+Math.abs(n)+' 条';
 const rows=[];
 for(const [scope,name] of [[st.group,batches[st.group]],['shared','两批共用']]){
   for(const [k,title] of [['fixed','固定不足界限'],['free','不足界限也可调']]){
     const x=cut.limits[scope][k].tests[goal][st.riskBand];
     rows.push([name+' · '+title,span(x.fp_overrun,true),span(x.room.none),span(x.room.baseline),span(x.room.half),
       val(x.retained),x.all_tests==null?'未检查':x.all_tests?'有解':'无解'])
   }
 }
 const limits=card(top('如果只调判定门槛，有没有解？',pill('用答案计算的上限')),
   box('line',pill(controls[goal]),pick('漏检要求','riskBand',{counts:'仅计数',bounded:'计数和同题上界'})),
   note('保持 Y 的分数不变，假设知道所有答案。固定或放开不足分门槛，都能改变判支持和判反驳的界限。两批共用时看较难达到要求的那一边。'),
   table(['允许的调整','真判假','正确数','保留不足达 D 时','保留不足一半时','达标最多保留 /120','再加重抽下限'],
       rows,['两批共用 · 不足界限也可调']),
   note('从左读起。先满足漏检要求，看最少的真判假离上限多远。再要求真判假达标，看最多答对数离下限多远。第 4、5 列对正确数另加保留不足的要求。其余各列不加保留要求。各项余量可能来自不同切法。'),
   note('“达标最多保留”要求计数通过并满足所选的漏检要求。最后一列还要求两种准确率差的重抽下限均为正。利用答案得到的界限不能用于宣布实验通过。'),
   box('box','当前 200 对中，真例得分更高 '+rank.higher+' 对，同分 '+rank.tie+' 对，更低 '+rank.lower+' 对，至少一边不可用 '+rank.blocked+' 对。后面三种一共 '+(rank.tie+rank.lower+rank.blocked)+' 对，单靠这种调法无法把一对都答对。'));
 view.append(bar1,bar2,limits)
}
function transitions(n,view,rows){
 const select=Object.fromEntries(Object.keys(n.all).filter(k=>k!==Y).map(k=>[k,title(k)]));
 const groups={main:'主组',trues:'真例',false:'主组反例',risk:'额外反例',unknown:'原生不足'};
 const q=rows.filter(r=>bucket(r,st.grouping)&&tag(r,st.condition));
 const win=r=>r.pred[Y]===r.truth,prev=r=>r.pred[st.base]===r.truth;
 const gained=subset(q,r=>win(r)&&!prev(r)),lost=subset(q,r=>prev(r)&&!win(r));
 const same=subset(q,r=>r.pred[Y]===r.pred[st.base]);
 const filters=box('line',pick('参照','base',select),pick('范围','grouping',groups),
       pick('原句','condition',{any:'全部',...skey}));
 const s=card(top('哪些题变对了，哪些变错了？',pill(q.length+' 条')),filters,
  box('stats',stat('纠正',gained,'参照错误，Y 正确'),
  stat('改错',lost,'参照正确，Y 错误'),stat('净增正确',signed(gained-lost),'纠正减去改错'),
  stat('判定未变',same,'包括仍然答错的题')),
  note('下表的行是 '+title(st.base)+' 的判断，列是 Y 的判断。点非零格查看对应题目。'));
 const answers=Object.keys(rulings);
 s.append(table(['参照 / Y',...Object.values(rulings),'合计'],answers.map(a=>{
   const part=q.filter(r=>r.pred[st.base]===a);
   return [rulings[a],...answers.map(b=>{const c=subset(part,r=>r.pred[Y]===b);
       return c?btn(c,()=>{st.part=4;resetCases();st.filter=a+b;st.limit='matrix';st.id=-1;draw()}):0}),part.length]
 })));
 const tagrows=Object.entries({any:'全部主组',...skey}).map(([k,v])=>{
   const ys=rows.filter(r=>bucket(r,'main')&&tag(r,k));
   const sr=ys.filter(r=>r.truth==='R'),tr=ys.filter(r=>r.truth==='S');
   return [v,ys.length,pct(subset(ys,prev),ys.length),pct(subset(ys,win),ys.length),
     subset(sr,r=>r.pred[Y]==='S')+' / '+sr.length,subset(sr,r=>r.pred[Y]!=='R')+' / '+sr.length,
     subset(tr,r=>r.pred[Y]==='R')+' / '+tr.length]
 });
 view.append(s,card(h('按原句中的条件看主组'),table(['条件','题数','参照准确率','Y 准确率','Y 假判真','Y 未检出','Y 真判假'],tagrows),
 note('按既有程序匹配文字，条件可以重叠。数量与年份标记分开计算。条件出现在文字中不说明材料足以判定。')))
}
const bucket=(r,g)=>g==='all'||(g==='main'?r.part==='balanced':g==='trues'?r.truth==='S':g==='false'?
 r.part==='balanced'&&r.truth==='R':g==='reviewed'?r.initial:g==='later'?!r.initial:r.part===g);
const tag=(r,t)=>t==='any'||r.tags[t];
const resetCases=()=>Object.assign(st,{filter:'*',limit:'all',id:1,caseTag:'any',caseRead:'any'});
const gotoCases=(scope,mode)=>{
 resetCases();st.filter=mode;st.limit=scope;st.part=4;st.id=-1;st.view='J';draw()
};
function complete(view){
 const all=dataset.review[st.group],m=all.main,extra=all.risk,u=all.unknown;
 const names=[[X,'X 读原材料'],[YA,'Y 只读原材料'],[Y,'Y 合读']];
 const results=names.map(([k,t])=>{
   const a=m.models[k],b=a.basis,z=a.total;
   return [t,z.correct,b.grounded.correct,b.unclear.correct,b.opposite.correct,z.fp,b.unclear.fp,z.missed,b.grounded.missed]
 });
 const changes=[['trues','主组真例',m.effects[X].against.S.cells],['false','主组反例',m.effects[X].against.R.cells],['risk','额外反例',extra.changes[X].against]];
 const fix=card(top('补到依据后，哪些题从错变对？',pill('全部主组与额外反例')),
   note('同一 Agent 先后完成初抽与补读。按原先材料 A 和补查后合读 J 的结论对照，未以模型或题库方向修改意见。'),
   table(['组别','新增依据','其中 X 已对','其中 Y 纠正','其中 Y 改错','仍然答错','失去依据','已有且保留'],changes.map(([key,t,v])=>
    [t,v.gained.n?btn(v.gained.n,()=>gotoCases(key,'found')):0,v.gained.before,v.gained.fixed,v.gained.broken,v.gained.still_wrong,v.lost.n,v.kept.n])),
   note('点新增依据数可看对应题目。真例核对支持，反例核对反驳。新增与失去描述核读意见的变化，可能受先后顺序与读者记忆影响。'));
 const pieces=card(h('答对、误判与漏检分别有没有依据？'),
   table(['主组 /400','答对','同向','不足','相反','真判假','其中证据不足','未检出','其中已有反证'],results,['Y 合读']),
   note('前三项依据拆分只看答对的题。最后一列是有明确反证、系统依然没有检出的题。'),
   box('line',btn('有反证却漏检',()=>gotoCases('false','despite')),btn('材料不足却判假',()=>gotoCases('trues','unfounded')),
     btn('新增漏检',()=>gotoCases('false','added')),btn('额外反例中新增漏检',()=>gotoCases('risk','added'))));
 const values=[['主组 A',m.evidence.A],['主组 J',m.evidence.J],['额外 A',extra.scenarios.A],['额外 J',extra.scenarios.J]];
 const bound=card(top('只按明确反证判假，够用吗？',pill('每组需检出至少 170 / 200')),
   box('line',pick('时间条件','time',{answer:'按实际材料',assumed:'假定所有仅缺日期的题都吻合'})),
   table(['反例','有反证','无明确反证','还缺反证','还能漏几条'],values.map(([t,v])=>{
     const z=v[st.time];return [t,z.false_correct,z.missed,z.unsupported_to_recover,z.remaining_allowance]})),
   note('假设没有反证的题全都放过，仍要把总未检出控制在 30 条内。这里只算当前材料加上本次读法的余量。假设日期吻合只用于估计影响。'));
 const freeze=card(top('让缺依据的判断停在不足，会怎样？',pill('只作诊断')),
  box('line',pick('改判为不足','pause',{R:'没有明确反证却判假',S:'没有充分支持却判真',SR:'两类都停'})),
  table(['主组 /400','停判','答对','准确率','假判真','未检出','真判假'],names.flatMap(([k,t])=>{
    const a=m.models[k],v=a.pauses[st.pause],z=a.total;
    const stats=(tag,c,cnt)=>[tag,cnt,c.correct,pct(c.correct,c.n),c.strict,c.missed,c.fp];
    return [stats(t,z,'—'),stats('停判后',v,v.stopped)]})),
  note('停判可以减少明确给出错误方向的次数。真例没有获得支持或反例没有获得反驳，主组都算错。这个操作需要已完成的核读意见。'));
 const missing=card(top('原生不足的 120 条，为什么给了方向？',pill('独立分母')),
  table(['方法','保留不足','支持','反驳','有同向依据','有反向依据','无充分依据','无效'],
   [[D,'3B 原材料'],[X,'X 原材料'],['joint.D','3B 合读'],[Y,'Y 合读']].map(([k,label])=>{
    const z=u.predictions[k],p=z.all;
    return [label,p.U||0,p.S||0,p.R||0,z.supported_direction,z.contrary_direction,z.direction_when_unclear,p.I||0]}),['Y 合读']),
  note('后三种依据只拆分明确给出支持或反驳的情况。原生不足是题库的分类，核读根据给定片段。'),
  box('box','加上补查材料后，'+u.gained+' 条从不足变为有方向，'+u.lost+' 条反向变化，两次均不足 '+u.unclear+' 条。'),
  box('line',btn('查看不足仍给方向的题',()=>gotoCases('unknown','overruled'))));
 const specific=dataset.given[st.group];
 const z=specific.ceiling[st.excerpt];
 const b=card(top('如果直接看到指定摘录，缺口能补多少？',pill('判决封存后另读')),
  note('同一 Agent 另读题库指定的那段材料 H。系统没有看到这份额外输入。两次阅读都可能受记忆影响。'),
  box('line',pick('指定摘录时间条件','excerpt',{answer:'按实际时间条件',assumed:'假定仅缺日期时吻合'})),
  table(['分组','两边都有','只有合读','只有摘录','两边都缺','只有摘录时 Y 答对','其中合读已有原文'],
   [['positive','主组真例'],['negative','主组反例'],['extra','额外反例']].map(([k,t])=>{
    const q=specific.by[k][st.excerpt].cells;
    return [t,q.both.n,q.only_J.n,q.only_H.n,q.neither.n,q.only_H.decisions[Y].correct,q.only_H.literal]})),
  note('最后两列均取“只有摘录”这一组。有时同一摘录已在合读文字里，意见仍会不同，不能全归咎于检索。'),
  box('box','每题任选一边的有利读法，主组有 '+z.main+' / 400 条有同向依据。反证距离每批 170 条的下限，主组还缺 '+z.short_main+' 条、额外反例还缺 '+z.short_extra+' 条。'),
  box('line',btn('查看仅摘录能补的主组题',()=>gotoCases('main',st.excerpt==='answer'?'specified':'assumedSpec'))));
 const repeat=[...Object.values(all.more),...Object.values(all.controls).flatMap(Object.values)];
 const same=repeat.reduce((sum,d)=>sum+d.same,0);
 const n=repeat.reduce((sum,d)=>sum+d.n,0);
 view.append(fix,pieces,bound,freeze,b,missing,card(h('阅读一致性与局限'),
  note('主组补读和混入额外组的主组重复题共 '+n+' 次，方向一致 '+same+' 次。与初抽使用不同的重复设计，不能视作多人一致性。初抽另见“初抽与删句”。'),
  note('所谓有依据，只说明材料与核读意见一致。不能由此确认系统使用了该句，或证明报道本身一定为真。')))
}
function ground(n,view){
 const r=n.retrieval.all,review=dataset.readings[st.group],b=review.by;
 const m=r.change.A_C.document;
 const c1=card(h('能找到题库引用的网页吗？'),note('本批全部 720 条。找到同一网页不保证找到了用得上的那一句。'),
   bar('原来的候选池',r.rank.candidate,r.n,'muted'),bar('各路前 40 篇的并集',r.rank.wide,r.n),
   bar('A 原材料',r.hit.A.document,r.n,'muted'),bar('C 补查材料',r.hit.C.document,r.n),
   bar('A 与 C 合在一起',r.hit.J.document,r.n),box('box','若直接把 A 换成 C，会新找到 '+m.gained+' 条，也会丢掉 '+m.lost+' 条。'));
 const total=(g,t,f)=>count(...[b.true,b.false].map(s=>s.by_method[g][f]));
 const rows=[[D,'原材料 3B'],[X,'原材料 X'],[YA,'只给 Y 原材料'],['expanded.X','补查材料 X'],[Y,'合读 Y']].map(([k,t])=>{
    const v=field=>total(k,t,field);
    return [t,v('correct'),v('with_evidence'),v('without_evidence'),v('contrary')]
 });
 const c2=card(h('答对时，能从材料中读出同一结论吗？'),note('每批预先抽取的 80 对主组题。原句与材料先由同一 Agent 分开核读，隐藏逐题标签和模型结果。'),
  table(['方法','答对','有依据','不足','相反'],rows,['合读 Y']),
  note('后三列只拆分答对的题。“有依据”意味着核读意见和系统、题库方向一致，不能说明模型实际依靠了哪一句。'),
  box('box','相同材料重复阅读 '+review.repeat.n+' 条，方向一致 '+review.repeat.repeated_same+' 条。仍需独立复核。'));
 const groups={true:'主组真例',false:'主组反例',extra:'额外反例'};
 const c3=card(h('新增证据和实际纠错'),table(['原材料 → 合读','样本量','新增同向依据','失去同向依据','新增中纠正','新增中改错'],
  Object.entries(groups).map(([g,t])=>{const v=b[g].changes.X_to_Y;return [t,b[g].n,v.gained.n,v.lost.n,v.gained.fixed,v.gained.broken]})),
  note('由核读者判定同向依据是否存在。把 X 和 Y 放在同一题比较，纠正和改错只看新增同向依据的那些题。'));
 const c4=card(h('判假时，材料究竟说了什么？'),table(['在真例上','真判假','实际支持','材料不足','也在反驳'],
  [[D,'原材料 3B'],[X,'原材料 X'],[YA,'只给 Y 原材料'],[Y,'合读 Y']].map(([k,t])=>{
   const z=b.true.by_method[k].table;const a=z.SR||0,u=z.UR||0,f=z.RR||0;
   return [t,a+u+f,a,u,f]
  })),table(['在主组反例上','有反证时检出','缺反证时仍判假','缺反证时没有判假'],
  [[D,'原材料 3B'],[X,'原材料 X'],[YA,'只给 Y 原材料'],[Y,'合读 Y']].map(([k,t])=>{
   const z=b.false.by_method[k];return [t,z.refuted_with_basis+' / '+z.given_refutation,z.refuted_without_basis,
    z.n-z.given_refutation-z.refuted_without_basis]})),
  note('每张表各看 80 条。同一 Agent 可能在重复或合读中记得原句。'));
 const p=dataset.withdraw.groups[st.group].all;
 const c5=card(h('只拿走关键句，系统会停下来吗？'),
  note('只从原先不足、合读后有方向的题中，找可以删掉一整句并有另一句作长度对照的题。'),
  box('line',pill('找到句对 '+p.n),pill('删句后确认差异 '+p.changed),pill('原先 Y 同向 '+p.agreed)),
  table(['只看原先 Y 同向','停为不足','维持原方向','改为反方向'],[['关键句',p.keyed],['对照句',p.placebo]].map(([t,g])=>[t,g.within.pause||0,g.within.same||0,g.within.opposite||0])),
  note('“确认差异”要求去掉关键句后读为不足，去掉对照句后仍可判定。模型既在前者停下又在后者维持原方向的有 '+p.both+' / '+p.agreed+' 条。小样本诊断，不能外推。'));
 const sections=dataset.focus[st.group],q=sections[st.reading],z=q.counts;
 const f=card(top('关键条件有没有进入检查范围？',pill('先看原句，再读材料')),
   box('line',pick('核读范围','reading',{all:'初抽全部 200 条',main:'初抽主组',extra:'初抽额外反例',unknown:'初抽原生不足',U_S:'原先不足，合读支持',U_R:'原先不足，合读反驳',U_U:'两次均不足'})),
   note('先在原句画出需查的短语，再检查时间、量值、数字和限定词规则是否覆盖这些位置。短语不要求穷尽全部独立事实。'));
 if(q.n){
   const fmt=v=>v==null?'—':v.toFixed(3);
   f.append(box('two',box('',bar('规则完整覆盖的短语',z.complete,z.anchors),bar('规则完全漏掉的短语',z.missed,z.anchors,'orange')),
      box('',bar('原材料逐字出现',q.found.A.matched,z.anchors,'muted'),bar('合读逐字出现',q.found.J.matched,z.anchors))),
     table(['原句位置','有效条数','词元','空材料','原材料 A','补查 C','合读 J','合读减原材料'],
        [['focus','画线'],['other','其余']].map(([k,t])=>{
         const d=q.logprob[k];return [t,d.n,d.words,...['empty','A','C','J','diff'].map(w=>fmt(d[w].sentence))]})),
     note('平均 log-probability 先在每条的对应词元中取平均，再对有该位置的题取平均。逐字出现或更易预测都不保证事实成立。'))
 }else f.append(note('此范围没有样本。'));
 view.append(box('two',c1,c2),f,c3,c4,c5)
}
function numericPage(view){
 const d=dataset.numeric,m=d.methods;
 const rows=Object.keys(numTags).map((k,j)=>{
   const v=m[st.prob].conditions[k],label=j<2?'支持':j<7?'反驳':'不足',gold=j<2?'S':j<7?'R':'U';
   return [numTags[k],label,...['D','X','Y','table'].map(i=>m[i].conditions[k].correct),
       ...Object.keys(rulings).map(r=>v.table[gold+r]||0)]
 });
 const tools=Object.fromEntries(Object.keys(m).map(k=>[k,numericNames[k]||title('joint.'+k)]));
 const p=m[st.prob];
 const detail=card(top('同一个报道片段只改一个条件',pill('独立于两批新闻')),
   note('国家统计局 '+d.releases+' 份月报，每类使用同样的 '+d.n+' 个片段。原文、换算、改动和删行是同源版本，不能加到新闻分母里。'),
   box('line',pick('查看各类回答','prob',tools)),
   note('中间四列是各方法答对数。右侧四列显示 '+tools[st.prob]+' 的回答分布。'),
   table(['试验','预期','3B','X','Y','读表','支持','反驳','不足','无效'],rows,['等值换算','撤掉反证']),
   note('统计项目、年份、期间和原表字段全部对上才比值。专用读表程序使用已知格式，无法由此推断对一般新闻的表现。'));
 const key=card(h('发现错误，也能在撤证时停下吗？'),
  bar('原句和等值换算均答对',p.stable,p.n),bar('原句、改幅度、删掉反证均答对',p.magnitude_and_pause,p.n),
  bar('三种缺记录都判不足',p.stops,p.n,'muted'),bar('全部十种状态均答对',p.all,p.n),
  note('同一条同时满足才计入。即使能检出改数，也可能持续误判原文或在缺证据时给出方向。'));
 const four=dataset.challenge.verdicts[st.prob],contrast=dataset.challenge.summary.logprob;
 const probe=card(h('能读对原文和改数句，也能在删行时同时停下吗？'),
   bar('原文和改数句方向都对',four.full,four.n),bar('去掉关键行后两句都判不足',four.removed,four.n),
   bar('上述四项同时做到',four.both,four.n),
   note('前两行是同一批题的两种要求，不能相加。下表单独看 4B 在首个不同词元上对原文和改数的偏好，按月报汇总。'),
   table(['材料','平均对数概率差','偏向原文的月报','平局','偏向改数的月报'],
    [['empty','空材料'],['full','完整记录'],['removed','撤去关键行']].map(([k,t])=>{
     const a=contrast[k].point.months;return [t,a.mean.toFixed(3),a.up,a.zero,a.down]})),
   note('对数概率差为原文词元减去改数词元。大于零时更倾向原文，也可能受记忆或措辞影响。'));
 const swaps=dataset.swaps;
 const split=card(top('两个数都在表里，能跟对那一行吗？',pill('模拟材料 · 另计')),
    note('这里只保留第一项主张。两版模拟表包含完全相同的数字，只在目标行和干扰行之间对调同比数。第一版应当支持原文、反驳改数，第二版应当反驳原文、支持改数。'),
    box('line',pick('交换对照方法','swapMethod',Object.fromEntries(Object.keys(swaps.year.methods).map(k=>[k,numericNames[k]||k])))),
    table(['干扰行','四格都对','原句两格都对','改数两格都对','原句答案未变','改数答案未变','假判真 /228','未检出 /228','真判假 /228'],
      [['year','上年同月'],['period','另一期间'],['entity','另一指标']].map(([k,t])=>{
       const r=swaps[k].methods[st.swapMethod];return [t,r.all+' / '+r.n,r.original.right,r.changed.right,r.original.same,r.changed.same,r.strict,r.missed,r.fp]})),
    note('每行对应同样的 114 个片段。每片段有两个应支持的组合、两个应反驳的组合。两版答案不变包括都判不足。不能把四格当作四条独立新闻。'),
    el('details','block',el('summary','','比较同一片段四格全部答对的次数'),
      table(['判断方法','上年同月','另一期间','另一指标'],Object.keys(swaps.year.methods).map(k=>
       [numericNames[k]||k,...['year','period','entity'].map(axis=>swaps[axis].methods[k].all)]),[numericNames[st.swapMethod]])));
 view.append(detail,key,probe,split)
}
function highlight(text,spans,idx){
 const chars=Array.from(text);
 const nodes=[];
 const set=new Set();
 for(const [k,a,b] of spans||[]) if(k===idx)for(let i=a;i<b;i++)set.add(i);
 let i=0;
 while(i<chars.length){
  let j=i+1;const use=set.has(i);
  while(j<chars.length&&use===set.has(j))j++;
  const s=chars.slice(i,j).join('');
  nodes.push(use?el('mark','',s):s);i=j
 }
 return nodes
}
const specials={'*':'全部判断',fixed:'X 错、Y 对',broken:'X 对、Y 错',strict:'Y 假判真',missed:'Y 未检出',fp:'Y 真判假',missing:'合读证据仍不足',found:'合读新增同向依据',lost:'合读失去同向依据',added:'X 检出、Y 漏检',removed:'X 漏检、Y 检出',despite:'有反证却漏检',unfounded:'合读不足却判假',overruled:'合读不足却给方向',specified:'仅指定摘录有同向依据',assumedSpec:'假定日期吻合后，仅摘录有依据'};
const ranges={all:'全批 720 条',main:'主组',trues:'真例',false:'主组反例',risk:'额外反例',unknown:'原生不足',reviewed:'预抽 200 条',later:'补读 520 条'};
function inspect(rows,view){
 let list,choices={...specials},scope={...ranges};
 if(st.limit==='matrix'){
   choices[st.filter]=rulings[st.filter[0]]+' → '+rulings[st.filter[1]];
   scope.matrix='沿用同题筛选';
   list=rows.filter(r=>bucket(r,st.grouping)&&tag(r,st.condition)&&r.pred[st.base]+r.pred[Y]===st.filter)
 }else{
   list=rows.filter(r=>bucket(r,st.limit)&&tag(r,st.caseTag)&&(st.caseRead==='any'||r.audit.J===st.caseRead)&&({
     '*':true,fixed:r.pred[X]!==r.truth&&r.pred[Y]===r.truth,
     broken:r.pred[X]===r.truth&&r.pred[Y]!==r.truth,strict:r.truth==='R'&&r.pred[Y]==='S',
     missed:r.truth==='R'&&r.pred[Y]!=='R',fp:r.truth==='S'&&r.pred[Y]==='R',
     missing:r.audit&&!['S','R'].includes(r.audit.J),
     found:r.audit&&r.truth!=='U'&&r.audit.J===r.truth&&r.audit.A!==r.truth,
     lost:r.truth!=='U'&&r.audit.J!==r.truth&&r.audit.A===r.truth,
     added:r.truth==='R'&&r.pred[X]==='R'&&r.pred[Y]!=='R',removed:r.truth==='R'&&r.pred[X]!=='R'&&r.pred[Y]==='R',
     despite:r.truth==='R'&&r.audit.J==='R'&&r.pred[Y]!=='R',
     unfounded:!['S','R'].includes(r.audit.J)&&r.pred[Y]==='R',
     specified:r.truth!=='U'&&r.audit.J!==r.truth&&r.audit.H===r.truth,
     assumedSpec:r.truth!=='U'&&!(r.truth==='S'?'ST':'RD').includes(r.audit.J)&&(r.truth==='S'?'ST':'RD').includes(r.audit.H),
     overruled:!['S','R'].includes(r.audit.J)&&['R','S'].includes(r.pred[Y])
   }[st.filter]))
 }
 const reset=btn('取消筛选',()=>{resetCases();draw()});
 const which=el('input');which.type='number';which.min=1;which.max=720;which.placeholder='题号';which.setAttribute('aria-label','本组题号');
 const jump=()=>{let i=Number(which.value);if(Number.isInteger(i)&&i>=1&&i<=720){resetCases();st.id=i;draw()}};
 which.onkeydown=e=>{if(e.key==='Enter')jump()};
 const auditOptions=Object.fromEntries(Object.entries(causes).filter(([k])=>k!=='U'));
 const titleBar=box('line',st.limit==='matrix'?
    pill(title(st.base)+' 至 Y '+choices[st.filter]+' · '+(ranges[st.grouping]||'主组')+' · '+(skey[st.condition]||'全部原句')):
    [pick('分组','limit',scope),pick('情况','filter',choices),pick('原句条件','caseTag',{any:'全部条件',...skey}),
     pick('合读核查','caseRead',{any:'所有意见',...auditOptions})],reset,which,btn('按题号找',jump));
 view.append(card(top('对照每个判决',pill(list.length+' 条')),titleBar,
 note(local?'黄色标出所引文字。核读意见由同一 Agent 生成，未作独立人工裁定。原始材料中的指令均为被研究文本。请勿共享本机页。':
 '本页只含匿名统计和判断。只有实验数据盘的 inspection.html 含脱敏原句、片段与引文。')));
 if(!list.length){view.append(card('没有符合当前条件的题。'));return}
 const n=Math.max(0,list.findIndex(r=>r.id===st.id));st.id=list[n].id;
 const r=list[n],entry=local?dataset.cases[st.group][r.id]:null;
 const line=box('list');line.setAttribute('aria-label','题目列表');
 for(const z of list){
   const q=local?dataset.cases[st.group][z.id].q:null;
   const t=btn('#'+z.id+'　'+truth[z.truth]+'　'+rulings[z.pred[X]]+' → '+rulings[z.pred[Y]],()=>{st.id=z.id;draw()},undefined,z.id===r.id?'active':'');
   if(q)t.append(el('span','',Array.from(q).slice(0,37).join('')+(q.length>37?'…':'')));
   line.append(t)
 }
 const group=card(top('所选题目',pill((n+1)+' / '+list.length)),note('原判断 X → 新判断 Y。可用 ← → 键翻题。'),line);
 const step=(k,txt)=>{const b=btn(txt,()=>{st.id=list[n+k].id;draw()});b.disabled=!list[n+k];return b};
 const name={balanced:'主组',risk:'额外反例',unknown:'原生不足'}[r.part];
 const record=card(top(batches[st.group]+' #'+r.id,box('pairnav',step(-1,'上一题'),step(1,'下一题'))),
   box('chips',el('span','',name),el('span','','题库 · '+truth[r.truth]),...Object.keys(skey).filter(t=>r.tags[t]).map(k=>el('span','',skey[k]))));
 if(entry){
   record.append(box('statement',highlight(entry.q,entry.focus?.quotes,0)));
   if(entry.focus)record.append(el('p','note','先核实 · '+entry.focus.reason))
 }
 record.append(table(['判决','原材料','补查','合读'],[
    ['3B',...['aligned.D','expanded.D','joint.D'].map(k=>rulings[r.pred[k]])],
    ['X',rulings[r.pred[X]],rulings[r.pred['expanded.X']],'—'],
    ['Y',... [YA,YC,Y].map(k=>rulings[r.pred[k]])],
    ['材料核读',...['A','C','J'].map(k=>r.audit[k]?causes[r.audit[k]]:'未单读')],
    ['命中指定网页',...['A','C','J'].map(k=>r.hits[k]?'是':'否')]
   ],['Y']),note('各列共用同一条主张。X 未对合读材料直接判定。Y 的前两列仅撤去一侧材料，保留训练结果。'));
 const lp=r.logprob;
 const modelRows=[['合读 4B','joint'],['合读 9B','nine']].filter(([,k])=>r.pred[k+'.match']).map(([name,k])=>
    [name,...['direct','match'].map(m=>rulings[r.pred[k+'.'+m]]||'未测')]);
 record.append(el('details','block',el('summary','','查看模型原始判断和逐词得分'),
    table(['模型','先核支持','先找反驳'],modelRows),
    note('只比较支持、反驳、不足三个候选词。上表的 X 和 Y 另有分类器。'),
    note('4B 对原句 '+lp.n+' 个词元的平均 log-probability 在空材料下为 '+lp.empty.toFixed(3)+'，合读 '+lp.given.toFixed(3)+'，差值 '+(lp.difference>0?'+':'')+lp.difference.toFixed(3)+'。分数升高只表示这句话更容易接着写出，无法据此判真。')));
 record.append(note('另读指定摘录 · '+causes[r.audit.H]+'。'+(r.literal?'整段已在合读中逐字出现。':'合读没有原样包含整段摘录。')));
 if(entry){
   const d=entry[st.view];
   record.append(box('line',Object.entries(sources).map(([k,name])=>btn(name,()=>{st.view=k;draw()},st.view===k))));
   if(d.note)record.append(box('call',bold(causes[r.audit[st.view]]+'　'),d.note.reason));
   else record.append(note('补读只核查原材料与合读。此处单列补查文字，未单独核读。'));
   d.docs.forEach((t,i)=>record.append(el('h4','','片段 '+(i+1)),box('piece',highlight(t,d.note?.quotes,i))));
 }
 view.append(box('dataGrid',group,record));
 requestAnimationFrame(()=>{const b=line.querySelector('.active');if(b)line.scrollTop=b.getBoundingClientRect().top-line.getBoundingClientRect().top-line.clientHeight/3})
}
function draw(){
 const header=el('header','',box('wrap',box('brand','MiniFact',el('span',local?'private':'',local?'本机核读 · 含原文，请勿外发':'研究记录 · 匿名版')),
   el('h1','','补查材料后，能否少误判真例，同时不多漏掉错误？'),
   el('p','','原材料 A 和补查材料 C 可单读，也可合读。D 是 3B 直接判断，X 是上轮方案，Y 是本轮唯一候选。')));
 const main=el('main');
 const nav=el('nav','',[0,6,1,5,2,3,4].map(i=>btn(sections[i],()=>{st.part=i;draw()},st.part===i)));
 const controls=box('controls',nav,st.part!==3?setGroup():pill('同表对照'));
 const packet=dataset.news[st.group],rows=dataset.items[st.group];
 const content=box('');content.id='panel';main.append(controls,content);
 const foot=el('footer','','MiniFact  ·  较晚组从 2022 年 6 月 1 日起，较早组在此之前。共用同一资料库。统计与核读口径见研究报告，未改变项目默认判定器。');
 app.replaceChildren(header,main,foot);
 if(st.part===0)overview(packet,content);
 if(st.part===1)transitions(packet,content,rows);
 if(st.part===2)ground(packet,content);
 if(st.part===3)numericPage(content);
 if(st.part===4)inspect(rows,content);
 if(st.part===5)complete(content);
 if(st.part===6)distance(content)
}
document.addEventListener('keydown',e=>{
 if(st.part!==4||e.defaultPrevented||e.isComposing||e.ctrlKey||e.metaKey||e.altKey||e.shiftKey||
    (e.key!=='ArrowLeft'&&e.key!=='ArrowRight')||
    e.target.closest('input,select,textarea,button,a,summary,.frame,[contenteditable]'))return;
 const step=app.querySelectorAll('.dataGrid .pairnav button')[e.key==='ArrowLeft'?0:1];
 if(step&&!step.disabled){e.preventDefault();step.click()}
});
draw();
})();
