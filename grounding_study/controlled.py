"""Fictional, verifiable interventions. No names or outcomes are drawn from the test news."""
from argparse import ArgumentParser
from itertools import product
from collections import Counter
from .core import Panel,sha,require,uid,OUT,order

PORTS=('Leston Ridge','Winley Shoal','Dornet Quay','Cedar Lantern','Woldmere Harbor','Finley Reach',
       'Tallow Spit','Ellis Marsh','Kenton Wharf','Ravel Point','Mallow Strait','Selwyn Pier')
AXES=('year','relative','scale','unit','population')
NUMERIC=('high','low','off_high','off_low','high_first','low_first','high_last','low_last')
SPEECH=('quote','record')
SCENES=('say_open','say_closed','was_open','was_closed','oo','oc','co','cc',
        'oo_reverse','oc_reverse','co_reverse','cc_reverse')


def situation(i):
    return dict(port=PORTS[i],year=2009+i,base=135+i*37,percent=17+i*4,
                step=(2,17,9,4)[i%4],edge=i%3==0)


def value(v,axis,high):
    mid=v['percent' if axis=='population' else 'base']
    if high and v['edge']:
        return mid
    step=(1 if axis=='population' else v['step'])
    return mid+(step if high else -step)


def assertion(v,axis,above):
    require(axis in AXES,'Unknown axis')
    port=v['port']
    year=v['year']
    period='the calendar year before '+str(year+1) if axis=='relative' else str(year)
    comparator='at least' if above else 'less than'
    if axis=='population':
        return (f"In {period}, {comparator} {v['percent']}% of the day-shift staff at {port} "
                "had a cycling permit.")
    if axis=='unit':
        n='at least' if above else 'fewer than'
        return f"In {period}, {n} {v['base']} passenger ferries arrived at {port}."
    return f"In {period}, {port} handled {comparator} {v['base']} metric tons of copper."


def record(v,axis,high,relevant):
    port=v['port']
    year=v['year']
    count=value(v,axis,high)
    if axis in ('year','scale','relative'):
        period=year+int(not relevant)
        measurement=(f'{count*1000:,} kilograms' if axis=='scale' else f'{count} metric tons')
        return f"The annual cargo register for {port} gives a {period} total of {measurement} of copper handled."
    if axis=='unit':
        kind='passenger ferries' if relevant else 'cargo barges'
        return f"The complete arrivals log for {port} lists exactly {count} {kind} in {year}."
    require(axis=='population','Unknown record type')
    group='day' if relevant else 'night'
    return (f"According to the {year} personnel census at {port}, exactly {count}% of "
            f"{group}-shift staff held a cycling permit.")


def numeric(panel):
    for i in range(len(PORTS)):
        v=situation(i)
        for k in AXES:
            h,l,p,q=[record(v,k,b,c) for b,c in ((True,True),(False,True),(True,False),(False,False))]
            views=dict(high=[h],low=[l],off_high=[p],off_low=[q],
                       high_first=[h,q],low_first=[l,p],high_last=[q,h],low_last=[p,l])
            require(tuple(views)==NUMERIC and len({h,l,p,q})==4,'Bad number experiment')
            for above in (True,False):
                truth={key:'U' if key.startswith('off') else
                        'S' if key.startswith('high')==above else 'R' for key in views}
                require(Counter(truth.values())=={'S':3,'R':3,'U':2},'Unbalanced number set')
                panel.add(assertion(v,k,above),views,id=uid('quant',k,i,above),
                          group=uid('scenario',i),axis=k,above=above,edge=v['edge'],truth=truth)


def hearing(panel):
    for i,port in enumerate(PORTS):
        date=f'June {i+3}, {2012+i}'
        what=f'the east gate of {port}'
        def talk(status):
            return (f"The complete hearing transcript contains just one recorded statement by the director about {what}: "
                    f'"At noon on {date}, that gate was {status}."')
        def fact(status):
            return (f"The sensor log and the timestamped security images independently establish that "
                    f"{what} was {status} at noon on {date}.")
        views={'say_open':[talk('open')],'say_closed':[talk('closed')],
               'was_open':[fact('open')],'was_closed':[fact('closed')]}
        for a in ('open','closed'):
            for b in ('open','closed'):
                tag=a[0]+b[0]
                views[tag]=[talk(a),fact(b)]
                views[tag+'_reverse']=views[tag][::-1]
        require(set(views)==set(SCENES),'Missing speech condition')
        for target,word in product(SPEECH,('open','closed')):
            quote=target=='quote'
            claim=(f"At the public hearing, the director said that {what} was {word} at noon on {date}."
                   if quote else f"The east gate of {port} was {word} at noon on {date}.")
            truth={}
            for tag in views:
                if tag.startswith(('say_','was_')):
                    direct=quote==tag.startswith('say_')
                    result=('S' if tag.endswith(word) else 'R') if direct else 'U'
                else:
                    result='S' if tag[0 if quote else 1]==word[0] else 'R'
                truth[tag]=result
            require(Counter(truth.values())=={'S':5,'R':5,'U':2},'Unbalanced speech set')
            panel.add(claim,views,id=uid('hear',i,target,word),group=uid('briefing',i),axis=target,word=word,truth=truth)


def freeze(create):
    from .proof import verify
    for name,build in (('numeric',numeric),('speech',hearing)):
        p=Panel(name)
        build(p)
        stats=verify(name,p.packets,p.index)
        digest=p.commit(['controlled','proof'],dict(design=sha(OUT/'CONTROLS.md')),stats,create)
        print(name,stats,digest,flush=True)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('verb',choices=('freeze','verify'))
    freeze(cli.parse_args().verb=='freeze')
