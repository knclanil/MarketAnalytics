"""Exact-unit, source-isolated financial observations; no implicit FX or scope inference."""
import pandas as pd
from decimal import Decimal, InvalidOperation
from .india_identity import dimension

KEY=['isin','company_id','source','scope','currency','frequency','period_end','statement','metric','unit']

def canonical(raw,meta):
    ids=dimension(meta).set_index('company_id')['isin']
    x=raw.loc[raw.market.eq('India')].copy()
    x['company_id']=x.company_id.astype(str)
    if not x['isin'].eq(x.company_id.map(ids)).fillna(False).all():raise ValueError('Canonical identity mismatch')
    x['source']='Canonical database';x['scope']='UNKNOWN'
    x['frequency']=x.frequency.str.lower().str.replace('_','-')
    x['period_end']=pd.to_datetime(x.period_end)
    x['currency']=x.unit.str.extract(r'^([A-Z]{3})(?:/share)?$')[0]
    x.loc[x.unit.eq('SHARES'),'currency']='NON-MONETARY'
    x=x.dropna(subset=['currency','value'])
    def exact(v):
        try:
            d=Decimal(str(v));return d if d.is_finite() else None
        except InvalidOperation:return None
    x['value']=x.value.map(exact);x=x.dropna(subset=['value']).drop_duplicates(KEY+['value'])
    conflict=x.duplicated(KEY,keep=False)
    audit=x.loc[conflict,KEY+['value']].copy();audit['value']=audit.value.astype(str)
    x=x.loc[~conflict,KEY+['value']].copy();x['value']=x.value.astype(float)
    return x,audit

def ratios(x):
    """Only same source, scope, currency, frequency and period; no cross-unit ratios."""
    z=x[(x.statement=='PNL') & (x.unit==x.currency)]
    keys=KEY[:7]
    p=z.pivot(index=keys,columns='metric',values='value')
    result=[]
    for label,num in [('Gross profit margin','Gross Profit'),('Operating profit margin','Operating Income'),('Net profit margin','Net Income')]:
        if num not in p or 'Total Revenue' not in p:continue
        a=(p[num]/p['Total Revenue'].where(p['Total Revenue']>0)).dropna().rename('value').reset_index()
        a['statement']='RATIOS';a['metric']=label;a['unit']='RATIO';result.append(a)
    return pd.concat([x]+result,ignore_index=True)
