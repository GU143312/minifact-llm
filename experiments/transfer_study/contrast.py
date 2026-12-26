"""A paired diagnostic on the REAL test revision subset only, never treated as news."""
from collections import Counter, defaultdict
import json
from direct_study.common import T, F, U, digest, object_sha, require
from direct_study.external import clean, cue, narrative, statement_reason
from direct_study.overlap import words
from transfer_study.materials import VIT

LABELS = {'SUPPORTS':T,'REFUTES':F,'NOT ENOUGH INFO':U}
TYPES = ('numeric','other','missing')


def difference(a,b):
    x,y = words(a),words(b)
    if x==y:
        return None
    left = 0
    while left<min(len(x),len(y)) and x[left]==y[left]:
        left += 1
    tail = 0
    while tail<min(len(x),len(y))-left and x[-tail-1]==y[-tail-1]:
        tail += 1
    common = left+tail
    dx,dy = x[left:len(x)-tail],y[left:len(y)-tail]
    numeric = bool(dx and dy and all(w.isdigit() for w in dx+dy))
    return dict(common=common,largest=max(len(x),len(y)),change=max(len(dx),len(dy)),numeric=numeric)


def eligible(group):
    if len(group)!=2:
        return None
    truth = {LABELS[r['label']] for r in group}
    if truth not in ({T,F},{T,U}):
        return None
    text, page = clean(group[0]['claim']), clean(group[0]['page'])
    if not page or statement_reason(text) or cue(page):
        return None
    a,b = [clean(r['evidence']) for r in group]
    if any(cue(s) or not 5<=len(s.split())<=110 for s in (a,b)):
        return None
    delta = difference(a,b)
    if not delta or 2*delta['common']<delta['largest'] or delta['change']>(12 if U in truth else 5):
        return None
    kind = 'missing' if U in truth else 'numeric' if delta['numeric'] else 'other'
    revision = group[0]['wiki_revision_id']
    unit = digest('revision/'+revision+'/'+page+'/'+text)
    return (unit,text,page,revision,(a,b),group,delta,kind)


def construct(index,info):
    groups = defaultdict(list)
    freq, seen = Counter(),set()
    with (VIT/'test.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            if not line.strip():
                continue
            r = json.loads(line)
            ident = r['unique_id']
            require(ident and ident not in seen and r['label'] in LABELS,'Unrecognized test row')
            seen.add(ident)
            if r['revision_type']!='real':
                continue
            freq[r['label']] += 1
            groups[(r['page'],r['claim'],r['wiki_revision_id'])].append(r)
    require(len(seen)==55197 and freq=={'SUPPORTS':17306,'REFUTES':9907,'NOT ENOUGH INFO':7268},
            'Unexpected VitaminC split')
    pools = defaultdict(list)
    for records in groups.values():
        pair = eligible(records)
        if pair:
            pools[pair[-1]].append(pair)
    result, pages, revisions = [],set(),set()
    diag = dict(raw=len(seen),real=freq,unique_groups=len(groups),filtered_pairs={},taken={})
    for kind in TYPES:
        diag['filtered_pairs'][kind] = len(pools[kind])
        count = Counter()
        for unit,claim,title,rev,answers,items,delta,_ in sorted(pools[kind],key=lambda item:item[0]):
            name = tuple(words(title))
            if name in pages or rev in revisions:
                count['existing_page_or_revision'] += 1
                continue
            bad = index.reason(claim,snippets=answers)
            if bad:
                count[bad] += 1
                continue
            pages.add(name)
            revisions.add(rev)
            index.add(claim,snippets=answers)
            for r,a in zip(items,answers):
                # Both sides show exactly the same page title to make entity references interpretable.
                result.append(narrative('vc/'+r['unique_id'],'VitaminC',LABELS[r['label']],claim,
                                        [title+' — '+a],event=unit,change=delta,kind=kind,
                                        revision=rev,title=title,original=object_sha(r)))
            count['selected'] += 1
            if count['selected']==100:
                break
        require(count['selected']==100, 'Insufficient controlled pairs for '+kind)
        diag['taken'][kind] = count
    require(len(result)==600 and len(pages)==len(revisions)==300, 'Missing contrast pairs')
    info['contrast'] = diag
    return result
