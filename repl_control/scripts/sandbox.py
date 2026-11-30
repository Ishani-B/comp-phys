import functools
import os
import re
import resource
import signal
import subprocess
import tempfile

PYTHON = "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
TIMEOUT_S = 5
MAX_OUTPUT_CHARS = 4000
MAX_FILE_BYTES = 10 * 1024 * 1024

PROFILE = """
(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write* (subpath "{tmp}") (literal "/dev/null"))
(deny file-read* (subpath "/Users") (subpath "/private/tmp") (subpath "/Volumes") (subpath "/private/var/folders"))
(allow file-read-metadata (subpath "/Users") (subpath "/private/tmp") (subpath "/private/var/folders"))
(allow file-read* (subpath "{site}") (subpath "{tmp}"))
(deny process-exec*)
(allow process-exec (literal "{python}") (subpath "{framework}"))
(deny signal (target others))
"""


@functools.lru_cache(maxsize=1)
def site_packages():
    out = subprocess.run([PYTHON, "-c", "import numpy, os; print(os.path.dirname(os.path.dirname(numpy.__file__)))"],
                         capture_output=True, text=True, check=True)
    return os.path.realpath(out.stdout.strip())


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (TIMEOUT_S + 1, TIMEOUT_S + 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE_BYTES, MAX_FILE_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _scrub(text, tmp):
    for path, label in ((site_packages(), "<site-packages>"), (tmp, "."), (os.path.realpath(os.path.expanduser("~")), "~")):
        text = text.replace(path, label)
    return re.sub(r"/Users/[^/\s\"']+", "~", text)


def _clip(text):
    text = text or ""
    return text if len(text) <= MAX_OUTPUT_CHARS else text[:MAX_OUTPUT_CHARS] + f"\n[output cut at {MAX_OUTPUT_CHARS} characters]"


def run_python(code):
    """Run code in a fresh, network-less, read-restricted process with a 5 second limit."""
    with tempfile.TemporaryDirectory(prefix="repl_") as d:
        tmp = os.path.realpath(d)
        framework = os.path.realpath("/Library/Frameworks/Python.framework")
        profile = PROFILE.format(tmp=tmp, site=site_packages(), python=os.path.realpath(PYTHON), framework=framework)
        with open(os.path.join(tmp, "snippet.py"), "w", encoding="utf-8") as f:
            f.write(code)
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "TMPDIR": tmp, "PYTHONPATH": site_packages(), "PYTHONDONTWRITEBYTECODE": "1",
               "PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MPLBACKEND": "Agg", "LC_ALL": "en_US.UTF-8"}
        proc = subprocess.Popen(["/usr/bin/sandbox-exec", "-p", profile, PYTHON, "-s", "-B", os.path.join(tmp, "snippet.py")],
                                cwd=tmp, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, errors="replace", start_new_session=True, preexec_fn=_limits)
        timed_out = False
        try:
            stdout, stderr = proc.communicate(timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
        return {"stdout": _clip(_scrub(stdout, tmp)), "stderr": _clip(_scrub(stderr, tmp)), "exit_code": proc.returncode, "timed_out": timed_out}
