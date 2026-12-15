"""Shared observation selection and display contract for India research."""
import io
import pandas as pd

KEY=['market','company_id','isin','source','scope','currency','frequency','period_end','statement','metric','unit']

def normalize(data):
    x=data.copy(); x['market']='India'; x['company_id']=x.company_id.astype(str)
    x['period_end']=pd.to_datetime(x.period_end,errors='coerce').dt.strftime('%Y-%m-%d')
    x['value']=pd.to_numeric(x.value,errors='coerce')
    x['frequency']=x.frequency.str.lower().str.replace('_','-',regex=False)
    x=x[x.frequency.isin(['annual','quarterly','ttm','half-yearly','half-year','nine-monthly','nine-month'])]
    x=x.dropna(subset=KEY+['value']).drop_duplicates(KEY+['value'])
    return x.loc[~x.duplicated(KEY,keep=False),KEY+['value']+[k for k in ['period_start'] if k in x]]

def load(reader):
    from frontend.company_financial_history import GROUPS,PERCENT
    frames=[]; errors=[]
    for path in ['history-India-Canonical.parquet','history-India-NSE.parquet']:
        try:
            x=pd.read_parquet(io.BytesIO(reader.get(path,'investment-data')))
            if path.endswith('NSE.parquet'):
                keys=['market','company_id','isin','scope','frequency','period_end']; parts=[]
                for group,metrics in GROUPS.items():
                    for k,label in metrics.items():
                        if k not in x:continue
                        z=x[keys+[k]+(['period_start'] if 'period_start' in x else [])].rename(columns={k:'value'}).copy()
                        z['source']='NSE filings';z['currency']='INR';z['statement']={'Income statement':'PNL','Balance sheet':'BS','Cash flow':'CF','Financial ratios':'RATIOS'}[group]
                        z['metric']=label;z['unit']='RATIO' if k in PERCENT else 'MULTIPLE' if group=='Financial ratios' else 'INR/share' if k=='eps' else 'SHARES' if k=='shares' else 'INR';parts.append(z)
                x=pd.concat(parts,ignore_index=True)
            frames.append(normalize(x))
        except Exception as exc:errors.append(f'{path}: {type(exc).__name__}')
    return (pd.concat(frames,ignore_index=True) if frames else pd.DataFrame(columns=KEY+['value'])),errors

def select(data,universe):
    u=universe.dropna(subset=['company_id','isin']).copy();u['company_id']=u.company_id.astype(str)
    keys=['market','company_id','isin'];u=u.drop_duplicates(keys);return data.merge(u[keys],on=keys,validate='many_to_one')

def display(data,scale):
    x=data.copy(); money=x.unit.eq(x.currency);x.loc[money,'value']/={'Actual':1,'Millions':1e6,'Crores':1e7}[scale];x.loc[money,'unit']=x.loc[money,'currency']+' '+scale.lower();r=x.unit.eq('RATIO');x.loc[r,'value']*=100;x.loc[r,'unit']='%';return x

def controls(data,key):
    import streamlit as st
    if data.empty:st.info('No published observations for selected identities.');return data,'Actual'
    a,b,c=st.columns(3)
    sources=sorted(data.source.unique());source=a.selectbox('Financial source',sources,key=key+'source');x=data[data.source.eq(source)]
    scope=b.selectbox('Reporting scope',sorted(x.scope.unique()),key=key+'scope');x=x[x.scope.eq(scope)]
    freq=c.selectbox('Reporting frequency',sorted(x.frequency.unique(),key=lambda f:(f!='annual',f)),key=key+'freq');x=x[x.frequency.eq(freq)]
    a,b,c=st.columns(3);currencies=sorted(set(x.currency)-{'NON-MONETARY'}) or ['NON-MONETARY']
    currency=a.selectbox('Reporting currency',['All original currencies']+currencies,key=key+'currency')
    if currency!='All original currencies':x=x[x.currency.eq(currency)]
    labels={'PNL':'Income statement','BS':'Balance sheet','CF':'Cash flow','RATIOS':'Financial ratios'}
    statement=b.selectbox('Financial statement',sorted(x.statement.unique(),key=lambda s:(s!='PNL',s)),format_func=lambda s:labels.get(s,s),key=key+'statement')
    scale=c.selectbox('Display amounts',['Millions','Crores','Actual'],key=key+'scale')
    st.caption('Original reporting currency; no FX conversion or source blending. UNKNOWN scope is not certified. Coverage counts published observations, not expected fiscal periods.')
    return x[x.statement.eq(statement)],scale

def render(reader,universe,key,company=False):
    import streamlit as st
    data,errors=load(reader)
    for error in errors:st.warning(error)
    data=select(data,universe);x,scale=controls(data,key)
    if x.empty:return
    opts=sorted(x.metric.unique(),key=lambda k:(k.lower()!='total revenue',-x.loc[x.metric.eq(k),'isin'].nunique(),k))
    chosen=opts if company else st.multiselect('Financial metrics',opts,default=opts[:1],key=key+'metrics')
    if not chosen:return
    x=x[x.metric.isin(chosen)].copy()
    from investment_intelligence.fiscal_year import annotate, safe_pivot
    x=annotate(x)
    if x.frequency.eq('annual').all() and st.radio('Period alignment',['Financial year (FY26, FY25…)','Exact reported date'],key=key+'alignment')=='Exact reported date':
        x['period_label']=x.period_end
    x=display(x,scale)
    st.download_button('Download observations with financial metadata',x.to_csv(index=False),'financial-observations.csv',key=key+'download')
    st.caption('FY is the reporting period-end year, not a synchronized reporting calendar. Exact dates remain in the observation export. Multiple annual dates in one FY are not combined; duration is unknown unless supplied by the source.')
    for metric,z in x.groupby('metric'):
        z=z.merge(universe.dropna(subset=['company_id','isin']).assign(company_id=lambda u:u.company_id.astype(str)).drop_duplicates(['market','company_id','isin']),on=['market','company_id','isin'])
        z['name']=z['name']+' ('+z.currency+')'
        keys=['market','ticker','name','unit','period_label']
        conflict=z.duplicated(keys,keep=False)
        if conflict.any():st.warning(f'{metric}: {conflict.sum()} observations with ambiguous financial periods omitted from table; retained in download.')
        w,_=safe_pivot(z,keys[:-1])
        missing=universe.loc[~universe.ticker.isin(z.ticker),['market','ticker','name']].assign(unit='Unavailable').set_index(keys[:-1])
        w=pd.concat([w,missing],axis=0)
        st.subheader(metric);st.caption(f'{z.loc[~conflict,"isin"].nunique()}/{len(universe)} holdings with unambiguous published observations. No FX conversion.');st.dataframe(w.reset_index(),hide_index=True,use_container_width=True);st.download_button('Download '+metric+' table',w.reset_index().to_csv(index=False),metric+'-financial-table.csv',key=key+'table_'+metric)
