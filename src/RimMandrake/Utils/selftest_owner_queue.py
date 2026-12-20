#!/usr/bin/env python3
"""selftest_owner_queue.py — MATURATION_NOW's "Needs Mandrake" and the mods' "waits on you" are one test (offline, fake items).

FLEETWATCH_NEEDS_FIX_NOTHING_WHILE_MODS_WAIT: the header said "Nothing." while ten mods said "waits on you".
Covers: which routings count as his (Relentless tooling holds do not; owner_call does), the
question line (questions file wins, title fallback), fleet_mods.waits_on agreeing with is_his on every case, and
fleet_mods.receipts choosing between a detached and a Relentless run of the same item.
"""
import contextlib
import io
import os
import re
import sys
import tempfile
from collections import Counter
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import owner_queue as Q  # noqa: E402
import fleet_mods as M  # noqa: E402
import model as D  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def it(needs="offline", open_=True, blocked=False, kind=None, title="T"):
    return NS(open=open_, needs=needs, blocked=blocked, blocked_kind=kind, held=False, title=title, state="doing")


def held(kind, why=""):
    return {"status": "held", "hold": {"kind": kind, "why": why, "delivered": True}}


def event(verb, **kw):
    return dict({"event": verb, "seat": "BENCH", "ts": "2026-10-26T12:00:00Z"}, **kw)


def filed(iid, needs="offline"):
    return event("file", id=iid, title=iid, kind="task", needs=needs, **{"for": "BENCH"})


def spawned_owner_ask_stays_after_answer():
    iid, parent = "SPAWNED_OWNER_ASK", "PARENT_TASK"
    events = [filed(parent), event("spawn", name=iid, needs="owner", **{"from": parent, "for": "BENCH"}),
              event("note", id=iid, seat="OWNER", text="Retire it", byCard=True)]
    world = D.replay(events, strict=True)
    n = Q.needs_you(world.items, {}, {}, events)
    check("spawned_owner_ask_stays_after_answer: the open spawn is answered and off his list",
          world.items[iid].open and [x["item"] for x in n["answered"]] == [iid] and not n["lines"])
    events.append(event("needs", id=iid, to="owner"))
    n = Q.needs_you(D.replay(events, strict=True).items, {}, {}, events)
    check("routing the spawn back to the owner returns it to his list", [x["item"] for x in n["lines"]] == [iid]
          and not n["answered"])


def blocked_ask(iid, **kw):
    predecessor = "PREREQUISITE_TASK"
    return [filed(iid, "owner"), filed(predecessor), event("claim", id=predecessor),
            event("block", id=iid, kind="item", on=predecessor, reason="waiting for the prerequisite", **kw)]


def mod_and_header_disagree_on_open_dependency():
    iid = "GRAFFITI_OWNER_ASK"
    events = blocked_ask(iid)
    log = "@@fix\t%d\t%s: prepare the ask\nsrc/RimMandrake/Graffiti/Defs/a.xml\n" % (T0, iid)
    with tempfile.TemporaryDirectory() as td:
        mc = os.path.join(td, "modcheck.json")
        with open(mc, "w") as f:
            f.write("{}")
        with patch.multiple(M, ledger=lambda: (events, D.replay(events, strict=True)), git_log=lambda days: log,
                            run_store_states=lambda **_: {}, mod_folders=lambda: {"Graffiti": "Graffiti"},
                            factory=lambda now: {}, MODCHECK=mc), patch.object(Q, "designer_turns", return_value={}):
            report = M.gather(T0)
            mod = report["mods"][0]
            check("mod_and_header_disagree_on_open_dependency: later ask has no mod waits on you tag",
                  [x["item"] for x in report["needs"]["later"]] == [iid] and not report["needs"]["lines"]
                  and mod["waits_you"] == 0 and not mod["waits"] and mod["stuck"][0]["waits"] == "another item")
            events.append(event("implemented", id="PREREQUISITE_TASK", sha="a" * 40))
            report = M.gather(T0)
            mod = report["mods"][0]
            check("the satisfied dependency puts the ask in both fleet sections", not report["needs"]["later"]
                  and [x["item"] for x in report["needs"]["lines"]] == [iid] and mod["waits_you"] == 1
                  and mod["waits"][0].startswith("waits on you:") and mod["stuck"][0]["waits"] == "you")


def satisfied_build_dependency_still_hides_ask():
    iid = "WAIT_FOR_BUILD_ASK"
    events = blocked_ask(iid, until="built")
    world = D.replay(events, strict=True)
    n = Q.needs_you(world.items, {}, {}, events, now=T0)
    check("the ask waits under later while its predecessor is ready", world.items["PREREQUISITE_TASK"].state == "ready"
          and [x["item"] for x in n["later"]] == [iid] and not n["lines"])
    events.append(event("implemented", id="PREREQUISITE_TASK", sha="a" * 40, needs="bridge",
                        criteria=[{"id": "scene", "level": "L1", "text": "show the built result"}]))
    world = D.replay(events, strict=True)
    n = Q.needs_you(world.items, {}, {}, events, now=T0)
    check("satisfied_build_dependency_still_hides_ask: built predecessor releases the ask before unblock",
          world.items["PREREQUISITE_TASK"].state == "built" and world.items["PREREQUISITE_TASK"].open
          and world.items[iid].blocked and [x["item"] for x in n["lines"]] == [iid] and not n["later"])


def real_books_covers(n, routed):
    buckets = ("lines", "awaiting_designer", "answered", "certified", "conductor", "later", "phase")
    memberships = Counter(x["item"] for bucket in buckets for x in n[bucket])
    return all(memberships[i] == 1 for i in routed)


def real_books_test_omits_later():
    iid = "WAITING_DESIGN_FIRST_TOUCH"
    events = blocked_ask(iid)
    world = D.replay(events, strict=True)
    n = Q.needs_you(world.items, {}, {}, events, turns={}, passes={iid}, certs=set(), now=T0)
    routed = {i for i, x in world.items.items() if i.endswith(Q.first_touch.SUFFIX) and Q.routed(x)}
    listed = {x["item"] for x in n["lines"] if x["item"].endswith(Q.first_touch.SUFFIX)}
    check("the accepted first touch is off the user's queue and under conductor", routed == {iid} and not listed
          and [x["item"] for x in n["conductor"]] == [iid] and not (n["awaiting_designer"] or n["answered"] or n["certified"]))
    check("real_books_test_omits_later: real-books coverage includes the conductor first touch",
          real_books_covers(n, routed))
    duplicate = dict(n, later=[{"item": iid}])
    check("a first touch in both conductor and later fails coverage",
          not real_books_covers(duplicate, routed))
    visible = dict(n, conductor=[], lines=[{"item": iid}])
    check("one listed first touch passes coverage", real_books_covers(visible, routed))
    visible["lines"].append({"item": iid})
    check("a first touch listed twice fails coverage", not real_books_covers(visible, routed))


items = {
    "A_PLAIN_OWNER": it("owner", title="Plain owner ask"),
    "B_PROOF_WEAK": it("owner"),
    "C_SPEND": it("owner"),
    "D_OWNER_CALL": it("owner", title="Owner call"),
    "F_GAMESTAGE": it("owner"),
    "N_FLYER_WORD": it("owner"),
    "G_BLOCKED_OWNER": it("offline", blocked=True, kind="owner", title="Blocked on him"),   # reason: his act 1 (below)
    "H_CLOSED": it("owner", open_=False),
    "I_OFFLINE": it("offline"),
    "J_BLOCKED_ITEM": it("offline", blocked=True, kind="item"),
    "K_HOLD_STR": it("owner", title="old store shape"),
    "L_RELEASED": it("owner", title="hold lifted"),
}
items["G_BLOCKED_OWNER"].blocked_reason = "his act 1: a replacement of art that he kept"
rel = {
    "B_PROOF_WEAK": held("proof_weak", "2 returns and the proof still reads weak"),
    "C_SPEND": held("spend", "item spend limit"),
    "D_OWNER_CALL": held("owner_call", "delegation_policy section 2"),
    "F_GAMESTAGE": held("game", "game phase: stage failed twice"),
    "N_FLYER_WORD": held("game", "game phase: refused again unchanged: proof selftest_flyer_body.py changed since the build"),
    "K_HOLD_STR": {"status": "held", "hold": "owner"},
    "L_RELEASED": {"status": "queued", "hold": {"kind": "proof_weak"}},
}
his = {"A_PLAIN_OWNER", "D_OWNER_CALL", "G_BLOCKED_OWNER", "K_HOLD_STR", "L_RELEASED"}
for iid in sorted(items):
    got = Q.is_his(items[iid], rel.get(iid))
    check("is_his %s -> %s" % (iid, iid in his), got == (iid in his))
    # the mods section can never disagree with the header: same predicate, every case
    check("waits_on agrees %s" % iid, (M.waits_on(items[iid], rel.get(iid)) == "you") == got)

n = Q.needs_you(items, rel, {"D_OWNER_CALL": "Does X bind Y?"})
check("count is the set", n["count"] == len(his) and [x["item"] for x in n["lines"]] == sorted(his))
check("question file wins", {x["item"]: x["q"] for x in n["lines"]}["D_OWNER_CALL"] == "Does X bind Y?")
check("title is the fallback", {x["item"]: x["q"] for x in n["lines"]}["A_PLAIN_OWNER"] == "Plain owner ask")
check("text leads with the count", n["text"].startswith("%d things: " % len(his)))
none = Q.needs_you({"I": it("offline")}, {}, {})
check("nothing his -> empty text, count 0", (none["count"], none["lines"], none["text"], none["topics"], none["answered"]) == (0, [], "", [], []))
check("the seat queue is every tooling hold", [k for k, _, _ in Q.seat_queue(rel)] == ["B_PROOF_WEAK", "C_SPEND", "F_GAMESTAGE", "N_FLYER_WORD"])
check("misrouted lists tooling holds", [k for k, _ in Q.misrouted(items, rel)] == ["B_PROOF_WEAK", "C_SPEND", "F_GAMESTAGE", "N_FLYER_WORD"])



def run_main(*flags):
    """owner_queue's own main(), the flag parsing and printing included, on the fixture store: -> (exit code, lines)."""
    saved = sys.argv, M.ledger, M.run_store_states, Q.designer_turns
    cli_items = dict(items, M_STRIKES=it("owner"))
    cli_rel = dict(rel, M_STRIKES=held("strikes", "3 strikes"))
    sys.argv, M.ledger, M.run_store_states = ["owner_queue.py"] + list(flags), (lambda: ([], NS(items=cli_items))), (lambda **_: cli_rel)
    Q.designer_turns = lambda root=None: {}  # the live Designer queue is not the fixture's (it leaked real turns in, 2026-11-05)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            rc = Q.main()
    finally:
        sys.argv, M.ledger, M.run_store_states, Q.designer_turns = saved
    return rc, out.getvalue().splitlines()


# RELENTLESS_HOLD_FIX_TOOLING_ISNT_OWNERS: --seat is the road the tooling holds go down, so the flag itself is pinned (blind
# check, gap 1: `if a.seat:` -> `if False:` stayed green while seat_queue() alone was called).
rc, rows = run_main("--seat")
check("--seat prints the tooling holds, proof_weak, strikes and a game hold, and nothing else",
      rc == 0 and rows == ["B_PROOF_WEAK\tproof_weak\t2 returns and the proof still reads weak", "C_SPEND\tspend\titem spend limit",
                           "F_GAMESTAGE\tgame\tgame phase: stage failed twice", "M_STRIKES\tstrikes\t3 strikes",
                           "N_FLYER_WORD\tgame\tgame phase: refused again unchanged: proof selftest_flyer_body.py changed since the build"])
check("--seat omits owner_call", not [r for r in rows if r.startswith("D_OWNER_CALL")])
rc, rows = run_main()
check("no flag is his list, with no tooling hold on it",
      rc == 0 and rows[0] == "%d truly his" % len(his) and {r.split("\t")[0] for r in rows[1:len(his) + 1]} == his)
rc, rows = run_main("--misrouted")
check("--misrouted stays its own answer", rc == 0 and rows == ["B_PROOF_WEAK\tproof_weak", "C_SPEND\tspend", "F_GAMESTAGE\tgame", "M_STRIKES\tstrikes", "N_FLYER_WORD\tgame"])

with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "q.json")
    with open(p, "w") as f:
        f.write("[1, 2]")
    check("a malformed questions file reads as empty", Q.load_questions(p) == {})
    check("a missing questions file reads as empty", Q.load_questions(os.path.join(d, "none.json")) == {})
q = Q.load_questions()
check("repo questions file: one non-empty line each", q and all(isinstance(v, str) and v.strip() and "\n" not in v
                                                                 for v in q.values()))

W = NS(items={"Z": NS(open=False, needs="offline", blocked=False, blocked_kind=None, title="z", state="done",
                     verdict=None)})
RZ = {"Z": {"status": "done", "done_at": 1999999000, "enrolled_at": 1999998000, "verdict": "PASS"}}
rc = M.receipts(2000000000, {}, RZ, W, [], [{"item": "Z", "status": "Done", "started": 1999998500, "finished_at": 1999999500}])
check("a newer detached run beats an older Relentless one", len(rc) == 1 and rc[0]["finished_at"] == 1999999500)
rc = M.receipts(2000000000, {}, RZ, W, [], [{"item": "Z", "status": "Done", "started": 1999997000, "finished_at": 1999999500}])
check("an older run finishing later does not", len(rc) == 1 and rc[0].get("store"))

# RUNNING_PAGE_FIX_REVIEW_LEFTOVERS: an answered item leaves the list; a later routing gives it back
evs = [{"event": "file", "needs": "owner", "seat": "OWNER"}, {"event": "note", "seat": "BENCH", "text": "t"}, {"event": "note", "seat": "OWNER", "text": "RULED"},
       {"event": "needs", "to": "owner", "seat": "BENCH"}]
def hist(*idx):
    x = it("owner")
    x.history = list(idx)
    return x
check("no note from him: not answered", not Q.answered(hist(0, 1), evs))
check("his note after the routing: answered", Q.answered(hist(0, 2), evs))
check("routed again after his note: his again", not Q.answered(hist(0, 2, 3), evs))
check("no events given: stays on the list", not Q.answered(hist(0, 2), None))
check("no routing event on record: stays on the list", not Q.answered(hist(2), evs))
check("is_his honours answered only with events", Q.is_his(hist(0, 2), None) and not Q.is_his(hist(0, 2), None, evs))
items2 = {"DRAW_A": hist(0), "DRAW_B": hist(0), "DRAW_C": hist(0, 2), "K_X": hist(0)}
n = Q.needs_you(items2, {}, {"DRAW_A": "Look?", "DRAW_B": "Press?"}, evs)
check("answered items are named, not counted", n["count"] == 3 and [a["item"] for a in n["answered"]] == ["DRAW_C"])
check("a shared leading word folds to one row", [t["topic"] for t in n["topics"]] == ["DRAW", "K"] and n["topics"][0]["items"] == ["DRAW_A", "DRAW_B"] and n["topics"][0]["others"] == ["Press?"])

# OWNER_QUEUE_FIX_FIRST_TOUCH_NEEDS_PASS: a first-touch row is his once its Designer pass exists, and stays open before that
def ftit(iid, needs="owner"):
    x = it(needs, title="pass on " + iid)
    x.id = iid
    return x


with tempfile.TemporaryDirectory() as root:
    def concept(name, files, stage=None):
        d = os.path.join(root, name)
        os.makedirs(d)
        for f in files:
            open(os.path.join(d, f), "w").close()
        if stage is not None:
            with open(os.path.join(d, "stage.json"), "w") as f:
                f.write(stage)
    concept("Done", ["result.run-1.json"])
    concept("Rejected", ["result.run-1.rejected.json"])
    concept("Unclosed", ["result.json"])
    concept("Empty", [])
    concept("Odd_Name", ["result.run-2.json"], '{"item": "HANDFILED_DESIGN_FIRST_TOUCH"}')
    concept("Garbled", ["result.run-3.json"], "{not json")
    concept("_dry_walk", ["result.run-4.json"])
    passes = Q.read_designer_passes(root)
    check("an accepted result is a pass; rejected, unclosed, empty and _dry_walk are not",
          passes == {"DONE_DESIGN_FIRST_TOUCH", "ODDNAME_DESIGN_FIRST_TOUCH", "HANDFILED_DESIGN_FIRST_TOUCH", "GARBLED_DESIGN_FIRST_TOUCH"})
    check("an unreadable concepts root answers None, never an empty set", Q.read_designer_passes(os.path.join(root, "no_such")) is None)
    check("designer_passes reads the root it is given", Q.designer_passes(root) == passes)
    concept("Late", ["result.run-5.json"])
    check("the memo holds inside its window", "LATE_DESIGN_FIRST_TOUCH" not in Q.designer_passes(root))
    at, got = Q._passes_memo[root]
    Q._passes_memo[root] = (at - Q.PASSES_TTL - 1, got)
    check("a long-lived board sees a new result after the window", "LATE_DESIGN_FIRST_TOUCH" in Q.designer_passes(root))

    # RIMMANDRAKE_CERTIFY_FIRST_TOUCH_BY_OWNER_LOCK: his own lock of the Design Version is the certification §2.7 keeps
    # for him. Graffiti sat under Needs Mandrake after "Lock as 0.1.0 now".
    def version(name, text):
        os.makedirs(os.path.join(root, name, "version"), exist_ok=True)
        with open(os.path.join(root, name, "version", "VERSION.json"), "w") as f:
            f.write(text)
    concept("Locked", ["result.run-6.json"], '{"item": "LOCKED_DESIGN_FIRST_TOUCH"}')
    version("Locked", '{"state": "locked", "locked_by": "owner"}')
    concept("PipeLocked", ["result.run-7.json"])
    version("PipeLocked", '{"state": "locked", "locked_by": "pipeline"}')
    concept("Drafting", ["result.run-8.json"])
    version("Drafting", '{"state": "draft", "locked_by": "owner"}')
    concept("BadVer", ["result.run-9.json"])
    version("BadVer", '{not json')
    certs = Q.read_certified(root)
    check("his lock certifies; a pipeline lock, a draft, a garbled VERSION.json and no VERSION.json do not",
          certs == {"LOCKED_DESIGN_FIRST_TOUCH"})
    # RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS: the Conductor window's lock certifies when its ledger event
    # is the Conductor's act (conductor_acts.lock_problem); one whose event is not certifies nothing
    concept("CondLocked", ["result.run-10.json"])
    version("CondLocked", '{"state": "locked", "locked_by": "conductor", "conductor_event": "OWNER:1"}')
    concept("CondBad", ["result.run-11.json"])
    version("CondBad", '{"state": "locked", "locked_by": "conductor", "conductor_event": "OWNER:2"}')
    real = Q._conductor_lock_ok
    Q._conductor_lock_ok = lambda v: v.get("conductor_event") == "OWNER:1"
    try:
        certs = Q.read_certified(root)
    finally:
        Q._conductor_lock_ok = real
    check("the Conductor's lock certifies; a 'conductor' lock whose event is not its act does not",
          certs == {"LOCKED_DESIGN_FIRST_TOUCH", "CONDLOCKED_DESIGN_FIRST_TOUCH"})
    check("a 'conductor' lock with no ledger event to read certifies nothing",
          real({"state": "locked", "locked_by": "conductor"}) is False)
    check("an unreadable concepts root certifies nothing (None)", Q.read_certified(os.path.join(root, "no_such")) is None)

ft = {i: ftit(i) for i in ("BARE_DESIGN_FIRST_TOUCH", "DONE_DESIGN_FIRST_TOUCH", "TURN_DESIGN_FIRST_TOUCH", "HELD_DESIGN_FIRST_TOUCH", "SAID_DESIGN_FIRST_TOUCH")}
ft["OFFLINE_DESIGN_FIRST_TOUCH"] = ftit("OFFLINE_DESIGN_FIRST_TOUCH", "offline")
ft["PLAIN_OWNER_ASK"] = ftit("PLAIN_OWNER_ASK")
ft["BARE_DESIGN_FIRST_TOUCH"].history = [0]
ft["SAID_DESIGN_FIRST_TOUCH"].history = [0, 2]
ftrel = {"HELD_DESIGN_FIRST_TOUCH": held("proof_weak", "weak")}
ftpass = {"DONE_DESIGN_FIRST_TOUCH"}
ftturn = {"TURN_DESIGN_FIRST_TOUCH": "Turn waits on you"}
n = Q.needs_you(ft, ftrel, {}, evs, ftturn, passes=ftpass)
check("listed: a row with a waiting turn and any non-first-touch ask; first-touch passes stay off the user's queue",
      [x["item"] for x in n["lines"]] == ["PLAIN_OWNER_ASK", "TURN_DESIGN_FIRST_TOUCH"])
check("the accepted first-touch pass is routed to the Conductor bucket",
      [x["item"] for x in n["conductor"]] == ["DONE_DESIGN_FIRST_TOUCH"])
check("the waiting turn's line is its question", {x["item"]: x["q"] for x in n["lines"]}["TURN_DESIGN_FIRST_TOUCH"] == "Turn waits on you")
check("a passless row is named, not lost; his answered row and a tooling hold are not on that list",
      [x["item"] for x in n["awaiting_designer"]] == ["BARE_DESIGN_FIRST_TOUCH"] and [x["item"] for x in n["answered"]] == ["SAID_DESIGN_FIRST_TOUCH"])
check("the row stays open: needs_you changes no item", ft["BARE_DESIGN_FIRST_TOUCH"].open and ft["BARE_DESIGN_FIRST_TOUCH"].needs == "owner")
ft["LOCKED_DESIGN_FIRST_TOUCH"] = ftit("LOCKED_DESIGN_FIRST_TOUCH")
n = Q.needs_you(ft, ftrel, {}, evs, ftturn, passes=ftpass | {"LOCKED_DESIGN_FIRST_TOUCH"}, certs={"LOCKED_DESIGN_FIRST_TOUCH"})
check("a row his lock certified is off his list and named under certified",
      "LOCKED_DESIGN_FIRST_TOUCH" not in [x["item"] for x in n["lines"]] and [x["item"] for x in n["certified"]] == ["LOCKED_DESIGN_FIRST_TOUCH"]
      and "DONE_DESIGN_FIRST_TOUCH" not in [x["item"] for x in n["lines"]]
      and [x["item"] for x in n["conductor"]] == ["DONE_DESIGN_FIRST_TOUCH"])
saved_c = Q.certified_ids
Q.certified_ids = lambda root=None: None
try:
    check("an unread lock (certs None) keeps a first-touch row off the user's queue",
          not Q.is_his(ft["LOCKED_DESIGN_FIRST_TOUCH"], None, passes={"LOCKED_DESIGN_FIRST_TOUCH"}))
finally:
    Q.certified_ids = saved_c
check("a certified id that is not a first-touch row changes nothing", Q.is_his(ft["PLAIN_OWNER_ASK"], None, certs={"PLAIN_OWNER_ASK"}))
del ft["LOCKED_DESIGN_FIRST_TOUCH"]
saved = Q.designer_passes
Q.designer_passes = lambda root=None: None
try:
    check("a concepts root that cannot be read still keeps a first-touch row off the user's queue",
          not Q.is_his(ftit("X_DESIGN_FIRST_TOUCH"), None) and not Q.awaiting_designer(ftit("X_DESIGN_FIRST_TOUCH")))
    Q.designer_passes = lambda root=None: {"DONE_DESIGN_FIRST_TOUCH"}
    # the page's tags read the same test with no passes passed: neither bare nor done first-touch waits on 'you'
    check("waits_on and is_his agree with no passes passed", M.waits_on(ft["BARE_DESIGN_FIRST_TOUCH"], None, []) == "" and M.waits_on(ft["DONE_DESIGN_FIRST_TOUCH"], None, []) == "")
    check("the mods' stuck line says who it waits on", (M.stuck_of(ft["BARE_DESIGN_FIRST_TOUCH"], None, [])["waits"] == "the Designer"
                                                        and M.stuck_of(ft["DONE_DESIGN_FIRST_TOUCH"], None, [])["waits"] == "the Conductor"))
    check("a non-first-touch row never asks the Designer's folder", not Q.awaiting_designer(ft["PLAIN_OWNER_ASK"]))
finally:
    Q.designer_passes = saved

# an item whose turn has not come is not his today: a dated wait ahead, or a block on a ticket that is still open
# (RIMMANDRAKE_REVIEW_RULE_FILE_LENGTH_CEILING_HE_LEFT_OFF, waiting to 2026-12-05, sat under Needs Mandrake on 11-23)
T0 = 1_800_000_000.0


def lit(iid, **kw):
    x = it("owner", title=iid)
    x.id, x.wait_until, x.blocked_on, x.blocked_also = iid, None, None, ()
    for k, v in kw.items():
        setattr(x, k, v)
    return x


lits = {"DATE_AHEAD": lit("DATE_AHEAD", wait_until="2027-03-01T08:00:00Z"),
        "DATE_PASSED": lit("DATE_PASSED", wait_until="2026-01-01T08:00:00Z"),
        "DATE_UNREADABLE": lit("DATE_UNREADABLE", wait_until="soon"),
        "AFTER_OPEN": lit("AFTER_OPEN", blocked=True, blocked_kind="item", blocked_on="P_OPEN"),
        "AFTER_OPEN_NO_KIND": lit("AFTER_OPEN_NO_KIND", blocked=True, blocked_on="P_OPEN"),
        "AFTER_DONE": lit("AFTER_DONE", blocked=True, blocked_kind="item", blocked_on="P_DONE"),
        "AFTER_UNKNOWN": lit("AFTER_UNKNOWN", blocked=True, blocked_kind="item", blocked_on="P_NEVER_FILED"),
        "HIS_BLOCK": lit("HIS_BLOCK", blocked=True, blocked_kind="owner", blocked_reason="his act 2: replace a picture he kept"),
        "P_OPEN": it("offline"), "P_DONE": it("offline", open_=False)}
ln = Q.needs_you(lits, {}, {}, evs=[], now=T0)
check("a date ahead or an open predecessor: not his today", {x["item"] for x in ln["lines"]} ==
      {"DATE_PASSED", "DATE_UNREADABLE", "AFTER_DONE", "AFTER_UNKNOWN", "HIS_BLOCK"})
check("it is named under later, never lost", {x["item"] for x in ln["later"]} == {"DATE_AHEAD", "AFTER_OPEN", "AFTER_OPEN_NO_KIND"})
check("a waiting Designer turn is his whatever the wait", {x["item"] for x in Q.needs_you(
    {"DATE_AHEAD": lits["DATE_AHEAD"]}, {}, {}, evs=[], turns={"DATE_AHEAD": "turn"}, now=T0)["lines"]} == {"DATE_AHEAD"})

spawned_owner_ask_stays_after_answer()
mod_and_header_disagree_on_open_dependency()
satisfied_build_dependency_still_hides_ask()
real_books_test_omits_later()

# the real books: every first-touch row routed to him is on exactly one list, and a listed one has its pass or its turn
real_evs, real_w = M.ledger()
real_turns, real_passes = Q.designer_turns(), Q.read_designer_passes(os.path.join(Q.REPO, "design", "concepts"))  # this tree, whichever clone runs it
n = Q.needs_you(real_w.items, {}, {}, real_evs, real_turns, passes=real_passes)
first_touch_suffix = Q.first_touch.SUFFIX
listed = {x["item"] for x in n["lines"] if x["item"].endswith(first_touch_suffix)}
real_routed = {i for i, x in real_w.items.items() if i.endswith(first_touch_suffix) and Q.routed(x)}
check("real books: the concepts root reads", real_passes is not None)
check("real books: no listed first-touch row lacks a pass or a turn", all(i in real_passes or i in real_turns for i in listed))
check("real books: every routed first-touch row is on exactly one list", real_books_covers(n, real_routed))
real_certs = Q.read_certified(os.path.join(Q.REPO, "design", "concepts"))
check("real books: no listed first-touch row is one his lock already certified", real_certs is not None and not (listed & real_certs))
print("real books: %d first touches listed, %d awaiting their Designer pass" % (len(listed), len(n["awaiting_designer"])))


# RIMMANDRAKE_SHOW_ONLY_REAL_ASKS_UNDER_NEEDS_MANDRAKE_SEVEN_WAIT_A_PHASE: the page listed 9 under "Needs Mandrake"; 7 of them
# were full-mod-list tickets blocked "until the owner opens the integration phase". No act of his today clears one of those.
PHASE_WHY = ("the owner opens the integration phase (about version 0.3.0 of every mod): this ticket's work is only for the full "
             "mod list, retired 2026-11-24 until then")


def phase_item(why=PHASE_WHY, needs="owner", kind="owner"):
    x = it(needs, blocked=True, kind=kind, title="Full-list work")
    x.blocked_reason, x.id = why, "X"
    return x


real_ask = it("owner", title="Fly the flyer")
ph = Q.needs_you({"PH_ONE": phase_item(), "PH_TWO": phase_item(needs="bridge"), "REAL_ONE": real_ask}, {}, {}, evs=[])
check("an item that waits for the integration phase is not under Needs Mandrake",
      [x["item"] for x in ph["lines"]] == ["REAL_ONE"] and ph["count"] == 1)
check("each phase-waiting item is listed on its own", [x["item"] for x in ph.get("phase", [])] == ["PH_ONE", "PH_TWO"])
other = Q.needs_you({"BLK": phase_item(why="the owner picks the art style first")}, {}, {}, evs=[])
check("an owner block that names none of his acts waits for his word (no Conductor 'ASK HIS:' note): not his today",
      other["lines"] == [] and [x["item"] for x in other.get("phase", [])] == ["BLK"]
      and other["phase"][0]["q"] == "the owner picks the art style first")
check("a block on a kind other than owner is not read for the phase words",
      not Q.phase_wait(phase_item(kind="item")))
md = Q.one_view([{"item": "REAL_ONE", "q": "Sit for the flight test, 20 min"}], [], None, phase=[{"item": "PH_ONE", "q": "x"}, {"item": "PH_TWO", "q": "y"}])
check("the view shows the waits title with its count (2)", Q.PHASE_TITLE + " (2)" in md)
check("the view says so for zero phase items too, and nothing else changed when none is given",
      "Waits for a phase" not in Q.one_view([], [], None))
check("a line that states no minutes says so", "minutes: not stated" in Q.one_view([{"item": "A", "q": "Look at it"}], [], None))
check("a line that states minutes does not", "minutes: not stated" not in md)
check("repo questions file: every real owner ask on the live books states its minutes",
      all(re.search(r"\d+ ?min", q.get(i, "")) for i in ("FLYERFRAMES_PROVE_JOINT_SESSION",
                                                           "RIMMANDRAKE_HEAR_DROID_NIGHT_QUIZ_THEN_AUDITION_CLAUDE_IS_DEAF")))


# 2026-11-26 23:43Z: a run blocked 15 faction tickets kind owner on his words "We are not ready to do faction work yet.
# The tribes sleep until we start faction work much later." They sat under Needs Mandrake as asks.
FACTION_WHY = ('Faction work waits for the owner\'s word: no faction work starts until he says so (owner, 2026-11-26: "We are '
               'not ready to do faction work yet. The tribes sleep until we start faction work much later.")')
fa = Q.needs_you({"FA_ONE": phase_item(why=FACTION_WHY), "REAL_ONE": real_ask}, {}, {}, evs=[])
check("an item that sleeps until he starts faction work is not under Needs Mandrake",
      [x["item"] for x in fa["lines"]] == ["REAL_ONE"] and [x["item"] for x in fa["phase"]] == ["FA_ONE"])


# RIMMANDRAKE_SWEEP_DETAIL_PAGE_STALE_ASKS_HE_SAYS_NEED_CONDUCTOR (page of 5:50 AM PST 2026-12-04): 8 of the 12 lines under
# "Needs Mandrake" were owner blocks that wait for his word or his hold (a not-for-now, a pause, CANNOT SUCCEED NOW
# until he says so), and the list "You answered; the next move is ours" held three waits on his phase or hold and one
# desk act that only he can sit. The reasons below are today's ledger text of those items.
WORD_WHY = "his word of about 9:45 AM PST 2026-12-01: not for now; it waits for his word"           # KINETIC_BLAST_WEAPONS_1
PAUSE_WHY = ("waits for his word: on 2026-12-02 at about 9:50 PM PST he paused the species head redraw until experiments "
             "on painted eyes and facial animation are done")                                       # the alien heads items
HOLD_WHY = ("nine of the ten kit lines are installed. The last part needs a live run. Contagion is held by the owner, and "
            "a hold keeps live runs held. The part waits for the lift of that hold by the owner or the Conductor")
CSN_WHY = ("CANNOT SUCCEED NOW: the eval runs once, on his word that the Crystallize skill edits are finished. Lift on his "
           "word that the edits are finished")
ACT_WHY = ("CANNOT SUCCEED NOW: the one part left is a physical act at the desk with him present. The "
           "Conductor offers him the sitting")
wd = Q.needs_you({"WORD": phase_item(why=WORD_WHY), "PAUSE": phase_item(why=PAUSE_WHY), "HOLD": phase_item(why=HOLD_WHY),
                  "CSN": phase_item(why=CSN_WHY), "ACT": phase_item(why=ACT_WHY), "REAL_ONE": real_ask}, {}, {}, evs=[])
check("an-owner-block-on-his-word-is-a-wait: a not-for-now, a pause, a hold and a 'his word' block are not under Needs Mandrake",
      sorted(x["item"] for x in wd["lines"]) == ["ACT", "REAL_ONE"])
check("an-owner-block-on-his-word-is-a-wait: each is listed under the waits, with its block reason as its line",
      sorted(x["item"] for x in wd["phase"]) == ["CSN", "HOLD", "PAUSE", "WORD"]
      and {x["item"]: x["q"] for x in wd["phase"]}.get("WORD") == WORD_WHY)
check("an-owner-block-on-his-word-is-a-wait: a wait on his word is marked kind word; an integration wait is kind phase",
      {x["item"]: x.get("kind") for x in wd["phase"]}.get("WORD") == "word"
      and {x["item"]: x.get("kind") for x in ph["phase"]}.get("PH_ONE") == "phase")


def ev_at(ts, verb, **kw):
    return dict(event(verb, **kw), ts=ts)


def vet_case(note):
    evs = [ev_at("2026-12-01T10:00:00Z", "file", id="VET", title="Pick a style", kind="task", needs="offline", **{"for": "BENCH"}),
           ev_at("2026-12-01T11:00:00Z", "block", id="VET", kind="owner", reason="the owner picks the art style first")]
    if note:
        evs.append(ev_at("2026-12-01T12:00:00Z", "note", id="VET", text=note))
    return Q.needs_you(D.replay(evs, strict=True).items, {}, {}, evs)


check("an-owner-block-on-his-word-is-a-wait: the Conductor's 'ASK HIS:' note after the block keeps it his",
      [x["item"] for x in vet_case("ASK HIS: only he can choose between his two kept styles")["lines"]] == ["VET"])
check("an-owner-block-on-his-word-is-a-wait: with no such note it waits",
      [x["item"] for x in vet_case(None)["phase"]] == ["VET"] and not vet_case(None)["lines"])


def answered_case(iid, block_reason=None, needs="owner", questions=None):
    evs = [ev_at("2026-11-05T06:00:00Z", "file", id=iid, title=iid, kind="task", needs=needs, **{"for": "BENCH"})]
    if block_reason:
        evs.append(ev_at("2026-11-27T18:15:00Z", "block", id=iid, kind="owner", reason=block_reason))
    evs.append(ev_at("2026-12-03T10:44:00Z", "note", id=iid, seat="OWNER", text="Returned whole job: it never started"))
    return Q.needs_you(D.replay(evs, strict=True).items, {}, questions or {}, evs)


tps = answered_case("TPS_LIKE", block_reason="held by the owner's hold on full-list work: full-list testing is retired "
                                             "until the integration phase")
check("ours-never-holds-a-wait-of-his: an answered owner block on the integration phase is a wait, not ours",
      tps["answered"] == [] and [x["item"] for x in tps["phase"]] == ["TPS_LIKE"])
strip = answered_case("STRIP_LIKE", block_reason="waits for the owner's lift of his 2026-11-16 hold on Stillsand, "
                                                 "FeverWood and Contagion: every part is a def or DLL build on those held mods")
check("ours-never-holds-a-wait-of-his: an answered owner block on his mod hold is a wait, not ours",
      strip["answered"] == [] and [x["item"] for x in strip["phase"]] == ["STRIP_LIKE"])
fly = answered_case("NET_LIKE", questions={"NET_LIKE": "Sit at the desk for a physical act: plug in the controller. About 15 min."})
check("ours-never-holds-a-sitting-of-his: a note does not do a physical act at the desk; it stays under Needs Mandrake",
      fly["answered"] == [] and [x["item"] for x in fly["lines"]] == ["NET_LIKE"])
plain = answered_case("PLAIN_LIKE", questions={"PLAIN_LIKE": "Decide whether to carry the art onto the twin"})
check("ours-never-holds-a-sitting-of-his: an answered ask that is no sitting of his is still ours",
      [x["item"] for x in plain["answered"]] == ["PLAIN_LIKE"] and not plain["lines"])

def lane_hold_case(vet):
    route = {"who": "owner", "ask": "Lift your 2026-11-16 hold on Stillsand, Fever Wood and Contagion? No evidence asks for "
                                    "the lift now; this waits on his own word.", "resumes": "the next Work Bundle"}
    evs = [ev_at("2026-12-03T00:30:00Z", "file", id="LANE_HOLD", title="Strip held biomes", kind="task", needs="offline",
                 **{"for": "BENCH"}),
           ev_at("2026-12-03T00:39:06Z", "shape", id="LANE_HOLD", parts=[{"name": "strip", "effect": None, "fooled_by": None,
                                                                          "route": route}]),
           ev_at("2026-12-03T00:39:53Z", "block", id="LANE_HOLD", kind="owner",
                 reason="waits for the owner's lift of his 2026-11-16 hold on Stillsand, FeverWood and Contagion")]
    if vet:
        evs.append(ev_at("2026-12-03T01:00:00Z", "note", id="LANE_HOLD", text="ASK HIS: a reason to lift now exists"))
    evs.append(ev_at("2026-12-03T10:44:40Z", "note", id="LANE_HOLD", seat="OWNER", text="Returned whole job: never started"))
    return Q.needs_you(D.replay(evs, strict=True).items, {}, {}, evs)


lh = lane_hold_case(False)
check("ours-never-holds-a-wait-of-his: an unvetted lane ask on an owner block on his hold is a wait, not ours",
      not lh["answered"] and not lh["lines"] and [x["item"] for x in lh["phase"]] == ["LANE_HOLD"])
check("ours-never-holds-a-wait-of-his: a vetted lane ask on such a block is not read as a wait",
      [x["item"] for x in lane_hold_case(True)["phase"]] == [])

check("minutes-in-words: 'about ten minutes' states its minutes",
      "minutes: not stated" not in Q.one_view([{"item": "A", "q": "Reseat the drive, about ten minutes of his hands"}], [], None))
wv = Q.one_view([], [], None, phase=[{"item": "W1", "q": WORD_WHY, "kind": "word"},
                                     {"item": "P1", "q": PHASE_WHY, "kind": "phase"},
                                     {"item": "P2", "q": PHASE_WHY, "kind": "phase"}])
check("the-waits-name-each-wait-on-his-word: the view lists the wait on his word with its item, and counts the phase waits",
      "(2)" not in wv and "(3)" in wv and "`W1`" in wv and WORD_WHY[:40] in wv and "2 more" in wv and "`P1`" not in wv)

print("RESULT %s (%d fail)" % ("GREEN" if not FAILS else "RED", len(FAILS)))
sys.exit(1 if FAILS else 0)
