import unittest,json
from decimal import Decimal
from .nse_resolution import resolve
from global_core.recovery_gaps import gaps
from datetime import date

class ResolutionTests(unittest.TestCase):
    def test_unverified(self):
        self.assertEqual(resolve([dict(value='1',sha='a'),dict(value='2',sha='b')])[0],None)
    def test_explicit_revision(self):
        self.assertEqual(resolve([dict(value='1',sha='a'),dict(value='2',sha='b',revision_verified=True,verified_supersedes=['a'])]),(Decimal(2),'VERIFIED_REVISION'))
    def test_duration(self):
        self.assertEqual(resolve([dict(value='1',start='2023-01-01'),dict(value='1',start='2023-04-01')])[1],'REPORTING_DURATION_MISMATCH')
    def test_nestle_grid(self):
        rows=gaps({'NESTLEIND':'INE239A01024'},[],2022,date(2025,1,1))
        self.assertEqual({r['end'] for r in rows},{'2022-12-31','2024-03-31'})
