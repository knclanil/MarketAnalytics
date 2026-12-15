"""Explicit core observation grid for NSE recovery (not statutory coverage)."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
import json
from investment_intelligence.nse_evidence import active_records

CORE={'REVENUE','PBT','ASSETS','CFO'}

def gaps(ids, records, start_year, today=None):
    today=today or date.today(); values=defaultdict(set); observed=defaultdict(set)
    for r in active_records(records):
        f=json.loads(r['payload'])
        if f.get('taxonomy_verified') and f.get('dimensions')=='[]' and f.get('scope') in ('STANDALONE','CONSOLIDATED') and f.get('period') in ('ANNUAL','INSTANT'):
            values[f['isin'],f['end'],f['scope'],f['code']].add(Decimal(f['value'])); observed[f['isin'],f['end']].add(f['scope'])
    result=[]
    for symbol,isin in sorted(ids.items()):
        for year in range(start_year,today.year+1):
            if symbol=='NESTLEIND' and year==2023:continue
            end=f'{year}-12-31' if symbol=='NESTLEIND' and year<=2022 else f'{year}-03-31'
            if date.fromisoformat(end)>=today:continue
            scopes=observed[isin,end] or {'STANDALONE'}
            for scope in sorted(scopes):
                for code in sorted(CORE):
                    n=len(values.get((isin,end,scope,code),()))
                    result.append(dict(symbol=symbol,isin=isin,end=end,scope=scope,code=code,status='AVAILABLE' if n==1 else 'CONFLICTED' if n>1 else 'MISSING'))
    return result
