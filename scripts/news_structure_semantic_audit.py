"""Separate executable semantic alignment from secondary raw-content reading."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,require
from news_structure.alignment import summarize,INVALID


def audit(directory,valid_reviews):
    reg=read(directory/'registration.json');m=read(directory/'metrics.json');results={k:v['automatic'] for k,v in m['structures'].items()};reviews={}
    valid={k for k,v in results.items() if v['status'] not in INVALID}
    require(set(valid_reviews)==valid,'Every executable packet needs an explicit semantic review; do not silently label a parsed structure correct')
    for identity,out in results.items():
        if identity in valid:reviews[identity]=valid_reviews[identity]
        else:reviews[identity]={'reviewer_type':'agent','human_confirmed':False,'claim_matches':[],'claim_unmatched':[],
            'evidence_matches':[],'evidence_unmatched':[],
            'note':'Whole packet rejected by execution contract; zero accepted usable facts. Raw-content semantic reading, when present, is reported separately and is not repaired engine input.'}
    result=summarize(reg['references'],results,reviews)
    result.update(reviews=reviews,metrics_sha256=sha(directory/'metrics.json'),source_sha256=sha(Path(__file__)))
    write_new(directory/'semantic_audit.json',result)
    print({k:result[k] for k in ('claim_fact_coverage','claim_qualifier_retention','literal_citation_check')});return result


if __name__=='__main__':
    directory=Path(sys.argv[1])
    if len(sys.argv)>2:reviews=read(sys.argv[2])
    elif 'capfix' in directory.name:reviews={}
    elif directory.name=='news_structure_dev_compact_20261202':
        reviews={'EB12':{'reviewer_type':'agent','human_confirmed':False,'claim_matches':[],
            'claim_unmatched':[{'automatic_index':0,'category':'irrelevant_true_fact','note':'Arrangement exists is weaker than seating was rearranged; predicate omits change and purpose. Exact full-claim quote cannot fill them back in.'}],
            'evidence_matches':[],'evidence_unmatched':[{'automatic_index':0,'category':'irrelevant_true_fact','note':'A current arrangement exists, but the actual evidence constraint is a gap of at least three feet; amount, bound and dimension are lost.'}]}}
    else:raise ValueError('Supply explicit reviews of executable validation packets')
    audit(directory,reviews)
