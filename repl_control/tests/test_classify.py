import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from classify_code import classify, classify_episode

PRE = "import numpy as np\nfrom scipy.optimize import curve_fit\nfrom scipy.stats import linregress\nx=np.array([50,100.]);y=np.array([1,2.])\n"
CASES = [
    ("np.polyfit(x,y,1)", {"linear"}), ("np.polyfit(x,y,2)", {"poly"}), ("np.polyfit(np.log(x),np.log(y),1)", {"power"}),
    ("lx,ly=np.log(x),np.log(y)\nprint(np.polyfit(lx,ly,1))", {"power"}), ("np.polyfit(x,np.log(y),1)", {"other"}),
    ("linregress(x,y)", {"linear"}), ("linregress(np.log(x),np.log(y))", {"power"}),
    ("def f(x,a,b): return a*x**b\ncurve_fit(f,x,y)", {"power"}), ("def f(x,a,b): return a*x+b\ncurve_fit(f,x,y)", {"linear"}),
    ("curve_fit(lambda x,a,b: a*x**b,x,y)", {"power"}), ("curve_fit(lambda x,a,b: a*np.exp(b*x),x,y)", {"other"}),
    ("def q(x,a,b,c): return a*x**2+b*x+c\ncurve_fit(q,x,y)", {"poly"}), ("f=lambda x,a,b: a*np.power(x,b)\ncurve_fit(f,x,y)", {"power"}),
    ("f=lambda x,a,b: a*np.sqrt(x)+b\ncurve_fit(f,x,y)", {"power"}), ("np.linalg.lstsq(np.c_[x,np.ones(2)],y,rcond=None)", {"linear"}),
    ("print(np.log(2)/np.log(3))", {"power"}), ("print(3*500**0.6)", {"power"}), ("slope=(y[1]-y[0])/(x[1]-x[0])\nprint(slope*500)", {"linear"}),
    ("print(np.diff(y))", set()), ("from scipy.interpolate import interp1d\ninterp1d(x,y)", {"interp"}),
    ("np.polyfit(x,y,1);np.polyfit(np.log(x),np.log(y),1)", {"linear", "power"}),
]


class Families(unittest.TestCase):
    def test_cases(self):
        for code, want in CASES:
            with self.subTest(code=code):
                self.assertEqual(classify(PRE + code)["families"], want)

    def test_error_flags(self):
        r = classify(PRE + "res=y-np.polyval(np.polyfit(x,y,1),x)\nprint('residuals',res)")
        self.assertTrue(r["error_computed"] and r["error_printed"])
        r = classify(PRE + "print(np.polyfit(x,y,1))")
        self.assertFalse(r["error_computed"] or r["error_printed"])
        r = classify(PRE + "r_squared=1\nprint(y)")
        self.assertTrue(r["error_computed"] and not r["error_printed"])

    def test_episode_labels(self):
        self.assertEqual(classify_episode([])["label"], "no_python")
        self.assertEqual(classify_episode([PRE + "print(np.diff(y))"])["label"], "python_no_model")
        self.assertEqual(classify_episode([PRE + "np.polyfit(x,y,1)"])["label"], "linear_only")
        self.assertEqual(classify_episode([PRE + "curve_fit(lambda x,a,b:a*x**b,x,y)"])["label"], "nonlinear_only")
        self.assertEqual(classify_episode([PRE + "np.polyfit(x,y,1)", PRE + "curve_fit(lambda x,a,b:a*x**b,x,y)"])["label"], "compared_multiple")

    def test_syntax_error_is_flagged(self):
        self.assertEqual(classify_episode(["def ("])["unparsed_snippets"], 1)


if __name__ == "__main__":
    unittest.main()
