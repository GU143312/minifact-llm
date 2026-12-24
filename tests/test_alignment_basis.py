"""Report the second, post-outcome reading separately from the original records."""
from unittest import TestCase
from alignment_study import basis
from alignment_study.shared import T, F, U


def item(truth, relation, prediction, reason='scope'):
    return dict(truth=truth, relation=relation, reason=reason,
                main={m:prediction for m in basis.METHODS})


class BasisTests(TestCase):
    def test_cannot_use_missing_or_duplicate_paragraph(self):
        packet = ['A claim', 'A source', 'A second source']
        for refs in ([0], [1,1], [3], [], [-1]):
            with self.assertRaises(ValueError):
                basis.validate('S',refs,'Visible reasons in this packet',packet)
        basis.validate('P',[2,1],'One key condition is missing',packet)

    def test_cannot_substitute_reason(self):
        with self.assertRaises(ValueError):
            basis.validate('unsupported',[1],'Detailed reasoning', ['Claim','One passage'])
        with self.assertRaises(ValueError):
            basis.validate('R',[1],'?', ['Claim','One passage'])

    def test_prediction_agreement_is_not_support(self):
        data = [item(T,U,T), item(T,T,F,'evidence'), item(T,F,T,'conflict'),
                item(F,basis.AMBIG,T,'unclear'), item(F,U,U), item(F,F,F,'conflict')]
        view = basis.describe(data)
        self.assertEqual(view['all']['adequate'],2)
        self.assertEqual(view['all']['opposite'],1)
        self.assertEqual(view['all']['gaps'], {'scope':2})
        self.assertEqual(view['optimistic'],3)
        self.assertEqual(view['more_for_accuracy'],2)
        self.assertEqual(view['more_for_detection'],1)
        result = view['methods']['D']
        self.assertEqual(result['t_to_t']['adequate'],0)
        self.assertEqual(result['t_to_f']['adequate'],1)
        self.assertEqual(result['f_to_t']['n'],1)
        self.assertEqual(result['f_missed']['n'],2)
        self.assertEqual(result['unresolved']['n'],1)

    def test_weak_claim_cannot_stand_in_for_an_evidence_basis(self):
        def example(reason, direction, packet):
            return dict(reason=reason,relation=direction,vote=T),dict(relation=packet)
        data = [example('assertion',T,U),example('grounded',T,U),example('grounded',T,T),
                example('scope','partial',T),example('grounded',F,F),example('conflict','mixed',basis.AMBIG)]
        self.assertEqual(basis.delta(data),dict(n=6,both=1,only_full=1,only_excerpt=1,
                                                  neither=3,basis_agreement=4))

    def test_incomplete_packet_audit_rejected(self):
        with self.assertRaises(ValueError):
            basis.report([], [], [])
