"""Resolve Indian history against the existing warehouse company dimension, never ticker guesses."""
import pandas as pd

def normalize_isin(values):
    return values.astype('string').str.strip().str.upper()

def dimension(meta):
    ids=meta.loc[meta.market.eq('India'),['company_id','isin']].copy()
    ids['company_id']=ids.company_id.astype(str)
    ids['isin']=normalize_isin(ids['isin'])
    if ids.empty or not ids['isin'].str.fullmatch(r'IN[A-Z0-9]{9}[0-9]').fillna(False).all():
        raise ValueError('Missing or malformed India dimension ISIN')
    if ids['isin'].duplicated().any() or ids.company_id.duplicated().any():
        raise ValueError('Ambiguous India dimension identity')
    return ids

def resolve_history(raw, meta):
    ids=dimension(meta)
    india=raw.loc[raw.market.eq('India')].copy()
    india['isin']=normalize_isin(india['isin'])
    india['company_id']=india.company_id.astype(str)
    expected=india.company_id.map(ids.set_index('company_id')['isin'])
    if not india['isin'].eq(expected).fillna(False).all():
        raise ValueError('India fact identity conflicts with company dimension')
    # Use ISIN as calculation key; restore the internal ID for existing consumers.
    india['company_id']=india['isin']
    return pd.concat([raw.loc[~raw.market.eq('India')],india],ignore_index=True),ids

def attach_isin(hist, ids):
    hist=hist.copy(); mask=hist.market.eq('India')
    hist['isin']=pd.Series(pd.NA,index=hist.index,dtype='string')
    hist.loc[mask,'isin']=hist.loc[mask,'company_id']
    hist.loc[mask,'company_id']=hist.loc[mask,'isin'].map(ids.set_index('isin').company_id)
    if hist.loc[mask,'company_id'].isna().any():raise ValueError('Unresolved historical ISIN')
    return hist
