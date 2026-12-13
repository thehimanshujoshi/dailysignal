import math
from datetime import datetime, time, timedelta
import pandas as pd
import streamlit as st
import yfinance as yf

LAYOUT_CONFIG = {
    "Square of 9": {
        "mode": "square",
        "cells_per_ring": None,
        "deg_per_cell": None,
        "available_angles": [22.5, 45.0, 90.0, 135.0, 180.0, 270.0, 360.0],
        "default_angles": [45.0, 90.0, 180.0, 360.0],
        "default_price_inc": 1.0,
        "default_time_inc": 5,
        "default_rings": 4,
    },
    "Circle of 12": {
        "mode": "circle",
        "cells_per_ring": 12,
        "deg_per_cell": 30.0,
        "available_angles": [30.0, 60.0, 90.0, 120.0, 180.0, 240.0, 270.0, 360.0],
        "default_angles": [60.0, 90.0, 120.0, 180.0, 360.0],
        "default_price_inc": 15.0,
        "default_time_inc": 5,
        "default_rings": 5,
    },
    "Circle of 24": {
        "mode": "circle",
        "cells_per_ring": 24,
        "deg_per_cell": 15.0,
        "available_angles": [30.0, 45.0, 60.0, 90.0, 120.0, 135.0, 180.0, 270.0, 360.0],
        "default_angles": [45.0, 90.0, 120.0, 180.0, 360.0],
        "default_price_inc": 10.0,
        "default_time_inc": 15,
        "default_rings": 3,
    },
    "Circle of 36": {
        "mode": "circle",
        "cells_per_ring": 36,
        "deg_per_cell": 10.0,
        "available_angles": [30.0, 60.0, 90.0, 120.0, 180.0, 240.0, 270.0, 360.0],
        "default_angles": [60.0, 90.0, 120.0, 180.0, 360.0],
        "default_price_inc": 5.0,
        "default_time_inc": 5,
        "default_rings": 3,
    },
}


def calculate_price_levels(
    layout: str,
    anchor_price: float,
    angles: list[float],
    price_increment: float = 10.0,
) -> pd.DataFrame:
    """Compute Resistance (+) and Support (-) Spot levels for SO9 or Circle of 12/24/36."""
    cfg = LAYOUT_CONFIG[layout]
    rows = []

    for angle in sorted(angles):
        if cfg["mode"] == "square":
            root = math.sqrt(anchor_price)
            step = angle / 180.0
            res = round((root + step) ** 2, 2)
            sup = round((root - step) ** 2, 2)
            cells_label = "Spiral"
        else:
            cells = angle / cfg["deg_per_cell"]
            delta = cells * price_increment
            res = round(anchor_price + delta, 2)
            sup = round(anchor_price - delta, 2)
            cells_label = f"{cells:g}"

        rows.append(
            {
                "Degree": f"{angle:g}°",
                "Angle_Num": angle,
                "Cells": cells_label,
                "Resistance (CE Zone)": res,
                "Res Distance (pts)": round(res - anchor_price, 2),
                "Support (PE Zone)": sup,
                "Sup Distance (pts)": round(anchor_price - sup, 2),
            }
        )
    return pd.DataFrame(rows)


def generate_so9_spiral(rings: int = 4) -> dict[int, tuple[int, int]]:
    """Generate clockwise Square of 9 (x, y) grid coordinates centered at (0, 0)."""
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


def build_time_cycles(
    layout: str,
    anchor_date,
    anchor_time: time,
    interval_min: int = 5,
    rings: int = 4,
):
    """Build cell metadata for visualizers and intraday reversal timestamps up to 15:30 IST."""
    cfg = LAYOUT_CONFIG[layout]
    start_dt = datetime.combine(anchor_date, anchor_time)
    market_close = datetime.combine(anchor_date, time(15, 30))

    cells_meta = []
    reversal_rows = []

    if cfg["mode"] == "square":
        coords = generate_so9_spiral(rings=rings)
        for cell_num, (x, y) in coords.items():
            cell_dt = start_dt + timedelta(minutes=(cell_num - 1) * interval_min)
            label = cell_dt.strftime("%H:%M")
            row_idx = rings - y
            col_idx = x + rings
            ring_num = max(abs(x), abs(y))

            if x == 0 and y == 0:
                ray_type = "Anchor (0°)"
                angle_deg = 0.0
            elif x == 0 or y == 0:
                ray_type = "Cardinal (90°)"
                angle_deg = 90.0 if (x == 0 and y > 0) else (270.0 if x == 0 else (0.0 if x > 0 else 180.0))
            elif abs(x) == abs(y):
                ray_type = "Ordinal (45°)"
                angle_deg = 45.0
            else:
                ray_type = "Normal"
                angle_deg = round((math.degrees(math.atan2(y, x)) + 360) % 360, 1)

            cells_meta.append(
                {
                    "cell": cell_num,
                    "row": row_idx,
                    "col": col_idx,
                    "ring": ring_num,
                    "angle": angle_deg,
                    "time_str": label,
                    "ray_type": ray_type,
                    "in_session": cell_dt <= market_close,
                }
            )

            if ray_type in ("Cardinal (90°)", "Ordinal (45°)") and cell_dt <= market_close:
                reversal_rows.append(
                    {
                        "Time (IST)": label,
                        "Datetime": cell_dt,
                        "Cell #": cell_num,
                        "Ring": ring_num,
                        "Angle": f"{angle_deg:g}°",
                        "Ray Type": ray_type,
                    }
                )
    else:
        n_spokes = cfg["cells_per_ring"]
        deg_step = cfg["deg_per_cell"]
        for ring in range(1, rings + 1):
            for spoke in range(n_spokes):
                cell_num = (ring - 1) * n_spokes + spoke + 1
                angle_deg = round(spoke * deg_step, 1)
                cell_dt = start_dt + timedelta(minutes=(cell_num - 1) * interval_min)
                label = cell_dt.strftime("%H:%M")

                if ring == 1 and spoke == 0:
                    ray_type = "Anchor (0°)"
                elif angle_deg % 90 == 0:
                    ray_type = "Cardinal (90°)"
                elif angle_deg % 120 == 0:
                    ray_type = "Trine (120°)"
                elif angle_deg % 45 == 0:
                    ray_type = "Ordinal (45°)"
                else:
                    ray_type = "Normal"

                cells_meta.append(
                    {
                        "cell": cell_num,
                        "ring": ring,
                        "spoke": spoke,
                        "angle": angle_deg,
                        "time_str": label,
                        "ray_type": ray_type,
                        "in_session": cell_dt <= market_close,
                    }
                )

                if ray_type in ("Cardinal (90°)", "Trine (120°)", "Ordinal (45°)") and cell_dt <= market_close:
                    reversal_rows.append(
                        {
                            "Time (IST)": label,
                            "Datetime": cell_dt,
                            "Cell #": cell_num,
                            "Ring": ring,
                            "Angle": f"{angle_deg:g}°",
                            "Ray Type": ray_type,
                        }
                    )

    if reversal_rows:
        reversals_df = pd.DataFrame(reversal_rows).sort_values("Datetime").reset_index(drop=True)
    else:
        reversals_df = pd.DataFrame(columns=["Time (IST)", "Datetime", "Cell #", "Ring", "Angle", "Ray Type"])
    return cells_meta, reversals_df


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
    """Fetch latest NSE session intraday Nifty 50 Spot candles via Yahoo Finance."""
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

    latest_date = df.index[-1].date()
    session_df = df[df.index.date == latest_date].copy()
    session_df.index = session_df.index.tz_localize(None)
    session_df = session_df[~session_df.index.duplicated(keep="last")].sort_index()
    return session_df
