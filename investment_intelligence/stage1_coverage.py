"""Observed-peer annual coverage, not a statutory filing expectation."""
import pandas as pd

def comparison_year(dates):
    d=pd.to_datetime(dates,errors='coerce')
    return d.dt.year-d.dt.month.le(3).astype(int)

def coverage(rows,meta):
    x=rows[rows.frequency.eq('annual') & rows.unit.eq(rows.currency)].copy()
    x['comparison_year']=comparison_year(x.period_end)
    # Bounded core metric audit; absence is not evidence of non-disclosure.
    metrics=['Total Revenue','Gross Profit','Operating Income','Net Income','Total Assets','Operating Cash Flow']
    x=x[x.metric.isin(metrics)]
    ids=meta[meta.market.eq('India')][['company_id','isin']].drop_duplicates().copy();ids.company_id=ids.company_id.astype(str)
    years=sorted(x.comparison_year.dropna().unique())
    grid=ids.merge(pd.DataFrame({'comparison_year':years}),how='cross').merge(pd.DataFrame({'metric':metrics}),how='cross')
    counts=x.groupby(['company_id','isin','comparison_year','metric']).size().rename('observations').reset_index()
    out=grid.merge(counts,how='left');out.observations=out.observations.fillna(0).astype(int)
    out['status']=out.observations.map(lambda n:'NOT_PUBLISHED' if n==0 else 'AVAILABLE' if n==1 else 'MULTIPLE_REVIEW')
    return out
