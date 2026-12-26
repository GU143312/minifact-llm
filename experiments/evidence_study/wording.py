"""Additional manually written expressions. Reuse the fictional tables and values, never multiply n."""
from decimal import Decimal

from direct_study.common import U,require
from evidence_study.contrasts import KINDS,SIZE,dec,make


def variants(kind,q):
    p,m,y,a,n = q['entity'],q['metric'],q['year'],q['start'],q['value']
    rate = str(n)+'%'
    if kind=='threshold':
        inclusive = q['op']=='ge'
        w = 'no fewer than' if inclusive else 'over'
        v = 'a minimum of' if inclusive else 'in excess of'
        return (f"{p}'s {m} in {y} totaled {w} {n} positions.",
                f'{m.capitalize()} in {p} amounted to {v} {n} jobs during {y}.',
                f'In {y}, {p} forecast {w} {n} jobs under {m}.')
    if kind=='rounding':
        return (f'{p} logged roughly {n:,} households under {m} in {y}.',
                f'About {n} households were listed under {m} for {p} during {y}.',
                f'The {m} figure for {p} in {y} was about {n:,} households in the northern district.')
    if kind=='magnitude':
        return (f'The {y} {m} for {p} amounted to {n//1000:,} thousand dollars.',
                f'In {y}, {p} put the {m} at US${n:,}.',
                f"{p}'s {m} was ${n:,} in {y}, excluding grants.")
    if kind=='conversion':
        unit = 'kilometres' if q['unit']=='m' else 'metric tons'
        word = 'metres' if q['unit']=='m' else 'kilograms'
        return (f'{p} recorded {n:,} {word} of {m} in {y}.',
                f'{m.capitalize()} for {p} in {y} came to {dec(Decimal(n)/1000)} {unit}.',
                f'In {y}, planned {m} in {p} stood at {n:,} {word}.')
    if kind=='count_unit':
        return (f"In {y}, {p}'s {m} reached {n} persons.",
                f'The {y} figure for {m} in {p} was {n} people.',
                f'{p} reported {m} of {n} workers in {y}.')
    if kind=='denominator':
        d = q['scope']
        return (f"{p}'s {m} totaled {n} dollars per {d} in {y}.",
                f'In {y} the {m} for {p} came to ${n} for each {d}.',
                f'The {m} in {p} was ${n} per {d} in {y} after fees.')
    if kind=='point_change':
        return (f"Between {a} and {y}, {p}'s {m} climbed {n} percentage points.",
                f'{p} saw a rise of {100*n} basis points in {m} from {a} to {y}.',
                f"From {a} to {y}, {p}'s {m} rose by {n} percentage points among adults.")
    if kind=='relative_change':
        return (f'Between {a} and {y} the {m} for {p} rose {n} per cent.',
                f"{p}'s {m} was {rate} higher in {y} than in {a}.",
                f'The {m} in {p} increased by {n} percent from {a} to {y} in the private sector.')
    if kind=='decrease':
        return (f'{p} posted a {rate} drop in {m} from {a} to {y}.',
                f'In {y}, {m} in {p} was down {rate} compared with {a}.',
                f'From {a} to {y}, {m} in {p} fell by {rate} every year.')
    if kind=='absolute_delta':
        return (f'{m.capitalize()} in {p} rose by {n} positions between {a} and {y}.',
                f'{p} recorded an increase of {n} jobs in {m} from {a} to {y}.',
                f'{p} reported that {m} grew by {n} jobs from {a} to {y} solely due to tourism.')
    if kind=='reference':
        return (f'In {y} the {m} in {p} was up {rate} relative to {a}.',
                f'From {a} through {y}, {p} recorded {m} growth of {rate}.',
                f"In {y}, {p}'s inflation-adjusted {m} had risen by {rate} since {a}.")
    require(kind=='last_year','Unknown family')
    return (f"The previous year, {p}'s {m} totaled {n} households.",
            f'{p} listed {n} households under {m} last year.',
            f'Last year, {p} recorded {n} households for {m} in December.')


def cases():
    for k in KINDS:
        for i in range(SIZE['contrast']):
            triple = list(make('contrast',k,i))
            first,ref = triple[0]
            alts = variants(k,ref['query'])
            require(len(set(alts+(first['text'],)))==4,'Duplicate sentence')
            for j,text in enumerate((first['text'],*alts)):
                for d,r in triple:
                    if j==3 and r['truth']==U:
                        continue
                    yield ('original','alternate_1','alternate_2','scope')[j],dict(d,text=text),r
