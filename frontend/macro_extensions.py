"""Additional WEO views. Other IMF sources require verified mappings."""
from frontend.weo_backend import fetch, normalize
from frontend.macro_metrics import debt_stabilizer
import pandas as pd
import plotly.express as px

EXTRA={'PPPPC':'GDP per capita, purchasing power parity (international dollars)','PPPGDP':'GDP, purchasing power parity (billions of international dollars)','LUR':'Unemployment (%)','NID_NGDP':'Investment (% of GDP)','NGSD_NGDP':'Gross national saving (% of GDP)','GGXWDG_NGDP':'Gross government debt (% of GDP)','GGXONLB_NGDP':'Primary fiscal balance (% of GDP)','GGR_NGDP':'Government revenue (% of GDP)','GGX_NGDP':'Government expenditure (% of GDP)'}

def load_extra(codes,years,economies,loader=fetch):
    rows=[];errors=[]
    for code in codes:
        try:rows.extend(normalize(loader(code,economies),code,years,economies))
        except Exception:errors.append(code)
    return rows,errors

def render_extensions(selected,economies,start,end,year,focus):
    import streamlit as st
    st.subheader('Additional macroeconomic intelligence')
    section=st.radio('Research workspace',['Living standards & investment','Sovereign fiscal conditions','External conditions','Trade & supply chain','Commodity intelligence'],key='macro_extension')
    groups={'Living standards & investment':list(EXTRA)[:5],'Sovereign fiscal conditions':list(EXTRA)[5:],'External conditions':['BCA_NGDPD']}
    if section not in groups:
        st.info('Source series mappings and historical coverage have not been verified. No proxy or synthetic observations are displayed.');return
    labels=dict(EXTRA,BCA_NGDPD='Current account (% of GDP)')
    @st.cache_data(ttl=21600)
    def load(codes,years,selected):return load_extra(codes,years,selected)
    rows,errors=load(tuple(groups[section]),tuple(range(start,end+1)),tuple(selected))
    if errors:st.warning('Unavailable indicators: '+', '.join(labels[c] for c in errors))
    if rows:
        df=pd.DataFrame(rows);df['Economy']=df.economy.map(economies)
        for code in groups[section]:
            d=df[df.indicator==code]; latest=d[d.year==year].dropna(subset=['value']).sort_values('value')
            st.markdown('**'+labels[code]+'**')
            if latest.empty:st.info('No observations for comparison year.')
            else:st.plotly_chart(px.bar(latest,x='value',y='Economy',orientation='h',labels={'value':labels[code]},height=max(300,30*len(latest)+90)),use_container_width=True,key='extra_rank_'+code)
            if d.value.notna().any():st.plotly_chart(px.line(d.sort_values('year'),x='year',y='value',color='Economy',labels={'value':labels[code]},markers=True),use_container_width=True,key='extra_trend_'+code)
    if section=='Sovereign fiscal conditions':
        st.markdown('**Illustrative debt stabilization scenario — not an IMF forecast**')
        a,b,c=st.columns(3); debt=a.number_input('Debt (% of GDP)',0.,500.,80.); rate=b.number_input('Effective nominal interest rate (%)',-5.,40.,5.); growth=c.number_input('Nominal GDP growth (%)',-50.,50.,4.)
        st.metric('Debt-stabilizing primary surplus (% of GDP)',f'{debt_stabilizer(debt,rate,growth):.2f}')
        st.caption('Excludes stock-flow adjustments. Inputs are hypothetical and independent of selected country.')
    if section=='External conditions':st.caption('Current account alone does not establish reserve adequacy or currency valuation. BOP, reserves and exchange rate mappings remain pending.')
