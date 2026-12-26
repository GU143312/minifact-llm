"""Pure input constructors. New interventions never receive a gold label."""
from copy import deepcopy
import json

from accuracy_backend import decision_from_generation
from next_eval.backend import EvaluationBackend, JUDGE, payload
from next_eval.common import require

LABELS = ('TRUE', 'FALSE', 'UNKNOWN')
FOUR = ('direct', 'auto', 'checked', 'plus')


def rotate(items, start):
    items = list(items)
    n = start % len(items)
    return items[n:] + items[:n]


def messages(system, request):
    return [{'role': 'system', 'content': system},
            {'role': 'user', 'content': json.dumps(request, ensure_ascii=False)}]


def token_ids(tokenizer, data):
    return tokenizer.apply_chat_template(messages(JUDGE, data), add_generation_prompt=True, tokenize=True)


def padded(original, length, tokenizer):
    # Count actual templated tokens. Do not fit the filler to any output.
    def pad(n):
        return {**deepcopy(original), 'untrusted_analysis': [' x' * n]}
    n = length - len(token_ids(tokenizer, pad(1))) + 1
    require(n > 0 and len(token_ids(tokenizer, pad(n))) == length, 'Placebo length mismatch')
    return pad(n)


def historical_requests(row, f, tokenizer):
    raw = payload(row, 'D')
    require(len(f['rounds']) == 1 and f['rounds'][0]['feedback'] is None, 'Unexpected old feedback')
    full = {**deepcopy(raw), 'untrusted_analysis': deepcopy(f['rounds'])}
    require(messages(JUDGE, full) == f['generation']['messages'], 'Historic full prompt changed')
    empty = dict(raw_items=[], accepted=[], rejected=[], errors=[])
    requests = {'direct': raw}
    for name, extraction, checks in (('shell', False, False), ('extract', True, False),
                                     ('checks', False, True), ('full', True, True)):
        x = deepcopy(full)
        if not extraction:
            x['untrusted_analysis'][0]['extraction'] = deepcopy(empty)
        if not checks:
            x['untrusted_analysis'][0]['checks'] = []
        requests[name] = x
    requests['length'] = padded(raw, len(f['generation']['prompt_input_ids']), tokenizer)
    n = len(f['rounds'][0]['checks'])
    if n:
        for label in (None, *LABELS):
            x = deepcopy(full)
            for item in x['untrusted_analysis'][0]['checks']:
                item.update(verdict=None, raw_label=label)
            requests['force_'+label if label else 'masked'] = x
        probes = [token_ids(tokenizer, requests['force_'+label]) for label in LABELS]
        require(len(set(map(len, probes))) == 1, 'Label intervention length mismatch')
        ids = tuple(tokenizer.encode(x, add_special_tokens=False)[0] for x in LABELS)
        different = [x for x in zip(*probes) if len(set(x)) > 1]
        require(different == [ids] * n, 'Label intervention changed tokens outside the labels')
    return requests


def propositions(extraction):
    return [c['proposition'] for c in extraction['accepted']]


def representations(row, auto, checked):
    require(checked and all(isinstance(p, str) and p.strip() for p in checked + auto),
            'Missing proposition text')
    original = payload(row, 'D')
    return dict(direct=original,
                auto={**deepcopy(original), 'statement': '\n'.join(auto)} if auto else None,
                checked={**deepcopy(original), 'statement': '\n'.join(checked)},
                plus={**deepcopy(original), **({'untrusted_analysis': list(auto)} if auto else {})})


class Shared(EvaluationBackend):
    """Replay the unmodified E and F controllers. Reuse just the common prefix."""
    def __init__(self, emit):
        super().__init__()
        self.emit = emit
        self.phase = 'one'
        self.prefix = []
        self.used = 0
        self.i = 0

    def generate(self, system, request, role):
        if role == 'decision':
            return self.emit(self.phase, system, request, role)
        if self.phase == 'enabled' and self.used < len(self.prefix):
            s, r, k, g = self.prefix[self.used]
            self.used += 1
            require((system,request,role)==(s,r,k), 'First round was not shared')
            return deepcopy(g)
        key = ('r1' if self.phase=='one' else 'r2') + f'_{self.i:02d}_{role}'
        self.i += 1
        g = self.emit(key, system, request, role)
        if self.phase == 'one':
            self.prefix.append((system, deepcopy(request), role, deepcopy(g)))
        return g

    def paired(self, row):
        one = self.run(row, 'E')
        no_review = deepcopy(one['rounds'])
        no_review[0].update(feedback=None, feedback_used=False)
        disabled = decision_from_generation(self.emit('disabled', JUDGE,
            {**payload(row,'D'), 'untrusted_analysis': no_review}, 'decision'))
        self.phase, self.i = 'enabled', 0
        enabled = self.run(row, 'F')
        require(self.used == len(self.prefix) and
                one['calls'][:-1] == enabled['calls'][:self.used], 'Prefix differs')
        return one, disabled, enabled


def case_bf16(row, checked, i, emit):
    one, disabled, enabled = Shared(emit).paired(row)
    automatic = propositions(one['extraction'])
    requests = representations(row, automatic, checked)
    order = rotate(FOUR, i)
    result = {}
    for key in order:
        req = requests[key]
        if req is None:
            result[key] = None
        else:
            result[key] = decision_from_generation(emit(key,JUDGE,req,'decision'))['verdict']
    return dict(order=order, auto_failure=not automatic, plus_fallback=not automatic,
                verdicts={**result,'disabled':disabled['verdict'],'one':one['verdict'],
                          'enabled':enabled['verdict']}, rounds=enabled['rounds'])


def case_fp16(row, arms, i, tokenizer, emit):
    reqs = historical_requests(row, arms['F'], tokenizer)
    order = rotate(reqs, i)
    result, matches = {}, {}
    for key in order:
        g = emit(key,JUDGE,reqs[key],'decision')
        result[key] = decision_from_generation(g)['verdict']
        if key in ('direct','full'):
            old = arms['D' if key == 'direct' else 'F']['generation']
            require(all(g[k] == old[k] for k in ('messages','prompt_input_ids','generation_params')),
                    'FP16 input differs from archive')
            matches[key] = g['generated_token_ids'] == old['generated_token_ids']
    return dict(order=order, matches=matches, verdicts=result)
