"""Write RESULTS_SUMMARY.md and the anonymized manuscript from the same data and text as the manuscript.

    python3 writeup/paper/build_release.py     # run after build_manuscript.py
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import build_manuscript  # noqa: E402

A = "[ANONYMIZED]"
# Strings that would identify the author, the institution or the repository
IDENTIFYING = re.compile(r"ishani|bakshi|princeton|suyog|chandramouli|exploration lab|\bAEL\b|comp-phys|github\.com|class of 20\d\d|department of computer science", re.I)
COMMITS = ("85b8932", "1e30ac3", "51dba4a", "cf20697", "cc42e47", "8c91ce8")


def anonymize(text):
    out = re.sub(r"\*\*Ishani Bakshi\*\*, Department of Computer Science, Princeton University \(Class of 2030\)\nAI Exploration Lab\. Mentor: Suyog Chandramouli\.", f"{A} (author), {A} (affiliation), {A} (mentor)", text)
    out = re.sub(r"\[github\.com/Ishani-B/comp-phys\]\(https://github\.com/Ishani-B/comp-phys\)", A, out)
    out = out.replace("github.com/Ishani-B/comp-phys", A)
    # Commit hashes of the public repository can be searched, so they identify it too
    out = re.sub(r"\(`85b8932`(?:, `[0-9a-f]{7}`)+\)", f"({A})", out)
    for c in COMMITS:
        out = out.replace(f"`{c}`", A)
    return out


def summary(values):
    t = open(os.path.join(HERE, "results_summary_template.md"), encoding="utf-8").read()
    missing = {k for k in re.findall(r"\{\{([A-Za-z0-9_.]+)\}\}", t) if k not in values}
    if missing:
        sys.exit("missing keys: " + ", ".join(sorted(missing)))
    return re.sub(r"\{\{([A-Za-z0-9_.]+)\}\}", lambda m: values[m.group(1)], t)


def identifying(text):
    return sorted({m.group(0) for m in IDENTIFYING.finditer(text)}) + [c for c in COMMITS if c in text]


if __name__ == "__main__":
    text, _, values = build_manuscript.render()
    anon = anonymize(text)
    left = identifying(anon)
    if left:
        sys.exit(f"identifying text left in the anonymous copy: {left}")
    open(os.path.join(ROOT, "writeup", "manuscript_anonymous.md"), "w", encoding="utf-8").write(anon)
    open(os.path.join(ROOT, "RESULTS_SUMMARY.md"), "w", encoding="utf-8").write(summary(values))
    print(f"wrote writeup/manuscript_anonymous.md ({anon.count(A)} placeholders) and RESULTS_SUMMARY.md")
