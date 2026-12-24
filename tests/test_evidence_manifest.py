"""No access to original news or weights required."""
from copy import deepcopy
import unittest

from direct_study.common import read
from evidence_study import bundle,inspection,run_record
from evidence_study.base import PUBLIC


class EvidenceReleaseTests(unittest.TestCase):
    def test_public_readers(self):
        self.assertEqual(sum(bundle.examples()['counts'].values()),45)
        self.assertEqual(inspection.build('verify'),read(bundle.MANIFEST)['summary']['dashboard'])

    def test_delivery(self):
        self.assertEqual(bundle.inventory(),read(bundle.MANIFEST)['files'])
        proof=run_record.run('public')
        self.assertEqual(proof['inputs'],14133)
        self.assertEqual(proof,read(bundle.MANIFEST)['summary']['runs'])

    def test_order_guard(self):
        rows=read(PUBLIC/'runs.json')
        for section,start,end in (('series','prediction','score'),('news','start','sealed')):
            changed=deepcopy(rows)
            group=changed['stages'][section]
            group[start]['utc']=group[end]['utc']
            with self.assertRaises(ValueError):
                run_record.check(changed)
        stale=deepcopy(rows)
        stale['stages']['caution']['start']['utc']=stale['stages']['revisions']['start']['utc']
        with self.assertRaises(ValueError):
            run_record.check(stale)
        rows['notes']['more_read']['utc']=rows['stages']['supplement']['score']['utc']
        with self.assertRaises(ValueError):
            run_record.check(rows)

    def test_cross_checks(self):
        outcomes=read(PUBLIC/'channel_metrics.json')
        self.assertEqual(outcomes['history']['rejected']['S']['direct'],18)
        self.assertEqual(outcomes['news']['rejected']['all']['n'],79)
        ratings=read(PUBLIC/'basis_metrics.json')
        self.assertEqual(ratings['all']['raw']['basis']['aligned'],31)
        self.assertEqual(ratings['all']['raw']['methods']['C']['correct_by_basis']['aligned'],29)
        self.assertEqual(ratings['all']['full']['basis']['aligned'],67)
        self.assertEqual(ratings['by_label']['F']['raw']['basis']['aligned'],9)


if __name__=='__main__':
    unittest.main()
