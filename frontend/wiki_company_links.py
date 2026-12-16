"""Export published sector/factor memberships without inventing mappings."""
from urllib.parse import quote
import pandas as pd

COLUMNS = ['Sector', 'Factor', 'Company name', 'Ticker', 'Link']

def company_links(membership, market):
    if market not in ('India', 'USA'):
        raise ValueError('Unsupported market')
    m = membership[['isin','symbol','name','category','index_name']].dropna(subset=['isin','symbol','name']).copy()
    m['symbol'] = m.symbol.astype(str).str.strip()
    m = m[m.symbol.ne('') & ~m.symbol.str.startswith('unmapped:')]
    m['category'] = m.category.astype(str).str.upper()
    rows = []
    for (_, ticker), g in m.groupby(['isin','symbol'], sort=False):
        name = sorted(set(g.name.astype(str)))[0]
        sectors = sorted(set(g.loc[g.category.eq('SECTOR'),'index_name'].dropna().astype(str))) or ['']
        factors = sorted(set(g.loc[g.category.eq('FACTOR'),'index_name'].dropna().astype(str))) or ['']
        t = quote(ticker, safe='')
        link = f'https://www.screener.in/company/{t}/consolidated/' if market == 'India' else f'https://finviz.com/stock?t={t}&p=d'
        rows.extend((s,f,name,ticker,link) for s in sectors for f in factors)
    return pd.DataFrame(rows, columns=COLUMNS).drop_duplicates().sort_values(['Sector','Factor','Company name','Ticker']).reset_index(drop=True)

def render(reader, ref, manifest):
    import streamlit as st
    st.subheader('Company research links — India and USA')
    market = st.radio('Company directory market', ['India','USA'], horizontal=True, key='wiki_directory_market')
    try:
        m = reader.read(ref, manifest, f'holdings/{market.lower()}-membership.parquet')
        table = company_links(m, market)
    except Exception:
        st.warning('Published company membership directory unavailable for this market.')
        return
    st.caption('Published holdings memberships only. Each sector and factor combination for a security is listed; this does not imply a relationship between the sector and factor themselves. Blank memberships are unavailable. Unmapped tickers are excluded. External links are generated, not verified.')
    a,b,c = st.columns(3)
    sectors = a.multiselect('Sector', sorted(set(table.Sector)-{''}), key='wiki_directory_sector_'+market)
    factors = b.multiselect('Factor', sorted(set(table.Factor)-{''}), key='wiki_directory_factor_'+market)
    q = c.text_input('Company name or ticker', key='wiki_directory_search_'+market).strip()
    if sectors: table = table[table.Sector.isin(sectors)]
    if factors: table = table[table.Factor.isin(factors)]
    if q: table = table[table['Company name'].str.contains(q,case=False,regex=False) | table.Ticker.str.contains(q,case=False,regex=False)]
    st.caption(f'{table.Ticker.nunique():,} distinct tickers · {len(table):,} membership rows')
    st.dataframe(table, hide_index=True, use_container_width=True, column_config={'Link':st.column_config.LinkColumn('Link')})
    st.download_button('Export company links (CSV)', table.to_csv(index=False).encode('utf-8-sig'), f'{market.lower()}-company-research-links.csv', 'text/csv', key='wiki_directory_export_'+market)
