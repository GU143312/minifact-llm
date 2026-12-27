"""Opt-in extensions to the frozen Eurostat parser. No dataset, answer key or scores."""
from dataclasses import replace
from decimal import Decimal
import re

from . import bulletin_reader as b


def previous_month(text, report):
    """In some early reports 'previous month' lacks the article; preserve original offsets."""
    insert = [m.end() for m in re.finditer(r'\b(?:in|with) (?=previous month\b)', text)]
    b.accept(len(insert)==1)
    cut = insert[0]
    expanded = text[:cut]+'the '+text[cut:]
    def original(n):
        return n-min(4,max(0,n-cut))
    terms = b.read_statement(expanded,report)
    b.accept(all(c.at==report for c in terms if c.operation=='direction'))
    return [replace(c,positions=tuple((original(i),original(j)) for i,j in c.positions)) for c in terms]


def repeat_reference(text, report):
    """Bind a second month to the same prior rate and/or trend. No inferred value for stability."""
    m = re.fullmatch(fr'(?P<head>.+?) (?:and|as well as) (?P<prep>in|with) (?P<date>{b.TIME})\.',text)
    b.accept(m)
    terms = b.read_statement(m['head']+'.',report)
    b.accept(len(terms) in (2,3))
    head, trend = terms[0],terms[-1]
    other = b.month(m['date'],report)
    b.accept(head.series==trend.series=='all' and head.operation=='level' and
             trend.operation=='direction' and trend.at==head.at and trend.region==head.region and
             other<head.at and other!=trend.before)
    if 'previous month' in text or 'same month' in text:
        b.accept(head.at==report)
    def attach(term):
        # The period of the first comparison is the only piece that is not shared.
        originals = [p for p in term.positions if re.fullmatch(b.TIME,text[slice(*p)])
                     and b.month(text[slice(*p)],report)==trend.before]
        b.accept(len(originals)==1)
        return tuple(p for p in term.positions if p!=originals[0])+(m.span('date'),)
    if m['prep']=='in':
        b.accept(len(terms)==3 and trend.expected!=0)
        ref = terms[1]
        b.accept(ref.operation=='level' and ref.at==trend.before and ref.region==head.region
                 and ref.series==head.series)
        terms.append(replace(ref,at=other,positions=attach(ref)))
    else:
        b.accept(len(terms)==2 and trend.expected==0)
    terms.append(replace(trend,before=other,positions=attach(trend)))
    return terms


def coordinated_change(text, report):
    """A duplicated absolute change or a separately specified zero change."""
    start = fr'Compared (?:with|to) (?P<old>{b.TIME}), (?P<young>youth )?unemployment '
    value = fr'(?P<verb>increased|decreased) by (?P<n>{b.NUM}) (?P<unit>thousand|million)'
    first = fr' in the (?P<a>{b.REGION})'
    second = fr' in the (?P<z>{b.REGION})\.'
    m = re.fullmatch(start+value+r'(?: both)?'+first+r' (?:and|as well as)'+second,text)
    if m:
        assignments = (('a',True),('z',True))
    else:
        stable = r'(?P<stable>remained unchanged)'
        join = r'(?:, while (?:it )?| and )'
        m = re.fullmatch(start+value+first+join+stable+second,text)
        if m:
            assignments = (('a',True),('z',False))
        else:
            m = re.fullmatch(start+stable+first+join+value+second,text)
            b.accept(m)
            assignments = (('a',False),('z',True))
    when = b.month(m['old'], report)
    quantity = b.scaled(m['n'],m['unit'])
    b.accept(m['a']!=m['z'] and when<report and quantity>0)
    group = 'young' if m['young'] else 'count'
    trials = []
    for geo, measured in assignments:
        names = ('verb','n','unit') if measured else ('stable',)
        pieces = b.spans(m,'old','young',geo,*names)
        trials.append(b.Test(m[geo],group,report,'delta' if measured else 'direction',when,
                             quantity*b.SIGNS[m['verb']] if measured else Decimal(0),pieces))
    return trials


def parse(text, report):
    b.accept(isinstance(text,str) and 0<len(text)<=1200 and text.endswith('.') and text.isprintable())
    b.accept(all(sum(ch.isdigit() for ch in m[0])<=18 for m in b.DIGIT.finditer(text)))
    standard = text.replace('seasonally-adjusted','seasonally adjusted')
    if standard.startswith('Compared '):
        terms = coordinated_change(standard,report)
    elif re.search(r'\b(?:in|with) previous month\b',standard):
        terms = previous_month(standard,report)
    elif re.search(fr' (?:and|as well as) (?:with|in) {b.TIME}\.$',standard):
        terms = repeat_reference(standard,report)
    else:
        b.accept(standard!=text)
        terms = b.read_statement(standard,report)
    b.accept(all(0<=i<j<=len(text) for c in terms for i,j in c.positions))
    for m in b.DIGIT.finditer(text):
        b.accept(any(i<=m.start() and m.end()<=j for c in terms for i,j in c.positions))
    return terms


def evaluate(doc):
    """Return the frozen result unchanged if its parser accepts the entire statement."""
    prior = b.evaluate(doc)
    if prior['parsed']:
        return prior
    try:
        report, table = b.decode([item['answer'] for item in doc['evidence']])
        checks = [t.evaluate(table) for t in parse(doc['text'],report)]
    except (KeyError,IndexError,ValueError,ArithmeticError):
        return prior
    return dict(parsed=True,checks=checks,B=b.judge([c['ok'] for c in checks]))
