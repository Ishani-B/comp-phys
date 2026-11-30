"""Build the 36 x 24 inch AEL poster from the confirmatory analysis.

    python3 writeup/poster/build_poster.py

The percentages in the results table come from results/confirmatory/analysis.json. The wording
lives in poster_text.json. Passing any other --analysis file (for a layout test) stamps the
poster SIMULATED so test numbers can never be mistaken for results.

All positions are in points on the lab template's 2592 x 1728 pt page.
"""

import argparse
import html
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
REAL = os.path.join(ROOT, "results", "confirmatory", "analysis.json")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

INK, BODY, MUTED, PANEL, GRID = "#141414", "#4a4642", "#6b6560", "#F2F0EE", "#D9D5D0"
FONT = "'Avenir Next', 'Helvetica Neue', Helvetica, Arial, sans-serif"
COLS = (68, 907, 1746)
COL_W = 779
SHORT = {"Gemma 4 31B": "Gemma", "Claude Sonnet 4.6": "Claude"}
WORDING = {"story": "physics story", "neutral": "neutral wording"}


def esc(s):
    return html.escape(str(s), quote=False)


def paragraphs(items):
    return "".join(f"<p>{esc(p)}</p>" for p in items)


def results_table(res):
    rows = ""
    for name, m in res["models"].items():
        for fr, label in WORDING.items():
            cells = "".join(f'<td class="{"hi" if d == "slight" else ""}">{100 * m["cells"][f"{fr}|{d}"]["rate"]:.0f}%</td>'
                            for d in ("real", "slight", "big"))
            rows += f'<tr><th>{esc(SHORT[name])}, {label}</th>{cells}</tr>'
    return ('<table><thead><tr><th></th><th>Real<br>law</th><th class="hi">Slight<br>change</th><th>Big<br>change</th></tr></thead>'
            f"<tbody>{rows}</tbody></table>")


def page(res, text, simulated):
    head = ""
    for i, (color, a, b) in enumerate((("#F7941D", "RESEARCH QUESTION", "&amp; BACKGROUND"),
                                       ("#E31C79", "METHODS", "&amp; APPROACH"),
                                       ("#9B5DE5", "FINDINGS", "&amp; ANALYSIS"))):
        x = COLS[i]
        head += (f'<div class="abs" style="left:{x}pt;top:324pt;width:{COL_W}pt;height:10pt;background:{color}"></div>'
                 f'<div class="abs h" style="left:{x}pt;top:350pt;width:{COL_W}pt">{a}<br>{b}</div>')
    concl = "".join(f'<div class="ccol"><div class="ct">{esc(c["title"])}</div><div class="cb">{esc(c["body"])}</div></div>'
                    for c in text["conclusions"])
    stamp = '<div class="stamp">SIMULATED NUMBERS: LAYOUT TEST ONLY</div>' if simulated else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{esc(text['title'])}</title><style>
@page {{ size: 36in 24in; margin: 0 }}
* {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact }}
html, body {{ margin: 0; padding: 0; width: 2592pt; height: 1728pt; background: #fff; color: {INK}; font-family: {FONT}; overflow: hidden }}
.abs {{ position: absolute }}
.title {{ left: 380pt; width: 1832pt; top: 30pt; text-align: center; font-size: 104pt; font-weight: 700; letter-spacing: -1.5pt; line-height: 1.2 }}
.q {{ left: 380pt; width: 1720pt; margin-left: 56pt; top: 166pt; text-align: center; font-size: 45pt; font-style: italic; color: {BODY}; line-height: 1.25 }}
.who {{ left: 380pt; width: 1832pt; top: 234pt; text-align: center; font-size: 39pt; color: #e31c79; line-height: 1.25 }}
.h {{ font-size: 52pt; font-weight: 700; line-height: 1.0; letter-spacing: .5pt }}
.col {{ top: 472pt; width: {COL_W}pt; height: 770pt; font-size: 31pt; line-height: 1.3; color: {BODY} }}
.col p {{ margin: 0 0 17pt }}
.sub {{ font-size: 33pt; line-height: 1.22; font-weight: 600; color: {INK}; margin-bottom: 20pt }}
.ex {{ background: {PANEL}; padding: 18pt 22pt 6pt; margin: 4pt 0 14pt }}
.ex .et {{ font-weight: 700; color: {INK}; margin-bottom: 8pt }}
.ex p {{ margin-bottom: 12pt }}
.refs {{ font-size: 24pt; color: {MUTED}; line-height: 1.25 }}
.tt {{ font-weight: 700; color: {INK}; margin-bottom: 6pt }}
table {{ width: 100%; border-collapse: collapse; font-size: 31pt; line-height: 1.12; color: {INK}; margin-bottom: 8pt }}
thead th {{ font-size: 26pt; font-weight: 700; text-align: center; padding: 4pt 6pt 8pt; border-bottom: 3pt solid {INK}; vertical-align: bottom }}
tbody th {{ font-weight: 500; text-align: left; padding: 8pt 8pt 8pt 0; white-space: nowrap }}
tbody td {{ text-align: center; padding: 8pt 6pt; font-weight: 600 }}
tbody tr {{ border-bottom: 1.5pt solid {GRID} }}
.hi {{ background: {PANEL} }}
.note {{ font-size: 25pt; color: {MUTED}; line-height: 1.2; margin-bottom: 16pt }}
.concl {{ left: 68pt; width: 2456pt; top: 1356pt; display: flex; gap: 60pt }}
.ccol {{ flex: 1 }} .ct {{ font-size: 34pt; font-weight: 700; margin-bottom: 8pt }} .cb {{ font-size: 30pt; line-height: 1.28; color: {BODY} }}
.stamp {{ position: absolute; left: 760pt; top: 1283pt; width: 1080pt; text-align: center; font-size: 44pt; font-weight: 700; color: #c00; border: 6pt solid #c00; background: #fff; padding: 6pt }}
</style></head><body>
<img class="abs" src="assets/logo_ael.png" style="left:68pt;top:96pt;width:296pt;height:143pt">
<img class="abs" src="assets/logo_princeton.png" style="left:2113pt;top:123pt;width:412pt;height:89pt">
<div class="abs title">{esc(text['title'])}</div>
<div class="abs q">{esc(text['question'])}</div>
<div class="abs who">{esc(text['who'])}</div>
{head}
<div class="abs col" id="c1" style="left:{COLS[0]}pt">
  <div class="sub">{esc(text['bg_sub'])}</div>
  {paragraphs(text['bg_paragraphs'])}
  <div class="ex"><div class="et">{esc(text['example_title'])}</div>{paragraphs(text['example_paragraphs'])}</div>
  <div class="refs">{esc(text['refs'])}</div>
</div>
<div class="abs col" id="c2" style="left:{COLS[1]}pt">
  <div class="sub">{esc(text['methods_sub'])}</div>
  {paragraphs(text['methods_paragraphs'])}
</div>
<div class="abs col" id="c3" style="left:{COLS[2]}pt">
  <div class="sub">{esc(text['findings_sub'])}</div>
  <div class="tt">{esc(text['table_title'])}</div>
  {results_table(res)}
  <div class="note">{esc(text['table_note'])}</div>
  {paragraphs(text['findings_paragraphs'])}
</div>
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
