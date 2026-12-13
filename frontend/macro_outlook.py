"""Visual-first IMF outlook; missing observations remain missing."""
from macro_imf.weo import INDICATORS, ECONOMIES, collect, changes
import pandas as pd
import plotly.graph_objects as go

COLORS = dict(zip(ECONOMIES.values(), ['#668fc5','#a89bc9','#4fa99c','#e4ae68','#879eb0','#c98282','#9cb66d']))
REGIMES = ['Unavailable','Neutral / transition','Goldilocks','Reflation','Stagflationary','Disinflationary slowdown']
REGIME_COLORS = ['#64748b','#a5a5a5','#4fa99c','#e4ae68','#c98282','#879ec9']

def style(fig, height=340):
    fig.update_layout(height=height, margin=dict(l=12,r=18,t=20,b=35), paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',legend=dict(orientation='h',y=-0.25),hovermode='closest')
    return fig

def trend(df, code):
    fig=go.Figure()
    for name, group in df[df.indicator==code].groupby('Economy',sort=False):
        group=group.sort_values('year')
        fig.add_scatter(x=group.year,y=group.value,name=name,mode='lines+markers',connectgaps=False,line=dict(color=COLORS[name],width=2.5),hovertemplate='%{x}: %{y:.2f}<extra>%{fullData.name}</extra>')
    fig.update_xaxes(dtick=1 if df.year.nunique()<12 else None)
    fig.update_yaxes(title=INDICATORS[code])
    return style(fig)

def ranking(df,code,year):
    d=df[(df.indicator==code)&(df.year==year)].dropna(subset=['value']).sort_values('value')
    fig=go.Figure(go.Bar(x=d.value,y=d.Economy,orientation='h',marker_color=[COLORS[n] for n in d.Economy],text=[f'{v:,.1f}' for v in d.value],textposition='auto'))
    fig.update_xaxes(title=INDICATORS[code],zeroline=True)
    return style(fig,max(280,42*len(d)+100))

def regime_grid(regimes,selected,years):
    lookup={(r['economy'],r['year']):r['regime'] for r in regimes}
    labels=[[lookup.get((e,y),'Unavailable') for y in years] for e in selected]
    z=[[REGIMES.index(v) for v in row] for row in labels]
    scale=[]
    for i,c in enumerate(REGIME_COLORS): scale.extend([[i/6,c],[(i+1)/6,c]])
    fig=go.Figure(go.Heatmap(x=years,y=[ECONOMIES[e] for e in selected],z=z,zmin=-.5,zmax=5.5,colorscale=scale,showscale=False,text=labels,hovertemplate='%{y} · %{x}<br>%{text}<extra></extra>',xgap=3,ygap=3))
    fig.update_yaxes(autorange='reversed'); fig.update_xaxes(type='category')
    return style(fig,max(250,40*len(selected)+90))

def render():
    import streamlit as st
    from frontend.wiki import help_topic
    st.title('Global Macroeconomic Outlook')
    st.caption('IMF World Economic Outlook • annual DataMapper snapshot • release vintage not verified')
    @st.cache_data(ttl=21600,show_spinner='Retrieving IMF indicators…')
    def load(start,end): return collect(list(range(start-1,end+1)))
    a,b,c=st.columns(3)
    start=a.number_input('First year',1980,2035,2025)
    end=b.number_input('Last year',start,2035,max(start,2027))
    year=c.selectbox('Comparison year',list(range(start,end+1)),index=min(1,end-start))
    selected=st.multiselect('Compare economies',list(ECONOMIES),default=list(ECONOMIES),format_func=ECONOMIES.get)
    if not selected: st.info('Select at least one economy.'); return
    rows,errors,retrieved=load(start,end)
    df=pd.DataFrame(rows); df=df[df.economy.isin(selected)&df.year.between(start,end)].copy(); df['Economy']=df.economy.map(ECONOMIES)
    regimes=changes(rows)
    focus=st.selectbox('Economy in focus',selected,format_func=ECONOMIES.get)
    st.subheader(f'{ECONOMIES[focus]} · {year} at a glance')
    lookup={(r['economy'],r['year'],r['indicator']):r['value'] for r in rows}
    for codes in [list(INDICATORS)[:3],list(INDICATORS)[3:]]:
        for col,code in zip(st.columns(len(codes)),codes):
            v=lookup.get((focus,year,code)); prev=lookup.get((focus,year-1,code)); delta=None if v is None or prev is None or code=='NGDPD' else f'{v-prev:+.2f} pp vs prior year'
            col.metric(INDICATORS[code], 'N/A' if v is None else f'{v:,.2f}',delta,delta_color='off')
    r=next(r for r in regimes if r['economy']==focus and r['year']==year)
    st.info(f"Economic regime: {r['regime']}. Classification uses changes in annual growth and inflation, not their levels. Forecast-implied states are not observed outcomes.")
    st.caption(f"Data coverage: {df.value.notna().sum()} / {len(df)} selected observations. Retrieved UTC: {retrieved}")
    for code in errors: st.warning(INDICATORS[code]+': retrieval unavailable; no estimates substituted.')
    def show(fig,key):
        if not len(fig.data) or all(len(t.y)==0 for t in fig.data): st.info('No observations available for this view.')
        else: st.plotly_chart(fig,use_container_width=True,key=key)
    def visual(code,kind):
        d=df[df.indicator==code]; d=d[d.year==year] if kind=='rank' else d
        if not d.value.notna().any(): st.info(INDICATORS[code]+': no available observations.'); return
        show(ranking(df,code,year) if kind=='rank' else trend(df,code),code+kind)
    growth,inflation,balances,cycle,risk=st.tabs(['Growth & economic size','Inflation','Fiscal & external balances','Economic regimes','Risks & data quality'])
    with growth:
        st.subheader('Which economies are growing fastest?'); visual('NGDP_RPCH','rank')
        st.subheader('How is growth changing?'); visual('NGDP_RPCH','trend')
        st.subheader('Economic size in current US dollars'); visual('NGDPD','rank'); visual('NGDPD','trend')
        st.caption('World and regional aggregates overlap with countries; do not sum these bars.')
    with inflation:
        st.subheader('Where is inflation highest?'); visual('PCPIPCH','rank'); visual('PCPIPCH','trend')
        st.caption('Lower inflation means slower price increases, not necessarily falling prices. Core inflation and policy rates are not included.')
    with balances:
        for code,title in [('GGXCNL_NGDP','Government surplus or deficit'),('BCA_NGDPD','External surplus or deficit')]:
            st.subheader(title); visual(code,'rank'); visual(code,'trend')
        st.caption('Negative values indicate deficits. Fiscal balances alone do not establish debt sustainability. World current account may reflect statistical discrepancies.')
    with cycle:
        st.subheader('Economic regime timeline'); show(regime_grid(regimes,selected,list(range(start,end+1))),'regime_grid')
        st.markdown(' · '.join(f'<span style="color:{color}">●</span> {label}' for label,color in zip(REGIMES,REGIME_COLORS)),unsafe_allow_html=True)
        st.caption('Goldilocks: growth rising, inflation falling. Reflation: both rising. Stagflationary: growth falling, inflation rising. Disinflationary slowdown: both falling. Changes below 0.1 percentage point are neutral.')
    with risk:
        st.subheader('Scenario watchlist'); st.caption('Illustrative scenarios; likelihood not assessed. Conditional impact may be high; not IMF probabilities.')
        for title,direction,channel in [('Energy supply disruption','Downside','Input costs and inflation'),('Trade fragmentation','Downside','Trade and investment'),('Technology investment reversal','Downside','Capital expenditure'),('Sovereign refinancing stress','Downside','Credit and fiscal space'),('Productivity acceleration','Upside','Potential output')]:
            st.markdown(f'**{title} · {direction}** — {channel}')
        st.subheader('Observation coverage by indicator')
        coverage=df.groupby('indicator').value.agg(['count','size'])
        for code,row in coverage.iterrows(): st.progress(float(row['count']/row['size']),text=f"{INDICATORS[code]}: {row['count']}/{row['size']}")
        st.caption('Release revisions and point-in-time forecasts are not verified. India follows IMF reporting conventions.')
    with st.expander('Underlying observations (optional)'):
        st.dataframe(df[['Economy','year','indicator','value']],hide_index=True)
        st.download_button('Download observations',df.to_csv(index=False),'weo_snapshot.csv','text/csv')
    help_topic('26 · IMF World Economic Outlook')
