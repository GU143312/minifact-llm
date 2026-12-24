"""Exclude previously handled statements and passages before dividing any new material."""
import json
from direct_study.overlap import words
from essential_study.history import prior,passage_hashes
from essential_study.core import inputs as previous
from .core import (OLD,RUN,BASE,ROOT,DATA,save,stamp,sha,bind,require,read,metadata,documents)

CLOSED=('news','news_retrieval','enriched','pool80','followup','bridge60','bridge140','masked',
        'twins','snopes_history','science','science_retrieval','distractor','reviewed60')
MANIFEST='8488c2a47c16122ff1a4221b2b9dfe226b6f382dcd47b92084fa72965ca163af'
PREVIOUS='bfc996d226b1783a790dc5848e3584176b1f59812dce15ab16ded190bc526986'


def block(panels=('matched',)):
    manifest=ROOT/'reports/essential_20261217/manifest.json'
    require(sha(manifest)==MANIFEST,'Prior records changed')
    ix,signature=prior()
    require(signature==PREVIOUS,'Prior exclusion mismatch')
    meta=dict(previous=signature,manifests=MANIFEST,archive={},extra={})
    for k in CLOSED:
        for d in previous(k):
            ix.add(d['text'],snippets=[v['answer'] for v in d['evidence']])
        meta['archive'][k]=sha(OLD/'data'/(k+'.lock.json'))
    pool=OLD/'data/news.pool.json'
    require(read(OLD/'data/news.lock.json')['pool']==sha(pool),'Unbound MultiFC pool')
    for r in read(pool).values():
        ix.add(r['text'],snippets=r['pool'])
    for k in panels:
        meta['extra'][k]=metadata(k)[1]
        for r in documents(k):
            ix.add(r['text'],snippets=[e['answer'] for e in r['evidence']])
    for pattern in ('evidence_20261214/quantities/*/inputs.json','retrieval_20261215/measure/*/inputs.json'):
        for p in sorted(BASE.glob(pattern)):
            meta['archive'][p.relative_to(BASE).as_posix()]=sha(p)
            for r in read(p):
                ix.add(r['text'],snippets=[v['answer'] for v in r['evidence']])
    meta['claims']=len(ix.texts)
    meta['windows']=len(ix.evidence)
    return ix,meta


def related(ix,text,passages):
    return ix.reason(text,snippets=passages)


def old_pages():
    source=BASE/'transfer_20261214/data/key.json'
    prior_records=read(source)
    pages={tuple(words(r['title'])) for r in prior_records if 'revision' in r}
    revisions={r['revision'] for r in prior_records if 'revision' in r}
    require(len(pages)==len(revisions)==300,'Changed prior control')
    from evidence_study import revision_data, caution_data
    keys={'transfer':sha(source)}
    for name,file,code,tag,rank in (
        ('revisions',DATA/'vitaminc_20261214/test.jsonl','K-','single',revision_data.rank),
        ('caution',DATA/'evidence_20261214/vitaminc/dev.jsonl','J-','item',caution_data.rank)):
        path=BASE/'evidence_20261214/quantities'/name/'inputs.json'
        ids={x['id'] for x in read(path)}
        keys[name]=sha(path)
        with file.open(encoding='utf8') as f:
            for line in f:
                r=json.loads(line)
                ident=code+rank(tag,r['unique_id'])[:18]
                if ident in ids:
                    ids.remove(ident)
                    pages.add(tuple(words(r['page'])))
                    revisions.add(r['wiki_revision_id'])
        require(not ids,'Missing old revision')
    require(len(pages)==len(revisions)==1527,'Old page set mismatch')
    return pages,revisions,keys
