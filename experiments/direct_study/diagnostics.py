"""Negative controls on development only. Never feed these predictions into selection."""
from collections import Counter
import math
import re

from accuracy_study.design import counts
from direct_study.boundary import recorded
from direct_study.common import BASE, F, T, U, inputs, put, read, require, sha
from direct_study.contest import align
from direct_study.features import direct
from direct_study.readings import TOKENS


def lexical(row, view):
    text = (row['text'] if view == 'statement' else
            ' '.join(e['question']+' '+e['answer'] for e in row['evidence']))
    seq = re.findall(r'[a-z]+|[0-9]+|[?!.,%]',text.casefold())
    seq = ['#' if s.isdigit() else s for s in seq]
    return set(seq + [a+'_'+b for a,b in zip(seq,seq[1:])])


def naive(train, truth, dev, view):
    # A deliberately weak presence-only language baseline. No speaker/label-history metadata.
    token_rows = [lexical(r,view) for r in train]
    a,b = [Counter(t for ts,y in zip(token_rows,truth) if y==target for t in ts) for target in (T,F)]
    require(truth.count(T)==truth.count(F)>0, 'Unbalanced negative control')
    score = {k:math.log((a[k]+1)/(b[k]+1)) for k in sorted(set(a)|set(b)) if a[k]+b[k]>=4}
    out = []
    for r in dev:
        v = math.fsum(score.get(k,0.) for k in sorted(lexical(r,view)))
        out.append(T if v>0 else F if v<0 else U)
    return out,len(score)


def ties(stage, signal, index):
    records = list(recorded(stage,signal)['cases'].values())
    labels, tie, other = Counter(), Counter(), 0
    valid = []
    for i in index:
        case = records[i]
        if signal=='D':
            r = case['readings']['D']
            lp = r['first_label_lp']
            labels['invalid'] += r['verdict'] is None
            labels['different'] += direct(lp)!=r['verdict']
            if r['verdict'] in (T,F) and r['label_lp'] is not None:
                valid.append(r['label_lp'])
        else:
            lp = case['lp']
            ids = read(BASE/stage/signal/'session.json')['label_ids']
            other += case['top_id'] not in ids.values()
        winning = [k for k in TOKENS if lp[k] == max(lp.values())]
        if len(winning)>1:
            tie['='.join(winning)] += 1
    return dict(n=len(index),ties=dict(tie), D_fields=dict(labels), outside_labels_top=other if signal!='D' else None,
                generated_binary_tokens=len(valid), mean_binary_label_logprob=math.fsum(valid)/len(valid) if valid else None)


def compute():
    # The development comparison is sealed before opening any labels for diagnostics.
    choice = read(BASE/'choice.json')
    family = choice['family']
    root = BASE/'development'/family
    comparison = read(root/'comparison.json')
    require(comparison['winner']==choice['winner'] and
            comparison['predictions_sha256'] == sha(root/'dev.json'), 'Complete development and selection first')
    signals = read(root/'protocol.json')['signals']
    data = {}
    for stage in ('fit','dev'):
        rows = inputs(stage)
        ids = [r['id'] for r in rows]
        panel,gold = align(stage,ids)
        data[stage] = rows,panel,gold
    result = {}
    for name in ('av','liar'):
        batches = {}
        for st,(rows,panel,truth) in data.items():
            ix = [i for i,p in enumerate(panel) if p==name]
            batches[st] = [rows[i] for i in ix],[truth[i] for i in ix],ix
        fit,y,_ = batches['fit']
        dev,z,idx = batches['dev']
        artifact = {}
        for view in ('statement','evidence'):
            v,n = naive(fit,y,dev,view)
            artifact[view] = dict(**counts(z,v),vocabulary=n)
        result[name] = dict(lexical=artifact,
                            readers={s:ties('dev',s,idx) for s in signals if s!='NLI'})
    return dict(choice_sha256=sha(BASE/'choice.json'),eligibility=False, dev=result)


if __name__ == '__main__':
    out = compute()
    print(put(BASE/'development/diagnostics.json',out))
    for name,entry in out['dev'].items():
        print(name,{v:r['correct'] for v,r in entry['lexical'].items()})
