"""Retrospective denominator and sensitivity checks on the fully read news sample."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from fractions import Fraction

from direct_study.common import F, T, U, put, read, require, sha
from evidence_study.base import PUBLIC

FILE = PUBLIC / 'rates_metrics.json'
GROUPS = {'true': (T, F, 'S'), 'false': (F, T, 'R')}


def change_count(i, x, s, y):
    """Fewest I <-> aligned reassignments giving x/i <= y/s. Both sides stay nonempty."""
    require(0 <= x <= i and 0 <= y <= s, 'Invalid group sizes')
    if not (i and s):
        return None
    if x * s <= y * i:
        return 0
    best = None
    for errors in range(x + 1):
        # A favorable move assigns an I error to the aligned side, or an aligned
        # non-error to I. Other moves cannot make the I rate smaller by comparison.
        for rest in range(s - y + 1):
            ins = i - errors + rest
            aligned = s + errors - rest
            if ins and aligned and (x - errors) * aligned <= (y + errors) * ins:
                total = errors + rest
                best = total if best is None else min(total, best)
    return best


def sensitivity(rows):
    # tuples are (outlet, primary question, quality group, binary error)
    def size(k):
        return sum(q == k for _, _, q, _ in rows), sum(e for _, _, q, e in rows if q == k)
    i, x = size('I')
    s, y = size('aligned')
    a, z = size('A')
    if not (s and i):
        return None
    lo = Fraction(x, i + a - z) - Fraction(y + z, s + z)
    hi = Fraction(x + z, i + z) - Fraction(y, s + a - z)
    return dict(minimum_reassignments=change_count(i, x, s, y),
                possible_gap_with_ambiguity=[float(lo), float(hi)])


def balanced(rows, level):
    require(level in ('site', 'site_focus'), 'Unknown standardization')
    groups = defaultdict(lambda: {'aligned': [], 'I': []})
    for site, point, quality, error in rows:
        if quality in ('I', 'aligned'):
            groups[site, point if level=='site_focus' else None][quality].append(error)
    use = []
    for (site, _), data in groups.items():
        i, s = data['I'], data['aligned']
        weight = min(len(i), len(s))
        if weight:
            use.append((site, weight, len(i), len(s), Fraction(sum(i),len(i)), Fraction(sum(s),len(s))))
    if not use:
        return None
    def means(items):
        return tuple(sum(row[1]*row[j] for row in items)/sum(row[1] for row in items) for j in (4,5))
    a, b = means(use)
    sites = {r[0] for r in use}
    leave = []
    if len(sites) > 1:
        for site in sites:
            i, s = means([r for r in use if r[0] != site])
            leave.append(float(i-s))
    return dict(sites=len(sites), cells=len(use), weight=sum(r[1] for r in use),
                insufficient_n=sum(r[2] for r in use), aligned_n=sum(r[3] for r in use),
                insufficient=float(a), aligned=float(b), gap=float(a-b),
                leave_site_out=[min(leave), max(leave)] if leave else None)


def endpoints(rows, model, group):
    truth, other, aligned = GROUPS[group]
    data = [r for r in rows if r['truth']==truth]
    conditions = {k:Counter(r['results'][model] for r in data if r['before']==k) for k in 'SIRA'}
    result = dict(counts={k:dict(n=v.total(), T=v[T], F=v[F], U=v[U], invalid=v[None])
                          for k,v in conditions.items()})
    for metric in ('wrong', 'lost'):
        values = []
        for r in data:
            relation = r['before']
            quality = 'aligned' if relation==aligned else relation
            pred = r['results'][model]
            event = (pred==other) if metric=='wrong' else (pred!=truth)
            values.append((r['publisher'],r['point'],quality,int(event)))
        result[metric] = dict(sensitivity=sensitivity(values),
                              site=balanced(values, 'site'), site_focus=balanced(values, 'site_focus'))
    return result


def compute():
    news = [r for r in read(PUBLIC/'news_cases.json') if r['panel']=='main']
    opinions = read(PUBLIC/'reading_cases.json')
    by_case = {r['case']:r for r in opinions}
    require(len(opinions)==len(by_case)==len({r['case'] for r in news})==len(news)==400
            and set(by_case)=={r['case'] for r in news}, 'Need unique, complete original readings')
    require(Counter(r['truth'] for r in news)=={T:200,F:200},'Both labels required')
    data = []
    for r in news:
        o = by_case[r['case']]
        require(o['before'] in set('SIRA') and o['point'] in set('NUYGQCELD') and r['publisher']
                and all(r['results'][m] in (T,F,U,None) for m in 'DC'), 'Invalid case')
        data.append(dict(**r,before=o['before'],point=o['point']))
    return {group:{m:endpoints(data,m,group) for m in 'DC'} for group in GROUPS}


def run(build=False):
    out = compute()
    if build:
        put(FILE,out)
    require(read(FILE)==out,'Rates changed')
    return sha(FILE)


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode', choices=['build','public'])
    print(run(p.parse_args().mode=='build'))
