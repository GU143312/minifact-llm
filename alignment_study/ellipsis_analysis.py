"""Reproduce the old publication check and the frozen grammar extension on earlier months."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import stamp
from . import bulletin, bulletin_audit, bulletin_plan, bulletin_reader, bulletin_source
from . import earlier_plan as plan, earlier_source, ellipsis, check_claim
from .shared import OUT, T, F, U, inputs, key, check, require, read, order, object_sha

DECISIONS = OUT/'decisions/ellipsis.json'
SUMMARY = OUT/'metrics/ellipsis.json'
VIEWS = ('original','changed','incomplete','changed_gap','equivalent')


def changed(doc, edits, prediction):
    spans = [p for step in prediction['checks'] if step['ok'] is False for p in step['positions']]
    for a,b in spans:
        require(0<=a<b<=len(doc['text']), 'Position outside text')
    return all(all(any(a<=i<b for a,b in spans) for i in range(*edit['revised'])) for edit in edits)


def evaluate(info, docs, release):
    result = {k: info[k] for k in ('id','topic','edit','release')}
    predictions = {}
    trace = {}
    for phase in VIEWS:
        if phase not in docs:
            continue
        doc = docs[phase]
        first = bulletin_reader.evaluate(doc)
        final = ellipsis.evaluate(doc)
        require(not first['parsed'] or first==final, 'A prior parse was silently changed')
        if phase=='changed':
            trace = dict(B=changed(doc,info['positions'],first),
                         expanded=changed(doc,info['positions'],final))
        predictions[phase] = dict(B=first['B'],expanded=final['B'])
        if phase not in ('incomplete','changed_gap'):
            answer = check_claim.check(doc['text'],release,expanded=True)
            require(answer['verdict']==final['B'] and answer['reason']!='not_available'
                    and len(answer['checks'])==len(final['checks']), 'Proof entry does not match')
            for proof, calc in zip(answer['checks'],final['checks'],strict=True):
                require(proof['positions']==check_claim.quote(doc['text'],calc['positions']) and
                        proof['ok']==calc['ok'] and proof['expected']==calc['expected']
                        and proof['actual']==calc['actual'] and
                        all(v['address'] for v in proof['records']), 'Incomplete trace')
    return dict(**result, **predictions, trace=trace)


def replay():
    original = {r['id']:r for r in read(OUT/'decisions/bulletin_test.json')}
    published = {m['key']:m['published'] for m in bulletin_plan.catalog()}
    packets = {d['id']:d for d in inputs('bulletin_test')}
    for r in key('bulletin_test')['rows']:
        docs = {v:packets[r[v]] for v in VIEWS if v in r}
        result = evaluate(r,docs,published[r['release']])
        require(all(result[v]['B']==original[r['id']][v]['B'] for v in docs), 'Old decision drift')
        yield result


def scenarios():
    for meta, texts, table in earlier_source.load():
        if meta['development']:
            continue
        t = meta['reference']
        full = bulletin_source.show(table,t,range(6))
        for j,x in enumerate(texts):
            edit, (y, spans) = bulletin.revision(x,table,t,j)
            rec = dict(id=order('release_pair',t,j)[:16],topic=bulletin_source.TOPICS[j],
                       release=meta['key'],positions=spans, edit=edit)
            bulletin_audit.proof(rec,x,y,t,j,table)
            require(not earlier_source.match(y,t,j,table), 'Changed claim would still match')
            partial = bulletin_source.show(table,t,(1,3) if j in bulletin_source.RATES else (0,2,4,5))
            def doc(text, items):
                return dict(text=text, evidence=[dict(answer=r) for r in items])
            docs = dict(original=doc(x,full),changed=doc(y,full),incomplete=doc(x,partial),changed_gap=doc(y,partial))
            if j in bulletin_source.COUNTS:
                z, boundaries = bulletin.equivalent(x)
                bulletin_audit.edit_trace(x,z,boundaries)
                require(bulletin_audit.volumes(x)==bulletin_audit.volumes(z), 'Changed magnitude')
                docs['equivalent'] = doc(z,full)
                rec['conversion'] = boundaries
            yield rec,docs,meta['published']


def historical():
    for rec,docs,published in scenarios():
        yield evaluate(rec,docs,published)


def summary(rows):
    def report(data):
        results = {}
        for m in ('B','expanded'):
            a = Counter(r['original'][m] for r in data)
            b = Counter(r['changed'][m] for r in data)
            def pair(r):
                return r['original'][m]==T and r['changed'][m]==F
            def stop(r):
                return r['incomplete'][m]==r['changed_gap'][m]==U
            results[m] = dict(correct=a[T]+b[F], strict=b[T], missed=len(data)-b[F], fp=a[F],
                              support=a[T], refute=b[F], unresolved=a[U]+b[U],
                              both=sum(map(pair,data)), gap=sum(map(stop,data)),
                              all_four=sum(pair(r) and stop(r) for r in data),
                              located=sum(r['trace'][m] for r in data),
                              conversions=sum(r['equivalent'][m]==T for r in data if 'equivalent' in r))
        return dict(pairs=len(data), **results)
    views = [r[v] for r in rows for v in VIEWS if v in r]
    require(all(set(view)=={'B','expanded'} and set(view.values())<={T,F,U} and
                (view['B']==U or view['expanded']==view['B']) for view in views),
            'Invalid or overwritten classification')
    for r in rows:
        require(all(not r['trace'][m] or r['changed'][m]==F for m in ('B','expanded')),
                'Location counted on an unresolved example')
    return dict(inputs=len(views),copies=sum('equivalent' in r for r in rows),
                months=len({r['release'] for r in rows}), main=report(rows),
                new_answers=report([r for r in rows if any(r[v]['B']!=r[v]['expanded']
                                  for v in ('original','changed'))]),
                by_edit={e:report([r for r in rows if r['edit']==e]) for e in sorted({r['edit'] for r in rows})})


def verify(create=False):
    data = read(DECISIONS)
    source = read(earlier_source.INDEX)
    require(object_sha(source['source'])==earlier_source.CHAIN and source['frozen']<source['completed'],
            'Unregistered or changed set of earlier reports')
    releases = {r['key'] for r in source['source'] if not r['development']}
    previous = {r['id']:r for r in read(OUT/'decisions/bulletin_test.json')}
    require(set(data)=={'replay','archive'} and len(data['replay'])==275 and len(data['archive'])==55
            and {r['id'] for r in data['replay']}==previous.keys() and
            len({r['id'] for v in data.values() for r in v})==330 and
            {(r['release'],r['topic']) for r in data['archive']}==
            {(k,q) for k in releases for q in bulletin_source.TOPICS}, 'Incomplete publication test')
    for r in data['replay']:
        require(all(previous[r['id']][v]['B']==r[v]['B'] for v in VIEWS if v in r),'Changed original')
    stats = {k:summary(d) for k,d in data.items()}
    require((stats['replay']['inputs'],stats['archive']['inputs'])==(1150,230),'Input count drift')
    return check(SUMMARY,stats,create)


def publish(create=False):
    plan_hash = plan.freeze()
    rows = dict(replay=list(replay()),archive=list(historical()))
    digest = check(DECISIONS,rows,create)
    done = plan.WORK/'complete.json'
    stamp(done,dict(plan=plan_hash,decisions=digest),create)
    check(earlier_source.INDEX,dict(source=plan.catalog(),frozen=read(plan.LOCK)['utc'],
                                     completed=read(done)['utc']),create)
    return digest,verify(create)


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(publish(cli.parse_args().create))
