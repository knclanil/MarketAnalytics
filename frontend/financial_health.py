"""Financial health research using existing published histories."""
import io
import pandas as pd
import streamlit as st
from investment_intelligence.fundamental_scores import calculate, MODELS
from investment_intelligence.fiscal_year import annotate,safe_pivot
from frontend.financial_health_charts import grouped_bars

STATEMENTS={'Income statement':{'revenue':'Revenue','gross':'Gross profit','ebit':'Operating profit','pretax':'Profit before tax','tax':'Income tax','income':'Net income'},'Balance sheet':{'assets':'Total assets','current_assets':'Current assets','cash':'Cash and equivalents','current_liabilities':'Current liabilities','debt':'Total debt','equity':'Equity'},'Cash flow':{'ocf':'Operating cash flow','capex':'Capital expenditure','fcf':'Free cash flow','dividends':'Dividends'}}

def render(reader):
    st.subheader('Financial Health')
    market=st.segmented_control('Financial health market',['India','USA'],default='India')
    if market is None:return
    try:
        ids=pd.read_csv(io.BytesIO(reader.get('history-identities.csv','investment-data')),dtype={'company_id':str});ids=ids[ids.market.eq(market)]
        h=pd.read_parquet(io.BytesIO(reader.get(f'history-{market}.parquet','investment-data')))
    except Exception as e:st.warning(f'Financial history unavailable: {type(e).__name__}');return
    h.company_id=h.company_id.astype(str)
    x=calculate(h,ids);st.caption('Latest revision; annual end-year labels; USA peer groups are sector proxies. Legacy published history, not point-in-time or duration certified.')
    from frontend.investment_factors import render as factors
    u=factors(reader,ids,market); industries=st.multiselect('Industry / sector',sorted(u.industry.dropna().unique()));u=u[u.industry.isin(industries)] if industries else u
    u=u.drop_duplicates('company_id');labels=u.set_index('company_id').ticker.to_dict();x=x[x.company_id.isin(u.company_id)].copy();x['Company']=x.company_id.map(labels).fillna(x.company_id)
    if x.empty:st.info('No annual observations.');return
    year=st.selectbox('Ranking financial year',sorted(x.year.unique(),reverse=True),format_func=lambda y:f'FY{y%100:02d}')
    z=x[x.year.eq(year)];st.metric('Companies with combined score',f'{z.combined_score.notna().sum()} / {len(u)}')
    with st.expander('Fundamental score ranking',expanded=False):
        st.dataframe(z[['Company']+list(MODELS)].rename(columns=MODELS).sort_values(MODELS['combined_score'],ascending=False),hide_index=True,use_container_width=True)
    choices=st.multiselect('Compare companies',list(labels),default=list(labels)[:3],format_func=lambda k:labels[k]);x=x[x.company_id.isin(choices)];x=annotate(x)
    scale=1e7 if market=='India' else 1e6;unit='₹ crore' if market=='India' else 'USD million'
    st.caption(f'Financial amounts in {unit}; missing values remain blank. Scores are research estimates, not validated return predictions.')
    tab=st.segmented_control('Financial view',[*STATEMENTS,'Fundamental scores'],default='Income statement')
    if tab is None:return
    metrics=MODELS if tab=='Fundamental scores' else STATEMENTS[tab]
    for k,label in metrics.items():
        if k not in x:continue
        a=x[['Company','period_label',k]].copy();a[k]=a[k] if tab=='Fundamental scores' else a[k]/scale
        w,conflicts=safe_pivot(a,['Company'],value=k)
        st.markdown('**'+label+'**')
        chart_unit=unit; bounds=None; decimals=2
        if tab=='Fundamental scores':
            if k in ('gross_profitability','accruals'):
                w=w*100; chart_unit='%'
            elif k=='piotroski':
                chart_unit='points / 9'; bounds=[0,9]; decimals=0
            else:
                chart_unit='points / 100'; bounds=[0,100]
        st.caption(chart_unit)
        if conflicts:st.warning(f'{conflicts} ambiguous observations omitted.')
        if not w.empty and w.notna().any().any():
            with st.container(border=True):
                st.plotly_chart(grouped_bars(w,label,chart_unit,[labels[c] for c in choices],bounds,decimals),use_container_width=True,key=f'health-bars-{market}-{k}')
        else:st.caption('No available observations to chart.')
        with st.expander('Detailed '+label+' table'):
            st.dataframe(w.style.format('{:,.2f}',na_rep='—'),use_container_width=True)
    if tab=='Fundamental scores':
        st.caption('Piotroski requires nine verified signals. Custom scores require all components and at least five industry peers per metric. No backtest certification.')
        st.dataframe(x[['Company','period_label','piotroski_inputs']+[k for k in x if k.startswith('f_')]],hide_index=True)
    st.download_button('Download raw comparison',x.to_csv(index=False),'financial-health.csv')
