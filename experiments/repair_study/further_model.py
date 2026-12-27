"""Scoped measurement of W in its own journals. No change to any primary model or files."""
from argparse import ArgumentParser
from contextlib import contextmanager,nullcontext
from record_study import reader,inputs
from . import further as f,large,merge
from .shared import need,sha,keyed,read,stamp,locked,code,GROUPS

SCALES=('four','nine')
AREA=f.HOME/'measure'
FILES=('further_model.py','further.py','merge.py','large.py','paged.py','preflight.py',
       'record_study/inputs.py','record_study/reader.py')


@contextmanager
def additional(scale):
    """Redirect the storage paths in this process only, restoring each after an error."""
    need(scale in SCALES,'Unknown scale')
    if scale=='four':
        pairs=((reader,'panel',f.panel),(reader,'OUTPUT',AREA))
    else:
        # large.design uses the unmodified 4B development panel and prompt for admission.
        # Its own group() enters merge.questions() only when measuring study prompts.
        pairs=((inputs,'panel',f.panel),(large,'DIAGNOSTICS',(f.NAME,)),(large,'AREA',AREA/'big'))
    restore=[(m,k,getattr(m,k)) for m,k,_ in pairs]
    need((AREA/'big').resolve()!=large.AREA.resolve(),'Original storage would be reused')
    try:
        for m,k,val in pairs:
            setattr(m,k,val)
        with (merge.questions() if scale=='four' else nullcontext()):
            yield
    finally:
        for m,k,val in restore:
            setattr(m,k,val)


def folder(scale):
    need(scale in SCALES,'Unknown scale')
    return AREA/f.NAME/'newer' if scale=='four' else AREA/'big'/f.NAME


def design(scale,make):
    payload,ref=f.panel()
    records=folder(scale)
    spec=dict(code=code(*FILES),source=ref,design=sha(f.RULES),n=len(payload),size=scale,
              prompts=merge.PROMPTS,check='exact-bridge-24')
    return stamp(records/'setup.json',spec,make)


def measured(scale):
    design(scale,False)
    with additional(scale):
        if scale=='four':
            return reader.collect(f.NAME)
        return large.collect(f.NAME)


def require_bridge(results,old,records,group):
    ids=[v['J'] for v in records.values() if v['group']==group and v['control']]
    need(len(set(ids))==len(ids)==12 and all(results[i]==old[i] for i in ids),
         'Question, features or logits changed on corresponding J')
    return len(ids)


def complete(scale,make):
    spec=design(scale,False)
    results,sig=measured(scale)
    docs,records,_=f.lookup()
    need(results.keys()==docs.keys() and tuple(large.order()[0])==reader.MODES,'Unmatched readers')
    bridge={}
    count=0
    for g in GROUPS:
        load=merge.measure if scale=='four' else large.collect
        original,bridge[g]=load('both_'+g)
        count+=require_bridge(results,original,records,g)
    refs=dict(original=bridge,plan=spec,observed=sig,checked=count)
    if scale=='nine':
        four,refs['compared']=measured('four')
        large.match(four,results,reader.MODES)
    return stamp(folder(scale)/'proof.json',refs,make)


def run(scale,make):
    if make:
        design(scale,True)
        with additional(scale):
            if scale=='four':
                reader.produce(f.NAME)
            else:
                large.run(f.NAME)
    return complete(scale,make)


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('model',choices=SCALES)
    parser.add_argument('op',choices=('create','verify'))
    args=parser.parse_args()
    print(run(args.model,args.op=='create'))
