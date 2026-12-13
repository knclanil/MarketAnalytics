import unittest, sys, types, os
from unittest.mock import MagicMock, patch
from macro_imf.production import Store
class ExistingDataset(unittest.TestCase):
    def test_no_dataset_creation(self):
        b=MagicMock(); c=b.Client.return_value; c.project='test-project'
        google=types.ModuleType('google'); cloud=types.ModuleType('google.cloud'); cloud.bigquery=b
        api_core=types.ModuleType('google.api_core'); exceptions=types.ModuleType('google.api_core.exceptions')
        exceptions.NotFound=type('NotFound',(Exception,),{})
        google.cloud=cloud; google.api_core=api_core; api_core.exceptions=exceptions
        with patch.dict(sys.modules,{'google':google,'google.cloud':cloud,'google.api_core':api_core,'google.api_core.exceptions':exceptions}), patch.dict(os.environ,{'GCP_PROJECT_ID':'test-project','BIGQUERY_DATASET':'fundamental_us'}):
            s=Store(); c.get_dataset.assert_called_once_with('test-project.fundamental_us'); c.create_dataset.assert_not_called(); self.assertEqual(c.create_table.call_count,9); self.assertEqual(c.query.call_count,4)
            s.put('agencies',[{'id':'IMF'}]); self.assertIn('fundamental_us.imf_agencies',c.query.call_args.args[0]); s.done(); self.assertIn('fundamental_us.imf_collection_checkpoint',c.query.call_args.args[0])
            c.query.return_value.result.return_value=[types.SimpleNamespace(id='completed-task')]
            self.assertEqual(s.done(), {'completed-task'})
            c.query.side_effect=exceptions.NotFound('missing checkpoint')
            self.assertEqual(s.done(), set())
            c.query.side_effect=PermissionError('denied')
            with self.assertRaises(PermissionError): s.done()
