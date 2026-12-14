import unittest
from .annual_recovery import targets,select_facts,ROOT
class RecoveryTests(unittest.TestCase):
    def test_targets(self):
        p=targets(ROOT/'config/annual-recovery-targets.csv')
        self.assertEqual(len(p),20);self.assertEqual(sum(map(len,p.values())),52)
        self.assertEqual(len(p['INFY']),5);self.assertEqual(p['TCS'],['2022-03-31'])
    def test_scope_identity_period(self):
        raw=b'''<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:t="urn:test"><context id="c"><entity><identifier scheme="isin">INE123</identifier></entity><period><startDate>2021-04-01</startDate><endDate>2022-03-31</endDate></period></context><unit id="u"><measure>INR</measure></unit><t:RevenueFromOperations contextRef="c" unitRef="u">123</t:RevenueFromOperations></xbrl>'''
        self.assertEqual(len(select_facts(raw,{'consolidated':'Consolidated'},'INE123',['2022-03-31'])[0]),1)
        for row,isin,ends in [({'consolidated':'Standalone'},'INE123',['2022-03-31']),({'consolidated':'Consolidated'},'WRONG',['2022-03-31']),({'consolidated':'Consolidated'},'INE123',['2023-03-31'])]:
            self.assertEqual(select_facts(raw,row,isin,ends)[0],[])
