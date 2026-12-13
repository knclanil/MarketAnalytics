import csv, json, hashlib, time, re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

BASE = 'https://api.imf.org/external/sdmx/3.0'

def local(tag): return tag.rsplit('}', 1)[-1]
def name(node):
    names = [x for x in node if local(x.tag)=='Name']
    return next((x.text for x in names if x.get('{http://www.w3.org/XML/1998/namespace}lang')=='en'), names[0].text if names else '')
def catalog(raw):
    return [dict(agency=x.get('agencyID'), id=x.get('id'), version=x.get('version'), name=name(x)) for x in ET.fromstring(raw).iter() if local(x.tag)=='Dataflow' and x.get('id')]
def metadata(raw):
    root=ET.fromstring(raw)
    return [dict(kind=local(x.tag), **{k:v for k,v in x.attrib.items()}, label=name(x)) for x in root.iter() if local(x.tag) in {'DataStructure','Dimension','TimeDimension','Attribute','Codelist','Code','Concept','ConceptScheme'} and x.get('id')]
def parse_csv(raw):
    import io
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not reader.fieldnames or not {'TIME_PERIOD','OBS_VALUE'}.issubset(reader.fieldnames): raise ValueError('Unexpected observation schema')
    rows=list(reader)
    if not rows: raise ValueError('No observations')
    return rows

class Pilot:
    def __init__(self, out):
        self.out=Path(out); self.out.mkdir(parents=True,exist_ok=True); self.log=[]
    def fetch(self, path, accept, filename):
        url=BASE+path
        for attempt in range(3):
            try:
                with urlopen(Request(url,headers={'Accept':accept,'User-Agent':'MarketAnalytics IMF discovery/1.0'}),timeout=45) as response:
                    raw=response.read(50_000_001)
                    if len(raw)>50_000_000: raise ValueError('Response exceeds 50 MB pilot limit')
                (self.out/filename).write_bytes(raw)
                self.log.append(dict(url=url,file=filename,sha256=hashlib.sha256(raw).hexdigest(),status='downloaded',bytes=len(raw)))
                return raw
            except (HTTPError, URLError, TimeoutError) as exc:
                if attempt==2 or isinstance(exc,HTTPError) and exc.code not in (429,500,502,503,504):
                    self.log.append(dict(url=url,status='failed',error=str(exc))); raise
                time.sleep(5*(attempt+1))
    def write(self, filename, rows):
        keys=sorted({k for r in rows for k in r})
        with (self.out/filename).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(rows)
    def run(self):
        xml='application/vnd.sdmx.structure+xml;version=3.0.0'
        errors=[]; counts={}
        def stage(label, fn):
            try: fn()
            except Exception as exc: errors.append({'stage':label,'error':str(exc)})
        def flows():
            rows=catalog(self.fetch('/structure/dataflow/IMF.STA/*/*',xml,'dataflows.xml'))
            if not rows: raise ValueError('Empty catalogue')
            self.write('datasets.csv',rows); counts['datasets']=len(rows)
        def structure():
            rows=metadata(self.fetch('/structure/dataflow/IMF.STA/CPI/*?references=all',xml,'cpi_structure.xml'))
            if not rows: raise ValueError('Empty metadata')
            self.write('cpi_metadata.csv',rows); counts['metadata_elements']=len(rows)
        def observations():
            rows=parse_csv(self.fetch('/data/dataflow/IMF.STA/CPI/+/USA+CAN.CPI._T.IX.M?lastNObservations=12','application/vnd.sdmx.data+csv;version=2.0.0','cpi_raw.csv'))
            self.write('cpi_observations.csv',rows); counts['observations']=len(rows)
        for label,fn in [('catalogue',flows),('CPI structure',structure),('CPI observations',observations)]: stage(label,fn)
        (self.out/'validation.json').write_text(json.dumps(dict(timestamp=datetime.now(timezone.utc).isoformat(),counts=counts,requests=self.log,errors=errors),indent=2))
        return not errors
if __name__=='__main__':
    raise SystemExit(0 if Pilot('imf-discovery').run() else 1)
