import unittest, tempfile, zipfile, io
from pathlib import Path
from global_core.taxonomy_registry import registry,audit
class RegistryTests(unittest.TestCase):
    def test_namespace_and_context(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); inner=io.BytesIO()
            with zipfile.ZipFile(inner,'w') as z:z.writestr('a.xsd','<schema xmlns="http://www.w3.org/2001/XMLSchema" targetNamespace="urn:test"><element name="Revenue" type="decimal"/></schema>')
            with zipfile.ZipFile(p/'a.zip','w') as z:z.writestr('package.zip',inner.getvalue())
            r=registry(p/'a.zip');self.assertEqual(len(r['concepts']),1)
            (p/'f.xml').write_text('<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:t="urn:test"><context id="c"/><t:Revenue contextRef="c" unitRef="u">1</t:Revenue><t:Revenue contextRef="missing" unitRef="u">2</t:Revenue></xbrl>')
            a=audit(p,r)[0]['counts'];self.assertEqual(a['known_concept'],2);self.assertEqual(a['invalid_context'],1)
if __name__=='__main__':unittest.main()
