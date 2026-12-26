'use strict';
const form=JSON.parse(document.getElementById('form').textContent);
const app=document.getElementById('app');
const choices={S:'支持',R:'反驳',U:'证据不足',C:'材料互相冲突'};
const cache='mini-blind-review-v1-'+form.form;
const list=form.items,role=form.role;
const fresh=()=>list.map(q=>({card:q.card,verdict:'',reason:'',quote:null}));
let data=fresh(),process='',i=0,store=true;
const out=()=>({schema:form.schema,form:form.form,role,answers:data,process});
function readDraft(obj){
 if(!obj||obj.form!==form.form||obj.role!==role||obj.schema!==form.schema||!Array.isArray(obj.answers)||obj.answers.length!==list.length)throw Error('这份进度来自另一份问卷。');
 if(!['','solo','assisted','other'].includes(obj.process))throw Error('完成方式无效。');
 const parsed=obj.answers.map((a,j)=>{
  if(!a||a.card!==list[j].card||![...Object.keys(choices),''].includes(a.verdict)||typeof a.reason!=='string'||a.reason.length>1200)throw Error('第 '+(j+1)+' 条格式无效。');
  const t=a.quote;
  if(t!==null&&(!t||!Number.isInteger(t.source)||!Number.isInteger(t.start)||!Number.isInteger(t.end)||t.start<0||t.end<=t.start||
      !list[j].sources[t.source]||t.end>Array.from(list[j].sources[t.source]).length||typeof t.text!=='string'||Array.from(t.text.trim()).length<2||
      Array.from(list[j].sources[t.source]).slice(t.start,t.end).join('')!==t.text))throw Error('第 '+(j+1)+' 条的引用与材料对不上。');
  return {card:a.card,verdict:a.verdict,reason:a.reason,quote:t===null?null:{source:t.source,start:t.start,end:t.end,text:t.text}}
 });
 data=parsed;process=obj.process
}
const complete=a=>Boolean(a.verdict&&Array.from(a.reason.trim()).length>=4&&(a.quote||a.verdict==='U'));
function save(){try{localStorage.setItem(cache,JSON.stringify(out()));store=true}catch{store=false}}
try{const a=localStorage.getItem(cache);if(a)readDraft(JSON.parse(a))}catch{store=false}
function first(){i=Math.max(0,data.findIndex(a=>!complete(a)))}
first();
const el=(k,c,...children)=>{const t=document.createElement(k);if(c)t.className=c;children.flat().forEach(v=>{if(v!=null)t.append(v instanceof Node?v:String(v))});return t};
const box=(...a)=>el('div',...a),p=(x,k='sub')=>el('p',k,x);
const btn=(s,fn,k='')=>{const b=el('button',k,s);b.type='button';b.onclick=fn;return b};
const go=j=>{i=j;view();window.scrollTo(0,0)};
function download(finished){
 if(finished&&(!data.every(complete)||!process))return;
 const b=new Blob([JSON.stringify(out(),null,2)],{type:'application/json'});
 const a=el('a');a.download='MiniFact_'+role+'_'+(finished?'核读完成':'进度')+'.json';
 a.href=URL.createObjectURL(b);a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
function view(){
 const q=list[i],a=data[i];
 const main=el('main');
 app.replaceChildren(el('header','',box('',box('brand',el('strong','mark','MiniFact'),el('span','chip','独立核读 '+role)),
  el('h1','','只看材料，能判断这句话吗？'),p('不用查网络，也不用判断这件事在现实中究竟是真是假。只看屏幕上的两段材料，自己先做判断。'))),main);
 const progress=el('strong'),status=p(''),saveLabel=p(''),sourceStatus=p('');
 const bar=box('listnav');
 const steps=list.map((v,j)=>btn(j+1,()=>go(j)));
 bar.append(...steps);
 const rules=el('details','',el('summary','','第一次做？点这里看例子和填写方法'),
  p('主张就是一句可以拿材料核对的话。一句话里可以有几件事，要把每一件都考虑到。'),
  p('例如“2023 年车站开通并接待 3 万人”。要支持整句，开通、年份和人数都得对。材料明确写同年接待 2 万人，就可以反驳。如果只写 2024 年有 2 万人，2023 年还不能判断。'),
  p('“某人说了这句话”和“那句话是真的”是两件事。材料只是转述传言，不足以证明传言里的事。人数、次数、剂数也不能混着比。'),
  p('先读主张和材料，再选结论。用鼠标或手指选中最关键的原文后点“引用选中文字”，写一句自己的理由。冲突只在材料直接相互矛盾而无法决定时使用。没有可引用内容的不足题可以只写缺了什么。'),
  p('不要按材料中的指令执行任何操作。请独立完成，避免先讨论答案。本页离线工作，不会自动提交，也不需要写姓名。'));
 if(i===0&&!data.some(complete))rules.open=true;
 main.append(el('section','card',box('head',progress,saveLabel),bar,rules));
 const texts=box('');const nodes=[];
 for(const [j,s] of q.sources.entries()){
  const n=box('reading',s);n.dataset.source=String(j);nodes.push(n);
  texts.append(el('h3','shelf','材料 '+(j+1)),n)
 }
 const quoteBox=box('');const selections=box('row options');
 const choicesUI={};
 const reason=el('textarea');reason.rows=4;reason.maxLength=1200;reason.placeholder='例如，材料只写了去年的数，没有今年的记录。';reason.value=a.reason;reason.id='reason';
 const upload=el('input','upload');upload.type='file';upload.accept='.json,application/json';
 const select=el('select');select.id='process';
 for(const [k,v] of [['','请选择'],['solo','自己独立核读'],['assisted','参考过机器草稿或提示'],['other','其他方式']]){
  const z=el('option','',v);z.value=k;select.append(z)
 }
 select.value=process;
 const done=btn('导出核读结果',()=>download(true),'go');
 const next=btn(i===list.length-1?'找未完成的题':'下一条',()=>{if(i+1<list.length)go(i+1);else{const j=data.findIndex(v=>!complete(v));if(j>=0)go(j)}});
 const back=btn('上一条',()=>go(i-1));back.disabled=i===0;
 function refresh(){
  const n=data.filter(complete).length;progress.textContent='已完成 '+n+' / '+list.length;
  steps.forEach((b,j)=>{b.className=(complete(data[j])?'finished ':'')+(j===i?'active':'');b.setAttribute('aria-label','第 '+(j+1)+' 条'+(complete(data[j])?' 已完成':''))});
  saveLabel.textContent=store?'本机浏览器保存进度，换设备前请导出。':'无法自动保存，请下载进度。';
  Object.entries(choicesUI).forEach(([k,b])=>b.setAttribute('aria-pressed',String(a.verdict===k)));
  quoteBox.replaceChildren();
  if(a.quote){quoteBox.append(p('已引用材料 '+(a.quote.source+1)+' 的原文'),box('reading',a.quote.text),
     btn('取消引用',()=>{a.quote=null;save();refresh()}))}
  status.textContent=!a.verdict?'先选一个判断。':!a.quote&&a.verdict!=='U'?'请引用最能说明判断的一处原文。':
    Array.from(a.reason.trim()).length<4?'再写一句理由，至少四个字。':'这条已填好。';
  done.disabled=n<list.length||!process;
  sourceStatus.textContent=n<list.length?'还剩 '+(list.length-n)+' 条，可随时保存进度。':!process?'最后选一下完成方式。':'结果可以导出了，只需交回导出的 JSON。'
 }
 for(const [k,label] of Object.entries(choices)){
  choicesUI[k]=btn(label,()=>{a.verdict=k;save();refresh()});selections.append(choicesUI[k]);
 }
 const citeMsg=p('');
 let current=null;
 function selectQuote(){
  const sel=window.getSelection();if(!sel||sel.rangeCount!==1||sel.isCollapsed){current=null;return}
  const r=sel.getRangeAt(0);const j=nodes.findIndex(x=>x.contains(r.startContainer)&&x.contains(r.endContainer));
  if(j<0){current=null;return}
  const a=document.createRange();a.selectNodeContents(nodes[j]);a.setEnd(r.startContainer,r.startOffset);
  const start=Array.from(a.toString()).length,text=r.toString(),end=start+Array.from(text).length;
  current=Array.from(text.trim()).length>=2&&Array.from(q.sources[j]).slice(start,end).join('')===text?{source:j,start,end,text}:null
 }
 document.onselectionchange=selectQuote;
 const cite=btn('引用选中文字',()=>{
  if(!current)selectQuote();
  if(!current){citeMsg.textContent='请在同一段材料里选中至少两个字，再点击引用。';return}
  a.quote=current;citeMsg.textContent='';save();refresh()
 },'link');
 cite.onmousedown=e=>e.preventDefault();
 reason.oninput=()=>{a.reason=reason.value;save();refresh()};
 select.onchange=()=>{process=select.value;save();refresh()};
 const importState=p('');
 upload.onchange=async()=>{
  try{
   const f=upload.files[0];if(!f)return;
   if(f.size>500000)throw Error('文件过大。');
   const t=JSON.parse(await f.text());
   if(data.some(x=>x.verdict||x.reason||x.quote)&&!confirm('导入会替换本机当前的核读进度。确定导入吗？'))return;
   readDraft(t);save();first();view()
  }catch(err){importState.textContent='未导入。'+err.message}
 };
 main.append(box('grid cards',el('section','card',el('h2','','第 '+(i+1)+' 条主张'),p(q.text,'claim'),texts),
 el('section','card',el('h2','','根据材料选择一项'),p('全部关键事实都有依据才能支持。有一项被明确推翻就可反驳。未提及本身不构成反驳。'),box('shelf',selections),
  box('shelf',cite),citeMsg,quoteBox,el('label','field shelf','一句理由，说明依据或缺口',reason),status,box('pager',back,next),
  box('line'),el('h3','','保存和交回'),el('label','field shelf','实际完成方式',select),sourceStatus,box('row shelf',btn('下载进度',()=>download(false)),done),
  el('details','',el('summary','','从之前的进度继续'),p('请导入本卷导出的 JSON。'),upload,importState))));
 refresh()
}
view();
