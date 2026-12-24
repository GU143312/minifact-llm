"""Complete the D side of an already scoring-fixed diagnostic. Never overwrite the C readings."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,T,F,U,object_sha,read,require,sha
from evidence_study import audit
from evidence_study.annual_trial import same
from evidence_study.base import HERE,PUBLIC

DIR=HERE/'default_read'
PLAN='docs/EVIDENCE_DEFAULT.md'
INPUT=[PUBLIC/(name+'_cases.json') for name in ('diagnostic','news','reading')]
OUT=PUBLIC/'default_cases.json'
METRIC=PUBLIC/'default_metrics.json'
GROUPS=dict(rejected=(T,F),undecided=(T,U),approved=(F,T))


def order(rows):
    missed=[r for r in rows if r['relation'] is None and (r['truth'],r['D']) in GROUPS.values()]
    require(Counter((r['truth'],r['D']) for r in missed)=={(T,F):46,(T,U):49,(F,T):36},'Changed D subset')
    return {f'Z{i:03d}':r['case'] for i,r in enumerate(sorted(missed,key=lambda r:
            object_sha(['additional-reading',r['case']])),1)}


def ready(create=False):
    require(sha(ROOT/PLAN)=='f47ab11f31b9fe471bc6574be45d37de21a361f986462992cef49fb062ca23e3',
            'Second reading plan drift')
    first=audit.complete()
    docs,rows=audit.population()
    sources={r['case']:docs[r['id']] for r in rows}
    key=order(read(INPUT[0]))
    packets=[audit.project(sources[sid],k) for k,sid in key.items()]
    return stamp(DIR/'plan.json',dict(files=bind([*audit.FILES,PLAN,'evidence_study/default_review.py']),
        original=first,parents=[sha(p) for p in INPUT],n=len(key),
        key=same(DIR/'map.private.json',key,create),docs=same(DIR/'reading.private.json',packets,create)),create)


def packets():
    p=DIR/'reading.private.json'
    require(sha(p)==read(DIR/'plan.json')['docs'],'Mismatched materials')
    return read(p)


def parse(lines,items):
    require(len(lines)==len(items) and items,'Wrong number of answers')
    values={}
    for line,item in zip(lines,items,strict=True):
        tag,y,t,refs,note=line.split('\t')
        if y==t==refs=='-':
            require(item['id']==tag and len(note)>5,'Unexplained gap')
            values[tag]=dict(relation=None,focus=None,evidence=[],reason=note)
        else:
            values.update(audit.parse([line],[item]))
    return values


def store(start,body):
    require(not (DIR/'notes.lock.json').exists(),'Already signed')
    lines=[f'Z{start+i:03d}\t'+x.replace('|','\t') for i,x in enumerate(body.strip().splitlines())]
    folder=DIR/'notes'
    folder.mkdir(exist_ok=True)
    n=sum(len(f.read_text(encoding='utf8').splitlines()) for f in folder.glob('Z*.tsv'))
    require(n+1==start and n+len(lines)<=131,'Write in order only')
    parse(lines,packets()[n:n+len(lines)])
    with (folder/f'Z{start:03d}.tsv').open('xb') as fh:
        fh.write(('\n'.join(lines)+'\n').encode('utf8'))
    print('Stored',len(lines),lines[-1][:4])


def seal(create=False):
    plan=ready()
    data=b''.join(f.read_bytes() for f in sorted((DIR/'notes').glob('Z*.tsv')))
    values=parse(data.decode('utf8').splitlines(),packets())
    return stamp(DIR/'notes.lock.json',dict(n=len(values),plan=plan,humans=0,
           notes=same(DIR/'answers.private.json',values,create)),create)


def export():
    key=read(DIR/'map.private.json')
    answers=read(DIR/'answers.private.json')
    return [dict(case=sid,**{k:answers[code][k] for k in ('relation','focus')}) for code,sid in key.items()]


def topics(rows):
    def tally(sub):
        v=Counter(a or 'skipped' for a,_ in sub)
        return dict(n=len(sub),**{k:v[k] for k in (*audit.LABELS,'skipped')})
    return dict(all=tally(rows),quantities=tally([(a,b) for a,b in rows if b and b in 'NUY']),
                focus={k:tally([(a,b) for a,b in rows if b==k]) for k in audit.TAGS})


def report(frame,notes):
    out={}
    for m,other in [('C','D'),('D','C')]:
        groups={}
        for name,(y,p) in GROUPS.items():
            matched=[(key,r[other]) for key,r in frame.items() if r['truth']==y and r[m]==p]
            require(all(key in notes for key,_ in matched),'Missing assessment')
            groups[name]=dict(summary=topics([notes[key] for key,_ in matched]),
                by_other={label:topics([notes[key] for key,v in matched if v==k]) for label,k in
                          [('T',T),('F',F),('U',U)]})
        out[m]=groups
    return out


def summary(added,old,news,readings):
    require(len(added)==131 and [r['case'] for r in added]==list(order(old).values()),'Missing extra cases')
    existing={r['case']:(r['relation'],r['focus']) for r in old if r['relation']}
    require(len(existing)==366,'C sample changed')
    for r in added:
        a,b=r['relation'],r['focus']
        require(set(r)=={'case','relation','focus'} and r['case'] not in existing and
                (a is b is None or (a in set(audit.LABELS) and b in set(audit.TAGS))),'Rating drift')
        existing[r['case']]=(a,b)
    older={r['case']:r for r in old}
    recent={r['case']:dict(truth=r['truth'],D=r['results']['D'],C=r['results']['C']) for r in news if r['panel']=='main'}
    notes={r['case']:(r['before'],r['point']) for r in readings}
    require(len(older)==1094 and len(existing)==497 and len(recent)==400 and set(notes)==set(recent),'Wrong frame')
    return dict(history=report(older,existing),main=report(recent,notes),
                added=len(added),human=0,seen_earlier=sum(older[r['case']]['earlier'] for r in added))


def run(mode):
    if mode!='public':
        notes=seal()
        same(OUT,export(),mode=='release')
    metrics=same(METRIC,summary(read(OUT),*[read(p) for p in INPUT]),mode=='release')
    if mode=='public':
        return metrics
    return stamp(DIR/'score.lock.json',dict(notes=notes,public=sha(OUT),metrics=metrics),mode=='release')


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=['ready','seal','release','verify','public'])
    mode=cli.parse_args().mode
    print({'ready':ready,'seal':seal}[mode](True) if mode in ('ready','seal') else run(mode))
