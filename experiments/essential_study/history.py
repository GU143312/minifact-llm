"""Build a compact *exclusion-only* index. Never open answers or run any reserved split."""
import csv
import hashlib

from direct_study.overlap import Index,shingles
from .core import DATA,RUN,EXP,sha,read,persist,digest_code,bind,stamp,require


def passage_hashes(text):
    # Stable fixed-width digests instead of storing several million private sequences.
    return {hashlib.blake2b(' '.join(t).encode('utf8'),digest_size=12).digest() for t in shingles(text)}


class History(Index):
    def reason(self,text,article='',snippets=()):
        s=super().reason(text,article)
        if s:
            return s
        if any(not self.evidence.isdisjoint(passage_hashes(s)) for s in snippets):
            return 'shared_passage'
        return None

    def add(self,text,article='',snippets=()):
        super().add(text,article)
        for s in snippets:
            self.evidence.update(passage_hashes(s))


def sources():
    prior=EXP/'transfer_20261214'
    packets=[prior/'data/packets.json',prior/'qa_20261214/data/packets.json',
             EXP/'retrieval_20261215/prepared/climate.json',RUN/'data/dev.json',RUN/'data/legacy60.json']
    for pattern in ('direct_20261214/data/*.inputs.json','evidence_20261214/quantities/data/*.inputs.json',
                    'alignment_20261216/prepared/*.inputs.json'):
        # Only the claim and evidence index, including source texts held out from fitting.
        packets+=sorted(EXP.glob(pattern))
    originals=[DATA/'averitec'/(s+'.json') for s in ('train','dev')]
    csvs=[DATA/'liar2_20261214'/(s+'.csv') for s in ('train','valid','test')]
    climate=EXP/'retrieval_20261215/prepared/climate.pool.json'
    return packets,originals,csvs,climate


def manifest():
    packets,originals,csvs,climate=sources()
    return {str(p.relative_to(EXP.parent).as_posix()):sha(p) for p in (*packets,*originals,*csvs,climate)}


def build():
    ix=History()
    packets,originals,csvs,climate=sources()
    for p in packets:
        for r in read(p):
            ix.add(r['text'],snippets=[a['answer'] for a in r.get('evidence',[])])
    for p in originals:
        for r in read(p):
            ix.add(r['claim'],snippets=[a['answer'] for q in r['questions'] for a in q['answers']
                   if isinstance(a.get('answer'),str)])
    for p in csvs:
        with p.open(encoding='utf-8-sig',newline='') as stream:
            for r in csv.DictReader(stream):
                ix.add(r['statement'],snippets=[r['justification'] or ''])
    for s in read(climate):
        ix.evidence.update(passage_hashes(s))
    return ix


def prior(create=False):
    path=RUN/'history'
    p=path/'claims.json'
    q=path/'shingles.bin'
    lock=path/'lock.json'
    if create and not lock.exists():
        ix=build()
        print('indexed',len(ix.texts),len(ix.evidence),flush=True)
        persist(p,[' '.join(v) for v in sorted(ix.texts)],True)
        if not q.exists():
            with q.open('xb') as out:
                for v in sorted(ix.evidence):
                    out.write(v)
    else:
        ix=History()
        for s in read(p):
            ix.add(s)
        b=q.read_bytes()
        require(len(b)%12==0,'Broken fingerprint file')
        ix.evidence.update(b[i:i+12] for i in range(0,len(b),12))
    spec=dict(code={**digest_code('history.py'),**bind(['direct_study/overlap.py'])},
              sources=manifest(),texts=sha(p),passages=sha(q),n=len(ix.texts),m=len(ix.evidence))
    key=stamp(lock,spec,create)
    return ix,key


if __name__=='__main__':
    _,a=prior(True)
    del _
    ix,b=prior()
    require(a==b,'Changed history')
    print(b,len(ix.texts),len(ix.evidence))
