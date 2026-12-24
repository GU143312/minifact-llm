"""Check the released votes and actual text. Never change the benchmark's reference key."""
import argparse
from collections import Counter
import json

from direct_study.common import F, T, U, read, require, sha
from direct_study.external import clean
from .core import DATA, OUT, RUN, SOURCES, token
from .coverage import save, selected_both, separate
from .packets import EMPTY, FOLDERS, PLAN

LABEL = {'SUPPORTS': T, 'REFUTES': F, 'NOT_ENOUGH_INFO': U}


def tally(slots):
    valid = Counter(v for v in slots if v is not None)
    require(len(slots) == 5 and sum(valid.values()) >= 2 and valid.keys() <= LABEL.keys(),
            'Invalid vote slots')
    top = [k for k in valid if valid[k] == max(valid.values())]
    y = top[0] if len(top) == 1 else 'NOT_ENOUGH_INFO'
    return y, [valid[y], sum(valid.values())]


def aggregate(labels):
    marks = set(labels) - {'NOT_ENOUGH_INFO'}
    require(marks <= LABEL.keys(), 'Unexpected sentence label')
    if len(marks) > 1:
        return 'DISPUTED'
    return next(iter(marks), 'NOT_ENOUGH_INFO')


def raw_check():
    """Rejoin by cleaned text from the author file. Do not use prepared sentence indices."""
    path = DATA/'climate-fever-dataset-r1.jsonl'
    require(sha(path) == SOURCES[path.name], 'Release digest')
    raw, votes, total, ties = {}, Counter(), Counter(), set()
    for line in path.read_bytes().splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        k = 'V-' + token('query', item['claim_id'])
        refs = {}
        for ref in item['evidences']:
            y, counts = tally(ref['votes'])
            require(y == ref['evidence_label'], 'Vote label differs')
            votes[counts[1]] += 1
            text = clean(ref['evidence'])
            refs[text] = (y, counts)
            valid = Counter(s for s in ref['votes'] if s is not None)
            if list(valid.values()).count(max(valid.values())) > 1:
                ties.add((k, text))
        y = aggregate(a for a, _ in refs.values())
        require(k not in raw and len(refs) == len(item['evidences']) == 5 and
                y == item['claim_label'], 'Claim aggregation or collision')
        total[y] += 1
        raw[k] = (clean(item['claim']), y, refs)
    require(len(raw) == 1535 and sum(votes.values()) == 7675, 'Partial original file')

    material = separate(read(OUT/'materials.json'))
    sample = {'V-' + x['case']: x for x in material['binary'] + material['nei']}
    links = read(PLAN/'climate/arms.json')
    packets = {p['id']: p for p in read(FOLDERS/'climate/inputs.json')}
    keys = read(RUN/'pairs/input/key.json')
    cards = read(RUN/'pairs/input/work.json')
    blind = {('V-' + k, a): cards[tag] for tag, (k, a) in keys.items()}
    require(len(blind) == len(cards) == 110 and links.keys() == sample.keys(), 'Incomplete linkage')
    counts, paired = Counter(), Counter()
    targets = {'V-' + v['case'] for v in selected_both(material['binary'])}
    for k, row in sample.items():
        claim, grade, refs = raw[k]
        require(LABEL[grade] == row['truth'], 'Claim label differs')
        for a, opts in links[k].items():
            p = packets[opts['packet']]
            require(p['text'] == claim and not p['context'], 'Claim text mismatch')
            docs = [r['answer'] for r in p['evidence']]
            if (k, a) in blind:
                require(blind.pop((k, a)) == dict(text=claim, docs=docs), 'Wrong single sentence')
            if docs == [EMPTY]:
                docs = []
            marks = ''
            for doc in docs:
                if doc not in refs:
                    marks += '.'
                else:
                    label, agreement = refs[doc]
                    marks += '?' if LABEL[label] == U else '+'
                    if a in ('R1', 'N1', 'L1', 'Q1'):
                        require(len(docs) == 1 and row['votes'][a] == agreement, 'Vote mapping')
                        counts[a] += 1
                        if k in targets and a == 'N1':
                            paired['tied' if (k, doc) in ties else 'unique'] += 1
                            paired['zero'] += agreement[0] == 0
            require(marks == row['chosen'][a], 'Unmatched assessment')
    require(not blind and counts == Counter(R1=387, N1=512, Q1=552, L1=552),
            'Missing diagnostic sentence')
    return dict(claims=dict(total), valid_votes=dict(sorted(votes.items())),
                matched=dict(counts), presentations=len(cards), paired_n1=dict(paired))


def stratum(pair):
    matches, valid = pair
    require(0 <= matches <= valid and 2 <= valid <= 5, 'Invalid agreement count')
    if matches == 0:
        return 'no_vote'
    return 'majority' if 2*matches > valid else 'minority_or_half'


def score(pairs):
    require(len(pairs) == len(selected_both(pairs)) == 347, 'Not all paired')
    full = {}
    for arm in ('R1', 'N1'):
        hist = Counter(tuple(v['votes'][arm]) for v in pairs)
        full[arm] = {f'{m}/{n}': count for (m, n), count in sorted(hist.items())}
    out = {}
    for key in ('no_vote', 'minority_or_half', 'majority'):
        group = [v for v in pairs if stratum(v['votes']['N1']) == key]
        record = dict(n=len(group), supported=sum(v['truth'] == T for v in group))
        for m in ('D', 'C'):
            items = [v['pred'][m+'N1'] for v in group]
            record[m] = dict(kept=items.count(U), false=items.count(F), true=items.count(T),
                             invalid=items.count(None),
                             both=sum(v['pred'][m+'N1'] == U and v['pred'][m+'R1'] == v['truth']
                                      for v in group))
        out[key] = record
    return dict(histogram=full, n1=out,
                majority_both=sum(all(stratum(v['votes'][a]) == 'majority' for a in ('N1', 'R1'))
                                  for v in pairs))


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('mode', choices=['audit', 'summarize', 'verify'])
    action = cli.parse_args().mode
    if action == 'audit':
        print(raw_check())
    else:
        from .supplement import opened
        output = score(opened()[1])
        save('references.json', output, action == 'summarize')
        print(output)
