import unittest

from direct_study.common import T,F,U
from qa_study.fallback import measure,middle


class FallbackTest(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual([middle(v) for v in [-.05,-.049,.2,.201]],[False,True,True,False])

    def test_only_middle_can_change(self):
        data = [dict(truth=T,D=F,C=.3,W=-.5),dict(truth=F,D=T,C=-.05,W=.8),
                dict(truth=T,D=U,C=.2,W=.3),dict(truth=F,D=F,C=0.,W=0.)]
        x = measure(data)
        self.assertEqual((x['routed'],x['still_direct'],x['changed']),(2,1,1))
        self.assertEqual((x['C']['correct'],x['trial']['correct']),(3,4))
        self.assertTrue(x['improved'])

    def test_hidden_new_risk_blocks_advancement(self):
        data = [dict(truth=F,D=T,C=.1,W=-.2),dict(truth=F,D=F,C=.1,W=.3),
                dict(truth=T,D=U,C=.2,W=.9)]
        x = measure(data)
        self.assertEqual(x['changes']['strict'],dict(added=1,removed=1))
        self.assertEqual(x['C']['correct']+1,x['trial']['correct'])
        self.assertFalse(x['improved'])
