"""A diagnostic information intervention. No labels or classifier outputs enter sentence selection."""
from collections import Counter
from dataclasses import dataclass
import re

from direct_study.common import QUESTION, check_packet, object_sha, require
from direct_study.external import clean, cue
from direct_study.overlap import shingles, terms, words
from evidence_study.quantities import (MONEY, NUMBER, TIGHT, RATIO, EXTRA, amounts, calendar,
                                       scale_value)

ARMS = {'full':'','no_value':'N','no_unit':'U','no_year':'Y','context':'NUY'}
GAP = '[...]'
# Deliberately exclude speech and evaluation cues. Residual style/content leakage is still possible.
EXCLUDE = re.compile(
    r'["“”„«»<>|@{}\[\]!?]|\.{2}|…|(?:^|\s)[‘\x27]|'
    r'\b(?:i|we|our|us|my|you|your|he|she|this|these|that.s|claims?|claimed|'
    r'statement|verif\w+|say[si]?|saying|said|told|article|reporter|writer|readers?|'
    r'tweets?|tweeted|facebook|whatsapp|viral|posts?|share[ds]|memes?|story|caption|'
    r'conclu\w+|check\w*|fact[\s-]?check\w*|evaluat\w+|assert\w*|factually|'
    r'judg\w+|rate[ds]|score[ds]?|rumou?rs?|ridiculous|evidence|support\w*|confirm\w*|'
    r'confus\w+|disput\w*|refut\w+|myths?|half-truth|clarif\w+|afp|reuters|ap news|'
    r'manipulat\w*|doctor(ed|ing)|fabricat\w*|misinform\w*|misrepresent\w*|'
    r'no proof|did not happen|no basis|bogus|contradict\w+|examin\w+|aforementioned|'
    r'correction|editor|according to the post|satir\w*|screenshot|the assertion|'
    r'finally|in sum|in short|overall|bottom line|consequently|therefore|indeed|however|'
    r'in reality|in fact|actually|in other words|proves?|compares? with the claim|'
    r'false\w*|inconsisten\w*|conflict\w*|suggests|unsupported|lack of|'
    r'fact|denied|made up|proof|proven|agreed|apparently|fraud\w*|real|exact(?:ly)?|authentic\w*|portray\w*|'
    r'fact-check\w*|decepti\w+|distort\w+|mislead\w*|deceiv\w*)\b|'
    r'\b\w+\.(?:org|gov|edu|net|com|co|io|ly)\b',re.I)
PREFIX = re.compile(r'\b(?:mr|mrs|ms|dr|rev|inc|gen|sen|gov|rep|st|prof|jr|sr|no|jan|feb|mar|apr|'
                    r'jun|jul|aug|sep|sept|oct|nov|dec|[a-z])\.$',re.I)


@dataclass(frozen=True,order=True)
class Span:
    a: int
    b: int
    kind: str


def spans(text):
    """Within *recognized* amounts only, keep numeric mantissas separate from their unit spans."""
    dates = [Span(i,j,'Y') for i,j,_ in calendar(text)]
    tagged = dates.copy()
    for m in amounts(text):
        a,b = m.start,m.end
        matches = [h for regex in (NUMBER,TIGHT) if (h:=regex.match(text,a)) and h.end()<=b]
        if not matches or any(a<x.b and b>x.a for x in dates):
            continue
        h = max(matches,key=lambda x:x.end())
        left,right = h.start('num'),h.end()
        if h['sign']:
            tagged.append(Span(*h.span('sign'),'N'))
        for name in MONEY:
            if h[name]:
                tagged.append(Span(*h.span(name),'U'))
        ratio = RATIO.match(text,right)
        if ratio and ratio.end()==b:
            # "one in ten" is a single quantified fraction without an explicit unit word.
            right = b
        elif scale_value(h['scale'])==100 and h['num'].isalpha():
            tail = EXTRA.match(text,right)
            if tail and tail.end()<=b:
                right = tail.end()
        tagged.append(Span(left,right,'N'))
        if right<b:
            tail = text[right:b].lstrip()
            if tail:
                tagged.append(Span(b-len(tail),b,'U'))
    parts = []
    for p in sorted(tagged):
        require(p.kind in 'NUY' and 0<=p.a<p.b<=len(text) and (not parts or parts[-1].b<=p.a),
                'Incorrect numeric boundary')
        if parts and p.kind==parts[-1].kind and p.a==parts[-1].b:
            parts[-1] = Span(parts[-1].a,p.b,p.kind)
        else:
            parts.append(p)
    return tuple(parts)


def mask(s,parts,hide):
    for cell in reversed(parts):
        if cell.kind in hide:
            s = s[:cell.a]+GAP+s[cell.b:]
    return s


def statements(body):
    text = clean(body)
    start = 0
    for cut in re.finditer(r'(?<=[.!?])\s+',text):
        if PREFIX.search(text[max(0,cut.start()-10):cut.start()]):
            continue
        yield text[start:cut.start()]
        start = cut.end()
    if start<len(text):
        yield text[start:]


def select(text,original,body,blocked):
    query = terms(text)
    basis = {m.unit for m in amounts(text)}-{'number'}
    phrase = ' '+' '.join(words(text))+' '
    old = [terms(s) for s in original]
    pool = []
    for index,s in enumerate(statements(body)):
        if not (s.endswith('.') and (s[0].isupper() or s[0].isdigit() or s[0] in '$£€')
                and 8<=len(s.split())<=55 and len(s)<=390):
            continue
        if cue(s) or EXCLUDE.search(s) or phrase in ' '+' '.join(words(s))+' ':
            continue
        keys = terms(s)
        overlap = {w for w in query&keys if w.isalpha() and len(w)>2}
        if not overlap or len(keys-query)<4 or blocked.intersection(shingles(s)):
            continue
        found = spans(s)
        kinds = {v.kind for v in found}
        if not kinds&{'N','Y'}:
            continue
        common = basis & {m.unit for m in amounts(s)}
        score = (len(overlap),bool(common),len(kinds),-index)
        pool.append((score,index,s,keys,found))
    kept = []
    for _,index,s,keys,found in sorted(pool,reverse=True):
        if any(100*len(keys&z)>=60*len(keys|z) for z in old):
            continue
        kept.append((index,s,found))
        old.append(keys)
        if len(kept)==2:
            break
    return sorted(kept)


def additions(row,body,blocked):
    check_packet(row)
    kept = select(row['text'],[e['answer'] for e in row['evidence']],body,blocked)
    sizes = Counter(x.kind for i,s,items in kept for x in items)
    index,packets = {},{}
    for key,hide in ARMS.items():
        if not kept:
            index[key] = None
            continue
        extra = [dict(question=QUESTION,answer=mask(s,items,hide)) for i,s,items in kept]
        evidence = row['evidence']+extra
        tag = 'Z-'+object_sha([row['id'],evidence])[:18]
        new = dict(row,id=tag,evidence=evidence)
        check_packet(new)
        index[key] = tag
        require(tag not in packets or packets[tag]==new,'Input collision')
        packets[tag] = new
    audit = dict(n=len(kept),spans={k:sizes[k] for k in 'NUY'},arms=index,
                 positions=[[i,[[p.a,p.b,p.kind] for p in marks]] for i,_,marks in kept])
    return list(packets.values()),audit
