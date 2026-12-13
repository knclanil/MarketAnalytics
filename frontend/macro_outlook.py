"""Institutional WEO-style research workspace using live DataMapper values."""
from macro_imf.weo import INDICATORS, ECONOMIES, collect, changes

def render():
    import pandas as pd
    import streamlit as st
    from frontend.wiki import help_topic
    st.title('Global Macroeconomic Outlook')
    st.caption('IMF DataMapper • annual data • latest available snapshot; release vintage not independently confirmed')
    @st.cache_data(ttl=21600,show_spinner='Retrieving IMF indicators…')
    def load(start,end): return collect(list(range(start-1,end+1)))
    a,b=st.columns(2)
    start=a.number_input('First year',1980,2035,2025)
    end=b.number_input('Last year',start,2035,max(start,2027))
    selected=st.multiselect('Economies',list(ECONOMIES),default=list(ECONOMIES),format_func=ECONOMIES.get)
    if not selected: st.info('Select at least one economy.'); return
    rows,errors,retrieved=load(start,end)
    st.caption('Retrieved (UTC): '+retrieved+' | Annual estimates and projections may be revised.')
    for code in errors: st.warning(INDICATORS[code]+': retrieval unavailable; no estimates substituted.')
    df=pd.DataFrame(rows); df=df[df.economy.isin(selected)&df.year.between(start,end)].copy()
    df['Economy']=df.economy.map(ECONOMIES)
    st.subheader('Executive summary')
    for r in changes(rows):
        if r['economy']=='WEOWORLD' and start<=r['year']<=end:
            st.write(f"{r['year']}: {r['regime']} (growth–inflation momentum).")
    st.caption('Prior-release revisions unavailable: DataMapper does not establish historical release identity.')
    st.subheader('Macroeconomic data tables')
    for code,label in INDICATORS.items():
        st.markdown('**'+label+'**')
        table=df[df.indicator==code].pivot(index='Economy',columns='year',values='value')
        st.dataframe(table.style.format('{:,.2f}',na_rep='N/A'),use_container_width=True)
    st.subheader('Growth and inflation divergence')
    for code in ('NGDP_RPCH','PCPIPCH'):
        st.caption(INDICATORS[code]); chart=df[df.indicator==code].pivot(index='year',columns='Economy',values='value').astype(float)
        if chart.notna().any().any(): st.line_chart(chart)
        else: st.info('No verified observations available.')
    regimes=pd.DataFrame(changes(rows)); regimes=regimes[regimes.economy.isin(selected)&regimes.year.between(start,end)].copy(); regimes.economy=regimes.economy.map(ECONOMIES)
    st.dataframe(regimes,hide_index=True)
    st.subheader('Fiscal and external balances')
    st.write('Negative government net lending indicates a deficit. Current account balances reflect saving minus investment. Neither measure alone establishes debt sustainability. Core inflation, policy rates and debt maturity are outside these five series.')
    st.subheader('Scenario risk matrix')
    st.caption('Illustrative analyst scenarios, not IMF probabilities or live risk assessments.')
    st.table(pd.DataFrame([('Energy supply disruption','Downside','Not assessed','High','Input costs and inflation'),('Trade fragmentation','Downside','Not assessed','High','Trade and investment'),('Technology investment reversal','Downside','Not assessed','High','Capital expenditure'),('Sovereign refinancing stress','Downside','Not assessed','High','Credit and fiscal space'),('Productivity acceleration','Upside','Not assessed','High','Potential output')],columns=['Risk','Direction','Likelihood','Conditional impact','Transmission']))
    st.download_button('Download observations',df.to_csv(index=False),'weo_snapshot.csv','text/csv')
    help_topic('26 · IMF World Economic Outlook')
