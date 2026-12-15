import unittest,json
from .annual_recovery import targets,select_facts,ROOT,replay
class RecoveryTests(unittest.TestCase):
 def test_targets(self):
  self.assertEqual(sum(map(len,targets(ROOT/'config/annual-recovery-targets.csv').values())),52)
 def test_identity_scope(self):
  raw=b'''<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:t="urn:test"><context id="c"><entity><identifier scheme="NSESymbol">ABC</identifier></entity><period><startDate>2021-04-01</startDate><endDate>2022-03-31</endDate></period></context><unit id="u"><measure>INR</measure></unit><t:RevenueFromOperations contextRef="c" unitRef="u">123</t:RevenueFromOperations><t:RevenueFromOperations contextRef="missing" unitRef="u">456</t:RevenueFromOperations></xbrl>'''
  row={'symbol':'ABC','consolidated':'Consolidated'};f,i=select_facts(raw,row,'INE123',['2022-03-31']);self.assertEqual(len(f),1);self.assertEqual(i['unresolved_context'],1)
  self.assertFalse(select_facts(raw,dict(row,symbol='BAD'),'INE123',['2022-03-31'])[0]);self.assertFalse(select_facts(raw,dict(row,consolidated='Standalone'),'INE123',['2022-03-31'])[0])
 def test_archive(self):
  from .annual_recovery import metadata,ET
  ids={};conflicts=set();plan=targets(ROOT/'config/annual-recovery-targets.csv')
  for p in (ROOT/'recovery-fixtures').glob('*.xml'):
   r=ET.parse(p).getroot();s=metadata(r,'Symbol');i=metadata(r,'ISIN')
   if len(s)==len(i)==1:
    k=next(iter(s));v=next(iter(i));
    if k in ids and ids[k]!=v:conflicts.add(k)
    ids[k]=v
  for k in conflicts:ids.pop(k,None)
  ids.update({k:'' for k in plan if k not in ids and k not in conflicts})
  records,report=replay(ROOT/'recovery-fixtures',plan,ids);self.assertEqual(len(report),211);self.assertEqual(len(records),773);self.assertEqual(len({r['id'] for r in records}),773)
  for r in records:
   f=json.loads(r['payload']);self.assertEqual(f['scope'],'CONSOLIDATED');self.assertIn(f['end'],plan[f['symbol']]);self.assertIn(f['period'],('ANNUAL','INSTANT'))
  other=[json.loads(r['payload']) for r in records if json.loads(r['payload'])['code']=='OTHER_BANK_BALANCES']
  self.assertEqual(len(other),12)
  self.assertEqual({(f['symbol'],f['end']) for f in other}, {(symbol,f'{year}-03-31') for symbol in ('INFY','HCLTECH','BAJAJFINSV') for year in range(2023,2027)})
  self.assertEqual(len(records)-len(other),761)
  for f in other:
   self.assertEqual(f['tag'].split('}')[-1],'BankBalanceOtherThanCashAndCashEquivalents')
   self.assertEqual((f['statement'],f['period'],f['unit']),('BS','INSTANT','INR'))
   root=ET.parse(ROOT/'recovery-fixtures'/(f['sha']+'.xml')).getroot()
   self.assertTrue(any(e.tag==f['tag'] and e.get('contextRef')==f['context_ref'] and e.text==f['raw_value'] for e in root))
