"""Join retrieval choices with reference marks after the blind files are closed.

The resulting rows contain no text, retrieval IDs, raw prompts or free-text notes.
Unassessed snippets (.) and author-assessed NEI snippets (?) must remain distinct.
"""
import argparse
from collections import Counter

from direct_study.common import F, T, U, put, read, require
from direct_study.external import clean
from evidence_study import numeric_data as q
from . import blind, packets, repeat, rescore, search
from .core import OUT, PREP, STUDIES, token


def groups(items):
    """Connected components of all referenced, nonmissing sentences, including transitive ties."""
    parent = {k: k for k in items}
    first = {}

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for k, ids in items.items():
        for sentence in set(ids) - {None}:
            left, right = root(k), root(first.setdefault(sentence, k))
            parent[max(left, right)] = min(left, right)
    return {k: token('cluster', root(k)) for k in items}


def relation(grade):
    return {T: 'S', F: 'R', U: 'I'}[grade]


def share(note):
    return dict(relation=note['relation'], point=note['point'], flags=''.join(note['flags']))


def read_notes(name, links):
    """Check that each note describes the exact text given to the model, in the same order."""
    main = name == 'quantity'
    items = {x['id']: x for x in packets.check(name)[0]}
    index = {q.rank('anon', k)[:18]: k for k in links} if main else {}
    require(not main or len(index) == len(links), 'Overlapping public IDs')
    marks = {k: {} for k in links}
    repeat.seal(name)
    if main:
        blind.seal()
        previous = read(q.PUBLIC / 'reading_cases.json')
        require(len({v['case'] for v in previous}) == len(previous) == 400, 'Bad previous join')
        for v in previous:
            marks[index[v['case']]]['O'] = dict(relation=v['before'], point=v['point'])
    for base in ([blind.ROOT] if main else []) + [repeat.ROOT / name]:
        cards = read(base / 'cards/display.json')
        for tag, pair in read(base / 'cards/membership.json').items():
            if base == blind.ROOT:
                k, arm, role = index[pair], 'H', 'H'
            else:
                k, arm = pair['id'], pair['arm']
                role = 'repeat' if main and arm == 'H' else arm
            packet = items[links[k][arm]['packet']]
            answers = [v['answer'] for v in packet['evidence']]
            require(cards[tag] == {'text': packet['text'], 'docs': answers}
                    and role not in marks[k], 'Reading card and packet differ')
            marks[k][role] = share(read(base / 'notes' / (tag + '.json')))
    return marks


def first_hit(ids, goal):
    return next((i for i, sid in enumerate(ids, 1) if sid in goal), None)


def annotate(ref, picked, search_result, ranks):
    y = ref['truth']
    refs = ref['references']
    known = {v['pos']: v for v in refs if v['pos'] is not None}
    goal = {i for i, e in known.items() if y != U and e['verdict'] == y}

    def mark(i):
        if i not in known:
            return '.'
        return '+' if i in goal else '?'

    judged = {arm: ''.join(mark(i) for i in choice['positions']) for arm, choice in picked.items()}
    for a in ('Q1', 'L1', 'N1', 'R1'):
        require('.' not in judged[a], 'Unassessed restricted choice')
    require(judged['N1'] in ('?', '') and judged['R1'] in ('+', ''), 'Invalid controls')
    ranked = {k: search_result[k] for k in ('lexical', 'dense', 'fused', 'relevance')}
    ranked.update({k: ranks[k] for k in ('decisive', 'restricted', 'local')})
    vote = {}
    for a in ('R1', 'N1', 'Q1', 'L1'):
        for i in picked[a]['positions']:
            vote[a] = [known[i]['matching'], known[i]['votes']]
    stats = dict(annotated=sum(v['verdict'] == y and y != U for v in refs),
                 screened=len(goal), available=len(goal.intersection(ranks['restricted'])),
                 ranks={a: first_hit(v, goal) for a, v in ranked.items()}, votes=vote)
    return judged, stats


def signature(first, ranks):
    """Return uncalibrated entailment, contradiction and neutral outputs for the top sentence."""
    if not first:
        return None
    return ranks['nli'][str(first[0])]


def make(name):
    require(name in STUDIES, 'Unexpected study')
    news = name == 'quantity'
    docs = read(PREP / (name + '.pool.json'))
    rows = read(PREP / (name + '.json'))
    material = read(packets.PLAN / name / 'arms.json')
    ranks = read(rescore.RANK / name / 'shortlist.json')
    ranking = read(search.SEARCH / name / 'ranking.json')
    marks = read_notes(name, material)
    if news:
        ref = {v['case']: v for v in read(q.PUBLIC / 'news_cases.json')}
        key = {x['id']: x for x in q.key_for('new')}
        require(len(key) == len(rows) == len(ref) == 700, 'Regression keys incomplete')
    else:
        key = read(PREP / 'climate.key.json')
        by_label = {}
        for binary in (True, False):
            by_label.update(groups({k: [e['pos'] for e in v['references']] for k, v in key.items()
                                    if (v['truth'] != U) == binary}))
    data = []
    for item in rows:
        k = item['id']
        arms = material[k]
        pos = {a: v['positions'] for a, v in arms.items()}
        if news:
            cid = q.rank('anon', k)[:18]
            v = ref[cid]
            panel, y = v['panel'], v['truth']
            require(y == key[k]['verdict'] and panel == key[k]['panel'] and
                    arms['O']['packet'] == k and bool(marks[k]) == (panel == 'main'),
                    'Wrong original comparison')
            old = {clean(e['answer']) for e in item['evidence']}
            judged = {a: 'o' * choice['original'] + ''.join(
                'o' if docs[i] in old else '.' for i in choice['positions']) for a, choice in arms.items()}
            detail = dict(group=v['group'], original={a: v['results'][a] for a in ('D', 'C')})
            require(panel == 'extra' or {'O', 'H', 'P'} <= marks[k].keys(), 'Incomplete main notes')
        else:
            v = key[k]
            cid, y = k.removeprefix('V-'), v['truth']
            panel = 'binary' if y != U else 'nei'
            judged, detail = annotate(v, arms, ranking[k], ranks[k])
            detail['cluster'] = by_label[k]
            discordant = ('+' in judged['H']) != ('+' in judged['P'])
            require(set(marks[k]) == ({'H', 'P'} if discordant else set()), 'Wrong disagreement notes')
        first = {a: signature(pos[a], ranks[k]) for a in ('H', 'P')}
        detail.update(same_order=pos['H'] == pos['P'], same_set=set(pos['H']) == set(pos['P']),
                      overlap=len(set(pos['H']) & set(pos['P'])), excluded=ranking[k]['excluded'])
        data.append(dict(case=cid, panel=panel, truth=y, publisher=v['publisher'], reading=marks[k],
                         chosen=judged, first=first, **detail))
    require(len({x['case'] for x in data}) == len(data), 'Duplicate pseudonyms')
    return sorted(data, key=lambda r: r['case'])


def materialize(create=False):
    result = []
    for name in STUDIES:
        result.extend(make(name))
    path = OUT / 'materials.json'
    if create:
        put(path, result)
    require(read(path) == result, 'Released material mapping changed')
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    records = materialize(cli.parse_args().create)
    print(Counter(x['panel'] for x in records))
