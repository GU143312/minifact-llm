"""Answer-free sentence packets, exact summary offsets and audit trail of every selected passage."""
import argparse
from collections import Counter
import math
import re

from direct_study.boundary import bind, stamp
from direct_study.overlap import words, COMMON
from grounded_validation.nli import snapshot, manifest
from .shared import RUN, PREP, check, inputs, require, read, sha, ROOT

WORK = RUN / 'localizer'
PRE = WORK / 'segments'
VERSIONS = {'base': '6c749ce3425cd33b46d187e45b92bbf96ee12ec7'}
FILES = ['alignment_study/' + p + '.py' for p in ('segments', 'shared')] + [
    'docs/ALIGNMENT_TRAIN.md', 'direct_study/overlap.py', 'grounded_validation/nli.py']
BREAK = re.compile(r'''(?:[.!?]["“”’')\]]*)(?=\s|$)|\n+''')
HONORIFIC = re.compile(r'\b(?:[A-Za-z]|Dr|Mr|Mrs|Ms|Prof|St|Lt|Gov|Rep|Sen|Gen|No|Sr|Jr|Rev)\.$', re.I)


def tokenizer(name='base'):
    from transformers import AutoTokenizer
    from scripts.prepare_nli_models import verify
    spec = manifest(name)
    require(spec['revision'] == VERSIONS[name], 'NLI source drift')
    verify(snapshot(name), spec)
    tok = AutoTokenizer.from_pretrained(str(snapshot(name)), local_files_only=True, use_fast=True,
                                        trust_remote_code=False)
    require(tok.is_fast and [tok.cls_token_id, tok.sep_token_id, tok.pad_token_id] == [1, 2, 0],
            'Unexpected DeBERTa tokenizer')
    return tok


def split(text):
    """Punctuation heuristic. Intervals do not pretend to be semantic claim boundaries."""
    pos = 0
    for m in BREAK.finditer(text):
        if m[0] == '.' and HONORIFIC.search(text[pos:m.end()]):
            continue
        end = m.start() if m[0].startswith('\n') else m.end()
        if text[pos:end].strip():
            yield pos + len(text[pos:end]) - len(text[pos:end].lstrip()), end
        pos = m.end()
    if text[pos:].strip():
        yield pos + len(text[pos:]) - len(text[pos:].lstrip()), len(text.rstrip())


def chunks(text, tok, limit):
    for a, b in split(text):
        # Split only at white space unless a single string is itself over the limit.
        pending = [(a, b)]
        while pending:
            left, right = pending.pop()
            part = text[left:right]
            enc = tok(part, add_special_tokens=False, return_offsets_mapping=True, verbose=False)
            offsets = enc['offset_mapping']
            ids = enc['input_ids']
            if len(ids) > limit:
                cut = max(1, offsets[limit - 1][0])
                k = part.rfind(' ', 0, cut)
                if k <= 0:
                    k = cut
                require(0 < k < len(part), 'Failed to split long token group')
                pending.append((left + k + len(part[k:]) - len(part[k:].lstrip()), right))
                pending.append((left, left + k))
                continue
            require(ids and len(ids) == len(offsets), 'Empty text segment')
            yield dict(lo=left, hi=right, ids=ids,
                       offsets=[[left + u, left + v] for u, v in offsets])


def bow(s):
    return Counter(w for w in words(s) if w not in COMMON)


def select(paragraphs, hypothesis, capacity):
    """Sentence lexical recall with variant-number tolerance; add neighbors in the original order."""
    bags = [p['terms'] for p in paragraphs]
    df = Counter(k for b in bags for k in b)
    scores = []
    for i, b in enumerate(bags):
        mass = sum(b.values())
        score = sum(math.log(1 + (len(bags) + .5) / (df[k] + .5)) * (0.55 if k.isdigit() else 1.)
                    * (2.2 * b[k]) / (b[k] + .5 + .03 * mass)
                    for k in sorted(hypothesis.keys() & b.keys()))
        scores.append(score)
    rank = sorted(range(len(scores)), key=lambda j: (-scores[j], j))
    wide = [s + .18 * (scores[i - 1] if i else 0) + .12 * (scores[i + 1] if i + 1 < len(scores) else 0)
            for i, s in enumerate(scores)]
    agenda = rank[:2] + sorted(range(len(scores)), key=lambda j: (-wide[j], j))
    selected = set()
    for i in agenda:
        if i not in selected and len(paragraphs[i]['ids']) <= capacity:
            selected.add(i)
            capacity -= len(paragraphs[i]['ids'])
    require(selected, 'No usable article span')
    return sorted(selected)


def pieces(doc, tok):
    text = doc['text']
    ref = ' '.join(x['answer'] for x in doc['evidence'])
    passages = list(chunks(ref, tok, 165))
    for p in passages:
        p['terms'] = bow(ref[p['lo']:p['hi']])
    total = sum(len(p['ids']) for p in passages)
    segments = []
    end = 0
    for h in chunks(text, tok, 140):
        require(h['lo'] >= end and not text[end:h['lo']].strip(), 'Skipped assertion text')
        end = h['hi']
        hyp = h['ids']
        selected = select(passages, bow(text[h['lo']:end]), 509 - len(hyp))
        context = [p for i in selected for p in passages[i]['ids']]
        ids = [1] + context + [2] + hyp + [2]
        require(len(ids) <= 512, 'Input clipping is prohibited')
        segments.append(dict(lo=h['lo'], hi=end, offsets=h['offsets'],
                             references=[[passages[i]['lo'], passages[i]['hi']] for i in selected],
                             start=len(context) + 2, ids=ids))
    require(segments and not text[end:].strip(), 'No assertion or missing tail')
    return dict(id=doc['id'], size=total, parts=segments)


def load(name):
    folder = PRE / name
    link = read(folder / 'index.json')
    path = folder / 'packets.json'
    require(sha(path) == link['packets'] and bind(FILES) == link['code']
            and sha(PREP / (name + '.inputs.json')) == link['input'], 'Segment preprocessing drift')
    return read(path)


def make(name, create=False):
    docs = inputs(name)
    tok = tokenizer()
    folder = PRE / name
    rows = [pieces(d, tok) for d in docs]
    n = sum(len(s['parts']) for s in rows)
    print(name, len(rows), n, 'pieces')
    digest = check(folder / 'packets.json', rows, create)
    return stamp(folder / 'index.json', dict(code=bind(FILES), tokens=VERSIONS, packets=digest,
                                             n=n, input=sha(PREP / (name + '.inputs.json'))), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('phase')
    cli.add_argument('--create', action='store_true')
    args = cli.parse_args()
    print(make(args.phase, args.create))
