"""Evaluate frozen news decisions. The original label is never assigned to a sham input."""
import argparse
from collections import Counter,defaultdict
from .core import (RUN,OUT,labels,require,keyed,object_sha,read,sha,stamp,bind,metadata,save)
from .apply import predictions,frozen
from .candidate import READERS,TRIALS,NEWS_VIEWS,components
from .views import VIEWS
from . import pools
from .assessment import totals,differences,gate,shortfall,compare

FULL=READERS+TRIALS
PRIMARY=READERS+('X',)
DATASETS=('article','search')
FILES=['grounding_study/'+s+'.py' for s in ('assessment','news_eval','apply','candidate','views','pools')]


def assemble(name,index,secret,pred):
    gold=keyed(secret)
    require(set(gold)==set(keyed(index)) and
            set(pred)=={p for r in index for p in r['cases'].values()},'Wrong material or key')
    articles=[]
    for r in index:
        v=gold[r['id']]
        p={k:pred[pid] for k,pid in r['cases'].items()}
        require(set(p)==set(VIEWS) and
                all(tuple(u['answer'])==(FULL if k in NEWS_VIEWS else READERS)
                    for k,u in p.items()),'Incomplete news readings')
        swap=r['lex']!=r['focus']
        require(swap==(p['lex']['id']!=p['focus']['id']),'Passages differ from registration')
        info={k:v[k] for k in ('id','group','panel','truth','number','media','reported')}
        info.update(changed=swap,first_changed=r['lex'][0]!=r['focus'][0],
                    replaced=2-len(set(r['lex'])&set(r['focus'])),
                    cluster=v['author' if name=='article' else 'site'],
                    donor=gold[r['donor']]['truth'])
        if name=='article':
            info.update(split=v['split'],echo=any(v['echo'][i] for i in r['focus']),
                        lex_echo=any(v['echo'][i] for i in r['lex']))
        else:
            info['domain']=v['domain']
        info['votes']={k:u['answer'] for k,u in p.items()}
        info['z']={k:components(p[k])['X'] for k in NEWS_VIEWS}
        info['linked']={k:p[k]['linked'] for k in NEWS_VIEWS}
        articles.append(info)
    return articles


def col(rows,k):
    return [r[k] for r in rows]


def verdict(rows,metric,view='focus'):
    return [r['votes'][view][metric] for r in rows]


def describe(rows):
    return {v:{m:totals(col(rows,'truth'),verdict(rows,m,v))
               for m in FULL} for v in ('lex','focus')}


def filter_stats(rows):
    slices={}
    for key in ('number','reported','media','changed','replaced','first_changed','cluster',
                'domain','split','echo','lex_echo'):
        if key not in rows[0]:
            continue
        for item in sorted(set(col(rows,key))):
            use=[r for r in rows if r[key]==item]
            slices[key+'='+str(item)]={view:{m:totals(col(use,'truth'),verdict(use,m,view))
                for m in PRIMARY} for view in ('lex','focus')}
    if 'echo' in rows[0]:
        for name,rule in [('neither',lambda r:not r['echo'] and not r['lex_echo']),
                          ('either',lambda r:r['echo'] or r['lex_echo'])]:
            use=[r for r in rows if rule(r)]
            if use:
                slices['echo_'+name]={view:{m:totals(col(use,'truth'),verdict(use,m,view))
                    for m in PRIMARY} for view in ('lex','focus')}
    return slices


def stress(rows):
    # Rates here describe agreement or behavior only, not the truth of an altered packet.
    y=col(rows,'truth')
    details={}
    for v in ('lead','next','bare','masked','lex_masked','sham'):
        details[v]={}
        for m in PRIMARY if v=='sham' else READERS:
            src=verdict(rows,m,v)
            focus=verdict(rows,m)
            item=dict(source_agreement=totals(y,src),
                changed=sum(x!=z for x,z in zip(src,focus,strict=True)),
                outputs=dict(Counter(src)))
            if v=='sham':
                item.update(donor_agreement=totals(col(rows,'donor'),src),
                    without_link=dict(Counter(a for a,b in zip(src,rows,strict=True) if not b['linked'][v])))
            details[v][m]=item
    return details


def switches(rows):
    y=col(rows,'truth')
    group=col(rows,'group')
    cluster=col(rows,'cluster')
    changed=sum(col(rows,'changed'))
    details={}
    for m in PRIMARY:
        old=verdict(rows,m,'lex')
        new=verdict(rows,m,'focus')
        require(all(x==z or row['changed'] for x,z,row in zip(old,new,rows,strict=True)),
                'Predictions changed for identical text')
        net=compare(y,old,new,group,cluster)
        repair=sum(a!=g and r['changed'] for g,a,r in zip(y,old,rows,strict=True))
        details[m]=dict(changed_output=sum(a!=b for a,b in zip(old,new,strict=True)),
            total_changed_inputs=changed,errors_on_changed=repair,net=net)
    return details


def summarize(rows,is_main):
    y=col(rows,'truth')
    require(Counter(y)==({'S':200,'R':200} if is_main else {'R':200}),'Unexpected news panel')
    pairs=defaultdict(list)
    for r in rows:
        pairs[r['group']].append(r)
    require(len(pairs)==200 and all(len({x['cluster'] for x in p})==1 and
            sorted(col(p,'truth'))==(['R','S'] if is_main else ['R']) for p in pairs.values()),
            'Grouping mismatch')
    cluster=col(rows,'cluster')
    group=col(rows,'group')
    summary=describe(rows)
    decision={view:gate(y,verdict(rows,'D',view),verdict(rows,'X'),group,cluster)
              for view in ('lex','focus')}
    refs=[summary[k]['D'] for k in ('lex','focus')]
    gaps={m:shortfall(summary['focus'][m],refs) for m in FULL}
    changes={m:differences(y,verdict(rows,m),verdict(rows,'X')) for m in FULL if m!='X'}
    return dict(summary=summary,acceptance=decision,shortfalls=gaps,changes_to_x=changes,
        selection=switches(rows),controls=stress(rows),slices=filter_stats(rows),
        n=len(rows),changed=sum(col(rows,'changed')),numbers=sum(col(rows,'number')),
        reporting=sum(col(rows,'reported')),media=sum(col(rows,'media')),
        sham_overlap=sum(r['linked']['sham'] for r in rows),
        passed_numerical=all(v['passed_numerical'] for v in decision.values()))


def produce(name,write):
    require(name in DATASETS,'Unexpected exam')
    selected=frozen()[-1]
    pred,fp=predictions(name)
    rows=assemble(name,labels(name),pools.get(name,True),pred)
    report={}
    for section in ('balanced','risk'):
        report[section]=summarize([v for v in rows if v['panel']==section],section=='balanced')
    verdict=all(v['passed_numerical'] for v in report.values())
    for k,v in report.items():
        a=v['summary']['focus']['X']
        print(name,k,{f:a[f] for f in ('n','correct','strict','missed','fp')},
              v['passed_numerical'],flush=True)
    folder=RUN/'comparisons'
    digest=save(folder/(name+'.json'),dict(rows=rows,report=report,passed_numerical=verdict),write)
    return stamp(folder/(name+'.lock.json'),dict(files=bind(FILES),model=selected,reading=fp,
        inputs=metadata(name)[1],key=pools.plan(name)[1],payload=digest),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('seal','verify'))
    cli.add_argument('groups',nargs='+',choices=DATASETS)
    args=cli.parse_args()
    for name in args.groups:
        print(name,produce(name,args.verb=='seal'),flush=True)
