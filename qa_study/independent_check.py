"""Optional second calculation from CSV using SciPy. No imports from the study's scoring library."""
import argparse
import csv
import json
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]/'reports'
T,F,U = 'SUPPORTED','REFUTED','NOT_ENOUGH_INFO'


def match(a,b):
    if not isclose(a,b,rel_tol=0.,abs_tol=1e-11):
        raise ValueError(f'Independent result {a} differs from report {b}')


def upper(introduced,rescued,total):
    from scipy.stats import beta

    u = 1. if introduced==total else beta.ppf(.975,introduced+1,total-introduced)
    low = 0. if rescued==0 else beta.ppf(.025,rescued,total-rescued+1)
    return float(u-low)


def audit(rows,left,right,comparison):
    from scipy.stats import binomtest

    if len({r['case'] for r in rows})!=len(rows) or not rows:
        raise ValueError('Duplicate or missing case')
    full = any(r['truth']==T for r in rows)
    pair = comparison['pair']
    risks = dict(strict=lambda g,p:g==F and p==T,missed=lambda g,p:g==F and p!=F)
    if full:
        risks['fp'] = lambda g,p:g==T and p==F
        wins = sum(r[left]!=r['truth']==r[right] for r in rows)
        losses = sum(r[left]==r['truth']!=r[right] for r in rows)
        match(wins,pair['wins'])
        match(losses,pair['losses'])
        p = binomtest(wins,wins+losses).pvalue if wins+losses else 1.
        match(p,pair['mcnemar_p_iid'])
    for col,key in ((left,'before'),(right,'after')):
        counts = comparison[key]
        match(len(rows),counts['n'])
        match(sum(r[col]==U for r in rows),counts['abstain'])
        match(sum(r[col] not in (T,F,U) for r in rows),counts['invalid'])
        if full:
            match(sum(r['truth']==r[col] for r in rows),counts['correct'])
        elif 'correct' in counts:
            raise ValueError('Accuracy on single-label evidence')
    gaps = []
    for name,test in risks.items():
        denom = sum(r['truth']==(T if name=='fp' else F) for r in rows)
        first = {r['case'] for r in rows if test(r['truth'],r[left])}
        second = {r['case'] for r in rows if test(r['truth'],r[right])}
        changes = pair['risk_changes'][name]
        match(len(first),comparison['before'][name])
        match(len(second),comparison['after'][name])
        x,y = len(second-first),len(first-second)
        match(x,changes['new'])
        match(y,changes['removed'])
        match(denom,changes['n'])
        value = upper(x,y,denom)
        match(value,changes['net_upper95_iid'])
        gaps.append(abs(value-changes['net_upper95_iid']))
    return gaps


def verify(study):
    folder = ROOT/(study+'_20261214')
    with (folder/'pairs.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f))
    doc = json.loads((folder/'results.json').read_bytes())
    gaps,tests = [],0
    if study=='direct':
        for group,res in doc['panels'].items():
            chosen = [r for r in rows if r['panel']==group]
            data = dict(before=res['D'],after=res['candidate'],pair=res['pair'])
            gaps.extend(audit(chosen,'D','candidate',data))
            tests += 1
    else:
        for group in (['time','risk'] if study=='transfer' else ['main','extra','all_negative']):
            chosen = ([r for r in rows if r['truth']==F] if group=='all_negative' else
                      [r for r in rows if r['panel']==group])
            for label,data in doc['scores'][group].items():
                right,left = label.split('_vs_')
                gaps.extend(audit(chosen,left,right,data))
                tests += 1
    print(study,tests,'paired summaries,',len(gaps),'upper limits, max abs error',max(gaps))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('studies',nargs='+',choices=['direct','transfer','qa'])
    for stage in parser.parse_args().studies:
        verify(stage)
