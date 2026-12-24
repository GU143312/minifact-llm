"""Check the required statements recorded before any passage reading, separately from their use."""
from argparse import ArgumentParser
from .audit import facts,DIR
from .core import OUT,key,sha,stamp


def bind(create=False):
    p=DIR/'claims'
    summary=dict(plan=sha(DIR/'plan.json'),observations=key(facts()),
                 notes={x.name:sha(x) for x in sorted(p.glob('*.txt'))},stage='before passage reading')
    return stamp(DIR/'claim_lock.json',summary,create)


def reading(create=False):
    return stamp(DIR/'reading_rules.json',dict(facts=bind(),rules=sha(OUT/'READING_GUIDE.md')),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify','guide'))
    command=cli.parse_args().mode
    print(bind(True) if command=='create' else reading(command=='guide'))
