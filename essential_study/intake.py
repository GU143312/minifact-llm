"""Audit the 120 bilingual forms, preserved D/C runs and historical 60-sentence split."""
from argparse import ArgumentParser
from .core import *

EXPECTED = ('0c790895785b3585ebddad47f9c03ffd9fd4912fffb1e7deeb5bf044d9eb403f',
    '3678768f609c909985998f4a6bd755ca4cc85e461f55f0f37060999ca8987f63',
    '9ccdf3a50db8eeba0fd41582cbeba6ed5830223760d5d0e9ad488ba4b9286029',
    '4fd937ad85b669d9b4e364e32b4791aabe5ea7004b6dd768cbcf09317a2aa84e',
    '0052108fe8c7d4bf731d7b660bef7bfa1211fc48767ccdf80a84297915fe6093',
    'd9bff670c3e372c75ca944f88be484f6051ea21bb1e488ca1f02b394eb0a18ae')
CONFIRMED = '6ea0df8fd140b166a422db343b4822bff83cc4226cba6192c484ab706d0a42ec'


def anchored(t,r):
    a,b=r['start_idx'],r['end_idx']
    return 0<=a<b<=len(t) and t[a:b]==r['quote']


def historic():
    base=EXP/'transfer_20261214'
    table={}
    for parent,prog in [(base,'new/predictions.json'),(base/'qa_20261214','predictions.json')]:
        answers=unique(read(parent/'data/key.json'))
        dec=unique(read(parent/prog))
        for r in read(parent/'data/packets.json'):
            item=doc(r['text'],r['evidence'],r['context'])
            pos=r['id']
            if pos in dec:
                table[item['id']]=dict(truth=VOTE[answers[pos]['verdict']],
                            **{m:VOTE[dec[pos][m]] for m in ('D','C')})
    return table


def development(create=False):
    src=Path(os.environ['KEYFACT_SILVER'])
    parts=[next(src.glob(f'{i:02d}_*.json')) for i in range(1,7)]
    require(tuple(map(sha,parts))==EXPECTED,'Unexpected vendor release')
    rows,subset,votes,anchors,audit,panels=map(read,parts)
    ref,judges,drafts=map(unique,[subset,votes,anchors])
    old=historic()
    require(unique(rows).keys()==judges.keys()==drafts.keys() and len(rows)==120,'Wrong source set')
    require(set(ref)==set(panels['all_human_agreement']) and len(ref)==91,'Unmatched silver')
    ids=defaultdict(list)
    packets,records={},[]
    n=0
    for item in rows:
        code=item['id']
        base=item['original_en']
        material=[dict(question=e['question'] or QUESTION,answer=e['answer']) for e in base['evidence']]
        d=doc(base['text'],material,base['context'])
        prior=old[d['id']]
        packets[d['id']]=d
        note=judges[code]
        require(all(prior[m]==VENDOR[note['prior_predictions_en'][m]] for m in ('D','C')),'Old decision drift')
        a,b=(note['vendor'][k] for k in 'AB')
        human=[VENDOR[v['relation']] for v in (a,b)]
        for v in (a,b):
            valid={f'E{j+1}' for j in range(len(material))}
            require(set(v['evidence'])<=valid and v['reason'].strip(),'Invalid evidence or missing rationale')
        hint=drafts[code]
        require(anchored(base['text'],hint['claim_span']),'Changed draft substring')
        if hint['example']:
            for sp in hint['example']['answer_spans']:
                require(anchored(material[int(sp['ref'][1:])-1]['answer'],sp),'Evidence anchor changed')
                n+=1
        level=0
        agent=VENDOR[note['prior_agent_en']['label']]
        if human[0]==human[1]:
            require(VENDOR[ref[code]['relation']]==human[0] and ref[code]['is_gold'] is False,'Bad silver')
            level=1+int(agent==human[0])+int(agent==human[0] and not (a['cue'] or b['cue'] or note['prior_agent_en']['cue']))
            if human[0] in ('S','R') and agent=='U':
                ids['possible_missing_23'].append(code)
        for j,tier in enumerate(('all_human_agreement','also_agent_agreement','also_no_cue_flag'),1):
            if level>=j:
                ids[tier].append(code)
        records.append(dict(id=code,group=opaque([code]),source=item['source'],phase=item['phase'],
                  cases=dict(main=d['id']),level=level,human=human,agent=agent,
                  focus=hint['claim_span'],cues=[a['cue'],b['cue'],note['prior_agent_en']['cue']],**prior))
    require(n==28 and len(packets)==120 and Counter(r['level'] for r in records)=={0:29,1:32,2:22,3:37}
            and all(set(group)==set(panels[name]) for name,group in ids.items()),'Panel mismatch')
    saved=save_group('dev',packets,records,create)
    return stamp(RUN/'data/dev.lock.json',dict(data=saved,files=digest_code('intake.py'),
        input_digests=list(EXPECTED),anchored_claims=len(drafts),anchored_passages=n),create)


def reference(create=False):
    path=Path(os.environ['KEYFACT_REVIEW'])
    require(sha(path)==CONFIRMED,'Wrong annotation bundle')
    src=ROOT/'data/next_eval_v2/dataset.json'
    require(sha(src)==read(ROOT/'reports/next_eval_news_20261129.publication.json')['gold_sha256'],
            'Missing frozen sample')
    dataset=read(src)
    items=read(path)['items']
    samples=unique(dataset['samples'])
    require(len(items)==60 and set(unique(items))==set(dataset['semantic_ids']),'Semantic set changed')
    values=[]
    for r in items:
        require(samples[r['id']]['text']==r['text'] and r['status']=='complete','Misjoined fact set')
        for f in r['facts']:
            require(all(anchored(r['text'],dict(**v,quote=f['quote'])) for v in f['occurrences']),'Bad source')
        values.append(dict(id=opaque(r['text']),text=r['text']))
    require(sum(len(r['facts']) for r in items)==81 and
        sum(len(f['qualifiers']) for r in items for f in r['facts'])==154,'Historical counts')
    digest=persist(RUN/'data/legacy60.json',sorted(values,key=lambda r:r['id']),create)
    return stamp(RUN/'data/legacy60.lock.json',dict(input=digest,source=CONFIRMED,code=digest_code('intake.py')),create)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--create',action='store_true')
    create=p.parse_args().create
    print(development(create),reference(create))
