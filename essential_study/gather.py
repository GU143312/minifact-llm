"""Join completed predictions and references. Model workers never import this module.

Private row tags remain under the local run folder. The public scorecard only
includes de-identified numeric decisions for the two external benchmark panels.
"""
from collections import Counter
from .core import RUN, read, sha, inputs, labels, require, unique, opaque, persist, rank
from . import ledger, semantic, focus
from .inference import load_results

BASIC = ('D','C','P','K','G','P2','K2','G2')
AUX = ('V','W','N','I')
ALL = BASIC + AUX


def extra(path, by_id=False):
    lock = read(path/'sealed.json')
    body = path/'output.json'
    require(lock['output'] == sha(body),'Changed scores')
    data = read(body)
    return unique(data) if by_id else data


def citation(study, key):
    return {v['ref'] for v in study[key] if v['code'] in ('S','R') and v['ref'] > 0}


def facts_at(facts,docs):
    seen={}
    for row in docs:
        fid=opaque(row['text'])
        if fid in seen:
            continue
        entry=facts[fid]
        parts=entry['rows']
        for item in parts:
            for a,b in item['positions']:
                require(0 <= a < b <= len(row['text']) and row['text'][a:b] == item['quote'],
                        'Bad extraction location')
        distinct=len({x['proposition'].strip() for x in entry['facts']})
        seen[fid]=dict(distinct=distinct,empty=not entry['facts'],
                       repeated_item=distinct<len(entry['facts']),proposed=len(parts), located=sum(bool(x['positions']) for x in parts),
                       usable=len(entry['facts']), clean=entry['clean'],
                       repeats=sum(len(x['positions'])>1 for x in entry['facts']))
    require(set(seen)==set(facts), 'Orphan extraction')
    return seen


def rotation_maxima(name):
    """All labels tied for the maximum within each rotation, without model scores."""
    from .core import object_sha
    from .choice import ROLES
    path=RUN/'choices'/name/'rotation'
    files=sorted((path/'journal').glob('*.json'))
    require(read(path/'sealed.json')['journal']==object_sha([sha(f) for f in files]),
            'Unexpected rotation journal')
    top={}
    for f in files[1:-1]:
        for row in read(f)['outputs']:
            k,mode,roles=row['id'].rsplit('_',2)
            m={'plain':'V','hints':'W'}[mode]
            values=row['logp']
            tied=''.join(letter for letter,u in zip(roles,values,strict=True) if u==max(values))
            key=str(ROLES.index(roles))
            group=top.setdefault(k,{}).setdefault(m,{})
            require(key not in group and tied,'Missing or repeated option')
            group[key]=tied
    return top


def table(name, extended=False):
    data=ledger.collect(name)
    if extended:
        opt=extra(RUN/'choices'/name/'rotation',True)
        cls=extra(RUN/'independent_v2'/name)
        maxima=rotation_maxima(name) if name in ('dev','news','science') else None
        if maxima is not None:
            require(maxima.keys()==data.keys(),'Unmatched rotations')
        require(data.keys()==opt.keys()==cls.keys(),'Missing independent or rotation scores')
    output={}
    for k,row in data.items():
        z=dict(row['votes'])
        require(set(z)==set(BASIC),'Missing primary readings')
        meta=dict(clean=row['clean'], count=row['count'], valid=row['links_valid'],
                  valid2=bool(row['relaxed_links']), flat=row['format_p'],
                  nli_deferred=row['nli_deferred'], length=row['length'],
                  item_votes=''.join(b['code'] for b in row['links']),
                  item_votes2=''.join(b['code'] for b in row['relaxed_links']))
        cites={'K':sorted(citation(row,'links')), 'K2':sorted(citation(row,'relaxed_links'))}
        if extended:
            z.update(V=opt[k]['plain']['vote'], W=opt[k]['hints']['vote'], N=cls[k]['N'], I=cls[k]['I'])
            meta.update(use_joint=cls[k]['joint'], unavailable=not cls[k]['used'],
                        raw_fallback=cls[k]['fallback'], partial=cls[k]['omitted'],
                        I_codes=''.join(cls[k]['components']),
                        orders={m:''.join(opt[k][t]['by_order']) for m,t in [('V','plain'),('W','hints')]})
            if maxima is not None:
                meta.update(maxima=maxima[k])
            cites.update(N=cls[k]['top_N'],I=cls[k]['top_I'])
        require(set(z.values())<=set('SRUX'), 'Unknown vote')
        require(all(1<=v<=row['length'] for x in cites.values() for v in x),
                'Evidence number outside packet')
        output[k]=dict(z=z,q=meta,cites=cites,claim=row['claim'])
    return output


def hit(positions,rationales):
    return any(set(v)<=set(positions) for v in rationales)


class Suite:
    def __init__(self,extended=False):
        self.extended=extended
        self.cache={}
        self.data={}

    def fetch(self,name):
        if name not in self.cache:
            self.cache[name]=table(name,self.extended)
        return self.cache[name]

    def dev(self):
        main=self.fetch('dev')
        pending=set(read(RUN/'data/correction.json'))
        inspected=focus.audit()
        checks=unique(labels('masked'))
        extra_notes=unique(labels('followup'))
        require(not checks.keys() & extra_notes.keys(), 'Intervention overlap')
        if self.extended:
            demos={a:extra(RUN/'choices/dev'/a,True) for a in ['example_R','without_example']}
            require(all(t.keys()==main.keys() for t in demos.values()),'Wrong demonstration size')
        values=[]
        for r in labels('dev'):
            id_=r['id']
            k=r['cases']['main']
            old=main[k]
            u=dict(id=id_,group=r['group'],truth=r['truth'],source=r['source'],
                   level=r['level'],phase=r['phase'],human=r['human'],agent=r['agent'],
                   pending=id_ in pending, focus=inspected[id_], main=old['z'], q=old['q'])
            require(bool(r['level']) == (len(set(r['human']))==1), 'Invalid reference')
            if self.extended:
                u['format']={a:t[k]['vote'] for a,t in demos.items()}
            if id_ in checks:
                spec=checks[id_]
                require(r['level']>=2 and spec['truth']==r['human'][0] and spec['original']==k,
                        'Wrong erasure group')
                u.update(basis=spec['basis'],removed=sum(map(len,spec['removed'])))
                if (RUN/'results/masked.json').exists():
                    gap=self.fetch('masked')[spec['cases']['gap']]
                    require(gap['claim']==old['claim'],'Erasure changed statement')
                    u['gap']=gap['z']
            if id_ in extra_notes:
                spec=extra_notes[id_]
                require(spec['original']==k and r['level']==1 and r['agent']=='U',
                        'Wrong follow-up group')
                u.update(after=spec['after'],later=spec['later'])
                for arm,pid in spec['cases'].items():
                    item=self.fetch('followup')[pid]
                    require(item['claim']==old['claim'],'Supplement changed statement')
                    u[arm]=item['z']
            values.append(u)
        require(Counter(x['level'] for x in values)=={0:29,1:32,2:22,3:37} and
                sum(x['pending'] for x in values)==18 and sum('matched' in x for x in values)==23 and
                sum('basis' in x for x in values)==53,'Development denominator drift')
        self.data['dev']=values
        return values

    def bridge(self,partial=False):
        validated=unique(read(RUN/'legacy_semantics.json'))
        alt=self.fetch('reviewed60')
        values=[]
        for tag in (['bridge60'] if partial else ['bridge60','bridge140']):
            data=self.fetch(tag)
            for r in labels(tag):
                key=r['cases']['main']
                orig=data[key]
                require(orig['claim']==r['id'],'Mistaken bridge claim')
                record=dict(id=r['id'], group=r['group'],truth=r['truth'],main=orig['z'],q=orig['q'])
                if tag=='bridge60':
                    match=validated[r['id']]
                    require(alt[key]['claim']==r['id'] and
                            all(orig['z'][m]==alt[key]['z'][m] for m in ('D','C','P','P2')),
                            'Substitution changed direct scores')
                    record.update(review=alt[key]['z'], complete=all(b['intact'] for b in match['matched']),
                                  atomic=all(b['atomic'] for b in match['matched']),
                                  covered=all(b['captured'] for b in match['matched']),
                                  multi=len(match['matched'])>1)
                values.append(record)
        require(len(unique(values))==(60 if partial else 200),'Bad historical sample')
        self.data['bridge']=values
        return values

    def twins(self):
        result=[]
        outputs=self.fetch('twins')
        for r in labels('twins'):
            x,y=(outputs[r['cases'][a]] for a in ['main','gap'])
            require(x['claim']==r['id']==y['claim'],'Masked checklist mismatch')
            result.append(dict(id=r['id'],group=r['group'],truth=r['truth'],axis=r['axis'],
                               main=x['z'],gap=y['z'],q=x['q']))
        require(len(unique(result))==82,'Pair count')
        self.data['twins']=result
        return result

    def benchmark(self,name, retrieval=True, enriched=True):
        require(name in ('news','science'), 'Not a benchmark')
        initial=self.fetch(name)
        corpus=initial.copy()
        if retrieval:
            more=self.fetch(name+'_retrieval')
            require(not more.keys() & initial.keys(),'Recomputed same retrieval input')
            corpus.update(more)
            arms=unique(labels(name+'_retrieval'))
        notes=unique(labels('enriched')) if name=='news' and enriched else {}
        if notes:
            follow=self.fetch('enriched')
        extracts=facts_at(unique(load_results(name,'extract')),inputs(name))
        rows=[]
        used=set()
        for r in labels(name):
            cid=r['id']
            k=r['cases']['main']
            base=initial[k]
            require(base['claim']==cid and extracts[cid]['usable']==base['q']['count'],
                    'Wrong attachment to hypothesis')
            v=dict(id=cid,group=r['group'],truth=r['truth'],main=base['z'],q=base['q'],x=extracts[cid])
            positions={}
            mapping=dict(r['cases'])
            if name=='news':
                v.update({key:r[key] for key in ('site','domain','panel','number','attributed')})
                mapping['lex']=k
                if cid in notes:
                    p=notes[cid]
                    require(p['original']==k and r['panel']=='balanced','Invalid follow-up group')
                    updated=follow[p['cases']['main']] if p['cases'] else base
                    require(updated['claim']==base['claim'] and
                            updated['q']['length']==base['q']['length']+p['additions'],
                            'Wrong supplemental size')
                    v['audit']={a:p[a] for a in ('before','after','content','reason','additions')}
                    v['augmented']=updated['z']
            else:
                v['split']=r['split']
                positions.update(r['views'])
                require(bool(r['rationales'])==(r['truth']!='U'),'Misaligned gold evidence')
            if retrieval:
                chosen=arms[cid]
                require(mapping['lex']==chosen['mapping']['lex'],'Changed search control')
                mapping.update(chosen['mapping'])
                positions.update(chosen['positions'])
                require(len(positions['lead'])==1 and
                        all(len(set(positions[a]))==2 for a in ['lex','diverse','target']),
                        'Unequal evidence budget')
                v['same']={a:mapping[a]==mapping['lex'] for a in ('diverse','target')}
                v['same']['diverse_target']=mapping['diverse']==mapping['target']
            for arm,pid in mapping.items():
                used.add(pid)
                require(corpus[pid]['claim']==cid,'Wrong retrieved document')
                v[arm]=corpus[pid]['z']
            if name=='science' and r['rationales']:
                require(hit(positions['sham'],r['rationales']) and
                    not hit(positions['gap'],r['rationales']) and
                    len(positions['sham'])==len(positions['gap']), 'Failed deletion contrast')
                v['minimum']=min(len(e) for e in r['rationales'])
                v['cover']={a:hit(s,r['rationales']) for a,s in positions.items()}
                v['cited']={m:hit([positions['main'][j-1] for j in c],r['rationales'])
                            for m,c in base['cites'].items()}
                v['citations']={m:len(c) for m,c in base['cites'].items()}
            rows.append(v)
        require(used==corpus.keys() and set(unique(rows))==set(extracts),'Lost packet')
        if retrieval:
            require(arms.keys()==extracts.keys(),'Unmatched extraction')
        if notes:
            require(sum('audit' in e for e in rows)==80 and len(follow)==73,'Lost audit')
        self.data[name]=rows
        return rows

    def run(self):
        self.dev()
        self.bridge()
        self.twins()
        self.benchmark('news')
        self.benchmark('science')
        return self.data


def public(data):
    """No claim, individual vendor judgement, URL or original identifier is exported."""
    allowed={'main','lead','target','diverse','lex','gap','sham','only','truth',
             'panel','site','number','attributed','same','x','split','minimum',
             'cover','cited','citations','q','augmented','audit',
             'transfer','new_transfer','targets','new_targets','obligation','pool','reading','isolation'}
    outcome={}
    for name in ['news','science']:
        rows=data[name]
        indexed=sorted(rows,key=lambda r:rank('anonymous',name,r['id']))
        remap={}
        clean=[]
        for i,r in enumerate(indexed,1):
            entry={k:v for k,v in r.items() if k in allowed}
            # Omit all agent free text. Keep only categorical ratings.
            if 'audit' in entry:
                entry['audit']={k:entry['audit'][k] for k in
                                ('before','after','content','reason','additions')}
            code=remap.setdefault(r['group'],len(remap)+1)
            clean.append(dict(id=i,group=code,**entry))
        outcome[name]=clean
    return outcome
