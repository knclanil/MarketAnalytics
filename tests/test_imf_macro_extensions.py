import unittest
from frontend.macro_metrics import *
from frontend.macro_extensions import load_extra
class MacroTests(unittest.TestCase):
    def test_debt(self):self.assertAlmostEqual(debt_stabilizer(100,5,3),200/103)
    def test_reserves(self):self.assertEqual(reserve_months(60,120),6)
    def test_concentration(self):self.assertEqual(concentration([50,50]),.5)
    def test_drawdown(self):self.assertEqual(drawdowns([100,None,80,120]),[0,None,-20,0])
    def test_missing(self):self.assertIsNone(ratio(1,0));self.assertIsNone(concentration([None,1]))
    def test_loader(self):
        rows,errors=load_extra(['LUR'],[2026],['USA'],lambda c,e:{'values':{c:{'USA':{'2026':0}}}})
        self.assertEqual(rows[0]['value'],0);self.assertFalse(errors)
