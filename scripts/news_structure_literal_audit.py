"""Audit raw quoted spans separately from whole-packet schema acceptance."""
import json
import sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new


def audit(directory):
    reg=read(directory/'registration.json');run=read(directory/'run.json');ledger=[];counts=Counter()
    for row,saved in zip(reg['inputs'],run['results']):
        raw=saved['calls']['extract']['generation']['raw_response'];sources={'claim':row['text']}
        for i,e in enumerate(row['evidence'],1):
            for part in ('question','answer'):sources[f'E{i}.{part}']=e[part]
        record={'id':row['id'],'citations':[]}
        try:value=json.loads(raw)
        except ValueError:
            record['json_parseable']=False;counts['json_unparseable_packets']+=1;ledger.append(record);continue
        record['json_parseable']=True;counts['json_parseable_packets']+=1
        found=[]
        def visit(v):
            if isinstance(v,dict):
                for k,x in v.items():
                    if k=='citations' and isinstance(x,list):found.extend(x)
                    elif k=='s' and isinstance(x,list):
                        found.extend(dict(zip(('source','quote','occurrence'),c)) if isinstance(c,list) and len(c)==3 else c for c in x)
                    else:visit(x)
            elif isinstance(v,list):
                for x in v:visit(x)
        visit(value)
        for c in found:
            item={'raw_citation':c,'exact':False,'start_idx':None,'end_idx':None};counts['raw_citation_records']+=1
            if isinstance(c,dict) and isinstance(c.get('source'),str) and c['source'] in sources and isinstance(c.get('quote'),str) and c['quote'] and type(c.get('occurrence')) is int and c['occurrence']>=0:
                start=-1
                for _ in range(c['occurrence']+1):
                    start=sources[c['source']].find(c['quote'],start+1)
                    if start<0:break
                if start>=0:item.update(exact=True,start_idx=start,end_idx=start+len(c['quote']))
            counts['exact_raw_citations' if item['exact'] else 'invalid_raw_citations']+=1;record['citations'].append(item)
        record['citation_records']=len(found);ledger.append(record)
    return {'scope':'Raw citation records in parseable JSON, including rejected schemas. No repairs; NOT semantic correctness or usable-structure coverage.',
        'counts':dict(counts),'ledger':ledger,'run_sha256':sha(directory/'run.json'),'source_sha256':sha(Path(__file__))}


if __name__=='__main__':
    directory=Path(sys.argv[1]);out=audit(directory);write_new(directory/'literal_audit.json',out);print(out['counts'])
