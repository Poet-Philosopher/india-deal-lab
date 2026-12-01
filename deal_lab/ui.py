"""Presentation layer for India Deal Lab: design tokens, CSS, HTML tables and chart styling.

Nothing in here touches the financial models. It only controls how results are shown.
"""
from __future__ import annotations

import html
from typing import Callable, Optional

import numpy as np
import pandas as pd

# ------------------------------------------------------------------ tokens
INK = "#0F1720"
INK2 = "#4A5564"
INK3 = "#7A8594"
LINE = "rgba(15,23,32,0.09)"
GRID = "rgba(15,23,32,0.06)"
ACCENT = "#17325C"
SLATE = "#B7C0CB"
SLATE_LIGHT = "#DCE1E7"
POS = "#1E7A5A"
NEG = "#B3473E"
WARN = "#A86A12"
FONT = "Inter, 'Segoe UI', Arial, sans-serif"
SERIF = "'Source Serif 4', 'Source Serif Pro', Georgia, serif"

BRAND_MARK = ('<svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">'
              '<rect width="22" height="22" rx="6" fill="#17325C"/>'
              '<rect x="5" y="7" width="9.5" height="3" rx="1.5" fill="#fff"/>'
              '<rect x="8" y="12" width="9.5" height="3" rx="1.5" fill="#fff"/></svg>')

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap');
:root{
  --bg:#F6F7F8; --surface:#FFFFFF; --ink:#0F1720; --ink2:#4A5564; --ink3:#7A8594;
  --line:rgba(15,23,32,.09); --line2:rgba(15,23,32,.05); --accent:#17325C;
  --pos:#1E7A5A; --neg:#B3473E; --warn:#A86A12;
  --ease:cubic-bezier(.2,.7,.2,1);
}
html, body, .stApp, [data-testid="stSidebar"], .stApp p, .stApp label, .stApp li, .stApp td, .stApp th,
.stApp button, .stApp input, .stApp textarea, [data-baseweb] {
  font-family:"Inter","Segoe UI",Arial,sans-serif;
}
html, body, [class*="st-"], table { font-feature-settings:"tnum" 1,"lnum" 1,"cv11" 1; -webkit-font-smoothing:antialiased; }
.stApp { background:var(--bg); color:var(--ink); }
[data-testid="stHeader"] { background:transparent; }
.block-container { max-width:1360px; padding:2.25rem 2.75rem 4rem; }
footer, #MainMenu { visibility:hidden; }
hr { border:0; border-top:1px solid var(--line); margin:3rem 0 1rem; }

/* ---- sidebar */
[data-testid="stSidebar"] { border-right:1px solid var(--line); }
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] { padding-bottom:0; }
[data-testid="stSidebarContent"] { padding:0 .25rem; }
.brand { display:flex; align-items:center; gap:10px; font-weight:600; font-size:16px; color:var(--ink);
         letter-spacing:-.005em; margin:4px 0 2px; }
.stApp p.brand-sub { font-size:12.5px !important; color:var(--ink3); margin:0 0 20px; line-height:1.45; }
[data-testid="stSidebar"] label p, [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p { font-size:13px; font-weight:500; color:var(--ink); }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color:var(--ink3); }

/* ---- masthead */
.mast { display:flex; justify-content:space-between; align-items:flex-end; gap:24px; padding:4px 0 28px; }
.stApp h1.mast-name { font-family:'Source Serif 4','Source Serif Pro',Georgia,'Lora',serif !important; font-weight:600; font-size:40px;
             line-height:1.1; letter-spacing:-.015em; color:var(--ink); margin:0; padding:0; }
.mast-sub { margin-top:12px; font-size:13.5px; color:var(--ink3); display:flex; gap:10px; flex-wrap:wrap; }
.mast-sub b { font-weight:500; color:var(--ink2); }
.prov { display:flex; align-items:center; gap:8px; font-size:13px; color:var(--ink2); white-space:nowrap; padding-bottom:6px; }
.dot { width:7px; height:7px; border-radius:50%; background:var(--ink3); display:inline-block; }
.dot.live { background:var(--pos); } .dot.snap { background:var(--accent); } .dot.sample { background:var(--warn); }

/* ---- tabs */
.stTabs [data-baseweb="tab-list"] { gap:28px; border-bottom:1px solid var(--line); background:transparent; }
.stTabs [data-baseweb="tab"] { padding:10px 0 12px; height:auto; background:transparent; color:var(--ink3);
    font-weight:500; font-size:14px; transition:color .14s var(--ease); }
.stTabs [data-baseweb="tab"]:hover { color:var(--ink); background:transparent; }
.stTabs [aria-selected="true"] { color:var(--ink); }
.stTabs [data-baseweb="tab-highlight"] { background:var(--ink); height:2px; }
.stTabs [data-baseweb="tab-border"] { display:none; }
.stTabs [data-baseweb="tab-panel"] { padding-top:.25rem; }
.stTabs .stTabs [data-baseweb="tab-list"] { border-bottom:0; gap:6px; }
.stTabs .stTabs [data-baseweb="tab"] { padding:6px 14px; border-radius:8px; }
.stTabs .stTabs [aria-selected="true"] { background:var(--surface); box-shadow:0 0 0 1px var(--line); }
.stTabs .stTabs [data-baseweb="tab-highlight"] { display:none; }

/* ---- section headings and exhibit notes */
.sec { margin:1.9rem 0 .9rem; }
[class*="st-key-strip_kpi"] { margin-top:1.25rem; }
.sec h2 { font-size:19px; font-weight:600; letter-spacing:-.005em; color:var(--ink); margin:0; padding:0; }
.stApp .sec p { margin:4px 0 0; font-size:13.5px !important; color:var(--ink3); line-height:1.5; }
.sec.sm h2 { font-size:15px; }
.stApp p.foot { font-size:12px !important; color:var(--ink3); margin:10px 0 0; line-height:1.5; }

/* ---- stat strips (metrics grouped in one card, divided by hairlines) */
[class*="st-key-strip"] { background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:22px 0; }
[class*="st-key-strip"] [data-testid="stHorizontalBlock"] { gap:0; }
[class*="st-key-strip"] [data-testid="stColumn"] { padding:0 26px; }
[class*="st-key-strip"] [data-testid="stColumn"] + [data-testid="stColumn"] { border-left:1px solid var(--line); }
[data-testid="stMetric"] { background:transparent; border:0; padding:0; }
[data-testid="stMetricLabel"] p { font-size:13px; font-weight:500; color:var(--ink3); }
[data-testid="stMetricValue"] { font-size:28px; font-weight:600; letter-spacing:-.012em; color:var(--ink); line-height:1.25; overflow:visible; }
[data-testid="stMetricValue"] > div { overflow:visible; text-overflow:clip; }
[data-testid="stMetricDelta"] { font-size:13px; font-weight:500; margin-top:2px; }
[data-testid="stMetricDelta"] svg { display:none; }

/* ---- cards */
[class*="st-key-card"], [class*="st-key-memo"] { background:var(--surface); border:1px solid var(--line) !important;
    border-radius:12px; padding:24px 26px; box-shadow:none; }
.take { list-style:none; margin:0; padding:0; }
.take li { padding:13px 0; border-top:1px solid var(--line2); font-size:14.5px; line-height:1.55; color:var(--ink2); }
.take li:first-child { border-top:0; padding-top:2px; }
.take b { color:var(--ink); font-weight:600; font-variant-numeric:tabular-nums; }
.stApp p.card-title { font-size:15px !important; font-weight:600; color:var(--ink); margin:0 0 14px; }
.stApp p.group { font-size:14px !important; font-weight:600; color:var(--ink); margin:0 0 2px; }
.stApp p.group-note { font-size:12.5px !important; color:var(--ink3); margin:0 0 16px; line-height:1.5; }

/* ---- html tables */
.tbl-wrap { background:var(--surface); border:1px solid var(--line); border-radius:12px; overflow-x:auto; }
.tbl { width:100%; border-collapse:collapse; font-size:13.5px; color:var(--ink); font-variant-numeric:tabular-nums; }
.stApp .tbl th, .stApp .tbl td { border-left:0 !important; border-right:0 !important; border-top:0; }
.tbl th { font-weight:500; font-size:12.5px; color:var(--ink3); text-align:right; padding:11px 16px; border-bottom:1px solid var(--line);
          white-space:nowrap; background:var(--surface); }
.tbl td { padding:0 16px; height:38px; text-align:right; border-bottom:1px solid var(--line2); white-space:nowrap; }
.tbl th.l, .tbl td.l { text-align:left; }
.tbl tbody tr:last-child td { border-bottom:0; }
.tbl tbody tr { transition:background-color .12s var(--ease); }
.tbl tbody tr:hover { background:rgba(15,23,32,.025); }
.tbl td.stub { color:var(--ink2); }
.stApp .tbl tr.strong td { font-weight:600; color:var(--ink); border-top:1px solid var(--line); }
.tbl tr.subject td { background:rgba(23,50,92,.06); font-weight:600; color:var(--ink); }
.tbl tr.muted td { color:var(--ink3); }
.tbl td.base { box-shadow:inset 0 0 0 1.5px var(--ink); font-weight:600; }
.tbl td.hit { background:rgba(30,122,90,.14); font-weight:600; }
.tbl.compact td { height:34px; } .tbl.grid td, .tbl.grid th { text-align:center; }
.tbl.grid th.l, .tbl.grid td.stub { text-align:left; }
.tag { font-size:12px; color:var(--ink3); }

/* ---- controls */
button:focus-visible, [role="tab"]:focus-visible, input:focus-visible, [role="radio"]:focus-visible, summary:focus-visible
  { outline:2px solid var(--accent) !important; outline-offset:2px; }
.stButton > button, .stDownloadButton > button { border-radius:8px; font-weight:500; font-size:14px; padding:.5rem 1rem;
    border:1px solid var(--line); background:var(--surface); color:var(--ink);
    transition:background-color .12s var(--ease), border-color .12s var(--ease), transform .1s var(--ease); }
.stButton > button:hover, .stDownloadButton > button:hover { border-color:rgba(15,23,32,.24); background:#FBFBFC; color:var(--ink); }
.stButton > button:active, .stDownloadButton > button:active { transform:scale(.98); }
.stButton > button[kind="primary"] { background:var(--accent); border-color:var(--accent); color:#fff; }
.stButton > button[kind="primary"]:hover { background:#102548; color:#fff; }
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="base-input"] { border-radius:8px !important; }
[data-testid="stExpander"] details { border:1px solid var(--line); border-radius:12px; background:var(--surface); }
[data-testid="stExpander"] summary { font-size:14px; font-weight:500; }
[data-testid="stAlert"] { border-radius:10px; border:1px solid var(--line); font-size:14px; }
[data-testid="stSlider"] [data-testid="stTickBarMin"], [data-testid="stSlider"] [data-testid="stTickBarMax"] { color:var(--ink3); font-size:11.5px; }
[data-testid="stWidgetLabel"] p { font-size:13.5px; font-weight:500; }
[data-testid="stCaptionContainer"] { color:var(--ink3); font-size:12.5px; }

.stApp p.about { font-family:'Source Serif 4','Source Serif Pro',Georgia,'Lora',serif; font-size:16px !important; line-height:1.65; color:#2A3440; max-width:760px; margin:1.1rem 0 0; }

/* ---- IC memo set as a document */
.st-key-memo_sheet { max-width:820px; padding:44px 56px; }
.st-key-memo_sheet h1 { font-family:'Source Serif 4',Georgia,serif; font-size:28px; font-weight:600; letter-spacing:-.01em; line-height:1.2; margin:0 0 .6rem; }
.st-key-memo_sheet h2 { font-size:16px; font-weight:600; margin:2rem 0 .5rem; padding:0; }
.st-key-memo_sheet h3 { font-size:14.5px; font-weight:600; }
.st-key-memo_sheet p, .st-key-memo_sheet li { font-family:'Source Serif 4',Georgia,serif; font-size:16px; line-height:1.65; color:#1E2630; }
.st-key-memo_sheet table { border-collapse:collapse; font-size:13.5px; width:100%; margin:.5rem 0 1rem; }
.st-key-memo_sheet th { font-weight:500; color:var(--ink3); text-align:left; border-bottom:1px solid var(--line); padding:8px 10px; }
.st-key-memo_sheet td { padding:8px 10px; border-bottom:1px solid var(--line2); }
.st-key-memo_sheet blockquote { border-left:2px solid var(--warn); padding:2px 0 2px 16px; margin:1rem 0; color:var(--ink2); }

@media (max-width:640px){
  .block-container { padding:1rem .9rem 3rem; }
  .mast { flex-direction:column; align-items:flex-start; } .mast-name { font-size:30px; }
  [class*="st-key-strip"] [data-testid="stColumn"] { padding:0 18px; }
  [class*="st-key-strip"] [data-testid="stColumn"] + [data-testid="stColumn"] { border-left:0; border-top:1px solid var(--line); padding-top:16px; margin-top:16px; }
  .st-key-memo_sheet { padding:24px 20px; }
}
@media print{
  [data-testid="stSidebar"], [data-testid="stHeader"], [data-testid="stToolbar"], .stTabs [data-baseweb="tab-list"] { display:none !important; }
  .stApp { background:#fff; } .block-container { max-width:none; padding:0; }
}
@media (prefers-reduced-motion:reduce){ *{ transition:none !important; } }
</style>
"""


# ------------------------------------------------------------------ small html helpers
def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def section(title: str, sub: Optional[str] = None, small: bool = False) -> str:
    s = f"<p>{esc(sub)}</p>" if sub else ""
    return f'<div class="sec{" sm" if small else ""}"><h2>{esc(title)}</h2>{s}</div>'


def foot(text: str) -> str:
    return f'<p class="foot">{esc(text)}</p>'


def group(title: str, note: Optional[str] = None) -> str:
    n = f'<p class="group-note">{esc(note)}</p>' if note else '<div style="height:12px"></div>'
    return f'<p class="group">{esc(title)}</p>{n}'


def source_note(source: str, as_of: str | None, unit: str = "Rs crore unless stated") -> str:
    if source == "sample":
        src = "Synthetic sample data"
    elif source == "snapshot":
        src = f"Yahoo Finance via yfinance, bundled snapshot as of {as_of or 'an undated date'}"
    else:
        src = "Yahoo Finance via yfinance"
    return foot(f"Source: {src}. {unit}.")


def masthead(name: str, ticker: str, sector: str, source: str, as_of: str | None) -> str:
    if source == "sample":
        prov = '<span class="dot sample"></span>Sample data (synthetic)'
    elif source == "snapshot":
        prov = f'<span class="dot snap"></span>Snapshot, {esc(as_of or "undated")}'
    else:
        prov = '<span class="dot live"></span>Live, Yahoo Finance'
    bits = [f"<b>{esc(ticker)}</b>"]
    if sector:
        bits.append(esc(sector))
    bits.append("Rs crore unless stated")
    sub = "<span>&middot;</span>".join(f"<span>{b}</span>" for b in bits)
    return (f'<div class="mast"><div><h1 class="mast-name">{esc(name)}</h1><div class="mast-sub">{sub}</div></div>'
            f'<div class="prov">{prov}</div></div>')


def brand(version: str) -> str:
    return (f'<div class="brand">{BRAND_MARK}<span>India Deal Lab</span></div>'
            f'<p class="brand-sub">Valuation, LBO and investment memo. Version {esc(version)}</p>')


def takeaways(items: list[str]) -> str:
    return '<ul class="take">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


# ------------------------------------------------------------------ html table
def _is_num(v) -> bool:
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool)


def table(df: pd.DataFrame, fmt=None, *, index: bool = False, stub: str = "", head_fmt: Optional[Callable] = None,
          idx_fmt: Optional[Callable] = None, row_cls: Optional[Callable] = None,
          cell: Optional[Callable] = None, na: str = "n/a", cls: str = "") -> str:
    """Render a DataFrame as a banker-style HTML table.

    fmt: one format string for every number, or {column: format string or callable}.
    row_cls(label, row) -> css class for the row. cell(label, col, value) -> css class for the cell.
    """
    def f_val(col, v):
        if v is None or (isinstance(v, float) and v != v):
            return na
        if not _is_num(v):
            return esc(v)
        spec = fmt.get(col) if isinstance(fmt, dict) else fmt
        if spec is None:
            spec = "{:,.0f}"
        return esc(spec(v) if callable(spec) else spec.format(v))

    cols = list(df.columns)
    ths = []
    if index:
        ths.append(f'<th class="l">{esc(stub)}</th>')
    for c in cols:
        first_str = len(df) and not _is_num(df[c].iloc[0]) and df[c].iloc[0] is not None
        ths.append(f'<th class="{"l" if first_str else ""}">{esc(head_fmt(c) if head_fmt else c)}</th>')
    rows = []
    for lab, (_, r) in zip(df.index, df.iterrows()):
        rc = row_cls(lab, r) if row_cls else ""
        tds = []
        if index:
            tds.append(f'<td class="l stub">{esc(idx_fmt(lab) if idx_fmt else lab)}</td>')
        for c in cols:
            v = r[c]
            cc = cell(lab, c, v) if cell else ""
            left = "l " if not _is_num(v) and v is not None and not (isinstance(v, float) and v != v) else ""
            tds.append(f'<td class="{left}{cc}">{f_val(c, v)}</td>')
        rows.append(f'<tr class="{rc or ""}">{"".join(tds)}</tr>')
    return (f'<div class="tbl-wrap"><table class="tbl {cls}"><thead><tr>{"".join(ths)}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def heat(v, price: float) -> str:
    """Return an inline style tint for a per-share value vs current price (green above, red below)."""
    if v != v:
        return ""
    d = v / price - 1
    a = min(0.30, 0.05 + abs(d) * 0.45)
    rgb = "30,122,90" if d >= 0 else "179,71,62"
    return f"background:rgba({rgb},{a:.2f})"


def grid_table(df: pd.DataFrame, price: float, idx_fmt, head_fmt, stub: str, fmt: str = "{:,.0f}") -> str:
    """Sensitivity grid: every cell shows its number, tinted against the current price, base case outlined."""
    n_r, n_c = df.shape
    mid_r, mid_c = n_r // 2, n_c // 2
    ths = "".join(f'<th>{esc(head_fmt(c))}</th>' for c in df.columns)
    body = []
    for i, (lab, r) in enumerate(df.iterrows()):
        tds = [f'<td class="stub">{esc(idx_fmt(lab))}</td>']
        for j, c in enumerate(df.columns):
            v = r[c]
            base = " base" if (i == mid_r and j == mid_c) else ""
            txt = "n/a" if v != v else esc(fmt.format(v))
            tds.append(f'<td class="{base}" style="{heat(v, price)}">{txt}</td>')
        body.append(f'<tr>{"".join(tds)}</tr>')
    return (f'<div class="tbl-wrap"><table class="tbl grid compact"><thead><tr><th class="l">{esc(stub)}</th>{ths}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


# ------------------------------------------------------------------ plotly
def style_fig(fig, height: Optional[int] = None, **layout):
    layout.setdefault("margin", {"l": 8, "r": 8, "t": 24, "b": 8})
    fig.update_layout(
        template="plotly_white", font={"family": FONT, "size": 12, "color": INK2},
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", title=None,
        hovermode="closest",
        hoverlabel={"bgcolor": "white", "bordercolor": "rgba(15,23,32,0.15)",
                    "font": {"family": FONT, "size": 12, "color": INK}},
        transition={"duration": 0}, **({"height": height} if height else {}), **layout)
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=LINE, ticks="", tickfont={"size": 12, "color": INK3})
    fig.update_yaxes(gridcolor=GRID, zeroline=False, showline=False, ticks="", tickfont={"size": 12, "color": INK3})
    return fig


CHART_CONFIG = {"displaylogo": False, "modeBarButtons": [["toImage"]],
                "toImageButtonOptions": {"format": "png", "scale": 3, "filename": "india_deal_lab_exhibit"}}


def football_fig(rows: list[dict], price: float, offer: float, height: Optional[int] = None):
    import plotly.graph_objects as go
    labels = []
    for r in rows:
        m = r["method"].replace("+/-", "±")
        if " (" in m:
            head, tail = m.split(" (", 1)
            labels.append(f"{head}<br><span style='font-size:11px;color:{INK3}'>{tail.rstrip(')')}</span>")
        else:
            labels.append(m)
    lows = [r["low"] for r in rows]
    highs = [r["high"] for r in rows]
    mids = [r["mid"] for r in rows]
    colors = [SLATE if r["method"].startswith("52-week") else ACCENT for r in rows]
    fig = go.Figure()
    fig.add_trace(go.Bar(y=labels, x=[h - l for l, h in zip(lows, highs)], base=lows, orientation="h", width=0.3,
                         marker={"color": colors}, showlegend=False,
                         customdata=list(zip(lows, highs)),
                         hovertemplate="Rs %{customdata[0]:,.0f} to Rs %{customdata[1]:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(y=labels, x=mids, mode="markers", showlegend=False, hoverinfo="skip",
                             marker={"symbol": "line-ns", "size": 16, "line": {"width": 2, "color": "white"}}))
    for xs, pos in ((lows, "middle left"), (highs, "middle right")):
        fig.add_trace(go.Scatter(y=labels, x=xs, mode="text", text=[f"{v:,.0f}" for v in xs], textposition=pos,
                                 textfont={"size": 12, "color": INK2}, showlegend=False, hoverinfo="skip", cliponaxis=False))
    lo = min(lows + [price, offer]); hi = max(highs + [price, offer]); pad = (hi - lo) * 0.09
    for xv, dash, col, lab, anchor in ((price, "solid", INK, f"Price Rs {price:,.0f}", "right"),
                                       (offer, "dash", WARN, f"Offer Rs {offer:,.0f}", "left")):
        fig.add_shape(type="line", x0=xv, x1=xv, y0=0, y1=1, xref="x", yref="paper", layer="below",
                      line={"color": col, "width": 1.5, "dash": dash}, opacity=0.8)
        fig.add_annotation(x=xv, y=1, xref="x", yref="paper", text=lab, showarrow=False, yshift=14, xanchor=anchor,
                           xshift=-4 if anchor == "right" else 4, font={"size": 12, "color": col if col != INK else INK})
    style_fig(fig, height or 110 + 56 * len(rows), margin={"l": 8, "r": 76, "t": 40, "b": 8})
    fig.update_xaxes(range=[lo - pad * 1.7, hi + pad], showgrid=True, gridcolor=GRID, tickformat=",.0f", linecolor="rgba(0,0,0,0)")
    fig.update_yaxes(autorange="reversed", showgrid=False, tickfont={"size": 12.5, "color": INK})
    return fig


def tidy_summary(text: str, limit: int = 620) -> str:
    """Trim a long business description to whole sentences (source text is often cut mid-word)."""
    t = " ".join((text or "").split())
    if len(t) > limit:
        t = t[:limit]
    if not t.endswith("."):
        cut = t.rfind(". ")
        t = t[:cut + 1] if cut > 80 else t.rstrip(" ,;:") + "..."
    return t
