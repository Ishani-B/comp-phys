"""Tests for the confirmatory items, runner and scoring. No API calls.

    python3 -m unittest discover tests
"""

import csv
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import generate_confirmatory as gen  # noqa: E402
import run_confirmatory as rc  # noqa: E402


def fake_reply(payload, key):
    return {"model": payload["model"], "provider": "fake", "choices": [{"finish_reason": "stop", "message": {"content": "Answer: 1"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "cost": 0.001}}


class Items(unittest.TestCase):
    def test_reproducible_and_balanced(self):
        a, b = gen.build(), gen.build()
        self.assertEqual(a, b)
        self.assertEqual(len(a), 240)

    def test_call_count(self):
        items = gen.build()
        self.assertEqual(len(rc.make_tasks(items, ["gemma", "claude"])), 1000)
        ids = [rc.call_id(t) for t in rc.make_tasks(items, ["gemma", "claude"])]
        self.assertEqual(len(ids), len(set(ids)))

    def test_shuffle_mixes_conditions(self):
        first = rc.make_tasks(gen.build(), ["gemma", "claude"])[:40]
        self.assertGreater(len({(t["model"], t["framing"], t["item"]["law_distance"]) for t in first}), 6)


class Runner(unittest.TestCase):
    def setUp(self):
        self.items = [i for i in gen.build() if i["domain"] == "free_fall"][:3]
        self.tasks = rc.make_tasks(self.items, ["gemma", "claude"])
        self.dir = tempfile.mkdtemp()

    def test_runs_once_and_resumes(self):
        left, _ = rc.run(self.tasks[:5], self.dir, "k", caller=fake_reply)
        self.assertEqual(left, 0)
        calls = []
        def counting(p, k):
            calls.append(p)
            return fake_reply(p, k)
        left, _ = rc.run(self.tasks, self.dir, "k", caller=counting)
        self.assertEqual((left, len(calls)), (0, len(self.tasks) - 5))     # logged calls are never resent
        rows = list(csv.DictReader(open(os.path.join(self.dir, "run_log.csv"), encoding="utf-8")))
        self.assertEqual(len({r["call_id"] for r in rows}), len(self.tasks))

    def test_billing_error_stops_the_run(self):
        def broke(p, k):
            raise RuntimeError("HTTP 402: out of credit")
        left, state = rc.run(self.tasks, self.dir, "k", caller=broke)
        self.assertEqual(left, len(self.tasks))
        self.assertIn("402", state["fatal"])

    def test_claude_request_has_no_seed(self):
        t = next(x for x in self.tasks if x["model"] == "claude" and x["setting"] == "table")
        p = rc.table_payload(t)
        self.assertNotIn("seed", p)
        self.assertEqual((p["temperature"], p["provider"]["order"], p["provider"]["allow_fallbacks"]), (0.0, ["anthropic"], False))
        g = rc.table_payload(next(x for x in self.tasks if x["model"] == "gemma" and x["setting"] == "table"))
        self.assertEqual((g["seed"], g["provider"]["quantizations"]), (0, ["bf16"]))


if __name__ == "__main__":
    unittest.main()
