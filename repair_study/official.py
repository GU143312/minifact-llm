"""Snapshot public retail releases. Keep page bodies out of the repository."""
from argparse import ArgumentParser
from urllib.parse import urlsplit
import time
from .shared import RUN, OUT, code, sha, need, read, save, stamp, write

FOLDER=RUN/'nbs'
URLS=OUT/'official.json'
LOCK=OUT/'official_hashes.json'


def validate(url):
    import re
    need(re.fullmatch(r'https://www\.stats\.gov\.cn/(?:sj/(?:zxfb|zxfbhjd)|xxgk/sjfb/zxfb2020)/\d{6}/t\d{8}_\d+\.html',url)
        and urlsplit(url).hostname=='www.stats.gov.cn','Unknown source')


def page(key):
    return FOLDER/(key+'.html')


def download(filename,url):
    import requests
    validate(url)
    for i in range(3):
        try:
            response=requests.get(url,timeout=(12,30),allow_redirects=False)
            need(response.status_code==200,'Status '+str(response.status_code))
            html=response.content
            text=html.decode('utf8')
            need('社会消费品零售总额' in text and '乡村' in text and '餐饮收入' in text and
                 '绝对量' in text and '同比' in text and len(html)<2_000_000,'Not a retail table')
            if LOCK.is_file():
                import hashlib
                need(hashlib.sha256(html).hexdigest()==read(LOCK)[filename.stem]['digest'],'New version of page')
            write(filename,html,True)
            return
        except (requests.RequestException,ValueError,UnicodeError) as e:
            print(filename.stem,type(e).__name__,str(e)[:125],flush=True)
            if i<2:
                time.sleep((i+1)*2)


def check(action):
    sites=read(URLS)
    need(set(sites)=={f'{y}-{m}' for y in (2024,2025,2026) for m in range(3,13-(y==2026))}
         and len(set(sites.values()))==29,'Wrong monthly list')
    journal={}
    for k,url in sites.items():
        validate(url)
        dest=page(k)
        if action=='fetch' and not dest.is_file():
            download(dest,url)
            time.sleep(.65)
        if dest.is_file():
            journal[k]=dict(bytes=dest.stat().st_size,digest=sha(dest))
            if action=='fetch':
                print(k,journal[k]['bytes'],flush=True)
    need(len(journal)==len(sites),'Missing reports')
    if action=='fetch' and not LOCK.exists():
        return len(journal)
    make=action=='create'
    records=save(LOCK,journal,make)
    return stamp(FOLDER/'plan.json',dict(code=code('official.py'),index=sha(URLS),pages=records),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('fetch','create','verify'))
    print(check(p.parse_args().action))
