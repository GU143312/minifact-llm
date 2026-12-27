"""Post hoc attribution of a correct rejection to the triggering segment, not just the verdict."""
from argparse import ArgumentParser
from collections import Counter

from .focus import ORIGINS, PHASE
from .shared import OUT, T, F, key, inputs, check, read, require
from .stats import intersection

REPORT = OUT/'reading.json'


def lines_cover(body, bounds, visible):
    """Require every nonblank character of every indicated sentence in a single forward pass."""
    return all(all(not c.strip() or any(a<=i<b for a,b in visible) for i,c in enumerate(body[l:h],l))
               for l,h in bounds)


def required():
    from .focus import audited
    from .segments import split
    from .outcomes import clean_id
    by = {}
    for x,note,_ in audited():
        if len(note)!=7:
            continue
        by[clean_id(x['parent'])]=(x['sentences'],note[4])
    material = {r['id']:r for r in inputs(PHASE)}
    def locate(parent, doc):
        ref = ' '.join(e['answer'] for e in doc['evidence'])
        lines = list(split(ref))
        sents,ids=by[parent]
        require([ref[a:b] for a,b in lines]==sents,'Source offsets changed')
        return ref, [lines[j-1] for j in ids]
    return by,material,locate


def get_facts():
    from .outcomes import clean_id
    from .observe import verify
    from .segments import load
    from .select import peak,choices
    registered,materials,locate=required()
    selected=choices()
    threshold=next(p['conflict'] for p in selected['selected'] if p['model']==selected['main'])
    result={}
    for name in ORIGINS:
        docs={x['id']:x for x in inputs(name)}
        pieces={x['id']:x['parts'] for x in load(name)}
        estimates={x['id']:x['predictions'] for x in verify(name,selected['main'])}
        rows=[]
        for r in key(name)['rows']:
            sid=r['doc']
            preds=estimates[sid]
            segments=pieces[sid]
            spans=[[s['lo'],s['hi']] for s in r['spans'] if s['kind']==F]
            require(len(segments)==len(preds) and all([s['lo'],s['hi']]==p['interval']
                    for s,p in zip(segments,preds)), 'Mismatched forward pass')
            row=dict(id=clean_id(r['id']), parts=len(preds),
                     marked=[i for i,p in enumerate(preds) if any(intersection(p['interval'],s) for s in spans)],
                     fired=[i for i,p in enumerate(preds) if peak(p,0)>=threshold],
                     top=max(range(len(preds)),key=lambda i:peak(preds[i],0)))
            if row['id'] in registered:
                text,wanted=locate(row['id'],docs[sid])
                row['covered']=[i for i in row['marked'] if lines_cover(text,wanted,segments[i]['references'])]
            rows.append(row)
        result[name]=rows
    pieces={x['id']:x['parts'] for x in load(PHASE)}
    short=[]
    for r in key(PHASE)['rows']:
        doc=r['cases']['full']
        text,wanted=locate(clean_id(r['parent']),materials[doc])
        require(len(pieces[doc])==1, 'A short minimal pair should be a single part')
        short.append(dict(id=r['id'],truth=r['truth'],parent=clean_id(r['parent']),
                          exposed=lines_cover(text,wanted,pieces[doc][0]['references']),
                          retrieved=r['included']))
    result[PHASE]=short
    return result


def describe(records,truth):
    counts=Counter()
    cells=Counter()
    by_length=Counter()
    for r in records:
        n=r['parts']
        fired=set(r['fired'])
        marked=set(r['marked'])
        covered=set(r.get('covered',[]))
        peak=r['top']
        doc=truth[r['id']]
        decision=doc['main']['local']
        require(n==doc['parts'] and (decision==F)==bool(fired) and bool(marked)==(doc['truth']==F)
                and (not fired or peak in fired) and (fired|marked|{peak})<=set(range(n))
                and covered<=marked, 'Mismatch between marked pieces, decisions and triggers')
        if doc['truth']==F:
            counts['conflict']+=1
            counts['caught']+=int(bool(fired))
            counts['top_hit']+=int(peak in marked and bool(fired))
            counts['other_hit']+=int(peak not in marked and bool(fired&marked))
            counts['elsewhere_only']+=int(bool(fired) and not fired&marked)
            if 'covered' in r:
                state='covered' if covered else 'not_covered'
                cells[state,'n']+=1
                cells[state,'caught']+=int(bool(fired))
                cells[state,'at_error']+=int(bool(marked&fired))
                cells[state,'same_pass']+=int(bool(covered&fired))
        if doc['truth']==T:
            counts['supported']+=1
            counts['alarms']+=int(bool(fired))
            counts['single_trigger']+=int(len(fired)==1)
            counts['triggers']+=len(fired)
            bucket='1-3' if n<=3 else '4-6' if n<=6 else '7+'
            by_length[bucket,'n']+=1
            by_length[bucket,'alarm']+=int(bool(fired))
    require(counts['caught']==sum(counts[k] for k in ('top_hit','other_hit','elsewhere_only')),
            'Conflicts counted twice')
    return dict(summary=dict(counts),
                lengths={k:{m:by_length[k,m] for m in ['n','alarm']} for k in ('1-3','4-6','7+')},
                focus={k:{m:cells[k,m] for m in ['n','caught','at_error','same_pass']}
                       for k in ('covered','not_covered')})


def calculate(records):
    out={}
    parents=set()
    for name in ORIGINS:
        truth={x['id']:x for x in read(OUT/'decisions'/(name+'.json'))}
        require(len(records[name])==len(truth) and {x['id'] for x in records[name]}==set(truth),
                'Wrong attribution cohorts')
        out[name]=describe(records[name],truth)
        parents.update(x['id'] for x in records[name] if 'covered' in x)
        reference=read(OUT/'metrics'/(name+'.json'))['positions']['local']['F']
        require(out[name]['summary']['top_hit']==reference['segment'],'Highest-risk segment mismatch')
    require(Counter((r['parent'],r['truth']) for r in records[PHASE])==
            Counter((p,y) for p in parents for y in (T,F)) and len(parents)==48,'Wrong pairing')
    out[PHASE]={y:{k:sum(r[k] for r in records[PHASE] if r['truth']==y)
                  for k in ('exposed','retrieved')} for y in [T,F]}
    return out


def verify():
    data=read(REPORT)
    require(calculate(data['rows'])==data['counts'],'Attribution replay failed')


def publish(create=False):
    rows=get_facts()
    return check(REPORT,dict(rows=rows, counts=calculate(rows)),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(publish(cli.parse_args().create))
