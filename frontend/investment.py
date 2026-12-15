"""Task-oriented investment workspace; existing publication contract unchanged."""
import io,json
import pandas as pd
import streamlit as st
from frontend.investment_table import render_table,LABELS

SECTIONS={
 'Financial health':['Financial Health Overview'],
 'Find companies':['Opportunity Scanner','Business Quality','Economic Moats','Industry Leaders','Fundamental Lifecycle','Market Alignment'],
 'Company financials':['Historical Financials — India','Company Research'],
 'Compare holdings':['Historical Holdings Comparison'],
 'Valuation':['Intrinsic Valuation'],
 'Watch & monitor':['Watchlists','Monitoring'],
 'Data & methodology':['Data Coverage','Methodology','Historical Validation']}
COLS={'Opportunity Scanner':['quality','moat','lifecycle','price','dcf_base','margin_of_safety','classification','coverage'],'Business Quality':['quality','roic','operating_margin','cash_conversion','interest_coverage','revenue_cagr','coverage'],'Economic Moats':['moat','quality','roic','margin_stability'],'Industry Leaders':['revenue_rank','revenue','quality'],'Intrinsic Valuation':['price','graham','lynch','dcf_bear','dcf_base','dcf_bull','margin_of_safety','reverse_dcf_growth'],'Fundamental Lifecycle':['lifecycle','revenue_growth','margin_change'],'Market Alignment':['return_3m','relative_3m','market_alignment'],'Data Coverage':['coverage','missing_inputs','period_end']}

def render(reader):
    st.title('Investment Intelligence')
    st.caption('Find companies, examine financial statements, compare holdings and check the evidence behind each metric.')
    section=st.radio('Research task',list(SECTIONS),horizontal=True,key='investment_task')
    views=SECTIONS[section]
    view=st.radio('Analysis',views,horizontal=True,key='investment_view_'+section) if len(views)>1 else views[0]
    st.divider()
    if view=='Financial Health Overview':
        from frontend.financial_health import render as health
        health(reader);return
    if view=='Historical Financials — India':
        from frontend.company_financial_history import render as financial_history
        financial_history(reader);return
    if view=='Methodology':
        st.subheader('How the metrics work')
        st.markdown('**Business quality:** seven peer-percentile components, all required; minimum five peers.\n\n**Graham Number:** square root of 22.5 × earnings per share × book value per share.\n\n**Peter Lynch value:** earnings per share × historical three-year growth in percentage points, capped at 25.\n\n**Discounted cash flow:** five-year NOPAT forecast with growth / return on capital reinvestment.\n\n**Margin of safety:** 1 − price / intrinsic value. Valuations require explicit input certification. Moat candidates are quantitative only.');return
    if view=='Historical Validation':
        st.warning('Not certified for backtesting: historical filing availability, delisted universe and corporate actions must be verified.');return
    a,b=st.columns([1,2]);market=a.selectbox('Market',['All','USA','India'],key='investment_market')
    if view=='Historical Holdings Comparison':
        from frontend.historical import render as historical
        historical(reader,market if market!='All' else st.radio('Comparison market',['India','USA'],horizontal=True));return
    search=b.text_input('Search company, ticker or peer group',key='investment_search')
    try:
        report=json.loads(reader.get('report.json','investment-data'))
        x=pd.read_csv(io.BytesIO(reader.get('opportunities.csv','investment-data')),dtype={'company_id':str})
    except Exception:
        st.info('No investment snapshot published yet. Run the existing Investment Intelligence workflow.');return
    if market!='All':x=x[x.market==market]
    x=x[x[['company_id','ticker','name','industry']].fillna('').astype(str).apply(lambda s:s.str.contains(search,case=False,regex=False)).any(axis=1)]
    from frontend.investment_factors import render as factor_filter
    x=factor_filter(reader,x,market)
    st.caption(f"As of {report.get('as_of','unknown')} • Latest-revision data, not point-in-time certified • USA peer groups use sector proxies")
    st.subheader(view)
    a,b,c=st.columns(3);a.metric('Matching companies',len(x));b.metric('Quality assessed',x.quality.notna().sum());c.metric('Discounted cash flow available',x.dcf_base.notna().sum())
    if x.empty:st.info('No matching companies. Change market or search.');return
    if view=='Intrinsic Valuation' and not x.dcf_base.notna().any():st.warning('No certified discounted cash flow values in this selection. Missing valuations are not zero.')
    if view in ['Watchlists','Monitoring']:
        f='watchlists.csv' if view=='Watchlists' else 'events.csv'
        try:z=pd.read_csv(io.BytesIO(reader.get(f,'investment-data')),dtype={'company_id':str})
        except Exception:st.info('No monitoring publication available.');return
        z=z.merge(x[['market','company_id','ticker','name']],on=['market','company_id'],how='inner');st.dataframe(z,hide_index=True,use_container_width=True);return
    if view=='Company Research':
        idx=st.selectbox('Company',x.index,format_func=lambda i:f"{x.loc[i,'ticker']} — {x.loc[i,'name']}")
        row=x.loc[idx];st.subheader(str(row['name']));st.caption(f"{row['market']} • {row['ticker']} • {row['industry']}")
        render_table(x.loc[[idx]],'Business Quality',COLS['Business Quality']);return
    if view=='Opportunity Scanner' and st.checkbox('Explore published India financial metrics',key='scanner_shared'):
        from frontend.financial_consumption import render as shared
        ids=pd.read_csv(io.BytesIO(reader.get('history-identities.csv','investment-data')),dtype={'company_id':str})
        u=x.loc[x.market.eq('India'),['market','company_id','ticker','name']].merge(ids[['market','company_id','isin']].drop_duplicates(),on=['market','company_id'],validate='many_to_one')
        shared(reader,u,'scanner_shared_');return
    render_table(x.sort_values('quality',ascending=False),view,COLS[view])
