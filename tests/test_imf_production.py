import unittest
from pathlib import Path
from macro_imf.production import *
F=Path(__file__).parent/'fixtures/imf'
class Production(unittest.TestCase):
    def setUp(self):
        self.flow=next(f for f in catalog((F/'dataflows.xml').read_bytes()) if f['id']=='CPI' and f['version']=='5.0.0'); self.dims,self.meta=structure((F/'cpi_structure.xml').read_bytes(),self.flow); self.raw=(F/'cpi_raw.csv').read_bytes()
    def test_catalogue(self):self.assertEqual(len(catalog((F/'dataflows.xml').read_bytes())),322)
    def test_dimensions(self):self.assertEqual(self.dims,['COUNTRY','INDEX_TYPE','COICOP_1999','TYPE_OF_TRANSFORMATION','FREQUENCY']);self.assertGreater(len(self.meta),6000)
    def test_observations(self):
        rows=normalize(self.raw,self.flow,self.dims,now());self.assertEqual(len(rows),24);self.assertEqual(len({r['series_id'] for r in rows}),2)
    def test_idempotence(self):self.assertEqual([r['id'] for r in normalize(self.raw,self.flow,self.dims,'a')],[r['id'] for r in normalize(self.raw,self.flow,self.dims,'b')])
    def test_revision(self):self.assertNotEqual(normalize(self.raw,self.flow,self.dims,'a')[0]['id'],normalize(self.raw.replace(b',165.4,',b',165.5,'),self.flow,self.dims,'b')[0]['id'])
    def test_wrong_version(self):
        with self.assertRaises(ValueError):normalize(self.raw,dict(self.flow,version='0'),self.dims,now())
    def test_duplicate(self):self.assertEqual(len(normalize(self.raw+b'\n'+self.raw.splitlines()[1]+b'\n',self.flow,self.dims,now())),24)
