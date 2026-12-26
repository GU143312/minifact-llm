"""Descriptive comparisons only. No search, model fitting or access to original texts."""
from argparse import ArgumentParser

from direct_study.common import F,T,put,read,require
from qa_study.base import REPORT
from qa_study.dashboard import payload

MIXED = ('liar','time','quantemp','qa')


def class_view(rows,base,method):
    # Rows are anonymous compact dashboard records. Evaluate both classes, including abstentions.
    n = len(rows)
    y = rows[0][1]
    require(y in ('T','F') and all(r[1]==y for r in rows),'Need a single truth stratum')
    result = dict(n=n,correct=sum(r[method]==y for r in rows),
                  baseline=sum(r[base]==y for r in rows),
                  repaired=sum(r[base] in ('T','F') and r[base]!=y==r[method] for r in rows),
                  lost=sum(r[base]==y!=r[method] for r in rows),
                  filled_correct=sum(r[base] in ('U','I') and r[method]==y for r in rows),
                  filled_wrong=sum(r[base] in ('U','I') and r[method] in ('T','F')
                                   and r[method]!=y for r in rows))
    require(result['correct']-result['baseline']==result['repaired']+result['filled_correct']-result['lost'],
            'Cannot reconstruct correct count')
    return result


def transitions(group):
    labels,rows = group['labels'],group['cases']
    base = labels.index('D')+2
    out = {}
    for name in labels:
        idx = labels.index(name)+2
        a,b = (class_view([r for r in rows if r[1]==label],base,idx) for label in ('T','F'))
        require(a['n']==b['n'],'Use this view only on balanced panels')
        out[name] = dict(supported=a,refuted=b,
                         both_over_80=all(5*r['correct']>4*r['n'] for r in (a,b)),
                         gained_in_both=all(r['correct']>r['baseline'] for r in (a,b)))
    return out


def skipped(rows):
    """NLI bypasses overlong pairs. Describe the affected rows, without assigning cause."""
    out = {}
    for g in ('main','extra'):
        panel = [r for r in rows if r['panel']==g]
        strata = {}
        for key,flag in (('all_pairs_read',False),('at_least_one_over_limit',True)):
            subset = [r for r in panel if bool(r['deferred'])==flag]
            methods = {}
            for k in ('D','C','H'):
                methods[k] = dict(correct_supported=sum(r['truth']==T==r[k] for r in subset),
                    correct_refuted=sum(r['truth']==F==r[k] for r in subset),
                    strict=sum(r['truth']==F and r[k]==T for r in subset))
            strata[key] = dict(news=len(subset),questions=sum(r['evidence_n'] for r in subset),
                bypassed=sum(r['deferred'] for r in subset),refuted=sum(r['truth']==F for r in subset),
                supported=sum(r['truth']==T for r in subset),counts=methods)
        out[g] = strata
    return out


def analyze():
    info = payload()
    require(info['winner']=='W','Secondary analysis follows selection of W')
    extra = skipped(read(REPORT/'decisions.json'))
    summary = read(REPORT/'results.json')['scores']
    for g,v in extra.items():
        require(sum(item['bypassed'] for item in v.values())==summary['resources'][g]['NLI_deferred'],
                'Pair coverage changed')
    return dict(selection=False,confirmatory=False,
                balanced={k:transitions(info['groups'][k]) for k in MIXED},qa_pairs=extra)


def verify():
    require(read(REPORT/'secondary.json')==analyze(),'Changed descriptive counts')


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['write','verify'])
    if p.parse_args().mode=='write':
        put(REPORT/'secondary.json',analyze())
    verify()
    print('Checked four balanced cohorts and NLI coverage')
