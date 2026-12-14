"""Filter published investment rows using existing many-to-many holdings mappings."""
import pandas as pd

def filter_members(rows, links, selections, match_all=False):
    if not selections:
        return rows
    result = []
    for market, group in selections:
        keys = links.loc[links.market.eq(market) & links.group.eq(group), ['market','ticker']].drop_duplicates()
        result.append(keys)
    keys = pd.concat(result, ignore_index=True)
    counts = keys.groupby(['market','ticker']).size()
    if match_all:
        required = pd.Series([m for m,g in selections]).value_counts()
        counts = counts[counts.ge(counts.index.get_level_values('market').map(required))]
    return rows.merge(counts.reset_index()[['market','ticker']], on=['market','ticker'], how='inner')

def render(reader, rows, market):
    import streamlit as st
    markets = ['USA','India'] if market == 'All' else [market]
    frames = []
    try:
        ref, manifest = reader.manifest()
    except Exception:
        st.warning('Factor mapping unavailable; no factor filter applied.')
        return rows
    for m in markets:
        try:
            z = reader.read(ref, manifest, f'flow/{m.lower()}-mapping.parquet')
            frames.append(z.loc[z.level.eq('Factor'), ['ticker','group']].dropna().assign(market=m))
        except Exception:
            st.warning(f'{m} factor mapping unavailable.')
    if not frames:
        return rows
    links = pd.concat(frames, ignore_index=True).drop_duplicates()
    if links.empty:
        st.info('No published factor memberships available.')
        return rows
    options = sorted(set(zip(links.market, links.group)))
    a,b = st.columns([3,1])
    selected = a.multiselect('Factor membership', options, format_func=lambda v:f'{v[0]} — {v[1]}', key='investment_factors_'+market)
    match = b.checkbox('Match all factors within market', key='investment_factor_all_'+market)
    filtered = filter_members(rows, links, selected, match)
    st.caption(f'{len(filtered):,} of {len(rows):,} companies after factor filtering. Published holdings memberships, not estimated factor scores. Unmapped companies remain visible when no factor is selected.')
    return filtered
