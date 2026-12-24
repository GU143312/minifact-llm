"""Earlier grammatical forms, independently worded alternatives and conditions on untouched locations."""
from argparse import ArgumentParser
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from itertools import permutations

from direct_study.boundary import bind, stamp
from . import coverage_run as run, slots, crosscheck, records
from .catalog import YEARS, KINDS, catalog, number
from .shared import PREP, T, F, U, order, require, packet, seal_inputs

PHASE = 'coverage_test'
FILES = [*run.FILES,'alignment_study/slots.py','alignment_study/coverage_sample.py',
         'alignment_study/records.py','alignment_study/crosscheck.py']
CONDITIONS = ('registered on public holidays', 'between April and June',
              'in the urban part of the region', 'that occurred at home',
              'registered in the first month of the year','reported by rural clinics',
              'that occurred during the summer')
WHOLE = ('Across the entire region', 'For the region as a whole', 'For the entire area',
         'Taking the whole region together', 'For the whole area', 'Across the full region',
         'For the region in its entirety')


def assign(book):
    prior = slots.excluded(book) | {code for code,*_ in slots.assign(book)}
    remaining = sorted(set(book.eligible)-prior,key=lambda code:order('scope-followup',code))
    require(len(prior)==432 and len(remaining)==94, 'Unexpected earlier selection')
    for i in range(7):
        for op in sorted(slots.OPERATIONS,key=lambda op:order('new-slot',i,op)):
            birth = op in 'ACEGIJ'
            field = ('LBIRTH' if birth else 'DEATH') if op not in 'CDEFGH' else (
                    'GBIRTHRT' if birth else 'GDEATHRT')
            for code in remaining:
                options = sorted(permutations(YEARS,2), key=lambda a:order('new-date',code,a))
                def eligible(ys):
                    a,b = (book.index[code,y,field].value for y in ys)
                    return a!=b and (op not in 'IJKL' or
                           ((i!=3 or ys[0]<ys[1]) and (op in 'IK')==(a>b) and abs(a-b)<min(a,b)))
                dates = next((ys for ys in options if eligible(ys)),None)
                if dates is not None:
                    break
            else:
                raise ValueError('Unsuitable comparison')
            remaining.remove(code)
            yield i,code,field,dates,op


def alternative(entry,z,op,amount,i):
    """Write a different surface form while retaining the order of the two literal years."""
    geo,y = entry.name,entry.year
    event = KINDS[entry.series][0].lower()
    v = number(amount) if op in 'CDEFGH' else format(int(amount), ',')
    if op in 'AB':
        return (
            f'There were {v} {event} in {geo} in {y}.',
            f'The {y} figure for {event} in {geo} stood at {v}.',
            f'In {y}, {geo} logged {v} {event}.',
            f'The annual count of {event} in {geo} reached {v} in {y}.',
            f'A total of {v} {event} were recorded in {geo} in {y}.',
            f'In {geo} the recorded number of {event} for {y} was {v}.',
            f"{geo}'s tally for {y} was {v} {event}."
        )[i]
    if op in 'CDEFGH':
        base = slots.WORDS[100 if op in 'EF' else 1000 if op in 'CD' else 10000]
        return (
            f'In {y}, {geo} had {v} {event} per {base} inhabitants.',
            f'For every {base} residents of {geo}, there were {v} {event} in {y}.',
            f'The rate in {geo} for {y} was {v} {event} per {base} people.',
            f'The {y} figures for {geo} translate to {v} {event} per {base} residents.',
            f'{geo} recorded {v} {event} for every {base} people in {y}.',
            f'In {y}, the rate of {event} stood at {v} per {base} people in {geo}.',
            f'Figures for {geo} in {y} show {v} {event} for every {base} inhabitants.'
        )[i]
    high = op in 'IK'
    own,other = ('more','fewer') if high else ('fewer','more')
    verb = 'decreased' if high else 'increased'
    sign = 'higher' if high else 'lower'
    location = 'above' if high else 'below'
    relation = 'exceeded' if high else 'trailed'
    return (
        f'In {y}, {geo} reported {v} {own} {event} than in {z}.',
        f'Compared to {y}, {geo} registered {v} {other} {event} in {z}.',
        f'{geo} recorded {v} {own} {event} in {y} than it did in {z}.',
        f'From {y} to {z}, the total number of {event} in {geo} {verb} by {v}.',
        f'The count of {event} for {y} in {geo} was {v} {sign} than the count for {z}.',
        f'In {geo}, the {y} total for {event} was {v} {location} its {z} level.',
        f'The total for {event} in {geo} for {y} {relation} that recorded in {z} by {v}.'
    )[i]


def write(text, entry, j, kind):
    event = KINDS[entry.series][0].lower()
    if kind=='narrow':
        require(text.count(event)==1, 'No unique event')
        return text.replace(event,event+' '+CONDITIONS[j])
    require(kind=='whole','Wrong modifier')
    return WHOLE[j]+', '+text[0].lower()+text[1:]


def generate(book):
    original = crosscheck.original()
    items, tasks = {}, []
    for i,code,field,(y,z),op in assign(book):
        group = order('coverage-area',code)[:14]
        true,ref = [book.index[code,year,field] for year in (y,z)]
        others = sorted(set(YEARS)-{y,z},key=lambda k:order('distractor',code,k))
        foreign = records.ALT[field]
        nearby = [ref,book.index[code,y,foreign],book.index[code,others[0],foreign]]
        loc = int(order('offset',code)[:6],16)%4
        full = sorted(nearby,key=lambda v:order('surround',v.offset))
        gap = list(full)
        full.insert(loc,true)
        gap.insert(loc,book.index[code,others[1],field])
        require(len({x.key for x in full+gap})==5 and all(
                original[x.offset]==(x.key,Fraction(x.value)) for x in full+gap), 'Table cell mismatch')
        delta = op in 'IJKL'
        needs = [true,ref] if delta else [true]
        factor = Decimal('0.1') if op in 'EF' else Decimal(10) if op in 'GH' else Decimal(1)
        j = (i+slots.OPERATIONS.index(op))%4
        def store(text,observations):
            doc = packet(text,[e.prose() for e in observations])
            require(doc['id'] not in items,'Repeated input')
            items[doc['id']] = doc
            return doc['id']
        def task(text,role,truth,action,amount):
            expected = dict(action=action,value=number(amount),years=[str(r.year) for r in needs],area=code)
            slots.confirm(original,needs,expected,truth)
            docs = {'equal':store(text,full)}
            if role=='plain':
                docs['gap']=store(text,gap)
            tasks.append(dict(id=order('new-query',text)[:16],group=group,target=true.offset,
                     family=role,label=truth,operation=op,expected=expected,style=i,template=j,cases=docs))
        for truth in (T,F):
            if delta:
                action = op if truth==T else dict(I='J',J='I',K='L',L='K')[op]
                amount = abs(true.value-ref.value)
            else:
                action = op
                amount = (true.value if truth==T else ref.value)*factor
            plain = slots.write(true,z,action,amount,j,False)
            task(plain,'plain',truth,action,amount)
            task(alternative(true,z,action,amount,i),'rewrite',truth,action,amount)
            if truth==T:
                task(write(plain,true,i,'narrow'),'narrow',U,'X',amount)
                task(write(plain,true,i,'whole'),'whole',T,op,amount)
    require(len(tasks)==len({x['id'] for x in tasks})==504 and len(items)==672
            and len({x['group'] for x in tasks})==84 and len({x['text'] for x in items.values()})==504,
            'Bad cohort size')
    require(Counter(x['operation'] for x in tasks)=={k:42 for k in slots.OPERATIONS},
            'Unbalanced operation types')
    return [items[k] for k in sorted(items)],sorted(tasks,key=lambda x:x['id'])


def make(create=False):
    design = run.freeze()
    packets,rows = generate(catalog())
    data = seal_inputs(PHASE,packets,dict(rows=rows),create)
    return stamp(PREP/'coverage.lock.json',dict(sources=bind(FILES),design=design,
                 stages={PHASE:data}),create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(make(cli.parse_args().create))
