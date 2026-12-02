#!/usr/bin/env python3
"""Selftest of ROLES_FIX_REJECTED_STAGE_ROUTES_BY_CAUSE (WP-15): a REJECTED stage close routes by its cause class
(module -> builder re-chain with the reasons, check/bar -> the alarm stands for the checker's owner, environment ->
cause book attach, unknown/mixed -> builder) and a 2nd identical rejection is not looped again (its alarm stands).
RIMMANDRAKE_RETIRE_SETTER_ARBITER_SEAMS_EVERY_LAUNCH_REFUSED: the Setter and arbiter seams (Relentless-era exams,
stage_dispute) are gone from role_launch; check/bar and a repeat take the no-exam route. Before, every rejection chained
nothing and waited for a person to re-press the same role (incident roles-20261106083416, Designer on Pyrelands).
Pure: the real role_launch._supervise_one with fake obs and seams, no systemd, no git, no store."""
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

TMP = tempfile.mkdtemp(prefix="selftest_reject_routes_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
for _k in ("RM_MATURATION_DISPATCH_DIR", "RM_PIPE_CONTROL_DIR", "RM_PIPELINE_PAUSE_FILE", "RM_CONTROL_DB"):
    os.environ.pop(_k, None)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import role_launch as RL  # noqa: E402

FAILS = []
T = 1793953915
C1 = "/tmp/concepts/Pyrelands"


def check(ok, msg):
    print("%s %s" % ("ok  " if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def designer_cfg():
    sch = json.load(open(str(FIXTURE_ROOT / "rimflow/dispatcher_schedule.json"), encoding="utf-8"))
    row = next(r for r in sch["roles"] if isinstance(r, dict) and r.get("stage_machine") == "designer_stage")
    return dict(RL.ROLE_DEFAULTS, **row)


GOOD = {"subtype": "success", "usage": {k: 10 for k in RL.USAGE_KEYS},  # a real result names its model
        "modelUsage": {"claude-opus-5-5": {"inputTokens": 10, "outputTokens": 10, "cacheReadInputTokens": 10, "cacheCreationInputTokens": 10}}}


def harvest(rs, errs, res=GOOD, unit="rm-role-designer-1", seams=None, stage=4, stop_tries=0):
    """One finished Designer run on C1 whose close is REJECTED with `errs`; seams record what they were handed."""
    run = {"state": "running", "unit": unit, "at": T - 600, "day": RL.day_of(T), "budget": 90000, "mode": "run",
           "item": "PYRE_ITEM", "concept": C1, "scope": "S.scope", "marker": "M"}
    if stop_tries:
        run["stop_tries"] = stop_tries
    rs.setdefault("runs", []).append(run)
    calls = {"setter": [], "cause_book": [], "arbiter": []}
    s = dict({"setter": True, "cause_book": True, "arbiter": "dispute opened"}, **(seams or {}))
    acts = []
    obs = {"unit_state": lambda u: "inactive", "result": lambda r: res, "procs": lambda *a, **k: [],
           "stage_close": lambda c, u, t: (not errs, list(errs)), "stage_land": lambda c, u: None,
           "stage_turn": lambda c: None, "stage_status": lambda c: {"stage": stage, "status": "ready"},
           # the seams decide only: an action for the Dispatcher to carry out, or None (no exam / no live cause)
           "setter": lambda item, reasons, now, role=None: (calls["setter"].append((item, list(reasons))), dict(
               do="role_setter_resit", role=role, item=item, resit_why="; ".join(reasons)) if s["setter"] else None)[1],
           "cause_book": lambda key, said, now, role=None: (calls["cause_book"].append(key), dict(
               do="role_cause_attach", role=role, key=key, said=said, at_s=now) if s["cause_book"] else None)[1],
           "arbiter": lambda role, concept, item, sig, reasons: (calls["arbiter"].append(sig), s["arbiter"])[1]}
    if "stage_void" in s:
        obs["stage_void"] = s["stage_void"]
    RL._supervise_one("Designer", rs, designer_cfg(), obs, T, lambda **kw: acts.append(kw), set())
    route = [a for a in acts if a.get("do") == "role_hold" and "rejection cause" in a.get("why", "")]
    return acts, calls, route


def rechained(rs):
    r = rs.get("run_now")
    return isinstance(r, dict) and r.get("concept") == C1


def test_classifier():
    c = RL.rejection_cause
    check(c(["[cause:check] clause c2 reads the wrong file"])[0] == "check", "a Marker check tag reads check")
    check(c(["[cause:bar] the item text asks two things"])[0] == "bar", "a bar tag reads bar")
    check(c(["x"], classes=["environment"])[0] == "environment", "an evidence marker `classes` label counts")
    check(c(["[cause:check] a", "[cause:module] b"])[0] == "mixed", "two labelled classes read mixed")
    check(c(["x"], {"state": "done"}, GOOD)[0] == "module", "a finished run refused by the program check is module")
    check(c(["no result.json"], {"state": "failed"}, {})[0] == "unknown",
          "a failed run with no result and no environment signal is unknown")
    check(c(["x"], {"state": "failed"}, {"is_error": True, "api_error_status": 429})[0] == "environment",
          "an account death is environment")
    check(c(["x"], {"state": "failed", "stop_tries": 2}, {})[0] == "environment", "a stopped run is environment")
    check(RL.rejection_sig(4, "module", ["result names run 'rm-role-designer-1', not the open run 'rm-role-designer-2'"])
          == RL.rejection_sig(4, "module", ["result names run 'rm-role-designer-7', not the open run 'rm-role-designer-8'"]),
          "run names are masked: the same fault on two runs is one signature")


def test_module_to_builder():
    rs = {}
    acts, calls, route = harvest(rs, ["decisions[d1]: OWNER:1793796507483890758 finds no event"])
    check(rechained(rs) and "OWNER:" in rs["run_now"]["why"] and "module" in rs["run_now"]["why"],
          "module -> the builder (the same role) is re-chained with the full reasons: %r" % rs.get("run_now"))
    check(route and "-> builder" in route[0]["why"] and not any(calls.values()), "the builder route is said, no seam called")
    check(any(a.get("kind") == "role:Designer:stage_rejected" and a.get("do") == "alarm" for a in acts),
          "the stage_rejected alarm still stands")


def test_check_and_bar_alarm_stands():
    for tag in ("check", "bar"):
        rs = {}
        acts, calls, route = harvest(rs, ["[cause:%s] clause c3 asserts the old schema" % tag])
        check(not [a for a in acts if a.get("do") == "role_setter_resit"] and not calls["setter"],
              "%s -> no Setter resit is decided or handed on" % tag)
        check(not rechained(rs) and route and "-> setter" in route[0]["why"] and "owes the fix" in route[0]["why"],
              "%s -> the alarm stands for the checker's owner, no builder loop: %r" % (tag, route[0]["why"] if route else None))
    check(not hasattr(RL, "to_setter") and not hasattr(RL, "setter_resit") and not hasattr(RL, "to_arbiter"),
          "the Setter and arbiter seams are gone from role_launch")


def test_environment_to_cause_book():
    dead = {"is_error": True, "api_error_status": 429, "usage": {k: 10 for k in RL.USAGE_KEYS}}
    rs = {}
    acts, calls, route = harvest(rs, ["no result.json (a closing message is not a result)"], res=dead)
    check([a.get("key", "")[:17] for a in acts if a.get("do") == "role_cause_attach"] == ["role-env|Designer"],
          "environment -> one role_cause_attach action for the Dispatcher to carry out")
    check(len(calls["cause_book"]) == 1 and calls["cause_book"][0].startswith("role-env|Designer|")
          and not rechained(rs) and not calls["setter"] and "attached to cause" in route[0]["why"],
          "environment -> attached to the live cause record, no re-chain, no item filed: %r" % calls)
    rs = {}
    _, calls, route = harvest(rs, ["no result.json"], res=dead, seams={"cause_book": False})
    check(not rechained(rs) and "no live cause record" in route[0]["why"],
          "environment with no live cause: the alarm stands for Operations to file once, no re-chain")


def test_unknown_and_mixed_to_builder():
    rs = {}
    # the no-result shape is void_system now (test_void_system); with nothing to mark on the stage file it counts, and
    # that countable rejection is the unknown route (an explicit seam: the real store is never touched here)
    _, calls, route = harvest(rs, ["no result.json (a closing message is not a result)"], res=None,
                              seams={"stage_void": lambda c, u, why: False})
    check(route and rechained(rs) and "unknown" in route[0]["why"] and "-> builder" in route[0]["why"] and not any(calls.values()),
          "the Pyrelands shape (failed, no result, no environment signal) -> unknown -> builder with its reasons")
    rs = {}
    _, calls, route = harvest(rs, ["[cause:check] c1", "[cause:environment] box"])
    check(rechained(rs) and "mixed" in route[0]["why"] and not calls["setter"] and not calls["cause_book"],
          "mixed labels -> builder, not the Setter or the cause book")


def test_second_identical_not_looped():
    rs = {}
    harvest(rs, ["decisions[d1]: no event"], unit="rm-role-designer-1")
    rs.pop("run_now", None)
    _, calls, route = harvest(rs, ["decisions[d1]: no event"], unit="rm-role-designer-2")
    check(not calls["arbiter"] and not rechained(rs) and "-> arbiter" in route[0]["why"] and "alarm stands" in route[0]["why"],
          "a 2nd identical rejection is not looped again and hands nothing to an arbiter: %r" % route[0]["why"])
    rs = {}
    harvest(rs, ["decisions[d1]: no event"], unit="rm-role-designer-1")
    rs.pop("run_now", None)
    _, calls, route = harvest(rs, ["decisions[d2]: other"], unit="rm-role-designer-2")
    check(rechained(rs) and not calls["arbiter"], "a different 2nd rejection is a first again: builder")
    rs = {"rejections": {C1: [{"sig": RL.rejection_sig(4, "module", ["decisions[d1]: no event"])}]}}
    RL.forget_rejections(rs, C1)
    check("rejections" not in rs, "an accepted close forgets the concept's rejections")


def test_real_seams():
    """The real WP-05 calls, on a temp book: the cause-book seam decides an attach only for a live record; cause_attach
    writes it under the book lock; pipeline_pause.state never raises when its state dir cannot be created."""
    import cause_book as CB
    import pipeline_pause as PP
    old = os.environ.get("RM_OPS_WATCH_DIR")
    old_md = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    with tempfile.TemporaryDirectory(prefix="wp15-") as tmp:
        os.environ["RM_OPS_WATCH_DIR"] = tmp
        try:
            path = os.path.join(tmp, "causes.json")
            check(RL.to_cause_book("role-env|Designer|x", "said", T) is None and not os.path.exists(path),
                  "cause book seam: no live record -> None and nothing written (no filing here)")
            book = {}
            CB.begin(book, "role-env|Designer|x", "lead", "REPAIR_ITEM", T)
            CB.filed(book, "role-env|Designer|x", "REPAIR_ITEM", T)
            CB.save(path, book)
            todo = RL.to_cause_book("role-env|Designer|x", "Designer run rejected", T, role="Designer")
            check(todo and todo["do"] == "role_cause_attach" and "role-stage" not in CB.load(path)["role-env|Designer|x"]["aids"],
                  "cause book seam: decides the attach and writes nothing")
            ok = RL.cause_attach(todo["key"], todo["said"], todo["at_s"])
            rec = CB.load(path)["role-env|Designer|x"]
            check(ok is True and "role-stage" in rec["aids"] and rec["item"] == "REPAIR_ITEM"
                  and rec["readings"][-1]["said"] == "Designer run rejected",
                  "cause_attach: attached to the live record, its repair item unchanged: %r" % rec)
            blocker = os.path.join(tmp, "not_a_dir")
            open(blocker, "w").close()
            os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(blocker, "sub")
            pst = PP.state(T)
            check(bool(pst.get("error")) and PP.reason(pst, C1) is not None,
                  "pipeline_pause.state: uncreatable state dir returns error (paused), never raises: %r" % pst)
        finally:
            if old is None:
                os.environ.pop("RM_OPS_WATCH_DIR", None)
            else:
                os.environ["RM_OPS_WATCH_DIR"] = old
            if old_md is None:
                os.environ.pop("RM_MATURATION_DISPATCH_DIR", None)
            else:
                os.environ["RM_MATURATION_DISPATCH_DIR"] = old_md


def test_void_system():
    """RIMMANDRAKE_EXTEND_VOID_TO_JUDGE_DESIGNER_AND_PILOT_COUNTERS: a run the machine stopped before it wrote
    result.json is void_system: no stage_rejected, no remembered rejection, its chain given back, chained again; at
    run_void.SYSTEM_FAULT_LIMIT on one concept in a day, a system fault and nothing chained."""
    import run_void as RV
    NR = ["no result.json (a closing message is not a result)"]
    marked = []
    seam = {"stage_void": lambda c, u, why: (marked.append((u, why)), True)[1]}
    rs = {}
    key = "%s %s" % (RL.day_of(T), C1)
    rs["chain_day"], rs["chain_stages_day"] = {key: 3}, {key: ["4", "4", "4"]}
    RL.note_chain_unit(rs, "rm-role-designer-1", {"chain_key": key, "chain_stage": "4"}, T - 700)
    acts, calls, _ = harvest(rs, NR, res=None, seams=seam)
    check(marked and marked[0][0] == "rm-role-designer-1" and "no claude result" in marked[0][1],
          "a unit that ended with no claude result and no result.json is marked void_system: %r" % marked)
    check(any(a.get("kind") == "role:Designer:stage_void" for a in acts)
          and not any(a.get("kind") == "role:Designer:stage_rejected" for a in acts),
          "it is said as VOID, never as a stage_rejected")
    check(not (rs.get("rejections") or {}).get(C1), "no rejection is remembered: a second one goes to no arbiter")
    check(rechained(rs) and rs["chain_day"][key] == 3 and rs["chain_stages_day"][key] == ["4", "4", "4"],
          "its chain is given back and the stage is chained again: the count stays 3 (%r)" % rs.get("chain_day"))
    rs.pop("run_now", None)
    acts, _, _ = harvest(rs, NR, res=None, unit="rm-role-designer-2", seams=seam, stop_tries=2)
    check(len(marked) == 2 and "run_max_s" in marked[1][1] and rechained(rs),
          "a run stopped at run_max_s before it wrote result.json is void_system too: %r" % marked[1:])
    rs.pop("run_now", None)
    RL.note_chain_unit(rs, "rm-role-designer-3", {"chain_key": key, "chain_stage": "4"}, T - 700)
    before = rs["chain_day"][key]
    acts, _, _ = harvest(rs, NR, res=None, unit="rm-role-designer-3", seams=seam)
    check(len(marked) == 3 and not rechained(rs) and any(a.get("kind") == "role:Designer:system_fault"
                                                          and a.get("conductor_log") for a in acts),
          "the %d-th void run on one concept in a day is a system fault: nothing chained, the Conductor told"
          % RV.SYSTEM_FAULT_LIMIT)
    check(rs["chain_day"][key] == before - 1, "the void at the limit still gives its own chain back (Codex r3-2)")
    req = RL.chain_ask("Designer", rs, dict(designer_cfg(), chain_stages=True), C1, 4, T, lambda **kw: None,
                       "u9", "PYRE_ITEM", "run", "sweep", "after")
    check(req is None, "at the fault limit the sweep's chain_ask asks nothing either (Codex r3-1)")
    check(RL.void_cause({"stop_tries": 1}, {"is_error": True, "subtype": "error_max_budget_usd"}, NR) is None,
          "a run stopped once that still wrote a claude result of its own (is_error, a cap) counts (Codex r3-3)")
    import tempfile
    with tempfile.NamedTemporaryFile("w", delete=False) as f:
        f.write("{}")
    os.chmod(f.name, 0)
    try:
        unreadable = not os.access(f.name, os.R_OK)
        check(not unreadable or RL.void_cause({"out": f.name}, {}, NR) is None,
              "an output file that cannot be read is never taken as 'no result': not void (Codex r3-4)")
    finally:
        os.chmod(f.name, 0o600)
        os.remove(f.name)
    rs, marked[:] = {}, []
    acts, calls, _ = harvest(rs, NR, res={"is_error": True, "api_error_status": 429,
                                          "usage": {k: 10 for k in RL.USAGE_KEYS}}, seams=seam)
    check(not marked and any(a.get("kind") == "role:Designer:stage_rejected" for a in acts),
          "a claude result (is_error) is the run's own end: no void, the rejection counts")
    rs = {}
    acts, calls, _ = harvest(rs, ["lint: leaf x has no root"], res=None, seams=seam)
    check(not marked, "a result the run wrote, judged on its merits, is never void")
    rs = {}
    acts, _, _ = harvest(rs, NR, res=None, seams={"stage_void": lambda c, u, why: False})
    check(any(a.get("kind") == "role:Designer:stage_rejected" for a in acts),
          "nothing to mark on the stage file: the rejection counts, as before")
    req = RL.chain_ask("Designer", {}, dict(designer_cfg(), chain_stages=True), C1, 4, T, lambda **kw: None,
                       "u0", "PYRE_ITEM", "run", "test", "after")
    check(isinstance(req, dict) and req.get("chain_key") == key and req.get("chain_stage") == "4",
          "a chain request carries its chain key and stage, so its launched unit is recorded against it: %r" % req)


def test_parent_unit():
    """RIMMANDRAKE_EXTEND_VOID_TO_JUDGE_DESIGNER_AND_PILOT_COUNTERS: a run-now asked from a detached run carries its
    unit as `parent` into the launch, whose unit env names it (RM_PARENT_UNIT) for the pre-launch judge."""
    req = RL.with_parent({"by": "BENCH"}, {"RM_DETACHED_UNIT": "rm-detached-bench-x-1"})
    check(req.get("parent") == "rm-detached-bench-x-1", "a run-now from a detached run names its parent: %r" % req)
    check("parent" not in RL.with_parent({"by": "BENCH"}, {}), "a run-now from a window names none")
    role = RL.launch_role(dict(designer_cfg(), clone="/tmp/c", seat="DESIGNER"),
                          {"run_now": req, "concept": C1, "mode": "run"})
    check(role.get("parent_unit") == "rm-detached-bench-x-1", "the launched role carries it: %r" % role.get("parent_unit"))
    argv = RL.launch_argv(role, "rm-role-designer-7", "msg", "/tmp/o", "/tmp/e", "claude")
    check("RM_PARENT_UNIT=rm-detached-bench-x-1" in argv, "the unit's env names it for the pre-launch judge")


TESTS = (test_classifier, test_module_to_builder, test_check_and_bar_alarm_stands, test_environment_to_cause_book,
         test_unknown_and_mixed_to_builder, test_second_identical_not_looped, test_real_seams,
         test_void_system, test_parent_unit)


def main():
    for t in TESTS:
        try:
            t()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s crashed: %s" % (t.__name__, e))
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
