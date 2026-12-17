"""Compact market dashboard; strict registry, independent absolute and relative analytics."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from data import Reader
from frontend.rrg_visual import add_trail
from rotation.leadership import returns,PERIODS
from rotation.dashboard_model import universe,BENCH,historical,rrg
from rotation.calendar_filters import OPTIONS,resolve
from rotation.asset_registry import group,PALETTE
from rotation.coverage import quilt_rows,shared_global_prices,rotation_status
from plotly.colors import qualitative
from frontend.responsive import CSS,shade
from rotation.hierarchy import classes as asset_classes, subcategories, level, exposures_level, quadrant, unique_colors, PALETTE as ROTATION_COLORS
from frontend.design_system import configure_charts, style_chart, metric_ribbon
st.set_page_config(page_title='MarketAnalytics',layout='wide',initial_sidebar_state='collapsed')
configure_charts()
st.markdown(CSS,unsafe_allow_html=True)
@st.cache_resource
def reader(repo,token,local):return Reader(repo,token,local)
def secret(k,d):
    try:return st.secrets.get(k,d)
    except (FileNotFoundError,KeyError):return d
st.markdown('### MarketAnalytics')
with st.container(key='main_navigation'):
    scope=st.segmented_control('Market',['Global','USA','India','Investment Intelligence','Macro Outlook','Economic Research','Wiki'],default='Global',key='market_navigation',label_visibility='collapsed')
with st.sidebar:
    st.header('Market navigation')
    for market in ['Global','USA','India','Investment Intelligence','Macro Outlook','Economic Research','Wiki']:
        st.button(market, key='nav_'+market, use_container_width=True, disabled=scope==market, on_click=lambda m=market: st.session_state.update(market_navigation=m))
if scope is None:st.info('Select a market or research workspace.');st.stop()
if scope=='Investment Intelligence':
    from frontend.investment import render
    render(reader(secret('DASHBOARD_REPO','knclanil/MarketAnalytics'),secret('DASHBOARD_TOKEN',''),os.getenv('INVESTMENT_LOCAL','')))
    st.stop()
if scope=='Macro Outlook':
    from frontend.macro_outlook import render
    render()
    st.stop()
if scope=='Economic Research':
    from frontend.economic_research import render
    render(secret('DASHBOARD_REPO','knclanil/MarketAnalytics'),secret('DASHBOARD_TOKEN',''))
    st.stop()
if scope=='Wiki':
    st.title('Analytical Wiki')
    from frontend.wiki import render_wiki
    render_wiki()
    from frontend.wiki_company_links import render as render_company_links
    try:
        directory_reader = reader(secret('DASHBOARD_REPO','knclanil/MarketAnalytics'),secret('DASHBOARD_TOKEN',''),os.getenv('DASHBOARD_LOCAL',''))
        directory_ref, directory_manifest = directory_reader.manifest()
    except Exception:
        st.info('Published company directory unavailable.')
    else:
        render_company_links(directory_reader, directory_ref, directory_manifest)
    for market in BENCH:
        st.subheader(market)
        st.dataframe(pd.DataFrame([{'Category':c,'Exposure':n,'Source identifier':t} for c in (['country','asset','sector','factor'] if market=='Global' else ['asset','sector','factor']) for t,n in universe(market,c).items()]),hide_index=True)
    st.subheader('Published instrument completeness')
    try:
        ar=reader(secret('DASHBOARD_REPO','knclanil/MarketAnalytics'),secret('DASHBOARD_TOKEN',''),os.getenv('DASHBOARD_LOCAL','')); af,am=ar.manifest()
        if am.get('instrument_audit'):
            audit=ar.read(af,am,am['instrument_audit'])
            st.dataframe(audit,hide_index=True,use_container_width=True)
            st.download_button('Download coverage audit',audit.to_csv(index=False),'instrument_completeness.csv','text/csv')
        else:st.info('Coverage audit requires a new publication.')
    except Exception:st.info('Published coverage audit unavailable.')
    st.stop()
cat=st.segmented_control('Rotation',['country','asset','sector','factor','holdings','correlation'] if scope=='Global' else ['asset','sector','factor','holdings','flow','attribution','correlation'],format_func=lambda x:'Correlation & Relationships' if x=='correlation' else 'Leadership & Attribution' if x=='attribution' else 'Money Flow' if x=='flow' else 'Holdings Intelligence' if x=='holdings' else x.title()+' Rotation',default='country' if scope=='Global' else 'asset',key=scope+'rotation',label_visibility='collapsed')
if cat is None:st.stop()
st.title(f'{scope} · '+ {'holdings':'Holdings Intelligence','flow':'Money Flow','attribution':'Leadership & Attribution','correlation':'Correlation & Relationships'}.get(cat,cat.title()+' Rotation'))
key=scope+':'+cat+':'
try:
    r=reader(secret('DASHBOARD_REPO','knclanil/MarketAnalytics'),secret('DASHBOARD_TOKEN',''),os.getenv('DASHBOARD_LOCAL',''));ref,m=r.manifest()
    if cat=='correlation':
        from frontend.correlation import render
        render(r,ref,m,scope);st.stop()
    if cat=='attribution':
        from frontend.attribution import render
        render(r,ref,m,scope);st.stop()
    if cat=='flow':
        from frontend.money_flow import render
        render(r,ref,m,scope);st.stop()
    if cat=='holdings':
        from frontend.india_holdings import render
        render(r,ref,m,scope);st.stop()
    paths=sorted(k for k in m['files'] if k.startswith(f'{scope}/{cat}/daily-'))
    if not paths:st.warning('No published history for this category. Republish warehouse data.');st.stop()
    d=pd.concat([r.read(ref,m,k,columns=["date","ticker","price"],optional_columns=["benchmark_price"]) for k in paths],ignore_index=True)
except Exception as e:st.error(str(e));st.stop()
labels=universe(scope,cat);d['date']=pd.to_datetime(d.date,errors='coerce');d['price']=pd.to_numeric(d.price,errors='coerce');d=d.dropna(subset=['date','ticker']);raw=d.pivot_table(index='date',columns='ticker',values='price',aggfunc='last').sort_index();
# Shared USD instruments may already be present in the USA asset partition of the same immutable snapshot.
recovered=[]
if scope=='Global' and cat=='asset' and m.get('independent_prices'):
    try:
        shared_paths=sorted(k for k in m['files'] if k.startswith('USA/asset/daily-'))
        if shared_paths:
            sd=pd.concat([r.read(ref,m,k,columns=["date","ticker","price"]) for k in shared_paths],ignore_index=True)
            sd['date']=pd.to_datetime(sd.date,errors='coerce');sd['price']=pd.to_numeric(sd.price,errors='coerce')
            other=sd.pivot_table(index='date',columns='ticker',values='price',aggfunc='last').where(lambda x:x>0)
            before=raw.reindex(columns=list(labels)).count()
            raw=shared_global_prices(raw,other,labels)
            recovered=[labels[t] for t in labels if raw.reindex(columns=list(labels))[t].count()>before[t]]
    except Exception as exc:st.warning(f'Shared USD history unavailable: {exc}')
p=raw.reindex(columns=list(labels));p=p.where(p>0)

if p.dropna(how='all').empty:st.warning('No mapped exposures have usable prices. Republish or check source coverage.');st.stop()
end=p.dropna(how='all').index.max();first=p.dropna(how='all').index.min()

if r.warning:st.warning(r.warning)
if not m.get('independent_prices'):st.warning('Legacy snapshot: republish independent prices.')
# Durable state survives widget cleanup when navigating.
def saved(widget, label, name, *args, **kwargs):
    store='pref:'+name; w='widget:'+name
    if w not in st.session_state and store in st.session_state:
        previous=st.session_state[store]
        if not args or not isinstance(args[0],list) or (isinstance(previous,list) and all(x in args[0] for x in previous)) or previous in args[0]:st.session_state[w]=previous
    def save():st.session_state[store]=st.session_state[w]
    value=widget(label,*args,key=w,on_change=save,**kwargs)
    st.session_state[store]=value
    return value
# Reserve toolbar slots before computing analytics; later widgets render in these slots.
with st.container(key='compact_filters'):
    date_col, rank_col, bench_col, selection_col, advanced_col = st.columns([1.1,.8,1.2,1.1,1])
    advanced = advanced_col.popover('Advanced filters',use_container_width=True)
    hierarchy_col = filter_col = highlight_col = settings_col = advanced
    summary_slot=st.empty()
with date_col:
    window=saved(st.selectbox,'Date range','time:window',OPTIONS,index=OPTIONS.index("Last 1 Month"))
with advanced:
    endpoint=saved(st.selectbox,'As-of date','time:endpoint',['Latest available','Historical date'])
    if endpoint=='Historical date':end=min(end,pd.Timestamp(saved(st.date_input,'Historical as-of','time:asof',value=end.date())))
    kwargs={}
    if window=='Custom Relative':
        kwargs['n']=saved(st.number_input,'Number','time:n',min_value=1,max_value=120,value=1)
        kwargs['unit']=saved(st.selectbox,'Units','time:unit',['days','weeks','months','quarters','years'],index=2)
    if window=='Custom Absolute':
        kwargs['start']=saved(st.date_input,'History start','time:start',value=(end-pd.DateOffset(years=1)).date())
        kwargs['finish']=saved(st.date_input,'History end','time:finish',value=end.date())
rank_menu=advanced
with rank_col:
    period=saved(st.selectbox,'Ranking period','time:period',list(PERIODS),index=list(PERIODS).index("1M"))
with advanced:
    display=saved(st.selectbox,'Display mode','time:display',['Auto','Dashboard','Focus','Stacked','Expanded'])
    reset=st.button('Reset time filters')
if reset:
    for k in list(st.session_state):
        if k.startswith(('pref:time:','widget:time:')) or (k.startswith(('pref:','widget:')) and k.endswith(':group_rotation')):del st.session_state[k]
    st.rerun()
start,end=resolve(window,end,first,**kwargs)
if start>end:st.warning('Start must precede end.');st.stop()
if start<first:st.warning('Requested range begins before published history; some returns are unavailable.')
hierarchy_text=scope+" / "+cat.title()
source_labels,source_p=labels,p
proxy={t:t for t in labels}
if cat=='asset':
    with advanced:
        cls=saved(st.selectbox,'Asset class',key+'drill_class',['All exposures','All asset classes']+asset_classes(scope,labels))
        sub=None
        if cls not in ('All asset classes','All exposures'):
            sub=saved(st.selectbox,'Subcategory (optional)',key+'direct_sub:'+cls,['All exposures']+subcategories(scope,labels,cls))
    hierarchy_text=' / '.join([scope+' Assets',cls]+([sub] if sub and sub!='All exposures' else []))
    if cls=='All asset classes':labels,p,proxy=level(scope,labels,p)
    elif cls=='All exposures':labels,p,proxy=exposures_level(scope,labels,p)
    elif sub=='All exposures':labels,p,proxy=exposures_level(scope,labels,p,cls)
    else:labels,p,proxy=level(scope,labels,p,cls,sub)
    if not labels:st.info('No registered instruments for this subcategory.');st.stop()
    key+=cls+':'+str(sub)+':'
with rank_menu:
    ascending=saved(st.toggle,'Lowest first',key+'sort')
    show_unavailable=saved(st.toggle,'Show unavailable quilt rows',key+'quilt_missing',value=False)
    group_rotation=saved(st.toggle,'Group ranking by rotation',key+'group_rotation',value=True)
with selection_col.popover('Exposures',use_container_width=True):
    chosen=saved(st.multiselect,'Search and select exposures',key+'selection',list(labels),default=list(labels),format_func=labels.get)
highlight_menu=advanced
with highlight_menu:
    focus=saved(st.multiselect,'Highlight exposures',key+'rrg_focus',list(labels),format_func=labels.get)
    focus=[t for t in focus if t in chosen]
if not chosen:st.info('Select at least one exposure.');st.stop()
q=returns(p,end).loc[chosen].sort_values(period,ascending=ascending,na_position='last')

# Read benchmark candidates from the market asset snapshot, not only the current category.
market_prices=raw.copy()
if cat!='asset':
    asset_paths=sorted(k for k in m['files'] if k.startswith(f'{scope}/asset/daily-'))
    if asset_paths:
        ad=pd.concat([r.read(ref,m,k,columns=["date","ticker","price"]) for k in asset_paths],ignore_index=True)
        ad['date']=pd.to_datetime(ad.date);ad['price']=pd.to_numeric(ad.price,errors='coerce')
        market_prices=market_prices.combine_first(ad.pivot_table(index='date',columns='ticker',values='price',aggfunc='last'))
benchmark_id,benchmark_name=BENCH[scope]
candidates={'Global':['VT','ACWI'],'USA':['VTI','ITOT','SPY'],'India':['NIFTY_TOTAL_MARKET','NIFTY_500']}[scope]
series={t:market_prices[t].dropna() for t in candidates if t in market_prices and market_prices[t].count()>1}
if 'benchmark_price' in d and benchmark_id not in series:
    series[benchmark_id]=d.assign(benchmark_price=pd.to_numeric(d.benchmark_price,errors='coerce')).groupby('date').benchmark_price.first().dropna()
series={t:v for t,v in series.items() if len(v)>1}
benchmark=pd.Series(dtype=float)
choice=None
with bench_col:
    if series:
        opts=[t for t in candidates if t in series]+[t for t in series if t not in candidates]
        choice=saved(st.selectbox,'Comparison benchmark',scope+':bench',opts,format_func=lambda t:universe(scope,'asset').get(t,benchmark_name if t==benchmark_id else t))
        benchmark=series[choice];benchmark_name=universe(scope,'asset').get(choice,benchmark_name)
    if not series:st.info('No benchmark available')
panels=['Market Leadership','Return Quilt','Relative Rotation Graph','Historical Performance']

height=620 if display=='Expanded' else 440
with advanced:
    active=saved(st.selectbox,'Focus chart',key+'panel',panels) if display in ('Focus','Expanded') else None
    freq=saved(st.selectbox,'RRG frequency','time:freq',['Weekly','Daily','Monthly'])
    trail=saved(st.number_input,'Trail observations','time:trail',min_value=4,max_value=260,value=8)
    mode=saved(st.selectbox,'Historical view','time:mode',['Relative Performance','Absolute Performance','Excess Return','Historical Rank'])
    rrg_mode=saved(st.selectbox,'Rotation display','time:rrg_mode',['Current position','Selected trails','Full rotation'])
    history_all=saved(st.toggle,'Show all historical series','time:history_all',value=False)
    all_bars=saved(st.toggle,'Show all ranked exposures','time:all_bars',value=False)
    arrows=saved(st.toggle,'Directional arrows','time:arrows',value=True)
    legends=saved(st.toggle,'Show chart legends','time:legends',value=False)
    color_mode=saved(st.selectbox,'Color by','time:color_mode',['Rotation Quadrant','Unique Exposure'])
frequency,n,lag={'Weekly':('W-FRI',12,4),'Daily':('Daily',63,21),'Monthly':('ME',3,1)}[freq]
rotations={t:rotation_status(p[t],benchmark,start,end,frequency,n,lag,trail) for t in chosen}
statuses={t:quadrant(z.rs.iloc[-1],z.rm.iloc[-1]) if not z.empty else 'Unavailable' for t,(z,reason) in rotations.items()}
for t in chosen:
    if proxy[t]==choice and choice is not None and not benchmark.loc[start:end].empty:statuses[t]='Neutral'
unique=unique_colors(labels)
quadrants=list(ROTATION_COLORS)
summary_slot.caption(f'{hierarchy_text} · {start.date()} – {end.date()} · Rank {period} · {benchmark_name} · {q[period].notna().sum()}/{len(chosen)} returns · Prices as of {end.date()} | '+ ' · '.join(f'{k}: {list(statuses.values()).count(k)}' for k in quadrants))
with highlight_menu:
    highlighted=saved(st.multiselect,'Highlight quadrants',key+'quadrants',quadrants)
focus=list(set(focus)|{t for t in chosen if statuses[t] in highlighted})
if group_rotation:q=q.loc[sorted(q.index,key=lambda t:quadrants.index(statuses[t]))]
def color(t):return ROTATION_COLORS[statuses[t]] if color_mode=='Rotation Quadrant' else unique[t]
def line_style(t):return dict(color=color(t),width=3 if t in focus else 1.5)
def opacity(t):return 1 if not focus or t in focus else .16
latest=p.apply(lambda s:s.last_valid_index()); stale=latest.map(lambda x:pd.notna(x) and (pd.Timestamp.today().normalize()-x).days>7)


valid=q[period].dropna()
metric_ribbon(st,[('Leading exposure',labels[valid.idxmax()] if len(valid) else '—',f'{valid.max():+.2%}' if len(valid) else None),('Median return',f'{valid.median():+.2%}' if len(valid) else '—',None),('Positive breadth',f'{valid.gt(0).mean():.1%}' if len(valid) else '—',None),('Return coverage',f'{len(valid)} / {len(chosen)}',None)])

def show(f,title):
    f.update_layout(title=title,height=height,margin=dict(l=24,r=24,t=48,b=42),showlegend=legends or title.startswith('Historical'),legend=dict(font=dict(size=12),orientation='h',y=-.18),autosize=True)
    with st.container(border=True):
        st.plotly_chart(style_chart(f, unified=title.startswith('Historical')),use_container_width=True,key=key+title)
ranked=q[period].dropna().sort_values(ascending=ascending)
bar_ids=list(q[period].dropna().index) if all_bars else [t for t in q.index if t in ranked.head(10).index]
if active=='Market Leadership':bar_ids=list(q[period].dropna().index)
if all_bars or active=='Market Leadership':height=max(height,26*len(bar_ids)+110)
left,right=st.columns([1,1]) if display in ('Auto','Dashboard') else (st.container(),st.container())
with left:
    if active is None or active=='Market Leadership':
        v=q.loc[bar_ids,period]*100
        f=go.Figure(go.Bar(x=v,y=[labels[t] for t in v.index],orientation='h',marker_color=['#52769A' if x>=0 else '#BC7171' for x in v],text=[f'{x:+.2f}%' for x in v],textposition='outside',cliponaxis=False,customdata=[statuses[t] for t in v.index],hovertemplate='%{y}<br>Return: %{x:+.2f}%<br>Rotation: %{customdata}<extra></extra>'))
        f.update_yaxes(autorange='reversed',tickfont=dict(size=12));f.update_xaxes(ticksuffix='%',zeroline=True,zerolinecolor='#64748B')
        if len(v):
            lo=min(0,v.min());hi=max(0,v.max());pad=max((hi-lo)*.17,1);f.update_xaxes(range=[lo-pad,hi+pad])
        if all_bars or active=='Market Leadership':
            # Keep the paired rotation card at the same height; full list is also in the matrix.
            f.update_layout(bargap=.15)
        show(f,f'Market Leadership · {period}')
with right:
    if active is None or active=='Relative Rotation Graph':
        f=go.Figure();frequency,n,lag={'Weekly':('W-FRI',12,4),'Daily':('Daily',63,21),'Monthly':('ME',3,1)}[freq];missing=[]
        for t in chosen:
            z,reason=rotations[t]
            if proxy[t]==choice and choice is not None and not benchmark.loc[start:end].dropna().empty:
                f.add_scatter(x=[100],y=[100],mode='markers+text',text=['Benchmark'],textposition='bottom center',name=benchmark_name+' (benchmark)',marker=dict(symbol='diamond',size=13,color='#475569'),hovertemplate=benchmark_name+' — neutral (100, 100)<extra></extra>')
                continue
            if z.empty:missing.append({'Exposure':labels[t],'Reason':reason});continue
            if rrg_mode=='Current position' or (rrg_mode=='Selected trails' and t not in focus):
                f.add_scatter(x=[z.rs.iloc[-1]],y=[z.rm.iloc[-1]],mode='markers',name=labels[t],marker=dict(size=11,color=color(t)),hovertemplate='%{fullData.name}<br>RS %{x:.2f}<br>RM %{y:.2f}<extra></extra>')
                continue
            add_trail(f,z,labels[t],list(labels).index(t),t in focus,bool(focus),color=color(t),arrows=arrows,rotation_colors=color_mode=='Rotation Quadrant')
        if choice not in [proxy[t] for t in chosen] and not benchmark.loc[start:end].dropna().empty:
            f.add_scatter(x=[100],y=[100],mode='markers+text',text=['Benchmark'],textposition='bottom center',name=benchmark_name+' (benchmark)',marker=dict(symbol='diamond',size=13,color='#475569'))
        f.update_xaxes(rangemode='normal');

        f.add_vline(x=100,line_dash='dash');f.add_hline(y=100,line_dash='dash');f.update_xaxes(title='Relative Strength');f.update_yaxes(title='Relative Momentum')
        for x,y,text in [(0,1,'Improving'),(1,1,'Leading'),(0,0,'Lagging'),(1,0,'Weakening')]:f.add_annotation(x=x,y=y,xref='paper',yref='paper',text=text,showarrow=False,xanchor='left' if x==0 else 'right',yanchor='top' if y==1 else 'bottom')
        show(f,'Relative Rotation Graph · '+rrg_mode)
        st.caption('Leading · Improving · Weakening · Lagging — rotation status is independent of absolute return.')
        if missing:
            with st.expander(f'{len(missing)} exposures lack RRG history — reasons'):
                st.dataframe(pd.DataFrame(missing),hide_index=True,use_container_width=True)
if active is None:
    matrix_tab,history_tab,raw_tab=st.tabs(['Performance Matrix','Historical Performance','Raw Data & Signals'])
else:
    matrix_tab=history_tab=raw_tab=st.container()
with matrix_tab:
    if active is None or active=='Return Quilt':
        with st.container(border=True):
            st.markdown('**Multi-period Performance Matrix (%)**')
            visible=quilt_rows(q,show_unavailable);table=visible.rename(index=labels)*100
            table.insert(0,'Rotation status',[statuses[t] for t in visible.index])
            st.dataframe(table.style.format('{:+.2f}%',subset=list(PERIODS),na_rep='—').map(lambda v:'background-color: #E7F2EC; color: #166534' if pd.notna(v) and v>0 else 'background-color: #F8E9E9; color: #991B1B' if pd.notna(v) and v<0 else '',subset=list(PERIODS)),height=min(780,38*(len(table)+1)),use_container_width=True,key=key+'quilt')
            st.download_button('Download performance matrix',table.to_csv(),file_name='performance-matrix.csv',key=key+'matrix_export')
with raw_tab:
    if active is None:
        st.dataframe(pd.DataFrame({'Exposure':[labels[t] for t in q.index],'Rotation':[statuses[t] for t in q.index],'Ranking return (%)':q[period].values*100}),hide_index=True,use_container_width=True)
with history_tab:
    if active is None or active=='Historical Performance':
        f=go.Figure()
        if mode=='Historical Rank':
            dates=pd.date_range(start,end,freq='W-FRI');ranks=pd.DataFrame({dt:returns(p,dt)[period].rank(ascending=False,method='min') for dt in dates}).T
            for t in (chosen if history_all else (focus or list(ranked.head(5).index))):
                if t in ranks:f.add_scatter(x=ranks.index,y=ranks[t],name=labels[t],mode='lines',line=line_style(t),opacity=opacity(t))
            f.update_yaxes(autorange='reversed')
        elif not benchmark.empty:
            for t in (chosen if history_all else (focus or list(ranked.head(5).index))):
                z=historical(p[t],benchmark,start,end,mode)
                if z.empty:continue
                f.add_scatter(x=z.index,y=z[{'Relative Performance':'relative','Absolute Performance':'p','Excess Return':'excess'}[mode]],name=labels[t],mode='lines',line=line_style(t),opacity=opacity(t))
                if mode=='Absolute Performance' and t in focus:
                    f.add_scatter(x=z.index,y=z.b,name=benchmark_name+' vs '+labels[t],mode='lines',line=dict(color=color(t),dash='dot'),showlegend=False)
            if mode!='Absolute Performance':f.add_hline(y=100 if mode=='Relative Performance' else 0,line_dash='dash',line_color='#475569')
            else:
                z=benchmark.loc[start:end].dropna();
                if len(z):f.add_scatter(x=z.index,y=z/z.iloc[0]*100,name=benchmark_name,line=dict(color='#475569',dash='dash'))
        if mode=='Absolute Performance':st.caption('Pairwise start dates may differ; dotted benchmark lines match highlighted exposures. Slate dashed line uses the benchmark’s first available date.')
        show(f,'Historical Performance vs. Benchmark' if mode!='Historical Rank' else 'Historical Leadership Rank')
if benchmark.empty:st.warning('Comparison benchmark unavailable. Relative charts require publication of benchmark components; absolute returns remain available.')
if cat in ('sector','factor') and scope != 'Global':
    with st.expander('Sector × Factor exposure', expanded=False):
        from frontend.exposure import render as render_exposure
        render_exposure(r,ref,m,scope,cat)
with st.expander('Source instruments and coverage'):
    st.caption(f'Published: {m.get("published_at","Unknown")} · {latest.isna().sum()} missing · {stale.sum()} older than 7 calendar days · Mixed return bases')
    st.caption(f'{q[period].notna().sum()} / {len(chosen)} selected exposures have returns · {len(set(raw.columns)-set(source_labels))} out-of-registry identifiers excluded')
    if recovered:st.caption('Recovered same-ticker USD history: '+', '.join(recovered))
    if not benchmark.empty:st.caption(f'Benchmark coverage: {benchmark.index.min().date()} – {benchmark.index.max().date()}')
    if cat=='asset':
        st.dataframe(pd.DataFrame([{'Level':n,'Representative':proxy[t] or 'Not established','Observations':int(p[t].count())} for t,n in labels.items()]),hide_index=True,use_container_width=True)
    st.dataframe(pd.DataFrame([{'Exposure':n,'Source identifier':t,'Asset class':group(scope,t)[0] if cat=='asset' else cat,'Subcategory':group(scope,t)[1] if cat=='asset' else '', 'Observations':int(source_p[t].count()),'Latest':source_p[t].last_valid_index(), 'Return periods available':int(q.loc[t].notna().sum()) if t in q.index else None, 'Coverage status':'No published prices' if source_p[t].dropna().empty else 'No returns at selected date' if t in q.index and q.loc[t].isna().all() else 'Price history available'} for t,n in source_labels.items()]),hide_index=True)
