"""Scope-isolated NSE history; conflicts remain missing, never mix with unknown scope."""
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
import pandas as pd
from .india_identity import dimension
from .nse_history import MAP
from .nse_resolution import resolve, evidence
from .nse_evidence import active_records

# Total profit/equity are deliberately distinct from parent-only measures.
EXTRA = {'NET_PROFIT':'total_profit','EQUITY':'total_equity','LIABILITIES':'liabilities',
         'FINANCE_COST':'finance_cost','OTHER_INCOME':'other_income','TOTAL_INCOME':'total_income',
         'EMPLOYEE_EXPENSE':'employee_expense','MATERIAL_COST':'material_cost','TOTAL_EXPENSES':'total_expenses',
         'DEPRECIATION':'depreciation_expense','CFI':'investing_cash_flow','CFF':'financing_cash_flow',
         'COGS':'cost_of_sales','STOCK_PURCHASES':'stock_purchases','INVENTORY_CHANGE':'inventory_change',
         'OTHER_EXPENSE':'other_expense','CURRENT_BORROWINGS':'current_borrowings','NONCURRENT_BORROWINGS':'noncurrent_borrowings'}

def build(records, meta):
    ids=dimension(meta).set_index('isin').company_id.to_dict()
    groups=defaultdict(list); periods=set(); inst=[]
    for r in active_records(records):
        f=json.loads(r['payload']); isin=f.get('isin'); scope=f.get('scope'); freq=f.get('period'); code=f.get('code')
        if isin not in ids or scope not in ('CONSOLIDATED','STANDALONE') or not f.get('taxonomy_verified') or f.get('dimensions')!='[]':continue
        key=MAP.get(code) or EXTRA.get(code)
        if not key or f.get('unit')!=('INR/share' if key=='eps' else 'INR'):continue
        try:
            v=Decimal(f['value']); end=pd.Timestamp(f['end']); start=pd.Timestamp(f['start']) if f.get('start') else None
            if not v.is_finite() or pd.isna(end):continue
        except (ValueError,TypeError,InvalidOperation,KeyError):continue
        base=(isin,scope,end)
        if freq=='INSTANT' and f.get('statement')=='BS':inst.append((base,key,f));continue
        if freq not in ('ANNUAL','QUARTERLY','HALF_YEARLY','NINE_MONTHS') or start is None or pd.isna(start):continue
        days=(end-start).days+1
        if not {'ANNUAL':350<=days<=375 or (isin=='INE239A01024' and str(start.date())=='2023-01-01' and str(end.date())=='2024-03-31'),'QUARTERLY':80<=days<=100,'HALF_YEARLY':170<=days<=195,'NINE_MONTHS':260<=days<=285}[freq]:continue
        if f.get('statement') not in ('PNL','CF'):continue
        freq=freq.lower().replace('_','-'); periods.add(base+(freq,));groups[base+(freq,key)].append(f)
    for base,key,f in inst:
        for freq in ('annual','quarterly','half-yearly','nine-months'):
            if base+(freq,) in periods:groups[base+(freq,key)].append(f)
    rows={}; conflicts=[]
    for (isin,scope,end,freq,key),values in groups.items():
        base=(isin,scope,end,freq)
        value, cause=resolve(values)
        variants=len({(f.get('start',''),Decimal(f['value'])) for f in values})
        if variants>1:
            conflicts.append(dict(isin=isin,scope=scope,period_end=end,frequency=freq,metric=key,variants=variants,cause=cause,status='RESOLVED' if value is not None else 'UNRESOLVED',evidence=evidence(values)))
        if value is None:continue
        rows.setdefault(base,dict(market='India',company_id=ids[isin],isin=isin,scope=scope,period_end=end,frequency=freq))[key]=float(value)
    cols=['market','company_id','isin','scope','period_end','frequency']
    x=pd.DataFrame(rows.values()) if rows else pd.DataFrame(columns=cols)
    for k in set(MAP.values())|set(EXTRA.values()):
        if k not in x:x[k]=float('nan')
    x['gross']=x.gross.fillna(x.revenue-x.cost_of_sales)
    x['gross_margin']=x.gross/x.revenue.where(x.revenue>0)
    x['total_profit_margin']=x.total_profit/x.revenue.where(x.revenue>0)
    x['current_ratio']=x.current_assets/x.current_liabilities.where(x.current_liabilities>0)
    x['fcf']=x.ocf-x.capex.abs();x['fcf_margin']=x.fcf/x.revenue.where(x.revenue>0)
    return x,pd.DataFrame(conflicts,columns=['isin','scope','period_end','frequency','metric','variants','cause','status','evidence'])
