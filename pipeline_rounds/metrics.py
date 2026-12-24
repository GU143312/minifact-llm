"""Separate classification, extraction-system and cost measurements; no composite score."""
from collections import Counter
from pathlib import Path

from pipeline_rounds.runner import audit, validate_freeze
from next_eval.common import ROOT, read, sha, object_sha, write_new, require, now
from next_eval.runner import relative
from next_eval.metrics import paired_interval, costs_and_spans
from phase3_metrics import evaluate

RISK_KEYS = ('false_negative_rate','missed_error_rate_including_abstentions','false_positive_rate')


def choose(metrics):
    baseline = metrics['arms']['D']['classification']
    eligible, checks = [], {}
    for arm in ('P1','P2'):
        candidate = metrics['arms'][arm]['classification']
        check = {'accuracy_strictly_above_D':candidate['accuracy'] > baseline['accuracy'],
                 **{k:candidate[k] <= baseline[k] for k in RISK_KEYS}}
        checks[arm] = check
        if all(check.values()): eligible.append(arm)
    eligible.sort(key=lambda a:(-metrics['arms'][a]['classification']['accuracy'],
                               metrics['arms'][a]['system']['generated_tokens_including_eos'],
                               metrics['arms'][a]['system']['total_elapsed_seconds'], a))
    return {'selected_arm':eligible[0] if eligible else None, 'checks':checks,
            'test_may_run':bool(eligible),
            'rule':'Strictly higher dev accuracy; no increase in each risk. Tie: accuracy, generated tokens, elapsed time, arm name.'}


def summarize(run, frozen, freeze_path, tokenizer=None):
    check = audit(run,frozen,freeze_path,tokenizer)
    require(frozen['stage'] != 'semantic', 'Semantic regression is reported separately')
    dataset = read(ROOT/frozen['gold_file'])
    gold = [{'id':s['id'],'label':s['gold']['verdict']} for s in dataset['samples']]
    result = {'schema_version':1, 'study_type':'inherited_label_classification', 'stage':frozen['stage'], 'adjustment':frozen['adjustment'],
              'audit':check, 'model':frozen['model'], 'data_sha256':frozen['gold_sha256'],
              'human_event_review':False, 'semantic_reference_available':False,
              'semantic_metrics':None, 'formal_delivery_complete':False,
              'arms':{}, 'paired_comparisons':{}, 'prediction_ledger':[],
              'uncertainty':'Scores are generated-label log probabilities, not truth probabilities. Project-held-out does not establish pretraining independence.'}
    predictions = {}
    for arm in frozen['arms']:
        predictions[arm] = [{'id':r['id'], 'verdict':r['arms'][arm]['verdict'],
            'mean_label_token_logprob':r['arms'][arm]['generation'].get('mean_label_token_logprob'),
            'mean_label_token_full_vocab_entropy_nats':r['arms'][arm]['generation'].get('mean_label_token_full_vocab_entropy_nats')}
            for r in run['results']]
        system = costs_and_spans(run,arm)
        system.update({'fallback_samples':sum(r['arms'][arm].get('fallback_to_D',False) for r in run['results']),
                       'format_retries':sum(s.get('retry_reason') == 'format_validation' for r in run['results'] for s in r['arms'][arm]['rounds']),
                       'invalid_feedback':sum(bool(s.get('feedback')) and not s['feedback'].get('valid',True)
                           for r in run['results'] for s in r['arms'][arm]['rounds'] if isinstance(s.get('feedback'),dict)),
                       'unconsumed_partial_extractions':sum(r['arms'][arm].get('fallback_to_D',False) and
                           bool((r['arms'][arm].get('extraction') or {}).get('accepted')) for r in run['results'])})
        system['source_preservation_retries'] = sum(s.get('retry_reason') == 'source_preservation' for r in run['results'] for s in r['arms'][arm]['rounds'])
        result['arms'][arm] = {'classification':evaluate(gold,predictions[arm]),'system':system}
    labels = {r['id']:r['label'] for r in gold}
    for row in run['results']:
        result['prediction_ledger'].append({'id':row['id'],'gold':labels[row['id']],
            'arms':{a:{'verdict':r['verdict'],'raw_label':r['raw_label'],
                       'mean_label_token_logprob':r['generation'].get('mean_label_token_logprob'),
                       'fallback_to_D':r.get('fallback_to_D',False)} for a,r in row['arms'].items()}})
    candidates = ['P1','P2'] if frozen['stage'] == 'dev' else [frozen['selection']['selected_arm']]
    for candidate in candidates:
        for baseline in ('D','F'):
            b,c = predictions[baseline],predictions[candidate]
            bc = {r['id']:r['verdict'] == labels[r['id']] for r in b}
            cc = {r['id']:r['verdict'] == labels[r['id']] for r in c}
            pair = paired_interval(gold,b,c)
            pair.update({'accuracy_gain':result['arms'][candidate]['classification']['accuracy']-result['arms'][baseline]['classification']['accuracy'],
                         'baseline_only_correct':sum(bc[i] and not cc[i] for i in labels),
                         'candidate_only_correct':sum(cc[i] and not bc[i] for i in labels),
                         'both_correct':sum(bc[i] and cc[i] for i in labels),
                         'both_wrong':sum(not bc[i] and not cc[i] for i in labels),
                         'scope':'development_diagnostic' if frozen['stage'] == 'dev' else 'held_out_classification'})
            result['paired_comparisons'][candidate+'-'+baseline] = pair
    if frozen['stage'] == 'dev': result['selection'] = choose(result)
    else:
        candidate = frozen['selection']['selected_arm']
        c,d = result['arms'][candidate]['classification'],result['arms']['D']['classification']
        pair = result['paired_comparisons'][candidate+'-D']
        result['classification_targets'] = {'accuracy_ge_80':c['accuracy'] >= .80,
            'gain_ge_5pp':pair['accuracy_gain'] >= .05-1e-12, 'paired_ci_lower_gt_zero':pair['ci95'][0] > 0,
            'strict_fnr_le_10':c[RISK_KEYS[0]] <= .10,
            'inclusive_missed_le_15':c[RISK_KEYS[1]] <= .15,
            'fpr_le_25':c[RISK_KEYS[2]] <= .25,
            'inclusive_missed_increase_le_2pp':c[RISK_KEYS[1]]-d[RISK_KEYS[1]] <= .02+1e-12,
            'fpr_increase_le_2pp':c[RISK_KEYS[2]]-d[RISK_KEYS[2]] <= .02+1e-12}
    return result


def select(run_path, freeze_path, output):
    run,frozen = read(run_path),read(freeze_path)
    require(frozen['stage'] == 'dev', 'Selection must use development')
    metrics = summarize(run,frozen,freeze_path)
    value = {'created_at_utc':now(), 'adjustment':frozen['adjustment'], 'run_file':str(Path(run_path).resolve()), 'run_sha256':sha(run_path),
             'freeze_file':str(Path(freeze_path).resolve()), 'freeze_sha256':sha(freeze_path),
             'metrics_sha256':object_sha(metrics), **metrics['selection']}
    write_new(output,value)
    return value


def validate_selection(path):
    s = read(path)
    for stem in ('run','freeze'):
        require(sha(ROOT/s[stem+'_file']) == s[stem+'_sha256'], 'Selection input bytes changed')
    frozen,run = read(ROOT/s['freeze_file']),read(ROOT/s['run_file'])
    require(frozen['stage'] == 'dev' and frozen['adjustment'] == s['adjustment'] and run['completed_at_utc'] <= s['created_at_utc'], 'Invalid selection timing/stage')
    m = summarize(run,frozen,ROOT/s['freeze_file'])
    require(object_sha(m) == s['metrics_sha256'], 'Selection metrics changed')
    require(all(s[k] == m['selection'][k] for k in m['selection']), 'Selection rule changed')
    return s
