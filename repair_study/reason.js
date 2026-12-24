(()=>{
'use strict';
const all=JSON.parse(document.querySelector('#rows').textContent);
const root=document.querySelector('#root');
const el=(tag,cls,text)=>{
 const x=document.createElement(tag);
 if(cls)x.className=cls;
 if(text!==undefined)x.textContent=text;
 return x;
};
const box=(cls,...children)=>{const n=el('div',cls);n.append(...children);return n};
const button=(name,action,style='')=>{
 const b=el('button',style,name);b.type='button';b.addEventListener('click',action);return b
};
const pick=(lab,key,list)=>{
 const wrap=el('label','field'),x=el('select');x.id=key;
 for(const [v,t] of Object.entries(list))x.add(new Option(t,v));
 wrap.append(el('span','fieldname',lab),x);x.addEventListener('change',filter);
 inputs[key]=x;return wrap
};
const cite=(s,q,cls)=>{
 const span=el('span',cls);
 const chars=Array.from(s);
 const ranges=q.slice().sort((a,b)=>a[0]-b[0]);
 let pos=0;
 for(const [a,b] of ranges){
  if(a<0||b>chars.length||b<=a)throw Error('Citation outside passage');
  if(b<=pos)continue;
  if(pos<a)span.append(chars.slice(pos,a).join(''));
  span.append(el('mark','',chars.slice(Math.max(a,pos),b).join('')));
  pos=b;
 }
 if(pos<chars.length)span.append(chars.slice(pos).join(''));
 return span
};
const cuts=(note,k)=>(note?.quotes||[]).filter(t=>t[0]===k).map(t=>t.slice(1));
const answers={S:'支持',R:'反驳',U:'证据不足',I:'无效',X:'未明确','-':'未命中'};
const periods={late:'较晚',early:'较早'};
const parts={balanced:'主组',risk:'额外反例',unknown:'原生不足'};
const categories={K:'正文有依据',F:'直接冲突',B:'换了核对目标',G:'结论过强',E:'依赖外加信息',Q:'含糊或保留判断'};
const topics={T:'时间与基期',N:'数字、单位或范围',A:'对象或指代',V:'状态、程度或归属等',P:'动作或并列事项',O:'其他'};
const types={fp:'真判假',hold_s:'真例停判',strict:'假判真',hold_r:'反例停判',control:'答对对照',other:'另补结尾冲突',untouched:'只做了复读'};
const dual=r=>r.x==='S'&&r.y==='S'&&r.truth==='R';
const clash=r=>r.truth!=='U'&&r.end.wide!=='-'&&r.truth!==r.end.wide;
const error=r=>r.a?.layer==='error';
const code=r=>periods[r.g]+' '+String(r.id).padStart(3,'0');
const inputs={};
const actions={
 both:['共同假判真',dual],wrong:['Y 全部错误',error],
 falseS:['Y 假判真',r=>r.kind==='strict'],falseR:['Y 真判假',r=>r.kind==='fp'],
 wait:['Y 在二类题上停判',r=>r.kind==='hold_s'||r.kind==='hold_r'],
 change:['X 和 Y 有分歧',r=>r.x!==r.y],
 clash:['二类结尾相反',clash],sample:['答对对照',r=>r.kind==='control'],
 read:['回查了解释',r=>!!r.a],again:['复读了 J 和 W',r=>!!r.reader],
 all:['本页全部题',()=>true]
};
let items=[],at=0,tab='why';
const header=el('header');
header.append(box('wrap top',box('identity',el('strong','brand','MiniFact'),el('span','separator','/'),el('h1','','证据与解释核对')),
         el('span','alert','仅限本机 · 含答案')));
const main=el('main','wrap');
const intro=box('intro',el('p','','先看原句的必要条件，再看正文能否支持解释中的理由。核读来自同一 Agent，解释没有参与预测，未修改题库答案。'));
const menu=box('filters',
 pick('查看范围','which',Object.fromEntries(Object.entries(actions).map(([k,[t,f]])=>[k,t+' · '+all.filter(f).length]))),
 pick('时期','when',{all:'两个时期',...periods}),
 pick('样本','part',{all:'全部分组',...parts}),
 pick('解释分类','reason',{all:'全部分类',...categories}),
 pick('相关条件','topic',{all:'全部条件',...topics}));
const find=el('input');find.id='find';find.type='search';find.autocomplete='off';
find.placeholder='题号或原句片段';find.spellcheck=false;
find.addEventListener('input',filter);
const label=el('label','field');
label.append(el('span','fieldname','定位'),find);
const reset=button('清空筛选',()=>{for(const n of Object.values(inputs))n.value='all';find.value='';filter()},'reset');
menu.append(label,reset);
const info=el('span','count');info.setAttribute('aria-live','polite');
const back=button('← 上一题',()=>move(-1)),next=button('下一题 →',()=>move(1));
const selecting=el('select');selecting.setAttribute('aria-label','筛选结果中的题目');
selecting.addEventListener('change',()=>{at=Number(selecting.value);render()});
const selection=box('selection',info,selecting,back,next);
const article=el('article');
const help=el('details','help');
help.append(el('summary','','读法与使用范围'),
 el('p','','本页合并了解释回查和追加复读两组题，按时期与题号去重。题号与主报告一致。用键盘左右键切换题目。只在这台设备上查看，勿用作独立核读卷。'),
 el('p','','题库标签是评分参照。解释是题库所附理由，可能与标签或指定正文不符。核读只评给出的材料。错题集中抽取，不能据此推算原库的错误比例。'),
 el('p','','支持需要原句的各个必要条件都有依据，反驳需要至少一个相同口径的明确冲突。没写、时期对不上或口径无法比较时，应保留不足。'),
 el('p','','J 合并原材料和第一次补查，W 在 J 后最多再加两段。多次阅读可能记得前文。颜色标出本次所引文字。星号表示有内容被遮盖，遮盖可能不完全。'));
main.append(intro,menu,selection,article,help);
root.append(header,main);
const badge=(text,key='')=>el('span','badge '+key,text);
const verdict=(title,v)=>badge(title+' · '+answers[v],v);
const line=(left,right)=>box('fact',el('span','sub',left),el('strong','',right));
function card(title,...rows){
 const n=el('section','card');
 n.append(el('h3','',title),...rows);
 return n
}
function filter(){
 const f=Object.fromEntries(Object.entries(inputs).map(([k,s])=>[k,s.value]));
 const q=find.value.trim().toLowerCase();
 items=all.filter(r=>actions[f.which][1](r)&&
   (f.when==='all'||f.when===r.g)&&(f.part==='all'||f.part===r.part)&&
   (f.reason==='all'||r.a?.category===f.reason)&&(f.topic==='all'||r.a?.topic===f.topic)&&
   (!q||(/^\d+$/.test(q)?r.id===Number(q):r.claim.toLowerCase().includes(q)||code(r).includes(q))));
 at=0;
 selecting.replaceChildren(...items.map((r,k)=>new Option(code(r)+' · '+parts[r.part]+'　'+Array.from(r.claim).slice(0,32).join(''),k)));
 render()
}
function move(d){
 if(at+d>=0&&at+d<items.length){
  at+=d;render();
  if(selection.getBoundingClientRect().top<0)selection.scrollIntoView({block:'start'})
 }
}
document.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||e.target.closest('select,input,textarea,summary'))return;
 if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();move(e.key==='ArrowLeft'?-1:1)}
});
function why(r){
 const n=r.comment,v=r.a;
 const h=card('指定正文 H',
     box('tags',verdict('先前单独核读',r.h)),
     el('p','noteline',r.notes.H.reason),
     el('p','sub',n?'高亮为本次回查引用的正文片段。':'高亮为先前单读时的引文。'),
     cite(r.H,cuts(n||r.notes.H,0),'reading'));
 const a=n?card('题库解释',box('tags',verdict('解释想表达',v.target),badge(categories[v.category],'key')),
    box('finding',el('b','',topics[v.topic]),el('p','',n.reason)),
    el('p','sub','下文为题库附带的解释，未作为模型输入。'),cite(n.explanation||'未提供解释',cuts(n,1),'reading')):
    card('未回查解释',el('p','','本题只做了材料复读。可切到“补查前后”核对材料和引文。'));
 return box('columns',h,a)
}
function noteLine(title,v,n){
 return box('obs',verdict(title,v),el('p','',n.reason))
}
function section(r){
 const reader=r.reader;
 const overview=card('谁读了哪些文字',
    noteLine('首次读 J',r.first,r.notes.first));
 if(reader){
  overview.append(noteLine('复读 J',reader.J.answer,r.notes.J),
                  noteLine('复读 W',reader.W.answer,r.notes.W),
                  el('p','sub','本轮先读 '+reader.first+'。W 共引 '+reader.W.cites+' 处，其中 '+reader.W.added+' 处在新增段，'+reader.W.fresh+' 处原先未见相同文字。'));
 }else overview.append(el('p','sub','这道题没有进入成对复读。这里只展示首次判断及新增加的材料。'));
 const matches=card('指定正文是否在材料中完整出现',
   line('J 收录全文',r.seen[0]?'是':'否'),line('W 收录全文',r.seen[1]?'是':'否'),
   line('原合读 J',r.base+' 段'),line('W 新增',(r.docs.length-r.base)+' 段'),
   el('p','sub','全文出现要求同一段逐字包含 H 全文。解释没有放进材料，检索命中也不等于判断有据。'));
 const keys={first:'首次 J',J:'复读 J',W:'复读 W'};
 const mode=el('select');mode.setAttribute('aria-label','高亮哪次核读的引文');
 for(const [k,s] of Object.entries(keys))if(r.notes[k])mode.add(new Option(s+' 的引文',k));
 mode.value=reader?'W':'first';
 const passages=box('passages');
 function highlight(){
  const note=r.notes[mode.value];
  passages.replaceChildren(...r.docs.map((s,i)=>{
    const marked=cuts(note,i);
    const d=card((i<r.base?'原段 ':'新增段 ')+(i+1)+'  ·  '+(marked.length?marked.length+' 处引用':'未引用'),
                 cite(s,marked,'reading'));
    if(i>=r.base)d.classList.add('addition');
    return d
  }));
  if(!r.docs.length)passages.append(el('p','sub','本题没有可展示的检索段落。'))
 }
 mode.addEventListener('change',highlight);highlight();
 return box('sequence',box('columns',overview,matches),box('detailbar',el('h3','','合读材料与新增段'),mode),passages)
}
function decision(r){
 const note=card('原始判决与附带文字',
   line('题库标签',answers[r.truth]),line('原方案 X',answers[r.x]),line('本轮 Y',answers[r.y]),
   line('解释末句 · 严格',answers[r.end.strict]),line('解释末句 · 宽',answers[r.end.wide]),
   line('回查解释方向',r.a?answers[r.a.target]:'未核读'),
   el('p','sub','末句按固定句式自动匹配。即使与标签相反，也不自动修改答案。'));
 const body=card('直接读数如何随材料变化',el('p','sub','每行先列 J，再列 W。只在三个候选答案中比较，未用新增材料重训 Y。'));
 for(const [k,title] of [['joint','4B'],['nine','9B']]){
  for(const [f,t] of [['direct','核支持'],['match','找反驳']]){
   const first=r.joint[k][f],second=r.extra[k==='joint'?'four':'nine'][f];
   body.append(line(title+' · '+t,answers[first]+' → '+answers[second]))
  }
 }
 body.append(el('p','sub','W 的两种提示均重新运行。原方案 X 与本轮 Y 采用外部分类器，不能把此处的读数当作 X 或 Y 的结果。'));
 return box('columns',note,body)
}
function render(){
 article.replaceChildren();
 const r=items[at];
 back.disabled=at===0;next.disabled=at>=items.length-1;selecting.disabled=!r;
 info.textContent=r?(at+1)+' / '+items.length:'0 / 0';
 if(!r){
   article.append(box('empty',el('h2','','没有符合条件的题目'),el('p','sub','可改选其他范围或清空筛选。')));return
 }
 selecting.value=String(at);
 const eyebrow=box('tags',el('strong','',code(r)+' · '+parts[r.part]),badge(types[r.kind],'key'));
 if(dual(r))eyebrow.append(badge('共同假判真','R'));
 if(clash(r))eyebrow.append(badge('结尾冲突','R'));
 const title=el('h2');
 title.append(cite(r.claim,cuts(r.comment,2),'question'));
 const banner=box('questionTop',eyebrow,title,
    box('tags',verdict('题库',r.truth),verdict('原方案 X',r.x),verdict('本轮 Y',r.y)));
 const nav=el('nav');nav.setAttribute('aria-label','核对内容');
 for(const [key,t] of [['why','正文与解释'],['more','补查前后'],['answers','判决记录']]){
   const m=button(t,()=>{tab=key;render();article.querySelector('nav button[aria-pressed=true]').focus({preventScroll:true})});
   m.setAttribute('aria-pressed',String(tab===key));nav.append(m)
 }
 article.append(banner,nav,({why,more:section,answers:decision})[tab](r))
}
filter();
})();
