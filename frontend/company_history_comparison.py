"""Comparison history retains the exact ticker/peer relationship."""
import plotly.express as px
import pandas as pd


def comparison_history(history, relationships):
    keys=relationships[['ticker','group','name']].drop_duplicates(['ticker','group'])
    q=history.merge(keys,on=['ticker','group'],how='inner',validate='many_to_one').sort_values('Date')
    q['Company / peer']=q['name'].astype(str)+' ('+q.ticker.astype(str)+') · '+q.group.astype(str)
    return q


def comparison_chart(q, mode):
    colors=['#334155','#52769A','#0F766E','#A16207','#7C7199','#BC7171','#64748B']
    if mode=='Grouped bars':
        fig=px.bar(q,x='Date',y='Percentile',color='Company / peer',barmode='group',color_discrete_sequence=colors)
    else:
        fig=px.line(q,x='Date',y='Percentile',color='Company / peer',markers=True,color_discrete_sequence=colors)
    fig.update_traces(hovertemplate='%{y:.1f}<extra>%{fullData.name}</extra>')
    fig.update_yaxes(range=[0,100],title='Peer percentile',gridcolor='#E2E8F0')
    fig.update_xaxes(title=None,showgrid=False)
    fig.update_layout(template='plotly_white',height=440,paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',hovermode='x unified',legend=dict(orientation='h',y=-0.2,title=None),margin=dict(l=15,r=15,t=15,b=90))
    return fig
