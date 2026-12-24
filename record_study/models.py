"""Local, version-bound assets. Download is explicit and never enabled during experiments."""
from argparse import ArgumentParser
from pathlib import Path
from .core import (RUN, RAW, MODULE, DATA, DATA_HASH, PARQUET, LIB_HASH, VERSION,
                   need, read, sha)

CONFIG = MODULE / 'models.json'
DIGEST = 'b2f70648d32453c703e644b2273b8080550013428acac442484368cc90feb250'


def manifest():
    need(sha(CONFIG)==DIGEST,'Pinned files changed')
    return read(CONFIG)


def assets():
    for k, items in manifest().items():
        for f, metadata in items['files'].items():
            yield items['name'],items['revision'],RUN/'models'/k/f,metadata['size'],metadata['sha256']
    for p, size, h in ((DATA,32694446,DATA_HASH), (PARQUET,1664670352,LIB_HASH)):
        yield 'datasets/zxc123cc/TrendFact',VERSION,p,size,h


def snapshot(k):
    plan = manifest()[k]
    path = RUN/'models'/k
    need(set(f.name for f in path.iterdir())==set(plan['files']), 'Unexpected model assets')
    for s, meta in plan['files'].items():
        need(sha(path/s)==meta['sha256'], 'Different assets for '+k)
    return path


def check(download=False, mirror=False):
    for repo, revision, file, size, digest in assets():
        if not file.exists() and download:
            import requests
            host = 'hf-mirror.com' if mirror else 'huggingface.co'
            url = 'https://'+host+'/'+repo+'/resolve/'+revision+'/'+file.name
            file.parent.mkdir(exist_ok=True, parents=True)
            temp = file.with_name(file.name+'.partial')
            with requests.get(url,stream=True,timeout=(15,120)) as r:
                r.raise_for_status()
                n = 0
                with temp.open('wb') as h:
                    for block in r.iter_content(1024*1024):
                        n += len(block)
                        need(n<=size,'Size limit')
                        h.write(block)
            need(n==size and sha(temp)==digest and not file.exists(),'Download mismatch')
            temp.rename(file)
        need(file.is_file() and file.stat().st_size==size and sha(file)==digest,
             'Check missing or changed file '+file.name)
        print(repo,file.name,size,flush=True)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--download',action='store_true')
    cli.add_argument('--mirror',action='store_true')
    args = cli.parse_args()
    check(args.download,args.mirror)
