"""Separate portable replay of anonymous public benchmark scores from private audit work."""
import argparse
import csv
from collections import defaultdict
from io import StringIO
import json
import math
import re

from .core import RUN, ROOT, OUT, CODE, EXP, sha, read, require, object_sha
from . import scoring, supplement, coverage, pool80, abstract_audit, selection, isolation


def write(path,raw,create):
    if create and not path.exists():
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('xb') as out:
            out.write(raw)
    require(path.read_bytes()==raw,'Changed file '+path.name)
    return sha(path)


def encode(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False)


def store(path,value,create):
    data=encode(value)
    require(json.loads(data)==value,'Unsafe JSON conversion')
    return write(path,(data+'\n').encode('ascii'),create)


PUBLIC_WORDS=set('balanced risk train dev abbc afck para vogo faan tron hoer chct thal thet numeric '
                 'mechanism restatement contested vague observation attribution scope relation unrelated time '
                 'voice status quantity single split lost'
                 .split())
ARMS=set('main lead target diverse lex gap sham only augmented'.split())
CODES=set('D C P K G P2 K2 G2 V W N I'.split())


def whitelist(data):
    def visit(item):
        if isinstance(item,dict):
            for k,v in item.items():
                require(isinstance(k,str) and re.fullmatch(r'[a-zA-Z0-9_]{1,28}',k),
                        'Unexpected public data field')
                visit(v)
        elif isinstance(item,str):
            require(item in PUBLIC_WORDS or item in ('-','A') or re.fullmatch('[SRUX]{0,12}',item),
                    'Public data must contain categorical fields only')
        else:
            require(isinstance(item,int) and 0<=item<=10000,'Unexpected public field value')
    require(set(data)=={'news','science'},'Unexpected public panel')
    for name,n in [('news',600),('science',260)]:
        rows=data[name]
        require(len(rows)==n and [r['id'] for r in rows]==list(range(1,n+1)),
                'Incomplete or non-serial public ids')
        for r in rows:
            visit(r)
            require(r['truth'] in ('S','R','U') and r['group']>=1,'Unexpected target')
            for arm in set(r)&ARMS:
                require(set(r[arm])==CODES and set(r[arm].values())<=set('SRUX'),
                        'Incomplete decision profile')
            require('main' in r and 'lead' in r and 'target' in r and 'lex' in r and
                    'diverse' in r and (name!='news' or r['main']==r['lex']),
                    'Unexpected evaluation arms')


def external(package):
    whitelist(package)
    from . import compatibility,composition,vote_patterns
    result=scoring.external(package)
    result['source_mix']=composition.report(package['news'])
    result['hard_votes']=vote_patterns.report(package['news'])
    result['evidence_limit']=compatibility.report(package['news'])
    old=supplement.archive(package['news'])
    result.update(transfer=old,isolation=isolation.external(package['news']),selection=selection.report(package['news']),abstracts=abstract_audit.report(package['science']),question=supplement.questions(package['news']),
                 coverage=coverage.report(package['news']),pool80=pool80.report(package['news']),
                 minimum_changes=supplement.margins(result['news'],old))
    return result


def csv_bytes(result,dev=None):
    f=StringIO(newline='')
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['panel','condition','endpoint','method','n','support','refute','insufficient',
                     'correct','percent_correct','false_as_true','all_missed','true_as_false',
                     'unknown','invalid','insufficient_correct'])
    def add(panel,condition,endpoint,table):
        cnt=table['labels']
        n=table['n']
        for method,a in sorted(table['methods'].items()):
            def if_exists(key,ref):
                return a[key] if cnt.get(ref,0) else ''
            writer.writerow([panel,condition,endpoint,method,n,cnt.get('S',0),cnt.get('R',0),
                    cnt.get('U',0),a.get('correct',''),
                    f"{100*a['correct']/n:.3f}" if 'correct' in a else '',
                    if_exists('strict','R'),if_exists('missed','R'),if_exists('fp','S'),
                    a['abstain'],a['invalid'],if_exists('retained','U')])
    def evolution(panel,endpoint,r,arms=('initial','updated')):
        add(panel,arms[0],endpoint,r['start'])
        add(panel,arms[1],endpoint,r['end'])
    for key,tag in [('main','balanced'),('extra','risk')]:
        cur=result['news'][key]
        add('news_'+tag,'lex','source',cur['overall'])
        add('news_'+tag,'lex','source',result['transfer'][tag])
        for k in ['lead','target','diverse']:
            add('news_'+tag,k,'source',cur['retrieval']['views'][k])
    for t in [result['news']['audit'],result['transfer']['supplement']]:
        evolution('supplement80','source',t.get('original',t.get('source')))
        evolution('supplement50','agent_after',t.get('after_clear',t.get('after')))
    add('supplement80','all_candidates','source',result['pool80']['source']['end'])
    s=result['science']
    for k,data in [('abstract',s['evidence']),('only',s['only']),('control',s['sham']),
                   *sorted(s['retrieval']['views'].items())]:
        add('science_known',k,'reference',data)
    add('science_uncited','abstract','no_rationale',s['no_rationale'])
    for k,data in sorted(s['unknown_retrieval']['views'].items()):
        add('science_uncited',k,'no_rationale',data)
    if dev:
        a=dev['development']
        add('development120','original','source',a['original'])
        for c in ('nested','sensitive'):
            for n,subset in sorted(a[c].items()):
                add('development'+n,c,'silver',subset)
        evolution('development23','source',a['follow']['dataset'])
        evolution('development10','agent_after',a['follow']['clear'])
        add('history200','original','source',dev['history']['source'])
        for stage in ('balanced','risk'):
            add('snopes_'+stage,'archived','source',dev['snopes'][stage])
        evolution('history60','source',dev['history']['review'],('model','reviewed'))
        add('constructed82','original','agent_pair',dev['twins']['full'])
    return f.getvalue().encode('ascii')


def stability(steps):
    """Separate repeatability of sentinels from correctness on the supplied control tasks."""
    groups=defaultdict(list)
    for s in steps:
        name,signal=s['group'],s['signal']
        field='controls'
        if signal in ('baseline','NLI','newer'):
            path=RUN/'compare'/name/signal/'lock.json'
            field='control_results'
        elif signal in ('extract','flat','guided'):
            path=RUN/'generated'/name/signal/'sealed.json'
        elif signal.startswith('single_'):
            path=RUN/'one_at_a_time'/name/'sealed.json'
            field='control'
        elif signal=='independent':
            path=RUN/'independent_v2'/name/'sealed.json'
        elif name=='question':
            # Separate prompts and one session. Replayed by question.verify.
            continue
        elif signal.startswith('old_'):
            path=RUN/'transfer'/name/signal[4:]/'sealed.json'
        else:
            path=RUN/'choices'/name/signal/'sealed.json'
            field='control'
        require(sha(path)==s['seal'],'Unexpected control file')
        record=read(path)
        groups[signal].append(object_sha(record[field]))
    return {k:dict(sessions=len(v),distinct=len(set(v))) for k,v in sorted(groups.items())}


def demonstrations():
    """Human-readable outcomes of public diagnostics only. No production rows."""
    from .prompts import CONTROL,C_FACTS,decode
    results={}
    for task in ('flat','guided','example_R','without_example'):
        group='generated' if task in ('flat','guided') else 'choices'
        path=RUN/group/'dev'/task/'journal/00000.json'
        rows=read(path)['outputs']
        values=[]
        for r,d,f in zip(rows,CONTROL,C_FACTS,strict=True):
            require(d['id']==r['id'],'Unexpected control prompt')
            s=decode(r['raw'],0 if task=='flat' else len(f['facts']),len(d['evidence']),r['finished'])
            values.append(dict(vote=s['vote'],valid=s['valid'],finished=r['finished']))
        results[task]=values
    return results


def extraction_limits():
    """Describe clipped or empty checklists; they remain in downstream denominators."""
    from .verification import EXTRACT
    out={}
    from .archive_inputs import GROUP
    for group in (*EXTRACT,GROUP):
        folder=RUN/'generated'/group/'extract'
        require(sha(folder/'output.json')==read(folder/'sealed.json')['output'],'Changed checklist')
        rows=read(folder/'output.json')
        clipped=[r for r in rows if not r['finished']]
        out[group]=dict(n=len(rows),unfinished=len(clipped),empty=sum(not r['facts'] for r in rows),
              full_six=sum(len(r['facts'])==6 for r in rows),
              clipped_duplicate=sum(bool(r['rows']) and r['rows'][-1]['usable'] and
                    r['rows'][-1] in r['rows'][:-1] for r in clipped))
    return out


def option_health(group):
    """Check whether the top unforced next token is an option and how often options tie."""
    from .core import unique,inputs
    from .choice import ROLES
    run=RUN/'choices'/group/'rotation'
    require(_journal(run)==read(run/'sealed.json')['journal'],'Untrusted rotation log')
    paths=sorted((run/'journal').glob('*.json'))
    raw=unique([r for p in paths[1:-1] for r in read(p)['outputs']])
    take=set()
    def summarize(name):
        values=[]
        for d in inputs(group):
            for r in ROLES:
                k=d['id']+'_'+name+'_'+r
                take.add(k)
                values.append(raw[k])
        return dict(n=len(values),unforced_option=sum(v['option_top'] for v in values),
                    best_ties=sum(v['logp'].count(max(v['logp']))!=1 for v in values))
    counts={m:summarize(name) for m,name in [('V','plain'),('W','hints')]}
    require(take==set(raw),'Wrong option diagnostic coverage')
    return counts


def receipts():
    from . import verification
    from . import regression
    steps=verification.controls()+regression.steps()
    for group,task,p in [('question','rotation',RUN/'question'),
            *((g,'single_all' if g!='news' else 'single_options',RUN/'one_at_a_time'/g)
              for g in ('bridge60','reviewed60','news')),
            *((g,'old_'+m,RUN/'transfer'/g/m) for g in ('news','enriched') for m in ('passage','fragment'))]:
        f=p/'sealed.json'
        entry=read(f)
        require(entry['session']==sha(p/'session.json') and entry['journal']==_journal(p),
                'Additional journal integrity mismatch')
        steps.append(dict(group=group,signal=task,n=entry['n'],seconds=entry['seconds'],
                          utc=entry['utc'],seal=sha(f)))
    session=read(RUN/'generated/dev/guided/session.json')
    config={k:v for k,v in session['plan'].items() if k not in ['checkpoint','files']}
    exe=session['execution']
    old=read(EXP/'direct_20261214/baseline.json')
    nli=read(RUN/'independent.v2.lock.json')
    policy={p.relative_to(RUN).as_posix():dict(sha256=sha(p),utc=read(p)['utc'])
            for p in sorted([*RUN.glob('*.lock.json'),*RUN.glob('data/*.lock.json'),
                  *RUN.glob('audit/*.lock.json'),RUN/'transfer/registration.json',RUN/'question/registration.json'])}
    durations={k:math.fsum(r['seconds'] for r in steps if r['signal']==k)
               for k in sorted({x['signal'] for x in steps})}
    return dict(registration=policy,sentinel_stability=stability(steps),
                option_checks={s['group']:option_health(s['group']) for s in steps
                               if s['signal']=='rotation' and s['group']!='question'},
                development_sentinels=demonstrations(),extraction_limits=extraction_limits(),steps=steps,seconds=math.fsum(durations.values()),
                by_signal_seconds=durations,hardware=exe['gpu'],cuda=exe['torch_cuda'],
                models=dict(direct=old['model'],direct_versions=old['packages'],
                    newer=dict(name=session['plan']['checkpoint']['checkpoint']['repo_id'],
                       revision=exe['actual_revision'],parameters=exe['parameter_count'],
                       dtype=exe['actual_dtype'],versions=session['packages'],settings=config),
                    nli=dict(name=nli['model']['repo_id'],revision=nli['model']['revision'],
                             versions=nli['packages'],max_tokens=nli['maximum'])))


def _journal(p):
    return object_sha([sha(f) for f in sorted((p/'journal').glob('*.json'))])


def substitution(rows):
    """Which reviewer substitutions changed the actual checklist strings?"""
    from .inference import load_results
    from .core import unique
    models,reviewed=[{k:[p['proposition'] for p in v['facts']] for k,v in
           unique(load_results(name,'extract')).items()}
           for name in ('legacy60','reference_checklist')]
    part=[r for r in rows if 'review' in r]
    require(len(part)==60 and {r['id'] for r in part}==set(models)==set(reviewed),
            'Substitution cohort mismatch')
    def analyze(items):
        changed=[r for r in items if models[r['id']]!=reviewed[r['id']]]
        unchanged=[r for r in items if models[r['id']]==reviewed[r['id']]]
        return dict(n=len(items),text_changed=len(changed),
             count_changed=sum(len(models[r['id']])!=len(reviewed[r['id']]) for r in items),
             unchanged_input_flips={m:sum(v['main'][m]!=v['review'][m] for v in unchanged)
                  for m in part[0]['main']},
             changed_input=scoring.shift(changed,'main','review',slim=True) if changed else None)
    return dict(all=analyze(part),incomplete=analyze([r for r in part if not r['complete']]),
                multiple=analyze([r for r in part if r['multi']]))


def additional(data):
    from . import semantic,focus,verification,noise_analysis,disagreement,conditions
    aligned=semantic.study(read(RUN/'legacy_semantics.json'))
    control=verification.original_bridge()
    cases=noise_analysis.assemble(data['news'])
    out=dict(legacy=aligned,focus=focus.summarize([r['focus'] for r in data['dev']]),
             development=scoring.development(data['dev']),conditions=conditions.report(data['dev']),
             disagreement=disagreement.sensitivity(data['dev']),
             history=scoring.bridge(data['bridge'],True),historical_overlap=control,
             substitution=substitution(data['bridge']),isolation=isolation.historical(data['bridge']),
             twins=scoring.twins(data['twins']),background=noise_analysis.report(cases))
    return out,noise_analysis.links(cases)


def publish(create):
    from . import gather
    from .core import persist
    data=gather.Suite(True).run()
    supplement.attach(data['news'])
    coverage.attach(data['news'])
    pool80.attach(data['news'])
    abstract_audit.attach(data['science'])
    isolation.attach(data['news'])
    package=gather.public(data)
    whitelist(package)
    # Always score the exact public row order, including seeded interval estimation.
    results=external(json.loads(encode(package)))
    dev,notes=additional(data)
    from . import regression
    snopes=regression.collect()
    dev['snopes']=regression.analyze(snopes)
    counts=receipts()
    require(all(encode(k) for k in [results,dev,counts]), 'Unserializable output')
    persist(RUN/'full/rows.json',data,create)
    write(RUN/'背景干扰与还原.md',(notes.rstrip()+'\n').encode('utf-8'),create)
    for name,obj in [('decisions',package),('external',results),('development',dev),('receipts',counts),('snopes',snopes)]:
        print(name,store(OUT/(name+'.json'),obj,create),flush=True)
    print('scores',write(OUT/'scores.csv',csv_bytes(results,dev),create),flush=True)


def manifest(create=False):
    paths=[*CODE.glob('*.py'),CODE/'diagnostics.js',CODE/'viewer.html',CODE/'overview.html',ROOT/'tests/test_essential_study.py',
        ROOT/'alignment_study/stats.py',ROOT/'direct_study/metrics.py',
        ROOT/'accuracy_study/statistics.py',ROOT/'accuracy_study/design.py']
    paths.extend(f for f in OUT.iterdir() if f.is_file() and f.name!='manifest.json')
    files={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}
    required=['REPORT.md','REPRODUCE.md','PROTOCOL.md','decisions.json','scores.csv','external.json',
              'receipts.json','development.json','comparison.html','snopes.json']
    require(all((OUT/f).is_file() for f in required),'Release missing')
    return store(OUT/'manifest.json',files,create)


def replay():
    package=read(OUT/'decisions.json')
    recomputed=external(package)
    stored=read(OUT/'external.json')
    require(encode(stored)==encode(recomputed),'External score replay failed')
    from . import regression
    dev=read(OUT/'development.json')
    require(encode(dev['snopes'])==encode(regression.analyze(read(OUT/'snopes.json'))),
            'Previous sample comparison drift')
    write(OUT/'scores.csv',csv_bytes(recomputed,dev),False)
    from . import dashboard
    if (OUT/'comparison.html').exists():
        dashboard.build()
    print('Replayed 600 news, 260 science, 881 historical statements and checked all score tables')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['create','private','replay','seal','verify'])
    args=cli.parse_args()
    if args.action in ('create','private'):
        publish(args.action=='create')
    else:
        if args.action=='verify':
            print('manifest',manifest())
        replay()
        if args.action=='seal':
            print('manifest',manifest(True))
