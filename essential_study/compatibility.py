"""Count conflicts between source verdicts and one reader's evidence judgments.

These are conditional arithmetic limits on this fixed panel, not estimated rates,
data-set relabeling, or deployable decisions. Ambiguity is always resolved in the
source's favor. All unaudited cases can be perfect, without extrapolation.
"""
from collections import Counter
from .core import require


def ceiling(truth,reading,full_n,full_negative,keep_direction):
    """Keep unknowns. Optionally require S and R to follow the evidence reading too."""
    n=len(truth)
    require(n==len(reading) and n>0 and set(truth)<=set('SR') and set(reading)<=set('SRUA'),
            'Unexpected evidence comparison')
    neg=truth.count('R')
    require(neg<=full_negative and n-neg<=full_n-full_negative,'Impossible population')
    available=[e if e=='U' or (keep_direction and e!='A') else label
               for label,e in zip(truth,reading,strict=True)]
    tab=Counter(y+z for y,z in zip(truth,available,strict=True))
    correct=tab['SS']+tab['RR']
    missed=neg-tab['RR']
    strict=tab['RS']
    fp=tab['SR']
    # The risk budgets refer to the full panel, never a separately graded subset.
    budget=full_negative*15//100
    require(correct+missed+fp+tab['SU']==n,'Inconsistent ceiling')
    return dict(audited_n=n,audited_negative=neg,correct_at_most=correct,strict_at_least=strict,
               missed_at_least=missed,fp_at_least=fp,
               whole_correct_at_most=correct+full_n-n,whole_miss_budget=budget,
               miss_slack=budget-missed,excess=max(0,missed-budget))


def limits(truth,readings,full_n,full_negative):
    def profile(codes):
        return dict(joint=dict(Counter(y+z for y,z in zip(truth,codes,strict=True))),
                 withhold=ceiling(truth,codes,full_n,full_negative,False),
                 directions=ceiling(truth,codes,full_n,full_negative,True))
    return {k:profile(z) for k,z in readings.items()}


def report(rows):
    main=[r for r in rows if r['panel']=='balanced']
    subset=[r for r in main if 'audit' in r]
    y=[r['truth'] for r in subset]
    require(len(main)==400 and sum(r['truth']=='R' for r in main)==200 and
            Counter(y)=={'S':40,'R':40},'Wrong target panel')
    readings=dict(initial=[r['audit']['before'] for r in subset],
                  pool=[r['pool']['label'] for r in subset],
                  updated=[r['audit']['after'] for r in subset])
    transitions={key:dict(Counter(a+b for c,a,b in
                 zip(y,readings['initial'],readings['updated'],strict=True) if c==key))
                 for key in 'SR'}
    return dict(n=len(main),negative=200,sets=limits(y,readings,len(main),200),
                changes=transitions)
