#!/usr/bin/env python3
"""selftest_owner_queue.py: what truly waits on the user, read from the ledger (offline, fake items).

Covers which routings count as his, the question line (questions file wins, title fallback), an answered ask that leaves
the list, a date or prerequisite ahead, and a wait on a phase, a hold or his word."""
import os
import re
import sys
import tempfile
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import owner_queue as Q  # noqa: E402
import model as D  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def it(needs="offline", open_=True, blocked=False, kind=None, title="T"):
    return NS(open=open_, needs=needs, blocked=blocked, blocked_kind=kind, held=False, title=title, state="doing")


def event(verb, **kw):
    return dict({"event": verb, "seat": "BENCH", "ts": "2026-10-26T12:00:00Z"}, **kw)


def filed(iid, needs="offline"):
    return event("file", id=iid, title=iid, kind="task", needs=needs, **{"for": "BENCH"})


def spawned_owner_ask_stays_after_answer():
    iid, parent = "SPAWNED_OWNER_ASK", "PARENT_TASK"
    events = [filed(parent), event("spawn", name=iid, needs="owner", **{"from": parent, "for": "BENCH"}),
              event("note", id=iid, seat="OWNER", text="Retire it", byCard=True)]
    world = D.replay(events, strict=True)
    n = Q.needs_you(world.items, {}, events)
    check("spawned_owner_ask_stays_after_answer: the open spawn is answered and off his list",
          world.items[iid].open and [x["item"] for x in n["answered"]] == [iid] and not n["lines"])
    events.append(event("needs", id=iid, to="owner"))
    n = Q.needs_you(D.replay(events, strict=True).items, {}, events)
    check("routing the spawn back to the owner returns it to his list", [x["item"] for x in n["lines"]] == [iid]
          and not n["answered"])


def blocked_ask(iid, **kw):
    predecessor = "PREREQUISITE_TASK"
    return [filed(iid, "owner"), filed(predecessor), event("claim", id=predecessor),
            event("block", id=iid, kind="item", on=predecessor, reason="waiting for the prerequisite", **kw)]


def satisfied_build_dependency_still_hides_ask():
    iid = "WAIT_FOR_BUILD_ASK"
    events = blocked_ask(iid, until="built")
    world = D.replay(events, strict=True)
    n = Q.needs_you(world.items, {}, events, now=T0)
    check("the ask waits under later while its predecessor is ready", world.items["PREREQUISITE_TASK"].state == "ready"
          and [x["item"] for x in n["later"]] == [iid] and not n["lines"])
    events.append(event("implemented", id="PREREQUISITE_TASK", sha="a" * 40, needs="bridge",
                        criteria=[{"id": "scene", "level": "L1", "text": "show the built result"}]))
    world = D.replay(events, strict=True)
    n = Q.needs_you(world.items, {}, events, now=T0)
    check("satisfied_build_dependency_still_hides_ask: built predecessor releases the ask before unblock",
          world.items["PREREQUISITE_TASK"].state == "built" and world.items["PREREQUISITE_TASK"].open
          and world.items[iid].blocked and [x["item"] for x in n["lines"]] == [iid] and not n["later"])


items = {
    "A_PLAIN_OWNER": it("owner", title="Plain owner ask"),
    "D_OWNER_CALL": it("owner", title="Owner call"),
    "G_BLOCKED_OWNER": it("offline", blocked=True, kind="owner", title="Blocked on him"),   # reason: his act 1 (below)
    "H_CLOSED": it("owner", open_=False),
    "I_OFFLINE": it("offline"),
    "J_BLOCKED_ITEM": it("offline", blocked=True, kind="item"),
    "K_HOLD_STR": it("owner", title="old store shape"),
    "L_RELEASED": it("owner", title="hold lifted"),
}
items["G_BLOCKED_OWNER"].blocked_reason = "his act 1: a replacement of art that he kept"
his = {"A_PLAIN_OWNER", "D_OWNER_CALL", "G_BLOCKED_OWNER", "K_HOLD_STR", "L_RELEASED"}
for iid in sorted(items):
    got = Q.is_his(items[iid])
    check("is_his %s -> %s" % (iid, iid in his), got == (iid in his))

n = Q.needs_you(items, {"D_OWNER_CALL": "Does X bind Y?"})
check("count is the set", n["count"] == len(his) and [x["item"] for x in n["lines"]] == sorted(his))
check("question file wins", {x["item"]: x["q"] for x in n["lines"]}["D_OWNER_CALL"] == "Does X bind Y?")
check("title is the fallback", {x["item"]: x["q"] for x in n["lines"]}["A_PLAIN_OWNER"] == "Plain owner ask")
check("text leads with the count", n["text"].startswith("%d things: " % len(his)))
none = Q.needs_you({"I": it("offline")}, {})
check("nothing his -> empty text, count 0", (none["count"], none["lines"], none["text"], none["topics"], none["answered"]) == (0, [], "", [], []))


with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "q.json")
    with open(p, "w") as f:
        f.write("[1, 2]")
    check("a malformed questions file reads as empty", Q.load_questions(p) == {})
    check("a missing questions file reads as empty", Q.load_questions(os.path.join(d, "none.json")) == {})
q = Q.load_questions()
check("repo questions file: one non-empty line each", q and all(isinstance(v, str) and v.strip() and "\n" not in v
                                                                 for v in q.values()))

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
check("is_his honours answered only with events", Q.is_his(hist(0, 2)) and not Q.is_his(hist(0, 2), evs))
items2 = {"DRAW_A": hist(0), "DRAW_B": hist(0), "DRAW_C": hist(0, 2), "K_X": hist(0)}
n = Q.needs_you(items2, {"DRAW_A": "Look?", "DRAW_B": "Press?"}, evs)
check("answered items are named, not counted", n["count"] == 3 and [a["item"] for a in n["answered"]] == ["DRAW_C"])
check("a shared leading word folds to one row", [t["topic"] for t in n["topics"]] == ["DRAW", "K"] and n["topics"][0]["items"] == ["DRAW_A", "DRAW_B"] and n["topics"][0]["others"] == ["Press?"])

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
ln = Q.needs_you(lits, {}, evs=[], now=T0)
check("a date ahead or an open predecessor: not his today", {x["item"] for x in ln["lines"]} ==
      {"DATE_PASSED", "DATE_UNREADABLE", "AFTER_DONE", "AFTER_UNKNOWN", "HIS_BLOCK"})
check("it is named under later, never lost", {x["item"] for x in ln["later"]} == {"DATE_AHEAD", "AFTER_OPEN", "AFTER_OPEN_NO_KIND"})
spawned_owner_ask_stays_after_answer()
satisfied_build_dependency_still_hides_ask()


# RIMMANDRAKE_SHOW_ONLY_REAL_ASKS_UNDER_NEEDS_MANDRAKE_SEVEN_WAIT_A_PHASE: the page listed 9 under "Needs Mandrake"; 7 of them
# were full-mod-list tickets blocked "until the owner opens the integration phase". No act of his today clears one of those.
PHASE_WHY = ("the owner opens the integration phase (about version 0.3.0 of every mod): this ticket's work is only for the full "
             "mod list, retired 2026-11-24 until then")


def phase_item(why=PHASE_WHY, needs="owner", kind="owner"):
    x = it(needs, blocked=True, kind=kind, title="Full-list work")
    x.blocked_reason, x.id = why, "X"
    return x


real_ask = it("owner", title="Fly the flyer")
ph = Q.needs_you({"PH_ONE": phase_item(), "PH_TWO": phase_item(needs="bridge"), "REAL_ONE": real_ask}, {}, evs=[])
check("an item that waits for the integration phase is not under Needs Mandrake",
      [x["item"] for x in ph["lines"]] == ["REAL_ONE"] and ph["count"] == 1)
check("each phase-waiting item is listed on its own", [x["item"] for x in ph.get("phase", [])] == ["PH_ONE", "PH_TWO"])
other = Q.needs_you({"BLK": phase_item(why="the owner picks the art style first")}, {}, evs=[])
check("an owner block that names none of his acts waits for his word (no Conductor 'ASK HIS:' note): not his today",
      other["lines"] == [] and [x["item"] for x in other.get("phase", [])] == ["BLK"]
      and other["phase"][0]["q"] == "the owner picks the art style first")
check("a block on a kind other than owner is not read for the phase words",
      not Q.phase_wait(phase_item(kind="item")))
check("repo questions file: every real owner ask on the live books states its minutes",
      all(re.search(r"\d+ ?min", q.get(i, "")) for i in ("FLYERFRAMES_PROVE_JOINT_SESSION",
                                                           "RIMMANDRAKE_HEAR_DROID_NIGHT_QUIZ_THEN_AUDITION_CLAUDE_IS_DEAF")))


# 2026-11-26 23:43Z: a run blocked 15 faction tickets kind owner on his words "We are not ready to do faction work yet.
# The tribes sleep until we start faction work much later." They sat under Needs Mandrake as asks.
FACTION_WHY = ('Faction work waits for the owner\'s word: no faction work starts until he says so (owner, 2026-11-26: "We are '
               'not ready to do faction work yet. The tribes sleep until we start faction work much later.")')
fa = Q.needs_you({"FA_ONE": phase_item(why=FACTION_WHY), "REAL_ONE": real_ask}, {}, evs=[])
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
                  "CSN": phase_item(why=CSN_WHY), "ACT": phase_item(why=ACT_WHY), "REAL_ONE": real_ask}, {}, evs=[])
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
    return Q.needs_you(D.replay(evs, strict=True).items, {}, evs)


check("an-owner-block-on-his-word-is-a-wait: the Conductor's 'ASK HIS:' note after the block keeps it his",
      [x["item"] for x in vet_case("ASK HIS: only he can choose between his two kept styles")["lines"]] == ["VET"])
check("an-owner-block-on-his-word-is-a-wait: with no such note it waits",
      [x["item"] for x in vet_case(None)["phase"]] == ["VET"] and not vet_case(None)["lines"])


def answered_case(iid, block_reason=None, needs="owner", questions=None):
    evs = [ev_at("2026-11-05T06:00:00Z", "file", id=iid, title=iid, kind="task", needs=needs, **{"for": "BENCH"})]
    if block_reason:
        evs.append(ev_at("2026-11-27T18:15:00Z", "block", id=iid, kind="owner", reason=block_reason))
    evs.append(ev_at("2026-12-03T10:44:00Z", "note", id=iid, seat="OWNER", text="Returned whole job: it never started"))
    return Q.needs_you(D.replay(evs, strict=True).items, questions or {}, evs)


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
    return Q.needs_you(D.replay(evs, strict=True).items, {}, evs)


lh = lane_hold_case(False)
check("ours-never-holds-a-wait-of-his: an unvetted lane ask on an owner block on his hold is a wait, not ours",
      not lh["answered"] and not lh["lines"] and [x["item"] for x in lh["phase"]] == ["LANE_HOLD"])
check("ours-never-holds-a-wait-of-his: a vetted lane ask on such a block is not read as a wait",
      [x["item"] for x in lane_hold_case(True)["phase"]] == [])


print("RESULT %s (%d fail)" % ("GREEN" if not FAILS else "RED", len(FAILS)))
sys.exit(1 if FAILS else 0)
