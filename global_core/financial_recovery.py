"""Bounded live NSE recovery, taxonomy validation and evidence publication."""
import argparse, hashlib, json, time
from datetime import date
from pathlib import Path
from .annual_recovery import Warehouse,NSE,publish,metadata,ET
from .taxonomy_financial import registry,index,normalize

def main():
    p=argparse.ArgumentParser();p.add_argument('--isin',default='ALL');p.add_argument('--start-year',type=int,default=2022);p.add_argument('--seconds',type=int,default=2400);a=p.parse_args()
    w=Warehouse();state=w.manifest();out=Path('financial-recovery-output');out.mkdir(exist_ok=True)
    ids={r['symbol']:r['isin'] for r in w.client.list_rows(w.client.get_table(state['tables']['dm_company']['target'])) if r['active'] and (a.isin=='ALL' or r['isin']==a.isin)}
    if not ids:raise ValueError('No active matching ISIN')
    concepts=index(registry('taxonomy-source/archive.zip')); records={};report=[];client=NSE();deadline=time.monotonic()+a.seconds
    def process(raw,symbol,source):
        facts,issues=normalize(raw,symbol,ids[symbol],concepts);sha=hashlib.sha256(raw).hexdigest()
        for f in facts:
            if int(f['end'][:4])<a.start_year:continue
            payload=json.dumps(dict(f,symbol=symbol,isin=ids[symbol],sha=sha,source=source,taxonomy_verified=True),sort_keys=True);key=hashlib.sha256(payload.encode()).hexdigest();records[key]=dict(id=key,payload=payload)
        report.append(dict(symbol=symbol,source=source,facts=len(facts),issues=issues))
    for path in sorted(Path('recovery-fixtures').glob('*.xml')):
        raw=path.read_bytes();symbols=metadata(ET.fromstring(raw),'Symbol')
        if len(symbols)==1 and next(iter(symbols)) in ids:process(raw,next(iter(symbols)),str(path))
    # Prioritize companies with no substantive canonical revenue, then rotate daily for bounded progress.
    target=state['tables']; ref=lambda n:'`'+target[n]['target']+'`'
    sql=f"SELECT DISTINCT f.company_id FROM {ref('ft_financials')} f JOIN {ref('dm_metric')} m ON f.metric_id=m.id WHERE m.label='Total Revenue' AND SAFE_CAST(f.value_text AS BIGNUMERIC) IS NOT NULL"
    covered={r.company_id for r in w.client.query(sql,job_config=w.bq.QueryJobConfig(maximum_bytes_billed=2*1024**3)).result()}
    company_ids={r['symbol']:r['id'] for r in w.client.list_rows(w.client.get_table(target['dm_company']['target']))}
    symbols=sorted(ids,key=lambda s:(company_ids[s] in covered,hashlib.sha256((str(date.today())+s).encode()).hexdigest()))
    seen=set();attempted=[]
    for symbol in symbols:
        if client.blocked or time.monotonic()>=deadline:break
        attempted.append(symbol)
        for year in range(date.today().year,a.start_year-1,-1):
            if client.blocked or time.monotonic()>=deadline:break
            for route in ['corporates-financial-results']+(['integrated-filing-results'] if year>=2024 else []):
                if client.blocked or time.monotonic()>=deadline:break
                try:
                    for _,rows,_ in client.discover(symbol,year,route):
                        if client.blocked or time.monotonic()>=deadline:break
                        for row in rows:
                            if client.blocked or time.monotonic()>=deadline:break
                            if not isinstance(row,dict) or str(row.get('symbol','')).upper()!=symbol:continue
                            for url in {v for v in row.values() if isinstance(v,str) and v.startswith('https://') and v.lower().split('?')[0].endswith('.xml')}:
                                if url in seen or client.blocked or time.monotonic()>=deadline:continue
                                seen.add(url)
                                try:process(client.get(url),symbol,url)
                                except Exception as e:report.append(dict(symbol=symbol,source=url,error=str(e)))
                except Exception as e:report.append(dict(symbol=symbol,route=route,error=str(e)))
    (out/'report.json').write_text(json.dumps(dict(selected=len(ids),attempted=attempted,deferred=len(ids)-len(attempted),blocked=client.blocked,records=len(records),details=report),indent=2))
    (out/'facts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records.values()))
    publish(w,list(records.values()))
    if not records:raise RuntimeError('No taxonomy-verified evidence recovered')
if __name__=='__main__':main()
