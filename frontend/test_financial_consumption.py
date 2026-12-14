import unittest
import pandas as pd
from frontend.financial_consumption import normalize,select,display
class SharedTests(unittest.TestCase):
 def setUp(self):
  self.raw=pd.DataFrame([dict(company_id='249',isin='INE009A01021',source='Canonical database',scope='UNKNOWN',currency='USD',frequency='annual',period_end='2026-03-31',statement='PNL',metric='Total Revenue',unit='USD',value=20158000000)])
 def test_same_observation(self):
  x=normalize(self.raw);u=x[['market','company_id','isin']];self.assertEqual(display(select(x,u),'Millions').value.iloc[0],20158)
 def test_wrong_identity(self):
  x=normalize(self.raw);self.assertTrue(select(x,x[['market','company_id','isin']].assign(company_id='250')).empty)
 def test_conflict(self):
  self.assertTrue(normalize(pd.concat([self.raw,self.raw.assign(value=1)])).empty)
 def test_currency_isolation(self):
  x=normalize(pd.concat([self.raw,self.raw.assign(currency='INR',unit='INR')]));self.assertEqual(len(x),2)
