"""Fully label-blind lexical ranking and a second, diversified query."""
import math
from collections import Counter
from direct_study.overlap import words,COMMON
from .core import rank,require

IMPORTANT=set('he she only all not no never every until within since before after between least more less under over than'.split())


def tokens(s):
    # Keep years, comparators and negation. Normalize common inflections without a trained model.
    def stem(t):
        if len(t)>5 and t.endswith('ies'):
            return t[:-3]+'y'
        if len(t)>4 and t.endswith('s') and not t.endswith(('ss','is','us')):
            return t[:-1]
        return t
    return [stem(t) for t in words(s) if t in IMPORTANT or t not in COMMON]


def key(w):
    return 1.8 if w.isdigit() else 1.25 if w in IMPORTANT else 1.


def pick(text,pool,k=2,extract=None):
    require(1<=k<=len(pool),'Unmatched passage budget')
    doc=[Counter(tokens(p)) for p in pool]
    n=len(doc)
    length=[sum(c.values()) for c in doc]
    avg=sum(length)/n or 1.
    df=Counter(w for d in doc for w in d)
    idf={w:math.log1p((n-f+.5)/(f+.5)) for w,f in df.items()}
    query=set(tokens(text))
    def score(i,q):
        d=doc[i]
        return math.fsum(idf[w]*key(w)*d[w]*2.2/(d[w]+1.2*(.25+.75*length[i]/avg))
                         for w in sorted(q) if w in d)
    lex=[score(i,query) for i in range(n)]
    # The first passage is fixed. Greedily cover still missing facts, discount duplicate fragments.
    reminders=[set(tokens(f['proposition'])) for f in extract['facts']] if extract else []
    result=[]
    for j in range(k):
        covered={w for i in result for w in doc[i]}
        def utility(i):
            raw=lex[i]
            if not j or extract is None:
                return raw
            bonus=score(i,query-covered)
            for q in reminders:
                if q:
                    bonus+=score(i,q-covered)*(1-len(q & covered)/len(q))/max(1,len(reminders))
            overlap=len(doc[i].keys() & covered)/max(1,len(doc[i]))
            return raw*(1-.55*overlap)+1.25*bonus
        result.append(max((i for i in range(n) if i not in result),
                          key=lambda i:(utility(i),rank('retrieval',text,pool[i]))))
    return result
