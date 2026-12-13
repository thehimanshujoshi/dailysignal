import math
from datetime import datetime, time, timedelta
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="Nifty 50 Gannzilla Square of 9 Intraday",
    layout="wide",
)

# --- Core Gann Square of 9 Calculations ---

def calculate_so9_price_levels(anchor_price: float, angles: list[float]) -> pd.DataFrame:
    """Compute Square of 9 resistance (+) and support (-) levels using (sqrt(P) +/- angle/180)^2."""
    root = math.sqrt(anchor_price)
    rows = []
    for angle in sorted(angles):
        step = angle / 180.0
        res = round((root + step) ** 2, 2)
        sup = round((root - step) ** 2, 2)
        rows.append(
            {
                "Degree": f"{angle:g}°",
                "Angle_Num": angle,
                "Resistance (CE Zone)": res,
                "Res Distance (pts)": round(res - anchor_price, 2),
                "Support (PE Zone)": sup,
                "Sup Distance (pts)": round(anchor_price - sup, 2),
            }
        )
    return pd.DataFrame(rows)


def generate_so9_spiral(rings: int = 4) -> dict[int, tuple[int, int]]:
    """Generate clockwise Square of 9 coordinates centered at (0, 0) for cells 1..(2*rings+1)^2."""
    coords = {1: (0, 0)}
    x, y = 0, 0
    num = 1
    for k in range(1, rings + 1):
        x -= 1
        num += 1
        coords[num] = (x, y)
        for _ in range(2 * k - 1):
            y += 1
            num += 1
            coords[num] = (x, y)
        for _ in range(2 * k):
            x += 1
            num += 1
            coords[num] = (x, y)
        for _ in range(2 * k):
            y -= 1
            num += 1
            coords[num] = (x, y)
        for _ in range(2 * k):
            x -= 1
            num += 1
            coords[num] = (x, y)
    return coords


def build_time_cycle_data(
    anchor_date,
    anchor_time: time,
    interval_min: int = 5,
    rings: int = 4,
):
    """Map Square of 9 cells to IST timestamps and classify Cardinal (90°) vs Ordinal (45°) rays."""
    coords = generate_so9_spiral(rings=rings)
    start_dt = datetime.combine(anchor_date, anchor_time)
    market_close = datetime.combine(anchor_date, time(15, 30))

    grid_size = 2 * rings + 1
    text_grid = np.full((grid_size, grid_size), "", dtype=object)
    color_grid = np.zeros((grid_size, grid_size), dtype=int)

    reversal_rows = []

    for cell_num, (x, y) in coords.items():
        cell_dt = start_dt + timedelta(minutes=(cell_num - 1) * interval_min)
        label = cell_dt.strftime("%H:%M")

        row_idx = rings - y  # top row is +rings
        col_idx = x + rings  # leftmost col is -rings
        text_grid[row_idx, col_idx] = f"{label}\n(#{cell_num})"

        if x == 0 and y == 0:
            ray_type = "Anchor (Center)"
            color_grid[row_idx, col_idx] = 3
        elif x == 0 or y == 0:
            ray_type = "Cardinal (90°)"
            color_grid[row_idx, col_idx] = 2
        elif abs(x) == abs(y):
            ray_type = "Ordinal (45°)"
            color_grid[row_idx, col_idx] = 1
        else:
            ray_type = "Normal"
            color_grid[row_idx, col_idx] = 0

        if ray_type in ("Cardinal (90°)", "Ordinal (45°)") and cell_dt <= market_close:
            reversal_rows.append(
                {
                    "Time (IST)": label,
                    "Datetime": cell_dt,
                    "Cell #": cell_num,
                    "Ray Type": ray_type,
                }
            )

    reversals_df = pd.DataFrame(reversal_rows).sort_values("Datetime").reset_index(drop=True)
    return text_grid, color_grid, reversals_df


def suggest_option_strikes(spot_price: float, step: int = 50) -> dict:
    """Return nearest ATM and 1-Strike ITM Call and Put strikes for Nifty 50."""
    atm = int(round(spot_price / step) * step)
    return {
        "ATM": atm,
        "CE_ATM": f"NIFTY {atm} CE",
        "CE_1_ITM": f"NIFTY {atm - step} CE",
        "PE_ATM": f"NIFTY {atm} PE",
        "PE_1_ITM": f"NIFTY {atm + step} PE",
    }


@st.cache_data(ttl=60)
def fetch_nifty_intraday(interval: str = "5m") -> pd.DataFrame:
    """Fetch recent intraday Nifty 50 Spot candles from Yahoo Finance and return the latest session."""
    df = yf.download("^NSEI", period="5d", interval=interval, progress=False)
    if df.empty:
        return pd.DataFrame()

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata")
    else:
        df.index = df.index.tz_convert("Asia/Kolkata")

    # Keep only the most recent trading session
    latest_date = df.index[-1].date()
    session_df = df[df.index.date == latest_date].copy()
    session_df.index = session_df.index.tz_localize(None)
    return session_df


# --- Sidebar Configuration ---

st.sidebar.title("Gannzilla SO9 Controls")

chart_interval = st.sidebar.selectbox("Intraday Chart Timeframe", ["5m", "15m"], index=0)
refresh_btn = st.sidebar.button("Refresh Live Nifty Spot")
if refresh_btn:
    st.cache_data.clear()

session_df = fetch_nifty_intraday(interval=chart_interval)
has_live_data = not session_df.empty

if has_live_data:
    latest_close = float(session_df["Close"].iloc[-1])
    first_candle = session_df.iloc[0]
    first_15m = session_df.iloc[:3] if chart_interval == "5m" else session_df.iloc[:1]
    session_date = session_df.index[0].date()

    anchor_mode = st.sidebar.selectbox(
        "Price Anchor Reference",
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
        st.sidebar.caption(f"Selected Anchor: **{anchor_price:,.2f}**")
else:
    st.sidebar.warning("Live feed unavailable. Running in Manual Spot mode.")
    session_date = datetime.now().date()
    anchor_price = st.sidebar.number_input("Anchor Price (Nifty Spot)", value=24500.0, step=10.0)
    latest_close = st.sidebar.number_input("Current Nifty Spot Price", value=anchor_price, step=5.0)

selected_angles = st.sidebar.multiselect(
    "Active Gann Degrees",
    options=[22.5, 45.0, 90.0, 135.0, 180.0, 270.0, 360.0],
    default=[45.0, 90.0, 180.0, 360.0],
)

st.sidebar.divider()
st.sidebar.subheader("Time Cycle Settings")
time_anchor = st.sidebar.time_input("Time Anchor (IST)", value=time(9, 15))
time_increment = st.sidebar.selectbox("Time Grid Increment (mins)", [5, 15], index=0)
ray_filter = st.sidebar.multiselect(
    "Plot Reversal Rays",
    options=["Cardinal (90°)", "Ordinal (45°)"],
    default=["Cardinal (90°)", "Ordinal (45°)"],
)

# --- Compute Levels & Reversal Times ---

if not selected_angles:
    st.error("Select at least one Gann degree in the sidebar.")
    st.stop()

levels_df = calculate_so9_price_levels(anchor_price, selected_angles)
text_grid, color_grid, reversals_df = build_time_cycle_data(
    anchor_date=session_date,
    anchor_time=time_anchor,
    interval_min=time_increment,
    rings=4,
)
filtered_reversals = reversals_df[reversals_df["Ray Type"].isin(ray_filter)]
strikes = suggest_option_strikes(latest_close, step=50)

# Find nearest Gann resistance and support around current Spot
all_res = sorted(levels_df["Resistance (CE Zone)"].tolist())
all_sup = sorted(levels_df["Support (PE Zone)"].tolist(), reverse=True)
next_res = next((r for r in all_res if r > latest_close), all_res[-1])
next_sup = next((s for s in all_sup if s < latest_close), all_sup[-1])

# --- Header & Live Trade Execution Strip ---

st.title("Nifty 50 Gannzilla Square of 9 — Intraday Buyer Dashboard")
st.caption(f"Session Date: {session_date} | Anchor: {anchor_price:,.2f} | All levels calculated on Nifty 50 Spot")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Nifty 50 Spot", f"{latest_close:,.2f}")
c2.metric("Next Gann Resistance", f"{next_res:,.2f}", f"+{next_res - latest_close:.1f} pts")
c3.metric("Next Gann Support", f"{next_sup:,.2f}", f"-{latest_close - next_sup:.1f} pts")
c4.metric("Call Buy Strikes", strikes["CE_ATM"], f"1-ITM: {strikes['CE_1_ITM']}")
c5.metric("Put Buy Strikes", strikes["PE_ATM"], f"1-ITM: {strikes['PE_1_ITM']}")

# --- Main Tabs ---

tab_chart, tab_levels, tab_time = st.tabs(
    ["Live Spot Chart & Confluence", "Price Levels & Trade Setup", "Square of 9 Time Grid"]
)

with tab_chart:
    if has_live_data:
        fig = go.Figure(
            data=[
                go.Candlestick(
                    x=session_df.index,
                    open=session_df["Open"],
                    high=session_df["High"],
                    low=session_df["Low"],
                    close=session_df["Close"],
                    name="Nifty 50 Spot",
                )
            ]
        )

        # Plot Anchor line
        fig.add_hline(
            y=anchor_price,
            line_dash="dot",
            line_color="#F59E0B",
            annotation_text=f"Anchor {anchor_price:.1f}",
            annotation_position="top left",
        )

        # Plot Gann Resistance & Support lines
        for _, row in levels_df.iterrows():
            fig.add_hline(
                y=row["Resistance (CE Zone)"],
                line_dash="solid",
                line_width=1.2,
                line_color="#10B981",
                annotation_text=f"R {row['Degree']}: {row['Resistance (CE Zone)']:.1f}",
                annotation_position="top right",
            )
            fig.add_hline(
                y=row["Support (PE Zone)"],
                line_dash="solid",
                line_width=1.2,
                line_color="#EF4444",
                annotation_text=f"S {row['Degree']}: {row['Support (PE Zone)']:.1f}",
                annotation_position="bottom right",
            )

        # Plot Gann Reversal Vertical Time Lines
        for _, trow in filtered_reversals.iterrows():
            line_col = "#6366F1" if trow["Ray Type"] == "Cardinal (90°)" else "#94A3B8"
            fig.add_vline(
                x=trow["Datetime"],
                line_dash="dash",
                line_width=1,
                line_color=line_col,
            )
            fig.add_annotation(
                x=trow["Datetime"],
                y=1.02,
                yref="paper",
                text=trow["Time (IST)"],
                showarrow=False,
                font=dict(size=9, color=line_col),
                textangle=-90,
            )

        fig.update_layout(
            height=640,
            xaxis_rangeslider_visible=False,
            template="plotly_dark",
            margin=dict(l=20, r=20, t=50, b=20),
            yaxis_title="Nifty 50 Spot",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Purple dashed lines = Cardinal (90°) reversal times | Grey dashed lines = Ordinal (45°) reversal times. "
            "Wait for a 5-min candle close confirming a breakout or rejection at price-time intersections."
        )
    else:
        st.info("Live Yahoo Finance candles are currently unavailable. Use Tab 2 and Tab 3 for manual trading levels.")

with tab_levels:
    st.subheader("Square of 9 Intraday Spot Levels")
    display_df = levels_df.drop(columns=["Angle_Num"])
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Quick Buyer Trade Planner (Spot-Anchored)")
    col_ce, col_pe = st.columns(2)

    with col_ce:
        st.markdown("**Bullish Setup (Call Buy)**")
        st.write(f"- **Primary Strikes:** `{strikes['CE_ATM']}` or `{strikes['CE_1_ITM']}`")
        if len(all_res) >= 2:
            st.write(f"- **Breakout Trigger:** 5-min Spot close above **{all_res[0]:,.2f}**")
            st.write(f"- **Target 1 (Next Degree):** **{all_res[1]:,.2f}**")
            st.write(f"- **Spot Stop-Loss:** 5-min close back below **{anchor_price:,.2f}** (or broken degree)")

    with col_pe:
        st.markdown("**Bearish Setup (Put Buy)**")
        st.write(f"- **Primary Strikes:** `{strikes['PE_ATM']}` or `{strikes['PE_1_ITM']}`")
        if len(all_sup) >= 2:
            st.write(f"- **Breakdown Trigger:** 5-min Spot close below **{all_sup[0]:,.2f}**")
            st.write(f"- **Target 1 (Next Degree):** **{all_sup[1]:,.2f}**")
            st.write(f"- **Spot Stop-Loss:** 5-min close back above **{anchor_price:,.2f}** (or broken degree)")

with tab_time:
    st.subheader(f"Square of 9 Time Spiral ({time_increment}-min steps from {time_anchor.strftime('%H:%M')} IST)")
    col_grid, col_list = st.columns([2, 1])

    with col_grid:
        heatmap = go.Figure(
            data=go.Heatmap(
                z=color_grid,
                text=text_grid,
                texttemplate="%{text}",
                textfont={"size": 10},
                colorscale=[
                    [0.0, "#1E293B"],  # Normal cell
                    [0.33, "#334155"], # Ordinal 45°
                    [0.66, "#4F46E5"], # Cardinal 90°
                    [1.0, "#D97706"],  # Anchor center
                ],
                showscale=False,
                xgap=2,
                ygap=2,
            )
        )
        heatmap.update_layout(
            height=560,
            template="plotly_dark",
            xaxis=dict(showticklabels=False, showgrid=False),
            yaxis=dict(showticklabels=False, showgrid=False, autorange="reversed"),
            margin=dict(l=10, r=10, t=20, b=10),
        )
        st.plotly_chart(heatmap, use_container_width=True)

    with col_list:
        st.markdown("**Today's Reversal Time Windows**")
        st.dataframe(
            filtered_reversals[["Time (IST)", "Cell #", "Ray Type"]],
            use_container_width=True,
            hide_index=True,
            height=520,
        )
