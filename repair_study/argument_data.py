"""Export only anonymous codes and literal-presence checks, once readings are frozen."""
from argparse import ArgumentParser
from collections import Counter

from record_study.hide import hide
from . import further, further_read, further_results, reference_stats, reasons, sample
from .shared import GROUPS, OUT, code, keyed, locked, need, read, save, sha, stamp


PATH=OUT/'arguments.json'
PROOF=reasons.AREA/'release.json'
FILES=('argument_data.py','reasons.py','reference_stats.py','further_results.py',
       'further_read.py','further.py','sample.py','record_study/hide.py')


def take(layer,page,reading):
    parts=[*page['passages'],page['text']]
    n=Counter()
    for t in reading['citations']:
        k=t['section']
        i,j=t['start'],t['end']
        need(k in (0,1,2) and 0<=i<j<=len(parts[k]) and parts[k][i:j]==t['quote'],
             'Explanation citation out of bounds')
        n[k]+=1
    return dict(layer=layer,target=reading['target'],category=reading['category'],
                topic=reading['topic'],counts=[n[i] for i in range(3)])


def gather():
    observations,endings,stamp0=reasons.finished()
    docs,links,source=further.lookup()
    previous,ref=reference_stats.tables()
    follow=read(further_results.PATH)
    need(follow['inputs']==source,'Wrong W panel')
    groups={}
    totals=Counter()
    for g in GROUPS:
        extra=keyed(follow['groups'][g])
        refs=keyed(previous[g]['items'])
        old=keyed(sample.get(g,True)[0])
        subjects=keyed(sample.get(g)[0])
        numbers=further_read.number(links,g)
        out=[]
        for v in endings[g]:
            j=v['id']
            uid=numbers[j]
            r=old[uid]
            h=r['excerpt']
            p=further_read.content(uid,links,docs)
            literals={s:any(h in para for para in p[s]['passages']) for s in ('J','W')}
            need(refs[j]['literal']==literals['J'] and
                 (not extra[j]['hits']['all'] or literals['W']) and
                 (not literals['J'] or literals['W']),'Broken match between H and J/W')
            audit=None
            if (g,j) in observations:
                layer,page,reading=observations[g,j]
                need(page['text']==hide(p['W']['text'])==hide(subjects[uid]['text']) and
                     page['passages'][0]==hide(h),'Wrong route for annotation')
                audit=take(layer,page,reading)
                totals.update({k:n for k,n in enumerate(audit['counts'])})
            out.append(dict(**v,literal=literals['W'],audit=audit))
        need(len(out)==len(keyed(out))==720,'Closing count')
        groups[g]=out
    summary=locked(reasons.AREA/'end.json')[0]
    need([totals[k] for k in range(3)]==summary['count'],'Citation mismatch')
    plan=locked(reasons.AREA/'plan.json')[0]
    times={k:reasons.time(p).isoformat() for k,p in {
        'followup':further_results.PROOF,'opened':reasons.AREA/'plan.json',
        'finished':reasons.AREA/'end.json'}.items()}
    return dict(phase='posthoc',plan=sha(reasons.RULES),parents=dict(readings=stamp0,
                followup=sha(further_results.PATH),reference=ref),timeline=times,
                bodies=plan['bodies'],selected=summary['n'],citations=summary['count'],groups=groups)


def export(make):
    data=gather()
    digest=save(PATH,data,make)
    return stamp(PROOF,dict(output=digest,code=code(*FILES),parents=data['parents'],
                            procedure=data['plan']),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    print(export(p.parse_args().action=='create'))
