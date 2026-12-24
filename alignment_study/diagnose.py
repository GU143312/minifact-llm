"""Arithmetic and oracle bounds for already-fixed outputs. No new threshold or claim selection."""
from argparse import ArgumentParser
from collections import Counter

from .shared import F, T, U, OUT, read, check, require
from .stats import summarize

METHODS = dict(news=('D','C','local','frozen','joint','matched_epoch','same_gate'),
               claims=('D','C','local','adapt','score','anchor','verify'))
MARGINS = dict(strict=(1,10), missed=(3,20), fp=(1,4))
AMBIG = 'AMBIGUOUS'
PATH = OUT/'diagnosis.json'


def minimum(trial, baseline):
    """Correction only improves. A strict miss corrected to F also removes one inclusive miss."""
    n, pos, neg = (trial[k] for k in ('n','t','f'))
    require(n==pos+neg and n>0 and neg>0 and all(trial[k]==baseline[k] for k in ('n','t','f')),
            'Cannot compare different or nonbinary groups')
    keys = ('strict','missed','fp') if pos else ('strict','missed')
    require(all(x['strict'] <= x['missed'] <= neg and x['fp'] <= pos and
                x['correct']==n-x['missed']-(pos-x['true_hit']) for x in (trial,baseline)), 'Risk identity')
    limits = {k:min(baseline[k],(pos if k=='fp' else neg)*a//b)
              for k,(a,b) in MARGINS.items() if k in keys}
    excess = {k:max(0,trial[k]-limits[k]) for k in limits}
    risk_false = max(excess['strict'], excess['missed'])
    risk_true = excess.get('fp',0)
    result = dict(limits=limits, excess=excess, fix_false=risk_false, fix_true=risk_true)
    if pos:
        need = max(4*n//5+1, baseline['correct']+(n+19)//20)
        missing = max(0,need-trial['correct'])
        result.update(accuracy_target=need, accuracy_shortfall=missing, attainable=need<=n)
    else:
        missing = 0
    result['minimum_changes'] = max(risk_false+risk_true,missing)
    return result


def availability(rows, methods):
    all_wrong = Counter()
    for x in rows:
        y = x['truth']
        if all(x['main'][m]!=y for m in methods):
            all_wrong[y]+=1
    count = sum(all_wrong.values())
    return dict(n=len(rows), methods=list(methods), never_right=count,
                never_support=all_wrong[T], never_refute=all_wrong[F], any_right=len(rows)-count)


def panel(rows, family):
    methods = METHODS[family]
    base = summarize(rows,'D')
    return dict(n=len(rows), t=base['t'], f=base['f'],
                corrections={m:minimum(summarize(rows,m),base) for m in methods},
                original_pair=availability(rows,['D','C']), all_choices=availability(rows,methods))


def review(rows):
    selected = [r for r in rows if r.get('review')]
    gold = Counter(r['truth'] for r in selected)
    require(gold=={T:30,F:30} and all(r['review']['relation'] in {T,F,U,AMBIG} for r in selected),
            'Wrong mask or note')
    def available(loose):
        usable = [r for r in selected if (r['review']['relation'] != U if loose else
                                         r['review']['relation'] == r['truth'])]
        f = sum(x['truth']==F for x in usable)
        return dict(usable=len(usable), falses=f, more_for_accuracy=max(0,49-len(usable)),
                    more_for_detection=max(0,26-f))
    def reasons(m,pred):
        considered = [r for r in selected if pred(r['truth'],r['main'][m])]
        reasons = Counter(r['review']['relation'] for r in considered)
        return dict(n=len(considered),
                    agrees=sum(r['review']['relation']==r['main'][m] for r in considered),
                    disagrees=sum(r['review']['relation'] in (T,F) and
                                  r['review']['relation']!=r['main'][m] for r in considered),
                    unresolved=reasons[U], ambiguous=reasons[AMBIG])
    return dict(n=len(selected), agrees=available(False), optimistic=available(True),
                results={m:dict(right=reasons(m,lambda y,z:y==z),
                    false_alarm=reasons(m,lambda y,z:y==T and z==F),
                    missed_as_true=reasons(m,lambda y,z:y==F and z==T)) for m in METHODS['claims']})


def compute():
    def data(name):
        return read(OUT/'decisions'/(name+'.json'))
    results = {k:panel([r for r in data(k) if r['paired']], 'news') for k in ('news_test','news_reserve')}
    claims = data('claims_test')
    focus = [r for r in claims if not r['extra']]
    results.update(claims_test=panel(focus,'claims'), review=review(focus),
                   claims_extra=panel([r for r in claims if r['extra']],'claims'))
    return results


def publish(create=False):
    return check(PATH, compute(), create)


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('--create', action='store_true')
    print(publish(parser.parse_args().create))
