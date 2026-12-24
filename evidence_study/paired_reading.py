"""Join two sealed single-Agent readings to paired predictions without exposing any text."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
import re

from direct_study.boundary import bind, stamp
from direct_study.common import F, T, U, read, require, sha
from direct_study.metrics import counts
from evidence_study import reading, supplement
from evidence_study.annual_trial import same
from evidence_study.audit import LABELS, TAGS
from evidence_study.base import PUBLIC
from evidence_study.supplement_score import verify

ROWS = PUBLIC/'reading_cases.json'
OUT = PUBLIC/'reading_metrics.json'
PRIOR = PUBLIC/'news_cases.json'
PAIR = PUBLIC/'supplement_cases.json'
# Exploratory flags noticed while reading blinded items. Do not change the registered denominators.
OTHER_LANGUAGE = frozenset(('V292', 'V326'))
CUES = re.compile(r'(?:^no,\s|\b(?:wrongly|misperceptions?|falsely|debunk\w*|unsubstantiated|'
                  r'baseless|hoax\w*|misinform\w*|misleading\w*|misrepresent\w*|misconception\w*|'
                  r'fact[- ]?check\w*|untrue|incorrectly|inaccurate\w*|fabricated|unfounded|doctored)\b)',re.I)
NAMES = {T:'T', F:'F', U:'U', None:'invalid'}
TRANSITIONS = ('retained','gained','not_supported','lost')


def join():
    reading.prepare()
    reading.seal('more')
    prior, extra = {}, {}
    for mode, dst in (('raw',prior), ('more',extra)):
        path = reading.DIR/mode
        ids = read(path/'private.json')
        marks = read(path/'notes.json')
        for packet in read(path/'blind.json'):
            tag = packet['id']
            r = marks[tag]
            offset = packet['original']
            dst[ids[tag]] = dict(v=r['relation'], issue=r['focus'],
                                 added=any(i>offset for i in r['evidence']),
                                 cue=any(CUES.search(s) for s in packet['evidence'][offset:]),
                                 language=tag in OTHER_LANGUAGE)
    require(set(extra)<=set(prior),'More cases outside original set')
    out = []
    for k,p in sorted(prior.items()):
        a = extra.get(k)
        out.append(dict(case=k, before=p['v'], point=p['issue'], after=a['v'] if a else None,
                        new_point=a['issue'] if a else None, cites_new=bool(a and a['added']),
                        possible_cue=bool(a and a['cue']), language_flag=p['language']))
    return out


def combine(rows,base,paired):
    verify(paired,base)
    lookup = {x['case']:x for x in paired if x['panel']=='main'}
    before = {x['case']:x for x in base}
    require(len(lookup)==len(rows)==len({x['case'] for x in rows})==400 and
            set(lookup)=={x['case'] for x in rows},'Unexpected readings')
    evidence = []
    for r in rows:
        x = lookup[r['case']]
        require(set(r)=={'case','before','point','after','new_point','cites_new','possible_cue','language_flag'}
                and all(type(r[k]) is bool for k in ('cites_new','possible_cue','language_flag'))
                and r['before'] in tuple(LABELS) and r['point'] in tuple(TAGS)
                and ((x['n'] and r['after'] in tuple(LABELS) and r['new_point'] in tuple(TAGS))
                     or (not x['n'] and r['after'] is None and r['new_point'] is None and
                         not r['possible_cue'] and not r['cites_new'])),'Mismatched reading')
        evidence.append(dict(**r,truth=x['truth'],results=before[r['case']]['results'],
                             outputs=x['outputs'],end=r['after'] or r['before']))
    require(sum(r['language_flag'] for r in rows)==2 and sum(bool(r['after']) for r in rows)==258,
            'Changed sensitivity counts')
    return evidence


def tally(rows,what):
    c = Counter(r[what] for r in rows)
    return dict(n=len(rows),**{v:c[v] for v in LABELS})


def group(rows):
    return dict(n=len(rows),original=tally(rows,'before'),final=tally(rows,'end'),
                transitions={k:tally([r for r in rows if r['before']==k],'end') for k in LABELS},
                original_focus={k:tally([r for r in rows if r['point']==k],'before') for k in TAGS},
                final_focus={k:tally([r for r in rows if (r['new_point'] or r['point'])==k],'end') for k in TAGS})


def flag(r,symbol):
    return {(True,True):'retained', (False,True):'gained',
            (False,False):'not_supported',(True,False):'lost'}[r['before']==symbol,r['end']==symbol]


def outcomes(rows,model):
    c = Counter(NAMES[r['outputs'][model]['full']] for r in rows)
    return dict(n=len(rows),**{v:c[v] for v in NAMES.values()})


def response(rows,model,ref='S'):
    """Exclude non-additions from trajectories. In the R table 'not_supported' means no R either time."""
    affected = [r for r in rows if r['after']]
    groups = {}
    for key in TRANSITIONS:
        part = [r for r in affected if flag(r,ref)==key]
        cited = [r for r in part if r['cites_new']]
        groups[key] = dict(**outcomes(part,model),cites_new=outcomes(cited,model))
    return dict(total=len(rows),no_new=len(rows)-len(affected),affected=outcomes(affected,model),
                before=tally(rows,'before'),affected_before=tally(affected,'before'),
                affected_after=tally(affected,'end'),target=ref,changes=groups)


def breakdown(rows,model):
    stats = {}
    for truth,ref in ((T,'S'),(F,'R')):
        y = [r for r in rows if r['truth']==truth]
        stats[NAMES[truth]] = {}
        for raw in NAMES:
            subset = [r for r in y if r['outputs'][model]['raw']==raw]
            stats[NAMES[truth]][NAMES[raw]] = response(subset,model,ref)
    return stats


def sensitivity(rows):
    y = [r['truth'] for r in rows]
    return dict(n=len(y),original={k:counts(y,[r['results'][k] for r in rows]) for k in 'DCPMLAVGB'},
                supplemented={k:counts(y,[r['outputs'][k]['full'] for r in rows]) for k in 'DC'},
                original_C_rejected=response([r for r in rows if r['truth']==T
                                                and r['outputs']['C']['raw']==F],'C'))


def summary(rows,base,paired):
    values = combine(rows,base,paired)
    take = lambda t:[r for r in values if r['truth']==t]
    affected = [r for r in values if r['after']]
    focus = [r for r in take(T) if r['outputs']['C']['raw']==F]
    require(len(focus)==79 and sum(bool(r['after']) for r in focus)==50,'Main subgroup drift')
    return dict(scope='same_agent_sequential_masked_readings',human=0,unique=400,repeated=len(affected),
                all=group(values),affected=group(affected),
                by_reference={NAMES[t]:group(take(t)) for t in (T,F)},C_rejected_true=group(focus),
                responses={m:breakdown(values,m) for m in 'CD'},
                sensitivity={key:sensitivity([r for r in values if not r[key]])
                             for key in ('language_flag','possible_cue')})


def replay_public():
    return same(OUT,summary(read(ROWS),read(PRIOR),read(PAIR)))


def release(create=False):
    values = join()
    records = [reading.DIR/m/'notes.lock.json' for m in ('raw','more')]
    stamps = [datetime.fromisoformat(read(p)['utc']) for p in records+[supplement.DIR/'score.lock.json']]
    require(stamps[0]<stamps[1]<stamps[2],'Both readings must precede release')
    require(sha(PAIR)==read(supplement.DIR/'score.lock.json')['cases'],'Supplement changed')
    return stamp(reading.DIR/'joined.lock.json',dict(bindings=bind([*reading.FILES,
                    'evidence_study/paired_reading.py','evidence_study/supplement_score.py']),
                 ratings=[sha(p) for p in records], news=sha(PRIOR), supplement=sha(PAIR),
                 cases=same(ROWS,values,create),
                 metrics=same(OUT,summary(values,read(PRIOR),read(PAIR)),create)),create)


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=('release','verify','public'))
    mode = p.parse_args().mode
    print(replay_public() if mode=='public' else release(mode=='release'))
