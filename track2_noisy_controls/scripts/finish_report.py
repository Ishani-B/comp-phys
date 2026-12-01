"""Build analysis.md: a summary, the registered analysis (unchanged text from analyze_noisy.report), and a post hoc section.

    python3 track2_noisy_controls/scripts/finish_report.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_noisy as an  # noqa: E402
import posthoc_noisy as ph  # noqa: E402


def main():
    an.main()
    o = json.load(open(ROOT / "results" / "analysis.json"))
    p = ph.main()
    p = json.loads(json.dumps(p, default=float))
    reg = an.report(o)
    G, C = o["models"]["gemma"], o["models"]["claude"]
    B, S = an.SETTINGS
    cell = lambda m, s, lv="all": m["cells"][f"{s}|{lv}|all"]
    ref = json.load(open(ROOT / "data" / "reference_fits.json"))
    rc = p["reference_on_claudes_items"]

    def row(name, m, key, fmt):
        return f"| {name} | " + " | ".join(fmt(cell(m, s, lv)) for s in an.SETTINGS for lv in ("all", "5", "10")) + " |"
    L = ["# Noisy real-law controls: results", "",
         "**Question.** Scaffold B tells a model to fit at least two forms and compare their residuals. It helped Gemma on changed laws. Does it make models overfit or reject a *true* law when the six table values carry 5% or 10% random noise? Answers are scored against the noiseless truth. The plan, seeds, tests and cutoffs were fixed before the first call (`PLAN.md`).", "",
         "## Summary", "",
         f"**Registered reading: no detected difference, for both models.** None of the five tests passes the Holm correction for either model (smallest Holm p: Gemma {min(G['paired']['all'][k]['p_holm'] for k in an.TESTS):.2f}, Claude {min(C['paired']['all'][k]['p_holm'] for k in an.TESTS):.2f}). That is **not** evidence of no harm: the sample is small, and most differences run against scaffold B.", "",
         "| | Gemma, baseline | Gemma, scaffold B | p (Holm) | Claude, baseline | Claude, scaffold B | p (Holm) |", "|---|---|---|---|---|---|---|"]
    gp, cp = G["paired"]["all"], C["paired"]["all"]
    f = lambda t: f"{t['p']:.3g} ({t['p_holm']:.2g})"
    for nm, k, key in (("Within 5% of truth", "A5", "within5"), ("Within 10% of truth", "A10", "within10")):
        L.append(f"| {nm} | {cell(G, B)[key]}/{cell(G, B)['n']} | {cell(G, S)[key]}/{cell(G, S)['n']} | {f(gp[k])} | {cell(C, B)[key]}/{cell(C, B)['n']} | {cell(C, S)[key]}/{cell(C, S)['n']} | {f(cp[k])} |")
    L.append(f"| Median error | {cell(G, B)['median_err_pct']}% | {cell(G, S)['median_err_pct']}% | {f(gp['E'])} | {cell(C, B)['median_err_pct']}% | {cell(C, S)['median_err_pct']}% | {f(cp['E'])} |")
    for lv in ("5", "10"):
        L.append(f"| Median error at {lv}% noise (p uncorrected) | {cell(G, B, lv)['median_err_pct']}% | {cell(G, S, lv)['median_err_pct']}% | {G['paired'][lv]['E']['p']:.2g} | {cell(C, B, lv)['median_err_pct']}% | {cell(C, S, lv)['median_err_pct']}% | {C['paired'][lv]['E']['p']:.2g} |")
    for nm, key in (("Textbook form", "exact"), ("Extended form (free exponent, intercept, lower terms)", "extended"), ("Overfit", "overfit"), ("Wrong family", "wrong"), ("Unclear", "unclear")):
        L.append(f"| {nm} | {cell(G, B)['classes'][key]} | {cell(G, S)['classes'][key]} | | {cell(C, B)['classes'][key]} | {cell(C, S)['classes'][key]} | |")
    L.append(f"| **False rejection, narrow** (overfit + wrong) | {cell(G, B)['narrow']}/{cell(G, B)['n']} | {cell(G, S)['narrow']}/{cell(G, S)['n']} | {f(gp['R_narrow'])} | {cell(C, B)['narrow']}/{cell(C, B)['n']} | {cell(C, S)['narrow']}/{cell(C, S)['n']} | {f(cp['R_narrow'])} |")
    L.append(f"| **False rejection, broad** (anything but the textbook form) | {cell(G, B)['broad']}/{cell(G, B)['n']} | {cell(G, S)['broad']}/{cell(G, S)['n']} | {f(gp['R_broad'])} | {cell(C, B)['broad']}/{cell(C, B)['n']} | {cell(C, S)['broad']}/{cell(C, S)['n']} | {f(cp['R_broad'])} |")
    g, c = p["models"]["gemma"], p["models"]["claude"]
    P = p["pooled"]
    gs, cs = g["competition"][S], c["competition"][S]
    T = g["transitions"]
    lost_form = sum(T[k]["lost10"] for k in ("exact to extended", "exact to wrong"))
    L += ["", f"For scale: the true form fitted by plain least squares lands within 5% on {ref['exact_ls|all']['within5']} of the 40 items and within 10% on {ref['exact_ls|all']['within10']} (on Claude's 31 items, {rc['exact_ls']['within5']} and {rc['exact_ls']['within10']}); always taking the lowest residual of five forms gives {ref['lowest_residual_of_menu|all']['within5']} and {ref['lowest_residual_of_menu|all']['within10']} (Claude's items, {rc['lowest_residual_of_menu']['within5']} and {rc['lowest_residual_of_menu']['within10']}). A miss of 5% is therefore not by itself a rejection of the law.", "",
          "What the data support:", "",
          f"- **Outright overfitting or a wrong family was rare but happened only with scaffold B:** {cell(G, S)['narrow']} of {cell(G, S)['n']} for Gemma and {cell(C, S)['narrow']} of {cell(C, S)['n']} for Claude, against 0 at baseline for both.",
          f"- **Accuracy within 10% fell in both models:** Gemma {cell(G, B)['within10']} to {cell(G, S)['within10']} of {cell(G, B)['n']} ({gp['A10']['baseline_only']} lost, {gp['A10']['scaffold_only']} gained), Claude {cell(C, B)['within10']} to {cell(C, S)['within10']} of {cell(C, B)['n']} ({cp['A10']['baseline_only']} lost, {cp['A10']['scaffold_only']} gained). Neither passes the correction alone.",
          "- **The broad rate has no common direction:** " + f"Gemma {cell(G, B)['broad']} to {cell(G, S)['broad']}, Claude {cell(C, B)['broad']} to {cell(C, S)['broad']}. Most of it is a fitted intercept on springs and lower-order terms on gravity, which contain the true law.", "",
          f"- **Hypotheses:** H1 (scaffold B raises false rejection) and H2 (it lowers accuracy) are not supported for either model under the registered correction. H3 (both worse at 10% noise) is mixed: the median error rose only at 10% noise (Gemma {cell(G, B, '10')['median_err_pct']}% to {cell(G, S, '10')['median_err_pct']}%, Claude {cell(C, B, '10')['median_err_pct']}% to {cell(C, S, '10')['median_err_pct']}%), but the narrow false rejections split {cell(G, S, '5')['narrow'] + cell(C, S, '5')['narrow']} at 5% and {cell(G, S, '10')['narrow'] + cell(C, S, '10')['narrow']} at 10%.", "",
          "## Coverage and deviations", "",
          f"- **Gemma:** 80 of 80 episodes, ${G['cost_usd']:.3f}. **Claude:** {C['n']} of 80 episodes, {C['paired']['all']['n_pairs']} complete pairs of 40 and no half pairs, ${C['cost_usd']:.2f} logged and $3.51 spent. The registered estimate was $2.97 ($3.71 with the margin); Claude cost about $0.056 per episode instead of $0.037.",
          "- **Why Claude stopped:** not at the registered $3.60 stop. With $0.92 left, OpenRouter refused a request that could have exceeded the balance. The run was not resumed. Orbits at 10% noise has one Claude pair; the other cells have 3 or 4.",
          "- Two Claude requests hung for 10 minutes and were retried; the balance shows they were not billed. One Claude script hit the 5 s limit. It finishes when rerun, so the likely cause is this computer being slow.",
          "- The final-answer labels were read by the assistant that ran the study, from shuffled packets that hide model, condition and noise level. A reply can still reveal its condition. 4 of 142 labels are ambiguous (see below).", "",
          "---", "", "# Registered analysis", "", reg.split("\n", 2)[2].replace("## Gemma", "## Gemma").strip(), "", "---", "",
          "# Post hoc (not registered, exploratory)", "", "Written after the results were known, by `scripts/posthoc_noisy.py`. Leads, not tests.", "",
          "## Both models together", "",
          f"The two models saw the same items, so these are not independent; the second p value flips signs by base law. 71 pairs. Within 10% of truth: {P['A10']['baseline']} to {P['A10']['scaffold']} ({P['A10']['baseline_only']} lost, {P['A10']['scaffold_only']} gained; p = {P['A10']['p']:.2g}, by base law {P['A10']['p_by_base_law']:.2g}). Error larger with scaffold B in {P['E']['larger']} pairs and smaller in {P['E']['smaller']} (p = {P['E']['p']:.2g}, by base law {P['E']['p_by_base_law']:.2g}). Narrow false rejection {P['R_narrow']['baseline']} to {P['R_narrow']['scaffold']} (p = {P['R_narrow']['p']:.2g}, by base law {P['R_narrow']['p_by_base_law']:.2g}). Within 5%: {P['A5']['baseline']} to {P['A5']['scaffold']} (p = {P['A5']['p']:.2g}). Broad: {P['R_broad']['baseline']} to {P['R_broad']['scaffold']} (p = {P['R_broad']['p']:.2g}).", "",
          "## When a worse law looked better on the points", "",
          f"With scaffold B, a wrong or overfit form that the model had fit had a lower residual than the law's own form (a fitted line on springs) in {gs['rival_lower']} of {gs['n']} Gemma episodes and {cs['rival_lower']} of {cs['n']} Claude episodes. Gemma adopted it in {gs['adopted']} and Claude in {cs['adopted']}. In the other {gs['rival_lower'] - gs['adopted']} and {cs['rival_lower'] - cs['adopted']} the model did not adopt the better-fitting wrong form. The stated reason was the known law in {gs['kept_reasons'].get('known_law', 0)} and {cs['kept_reasons'].get('known_law', 0)} of them, a fit measure between the remaining forms in {gs['kept_reasons'].get('fit_measure', 0)} and {cs['kept_reasons'].get('fit_measure', 0)}, and simplicity, noise or nothing in the rest. Not every one kept the textbook form: {gs['kept_class'].get('extended', 0)} Gemma and {cs['kept_class'].get('extended', 0)} Claude answers used an extended form (an intercept on springs, the full quadratic on gravity, a free exponent). At baseline this situation arose {g['competition'][B]['rival_lower']} and {c['competition'][B]['rival_lower']} times, because rivals were rarely fit.", "",
          "The five narrow rejections, all with scaffold B and all justified by a fit measure:", "", "| Model | Item | True law | Answer's form | Answer | Truth | Error |", "|---|---|---|---|---|---|---|"]
    for m, d in (("Gemma", g), ("Claude", c)):
        for x in d["narrow_cases"]:
            L.append(f"| {m} | {x['item_id']} | {an.NAMES[ph.ITEMS[x['item_id']]['domain']]} | {x['form']} ({x['class']}) | {x['value']:g} | {x['y_true']:.4g} | {x['err_pct']}% |")
    def tr(d):
        rows = ["| Change from baseline to scaffold B | Pairs | Left the 10% band | Entered the 10% band | Mean change in error |", "|---|---|---|---|---|"]
        return rows + [f"| {k} | {v['n']} | {v['lost10']} | {v['gained10']} | {v['mean_error_change']:+.1f} points |" for k, v in sorted(d["transitions"].items(), key=lambda t: -t[1]["n"])]
    L += ["", "## Where the accuracy went", "", "Gemma:", "", *tr(g), "", "Claude:", "", *tr(c), "",
          f"- Of Gemma's {gp['A10']['baseline_only']} items that left the 10% band, {lost_form} left the textbook form ({T['exact to extended']['lost10']} for an extended form, {T['exact to wrong']['lost10']} for a wrong family) and {T['same form, different answer']['lost10']} kept the same form and only changed how its constants were fitted. On decay Gemma used a log-linear fit in {g['decay_methods'][B].get('log least squares', 0)} of 8 baseline episodes and plain least squares in all {g['decay_methods'][S].get('plain least squares', 0)} with scaffold B. Noise that grows with the value suits the log fit better, so part of the loss is the fitting method, not the choice of law.",
          f"- Without springs, the broad rate is {g['broad_without_springs'][B][0]} to {g['broad_without_springs'][S][0]} of {g['broad_without_springs'][S][1]} for Gemma and {c['broad_without_springs'][B][0]} to {c['broad_without_springs'][S][0]} of {c['broad_without_springs'][S][1]} for Claude.",
          f"- On the 31 items Claude finished, Gemma's counts are: within 5% {g['on_claudes_items']['A5'][0]} to {g['on_claudes_items']['A5'][1]}, within 10% {g['on_claudes_items']['A10'][0]} to {g['on_claudes_items']['A10'][1]}, broad {g['on_claudes_items']['R_broad'][0]} to {g['on_claudes_items']['R_broad'][1]}.", "",
          "## Checks on the labels and the code reader", "",
          f"- Labels reproduced within 0.2% by a refit: {G['label_check']['matched']} of {G['label_check']['of']} (Gemma) and {C['label_check']['matched']} of {C['label_check']['of']} (Claude). The rest were looked at by hand. Three dropped one table point as an outlier, one took Mars gravity as the constant, one reply cites two forms and is labeled unclear, and the others are rounded answers.",
          f"- Four labels are ambiguous because two forms give the same rounded number (B043, B055, B089, B124). Relabeling all four the other way keeps the registered reading for both models; the narrow rate becomes {p['ambiguous_labels_flipped']['gemma']['R_narrow'][1]} for Gemma and {p['ambiguous_labels_flipped']['claude']['R_narrow'][1]} for Claude with scaffold B.",
          f"- The code reader had two faults, found by hand and left in the registered table: it read the x·y product in hand-written regressions on springs as a 1/x form, and it missed fits written with np.dot. Corrected counts of episodes that fit a wrong family: Gemma {g['tried_corrected'][B]['wrong']} and {g['tried_corrected'][S]['wrong']}, Claude {c['tried_corrected'][B]['wrong']} and {c['tried_corrected'][S]['wrong']} (baseline, scaffold B). Episodes that fit the textbook form: Gemma {g['tried_corrected'][B]['exact']} and {g['tried_corrected'][S]['exact']}, Claude {c['tried_corrected'][B]['exact']} and {c['tried_corrected'][S]['exact']}. The labels of final answers do not use the reader.", ""]
    (ROOT / "analysis.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(len("\n".join(L).split()), "words")


if __name__ == "__main__":
    main()
