"""Independent journal, snapshot and historical preservation checks for the layer study."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from accuracy_backend import decision_from_generation
from next_eval.common import read, sha, require, write_new, now
from next_eval.runner import order
from scripts.verify_evidence_delivery import same_calls


def verify(runtime, output):
    reg = read(runtime/'registration.json')
    previous = read(reg['prior_freeze'])['sources_sha256']
    require(len(previous) == 65 and all(reg['sources_sha256'][p] == h for p, h in previous.items()), 'Previous source contract changed')
    require(all(sha(ROOT/p) == h for p, h in reg['sources_sha256'].items()), 'Registered source changed')
    pre = read(runtime/'preflight.json')
    require(pre['registration_sha256'] == sha(runtime/'registration.json'), 'Registration changed')
    require(pre['snapshot_sha256'] == sha(runtime/'source_snapshot.zip'), 'Snapshot changed')
    require(pre['tests_log_sha256'] == sha(runtime/'preflight.tests.log'), 'Preflight log changed')
    with zipfile.ZipFile(runtime/'source_snapshot.zip') as z:
        require(z.testzip() is None, 'Snapshot CRC failure')
        for p, h in reg['sources_sha256'].items():
            require(hashlib.sha256(z.read(p)).hexdigest() == h, 'Snapshot source mismatch')
        for name, h in (('registration.json', sha(runtime/'registration.json')),
                        (reg['reference_file'], sha(ROOT/reg['reference_file']))):
            require(hashlib.sha256(z.read(name)).hexdigest() == h, 'Snapshot binding mismatch')
    historical = 0
    for name in ('pipeline_repair_20261130', 'pipeline_adjustments_20261130',
                 'review_diagnostic_run_20261130', 'evidence_selection_20261201'):
        folder = ROOT/'reports'/name
        for p, h in read(folder/'publication.json')['artifacts_sha256'].items():
            require(sha(folder/p) == h, 'Historical public artifact changed')
            historical += 1
    stages = {}; reproducible_direct = []
    for stage in ('selection', 'diagnostic', 'test'):
        run, frozen = read(runtime/f'{stage}.run.json'), read(runtime/f'{stage}.freeze.json')
        require(run['completed'], 'Incomplete stage')
        journal = runtime/f'{stage}.run.journal'
        index, calls = 0, 0
        for i, row in enumerate(run['results']):
            if stage == 'test':
                reproducible_direct.append({'id': row['id'], 'same': same_calls(
                    row['arms']['D']['calls'], row['arms']['H']['calls'][:1])})
            for arm in order(frozen['arms'], i):
                folder = journal/f'arm_{index:03d}'; result = row['arms'][arm]
                require(read(folder/'binding.json') == {'index': index, 'id': row['id'], 'arm': arm}, 'Journal binding mismatch')
                require(read(folder/'result.json') == result, 'Journal result mismatch')
                records = [read(p) for p in sorted(folder.glob('call_*.json'))]
                require(len(records) == len(result['calls']), 'Journal call count mismatch')
                for record, call in zip(records, result['calls']):
                    g = record['generation']
                    if record['role'] in ('decision', 'verify'):
                        g = decision_from_generation(g)['generation']
                    require(call == {'role': record['role'], 'generation': g}, 'Journal generation mismatch')
                    calls += 1
                require(result['elapsed_seconds'] == sum(r['elapsed_seconds'] for r in records), 'Journal time mismatch')
                require(result['peak_cuda_allocated_bytes'] == max(r['peak_cuda_allocated_bytes'] for r in records), 'Journal memory mismatch')
                index += 1
        require(len(list(journal.glob('arm_*'))) == index, 'Extra journal arms')
        require(not list(journal.rglob('*.pending')), 'Unresolved pending records')
        stages[stage] = {'arm_results': index, 'generation_calls': calls,
                         'run_sha256': sha(runtime/f'{stage}.run.json'),
                         'freeze_sha256': sha(runtime/f'{stage}.freeze.json'),
                         'failures': [{'name': p.name, 'sha256': sha(p), 'type': read(p)['type']}
                                      for p in sorted(journal.glob('failure_*.json'))]}
    value = {'passed': True, 'checked_at_utc': now(), 'registered_source_files': len(reg['sources_sha256']),
             'previous_65_files_unchanged': True, 'historical_artifacts_unchanged': historical,
             'registration_sha256': sha(runtime/'registration.json'), 'snapshot_sha256': sha(runtime/'source_snapshot.zip'),
             'snapshot_crc_and_hashes_passed': True, 'preflight': pre,
             'stages': stages, 'H_direct_reproduction': reproducible_direct,
             'limits': 'Identical greedy D calls within H check runtime consistency, not independent repeats or generalization. All mismatches would be retained, never rerun for a preferred outcome.'}
    write_new(output, value)
    return {'stages': stages, 'old_artifacts_unchanged': historical,
            'direct_reproduced': sum(r['same'] for r in reproducible_direct), 'direct_comparisons': len(reproducible_direct)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    print(json.dumps(verify(args.runtime, args.output), indent=2))


if __name__ == '__main__':
    main()
