"""DataMapper annual outlook. Latest snapshot only; no inferred release dates."""
import json, math
from urllib.request import urlopen, Request
from datetime import datetime, timezone

INDICATORS = {'NGDP_RPCH':'Real GDP growth (%)','PCPIPCH':'Headline inflation (%)','NGDPD':'Nominal GDP (USD billions)','BCA_NGDPD':'Current account (% of GDP)','GGXCNL_NGDP':'Government net lending/borrowing (% of GDP)'}
ECONOMIES = {'WEOWORLD':'World','ADVEC':'Advanced economies','EMDE':'Emerging market and developing economies','USA':'United States','EURO':'Euro area','CHN':'China','IND':'India'}
BASE = 'https://www.imf.org/external/datamapper/api/v1/'

def fetch(code, economies=ECONOMIES):
    url=BASE+code+('/'+'/'.join(economies) if economies else '')
    with urlopen(Request(url,headers={'User-Agent':'MarketAnalytics/1.0','Accept':'application/json'}),timeout=20) as response:
        raw=response.read(5_000_001)
    if len(raw)>5_000_000: raise ValueError('Response exceeds limit')
    return json.loads(raw)

def normalize(payload,code,years,economies=ECONOMIES):
    series=payload['values'][code]
    if not isinstance(series,dict): raise ValueError('Invalid series')
    rows=[]
    for economy in economies:
        for year in years:
            v=series.get(economy,{}).get(str(year))
            if v is not None:
                if isinstance(v,bool): raise ValueError('Invalid observation')
                v=float(v)
                if not math.isfinite(v): raise ValueError('Nonfinite observation')
            rows.append(dict(economy=economy,year=year,indicator=code,value=v))
    return rows

def collect(years,loader=fetch,economies=ECONOMIES):
    rows=[]; errors={}
    for code in INDICATORS:
        try: rows.extend(normalize(loader(code) if loader is not fetch else fetch(code,economies),code,years,economies))
        except Exception as exc:
            errors[code]=str(exc)
            rows.extend(normalize({'values':{code:{}}},code,years,economies))
    return rows,errors,datetime.now(timezone.utc).isoformat()

def changes(rows):
    lookup={(r['economy'],r['year'],r['indicator']):r['value'] for r in rows}
    result=[]
    for e,y in sorted({(r['economy'],r['year']) for r in rows}):
        def delta(code):
            a,b=lookup.get((e,y,code)),lookup.get((e,y-1,code))
            return None if a is None or b is None else round(a-b,8)
        g,i=delta('NGDP_RPCH'),delta('PCPIPCH')
        regime='Unavailable' if g is None or i is None else 'Neutral / transition' if abs(g)<0.1 or abs(i)<0.1 else { (True,True):'Reflation',(True,False):'Goldilocks',(False,True):'Stagflationary',(False,False):'Disinflationary slowdown'}[g>0,i>0]
        result.append(dict(economy=e,year=y,growth_change=g,inflation_change=i,regime=regime))
    return result


def country_catalogue():
    with urlopen(Request(BASE+'countries',headers={'Accept':'application/json','User-Agent':'MarketAnalytics/1.0'}),timeout=20) as response:
        raw=response.read(5_000_001)
    if len(raw)>5_000_000: raise ValueError('Catalogue exceeds limit')
    return {k:v['label'] for k,v in json.loads(raw)['countries'].items() if isinstance(v,dict) and v.get('label')}


def top_economies(payload,countries,year,limit=20):
    values=payload['values']['NGDPD']; ranked=[]
    for code in countries:
        if code in ('WEOWORLD','ADVEC','EMDE','EURO'): continue
        try: value=float(values.get(code,{}).get(str(year)))
        except (TypeError,ValueError): continue
        if math.isfinite(value) and value>0: ranked.append((code,value))
    return [code for code,value in sorted(ranked,key=lambda x:(-x[1],x[0]))[:limit]]
