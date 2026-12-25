#!/usr/bin/env python3
"""Check that tests name fixtures for fleet settings and that the door refuses live reads.

See design/specs/2026-11-29-one-control-store/boundary.md.
"""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import door_reads
import time_budget as TB

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src/RimMandrake/rimflow"))
from settings_source import PIPELINE_FIXTURE, SETTINGS, SETTINGS_NAMES, settings_path  # noqa: E402

REPO_ANCHORS = {"HERE", "REPO", "REPO_ROOT", "RIMFLOW", "RIMFLOW_DIR", "UTILS", "__file__"}
PATH_CALLS = {"join", "with_name", "Path"}
READ_CALLS = {"open", "connect", "copy", "copyfile", "copy2"}
LIVE_CONSTANTS = {"DEFAULT_DB", "DEFAULT_SCHEDULE", "CFG_PATH", "SLOT_RULES"}
STATE_SUFFIXES = ("/control/control.db", "/account_plan/plan.json")


def name(node):
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def live_paths(source):
    """Report literal paths in test code. Reads via helpers are also checked when the test runs at the door."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        call = name(node.func) if isinstance(node, ast.Call) else ""
        if call == "join" and (not isinstance(node.func, ast.Attribute) or name(node.func.value) != "path"):
            continue
        if call not in PATH_CALLS | READ_CALLS and not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)):
            continue
        if call in READ_CALLS and node.args and isinstance(node.args[0], ast.Attribute):
            if node.args[0].attr in LIVE_CONSTANTS:
                found.add((node.lineno, node.args[0].attr))
        # An open's path is its first argument. Text in other arguments is incidental.
        path = node.args[0] if call in READ_CALLS and node.args else node
        parts = list(ast.walk(path))
        strings = {n.value.replace("\\", "/") for n in parts
                   if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        if any("fixtures" in s.split("/") for s in strings):
            continue
        for setting in strings:
            basename = setting.rsplit("/", 1)[-1]
            anchored = any(isinstance(n, ast.Name) and n.id in REPO_ANCHORS for n in parts)
            tree_path = anchored or isinstance(path, ast.Constant) and setting.startswith("src/RimMandrake/")
            if basename in SETTINGS_NAMES and (tree_path or isinstance(path, ast.Constant) and call in READ_CALLS):
                found.add((node.lineno, basename))
            if (setting.endswith(STATE_SUFFIXES) and ".local/state/rimmandrake/" in setting or
                    basename == "control.db" and {"control", "rimmandrake"} <= strings):
                found.add((node.lineno, setting))
    return sorted(found)


def guard_problems(tmp):
    """Run the door hook on planted reads in a fake checkout and fake home."""
    root = tmp / "checkout"
    home = tmp / "home"
    live = root / "src/RimMandrake/rimflow" / "list_dispatch.json"
    fixture = root / "src/RimMandrake/rimflow/fixtures/settings/rimflow" / "list_dispatch.json"
    database = home / ".local/state/rimmandrake" / "control" / "control.db"
    for path in (live, fixture, database):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    alias = root / "settings-alias"
    alias.symlink_to(live)
    for target, program, red, catches in (
        (live, "open(sys.argv[1]).read()", True, False),
        (live, "open('src/RimMandrake/rimflow/list_dispatch.json').read()", True, False),
        (alias, "Path(sys.argv[1]).read_text()", True, False),
        (alias, "Path('settings-alias').read_text()", True, False),
        (database, "sqlite3.connect(Path(sys.argv[1]).as_uri() + '?mode=ro', uri=True)", True, False),
        (fixture, "Path(sys.argv[1]).read_text()", False, False),
        (live, "try:\\n    open(sys.argv[1])\\nexcept RuntimeError:\\n    pass", True, True),
    ):
        report = tmp / "reads"
        env = door_reads.hook_env(dict(os.environ, HOME=str(home)), root, settings_report=str(report))
        program = "import sys, sqlite3\nfrom pathlib import Path\n" + program.replace("\\n", "\n")
        result = subprocess.run([sys.executable, "-c", program, str(target)], env=env, cwd=root,
                                capture_output=True, text=True, timeout=TB.CALL_S)  # hang guard: a probe of one open; 30 s was cut on the Work Desktop, 3 publishes in a row
        if red:
            refusal = f"RuntimeError: FAIL live settings read: {target.resolve()}"
            if not catches and (result.returncode == 0 or refusal not in result.stderr):
                yield f"the door did not refuse {target.name}: {result.stderr}"
            if catches and result.returncode:
                yield f"the probe could not catch the door refusal: {result.stderr}"
            if not report.is_file() or str(target.resolve()) not in report.read_text(encoding="utf-8"):
                yield f"the door missed {target.name} in {program}: {result.stderr}"
        elif result.returncode or report.exists():
            yield f"the door refused a fixture: {result.stderr}"
        report.unlink(missing_ok=True)
    # The hook may come from another revision than the tree under test: it must leave no module of its own behind, or
    # the test's settings_path would name the runner's tree and read the live files there.
    report = tmp / "reads"
    env = door_reads.hook_env(dict(os.environ, HOME=str(home)), root, settings_report=str(report))
    probe = "import sys; print([m for m in ('settings_source', 'test_process') if m in sys.modules], [p for p in sys.path if p.endswith('rimflow')])"
    result = subprocess.run([sys.executable, "-c", probe], env=env, cwd=root, capture_output=True, text=True,
                            timeout=TB.CALL_S)  # hang guard: the probe only prints
    if result.stdout.strip() != "[] []":
        yield f"the door hook left its own settings module or path in the test process: {result.stdout.strip()} {result.stderr}"


def probe_guard_problems():
    """RIMMANDRAKE_FIX_GEMINI_WORKER_TAKES_ENDING_WITHOUT_LANDED_WORK: the Work Desktop's publish cut this test's first
    probe at 30 s three times on 2026-12-07 (a Python start on a machine under four model sessions; 0.03 to 0.14 s on
    Archmagi), and each cut ended a finished job as publish_failed. A hang guard is at least FACTOR times the longest
    run seen: no probe may carry a deadline under FACTOR times that 30 s."""
    seen = []
    real = subprocess.run

    def spy(*args, **kwargs):
        seen.append(kwargs.get("timeout"))
        return real(*args, **kwargs)

    subprocess.run = spy
    try:
        with tempfile.TemporaryDirectory(prefix="selftest_settings_reads_") as td:
            list(guard_problems(Path(td)))
    finally:
        subprocess.run = real
    floor = TB.FACTOR * 30
    return [f"a probe carries a {t} s deadline, under {floor} s" for t in seen if t is None or t < floor]


def late_binding_problems():
    """A test that patches test_process.under_test to False must not route settings_path to live fleet files during or
    after the patch: settings_source imported inside the patch kept the mock (selftest_gemini_lane red under the door),
    and calling patched test_process.under_test directly opened live list_dispatch.json during the patch
    (selftest_router_sim red under the door). conductor_log_guard also looks up test_process.under_test per call."""
    probe = (
        "import sys; from pathlib import Path; from unittest.mock import patch; import test_process\n"
        "bad = []\n"
        "with patch.object(test_process, 'under_test', return_value=False):\n"
        "    import settings_source, conductor_log_guard\n"
        "    live = settings_source.SOURCE / 'rimflow/list_dispatch.json'\n"
        "    fixture = settings_source.PIPELINE_FIXTURE / 'rimflow/list_dispatch.json'\n"
        "    if Path(settings_source.settings_path(live)) != fixture: bad.append('settings_source_during_patch')\n"
        "if Path(settings_source.settings_path(live)) != fixture: bad.append('settings_source')\n"
        "sandbox = Path('/tmp/selftest_settings_source_sandbox/list_dispatch.json')\n"
        "if Path(settings_source.settings_path(sandbox)) != sandbox: bad.append('settings_source_sandbox')\n"
        "with patch.object(test_process, 'is_test_process', return_value=False):\n"
        "    if Path(settings_source.settings_path(live)) != live: bad.append('settings_source_non_test')\n"
        "if Path(settings_source.settings_path(live)) != fixture: bad.append('settings_source_after_non_test')\n"
        "try:\n"
        "    conductor_log_guard.refuse_if_test(conductor_log_guard.LIVE)\n"
        "    bad.append('conductor_log_guard')\n"
        "except conductor_log_guard.TestWroteLiveLog:\n"
        "    pass\n"
        "print(','.join(bad))\n")
    run = subprocess.run([sys.executable, "-c", probe], cwd=ROOT / "src/RimMandrake/rimflow", capture_output=True,
                         text=True, timeout=TB.CALL_S, env=dict(os.environ, RM_UNDER_SELFTEST="1"))
    if run.returncode:
        return [f"late-binding probe could not run: {(run.stderr.strip().splitlines() or ['?'])[-1]}"]
    return [f"{name} failed under_test/is_test_process routing check" for name in run.stdout.strip().split(",") if name.strip()]


def _unhooked_env(base_env=None):
    """Drop outer door hooks, suite tracers, and hook paths so a child measures only the module this test loads."""
    env = dict(os.environ if base_env is None else base_env)
    for key in ("RM_DOOR_READS", "RM_DOOR_READS_ROOT", "RM_TEST_LIVE_SETTINGS_REPORT", "RM_DOOR_CACHE_TRACE",
                "RM_SELFTEST_TRACE", "RM_SELFTEST_ARM"):
        env.pop(key, None)
    pp = [
        p for p in (env.get("PYTHONPATH") or "").split(os.pathsep)
        if p and not door_reads._is_door_reads_hook(p) and os.path.basename(os.path.normpath(p)) != "suite_trace"
    ]
    if pp:
        env["PYTHONPATH"] = os.pathsep.join(pp)
    else:
        env.pop("PYTHONPATH", None)
    return env


def _run_unmatched_open_probe(tmp, plain, env):
    probe = (
        "import os, sys\n"
        "from pathlib import Path\n"
        "leaked = [k for k in ('RM_DOOR_READS', 'RM_DOOR_READS_ROOT', 'RM_TEST_LIVE_SETTINGS_REPORT', 'RM_DOOR_CACHE_TRACE') if k in os.environ]\n"
        "assert not leaked, f'outer hook env leaked: {leaked}'\n"
        "assert 'live_settings_guard' not in sys.modules, 'outer live_settings_guard shadowed checked tree'\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import live_settings_guard\n"
        "expected = (Path(sys.argv[1]) / 'live_settings_guard.py').resolve()\n"
        "actual = Path(live_settings_guard.__file__).resolve()\n"
        "assert actual == expected, f'loaded {actual} instead of {expected}'\n"
        "live_settings_guard.install(sys.argv[2], sys.argv[3])\n"
        "calls = []\n"
        "real = os.getcwd\n"
        "os.getcwd = lambda: calls.append(1) or real()\n"
        "for _ in range(100):\n"
        "    open(sys.argv[4]).close()\n"
        "    open('plain.txt').close()\n"
        "os.getcwd = real\n"
        "print(len(calls))\n")
    hook = ROOT / "src/RimMandrake/Utils/door_reads_hook"
    run = subprocess.run([sys.executable, "-c", probe, str(hook), str(tmp), str(tmp / "reads"), str(plain)], cwd=tmp,
                         env=env, capture_output=True, text=True, timeout=TB.CALL_S)  # hang guard: 200 opens of one small file
    if run.returncode:
        return [f"unmatched-open probe could not run: {(run.stderr.strip().splitlines() or ['?'])[-1]}"]
    if run.stdout.strip() != "0":
        return [f"the guard called os.getcwd() {run.stdout.strip()} times for 200 opens of an unmatched file"]
    return []


def unmatched_open_cost_problems(tmp):
    """An open of a file whose name is no live setting and that is no link costs the guard no os.getcwd() call: the
    filter reads the name first (waste read 179 measured 30 us of the guard's 43 us per open in getcwd on the Work
    Desktop, and a selftest_control_settings run makes 13,466 opens). The probe clears outer door hooks so tip_check's
    runner-side sitecustomize, older live_settings_guard, and door_cache_tracer neither shadow the checked tree nor add
    their own os.getcwd() calls."""
    plain = tmp / "plain.txt"
    plain.write_text("x", encoding="utf-8")
    problems = _run_unmatched_open_probe(tmp, plain, _unhooked_env())
    # Guard the isolation itself: even when the parent carries a foreign door_reads_hook on PYTHONPATH and every outer
    # hook env var (as tip_check and publish do), the probe must still isolate and load only this checkout's guard.
    foreign = tmp / "foreign" / "door_reads_hook"
    foreign.mkdir(parents=True, exist_ok=True)
    (foreign / "sitecustomize.py").write_text("raise SystemExit('foreign sitecustomize leaked')\n", encoding="utf-8")
    poisoned = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join([str(foreign)] + ([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else [])),
        RM_DOOR_READS=str(tmp / "outer_door_reads"),
        RM_DOOR_READS_ROOT=str(tmp),
        RM_TEST_LIVE_SETTINGS_REPORT=str(tmp / "outer_live_reads"),
        RM_DOOR_CACHE_TRACE=str(tmp / "outer_trace"),
    )
    problems.extend(_run_unmatched_open_probe(tmp, plain, _unhooked_env(poisoned)))
    return problems


def main():
    probes = (
        ('open(HERE / "list_dispatch.json")', [(1, "list_dispatch.json")]),
        ('(HERE.parent / "rimflow" / "mod_owner_hold.json").read_text()', [(1, "mod_owner_hold.json")]),
        ('open(tmp / "mod_owner_hold.json")', []),
        ('open(HERE / "fixtures" / "list_dispatch.json")', []),
        ('open(D.DEFAULT_SCHEDULE)', [(1, "DEFAULT_SCHEDULE")]),
        ('sqlite3.connect(C.DEFAULT_DB)', [(1, "DEFAULT_DB")]),
        ('sqlite3.connect(Path.home() / ".local/state/rimmandrake/control/control.db")',
         [(1, ".local/state/rimmandrake/control/control.db")]),
    )
    problems = [f"lint regression for {source}" for source, expected in probes if live_paths(source) != expected]
    for relative in sorted(SETTINGS):
        fixture = PIPELINE_FIXTURE / relative
        if settings_path(ROOT / "src/RimMandrake" / relative) != fixture:
            problems.append(f"test settings path does not select {relative}")
        try:
            json.loads(fixture.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"could not read settings fixture {relative}: {exc}")
    with tempfile.TemporaryDirectory(prefix="selftest_settings_reads_") as td:
        problems.extend(guard_problems(Path(td)))
        problems.extend(unmatched_open_cost_problems(Path(td)))
    problems.extend(probe_guard_problems())
    problems.extend(late_binding_problems())
    for directory in ("src", "infrastructure", "design"):
        if not (ROOT / directory).is_dir():
            continue
        tests = (ROOT / directory).rglob("*.py")
        for path in sorted(p for p in tests if p.name.startswith("selftest") or p.name.endswith("_accept.py")):
            try:
                for line, setting in live_paths(path.read_text(encoding="utf-8")):
                    problems.append(f"{path.relative_to(ROOT)}:{line}: {setting}: name a test fixture")
            except (OSError, SyntaxError, UnicodeError) as exc:
                problems.append(f"{path.relative_to(ROOT)}: {exc}")
    for problem in problems:
        print(f"FAIL {problem}")
    print(f"selftest_tests_read_no_live_settings: {'FAIL' if problems else 'PASS'}")
    return bool(problems)


if __name__ == "__main__":
    raise SystemExit(main())
