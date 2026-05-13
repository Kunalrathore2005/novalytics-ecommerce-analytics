"""src/viz_utils.py — shared Plotly chart utilities."""
from __future__ import annotations
from typing import Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PRIMARY="#3B82F6"; SECONDARY="#7C3AED"; ACCENT="#FF6B6B"
LAYOUT_DEFAULTS=dict(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="DM Sans, sans-serif",color="#E8E8F0"),margin=dict(l=40,r=20,t=50,b=40))

def apply_defaults(fig: go.Figure, title: str="") -> go.Figure:
    fig.update_layout(title=title,**LAYOUT_DEFAULTS)
    fig.update_xaxes(gridcolor="#2A2A4A",zerolinecolor="#2A2A4A")
    fig.update_yaxes(gridcolor="#2A2A4A",zerolinecolor="#2A2A4A")
    return fig

def revenue_line(ts: pd.DataFrame, forecast: Optional[pd.DataFrame]=None) -> go.Figure:
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=ts["date"],y=ts["revenue"],mode="lines",name="Actual Revenue",line=dict(color=PRIMARY,width=2),fill="tozeroy",fillcolor="rgba(59,130,246,0.1)"))
    if forecast is not None and not forecast.empty:
        hist_end=ts["date"].max(); fc_f=forecast[forecast["ds"]>hist_end]
        if not fc_f.empty:
            fig.add_trace(go.Scatter(x=fc_f["ds"],y=fc_f["yhat"],mode="lines",name="Forecast",line=dict(color=SECONDARY,width=2,dash="dot")))
            fig.add_trace(go.Scatter(x=pd.concat([fc_f["ds"],fc_f["ds"][::-1]]),y=pd.concat([fc_f["yhat_upper"],fc_f["yhat_lower"][::-1]]),fill="toself",fillcolor="rgba(124,58,237,0.1)",line=dict(color="rgba(255,255,255,0)"),name="Confidence Band"))
    return apply_defaults(fig,"Revenue Over Time")

def bar_chart(df,x,y,title="",color=PRIMARY,horizontal=False,top_n=20):
    data=df.head(top_n)
    if horizontal:
        fig=px.bar(data,x=y,y=x,orientation="h",color_discrete_sequence=[color],text=y)
        fig.update_traces(texttemplate="%{text:,.0f}",textposition="outside")
    else:
        fig=px.bar(data,x=x,y=y,color_discrete_sequence=[color],text=y)
        fig.update_traces(texttemplate="%{text:,.0f}",textposition="outside")
    return apply_defaults(fig,title)

def donut_chart(df,names,values,title=""):
    fig=px.pie(df,names=names,values=values,hole=0.55,color_discrete_sequence=px.colors.qualitative.Plotly)
    fig.update_traces(textinfo="percent+label")
    return apply_defaults(fig,title)

def heatmap(matrix,title=""):
    fig=go.Figure(go.Heatmap(z=matrix.values,x=[str(c) for c in matrix.columns],y=[str(r) for r in matrix.index],colorscale="Blues",text=matrix.round(1).values,texttemplate="%{text}%"))
    return apply_defaults(fig,title)

def kpi_card(label,value,delta=None):
    delta_html=f'<div class="kpi-delta">{delta}</div>' if delta else ""
    return f'<div class="kpi-card"><div class="kpi-value">{value}</div><div class="kpi-label">{label}</div>{delta_html}</div>'

def fmt_number(n,prefix="",suffix=""):
    try:
        n=float(n)
        if n>=1_000_000: return f"{prefix}{n/1_000_000:.1f}M{suffix}"
        if n>=1_000:     return f"{prefix}{n/1_000:.1f}K{suffix}"
        return f"{prefix}{n:.0f}{suffix}"
    except: return str(n)
