#!/usr/bin/env python3
"""selftest_list_shape.py - the Workshop Pipeline's Shape stage (list_shape.py, `rimflow shape`, the lane's Shape lines).

Item RIMMANDRAKE_BUILD_SHAPE_STAGE_CHECK_TESTS_THE_NEED_NOT_PAPER; page design/specs/2026-11-23-list-shape/boundary.md
(each t_ function is one promise of it, by name). Offline: a throwaway ledger (RIMFLOW_LEDGER / RIMFLOW_ITEMS), a
throwaway check root, fake lane facts and a fake launch. Written before the code; seen failing on the base
(list_shape.py absent, `rimflow shape` unknown).
"""
import atexit
import json
import os
# The door refuses a read of the live load (rimflow/test_process.DOOR_MARK; selftest_live_read_guard.py): this test
# brings a quiet machine, so no verdict here moves with the load.
os.getloadavg = lambda: (0.5, 0.5, 0.5)
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLI = os.path.join(HERE, "cli.py")
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="ls_selftest_ld_")
atexit.register(shutil.rmtree, os.environ["RM_LIST_DISPATCH_DIR"], ignore_errors=True)

FAILS = []
X = {}
NOW = 1_800_000_000.0
CFG = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
       "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
R_OK = {"who": "owner", "ask": "pick one of two designs", "resumes": "his card answer"}


def chk(fn, what):
    try:
        cond = fn()
    except Exception as e:  # noqa: BLE001
        cond, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, str(e)[:300])
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def LS():
    import list_shape
    return list_shape


OUTSIDE = []     # starts in this process that read another machine (ssh) or the live repo's history (git log)


def count_outside_starts():
    real = subprocess.run

    def run(cmd, *a, **k):
        words = [str(c) for c in cmd] if isinstance(cmd, (list, tuple)) else str(cmd).split()
        if words and (os.path.basename(words[0]) == "ssh" or (os.path.basename(words[0]) == "git" and "log" in words)):
            OUTSIDE.append(" ".join(words)[:120])
        return real(cmd, *a, **k)
    subprocess.run = run


def page(name, text):
    p = os.path.join(X["root"], name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def cli(*args, seat="BENCH", unit=None):
    env = dict(os.environ)
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "RM_ROLE_UNIT"):
        env.pop(k, None)
    env["RIMFLOW_SEAT"] = seat
    if unit:
        env["RM_ROLE_UNIT"] = unit
    r = subprocess.run([sys.executable, CLI] + list(args), cwd=REPO, env=env, capture_output=True, text=True,
                       timeout=180, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def holds_cli(iid):
    r = subprocess.run([sys.executable, os.path.join(HERE, "list_shape.py"), "holds", iid], cwd=REPO,
                       env=dict(os.environ), capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def events():
    import model as LM
    LM.EVENTS = os.environ["RIMFLOW_LEDGER"]
    return LM.read()


def world():
    import model as LM
    LM.EVENTS = os.environ["RIMFLOW_LEDGER"]
    LM.ITEMS = os.environ["RIMFLOW_ITEMS"]
    LM.CLOSED = os.path.join(LM.ITEMS, "closed")
    return LM.replay()


def file_item(iid, effect=None):
    args = ["file", iid, "--for", "BENCH", "--title", "t " + iid, "--why", "selftest"]
    if effect:
        args += ["--effect", effect]
    return cli(*args)


def part(name="p1", effect="path-has:sh/page.md::DONE MARK", fooled_by="the mark in an appendix", route=None, **kw):
    d = {"name": name, "effect": effect, "fooled_by": fooled_by, "route": route}
    d.update(kw)
    return d


def lane_it(**kw):
    d = {"state": "proposed", "blocked": False, "effect": None, "verdict": None, "depth": 0, "waits_on": [],
         "title": "a title", "shape_due": True, "shape_why": "named for Shape", "route": None}
    d.update(kw)
    return d


# ---- the promises ---------------------------------------------------------------------------------------------------


def t_shaped_means_every_part_has_a_check_or_a_full_route():
    s = LS().shaped
    chk(lambda: s([part("a"), part("b", effect=None, fooled_by=None, route=R_OK)])["shaped"] is True,
        "a check part and a routed part: shaped")
    chk(lambda: s([part("a"), part("b", effect=None, fooled_by=None)])["unshaped"] == ["b"],
        "a part with neither is named in unshaped")
    chk(lambda: s([part("a", effect="this is not a check")])["unshaped"] == ["a"],
        "a check text a program cannot read is not a check")
    chk(lambda: s([part("a", effect=None, route={"who": "someone", "ask": "x", "resumes": "y"})])["shaped"] is False,
        "a route to nobody we know is not a hand-over")
    chk(lambda: s([part("a", effect=None, route={"who": "judge", "ask": "", "resumes": "y"})])["shaped"] is False,
        "a route that asks nothing is not a hand-over")
    chk(lambda: s([part("a", effect=None, route={"who": "conductor", "ask": "choose", "resumes": " "})])["unshaped"] == ["a"],
        "a route that does not say what resumes the item is not a hand-over")
    chk(lambda: s([])["shaped"] is False and s(None)["shaped"] is False, "no parts is not shaped")
    chk(lambda: s(["not a dict"])["shaped"] is False, "a part that is not an object is not shaped")


def t_weak_is_a_mark_never_a_stop():
    r = LS().shaped([part("a", fooled_by=None), part("b", fooled_by="  ")])
    chk(lambda: r["weak"] == ["a", "b"] and r["shaped"] is True, "a check with no fooled_by line is weak and shaped")
    iid = "RIMMANDRAKE_TEST_SHAPE_WEAK_IS_WRITTEN"
    file_item(iid)
    page("sh/page.md", "nothing yet\n")
    n0 = len(events())
    rc, out = cli("shape", iid, "--parts", json.dumps([part("a", fooled_by=None)]), "--why", "selftest")
    chk(lambda: rc == 0 and len(events()) == n0 + 1, "a weak split is written (rc %d: %s)" % (rc, out[-300:]))
    chk(lambda: "weak" in out.lower() and "a" in out, "the write names the weak part (%s)" % out[-200:])


def t_the_shape_write_refuses_an_unshaped_split_and_names_the_repair():
    iid = "RIMMANDRAKE_TEST_SHAPE_REFUSES_UNSHAPED"
    file_item(iid)
    page("sh/page.md", "nothing yet\n")
    n0 = len(events())
    rc, out = cli("shape", iid, "--parts", json.dumps([part("good"), part("lost_part", effect=None, fooled_by=None)]),
                  "--why", "selftest")
    chk(lambda: rc != 0 and len(events()) == n0, "an unshaped split is refused and nothing is written (rc %d)" % rc)
    chk(lambda: "lost_part" in out and "route" in out and "judge" in out,
        "the refusal names the part and the repair (%s)" % out[-300:])
    rc, out = cli("shape", iid, "--parts", "[not json", "--why", "selftest")
    chk(lambda: rc != 0 and len(events()) == n0, "an unreadable list is refused, nothing written (rc %d)" % rc)
    rc, out = cli("shape", iid, "--parts", json.dumps([part("a")]), "--size", "huge", "--why", "selftest")
    chk(lambda: rc != 0 and len(events()) == n0, "a size other than small or large is refused (rc %d)" % rc)


def t_each_check_part_is_seen_failing():
    iid = "RIMMANDRAKE_TEST_SHAPE_EACH_PART_SEEN_FAILING"
    file_item(iid)
    page("sh/done.md", "DONE MARK\n")
    page("sh/page.md", "nothing yet\n")
    n0 = len(events())
    rc, out = cli("shape", iid, "--parts", json.dumps([part("open"), part("already", effect="path-has:sh/done.md::DONE MARK")]),
                  "--why", "selftest")
    chk(lambda: rc != 0 and len(events()) == n0 and "already" in out,
        "a part whose check holds now, with no holds_why, is refused by name (rc %d: %s)" % (rc, out[-300:]))
    rc, out = cli("shape", iid, "--parts", json.dumps([part("vac", effect="cmd:true")]), "--why", "selftest")
    chk(lambda: rc != 0 and len(events()) == n0, "a vacuous check part is refused (rc %d)" % rc)
    rc, out = cli("shape", iid, "--parts", json.dumps([part("open"), part("already", effect="path-has:sh/done.md::DONE MARK",
                                                                          holds_why="done before it was filed")]),
                  "--why", "selftest")
    chk(lambda: rc == 0 and len(events()) == n0 + 1, "a holds_why lets a part that holds in (rc %d: %s)" % (rc, out[-300:]))


def t_the_item_check_covers_every_part():
    ic = LS().item_check
    hc = "cmd:python3 src/RimMandrake/rimflow/list_shape.py holds X"
    chk(lambda: ic("X", [part("a", effect="cmd:test -f x")]) == "cmd:test -f x", "one check part: the item check is its check")
    chk(lambda: ic("X", [part("a"), part("b")]) == hc, "two check parts: the holds command")
    chk(lambda: ic("X", [part("a"), part("b", effect=None, route=R_OK)]) == hc, "a check part and a route: the holds command")
    chk(lambda: ic("X", [part("a", effect=None, route=R_OK)]) is None, "all routed: no item check")


def t_holds_keeps_fails_apart_from_could_not_look():
    page("sh/h1.md", "MARK ONE\n")
    page("sh/h2.md", "MARK TWO\n")
    hp = LS().holds_parts
    root = X["root"]
    p1 = part("one", effect="path-has:sh/h1.md::MARK ONE")
    p2 = part("two", effect="path-has:sh/h2.md::MARK TWO")
    pf = part("missing", effect="path-has:sh/h1.md::NOT THERE")
    pu = part("blind", effect="path-lacks:sh/absent.md::x")
    pr = part("routed", effect=None, route=R_OK)
    chk(lambda: hp([p1, p2], root)[0] == 0, "every part holds: 0")
    chk(lambda: hp([p1, pf], root)[0] == 1, "one part fails: 1")
    chk(lambda: hp([p1, pr], root)[0] == 1, "a routed part: 1")
    chk(lambda: hp([p1, pu], root)[0] == 2, "a part unmeasured and none failing: 2")
    chk(lambda: hp([pu, pf], root)[0] == 1, "a part fails beside an unmeasured one: 1 (the fail is known)")
    chk(lambda: hp([], root)[0] == 2 and hp(None, root)[0] == 2, "no parts: 2, never 0")
    rc, out = holds_cli("RIMMANDRAKE_TEST_SHAPE_NEVER_FILED_AT_ALL")
    chk(lambda: rc == 2, "holds on an item never filed: 2 (rc %d: %s)" % (rc, out[-200:]))
    iid = "RIMMANDRAKE_TEST_SHAPE_HOLDS_CLI_READS_PARTS"
    file_item(iid)
    rc, out = holds_cli(iid)
    chk(lambda: rc == 2, "holds on an item with no parts: 2 (rc %d)" % rc)
    page("sh/h3.md", "nothing\n")
    rc, out = cli("shape", iid, "--parts", json.dumps([part("a", effect="path-has:sh/h3.md::THREE"),
                                                       part("b", effect="path-has:sh/h3.md::FOUR")]), "--why", "selftest")
    rc1, out1 = holds_cli(iid)
    page("sh/h3.md", "THREE FOUR\n")
    rc2, out2 = holds_cli(iid)
    chk(lambda: rc == 0 and rc1 == 1 and rc2 == 0,
        "holds reads the item's parts from the ledger: fails, then holds (%d %d %d: %s)" % (rc, rc1, rc2, out1[-200:]))


def t_the_ledger_carries_the_shape():
    iid = "RIMMANDRAKE_TEST_SHAPE_LEDGER_CARRIES_IT"
    file_item(iid)
    page("sh/page.md", "nothing yet\n")
    rc, out = cli("shape", iid, "--parts", json.dumps([part("a"), part("b", effect=None, fooled_by=None, route=R_OK)]),
                  "--size", "large", "--why", "selftest")
    it = world().items.get(iid)
    chk(lambda: rc == 0 and it.shape and [p["name"] for p in it.shape["parts"]] == ["a", "b"]
        and it.shape["size"] == "large", "the parts and the size replay into Item.shape (rc %d: %s)" % (rc, out[-200:]))
    chk(lambda: it.effect == "cmd:python3 src/RimMandrake/rimflow/list_shape.py holds %s" % iid,
        "the derived check replays into Item.effect (%s)" % it.effect)
    rc, out = cli("shape", iid, "--parts", json.dumps([part("b", effect=None, fooled_by=None, route=R_OK)]), "--why",
                  "selftest")
    it = world().items.get(iid)
    chk(lambda: rc == 0 and it.effect is None and LS().first_route(it.shape["parts"]) == R_OK,
        "a split that is all routed leaves no check, and first_route reads the route (rc %d, effect %s)" % (rc, it.effect))
    chk(lambda: it.shape["size"] == "small", "the size defaults to small")


def t_the_test_reads_no_other_machine():
    chk(lambda: not OUTSIDE, "the run started no ssh and no git log of the live repo (%d: %s)" % (len(OUTSIDE), OUTSIDE[:2]))


def main():
    count_outside_starts()
    top = tempfile.mkdtemp(prefix="selftest_list_shape_")
    X.update(root=os.path.join(top, "root"))
    os.makedirs(X["root"])
    keys = ("RIMFLOW_LEDGER", "RIMFLOW_ITEMS", "RIMFLOW_GITINDEX", "RIMFLOW_PROBE", "RM_LIST_EFFECT_ROOT",
            "RM_CONTROL_DB", "RM_PIPELINE_PAUSE_FILE", "RM_DISPATCHER_STATE", "RM_ROLE_UNIT", "RM_WORK_BUNDLE_DIR",
            "RM_LIST_DISPATCH_CFG")
    saved = {k: os.environ.get(k) for k in keys}
    os.environ.update(RIMFLOW_LEDGER=os.path.join(top, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(top, "items"),
                      RIMFLOW_GITINDEX="off", RIMFLOW_PROBE="no-reading", RM_LIST_EFFECT_ROOT=X["root"],
                      RM_CONTROL_DB=os.path.join(top, "control.db"),
                      RM_PIPELINE_PAUSE_FILE=os.path.join(top, "pause.json"),
                      RM_DISPATCHER_STATE=os.path.join(top, "dstate"), RM_WORK_BUNDLE_DIR=os.path.join(top, "wb"),
                      RM_LIST_DISPATCH_CFG=os.path.join(top, "list_dispatch.json"))
    with open(os.environ["RM_LIST_DISPATCH_CFG"], "w", encoding="utf-8") as f:
        f.write("{}")       # no game work pause: the shipped pause never decides a test's shape write
    import control as C
    import control_settings as CS
    C.init(os.environ["RM_CONTROL_DB"])
    CS.seed_fixture_store(os.environ["RM_CONTROL_DB"])
    os.environ.pop("RM_ROLE_UNIT", None)
    os.makedirs(os.environ["RIMFLOW_ITEMS"])
    try:
        for t in (t_shaped_means_every_part_has_a_check_or_a_full_route,
                  t_weak_is_a_mark_never_a_stop,
                  t_the_shape_write_refuses_an_unshaped_split_and_names_the_repair,
                  t_each_check_part_is_seen_failing,
                  t_the_item_check_covers_every_part,
                  t_holds_keeps_fails_apart_from_could_not_look,
                  t_the_ledger_carries_the_shape,
                  t_the_test_reads_no_other_machine):
            try:
                t()
            except Exception as e:  # noqa: BLE001
                chk(lambda: False, "%s (raised %s: %s)" % (t.__name__, type(e).__name__, str(e)[:300]))
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(top, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
