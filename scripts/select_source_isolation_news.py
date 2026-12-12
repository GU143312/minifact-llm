"""Rank new natural news before Agent reference stratification; no model labels."""
import hashlib
import sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.select_news_structure_validation import project,article,tokens
from scripts.curate_phase1 import normalized_text
from source_isolation.runner import validate

DATA=Path('E:/MiniFact-LLM-runtime/datasets/averitec')
HASHES={'dev':'499793726b4a5406780928a3d9dedc48d6dd53de778f22437d129cacdb08e300',
        'train':'ae5eda7c42ddf1695ef185a7ba1bc716928f5adf57103e4f78aae5f9afe00f9c'}
NAMESPACE='source-isolation-20261202-news-v1'


def history():
    texts=set();articles=set();files={}
    def visit(v):
        if isinstance(v,dict):
            for k,x in v.items():
                if k in ('claim','text','source') and isinstance(x,str) and len(x.split())>=5:texts.add(normalized_text(x))
                if k in ('fact_checking_article','article','source_article') and isinstance(x,str) and x.startswith('http'):articles.add(article(x))
                visit(x)
        elif isinstance(v,list):
            for x in v:visit(x)
    paths=sorted((ROOT/'data').rglob('*.json'))+[ROOT/'reports/evaluation_basis_20261201/packet.json',ROOT/'reports/news_structure_20261202/case_ledger.json']
    for p in paths:visit(read(p));files[p.relative_to(ROOT).as_posix()]=sha(p)
    return texts,articles,files


def prepare(directory):
    dev=Path('E:/MiniFact-LLM-runtime/experiments/source_isolation_dev_20261202');validate(dev)
    texts,articles,files=history();sets=[tokens(t) for t in texts];ledger=[];candidates=[]
    for split,h in HASHES.items():
        p=DATA/(split+'.json');require(sha(p)==h,'Upstream cache changed')
        for i,row in enumerate(read(p)):
            packet,reason=project(row,i)
            if reason is None and normalized_text(row['claim']) in texts:reason='historical_claim'
            if reason is None and article(row['fact_checking_article']) in articles:reason='historical_article'
            maximum=0
            if reason is None:
                t=tokens(row['claim']);maximum=max((len(t&s)/len(t|s) for s in sets if t|s),default=0)
                if maximum>=.5:reason='historical_topic_similarity'
            rank=hashlib.sha256((NAMESPACE+':'+split+':'+str(i)).encode()).hexdigest();identity=f'SIN-{split}-{i:04d}'
            ledger.append({'id':identity,'source_split':split,'source_index':i,'reason':reason,'rank':rank,'historical_max_jaccard':maximum})
            if reason is None:
                packet['id']=identity;candidates.append({'input':packet,'source_split':split,'source_index':i,'article':row['fact_checking_article'],
                    'rank':rank,'historical_max_jaccard':maximum})
    candidates.sort(key=lambda x:x['rank'])
    out={'created_at_utc':now(),'source_sha256':HASHES,'implementation_registration_sha256':sha(dev/'registration.json'),
        'selector_sha256':sha(Path(__file__)),'history_sha256':files,'namespace':NAMESPACE,'ledger':ledger,'candidates':candidates,
        'exclusion_counts':dict(Counter(x['reason'] or 'eligible' for x in ledger)),
        'selection_rule':'Rank order; manual semantic quantity/time and event screen; independently reason strict packet relation before inference. Take first3 per supports/contradicts/unresolved/needs_review, retaining screened and stratum-full records.',
        'reference_status':'Agent drafts, no upstream truth label/justification projected; no predictions used',
        'license':'AVeriTeC, Schlichtkrull/Guo/Vlachos (2023), CC BY-NC 4.0; cached pinned revision 7c62d1ec8df3fb560d6efe2b85fa191135636f81'}
    write_new(directory/'pool.json',out);print({'eligible':len(candidates),'exclusions':out['exclusion_counts']})


if __name__=='__main__':prepare(Path('E:/MiniFact-LLM-runtime/experiments/source_isolation_selection_20261202'))
