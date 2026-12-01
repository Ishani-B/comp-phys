"""Functional forms: which ones a script fit, which class a form belongs to for each law, and local refits.

Class of a form for a law (registered in PLAN.md):
  exact     the law's textbook form with only its constants fitted
  extended  the textbook form with extra free parameters (free exponent, offset or intercept, stretch, t^2 plus lower terms on gravity)
  overfit   polynomial of degree 3 or more, a spline or interpolation, or degree 2 on springs
  wrong     any other form
Code is read from its syntax tree. A model function is identified by evaluating its return expression with a whitelisted
evaluator (arithmetic and a few numpy functions, no names beyond its arguments), never by running the model's code.
"""

import ast
import math
import warnings

import numpy as np
from scipy.optimize import curve_fit

warnings.filterwarnings("ignore")
TEXTBOOK_P = {"hooke": 1.0, "free_fall": 2.0, "kepler": 1.5, "inverse_square": -2.0}
CLASSES = ["exact", "extended", "overfit", "wrong", "unclear"]


def pf(p):
    return f"power_fixed:{float(p):g}"


def class_of(domain, form):
    if form in ("", "none", "unclear", None):
        return "unclear"
    if form.startswith("spline") or form == "interp":
        return "overfit"
    if form.startswith("poly") and int(form[4:]) >= 3:
        return "overfit"
    if domain == "decay":
        return "exact" if form == "exp" else "extended" if form in ("exp_offset", "stretched") else "wrong"
    p = TEXTBOOK_P[domain]
    if form == pf(p):
        return "exact"
    if domain == "hooke" and form == "poly2":
        return "overfit"
    if form in ("power", "power_offset", f"powfixed_offset:{p:g}") or (domain == "inverse_square" and form == "shifted_power"):
        return "extended"
    if domain == "hooke" and form == "linear":
        return "extended"
    if domain == "free_fall" and form == "poly2":
        return "extended"
    return "wrong"


# ---------- reading code ----------
FUNCS = {"exp": np.exp, "log": np.log, "log10": np.log10, "log2": np.log2, "sqrt": np.sqrt, "power": np.power, "square": np.square, "multiply": np.multiply, "pow": np.power, "float": lambda v: v, "abs": lambda v: v}


def ev(node, env):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.BinOp):
        a, b = ev(node.left, env), ev(node.right, env)
        return {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Div: lambda: a / b, ast.Pow: lambda: a ** b}[type(node.op)]()
    if isinstance(node, ast.UnaryOp):
        v = ev(node.operand, env)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.Call):
        name = node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id
        return FUNCS[name](*[ev(a, env) for a in node.args])
    raise ValueError(type(node).__name__)


X = np.linspace(1.0, 6.0, 60)


def is_linear(u, v, tol=1e-6):
    A = np.vstack([u, np.ones_like(u)]).T
    c, *_ = np.linalg.lstsq(A, v, rcond=None)
    return np.max(np.abs(A @ c - v)) <= tol * max(1e-12, np.ptp(v), np.max(np.abs(v)) * 1e-3), c


def one_form(f):
    """f: callable on a complex array. Returns (form family, exponent or None)."""
    y = np.real(f(X.astype(complex)))
    if not np.all(np.isfinite(y)):
        raise ValueError("not finite")
    h = 1e-20
    g = np.imag(f(X + 1j * h)) / h
    if np.ptp(y) <= 1e-12 * np.max(np.abs(y)):
        return "const", None
    if np.all(y > 0) or np.all(y < 0):
        ok, c = is_linear(np.log(X), np.log(np.abs(y)))
        if ok:
            return "power", float(c[0])
        if is_linear(X, np.log(np.abs(y)))[0]:
            return "exp", None
    for d in range(1, 6):
        c = np.polynomial.polynomial.polyfit(X, y, d)
        if np.max(np.abs(np.polynomial.polynomial.polyval(X, c) - y)) <= 1e-11 * np.max(np.abs(y)):
            big = [i for i, v in enumerate(c) if abs(v) > 1e-7 * np.max(np.abs(c))]
            if len(big) == 2 and big == [0, 2]:
                return "powoff", 2.0
            return f"poly{d}" if d > 1 else "linear", None
    if is_linear(np.log(X), y)[0]:
        return "log", None
    if np.all(g > 0) or np.all(g < 0):
        if is_linear(X, np.log(np.abs(g)))[0]:
            return "exp_offset", None
        ok, c = is_linear(np.log(X), np.log(np.abs(g)))
        if ok:
            return "powoff", float(c[0] + 1)
        if is_linear(X, 1 / y)[0]:
            return "hyperbolic", None
        if is_linear(X, y / g)[0]:
            return "shifted_power", None
        hh = g / y
        if np.all(hh > 0) or np.all(hh < 0):
            ok, c = is_linear(np.log(X), np.log(np.abs(hh)))
            if ok:
                return "stretched", float(c[0] + 1)
    if np.all(y > 0):
        for d in (2, 3):
            c = np.polynomial.polynomial.polyfit(np.log(X), np.log(y), d)
            if np.max(np.abs(np.polynomial.polynomial.polyval(np.log(X), c) - np.log(y))) < 1e-8:
                return "log_quadratic", None
    return "other", None


DRAWS = [(0.83, 0.37, 0.29, 0.53, 0.61, 0.47), (1.21, 0.71, 0.43, 0.39, 0.33, 0.27), (0.57, 1.73, 0.37, 0.41, 0.23, 0.59)]


def form_of_expr(args, expr, nx=0, env0=None):
    """Form of a model function with the given argument names (first is x) and return expression."""
    got = []
    for signs in (1, -1):
        for draw in DRAWS:
            env = dict(env0 or {})
            env.update({a: signs * v if k == 1 else v for k, (a, v) in enumerate(zip(args[1:], draw))})
            try:
                got.append(one_form(lambda x: ev(expr, {**env, args[0]: x})))
            except (ValueError, KeyError, ZeroDivisionError, TypeError, AttributeError, OverflowError):
                continue
        if len(got) >= 2:
            break
    if not got:
        return None
    fams = {k for k, _ in got}
    if fams == {"power"}:
        ps = {round(p, 6) for _, p in got}
        return pf(ps.pop()) if len(ps) == 1 else "power"
    if fams == {"powoff"}:
        ps = {round(p, 6) for _, p in got}
        return f"powfixed_offset:{ps.pop():g}" if len(ps) == 1 else "power_offset"
    if fams == {"stretched"}:
        ps = {round(p, 6) for _, p in got}
        return f"stretched_fixed:{ps.pop():g}" if len(ps) == 1 else "stretched"
    if len(fams) == 1:
        return fams.pop()
    for k in ("stretched", "shifted_power", "power_offset"):
        if k in fams:
            return k
    return "other"


def lit(node):
    """A list of numbers, possibly inside np.array(...), or None."""
    if isinstance(node, ast.Call) and node.args and (getattr(node.func, "attr", "") in ("array", "asarray")):
        node = node.args[0]
    if isinstance(node, (ast.List, ast.Tuple)):
        try:
            v = ast.literal_eval(node)
        except ValueError:
            return None
        return [float(t) for t in v] if v and all(isinstance(t, (int, float)) for t in v) else None
    return None


def fname(n):
    return getattr(n.func, "attr", None) or getattr(n.func, "id", None)


def ratio_form(node, xs, ys):
    """y / x**p, y / x, y * x**p as a per-point constant: returns the implied power, or None."""
    if not isinstance(node, ast.BinOp):
        return None

    def power(n):
        if isinstance(n, ast.Name) and n.id in xs:
            return 1.0
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow) and isinstance(n.left, ast.Name) and n.left.id in xs:
            try:
                return float(ev(n.right, {}))
            except (ValueError, KeyError):
                return None
        if isinstance(n, ast.Call) and fname(n) == "square" and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id in xs:
            return 2.0
        if isinstance(n, ast.Call) and fname(n) == "power" and len(n.args) == 2 and isinstance(n.args[0], ast.Name) and n.args[0].id in xs:
            try:
                return float(ev(n.args[1], {}))
            except (ValueError, KeyError):
                return None
        return None

    def has_y(n):
        return any(isinstance(m, ast.Name) and m.id in ys for m in ast.walk(n)) and not any(isinstance(m, ast.Name) and m.id in xs for m in ast.walk(n))
    if isinstance(node.op, ast.Div) and has_y(node.left):
        return power(node.right)
    if isinstance(node.op, ast.Mult):
        for a, b in ((node.left, node.right), (node.right, node.left)):
            if has_y(a) and power(b) is not None:
                return -power(b)
    return None


def forms_in_code(code, x_table, y_table):
    """(set of forms, list of things that could not be read)."""
    unknown, out = [], set()
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return out, ["syntax error"]
    xs, ys, logx, logy, defs, consts = set(), set(), set(), set(), {}, {}
    near = lambda v, t: v is not None and len(v) == len(t) and max(abs(a - b) for a, b in zip(v, t)) < 1e-9
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            v, name = lit(n.value), n.targets[0].id
            if near(v, x_table) or near(v, [t / x_table[0] for t in x_table]):
                xs.add(name)
            if near(v, y_table):
                ys.add(name)
            if isinstance(n.value, ast.Constant) and isinstance(n.value.value, (int, float)):
                consts[name] = n.value.value
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Tuple) and isinstance(n.value, ast.Tuple):
            for t, vv in zip(n.targets[0].elts, n.value.elts):
                v = lit(vv)
                if isinstance(t, ast.Name) and near(v, x_table):
                    xs.add(t.id)
                if isinstance(t, ast.Name) and near(v, y_table):
                    ys.add(t.id)
    for _ in range(2):
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                tgt = n.targets[0].id
                if isinstance(n.value, ast.Call) and fname(n.value) in ("log", "log10", "log2") and n.value.args and isinstance(n.value.args[0], ast.Name):
                    (logx if n.value.args[0].id in xs else logy if n.value.args[0].id in ys else set()).add(tgt)
                if isinstance(n.value, ast.BinOp) and isinstance(n.value.op, ast.Div) and isinstance(n.value.left, ast.Name) and n.value.left.id in xs and isinstance(n.value.right, ast.Constant):
                    xs.add(tgt)
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef):
            rets = [r.value for r in ast.walk(n) if isinstance(r, ast.Return) and r.value is not None]
            if len(n.args.args) >= 2 and len(rets) == 1:
                defs[n.name] = ([a.arg for a in n.args.args], rets[0])
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Lambda) and isinstance(n.targets[0], ast.Name):
            defs[n.targets[0].id] = ([a.arg for a in n.value.args.args], n.value.body)
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                for lam in ast.walk(v):
                    if isinstance(lam, ast.Lambda) and len(lam.args.args) >= 2:
                        defs[f"dict:{id(lam)}"] = ([a.arg for a in lam.args.args], lam.body)
    called = set()

    def kind(node):
        """'x', 'y', 'logx', 'logy', or a transform like 'x^2' for a fit argument."""
        if isinstance(node, ast.Name):
            return "x" if node.id in xs else "y" if node.id in ys else "logx" if node.id in logx else "logy" if node.id in logy else "?"
        if isinstance(node, ast.Call) and fname(node) in ("log", "log10", "log2") and node.args:
            k = kind(node.args[0])
            return "log" + k if k in ("x", "y") else "?"
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow) and kind(node.left) == "x":
            try:
                return f"x^{float(ev(node.right, {})):g}"
            except (ValueError, KeyError):
                return "?"
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and isinstance(node.left, ast.Constant):
            k = kind(node.right)
            return "x^-1" if k == "x" else f"x^-{k[2:]}" if k.startswith("x^") else "?"
        if isinstance(node, ast.Call) and fname(node) == "sqrt" and node.args:
            return "x^0.5" if kind(node.args[0]) == "x" else "sqrty" if kind(node.args[0]) == "y" else "?"
        return "?"

    def line_fit(kx, ky, deg=1):
        if (kx, ky) == ("x", "y"):
            return "linear" if deg == 1 else f"poly{deg}"
        if deg == 1 and (kx, ky) == ("logx", "logy"):
            return "power"
        if deg == 1 and (kx, ky) == ("x", "logy"):
            return "exp"
        if deg == 1 and (kx, ky) == ("logx", "y"):
            return "log"
        if deg == 1 and kx.startswith("x^") and ky == "y":
            return f"powfixed_offset:{float(kx[2:]):g}"
        return None
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp):
            p = ratio_form(n, xs, ys)
            if p is not None:
                out.add(pf(p))
        if not isinstance(n, ast.Call):
            continue
        nm = fname(n)
        if nm in ("curve_fit", "least_squares", "leastsq"):
            f = n.args[0] if n.args else next((k.value for k in n.keywords if k.arg == "f"), None)
            spec = ([a.arg for a in f.args.args], f.body) if isinstance(f, ast.Lambda) else defs.get(f.id) if isinstance(f, ast.Name) else None
            if spec is None or nm != "curve_fit":
                called.add("?" if spec is None else "done")
                if isinstance(f, ast.Name) and f.id not in defs and nm == "curve_fit":   # a loop variable over a dict or list of functions
                    for k, s in defs.items():
                        form = form_of_expr(*s, env0=consts)
                        out.add(form) if form and form != "const" else unknown.append(f"{nm}({k})")
                elif nm != "curve_fit":
                    unknown.append(nm)
                continue
            form = form_of_expr(*spec, env0=consts)
            out.add(form) if form and form != "const" else unknown.append(ast.unparse(spec[1])[:120])
        elif nm == "polyfit":
            deg = n.args[2] if len(n.args) > 2 else next((k.value for k in n.keywords if k.arg == "deg"), None)
            degs = [deg.value] if isinstance(deg, ast.Constant) else []
            if not degs:
                for m in ast.walk(tree):
                    if isinstance(m, (ast.For, ast.comprehension)) and isinstance(deg, ast.Name) and isinstance(m.target, ast.Name) and m.target.id == deg.id:
                        if isinstance(m.iter, ast.Call) and fname(m.iter) == "range":
                            degs = list(range(*[a.value for a in m.iter.args if isinstance(a, ast.Constant)]))
                        elif lit(m.iter):
                            degs = [int(v) for v in lit(m.iter)]
            forms = [line_fit(kind(n.args[0]), kind(n.args[1]), d) for d in degs if d > 0]
            for d, fo in zip([d for d in degs if d > 0], forms):
                out.add(fo) if fo else unknown.append("polyfit " + ast.unparse(n)[:80])
            if not degs:
                unknown.append("polyfit " + ast.unparse(n)[:80])
        elif nm in ("linregress", "fit") and len(n.args) >= 2:
            deg = n.args[2].value if nm == "fit" and len(n.args) > 2 and isinstance(n.args[2], ast.Constant) else 1
            fo = line_fit(kind(n.args[0]), kind(n.args[1]), deg)
            out.add(fo) if fo else unknown.append(nm + " " + ast.unparse(n)[:80])
        elif nm in ("lstsq", "minimize", "minimize_scalar", "differential_evolution", "fmin", "solve", "fsolve"):
            unknown.append(nm + " " + ast.unparse(n)[:100])
        elif nm in ("interp1d", "CubicSpline", "UnivariateSpline", "InterpolatedUnivariateSpline", "PchipInterpolator", "splrep", "lagrange", "BSpline", "make_interp_spline", "Akima1DInterpolator"):
            out.add("spline")
    # constants fitted in closed form: sum(x*y)/sum(x*x) and the like, read as a fixed power
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and all(isinstance(s, ast.Call) and fname(s) in ("sum", "dot") for s in (n.left, n.right)):
            u = ast.unparse(n.right)
            names = {m.id for m in ast.walk(n.left) if isinstance(m, ast.Name)} | {m.id for m in ast.walk(n.right) if isinstance(m, ast.Name)}
            if names & xs and names & ys:
                e = [m for m in ast.walk(n.right) if isinstance(m, ast.BinOp) and isinstance(m.op, ast.Pow)]
                try:
                    out.add(pf(float(ev(e[0].right, {})) / 2) if e else pf(1))
                except (ValueError, KeyError):
                    unknown.append("sum ratio " + u[:60])
            elif names & xs or names & ys:
                unknown.append("sum ratio " + ast.unparse(n)[:80])
    # a formula evaluated without any fit call, e.g. d = 0.5 * g * t**2 with g from the ratios, is covered by ratio_form
    return out, unknown


# ---------- local refits ----------
MODELS = {
    "linear": (lambda x, a, b: a + b * x, [(0, 1)]), "poly2": (lambda x, a, b, c: a + b * x + c * x * x, [(0, 1, 0)]), "poly3": (lambda x, a, b, c, d: a + b * x + c * x * x + d * x ** 3, [(0, 1, 0, 0)]),
    "poly4": (lambda x, a, b, c, d, e: a + b * x + c * x * x + d * x ** 3 + e * x ** 4, [(0, 1, 0, 0, 0)]),
    "power": (lambda x, a, b: a * x ** b, [(1, 1), (1, 2), (1, -1), (1, -2)]), "exp": (lambda x, a, b: a * np.exp(b * x), [(1, .2), (1, -.2)]), "exp_offset": (lambda x, a, b, c: a * np.exp(b * x) + c, [(1, -.4, .1), (2, -.05, -1), (1, .2, 0)]),
    "stretched": (lambda x, a, k, b: a * np.exp(-k * x ** b), [(1.4, .3, .7), (1.1, .1, 1.3), (1.2, .2, 1)]), "log": (lambda x, a, b: a + b * np.log(x), [(1, .5)]), "power_offset": (lambda x, a, b, c: a * x ** b + c, [(1, 1, 0), (1, 2, 0), (1, -1, 0), (1, -2, 0)]),
    "hyperbolic": (lambda x, a, b: a / (1 + b * x), [(1, .3)]), "shifted_power": (lambda x, a, b, c: a * (x + abs(c)) ** b, [(1, 1, .1), (8, -1.3, 1), (2, -2, .1)]),
}


def refits(domain, x, y, q):
    """{(form, method): prediction} and {form: (sse, k)} for the library, with x in table units (first point 1)."""
    x0 = x[0]
    u, v, w = np.asarray(x, float) / x0, np.asarray(y, float), q / x0
    s = np.max(np.abs(v))
    pred, sse = {}, {}
    fixed = [1.0, 2.0, 1.5, -2.0, -1.0, 0.5, 3.0, -1.5, -3.0, 2.5]
    for p in fixed:
        b = u ** p
        k = float((v * b).sum() / (b * b).sum())
        pred[(pf(p), "ls")] = k * w ** p
        sse[pf(p)] = (float(((k * b - v) ** 2).sum()), 1)
        kr = float((b / v).sum() / ((b / v) ** 2).sum())
        pred[(pf(p), "relative ls")] = kr * w ** p
        pred[(pf(p), "mean ratio")] = float(np.mean(v / b)) * w ** p
        pred[(pf(p), "median ratio")] = float(np.median(v / b)) * w ** p
        pred[(pf(p), "log mean")] = float(np.exp(np.mean(np.log(v / b)))) * w ** p
        pred[(pf(p), "sums")] = float(v.sum() / b.sum()) * w ** p
        pred[(pf(p), "last point")] = float(v[-1] / b[-1]) * w ** p
        c = np.polyfit(b, v, 1)
        pred[(f"powfixed_offset:{p:g}" if p != 1 else "linear", "ls")] = float(np.polyval(c, w ** p))
        sse[f"powfixed_offset:{p:g}" if p != 1 else "linear"] = (float(((np.polyval(c, b) - v) ** 2).sum()), 2)
    c = np.polyfit(np.log(u), np.log(v), 1)
    pred[("power", "log ls")] = float(np.exp(np.polyval(c, np.log(w))))
    c = np.polyfit(u, np.log(v), 1)
    pred[("exp", "log ls")] = float(np.exp(np.polyval(c, w)))
    pred[("exp", "mean of ratios from first")] = float(v[0] * np.mean(v[1:] / v[:-1]) ** (w - 1))
    pred[("exp", "mean of ratios from last")] = float(v[-1] * np.mean(v[1:] / v[:-1]) ** (w - 6))
    pred[("exp", "end points")] = float(v[-1] * (v[-1] / v[0]) ** ((w - 6) / 5))
    for name, (f, starts) in MODELS.items():
        best = None
        for st in starts:
            try:
                p, _ = curve_fit(f, u, v / s, p0=st, maxfev=50000)
            except (RuntimeError, TypeError, ValueError):
                continue
            e = float(np.sum((f(u, *p) * s - v) ** 2))
            if math.isfinite(e) and (best is None or e < best[0]):
                best = (e, float(f(w, *p) * s), len(p))
        if best and math.isfinite(best[1]):
            pred[(name, "ls")] = best[1]
            sse[name] = (best[0], best[2])
    for d, nm in ((5, "poly5"),):
        pred[(nm, "ls")] = float(np.polyval(np.polyfit(u, v, d), w))
    c = np.linalg.lstsq(np.vstack([u, u * u]).T, v, rcond=None)[0]
    pred[("poly2", "no constant")] = float(c[0] * w + c[1] * w * w)
    for name in ("exp", "power", "linear", "poly2", "exp_offset"):     # relative weights (sigma proportional to y)
        f, starts = MODELS[name]
        for st in starts:
            try:
                p, _ = curve_fit(f, u, v / s, p0=st, sigma=v / s, maxfev=50000)
                pred[(name, "relative ls")] = float(f(w, *p) * s)
                break
            except (RuntimeError, TypeError, ValueError):
                continue
    return pred, sse


def aicc(sse, k, n=6):
    k = k + 1
    return n * math.log(max(sse, 1e-300) / n) + 2 * k + (2 * k * (k + 1) / (n - k - 1) if n - k - 1 > 0 else math.inf)


def numeric_match(domain, x, y, q, answer, tol=0.002):
    """Forms whose local refit predicts the answer within tol (relative)."""
    pred, _ = refits(domain, x, y, q)
    return sorted({f for (f, m), v in pred.items() if v and abs(answer / v - 1) <= tol})
