"""Refresh existing India dimension using the official total market universe."""
import json, sqlite3, tempfile, sys
from pathlib import Path
from .india_store import Warehouse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'india'))
from universe import fetch, URL
from fleet import seed
from database import DB

def update(db,members):
    before={r[0]:r[1:] for r in db.run('SELECT isin,id,symbol FROM dm_company')}
    seed(db,members,deactivate=False)
    after={r[0]:r[1:] for r in db.run('SELECT isin,id,symbol FROM dm_company')}
    if any(after[k][0]!=v[0] for k,v in before.items()):raise RuntimeError('Company identity changed')
    for symbol,(isin,industry,name) in members.items():
        if after[isin][1]!=symbol:raise RuntimeError('Symbol reconciliation failed')
    return dict(source=URL,source_count=len(members),before=len(before),after=len(after),added=len(after.keys()-before.keys()),renamed=sum(after[k][1]!=v[1] for k,v in before.items()))

def main():
    members=fetch(); w=Warehouse(); state=w.manifest()
    if not state:raise RuntimeError('Existing India migration required')
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'india.sqlite'
        with sqlite3.connect(path) as conn:w.restore(conn,state)
        db=DB(str(path)); report=update(db,members);db.local.close()
        with sqlite3.connect(path) as conn:new=w.publish(conn,state,next_phase=state.get('next_phase',0))
    report['generation']=new['generation'];report['status']='PUBLISHED'
    Path('reports/fleet/company_dimension.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
