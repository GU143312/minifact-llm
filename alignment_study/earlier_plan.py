"""Protect the extension from edits after earlier HTML release testing starts."""
import argparse

from direct_study.boundary import stamp, bind
from .bulletin_plan import BASE, publication
from .shared import RUN, RAW, OUT, read, require, sha

RAW_DIR = RAW/'earlier'
WORK = RUN/'earlier'
LOCK = WORK/'plan.json'
DEVELOPMENT = ('3-01082024-ap','3-30082024-bp')
PROGRAMS = ['docs/ALIGNMENT_ELLIPSIS.md','scripts/get_alignment_prior.ps1',
            'alignment_study/ellipsis.py','alignment_study/earlier_plan.py',
            'alignment_study/bulletin_reader.py','alignment_study/bulletin.py',
            'alignment_study/bulletin_source.py','tests/test_alignment_ellipsis.py']


def freeze(create=False):
    pages = sorted(RAW_DIR.glob('*.html'), key=lambda f:publication(f.stem))
    require(len(pages)==7 and pages[0].stem=='3-01032024-bp' and
            tuple(x.stem for x in pages[-2:])==DEVELOPMENT,'Unexpected archive')
    chain = [dict(key=f.stem, published=publication(f.stem).isoformat(),
                  url=BASE+f.stem, raw=sha(f), reference=2024*12+i, development=f.stem in DEVELOPMENT)
             for i,f in enumerate(pages)]
    return stamp(LOCK,dict(chain=chain, code=bind(PROGRAMS),
                           previous=sha(OUT/'decisions/bulletin_test.json')),create)


def catalog():
    freeze()
    return read(LOCK)['chain']


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(freeze(cli.parse_args().create))
