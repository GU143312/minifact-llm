"""Post-outcome reading notes. Private evidence positions never go into the portable table."""
from collections import Counter

from .core import RUN, inputs, labels, read, sha, require, unique
from . import ledger, followup

NOTES_SHA='75e2c79e537275d9957392a0fa4dedabfffc9e83101aab075070d37dc8185561'


def anchor(parts,ref):
    index=ref['ref']
    require(1<=index<=len(parts),'Missing answer')
    txt=parts[index-1]['answer']
    a,b,q=ref['start_idx'],ref['end_idx'],ref['quote']
    require(0<=a<b<=len(txt) and txt[a:b]==q and txt.count(q)==1,'Excerpt drift')
    return index


def decisions(links,first,size):
    require(0<first<size and all(x['code'] in ('S','U','R') and 0<=x['ref']<=size
            and (x['code']=='U' or x['ref']) for x in links),'Foreign link')
    new=[b for b in links if b['ref']>first]
    return dict(parse=bool(links),points_to_new=bool(new),
                supports_new=any(b['code']=='S' for b in new),
                refutes_new=any(b['code']=='R' for b in new),
                unresolved_new=any(b['code']=='U' for b in new))


def cases():
    private=RUN/'audit/conditions23.json'
    require(sha(private)==NOTES_SHA,'Unexpected post-hoc reading notes')
    cards=unique(read(private))
    notes=followup.supplemental_notes()
    key=unique(labels('followup'))
    original=unique(inputs('dev'))
    packets=unique(inputs('followup'))
    scores=ledger.sealed('followup')
    require(cards.keys()==notes.keys()==key.keys() and len(cards)==23,'Wrong audit set')
    out={}
    for code,reading in cards.items():
        r=key[code]
        pid=r['cases']['matched']
        base=original[r['original']]
        full=packets[pid]
        prior=base['evidence']
        merged=full['evidence']
        n,m=len(prior),len(merged)
        require(full['text']==base['text'] and full['context']==base['context'] and
            merged[:n]==prior and [z['answer'] for z in merged[n:]]==[a['note'] for a in notes[code]['add']],
            'Supplement order mismatch')
        require(reading['before'] and all(anchor(prior,q) for q in reading['before'])
            and [anchor(merged,q) for q in reading['extra']]==list(range(n+1,m+1)),
            'Incomplete evidence locations')
        z=scores[pid]
        require(z['length']==m and z['links_valid']==bool(z['links']) and
                 (not z['links'] or z['links']==z['relaxed_links']),'Changed reference numbering')
        out[code]=dict(**reading,output=z['votes']['K'],after=r['after'],
               links=z['relaxed_links'],strict=decisions(z['links'],n,m),
               relaxed=decisions(z['relaxed_links'],n,m))
    return out


def report(rows):
    records=cases()
    target=unique([r for r in rows if 'matched' in r])
    require(records.keys()==target.keys() and
            all(v['output']==target[k]['matched']['K'] and v['after']==target[k]['after']
                for k,v in records.items()),'Incorrect supplement scores')
    def part(items):
        out=dict(n=len(items),responses=dict(Counter(r['output'] for r in items)))
        for tag in ('strict','relaxed'):
            out[tag]={key:sum(r[tag][key] for r in items) for key in items[0][tag]}
            references=[r for r in items if r[tag]['supports_new'] or r[tag]['refutes_new']]
            out[tag]['substantive']=len(references)
            out[tag]['verdict_given_link']=dict(Counter(r['output'] for r in references))
        return out
    values=list(records.values())
    return dict(n=len(values),notes=NOTES_SHA,by_relation=dict(Counter(r['kind'] for r in values)),
          excerpts=sum(len(r['before']) for r in values),additions=sum(len(r['extra']) for r in values),
          overall=part(values),by_reading={label:part([r for r in values if r['after']==label])
                                        for label in 'SRU'})
