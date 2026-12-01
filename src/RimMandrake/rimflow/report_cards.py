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
import json
import os
import re
import subprocess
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
COMPLETE, OPEN, CNL = "complete", "open", "COULD NOT LOOK"
PROGRAM = "program"
CARDS_KEY = "cards"         # the stage record's field: {card: completion}
CARDS = ("offline_build", "blind_challenge", "in_game", "pre_human")      # every card before his walk, in order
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
    for mv in reversed((rec or {}).get("moves") or []):
        if isinstance(mv, dict) and mv.get("from") == card and mv.get("to") not in (None, card):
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


# ------------------------------------------------------------------ stops, the cut, the kill (pure)
def builder_units(s):
    """-> the units of the mod's builder runs that the tick launched (its offline-build launches and holder runs): a run
    that goes on across the cards, beside which a judge or walk-brief reader that a card owes is started."""
    out = {x.get("unit") for x in (s or {}).get("launches") or [] if x.get("unit")
           and x.get("stage", "offline_build") == "offline_build"}
    out |= {r.get("unit") for r in (s or {}).get("ledger_runs") or [] if r.get("unit") and not r.get("ended")
            and r.get("stage") == "offline_build" and str(r.get("writer") or "").startswith("HOLDER.")}
    return out


def stop_causes(mod, holds, pipe_off, ceiling):
    """-> [(kind, why)]: the real stops that name the mod now: his hold, a `pipe off`, a passed spend line.
    An unreadable hold, pipe_off or ceiling (COULD NOT LOOK) never writes a stop order."""
    out = []
    h = (holds or {}).get(mod)
    if h and not (isinstance(h, dict) and h.get("unreadable")):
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
    recorded acts. The tokens up to its last recorded act (before the kill) were spent on completed acts and stay
    counted; the rest was the act in flight. A run with no recorded act was one act, all in flight."""
    if _is_blind(usage):
        return {"unmeasured": usage.cause}
    if not isinstance(usage, list) or not usage:
        return {"unmeasured": "no request of the run could be read"}
    ok = [(t, n) for t, n in usage if isinstance(t, (int, float)) and isinstance(n, (int, float)) and n >= 0]
    if len(ok) != len(usage):
        return {"unmeasured": "a request of the run has no time or no whole spend"}
    done = [a for a in (acts if isinstance(acts, (list, tuple)) else ()) if isinstance(a, (int, float))
            and (killed_at is None or a <= killed_at)]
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
            s.setdefault("kill_split", {})[u] = kill_split(
                fx["usage"](u), u_acts if isinstance(u_acts, (list, tuple)) else [], None)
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


def segment_reading(seg, open_now, progressed):
    """A segment ended (a reload, or the end and restart of the run) -> (stop?, why). seg: {"open": the open set when
    it started, "fp": the bars' fingerprints then}; progressed(w, ids, fp) is maturation_dispatch.progressed, the test
    that judges an ended run today."""
    w = {"refused": len(seg.get("open") or []), "ids": list(seg.get("open") or []), "fp": seg.get("fp")}
    ok, why = progressed(w, list(open_now), seg.get("fp_now"))
    return (not ok), why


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
        causes = stop_causes(mod, holds, fx["pipe_off"](mod, f.get("stage")), fx["ceiling"](mod) if units else None)
        for u in units:
            seen.add(u)
            o = orders.get(u)
            if causes and not o:
                why = "; ".join(w for _k, w in causes)
                act = fx["order"]([u], "report card stop: %s" % why)
                orders[u] = o = {"at": now, "mod": mod, "act": act, "why": why, "kinds": [k for k, _w in causes]}
                s.setdefault("stop_ordered", {})[u] = now
                lines.append("%s: a stop order was written for the live run %s: %s" % (mod, u, why))
                if "ceiling" in o["kinds"]:
                    lines.append("NEEDS CONDUCTOR %s: the spend line of its card is passed while %s is live: %s; "
                                 "the run has its stop order" % (mod, u, why))
            acts = fx["acts"](u)
            acts_ok = isinstance(acts, (list, tuple))
            if o and acts_ok and cut_due(o, acts, True):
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
            op = open_set(row)
            w = watch.get(u) or {}
            sid = fx["session"](u)
            if w.get("session") and sid and sid != w["session"] and not o:
                stop, why = segment_reading({"open": w.get("seg_open") or [], "fp": w.get("seg_fp"),
                                             "fp_now": row.get("bar_fp")}, op, fx["progressed"])
                if stop:
                    act = fx["order"]([u], "report card stop: a segment ended with its open line items unchanged (%s)"
                                      % why)
                    orders[u] = {"at": now, "mod": mod, "act": act, "why": why, "kinds": ["segment"]}
                    s.setdefault("stop_ordered", {})[u] = now
                    lines.append("NEEDS CONDUCTOR %s: a segment of %s ended with the open line items it started with "
                                 "(%s): it has its stop order" % (mod, u, why))
                w["seg_open"], w["seg_fp"] = list(op), row.get("bar_fp")
            if not w.get("session"):
                w["seg_open"], w["seg_fp"] = list(op), row.get("bar_fp")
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


def git_touched(root, paths):
    """-> touched(a, b): True when a file of `paths` changed between commits a and b, False when none did, or
    probe_result.could_not_look when git could not say (an unknown commit, git failing)."""
    def touched(a, b):
        if not paths:
            return False
        try:
            p = subprocess.run(["git", "-C", root, "diff", "--name-only", a, b, "--"] + list(paths),
                               capture_output=True, text=True, timeout=time_budget.CALL_S)
        except (OSError, subprocess.SubprocessError) as e:
            return PR.could_not_look("git diff failed: %s" % e)
        if p.returncode != 0:
            return PR.could_not_look("git diff exited %s" % p.returncode)
        return bool(p.stdout.strip())
    return touched


def read_states(root, mod, rec=None, tt=None, red=None):
    """-> {card: (state, why)} for every card before his walk, read against the clone's HEAD."""
    import maturation as M
    rec = rec if rec is not None else M.load(root, mod)
    if rec is None:
        return {c: (CNL, "the stage record could not be read") for c in CARDS}
    if tt is None:
        tt, _e = M.read_json(root, mod, "version/test_table.json")
    head = git_head(root)
    reds = cards_reading(tt, red or ())
    return {c: card_state(rec, c, head, git_touched(root, exit_reads(tt, c, mod)), reds.get(c, ()))
            for c in CARDS}


def reread_met(root, mod, card, rec=None):
    """-> {"met": True | False | None, "why"}: the card's exit read again on the mod as it is now, by the same program
    readers that the tick uses at the card's own stage (the certificate for the offline build, the cycle's and the
    visit's exit readers). None: it could not be read (COULD NOT LOOK), never met."""
    import maturation as M
    try:
        if card == "offline_build":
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


def states_with_rereads(root, mod, rec=None):
    """-> read_states plus "_met": {card: True} for each open card before the walk brief whose exit reads met on the mod
    now (the tick then completes it again; no stage record moves back)."""
    states = read_states(root, mod, rec)
    met = {}
    for c in CARDS[:-1]:
        if states[c][0] == OPEN and reread_met(root, mod, c, rec).get("met") is True:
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
    mod = rec.get("mod")
    if isinstance(mod, str) and mod:
        ldir = os.path.join(root, "design", "concepts", mod, "ledger")
        if os.path.isdir(ldir):
            try:
                names = sorted(os.listdir(ldir))
            except OSError:
                names = []
            for fn in names:
                if not fn.endswith(".jsonl"):
                    continue
                try:
                    with open(os.path.join(ldir, fn), encoding="utf-8", errors="replace") as fh:
                        for ln in fh:
                            if unit not in ln:
                                continue
                            try:
                                e = json.loads(ln)
                            except ValueError:
                                continue
                            if not isinstance(e, dict) or e.get("run") != unit or e.get("kind") in BOOKKEEPING:
                                continue
                            t = DH._epoch(e.get("ts") or e.get("at"))
                            if t is not None and (not isinstance(start, (int, float)) or t >= start):
                                out.append(t)
                except OSError:
                    continue
    return sorted(out)


def run_usage(unit, record=None, projects=None):
    """-> [(epoch, weighted tokens)] per request of the run's transcript (weighted_v2, role_launch's prices), or None."""
    import detached_helper as DH
    import role_launch as RL
    rec = (record or DH.read_record)(unit)
    if not isinstance(rec, dict) or not rec.get("session"):
        return None
    per = {}
    for f in RL._transcript_files({"session": rec["session"], "unit": unit, "at": rec.get("at") or 0},
                                  projects or RL.PROJECTS):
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
    return rec.get("session") if isinstance(rec, dict) else None


def order_run(units, why):
    """One stop order for each unit through the control store (each run's hook delivers it at its next turn)."""
    import control as C
    return C.order_runs(units, STOP_MODE, why, kind="stop")["id"]


def cut_run(unit):
    import control as C
    out = C.kill_units([unit])
    return "; ".join(str(x.get("said")) for x in out) or "nothing was running"


# ------------------------------------------------------------------ the builder's brief
CARDS_RULE = "\n".join([
    "## A stage is a report card: your run goes on across the cards",
    "",
    "- Each stage before his walk is a report card: Offline build, Blind challenge, In-game acceptance, Walk brief. A "
    "program reads whether a card is complete (`python3 src/RimMandrake/rimflow/report_cards.py show <Mod>`) and the "
    "tick writes the completion itself. A complete card is not a reason to end your run.",
    "- When the Offline build card is complete, go on to the next open card that you can work: the tick starts the "
    "blind judge beside you; meanwhile take a free game by name and run the in-game checks of the bars you built, each "
    "recorded with `maturation.py live-row`. End when every card before his walk reads complete, when nothing is left "
    "but his acts, or at a real stop.",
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
    a = ap.parse_args(argv)
    states = read_states(REPO, a.mod)
    if a.json:
        print(json.dumps({c: {"state": s, "why": w} for c, (s, w) in states.items()}, indent=1))
    else:
        for c in CARDS:
            s, w = states[c]
            print("%-20s %-15s %s" % (CARD_NAME[c], s, w))
    return 0 if all(s != CNL for s, _w in states.values()) else 2


if __name__ == "__main__":
    sys.exit(main())
