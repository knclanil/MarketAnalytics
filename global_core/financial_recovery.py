"""Bounded live NSE recovery, taxonomy validation and evidence publication."""
import argparse, hashlib, json, time, os
from datetime import date
from pathlib import Path
from .annual_recovery import Warehouse,NSE,publish,metadata,ET
from .taxonomy_financial import registry,index,normalize
from .recovery_gaps import gaps
from google.api_core.exceptions import NotFound

def main():
    p=argparse.ArgumentParser();p.add_argument('--isin',default='ALL');p.add_argument('--start-year',type=int,default=2022);p.add_argument('--seconds',type=int,default=2400);a=p.parse_args()
    w=Warehouse();state=w.manifest();out=Path('financial-recovery-output');out.mkdir(exist_ok=True)
    ids={r['symbol']:r['isin'] for r in w.client.list_rows(w.client.get_table(state['tables']['dm_company']['target'])) if r['active'] and (a.isin=='ALL' or r['isin']==a.isin)}
    if not ids:raise ValueError('No active matching ISIN')
    concepts=index(registry('taxonomy-source/archive.zip')); records={};report=[];client=NSE();deadline=time.monotonic()+a.seconds
    cache=Path('financial-recovery-cache');cache.mkdir(exist_ok=True)
    def process(raw,symbol,source):
        facts,issues=normalize(raw,symbol,ids[symbol],concepts);sha=hashlib.sha256(raw).hexdigest()
        if source.startswith('https://'):
            (cache/(sha+'.xml')).write_bytes(raw)
            (cache/(sha+'.json')).write_text(json.dumps({'symbol':symbol,'source':source}))
        for f in facts:
            if int(f['end'][:4])<a.start_year:continue
            payload=json.dumps(dict(f,symbol=symbol,isin=ids[symbol],sha=sha,source=source,taxonomy_verified=True),sort_keys=True);key=hashlib.sha256(payload.encode()).hexdigest();records[key]=dict(id=key,payload=payload)
        report.append(dict(symbol=symbol,source=source,facts=len(facts),issues=issues))
    for path in sorted(Path('recovery-fixtures').glob('*.xml')):
        raw=path.read_bytes();symbols=metadata(ET.fromstring(raw),'Symbol')
        if len(symbols)==1 and next(iter(symbols)) in ids:process(raw,next(iter(symbols)),str(path))
    for path in sorted(cache.glob('*.json')):
        try:
            m=json.loads(path.read_text());raw=path.with_suffix('.xml').read_bytes()
            if m['symbol'] in ids and hashlib.sha256(raw).hexdigest()==path.stem:process(raw,m['symbol'],m['source'])
        except Exception as e:report.append(dict(source=str(path),error=str(e)))
    try:
        existing=list(w.client.list_rows(w.client.get_table(w.dataset+'.ind_annual_recovery_evidence')))
    except NotFound:
        existing=[]
    before=gaps(ids,existing,a.start_year)
    (out/'coverage-before.json').write_text(json.dumps(before))
    pending=gaps(ids,existing+list(records.values()),a.start_year)
    plan={}
    for g in pending:
        if g['status']!='AVAILABLE':plan.setdefault(g['symbol'],set()).add(int(g['end'][:4]))
    symbols=sorted(plan,key=lambda s:(s!='NESTLEIND',hashlib.sha256((str(date.today())+s).encode()).hexdigest()))
    seen={json.loads(r['payload']).get('source') for r in existing} | {r.get('source') for r in report if 'facts' in r};attempted=[]
    for symbol in symbols:
        if client.blocked or time.monotonic()>=deadline:break
        attempted.append(symbol)
        for year in sorted(plan[symbol] | {y+1 for y in plan[symbol] if y<date.today().year},reverse=True):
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
    try:
        persisted=list(w.client.list_rows(w.client.get_table(w.dataset+'.ind_annual_recovery_evidence')))
    except NotFound:
        persisted=[]
    after=gaps(ids,persisted,a.start_year)
    (out/'coverage-after.json').write_text(json.dumps(after))
    from collections import Counter
    key=lambda g:tuple(g[k] for k in ('isin','end','scope','code'))
    lookup={key(g):g['status'] for g in after}
    fixed=[dict(g,status=lookup.get(key(g),'MISSING')) for g in before]
    (out/'coverage-after-fixed.json').write_text(json.dumps(fixed))
    (out/'coverage-summary.json').write_text(json.dumps({'before':Counter(g['status'] for g in before),'after':Counter(g['status'] for g in fixed),'expanded_after':Counter(g['status'] for g in after),'baseline':'core annual NSE evidence only'},indent=2))
if __name__=='__main__':main()
