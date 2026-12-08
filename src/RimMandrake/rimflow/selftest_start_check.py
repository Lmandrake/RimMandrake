#!/usr/bin/env python3
"""selftest_start_check.py: the promises of design/specs/2026-11-30-one-start-check/boundary.md, one test each.

Item RIMMANDRAKE_SHARE_ONE_START_CHECK_EACH_LAUNCHER_READS_BLOCKS_ALONE. Ledgers are built in memory with the real
model.replay; the ledger door and the hand launch run the real cli.py and detached_helper.main on a throwaway ledger.
Each launcher case runs the launcher's real decision code twice: on the real check, and on a planted check that reads
only `blocked` (the reading that sent two blocked tickets to Codex on 2026-11-30). The plant must turn the case red.

    python3 src/RimMandrake/rimflow/selftest_start_check.py
"""
import ast
import contextlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TMP = tempfile.mkdtemp(prefix="selftest_start_check_")
for _p in (HERE, os.path.join(SRC, "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.log")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(TMP, "ld")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(TMP, "wb")
os.environ["RM_RED_DISPATCH_DIR"] = os.path.join(TMP, "rd")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(TMP, "voids.jsonl")
os.getloadavg = lambda: (0.5, 0.5, 0.5)     # the door refuses a read of the live load; a quiet machine here

import model  # noqa: E402
import time_budget  # noqa: E402

NOW = time.time()
AHEAD = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW + 3 * 86400))
PASSED = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3 * 86400))
T = "RIMMANDRAKE_BUILD_THE_SECOND_STEP_AFTER_FIRST"        # the ticket under test
B = "RIMMANDRAKE_BUILD_THE_FIRST_STEP_OF_THE_SET"          # its blocker
D = "RIMMANDRAKE_BUILD_A_STEP_THAT_IS_DONE_ALREADY"       # a blocker that is done


def SC():
    import start_check
    return start_check


# ---- an in-memory ledger ------------------------------------------------------------------------------------------

def _ev(n, **k):
    d = {"seat": "BENCH", "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 86400 + n))}
    d.update(k)
    return d


def _file(n, iid):
    return _ev(n, event="file", id=iid, title="a ticket", kind="task", target="v1", needs="offline", **{"for": "BENCH"})


def world(case):
    """-> a replayed world whose ticket T is in `case`: free, on_open, no_open, ended, wait_ahead, wait_passed,
    wait_bad, block_and_wait, time_ended."""
    evs = [_file(1, T), _file(2, B), _file(3, D), _ev(4, event="claim", id=D), _ev(5, event="start", id=D),
           _ev(6, event="close", id=D, sha="0123456789", noCode="done in a selftest", reason="done in a selftest")]
    if case in ("on_open", "block_and_wait"):
        evs.append(_ev(10, event="block", id=T, reason="follows the first step", on=B, kind="item"))
    if case == "no_open":
        evs.append(_ev(10, event="block", id=T, reason="the owner decides", kind="owner"))
    if case == "ended":
        evs.append(_ev(10, event="block", id=T, reason="follows a done step", on=D, kind="item"))
    if case == "time_ended":
        evs.append(_ev(10, event="block", id=T, reason="a date", kind="time", lift_at=PASSED))
    if case in ("ordered", "ordered_gemini"):
        evs.append(_ev(10, event="provider", id=T, to="codex" if case == "ordered" else "gemini",
                       reason="his order: this runs on " + ("Codex" if case == "ordered" else "Gemini")))
    if case in ("wait_ahead", "block_and_wait"):
        evs.append(_ev(11, event="wait", id=T, until=AHEAD, reason="the Conductor acts on the date"))
    w = model.replay(evs)
    if case == "wait_passed":
        w.items[T].wait_until, w.items[T].wait_reason = PASSED, "a date that passed"
    if case == "wait_bad":
        w.items[T].wait_until, w.items[T].wait_reason = "next Tuesday", "an unreadable date"
    assert D in w.items and w.items[D].state == "done", "fixture: D is not done (%s)" % w.items[D].state
    return w


PARKED = {"on_open": "waits_on", "no_open": "blocked", "wait_ahead": "waiting", "wait_bad": "waiting",
          "block_and_wait": "waits_on"}
FREE = ("free", "ended", "wait_passed", "time_ended")


@contextlib.contextmanager
def planted():
    """The plant: the shared check reads only `blocked`, as codex_lane.parked did before 406bae3e36."""
    sc = SC()
    real = (sc.check, sc.check_facts)

    def blocked_only_facts(d, now, starter=None):
        d = d or {}
        if d.get("blocked"):
            return sc.Park("blocked", "planted: blocked", (), d.get("blocked_reason"), None)
        return None

    def blocked_only(items, it, now, starter=None):
        return blocked_only_facts(sc.facts(items, it, now), now)
    sc.check, sc.check_facts = blocked_only, blocked_only_facts
    try:
        yield
    finally:
        sc.check, sc.check_facts = real


# ---- promises -------------------------------------------------------------------------------------------------------

def t_a_parked_ticket_may_not_start():
    sc = SC()
    for case, kind in PARKED.items():
        w = world(case)
        p = sc.check(w.items, w.items[T], NOW)
        assert p is not None and p.kind == kind, "%s: %r, wanted %s" % (case, p, kind)
        assert p.why and "\n" not in p.why, "%s: no one-line why: %r" % (case, p)
        ok, why = sc.may_start(w.items, w.items[T], NOW)
        assert not ok and why == p.why, (case, ok, why)
    p = sc.check(world("on_open").items, world("on_open").items[T], NOW)
    assert p.on == (B,) and B in p.why, "a block on an open ticket names it: %r" % (p,)
    assert "cannot be read" in sc.check(world("wait_bad").items, world("wait_bad").items[T], NOW).why
    for case in FREE:
        w = world(case)
        assert sc.check(w.items, w.items[T], NOW) is None, "%s parks: %r" % (case, sc.check(w.items, w.items[T], NOW))
        assert sc.may_start(w.items, w.items[T], NOW) == (True, None), case
    assert sc.check(world("free").items, None, NOW) is None, "an item not in the ledger parks"


def t_the_tick_facts_give_the_same_answer():
    sc = SC()
    for case in list(PARKED) + list(FREE):
        w = world(case)
        a = sc.check(w.items, w.items[T], NOW)
        f = sc.facts(w.items, w.items[T], NOW)
        b = sc.check_facts(f, NOW)
        assert (a and (a.kind, a.why, a.on)) == (b and (b.kind, b.why, b.on)), "%s: %r != %r" % (case, a, b)
        assert sc.block_facts(w, w.items[T], NOW) == (f["waits_on"], f["blocked"]), case
    # the tick's old form: a wait date as epoch seconds, and a dict with fields left out
    assert sc.check_facts({"wait_until": NOW + 60}, NOW).kind == "waiting"
    assert sc.check_facts({"wait_until": NOW - 60}, NOW) is None
    far = sc.check_facts({"wait_until": 1e20}, NOW)
    assert far is not None and far.kind == "waiting" and far.until == 1e20, far
    assert far.why and "\n" not in far.why, far
    assert sc.check_facts({}, NOW) is None and sc.check_facts(None, NOW) is None


def t_a_passed_wait_is_read_through_the_one_check():
    sc = SC()
    # passed_wait: the date of a wait that has passed, for a launcher that acts on it (a take run, a second look); a
    # wait still ahead, a date that cannot be read, a wait that is absent or a non-dict all read None
    assert sc.passed_wait({"wait_until": NOW - 60}, NOW) == NOW - 60
    assert sc.passed_wait({"wait_until": NOW}, NOW) == NOW
    assert sc.passed_wait({"wait_until": NOW + 60}, NOW) is None
    assert sc.passed_wait({"wait_until": PASSED}, NOW) is not None and sc.passed_wait({"wait_until": AHEAD}, NOW) is None
    for bad_wait in (None, "", "not a date", True):
        assert sc.passed_wait({"wait_until": bad_wait}, NOW) is None, bad_wait
    assert sc.passed_wait({}, NOW) is None and sc.passed_wait(None, NOW) is None
    w = world("wait_passed")
    assert sc.passed_wait(sc.facts(w.items, w.items[T], NOW), NOW) is not None, "a passed wait of the ledger"
    w = world("wait_ahead")
    assert sc.passed_wait(sc.facts(w.items, w.items[T], NOW), NOW) is None, "a wait that is still ahead"


# The census. A launcher: its file (under src/RimMandrake/), the functions whose code decides that work starts on a
# ticket ("decide": each must call start_check; "via": a function that must call the named decide function), and its
# scan: "file" (every function of the file is read) or a list
# of functions. A read of `blocked`, `waits_on` or `wait_until`, or a call of block_holds/release_reason/block_facts
# not made through start_check, is a private reading, unless ALLOWED names it with its reason.
LAUNCHERS = {
    "rimflow/cli.py": {"decide": ["_start_door"], "via": {"_claim": "_start_door", "_simple_run": "_start_door"},
                       "scan": ["_start_door", "_claim", "_simple_run"]},
    "rimflow/detached_helper.py": {"decide": ["hand_park_hold"], "scan": "file"},
    "rimflow/list_dispatch.py": {"decide": ["_decide", "gather", "old_facts", "onboard_facts"], "scan": "file"},
    "rimflow/codex_lane.py": {"decide": ["parked"], "scan": "file"},
    "rimflow/list_home.py": {"decide": ["parked"], "scan": "file"},
    "rimflow/work_bundle.py": {"decide": ["ready_split"], "scan": "file"},
    "rimflow/red_dispatch.py": {"decide": ["decide", "ledger_items_of"], "scan": "file"},
    "rimflow/left_open_continue.py": {"decide": ["waiting"], "scan": "file"},
}
ALLOWED = {
    ("rimflow/cli.py", "_claim", "call release_reason"):
        "a block that ended by its own rule releases at the claim (priority's own rule, written down as unblock)",
    ("rimflow/list_dispatch.py", "_decide", "get(wait_until)"):
        "a wait that passed (a take run, a second look, a reshape): the shared check already said it is not parked",
    ("rimflow/list_dispatch.py", "_decide", "get(blocked)"):
        "the row of a launch past an aged block carries that block's age (stale_block), after the shared check",
    ("rimflow/list_dispatch.py", "_mod_fields", "get(wait_until)"): "a mod row's display field",
    ("rimflow/list_dispatch.py", "lane_cause_facts", ".blocked"):
        "the steward's own block on a lane-cause ticket (lane_ticket.py): the steward rules on it",
    ("rimflow/list_dispatch.py", "gather", ".wait_until"):
        "a wait whose reason names the Conductor: the take run after its date (boundary "
        "2026-11-29-conductor-waits-taken-by-run)",
    ("rimflow/list_dispatch.py", "row_stage", "get(waits_on)"): "the page's words for a waiting ticket, after decide",
    ("rimflow/list_dispatch.py", "row_stage", "[waits_on]"): "the page's words for a waiting ticket, after decide",
    ("rimflow/list_dispatch.py", "row_stage", "get(wait_until)"): "the page's words for a waiting ticket, after decide",
    ("rimflow/list_dispatch.py", "row_stage", "[wait_until]"): "the page's words for a waiting ticket, after decide",
    ("rimflow/list_dispatch.py", "row_stage", "get(blocked)"): "the page's words for a waiting ticket, after decide",
    ("rimflow/work_bundle.py", "outcomes", "get(wait_until)"): "a member's outcome after its run: decides no start",
    ("rimflow/work_bundle.py", "outcomes", "[wait_until]"): "a member's outcome after its run: decides no start",
    ("rimflow/work_bundle.py", "holder_note", "_g(blocked)"):
        "brief text for members whose block is aged past the age line: decides no start",
    ("rimflow/detached_helper.py", "park_to_mod", "get(wait_until)"):
        "mod_park writes a mod home's wait after a run ended: decides no start",
    ("rimflow/left_open_continue.py", "waiting", "get(wait_until)"):
        "a read made before the shared facts were read: its wait date is passed to the shared check",
}
# Programs that launch a run with `detached_helper.py launch --by-program` and are not a launcher above.
NOT_STARTERS = {
    "rimflow/maturation.py": "a mod stage run of the Maturation Pipeline: the mod's stage, hold and readiness decide it",
    "rimflow/maturation_autonomy.py": "a mod stage run of the Maturation Pipeline: the mod's stage, hold and readiness "
                                      "decide it",
    "rimflow/run_host.py": "a transport to another machine: the launcher that calls it decided",
    "rimflow/fast_add.py": "launches only the ticket it files in the same act",
    "rimflow/quiet_scan.py": "one fixed ticket; its wait is its own state",
    "Utils/crystallize_weekly.py": "launches only the week's ticket it files",
    "Utils/follow_through.py": "launches only the reader ticket it names by date",
    "rimflow/work_starters.py": "the census of the starters of work: it names the launch form as a pattern and launches "
                                "nothing",
}
KEYS = ("blocked", "waits_on", "wait_until")
RULE_FUNCS = ("block_holds", "release_reason", "block_facts")
SC_NAMES = ("SC", "start_check")


def _reads(tree):
    """-> [(function path, key, line)] of every private reading in `tree`."""
    out = []

    def walk(node, stack, method_func):
        for ch in ast.iter_child_nodes(node):
            st = stack + [ch.name] if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)) else stack
            k = None
            if isinstance(ch, ast.Attribute) and ch.attr in KEYS and isinstance(ch.ctx, ast.Load) and ch not in method_func:
                k = "." + ch.attr
            elif isinstance(ch, ast.Call) and ch.args and isinstance(ch.func, ast.Attribute) and ch.func.attr == "get" \
                    and isinstance(ch.args[0], ast.Constant) and ch.args[0].value in KEYS:
                k = "get(%s)" % ch.args[0].value
            elif isinstance(ch, ast.Call) and isinstance(ch.func, ast.Name) and ch.func.id == "_g" and len(ch.args) > 1 \
                    and isinstance(ch.args[1], ast.Constant) and ch.args[1].value in KEYS:
                k = "_g(%s)" % ch.args[1].value
            elif isinstance(ch, ast.Subscript) and isinstance(ch.ctx, ast.Load) and isinstance(ch.slice, ast.Constant) \
                    and ch.slice.value in KEYS:
                k = "[%s]" % ch.slice.value
            elif isinstance(ch, ast.Call):
                f = ch.func
                name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
                via_sc = isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in SC_NAMES
                if name in RULE_FUNCS and not via_sc:
                    k = "call " + name
            if k:
                out.append((".".join(st), k, ch.lineno))
            mf = method_func | ({ch.func} if isinstance(ch, ast.Call) and isinstance(ch.func, ast.Attribute) else set())
            walk(ch, st, mf)
    walk(tree, [], set())
    return out


def _funcs(tree):
    """-> {function path: node} of every function in `tree`."""
    out = {}

    def walk(node, stack):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out[".".join(stack + [ch.name])] = ch
                walk(ch, stack + [ch.name])
            else:
                walk(ch, stack)
    walk(tree, [])
    return out


def _calls_sc(node):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
               and n.func.value.id in SC_NAMES for n in ast.walk(node))


def census(root=SRC):
    """-> [one line per fault] over the launchers' files under `root`."""
    bad = []
    for rel, spec in sorted(LAUNCHERS.items()):
        path = os.path.join(root, rel)
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), path)
        funcs = _funcs(tree)
        for name in spec["decide"]:
            node = funcs.get(name)
            if node is None:
                bad.append("%s: the start decision %s() is gone; name its new home in the census" % (rel, name))
            elif not _calls_sc(node):
                bad.append("%s:%d %s() decides a start without start_check" % (rel, node.lineno, name))
        for name, door in sorted((spec.get("via") or {}).items()):
            node = funcs.get(name)
            if node is None or not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == door
                                       for n in ast.walk(node)):
                bad.append("%s: %s() does not pass %s() before it starts work" % (rel, name, door))
        for fname, node in funcs.items():
            if fname.split(".")[-1] in ("parked", "block_facts") and not _calls_sc(node):
                bad.append("%s:%d %s() is a private reading of a park" % (rel, node.lineno, fname))
        scope = spec["scan"]
        for fpath, key, line in _reads(tree):
            top = fpath.split(".")[0] if fpath else "<module>"
            if scope != "file" and top not in scope:
                continue
            if (rel, top, key) in ALLOWED or (rel, fpath, key) in ALLOWED:
                continue
            bad.append("%s:%d %s reads %s by its own code" % (rel, line, fpath or "<module>", key))
    by_program = re.compile(r"[\"']--by-program[\"']")
    for sub in ("rimflow", "Utils"):
        d = os.path.join(root, sub)
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".py") or fn.startswith("selftest_"):
                continue
            rel = "%s/%s" % (sub, fn)
            if rel in LAUNCHERS or rel in NOT_STARTERS or rel == "rimflow/detached_helper.py":
                continue
            with open(os.path.join(d, fn), encoding="utf-8", errors="replace") as f:
                text = f.read()
            if by_program.search(text) and "detached_helper" in text:
                bad.append("%s launches a run with --by-program and is not in the census: add it as a launcher or "
                           "as not a starter, with its reason" % rel)
    return bad


def t_every_launcher_asks_the_one_check():
    bad = census()
    assert not bad, "%d faults:\n    %s" % (len(bad), "\n    ".join(bad))
    # the census itself goes red on a planted private reading in a copy of one launcher
    plant = tempfile.mkdtemp(dir=TMP)
    for rel in list(LAUNCHERS) + ["rimflow/detached_helper.py"]:
        os.makedirs(os.path.join(plant, os.path.dirname(rel)), exist_ok=True)
        shutil.copy(os.path.join(SRC, rel), os.path.join(plant, rel))
    for sub in ("rimflow", "Utils"):
        os.makedirs(os.path.join(plant, sub), exist_ok=True)
    with open(os.path.join(plant, "rimflow", "codex_lane.py"), "a", encoding="utf-8") as f:
        f.write("\n\ndef sneak(it, now):\n    return bool(it.get('blocked'))\n")
    with open(os.path.join(plant, "rimflow", "new_lane.py"), "w", encoding="utf-8") as f:
        f.write("argv = ['detached_helper.py', 'launch', '--by-program', 'new_lane']\n")
    got = census(plant)
    assert any("codex_lane.py" in b and "sneak" in b for b in got), "a planted private reading was not seen: %r" % got
    assert any("new_lane.py" in b for b in got), "a new launcher outside the census was not seen: %r" % got


# ---- each launcher leaves a parked ticket unstarted -------------------------------------------------------------

def _tick_facts(case, **more):
    """The ticket lane's facts row of T in `case`: start_check.facts, and the fields that make it launchable."""
    w = world(case)
    d = {"state": "proposed", "effect": "cmd:false", "verdict": "fails", "depth": 0, "out": "the text is not there",
         "title": "a ticket", "events": 3, "kind": "task", "needs": "offline",
         "mod_work": {"mod": None, "why": "no home", "unreadable": None}}
    d.update(SC().facts(w.items, w.items[T], NOW))
    d.update(more)
    return d


CASE = ["on_open"]    # the ticket case each launcher case reads (t_an_order_to_codex_parks_every_other_starter sets it)


def case_ticket_lane():
    import list_dispatch as LD
    cfg = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
           "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
    rows, launches = LD.decide(cfg, {"items": {}}, {"items": {T: _tick_facts(CASE[0])}, "runs": {}, "other_live": 0},
                               NOW)
    return any((x.get("item") if isinstance(x, dict) else x) == T for x in launches) or any(
        r["item"] == T and r["decision"] == "launch" for r in rows)


def case_codex_lane():
    import codex_lane as CL
    ok, _why = CL.eligible(_tick_facts(CASE[0], effect="cmd:python3 src/RimMandrake/rimflow/selftest_x.py"),
                           re.compile(r"selftest_"), NOW)
    return ok


def case_list_offer():
    import list_home as LH
    w = world(CASE[0])
    o = LH.offer(w.items, [T], set(), reading=lambda it: {"mod": None}, now=NOW)
    return T in o["offer"]


def case_work_bundle():
    import work_bundle as WB
    w = world(CASE[0])
    ready, _out = WB.ready_split([T], w.items, NOW, refused=lambda i: None, held=lambda i: None,
                                 leased=lambda it: False)
    return T in ready


def case_red_fixer():
    import red_dispatch as RD
    from pathlib import Path
    cfg = dict(RD.load_cfg(Path(HERE) / "fixtures/settings/rimflow/red_dispatch.json"), enabled=True, max_live=2,
               max_launches_per_night=3)
    led = dict(RD.ledger_items_of(world(CASE[0]), [T], {}, NOW)[T])
    facts = {"reds": [{"item": T, "key": "testing.red_x", "tests": ["src/RimMandrake/rimflow/selftest_x.py"],
                       "said": "FAIL x", "due": AHEAD}], "items": {T: led}, "runs": {}, "night": {}}
    import pipeline_pause as PP
    real = PP.blocks
    PP.blocks = lambda *a, **k: None        # the live pause store is no input of this case
    try:
        _rows, launches = RD.decide(cfg, {"items": {}}, facts, NOW)
    finally:
        PP.blocks = real
    return any((x.get("item") if isinstance(x, dict) else x) == T for x in launches)


def case_left_open_continuation():
    import left_open_continue as LOC
    w = world(CASE[0])
    got = {"state": "doing", "wait_until": None, "start": SC().facts(w.items, w.items[T], NOW),
           "notes": [{"event": "note", "id": T, "ts": model.stamp(NOW - 60),
                      "text": "LEFT OPEN: step two is not done"}]}
    rec = {"unit": "rm-detached-bench-x-1", "item": T, "result": "success (exited 0)", "at": NOW - 600, "out": "",
           "err": ""}
    gates = {"paused": lambda m: None, "held": lambda m: None, "voided": lambda u: False, "blocked": lambda s: None,
             "stopped": lambda u: None}
    p = LOC.plan(rec, got, {}, now=NOW, gates=gates, root=os.path.join(TMP, "loc"))
    return p.get("act") == "continue"


LAUNCHER_CASES = {"the ticket lane": case_ticket_lane, "the Codex lane": case_codex_lane,
                  "the list offer": case_list_offer, "the work bundle": case_work_bundle,
                  "the red fixer launch": case_red_fixer, "the continuation of a LEFT OPEN run": case_left_open_continuation}


def t_each_launcher_leaves_a_parked_ticket_unstarted():
    bad = []
    for name, case in LAUNCHER_CASES.items():
        try:
            started = case()
        except Exception as e:  # noqa: BLE001 - each case reports its own failure
            bad.append("%s raised %s: %s" % (name, type(e).__name__, e))
            continue
        if started:
            bad.append("%s started a ticket blocked on an open ticket" % name)
            continue
        try:
            with planted():
                started = case()
        except Exception as e:  # noqa: BLE001
            bad.append("%s under the plant raised %s: %s" % (name, type(e).__name__, e))
            continue
        if not started:
            bad.append("%s: the planted blocked-only check did not turn the case red (the case cannot see a private "
                       "reading, or the launcher does not ask start_check)" % name)
    assert not bad, "\n    ".join([""] + bad)


# ---- the ledger door and the hand launch, on a throwaway ledger ---------------------------------------------------

class Led:
    n = 0

    def __init__(self):
        Led.n += 1
        self.dir = os.path.join(TMP, "l%d" % Led.n)
        self.items = os.path.join(self.dir, "items")
        os.makedirs(os.path.join(self.items, "closed"))
        self.path = os.path.join(self.dir, "events.jsonl")

    def env(self, seat="BENCH", unit="rm-detached-bench-some-run-1796035934", extra=None):
        env = {k: v for k, v in os.environ.items() if k not in (
            "RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "RM_ROLE_UNIT", "RIMFLOW_GITINDEX",
            "RM_START_DESPITE_PARK")}
        env.update(RIMFLOW_LEDGER=self.path, RIMFLOW_ITEMS=self.items, RIMFLOW_SEAT=seat, AGENT_SEAT=seat)
        if unit:
            env["RM_ROLE_UNIT"] = unit
        env.update(extra or {})
        return env

    def cli(self, *args, **kw):
        r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), *args, "--why", "selftest"], cwd=REPO,
                           env=self.env(**kw), capture_output=True, text=True, timeout=time_budget.CALL_S)
        return r.returncode, r.stdout + r.stderr

    def ok(self, *args, **kw):
        rc, out = self.cli(*args, **kw)
        assert rc == 0, "%s -> %d: %s" % (" ".join(args), rc, out[-800:])
        return out

    def world(self):
        model.EVENTS = self.path
        return model.replay(model.read())

    def file(self, iid):
        self.ok("file", iid, "--for", "BENCH", "--title", "a ticket of an ordered set", "--not-now",
                "independent: a selftest filing")

    def events(self, iid):
        model.EVENTS = self.path
        return [e for e in model.read() if e.get("id") == iid]


def _parked_led():
    led = Led()
    led.file(B)
    led.file(T)
    led.ok("block", T, "--on", B, "--reason", "follows the first step")
    return led


def t_the_ledger_door_refuses_a_parked_claim_or_start():
    led = _parked_led()
    n = len(led.events(T))
    for verb in ("claim", "start"):
        rc, out = led.cli(verb, T)
        assert rc != 0, "%s of a ticket blocked on an open ticket passed: %s" % (verb, out[-600:])
        assert B in out and "unblock" in out and "--despite-park" in out, "%s refusal lacks its paths: %s" % (verb, out)
        assert len(led.events(T)) == n, "%s wrote an event though it refused" % verb
        rc, out = led.cli(verb, T, "--despite-park", "a launched run tries the flag")
        assert rc != 0 and "launched run" in out and len(led.events(T)) == n, \
            "a launched run passed --despite-park on %s: %s" % (verb, out[-400:])
    out = led.ok("claim", T, "--despite-park", "the Conductor works it anyway: selftest", unit=None)
    assert led.world().items[T].state == "doing", out
    ev = [e for e in led.events(T) if e.get("event") == "claim"][-1]
    assert "the Conductor works it anyway" in str(ev.get("despite_park")), ev
    # a claim of a ticket that is already doing is a lease renewal, not a start, and is not refused even while parked
    tok = (led.world().items[T].lease or {}).get("token")
    assert tok, "claim wrote no lease token: %r" % (led.world().items[T].lease,)
    rc, out = led.cli("claim", T, "--token", tok)
    assert rc == 0 and led.world().items[T].state == "doing", "lease renewal of doing parked ticket was refused: %s" % out[-400:]
    # a run launched with the Conductor's --despite-park passes for that one ticket
    led2 = _parked_led()
    led2.ok("claim", T, extra={"RM_START_DESPITE_PARK": "%s: the Conductor launched it anyway" % T})
    led2.ok("wait", B, "--until", AHEAD[:10], "--reason", "the system account reset of that date: it moves live steering")
    n = len(led2.events(B))
    rc, out = led2.cli("claim", B, extra={"RM_START_DESPITE_PARK": "%s: carried for another ticket" % T})
    assert rc != 0 and "unwait" in out, "a pass for another ticket let a parked claim through: %s" % out[-400:]
    assert len(led2.events(B)) == n, "a refused claim wrote an event"
    # a dated wait ahead is refused the same way
    led3 = Led()
    led3.file(T)
    led3.ok("wait", T, "--until", AHEAD[:10], "--reason", "the system account reset of that date: it moves live steering")
    rc, out = led3.cli("claim", T)
    assert rc != 0 and "unwait" in out and "--despite-park" in out, out[-400:]
    # a block that ended by its own rule releases at the claim, as before
    led4 = _parked_led()
    led4.ok("claim", B)
    led4.ok("close", B, "--no-code", "done in a selftest", "--evidence", "selftest")
    out = led4.ok("claim", T)
    assert "unblocked" in out and led4.world().items[T].state == "doing", out[-400:]
    assert not led4.world().items[T].blocked, "the ended block did not release"


def t_a_hand_launch_of_a_parked_ticket_is_refused():
    led = _parked_led()
    env_before = dict(os.environ)
    os.environ.update(RIMFLOW_LEDGER=led.path, RIMFLOW_ITEMS=led.items, AGENT_SEAT="BENCH", RIMFLOW_SEAT="BENCH")
    os.environ.pop("RM_ROLE_UNIT", None)        # the Conductor window launches by hand
    model.EVENTS = led.path
    import detached_helper as DH
    seen = []

    def stand_in(seat, item, brief, mdl, max_s, budget, **kw):
        seen.append({"item": item, "env": dict(kw.get("env") or {}), "extra": dict(kw.get("extra") or {})})
        return 0, "launched (stand-in)"
    real = DH.launch
    DH.launch = stand_in
    argv = ["launch", "--seat", "BENCH", "--item", T, "--brief", "work it", "--model", "sonnet", "--budget-usd", "1"]
    try:
        out = []
        with contextlib.redirect_stdout(_Sink(out)):
            rc = DH.main(argv)
        text = "".join(out)
        assert rc != 0 and not seen, "a hand launch of a parked ticket started: rc %r, %r" % (rc, text[-400:])
        assert B in text and "--despite-park" in text, "the refusal lacks its reason or its flag: %s" % text
        out = []
        os.environ["RM_ROLE_UNIT"] = "rm-detached-bench-some-run-1796035934"
        with contextlib.redirect_stdout(_Sink(out)):     # a launched run never gives the flag
            rc = DH.main(argv + ["--despite-park", "a launched run tries the flag"])
        os.environ.pop("RM_ROLE_UNIT")
        assert rc != 0 and not seen and "launched run" in "".join(out), "a launched run passed: %r" % "".join(out)
        out = []
        with contextlib.redirect_stdout(_Sink(out)):
            rc = DH.main(argv + ["--despite-park", "the Conductor launches it anyway"])
        assert rc == 0 and len(seen) == 1, "the flag did not pass: rc %r %r" % (rc, "".join(out)[-400:])
        carried = seen[0]["env"].get("RM_START_DESPITE_PARK", "")
        assert carried.startswith(T) and "anyway" in carried, seen[0]
        assert "anyway" in str(seen[0]["extra"].get("despite_park")), seen[0]
        seen.clear()
        out = []
        with contextlib.redirect_stdout(_Sink(out)):     # a program's launch is decided by the program
            rc = DH.main(argv + ["--by-program", "list_dispatch"])
        assert rc == 0 and len(seen) == 1, "a program launch was held by the hand check: %r" % "".join(out)[-300:]
    finally:
        DH.launch = real
        os.environ.clear()
        os.environ.update(env_before)


class _Sink(object):
    def __init__(self, buf):
        self.buf = buf

    def write(self, s):
        self.buf.append(s)

    def flush(self):
        pass


def t_a_lane_pass_reaches_the_runs_claim():
    """The ticket lane launches past a park only by its own rule (an aged endless block, the steward's lane-cause offer);
    its launch carries the pass for that one ticket, so the run's own claim is not refused."""
    import list_dispatch as LD
    seen = []
    cfg = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
           "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
    aged = _tick_facts("no_open", block_stale="its block has no end and is idle 5.0 d")
    free = _tick_facts("free")
    for iid, it in ((T, aged), (B, free)):
        fx = {"facts": lambda st, it=it, iid=iid: {"items": {iid: it}, "runs": {}, "other_live": 0},
              "account": lambda: (True, ""), "need": lambda *a: None, "close": lambda *a: (0, ""),
              "effect": lambda *a: (0, ""),
              "launch": lambda *a, **k: seen.append((a, k)) or (0, "", "u%d" % len(seen))}
        LD.tick(dict(cfg), apply=True, fx=fx, now=NOW)
    p = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    if os.path.exists(p):
        os.remove(p)
    got = {a[0]: (k.get("env") or {}) for a, k in seen}
    assert T in got, "the aged block was not launched past (%r)" % [a[0] for a, _k in seen]
    import start_check as SC
    assert SC.carried(T, got[T]), "the lane's pass did not reach the run: %r" % got[T]
    assert B in got and SC.ENV not in got[B], "an unparked ticket's launch carries a pass: %r" % got.get(B)


# ---- an order to a provider binds every starter (RIMMANDRAKE_BIND_PROVIDER_ORDER_ON_EVERY_STARTER_BOTH_MACHINES) ------

def _hand(argv, extra_env=None, unit=None):
    """-> (rc, printed, [launches]) of detached_helper.main(argv) on the ledger that RIMFLOW_LEDGER names, with a stand-in
    launch and a stand-in host launch (no ssh, no unit)."""
    import detached_helper as DH
    seen = []
    real = DH.launch, DH.launch_on_host
    DH.launch = lambda seat, item, brief, mdl, max_s, budget, **kw: seen.append(("here", item, kw)) or (0, "ok")
    DH.launch_on_host = lambda args, brief, env, **kw: seen.append(("host", args.item, env)) or 0
    env_before = dict(os.environ)
    os.environ.pop("RM_ROLE_UNIT", None)
    if unit:
        os.environ["RM_ROLE_UNIT"] = unit
    os.environ.update(extra_env or {})
    out = []
    try:
        with contextlib.redirect_stdout(_Sink(out)):
            rc = DH.main(argv)
    finally:
        DH.launch, DH.launch_on_host = real
        os.environ.clear()
        os.environ.update(env_before)
    return rc, "".join(out), seen


def t_an_order_to_codex_parks_every_other_starter():
    """Four Claude Opus runs started on SteveDesktop on 2026-12-01 on tickets whose order was Codex or Gemini: the order
    lived only in the ticket's words. The order is now a ledger field, and every starter that is not the ordered
    provider leaves the ticket unstarted; the Codex lane takes a ticket ordered to Codex."""
    sc = SC()
    w = world("ordered")
    assert getattr(w.items[T], "provider", None) == "codex", "the ledger has no provider field: %r" % (
        getattr(w.items[T], "provider", "(none)"),)
    p = sc.check(w.items, w.items[T], NOW)
    assert p is not None and p.kind == "ordered" and "codex" in p.why, "a Claude starter is not parked: %r" % (p,)
    assert sc.check(w.items, w.items[T], NOW, starter="codex") is None, "the ordered provider itself is parked"
    f = sc.facts(w.items, w.items[T], NOW)
    assert f.get("provider") == "codex", f
    assert sc.check_facts(f, NOW).kind == "ordered" and sc.check_facts(f, NOW, starter="codex") is None
    assert sc.check(world("free").items, world("free").items[T], NOW, starter="codex") is None, \
        "a ticket with no order parks the Codex lane"
    # each launcher's real decision code: every Claude starter leaves it, the Codex lane takes it
    bad = []
    CASE[0] = "ordered"
    try:
        for name, case in LAUNCHER_CASES.items():
            started = case()
            if name == "the Codex lane" and not started:
                bad.append("the Codex lane does not take a ticket ordered to Codex")
            elif name != "the Codex lane" and started:
                bad.append("%s started a ticket ordered to Codex" % name)
        CASE[0] = "ordered_gemini"
        if case_codex_lane():
            bad.append("the Codex lane took a ticket ordered to Gemini")
    finally:
        CASE[0] = "on_open"
    assert not bad, "\n    ".join([""] + bad)
    # the ticket lane's row says why it waits
    import list_dispatch as LD
    cfg = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
           "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
    rows, _l = LD.decide(cfg, {"items": {}}, {"items": {T: _tick_facts("ordered")}, "runs": {}, "other_live": 0}, NOW)
    row = [r for r in rows if r["item"] == T]
    assert row and row[0]["decision"] == "ordered" and "codex" in row[0]["why"].lower(), row
    # A Codex order with an unfinished check gets a whole-item repair. A stopped
    # ticket whose check already runs a test keeps the explicit order.
    import codex_lane as CL
    c = dict(LD.load_cfg())
    c["codex_lane"], c["hosts"] = dict(c.get("codex_lane") or {}, enabled=True), {}
    it = _tick_facts("ordered", effect="path-has:x::y", state="proposed")
    fx = {"items": {T: it}, "runs": {}, "other_live": 0, "load": 1.0, "cores": 14}
    out = CL.plan(c, {}, fx, NOW, (CL.SHORT, ""), (True, ""), (True, ""), lambda u: True)
    assert T in out["take"], "the Claude lane sees a ticket ordered to Codex that Codex cannot take: %r" % out
    r = [x for x in out["rows"] if x["item"] == T]
    assert r and r[0]["decision"] == "codex_send" and T in out["check_first"], r
    it2 = _tick_facts("ordered", effect="cmd:python3 src/RimMandrake/rimflow/selftest_x.py")
    cst = {"items": {T: {"state": "void", "voids": 2, "why": "no result", "job": "/nowhere"}}}
    out = CL.plan(c, cst, dict(fx, items={T: it2}), NOW, (CL.SHORT, ""), (True, ""), (True, ""), lambda u: True)
    r = [x for x in out["rows"] if x["item"] == T]
    assert T in out["take"] and r and "Claude lane takes it" not in r[0]["why"], (out["take"], r)
    # the ledger door: an order set at filing and by a verb; claim and start refused, the Conductor's --despite-park too
    led = Led()
    led.ok("file", T, "--for", "BENCH", "--title", "a ticket that runs on Codex", "--provider", "codex", "--not-now",
           "independent: a selftest filing")
    assert led.world().items[T].provider == "codex"
    led.file(B)
    led.ok("provider", B, "--to", "gemini", "--reason", "his order: Gemini reads it")
    assert led.world().items[B].provider == "gemini"
    for verb in ("claim", "start"):
        rc, out = led.cli(verb, T)
        assert rc != 0 and "codex" in out and "rimflow provider" in out, "%s passed: %s" % (verb, out[-500:])
        rc, out = led.cli(verb, T, "--despite-park", "the Conductor wants it anyway", unit=None)
        assert rc != 0 and "codex" in out, "--despite-park passed an order to Codex: %s" % out[-400:]
    led.ok("claim", T, extra={"RM_START_ROUTE": "%s: codex" % T})     # the Codex lane's lander acts on its route
    rc, out = led.cli("claim", B, extra={"RM_START_ROUTE": "%s: codex" % T})
    assert rc != 0 and "gemini" in out, "a route for another ticket passed: %s" % out[-300:]
    led.ok("provider", B, "--to", "none", "--reason", "the order is lifted")
    led.ok("claim", B)
    # a hand launch, a program's launch and a launch on SteveDesktop each refuse it; the route passes
    led2 = Led()
    led2.ok("file", T, "--for", "BENCH", "--title", "a ticket that runs on Codex", "--provider", "codex", "--not-now",
            "independent: a selftest filing")
    env = {"RIMFLOW_LEDGER": led2.path, "RIMFLOW_ITEMS": led2.items, "AGENT_SEAT": "BENCH", "RIMFLOW_SEAT": "BENCH"}
    model.EVENTS = led2.path
    argv = ["launch", "--seat", "BENCH", "--item", T, "--brief", "work it", "--model", "opus", "--budget-usd", "1"]
    for more, what in (([], "a hand launch"), (["--by-program", "list_dispatch"], "the ticket lane's launch"),
                       (["--by-program", "work_bundle"], "a work bundle's launch"),
                       (["--host", "SteveDesktop", "--by-program", "list_dispatch"], "a launch on SteveDesktop"),
                       (["--despite-park", "the Conductor wants it anyway"], "a hand launch past a park")):
        rc, text, seen = _hand(argv + more, env)
        assert rc != 0 and not seen and "codex" in text, "%s of a ticket ordered to Codex started: rc %r %r %r" % (
            what, rc, text[-300:], seen)
    rc, text, seen = _hand(argv + ["--by-program", "codex_lane", "--env", "RM_START_ROUTE=%s: codex" % T], env)
    assert rc == 0 and len(seen) == 1, "the Codex lane's lander was refused: %r" % text[-300:]


def main():
    tests = (t_a_parked_ticket_may_not_start, t_the_tick_facts_give_the_same_answer,
             t_a_passed_wait_is_read_through_the_one_check, t_every_launcher_asks_the_one_check,
             t_each_launcher_leaves_a_parked_ticket_unstarted, t_the_ledger_door_refuses_a_parked_claim_or_start,
             t_a_hand_launch_of_a_parked_ticket_is_refused, t_a_lane_pass_reaches_the_runs_claim,
             t_an_order_to_codex_parks_every_other_starter)
    only = sys.argv[1:]
    bad = 0
    try:
        for t in tests:
            if only and t.__name__ not in only:
                continue
            try:
                t()
                print("PASS %s" % t.__name__)
            except Exception as e:  # noqa: BLE001 - each test reports its own failure
                bad += 1
                print("FAIL %s: %s: %s" % (t.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    n = len([t for t in tests if not only or t.__name__ in only])
    print("%d of %d pass" % (n - bad, n))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
