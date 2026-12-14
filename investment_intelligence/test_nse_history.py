import json, unittest
import pandas as pd
from .nse_history import candidates,merge_history
class RecoveryTest(unittest.TestCase):
    def test_fallback(self):
        meta=pd.DataFrame([dict(market='India',isin='INE009A01021',ticker='INFY',company_id='249')])
        f=dict(isin='INE009A01021',symbol='INFY',scope='CONSOLIDATED',dimensions='[]',taxonomy_verified=True,code='REVENUE',period='ANNUAL',unit='INR',statement='PNL',end='2026-03-31',value='123')
        wrap=lambda x:dict(payload=json.dumps(x))
        x=candidates([wrap(f),wrap(dict(f,scope='STANDALONE',value='999'))],meta)
        self.assertEqual(len(x),1)
        self.assertEqual(len(merge_history(x.iloc[:0],x)[1]),1)
        self.assertEqual(len(merge_history(x,x)[1]),0)
        self.assertTrue(candidates([wrap(f),wrap(dict(f,value='124'))],meta).empty)
