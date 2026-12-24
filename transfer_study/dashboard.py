"""A self-contained viewer. Numeric scores and names cannot trigger any network requests."""
from direct_study.common import ROOT,read,require,sha
from direct_study.dashboard import encode
from transfer_study.base import REPORT
from transfer_study.release import replay,write_once


def render(ledger,scores):
    fields = 'case panel truth event medium kind D C S'.split()
    data = dict(scores={k:scores[k] for k in ('time','risk','reversal','absence','resources','by_change')},
                rows=[{k:r[k] for k in fields} for r in ledger])
    body = (ROOT/'transfer_study/dashboard.html').read_text(encoding='utf8')
    require(body.count('__PAYLOAD__')==1,'Template issue')
    return body.replace('__PAYLOAD__',encode(data)).encode('utf8')


if __name__=='__main__':
    replay()
    page = render(read(REPORT/'decisions.json'),read(REPORT/'results.json')['scores'])
    target = REPORT/'review.html'
    write_once(target,page)
    print(sha(target))
