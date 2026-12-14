import unittest
import pandas as pd
from frontend.company_financial_history import prepare,table
class HistoryTests(unittest.TestCase):
 def setUp(self):
  self.raw=pd.DataFrame(dict(market=['India','India','USA'],company_id=['1']*3,frequency=['annual']*3,period_end=['2024-03-31','2025-03-31','2025-03-31'],revenue=[1e7,2e7,9e7],eps=[2,3,9]))
 def test_values(self):
  h=prepare(self.raw,'1','annual');v=table(h,'Income statement');self.assertEqual(v.loc['Total revenue','2025-03-31'],2);self.assertEqual(v.loc['Diluted earnings per share','2025-03-31'],3);self.assertTrue(v.loc['Gross profit'].isna().all())
 def test_growth(self):
  v=table(prepare(self.raw,'1','annual'),'Income statement',mode='Year-over-year growth (%)');self.assertEqual(v.loc['Total revenue','2025-03-31'],100)
 def test_conflict(self):
  with self.assertRaises(ValueError):prepare(pd.concat([self.raw,self.raw.iloc[[0]].assign(revenue=4)]),'1','annual')
