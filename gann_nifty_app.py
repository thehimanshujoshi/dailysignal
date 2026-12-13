"""Nifty Gann- Square of 9 helper.

Install:  pip install "streamlit>=1.37" yfinance plotly pandas
Run:      streamlit run gann_nifty_app.py
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

IST = "Asia/Kolkata"
st.set_page_config(page_title="Nifty Gann Levels", layout="wide")


def gann_levels(price, angles):
    """Square of 9: a 360 degree turn adds 2 to the square root of price."""
    root = price ** 0.5
    return [round((root + s * a / 180) ** 2, 2) for a in angles for s in (-1, 1)]


@st.cache_data(ttl=55, show_spinner=False)
def fetch(period, interval):
    df = yf.Ticker("^NSEI").history(period=period, interval=interval)
    if not df.empty:
        df.index = df.index.tz_convert(IST)
    return df


def signal(candle, levels):
    """A candle that closes across or bounces off a level gives a setup."""
    o, h, l, c = candle[["Open", "High", "Low", "Close"]]
    if c > o:
        hit = [x for x in levels if l <= x < c]
        if hit:
            return "CE", max(hit)
    if c < o:
        hit = [x for x in levels if c < x <= h]
        if hit:
            return "PE", min(hit)
    return None, None


st.title("Nifty Gann levels")

now = pd.Timestamp.now(tz=IST)
try:
    daily = fetch("10d", "1d")
    prev = daily[daily.index.date < now.date()].iloc[-1]
    defaults = prev[["High", "Low", "Close"]].tolist()
    st.caption(f"Previous session filled from Yahoo Finance ({prev.name:%d %b %Y}). "
               "Check it against NSE.")
except Exception:
    defaults = [0.0, 0.0, 0.0]
    st.warning("Could not fetch data. Enter the previous day's values yourself.")

with st.sidebar:
    st.header("Previous day")
    high = st.number_input("High", value=float(defaults[0]), step=0.05)
    low = st.number_input("Low", value=float(defaults[1]), step=0.05)
    close = st.number_input("Close", value=float(defaults[2]), step=0.05)
    base_name = st.radio("Calculate levels from", ["Close", "High", "Low"])
    angles = st.multiselect("Angles", [45, 90, 135, 180, 270, 360],
                            default=[45, 90, 135, 180])

base = {"Close": close, "High": high, "Low": low}[base_name]
if base <= 0 or not angles:
    st.info("Enter the previous day's prices and pick at least one angle.")
    st.stop()

levels = sorted(set(gann_levels(base, angles) + [round(x, 2) for x in (high, low, close)]))


@st.fragment(run_every="60s")
def live():
    try:
        bars = fetch("1d", "5m")
    except Exception:
        bars = pd.DataFrame()
    t = pd.Timestamp.now(tz=IST)
    if not bars.empty:
        # today's completed candles only
        bars = bars[(bars.index.date == t.date()) &
                    (bars.index + pd.Timedelta(minutes=5) <= t)]

    if bars.empty:
        st.info("No completed 5-minute candle for today yet.")
    else:
        last = bars.iloc[-1]
        spot = last["Close"]
        side, level = signal(last, levels)
        st.metric(f"Nifty at close of {last.name:%H:%M} candle", f"{spot:,.2f}")
        if side:
            stop = last["Low"] if side == "CE" else last["High"]
            ahead = [x for x in levels if (x > spot if side == "CE" else x < spot)]
            target = (min(ahead) if side == "CE" else max(ahead)) if ahead else None
            strike = int(round(spot / 50) * 50)
            text = (f"**{side} setup** at {level:,.2f}. ATM strike {strike} {side}. "
                    f"Nifty stop {stop:,.2f}.")
            if target and abs(spot - stop) > 0:
                rr = abs(target - spot) / abs(spot - stop)
                text += f" Target {target:,.2f}. Reward to risk {rr:.1f}."
            (st.success if side == "CE" else st.error)(text)
        else:
            st.warning("No setup on the last candle. Wait.")

        fig = go.Figure(go.Candlestick(
            x=bars.index, open=bars["Open"], high=bars["High"],
            low=bars["Low"], close=bars["Close"]))
        pad = spot * 0.006
        for x in levels:
            if bars["Low"].min() - pad <= x <= bars["High"].max() + pad:
                fig.add_hline(y=x, line_dash="dot", line_width=1,
                              annotation_text=f"{x:,.0f}")
        fig.update_layout(height=520, xaxis_rangeslider_visible=False,
                          margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig)

    ref = bars.iloc[-1]["Close"] if not bars.empty else base
    st.subheader("Levels")
    st.dataframe(pd.DataFrame(
        [{"Level": x, "Type": "Resistance" if x > ref else "Support",
          "Points away": round(x - ref, 2)} for x in reversed(levels)]),
        hide_index=True)


live()
st.caption("For study and paper trading. Not financial advice. "
           "Free data may be delayed.")
