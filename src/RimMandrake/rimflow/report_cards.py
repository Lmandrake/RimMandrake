#!/usr/bin/env python3
"""report_cards.py: a stage is a report card; one builder run goes on across the cards; the stops reach a live run.

Item RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT, ticket 1 of design/specs/2026-12-01-stages-are-report-cards/
design.md section 14; the promises are on boundary.md beside it (tests: selftest_report_cards.py). The owner, 12:16 AM
PST 2026-12-01: "Phases are report cards you can complete, not contracts to die and be reborn for every phase."

What this file holds (the real code; the tick calls it, the selftest drives it with planted facts and a fake clock):

  cards       the cards before his walk: Offline build, Blind challenge, In-game acceptance, Walk brief (the stage
              names and numbers stay). A card completes by a program: the tick's act `autocard`
              (maturation_autonomy) writes the completion into the stage record's `cards` field, with by "program" and
              the commit that the reading was made on, and moves the record on; no steward run confirms a reading that
              a program made. A card whose reading is not met, or could not be read, completes nothing (COULD NOT
              LOOK is never complete). A completion on commit A reads complete at commit B only when nothing between A
              and B touches what the card's exit reads (the paths of its checks in the test table); a line item that
              went red after the completion opens each card whose exit reads it. No stage record moves back for either.
  delta       checks_owed: a first version runs its applicable checks; a later reading carries the earlier evidence
              that nothing touched and runs what the change touches; a relation that cannot be read runs again.
  stop orders his hold, a `pipe off` and a passed spend line reach a live run as one stop order (the control store's
              stop orders, which each run's own hook delivers at its next turn: control.order_runs, at_easy_spot). A
              run that only its item id places on the mod (no RM_CONTROL_MOD) gets none of them. A
              run that recorded two more acts after its order and is still live is cut from outside; the cut voids only
              the act in flight.
  kill split  after a system kill (or the cut) only the tokens after the run's last recorded act go back to the stage
              ceiling; the tokens of completed acts stay counted. A split that cannot be read credits nothing and says
              UNMEASURED. The rows that the run recorded stand; the attempt in flight is void and spends no trial.
  progress    the tick reads a live run each hour: the same open set of line items and no recorded act in the hour is
              one NEEDS CONDUCTOR line, never a stop. A segment (a new session of a live unit: a reload) that ends with
              the open set it started with gets the stop order and one NEEDS CONDUCTOR line, by the test that judges an
              ended run today (maturation_dispatch.progressed).

    python3 src/RimMandrake/rimflow/report_cards.py show <Mod>     each card before his walk: complete, open or
                                                                   COULD NOT LOOK, with why (read-only)
"""
import bisect
import fcntl
import hashlib
import json
import math
import os
import re
import subprocess
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import probe_result as PR   # noqa: E402  could_not_look stays distinct from empty/None
import time_budget          # noqa: E402  fleet hang-guard timeout (time_budget.CALL_S)


def _is_blind(x):
    return isinstance(x, PR.Answer) and not x.ok

UNM = "UNMEASURED"
_UNSET = object()
COMPLETE, OPEN, CNL = "complete", "open", "COULD NOT LOOK"
PROGRAM = "program"
CARDS_KEY = "cards"         # the stage record's field: {card: completion}
CARDS = ("offline_build", "blind_challenge", "in_game", "pre_human")      # every card before his walk, in order
STAGE_ORDER = ("intake", "designer", "preflight") + CARDS + ("his_walk", "passed")
_STAGE_RANK = {s: i for i, s in enumerate(STAGE_ORDER)}
CARD_NAME = {"offline_build": "Offline build", "blind_challenge": "Blind challenge",
             "in_game": "In-game acceptance", "pre_human": "Walk brief"}
NEXT = {"offline_build": "blind_challenge", "blind_challenge": "in_game", "in_game": "pre_human",
        "pre_human": "his_walk"}
# the decision of maturation_dispatch.decide that is a program's reading of the card's exit, met
MET_DECISION = {"offline_build": "ready", "blind_challenge": "exit_met", "in_game": "exit_met"}
# which checks of the test table each card's exit reads, by the table's stage field ("2" preflight and offline, "4-5"
# the blind challenge, "6" in-game, "8" his walk); a card reads the files its checks read (`reads`) and the check files
CARD_TEST_STAGES = {"offline_build": ("2", "4-5"), "blind_challenge": ("4-5",), "in_game": ("6",), "pre_human": ()}
CARD_TEST_KINDS = {"offline_build": ("offline",)}       # the offline build reads its offline checks only
CARD_DIRS = {"blind_challenge": "version/blind_challenge", "in_game": "version/in_game",
             "pre_human": "version/walk_brief"}

# LIMITS (boundary.md): each names its danger and evidence there
HOUR_S = 3600           # one hour with the same open line items and no recorded act: a line, never a stop
ACTS_BEFORE_CUT = 2     # two acts after a stop order, then the cut
STOP_MODE = "at_easy_spot"      # finish the act in hand, write where you are, end (control.STOP_TEXT)
# ledger events that are bookkeeping, not an act of the run (a claim, a lease)
BOOKKEEPING = {"claim", "renew", "release", "lease", "start", "reserve", "unclaim", "lease.renew"}
RELOAD_PHRASE = "state saved, restart me"
# budget: danger=a wait for a look or a free game outlives the 1-hour prompt cache; ends no work: returns 'still waiting'
# budget: so the run wakes warm and waits again
WAIT_WAKE_MAX_S = 3000  # 50 minutes, under the 1-hour prompt cache (warm up to 57 min measured)
GAME_WORK_CARDS = ("in_game",)   # cards whose work needs a live game; marking another card while holding a game releases it
LAUNCH_KINDS = ("builder", "look", "judge_fix", "neutral_fixer", "preparation", "reload")


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


# ------------------------------------------------------------------ the delta (pure)
def checks_owed(first, applicable, earlier=None, touched=None):
    """-> {"run": [ids], "carried": [ids], "why": {id: why}}. A first version runs every applicable check. A later
    reading carries a check whose earlier evidence passed and that nothing touched (touched(id, evidence) is False);
    a check that the change touches (True), whose relation cannot be read (None) or that has no earlier pass, runs."""
    out = {"run": [], "carried": [], "why": {}}
    for c in applicable or []:
        if first:
            out["run"].append(c)
            out["why"][c] = "a first version runs its applicable checks"
            continue
        e = (earlier or {}).get(c)
        if not isinstance(e, dict) or e.get("result") != "pass":
            out["run"].append(c)
            out["why"][c] = "no earlier pass to carry"
            continue
        t = touched(c, e) if touched else None
        if t is False:
            out["carried"].append(c)
            out["why"][c] = "its earlier pass is carried: nothing that it reads changed"
        elif t is None:
            out["run"].append(c)
            out["why"][c] = "the relation of the change to it cannot be read, so it runs again"
        else:
            out["run"].append(c)
            out["why"][c] = "the change touches what it reads"
    return out


# ------------------------------------------------------------------ the cards (pure)
def card_tests(tt, card):
    """-> {test id: test} of the table that the card's exit reads."""
    tests = (tt or {}).get("tests") or {}
    if isinstance(tests, list):
        tests = {t.get("id"): t for t in tests if isinstance(t, dict) and t.get("id")}
    stages, kinds = CARD_TEST_STAGES.get(card, ()), CARD_TEST_KINDS.get(card)
    return {i: t for i, t in tests.items() if isinstance(t, dict) and str(t.get("stage")) in stages
            and (not kinds or t.get("kind") in kinds)}


def exit_reads(tt, card, mod=None):
    """-> the sorted repo paths that the card's exit reads: each of its checks' `reads` and check file, and the card's
    own record folder. The test table itself is read by every card."""
    out = set()
    for t in card_tests(tt, card).values():
        for p in (t.get("reads") or []):
            if isinstance(p, str) and p:
                out.add(p)
        if isinstance(t.get("file"), str) and t["file"]:
            out.add(t["file"])
    if mod:
        out.add("design/concepts/%s/version/test_table.json" % mod)
        if CARD_DIRS.get(card):
            out.add("design/concepts/%s/%s" % (mod, CARD_DIRS[card]))
    return sorted(out)


def cards_reading(tt, red_tests):
    """-> {card: [red test ids that its exit reads]}: a line item that is red opens each card that reads it."""
    out = {}
    for card in CARDS:
        ids = set(card_tests(tt, card))
        hit = sorted(t for t in red_tests or () if t in ids)
        if hit:
            out[card] = hit
    return out


def completion(card, commit, why, now, version):
    """-> the completion that a program writes for a card: by program, with the commit the reading was made on."""
    return {"card": card, "by": PROGRAM, "commit": commit, "at": iso(now), "why": str(why or ""),
            "version": version}


def complete_card(rec, card, reading, commit, now):
    """A program completes a card -> (state, completion or None). reading: {"met": True | False | None, "why": ...}.
    Only a reading that a program made and that reads met, on a named commit, completes: a reading not met, one that
    could not be made, or anything a run or a steward says beside it completes nothing. Writes rec[CARDS_KEY][card]
    on a completion and nothing otherwise."""
    met = (reading or {}).get("met")
    if met is None:
        return CNL, None
    if met is not True:
        return OPEN, None
    if not (isinstance(commit, str) and re.match(r"^[0-9a-f]{7,40}$", commit)):
        return CNL, None
    c = completion(card, commit, (reading or {}).get("why"), now, (rec or {}).get("version"))
    rec.setdefault(CARDS_KEY, {})[card] = c
    return COMPLETE, c


def completion_of(rec, card):
    """-> the card's completion: the program's (rec[CARDS_KEY]), else the last move out of the card's stage (a move made
    before cards carried a commit: legacy), else (when the record has no cards field yet and already stands at a later
    stage) a legacy completion, else None."""
    c = ((rec or {}).get(CARDS_KEY) or {}).get(card)
    if isinstance(c, dict):
        return c
    card_rank = _STAGE_RANK.get(card, -1)
    if card_rank >= 0:
        for mv in reversed((rec or {}).get("moves") or []):
            if isinstance(mv, dict) and mv.get("from") == card and _STAGE_RANK.get(mv.get("to"), -1) > card_rank:
                return {"card": card, "by": mv.get("by"), "commit": None, "at": mv.get("at"), "legacy": True,
                        "version": (rec or {}).get("version")}
    if isinstance(rec, dict) and CARDS_KEY not in rec and card in CARDS:
        order = CARDS + ("his_walk", "passed")
        stg = rec.get("stage")
        if stg in order and order.index(stg) > order.index(card):
            return {"card": card, "by": "legacy", "commit": None, "at": rec.get("since"), "legacy": True,
                    "version": rec.get("version")}
    return None


def card_state(rec, card, head=None, touched=None, red=()):
    """-> (COMPLETE | OPEN | CNL, why). "Complete" is read against the mod as it is now (head): a completion on commit A
    counts at B only when touched(A, B) is False (nothing between them touches what the exit reads; None: the relation
    cannot be read, COULD NOT LOOK). red: the line items of this card's exit that are red now, which open it."""
    c = completion_of(rec, card)
    if not c:
        return OPEN, "%s has no completion" % CARD_NAME.get(card, card)
    if str(c.get("version")) != str((rec or {}).get("version")):
        return OPEN, "its completion is of version %s, not %s" % (c.get("version"), (rec or {}).get("version"))
    if red:
        return OPEN, "line item(s) %s went red after its completion" % ", ".join(sorted(red)[:6])
    if c.get("legacy"):
        return COMPLETE, "moved on by %s at %s (before cards carried a commit)" % (c.get("by"), c.get("at"))
    a = c.get("commit")
    if not a:
        return CNL, "its completion names no commit"
    if _is_blind(head) or not head:
        why = head.cause if _is_blind(head) else "the commit of the mod now could not be read"
        return CNL, why
    if head == a:
        return COMPLETE, "completed by %s on %s" % (c.get("by"), a[:12])
    t = touched(a, head) if touched else None
    if _is_blind(t):
        return CNL, "whether a change since %s touches what its exit reads cannot be read (%s)" % (a[:12], t.cause)
    owed = checks_owed(False, [card], {card: {"result": "pass", "commit": a}}, lambda _c, _e: t)
    if owed["carried"]:
        return COMPLETE, "completed by %s on %s; nothing since touches what its exit reads" % (c.get("by"), a[:12])
    if t is None:
        return CNL, "whether a change since %s touches what its exit reads cannot be read" % a[:12]
    return OPEN, "completed on %s, and a change since touches what its exit reads" % a[:12]


def open_before(states, card):
    """-> [(card, state, why)] of the cards before `card` that do not read complete."""
    out = []
    for c in CARDS:
        if c == card:
            break
        st, why = states.get(c, (OPEN, "not read"))
        if st != COMPLETE:
            out.append((c, st, why))
    return out


def walk_brief_may_start(states):
    """-> (True, "") when every card before the walk brief reads complete, else (False, why)."""
    left = open_before(states, "pre_human")
    if not left:
        return True, ""
    return False, "the walk brief waits for: %s" % "; ".join("%s %s (%s)" % (CARD_NAME[c], s, w) for c, s, w in left)


# ------------------------------------------------------------------ the live card's gate (owner, 2026-12-03)
# "The build should completely finish. Then the offline tests should completely finish. Then live testing. ... I want
# dense overlapping minimal live test scenarios as a prerequisite before any live testing." The live card (In-game
# acceptance) opens only when the Offline build and Blind challenge cards read complete and the version's live plan is
# landed (live_plan.py). Page: design/specs/2026-12-03-live-plan-before-live-card/boundary.md.
GATE_OPEN, GATE_REFUSED = "OPEN", "REFUSED"


def live_card_gate(states, plan, mod="<Mod>", fast_add=False, check=None):
    """-> {"state": OPEN | REFUSED | CNL, "why": [...], "path": the path to pass}. states: read_states or
    states_with_rereads (its "_met" counts an open card whose exit reads met now as complete); plan: live_plan.read();
    fast_add: the check's test-table row has `fast_add` (its row does not wait for the cards); check: the check about to
    run, which must be in a scenario of the plan."""
    why, blind, path = [], [], []
    if not fast_add:
        met = (states or {}).get("_met") or {}
        for c, st, w in open_before(states or {}, "in_game"):
            if met.get(c):
                continue
            (blind if st == CNL else why).append("%s %s (%s)" % (CARD_NAME[c], st, w))
        if why:
            path.append("complete the build and every offline test first (the Offline build and Blind challenge cards: "
                        "`python3 src/RimMandrake/rimflow/report_cards.py show %s`)" % mod)
    pst = (plan or {}).get("state")
    if pst == "OK":
        if check and check not in ((plan or {}).get("runs") or {}):
            why.append("the check %s is in no scenario of the live plan" % check)
            path.append("add %s to the scenario of %s that stages its place, check and land the page" % (
                check, (plan or {}).get("page") or "the live plan"))
    elif pst == "REFUSED":
        why.append("the live plan: %s" % "; ".join((plan or {}).get("why") or ["refused"]))
        path.append((plan or {}).get("path") or "write and land the live plan")
    else:
        blind.append("the live plan: %s" % "; ".join((plan or {}).get("why") or ["not read"]))
    if why:
        return {"state": GATE_REFUSED, "why": why + blind, "path": "; then ".join(path)}
    if blind:
        return {"state": CNL, "why": blind, "path": "read again when the cause clears"}
    return {"state": GATE_OPEN, "why": ["the build and offline cards read complete and the live plan is landed"],
            "path": ""}


# ------------------------------------------------------------------ the mod-built reading (owner, 2026-12-03)
# "there was no deterministic check that a MOD EXISTS before it went into testing?!" The Offline build card completes,
# a blind or live look starts and the live card opens only when mod_built.py reads the mod BUILT. Page:
# design/specs/2026-12-03-mod-built-check/boundary.md.
def mod_built(root, mod, rec=_UNSET):
    """-> mod_built.read(root, mod) on the clone's HEAD; COULD NOT LOOK (never BUILT) when the reader itself fails."""
    try:
        import mod_built as MB
        import visit_fix_reads as VFR
        if rec is _UNSET:
            import maturation as M
            rec = M.load(root, mod)
        return VFR.defer_census(root, mod, MB.read(root, mod), rec or {})
    except Exception as e:      # noqa: BLE001  could not look is never built
        return {"state": "COULD NOT LOOK", "faults": [], "notes": [], "why": "%s: %s" % (type(e).__name__, e)}


# ------------------------------------------------------------------ the offline stage check (owner, 2026-12-13)
# "So long as the offline tests are fast, they should always be checked to save the expensive live testing time." No
# rehearsal and no visit takes a game while the mod's offline stage check (src/RimMandrake/Utils/stage_check.py: its
# scenes read against the def data, the bridge tools and the scene library) is red or did not run on the build of now:
# the Offline build card reads OPEN then, and the live gate refuses. Page: design/specs/2026-12-13-offline-stage-check/.
STAGE_GREEN = "GREEN"


def stage_check(root, mod):
    """-> stage_check.read(root, mod): {state GREEN | RED | STALE | NOT RUN | COULD NOT LOOK, why, path}."""
    try:
        sys.path.insert(0, os.path.join(root, "src", "RimMandrake", "Utils"))
        import stage_check as SC
        return SC.read(root, mod)
    except Exception as e:      # noqa: BLE001  could not look is never green
        return {"state": CNL, "why": "the offline stage check could not be read: %s: %s" % (type(e).__name__, e),
                "path": "python3 src/RimMandrake/Utils/stage_check.py run %s --write" % mod}


def stage_on_card(st, why, reading, mod):
    """-> (state, why) of the Offline build card with the offline stage check: a complete card reads OPEN while the check
    is RED, STALE or NOT RUN, and COULD NOT LOOK while it cannot be read."""
    s = (reading or {}).get("state")
    if s == STAGE_GREEN:
        return st, "%s; offline stage check GREEN" % why
    line = "offline stage check %s: %s; path to pass: %s" % (s, (reading or {}).get("why"), (reading or {}).get("path"))
    if st != COMPLETE:
        return st, "%s; %s" % (why, line)
    return (CNL if s == CNL else OPEN), "%s; %s" % (why, line)


def built_on_card(st, why, built, mod):
    """-> (state, why) of the Offline build card with the mod-built reading: its why names the reading; a complete
    card reads OPEN while the mod reads NOT BUILT and COULD NOT LOOK while the reading cannot be made."""
    import mod_built as MB
    line = MB.summary(built or {}, mod)
    s = (built or {}).get("state")
    if s == MB.BUILT:
        return st, "%s; %s" % (why, line)
    if s == MB.NOT_BUILT:
        return (OPEN if st == COMPLETE else st), "%s; %s; path to pass: %s" % (why, line, MB.path_to_pass(built, mod))
    return (CNL if st == COMPLETE else st), "%s; %s" % (why, line)


def fast_add_check(root, mod, check):
    """-> True when the check's test-table row carries `fast_add` (a fast add's live scene), else False."""
    if not check:
        return False
    import live_plan as LP
    tt, _err = LP._json(root, mod, LP.TABLE)
    row = ((tt or {}).get("tests") or {}).get(check) if isinstance(tt, dict) else None
    return bool(isinstance(row, dict) and row.get("fast_add"))


def rehearsal_read(root, mod, plan, check=None):
    """Current saved range and rehearsal; never infer completeness from a live verdict."""
    import range_live
    return range_live.read_gate(root, mod, plan, check=check)


def live_gate(root, mod, fast_add=None, check=None, fx_states=None, fx_plan=None, fx_built=None, fx_stage=None,
              makes_save=False):
    """The gate read on the clone now (impure; fx_* are a test's planted readers). fast_add None: read from the check's
    test-table row. A mod that does not read BUILT (mod_built.py) refuses the gate before the cards, except a fast
    add's row, which waits for neither. A mod under development with no standing save refuses a live scene read, which
    would build a fresh map; makes_save: the caller makes that save (range_live.py rehearse), so it is not refused for
    it (design/specs/2026-12-10-quiet-range/boundary.md, Standing saves)."""
    g = _live_gate(root, mod, fast_add, check, fx_states, fx_plan, fx_built, fx_stage)
    if makes_save or g["state"] == GATE_REFUSED:
        return g
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
        import range_saves
        refused = range_saves.gate(root, mod)
    except Exception as e:      # noqa: BLE001  could not look is never a standing save
        return {"state": CNL, "why": (g["why"] if g["state"] == CNL else []) + [
            "the standing saves could not be read: %s: %s" % (type(e).__name__, e)], "path": "read again when the cause clears"}
    if refused is None:
        return g
    return {"state": GATE_REFUSED, "why": [refused[0]] + (g["why"] if g["state"] == CNL else []),
            "path": "REPAIR: %s" % refused[1]}


def _live_gate(root, mod, fast_add=None, check=None, fx_states=None, fx_plan=None, fx_built=None, fx_stage=None):
    import live_plan as LP
    import mod_built as MB
    if fast_add is None:
        fast_add = fast_add_check(root, mod, check)
    states, built = None, None
    if not fast_add:
        rec = _UNSET
        if fx_built is None and fx_states is None:
            try:
                import maturation as M
                rec = M.load(root, mod)
            except Exception:       # noqa: BLE001  let mod_built / states_with_rereads report COULD NOT LOOK
                rec = _UNSET
        built = (fx_built or (lambda m: mod_built(root, m, rec=rec)))(mod)
        if fx_states is None and rec is None:
            states = {c: (CNL, "the stage record could not be read") for c in CARDS}
            states["_met"] = {}
        else:
            try:
                states = (fx_states or (lambda m: states_with_rereads(
                    root, m, rec=None if rec is _UNSET else rec, built=built,
                    cards=("offline_build", "blind_challenge"))))(mod)
            except Exception as e:      # noqa: BLE001  could not look is never complete
                states = {c: (CNL, "%s: %s" % (type(e).__name__, e)) for c in CARDS}
    try:
        plan = (fx_plan or (lambda m: LP.read(root, m)))(mod)
    except Exception as e:          # noqa: BLE001
        plan = {"state": CNL, "why": ["%s: %s" % (type(e).__name__, e)]}
    g = live_card_gate(states, plan, mod, fast_add, check)
    owed = (states or {}).get("offline_build", (None, ""))[1] if not fast_add else ""
    if g["state"] == GATE_REFUSED and "offline stage check " in str(owed) and "offline stage check GREEN" not in str(owed):
        # the stage check's own command first: it is the cheapest owed act and names every fault at once
        g = dict(g, path="; then ".join(x for x in ("python3 src/RimMandrake/Utils/stage_check.py run %s --write, then "
                                                     "repair each fault it lists" % mod, g["path"]) if x))
    if fast_add:
        # A fast add waits for no card, but its live scene takes a game too: the offline stage check holds it.
        sc = (fx_stage or (lambda m: stage_check(root, m)))(mod)
        if sc.get("state") != STAGE_GREEN:
            line = "offline stage check %s: %s" % (sc.get("state"), sc.get("why"))
            state = CNL if sc.get("state") == CNL and g["state"] != GATE_REFUSED else GATE_REFUSED
            g = {"state": state, "why": ([] if g["state"] == GATE_OPEN else g["why"]) + [line],
                 "path": "; then ".join(x for x in (sc.get("path"), g["path"]) if x)}
    if built is None or built.get("state") == MB.BUILT:
        return g
    line = MB.summary(built, mod)
    if built.get("state") == MB.NOT_BUILT:
        rest = [w for w in g["why"] if g["state"] != GATE_OPEN and not w.startswith(CARD_NAME["offline_build"] + " ")]
        return {"state": GATE_REFUSED, "why": [line] + rest,
                "path": "; then ".join(x for x in (MB.path_to_pass(built, mod), g["path"]) if x)}
    if g["state"] == GATE_REFUSED:
        return {"state": GATE_REFUSED, "why": g["why"] + [line], "path": g["path"]}
    return {"state": CNL, "why": [line] + ([w for w in g["why"]] if g["state"] == CNL else []),
            "path": "read again when the cause clears"}


def acceptance_gate(root, mod, **kwargs):
    """Acceptance needs authorized game work and the original saved proof for its check.

    live_gate grants permission to rehearse; requiring rehearsal there would
    require a game before authorizing one. Keep the saved-stage proof here and
    in range_live.visit, so a rehearsal cannot itself become acceptance.
    """
    gate = live_gate(root, mod, **kwargs)
    if gate["state"] != GATE_OPEN:
        return gate
    try:
        rehearsal = rehearsal_read(root, mod, None, check=kwargs.get("check"))
    except Exception as exc:
        rehearsal = {"state": CNL, "why": ["rehearsal unread: %s" % exc]}
    if rehearsal.get("state") == "OK":
        return gate
    return {"state": GATE_REFUSED if rehearsal.get("state") == "REFUSED" else CNL,
            "why": rehearsal.get("why") or ["rehearsal unread"],
            "path": rehearsal.get("path") or "read the range rehearsal again"}



# ------------------------------------------------------------------ stops, the cut, the kill (pure)
def builder_units(s):
    """-> the units of the mod's builder runs that the tick launched (its offline-build launches and holder runs): a run
    that goes on across the cards, beside which a judge or walk-brief reader that a card owes is started."""
    out = {x.get("unit") for x in (s or {}).get("launches") or [] if x.get("unit")
           and x.get("stage", "offline_build") == "offline_build"}
    out |= {r.get("unit") for r in (s or {}).get("ledger_runs") or [] if r.get("unit") and not r.get("ended")
            and r.get("stage") == "offline_build" and str(r.get("writer") or "").startswith("HOLDER.")}
    return out



def pipe_off(mod, stage, item=None):
    """The switch the live observer would stop on. Launchers may also supply their ticket's own switch scope. The rows
    are every gate's (control.blocking): on SteveDesktop Archmagi's copy and the local store's own item and unit stops,
    never the local store's stale holds (2026-12-13: its 2026-12-02 mirror of the LeaningScrub hold, lifted on Archmagi
    on 2026-12-09, parked a stopped visit driver's continuation; design/specs/2026-12-13-stage-six-pauses-records-decide)."""
    import control as C
    scopes = ["all", "mod:" + mod, "stage:" + str(stage)] if mod else []
    if item:
        scopes.append("item:" + item)
    if not scopes:
        return None
    try:
        c = C.read()
        try:
            switches = {(r["scope"], r["layer"]): r for r in C.blocking(c, scopes)}
        finally:
            c.close()
    except (C.Unreadable, sqlite3.Error) as e:
        return PR.could_not_look("control store unreadable: %s" % e)
    out = None
    for layer in ("owner", "control"):
        for scope in scopes:
            row = switches.get((scope, layer))
            if row:
                owner = layer == "owner"
                match = {"why": C.describe(row), "scope": "hold:" + scope.removeprefix("mod:") if owner else scope,
                       "owner": owner}
                if owner and C._extra(row).get("design_allowed"):     # his words allowing a design-only pass
                    match["design_allowed"] = C._extra(row)["design_allowed"]
                if out is None:
                    out = match
                else:
                    out["control"] = match
                break
    return out


def ticket_switch(item, mod=None, mods=None, check_item=False):
    """The wait line, using the recorded mod or the item ID as the live run placement does."""
    from item_identity import item_mod
    if not item:
        return None
    if not mod:
        if mods is None:
            try:
                with os.scandir(os.path.join(REPO, "design", "concepts")) as entries:
                    mods = [e.name for e in entries if e.is_dir() and not e.name.startswith("_")]
            except OSError:
                mods = ()
        mod = item_mod(item, mods)
    if not mod and not check_item:
        return None
    stage = None
    if mod:
        import maturation
        record = maturation.load(REPO, mod)
        stage = record.get("stage") if isinstance(record, dict) else None
    hold = pipe_off(mod, stage, item=item if check_item else None)
    if _is_blind(hold):     # could not look is a wait, never "no switch"; one fixed line, so one note per item
        return ("Launch waits: the switches could not be read (the control store, or on SteveDesktop Archmagi's copy); "
                "it starts when they can be read (`./pipe why %s` names the cause)." % (mod or item))
    if not hold:
        return None
    scope = hold["scope"]
    if hold["owner"]:
        from mod_owner_hold import LIFT
        lift = LIFT % scope.removeprefix("hold:")
    else:
        lift = './pipe on %s --why "..."' % scope
    return "Launch waits for %s. Lift with `%s`." % (" ".join(hold["why"].split()), lift)


def _write_switch_note(item, words):
    from doorbell import seat_name
    r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), "note", item, "--text", words,
                        "--seat", seat_name() or "BENCH", "--publish"], cwd=REPO, capture_output=True,
                       text=True, timeout=300, stdin=subprocess.DEVNULL)  # budget: class=rimflow
    return r.returncode in (0, 4), ((r.stdout or "") + (r.stderr or "")).strip()


def note_switch_wait(item, words, write=None):
    """Write one receipt per item and switch, shared by the launchers on this host."""
    from doorbell import state_dir
    key = hashlib.sha256((item + "\n" + words).encode()).hexdigest()
    directory = os.path.join(state_dir(), "switch_wait_notes")
    try:
        os.makedirs(directory, exist_ok=True)
        with open(os.path.join(directory, key), "a+", encoding="utf-8") as receipt:
            # A Dispatcher note may already hold ingest.lock. Leave the note due if another launcher is publishing it.
            fcntl.flock(receipt, fcntl.LOCK_EX | fcntl.LOCK_NB)
            receipt.seek(0)
            if receipt.read(1):
                return True, "already noted"
            ok, said = (write or _write_switch_note)(item, words)
            if ok:
                receipt.write("1\n")
            return ok, said
    except (OSError, subprocess.SubprocessError) as e:
        return False, "%s: %s" % (type(e).__name__, e)


DESIGN_HINT = (" (his hold allows a design pass: a run that writes design text only is launched with --env "
               "RM_CONTROL_WORK=design or --read-only, and this stop leaves it alone)")


def design_pass(h):
    """-> his words allowing a design-only pass on a hold row or an owner pipe_off reading, or None."""
    d = h.get("design_allowed") if isinstance(h, dict) else None
    return d if isinstance(d, dict) and isinstance(d.get("said"), str) and d["said"].strip() else None


def stop_causes(mod, holds, pipe_off, ceiling):
    """-> [(kind, why)]: the real stops that name the mod now: his hold, a `pipe off`, a passed spend line.
    An unreadable hold, pipe_off or ceiling (COULD NOT LOOK) never writes a stop order."""
    out = []
    h = (holds or {}).get(mod)
    if h and not (isinstance(h, dict) and (h.get("unreadable") or h.get("control"))):
        out.append(("hold", "his hold on %s%s" % (mod, (": " + str(h.get("said") or h.get("why") or ""))
                                                   if isinstance(h, dict) and (h.get("said") or h.get("why")) else "")))
    if not _is_blind(pipe_off) and pipe_off:
        out.append(("pipe_off", "pipe off: %s" % pipe_off))
    if not _is_blind(ceiling) and ceiling:
        out.append(("ceiling", "the spend line is passed: %s" % ceiling))
    return out


def acts_after(acts, t):
    return sum(1 for a in acts or () if isinstance(a, (int, float)) and a > t)


def cut_due(order, acts, live):
    """-> True when the run took no order: it is still live and recorded ACTS_BEFORE_CUT acts after its stop order."""
    return bool(live and order and not order.get("cut") and acts_after(acts, order.get("at", 0)) >= ACTS_BEFORE_CUT)


def kill_split(usage, acts, killed_at=None):
    """A system kill gives back only the attempt in flight -> {"kept", "in_flight", "last_act", "why"} in weighted
    tokens, or {"unmeasured": why}. usage: [(epoch, weighted tokens)] per request of the run; acts: the epochs of its
    recorded acts (must be a list/tuple; None or could_not_look is UNMEASURED so an unreadable shard never credits
    completed work back). The tokens up to its last recorded act (before the kill) were spent on completed acts and
    stay counted; the rest was the act in flight. A run with no recorded act ([]) was one act, all in flight."""
    if _is_blind(usage):
        return {"unmeasured": usage.cause}
    if not isinstance(usage, list) or not usage:
        return {"unmeasured": "no request of the run could be read"}
    if _is_blind(acts):
        return {"unmeasured": "acts could not be read: %s" % acts.cause}
    if not isinstance(acts, (list, tuple)):
        return {"unmeasured": "acts of the run could not be read"}
    ok = [(t, n) for t, n in usage if isinstance(t, (int, float)) and isinstance(n, (int, float)) and n >= 0]
    if len(ok) != len(usage):
        return {"unmeasured": "a request of the run has no time or no whole spend"}
    done = [a for a in acts if isinstance(a, (int, float)) and (killed_at is None or a <= killed_at)]
    last = max(done) if done else None
    kept = sum(n for t, n in ok if last is not None and t <= last)
    fly = sum(n for t, n in ok if last is None or t > last)
    return {"kept": int(round(kept)), "in_flight": int(round(fly)), "last_act": last,
            "why": ("no act was recorded: the whole run was the act in flight" if last is None else
                    "the tokens after its last recorded act (%s) were the act in flight" % iso(last))}


def killed_run_account(rows, acts, usage, killed_at=None):
    """-> what still counts after a kill: {"stand": the rows recorded with a build identity, "void_attempt": the
    attempt in flight (no trial), "split": kill_split}. A row with no build identity cannot be matched to a build and
    does not stand; it counts as no trial either."""
    sp = kill_split(usage, acts, killed_at)
    last = sp.get("last_act")
    stand = [r for r in rows or [] if isinstance(r, dict) and r.get("build")]
    return {"stand": stand, "void_attempt": {"after": last, "why": "the attempt in flight at the kill spends no trial"},
            "no_identity": [r for r in rows or [] if isinstance(r, dict) and not r.get("build")], "split": sp}


def counted_after_kill(tokens, split):
    """-> the tokens of a killed run that stay on its stage: the kept part of a read split (never more than the run's
    tokens), else all of them (a split read UNMEASURED gives nothing back)."""
    if isinstance(split, dict) and isinstance(split.get("kept"), int):
        return min(tokens, split["kept"]) if isinstance(tokens, (int, float)) else split["kept"]
    return tokens


def read_kill_splits(st, facts, fx):
    """Before decide: each system-killed run not yet split gets its split (kill_split) in its mod's state, so the stage
    ceiling of this tick already counts its completed acts. fx: killed(mod, f, s) -> units; usage(unit); acts(unit).
    -> the units split now."""
    out = []
    for mod, f in sorted((facts or {}).items()):
        if not isinstance(f, dict):
            continue
        s = st.setdefault("mods", {}).setdefault(mod, {})
        killed_units = fx["killed"](mod, f, s)
        for u in (killed_units if killed_units else ()):
            if u in (s.get("kill_split") or {}):
                continue
            u_acts = fx["acts"](u)
            s.setdefault("kill_split", {})[u] = kill_split(fx["usage"](u), u_acts, None)
            out.append(u)
    return out


# ------------------------------------------------------------------ progress of a live run (pure)
def open_set(row):
    """-> the open line items of a mod's row: its refused bars when read, else its stage and exit word."""
    ids = row.get("refused_ids")
    if isinstance(ids, list):
        return sorted(str(i) for i in ids)
    return ["%s:%s:%s" % (row.get("stage"), row.get("decision"), row.get("exit") or row.get("owed") or "-")]


def hour_reading(w, open_now, acts, now):
    """-> (line or None, the new watch). w: {"at", "open"}. Each HOUR_S: the same open set and no act recorded in the
    hour is one NEEDS CONDUCTOR line; an act in the hour, or a changed set, is none. Never a stop."""
    if not w:
        return None, {"at": now, "open": list(open_now)}
    if now - w.get("at", now) < HOUR_S:
        return None, w
    same = sorted(w.get("open") or []) == sorted(open_now)
    acted = acts_after(acts, w["at"]) > 0
    line = None
    if same and not acted:
        line = ("a live run has had the same open line items (%s) for an hour and recorded no act in it; it is not "
                "ended" % (", ".join(open_now[:6]) or "none"))
    return line, {"at": now, "open": list(open_now)}


def _fallback_parts(items):
    """-> (stage, decision, exit_word) if `items` is open_set()'s synthetic '<stage>:<decision>:<exit>' fallback,
    else None."""
    if isinstance(items, (list, tuple)) and len(items) == 1 and isinstance(items[0], str):
        parts = items[0].split(":", 2)
        if len(parts) == 3 and (parts[0] in _STAGE_RANK or parts[0] in (UNM, "None", "")):
            return parts[0], parts[1], parts[2]
    return None


def _seg_stage(stage, items, fb):
    """-> stage word for a segment reading: explicit `stage` if known, else the fallback's stage, else 'offline_build'
    for an older watch record whose `seg_open` is a bar-refusal list without `seg_stage`."""
    if stage in _STAGE_RANK:
        return stage
    if fb is not None:
        return fb[0]
    if stage is None and isinstance(items, (list, tuple)):
        return "offline_build"
    return stage


def segment_reading(seg, open_now, progressed):
    """A segment ended (a reload, or the end and restart of the run) -> (stop?, why).
    seg: {"open": the open set when it started, "fp": the bars' fingerprints then, "fp_now": now,
          "stage": stage when it started, "stage_now": stage now, "at": segment start epoch, "acts": run acts}.
    progressed(w, ids, fp) is maturation_dispatch.progressed, which compares offline_build refused-bar lists only;
    open_set()'s synthetic '<stage>:<decision>:<exit>' fallback is never passed to progressed() as bar ids
    (RIMMANDRAKE_PROBE_WRECKEDMACHINES_BUILDER_STOPPED_AS_NO_PROGRESS: ct_000710 stopped WreckedMachines' builder as a
    bar rename after segment 1 finished Offline build and moved into Blind challenge)."""
    before = list(seg.get("open") or [])
    now_open = list(open_now or [])
    fb0, fb1 = _fallback_parts(before), _fallback_parts(now_open)
    st0, st1 = _seg_stage(seg.get("stage"), before, fb0), _seg_stage(seg.get("stage_now"), now_open, fb1)
    if st0 not in _STAGE_RANK or st1 not in _STAGE_RANK:
        return False, "stage unreadable (%s -> %s): no segment stop on a blind reading" % (st0, st1)
    if st0 != st1:
        verb = "advanced" if _STAGE_RANK[st1] > _STAGE_RANK[st0] else "changed"
        return False, "stage %s: %s -> %s" % (verb, st0, st1)
    if st1 == "offline_build" and fb0 is None and fb1 is None:
        w = {"refused": len(before), "ids": before, "fp": seg.get("fp")}
        ok, why = progressed(w, now_open, seg.get("fp_now"))
        return (not ok), why
    if st1 == "offline_build":
        return False, "offline_build refused bars unreadable at reload: no segment stop on a blind reading"
    if fb0 is not None and fb1 is not None and fb0[2] != fb1[2]:
        return False, "exit changed in %s: %s -> %s" % (st1, fb0[2], fb1[2])
    seg_at, acts = seg.get("at"), seg.get("acts")
    if seg_at is None or not isinstance(acts, (list, tuple)):
        return False, "segment start or acts unmeasured in %s: no segment stop on a blind reading" % st1
    n = acts_after(acts, seg_at)
    if n > 0:
        return False, "recorded %d act(s) in %s" % (n, st1)
    exit_word = fb1[2] if fb1 is not None else (", ".join(now_open[:6]) or "none")
    return True, "no act recorded and exit unchanged (%s) in %s" % (exit_word, st1)


# ------------------------------------------------------------------ the tick's observer (impure through fx)
def observe(cfg, st, facts, rows, holds, now, rd, fx):
    """The tick's pass over live runs -> the lines it wrote. fx (all required; the tick passes the real ones, a test
    its fakes): order(units, why) -> act id; kill(unit) -> said; acts(unit) -> [epochs] or None; session(unit) -> id or
    None; pipe_off(mod, stage) -> why or None; ceiling(mod) -> why or None; usage(unit) -> [(epoch, tokens)] or None;
    progressed: maturation_dispatch.progressed."""
    cs = st.setdefault("cards", {})
    orders, watch = cs.setdefault("orders", {}), cs.setdefault("watch", {})
    lines = []
    by_mod = {r["mod"]: r for r in rows or [] if isinstance(r, dict) and r.get("mod")}
    seen = set()
    for mod, f in sorted((facts or {}).items()):
        if not isinstance(f, dict) or not isinstance(f.get("live_units"), list):
            continue
        s = st.setdefault("mods", {}).setdefault(mod, {})
        units = [u for u in f["live_units"] if u not in set(f.get("lane_units") or ())]
        row = by_mod.get(mod) or {"mod": mod, "stage": f.get("stage"), "refused_ids": None}
        pipe = fx["pipe_off"](mod, f.get("stage")) if units else None
        scope = pipe.get("scope") if isinstance(pipe, dict) else "mod:%s" % mod
        owner = isinstance(pipe, dict) and pipe.get("owner")
        control = pipe.get("control") if owner else None
        if control:
            scope = control["scope"]
        pipe_why = (control["why"] if control else None) if owner else (
            pipe.get("why") if isinstance(pipe, dict) else pipe)
        causes = stop_causes(mod, {} if owner else holds, pipe_why,
                             fx["ceiling"](mod) if units else None)
        if owner:
            causes.insert(0, ("hold", pipe["why"]))
        # a run that only its item id places on the mod (no RM_CONTROL_MOD at launch) does not work the mod: a pipe
        # off, a passed spend line, a segment or his hold never stops it (EXEMPT_REPAIR_RUNS_FROM_PIPE_OFF_STOP_DEADLOCK;
        # RIMMANDRAKE_FIX_HOLD_STOPS_RUN_FOR_MOD_WORD_IN_ITEM_ID: Cauldron hold acts ct_000724/726)
        by_id = set(f.get("id_units") or ())
        # his hold that allows a design pass stops only a run that builds, tests, deploys or uses a game: a run whose
        # launch declared text only (text_units) is left alone, and a stop to an undeclared run names the declaration
        # (RIMMANDRAKE_FIX_REPORT_CARD_STOP_IGNORES_DESIGN_PASS_ON_HELD_MOD: Graffiti, acts ct_000625 and ct_000628)
        design = design_pass((holds or {}).get(mod)) or (design_pass(pipe) if owner else None)
        text = set(f.get("text_units") or ()) if design else set()
        for u in units:
            seen.add(u)
            u_causes = [] if u in by_id else causes
            if u in text:
                u_causes = [c for c in u_causes if c[0] != "hold"]
            elif design:
                u_causes = [(k, w + (DESIGN_HINT if k == "hold" else "")) for k, w in u_causes]
            o = orders.get(u)
            active = fx["order_active"](o.get("act"), u) if o and "order_active" in fx else bool(o)
            if o and active is False and not o.get("cut"):
                orders.pop(u, None)
                (s.get("stop_ordered") or {}).pop(u, None)
                o = None
            if u_causes and not o:
                why = "; ".join(w for _k, w in u_causes)
                kinds = [k for k, _w in u_causes]
                # Isolate stop-order scope: pipe_off uses mod:<Mod>, hold/ceiling use hold:<Mod>/ceiling:<Mod>
                # so `pipe on <Mod>` lifts a mod pipe_off without `pipe on all` clearing holds or spend stops.
                order_scope = (pipe["scope"] if owner and "hold" in kinds
                               else "hold:%s" % mod if "hold" in kinds
                               else "ceiling:%s" % mod if "ceiling" in kinds
                               else scope)
                try:
                    act = fx["order"]([u], "report card stop: %s" % why, scope=order_scope)
                except TypeError:
                    act = fx["order"]([u], "report card stop: %s" % why)
                orders[u] = o = {"at": now, "mod": mod, "act": act, "why": why, "kinds": kinds, "scope": order_scope}
                active = True
                s.setdefault("stop_ordered", {})[u] = now
                lines.append("%s: a stop order was written for the live run %s: %s" % (mod, u, why))
                if "ceiling" in o["kinds"]:
                    lines.append("NEEDS CONDUCTOR %s: the spend line of its card is passed while %s is live: %s; "
                                 "the run has its stop order" % (mod, u, why))
            op = open_set(row)
            w = watch.get(u) or {}
            sid = fx["session"](u)
            new_segment = bool(w.get("session") and sid and sid != w["session"] and not o and u not in by_id)
            hw = w.get("hour")
            hour_due = bool(not o and hw and now - hw.get("at", now) >= HOUR_S
                            and sorted(hw.get("open") or []) == sorted(op))
            needs_acts = bool(o and active is True and not o.get("cut")) or new_segment or hour_due
            acts = fx["acts"](u) if needs_acts else []
            acts_ok = isinstance(acts, (list, tuple))
            if o and active is True and acts_ok and cut_due(o, acts, True):
                said = fx["kill"](u)
                o["cut"] = now
                sp = kill_split(fx["usage"](u), acts, now)
                s.setdefault("kill_split", {})[u] = sp
                s.setdefault("cut", {})[u] = {"at": now, "why": "took no stop order: %d acts after it" % acts_after(
                    acts, o["at"]), "said": said}
                lines.append("%s: the live run %s took no stop order (%d acts after it): cut from outside (%s); only "
                             "the act in flight is void" % (mod, u, acts_after(acts, o["at"]), said))
            if not acts_ok:
                continue        # could not look: no hour or segment reading is made on a blind read
            if new_segment:
                stop, why = segment_reading({"open": w.get("seg_open") or [], "fp": w.get("seg_fp"),
                                             "fp_now": row.get("bar_fp"), "stage": w.get("seg_stage"),
                                             "stage_now": row.get("stage"), "at": w.get("seg_at"),
                                             "acts": acts}, op, fx["progressed"])
                if stop:
                    seg_scope = "segment:%s" % mod
                    try:
                        act = fx["order"]([u], "report card stop: a segment ended with its open line items unchanged (%s)"
                                          % why, scope=seg_scope)
                    except TypeError:
                        act = fx["order"]([u], "report card stop: a segment ended with its open line items unchanged (%s)"
                                          % why)
                    orders[u] = o = {"at": now, "mod": mod, "act": act, "why": why, "kinds": ["segment"],
                                     "scope": seg_scope}
                    s.setdefault("stop_ordered", {})[u] = now
                    lines.append("NEEDS CONDUCTOR %s: a segment of %s ended with the open line items it started with "
                                 "(%s): it has its stop order" % (mod, u, why))
                w["seg_open"], w["seg_fp"] = list(op), row.get("bar_fp")
                w["seg_stage"], w["seg_at"] = row.get("stage"), now
            if not w.get("session"):
                w["seg_open"], w["seg_fp"] = list(op), row.get("bar_fp")
                w["seg_stage"], w["seg_at"] = row.get("stage"), now
            w["session"] = sid or w.get("session")
            line, hw = hour_reading(w.get("hour"), op, acts, now)
            w["hour"] = hw
            watch[u] = w
            if line and not o:
                lines.append("NEEDS CONDUCTOR %s: %s (%s)" % (mod, line, u))
    for u in list(orders):
        if u not in seen and now - orders[u].get("at", now) > 7 * 86400:
            orders.pop(u)
    for u in list(watch):
        if u not in seen:
            watch.pop(u)
    if rd is not None and lines:
        rd.setdefault("cards", []).extend(lines)
        rd.setdefault("needs_conductor", []).extend(x[len("NEEDS CONDUCTOR "):] for x in lines
                                                    if x.startswith("NEEDS CONDUCTOR "))
    return lines


# ------------------------------------------------------------------ readers of the live system (impure)
def git_head(root):
    try:
        p = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True,
                           timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as e:
        return PR.could_not_look("git rev-parse HEAD failed: %s" % e)
    if p.returncode != 0 or not p.stdout.strip():
        return PR.could_not_look("git rev-parse HEAD exited %s" % p.returncode)
    return p.stdout.strip()


def published_head(root):
    """-> the commit a card is stamped on: the newest commit that HEAD shares with origin/main (HEAD itself when it is
    published), or HEAD in a clone with no origin/main. A clone's local commit (the tick's ledger lines, before ./publish
    replays them under new shas) is in no other clone: a card stamped on it read COULD NOT LOOK everywhere else
    (WreckedMachines' Offline build card on 8ebba02ec09b, 2026-12-12). probe_result.could_not_look when git fails."""
    head = git_head(root)
    if not isinstance(head, str):
        return head
    try:
        has = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/main"],
                             capture_output=True, text=True, timeout=time_budget.CALL_S)
        if has.returncode != 0:
            return head
        p = subprocess.run(["git", "-C", root, "merge-base", "HEAD", "refs/remotes/origin/main"],
                           capture_output=True, text=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as e:
        return PR.could_not_look("git merge-base HEAD origin/main failed: %s" % e)
    if p.returncode != 0 or not p.stdout.strip():
        return PR.could_not_look("git merge-base HEAD origin/main exited %s" % p.returncode)
    return p.stdout.strip()


def _has_git_pathspec_magic(path):
    return path.startswith(":") or any(ch in path for ch in "*?[")


def _pathspec_touched(changed, versioned):
    for raw in versioned:
        vp = raw.replace("\\", "/").rstrip("/")
        if vp == ".":
            if changed:
                return True
            continue
        prefix = vp + "/"
        for ch in changed:
            if ch == vp or ch.startswith(prefix):
                return True
    return False


def git_touched(root, paths, diff_cache=None):
    """Read the real repo delta; outside/unversioned inputs conservatively rerun.

    Validate Git refs even if all inputs are external or the readset is empty.
    An external SDK source has no versioned bytes to carry from an older card.
    """
    import ntpath

    root = os.path.realpath(root)
    paths = tuple(paths or ())

    def touched(a, b):
        versioned, external = [], False
        for raw in paths:
            if (not isinstance(raw, str) or not raw or "\0" in raw
                    or (ntpath.isabs(raw) and not os.path.isabs(raw))):
                external = True
                continue
            absolute = os.path.abspath(os.path.join(root, raw))
            resolved = os.path.realpath(absolute)
            try:
                inside = os.path.commonpath((root, resolved)) == root
            except ValueError:  # distinct native Windows drives have no common path
                inside = False
            if not inside or resolved != absolute:
                # Git versions a link's text, not the input its reader follows.
                external = True
                continue
            versioned.append(os.path.relpath(absolute, root))
        use_cache = diff_cache is not None and not any(_has_git_pathspec_magic(vp) for vp in versioned)
        if use_cache:
            key = (a, b)
            if key not in diff_cache:
                try:
                    p = subprocess.run(["git", "-C", root, "diff", "--name-only", "--no-renames", "-z", a, b],
                                       capture_output=True, text=True, timeout=time_budget.CALL_S)
                except (OSError, subprocess.SubprocessError, ValueError) as e:
                    diff_cache[key] = PR.could_not_look("git diff failed: %s" % e)
                else:
                    if p.returncode != 0:
                        diff_cache[key] = PR.could_not_look("git diff exited %s" % p.returncode)
                    else:
                        diff_cache[key] = [x for x in p.stdout.split("\0") if x]
            cached = diff_cache[key]
            if _is_blind(cached):
                return cached
            if external:
                return True
            if not versioned:
                return False
            if _pathspec_touched(cached, versioned):
                return True
        else:
            try:
                p = subprocess.run(["git", "-C", root, "diff", "--name-only", a, b, "--"] + versioned,
                                   capture_output=True, text=True, timeout=time_budget.CALL_S)
            except (OSError, subprocess.SubprocessError, ValueError) as e:
                return PR.could_not_look("git diff failed: %s" % e)
            if p.returncode != 0:
                return PR.could_not_look("git diff exited %s" % p.returncode)
            if external:
                return True
            if not versioned:
                return False       # diff without pathspecs validated refs; it read no declared input
            if p.stdout.strip():
                return True
        try:
            unversioned = subprocess.run(
                ["git", "-C", root, "status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching", "--"]
                + versioned, capture_output=True, text=True, timeout=time_budget.CALL_S)
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            return PR.could_not_look("git status of declared reads failed: %s" % e)
        if unversioned.returncode != 0:
            return PR.could_not_look("git status of declared reads exited %s" % unversioned.returncode)
        return any(line.startswith(("??", "!!")) and not _bytecode_cache(line[3:])
                   for line in unversioned.stdout.splitlines())
    return touched


def _bytecode_cache(path):
    """True for a Python bytecode cache (`__pycache__/` and what it holds, a `.pyc` file): the interpreter writes it
    beside any script that a test imports, and no card's exit reads it. Counted as an unversioned input it opened a
    completed card on every later commit (2026-12-12: 216 completion commits in 3 hours on two mods)."""
    p = path.strip().strip('"').rstrip("/")
    return "__pycache__" in p.split("/") or p.endswith(".pyc")


def read_states(root, mod, rec=None, tt=None, red=None, built=None, stage=None):
    """-> {card: (state, why)} for every card before his walk, read against the clone's HEAD. built: the mod-built
    reading (mod_built.read; None: read here), which the Offline build card names and which opens it when not BUILT."""
    import maturation as M
    rec = rec if rec is not None else M.load(root, mod)
    if rec is None:
        return {c: (CNL, "the stage record could not be read") for c in CARDS}
    tt_err = None
    if tt is None:
        tt, tt_err = M.read_json(root, mod, "version/test_table.json")
    head = git_head(root)
    reds = cards_reading(tt, red or ())
    diff_cache = {}
    out = {}
    for c in CARDS:
        if tt is None and tt_err:
            comp = completion_of(rec, c)
            if comp and not comp.get("legacy") and comp.get("commit") and head and not _is_blind(head) and head != comp["commit"]:
                out[c] = (CNL, "test_table.json unreadable (%s): cannot check delta since %s" % (tt_err, comp["commit"][:12]))
                continue
        out[c] = card_state(rec, c, head, git_touched(root, exit_reads(tt, c, mod), diff_cache=diff_cache), reds.get(c, ()))
        if out[c][0] != COMPLETE and tt is not None and isinstance(head, str) and head:
            import conductor_assert as CA       # the Conductor asserted the card's exit (the user, 2026-12-10)
            try:
                a = CA.standing(root, mod, c, head, tt=tt)
            except Exception:   # noqa: BLE001  an assertion that cannot be read stands for nothing
                a = None
            if a:
                out[c] = (COMPLETE, "%s; the reading it overrules: %s" % (CA.words(a), out[c][1]))
    st, why = out["offline_build"]
    out["offline_build"] = built_on_card(st, why, built if built is not None else mod_built(root, mod, rec=rec), mod)
    out["offline_build"] = stage_on_card(*out["offline_build"], stage if stage is not None else stage_check(root, mod), mod)
    return out


def reread_met(root, mod, card, rec=None, built=None):
    """-> {"met": True | False | None, "why"}: the card's exit read again on the mod as it is now, by the same program
    readers that the tick uses at the card's own stage (the certificate for the offline build, the cycle's and the
    visit's exit readers). None: it could not be read (COULD NOT LOOK), never met. The offline build's exit also needs
    the mod-built reading BUILT (built: that reading; None: read here)."""
    import maturation as M
    try:
        if card == "offline_build":
            import mod_built as MB
            b = built if built is not None else mod_built(root, mod)
            if b.get("state") != MB.BUILT:
                return {"met": False if b.get("state") == MB.NOT_BUILT else None,
                        "why": "%s%s" % (MB.summary(b, mod), "; path to pass: %s" % MB.path_to_pass(b, mod)
                                         if b.get("state") == MB.NOT_BUILT else "")}
            # checks alone are no Stage 3 exit: the mod must load in a game (RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME)
            gb = M.game_build(root, mod)
            if gb["state"] != "built":
                return {"met": False if gb["state"] == "none" else None,
                        "why": "%s game-side build: %s" % ("no loadable" if gb["state"] == "none" else
                                                           "could not look at the", gb["why"])}
            sc = stage_check(root, mod)
            if sc.get("state") != STAGE_GREEN:
                return {"met": None if sc.get("state") == CNL else False,
                        "why": "offline stage check %s: %s; path to pass: %s" % (sc.get("state"), sc.get("why"), sc.get("path"))}
            import judge_certificate as JC
            v = JC.certify(root, mod, "blind_challenge")
            if v.get("did_not_run"):
                return {"met": None, "why": "; ".join(str(x) for x in v["did_not_run"])}
            return {"met": bool(v.get("ok")), "why": "the certificate reads %s" % ("green" if v.get("ok") else "red")}
        rec = rec if rec is not None else M.load(root, mod)
        if card == "blind_challenge":
            n = int(((rec or {}).get("cycles") or {}).get("total") or 0)
            ex = M.read_exit(root, mod, n) if n else {"state": "absent"}
        elif card == "in_game":
            n = max(1, len(M.ingame_openings(rec or {})))
            ex = M.read_ingame_exit(root, mod, n)
        else:
            return {"met": None, "why": "the %s card has no program reading of its own" % CARD_NAME.get(card, card)}
    except Exception as e:      # noqa: BLE001  could not look is never met
        return {"met": None, "why": "%s: %s" % (type(e).__name__, e)}
    st = ex.get("state")
    return {"met": True if st == "met" else False if st in ("not_met", "no_exit_block", "absent") else None,
            "why": "%s: %s" % (st, "; ".join(str(x) for x in (ex.get("why") or [])[:2]))}


def states_with_rereads(root, mod, rec=None, built=None, cards=None):
    """-> read_states plus "_met": {card: True} for each open card before the walk brief whose exit reads met on the mod
    now (the tick then completes it again; no stage record moves back). built: the mod-built reading (None: read once
    here, for both). cards: optional subset of cards to reread (defaults to CARDS[:-1])."""
    if rec is None:
        import maturation as M
        rec = M.load(root, mod)
    if rec is None:
        states = {c: (CNL, "the stage record could not be read") for c in CARDS}
        states["_met"] = {}
        return states
    built = built if built is not None else mod_built(root, mod, rec=rec)
    states = read_states(root, mod, rec, built=built)
    met = {}
    for c in (CARDS[:-1] if cards is None else cards):
        if c in states and states[c][0] == OPEN and reread_met(root, mod, c, rec, built=built).get("met") is True:
            met[c] = True
    states["_met"] = met
    return states


def write_card(root, mod, card, reading, commit, now):
    """The program's completion of a card in the stage record, under the record's own lock -> (state, completion)."""
    import maturation as M
    with M._mod_lock(root, mod):
        rec = M.load(root, mod)
        if rec is None:
            return CNL, None
        state, c = complete_card(rec, card, reading, commit, now)
        if c:
            p = os.path.join(M.mod_dir(root, mod), M.RECORD)
            tmp = p + ".cards.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(M.dump(rec))
            os.replace(tmp, p)
        return state, c


def run_acts(unit, root=REPO, record=None):
    """-> the epochs of the acts that a run recorded on the ledger (its item's events in its seat's shard, plus any
    mod-ledger entries attributed to the run, bookkeeping left out), or None when its record or shard cannot be read
    (could not look is never "no act")."""
    import detached_helper as DH
    rec = (record or DH.read_record)(unit)
    if not isinstance(rec, dict) or not rec.get("item") or not rec.get("seat"):
        return None
    start = rec.get("at") or rec.get("started") or 0
    shard = os.path.join(root, "infrastructure", "state", "ledger", "events", "%s.jsonl" % rec["seat"])
    out = []
    try:
        with open(shard, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 2_000_000))
            tail = f.read().decode("utf-8", "replace").splitlines()
    except OSError as e:
        return PR.could_not_look("shard %s unreadable: %s" % (shard, e))
    for ln in tail:
        if rec["item"] not in ln:
            continue
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(e, dict) or e.get("id") != rec["item"] or e.get("event") in BOOKKEEPING:
            continue
        t = DH._epoch(e.get("ts"))
        if t is not None and (not isinstance(start, (int, float)) or t >= start):
            out.append(t)
    env = rec.get("env") or {}
    mod = env.get("RM_CONTROL_MOD") or rec.get("mod")
    writer = env.get("RM_MODLEDGER_WRITER")
    ledger_run = writer.removeprefix("HOLDER.") if isinstance(writer, str) and writer.startswith("HOLDER.") else unit
    if isinstance(mod, str) and mod:
        roots_to_check = [root]
        clone_dir = rec.get("clone")
        if isinstance(clone_dir, str) and clone_dir and os.path.isdir(clone_dir) and os.path.abspath(clone_dir) != os.path.abspath(root):
            roots_to_check.append(clone_dir)
        seen_ts = set()
        for rdir in roots_to_check:
            ldir = os.path.join(rdir, "design", "concepts", mod, "ledger")
            if not os.path.isdir(ldir):
                continue
            try:
                names = sorted(os.listdir(ldir))
            except OSError:
                continue
            for fn in names:
                if not fn.endswith(".jsonl"):
                    continue
                try:
                    with open(os.path.join(ldir, fn), encoding="utf-8", errors="replace") as fh:
                        for ln in fh:
                            if unit not in ln and ledger_run not in ln and (not isinstance(writer, str) or not writer or writer not in ln):
                                continue
                            try:
                                e = json.loads(ln)
                            except ValueError:
                                continue
                            if (not isinstance(e, dict) or e.get("kind") in BOOKKEEPING or
                                    not (e.get("run") in (unit, ledger_run) or writer and e.get("writer") == writer)):
                                continue
                            t = DH._epoch(e.get("ts") or e.get("at"))
                            if t is not None and (not isinstance(start, (int, float)) or t >= start):
                                eid = e.get("id") or (fn, t)
                                if eid not in seen_ts:
                                    seen_ts.add(eid)
                                    out.append(t)
                except OSError:
                    continue
    return sorted(out)


def run_usage(unit, record=None, projects=None):
    """-> [(epoch, weighted tokens)] per request of the run's transcript (weighted_v2, role_launch's prices), or None."""
    import detached_helper as DH
    import role_launch as RL
    rec = (record or DH.read_record)(unit)
    if not isinstance(rec, dict):
        return None
    segments = DH.card_segment_records(rec)
    if _is_blind(segments):
        return segments
    if not segments:
        segments = [{"session": rec.get("session"), "at": rec.get("at") or 0}]
    per = {}
    paths = {f: segment["at"] for segment in segments if segment.get("session")
             for f in RL._transcript_files(dict(segment, unit=unit), projects or RL.PROJECTS)}
    for f, begin in paths.items():
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if '"assistant"' not in line:
                        continue
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    m = e.get("message") if isinstance(e, dict) and e.get("type") == "assistant" else None
                    if isinstance(m, dict) and isinstance(m.get("usage"), dict) and m.get("id"):
                        t = RL.utc_epoch(str(e.get("timestamp") or "")[:19] + "Z")
                        if t is not None and t >= int(begin):
                            per[(f, m["id"])] = (t, m["usage"], m.get("model"))
        except OSError:
            continue
    if not per:
        return None
    out = []
    for t, u, model in per.values():
        try:
            n = RL.run_tokens(RL.transcript_result(RL._sum_usage([(u, model)])))
        except Exception as e:   # noqa: BLE001  a model that cannot be priced: the split is UNMEASURED
            return PR.could_not_look("usage model unpriceable: %s" % e)
        if n is None or t is None:
            return None
        out.append((t, n))
    return sorted(out)


def run_session(unit, record=None):
    import detached_helper as DH
    rec = (record or DH.read_record)(unit)
    if not isinstance(rec, dict):
        return None
    segments = DH.card_segment_records(rec)
    if _is_blind(segments):
        return None
    return segments[-1].get("session") if segments else rec.get("session")


def order_run(units, why, scope=None):
    """One stop order for each unit through the control store (each run's hook delivers it at its next turn)."""
    import control as C
    return C.order_runs(units, STOP_MODE, why, kind="stop", scope=scope or "all")["id"]


def order_active(act, unit):
    import control as C
    try:
        return C.stop_order_active(act, unit)
    except C.Unreadable as exc:
        return PR.could_not_look("whether the stop order still stands: %s" % exc)


def tick_waits_on_check(unit, mod=None, reader=None, now=time.time):
    """-> callable returning the Dispatch tick's line when a reading taken after this call names UNIT, and no other run,
    in a row's waits_on (of MOD, or of any mod), else None. A builder run in `wait` that the tick waits on is a deadlock:
    WreckedMachines, 2026-12-06, about 100 min with a red certificate that only the builder repairs (decide_blind). A
    reading from before the wait is skipped, so a repair made just before the wait does not wake it again."""
    if not unit:
        return lambda: None
    u = unit[:-len(".service")] if unit.endswith(".service") else unit
    since = float(now())

    def _check():
        import mod_next as MN
        try:
            rd, _path, _why = (reader or MN.tick_reading)()
        except Exception:   # noqa: BLE001  an unreadable reading wakes nothing; the 50-minute wake still comes
            return None
        try:
            at = float((rd or {}).get("at"))
        except (TypeError, ValueError):
            return None
        if at <= since:
            return None
        for m, row in MN.tick_rows(rd).items():
            if mod and m != MN.key(mod):
                continue
            units = [w.strip().split(" ")[0] for w in str(row.get("waits_on") or "").split(",") if w.strip()]
            runs = [w for w in units if w.startswith("rm-")]
            if runs and all(w == u for w in runs):
                return "%s: %s: %s | waits on: %s" % (m, row.get("decision"), row.get("why") or row.get("status") or "",
                                                       row.get("waits_on"))
        return None
    return _check


def unit_stop_check(unit, db_path=None):
    """-> callable returning the pending/seen stop order reason for `unit` from control.sqlite, or None.
    Used by `report_cards.py wait` so a hold or `pipe off` wakes a waiting run immediately."""
    if not unit:
        return lambda: None
    u = unit[:-len(".service")] if unit.endswith(".service") else unit

    def _check():
        import control as C
        conn = None
        try:
            conn = C.connect(db_path, read_only=True)
            row = conn.execute(
                "SELECT mode, why FROM stops WHERE unit=? AND state IN ('pending','seen') "
                "AND mode IN ('write_now','at_easy_spot') ORDER BY id DESC LIMIT 1",
                (u,),
            ).fetchone()
            if row:
                return "%s: %s" % (row["mode"], row["why"])
        except Exception:   # noqa: BLE001  unreadable store does not crash a wait loop
            return PR.could_not_look("control store unreadable during wait")
        finally:
            if conn is not None:
                conn.close()
        return None
    return _check


def cut_run(unit):
    import control as C
    out = C.kill_units([unit])
    return "; ".join(str(x.get("said")) for x in out) or "nothing was running"


# ------------------------------------------------------------------ in-unit context reload & warm wait (Ticket 4)
def wants_reload(text):
    """True when a segment ended asking for an in-unit context reload ('state saved, restart me')."""
    return RELOAD_PHRASE in str(text or "").lower()


def context_reload_due(context_tokens, ceiling=None):
    """True when the segment's context reached or passed the store setting context.holder_max_tokens.
    Never a tick stop: the run finishes the natural boundary in hand and reloads inside its unit."""
    if ceiling is None:
        import modledger as ML
        ceiling = ML.config()["holder_context_ceiling_tokens"]
    return isinstance(context_tokens, int) and not isinstance(context_tokens, bool) and context_tokens >= int(ceiling)


def validate_game_checkpoint(checkpoint, holding_game=True):
    """Before a reload while holding a game lock, the checkpoint must record the game's name, the deployed build,
    and the staged scene's save. -> (ok, why)."""
    if not holding_game:
        return True, ""
    if not isinstance(checkpoint, dict):
        return False, "checkpoint is missing before reload at a game"
    missing = []
    if not str(checkpoint.get("game") or "").strip():
        missing.append("game")
    if not str(checkpoint.get("deployed_build") or "").strip():
        missing.append("deployed_build")
    if not str(checkpoint.get("scene_save") or checkpoint.get("save") or "").strip():
        missing.append("scene_save")
    if missing:
        return False, "game checkpoint missing required field(s): %s" % ", ".join(missing)
    return True, ""


def reconcile_checkpoint(checkpoint, live_game=None):
    """Compare a checkpoint's recorded game state against the live game.
    -> {"matches": bool, "diffs": [str], "action": str}.
    When the live game differs (a staged item is gone, scene missing, or build moved), action opens with
    'stage again from the save'."""
    cp = checkpoint if isinstance(checkpoint, dict) else {}
    if live_game is None:
        return {"matches": True, "diffs": [], "action": "reconcile clone and live game before acting"}
    lg = live_game if isinstance(live_game, dict) else {}
    diffs = []
    cp_game = cp.get("game")
    if cp_game and lg.get("game") and str(lg["game"]) != str(cp_game):
        diffs.append("game mismatch: checkpoint %s vs live %s" % (cp_game, lg["game"]))
    cp_build = cp.get("deployed_build")
    lg_build = lg.get("loaded_build") or lg.get("deployed_build")
    if cp_build and lg_build and str(lg_build) != str(cp_build):
        diffs.append("loaded build mismatch: checkpoint %s vs live %s" % (cp_build, lg_build))
    cp_scene = cp.get("staged_scene")
    if cp_scene and lg.get("staged_scene") is not None and str(lg["staged_scene"]) != str(cp_scene):
        diffs.append("staged scene mismatch: checkpoint %s vs live %s" % (cp_scene, lg["staged_scene"]))
    if lg.get("scene_present") is False:
        diffs.append("staged scene is not present in the live game")
    missing_items = list(lg.get("missing_items") or ())
    cp_items = set(cp.get("staged_items") or ())
    if cp_items and isinstance(lg.get("staged_items"), (list, tuple, set)):
        live_items = set(lg["staged_items"])
        for it in sorted(cp_items - live_items):
            if it not in missing_items:
                missing_items.append(it)
    if missing_items:
        diffs.append("staged item(s) gone from live game: %s" % ", ".join(str(x) for x in missing_items))
    if not diffs:
        return {"matches": True, "diffs": [], "action": "checkpoint matches live game"}
    save = cp.get("scene_save") or cp.get("save") or "(checkpoint save)"
    return {
        "matches": False,
        "diffs": diffs,
        "action": "stage again from the save (%s) before any other act" % save,
    }


def annotate_cause_records(causes, changed_files_since=None):
    """Mark each cause record whose files changed since the build it names with 'found on an older build'.
    causes: [{subject, status, text, code_sha/build, depends_on/files}].
    changed_files_since(build, files) -> True | False | None."""
    out = []
    for c in causes or ():
        if not isinstance(c, dict):
            continue
        item = dict(c)
        build = item.get("code_sha") or item.get("build")
        files = list(item.get("depends_on") or item.get("files") or ())
        changed = False
        if build and changed_files_since is not None:
            res = changed_files_since(build, files)
            changed = bool(res is True)
        item["older_build"] = changed
        item["note"] = "found on an older build: check before you trust it" if changed else ""
        out.append(item)
    return out


def rows_standing_after_reload(prev_rows, applicable, touched=None):
    """Rows recorded by the previous segment stand for the next segment without re-measuring.
    -> checks_owed result: with nothing changed across the reload, run is [] and carried holds every row."""
    earlier = {}
    for r in prev_rows or ():
        if not isinstance(r, dict):
            continue
        cid = r.get("test") or r.get("id")
        if not cid or not r.get("build"):
            continue
        verdict = str(r.get("verdict") or r.get("result") or "").lower()
        if verdict == "pass":
            earlier[cid] = {"result": "pass", "build": r["build"], "row": r}
    return checks_owed(False, list(applicable or ()), earlier=earlier, touched=touched or (lambda _c, _e: False))


def build_segment_brief(base_brief, checkpoint=None, *, state_file=None, live_game=None,
                        cause_records=None, changed_files_since=None, standing_rows=None):
    """Build the brief/packet for a reloaded segment inside the same unit.
    Always opens with the reconcile step; when checkpoint differs from the live game, says
    'stage again from the save' before any other act; marks stale cause records 'found on an older build';
    lists standing rows so nothing is re-measured."""
    cp = checkpoint if isinstance(checkpoint, dict) else {}
    rec = reconcile_checkpoint(cp, live_game=live_game)
    lines = ["## Reconcile first"]
    if not rec["matches"]:
        lines.append("- ACTION REQUIRED BEFORE ANY OTHER ACT: %s." % rec["action"])
        for d in rec["diffs"]:
            lines.append("- mismatch: %s" % d)
    else:
        lines.append("- Read the clone (committed vs uncommitted files) and confirm the live game matches the "
                     "checkpoint before acting.")
    if cp:
        gparts = [("%s=%s" % (k, cp[k])) for k in ("game", "deployed_build", "staged_scene", "scene_save")
                  if cp.get(k)]
        if gparts:
            lines.append("- checkpoint game state: " + ", ".join(gparts))
        if cp.get("next"):
            lines.append("- checkpoint next: %s" % cp["next"])
    if state_file:
        lines.append("- read state file: %s" % state_file)
    if standing_rows:
        ids = sorted({str(r.get("test") or r.get("id")) for r in standing_rows if isinstance(r, dict)
                      and (r.get("test") or r.get("id"))})
        if ids:
            lines.append("")
            lines.append("## Standing rows from the previous segment (do not re-measure)")
            lines.append("- " + ", ".join(ids))
    annotated = annotate_cause_records(cause_records, changed_files_since=changed_files_since)
    if annotated:
        lines.append("")
        lines.append("## Cause records")
        for c in annotated:
            subj = c.get("subject") or c.get("id") or "cause"
            txt = c.get("text") or ""
            build = c.get("code_sha") or c.get("build") or ""
            tag = (" — %s" % c["note"]) if c.get("older_build") else ""
            lines.append("- %s (%s%s): %s%s" % (subj, c.get("status") or "tried",
                                                (", build " + str(build)) if build else "", txt, tag))
    lines.append("")
    lines.append(str(base_brief or ""))
    return "\n".join(lines)


def run_unit_segments(unit, clone, base_brief, run_session_fn, *, game_lock=None, game=None,
                      checkpoint_fn=None, live_game_fn=None, cause_records_fn=None,
                      changed_files_since=None, stop_check_fn=None, state_file=None, max_segments=50,
                      held_game_fn=None):
    """Run one or more fresh builder sessions inside ONE unit, ONE clone, and ONE game lock.
    When a session ends with 'state saved, restart me', the unit stays alive, keeps its clone and game lock,
    builds the next segment's reconcile-first packet, and starts a fresh session (never --resume).
    Reloads spend 0 trials, 0 turns, 0 looks, 0 cycles, and carry recorded rows forward."""
    lock_acquires = 0
    lock_releases = 0
    holding_game = bool(game_lock is not None and game)
    if holding_game:
        game_lock.acquire(game, unit)
        lock_acquires += 1
    segments = []
    standing_rows = []
    reloads = 0
    checkpoint_errors = []
    stop_reason = None
    try:
        seg_brief = str(base_brief or "")
        for seg_idx in range(1, max_segments + 1):
            res = run_session_fn(
                unit=unit,
                clone=clone,
                brief=seg_brief,
                segment=seg_idx,
                resume=False,
                game=game if holding_game else None,
                standing_rows=list(standing_rows),
            )
            if not isinstance(res, dict):
                res = {"output": str(res or "")}
            if held_game_fn:
                game = held_game_fn()
                holding_game = bool(game)
            sid = res.get("session_id") or ("%s-seg-%d" % (unit, seg_idx))
            new_rows = [r for r in (res.get("rows") or ()) if isinstance(r, dict) and r.get("build")]
            standing_rows.extend(new_rows)
            segments.append({
                "segment": seg_idx,
                "unit": unit,
                "clone": clone,
                "game": game if holding_game else None,
                "session_id": sid,
                "resume": False,
                "brief": seg_brief,
                "rows_added": len(new_rows),
                "reloaded": False,
            })
            if stop_check_fn:
                st_why = stop_check_fn(seg_idx, res)
                if st_why:
                    stop_reason = str(st_why)
                    break
            out_text = "\n".join(str(x) for x in (res.get("output") or "", res.get("note") or "") if x)
            if not wants_reload(out_text):
                break
            cp = checkpoint_fn(seg_idx, res) if checkpoint_fn else res.get("checkpoint")
            ok_cp, why_cp = validate_game_checkpoint(cp, holding_game=holding_game)
            if not ok_cp:
                checkpoint_errors.append(why_cp)
                stop_reason = why_cp
                break
            segments[-1]["reloaded"] = True
            reloads += 1
            live_now = live_game_fn(seg_idx, cp) if live_game_fn else None
            causes = cause_records_fn(seg_idx, cp) if cause_records_fn else res.get("causes")
            seg_brief = build_segment_brief(
                base_brief,
                cp,
                state_file=state_file,
                live_game=live_now,
                cause_records=causes,
                changed_files_since=changed_files_since,
                standing_rows=standing_rows,
            )
    finally:
        if game_lock is not None and holding_game:
            game_lock.release(game, unit)
            lock_releases += 1
    return {
        "unit": unit,
        "clone": clone,
        "game": game if holding_game else None,
        "segments": segments,
        "reloads": reloads,
        "reload_cost": {"trials": 0, "turns": 0, "looks": 0, "cycles": 0},
        "lock_acquires": lock_acquires,
        "lock_releases": lock_releases,
        "lock_releases_between_segments": 0,
        "standing_rows": standing_rows,
        "checkpoint_errors": checkpoint_errors,
        "stop_reason": stop_reason,
    }


def free_game_for(mod, query_all=None):
    """-> a line naming the first game of this machine that a run of `mod` may take now, else None: the ready test of
    `wait --for game`. A game is ready when its lock reads FREE, no pipe hold stands on it and no deploy kept it for
    another mod's visit (game_lock.query). A game that could not be read, or a query that raises, is not ready and
    never ends the wait. Before 2026-12-13 the ready test was `lambda: False`: the wait returned only at its time
    limit, and a visit driver slept beside a free game."""
    try:
        if query_all is None:
            import game_lock
            query_all = game_lock.query_all
        rows = query_all()
    except Exception:       # noqa: BLE001  could not look: not ready, the wait goes on
        return None
    for r in rows or []:
        kept = r.get("kept_for") or {}
        if r.get("state") == "FREE" and not r.get("pipe_hold") and (not kept or kept.get("mod") == mod):
            import game_names       # the name a run takes the game by (ArchBig), not the instance letter
            return "game %s reads FREE for %s" % (game_names.show(r.get("game")), mod or "this run")
    return None


def wait_for(ready_fn, *, what="look", max_s=WAIT_WAKE_MAX_S, poll_s=5.0,
             clock=time.monotonic, sleeper=time.sleep, stop_check=None, owed_check=None):
    """Foreground wait for a look or a free game. Always returns at latest WAIT_WAKE_MAX_S (50 min)
    after start so the run's prompt cache stays warm, with 'still waiting' when not over. owed_check (tick_waits_on_check)
    returns a line when the Dispatch tick waits on the waiting run itself: the wait then returns 'owed' at once."""
    limit = min(float(max_s), float(WAIT_WAKE_MAX_S))
    if limit < 0:
        limit = 0.0
    step = max(0.01, float(poll_s))
    start = float(clock())
    while True:
        if stop_check:
            st = stop_check()
            if st and not _is_blind(st):
                elapsed = max(0.0, float(clock()) - start)
                return {"status": "stop_ordered", "what": what, "elapsed_s": elapsed,
                        "message": "stop order received while waiting for %s: %s" % (what, st)}
        owed = owed_check() if owed_check else None
        if owed:
            return {"status": "owed", "what": what, "elapsed_s": max(0.0, float(clock()) - start),
                    "message": "the Dispatch tick waits on this run, so no %s comes while it waits: %s" % (what, owed)}
        res = ready_fn()
        elapsed = max(0.0, float(clock()) - start)
        if res:
            return {"status": "ready", "what": what, "elapsed_s": elapsed, "result": res,
                    "message": "%s ready after %ds" % (what, int(elapsed))}
        if elapsed >= limit:
            return {"status": "still_waiting", "what": what, "elapsed_s": elapsed,
                    "message": "still waiting for %s (%ds elapsed)" % (what, int(elapsed))}
        dt = min(step, max(0.0, limit - elapsed))
        sleeper(dt)


# ------------------------------------------------------------------ card spend, slots & game release (Ticket 5)
def admit_look_slot(mod, live_builder_units, max_live, live_total, load_reading, load_cfg=None):
    """Slot and machine-load gate for a look.
    - Beside a live builder run on `mod`: the look rides on its builder run's slot (even when every run slot
      is held by builder runs waiting for looks), starting while machine load is under machine_load_per_core
      and waiting with a message when over the line.
    - With no live builder run on `mod`: the look takes that mod's own run slot (respecting max_live and load)."""
    import machine_line as MLN
    over, load_why = MLN.over_line(load_reading, load_cfg)
    has_builder = bool(live_builder_units)
    if has_builder:
        if over:
            return {"admit": False, "wait": True, "slot": "builder_run", "takes_slot": False,
                    "why": "waiting for machine load line before starting look on %s (%s)" % (mod, load_why)}
        return {"admit": True, "wait": False, "slot": "builder_run", "takes_slot": False,
                "live_after": live_total,
                "why": "look on %s rides on its live builder run's slot under the machine load line" % mod}
    if live_total is None or int(live_total) >= int(max_live):
        return {"admit": False, "wait": True, "slot": "mod_slot", "takes_slot": True,
                "why": "slots_full: %s live runs on advancing mods, max_live is %s" % (live_total, max_live)}
    if over:
        return {"admit": False, "wait": True, "slot": "mod_slot", "takes_slot": True,
                "why": "waiting for machine load line before starting look on %s (%s)" % (mod, load_why)}
    return {"admit": True, "wait": False, "slot": "mod_slot", "takes_slot": True,
            "live_after": int(live_total) + 1,
            "why": "look on %s with no live run takes the mod's own run slot" % mod}


def record_card_mark(marks, card, at, *, holding_game=None):
    """Record a builder run's card mark. Marking a card with no game work while holding a game lock returns
    the line 'save the scene and release the game'; marking a card with game work returns none."""
    if card not in CARDS:
        raise ValueError("unknown card %r (want one of %s)" % (card, ", ".join(CARDS)))
    m = {"card": card, "at": float(at)}
    if isinstance(marks, list):
        marks.append(m)
    if holding_game and card not in GAME_WORK_CARDS:
        return {
            "mark": m,
            "release_game": True,
            "message": "save the scene and release the game (%s has no game work while holding %s)" % (
                CARD_NAME[card], holding_game),
        }
    return {"mark": m, "release_game": False, "message": ""}


def book_launch_spend(ledger, kind, card, tokens, *, run_id=None, at=None, void=False):
    """Book spend for any launch (builder, look, judge_fix, neutral_fixer, preparation, reload) onto its card.
    Refuses any launch with no valid card so no token is ever booked on no card."""
    if kind not in LAUNCH_KINDS:
        raise ValueError("unknown launch kind %r (want one of %s)" % (kind, ", ".join(LAUNCH_KINDS)))
    if card not in CARDS:
        raise ValueError("every launch must name a valid card (got %r)" % (card,))
    if not isinstance(tokens, (int, float)) or isinstance(tokens, bool) or tokens < 0:
        raise ValueError("tokens must be a non-negative number (got %r)" % (tokens,))
    entry = {"kind": kind, "card": card, "tokens": int(round(tokens)), "run_id": run_id, "at": at, "void": bool(void)}
    if isinstance(ledger, list):
        ledger.append(entry)
    return entry


def split_spend_by_cards(usage, marks, *, acts=None, prev_last_card=None, first_open_card="offline_build"):
    """Split a run's per-request usage [(epoch, tokens)] across report cards using its card marks, checked
    against its recorded acts [{'at': epoch, 'card': card}].
    - Tokens before the first mark count on prev_last_card (last mark of the previous segment), else first_open_card.
    - A run with no marks counts on prev_last_card or first_open_card. No token is ever on no card.
    - Where recorded acts between two marks belong to another card than the mark, those tokens count on the card
      of the acts."""
    fallback = prev_last_card if prev_last_card in CARDS else (
        first_open_card if first_open_card in CARDS else CARDS[0])
    ordered_marks = sorted(
        (m for m in (marks or ()) if isinstance(m, dict) and m.get("card") in CARDS
         and isinstance(m.get("at"), (int, float))),
        key=lambda m: float(m["at"]),
    )
    ordered_acts = sorted(
        (a for a in (acts or ()) if isinstance(a, dict) and a.get("card") in CARDS
         and isinstance(a.get("at"), (int, float))),
        key=lambda a: float(a["at"]),
    )
    # Build contiguous half-open intervals [lo, hi) with nominal card
    intervals = []
    if not ordered_marks:
        intervals.append((float("-inf"), float("inf"), fallback))
    else:
        intervals.append((float("-inf"), float(ordered_marks[0]["at"]), fallback))
        for i, m in enumerate(ordered_marks):
            lo = float(m["at"])
            hi = float(ordered_marks[i + 1]["at"]) if i + 1 < len(ordered_marks) else float("inf")
            intervals.append((lo, hi, m["card"]))

    # Precompute each interval's acts and card rule once in O(M + A) instead of rescanning per usage item.
    act_pairs = [(float(a["at"]), a["card"]) for a in ordered_acts]
    n_acts = len(act_pairs)
    ai = 0
    prepared = []
    starts = []
    for lo, hi, nom in intervals:
        while ai < n_acts and act_pairs[ai][0] < lo:
            ai += 1
        iv_times, iv_cards = [], []
        while ai < n_acts and act_pairs[ai][0] < hi:
            iv_times.append(act_pairs[ai][0])
            iv_cards.append(act_pairs[ai][1])
            ai += 1
        if not iv_cards:
            prepared.append((lo, hi, nom, None, None))
        else:
            act_cards = set(iv_cards)
            if len(act_cards) == 1:
                prepared.append((lo, hi, next(iter(act_cards)), None, None))
            else:
                prepared.append((lo, hi, nom, iv_times, iv_cards))
        starts.append(lo)

    totals = {}
    for item in usage or ():
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            continue
        t, tok = item
        if not isinstance(t, (int, float)) or not isinstance(tok, (int, float)) or isinstance(tok, bool) or tok < 0:
            continue
        tf = float(t)
        chosen_card = fallback
        if not math.isnan(tf):
            idx = bisect.bisect_right(starts, tf) - 1
            if 0 <= idx < len(prepared):
                lo, hi, fixed, iv_times, iv_cards = prepared[idx]
                if lo <= tf < hi:
                    if iv_times is None:
                        chosen_card = fixed
                    else:
                        j = bisect.bisect_right(iv_times, tf) - 1
                        chosen_card = iv_cards[j if j >= 0 else 0]
        totals[chosen_card] = totals.get(chosen_card, 0.0) + float(tok)
    return {c: int(round(v)) for c, v in totals.items() if v > 0}


def sum_card_spend(card_totals, launch_ledger=None):
    """Combine builder card totals with every booked launch (look, judge_fix, neutral_fixer, preparation, reload).
    Refuses any entry missing a valid card."""
    out = {}
    for c, v in (card_totals or {}).items():
        if c not in CARDS:
            raise ValueError("invalid card %r in card_totals" % (c,))
        out[c] = out.get(c, 0) + int(round(v))
    for e in launch_ledger or ():
        if not isinstance(e, dict) or e.get("card") not in CARDS:
            raise ValueError("launch entry missing valid card: %r" % (e,))
        out[e["card"]] = out.get(e["card"], 0) + int(round(e.get("tokens") or 0))
    return out


def check_card_ceilings(mod, card_totals, ceiling_tokens, *, live_units=(), order_fn=None):
    """Read the stage ceiling on each card. Any card over ceiling_tokens gets one NEEDS CONDUCTOR line naming
    that card, and live_units receive one stop order. Cards at or under ceiling_tokens stop nothing."""
    over = {}
    nc = []
    for c in CARDS:
        spent = int((card_totals or {}).get(c) or 0)
        if spent > int(ceiling_tokens):
            over[c] = spent
            nc.append("NEEDS CONDUCTOR %s: card %s (%s) spent %d weighted tokens, past the %d ceiling" % (
                mod, c, CARD_NAME[c], spent, int(ceiling_tokens)))
    stop_act = None
    if over and live_units and order_fn:
        why = "; ".join("card %s (%s) spent %d past %d ceiling" % (c, CARD_NAME[c], v, int(ceiling_tokens))
                        for c, v in over.items())
        stop_act = order_fn(list(live_units), "report card stop: the spend line is passed: %s" % why)
    return {"over": over, "stop_ordered": bool(stop_act), "stop_act": stop_act, "needs_conductor": nc}


# ------------------------------------------------------------------ the builder's brief
CARDS_RULE = "\n".join([
    "## A stage is a report card: your run goes on across the cards",
    "",
    "- Each stage before his walk is a report card: Offline build, Blind challenge, In-game acceptance, Walk brief. A "
    "program reads whether a card is complete (`python3 src/RimMandrake/rimflow/report_cards.py show <Mod>`) and the "
    "tick writes the completion itself. A complete card is not a reason to end your run.",
    "- When the Offline build card is complete, go on to the next open card that you can work: the tick starts the "
    "blind judge beside you; meanwhile write the live plan (`design/concepts/<Mod>/version/live_plan.md`, `python3 "
    "src/RimMandrake/rimflow/live_plan.py draft <Mod>`): the smallest set of dense scenarios that decides every locked "
    "bar, each with its PASS and FAIL readings written before the run. Land it. No live test runs before the Offline "
    "build and Blind challenge cards read complete and the plan is landed: `python3 "
    "src/RimMandrake/rimflow/report_cards.py live-gate <Mod>` reads OPEN. Then take a free game by name and run the "
    "plan as one pass, with no change to the mod inside it, each run recorded with `maturation.py live-row`; make the "
    "repairs offline as one batch after the pass, and run again only the scenarios they touch. End when every card "
    "before his walk reads complete, when nothing is left but his acts, or at a real stop.",
    "- A full context is not a stop. Read `./pipe settings context.holder_max_tokens`; at the first natural boundary past that line, record your game state in "
    "`session.checkpoint` (game, deployed build, staged scene save), write your state file, note `state saved, "
    "restart me`, and end the session. Your unit starts a fresh segment in the same clone and under the same game lock. "
    "The new segment reconciles first and re-measures nothing that already stands.",
    "- While waiting for a look or a free game, use a foreground wait (`report_cards.py wait --mod <Mod>`) that returns within "
    "50 minutes with `still waiting` so your prompt cache stays warm. Its exit 5 means the Dispatch tick waits on your "
    "run (its line says why, often a red certificate that only you repair): do that work, then wait again.",
    "- A real stop reaches you as a STOP ORDER at your next turn (his hold, a `pipe off`, or another real stop). "
    "Finish the act in hand, write your state, release the game, and end. A run that records two more acts after its "
    "order is cut from outside, and only the act in flight is lost.",
    "- Write a `PROGRESS:` note after each act. The tick reads your run each hour; an hour with the same open line items "
    "and no recorded act is a line for the Conductor, never a stop.",
])


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sh = sub.add_parser("show", help="each card before his walk: complete, open or COULD NOT LOOK, with why")
    sh.add_argument("mod")
    sh.add_argument("--json", action="store_true")
    lg = sub.add_parser("live-gate", help="may the live card start: OPEN (exit 0), REFUSED with its path to pass (1), "
                        "COULD NOT LOOK (2)")
    lg.add_argument("mod")
    lg.add_argument("--check", default=None, help="the check about to run: it must be in a scenario of the live plan")
    wt = sub.add_parser("wait", help="wait up to 50 minutes for a look or a free game, keeping the cache warm")
    wt.add_argument("--for", dest="what", choices=("look", "game"), default="look")
    wt.add_argument("--until-file", help="return ready once this path exists")
    wt.add_argument("--max-s", type=float, default=WAIT_WAKE_MAX_S)
    wt.add_argument("--poll-s", type=float, default=5.0)
    wt.add_argument("--mod", default=None, help="read only this mod's row of the Dispatch tick for a wait on this run")
    a = ap.parse_args(argv)
    if a.cmd == "wait":
        if a.until_file:
            ready = lambda: os.path.exists(a.until_file)
        elif a.what == "game":
            wmod = a.mod or os.environ.get("RM_CONTROL_MOD")
            ready = lambda: free_game_for(wmod)
        else:
            ready = lambda: False
        unit = os.environ.get("RM_DETACHED_UNIT") or os.environ.get("RM_ROLE_UNIT")
        # A game wait takes no owed check: while a driver waits for a game, the tick's row names it as the live run
        # (its game work is owed), so the check returned 'owed' at once and the wait never waited (2026-12-13).
        out = wait_for(ready, what=a.what, max_s=a.max_s, poll_s=a.poll_s,
                       stop_check=unit_stop_check(unit) if unit else None,
                       owed_check=tick_waits_on_check(unit, a.mod) if unit and a.what != "game" else None)
        print(out["message"] + ((": %s; take it by name now" % out["result"])
                                if out["status"] == "ready" and isinstance(out.get("result"), str) else ""))
        return {"ready": 0, "stop_ordered": 7, "owed": 5}.get(out["status"], 4)
    if a.cmd == "live-gate":
        g = live_gate(REPO, a.mod, check=a.check)
        print("%s live card %s: %s" % (g["state"], a.mod, "; ".join(g["why"])))
        if g["state"] != GATE_OPEN:
            print("path to pass: %s" % g["path"])
        return {GATE_OPEN: 0, GATE_REFUSED: 1}.get(g["state"], 2)
    states = read_states(REPO, a.mod)
    if a.json:
        print(json.dumps({c: {"state": s, "why": w} for c, (s, w) in states.items()}, indent=1))
    else:
        for c in CARDS:
            s, w = states[c]
            print("%-20s %-15s %s" % (CARD_NAME[c], s, w))
            if c == "offline_build":     # it lists; it moves no state (design/specs/2026-12-05-game-side-mutation-census)
                import mutation_census as MC
                print("%-20s %-15s %s" % ("", "", MC.card_line(REPO, a.mod)))
    return 0 if all(s != CNL for s, _w in states.values()) else 2


if __name__ == "__main__":
    sys.exit(main())
