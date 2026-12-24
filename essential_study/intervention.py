"""Development perturbations. Do not infer natural gold labels after removing evidence."""
import argparse
from collections import Counter
from .core import (RUN, OUT, doc, opaque, persist, sha, unique, rank, read, require, inputs,
                   labels, save_group, digest_code, stamp)


def removed(material, segments):
    ranges = [[] for _ in material]
    for n, first, last in segments:
        require(type(n) == int and 1 <= n <= len(material), 'Incorrect answer')
        line = material[n-1]['answer']
        require(not first or line.count(first) == 1, 'Ambiguous start ' + first)
        start = line.index(first)
        if last:
            tail = line[start:]
            require(tail.count(last) == 1, 'Ambiguous ending ' + last)
            end = start + tail.index(last) + len(last)
        else:
            end = len(line)
        require(0 <= start < end <= len(line), 'Empty removal')
        ranges[n-1].append(dict(start_idx=start, end_idx=end, quote=line[start:end]))
    result = []
    for e, cuts in zip(material, ranges, strict=True):
        text = e['answer']
        prior = len(text)
        for r in sorted(cuts, key=lambda v: -v['start_idx']):
            a, b = r['start_idx'], r['end_idx']
            require(b <= prior and text[a:b] == r['quote'], 'Overlapping edits')
            text = text[:a] + '[…]' + text[b:]
            prior = a
        result.append({**e, 'answer': text})
    require(len(segments) > 0 and material != result, 'No change')
    return result, ranges


def twins(template):
    require(template['shell'].count('{}') == 1 and template['yes'] != template['no'] and
            all(v.strip() for v in template.values()), 'Ambiguous contrast')
    return {label: template['shell'].replace('{}', template[field]) for label, field
            in [('S', 'yes'), ('R', 'no')]}


def render(devices, source, hints):
    selected = {d['id']: d for d in source if d['level'] >= 2 and d['agent'] in ('S', 'R')}
    require(selected.keys() == hints.keys() and len(selected) == 53, 'Incomplete set of examples')
    gaps, checks, info, rows = {}, {}, [], []
    for key, r in selected.items():
        manual = hints[key]
        require(manual['kind'] in {'scope', 'direct', 'cue'} and manual['why'].strip(), 'Missing note')
        orig = devices[r['cases']['main']]
        stripped, ranges = removed(orig['evidence'], manual['segments'])
        gap = doc(orig['text'], stripped, orig['context'])
        gaps[gap['id']] = gap
        info.append(dict(id=key, original=orig['id'], cases=dict(gap=gap['id']),
                         removed=ranges, basis=manual['kind'], truth=r['agent'], clean=r['level']==3))
        if manual['pair']:
            for answer, claim in twins(manual['pair']).items():
                same = doc(claim, orig['evidence'], orig['context'])
                other = doc(claim, stripped, orig['context'])
                checks.update({same['id']: same, other['id']: other})
                rows.append(dict(id=opaque(claim), group=opaque([key]), axis=manual['pair']['axis'],
                    origin=key, truth=answer, cases=dict(main=same['id'], gap=other['id'])))
    require(len(gaps)==53 and len(rows)==82 and len(checks)==164 and
            not set(devices) & (set(gaps) | set(checks)) and not set(gaps) & set(checks),
            'Input collision')
    return ((gaps, info), (checks, sorted(rows, key=lambda r:rank('counterfactual',r['id']))))


def register(create=False):
    folder = RUN/'audit'
    prior = read(folder/'intervention.plan.json')
    require(prior['protocol']==sha(OUT/'INTERVENTION.md') and
            prior['development']==sha(RUN/'data/dev.lock.json') and
            prior['original']==sha(RUN/'results/dev.json') and
            prior['supplement']==sha(folder/'search.lock.json'), 'Changed development arm')
    data = render(unique(inputs('dev')), labels('dev'), unique(read(folder/'mask.json')))
    for tag, (packets, records) in zip(('masked', 'twins'), data, strict=True):
        result = save_group(tag, packets, records, create)
        value = stamp(RUN/'data'/(tag+'.lock.json'), dict(data=result,
                    manual=sha(folder/'mask.json'), plan=sha(folder/'intervention.plan.json'),
                    code=digest_code('intervention.py'),
                    purpose='Development diagnosis only. No natural gold after removal.'), create)
        print(tag, len(records), value, Counter(r.get('basis',r.get('axis')) for r in records))


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    register(cli.parse_args().create)
