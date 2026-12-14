"""India company financial history from the existing investment publication."""
import io
import pandas as pd

GROUPS = {
 'Income statement': {'revenue':'Total revenue','gross':'Gross profit','ebit':'Operating income','interest':'Interest expense','pretax':'Profit before tax','tax':'Income tax','income':'Net income attributable to parent','total_profit':'Total reported profit','other_income':'Other income','total_income':'Total income','finance_cost':'Finance costs','employee_expense':'Employee expenses','material_cost':'Material costs','total_expenses':'Total expenses','depreciation_expense':'Depreciation expense','eps':'Diluted earnings per share'},
 'Balance sheet': {'assets':'Total assets','current_assets':'Current assets','cash':'Cash and cash equivalents','equity':'Common stock equity','total_equity':'Total reported equity','liabilities':'Total liabilities','debt':'Total debt','current_liabilities':'Current liabilities','shares':'Ordinary shares'},
 'Cash flow': {'ocf':'Operating cash flow','capex':'Capital expenditure','da':'Depreciation and amortization','dividends':'Cash dividends paid','fcf':'Free cash flow','investing_cash_flow':'Investing cash flow','financing_cash_flow':'Financing cash flow'},
 'Financial ratios': {'gross_margin':'Gross profit margin','operating_margin':'Operating profit margin','net_margin':'Net profit margin (parent)','total_profit_margin':'Total reported profit margin','roe':'Return on equity','roa':'Return on assets','roic':'Return on invested capital (proxy)','roce':'Return on capital employed','current_ratio':'Current ratio','debt_assets':'Debt to assets','interest_coverage':'Interest coverage','cash_conversion':'Operating cash flow / net income','fcf_margin':'Free cash flow margin','revenue_growth':'Revenue growth','income_growth':'Net income growth','eps_growth':'Earnings per share growth'}
}
PERCENT=set(GROUPS['Financial ratios'])-{'current_ratio','interest_coverage','cash_conversion'}

def prepare(history, company, frequency, isin=None):
    identity=history.company_id.astype(str).eq(str(company))
    if isin is not None:
        if 'isin' not in history: raise ValueError('ISIN publication required: rerun Investment Intelligence workflow.')
        identity=history['isin'].astype('string').str.strip().str.upper().eq(isin)
    h=history.loc[history.market.eq('India') & identity & history.frequency.eq(frequency)].copy()
    h['period_end']=pd.to_datetime(h.period_end,errors='coerce')
    h=h.dropna(subset=['period_end']).drop_duplicates()
    if h.period_end.duplicated().any():
        raise ValueError('Conflicting period rows in published history; no arbitrary selection made.')
    return h.set_index('period_end').sort_index()

def table(h, group, divisor=1e7, mode='Actual values'):
    keys=list(GROUPS[group]); v=h.reindex(columns=keys).apply(pd.to_numeric,errors='coerce')
    if mode=='Year-over-year growth (%)':
        result=v.copy()*float('nan')
        for d in v.index:
            prior=v.loc[(d-v.index).days>=350]; prior=prior.loc[(d-prior.index).days<=380]
            if len(prior)==1: result.loc[d]=(v.loc[d]/prior.iloc[0].where(prior.iloc[0]>0)-1)*100
        v=result
    else:
        for k in keys:
            if k in PERCENT:v[k]*=100
            elif group!='Financial ratios' and k not in ('eps','shares'):v[k]/=divisor
    v=v.rename(columns=GROUPS[group]).T
    v.columns=v.columns.strftime('%Y-%m-%d')
    return v.iloc[:,::-1]

def render(reader):
    import streamlit as st
    st.header('Historical Financials | India')
    st.caption('Published latest-revision financials • reporting scope not certified • exact reported period ends • no synthetic values')
    try:
        ids=pd.read_csv(io.BytesIO(reader.get('history-identities.csv','investment-data')),dtype={'company_id':str})
    except Exception as exc:
        st.warning(f'Historical publication unavailable ({type(exc).__name__}). Run the existing Investment Intelligence workflow.');return
    from investment_intelligence.india_identity import dimension
    try:
        verified=dimension(ids)
    except (ValueError,KeyError) as exc:
        st.warning(f'ISIN identity publication unavailable: {exc}. Rerun Investment Intelligence workflow.');return
    ids=ids[ids.market.eq('India')].drop(columns='isin').merge(verified,on='company_id',validate='one_to_one').fillna('Unknown')
    if ids.empty:st.info('No India company identities published.');return
    a,b,c=st.columns(3)
    industry=a.selectbox('Industry',['All']+sorted(ids.industry.unique().tolist()))
    if industry!='All':ids=ids[ids.industry.eq(industry)]
    ids=ids.sort_values('name').set_index('isin')
    company=b.selectbox('Company',ids.index.tolist(),format_func=lambda k:f"{ids.loc[k,'name']} — {ids.loc[k,'ticker']}")
    frequency=c.selectbox('Reporting frequency',['annual','quarterly','ttm','half-yearly'],format_func=lambda x:{'annual':'Annual','quarterly':'Quarterly','ttm':'Trailing twelve months','half-yearly':'Half-yearly'}[x])
    st.caption(f'ISIN: {company} | Company ID: {ids.loc[company,"company_id"]}')
    source=st.radio('Financial source',['Canonical database','NSE filings'],horizontal=True)
    st.caption('Choose canonical for broader financial metrics; choose NSE for verified reporting scope. Sources are not blended.')
    if source=='Canonical database':
        try:
            data=pd.read_parquet(io.BytesIO(reader.get('history-India-Canonical.parquet','investment-data')))
        except Exception as exc:
            st.warning(f'Currency-aware publication unavailable ({type(exc).__name__}). Rerun Investment Intelligence.');return
        data=data[(data['isin']==company)&(data.frequency==frequency)]
        currencies=sorted(set(data.currency)-{'NON-MONETARY'})
        if not currencies:st.info('No monetary observations at this frequency.');return
        a,b=st.columns(2)
        currency=a.selectbox('Reporting currency',currencies,index=currencies.index('INR') if 'INR' in currencies else 0)
        st.caption('Canonical reporting scope is unverified. No currency conversion or NSE gap filling is applied.')
        data=data[data.currency.isin([currency,'NON-MONETARY'])].copy()
        scale=b.selectbox('Display amounts',['Millions','Crores','Actual'])
        divisor={'Actual':1,'Millions':1e6,'Crores':1e7}[scale]
        data.loc[data.unit.eq(currency),'value']/=divisor
        data.loc[data.unit.eq('RATIO'),'value']*=100
        data.loc[data.unit.eq('RATIO'),'unit']='%'
        labels={'PNL':'Income statement','BS':'Balance sheet','CF':'Cash flow','RATIOS':'Financial ratios'}
        statements=sorted(data.statement.unique(),key=lambda k:(list(labels).index(k) if k in labels else 99,k))
        statement=st.radio('Financial statement',statements,format_func=lambda k:labels.get(k,k),horizontal=True)
        part=data[data.statement.eq(statement)]
        v=part.pivot(index=['metric','unit'],columns='period_end',values='value').sort_index(axis=1,ascending=False)
        v.columns=pd.to_datetime(v.columns).strftime('%Y-%m-%d')
        a,b,c=st.columns(3);a.metric('Reported periods',len(v.columns));b.metric('Metric / unit pairs',len(v));c.metric('Published cells',f'{v.notna().sum().sum():,}')
        st.caption(f'Monetary amounts: {currency} {scale.lower()}; per-share values and share counts are unscaled. Blank means unavailable.')
        query=st.text_input('Find a financial metric',key='canonical_metric_search')
        visible=v[v.index.get_level_values('metric').str.contains(query,case=False,regex=False)]
        st.dataframe(visible.style.format('{:,.2f}',na_rep='—'),use_container_width=True,height=480)
        choices=visible.index.tolist()
        if choices:
            metric=st.selectbox('Chart a metric',choices,format_func=lambda k:f'{k[0]} ({k[1]})',key='canonical_trend_'+statement)
            st.line_chart(visible.loc[metric].iloc[::-1].rename(metric[0]))
        st.download_button('Download statement (display units)',visible.to_csv(),f'{company}-{currency}-{frequency}-{scale}-{statement}.csv',key='canonical_'+statement)
        with st.expander('Coverage and interpretation'):
            st.dataframe(v.notna().sum(axis=1).rename('Available periods').reset_index(),hide_index=True,use_container_width=True)
            st.caption('Counts refer to published periods only, not expected fiscal periods. Ratios use compatible observations; reporting scope remains unverified.')
        return
    try:
        scoped=pd.read_parquet(io.BytesIO(reader.get('history-India-NSE.parquet','investment-data')))
    except Exception:
        scoped=pd.DataFrame()
    options=[s for s in ('CONSOLIDATED','STANDALONE') if not scoped.empty and ((scoped['isin']==company)&(scoped.scope==s)).any()]
    if not options:st.info('No verified NSE scope available.');return
    source=st.selectbox('Financial reporting scope',options)
    history=scoped[scoped.scope.eq(source)]
    try:h=prepare(history,ids.loc[company,'company_id'],frequency,isin=company)
    except ValueError as exc:st.warning(str(exc));return
    if h.empty:
        available=history.loc[history.market.eq('India') & history['isin'].eq(company),'frequency'].unique().tolist()
        st.info(f'No published financial observations for {company} at this frequency. Available frequencies: {available or "none"}.');return
    a,b=st.columns(2);unit=a.radio('Amount units',['INR crores','INR millions'],horizontal=True);mode=b.radio('Table mode',['Actual values','Year-over-year growth (%)'],horizontal=True)
    divisor=1e7 if unit=='INR crores' else 1e6
    st.caption('Earnings per share in INR; share counts unscaled; margins and returns in percent; other ratios in multiples. Quarterly cash flow in NSE scope views uses explicit quarterly durations; legacy quarterly cash flow remains suppressed.')
    tabs=st.tabs(list(GROUPS)+['Data coverage & methodology'])
    for tab,group in zip(tabs,GROUPS):
        with tab:
            v=table(h,group,divisor,mode);st.dataframe(v.style.format('{:,.2f}',na_rep='—'),use_container_width=True)
            choices=v.index[v.notna().any(axis=1)].tolist()
            if choices:
                metric=st.selectbox('Historical trend',choices,key='company_history_'+group)
                st.line_chart(v.loc[metric].iloc[::-1].rename(metric))
            st.download_button('Download table',v.to_csv(),f'{company}-{frequency}-{group}.csv',key='company_history_download_'+group)
    with tabs[-1]:
        keys={k:v for g in GROUPS.values() for k,v in g.items()};z=h.reindex(columns=list(keys));coverage=pd.DataFrame({'Metric':list(keys.values()),'Available periods':z.notna().sum().values,'Missing periods':z.isna().sum().values})
        st.dataframe(coverage,hide_index=True,use_container_width=True)
        st.caption('Coverage denominator is published period rows, not expected fiscal periods. Missing values are not zero. NSE scope views are isolated from the legacy publication. Conflicting values are omitted. Filing-level lineage remains in the evidence store. Growth uses a unique prior period 350–380 days earlier and a positive denominator. No new financial data is collected by this view.')
