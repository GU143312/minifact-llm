"""Auditable Agent alignments, distinct human references. No inferred human agreement."""
import os
from pathlib import Path
from collections import Counter
import argparse
from .core import RUN,read,require,unique,sha,persist,opaque
from .inference import load_results
from .intake import CONFIRMED

MARKS='b72c78fde1b2e909df37b2babfee6473636843a4fe3f88c7bcb0ba5eba3f9571'
TYPES={'a':'standalone','r':'repetition','f':'incomplete','m':'merged','p':'semantic_shift'}


def align(create=False):
    src=Path(os.environ['KEYFACT_REVIEW'])
    manual=RUN/'legacy_alignment.json'
    require(sha(src)==CONFIRMED and sha(manual)==MARKS,'Changed review')
    gold=read(src)['items']
    rows=unique(load_results('legacy60','extract'))
    cases=[]
    for j,(g,a) in enumerate(zip(gold,read(manual),strict=True),1):
        require(j==a['i'],'Position mismatch')
        k=opaque(g['text'])
        pred=rows[k]
        classes=a['types']
        require(len(classes)==len(pred['facts']) and set(classes)<=set(TYPES),'Unknown extracted line')
        matched=[]
        for i,(ref,record) in enumerate(zip(g['facts'],a['match'],strict=True),1):
            code,_,mask=record.partition('+')
            rid=int(code)
            qual=[x['kind'] for x in ref['qualifiers']]
            require(len(qual)==len(mask) and set(mask)<=set('01') and 0<=rid<=len(classes),
                    'Missing fact, anchor or qualifier')
            kind=classes[rid-1] if rid else None
            require((not rid and '1' not in mask) or kind in ('a','m','p'),'Bad alignment')
            complete=kind=='a' and '0' not in mask and i not in a['extra_omitted']
            matched.append(dict(line=rid,captured=bool(rid),atomic=kind in ('a','p'),
                                intact=complete,qualifiers=qual,kept=mask))
        for line,n in Counter(f['line'] for f in matched if f['line']).items():
            require(n==1 or classes[line-1]=='m','Non-merged credit for more than one fact')
        for line in pred['facts']:
            require(line['positions'] and all(g['text'][s:e]==line['quote'] for s,e in line['positions']),
                    'Spurious match')
        cases.append(dict(id=k,n=j,classes=classes,proposed=len(pred['rows']),
                  located=sum(bool(x['positions']) for x in pred['rows']),accepted=len(pred['facts']),
                  repeated_spans=sum(len(x['positions'])>1 for x in pred['facts']),clean=pred['clean'],
                  extra_omitted=a['extra_omitted'],matched=matched))
    require(len(cases)==len(rows)==60,'Incomplete alignment')
    persist(RUN/'legacy_semantics.json',cases,create)
    return cases


def summary(cases):
    facts=[f for x in cases for f in x['matched']]
    types=Counter(TYPES[c] for x in cases for c in x['classes'])
    counts=Counter()
    kept=Counter()
    for f in facts:
        for kind,flag in zip(f['qualifiers'],f['kept'],strict=True):
            counts[kind]+=1
            kept[kind]+=int(flag)
    scored={s:sum(f[s] for f in facts) for s in ('captured','atomic','intact')}
    full={s:sum(all(f[s] for f in x['matched']) for x in cases) for s in ('captured','atomic','intact')}
    spans={s:sum(x[s] for x in cases) for s in ('proposed','located','accepted','clean','repeated_spans')}
    return dict(n=len(cases),facts=len(facts),reference=scored,sentences=full,spans=spans,
                types=dict(types),qualifiers=sum(counts.values()),preserved=sum(kept.values()),
                by_kind={k:dict(n=c,kept=kept[k]) for k,c in sorted(counts.items())})


def study(cases):
    value=summary(cases)
    require(value['facts']==81 and value['qualifiers']==154,'Lost references')
    return dict(all=value,one=summary([r for r in cases if len(r['matched'])==1]),
               multiple=summary([r for r in cases if len(r['matched'])>1]))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--create',action='store_true')
    args=cli.parse_args()
    items=align(args.create)
    print(study(items)['all'])
