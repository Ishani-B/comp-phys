"""Gemma must reach only the rented server, and the OpenRouter key must never be sent there."""

import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import run_openrouter as ro  # noqa: E402
import vast_gemma as vg  # noqa: E402

PAYLOAD = {"model": "google/gemma-4-31b-it", "messages": [{"role": "user", "content": "hi"}], "temperature": 0.0, "seed": 0,
           "max_tokens": 8192, "reasoning": {"enabled": False}, "usage": {"include": True},
           "provider": {"order": ["vast-self-hosted"], "allow_fallbacks": False}}


class Route(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.pop("GEMMA_BASE_URL", None)

    def tearDown(self):
        os.environ.pop("GEMMA_BASE_URL", None)
        if self.old:
            os.environ["GEMMA_BASE_URL"] = self.old

    def test_default_is_openrouter(self):
        url, auth, sent, local = ro.route(PAYLOAD, "secret")
        self.assertEqual((url, auth, local), (ro.URL, "secret", False))
        self.assertIs(sent, PAYLOAD)

    def test_gemma_goes_to_rented_server_without_the_key(self):
        os.environ["GEMMA_BASE_URL"] = "http://127.0.0.1:8010/v1/"
        url, auth, sent, local = ro.route(PAYLOAD, "secret")
        self.assertEqual(url, "http://127.0.0.1:8010/v1/chat/completions")
        self.assertTrue(local)
        self.assertNotIn("secret", json.dumps(sent) + auth)
        for gone in ("provider", "reasoning", "usage"):
            self.assertNotIn(gone, sent)
        self.assertEqual(sent["chat_template_kwargs"], {"enable_thinking": False})
        for kept in ("temperature", "seed", "max_tokens", "messages"):
            self.assertEqual(sent[kept], PAYLOAD[kept])

    def test_claude_is_never_rerouted(self):
        os.environ["GEMMA_BASE_URL"] = "http://127.0.0.1:8010/v1"
        url, auth, _, local = ro.route({**PAYLOAD, "model": "anthropic/claude-sonnet-4.6"}, "secret")
        self.assertEqual((url, auth, local), (ro.URL, "secret", False))

    def test_call_against_a_fake_server(self):
        seen = {}

        class Fake(BaseHTTPRequestHandler):
            def do_POST(self):
                seen["auth"] = self.headers.get("Authorization")
                seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                out = json.dumps({"model": "google/gemma-4-31B-it", "choices": [{"message": {"content": "Answer: 1"}, "finish_reason": "stop"}],
                                  "usage": {"prompt_tokens": 1, "completion_tokens": 2}}).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

            def log_message(self, *a):
                pass
        srv = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        os.environ["GEMMA_BASE_URL"] = f"http://127.0.0.1:{srv.server_port}/v1"
        data = ro.call(PAYLOAD, "secret")
        srv.shutdown()
        self.assertEqual(data["provider"], ro.SELF_HOSTED)
        self.assertEqual(seen["auth"], "Bearer none")
        self.assertNotIn("provider", seen["body"])


class Clean(unittest.TestCase):
    def test_removes_only_the_empty_thought_marker(self):
        d = {"choices": [{"message": {"content": "<|channel>thought\n<channel|>Answer: 3"}}]}
        self.assertEqual(ro.clean_self_hosted(d)["choices"][0]["message"]["content"], "Answer: 3")
        real = "<|channel>thought\nreal reasoning<channel|>Answer: 3"
        d = {"choices": [{"message": {"content": real}}]}
        self.assertEqual(ro.clean_self_hosted(d)["choices"][0]["message"]["content"], real)


class Vast(unittest.TestCase):
    def test_server_is_private_and_pinned(self):
        s = vg.onstart_script()
        for must in ("--host 127.0.0.1", "--dtype bfloat16", vg.REVISION, "--tool-call-parser gemma4", "--seed 0"):
            self.assertIn(must, s)
        self.assertNotIn("VAST_API_KEY", s)
        self.assertNotIn("OPENROUTER", s)

    def test_estimate(self):
        o = {"dph_base": 1.0, "storage_cost": 0.1, "inet_down_cost": 0.01}
        self.assertAlmostEqual(vg.estimate(o, 2), 2 * (1 + 0.1 * vg.DISK_GB / 730) + vg.DOWNLOAD_GB * 0.01)


if __name__ == "__main__":
    unittest.main()
