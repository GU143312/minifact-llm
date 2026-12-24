"""Retrospective attainable counts for selectors of existing whole answers only.

An answer not emitted by any allowed reader cannot be recovered by picking a
different reader. No model, deployable selector, or per-item oracle is exported.
"""
from collections import Counter
from .core import require
from .supplement import requirements
from .scoring import checked,summary


def counts(rows,profiles,only_negative=False):
    require(rows and len(rows)==len(profiles) and all(p and set(p)<=set('SRUX') for p in profiles),
            'Bad opportunity set')
    y=[r['truth'] for r in rows]
    require(set(y)==({'R'} if only_negative else {'S','R'}),'Not a source-label panel')
    # The extrema are compatible. Use the verdict matching the source whenever
    # available, then U or X before an explicit wrong verdict on unresolved rows.
    missing=Counter(ref for ref,p in zip(y,profiles) if ref not in p)
    forced=Counter(ref for ref,p in zip(y,profiles)
                   if ref not in p and not set(p)&set('UX'))
    out=dict(n=len(y),f=y.count('R'),missed=missing['R'],strict=forced['R'])
    if not only_negative:
        out.update(t=y.count('S'),unreachable_support=missing['S'],fp=forced['S'],
                   correct=len(y)-sum(missing.values()))
    return out


def profiles(row):
    same=row['main']
    standard=set(same.values())
    combined=standard|set(row['transfer'].values())
    retrieved=combined.union(*(row[arm].values() for arm in ('lead','diverse','target')))
    return dict(controls={same['D'],same['C']},same_two=standard,
                including_archive=combined,any_search_view=retrieved)


def report(rows):
    out={}
    for panel,neg in [('balanced',False),('risk',True)]:
        part=[r for r in rows if r['panel']==panel]
        require(len(part)==(200 if neg else 400) and len(checked(part))==12 and
                len(checked(part,'transfer'))==3,'Incomplete comparison set')
        direct=summary(part,negative=neg)['methods']['D']
        options=[profiles(r) for r in part]
        result={}
        for family in options[0]:
            data=counts(part,[d[family] for d in options],neg)
            result[family]=dict(extremes=data,deficit=requirements(data,direct,neg))
        out[panel]=result
    return out
