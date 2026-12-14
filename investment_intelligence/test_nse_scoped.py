import json, unittest
from pathlib import Path
import pandas as pd
from .nse_scoped import build
from .validate_nse import validate

class ScopedTests(unittest.TestCase):
    def setUp(self):
        self.meta=pd.DataFrame([dict(market='India',isin='INE009A01021',company_id='249')])
    def fact(self,**kw):
        f=dict(isin='INE009A01021',symbol='OLD',scope='CONSOLIDATED',dimensions='[]',taxonomy_verified=True,code='REVENUE',period='ANNUAL',unit='INR',statement='PNL',start='2024-04-01',end='2025-03-31',value='123')
        return dict(payload=json.dumps(dict(f,**kw)))
    def test_scope_and_metric(self):
        x,c=build([self.fact(),self.fact(code='NET_PROFIT',value='20'),self.fact(scope='STANDALONE',value='99')],self.meta)
        validate(x,'INE009A01021');self.assertEqual(len(x),2)
        r=x[x.scope=='CONSOLIDATED'].iloc[0];self.assertEqual(r.total_profit,20);self.assertEqual(r.revenue,123)
    def test_conflict(self):
        x,c=build([self.fact(),self.fact(value='124'),self.fact(code='NET_PROFIT',value='20')],self.meta)
        self.assertTrue(x.revenue.isna().all());self.assertEqual(len(c),1)
        with self.assertRaises(ValueError):validate(x,'INE009A01021')
    def test_duration(self):
        x,_=build([self.fact(period='QUARTERLY'),self.fact(code='CFO',statement='CF',period='QUARTERLY',start='2025-01-01')],self.meta)
        self.assertEqual(len(x),1);self.assertTrue(x.revenue.isna().all());self.assertEqual(x.iloc[0].ocf,123)
