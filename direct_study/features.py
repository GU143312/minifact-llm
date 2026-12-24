"""Use audited signal files. No dataset, metadata or gold fields enter a reader feature."""
import math
import numpy as np

from direct_study.boundary import access, recorded
from direct_study.common import BASE, F, T, U, object_sha, read, require, sha
from direct_study.readings import MODELS, OUTCOMES, TOKENS, decode_vector, prompt


def direct(lp):
    values = [lp[k] for k in TOKENS]
    require(all(math.isfinite(x) for x in values), 'Nonfinite verdict scores')
    return OUTCOMES[values.index(max(values))] if values.count(max(values)) == 1 else U


def margins(lp):
    a,b,c = [lp[k] for k in TOKENS]
    return [max(-20., min(v,20.)) for v in (a-b, c-max(a,b))]


def basic(signal, row, rec):
    if signal == 'D':
        g = rec['readings']['D']
        lp = g['first_label_lp']
        return dict(pred=g['verdict'], one=direct(lp), scores=margins(lp), calls=1,
                    seconds=g['seconds'], generated=g['generated_tokens'], tokens=g['input_tokens'],
                    peak_bytes=g['peak_bytes'], label_lp=g['label_lp'])
    if signal == 'NLI':
        a,b,c = rec['joint']
        vals = [a,b,c]
        raw = OUTCOMES[vals.index(max(vals))] if vals.count(max(vals)) == 1 else U
        features = rec['joint'][:2]+rec['maximum'][:2]+rec['mean'][:2]+[float(rec['missing_joint'])]
        return dict(pred=raw, scores=features, generated=0, label_lp=None, **{k:rec[k] for k in
                    ('calls','seconds','tokens','peak_bytes','deferred','unavailable')})
    require(signal in MODELS and rec['messages_sha256'] == object_sha(prompt(row, signal)),
            'Prompt digest changed')
    return dict(pred=direct(rec['lp']), scores=margins(rec['lp']), generated=0, label_lp=None, calls=1,
                **{k:rec[k] for k in ('seconds','tokens','peak_bytes')})


class Bank:
    def __init__(self, stage, signals, hidden=()):
        self.stage = stage
        self.signals = list(signals)
        self.hidden = {}
        self.values = {}
        self.hashes = {}
        require('D' in self.signals and len(set(signals)) == len(signals), 'Duplicate or missing D')
        for signal in self.signals:
            dep, packets = access(stage,signal)
            ids = [r['id'] for r in packets]
            self.ids = ids
            path = BASE/stage/signal
            session = read(path/'session.json')
            records = recorded(stage,signal)
            lock = BASE/('baseline.json' if signal == 'D' else signal+'.json')
            require(session['registration'] == sha(lock) and
                    all(session[k] == v for k,v in dep.items()) and session['stage'] == stage
                    and records['session'] == sha(path/'session.json')
                    and list(records['cases']) == ids, 'Unregistered or unpaired reader')
            self.hashes[signal] = sha(path/'audit.json')
            cases = records['cases']
            self.values[signal] = [basic(signal, row, cases[row['id']]) for row in packets]
            if signal in hidden:
                require(signal in MODELS, 'No hidden features for this signal')
                matrix = []
                for sid in ids:
                    file = path/'journal'/(sid+'.json')
                    require(sha(file) == cases[sid]['record'], 'Reader feature file changed')
                    matrix.append(decode_vector(read(file)['hidden_f32'],session['hidden_size']))
                self.hidden[signal] = np.asarray(matrix,dtype='float64')
        require(set(hidden) == set(self.hidden), 'Incomplete embedding matrix')

    def verdicts(self, name):
        items = self.values['D' if name=='D1' else name]
        return [r['one' if name=='D1' else 'pred'] for r in items]

    def blocks(self, recipe):
        dense = [np.asarray([x['scores'] for x in self.values[s]], dtype='float64') for s in recipe['signals']]
        return {'scores':np.hstack(dense), **{s:self.hidden[s] for s in recipe['hidden']}}

    def cost(self, signals, mask):
        # Model calls only. A separately evaluated comparator is not charged to a stand-alone method.
        rows = [self.values[s][i] for s in signals for i in mask]
        return dict(calls=sum(r['calls'] for r in rows), seconds=math.fsum(r['seconds'] for r in rows),
                    generated=sum(r['generated'] for r in rows), tokens=sum(r['tokens'] for r in rows),
                    peak_bytes=max(r['peak_bytes'] for r in rows))
