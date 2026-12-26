"""A separate material-sufficiency diagnostic, with no effect on model selection or gold labels."""
import argparse
from collections import Counter, defaultdict
from direct_study.boundary import stamp
from direct_study.common import BASE, F, REPORT, ROOT, T, U, inputs, object_sha, put, read, require, sha
from direct_study.review import DEST, blind_rows, RELATIONS
from direct_study.finalize import RESULT, key_for

LOCK = DEST/'agent.lock.json'
SOURCE = DEST/'agent.tsv'


def freeze(create=False):
    rows = {r['id']:r for r in blind_rows()}
    if create and not LOCK.exists():
        require(not (RESULT/'comparison.json').exists(), 'Agent audit must precede scoring')
    notes = []
    for line in SOURCE.read_text(encoding='utf8').splitlines():
        if not line.strip():
            continue
        sid, code, refs, cue, why = line.split('\t')
        relation = dict(S='support',R='refute',I='insufficient',A='ambiguous')[code]
        evidence = [] if refs=='-' else [int(t) for t in refs.split(',')]
        require(sid in rows and len(why.strip())>=4 and cue in ('0','1') and
                all(0<i<=len(rows[sid]['evidence']) for i in evidence) and
                len(evidence)==len(set(evidence)) and (evidence or code in ('A','I')), 'Review row '+sid)
        notes.append(dict(id=sid,relation=relation,evidence=evidence,cue=cue=='1',reason=why))
    require(len(notes)==len(rows)==len({x['id'] for x in notes})==100,'Incomplete diagnostic')
    meta = dict(protocol=sha(ROOT/'docs/DIRECT_REVIEW.md'), predictions=sha(RESULT/'predictions.lock.json'),
                blind_packets=sha(DEST/'blind.json'), notes_sha256=sha(SOURCE), n=len(notes),
                origin='single_agent_reading_without_verdicts', human_reviewers=0)
    stamp(LOCK,meta,create)
    return notes


def summarize():
    notes = freeze()
    result = read(RESULT/'comparison.json')
    audit = read(LOCK)
    require(read(RESULT/'predictions.lock.json')['utc'] <= audit['utc'] <= result['utc'], 'Review sequence')
    mapping = read(DEST/'index.private.json')
    packets = inputs('independent')
    keys = {k['id']:k for k in key_for('independent',packets)}
    judgments = {r['id']:r for r in read(RESULT/'independent.predictions.json')['rows']}
    metrics = defaultdict(Counter)
    for note in notes:
        sid = mapping[note['id']]
        ref, pair = keys[sid], judgments[sid]
        m = metrics[ref['panel']]
        m['n'] += 1
        m[note['relation']] += 1
        m['verdict_cue'] += int(note['cue'])
        v = {'support':T,'refute':F}.get(note['relation'])
        kind = 'aligned' if v==ref['verdict'] else 'disagrees' if v else 'unresolved'
        m[kind] += 1
        for method in ('D','candidate'):
            m[method+'_matches_reference_'+kind] += int(pair[method]==ref['verdict'])
            m[method+'_abstain_'+kind] += int(pair[method] in (None,U))
            m[method+'_false_as_true_'+kind] += int(ref['verdict']==F and pair[method]==T)
    require({k:v['n'] for k,v in metrics.items()}==dict(liar=60,av_risk=20,quantemp=20),
            'Unexpected diagnostic strata')
    value = dict(review=audit, results=sha(RESULT/'comparison.json'), panels=dict(metrics))
    put(REPORT/'adequacy.json',value)
    for k,v in metrics.items():
        print(k,{q:v[q] for q in ('n',*RELATIONS,'aligned','disagrees','verdict_cue')})
    return value


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('freeze','summary'))
    opt = p.parse_args()
    if opt.mode=='freeze':
        print('Agent-only notes locked',len(freeze(True)))
    else:
        summarize()
