import unittest,tempfile
from pathlib import Path
from .company_dimension import update, DB
from unittest.mock import patch
import universe
class TestDimension(unittest.TestCase):
    def test_source(self):
        with patch.object(universe,'fetch_source',return_value={}) as f:
            universe.fetch();self.assertIn('ind_niftytotalmarket_list.csv',f.call_args.args[0])
    def test_preserve_ids(self):
        with tempfile.TemporaryDirectory() as t:
            db=DB(str(Path(t)/'test.sqlite'));db.init()
            update(db,{'OLD':('INE000000001','A','Old'),'KEEP':('INE000000002','B','Keep')})
            cid=db.run("SELECT id FROM dm_company WHERE symbol='OLD'")[0][0]
            r=update(db,{'NEW':('INE000000001','C','New'),'ADD':('INE000000003','D','Add')})
            self.assertEqual(db.run("SELECT id FROM dm_company WHERE symbol='NEW'"),[(cid,)])
            self.assertEqual(db.run('SELECT ticker FROM dm_ticker WHERE company_id=?',(cid,)),[('NEW.NS',)])
            self.assertEqual(r['after'],3);self.assertEqual(r['renamed'],1)
            db.local.close()
