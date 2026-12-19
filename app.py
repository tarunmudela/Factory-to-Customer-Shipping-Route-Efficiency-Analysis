"""Nassau Candy Distributor · Shipping Route Intelligence (Streamlit dashboard)."""
from pathlib import Path
import streamlit as st, pandas as pd, numpy as np
import plotly.express as px, plotly.graph_objects as go
from prep import load, route_table, rescale_efficiency, FACTORIES, MODE_ORDER

st.set_page_config(page_title="Nassau Candy · Route Intelligence", page_icon="🍬", layout="wide")

# ── Candy palette: mid-tone colours that stay vivid on BOTH light and dark themes ──
PINK, ORANGE, MINT, LEMON, VIOLET = "#FF4D8D", "#FF9F1C", "#2EC4B6", "#FFD23F", "#8B5CF6"
GOOD_BAD = [[0, MINT], [0.5, LEMON], [1, PINK]]            # fast → slow
BAD_GOOD = [[0, PINK], [0.5, LEMON], [1, MINT]]            # low efficiency → high efficiency
VOLUME = [[0, "#A78BFA"], [1, "#6D28D9"]]
MODE_COLORS = {"Same Day": MINT, "First Class": LEMON, "Second Class": ORANGE, "Standard Class": PINK}
SEQ = [PINK, ORANGE, MINT, VIOLET, LEMON]

st.markdown(f"""
<style>
.hero {{ background:linear-gradient(120deg,#3B1C5A,#7B2FBE 55%,{PINK}); padding:24px 30px; border-radius:20px;
        margin-bottom:16px; box-shadow:0 8px 24px rgba(0,0,0,.25); }}
.hero h1, .hero p {{ color:#fff !important; margin:0; }} .hero p {{ margin-top:6px; opacity:.92; }}
.kpi {{ background:rgba(127,127,127,.12); border:1px solid rgba(127,127,127,.28); border-top:6px solid var(--c);
        border-radius:16px; padding:14px 18px; }}
.kpi .l {{ font-size:.75rem; text-transform:uppercase; letter-spacing:.07em; opacity:.75; }}
.kpi .v {{ font-size:1.9rem; font-weight:800; line-height:1.2; }}
.kpi .s {{ font-size:.78rem; opacity:.7; }}
.insight {{ background:rgba(255,159,28,.14); border-left:6px solid {ORANGE}; border-radius:10px; padding:10px 16px; margin:8px 0; }}
.good {{ background:rgba(46,196,182,.14); border-left:6px solid {MINT}; border-radius:10px; padding:10px 16px; margin:8px 0; }}
.bad  {{ background:rgba(255,77,141,.14); border-left:6px solid {PINK}; border-radius:10px; padding:10px 16px; margin:8px 0; }}
.info {{ background:rgba(139,92,246,.14); border-left:6px solid {VIOLET}; border-radius:10px; padding:10px 16px; margin:8px 0; }}
.stTabs [data-baseweb="tab"] {{ font-weight:700; }}
.stTabs [aria-selected="true"] {{ background:rgba(255,77,141,.16); border-radius:10px 10px 0 0; }}
</style>""", unsafe_allow_html=True)

def kpi(col, label, value, sub, color):
    col.markdown(f'<div class="kpi" style="--c:{color}"><div class="l">{label}</div>'
                 f'<div class="v">{value}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)

def note(kind, text):
    st.markdown(f'<div class="{kind}">{text}</div>', unsafe_allow_html=True)

def plot(fig):
    try: st.plotly_chart(fig, width="stretch")                 # newer Streamlit
    except Exception: st.plotly_chart(fig, use_container_width=True)   # older Streamlit

def table(data, **kw):
    try: st.dataframe(data, width="stretch", **kw)
    except Exception: st.dataframe(data, use_container_width=True, **kw)

def style(fig, h=420):
    # No hard-coded text/background colours: Streamlit's chart theme adapts to light or dark mode.
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=55, b=10))
    return fig

# ── Data loading (CSV next to app.py, or upload one) ─────────────────────────
CSV = Path(__file__).parent / "Nassau_Candy_Distributor.csv"

@st.cache_data(show_spinner="Loading shipments…")
def get_data(source, basis):
    return load(source, basis)

source = str(CSV) if CSV.exists() else None
if source is None:
    up = st.file_uploader("Upload Nassau_Candy_Distributor.csv", type="csv")
    if up is None:
        st.info("Place `Nassau_Candy_Distributor.csv` next to `app.py`, or upload it above."); st.stop()
    source = up

# ── Sidebar ──────────────────────────────────────────────────────────────────
st.sidebar.markdown("## 🍬 Filters")
basis_label = st.sidebar.radio(
    "Lead-time basis", ["Calibrated (recommended)", "Raw dates as given"], key="basis",
    help="The raw Ship Date column is offset by ~2.5–4.5 years, giving 904–1,642-day lead times. "
         "'Calibrated' removes that offset (details in the Data notes tab).")
basis = "calibrated" if basis_label.startswith("Calibrated") else "raw"
df = get_data(source, basis)
log = df.attrs["log"]

dmin, dmax = df["Order Date"].min().date(), df["Order Date"].max().date()
all_regions = sorted(df["Region"].unique())
if basis == "calibrated": T_MIN, T_MAX, T_DEF = 1, 10, 6
else: T_MIN, T_MAX, T_DEF = int(df["Lead Time"].min()), int(df["Lead Time"].max()), int(df["Lead Time"].quantile(0.9))
DEFAULTS = {"dr": (dmin, dmax), "regions": all_regions, "states": [], "modes": MODE_ORDER, "facs": sorted(FACTORIES),
            f"thr_{basis}": T_DEF, "min_n": 20}
for k, v in DEFAULTS.items(): st.session_state.setdefault(k, v)
def reset_filters():
    for k, v in DEFAULTS.items(): st.session_state[k] = v
st.sidebar.button("↺ Reset all filters", on_click=reset_filters)

st.sidebar.date_input("Order date range", min_value=dmin, max_value=dmax, key="dr")
dr = st.session_state["dr"]; d0, d1 = (dr if isinstance(dr, (tuple, list)) and len(dr) == 2 else (dmin, dmax))
st.sidebar.multiselect("Customer region", all_regions, key="regions")
valid_states = sorted(df[df["Region"].isin(st.session_state["regions"])]["State/Province"].unique())
st.session_state["states"] = [x for x in st.session_state["states"] if x in valid_states]
st.sidebar.multiselect("State / Province (empty = all)", valid_states, key="states")
st.sidebar.multiselect("Ship mode", MODE_ORDER, key="modes")
st.sidebar.multiselect("Factory", sorted(FACTORIES), key="facs")
thr = st.sidebar.slider("Delay threshold (days)", T_MIN, T_MAX, key=f"thr_{basis}",
                        help="A shipment is 'delayed' when its lead time is longer than this many days.")
min_n = st.sidebar.slider("Min shipments per route", 1, 100, key="min_n",
                          help="Hides tiny routes so rankings aren't driven by a handful of orders.")
st.sidebar.caption("Tip: switch light/dark mode from the ⋮ menu → Settings.")

f = df[(df["Order Date"].dt.date >= d0) & (df["Order Date"].dt.date <= d1) & df["Region"].isin(st.session_state["regions"])
       & df["Ship Mode"].isin(st.session_state["modes"]) & df["Factory"].isin(st.session_state["facs"])]
if st.session_state["states"]: f = f[f["State/Province"].isin(st.session_state["states"])]

st.markdown('<div class="hero"><h1>🍬 Nassau Candy · Shipping Route Intelligence</h1>'
            '<p>Which factory-to-customer routes are fast, which are slow, and where the bottlenecks are.</p></div>',
            unsafe_allow_html=True)
if basis == "raw":
    note("bad", "⚠️ <b>Raw dates in use.</b> Lead times of 900+ days are a date-offset artefact in the source file, not real shipping time. "
                "Switch to <b>Calibrated</b> in the sidebar for meaningful results.")
if f.empty:
    st.warning("No shipments match these filters. Click **↺ Reset all filters** in the sidebar, or widen the date range."); st.stop()

unit = "d"
c = st.columns(5)
kpi(c[0], "Shipments", f"{len(f):,}", f"{f['Order ID'].nunique():,} orders", PINK)
kpi(c[1], "Avg lead time", f"{f['Lead Time'].mean():,.2f} {unit}", f"median {f['Lead Time'].median():,.0f} d", ORANGE)
kpi(c[2], "Variability (σ)", f"{f['Lead Time'].std():,.2f} {unit}", "lower = more predictable", LEMON)
kpi(c[3], "Delay frequency", f"{(f['Lead Time'] > thr).mean()*100:.1f}%", f"lead time > {thr} days", MINT)
kpi(c[4], "Gross margin", f"{f['Gross Profit'].sum()/f['Sales'].sum()*100:.1f}%", f"${f['Sales'].sum():,.0f} sales", VIOLET)
st.write("")

t0, t1, t2, t3, t4, t5 = st.tabs(["🏠 Summary", "🏆 Routes", "🗺️ Map", "🚚 Ship modes", "🔎 Drill-down", "📘 Data notes"])

# shared aggregates -----------------------------------------------------------
us = f[f["Abbr"].notna()]
sg = us.groupby(["Abbr", "State/Province"]).agg(
    Avg=("Lead Time", "mean"), Vol=("Row ID", "count"), Delay=("Lead Time", lambda s: (s > thr).mean()*100),
    StdShare=("Mode Group", lambda s: (s == "Standard").mean()*100)).reset_index()
lo, hi = sg["Avg"].min() if len(sg) else 0, sg["Avg"].max() if len(sg) else 1
sg["Efficiency"] = 100 * (1 - (sg["Avg"] - lo) / (hi - lo)) if hi > lo else 100.0

# ── 0 Summary ────────────────────────────────────────────────────────────────
with t0:
    with st.expander("👋 New here? How to use this dashboard", expanded=False):
        st.markdown("""
1. **Use the sidebar** to filter by date, region, state, ship mode, factory and delay threshold. **↺ Reset** puts everything back.
2. **🏆 Routes** ranks every factory→region or factory→state route from fastest to slowest.
3. **🗺️ Map** shows the US heat map and bottleneck states. **🚚 Ship modes** compares Standard with Expedited shipping.
4. **🔎 Drill-down** opens one state with order-level shipment timelines.
5. **Lead time** = days between order and shipment. **Delay** = lead time above the threshold slider.
""")
    st.markdown("### What the data says right now")
    st.caption("These sentences update automatically with your filters.")
    rt_all = route_table(f, "Route (Region)", thr); rt_all = rt_all[rt_all["Shipments"] >= min_n].reset_index(drop=True)
    if len(rt_all) >= 2:
        r0, r1 = rt_all.iloc[0], rt_all.iloc[-1]
        note("good", f"✅ <b>Fastest route:</b> {r0['Route (Region)']}: {r0['Avg_Lead']:.2f} days on average ({int(r0['Shipments'])} shipments).")
        note("bad",  f"⚠️ <b>Slowest route:</b> {r1['Route (Region)']}: {r1['Avg_Lead']:.2f} days on average ({int(r1['Shipments'])} shipments).")
    mg = f.groupby("Mode Group")["Lead Time"].mean()
    if {"Standard", "Expedited"} <= set(mg.index):
        note("insight", f"🚚 <b>Ship mode is the biggest driver.</b> Standard averages {mg['Standard']:.2f} days vs {mg['Expedited']:.2f} for Expedited "
                        f"(a {mg['Standard']-mg['Expedited']:.1f}-day gap).")
    rg = f.groupby("Region")["Lead Time"].mean()
    if len(rg) > 1:
        note("info", f"🧭 <b>Regions are very similar.</b> Best: {rg.idxmin()} ({rg.min():.2f} d); slowest: {rg.idxmax()} ({rg.max():.2f} d): "
                     f"a spread of only {rg.max()-rg.min():.2f} days.")
    dl = f[f["Lead Time"] > thr]
    if len(dl):
        share = (dl["Mode Group"] == "Standard").mean()*100
        note("bad", f"⏱️ <b>{len(dl):,} delayed shipments</b> (lead time > {thr} days); <b>{share:.0f}%</b> of them are Standard Class.")
    if len(sg) >= 5:
        bn = sg[(sg["Vol"] >= sg["Vol"].quantile(.6)) & (sg["Avg"] >= sg["Avg"].quantile(.6))].sort_values("Avg", ascending=False)
        if len(bn):
            names = ", ".join(f"{r.State} ({r.Avg:.2f} d)" for r in bn.rename(columns={"State/Province": "State"}).head(5).itertuples())
            note("insight", f"🚧 <b>Bottleneck states</b> (busy <i>and</i> slow): {names}. See the Map tab for why.")
    a, b = st.columns(2)
    with a:
        mm = f.groupby("Order Month")["Lead Time"].mean().reset_index()
        fig = px.line(mm, x="Order Month", y="Lead Time", markers=True, title="Average lead time by month")
        fig.update_traces(line_color=PINK, marker_color=ORANGE); fig.update_yaxes(title="Days"); fig.update_xaxes(title="")
        plot(style(fig, 340))
    with b:
        fv = f.groupby("Factory").agg(Shipments=("Row ID", "count"), Avg=("Lead Time", "mean")).reset_index()
        fig = px.bar(fv, x="Factory", y="Avg", color="Factory", text=fv["Avg"].round(2), color_discrete_sequence=SEQ,
                     title="Average lead time by factory (bar label = days)", hover_data=["Shipments"])
        fig.update_layout(showlegend=False); fig.update_yaxes(title="Days"); fig.update_xaxes(title="")
        plot(style(fig, 340))
    st.download_button("⬇️ Download filtered data (CSV)", f.drop(columns=["Cohort", "Offset"], errors="ignore").to_csv(index=False),
                       "filtered_shipments.csv", "text/csv")

# ── 1 Routes ─────────────────────────────────────────────────────────────────
with t1:
    lvl = st.radio("Route level", ["Factory → Region", "Factory → State"], horizontal=True)
    col = "Route (Region)" if lvl == "Factory → Region" else "Route (State)"
    rt = route_table(f, col, thr); rt = rt[rt["Shipments"] >= min_n].reset_index(drop=True)
    if not rt.empty: rt = rescale_efficiency(rt)
    rt["Rank"] = rt.index + 1
    if rt.empty:
        st.info("No routes meet the minimum-shipments setting. Lower it in the sidebar.")
    else:
        st.caption(f"{len(rt)} routes with at least {min_n} shipments. Efficiency score: 100 = fastest route shown, 0 = slowest.")
        n = min(10, max(1, len(rt) // 2)); best, worst = rt.head(n), rt.tail(n).iloc[::-1]
        a, b = st.columns(2)
        for colw, data, ttl in ((a, best, f"✅ Top {n} most efficient routes"), (b, worst, f"⚠️ Bottom {n} least efficient routes")):
            with colw:
                d = data.iloc[::-1]
                fig = px.bar(d, x="Avg_Lead", y=col, orientation="h", color="Avg_Lead", color_continuous_scale=GOOD_BAD,
                             text=d["Avg_Lead"].round(2), title=ttl, hover_data={"Shipments": True})
                fig.update_coloraxes(showscale=False); fig.update_xaxes(title="Avg lead time (days)"); fig.update_yaxes(title="")
                plot(style(fig, 450))
        fig = px.scatter(rt, x="Avg_Lead", y="Std_Lead", size="Shipments", color="Delay_Pct", hover_name=col,
                         color_continuous_scale=GOOD_BAD, size_max=45, title="Speed vs consistency (bubble = volume, colour = % delayed)")
        fig.update_xaxes(title="Avg lead time (days)"); fig.update_yaxes(title="Lead-time std dev (days)")
        plot(style(fig, 420))
        hmx = f.pivot_table(index="Factory", columns="Region", values="Lead Time", aggfunc="mean")
        fig = px.imshow(hmx.round(2), text_auto=True, color_continuous_scale=GOOD_BAD, aspect="auto",
                        title="Factory × region: average lead time (days)")
        plot(style(fig, 330))
        st.markdown("#### Route leaderboard (fastest → slowest)")
        show = rt[["Rank", col, "Shipments", "Orders", "Avg_Lead", "Std_Lead", "Delay_Pct", "Efficiency"]].rename(columns={
            col: "Route", "Avg_Lead": "Avg lead (d)", "Std_Lead": "Std dev (d)", "Delay_Pct": "Delay %", "Efficiency": "Efficiency score"})
        table(show, hide_index=True, height=380, column_config={
            "Avg lead (d)": st.column_config.NumberColumn(format="%.2f"),
            "Std dev (d)": st.column_config.NumberColumn(format="%.2f"),
            "Delay %": st.column_config.NumberColumn(format="%.1f"),
            "Efficiency score": st.column_config.ProgressColumn(format="%.0f", min_value=0, max_value=100)})
        st.download_button("⬇️ Download leaderboard (CSV)", show.to_csv(index=False), "route_leaderboard.csv", "text/csv")

# ── 2 Map ────────────────────────────────────────────────────────────────────
with t2:
    metric = st.radio("Colour states by", ["Efficiency score", "Avg lead time", "Delay frequency", "Shipment volume"], horizontal=True)
    if sg.empty:
        st.info("No US states in the current selection.")
    else:
        z, lab, cs = {"Efficiency score": ("Efficiency", "Efficiency (0–100)", BAD_GOOD), "Avg lead time": ("Avg", "Avg lead (d)", GOOD_BAD),
                      "Delay frequency": ("Delay", "Delay %", GOOD_BAD), "Shipment volume": ("Vol", "Shipments", VOLUME)}[metric]
        fig = px.choropleth(sg, locations="Abbr", locationmode="USA-states", color=z, scope="usa", color_continuous_scale=cs,
                            hover_name="State/Province", hover_data={"Abbr": False, "Avg": ":.2f", "Vol": True, "Delay": ":.1f", "Efficiency": ":.0f"},
                            labels={z: lab}, title=f"US heatmap – {metric.lower()}")
        fig.add_trace(go.Scattergeo(lon=[v[1] for v in FACTORIES.values()], lat=[v[0] for v in FACTORIES.values()],
                                    hovertext=list(FACTORIES), hoverinfo="text", mode="markers", name="Factories",
                                    marker=dict(size=15, color=LEMON, symbol="star", line=dict(width=1.5, color="#222"))))
        fig.update_geos(bgcolor="rgba(0,0,0,0)", landcolor="rgba(127,127,127,0.18)", showlakes=False, subunitcolor="rgba(127,127,127,0.5)")
        fig.update_layout(legend=dict(orientation="h", y=-0.02))
        plot(style(fig, 520))
        st.caption("⭐ = factories (hover for names). Grey = no shipments in the current selection. Canadian provinces are not drawn.")

        st.markdown("#### 🚧 Bottleneck states: high volume **and** slow")
        vol_cut, slow_cut = sg["Vol"].quantile(0.6), sg["Avg"].quantile(0.6)
        bn = sg[(sg["Vol"] >= vol_cut) & (sg["Avg"] >= slow_cut)].sort_values("Avg", ascending=False)
        st.caption(f"Bottleneck = at least {vol_cut:.0f} shipments AND average lead time of {slow_cut:.2f} days or more (top 40% on both).")
        if bn.empty: st.info("No state is both high-volume and slow under the current filters.")
        else:
            table(bn.rename(columns={"State/Province": "State", "Avg": "Avg lead (d)", "Vol": "Shipments", "Delay": "Delay %",
                                            "StdShare": "Standard-class share %"})[["State", "Shipments", "Avg lead (d)", "Delay %", "Standard-class share %"]],
                         hide_index=True,
                         column_config={"Avg lead (d)": st.column_config.NumberColumn(format="%.2f"),
                                        "Delay %": st.column_config.NumberColumn(format="%.1f"),
                                        "Standard-class share %": st.column_config.NumberColumn(format="%.0f")})
            note("insight", "💡 Bottleneck states tend to ship a larger share of orders by <b>Standard Class</b>, "
                            "so their slowness mostly reflects ship-mode mix rather than a poor route.")
        fig = px.scatter(sg, x="Vol", y="Avg", text="Abbr", color="Delay", color_continuous_scale=GOOD_BAD,
                         title="Volume vs lead time by state (top-right = bottleneck)", hover_name="State/Province")
        fig.update_traces(textposition="top center", marker=dict(size=12))
        fig.add_vline(x=vol_cut, line_dash="dot", line_color="gray"); fig.add_hline(y=slow_cut, line_dash="dot", line_color="gray")
        fig.update_xaxes(title="Shipments"); fig.update_yaxes(title="Avg lead time (days)")
        plot(style(fig, 460))
    rg = f.groupby("Region").agg(Avg=("Lead Time", "mean"), Delay=("Lead Time", lambda s: (s > thr).mean()*100)).reset_index()
    a, b = st.columns(2)
    with a:
        fig = px.bar(rg, x="Region", y="Avg", color="Region", text=rg["Avg"].round(2), title="Average lead time by region", color_discrete_sequence=SEQ)
        fig.update_yaxes(title="Avg lead (days)"); fig.update_layout(showlegend=False)
        plot(style(fig, 340))
    with b:
        fig = px.bar(rg, x="Region", y="Delay", color="Region", text=rg["Delay"].round(1), title="Delay frequency by region (%)", color_discrete_sequence=SEQ)
        fig.update_yaxes(title="% delayed"); fig.update_layout(showlegend=False)
        plot(style(fig, 340))

# ── 3 Ship modes ─────────────────────────────────────────────────────────────
with t3:
    present = [m for m in MODE_ORDER if m in f["Ship Mode"].unique()]
    ms = f.groupby("Ship Mode").agg(Shipments=("Row ID", "count"), Avg=("Lead Time", "mean"), Std=("Lead Time", "std"),
                                    Delay=("Lead Time", lambda s: (s > thr).mean()*100), CPU=("Cost per Unit", "mean"),
                                    Sales=("Sales", "mean"), Margin=("Margin %", "mean")).reindex(present).reset_index()
    ms["Std"] = ms["Std"].fillna(0)
    grp = f.groupby("Mode Group").agg(Shipments=("Row ID", "count"), Avg=("Lead Time", "mean"), Delay=("Lead Time", lambda s: (s > thr).mean()*100)).reset_index()
    st.markdown("#### Standard vs Expedited")
    g = st.columns(max(1, len(grp)))
    for i, (_, r) in enumerate(grp.iterrows()):
        kpi(g[i], f"{r['Mode Group']} shipping", f"{r['Avg']:.2f} d", f"{int(r['Shipments']):,} shipments · {r['Delay']:.1f}% delayed",
            PINK if r["Mode Group"] == "Standard" else MINT)
    st.caption("Expedited = Same Day + First Class + Second Class.")
    st.write("")
    a, b = st.columns(2)
    with a:
        fig = px.bar(ms, x="Ship Mode", y="Avg", color="Ship Mode", color_discrete_map=MODE_COLORS, text=ms["Avg"].round(2),
                     error_y="Std", title="Average lead time by ship mode (± 1σ)")
        fig.update_layout(showlegend=False); fig.update_yaxes(title="Days")
        plot(style(fig, 400))
    with b:
        fig = px.box(f, x="Ship Mode", y="Lead Time", color="Ship Mode", color_discrete_map=MODE_COLORS,
                     category_orders={"Ship Mode": MODE_ORDER}, title="Lead-time distribution")
        fig.update_layout(showlegend=False); fig.update_yaxes(title="Days")
        plot(style(fig, 400))
    st.markdown("#### 💰 Cost–time trade-off (descriptive)")
    fig = px.scatter(ms, x="Avg", y="CPU", size="Shipments", color="Ship Mode", color_discrete_map=MODE_COLORS, size_max=55,
                     text="Ship Mode", title="Avg manufacturing cost per unit vs lead time")
    fig.update_traces(textposition="top center"); fig.update_xaxes(title="Avg lead time (days)")
    fig.update_yaxes(title="Avg cost per unit ($)"); fig.update_layout(showlegend=False)
    plot(style(fig, 400))
    table(ms.rename(columns={"Avg": "Avg lead (d)", "Std": "Std dev (d)", "Delay": "Delay %", "CPU": "Cost / unit ($)",
                                    "Sales": "Avg order sales ($)", "Margin": "Margin %"}),
                 hide_index=True, column_config={
                     k: st.column_config.NumberColumn(format="%.2f") for k in
                     ["Avg lead (d)", "Std dev (d)", "Delay %", "Cost / unit ($)", "Avg order sales ($)", "Margin %"]})
    note("insight", "💡 Product cost and margin are almost identical across ship modes. The dataset has no freight charge, "
                    "so faster modes look “free”. Carrier cost data is needed for a true cost–time analysis.")
    hm = f.pivot_table(index="Region", columns="Ship Mode", values="Lead Time", aggfunc="mean")
    hm = hm[[m for m in MODE_ORDER if m in hm.columns]]
    fig = px.imshow(hm.round(2), text_auto=True, color_continuous_scale=GOOD_BAD, aspect="auto", title="Avg lead time: region × ship mode")
    plot(style(fig, 330))

# ── 4 Drill-down ─────────────────────────────────────────────────────────────
with t4:
    opts = sorted(f["State/Province"].unique())
    sel = st.selectbox("Pick a state / province to inspect", opts, index=opts.index("California") if "California" in opts else 0)
    sf = f[f["State/Province"] == sel]
    c = st.columns(4)
    kpi(c[0], "Shipments", f"{len(sf):,}", sel, PINK)
    kpi(c[1], "Avg lead", f"{sf['Lead Time'].mean():.2f} d", f"all filtered data: {f['Lead Time'].mean():.2f} d", ORANGE)
    kpi(c[2], "Delay %", f"{(sf['Lead Time'] > thr).mean()*100:.1f}%", f"lead time > {thr} days", MINT)
    kpi(c[3], "Standard-class share", f"{(sf['Mode Group'] == 'Standard').mean()*100:.0f}%", f"sales ${sf['Sales'].sum():,.0f}", VIOLET)
    st.write("")
    a, b = st.columns(2)
    with a:
        fr = sf.groupby("Factory")["Lead Time"].mean().reset_index()
        fig = px.bar(fr, x="Factory", y="Lead Time", text=fr["Lead Time"].round(2), color="Lead Time",
                     color_continuous_scale=GOOD_BAD, title=f"Lead time by factory → {sel}")
        fig.update_coloraxes(showscale=False); fig.update_yaxes(title="Avg lead (days)")
        plot(style(fig, 360))
    with b:
        md = sf.groupby("Ship Mode")["Lead Time"].mean().reindex([m for m in MODE_ORDER if m in sf["Ship Mode"].unique()]).reset_index()
        fig = px.bar(md, x="Ship Mode", y="Lead Time", color="Ship Mode", color_discrete_map=MODE_COLORS, text=md["Lead Time"].round(2),
                     title=f"Lead time by ship mode → {sel}")
        fig.update_layout(showlegend=False); fig.update_yaxes(title="Avg lead (days)")
        plot(style(fig, 360))
    mm = sf.groupby("Order Month")["Lead Time"].mean().reset_index()
    fig = px.line(mm, x="Order Month", y="Lead Time", markers=True, title=f"Monthly average lead time – {sel}")
    fig.update_traces(line_color=PINK, marker_color=ORANGE); fig.update_yaxes(title="Days")
    plot(style(fig, 320))
    st.markdown("#### 📦 Order-level shipment timeline")
    if basis == "raw":
        st.info("Timelines need calibrated dates (raw ship dates are years after the order). Switch to Calibrated in the sidebar.")
    else:
        n_show = st.slider("Number of recent orders to show", 10, 100, 40, step=10)
        tl = sf.sort_values("Order Date", ascending=False).head(n_show).copy()
        tl["Label"] = tl["Order ID"].str[-18:] + " · " + tl["Factory"]
        tl["End"] = tl["Adj Ship Date"].where(tl["Lead Time"] > 0, tl["Order Date"] + pd.Timedelta(hours=8))
        fig = px.timeline(tl, x_start="Order Date", x_end="End", y="Label", color="Ship Mode", color_discrete_map=MODE_COLORS,
                          hover_data=["Lead Time", "City", "Product Name"], title="Order → ship timeline (most recent orders; each bar = lead time)")
        fig.update_yaxes(autorange="reversed", title="")
        plot(style(fig, max(380, 14*len(tl)+120)))
    table(sf.sort_values("Order Date", ascending=False)[["Order ID", "Order Date", "Adj Ship Date", "Lead Time", "Ship Mode",
                 "City", "Factory", "Product Name", "Units", "Sales"]].head(500).rename(columns={
                 "Adj Ship Date": "Ship Date (adj.)", "Lead Time": "Lead (d)"}), hide_index=True, height=320)

# ── 5 Notes ──────────────────────────────────────────────────────────────────
with t5:
    st.markdown(f"""
### Data cleaning & method
| Step | Result |
|---|---|
| Rows read | {log['rows_in']:,} |
| Unparseable dates (`DD-MM-YYYY`) | {log['bad_dates']} |
| Duplicate rows removed | {log['duplicates']} |
| US ZIP codes restored to 5 digits (lost leading zero) | {log['zip_padded']} |
| Negative lead times removed | {log['negative_lead']} |
| **Rows analysed** | **{log['rows_out']:,}** |

**Ship Date offset (important).** Raw Ship Date − Order Date is **904–1,642 days**, in three tight bands about 365 days apart. That is a
date-shift artefact in the source file, not real transit time. The shift is constant within each Order-ID-year cohort, so for each cohort the
median raw lead time of **Same Day** shipments (true lead ≈ 0) is subtracted. Result: lead times of **0–11 days** (almost all 0–8) that
agree across all four cohorts for every ship mode. The 3 rows that turn negative after calibration are removed as invalid. Please confirm the true ship dates with the data owner.

**Definitions.** Factory comes from the product→factory table. Route = Factory → Region or Factory → State.
Efficiency score = 100 × (1 − min-max normalised average lead time) over the routes shown. Delay frequency = share of shipments above the sidebar threshold.
Standard vs Expedited: Expedited = Same Day + First Class + Second Class.
A **shipment** is one order line (a product shipped from one factory). Lines of the same order always share factory, ship mode and lead time, so the leaderboard also shows the number of distinct **Orders**.
{log['division_mismatch']} rows label *Fizzy Lifting Drinks* as "Sugar" while the project brief lists it under "Other"; Division is not used in the route analysis, so results are unaffected. Canada (200 rows) is in route tables but not on the US map.

**Reading the results.** Ship mode explains about two-thirds of the variation in lead time; region and factory explain under 0.2% each.
Small routes (under ~30 shipments) can look best or worst by chance, so use the minimum-shipments slider.
""")
