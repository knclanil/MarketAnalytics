import unittest
from macro_imf.weo import top_economies,collect
class Top20(unittest.TestCase):
    def test_rank(self):
        countries={str(i):str(i) for i in range(25)}; countries['WEOWORLD']='World'
        payload={'values':{'NGDPD':{k:{'2026':1000 if k=='WEOWORLD' else int(k)+1} for k in countries}}}
        self.assertEqual(top_economies(payload,countries,2026),[str(i) for i in range(24,4,-1)])
        self.assertEqual(top_economies(payload,countries,2027),[])
    def test_expanded_collection(self):
        rows,errors,_=collect([2026],lambda c:{'values':{c:{'BRA':{'2026':0}}}},['BRA','CAN'])
        self.assertEqual(len(rows),10); self.assertFalse(errors); self.assertEqual(rows[0]['value'],0)
