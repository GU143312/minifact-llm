"""Independent preservation/reproduction/journal checks after completed inference."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from accuracy_backend import decision_from_generation
from evidence_selection.runner import sources
from next_eval.common import read,sha,write_new,require,now
from next_eval.runner import order

FIELDS=('messages','generation_params','prompt_input_ids','generated_token_ids','raw_response')


def same_calls(a,b):
    return len(a)==len(b) and all(x['role']==y['role'] and
        all(x['generation'][k]==y['generation'][k] for k in FIELDS) for x,y in zip(a,b))


def verify(runtime,history,output):
    run,frozen=read(runtime/'dev.run.json'),read(runtime/'dev.freeze.json')
    require(run['completed'] is True,'Complete run required')
    old=read(history/'pipeline_adjustments_20261130/round2.dev.run.json')
    oldrows={r['id']:r for r in old['results']}
    diag=read(history/'review_diagnostic_20261130/run.json')
    reviews={r['id']:r['generation'] for r in diag['records'] if r['cell']=='B'}
    baseline={a:[] for a in ('D','F')}
    hidden=[]
    branch=[]
    journal_calls=0
    journal_index=0
    journal=runtime/'dev.run.journal'
    for i,row in enumerate(run['results']):
        for a in ('D','F'):
            baseline[a].append({'id':row['id'],'same':same_calls(row['arms'][a]['calls'],oldrows[row['id']]['arms'][a]['calls'])})
        h,s=row['arms']['H'],row['arms']['S']
        hprefix=h['calls'][:-1] if h['evidence_review'] is not None else h['calls']
        sprefix=s['calls'][:len(hprefix)]
        branch.append({'id':row['id'],'same':same_calls(hprefix,sprefix)})
        if h['evidence_review'] is not None:
            g=h['calls'][-1]['generation']
            hidden.append({'id':row['id'],'same':all(g[k]==reviews[row['id']][k] for k in FIELDS)})
        for arm in order(frozen['arms'],i):
            folder=journal/f'arm_{journal_index:03d}'
            require(read(folder/'binding.json')=={'index':journal_index,'id':row['id'],'arm':arm},'Journal binding differs')
            result=row['arms'][arm]
            require(read(folder/'result.json')==result,'Journal result differs')
            paths=sorted(folder.glob('call_*.json'))
            require(len(paths)==len(result['calls']),'Journal call count differs')
            records=[read(p) for p in paths]
            for record,call in zip(records,result['calls']):
                g=record['generation']
                if record['role'] in ('decision','verify'):g=decision_from_generation(g)['generation']
                require(call=={'role':record['role'],'generation':g},'Journal generation differs')
                journal_calls+=1
            require(result['elapsed_seconds']==sum(r['elapsed_seconds'] for r in records),'Journal time differs')
            require(result['peak_cuda_allocated_bytes']==max(r['peak_cuda_allocated_bytes'] for r in records),'Journal memory differs')
            journal_index+=1
    previous=read(history/'review_diagnostic_20261130/execution.freeze.json')['sources_sha256']
    require(len(previous)==58 and all(sources()[p]==h for p,h in previous.items()),'Historical code changed')
    historical_artifacts=0
    for name in ('pipeline_repair_20261130','pipeline_adjustments_20261130','review_diagnostic_run_20261130'):
        folder=ROOT/'reports'/name
        for p,h in read(folder/'publication.json')['artifacts_sha256'].items():
            require(sha(folder/p)==h,'Historical report changed')
            historical_artifacts+=1
    with zipfile.ZipFile(runtime/'dev.source_snapshot.zip') as z:
        require(z.testzip() is None,'Snapshot CRC failure')
        require(all(hashlib.sha256(z.read(p)).hexdigest()==h for p,h in frozen['sources_sha256'].items()),'Snapshot source differs')
        require(hashlib.sha256(z.read('execution.freeze.json')).hexdigest()==sha(runtime/'dev.freeze.json'),'Snapshot freeze differs')
    value={'checked_at_utc':now(),'passed':True,'run_sha256':sha(runtime/'dev.run.json'),
           'old_58_files_unchanged':True,'historical_artifacts_unchanged':historical_artifacts,
           'snapshot_crc_and_hashes_passed':True,'journal_arm_results':journal_index,'journal_calls':journal_calls,
           'failure_records':[{'name':p.name,'sha256':sha(p),'exception_type':read(p)['exception_type']} for p in sorted(journal.glob('failure_*.json'))],
           'pending_records':[p.name for p in journal.rglob('*.pending')],
           'baseline_reproduction':baseline,'hidden_review_reproduction':hidden,'HS_proposal_branch_reproduction':branch,
           'reproduction_fields':list(FIELDS),'note':'Reproduction mismatches are retained, not silently rerun. Same IDs/prompts/output tokens do not prove generalization.'}
    require(not value['pending_records'],'Unresolved pending writes')
    write_new(output,value)
    return {'baseline_exact':{a:sum(r['same'] for r in v) for a,v in baseline.items()},
            'hidden_exact':sum(r['same'] for r in hidden),'hidden_total':len(hidden),
            'proposal_branches_exact':sum(r['same'] for r in branch),'failure_records':len(value['failure_records']),
            'journal_calls':journal_calls,'historical_artifacts_unchanged':historical_artifacts}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime',type=Path,required=True)
    p.add_argument('--history',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(verify(a.runtime,a.history,a.output),indent=2))


if __name__=='__main__': main()
