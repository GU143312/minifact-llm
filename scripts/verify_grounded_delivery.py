"""Read-only integrity and independent count verification of this delivery."""
import json
import sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,require
from grounded_validation.arithmetic import verify,audit_spans
from scripts.grounded_acceptance import validate


def check():
    out=ROOT/'reports/grounded_validation_20261202';manifest=read(out/'artifact_manifest.json')
    for path,digest in {**manifest['frozen_sources'],**manifest['delivery_sources']}.items():require(sha(ROOT/path)==digest,'Source hash differs: '+path)
    for path,digest in manifest['public_files'].items():require(sha(out/path)==digest,'Report hash differs: '+path)
    raw_root=Path(manifest['raw_root'])
    for path,digest in manifest['raw_json_sha256'].items():require(sha(raw_root/path)==digest,'Raw hash differs: '+path)
    directory=raw_root/'grounded_acceptance_20261202';reg=validate(directory)
    metrics=read(out/'fresh.metrics.json');news=read(out/'news.metrics.json')
    run=read(directory/'fresh/run.json');saved={r['id']:r for r in run['results']}
    expected={r['id']:r for r in reg['expectations']};inputs={r['id']:r for r in reg['inputs']}
    totals={name:Counter() for name in ('raw-0','minimal-0','hybrid-0')};anchors=Counter();changes=Counter();spans=0
    for identity,row in inputs.items():
        parsed=verify(row);require(audit_spans(row,parsed),'Span mismatch');spans+=len(parsed['spans'])
        predictions={k:saved[identity]['calls'][k]['relation'] for k in ('raw-0','minimal-0')}
        predictions['hybrid-0']=predictions['minimal-0'] if parsed['status']=='out_of_scope' else parsed['relation']
        ref=expected[identity]
        for name,pred in predictions.items():
            if ref['kind']=='primary':totals[name][ref['relation']]+=pred==ref['relation']
            else:anchors[name]+=pred==ref['relation']
        if ref['kind']=='primary':
            delta=int(predictions['hybrid-0']==ref['relation'])-int(predictions['minimal-0']==ref['relation'])
            changes[delta]+=1
    for name,counts in totals.items():
        cell=metrics['cells'][name]
        require(sum(counts.values())==cell['correct'] and anchors[name]==cell['anchors_correct'],'Independent total differs')
        require(all(counts[k]==v['correct'] for k,v in cell['by_class'].items()),'Independent class count differs')
    require(changes[1]==metrics['effects']['minimal-0']['corrected'] and changes[-1]==metrics['effects']['minimal-0']['harmed'],'Paired count differs')
    newrun=read(directory/'news/run.json');routes=Counter();preds=Counter()
    for row,saved_row in zip(reg['news_inputs'],newrun['results']):
        p=verify(row);fallback=p['status']=='out_of_scope'
        routes['model_fallback' if fallback else p['status']]+=1
        preds[str(saved_row['calls']['minimal-0']['relation'] if fallback else p['relation'])]+=1
    require(dict(routes)==news['routes'] and dict(preds)==news['prediction_counts'],'Independent news counts differ')
    require(news['formal_relation_accuracy'] is None,'Unjustified news gold score')
    result={'passed':True,'frozen_sources':len(manifest['frozen_sources']),'delivery_sources':len(manifest['delivery_sources']),
            'public_files':len(manifest['public_files']),'raw_json_files':len(manifest['raw_json_sha256']),
            'fresh_independent_counts':{k:dict(v) for k,v in totals.items()},'exact_spans_rechecked':spans,
            'news_routes_rechecked':dict(routes),'news_accuracy_unavailable_preserved':True,
            'limits':'Hash and saved-prediction/count verification; not independent human semantic adjudication or fresh logits.'}
    print(json.dumps(result,indent=2));return result


if __name__=='__main__':check()
