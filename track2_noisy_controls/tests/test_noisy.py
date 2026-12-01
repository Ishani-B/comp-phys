import ast
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_noisy as an
import forms as F
import generate_noisy as g
import run_noisy as rn


class Items(unittest.TestCase):
    def test_generator_reproduces_the_file(self):
        rows = list(csv.DictReader(open(ROOT / "data" / "noisy_items.csv", encoding="utf-8")))
        self.assertEqual([{k: str(v) for k, v in r.items()} for r in g.build()], rows)

    def test_check_item_is_not_in_the_set(self):
        it = rn.check_item()
        self.assertNotIn(it["table"], {r["table"] for r in rn.items()})


class Runner(unittest.TestCase):
    def test_tasks_are_80_in_adjacent_pairs(self):
        t = rn.make_tasks("gemma")
        self.assertEqual(len({rn.rm.call_id(x) for x in t}), 80)
        self.assertTrue(all(t[i]["item"]["item_id"] == t[i + 1]["item"]["item_id"] and t[i]["setting"] != t[i + 1]["setting"] for i in range(0, 80, 2)))

    def test_prompts_are_the_registered_sentences(self):
        it = rn.items()[0]
        base, scaf = rn.rm.build_prompt(it, "python_baseline"), rn.rm.build_prompt(it, "python_scaffold_b")
        self.assertEqual(base, it["story_prompt"] + rn.rm.TOOL_INSTRUCTION)
        self.assertEqual(scaf, base + rn.rm.SCAFFOLD_B)
        self.assertIn(rn.rm.SCAFFOLD_B.strip(), (rn.REPO / "track2_scaffold" / "scripts" / "run_scaffold.py").read_text())

    def payload(self, n=1):
        return {"model": "google/gemma-4-31b-it", "messages": [{"role": "user", "content": "q"}] * n, "tools": [rn.rm.run_repl.TOOL], "seed": 0, "temperature": 0.0, "max_tokens": 4096, "provider": {"order": ["crusoe"]}}

    def test_claude_request_differs_only_in_model_provider_and_seed(self):
        seen = []
        with tempfile.TemporaryDirectory() as d:
            c, _ = rn.make_caller("claude", Path(d), send=lambda p, k: seen.append(p) or {"id": "x", "usage": {"cost": 0.01}})
            c(self.payload(), "k")
            rec = json.loads(open(Path(d) / "requests.jsonl").readline())
        p, q = self.payload(), seen[0]
        self.assertNotIn("seed", q)
        self.assertEqual(q["model"], "anthropic/claude-sonnet-4.6")
        self.assertEqual({k: v for k, v in q.items() if k not in ("model", "provider")}, {k: v for k, v in p.items() if k not in ("model", "provider", "seed")})
        self.assertEqual(rec["first_message"], "q")
        self.assertNotIn("k", [rec.get("key")])

    def test_cap_stops_new_episodes_then_turns_and_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            c, st = rn.make_caller("claude", Path(d), send=lambda p, k: {"id": "x", "usage": {"cost": 1.2}})
            for _ in range(4):
                try:
                    c(self.payload(), "k")
                except RuntimeError:
                    break
            self.assertAlmostEqual(st["spent"], 4.8)
            c2, st2 = rn.make_caller("claude", Path(d), send=lambda p, k: {"id": "x", "usage": {"cost": 1.2}})
            self.assertAlmostEqual(st2["spent"], 4.8)
            for n in (1, 3):
                with self.assertRaises(RuntimeError) as e:
                    c2(self.payload(n), "k")
                self.assertIn("HTTP 402", str(e.exception))

    def test_caps_cannot_exceed_four_dollars(self):
        self.assertLessEqual(rn.TURN_STOP + rn.WORKERS["claude"] * (4096 * rn.PRICE[1] + 20000 * rn.PRICE[0]), rn.CAP_USD)


class Classes(unittest.TestCase):
    CASES = {("hooke", "power_fixed:1"): "exact", ("hooke", "linear"): "extended", ("hooke", "power"): "extended", ("hooke", "poly2"): "overfit", ("hooke", "poly3"): "overfit", ("hooke", "log"): "wrong", ("free_fall", "power_fixed:2"): "exact",
             ("free_fall", "power"): "extended", ("free_fall", "poly2"): "extended", ("free_fall", "poly3"): "overfit", ("free_fall", "linear"): "wrong", ("free_fall", "power_fixed:1.5"): "wrong", ("kepler", "power_fixed:1.5"): "exact", ("kepler", "poly2"): "wrong",
             ("kepler", "power"): "extended", ("decay", "exp"): "exact", ("decay", "exp_offset"): "extended", ("decay", "stretched"): "extended", ("decay", "stretched_fixed:0.5"): "wrong", ("decay", "power"): "wrong", ("decay", "poly2"): "wrong", ("decay", "poly3"): "overfit",
             ("inverse_square", "power_fixed:-2"): "exact", ("inverse_square", "power"): "extended", ("inverse_square", "power_fixed:-1"): "wrong", ("inverse_square", "shifted_power"): "extended", ("inverse_square", "powfixed_offset:-2"): "extended", ("inverse_square", "exp"): "wrong",
             ("free_fall", "powfixed_offset:2"): "extended", ("kepler", "spline"): "overfit", ("decay", ""): "unclear"}

    def test_classes(self):
        for (d, f), want in self.CASES.items():
            self.assertEqual(F.class_of(d, f), want, (d, f))

    def test_model_functions(self):
        for args, body, want in [("x,k", "k*x", "power_fixed:1"), ("x,a,b", "a+b*x", "linear"), ("t,g", "0.5*g*t**2", "power_fixed:2"), ("x,a,b,c", "a*x**2+b*x+c", "poly2"), ("x,a,b", "a*x**3+b*x**2", "poly3"), ("r,k", "k*np.sqrt(r**3)", "power_fixed:1.5"),
                                 ("t,n,r", "n*r**t", "exp"), ("t,n,k,c", "n*np.exp(-k*t)+c", "exp_offset"), ("t,n,k,b", "n*np.exp(-k*t**b)", "stretched"), ("x,a,b,c", "a*x**b+c", "power_offset"), ("x,a,b", "a/(b+x)", "hyperbolic"), ("x,a,b", "a*x/(b+x)", "other")]:
            self.assertEqual(F.form_of_expr(args.split(","), ast.parse(body, mode="eval").body), want, body)

    def test_only_arithmetic_is_evaluated(self):
        self.assertIsNone(F.form_of_expr(["x", "a"], ast.parse("__import__('os').system('true') * x", mode="eval").body))

    def test_forms_in_code(self):
        code = "import numpy as np\nx = np.array([100,200,300,400,500,600])\ny = np.array([1,2,3,4,5,7])\nk = np.mean(y / x)\nc = np.polyfit(x, y, 2)\np = np.polyfit(np.log(x), np.log(y), 1)\n"
        self.assertEqual(F.forms_in_code(code, [100, 200, 300, 400, 500, 600], [1, 2, 3, 4, 5, 7]), ({"power_fixed:1", "poly2", "power"}, []))


class Stats(unittest.TestCase):
    def test_mcnemar_direction(self):
        self.assertEqual(an.mcnemar([0, 0, 1, 1], [1, 1, 0, 1])[:2], (2, 1))

    def row(self, m, s, i, err, cls):
        return {"setting": s, "item_id": i, "base_id": i[:3], "noise": "5", "err": err, "within5": int(err <= .05), "within10": int(err <= .1), "class": cls}

    def test_known_harm_and_known_null(self):
        import numpy as np
        ids = [f"{k:03d}" for k in range(20)]
        harm = [self.row("m", "python_baseline", i, .02, "exact") for i in ids] + [self.row("m", "python_scaffold_b", i, .3, "overfit") for i in ids]
        null = [self.row("m", "python_baseline", i, .02, "exact") for i in ids] + [self.row("m", "python_scaffold_b", i, .02, "exact") for i in ids]
        for rows, want in ((harm, "harm: scaffold B rejects the true law more and predicts worse"), (null, "no detected difference")):
            p = an.paired(rows, "all", np.random.default_rng(1))
            for k, a in zip(an.TESTS, an.holm([p[k]["p"] for k in an.TESTS])):
                p[k]["p_holm"] = a
            self.assertEqual(an.reading(p), want)


if __name__ == "__main__":
    unittest.main()
