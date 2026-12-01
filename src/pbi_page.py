"""Small HTML/SVG kit that lays out a report page in the style of my Power BI theme.

The pages are rebuilt from the synthetic data so the repository can show what the
real report looks like without publishing any employer data. Rendering to PNG uses
Playwright (headless Chromium); the HTML on its own also opens in any browser.
"""

from html import escape

TEAL, AMBER, RED, GREY = "#0F7B6C", "#F28C28", "#D7262B", "#A7AFB8"
INK, MUTED, LINE = "#1F2937", "#6B7280", "#E5E7EB"

CSS = """
* { box-sizing: border-box; margin: 0; }
body { font-family: "Segoe UI", Arial, sans-serif; color: %(ink)s; background: #F4F5F7; }
.page { display: grid; grid-template-columns: 170px 1fr; width: 1600px; min-height: 900px; align-content: start; }
.side { background: %(brand)s; color: #fff; padding: 22px 16px; font-size: 13px; }
.logo { font-weight: 700; letter-spacing: .5px; line-height: 1.2; margin-bottom: 30px; }
.logo small { display: block; font-weight: 400; opacity: .7; letter-spacing: 0; }
.slicer { margin-bottom: 22px; }
.slicer b { display: block; font-size: 11px; text-transform: uppercase; opacity: .7; margin-bottom: 6px; }
.slicer div { padding: 2px 0; }
.slicer div::before { content: ""; display: inline-block; width: 10px; height: 10px; border: 1px solid #fff;
  margin-right: 7px; vertical-align: -1px; }
.side .note { position: absolute; bottom: 24px; width: 138px; font-size: 11px; opacity: .75; }
.main { padding: 16px 22px 22px; }
.head { display: flex; justify-content: space-between; align-items: baseline; }
h1 { font-size: 24px; color: %(brand)s; }
.sub { font-size: 12px; color: %(muted)s; margin-top: 2px; }
.asof { font-size: 13px; color: %(muted)s; }
.tabs { display: flex; gap: 6px; justify-content: flex-end; margin: 8px 0 14px; }
.tabs span { font-size: 12px; padding: 4px 14px; border-radius: 12px; background: #E3E7EC; color: %(muted)s; }
.tabs span.on { background: %(brand)s; color: #fff; }
.kpis { display: grid; grid-template-columns: repeat(%(nkpi)s, 1fr); gap: 12px; margin-bottom: 14px; }
.kpi { background: #fff; border-radius: 8px; padding: 12px 16px; border-left: 4px solid %(brand)s;
  box-shadow: 0 1px 2px rgba(0,0,0,.06); }
.kpi .v { font-size: 30px; font-weight: 600; }
.kpi .l { font-size: 11px; color: %(muted)s; text-transform: uppercase; letter-spacing: .3px; }
.kpi .n { font-size: 11px; color: %(muted)s; }
.grid { display: grid; gap: 14px; align-items: start; }
.card { background: #fff; border-radius: 8px; padding: 12px 14px; box-shadow: 0 1px 2px rgba(0,0,0,.06); }
.card h2 { font-size: 13px; text-transform: uppercase; letter-spacing: .3px; margin-bottom: 8px; }
.card .hint { font-size: 11px; color: %(muted)s; margin: -4px 0 8px; }
table { border-collapse: collapse; width: 100%%; font-size: 12px; }
th { background: %(brand)s; color: #fff; font-weight: 600; text-align: left; padding: 5px 6px; }
td { padding: 4px 6px; border-bottom: 1px solid %(line)s; }
td.num, th.num { text-align: right; }
tr.total td { font-weight: 700; border-top: 2px solid %(ink)s; }
.legend { font-size: 11px; color: %(muted)s; margin-top: 4px; }
.legend i { display: inline-block; width: 9px; height: 9px; border-radius: 50%%; margin: 0 4px 0 10px; }
.foot { font-size: 11px; color: %(muted)s; margin-top: 10px; }
"""


def page(title, subtitle, tabs, active, slicers, side_note, kpis, body, brand, foot="", logo="STUDENT ANALYTICS"):
    css = CSS % {"ink": INK, "muted": MUTED, "line": LINE, "brand": brand, "nkpi": len(kpis)}
    tab_html = "".join(f'<span class="{"on" if t == active else ""}">{escape(t)}</span>' for t in tabs)
    slicer_html = "".join(
        f'<div class="slicer"><b>{escape(name)}</b>{"".join(f"<div>{escape(v)}</div>" for v in values)}</div>'
        for name, values in slicers)
    kpi_html = "".join(
        f'<div class="kpi" style="border-left-color:{c}"><div class="l">{escape(l)}</div>'
        f'<div class="v">{escape(v)}</div><div class="n">{escape(n)}</div></div>'
        for l, v, n, c in kpis)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>
<div class="page"><aside class="side" style="position:relative">
<div class="logo">{"<br>".join(escape(w) for w in logo.split())}<small>Synthetic demo data</small></div>{slicer_html}
<div class="note">{escape(side_note)}</div></aside>
<main class="main"><div class="head"><div><h1>{escape(title)}</h1><div class="sub">{escape(subtitle)}</div></div>
<div class="asof">Data as of 22/10/2026</div></div><div class="tabs">{tab_html}</div>
<div class="kpis">{kpi_html}</div>{body}<div class="foot">{escape(foot)}</div></main></div></body></html>"""


def card(title, inner, hint="", style=""):
    h = f'<div class="hint">{escape(hint)}</div>' if hint else ""
    return f'<div class="card" style="{style}"><h2>{escape(title)}</h2>{h}{inner}</div>'


def legend(items):
    return '<div class="legend">' + "".join(f'<i style="background:{c}"></i>{escape(t)}' for t, c in items) + "</div>"


def _text(x, y, s, size=11, anchor="start", fill=INK, weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{fill}" '
            f'font-weight="{weight}">{escape(str(s))}</text>')


def hbars(rows, width=460, bar_h=18, gap=6, label_w=150, fmt="{:.0f}", vmax=None, refs=()):
    """rows = [(label, value, colour)]; refs = [(value, colour)] dashed reference lines."""
    vmax = vmax or max(v for _, v, _ in rows) or 1
    plot = width - label_w - 50
    h = len(rows) * (bar_h + gap) + 4
    out = [f'<svg width="{width}" height="{h}" xmlns="http://www.w3.org/2000/svg">']
    for i, (label, v, c) in enumerate(rows):
        y = i * (bar_h + gap)
        w = plot * v / vmax
        out.append(_text(label_w - 6, y + bar_h - 5, label, anchor="end"))
        out.append(f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" fill="{c}" rx="2"/>')
        out.append(_text(label_w + w + 4, y + bar_h - 5, fmt.format(v), fill=MUTED))
    for v, c in refs:
        x = label_w + plot * v / vmax
        out.append(f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{h}" stroke="{c}" stroke-dasharray="4 3"/>')
    out.append("</svg>")
    return "".join(out)


def vbars(rows, width=460, height=200, fmt="{:.0f}"):
    """rows = [(label, value, colour)]"""
    vmax = max(v for _, v, _ in rows) or 1
    slot = width / len(rows)
    bw = min(46, slot * 0.6)
    plot_h = height - 36
    out = [f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">',
           f'<line x1="0" y1="{plot_h + 14}" x2="{width}" y2="{plot_h + 14}" stroke="{LINE}"/>']
    for i, (label, v, c) in enumerate(rows):
        x = i * slot + (slot - bw) / 2
        h = plot_h * v / vmax
        y = plot_h + 14 - h
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{c}" rx="2"/>')
        out.append(_text(x + bw / 2, y - 4, fmt.format(v), anchor="middle", fill=MUTED))
        out.append(_text(x + bw / 2, height - 6, label, anchor="middle"))
    out.append("</svg>")
    return "".join(out)


def grouped_vbars(labels, series, width=800, height=240):
    """Grouped columns; series = [(name, values, colour)]."""
    left, bottom, top = 38, 34, 18
    plot_h = height - bottom - top
    groups = max(1, len(labels))
    per_group = (width - left) / groups
    nseries = max(1, len(series))
    bar_w = min(22, per_group * 0.72 / nseries)
    vmax = max((v for _, values, _ in series for v in values), default=1) or 1
    out = [f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">',
           f'<line x1="{left}" y1="{top + plot_h}" x2="{width}" y2="{top + plot_h}" stroke="{LINE}"/>']
    for i, label in enumerate(labels):
        center = left + i * per_group + per_group / 2
        out.append(_text(center, height - 7, label, 10, "middle", MUTED))
        start = center - nseries * bar_w / 2
        for j, (_, values, colour) in enumerate(series):
            value = values[i] if i < len(values) else 0
            bar_h = plot_h * value / vmax
            x = start + j * bar_w
            y = top + plot_h - bar_h
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w - 2:.1f}" height="{bar_h:.1f}" fill="{colour}" rx="2"/>')
    out.append("</svg>")
    return "".join(out)


def stacked_100(rows, series, width=700, bar_h=20, gap=7, label_w=110):
    """rows = [(label, {series_name: count})]; series = [(name, colour)]. Horizontal 100% bars."""
    plot = width - label_w - 10
    h = len(rows) * (bar_h + gap)
    out = [f'<svg width="{width}" height="{h}" xmlns="http://www.w3.org/2000/svg">']
    for i, (label, counts) in enumerate(rows):
        y = i * (bar_h + gap)
        total = sum(counts.values()) or 1
        x = label_w
        out.append(_text(label_w - 6, y + bar_h - 6, label, anchor="end"))
        for name, c in series:
            w = plot * counts.get(name, 0) / total
            if w <= 0:
                continue
            out.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{bar_h}" fill="{c}"/>')
            if w > 34:
                out.append(_text(x + w / 2, y + bar_h - 6, f"{counts[name] / total:.0%}", 10, "middle", "#fff"))
            x += w
    out.append("</svg>")
    return "".join(out)


def donut(parts, size=190, centre="", centre_label=""):
    """parts = [(label, value, colour)]"""
    import math
    total = sum(v for _, v, _ in parts) or 1
    r, cx, cy, sw = size * 0.34, size / 2, size / 2, size * 0.16
    out = [f'<svg width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">']
    a0 = -math.pi / 2
    for _, v, c in parts:
        a1 = a0 + 2 * math.pi * v / total
        large = 1 if a1 - a0 > math.pi else 0
        x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
        x1, y1 = cx + r * math.cos(a1 - 1e-6), cy + r * math.sin(a1 - 1e-6)
        out.append(f'<path d="M{x0:.2f},{y0:.2f} A{r},{r} 0 {large} 1 {x1:.2f},{y1:.2f}" fill="none" '
                   f'stroke="{c}" stroke-width="{sw:.1f}"/>')
        a0 = a1
    out.append(_text(cx, cy + 6, centre, 22, "middle", weight=600))
    out.append(_text(cx, cy + 22, centre_label, 10, "middle", MUTED))
    out.append("</svg>")
    return "".join(out)


def funnel(rows, width=460, bar_h=34, gap=8, colour=TEAL, step_pct=False):
    """rows = [(label, value)]; centred bars, share of the first stage shown inside."""
    top = rows[0][1] or 1
    label_w = 150
    plot = width - label_w
    out = [f'<svg width="{width}" height="{len(rows) * (bar_h + gap)}" xmlns="http://www.w3.org/2000/svg">']
    for i, (label, v) in enumerate(rows):
        y = i * (bar_h + gap)
        w = plot * v / top
        x = label_w + (plot - w) / 2
        out.append(_text(0, y + bar_h / 2 + 4, label))
        out.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{bar_h}" fill="{colour}" '
                   f'fill-opacity="{1 - i * 0.15:.2f}" rx="2"/>')
        pct = v / (rows[i - 1][1] or 1) if step_pct and i else v / top
        if w < 90:
            out.append(_text(x + w + 7, y + bar_h / 2 + 4, f"{v:,} ({pct:.1%})", 11, "start", INK, 600))
        else:
            out.append(_text(label_w + plot / 2, y + bar_h / 2 + 4, f"{v:,} ({pct:.1%})", 12, "middle", "#fff", 600))
    out.append("</svg>")
    return "".join(out)


def table(headers, rows, numeric=(), colour_cols=None, total=None):
    """colour_cols = {col_index: fn(value) -> background colour or ''}"""
    colour_cols = colour_cols or {}
    th = "".join(f'<th class="{"num" if i in numeric else ""}">{escape(h)}</th>' for i, h in enumerate(headers))
    body = []
    for r in rows + ([total] if total else []):
        tds = []
        for i, v in enumerate(r):
            bg = colour_cols[i](v) if i in colour_cols and r is not total else ""
            bg, fg = bg if isinstance(bg, tuple) else (bg, "#fff")
            style = f' style="background:{bg};color:{fg}"' if bg else ""
            shown = f"{v:.1%}" if isinstance(v, float) else f"{v:,}" if isinstance(v, int) else v
            tds.append(f'<td class="{"num" if i in numeric else ""}"{style}>{escape(str(shown))}</td>')
        body.append(f'<tr class="{"total" if r is total else ""}">{"".join(tds)}</tr>')
    return f"<table><tr>{th}</tr>{''.join(body)}</table>"


def heat(v, lo=0.0, hi=1.0):
    """Light-to-dark teal fill for matrix cells; returns (background, text colour)."""
    if v is None or v == "":
        return ""
    x = max(0.0, min(1.0, (v - lo) / (hi - lo)))
    a, b = (230, 244, 241), (15, 123, 108)
    rgb = tuple(round(a[k] + (b[k] - a[k]) * x) for k in range(3))
    return f"rgb{rgb}", "#fff" if x > 0.55 else INK


def lines(series, labels, width=700, height=240, fmt="{:.0%}", vmin=0.0, vmax=1.0, end_labels=True):
    """series = [(name, [values or None], colour)]; labels = x-axis labels."""
    left, bottom, top = 40, 26, 12
    plot_w, plot_h = width - left - (90 if end_labels else 10), height - bottom - top
    step = plot_w / max(1, len(labels) - 1)

    def y(v):
        return top + plot_h * (1 - (v - vmin) / (vmax - vmin))
    out = [f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">']
    for k in range(5):
        v = vmin + (vmax - vmin) * k / 4
        out.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{left + plot_w}" y2="{y(v):.1f}" stroke="{LINE}"/>')
        out.append(_text(left - 6, y(v) + 4, fmt.format(v), 10, "end", MUTED))
    for i, lab in enumerate(labels):
        out.append(_text(left + i * step, height - 8, lab, 10, "middle", MUTED))
    for name, vals, c in series:
        pts = [(left + i * step, y(v)) for i, v in enumerate(vals) if v is not None]
        if not pts:
            continue
        out.append(f'<polyline fill="none" stroke="{c}" stroke-width="2" points="'
                   + " ".join(f"{a:.1f},{b:.1f}" for a, b in pts) + '"/>')
        out += [f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3" fill="{c}"/>' for a, b in pts]
        if end_labels:
            out.append(_text(pts[-1][0] + 6, pts[-1][1] + 4, name, 10, fill=c))
    out.append("</svg>")
    return "".join(out)


def rules(rows):
    """Two-column definition table: [(name, rule)]."""
    body = "".join(f"<tr><td style='font-weight:600;width:32%;vertical-align:top'>{escape(a)}</td>"
                   f"<td>{escape(b)}</td></tr>" for a, b in rows)
    return f"<table>{body}</table>"


def save_png(html, html_path, png_path):
    """Write the HTML and, if Playwright is installed, a PNG screenshot next to it."""
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html, encoding="utf-8")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(f"Playwright not installed: wrote {html_path} only")
        return
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1.25)
        pg.goto(html_path.resolve().as_uri())
        pg.screenshot(path=str(png_path), full_page=True)
        browser.close()
    print(f"Wrote {png_path}")
