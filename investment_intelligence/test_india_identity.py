import unittest
import pandas as pd
from investment_intelligence.india_identity import resolve_history,attach_isin
from frontend.company_financial_history import prepare
class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.meta=pd.DataFrame([dict(market='India',company_id='7',isin='INE009A01021',ticker='INFY')])
        self.raw=self.meta.assign(frequency='annual',period_end='2025-03-31',revenue=100)
    def test_roundtrip(self):
        raw,ids=resolve_history(self.raw,self.meta)
        self.assertEqual(raw.company_id.iloc[0],'INE009A01021')
        hist=attach_isin(raw,ids)
        self.assertEqual(hist.company_id.iloc[0],'7')
        self.assertEqual(prepare(hist,'999','annual',isin='INE009A01021').revenue.iloc[0],100)
    def test_conflict(self):
        with self.assertRaises(ValueError):resolve_history(self.raw.assign(isin='INE009A01022'),self.meta)
    def test_duplicate(self):
        with self.assertRaises(ValueError):resolve_history(self.raw,pd.concat([self.meta,self.meta]))
    def test_legacy(self):
        with self.assertRaises(ValueError):prepare(self.raw.drop(columns='isin'),'7','annual',isin='INE009A01021')
