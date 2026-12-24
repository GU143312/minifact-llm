"""Old quantity and climate inputs (P only). Never use for training or model selection."""
import argparse
from collections import Counter

from direct_study.boundary import bind, stamp
from evidence_study.numeric_data import rank
from retrieval_study.core import RUN as LAST, OUT as OLD
from .shared import PREP, require, read, sha, order, seal_inputs


def make(create=False):
    files = [OLD / 'materials.json', OLD / 'predictions.json']
    answers = {r['case']: r['values']['P'] for r in read(files[1])}
    metadata = {r['case']: r for r in read(files[0])}
    docs, rows = {}, []
    for study in ('quantity', 'climate'):
        base = LAST / 'measure' / study
        ids, a, b = LAST / 'plan' / study / 'arms.json', base / 'inputs.json', base / 'DC.json'
        files.extend([ids, a, b])
        previously = {r['id']: r for r in read(b)}
        inputs = {r['id']: r for r in read(a)}
        for original, arms in read(ids).items():
            cid = rank('anon', original)[:18] if study == 'quantity' else original.removeprefix('V-')
            doc = arms['P']['packet']
            data, pred = metadata[cid], answers[cid]
            require(inputs[doc] == docs.setdefault(doc, inputs[doc]) and
                    previously[doc]['baseline'] == pred['D'] and previously[doc]['experimental'] == pred['C'],
                    'Historical result binding changed')
            rows.append(dict(id=cid, doc=doc, group=data['publisher'], label=data['truth'],
                             panel=data['panel'], D=pred['D'], C=pred['C']))
    require(Counter(s['panel'] for s in rows) == {'main': 400, 'extra': 300, 'binary': 392, 'nei': 160},
            'Wrong regression cohort')
    stage = seal_inputs('legacy_check', [docs[k] for k in sorted(docs)], dict(rows=rows), create)
    print(len(rows), len(docs))
    return stamp(PREP / 'legacy.lock.json', dict(sources=bind(['alignment_study/legacy.py',
                  'alignment_study/shared.py']), old=[sha(path) for path in files],
                  stages={'legacy_check': stage}), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(make(cli.parse_args().create))
