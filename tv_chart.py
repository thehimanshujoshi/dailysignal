import calendar
import json
from datetime import datetime, time, timedelta
import pandas as pd


def _to_tv_unix(dt: datetime) -> int:
    """Convert naive IST datetime to pseudo-UTC unix seconds so TV axis prints exact IST clock times."""
    return int(calendar.timegm(dt.timetuple()))


def render_tradingview_chart(
    session_df: pd.DataFrame,
    anchor_price: float,
    levels_df: pd.DataFrame,
    reversals_df: pd.DataFrame,
    interval_min: int = 5,
    height: int = 620,
) -> str:
    """Generate self-contained HTML for a modern TradingView Lightweight Charts canvas."""
    candles = []
    bar_timestamps = []

    for idx, row in session_df.iterrows():
        ts = _to_tv_unix(idx.to_pydatetime())
        bar_timestamps.append(ts)
        candles.append(
            {
                "time": ts,
                "open": round(float(row["Open"]), 2),
                "high": round(float(row["High"]), 2),
                "low": round(float(row["Low"]), 2),
                "close": round(float(row["Close"]), 2),
            }
        )

    # Pad future whitespace bars up to 15:30 IST so upcoming Gann reversal lines appear on the chart
    if not session_df.empty:
        session_date = session_df.index[0].date()
        last_dt = session_df.index[-1].to_pydatetime()
        market_close = datetime.combine(session_date, time(15, 30))
        cur = last_dt + timedelta(minutes=interval_min)
        while cur <= market_close:
            ts = _to_tv_unix(cur)
            bar_timestamps.append(ts)
            candles.append({"time": ts})
            cur += timedelta(minutes=interval_min)

    # Build horizontal Gann support/resistance price lines
    price_lines = [
        {
            "price": round(float(anchor_price), 2),
            "color": "#f59e0b",
            "title": "ANCHOR",
            "lineStyle": 1,  # Dotted
            "lineWidth": 2,
        }
    ]
    for _, r in levels_df.iterrows():
        price_lines.append(
            {
                "price": round(float(r["Resistance (CE Zone)"]), 2),
                "color": "#10b981",
                "title": f"R {r['Degree']}",
                "lineStyle": 0,
                "lineWidth": 1,
            }
        )
        price_lines.append(
            {
                "price": round(float(r["Support (PE Zone)"]), 2),
                "color": "#ef4444",
                "title": f"S {r['Degree']}",
                "lineStyle": 0,
                "lineWidth": 1,
            }
        )

    # Build vertical Gann reversal time lines snapped to nearest chart bar
    ray_colors = {
        "Cardinal (90°)": ("rgba(99, 102, 241, 0.85)", "#4f46e5"),
        "Trine (120°)": ("rgba(20, 184, 166, 0.85)", "#0d9488"),
        "Ordinal (45°)": ("rgba(148, 163, 184, 0.65)", "#475569"),
    }
    vert_lines = []
    if bar_timestamps and not reversals_df.empty:
        seen_ts = set()
        for _, trow in reversals_df.iterrows():
            target_ts = _to_tv_unix(trow["Datetime"].to_pydatetime())
            nearest_ts = min(bar_timestamps, key=lambda b: abs(b - target_ts))
            if abs(nearest_ts - target_ts) <= interval_min * 60 and nearest_ts not in seen_ts:
                seen_ts.add(nearest_ts)
                stroke_col, badge_bg = ray_colors.get(
                    trow["Ray Type"], ("rgba(148, 163, 184, 0.65)", "#475569")
                )
                vert_lines.append(
                    {
                        "time": nearest_ts,
                        "label": trow["Time (IST)"],
                        "color": stroke_col,
                        "badgeBg": badge_bg,
                        "ray": trow["Ray Type"],
                    }
                )

    candles_json = json.dumps(candles)
    price_lines_json = json.dumps(price_lines)
    vert_lines_json = json.dumps(vert_lines)

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: #0d1117;
    color: #e2e8f0;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    overflow: hidden;
  }}
  .chart-shell {{
    position: relative;
    width: 100%;
    height: {height}px;
    background: #0d1117;
    border: 1px solid #1e293b;
    border-radius: 12px;
    overflow: hidden;
  }}
  #tv-container {{
    width: 100%;
    height: 100%;
  }}
  .hud {{
    position: absolute;
    top: 10px;
    left: 14px;
    z-index: 20;
    display: flex;
    align-items: center;
    gap: 12px;
    background: rgba(15, 23, 42, 0.78);
    backdrop-filter: blur(8px);
    padding: 6px 12px;
    border-radius: 8px;
    border: 1px solid rgba(148, 163, 184, 0.18);
    font-size: 12px;
    pointer-events: none;
  }}
  .hud-title {{ font-weight: 700; color: #f8fafc; letter-spacing: 0.3px; }}
  .hud-ohlc span {{ margin-right: 8px; color: #94a3b8; }}
  .hud-ohlc b {{ color: #f8fafc; font-weight: 600; }}
  .toolbar {{
    position: absolute;
    bottom: 42px;
    left: 14px;
    z-index: 20;
    display: flex;
    gap: 6px;
  }}
  .tb-btn {{
    background: rgba(15, 23, 42, 0.85);
    color: #cbd5e1;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s ease;
  }}
  .tb-btn:hover {{ background: #1e293b; color: #ffffff; border-color: #6366f1; }}
  .legend {{
    position: absolute;
    bottom: 42px;
    right: 76px;
    z-index: 20;
    display: flex;
    gap: 10px;
    font-size: 11px;
    background: rgba(15, 23, 42, 0.75);
    padding: 4px 10px;
    border-radius: 6px;
    border: 1px solid rgba(148, 163, 184, 0.15);
    pointer-events: none;
  }}
  .dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 4px; }}
</style>
</head>
<body>
<div class="chart-shell">
  <div class="hud">
    <div class="hud-title">NIFTY 50 SPOT · {interval_min}m</div>
    <div class="hud-ohlc" id="ohlc-readout">Hover candles · Scroll to zoom · Drag to pan</div>
  </div>
  <div class="toolbar">
    <button class="tb-btn" id="btn-zin">Zoom +</button>
    <button class="tb-btn" id="btn-zout">Zoom −</button>
    <button class="tb-btn" id="btn-fit">Fit Full Day</button>
  </div>
  <div class="legend">
    <span><i class="dot" style="background:#4f46e5;"></i>Cardinal 90°</span>
    <span><i class="dot" style="background:#0d9488;"></i>Trine 120°</span>
    <span><i class="dot" style="background:#64748b;"></i>Ordinal 45°</span>
  </div>
  <div id="tv-container"></div>
</div>

<script>
  const candles = {candles_json};
  const priceLines = {price_lines_json};
  const vertLines = {vert_lines_json};

  class VerticalLinesPrimitive {{
    constructor(lines) {{
      this._lines = lines;
      this._chart = null;
      this._paneView = {{
        renderer: () => ({{
          draw: (target) => {{
            if (!this._chart) return;
            target.useMediaCoordinateSpace((scope) => {{
              const ctx = scope.context;
              const h = scope.mediaSize.height;
              const w = scope.mediaSize.width;
              const ts = this._chart.timeScale();
              ctx.save();
              for (const line of this._lines) {{
                const x = ts.timeToCoordinate(line.time);
                if (x === null || x < 0 || x > w) continue;
                ctx.beginPath();
                ctx.setLineDash([4, 4]);
                ctx.strokeStyle = line.color;
                ctx.lineWidth = 1.25;
                ctx.moveTo(x, 24);
                ctx.lineTo(x, h);
                ctx.stroke();

                ctx.setLineDash([]);
                ctx.font = '600 10px Inter, -apple-system, sans-serif';
                const tw = ctx.measureText(line.label).width + 10;
                const rx = x - tw / 2;
                ctx.fillStyle = line.badgeBg;
                if (ctx.roundRect) {{
                  ctx.beginPath();
                  ctx.roundRect(rx, 5, tw, 16, 4);
                  ctx.fill();
                }} else {{
                  ctx.fillRect(rx, 5, tw, 16);
                }}
                ctx.fillStyle = '#f8fafc';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText(line.label, x, 13);
              }}
              ctx.restore();
            }});
          }}
        }})
      }};
    }}
    attached({{ chart }}) {{ this._chart = chart; }}
    detached() {{ this._chart = null; }}
    paneViews() {{ return [this._paneView]; }}
  }}

  const container = document.getElementById('tv-container');
  const chart = LightweightCharts.createChart(container, {{
    width: container.clientWidth,
    height: container.clientHeight,
    layout: {{
      background: {{ type: LightweightCharts.ColorType.Solid, color: '#0d1117' }},
      textColor: '#94a3b8',
      fontSize: 12,
    }},
    grid: {{
      vertLines: {{ color: 'rgba(30, 41, 59, 0.45)' }},
      horzLines: {{ color: 'rgba(30, 41, 59, 0.45)' }},
    }},
    crosshair: {{
      mode: LightweightCharts.CrosshairMode.Normal,
      vertLine: {{ color: '#6366f1', labelBackgroundColor: '#4f46e5' }},
      horzLine: {{ color: '#6366f1', labelBackgroundColor: '#4f46e5' }},
    }},
    rightPriceScale: {{
      borderColor: '#1e293b',
      scaleMargins: {{ top: 0.12, bottom: 0.12 }},
    }},
    timeScale: {{
      borderColor: '#1e293b',
      timeVisible: true,
      secondsVisible: false,
      rightOffset: 4,
      barSpacing: 11,
      minBarSpacing: 3,
    }},
    handleScroll: {{ mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true }},
    handleScale: {{ axisPressedMouseMove: true, mouseWheel: true, pinch: true }},
  }});

  const candleSeries = chart.addCandlestickSeries({{
    upColor: '#22c55e',
    downColor: '#ef4444',
    borderUpColor: '#22c55e',
    borderDownColor: '#ef4444',
    wickUpColor: '#22c55e',
    wickDownColor: '#ef4444',
  }});

  candleSeries.setData(candles);

  for (const pl of priceLines) {{
    candleSeries.createPriceLine({{
      price: pl.price,
      color: pl.color,
      lineWidth: pl.lineWidth,
      lineStyle: pl.lineStyle,
      axisLabelVisible: true,
      title: pl.title,
    }});
  }}

  if (vertLines.length > 0) {{
    candleSeries.attachPrimitive(new VerticalLinesPrimitive(vertLines));
  }}

  chart.timeScale().fitContent();

  // Live OHLC HUD on hover
  const ohlcEl = document.getElementById('ohlc-readout');
  chart.subscribeCrosshairMove((param) => {{
    if (!param.time || !param.seriesData) return;
    const bar = param.seriesData.get(candleSeries);
    if (!bar || bar.open === undefined) return;
    const chgColor = bar.close >= bar.open ? '#22c55e' : '#ef4444';
    ohlcEl.innerHTML =
      `<span>O <b>${{bar.open.toFixed(2)}}</b></span>` +
      `<span>H <b>${{bar.high.toFixed(2)}}</b></span>` +
      `<span>L <b>${{bar.low.toFixed(2)}}</b></span>` +
      `<span>C <b style="color:${{chgColor}}">${{bar.close.toFixed(2)}}</b></span>`;
  }});

  // Toolbar zoom controls
  const zoomBy = (factor) => {{
    const range = chart.timeScale().getVisibleLogicalRange();
    if (!range) return;
    const mid = (range.from + range.to) / 2;
    const half = ((range.to - range.from) / 2) * factor;
    chart.timeScale().setVisibleLogicalRange({{ from: mid - half, to: mid + half }});
  }};
  document.getElementById('btn-zin').onclick = () => zoomBy(0.72);
  document.getElementById('btn-zout').onclick = () => zoomBy(1.38);
  document.getElementById('btn-fit').onclick = () => chart.timeScale().fitContent();

  new ResizeObserver(() => {{
    chart.applyOptions({{ width: container.clientWidth, height: container.clientHeight }});
  }}).observe(container);
</script>
</body>
</html>
"""
