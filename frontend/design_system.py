"""Shared Slate presentation primitives; no financial calculation changes."""
import plotly.io as pio
import plotly.graph_objects as go

SLATE=['#334155','#64748B','#52769A','#8299B0','#0F766E','#A16207','#7C7199','#94A3B8']

def configure_charts():
    pio.templates['market_slate']=go.layout.Template(layout=dict(
        paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
        colorway=SLATE,font=dict(family='Inter, Arial, sans-serif',color='#334155',size=12),
        xaxis=dict(showgrid=False,automargin=True),yaxis=dict(gridcolor='#E2E8F0',automargin=True,zerolinecolor='#94A3B8'),
        margin=dict(l=20,r=20,t=40,b=30)))
    pio.templates.default='plotly_white+market_slate'

def style_chart(fig, unified=False):
    fig.update_layout(template='plotly_white+market_slate',paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(color='#334155',size=13,family='Arial, sans-serif'))
    fig.update_xaxes(showgrid=False,automargin=True)
    fig.update_yaxes(gridcolor="#E2E8F0",automargin=True)
    if unified: fig.update_layout(hovermode='x unified')
    return fig

def metric_ribbon(st, items):
    with st.container(key='kpi_ribbon'):
        for col,(label,value,delta) in zip(st.columns(4),items):
            with col:
                with st.container(border=True):
                    st.metric(label,value,delta)
