"""Out-of-source consistency screening, explicit-contradiction checks and masked word sensitivity."""
import argparse
from collections import Counter, defaultdict
from statistics import mean

from direct_study.boundary import bind, stamp
from . import edits, focus, support, stats
from .shared import T, F, U, OUT, RUN, LOG, inputs, key, read, check, require, sha

EDITS = OUT/'decisions/edits_test.json'
TRANSFER = OUT/'decisions/support.json'
RESULT = OUT/'metrics/edits_test.json'
REPLAY = OUT/'metrics/support.json'
METHODS = ('D', 'C', 'local', 'E', 'loose')
FILTERS = ('D', 'C', 'local', 'whole', 'M')
PROTOCOL = support.DEST/'protocol.json'
FILES = list(dict.fromkeys(support.FILES + ['alignment_study/'+p+'.py' for p in
                 ('support_analysis','outcomes','stats','compare','local','focus_analysis','news')] +
                 ['direct_study/metrics.py', 'accuracy_study/statistics.py', 'evidence_study/measure.py']))


def register(create=False):
    from .select import choices
    c = choices()
    require(c['main']=='plain4' and c['joint']=='joint3' and
            next(s for s in c['selected'] if s['model']=='plain4')['conflict']==.15, 'Wrong starting point')
    return stamp(PROTOCOL,dict(plan={n:sha(support.DEST/n/'plan.json') for n in support.PHASES},
                  inputs=sha(LOG/edits.PHASE/'input.lock.json'), code=bind(FILES),
                  choice=sha(RUN/'localizer/choice.json')),create)


def flags(v):
    """Flag includes unsupported. It is never treated as an explicit refutation in three-way scoring."""
    require(v in (F,T,U,None), 'Bad categorical outcome')
    return F if v == U else v


def classify(info):
    parts = info['parts']
    require(0<=info['whole']<=1 and parts, 'No support scores')
    ps, logits = [r[0] for r in parts], [r[1:] for r in parts]
    return dict(M=T if min(ps)>=.5 else F, whole=T if info['whole']>=.5 else F,
                E=support.decide(ps,logits), loose=support.decide(ps,logits,False))


def model_rows(phase):
    from .observe import verify
    local = {s['id']:s['predictions'] for s in verify(phase,'plain4')}
    raw = support.measurements(phase)
    require(local.keys()==raw.keys(), 'Different inputs')
    rows = {}
    for doc,r in raw.items():
        require(len(r['support'])==len(local[doc]), 'Unpaired statement segments')
        rows[doc]=dict(whole=r['whole'], parts=[[v]+a['p'] for v,a in zip(r['support'],local[doc])])
    return rows, raw


def votes(info, reference):
    main={m:reference[m] for m in ('D','C','local')}
    main.update(classify(info))
    require(all(v in (T,F,U,None) for v in main.values()) and flags(main['E'])==main['M']
            and flags(main['loose'])==main['M'], 'Unsupported changes to the support boundary')
    return main


def location(doc, earlier, masked, joint_logits):
    text=doc['text']
    tokens=list(edits.WORD.finditer(text))
    require(tokens and len(masked)==len(tokens), 'Deletion count drift')
    why, gold = edits.changes(earlier,text)
    words={m[0].casefold() for p in doc['evidence'] for m in edits.WORD.finditer(p['answer'])}
    first=next((i for i,v in enumerate(tokens) if v[0].casefold() not in words), 0)
    peak=max((v for s in joint_logits for v in s['tokens']),key=lambda v:v['score'])
    a,b=peak['top']
    anchor=next((i for i,m in enumerate(tokens) if m.start()<b and a<m.end()), None)
    sensitive=max(range(len(masked)), key=masked.__getitem__)
    return dict(kind=why, target=gold, n=len(tokens), first=first, joint=anchor, drop=sensitive,
                increased=masked[sensitive]>0, delta=masked[sensitive], ties=masked.count(masked[sensitive]))


def edited():
    from .observe import verify
    from .outcomes import base, clean_id, frozen
    phase=edits.PHASE
    dc=base(phase)
    text={x['id']:x for x in inputs(phase)}
    local=frozen(phase, text)
    joint={s['id']:s['predictions'] for s in verify(phase,'joint3')}
    entries=key(phase)['rows']
    features, raw=model_rows(phase)
    require(text.keys()==features.keys()==dc.keys()==joint.keys(),'Mismatched edit predictions')
    originals={r['article']:text[r['doc']]['text'] for r in entries if r['seed']}
    out=[]
    for r in entries:
        k=r['doc']
        v={n:r[n] for n in ('pair','domain','digits','types','seed','unique','ambiguous')}
        v.update({n:clean_id(r[n]) for n in ('id','doc','article','group')})
        v.update(truth=r['label'],overlap=bool(r['overlap']),input=features[k],
                 main=votes(features[k],dict(**dc[k],local=local[k])))
        if r['probe']:
            v['loc']=location(text[k], originals[r['article']], raw[k]['changes'],joint[k])
        out.append(v)
    return out


def by_id(phase):
    rows=read(OUT/'decisions'/(phase+'.json'))
    if phase=='focus_test':
        rows=rows['rows']
    return {r['id']:r for r in rows}


def units(phase):
    from .outcomes import clean_id
    for item in key(phase)['rows']:
        focus_mode=phase=='focus_test'
        ident=item['id'] if focus_mode else clean_id(item['id'])
        names=item['cases'] if focus_mode else dict(main=item['doc'])
        if 'swap' in item:
            names['changed']=item['swap']
        yield ident,names


def transfer(phase):
    predictions,_=model_rows(phase)
    index=dict(units(phase))
    require({v for names in index.values() for v in names.values()}==predictions.keys(), 'Unlinked inputs')
    return {identifier:{t:predictions[m] for t,m in names.items()} for identifier,names in index.items()}


def join(phase, supplement):
    orig=by_id(phase)
    require(orig.keys()==supplement.keys(), 'Wrong original cohort')
    rows=[]
    for identifier,old in orig.items():
        extras=supplement[identifier]
        wanted=set(focus.MODES) if phase=='focus_test' else {'main','changed'} if 'changed' in old else {'main'}
        require(wanted==extras.keys(),'Changed view coverage')
        row=dict(old)
        for view,info in extras.items():
            row[view]=votes(info,old[view])
        rows.append(row)
    return rows


def locations(rows):
    metrics={}
    eligible=[r for r in rows if 'loc' in r]
    for y,name in [(T,'benign'),(F,'inconsistent')]:
        selected=[r for r in eligible if r['truth']==y]
        valid=[r for r in selected if r['loc']['target']]
        d=dict(sampled=len(selected),kind=dict(Counter(x['loc']['kind'] for x in selected)),
               valid=len(valid),rejected=sum(r['main']['M']==F for r in valid),
               positive=sum(r['loc']['increased'] for r in valid),tied=sum(r['loc']['ties']>1 for r in valid),
               expected_random=0.,hits={m:0 for m in ('drop','first','joint')},
               rejected_and_hit={m:0 for m in ('drop','first','joint')})
        for r in valid:
            p=r['loc']
            a,b=p['target']
            require(0<=a<b<=p['n'] and b-a<=5, 'Bad target span')
            d['expected_random']+=(b-a)/p['n']
            for m in d['hits']:
                require((m=='joint' and p[m] is None) or 0<=p[m]<p['n'], 'Bad word mark')
                hit=p[m] is not None and a<=p[m]<b
                d['hits'][m]+=int(hit)
                d['rejected_and_hit'][m]+=int(hit and r['main']['M']==F)
        metrics[name]=d
    return metrics


def screen_rows(rows):
    result=[]
    for r in rows:
        filtered={m:flags(r['main'][m]) for m in FILTERS}
        for m in ('D','C','local'):
            v=r['main'][m]
            filtered[m+'_explicit']=T if v==U else v
        result.append(dict(r,flag=filtered))
    return result


def edition(rows):
    from .diagnose import minimum
    filtered=screen_rows(rows)
    unique=[v for v in filtered if v['unique'] and not v['seed']]
    primary=[v for v in filtered if v['pair']]
    isolated=[v for v in primary if not v['overlap']]
    methods=tuple(primary[0]['flag'])
    articles={r['article']:r for r in filtered if r['unique'] and r['seed']}
    pairs=defaultdict(list)
    doc=defaultdict(list)
    for v in primary:
        pairs[v['pair']].append(v)
        doc[v['article']].append(v)
    require(len(articles)==len(set(r['article'] for r in filtered)) and
            all(r['unique'] and not r['seed'] and r['article'] in articles for r in primary) and
            all(len(p)==2 and p[0]['article']==p[1]['article'] and {r['truth'] for r in p}=={T,F}
                for p in pairs.values()), 'Unbalanced same-document matching')
    # Clustering respects the reused document. One summary edit is not another news event.
    screen=stats.cohort(primary,methods,'M','flag')
    direct=stats.cohort(primary,METHODS,'E')
    direct['minimum']=minimum(direct['counts']['E'],direct['counts']['D'])
    variants={m:dict(equal_article=mean(sum(r['flag'][m]==r['truth'] for r in rec)/len(rec)
                                  for rec in doc.values()),
                     both=sum(all(r['flag'][m]==r['truth'] for r in p) for p in pairs.values()),
                     same=sum(p[0]['flag'][m]==p[1]['flag'][m] for p in pairs.values()),
                     reversed=sum(all(r['flag'][m] in (T,F) and r['flag'][m]!=r['truth'] for r in p)
                                  for p in pairs.values())) for m in FILTERS}
    seeds=list(articles.values())
    incorrect=[r for r in unique if r['truth']==F]
    w=defaultdict(list)
    for v in incorrect:
        for kind in v['types']:
            w[kind].append(v)
    def hit(cases):
        return {m:dict(n=len(cases),hit=sum(r['flag'][m]==F for r in cases),
                       seed_and_hit=sum(r['flag'][m]==F and articles[r['article']]['flag'][m]==T for r in cases))
                for m in FILTERS}
    def profile(obs):
        return stats.distributions(obs,FILTERS,'flag')
    sentence_changes=Counter(str(int(x['flag']['M']==x['truth'])-int(x['flag']['whole']==x['truth']))
                             for x in primary)
    return dict(rows=len(rows), raw=profile(filtered), seeds=profile(seeds), unique_edits=profile(unique),
                paired_screen=screen, explicit=direct, paired_articles=len(doc),
                paired=variants, changed_from_whole=dict(sentence_changes),
                without_history=profile(isolated),
                with_digits=profile([x for x in unique if x['digits']]),
                no_digits=profile([x for x in unique if not x['digits']]),
                seed_pairs=hit(incorrect), edit_types={k:hit(v) for k,v in sorted(w.items())},
                positions=locations(filtered))


def verify_edits(rows):
    require(len(rows)==len({x['id'] for x in rows})==1487 and
            len({r['doc'] for r in rows})==1472, 'Changed edit cohort')
    groups={}
    tags={}
    counted=Counter()
    for r in rows:
        require(r['truth'] in (T,F) and r['domain'] in edits.DOMAINS and
                r['main']==votes(r['input'],r['main']), 'Changed edit classification')
        require(groups.setdefault(r['doc'],r['main'])==r['main'], 'Duplicate predicted differently')
        if r['unique']:
            counted[r['doc']]+=1
        if 'loc' in r:
            require(r['unique'] and not r['seed'] and r['loc']['increased']==(r['loc']['delta']>0),
                    'Incorrect deletion probe')
        require(tags.setdefault(r['article'],r['group'])==r['group'], 'Split article')
    require(set(counted)==set(groups) and max(counted.values())==1, 'Duplicate counted as unique')
    result={}
    for domain,expected in [('news',(819,804,538,25,200)),('ectsum',(668,668,436,22,176))]:
        obs=[x for x in rows if x['domain']==domain]
        require((len(obs),sum(x['unique'] for x in obs),sum(bool(x['pair']) for x in obs),
                len({x['article'] for x in obs}),sum('loc' in x for x in obs))==expected,'Edit counts changed')
        result[domain]=edition(obs)
    return result


def gap_profile(rows, view):
    require(rows,'Empty control')
    return {m:stats.table([U]*len(rows),[r[view][m] for r in rows]) for m in METHODS}


def transfer_metrics(data):
    require(set(data)==set(support.PHASES[1:]),'Missing supplemental phase')
    report={}
    for phase in support.PHASES[1:]:
        rows=join(phase,data[phase])
        if phase.startswith('news_'):
            paired=[r for r in rows if r['paired']]
            gaps=[r for r in rows if r['truth']==U]
            report[phase]=dict(paired=stats.cohort(paired,METHODS,'E'),
                 all=stats.distributions(rows,METHODS), gap=gap_profile(gaps,'main'))
        elif phase=='claims_test':
            main=[r for r in rows if not r['extra']]
            extra=[r for r in rows if r['extra']]
            report[phase]=dict(paired=stats.cohort(main,METHODS,'E'),
                 extra=stats.cohort(extra,METHODS,'E'),changed=gap_profile(main,'changed'))
        else:
            from .focus_analysis import comparison
            indices=defaultdict(list)
            for x in rows:
                indices[x['group']].append(x)
            require(len(indices)==48 and all(len(v)==2 for v in indices.values()),'Missing focus pairs')
            def group(m):
                return dict(
                    both={v:sum(all(r[v][m]==r['truth'] for r in pair) for pair in indices.values())
                          for v in focus.MODES if v!='gap'},
                    all_four=sum(all(r['gap'][m]==U and r['restored'][m]==r['truth'] for r in p)
                                 for p in indices.values()),
                    full_to_key=comparison(rows,m,'full','key'))
            report[phase]=dict(gap=gap_profile(rows,'gap'),
               modes={v:stats.distributions(rows,METHODS,v) for v in focus.MODES if v!='gap'},
               grouped={m:group(m) for m in METHODS})
    return report


def verify():
    require(read(RESULT)==verify_edits(read(EDITS)) and
            read(REPLAY)==transfer_metrics(read(TRANSFER)), 'Support replay changed')


def receipt():
    initial=read(PROTOCOL)
    require(initial['utc'] < read(LOG/edits.PHASE/'baseline/lock.json')['utc'], 'Late registration')
    metrics={}
    controls=set()
    for phase in support.PHASES:
        folder=support.DEST/phase
        plan=read(folder/'plan.json')
        lock=read(folder/'lock.json')
        require(lock['plan']==sha(folder/'plan.json') and
                read(folder/'runtime.json')['utc']>initial['utc'], 'Incompatible read order')
        metrics[phase]={k:plan[k] for k in ('packet_count','unique','partial','spans','probes',
                                            'drops','longest','chunks')}
        metrics[phase].update({k:lock[k] for k in ('utc','seconds','peak_bytes','measurements','results')})
        controls.add(lock['control'])
    require(len(controls)==1, 'Unstable FT5 controls')
    for name in ('baseline','NLI','newer'):
        ctrl = read(LOG/edits.PHASE/name/'lock.json')['control_results']
        require(ctrl==read(LOG/'news_test'/name/'lock.json')['control_results'], 'Control drift')
    return dict(model=support.SOURCE,revision=support.REVISION,files=support.DIGESTS,
                runtime=read(support.DEST/edits.PHASE/'runtime.json')['runtime'],control=controls.pop(),
                protocol_sha256=sha(PROTOCOL),utc=initial['utc'],phases=metrics)


def collect(create=False):
    register()
    details=receipt()
    news=edited()
    transfer_cases={n:transfer(n) for n in support.PHASES[1:]}
    results=verify_edits(news)
    transfers=transfer_metrics(transfer_cases)
    for path,data in [(EDITS,news),(TRANSFER,transfer_cases),(RESULT,results),
                      (REPLAY,transfers),(OUT/'support_run.json',details)]:
        print(path.name,check(path,data,create),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=('register','collect','verify'))
    cli.add_argument('--create',action='store_true')
    args=cli.parse_args()
    if args.action=='register':
        print(register(args.create))
    elif args.action=='collect':
        collect(args.create)
    else:
        verify()
