"""Independently count delivered artifacts and verify frozen byte contracts."""
import argparse
import math
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,require,now
from news_structure.alignment import corrected_cells,INVALID
from scripts import news_structure_amended as amended,news_structure_compact as compact
from scripts.select_news_structure_validation import project,UPSTREAM,SHA
from scripts.news_structure_raw_review import summarize as raw_summary

RUNTIME=Path('E:/MiniFact-LLM-runtime/experiments');DEST=ROOT/'reports/news_structure_20261202'
NAMES=['news_structure_dev_20261202','news_structure_dev_capfix_20261202','news_structure_dev_compact_20261202','news_structure_selection_20261202','news_structure_validation_20261202']


def validate_delivery():
    summary=read(DEST/'summary.json');ledger=read(DEST/'case_ledger.json')['cases'];total=0;seen=[]
    for name,dirname in [('dev_verbose',NAMES[1]),('dev_compact',NAMES[2]),('validation',NAMES[4])]:
        p=RUNTIME/dirname;r=(amended.validate if name=='dev_verbose' else compact.validate)(p)
        run=read(p/'run.json');m=read(p/'metrics.json');s=summary['runs'][name]
        require(s['cells']==corrected_cells(m)['cells'],'Corrected semantic cells differ')
        require(s['registration_sha256']==sha(p/'registration.json') and s['run_sha256']==sha(p/'run.json') and s['metrics_sha256']==sha(p/'metrics.json'),'Summary bindings differ')
        require([o['id'] for o in run['results']]==[x['id'] for x in r['inputs']],'Run census')
        for o in run['results']:
            for arm,call in o['calls'].items():
                require(call==read(p/'journal'/o['id']/(arm+'.json')),'Generation journal differs')
                g=call['generation'];ids=g['generated_token_ids'];trace=g['token_trace']
                require(len(trace)==len(ids)>0,'Token trace census')
                require(all(t['step']==i and t['token_id']==ids[i] and math.isfinite(t['raw_logprob']) for i,t in enumerate(trace)),'Token trace invalid')
                require(g['generation_params']['max_new_tokens']==(16 if arm=='direct' else 2048),'Actual cap differs')
                total+=1
            case=next(x for x in ledger if x['stage']==name and x['id']==o['id'])
            require(case['raw_response']==o['calls']['extract']['generation']['raw_response'],'Delivered response changed')
            seen.append((name,o['id']))
        require(s['valid_structure_count']==sum(v['automatic']['status'] not in INVALID for v in m['structures'].values()),'Valid structure count')
        if name!='dev_verbose':
            raw=read(p/'raw_semantic_review.json');reviews={x['id']:x['review'] for x in raw['ledger']}
            require(raw_summary(p,reviews)==raw,'Raw semantic annotation counts or exact fragments differ')
    require(len(seen)==len(ledger)==48 and len(set(seen))==48 and total==96==summary['actual_task_generation_records_replayed'],'Final case/call census')
    require(sha(UPSTREAM)==SHA,'Upstream changed');up=read(UPSTREAM)
    p=RUNTIME/NAMES[3]/'validation_bundle.json';bundle=read(p)
    require(sha(p)==sha(ROOT/'data/news_structure_validation_20261202.json'),'Public standardized dataset bytes differ')
    for row,ref in zip(bundle['inputs'],bundle['references']):
        projected,error=project(up[ref['source_index']],ref['source_index']);require(error is None and row==projected,'Sample text or retained QA differ from pinned source')
        require(ref['human_confirmed'] is False and ref['reviewer_type']=='agent','Reference provenance')
    require(len(bundle['inputs'])==24 and len({r['event_group'] for r in bundle['references']})==24,'Validation event identifiers')
    selection=read(RUNTIME/NAMES[3]/'selection.json');require(selection['selected']=='compact','Selected implementation mismatch')
    require(all(x['same_tokens'] for x in selection['direct_control_bridges']),'Repeated direct baseline tokens differ')
    probes=read(DEST/'engine_probes.json');require(probes['invariance_preserved']==probes['invariance_checks']==36 and all(x['observed_expected_boundary'] for x in probes['semantic_boundary_probes']),'Probe result differs')
    log=(RUNTIME/'news_structure_20261202_tests.log').read_text(encoding='utf-8',errors='replace')
    require('Ran 449 tests' in log and '\nOK' in log and '(skipped=' not in log,'Recorded core tests not passing as described')
    return {'complete_task_calls':total,'case_rows':len(ledger),'validation_inputs_checked_against_pinned_source':24,
        'direct_control_same_token_sequences':len(selection['direct_control_bridges']),'core_tests_recorded':449,
        'invariance_probes':36,'boundary_probes':3,'formal_human_accuracy':None}


def files():
    patterns=['news_structure/*.py','scripts/news_structure*.py','scripts/select_news_structure*.py',
        'scripts/curate_news_structure_validation.py','scripts/report_news_structure.py','scripts/verify_news_structure_delivery.py','scripts/review_news_structure_validation.py',
        'tests/test_news_structure*.py','docs/NEWS_STRUCTURE*.md','reports/news_structure_20261202/*','data/news_structure_validation_20261202.json']
    paths={p for pattern in patterns for p in ROOT.glob(pattern) if p.is_file() and p.name!='artifact_manifest.json'}
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}


def main(seal=False):
    checks=validate_delivery();manifest=DEST/'artifact_manifest.json'
    if seal:
        rawfiles={str(p):sha(p) for name in NAMES for p in sorted((RUNTIME/name).rglob('*.json'))}
        for name in NAMES:
            for suffix in ('.log','_audit.log'):
                p=RUNTIME/(name+suffix)
                if p.exists():rawfiles[str(p)]=sha(p)
        p=RUNTIME/'news_structure_20261202_tests.log';rawfiles[str(p)]=sha(p)
        reg=read(RUNTIME/NAMES[2]/'registration.json')
        write_new(manifest,{'sealed_at_utc':now(),'checks':checks,'frozen_sources':{**reg['sources'],**reg['amendment_sources'],**reg['compact_sources']},
            'delivery_files':files(),'raw_artifacts_on_E':rawfiles,
            'missing_record':'The first cap-misconfigured extraction failed before journaling; its raw output is unavailable. Not counted in 96 audited complete-run task calls.',
            'human_reference_status':'Agent draft only; formal human accuracy null; no production promotion'})
    m=read(manifest);require(checks==m['checks'],'Delivery checks changed')
    for p,h in {**m['frozen_sources'],**m['delivery_files']}.items():require(sha(ROOT/p)==h,'Repository hash differs: '+p)
    for p,h in m['raw_artifacts_on_E'].items():require(sha(Path(p))==h,'Runtime artifact changed: '+p)
    require(files()==m['delivery_files'],'Delivery file census changed')
    print({**checks,'frozen_sources_verified':len(m['frozen_sources']),'delivery_files_verified':len(m['delivery_files']),
        'runtime_files_verified':len(m['raw_artifacts_on_E']),'result':'PASS'})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seal',action='store_true');main(p.parse_args().seal)
