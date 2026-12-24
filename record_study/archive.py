"""Pin the official releases; optional restore never accepts a different edition as historical data."""
from argparse import ArgumentParser
import time
from .core import RUN,OUT,code,need,read,save,sha,stamp,write
from .ons_set import DATA,inventory,freeze
from .ons_extend import FOLDER,sources

CATALOG=OUT/'official_files.json'


def records():
    for folder,items in ((DATA,inventory()),(FOLDER,sources())):
        for name,url in sorted(items.items()):
            yield folder/name,url


def register(create):
    rows=[dict(url=url,file=p.name,sha256=sha(p),size=p.stat().st_size) for p,url in records()]
    need(len(rows)==87 and len(set(r['file'] for r in rows))==87,'Expected 83 releases and 4 series')
    sig=save(CATALOG,rows,create)
    return stamp(RUN/'exports'/'sources.json',dict(ons=freeze(False),catalog=sig,
               code=code('archive.py','ons_set.py','ons_extend.py')),create)


def restore():
    import requests
    import hashlib
    checks=read(CATALOG)
    for (p,url),meta in zip(records(),checks,strict=True):
        need(p.name==meta['file'] and url==meta['url'] and url.startswith('https://www.ons.gov.uk/'),
             'Unregistered official URL')
        if not p.exists():
            time.sleep(5)
            with requests.get(url,stream=True,allow_redirects=False,timeout=(10,50)) as r:
                need(r.status_code==200,f'HTTP {r.status_code} for {p.name}. Retry later if rate limited.')
                buf=bytearray()
                for block in r.iter_content(65536):
                    buf.extend(block)
                    need(len(buf)<=meta['size'],'Official edition changed')
            need(hashlib.sha256(buf).hexdigest()==meta['sha256'],'Wrong or updated official edition')
            write(p,bytes(buf),True)
        need(sha(p)==meta['sha256'],'Local edition mismatch')
    return sha(CATALOG)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('create','verify','restore'))
    a=cli.parse_args()
    print(restore() if a.action=='restore' else register(a.action=='create'))
