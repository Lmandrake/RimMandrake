#!/usr/bin/env python3
"""selftest_maturation_trend.py: the promises of design/specs/2026-11-23-ticket-trend-graph/boundary.md.

    python3 src/RimMandrake/Utils/selftest_maturation_trend.py

Fixture ledger events folded by the real model.replay; no real ledger, no network, no game.
"""
import datetime as dt
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
try:
    import maturation_trend as T  # noqa: E402
except ImportError:
    T = None
import maturation_nonmod as N  # noqa: E402

NOW = float(dt.datetime(2026, 11, 23, 21, 30, tzinfo=dt.timezone.utc).timestamp())
H = 3600.0
MODS = ["FlowWorks", "Pyrelands", "Cauldron", "AlphaDeltaGamma", "AmberDuskGrove"]
SEQ = [0]


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ev(event, iid, ago_h, seat="BENCH", **kw):
    SEQ[0] += 1
    e = {"event": event, "seat": seat, "ts": iso(NOW - ago_h * H), "tsn": SEQ[0]}
    if iid:
        e["id"] = iid
    e.update(kw)
    return e


def filed(iid, ago_h, title="A plain thing", **kw):
    return ev("file", iid, ago_h, title=title, kind="task", **dict({"for": "BENCH"}, **kw))


def closed(iid, ago_h):
    return ev("close", iid, ago_h, sha="0000000", noCode="done")


def drop(iid, ago_h):
    return ev("drop", iid, ago_h, reason="not worth it")


def run(evs, runs=(), held=("Cauldron",), old=("OldMod",), now=NOW, **kw):
    assert T is not None, "no maturation_trend.py: the page has no graph of tickets by hour"
    import model
    evs = sorted(evs, key=lambda e: (e["ts"], e["tsn"]))
    d = T.hours(evs, now, MODS, N.classify, (), runs, held, old, replay=model.replay, **kw)
    d["state"] = "ok"
    return d


BASE = [filed("RIMMANDRAKE_FIX_PAGE_TYPO_ONE", 150), filed("RIMMANDRAKE_FIX_PAGE_TYPO_TWO", 10.2),
        filed("RIMMANDRAKE_TUNE_PYRELANDS_FIRE", 20.2), filed("RIMMANDRAKE_FIX_CAULDRON_POT", 9),
        filed("RIMMANDRAKE_FIX_OLDMOD_LAMP", 9), filed("RIMMANDRAKE_FIX_ADG_THING", 9),
        filed("RIMMANDRAKE_STALE_ONE_NOBODY_TOUCHED", 24 * 12), closed("RIMMANDRAKE_FIX_PAGE_TYPO_TWO", 5.2)]


def bin_of(d, ago_h):
    t = NOW - ago_h * H
    return next(k for k, e in enumerate(d["ends"]) if t < e or k == len(d["ends"]) - 1)


def t_hours_of_five_days():
    d = run(BASE)
    assert len(d["ends"]) == 121 and d["ends"][-1] == NOW and d["ends"][0] == d["t0"] + H
    assert all((e % 3600) == 0 for e in d["ends"][:-1]) and d["ends"][-2] <= NOW
    for c in T.CLASSES:
        for k in ("waiting", "opened", "closed"):
            assert len(d[k][c]) == 121


def t_stocks_and_flows_by_replay():
    d = run(BASE)
    nm, m = d["waiting"]["nonmod"], d["waiting"]["mod"]
    assert nm[bin_of(d, 100)] == 1 and nm[bin_of(d, 8)] == 2 and nm[-1] == 1, (nm[bin_of(d, 8)], nm[-1])
    assert m[bin_of(d, 30)] == 0 and m[-1] == 1
    assert d["opened"]["nonmod"][bin_of(d, 10.2)] == 1 and sum(d["opened"]["nonmod"]) == 1
    assert d["closed"]["nonmod"][bin_of(d, 5.2)] == 1 and sum(d["closed"]["nonmod"]) == 1
    assert sum(d["opened"]["mod"]) == 1 and sum(d["closed"]["mod"]) == 0
    # with nothing stale or parked, waiting moves by exactly opened minus closed
    for c in T.CLASSES:
        for k in range(1, 121):
            assert d["waiting"][c][k] - d["waiting"][c][k - 1] == d["opened"][c][k] - d["closed"][c][k], (c, k)
    # with a ticket being worked, waiting of both classes plus worked moves by opened minus closed of both classes
    w = run(BASE, runs=[("RIMMANDRAKE_FIX_PAGE_TYPO_ONE", NOW - 3.2 * H, NOW - 1.2 * H)])
    assert max(w["worked"]) == 1, w["worked"][-6:]
    for k in range(1, 121):
        stock = [sum(w["waiting"][c][j] for c in T.CLASSES) + w["worked"][j] for j in (k - 1, k)]
        assert stock[1] - stock[0] == sum(w["opened"][c][k] - w["closed"][c][k] for c in T.CLASSES), (k, stock)
    # an event after now is not counted
    assert run(BASE + [filed("RIMMANDRAKE_LATER_THAN_NOW_ONE", -2)])["waiting"]["nonmod"][-1] == 1
    # a spawned ticket is opened, and a drop closes
    s = run(BASE + [ev("spawn", None, 4, name="RIMMANDRAKE_SPAWNED_FROM_ONE", title="Spawned", kind="task",
                       **{"for": "BENCH", "from": "RIMMANDRAKE_FIX_PAGE_TYPO_ONE"}),
                    drop("RIMMANDRAKE_FIX_PAGE_TYPO_ONE", 3)])
    assert s["opened"]["nonmod"][bin_of(s, 4)] == 1 and s["closed"]["nonmod"][bin_of(s, 3)] == 1, s["opened"]["nonmod"][-8:]


def t_left_out_tickets_are_named_and_counted():
    d = run(BASE + [filed("RIMMANDRAKE_PARKED_ON_A_DATE", 8),
                    ev("start", "RIMMANDRAKE_PARKED_ON_A_DATE", 7.5),
                    ev("wait", "RIMMANDRAKE_PARKED_ON_A_DATE", 7, until="2026-12-01", reason="next week"),
                    filed("RIMMANDRAKE_BLOCKED_ON_ONE", 8),
                    ev("block", "RIMMANDRAKE_BLOCKED_ON_ONE", 7, reason="after", on="RIMMANDRAKE_FIX_PAGE_TYPO_ONE", kind="item"),
                    filed("RIMMANDRAKE_FREED_WHEN_TWO_CLOSED", 8),
                    ev("block", "RIMMANDRAKE_FREED_WHEN_TWO_CLOSED", 7, reason="after", on="RIMMANDRAKE_FIX_PAGE_TYPO_TWO",
                       kind="item")])
    o = d["out"]
    assert {k: o["mod"][k] for k in ("held", "oldmod", "later", "parked", "stale")} == {
        "held": 1, "oldmod": 0, "later": 0, "parked": 0, "stale": 0}, o
    assert {k: o["nonmod"][k] for k in ("held", "oldmod", "later", "parked", "stale")} == {
        "held": 0, "oldmod": 1, "later": 0, "parked": 2, "stale": 1}, o
    nm = d["waiting"]["nonmod"]
    assert nm[-1] == 2 and nm[bin_of(d, 6.4)] == 2, (nm[-1], nm[bin_of(d, 6.4)])   # freed when its blocker closed
    assert sum(d["opened"]["nonmod"]) == 4, "a ticket filed and then parked was still opened"
    assert d["flow_out"]["opened"] == 2, d["flow_out"]
    x = run(BASE + [drop("RIMMANDRAKE_STALE_ONE_NOBODY_TOUCHED", 2)])
    assert x["flow_out"]["closed"] == 1 and sum(x["closed"]["nonmod"]) == 1, "a stale ticket's drop is drawn as work"
    # a note or a program's re-check does not make a stale ticket fresh; taking it up does
    n = run(BASE + [ev("note", "RIMMANDRAKE_STALE_ONE_NOBODY_TOUCHED", 2, text="sweep")])
    assert n["out"]["nonmod"]["stale"] == 1
    c = run(BASE + [ev("start", "RIMMANDRAKE_STALE_ONE_NOBODY_TOUCHED", 2)])
    assert c["out"]["nonmod"]["stale"] == 0 and c["waiting"]["nonmod"][-1] == 2, c["out"]
    L = " ".join(T.rule_lines(d))
    for k in T.GROUPS:
        assert T.GROUP_WORDS[k] in L, k
    assert "Left out now: 5 of" in L, L
    later = run(BASE + [filed("RIMMANDRAKE_FOR_V2_LATER_ONE", 8, target="v2")])
    assert later["out"]["nonmod"]["later"] == 1 and later["where"]["RIMMANDRAKE_FOR_V2_LATER_ONE"] == ("nonmod", "later"), later["out"]
    assert "RIMMANDRAKE_FOR_V2_LATER_ONE" not in later["waiting_ids"]["nonmod"], later["waiting_ids"]


def t_mod_by_the_page_rule_and_unclassed_counted():
    d = run(BASE)
    assert d["unclassed"] == 1 and "Could not class: 1" in " ".join(T.rule_lines(d))
    assert "mod_work" in " ".join(T.rule_lines(d)), "the graph's words leave out the block's mod_work clause"
    assert T.names_old_mod("RIMMANDRAKE_FIX_OLDMOD_LAMP", "", {"OLDMOD"}) and \
        T.names_old_mod("X_Y", "the OldMod lamp", {"OLDMOD"}) and not T.names_old_mod("X_OLD", "a lamp", {"OLDMOD"})


def t_worked_is_run_or_lease():
    iid = "RIMMANDRAKE_FIX_PAGE_TYPO_ONE"
    d = run(BASE, runs=[(iid, NOW - 3.2 * H, NOW - 1.2 * H), ("RIMMANDRAKE_TUNE_PYRELANDS_FIRE", NOW - H, None)])
    assert d["worked"][-1] == 1 and d["worked"][bin_of(d, 2.2)] == 1 and d["worked"][bin_of(d, 8)] == 0, d["worked"][-6:]
    assert d["waiting"]["nonmod"][bin_of(d, 2.2)] == 0 and d["waiting"]["mod"][-1] == 0, "a worked ticket still waits"
    le = ev("lease", iid, 0.4, action="take", token="BENCH.pid1.abcdef", expires=iso(NOW + 900))
    assert run(BASE + [le])["worked"][-1] == 1, "a live lease is being worked"
    assert run(BASE, runs=None)["worked"] == "UNMEASURED"
    assert T.run_spans([{"item": "A", "at": 1, "ended": 2}, {"item": "B", "at": 1, "ended": None, "status": "running"},
                        {"item": "C", "at": 1, "ended": None, "status": "dead"}], N.is_live) == [("A", 1, 2), ("B", 1, None)]
    assert T.run_spans(None, N.is_live) is None


def t_replay_matches_the_ledger():
    d = run(BASE)
    assert d["mismatch"] == 0 and d["open"] == 6, (d["mismatch"], d["open"])
    out = sum(sum(v.values()) for v in d["out"].values())
    assert sum(d["waiting"][c][-1] for c in T.CLASSES) + d["worked"][-1] + out + d["unclassed"] == d["open"]
    assert "disagree" in " ".join(T.rule_lines(dict(d, mismatch=3)))


def t_graph_is_one_line_with_six_series():
    d = run(BASE + [closed("RIMMANDRAKE_TUNE_PYRELANDS_FIRE", 3)], runs=[("RIMMANDRAKE_FIX_PAGE_TYPO_ONE", NOW - H, None)])
    b = T.block(d)
    assert "\n" not in b and b.startswith("<div") and b.count("<svg") == 1
    for c in T.CLASSES:
        assert re.search(r'stroke="%s" stroke-width="2' % T.COL[c], b), "no waiting line for " + c
        assert 'fill="%s"/>' % T.MUTED[c] in b, "no closed bars for " + c
        assert re.search(r'<rect [^>]*fill="%s"/>' % T.COL[c], b), "no opened bars for " + c
    for w in ("WAITING at the end of each hour", "NON-MOD: OPENED", "MOD: OPENED", "BEING WORKED", "Mon Nov 23", "1 opened",
              "open tickets nobody is on"):
        assert w in b, w
    h, P = T.ops(d)
    assert all(-1 <= p[2] <= h for p in P if p[0] in "rt"), "something is drawn off the graph"
    assert all(p[3] >= 0 and p[4] >= 0 for p in P if p[0] == "r")
    assert T.block(run(BASE)) == T.block(run(BASE)), "same inputs, same graph"


def t_four_answers_differ():
    d = run(BASE)
    blind = T.block(T.safe(None, NOW, MODS, N.classify, (), None, N.is_live, cause="ledger: OSError: gone"))
    failed = T.block(T.safe([{"ts": 5}, 7], NOW, MODS, N.classify, (), [], N.is_live))
    zero = T.block(run([]))
    norec = T.block(run(BASE, runs=None))
    assert "COULD NOT LOOK" in blind and "OSError: gone" in blind and "<svg" not in blind
    assert "FAILED" in failed and "<svg" not in failed, failed
    assert "0 open tickets nobody is on (not left out), level in five days" in zero and "<svg" in zero
    assert "UNMEASURED: the run records could not be read" in norec and "0 now" not in norec
    assert len({blind, failed, zero, norec, T.block(d)}) == 5


def t_headline_never_reads_as_ready():
    """promise headline-never-reads-as-ready. The owner, 2026-11-28: "Apparently there are 48 non-mod tickets still to
    work, yet SteveDesktop says it has no non-mod work to do... fix the form." The 48 was this headline's waiting count."""
    d = run(BASE)
    n = sum(d["waiting"][c][-1] for c in T.CLASSES)
    h = T.headline(d)
    assert "tickets waiting" not in h and "to work" not in h, "the count reads as work to do: %s" % h
    assert ("%d open tickets nobody is on" % n) in h, h
    r = T.headline(dict(d, ready={"count": 0, "at": "10:11 AM PST"}))
    assert r.startswith("Ready to start now: 0 ") and "10:11 AM PST" in r and ("%d open tickets nobody is on" % n) in r, r
    u = T.headline(dict(d, ready={"count": "UNMEASURED", "at": None}))
    assert u.startswith("Ready to start now: UNMEASURED"), u
    assert "Ready to start now: 0" in T.block(dict(d, ready={"count": 0, "at": "10:11 AM PST"}))


# the block's groups for the fixture below: every open non-mod ticket of SPLIT in one group (work_groups' shape)
SPLIT = BASE + [filed("RIMMANDRAKE_READY_TO_GO_ONE", 6), filed("RIMMANDRAKE_NO_CHECK_YET_ONE", 6),
                filed("RIMMANDRAKE_GAME_PAUSED_ONE", 6)]
SPLIT_GROUPS = [
    {"key": "ready", "label": "ready to start now", "ids": ["RIMMANDRAKE_READY_TO_GO_ONE"]},
    {"key": "game_pause", "label": "held by the owner's game work pause", "ids": ["RIMMANDRAKE_GAME_PAUSED_ONE"]},
    {"key": "waiting", "label": "waiting for a date, a run or another ticket", "ids": ["RIMMANDRAKE_FIX_OLDMOD_LAMP"]},
    {"key": "shape", "label": "no outcome check yet (Shape)",
     "ids": ["RIMMANDRAKE_FIX_PAGE_TYPO_ONE", "RIMMANDRAKE_NO_CHECK_YET_ONE", "RIMMANDRAKE_STALE_ONE_NOBODY_TOUCHED"]}]


def ready_of(groups, count=1):
    return {"count": count, "at": "12:51 PM PST", "state": "ok", "groups": groups}


def t_waiting_non_mod_count_shows_its_split():
    """promises waiting-non-mod-count-shows-its-split and graph-says-what-it-leaves-out-of-the-block. The owner,
    2026-11-28: "Sorry, but I still see "mod 44, non-mod 44" on the Tickets by hour graph. That means there are 44 non-mod
    tickets waiting. That seems different than your assessment that they're waiting mod work." Red on the code before
    (no split_lines)."""
    d = dict(run(SPLIT), ready=ready_of(SPLIT_GROUPS))
    w = d["waiting"]["nonmod"][-1]
    assert w == 4, "the fixture's waiting non-mod count is %d, not 4" % w
    L = T.split_lines(d)
    assert len(L) == 2, L
    head = "The non-mod %d, by why each has not started" % w
    assert L[0].startswith(head), L[0]
    parts = dict((lab, int(n)) for n, lab in re.findall(r"(\d+) ([^·:]+?)(?= ·|\.$)", L[0][len(head):]))
    want = {"ready to start now": 1, "no outcome check yet (Shape)": 2, "held by the owner's game work pause": 1}
    assert parts == want, "the split is %s, the block's groups give %s" % (parts, want)
    assert sum(parts.values()) == w, "the split sums to %d, the count is %d" % (sum(parts.values()), w)
    assert L[0].index("ready to start now") < L[0].index("held by the owner") < L[0].index("no outcome check"), \
        "the split is not in the block's order: %s" % L[0]
    b = T.block(d)
    import html as _h
    for x in L:
        assert _h.escape(x, quote=True) in b, "the line is not beside the graph: %s" % x
    assert b.index(_h.escape(L[0], quote=True)) < b.index("<svg"), "the split is not above the graph"
    # a waiting ticket in no group of the block is counted under its own words, and the parts still sum to the count
    lone = [dict(g_, ids=[i for i in g_["ids"] if i != "RIMMANDRAKE_NO_CHECK_YET_ONE"]) for g_ in SPLIT_GROUPS]
    L2 = T.split_lines(dict(d, ready=ready_of(lone)))
    assert "1 in no group of the block below" in L2[0] and "1 no outcome check yet (Shape)" in L2[0], L2[0]
    # no groups read: the split reads UNMEASURED, never 0
    for r in (None, {"count": "UNMEASURED", "at": None}, {"count": "UNMEASURED", "at": None, "groups": None}):
        u = T.split_lines(dict(d, ready=r))
        assert "UNMEASURED" in u[0] and " 0 " not in u[0], u
    # the phone draws the same lines
    import maturation_now as MNW
    class P:
        def __init__(self):
            self.lines, self.ops, self.y = [], [], 0
        def text(self, s, *a, **k):
            self.lines.append(s)
    ph = P()
    MNW.phone_trend(ph, dict(d, state="ok"))
    assert L[0] in ph.lines and L[1] in ph.lines, "the phone does not show the split: %s" % ph.lines[:4]


def t_graph_says_what_it_leaves_out_of_the_block():
    """promise graph-says-what-it-leaves-out-of-the-block: one sentence beside the split names the block's count, the
    line's share of it, and each reason the graph leaves the rest out, with its count. Red on the code before."""
    d = dict(run(SPLIT), ready=ready_of(SPLIT_GROUPS))
    L = T.split_lines(d)[1]
    for x in ("counts 6 open non-mod tickets", "holds 4 of them", "leaves out 2", "1 on an old mod",
              "1 stale (not filed or worked in 7 days)"):
        assert x in L, "%r is not in the sentence on what the graph leaves out: %s" % (x, L)
    n = sum(int(k) for k in re.findall(r"(\d+) (?:being worked|on a|on an|for a|parked|stale|that the)", L))
    assert n == 2, "the reasons sum to %d, the graph leaves out 2: %s" % (n, L)
    # a ticket the graph is on (a live run) is named as being worked
    w = dict(run(SPLIT, runs=[("RIMMANDRAKE_READY_TO_GO_ONE", NOW - H, None)]), ready=ready_of(SPLIT_GROUPS))
    assert "1 being worked" in T.split_lines(w)[1], T.split_lines(w)[1]
    # a ticket that one counts and the other does not see is a disagreement, counted both ways
    lone = [dict(g_, ids=[i for i in g_["ids"] if i != "RIMMANDRAKE_NO_CHECK_YET_ONE"]) for g_ in SPLIT_GROUPS]
    L2 = T.split_lines(dict(d, ready=ready_of(lone)))[1]
    assert "1 that the graph counts and the block does not" in L2 and "that the block counts and the graph" not in L2, L2
    # a ready ticket that the graph leaves out is named, so the headline's ready count and the split's agree in words
    rdy = [dict(g_, ids=g_["ids"] + ["RIMMANDRAKE_STALE_ONE_NOBODY_TOUCHED"]) if g_["key"] == "ready" else
           dict(g_, ids=[i for i in g_["ids"] if i != "RIMMANDRAKE_STALE_ONE_NOBODY_TOUCHED"]) for g_ in SPLIT_GROUPS]
    L4 = T.split_lines(dict(d, ready=ready_of(rdy, count=2)))[1]
    assert "leaves out 2 (1 of them ready to start now)" in L4, L4
    assert "of them ready" not in L, "a sentence names ready tickets that the graph does not leave out: %s" % L
    extra = SPLIT_GROUPS + [{"key": "trouble", "label": "stopped, needs a hand", "ids": ["RIMMANDRAKE_NOT_IN_LEDGER"]}]
    L3 = T.split_lines(dict(d, ready=ready_of(extra)))[1]
    assert "1 that the block counts and the graph does not" in L3 and "counts 7 open" in L3, L3


def t_one_ticket_one_class_in_graph_and_block():
    """promise one-ticket-one-class-in-graph-and-block. A ticket whose home is mod:Pyrelands and whose id and title name no
    mod is one mod's work: the graph draws it as mod, and the block does not count it as work that is not mod work. On the
    code before, the graph called it non-mod and the block put it in "waiting for its mod's Maturation Pipeline run"."""
    import model
    iid, path_iid = "RIMMANDRAKE_FIX_THE_SEAL_LEAK", "RIMMANDRAKE_TRIM_THE_ODD_DEF"
    evs = BASE + [filed(iid, 6, title="Fix the seal leak"),
                  ev("home", iid, 5, home="mod:Pyrelands", group="mods", flag="mod"),
                  filed(path_iid, 6, title="Trim src/RimMandrake/Pyrelands/Defs/odd.xml")]
    fn = N.page_classifier(MODS, set(), set())
    evs = sorted(evs, key=lambda e: (e["ts"], e["tsn"]))
    d = T.hours(evs, NOW, MODS, N.classify, (), [], ("Cauldron",), ("OldMod",), replay=model.replay, classify_item=fn)
    assert iid in d["waiting_ids"]["mod"] and path_iid in d["waiting_ids"]["mod"], \
        "the graph does not draw the mod's tickets as mod: %s" % d["waiting_ids"]
    # the block: the same tickets, as the section reads them
    import selftest_maturation_nonmod as SN
    s = SN.stores()
    w = model.replay(evs)
    for i in (iid, path_iid):
        x = w.items[i]
        s["items"][i] = SN.item(i, x.title, days=0.3, home=x.home)
    sec = N.section(s, SN.NOW, spend=SN.spend)
    for i in (iid, path_iid):
        assert i not in sec["stage_of"], "the block counts %s as work that is not mod work" % i
    keys = {g_["key"] for g_ in sec["work_groups"]["groups"]}
    labels = " ".join(g_["label"] + " " + g_["reason"] for g_ in sec["work_groups"]["groups"])
    assert "mod" not in keys and "its mod's" not in labels and "one mod's work" not in labels, \
        "a group of the block calls a ticket one mod's work: %s" % labels


def t_waiting_counts_only_what_could_start_now():
    """Item RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING: on 2026-11-28 7:45 PM PST the
    graph counted 40 non-mod tickets waiting, of which 13 the game work pause held, 4 were Conductor owed items that
    wait for the owner's word, and 2 were stops that only a hand ends. Each such ticket is left out under its reason;
    the lane's own row decides where the tick has one, list_dispatch._game_paused where it has none."""
    import list_dispatch as LD
    paused_row = "RIMMANDRAKE_BUILD_GAME_THING_THE_LANE_PAUSED"
    paused_unlisted = "RIMMANDRAKE_BUILD_GAME_THING_NO_LANE_ROW"
    owed, stop, refused, heavy = ("RIMMANDRAKE_ASK_OWNER_OWED_CARD_WAITS", "RIMMANDRAKE_CHAIN_STOPPED_BY_HAND_ONE",
                                  "RIMMANDRAKE_CLOSE_REFUSED_BY_HAND_ONE", "RIMMANDRAKE_ADOPT_TOO_HEAVY_HAND_ONE")
    free = "RIMMANDRAKE_FIX_PIPELINE_THING_CAN_START"
    evs = BASE + [filed(paused_row, 9), filed(paused_unlisted, 9), ev("file", owed, 9, title="An owed card", kind="owed", **{"for": "BENCH"}), filed(stop, 9),
                  filed(refused, 9), filed(heavy, 9), filed(free, 9),
                  ev("home", paused_unlisted, 8.5, home="game:planted", group="game", flag="planted"),
                  ev("home", free, 8.5, home="pipeline:planted", group="pipeline", flag="planted")]
    lane = {paused_row: {"decision": "off", "why": LD.GAME_PAUSE_PREFIX + "the owner's order; its home is game:x"},
            stop: {"decision": "chain_stop", "why": "its chain of causes already holds 2 lane runs"},
            refused: {"decision": "close_refused", "why": "the check holds but rimflow close refused"},
            heavy: {"decision": "adopt_too_heavy", "why": "its ## verify did not end inside 120s"},
            free: {"decision": "launch", "why": "the check fails"}}
    keep = LD._game_pause_setting     # the pause as a fixture: the shipped file's switch may be on or off
    LD._game_pause_setting = lambda: {"on": True, "reason": "planted", "advancing_mods": ["FlowWorks"]}
    try:
        d = run(evs, lane_rows=lane)
        d2 = run(evs, lane_rows=dict(lane, **{paused_unlisted: {"decision": "launch", "why": "x"}}))
        LD._game_pause_setting = lambda: {"on": False, "reason": "lifted", "advancing_mods": ["FlowWorks"]}
        off = run(evs, lane_rows={})
    finally:
        LD._game_pause_setting = keep
    assert paused_unlisted in off["waiting_ids"]["nonmod"], "the pause off: the unlisted game ticket can start"
    w = set(d["waiting_ids"]["nonmod"])
    assert free in w and not w & {paused_row, paused_unlisted, owed, stop, refused, heavy}, sorted(w)
    o = d["out"]["nonmod"]
    assert (o.get("paused"), o.get("owed"), o.get("handstop")) == (2, 1, 3), o
    assert d["where"][paused_unlisted] == ("nonmod", "paused"), d["where"].get(paused_unlisted)
    assert d["where"][owed] == ("nonmod", "owed") and d["where"][stop] == ("nonmod", "handstop")
    L = " ".join(T.rule_lines(d))
    for k in ("paused", "owed", "handstop"):
        assert T.GROUP_WORDS[k] in L, (k, L)
    # the lane's row decides: a row that launches is not paused, whatever the rule would say of the item
    assert paused_unlisted in d2["waiting_ids"]["nonmod"], d2["where"].get(paused_unlisted)
    # an `off` row without the game pause's words is no row of the three groups ("any other row is not")
    d4 = run(evs, lane_rows=dict(lane, **{free: {"decision": "off", "why": "its onboard class is off"}}))
    assert free in d4["waiting_ids"]["nonmod"], d4["where"].get(free)
    # with no lane reading given, only the owed group (the ticket's own kind) leaves a ticket out
    d3 = run(evs)
    assert set(d3["waiting_ids"]["nonmod"]) >= {paused_row, stop, free} and owed not in d3["waiting_ids"]["nonmod"]


def t_lane_reads_each_shared_setting_once():
    """Waste read 60 (RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT): one hours() call reads the game work pause
    setting and the mod folder list once, not once for each ticket the lane tick lists not (741 of each on the real
    ledger of 2026-12-16, 2.7 s of a 5.6 s call on the page's 15-minute timer). The tickets' places stay the same."""
    import list_dispatch as LD
    import mod_work as MW
    ids = ["RIMMANDRAKE_BUILD_GAME_THING_UNLISTED_%s" % c for c in "ABCDE"]
    evs = BASE + [filed(i, 9) for i in ids] + [ev("home", i, 8.5, home="game:planted", group="game", flag="planted")
                                               for i in ids]
    n = {"pause": 0, "mods": 0}
    keep_p, keep_m = LD._game_pause_setting, MW.mods

    def pause():
        n["pause"] += 1
        return {"on": True, "reason": "planted", "advancing_mods": ["FlowWorks"]}

    def mods():
        n["mods"] += 1
        return set(MODS)
    LD._game_pause_setting, MW.mods = pause, mods
    try:
        d = run(evs, lane_rows={})
    finally:
        LD._game_pause_setting, MW.mods = keep_p, keep_m
    assert all(d["where"][i] == ("nonmod", "paused") for i in ids), {i: d["where"].get(i) for i in ids}
    assert n == {"pause": 1, "mods": 1}, n
    # A failed mod-folder read is cached and met the same way by each ticket (called once, none left out).
    nf = {"pause": 0, "mods": 0}

    def pause_f():
        nf["pause"] += 1
        return {"on": True, "reason": "planted", "advancing_mods": ["FlowWorks"]}

    def mods_boom():
        nf["mods"] += 1
        raise OSError("mod folder unreadable")
    LD._game_pause_setting, MW.mods = pause_f, mods_boom
    try:
        df = run(evs, lane_rows={})
    finally:
        LD._game_pause_setting, MW.mods = keep_p, keep_m
    assert all(df["where"][i] == ("nonmod", "waiting") for i in ids), {i: df["where"].get(i) for i in ids}
    assert nf == {"pause": 1, "mods": 1}, nf
    # A failed game-work pause read is also cached once across all unlisted tickets.
    npf = {"pause": 0, "mods": 0}

    def pause_boom():
        npf["pause"] += 1
        raise OSError("pause setting unreadable")

    def mods_cnt():
        npf["mods"] += 1
        return set(MODS)
    LD._game_pause_setting, MW.mods = pause_boom, mods_cnt
    try:
        dp = run(evs, lane_rows={})
    finally:
        LD._game_pause_setting, MW.mods = keep_p, keep_m
    assert all(dp["where"][i] == ("nonmod", "waiting") for i in ids), {i: dp["where"].get(i) for i in ids}
    assert npf == {"pause": 1, "mods": 0}, npf


def t_held_counts_every_live_hold_and_stop():
    """the-hold-list (RIMMANDRAKE_READ_THE_75_MOD_TICKETS_NOBODY_IS_ON_ANSWER): a mod held or stopped in the control
    store is held, whichever layer holds it. On 2026-12-16 held_mods() kept only the owner-layer row (PyrelandsMechanics)
    and dropped the `pipe off` rows (control=True) of his five Temporary Stops and seven standing holds, so 37 of the
    page's 75 mod tickets nobody is on sat on a stopped or held mod and nothing could start them."""
    import tempfile
    import mod_owner_hold as MOH
    keep = MOH.load
    evs = sorted(BASE + [filed("RIMMANDRAKE_FIX_PYRELANDS_THING", 9, title="Pyrelands: a thing")],
                 key=lambda e: (e["ts"], e["tsn"]))
    MOH.load = lambda path=None: {"OwnerHeld": {"mod": "OwnerHeld", "store": True},
                                  "PipeOff": {"mod": "PipeOff", "control": True, "until": None},
                                  "Pyrelands": {"mod": "Pyrelands", "control": True, "until": iso(NOW + 24 * H)}}
    with tempfile.TemporaryDirectory() as empty_root:
        try:
            got = T.held_mods()
            d = T.safe(evs, NOW, MODS, N.classify, (), [], N.is_live, root=empty_root)
        finally:
            MOH.load = keep
        assert got == {"OwnerHeld", "PipeOff", "Pyrelands"}, got
        assert d["state"] == "ok" and d["where"]["RIMMANDRAKE_FIX_PYRELANDS_THING"] == ("mod", "held"), d

        def boom(path=None):
            raise OSError("control store unreadable")
        MOH.load = boom
        try:
            bad = T.safe(evs, NOW, MODS, N.classify, (), [], N.is_live, root=empty_root)
        finally:
            MOH.load = keep
        assert bad["state"] == "failed" and "control store unreadable" in bad["cause"], bad


def t_a_ticket_its_filer_owns_does_not_wait():
    """waiting-counts-only-what-could-start-now (RIMMANDRAKE_SORT_THE_OLD_TICKETS_THE_WORKSHOP_PAGE_COUNTS_AS): a ticket
    that list_shape.own_by_kind reads as its holder's own (kind owed, or a direct line marked mine) is left out as
    `owed`; an open direct line, which one free worker may start, still waits. On 2026-12-16 6:35 PM PST 37 of the
    page's 47 non-mod tickets nobody is on were the Conductor's direct lines marked mine, which no lane ever starts."""
    mine, line_open = "RIMMANDRAKE_CONDUCTOR_LINE_MARKED_MINE", "RIMMANDRAKE_CONDUCTOR_LINE_MARKED_OPEN"
    taken = "RIMMANDRAKE_CONDUCTOR_LINE_MARKED_TAKEN"
    evs = BASE + [ev("file", mine, 9, title="A Conductor line", kind="direct", mark="mine", **{"for": "BENCH"}),
                  ev("file", line_open, 9, title="An open line", kind="direct", mark="open", **{"for": "BENCH"}),
                  ev("file", taken, 9, title="A taken line", kind="direct", mark="open", **{"for": "BENCH"}),
                  ev("start", taken, 8, role_unit="rm-detached-bench-worker")]
    d = run(evs)
    assert d["where"][mine] == ("nonmod", "owed"), d["where"].get(mine)
    assert d["where"][taken] == ("nonmod", "owed") and taken not in d["waiting_ids"]["nonmod"], d["where"].get(taken)
    assert line_open in d["waiting_ids"]["nonmod"], d["where"].get(line_open)


def t_hours_folds_the_ledger_once_and_classes_only_window_tickets():
    """Waste fix: hours() folds the ledger once (not twice) and classes only tickets active in the five-day window,
    preserving exact results including blockers closed before the window and old tickets reopened inside it."""
    import model
    old_closed = ["RIMMANDRAKE_OLD_CLOSED_HISTORY_%d" % i for i in range(6)]
    reopened = "RIMMANDRAKE_OLD_CLOSED_REOPENED_ONE"
    blocked_on_old = "RIMMANDRAKE_BLOCKED_ON_OLD_CLOSED_ONE"
    evs = list(BASE)
    for iid in old_closed:
        evs += [filed(iid, 24 * 20), closed(iid, 24 * 15)]
    evs += [filed(reopened, 24 * 20), ev("close", reopened, 24 * 15, sha="0000000", noCode="done", live="unit:foo.timer"),
            ev("live", reopened, 4, seat="RUNNER", result="broken", detail="stopped"),
            filed(blocked_on_old, 8),
            ev("block", blocked_on_old, 7, reason="after old", on=old_closed[0], kind="item")]
    evs = sorted(evs, key=lambda e: (e["ts"], e["tsn"]))
    fn = N.page_classifier(MODS, set(), set())
    counts = {"replay": 0, "classed": []}

    def counted_replay(items, observe=None):
        counts["replay"] += 1
        return model.replay(items, observe=observe)

    def counted_classify(iid, it):
        counts["classed"].append(iid)
        return fn(iid, it)

    d = T.hours(evs, NOW, MODS, N.classify, (), [], ("Cauldron",), ("OldMod",),
                replay=counted_replay, classify_item=counted_classify, lane_rows={})
    assert counts["replay"] == 1, "hours() folded the ledger %d times, not 1" % counts["replay"]
    classed = set(counts["classed"])
    leaked = classed & set(old_closed)
    assert not leaked, "hours() classified tickets closed before the five-day window: %s" % sorted(leaked)
    assert reopened in d["waiting_ids"]["nonmod"], "reopened ticket missing from waiting_ids"
    assert d["opened"]["nonmod"][bin_of(d, 4)] == 1, "reopened ticket not counted as opened"
    assert blocked_on_old in d["waiting_ids"]["nonmod"], "ticket blocked on pre-window closed ticket should not stay parked"
    assert d["mismatch"] == 0, d["mismatch"]


def main():
    tests = [t_hours_of_five_days, t_stocks_and_flows_by_replay, t_left_out_tickets_are_named_and_counted,
             t_mod_by_the_page_rule_and_unclassed_counted, t_worked_is_run_or_lease, t_replay_matches_the_ledger,
             t_graph_is_one_line_with_six_series, t_four_answers_differ, t_headline_never_reads_as_ready,
             t_waiting_non_mod_count_shows_its_split, t_graph_says_what_it_leaves_out_of_the_block,
             t_one_ticket_one_class_in_graph_and_block, t_waiting_counts_only_what_could_start_now,
             t_lane_reads_each_shared_setting_once, t_held_counts_every_live_hold_and_stop,
             t_a_ticket_its_filer_owns_does_not_wait,
             t_hours_folds_the_ledger_once_and_classes_only_window_tickets]
    failed = 0
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:400]))
    print("FAILED %d of %d" % (failed, len(tests)) if failed else "ALL PASS (%d)" % len(tests))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
