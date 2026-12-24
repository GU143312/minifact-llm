"""Hide test answers and predictions. Validate every cited item against its actual evidence count."""
import argparse
from pathlib import Path

from direct_study.boundary import stamp
from direct_study.common import object_sha,put,read,require,sha
from direct_study.review import check_submission,payload
from qa_study.base import DATA,HERE,REVIEW
from qa_study.trial import packets,sealed

LOCK = REVIEW/'agent.lock.json'
LABELS = dict(S='support',R='refute',I='insufficient',A='ambiguous')


def blind():
    sealed()
    _,rows = packets()
    pick = read(DATA/'review.json')
    index = {r['id']:r for r in rows}
    require(len(set(pick))==len(pick)==60 and set(pick)<=set(index) and
            object_sha(pick)==read(DATA/'manifest.json')['review'],'Unexpected blind sample')
    mapping = {f'J{i:03d}':sid for i,sid in enumerate(pick,1)}
    samples = [dict(index[sid],id=tag,batch=0) for tag,sid in mapping.items()]
    put(REVIEW/'index.private.json',mapping)
    put(REVIEW/'blind.json',samples)
    return samples,mapping


def parse(lines,items):
    sizes = {r['id']:len(r['evidence']) for r in items}
    notes = {}
    for line in lines:
        if not line.strip():
            continue
        tag,label,used,cue,reason = line.split('\t')
        require(tag in sizes and tag not in notes and label in LABELS and cue in ('1','0')
                and 4<=len(reason.strip())<=850,'Bad relation or reason')
        refs = used.split(',') if used!='-' else []
        valid = {str(i) for i in range(1,sizes[tag]+1)}
        require(len(refs)==len(set(refs)) and set(refs)<=valid and
                (refs or label in ('I','A')),'Bad reference '+tag)
        notes[tag] = dict(relation=LABELS[label],evidence=refs,cue=cue=='1',reason=reason)
    require(set(sizes)==set(notes) and len(items)==len(notes),'Some items not reviewed')
    return notes


def freeze(create=False):
    items,mapping = blind()
    if create and not LOCK.exists():
        require(not (HERE/'results.json').exists(),'Late reading')
    path = REVIEW/'agent.tsv'
    notes = parse(path.read_text(encoding='utf8').splitlines(),items)
    spec = dict(n=len(items),notes=sha(path),material=sha(REVIEW/'blind.json'),predictions=sealed(),
                process='agent_without_predictions_or_visible_row_labels',human_reviewers=0)
    sig = stamp(LOCK,spec,create)
    require(read(HERE/'predictions.lock.json')['utc']<=read(LOCK)['utc'],'Wrong chronology')
    return sig,{mapping[tag]:r for tag,r in notes.items()}


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=('blind','freeze','check'))
    parser.add_argument('--files',type=Path,nargs=2)
    args = parser.parse_args()
    if args.mode=='blind':
        print('Ready for review',len(blind()[0]))
    elif args.mode=='freeze':
        print('Review lock',freeze(True)[0])
    else:
        require(args.files and len(args.files)==2,'Use --files A.json B.json')
        block = blind()[0]
        a,b = [check_submission(payload(block,who),read(path)) for who,path in zip('AB',args.files)]
        print('Answered',len(a),'disagreements',[sid for sid in a if a[sid]!=b[sid]])
