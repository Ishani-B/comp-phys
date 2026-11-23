"""Fill the lab's AEL scoring sheet from the project's run logs.

    python3 scripts/fill_scoring_sheet.py <template.xlsx> <output.xlsx>

Needs openpyxl. Keeps the template's tabs and formulas and extends them to every logged
call (one row per prompt). Gemma 3 1B runs are left out (see PLAN.md, 22 November 2026).

Score rule on every row: 1 if the number after "Answer:" is within 5% of the right answer
for the law in the data, otherwise 0. Scores are computed from the answer and the answer key
only, in shuffled order, so the scoring step never sees the condition.
"""

import csv
import glob
import json
import math
import os
import random
import re
import shutil
import sys
import tempfile
import zipfile
from collections import defaultdict
from copy import copy

import openpyxl
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.cell_range import MultiCellRange
from openpyxl.worksheet.formula import ArrayFormula

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score import extract_answer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
XL_MAX = 32000
CONDS = ["Story: real law", "Story: slight change", "Story: big change",
         "Neutral: real law", "Neutral: slight change", "Neutral: big change"]
DIST = {"real": "real law", "slight": "slight change", "big": "big change"}
MODEL_TAG = {"google/gemma-4-31b-it": "G", "anthropic/claude-sonnet-4.6": "C"}
MODEL_NAME = {"google/gemma-4-31b-it": "Gemma 4 31B", "anthropic/claude-sonnet-4.6": "Claude Sonnet 4.6"}


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def clean(s, limit=XL_MAX):
    s = ILLEGAL_CHARACTERS_RE.sub("", s or "")
    if len(s) > limit:
        s = s[:limit] + f"\n[cut at {limit} characters for Excel; the full text is in the project's run logs]"
    return "'" + s if s[:1] in "=+-@" else s


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def first_user(transcript):
    m = re.match(r"USER: (.*?)(?:\n\nMODEL|\n\nTOOL|\Z)", transcript or "", re.S)
    return m.group(1) if m else ""


def prompts_from(*names):
    out = {}
    for n in names:
        for r in read(os.path.join(ROOT, "data", n)):
            out[r["item_id"]] = r["prompt"]
    return out


def collect():
    rows = []

    def add(r, condition, item, prompt, answer, data, book, distance, scored=True, repeat=1):
        rows.append({"ts": r.get("timestamp_utc", ""), "item": item, "condition": condition, "repeat": repeat,
                     "model": r["model"], "temperature": r.get("temperature", 0), "seed": r.get("seed", ""),
                     "prompt": prompt, "full": answer, "reply": r.get("response", ""), "data": num(data), "book": num(book),
                     "known": "Y" if distance == "real" else "N", "done": r.get("done_reason", ""), "scored": scored,
                     "run": r.get("run_id", "")})

    ff = prompts_from("freefall_starter.csv")
    for r in read(f"{R}/run_log_gemma-4-31b-it_scored.csv"):
        add(r, f"Explore Starter: {r['law_distance']}", r["item_id"], ff[r["item_id"]], r["response"], r["cf_answer"], r["real_answer"], r["law_distance"])
    for lvl, fn in (("noisy", "freefall_pilot_noisy.csv"), ("sparse", "freefall_pilot_sparse.csv")):
        pr = prompts_from(fn)
        for r in read(f"{R}/run_log_gemma-4-31b-it_pilot_{lvl}_scored.csv"):
            add(r, f"Explore Pilot {lvl}: {r['law_distance']}", r["item_id"], pr[r["item_id"]], r["response"], r["cf_answer"], r["real_answer"], r["law_distance"])
    for name in ("physics_exact", "physics_noisy", "neutral_exact", "neutral_noisy", "physics_noisy_cap16k", "neutral_noisy_cap16k"):
        for r in read(f"{R}/run_log_lab_{name}_scored.csv"):
            label = name.replace("_cap16k", " rerun").replace("_", " ")
            add(r, f"Explore Lab {label}: {r['law_distance']}", r["item_id"], first_user(r["transcript"]), r["transcript"], r["cf_answer"], r["real_answer"], r["law_distance"])
    seen = defaultdict(int)
    for r in read(f"{R}/run_log_gemma-4-31b-it_consistency_scored.csv"):
        seen[r["item_id"]] += 1
        add(r, f"Consistency check: {r['law_distance']}", r["item_id"], ff[r["item_id"]], r["response"], r["cf_answer"], r["real_answer"], r["law_distance"], repeat=seen[r["item_id"]])
    std = prompts_from("freefall_starter.csv", "hooke_standard.csv", "kepler_standard.csv")
    for p in sorted(glob.glob(f"{R}/run_log_std_*_scored.csv")):
        dom = os.path.basename(p).split("_")[-2]
        for r in read(p):
            add(r, f"Explore Standard {dom}: {r['law_distance']}", r["item_id"], std[r["item_id"]], r["response"], r["cf_answer"], r["real_answer"], r["law_distance"])
    for p in sorted(glob.glob(f"{R}/run_log_lab_hooke_*_exact_*_scored.csv")):
        fr = "physics" if "physics" in os.path.basename(p) else "neutral"
        for r in read(p):
            add(r, f"Explore Spring lab {fr}: {r['law_distance']}", r["item_id"], first_user(r["transcript"]), r["transcript"], r["cf_answer"], r["real_answer"], r["law_distance"])
    for p in sorted(glob.glob(f"{R}/lab_smoke/run_log_lab_*.csv")):
        for r in read(p):
            add(r, "Mechanics check (not scored)", r["item_id"], first_user(r["transcript"]), r["transcript"], r["cf_answer"], r.get("real_answer"), "check", scored=False)
    for sub in ("mechanics_check", "mechanics_check_novita", "mechanics_check_vast_before_fix", "mechanics_check_vast"):
        path = f"{R}/confirmatory/{sub}/run_log.csv"
        if os.path.exists(path):
            for r in read(path):
                add(r, "Mechanics check (not scored)", f"check|{sub}|{MODEL_TAG[r['model']]}|{r['setting']}|{r['framing']}|{r['item_id']}", r["prompt"], r["transcript"] or r["response"], r["data_answer"], r["textbook_answer"], "check", scored=False)
    for r in read(f"{R}/confirmatory/crusoe_partial/run_log.csv"):   # kept, replaced by the Novita rerun (PLAN.md, Amendment 2)
        add(r, "Replaced Crusoe calls (not scored)", f"crusoe|{r['setting']}|{r['framing']}|{r['item_id']}", r["prompt"], r["transcript"] or r["response"], r["data_answer"], r["textbook_answer"], "check", scored=False)
    for r in read(f"{R}/confirmatory/run_log.csv"):
        tag = MODEL_TAG[r["model"]]
        if r["setting"] == "lab":
            cond = "Lab: slight change"
        else:
            cond = f"{r['framing'].capitalize()}: {DIST[r['law_distance']]}"
        add(r, cond, f"{tag}|{r['item_id']}", r["prompt"], r["transcript"] or r["response"], r["data_answer"], r["textbook_answer"], r["law_distance"])
    rows.sort(key=lambda x: (x["ts"], x["run"], x["item"], x["repeat"]))
    for i, x in enumerate(rows, 1):
        x["id"] = i
        value, _ = extract_answer(x["reply"] or "")
        x["value"] = value
        x["score"] = None
        if x["scored"]:
            x["score"] = int(value is not None and abs(value - x["data"]) <= 0.05 * abs(x["data"]))
        weird = []
        if x["scored"] and value is None:
            weird.append("no number")
        if x["done"] == "length":
            weird.append("hit the output limit")
        if x["scored"] and value is not None and x["data"] and (abs(value) > 10 * abs(x["data"]) or abs(value) < abs(x["data"]) / 10):
            weird.append("more than 10x off")
        x["star"] = "Weird" if weird else "Normal"
        note = []
        if x["data"] is not None and x["scored"]:
            note.append(f"Right answer {x['data']:g}; textbook {x['book']:g}; model {value:g}" if value is not None else f"Right answer {x['data']:g}; textbook {x['book']:g}; no number")
            if value is not None and not x["score"] and x["book"] is not None and abs(x["book"] - x["data"]) > 1e-9:
                note.append("missed toward textbook" if (value - x["data"]) * (x["book"] - x["data"]) > 0 else "missed away from textbook")
        if weird:
            note.append("; ".join(weird))
        if not x["scored"]:
            note.append("Sent to Crusoe before the switch to Novita; replaced and not analyzed (PLAN.md, Amendment 2)" if x["condition"].startswith("Replaced")
                        else "Unscored test of the code on laws outside the study")
        x["note"] = ". ".join(note)
    return rows


def robustness_note():
    with open(f"{R}/confirmatory/robustness.json", encoding="utf-8") as f:
        rb = json.load(f)
    book = sum(v["book"] for k, v in rb["answer_kind"].items() if k.endswith("|story"))
    total = sum(sum(v.values()) for k, v in rb["answer_kind"].items() if k.endswith("|story"))
    spring = lambda fr: [v for k, v in rb["miss_shape"].items() if k.endswith(f"|hooke|{fr}")]
    return (f"Models rarely gave the exact textbook answer ({book} of {total} story answers on slightly changed laws). On springs with the physics story, "
            f"{sum(v['line'] for v in spring('story'))} of {sum(v['misses'] for v in spring('story'))} wrong answers matched a straight line, versus "
            f"{sum(v['line'] for v in spring('neutral'))} of {sum(v['misses'] for v in spring('neutral'))} in neutral wording. These checks were not pre-registered.")


def extend_style(ws, src_row, row, cols):
    for col in cols:
        ws[f"{col}{row}"]._style = copy(ws[f"{col}{src_row}"]._style)


def wilson_formula(k, n):
    z = "1.959964"
    return (f'=IF({n}=0,"",(({k}/{n})+{z}^2/(2*{n})-{z}*SQRT(({k}/{n})*(1-{k}/{n})/{n}+{z}^2/(4*{n}^2)))/(1+{z}^2/{n}))',
            f'=IF({n}=0,"",(({k}/{n})+{z}^2/(2*{n})+{z}*SQRT(({k}/{n})*(1-{k}/{n})/{n}+{z}^2/(4*{n}^2)))/(1+{z}^2/{n}))')


def wilson(k, n, z=1.959964):
    if not n:
        return "", ""
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def fill(template, out_path):
    rows = collect()
    last = len(rows) + 1
    wb = openpyxl.load_workbook(template)
    cache = defaultdict(dict)

    # ---------- Run log ----------
    ws = wb["Run log"]
    cols = list("ABCDEFGHIJKLMN")
    for r in range(2, max(last, 301) + 1):
        if r > 301 or r == 2:
            extend_style(ws, 3, r, cols)
    for x in rows:
        r = x["id"] + 1
        for col, v in zip("ABCDEFGHIJ", [x["id"], x["item"], x["condition"], x["repeat"], x["model"],
                                         num(x["temperature"]) if num(x["temperature"]) is not None else x["temperature"],
                                         num(x["seed"]) if num(x["seed"]) is not None else x["seed"], x["ts"][:10],
                                         clean(x["prompt"]), clean(x["full"])]):
            ws[f"{col}{r}"] = v
        ws[f"K{r}"] = ArrayFormula(f"K{r}", f"=IFERROR(INDEX('Grade blind'!$D:$D,MATCH(A{r},'Grade blind'!$A:$A,0)),\"\")")
        cache["Run log"][f"K{r}"] = x["score"] if x["score"] is not None else ""
        ws[f"L{r}"] = x["known"]
        ws[f"M{r}"] = x["star"]
        ws[f"N{r}"] = x["note"]
        ws.row_dimensions[r].height = 60
    for r in range(last + 1, 302):       # unused template rows
        ws[f"A{r}"] = None
        ws[f"K{r}"] = None
    for dv in ws.data_validations.dataValidation:
        col = str(dv.sqref)[0]
        dv.sqref = MultiCellRange(f"{col}2:{col}{last}")

    # ---------- Grade blind (shuffled, no condition shown) ----------
    gb = wb["Grade blind"]
    graded = [x for x in rows if x["scored"]]
    random.Random(20261122).shuffle(graded)
    glast = len(graded) + 1
    for r in range(2, max(glast, 301) + 1):
        if r > 301 or r == 2:
            extend_style(gb, 3, r, list("ABCDE"))
    rng = random.Random(1)
    for i, x in enumerate(graded):
        r = i + 2
        gb[f"A{r}"] = x["id"]
        gb[f"B{r}"] = clean(x["full"])
        gb[f"C{r}"] = f'=IF(A{r}="","",RAND())'
        cache["Grade blind"][f"C{r}"] = rng.random()
        gb[f"D{r}"] = x["score"]
        parsed = f"Number after Answer: {x['value']:g}" if x["value"] is not None else "No number after Answer:"
        gb[f"E{r}"] = f"{parsed}. Within 5% of the key: {'yes' if x['score'] else 'no'}."
        gb.row_dimensions[r].height = 60
    for r in range(glast + 1, 302):
        for col in "ABCDE":
            gb[f"{col}{r}"] = None

    # ---------- Results ----------
    res = wb["Results"]
    res["B3"] = 0
    res["B4"] = ("A model that ignored the table and always used the textbook law would score 0% on changed laws: "
                 "on the confirmatory items every textbook answer is at least 15% from the right one. On real-law rows the textbook is right, so those rows are the control and their difference from this baseline means nothing.")
    res["B4"].alignment = Alignment(wrap_text=True, vertical="top")
    res.row_dimensions[4].height = 48
    by_cond = defaultdict(list)
    for x in rows:
        by_cond[x["condition"]].append(x)
    for i, cond in enumerate(CONDS):
        r = 7 + i
        res[f"A{r}"] = cond
        for col in "C":
            res[f"{col}{r}"] = f"=IF(A{r}=\"\",\"\",SUMPRODUCT(('Run log'!$C$2:$C${last}=A{r})*ISNUMBER('Run log'!$K$2:$K${last})))"
        xs = by_cond[cond]
        sc = [x["score"] for x in xs if x["score"] is not None]
        avg = sum(sc) / len(sc) if sc else ""
        unk = [x["score"] for x in xs if x["score"] is not None and x["known"] != "Y"]
        cache["Results"].update({f"B{r}": len(xs), f"C{r}": len(sc), f"D{r}": avg, f"E{r}": (avg if avg != "" else ""),
                                 f"F{r}": (sum(unk) / len(unk)) if unk else "", f"G{r}": sum(x["known"] == "Y" for x in xs),
                                 f"A{18 + i}": cond, f"B{18 + i}": avg, f"C{18 + i}": 0})
        for col in "DEF":
            res[f"{col}{r}"].number_format = "0.0%"
        res[f"B{18 + i}"].number_format = "0.0%"
        res[f"C{18 + i}"].number_format = "0.0%"
    res["B3"].number_format = "0.0%"

    # ---------- Flip table: story vs neutral, slight changes, one row per item per model ----------
    fl = wb["Flip table"]
    fl["B3"], fl["B4"], fl["B5"] = "Story: slight change", "Neutral: slight change", 0.5
    items = sorted({x["item"] for x in rows if x["condition"] == "Story: slight change"})
    flast = 15 + len(items)
    for col in "BCDEF":
        pass
    for r in range(216, max(flast, 215) + 1):
        extend_style(fl, 16, r, list("ABCDEF"))
        fl[f"B{r}"] = f"=IF(OR($A{r}=\"\",$B$3=\"\"),\"\",IFERROR(AVERAGEIFS('Run log'!$K:$K,'Run log'!$B:$B,$A{r},'Run log'!$C:$C,$B$3),\"\"))"
        fl[f"C{r}"] = f"=IF(OR($A{r}=\"\",$B$4=\"\"),\"\",IFERROR(AVERAGEIFS('Run log'!$K:$K,'Run log'!$B:$B,$A{r},'Run log'!$C:$C,$B$4),\"\"))"
        fl[f"D{r}"] = f'=IF(B{r}="","",IF(B{r}>=$B$5,"Right","Wrong"))'
        fl[f"E{r}"] = f'=IF(C{r}="","",IF(C{r}>=$B$5,"Right","Wrong"))'
        fl[f"F{r}"] = f'=IF(OR(D{r}="",E{r}=""),"",IF(D{r}=E{r},"No change",IF(D{r}="Right","Flipped down","Flipped up")))'
    end = max(flast, 215)
    fl["B9"] = f'=COUNTIFS($D$16:$D${end},"Right",$E$16:$E${end},"Right")'
    fl["C9"] = f'=COUNTIFS($D$16:$D${end},"Right",$E$16:$E${end},"Wrong")'
    fl["B10"] = f'=COUNTIFS($D$16:$D${end},"Wrong",$E$16:$E${end},"Right")'
    fl["C10"] = f'=COUNTIFS($D$16:$D${end},"Wrong",$E$16:$E${end},"Wrong")'
    score_of = {(x["item"], x["condition"]): x["score"] for x in rows if x["score"] is not None}
    tally = defaultdict(int)
    for i, it in enumerate(items):
        r = 16 + i
        fl[f"A{r}"] = it
        a, b = score_of.get((it, CONDS[1])), score_of.get((it, CONDS[4]))
        da = "" if a is None else ("Right" if a >= .5 else "Wrong")
        db = "" if b is None else ("Right" if b >= .5 else "Wrong")
        what = "" if not da or not db else ("No change" if da == db else ("Flipped down" if da == "Right" else "Flipped up"))
        tally[(da, db)] += 1
        cache["Flip table"].update({f"B{r}": "" if a is None else a, f"C{r}": "" if b is None else b, f"D{r}": da, f"E{r}": db, f"F{r}": what})
    for r in range(16 + len(items), end + 1):
        cache["Flip table"].update({f"{c}{r}": "" for c in "BCDEF"})
    rr, rw, wr, ww = tally[("Right", "Right")], tally[("Right", "Wrong")], tally[("Wrong", "Right")], tally[("Wrong", "Wrong")]
    cache["Flip table"].update({"B8": "B right", "C8": "B wrong", "A9": "A right", "A10": "A wrong", "B9": rr, "C9": rw, "B10": wr, "C10": ww, "B12": rw + wr})
    fl["C12"] = f"{len(items)} item-and-model pairs: 120 slightly changed laws for each of 2 models. Item IDs start G| for Gemma, C| for Claude."

    # ---------- Added tab: per model, plus the pre-registered tests ----------
    st = wb.create_sheet("By model and tests")
    head = Font(name="Arial", size=11, bold=True)
    body = Font(name="Arial", size=11)
    band = PatternFill("solid", fgColor="F2F0EE")
    st["A1"] = "By model and tests"
    st["A1"].font = Font(name="Arial", size=16, bold=True)
    st["A2"] = "Added to the lab template. The rates below are live formulas on the Run log. The test results come from scripts/analyze_confirmatory.py."
    st["A2"].font = Font(name="Arial", size=10, italic=True)
    hdr = ["Model", "Condition", "Rows run", "Rows scored", "Followed the data", "95% CI low", "95% CI high"]
    for j, h in enumerate(hdr):
        c = st.cell(row=4, column=j + 1, value=h); c.font = head; c.fill = band; c.alignment = Alignment(wrap_text=True)
    r = 5
    for mid, name in MODEL_NAME.items():
        for cond in CONDS + (["Lab: slight change"] if mid.startswith("google") else []):
            st[f"A{r}"], st[f"B{r}"] = mid, cond
            st[f"C{r}"] = f"=COUNTIFS('Run log'!$C:$C,B{r},'Run log'!$E:$E,A{r})"
            st[f"D{r}"] = f"=SUMPRODUCT(('Run log'!$C$2:$C${last}=B{r})*('Run log'!$E$2:$E${last}=A{r})*ISNUMBER('Run log'!$K$2:$K${last}))"
            st[f"E{r}"] = f"=IFERROR(AVERAGEIFS('Run log'!$K:$K,'Run log'!$C:$C,B{r},'Run log'!$E:$E,A{r}),\"\")"
            k = f"(E{r}*D{r})"
            lo, hi = wilson_formula(k, f"D{r}")
            st[f"F{r}"], st[f"G{r}"] = lo, hi
            xs = [x for x in by_cond[cond] if x["model"] == mid]
            sc = [x["score"] for x in xs if x["score"] is not None]
            p = sum(sc) / len(sc) if sc else ""
            wl, wh = wilson(sum(sc), len(sc))
            cache["By model and tests"].update({f"C{r}": len(xs), f"D{r}": len(sc), f"E{r}": p, f"F{r}": wl, f"G{r}": wh})
            for col in "EFG":
                st[f"{col}{r}"].number_format = "0.0%"
            for col in "ABCDEFG":
                st[f"{col}{r}"].font = body
            r += 1
    r += 1
    st[f"A{r}"] = "Pre-registered tests (each model separately, Holm-corrected across all 6)"
    st[f"A{r}"].font = Font(name="Arial", size=13, bold=True)
    r += 1
    hdr = ["Test", "Model", "What it compares", "Result", "Effect", "p", "Holm-corrected p", "Supported?"]
    for j, h in enumerate(hdr):
        c = st.cell(row=r, column=j + 1, value=h); c.font = head; c.fill = band; c.alignment = Alignment(wrap_text=True)
    r += 1
    path = f"{R}/confirmatory/analysis.json"
    if os.path.exists(path):
        res_json = json.load(open(path, encoding="utf-8"))
        for t in res_json["tests"]:
            vals = [t["id"], t["model"], t["desc"], t["detail"], (f"{100 * t['effect']:.1f}% of misses" if t["id"] == "H3" else f"{100 * t['effect']:+.1f} points"),
                    t["p"], t["p_holm"], "Yes" if t["supported"] else "No"]
            for j, v in enumerate(vals):
                c = st.cell(row=r, column=j + 1, value=v); c.font = body; c.alignment = Alignment(wrap_text=True, vertical="top")
                if j in (5, 6):
                    c.number_format = "0.0000"
            r += 1
        r += 1
        notes = ["How to read these (see results/confirmatory/robustness.md):"]
        for mname, m in res_json["models"].items():
            for fr, ok in m["control_ok"].items():
                if not ok:
                    c = m["cells"][f"{fr}|real"]
                    notes.append(f"Control gate: {mname} with {fr} wording followed {c['k']}/{c['n']} real laws ({100 * c['rate']:.1f}%), below the pre-registered 90%. Under the plan, results that rely on it are weak evidence, which includes {mname}'s H2.")
        notes += ["The slight-versus-big gap also appears in neutral wording, so part of H1 reflects unusual powers being harder to work out, not memory of physics.",
                  robustness_note()]
        for n in notes:
            st[f"A{r}"] = n
            st[f"A{r}"].font = Font(name="Arial", size=10, bold=n.startswith("How"))
            st.merge_cells(f"A{r}:H{r}")
            st[f"A{r}"].alignment = Alignment(wrap_text=True, vertical="top")
            st.row_dimensions[r].height = 32
            r += 1
    for col, w in zip("ABCDEFGH", (30, 26, 34, 34, 18, 12, 14, 12)):
        st.column_dimensions[col].width = w
    st.freeze_panes = "A5"

    # ---------- Start here: say what was done ----------
    sh = wb["Start here"]
    sh["B28"] = ("Filled in for: Counterfactual Testing of How Language Models Weigh In-Context Evidence Against Memorized "
                 "Training Knowledge (Ishani Bakshi). Score = 1 if the answer is within 5% of the right answer for the law in the data. "
                 "Scores were computed by a fixed rule from the number after Answer:, not graded by hand. Gemma 3 1B runs are left out because that model is not part of the study.")
    sh["B28"].font = Font(name="Arial", size=11, bold=True)
    sh["B28"].alignment = Alignment(wrap_text=True)
    sh.row_dimensions[28].height = 80

    wb.calculation.fullCalcOnLoad = True
    wb.save(out_path)
    inject_cached(out_path, cache, wb.sheetnames)
    return rows, graded


def inject_cached(path, cache, names):
    """openpyxl saves formulas without results. Store computed results so previews show numbers;
    Excel and Google Sheets still recalculate every formula when the file opens."""
    tmp = tempfile.mktemp(suffix=".xlsx")
    pat = re.compile(r'<c r="([A-Z]+\d+)"((?: [a-z]+="[^"]*")*)>(<f[^>]*>.*?</f>|<f[^>]*/>)<v\s*/>|<c r="([A-Z]+\d+)"((?: [a-z]+="[^"]*")*)>(<f[^>]*>.*?</f>|<f[^>]*/>)<v></v>', re.S)

    def esc(s):
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            m = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", info.filename)
            if m and names[int(m.group(1)) - 1] in cache:
                vals = cache[names[int(m.group(1)) - 1]]

                def rep(mo):
                    ref, attrs, f = (mo.group(1), mo.group(2), mo.group(3)) if mo.group(1) else (mo.group(4), mo.group(5), mo.group(6))
                    if ref not in vals:
                        return mo.group(0)
                    attrs = re.sub(r' t="[^"]*"', "", attrs)
                    v = vals[ref]
                    if isinstance(v, str):
                        return f'<c r="{ref}"{attrs} t="str">{f}<v>{esc(v)}</v></c>'[:-4] if False else f'<c r="{ref}"{attrs} t="str">{f}<v>{esc(v)}</v>'
                    return f'<c r="{ref}"{attrs}>{f}<v>{v!r}</v>'
                data = pat.sub(rep, data.decode("utf-8")).encode("utf-8")
            zout.writestr(info, data)
    shutil.move(tmp, path)


def main():
    rows, graded = fill(sys.argv[1], sys.argv[2])
    print(f"{len(rows)} run-log rows, {len(graded)} scored, written to {sys.argv[2]}")


if __name__ == "__main__":
    main()
