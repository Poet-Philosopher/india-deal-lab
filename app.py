"""India Deal Lab: Streamlit front end."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from deal_lab import __version__
from deal_lab import ui
from deal_lab.comps import comps_table, flag_outliers, implied_valuation, summary_stats
from deal_lab.data import SAMPLE_PRESET, get_company
from deal_lab.dcf import (N_YEARS, DCFInputs, compute_wacc, default_inputs, run_dcf,
                          sensitivity_wacc_exit, sensitivity_wacc_g)
from deal_lab.excel_export import build_workbook
from deal_lab.football import build_football
from deal_lab.lbo import LBOInputs, irr_grid, run_lbo, solve_entry_multiple, solve_exit_multiple
from deal_lab.memo import build_memo
from deal_lab.models import CompanyData
from deal_lab.universe import DEFAULT_PRESET, PRESETS

_ICON = Path(__file__).parent / "assets" / "favicon.png"
st.set_page_config(page_title="India Deal Lab | Valuation and LBO analysis", layout="wide",
                   page_icon=str(_ICON) if _ICON.exists() else None)
st.markdown(ui.CSS, unsafe_allow_html=True)

MODES = {
    "Auto (live, then bundled snapshot)": "auto",
    "Live only (Yahoo Finance)": "live",
    "Bundled snapshot only": "snapshot",
    "Sample (synthetic demo data)": "sample",
}


def fmt_cr(x) -> str:
    if x is None or x != x:
        return "n/a"
    return f"-Rs {abs(x):,.0f} cr" if x < 0 else f"Rs {x:,.0f} cr"


def html(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def pct_slider(label, lo, hi, value, step, fmt="%.1f%%", **kw) -> float:
    """Slider that shows percentages (4.5%) while the model keeps fractions (0.045)."""
    return st.slider(label, lo * 100, hi * 100, round(value * 100, 4), step * 100, format=fmt, **kw) / 100


def pct_input(label, value, step, fmt="%.2f", **kw) -> float:
    return st.number_input(label, value=round(value * 100, 4), step=step * 100, format=fmt, **kw) / 100


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def _load(ticker: str, mode: str) -> dict:
    return get_company(ticker, mode).to_dict()


def load(ticker: str, mode: str) -> CompanyData:
    return CompanyData.from_dict(_load(ticker, mode))


# ------------------------------------------------------------------ sidebar
SAMPLE_LABEL = "Sample (synthetic demo data)"


def _use_sample():
    st.session_state["data_mode"] = SAMPLE_LABEL


def _reset_overrides():
    for k in [k for k in st.session_state if str(k).startswith("ov_")]:
        del st.session_state[k]


st.sidebar.markdown(ui.brand(__version__), unsafe_allow_html=True)
st.session_state.setdefault("data_mode", list(MODES)[0])
mode_label = st.sidebar.radio("Data source", list(MODES), key="data_mode")
mode = MODES[mode_label]

if mode == "sample":
    cfg = SAMPLE_PRESET
    st.sidebar.selectbox("Case study", ["Sample Co A (synthetic)"], disabled=True)
    peers_default = cfg["peers"]
    note = "Synthetic companies for demonstration only."
else:
    names = list(PRESETS)
    try:
        qp = st.query_params.get("case")
    except Exception:
        qp = None
    start_name = qp if qp in names else DEFAULT_PRESET
    preset_name = st.sidebar.selectbox("Case study", names, index=names.index(start_name))
    try:
        st.query_params["case"] = preset_name
    except Exception:
        pass
    cfg = PRESETS[preset_name]
    peers_default = cfg["peers"]
    note = cfg["note"]
st.sidebar.caption(note)

hurdle_pct = st.sidebar.slider("Sponsor hurdle IRR", 10, 35, 20, 1, format="%d%%",
                               help="Minimum annual return a buyout sponsor needs to approve the deal.")
hurdle = hurdle_pct / 100

try:
    with st.spinner("Loading company data..."):
        target = load(cfg["ticker"], mode)
except Exception as exc:
    with st.container(border=True, key="card_error"):
        st.markdown("#### We could not load data for this company")
        st.write("Live market data was unavailable and no saved snapshot exists for it. "
                 "You can explore the app with synthetic sample data, or pick another company in the sidebar.")
        st.button("Use sample data", type="primary", on_click=_use_sample)
        with st.expander("Technical details"):
            st.code(str(exc))
            st.caption("To create snapshots, run `python scripts/refresh_snapshots.py` or the "
                       "Refresh data snapshots workflow on GitHub.")
    st.stop()

html(ui.masthead(target.name, target.ticker, getattr(target, "sector", "") or "", target.source, target.as_of))
if target.source == "sample":
    st.warning("Synthetic sample data. The companies and figures are illustrative and not real.")

peer_objs: list[CompanyData] = []
failed: list[str] = []
with st.spinner("Loading peers..."):
    for tk in peers_default:
        try:
            p = load(tk, mode)
            if p.is_complete():
                peer_objs.append(p)
            else:
                failed.append(tk)
        except Exception:
            failed.append(tk)

# ---- manual overrides ---------------------------------------------------
with st.sidebar.expander("Advanced assumptions"):
    st.caption("Override the fetched company figures.")
    price = st.number_input("Share price (Rs)", value=float(target.price), min_value=0.01, key=f"ov_price_{target.ticker}")
    shares = st.number_input("Shares (crore)", value=float(target.shares_cr), min_value=0.0001,
                             format="%.4f", key=f"ov_shares_{target.ticker}")
    rev0 = st.number_input("LTM revenue (Rs cr)", value=float(target.ltm_revenue), min_value=1.0, key=f"ov_rev_{target.ticker}")
    ebitda0 = st.number_input("LTM EBITDA (Rs cr)", value=float(target.ltm_ebitda), min_value=1.0,
                              key=f"ov_ebitda_{target.ticker}")
    debt = st.number_input("Total debt (Rs cr)", value=float(target.total_debt), min_value=0.0, key=f"ov_debt_{target.ticker}")
    cash = st.number_input("Cash (Rs cr)", value=float(target.cash), min_value=0.0, key=f"ov_cash_{target.ticker}")
    st.button("Reset overrides", on_click=_reset_overrides)

t = replace(target, price=price, shares_cr=shares, market_cap=price * shares,
            total_debt=debt, cash=cash,
            revenue=[*target.revenue[:-1], rev0], ebitda=[*target.ebitda[:-1], ebitda0])
SRC = ui.source_note(t.source, t.as_of)

# ---- comps (computed once, reused by every tab) ------------------------------
comp_df = comps_table(peer_objs) if peer_objs else pd.DataFrame()
exclude: list[str] = []
tabs = st.tabs(["Summary", "Valuation", "LBO", "Football field", "IC memo & export"])

# ======================================================================= comps
vt = tabs[1].tabs(["Comps", "DCF"])
stats = None
implied: dict = {}
with vt[0]:
    html(ui.section("Trading comparables", "Peer multiples applied to the company's LTM figures."))
    if failed:
        st.caption("Peers skipped (incomplete or unavailable data): " + ", ".join(failed))
    if comp_df.empty or len(comp_df) < 2:
        st.warning("Not enough complete peers to build comps for this company. Try another case study or data source.")
    else:
        flags = flag_outliers(comp_df["EV/EBITDA"])
        out_tickers = list(comp_df.loc[flags, "Ticker"])
        all_peers = list(comp_df["Ticker"])
        chosen = st.pills("Peers included in statistics", all_peers, selection_mode="multi",
                          default=[p for p in all_peers if p not in out_tickers],
                          help="Peers outside 1.5 x IQR on EV/EBITDA start deselected. Click a peer to include or exclude it.")
        if not chosen:
            st.info("No peers selected, so all peers are used.")
            chosen = all_peers
        exclude = [p for p in all_peers if p not in chosen]

        subject = comps_table([t])
        show = comp_df.copy()
        show["Outlier"] = flags.map({True: "Outlier", False: ""})
        subject["Outlier"] = "Subject"
        show = pd.concat([subject, show], ignore_index=True)
        subj_ticker = t.ticker
        html(ui.table(
            show, {"Mkt cap (Rs cr)": "{:,.0f}", "EV (Rs cr)": "{:,.0f}", "EBITDA margin %": "{:.1f}%",
                   "EV/EBITDA": "{:.1f}x", "EV/Sales": "{:.2f}x", "P/E": "{:.1f}x"},
            row_cls=lambda lab, r: ("subject" if r["Ticker"] == subj_ticker
                                    else "muted" if (r["Ticker"] in exclude) else "")))
        html(SRC)

        stats = summary_stats(comp_df, exclude)
        left_c, right_c = st.columns([3, 2], gap="large")
        with left_c:
            html(ui.section("Summary statistics", "Selected peers only.", small=True))
            html(ui.table(stats, {**{c: "{:.1f}" for c in stats.columns}, "Count": "{:.0f}"}, index=True))
        with right_c:
            html(ui.section("EV/EBITDA by peer", "Light bars are excluded peers.", small=True))
            colors = [ui.SLATE if p in chosen else ui.SLATE_LIGHT for p in comp_df["Ticker"]]
            subj_mult = t.enterprise_value / t.ltm_ebitda
            bf = go.Figure(go.Bar(x=comp_df["Ticker"], y=comp_df["EV/EBITDA"], marker_color=colors, width=0.55,
                                  text=[f"{v:.1f}x" for v in comp_df["EV/EBITDA"]], textposition="outside",
                                  textfont={"size": 12, "color": ui.INK2}, cliponaxis=False,
                                  hovertemplate="%{x}: %{y:.1f}x<extra></extra>"))
            bf.add_hline(y=subj_mult, line_dash="dash", line_color=ui.ACCENT, line_width=1.5,
                         annotation_text=f"{t.ticker.split('.')[0]}<br>{subj_mult:.1f}x", annotation_position="right",
                         annotation_font={"color": ui.ACCENT, "size": 12})
            bf.update_layout(showlegend=False)
            ui.style_fig(bf, 300, margin={"l": 8, "r": 84, "t": 28, "b": 8})
            bf.update_yaxes(showticklabels=False, rangemode="tozero")
            st.plotly_chart(bf, width="stretch", key="comps_bar", config=ui.CHART_CONFIG)
        implied = implied_valuation(t, stats)
        if implied:
            rows = [{"Multiple": k, "Q1": v["Q1"], "Median": v["Median"], "Q3": v["Q3"]} for k, v in implied.items()]
            html(ui.section("Implied value per share", "Rs per share at the peer quartiles.", small=True))
            html(ui.table(pd.DataFrame(rows), {"Q1": "{:,.0f}", "Median": "{:,.0f}", "Q3": "{:,.0f}"}))

# ========================================================================= dcf
with vt[1]:
    html(ui.section("Discounted cash flow", "Five-year free cash flow to the firm, valued two ways."))
    base = default_inputs(t)
    left, right = st.columns(2, gap="large")
    with left, st.container(border=True, key="card_dcf_ops"):
        html(ui.group("Operating case", "Year 1 and year 5 inputs are interpolated across the forecast."))
        o1, o2 = st.columns(2)
        m_now = min(max(t.ltm_ebitda / t.ltm_revenue, 0.02), 0.45)
        with o1:
            g1 = pct_slider("Revenue growth, year 1", 0.0, 0.25, float(round(base.growth[0], 3)), 0.005)
            m1 = pct_slider("EBITDA margin, year 1", 0.02, 0.45, float(round(m_now, 3)), 0.005)
            da_pct = pct_slider("D&A % of revenue", 0.0, 0.12, float(round(min(base.da_pct, 0.12), 3)), 0.0025, "%.2f%%")
            nwc_pct = pct_slider("NWC % of incremental revenue", 0.0, 0.40, float(round(base.nwc_pct_incr, 3)), 0.01, "%.0f%%")
        with o2:
            g5 = pct_slider("Revenue growth, year 5", 0.0, 0.20, float(round(base.growth[-1], 3)), 0.005)
            m5 = pct_slider("EBITDA margin, year 5", 0.02, 0.45, float(round(m_now, 3)), 0.005)
            capex_pct = pct_slider("Capex % of revenue", 0.0, 0.15, float(round(min(base.capex_pct, 0.15), 3)), 0.0025, "%.2f%%")
            tax = pct_slider("Tax rate", 0.10, 0.35, float(round(t.tax_rate, 3)), 0.005)
    with right, st.container(border=True, key="card_dcf_rate"):
        html(ui.group("Discount rate", "The risk-free rate and ERP are placeholders. Update them before use."))
        r1, r2 = st.columns(2)
        with r1:
            rf = pct_input("Risk-free rate (%)", 0.068, 0.001, "%.2f", help="India 10-year G-Sec yield.")
            beta = st.number_input("Beta", value=float(t.beta if t.beta else 1.0), step=0.05, format="%.2f")
            kd = pct_input("Pre-tax cost of debt (%)", 0.09, 0.005, "%.2f")
        with r2:
            erp = pct_input("Equity risk premium (%)", 0.065, 0.005, "%.2f")
            size = pct_input("Size premium (%)", 0.0, 0.005, "%.2f")
            dw = pct_slider("Target debt weight", 0.0, 0.6, 0.10, 0.05, "%.0f%%")
        w = compute_wacc(rf, erp, beta, size, kd, tax, dw)
        st.metric("WACC", f"{w['wacc']:.2%}",
                  help=f"Cost of equity {w['cost_of_equity']:.2%}; after-tax cost of debt "
                       f"{w['after_tax_cost_of_debt']:.2%}")
        tg = pct_slider("Terminal growth", 0.02, 0.07, 0.05, 0.0025, "%.2f%%")
        mkt_mult = t.enterprise_value / t.ltm_ebitda
        exit_mult = st.slider("Exit EV/EBITDA", 4.0, 45.0, float(round(min(max(mkt_mult, 4.0), 45.0), 1)), 0.5, format="%.1fx")
        mid = st.checkbox("Mid-year convention", value=False)

    growth = list(np.linspace(g1, g5, N_YEARS))
    margin = list(np.linspace(m1, m5, N_YEARS))
    dcf_in = DCFInputs(base_revenue=t.ltm_revenue, growth=growth, ebitda_margin=margin, da_pct=da_pct,
                       capex_pct=capex_pct, nwc_pct_incr=nwc_pct, tax_rate=tax, wacc=w["wacc"],
                       terminal_growth=tg, exit_multiple=exit_mult, net_debt=float(t.net_debt),
                       shares=t.shares_cr, mid_year=mid)
    dcf = run_dcf(dcf_in)
    if w["wacc"] <= tg:
        st.error("WACC is at or below terminal growth, so the Gordon growth value is undefined. "
                 "Lower the terminal growth rate or raise the discount rate.")

    st.markdown('<div style="height:1.25rem"></div>', unsafe_allow_html=True)
    with st.container(key="strip_dcf"):
        a, b_, c = st.columns(3)
        a.metric("Value / share (Gordon)", f"Rs {dcf['price_gordon']:,.0f}",
                 f"{dcf['price_gordon'] / t.price - 1:+.0%} vs price")
        b_.metric("Value / share (exit multiple)", f"Rs {dcf['price_exit']:,.0f}",
                  f"{dcf['price_exit'] / t.price - 1:+.0%} vs price")
        c.metric("Blended", f"Rs {dcf['price_blended']:,.0f}", f"{dcf['price_blended'] / t.price - 1:+.0%} vs price")
    html(ui.foot(f"Terminal value share of EV: {dcf['tv_share_gordon']:.0%} (Gordon), {dcf['tv_share_exit']:.0%} (exit). "
                 f"Gordon implies a {dcf['implied_exit_multiple_from_gordon']:.1f}x exit multiple; "
                 f"the exit multiple implies {dcf['implied_growth_from_exit']:.1%} terminal growth."))
    p = dcf["projection"]
    proj = pd.DataFrame({"Revenue": p["revenue"], "EBITDA": p["ebitda"], "EBIT": p["ebit"],
                         "NOPAT": p["nopat"], "Capex": p["capex"], "Increase in NWC": p["dnwc"],
                         "FCFF": p["fcff"], "PV of FCFF": dcf["pv_fcff"]},
                        index=[f"Year {i + 1}" for i in range(N_YEARS)]).T
    html(ui.section("Projections", "Rs crore.", small=True))
    html(ui.table(proj, "{:,.0f}", index=True, row_cls=lambda lab, r: "strong" if lab == "FCFF" else ""))
    html(SRC)
    waccs = [dcf_in.wacc + d for d in (-0.01, -0.005, 0, 0.005, 0.01)]
    s1, s2 = st.columns(2, gap="large")
    with s1:
        html(ui.section("WACC vs terminal growth", "Value per share, Rs.", small=True))
        html(ui.grid_table(sensitivity_wacc_g(dcf_in, waccs, [tg - 0.01, tg - 0.005, tg, tg + 0.005, tg + 0.01]), t.price,
                           idx_fmt=str, head_fmt=str, stub="WACC / g"))
    with s2:
        html(ui.section("WACC vs exit multiple", "Value per share, Rs.", small=True))
        html(ui.grid_table(sensitivity_wacc_exit(dcf_in, waccs, [exit_mult + d for d in (-4, -2, 0, 2, 4)]), t.price,
                           idx_fmt=str, head_fmt=str, stub="WACC / exit"))
    html(ui.foot(f"Green cells are above the current price (Rs {t.price:,.0f}); red cells are below it. "
                 "The outlined cell is the base case. Every cell shows its number, so colour is only a visual aid."))

# ========================================================================= lbo
with tabs[2]:
    html(ui.section("Leveraged buyout", "Sponsor returns at the offer price and capital structure below."))
    l1, l2 = st.columns(2, gap="large")
    with l1, st.container(border=True, key="card_lbo_deal"):
        html(ui.group("Offer and structure"))
        premium = pct_slider("Control premium to current price", 0.0, 0.70, 0.25, 0.05, "%.0f%%")
        entry_price = t.price * (1 + premium)
        entry_ev = entry_price * t.shares_cr + t.net_debt
        entry_mult = entry_ev / t.ltm_ebitda
        st.metric("Offer price", f"Rs {entry_price:,.0f}", f"Entry {entry_mult:.1f}x LTM EBITDA", delta_color="off")
        d1_, d2_ = st.columns(2)
        with d1_:
            senior_x = st.slider("Senior debt (x EBITDA)", 0.0, 6.0, 3.0, 0.25, format="%.2fx")
            hold = st.slider("Hold period (years)", 3, 5, 5)
        with d2_:
            mezz_x = st.slider("Mezzanine (x EBITDA)", 0.0, 3.0, 1.0, 0.25, format="%.2fx")
    with l2, st.container(border=True, key="card_lbo_fin"):
        html(ui.group("Financing terms"))
        f1, f2 = st.columns(2)
        with f1:
            senior_rate = pct_slider("Senior interest rate", 0.06, 0.16, 0.105, 0.0025, "%.2f%%")
            mezz_cash = pct_slider("Mezzanine cash rate", 0.06, 0.18, 0.11, 0.0025, "%.2f%%")
            mezz_pik = pct_slider("Mezzanine PIK rate", 0.0, 0.08, 0.03, 0.005, "%.1f%%")
        with f2:
            fee_pct = pct_slider("Transaction fees (% of EV)", 0.0, 0.05, 0.02, 0.005, "%.1f%%")
            amort = pct_slider("Mandatory amortisation", 0.0, 0.20, 0.05, 0.01, "%.0f%%", help="Percent of senior debt repaid each year.")
            sweep = pct_slider("Cash sweep", 0.0, 1.0, 0.75, 0.05, "%.0f%%")
        same_exit = st.checkbox("Exit multiple = entry multiple", value=True)
        exit_m = entry_mult if same_exit else st.slider("Exit EV/EBITDA", 4.0, 45.0,
                                                          float(round(min(max(entry_mult, 4.0), 45.0), 1)), 0.5, format="%.1fx")

    lbo_in = LBOInputs(revenue0=t.ltm_revenue, ebitda0=t.ltm_ebitda, growth=growth, ebitda_margin=margin,
                       da_pct=da_pct, capex_pct=capex_pct, nwc_pct_incr=nwc_pct, tax_rate=tax,
                       entry_multiple=entry_mult, senior_x=senior_x, mezz_x=mezz_x,
                       senior_rate=senior_rate, mezz_cash_rate=mezz_cash, mezz_pik_rate=mezz_pik,
                       fee_pct=fee_pct, min_cash=0.01 * t.ltm_revenue, amort_pct=amort,
                       sweep_pct=sweep, exit_multiple=exit_m, hold_years=hold)
    lbo = run_lbo(lbo_in)

    if lbo["sources"]["Sponsor equity"] <= 0:
        st.error("Debt exceeds total uses; reduce leverage.")
    irr_txt = f"{lbo['irr']:.1%}" if lbo["irr"] == lbo["irr"] else "n/a"
    st.markdown('<div style="height:1.25rem"></div>', unsafe_allow_html=True)
    with st.container(key="strip_lbo"):
        m1_, m2_, m3_, m4_ = st.columns(4)
        m1_.metric("IRR", irr_txt, (f"{lbo['irr'] - hurdle:+.1%} vs {hurdle:.0%} hurdle" if lbo["irr"] == lbo["irr"] else None),
                   help="Annualised return to the sponsor's equity over the hold period.")
        m2_.metric("MOIC", f"{lbo['moic']:.2f}x", help="Multiple of invested capital: exit equity divided by sponsor equity.")
        m3_.metric("Leverage in / out", f"{lbo['leverage_entry']:.1f}x / {lbo['leverage_exit']:.1f}x")
        m4_.metric("Year-1 interest cover", f"{lbo['interest_cover_y1']:.1f}x")
    if lbo["cash_shortfall"]:
        st.warning("Cash falls below zero in at least one year: debt service is not covered. "
                   "Lower leverage or a revolver would be needed.")

    su1, su2 = st.columns(2, gap="large")
    with su1:
        html(ui.section("Sources", "Rs crore.", small=True))
        html(ui.table(pd.DataFrame({"Rs cr": {**lbo["sources"], "Total": lbo["uses"]}}), "{:,.0f}", index=True,
                      row_cls=lambda lab, r: "strong" if str(lab).startswith("Total") else ""))
    with su2:
        html(ui.section("Uses", "Rs crore.", small=True))
        html(ui.table(pd.DataFrame({"Rs cr": {"Enterprise value": lbo["entry_ev"], "Fees": lbo["fees"],
                                              "Minimum cash": lbo_in.min_cash, "Total": lbo["uses"]}}),
                      "{:,.0f}", index=True, row_cls=lambda lab, r: "strong" if lab == "Total" else ""))

    yrs = [f"Year {i + 1}" for i in range(hold)]
    sched = pd.DataFrame({"EBITDA": lbo["projection"]["ebitda"], "Senior interest": lbo["senior_interest"],
                          "Mezz cash interest": lbo["mezz_cash_interest"], "Cash taxes": lbo["taxes"],
                          "Cash flow pre-repayment": lbo["cash_flow_pre_repayment"],
                          "Mandatory repayment": lbo["mandatory"], "Cash sweep": lbo["sweep"],
                          "Senior debt (end)": lbo["senior_end"], "Mezzanine (end)": lbo["mezz_end"],
                          "Cash (end)": lbo["cash_end"]}, index=yrs).T
    html(ui.section("Debt schedule", "Rs crore.", small=True))
    html(ui.table(sched, "{:,.0f}", index=True,
                  row_cls=lambda lab, r: "strong" if lab in ("Cash flow pre-repayment", "Senior debt (end)") else ""))
    html(SRC)

    attr = lbo["attribution"]
    html(ui.section("Returns attribution", "Where the sponsor's equity gain comes from, Rs crore.", small=True))
    fig = go.Figure(go.Waterfall(
        x=[*attr.keys(), "Equity gain"], measure=["relative"] * len(attr) + ["total"],
        y=[*attr.values(), 0], text=[f"{v:,.0f}" for v in [*attr.values(), lbo["equity_gain"]]],
        textposition="outside", textfont={"size": 12, "color": ui.INK2}, cliponaxis=False,
        connector={"line": {"color": ui.SLATE, "width": 1}},
        increasing={"marker": {"color": ui.POS}}, decreasing={"marker": {"color": ui.NEG}},
        totals={"marker": {"color": ui.ACCENT}}))
    fig.update_layout(showlegend=False, waterfallgap=0.5)
    ui.style_fig(fig, 320, margin={"l": 8, "r": 8, "t": 28, "b": 8})
    st.plotly_chart(fig, width="stretch", key="lbo_waterfall", config=ui.CHART_CONFIG)
    with st.expander("View returns attribution as a table"):
        html(ui.table(pd.DataFrame({"Rs cr": {**attr, "Equity gain": lbo["equity_gain"]}}), "{:,.0f}", index=True))

    html(ui.section("IRR sensitivity", "Entry multiple (rows) against exit multiple (columns)."))
    ems = [entry_mult + d for d in (-2, -1, 0, 1, 2)]
    xms = [exit_m + d for d in (-2, -1, 0, 1, 2)]
    grid = irr_grid(lbo_in, ems, xms)
    html(ui.table(grid, "{:.1%}", index=True, stub="Entry / exit", cls="grid compact",
                  cell=lambda lab, c, v: ("base " if (lab == grid.index[2] and c == grid.columns[2]) else "")
                  + ("hit" if v == v and v >= hurdle else "")))
    html(ui.foot(f"Green cells meet the {hurdle:.0%} hurdle. The outlined cell is the current case."))

    html(ui.section(f"What must be true for a {hurdle:.0%} IRR"))
    max_entry = solve_entry_multiple(lbo_in, hurdle)
    min_exit = solve_exit_multiple(lbo_in, hurdle)
    with st.container(key="strip_must"):
        w1, w2 = st.columns(2)
        if max_entry:
            mp = (max_entry * t.ltm_ebitda - t.net_debt) / t.shares_cr
            w1.metric("Max entry multiple", f"{max_entry:.1f}x", f"Rs {mp:,.0f}/share ({mp / t.price - 1:+.0%})")
        else:
            w1.metric("Max entry multiple", "none", "target unreachable at these terms")
        if min_exit:
            w2.metric("Min exit multiple at this entry price", f"{min_exit:.1f}x", f"{min_exit - entry_mult:+.1f}x vs entry")
        else:
            w2.metric("Min exit multiple", "none", "target unreachable")

# ===================================================================== football
with tabs[3]:
    html(ui.section("Football field", "Implied value per share by method, Rs."))
    football = build_football(t, implied, dcf_in, lbo_in, irr_low=hurdle, irr_high=hurdle + 0.05)
    ff = ui.football_fig(football, t.price, entry_price)
    st.plotly_chart(ff, width="stretch", key="football_main", config=ui.CHART_CONFIG)
    html(ui.foot("Bars show low to high; the white tick marks the midpoint. Solid line: current price. Dashed line: LBO offer price."))
    html(ui.table(pd.DataFrame(football).assign(method=lambda d: d["method"].str.replace("+/-", "±", regex=False)).rename(columns={"method": "Method", "low": "Low", "high": "High", "mid": "Mid"}),
                  {"Low": "{:,.0f}", "High": "{:,.0f}", "Mid": "{:,.0f}"}))
    html(SRC)

# =================================================================== memo + export
with tabs[4]:
    html(ui.section("Investment committee memo", "Generated from the current assumptions on every tab."))
    stats_for_memo = stats if comp_df is not None and not comp_df.empty and len(comp_df) >= 2 else None
    memo_md = build_memo(t, peer_objs, stats_for_memo, implied, dcf_in, dcf, lbo_in, lbo, football,
                         premium, hurdle, max_entry)
    blob = build_workbook(t, dcf_in, lbo_in, t.price)
    d1, d2, _sp = st.columns([1, 1, 2])
    d1.download_button("Download memo (.md)", memo_md, file_name=f"IC_memo_{t.ticker}.md",
                       mime="text/markdown", width="stretch")
    d2.download_button("Download model (.xlsx)", blob, file_name=f"DealLab_{t.ticker}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       width="stretch")
    st.markdown('<div style="height:.5rem"></div>', unsafe_allow_html=True)
    with st.container(border=True, key="memo_sheet"):
        st.markdown(memo_md)
    with st.expander("What is in the Excel model?"):
        st.write("A formula-live workbook with Assumptions, DCF and LBO sheets. Change a blue input and the "
                 "model recalculates in Excel. It mirrors the Python model; the Excel LBO uses a fixed "
                 "5-year horizon with the exit year taken from the hold period.")

# ===================================================================== summary
# Rendered last (so every model result exists) but displayed in the first tab.
with tabs[0]:
    comps_med = implied.get("EV/EBITDA", {}).get("Median") if implied else None
    irr_ok = lbo["irr"] == lbo["irr"] and lbo["irr"] >= hurdle
    with st.container(key="strip_kpi"):
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Market price", f"Rs {t.price:,.0f}", help="Current share price (editable under Advanced assumptions).")
        k2.metric("DCF value / share", f"Rs {dcf['price_blended']:,.0f}",
                  f"{dcf['price_blended'] / t.price - 1:+.0%} vs price", help="Average of Gordon-growth and exit-multiple DCF values.")
        if comps_med and comps_med == comps_med:
            k3.metric("Comps value / share", f"Rs {comps_med:,.0f}", f"{comps_med / t.price - 1:+.0%} vs price",
                      help="Median peer EV/EBITDA applied to the company's LTM EBITDA.")
        else:
            k3.metric("Comps value / share", "n/a", "not enough peers", delta_color="off")
        k4.metric("LBO IRR", irr_txt,
                  (f"{lbo['irr'] - hurdle:+.1%} vs {hurdle:.0%} hurdle" if lbo["irr"] == lbo["irr"] else None),
                  help="Sponsor return at the control premium and leverage chosen on the LBO tab.")

    html(ui.section("Valuation range", "Implied value per share by method, Rs. The line marks today's price."))
    col_chart, col_take = st.columns([3, 2], gap="large")
    with col_chart:
        st.plotly_chart(ui.football_fig(football, t.price, entry_price), width="stretch",
                        key="football_summary", config=ui.CHART_CONFIG)
        html(SRC)
    with col_take, st.container(border=True, key="card_takeaways"):
        html('<p class="card-title">Key takeaways</p>')
        bullets = [f"DCF points to <b>Rs {dcf['price_blended']:,.0f}</b> per share, "
                   f"{dcf['price_blended'] / t.price - 1:+.0%} versus the market price."]
        if comps_med and comps_med == comps_med:
            bullets.append(f"Peer-median EV/EBITDA implies <b>Rs {comps_med:,.0f}</b> ({comps_med / t.price - 1:+.0%}).")
        bullets.append(f"A buyout at a {premium:.0%} premium returns <b>{irr_txt}</b> IRR, "
                       f"{'clearing' if irr_ok else 'missing'} the {hurdle:.0%} hurdle.")
        if max_entry:
            bullets.append(f"The highest entry multiple that still clears the hurdle is <b>{max_entry:.1f}x</b> "
                           f"(currently {entry_mult:.1f}x).")
        html(ui.takeaways(bullets))

    html(ui.section("Company snapshot"))
    with st.container(key="strip_snap"):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Market cap", fmt_cr(t.market_cap))
        c2.metric("Net debt", fmt_cr(t.net_debt), help="Total debt minus cash.")
        c3.metric("EV / LTM EBITDA", f"{t.enterprise_value / t.ltm_ebitda:.1f}x",
                  help="Enterprise value divided by trailing-twelve-month EBITDA.")
        c4.metric("EBITDA margin", f"{t.ltm_ebitda / t.ltm_revenue:.1%}")
    if t.summary:
        html(f'<p class="about">{ui.esc(ui.tidy_summary(t.summary))}</p>')
    if t.revenue and len(t.ebitda) >= len(t.revenue):
        n_h = len(t.revenue)
        yrs_h = t.years[-n_h:] if len(t.years) >= n_h else [f"Year {i + 1}" for i in range(n_h)]
        html(ui.section("Revenue and EBITDA history", "Rs crore.", small=True))
        hf = go.Figure([go.Bar(name="Revenue", x=yrs_h, y=t.revenue, marker_color=ui.SLATE,
                               hovertemplate="%{x}: Rs %{y:,.0f} cr<extra>Revenue</extra>"),
                        go.Bar(name="EBITDA", x=yrs_h, y=t.ebitda[-n_h:], marker_color=ui.ACCENT,
                               hovertemplate="%{x}: Rs %{y:,.0f} cr<extra>EBITDA</extra>")])
        hf.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08, xaxis={"type": "category"},
                         legend={"orientation": "h", "y": 1.12, "x": 0, "font": {"size": 12, "color": ui.INK2}})
        ui.style_fig(hf, 300)
        st.plotly_chart(hf, width="stretch", key="history", config=ui.CHART_CONFIG)
        with st.expander("View history as a table"):
            html(ui.table(pd.DataFrame({"Revenue": t.revenue, "EBITDA": t.ebitda[-n_h:]}, index=yrs_h),
                          "{:,.0f}", index=True))
    notes = list(t.warnings) + ([f"Peers skipped (incomplete or unavailable data): {', '.join(failed)}"] if failed else [])
    if notes:
        with st.expander(f"Data quality notes ({len(notes)})"):
            for w in notes:
                st.write("- " + w)


st.divider()
st.caption("India Deal Lab is an educational project. Data is sourced from Yahoo Finance via yfinance or from "
           "bundled snapshots and may be incomplete or restated. Nothing here constitutes investment advice.")
