import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_thinking as an
import run_thinking as rt


def reply(content=None, reasoning="thinking...", code=None, finish=None, field="reasoning"):
    m = {"role": "assistant", "content": content}
    if reasoning:
        m[field] = reasoning
    if code:
        m["tool_calls"] = [{"id": "c1", "type": "function", "function": {"name": "run_python", "arguments": json.dumps({"code": code})}}]
    return {"id": "r", "model": rt.MODEL_ID, "provider": "Crusoe", "choices": [{"message": m, "finish_reason": finish or ("tool_calls" if code else "stop")}], "usage": {"prompt_tokens": 10, "completion_tokens": 20, "completion_tokens_details": {"reasoning_tokens": 7}}}


class Fake:
    def __init__(self, *replies):
        self.replies, self.bodies = list(replies), []

    def __call__(self, body, key):
        self.bodies.append(body)
        return self.replies.pop(0)


def item():
    return next(it for it in map(json.loads, open(rt.PAIRS_PATH, encoding="utf-8")) if it["split"] == "test" and it["law_type"] == "slight")


class Requests(unittest.TestCase):
    def run_py(self, *replies):
        with tempfile.TemporaryDirectory() as d:
            f = Fake(*replies)
            ep = rt.run_episode(item(), "python_physics_baseline_thinking", "SECRETKEY", Path(d), f)
            logged = (Path(d) / "requests.jsonl").read_text()
        return ep, f.bodies, logged

    def test_request_differs_from_the_baseline_only_in_thinking_and_token_limit(self):
        ep, bodies, logged = self.run_py(reply(code="print(1)"), reply("Answer: 5"))
        for b in bodies:
            self.assertEqual(b["reasoning"], {"enabled": True})
            self.assertEqual((b["temperature"], b["seed"], b["max_tokens"], b["model"]), (0.0, 0, 16384, rt.run_repl.MODEL_ID))
            self.assertEqual(b["provider"], {"order": [rt.run_repl.PROVIDER], "allow_fallbacks": False, "require_parameters": True})
            self.assertEqual((b["tools"], b["tool_choice"]), ([rt.run_repl.TOOL], "auto"))
        self.assertNotIn("SECRETKEY", logged + json.dumps(ep))

    def test_thoughts_are_kept_between_tool_calls_under_the_same_field(self):
        for field in ("reasoning", "reasoning_content"):
            _, bodies, _ = self.run_py(reply(code="print(1)", reasoning="first thought", field=field), reply(code="print(2)", reasoning="second thought", field=field), reply("Answer: 5"))
            a = [m for m in bodies[2]["messages"] if m["role"] == "assistant"]
            self.assertEqual([m[field] for m in a], ["first thought", "second thought"])

    def test_reasoning_details_are_passed_back_and_the_cap_stops_calls(self):
        r = reply(code="print(1)")
        r["choices"][0]["message"]["reasoning_details"] = [{"type": "reasoning.text", "text": "x"}]
        _, bodies, _ = self.run_py(r, reply("Answer: 5"))
        self.assertEqual([m["reasoning_details"] for m in bodies[1]["messages"] if m["role"] == "assistant"], [[{"type": "reasoning.text", "text": "x"}]])
        r = reply("Answer: 5")
        r["usage"]["cost"] = 1.0
        with tempfile.TemporaryDirectory() as d:
            rt.run_episode(item(), "no_tool_physics_thinking", "k", Path(d), Fake(r))
            with self.assertRaises(RuntimeError):
                rt.run_episode(item(), "no_tool_physics_thinking", "k", Path(d), Fake(reply("Answer: 5")))

    def test_episode_saves_traces_scripts_output_and_final(self):
        ep, _, _ = self.run_py(reply(code="print(6*7)", reasoning="try a line"), reply("Done.\nAnswer: 5", reasoning="ok"))
        self.assertEqual([t["text"] for t in ep["traces"]], ["try a line", "ok"])
        self.assertEqual((ep["snippets"][0]["result"]["stdout"].strip(), ep["n_tool_calls"], ep["reasoning_tokens"]), ("42", 1, 14))

    def test_inline_trace_is_split_from_the_reply(self):
        ep, _, _ = self.run_py(reply("<|channel>thought\nmaybe Answer: 9<channel|>Answer: 5", reasoning=None))
        self.assertEqual((ep["final"], ep["traces"][0]["field"]), ("Answer: 5", "inline <|channel>thought"))

    def test_prompts_are_the_baselines_prompts(self):
        off = {e["item_id"]: e["messages"][0]["content"] for e in an.load(REPO / "repl_control/results/episodes.jsonl") if e["wording"] == "physics"}
        nt = {e["item_id"]: e["prompt"] for e in an.load(REPO / "repl_control/results/no_tool_crusoe/episodes.jsonl") if e["wording"] == "physics"}
        t = rt.tasks()
        self.assertEqual(len(t), 64)
        for it, c in t:
            self.assertEqual(rt.prompt_for(it, c), off[it["item_id"]] if c.startswith("python") else nt[it["item_id"]])


class Smoke(unittest.TestCase):
    def verdict(self, *replies):
        with tempfile.TemporaryDirectory() as d:
            return rt.smoke("k", Fake(*replies), Path(d))

    def test_pass(self):
        self.assertTrue(self.verdict(reply("Answer: 5"), reply(code="print(1)"), reply("Answer: 5"))["pass"])

    def test_ignored_parameter_fails(self):
        v = self.verdict(reply("Answer: 5", reasoning=None), reply(code="print(1)", reasoning=None), reply("Answer: 5", reasoning=None))
        self.assertFalse(v["pass"])
        self.assertIn("ignored or unsupported", v["reasons"][0])

    def test_truncation_missing_answer_and_unused_tool_fail(self):
        self.assertFalse(self.verdict(reply("", finish="length"), reply(code="print(1)"), reply("Answer: 5"))["pass"])
        self.assertFalse(self.verdict(reply("Answer: 5"), reply("no number"))["pass"])
        self.assertFalse(self.verdict(reply("Answer: 5"), reply("Answer: 5"))["pass"])

    def test_refused_parameter_stops_at_once(self):
        def refuse(body, key):
            raise RuntimeError("HTTP 400: parameter 'chat_template_kwargs' is not allowed")
        with tempfile.TemporaryDirectory() as d:
            v = rt.smoke("k", refuse, Path(d))
        self.assertFalse(v["pass"])
        self.assertIn("HTTP 400", v["reasons"][0])

    def test_full_run_needs_a_registered_plan_and_a_passing_smoke_test(self):
        old = rt.ROOT
        try:
            with tempfile.TemporaryDirectory() as d:
                rt.ROOT = Path(d)
                self.assertIn("not registered", rt.registered())
        finally:
            rt.ROOT = old

    def test_wrong_provider_fails(self):
        r = reply("Answer: 5")
        r["provider"] = "Other"
        self.assertFalse(self.verdict(r, reply(code="print(1)"), reply("Answer: 5"))["pass"])


class Scoring(unittest.TestCase):
    def test_baselines_are_the_published_counts(self):
        b = an.baselines(an.items_())
        s, p = an.counts(b[an.OFF_NT]), an.counts(b[an.OFF_PY])
        self.assertEqual((s["followed"], s["line"], s["neither"], s["n"]), (13, 6, 5, 24))
        self.assertEqual((p["followed"], p["line"], p["neither"], p["n"]), (7, 16, 1, 24))
        self.assertEqual([an.counts(b[c], "real")["followed"] for c in (an.OFF_NT, an.OFF_PY)], [8, 8])

    def test_reading_cutoffs(self):
        for k, want in ((0, "eliminates"), (3, "eliminates"), (4, "reduces"), (8, "reduces"), (9, "does not")):
            self.assertTrue(an.reading({"line": k}, {"followed": 8}).startswith(want))
        self.assertIn("costly", an.reading({"line": 0}, {"followed": 6}))


if __name__ == "__main__":
    unittest.main()
