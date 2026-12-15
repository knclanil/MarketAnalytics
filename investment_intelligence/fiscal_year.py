"""Reporting-end-year dimension; never infer a statutory period start."""
import pandas as pd


def fiscal_year(dates):
    return pd.to_datetime(dates, errors='coerce').dt.year.astype('Int64')


def period_labels(dates, annual=True):
    d = pd.to_datetime(dates, errors='coerce')
    return ('FY'+d.dt.strftime('%y')) if annual else d.dt.strftime('%Y-%m-%d')


def annotate(rows):
    x = rows.copy()
    annual = x.frequency.eq('annual')
    end = pd.to_datetime(x.period_end, errors='coerce')
    x['fiscal_year'] = fiscal_year(end).where(annual)
    x['fiscal_year_label'] = period_labels(end).where(annual)
    x['fiscal_year_end_month'] = end.dt.month.astype('Int64').where(annual)
    x['period_label'] = period_labels(end, False).where(~annual, x.fiscal_year_label)
    if 'period_start' in x:
        start = pd.to_datetime(x.period_start, errors='coerce')
        days = (end-start).dt.days+1
        x['period_days'] = days.where(days.gt(0)).astype('Int64')
        x['is_standard_period'] = days.between(350,380).astype('boolean').where(annual & days.gt(0))
    return x


def safe_pivot(rows, keys, value='value', period='period_label'):
    """Keep ambiguous cells blank, including equal values from distinct dates."""
    x = rows.dropna(subset=[period,value]).copy()
    periods = sorted(x[period].unique(), reverse=True)
    base = x[keys].drop_duplicates().set_index(keys).index
    conflict = x.duplicated(keys+[period], keep=False)
    wide = x.loc[~conflict].pivot(index=keys, columns=period, values=value)
    return wide.reindex(index=base, columns=periods), int(conflict.sum())
