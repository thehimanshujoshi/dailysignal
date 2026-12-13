from datetime import datetime, time
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from gann_engine import (
    LAYOUT_CONFIG,
    build_time_cycles,
    calculate_price_levels,
    fetch_nifty_intraday,
    suggest_option_strikes,
)
from gann_visuals import render_circle_wheel_html, render_so9_matrix_html
from tv_chart import render_tradingview_chart

st.set_page_config(
    page_title="Nifty 50 Gann Pro — TradingView Intraday Desk",
    layout="wide",
)

# --- Modern Dark Fintech Styling ---
st.markdown(
    """
    <style>
      .stApp { background-color: #0b0f19; color: #e2e8f0; }
      section[data-testid="stSidebar"] { background-color: #0f1422; border-right: 1px solid #1e293b; }
      div[data-testid="stMetric"] {
        background: linear-gradient(180deg, #131a2a 0%, #0f1523 100%);
        border: 1px solid #1e293b;
        border-radius: 12px;
        padding: 12px 16px;
      }
      div[data-testid="stMetricValue"] { font-size: 1.45rem; font-weight: 700; color: #f8fafc; }
      .stTabs [data-baseweb="tab-list"] { gap: 8px; }
      .stTabs [data-baseweb="tab"] {
        background-color: #131a2a;
        border: 1px solid #1e293b;
        border-radius: 8px;
        padding: 8px 16px;
        color: #94a3b8;
      }
      .stTabs [aria-selected="true"] {
        background-color: #4f46e5 !important;
        color: #ffffff !important;
        border-color: #6366f1 !important;
      }
      .setup-card {
        background: #131a2a;
        border: 1px solid #1e293b;
        border-radius: 12px;
        padding: 16px 20px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- Sidebar Controls ---
st.sidebar.title("Gannzilla Pro Controls")

layout = st.sidebar.selectbox(
    "Active Gann Master Layout",
    options=["Square of 9", "Circle of 12", "Circle of 24", "Circle of 36"],
    index=0,
)
cfg = LAYOUT_CONFIG[layout]

chart_interval = st.sidebar.selectbox("Chart Timeframe", ["5m", "15m"], index=0)
interval_min_chart = 5 if chart_interval == "5m" else 15

if st.sidebar.button("Refresh Live Nifty Spot", use_container_width=True):
    st.cache_data.clear()

session_df = fetch_nifty_intraday(interval=chart_interval)
has_live_data = not session_df.empty

if has_live_data:
    latest_close = float(session_df["Close"].iloc[-1])
    first_candle = session_df.iloc[0]
    first_15m = session_df.iloc[:3] if chart_interval == "5m" else session_df.iloc[:1]
    session_date = session_df.index[0].date()

    anchor_mode = st.sidebar.selectbox(
        "Price Anchor (Nifty Spot)",
        [
            "9:15 AM Open",
            "First Candle High",
            "First Candle Low",
            "First 15-min High",
            "First 15-min Low",
            "Custom Manual Price",
        ],
    )
    anchor_lookup = {
        "9:15 AM Open": float(first_candle["Open"]),
        "First Candle High": float(first_candle["High"]),
        "First Candle Low": float(first_candle["Low"]),
        "First 15-min High": float(first_15m["High"].max()),
        "First 15-min Low": float(first_15m["Low"].min()),
    }
    if anchor_mode == "Custom Manual Price":
        anchor_price = st.sidebar.number_input("Anchor Price (Spot)", value=round(latest_close, 2), step=5.0)
    else:
        anchor_price = round(anchor_lookup[anchor_mode], 2)
        st.sidebar.caption(f"Locked Anchor: **{anchor_price:,.2f}**")
else:
    st.sidebar.warning("Live Yahoo feed offline — using Manual Spot mode.")
    session_date = datetime.now().date()
    anchor_price = st.sidebar.number_input("Anchor Price (Spot)", value=24500.0, step=10.0)
    latest_close = st.sidebar.number_input("Current Nifty Spot", value=anchor_price, step=5.0)

if cfg["mode"] == "circle":
    price_increment = st.sidebar.number_input(
        f"Price Increment per Cell ({layout})",
        min_value=1.0,
        value=float(cfg["default_price_inc"]),
        step=1.0,
        help="Linear points added per cell around the wheel.",
    )
else:
    price_increment = 1.0

selected_angles = st.sidebar.multiselect(
    "Active Gann Degrees",
    options=cfg["available_angles"],
    default=cfg["default_angles"],
    key=f"angles_{layout}",
)

st.sidebar.divider()
st.sidebar.subheader("Time Cycle Settings")
time_anchor = st.sidebar.time_input("Time Anchor (IST)", value=time(9, 15))
time_inc_default_idx = 0 if cfg["default_time_inc"] == 5 else 1
time_increment = st.sidebar.selectbox(
    "Time Increment (mins)",
    [5, 15],
    index=time_inc_default_idx,
    key=f"tinc_{layout}",
)
rings = st.sidebar.slider("Rings to Render", min_value=2, max_value=6, value=cfg["default_rings"], key=f"rings_{layout}")

available_rays = ["Cardinal (90°)", "Ordinal (45°)"] if cfg["mode"] == "square" else ["Cardinal (90°)", "Trine (120°)", "Ordinal (45°)"]
default_rays = ["Cardinal (90°)", "Ordinal (45°)"] if cfg["mode"] == "square" else ["Cardinal (90°)", "Trine (120°)"]
ray_filter = st.sidebar.multiselect("Reversal Rays on Chart", options=available_rays, default=default_rays, key=f"rays_{layout}")

# --- Run Calculations ---
if not selected_angles:
    st.error("Select at least one Gann degree in the sidebar.")
    st.stop()

levels_df = calculate_price_levels(layout, anchor_price, selected_angles, price_increment=price_increment)
cells_meta, reversals_df = build_time_cycles(
    layout=layout,
    anchor_date=session_date,
    anchor_time=time_anchor,
    interval_min=time_increment,
    rings=rings,
)
filtered_reversals = reversals_df[reversals_df["Ray Type"].isin(ray_filter)]
strikes = suggest_option_strikes(latest_close, step=50)

all_res = sorted(levels_df["Resistance (CE Zone)"].tolist())
all_sup = sorted(levels_df["Support (PE Zone)"].tolist(), reverse=True)
next_res = next((r for r in all_res if r > latest_close), all_res[-1])
next_sup = next((s for s in all_sup if s < latest_close), all_sup[-1])

# --- Header & Live Metrics Strip ---
st.title(f"Nifty 50 Gann Intraday Desk — {layout}")
st.caption(
    f"Session: {session_date} · Anchor: {anchor_price:,.2f} · "
    f"Engine: TradingView Lightweight Charts · All levels calculated on Nifty 50 Spot"
)

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Nifty 50 Spot", f"{latest_close:,.2f}")
m2.metric("Next Resistance", f"{next_res:,.2f}", f"+{next_res - latest_close:.1f} pts")
m3.metric("Next Support", f"{next_sup:,.2f}", f"-{latest_close - next_sup:.1f} pts")
m4.metric("Call Buy (CE)", strikes["CE_ATM"], f"1-ITM: {strikes['CE_1_ITM']}")
m5.metric("Put Buy (PE)", strikes["PE_ATM"], f"1-ITM: {strikes['PE_1_ITM']}")

st.write("")

# --- Main Workspace Tabs ---
tab_chart, tab_levels, tab_geom = st.tabs(
    ["Live TradingView Chart", "Price Levels & Buyer Setup", f"Interactive {layout} Geometry"]
)

with tab_chart:
    if has_live_data:
        tv_html = render_tradingview_chart(
            session_df=session_df,
            anchor_price=anchor_price,
            levels_df=levels_df,
            reversals_df=filtered_reversals,
            interval_min=interval_min_chart,
            height=620,
        )
        components.html(tv_html, height=630, scrolling=False)
    else:
        st.info("Live Nifty 50 Spot feed unavailable right now. Use Price Levels and Geometry tabs with Manual Spot.")

with tab_levels:
    st.subheader(f"{layout} Spot Support & Resistance Levels")
    st.dataframe(levels_df.drop(columns=["Angle_Num"]), use_container_width=True, hide_index=True)

    st.write("")
    c_ce, c_pe = st.columns(2)
    with c_ce:
        t1_ce = all_res[1] if len(all_res) > 1 else all_res[0]
        st.markdown(
            f"""
            <div class="setup-card">
              <h4 style="color:#22c55e; margin-top:0;">Call (CE) Buying Trigger</h4>
              <p><b>Strikes:</b> <code>{strikes['CE_ATM']}</code> or <code>{strikes['CE_1_ITM']}</code></p>
              <p><b>Entry:</b> 5-min Spot candle close above <b>{all_res[0]:,.2f}</b> (or sharp rejection bounce off support at a reversal time line)</p>
              <p><b>Target 1:</b> <b>{t1_ce:,.2f}</b> (next Gann degree)</p>
              <p><b>Spot SL:</b> 5-min Spot close back below <b>{anchor_price:,.2f}</b> or broken level</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c_pe:
        t1_pe = all_sup[1] if len(all_sup) > 1 else all_sup[0]
        st.markdown(
            f"""
            <div class="setup-card">
              <h4 style="color:#ef4444; margin-top:0;">Put (PE) Buying Trigger</h4>
              <p><b>Strikes:</b> <code>{strikes['PE_ATM']}</code> or <code>{strikes['PE_1_ITM']}</code></p>
              <p><b>Entry:</b> 5-min Spot candle close below <b>{all_sup[0]:,.2f}</b> (or sharp rejection wick off resistance at a reversal time line)</p>
              <p><b>Target 1:</b> <b>{t1_pe:,.2f}</b> (next Gann degree)</p>
              <p><b>Spot SL:</b> 5-min Spot close back above <b>{anchor_price:,.2f}</b> or broken level</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

with tab_geom:
    g_left, g_right = st.columns([1.45, 1])
    with g_left:
        if cfg["mode"] == "square":
            geom_html = render_so9_matrix_html(cells_meta, rings=rings, height=580)
            components.html(geom_html, height=600, scrolling=False)
        else:
            geom_html = render_circle_wheel_html(
                cells_meta=cells_meta,
                cells_per_ring=cfg["cells_per_ring"],
                rings=rings,
                title=layout,
                height=620,
            )
            components.html(geom_html, height=625, scrolling=False)

    with g_right:
        st.subheader("Today's Reversal Time Windows (IST)")
        st.dataframe(
            filtered_reversals[["Time (IST)", "Cell #", "Ring", "Angle", "Ray Type"]],
            use_container_width=True,
            hide_index=True,
            height=540,
        )

# ==============================================================================
# BOTTOM PLAYBOOK & COMPLETE INSTRUCTIONS FOR ALL GANN LAYOUTS
# ==============================================================================
st.divider()
st.header("Intraday Gann Playbook & Complete Instructions (All 4 Layouts)")

comparison_df = pd.DataFrame(
    [
        {
            "Layout": "Square of 9 (SO9)",
            "Geometry": "Expanding square spiral (8, 16, 24...)",
            "Price Math": "Non-linear (√P ± θ/180)²",
            "1 Full Ring (5m / 15m)": "Expands each ring",
            "Best Nifty Intraday Role": "Primary automatic S&R levels with zero increment tuning",
        },
        {
            "Layout": "Circle of 12",
            "Geometry": "12 cells / ring (30° per cell)",
            "Price Math": "Linear (10–25 pts/cell)",
            "1 Full Ring (5m / 15m)": "60 min / 3 hrs",
            "Best Nifty Intraday Role": "Clean hourly & 3-hour time cycles + 120° momentum bursts",
        },
        {
            "Layout": "Circle of 24",
            "Geometry": "24 cells / ring (15° per cell)",
            "Price Math": "Linear (5–15 pts/cell)",
            "1 Full Ring (5m / 15m)": "2 hrs / 6 hrs (full NSE day)",
            "Best Nifty Intraday Role": "Mapping the entire 9:15–15:15 NSE day in 1 ring (15m)",
        },
        {
            "Layout": "Circle of 36",
            "Geometry": "36 cells / ring (10° per cell)",
            "Price Math": "Linear (5 or 10 pts/cell)",
            "1 Full Ring (5m / 15m)": "3 hrs / 9 hrs",
            "Best Nifty Intraday Role": "Precision 10° scalping & AM/PM 3-hour session split",
        },
    ]
)
st.dataframe(comparison_df, use_container_width=True, hide_index=True)

with st.expander("1. Square of 9 (SO9) — Step-by-Step Nifty Intraday Procedure", expanded=True):
    st.markdown(
        """
        - **When to use:** Your default daily starting layout. Because it uses square-root scaling, Nifty Spot around 24,000–25,000 automatically produces realistic ~39-point (45°), ~78-point (90°), and ~157-point (180°) intraday swing levels without guessing increments.
        - **Setup:** Lock **9:15 AM Open** or the **First 15-min High/Low** as the Anchor. Keep **45°, 90°, 180°, 360°** enabled.
        - **Time Cycle:** Anchor at **09:15 IST** with a **5-min** increment and plot **Cardinal (90°)** and **Ordinal (45°)** vertical lines.
        - **Option Entry:** Wait for a 5-min Nifty Spot candle close above the **45° / 90°** resistance for **ATM or 1-ITM CE**, or below **45° / 90°** support for **ATM or 1-ITM PE**. Book into the next degree (90° → 180°).
        """
    )

with st.expander("2. Circle of 12 (Wheel of 12) — Step-by-Step Nifty Intraday Procedure"):
    st.markdown(
        """
        - **Why it works:** Every cell equals **30°**. On a 5-min chart, 1 full ring equals exactly **60 minutes** (90° = 15 min, 120° = 20 min, 180° = 30 min). On a 15-min chart, 1 full ring equals **3 hours** (90° = 45 min, 180° = 90 min).
        - **Recommended Nifty Increments:** Set **Price Increment = 15 pts** (or divide the first 15-min candle range by 3). That puts 90° at 45 pts, 120° at 60 pts, 180° at 90 pts, and 360° at 180 pts.
        - **Best Pattern to Trade:** Watch **Cardinal (90°/180°)** spokes for intraday reversals and **Trine (120°/240°)** spokes for fast option-buying breakout legs.
        - **Execution:** When Spot rejects a 90°/180° price level right inside a Cardinal/Trine time window, enter ATM CE/PE on the confirmation candle close and target the next 60° or 90° wheel spoke.
        """
    )

with st.expander("3. Circle of 24 (Wheel of 24) — Step-by-Step Nifty Intraday Procedure"):
    st.markdown(
        """
        - **Why it works:** Each cell is **15°**, so **45°, 90°, 120°, and 180°** all land on exact spokes. Using a **15-min Time Increment**, a single 24-cell ring equals **360 minutes (6 hours)**—covering nearly the entire NSE session from 09:15 AM to 03:15 PM in one unified wheel.
        - **Recommended Nifty Increments:** Set **Price Increment = 10 pts** (gives 45° = 30 pts, 90° = 60 pts, 180° = 120 pts, 360° = 240 pts) and **Time Increment = 15 min**.
        - **Best Pattern to Trade:** Ideal for trending days and expiry afternoon reversals—watch the **180° (12:15 PM)** midpoint and **270° (1:45 PM)** spoke for major directional turns.
        """
    )

with st.expander("4. Circle of 36 (Wheel of 36) — Step-by-Step Nifty Intraday Procedure"):
    st.markdown(
        """
        - **Why it works:** Each cell is **10°** (high-resolution angular wheel). On a **5-min Time Increment**, 1 full ring equals **180 minutes (3 hours)**—cleanly splitting the NSE day into Morning Session (Ring 1: 09:15–12:15) and Afternoon Session (Ring 2: 12:15–15:15).
        - **Recommended Nifty Increments:** Set **Price Increment = 5 pts** (90° = 45 pts, 120° = 60 pts, 180° = 90 pts, 360° = 180 pts) or **10 pts** on high-VIX / Budget / RBI event days.
        - **Best Pattern to Trade:** Tight scalping entries on the 5-min chart where 30°/60° minor angles act as trailing stop checkpoints during strong trends.
        """
    )

with st.expander("5. Universal Nifty Option Buyer Execution Rules (All 4 Layouts)"):
    st.markdown(
        """
        1. **Spot Only for Levels:** Never compute Gann degrees on option premiums—run all calculations on **Nifty 50 Spot** and execute in CE/PE.
        2. **Price + Time Confluence:** Highest-momentum moves happen when a horizontal Gann degree intersects a vertical Cardinal (90°) or Trine (120°) reversal time line.
        3. **Candle Close Rule:** Wait for a full **5-minute Spot candle close** beyond the degree (breakout) or a strong rejection wick closing back inside the zone (reversal).
        4. **Strike Choice:** Buy **ATM** or **1-Strike ITM** weekly options so delta tracks the Spot impulse cleanly.
        5. **Exit Discipline:** Book at the next horizontal Gann degree into the momentum spike; exit immediately if a 5-min Spot candle closes back across your trigger degree.
        """
    )
