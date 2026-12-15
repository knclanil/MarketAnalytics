import unittest
import pandas as pd
from .fundamental_scores import calculate
class Scores(unittest.TestCase):
    def test_missing_issuance(self):
        h=pd.DataFrame([dict(market='USA',company_id='1',frequency='annual',period_end=f'{y}-12-31',assets=100,revenue=100,income=10,ocf=12,gross=50,long_debt=10,current_assets=20,current_liabilities=10) for y in range(2020,2024)])
        ids=pd.DataFrame([dict(market='USA',company_id='1',industry='Software')]);x=calculate(h,ids)
        self.assertTrue(x.piotroski.isna().all());self.assertEqual(x.iloc[-1].piotroski_inputs,8);self.assertTrue(x.combined_score.isna().all());self.assertEqual(x.iloc[-1].gross_profitability,.5)
