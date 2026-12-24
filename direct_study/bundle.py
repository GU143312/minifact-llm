"""Verify portable research artifacts without access to the private runtime or model weights."""
from argparse import ArgumentParser
from pathlib import Path
import re

from direct_study.common import REPORT,ROOT,put,read,require,sha

BLOCKED = ('c:/users/','c:\\users\\','docs.google.com/document/d/','colab.research.google.com/drive/',
           'raw_response_with_special_tokens','reviewer_pseudonym','response_verbatim',
           '"hidden_f32":','"speaker_description":','"justification":','"raw_sha256":')


def validate_text(path,folder):
    data = path.read_bytes()
    text = data.decode('utf-8-sig')
    scan = text if path.resolve()!=Path(__file__).resolve() else re.sub(
        r'(?s)^BLOCKED = .*?^\s*def validate_text', 'def validate_text', text, count=1, flags=re.M)
    require(all(p not in scan.casefold() for p in BLOCKED),'Unexpected private field in '+path.name)
    require(b'\r' not in data and not re.search(r'[ \t]+$',text,re.M),'Whitespace drift: '+path.name)
    if path.suffix=='.md':
        for item in re.findall(r'\]\(([^)]+)\)',text):
            if item.startswith(('https://','http://','#')):
                continue
            target = (path.parent/item.split('#')[0]).resolve()
            require(target.is_relative_to(ROOT) and (target.is_file() or target==folder/'manifest.json'),
                    'Missing local link in '+path.name+' to '+item)


def inventory(study):
    require(study in ('direct','transfer'),'Unexpected study')
    folder = ROOT/'reports'/(study+'_20261214')
    program = ROOT/(study+'_study')
    include = set()
    for place,suffixes in ((folder,{'.md','.csv','.html','.json'}),(program,{'.py','.json','.html'})):
        for p in place.iterdir():
            if p.name=='__pycache__' or p==folder/'manifest.json':
                continue
            require(p.is_file() and p.suffix in suffixes and not p.is_symlink(),'Unexpected file '+p.name)
            include.add(p)
    include.update((ROOT/'docs').glob(study.upper()+'_*.md'))
    include.update((ROOT/'tests').glob('test_'+study+'*.py'))
    earlier = 'accuracy' if study=='direct' else 'direct'
    include.add(ROOT/'reports'/(earlier+'_20261214')/'manifest.json')
    for f in sorted(include):
        validate_text(f,folder)
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(include)}


def checks(folder=REPORT):
    from direct_study.audit_review import verify
    from direct_study.replay import dt,public_replay
    from direct_study.transitions import audit
    summary = public_replay(folder)
    verify(folder)
    require(audit(folder)==read(folder/'transitions.json'),'Transition audit failed')
    runs = read(folder/'runs.json')
    adequacy = read(folder/'adequacy.json')
    swapped = read(folder/'evidence_swap.json')
    require(dt(runs['predictions_saved'])<=dt(adequacy['review']['utc'])<=dt(runs['scored'])
            and dt(swapped['registered'])<dt(runs['scored']) and swapped['selection'] is False,
            'Unexpected auxiliary analysis order')
    for method in ('D','candidate'):
        for source,n in [('av',56),('liar',320)]:
            x = swapped['counts'][method][source]
            shared = x['agrees_target']-x['follow_target']
            require(x['n']==n and x['different']==x['follow_target']+x['follow_donor']+x['deferred']
                    and x['undecided']>=x['deferred'] and shared==x['agrees_donor']-x['follow_donor']
                    and 0<=shared<=n-x['different']-x['undecided']+x['deferred'],
                    'Inconsistent mismatch diagnostic')
    return summary


def main():
    p = ArgumentParser()
    p.add_argument('mode',choices=('publish','verify'))
    args = p.parse_args()
    content = dict(summary=checks(),files=inventory('direct'))
    path = REPORT/'manifest.json'
    if args.mode=='publish':
        put(path,content)
    require(read(path)==content,'Research package changed')
    print(content['summary'],'checked',len(content['files']),'files')


if __name__=='__main__':
    main()
