"""Incremental public-feed metadata archive; no generated forecasts or performance claims."""
import hashlib,json,re,os,calendar
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
from html import unescape
import requests

def clean(s):
    return ' '.join(unescape(re.sub(r'<[^>]*>', ' ', str(s or ''))).split())

def parse(raw,source,now):
    import feedparser
    f=feedparser.parse(raw)
    if not f.version: raise ValueError('Not an RSS/Atom feed')
    rows=[]
    for e in f.entries:
        link=e.get('link',''); title=clean(e.get('title'))
        if urlsplit(link).scheme not in ('http','https') or not title: continue
        date=e.get('published_parsed')
        published=datetime.fromtimestamp(calendar.timegm(date),timezone.utc).isoformat() if date else None
        key=hashlib.sha256((source['id']+'\n'+link).encode()).hexdigest()
        row=dict(id=key,source_id=source['id'],institution=source['institution'],region=source['region'],type=source['type'],title=title,url=link,author=clean(e.get('author')),published=published,description=clean(e.get('summary'))[:500],first_seen=now,last_seen=now)
        row['version']=hashlib.sha256(json.dumps([title,row['description'],published,row['author']],ensure_ascii=False).encode()).hexdigest()
        rows.append(row)
    return rows

def merge(old,new):
    result={(r['id'],r['version']):r for r in old}
    for r in new:
        k=(r['id'],r['version']); r=dict(r)
        if k in result:r['first_seen']=result[k]['first_seen']
        result[k]=r
    return list(result.values())

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    path=out/'research.json'; old=json.loads(path.read_text()) if path.exists() else {'publications':[],'health':[]}
    now=datetime.now(timezone.utc).isoformat(); rows=[]; health=[]
    for s in json.loads(Path(__file__).with_name('sources.json').read_text()):
        try:
            r=requests.get(s['url'],timeout=25,headers={'User-Agent':'MarketAnalytics research feed reader/1.0'});r.raise_for_status()
            found=parse(r.content,s,now);rows.extend(found)
            health.append(dict(**s,status='OK' if found else 'EMPTY',count=len(found),checked=now))
        except Exception as e:health.append(dict(**s,status='FAILED',count=0,checked=now,error=type(e).__name__))
    archive=merge(old['publications'],rows)
    snapshot=dict(schema=1,updated=now,publications=archive,health=health)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(snapshot,ensure_ascii=False));tmp.replace(path)
    if os.getenv('RESEARCH_BIGQUERY')=='1':
        from google.cloud import bigquery
        c=bigquery.Client(project=os.environ['GCP_PROJECT_ID'],location=os.getenv('BIGQUERY_LOCATION') or None)
        table=f"{c.project}.{os.environ['BIGQUERY_DATASET']}.economic_research_versions"
        if archive:c.load_table_from_json(archive,table,job_config=bigquery.LoadJobConfig(autodetect=True,write_disposition='WRITE_TRUNCATE')).result()
    if not any(h['status']=='OK' for h in health):raise RuntimeError('No source returned publications; previous archive retained')

if __name__=='__main__':run(os.getenv('RESEARCH_OUTPUT','research-output'))
