"""Standalone overview with aggregate counts and uncertainty. No private paths or records."""
import argparse
import json
from .core import OUT, CODE, read, require


def compact(public,dev):
    data=public['news']
    ref=public['transfer']
    first=data['main']
    extra=data['extra']
    whole=public['science']
    audit=data['audit']
    coverage=public['coverage']
    conditions=public['pool80']
    def by(tag,name):
        return {**tag['overall']['methods'],**ref[name]['methods']}
    def contrast(t):
        return dict(won=t.get('wins'),lost=t.get('losses'),pair=t['delta_ci95'],
               row=t['delta_ci95_per_row'],risk={k:dict(added=v['new'],removed=v['removed'],
               upper=v['net_upper95_iid']) for k,v in t['risk_changes'].items()})
    def differences(tag,name):
        return {k:contrast(v['pair']) for k,v in {**tag['vs_D'],**ref[name]['vs_D']}.items()}
    methods={}
    for m,stats in by(first,'balanced').items():
        stats2=by(extra,'risk')[m]
        note=ref['supplement'] if m in ref['balanced']['methods'] else audit
        panel=note['source'] if 'source' in note else note['original']
        initial=panel['start']['methods'][m]
        updated=panel['end']['methods'][m]
        def backed(where):
            return where['subsets']['agrees']['methods'][m]['correct']
        methods[m]=dict(main=[stats[k] for k in ('correct','strict','missed','fp')],
                 risk=[stats2['strict'],stats2['missed']],
                 skipped=[stats[k] for k in ('abstain','invalid')],
                 before=[initial['correct'],backed(coverage['first'])],
                 after=[updated['correct'],backed(coverage['end'])],
                 changes=[panel['change'][m][k] for k in ('wins','losses')],
                 floor=public['minimum_changes']['balanced'][m]['changes'])
    b=dev['legacy']['all']
    structure=[[b['reference']['captured'],b['facts']],[b['reference']['atomic'],b['facts']],
               [b['reference']['intact'],b['facts']],[b['preserved'],b['qualifiers']],
               [b['spans']['located'],b['spans']['proposed']]]
    levels=dev['development']['nested']
    nested={m:[levels[k]['methods'][m]['correct'] for k in ('91','59','37')]
            for m in levels['91']['methods']}
    check={}
    for m,d in whole['removal']['removed'].items():
        a=d['original_correct']
        check[m]=[a['n'],d['sham_unknown'],a['unknown'],d['gap_only_unknown'],d['sham_only_unknown']]
    order=('S','R','U','A')
    readings=[[p.get(v,0) for v in order] for p in (
                     audit['first'],conditions['distribution'],audit['end'])]
    require(all(sum(q)==80 for q in readings),'Audit denominator mismatch')
    older=dev['snopes']
    archive={}
    for m,y in older['balanced']['methods'].items():
        a=older['risk']['methods'][m]
        archive[m]=[y['correct'],y['strict'],y['missed'],y['fp'],a['strict'],a['missed']]
    diff=older['contrast']['A1']['pair']
    repaired=older['errors']['old_insufficient']['methods']['K']['correct']
    return dict(bounds=public['hard_votes'],archive=archive,oldShift=[diff['wins'],diff['losses'],repaired],
                methods=methods,cis=differences(first,'balanced'),risks=differences(extra,'risk'),
        structure=structure,focus=coverage['focus']['status'],nested=nested,
        readings=readings,coverage=whole['position']['coverage'],control=check,
        both={k:v['both_correct'] for k,v in public['question']['opposed']['after'].items()},
        extraction=first['retrieval']['different_packet']['diverse_target'],
        cited=whole['position']['citation'])


def render(public,dev):
    s=json.dumps(compact(public,dev),ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True)
    require(all(c not in s for c in '<>&'),'Unexpected data string')
    template=(CODE/'overview.html').read_text(encoding='utf8')
    require(template.count('__NUMBERS__')==1,'Wrong overview template')
    return template.replace('__NUMBERS__',s)


def build(create=False):
    from .release import write
    payload=render(read(OUT/'external.json'),read(OUT/'development.json')).encode('utf-8')
    return write(OUT/'comparison.html',payload,create)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(build(cli.parse_args().create))
