import unittest

class WEOImportTest(unittest.TestCase):
    def test_dashboard_import_contract(self):
        from macro_imf.weo import INDICATORS, ECONOMIES, collect, changes, fetch, country_catalogue, top_economies
        from frontend.macro_outlook import render
        self.assertTrue(INDICATORS and ECONOMIES)
        for fn in (collect, changes, fetch, country_catalogue, top_economies, render):
            self.assertTrue(callable(fn))
