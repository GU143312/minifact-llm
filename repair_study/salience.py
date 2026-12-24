"""Fixed per-token and joint evidence summaries. No label, time group or retrieval ranks."""
import math
import re
import numpy as np
from record_study import conditions,signals
from direct_study.readings import decode_vector
from . import links
from .shared import need

DATE=re.compile(r'(?:19|20)\d{2}(?:年)?(?:\d{1,2}月(?:\d{1,2}[号日])?)?|\d{1,2}月(?:\d{1,2}[号日])?'
    r'|\d{1,2}[号日时]|[上下]半年|[去今明]年|截至|截止|当日|昨日|近日|本月|目前|同期')
COUNT=re.compile(r'(?:[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[零〇一二三四五六七八九十两百千万亿]+)'
                 r'[十百千万亿余多]*(?:%|％|个百分点|人民币|美元|万元|元|人次|小时|名|位|人|记|家|例|倍|成|剂|天|吨|公斤|次)?')
MODAL=re.compile(r'甚至|仅|全部|首次|首个|最大|最高|最少|一定|完全|唯一|可能|导致|表示|宣布|声称|称'
                 r'|报道|据悉|表明|预测|预计|已|将|计划|之前|累计|同比|环比|均|平均|所有|正式|确认|并非|仅有|只|任意|任何|从未|不|未|无|没')
GROUPS=('all','date','quantity','number','qualification','remainder','novel','seen')


def intersects(span,ranges):
    return any(i<span[1] and span[0]<j for i,j in ranges)


def masks(q,parts,offsets):
    dates=[m.span() for m in DATE.finditer(q)]
    dims=[m.span() for m in conditions.QTY.finditer(q)]
    numbers=[m.span() for m in COUNT.finditer(q) if not intersects(m.span(),dates)]
    parts_scope=[m.span() for t in (MODAL,links.BOUND,links.DIRECTION,signals.FLIP)
                  for m in t.finditer(q)]
    a=np.array([[intersects(pair,group) for pair in offsets]
               for group in (dates,dims,numbers,parts_scope)],dtype=bool)
    # Use neighbouring characters to distinguish a copy of the same number from a bare numeral.
    copied=np.array([any(q[max(l-1,0):r+1] in s for s in parts) for l,r in offsets],dtype=bool)
    return dict(zip(GROUPS,[np.ones(len(offsets),bool),*a,~a.any(0),~copied,copied],strict=True))


def stats(x):
    if not len(x):
        return [0.]*9
    y=np.sort(x)
    n=len(y)
    return [float(np.mean(x)),float(np.std(x)),y[0],y[-1],y[(n-1)//10],y[(n-1)//2],
            y[9*(n-1)//10],float(np.mean(x<-2.)),float(np.mean(x<-.25))]


def token_features(doc,record):
    given=np.asarray(record['given'],dtype=float)
    alone=np.asarray(record['empty'],dtype=float)
    n=len(given)
    need(n==len(alone)==len(record['offsets']) and n and doc['id']==record['id'],'Misaligned logprobs')
    diff=given-alone
    columns=masks(doc['text'],doc['passages'],record['offsets'])
    signals_map=[given,alone,diff]
    results=[]
    for mask in columns.values():
        v=[a[mask] for a in signals_map]
        val=[float(mask.any()),float(mask.mean()),float(mask.sum())]
        for x in v:
            val.extend(stats(x))
        if mask.any():
            a,b,z=v
            val.extend([z[a.argmin()],b[a.argmin()],a[b.argmin()],a[z.argmin()],b[z.argmin()],
                        float(np.mean(z>1)),float(np.mean((z<-.5)&(a<-1.)))])
        else:
            val.extend([0.]*7)
        results.extend(val)
    for width in (2,4,8):
        w=min(n,width)
        for x in signals_map:
            y=np.convolve(x,np.ones(w)/w,mode='valid')
            results.extend([y.min(),y.max(),y[0],y[-1]])
    need(len(results)==332 and all(math.isfinite(v) for v in results),'Bad probability summary')
    return results,dict(n=n,given=float(given.mean()),empty=float(alone.mean()),
                      difference=float(diff.mean()),critical=int((~columns['remainder']).sum()))


def joint(doc,observations,dim,modes):
    need(doc['id']==observations['id'] and modes,'Missing prompt')
    hidden=[]
    model_scores=[]
    native={}
    for m in modes:
        v=observations[m]
        hidden.append(decode_vector(v['hidden_f32'],dim))
        scores=signals.scores(v['lp'])
        model_scores+=scores
        native[m]='SRU'[int(np.argmax(scores[:3]))]
    if len(modes)==2:
        model_scores.extend(x-y for x,y in zip(model_scores[:8],model_scores[8:16],strict=True))
    return np.concatenate(hidden),model_scores,native
