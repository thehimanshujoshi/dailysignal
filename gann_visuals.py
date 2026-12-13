import math


def render_so9_matrix_html(cells_meta: list[dict], rings: int = 4, height: int = 580) -> str:
    """Render an interactive modern dark-mode CSS grid for Square of 9."""
    grid_size = 2 * rings + 1
    cell_map = {(c["row"], c["col"]): c for c in cells_meta}

    cls_lookup = {
        "Anchor (0°)": "cell-anchor",
        "Cardinal (90°)": "cell-cardinal",
        "Ordinal (45°)": "cell-ordinal",
        "Normal": "cell-normal",
    }

    tiles = []
    for r in range(grid_size):
        for col in range(grid_size):
            c = cell_map.get((r, col))
            if not c:
                tiles.append("<div class='cell cell-normal'></div>")
                continue
            css_cls = cls_lookup.get(c["ray_type"], "cell-normal")
            dim_cls = "" if c["in_session"] else " cell-dim"
            tiles.append(
                f"<div class='cell {css_cls}{dim_cls}' "
                f"data-info='Cell #{c['cell']} · {c['time_str']} IST · Ring {c['ring']} · {c['ray_type']}'>"
                f"<div class='t'>{c['time_str']}</div>"
                f"<div class='n'>#{c['cell']}</div>"
                f"</div>"
            )

    tiles_html = "".join(tiles)
    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: #0d1117;
    color: #e2e8f0;
    font-family: 'Inter', -apple-system, sans-serif;
    padding: 10px;
  }}
  .info-bar {{
    background: #161b26;
    border: 1px solid #263042;
    border-radius: 10px;
    padding: 9px 14px;
    font-size: 13px;
    font-weight: 600;
    color: #c7d2fe;
    margin-bottom: 12px;
    text-align: center;
  }}
  .matrix {{
    display: grid;
    grid-template-columns: repeat({grid_size}, 1fr);
    gap: 5px;
    max-width: 540px;
    margin: 0 auto;
  }}
  .cell {{
    aspect-ratio: 1 / 1;
    border-radius: 7px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    transition: transform 0.14s ease, border-color 0.14s ease;
    border: 1px solid rgba(148, 163, 184, 0.12);
    user-select: none;
  }}
  .cell:hover {{
    transform: scale(1.1);
    z-index: 10;
    border-color: #ffffff;
    box-shadow: 0 0 14px rgba(99, 102, 241, 0.45);
  }}
  .cell-anchor {{ background: linear-gradient(135deg, #f59e0b, #d97706); color: #0f172a; font-weight: 800; }}
  .cell-cardinal {{ background: linear-gradient(135deg, #4f46e5, #3730a3); color: #f8fafc; }}
  .cell-ordinal {{ background: linear-gradient(135deg, #1e293b, #334155); color: #cbd5e1; border-color: #475569; }}
  .cell-normal {{ background: #131926; color: #64748b; }}
  .cell-dim {{ opacity: 0.38; }}
  .t {{ font-size: 11px; font-weight: 700; line-height: 1.1; }}
  .n {{ font-size: 9px; opacity: 0.78; margin-top: 2px; }}
</style>
</head>
<body>
  <div class="info-bar" id="info">Hover any Square of 9 cell to inspect its IST Time, Ring & Ray</div>
  <div class="matrix">{tiles_html}</div>
  <script>
    const bar = document.getElementById('info');
    document.querySelectorAll('.cell').forEach(el => {{
      el.addEventListener('mouseenter', () => {{
        if (el.dataset.info) bar.textContent = el.dataset.info;
      }});
    }});
  </script>
</body>
</html>
"""


def render_circle_wheel_html(
    cells_meta: list[dict],
    cells_per_ring: int,
    rings: int = 4,
    title: str = "Circle of 12",
    height: int = 620,
) -> str:
    """Render an interactive concentric SVG Wheel for Circle of 12, 24, or 36."""
    cx, cy = 290.0, 290.0
    r0 = 42.0
    r_max = 248.0
    dr = (r_max - r0) / rings
    step_deg = 360.0 / cells_per_ring

    fill_lookup = {
        "Anchor (0°)": "#f59e0b",
        "Cardinal (90°)": "#4f46e5",
        "Trine (120°)": "#0d9488",
        "Ordinal (45°)": "#334155",
        "Normal": "#161d2d",
    }

    wedges_svg = []
    labels_svg = []

    for c in cells_meta:
        r = c["ring"]
        s = c["spoke"]
        ri = r0 + (r - 1) * dr
        ro = r0 + r * dr

        mid_deg = s * step_deg - 90.0  # 0° starts at 12 o'clock, clockwise
        a1 = math.radians(mid_deg - step_deg / 2.0)
        a2 = math.radians(mid_deg + step_deg / 2.0)

        x1, y1 = cx + ri * math.cos(a1), cy + ri * math.sin(a1)
        x2, y2 = cx + ro * math.cos(a1), cy + ro * math.sin(a1)
        x3, y3 = cx + ro * math.cos(a2), cy + ro * math.sin(a2)
        x4, y4 = cx + ri * math.cos(a2), cy + ri * math.sin(a2)

        path_d = (
            f"M {x1:.2f} {y1:.2f} L {x2:.2f} {y2:.2f} "
            f"A {ro:.2f} {ro:.2f} 0 0 1 {x3:.2f} {y3:.2f} "
            f"L {x4:.2f} {y4:.2f} "
            f"A {ri:.2f} {ri:.2f} 0 0 0 {x1:.2f} {y1:.2f} Z"
        )
        fill = fill_lookup.get(c["ray_type"], "#161d2d")
        opacity = "0.95" if c["in_session"] else "0.32"
        info_str = (
            f"Cell #{c['cell']} · {c['time_str']} IST · Ring {r} · "
            f"{c['angle']:g}° ({c['ray_type']})"
        )

        wedges_svg.append(
            f"<path class='wedge' d='{path_d}' fill='{fill}' fill-opacity='{opacity}' "
            f"stroke='#0b0f19' stroke-width='1.3' data-info='{info_str}' />"
        )

        # Draw crisp text labels inside wedges where readable
        rm = (ri + ro) / 2.0
        lx = cx + rm * math.cos(math.radians(mid_deg))
        ly = cy + rm * math.sin(math.radians(mid_deg))

        show_label = (
            cells_per_ring <= 12
            or (cells_per_ring == 24 and (r >= 2 or c["ray_type"] != "Normal"))
            or (cells_per_ring == 36 and c["ray_type"] != "Normal")
        )
        if show_label:
            fsize = 9.5 if cells_per_ring == 12 else (7.8 if cells_per_ring == 24 else 7.2)
            text_col = "#0f172a" if c["ray_type"] == "Anchor (0°)" else "#f1f5f9"
            labels_svg.append(
                f"<text x='{lx:.1f}' y='{ly:.1f}' fill='{text_col}' font-size='{fsize}' "
                f"font-weight='600' text-anchor='middle' dominant-baseline='central' "
                f"pointer-events='none' opacity='{opacity}'>{c['time_str']}</text>"
            )

    # Outer degree rim markers every 30°
    rim_svg = []
    for deg in range(0, 360, 30):
        rad = math.radians(deg - 90.0)
        rx = cx + (r_max + 17) * math.cos(rad)
        ry = cy + (r_max + 17) * math.sin(rad)
        is_card = deg % 90 == 0
        col = "#818cf8" if is_card else "#64748b"
        wt = "700" if is_card else "500"
        rim_svg.append(
            f"<text x='{rx:.1f}' y='{ry:.1f}' fill='{col}' font-size='10.5' font-weight='{wt}' "
            f"text-anchor='middle' dominant-baseline='central'>{deg}°</text>"
        )

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: #0d1117;
    color: #e2e8f0;
    font-family: 'Inter', -apple-system, sans-serif;
    padding: 8px;
    display: flex;
    flex-direction: column;
    align-items: center;
  }}
  .info-bar {{
    width: 100%;
    max-width: 560px;
    background: #161b26;
    border: 1px solid #263042;
    border-radius: 10px;
    padding: 9px 14px;
    font-size: 13px;
    font-weight: 600;
    color: #c7d2fe;
    margin-bottom: 6px;
    text-align: center;
  }}
  svg {{
    width: 100%;
    max-width: 545px;
    height: auto;
  }}
  .wedge {{
    cursor: pointer;
    transition: filter 0.12s ease;
  }}
  .wedge:hover {{
    filter: brightness(1.38);
    stroke: #ffffff;
    stroke-width: 2;
  }}
</style>
</head>
<body>
  <div class="info-bar" id="wheel-info">{title} · Hover any spoke wedge for exact IST Time, Angle & Cell #</div>
  <svg viewBox="0 0 580 580">
    <circle cx="{cx}" cy="{cy}" r="{r_max + 4}" fill="none" stroke="#1e293b" stroke-width="1.5" />
    {"".join(wedges_svg)}
    {"".join(labels_svg)}
    {"".join(rim_svg)}
    <circle cx="{cx}" cy="{cy}" r="{r0 - 2}" fill="#0d1117" stroke="#334155" stroke-width="1.5" />
    <text x="{cx}" y="{cy - 6}" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">{title.replace("Circle of ", "W-")}</text>
    <text x="{cx}" y="{cy + 9}" fill="#94a3b8" font-size="9" text-anchor="middle">{cells_per_ring} / ring</text>
  </svg>
  <script>
    const info = document.getElementById('wheel-info');
    document.querySelectorAll('.wedge').forEach(w => {{
      w.addEventListener('mouseenter', () => {{
        if (w.dataset.info) info.textContent = w.dataset.info;
      }});
    }});
  </script>
</body>
</html>
"""
