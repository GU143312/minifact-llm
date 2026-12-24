"""Locate one actual error, keep the evidence intact, and vary one field and the available text."""
import argparse
from collections import Counter
import math

from direct_study.boundary import bind, stamp
from .segments import bow, split, WORK
from .shared import (RUN, PREP, F, T, U, require, read, order, check, inputs, key, packet, sha, seal_inputs)

DIR = RUN / 'focus'
PHASE = 'focus_test'
ORIGINS = ('news_test', 'news_reserve')
PROGRAM = ['docs/ALIGNMENT_FOCUS.md', 'alignment_study/focus.py', 'alignment_study/segments.py',
           'alignment_study/shared.py', 'direct_study/overlap.py']
LIMIT = 48
MODES = ('full', 'key', 'gap', 'restored', 'auto')
AXES = ('entity', 'time', 'number', 'unit', 'speaker', 'relation')
SKIPS = ('unclear', 'missing', 'compatible', 'broad', 'source', 'noise', 'other')


def candidates(create=False):
    pool, original = {}, {}
    for name in ORIGINS:
        original.update({d['id']: d for d in inputs(name)})
        for x in key(name)['rows']:
            marks = x['spans']
            if (x['label'] == F and not x['overlap'] and len(marks) == 1
                    and not marks[0]['subtle'] and not marks[0]['implicit']):
                pool[order('focus', x['id'])] = dict(**x, source=name)
    seen = set()
    queue = []
    for name in sorted(pool):
        x = pool[name]
        if x['group'] in seen:
            continue
        seen.add(x['group'])
        doc = original[x['doc']]
        body = ' '.join(y['answer'] for y in doc['evidence'])
        sentences = [body[a:b] for a, b in split(body)]
        require(' '.join(' '.join(sentences).split()) == ' '.join(body.split()), 'Lost source tokens')
        queue.append(dict(number=len(queue) + 1, parent=x['id'], group=x['group'], source=x['source'],
                          summary=doc['text'], error=x['spans'][0], original=doc['id'], sentences=sentences))
    require(len(queue) == 73 and len({r['parent'] for r in queue}) == len(queue), 'Sampling drift')
    return stamp(DIR/'registration.json', dict(files=bind(PROGRAM), plan=sha(WORK/'choice.json'),
                 raw=sha(PREP/'news.lock.json'), pool=check(DIR/'queue.json', queue, create)), create)


def queue():
    spec = read(DIR/'registration.json')
    require(spec['files'] == bind(PROGRAM) and spec['pool'] == sha(DIR/'queue.json'), 'Unregistered items')
    return read(DIR/'queue.json')


def inspect(first, last, focus=None):
    for x in queue()[first-1:last]:
        text = x['summary']
        a, b = x['error']['lo'], x['error']['hi']
        print(x['number'], text[:a]+'[[ '+text[a:b]+' ]]'+text[b:])
        for i, s in enumerate(x['sentences'], 1):
            if focus is None or i in focus:
                print(i, s)


def passage(sents, ids):
    require(1 <= len(ids) <= 3 and ids == list(range(ids[0], ids[-1] + 1))
            and ids[0] >= 1 and ids[-1] <= len(sents), 'Use contiguous original lines')
    return ' '.join(sents[q-1] for q in ids)


def verify_note(x, item):
    require(type(item) is list and len(item) in (2, 7), 'Bad correction format')
    require(isinstance(item[-1], str) and len(item[-1].strip()) >= 8, 'Explain the evidence')
    if len(item) == 2:
        require(item[0] in SKIPS, 'Bad omission reason')
        return
    axis, frame, correct, incorrect, yes, gap, _ = item
    require(axis in AXES and frame.count('{}') == 1 and len(frame.split()) >= 3, 'Bad sentence')
    require(all(v == v.strip() and v and not any(c in v for c in '{}\n') for v in (correct, incorrect))
            and correct.lower() != incorrect.lower() and len(frame.split()) < 50, 'Invalid field')
    require(not set(yes) & set(gap) and passage(x['sentences'], yes) != passage(x['sentences'], gap),
            'Key and incomplete passages overlap')


def save(first, batch):
    registry = queue()
    require(1 <= first and first + len(batch)-1 <= len(registry), 'Bad review index')
    for i, item in enumerate(batch, first):
        verify_note(registry[i-1], item)
    for i, item in enumerate(batch, first):
        record = dict(number=i, parent=registry[i-1]['parent'], annotation=item, reviewer='single_agent')
        check(DIR/'notes'/f'{i:03d}.json', record, True)


def audited():
    paths = sorted((DIR/'notes').glob('*.json'))
    for i, f in enumerate(paths, 1):
        require(f.stem == f'{i:03d}', 'Omitted review')
    prev = []
    for x, f in zip(queue(), paths):
        detail = read(f)
        require(x['number'] == detail['number'] and x['parent'] == detail['parent']
                and detail['reviewer'] == 'single_agent', 'Mismatched annotation')
        verify_note(x, detail['annotation'])
        prev.append((x, detail['annotation'], sha(f)))
    require(len(paths) == len(prev), 'Extra notes')
    return prev


def progress():
    done = audited()
    print('examined', len(done), 'kept', sum(len(a)==7 for _,a,_ in done),
          Counter(a[0] for _,a,_ in done))


def auto_window(sents, claim):
    """Use only the text. Score matches as in segments.select, then return one contiguous window."""
    bs = [bow(s) for s in sents]
    df = Counter(k for b in bs for k in b)
    q = bow(claim)
    def score(b):
        length = sum(b.values())
        return sum(math.log(1 + (len(bs)+.5)/(df[k]+.5)) * (.55 if k.isdigit() else 1.)
                   * (2.2*b[k])/(b[k]+.5+.03*length) for k in sorted(q.keys() & b.keys()))
    top = max(range(len(bs)), key=lambda i: score(bs[i])) + 1
    return list(range(max(1, top-1), min(len(bs), top+1)+1))


def packets(x, item, full):
    verify_note(x, item)
    axis, frame, correct, incorrect, yes, gap, _ = item
    sents = x['sentences']
    key_text = passage(sents, yes)
    other = passage(sents, gap)
    key_first = int(order('key_first', x['group'])[:4], 16) % 2 == 0
    both = [key_text, other] if key_first else [other, key_text]
    for label, value in [(T, correct), (F, incorrect)]:
        claim = frame.replace('{}', value)
        window = auto_window(sents, claim)
        refs = dict(full=full, key=[key_text], gap=[other], restored=both, auto=[passage(sents, window)])
        mats = {k: packet(claim, v) for k, v in refs.items()}
        meta = dict(id=order('short', claim, x['group'])[:16], parent=x['parent'], group=x['group'],
                    source=x['source'], truth=label, axis=axis, key_first=key_first,
                    included=set(yes) <= set(window), window=window,
                    sizes={k:sum(len(s.split()) for s in v) for k,v in refs.items()},
                    cases={k:p['id'] for k,p in mats.items()})
        yield meta, list(mats.values())


def make(create=False):
    registration = candidates()
    done = audited()
    selected = [(x,a) for x,a,_ in done if len(a) == 7]
    require((len(selected)==LIMIT and len(done[-1][1])==7) or (len(selected)<LIMIT and len(done)==len(queue())),
            'Continue in predeclared order to first 48 feasible or exhaustion')
    known = {d['id']: [e['answer'] for e in d['evidence']] for n in ORIGINS for d in inputs(n)}
    docs, meta = {}, []
    for x, item in selected:
        for record, packets_list in packets(x, item, known[x['original']]):
            meta.append(record)
            for doc in packets_list:
                require(docs.setdefault(doc['id'], doc) == doc, 'Hash collision')
    meta.sort(key=lambda r: r['id'])
    scope = seal_inputs(PHASE, [docs[i] for i in sorted(docs)],
              dict(rows=meta, reviewed=len(done), skip=dict(Counter(a[0] for _,a,_ in done if len(a)==2))), create)
    return stamp(PREP/'focus.lock.json', dict(stages={PHASE:scope}, sources=bind(PROGRAM),
                 registration=registration, notes=[h for _,_,h in done]), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('job', choices=['register', 'seal', 'progress'])
    cli.add_argument('--create', action='store_true')
    opts = cli.parse_args()
    if opts.job == 'progress':
        progress()
    else:
        print((candidates if opts.job == 'register' else make)(opts.create))
