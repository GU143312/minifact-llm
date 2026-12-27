"""A new eligibility stratum, no relabeling. This is the only data preparation entry."""
import argparse
from collections import Counter,defaultdict
from datetime import datetime
import re

from accuracy_study.capacity import inventory
from direct_study.boundary import bind
from direct_study.cohorts import item,upstream
from direct_study.common import (ROOT,T,F,check_packet,digest,inputs,object_sha,put,read,
                                 require,sha)
from direct_study.overlap import Index
from mechanism_study.history import DEFAULT
from qa_study.base import DATA,REPORT
from scripts.build_improvement_data import LABELS,RULES,evidence_input,evidence_projection,sample
from scripts.curate_phase1 import rejection
from scripts.select_news_structure_validation import article,history
from transfer_study.panels import DIR as OTHER

FILES = ['qa_study/'+s for s in ('__init__.py','base.py','data.py')]
FILES += ['docs/QA_DESIGN.md','docs/QA_METHOD.md','scripts/build_improvement_data.py',
          'scripts/curate_phase1.py','scripts/select_news_structure_validation.py',
          'direct_study/cohorts.py','direct_study/overlap.py','accuracy_study/capacity.py',
          'reports/mechanism_20261213/exposure.json','reports/accuracy_20261214/capacity.json',
          'reports/transfer_20261214/cohort.json','tests/test_qa_data.py']
BAD = re.compile(r'https?://|www\.|<\|(?:im_start|im_end|endoftext)\|>',re.I)


def check(i,row):
    """Use the existing historical screens, requiring the opposite review stratum explicitly."""
    require(row.get('required_reannotation') is True and row['label'] in LABELS,'Not a second-pass binary')
    cfg = dict(selection=RULES,source=dict(required_label=row['label']),manual_exclusions={})
    why = rejection(i,row,cfg)
    if why:
        return why
    if re.search(r'\bfact[ -]?check(?:ing)?\b',row['claim'],re.I):
        return 'editorial_claim_cue'
    try:
        datetime.strptime(row['claim_date'],'%d-%m-%Y')
    except (ValueError,TypeError):
        return 'invalid_date'
    return None if evidence_projection(row) else 'no_filtered_evidence'


def historical(av,audit):
    require(inventory()==read(ROOT/'reports/accuracy_20261214/capacity.json'),'Older sampling changed')
    ledger = read(DEFAULT/'exposure_indices.json')
    first = read(DEFAULT.parent/'source_isolation_selection_20261202/pool.json')
    second = read(DEFAULT.parent/'news_structure_selection_20261202/selection_pool.json')
    taken = {(v['split'],v['index']) for v in ledger}
    taken.update((v['source_split'],v['source_index']) for v in first['candidates'])
    taken.update(('dev',v['source_index']) for v in second['candidates'])
    index = Index()
    texts,urls,paths = history()
    for text in sorted(texts):
        index.add(text)
    index.articles.update(urls)
    for split,rows in av.items():
        for i,r in enumerate(rows):
            if (split,i) in taken or r.get('required_reannotation') is not True:
                answers = [a['answer'] for q in r['questions'] for a in q['answers']
                           if isinstance(a.get('answer'),str)]
                index.add(r['claim'],article(r['fact_checking_article']),answers)
    # Never load earlier answers, predictions or reserve sets. Check only the released input material.
    earlier = {s:inputs(s) for s in ('fit','dev','bridge','independent')}
    earlier['transfer'] = read(OTHER/'packets.json')
    require(object_sha(earlier['transfer'])==read(ROOT/'reports/transfer_20261214/cohort.json')['packets'],
            'Prior input hash mismatch')
    for panel in earlier.values():
        for r in panel:
            index.add(r['text'],snippets=[e['answer'] for e in r['evidence']])
    audit.update(excluded_positions=len(taken),historical_files=object_sha(paths),
                 earlier_unlabeled={k:len(v) for k,v in earlier.items()},
                 indexed_claims=len(index.texts),indexed_articles=len(index.articles),
                 indexed_passages=len(index.evidence))
    return taken,index


def eligible(av,audit):
    taken,index = historical(av,audit)
    counts,pool = {},[]
    for split,rows in av.items():
        c = counts[split] = Counter()
        for i,r in enumerate(rows):
            c['total'] += 1
            if (split,i) in taken:
                c['protected'] += 1
            elif r.get('required_reannotation') is not True:
                c['other_review_stratum'] += 1
            elif r['label'] not in LABELS:
                c['not_binary'] += 1
            else:
                c['binary_'+r['label']] += 1
                why = check(i,r)
                if why:
                    c['excluded_'+why] += 1
                    continue
                projection = evidence_input(sample(i,r,'dev',i))
                u = item(split,i,r,projection)
                u['extra']['urls'] = sorted({article(e['url']) for e in projection['evidence']})
                reason = ('link_or_delimiter' if any(BAD.search(str(u[k])) for k in ('text','evidence','context'))
                          else index.inspect(u))
                if reason:
                    c['history_'+reason] += 1
                else:
                    pool.append(u)
    unique = Index()
    chosen = []
    for r in sorted(pool,key=lambda v:digest('second/dedup/'+v['code'])):
        c = counts[r['extra']['split']]
        reason = unique.inspect(r)
        if reason:
            c['within_'+reason] += 1
        else:
            unique.include(r)
            chosen.append(r)
            c['kept_'+r['label']] += 1
    audit['by_split'] = counts
    return chosen


def split_panel(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r['extra']['split'],r['label']].append(r)
    panel = {}
    for s in sorted({k[0] for k in groups}):
        p,f = groups[s,T],groups[s,F]
        require(len(p)<=len(f),'No positive-only surplus group is registered')
        for i,r in enumerate(sorted(f,key=lambda r:digest('second/choose/'+r['code']))):
            panel[r['code']] = 'main' if i<len(p) else 'extra'
        for r in p:
            panel[r['code']] = 'main'
    require(len(panel)==len(rows) and all(r['label'] in (T,F) for r in rows),'Unknown or repeated record')
    return panel


def pack(rows):
    groups = split_panel(rows)
    entries,keys = [],[]
    for u in rows:
        code = u['code']
        sid = 'QA-'+digest('second/id/'+code)[:18]
        r = dict(id=sid,text=u['text'],context=u['context'],evidence=u['evidence'])
        check_packet(r)
        entries.append(r)
        keys.append(dict(id=sid,source=code,panel=groups[code],verdict=u['label'],
                         packet=object_sha(r),article=u['article'],**u['extra']))
    entries.sort(key=lambda r:digest('second/order/'+r['id']))
    keys.sort(key=lambda r:r['id'])
    review = []
    for label in (T,F):
        pool = [r['id'] for r in keys if r['panel']=='main' and r['verdict']==label]
        review.extend(sorted(pool,key=lambda sid:digest('second/review/'+sid))[:30])
    review.sort(key=lambda sid:digest('second/mix/'+sid))
    return entries,keys,review


def validate(entries,keys,review):
    by = {r['id']:r for r in entries}
    require(len(by)==len(entries)==len(keys)==len(set(k['id'] for k in keys))==
            len(set(k['source'] for k in keys)) and set(by)=={k['id'] for k in keys},'Input join error')
    counts = defaultdict(Counter)
    for key in keys:
        r = by[key['id']]
        check_packet(r)
        require(object_sha(r)==key['packet'] and key['urls'] and all(key['urls']) and
                key['panel'] in ('main','extra') and key['verdict'] in (T,F),'Row mismatch')
        counts[key['panel']][key['verdict']] += 1
    for split in {k['split'] for k in keys}:
        labels = Counter(k['verdict'] for k in keys if k['panel']=='main' and k['split']==split)
        require(labels[T]==labels[F],'Unbalanced upstream partition')
    require(set(counts['extra'])=={F} and len(set(review))==len(review)==60 and
            Counter(k['verdict'] for k in keys if k['panel']=='main' and k['id'] in review)=={T:30,F:30},
            'Surplus or review error')
    return dict(counts)


def build(write=False):
    audit = {}
    av = upstream()
    items = eligible(av,audit)
    entries,keys,review = pack(items)
    stats = validate(entries,keys,review)
    files = dict(packets=entries,key=keys,review=review)
    record = dict(code=bind(FILES),audit=audit,n=len(entries),labels=stats,
                  **{k:object_sha(v) for k,v in files.items()})
    if write:
        for name,values in files.items():
            put(DATA/(name+'.json'),values)
        put(DATA/'manifest.json',record)
        put(REPORT/'cohort.json',record)
    require(record==read(DATA/'manifest.json')==read(REPORT/'cohort.json') and
            all(read(DATA/(name+'.json'))==v for name,v in files.items()),'Cannot reproduce new cohort')
    print('Rebuilt',sha(DATA/'manifest.json'),stats)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    build(parser.parse_args().write)
