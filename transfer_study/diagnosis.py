"""Descriptive transitions for the three already-locked verdicts. No new predictor is evaluated."""
from collections import Counter

from direct_study.common import put,read,require,sha
from direct_study.metrics import bound
from transfer_study.base import REPORT


def breakdown(rows):
    counts = Counter()
    for r in rows:
        if r['C']!=r['S']:
            counts[r['truth'],r['C'],r['S']] += 1
    return [dict(truth=g,old=c,new=s,n=n) for (g,c,s),n in sorted(counts.items(),key=str)]


def fragility(new,saved,total):
    """How many more new strict errors would make just this conservative bound positive?"""
    current = bound(new,saved,total)
    step = 0
    while step+new+saved<=total and bound(new+step,saved,total)<=0:
        step += 1
    require(step+new+saved<=total,'No such crossing')
    return dict(new=new,saved=saved,n=total,observed=current,
                additional_new_to_cross_zero=step,hypothetical_upper=bound(new+step,saved,total))


def diagnosis(folder=REPORT):
    rows,stats = read(folder/'decisions.json'),read(folder/'results.json')['scores']
    require(all(r['c_score']==r['s_score'] for r in rows),'C and S no longer use the same raw score')
    panels = {k:[r for r in rows if r['panel']==k] for k in ('time','risk','reversal','absence')}
    flows = {k:breakdown(v) for k,v in panels.items()}
    cue = []
    for flag in (False,True):
        block = [r for r in panels['time'] if r['reading'] and r['reading']['cue']==flag]
        cue.append(dict(cue=flag,n=len(block),matches={m:sum(r[m]==r['truth'] for r in block) for m in 'DCS'}))
    sensitivity = {}
    for panel in ('time','risk'):
        x = stats[panel]['S_vs_D']['pair']['risk_changes']['strict']
        sensitivity[panel] = fragility(x['new'],x['removed'],x['n'])
        require(sensitivity[panel]['observed']==x['net_upper95_iid'] and
                sum(r['n'] for r in flows[panel])==stats[panel]['S_vs_C']['pair']['change_count'],
                'Report disagrees with measured transitions')
    return dict(post_score=True,selection=False,decisions=sha(folder/'decisions.json'),
                same_C_S_scores=True,C_to_S=flows,review_cues=cue,hypothetical_sensitivity=sensitivity)


if __name__=='__main__':
    print('Existing verdicts only',put(REPORT/'diagnosis.json',diagnosis()))
