"""Read only fixed data files. Never execute upstream scripts or unpack an archive indiscriminately."""
import argparse
import hashlib
from zipfile import ZipFile

from direct_study.common import RAW, object_sha, require, sha
from evidence_study.numeric_data import EXTERNAL, HASHES, QUAN, TS

TS_REV = '88bcb31fdc81be45971a447c4bd6cfeb19de1440'
QUAN_REV = '20b766c19e1049d99e0e9e196c50c0db2bc477e9'
ARCHIVE = '20ab3bbbc7f4a1747a29d46447d626136f55f60f05f16ecef7fd3916c056c0a7'
TS_FILES = '24858db23529d0a335537fc2063c0c84245cb25bef12a6db6dd30e73193ac35f'
QUAN_CARD = '1c3c4c57ef6045a3cd63eee9f5f76689da124741ea08445d214f4e5b73e4c1c8'


def safe(path):
    target = path.resolve()
    require(target.is_relative_to(EXTERNAL.resolve()),'Out-of-scope download path')
    return target


def create(path,blob):
    path = safe(path)
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:
            f.write(blob)
    require(path.read_bytes()==blob,'Existing data differ from the upstream version')


def fetch(path,url,expected):
    path = safe(path)
    if not path.exists():
        import requests
        response = requests.get(url,timeout=(15,240))
        response.raise_for_status()
        require(hashlib.sha256(response.content).hexdigest()==expected,'Unexpected release, no files written')
        create(path,response.content)
    require(sha(path)==expected,'Source digest mismatch: '+path.name)


def install():
    archive = EXTERNAL/'tsver-release.zip'
    fetch(archive,'https://codeload.github.com/marekstrong/TSVer/zip/'+TS_REV,ARCHIVE)
    with ZipFile(archive) as src:
        prefix = 'TSVer-'+TS_REV+'/'
        for member in src.infolist():
            if member.is_dir() or not member.filename.startswith(prefix):
                continue
            relative = member.filename[len(prefix):]
            if relative.startswith('data/') or relative in ('LICENSE','README.md'):
                create(TS.parent/relative,src.read(member))
    main = 'https://raw.githubusercontent.com/factiverse/QuanTemp/'+QUAN_REV+'/'
    fetch(QUAN.parents[1]/'README.md',main+'README.md',QUAN_CARD)
    for name,expected in HASHES.items():
        fetch(QUAN/name,main+'data/raw_data/'+name,expected)


def verify_series():
    docs = [TS.parent/'README.md',TS.parent/'LICENSE',*(p for p in TS.rglob('*') if p.is_file())]
    files = {p.relative_to(TS.parent).as_posix():sha(safe(p)) for p in docs}
    digest = object_sha({k:files[k] for k in sorted(files)})
    require(len(files)==409 and digest==TS_FILES,'TSVer release differs')
    return digest


def verify():
    card = QUAN.parents[1]/'README.md'
    if not card.exists():
        card = RAW/'QuanTemp/README.md'
    require(sha(card)==QUAN_CARD and all(sha(QUAN/k)==v for k,v in HASHES.items()),'QuanTemp source drift')
    return dict(tsver=verify_series(),quantemp=object_sha(HASHES))


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=['download','verify'])
    if p.parse_args().mode=='download':
        install()
    print(verify())
