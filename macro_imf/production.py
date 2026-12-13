"""Bounded, version-aware SDMX ingestion. Raw responses retained in run artifacts."""
import argparse, csv, hashlib, json, os, re, io
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
import xml.etree.ElementTree as ET
from .discovery import Pilot, catalog, local, name
XML='application/vnd.sdmx.structure+xml;version=3.0.0'
CSV='application/vnd.sdmx.data+csv;version=2.0.0'
def digest(x): return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def now(): return datetime.now(timezone.utc).isoformat()
def structure(raw, flow):
    root=ET.fromstring(raw); ds=[x for x in root.iter() if local(x.tag)=='DataStructure' and x.get('id')]
    flows=[x for x in root.iter() if local(x.tag)=='Dataflow' and x.get('id')==flow['id'] and x.get('version')==flow['version']]
    refs=[(x.text or '') for f in flows for x in f if local(x.tag)=='Structure']
    if refs and len(ds)>1:
        ds=[x for x in ds if any(x.get('urn')==r or r.endswith(':'+x.get('id')+'('+x.get('version','')+')') for r in refs)]
    if len(ds)!=1: raise ValueError('Ambiguous or missing data structure')
    dims=[x for x in ds[0].iter() if local(x.tag)=='Dimension' and x.get('id')]
    dims.sort(key=lambda x:int(x.get('position','0')))
    keys=[x.get('id') for x in dims]
    if not keys: raise ValueError('No series dimensions')
    records=[]
    for parent in root.iter():
        if local(parent.tag) not in ('Codelist','ConceptScheme','DataStructure'): continue
        for x in parent.iter():
            if local(x.tag) not in ('Code','Concept','Dimension','TimeDimension','Attribute','Measure','MetadataAttributeUsage'): continue
            records.append(dict(parent=parent.get('urn') or parent.get('id'),kind=local(x.tag),id=x.get('id') or x.get('urn'),label=name(x),xml=ET.tostring(x,encoding='unicode')))
    return keys,records

def normalize(raw, flow, dims, retrieved):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not set(dims+['TIME_PERIOD','OBS_VALUE','STRUCTURE_ID']).issubset(reader.fieldnames or []): raise ValueError('Missing required CSV columns')
    out={}
    for r in reader:
        if None in r or any(r.get(k) is None for k in reader.fieldnames): raise ValueError('Malformed CSV row')
        if r['STRUCTURE_ID']!=f"{flow['agency']}:{flow['id']}({flow['version']})": raise ValueError('Unexpected structure version')
        if not r['TIME_PERIOD'] or any(not r[k] for k in dims): raise ValueError('Missing series identity')
        value=r['OBS_VALUE'] or None
        if value is not None:
            try:
                if not Decimal(value).is_finite(): raise ValueError('Nonfinite value')
            except InvalidOperation: raise ValueError('Invalid numeric observation')
        series={k:r[k] for k in dims}; sid=digest([flow,series]); oid=digest([sid,r['TIME_PERIOD']]); revision=digest([oid,r]); row=dict(id=revision,observation_id=oid,series_id=sid,agency=flow['agency'],dataset=flow['id'],version=flow['version'],period=r['TIME_PERIOD'],value=value,country=series.get('COUNTRY'),frequency=series.get('FREQUENCY'),dimensions=series,source=r,retrieved=retrieved)
        if oid in out and out[oid]['id']!=revision: raise ValueError('Conflicting observations in response')
        out[oid]=row
    if not out: raise ValueError('Empty observations')
    return list(out.values())

class Store:
    def __init__(self):
        from google.cloud import bigquery as b
        self.b=b
        self.client=b.Client(project=os.environ['GCP_PROJECT_ID'],location=os.environ.get('BIGQUERY_LOCATION') or 'US')
        dataset=os.environ.get('BIGQUERY_DATASET') or 'fundamental_us'
        if not re.fullmatch(r'[A-Za-z0-9_]+',dataset): raise ValueError('Invalid existing dataset ID')
        self.prefix=self.client.project+'.'+dataset
        self.client.get_dataset(self.prefix)
        schema=[b.SchemaField('id','STRING',mode='REQUIRED'),b.SchemaField('payload','STRING'),b.SchemaField('retrieved','TIMESTAMP')]
        for table in ('agencies','dataflows','data_structures','metadata','series','observations','dataset_coverage','collection_checkpoint','ingestion_log'):
            self.client.create_table(b.Table(self.prefix+'.imf_'+table,schema=schema),exists_ok=True)
        self.publish_views()
    def publish_views(self):
        source=self.prefix+'.imf_observations'
        views={
            'imf_v_observations': f"SELECT id AS revision_id, JSON_VALUE(payload,'$.observation_id') AS observation_id, JSON_VALUE(payload,'$.series_id') AS series_id, JSON_VALUE(payload,'$.agency') AS agency, JSON_VALUE(payload,'$.dataset') AS dataset, JSON_VALUE(payload,'$.version') AS version, JSON_VALUE(payload,'$.country') AS country, JSON_VALUE(payload,'$.frequency') AS frequency, JSON_VALUE(payload,'$.period') AS period, SAFE_CAST(JSON_VALUE(payload,'$.value') AS BIGNUMERIC) AS value, JSON_VALUE(payload,'$.value') AS raw_value, JSON_QUERY(payload,'$.dimensions') AS dimensions, JSON_QUERY(payload,'$.source') AS source, retrieved FROM `{source}`",
            'imf_v_latest_observations': f"SELECT * FROM `{self.prefix}.imf_v_observations` QUALIFY ROW_NUMBER() OVER(PARTITION BY observation_id ORDER BY retrieved DESC, revision_id DESC)=1",
            'imf_v_dataflows': f"SELECT JSON_VALUE(payload,'$.agency') AS agency, JSON_VALUE(payload,'$.flow_id') AS dataset, JSON_VALUE(payload,'$.version') AS version, payload, retrieved FROM `{self.prefix}.imf_dataflows`",
            'imf_v_coverage': f"SELECT JSON_VALUE(payload,'$.flow') AS flow, SAFE_CAST(JSON_VALUE(payload,'$.observations') AS INT64) AS observations, SAFE_CAST(JSON_VALUE(payload,'$.series') AS INT64) AS series, JSON_VALUE(payload,'$.first') AS first_period, JSON_VALUE(payload,'$.last') AS last_period, JSON_VALUE(payload,'$.status') AS status, retrieved FROM `{self.prefix}.imf_dataset_coverage`"
        }
        for name,query in views.items():
            self.client.query(f'CREATE OR REPLACE VIEW `{self.prefix}.{name}` AS {query}').result()
    def put(self, table, rows):
        if not rows:return
        b=self.b; target=self.prefix+'.imf_'+table
        schema=[b.SchemaField('id','STRING',mode='REQUIRED'),b.SchemaField('payload','STRING'),b.SchemaField('retrieved','TIMESTAMP')]
        self.client.create_table(b.Table(target,schema=schema),exists_ok=True)
        import uuid
        stage=target+'_stage_'+uuid.uuid4().hex
        try:
            data=[dict(id=r['id'],payload=json.dumps(r,ensure_ascii=False),retrieved=r.get('retrieved',now())) for r in {r['id']:r for r in rows}.values()]
            self.client.load_table_from_json(data,stage,job_config=b.LoadJobConfig(schema=schema)).result()
            self.client.query(f'MERGE `{target}` T USING `{stage}` S ON T.id=S.id WHEN NOT MATCHED THEN INSERT (id,payload,retrieved) VALUES(S.id,S.payload,S.retrieved)',job_config=b.QueryJobConfig(maximum_bytes_billed=2*1024**3)).result()
        finally:self.client.delete_table(stage,not_found_ok=True)
    def reconcile(self, table, ids):
        """Verify each expected identity exists exactly once, in bounded batches."""
        if table not in ('observations','series','metadata'): raise ValueError('Unsupported reconciliation table')
        ids=sorted(set(ids))
        for offset in range(0,len(ids),5000):
            batch=ids[offset:offset+5000]
            config=self.b.QueryJobConfig(maximum_bytes_billed=2*1024**3,query_parameters=[self.b.ArrayQueryParameter('ids','STRING',batch)])
            rows=self.client.query(f'SELECT id, COUNT(*) AS n FROM `{self.prefix}.imf_{table}` WHERE id IN UNNEST(@ids) GROUP BY id',job_config=config).result()
            if {r.id:r.n for r in rows}!={i:1 for i in batch}: raise RuntimeError('BigQuery identity reconciliation failed')
    def done(self):
        from google.api_core.exceptions import NotFound
        try:return {r.id for r in self.client.query(f'SELECT id FROM `{self.prefix}.imf_collection_checkpoint`',job_config=self.b.QueryJobConfig(maximum_bytes_billed=2*1024**3)).result()}
        except NotFound:return set()

def run(args):
    p=Pilot(args.out); store=Store() if args.cloud else None; errors=[]; coverage=[]; timestamp=now(); completed=store.done() if store else set()
    def emit(table,rows):
        if store:store.put(table,rows)
        with (p.out/(table+'.jsonl')).open('a',encoding='utf8') as f:
            for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    try:
        flows=catalog(p.fetch('/structure/dataflow/*/*/*',XML,'all_dataflows.xml'))
        if not flows:raise ValueError('Empty catalogue')
        emit('dataflows',[dict(f,id=digest(f),flow_id=f['id']) for f in flows]); emit('agencies',[dict(id=a) for a in sorted({f['agency'] for f in flows})]);
        selected=[f for f in flows if not args.dataset or f['id'] in args.dataset]
        if not selected:raise ValueError('No matching datasets')
        # Stable ordering, metadata and data tasks have independent checkpoints.
        tasks=0
        for f in sorted(selected,key=lambda f:(f['agency'],f['id'],f['version'])):
            key=digest(f); ref='/'.join(f[k] for k in ('agency','id','version')); task=digest([key,args.mode,args.start,args.end]);
            if args.mode!='refresh' and task in completed:continue
            if tasks>=args.limit:break
            tasks+=1
            try:
                dims,meta=structure(p.fetch('/structure/dataflow/'+ref+'?references=all',XML,key+'.xml'),f)
                emit('metadata',[dict(m,id=digest([key,m]),flow=ref) for m in meta]); emit('data_structures',[dict(id=key,flow=ref,dimensions=dims)])
                if args.mode!='catalogue':
                    from urllib.parse import urlencode
                    params={k:v for k,v in [('startPeriod',args.start),('endPeriod',args.end)] if v}
                    if args.mode=='refresh':params['lastNObservations']=str(args.recent)
                    raw=p.fetch('/data/dataflow/'+ref+'/' + '.'.join('*' for _ in dims)+'?'+urlencode(params),CSV,key+'.csv')
                    rows=normalize(raw,f,dims,timestamp); emit('observations',rows); emit('series',[dict(id=r['series_id'],flow=ref,dimensions=r['dimensions']) for r in {r['series_id']:r for r in rows}.values()]); coverage.append(dict(id=digest([task,timestamp]),flow=ref,observations=len(rows),series=len({r['series_id'] for r in rows}),first=min(r['period'] for r in rows),last=max(r['period'] for r in rows),scope=params,status='retrieved; not completeness proof'))
                emit('collection_checkpoint',[dict(id=task,flow=ref,mode=args.mode,retrieved=timestamp)])
            except Exception as e:errors.append(dict(flow=ref,error=str(e)))
        emit('dataset_coverage',coverage)
    except Exception as e:errors.append(dict(stage='pipeline',error=str(e)))
    finally:
        report=dict(retrieved=timestamp,errors=errors,requests=p.log,coverage=coverage); (p.out/'validation.json').write_text(json.dumps(report,indent=2))
        if store:store.put('ingestion_log',[dict(id=digest(report),**report)])
    return not errors
if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--mode',choices=['catalogue','backfill','refresh'],default='catalogue'); a.add_argument('--dataset',action='append'); a.add_argument('--start'); a.add_argument('--end'); a.add_argument('--limit',type=int,default=10); a.add_argument('--recent',type=int,default=24); a.add_argument('--out',default='imf-production'); a.add_argument('--cloud',action='store_true'); args=a.parse_args(); raise SystemExit(0 if run(args) else 1)
