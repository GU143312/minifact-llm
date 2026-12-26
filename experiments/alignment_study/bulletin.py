"""Verified publication sentences with a counterfactual and an insufficient-material control."""
import argparse
from collections import Counter
from decimal import Decimal
import re

from direct_study.boundary import stamp, bind
from . import bulletin_plan as plan
from .bulletin_source import (CHANGES, COUNTS, RATES, REGIONS, TOPICS, DATE, audit, calendar_name,
                               load, show)
from .shared import order, PREP, packet, require, check, seal_inputs

FILES = [*plan.FILES, 'alignment_study/bulletin_source.py', 'alignment_study/bulletin.py']
RATE = re.compile(r'(\d+\.\d+)%')
VOLUME = re.compile(r'(\d+\.\d+) million')
DIRECTION = re.compile(r'\b(increased|decreased)\b')


def edit(sentence, patches):
    """Apply non-overlapping edits and preserve exact boundaries in both strings."""
    result = ''
    edits = []
    pos = 0
    for lo,hi,target in sorted(patches):
        require(pos <= lo < hi <= len(sentence) and target != sentence[lo:hi] and target, 'Bad edit')
        result += sentence[pos:lo]
        prev = len(result)
        result += target
        edits.append(dict(source=[lo,hi], revised=[prev,len(result)]))
        pos = hi
    return result + sentence[pos:], edits


def change_sentence(text, data, t, j):
    require(j in CHANGES, 'Expected a difference')
    k = 1 if j in (3,4) else 3
    old, other = (t-1, t-12) if j in (3,7) else (t-12, t-1)
    before = [data[t,r,k]-data[old,r,k] for r in REGIONS]
    after = [data[t,r,k]-data[other,r,k] for r in REGIONS]
    if (t+j)%2 and before != after:
        m = re.search(DATE,text)
        require(calendar_name(old) == m[0], 'Date mismatch')
        return 'period', edit(text,[(*m.span(),calendar_name(other))])
    matches = list(DIRECTION.finditer(text))
    require(matches and any(before), 'No change to reverse')
    which = ((t+j)//2) % len(matches)
    m = matches[which]
    replacement = 'increased' if m[0] == 'decreased' else 'decreased'
    require((before[which] > 0) == (replacement == 'decreased'), 'Wrong direction to edit')
    return 'direction', edit(text, [(*m.span(), replacement)])


def people(text, data, t, j):
    expected = 1 if j == 2 else 3
    values = list(VOLUME.finditer(text))
    require(j in COUNTS and len(values) == 2 and all(
        data[t,geo,expected] == Decimal(v[1])*1000 for v,geo in zip(values,REGIONS)), 'Count disagreement')
    # Only edit the included subgroup downward. The euro area must not exceed the EU.
    old = values[1]
    if (t+j)%2:
        return 'unit', edit(text,[(old.end(1)+1,old.end(),'thousand')])
    current = data[t,REGIONS[1],expected]
    others = [data[s,REGIONS[1],expected] for s in (t-1,t-12)]
    alternate = next((x for x in others if x != current and x < data[t,REGIONS[0],expected]), current-1)
    require(0 < alternate < data[t,REGIONS[0],expected] and alternate != current, 'Inconsistent populations')
    return 'amount', edit(text,[(*old.span(1),f'{alternate/1000:.3f}')])


def equivalent(text):
    values = list(VOLUME.finditer(text))
    require(len(values) == 2, 'Two levels required')
    return edit(text,[(*m.span(),f'{int(1000*Decimal(m[1])):,} thousand') for m in values])


def subjects(j):
    eu,area = REGIONS
    if j in (0,1):
        return [(eu if j else area,0,(1,12))]
    if j == 6:
        return [(eu,2,(1,)), (area,2,(1,))]
    require(j in (9,10), 'Bad rate type')
    return [(eu if j == 9 else area,k,(1,)) for k in (5,4)]


def rate_change(text,data,t,j):
    """Replace a binding or a value, without making the stated comparisons impossible."""
    dims = subjects(j)
    if j in (0,1) and (j+t)%2 and data[t,'EU',0] != data[t,'euro area',0]:
        field = re.search(r'EU|euro area',text)
        return 'region', edit(text,[(*field.span(),'EU' if j == 0 else 'euro area')])
    if j in (9,10) and (j+t)%2:
        who = dims[0][0]
        if data[t,who,5] != data[t,who,4]:
            fields = list(re.finditer(r'\b(women|men)\b',text))
            require([x[0] for x in fields] == ['women','men'], 'Missing group')
            return 'population', edit(text,[(*x.span(),v) for x,v in zip(fields,('men','women'))])
    matches = list(RATE.finditer(text))
    options = []
    for i,(region,kind,lags) in enumerate(dims):
        if i == 0:
            at = 0
        else:
            split = text.index(' and ')
            at = next(ix for ix,v in enumerate(matches) if v.start()>split)
        value = data[t,region,kind]
        require(Decimal(matches[at][1]) == value, 'Missing current value')
        prior = [data[t-n,region,kind] for n in lags]
        def allowed(x):
            return x != value and 0 < x < 100 and all(p == value or (x-p)*(value-p)>0 for p in prior)
        # Equality is stated in words, without an explicit historical number.
        seen = {v for (when,geo,n),v in data.items() if n not in (1,3)}
        pool = seen | {value+Decimal('.1'), value-Decimal('.1')}
        for x in sorted(pool):
            if allowed(x) and abs(x-value) <= Decimal('1.0'):
                options.append((x not in seen,abs(x-value),order('rate',t,j,i,str(x)),at,x))
    if not options:
        # A level strictly between two other printed values with no interior rounding step.
        # Expand the extremum instead, preserving all asserted orderings.
        require(j in (0,1) and len(matches) == 3, 'No plausible alternative')
        selected = matches[-1]
        old = Decimal(selected[1])
        level = Decimal(matches[0][1])
        require(old != level,'Implicit stability cannot be changed this way')
        alternative = old + (Decimal('0.1') if old > level else Decimal('-0.1'))
    else:
        _,_,_,at,alternative = min(options)
        selected = matches[at]
    return 'rate', edit(text,[(*selected.span(1),f'{alternative:.1f}')])


def revision(text,data,t,j):
    if j in RATES:
        return rate_change(text,data,t,j)
    if j in COUNTS:
        return people(text,data,t,j)
    return change_sentence(text,data,t,j)


def make(create=False):
    programs = plan.register()
    pages, audit_info, originals, rows, material = [], [], set(), [], {}
    edits = Counter()
    for t,meta,sentences,data,links in load():
        base = calendar_name(t)
        pages.append(dict(key=meta['key'], month=base, table=links))
        group = order('month',t)[:16]
        q = f'{t//12}Q{(t%12)//3+1}'
        all_material = show(data,t,range(6))
        for j, x in enumerate(sentences):
            outcome = audit(x,t,j,data)
            audit_info.append(dict(release=meta['key'], label=TOPICS[j], audit=outcome))
            require(outcome == 'matched', 'Record manual exceptions before continuing')
            if meta['development']:
                continue
            alteration, (y, positions) = revision(x,data,t,j)
            require(x != y and positions and audit(y,t,j,data) != 'matched','No counterfactual')
            edits[alteration] += 1
            insufficient = show(data,t,(1,3) if j in RATES else (0,2,4,5))
            pid = order('release_pair',t,j)[:16]
            originals.add(x)
            def submit(text, paragraphs):
                d = packet(text, paragraphs)
                material[d['id']] = d
                return d['id']
            values = dict(id=pid, group=group, quarter=q, release=meta['key'], topic=TOPICS[j],
                          kind='rate' if j in RATES else 'count' if j in COUNTS else 'difference',
                          edit=alteration, positions=positions,
                          original=submit(x,all_material), changed=submit(y,all_material),
                          incomplete=submit(x,insufficient), changed_gap=submit(y,insufficient))
            if j in COUNTS:
                same, steps = equivalent(x)
                values.update(equivalent=submit(same,all_material),conversion=steps)
            rows.append(values)
    require(len(rows) == len(originals) == 275 and len({r['group'] for r in rows}) == 25
            and len(material) == 1150 and len({x['text'] for x in material.values()}) == 600,
            'Missing or duplicate packets')
    data = seal_inputs(plan.PHASE,[material[k] for k in sorted(material)],
                       dict(rows=sorted(rows,key=lambda r:r['id'])), create)
    details = dict(anchors=check(plan.WORK/'cells.json', pages, create),
                   original=check(plan.WORK/'sentences.json',audit_info,create))
    counts = dict(originals=len(audit_info), test=len(originals), edits=dict(edits),
                  pages=len(pages), distinct=len(material))
    print(counts)
    return stamp(PREP/'bulletin.lock.json',dict(sources=bind(FILES), register=programs,
                 counts=counts, audit=details, stages={plan.PHASE:data}),create)


if __name__ == '__main__':
    cmd = argparse.ArgumentParser()
    cmd.add_argument('--create', action='store_true')
    print(make(cmd.parse_args().create))
