import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import run_scaffold as rs

FORBIDDEN = re.compile(r"power|non-?linear|curv|linear|hooke|spring|weight|gram|stretch|force|elastic|physic|quadratic|polynomial|exponent|law", re.I)


class Prompts(unittest.TestCase):
    def setUp(self):
        items = [json.loads(l) for l in open(rs.PAIRS_PATH, encoding="utf-8")]
        self.test = [i for i in items if i["split"] == "test" and i["law_type"] in ("slight", "real")]

    def test_item_set(self):
        self.assertEqual((len(self.test), sum(i["law_type"] == "slight" for i in self.test), sum(i["law_type"] == "real" for i in self.test)), (32, 24, 8))
        self.assertEqual(len(rs.tasks_from(rs.PAIRS_PATH, False)), 64)

    def test_scaffolds_are_one_sentence_and_domain_neutral(self):
        for tag, text in rs.SCAFFOLDS.items():
            self.assertFalse(FORBIDDEN.search(text), (tag, FORBIDDEN.search(text)))
            self.assertEqual(text.strip().count("."), 1, tag)

    def test_prompt_is_baseline_plus_scaffold(self):
        for it in self.test:
            base = rs.BASE_PROMPT(it, "physics")
            for tag in rs.SCAFFOLDS:
                self.assertEqual(rs.build_prompt(it, tag), base + rs.SCAFFOLDS[tag])

    def test_run_episode_uses_scaffolded_prompt(self):
        seen = []

        def fake(payload, key):
            seen.append(payload["messages"][0]["content"])
            return {"choices": [{"message": {"content": "Answer: 1"}, "finish_reason": "stop"}], "usage": {}, "model": "m", "provider": "Crusoe"}

        for tag in rs.SCAFFOLDS:
            ep = rs.run_repl.run_episode(self.test[0], tag, "k", fake)
            self.assertTrue(seen[-1].endswith(rs.SCAFFOLDS[tag]))
            self.assertEqual(ep["final"], "Answer: 1")


if __name__ == "__main__":
    unittest.main()
