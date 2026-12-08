#!/usr/bin/env python3
"""owner_queue.py — the ONE answer to "what truly waits on the owner?", for MATURATION_NOW's "Needs Mandrake" and the mods.

FLEETWATCH_NEEDS_FIX_NOTHING_WHILE_MODS_WAIT: the board's header read "Nothing." while ten mods said "waits on you",
because the header came from a field nobody wrote and the mods from `needs == owner`. Both use the same needs_you()
lines for the refresh (`mod_and_header_disagree_on_open_dependency`), with the plain question he must answer for each.

An open item is his when the ledger routes it to him (needs=owner, or blocked with kind owner) AND, if the run store
holds it, the hold is one only he can lift: an `owner_call` (a delegation_policy §2 line) or a `game` hold for a
flyer's flight (§2.6). Every other run store hold (proof_weak, spend, strikes, ...) is a tooling outcome — a harness
failure is never his. Those go to the seat, not the ledger's needs=owner (RELENTLESS_HOLD_FIX_TOOLING_ISNT_OWNERS);
they are the seat queue, read with --seat. Reading the hold here as well keeps a needs=owner another writer set from counting.

A Designer turn that closed waiting_owner is his too, until an OWNER event naming its item lands
(DESIGNER_TURNS_FIX_LEFT_ON_THE_DOORSTEP; designer_turns() reads designer_stage.pending_turns): its asks are the line.

A mod's first-touch pass item (<FOLDER>_DESIGN_FIRST_TOUCH) is the Conductor's to certify (not one of the user's six
acts), so it is never counted on the user's queue (unless an explicit Designer turn waits on the user). Until a Designer
result exists, needs_you() names it under "awaiting_designer"; once its Design Version is locked, under "certified";
otherwise an older ledger row still routed to owner is named under "conductor".

The list only names what he has not yet answered (RUNNING_PAGE_FIX_REVIEW_LEFTOVERS): an item leaves it when his own note
landed after the ledger last routed it to him, including a `spawn` with `needs=owner` (`spawned_owner_ask_stays_after_answer`).
A later `needs owner` event gives it back to him. It stays open; needs_you() lists it under "answered". Items sharing a leading word
(DRAWBRIDGE_...) fold into one row under `topics`, so one look is not asked five times.

An item whose turn has not come goes under "later": a dated wait ahead, or a block on an open ticket that has yet to
meet the ledger's release rule (`satisfied_build_dependency_still_hides_ask`). The real-books check also counts first
touches under "later" (`real_books_test_omits_later`).

The question per item lives in infrastructure/state/owner_questions.json ({item: one plain line}); an item with no
line there shows its ledger title.

    python3 src/RimMandrake/Utils/owner_queue.py            # the list, one line each
    python3 src/RimMandrake/Utils/owner_queue.py --misrouted  # routed to him but not his
    python3 src/RimMandrake/Utils/owner_queue.py --seat       # the run store's tooling holds: the seat's to read and lift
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
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "rimflow"))   # run_store, designer_stage
import first_touch  # noqa: E402  the pass item's suffix and its id for a concept folder
import run_store  # noqa: E402  the store's own test of a flyer hold: two copies of it disagreed
from rimflow import priority  # noqa: E402  the ledger's block-release rule
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
QUESTIONS = os.path.join(REPO, "infrastructure", "state", "owner_questions.json")
HIS_HOLDS = ("owner_call",)
# An item blocked until the integration phase (about version 0.3.0 of every mod) is full-mod-list work: full-list testing is
# retired until then (CLAUDE.md §Mod development runs on small lists), so no act of his today clears it.
# Danger: seven such items sat under "Needs Mandrake" as asks (2026-11-25). Faction work likewise sleeps until he starts
# it (owner, 2026-11-26: "The tribes sleep until we start faction work much later."): 15 such blocks sat there that night.
PHASE_RX = re.compile(r"integration phase|only for the full mod list|start faction work|no faction work starts", re.I)
ACCEPTED_RESULT = re.compile(r"result\.(.+)\.json$")   # designer_stage.close_run's rename; bare result.json is not yet read
PASSES_TTL = 30     # s: the board asks once per item per refresh; a long-lived board must still see a new result
_passes_memo = {}
_certs_memo = {}


def hold_of(rs):
    """The run store's current hold as a dict, or None (the store keeps a dict; anything else is no hold)."""
    h = (rs or {}).get("hold")
    return h if isinstance(h, dict) else None


# The ticket lane routes an ask through a Shape split (parts[].route.who), not through `needs`
# (RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 1: on 2026-11-26 the lane routed 14 asks to him and this list
# showed 2, because routed() read only needs=owner and an owner block). "review" is his review.
HIS_ROUTES = ("owner", "review")
# One of his six acts (CLAUDE.md §Only six acts stay his), said in the ask: a program can tell the ask is his.
SIX_ACTS_RX = re.compile(r"\b(?:his|owner|your) act [1-6]\b|\bstart(?:s|ing)? faction work\b|"
                          r"\bflight (?:test|session)\b|\bfl(?:y|i)er (?:test|session)\b|"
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
    """-> True when a lane ask is his by program (its ask names one of his six acts) or by the Conductor's read (an
    `ASK HIS:` note after the routing). Only a lane route is filtered: a needs=owner ask keeps its old rule."""
    r = lane_route(it)
    if r is None:
        return True
    if SIX_ACTS_RX.search(str(r.get("ask") or "")):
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
# ask only when it names one of his six acts (CLAUDE.md §Only six acts stay his) or the Conductor read it as his
# (an `ASK HIS:` note after the block, as for a lane ask). Danger: on 2026-12-04 8 of the 12 lines under "Needs Mandrake"
# were such parks, and the owner read them as stale asks (RIMMANDRAKE_SWEEP_DETAIL_PAGE_STALE_ASKS_HE_SAYS_NEED_CONDUCTOR).
def word_wait(it, evs=None):
    """True when the item is blocked kind owner, the lane routes no vetted ask to him (`vetted`: an unvetted lane ask is
    not his either; RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT's route asked "Lift your hold?" and said no
    evidence asks for it), its block reason names none of his six acts, and no `ASK HIS:` note follows the last owner
    block: it waits for his word or his hold, not for an act today. evs None: no note can be read, so the reason alone
    decides, and a lane ask counts as vetted (as in is_his)."""
    if not (getattr(it, "blocked", False) and getattr(it, "blocked_kind", None) == "owner"):
        return False
    if lane_route(it) is not None and (evs is None or vetted(it, evs)):
        return False
    if SIX_ACTS_RX.search(str(getattr(it, "blocked_reason", None) or "")):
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


# The acts of his that only a sitting does: a live flight test of a flyer (act 1) and a physical act at the desk. A note
# cannot do one, so a note never answers one. Danger: WEEPINGSTONES_NET_FLEEING_FLIER_1 sat 61 days under "You answered; the
# next move is ours" after his card picked the joint flyer test, which was never run (2026-12-04). A word does his other
# acts (a keep, a pass, a spend), so a note still answers those.
SITTING_RX = re.compile(r"\bflight (?:test|session)\b|\bfl(?:y|i)er (?:test|session)\b|\bat the desk\b|\bphysical act\b", re.I)


def sitting_ask(it, questions=None):
    """True when the item's own ask (its question line, title, owner block reason and lane ask) is a sitting of his
    (SITTING_RX): such an ask stays his after a note (`is_his`), never ours."""
    q = (load_questions() if questions is None else questions).get(getattr(it, "id", None) or "", "")
    text = " ".join(str(x or "") for x in (q, getattr(it, "title", None), getattr(it, "blocked_reason", None), owner_act_wait(it),
                                            (lane_route(it) or {}).get("ask")))
    return bool(SITTING_RX.search(text))


def tooling_hold(rs):
    """A run store hold that is not his to lift, or None."""
    h = hold_of(rs)
    if h is None or (rs or {}).get("status") != "held":
        return None
    if h.get("kind") in HIS_HOLDS or (h.get("kind") == "game" and run_store.flyer_hold(h.get("why"))):
        return None
    return h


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


def designer_turns(root=None):
    """-> {item or "DESIGNER_<MOD>": one plain line} for every Designer turn that waits on him
    (designer_stage.pending_turns: status waiting_owner, no OWNER event naming the concept's item since it closed).
    DESIGNER_TURNS_FIX_LEFT_ON_THE_DOORSTEP: FlowWorks turn 2 sat five hours in turn_02.md, on no list he reads.
    An unreadable folder or root gets a DESIGNER_TURNS_UNMEASURED line (unsearchable_designer_folder_reads_as_empty)."""
    try:
        import designer_stage as DS
        turns, bad = DS.pending_turns(root)
    except Exception as e:      # noqa: BLE001
        return {"DESIGNER_TURNS_UNMEASURED": "Designer turns UNMEASURED (%s): read designer_stage.py turns" % str(e)}
    out = {(t.get("item") or "DESIGNER_%s" % str(t["mod"]).upper()): DS.turn_line(t) for t in turns}
    if bad:
        out["DESIGNER_TURNS_UNMEASURED"] = "Designer turns UNMEASURED for %s" % "; ".join(bad)
    return out


def read_designer_passes(root):
    """-> {item ids whose concept folder holds an accepted Designer result}, or None when `root` cannot be read.
    A folder answers for the pass id of its own name and for the item its stage.json names. A stage.json that cannot
    be read leaves the name, and a folder that cannot be listed counts as a pass: either way the row stays on his list."""
    try:
        names = os.listdir(root)
    except OSError:
        return None
    out = set()
    for n in names:
        d = os.path.join(root, n)
        if n.startswith("_") or not os.path.isdir(d):
            continue
        try:
            found = [f for f in os.listdir(d) if ACCEPTED_RESULT.match(f) and not f.endswith(".rejected.json")]
        except OSError:
            found = True
        if not found:
            continue
        out.add(first_touch.pass_item_id(n))
        try:
            with open(os.path.join(d, "stage.json"), encoding="utf-8") as f:
                out.add(json.load(f).get("item"))
        except (OSError, ValueError, AttributeError, TypeError):
            pass
    return out


def designer_passes(root=None):
    """read_designer_passes on the Designer's own clone (where pending_turns reads), for PASSES_TTL seconds."""
    try:
        import designer_stage as DS
        root = root or DS.concepts_root()
    except Exception:       # noqa: BLE001  an unread answer keeps the rows listed
        return None
    at, got = _passes_memo.get(root, (None, None))
    if at is None or time.monotonic() - at > PASSES_TTL:
        got = read_designer_passes(root)
        _passes_memo[root] = (time.monotonic(), got)
    return got


def _conductor_lock_ok(v):
    """The Conductor window's lock certifies too (owner 2026-11-19, conductor_acts.lock_problem); an unread ledger is
    False, so the row stays his."""
    try:
        import concept_tree as CT
        import conductor_acts as CA
        return CA.lock_problem(v, CT.owner_events(CT.REPO)) is None
    except Exception:       # noqa: BLE001
        return False


def read_certified(root):
    """-> {first-touch pass ids whose concept folder holds a Design Version HE locked}, or None when `root` cannot be read.
    A folder answers for its own pass id and for its stage.json item when that is a first-touch row."""
    try:
        names = os.listdir(root)
    except OSError:
        return None
    out = set()
    for n in names:
        d = os.path.join(root, n)
        try:
            with open(os.path.join(d, "version", "VERSION.json"), encoding="utf-8") as f:
                v = json.load(f)
        except (OSError, ValueError):
            continue
        if not isinstance(v, dict) or v.get("state") != "locked" or v.get("locked_by") not in ("owner", "conductor"):
            continue
        if v.get("locked_by") == "conductor" and not _conductor_lock_ok(v):
            continue
        out.add(first_touch.pass_item_id(n))
        try:
            with open(os.path.join(d, "stage.json"), encoding="utf-8") as f:
                item = json.load(f).get("item")
        except (OSError, ValueError, AttributeError, TypeError):
            item = None
        if isinstance(item, str) and item.endswith(first_touch.SUFFIX):
            out.add(item)
    return out


def certified_ids(root=None):
    """read_certified on the same concepts root designer_passes reads, for PASSES_TTL seconds."""
    try:
        import designer_stage as DS
        root = root or DS.concepts_root()
    except Exception:       # noqa: BLE001  an unread answer keeps the rows listed
        return None
    at, got = _certs_memo.get(root, (None, None))
    if at is None or time.monotonic() - at > PASSES_TTL:
        got = read_certified(root)
        _certs_memo[root] = (time.monotonic(), got)
    return got


def is_first_touch(it):
    """True for a mod's first-touch Designer pass item (<FOLDER>_DESIGN_FIRST_TOUCH).
    First-touch certification is the Conductor's act, so it is absent from the user's queue."""
    iid = getattr(it, "id", None)
    return bool(iid and iid.endswith(first_touch.SUFFIX))


def certified(it, certs=None):
    """True for a first-touch pass item whose Design Version is locked by the user or Conductor."""
    iid = getattr(it, "id", None)
    if not iid or not iid.endswith(first_touch.SUFFIX):
        return False
    certs = certified_ids() if certs is None else certs
    return certs is not None and iid in certs


def awaiting_designer(it, passes=None):
    """True for a first-touch pass item with no Designer pass to certify yet."""
    iid = getattr(it, "id", None)
    if not iid or not iid.endswith(first_touch.SUFFIX):
        return False
    passes = designer_passes() if passes is None else passes
    return passes is not None and iid not in passes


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


def is_his(it, rs, evs=None, turns=None, passes=None, certs=None, items=None, now=None, questions=None):
    """evs: the ledger's events, when the caller has them: without them `answered` cannot be told and stays on the list.
    turns: designer_turns(); an item whose Designer turn waits on him is his whatever the ledger routes.
    passes: designer_passes(), read here when not given (only for a first-touch row); certs: certified_ids(), likewise.
    questions: the owner questions file (read here when not given, only for an answered item: `sitting_ask`)."""
    if turns and getattr(it, "id", None) in turns:
        return True
    lane = lane_route(it) is not None   # the lane routes before any wait (list_dispatch.decide): a helper's wait hides nothing
    return routed(it) and tooling_hold(rs) is None and (not answered(it, evs) or sitting_ask(it, questions)) \
        and not is_first_touch(it) \
        and (lane or owner_act_wait(it) or not later(it, items, now)) \
        and not waits_on_him(it, evs) and (evs is None or vetted(it, evs))


def needs_you(items, rel, questions=None, evs=None, turns=None, passes=None, certs=None, now=None):
    """-> {"count", "lines": [{"item", "q"}], "topics", "answered", "awaiting_designer", "certified", "later", "text"}, sorted by item id (stable hashes).
    turns: designer_turns() (None: not read here; the board and the CLI pass it). A waiting turn's line replaces the
    item's own question, and a turn whose item the ledger does not hold is its own line."""
    questions = load_questions() if questions is None else questions
    turns = turns or {}
    def line(iid, it, active=False):
        why = str(getattr(it, "blocked_reason", None) or "") if getattr(it, "blocked_kind", None) == "owner" else ""
        ask = str((lane_route(it) or {}).get("ask") or "")      # the lane's own question to him
        return {"item": iid, "q": (turns.get(iid) or (ask if active else "") or questions.get(iid) or owner_act_wait(it)
                                  or why or ask or it.title or iid).strip()}
    t_now = time.time() if now is None else now

    def aged(iid, it, active=False):      # oldest ask first, with the age of the ask (part 1 of the stuck-items repairs)
        x = line(iid, it, active=active)
        t = ask_since(it, evs)
        x["since"], x["age"] = t, _days(t, t_now)
        return x
    lines = [aged(iid, it, active=True) for iid, it in sorted(items.items()) if is_his(it, rel.get(iid), evs, passes=passes,
             certs=certs, items=items, now=now, questions=questions) or iid in turns]
    lines += [{"item": iid, "q": q, "since": None, "age": UNM} for iid, q in sorted(turns.items()) if iid not in items]
    lines.sort(key=lambda x: (x["since"] if isinstance(x.get("since"), (int, float)) else 9e18, x["item"]))
    unvetted = [aged(iid, it) for iid, it in sorted(items.items()) if iid not in turns and lane_route(it) is not None
                and routed(it) and tooling_hold(rel.get(iid)) is None and not answered(it, evs)
                and evs is not None and not vetted(it, evs)]
    # ours: he answered, and what is left is neither a wait on him (waits_on_him: under phase) nor a sitting of his (sitting_ask)
    gone = [line(iid, it) for iid, it in sorted(items.items()) if iid not in turns and routed(it)
            and tooling_hold(rel.get(iid)) is None and answered(it, evs) and not waits_on_him(it, evs)
            and not sitting_ask(it, questions)]
    waiting = [line(iid, it) for iid, it in sorted(items.items()) if iid not in turns and routed(it)
               and tooling_hold(rel.get(iid)) is None and not answered(it, evs) and awaiting_designer(it, passes)]
    sealed = [line(iid, it) for iid, it in sorted(items.items()) if iid not in turns and routed(it)
              and tooling_hold(rel.get(iid)) is None and not answered(it, evs) and not awaiting_designer(it, passes)
              and certified(it, certs)]
    for_conductor = [line(iid, it) for iid, it in sorted(items.items()) if iid not in turns and routed(it)
                     and tooling_hold(rel.get(iid)) is None and not answered(it, evs) and not waits_on_him(it, evs)
                     and is_first_touch(it) and not awaiting_designer(it, passes) and not certified(it, certs)]
    ahead = [line(iid, it) for iid, it in sorted(items.items()) if iid not in turns and not owner_act_wait(it)
             and later(it, items, now)
             and is_his(it, rel.get(iid), evs, passes=passes, certs=certs, items={}, now=float("inf"), questions=questions)]
    # every wait on him, answered or not (a note does not end a wait on his phase, hold or word): kind "phase" for a phase
    # or a mod hold, "word" for an owner block on his word, so the page can name each wait on his word
    phased = [dict(line(iid, it), kind="phase" if phase_wait(it) else "word") for iid, it in sorted(items.items())
              if iid not in turns and routed(it) and tooling_hold(rel.get(iid)) is None and waits_on_him(it, evs)]
    text = "" if not lines else "%d %s: %s" % (len(lines), "thing" if len(lines) == 1 else "things",
                                               " · ".join(x["q"] for x in lines))
    return {"count": len(lines), "lines": lines, "text": text, "topics": fold(lines), "answered": gone,
            "awaiting_designer": waiting, "certified": sealed, "conductor": for_conductor,
            "later": ahead, "phase": phased, "unvetted": unvetted}


# ---- the owner's one view (design/specs/2026-11-23-owner-one-view/boundary.md) ------------------------------------
# A shared view is fresh while it is younger than this. Danger: a reader would show rows of a build that stopped.
# Evidence: Maturation Now builds on change and falls back to every 15 min (moved from 60 s / 300 s on 2026-12-07,
# RIMMANDRAKE_CUT_IDLE_UPKEEP_CPU_TICKS_RECOMPUTE_UNCHANGED_FACTS), and the deadman floor on view.json is 45 min.
VIEW_FRESH_S = 2700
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


def ours(needs, items, now):
    """-> [{"item", "q", "age"}]: what he answered and is now ours to do (needs_you's "answered"), oldest first."""
    rows = []
    for x in (needs or {}).get("answered") or []:
        it = (items or {}).get(x["item"])
        t = _epoch(getattr(it, "created_at", None)) if it is not None else None
        rows.append({"item": x["item"], "q": x["q"], "age": _days(t, now), "_t": t if t is not None else 9e18})
    rows.sort(key=lambda r: (r["_t"], r["item"]))
    return [{k: v for k, v in r.items() if k != "_t"} for r in rows]


def _clip(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def home_line(home):
    """'not filed anywhere: N (source n, ...; UNMEASURED: ...)', or UNMEASURED, never 0, when nothing could be read."""
    if not isinstance(home, dict):
        return "not filed anywhere: %s (no reading yet)" % UNM
    n = home.get("no_home")
    parts = ["%s %d" % kv for kv in (home.get("by_source") or {}).items()]
    unm = list(home.get("unmeasured") or [])
    tail = "; ".join(x for x in (", ".join(parts), ("%s: %s" % (UNM, ", ".join(unm))) if unm else "") if x)
    return "not filed anywhere: %s%s" % (UNM if n is None else n, (" (%s)" % tail) if tail else "")


PHASE_TITLE = "Waits for a phase, a hold he lifts or his word (integration, faction work, held mods, his not-for-now)"
# Minutes in digits or in words: "about ten minutes of his hands" (DDRIVE_NVME_REPAIR_RESEAT_NEXT_SITTING) said its minutes
# and the page printed "minutes: not stated" (2026-12-04).
NUM_WORDS = r"(?:one|two|three|four|five|ten|fifteen|twenty|thirty|forty|forty-five|sixty|ninety)"
MIN_RX = re.compile(r"\b(?:\d{1,3}(?:-\d{1,3})?|%s) ?min(?:ute)?s?\b" % NUM_WORDS, re.I)


def minutes_note(q):
    """A line of his asks one act and says its minutes; one that does not say them says so ("" when it does), never a guess."""
    return "" if MIN_RX.search(str(q or "")) else " (minutes: not stated)"


def one_view(his, ours_rows, home, fmt="md", phase=None):
    """-> the block MATURATION_NOW shows (one-view-shows-his-ours-and-the-count): his rows, our rows oldest first with their
    age, and the count of needs not filed anywhere beside them. fmt "md": Markdown lines joined by newlines; "html": one
    line of HTML with no blank line in it (Typora)."""
    import html as H
    his, ours_rows = list(his or []), list(ours_rows or [])
    pn = None if phase is None else len(phase)
    hl = home_line(home)
    if fmt == "html":
        e = H.escape
        rows = "".join("<div>• %s <span style=\"color:#98a1af;font-size:11px\">%s%s</span>%s</div>" % (e(" ".join(str(x["q"]).split())[:130]), e(x["item"]), e((", asked %s ago" % x["age"]) if x.get("age") and x["age"] != UNM else ""), e(minutes_note(x["q"])))  # cut-ok: compact dashboard display of the saved question
                       for x in his) or "<div>Nothing waits on you.</div>"
        tail = ""
        if ours_rows:
            tail = ('<div style="color:#98a1af;font-size:12px;margin-top:6px">%d you answered; the next move is ours, '
                    'oldest first: %s</div>' % (len(ours_rows), e(", ".join("%s (%s)" % (x["item"], x.get("age") or UNM)
                                                                           for x in ours_rows))))
        if pn is not None:
            tail += '<div style="color:#98a1af;font-size:12px;margin-top:6px">%s (%d): no act of yours clears these today</div>' % (PHASE_TITLE, pn)
        return ('<div style="font-weight:bold">NEEDS YOU, %d</div>%s%s<div style="font-size:12px;margin-top:6px">%s</div>'
                % (len(his), rows, tail, e(hl)))
    out = ["**Needs you (%d)** · %s" % (len(his), hl), ""]
    out += ["- %s (`%s`)%s%s" % (_clip(x["q"], 200), x["item"], minutes_note(x["q"]),
                                 (", asked %s ago" % x["age"]) if x.get("age") and x["age"] != UNM else "")
            for x in his] or ["- Nothing waits on you."]
    if pn is not None:
        out += ["", "**%s (%d)**: no act of yours clears these today" % (PHASE_TITLE, pn)]
        word = [x for x in phase if isinstance(x, dict) and x.get("kind") == "word"]
        out += [""] * bool(word) + ["- %s (`%s`)" % (_clip(x.get("q"), 160), x.get("item")) for x in word]
        if word and pn > len(word):
            out += ["- %d more wait for the integration phase, faction work or a held mod" % (pn - len(word))]
    if ours_rows:
        out += ["", "**You answered; the next move is ours (%d, oldest first)**" % len(ours_rows), ""]
        out += ["- %s (`%s`), %s" % (_clip(x["q"], 160), x["item"], x.get("age") or UNM)
                for x in ours_rows]
    return "\n".join(out)


def view_dir(create=True):
    d = os.environ.get("RM_OWNER_VIEW_DIR")
    if not d:
        import doorbell
        d = os.path.join(doorbell.state_dir(), "owner_view")
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def view_path(create=True):
    return os.path.join(view_dir(create), "view.json")


def fresh_view(v, now, fresh_s=VIEW_FRESH_S):
    """-> v when it is a view younger than fresh_s, else None."""
    if not isinstance(v, dict) or not isinstance(v.get("at"), (int, float)) or not (0 <= now - v["at"] < fresh_s):
        return None
    return v


def test_refusal(path=None):
    """-> why a write to the shared owner-view files is refused, or None. A test process (test_process.under_test, the
    one definition) never writes the real ones: a selftest builds Maturation Now live, and its view would replace
    the real one. An explicit path or RM_OWNER_VIEW_DIR is a test's own place and is allowed."""
    if path or os.environ.get("RM_OWNER_VIEW_DIR"):
        return None
    import test_process
    return "a test process does not write the shared view (test_process.under_test)" if test_process.under_test() else None


def write_view(his, ours_rows, home, now, path=None, phase=None):
    """The view Maturation Now built (its live promise reads this file). A write that fails is returned, not raised."""
    refused = test_refusal(path)
    if refused:
        return refused
    path = path or view_path()
    try:
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"at": now, "his": his, "ours": ours_rows, "home": home, "phase": phase}, f, indent=1, ensure_ascii=False)
        os.replace(path + ".tmp", path)
        return None
    except OSError as e:
        return "%s: %s" % (type(e).__name__, e)


def read_view(now, path=None, fresh_s=VIEW_FRESH_S):
    """-> the shared view while it is younger than fresh_s, else None."""
    try:
        with open(path or view_path(create=False), encoding="utf-8") as f:
            v = json.load(f)
    except (OSError, ValueError):
        return None
    return fresh_view(v, now, fresh_s)


def misrouted(items, rel):
    """[(item, hold kind)] routed to him by the ledger but held in the run store for a tooling reason."""
    return [(iid, tooling_hold(rel.get(iid)).get("kind")) for iid, it in sorted(items.items())
            if routed(it) and tooling_hold(rel.get(iid)) is not None]


def seat_queue(rel):
    """[(item, hold kind, why)] every tooling hold, whatever the ledger says: the seat's queue. Lift: clear `hold` in the item's store state.json."""
    return [(iid, tooling_hold(rs).get("kind"), tooling_hold(rs).get("why") or "") for iid, rs in sorted(rel.items())
            if tooling_hold(rs) is not None]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--misrouted", action="store_true")
    ap.add_argument("--seat", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, HERE)
    import fleet_mods
    evs, world = fleet_mods.ledger()
    rel = fleet_mods.run_store_states(strict=True)     # a state it cannot read must fail, not drop that item's hold
    if a.seat:
        for iid, kind, why in seat_queue(rel):
            print("%s\t%s\t%s" % (iid, kind, why))
        return 0
    if a.misrouted:
        for iid, kind in misrouted(world.items, rel):
            print("%s\t%s" % (iid, kind))
        return 0
    n = needs_you(world.items, rel, evs=evs, turns=designer_turns())
    print("%d truly his" % n["count"])
    for x in n["lines"]:
        print("%s\t%s" % (x["item"], x["q"]))
    print("%d answered, the next move is ours" % len(n["answered"]))
    for x in n["answered"]:
        print("answered\t%s\t%s" % (x["item"], x["q"]))
    print("%d first touches open, waiting on their Designer pass before the Conductor certifies them" % len(n["awaiting_designer"]))
    for x in n["awaiting_designer"]:
        print("awaiting_designer\t%s" % x["item"])
    print("%d first touches certified by version lock (close them)" % len(n["certified"]))
    for x in n["certified"]:
        print("certified\t%s" % x["item"])
    print("%d first touches awaiting Conductor certification" % len(n["conductor"]))
    for x in n["conductor"]:
        print("conductor\t%s" % x["item"])
    print("%d wait for a phase he opens (integration, faction work; no act of his clears them today)" % len(n["phase"]))
    for x in n["phase"]:
        print("phase\t%s" % x["item"])
    print("%d his later (a date ahead, or behind an unmet prerequisite)" % len(n["later"]))
    for x in n["later"]:
        print("later\t%s\t%s" % (x["item"], x["q"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
