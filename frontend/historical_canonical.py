"""Compare canonical holdings without mixing currencies or reporting scopes."""
import pandas as pd

def comparison(data, universe, currency, frequency, statement, metric, unit):
    keys=['market','ticker','name']
    base=universe.set_index(keys).index
    x=data[(data.currency==currency)&(data.frequency==frequency)&(data.statement==statement)&(data.metric==metric)&(data.unit==unit)&(data.scope=='UNKNOWN')].copy()
    x['company_id']=x.company_id.astype(str)
    u=universe.dropna(subset=['company_id','isin']).copy();u['company_id']=u.company_id.astype(str)
    x=x.merge(u,on=['market','company_id','isin'],validate='many_to_many')
    x['period_end']=pd.to_datetime(x.period_end).dt.strftime('%Y-%m-%d')
    x=x.drop_duplicates(keys+['period_end','value']);x=x[~x.duplicated(keys+['period_end'],keep=False)]
    from investment_intelligence.fiscal_year import annotate, safe_pivot
    w,_=safe_pivot(annotate(x),keys)
    return w.reindex(base)

def render(data,universe):
    import streamlit as st
    st.caption('India canonical database • reporting scope unverified • no currency conversion or NSE blending. Select legacy history for USA or other calculated indicators.')
    a,b,c=st.columns(3)
    currency=a.selectbox('Reporting currency',sorted(data.currency.dropna().unique()),index=sorted(data.currency.dropna().unique()).index('USD') if 'USD' in set(data.currency) else 0)
    frequency=b.selectbox('Reporting frequency',['annual','quarterly','ttm','half-yearly'])
    z=data[(data.currency==currency)&(data.frequency==frequency)]
    if z.empty:st.info('No observations for this currency and frequency.');return
    labels={'RATIOS':'Financial ratios','PNL':'Income statement','BS':'Balance sheet','CF':'Cash flow'}
    statements=sorted(z.statement.unique(),key=lambda x:(x!='RATIOS',x))
    statement=c.selectbox('Financial statement',statements,format_func=lambda x:labels.get(x,x))
    options=list(z[z.statement==statement][['metric','unit']].drop_duplicates().sort_values(['metric','unit']).itertuples(index=False,name=None))
    metrics=st.multiselect('Financial metrics',options,default=options[:1],format_func=lambda x:f'{x[0]} ({"%" if x[1]=="RATIO" else x[1]})')
    scale=st.radio('Monetary display units',['Millions','Crores','Actual'],horizontal=True)
    hide=st.checkbox('Only show holdings with observations',False)
    st.metric('Selected holdings',len(universe))
    for metric,unit in metrics:
        w=comparison(data,universe,currency,frequency,statement,metric,unit)
        coverage=int(w.notna().any(axis=1).sum());st.subheader(metric)
        st.caption(f'{coverage}/{len(w)} holdings with data • {int(w.notna().sum().sum())}/{w.size} reported cells')
        if unit=='RATIO':w=w*100;display='%'
        elif unit==currency:w=w/ {'Millions':1e6,'Crores':1e7,'Actual':1}[scale];display=f'{currency} {scale.lower()}'
        else:display=unit
        st.caption(f'Units: {display}. Blank means unavailable in selected currency.')
        if hide:w=w.dropna(how='all')
        if len(w.columns):
            sort=st.selectbox('Sort by period',list(w.columns),key=f'cmp_sort_{metric}_{unit}');w=w.sort_values(sort,ascending=False,na_position='last')
        st.dataframe(w.reset_index(),hide_index=True,use_container_width=True,column_config={k:st.column_config.Column(k.title(),pinned=True) for k in ['market','ticker','name']})
        export=w.reset_index().assign(currency=currency,unit=display,frequency=frequency,source='Canonical database',scope='UNKNOWN',metric=metric)
        st.download_button('Download '+metric,export.to_csv(index=False),f'{frequency}-{metric}-{currency}.csv',key=f'cmp_export_{metric}_{unit}')
