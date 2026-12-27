"""Fresh representation controls. No threshold changes, prompt changes or news input."""
import argparse
from collections import Counter,defaultdict
from fractions import Fraction
from itertools import product
import re

from .core import (RUN,OUT,Panel,require,packet,uid,labels,metadata,bind,sha,read,
                   stamp,save,EMPTY)
from .apply import observe,frozen
from .candidate import variants,READERS,TRIALS
from .legacy import register
from .views import ABSENT
from .export import safe,write_value

NAME='formats'
WHERE=RUN/'comparisons'
PROGRAM=['grounding_study/'+v+'.py' for v in ('formats','legacy','core','apply','candidate',
          'measure','signals','views','worker')]
SITES=('Amber Quay','Barrow Bend','Cherry Hearth','Dew Lane','Eldermoor Green','Fallow Brae',
       'Grove Wood','Hare Peak','Ivory Brook','Juniper Ness','Kite Mall','Linen Hollow',
       'Maple Leigh','North Reed','Opal Grove','Pear Edge','Quartz Hill','Rose Cliff',
       'Slate Beach','Tarn Orchard','Umbra Cove','Violet Marsh','Willow Ford','Zinnia Lea')
MODES=tuple(a+b for a,b in product('LPG',repeat=2))
PAIRS=('high','low')
METHODS=READERS+TRIALS
UNITS={'mass':('metric tons','kilograms'),'distance':('kilometers','meters')}
RX=re.compile(r'(?<![0-9,.-])([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+(?:\.[0-9]{3})?) '
              r'(metric tons|kilograms|kilometers|meters)\b')


def one(text):
    items=list(RX.finditer(text))
    require(len(items)==1,'Expected exactly one measured quantity')
    m=items[0]
    number=Fraction(m[1].replace(',',''))
    require(number>0,'Not a positive measurement')
    return number,m[2],m.span()


def convert_one(text):
    """Rewrite one small-unit quantity. Neither the paired text nor a label is available."""
    x,u,(a,b)=one(text)
    scale={'kilograms':'metric tons','meters':'kilometers'}
    if u not in scale:
        return text
    require(x.denominator==1,'Expected an integer in the smaller unit')
    whole,rest=divmod(int(x),1000)
    value=str(whole)+(f'.{rest:03d}' if rest else '')
    return text[:a]+value+' '+scale[u]+text[b:]


def answer(claim,record):
    """Read both final strings, independently of the scenario parameters."""
    a,ua,_=one(claim)
    b,ub,_=one(record)
    family={'metric tons':'mass','kilograms':'mass','kilometers':'road','meters':'road'}
    require(family[ua]==family[ub],'Wrong unit family')
    def site(s):
        matches=re.findall(r'the ([A-Z][a-z]+ [A-Z][a-z]+) (depot|district)\b',s)
        require(len(matches)==1,'Ambiguous or missing subject')
        return matches[0]
    def year(s):
        years=re.findall(r'\bin (20\d\d)\b',s)
        require(len(years)==1,'Ambiguous or missing year')
        return int(years[0])
    left=site(claim)
    right=site(record)
    obj,token=('depot','barley') if family[ua]=='mass' else ('district','new roads')
    require(left[1]==right[1]==obj and claim.count(token)==record.count(token)==1,
            'Object does not match amount')
    rel=re.findall(r'\b(at least|less than)\b',claim)
    require(len(rel)==1 and 'exactly ' in record,'Unknown comparison')
    if year(claim)!=year(record) or left!=right:
        return 'U'
    factors={'metric tons':1000,'kilograms':1,'kilometers':1000,'meters':1}
    reaches=b*factors[ub]>=a*factors[ua]
    return 'S' if reaches==(rel[0]=='at least') else 'R'


def amount(k,value,style):
    big,small=UNITS[k]
    if style=='L':
        return f'{value} {big}'
    if style=='P':
        return f'{value*1000} {small}'
    if style=='G':
        return f'{value*1000:,} {small}'
    if style=='literal':
        return f'{value} {small}'
    require(style=='decimal' and 0<value<1000,'Unexpected measurement')
    return f'0.{value:03d} {big}'


def render(j,above,high,claim_mode,record_mode,wrong=False):
    kind='mass' if j<12 else 'distance'
    year=2001+(7*j)%23
    threshold=(211+37*j if j<12 else 154+31*(j-12))
    margin=(3,11,5,23)[j%4]
    qty=threshold+(0 if j%3==0 else margin) if high else threshold-margin
    left=amount(kind,threshold,claim_mode)
    right=amount(kind,qty,record_mode)
    key='at least' if above else 'less than'
    place=SITES[j]
    if kind=='mass':
        stem=f'the {place} depot received'
        item='of barley'
        cited='The complete intake log confirms'
    else:
        stem=f'the {place} district built'
        item='of new roads'
        cited='The final construction register confirms'
    claim=f'In total, {stem} {key} {left} {item} in {year}.'
    record=f'{cited} that {stem} exactly {right} {item} in {year+int(wrong)}.'
    return claim,record


def cases(j,above):
    out={}
    for variant in (*MODES,'outside_L','outside_G','literal','decimal'):
        for hi,level in [(True,'high'),(False,'low')]:
            outside=variant.startswith('outside')
            trap=variant in ('literal','decimal')
            if trap and not hi:
                continue
            a,b=(variant if variant in MODES else ('L',variant[-1] if outside else variant))
            strings=render(j,above,hi,a,b,outside)
            key=variant if trap else variant+'_'+level
            target='U' if outside else ('S' if (hi and not trap)==above else 'R')
            require(answer(*strings)==target,'Text contradicts case design')
            expected=('decimal' if trap else 'outside_L' if outside else 'LL')
            u,v=('L',expected) if trap else ('L','L')
            require(tuple(convert_one(t) for t in strings)==render(j,above,hi,u,v,outside),
                    'Normalizing individual measurements changed the task')
            out[key]=(strings,target)
    require(len(out)==24,'Missing representation')
    return out


def build(write):
    main=Panel(NAME)
    ctrl=Panel(NAME+'_controls')
    source=WHERE/'numeric.lock.json'
    require(source.exists() and (WHERE/'article.lock.json').exists() and (WHERE/'search.lock.json').exists(),
            'Exploratory check must follow the initial results')
    for j,town in enumerate(SITES):
        for above in [True,False]:
            inputs=cases(j,above)
            mapping={k:register(main,packet(pair[0],[pair[1]])) for k,(pair,y) in inputs.items()}
            truth={k:y for k,(_,y) in inputs.items()}
            main.index.append(dict(id=uid('scale',town,above),group=j,axis='mass' if j<12 else 'distance',
                edge=j%3==0,above=above,cases=mapping,truth=truth))
    for i,v in main.packets.items():
        a=register(ctrl,packet(v['text'],[EMPTY]))
        b=register(ctrl,dict(v,text=ABSENT))
        ctrl.index.append(dict(id=i,cases=dict(masked=b,bare=a)))
    stats=dict(rows=len(main.index),full=len(main.packets),controls=len(ctrl.packets))
    require(stats==dict(rows=48,full=1152,controls=432),'Count drift '+str(stats))
    deps=dict(protocol=sha(OUT/'FORMATS.md'),choice=sha(RUN/'method/selected.json'),
              observed={k:sha(WHERE/(k+'.lock.json')) for k in ('article','search','numeric')},
              code=bind(PROGRAM))
    t=main.commit(['formats'],deps,stats,write)
    u=ctrl.commit(['formats'],dict(parent=t),stats,write)
    print(stats,flush=True)
    return [t,u]


def predict(write):
    models,cfg,selected=frozen()
    contract=[metadata(k)[1] for k in (NAME,NAME+'_controls')]
    observed,chain=observe(NAME,models)
    table={}
    for row in observed:
        votes=variants(row,cfg)
        table[row['id']]=''.join(votes[m] for m in METHODS)
    require(len(table)==1152 and all(set(t)<={'S','R','U','X'} for t in table.values()),
            'Missing or invalid answer')
    path=WHERE/'formats.outputs.json'
    return stamp(WHERE/'formats.outputs.lock.json',dict(selected=selected,plans=contract,
        code=bind(PROGRAM),dc=chain,outputs=save(path,table,write)),write)


def summary(rows,method):
    index=METHODS.index(method)
    def score(r,v):
        return r['votes'][v][index]
    def hit(r,v):
        return r['truth'][v]==score(r,v)
    result={}
    for key in (*MODES,'outside_L','outside_G','literal','decimal'):
        levels=[''] if key in ('literal','decimal') else ['_high','_low']
        cases=[(r,key+t) for r in rows for t in levels]
        cells=Counter(r['truth'][k]+score(r,k) for r,k in cases)
        by_scene=defaultdict(list)
        for r,k in cases:
            by_scene[r['group']].append(hit(r,k))
        require(all(len(g)==2*len(levels) for g in by_scene.values()),'Incomplete scene')
        result[key]=dict(n=len(cases),confusion=dict(sorted(cells.items())),
            correct=sum(n for label,n in cells.items() if label[0]==label[1]),
            perfect=sum(all(g) for g in by_scene.values()))
    contrast={}
    changes=[(k,'LL') for k in MODES if k!='LL']+[
        ('LP','LG'),('PL','GL'),('outside_G','outside_L'),('literal','decimal'),('LL_high','literal')]
    for a,b in changes:
        tokens=[''] if b in ('literal','decimal') else ['_high','_low']
        pairs=[(r,a+t,b+t) for r in rows for t in tokens]
        expect_change=b=='literal'
        require(all((r['truth'][i]!=r['truth'][j])==expect_change for r,i,j in pairs),
                'Expected relation changed')
        contrast[a+'_'+b]=dict(n=len(pairs),
            changed=sum(score(r,i)!=score(r,j) for r,i,j in pairs),
            both=sum(hit(r,i) and hit(r,j) for r,i,j in pairs),
            fixed=sum(not hit(r,i) and hit(r,j) for r,i,j in pairs),
            lost=sum(hit(r,i) and not hit(r,j) for r,i,j in pairs))
    return dict(scores=result,changes=contrast)


def publish(write):
    plans=build(False)
    pred=predict(False)
    table=read(WHERE/'formats.outputs.json')
    rows=[]
    for r in labels(NAME):
        meta={k:r[k] for k in ('axis','edge','above','truth')}
        rows.append(dict(id=f"V{2*r['group']+int(r['above'])+1:03d}",
                    group=f"F{r['group']+1:02d}",**meta,
                    votes={k:table[i] for k,i in r['cases'].items()}))
    rows.sort(key=lambda r:r['id'])
    summaries={scope:{m:summary([r for r in rows if r['axis']==scope or scope=='all'],m)
                for m in METHODS} for scope in ('all','mass','distance')}
    record=dict(schema='grounding.v1',name=NAME,methods=list(METHODS),base=list(READERS),
                review=list(READERS)+['X'],rows=rows,summary=summaries)
    safe({k:v for k,v in record.items() if k!='name'})
    path=OUT/'formats.json'
    write_value(path,record,write)
    return stamp(WHERE/'formats.lock.json',dict(inputs=plans,pred=pred,summary=sha(path)),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('operation',choices=('freeze','check','predict','replay','seal','verify'))
    op=cli.parse_args().operation
    if op in ('freeze','check'):
        print(build(op=='freeze'))
    elif op in ('predict','replay'):
        print(predict(op=='predict'))
    else:
        print(publish(op=='seal'))
