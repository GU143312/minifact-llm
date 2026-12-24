"""Score the unchanged preservation predictions with the two files passed in the correct order.

The registered release() in preserve.py called summary(kept, original). The first table is
required to contain the original paired predictions, not the three-field preservation result.
Keep the original source, protocol, predictions and scoring function exactly as registered.
"""
from argparse import ArgumentParser

from direct_study.boundary import bind,stamp
from direct_study.common import read,require,sha
from evidence_study import preserve,supplement
from evidence_study.annual_trial import same


def replay_public(create=False):
    paired,kept=read(supplement.CASES),read(preserve.CASES)
    require(all('outputs' in r for r in paired) and all('raw_missing' in r for r in kept),
            'Expected paired predictions first, protection flags second')
    return same(preserve.METRICS,preserve.summary(paired,kept),create)


def release(create=False):
    predictions=preserve.run()
    require(sha(supplement.CASES)==read(supplement.DIR/'score.lock.json')['cases'] and
            sha(preserve.CASES)==read(preserve.DIR/'preserve.predicted.json')['predictions'],
            'Changed prediction file')
    return stamp(preserve.DIR/'preserve.score.json',dict(predictions=predictions,
        prior=sha(supplement.CASES),correction='Restore argument order of summary(rows,added)',
        caller=bind(['evidence_study/preserve_report.py']),metrics=replay_public(create)),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=['release','verify','public'])
    mode=cli.parse_args().mode
    print(replay_public() if mode=='public' else release(mode=='release'))
