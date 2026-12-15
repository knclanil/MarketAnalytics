import unittest,json
from .annual_recovery import ROOT,ET,metadata
from .xbrl_recovery import extract
from investment_intelligence.nse_evidence import active_records
class ContextTests(unittest.TestCase):
    def test_real_filing(self):
        raw=(ROOT/'recovery-fixtures/23829d8d7135208083c4568f063bc52c386fe4cd7b5683dd503f36808c8d9c28.xml').read_bytes()
        root=ET.fromstring(raw);isin='INE467B01029'
        facts,_=extract(raw,'TCS',isin,{'2023-03-31'},all_periods=True)
        expenses={f['context_ref']:f for f in facts if f['code']=='TOTAL_EXPENSES'}
        self.assertEqual(expenses['FourD']['period'],'ANNUAL')
        self.assertEqual(expenses['OneD']['period'],'QUARTERLY')
        self.assertEqual(expenses['FourD']['context_start'],'2023-01-01')
    def test_legacy_preserved_but_inactive(self):
        f=dict(sha='a',isin='i',context_ref='c',tag='t',scope='STANDALONE',unit='INR',value='1',end='2023-03-31',taxonomy_verified=True)
        rows=[dict(payload=json.dumps(x)) for x in [f,dict(f,period_evidence='DECLARED_REPORTING_PERIOD'),dict(f,sha='b')]]
        self.assertEqual(active_records(rows),rows[1:])
