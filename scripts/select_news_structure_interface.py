"""Choose one complete development interface under the declared ranking rule."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,now,require
from news_structure.alignment import INVALID,corrected_cells
from scripts import news_structure_amended as first,news_structure_compact as second

RUNTIME=Path('E:/MiniFact-LLM-runtime/experiments')


def main():
    paths={'verbose':RUNTIME/'news_structure_dev_capfix_20261202','compact':RUNTIME/'news_structure_dev_compact_20261202'}
    regs={'verbose':first.validate(paths['verbose']),'compact':second.validate(paths['compact'])}
    require(regs['verbose']['inputs']==regs['compact']['inputs'] and regs['verbose']['references']==regs['compact']['references'],'Development data differs')
    require(regs['verbose']['model']==regs['compact']['model'],'Development model differs')
    scores={};corrected={};rank={}
    for name,path in paths.items():
        m=read(path/'metrics.json');require(m['actual_generation_records_replayed']==24,'Incomplete audited development')
        corrected[name]=corrected_cells(m)
        valid=sum(v['automatic']['status'] not in INVALID for v in m['structures'].values())
        agree=corrected[name]['cells']['automatic']['draft_agreement'];tokens=sum(r['extraction_tokens'] for r in m['ledger'])
        scores[name]={'valid_structures':valid,'total':12,'draft_relation_agreement':agree,'extraction_tokens':tokens}
        rank[name]=[valid,agree,-tokens,name=='verbose']
    selected=max(paths,key=lambda k:rank[k]);bridges=[]
    runs={k:{r['id']:r for r in read(p/'run.json')['results']} for k,p in paths.items()}
    for identity,a in runs['verbose'].items():
        x=a['calls']['direct']['generation'];y=runs['compact'][identity]['calls']['direct']['generation']
        require(x['messages']==y['messages'] and x['prompt_input_ids']==y['prompt_input_ids'],'Direct-control input changed')
        same=x['generated_token_ids']==y['generated_token_ids']
        bridges.append({'id':identity,'same_tokens':same,'max_token_logprob_gap':max(abs(p['raw_logprob']-q['raw_logprob']) for p,q in zip(x['token_trace'],y['token_trace'])) if same else None})
    out={'created_at_utc':now(),'selected':selected,'selected_registration_path':str(paths[selected]/'registration.json'),
        'registration_sha256':{k:sha(p/'registration.json') for k,p in paths.items()},'metrics_sha256':{k:sha(p/'metrics.json') for k,p in paths.items()},
        'scores':scores,'selection_rank':rank,'corrected_projections':corrected,'direct_control_bridges':bridges,
        'selection_source_sha256':sha(Path(__file__)),'rule':'valid structures, then draft agreement, then fewer tokens, prefer verbose on complete tie',
        'warning':'Selection for exploratory validation only, not production or human-gold acceptance'}
    target=RUNTIME/'news_structure_selection_20261202/selection.json';write_new(target,out)
    print({'selected':selected,'scores':scores,'path':str(target)});return out


if __name__=='__main__':main()
