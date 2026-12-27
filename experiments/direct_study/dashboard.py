"""No remote assets. Render only values already present in the anonymous export."""
import csv
import json

from direct_study.common import REPORT, ROOT, read, require, sha


def encode(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace(
        '<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')


def render(winner, panels, rows):
    template = (ROOT/'direct_study/dashboard.html').read_text(encoding='utf8')
    require(template.count('__PAYLOAD__')==1,'Missing data slot')
    return template.replace('__PAYLOAD__',encode(dict(winner=winner,panels=panels,rows=rows)))


def build(folder=REPORT):
    from direct_study.replay import public_replay
    public_replay(folder)
    data = read(folder/'results.json')
    with (folder/'pairs.csv').open(encoding='utf-8-sig') as f:
        rows = [[r['panel'],r['case'][:10],r['truth'],r['D'],r['candidate'],
                 *(int(r[k+'_delta']) for k in ('correct','strict','missed','fp'))] for r in csv.DictReader(f)]
    require(len(rows)==len({r[1] for r in rows})==960, 'Ambiguous public handle')
    raw = render(data['winner'],data['panels'],rows).encode('utf8')
    path = folder/'review.html'
    if not path.exists():
        with path.open('xb') as f:
            f.write(raw)
    require(path.read_bytes()==raw,'Different dashboard or data')
    print(sha(path))


if __name__=='__main__':
    build()
