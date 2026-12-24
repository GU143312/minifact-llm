"""Explain abstentions after evaluation. Read-only, no model, never retry a rejected statement."""
from collections import Counter
import json

from .shared import T, F, U, OUT, inputs, key, require, read


def residue(text, names):
    """Reconstruct the final vocabulary check for statements using the registered grammar."""
    from . import coverage as c
    rx,_ = c.gazetteer(tuple(sorted(names.items())))
    base = c.simple(rx.sub(' @ ', c.simple(text).removesuffix('.')).replace(" @ 's"," @ "))
    for pattern in (c.ANNUAL,c.SCALE,c.EVENT,c.TREND,c.VALUE):
        base = pattern.sub(' ',base)
    tokens = base.replace(',',' ').replace('@',' ').split()
    return tuple(dict.fromkeys(w for w in tokens if w not in c.WORDS))


def diagnose():
    from .catalog import catalog
    from .coverage import inspect
    names = catalog().names
    docs = {d['id']:d['text'] for d in inputs('coverage_test')}
    results = {z['id']:z for z in read(OUT/'decisions/coverage.json')['fresh']}
    rejected = Counter()
    pairs = Counter()
    for r in key('coverage_test')['rows']:
        z = results[r['id']]
        text = docs[r['cases']['equal']]
        proposed = inspect(text,names) or 'X'
        require(proposed==z['choice']['rules']==z['choice']['both'], 'Rule and hybrid fields differ')
        for mode in r['cases']:
            v = z['main' if mode=='equal' else 'gap']
            require(v['rules']==v['both'],'Rule and hybrid disagree')
            pairs['all'] += 1
        if z['truth'] in (T,F):
            words = residue(text,names)
            require(bool(words)==(proposed=='X')==(z['main']['both']==U), 'Unexpected failure path')
            if words:
                rejected[z['family'],z['style'],' '.join(words)] += 1
            if z['family']=='rewrite' and z['truth']==F:
                before, after = z['main']['split'],z['main']['both']
                pairs['lost'] += before==F and after!=F
                pairs['recovered'] += before!=F and after==F
    require(pairs['all']==672 and sum(rejected.values())==56, 'Different follow-up cohort')
    return dict(pairs=pairs,unknowns=[dict(family=f,style=s,words=w,n=n)
                                       for (f,s,w),n in sorted(rejected.items())])


if __name__=='__main__':
    print(json.dumps(diagnose(),ensure_ascii=False,indent=2))
