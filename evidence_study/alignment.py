"""Typed, inspectable features on retrieved text only. A match is neither proof nor a label."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re

from direct_study.common import read, require
from direct_study.predict import normalize
from evidence_study.quantities import (MONEY, SMALL, TENS, SCALE, STOP, TERM, Mention, amounts,
                                      year_roles)

EXCLUDE = set(SMALL)|set(TENS)|set(SCALE)|set(STOP)
CUES = (
    r"\b(no|not|never|cannot|neither|without|nor|none|nothing)\b|n't\b",
    r'\b(only|every|all|each|sole|first|last|always|ever|record|highest|lowest|most)\b',
    r'\b(might|may|can|could|should|will|would|if|expected|predicted|planned|projected|estimated)\b',
    r'\b(according|announced|says|said|states|posted|reports|wrote|statement|told|claims|claimed)\b',
    r'\b(photo|picture|video|image|meme|viral|posts?|online|social|media|shared|tweet)\b',
    r'\b(instead|except|despite|but|however|though|although|yet|unlike|rather|different|actually)\b',
)
CHRONO = (
    r'\b(today|current|currently|now|recently|this|last|ago|past|previous|next|within)\b',
    r'\b(rise|increase|jump|growth|climb|grew|grown|up|raised|higher|more|increased|rose)\b',
    r'\b(decrease|decline|fall|fell|less|down|lower|reduction|decreased|dropped|cut)\b',
    r'\b(after|before|since|until|from|between|by|over|during|between|period|through|than)\b',
    r'\b(inflation|real|nominal|share|ratio|average|mean|median|rate|per|capita|relative|growth)\b',
)
MONTH = re.compile(r'\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b',re.I)


def fraction(a,b):
    return a/b if b else 0.


def indicators(s,docs,tests):
    values = {}
    ev = ' '.join(docs)
    for i,test in enumerate(tests):
        a,b = [bool(re.search(test,t,re.I)) for t in (s,ev)]
        values.update({f'claim_{i}':a, f'ev_{i}':b, f'both_{i}':a and b})
    return values


def tokens(text):
    return [w for w in TERM.findall(text.casefold()) if w not in EXCLUDE and len(w)>1]


def grams(seq,k):
    return set(zip(*(seq[i:] for i in range(k))))


def lexical(text,docs):
    """Remove explicit numeral words/digits from lexical overlap, retaining ordinary words."""
    a = tokens(text)
    blocks = [tokens(t) for t in docs]
    values = indicators(text,docs,CUES)
    values['words'] = len(a)
    values['docs'] = len(blocks)
    values['ev_words'] = sum(map(len,blocks))
    values['questions'] = '?' in text
    values['quotes'] = any(q in text for q in ('"','“','”'))
    for n in (1,2,4):
        phrases = grams(a,n)
        keys = [grams(u,n) for u in blocks]
        total = set.union(*keys)
        size = len(phrases)
        values[f'coverage_{n}'] = fraction(len(phrases&total),size)
        values[f'best_{n}'] = fraction(max(len(phrases&k) for k in keys),size)
        values[f'first_{n}'] = fraction(len(phrases&keys[0]),size)
        values[f'novel_{n}'] = fraction(len(total-phrases),len(total))
        values[f'jaccard_{n}'] = max(fraction(len(phrases&k),len(phrases|k)) for k in keys)
        values[f'repeated_{n}'] = fraction(sum(sum(w in k for k in keys)>=2 for w in phrases),size)
    return values


def overlap(a,b):
    x,y = set(a),set(b)
    return fraction(len(x&y),len(x|y))


def proximity(x,y):
    return abs(x-y)/max(abs(x),abs(y),1)


def consistent(a,b):
    """Check only surface numeric consistency, never semantics or evidence independence."""
    x,y = a.value,b.value
    return {'gt':y>x,'ge':y>=x,'le':y<=x,'lt':y<x,
            'eq':x==y,'approx':proximity(x,y) <= Fraction(5,100)}[a.op]


def compatibility(a,b):
    """A dimension or rate mismatch is a reason to check scope, not to declare a contradiction."""
    if a.unit!=b.unit:
        return 'unknown' if 'number' in (a.unit,b.unit) else 'different_unit'
    if a.scope!=b.scope:
        return 'different_denominator'
    if a.year and b.year and a.year!=b.year:
        return 'different_year'
    if a.year and not b.year:
        return 'missing_year'
    return 'untyped' if a.unit=='number' else 'comparable'


def mapping(a,others):
    pairs = [(b,compatibility(a,b),overlap(a.around,b.around)) for b in others]
    typed = [b for b,v,k in pairs if v=='comparable']
    raw = [b for b in others if b.face==a.face]
    return dict(
        face=bool(raw),same_value=any(a.value==x.value for x in others),
        same_unit=a.unit!='number' and any(a.unit==x.unit for x in others),
        dimension_mismatch=any(v=='different_unit' and (k>0 or b.face==a.face) for b,v,k in pairs),
        identical_face_wrong_unit=any(v=='different_unit' and b.face==a.face for b,v,k in pairs),
        percent_points=any({a.unit,b.unit}=={'%','pp'} for b in others),
        rate_mismatch=any(v=='different_denominator' for b,v,k in pairs),
        scale_mismatch=any(a.face==b.face and a.value!=b.value for b in typed),
        compatible=bool(typed),exact=any(a.value==b.value for b in typed),
        converted=any(a.value==b.value and a.factor!=b.factor for b in typed),
        valid_comparison=any(consistent(a,b) for b in typed),
        comparator_disagreement=any(not consistent(a,b) for b in typed),
        similar=any(proximity(a.value,b.value)<=Fraction(1,20) for b in typed),
        similar_ignoring_type=any(proximity(a.value,b.value)<=Fraction(1,20) for b in others),
        nearest_gap=float(min([proximity(a.value,b.value) for b in typed]+[1])),
        wrong_year=any(v=='different_year' for b,v,k in pairs),
        only_wrong_year=bool(pairs) and not typed and any(
            b.value==a.value and v=='different_year' for b,v,k in pairs),
        absent_year=any(v=='missing_year' for b,v,k in pairs),
        nearest_semantic=max([k for b,v,k in pairs]+[0]),
        anchor_match=max([k for b,v,k in pairs if v=='comparable' and consistent(a,b)]+[0]),
        face_anchor=max([k for b,v,k in pairs if a.face==b.face]+[0]),
        anchor_different_value=max([k for b,v,k in pairs if v=='comparable' and not consistent(a,b)]+[0]),
        aligned_year=bool(a.year) and any(b.year==a.year and b.value==a.value for b in others),
        equal_bare=any(v=='untyped' and a.value==b.value for b,v,k in pairs))


KEYS = tuple(mapping(Mention(0,1,'0',Fraction(0),Fraction(1),'number'),()))


def period(text,docs):
    a = year_roles(text)
    y = {k for k,_ in a}
    base = {k for k,t in a if t=='base'}
    per = [year_roles(v) for v in docs]
    z = {k for item in per for k,_ in item}
    ref = {k for item in per for k,t in item if t=='base'}
    ma = {s.lower() for s in MONTH.findall(text)}
    mb = {s.lower() for s in MONTH.findall(' '.join(docs))}
    return dict(years=len(y),ev_years=len(z),dated=bool(y),time_series=len(y)>1,
                year_found=bool(y&z),year_cover=fraction(len(y&z),len(y)),missing_year=bool(y-z),
                alternative_year=bool(z-y),year_not_found=bool(y and z and not y&z),
                base_found=bool(base&z),base_absent=bool(base-z),base_role=bool(base&ref),
                same_period=bool(y) and any(y <= {k for k,_ in v} for v in per),
                any_month=bool(ma),same_month=bool(ma&mb),other_month=bool(ma and mb and not ma&mb))


def quantity(text,docs):
    values = {**indicators(text,docs,CHRONO),**period(text,docs)}
    a = amounts(text)
    b = [v for t in docs for v in amounts(t)]
    for prefix,ms in [('claim',a),('ev',b)]:
        categories = {
            'any':lambda q:True,'untyped':lambda q:q.unit=='number','pct':lambda q:q.unit=='%',
            'points':lambda q:q.unit=='pp','duration':lambda q:q.unit in ('months','years','hours'),
            'money':lambda q:q.unit in MONEY,'scaled':lambda q:q.factor!=1,'period':lambda q:bool(q.year),
            'boundary':lambda q:q.op not in ('approx','eq'),'approx':lambda q:q.op=='approx',
            'rate':lambda q:bool(q.scope),'fraction':lambda q:q.value.denominator!=1,
        }
        for name,test in categories.items():
            values[prefix+'_'+name] = sum(bool(test(q)) for q in ms)
    vals = [mapping(q,b) for q in a]
    for key in KEYS:
        xs = [v[key] for v in vals]
        values['rate_'+key] = fraction(sum(xs),len(xs))
        values['any_'+key] = max(xs,default=0)
    values['full_match'] = bool(a) and all(w['valid_comparison'] for w in vals)
    values['face_only'] = any(w['face'] and not w['valid_comparison'] for w in vals)
    return values


def inspect(row):
    text = row['text']
    docs = [e['answer'] for e in row['evidence']]
    result = []
    for a in amounts(text):
        rows = []
        for i,v in enumerate(docs,1):
            for b in amounts(v):
                rows.append(dict(evidence=i,span=[b.start,b.end],surface=b.surface,
                                 unit=b.unit,base_value=str(b.value),rate=b.scope,year=b.year,
                                 alignment=compatibility(a,b),consistent=consistent(a,b)
                                 if compatibility(a,b)=='comparable' and b.op=='eq' else None,
                                 nearby_words_overlap=round(overlap(a.around,b.around),3)))
        result.append(dict(span=[a.start,a.end],surface=a.surface,unit=a.unit,base_value=str(a.value),
                           rate=a.scope,year=a.year,operator=a.op,evidence=rows))
    return dict(id=row['id'],claim_year_roles=year_roles(text),measurements=result,period=period(text,docs),
                warning='Surface checks only. Confirm scope, dates, source independence and missing conditions.')


def blocks(rows):
    import numpy as np
    require(rows==normalize(rows),'Input identity changed')
    values = {}
    features = {}
    for name,func in [('lexical',lexical),('quantity',quantity)]:
        group = [func(r['text'],[e['answer'] for e in r['evidence']]) for r in rows]
        keys = sorted(group[0])
        require(all(sorted(t)==keys for t in group),'Inconsistent features')
        values[name] = np.array([[t[k] for k in keys] for t in group],dtype=np.float64)
        features[name] = keys
    return values,features


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('inputs',type=Path)
    rows = normalize(read(cli.parse_args().inputs))
    print(json.dumps([inspect(r) for r in rows],ensure_ascii=False,indent=2))
