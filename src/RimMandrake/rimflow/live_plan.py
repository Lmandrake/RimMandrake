#!/usr/bin/env python3
"""live_plan.py: the live plan of a mod version, read and checked by a program; the live card waits for it.

The owner, about 9:05 AM PST 2026-12-03: "The build should completely finish. Then the offline tests should completely
finish. Then live testing. ... I want dense overlapping minimal live test scenarios as a prerequisite before any live
testing." (item RIMMANDRAKE_ENACT_BUILD_FINISHES_THEN_OFFLINE_THEN_DENSE_LIVE_PLAN_BEFORE_ANY_LIVE_TEST; page of promises:
old-pipeline:design/specs/2026-12-03-live-plan-before-live-card/boundary.md; tests: selftest_live_plan_gate.py.)

The page is design/concepts/<Mod>/version/live_plan.md: a `version:` line, a `## Scenarios` table (scenario | runs |
bars | PASS reads | FAIL reads) and a `## Matrix` table (bar | decided by). `check` refuses a plan that leaves a locked
bar undecided, names what does not exist, has a scenario with no readings written before the run, or holds a scenario
that the smallest set does not need. `read` adds whether origin/main holds the page with the same bytes (landed).

    python3 src/RimMandrake/rimflow/live_plan.py check <Mod>    the reading: OK, REFUSED (each reason) or COULD NOT LOOK
                                                               exit 0 OK and landed, 1 refused or not landed, 2 could not look
    python3 src/RimMandrake/rimflow/live_plan.py draft <Mod>    write the page's frame from the locked bars (never over a page)
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(os.path.dirname(HERE), "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import time_budget          # noqa: E402  fleet hang-guard timeout (time_budget.CALL_S)

PLAN = "version/live_plan.md"
LOCKED = "version/locked_bars.json"
TABLE = "version/test_table.json"
OK, REFUSED, CNL = "OK", "REFUSED", "COULD NOT LOOK"
OFFLINE = "offline:"
SCEN_COLS = ("scenario", "runs", "bars", "pass reads", "fail reads")
MATRIX_COLS = ("bar", "decided by")
PLACEHOLDER = re.compile(r"^\s*(<[^>]*>|todo|tbd|\?+|-+|n/?a)\s*$", re.I)


def rel_path(mod):
    return "design/concepts/%s/%s" % (mod, PLAN)


def path_to_pass(mod):
    return ("write `%s` (frame: `python3 src/RimMandrake/rimflow/live_plan.py draft %s`): the matrix of every locked bar "
            "against the smallest set of dense scenarios, each with its PASS and FAIL readings; then "
            "`python3 src/RimMandrake/rimflow/live_plan.py check %s` reads OK, and `./publish` it" % (rel_path(mod), mod, mod))


# ------------------------------------------------------------------ parse and check (pure)
def _cells(line):
    s = line.strip()
    if not (s.startswith("|") and s.endswith("|")):
        return None
    return [c.strip() for c in s[1:-1].split("|")]


def _list(cell):
    return [x.strip().strip("`") for x in re.split(r"[,;]", cell or "") if x.strip().strip("`")]


def _table(lines, start, cols):
    """-> ([row dicts], [faults]) of the first markdown table after line `start` whose header is `cols`."""
    rows, faults, i = [], [], start
    while i < len(lines) and _cells(lines[i]) is None:
        if lines[i].startswith("## "):
            return rows, ["no table under the heading"]
        i += 1
    head = _cells(lines[i]) if i < len(lines) else None
    if head is None:
        return rows, ["no table under the heading"]
    if tuple(h.lower() for h in head) != cols:
        return rows, ["the table's header is %s, not %s" % (" | ".join(head), " | ".join(cols))]
    i += 1
    if i < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i]):
        i += 1
    while i < len(lines):
        c = _cells(lines[i])
        if c is None:
            break
        if len(c) != len(cols):
            faults.append("line %d has %d cells, not %d" % (i + 1, len(c), len(cols)))
        else:
            rows.append(dict(zip(cols, c)))
        i += 1
    return rows, faults


def parse(text):
    """-> {"version", "scenarios": [{name, runs, bars, pass, fail}], "matrix": {bar: [entries]}, "faults": [...]}."""
    lines = (text or "").split("\n")
    out = {"version": None, "scenarios": [], "matrix": {}, "faults": []}
    for ln in lines:
        m = re.match(r"^\s*version:\s*`?([^`\s]+)`?\s*$", ln)
        if m:
            out["version"] = m.group(1)
            break
    heads = {ln.strip().lower(): i for i, ln in enumerate(lines) if ln.startswith("## ")}
    for key, cols in (("## scenarios", SCEN_COLS), ("## matrix", MATRIX_COLS)):
        if key not in heads:
            out["faults"].append("the page has no `## %s` heading" % key[3:].title())
            continue
        rows, faults = _table(lines, heads[key] + 1, cols)
        out["faults"] += ["%s: %s" % (key[3:].title(), f) for f in faults]
        if cols == SCEN_COLS:
            for r in rows:
                out["scenarios"].append({"name": r["scenario"].strip("`"), "runs": _list(r["runs"]),
                                         "bars": _list(r["bars"]), "pass": r["pass reads"], "fail": r["fail reads"]})
        else:
            for r in rows:
                bar = r["bar"].strip("`")
                if bar in out["matrix"]:
                    out["faults"].append("Matrix: bar %s has two rows" % bar)
                ents = []
                for e in _list(r["decided by"]):
                    if e.lower().replace(" ", "").startswith(OFFLINE):
                        e = OFFLINE + e.split(":", 1)[1].strip().strip("`")
                    ents.append(e)
                out["matrix"][bar] = ents
    return out


def _empty(s):
    return not str(s or "").strip() or bool(PLACEHOLDER.match(str(s)))


def check(plan, locked_ids, locked_version, tests):
    """-> [why refused]; [] when the plan is sound. plan: parse(); locked_ids: the locked bar ids; tests: the test
    table's `tests` object ({id: row})."""
    why = list(plan.get("faults") or [])
    if locked_version is not None and str(plan.get("version")) != str(locked_version):
        why.append("its `version:` line reads %s; the locked bars are of version %s" % (plan.get("version"),
                                                                                       locked_version))
    tests = tests if isinstance(tests, dict) else {}
    live = {k for k, t in tests.items() if isinstance(t, dict) and str(t.get("kind", "")).startswith("live")}
    offline = {k for k, t in tests.items() if isinstance(t, dict) and not str(t.get("kind", "")).startswith("live")}
    scen = {}
    for s in plan.get("scenarios") or []:
        n = s["name"]
        if not n or n in scen:
            why.append("scenario %r is unnamed or named twice" % n)
            continue
        scen[n] = s
        if not s["runs"]:
            why.append("scenario %s runs no check" % n)
        bad = [r for r in s["runs"] if r not in live]
        if bad:
            why.append("scenario %s runs %s, not a live check of the test table" % (n, ", ".join(bad)))
        if not s["bars"]:
            why.append("scenario %s decides no bar" % n)
        if _empty(s["pass"]) or _empty(s["fail"]):
            why.append("scenario %s has no %s reading written before the run" % (
                n, " and no ".join(x for x, v in (("PASS", s["pass"]), ("FAIL", s["fail"])) if _empty(v))))
        elif s["pass"].strip() == s["fail"].strip():
            why.append("scenario %s has the same PASS and FAIL reading" % n)
    matrix = plan.get("matrix") or {}
    locked = list(locked_ids or [])
    missing = [b for b in locked if b not in matrix]
    if missing:
        why.append("the matrix leaves %d locked bar(s) undecided: %s" % (len(missing), ", ".join(missing)))
    extra = sorted(b for b in matrix if b not in set(locked))
    if extra:
        why.append("the matrix names bar(s) that are not locked: %s" % ", ".join(extra))
    deciders = {}
    for b, ents in matrix.items():
        if not ents:
            why.append("bar %s is decided by nothing" % b)
        for e in ents:
            if e.startswith(OFFLINE):
                t = e[len(OFFLINE):]
                if t not in offline:
                    why.append("bar %s: `offline: %s` is not an offline check of the test table" % (b, t))
            elif e not in scen:
                why.append("bar %s: %s is not a scenario of the page" % (b, e))
            else:
                deciders.setdefault(b, set()).add(e)
    for n, s in scen.items():
        for b in s["bars"]:
            if n not in (deciders.get(b) or ()):
                why.append("scenario %s names bar %s, but the matrix row of %s does not name %s" % (n, b, b, n))
    for b, ns in deciders.items():
        for n in ns:
            if b not in scen[n]["bars"]:
                why.append("the matrix says %s decides bar %s, but its scenario row does not name %s" % (n, b, b))
    for n, s in scen.items():
        own = [b for b in s["bars"] if deciders.get(b) == {n}]
        if s["bars"] and not own:
            why.append("scenario %s is not needed: another scenario decides each of its bars (%s); drop it or move a "
                       "bar to it alone (the plan is the smallest set)" % (n, ", ".join(s["bars"])))
    return why


# ------------------------------------------------------------------ the files and git (impure)
def _git(root, *args):
    try:
        p = subprocess.run(["git", "-C", root] + list(args), capture_output=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "%s: %s" % (type(e).__name__, e)
    return p, None


def landed(root, mod, mine=None):
    """-> (True | False | None, why). True when origin/main holds the page with the clone's bytes; None: could not look.
    mine: the page's bytes when the caller has read them already (read() reads the page once)."""
    rel = rel_path(mod)
    if mine is None:
        try:
            with open(os.path.join(root, rel), "rb") as fh:
                mine = fh.read()
        except FileNotFoundError:
            return False, "no %s in the clone" % rel
        except OSError as e:
            return None, "the page could not be read: %s" % e
    p, err = _git(root, "rev-parse", "--verify", "-q", "origin/main")
    if p is None or p.returncode != 0:
        return None, "origin/main could not be read (%s)" % (err or "git rev-parse exited %s" % p.returncode)
    rev = p.stdout.decode("ascii").strip()
    p, err = _git(root, "--literal-pathspecs", "ls-tree", "-z", "--full-tree", rev, "--", rel)
    if p is None or p.returncode != 0:
        return None, "origin/main's tree could not be read (%s)" % (err or "git ls-tree exited %s" % p.returncode)
    if not p.stdout:
        return False, "origin/main does not hold %s: it is not landed" % rel
    p, err = _git(root, "show", "%s:%s" % (rev, rel))
    if p is None or p.returncode != 0:
        return None, "origin/main:%s could not be read (%s)" % (rel, err or "git show exited %s" % p.returncode)
    if p.stdout != mine:
        return False, "the clone's %s differs from origin/main's: land the change" % rel
    return True, "origin/main holds it"


def _json(root, mod, rel):
    p = os.path.join(root, "design", "concepts", mod, rel)
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh), None
    except FileNotFoundError:
        return None, "no %s" % rel
    except (OSError, ValueError) as e:
        return None, "%s unreadable: %s" % (rel, e)


def read(root, mod):
    """-> {"state": OK | REFUSED | CNL, "why": [...], "runs": {check id: scenario}, "path": path to pass, "landed"}."""
    out = {"state": CNL, "why": [], "runs": {}, "path": path_to_pass(mod), "landed": None, "page": rel_path(mod)}
    try:
        with open(os.path.join(root, rel_path(mod)), "rb") as fh:
            mine = fh.read()
        # the text as a text-mode open reads it (UTF-8, universal newlines); the bytes serve landed() below
        text = mine.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    except FileNotFoundError:
        out.update(state=REFUSED, why=["there is no live plan: %s is absent" % rel_path(mod)], landed=False)
        return out
    except (OSError, UnicodeDecodeError) as e:
        out["why"] = ["the live plan could not be read: %s" % e]
        return out
    lb, err = _json(root, mod, LOCKED)
    if not isinstance(lb, dict) or not isinstance(lb.get("ids"), list):
        out["why"] = ["the locked bars could not be read (%s)" % (err or "no ids list")]
        return out
    tt, err = _json(root, mod, TABLE)
    if not isinstance(tt, dict):
        out["why"] = ["the test table could not be read (%s)" % err]
        return out
    plan = parse(text)
    why = check(plan, lb["ids"], lb.get("version"), tt.get("tests"))
    out["runs"] = {r: s["name"] for s in plan["scenarios"] for r in s["runs"]}
    is_landed, lwhy = landed(root, mod, mine)
    out["landed"] = is_landed
    if why:
        out.update(state=REFUSED, why=why)
        return out
    if is_landed is None:
        out["why"] = [lwhy]
        return out
    if not is_landed:
        out.update(state=REFUSED, why=[lwhy])
        return out
    out.update(state=OK, why=["%d scenario(s) decide %d locked bar(s); %s" % (len(plan["scenarios"]), len(lb["ids"]),
                                                                            lwhy)])
    return out


def draft_text(mod, version, bar_ids):
    L = ["# Live plan: %s %s" % (mod, version), "",
         "The smallest set of dense scenarios that decides every locked bar, written after the build and the offline "
         "tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests "
         "come last). One scenario stages one place where many bars act at the same time. Write each PASS and FAIL "
         "reading before the run.", "",
         "version: %s" % version, "", "## Scenarios", "",
         "| " + " | ".join(SCEN_COLS).replace("pass reads", "PASS reads").replace("fail reads", "FAIL reads") + " |",
         "|---|---|---|---|---|",
         "| <scenario> | <stage-6 check ids> | <bar ids> | <readings that mean PASS> | <readings that mean FAIL> |",
         "", "## Matrix", "", "| bar | decided by |", "|---|---|"]
    L += ["| %s | <scenario names, or offline: <check id>> |" % b for b in bar_ids]
    return "\n".join(L) + "\n"


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=REPO)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("check", "draft"):
        sub.add_parser(c).add_argument("mod")
    a = ap.parse_args(argv)
    if a.cmd == "draft":
        p = os.path.join(a.root, rel_path(a.mod))
        if os.path.exists(p):
            print("REFUSED: %s exists; edit it (draft never writes over a page)" % rel_path(a.mod))
            return 1
        lb, err = _json(a.root, a.mod, LOCKED)
        if not isinstance(lb, dict) or not isinstance(lb.get("ids"), list):
            print("COULD NOT LOOK: the locked bars could not be read (%s)" % (err or "no ids list"))
            return 2
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(draft_text(a.mod, lb.get("version"), lb["ids"]))
        print("WROTE %s: the frame for %d locked bars; fill it, then `live_plan.py check %s`" % (
            rel_path(a.mod), len(lb["ids"]), a.mod))
        return 0
    r = read(a.root, a.mod)
    print("%s live plan %s: %s" % (r["state"], a.mod, "; ".join(r["why"])))
    if r["state"] != OK:
        print("path to pass: %s" % r["path"])
    return {OK: 0, REFUSED: 1}.get(r["state"], 2)


if __name__ == "__main__":
    sys.exit(main())
