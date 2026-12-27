"""Verify the unscored calibration attempt against the corrected input-key join."""
from accuracy_study.trial import BASE, sealed
from mechanism_study.history import immutable
from next_eval.common import read, require, sha


def compare(original, updated):
    for field in ('config', 'snapshot', 'data', 'packages', 'prompts', 'label_ids', 'parent_sha256',
                  'prior_session_sha256', 'candidates', 'diagnostic_only', 'target', 'message_sha256'):
        require(original[field] == updated[field], 'Trial design differs: '+field)
    changed = [k for k in sorted(set(original['sources']) | set(updated['sources']))
               if original['sources'].get(k) != updated['sources'].get(k)]
    require(changed == ['accuracy_study/trial.py', 'tests/test_accuracy_study.py'],
            'Unexpected study amendments')
    return changed


def generations(p):
    return {f.relative_to(p).as_posix(): read(f)['generation'] for f in (p/'fit'/'journal').glob('*/*.json')}


def receipt():
    old = BASE.parent/'accuracy_20261214'
    require(old != BASE and not (old/'fit'/'outcome.json').exists() and not (old/'dev').exists(),
            'Unexpected early fit or dev')
    reg1, reg2 = (read(p/'registration.json') for p in (old, BASE))
    changed = compare(reg1, reg2)
    first, second = sealed('fit', old), sealed('fit', BASE)
    require(first['stats'] == second['stats'], 'Different call totals')
    a, b = generations(old), generations(BASE)
    require(set(a) == set(b) and len(a) == first['stats']['generation_calls'] == 563,
            'Mismatched calibration attempts')
    record = dict(original_registration_sha256=sha(old/'registration.json'),
                  replacement_registration_sha256=sha(BASE/'registration.json'), changed_sources=changed,
                  original_completed_sha256=sha(old/'fit'/'completed.json'),
                  replacement_completed_sha256=sha(BASE/'fit'/'completed.json'),
                  initial_error='Input-key mismatch', first_fit_scored=False,
                  design_and_message_hashes_equal=True, n=len(a),
                  same_generation=sum(a[k] == b[k] for k in a),
                  same_input_ids=sum(a[k]['prompt_input_ids'] == b[k]['prompt_input_ids'] for k in a),
                  same_output_ids=sum(a[k]['generated_token_ids'] == b[k]['generated_token_ids'] for k in a))
    immutable(BASE/'recovery.json', record)
    return record


if __name__ == '__main__':
    print(receipt())
