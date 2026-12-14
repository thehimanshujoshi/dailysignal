"""Indicators for the Gann app. Add your own: write a function, register it in REGISTRY."""
import pandas as pd
import streamlit as st


def sma(df, length):
    return {"SMA": df.Close.rolling(length).mean()}


def ema(df, length):
    return {"EMA": df.Close.ewm(span=length, adjust=False).mean()}


def wma(df, length):
    w = pd.Series(range(1, length + 1))
    return {"WMA": df.Close.rolling(length).apply(lambda x: (x * w).sum() / w.sum(), raw=True)}


def bollinger(df, length, mult):
    mid, sd = df.Close.rolling(length).mean(), df.Close.rolling(length).std(ddof=0)
    return {"Upper": mid + mult * sd, "Basis": mid, "Lower": mid - mult * sd}


def rma(x, length):
    return x.ewm(alpha=1 / length, adjust=False, min_periods=length).mean()


def atr(df, length):
    pc = df.Close.shift()
    tr = pd.concat([df.High - df.Low, (df.High - pc).abs(), (df.Low - pc).abs()], axis=1).max(axis=1)
    return {"ATR": rma(tr, length)}


def supertrend(df, length, mult):
    a, mid = atr(df, length)["ATR"], (df.High + df.Low) / 2
    up, dn, close = (mid - mult * a).tolist(), (mid + mult * a).tolist(), df.Close.tolist()
    out, trend = [float("nan")] * len(df), 1
    for i in range(1, len(df)):
        if pd.isna(a.iloc[i - 1]):
            continue
        if close[i - 1] > up[i - 1]:
            up[i] = max(up[i], up[i - 1])
        if close[i - 1] < dn[i - 1]:
            dn[i] = min(dn[i], dn[i - 1])
        if close[i] > dn[i - 1]:
            trend = 1
        elif close[i] < up[i - 1]:
            trend = -1
        out[i] = up[i] if trend == 1 else dn[i]
    return {"Supertrend": pd.Series(out, index=df.index)}


def rsi(df, length):
    d = df.Close.diff()
    gain, loss = rma(d.clip(lower=0), length), rma(-d.clip(upper=0), length)
    return {"RSI": 100 - 100 / (1 + gain / loss)}


def macd(df, fast, slow, smooth):
    line = ema(df, fast)["EMA"] - ema(df, slow)["EMA"]
    sig = line.ewm(span=smooth, adjust=False).mean()
    return {"MACD": line, "Signal": sig}


def stochastic(df, length, smooth):
    lo, hi = df.Low.rolling(length).min(), df.High.rolling(length).max()
    k = 100 * (df.Close - lo) / (hi - lo)
    return {"%K": k, "%D": k.rolling(smooth).mean()}


# name: (function, default settings, drawn on the price chart?)
REGISTRY = {
    "EMA": (ema, {"length": 20}, True),
    "SMA": (sma, {"length": 50}, True),
    "WMA": (wma, {"length": 20}, True),
    "Bollinger Bands": (bollinger, {"length": 20, "mult": 2.0}, True),
    "Supertrend": (supertrend, {"length": 10, "mult": 3.0}, True),
    "RSI": (rsi, {"length": 14}, False),
    "MACD": (macd, {"fast": 12, "slow": 26, "smooth": 9}, False),
    "Stochastic": (stochastic, {"length": 14, "smooth": 3}, False),
    "ATR": (atr, {"length": 14}, False),
}
COLORS = ["#38bdf8", "#a78bfa", "#f472b6", "#facc15", "#34d399"]


def sidebar():
    chosen = []
    with st.sidebar:
        st.header("Indicators")
        for i, name in enumerate(st.multiselect("Add indicators", list(REGISTRY))):
            with st.expander(f"{name} settings"):
                args = {k: st.number_input(k, min_value=type(v)(1), value=v, key=f"{name}-{k}")
                        for k, v in REGISTRY[name][1].items()}
                color = st.color_picker("Color", COLORS[i % len(COLORS)], key=f"{name}-color")
            chosen.append((name, args, color))
    return chosen


def compute(df, chosen, times):
    overlays, panes = [], []
    for name, args, color in chosen:
        fn, _, on_price = REGISTRY[name]
        lines = []
        for j, (label, s) in enumerate(fn(df, **args).items()):
            data = [{"time": t} if pd.isna(v) else {"time": t, "value": float(v)}
                    for t, v in zip(times, s)]
            second = not on_price and j == 1
            lines.append({"name": label, "color": "#f59e0b" if second else color, "data": data})
        if on_price:
            overlays += lines
        else:
            panes.append({"name": name, "lines": lines})
    return overlays, panes
