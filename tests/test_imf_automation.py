import unittest
from unittest.mock import MagicMock
from types import SimpleNamespace
from macro_imf.production import Store
from macro_imf.analytics import growth,ratio,regime,concentration,forecast_errors
class Automation(unittest.TestCase):
    def test_reconciliation(self):
        s=Store.__new__(Store); s.b=MagicMock(); s.client=MagicMock(); s.prefix='project.fundamental_us'
        s.client.query.return_value.result.return_value=[SimpleNamespace(id='a',n=1)]
        s.reconcile('observations',['a','a'])
        with self.assertRaises(RuntimeError):s.reconcile('observations',['b'])
    def test_growth(self):
        self.assertAlmostEqual(growth(110,100),10); self.assertIsNone(growth(1,0)); self.assertIsNone(growth(None,100))
    def test_ratio(self):self.assertEqual(ratio(-5,100),-5)
    def test_regime(self):
        self.assertEqual(regime(1,-1),'Goldilocks'); self.assertEqual(regime(-1,1),'Stagflation'); self.assertIsNone(regime(None,1))
    def test_concentration(self):self.assertEqual(concentration([50,50]),.5)
    def test_forecast(self):self.assertEqual(forecast_errors([(3,1),(1,3)]),dict(n=2,bias=0,mae=2,rmse=2))
