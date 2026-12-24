"""Same-person or same-topic background, then restoration of the targeted notes."""
import argparse
from collections import Counter
from .core import (RUN, OUT, read, sha, stamp, inputs, labels, unique, rank, doc, opaque, require,
                   digest_code, save_group, persist)
from .retrieval import pick
from .inference import load_results


def register(create=False):
    plan=RUN/'audit/distractor.plan.json'
    prev=read(plan)
    pool_file=RUN/'data/news.pool.json'
    require(prev['protocol']==sha(OUT/'DISTRACTOR.md') and
            prev['audit']==sha(RUN/'data/enriched.lock.json') and
            prev['base']==sha(RUN/'data/news.lock.json') and
            prev['selection']==digest_code('retrieval.py') and
            read(RUN/'data/news.lock.json')['pool']==sha(pool_file),
            'Study inputs changed')
    materials=unique(inputs('news'))
    full=unique(inputs('enriched'))
    group={r['number']:r for r in labels('enriched')
           if r['before'] in ('U','A') and r['after'] in ('S','R')}
    local=RUN/'audit/distractors.json'
    rows=read(local)
    require(len(rows)==len(group)==38 and set(group)=={x['i'] for x in rows}, 'Incomplete distractors')
    packets,items={},[]
    for rec in rows:
        j=rec['i']
        m=group[j]
        d=materials[m['original']]
        h=full[m['cases']['main']]
        note=rec['note']
        require(rec['org'] and rec['url'].startswith(('https://','http://')) and
                rec['kind'] in ('entity','topic') and rec['why'] and 'http' not in note
                and len(note.split())>10 and note not in [x['answer'] for x in h['evidence']],
                'Unreviewed distractor')
        start=d['evidence']+[note]
        tail=h['evidence'][len(d['evidence']):]
        require(h['text']==d['text'] and h['evidence'][:2]==d['evidence'] and tail,
                'Updated text is not an extension')
        a=doc(d['text'],start,d['context'])
        b=doc(d['text'],start+tail,d['context'])
        packets.update({a['id']:a,b['id']:b})
        items.append(dict(id=m['id'],kind=rec['kind'],number=j,original=d['id'],
                targeted=h['id'],cases=dict(background=a['id'],restored=b['id']),
                length=len(note.split()),extra=sum(len(t['answer'].split()) for t in tail)))
    require(len(packets)==76 and not (set(packets)&(materials.keys()|full.keys())),
            'Packet collision')
    data=save_group('distractor',packets,items,create)
    lock=stamp(RUN/'data/distractor.lock.json',dict(data=data,plan=sha(plan),notes=sha(local),
            code=digest_code('distractor.py','retrieval.py')),create)
    print(lock,Counter(r['kind'] for r in items))
    return lock


def locate(text,pool,added,background,facts):
    require(len(added)>0 and len(set(pool+added+[background]))==len(pool)+len(added)+1,
            'Repeated element in diagnostic pool')
    values=sorted(pool+added+[background],key=lambda line:rank('extended',text,line))
    selection={'lex':pick(text,values),'diverse':pick(text,values,extract={'facts':[]}),
               'target':pick(text,values,extract=facts)}
    out={}
    for name,indices in selection.items():
        selected={values[i] for i in indices}
        require(len(selected)==2 and indices[0]==selection['lex'][0], 'Unequal selection')
        out[name]=dict(any=bool(selected & set(added)), all=set(added)<=selected,
                       background=background in selected, hits=len(selected & set(added)))
    return out


def retrieval(create=False):
    register()
    src=read(RUN/'data/news.pool.json')
    facts=unique(load_results('news','extract'))
    packets=unique(inputs('distractor'))
    rows=[]
    for r in labels('distractor'):
        x=packets[r['cases']['restored']]
        k=opaque(x['text'])
        rows.append(dict(id=k,added=len(x['evidence'])-3,
                    readings=locate(x['text'],src[k]['pool'],[e['answer'] for e in x['evidence'][3:]],
                                    x['evidence'][2]['answer'],facts[k])))
    value=persist(RUN/'audit/distractor.ranking.json',rows,create)
    return stamp(RUN/'audit/distractor.ranking.lock.json',dict(data=value,
        study=sha(RUN/'data/distractor.lock.json'),
        facts=sha(RUN/'generated/news/extract/sealed.json')),create)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('step',choices=['register','retrieval'])
    cli.add_argument('--create',action='store_true')
    flag=cli.parse_args()
    print((register if flag.step=='register' else retrieval)(flag.create))
