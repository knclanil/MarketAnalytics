import unittest
import pandas as pd
from frontend.macro_outlook import trend, ranking, regime_grid
from macro_imf.weo import collect, ECONOMIES, changes
class Visuals(unittest.TestCase):
    def setUp(self):
        self.rows,_,_=collect([2025,2026,2027],lambda code:{'values':{code:{'USA':{'2025':0,'2027':-2}}}})
        self.df=pd.DataFrame(self.rows); self.df['Economy']=self.df.economy.map(ECONOMIES)
    def test_gap(self):
        fig=trend(self.df,'NGDP_RPCH'); trace=next(t for t in fig.data if t.name=='United States'); self.assertFalse(trace.connectgaps); self.assertTrue(pd.isna(trace.y[1]))
    def test_rank(self):
        fig=ranking(self.df,'NGDP_RPCH',2025); self.assertEqual(list(fig.data[0].x),[0]); self.assertEqual(list(fig.data[0].y),['United States'])
    def test_regime_missing(self):
        fig=regime_grid(changes(self.rows),['USA'],[2026,2027]); self.assertEqual(list(fig.data[0].z[0]),[0,0]); fig.to_json()
