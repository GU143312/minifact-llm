"""Read-only replay. No model generation, data download, answer creation or repair."""
from argparse import ArgumentParser
from pathlib import Path
import os
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
OLD=('fit','cal','earlier','recent')
TEST=('late','early')
ALL=OLD+TEST
MORE=TEST+('numeric',)
MAIN=['both_'+n for n in ALL]
ONE=['probe_'+kind+'_'+n for n in TEST for kind in ('only','expanded')]


def private():
    inputs=['sample verify','base both index verify','base both search verify','base both windows verify']
    for n in TEST:
        inputs.extend(f'base {n} {op} verify' for op in ('bge','choose','xnli','baseline','newer','features'))
    inputs.extend(f'pool {n} verify' for n in ('fit','cal',*TEST))
    for n in ALL:
        inputs.extend([f'pool {n} check',f'matrix {n} verify'])
    inputs.append('rank verify')
    for n in ALL:
        inputs.extend([f'material {n} verify',f'merge {n} material verify'])
    inputs.extend(f'single {n} verify' for n in TEST)
    sources=inputs+['official verify','tables verify','numeric verify','binding verify',
          'merge numeric probe verify','swap verify','merge swap probe verify','contracts verify','weights verify','preflight q35_4 verify run','preflight q35_9 verify run']
    sources.extend(f'blind {n} verify' for n in ('ask','one','two','all'))
    sources.extend(['withdraw open verify','withdraw close verify','review verify'])
    sources.extend(f'views {n} verify' for n in OLD[1:])

    core=[]
    for n in ALL:
        tag='expanded_'+n
        core.extend(f'base {tag} {op} verify' for op in ('bge','xnli','newer','features'))
        if n in TEST:
            core.extend([f'base {tag} baseline verify',f'base both_{n} baseline verify',
                         f'merge {tag} probe verify'])
    for tag in ('numeric','withdraw','swap'):
        core.extend(f'base {tag} {op} verify' for op in ('bge','xnli','newer','features'))
    core.extend(['base numeric baseline verify','base swap baseline verify'])
    names=MAIN+ONE+['probe_numeric','probe_withdraw','probe_swap']
    for tag in names:
        core.extend([f'merge {tag} prompt verify',f'continuation {tag} qa verify'])
    cards=[f'{n} J' for n in (*ALL,'numeric')]+[f'{n} {s}' for n in TEST for s in ('a','c')]
    core.extend(f'features {tag} four verify' for tag in cards)
    core.extend(f'views {n} verify' for n in MORE)
    scale=['paged verify test']+[f'large {tag} verify measure' for tag in names]
    scale.extend(f'features {tag} nine verify' for tag in cards)
    decisions=['train choose_nine verify','train fit verify']+[
        f'predict {n} verify' for n in (*MORE,'seal')]+['response predict verify','switchback predict verify']
    analysis=['boundary check','complete first verify','complete second verify','reserve left verify','reserve right verify','reference verify']+[f'{op} verify' for op in ('ledger','outcome','support','numbers','response result',
        'focus','exports','census','reserve_stats','gaps','reference_stats','boundary','switchback result','dashboard','receipts')]+['integrity private']
    supplement=['further verify','further_read one verify','further_read two verify',
                'further_model four verify','further_model nine verify','further_results verify']
    rationale=['reasons verify','argument_data verify','reason_page verify']
    return dict(sources=sources,core=core,scale=scale,decisions=decisions,
                analysis=analysis,supplement=supplement,rationale=rationale,
                dependence=['dependence_input verify'])


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--private',action='store_true',help='Also check the local immutable inputs and journals')
    p.add_argument('--list',action='store_true')
    p.add_argument('--stage',action='append',choices=['public',*private()])
    args=p.parse_args()
    blocks={'public':['integrity verify','crosscheck','effects verify','detail_report verify','constraints verify',
                      'followup verify','arguments verify','dependence verify']}
    if args.private:
        blocks.update(private())
    if args.stage and set(args.stage)-blocks.keys():
        p.error('Pass --private for local data checks')
    jobs=[op for name,operations in blocks.items() if not args.stage or name in args.stage
          for op in operations]
    if not jobs or len(jobs)!=len(set(jobs)):
        raise ValueError('Missing or duplicate jobs')
    env=dict(os.environ)
    env.update(PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',PYTHONUTF8='1',
             PYTHONIOENCODING='utf-8',OPENBLAS_NUM_THREADS='6',OMP_NUM_THREADS='6',RAYON_NUM_THREADS='8')
    start=time.monotonic()
    for j,op in enumerate(jobs,1):
        args0=['-m','repair_study.'+op.split()[0],*op.split()[1:]]
        if op=='crosscheck':
            args0=['-I','repair_study/crosscheck.py']
        print(f'[{j}/{len(jobs)}]',*args0,flush=True)
        if not args.list:
            subprocess.run([sys.executable,'-X','utf8','-B',*args0],cwd=ROOT,check=True,env=env)
    if not args.list:
        print(len(jobs),'read-only jobs OK',round(time.monotonic()-start,1),'seconds')


if __name__=='__main__':
    main()
