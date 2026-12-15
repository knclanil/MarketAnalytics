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
    h=h.set_index('period_end').sort_index();h.attrs['frequency']=frequency;return h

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
    from investment_intelligence.fiscal_year import period_labels
    v.columns=period_labels(pd.Series(v.columns),h.attrs.get('frequency')=='annual').tolist()
    ambiguous=v.columns.duplicated(keep=False)
    v.loc[:,ambiguous]=float('nan')
    v=v.loc[:,~v.columns.duplicated()]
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
    a,b=st.columns(2)
    industry=a.selectbox('Industry',['All']+sorted(ids.industry.unique().tolist()))
    if industry!='All':ids=ids[ids.industry.eq(industry)]
    ids=ids.sort_values('name').set_index('isin')
    company=b.selectbox('Company',ids.index.tolist(),format_func=lambda k:f"{ids.loc[k,'name']} — {ids.loc[k,'ticker']}")
    st.caption(f'ISIN: {company} | Company ID: {ids.loc[company,"company_id"]}')
    from frontend.financial_consumption import render as shared
    shared(reader,ids.loc[[company]].reset_index(), 'company_shared_',company=True)
