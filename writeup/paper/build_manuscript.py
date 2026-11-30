"""Fill the manuscript template with recomputed numbers.

    python3 writeup/paper/build_manuscript.py      # writes writeup/manuscript.md
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paper_numbers  # noqa: E402


def render():
    text = open(os.path.join(HERE, "manuscript_template.md"), encoding="utf-8").read()
    values = {k: str(v) for k, v in paper_numbers.build().items()}
    used, missing = set(), set()

    def sub(m):
        k = m.group(1)
        if k not in values:
            missing.add(k)
            return m.group(0)
        used.add(k)
        return values[k]

    out = re.sub(r"\{\{([A-Za-z0-9_.]+)\}\}", sub, text)
    if missing:
        sys.exit("missing keys: " + ", ".join(sorted(missing)))
    return out, used, values


if __name__ == "__main__":
    out, used, values = render()
    path = os.path.join(os.path.dirname(HERE), "manuscript.md")
    open(path, "w", encoding="utf-8").write(out)
    print(f"wrote {path}: {len(out.split())} words, {len(used)} of {len(values)} registry values used")
