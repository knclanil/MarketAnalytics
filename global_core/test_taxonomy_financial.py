import unittest
from .taxonomy_financial import reconcile,index,PT
class Tests(unittest.TestCase):
    def test_period_registry(self):
        self.assertEqual(index({'concepts':[{'namespace':'n','name':'x',PT:'instant'}]})['{n}x'],{'instant'})
    def test_scope_and_period_separation(self):
        base=dict(symbol='A',scope='CONSOLIDATED',start='2025-04-01',end='2026-03-31',period='ANNUAL')
        rows=[dict(base,code='REVENUE',value='100'),dict(base,code='GROSS_PROFIT',value='40'),dict(base,scope='STANDALONE',code='REVENUE',value='80')]
        r=reconcile(rows);self.assertEqual(len(r),2);self.assertEqual(r[0]['ratio_candidates']['gross_margin_pct'],'40')
    def test_conflict(self):
        base=dict(symbol='A',scope='CONSOLIDATED',start='',end='2026-03-31',period='INSTANT')
        self.assertEqual(reconcile([dict(base,code='ASSETS',value=v) for v in ['1','2']])[0]['conflicts'],['ASSETS'])
