#!/usr/bin/env python3
"""owner_queue.py - the one answer to "what truly waits on the user?", read from the ledger.

An open item is his when the ledger routes it to him: needs=owner, a block of kind owner, or a Shape split whose route is his.
Out of the count stay an item that he answered after the last routing (ours to move), one that waits for a phase, a mod hold
or his word (no act of his today clears it), one with a date ahead or an unmet prerequisite (later), and a lane ask that
nobody vetted. The question for an item lives in infrastructure/state/owner_questions.json ({item: one plain line}); an item
with no line there shows its ledger title.

    python3 src/RimMandrake/Utils/owner_queue.py            # the list, one line each
"""
import argparse
import json
import os
import re
import sys
import time
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # rimflow.priority imports as part of its package
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "rimflow"))
from rimflow import priority  # noqa: E402  the ledger's block-release rule
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
QUESTIONS = os.path.join(REPO, "infrastructure", "state", "owner_questions.json")
# An item blocked until the integration phase (about version 0.3.0 of every mod) is full-mod-list work: full-list testing is
# retired until then (CLAUDE.md §Mod development runs on small lists), so no act of his today clears it.
# Danger: seven such items sat under "Needs Mandrake" as asks (2026-11-25). Faction work likewise sleeps until he starts
# it (owner, 2026-11-26: "The tribes sleep until we start faction work much later."): 15 such blocks sat there that night.
PHASE_RX = re.compile(r"integration phase|only for the full mod list|start faction work|no faction work starts", re.I)


# The ticket lane routes an ask through a Shape split (parts[].route.who), not through `needs`
# (RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 1: on 2026-11-26 the lane routed 14 asks to him and this list
# showed 2, because routed() read only needs=owner and an owner block). "review" is his review.
HIS_ROUTES = ("owner", "review")
# One of his acts (CLAUDE.md §Only the user's acts stay his), said in the ask: a program can tell the ask is his.
FIVE_ACTS_RX = re.compile(r"\b(?:his|owner|your) act [1-5]\b|\bstart(?:s|ing)? faction work\b|"
                          r"\bone you kept\b|"
                          r"\byour kept\b|\bPROTECTED\b|\bhis walk\b|\byour walk\b|\bmoney\b|\bpurchase\b|"
                          r"\bpublish(?:ed|ing)? outside\b|\bat the desk\b|\bphysical act\b|\bblind quiz\b", re.I)
# The Conductor's read of a lane ask against now (CLAUDE.md §Old work is filtered): a note that starts "ASK HIS:".
VET_RX = re.compile(r"^\s*ASK HIS:", re.I)


def lane_route(it):
    """-> the lane's open route to him ({"who", "ask", "resumes"}) when the item's Shape split routes a part with no
    check to the owner or to review (list_shape.first_route, the lane's own reader), else None."""
    try:
        import list_shape as LS
        r = LS.first_route(((getattr(it, "shape", None) or {}).get("parts")))
    except Exception:       # noqa: BLE001  a split that cannot be read routes nothing here; the lane names it blind
        return None
    return r if isinstance(r, dict) and r.get("who") in HIS_ROUTES else None


def owner_act_wait(it):
    """The ticket lane's dated wait for a classified bundle refusal."""
    reason = str(getattr(it, "wait_reason", None) or "")
    return reason.removeprefix("owner-act: ") if reason.startswith("owner-act: ") else ""


def routed(it):
    """The ledger sends it to him: needs=owner, an owner block, or the lane's Shape route (lane_route)."""
    return bool(it is not None and it.open and (it.needs == "owner" or owner_act_wait(it) or lane_route(it) is not None or
                                                (getattr(it, "blocked", False) and getattr(it, "blocked_kind", None) == "owner")))


def _routing_event(e, it):
    return ((e.get("event") == "needs" and e.get("to") == "owner")
            or (e.get("event") in ("file", "spawn") and e.get("needs") == "owner")
            or (e.get("event") == "wait" and str(e.get("reason") or "").startswith("owner-act: "))
            or (e.get("event") == "block" and e.get("kind") == "owner")
            or (e.get("event") == "shape" and isinstance(e.get("parts"), list) and lane_route(it) is not None))


def ask_since(it, evs):
    """-> the epoch of the first event that routed the item to him since his last note (a re-shape that routes to him
    again does not make the ask younger), else its filing time, else None."""
    t = None
    for i in reversed(getattr(it, "history", None) or []):
        e = (evs[i] if evs and 0 <= i < len(evs) else {}) or {}
        if e.get("event") == "note" and e.get("seat") == "OWNER":
            break
        if _routing_event(e, it):
            t = _epoch(e.get("ts")) or t
    if t is not None:
        return t
    return _epoch(getattr(it, "created_at", None)) if getattr(it, "created_at", None) else None


def vetted(it, evs):
    """-> True when a lane ask is his by program (its ask names one of his acts) or by the Conductor's read (an
    `ASK HIS:` note after the routing). Only a lane route is filtered: a needs=owner ask keeps its old rule."""
    r = lane_route(it)
    if r is None:
        return True
    if FIVE_ACTS_RX.search(str(r.get("ask") or "")):
        return True
    for i in reversed(getattr(it, "history", None) or []):
        e = (evs[i] if evs and 0 <= i < len(evs) else {}) or {}
        if _routing_event(e, it):
            return False
        if e.get("event") == "note" and VET_RX.search(str(e.get("text") or "")):
            return True
    return False


# A ticket that waits only for a hold on a mod to lift (the owner's holds, mod_owner_hold.json) is not an ask: no act of his clears it
# but the lift, which the Conductor decides. Danger: on 2026-11-28 the page listed "7 flyers on owner-held mods ... when each hold
# lifts" under "Needs Mandrake" (needs=owner, not blocked). Read only the title and the block reason, and only these phrases, so
# a real ask about a hold ("Decide whether to lift the Contagion hold") stays his.
HOLD_RX = re.compile(r"\bwhen (?:each|every|the|its|a)(?: mod'?s?)? holds? lifts?\b|\bowner-held mods?\b", re.I)


def hold_wait(it):
    """True when the ticket's own title or block reason says it waits for a mod hold to lift, and the lane routes no ask to him."""
    return bool(HOLD_RX.search(" ".join(str(getattr(it, k, None) or "") for k in ("title", "blocked_reason")))
                and lane_route(it) is None)


def phase_wait(it):
    """True when the item waits for a phase he opens (integration, faction work: blocked on the owner, reason names it) or for a
    mod hold to lift (`hold_wait`): it waits for that, not for him."""
    return bool(getattr(it, "blocked", False) and getattr(it, "blocked_kind", None) == "owner"
                and PHASE_RX.search(str(getattr(it, "blocked_reason", None) or ""))) or hold_wait(it)


# An owner block parks a ticket on his word: a hold, a pause, a not-for-now, "CANNOT SUCCEED NOW until he says so". It is an
# ask only when it names one of his acts (CLAUDE.md §Only the user's acts stay his) or the Conductor read it as his
# (an `ASK HIS:` note after the block, as for a lane ask). Danger: on 2026-12-04 8 of the 12 lines under "Needs Mandrake"
# were such parks, and the owner read them as stale asks (RIMMANDRAKE_SWEEP_DETAIL_PAGE_STALE_ASKS_HE_SAYS_NEED_CONDUCTOR).
def word_wait(it, evs=None):
    """True when the item is blocked kind owner, the lane routes no vetted ask to him (`vetted`: an unvetted lane ask is
    not his either; RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT's route asked "Lift your hold?" and said no
    evidence asks for it), its block reason names none of his acts, and no `ASK HIS:` note follows the last owner
    block: it waits for his word or his hold, not for an act today. evs None: no note can be read, so the reason alone
    decides, and a lane ask counts as vetted (as in is_his)."""
    if not (getattr(it, "blocked", False) and getattr(it, "blocked_kind", None) == "owner"):
        return False
    if lane_route(it) is not None and (evs is None or vetted(it, evs)):
        return False
    if FIVE_ACTS_RX.search(str(getattr(it, "blocked_reason", None) or "")):
        return False
    for i in reversed(getattr(it, "history", None) or []):
        e = (evs[i] if evs and 0 <= i < len(evs) else {}) or {}
        if e.get("event") == "block" and e.get("kind") == "owner":
            return True
        if e.get("event") == "note" and VET_RX.search(str(e.get("text") or "")):
            return False
    return True


def waits_on_him(it, evs=None):
    """A phase, a mod hold or his word (phase_wait or word_wait): no act of his today clears it."""
    return phase_wait(it) or word_wait(it, evs)


# The acts of his that only a sitting does: a physical act at the desk. A note cannot do one, so a note never answers
# one. Danger: a sitting ask sat 61 days under "You answered; the next move is ours" after his card picked a joint test
# that was never run (WEEPINGSTONES_NET_FLEEING_FLIER_1, 2026-12-04). A word does his other acts (a keep, a pass, a
# spend), so a note still answers those.
SITTING_RX = re.compile(r"\bat the desk\b|\bphysical act\b", re.I)


def sitting_ask(it, questions=None):
    """True when the item's own ask (its question line, title, owner block reason and lane ask) is a sitting of his
    (SITTING_RX): such an ask stays his after a note (`is_his`), never ours."""
    q = (load_questions() if questions is None else questions).get(getattr(it, "id", None) or "", "")
    text = " ".join(str(x or "") for x in (q, getattr(it, "title", None), getattr(it, "blocked_reason", None), owner_act_wait(it),
                                            (lane_route(it) or {}).get("ask")))
    return bool(SITTING_RX.search(text))


def answered(it, evs):
    """True when an OWNER note follows the last event that routed the item to him. Unknown events: not answered."""
    if not evs:
        return False
    said = False
    for i in reversed(getattr(it, "history", None) or []):
        e = evs[i] if 0 <= i < len(evs) else {}
        if e.get("event") == "note" and e.get("seat") == "OWNER":
            said = True
        elif _routing_event(e, it):
            return said
    return False        # no routing event on record: nothing says his turn came, so nothing says it ended


def load_questions(path=QUESTIONS):
    try:
        with open(path) as f:
            q = json.load(f)
        return q if isinstance(q, dict) else {}
    except (OSError, ValueError):
        return {}


def topic(item):
    return item.split("_", 1)[0]


def fold(lines):
    """[{"item","q"}] -> [{"topic", "items", "q", "others"}]: one row per leading word, its first line the question."""
    out = {}
    for x in lines:
        t = out.setdefault(topic(x["item"]), {"topic": topic(x["item"]), "items": [], "q": x["q"], "others": []})
        t["items"].append(x["item"])
        if x["q"] != t["q"]:
            t["others"].append(x["q"])
    return sorted(out.values(), key=lambda t: t["items"][0])


def later(it, items=None, now=None):
    """-> True for a dated wait ahead or an open prerequisite that has yet to meet the block's release rule.
    A date that cannot be read and a blocker that was never filed are False: the row stays on his list. items None:
    no block is read (the caller has no ledger)."""
    wu = _epoch(getattr(it, "wait_until", None)) if getattr(it, "wait_until", None) else None
    if wu is not None and wu > (time.time() if now is None else now):
        return True
    if not getattr(it, "blocked", False) or getattr(it, "blocked_kind", None) not in (None, "item"):
        return False
    ons = (getattr(it, "blocked_on", None),) + tuple(getattr(it, "blocked_also", None) or ())
    if not any(b and b in (items or {}) and items[b].open for b in ons):
        return False
    # The default level is done, so an open prerequisite still holds it.
    return (not getattr(it, "blocked_until", None)
            or priority.block_holds(SimpleNamespace(items=items), it, time.time() if now is None else now))


def is_his(it, evs=None, items=None, now=None, questions=None):
    """evs: the ledger's events, when the caller has them: without them `answered` cannot be told and stays on the list.
    questions: the owner questions file (read here when not given, only for an answered item: `sitting_ask`)."""
    lane = lane_route(it) is not None   # the lane routes before any wait: a helper's wait hides nothing
    return routed(it) and (not answered(it, evs) or sitting_ask(it, questions)) \
        and (lane or owner_act_wait(it) or not later(it, items, now)) \
        and not waits_on_him(it, evs) and (evs is None or vetted(it, evs))


def needs_you(items, questions=None, evs=None, now=None):
    """-> {"count", "lines": [{"item", "q", "since", "age"}], "topics", "answered", "later", "phase", "unvetted", "text"}: the
    oldest ask first."""
    questions = load_questions() if questions is None else questions

    def line(iid, it, active=False):
        why = str(getattr(it, "blocked_reason", None) or "") if getattr(it, "blocked_kind", None) == "owner" else ""
        ask = str((lane_route(it) or {}).get("ask") or "")      # the lane's own question to him
        return {"item": iid, "q": ((ask if active else "") or questions.get(iid) or owner_act_wait(it)
                                  or why or ask or it.title or iid).strip()}
    t_now = time.time() if now is None else now

    def aged(iid, it, active=False):
        x = line(iid, it, active=active)
        t = ask_since(it, evs)
        x["since"], x["age"] = t, _days(t, t_now)
        return x
    rows = sorted(items.items())
    lines = [aged(iid, it, active=True) for iid, it in rows if is_his(it, evs, items=items, now=now, questions=questions)]
    lines.sort(key=lambda x: (x["since"] if isinstance(x.get("since"), (int, float)) else 9e18, x["item"]))
    unvetted = [aged(iid, it) for iid, it in rows if lane_route(it) is not None and routed(it) and not answered(it, evs)
                and evs is not None and not vetted(it, evs)]
    # ours: he answered, and what is left is neither a wait on him (waits_on_him: under phase) nor a sitting of his (sitting_ask)
    gone = [line(iid, it) for iid, it in rows if routed(it) and answered(it, evs) and not waits_on_him(it, evs)
            and not sitting_ask(it, questions)]
    ahead = [line(iid, it) for iid, it in rows if not owner_act_wait(it) and later(it, items, now)
             and is_his(it, evs, items={}, now=float("inf"), questions=questions)]
    # every wait on him, answered or not (a note does not end a wait on his phase, hold or word)
    phased = [dict(line(iid, it), kind="phase" if phase_wait(it) else "word") for iid, it in rows
              if routed(it) and waits_on_him(it, evs)]
    text = "" if not lines else "%d %s: %s" % (len(lines), "thing" if len(lines) == 1 else "things",
                                               " · ".join(x["q"] for x in lines))
    return {"count": len(lines), "lines": lines, "text": text, "topics": fold(lines), "answered": gone,
            "later": ahead, "phase": phased, "unvetted": unvetted}


def unvetted(evs, world, now=None):
    """-> (the asks to him that nobody has read against now, None) or (None, cause). Never raises."""
    try:
        return needs_you(world.items, {}, evs, now=now).get("unvetted") or [], None
    except Exception as e:      # noqa: BLE001
        return None, "could not look: %s: %s" % (type(e).__name__, e)


UNM = "UNMEASURED"


def _days(t, now):
    """A whole-day age ('<1d', '3d'): no minutes, so two builds a minute apart print the same row (the pages' rule)."""
    if not isinstance(t, (int, float)):
        return UNM
    d = int(max(0, now - t) // 86400)
    return "<1d" if d < 1 else "%dd" % d


def _epoch(v):
    import datetime as dt
    try:
        t = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()


def ledger():
    """-> (events, the replayed world)."""
    import model
    evs = model.read()
    return evs, model.replay(evs)


def main():
    argparse.ArgumentParser(description=__doc__.split("\n")[0]).parse_args()
    evs, world = ledger()
    n = needs_you(world.items, evs=evs)
    print("%d truly his" % n["count"])
    for x in n["lines"]:
        print("%s\t%s" % (x["item"], x["q"]))
    print("%d answered, the next move is ours" % len(n["answered"]))
    for x in n["answered"]:
        print("answered\t%s\t%s" % (x["item"], x["q"]))
    print("%d wait for a phase he opens (integration, faction work; no act of his clears them today)" % len(n["phase"]))
    for x in n["phase"]:
        print("phase\t%s" % x["item"])
    print("%d his later (a date ahead, or behind an unmet prerequisite)" % len(n["later"]))
    for x in n["later"]:
        print("later\t%s\t%s" % (x["item"], x["q"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
