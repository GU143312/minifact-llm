"""Two readings are not independent samples. Validate joins without distributing review text."""
from copy import deepcopy
import unittest

from direct_study.common import F, T, U
from evidence_study.paired_reading import CUES, combine, flag, group, response, sensitivity, summary
from evidence_study.supplement_score import OPTIONS


def toy():
    data,base,other = [],[],[]
    for i in range(700):
        cid = f'{i:018x}'
        y = T if i<200 else F
        available = 29<=i<287
        b = F if i<79 or y==F else T
        a = T if i in (29,30,220) else U if i==31 else b
        info = dict(case=cid,publisher=f'{i%5:016x}',panel='main' if i<400 else 'extra',truth=y)
        base.append(dict(**info,results={k:b for k in 'DCPMLAVGB'},deferred_nli_pairs=0))
        other.append(dict(**info,n=int(available),unique=True,spans=dict(N=int(available),U=0,Y=0),
                          outputs={m:{k:b if k=='raw' else a for k in OPTIONS} for m in 'DC'},
                          deferred={k:0 for k in OPTIONS}))
        if i<400:
            data.append(dict(case=cid,before='S' if i in (0,34,35) else 'I',point='G',
                        after=('S' if i in (29,30,35) else 'I') if available else None,
                        new_point='N' if available else None,cites_new=i in (29,34),possible_cue=i==31,
                        language_flag=i>=398))
    return data,base,other


class PairReading(unittest.TestCase):
    def test_status_and_absent(self):
        values = combine(*toy())
        self.assertEqual(flag(values[0],'S'),'retained')
        self.assertEqual(values[0]['after'],None)
        self.assertEqual(flag(values[29],'S'),'gained')
        self.assertEqual(flag(values[34],'S'),'lost')
        self.assertEqual(flag(values[36],'R'),'not_supported')
        self.assertEqual(group(values)['transitions']['S']['S'],2)

    def test_group_and_citation(self):
        res = summary(*toy())
        self.assertEqual((res['unique'],res['repeated'],res['human']),(400,258,0))
        focus = res['responses']['C']['T']['F']
        self.assertEqual((focus['total'],focus['no_new'],focus['affected']['n']),(79,29,50))
        self.assertEqual(focus['changes']['gained']['T'],2)
        self.assertEqual(focus['changes']['gained']['cites_new']['T'],1)
        self.assertEqual(focus['changes']['not_supported']['U'],1)
        self.assertEqual(sum(r['n'] for r in focus['changes'].values()),50)
        self.assertEqual(focus['changes']['lost']['n'],1)
        self.assertEqual(focus['changes']['retained']['n'],1)
        self.assertEqual(res['responses']['D']['F']['F']['affected']['T'],1)
        self.assertEqual(res['sensitivity']['language_flag']['n'],398)
        self.assertEqual(res['sensitivity']['possible_cue']['n'],399)
        self.assertEqual(res['sensitivity']['possible_cue']['supplemented']['C']['strict'],1)

    def test_no_public_free_text_or_unpaired_rating(self):
        data,base,other = toy()
        for change in (dict(cites_new=True),dict(new_point='U'),dict(before=''),dict(after='R'),
                       dict(case=data[1]['case']),dict(possible_cue=1),dict(reason='private')):
            bad = deepcopy(data)
            bad[0].update(**change)
            with self.assertRaises(ValueError):
                combine(bad,base,other)

    def test_one_record_cannot_disappear(self):
        data,base,other = toy()
        with self.assertRaises(ValueError):
            combine(data[:-1],base,other)
        with self.assertRaises(ValueError):
            combine(data,base,other[1:])

    def test_possible_cues(self):
        for text in ('Wrongly reported costs', 'No, 19 percent', 'A misperception in 2013'):
            self.assertIsNotNone(CUES.search(text))
        self.assertIsNone(CUES.search('There were no, or very few, reports in 2012.'))


if __name__=='__main__':
    unittest.main()
