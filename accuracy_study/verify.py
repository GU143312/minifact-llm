"""Independent arithmetic audit of compact records. This command only needs Python's stdlib."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'reports/accuracy_20261214'
POS, NEG = 'SUPPORTED', 'REFUTED'


def check(value, message):
    if not value:
        raise ValueError(message)


def load(p):
    return json.loads(p.read_bytes())


def rows(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def count(items, field):
    outcomes = Counter((r['benchmark'], r[field]) for r in items)
    good = outcomes[POS, POS]+outcomes[NEG, NEG]
    given = Counter(r[field] for r in items)
    n = len(items)
    return dict(correct=good, strict=outcomes[NEG, POS], missed=n//2-outcomes[NEG, NEG],
                fp=outcomes[POS, NEG], abstain=given['NOT_ENOUGH_INFO'], invalid=given['INVALID'],
                decided=given[POS]+given[NEG], n=n, supported=n//2, refuted=n//2)


def check_totals(records, expected):
    check(dict(Counter(r['benchmark'] for r in records)) ==
          {POS: len(records)//2, NEG: len(records)//2}, 'Wrong class counts')
    out = count(records, 'predicted')
    check(all(out[k] == expected[k] for k in out), 'Metric denominator or outcome differs')
    for r in records:
        y, a, b = r['benchmark'], r['direct'], r['predicted']
        check(y in (POS, NEG) and a in (POS, NEG, 'INVALID', 'NOT_ENOUGH_INFO')
              and b in (POS, NEG, 'INVALID', 'NOT_ENOUGH_INFO'), 'Bad class')
        check(int(r['delta_accuracy']) == (y == b)-(y == a), 'Incorrect accuracy change')
        check(int(r['delta_strict']) == (y == NEG)*((b == POS)-(a == POS)), 'Wrong strict risk')
        check(int(r['delta_missed']) == (y == NEG)*((b != NEG)-(a != NEG)), 'Wrong miss total')
        check(int(r['delta_fp']) == (y == POS)*((b == NEG)-(a == NEG)), 'Wrong false positives')
        if r['method'] == 'SAFE':
            check(b == a or b == NEG, 'SAFE allowed a harmful response transition')
        if r['method'] == 'RESCUE' and a == NEG:
            check(b == NEG, 'RESCUE retracted a detected negative')
    return out


def check_selection(summary, candidates):
    b = summary['D']
    passes = []
    for m in candidates:
        a = summary[m]
        if a['correct'] > b['correct'] and all(a[k] <= b[k] for k in ('fp', 'missed', 'strict')):
            passes.append((b['correct']-a['correct'], a['missed'], a['seconds'], candidates.index(m), m))
    return min(passes)[-1] if passes else None


def check_bounds(folder, stats):
    ceiling = load(folder/'bounds.json')
    audit = load(folder/'bounds_plan.json')
    check(audit['study_sha256'] == digest(folder/'registration.json')
          and all(digest(ROOT/k) == v for k, v in audit['sources'].items()), 'Changed diagnostic plan')
    matrix = rows(folder/'bounds.csv')
    for stage in ('dev', 'history'):
        section = [r for r in matrix if r['stage'] == stage]
        direct = stats[stage]['summary']['D']
        chosen = stats[stage]['summary']['RESCUE']
        all_counts = ceiling[stage]['classes']['all']
        check(len(section) == direct['n'] == len(set(r['id'] for r in section)), 'Bad diagnostic rows')
        check(all_counts['baseline_correct'] == direct['correct'] and
              all_counts['chosen_correct'] == chosen['correct'], 'Base counts in ceilings changed')
        check(Counter(r['reason'] for r in section) == all_counts['reasons'], 'Bad reason counts')
        for key in ('baseline_correct', 'chosen_correct', 'potential_before_votes',
                    'flexible_scores', 'flexible_format', 'flexible_both'):
            check(sum(r[key] == 'True' for r in section) == all_counts[key], 'Incorrect ceiling '+key)
        check(all_counts['chosen_correct'] <= all_counts['flexible_scores'] <= all_counts['potential_before_votes']
              and all_counts['chosen_correct'] <= all_counts['flexible_format'] <= all_counts['flexible_both']
              and all_counts['flexible_scores'] <= all_counts['flexible_both'] <= len(section), 'Bad upper bound')


def check_reviews(folder, ledger):
    prior = ROOT/'reports/mechanism_20261213/qa_review.json'
    report = load(folder/'change_review.json')
    check(digest(prior) == report['older_qa_sha256'] and report['human_confirmed'] is False,
          'Unexpected QA review provenance')
    old = load(prior)['cases']
    mapping = {r['id']: r['diagnostic'] for r in rows(prior.parent/'pairs_200.csv')}
    edits = {r['id']: r for r in ledger if r['stage'] == 'history' and r['method'] == 'RESCUE'
             and r['predicted'] != r['direct']}
    check(set(edits) == set(report['cases']), 'Missing changed judgments')
    labels = Counter()
    for sid, entry in report['cases'].items():
        row = edits[sid]
        check(row['direct'] == 'NOT_ENOUGH_INFO' and entry['answer'] == row['predicted'] and
              entry['reference'] == row['benchmark'] and entry['correct'] == (row['transition'] == 'win'),
              'Disagreement with paired ledger')
        key = mapping[sid]
        if key:
            check(entry['old_id'] == key and entry['review'] == old[key]
                  and entry['provenance'] == 'earlier_agent_review', 'Old QA interpretation changed')
            labels[old[key]['label']] += 1
        else:
            check(entry['old_id'] is None and entry['provenance'] == 'posthoc_agent_review',
                  'Posthoc assessment mislabeled')
    check(labels == report['older_labels'], 'Evidence accounting')
    losses = {r['id']: r for r in ledger if r['stage'] == 'history' and r['method'] == 'RESCUE'
              and r['predicted'] != r['benchmark']}
    notes = rows(folder/'remaining_45.csv')
    added = load(folder/'posthoc_qa.json')['cases']
    check(len(notes) == len(losses) == len({r['id'] for r in notes}) == 45, 'Loss count differs')
    check({r['id'] for r in notes} == set(losses), 'Missing loss reviews')
    for entry in notes:
        k = entry['id']
        old_id = mapping[k]
        reference = old[old_id] if old_id else added[k] if k in added else report['cases'][k]['review']
        check(entry['qa'] == reference['label'] and entry['reason'] == reference['reason']
              and entry['human_confirmed'] == 'False' and entry['prior_id'] == old_id
              and entry['reviewed'] == ('earlier' if old_id else 'posthoc'), 'Wrong review source')
        check(all(entry[key] == losses[k][key] for key in ('benchmark', 'predicted')), 'Label changed')


def recompute(folder=DEST):
    stats = load(folder/'results.json')
    reg = load(folder/'registration.json')
    stages = load(folder/'runs.json')
    recovery = load(folder/'recovery.json')
    ledger, calls = rows(folder/'pairs.csv'), rows(folder/'calls.csv')
    check(recovery['replacement_registration_sha256'] == digest(folder/'registration.json')
          and recovery['design_and_message_hashes_equal'] and recovery['first_fit_scored'] is False,
          'Unbound protocol correction')
    check(stats['default'] == 'D' and not stats['independent_evaluation'] and not stats['promotion'],
          'No independent evaluation authorized')
    winner = check_selection(stats['dev']['summary'], reg['candidates'])
    check(winner == stats['selected_on_dev'] and ('history' in stages) == ('history' in stats) == bool(winner),
          'Incorrect stage decision')
    check(list(stages) == ['fit', 'dev']+(['history'] if winner else []), 'Unexpected stages')
    total = 0
    for stage, info in stages.items():
        size = reg['data'][stage]['n']
        logs = [r for r in calls if r['stage'] == stage]
        check(len(logs) == size*len(info['call_order']) == len({(r['id'], r['reading']) for r in logs}),
              'Duplicate or missing readings')
        check(info['stats']['generation_calls'] == info['stats']['tokenizer_replayed_calls'] == len(logs)+3,
              'Unverified calls or health controls')
        check(info['stats']['generations_without_eos'] == sum(r['eos']=='0' for r in logs),
              'Incorrect truncation count')
        total += len(logs)
        if stage == 'fit':
            continue
        data = stats[stage]
        methods = data['summary']
        if stage == 'history':
            check(set(methods) == {'D', winner}, 'More than one historical challenger')
        for name, summary in methods.items():
            current = [r for r in ledger if (r['stage'], r['method']) == (stage, name)]
            check(len(current) == size == len({r['id'] for r in current}), 'Invalid row count')
            check_totals(current, summary)
            check(all(methods['D'][k] == v for k, v in count(current, 'direct').items()), 'D changed')
            if name == 'D':
                check(all(r['predicted'] == r['direct'] for r in current), 'Mismatched baseline')
            else:
                paired = data['methods'][name]['paired']
                check(sum(int(r['delta_accuracy']) == 1 for r in current) == paired['wins'] and
                      sum(int(r['delta_accuracy']) == -1 for r in current) == paired['losses'], 'Bad pairs')
                for key in ('strict', 'missed', 'fp'):
                    delta = Counter(int(r['delta_'+key]) for r in current)
                    risk = paired['risk_changes'][key]
                    check(delta[1] == risk['new'] and delta[-1] == risk['removed'], 'Risk transitions changed')
            policy = data['methods'][name]['selective']['policy']
            for q, cut in stats['thresholds'][name]['quantiles_pct'].items():
                if cut is None:
                    check(policy[q] is None, 'Threshold missing but score reported')
                    continue
                matched = [r for r in current if r['score'] and float(r['score']) >= cut]
                hits = sum(r['predicted'] == r['benchmark'] for r in matched)
                missed = size//2 - sum(r['predicted'] == r['benchmark'] == NEG for r in matched)
                check((len(matched), hits, missed) ==
                      (policy[q]['kept'], policy[q]['correct'], policy[q]['missed']), 'Filtered risks changed')
    check(total == len(calls) and len(ledger) == sum(reg['data'][k]['n']*len(stats[k]['summary'])
          for k in stages if k != 'fit'), 'Extra records')
    if winner == 'RESCUE':
        check_bounds(folder, stats)
        check_reviews(folder, ledger)
    power = load(folder/'power.json')
    check(power['capacity_upper'] == load(folder/'capacity.json')['strict']['balanced_upper'],
          'Availability and planning differ')
    check(all(r['exact_power'] >= .8 > r['previous_grid_power'] and abs(r['mc_power']-r['exact_power']) < .01
              for r in power['scenarios']), 'Power or simulation mismatch')
    return dict(stage_count=len(stages), news_calls=len(calls), rows=len(ledger), winner=winner,
                screening=stats['screen'], production=False)


def files():
    paths = sorted(p for p in DEST.iterdir() if p.is_file() and p.name != 'manifest.json')
    for f in paths:
        check(f.suffix in ('.csv', '.html', '.md', '.json'), 'Unexpected export')
        text = f.read_text(encoding='utf-8-sig')
        check(not any(k in text for k in ('C:/Users/', 'C:\\Users\\', 'docs.google.com/document/d/',
               'colab.research.google.com/drive/', 'reviewer_pseudonym', 'response_verbatim', 'raw_response_with_special_tokens')),
              'Unexpected private or runtime data')
        if f.suffix == '.md':
            for target in re.findall(r'\]\(([^)]+)\)', text):
                dest = (f.parent/target).resolve()
                check(dest == DEST/'manifest.json' or dest.is_file(), 'Broken link '+target)
    paths += sorted(p for p in (ROOT/'accuracy_study').iterdir() if p.suffix in ('.py', '.html'))
    paths += [ROOT/'docs/ACCURACY_STAGE_PROTOCOL.md', ROOT/'docs/ACCURACY_BOUNDS.md',
              ROOT/'tests/test_accuracy_bounds.py']
    paths += sorted((ROOT/'tests').glob('test_accuracy_st*.py'))
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}


def verify(publish=False):
    result = recompute()
    path = DEST/'manifest.json'
    record = dict(summary=result, sha256=files())
    if publish and not path.exists():
        with path.open('xb') as out:
            out.write((json.dumps(record, ensure_ascii=False, indent=2)+'\n').encode('utf-8'))
    check(load(path) == record, 'Public package differs')
    return {**result, 'files': len(record['sha256'])}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['verify', 'seal'])
    print(verify(parser.parse_args().action == 'seal'))
