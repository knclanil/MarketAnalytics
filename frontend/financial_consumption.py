"""Shared observation selection and display contract for India research."""
import io
import pandas as pd

KEY=['market','company_id','isin','source','scope','currency','frequency','period_end','statement','metric','unit']

def normalize(data):
    x=data.copy(); x['market']='India'; x['company_id']=x.company_id.astype(str)
    x['period_end']=pd.to_datetime(x.period_end,errors='coerce').dt.strftime('%Y-%m-%d')
    x['value']=pd.to_numeric(x.value,errors='coerce')
    x=x.dropna(subset=KEY+['value']).drop_duplicates(KEY+['value'])
    return x.loc[~x.duplicated(KEY,keep=False),KEY+['value']]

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
                        z=x[keys+[k]].rename(columns={k:'value'}).copy()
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
    currency=a.selectbox('Reporting currency',currencies,format_func=lambda v:f'{v} — {x.loc[x.currency.eq(v),"isin"].nunique()} companies',key=key+'currency');x=x[x.currency.eq(currency)]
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
    opts=list(x[['metric','unit']].drop_duplicates().itertuples(index=False,name=None));opts.sort(key=lambda k:(k[0].lower() not in ['total revenue','gross profit margin'], -x.loc[x.metric.eq(k[0]),'isin'].nunique(),k))
    if company:chosen=opts
    else:chosen=st.multiselect('Financial metrics',opts,default=opts[:1],format_func=lambda k:f'{k[0]} ({k[1]})',key=key+'metrics')
    if not chosen:return
    x=x.merge(pd.DataFrame(chosen,columns=['metric','unit']),on=['metric','unit']);x=display(x,scale)
    if x.empty:return
    st.download_button('Download observations with financial metadata',x.to_csv(index=False),'financial-observations.csv',key=key+'download')
    if company:
        w=x.pivot(index=['metric','unit'],columns='period_end',values='value').sort_index(axis=1,ascending=False);st.dataframe(w,use_container_width=True);return
    base=universe.set_index(['market','ticker','name']).index
    for (metric,unit),z in x.groupby(['metric','unit']):
        z=z.merge(universe.dropna(subset=['company_id','isin']).assign(company_id=lambda u:u.company_id.astype(str)),on=['market','company_id','isin'])
        w=z.pivot(index=['market','ticker','name'],columns='period_end',values='value').reindex(base).sort_index(axis=1,ascending=False)
        st.subheader(metric);st.caption(f'{unit} • {w.notna().any(axis=1).sum()}/{len(w)} holdings • {w.notna().sum().sum()}/{w.size} published cells. Blank is unavailable in selected source, scope and currency.');st.dataframe(w.reset_index(),hide_index=True,use_container_width=True)
