"""One follow-up development check, isolated from all three formal studies' test outcomes."""
from argparse import ArgumentParser
from datetime import datetime

from accuracy_study.design import counts,eligible
from direct_study.boundary import bind,stamp
from direct_study.common import F,T,read,require,sha
from qa_study.base import REPORT
from qa_study.rules import dev_metrics,prediction

OLD = REPORT/'development_scores.json'
LOCK = REPORT/'fallback_plan.json'
RESULTS = REPORT/'fallback.json'
SOURCES = ['docs/QA_FALLBACK.md','qa_study/fallback.py','qa_study/rules.py','direct_study/learner.py',
           'accuracy_study/design.py','tests/test_qa_fallback.py']


def registration(create=False):
    return stamp(LOCK,dict(sources=bind(SOURCES),development=sha(OLD),
                            new_test=False,update_model=False,scope=['oof','dev']),create)


def middle(z):
    return -.05<z<=.20


def measure(rows):
    y = [r['truth'] for r in rows]
    d = [r['D'] for r in rows]
    z = {k:[r[k] for r in rows] for k in ('C','W')}
    c,w = [prediction(k,z,d) for k in ('C','W')]
    choices = [middle(r['C']) for r in rows]
    added = [b if m else a for a,b,m in zip(c,w,choices)]
    require(all((not m and a==p) or (m and a==v and p==b)
                for m,a,b,v,p in zip(choices,c,w,d,added)),'Override outside C fallback')
    first,last = counts(y,c),counts(y,added)
    changes = {}
    for k,f in (('correct',lambda t,v:t==v),('strict',lambda t,v:t==F and v==T),
                ('missed',lambda t,v:t==F and v!=F),('fp',lambda t,v:t==T and v==F)):
        old = {i for i,(t,a) in enumerate(zip(y,c)) if f(t,a)}
        new = {i for i,(t,a) in enumerate(zip(y,added)) if f(t,a)}
        changes[k] = dict(added=len(new-old),removed=len(old-new))
        require((len(old),len(new))==(first[k],last[k]),'Count difference')
    return dict(n=len(rows),direct=counts(y,d),C=first,W=counts(y,w),trial=last,
                routed=sum(choices),still_direct=sum(m and middle(r['W']) for m,r in zip(choices,rows)),
                changed=sum(a!=b for a,b in zip(c,added)),changes=changes,
                before_correct_on_routed=sum(t==a and flag for t,a,flag in zip(y,c,choices)),
                after_correct_on_routed=sum(t==b and flag for t,b,flag in zip(y,added,choices)),
                improved=eligible(first,last) and not changes['strict']['added'])


def check(write=False):
    lock = registration()
    old = read(OLD)
    known = dev_metrics(old)
    groups = {g:measure([r for r in old if r['stage']==g]) for g in ('oof','dev')}
    require(all(v[k]==known[g][k] for g,v in groups.items() for k in ('C','W')),'Old results changed')
    stamp(RESULTS,dict(plan=lock,stages=groups,advance=all(g['improved'] for g in groups.values()),
                       independent=False),write)
    require(datetime.fromisoformat(read(LOCK)['utc'])<=datetime.fromisoformat(read(RESULTS)['utc']),
            'Unexpected development chronology')
    return groups


if __name__=='__main__':
    arg = ArgumentParser()
    arg.add_argument('mode',choices=('register','calculate','replay'))
    mode = arg.parse_args().mode
    if mode=='register':
        print(registration(True))
    else:
        for g,item in check(mode=='calculate').items():
            print(g,item['C']['correct'],item['trial']['correct'],item['changes'],item['improved'])
