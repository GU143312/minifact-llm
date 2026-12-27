"""Material interventions scored per original item. No rates over a case-selected audit."""
from collections import Counter

from direct_study.common import T,F,U,require

NAMES = {T:'T',F:'F',U:'U',None:'invalid'}
REF = {'S':T,'R':F}
LEVELS = ('one','single_suffices','combination','conflict')
MODELS = ('D','C')


def references(previous,current,marks):
    """The benchmark goal and the prior reading are never merged into a target."""
    out = {r['case']:dict(truth=r['truth'],panel=r['panel'],relation=r['relation'],
                           raw={m:r[m] for m in MODELS}) for r in previous if r['relation']}
    links = {r['case']:r['before'] for r in marks}
    require(len(previous)==1094 and len(out)==366 and len(current)==700 and len(links)==len(marks)==400,
            'Study frame changed')
    for r in current:
        if r['panel']=='main':
            out[r['case']] = dict(truth=r['truth'],panel='new',relation=links[r['case']],
                                  raw={m:r['results'][m] for m in MODELS})
    require(len(out)==766 and set(links)=={k for k,r in out.items() if r['panel']=='new'},'Missing reference')
    return out


def keysets(n,refs):
    """Equivalent masks need to return the same verdict, including empty and reused full sets."""
    all_ids = tuple(range(1,n+1))
    masks = dict(raw=all_ids,empty=(),swap=('other',))
    if refs:
        masks.update(cited=tuple(refs),rest=tuple(i for i in all_ids if i not in refs))
        for i in all_ids:
            masks['only_'+str(i)] = (i,)
            masks['without_'+str(i)] = tuple(j for j in all_ids if j!=i)
    return masks


def verify_record(x,frame):
    cfg = frame[x['case']]
    n,refs,single = x['n'],x['refs'],x['single']
    require(set(x)=={'case','panel','truth','n','donor','refs','relation','single','results'} and
            all(x[t]==cfg[t] for t in ('truth','panel','relation')) and
            type(n) is int and 1<=n<=8 and x['donor'] in frame and
            x['donor']!=x['case'] and frame[x['donor']]['panel']==x['panel'] and
            type(refs) is list and refs==sorted(set(refs)) and all(type(t) is int and 1<=t<=n for t in refs)
            and x['relation'] in tuple('SRIA') and bool(refs)==(x['relation'] in REF)
            and type(single) is list and len(single)==(n if refs and n>1 else 0)
            and set(single)<=set('SRIA') and set(x['results'])==set(MODELS),'Invalid intervention metadata')
    masks = keysets(n,refs)
    for m in MODELS:
        results = x['results'][m]
        require(set(results)==set(masks) and results['raw']==cfg['raw'][m] and
                set(results.values())<=set(NAMES),'Baseline or prediction drift')
        seen = {}
        for k,view in masks.items():
            require(seen.setdefault(view,results[k])==results[k],'Different verdict for identical evidence')


def level(r):
    if r['n']==1:
        return 'one'
    if ('R' if r['relation']=='S' else 'S') in r['single']:
        return 'conflict'
    return 'single_suffices' if r['relation'] in r['single'] else 'combination'


def vector(rows,m,key):
    values = Counter(r['results'][m][key] for r in rows)
    return {a:values[k] for k,a in NAMES.items()}


def response(rows,m):
    out = {}
    for view in ('empty','swap'):
        def changes(y):
            c = Counter((NAMES[r['results'][m]['raw']],NAMES[r['results'][m][view]])
                        for r in rows if r['truth']==y)
            return {a:{b:c[a,b] for b in NAMES.values()} for a in NAMES.values()}
        out[view] = dict(**vector(rows,m,view),same=sum(r['results'][m]['raw']==r['results'][m][view]
                            for r in rows),flow={NAMES[y]:changes(y) for y in (T,F)})
    return dict(n=len(rows),raw=vector(rows,m,'raw'),**out)


def pieces(rows,m):
    """Count four possible model patterns, without crediting a lucky guess as an explained answer."""
    cells = Counter()
    for r in rows:
        p = r['results'][m]
        y = REF[r['relation']]
        single = [p['only_'+str(i)] for i in range(1,r['n']+1)]
        inc = {i+1 for i,v in enumerate(single) if v==y}
        deltas = {i for i in range(1,r['n']+1) if p['without_'+str(i)]==y}
        singles = r['single'] if r['n']>1 else [r['relation']]
        adequate = {i+1 for i,t in enumerate(singles) if t==r['relation']}
        cells[{(True,True):'both',(False,True):'only_individual',(True,False):'only_combined',
               (False,False):'neither'}[p['raw']==y,bool(inc)]] += 1
        cells['one_sufficient_hit'] += bool(inc&adequate)
        cells['any_individual_hit'] += bool(inc)
        cells['any_drop_hit'] += bool(deltas)
        cells['drop_uncited_hit'] += bool(deltas-set(r['refs']))
        cells['proper_subset'] += len(r['refs'])<r['n']
        for k in ('raw','cited','rest','empty','swap'):
            cells['hit_'+k] += p[k]==y
            cells['benchmark_'+k] += p[k]==r['truth']
    keys = ['both','only_individual','only_combined','neither','one_sufficient_hit',
            'any_individual_hit','any_drop_hit','drop_uncited_hit','proper_subset']
    return dict(n=len(rows),**{k:cells[k] for k in keys},view={k:dict(**vector(rows,m,k),
              reading_match=cells['hit_'+k],benchmark_match=cells['benchmark_'+k])
              for k in ('raw','cited','rest','empty','swap')})


def breakdown(rows):
    return {
        m:{'all':pieces(rows,m),**{k:pieces([r for r in rows if level(r)==k],m) for k in LEVELS}}
        for m in MODELS}


def summary(rows,previous,current,marks):
    source = references(previous,current,marks)
    require(len(rows)==len(source) and {r['case'] for r in rows}==set(source),'Repeated or omitted case')
    for x in rows:
        verify_record(x,source)
    old = [r for r in rows if r['panel']!='new']
    recent = [r for r in rows if r['panel']=='new']
    def select(pool,truth,prediction):
        return [r for r in pool if r['truth']==truth and r['results']['C']['raw']==prediction]
    rejected,wrong = select(old,T,F),select(old,F,T)
    recent_rejected = select(recent,T,F)
    sure = [r for r in rows if r['relation'] in REF]
    many = [r for r in sure if r['n']>1]
    used = Counter(r['donor'] for r in rows)
    targets = {'rejected_supported':[r for r in rejected if r['relation']=='S'],
               'approved_refuted':[r for r in wrong if r['relation']=='R']}
    require([len(targets[k]) for k in targets]==[19,24] and len(rejected)==101 and len(wrong)==60
            and len(recent_rejected)==79 and len(sure)==173 and len(many)==77
            and sum(r['n'] for r in many)==226,'Unexpected study counts')
    groups = {'old':old,'new':recent,'old_rejected':rejected,'new_rejected':recent_rejected,
              'old_rejected_insufficient':[r for r in rejected if r['relation']=='I'],'old_approved':wrong,
              'old_approved_insufficient':[r for r in wrong if r['relation']=='I'],
              'new_approved':select(recent,F,T)}
    views = {'all_readable':sure,'multi':many,'question_answer':[r for r in many if r['panel']=='main'],
             'old_multi':[r for r in many if r['panel']!='new'],'new_multi':[r for r in many if r['panel']=='new'],
             'multi_S':[r for r in many if r['relation']=='S'],'multi_R':[r for r in many if r['relation']=='R'],
             'proper_subset':[r for r in many if len(r['refs'])<r['n']],**targets}
    return dict(scope='retrospective_material_ablation',human=0,independent_new=0,donors=len(used),
                max_reuse=max(used.values()),n=len(rows),readings=sum(r['n'] for r in many),
                panels={name:{m:response(group,m) for m in MODELS} for name,group in groups.items()},
                groups={name:breakdown(g) for name,g in views.items()})
