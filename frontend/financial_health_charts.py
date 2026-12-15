"""Comparison-first financial charts; missing observations are never zero-filled."""
import plotly.graph_objects as go

PALETTE = ['#397C89', '#6375A6', '#B8874C', '#758D68', '#A66C82', '#577DAB', '#8D8174', '#7C7199']


def grouped_bars(wide, label, unit, companies, bounds=None, decimals=2):
    periods = sorted(wide.columns, key=lambda p: int(p[2:]) if str(p).startswith('FY') else str(p))
    fig = go.Figure()
    for i, company in enumerate(companies):
        if company not in wide.index:
            continue
        values = wide.loc[company, periods]
        if not values.notna().any():
            continue
        fig.add_bar(name=str(company), x=periods, y=[float(v) if v == v else None for v in values],
                    marker_color=PALETTE[i % len(PALETTE)], offsetgroup=str(i),
                    hovertemplate=f'%{{x}}<br>%{{y:,.{decimals}f}} {unit}<extra>%{{fullData.name}}</extra>')
    fig.update_layout(barmode='group', bargap=.22, bargroupgap=.08, height=390,
                      margin=dict(l=15,r=15,t=15,b=15), legend=dict(orientation='h', y=1.02, yanchor='bottom'),
                      yaxis_title=f'{label} ({unit})', xaxis_title='Financial year')
    fig.update_xaxes(type='category', categoryorder='array', categoryarray=periods)
    fig.update_yaxes(tickformat=',.0f' if decimals==0 else ',.2~f', zeroline=True, rangemode='tozero')
    if bounds is not None:
        fig.update_yaxes(range=bounds)
    return fig
