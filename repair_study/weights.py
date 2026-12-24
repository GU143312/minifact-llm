"""Pinned Qwen3.5-9B. Public data, no model-provided code, no login or uploads."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import hashlib
import re
import time
from .shared import ROOT, RUN, code, read, sha, stamp, need

CONFIG=ROOT/'direct_study/models.json'
PIN='02c64360c4c989aad28d1b4b95557b8998c790877a03bb8c3cea135f4bba939c'
DIR=RUN/'weights'
SOURCES=('huggingface.co','hf-mirror.com')


def specification():
    need(sha(CONFIG)==PIN,'Changed release file')
    m=read(CONFIG)['q35_9']
    need(m['repo_id']=='Qwen/Qwen3.5-9B' and m['revision']=='c202236235762e1c871ad0ccb60c8ee5ba337b9a',
        'Wrong model')
    return m


def inspect(p,f):
    need(p.is_file() and p.stat().st_size==f['size'],'Object missing or incomplete '+f['name'])
    if f['sha256']:
        need(sha(p)==f['sha256'],'File checksum mismatch')
    else:
        raw=p.read_bytes()
        need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==f['git_blob_id'],
             'Wrong configuration')
    return f['sha256'] or f['git_blob_id']


def fetch(host,f):
    import requests
    m=specification()
    path=DIR/f['name']
    if path.exists():
        return inspect(path,f)
    p=path.with_suffix(path.suffix+'.incoming')
    url='https://'+host+'/'+m['repo_id']+'/resolve/'+m['revision']+'/'+f['name']
    total=f['size']
    last=0
    attempts=0
    while not p.exists() or p.stat().st_size<total:
        offset=p.stat().st_size if p.exists() else 0
        headers={'Accept-Encoding':'identity'}
        if offset:
            headers['Range']=f'bytes={offset}-'
        try:
            with requests.get(url,stream=True,headers=headers,timeout=(15,75)) as r:
                r.raise_for_status()
                if r.status_code==206:
                    field=r.headers.get('Content-Range','')
                    target=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',field)
                    need(target and int(target[1])==offset and int(target[3])==total,'Unexpected resume range')
                else:
                    need(not offset and r.status_code==200,'Server did not accept offset')
                with p.open('ab') as out:
                    need(out.tell()==offset,'Concurrent download')
                    for part in r.iter_content(1024*1024):
                        need(out.tell()+len(part)<=total,'Too many bytes')
                        out.write(part)
                        if out.tell()-last>=512*1024*1024:
                            last=out.tell()
                            print(f['name'],last//2**20,'MiB',flush=True)
            need(p.stat().st_size>offset,'Empty transfer')
            attempts=0
        except (requests.RequestException,ValueError) as e:
            attempts+=1
            print(f['name'],type(e).__name__,getattr(getattr(e,'response',None),'status_code',None),
                   offset,attempts,flush=True)
            if attempts>=5:
                raise RuntimeError('Could not retrieve '+f['name']) from None
            time.sleep(attempts*3)
    value=inspect(p,f)
    need(not path.exists(),'Concurrent file')
    p.rename(path)
    print(f['name'],'verified',flush=True)
    return value


def snapshot(host=None,make=False):
    m=specification()
    if host:
        need(host in SOURCES,'Unknown model provider')
        DIR.mkdir(parents=True,exist_ok=True)
        with ThreadPoolExecutor(max_workers=2) as workers:
            results=list(workers.map(lambda f:fetch(host,f),m['files']))
    else:
        results=[inspect(DIR/f['name'],f) for f in m['files']]
    need(set(p.name for p in DIR.iterdir())=={f['name'] for f in m['files']},'Unknown local assets')
    return stamp(RUN/'weights.json',dict(code=code('weights.py'),spec=PIN,source=m['repo_id'],
                 revision=m['revision'],checks=results),make)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('verify','fetch','create'))
    cli.add_argument('--host',choices=SOURCES,default=SOURCES[0])
    args=cli.parse_args()
    print(snapshot(args.host if args.action=='fetch' else None,args.action!='verify'))
