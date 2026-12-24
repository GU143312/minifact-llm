"""Curate external binary records. No queries to publisher sites or model APIs."""
import csv
import html
import json
import math
import re
from collections import Counter
from zipfile import ZipFile

from direct_study.common import F, QUESTION, RAW, T, digest, require
from direct_study.overlap import terms, words
from scripts.build_improvement_data import explicit_verdict
from scripts.select_news_structure_validation import article

SIGNALS = re.compile(
    r'\b(?:politifact|truth[\W_]*o[\W_]*meter|snopes|factcheck|fact[\W_]*checker|verdict|'
    r'true|false|misleading|pants[\W_]*(?:on[\W_]*)?fire|hoax|our ruling|'
    r'we (?:give|award|rate|rated|score|judge|ruled)|weighing (?:all|the)|'
    r'correctly stated|our rating|mostly accurate|we find (?:that )?(?:this|the) (?:claim|statement)|'
    r'(?:this|the|that|his|her) (?:claim|statement|assertion) (?:is|was|seems) '
    r'(?:accurate|inaccurate|correct|incorrect|right|wrong|a lie)|on (?:our|the) scale|'
    r'pinocchios?|rating|ratings|rated|ruling|we checked|(?:in)?accurate(?:ly)?|wrong|right|'
    r'(?:in)?correct(?:ly)?|untrue|baseless|unfounded|bogus|css|font-size|font-family|pants|'
    r'mostly|our conclusion|we rule|exaggerates?|fake|ridiculous|lie|lied|unsubstantiated|'
    r'debunk(?:s|ed)?|exaggerated|unproven|truth|half[- ]truth|veracity)\b|'
    r'background:|<\w+\b[^>]*>|;\s*\}|'
    r'www\.|https?://|\.com/|<\|(?:im_start|im_end)\|>|[\w.-]+@[\w.-]+', re.I)
CLEAN_LABELS = {'true': T, 'correct': T, 'false': F, 'incorrect': F}


def clean(s):
    v = html.unescape(s or '').replace('\u200b', '').replace('\ufeff', '').strip()
    if len(v) >= 2 and v.startswith('"') and v.endswith('"') and '""' in v:
        v = v[1:-1].replace('""', '"')
    return ' '.join(v.split())


def cue(text):
    return bool(SIGNALS.search(text) or explicit_verdict(text))


def statement_reason(s):
    if not 5 <= len(s.split()) <= 65 or len(terms(s)) < 3:
        return 'claim_length'
    if cue(s):
        return 'claim_verdict_or_link'
    return None


def narrative(code, source, label, text, answers, url='', speaker=None, **extra):
    return dict(code=code, source=source, label=label, text=text, answers=answers, article=url,
                context={'speaker': speaker} if speaker else {}, extra=extra,
                evidence=[dict(question=QUESTION, answer=a) for a in answers])


def liar(original, prior, log):
    """Use the original text to undo CSV escaping. Only the PLUS justifications are new."""
    seen, train, external = set(), [], []
    with ZipFile(original) as archive:
        for split, filename in [('train', 'train'), ('val', 'valid'), ('test', 'test')]:
            counter = log.setdefault('liar_' + split, Counter())
            rows = [r for r in csv.reader(archive.read(filename+'.tsv').decode('utf8').split('\n'),
                                         delimiter='\t', quoting=csv.QUOTE_NONE) if r]
            canonical = {r[0]: r for r in rows}
            v2 = RAW / 'LIAR-PLUS/dataset/jsonl' / (split+'2.jsonl')
            other = [json.loads(line) for line in v2.read_bytes().split(b'\n') if line.strip()]
            v1 = RAW / 'LIAR-PLUS-v1/dataset' / (filename+'.tsv')
            data = [s.split('\t') for s in v1.read_bytes().decode('utf8').split('\n') if s.strip()]
            require(len(data) == len(rows) == len(canonical) == len(other), 'Inconsistent LIAR counts')
            diag = Counter()
            for rec, second in zip(data, other):
                require(len(rec) == 15 and rec[0] == second['json_file_id'] and rec[1] == second['label']
                        and words(rec[2]) == words(second['claim']), 'Version key mismatch')
                diag['total'] += 1
                for kind, body in [('v1', rec[-1]), ('v2', second['justification'])]:
                    diag[kind + '_overlap_ge_2'] += int(len(terms(rec[2]) & terms(clean(body))) >= 2)
                    diag[kind + '_empty'] += int(not clean(body))
            log['alignment_' + split] = diag
            for record in data:
                ident = record[0]
                raw = canonical[ident]
                require(ident not in seen and raw[1] == record[1]
                        and words(raw[2]) == words(record[2]), 'Inconsistent LIAR key, rating or claim')
                seen.add(ident)
                if raw[1] not in ('true', 'false'):
                    counter['non_endpoint'] += 1
                    continue
                text = clean(raw[2])
                answer = clean(record[-1])
                reason = statement_reason(text)
                if not reason and (not 22 <= len(answer.split()) <= 240 or len(answer) > 1650):
                    reason = 'evidence_length'
                if not reason and cue(answer):
                    reason = 'evidence_verdict_or_link'
                if not reason and (len(terms(answer) - terms(text)) < 6
                                   or len(terms(answer) & terms(text)) < 2):
                    reason = 'little_additional_content_or_no_overlap'
                if not reason and (old := prior.reason(text, snippets=[answer])):
                    reason = 'prior_' + old
                if reason:
                    counter[reason] += 1
                    continue
                speaker = clean(raw[4]).replace('-', ' ')
                if cue(speaker):
                    counter['speaker_link'] += 1
                    continue
                item = narrative('liar/' + ident, 'LIAR-PLUS', CLEAN_LABELS[raw[1]], text,
                                 [answer], speaker=speaker, split=split)
                (train if split == 'train' else external).append(item)
                counter['eligible'] += 1
    require(len(seen) == 12836, 'LIAR cross-check incomplete')
    return train, external


def retrieve(claim, docs, limit=3):
    """BM25 within the supplied candidate pool. Never align the authors' ragged scores by position."""
    keys = terms(claim)
    seq = [words(doc) for doc in docs]
    # Compute DF on the unfiltered candidate pool, once per question.
    df = Counter(t for row in seq for t in keys.intersection(row))
    mean = sum(map(len, seq)) / max(1, len(seq))
    if mean == 0:
        return []
    idf = {t: math.log(1 + (len(seq) - n + .5) / (n + .5)) for t, n in df.items()}
    candidates = []
    for i, (doc, row) in enumerate(zip(docs, seq)):
        matches = sorted(keys.intersection(row))
        if len(matches) < 2 or len(row) < 16 or len(row) > 112 or len(doc) > 770:
            continue
        text = clean(doc)
        if cue(text) or len(terms(text) - keys) < 5:
            continue
        tf = Counter(row)
        norm = 1.2 * (.25 + .75*len(row)/mean)
        bm = math.fsum(idf[t] * 2.2 * tf[t] / (tf[t]+norm) for t in matches)
        candidates.append((-bm, digest(text), i, text))
    selected = []
    for _, _, i, text in sorted(candidates):
        token = terms(text)
        if any(len(token & terms(s)) >= .65 * len(token | terms(s)) for _, s in selected):
            continue
        selected.append((i, text))
        if len(selected) == limit:
            break
    return selected


def quantemp(prior, log):
    folder = RAW / 'QuanTemp/data'
    claims = json.loads((folder/'raw_data/test_claims_quantemp.json').read_bytes())
    with ZipFile(folder/'bm25_scored_evidence/bm25_top_100_claimdecomp.json.zip') as z:
        with z.open('bm25_top_100_claimdecomp.json') as f:
            retrieval = json.load(f)
    require(len(claims) == len(retrieval) == 2495, 'Unexpected QuanTemp size')
    counter, result = log.setdefault('quantemp', Counter()), []
    log['quantemp_scoring'] = dict(unaligned=sum(len(h['scores']) != len(h['docs']) for h in retrieval),
                                   queries=len(claims), scores_used=0)
    for i, (raw, hits) in enumerate(zip(claims, retrieval)):
        require(i == hits['query_id'] and raw['claim'] == hits['claim'] and raw['lang'] == 'en'
                and len(hits['docs']) == len(hits['doc_id']), 'Broken QuanTemp join')
        label = CLEAN_LABELS.get(raw['label_original'].casefold().strip().strip('.!'))
        if label is None or CLEAN_LABELS.get(raw['label'].lower()) != label:
            counter['non_endpoint_or_disagreement'] += 1
            continue
        text = clean(raw['claim'])
        key = article(raw['url'])
        reason = statement_reason(text) or prior.reason(text, key)
        if reason:
            counter[reason] += 1
            continue
        chosen = retrieve(text, hits['docs'])
        answers = [s for j, s in chosen]
        if len(answers) < 2 or len(set.union(*(set(terms(a)) for a in answers)) & terms(text)) < 3:
            counter['thin_retrieval'] += 1
            continue
        if prior.reason(text, key, answers):
            counter['shared_passage'] += 1
            continue
        counter['eligible'] += 1
        result.append(narrative(f'qt/{i}', 'QuanTemp', label, text, answers, key,
                                taxonomy=raw['taxonomy_label'].strip(),
                                docs=[hits['doc_id'][j] for j, _ in chosen]))
    return result
