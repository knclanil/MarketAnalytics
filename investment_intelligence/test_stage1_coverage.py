import pandas as pd
from .stage1_coverage import comparison_year,coverage

def test_comparison_year():
    assert comparison_year(pd.Series(['2025-12-31','2026-03-31','2026-04-01'])).tolist()==[2025,2025,2026]

def test_coverage_no_currency_conversion_or_quarter_substitution():
    base=dict(company_id='1',isin='A',frequency='annual',unit='USD',currency='USD',period_end='2026-03-31',metric='Total Revenue')
    rows=pd.DataFrame([base,dict(base,frequency='quarterly',metric='Gross Profit')])
    meta=pd.DataFrame([dict(market='India',company_id='1',isin='A'),dict(market='India',company_id='2',isin='B')])
    out=coverage(rows,meta)
    assert len(out)==12
    assert out.status.eq('AVAILABLE').sum()==1
    assert out.status.eq('NOT_PUBLISHED').sum()==11
