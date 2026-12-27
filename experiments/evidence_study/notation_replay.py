"""Post-hoc citation regression. Do not rewrite the scores for either cohort."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.common import T,F,U,read,require,put,sha
from evidence_study.base import PUBLIC
from evidence_study.notation import locate,check

FILE = PUBLIC/'notation_metrics.json'
NEWS = ('history','news','extra')
PAIRS = ('year','number','context','missing')
SIZES = {'news':1794,'development':200,'first':1112,'second':1342}


def groups():
    for prefix,count in [('revision',3106),('caution',1342)]:
        seen = set()
        for r in read(PUBLIC/(prefix+'_cases.json')):
            require(r['case'] not in seen and r['panel'] in (*PAIRS,*NEWS,'development'), 'Bad reference')
            seen.add(r['case'])
            if prefix=='caution':
                require(r['panel'] in PAIRS,'Unknown second group')
                group = 'second'
            else:
                group = ('news' if r['panel'] in NEWS else
                         'development' if r['panel']=='development' else 'first')
            yield group,r
        require(len(seen)==count,'Missing references')


def verify_examples():
    values = [check(row) for row in read(PUBLIC/'notation_examples.json')]
    require([r.get('decimal') for r in values[:4]]==['18.75','18750.00','18750.00','1/4'],
            'Explicit punctuation examples changed')
    require([(v['prior'],v['veto'],bool(v['fragments'])) for v in values[4:]]==
            [(True,False,True),(True,False,True),(False,False,False),(True,True,False)],
            'Unexpected fragment decision')


def local():
    from evidence_study import revision_run as first, caution_run as second
    packets = {}
    for group,mod,tag in [('first',first,'public'),('second',second,'anonymous')]:
        entries = read(mod.DIR/'inputs.json')
        trace = read(mod.DIR/'checks.json')
        spec = read(mod.DIR/'input.lock.json')['spec']
        require(sha(mod.DIR/'checks.json')==spec['checks'],'Detached comparison traces')
        for doc in entries:
            key = mod.data.rank(tag,doc['id'])[:18]
            packets[group,key] = (doc,trace[doc['id']])
    older = read(first.DIR/'old_checks.json')
    require(sha(first.DIR/'old_checks.json')==read(first.DIR/'score.lock.json')['prior'],
            'Detached older comparison traces')
    for doc,r in first.historical():
        group = 'development' if r['panel']=='development' else 'news'
        packets[group,r['case']] = (doc,older[r['case']])
    notes = []
    for group,r in groups():
        doc,prior = packets.pop((group,r['case']))
        v = [e['answer'] for e in doc['evidence']]
        # Regenerate the character positions from the local text; never use the
        # partner version, any model decision or the label to find a boundary.
        current = (second.caution.inspect(doc['text'],v) if group=='second' else first.record(doc))
        require(current==prior and prior['veto']==r['veto'],'Prior trace mismatch')
        hits = locate(doc['text'],v,prior['checks'])
        if hits:
            notes.append(dict(group=group,case=r['case'],hits=hits))
    require(not packets,'Unlinked inputs')
    return notes


def build(notes):
    verify_examples()
    active = {}
    for item in notes:
        key = (item['group'],item['case'])
        require(key not in active and item['hits'] and set(item)=={'group','case','hits'},'Invalid boundary record')
        for hit in item['hits']:
            require(set(hit)=={'field','segment','used','number'} and hit['field'] in ('claim','evidence') and
                    type(hit['segment']) is int and hit['segment']>0,'Bad field')
            a,b = hit['used']
            c,d = hit['number']
            require(all(type(k) is int and k>=0 for k in (a,b,c,d)) and
                    max(a,c)<min(b,d) and (a>c or b<d),'Expected overlapping, incomplete positions')
        active[key] = True
    rows = {g:[] for g in SIZES}
    for group,record in groups():
        flag = active.pop((group,record['case']),False)
        rows[group].append((record,flag))
    require(not active and {k:len(v) for k,v in rows.items()}==SIZES,'Wrong roster')
    stats = {}
    for group,items in rows.items():
        flags = [r for r,x in items if x]
        def by_model(model,condition):
            changed = [r for r in flags if r[condition] and r[model]==T]
            y = Counter(r['truth'] for r in changed)
            return dict(restore_true=y[T],miss_again=y[F],not_enough=y[U])
        methods = [('K','original'),('J','veto')] if group=='second' else [('K','veto')]
        stats[group] = dict(n=len(items),fragments=len(flags),methods={
            m:dict(proposals=sum(r[k] for r,x in items),held=sum(r[k] for r in flags),
                   C=by_model('C',k),D=by_model('D',k)) for m,k in methods})
    return dict(posthoc=True,records=notes,summary=stats)


def run(mode):
    notes = read(FILE)['records'] if mode=='public' else local()
    expected = build(notes)
    if mode=='build':
        put(FILE,expected)
    require(read(FILE)==expected,'Different fragment or outcome counts')
    return sha(FILE)


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['build','verify','public'])
    print(run(p.parse_args().mode))
