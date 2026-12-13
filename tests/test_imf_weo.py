import unittest
from macro_imf.weo import collect, normalize, changes
class WEO(unittest.TestCase):
    def test_missing_and_zero(self):
        rows=normalize({'values':{'NGDP_RPCH':{'USA':{'2025':0}}}},'NGDP_RPCH',[2025])
        self.assertEqual(len(rows),7)
        self.assertEqual(next(r['value'] for r in rows if r['economy']=='USA'),0)
        self.assertIsNone(rows[0]['value'])
    def test_failure(self):
        def fail(code): raise OSError('offline')
        rows,errors,_=collect([2025,2026,2027],fail)
        self.assertEqual(len(rows),105); self.assertEqual(len(errors),5)
        self.assertTrue(all(r['value'] is None for r in rows))
    def test_regime(self):
        def loader(code): return {'values':{code:{'USA':{'2025':2,'2026':3 if code=='NGDP_RPCH' else 1}}}}
        rows,_,_=collect([2025,2026],loader)
        self.assertEqual(next(r['regime'] for r in changes(rows) if r['economy']=='USA' and r['year']==2026),'Goldilocks')
    def test_nonfinite(self):
        with self.assertRaises(ValueError): normalize({'values':{'NGDP_RPCH':{'USA':{'2025':'NaN'}}}},'NGDP_RPCH',[2025])
    def test_wiki(self):
        from frontend.wiki import full_wiki
        self.assertIn('IMF World Economic Outlook',full_wiki())
