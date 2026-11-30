import ast
import re

POWER_HINT = "power"
ERROR_WORDS = re.compile(r"resid|r_?2\b|r\^2|r_?sq|r_?value|rvalue|\bsse\b|\bssr\b|\bsst\b|\bmse\b|\brmse\b|\bmae\b|chi2?|pcov|error|\berr(s|ors)?\b|goodness|mismatch", re.I)
FIT_CALLS = {"polyfit", "curve_fit", "linregress", "lstsq", "minimize", "least_squares", "leastsq", "fmin", "differential_evolution", "fit"}
INTERP_CALLS = {"interp1d", "CubicSpline", "UnivariateSpline", "PchipInterpolator", "splrep", "interp", "make_interp_spline", "lagrange", "InterpolatedUnivariateSpline"}


def call_name(node):
    f = node.func
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""


def contains_call(node, names):
    return any(isinstance(n, ast.Call) and call_name(n) in names for n in ast.walk(node))


def names_in(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def model_family(params, body):
    x = params[0] if params else None
    family = "linear"
    for n in ast.walk(body):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
            base_names = names_in(n.left)
            if x in base_names or not params:
                power = n.right
                if isinstance(power, ast.UnaryOp):
                    power = power.operand
                if isinstance(power, ast.Constant) and isinstance(power.value, int):
                    family = "poly" if power.value != 1 and family != "power" else family
                else:
                    return "power"
        if isinstance(n, ast.Call) and call_name(n) == "power" and n.args:
            if x in names_in(n.args[0]) and len(n.args) > 1 and not (isinstance(n.args[1], ast.Constant) and n.args[1].value == 1):
                return "power"
        if isinstance(n, ast.Call) and call_name(n) in ("exp", "log", "log2", "log10", "log1p", "sqrt", "tanh", "sin") and x in names_in(n):
            if call_name(n) == "sqrt":
                return "power"
            family = "other" if family != "power" else family
    return family


def classify(code):
    out = {"families": set(), "fit_call": False, "error_computed": bool(ERROR_WORDS.search(code)), "error_printed": False, "parsed": True}
    try:
        tree = ast.parse(code)
    except SyntaxError:
        out["parsed"] = False
        return out
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and call_name(n) == "print":
            if ERROR_WORDS.search(ast.get_source_segment(code, n) or ""):
                out["error_printed"] = True
    funcs, logvars = {}, set()
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef):
            funcs[n.name] = ([a.arg for a in n.args.args], n)
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Lambda) and isinstance(n.targets[0], ast.Name):
            funcs[n.targets[0].id] = ([a.arg for a in n.value.args.args], n.value)
        if isinstance(n, ast.Assign) and contains_call(n.value, {"log", "log10", "log2", "ln"}):
            logvars |= {t.id for t in n.targets if isinstance(t, ast.Name)} | {e.id for t in n.targets if isinstance(t, ast.Tuple) for e in t.elts if isinstance(e, ast.Name)}

    def uses_log(node):
        return contains_call(node, {"log", "log10", "log2", "ln"}) or bool(names_in(node) & logvars)

    def func_family(node):
        if isinstance(node, ast.Lambda):
            return model_family([a.arg for a in node.args.args], node.body)
        if isinstance(node, ast.Name) and node.id in funcs:
            return model_family(*funcs[node.id])
        return None

    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        name = call_name(n)
        if name in FIT_CALLS:
            out["fit_call"] = True
        if name == "polyfit":
            deg = n.args[2] if len(n.args) > 2 else next((k.value for k in n.keywords if k.arg == "deg"), None)
            value = deg.value if isinstance(deg, ast.Constant) else None
            logged = len(n.args) >= 2 and uses_log(n.args[0]) and uses_log(n.args[1])
            half_logged = len(n.args) >= 2 and (uses_log(n.args[0]) or uses_log(n.args[1]))
            if value == 1:
                out["families"].add("power" if logged else "other" if half_logged else "linear")
            elif value is not None:
                out["families"].add("poly")
            else:
                out["families"].add("other")
        elif name == "linregress":
            logged = [uses_log(a) for a in n.args[:2]]
            out["families"].add("power" if len(logged) == 2 and all(logged) else "other" if any(logged) else "linear")
        elif name == "lstsq":
            out["families"].add("power" if n.args and uses_log(n.args[0]) else "linear")
        elif name == "fit" and isinstance(n.func, ast.Attribute) and "LinearRegression" in code:
            out["families"].add("power" if any(uses_log(a) for a in n.args) else "linear")
        elif name == "fit" and isinstance(n.func, ast.Attribute) and "Polynomial" in code:
            deg = n.args[2] if len(n.args) > 2 else None
            out["families"].add("linear" if isinstance(deg, ast.Constant) and deg.value == 1 else "poly")
        elif name == "curve_fit" and n.args:
            out["families"].add(func_family(n.args[0]) or "other")
        elif name in ("minimize", "least_squares", "leastsq", "fmin", "differential_evolution"):
            fams = {f for f in (model_family(p, b) for p, b in funcs.values()) if f}
            out["families"].add("power" if "power" in fams else "other")
        elif name in INTERP_CALLS:
            out["families"].add("interp")
    if not out["families"]:
        for n in ast.walk(tree):
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow) and not isinstance(n.right, ast.Constant):
                out["families"].add("power")
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and contains_call(n.left, {"log", "log10"}) and contains_call(n.right, {"log", "log10"}):
                out["families"].add("power")
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow) and isinstance(n.right, ast.Constant) and isinstance(n.right.value, float) and n.right.value != 1:
                out["families"].add("power")
        if not out["families"] and re.search(r"\bslope\b|\bintercept\b|\bm\s*\*\s*\w+\s*\+\s*b\b", code):
            out["families"].add("linear")
    return out


def classify_episode(codes):
    """Summarize one episode's snippets into one behaviour label."""
    rows = [classify(c) for c in codes]
    fam = set().union(*[r["families"] for r in rows]) if rows else set()
    nonlinear = fam & {"power", "poly", "other", "interp"}
    if not codes:
        label = "no_python"
    elif not fam:
        label = "python_no_model"
    elif len(fam) >= 2:
        label = "compared_multiple"
    elif fam == {"linear"}:
        label = "linear_only"
    else:
        label = "nonlinear_only"
    return {"label": label, "families": sorted(fam), "used_power_law": "power" in fam, "error_computed": any(r["error_computed"] for r in rows),
            "error_printed": any(r["error_printed"] for r in rows), "unparsed_snippets": sum(not r["parsed"] for r in rows)}
