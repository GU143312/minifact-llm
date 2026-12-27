"""The answer key is read here only after both prediction and reading checks."""
import argparse

from direct_study.boundary import stamp
from direct_study.common import digest,object_sha,read,require,sha
from qa_study.base import DATA,DEV,HERE
from qa_study.data import validate
from qa_study.develop import selected_head
from qa_study.outcomes import report
from qa_study.review import LOCK,freeze
from qa_study.trial import commit,packets,sealed


def anonymize(rows,keys,stored,notes):
    valid = validate(rows,keys,list(notes))
    require(valid['main']=={'SUPPORTED':67,'REFUTED':67} and
            [r['id'] for r in rows]==[r['id'] for r in stored],'Unexpected panel or id order')
    labels = {k['id']:k for k in keys}
    results = []
    sources,speakers = {},{}
    for r,pred in zip(rows,stored):
        sid = r['id']
        k = labels[sid]
        note = notes.get(sid)
        short = dict(relation=note['relation'],cue=note['cue']) if note else None
        person = ' '.join((r['context'].get('speaker') or '').casefold().split())
        sp = speakers.setdefault(person,len(speakers)) if person else None
        urls = [sources.setdefault(v,len(sources)) for v in k['urls']]
        row = dict(case=digest('second/public/'+sid)[:16],panel=k['panel'],truth=k['verdict'],
                   split=k['split'],speaker=sp,sources=urls,evidence_n=len(r['evidence']),reading=short)
        results.append(dict(**row,**{j:v for j,v in pred.items() if j!='id'}))
    return results


def link():
    prediction = sealed()
    audit,notes = freeze()
    require(read(LOCK)['predictions']==prediction and commit()==prediction,'Prior review or run drift')
    _,rows = packets()
    keys = read(DATA/'key.json')
    require(object_sha(keys)==read(DATA/'manifest.json')['key'],'Wrong answer key')
    items = anonymize(rows,keys,read(HERE/'predictions.json'),notes)
    return dict(predictions=prediction,reading=audit,ledger=object_sha(items)),items


def result(create=False):
    path = HERE/'results.json'
    if not create:
        require(path.is_file(),'First seal the results')
    meta,records = link()
    name = selected_head()['winner']
    data = report(records,name)
    value = dict(**meta,selection=sha(DEV/'choice.json'),method=name,primary='C_vs_D',scores=data,
                 human_review=False,replace_default=False)
    lock = stamp(path,value,create)
    require(read(LOCK)['utc']<=read(path)['utc'],'Review should predate scoring')
    print('Results',lock)
    for panel in ('main','extra','all_negative'):
        for key,v in data[panel].items():
            print(panel,key,[v['after'].get(k) for k in ('n','correct','strict','missed','fp','abstain')],
                  [k for k,ok in v.get('checks',{}).items() if not ok])
    return records,read(path)


if __name__=='__main__':
    args = argparse.ArgumentParser()
    args.add_argument('mode',choices=('open','replay'))
    result(args.parse_args().mode=='open')
