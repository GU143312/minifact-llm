"""Study agent-assisted retrieval with the 80 initial judgements kept immutable."""
import argparse
import re
from collections import Counter
from .core import (RUN, OUT, inputs, doc, sha, read, opaque, save_group, stamp, digest_code, require)


def additional(blind, first, after, docs):
    packets, records = {}, []
    by_key = {opaque(['packet', d['id']]): d for d in docs}
    seen = set()
    for i, (item, initial, revised) in enumerate(zip(blind, first, after, strict=True), 1):
        original = by_key[item['key']]
        require(item['key'] not in seen and initial['key'] == item['key'] and
                initial['i'] == revised['i'] == i, 'Misaligned blind sample')
        require(original['text'] == item['text'] and item['excerpts'] ==
                [b['answer'] for b in original['evidence']], 'Altered starting point')
        seen.add(item['key'])
        allowed = set('SRUA')
        require(initial['code'] in allowed and revised['after'] in allowed and
                revised['content'] in allowed | {'-'} and revised['comment'].strip(),
                'Unknown rating or missing rationale')
        links = revised['add']
        require(len(links) == len({v['url'] for v in links}), 'Duplicate evidence')
        for v in links:
            require(v['url'].startswith(('https://', 'http://')) and v['org'] and v['date'] and
                    v['note'].strip() and not re.search(
                        r'https?://|www\.|\b(?:verdict|mostly true|mostly false|pants on fire)\b',
                        v['note'], re.I), 'Remove explicit target hints and URLs')
        cases = {}
        if links:
            updated = doc(original['text'], original['evidence'] + [v['note'] for v in links],
                          original['context'])
            packets[updated['id']] = updated
            cases['main'] = updated['id']
        else:
            require(initial['code'] == revised['after'], 'No-evidence change to reference')
        records.append(dict(id=opaque(item['text']), number=i, original=original['id'],
                            before=initial['code'], after=revised['after'], content=revised['content'],
                            reason=initial['reason'], additions=len(links), cases=cases))
    return packets, records


def register(create=False):
    folder = RUN/'audit'
    s = read(folder/'search.lock.json')
    rating = read(folder/'blind80.rating.lock.json')
    require(s['prior'] == sha(folder/'blind80.rating.lock.json') and
            s['protocol'] == sha(OUT/'SUPPLEMENT.md') and s['choice'] == sha(RUN/'choice.lock.json') and
            rating['inputs'] == sha(folder/'blind80.lock.json') and
            rating['ratings'] == sha(folder/'notes.json') and
            read(folder/'blind80.lock.json')['blind'] == sha(folder/'blind80.json'),
            'Audit registration drift')
    packets, records = additional(read(folder/'blind80.json'), read(folder/'notes.json'),
                                  read(folder/'additions.json'), inputs('news'))
    require(len(records) == 80 and len(packets) == 73 and
            sum(r['additions'] for r in records) == 90, 'Changed supplement')
    result = save_group('enriched', packets, records, create)
    lock = stamp(RUN/'data/enriched.lock.json', dict(data=result,
            news=sha(RUN/'data/news.lock.json'), protocol=sha(folder/'search.lock.json'),
            notes=sha(folder/'additions.json'), code=digest_code('enriched.py'),
            ratings='Agent diagnosis. No revision of source labels or first-pass ratings.',
            reuse='Scores of the original packet are reused when nothing was added.'), create)
    print(lock, result['n'], result['packets'], Counter(r['after'] for r in records))
    return lock


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    register(cli.parse_args().create)
