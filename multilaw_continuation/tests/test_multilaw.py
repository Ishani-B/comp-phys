import csv
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate_multilaw as g
import run_multilaw as rm

REPO = ROOT.parent


class Items(unittest.TestCase):
    def setUp(self):
        self.rows = list(csv.DictReader(open(ROOT / "data" / "multilaw_items.csv", encoding="utf-8")))

    def test_generator_is_deterministic(self):
        self.assertEqual([{k: str(v) for k, v in r.items()} for r in g.build()], self.rows)

    def test_bands_overlap_function(self):
        self.assertTrue(g.bands_overlap(100, 104))
        self.assertFalse(g.bands_overlap(100, 115))
        self.assertTrue(g.bands_overlap(100, 110))

    def test_prior_for_exact_textbook_data(self):
        self.assertAlmostEqual(g.prior_decay([500 * __import__("math").exp(-0.2 * t) for t in g.TABLE_X], 9), 500 * __import__("math").exp(-1.8), places=3)
        self.assertAlmostEqual(g.prior_inverse_square([5000 / t ** 2 for t in g.TABLE_X], 10), 50, places=6)

    def test_columns_match_confirmatory(self):
        ref = list(csv.DictReader(open(REPO / "data" / "confirmatory_items.csv", encoding="utf-8"))).__iter__().__next__()
        self.assertEqual(list(self.rows[0]), list(ref))


class Runner(unittest.TestCase):
    def test_log_columns_match_confirmatory(self):
        ref = csv.DictReader(open(REPO / "results" / "confirmatory" / "run_log.csv", encoding="utf-8")).fieldnames
        self.assertEqual(rm.COLUMNS, ref)

    def test_task_sets(self):
        self.assertEqual(len(rm.make_tasks(1)), 160)
        self.assertEqual(len(rm.make_tasks(2)), 128)

    def test_scaffold_matches_track2(self):
        s = (REPO / "track2_scaffold" / "scripts" / "run_scaffold.py").read_text()
        self.assertIn(rm.SCAFFOLD_B.strip(), s)
        self.assertEqual(rm.TOOL_INSTRUCTION, __import__("run_repl").TOOL_INSTRUCTION)

    def test_rows_load_in_the_confirmatory_scorer(self):
        sys.path.insert(0, str(REPO / "scripts"))
        import analyze_confirmatory as ac

        def fake(payload, key):
            return {"choices": [{"message": {"content": "Answer: 5"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 1, "completion_tokens": 2, "cost": 0.001}, "model": "m", "provider": "Crusoe"}

        with tempfile.TemporaryDirectory() as d:
            old, rm.WORKERS = rm.WORKERS, {"gemma": 2, "claude": 1}
            try:
                left = rm.run(rm.make_tasks(1)[:6], Path(d), "k", {"gemma": 2, "claude": 1}, caller=fake)
                tool = rm.run(rm.make_tasks(2)[:3], Path(d) / "t", "k", {"gemma": 1}, caller=fake)
            finally:
                rm.WORKERS = old
            rows = ac.load(Path(d) / "run_log.csv") + ac.load(Path(d) / "t" / "run_log.csv")
            self.assertEqual((left, tool), (0, 0))
            self.assertEqual(len(rows), 9)
            self.assertTrue(all(list(r)[:33] == list(csv.DictReader(open(REPO / "results" / "confirmatory" / "run_log.csv")).fieldnames) for r in rows))
            self.assertTrue(all(r["value"] == 5.0 for r in rows))
            combined = Path(d) / "combined.csv"
            with open(combined, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=rm.COLUMNS)
                w.writeheader()
                for p in (REPO / "results" / "confirmatory" / "run_log.csv", Path(d) / "run_log.csv"):
                    w.writerows(csv.DictReader(open(p, encoding="utf-8")))
            self.assertEqual(len(ac.load(combined)), 1006)


if __name__ == "__main__":
    unittest.main()
