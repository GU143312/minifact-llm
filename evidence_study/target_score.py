"""Descriptive comparisons after sealing ratings with predictions hidden.

The same reader has seen earlier materials. These judgments are not a new gold standard.
"""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime

from direct_study.boundary import bind, stamp
from direct_study.common import F, T, U, read, require, sha
from direct_study.metrics import counts, risk_only
from evidence_study import targets as study
from evidence_study.annual_trial import same
from evidence_study.audit import LABELS, TAGS
from evidence_study.paired_reading import combine, PRIOR, ROWS, PAIR, NAMES

GROUPS = dict(rejected=79,same_type=72,correct=72,approved=30,screened=24,previous=5)
SKIP = '1ada938bc6a0f14855'
SOURCES = [*study.FILES, 'evidence_study/target_score.py', 'evidence_study/supplement_score.py',
           'direct_study/metrics.py', 'accuracy_study/design.py']


def project():
    mapping = read(study.DIR/'index.private.json')
    votes = read(study.DIR/'ratings.private.json')
    rows = []
    for packet in study.packets():
        idx = packet['id']
        k = mapping[idx]['case']
        vote = votes[idx]
        skip = k == SKIP
        require(skip == ('未作判断' in vote['why']), 'Changed exclusion')
        sample = packet['passages']
        rows.append(dict(**mapping[idx],skipped=skip,passage_count=len(sample),
                         clipped=any(p['clipped'] for p in sample),
                         **{name:(None if skip else vote[name]) for name in ('target','relation','focus')}))
    return sorted(rows,key=lambda x:x['case'])


def join(rows,base,marks,paired):
    readings = {r['case']:r for r in combine(marks,base,paired)}
    lookup = {r['case']:r for r in base}
    # Recreate the allocation using the disclosed screening flags. Private text is only
    # needed to independently re-run the regular expression, as done by study.seal().
    flagged = {r['case'] for r in rows if 'screened' in r['groups']}
    proxy = {k:{'text':('No, X' if k in flagged else 'X')} for k in lookup}
    expected = {v['case']:v['groups'] for v in study.allocate(base,proxy,readings.values()).values()}
    require(len(rows)==len(expected)==202 and {v['case'] for v in rows}==expected.keys()
            and SKIP in expected and expected[SKIP]==['correct'],'Excerpt roster drift')
    joined = []
    for r in rows:
        key = r['case']
        item = lookup[key]
        require(set(r)=={'case','groups','target','relation','focus','skipped','clipped','passage_count'}
                and expected[key]==r['groups'] and type(r['clipped']) is bool
                and type(r['passage_count']) is int and 1<=r['passage_count']<=5
                and r['skipped'] is (key==SKIP),'Unexpected disclosure or framing')
        values = (r['target'],r['relation'],r['focus'])
        require(values==(None,None,None) if r['skipped'] else
                r['target'] in tuple(study.ROLES) and r['relation'] in tuple(LABELS)
                and r['focus'] in tuple(TAGS),'Invalid excerpt assessment')
        info = readings.get(key,{})
        joined.append(dict(**r,panel=item['panel'],truth=item['truth'],topic=item['group'],
                           pred=item['results']['C'],before=info.get('before'),end=info.get('end'),
                           after=info.get('outputs',{}).get('C',{}).get('full')))
    return joined


def tally(rows,field,keys):
    c = Counter(r[field] for r in rows)
    require(set(c)<=set(keys), 'Unexpected category')
    return {k:c[k] for k in keys}


def flags(rows):
    """S/R sufficient, I missing and A ambiguous. S/R refer to input wording throughout."""
    eligible = [r for r in rows if not r['skipped']]
    selected = [r for r in eligible if r['target']=='O']
    contradict = [r for r in selected if r['relation']=='R']
    numeric = [r for r in contradict if r['focus'] in ('N','U','Y')]
    return dict(frame=len(rows),n=len(eligible),clipped=sum(r['clipped'] for r in eligible),
                targets=tally(eligible,'target',study.ROLES),relations=tally(eligible,'relation',LABELS),
                cross={v:tally([r for r in eligible if r['target']==v],'relation',LABELS) for v in study.ROLES},
                same_target_focus={k:tally([r for r in selected if r['relation']==k],'focus',TAGS)
                                   for k in LABELS},
                numeric_conflicts=len(numeric),
                panels=Counter(r['panel'] for r in eligible),
                topics=Counter(r['topic'] for r in eligible),
                verdicts={NAMES[t]:Counter(NAMES[r['pred']] for r in eligible if r['truth']==t)
                          for t in (T,F)})


def trajectory(rows,ref):
    require(all(r['before'] and r['end'] for r in rows),'Missing earlier reading')
    def outcome(batch):
        return dict(n=len(batch),predictions=Counter(NAMES[r['after']] for r in batch),
                    by_original=tally(batch,'before',LABELS),by_supplement=tally(batch,'end',LABELS),
                    new=sum(r['before']!=ref and r['end']==ref for r in batch),
                    lost=sum(r['before']==ref and r['end']!=ref for r in batch),
                    still_missing=sum(r['before']!=ref and r['end']!=ref for r in batch))
    exact = [r for r in rows if r['target']=='O']
    return dict(reference=ref,all=outcome(rows),same=outcome(exact),
                aligned=outcome([r for r in rows if r['relation']==ref]),
                same_aligned=outcome([r for r in exact if r['relation']==ref]),
                by_after={NAMES[p]:flags([r for r in rows if r['after']==p]) for p in (T,F,U,None)})


def balanced(subsets):
    # Drop only the rank-matched peer of the unassessed control, within its assigned topic.
    paired = dict(same_type=[],correct=[])
    topics = set(x['topic'] for x in subsets['correct'])
    for topic in sorted(topics):
        def group(which):
            return sorted((r for r in subsets[which] if r['topic']==topic),
                          key=lambda x:study.order('same_type',x['case']))
        for left,right in zip(group('same_type'),group('correct'),strict=True):
            if not left['skipped'] and not right['skipped']:
                paired['same_type'].append(left)
                paired['correct'].append(right)
    a,b = (flags(v) for v in paired.values())
    require(a['n']==b['n']==71 and a['topics']==b['topics'],'Unbalanced comparison')
    for result,batch in ((a,paired['same_type']),(b,paired['correct'])):
        result['coverage'] = trajectory(batch,'S')['all']
        result['source_support'] = trajectory(batch,'S')['aligned']
    return dict(rejected=a,correct=b)


def sensitivity(base,excluded):
    out = {}
    for panel in ('main','extra'):
        group = [x for x in base if x['panel']==panel]
        def score(rs):
            pred = [r['results']['C'] for r in rs]
            return counts([r['truth'] for r in rs],pred) if panel=='main' else risk_only(pred)
        out[panel] = dict(original=score(group),omitting_known_rebuttals=score(
            [x for x in group if x['case'] not in excluded]))
    return out


def summary(rows,base,marks,paired):
    records = join(rows,base,marks,paired)
    groups = {k:[x for x in records if k in x['groups']] for k in GROUPS}
    require({k:len(v) for k,v in groups.items()}==GROUPS,'Grouping changed')
    reversals = [x for x in records if x['target']=='P']
    return dict(status='excerpt_diagnosis_after_scoring',human=0,frame=len(records),
                rated=sum(not r['skipped'] for r in records),groups={k:flags(v) for k,v in groups.items()},
                matched=balanced(groups),
                trajectories={k:trajectory([r for r in groups[k] if not r['skipped']],ref)
                              for k,ref in [('rejected','S'),('correct','S'),('approved','R')]},
                reverse=flags(reversals),sensitivity=sensitivity(base,{r['case'] for r in reversals}))


def replay_public():
    return same(study.METRICS,summary(read(study.OUT),read(PRIOR),read(ROWS),read(PAIR)))


def release(create=False):
    seal = study.seal()
    require(datetime.fromisoformat(read(study.DIR/'plan.json')['utc'])<
            datetime.fromisoformat(read(study.DIR/'ratings.lock.json')['utc']),'Chronology')
    rows = project()
    totals = summary(rows,read(PRIOR),read(ROWS),read(PAIR))
    return stamp(study.DIR/'score.lock.json',dict(seal=seal,code=bind(SOURCES),
                 cases=same(study.OUT,rows,create),metrics=same(study.METRICS,totals,create)),create)


if __name__=='__main__':
    arg = ArgumentParser()
    arg.add_argument('mode',choices=['release','verify','public'])
    cmd = arg.parse_args().mode
    print(replay_public() if cmd=='public' else release(cmd=='release'))
