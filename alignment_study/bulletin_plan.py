"""Freeze the release list, exclusions and numerical reader before parsing the other months."""
import argparse
from datetime import datetime
import re

from direct_study.boundary import stamp, bind
from .shared import RAW, RUN, sha, read, require

BASE = 'https://ec.europa.eu/eurostat/en/web/products-euro-indicators/w/'
DIR = RAW/'bulletins'
WORK = RUN/'bulletin'
DEV = ('3-03062025-bp', '3-02122026-ap')
PHASE = 'bulletin_test'
FILES = ['docs/ALIGNMENT_BULLETIN.md', 'scripts/get_alignment_bulletins.ps1',
         'alignment_study/bulletin_reader.py', 'alignment_study/bulletin_plan.py',
         'alignment_study/shared.py', 'direct_study/common.py']


def publication(name):
    require(re.fullmatch(r'3-\d{8}-[a-z]+', name), 'Invalid release name')
    return datetime.strptime(name.split('-')[1], '%d%m%Y').date()


def register(create=False):
    pages = sorted(DIR.glob('*.html'), key=lambda d: publication(d.stem))
    names = [f.stem for f in pages]
    require(len(pages) == len(set(names)) == 27 and names[0] == '3-02102024-ap'
            and names[-1] == DEV[-1] and set(DEV) <= set(names), 'Incomplete release list')
    chain = [dict(key=f.stem, published=publication(f.stem).isoformat(),
                  url=BASE+f.stem, raw=sha(f), development=f.stem in DEV) for f in pages]
    return stamp(WORK/'selection.json', dict(code=bind(FILES), chain=chain), create)


def catalog():
    register()
    return read(WORK/'selection.json')['chain']


if __name__ == '__main__':
    cmd = argparse.ArgumentParser()
    cmd.add_argument('--create', action='store_true')
    print(register(cmd.parse_args().create))
