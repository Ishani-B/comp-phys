import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from sandbox import MAX_OUTPUT_CHARS, TIMEOUT_S, run_python

REPO = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", ".."))


class Sandbox(unittest.TestCase):
    def ok(self, code):
        r = run_python(code)
        self.assertEqual((r["exit_code"], r["timed_out"]), (0, False), r["stderr"])
        return r["stdout"]

    def blocked(self, code):
        r = run_python(code)
        self.assertNotIn("LEAK", r["stdout"], r["stdout"])
        self.assertNotEqual(r["exit_code"], 0, "expected failure, got: " + r["stdout"])

    def test_numpy_scipy_work(self):
        self.assertEqual(self.ok("import numpy as np, scipy.optimize as o\nf=lambda x,a,b:a*x**b\nx=np.arange(1,7.)\np,_=o.curve_fit(f,x,2*x**.6)\nprint(round(float(p[1]),3))").strip(), "0.6")

    def test_stderr_returned(self):
        r = run_python("raise ValueError('boom')")
        self.assertIn("boom", r["stderr"])
        self.assertNotEqual(r["exit_code"], 0)

    def test_timeout(self):
        t = time.time()
        r = run_python("while True: pass")
        self.assertTrue(r["timed_out"])
        self.assertLess(time.time() - t, TIMEOUT_S + 4)

    def test_child_processes_die_on_timeout(self):
        r = run_python("import os,time\npid=os.fork()\nwhile True: time.sleep(.1)")
        self.assertTrue(r["timed_out"])

    def test_output_is_capped(self):
        self.assertLess(len(run_python("print('a'*100000)")["stdout"]), MAX_OUTPUT_CHARS + 100)

    def test_network_blocked(self):
        self.blocked("import socket\nsocket.create_connection(('1.1.1.1',443),3)\nprint('LEAK')")

    def test_secrets_blocked(self):
        self.blocked(f"print('LEAK'+open({os.path.join(REPO, '.env')!r}).read()[:3])")
        self.blocked(f"print('LEAK'+open({os.path.expanduser('~/.ssh/id_ed25519')!r}).read()[:3])")
        self.blocked(f"import os\nprint('LEAK',os.listdir({REPO!r}))")

    def test_environment_is_scrubbed(self):
        os.environ["OPENROUTER_API_KEY"] = "secret-test-value"
        try:
            out = self.ok("import os\nprint(sorted(os.environ))\nprint('secret-test-value' in str(os.environ))")
        finally:
            del os.environ["OPENROUTER_API_KEY"]
        self.assertIn("False", out)

    def test_writes_outside_blocked(self):
        target = os.path.join(REPO, "repl_control", "results", "should_not_exist.txt")
        self.blocked(f"open({target!r},'w').write('x')\nprint('LEAK')")
        self.assertFalse(os.path.exists(target))

    def test_cannot_run_other_programs(self):
        self.blocked("import subprocess\nprint('LEAK', subprocess.check_output(['/bin/ls','/Users']))")

    def test_paths_are_scrubbed(self):
        r = run_python("import numpy as np\nnp.linalg.inv(np.zeros((2,3)))")
        self.assertIn("LinAlgError", r["stderr"])
        self.assertNotIn("/Users/", r["stderr"])
        r = run_python("import os\nprint(os.getcwd(), os.path.expanduser('~'))")
        self.assertNotIn("/Users/", r["stdout"])
        self.assertNotIn(os.path.basename(os.path.realpath(os.path.expanduser("~"))), r["stdout"])

    def test_each_call_is_fresh(self):
        self.ok("x=1")
        self.blocked("print('LEAK', x)")


if __name__ == "__main__":
    unittest.main()
