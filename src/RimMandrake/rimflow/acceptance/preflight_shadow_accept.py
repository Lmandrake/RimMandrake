#!/usr/bin/env python3
"""Check the filing diagnostic and the recorded preflight backtest.

The sandbox file command reports failed facts without refusing. Its event links the timing row.
The historical backtest keeps its original pickup rows.
"""

import ast
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(RIMFLOW, "..", "..", ".."))
CLI = os.path.join(RIMFLOW, "cli.py")
RESULTS = []
A = "RIMMANDRAKE_PLANT_SHADOW_TICKET_FOR_ACCEPTANCE_RUN"
B = "RIMMANDRAKE_PLANT_BROKEN_RUNNER_FOR_ACCEPTANCE_RUN"


def check(ok, what):
    RESULTS.append((bool(ok), what))
    print(("ok    " if ok else "FAIL  ") + what)


def lines(path):
    return [json.loads(l) for l in open(path)] if os.path.isfile(path) else []


def main():
    tmp = tempfile.mkdtemp(prefix="preflight_shadow_")
    items = os.path.join(tmp, "items")
    os.makedirs(items)
    runs = os.path.join(tmp, "runs.jsonl")
    for i in (A, B):
        open(os.path.join(items, i + ".md"), "w").write(
            "## spec\nA planted ticket.\n\n## refs\nfile: src/A/missing_on_purpose.py\n\n## verify\ntrue\n")
    # a launched run's mark (RM_ROLE_UNIT) is dropped too: inside a helper the sandbox filings were refused, and the
    # refusals reached that helper's real stop hook (2026-11-26, RIMMANDRAKE_PREFLIGHT_TICKETS_BEFORE_ANY_TOKEN_IS_SPENT)
    base = {k: v for k, v in os.environ.items() if not k.startswith("RIMFLOW_") and k not in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT")}
    base.update(RIMFLOW_LEDGER=os.path.join(tmp, "events.jsonl"), RIMFLOW_ITEMS=items, RIMFLOW_SEAT="BENCH",
                RIMFLOW_PROBE="no-reading", RIMFLOW_PREFLIGHT_RUNS=runs, PYTHONDONTWRITEBYTECODE="1")

    def cli(*a, **env):
        e = dict(base, **env)
        return subprocess.run([sys.executable, CLI] + list(a) + ["--why", "acceptance sandbox"], cwd=REPO, env=e,
                              capture_output=True, text=True, timeout=120)

    def events():
        out = []
        for f in glob.glob(os.path.join(tmp, "events", "*.jsonl")) + [base["RIMFLOW_LEDGER"]]:
            out += lines(f)
        return out

    try:
        f = cli("file", A, "--for", "BENCH", "--title", "planted", "--kind", "build")
        check(f.returncode == 0, "file accepts a declared missing path")
        check("B1" in f.stdout + f.stderr, "file prints the diagnostic for the missing path (B1)")
        rows = lines(runs)
        check(len(rows) == 1 and rows[0].get("door") == "file"
              and "A1" in {c.get("id") for c in rows[0].get("checks", [])}, "filing records the A1 check")
        event = next((e for e in events() if e.get("event") == "file" and e.get("id") == A), {})
        check(rows and event.get("preflight_run") == rows[0].get("run_id") and
              isinstance(event.get("preflight_ms"), (int, float)), "the filing event links its timing row")
        f2 = cli("file", B, "--for", "BENCH", "--title", "planted", "--kind", "build", RIMFLOW_PREFLIGHT_BREAK="1")
        check(f2.returncode == 0 and "preflight did not run" in f2.stdout + f2.stderr,
              "a diagnostic runner that raises leaves the file door usable")
    except Exception as e:
        check(False, "sandbox doors crashed: %s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rel = [p for p in glob.glob(os.path.join(RIMFLOW, "relentless*.py")) if "ticket_preflight" in open(p).read()]
    check(not rel, "no relentless*.py file calls ticket_preflight (%s)" % ", ".join(os.path.basename(p) for p in rel))
    try:
        src = open(os.path.join(RIMFLOW, "detached_helper.py")).read()
        fn = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "launch"]
        # a CALL of ticket_preflight.<attr>(...) inside launch: an unused import or a comment is not a run
        # (RIMMANDRAKE_TIGHTEN_SHADOW_ACCEPT_FOUR_CLAUSES_PASS_ON_LESS)
        calls = [c for c in ast.walk(fn[0]) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                 and isinstance(c.func.value, ast.Name) and c.func.value.id == "ticket_preflight"] if fn else []
        check(bool(calls), "detached_helper.launch runs the preflight")
    except Exception as e:
        check(False, "detached_helper.launch unreadable: %s" % e)

    files = sorted(glob.glob(os.path.join(REPO, "infrastructure", "state", "evidence", "preflight_backtest", "*.json")))
    bt = {}
    if files:
        try:
            bt = json.load(open(files[-1]))
        except ValueError:
            bt = {}
    check(bt, "a backtest table exists (%s)" % (files[-1] if files else "none"))
    cor = bt.get("corpora", {})
    check(all(isinstance(cor.get(k, {}).get("n"), int) for k in ("open", "closed_60d", "measured_week", "labelled")),
          "the four corpora of spec section 8 are each counted")
    rows = bt.get("checks", [])
    check(rows and all({"id", "fires", "incremental", "audited", "false"} <= set(r) for r in rows),
          "every check row has fires, incremental, audited, false")
    pl = bt.get("planted", [])
    groups = {p.get("group") for p in pl} & set("ABCDEFGHI")     # the spec's groups; any other label counts for none
    check(len(pl) >= 10 and all(p.get("caught") is True for p in pl) and len(groups) >= 8,
          "at least 10 planted known-bad tickets over at least 8 groups, all caught (%d over %s)" % (
              len(pl), "".join(sorted(groups))))
    tm = bt.get("timing", {})
    check("joint_false_block" in bt and {"file", "claim", "start", "helper_launch"} <= set(tm)
          and all({"p50", "p95", "max"} <= set(v) for v in tm.values()),
          "joint false block and per-door timing (file, claim, start, helper_launch) are reported")
    for t in ("preflight_spine_accept.py", "preflight_core_accept.py"):
        p = subprocess.run([sys.executable, os.path.join(HERE, t)], cwd=REPO, capture_output=True, text=True, timeout=600)
        check(p.returncode == 0, "%s still passes" % t)
    passed = sum(1 for ok, _ in RESULTS if ok)
    print("PASS %d/%d" % (passed, len(RESULTS)))
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
