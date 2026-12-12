"""Seeded post-implementation numeric controls, independently calculated labels.

Generator is frozen before materializing inputs; templates test the declared
grammar, not unconstrained language generalization. No model-dependent selection.
"""
import random
from decimal import Decimal
from grounded_validation.fresh_cases import fixture_row


def build(seed=2026120201):
    rng=random.Random(seed);rows=[];refs=[]
    def add(group,v,c,q,a,label):
        identity=f'gv-stress-{group}-{v}'
        rows.append(fixture_row(identity,c,q,a))
        refs.append({'id':identity,'kind':'primary','group':group,'variant':v,'relation':label,
                     'reference_origin':'seeded independent Decimal/integer arithmetic, Agent templates'})
    for i in range(4):
        n=rng.randint(2,15);per=rng.randint(3,17);target=n*per;entity=f'Zula{i} centre'
        for v in range(3):
            c=f'Exactly {target} tablets were delivered to {entity}.';q=f'What tablet delivery reached {entity}?'
            if v<2:
                x=per+v;a=f'Exactly {n} packets, each with exactly {x} tablets, were delivered; there were no other tablets.'
                label='supports' if n*x==target else 'contradicts'
            else:a=f'Exactly {n} packets of {per}-milligram tablets were delivered; tablets per packet are not specified.';label='unresolved'
            add(f'package{i}',v,c,q,a,label)
        threshold=rng.randint(30,300);entity=f'Kovu{i} hall';op=('More than','Fewer than','At least','At most')[i]
        def truth(x):return (x>threshold,x<threshold,x>=threshold,x<=threshold)[i]
        allowed=threshold+ (1,-1,0,0)[i];denied=threshold+ (0,0,-1,1)[i]
        for v in range(3):
            year=2047 if v<2 else 2046;x=(allowed,denied,allowed)[v]
            c=f'{op} {threshold} passes were issued at {entity} during October 2047.';q=f'How many {entity} passes were issued?'
            a=f'{entity} issued exactly {x} passes during October {year}.'
            label='unresolved' if year!=2047 else ('supports' if truth(x) else 'contradicts')
            add(f'count{i}',v,c,q,a,label)
        before=100*rng.randint(1,8);percent=rng.choice([10,15,30,50]);direction='increase' if i%2==0 else 'decrease';entity=f'Revo{i} parts'
        after=before+(1 if direction=='increase' else -1)*before*percent//100
        for v in range(3):
            c=f'The stock of {entity} {direction}d by exactly {percent} percent.';q=f'What was the Revo{i} part stock before and after the {direction}?'
            if v<2:
                x=after+v;a=f'The stock was exactly {before} {entity} before the {direction} and exactly {x} afterward.'
                actual=(Decimal(x)-Decimal(before))/Decimal(before)*100
                label='supports' if actual==Decimal(percent)*(1 if direction=='increase' else -1) else 'contradicts'
            else:a=f'The stock was exactly {after} {entity} afterward. The earlier stock count is unavailable.';label='unresolved'
            add(f'percent{i}',v,c,q,a,label)
        x=rng.randint(10,50);y=rng.randint(2,9);domain=f'Vela{i}'
        for v in range(3):
            c=f'In every {domain} trial with speed at least {x}, vibration was at most {y}.'
            q=f'What is the complete record of the {domain} trials, as speed/vibration pairs?'
            middle=(str(y),str(y+1),'unknown')[v]
            a=f'There were exactly three trials: {x-1}/{y+5}, {x}/{middle} and {x+1}/{y-1}.'
            records=[(x-1,y+5),(x,None if v==2 else int(middle)),(x+1,y-1)]
            counter=any(b is not None and b>y for aa,b in records if aa>=x)
            missing=any(b is None for aa,b in records if aa>=x)
            label='contradicts' if counter else ('unresolved' if missing else 'supports')
            add(f'table{i}',v,c,q,a,label)
    return rows,refs
