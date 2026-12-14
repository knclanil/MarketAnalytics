"""Targeted NSE annual evidence recovery; never mixes reporting scopes in live ratios."""
import csv, hashlib, json, sys, time
from pathlib import Path
from datetime import datetime, timezone
from .india_store import Warehouse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'india'))
from nse_extractor import NSE, scope
from .xbrl_recovery import extract, metadata, ET
FINANCIAL={'AXISBANK','BAJAJFINSV','HDFCBANK','ICICIBANK','KOTAKBANK','SBIN'}

def targets(path):
    with open(path,newline='') as f:
        return {r['ticker']: sorted(k for k,v in r.items() if k.startswith('20') and not v.strip()) for r in csv.DictReader(f) if r['market']=='India'}

def select_facts(raw,row,isin,ends):
    return extract(raw,row.get('symbol',''),isin,ends,scope(row.get('consolidated') or row.get('consolidation') or row.get('resultType')))

def replay(folder,plan,identities):
    records=[]; report=[]
    for path in sorted(folder.glob('*.xml')):
        raw=path.read_bytes(); sha=hashlib.sha256(raw).hexdigest()
        try:
            symbols=metadata(ET.fromstring(raw),'Symbol'); symbol=next(iter(symbols)) if len(symbols)==1 else ''
            if symbol not in plan or symbol not in identities:
                report.append({'sha':sha,'symbol':symbol,'issues':{'unmatched_dimension':1},'facts':0});continue
            facts,issues=extract(raw,symbol,identities[symbol],plan[symbol]);report.append({'sha':sha,'symbol':symbol,'issues':issues,'facts':len(facts)})
            for fact in facts:
                payload=json.dumps(dict(fact,symbol=symbol,sha=sha,source='NSE archived workflow document'),sort_keys=True)
                records.append({'id':hashlib.sha256(payload.encode()).hexdigest(),'payload':payload})
        except Exception as e:report.append({'sha':sha,'error':str(e),'facts':0})
    return list({r['id']:r for r in records}.values()),report

def recover(client, plan, identities, out, seconds=2400):
    deadline=time.monotonic()+seconds; records=[]; report=[]; out.mkdir(parents=True,exist_ok=True)
    for symbol,ends in plan.items():
        if not ends:continue
        entry={'symbol':symbol,'periods':ends,'gross_margin_applicability':'REVIEW_FINANCIAL' if symbol in FINANCIAL else 'REVIEW','documents':0,'errors':[],'facts':0}
        report.append(entry)
        if symbol not in identities:entry['errors'].append('Missing canonical identity');continue
        if client.blocked or time.monotonic()>=deadline:entry['errors'].append('Deferred: source restriction or time budget');continue
        seen=set()
        for year in sorted({int(e[:4])+offset for e in ends for offset in (0,1)}):
            if client.blocked or time.monotonic()>=deadline:break
            for route in ['corporates-financial-results']+(['integrated-filing-results'] if year>=2024 else []):
                if client.blocked or time.monotonic()>=deadline:break
                try:
                    for raw,rows,params in client.discover(symbol,year,route):
                        if client.blocked or time.monotonic()>=deadline:break
                        if params.get('period') not in (None,'Annual'):continue
                        for row in rows:
                            if client.blocked or time.monotonic()>=deadline:break
                            if not isinstance(row,dict) or str(row.get('symbol','')).upper()!=symbol:continue
                            for url in sorted({v for v in row.values() if isinstance(v,str) and v.startswith('https://') and v.lower().split('?')[0].endswith('.xml')}):
                                if client.blocked or time.monotonic()>=deadline:break
                                if url in seen:continue
                                seen.add(url)
                                try:
                                    doc=client.get(url); sha=hashlib.sha256(doc).hexdigest(); (out/(sha+'.xml')).write_bytes(doc);entry['documents']+=1
                                    facts,issues=select_facts(doc,row,identities[symbol],ends)
                                    for fact in facts:
                                        payload=dict(fact,symbol=symbol,url=url,sha=sha,route=route,filing_metadata=row)
                                        encoded=json.dumps(payload,sort_keys=True,default=str)
                                        records.append({'id':hashlib.sha256(encoded.encode()).hexdigest(),'payload':encoded});entry['facts']+=1
                                    if issues:entry['errors'].append(f'{sha}: {len(issues)} parse issues')
                                except Exception as e:entry['errors'].append(type(e).__name__+': '+str(e))
                except Exception as e:entry['errors'].append(type(e).__name__+': '+str(e))
    return list({r['id']:r for r in records}.values()),report

def publish(w,records):
    if not records:return 0
    import uuid
    w.guard(); b=w.bq; target=w.dataset+'.ind_annual_recovery_evidence'; stage=target+'_'+uuid.uuid4().hex
    schema=[b.SchemaField('id','STRING'),b.SchemaField('payload','STRING')]
    w.client.create_table(b.Table(target,schema=schema),exists_ok=True)
    try:
        w.client.load_table_from_json(records,stage,job_config=b.LoadJobConfig(schema=schema,write_disposition='WRITE_EMPTY')).result()
        w.client.query(f'MERGE `{target}` T USING `{stage}` S ON T.id=S.id WHEN NOT MATCHED THEN INSERT(id,payload) VALUES(S.id,S.payload)',job_config=b.QueryJobConfig(maximum_bytes_billed=2*1024**3)).result()
        rows=list(w.client.query(f'SELECT S.id, COUNT(T.id) n FROM `{stage}` S LEFT JOIN `{target}` T ON S.id=T.id GROUP BY S.id',job_config=b.QueryJobConfig(maximum_bytes_billed=2*1024**3)).result())
        if len(rows)!=len(records) or any(r.n!=1 for r in rows):raise RuntimeError('Evidence reconciliation failed')
    finally:w.client.delete_table(stage,not_found_ok=True)
    return len(records)

def coverage_metrics(records,plan):
    from collections import defaultdict
    from decimal import Decimal
    groups=defaultdict(lambda:defaultdict(set))
    for r in records:
        f=json.loads(r['payload']);groups[(f['symbol'],f['end'])][f['code']].add(Decimal(f['value']))
    result=[]
    for symbol,ends in plan.items():
        for end in ends:
            g=groups[(symbol,end)]; conflicts=sorted(k for k,v in g.items() if len(v)>1)
            def get(k):return next(iter(g[k])) if len(g[k])==1 else None
            rev,gp,cogs=get('REVENUE'),get('GROSS_PROFIT'),get('COGS'); margin=None
            if gp is None and cogs is not None and rev is not None:gp=rev-cogs
            if symbol not in FINANCIAL and not conflicts and rev is not None and rev>0 and gp is not None:margin=str(100*gp/rev)
            a,l,e=get('ASSETS'),get('LIABILITIES'),get('EQUITY')
            result.append(dict(symbol=symbol,end=end,codes=sorted(k for k,v in g.items() if v),conflicts=conflicts,gross_margin_candidate=margin,balance_sheet_residual=str(a-l-e) if None not in (a,l,e) else None,status='REVIEW_REQUIRED'))
    return result

def main():
    out=ROOT/'annual-recovery';out.mkdir(exist_ok=True)
    w=Warehouse();state=w.manifest()
    if not state:raise RuntimeError('Existing India migration required')
    company=state['tables']['dm_company']['target']; identities={r['symbol']:r['isin'] for r in w.client.list_rows(w.client.get_table(company))}
    plan=targets(ROOT/'config/annual-recovery-targets.csv');client=NSE()
    archive=ROOT/'recovery-fixtures'
    records,report=replay(archive,plan,identities) if archive.exists() else recover(client,plan,identities,out)
    (out/'report.json').write_text(json.dumps({'targets':report,'unique_facts':len(records),'source_blocked':client.blocked,'status':'STAGED_UNVERIFIED'},indent=2))
    (out/'diagnostics.json').write_text(json.dumps(client.diagnostics,indent=2))
    (out/'facts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records))
    (out/'coverage.json').write_text(json.dumps(coverage_metrics(records,plan),indent=2));count=publish(w,records);(out/'publication.json').write_text(json.dumps({'reconciled_evidence':count,'dashboard_updated':False}))
    if not count:raise RuntimeError('No eligible annual evidence recovered; inspect report')
if __name__=='__main__':main()
