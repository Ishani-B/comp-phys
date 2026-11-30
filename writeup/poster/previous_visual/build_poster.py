"""Build the 36 x 24 inch AEL poster from the confirmatory analysis.

    python3 writeup/poster/build_poster.py --text writeup/poster/poster_text.json

Every number in the chart comes from results/confirmatory/analysis.json. The worded takeaways
live in poster_text.json. Passing any other --analysis file (for a layout test) stamps the
poster SIMULATED so test numbers can never be mistaken for results.

All positions are in points on the lab template's 2592 x 1728 pt page.
"""

import argparse
import csv
import html
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
REAL = os.path.join(ROOT, "results", "confirmatory", "analysis.json")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

INK, BODY, MUTED, PANEL, GRID = "#141414", "#4a4642", "#6b6560", "#F2F0EE", "#D9D5D0"
STORY, NEUTRAL, DATA = "#E31C79", "#2F6DB5", "#C96A00"     # chart colours pass validate_palette.js
FONT = "'Avenir Next', 'Helvetica Neue', Helvetica, Arial, sans-serif"
COLS = (68, 907, 1746)
COL_W = 779
EXAMPLE = "C-FF-S-01"


def esc(s):
    return html.escape(str(s), quote=False)


def rich(s):
    """Escape text, then allow **bold** for emphasis."""
    parts = esc(s).split("**")
    return "".join(f"<b>{p}</b>" if i % 2 else p for i, p in enumerate(parts))


def t(x, y, s, size=24, fill=INK, anchor="start", weight=400, style=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}" {style}>{esc(s)}</text>')


def fig_law(w, h):
    """The study in one picture: a real item, its data, and the two answers a model could give."""
    with open(os.path.join(ROOT, "data", "confirmatory_items.csv"), newline="", encoding="utf-8") as f:
        it = next(r for r in csv.DictReader(f) if r["item_id"] == EXAMPLE)
    pts = [tuple(float(v) for v in p.split(":")) for p in it["table"].split(";")]
    c, p, tx = float(it["coefficient"]), float(it["exponent"]), float(it["test_x"])
    data, book = float(it["data_answer"]), float(it["textbook_answer"])
    k = book / tx ** 2
    L, R, T, B = 112, w - 250, 34, h - 84
    X = lambda v: L + (R - L) * v / tx
    ymax = 200
    Y = lambda v: B - (B - T) * v / ymax
    out = [f'<svg width="{w}pt" height="{h}pt" viewBox="0 0 {w} {h}" font-family="{FONT}">']
    out.append(f'<rect x="{X(6):.1f}" y="{T}" width="{X(tx) - X(6):.1f}" height="{B - T}" fill="#E7E3DE"/>')
    out.append(t((X(6) + X(tx)) / 2, B - 16, "AI must predict", 25, BODY, "middle", 600))
    for v in (0, 100, 200):
        out.append(f'<line x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{GRID}" stroke-width="1.5"/>')
        out.append(t(L - 14, Y(v) + 9, v, 25, MUTED, "end"))
    for v in (0, 2, 4, 6, 8, 10):
        out.append(t(X(v), B + 35, v, 25, MUTED, "middle"))
    out.append(t((L + R) / 2, B + 72, "Seconds after the ball is dropped", 26, BODY, "middle"))
    out.append(t(26, (T + B) / 2, "Meters fallen", 26, BODY, "middle", style=f'transform="rotate(-90 26 {(T + B) / 2:.0f})"'))
    steps = [tx * i / 80 for i in range(81)]
    path = lambda fn: "M" + " L".join(f"{X(s):.1f},{Y(fn(s)):.1f}" for s in steps)
    out.append(f'<path d="{path(lambda s: k * s * s)}" fill="none" stroke="{INK}" stroke-width="4" stroke-dasharray="14 10"/>')
    out.append(f'<path d="{path(lambda s: c * s ** p)}" fill="none" stroke="{DATA}" stroke-width="5"/>')
    for x, y in pts:
        out.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="10" fill="{DATA}" stroke="{PANEL}" stroke-width="3"/>')
    out.append(f'<circle cx="{X(tx):.1f}" cy="{Y(book):.1f}" r="11" fill="{INK}" stroke="{PANEL}" stroke-width="3"/>')
    out.append(f'<circle cx="{X(tx):.1f}" cy="{Y(data):.1f}" r="11" fill="{DATA}" stroke="{PANEL}" stroke-width="3"/>')
    lx = R + 22
    out.append(t(lx, Y(book) - 12, "Textbook law", 26, INK, weight=700))
    out.append(t(lx, Y(book) + 20, f"{book:.0f} meters", 26, BODY))
    out.append(t(lx, Y(data) + 8, "This planet's", 26, INK, weight=700))
    out.append(t(lx, Y(data) + 40, f"data: {data:.0f} meters", 26, BODY))
    out.append(t(X(0.35), Y(92), "6 measured points", 26, BODY, weight=600))
    out.append("</svg>")
    return "".join(out)


def fig_results(res, w, h):
    """Share of predictions that followed the data, by law, wording and model, with 95% intervals."""
    out = [f'<svg width="{w}pt" height="{h}pt" viewBox="0 0 {w} {h}" font-family="{FONT}">']
    lg = 96
    out.append(f'<rect x="{lg}" y="10" width="28" height="28" rx="4" fill="{STORY}"/>')
    out.append(t(lg + 38, 34, "Physics story", 27, INK, weight=600))
    out.append(f'<rect x="{lg + 268}" y="10" width="28" height="28" rx="4" fill="{NEUTRAL}"/>')
    out.append(t(lg + 306, 34, "Neutral wording", 27, INK, weight=600))
    T, B = 134, h - 62
    Y = lambda v: B - (B - T) * v
    L0, gap = 92, 30
    pw = (w - L0 - gap - 8) / 2
    for v in (0, .5, 1):
        out.append(f'<line x1="{L0}" x2="{w - 8}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{GRID}" stroke-width="1.5"/>')
        out.append(t(L0 - 12, Y(v) + 9, f"{v * 100:.0f}%", 25, MUTED, "end"))
    for j, (name, m) in enumerate(res["models"].items()):
        px = L0 + j * (pw + gap)
        out.append(t(px + pw / 2, 88, name, 30, INK, "middle", 700))
        gw = pw / 3
        for g, (dist, lab) in enumerate((("real", "Real"), ("slight", "Slight"), ("big", "Big"))):
            cx = px + gw * (g + .5)
            bw = 40
            for s, (fr, col) in enumerate((("story", STORY), ("neutral", NEUTRAL))):
                c = m["cells"][f"{fr}|{dist}"]
                x = cx - bw - 1 if s == 0 else cx + 1
                top = Y(c["rate"])
                if B - top > 1:
                    r = min(5, (B - top) / 2)
                    out.append(f'<path d="M{x:.1f},{B} V{top + r:.1f} Q{x:.1f},{top:.1f} {x + r:.1f},{top:.1f} '
                               f'H{x + bw - r:.1f} Q{x + bw:.1f},{top:.1f} {x + bw:.1f},{top + r:.1f} V{B} Z" fill="{col}"/>')
                mid = x + bw / 2
                out.append(f'<path d="M{mid:.1f},{Y(c["lo"]):.1f} V{Y(c["hi"]):.1f} M{mid - 7:.1f},{Y(c["lo"]):.1f} H{mid + 7:.1f} '
                           f'M{mid - 7:.1f},{Y(c["hi"]):.1f} H{mid + 7:.1f}" stroke="{INK}" stroke-width="2.5" fill="none"/>')
                if dist == "slight":
                    out.append(t(mid + (-6 if s == 0 else 6), Y(c["hi"]) - 9, f"{c['rate'] * 100:.0f}", 25, INK, "end" if s == 0 else "start", 700))
            out.append(t(cx, B + 36, lab, 26, BODY, "middle", 600))
    out.append("</svg>")
    return "".join(out)


def flow(text):
    chips = "".join(f'<span class="chip">{esc(c)}</span>' for c in text["law_chips"])
    return f"""
<div class="flow">
  <div class="step"><div class="n">1</div><div class="sb"><b>{esc(text['flow_laws'])}</b><div class="chips">{chips}</div></div></div>
  <div class="step"><div class="n">2</div><div class="sb"><b>Same numbers, two wordings</b>
    <div class="cards"><div class="card s">“A ball is dropped on a planet…”</div><div class="card u">“A device has a dial and a counter…”</div></div></div></div>
  <div class="step"><div class="n">3</div><div class="sb"><b>{esc(text['flow_models'])}</b><div class="sub">{esc(text['flow_settings'])}</div></div></div>
  <div class="step"><div class="n">4</div><div class="sb"><b>{esc(text['flow_score'])}</b><div class="sub">{esc(text['flow_score_sub'])}</div></div></div>
</div>"""


def bullets(items):
    return "<ul>" + "".join(f"<li>{rich(i)}</li>" for i in items) + "</ul>"


def page(res, text, simulated):
    head = ""
    for i, (color, a, b, sub) in enumerate((("#F7941D", "RESEARCH QUESTION", "&amp; BACKGROUND", text["bg_sub"]),
                                            ("#E31C79", "METHODS", "&amp; APPROACH", text["methods_sub"]),
                                            ("#9B5DE5", "FINDINGS", "&amp; ANALYSIS", text["findings_sub"]))):
        x = COLS[i]
        head += (f'<div class="abs" style="left:{x}pt;top:324pt;width:{COL_W}pt;height:10pt;background:{color}"></div>'
                 f'<div class="abs h" style="left:{x}pt;top:350pt;width:{COL_W}pt">{a}<br>{b}</div>'
                 f'<div class="abs subh" style="left:{x}pt;top:478pt;width:{COL_W}pt">{esc(sub)}</div>')
    stats = "".join(f'<div class="stat"><div class="num">{esc(s["number"])}</div><div class="cap">{esc(s["caption"])}</div></div>'
                    for s in text["stats"])
    concl = "".join(f'<div class="ccol"><div class="ct">{esc(c["title"])}</div><div class="cb">{rich(c["body"])}</div></div>'
                    for c in text["conclusions"])
    stamp = '<div class="stamp">SIMULATED NUMBERS: LAYOUT TEST ONLY</div>' if simulated else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{esc(text['title'])}</title><style>
@page {{ size: 36in 24in; margin: 0 }}
* {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact }}
html, body {{ margin: 0; padding: 0; width: 2592pt; height: 1728pt; background: #fff; color: {INK}; font-family: {FONT}; overflow: hidden }}
.abs {{ position: absolute }}
.title {{ left: 380pt; width: 1832pt; top: 30pt; text-align: center; font-size: 104pt; font-weight: 700; letter-spacing: -1.5pt; line-height: 1.2 }}
.q {{ left: 380pt; width: 1832pt; top: 166pt; text-align: center; font-size: 45pt; font-style: italic; color: {BODY}; line-height: 1.25 }}
.who {{ left: 380pt; width: 1832pt; top: 234pt; text-align: center; font-size: 39pt; color: #e31c79; line-height: 1.25 }}
.h {{ font-size: 52pt; font-weight: 700; line-height: 1.0; letter-spacing: .5pt }}
.subh {{ font-size: 32pt; color: {BODY}; line-height: 1.2; font-weight: 500 }}
.panel {{ background: {PANEL}; top: 547pt; width: {COL_W}pt; padding: 16pt }}
.txt {{ width: {COL_W}pt; font-size: 29pt; line-height: 1.27; color: {BODY} }}
.txt ul {{ margin: 0; padding: 0 0 0 30pt }} .txt li {{ margin: 0 0 9pt }} .txt b {{ color: {INK} }}
.refs {{ font-size: 24pt; color: {MUTED}; line-height: 1.25 }}
.flow {{ display: flex; flex-direction: column; justify-content: space-between; height: 100% }}
.step {{ display: flex; gap: 18pt; align-items: flex-start }}
.n {{ flex: none; width: 50pt; height: 50pt; border-radius: 25pt; background: {INK}; color: #fff; font-size: 30pt; font-weight: 700; display: flex; align-items: center; justify-content: center }}
.sb {{ flex: 1; font-size: 30pt; line-height: 1.2 }} .sub {{ font-size: 26pt; color: {BODY}; margin-top: 4pt }}
.chips {{ display: flex; gap: 10pt; margin-top: 8pt }}
.chip {{ background: #fff; border: 2pt solid {GRID}; border-radius: 8pt; padding: 3pt 14pt; font-size: 26pt; color: {BODY} }}
.cards {{ display: flex; gap: 12pt; margin-top: 8pt }}
.card {{ flex: 1; background: #fff; border-radius: 8pt; padding: 7pt 12pt; font-size: 25pt; line-height: 1.18; color: {BODY} }}
.card.s {{ border-left: 8pt solid {STORY} }} .card.u {{ border-left: 8pt solid {NEUTRAL} }}
.stats {{ display: flex; gap: 18pt; left: {COLS[2]}pt; width: {COL_W}pt }}
.stat {{ flex: 1 1 0; min-width: 0 }} .num {{ font-size: 56pt; font-weight: 700; line-height: 1.1; letter-spacing: -1pt; white-space: nowrap }}
.cap {{ font-size: 25pt; line-height: 1.2; color: {BODY}; margin-top: 4pt }}
.concl {{ left: 68pt; width: 2456pt; top: 1356pt; display: flex; gap: 60pt }}
.ccol {{ flex: 1 }} .ct {{ font-size: 34pt; font-weight: 700; margin-bottom: 8pt }} .cb {{ font-size: 30pt; line-height: 1.28; color: {BODY} }} .cb b {{ color: {INK} }}
.stamp {{ position: absolute; left: 760pt; top: 1283pt; width: 1080pt; text-align: center; font-size: 44pt; font-weight: 700; color: #c00; border: 6pt solid #c00; background: #fff; padding: 6pt }}
</style></head><body>
<img class="abs" src="assets/logo_ael.png" style="left:68pt;top:96pt;width:296pt;height:143pt">
<img class="abs" src="assets/logo_princeton.png" style="left:2113pt;top:123pt;width:412pt;height:89pt">
<div class="abs title">{esc(text['title'])}</div>
<div class="abs q">{esc(text['question'])}</div>
<div class="abs who">{esc(text['who'])}</div>
{head}
<div class="abs panel" style="left:{COLS[0]}pt;height:430pt;padding:8pt">{fig_law(COL_W - 16, 414)}</div>
<div class="abs txt" style="left:{COLS[0]}pt;top:995pt">{bullets(text['bg_points'])}<div class="refs">{esc(text['refs'])}</div></div>
<div class="abs panel" style="left:{COLS[1]}pt;height:492pt">{flow(text)}</div>
<div class="abs txt" style="left:{COLS[1]}pt;top:1056pt">{bullets(text['methods_points'])}</div>
<div class="abs panel" style="left:{COLS[2]}pt;height:442pt;padding:12pt">{fig_results(res, COL_W - 24, 418)}</div>
<div class="abs txt" style="left:{COLS[2]}pt;top:997pt;font-size:25pt;line-height:1.2">{esc(text['chart_note'])}</div>
<div class="abs stats" style="top:1062pt">{stats}</div>
<div class="abs" style="left:68pt;top:1257pt;width:2456pt;height:9pt;background:{INK}"></div>
<div class="abs h" style="left:68pt;top:1283pt">CONCLUSIONS &amp; IMPLICATIONS</div>
<div class="abs concl">{concl}</div>
<div class="abs" style="left:68pt;top:1642pt;font-size:27pt;font-weight:700;letter-spacing:3pt;color:#6b6560">ACKNOWLEDGEMENTS</div>
<div class="abs" style="left:451pt;top:1641pt;width:1650pt;font-size:27pt;color:{BODY}">{esc(text['thanks'])}</div>
<div class="abs" style="right:68pt;top:1639pt;font-size:30pt;color:{INK}">{esc(text['date'])}</div>
{stamp}
</body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", default=REAL)
    ap.add_argument("--text", default=os.path.join(HERE, "poster_text.json"))
    ap.add_argument("--out", default=os.path.join(HERE, "AEL_Poster_Ishani_Bakshi.pdf"))
    args = ap.parse_args()
    with open(args.analysis, encoding="utf-8") as f:
        res = json.load(f)
    with open(args.text, encoding="utf-8") as f:
        text = json.load(f)
    simulated = os.path.abspath(args.analysis) != REAL
    html_path = os.path.join(HERE, "poster_test.html" if simulated else "poster.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(page(res, text, simulated))
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=4000",
                    f"--print-to-pdf={args.out}", "file://" + html_path], check=True, capture_output=True, timeout=120)
    if simulated:
        os.remove(html_path)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
