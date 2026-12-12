#!/usr/bin/env python3
"""Selftest for run_mutation.py's pure helpers: function spans, line sharding, the synthetic patch, LPT planning,
the testq gate, the flaky filter and the per-target "what changed since its last complete run" logic.
Stdlib only (mutmut is not imported: mutant_lines is the one helper that needs it). MUTANTS_HUNT_ON_IDLE_STEVE."""
import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_mutation as M  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


SRC = '''import os

X = 1


def outer(a):
    def inner(b):
        return b + 1
    return inner(a)


class K:
    @staticmethod
    def m(self):
        return 2
'''


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # a zombie still answers kill(0); read its state
    if os.path.exists("/proc"):
        try:
            return open("/proc/%d/stat" % pid).read().split(")")[-1].split()[0] != "Z"
        except OSError:
            return False
    import subprocess
    st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(st) and not st.startswith("Z")


def guard_checks():
    """The testing-sim pilot MEASURED mutmut 2.5.1 leaving mutated source and live test processes behind an outer
    timeout: a timeout must kill the whole group, a SIGKILLed runner's group must be reapable, and a mutated
    module must be detected and restored from HEAD."""
    import subprocess
    check(alive(os.getpid()), "alive: reports this process live (not blind on non-/proc hosts)")
    with tempfile.TemporaryDirectory() as td:
        pidf = os.path.join(td, "grandchild.pid")
        t = time.time()
        rc, _ = M.run_group(["sh", "-c", "sleep 60 & echo $! > %s; wait" % pidf], 1.0,
                            stdout=subprocess.DEVNULL)
        gc = int(open(pidf).read())
        time.sleep(0.2)
        check(rc is None and time.time() - t < 10, "run_group: a timeout returns None promptly")
        check(not alive(gc), "run_group: a timeout kills the grandchild too (the whole group)")

        pg = os.path.join(td, ".mut-pgid")
        pidf2 = os.path.join(td, "grandchild_reap.pid")
        p = subprocess.Popen(["sh", "-c", "sleep 60 & echo $! > %s; wait" % pidf2], start_new_session=True)
        open(pg, "w").write(str(p.pid))
        for _ in range(50):
            if os.path.exists(pidf2) and open(pidf2).read().strip():
                break
            time.sleep(0.05)
        gc = int(open(pidf2).read())
        check(alive(gc), "reap_stale: grandchild is live before reaping")
        check(M.reap_stale(pg) and not os.path.exists(pg), "reap_stale: kills a recorded group and clears the file")
        p.wait()
        time.sleep(0.2)
        check(not alive(gc), "reap_stale: the recorded group's grandchild is gone")
        check(not M.reap_stale(pg), "reap_stale: no file -> nothing to reap")

        rep = os.path.join(td, "repo")
        os.makedirs(rep)
        git = ["git", "-C", rep, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "init", "-q", rep], check=True)
        open(os.path.join(rep, "m.py"), "w").write("X = 1\n")
        subprocess.run(git + ["add", "m.py"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "m"], check=True)
        check(M.source_guard("m.py", rep) == "clean", "source_guard: untouched module -> clean")
        open(os.path.join(rep, "m.py"), "w").write("X = 2\n")
        check(M.source_guard("m.py", rep) == "restored", "source_guard: a leftover mutant is restored from HEAD")
        check(open(os.path.join(rep, "m.py")).read() == "X = 1\n", "source_guard: restored bytes are HEAD's")


def gate_checks():
    """The approved mutation rule (TESTING_POLICY_DESIGN_RIGHT_TOOL_RIGHT_TIME): a FULL run needs the module's logic
    unchanged for mutation.full_min_stable_days and the module review-CLEAN; evolving code gets a changed-functions
    run at most; the TARGETS map must hold every selftest that imports the module."""
    import subprocess
    pol = M.policy()
    # a range, not the owner's number (RIMMANDRAKE_PIN_TUNABLES_OUT_OF_SELFTESTS)
    check(pol["stable_days"] >= 1 and pol["need_clean"] is True, "policy: read from testing_policy.json, sane (%s)" % pol)

    # logic signature: docstrings and comments are not logic, a changed expression is
    a = 'def f(x):\n    """doc"""\n    return x + 1\n'
    check(M.logic_sig(a) == M.logic_sig('def f(x):\n    """other doc"""\n    # note\n    return x + 1\n'),
          "logic_sig: a docstring/comment edit is not a logic change")
    check(M.logic_sig(a) != M.logic_sig('def f(x):\n    """doc"""\n    return x + 2\n'),
          "logic_sig: a changed constant is a logic change")
    check(M.logic_sig(None) is None and M.logic_sig("def (:\n") is None, "logic_sig: missing/unparsable -> None")

    # the pure gate
    b = M.full_run_blockers(["a", "b", "c", "d"], {"a": 5.0, "b": 0.5, "c": None, "d": 9.0},
                            {"a": True, "b": True, "c": True, "d": False}, 3, True)
    check("a" not in b, "gate: stable 5 d + CLEAN -> allowed")
    check(any("changed" in r for r in b.get("b", [])), "gate: logic changed 0.5 d ago -> blocked (%s)" % b.get("b"))
    check(any("UNMEASURED" in r for r in b.get("c", [])), "gate: unknown logic age -> blocked, never allowed")
    check(any("CLEAN" in r for r in b.get("d", [])), "gate: not review-CLEAN -> blocked")
    check(M.full_run_blockers(["d"], {"d": 9.0}, {"d": False}, 3, False) == {}, "gate: need_clean off -> CLEAN ignored")

    # logic age from a real git history: a docstring-only commit does not reset the clock
    with tempfile.TemporaryDirectory() as td:
        def g(*args, env=None):
            return subprocess.run(["git"] + list(args), cwd=td, check=True, capture_output=True, text=True,
                                  env=dict(os.environ, **(env or {}))).stdout
        g("init", "-q")
        g("config", "user.email", "t@t")
        g("config", "user.name", "t")
        g("config", "commit.gpgsign", "false")
        p = os.path.join(td, "m.py")
        old = str(int(time.time()) - 10 * 86400)
        open(p, "w").write(a)
        g("add", "m.py")
        g("commit", "-q", "-m", "one", env={"GIT_COMMITTER_DATE": old + " +0000", "GIT_AUTHOR_DATE": old + " +0000"})
        open(p, "w").write(a.replace("doc", "better doc"))
        g("commit", "-qam", "doc only")
        age = M.logic_age_days("m.py", td)
        check(age is not None and age > 9.5, "logic_age_days: a docstring-only commit keeps the 10-day age (%s)" % age)
        open(p, "w").write(a.replace("x + 1", "x + 3"))
        g("commit", "-qam", "logic")
        age = M.logic_age_days("m.py", td)
        check(age is not None and age < 0.1, "logic_age_days: a logic commit resets it to ~0 (%s)" % age)
        # an unparseable file has no logic signature: two different broken versions must read as a change, not as equal
        open(p, "w").write("def (:\n")
        g("commit", "-qam", "broken one", env={"GIT_COMMITTER_DATE": old + " +0000", "GIT_AUTHOR_DATE": old + " +0000"})
        open(p, "w").write("def (:\n  x\n")
        g("commit", "-qam", "broken two")
        age = M.logic_age_days("m.py", td)
        check(age is not None and age < 0.1, "logic_age_days: an edit between two unparseable versions is a change (%s)" % age)
        check(M.logic_age_days("nope.py", td) is None, "logic_age_days: an untracked path -> None (UNMEASURED)")

    # policy(): refuses values that would let the gate pass by accident; a path outside rimflow/ still loads
    import json as _j
    with tempfile.TemporaryDirectory() as td:
        def pol_with(**over):
            d = _j.load(open(M.POLICY_JSON))
            for k, v in over.items():
                d["params"]["mutation." + k]["value"] = v
            q = os.path.join(td, "p.json")
            _j.dump(d, open(q, "w"))
            return q
        check(M.policy(pol_with(full_min_stable_days=3))["stable_days"] == 3, "policy: loads from a path outside rimflow/")
        # full_min_stable_days lives in the control store (testing_policy.json store_setting): a bad value is refused
        # at its write by the store's declaration, so it never reaches the gate.
        M._testing_policy()
        import control_settings as CS
        for label, v in (("NaN stable days", float("nan")), ("negative stable days", -1)):
            try:
                CS.set_values({"testing.mutation.full_min_stable_days": v}, "selftest: a bad stable-days value")
                check(False, "policy: %s is refused" % label)
            except Exception:
                check(True, "policy: %s is refused" % label)
        # --workers absent: the launch takes the store's testing.mutation.workers (item
        # RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK; run_mutation held its own 6 until 2026-12-11)
        before = CS.setting("testing.mutation.workers")
        try:
            CS.set_values({"testing.mutation.workers": 4}, "selftest: the launch reads the store's workers")
            check(M.store_workers() == 4, "store_workers: a set of testing.mutation.workers moves the launch")
            CS.set_values({"testing.mutation.workers": 0}, "selftest: zero workers")
            try:
                M.store_workers()
                check(False, "store_workers: zero workers is refused")
            except ValueError:
                check(True, "store_workers: zero workers is refused")
        finally:
            CS.set_values({"testing.mutation.workers": before}, "selftest: put workers back")
        for label, over in (("non-bool review flag", {"full_requires_review_clean": "false"}),
                            ("unknown evolving scope", {"evolving_scope": "sometimes"})):
            try:
                M.policy(pol_with(**over))
                check(False, "policy: %s is refused" % label)
            except Exception:
                check(True, "policy: %s is refused" % label)
        check(M.policy(pol_with(evolving_scope="none"))["evolving"] == "none", "policy: evolving_scope is read")

    # changed-functions scope
    src = SRC.split("\n")
    spans = M.func_spans(SRC)
    diff = "@@ -8,1 +8,1 @@\n-        return b\n+        return b + 1\n@@ -14,0 +15,1 @@\n+        return 2\n"
    fn = M.changed_funcs(diff, spans)
    check(fn == {"outer.inner", "K.m"}, "changed_funcs: hunks map to their innermost functions (%s)" % sorted(fn))
    w = {8: 3, 9: 2, 15: 4, 3: 1}
    check(M.scope_weights(w, spans, fn) == {8: 3, 15: 4}, "scope_weights: keeps only mutants inside changed functions")
    check(M.changed_funcs("", spans) == set(), "changed_funcs: no diff -> nothing in scope")
    _ = src

    # launch refuses a blocked explicit full run unless --override-why; --changed skips blocked targets
    ok, skip, refuse = M.apply_gate(["a", "b"], {"b": ["logic changed 0.5 d ago"]}, changed=False, override_why=None)
    check(refuse and ok == [], "apply_gate: an explicit full run with a blocked target is refused outright")
    ok, skip, refuse = M.apply_gate(["a", "b"], {"b": ["x"]}, changed=True, override_why=None)
    check(not refuse and ok == ["a"] and skip == ["b"], "apply_gate: --changed/nightly launches only eligible targets")
    ok, skip, refuse = M.apply_gate(["a", "b"], {"b": ["x"]}, changed=False, override_why="owner asked for a baseline")
    check(not refuse and ok == ["a", "b"], "apply_gate: --override-why lets the blocked target run")
    ok, skip, refuse = M.apply_gate(["a", "b"], {"b": ["x"]}, changed=False, override_why="  ")
    check(refuse, "apply_gate: a blank --override-why is no override")

    # cmd_launch end to end with git and the gate stubbed: a refused full run creates nothing and exits 2
    calls = []
    real = (M.sh, M.gate_full, M.mutant_lines)
    try:
        M.sh = lambda argv, cwd=None, check=True, timeout=600: calls.append(argv) or "deadbeef\n"
        M.gate_full = lambda names, repo: {"dispatcher": ["logic changed 0.2 d ago (< 3 d stable)"]}
        M.mutant_lines = lambda path: (_ for _ in ()).throw(AssertionError("sharding reached"))
        ns = argparse.Namespace(changed=False, targets="dispatcher", scope="full", since=None, override_why=None,
                                workers=1, max_shards=1, unit_quota="1%", slice_quota="1%", gate_phases="",
                                baseline_s="{}", run="t", shard_timeout_h=1.0)
        rc = M.cmd_launch(ns)
        check(rc == 2 and not any(c[:1] == ["systemd-run"] for c in calls),
              "cmd_launch: a blocked explicit full run exits 2 before any shard or unit (rc=%s)" % rc)
        ns.changed, ns.targets = True, None
        M.due_targets = (lambda real_due: (lambda shas, changed: ["dispatcher"]))(M.due_targets)
        rc = M.cmd_launch(ns)
        check(rc == 0, "cmd_launch: nightly/--changed with every due target blocked launches nothing, exit 0")
        ns.changed, ns.targets, ns.scope = False, "dispatcher", "changed-functions"
        check(M.cmd_launch(ns) == 2, "cmd_launch: --scope changed-functions without --since is refused")
        ns.since = "abc"
        M.policy = lambda path=None: {"stable_days": 3.0, "need_clean": True, "bar": 0.85, "evolving": "none"}
        check(M.cmd_launch(ns) == 2, "cmd_launch: evolving_scope none refuses a scoped run")

        # cmd_nightly forwards shard_timeout_h to cmd_launch and writes worker jobs without crashing
        with tempfile.TemporaryDirectory() as td:
            M.BASE = td
            M.BASE_CLONE = os.path.join(td, "clone")
            mod_rel = M.TARGETS["dispatcher"][0]
            mod_abs = os.path.join(M.BASE_CLONE, mod_rel)
            os.makedirs(os.path.dirname(mod_abs), exist_ok=True)
            open(mod_abs, "w").write("X = 1\nY = 2\n")
            M.active_units = lambda: []
            M.gate_full = lambda names, repo: {}
            M.due_targets = lambda shas, changed: ["dispatcher"]
            M.mutant_lines = lambda path: {1: 2, 2: 2}
            M.prepare_clone = lambda dst, sha, target="": os.makedirs(dst, exist_ok=True)
            calls.clear()
            n_ns = argparse.Namespace(workers=1, max_shards=1, unit_quota="50%", slice_quota="100%",
                                      gate_phases="", shard_timeout_h=2.0, baseline_s='{"dispatcher": 1.0}')
            try:
                rc = M.cmd_nightly(n_ns)
                err = None
            except Exception as e:  # noqa: BLE001
                rc, err = -1, repr(e)
            sroot = os.path.join(td, "shards")
            runs = os.listdir(sroot) if os.path.isdir(sroot) else []
            jobs = json.load(open(os.path.join(sroot, runs[0], "worker-0.json"))) if runs and os.path.exists(
                os.path.join(sroot, runs[0], "worker-0.json")) else []
            check(rc == 0 and err is None and jobs and jobs[0].get("shard_timeout_s") == 7200.0
                  and any(c[:1] == ["systemd-run"] for c in calls),
                  "cmd_nightly: forwards shard_timeout_h to cmd_launch and launches workers (rc=%s err=%s)" % (rc, err))
            M.BASE = os.path.join(td, "zero-cost")
            n_ns.baseline_s = '{"dispatcher": 0.0}'
            try:
                rc_zero = M.cmd_nightly(n_ns)
            except ZeroDivisionError:
                rc_zero = 1
            check(rc_zero == 0, "cmd_nightly: zero total estimated cost still plans the run")

        # cmd_collect treats SOURCE_DIRTY as a terminal shard state: marks run collected and updates only clean targets
        with tempfile.TemporaryDirectory() as td:
            M.BASE = td
            os.environ["MUTATION_RESULTS"] = os.path.join(td, "results")
            rdir = os.path.join(td, "shards", "20261202T000000")
            os.makedirs(os.path.join(rdir, "known_results-0"))
            os.makedirs(os.path.join(rdir, "dispatcher-0"))
            json.dump({"run": "20261202T000000", "sha": "abcdef1234567890", "scope": "full"},
                      open(os.path.join(rdir, "run.json"), "w"))
            json.dump({"target": "known_results", "shard": 0, "state": "done", "started": 1.0, "ended": 2.0},
                      open(os.path.join(rdir, "known_results-0", "shard_state.json"), "w"))
            json.dump([{"id": 1, "status": "killed", "line": 1, "func": "f", "source": "x"}],
                      open(os.path.join(rdir, "known_results-0", "mutants.json"), "w"))
            json.dump({"target": "dispatcher", "shard": 0, "state": "SOURCE_DIRTY", "started": 1.0, "ended": 2.0},
                      open(os.path.join(rdir, "dispatcher-0", "shard_state.json"), "w"))
            timed_out = Path(rdir) / "close_evidence-0"
            timed_out.mkdir()
            (timed_out / "shard_state.json").write_text(json.dumps({
                "target": "close_evidence", "shard": 0, "state": "done", "shard_timed_out": True,
            }))
            (timed_out / "mutants.json").write_text(json.dumps([
                {"status": "killed"}, {"status": "untested"},
            ]))
            M.cmd_collect(argparse.Namespace(run="20261202T000000", copy_to=None))
            collected = os.path.exists(os.path.join(rdir, "collected"))
            last = M.read_last() or {}
            tgs = last.get("targets", {})
            summary = json.loads((Path(M.results_dir()) / "20261202T000000" / "summary.json").read_text())
            partial = summary["modules"]["close_evidence"]
            check("close_evidence" not in tgs and partial["killed"] == 1 and partial["untested"] == 1,
                  "cmd_collect: keeps timed-out shard results and leaves the target due (targets=%s)" % sorted(tgs))
            os.environ.pop("MUTATION_RESULTS", None)
            check(collected and "known_results" in tgs and "dispatcher" not in tgs,
                  "cmd_collect: SOURCE_DIRTY is terminal (writes collected, updates clean targets only; collected=%s tgs=%s)"
                  % (collected, sorted(tgs)))
    finally:
        M.sh, M.gate_full, M.mutant_lines = real
        import importlib
        importlib.reload(M)

    # TARGETS completeness: every selftest that imports a target module directly reaches its mutants -- the hand list
    # or tests_for's auto-wiring (a new importer must not turn the nightly red: NIGHTLY_COP_FIX_RED_YWAYLS_DPFF)
    gaps = {}
    for n, miss in M.audit_targets(M.REPO).items():
        eff = set(M.tests_for(n, M.REPO))
        rem = [t for t in miss if t not in eff]
        if rem:
            gaps[n] = rem
    check(gaps == {}, "audit_targets: every selftest that imports a target module is in its effective list (%s)" % gaps)
    with tempfile.TemporaryDirectory() as td:
        d = os.path.join(td, "src", "RimMandrake", "rimflow")
        os.makedirs(d)
        open(os.path.join(d, "selftest_extra.py"), "w").write("import os\nimport dispatcher as D\n")
        check("src/RimMandrake/rimflow/selftest_extra.py" in M.audit_targets(td).get("dispatcher", []),
              "audit_targets: sanity probe - a planted importing selftest is reported")


def sqlite_checks():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shard = root / "shards" / "fixture" / "dispatcher-0"
        source = shard / M.TARGETS["dispatcher"][0]
        source.parent.mkdir(parents=True)
        source.write_text("x = 1\n", encoding="utf-8")
        (shard / ".mutmut-cache").touch()
        db = Mock()
        db.execute.side_effect = M.sqlite3.OperationalError("fixture unavailable")
        with patch.object(M.sqlite3, "connect", return_value=db):
            try:
                M.export_shard(shard, "dispatcher")
            except M.sqlite3.OperationalError:
                check(db.close.call_count == 1, "export_shard closes sqlite on a failed query")
            else:
                check(False, "export_shard reports sqlite query failure")
            db.reset_mock()
            with patch.object(M, "BASE", tmp):
                rc = M.cmd_status(argparse.Namespace(run="fixture"))
            check(rc == 0 and db.close.call_count == 1, "cmd_status closes sqlite even on a failed query")


def main():
    sp = M.func_spans(SRC)
    check(M.func_of(sp, 8) == "outer.inner", "func_of: a line in a nested def names the innermost (%s)"
          % M.func_of(sp, 8))
    check(M.func_of(sp, 9) == "outer", "func_of: a line after the nested def belongs to the outer")
    check(M.func_of(sp, 15) == "K.m", "func_of: a method is Class.method")
    check(M.func_of(sp, 13) == "K.m", "func_of: a decorator line belongs to its def")
    check(M.func_of(sp, 3) == "<module>", "func_of: a module-level line is <module>")

    w = {1: 5, 2: 5, 3: 5, 4: 5, 10: 20}
    g = M.split_lines(w, 2)
    check(len(g) == 2 and sorted(x for grp in g for x in grp) == sorted(w), "split_lines: 2 groups, every line once")
    check(all(grp == sorted(grp) for grp in g) and g[0][-1] < g[1][0], "split_lines: groups are contiguous runs")
    check([sum(w[x] for x in grp) for grp in g] == [20, 20], "split_lines: equal weight halves")
    check(M.split_lines(w, 99) and len(M.split_lines(w, 99)) <= len(w), "split_lines: never more groups than lines")
    check(M.split_lines({}, 3) == [[]], "split_lines: no lines -> one empty group")
    check(len(M.split_lines({7: 1}, 4)) == 1, "split_lines: one line -> one group")

    src_lines = SRC.split("\n")
    pt = M.patch_text("a/b.py", src_lines, [8, 3])
    want = "--- a/b.py\n+++ a/b.py\n@@ -0,0 +3,1 @@\n+X = 1\n@@ -0,0 +8,1 @@\n+        return b + 1\n"
    check(pt == want, "patch_text: sorted one-line added hunks carrying the source text")

    bins = M.plan_costs([("a", 10), ("b", 6), ("c", 5), ("d", 4)], 2)
    check(bins == [["a", "d"], ["b", "c"]], "plan_costs: greedy LPT, largest first onto the lightest bin (%s)" % bins)
    check(len(M.plan_costs([("a", 1)], 4)) == 1, "plan_costs: empty bins are dropped")

    with tempfile.TemporaryDirectory() as td:
        check(not M.gate_blocked(td, ["load"]), "gate: no testq state -> not blocked")
        os.makedirs(os.path.join(td, "attempts", "A1"))
        open(os.path.join(td, "current"), "w").write("A1\n")
        stp = os.path.join(td, "attempts", "A1", "state.json")
        json.dump({"phase": "load"}, open(stp, "w"))
        check(M.gate_blocked(td, ["load"]), "gate: live attempt in a gated phase blocks")
        check(not M.gate_blocked(td, ["run"]), "gate: a phase not gated does not block")
        check(not M.gate_blocked(td, []), "gate: no phases (the default) never blocks")
        old = time.time() - 1000
        os.utime(stp, (old, old))
        check(not M.gate_blocked(td, ["load"]), "gate: a state untouched for 15 min is stale, not blocking")
        os.utime(stp, None)
        open(os.path.join(td, "attempts", "A1", "result.json"), "w").write("{}")
        check(not M.gate_blocked(td, ["load"]), "gate: a finished attempt (result.json) does not block")

    fl = ("B1 procs_of x",)
    check(M.only_flaky("ok    a\nFAIL  B1 procs_of x\n", fl), "only_flaky: only the known flaky FAIL -> tolerated")
    check(not M.only_flaky("FAIL  B1 procs_of x\nFAIL  other\n", fl), "only_flaky: any other FAIL -> real failure")
    check(not M.only_flaky("Traceback ...\n", fl), "only_flaky: a crash with no FAIL line is never tolerated")
    check(not M.only_flaky("FAIL  B1 procs_of x\n", ()), "only_flaky: no flaky list -> nothing tolerated")

    names = list(M.TARGETS)
    check(M.last_shas(None) == {}, "last_shas: no last run -> nothing done")
    check(M.last_shas({"sha": "s1"}) == {n: "s1" for n in names}, "last_shas: the old one-sha form covers all")
    check(M.last_shas({"targets": {"delegated_digest": {"sha": "s2"}}}) == {"delegated_digest": "s2"}, "last_shas: per-target form")
    calls = []

    def changed(since):
        calls.append(since)
        return {"s1": ["dispatcher"], "s2": []}[since]
    shas = {n: "s1" for n in names}
    shas["delegated_digest"] = "s2"
    shas.pop("close_evidence")
    due = M.due_targets(shas, changed)
    check(due == [n for n in names if n in ("close_evidence", "dispatcher")],
          "due_targets: never-run + changed-since-its-own-sha, in TARGETS order (%s)" % due)
    check(sorted(calls) == ["s1", "s2"], "due_targets: one git diff per distinct sha")
    check(M.due_targets({n: "s2" for n in names}, changed) == [], "due_targets: nothing changed -> nothing due")

    guard_checks()
    gate_checks()
    sqlite_checks()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
