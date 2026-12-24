"""Sensitivity to the user's revised bilingual development feedback. No query/candidate changes."""
import argparse
import os
from pathlib import Path
from collections import Counter
from essential_study.core import labels as archived_labels
from essential_study.intake import VENDOR
from .core import RUN,OLD,OUT,sha,read,save,bind,require,keyed,stamp,labels,object_sha
from .assessment import totals
from .export import write_value,verified

DIR=RUN/'feedback'
FEEDBACK='c3a26c01347cc75cb6d11bd9ee6ce0db5dc1ad35d6c2c3e859e4912ac8a2c017'
PREVIOUS='9ccdf3a50db8eeba0fd41582cbeba6ed5830223760d5d0e9ad488ba4b9286029'
PROMPTS='0c790895785b3585ebddad47f9c03ffd9fd4912fffb1e7deeb5bf044d9eb403f'
MATERIAL='e8cbca88ec6a404da9ebfeeead134aab560ad25475b9d7047c34f49c7290d93d'
FACTS='16b6f191492380b7a175be6d3b9947277c11ce210a9a63b08bb3adee1954da3a'
GUIDED='7d085c95b421d27ff424c7f9bfd20843ec4dc22b1369197486c56e7d5524e965'
FILES=['grounding_study/feedback.py','grounding_study/assessment.py','grounding_study/legacy.py',
       'essential_study/intake.py']
PRE=('D','C','K','P')
ADD=('X','N','A')
RISKY=('理由仍有问题','留待裁决')


def checks(write):
    old=Path(os.environ['KEYFACT_SILVER'])
    updated=Path(os.environ['MINIFACT_REVISED'])
    inputs=old/'01_inputs_120.json'
    orig=old/'03_reviews_120.json'
    generated=OLD/'generated/dev'
    sources=[updated,inputs,orig,OLD/'results/dev.json',generated/'extract/output.json',
             generated/'guided/output.json']
    hashes=[sha(p) for p in sources]
    require(hashes==[FEEDBACK,PROMPTS,PREVIOUS,MATERIAL,FACTS,GUIDED],'Development artifact mismatch')
    after,items,before,pred,extract,guided=[read(f) for f in sources]
    require(FEEDBACK!=PREVIOUS and all(sha(p)==read(p.parent/'sealed.json')['output']
            for p in sources[-2:]),'Old outputs changed')
    rows=assemble(keyed(after),keyed(items),keyed(before),pred,keyed(extract),keyed(guided))
    certificate=DIR/'inputs.lock.json'
    if write and not certificate.exists():
        require(not (RUN/'comparisons/legacy.json').exists(),'Late feedback disclosure')
    digest=save(DIR/'inputs.json',rows,write)
    return rows,stamp(certificate,dict(upstream=hashes,dev=sha(OLD/'data/dev.lock.json'),
        files=bind(FILES),design=sha(OUT/'FEEDBACK.md'),rows=digest),write)


def focus_quality(statement,cue,facts):
    i,j=cue['start_idx'],cue['end_idx']
    require(0<=i<j<=len(statement) and statement[i:j]==cue['quote'],'Bad key phrase')
    single=False
    possible=False
    loc=0
    all_quotes=facts['rows']
    for r in all_quotes:
        quote=r['quote']
        for a,b in r['positions']:
            require(0<=a<b<=len(statement) and statement[a:b]==quote,'Bad extraction offset')
        loc+=int(bool(r['positions']))
    for r in facts['facts']:
        require(r['usable'] and r['positions'],'Unanchored candidate')
        for a,b in r['positions']:
            if a<=i<j<=b:
                possible=True
                single|=len(r['positions'])==1
    return dict(quoted=len(all_quotes),located=loc,unique=single,covers=possible)


def assemble(after,items,before,pred,facts,full):
    refs=keyed(archived_labels('dev'))
    require(len(refs)==120 and set(refs)==set(items)==set(before)==set(after),'Feedback items moved')
    require(set(full)==set(pred)=={x['cases']['main'] for x in refs.values()} and
            set(facts)=={x['claim'] for x in pred.values()},'Historical item mismatch')
    records=[]
    for code,r in refs.items():
        item,u,v=items[code],before[code],after[code]
        require(u['vendor_orders']==v['vendor_orders'] and r['phase']==v['phase']==item['phase']
                and v['gold'] is False,'Feedback provenance')
        english=item['original_en']
        n=len(english['evidence'])
        require(n==len(item['presented_zh']['evidence']),'Answer alignment')
        edits=Counter()
        for reviewer in 'AB':
            src=u['vendor'][reviewer]
            target=v['answers'][reviewer]
            require(set(src)==set(target),'Review shape')
            edits.update(k for k in src if target[k]!=src[k])
            require(bool(reviewer in v['role_edited'])==(src!=target),'Unmarked feedback')
            require(target['reason'].strip() and target['evidence'] and
                    set(target['evidence'])<={f'E{i+1}' for i in range(n)},'Evidence number out of range')
        targeted=v['after_targeted_feedback']
        status=v['requested_item_status']
        require(targeted==(status is not None) and status in (None,'已解决',*RISKY)
                and (not edits or targeted),'Out-of-scope review changes')
        def relations(d):
            return ''.join(VENDOR[d[k]['relation']] for k in 'AB')
        base=relations(u['vendor'])
        post=relations(v['answers'])
        require(base==''.join(r['human']) and (base[0]==base[1])==v['human_before_agreed']
                and (post[0]==post[1])==v['agreed'],'Inconsistent consensus')
        pid=r['cases']['main']
        row=pred[pid]
        links=full[pid]
        require(row['votes']['K']==links['vote'] and row['links_valid']==links['valid']
                and row['links']==links['links'],'Guided outcome mismatch')
        coverage=focus_quality(english['text'],r['focus'],facts[row['claim']])
        both=v['answers']
        same=[set(both[j]['evidence']) for j in 'AB']
        common=same[0]&same[1]
        cited={f"E{q['ref']}" for q in links['links'] if q['ref']>0}
        require(cited<={f'E{i+1}' for i in range(n)},'Guided citation outside packet')
        habits=[set(both[j]['issues']) for j in 'AB']
        records.append(dict(key=pid,pre=base,post=post,targeted=targeted,status=status,
               unchanged=not edits,edits=dict(edits),agent=r['agent'],cue=any(r['cues']),
               cited=bool(cited),shared=bool(common),valid=links['valid'],overlap=bool(common&cited),
               evidence_same=same[0]==same[1],factors_same=habits[0]==habits[1],q=n,
               **coverage,votes={m:row['votes'][m] for m in PRE}))
    require(Counter(v['status'] for v in records)=={None:102,'已解决':9,RISKY[0]:5,RISKY[1]:4},
            'Unexpected follow-up mix')
    return records

def agreement(pairs):
    a=Counter(x[0] for x in pairs)
    b=Counter(x[1] for x in pairs)
    n=len(pairs)
    table=Counter(pairs)
    agree=sum(v for k,v in table.items() if k[0]==k[1])
    hits=table['UU']
    expect=sum(a[k]*b[k] for k in set(a)|set(b))
    return dict(cells=dict(table),n=n,same=agree,opposite=table['SR']+table['RS'],
                kappa=(n*agree-expect)/(n*n-expect) if expect<n*n else None,
                unknown_agreement=2*hits/(a['U']+b['U']) if a['U']+b['U'] else None)


def groups(rows):
    def accepted(r,k='post'):
        return r[k][0]==r[k][1]
    a=[r for r in rows if accepted(r,'pre')]
    b=[r for r in rows if accepted(r)]
    c=[r for r in b if r['status'] not in RISKY]
    ag=[r for r in b if r['agent']==r['post'][0]]
    result=dict(before=a,after=b,consistent=[r for r in b if r['pre']==r['post']],
        filtered=c,untargeted=[v for v in b if not v['targeted']],with_agent=ag,
        without_cue=[v for v in ag if not v['cue']],new=[v for v in b if v not in a],
        shared_focus=[v for v in b if v['unique']],other_focus=[v for v in b if not v['unique']],
        shared_citation=[v for v in b if v['overlap']],multiple=[v for v in b if v['q']>=2],
        overlap_multiple=[v for v in b if v['q']>=2 and v['overlap']])
    return {k:v for k,v in result.items() if v}


def ambiguity_band(rows,method,base='D'):
    # One common reference per item, chosen from the two submitted answers.
    delta=[]
    for r in rows:
        results=[int(r['votes'][method]==y)-int(r['votes'][base]==y) for y in set(r['post'])]
        delta.append((min(results),max(results)))
    return dict(n=len(rows),min=sum(a for a,b in delta),max=sum(b for a,b in delta))


def measure(rows,methods):
    d={}
    for group,items in groups(rows).items():
        y=[r['pre' if group=='before' else 'post'][0] for r in items]
        d[group]={m:totals(y,[r['votes'][m] for r in items]) for m in methods}
    def quality(seq):
        q={k:sum(v[k] for v in seq) for k in ('quoted','located','covers','unique','shared',
                'cited','valid','overlap','evidence_same','factors_same')}
        return dict(n=len(seq),**q)
    window=groups(rows)
    count={k:quality(items) for k,items in (('all',rows),('agreement',window['after']),
           ('strict',window['filtered']),('multiple',window['multiple']))}
    change=dict(Counter(('Y' if v['pre'][0]==v['pre'][1] else 'N')+
                        ('Y' if v['post'][0]==v['post'][1] else 'N') for v in rows))
    return dict(before=agreement([v['pre'] for v in rows]),after=agreement([v['post'] for v in rows]),
        targeted=sum(v['targeted'] for v in rows),transition=change,
        edited=dict(sum((Counter(r['edits']) for r in rows),Counter())),
        coverage=count,results=d,ranges={m:ambiguity_band(rows,m) for m in methods if m!='D'})


def run(verb):
    rows,source=checks(verb=='plan')
    old=measure(rows,PRE)
    pre=save(DIR/'pre.json',old,verb=='plan')
    print('Before / after',old['before']['same'],old['after']['same'],
          'changes',old['edited'],'overlap',old['coverage']['agreement']['overlap'],flush=True)
    if verb in ('plan','check'):
        return source
    file=RUN/'comparisons/legacy.json'
    legacy=verified(file)
    sample={r['before']:legacy['decisions'][r['cases']['main']] for r in labels('legacy')
            if r['section']=='dev'}
    require(set(sample)=={r['key'] for r in rows},'Incomplete regression')
    for r in rows:
        observed=sample[r['key']]
        require(all(observed[m]==r['votes'][m] for m in ('D','C')),'Changed old prediction')
        r['votes'].update({m:observed[m] for m in ADD})
    summary=measure(rows,PRE+ADD)
    for m in (*ADD,'D','C'):
        require(summary['results']['before'][m]==legacy['summary'][m]['tier1'],'Before-feedback mismatch')
    stamp(DIR/'results.lock.json',dict(source=source,baseline=pre,observed=sha(file),
          digest=object_sha(summary)),verb=='seal')
    write_value(OUT/'feedback.json',summary,verb=='seal')
    print({k:v['correct'] for k,v in summary['results']['after'].items()},flush=True)
    return sha(OUT/'feedback.json')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('verb',choices=['plan','check','seal','verify'])
    print(run(parser.parse_args().verb))
