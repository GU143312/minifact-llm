"""All panels score together after the unified prediction lock and prior reading lock."""
import argparse

from direct_study.boundary import stamp
from direct_study.common import digest,object_sha,put,read,require,sha
from transfer_study.base import HERE
from transfer_study.develop import winner
from transfer_study.outcomes import report
from transfer_study.panels import DIR,valid
from transfer_study.review import AGENT,freeze
from transfer_study.trial import RUN,commit,packets,sealed


def deidentify(rows,keys,stored,notes):
    valid(rows,keys)
    order = [r['id'] for r in rows]
    require(order==[p['id'] for p in stored] and set(notes)<=set(order),'Prediction/key order mismatch')
    by = {k['id']:k for k in keys}
    speakers = {}
    output = []
    for row,pred in zip(rows,stored):
        sid = row['id']
        key = by[sid]
        sp = None
        if key['panel'] in ('time','risk'):
            ref = ' '.join(row['context'].get('speaker','').casefold().split())
            sp = speakers.setdefault(ref,len(speakers))
        note = notes.get(sid)
        audit = {k:note[k] for k in ('relation','cue')} if note else None
        require(set(pred)=={'id','D','C','S','c_score','s_score','directional','D_label_lp','deferred','costs'},
                'Unexpected prediction export')
        value = dict(case=digest('transfer/public/'+sid)[:16],panel=key['panel'],truth=key['verdict'],
                     event=digest('transfer/unit/'+key['event'])[:16],year=key.get('year'),speaker=sp,
                     medium=key.get('medium'),kind=key.get('kind','news'),reading=audit)
        output.append(dict(**value,**{k:v for k,v in pred.items() if k!='id'}))
    return output


def link():
    prior = sealed()
    seal,notes = freeze()
    require(read(AGENT)['predictions']==prior and commit()==prior,'Final measurements changed')
    _,inputs = packets()
    meta = read(DIR/'manifest.json')
    keys = read(DIR/'key.json')
    require(meta['key']==object_sha(keys),'Altered answer key')
    ledger = deidentify(inputs,keys,read(RUN/'predictions.json'),notes)
    return dict(predictions=prior,reading=seal,ledger=object_sha(ledger)),ledger


def result(create=False):
    if not create:
        require((RUN/'results.json').is_file(),'Initial scoring required')
    frozen,ledger = link()
    method = winner()
    metrics = report(ledger,method)
    document = dict(**frozen,method=method['winner'],selection=sha(HERE/'winner.json'),
                    scores=metrics,human_review=False,replace_default=False)
    record = stamp(RUN/'results.json',document,create)
    require(read(AGENT)['utc']<=read(RUN/'results.json')['utc'],'Review after scoring')
    print('Results lock',record)
    for k in ('time','risk'):
        for name,p in metrics[k].items():
            print(k,name,[p['after'].get(j) for j in ('n','correct','strict','missed','fp','abstain')],
                  'checks',[key for key,v in p.get('checks',{}).items() if not v])
    for k in ('reversal','absence'):
        print(k,{m:v['both'] for m,v in metrics[k]['methods'].items()})
    return ledger,read(RUN/'results.json')


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('open','replay'))
    result(p.parse_args().mode=='open')
