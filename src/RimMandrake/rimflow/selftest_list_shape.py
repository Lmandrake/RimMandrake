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


def LD():
    import list_dispatch
    return list_dispatch


OUTSIDE = []     # starts in this process that read another machine (ssh) or the live repo's history (git log)


def count_outside_starts():
    real = subprocess.run

    def run(cmd, *a, **k):
        words = [str(c) for c in cmd] if isinstance(cmd, (list, tuple)) else str(cmd).split()
        if words and (os.path.basename(words[0]) == "ssh" or (os.path.basename(words[0]) == "git" and "log" in words)):
            OUTSIDE.append(" ".join(words)[:120])
        return real(cmd, *a, **k)
    subprocess.run = run


def gather(st):
    """-> list_dispatch.gather(st) with no host read and no readiness list read: these tests read the item rows, never
    a host's room or a mod's readiness list. Each gather read SteveDesktop five times over ssh and the live repo's
    git log once (waste read 196, 2026-12-16: 25 ssh starts and 5 git logs in one run)."""
    ld = LD()
    keep = ld.host_facts, ld.readiness_texts
    ld.host_facts = lambda cfg, live, runner=None: ld.host_facts_unread(cfg, live, "not read by this test")
    ld.readiness_texts = lambda root=None: {}
    try:
        return ld.gather(st)
    finally:
        ld.host_facts, ld.readiness_texts = keep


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


def decide(items, runs=None, st=None, cfg=None, account=(True, ""), **top):
    facts = {"items": items, "runs": runs or {}, "other_live": 0}
    facts.update(top)
    st = st if st is not None else {"items": {}}
    rows, launches = LD().decide(dict(cfg or CFG), st, facts, NOW, account=account)
    return {r["item"]: r for r in rows}, launches, st


# ---- the promises ---------------------------------------------------------------------------------------------------

def t_an_item_filed_with_its_check_never_enters_shape():
    chk(lambda: LS().needs_shape_run({"effect": "cmd:false", "route": None, "parts": None}) is False,
        "an item with its check needs no Shape run")
    chk(lambda: LS().due({"effect": "cmd:false", "named": True, "filed": NOW - 9e5}, {"shape_from": 0}, NOW)[0] is False,
        "an item with its check is never due for Shape, even when named")
    rows, launches, _ = decide({"A": lane_it(effect="cmd:false", verdict="fails", shape_due=False)})
    chk(lambda: rows["A"]["decision"] == "launch" and rows["A"].get("kind") != "shape",
        "the lane decides on an item with a check as before: a Work run (%s)" % rows["A"])


def t_a_routed_item_needs_no_shape_run():
    chk(lambda: LS().needs_shape_run({"effect": None, "route": R_OK, "parts": None}) is False,
        "an item with a full route needs no Shape run")
    rows, launches, _ = decide({"A": lane_it(route=R_OK, shape_due=False)})
    why = rows["A"].get("why") or ""
    chk(lambda: rows["A"]["decision"] == "routed" and not launches, "a routed item reads routed, nothing launches")
    chk(lambda: "owner" in why and "pick one of two designs" in why and "his card answer" in why,
        "the routed row names who, what is asked and what resumes it (%s)" % why)
    rows, launches, _ = decide({"A": lane_it(effect="cmd:false", verdict="fails", route=R_OK, shape_due=False)})
    chk(lambda: rows["A"]["decision"] == "routed" and not launches,
        "an item whose check fails while a part is routed reads routed, and no Work run launches (%s)"
        % rows["A"]["decision"])
    acc = "src/x_accept.py"
    for s, kw in (({}, {"accept_s": None}), ({}, {"accept_s": 1.0}),
                  ({"adopt_refused": {"fp": [acc, 5], "why": "r"}}, {"accept_s": 1.0})):
        rows, launches, _ = decide({"A": lane_it(accept=acc, events=5, route=R_OK, shape_due=False, **kw)},
                                   st={"items": {"A": s}})
        chk(lambda: rows["A"]["decision"] == "routed" and not launches,
            "a routed item whose ## verify names an acceptance script reads routed, never adopted or refused (%s)"
            % rows["A"]["decision"])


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
    rc, out = cli("shape", iid, "--enter", "--why", "selftest: named")
    it = world().items.get(iid)
    chk(lambda: rc == 0 and it.shape_named, "--enter replays into Item.shape_named (rc %d: %s)" % (rc, out[-200:]))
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
    chk(lambda: rc == 0 and it.effect is None and LS().facts(it)["route"] == R_OK,
        "a split that is all routed leaves no check, and facts() reads the route (rc %d, effect %s)" % (rc, it.effect))
    chk(lambda: it.shape["size"] == "small", "the size defaults to small")


def t_old_items_enter_only_when_named():
    cfg = {"shape_from": NOW - 10 * 86400}
    due = LS().due
    old = {"effect": None, "route": None, "parts": None, "named": None, "filed": NOW - 20 * 86400}
    new_young = dict(old, filed=NOW - 3600)
    new_ripe = dict(old, filed=NOW - 2 * 86400)
    chk(lambda: due(old, cfg, NOW)[0] is False, "an old item, not named: not due")
    chk(lambda: due(dict(old, named=NOW - 60), cfg, NOW)[0] is True, "an old item, named: due")
    chk(lambda: due(new_young, cfg, NOW)[0] is True, "a new item an hour old: due (no wait by time)")
    chk(lambda: due(new_ripe, cfg, NOW)[0] is True, "a new item two days old: due")
    chk(lambda: due(dict(new_ripe, route=R_OK), cfg, NOW)[0] is False, "a routed item: not due")
    chk(lambda: all(str(due(x, cfg, NOW)[1]).strip() for x in (old, new_young, new_ripe)), "each reading says why")
    chk(lambda: due(new_ripe, {}, NOW)[0] is False, "no shape_from set: no new item enters by itself")


def t_a_new_ticket_is_due_at_the_first_tick():
    """RIMMANDRAKE_REMOVE_FILER_GRACE_WINDOW_TICKETS_WAITED_A_DAY: red on main at 12:06 AM PST 2026-11-29: a ticket
    filed 5 minutes ago with no check read (False, 'its filer gets 24 h to close or claim it first')."""
    import time
    now = time.time()
    cfg = LD().load_cfg()
    got = LS().due({"effect": None, "route": None, "parts": None, "named": None, "filed": now - 300}, cfg, now)
    chk(lambda: got[0] is True, "the shipped config: a ticket filed 5 minutes ago with no check is due (%s)" % (got,))
    got = LS().due({"effect": None, "route": None, "parts": None, "named": None, "filed": NOW - 1, "kind": "task"},
                   {"shape_from": NOW - 86400}, NOW)
    chk(lambda: got[0] is True, "a task filed a second ago is due (%s)" % (got,))
    iid = "RIMMANDRAKE_TEST_SHAPE_NEW_TICKET_DUE_AT_FIRST_TICK"
    file_item(iid)
    cli("home", iid, "--home", "pipeline:shape-selftest", "--group", "intake", "--flag", "LOOKS CURRENT")
    import control as C
    C.init(os.environ["RM_CONTROL_DB"])     # an empty store of this test: no pause, nothing off (read, never "blind")
    g = gather({"items": {}})
    g["pool"] = None    # this machine's clone pool (its disk floor) is not this test's: it read pool_full on SteveDesktop
    d = (g["items"] or {}).get(iid) or {}
    chk(lambda: d.get("shape_due") is True, "the lane's tick facts: the new ticket is due for Shape (%s)"
        % {k: d.get(k) for k in ("shape_due", "shape_why")})
    # room for every due ticket of this test's ledger (the earlier tests filed other new tickets, due at once as well)
    rows, launches = LD().decide(dict(CFG, max_live=99), {"items": {}}, g, time.time())
    by = {r["item"]: r for r in rows}
    r = by.get(iid) or {}
    inb = [x for x in rows if iid in ((x.get("bundle") or {}).get("members") or [])]
    chk(lambda: (r.get("decision") == "launch" and iid in launches) or inb or r.get("decision") == "bundled",
        "the lane's tick puts it in Work on that tick (%s)"
        % {k: r.get(k) for k in ("decision", "why", "kind")})


def t_an_owed_ticket_is_never_due():
    cfg = {"shape_from": NOW - 86400}
    owed = {"effect": None, "route": None, "parts": None, "named": None, "filed": NOW - 300, "kind": "owed"}
    got = LS().due(owed, cfg, NOW)
    chk(lambda: got[0] is False and "owed" in got[1], "an owed ticket filed 5 minutes ago is not due (%s)" % (got,))
    chk(lambda: LS().due(dict(owed, filed=NOW - 90 * 86400), cfg, NOW)[0] is False, "nor at any age")
    chk(lambda: LS().due(dict(owed, named=NOW - 60), cfg, NOW)[0] is False, "nor when named")
    iid = "RIMMANDRAKE_TEST_SHAPE_OWED_TICKET_NEVER_DUE"
    cli("file", iid, "--for", "BENCH", "--kind", "owed", "--title", "t " + iid, "--why", "selftest")
    x = world().items.get(iid)
    chk(lambda: x is not None and LS().facts(x).get("kind") == "owed", "facts() carries the kind (%s)"
        % (LS().facts(x) if x else None))
    import work_bundle as WB
    chk(lambda: x is not None and not WB.is_old(x), "an owed ticket is never an old ticket of an onboarding run")
    failing = "RIMMANDRAKE_TEST_SHAPE_OWED_TICKET_WITH_A_FAILING_CHECK"
    page("sh/owed.md", "nothing yet\n")
    rc, out = cli("file", failing, "--for", "BENCH", "--kind", "owed", "--effect", "path-has:sh/owed.md::NEVER",
                  "--title", "t " + failing, "--why", "selftest")
    chk(lambda: rc == 0, "file the owed ticket with a failing check: %s" % out[-300:])
    g = gather({"items": {}})
    g["pool"] = None    # this machine's clone pool is not this test's: the lane's row is what is read
    rows, launches = LD().decide(dict(CFG, max_live=99), {"items": {}}, g, NOW)
    r = {row["item"]: row for row in rows}.get(failing) or {}
    chk(lambda: r.get("decision") == "owed" and failing not in launches,
        "the lane reads an owed ticket with a failing check as owed and launches nothing (%s: %s)"
        % (r.get("decision"), r.get("why")))
    d = (g["items"] or {}).get(iid) or {}
    chk(lambda: not d.get("shape_due"), "gather: the owed ticket is not due (%s)" % d.get("shape_why"))
    ob = g.get("onboard") or {}
    mem = [m for h in (ob.get("homes") or {}).values() for m in h.get("members") or []]
    chk(lambda: iid not in mem, "gather: the owed ticket is in no onboarding home (%s)" % mem)


def t_his_own_job_is_never_the_lanes():
    """On 2026-12-22 the owner said of a ticket "I can do that offline wind modeling myself ... just ticket it". It was
    filed for OWNER with needs owner, and the lane launched a work bundle on it at its first tick
    (RIMMANDRAKE_BUILD_PLANET_WIND_MODEL_BY_HIS_OWN_HAND)."""
    import time
    cfg = {"shape_from": NOW - 86400}
    his = {"effect": None, "route": None, "parts": None, "named": None, "filed": NOW - 300, "kind": "task",
           "owner": "OWNER", "needs": "owner"}
    got = LS().due(his, cfg, NOW)
    chk(lambda: got[0] is False and "own job" in got[1], "his own job filed 5 minutes ago is not due (%s)" % (got,))
    for word, other in (("needs offline", dict(his, needs="offline")), ("for BENCH", dict(his, owner="BENCH")),
                        ("an open direct line", dict(his, kind="direct", direct="open"))):
        chk(lambda other=other: LS().due(other, cfg, NOW)[0] is True, "control: the same ticket, %s, is the lane's" % word)
    ids = {"RIMMANDRAKE_TEST_SHAPE_HIS_OWN_JOB_STAYS_HIS": "owner",
           "RIMMANDRAKE_TEST_SHAPE_HIS_FILING_AGENTS_WORK_IT": "offline"}
    for iid, needs in ids.items():
        rc, out = cli("file", iid, "--for", "OWNER", "--needs", needs, "--title", "t " + iid, "--why", "selftest")
        chk(lambda rc=rc, out=out: rc == 0, "file %s: %s" % (needs, out[-300:]))
    checked = "RIMMANDRAKE_TEST_SHAPE_HIS_OWN_JOB_WITH_A_FAILING_CHECK"     # a ticket with no check gets no lane row
    page("sh/his.md", "nothing yet\n")
    rc, out = cli("file", checked, "--for", "OWNER", "--needs", "owner", "--effect", "path-has:sh/his.md::NEVER",
                  "--title", "t " + checked, "--why", "selftest")
    chk(lambda: rc == 0, "file his own job with a failing check: %s" % out[-300:])
    g = gather({"items": {}})
    g["pool"] = None    # this machine's clone pool (its disk floor) is not this test's: a full pool launches nothing
    rows, launches = LD().decide(dict(CFG, max_live=99), {"items": {}}, g, time.time())
    by = {r["item"]: r for r in rows}

    def worked(iid):
        return iid in launches or by.get(iid, {}).get("decision") in ("launch", "bundled") or any(
            iid in ((r.get("bundle") or {}).get("members") or []) for r in rows)
    own, work = ids
    chk(lambda: not worked(own), "the lane starts no run on his own job (%s)" % by.get(own))
    chk(lambda: by.get(checked, {}).get("decision") == "owed" and not worked(checked),
        "the lane reads his own job with a failing check as owed and starts no run on it (%s)" % by.get(checked))
    chk(lambda: worked(work), "control: the lane works a ticket for OWNER that needs offline (%s)" % by.get(work))


def t_a_kept_promise_that_owes_a_guard_enters_shape():
    """Item RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING: three closed live-promise items
    (OPS_SCRATCH_EXPIRY_RESTORE_YAQA, OPS_SCRATCH_OUTSIDE_CAP_DRAIN_CLCI_TBVP, RIMMANDRAKE_FILL_BOTH_STEVEDESKTOP_GAMES_
    HE_SAYS_IT_HOLDS_TWO) were reopened by an outage; the promise came back (`live --result kept`), and each stayed open
    because it owes a guard (model.guard_owed). With no check, no route and a filing before shape_from, nothing ever
    started them: 2026-11-28 they had sat `ready` since Nov 19 to 25. Such an item is due for Shape at once."""
    import types
    cfg = {"shape_from": NOW - 1 * 86400, "shape_grace_h": 24}

    def item(**kw):
        d = dict(id="OPS_PLANTED_KEPT_GUARD_OWED", state="ready", effect=None, shape=None, shape_named=None,
                 created_at="2026-11-01T00:00:00Z", live="unit=rm-x.timer max_age=3h", live_from="done",
                 live_broken=None, deaths=2, live_repeats=2, guard=None)
        d.update(kw)
        return types.SimpleNamespace(**d)
    f = LS().facts(item())
    got = LS().due(f, cfg, NOW)
    chk(lambda: got[0] is True and "guard" in got[1], "a reopened promise that holds again and owes a guard: due "
                                                      "for Shape, saying why: %s" % (got,))
    for what, kw in (("its promise still broken (the alarm route has it)", {"live_broken": "unit dead"}),
                     ("a guard recorded since its last death", {"guard": {"deaths": 2}}),
                     ("no live promise", {"live": None, "live_from": None}),
                     ("a repair someone started (doing)", {"state": "doing"})):
        r = LS().due(LS().facts(item(**kw)), cfg, NOW)
        chk(lambda r=r: r[0] is False, "%s: not due by this rule: %s" % (what, r))


def t_a_naming_can_be_taken_off():
    iid = "RIMMANDRAKE_TEST_SHAPE_NAMING_TAKEN_OFF"
    file_item(iid)
    cfg = {"shape_from": NOW + 9e9, "shape_grace_h": 24}        # every item is old: only a naming makes it due
    cli("shape", iid, "--enter", "--why", "selftest")
    chk(lambda: LS().due(LS().facts(world().items[iid]), cfg, NOW)[0] is True, "named: due")
    rc, out = cli("shape", iid, "--leave", "--why", "selftest: the owner stopped it")
    it = world().items[iid]
    chk(lambda: rc == 0 and it.shape_named is None and LS().due(LS().facts(it), cfg, NOW)[0] is False,
        "--leave takes the naming off: not due (rc %d: %s)" % (rc, out[-200:]))
    n = len(events())
    rc, out = cli("shape", iid, "--leave", "--why", "selftest")
    chk(lambda: rc == 0 and len(events()) == n and "not named" in out, "--leave on an unnamed item writes nothing (%s)" % out[-200:])
    rc, out = cli("shape", iid, "--enter", "--leave", "--why", "selftest")
    chk(lambda: rc != 0 and len(events()) == n, "--enter with --leave is refused and writes nothing")
    cli("shape", iid, "--enter", "--why", "selftest")
    chk(lambda: bool(world().items[iid].shape_named), "a later --enter names it again")
    sp = "RIMMANDRAKE_TEST_SHAPE_LEAVE_KEEPS_THE_SPLIT"
    file_item(sp)
    page("sh/page.md", "nothing yet\n")
    cli("shape", sp, "--enter", "--why", "selftest")
    cli("shape", sp, "--parts", json.dumps([part("a")]), "--why", "selftest")
    cli("shape", sp, "--leave", "--why", "selftest")
    it = world().items[sp]
    chk(lambda: it.shape and it.effect and it.shape_named is None, "--leave keeps the split and the check")


def t_enter_names_a_checked_item_for_its_second_look():
    """RIMMANDRAKE_PREPARE_LANE_ROWS_THAT_WAIT_FOR_CONDUCTOR_SIXTEEN_OPEN: the lane's `reshape` row tells a person to run
    `rimflow shape <ID> --enter` on an old item whose wait passed and whose check fails. --enter refused every such item
    ("it needs no Shape run") and wrote nothing, so the advice could never be followed. Now --enter on an item with a
    check writes the naming, which the lane reads as its one second look; it still starts no Shape run. A routed item
    stays refused: its route holds it."""
    iid = "RIMMANDRAKE_TEST_SHAPE_ENTER_NAMES_A_CHECKED_ITEM"
    file_item(iid)
    page("sh/page.md", "nothing yet\n")
    cli("shape", iid, "--parts", json.dumps([part("a")]), "--why", "selftest")
    cli("shape", iid, "--leave", "--why", "selftest")
    rc, out = cli("shape", iid, "--enter", "--why", "selftest: a second look")
    it = world().items[iid]
    chk(lambda: rc == 0 and bool(it.shape_named) and "second look" in out,
        "--enter on a checked item names it for its second look (rc %d, named %s: %s)" % (rc, it.shape_named, out[-200:]))
    cfg = {"shape_from": NOW + 9e9, "shape_grace_h": 24}
    chk(lambda: LS().due(LS().facts(it), cfg, NOW)[0] is False, "the naming starts no Shape run: the item has its check")
    ro = "RIMMANDRAKE_TEST_SHAPE_ENTER_ROUTED_STAYS_OUT"
    file_item(ro)
    cli("shape", ro, "--parts", json.dumps([part("b", effect=None, fooled_by=None, route=R_OK)]), "--why", "selftest")
    n = len(events())
    rc, out = cli("shape", ro, "--enter", "--why", "selftest")
    chk(lambda: rc == 0 and len(events()) == n and not world().items[ro].shape_named,
        "--enter on a routed item writes nothing: its route holds it (%s)" % out[-200:])


def t_the_lane_launches_a_shape_run_through_every_gate():
    rows, launches, _ = decide({"A": lane_it()})
    chk(lambda: rows["A"]["decision"] == "launch" and launches == ["A"] and rows["A"].get("kind") == "work"
        and rows["A"].get("model") == "opus", "a due item launches one opus Work run (%s)" % rows["A"])
    for name, kw, top, want in (
            ("disabled", {}, {"cfg": dict(CFG, enabled=False)}, "disabled"),
            ("the pause", {}, {"paused": "paused by test"}, "pipeline_paused"),
            ("pipe off", {"off": "OFF (test)"}, {}, "off"),
            ("a held mod", {"held": "HELD BY OWNER: X"}, {}, "held"),
            ("a claim", {"claimed": "doing under BENCH"}, {}, "claimed"),
            ("a wait ahead", {"wait_until": NOW + 3600, "wait_reason": "r"}, {}, "waiting"),
            ("the account", {}, {"account": (False, "drain")}, "account_hold"),
            ("the chain rule", {"depth": 2}, {}, "chain_stop"),
            ("the clone pool", {}, {"pool": "pool full"}, "pool_full")):
        cfg = top.pop("cfg", None)
        account = top.pop("account", (True, ""))
        rows, launches, _ = decide({"A": lane_it(**kw)}, cfg=cfg, account=account, **top)
        chk(lambda: rows["A"]["decision"] == want and not launches,
            "%s stops a Shape launch: %s (%s)" % (name, want, rows["A"]["decision"]))
    items = {"L1": lane_it(), "L2": lane_it(), "A": lane_it()}
    runs = {"L1": {"live": ["u1"], "ended": []}, "L2": {"live": ["u2"], "ended": []}}
    rows, launches, _ = decide(items, runs=runs)
    chk(lambda: rows["A"]["decision"] == "slots_full" and not launches,
        "live Shape runs fill the lane's slots (%s)" % rows["A"]["decision"])
    rd = LD().tick(CFG, False, fx={"facts": lambda s: {"items": items, "runs": runs}, "account": lambda: (True, "")},
                   now=NOW, only=["A"])
    chk(lambda: rd["items"]["A"]["decision"] == "slots_full" and list(rd["items"]) == ["A"],
        "a run-now of one due item meets the same full slots (%s)" % rd["items"]["A"]["decision"])
    got = []
    fx = {"launch": lambda iid, model, cap, brief, seat, mod: (got.append((iid, model, brief)) or (0, "DETACHED u9", "u9"))}
    rows, launches, st = decide({"A": lane_it()})
    LD().execute(CFG, st, list(rows.values()), launches, {"items": {"A": lane_it()}}, NOW, fx)
    att = st["items"]["A"]["attempts"]
    chk(lambda: got and "rimflow" in got[0][2] and "shape" in got[0][2] and att[0]["kind"] == "work"
        and att[0]["unit"] == "u9", "execute launches Work with intake and records a Work attempt (%s)" % att)
    chk(lambda: LD().tick(CFG, False, fx={"facts": lambda s: {"items": {"A": lane_it()}, "runs": {}},
                                         "account": lambda: (True, "")}, now=NOW)["items"]["A"]["decision"]
        == "would_launch", "a dry tick reads would_launch and launches nothing")


def t_a_shape_run_that_left_neither_check_nor_route_is_stopped():
    st = {"items": {"A": {"attempts": [{"at": NOW - 3600, "unit": "u1", "kind": "shape", "next": None}]}}}
    runs = {"A": {"live": [], "ended": ["u1"]}}
    rows, launches, st = decide({"A": lane_it()}, runs=runs, st=st)
    n = rows["A"].get("need") or {}
    chk(lambda: rows["A"]["decision"] == "stopped" and not launches, "the item reads stopped (%s)" % rows["A"])
    chk(lambda: n.get("outcome") and n.get("why_not_recovered") and n.get("smallest_act"),
        "the stop names the outcome, the reason and the smallest act")
    chk(lambda: "None" not in n["outcome"] and "neither" in n["outcome"],
        "the outcome says that the item has neither, never that a check 'None' fails (%s)" % n.get("outcome"))
    st["items"]["A"]["attempts"][0]["next"] = "LEFT OPEN: try again"
    rows, launches, _ = decide({"A": lane_it()}, runs=runs, st=st)
    chk(lambda: rows["A"]["decision"] == "launch" and launches == ["A"] and rows["A"]["run_n"] == 2,
        "a LEFT OPEN note permits one more Work attempt (%s)" % rows["A"]["decision"])
    wk = [{"at": NOW - 9000, "unit": "u0", "kind": "work", "next": None}]
    runs = {"A": {"live": [], "ended": ["u0", "u1"]}}
    rows, launches, _ = decide({"A": lane_it()}, runs=runs, st={"items": {"A": {"attempts": [dict(wk[0])]}}})
    chk(lambda: rows["A"]["decision"] == "stopped" and not launches,
        "a missing check after a Work attempt still needs an explicit next step (%s: %s)"
        % (rows["A"]["decision"], rows["A"]["why"]))
    rows, launches, _ = decide({"A": lane_it()}, runs=runs, st={"items": {"A": {"attempts": wk + [
        {"at": NOW - 3600, "unit": "u1", "kind": "shape", "next": None}]}}})
    chk(lambda: rows["A"]["decision"] == "stopped" and "u1" in rows["A"]["why"],
        "two recorded Work attempts still reach the stop (%s)" % rows["A"]["why"])


def t_a_large_shape_run_is_not_a_work_run():
    eff = dict(effect="cmd:false", verdict="fails", shape_due=False)
    shape_att = {"at": NOW - 7200, "unit": "u1", "kind": "shape", "next": None}
    runs = {"A": {"live": [], "ended": ["u1", "u2", "u3"]}}
    st = {"items": {"A": {"attempts": [dict(shape_att)]}}}
    rows, launches, _ = decide({"A": lane_it(shape_size="large", **eff)}, runs=runs, st=st)
    chk(lambda: rows["A"]["decision"] == "launch" and rows["A"].get("run_n") == 1,
        "after a large Shape run with no note, Work run 1 launches (%s)" % rows["A"])
    st = {"items": {"A": {"attempts": [dict(shape_att), {"at": NOW - 3600, "unit": "u2", "next": "LEFT OPEN: x"}]}}}
    rows, launches, _ = decide({"A": lane_it(shape_size="large", **eff)}, runs=runs, st=st)
    chk(lambda: rows["A"]["decision"] == "launch" and rows["A"].get("run_n") == 2,
        "a large item still gets Work run 2 on a named next act (%s)" % rows["A"])
    st["items"]["A"]["attempts"].append({"at": NOW - 60, "unit": "u3", "next": "LEFT OPEN: y"})
    rows, launches, _ = decide({"A": lane_it(shape_size="large", **eff)}, runs=runs, st=st)
    chk(lambda: rows["A"]["decision"] == "stopped", "two Work runs is still the most (%s)" % rows["A"]["decision"])
    st = {"items": {"A": {"attempts": [dict(shape_att)]}}}
    rows, launches, _ = decide({"A": lane_it(shape_size="small", **eff)}, runs=runs, st=st)
    chk(lambda: rows["A"]["decision"] == "stopped",
        "a small Shape-and-Work run that ended with no note and a failing check: stopped (%s)" % rows["A"]["decision"])
    st = {"items": {"A": {"attempts": [dict(shape_att, next="LEFT OPEN: finish part b")]}}}
    rows, launches, _ = decide({"A": lane_it(shape_size="small", **eff)}, runs=runs, st=st)
    chk(lambda: rows["A"]["decision"] == "launch" and rows["A"].get("run_n") == 2,
        "a small Shape-and-Work run counts as Work run 1 (%s)" % rows["A"])


def t_a_due_item_enters_shape_when_its_adoption_cannot_happen():
    acc = "src/x_accept.py"
    rows, launches, _ = decide({"A": lane_it(accept=acc, accept_s=None, accept_why="it did not end inside 120s")})
    chk(lambda: rows["A"]["decision"] == "launch" and launches == ["A"],
        "a due item whose acceptance script is too heavy to adopt enters Shape (%s)" % rows["A"]["decision"])
    st = {"items": {"A": {"adopt_refused": {"fp": [acc, 5], "why": "it holds now"}}}}
    rows, launches, _ = decide({"A": lane_it(accept=acc, accept_s=1.0, events=5)}, st=st)
    chk(lambda: rows["A"]["decision"] == "launch" and launches == ["A"],
        "a due item whose adoption was refused enters Shape (%s)" % rows["A"]["decision"])
    for s, kw, want in (({}, {"accept_s": None}, "adopt_too_heavy"),
                        ({"adopt_refused": {"fp": [acc, 5], "why": "r"}}, {"accept_s": 1.0}, "adopt_refused")):
        rows, launches, _ = decide({"A": lane_it(accept=acc, events=5, shape_due=False, **kw)}, st={"items": {"A": s}})
        chk(lambda: rows["A"]["decision"] == want and not launches,
            "an item that is not due still reads %s (%s)" % (want, rows["A"]["decision"]))
    rows, launches, _ = decide({"A": lane_it(accept=acc, accept_s=1.0)})
    chk(lambda: rows["A"]["decision"] == "adopt" and not launches,
        "a due item whose script can be adopted is adopted first (%s)" % rows["A"]["decision"])
    iid = "RIMMANDRAKE_TEST_SHAPE_GATHER_HEAVY_ACCEPT_IS_DUE"
    file_item(iid)
    cli("shape", iid, "--enter", "--why", "selftest: named")
    with open(os.path.join(os.environ["RIMFLOW_ITEMS"], iid + ".md"), "w", encoding="utf-8") as f:
        f.write("## verify\npython3 src/RimMandrake/rimflow/acceptance/step4_shape_accept.py\n")
    ld = LD()
    keep = ld.timed_accept
    ld.timed_accept = lambda *a, **k: None
    try:
        g = gather({"items": {}})
    finally:
        ld.timed_accept = keep
    it = (g["items"] or {}).get(iid) or {}
    chk(lambda: it.get("accept") and it.get("accept_s", 0) is None and it.get("shape_due") is True,
        "gather keeps a named item due beside its heavy script (%s)" % it)


def t_a_passed_wait_never_keeps_a_due_item_out_of_shape():
    past = {"wait_until": NOW - 3600, "wait_reason": "r"}
    rows, launches, _ = decide({"A": lane_it(**past)})
    chk(lambda: rows["A"]["decision"] == "launch" and launches == ["A"],
        "a due item with no check whose wait passed enters Shape (%s)" % rows["A"]["decision"])
    rows, launches, _ = decide({"A": lane_it(effect="cmd:false", verdict="fails", shape_due=False, **past)})
    chk(lambda: rows["A"]["decision"] == "reshape" and not launches,
        "an item with a failing check whose wait passed still launches nothing (%s)" % rows["A"]["decision"])
    st = {"items": {"A": {"attempts": [{"at": NOW - 7200, "unit": "u1", "kind": "shape", "next": None}]}}}
    rows, launches, _ = decide({"A": lane_it(**past)}, runs={"A": {"live": [], "ended": ["u1"]}}, st=st)
    chk(lambda: rows["A"]["decision"] == "stopped" and not launches,
        "a Shape run that left only a wait buys no second Shape run when the wait passes (%s)" % rows["A"]["decision"])


def t_a_reshape_by_another_party_starts_the_run_count_again():
    eff = dict(effect="cmd:false", verdict="fails", shape_due=False, shape_size="small")
    runs = {"A": {"live": [], "ended": ["u1", "u2"]}}

    def go(atts, **kw):
        return decide({"A": lane_it(**dict(eff, **kw))}, runs=runs, st={"items": {"A": {"attempts": atts}}})
    sh = {"at": NOW - 7200, "unit": "u1", "kind": "shape", "next": None}
    rows, launches, _ = go([dict(sh)], shape_at=NOW - 60, shape_unit=None)
    chk(lambda: rows["A"]["decision"] == "launch" and rows["A"].get("run_n") == 1,
        "the party that answered a route shapes the item again: Work run 1 launches (%s)" % rows["A"])
    rows, launches, _ = go([dict(sh), dict(sh, unit="u2", kind="work")], shape_at=NOW - 60, shape_unit="rm-detached-other")
    chk(lambda: rows["A"]["decision"] == "launch" and rows["A"].get("run_n") == 1,
        "so does a helper that is no run of this item (%s)" % rows["A"])
    rows, launches, _ = go([dict(sh)], shape_at=NOW - 7000, shape_unit="u1")
    chk(lambda: rows["A"]["decision"] == "stopped",
        "the item's own run writing its shape starts nothing again (%s)" % rows["A"]["decision"])
    rows, launches, _ = go([dict(sh)], shape_at=NOW - 7000, shape_unit="u2")
    chk(lambda: rows["A"]["decision"] == "stopped",
        "nor does a detached run of this item that the lane did not launch (%s)" % rows["A"]["decision"])
    rows, launches, _ = go([dict(sh)], shape_at=NOW - 9000, shape_unit=None)
    chk(lambda: rows["A"]["decision"] == "stopped",
        "a run launched after the re-shape counts (%s)" % rows["A"]["decision"])
    iid = "RIMMANDRAKE_TEST_SHAPE_FACTS_CARRY_WHO_AND_WHEN"
    file_item(iid)
    page("sh/page.md", "nothing yet\n")
    cli("shape", iid, "--parts", json.dumps([part("a")]), "--why", "selftest")
    f = LS().facts(world().items.get(iid))
    chk(lambda: isinstance(f.get("shape_at"), (int, float)) and f["shape_at"] > 0 and "shape_unit" in f
        and f["shape_unit"] is None, "facts() carries when the item was shaped and by which unit (%s)" % f)
    cli("shape", iid, "--parts", json.dumps([part("a")]), "--why", "selftest", unit="rm-detached-x")
    f = LS().facts(world().items.get(iid))
    chk(lambda: f.get("shape_unit") == "rm-detached-x", "a re-shape by a run replays its unit (%s)" % f)
    g = gather({"items": {}})
    d = (g["items"] or {}).get(iid) or {}
    chk(lambda: d.get("shape_at") and "shape_unit" in d, "gather hands both to decide (%s)" % d)
    chk(lambda: d.get("second_look") is True, "gather: an item filed since shape_from may have a second look (%s)" % d)
    chk(lambda: "raised" in d and d["raised"] is None, "gather: an item never raised has no raise order (%s)" % d.get("raised"))
    cli("raise", iid, "--reason", "selftest", "--why", "selftest")
    d = (gather({"items": {}})["items"] or {}).get(iid) or {}
    chk(lambda: d.get("raised") and d["raised"][0] == 0, "gather: a raised item carries its raise order (%s)" % (d.get("raised"),))
    chk(lambda: isinstance(g.get("load"), float), "gather hands the load average to decide (%s)" % g.get("load"))


def t_status_lists_every_item_due_for_shape():
    iid = "RIMMANDRAKE_TEST_SHAPE_STATUS_DUE_BY_AGE"
    file_item(iid)
    ld, out = LD(), []
    keep = ld.load_cfg
    ld.load_cfg = lambda *a, **k: {"shape_from": 0.5}
    import builtins
    real = builtins.print
    builtins.print = lambda *a, **k: out.append(" ".join(str(x) for x in a))
    try:
        LS().status_main([])
    finally:
        builtins.print, ld.load_cfg = real, keep
    chk(lambda: any(ln.startswith(iid) and " due " in ln for ln in out),
        "status with no ids lists an item due by age, never named (%s)" % out[-1:])


def t_the_shape_brief_asks_for_the_need():
    b = LS().intake_text("RIMMANDRAKE_TEST_BRIEF_ITEM")
    for w in ("RIMMANDRAKE_TEST_BRIEF_ITEM", "worth-the-touch", "fooled_by", "leaving the need unmet", "judge", "owner", "conductor", "review",
              "current code", "cli.py shape", "same run"):
        chk(lambda w=w: w in b, "the brief says %r" % w)
    chk(lambda: not re.search(r"\{[a-z_]+\}", b), "the brief has no unfilled placeholder")


def t_a_helper_shape_of_a_homeless_item_needs_its_home_while_game_work_is_paused():
    """Event 2026-11-29: a Shape run on a homeless ticket built game work during the game work pause. In a helper run
    (RM_ROLE_UNIT) with the pause on, `rimflow shape --parts` of an item with no home is refused, and the refusal names
    the `rimflow home` line; a home, the pause off, or a hand (no unit) passes; a pause that cannot be read refuses."""
    hf = LS().home_first
    on = lambda: {"on": True, "reason": "r", "advancing_mods": ["FlowWorks"]}  # noqa: E731
    off = lambda: {"on": False, "reason": "r", "advancing_mods": []}  # noqa: E731

    def bad():
        raise ValueError("unreadable")
    why = hf("RIMMANDRAKE_X", None, on, "rm-detached-x")
    chk(lambda: why and "cli.py home RIMMANDRAKE_X" in why and "game work is paused" in why,
        "pause on, helper run, no home: refused with the home line (%s)" % why)
    chk(lambda: hf("RIMMANDRAKE_X", "game:art", on, "rm-detached-x") is None
        and hf("RIMMANDRAKE_X", "pipeline:list-dispatch", on, "rm-detached-x") is None,
        "an item with a home passes")
    chk(lambda: hf("RIMMANDRAKE_X", None, off, "rm-detached-x") is None and hf("RIMMANDRAKE_X", None, lambda: None,
                                                                              "rm-detached-x") is None,
        "the pause off, or no pause key: passes")
    chk(lambda: hf("RIMMANDRAKE_X", None, on, "") is None, "a hand shape (no role unit) passes")
    w = hf("RIMMANDRAKE_X", None, bad, "rm-detached-x")
    chk(lambda: w and "could not look" in w and "cli.py home" in w, "a pause that cannot be read refuses (%s)" % w)
    # the cli: a helper run's split of a homeless item is refused while the pause is on; the home line repairs it
    iid = "RIMMANDRAKE_TEST_SHAPE_HOMELESS_IN_GAME_PAUSE"
    file_item(iid)
    page("sh/page.md", "nothing yet\n")
    cfgp = os.environ["RM_LIST_DISPATCH_CFG"]
    with open(cfgp, "w", encoding="utf-8") as f:
        json.dump({"game_work_pause": {"on": True, "reason": "test pause", "advancing_mods": ["FlowWorks"]}}, f)
    try:
        n0 = len(events())
        rc, out = cli("shape", iid, "--parts", json.dumps([part("a")]), "--why", "selftest", unit="rm-detached-x")
        chk(lambda: rc != 0 and len(events()) == n0 and "cli.py home %s" % iid in out,
            "cli: pause on, helper run, no home: the split is refused with the home line, nothing written (rc %d: %s)"
            % (rc, out[-300:]))
        rc, out = cli("home", iid, "--home", "game:art-canon", "--group", "pictures", "--flag", "LOOKS CURRENT",
                      "--why", "selftest")
        rc2, out2 = cli("shape", iid, "--parts", json.dumps([part("a")]), "--size", "large", "--why", "selftest",
                        unit="rm-detached-x")
        chk(lambda: rc == 0 and rc2 == 0 and "shaped" in out2, "cli: after its home, the same split is written "
            "(home rc %d, shape rc %d: %s)" % (rc, rc2, (out + out2)[-300:]))
    finally:
        with open(cfgp, "w", encoding="utf-8") as f:
            f.write("{}")


def t_each_limit_names_its_danger():
    with open(str(FIXTURE_ROOT / "rimflow/list_dispatch.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    chk(lambda: "shape_from" in cfg and str(cfg.get("_shape_from_doc") or "").strip(), "shape_from has its danger doc")
    chk(lambda: not [k for k in cfg if "grace" in k], "no wait by time before Shape is set (%s)"
        % [k for k in cfg if "grace" in k])
    for name in ("list_shape.py", "list_dispatch.py", "work_bundle.py"):
        with open(os.path.join(HERE, name), encoding="utf-8") as f:
            src = f.read()
        chk(lambda src=src: "shape_grace_h" not in src, "%s reads no shape_grace_h and holds no default for it" % name)


def t_a_named_item_of_an_onboard_home_joins_its_onboarding_run():
    """RIMMANDRAKE_ONBOARD_OLD_TICKETS_BY_HOME_SHAPED_SINGLY_TODAY: on 2026-11-25 the Conductor named 50 old items, and
    each got a Shape run of its own that read the repo again for one ticket."""
    on = {"pipeline": "on", "machine": "on", "mod": "on", "game": "off"}
    cfg = dict(CFG, onboard_classes=on, max_live=5)     # room for each row: a live bundle, not full slots, holds D
    items = {"A": lane_it(), "C": lane_it(), "D": lane_it()}
    homes = {"pipeline:x": {"members": ["A", "B"], "left_out": {}, "open": 2},
             "pipeline:busy": {"members": ["D"], "left_out": {}, "open": 1}}
    ob = {"homes": homes, "items": {"A": {"title": "a"}, "B": {"title": "b"}, "D": {"title": "d"}}}
    rows, launches, _ = decide(items, cfg=cfg, systems={"A": "pipeline:x", "C": "game:y", "D": "pipeline:busy"},
                               bundles_live={"pipeline:busy": "WB-pipeline-busy-1"}, join={}, onboard=ob)
    a = rows["A"]
    chk(lambda: a.get("kind") == "work" and a["decision"] == "launch" and sorted(a["bundle"]["members"]) == ["A", "B"]
        and "A" in launches, "a named item of an on home leads its home's Work bundle (%s)" % a)
    chk(lambda: rows["C"]["decision"] == "launch" and rows["C"].get("kind") == "work" and "C" in launches,
        "a named ticket of a home whose old-ticket admission is off still gets Work (%s)" % rows["C"])
    chk(lambda: rows["D"]["decision"] == "bundle_live" and "WB-pipeline-busy-1" in rows["D"]["why"] and "D" not in launches,
        "a named item of a home with a live bundle waits for it (%s)" % rows["D"])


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
        for t in (t_an_item_filed_with_its_check_never_enters_shape,
                  t_a_routed_item_needs_no_shape_run,
                  t_shaped_means_every_part_has_a_check_or_a_full_route,
                  t_weak_is_a_mark_never_a_stop,
                  t_the_shape_write_refuses_an_unshaped_split_and_names_the_repair,
                  t_each_check_part_is_seen_failing,
                  t_the_item_check_covers_every_part,
                  t_holds_keeps_fails_apart_from_could_not_look,
                  t_the_ledger_carries_the_shape,
                  t_old_items_enter_only_when_named, t_a_new_ticket_is_due_at_the_first_tick,
                  t_an_owed_ticket_is_never_due, t_his_own_job_is_never_the_lanes, t_a_kept_promise_that_owes_a_guard_enters_shape,
                  t_a_naming_can_be_taken_off,
                  t_enter_names_a_checked_item_for_its_second_look,
                  t_the_lane_launches_a_shape_run_through_every_gate,
                  t_a_shape_run_that_left_neither_check_nor_route_is_stopped,
                  t_a_large_shape_run_is_not_a_work_run,
                  t_a_due_item_enters_shape_when_its_adoption_cannot_happen,
                  t_a_passed_wait_never_keeps_a_due_item_out_of_shape,
                  t_a_reshape_by_another_party_starts_the_run_count_again,
                  t_status_lists_every_item_due_for_shape,
                  t_the_shape_brief_asks_for_the_need,
                  t_a_helper_shape_of_a_homeless_item_needs_its_home_while_game_work_is_paused,
                  t_a_named_item_of_an_onboard_home_joins_its_onboarding_run,
                  t_each_limit_names_its_danger,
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
