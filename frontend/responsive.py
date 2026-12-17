"""Responsive presentation helpers; no market-data dependencies."""
import colorsys
import hashlib

CSS = '''<style>
.block-container {max-width: 1680px; padding: 2.5rem clamp(.65rem,2vw,2rem) 1rem;}
[data-testid="stVerticalBlock"] {gap:.65rem;}
[data-testid="stHorizontalBlock"] {gap:1rem; flex-wrap:wrap;}
[data-testid="stColumn"] {min-width:0 !important;}
[data-testid="stPlotlyChart"] {width:100%; min-width:0;}
h1 {font-size:clamp(1.25rem,2vw,1.8rem); padding:.1rem 0;}
h2,h3 {letter-spacing:-.025em;}
[data-testid="stRadio"] [role="radiogroup"] {flex-wrap:wrap; gap:.4rem;}
.st-key-compact_filters [data-testid="stPopover"] button {width:100%; min-height:36px; padding:.25rem .45rem;}
.st-key-compact_filters [data-testid="stCaptionContainer"] {font-size:.78rem;}
#MainMenu, footer {visibility:hidden;}
[data-testid="stMetricValue"], [data-testid="stMetricDelta"] {font-variant-numeric:tabular-nums;}
[data-testid="stMetricValue"] {font-weight:650; letter-spacing:-.035em; font-size:clamp(1.35rem,2vw,2rem);}
[data-testid="stMetricLabel"] {color:#475569;}
[data-testid="stVerticalBlockBorderWrapper"] {background:#fff; border-color:#E2E8F0; border-radius:12px;}
[data-testid="stSidebar"] {background:#E2E8F0;}
[data-testid="stTabs"] [role="tablist"] {overflow-x:auto;}
.st-key-main_navigation {background:#fff; border:1px solid #E2E8F0; border-radius:12px; padding:.5rem 1rem;}
.st-key-kpi_ribbon [data-testid="stMetric"] {min-height:88px;}
.st-key-kpi_ribbon [data-testid="stVerticalBlockBorderWrapper"] {min-height:116px;}
.st-key-main_navigation {padding:.35rem .65rem;}
[data-testid="stPlotlyChart"] {overflow:hidden;}
@media(max-width: 767px) {
 .block-container {padding:3.2rem .65rem 1rem;}
 [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {flex:1 1 100% !important; width:100% !important;}
 .st-key-kpi_ribbon [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {flex:1 1 45% !important; width:45% !important;}
 .st-key-compact_filters [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {flex:1 1 45% !important; width:45% !important;}
 .st-key-compact_filters [data-testid="stPopover"] button {min-height:44px;}
 button, [role="combobox"] {min-height:44px;}
 input, [role="combobox"] {font-size:16px !important;}
 [data-testid="stRadio"] label {min-height:44px;}
}
</style>'''

def shade(base, ticker):
    """Stable class-related shades, independent of selection and ordering."""
    rgb=tuple(int(base[i:i+2],16)/255 for i in (1,3,5))
    h,l,s=colorsys.rgb_to_hls(*rgb)
    n=int(hashlib.sha256(ticker.encode()).hexdigest()[:8],16)
    h=(h+((n%101)-50)/650)%1
    l=max(.43,min(.78,l+((n//101%101)-50)/400))
    return '#'+''.join(f'{round(c*255):02x}' for c in colorsys.hls_to_rgb(h,l,s))
