"""Independent rule audit. Use only rendered English inputs when deriving reference labels."""
import re
from collections import Counter
from fractions import Fraction
from .core import require


def numeric(text,evidence):
    yr=re.search(r'(\d{4}),',text)
    require(yr is not None,'Year is missing')
    year=int(yr[1])-int('calendar year before' in text)
    rel=re.search(r'(at least|less than|fewer than) (\d+)',text)
    require(rel is not None,'Missing comparison')
    name=re.search(r'^(?:In .+?, )?(.+?) handled ',text)
    if name:
        place=name[1]
    elif 'day-shift staff at ' in text:
        place=text.split('day-shift staff at ')[-1].split(' had a cycling permit')[0]
    else:
        place=text.split(' arrived at ')[-1].rstrip('.')
    votes=[]
    for paragraph in evidence:
        require(place in paragraph,'Wrong place')
        if str(year) not in re.findall(r'\b\d{4}\b',paragraph):
            continue
        if 'copper' in text:
            z=re.search(r'total of ([\d,]+) (kilograms|metric tons) of copper',paragraph)
            require(z is not None,'Damaged cargo record')
            amount=Fraction(int(z[1].replace(',','')),1000 if z[2]=='kilograms' else 1)
        elif 'passenger ferries' in text:
            z=re.search(r'exactly (\d+) passenger ferries',paragraph)
            if not z:
                require('cargo barges' in paragraph,'Unexpected traffic description')
                continue
            amount=int(z[1])
        else:
            z=re.search(r'exactly (\d+)% of day-shift staff',paragraph)
            if not z:
                require('night-shift staff' in paragraph,'Unknown population')
                continue
            amount=int(z[1])
        votes.append((amount>=int(rel[2]))==(rel[1]=='at least'))
    require(len(votes)<=1,'Repeated or ambiguous data')
    return ('S' if votes[0] else 'R') if votes else 'U'


def hearing(text,evidence):
    ask='director said' in text
    date=re.search(r'June \d+, \d{4}',text)[0]
    gate=re.search(r'east gate of (.+?) was',text)[1]
    direction=[]
    for p in evidence:
        require(date in p and gate in p,'Speech reference changed')
        if ask==('recorded statement' in p):
            require(('open' in p)!=('closed' in p),'Invalid direction')
            direction.append('S' if ('open' in p)==('open' in text) else 'R')
    require(len(direction)<=1,'Ambiguous report')
    return direction[0] if direction else 'U'


def verify(name,packets,rows):
    reader={'numeric':numeric,'speech':hearing}[name]
    keys=set()
    counts=Counter()
    for entry in rows:
        require(set(entry['cases'])==set(entry['truth']),'Missing label')
        for condition,k in entry['cases'].items():
            require(k not in keys,'Duplicate primary input')
            keys.add(k)
            r=packets[k]
            outcome=reader(r['text'],[x['answer'] for x in r['evidence']])
            require(outcome==entry['truth'][condition],'Answer not licensed by text')
            counts[outcome]+=1
    require(set(packets)==keys and len(keys)=={'numeric':960,'speech':576}[name],'Case count mismatch')
    return dict(groups=len({v['group'] for v in rows}),totals=dict(counts),verified=len(keys))
