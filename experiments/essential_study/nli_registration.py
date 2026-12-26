"""Archive and strictly check the control-only correction before any N/I experiment rows."""
import ast
from .core import RUN, CODE, require, read, sha, stamp, object_sha

ORIGINAL='27044ba2126f6973eef412ac261a89fc751059ec89c0772f8425684e8da619a1'
SESSION='100729d38ba899ec8e6de691656af07469687d30beb7c4403378907b100c3cfc'
PREFLIGHT='1e5ed76750f638b601d6759eb9c95498674e8251bf9657c488e79ec29d0ff7e1'


def body(path):
    tree=ast.parse(path.read_text(encoding='utf-8'))
    # Compare all inference functions except the synthetic pair and the registration.
    return {f.name:ast.dump(f).replace("value='independent_v2'","value='independent'")
            for f in tree.body if isinstance(f,ast.FunctionDef) and f.name not in ('design','checks')}


def register(path,setting,create):
    require(sha(path)==ORIGINAL,'First registration was changed')
    first=read(path)
    root=RUN/'independent'
    session=root/'dev/session.json'
    probe=root/'dev/journal/00000.json'
    require(sha(session)==SESSION and sha(probe)==PREFLIGHT and
            set(p for p in root.rglob('*') if p.is_file())=={session,probe},
            'First run should contain exactly one synthetic batch')
    event=read(probe)
    require(event['session']==SESSION and event['batch']==0 and
            [v.index(max(v)) for v in event['scores']]==[1,2],'Different control failure')
    saved=RUN/'audit/independent.v1.py'
    key='essential_study/independent.py'
    require(sha(saved)==first['code'][key] and body(saved)==body(CODE/'independent.py'),
            'Classification or aggregation changed')
    previous={k:v for k,v in first.items() if k!='utc'}
    require(previous=={**setting,'code':{**setting['code'],key:sha(saved)}},'Design drift')
    from .independent import checks
    return stamp(RUN/'independent.v2.lock.json',dict(**setting,
              previous=ORIGINAL,preflight=PREFLIGHT,session=SESSION,
              registration=sha(CODE/'nli_registration.py'),control=object_sha(checks()),
              correction='Synthetic checks now include their original question as in prepare(). No scored rows in v1.'),
              create)
