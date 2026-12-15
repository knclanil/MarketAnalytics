"""Conservative consolidated NSE fallback; never blend unknown-scope statements."""
import json
from decimal import Decimal
import pandas as pd
from .engine import REGISTRY
from .india_identity import dimension
from .nse_evidence import active_records

# Only directly comparable concepts. Total equity/profit are not parent-only equity/profit.
MAP={'REVENUE':'revenue','ASSETS':'assets','CASH':'cash','CURRENT_ASSETS':'current_assets','CURRENT_LIABILITIES':'current_liabilities','PBT':'pretax','TAX':'tax','DILUTED_EPS':'eps','CFO':'ocf','CAPEX':'capex','GROSS_PROFIT':'gross'}

def candidates(records, meta):
    ids=dimension(meta).set_index('isin')
    rows=[]
    records=[json.loads(r["payload"]) for r in active_records(records)]
    periods={(f.get("isin"),f.get("end"),f.get("period")) for f in records if f.get("taxonomy_verified") and f.get("scope")=="CONSOLIDATED"}
    for f in records:
        if f.get('isin') not in ids.index or f.get('scope')!='CONSOLIDATED' or f.get('dimensions')!='[]' or not f.get('taxonomy_verified'):continue
        ident=ids.loc[f['isin']]
        k=MAP.get(f.get('code')); freq=f.get('period')
        if not k or freq not in ('ANNUAL','QUARTERLY','INSTANT'):continue
        unit='INR/share' if k=='eps' else 'INR'
        if f.get('unit')!=unit:continue
        v=Decimal(f['value'])
        if not v.is_finite():continue
        _,metric,statement=REGISTRY[k]
        if f.get('statement')!=statement:continue
        for frequency in (['ANNUAL','QUARTERLY'] if freq=='INSTANT' else [freq]):
            if freq=='INSTANT' and (f['isin'],f['end'],frequency) not in periods:continue
            rows.append(dict(market='India',company_id=str(ident.company_id),isin=f['isin'],period_end=pd.Timestamp(f['end']).date(),frequency=frequency,statement=statement,metric=metric,unit=unit,value=v))
    cols=['market','company_id','isin','period_end','frequency','statement','metric','unit','value']
    x=pd.DataFrame(rows,columns=cols).drop_duplicates()
    return x[~x.duplicated(cols[:-1],keep=False)]

def merge_history(raw, recovered):
    # Replace only periods with no substantive existing financial inputs (shares alone is not a statement).
    keys=['market','company_id','period_end','frequency']
    raw=raw.copy(); recovered=recovered.copy()
    for x in (raw,recovered):
        x['period_end']=pd.to_datetime(x.period_end).dt.date;x['frequency']=x.frequency.str.upper()
    occupied=raw[raw.value.notna() & raw.metric.isin([v[1] for k,v in REGISTRY.items() if k!='shares' and v[1]]) & raw.market.eq('India')][keys].drop_duplicates()
    new=recovered.merge(occupied.assign(occupied=True),on=keys,how='left');new=new[new.occupied.isna()].drop(columns='occupied')
    return pd.concat([raw,new],ignore_index=True),new
