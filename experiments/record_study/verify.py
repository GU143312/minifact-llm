"""Read-only reproduction of counts or, with local data, the chain of experiment checks."""
from argparse import ArgumentParser
from pathlib import Path
import os
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
PRIMARY=('fit','cal','recent','earlier')
EXTRA=('ons','contrast_recent','contrast_earlier','atoms','ablation')
PUBLIC=('integrity verify','crosscheck','scope_check','lift_check','pool_check','pause verify','pause_check',
        'ending_check')


def inspection():
    steps=['models','cohort verify','postings verify','search verify','passages verify',
           'archive verify','ons_set verify','ons_extend verify']
    for k in PRIMARY:
        steps.extend([f'inputs {k} verify',f'pairs {k} bge verify',f'select {k} verify',
                    f'pairs {k} xnli verify',f'reader empty_{k} verify',f'signals empty_{k} verify',
                    f'reader {k} verify',f'signals {k} verify'])
        if k!='fit':
            steps.extend([f'joint {k} verify',f'local_baseline {k} verify'])
    steps.extend(['heads statement verify','heads materials verify','transfer verify',
             'decision choose verify','decision cal verify','profile curves verify',
             'development verify','shortcut verify','decision recent verify',
             'decision earlier verify','decision both verify','audit prompts verify',
             'review_kit verify','extract verify'])
    for k in ('recent','earlier'):
        steps.extend([f'focus {k} verify',f'focus {k} check',f'supplement {k} verify'])
    steps.extend(['fact_list verify','audit pages verify','audit lock verify','audit cut verify','audit done verify',
                  'atoms inputs verify','atoms notes verify','whole plan verify','whole lock verify','scope verify',
                  'recheck plan verify','recheck lock verify'])
    for k in EXTRA:
        steps.extend([f'signals {k} check_bge',f'signals {k} check_xnli',f'joint {k} verify',
                    f'local_baseline {k} verify',f'reader {k} verify',f'signals {k} verify',
                    f'decision {k} verify'])
    steps.extend(['census verify','profile bounds verify','flat verify','evidence verify',
                  'stopping verify','probe verify','ons_metrics verify','atoms export verify',
                  'lift verify','receipts verify','tables verify',
                  'pool plan verify','pool lock verify','pool_stats verify',
                  'explain plan verify','explain excerpt verify','explain reason verify','ending verify',
                  'book verify','integrity private'])
    return steps


def main():
    cli=ArgumentParser()
    cli.add_argument('--private',action='store_true',help='Also check locally retained data and journals')
    cli.add_argument('--list',action='store_true',help='List read-only checks and exit')
    a=cli.parse_args()
    jobs=list(PUBLIC)+(inspection() if a.private else [])
    if len(jobs)!=len(set(jobs)):
        raise RuntimeError('Duplicate command')
    env={**os.environ,'OPENBLAS_NUM_THREADS':'6','OMP_NUM_THREADS':'6','RAYON_NUM_THREADS':'8',
            'PYTHONUTF8':'1','HF_HUB_OFFLINE':'1','PYTHONDONTWRITEBYTECODE':'1',
            'HF_HUB_DISABLE_PROGRESS_BARS':'1'}
    for i,job in enumerate(jobs,1):
        parts=job.split()
        if parts[0] not in ('models','crosscheck','scope_check','lift_check','pool_check','pause_check',
                            'ending_check') and parts[-1] not in ('verify','check','check_bge','check_xnli','private'):
            raise RuntimeError('Expected a verification action')
        print(f'{i:3}/{len(jobs)}',job,flush=True)
        if not a.list:
            subprocess.run([sys.executable,'-X','utf8','-B','-m','record_study.'+parts[0],*parts[1:]],
                           cwd=ROOT,env=env,check=True)
    if not a.list:
        print('All checks passed',len(jobs))


if __name__=='__main__':
    main()
