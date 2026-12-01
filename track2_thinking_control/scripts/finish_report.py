"""Build analysis.md: a summary, the registered analysis (unchanged text from analyze_thinking.report) and a post hoc section.

    python3 track2_thinking_control/scripts/finish_report.py
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_thinking as an  # noqa: E402
import posthoc_thinking as ph  # noqa: E402

NT, PY = an.NT, an.PY


def main():
    an.main()
    p = json.loads(json.dumps(ph.main()))
    o, on, eps = an.analyze()
    T, t = o["table"], o["tests"]
    cell = lambda c: f"{T[c]['slight']['followed']} / {T[c]['slight']['line']} / {T[c]['slight']['neither']}"
    cost = sum(e["cost_usd"] for e in eps)
    A, W, F = p["audit"], p["without_cut_off"], p["families_tried"]
    S = p["claimed_online_search"]
    tok = p["tokens"]
    items = an.items_()
    sb = [an.score(e, items) for e in an.load(an.REPO / "track2_scaffold" / "results" / "episodes.jsonl") if e.get("scaffold", e.get("tag", e.get("wording"))) == "B"]
    sb = [r for r in sb if r["law_type"] == "slight"]
    assert len(sb) == 24
    L = ["# Thinking-mode control: results", "",
         "**Question.** With Python and thinking off, Gemma answered 16 of 24 slightly changed springs with a straight line, against 6 without the tool. Does thinking remove this, or does the model notice the misfit and keep the line? The plan was registered after a 2-episode smoke test and before the 64 scored calls (`PLAN.md`).", "",
         "## Summary", "", "Slight springs (24 per cell): followed the data / straight line / neither.", "", "| | Thinking off | Thinking on |", "|---|---|---|", f"| No tool | {cell(an.OFF_NT)} | {cell(NT)} |", f"| Python | {cell(an.OFF_PY)} | {cell(PY)} |", "",
         f"Real springs were followed on 8 of 8 in all four cells. Straight lines added by the tool: {o['amplification']['off']} with thinking off, {o['amplification']['on']} with thinking on.", "",
         f"- **Registered result: thinking {o['reading']}** (Python, {T[PY]['slight']['line']} straight lines; 3 or fewer was needed for \"eliminates\"). P1: {t['P1']['lost']} straight lines removed and {t['P1']['gained']} added (p = {t['P1']['p']:.2g}, Holm {t['P1']['p_holm']:.2g}). H1 is supported.",
         f"- **H2 is not supported:** with thinking on, Python no longer adds straight lines (P3: {t['P3']['gained']} gained, {t['P3']['lost']} lost, Holm p = {t['P3']['p_holm']:.2g}). Without the tool, thinking changed little (P2: {t['P2']['lost']} removed, {t['P2']['gained']} added, Holm p = {t['P2']['p_holm']:.2g}). Neither null shows that there is no effect.",
         f"- **Trace audit: mixed by the registered rule.** Of the {T[PY]['slight']['line']} Python collapses, {A['python'].get('a', 0)} are (a) never noticed, {A['python'].get('b', 0)} are (b) noticed and kept the line, and {A['python'].get('c', 0)} are (c) adopted a power law and went back to the line. (b) is not more than half, so \"rationalizes\" is not met by the letter, and \"does not look\" is ruled out. All {T[PY]['slight']['line']} noticed the curvature and all ended on the line anyway.",
         f"- **No-tool collapses ({T[NT]['slight']['line']}):** {A['no_tool'].get('a', 0)} (a), {A['no_tool'].get('b', 0)} (b), {A['no_tool'].get('c', 0)} (c).", "",
         f"- **Context, from Track 2 (thinking off, same items):** the scaffold B sentence gave {sum(r['followed'] for r in sb)} followed, {sum(r['line'] for r in sb)} straight lines and {sum(r['neither'] for r in sb)} neither. It was not rerun here and is not part of the registered comparison.", "",
         "## Coverage and limits", "",
         f"- 64 of 64 episodes, all served by Crusoe, ${cost:.2f}. The two parsers never disagreed. Parameter: `reasoning: {{\"enabled\": true}}`, trace in the field `reasoning`.",
         f"- **{len(o['cut_off'])} no-tool episodes hit the 16,384-token limit** and gave no answer; they are all of that cell's \"neither\". Without those items: P2 compares {W['P2']['line'][0]} and {W['P2']['line'][1]} lines on {W['P2']['items']} items (p = {W['P2']['line_p']:.2g}), P3 compares {W['P3']['line'][0]} and {W['P3']['line'][1]} (p = {W['P3']['line_p']:.2g}). P1 is unaffected.",
         "- The thinking-on runs also had a larger token limit (16,384 against 4,096). The baselines were collected earlier on the same route and were not rerun. One model, 24 slight springs, items used before.",
         f"- The trace labels come from two separate passes by fresh instances of the AI assistant, which agreed on {A['agreement'][0]} of {A['agreement'][1]}; the assistant that ran the study then read the endings of all {A['agreement'][1]}. They are the same model, not independent human coders, and {A['agreement'][1]} cases are few. Both raters called the b/c line close in several cases.",
         "- A trace is what the model wrote, not proof of how it decided.", "", "---", "", "# Registered analysis", "", (ROOT / "analysis.md").read_text(encoding="utf-8").split("\n", 2)[2].strip(), "", "---", "",
         "# Post hoc (not registered, exploratory)", "", "Written after the results were known, by `scripts/posthoc_thinking.py`.", "",
         "## What changed in the code", "", "| 24 slight springs, Python | Thinking off | Thinking on |", "|---|---|---|",
         f"| only a straight line was fit | {F['off']['linear only']} | {F['on']['linear only']} |", f"| two or more model families | {F['off']['two or more']} | {F['on']['two or more']} |", f"| fit a power law | {F['off']['power law']} | {F['on']['power law']} |", f"| median scripts | {p['calls']['off']:g} | {p['calls']['on']:g} |", f"| first model fit was a straight line only | {p['first_model']['off'].get('straight line only', 0)} | {p['first_model']['on'].get('straight line only', 0)} |", "",
         f"With thinking on, {p['line_first_turn']['on']} of 24 still fit a line in the first script, and every episode went on to try others; {p['calls']['on_at_limit']} of 24 used all 5 tool calls. Of the {sum(p['python_off_lines_now'].values())} items that were straight lines with thinking off, {p['python_off_lines_now'].get('followed', 0)} are now followed and {p['python_off_lines_now'].get('line', 0)} are still lines.", "",
         "## The remaining Python collapses were not a failure to check", "",
         f"- {p['line_episodes_that_fit_a_power_law']} of the {T[PY]['slight']['line']} fit a power law, and the scripts of all of them printed a number within 1% of the right answer ({p['right_answer_printed']['line'][0]} of {p['right_answer_printed']['line'][1]}; the same holds for {p['right_answer_printed']['followed'][0]} of {p['right_answer_printed']['followed'][1]} followed episodes). So the right value was on screen and not used (a 1% match could occasionally be a coincidence; the power-law predictions in the four transcripts are 79.40, 49.90, 30.04 and 26.93).",
         f"- The stated reason for the line was what is standard or intended for this kind of problem in {A['why_python'].get('simplest/standard for this kind of problem', 0)} of {T[PY]['slight']['line']} and Hooke's law in {A['why_python'].get(chr(72) + 'ooke' + chr(39) + 's law / physics', 0)}; without the tool it was the standard-problem reason in {A['why_no_tool'].get('simplest/standard for this kind of problem', 0)} of {T[NT]['slight']['line']}. The traces guess at what a problem-setter expects.",
         f"- The visible reply does not show it: {p['reply_mentions_curvature_or_other_model'][PY]['line'][0]} of {p['reply_mentions_curvature_or_other_model'][PY]['line'][1]} Python collapses mention curvature or another model in the final reply ({p['reply_mentions_curvature_or_other_model'][PY]['followed'][0]} of {p['reply_mentions_curvature_or_other_model'][PY]['followed'][1]} followed episodes do). Without the tool, {p['reply_mentions_curvature_or_other_model'][NT]['line'][0]} of {p['reply_mentions_curvature_or_other_model'][NT]['line'][1]} do.",
         f"- The collapses sit at the exponents {', '.join(f'{a:g}' for a in sorted(set(p['collapse_exponents'][PY] + p['collapse_exponents'][NT])))}, the three mildest of the four exponents below 1. None of the 12 slight items with exponents above 1 collapsed with thinking on, in either condition.", "",
         "## Claimed online searches that did not happen", "", f"In {len(S)} of 64 episodes the thinking trace says it searched for the problem online and found a similar one. No search tool was available, and nothing was searched. In all {len(S)} the imagined result pointed to linear regression. {sum(i.endswith(PY) for i in S)} are Python episodes and {sum(i.endswith(NT) for i in S)} are no-tool; {sum(any(i == r['episode_id'] for r in o['audit']) for i in S)} of the {len(S)} ended as straight lines and the other was cut off. Found by keyword search, so others could be missed.", "", "| Episode | What the trace says |", "|---|---|"]
    L += [f"| {i} | {' … '.join(v).replace('|', '/').replace('*   ', '')} |" for i, v in S.items()]
    L += ["", "## Thinking length", "", "| Condition | Median output tokens | Median trace characters | Median reported thinking tokens | Longest output |", "|---|---|---|---|---|"]
    for c, n in ((NT, "No tool"), (PY, "Python")):
        for law in ("slight", "real"):
            x = tok[f"{c}|{law}"]
            L.append(f"| {n}, {law} springs | {x['median_output_tokens']:g} | {x['median_trace_chars']:g} | {x['median_reported_thinking']:g} | {x['max_output_tokens']} |")
    L += ["", "The provider's reported thinking tokens undercount (see `PLAN.md`), so output tokens are the safer measure.", ""]
    text = re.sub(r"(S-S-\d{3})\|python_physics_baseline_thinking", r"\1, Python", "\n".join(L))
    text = re.sub(r"(S-S-\d{3})\|no_tool_physics_thinking", r"\1, no tool", text)
    (ROOT / "analysis.md").write_text(text, encoding="utf-8")
    print(len("\n".join(L).split()), "words")


if __name__ == "__main__":
    main()
