import pandas as pd
from .currency_history import canonical,ratios

def test_currency_isolation():
    meta=pd.DataFrame([dict(market='India',company_id='249',isin='INE009A01021')])
    base=dict(market='India',company_id='249',isin='INE009A01021',frequency='ANNUAL',period_end='2026-03-31',statement='PNL')
    raw=pd.DataFrame([dict(base,metric=m,unit=u,value=v) for m,u,v in [('Total Revenue','USD',20158),('Gross Profit','USD',6079),('Gross Profit','INR',500),('Operating Income','USD',1),('Operating Income','USD',2)]])
    x,a=canonical(raw,meta);z=ratios(x)
    assert len(a)==2
    r=z[z.unit.eq('RATIO')];assert len(r)==1 and abs(r.iloc[0].value-6079/20158)<1e-10
