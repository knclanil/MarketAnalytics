"""Incremental public-feed metadata archive; no generated forecasts or performance claims."""
import hashlib,json,re,os,calendar
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit, urljoin, urldefrag
from concurrent.futures import ThreadPoolExecutor
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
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

def parse_html(raw,source,now):
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(raw,'html.parser'); rows=[]; seen=set()
    for a in soup.select('a[href]'):
        if a.find_parent(['nav','footer','header']): continue
        link=urldefrag(urljoin(source['url'],a['href']))[0]
        title=clean(a.get_text(' ',strip=True) or a.get('title'))
        if urlsplit(link).scheme not in ('http','https') or link==source['url'] or link in seen: continue
        if not re.search(source['pattern'],link,re.I) or len(title)<12: continue
        if title.casefold() in ('read more','download pdf','view all reports','latest research'): continue
        seen.add(link)
        key=hashlib.sha256((source['id']+'\n'+link).encode()).hexdigest()
        row=dict(id=key,source_id=source['id'],institution=source['institution'],region=source['region'],type=source['type'],title=title,url=link,author='',published=None,description='',first_seen=now,last_seen=now)
        row['version']=hashlib.sha256(json.dumps([title,'',None,''],ensure_ascii=False).encode()).hexdigest()
        rows.append(row)
    return rows

def collect_source(s,now):
    try:
        with requests.Session() as session:
            session.mount('https://',HTTPAdapter(max_retries=Retry(total=2,backoff_factor=1,status_forcelist=[429,500,502,503,504],respect_retry_after_header=False)))
            r=session.get(s['url'],timeout=(10,25),headers={'User-Agent':'MarketAnalytics research reader/1.1'});r.raise_for_status()
            found=(parse_html if s.get('method')=='html' else parse)(r.content,s,now)
            return found,dict(**s,status='OK' if found else 'EMPTY',count=len(found),checked=now,http_status=r.status_code)
    except Exception as e:
        response=getattr(e,'response',None)
        return [],dict(**s,status='FAILED',count=0,checked=now,error=type(e).__name__,detail=str(e)[:300],http_status=response.status_code if response is not None else None)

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
    sources=json.loads(Path(__file__).with_name('sources.json').read_text())
    # RBI is attempted first; other independent sources run concurrently.
    priority=[s for s in sources if s.get('priority')==0]
    rest=[s for s in sources if s.get('priority')!=0]
    for s in priority:
        found,h=collect_source(s,now);rows.extend(found);health.append(h)
    with ThreadPoolExecutor(max_workers=5) as pool:
        for found,h in pool.map(lambda s:collect_source(s,now),rest):
            rows.extend(found);health.append(h)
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
