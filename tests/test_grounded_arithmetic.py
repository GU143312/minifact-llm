import copy
import unittest
from fractions import Fraction
from grounded_validation.arithmetic import verify,execute,audit_spans


def row(c,q,a):
    return {'text':c,'context':{},'evidence':[{'question':q,'answer':a}]}


class ArithmeticTests(unittest.TestCase):
    def test_independent_package_arithmetic_and_source_offsets(self):
        for packs,each in ((3,5),(12,7),(8,8)):
            for target in (packs*each,packs*each+1):
                r=row(f'Exactly {target} tablets were delivered to Alia centre.',
                      'What tablet delivery reached Alia centre?',
                      f'Exactly {packs} packets, each with exactly {each} tablets, were delivered; there were no other tablets.')
                out=verify(r)
                self.assertEqual(out['relation'],'supports' if target==packs*each else 'contradicts')
                self.assertTrue(audit_spans(r,out))
                operands=[s for s in out['spans'] if s['role']=='evidence.per']
                self.assertEqual(len(operands),1)
                self.assertEqual(operands[0]['quote'],str(each))
        # Repeated 8 uses the explicit matched occurrence, not str.find.
        self.assertGreater(operands[0]['start_idx'],r['evidence'][0]['answer'].index('8'))

    def test_strength_is_not_package_contents(self):
        r=row('Exactly 30 tablets were delivered to Alia centre.','What tablet delivery reached Alia centre?',
              'Exactly 5 packets of 6-milligram tablets were delivered; tablets per packet are not specified.')
        out=verify(r);self.assertEqual(out['relation'],'unresolved')
        self.assertIsNone(out['facts']['evidence']['contents_per_package'])

    def test_dimension_conversion_and_price_not_volume(self):
        c='Rilo depot received exactly 1.5 litres of oil.';q='What oil delivery arrived at Rilo depot?'
        for amount,expected in ((500,'supports'),(400,'contradicts')):
            out=verify(row(c,q,f'Rilo depot received three bottles containing exactly {amount} millilitres of oil each, and no other oil.'))
            self.assertEqual(out['relation'],expected)
        out=verify(row(c,q,'Rilo depot received three bottles of oil costing 500 credits each. Their volumes were not recorded.'))
        self.assertEqual(out['relation'],'unresolved')

    def test_no_silent_claim_qualifier_or_evidence_tail_loss(self):
        r=row('Exactly 15 tablets were delivered to Alia centre.','What tablet delivery reached Alia centre?',
              'Exactly 3 packets, each with exactly 5 tablets, were delivered; there were no other tablets.')
        for field in ('claim','answer','question','extra_QA'):
            x=copy.deepcopy(r)
            if field=='claim':x['text']=x['text'][:-1]+' before noon.'
            elif field=='answer':x['evidence'][0]['answer']+=' However, the record may be wrong.'
            elif field=='question':x['evidence'][0]['question']=x['evidence'][0]['question'].replace('Alia','Other')
            else:x['evidence'].append({'question':'What else?','answer':'No tablets arrived.'})
            out=verify(x);self.assertEqual(out['status'],'out_of_scope');self.assertIsNone(out['relation'])

    def test_exact_rational_percent_and_zero_baseline_review(self):
        c='The stock of Kima units increased by exactly 25 percent.'
        q='What was the Kima unit stock before and after the increase?'
        for before,after in ((12,15),(12,16),(0,0)):
            out=verify(row(c,q,f'The stock was exactly {before} Kima units before the increase and exactly {after} afterward.'))
            if before==0:self.assertEqual(out['status'],'needs_review');self.assertIsNone(out['relation'])
            else:self.assertEqual(out['relation']=='supports',Fraction(after-before,before)==Fraction(1,4))

    def test_time_scope_is_not_exchanged(self):
        c='More than 19 visitors entered the Tera museum in August 2045.'
        q='How many visitors entered the Tera museum in August?'
        for period,expected in (('August 2045','contradicts'),('August 2044','unresolved')):
            out=verify(row(c,q,f'Exactly 19 visitors entered in {period}.'))
            self.assertEqual(out['relation'],expected)

    def test_counterexample_dominates_unknown_and_equality_is_inclusive(self):
        c='In every winter trial with speed at least 5, vibration was at most 2.'
        q='What is the complete record of the winter trials, as speed/vibration pairs?'
        for pairs,expected in (('4/9, 5/2 and 6/1','supports'),('4/9, 5/unknown and 6/3','contradicts'),('4/9, 5/unknown and 6/1','unresolved')):
            r=row(c,q,'There were exactly three trials: '+pairs+'.')
            out=verify(r);self.assertEqual(out['relation'],expected);self.assertTrue(audit_spans(r,out))
        out=verify(row(c,q,'There were exactly three trials: 4/9, 5/2 and 6/1. An additional trial was 7/8.'))
        self.assertEqual(out['status'],'out_of_scope')


if __name__=='__main__':unittest.main()
