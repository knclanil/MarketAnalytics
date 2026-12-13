import unittest
from macro_imf.discovery import catalog, metadata, parse_csv
class DiscoveryTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(catalog(b'<Root><Dataflow agencyID="IMF.STA" id="CPI" version="1"><Name>Prices</Name></Dataflow></Root>')[0]['id'],'CPI')
    def test_metadata(self):
        self.assertEqual(metadata(b'<Root><Dimension id="COUNTRY" position="1"/></Root>')[0]['position'],'1')
    def test_csv(self):
        self.assertEqual(parse_csv(b'COUNTRY,TIME_PERIOD,OBS_VALUE,STATUS\nUSA,2025-01,,M\n')[0]['OBS_VALUE'],'')
    def test_bad_csv(self):
        with self.assertRaises(ValueError): parse_csv(b'error,message\n1,no')
