"""Separate risks, costs and diagnostic evidence behavior; only S is selectable."""
from collections import Counter
from pathlib import Path

from evidence_selection.runner import audit
from next_eval.common import ROOT, read, sha, object_sha, write_new, require, now
from next_eval.metrics import paired_interval, costs_and_spans, predictions
from phase3_metrics import evaluate

RISKS = ('false_negative_rate','missed_error_rate_including_abstentions','false_positive_rate')


def choose(metrics):
    d,c = (metrics['arms'][a]['classification'] for a in ('D','S'))
    checks = {'accuracy_strictly_above_D':c['accuracy'] > d['accuracy'],
              **{key:c[key] <= d[key] for key in RISKS}}
    return {'selected_arm':'S' if all(checks.values()) else None,
            'checks':checks,'test_may_run':all(checks.values()),'control_H_eligible':False}


def summarize(run,frozen,freeze_path,tokenizer=None):
    audited = audit(run,frozen,freeze_path,tokenizer)
    require(frozen['stage'] != 'semantic', 'Semantic metrics require the separate Agent rubric')
    gold = [{'id':s['id'],'label':s['gold']['verdict']} for s in read(ROOT/frozen['gold_file'])['samples']]
    labels = {g['id']:g['label'] for g in gold}
    result = {'schema_version':1,'stage':frozen['stage'],'audit':audited,'model':frozen['model'],
              'data_sha256':frozen['gold_sha256'],'arms':{},'paired_comparisons':{},'prediction_ledger':[],
              'study_type':'inherited_label_classification','human_event_review':False,
              'semantic_metrics':None,'formal_delivery_complete':False}
    preds = {}
    for arm in frozen['arms']:
        preds[arm] = predictions(run,arm)
        system = costs_and_spans(run,arm)
        system['cost_scope'] = 'Sum of measured generation durations excluding model loading, parsing, journal I/O and replay.'
        system['fallback_samples'] = sum(r['arms'][arm].get('fallback_to_D',False) for r in run['results'])
        scores = [p['mean_label_token_logprob'] for p in preds[arm] if p['mean_label_token_logprob'] is not None]
        system['mean_final_label_logprob'] = sum(scores)/len(scores) if scores else None
        system['final_label_score_samples'] = len(scores)
        behaviors = Counter(r['arms'][arm].get('termination_reason','original_method') for r in run['results'])
        result['arms'][arm] = {'classification':evaluate(gold,preds[arm]),'system':system,'behaviors':dict(behaviors)}
    for row in run['results']:
        result['prediction_ledger'].append({'id':row['id'],'gold':labels[row['id']],
            'arms':{a:{'verdict':r['verdict'],'raw_label':r['raw_label'],
                       'mean_label_token_logprob':r['generation'].get('mean_label_token_logprob'),
                       'decision_source':r.get('decision_source','original_method')} for a,r in row['arms'].items()}})
    for candidate in (('H','S') if frozen['stage'] == 'dev' else ('S',)):
        for baseline in ('D','F'):
            pair = paired_interval(gold,preds[baseline],preds[candidate])
            bc = {p['id']:p['verdict'] == labels[p['id']] for p in preds[baseline]}
            cc = {p['id']:p['verdict'] == labels[p['id']] for p in preds[candidate]}
            pair.update({'accuracy_gain':result['arms'][candidate]['classification']['accuracy']-result['arms'][baseline]['classification']['accuracy'],
                         'baseline_only_correct':sum(bc[i] and not cc[i] for i in labels),
                         'candidate_only_correct':sum(cc[i] and not bc[i] for i in labels),
                         'both_correct':sum(bc[i] and cc[i] for i in labels),
                         'both_wrong':sum(not bc[i] and not cc[i] for i in labels)})
            result['paired_comparisons'][candidate+'-'+baseline] = pair
    if frozen['stage'] == 'dev':
        result['selection'] = choose(result)
    else:
        c,d = (result['arms'][a]['classification'] for a in ('S','D'))
        pair = result['paired_comparisons']['S-D']
        result['classification_targets'] = {'accuracy_ge_80':c['accuracy'] >= .80,
            'gain_ge_5pp':pair['accuracy_gain'] >= .05-1e-12,'paired_ci_lower_gt_zero':pair['ci95'][0] > 0,
            'strict_fnr_le_10':c[RISKS[0]] <= .10,'inclusive_missed_le_15':c[RISKS[1]] <= .15,
            'fpr_le_25':c[RISKS[2]] <= .25,
            'inclusive_missed_increase_le_2pp':c[RISKS[1]]-d[RISKS[1]] <= .02+1e-12,
            'fpr_increase_le_2pp':c[RISKS[2]]-d[RISKS[2]] <= .02+1e-12}
    return result


def select(run_path,freeze_path,output):
    run,frozen = read(run_path),read(freeze_path)
    require(frozen['stage'] == 'dev','Selection requires development')
    metrics = summarize(run,frozen,freeze_path)
    value = {'created_at_utc':now(), 'run_file':str(Path(run_path).resolve()),'run_sha256':sha(run_path),
             'freeze_file':str(Path(freeze_path).resolve()),'freeze_sha256':sha(freeze_path),
             'metrics_sha256':object_sha(metrics),**metrics['selection']}
    write_new(output,value)
    return value


def validate_selection(path):
    selection = read(path)
    for stem in ('run','freeze'):
        require(sha(selection[stem+'_file']) == selection[stem+'_sha256'], 'Selection input changed')
    run,frozen = read(selection['run_file']),read(selection['freeze_file'])
    require(frozen['stage'] == 'dev' and run['completed_at_utc'] <= selection['created_at_utc'], 'Invalid selection timing')
    metrics = summarize(run,frozen,selection['freeze_file'])
    require(object_sha(metrics) == selection['metrics_sha256'], 'Selection metrics changed')
    require(all(selection[k] == v for k,v in metrics['selection'].items()), 'Selection rule changed')
    return selection
