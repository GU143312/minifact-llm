// Added only to the completed, local record. All text comes from escaped data.
function diagnostics(x) {
  let body='';
  const line=(title,obj)=>'<div class="row"><b>'+esc(title)+'</b>'+
    Object.keys(obj).map(k=>pill(k,obj[k])).join('')+'</div>';
  if (x.obligation) {
    const description=x.obligation.same?'保留含义的那一项也覆盖了标出的文字。':
      x.obligation.covered?'引文覆盖了标出的文字，仍需单独判断含义。':'引文未覆盖标出文字的全段。其他表达也可能保留含义。';
    body+='<p class="note">'+esc(description)+' '+esc(x.obligation.why)+'</p>';
  }
  if (x.pool) {
    const a=x.pool;
    let details='<p>保留原两段，追加筛选后同一候选池的其余段落，无外查摘要。'+pill('Agent 核读',a.label)+'</p>'+
      '<p>'+esc(a.why)+'</p>'+line('原候选全读',a.decision);
    if (a.positions.length)details+='<small>核读所指的段落　'+a.positions.map(n=>'E'+n).join('、')+'</small>';
    details+=a.extras.length?a.extras.map((p,j)=>'<div class="answer"><b>E'+(j+3)+'</b><div class="en">'+esc(p[1])+'</div></div>').join(''):'<p>候选只有两段，沿用原判断。</p>';
    body+=summary('在原候选中能查到吗 · 共 '+a.passages+' 段',details);
  }
  if (x.targets) {
    let detail='<p>固定同一句和同一组材料。V 直接选择三类结论，W 同时看到提取的清单。两者都轮换三个选项。</p>';
    for (const [label,z,target] of [['原配材料',x.main,x.targets],['补查后',x.augmented,x.new_targets]]) {
      detail+='<h4>'+label+'</h4>'+line('未限定问题',{V:z.V,W:z.W})+
        line('谁说过什么',target.quote)+line('内容属实吗',target.content);
    }
    body+=summary('两种核查对象 · 转述与内容',detail,true);
  }
  if (x.noise) {
    const y=x.noise,ref=y.ref;
    const text='<p>'+esc(ref.why)+'</p><p class="en">'+esc(ref.note)+'</p>'+
      '<a target="_blank" rel="noreferrer noopener" href="'+esc(/^https?:\/\//i.test(ref.url)?ref.url:'#')+'">'+esc(ref.org)+' · '+esc(ref.date)+' ↗</a>'+
      '<p class="muted">下列每一项都保留两段原材料。关键资料为补查记录所列。</p>'+
      line('仅补相近背景',y.background)+line('背景后补关键资料',y.restored);
    body+=summary('相关背景会不会误导模型',text);
  }
  if(x.transfer) {
    let table='<p>A0 沿用上轮已拟合的评分，A1 再加入引文信息，A2 还要求指出同向依据。这三种读法沿用旧阈值。</p>'+line('原配材料',x.transfer);
    if(x.new_transfer)table+=line('补查后',x.new_transfer);
    body+=summary('上轮 Snopes 三种方法的判断',table);
  }
  return body;
}

function abstractNotes(r) {
  const key=['','原文足以支持','文摘与必要条件冲突','对象或适用范围不同','缺条件、数值或对照','结局、关系或机制没有对上','措辞强度、确定程度或因果证据有限','没有找到对应陈述','文字或解释有歧义'];
  const info='<p>'+pill('Agent 对全文的复读',r.label)+' '+esc(key[r.reason])+'</p>'+
    '<p>对应位置　'+esc(r.refs.map(j=>'E'+j).join('、'))+'</p>'+
    '<p class="muted">位置按完整文摘编号。标记的是核读时对照的句子，内容相关也可能不足以核验。这次复读已知分组汇总，未看逐题答案，不能代替正式标注。</p>';
  return summary('文摘补充核读 · 第 '+r.number+' 条',info,true);
}

function directionNotes(x) {
  const cite=[...new Set(x.links.filter(a=>a.ref>0 && a.code!=='U').map(a=>a.ref))].map(n=>'E'+n).join('、');
  return summary('为什么值得核对 · 引用位置对上了，方向却相反',
    '<p>'+esc(x.direction)+'</p><p>按全文编号，K 指向 '+esc(cite)+'。</p><div class="row">'+
    pill('参考判决',x.source)+pill('K 读全文',x.main.K)+pill('K 只读参考句',x.variants.only.z.K)+
    '</div><p class="muted">从已知错误中选出的读例。文字为 Agent 事后核读。</p>',true);
}


// Outcome-based filters are disabled after removing evidence or on unresolved items.
const pairedFilters={
  newStrict:['比同输入 D 新增假判真',x=>ref(x)==='R'&&vote(x)==='S'&&vote(x,'D')!=='S'],
  newMiss:['比同输入 D 新增漏检',x=>ref(x)==='R'&&vote(x)!=='R'&&vote(x,'D')==='R'],
  fixMiss:['比同输入 D 补回漏检',x=>ref(x)==='R'&&vote(x)==='R'&&vote(x,'D')!=='R'],
  addedStrict:['换输入后新增假判真',x=>ref(x)==='R'&&vote(x)==='S'&&vote(x,model(),'main')!=='S'],
  addedMiss:['换输入后新增漏检',x=>ref(x)==='R'&&vote(x)!=='R'&&vote(x,model(),'main')==='R'],
  removedMiss:['换输入后补回漏检',x=>ref(x)==='R'&&vote(x)==='R'&&vote(x,model(),'main')!=='R'],
  spoiled:['换输入后从对变错',x=>vote(x,model(),'main')===ref(x)&&vote(x)!==ref(x)],
  corrected:['换输入后从错变对',x=>vote(x,model(),'main')!==ref(x)&&vote(x)===ref(x)]
};
Object.assign(filters,pairedFilters,{
  batchChange:['逐条重读后改判',x=>{const p=x.repeat?.[arm()];return p&&Object.hasOwn(p.single,model())&&p.single[model()]!==vote(x)}],
  ambiguousOrder:['三个顺序没有共同最高项',x=>{
    const z=x.best?.[model()];
    return arm()==='main'&&z&&![...'SRU'].some(t=>Object.values(z).every(s=>s.includes(t)));
  }]
});
function syncFilters(){
 const a=arm(),g=$('set').value,skip=a==='gap'||g==='disputed';
 for(const opt of $('filter').options){
   const k=opt.value;
   const unavailable=(k==='batchChange'&&!get().list.some(x=>x.repeat?.[a]&&Object.hasOwn(x.repeat[a].single,model())))||
     (k==='ambiguousOrder'&&(a!=='main'||!get().list.some(x=>x.best?.[model()])))||
     (a==='main'&&['addedStrict','addedMiss','removedMiss','spoiled','corrected','changed'].includes(k));
   opt.disabled=(skip&&(k in pairedFilters||['wrong','strict','missed','fp'].includes(k)))||unavailable;
 }
 if($('filter').selectedOptions[0]?.disabled)$('filter').value='all';
}
function repeatNotes(x){
 let body='';
 if(x.best){
   body+='<p>三个顺序各自的最高分标签。并列者全部显示，最终判决取三轮的平均分。</p>';
   for(const m of ['V','W']){
    const choices=Object.values(x.best[m]);
    body+='<p><b>'+m+'</b>　'+choices.map((s,i)=>(i+1)+'　'+[...s].map(badge).join(' / ')).join('　')+'</p>';
   }
 }
 const keys=Object.keys(x.repeat||{});
 for(const key of keys){
   const a=x.repeat[key],z=x[key];
   const summaryRow=(label,d)=>'<div class="row"><span>'+label+'</span>'+Object.keys(a.single).map(m=>pill(m,d[m])).join('')+'</div>';
   body+='<h4>'+esc(armName[key])+'</h4>'+summaryRow('原批次',z)+summaryRow('逐条',a.single)+
          summaryRow('近似平分记无效 · 原批次',a.robust)+summaryRow('近似平分记无效 · 逐条',a.single_robust);
 }
 if(keys.length)body+='<small>V、W 两项平均分相差不超过百万分之一时，后两行将结论视为无效。K 为生成式，保持原读数。此处不改变主结果。</small>';
 return body?summary('选项顺序与逐条重读',body,$('filter').value==='batchChange'||$('filter').value==='ambiguousOrder'):'';
}


// Explicit locations within each original answer or appended English summary.
function partialCase(x){
 const a=x.reasoningAid;
 const head=({time:'参照时间',quantity:'数字与比较口径',scope:'范围与分母',
              event:'事件是否发生',relation:'关系与结果',voice:'谁说过什么'})[a.kind];
 const link=p=>'<div class="en"><b>E'+p.ref+'</b>　“'+esc(p.quote)+'”　<small>['+p.start_idx+', '+p.end_idx+')</small></div>';
 const ids=a.links.map((v,i)=>'<span>第 '+(i+1)+' 项 '+badge(v.code)+(v.ref?' E'+v.ref:'')+'</span>').join('');
 const details='<h4>原回答能核对什么</h4><p>'+esc(a.local)+'</p>'+a.before.map(link).join('')+
    '<h4>整句还要求什么</h4><p>'+esc(a.gap)+'</p>'+
    '<h4>补查摘要中值得核对的位置</h4>'+a.extra.map(link).join('')+
    '<p>'+esc(a.limit)+'</p><p class="muted">E 从原回答继续编号，区间按每条英文回答或新增英文摘要分别计算，从 0 开始，右端不含。完整来源在下方。</p>'+
    '<h4>K 是否引用了新材料</h4><p>'+(a.strict.parse?'严格格式可读':a.relaxed.parse?'仅宽解析可读':'分项格式无法完整读取')+
      '。'+(a.relaxed.points_to_new?'有新增材料的编号。':'没有能解析出的新增编号。')+'</p>'+
    '<div class="row">'+ids+'</div><div class="row">'+pill('整句原判',x.main.K)+pill('补查后',a.output)+pill('Agent 复读',a.after)+'</div>'+
    '<p class="muted">编号只记录模型输出。“证据不足”旁的编号不表示支持或反驳。此处为看过结果后的 Agent 解释，沿用原复读，没有裁定人工分歧。</p>';
 return summary('原回答能证明整句话吗 · '+head,details,$('set').value.startsWith('follow'));
}
