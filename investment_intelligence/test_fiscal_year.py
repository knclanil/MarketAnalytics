import pandas as pd
from .fiscal_year import annotate, safe_pivot

def test_labels_and_duration():
    x=annotate(pd.DataFrame({'frequency':['annual','annual','quarterly'],'period_end':['2026-03-31','2024-03-31','2025-12-31'],'period_start':['2025-04-01','2023-01-01','2025-10-01']}))
    assert x.period_label.tolist()==['FY26','FY24','2025-12-31']
    assert x.is_standard_period.iloc[0] and not x.is_standard_period.iloc[1]
    assert pd.isna(x.fiscal_year.iloc[2])

def test_conflicts_and_order():
    x=annotate(pd.DataFrame({'company':['A','A','A','B'],'frequency':['annual']*4,'period_end':['2025-03-31','2025-12-31','2026-03-31','2025-09-30'],'value':[1,1,2,3]}))
    w,n=safe_pivot(x,['company'])
    assert n==2 and list(w.columns)==['FY26','FY25']
    assert pd.isna(w.loc['A','FY25']) and w.loc['B','FY25']==3
