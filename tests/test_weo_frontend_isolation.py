import subprocess
import sys
import unittest
from pathlib import Path

class FrontendIsolation(unittest.TestCase):
    def test_import_with_stale_macro_package(self):
        root = Path(__file__).resolve().parents[1]
        script = '''import sys, types
stale = types.ModuleType('macro_imf.weo')
sys.modules['macro_imf.weo'] = stale
from frontend.macro_outlook import render, top_economies
assert callable(render)
assert top_economies({'values': {'NGDPD': {'USA': {'2026': 10}}}}, {'USA': 'United States'}, 2026) == ['USA']
'''
        subprocess.run([sys.executable, '-c', script], cwd=root, check=True)
