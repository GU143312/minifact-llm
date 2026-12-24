"""Public checksums, runtime costs and model provenance. Never include source text or trace bodies."""
from collections import defaultdict
from pathlib import Path
import math

from direct_study.predict import BUNDLE
from . import roles, trainer, select
from .segments import WORK, PRE
from .shared import LOG, RUN, OUT, PREP, read, require, sha, object_sha, check

MEASURED = ('news_dev', 'news_test', 'news_reserve', 'records_test', 'wording_test',
            'claims_fit', 'claims_dev', 'claims_test', 'focus_test', 'rescue_test', 'edits_test', 'context_test',
            'bulletin_test', 'vintage_test', 'slots_test', 'coverage_test')


def identity(d):
    return dict(sha256=sha(d), utc=read(d)['utc'])


def inventory():
    from collections import Counter
    from .shared import key, sealed
    result = dict()
    for name in ['news','claims','records','wording','focus','legacy','rescue','edits','context','bulletin','vintage','slots','coverage']:
        stamp = read(PREP/(name+'.lock.json'))
        common = {t:stamp[t] for t in ('articles','merges','source','raw','release','counts','unused','eligible',
                                        'countries','url') if t in stamp}
        splits = {}
        for stage in stamp['stages']:
            data = key(stage)
            rows = data['rows']
            v = dict(n=len(rows), packets=sealed(stage)['packets'],
                     truth=dict(Counter(x.get('label',x.get('truth')) for x in rows)))
            if name == 'news':
                by = {r['id']:r for r in rows}
                paired = data['pairs']
                v.update(groups=len({r['group'] for r in rows}), articles=len({r['article'] for r in rows}),
                         sources=dict(Counter(r['collection'] for r in rows)),
                         spans=sum(len(x['spans']) for x in rows), pairs=len(paired),
                         same_article=sum(by[a]['article']==by[b]['article'] for a,b in paired.items()),
                         overlap=sum(bool(x['overlap']) for x in rows))
            if name == 'claims':
                v.update(paired=sum(not r['extra'] for r in rows), extra=sum(r['extra'] for r in rows),
                         excerpts=sum(len(r['excerpt_ids']) for r in rows),
                         original_counts_by_size=dict(Counter(str(len(r['excerpt_ids'])) for r in rows)),
                         alterations=sum('swap' in r for r in rows))
            if name == 'coverage':
                v.update(groups=len({r['group'] for r in rows}), families=dict(Counter(r['family'] for r in rows)))
            if name == 'slots':
                v.update(groups=len({r['group'] for r in rows}), axes=dict(Counter(r['axis'] for r in rows)))
            if name == 'vintage':
                v.update(originals=len({r['original'] for r in rows}), months=len({r['group'] for r in rows}))
            if name == 'bulletin':
                v.pop('truth')
                v.update(months=len({r['group'] for r in rows}), pairs=len(rows),
                         equivalents=sum('equivalent' in r for r in rows))
            if name == 'context':
                v.pop('truth')
                v.update(same_size=sum(r['before'] == r['after'] for r in rows),
                         overlap=sum(r['overlap'] > 0 for r in rows))
            if name == 'rescue':
                v.pop('truth')
                v.update(eligible=read(RUN/'rescue/selection.json')['total'])
            if name == 'legacy':
                v.update(panels=dict(Counter(r['panel'] for r in rows)))
            splits[stage] = v
        result[name]=dict(inputs=common,splits=splits)
    return result


def collect(create=False):
    data = {p.stem.split('.')[0]: identity(p) for p in sorted(PREP.glob('*.lock.json'))}
    stages, segments, reads, add, epochs = {}, {}, {}, {}, {}
    controls, raw = defaultdict(set), defaultdict(int)
    for name in MEASURED:
        base = LOG / name
        init = read(base / 'input.lock.json')
        require(init['model'] == sha(BUNDLE), 'Different previous C')
        tested = {}
        names = ('baseline',) if name == 'news_dev' else ('baseline', 'NLI', 'newer')
        for s in names:
            lock = base / s / 'lock.json'
            meta = read(lock)
            controls[s].add(object_sha(meta['control_results']))
            require(meta['n'] == init['n'], 'Missing input')
            tested[s] = dict(**identity(lock), count=meta['n'], seconds=meta['seconds'])
        raw['inputs'] += init['n']
        raw['views'] += init['n'] * (1 if name == 'news_dev' else 4)
        stages[name] = dict(input=identity(base / 'input.lock.json'), packets=init['n'], readings=tested)
        if name != 'news_dev':
            stages[name]['seal'] = identity(base / 'DC.lock.json')
            rows = read(base / 'DC.json')
            stages[name]['deferred_pairs'] = sum(r['deferred_nli_pairs'] for r in rows)
            stages[name]['affected'] = sum(r['deferred_nli_pairs'] > 0 for r in rows)
    for d in sorted(PRE.glob('*/index.json')):
        segments[d.parent.name] = dict(**identity(d), count=read(d)['n'])
    for mode in trainer.TYPES:
        folder = trainer.index(mode)
        spec = read(folder / 'spec.json')
        epochs[mode] = dict(runtime=spec['runtime'], config=spec['args'], training=[], spec=identity(folder / 'spec.json'))
        for i in range(1, spec['args']['epochs'] + 1):
            stage = folder / str(i)
            epochs[mode]['training'].append(dict(epoch=i, **read(stage / 'statistics.json'),
                 model=sha(stage / 'model.safetensors'), **identity(stage / 'lock.json')))
    plan = select.choices()
    for path in sorted((WORK / 'readings').glob('*/*/lock.json')):
        phase, model = path.parts[-3:-1]
        state = read(path)
        require(state['protocol']['phase'] == phase and state['protocol']['model'] == model,
                'Observation location drift')
        if phase != 'news_dev':
            require(state['protocol']['plan'] == sha(WORK / 'choice.json'), 'Unbound local forecast')
        reads.setdefault(phase, {})[model] = dict(**identity(path), **state['cost'])
    for stage in (*roles.STAGES, 'context_test'):
        for view in roles.VIEWS:
            path = RUN/'context'/view if stage == 'context_test' else roles.DIR / stage / view
            record = read(path / 'lock.json')
            controls[view].add(record['control'])
            n = read(path / 'spec.json')['count']
            add.setdefault(stage, {})[view] = dict(**identity(path / 'lock.json'), n=n, seconds=record['seconds'])
    require(all(len(v) == 1 for v in controls.values()), 'Unstable controls across stages')
    names = ['lookup/lock.json', 'lookup/validation.json', 'interpret/answers.lock.json',
             'roles/choice.json', 'roles/predictions.lock.json', 'readback/spec.json', 'readback/lock.json',
             'localizer/choice.json', 'focus/registration.json', 'rescue/selection.json',
             'roles/rescue_test/predictions.lock.json', 'context/review.json', 'context/design.json',
             'context/predictions.lock.json', 'bulletin/selection.json', 'bulletin/predictions.lock.json',
             'vintage/answers.lock.json', 'citations/selection.json', 'citations/review.json',
             'basis/spec.json', 'basis/review.json', 'slots/design.json', 'slots/predictions.lock.json',
             'coverage/plan.json', 'coverage/inputs.json', 'coverage/answers.lock.json']
    anchors = {n: identity(RUN / n) for n in names}
    parsing = read(RUN / 'interpret/answers.lock.json')
    proofs = read(roles.DIR / 'choice.json')
    require(all(anchors['localizer/choice.json']['utc'] < r['utc'] for k, g in reads.items()
                if k != 'news_dev' for r in g.values()), 'Pre-selection evaluation')
    require(all(anchors['roles/choice.json']['utc'] < r['utc'] for r in add['claims_test'].values()),
            'News evaluation preceded general-domain choice')
    require(anchors['readback/lock.json']['utc'] < anchors['rescue/selection.json']['utc'] <
            data['rescue']['utc'] < anchors['roles/rescue_test/predictions.lock.json']['utc'],
            'Supplement must follow the sealed blind reading')
    require(data['context']['utc'] < anchors['context/review.json']['utc']
            <= anchors['context/design.json']['utc'] < anchors['roles/predictions.lock.json']['utc']
            < anchors['context/predictions.lock.json']['utc'], 'Invalid control registration order')
    require(anchors['bulletin/selection.json']['utc'] < data['bulletin']['utc']
            < anchors['bulletin/predictions.lock.json']['utc']
            < stages['bulletin_test']['seal']['utc'], 'Invalid release evaluation order')
    require(data['vintage']['utc'] < anchors['vintage/answers.lock.json']['utc']
            < stages['vintage_test']['seal']['utc'], 'Invalid version order')
    require(anchors['roles/predictions.lock.json']['utc'] < anchors['citations/selection.json']['utc']
            < anchors['citations/review.json']['utc'], 'Preserve post-hoc citation audit chronology')
    require(anchors['citations/review.json']['utc'] < anchors['basis/spec.json']['utc']
            < anchors['basis/review.json']['utc'], 'Keep packet follow-up separate from original 60')
    slot = read(RUN/'slots/predictions.lock.json')
    require(stages['wording_test']['seal']['utc'] < anchors['slots/design.json']['utc']
            < data['slots']['utc'] < stages['slots_test']['seal']['utc']
            < anchors['slots/predictions.lock.json']['utc'] and slot['calls']==8208 and slot['n']==1296,
            'Check the order and coverage of the follow-up')
    coverage = read(RUN/'coverage/answers.lock.json')
    require(anchors['slots/predictions.lock.json']['utc'] < anchors['coverage/plan.json']['utc']
            < data['coverage']['utc'] < stages['coverage_test']['input']['utc']
            < stages['coverage_test']['seal']['utc'] < anchors['coverage/inputs.json']['utc']
            < anchors['coverage/answers.lock.json']['utc'] and stages['coverage_test']['packets']==672
            and coverage['calls']==6*504 and len(coverage['control'])==6,
            'Check the follow-up registration, question count and controls')
    timing = dict(original=sum(z['seconds'] for x in stages.values() for z in x['readings'].values()),
                  classification=sum(r['seconds'] for group in reads.values() for r in group.values()),
                  training=sum(r['seconds'] for group in epochs.values() for r in group['training']),
                  roles=sum(x['seconds'] for d in add.values() for x in d.values()), parsing=parsing['seconds'],
                  slots=slot['seconds'], coverage=coverage['seconds'])
    result = dict(source_locks=data, inventory=inventory(), anchors=anchors, baseline_bundle=sha(BUNDLE), stages=stages,
                  direct=raw, controls={k: next(iter(s)) for k, s in controls.items()}, segments=segments,
                  local_models=epochs, local_scores=reads, local_choice={k:plan[k] for k in
                      ('selected','main','plain','joint','twin','baseline','run')},
                  additional=add, general_choice={k: proofs[k] for k in ('baseline', 'selected')},
                  table_checks=read(RUN / 'lookup/validation.json')['result'],
                  interpreter=dict(probes=parsing['controls'], count=864), seconds=timing,
                  coverage=dict(n=504,calls=coverage['calls'],controls=coverage['control']),
                  slots={k:slot[k] for k in ['n','calls','controls','targets','ties']})
    return check(OUT / 'receipts.json', result, create)


if __name__ == '__main__':
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(collect(cli.parse_args().create))
