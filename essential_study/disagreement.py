"""Sensitivity to unresolved reviewer labels, using identical labels for paired comparisons.

These are feasible extrema under specified adjudications, never probability bounds.
Only aggregate counts are returned, without filling in an adjudicated data file.
"""
from fractions import Fraction
from .core import require

EVENTS={'correct':None,'strict':'R','missed':'R','fp':'S','retained':'U'}


def event(kind,y,z):
    if kind=='correct':
        return int(y==z)
    if kind=='strict':
        return int(z=='S')
    if kind=='missed':
        return int(z!='R')
    if kind=='fp':
        return int(z=='R')
    if kind=='retained':
        return int(z=='U')
    raise ValueError(kind)


def range_for(rows,kind,method,base=None,allow_third=False):
    """Min/max for numerator/denominator. A disputed row may affect both.

    For conditional rates every row requiring the target contributes a fixed
    numerator. Each optional target contributes one more to the denominator,
    so the k smallest or k largest contributions give the exact extremes at k.
    """
    target=EVENTS[kind]
    low=high=n=0
    options=[]
    for row in rows:
        a,b=row['human']
        labels=set((a,b))
        require(labels<=set('SRU'),'Unsupported reviewer label')
        if allow_third and a!=b:
            labels=set('SRU')
        def value(y):
            vote=row['main']
            return event(kind,y,vote[method])-(event(kind,y,vote[base]) if base else 0)
        if target is None:
            values=[value(y) for y in labels]
            low+=min(values)
            high+=max(values)
            n+=1
        elif labels=={target}:
            low+=value(target)
            high+=value(target)
            n+=1
        elif target in labels:
            options.append(value(target))

    def bound(start,maximum):
        values=[]
        for i,extra in enumerate([0]+sorted(options,reverse=maximum)):
            start+=extra
            if n+i:
                values.append((start,n+i))
        if not values:
            return None
        best=(max if maximum else min)(values,key=lambda v:Fraction(*v))
        return dict(num=best[0],den=best[1])
    return dict(min=bound(low,False),max=bound(high,True),den_min=n,den_max=n+len(options))


def sensitivity(rows):
    require(len(rows)==120 and len({r['id'] for r in rows})==120,'Expected 120 distinct rows')
    require(sum(r['pending'] for r in rows)==18,'Unexpected pending records')
    available=sorted(rows[0]['main'])
    for r in rows:
        require(sorted(r['main'])==available and set(r['main'].values())<=set('SRUX') and
                (r['human'][0]==r['human'][1])==(r['level']>=1),'Bad development row')
    def panel(part,free):
        return dict(n=len(part),disputed=sum(not x['level'] for x in part),
            methods={m:{k:range_for(part,k,m,None,free) for k in EVENTS} for m in available},
            against_D={m:{k:range_for(part,k,m,'D',free) for k in EVENTS} for m in available if m!='D'})
    return dict(one_of_two=panel(rows,False),excluding_pending=panel([r for r in rows if not r['pending']],False),
                any_SRU_if_disputed=panel(rows,True))
