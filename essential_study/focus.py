"""An Agent's single-focus audit on the 120 items. Never use these spans at inference."""
from collections import Counter
import re
from .core import RUN,opaque,unique,inputs,labels,read,require,sha
from .inference import load_results

ANNOTATED='8a61a0139367e11e85cea0c8d8c8c50b8b0c499d5b4ede61d6540e86de7bcdf9'


def audit():
    p=RUN/'focus_alignment.json'
    require(sha(p)==ANNOTATED,'Unregistered focus alignment')
    docs=unique(inputs('dev'))
    facts=unique(load_results('dev','extract'))
    marks=unique(read(p))
    require(set(marks)==set(unique(labels('dev'))),'Incomplete focus file')
    out={}
    for r in labels('dev'):
        v=marks[r['id']]
        k=r['cases']['main']
        f=r['focus']
        text=docs[k]['text']
        claim=opaque(text)
        require(claim==v['hash'] and re.fullmatch(r'[sm1-6]\*?',v['fill']),'Changed focus evaluation')
        a,b=f['start_idx'],f['end_idx']
        require(text[a:b]==f['quote'],'Wrong reference quote')
        y=facts[claim]
        code=v['fill'][0]
        anchored=any(u<=a and b<=w for item in y['facts'] for u,w in item['positions'])
        item=int(code) if code.isdigit() else 0
        require(0<=item<=len(y['facts']),'Out-of-bounds semantic link')
        out[r['id']]=dict(focus='single' if item else {'s':'split','m':'lost'}[code],
              extracted=item,includes_quote=anchored,warning='*' in v['fill'],
              clean=y['clean'],offered=len(y['rows']),usable=len(y['facts']),
              literal=sum(bool(x['positions']) for x in y['rows']))
    return out


def summarize(rows):
    return dict(n=len(rows),status=dict(Counter(x['focus'] for x in rows)),
                cross={k:dict(Counter(x['focus'] for x in rows if x['includes_quote']==b))
                       for k,b in [('span_covers',True),('no_cover',False)]},
                **{k:sum(x[k] for x in rows) for k in ('includes_quote','clean','offered','usable','literal')})
