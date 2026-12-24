"""Seal or independently check the synthetic minimal-interface delivery."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,require,now
from scripts.minimal_claims_run import D,PARENT,validate,specifications
from scripts.minimal_claims_report import summarize,DEST
from scripts import minimal_claims_health as health

def checks():
    r=validate();s=read(DEST/'summary.json');count=0
    require(s['registration_sha256']==sha(D/'registration.json'),'Summary registration')
    require(read(DEST/'registration.json')==r,'Delivered registration differs')
    for name,n in [('3b',40),('7b',24)]:
        run=read(D/name/'run.json');a=read(D/name/'audit.json');require(a['replayed_calls']==n and a['run_sha256']==sha(D/name/'run.json'),'Audit binding')
        require(len(run['calls'])==n,'Generation count')
        require(summarize(name)==s['models'][name],'Manual metrics or delivery differ')
        require(read(DEST/(name+'_review.json'))==read(D/name/'review.json'),'Delivered review differs')
        for spec,call in zip(specifications(r,name),run['calls']):
            require(spec==call['spec'] and call==read(D/name/'journal'/(spec['id']+'_'+spec['arm']+'.json')),'Journal/spec')
            if spec['stage']=='minimal':
                require(set(spec['request'])==({'source'} if spec['arm']=='claim' else {'question','answer'}),'Source isolation')
            count+=1
    a=read(D/'3b/run.json')['calls'];b=read(D/'7b/run.json')['calls']
    aa={(c['spec']['id'],c['spec']['arm']):c for c in a if c['spec']['stage']!='neutral'}
    for c in b:
        other=aa[c['spec']['id'],c['spec']['arm']]
        require(c['spec']==other['spec'] and c['generation']['messages']==other['generation']['messages'] and
            c['generation']['prompt_input_ids']==other['generation']['prompt_input_ids'],'Model comparison input differs')
    data=read(ROOT/'data/minimal_claims_20261203.json');require(data['cases']==r['cases'],'Dataset differs')
    log=(D.parent/'minimal_claims_20261203_tests.log').read_text(encoding='utf-8',errors='replace')
    require('Ran 460 tests' in log and '\nOK' in log and '(skipped=' not in log,'Test evidence')
    require(s['repeat_probe']['status']=='ambiguous' and len(s['repeat_probe']['candidates'])==2 and s['repeat_probe']['resolved'] is None,'Repeat locator')
    _,h=health.bindings();ha=read(health.H/'audit.json')
    require(s['health_diagnostic']==ha and read(DEST/'health_registration.json')==h,'Health delivery differs')
    require(ha['registration_sha256']==sha(health.H/'registration.json') and ha['replayed_calls']==8,'Health audit')
    health_runs={}
    for n in ('3b','7b'):
        require(ha['run_sha256'][n]==sha(health.H/n/'run.json'),'Health run binding')
        health_runs[n]=read(health.H/n/'run.json')['calls']
        require(len(health_runs[n])==4,'Health census')
        for spec,call in zip(health.specs(),health_runs[n]):
            require(call['spec']==spec and call==read(health.H/n/'journal'/(spec['id']+'_'+spec['arm']+'.json')),'Health journal/spec')
    require(all(a['generation']['messages']==b['generation']['messages'] and a['generation']['prompt_input_ids']==b['generation']['prompt_input_ids']
        for a,b in zip(health_runs['3b'],health_runs['7b'])),'Health model inputs differ')
    for name in ('3b','7b'):
        probe=read(D/('runtime_probe_'+name+'.json'))
        require(s['runtime_probes'][name]==probe and probe['probe_source_sha256']==sha(ROOT/'scripts/minimal_claims_runtime_probe.py'),'Runtime probe differs')
        require(probe['registration_sha256']==sha(D/'registration.json') and probe['execution']['actual_revision']==r['models'][name]['model_revision'],'Runtime probe identity')
    wa=read(D/'weights_audit_7b.json')
    require(s['official_weights_audit']==wa and wa['script_sha256']==sha(ROOT/'scripts/minimal_claims_weights_audit.py'),'Weights audit differs')
    require(wa['status']=='unverified' and wa['all_match'] is None and
        wa['failed_log_sha256']==sha(D.parent/'minimal_claims_20261203_weights_audit.log'),'Official checksum boundary not preserved')
    return {'calls':count,'neutral_calls':16,'two_model_calls':48,'same_model_input_pairs':24,'posthoc_health_calls':8,
        'health_same_input_pairs':4,'tests_recorded':460,'human_accuracy':None}

def files():
    patterns=['minimal_claims.py','scripts/*minimal_claims*.py','tests/test_minimal_claims.py','docs/MINIMAL_CLAIMS_PROTOCOL.md',
              'data/minimal_claims_20261203.json','reports/minimal_claims_20261203/*']
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted({p for pattern in patterns for p in ROOT.glob(pattern) if p.is_file() and p.name!='manifest.json'})}

def main(seal):
    c=checks();p=DEST/'manifest.json'
    if seal:
        raw={str(f):sha(f) for f in D.rglob('*.json')}
        raw.update({str(f):sha(f) for f in D.parent.glob('minimal_claims_20261203*.log')})
        write_new(p,{'sealed_at_utc':now(),'checks':c,'parent_sha256':sha(PARENT),'files':files(),'runtime_on_E':raw})
    m=read(p);require(m['checks']==c and m['parent_sha256']==sha(PARENT) and m['files']==files(),'Delivery binding')
    for f,h in m['runtime_on_E'].items():require(sha(Path(f))==h,'Runtime artifact changed')
    print({**c,'repository_files':len(m['files']),'runtime_files':len(m['runtime_on_E']),'result':'PASS'})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seal',action='store_true');main(p.parse_args().seal)
