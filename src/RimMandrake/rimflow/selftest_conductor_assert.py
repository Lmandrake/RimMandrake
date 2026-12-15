#!/usr/bin/env python3
"""selftest_conductor_assert.py: one test per promise of design/specs/2026-12-10-conductor-asserts-passed-checks/
boundary.md (item RIMMANDRAKE_BUILD_CONDUCTOR_ASSERTS_PASSED_CHECKS_PASS_AGAIN). Each test builds a throwaway git
repository with one mod and READS what the real code answers or writes: conductor_assert.py, the in-game row feed, the
visit exit, walk_owed, the certificate and its rerun, the blind cycle exit and the report cards. walk_owed's last-visit
exit is stubbed where noted (it reads the walk machine's folders), as selftest_walk_owes_checks.py does. Offline: no
game, bridge, claude, unit or landing is touched.

Red on the parent (b4 this item, measured 2026-12-10): conductor_assert.py absent; with only the tool added and the
readers as they were, walk_owed still owed the asserted checks, the visit still ran them, the certificate refused the
asserted decider, the rerun ran it, and read_exit read the cycle not met."""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
TMP = tempfile.mkdtemp(prefix="conductor_assert_")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
for _k, _v in (("RM_MATURATION_DISPATCH_DIR", "_dispatch"), ("RM_DISPATCHER_STATE", "_dispatcher"),
               ("RM_REFUSAL_DIR", "_refusals"), ("RM_OPS_WATCH_DIR", "_ops")):
    os.environ[_k] = os.path.join(TMP, _v)      # never a live store
os.environ["RM_STAGE_LAND"] = "0"
for _k in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN"):
    os.environ.pop(_k, None)
import maturation as M              # noqa: E402
import build_match as BM            # noqa: E402
import conductor_assert as CA       # noqa: E402
import judge_certificate as JC      # noqa: E402
import report_cards as RC           # noqa: E402

MOD, VER = "AssertMod", "0.1.0"
CHECKS = ("sc_a", "sc_b", "sc_c")
IDENT = {"mod_hash": "h1", "game_build": "1.6.4871 rev590", "active_mods": ["ludeon.rimworld"], "tier": "assertmod"}
IN = {"from": "blind_challenge", "to": "in_game", "at": "2026-12-01T10:00:00-08:00", "by": "BENCH"}
OUT = {"from": "in_game", "to": "pre_human", "at": "2026-12-02T10:00:00-08:00", "by": "BENCH"}
BACK = {"from": "pre_human", "to": "in_game", "at": "2026-12-03T10:00:00-08:00", "by": "BENCH"}
CONDUCTOR = {"AGENT_SEAT": "BENCH"}                     # the Conductor window: seat BENCH, no RM_ROLE_UNIT
SRC = "src/RimMandrake/%s" % MOD


def good_row(check, sha, **kw):
    r = dict({"test": check, "verdict": "PASS", "outcome": "SUCCESS", "game": "ArchSmall", "mod_sha": sha,
              "command": "python3 %s/validation.py %s" % (SRC, check), "evidence": "Transient/x.log",
              "site_checked": True, "site": {"check": "the site read clean"}, "held": [], "at": "2026-12-01T12:00:00-08:00"},
             **IDENT)
    r.update(kw)
    return r


class Tree(object):
    """A mod whose visit 1 passed every check on c0; c1 changes the C# every in-game check reads (A.cs) and the file the
    offline decider reads (B.cs)."""

    def __init__(self, stage="pre_human", moves=(IN, OUT), cards=None, cycle=False):
        self.root = tempfile.mkdtemp(prefix="r_", dir=TMP)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "selftest@example.invalid")
        self.git("config", "user.name", "selftest")
        self.tests = {t: {"id": t, "kind": "live_minimal", "stage": "6", "tier": "assertmod",
                          "file": "%s/validation.py" % SRC, "entry": t, "reads": ["%s/Source/A.cs" % SRC]}
                      for t in CHECKS}
        for t in ("T_off", "T_two"):
            self.tests[t] = {"id": t, "kind": "offline", "stage": "4-5", "file": "%s/%s.py" % (SRC, t),
                             "command": "python3 %s/%s.py" % (SRC, t), "reads": ["%s/Source/B.cs" % SRC]}
        self.bars = [{"id": "bar_off", "proves_at": "4-5", "decides": ["T_off", "T_two"],
                      "offline_decides": ["T_off", "T_two"]},
                     {"id": "bar_live", "proves_at": "6", "decides": list(CHECKS)}]
        self.put("%s/validation.py" % SRC, "".join("def %s():\n    return 1\n" % t for t in CHECKS))
        for t in ("T_off", "T_two"):
            self.put("%s/%s.py" % (SRC, t), "print('ok')\n")
        self.put("%s/Source/A.cs" % SRC, "class A { int v = 0; }\n")
        self.put("%s/Source/B.cs" % SRC, "class B { int v = 0; }\n")
        self.put(self.c("version/VERSION.json"), json.dumps({"version": VER}))
        self.put(self.c("journal.md"), "# j\n\n- **Stage now:** x.\n- **Waiting on:** x.\n- **Next:** x.\n")
        self.put("infrastructure/state/ledger/events/OWNER.jsonl", "")
        rec = {"mod": MOD, "version": VER, "stage": stage, "pre_human_arrivals": 1,
               "cycles": {"visit": 1 if cycle else 0, "total": 1 if cycle else 0}, "moves": list(moves)}
        if cards:
            rec["cards"] = cards
        self.put(self.c("version/stage_record.json"), json.dumps(rec))
        self.table()
        if cycle:
            self.put(self.c("version/blind_challenge/cycle_1/notes.md"), "a cycle in progress\n")
        self.c0 = self.commit("base")
        self.visit_rows(1, {t: good_row(t, self.c0) for t in CHECKS})
        self.stamp("T_off")
        self.stamp("T_two")
        self.commit("visit 1 passed every check on the base")
        self.put("%s/Source/A.cs" % SRC, "class A { int v = 1; }\n")
        self.put("%s/Source/B.cs" % SRC, "class B { int v = 1; }\n")
        self.c1 = self.commit("the small repair")

    def c(self, p):
        return "design/concepts/%s/%s" % (MOD, p)

    def git(self, *a):
        return subprocess.run(["git", "-C", self.root] + list(a), capture_output=True, text=True, timeout=60,
                              check=True).stdout.strip()

    def put(self, rel, text):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)

    def table(self):
        self.put(self.c("version/test_table.json"), json.dumps({"version": VER, "tests": self.tests, "bars": self.bars},
                                                               indent=1))

    def tt(self):
        return json.load(open(os.path.join(self.root, self.c("version/test_table.json"))))

    def stamp(self, t, rc=0):
        tt = self.tt()
        tt["tests"][t]["runs_today"] = {"ran": True, "rc": rc, "result": "PASS" if rc == 0 else "FAIL", "last": "ok",
                                        "at": "2026-12-01T20:00:00Z", "build": JC.test_build(self.root, tt["tests"][t]),
                                        "command": tt["tests"][t]["command"]}
        self.tests = tt["tests"]
        self.table()

    def visit_rows(self, n, rows, append=False):
        p = self.c("version/in_game/visit_%d/rows.jsonl" % n)
        full = os.path.join(self.root, p)
        was = open(full).read() if append and os.path.exists(full) else ""
        self.put(p, was + "".join(json.dumps(r) + "\n" for r in rows.values()))

    def commit(self, msg):
        self.git("add", "-A", ".")
        self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def assert_(self, **kw):
        said = []
        kw.setdefault("why", "the selftest's reason")
        kw.setdefault("env", CONDUCTOR)
        kw.setdefault("ledger", None)
        rc = CA.assert_pass(self.root, MOD, out=said.append, **kw)
        return rc, said

    def record(self):
        rows, why = CA.read_rows(self.root, MOD)
        return rows


class Exit(object):
    """Stubs walk_owed's read of the last visit's exit (it reads the walk machine's folders): every check reruns."""

    def __init__(self, rerun=CHECKS):
        self.v = {"state": "not_met", "why": [], "visit": 1, "build_match": {
            "rerun": list(rerun), "walk_why": [], "rows": {t: {"counts": False, "why": "the change touches it",
                                                               "relation": "touched"} for t in rerun}}}

    def __enter__(self):
        self.real = M.read_ingame_exit
        M.read_ingame_exit = lambda *a, **k: self.v

    def __exit__(self, *a):
        M.read_ingame_exit = self.real


def owed(tr):
    with Exit():
        return sorted(M.walk_owed(tr.root, MOD)["owed"])


# ---- the command ---------------------------------------------------------------------------------------------------

def t_an_asserted_row_names_its_evidence():
    tr = Tree()
    rc, said = tr.assert_(checks=["sc_a", "T_off"])
    rows = tr.record()
    a = {r["check"]: r for r in rows}
    need = ("mod", "version", "check", "kind", "identity", "carried_from", "newer_fail", "by", "ruling", "why", "at")
    ok = rc == 0 and len(rows) == 2 and all(all(k in r for k in need) for r in rows) and \
        a["sc_a"]["kind"] == "in_game" and a["sc_a"]["identity"]["commit"] == tr.c1 and \
        a["sc_a"]["carried_from"]["build"] == tr.c0 and "visit_1/rows.jsonl" in a["sc_a"]["carried_from"]["where"] and \
        a["sc_a"]["by"] == "CONDUCTOR" and a["sc_a"]["mod"] == MOD and a["sc_a"]["version"] == VER and \
        CA.RULING in a["sc_a"]["ruling"] and a["sc_a"]["row"]["mod_sha"] == tr.c1 and \
        a["T_off"]["kind"] == "offline" and a["T_off"]["identity"]["build"] == JC.test_build(tr.root, tr.tests["T_off"]) \
        and "runs_today" in a["T_off"]["carried_from"]["where"]
    shown = [x for x in said if x.startswith("ASSERT in_game sc_a")]
    ok = ok and shown and tr.c0 in shown[0] and "visit_1/rows.jsonl" in shown[0] and "2026-12-01" in shown[0]
    return bool(ok), (rc, said, rows)


def t_a_check_with_no_pass_is_refused_its_neighbours_asserted():
    tr = Tree()
    tr.visit_rows(1, {t: good_row(t, tr.c0) if t != "sc_b" else good_row(
        "sc_b", tr.c0, verdict="FAIL", outcome="MOD FAILURE", **{"class": "MOD"}) for t in CHECKS})
    tr.commit("sc_b only failed")
    rc, said = tr.assert_(checks=["sc_a", "sc_b", "sc_c", "no_such"])
    got = sorted(r["check"] for r in tr.record())
    refused = [x for x in said if x.startswith("REFUSED")]
    ok = rc == 1 and got == ["sc_a", "sc_c"] and any("sc_b" in x and "visit_<N>/rows.jsonl" in x for x in refused) \
        and any("no_such" in x for x in refused)
    return ok, (rc, got, said)


def t_a_newer_fail_is_asserted_and_shown():
    tr = Tree()
    tr.visit_rows(1, {"sc_c": good_row("sc_c", tr.c1, verdict="FAIL", outcome="MOD FAILURE",
                                       at="2026-12-02T09:00:00-08:00", **{"class": "MOD"})}, append=True)
    tr.commit("sc_c failed after its pass")
    rc, said = tr.assert_(checks=["sc_c"])
    r = (tr.record() or [{}])[0]
    nf = r.get("newer_fail") or {}
    ok = rc == 0 and nf.get("verdict") == "FAIL" and nf.get("build") == tr.c1 and \
        r["carried_from"]["build"] == tr.c0 and any("OVERRULES a newer FAIL" in x for x in said)
    return ok, (rc, said, r)


def t_a_dry_run_writes_nothing():
    tr = Tree()
    calls = []
    rc, said = tr.assert_(checks=["sc_a", "nope"], dry_run=True, ledger=lambda *a: calls.append(a) or (True, "x"))
    ok = rc == 1 and not os.path.exists(CA.record_path(tr.root, MOD)) and not calls and \
        any(x.startswith("DRY RUN, nothing written: ASSERT in_game sc_a") for x in said) and \
        any(x.startswith("DRY RUN, nothing written: REFUSED nope") for x in said)
    return ok, (rc, said)


def t_only_the_conductor_or_its_order_asserts():
    out = {}
    tr = Tree()
    run = {"RM_ROLE_UNIT": "rm-detached-bench-probe-1", "AGENT_SEAT": "BENCH"}
    out["launched, no order"] = tr.assert_(checks=["sc_a"], env=run, order_fn=lambda m, e: None)[0] == 2 and \
        not os.path.exists(CA.record_path(tr.root, MOD))
    out["another seat"] = tr.assert_(checks=["sc_a"], env={"AGENT_SEAT": "FOUNDRY"})[0] == 2 and \
        not os.path.exists(CA.record_path(tr.root, MOD))
    # a plain Conductor launch carries a launch order (auto) for its own ./tweak and fresh read only: it is no order to
    # assert (line RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E; red on the parent: rc 0, written)
    out["launched with only its launch order"] = tr.assert_(
        checks=["sc_a"], env=run, order_fn=lambda m, e: {"why": "Conductor launch: x", "by": "conductor",
                                                         "auto": True})[0] == 2 and \
        not os.path.exists(CA.record_path(tr.root, MOD))
    out["launched with the Conductor's order"] = tr.assert_(
        checks=["sc_a"], env=run, order_fn=lambda m, e: {"why": "assert FlowWorks", "by": "conductor"})[0] == 0
    out["the Conductor window"] = tr.assert_(checks=["sc_b"], env=CONDUCTOR,
                                             order_fn=lambda m, e: 1 / 0)[0] == 0     # never asks for an order
    out["the owner"] = tr.assert_(checks=["sc_c"], env={"AGENT_SEAT": "OWNER"})[0] == 0
    out["three written"] = sorted(r["check"] for r in tr.record()) == ["sc_a", "sc_b", "sc_c"]
    import inspect
    out["no owner words asked"] = "owner_said" not in inspect.signature(CA.assert_pass).parameters and \
        "--owner-said" not in open(CA.__file__.replace(".pyc", ".py")).read()
    return all(out.values()), out


def t_the_act_is_a_ledger_event_for_the_digest():
    tr = Tree()
    seen = []

    def runner(cmd, **kw):
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "note %s -> noted\n" % CA.RULING_ITEM, "")
    rc, said = tr.assert_(checks=["sc_a"], ledger=lambda root, mod, rows, why: CA._ledger_note(root, mod, rows, why,
                                                                                               runner=runner))
    cmd = seen[0] if seen else []
    w = cmd[cmd.index("--why") + 1] if "--why" in cmd else ""
    ok = rc == 0 and len(seen) == 1 and cmd[cmd.index("--per-ruling") + 1] == CA.RULING_ITEM and \
        w.startswith("delegated:") and "the selftest's reason" in w and "sc_a" in w and "--owner-said" not in cmd and \
        any(x.startswith("LEDGER written") for x in said)
    return ok, (cmd, said)


def t_all_owed_takes_what_the_readers_owe():
    tr = Tree(stage="in_game", moves=(IN, OUT, BACK))           # visit 2 open, its driver owed
    run, _ = M.ingame_to_run(tr.root, MOD, 2, tr.tt())
    cert = JC.certify(tr.root, MOD)
    refused = sorted({r["test"] for r in cert["rows"] if r["status"] == "REFUSED" and r["clause"] == "ran_on_this_build"})
    rc, said = tr.assert_(all_owed_=True, kind="in_game", except_=["sc_c"])
    got = sorted(r["check"] for r in tr.record())
    rc2, said2 = tr.assert_(all_owed_=True, kind="offline", dry_run=True)
    off = sorted(x.split(" ASSERT offline ")[1].split(":")[0] for x in said2 if " ASSERT offline " in x)
    ok = sorted(run) == list(CHECKS) and got == ["sc_a", "sc_b"] and refused == ["T_off", "T_two"] and \
        off == ["T_off", "T_two"]
    pre_walk = Tree()
    with Exit(rerun=("sc_a", "sc_b")):
        walk = sorted(M.walk_owed(pre_walk.root, MOD)["owed"])
        walk_rc, walk_said = pre_walk.assert_(all_owed_=True, kind="in_game")
    walk_got = sorted(r["check"] for r in pre_walk.record())
    ok = ok and walk == ["sc_a", "sc_b"] and walk_rc == 0 and walk_got == walk
    return ok, (run, got, refused, off, said2, walk, walk_rc, walk_got, walk_said)


# ---- the in-game readers ---------------------------------------------------------------------------------------------

def t_an_asserted_ingame_check_is_not_owed_before_the_walk():
    tr = Tree()
    tr.put(tr.c("version/in_game/unrun.jsonl"), json.dumps({"item": "I", "check": "sc_a", "command": "run", "offline": "o",
                                                         "sha": tr.c1, "result": "UNRUN", "by": "BENCH",
                                                         "at": "2026-12-02T11:00:00-08:00"}) + "\n")
    tr.commit("an unrun row on the repair")
    before = owed(tr)
    unrun_before = [u["check"] for u in M.unrun_owed(tr.root, MOD)]
    tr.assert_(checks=["sc_a", "sc_b"])
    after = owed(tr)
    unrun_after = [u["check"] for u in M.unrun_owed(tr.root, MOD)]
    ok = before == list(CHECKS) and after == ["sc_c"] and unrun_before == ["sc_a"] and unrun_after == []
    return ok, (before, after, unrun_before, unrun_after)


def t_an_asserted_ingame_check_meets_the_visit():
    tr = Tree(stage="in_game", moves=(IN, OUT, BACK))           # visit 2 open, its driver owed
    tr.visit_rows(1, {"sc_c": good_row("sc_c", tr.c1, verdict="FAIL", outcome="MOD FAILURE",
                                       at="2026-12-02T09:00:00-08:00", **{"class": "MOD"})}, append=True)
    tr.commit("sc_c failed after its pass")
    tt = tr.tt()
    run0, _ = M.ingame_to_run(tr.root, MOD, 2, tt)
    ex0 = M.read_ingame_exit(tr.root, MOD, 2, tt)
    tr.assert_(checks=list(CHECKS))
    run1, counted = M.ingame_to_run(tr.root, MOD, 2, tt)
    real_veto, real_reading = M.SV.exit_veto, M.LK.reading
    try:        # a scene verdict ledger that refuses every check, and a kind reading that holds every one
        M.SV.exit_veto = lambda root, mod, checks, counts, **k: ({t: ("unmeasured", "the ledger says no") for t, _ in
                                                                  checks}, [])
        M.LK.reading = lambda spec, runs: {"count": "inconclusive", "why": ["held"], "rows": None, "use": runs[-1][1],
                                           "mod": False, "passes": False, "claim_free": False,
                                           "short": None} if runs else None
        ex = M.read_ingame_exit(tr.root, MOD, 2, tt)
    finally:
        M.SV.exit_veto, M.LK.reading = real_veto, real_reading
    lines = ex.get("lines") or {}
    w = " ".join(ex.get("why") or [])
    ok = sorted(run0) == list(CHECKS) and ex0["state"] == "absent" and run1 == [] and sorted(counted) == list(CHECKS) \
        and ex["state"] == "met" and all(lines[t]["count"] == "pass" for t in CHECKS) and \
        all("asserted by the Conductor on" in lines[t].get("asserted", "") and "not run again (passed on" in
            lines[t]["asserted"] for t in CHECKS) and "asserted by the Conductor" in w
    return ok, (run0, ex0["state"], run1, ex["state"], ex.get("why"), lines)


def t_a_later_change_reowes_an_asserted_ingame_check():
    tr = Tree()
    tr.assert_(checks=list(CHECKS))
    clear = owed(tr)
    tr.put("%s/Source/A.cs" % SRC, "class A { int v = 2; }\n")
    tr.commit("a later change that every check reads")
    again = owed(tr)
    tr2 = Tree(stage="in_game", moves=(IN, OUT, BACK))
    tr2.assert_(checks=list(CHECKS))
    tt = tr2.tt()
    met = M.read_ingame_exit(tr2.root, MOD, 2, tt)["state"]
    tr2.put("%s/Source/A.cs" % SRC, "class A { int v = 2; }\n")
    tr2.commit("a later change")
    run, _ = M.ingame_to_run(tr2.root, MOD, 2, tt)
    ex = M.read_ingame_exit(tr2.root, MOD, 2, tt)
    ok = clear == [] and again == list(CHECKS) and met == "met" and sorted(run) == list(CHECKS) and \
        ex["state"] == "not_met"
    return ok, (clear, again, met, run, ex["state"])


# ---- the offline readers ---------------------------------------------------------------------------------------------

def _cert(tr, test):
    return {r["clause"]: r for r in JC.certify(tr.root, MOD)["rows"] if r["test"] == test}


def t_an_asserted_offline_check_certifies():
    tr = Tree()
    before = _cert(tr, "T_off")
    tr.assert_(checks=["T_off"])
    after = _cert(tr, "T_off")
    two = _cert(tr, "T_two")
    reads_path = "%s/Source/B.cs" % SRC
    tr.put(reads_path, "class B { int v = 2; }\n")
    later = _cert(tr, "T_off")
    tr.put(reads_path, tr.git("show", "%s:%s" % (tr.c1, reads_path)) + "\n")
    new_version = "0.2.0"
    tr.put(tr.c("version/stage_record.json"), json.dumps(dict(M.load(tr.root, MOD), version=new_version)))
    tr.put(tr.c("version/VERSION.json"), json.dumps({"version": new_version}))
    tt = tr.tt()
    tt["version"] = new_version
    tt["tests"]["T_off"].pop("runs_today")
    tr.put(tr.c("version/test_table.json"), json.dumps(tt))
    tr.commit("open the next version without running T_off")
    next_version = _cert(tr, "T_off")["ran_on_this_build"]
    same_build = JC.test_build(tr.root, tt["tests"]["T_off"]) == tr.record()[0]["identity"]["build"]
    ok = before["ran_on_this_build"]["status"] == "REFUSED" and \
        all(after[c]["status"] == "PASS" and "asserted by the Conductor" in after[c]["observed"]
            for c in ("ran_on_this_build", "green", "red_seen")) and \
        two["ran_on_this_build"]["status"] == "REFUSED" and later["ran_on_this_build"]["status"] == "REFUSED"
    ok = ok and same_build and next_version["status"] == "REFUSED"
    return ok, (next_version, same_build, before, after, later)


def t_the_certificate_rerun_leaves_an_asserted_check_alone():
    tr = Tree()
    tr.assert_(checks=["T_off"])
    ran = []

    def runner(command, **kw):
        ran.append(command)
        return subprocess.CompletedProcess(command, 0, "ok\n", "")
    res = JC.run_offline(tr.root, MOD, runner=runner, resume=True)
    stamped = tr.tt()["tests"]
    ok = not any("T_off" in c for c in ran) and any("T_two" in c for c in ran) and \
        stamped["T_off"]["runs_today"]["at"] == "2026-12-01T20:00:00Z" and res.get("skipped") == 1
    return ok, (ran, res)


# ---- the card ----------------------------------------------------------------------------------------------------------

def t_an_asserted_card_meets_its_exit():
    out = {}
    probe = Tree(cycle=True)
    comp = {"blind_challenge": {"card": "blind_challenge", "by": "program", "commit": probe.c0, "at":
                                "2026-12-01T21:00:00-08:00", "why": "exit met", "version": VER}}
    tr = Tree(stage="blind_challenge", moves=(), cards=comp, cycle=True)
    tr.put(tr.c("version/stage_record.json"), json.dumps(dict(json.load(open(os.path.join(
        tr.root, tr.c("version/stage_record.json")))), cards={"blind_challenge": dict(comp["blind_challenge"],
                                                                                      commit=tr.c0)})))
    tr.commit("the card's completion names this tree's commit")
    out["exit before"] = M.read_exit(tr.root, MOD, 1)["state"] != "met"
    out["card open before"] = RC.read_states(tr.root, MOD)["blind_challenge"][0] != RC.COMPLETE
    rc, said = tr.assert_(card="blind_challenge")
    ex = M.read_exit(tr.root, MOD, 1)
    out["asserted"] = rc == 0 and tr.record()[0]["kind"] == "card"
    out["exit met"] = ex["state"] == "met" and "asserted by the Conductor" in ex.get("asserted", "") and \
        ex.get("overruled", {}).get("state") in ("no_exit_block", "not_met", "absent")
    st = RC.read_states(tr.root, MOD)["blind_challenge"]
    out["card complete"] = st[0] == RC.COMPLETE and "asserted by the Conductor" in st[1]
    out["reread met"] = RC.reread_met(tr.root, MOD, "blind_challenge").get("met") is True
    tr.put(tr.c("version/test_table.json"), json.dumps(dict(tr.tt(), tests=dict(tr.tt()["tests"], T_off=dict(
        tr.tt()["tests"]["T_off"], runs_today={"ran": True, "rc": 0, "result": "PASS", "at": "x"})))))
    tr.commit("a new stamp only")
    out["a stamp keeps it"] = M.read_exit(tr.root, MOD, 1)["state"] == "met"
    tr.put("%s/Source/B.cs" % SRC, "class B { int v = 2; }\n")
    tr.commit("a change the card's checks read")
    out["a change reopens it"] = M.read_exit(tr.root, MOD, 1)["state"] != "met" and \
        RC.read_states(tr.root, MOD)["blind_challenge"][0] != RC.COMPLETE
    rc2, said2 = tr.assert_(card="in_game")
    out["another card refused"] = rc2 == 1 and any("assert its checks" in x for x in said2)
    return all(out.values()), out


# ---- where he sees it --------------------------------------------------------------------------------------------------

def t_the_walk_brief_names_each_asserted_check():
    tr = Tree()
    tr.assert_(checks=["sc_a", "T_off"])
    brief = M.render_walk_brief(tr.root, MOD)
    import walk_stage as WS
    carried = BM.carried_rows(tr.root, MOD)
    lines = WS.open_lines({"bars": ["bar_live"]}, tr.tt(), carried)
    line = CA.count_line(tr.root, MOD)
    shown = []
    show_rc = CA.show(tr.root, MOD, out=shown.append)
    ok = "`sc_a` is asserted by the Conductor, not run again" in brief and \
        "`T_off` is asserted by the Conductor, not run again" in brief and \
        any(x.startswith("sc_a ASSERTED: asserted by the Conductor, not run again") for x in lines) and \
        line == "Conductor assertions: 2 stand (not run again), 0 lapsed since" and \
        show_rc == 0 and shown and shown[0] == "%s: 2 assertion(s) stand, 0 lapsed" % MOD and \
        any("STANDS in_game sc_a:" in x for x in shown) and any("STANDS offline T_off:" in x for x in shown)
    return ok, (brief[-1500:], lines, line, show_rc, shown)


def t_a_run_s_own_row_after_an_assertion_is_not_called_lapsed():
    """FlowWorks, 2026-12-11 1:12 AM PST: `show` read 33 of 37 assertions LAPSED ("a change since") three minutes after
    they were written. No change had touched them: visit 4's own PASS rows decided those checks, so the assertion row
    was not the deciding row. That is a third answer, not a lapse."""
    tr = Tree(stage="in_game", moves=(IN, OUT, BACK))           # visit 2 open
    tr.assert_(checks=["sc_a", "sc_b"])
    tr.visit_rows(2, {"sc_a": good_row("sc_a", tr.c1, at="2026-12-02T10:00:00-08:00")})
    tr.commit("visit 2's driver ran sc_a itself")
    s = CA.standing_all(tr.root, MOD)
    names = {k: sorted(r.get("check") for r in s.get(k) or []) for k in ("standing", "lapsed", "superseded")}
    said = []
    CA.show(tr.root, MOD, out=said.append)
    line = CA.count_line(tr.root, MOD)
    ok = names == {"standing": ["sc_b"], "lapsed": [], "superseded": ["sc_a"]} and \
        any(x.strip().startswith("RUN DECIDES in_game sc_a") and "PASS" in x for x in said) and \
        not any("LAPSED" in x for x in said) and "1 decided by a run's own row" in (line or "")
    return ok, (names, said, line)


def t_a_later_driver_failure_overrides_an_asserted_pass():
    tr = Tree(stage="in_game", moves=(IN, OUT, BACK))
    rc, said = tr.assert_(checks=list(CHECKS))
    if rc or M.read_ingame_exit(tr.root, MOD, 2, tr.tt())["state"] != "met":
        return False, said
    failure = good_row("sc_a", tr.c1, verdict="FAIL", outcome="MOD FAILURE",
                       at=M.iso(M.now_ts() + 1), **{"class": "MOD"})
    tr.visit_rows(2, {"sc_a": failure})
    tr.put(tr.c("version/in_game/visit_2/SUMMARY.md"),
           "## Exit\n\ningame_rows: {sc_a: mod, sc_b: pass, sc_c: pass}\n"
           "strange_open: 0\nsavegame: ArchSmall\nexit_met: false\n")
    tr.commit("visit 2's driver found a mod failure after the assertion")
    ex = M.read_ingame_exit(tr.root, MOD, 2, tr.tt())
    shown = []
    CA.show(tr.root, MOD, out=shown.append)
    ok = ex["lines"]["sc_a"]["count"] == "mod" and any(
        line.strip().startswith("RUN DECIDES in_game sc_a:") and "FAIL" in line for line in shown)
    return ok, (ex["lines"]["sc_a"], shown)


def main(argv=None):
    tests = (t_an_asserted_row_names_its_evidence, t_a_check_with_no_pass_is_refused_its_neighbours_asserted,
             t_a_newer_fail_is_asserted_and_shown, t_a_dry_run_writes_nothing, t_only_the_conductor_or_its_order_asserts,
             t_the_act_is_a_ledger_event_for_the_digest, t_all_owed_takes_what_the_readers_owe,
             t_an_asserted_ingame_check_is_not_owed_before_the_walk, t_an_asserted_ingame_check_meets_the_visit,
             t_a_later_change_reowes_an_asserted_ingame_check, t_an_asserted_offline_check_certifies,
             t_the_certificate_rerun_leaves_an_asserted_check_alone, t_an_asserted_card_meets_its_exit,
             t_the_walk_brief_names_each_asserted_check, t_a_run_s_own_row_after_an_assertion_is_not_called_lapsed,
             t_a_later_driver_failure_overrides_an_asserted_pass)
    only = set((argv if argv is not None else sys.argv[1:]))
    bad = 0
    for f in tests:
        if only and f.__name__ not in only:
            continue
        try:
            ok, detail = f()
        except Exception:  # noqa: BLE001
            ok, detail = False, traceback.format_exc()
        print("%s %s" % ("ok  " if ok else "FAIL", f.__name__))
        if not ok:
            bad += 1
            print("     %s" % str(detail)[:3000])
    n = len(only) if only else len(tests)
    print("%d of %d passed" % (n - bad, n))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
