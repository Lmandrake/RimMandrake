#!/usr/bin/env python3
"""rimflow/cli.py — the command surface a seat actually types.

    python3 src/RimMandrake/rimflow/cli.py next --seat BUILD
    python3 -m rimflow.cli next --seat BUILD

WHAT THIS FILE IS AND IS NOT
============================
It is a **thin shell over `model.py` and `priority.py` and nothing else.** Every rule
lives there; every refusal message is written there. This file's whole job is to turn
words a human types into one event dict, hand it to `model.check()`, and — only if that
returns — hand it to `model.append()`.

⛔ **No rule may be re-implemented here.** A permission check written twice is a
permission check that will disagree with itself, and the ledger's own docstring says
why that is the failure this design exists to end. If a refusal is missing, it is
missing from `model.py`.

🔑 **`check()` BEFORE `append()`, always.** `validate()` alone cannot know that an item
is already closed, because that fact lives in the replay and not in the event. `check()`
replays the candidate against current state. `_emit()` below is the only writer, and it
does both, in that order, every time.

🔑 **A refusal is printed VERBATIM and exits non-zero.** Those messages were written to
tell someone what to do instead — "an item that closed cannot be reopened. File a NEW
item and link it with caused_by" — and paraphrasing them into "error: refused" throws
away the only part that helps.

🔴 WHICH SEAT AM I — AND WHY THIS REFUSES RATHER THAN GUESSES
============================================================
`seat` is on every event, it is what every permission check reads, and the ledger is
append-only: an event attributed to the wrong seat is a **permanent lie in a file with
no delete**. So the resolution order is explicit and it ends in a refusal, never in a
default:

    1. RIMFLOW_SEAT          an explicit override, for scripts and tests
    2. --seat SEAT           what the human typed, which beats ambient state
    3. AGENT_SEAT            exported by the Windows Terminal seat profiles
    4. .claude/session_roles/$CLAUDE_SESSION_ID   what set_agent_window.sh recorded
    5. REFUSE

⚠️ Step 4 is deliberately narrow: it consults the role file for **this** session id and
no other. There are ~60 role files in that directory from past sessions, and picking
the newest — the obvious cheap heuristic — would silently sign this seat's events with
whichever window was opened last. A wrong seat is worse than no seat.

WHAT IS NOT MINE
================
⛔ `render` and `reindex` belong to `render.py`, which another agent owns. They are
wired here as thin subcommands that import it if it exists and say so plainly if it
does not. This file must never grow its own renderer — two renderers is two answers.

⚠️ `sweep --transient` LISTS. It never deletes. A heuristic calling someone's working
notes stale is not grounds for destroying them, and the listing is the whole product.
"""
import argparse
import calendar
import datetime
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path

try:                                                    # python3 -m rimflow.cli
    from . import conductor_acts, principal, driver_lock, fulltext, game_lock, host_guard, lease, ledger_landing, model, owner_interaction, priority, probe, reconcile, testpilot_route
except ImportError:                                     # python3 .../rimflow/cli.py
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from rimflow import conductor_acts, principal, driver_lock, fulltext, game_lock, host_guard, lease, ledger_landing, model, owner_interaction, priority, probe, reconcile, testpilot_route   # noqa: F401

PROSE_BUDGET = 2400          # chars of items/<ID>.md that `next` will print, ~600 tokens


# ---------------------------------------------------------------------------
# PATHS
#
# `RIMFLOW_LEDGER` and `RIMFLOW_ITEMS` redirect the whole tool at a throwaway ledger,
# which is how `selftest_cli.py` runs end-to-end with no risk to the real one.
#
# ⚠️ This used to also rebind `model.read.__defaults__` / `model.append.__defaults__`,
# because those functions took `path=EVENTS` as a DEFAULT ARGUMENT — evaluated at
# import, so reassigning `model.EVENTS` redirected nothing and a test that only set the
# global appended to the REAL, append-only ledger. `model.py` now resolves the path at
# call time (2026-08-20), so the rebinding is gone. ⛔ If you ever find yourself
# reaching for `__defaults__` again, the bug is in the callee.
# ---------------------------------------------------------------------------
def _bind_paths():
    led = os.environ.get("RIMFLOW_LEDGER")
    its = os.environ.get("RIMFLOW_ITEMS")
    if led:
        model.EVENTS = led
    if its:
        model.ITEMS = its
        # `model.CLOSED` is computed from `model.ITEMS` once, at import — rebinding
        # ITEMS alone leaves CLOSED pointed at the REAL repo's items/closed/. Without
        # this, a test driving `close`/`drop`/`supersede` (which now move prose via
        # `_move_prose_to_closed`) would move its own scratch files into production.
        model.CLOSED = os.path.join(its, "closed")


_CLOCK_NOTES = []               # clock_times' note for a principal's write (main): the first note/file/close event takes it
_LAST_DIE = []                  # the newest die() message, for a door's closing REFUSED line (_say_shadow)


def die(msg, code=2):
    sys.stderr.write(msg.rstrip() + "\n")
    _LAST_DIE[:] = [msg]
    raise SystemExit(code)


# ---------------------------------------------------------------------------
# SEAT
# ---------------------------------------------------------------------------
def _role_file_seat():
    sid = os.environ.get("CLAUDE_SESSION_ID")
    if not sid:
        return None
    path = os.path.join(model.ROOT, ".claude", "session_roles", sid)
    try:
        with open(path, encoding="utf-8") as fh:
            words = fh.read().replace("-", " ").split()
    except OSError:
        return None
    for w in words:                      # the file reads "AGENT BUILD"
        if w.upper() in model.SEATS:
            return w.upper()
    return None


def resolve_seat(explicit, required=True):
    """-> the ambient seat, in the documented order.

    ⚠️ `required=False` answers None instead of refusing when NOTHING names a seat, and
    exists for exactly one caller: `--owner-said`, where his verbatim words are the
    authorization and the seat is therefore already decided. A seat that IS named is
    still validated on that path — a typo silently discarded is its own defect — which
    is why this is a flag on the one resolver rather than a second copy of the order.
    """
    for src, val in (("RIMFLOW_SEAT", os.environ.get("RIMFLOW_SEAT")),
                     ("--seat", explicit),
                     ("AGENT_SEAT", os.environ.get("AGENT_SEAT")),
                     ("session role file", _role_file_seat())):
        if not val:
            continue
        val = model.canonical(val.strip().upper())     # "CONDUCTOR" is BENCH's display name
        if val not in model.SEATS:
            die("%s says the seat is %r, which is not one of %s."
                % (src, val, ", ".join(model.SEATS)))
        return val
    if not required:
        return None
    die("REFUSED: I cannot tell which seat I am, and I will not guess.\n"
        "  `seat` is on every event, every permission check reads it, and the ledger "
        "is append-only —\n"
        "  a wrong seat is a permanent lie in a file with no delete.\n"
        "  Fix it with ONE of:\n"
        "    rimflow <verb> --seat BUILD\n"
        "    export RIMFLOW_SEAT=BUILD\n"
        "    ./src/RimMandrake/Utils/set_agent_window.sh BUILD   (then reopen the tab)")


# ---------------------------------------------------------------------------
# LEDGER ACCESS
# ---------------------------------------------------------------------------
def load():
    """-> (events, world). Read once; every command needs both."""
    try:
        # 🔴 NO PATH. `model.read()` merges the frozen events.jsonl with every per-seat
        # shard; `model.read(model.EVENTS)` would read the HISTORY ONLY and every
        # command would be blind to everything written since the sharding cutover.
        evs = model.read()
    except model.LedgerError as e:
        die(str(e))
    w = model.replay(evs)               # non-strict: mistakes already in the file stand
    return evs, w


def _state_root(events_path):
    """-> the `infrastructure/state`-equivalent root for the ledger IN USE.

    🔴 DERIVED BY SHAPE, NOT BY COUNTING TWO DIRNAMES. This used to be a flat
    `dirname(dirname(EVENTS))`, which is right for the real layout
    (`…/infrastructure/state/ledger/events.jsonl`) and WRONG for the throwaway one
    `selftest_cli.py` builds (`<repo>/.rimflow_selftest_cli/events.jsonl`, one level
    shallower). So every write the CLI selftest performed rendered its SYNTHETIC queue
    views into `<repo>/queue/` and `<repo>/derived/queue_preview/` — untracked, not
    gitignored, sitting at the top of the repo where a careless `git add` would sweep
    them in. Measured 2026-09-03: four such files, rewritten on every run.
    """
    d = os.path.dirname(os.path.abspath(events_path))
    return os.path.dirname(d) if os.path.basename(d) == "ledger" else d


def _stamp_owner_and_override(ev):
    """Stamp `ownerSaid` / `override` onto an event that has just passed `check()`.

    Split out of `_emit` (2026-09-03) because it is the one part of the writer that
    touches no disk: given a model state it is a pure transform of the event dict, so
    it can be exercised without a ledger. Mutates and returns `ev`.
    """
    # 🔴 The OWNER overrode a seat rule (2026-08-22 ruling — see `model._may`).
    # STAMP it before appending and WARN on stderr: he asked to be able to
    # override, and to be told when he did. Silent power is the failure mode here,
    # not the override itself. `check()` deep-copies the event, so the notice comes
    # back on the module, not on `ev`.
    said = getattr(model, "OWNER_SAID", "")
    if said:
        ev["ownerSaid"] = said
        sys.stderr.write(
            "✅ Acting as OWNER on his instruction, recorded on the event:\n"
            "     “%s”\n" % said)
    for attr, field in (("BY_CARD", "byCard"), ("PER_RULING", "perRuling"),
                        ("AGENT_WHY", "why"), ("BY_CARD_FULL", "card")):
        val = getattr(model, attr, "")
        if val and field not in ev:
            ev[field] = val
    if model.OVERRIDE_NOTICES:
        # ⚠️ NEVER CLOBBER an override the caller already stamped. `cmd_bridge`
        # sets one for an owner handover or a forced take; a permission bypass
        # found here is a SECOND fact about the same event, and dropping either
        # is exactly the silent-loss this field exists to prevent.
        prior = ev.get("override")
        ev["override"] = ("%s; %s" % (prior, model.OVERRIDE_NOTICES[0])
                          if prior else model.OVERRIDE_NOTICES[0])
        sys.stderr.write(
            "⚠️  OWNER OVERRIDE — the rule bypassed was: %s\n"
            "    Allowed because you are the OWNER, and recorded on the event as "
            "`override` so the ledger shows you crossed a seat boundary on purpose.\n"
            % model.OVERRIDE_NOTICES[0])
    # Seat OWNER is his authority; `ranBy` says whose hands were on it, so his clock and any count of what he did can
    # tell (owner_interaction.is_his_act). Absent when he ran it himself.
    # A relay flag he typed at his own terminal (no agent hands, a controlling terminal) is still his act: `hisHands`
    # says so (OWNER_RELAY_FIX_OWN_TERMINAL_UNCOUNTED). A headless timer using the same flags has no terminal.
    if ev.get("seat") == "OWNER" or str(ev.get("override") or "").startswith("the OWNER "):
        hands = owner_interaction.agent_hands(_role_file_seat())
        if hands and not ev.get("ranBy"):
            ev["ranBy"] = hands
        elif (not hands and not ev.get("ranBy") and not ev.get("role_unit")
              and any(ev.get(f) for f in owner_interaction.RELAY_FIELDS) and owner_interaction.own_terminal()):
            ev[owner_interaction.HIS_HANDS] = True
    return ev


ROLE_UNIT_RE = re.compile(r"[A-Za-z0-9_.@:-]{1,96}")


def _stamp_role_unit(ev):
    """Stamp `role_unit` from RM_ROLE_UNIT (set by role_launch on every headless role run).

    V3_HEALTH_BUILD_DAILY_PULSE_DAY_ONE step 1: the v3 health trace counts a role's outputs by
    this stamp. Unset or empty -> the event is untouched (byte-identical to before). A malformed
    value is refused LOUDLY: a silently dropped stamp would read as "role wrote nothing"."""
    unit = os.environ.get("RM_ROLE_UNIT", "")
    if not unit:
        return
    if not ROLE_UNIT_RE.fullmatch(unit):
        die("RM_ROLE_UNIT=%r is not a systemd unit name (letters, digits, _.@:- , at most 96); "
            "refusing to write an event with a garbled role stamp" % unit)
    ev["role_unit"] = unit


SESSION_RE = re.compile(r"[A-Za-z0-9_-]{1,80}")
SESSION_VERBS = ("claim", "start")


def _stamp_session(ev, env=None):
    """Stamp `session` on a claim/start from CLAUDE_CODE_SESSION_ID (WRAPUP_CLAIMS_FIX_ROBOT_BLAMED_ON_WINDOW): the
    wrap-up attributes a window's still-doing claims by the session that wrote them, not by the seat key it shares
    with the Conductor's helpers. Never stamped when the id is unset or malformed: an unstamped event falls back to the
    census's legacy seat rule. -> ev."""
    env = os.environ if env is None else env
    sid = (env.get("CLAUDE_CODE_SESSION_ID") or "").strip()
    if ev.get("event") in SESSION_VERBS and SESSION_RE.fullmatch(sid) and not ev.get("session"):
        ev["session"] = sid
    return ev


def _split_card(ev):
    """A stamped card too big for one ledger line (a four-question card is ~4.8 KB; RIMMANDRAKE_SPLIT_CARD_STAMP_FOUR_
    QUESTIONS_OVERFLOW_LEDGER_LINE) is split: `ev` keeps the first question, and each other question rides its own
    `note` on the same item, every event carrying its question, picked description, his words and the other labels.
    Mutates `ev`. -> (the whole card or None when not split, the continuation events)."""
    card = ev.get("card")
    qs = card.get("questions") if isinstance(card, dict) else None
    if not qs or len(qs) < 2 or not ev.get("id"):
        return None, []
    if _line_probe(ev) < model.PIPE_BUF - 256:     # prose spills to a side file; only the rest must fit
        return None, []
    ev["card"] = dict(card, questions=qs[:1])
    parts = _by_card_parts(ev.get("byCard"), qs)
    rest = []
    for i, q in enumerate(qs[1:], 2):
        extra = {k: ev[k] for k in ("seat", "id", "byCard", "perRuling", "why", "ownerSaid", "role_unit", "ts") if k in ev}
        extra.update(event="note", text="card question %d of %d, split from the %s that stamped it (a card over one "
                     "ledger line is one event per question)" % (i, len(qs), ev.get("event")),
                     card=dict(card, questions=[q]))
        if parts and parts[i - 1]:
            extra["byCard"] = parts[i - 1]
        rest.append(extra)
    if parts:       # the first event keeps its own part and every part no question took
        ev["byCard"] = parts[0]
    return card, rest


def _by_card_parts(by_card, qs):
    """-> [the --by-card text of each question], or None when the text cannot be split so that each question takes
    its own part (then every event keeps the whole text, as before). A card split over N events wrote the whole relay N
    times, so each answer stood N times on the ledger (the Conductor's count, 2026-12-14; item
    RIMMANDRAKE_CAPTURE_HIS_TYPED_WORDS_BY_A_PROGRAM_AT_ONCE_2). Each 'question → answer' pair goes to the question
    whose header or words it names, or whose picked answer it relays; a pair no question takes stays on the first."""
    if not isinstance(by_card, str) or not by_card.strip():
        return None
    import card_capture
    pairs = card_capture._pairs(by_card)
    if len(pairs) < 2:
        return None
    got = [[] for _ in qs]
    for qtext, answer in pairs:
        best, score = None, 0
        for n, q in enumerate(qs):
            s = 0
            if qtext.strip() and card_capture.norm(qtext) == card_capture.norm(q.get("header")):
                s = 100
            elif qtext.strip():
                s = len(card_capture._words(qtext) & card_capture._words(q.get("question", "") + " " + q.get("header", "")))
            if s and card_capture._answer_hits(q, answer):
                s += 10
            if s > score:
                best, score = n, s
        text = ("%s → %s" % (qtext.strip(), answer.strip())) if qtext.strip() else answer.strip()
        got[0 if best is None else best].append(text)
    if not all(got):
        return None
    return ["; ".join(g) for g in got]


CARD_FIT_FIELDS = ("his_words", "answer", "question")   # never a picked description: the brief and close gates read those


def _line_probe(ev):
    """-> the bytes `ev` takes on one ledger line once model.append spills its prose fields to their heads."""
    probe = dict(ev)
    for k in model.SPILL_FIELDS:
        if isinstance(probe.get(k), str):
            probe[k] = probe[k][:model.SPILL_KEEP]
    if ev.get("event") == "implemented" and ev.get("criteria"):
        # Criterion text can spill at append, so keep the same budget for deciding whether to split a card.
        probe["criteria"] = [dict(c, text=c["text"][:model.CRITERION_TEXT_MAX]) if isinstance(c.get("text"), str) else c
                             for c in ev["criteria"]]
    return len(json.dumps(probe, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def _fit_card(ev):
    """A card question still too big for one ledger line after `_split_card` (his 1.7 KB typed answer, stored as both
    `answer` and `his_words`, and in a bare --by-card's summary: refused four times on 2026-11-19,
    RIMMANDRAKE_FIX_CARD_STAMP_OVER_LEDGER_LINE_LIMIT) keeps each long text whole in a side file: the largest of its
    question, answer and his words, then the byCard summary, become their head plus a pointer (fulltext.fit) until the
    line fits. The item prose still gets the whole card (`_write_one`). Mutates `ev`. -> ev."""
    card = ev.get("card")
    if not isinstance(card, dict) or _line_probe(ev) < model.PIPE_BUF - 256:
        return ev
    import fulltext
    card = ev["card"] = dict(card, questions=[dict(q) for q in card.get("questions") or []])
    texts = sorted(((len(q[k].encode("utf-8")), i, k) for i, q in enumerate(card["questions"])
                    for k in CARD_FIT_FIELDS if isinstance(q.get(k), str) and len(q[k]) > model.SPILL_KEEP), reverse=True)
    for _n, i, k in texts:
        card["questions"][i][k] = fulltext.fit(card["questions"][i][k], model.SPILL_KEEP)
        if _line_probe(ev) < model.PIPE_BUF - 256:
            return ev
    if isinstance(ev.get("byCard"), str) and len(ev["byCard"]) > model.SPILL_KEEP:
        ev["byCard"] = fulltext.fit(ev["byCard"], model.SPILL_KEEP)
    return ev


def _write_one(ev):
    """check() then append() ONE event, no rendering. `_emit`'s core, split out (step 3)
    so a lease group — `lease` + `claim` + `start` — can land as several checked writes
    under one dispatcher lock and re-render once. -> the event as written."""
    ev = {k: v for k, v in ev.items() if v is not None and v != "" and v is not False}
    _stamp_role_unit(ev)
    _stamp_session(ev)
    if _CLOCK_NOTES and ev.get("event") in ("note", "file", "close"):
        ev.setdefault("form_notes", []).extend(_CLOCK_NOTES)
        del _CLOCK_NOTES[:]
    try:
        model.check(ev, _replay_now())
        _stamp_owner_and_override(ev)
        full = ev.get("card")
        whole, rest = _split_card(ev)
        for e in [ev] + rest:
            _fit_card(e)
        if whole is None and isinstance(full, dict) and ev.get("card") is not full:
            whole = full                # fitted, not split: the prose below still records it whole
        # 🔴 NO PATH: the event goes to THIS SEAT'S shard, `<ledger>/events/<SEAT>.
        # jsonl`, so BENCH and FOUNDRY never append to the same git-tracked file and
        # can never conflict in one on rebase. See `model.SHARD_DIR`.
        model.append(ev)
        for extra in rest:
            model.check(extra, _replay_now())
            model.append(extra)
    except model.LedgerError as e:
        die(str(e))                     # verbatim, non-zero — see the module docstring
    if whole is not None:
        ev = dict(ev, card=whole)       # the prose below records the card whole, whichever events carried it
    if isinstance(ev.get("card"), dict) and ev.get("event") in ("file", "note") and ev.get("id") \
            and getattr(model.replay(model.read()).items.get(ev["id"]), "state", None) not in model.TERMINAL:
        # (a closed item gets no live prose: items/*.md is the live set)
        # the card's whole text into the item's prose (RIMMANDRAKE_RECORD_CARD_OPTION_TEXT_LABEL_LOST_THE_ART)
        import card_capture
        wrote = card_capture.append_prose(model.ITEMS, ev["id"], ev["card"], ev["event"], ev.get("seat", "?"))
        if wrote:
            ledger_landing.wrote(wrote)
            print("items/%s.md: added \"%s\" (--publish lands it with the shard)" % (ev["id"], card_capture.HEADING[3:]))
    return ev


def _emit(ev, world=None, quiet=False):
    """check() then append(). The ONLY writer in this file.

    🔴 THE CANDIDATE IS CHECKED AGAINST THE LEDGER AS IT STANDS NOW, NEVER AGAINST THE
    CALLER'S SNAPSHOT. Every command opens with `load()` and then spends real time
    before it writes — `next` shells out to the probe, `file` reads prose and runs
    `_replaces`, `show` runs `git log` — while BENCH, FOUNDRY and their subagents all
    drive this same CLI. Handing `check()` that snapshot meant another window's
    `close`, `drop`, `claim` or `file` landing in the gap was INVISIBLE to the one
    guard written to catch it: `_transition`'s terminal gate and `_apply_file`'s
    duplicate-id gate both passed against a world that predated the other write, and
    the resulting event went into an append-only file where non-strict replay can only
    collect it into `world.errors` forever. The module docstring has always promised
    that `check()` "replays the candidate against current state"; it now does.

    ⚠️ This does NOT make check-then-append atomic — that needs the `flock` held across
    both, which is `model.py`'s to give. It collapses the window from "however long the
    command took" down to "one replay", which is the same trade `_bridge_take` makes
    against the same race, for the same stated reason.

    ⛔ `world` is accepted and DELIBERATELY NOT CONSULTED. Do not tidy it back into
    `model.check(ev, world)` — the parameter is not the defect, trusting it was. It
    stays because every call site reads better for naming the world it decided from,
    and because several callers go on to use that world for their own output.
    """
    # 🔑 `v is not False`, NOT `v not in (None, "", False)`. `0 == False` in Python, so
    # the old tuple test also stripped an integer 0 — a measured zero would have
    # vanished from the event with nothing said, which is the silent-drop shape this
    # whole system refuses at every other boundary. None and "" still go: `_apply_file`
    # depends on the strip (see its `or`-not-`get`-default comment) so that a
    # present-but-null key can never reach the projection.
    ev = _write_one(ev)
    if not quiet:
        print("%s %s%s" % (ev["event"], ev.get("id", ""),
                           "" if ev.get("id") else "(" + str(ev.get("state", "")) + ")"))
    _rerender_queue_views()
    return ev


def cmd_queue(args, seat):
    """`rimflow queue [SEAT]` — RENDER, THEN READ (git plan §2.4, Phase 4, 2026-10-02).

    `queue/BENCH.md` and `queue/FOUNDRY.md` are no longer tracked: they are a gitignored
    cache of the ledger, re-rendered on every rimflow write in THIS clone but not when a
    pull brings in another window's events. So nothing reads them without rendering
    first, and this verb is how a person or an agent does that.
    """
    if getattr(args, "acceptance", False):
        return _print_acceptance(args, seat)
    which = model.canonical((args.which or seat or "").upper())     # `queue CONDUCTOR` reads BENCH's view
    if getattr(args, "owed", False):    # the owed view: short, read first at every wake (owed.py)
        evs, w = load()
        try:
            from . import conductor_stops as _cs
        except ImportError:
            import conductor_stops as _cs
        holds = _owed().read_holds()        # the store's holds: a wait or block naming one it lacks reads STALE HOLD
        print("\n".join(_owed().view(w, which, show_all=args.all, stops=_cs.load(), asks=_cs.asks(evs, w), holds=holds,
                                      mods=_owed().known_mods(None, holds[0]))))
        if _owed().open_direct(w, which):       # the Conductor's own promises (mine lines): listed until each is closed
            print("\n".join(_owed().direct_block(w, which, runs=_owed().read_live_runs(),
                                                  full_path=_owed().direct_full_path(which))))
        return 0
    try:
        from . import render as _render
    except ImportError:
        from rimflow import render as _render
    if which not in _render.VIEW_SEATS:
        die("`rimflow queue` renders %s; %r is not one of them."
            % (" / ".join(_render.VIEW_SEATS), which))
    _rerender_queue_views()
    path = os.path.join(_state_root(model.EVENTS), "queue", "%s.md" % which)
    if getattr(args, "path", False):
        print(path)
        return 0
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as e:
        die("rendered, but %s could not be read: %s" % (path, e))
    if getattr(args, "full", False):
        sys.stdout.write(text)
        return 0
    ev, w = load()
    sys.stdout.write(compact_queue(text, w, ev, "rimflow queue %s --full" % which))
    return 0


COMPACT_SECTIONS = 25


def compact_queue(text, w, ev, full_cmd, now=None, limit=COMPACT_SECTIONS):
    """The default `rimflow queue` view: the rendered view's headings, and only the items running now (state doing)
    or touched today (an event on today's Pacific date), at most `limit` of them in the view's own order, each as its
    heading and its state, lease, action and then lines (cut at 240 characters), then one line
    naming what was left out and the --full command. The whole view printed 1,380,514 bytes on 2026-11-18 [measured]
    (item RIMMANDRAKE_ADD_PIPE_QUEUE_VERBS_QUEUE_VIEW_PRINTS_MEGABYTES)."""
    import datetime as _dt
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("America/Los_Angeles")
    except Exception:       # noqa: BLE001  no tz database: today in UTC, said in the footer
        tz = _dt.timezone.utc
    today = _dt.datetime.fromtimestamp(now or time.time(), tz).date()

    def touched_today(it):
        for i in reversed(getattr(it, "history", None) or []):
            ts = (ev[i] if 0 <= i < len(ev) else {}).get("ts") or ""
            try:
                d = _dt.datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=_dt.timezone.utc)
            except ValueError:
                continue
            return d.astimezone(tz).date() == today
        return False
    out, kept, left, sec, keep = [], 0, 0, [], True
    def flush():
        nonlocal kept, left
        if sec:
            if keep and kept < limit:     # the heading and what to do; the rest is in --full
                out.append(sec[0] if len(sec[0]) <= 241 else sec[0][:240] + "…\n")  # cut-ok: terminal display
                out.extend((x if len(x) <= 241 else x[:240] + "…\n") for x in sec[1:]  # cut-ok: terminal display
                           if x.startswith(("state:", "lease:", "action:", "then:")))
                out.append("\n")
                kept += 1
            else:
                left += 1
    for line in text.splitlines(True):
        if line.startswith("## "):
            flush()
            iid = line[3:].split(" ", 1)[0].strip()
            it = w.items.get(iid)
            keep = it is not None and (getattr(it, "state", None) == "doing" or touched_today(it))
            sec = [line]
        elif line.startswith("# "):
            flush()
            sec = []
            out.append(line)
        elif sec:
            sec.append(line)
        else:
            out.append(line)
    flush()
    out.append("\n(compact view: %d item(s) running or touched today shown, %d more left out; the whole view: %s)\n"
               % (kept, left, full_cmd))
    return "".join(out)


def _owed():
    try:
        from . import owed
    except ImportError:
        from rimflow import owed
    return owed


def _rerender_queue_views():
    """Rebuild the queue views beside the ledger IN USE. Best-effort; never raises.

    Render-on-write (owner, 2026-08-27): every mutation rewrites the queue views in
    the same command, so a view can never be staler than the ledger. This replaced
    the 60 s queue_publisher.sh loop and everything that existed to detect its death.
    ~160 ms per event — a render failure must never eat the append that already
    happened, so it warns and moves on.

    Split out of `_emit` (2026-09-03) so the root it publishes into is decided by one
    named function with one test on it, rather than by an expression buried inside the
    only writer in the file.
    """
    try:
        try:
            from . import render as _render
        except ImportError:
            from rimflow import render as _render       # script invocation
        # 🔴 render.QUEUE/DERIVED/PREVIEW bind at import from model.STATE and
        # `_bind_paths()` never touches them — only model.EVENTS/model.ITEMS.
        # Without passing events_path/queue_root explicitly, a redirected
        # RIMFLOW_LEDGER (selftest_cli.py's whole point: "runs end-to-end
        # with no risk to the real one") still renders the REAL queue/*.md
        # from the synthetic test ledger. ⚠️ And getting the ROOT wrong is the
        # same defect wearing a different hat — see `_state_root`.
        state_root = _state_root(model.EVENTS)
        # ⚠️ `events_path=None`, not `model.EVENTS`: render must see the merged ledger
        # (history + every shard), and `render.build(None)` resolves `model.EVENTS` at
        # call time exactly the same way, so a redirected RIMFLOW_LEDGER is still fully
        # sandboxed. The ROOT below is still derived from model.EVENTS — that is the
        # directory question, not the which-files question.
        s = _render.render(events_path=None, overwrite_queues=True,
                           queue_root=os.path.join(state_root, "queue"),
                           out_dir=os.path.join(state_root, "derived", "queue_preview"),
                           quiet=True)
        # quiet=True means render() never prints its own refusal (the census
        # guard against overwriting the queues from a shorter ledger) — _emit
        # ignoring the return value meant that refusal, which render.py's own
        # comments call "the whole safety property of this module", could
        # fire silently: every subsequent write would stop publishing the
        # queue views with nothing said, and both windows would keep reading
        # a frozen file.
        if s.get("refused"):
            sys.stderr.write("🔴 " + s["refused"] + "\n")
    except Exception as e:                                    # noqa: BLE001
        sys.stderr.write("⚠️  queue views not re-rendered (%s) — run "
                         "render.py --overwrite-queues by hand\n" % e)


def git(*args):
    try:
        return subprocess.check_output(("git",) + args, cwd=os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT,
                                       stderr=subprocess.DEVNULL).decode().strip()
    except (subprocess.CalledProcessError, OSError):
        return ""


def head_sha():
    return git("rev-parse", "--short", "HEAD") or None


def _undocumented_work_warning(item_id):
    """-> a one-line warning, or None, for QUEUE_ITEM_FILES_DECAY_1's own gap:
    a commit that finishes an item's work is not required to touch
    items/<ID>.md, so the prose `show` just printed can read as "nothing
    happened here" while real, committed work already exists. Measured
    2026-09-02: BUILDING_THEFT_HAULER_1 and SETTLEMENT_VERBS_WAVE_1 were both
    fully built and committed the night before, then both nearly re-built
    from scratch by a later FOUNDRY pass (and a dedicated triage fork) that
    had no way to tell "done" from "unstarted" except `git log` by hand.

    Heuristic, not a structured item->source-path map (none exists): this
    repo's commit messages near-universally open with "ID: what happened"
    (checked against every commit cited by this session), so a substring
    search for "<item_id>:" across full commit messages finds them without
    needing to know WHERE an item's code lives. A commit body that happens to
    mention a different item this way is the rare false positive this
    advisory accepts — it never blocks anything, only tells `show`'s caller
    to look before assuming.
    """
    out = git("log", "-F", "--grep=%s:" % item_id, "--name-only", "--format=%x01%H")
    if not out:
        return None
    item_file = os.path.relpath(model.item_path(item_id), model.ROOT)
    hits = []
    for rec in out.split("\x01")[1:]:
        lines = [ln for ln in rec.splitlines() if ln.strip()]
        if not lines:
            continue
        sha, files = lines[0], lines[1:]
        hits.append((sha, item_file in files))
    if hits and not any(touched for _, touched in hits):
        shas = ", ".join(sha[:8] for sha, _ in hits[:3])
        more = "" if len(hits) <= 3 else ", +%d more" % (len(hits) - 3)
        return ("%d commit(s) cite %s (%s%s) but NONE touch %s — the prose below "
                "may be stale. `git log --oneline -F --grep=\"%s:\"` before assuming "
                "unstarted." % (len(hits), item_id, shas, more, item_file, item_id))
    return None


# ---------------------------------------------------------------------------
# PROSE
# ---------------------------------------------------------------------------
def read_prose(iid):
    """-> [(section, body)] from the item's prose, in file order. Missing file -> [].

    Resolves through `model.item_path`, so a CLOSED item's prose still reads after
    the 2026-09-19 move into items/closed/ rather than silently reporting none."""
    path = model.item_path(iid)
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return []
    out, name, buf = [], None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if name:
                out.append((name, "\n".join(buf).strip()))
            name, buf = line[3:].strip(), []
        elif name:
            buf.append(line)
    if name:
        out.append((name, "\n".join(buf).strip()))
    return out


def _scalars(it):
    bits = [it.state]
    if it.blocked:
        bits.append("BLOCKED")
    bits.append("row %s" % (it.row if it.row is not None else "-"))
    bits.append("needs %s" % it.needs)
    bits.append("target %s" % (it.target or "v1"))
    if it.this_deployment:
        bits.append("THIS DEPLOYMENT")
    return "  ".join(bits)


def _ctx(args):
    return {"mode": getattr(args, "mode", None) or os.environ.get("RIMFLOW_MODE"),
            "harvest_pending": bool(os.environ.get("RIMFLOW_HARVEST_PENDING"))}


# ---------------------------------------------------------------------------
# next — the command that matters
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# `next --bench` — TRIAGE AS A QUERY, not a fifth agent.
#
# 🔴 THE FIFTH "MANAGER" SEAT WAS REJECTED AND THE REASON IS ON FILE
# (`TRIM_VALIDATION_LAYERS_1`): it could not tell any seat what it took — messaging is
# off and hook-blocked — it only helped while the owner sat in its window, which is what
# BENCH already covers, and it was a fifth doctrine set to keep in sync. The valuable
# half was always the query. This is the query.
#
# ⚠️ SUPERSEDES ITS OWN SPEC. That item asked for "thrashing items (2+ reassignments)".
# Six hours later `facts/distress_signals.md` MEASURED that population and refuted the
# framing: reassignment COUNT is misleading — its top hit had **11 reassignments and
# closed in 1.0 h** — while DIRECTION is the whole signal. Upstream-reassigned items live
# 10.5 h against 1.5 h and close 26.9% against 72.9%. So this implements the measured
# coarse index, not the count.
#
# ⛔ REP AND THE OWNER ONLY, and that is not seniority. Every other thing rimflow prints
# measures the world; this one measures actions seats CHOOSE, so it is the one number
# that can be gamed — and penalising upstream reassignment would teach a seat to absorb
# mis-scoped work rather than hand it back, which is worse and invisible. A seat gets the
# underlying fact ("claimed 33 h, no commit"); it never gets a score to optimise.

BENCH_SEATS = ("BENCH", "OWNER")

# Upstream = a seat saying "this is not what I thought it was". Downstream is the
# conveyor working (0.55× — protective), so only these pairs count.
_UPSTREAM = {("CHECK", "BUILD"), ("CHECK", "DECIDE"), ("BUILD", "DECIDE")}


def _p90_by_kind(w, evs):
    """-> {kind: p90 hours} computed from items that CLOSED, at run time.

    🔑 `distress_signals.md` is explicit that these must NOT be hard-coded: they vary 7×
    across kinds (a ruling at 20 h is in trouble; a check at 40 h is normal) and
    hard-coding "guarantees they are wrong within a fortnight".
    """
    from collections import defaultdict
    lives = defaultdict(list)
    for it in w.items.values():
        if it.state != "done" or not it.created_at or not it.history:
            continue
        # closed when it reached done: a verify run after that is no part of its life
        last = next((evs[i].get("ts") for i in it.history if evs[i].get("event") == "close"), None) \
            or max((p.get("ts") or "" for p in it.passed), default=None)
        if not last:
            continue
        # ⚠️ Either stamp being unreadable poisons the p90 for a whole KIND, which then
        # scores every item of that kind. `_epoch`'s 0.0 is 1970: an unreadable
        # `created_at` alone yields a ~495,000 h "life" that sails past the `h >= 0`
        # guard and lands in the percentile.
        e_last, e_made = _epoch(last), _epoch(it.created_at)
        if not e_last or not e_made:
            continue
        h = (e_last - e_made) / 3600.0
        if h >= 0:
            lives[it.kind or "task"].append(h)
    out = {}
    for kind, xs in lives.items():
        xs.sort()
        out[kind] = xs[min(len(xs) - 1, int(round(0.9 * (len(xs) - 1))))]
    return out


def _epoch(ts):
    import calendar, time
    try:
        return calendar.timegm(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        return 0.0


def _age_hours(ts, now):
    """Hours between `ts` and `now`, or None if the stamp is unreadable.

    🔴 NEVER SUBTRACT `_epoch` DIRECTLY IN A SCORE. Its failure value is 0.0, which is
    1970, so one malformed `ts` anywhere in the ledger became an age of ~495,000 h and
    forced a distress score onto whichever item owned it — silently reordering the
    queue with nothing on screen to say why. Every age used for scoring goes through
    here, and callers treat None as "no evidence", exactly as `_idle_seconds` does.
    """
    e = _epoch(ts)
    if not e:
        return None
    return (now - e) / 3600.0


def _upstream_reassigns(it, evs):
    """-> how many times this item was handed BACK up the conveyor.

    ⚠️ `reassign` records no `from` — 0 of 73 events carry one, and
    `facts/distress_signals.md` names that as the one line that would sharpen the whole
    index. Until it does, DIRECTION is INFERRED from the previous owner, and an item
    whose first event is a reassign has no previous owner to infer from and scores zero.

    🔑 Direction is the whole signal, not the COUNT of reassignments: the fact file's
    top thrashing item had 11 reassignments and closed in 1.0 h, while upstream-
    reassigned items live 10.5 h against 1.5 h. Split out of `_distress` (2026-09-03)
    because it is the one part of the score with a real inference in it.
    """
    up, prev = 0, None
    for i in it.history:
        ev = evs[i]
        if ev.get("verb") == "reassign" or ev.get("event") == "reassign":
            to_ = ev.get("to") or ev.get("for")
            if prev and (prev, to_) in _UPSTREAM:
                up += 1
            prev = to_ or prev
        elif ev.get("for") or ev.get("seat"):
            prev = ev.get("for") or prev
    return up


def _notes_since_last_commit(it, evs):
    """-> (notes written since the last commit, commits ever). Talk without work.

    🔑 The note counter RESETS on every event carrying a `sha`, which is what makes
    "2 notes and no commit since" mean something and "2 notes over a month of commits"
    mean nothing. Both numbers are returned because `_distress` reads the second one
    too — a `doing` item with no commit at all is a separate signal.
    """
    notes = commits = 0
    for i in it.history:
        ev = evs[i]
        if ev.get("event") == "note" or ev.get("verb") == "note":
            notes += 1
        if ev.get("sha"):
            notes, commits = 0, commits + 1
    return notes, commits


def _distress(it, evs, p90, now):
    """-> (score, [reasons]) on the measured coarse index. ≥3 is the believe-it line."""
    score, why = 0, []

    if it.blocked:
        age = _age_hours(_last_ts(it, evs, "block"), now)
        if age is not None and age > 24:
            score += 3
            why.append("blocked %.0f h, unresolved" % age)
        else:
            score += 1
            why.append("blocked")

    if it.needs == "owner":
        score += 2
        why.append("needs the owner (4.26×)")
    elif it.needs in ("game-up", "bridge", "harvest", "deploy"):
        score += 1
        why.append("needs %s" % it.needs)

    up = _upstream_reassigns(it, evs)
    if up:
        score += 2 * up
        why.append("%d upstream reassign%s (2.28×)" % (up, "" if up == 1 else "es"))

    if it.created_at:
        age = _age_hours(it.created_at, now)
        line = p90.get(it.kind or "task")
        if line and age is not None and age > line:
            score += 2
            why.append("%.0f h old, p90 for a %s is %.0f h" % (age, it.kind or "task", line))

    notes, commits = _notes_since_last_commit(it, evs)
    if notes >= 2:
        score += 2
        why.append("%d notes since the last commit — talk without work (3.20×)" % notes)

    if it.state == "doing":
        claimed = _last_ts(it, evs, "claim", "start")
        if claimed and not commits:
            age = _age_hours(claimed, now)
            if age is not None and age > 24:
                score += 2
                why.append("claimed %.0f h ago, no commit since" % age)

    if any(evs[i].get("ownerSaid") or evs[i].get("override") for i in it.history):
        score += 1
        why.append("the owner had to intervene")

    return score, why


def _last_ts(it, evs, *verbs):
    for i in reversed(it.history):
        ev = evs[i]
        if (ev.get("verb") in verbs) or (ev.get("event") in verbs):
            return ev.get("ts")
    return it.created_at


def cmd_bench(args, seat):
    """The BENCH scan as a query. Both halves, always — he should never have to
    remember which phrase gets which."""
    if seat not in BENCH_SEATS:
        die("`next --bench` is BENCH's and the owner's, and that is not seniority.\n"
            "  It scores actions SEATS CHOOSE, so it is the one metric that can be\n"
            "  gamed — penalising upstream reassignment would teach a seat to absorb\n"
            "  mis-scoped work rather than hand it back. You get the underlying fact\n"
            "  (`rimflow why <ID>`), never the score. facts/distress_signals.md.")
    evs, w = load()
    import time
    now = time.time()
    p90 = _p90_by_kind(w, evs)
    # 🔴 `in (None, target)`, EXACTLY AS `priority.rank()` FILTERS. This read
    # `i.target == args.target`, and a spawned item carries `target = None` — `_apply`'s
    # spawn branch never sets one — so every item born of a finding was missing from ALL
    # FOUR sections of the triage: the per-seat counts, RIPE, IN TROUBLE and NEEDS HIM.
    # ⚠️ The two filters disagreeing is the failure: `next` would offer an item that the
    # board the owner reads insisted did not exist, and neither screen would say so.
    open_ = [i for i in w.open_items()
             if not args.target or i.target in (None, args.target)]

    print("(game %s, bridge %s)  %d open" % (w.game, w.bridge_holder or "free", len(open_)))

    per = {}
    for it in open_:
        per.setdefault(it.owner or "unassigned", []).append(it)
    print("")
    for who in sorted(per):
        rows = per[who]
        game = sum(1 for i in rows if i.needs in ("game-up", "bridge", "harvest", "deploy"))
        him = sum(1 for i in rows if i.needs == "owner")
        print("%-11s %2d open   %2d need the game   %2d need him"
              % (who, len(rows), game, him))

    ripe = [i for i in open_
            if not priority.block_holds(w, i, model.epoch_now()) and i.needs == "offline"
            and i.state in ("proposed", "ready")]
    print("\nRIPE — unblocked, offline, would move the moment someone took it: %d" % len(ripe))
    for it in ripe[:10]:
        print("  %-44s %-9s %s" % (it.id[:44], it.owner or "unassigned", (it.title or "")[:60]))
    if len(ripe) > 10:
        print("  ... +%d more" % (len(ripe) - 10))

    scored = []
    for it in open_:
        sc, why = _distress(it, evs, p90, now)
        if sc >= 3:
            scored.append((sc, it, why))
    scored.sort(key=lambda r: -r[0])
    # ⛔ Never more than five, ranked. A longer list is a dump, and a dump is what the
    # briefing exists instead of.
    print("\nIN TROUBLE — coarse index ≥3 (31% recall, 42.9% precision, 5.22× lift).")
    print("🔑 When it fires, believe it. When it does not, that is NOT safety.")
    for sc, it, why in scored[:5]:
        print("  [%d] %-40s %s" % (sc, it.id[:40], (it.title or "")[:52]))
        print("      %s" % "; ".join(why))
    if not scored:
        print("  nothing scores ≥3.")

    ended = [f for f in priority.block_frontier(w) if f[0] in open_]
    print("\nBLOCKERS ENDED (the block may be stale; a seat decides): %d" % len(ended))
    for f in ended[:8]:
        print("  " + priority.frontier_line(*f))
    more = priority.frontier_overflow(ended, 8)
    if more:
        print("  " + more)
    diag = [(i, d) for i in open_ for d in priority.block_diagnostics(w, i)]
    if diag:
        print("  BLOCK DIAGNOSTICS (merged histories; nothing refused): %d" % len(diag))
        for i, d in diag:
            print("    %s: %s" % (i.id, d))

    needs_him = [i for i in open_ if i.needs == "owner"]
    print("\nNEEDS HIM — %d" % len(needs_him))
    for it in needs_him[:8]:
        print("  %-44s %s" % (it.id[:44], (it.title or "")[:60]))
    if len(needs_him) > 8:
        print("  ... +%d more" % (len(needs_him) - 8))
    print("\n⚠️  Every item above gets TWO clauses when you relay it — DO: and DON'T:.")
    print("    The DON'T clause is the half that decides, and the half easy to leave out.")
    return 0


def _draining(seat):
    """Why this window is draining for a restart, or None. Readable or not, `next` still works: this never stops a seat.
    A drain binds the real ledger's work only: on a test ledger (`RIMFLOW_LEDGER` outside this checkout's ledger, as
    model._clock reads it) a selftest run inside a draining window leases its own fixtures. Without this, the BENCH
    `next` of selftest_lease.py read DRAINING inside the Conductor window during its restart and went red at the
    ./publish door (RIMMANDRAKE_STEADY_LEASE_CLAIM_TEST_FLAKED_AT_PUBLISH_DOOR_TONIGHT)."""
    led = os.environ.get("RIMFLOW_LEDGER")
    if led and not os.path.realpath(led).startswith(model.REAL_LEDGER + os.sep):
        return None
    try:
        import seat_restart as SR
        pid = SR.doorbell.claude_ancestor()
        sf = SR.session_file(pid) if pid else None
        return SR.drain_of(seat, (sf or {}).get("sessionId"))
    except Exception:  # noqa: BLE001
        return None


def _other_seats_read(seat):
    """The window's own seat when it differs from the seat `next` was asked about, else None. A Conductor reading
    FOUNDRY's next item must not lease FOUNDRY's work (found 2026-11-01: the read took a lease as a side effect).
    --seat names the view; the lease belongs to the window. RIMFLOW_SEAT is the scripts' explicit override and acts."""
    if os.environ.get("RIMFLOW_SEAT"):
        return None
    home = os.environ.get("AGENT_SEAT") or _role_file_seat()
    home = model.canonical(home.strip().upper()) if home else None
    return home if home and home != seat else None


def cmd_next(args, seat):
    if getattr(args, "bench", False):
        return cmd_bench(args, seat)
    if getattr(args, "acceptance", False):
        return _print_acceptance(args, seat)
    peek = bool(getattr(args, "peek", False))
    other = _other_seats_read(seat)
    if other and not peek:
        print("[read-only: this window is %s, so `next --seat %s` is a read; it takes no lease. Only %s's own window "
              "(or RIMFLOW_SEAT=%s) takes one.]" % (other, seat, seat, seat))
        peek = True
    why = None if peek else _draining(seat)
    if why:
        print("DRAINING: this window's restart is under way (%s). Take no work: finish what runs, publish, end your "
              "turn. The fresh window takes the next item." % why)
        return 0
    evs, w = load()
    # 🔴 MEASURE BEFORE OFFERING. `next` decides what a seat may work on, and half of
    # that decision is the game state — so it reads it from the machine, not from what
    # somebody last typed. Owner, 2026-08-22: the measurement wins, silently. Cached for
    # 20 s in probe.py, so a seat in a loop does not shell out every call.
    # ⚠️ `--peek` is READ-ONLY: the measurement can append a `game` event, so a peek
    # skips it and says the game state shown is the RECORDED one.
    if not peek:
        sync_game_state(w, seat)
    _warn_contested_claims(w, seat)
    ctx = _ctx(args)
    # ⛔ `--ringed` is accepted and ignored: the owner's presence at the machine withholds nothing (owner
    # 2026-10-30: "I really, really need you to strip "when I come back to the machine" as an event for anything
    # changing. It's causing so many problems and I don't need it.").
    _apply_grant_preflight(ctx)
    ctx["focus"] = _seat_focus(seat, world=w)
    # 🔑 GUARDED DISPATCH (rimflow redesign step 1, 2026-10-07). `rank()` stays pure;
    # its output is checked against the published git history before anything is
    # offered, because an item whose work already shipped kept being offered as fresh
    # work (SALVAGE_WRECKAGE_EVERYWHERE_1: claimed twice with four build commits between).
    idx = reconcile.load_index(write_cache=not peek)
    # 🔑 RESERVING DISPATCH (step 3). Several subagents of one window used to call `next`
    # and all get the SAME top item. Now the choice and its lease are made under ONE
    # clone-wide lock (lease.dispatch_lock), against a ledger re-read inside it, so the
    # second caller's replay already holds the first caller's lease and `rank()` skips
    # that item. The slow parts (game probe, git index) stay OUTSIDE the lock.
    # ⛔ `--peek` takes no lock and no lease: it is the advisory, read-only view.
    # ⛔ ONE CLONE ONLY — lease.py's docstring says what cross-clone exclusivity needs.
    held = None
    if peek:
        ctx["now"] = model.epoch_now()
        ch = _choose(w, seat, args, ctx, idx)
    else:
        with lease.dispatch_lock():
            evs, w = load()
            ctx["now"] = model.epoch_now()
            ch = _choose(w, seat, args, ctx, idx)
            if ch["item"] is not None:
                held = _take_lease(ch["item"], seat, ctx["now"])
            _rerender_queue_views()
    skipped = ch["skipped"]
    if ch["kind"] == "nothing":
        _nothing(w, seat, args, ctx)
        _print_frontier(w, seat)
        _print_skipped(skipped)
        return 0
    if ch["kind"] == "claimable":
        print("(game %s, bridge %s)%s" % (w.game, w.bridge_holder or "free",
                                          "  [peek: recorded game state, not measured]" if peek else ""))
        _offer_claimable(ch["claimable"], seat, held, bridge_free=not w.bridge_holder)
        _print_frontier(w, seat)
        _print_skipped(skipped)
        return 0
    a = ch["offer"]
    it = a.item
    if a.kind == "reconcile":
        _print_reconcile(a, w, peek)
        _print_lapsed(it, ctx, idx, reconciling=True)
        _print_lease(held)
        _print_frontier(w, seat)
        _print_skipped(skipped)
        return 0

    # 🔑 ALWAYS state the world. `POLICY.md` used to open a turn with `cli.py game`,
    # which takes a required positional and errors with no arguments — so the first of
    # the three start-of-turn commands had never worked. The question it was asking is
    # cheap to answer here, and answering it here means one fewer command in the turn.
    print("(game %s, bridge %s)%s" % (w.game, w.bridge_holder or "free",
                                      "  [peek: recorded game state, not measured]"
                                      if peek else ""))
    # 🔑 A bridge item is now offered while the lock is FREE, so the offer has to say
    # how to take it. Without this the seat is handed live work and no way to start it,
    # which is the same stranding in a friendlier costume.
    if it.needs == "bridge" and not w.bridge_holder:
        print("⚠️  this item needs the bridge and nobody holds it — take it first:")
        print("      rimflow bridge take        (and `rimflow bridge release` after)")
    print("%s   %s" % (it.id, _scalars(it)))
    print(it.title or "(no title)")
    if it.caused_by:
        print("caused by %s" % it.caused_by)
    # The Test Pilot rule (owner 2026-10-31). dispatcher.parse_peek reads this line, so it stays on --peek too.
    pilot = testpilot_route.judge(it, evs)
    if pilot:
        print("")
        print(testpilot_route.route_line(pilot))
        print("    No more code-and-retest on this one: `rimflow pilot %s` prints the ticket to spawn." % it.id)
    if a.kind == "partial":
        # A partial item is offered for its REMAINDER, not its original spec (review §2:
        # "a partial item should say 'implement the remaining three forms'").
        print("")
        print("⚠️  PARTLY BUILT — %s" % reconcile.standing_line(a))
        print("    Work the REMAINING line. The spec below describes the whole item, "
              "most of which shipped.")
    _print_lapsed(it, ctx, idx)
    print("")
    prose = read_prose(it.id)
    if not prose:
        print("(items/%s.md has no sections — it should not have reached `ready`)"
              % it.id)
    budget = PROSE_BUDGET
    for name, body in prose:
        if name.lower() not in ("spec", "verify", "criteria"):
            continue
        if budget <= 0:
            print("... (rest of items/%s.md not shown; open it)" % it.id)
            break
        print("## %s" % name)
        if len(body) > budget:
            body = body[:budget] + "\n... (truncated; open items/%s.md)" % it.id
        budget -= len(body)
        print(body + "\n")
    if held:
        print("-> rimflow claim %s --token %s     (starts it under this lease)"
              % (it.id, held["token"]))
    else:
        print("-> rimflow claim %s     (takes a lease and starts it)" % it.id)
    _print_lease(held)
    # ⭐ AND SAY WHAT IS QUEUED BEHIND IT. `_claimable` below fires only when NOTHING is
    # claimed, which fixed the empty-queue case and left the worse one open: a seat with
    # any `ready` item never learns that spec-complete work is waiting. Measured
    # 2026-08-21, AFTER that fix landed: 30 finished specs masked fleet-wide — 15 behind
    # BUILD and 15 behind CHECK. 🔴 BUILD's top item was `B-V2`, a STANDING RIGHT with no
    # completion condition, so its queue could never empty and those 15 were unreachable
    # forever, not merely delayed.
    also = ch["also"]
    if also:
        print("")
        print("⚠️  %d item%s ALSO waiting for %s to claim: %s%s"
              % (len(also), "" if len(also) == 1 else "s", seat,
                 ", ".join(i.id for i in also[:4]),
                 "" if len(also) <= 4 else ", +%d" % (len(also) - 4)))
        print("    filed for you by another seat. `rimflow claim <ID>` to take one.")
    _print_frontier(w, seat)
    _print_skipped(skipped)
    return 0


HOLD_GAME_NEEDS = ("bridge", "game-up", "deploy", "harvest")
# what a grant hold withholds when companion_grant.json itself cannot be read: the needs that drive the live
# companion, never deploy/harvest (offline of the grant), so a broken config does not hide offline work
GRANT_DEFAULT_NEEDS = ("bridge", "game-up")


def _apply_grant_preflight(ctx, reader=None):
    """🔴 COMPANION GRANT PREFLIGHT (COMPANION_GRANT_WIRE_LAPSES_AT_BEDTIME). The grant lapsed at 03:00Z 2026-10-29
    and 4 FOUNDRY tickets bounced unseen. Every `next` (--peek too: the Dispatcher routes on it) reads the grant;
    unless it is OK, items needing the live companion (companion_grant.json `hold_needs`) are withheld, loudly.
    A reader that fails holds too: fail closed. Never renews the grant."""
    from rimflow import companion_grant
    needs = GRANT_DEFAULT_NEEDS
    try:
        needs = tuple(companion_grant.load_conf()["hold_needs"])
        g = (reader or companion_grant.read)()
        state, why = g["state"], g.get("why")
    except Exception as e:  # noqa: BLE001 - any failure to read the grant is a hold, never a pass
        state, why = "UNMEASURED", "grant reader raised %s: %s" % (type(e).__name__, e)
    if state == "OK":
        return
    ctx["hold_grant"] = "%s: %s" % (state, why)
    ctx["hold_grant_needs"] = needs
    print("(companion grant %s: items needing %s are withheld - %s. Renewing is not automatic: see "
          "python3 src/RimMandrake/rimflow/companion_grant.py)" % (state, "/".join(needs), why))


FOCUS_LIFTED_STATES = ("built", "validated", "done")


def _seat_focus(seat, path=None, world=None):
    """-> {"until", "prefixes"} when the schedule's `seat_focus` names `seat`, else None (SEAT_FOCUS_FILTER_FOR_NEXT).
    A standing bar ends by itself: once the entry's `until_item` is implemented in `world`, no filter, and nobody has
    to remember to delete the key. A gate item not in the ledger holds the bar. No schedule file = no filter; a damaged
    one refuses, so the Dispatcher's peek alarms: read as no filter it would lift the bar in silence."""
    path = path or os.environ.get("RIMFLOW_SCHEDULE") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "dispatcher_schedule.json")
    try:
        with open(settings_path(path)) as f:
            c = (json.load(f).get("seat_focus") or {}).get(seat)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, AttributeError) as e:
        die("schedule unreadable, %s's focus is unknown: %s: %s" % (seat, path, e))
    if not c:
        return None
    fix = c.get("include_prefixes") if isinstance(c, dict) else None
    until = c.get("until_item") if isinstance(c, dict) else None
    if not (isinstance(fix, list) and fix and all(p and isinstance(p, str) for p in fix)
            and (until is None or isinstance(until, str))):
        die("seat_focus.%s is malformed in %s: include_prefixes must be a list of strings, until_item a string" % (seat, path))
    gate = (getattr(world, "items", None) or {}).get(until)
    if gate is not None and gate.state in FOCUS_LIFTED_STATES:
        return None
    return {"until": c.get("until"), "prefixes": tuple(fix)}


def _choose(w, seat, args, ctx, idx):
    """-> {"kind", "offer", "item", "claimable", "skipped"}: what `next` offers. Pure over its
    inputs (ctx carries `now`); `cmd_next` calls it inside the dispatcher lock.

    kind  "offer"      a ranked item (build / partial / reconcile), `a` its Assessment
          "claimable"  nothing ranked; the oldest `proposed` item, as before
          "nothing"
    (Keyed `offer`: selftest_cli bans a one-letter write-mode literal in this file.)
    `item` is what gets leased. Items under a LIVE lease never reach here: `rank()`
    and `_claimable` both skip them."""
    # an owed act is the Conductor's, never a builder's (owed.py): it is never offered
    offers, skipped = reconcile.guard([i for i in priority.rank(w, seat, args.target, ctx)
                                       if not _owed().is_owed(i)], idx)
    out = {"kind": "nothing", "offer": None, "item": None, "claimable": [], "also": [], "skipped": skipped}
    claimable = []
    for c in _claimable(w, seat, args.target, ctx.get("now"), ctx):     # judged complete: as guard() does for ranked work
        a = reconcile.assess(c, idx)
        if a.kind == "complete":
            skipped.append(a)
        else:
            claimable.append(c)
    fo = ctx.get("focus")
    if fo:      # seat focus: only items whose id starts with an included prefix are offered
        offers = [a for a in offers if a.item.id.startswith(fo["prefixes"])]
        claimable = [c for c in claimable if c.id.startswith(fo["prefixes"])]
    if ctx.get("hold_grant"):
        gneeds = tuple(ctx.get("hold_grant_needs") or GRANT_DEFAULT_NEEDS)
        offers = [a for a in offers if a.item.needs not in gneeds]
        claimable = [c for c in claimable if c.needs not in gneeds]
    # 🔑 A RAISED proposed item (the steward's T+30, design §6.4: "top of `rimflow next
    # --seat BENCH`") beats an unraised ranked offer, and of two raised heads the one raised
    # FIRST wins (raise order, 2026-10-29); otherwise ranked work comes first.
    out["also"] = claimable     # the `ALSO waiting` line: what this seat may claim, withheld items never named
    if offers and not (claimable and claimable[0].raised is not None
                       and model.raise_key(claimable[0]) < model.raise_key(offers[0].item)):
        out.update(kind="offer", offer=offers[0], item=offers[0].item)
        return out
    if claimable:
        a = reconcile.assess(claimable[0], idx)
        if a.kind in ("reconcile", "partial"):  # the ranked branch's words: its REMAINING line, or its verdict owed
            out.update(kind="offer", offer=a, item=a.item, also=[c for c in claimable if c is not a.item])
        else:
            out.update(kind="claimable", claimable=claimable, item=claimable[0])
    return out


def _take_lease(it, seat, now):
    """Write a `lease take` for `it` as of `now`; -> {"token", "expires"}. Called only
    inside `lease.dispatch_lock()`; refusals come from `model._apply_lease`."""
    token = lease.new_token(seat)
    exp = lease.expires_at(now)
    _write_one({"seat": seat, "event": "lease", "id": it.id, "action": "take",
                "token": token, "expires": exp, "ts": model.stamp(now)})
    return {"id": it.id, "token": token, "expires": exp}


def _print_lease(held):
    """The lease lines. A launched run (RM_ROLE_UNIT) never renews, and needs not: the lanes leave its item while its run
    record lives, and on another machine until its end note (work_bundle.lease_hold, run_holds). So it gets one true line,
    not the renew instruction that a window follows."""
    if not held:
        return
    print("")
    if (os.environ.get("RM_ROLE_UNIT") or "").strip():
        print("🔒 %s is held for this launched run while it runs: no renew is needed (lease token %s)."
              % (held["id"], held["token"]))
        return
    for line in lease.instructions(held["id"], held["token"], held["expires"]):
        print(line)


def _print_lapsed(it, ctx, idx, reconciling=False):
    """Say so when the offered item's previous lease LAPSED or was released (step 3).

    🔑 Expiry never re-offers work silently as "build this": the item has already been
    through the step-1 git check (`reconcile.guard`) — commits naming it would have made
    this a RECONCILE offer — and this line says what that check could and could not see."""
    ls = model.lease_status(it, ctx.get("now") or model.epoch_now())
    if ls not in ("lapsed", "released"):
        return
    L = it.lease
    print("")
    if ls == "lapsed":
        print("⏳ LAPSED LEASE — %s held it (token %s…) until %s, and it was never renewed "
              "or released." % (L["seat"], L["token"][:12], L["expires"]))
    else:
        print("↩️  RELEASED — the last holder (%s, token %s…) gave it back at %s without "
              "finishing it." % (L["seat"], L["token"][:12], L["released"]))
    if reconciling:
        print("   The commits above may be that worker's: judge them before anything is "
              "rebuilt.")
    elif idx is None:
        print("   ⚠️ git could NOT be checked (no index). Before building, look for the "
              "previous worker's commits: git log --grep %s origin/main" % it.id)
    else:
        print("   git (%s @%s) was checked: no unjudged commit names it. Its previous "
              "worker's\n   UNPUBLISHED edits may still sit in a working tree — look "
              "before rebuilding." % (idx.ref, (idx.head or "?")[:9]))


def _print_acceptance(args, seat):
    """`next --acceptance` / `queue --acceptance`: built work for a sitting. READ-ONLY —
    it measures nothing and writes nothing (a sitting decides its own game state)."""
    _, w = load()
    try:
        from . import render as _render
    except ImportError:
        from rimflow import render as _render
    which = model.canonical((getattr(args, "which", None) or seat or "").upper()) or None
    sys.stdout.write(_render.acceptance_view(w, which, args.target))
    return 0


def _print_reconcile(a, w, peek=False):
    """The offer that replaces "build this" when git already names the item.

    ⛔ It never says "close". A subject naming an item proves association, not that the
    scope is built ("4 of 7 owed" is a real subject). The seat reads the commits against
    the item and records ONE verdict; that verdict is what stops the re-offer.
    """
    it = a.item
    print("(game %s, bridge %s)%s" % (w.game, w.bridge_holder or "free",
                                      "  [peek: recorded game state, not measured]"
                                      if peek else ""))
    print(reconcile.headline(a))
    print("%s   %s" % (it.id, _scalars(it)))
    print(it.title or "(no title)")
    print("")
    print("These commits on %s (@%s) link to this item and no `reconcile` event has "
          "judged them:" % (a.ref, (a.head or "?")[:9]))
    for line in reconcile.evidence_lines(a):
        print("  " + line)
    prior = reconcile.standing_line(a)
    if prior:
        print("Earlier verdict: %s" % prior)
    print("")
    print("🔑 A commit naming an item is a TRIGGER, not proof. Read them against the "
          "item (rimflow show %s,\n   git show --stat <sha>) and record ONE verdict. "
          "Nothing closes; the verdict only stops\n   these commits being offered "
          "again." % it.id)
    print("     complete   the item's scope is built (acceptance/close stays separate)")
    print("     partial    some of it — --remaining names what is left, and `next` "
          "offers only that")
    print("     unrelated  the commits only mention it; the item is offered as build "
          "work again")
    print("")
    print("-> " + reconcile.command(a))


def _print_skipped(skipped):
    if not skipped:
        return
    ids = [a.item.id for a in skipped]
    print("")
    print("ℹ️  %d item%s NOT offered as build work — reconciled COMPLETE, still open "
          "(acceptance/close owed): %s%s"
          % (len(ids), "" if len(ids) == 1 else "s", ", ".join(ids[:5]),
             "" if len(ids) <= 5 else ", +%d" % (len(ids) - 5)))


CONTEST_NOTICE_S = 24 * 3600


def _warn_contested_claims(w, seat):
    """Tell the LOSER of a concurrent claim (git plan §2.5). Both claims survive the
    shard union; the earliest `ts` holds the item (`model.World.contested_claims`).
    Two windows of one seat sign identically, so the notice names both timestamps and
    the window whose claim is the later one recognises itself and stands down."""
    import datetime as _dt
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for c in getattr(w, "contested_claims", []):
        it = w.items.get(c["id"])
        if c["seat"] != seat or it is None or not it.open:
            continue
        if model._seconds_between(c["loser_ts"], now) > CONTEST_NOTICE_S:
            continue
        print("⚠️  CONTESTED CLAIM on %s: the claim at %s LOST to the earlier claim at %s."
              % (c["id"], c["loser_ts"], c["winner_ts"]))
        print("    If YOUR window claimed it at %s, another %s window holds it — stop "
              "work on it and take the next item." % (c["loser_ts"], seat))


def _claimable(w, seat, target="v1", now=None, ctx=None):
    """-> [Item] this seat owns that are `proposed` and unblocked, thin ones included.

    🔴 THE HANDOFF USED TO END HERE, SILENTLY. `priority.rank()` filters
    `state == "ready"`, and an item filed FOR a seat lands in `proposed` — so work that
    another seat had specced in full was never surfaced by the only command POLICY tells
    a seat to run. Measured 2026-08-21: BUILD held 21 proposed items, **18 of them
    spec-complete**, while `next` offered 3 and the board showed no problem. Fleet-wide,
    28 finished specs were unreachable.

    ⚠️ This deliberately does NOT change `priority.rank()`. `ready` still means claimed,
    the claim is still an explicit act, and the rendered NEXT section still shows only
    claimed work. What changes is that an empty answer must now say "claim one" rather
    than "nothing".
    """
    # 🔴 NO COMPLETENESS FILTER — owner's ruling, 2026-08-22. `and model._complete(i)`
    # used to sit on the end of this list comprehension, and it was the removed gate's
    # last hiding place: the owner killed the completeness gate on 2026-08-21 at `claim`
    # and at `start`, and the removal never reached the OFFER path. So a thin item was
    # not refused, it was INVISIBLE — strictly worse, because nothing was told and the
    # blame landed on whoever filed it. Measured 2026-08-22: three of BUILD's open items
    # were starved this way. A thin item is offered, and `_offer_claimable` says what is
    # thin about it so the claiming seat knows what it is walking into.
    # step 3: an item `next` already reserved for another worker (a LIVE lease) is not
    # offered again, here any more than in `rank()`.
    now = model.epoch_now() if now is None else now
    out = [i for i in w.items.values()
           if i.owner == seat and i.state == "proposed" and not priority.block_holds(w, i, now)
           and (not target or i.target in (None, target))  # "" = no filter, as rank()
           and model.lease_status(i, now) != "live" and not _owed().is_owed(i)]   # owed acts are never offered
    if ctx is not None:      # `next`: the availability rule a ranked item passes (--mode afk and needs=owner, above all)
        out = [i for i in out if priority.satisfiable(i, w, ctx, seat)]
    out.sort(key=lambda i: (model.raise_key(i), not i.this_deployment,
                            i.created_at or "", i.id))
    return out


def _offer_claimable(items, seat, held=None, bridge_free=False):
    it = items[0]
    print("nothing is CLAIMED, but %d item%s waiting for %s to claim."
          % (len(items), "" if len(items) == 1 else "s", seat))
    print("")
    if it.needs == "bridge" and bridge_free:
        print("⚠️  this item needs the bridge and nobody holds it — take it first:")
        print("      rimflow bridge take        (and `rimflow bridge release` after)")
    print("%s   %s" % (it.id, _scalars(it)))
    print(it.title or "(no title)")
    # 🔑 What is thin about the item you are being offered, said UP FRONT — never as a
    # reason you cannot have it. Owner, 2026-08-22: a missing field is not a rejection,
    # it is a signal that the filer knows something they have not written down.
    gaps = model._missing(it)
    if gaps:
        print("")
        print("⚠️  THIN ITEM — offered anyway, but you are missing:")
        for m in gaps:
            print("      ## %-9s %s" % (m, {
                "spec": "(nobody said what the world must become)",
                "verify": "(nobody said how to prove it)",
                "criteria": "(nobody said what a correct outcome looks like)"}[m]))
        print("   The filer may know something you do not. Ask, or decide it yourself")
        print("   and write down what you chose.")
    if len(items) > 1:
        rest = ", ".join(i.id for i in items[1:6])
        print("also: %s%s" % (rest, "" if len(items) <= 6 else ", +%d" % (len(items) - 6)))
    print("")
    if held:
        print("-> rimflow claim %s --token %s     (takes it and starts it under this "
              "lease)" % (it.id, held["token"]))
    else:
        print("-> rimflow claim %s     (takes a lease and starts it)" % it.id)
    _print_lease(held)
    return 0


def _nothing(w, seat, args, ctx):
    """⭐ An empty answer must still say WHY, in one line.

    "Nothing to do" is the answer that sends a seat hunting through the queues by hand,
    which is the behaviour the ledger exists to remove. "3 ready items, all need the
    bridge and the game is DOWN" tells the seat to go and do something else instead.
    """
    mine = [i for i in w.items.values() if i.owner == seat and i.open]
    print("nothing offered for %s. (game %s, bridge %s)"
          % (seat, w.game, w.bridge_holder or "free"))
    fo = ctx.get("focus")
    if fo:
        print("no in-focus work: %s is limited to ids starting %s until %s (schedule seat_focus); other items "
              "wait." % (seat, "/".join(fo["prefixes"]), fo.get("until")))
    if not mine:
        print("%s owns no open items at all. File some: rimflow file <ID> --for %s ..."
              % (seat, seat))
        return 0
    buckets = {}
    for i in mine:
        reasons = priority.why_not(w, seat, i.id, args.target, ctx)
        key = reasons[0].split(".")[0].split(":")[0].strip() if reasons else "?"
        buckets.setdefault(key, []).append(i.id)
    print("%d open item%s:" % (len(mine), "" if len(mine) == 1 else "s"))
    for key, ids in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
        show = ", ".join(ids[:4]) + ("" if len(ids) <= 4 else ", +%d" % (len(ids) - 4))
        print("  %d  %s  (%s)" % (len(ids), key, show))
    incomplete = [i for i in mine
                  if i.state == "proposed" and not model._complete(i)]
    if incomplete:
        # ⚠️ INFORMATION, NOT A GATE. These items ARE offered and ARE claimable; this
        # says what you would be walking into. The old text read "cannot be claimed …
        # whoever filed them owes the prose", which was the gate the owner removed.
        print("⚠️  %d thin item(s) — offered anyway, but something was left unsaid:"
              % len(incomplete))
        for i in incomplete[:6]:
            print("      %-44s no %s"
                  % (i.id, ", ".join("## " + m for m in model._missing(i))))
        print("    Claim them as they stand. The filer may know something you do not —"
              "\n    ask, or decide it yourself and write down what you chose.")
    if getattr(priority, "UNKNOWN_NEEDS", None):
        # 🔴 An unrecognised `needs` no longer hides an item (priority.satisfiable fails
        # open since 2026-08-22). It is REPORTED, because a value nothing understands is
        # a defect somebody must fix, not a state to live in.
        print("⚠️  unrecognised `needs` value(s) in play: %s"
              % ", ".join(sorted(str(u) for u in priority.UNKNOWN_NEEDS)))
        print("    Those items ARE offered — nothing is hidden — but the value means "
              "nothing to the")
        print("    priority engine. Legal values: %s" % ", ".join(model.NEEDS))
    print("-> rimflow why <ID> for the full reason")
    return 0


# ---------------------------------------------------------------------------
# show / why — the debugging surface
# ---------------------------------------------------------------------------
# How `show` labels each provenance field, so his words, his card clicks, a cited
# standing ruling and the agent's own reason never read as one another.
_PROVENANCE_LABELS = (("ownerSaid", "owner said “%s”"), ("byCard", "decided by card: %s"),
                      ("perRuling", "per standing ruling %s"), ("why", "agent's reason: %s"))


def _describe(ev):
    verb = ev["event"]
    labelled = [k for k, _ in _PROVENANCE_LABELS]
    extras = [(k, v) for k, v in sorted(ev.items())
              if k not in ("ts", "seat", "event", "id", *labelled)]
    tail = " ".join("%s=%s" % (k, v) for k, v in extras)
    prov = [fmt % ev[k] for k, fmt in _PROVENANCE_LABELS if ev.get(k)]
    if prov:
        tail = (tail + "  | " if tail else "| ") + " | ".join(prov)
    return "%s  %-6s %-9s %s" % (ev.get("ts", "?"), ev.get("seat", "?"), verb, tail)


def cmd_preflight(args, seat):
    """Run filing diagnostics or read recorded timings. The old pickup command is accepted silently."""
    if args.id and args.trigger == "pickup" and not (args.timing or args.build_index or args.sweep):
        return 0
    import ticket_preflight
    if args.timing:
        t = ticket_preflight.timing(last=args.last)
        print(json.dumps(t, indent=1) if args.json else ticket_preflight.render_timing(t))
        return
    if not args.id and not (args.build_index or args.sweep):
        die("rimflow preflight: name an item id, or pass --timing, --sweep or --build-index")
    if args.build_index:
        print("installed-mod scan cached: %d mods" % ticket_preflight.build_installed())
        return
    if args.sweep:
        sw = ticket_preflight.sweep()
        print(json.dumps(sw, indent=1) if args.json else ticket_preflight.render_sweep(sw))
        return
    rep = ticket_preflight.run_item(args.id, trigger=args.trigger)
    print(json.dumps(rep, indent=1) if args.json else ticket_preflight.render(rep))


def cmd_pilot(args, seat):
    """Read-only. No id: every item the Test Pilot rule routes. An id: the ticket to spawn, on a free host."""
    evs, w = load()
    if not args.id:
        got = testpilot_route.routed(w, evs)
        for v in got:
            print("%-48s %-9s %-8s %s" % (v["id"], w.items[v["id"]].owner, v["kind"], v["why"]))
        print("%d item(s) routed to a Test Pilot; %s." % (len(got), testpilot_route.DEFAULT_RULE))
        return
    if args.id not in w.items:
        die("no such item %s\n" % args.id)
    v = testpilot_route.judge(w.items[args.id], evs) or {"id": args.id, "kind": "by-hand", "why": "sent by hand"}
    host = args.host
    if host == "auto":
        host = testpilot_route.pick_host(testpilot_route.read_statuses(host_guard))
    if not host:
        die("no free host for a Test Pilot: both guards are held or unreachable. Wait for one; never --force.\n")
    print(testpilot_route.brief(v, host))


def cmd_show(args, seat):
    evs, w = load()
    it = w.items.get(args.id)
    if it is None:
        die("%s has never been filed. `rimflow file %s --for <SEAT> --title \"...\"` "
            "creates it." % (args.id, args.id))

    print("%s   %s" % (it.id, _scalars(it)))
    print("%s" % (it.title or "(no title)"))
    print("owner %s   kind %s   filed %s" % (it.owner, it.kind, it.created_at))
    if it.blocked:
        rel = priority.release_reason(w, it, model.epoch_now())
        print("BLOCKED: %s" % priority.block_line(it))
        print("  %s" % (("ENDED (%s): offered again; the next claim clears it." % rel) if rel
                        else "holds: never offered (rimflow next, the pipelines) until it ends"))
    if it.closed_sha:
        print("closed at %s" % it.closed_sha)
    if it.live or it.live_repeats:
        print("live: %s  (%d outage(s)%s%s)" % (it.live or "from the baseline", it.live_repeats, ", NEEDS FOLD" if it.live_repeats >= 2 else "",
                                                 ", BROKEN: " + it.live_broken if it.live_broken else ""))
        if model.guard_owed(it):
            print("OWES A GUARD: " + model.guard_why(it))
    if it.guard:
        print("guard: %s, shown failing (exit %s) %s" % (it.guard["test"], it.guard["redExit"], it.guard.get("ts")))
    if it.superseded_by:
        print("superseded by %s" % it.superseded_by)
    if it.built_sha:
        try:
            from . import render as _render
        except ImportError:
            from rimflow import render as _render
        for line in _render.acceptance_lines(it):
            print(line)
    if not it.closed_sha:
        undoc = _undocumented_work_warning(it.id)
        if undoc:
            print("⚠️  %s" % undoc)

    prose = read_prose(it.id)
    print("\n--- items/%s.md ---" % it.id)
    if not prose:
        print("(absent or has no ## sections)")
    for name, body in prose:
        print("## %s\n%s\n" % (name, body))

    print("--- history (%d events) ---" % len(it.history))
    for idx in it.history:
        print("  " + _describe(evs[idx]))

    if it.runs:
        print("--- runs (immutable; a failure stands forever) ---")
        for r in it.runs:
            print("  %s  %-7s %s" % (r.name, r.result, r.evidence or ""))
    if it.findings:
        print("--- findings ---")
        for n in it.findings:
            f = w.findings.get(n, {})
            print("  %s  %s/%s" % (n, f.get("type"), f.get("severity")))

    print("--- causal chain ---")
    for line in _chain(w, it.id):
        print("  " + line)
    return 0


def _chain(w, iid, seen=None):
    """Follow caused_by up to the root, then list what this item caused.

    🔑 The chain is what makes a spawned item defensible. `run -> finding -> spawn`
    is the R&D path §4 describes, and without it a follow-up item reads as somebody's
    opinion rather than as the consequence of a run that is on the record.
    """
    out, seen = [], seen or set()
    cur, up = iid, []
    while cur and cur not in seen:
        seen.add(cur)
        it = w.items.get(cur)
        cause = it.caused_by if it else None
        if not cause:
            break
        up.append("%s  <- caused by %s" % (cur, cause))
        m = model.RUN_RE.match(str(cause))
        if m:
            up.append("%s  <- run of %s" % (cause, m.group("item")))
            cur = m.group("item")
        elif cause in w.findings:
            frm = w.findings[cause].get("from")
            up.append("%s  <- finding from %s" % (cause, frm))
            m2 = model.RUN_RE.match(str(frm))
            cur = m2.group("item") if m2 else frm
        else:
            cur = cause
    out.extend(reversed(up))
    kids = [i.id for i in w.items.values()
            if i.caused_by and (i.caused_by == iid
                                or str(i.caused_by).startswith(iid + "/run-")
                                or w.findings.get(str(i.caused_by), {}).get("from", "")
                                .startswith(iid + "/run-"))]
    for k in sorted(kids):
        out.append("%s  -> caused %s" % (iid, k))
    return out or ["(none — this item stands on its own)"]


def cmd_why(args, seat):
    _, w = load()
    ctx = _ctx(args)
    for line in priority.why_not(w, seat, args.id, args.target, ctx):
        print("- " + line)
    return 0


# ---------------------------------------------------------------------------
# WRITERS — every one of these is one event
# ---------------------------------------------------------------------------
# ⛔ NOT A SECOND COPY OF `model.TERMINAL`. This was a literal
# `("done", "dropped", "superseded")` written out here, which is the shape this file's
# own docstring forbids — a rule written twice is a rule that will disagree with
# itself, and the terminal set is the one list where disagreeing means either reviving
# a closed item or refusing a live one. Kept as a NAME because two call sites read it.
OPEN_STATES_EXCLUDED = model.TERMINAL


def _replay_now():
    """-> the World as the ledger stands RIGHT NOW, re-read from disk.

    🔑 Several call sites re-read the ledger around `_emit`'s append, because the
    `world` they were handed predates that write and cannot answer either "is this
    still allowed" (`_emit` itself, before `check`) or "what state did that leave the
    item in" (everyone after it). They each spelled it
    `model.replay(model.read(model.EVENTS))` and each would have raised a bare
    traceback on a torn ledger; here a torn ledger gets the same verbatim refusal
    every other read path prints.
    """
    try:
        return model.replay(model.read())        # no path: history + every shard
    except model.LedgerError as e:
        die(str(e))


def _replaces(args, seat, w):
    """Close the parent when a successor takes its work over — or ask whether one did.

    ⚠️ NEVER auto-closes on `caused_by` alone. A parent is usually BROADER than the child:
    `B40` was rewritten out from under itself by `AUTHORED_KINDS_MUST_FIELD_1` and STILL
    owed an in-game raid-tier check. Auto-closing would have dropped that silently, which
    is the exact failure `supersede --by` exists to prevent. So this asks; it never assumes.
    """
    items = _replay_now().items
    parent = args.replaces
    if parent:
        it = items.get(parent)
        if it is None:
            print("⚠️  --replaces %s: no such item. NOTHING was superseded; %s is filed."
                  % (parent, args.id))
            return
        if it.state in OPEN_STATES_EXCLUDED:
            print("⚠️  --replaces %s: already %s. Left alone; %s is filed."
                  % (parent, it.state, args.id))
            return
        try:
            _emit({"seat": seat, "event": "supersede", "id": parent, "by": args.id,
                   "reason": "superseded by %s, which takes over its work" % args.id},
                  w, quiet=True)
            print("%s -> superseded by %s." % (parent, args.id))
            moved = _move_prose_to_closed(parent)
            if moved:
                print("prose moved: %s -> %s — stage BOTH paths in your commit (./publish naming the ledger shard carries them)." % moved)
        except SystemExit:
            # ⛔ DO NOT NAME A CAUSE HERE. This used to assert "— it belongs to another
            # seat", which is only ONE of the things `_emit` refuses for: a seat
            # boundary, yes, but equally a parent that went terminal in the gap, a
            # schema refusal, or a torn ledger. `die()` has already printed the REAL
            # refusal verbatim on stderr, and those messages are written at length
            # precisely so the reader is told what to do instead; guessing over the top
            # of one sends them after the wrong fix while the right one scrolls past.
            print("⚠️  %s IS filed. %s was NOT superseded — the refusal above says why."
                  % (args.id, parent))
            print("     fix that, then: python3 src/RimMandrake/rimflow/cli.py "
                  "supersede %s --by %s" % (parent, args.id))
            raise
        return
    # No --replaces. Ask ONLY when the shape says a parent may be dying: this item
    # descends from another that is still open. Silent otherwise — 410 filings to date,
    # and a line printed on every one of them is noise, not a prompt.
    cb = args.caused_by
    if not cb:
        return
    it = items.get(str(cb).split("/")[0])
    if it is None or it.state in OPEN_STATES_EXCLUDED:
        return
    print("")
    print("🔑 Does %s REPLACE %s, or only descend from it?" % (args.id, it.id))
    print("   %s is still open (%s)." % (it.id, it.state))
    print("   Takes over its work  -> supersede it now, so it closes naming its successor:")
    print("     python3 src/RimMandrake/rimflow/cli.py supersede %s --by %s"
          % (it.id, args.id))
    print("   Only part of it      -> leave it open. A parent is usually BROADER than")
    print("                           its child, and closing it drops the remainder.")


def _mint_or_die(iid, w):
    """New items are named PROJECT_VERB_INTENTION_TWIST (design/RimMandrake/ticket_naming_2026-10-10.md).

    Refuses only identity (model.refusing_name_problems: an id that exists, or not UPPER_SNAKE). A name that breaks the
    grammar files with a printed `NAME NOTE:` and the problems on the event's `name_note` field (owner by card
    2026-11-20, "Keep grammar, never refuse": "no filing is ever blocked; a bad name is fixed by the tool or filed with
    a warning"). `namecheck` stays the advisory tool that says REFUSED. -> [grammar problem, ...], [] for a clean name.
    Mint-time only: every id already in the ledger, `_1` included, stays valid forever."""
    known = set(w.items)
    refuse = model.refusing_name_problems(iid, known)
    if refuse:
        die("%s is not a new-style item name:\n  - %s\n\n"
            "New items are PROJECT_VERB_INTENTION_TWIST (owner 2026-11-05): slot 1 a registry Id or Name "
            "(this project: RIMMANDRAKE), slot 2 any verb, 4-9 words, <= 64 chars, then a TRUE aside.\n"
            "  e.g. RIMMANDRAKE_UNSTICK_BRIDGE_HANG_THIRD_TIME_LUCKY\n"
            "Check a name first:  rimflow namecheck <NAME>   (no word bank any more)"
            % (iid, "\n  - ".join(refuse)))
    probs = model.mint_problems(iid, known)
    if probs:
        print("NAME NOTE: %s breaks the name grammar, filed anyway (owner 2026-11-20: never refuse a filing for its "
              "name):\n  - %s\n  `rimflow namecheck <NAME>` shows the parse." % (iid, "\n  - ".join(probs)))
    return probs


def cmd_namecheck(args, seat):
    """Show how a proposed item name parses and whether it may be minted."""
    if args.bank or not args.name:
        print("the intent-word bank is RETIRED (owner 2026-11-05): slot 2 takes any verb. A new name is "
              "PROJECT_VERB_INTENTION_TWIST, slot 1 a registry Id or Name (this project: RIMMANDRAKE), 4-9 words, "
              "<= %d chars. Older names stay valid forever." % model.NAME_MAX_LEN)
        if not args.name:
            return 0
    _, w = load()
    iid = args.name
    if iid in w.items:
        it = w.items[iid]
        print("%s exists: state %s, owner %s%s" % (
            iid, it.state, it.owner,
            "  (legacy form, valid forever)" if model.NAMED_ID.match(iid) else ""))
        return 0
    parts = model.parse_name(iid)
    if parts:
        print("project %s · verb %s · rest %s"
              % ("_".join(parts[0]), parts[1], "_".join(parts[2])))
    probs = model.mint_problems(iid, set(w.items))
    if probs:
        print("REFUSED:\n  - " + "\n  - ".join(probs))
        # advisory: `file` and `spawn` take the name with a NAME NOTE; a script's `namecheck && file` must not stop a
        # principal on it (RIMMANDRAKE_NEVER_REFUSE_THE_CONDUCTOR_SEVEN_REFUSALS_ONE_NIGHT)
        return 0 if principal.form("the name breaks the grammar; `file` and `spawn` take it with a NAME NOTE",
                                   seat=seat) else 1
    print("OK — %d chars. Read it cold: is the subject greppable, the twist true, kind and "
          "specific?" % len(iid))
    return 0


# Owner by card 2026-11-02 ("What should happen to FOUNDRY?" -> "Retire it"): no FOUNDRY window. Work filed, spawned or
# reassigned to it goes to BENCH, the key the Conductor and its helpers run under; its old events still replay.
RETIRED_SEATS = model.RETIRED_SEATS


def _unretire(name):
    name = model.read_name(name)        # CONDUCTOR is typed for the shared key BENCH (model.WRITE_NAMES)
    to = RETIRED_SEATS.get(name)
    if to is None:
        return name
    if os.environ.get("RIMFLOW_LEDGER"):   # a test ledger keeps its fixture seats (as _reader_or_die does)
        return name
    print("%s is retired (owner by card 2026-11-02): this goes to %s, the Conductor's key." % (name, to))
    return to


def _reader_or_die(reader):
    """RO4: nobody files for a reader nothing wakes. A test ledger (RIMFLOW_LEDGER) keeps its fixture seats unless it
    names a table with RIMFLOW_ROUTES."""
    if os.environ.get("RIMFLOW_LEDGER") and not os.environ.get("RIMFLOW_ROUTES"):
        return
    import incident
    why = incident.reader_problem(reader, _schedule_or_none())
    if why:
        die("refused: %s. File for a reader in src/RimMandrake/rimflow/alarm_routes.json.\n" % why)


def _schedule_or_none():
    import control as C
    import dispatcher as D
    try:
        return D.load_schedule()
    except (OSError, ValueError, C.Unreadable, C.Refused, D.ScheduleInvalid):
        return None


def cmd_ack(args, seat):
    import incident
    try:
        row = incident.ack(args.id, seat, args.plan, args.recover_min, trigger=args.trigger)
    except ValueError as e:
        die("%s\n" % e)
    print("%s acked by %s; recover by %s. An ack gives ownership: past that time it moves up the chain, acked or not."
          % (args.id, seat, row["recover_by"]))
    print("trigger line: %s (the incident clerk re-reads it; a run is called when it is crossed)" % row["trigger"]
          if row.get("trigger") else "no trigger line: at his rung its revisits stay model reads (--trigger gives one)")


def cmd_incident_read(args, seat):
    import incident
    if args.refused and args.plan:
        die("give either --plan (outcome done) or --refused <reason> (outcome refused), not both\n")
    if not args.refused and not args.plan:
        die("give --plan \"<next>\" (outcome done) or --refused <reason> [--why \"<why>\"] (outcome refused)\n")
    outcome = "refused" if args.refused else "done"
    try:
        res = incident.record_read(
            args.id, outcome=outcome, plan=args.plan, trigger=args.trigger,
            reason=args.refused, why=args.agent_why, recover_min=args.recover_min,
        )
    except Exception as e:  # noqa: BLE001
        die("%s\n" % e)
    rec = res["record"]
    if outcome == "refused":
        print("%s refused (%s); hand-off record %s -> %s (row %s)"
              % (args.id, args.refused, rec["key"], rec["to"], rec.get("route_row")))
    else:
        ack_row = res.get("ack")
        if ack_row:
            print("%s read and acked by Operations (record %s -> %s); recover by %s"
                  % (args.id, rec["key"], rec["to"], ack_row["recover_by"]))
        else:
            print("%s read recorded (record %s -> %s; incident is no longer open)"
                  % (args.id, rec["key"], rec["to"]))


def _answered(incident, inc):
    """-> (hit or None, why it did not run or None). RIMMANDRAKE_STOP_ANSWERED_ASKS_RERAISED_THIRD_TIME_TO_HIM."""
    try:
        cards, evs = incident.load_answers()
    except (OSError, ValueError, RuntimeError) as e:
        return None, "%s: %s" % (type(e).__name__, e)
    return incident.answered_since(inc, cards, evs), None


def cmd_ops_escalate(args, seat):
    import ops_escalate
    try:
        row = ops_escalate.record(args.what, seat, incident=args.incident)
    except ValueError as e:
        die("%s\n" % e)
    if row["continuation"] or row["model"] != "sonnet":
        print("recorded; this run is %s, so no run is asked (ops_escalate.due): settle it here, or note it on your item"
              % ("the continuation of %s" % row["continuation"] if row["continuation"] else "on " + str(row["model"])))
    else:
        print("recorded: the Dispatcher asks one Opus run that continues from this run's notes. Finish your notes and end.")


def cmd_incident_line(args, seat):
    import incident
    inc = incident.fold(incident.read_rows() or [])[0].get(args.id)
    if inc:
        hit, blind = _answered(incident, inc)
        if blind:
            print("answered-ask check did not run (%s); the line goes through" % blind)
        elif hit and not (args.not_the_same_ask or "").strip():
            die("refused: %s's plan asks him something he answered after it was written, by %s at %s: \"%s\" "
                "(shared words: %s). A line written on it raises an answered question again.\n"
                "  would pass: a plan written after his answer (rimflow ack %s --plan \"<what stands now>\"), then the line;\n"
                "  or, if this line is about something else: --not-the-same-ask \"<why>\"\n"
                % (args.id, hit["by"], hit["at"], hit["what"], ", ".join(hit["shared"]), args.id))
    try:
        incident.write_line(args.id, seat, args.line)
    except ValueError as e:
        die("%s\n" % e)
    print("%s: his line written. This is not an ack." % args.id)


def cmd_incidents(args, seat):
    import incident
    incs = incident.fold(incident.read_rows() or [])[0]
    try:
        answers, blind = incident.load_answers(), None
    except (OSError, ValueError, RuntimeError) as e:
        answers, blind = None, "%s: %s" % (type(e).__name__, e)
        print("answered-ask check did not run (%s): a plan below may ask him something he has already answered" % blind)
    for x in sorted(incs.values(), key=lambda a: a["told_t"]):
        if args.all or x.get("state") == "open":
            print("%s  %s %s rung %s reader %s told %s ack_due %s recover_by %s by %s plan %s%s  %s" % (
                x["id"], x.get("state"), x.get("class"), x.get("rung"), x.get("reader"), x.get("told_at"), x.get("ack_due"),
                x.get("recover_by"), x.get("ack_by"), x.get("plan"),
                " news %s" % "; ".join(x["news"]) if x.get("news") else "", ", ".join(sorted(x.get("metrics") or {}))))
            hit = answers and x.get("state") == "open" and incident.answered_since(x, *answers)
            if hit:
                print("    " + incident.answered_line(x, hit))


def prooflint(iid, it=None, root=None, rules_path=None):
    """PROOFLINT_WIRE_AT_FILING_NOT_AT_RUN: what the live lane would refuse in `iid`'s proof lines, asked where they are
    written instead of at a game slot (146 REFUSED rows in 3.5 days, one cut criterion refused 72 times): every
    `live-proof` line of live_proofs/<ID>.txt through proof_lint.lint_item (cut criterion, `$`/backtick/eval/brace,
    a load or mutation, flyer wording, his ledger, a script the tree lacks). -> ["<cid>: why"]. Reads files only."""
    import run_store
    import proof_lines
    import proof_lint
    root = root or model.ROOT
    lr = proof_lint.live_rules(run_store.rules(rules_path))
    text, prose = "", []
    for rel in ("infrastructure/state/live_proofs/%s.txt" % iid, "infrastructure/state/items/%s.md" % iid,
                "infrastructure/state/items/closed/%s.md" % iid, "infrastructure/state/live_proofs/%s.criteria" % iid):
        try:
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as f:
                body = f.read()
        except OSError:
            continue
        if rel.endswith(".txt"):
            text = body
        else:
            prose.append(body)
    lines = proof_lines.proof_lines(text)
    crit = {"criteria": [{"id": c["id"], "level": c["level"], "text": c.get("text") or ""}
                         for c in (getattr(it, "criteria", None) or [])],
            "outstanding": list(getattr(it, "outstanding", None) or [])} if it is not None else None
    return ["%s: %s" % (cid, why) for cid, why in proof_lint.lint_item(
        lr, crit, getattr(it, "title", "") or "", lines, lambda rel: os.path.isfile(os.path.join(root, rel)),
        "\n".join(prose))]


def _prooflint_say(iid, it=None, when="filed"):
    """A prompt, never a gate (the lane and `finish` refuse): a script not yet written at filing is ordinary."""
    try:
        bad = prooflint(iid, it)
    except Exception as e:      # noqa: BLE001  a lint that cannot read is said, and the verb's own work stands
        print("proof-line lint could not run (%s: %s)" % (type(e).__name__, e))
        return None
    if bad:
        print("⚠️  %s, but the live lane would refuse these proof lines as they stand "
              "(infrastructure/state/live_proofs/%s.txt):\n  - %s" % (when, iid, "\n  - ".join(bad)))
    return bad


class _NoShadow(object):
    """The stand-in when ticket_preflight cannot even be imported: every gate runs exactly as before."""

    def __init__(self, why):
        self.why = why

    def run(self, **kw):
        return self

    def gate(self, gid, fn, *a, **kw):
        kw.pop("judge", None)
        return fn(*a, **kw)

    def fields(self):
        return {}

    def finish(self):
        return "preflight did not run (%s); the door carries on" % self.why


def _preflight(door, iid, seat):
    """The door's ticket preflight (spec design/specs/2026-11-12-ticket-preflight-before-any-token.md section 7 tickets 3
    and 4): filing observes its existing gates through `.gate`, with their authority unchanged. A preflight that cannot
    load or run never shuts a door."""
    try:
        import ticket_preflight
        return ticket_preflight.Shadow(door, iid, seat)
    except Exception as e:      # noqa: BLE001  a preflight that cannot load never shuts a door
        return _NoShadow("%s: %s" % (type(e).__name__, e))


def _pf_items(w):
    try:
        import ticket_preflight
        return ticket_preflight.items_of(w)
    except Exception:           # noqa: BLE001  B10 then reads the ledger itself, or says UNMEASURED
        return None


def _judge_list(what):
    return lambda got: ("FAIL", "%s: %s" % (what, ", ".join(got))) if got else ("PASS", "")


def _say_shadow(pf, door=None, iid=None):
    """Print filing observations before any final refusal."""
    try:
        print(pf.finish())
    except Exception as e:      # noqa: BLE001
        print("preflight did not run (%s: %s); the door carries on" % (type(e).__name__, e))
    _say_refusal(door, iid)


def _say_refusal(door, iid):
    """Give stdout-only callers a final refusal line while SystemExit is in flight."""
    exc = sys.exc_info()[1]
    if door and isinstance(exc, SystemExit) and exc.code not in (0, None):
        code = exc.code if isinstance(exc.code, int) else 1
        why = _LAST_DIE[0] if _LAST_DIE else (exc.code if not isinstance(exc.code, int) else "")
        first = next((l.strip() for l in str(why).splitlines() if l.strip()), "the reason is on stderr above")
        print("REFUSED: %s %s (exit %d): %s" % (door, iid, code, first))


def _filing_owner():
    """The owner's authority for the filing gate: his words or his card. A standing ruling alone (--per-ruling) is not
    his authority on this ticket: any run can cite one (filing_gate.py, promise per-ruling-alone-is-not-the-owner)."""
    return bool(getattr(model, "OWNER_SAID", "") or getattr(model, "BY_CARD", ""))


def _did_it_look(sha):
    """-> the facts filing_gate.judge_did reads about `sha`: is it a commit, on origin/main, and not ledger-only."""
    cwd = os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT

    def run(*a):
        return subprocess.run(("git",) + a, cwd=cwd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    try:
        ref = gitindex_ref()
        if run("rev-parse", "--git-dir").returncode != 0:
            return {"looked": False, "why": "no git repository at %s" % cwd}
        if run("rev-parse", "--verify", "-q", ref + "^{commit}").returncode != 0:
            return {"looked": False, "why": "%s cannot be read at %s" % (ref, cwd)}
        r = run("rev-parse", "--verify", "-q", sha + "^{commit}")
        if r.returncode != 0:
            return {"looked": True, "exists": False}
        full = r.stdout.strip()
        anc = run("merge-base", "--is-ancestor", full, ref)
        if anc.returncode not in (0, 1):
            return {"looked": False, "why": "merge-base exit %d" % anc.returncode}
        paths = run("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", "--diff-merges=first-parent", full)
        if paths.returncode != 0:
            return {"looked": False, "why": "diff-tree exit %d" % paths.returncode}
        files = [x for x in paths.stdout.split("\n") if x]
        return {"looked": True, "exists": True, "published": anc.returncode == 0, "sha": full,
                "ledger_only": bool(files) and all(f.startswith(_LEDGER_ONLY) for f in files)}
    except (OSError, subprocess.SubprocessError) as e:
        return {"looked": False, "why": "%s: %s" % (type(e).__name__, e)}


def _filing_door(door, iid, title, kind, args):
    """The filing gate at a door that makes work (`file`, `spawn`): -> the gate's Door when the event may be written;
    otherwise print the gate's text and exit (6 refused, 0 resolved with nothing filed, 2 two ways at once)."""
    import filing_gate
    unit = filing_gate.door_unit()
    d = filing_gate.at_door(door, iid, title, kind, unit=unit, owner=_filing_owner(),
                            program=os.environ.get("RM_FILING_PROGRAM", ""), not_now=getattr(args, "not_now", None),
                            did_it=getattr(args, "did_it", None), not_worth_it=getattr(args, "not_worth_it", None),
                            state_dir=filing_gate.state_dir(), facts_fn=lambda: filing_gate.facts(str(model.ROOT), unit),
                            look_sha=_did_it_look, judge_fn=_set_down_judge(), binds=_set_down_binds)
    if d.err:
        sys.stderr.write(d.err + "\n")
    if not d.go:
        print(d.text)
        sys.exit(d.rc)
    return d


def _set_down_judge():
    """The set-down judge (set_down_judge.door_judge), or None when it cannot be loaded: the door then files unjudged."""
    try:
        import set_down_judge
        return set_down_judge.door_judge
    except Exception as e:  # noqa: BLE001 - a dead judge never stops filing (filing gate page)
        sys.stderr.write("filing_gate: note: the set-down judge could not be loaded (%s: %s)\n" % (type(e).__name__, e))
        return None


def _set_down_binds():
    import set_down_judge
    return set_down_judge.binding()


def _filed_through_door(iid, d):
    """The event is written: a recorded refusal of this id is resolved as filed."""
    import filing_gate
    err = filing_gate.after_filed(filing_gate.door_unit(), filing_gate.state_dir(), iid, d.record)
    if err:
        sys.stderr.write(err + "\n")


def _test_scope(ev, title, effect, kind):
    """A filing whose acceptance test names a whole suite, or no test at all, is filed anyway (the owner 2026-11-20: never
    refuse a filing for its form). The fault and its narrow form print, and the filing event carries it as `test_scope`,
    which the item packet shows: the work run that first reads the ticket records the narrow check with `rimflow shape`
    before the work (roles/list_shape.md; design/specs/2026-12-04-tests-name-their-part/boundary.md). -> the fault or
    None."""
    import tests_name_their_part
    fault = tests_name_their_part.ticket_fault(title, effect, kind)
    if fault:
        ev["test_scope"] = fault
        print(fault)
    return fault


def cmd_file(args, seat):
    evs, w = load()
    pf = _preflight("file", args.id, seat)
    try:
        return _file(args, seat, w, pf, evs)
    finally:            # every attempt is a line, a refused one too; the lines print after the door's own output
        _say_shadow(pf, "file", args.id)


def _file_shape_handoff(ev):
    import handoff_record as HR
    import list_shape as LS

    if os.environ.get("RIMFLOW_LEDGER") and not os.environ.get(HR.ENV_JOURNAL):
        return  # a redirected ledger needs its own journal
    if LS.filer_owns(ev) or not LS.needs_shape_run(ev):
        return
    try:
        HR.write({"writer": "rimflow_file", "ticket": ev["id"], "ticket_state": "open",
                  "kind": "no outcome check and no route", "outcome": "refused", "reason": "no-check"})
    except (OSError, HR.Refused) as e:
        print("file %s: could not write the Shape hand-off: %s. The filing stands and the lane can read it from the ledger."
              % (ev["id"], e), file=sys.stderr)


def _file(args, seat, w, pf, evs=()):
    fg = _filing_door("file", args.id, args.title, args.kind, args)   # before any write (filing_gate.py)
    if args.id in w.items:
        # a-refusal-on-an-id-already-filed-resolves-with-evidence: the door passed and the work already has this item, so
        # an open refusal of this id is resolved as filed; the name gate below still refuses the existing id
        _filed_through_door(args.id, fg)
    name_note = pf.gate("A1", _mint_or_die, args.id, w)
    args.for_ = _unretire(args.for_)
    _reader_or_die(args.for_)
    ev = {"seat": seat, "event": "file", "id": args.id, "title": args.title,
          "kind": args.kind, "row": args.row, "target": args.target_field,
          "needs": args.needs, "spec": args.spec, "caused_by": args.caused_by}
    if getattr(args, "provider", None):
        ev["provider"] = args.provider
    if name_note:
        ev["name_note"] = list(name_note)
    if fg.record:
        ev["not_now"] = fg.record
    if getattr(args, "effect", None):
        ev["effect"], ev["effectSeen"] = _effect_gate(args.effect, getattr(args, "holds_why", None), None)
    fw = priority.flowworks_seat(args.id)
    if fw and args.for_ != fw:
        print("FlowWorks is %s's lane (infrastructure/state/flowworks_lane.json): filing %s for %s, not %s. File it and move on."
              % (fw, args.id, fw, args.for_))
        args.for_ = fw
    ev["for"] = args.for_
    _owed_trigger_gate(args, seat, ev)       # before any write: an owed line names what wakes it (owed.filing_fault)
    order = _filing_order(args, seat, w)     # checked before any write: a refused order writes nothing at all
    independent = (getattr(args, "independent", None) or "").strip()
    if independent:
        if order:
            die("file: --independent says no order is needed, and --blocked-on/--wait-until state one: give one of "
                "them. Nothing was written.")
        ev["independent"] = independent
    suspect = [] if order or independent else _order_suspected(args, seat, w, evs, ev)
    pf.run(kind=args.kind or "task", needs=args.needs or "offline", items=_pf_items(w))
    ev.update(pf.fields())
    _test_scope(ev, args.title, getattr(args, "effect", None), args.kind)
    if order:               # the model's own refusal of the order (a seat that may not block this item) writes nothing
        try:
            model.check_chain([{k: v for k, v in e.items() if v is not None and v != "" and v is not False}
                               for e in [ev] + order], _replay_now())
        except model.LedgerError as e:
            die("file refused: its order cannot be written: %s\nNothing was written." % e)
    if order:
        with lease.dispatch_lock():
            _write_one(ev)
            for oev in order:       # the same command, lock and shard: one --publish lands the ticket with its order
                _write_one(oev)
            _rerender_queue_views()
    else:
        _emit(ev, w, quiet=True)
    if suspect:             # the owner or the Conductor: filed, and the suspicion is a note on it (never a refusal)
        import order_signals
        _emit({"seat": seat, "event": "note", "id": args.id, "text": order_signals.note_text(suspect)}, w, quiet=True)
        print(order_signals.note_text(suspect))
    _filed_through_door(args.id, fg)
    _file_shape_handoff(ev)
    print("%s filed for %s, state proposed%s." % (args.id, args.for_, "".join(
        ", blocked on %s" % ", ".join([o["on"]] + (o.get("also_on") or [])) if o["event"] == "block" else
        ", waiting until %s" % o["until"] for o in order)))
    _say_order(w, args.id, order)
    pf.gate("F3", _prooflint_say, args.id, None, "filed",
            judge=lambda bad: ("UNMEASURED", "the lint could not run") if bad is None else _judge_list("proof lines the lane refuses")(bad))
    _replaces(args, seat, w)
    have = {n.lower() for n, _ in read_prose(args.id)}
    # CHARTER §The expensive list: "Only items on this list get spec/verify prose" (card 2, 2026-12-05). A ticket the
    # preflight read as off the list is asked for no prose; one it could not read (None) is asked as before.
    miss = None
    if getattr(pf, "expensive", None) is not False:
        miss = pf.gate("E1", lambda: [s for s in ("spec", "verify", "criteria") if s not in have],
                       judge=_judge_list("missing ##"))
    if miss:
        print("items/%s.md has no %s yet — worth adding, but it IS offered and can be "
              "claimed and started exactly as it stands."
              % (args.id, " or ".join("## " + m for m in miss)))
    # 🔑 THE ONE SECTION NOBODY ELSE CAN SUPPLY — owner's ruling, 2026-08-22:
    # *"the submitter should include any non-obvious information that should be
    # considered for V&V because of interdependencies that the submitter may only be
    # aware of themselves."* Prompted by name, never required — the whole point of the
    # ruling is that a missing field stops being a rejection.
    # ⚠️ `needs` DEFAULTS TO `offline`, which is a claim that nothing external is
    # required — and it is the field `priority.satisfiable()` uses to decide whether the
    # item is ever offered. A wrong one either hides work or offers unrunnable work.
    # Measured 2026-08-22: CHECK hand-corrected 45 items across 44 filings, almost all
    # to `bridge`. Prompted, never required — the filer knows and the default does not.
    # BUILD produces NOTHING for CHECK automatically (owner, 2026-08-27): not on finishing, not on
    # deploying, not "so it gets looked at". One thing earns a live check — a NEW or significantly
    # changed MECHANISM that has never once been observed running.
    # ⚠️ A PROMPT, NOT A GATE, and that is the ruling's own shape: the same conversation
    # DROPPED the proposal to enforce this in `file`, because the item it belongs to exists
    # to REDUCE gates. A refusal here would also be wrong on the merits — the exception is
    # real and only the filer can tell whether it applies.
    if args.needs in ("bridge", "game-up"):
        print("")
        print("🔴 A live check is owed only to a mechanism never once observed running.")
        print("   Answer in one line, in the")
        print("   item: which NEW mechanism has never been seen? ⚠️ The MECHANISM, not this")
        print("   instance — a 49th pawnkind built like the other 48 has been observed. A")
        print("   roster, a stat, a texPath, what a patch matched: offline, close it yourself.")
    if not args.needs:
        print("⚠️  needs is `offline` by default — a claim that nothing external is "
              "required.")
        print("   If this wants a window, restamp it now, in this turn:")
        print("     python3 src/RimMandrake/rimflow/cli.py needs %s --to "
              "<deploy|game-up|bridge|harvest|owner>" % args.id)
    if "watch out" not in have and args.for_ != seat:
        print("")
        print("🔑 Worth adding — nobody else can supply this:")
        print("   ## Watch out")
        print("     what else reads this def, what load order affects it, what a")
        print("     passing verify would still miss. You are the only one who knows")
        print("     what you were looking at when you filed it.")
        print("   items/%s.md   (optional; the item is already claimable)" % args.id)
    return 0


def cmd_file_set(args, seat):
    """`rimflow file-set <plan.json>`: file several tickets with their order as one act: every file event and every
    block in this seat's shard, checked as one chain first, so one --publish lands the set whole and no lane sees one
    ticket without its order. Each file event carries the set's id (`set`). A refusal writes nothing. Page:
    design/specs/2026-11-30-file-carries-its-order/boundary.md (order_signals.plan_problems)."""
    import order_signals
    _, w = load()
    try:
        with open(args.plan, encoding="utf-8") as fh:
            plan = json.load(fh)
    except (OSError, ValueError) as e:
        die("file-set: the plan %s cannot be read (%s: %s). Nothing was written." % (args.plan, type(e).__name__, e))
    probs, order_ids = order_signals.plan_problems(plan, set(w.items))
    if probs:
        die("file-set refused, nothing was written:\n  - " + "\n  - ".join(probs))
    by_id = {t["id"]: t for t in plan["tickets"]}
    set_id = (plan.get("set") or "").strip() or "SET-%s" % order_ids[0]
    out, doors = [], {}
    for iid in order_ids:              # every door and every check first: a refusal of the last writes nothing
        t = by_id[iid]
        a = argparse.Namespace(not_now=t.get("not_now") or plan.get("not_now"), did_it=None, not_worth_it=None)
        doors[iid] = _filing_door("file", iid, t["title"], t.get("kind") or "task", a)
        name_note = _mint_or_die(iid, w)
        reader = _unretire(t["for"])
        _reader_or_die(reader)
        ev = {"seat": seat, "event": "file", "id": iid, "title": t["title"], "kind": t.get("kind") or "task",
              "row": t.get("row"), "target": t.get("target") or "v1", "needs": t.get("needs"), "spec": t.get("spec"),
              "caused_by": t.get("caused_by") or plan.get("caused_by"), "for": reader, "set": set_id,
              "independent": (t.get("independent") or "").strip() or None}
        if name_note:
            ev["name_note"] = list(name_note)
        if doors[iid].record:
            ev["not_now"] = doors[iid].record
        if t.get("effect"):
            ev["effect"], ev["effectSeen"] = _effect_gate(t["effect"], t.get("holds_why"), None)
        out.append(ev)
        ons = t.get("blocked_on") or []
        ons = list(dict.fromkeys([ons] if isinstance(ons, str) else ons))
        if ons:
            bev = {"seat": seat, "event": "block", "id": iid, "kind": "item", "on": ons[0],
                   "reason": t.get("block_reason") or "file-set %s: follows %s" % (set_id, ", ".join(ons))}
            if ons[1:]:
                bev["also_on"] = ons[1:]
            out.append(bev)
    clean = [{k: v for k, v in e.items() if v is not None and v != ""} for e in out]
    try:
        model.check_chain(clean, _replay_now())
    except model.LedgerError as e:
        die("file-set refused: the set cannot be written: %s\nNothing was written." % e)
    with lease.dispatch_lock():
        for ev in clean:
            _write_one(ev)
        _rerender_queue_views()
    for iid in order_ids:
        _filed_through_door(iid, doors[iid])
        print("%s filed for %s in set %s, state proposed." % (iid, by_id[iid]["for"], set_id))
        print("  " + order_signals.order_line(w, iid, clean))
    return 0


def _order_suspected(args, seat, w, evs, ev):
    """-> the order signals of a filing that states no order (order_signals.at_filing), [] when none fires. A helper
    run's filing is returned to it here, with the evidence, and nothing is written (a fault of form: the run repairs it
    at once). The owner's and the Conductor's filing is never refused: -> the signals, which it files as a note. Page:
    design/specs/2026-11-30-file-carries-its-order/boundary.md."""
    import filing_gate
    import order_signals
    prose = order_signals.prose_text(args.id, model)
    new = order_signals.Ticket(args.id, args.title, prose, frozenset(order_signals.refs_of(prose)),
                               (ev["effect"],) if ev.get("effect") else (), args.caused_by, None)
    unit = filing_gate.door_unit()
    def exists(p):
        import list_effect
        return os.path.exists(os.path.join(list_effect.check_root(), p))
    sigs = order_signals.at_filing(new, w, evs, exists,
                                   (os.environ.get("RM_ROLE_UNIT") or "").strip() or None, seat,
                                   lambda iid: order_signals.prose_text(iid, model))
    if not sigs:
        return []
    if unit and not _filing_owner() and not os.environ.get("RM_FILING_PROGRAM", ""):
        text = order_signals.return_text(args.id, sigs)
        err = filing_gate.record_refusal(unit, filing_gate.state_dir(), args.id, args.title, args.kind,
                                         "order suspected (%s): file again with --blocked-on <ITEM> or --independent "
                                         "\"<why>\"" % ", ".join(sorted({s.kind for s in sigs})))
        if err:
            sys.stderr.write(filing_gate._err(err) + "\n")
        print(text + "\nThe return is recorded; this run must file it before it ends.")
        sys.exit(6)
    return sigs


def _owed_trigger_gate(args, seat, ev):
    """An owed line names a trigger a program reads (a dated wait, an outcome check, a timer) or a class (SHOW, HIS):
    no program works an owed line (list_shape.filer_owns), so on 2026-12-10 34 lines sat, 19 of them 7 to 24 days late
    (RIMMANDRAKE_CLASS_EACH_OWED_LINE_OR_NAME_ITS_WAKING_PROGRAM). A launched run is refused with the REPAIR line; the
    owner and the Conductor window go on with a form note (principal.py), and the owed view marks the line NO TRIGGER."""
    import principal
    wakes = getattr(args, "wakes", None)
    if args.kind != _owed().KIND:
        if wakes is not None:       # a principal goes on without the field; anyone else is refused
            principal.form("--wakes dropped: it names what wakes an owed line, and %s is of kind %s" % (args.id, args.kind),
                           refusal="REFUSED (form): --wakes goes with --kind owed. Nothing was written.\n"
                                   "REPAIR: add --kind owed, or drop --wakes.", event=ev, seat=seat, die=die)
        return
    fault = _owed().filing_fault(getattr(args, "wait_until", None), getattr(args, "effect", None), wakes)
    if fault:
        principal.form(fault[0], refusal="REFUSED (form): %s %s. Nothing was written.\n%s" % (args.id, fault[0], fault[1]),
                       event=ev, seat=seat, die=die)
    w = _owed().wakes_of(wakes) if wakes is not None else None
    if w:
        ev["wakes"] = w


def _say_order(w, iid, written):
    import order_signals
    print(order_signals.order_line(w, iid, written))


def _filing_order(args, seat, w):
    """-> [block event, wait event] that `file --blocked-on/--wait-until` writes after the file event, each checked as
    `block` and `wait` check it, or `die` before anything is written. Failure that happened, 2026-11-30: a run filed 19
    ordered tickets and wrote their order in later publishes; a lane took one in the gap
    (design/specs/2026-11-30-file-carries-its-order/boundary.md)."""
    out = []
    ons = getattr(args, "blocked_on", None) or []
    if ons:
        why = getattr(args, "block_reason", None) or "filed in order: follows %s" % ", ".join(dict.fromkeys(ons))
        out.append(_block_event(w, seat, args.id, why, ons, getattr(args, "block_until", None), None, None))
    elif getattr(args, "block_until", None) or getattr(args, "block_reason", None):
        die("file: --block-until and --block-reason go with --blocked-on <ITEM> (the predecessor). Nothing was written.")
    if getattr(args, "wait_until", None):
        if not (getattr(args, "wait_reason", None) or "").strip():
            die("file --wait-until takes --wait-reason \"<who acts next and on what>\". Nothing was written.")
        out.append(_wait_event(seat, args.id, args.wait_until, args.wait_reason))
    elif getattr(args, "wait_reason", None):
        die("file: --wait-reason goes with --wait-until <date>. Nothing was written.")
    return out


def _effect_gate(check, holds_why, filed_ts):
    """-> (check, seen) for an outcome check that can be seen failing, or `die` with the refusal and its path to pass
    (list_effect.attach_gate). Nothing is written on a refusal."""
    import list_effect
    seen, refusal = list_effect.attach_gate(check, list_effect.check_root(), filed_ts=filed_ts, holds_why=holds_why)
    if refusal:
        die(refusal + "\nNothing was written.")
    return check.strip(), seen


def cmd_effect(args, seat):
    """`rimflow effect <ID> --check "<check>" [--holds-why ...] | --clear`: give an item its outcome check (the
    list_effect tick closes it when the check holds), or remove it."""
    _, w = load()
    it = w.items.get(args.id)
    if it is None:
        die("effect: %s has never been filed." % args.id)
    if it.state in model.TERMINAL:
        die("effect: %s is %s already; a closed item takes no outcome check." % (args.id, it.state))
    if bool(args.clear) == bool(args.check):
        die("effect: give --check \"<check>\" or --clear (one of them).")
    ev = {"seat": seat, "event": "effect", "id": args.id}
    if args.clear:
        ev["cleared"] = True
    else:
        ev["check"], ev["seen"] = _effect_gate(args.check, args.holds_why, model.epoch(it.created_at))
    _emit(ev, w, quiet=True)
    if args.clear:
        print("%s: outcome check removed." % args.id)
    else:
        seen = ev["seen"]
        print("%s: outcome check %s (seen %s%s). The list_effect tick closes it when the check holds."
              % (args.id, ev["check"], seen["verdict"], (" at " + seen["rev"]) if seen.get("rev") else
                 (": " + seen["why"]) if seen.get("why") else " now"))
    return 0


def cmd_shape(args, seat):
    """`rimflow shape <ID> --parts '<json>' [--size small|large]` | `--enter` | `--leave`: the ticket split and its naming for intake.
    --parts writes the split, each part a check with its fooled_by line or a route, and the item's one outcome check
    derived from them; an unshaped split writes nothing and names the repair. --enter names an item for Work intake, --leave takes the naming
    off (list_shape.py)."""
    import list_effect
    import list_shape
    _, w = load()
    it = w.items.get(args.id)
    if it is None:
        die("shape: %s has never been filed." % args.id)
    if it.state in model.TERMINAL:
        die("shape: %s is %s already; a closed item is not shaped." % (args.id, it.state))
    if bool(args.enter) + bool(args.leave) + bool(args.parts) != 1:
        die("shape: give --parts '<json list>', --enter or --leave (one of them).")
    ev = {"seat": seat, "event": "shape", "id": args.id}
    if args.leave:
        if not it.shape_named:
            print("%s: not named for intake. Nothing was written." % args.id)
            return 0
        ev["leave"] = True
        _emit(ev, w, quiet=True)
        print("%s: its naming for intake is taken off. It is due again only by its age or a new --enter." % args.id)
        return 0
    if args.enter:
        f = list_shape.facts(it)
        checked = bool(f.get("effect")) and not list_shape.route_ok(f.get("route"))
        if not list_shape.needs_shape_run(f) and not checked:
            print("%s: not named; it needs no intake (%s). Nothing was written."
                  % (args.id, list_shape.due(f, {}, 0)[1]))
            return 0
        ev["enter"] = True
        _emit(ev, w, quiet=True)
        if checked:     # the lane's `reshape` advice: an old item with a check gets one Work run when its wait passes
            print("%s: named for its second look: it carries an outcome check; when its dated "
                  "wait has passed and the check still fails, the Workshop Pipeline gives it one Work run." % args.id)
            return 0
        print("%s: named for intake. Its Workshop work run records the shape." % args.id)
        return 0
    parts, why = list_shape.read_parts(args.parts)
    if why:
        die("shape refused: %s.\nNothing was written." % why)
    why = list_shape.home_first(args.id, (it.home or {}).get("home") if isinstance(it.home, dict) else None,
                                unit=(os.environ.get("RM_ROLE_UNIT") or "").strip())
    if why:
        die("shape refused: %s\nNothing was written." % why)
    filed = model.epoch(it.created_at)
    root = list_effect.check_root()
    fields, said = list_shape.write_fields(
        args.id, parts, args.size,
        lambda check, holds_why: list_effect.attach_gate(check, root, filed_ts=filed, holds_why=holds_why))
    if fields is None:
        die("shape refused: %s\nNothing was written. Repair the split and run the same command again." % said)
    ev.update(fields)
    _emit(ev, w, quiet=True)
    print("%s: shaped, %d part(s), size %s; its outcome check: %s" % (
        args.id, len(fields["parts"]), fields["size"], fields.get("check") or "none (every part is routed)"))
    for n in said:
        print("NOTE: " + n)
    return 0


def cmd_home(args, seat):
    """`rimflow home <ID> --home H --group G --flag F [--reason R]` | `--from rows.tsv`: the home of a list ticket
    (list_home.py). One bad row writes nothing. A row that the ledger already carries, or of a closed item, is skipped."""
    import list_home
    _, w = load()
    if bool(args.from_file) == bool(args.id):
        die("home refused: give one ID, or --from <rows file>. Nothing was written.")
    if args.from_file:
        try:
            with open(args.from_file, encoding="utf-8") as f:
                rows, bad = list_home.read_rows(f.read(), lambda i: i in w.items)
        except OSError as e:
            rows, bad = [], ["the rows file cannot be read: %s" % e]
    else:
        got, why = list_home.fields(args.home, args.group, args.flag, args.reason)
        if args.id not in w.items:
            why = "it has never been filed"
        rows, bad = [(args.id, got)], ["%s: %s" % (args.id, why)] if why else []
    if bad:
        die("home refused: %s\nNothing was written. Repair and run the same command again." % "\n".join(bad))
    n = kept = 0
    for iid, got in rows:
        it = w.items[iid]
        if it.state in model.TERMINAL:
            print("%s: %s already; a closed item takes no home. Skipped." % (iid, it.state))
        elif list_home.same(it.home, got):
            kept += 1
        else:
            # the verb moves no state, so one replay above covers every row: a replay for each row is about 5 s each
            ev = {"seat": seat, "event": "home", "id": iid}
            ev.update({k: v for k, v in got.items() if v})
            _stamp_role_unit(ev)
            _stamp_session(ev)
            del model.OVERRIDE_NOTICES[:]       # the replay above left old events' notices; this write crosses no boundary
            _stamp_owner_and_override(ev)
            try:
                model.append(ev)
            except model.LedgerError as e:
                die(str(e))
            n += 1
    if n:
        _rerender_queue_views()
    print("home: %d written, %d already so, of %d row(s)" % (n, kept, len(rows)))
    return 0


def _card_owed_or_die(args, evs):
    """A consequence a card's picked option states ("needs bigger art") is work owed: the close's words must name each
    one, saying where it was done or filed (RIMMANDRAKE_RECORD_CARD_OPTION_TEXT_LABEL_LOST_THE_ART)."""
    import card_capture
    cards = card_capture.item_cards(args.id, evs=evs)
    if not cards:
        return
    said = " ".join(x for x in (model.AGENT_WHY, model.OWNER_SAID, model.BY_CARD, getattr(args, "no_code", None) or "") if x)
    missing = card_capture.close_missing(said, cards)
    if missing:
        die("close refused: %s was decided by card, and the card's picked option states work this close does not "
            "account for:\n%s\n\nPath to pass: name each one in the close's words, with where it was done or filed, e.g.\n"
            "    --why \"%s: done in <path or sha> | filed <ITEM_ID>\"\n"
            "The card's whole text: python3 src/RimMandrake/rimflow/card_capture.py show %s\n"
            "Not built? Build it now, test first, then close. Only when test-2 evidence stops you (CLAUDE.md §Touching "
            "code has a cost), leave the item open with a `LEFT OPEN:` note that names the evidence."
            % (args.id, "\n".join("  - " + m for m in missing),
               re.sub(r"^needs\s+(to\s+)?", "", missing[0]), args.id))


def _move_prose_to_closed(iid):
    """After `iid` goes terminal, move its live prose to `items/closed/` if any
    exists there — so `items/*.md` stays the LIVE glob CHARTER.md documents
    ("on close/drop/supersede the prose moves to items/closed/<ID>.md"), which
    until LIVE_ITEM_GLOB_DRIFT_1 (2026-09-21) no code actually did: `close`,
    `drop` and `supersede` only ever wrote the ledger event, so the move was a
    manual `git mv` every closing seat had to remember and 32 of 181 files had
    not — pure drift, not a conditional bug in one path.

    Plain filesystem rename, not `git mv` — this repo's working tree is shared
    live by several concurrent agents, and shelling out to git here would take
    an index lock for a rename the caller is about to commit anyway. The new
    path is left for the caller (or the caller's own commit) to `git add`
    alongside the removed old path — both explicit, per CLAUDE.md's git rules.

    -> (rel_old, rel_new) if a file was moved, else None (no prose, or it is
    already sitting in items/closed/ — never clobber an existing file there).
    """
    live = os.path.join(model.ITEMS, "%s.md" % iid)
    if not os.path.isfile(live):
        return None
    closed = os.path.join(model.CLOSED, "%s.md" % iid)
    if os.path.exists(closed):
        return None
    os.makedirs(model.CLOSED, exist_ok=True)
    os.rename(live, closed)
    ledger_landing.wrote(live)
    ledger_landing.wrote(closed)
    return (os.path.relpath(live, model.ROOT), os.path.relpath(closed, model.ROOT))


def cmd_claim(args, seat):
    """`claim` — take the item AND a lease on it, and START it (rimflow redesign step 3).

    🔴 `claim` USED TO RE-ADVERTISE THE ITEM. The model's `claim` sets owner and lands in
    `ready` ("always reaches ready", 2026-08-21), and `rank()` offers exactly `ready` — so
    claiming made an item the thing `next` handed out, to every subagent of the window
    (system doc §3.4: 36 of 40 `ready` items were claimed and never started). Now the
    command writes, under the dispatcher lock: `lease take` (or `renew` with `--token`,
    for the holder of a reservation `next` made), then `claim`, then `start`. The item is
    `doing` under a live lease and nobody is offered it.

    ⚠️ The MODEL's `claim` is unchanged on purpose: replaying the 200+ historical claims
    as anything but `ready` would silently migrate the board, which step 3 must not do.
    And an OLD clone reading these events still sees `claim` then `start` -> `doing`.
    `start` still works on its own for scripts; a bare `start` takes no lease.
    Items in any other state (built, validated) keep the old single `claim` event.
    """
    try:
        return _claim(args, seat)
    except SystemExit:
        _say_refusal("claim", args.id)
        raise


def _start_door(w, it, seat, now, verb, args):
    """The one start check at the ledger's door (start_check.py; design/specs/2026-11-30-one-start-check/boundary.md).
    -> {} for a ticket that may start, {"despite_park": why} for a parked one that the Conductor or the owner passes
    (--despite-park, or a hand launch's RM_START_DESPITE_PARK for this one ticket); else die()s with the refusal, which
    names the blocker and the two ways to pass. A launched run never passes --despite-park."""
    import principal
    import start_check as SC
    pk = SC.check(w.items, it, now, SC.route_of(it.id) if it is not None else None)
    if pk is None:
        return {}
    if pk.kind == "ordered":        # an order is changed by its own verb; no flag and no carried pass passes it
        die(SC.refusal(it.id, pk, verb))
    why = (getattr(args, "despite_park", None) or "").strip()
    if why:
        if principal.who(seat=seat) is None:
            die("REFUSED: %s %s %s: a launched run, or a seat that is not the Conductor window or the owner, never "
                "gives this flag (%s). %s" % (verb, it.id, SC.FLAG, os.environ.get("RM_ROLE_UNIT") or "seat %s" % seat,
                                              SC.refusal(it.id, pk, verb)))
        return {"despite_park": why}
    carried = SC.carried(it.id)
    if carried:
        return {"despite_park": "the Conductor's hand launch passed the park (%s): %s" % (pk.why, carried)}
    die(SC.refusal(it.id, pk, verb))


def _claim(args, seat):
    tok = getattr(args, "token", None)
    held = None
    with lease.dispatch_lock():
        evs, w = load()
        it = w.items.get(args.id)
        now = model.epoch_now()
        start_fields = {}
        if it is not None and it.state != "doing":      # a claim that starts work: the one start check
            start_fields = _start_door(w, it, seat, now, "claim", args)
        rel = priority.release_reason(w, it, now) if it is not None else None
        if rel:     # the block ended by its own rule: the claim writes that down, so the books stop calling it blocked
            _write_one({"seat": seat, "event": "unblock", "id": args.id, "reason": "auto: " + rel})
        if it is not None and it.state in ("proposed", "ready", "doing"):
            if tok:
                exp = lease.expires_at(now)
                _write_one({"seat": seat, "event": "lease", "id": args.id,
                            "action": "renew", "token": tok, "expires": exp,
                            "ts": model.stamp(now)})
                held = {"id": args.id, "token": tok, "expires": exp}
            else:
                cur = it.lease if (it.lease and model.lease_status(it, now) == "live") else None
                mine = (os.environ.get("RM_ROLE_UNIT") or "").strip()
                holder = (cur.get("role_unit") or "").strip() if cur else ""
                if cur and mine and holder == mine:
                    exp = lease.expires_at(now)
                    _write_one({"seat": seat, "event": "lease", "id": args.id,
                                "action": "renew", "token": cur["token"], "expires": exp,
                                "ts": model.stamp(now)})
                    held = {"id": args.id, "token": cur["token"], "expires": exp}
                elif cur and mine and holder and _successor_passes(evs, it, holder, mine):
                    _write_one({"seat": seat, "event": "lease", "id": args.id,
                                "action": "release", "token": cur["token"],
                                "ts": model.stamp(now)})
                    held = _take_lease(it, seat, now)
                else:
                    held = _take_lease(it, seat, now)
            if it.state != "doing":
                _write_one(dict({"seat": seat, "event": "claim", "id": args.id}, **start_fields))
                _write_one(dict({"seat": seat, "event": "start", "id": args.id}, **start_fields))
        else:
            _write_one(dict({"seat": seat, "event": "claim", "id": args.id}, **start_fields))
        _rerender_queue_views()
    it = _replay_now().items.get(args.id)
    print("claim %s -> %s" % (args.id, it.state if it else "?"))
    if rel:
        print("unblocked %s: %s" % (args.id, rel))
    if start_fields.get("despite_park"):
        print("⚠️  %s is parked; started anyway: %s" % (args.id, start_fields["despite_park"]))
    _print_lease(held)
    return 0


def _lease_verb(action):
    """`renew` / `release` — the token holder's two verbs. Refusals (wrong token, expired
    lease on renew, already released) are `model._apply_lease`'s, printed verbatim."""
    def run(args, seat):
        with lease.dispatch_lock():
            now = model.epoch_now()
            ev = {"seat": seat, "event": "lease", "id": args.id, "action": action,
                  "token": args.token, "ts": model.stamp(now)}
            if action == "renew":
                ev["expires"] = lease.expires_at(now)
            _write_one(ev)
            _rerender_queue_views()
        if action == "renew":
            print("renewed %s until %s (renew again within %d min)"
                  % (args.id, ev["expires"], lease.RENEW_EVERY_S // 60))
        else:
            print("released %s — it is offerable again (a `doing` item comes back "
                  "through `next`'s git check)" % args.id)
        return 0
    return run


def cmd_block(args, seat):
    """`block [--on X [--until built|validated|done]]` (RIM-1).
    ONE blocker per item: a second `block` REPLACES the first (target, level and reason),
    and says so. Waiting on several items at mixed levels is not supported; name the one
    that gates, and the rest in --reason.
    Refuses, on the writing path only, a self wait and a cycle of LIVE waits. A target
    already at the requested level ends no cycle and is accepted (shown as ended). A
    target never filed, or dropped/superseded, is WARNED (recording an abandoned
    prerequisite is legitimate) and the dead one is shown as `confirm` at once.
    Merged histories the write path never saw are flagged at read time
    (priority.block_diagnostics, in `why` and `next --bench`)."""
    _, w = load()
    ev = _block_event(w, seat, args.id, args.reason, getattr(args, "on", None), getattr(args, "until", None),
                      getattr(args, "kind", None), getattr(args, "lift_at", None))
    _emit(ev, w, quiet=True)
    after = _replay_now()
    it = after.items.get(args.id)
    print("block %s -> %s" % (args.id, it.state if it else "?"))
    e = priority.frontier_entry(after, it) if it is not None else None
    if e:
        print("⚠️  already ended: " + priority.frontier_line(it, e[0], e[1]))
    return 0


def _block_event(w, seat, iid, reason, ons, until, kind, lift_at):
    """-> the block event of `iid` that `rimflow block` writes, checked against world `w`, or `die` with the refusal.
    Writes nothing: `block` and `file --blocked-on` emit it (design/specs/2026-11-30-file-carries-its-order)."""
    ons = list(dict.fromkeys(ons or []))
    on = ons[0] if ons else None
    if kind and kind != "item" and ons:
        die("`block --on` names predecessor items, so it is --kind item (got --kind %s)." % kind)
    if kind == "item" and not ons:
        die("`block --kind item` needs --on <ITEM> (the predecessor).")
    if (kind == "time") != bool(lift_at):
        die("`block --kind time` takes --lift-at <ISO time or YYYY-MM-DD>, and --lift-at only goes with --kind time.")
    if lift_at:
        e = model.iso_epoch(lift_at)
        if e is None:
            die("block --lift-at %r is not a date (YYYY-MM-DD or ISO time)." % lift_at)
        lift_at = datetime.datetime.fromtimestamp(e, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if until and not on:
        die("`block --until` is a level OF the --on item; give --on <ITEM>.")
    # a block must name the event that lifts it (redesign_2026-11-06 §3.4, RIMFLOW_SYNC_STORE_LEDGER_DIFF_NIGHTLY): kind
    # other, written or implied, names none and nothing would ever release it (180 of them were standing). Refused here,
    # on the writing path: the old events still replay and `unblock` still lifts them.
    if (kind or ("item" if ons else "other")) == "other":
        die("`block` refused: kind other names no lift event, so nothing would ever release it. Say what lifts it: "
            "--on <ITEM> (a predecessor), --kind time --lift-at <date>, --kind owner (he decides), or --kind "
            "judge|live|external.")
    cur = w.items.get(iid)
    if cur is not None and cur.blocked:
        print("replaces the current block: on %s (until %s): %s"
              % (cur.blocked_on or "(nothing named)",
                 (cur.blocked_until or "done") if cur.blocked_on else "-",
                 fulltext.clip(cur.blocked_reason, 100, "rimflow show %s" % cur.id)))
    for on in ons:
        tgt = w.items.get(on)
        if on == iid:
            die("cycle refused: %s -> %s. An item cannot wait on itself." % (on, on))
        if tgt is None:
            # another clone may have filed it unpulled; the frontier resolves it at read time
            sys.stderr.write("⚠️  %s has never been filed here, so nothing will report it "
                             "done until it is (`git pull`, or file it).\n" % on)
        elif tgt.superseded_by and "cycle" in (priority.follow(w, on)[1] or ""):
            die("block refused: %s: it can never deliver. Name the item that will." % priority.follow(w, on)[1])
        elif tgt.state in priority.DEAD and tgt.superseded_by and priority.follow(w, on)[0] is not None:
            succ = priority.follow(w, on)[0]
            sys.stderr.write("%s was superseded; the block follows %s (`%s`) and lifts when it reaches %s%s.\n"
                             % (on, succ.id, succ.state, until or "done",
                                "; it is dropped, so it shows as `confirm`" if succ.state == "dropped"
                                and not priority.ended_by_drop(succ) else ""))
            cyc = ([iid, on, iid] if succ.id == iid else
                   None if succ.state in priority.SATISFIES.get(until or "done", ("done",)) else
                   priority.wait_cycle(w, iid, succ.id))
            if cyc:
                die("cycle refused: %s. Nothing on it could ever finish first." % " -> ".join(cyc))
        elif tgt.state in priority.DEAD:
            sys.stderr.write("⚠️  %s is `%s`; it will never deliver%s. Recorded anyway; it "
                             "shows as `confirm` until you decide.\n"
                             % (on, tgt.state, (" (successor %s)" % tgt.superseded_by)
                                if tgt.superseded_by else ""))
        elif tgt.state not in priority.SATISFIES[until or "done"]:
            cyc = priority.wait_cycle(w, iid, on)
            if cyc:
                die("cycle refused: %s. Nothing on it could ever finish first."
                    % " -> ".join(cyc))
    on = ons[0] if ons else None
    ev = {"seat": seat, "event": "block", "id": iid, "reason": reason, "on": on,
          "until": until if until != "done" else None}   # default stays old-reader-identical
    for k, v in (("kind", kind), ("lift_at", lift_at), ("also_on", ons[1:] or None)):
        if v:
            ev[k] = v
    return ev


def cmd_unblock(args, seat):
    """`rimflow unblock <ID> [--reason R] [--note TEXT]`: lift a block, optionally writing one note in the same act."""
    rc = _simple("unblock", (("reason", "reason"),))(args, seat)
    note_text = (getattr(args, "note", None) or "").strip()
    if rc == 0 and note_text:
        _, w = load()
        _emit({"seat": seat, "event": "note", "id": args.id, "text": note_text}, w, quiet=True)
    return rc


def cmd_wait(args, seat):
    """A dated wait on a slow external (RO2)."""
    with lease.dispatch_lock():
        _, w = load()
        if args.id not in w.items:
            die("%s has never been filed." % args.id)
        ev = _wait_event(seat, args.id, args.until, args.reason)
        _emit(ev, w, quiet=True)
    print("wait %s until %s" % (args.id, ev["until"]))
    try:
        import job_result as JR
        faults = JR.check_wait_reason({"item": args.id, "kind": "date", "until": ev["until"], "reason": args.reason})
        if faults:
            print("BINDING LANGUAGE NOTE (wait reason recorded, nothing refused):", file=sys.stderr)
            for fault in faults:
                print("  " + fault, file=sys.stderr)
    except Exception:  # noqa: BLE001  binding-language note on wait never blocks or breaks a wait
        pass
    return 0


def _wait_event(seat, iid, until_arg, reason):
    """-> the wait event of `iid` that `rimflow wait` writes, or `die` with the refusal (a date that cannot be read or
    is not ahead of now). Writes no ledger event: `wait` and `file --wait-until` emit
    it (design/specs/2026-11-30-file-carries-its-order)."""
    day = model.iso_epoch(until_arg)
    if day is None:
        die("wait --until %r is not a date (YYYY-MM-DD or ISO time). A wait with no date is a block." % until_arg)
    until = datetime.datetime.fromtimestamp(day, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if day <= model.epoch_now():
        die("wait --until %s is not ahead of now: a wait frees a place only while its date runs." % until)
    return {"seat": seat, "event": "wait", "id": iid, "until": until, "reason": reason}


def _print_frontier(w, seat):
    """`next`'s standing reminder: this seat's blocks whose blocker has ended. The first
    FRONTIER_FULL in full, EVERY other one by id: nothing on the frontier is ever hidden."""
    ended = priority.block_frontier(w, seat=seat)
    if not ended:
        return
    print("")
    for f in ended[:priority.FRONTIER_FULL]:
        print(priority.frontier_line(*f))
    more = priority.frontier_overflow(ended, priority.FRONTIER_FULL)
    if more:
        print(more)


def _dependents(w, target):
    """-> [Item] open items whose live block waits on `target`, directly or through a supersession chain ending there."""
    out = []
    for it in w.items.values():
        if not (it.open and it.blocked) or it.id == target:
            continue
        for on in priority.block_ons(it):
            if on == target or getattr(priority.follow(w, on)[0], "id", None) == target:
                out.append(it)
                break
    return sorted(out, key=lambda i: i.id)


def _successor_refusal(w, iid, by):
    """-> why `iid` may not be superseded by `by` (unfiled, itself, or a supersession cycle), else None."""
    if by == iid:
        return "%s cannot supersede itself." % iid
    if by not in w.items:
        return ("%s has never been filed: a successor nothing can close would hold every block on %s for ever. "
                "File it first." % (by, iid))
    b, why = priority.follow(w, by)
    if b is None:
        return "%s cannot deliver: %s." % (by, why)
    if b.id == iid:
        return "supersession cycle refused: %s -> %s -> ... -> %s." % (iid, by, iid)
    return None


_DETACHED_ENDED_RX = re.compile(r"^DETACHED run (\S+) ended\b")
_SUCCESSOR_KEYS = ("continued_from", "resumed_from", "form_repair_of", "continue_root")


def _read_detached_record(unit):
    """-> the detached run record dict for `unit`, or None. Pure JSON read (never calls systemctl or SSH, never
    creates directories, and on a redirected test ledger reads only when RM_DISPATCHER_STATE is also set)."""
    if not unit or (os.environ.get("RIMFLOW_LEDGER") and not os.environ.get("RM_DISPATCHER_STATE")):
        return None
    if os.path.sep in unit or (os.path.altsep and os.path.altsep in unit) or ".." in unit:
        return None
    try:
        from . import doorbell
    except ImportError:
        import doorbell
    path = os.path.join(doorbell.state_dir(), "detached", unit + ".json")
    try:
        with open(path, encoding="utf-8") as fh:
            rec = json.load(fh)
        return rec if isinstance(rec, dict) else None
    except (OSError, ValueError):
        return None


def _successor_passes(evs, it, holder, mine):
    """-> reason string when launched run `mine` is a proven re-launched successor of live-lease `holder` on `it`,
    else None (RIMMANDRAKE_LEASE_CODEX_JOBS_AND_PASS_A_RELAUNCHED_SUCCESSOR_UNIT).
    Three proofs, each refusing a concurrent duplicate of the same item while `holder` is still running
    (2026-12-01 REDRAW_SMELTER 1796103149 and SAVE_PRISTINE 1796103765):
      1. Explicit lineage in detached run records (`continued_from`, `resumed_from`, `form_repair_of`, `continue_root`,
         or `holder`'s `resumed_by`), with `mine`'s record matching `it.id` when recorded.
      2. A ledger finish note on `it` (`DETACHED run <holder> ended ...`), which works across machines.
      3. `holder`'s local detached run record says `status == "finished"` (hand re-launch before the note lands)."""
    if not holder or not mine or holder == mine:
        return None
    mrec = _read_detached_record(mine)
    if mrec and mrec.get("item") and mrec.get("item") != it.id:
        return None                     # a run belonging to a different item never succeeds this item's lease
    if mrec:
        seen, queue, steps = {mine}, [(mrec, None)], 0
        while queue and steps < 16:
            cur, via = queue.pop(0)
            steps += 1
            for key in _SUCCESSOR_KEYS:
                parent = str(cur.get(key) or "").strip()
                if not parent or parent in seen:
                    continue
                if parent == holder:
                    return "a re-launched successor of %s (%s)" % (holder, via or key)
                seen.add(parent)
                prec = _read_detached_record(parent)
                if prec and (not prec.get("item") or prec.get("item") == it.id):
                    queue.append((prec, via or key))
    hrec = _read_detached_record(holder)
    if hrec and (not hrec.get("item") or hrec.get("item") == it.id):
        cur, seen, steps = hrec, {holder}, 0
        while cur and steps < 16:
            steps += 1
            nxt = str(cur.get("resumed_by") or "").strip()
            if not nxt or nxt in seen:
                break
            if nxt == mine:
                return "a re-launched successor of %s (resumed_by)" % holder
            seen.add(nxt)
            cur = _read_detached_record(nxt)
    if evs:
        for idx in getattr(it, "history", ()):
            if 0 <= idx < len(evs):
                ev = evs[idx]
                if ev.get("event") == "note":
                    m = _DETACHED_ENDED_RX.match(str(ev.get("text") or ""))
                    if m and m.group(1) == holder:
                        return "a re-launched successor after %s ended on the ledger" % holder
    if hrec and hrec.get("status") == "finished" and (not hrec.get("item") or hrec.get("item") == it.id):
        return "a re-launched successor after %s finished" % holder
    return None


def _lease_stops_end(w, iid, verb, seat, despite, args=None, evs=None):
    """None, or the refusal of a `drop`/`supersede`/`close`/`start` of an item that ANOTHER identity holds under a live
    lease; a `note` there only warns. Measured 2026-11-27: a pipeline sweep run dropped
    RIMMANDRAKE_GIVE_ONE_MOD_A_DIGEST_HOOK_SO_A_DIRTY_RESET_CAN_SHOW as not worth the touch 11 minutes after a work-bundle
    run claimed it; the bundle run built and proved the work, and its close was refused, because `dropped` is terminal
    (selftest_lease.py t_a_live_lease_of_another_run_stops_a_drop). Measured 2026-12-16: Codex and Gemini lane jobs and
    Conductor subagents worked the same tickets at once, and another run's `close` and bare `start` had no such door
    (RIMMANDRAKE_REFUSE_WORK_ON_A_TICKET_ANOTHER_LANE_LEASED; t_a_live_lease_of_another_run_stops_a_close_and_a_start).
    Identity is the launched run's unit (RM_ROLE_UNIT), "" for a window. The holder's own run goes on; a proven
    re-launched successor of an ended holder (`_successor_passes`), a principal (the owner or the Conductor window),
    any window's close or start (owner 2026-09-19, selftest_cli t_cross_seat_close_lands_and_names_the_ruling_seat) and
    a pipeline service's close (`*.service`: it closes on a check that holds) go on with one WARNING line, so only a
    rival launched run is refused a close or start; `--despite-lease "<why>"` goes on and its why rides the event's
    `override` (args._lease_override)."""
    it = w.items.get(iid)
    if it is None or not it.lease or model.lease_status(it, model.epoch_now()) != "live":
        return None
    holder = (it.lease.get("role_unit") or "").strip()
    mine = (os.environ.get("RM_ROLE_UNIT") or "").strip()
    if holder == mine and (mine or model.canonical(it.lease.get("seat")) == model.canonical(seat)):
        return None                     # its own run, or the window (same seat, no run) that took it
    who = "run %s" % holder if holder else "a window with no launched run"
    held = "%s is under a live lease of seat %s (%s), taken %s, until %s" % (
        iid, it.lease.get("seat"), who, it.lease.get("taken"), it.lease.get("expires"))
    if despite:
        print("%s despite the live lease: %s; why: %s" % (verb, held, despite), file=sys.stderr)
        if args is not None:
            args._lease_override = "despite the live lease of %s: %s" % (holder or "a window", despite)
        return None
    succ = _successor_passes(evs, it, holder, mine) if verb != "note" and holder and mine else None
    goes = ("a note strands nothing" if verb == "note" else "a principal's act" if principal.who(seat=seat) else
            "a window's act (owner 2026-09-19: any seat closes an item it has proven dead)"
            if verb in ("close", "start") and not mine else
            "the pipeline's close on a check that holds" if verb == "close" and mine.endswith(".service") else
            succ)
    if goes:
        print("WARNING: %s; the %s goes on as %s.%s" % (
            held, verb, goes,
            "" if verb == "note" or succ else " Its holder's work cannot then be closed or started again by it."),
            file=sys.stderr)
        return None
    strand = {"close": "a close now ends the item under its holder, and two workers built it",
              "start": "a start now puts a second worker on it"}.get(
        verb, "a %s now strands that work: an item that is `dropped` or `superseded` cannot be closed" % verb)
    return ("%s refused: %s. Its holder is working it, and %s. Leave the item to its holder (or write it a note), or "
            "wait until the lease lapses; if you know the holder is gone, pass --despite-lease \"<why>\"."
            % (verb, held, strand))


def cmd_drop(args, seat):
    """`drop <ID> --reason R [--successor S | --release-dependents]` (RIMFLOW_FIX_BLOCKS_LIFT_ON_CLOSE, redesign G6).
    A dropped item never delivers, so a drop while open blocks wait on it is REFUSED at write unless the dropper says
    what happens to them: `--successor S` records the drop as superseded by S (their blocks follow S and lift when S
    closes); `--release-dependents` with `--why` releases them (offered again at the next read; their next failure
    re-attributes). No automatic retry: the dropper decides, once."""
    evs, w = load()
    stop = _lease_stops_end(w, args.id, "drop", seat, getattr(args, "despite_lease", None), args, evs=evs)
    if stop:
        die(stop)
    succ = getattr(args, "successor", None)
    rel = bool(getattr(args, "release_dependents", False))
    if succ and rel:
        die("drop: --successor and --release-dependents are two answers to one question; give one.")
    if rel and not (model.AGENT_WHY or model.OWNER_SAID or model.BY_CARD or model.PER_RULING):
        die("drop --release-dependents needs --why \"<why they may run without it>\" (or owner provenance).")
    deps = _dependents(w, args.id)
    if succ:
        why = _successor_refusal(w, args.id, succ)
        if why:
            die("drop refused: " + why)
        ev = {"seat": seat, "event": "supersede", "id": args.id, "by": succ,
              "reason": "dropped; successor %s: %s" % (succ, args.reason)}
    else:
        if deps and not rel:
            die("drop refused: %d open item(s) wait on %s: %s.\n"
                "   It will never deliver. Say what happens to them:\n"
                "     --successor <ID>                       their blocks follow the item that replaces it\n"
                "     --release-dependents --why \"<why>\"     they are offered again at the next read"
                % (len(deps), args.id, ", ".join(i.id for i in deps)))
        ev = {"seat": seat, "event": "drop", "id": args.id, "reason": args.reason}
        if rel and deps:
            ev["release_dependents"] = True
    _emit(ev, w, quiet=True)
    it = _replay_now().items.get(args.id)
    print("drop %s -> %s%s" % (args.id, it.state if it else "?", (" (successor %s)" % succ) if succ else ""))
    if deps:
        print("%s %d dependent(s): %s" % ("released" if rel else "re-pointed to %s:" % succ, len(deps),
                                           ", ".join(i.id for i in deps)))
    _announce_unblocks(args.id)
    moved = _move_prose_to_closed(args.id)
    if moved:
        print("prose moved: %s -> %s — stage BOTH paths in your commit (./publish naming the ledger shard carries them)." % moved)
    return 0


def cmd_supersede(args, seat):
    """`supersede <ID> --by S`: refused when S is unfiled, is ID, or its own chain leads back to ID (a supersession
    cycle would hold every block on either for ever: priority.follow)."""
    evs, w = load()
    stop = _lease_stops_end(w, args.id, "supersede", seat, getattr(args, "despite_lease", None), args, evs=evs)
    if stop:
        die(stop)
    why = _successor_refusal(w, args.id, args.by)
    if why:
        die("supersede refused: " + why)
    return _simple("supersede", (("by", "by"), ("reason", "reason")))(args, seat)


def _simple(verb, extra=()):
    def run(args, seat):
        try:
            return _simple_run(verb, extra, args, seat)
        except SystemExit:
            if verb == "start":
                _say_refusal(verb, args.id)
            raise
    return run


def _simple_run(verb, extra, args, seat):
    evs, w = load()
    if verb == "reassign":
        args.to = _unretire(args.to)
    ev = {"seat": seat, "event": verb, "id": args.id}
    for field, attr in extra:
        ev[field] = getattr(args, attr, None)
    if verb == "start" and w.items.get(args.id) is not None and w.items[args.id].state != "doing":
        ev.update(_start_door(w, w.items[args.id], seat, model.epoch_now(), "start", args))
    if verb in ("start", "note"):
        stop = _lease_stops_end(w, args.id, verb, seat, getattr(args, "despite_lease", None), args, evs=evs)
        if stop:
            die(stop)
    ev["override"] = getattr(args, "_lease_override", None)
    _emit(ev, w, quiet=True)
    it = _replay_now().items.get(args.id)
    print("%s %s -> %s" % (verb, args.id, it.state if it else "?"))
    if seat == "OWNER" and any(getattr(args, f, None) for f in ("owner_said", "by_card", "per_ruling")):
        # owner card 2026-10-11: an owner flag makes the event his; say so at the write, not only in --help
        print("landed as seat OWNER in infrastructure/state/ledger/events/OWNER.jsonl (an owner flag; --publish lands "
              "it); a helper's own %s takes --why alone." % verb)
    # `drop` and `supersede` end an item just as `close` does, and anything waiting on
    # it is just as stranded — more so, since a dropped blocker will never deliver.
    if verb in ("drop", "supersede"):
        _announce_unblocks(args.id)
        moved = _move_prose_to_closed(args.id)
        if moved:
            print("prose moved: %s -> %s — stage BOTH paths in your commit (./publish naming the ledger shard carries them)." % moved)
    return 0


def _announce_unblocks(target):
    """Name the items whose live block on `target` has just ENDED: `target` reached the
    block's `--until` level (default done), or went dropped/superseded.

    🔴 A BLOCK NEVER LIFTS ITSELF. Measured 2026-08-24: `WEAPON_MONEY_ROLL_NOT_CEILING_1`
    sat blocked 43 h on `BARE_HANDS_REMEASURE_AFTER_LOAD_1`, done for 15 of them.

    ⛔ Deliberately does NOT auto-unblock. The blocker reaching its level is EVIDENCE that
    the block may be stale, never proof, and a dropped or superseded blocker will never
    deliver at all: those are named `confirm`. The seat still decides. This makes the
    news arrive at the one moment it is free; `next` and `why` keep repeating it after
    (priority.block_frontier), because a one-shot notice was missed for up to 21 days.
    """
    # ⚠️ NOT `_replay_now()`, on purpose. This is an ADVISORY printed after a write that
    # has already landed, so a ledger it cannot read must leave the write reported and
    # exit quietly — `_replay_now` would `die(2)` and make a successful close look failed.
    try:
        st = model.replay(model.read())                          # no path: see load()
    except Exception:                                            # noqa: BLE001
        return
    ended = priority.block_frontier(st, on=target)
    if not ended:
        return
    print("")
    print("🔑 %d item(s) BLOCKED ON %s, which is now `%s`. They will not lift themselves:"
          % (len(ended), target, ended[0][2].state))
    for f in ended:
        print("   " + priority.frontier_line(*f))
        print("     %s" % fulltext.clip(f[0].blocked_reason, 140, "rimflow show %s" % f[0].id))


def _unpublished_commit(sha):
    """-> the full sha when `sha` is a real commit in THIS clone that origin/main does not contain.

    Such a sha is a rebase victim: `./publish` rebases local commits onto origin, the recorded
    sha stops existing, and the close cites a commit nobody can find (CLOSE_SHAS_AUDIT_NAME_NO_COMMIT).
    A sha that does not resolve here (a foreign clone's, a fixture's) or a missing origin/main is
    NOT judged: unknown is not unpublished."""
    full = git("rev-parse", "--verify", "-q", sha + "^{commit}")
    ref = gitindex_ref()
    if not full or not git("rev-parse", "--verify", "-q", ref):
        return None
    try:
        subprocess.check_call(("git", "merge-base", "--is-ancestor", full, ref),
                              cwd=os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return full
    except OSError:
        return None
    return None


_HERE = os.path.dirname(os.path.abspath(__file__))
LIVE_HELP = ("what must stay alive, checked now and rechecked for good by the sweep: "
             "`unit=rm-foo.timer reading=<path> max_age=6h` | `unit=rm-foo.timer max_age=6h` | `hook=block_foo.py` | "
             "`role=Operations max_age=2d` | `once: <why>`")


def _sha_paths(sha):
    """-> the paths a commit changed | None when it does not resolve here (a sha is a literal at close)."""
    r = subprocess.run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", "--diff-merges=first-parent", sha], cwd=os.environ.get("RIMFLOW_GIT_CWD") or _HERE,
                       capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    return r.stdout.split("\n")[:-1] if r.returncode == 0 else None


def _sha_time(sha):
    r = subprocess.run(["git", "show", "-s", "--format=%ct", sha], cwd=os.environ.get("RIMFLOW_GIT_CWD") or _HERE,
                       capture_output=True, text=True,
                       timeout=60, stdin=subprocess.DEVNULL)
    return int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else 0


def _live_source(sha, path):
    import list_effect
    result = list_effect._git(os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT, "show", sha + ":" + path)
    return result.value if result.ok else None


def _infer_live(changes):
    """Infer one promise that covers the changed operational paths."""
    if not changes:
        return None
    timers = [(path, sha) for path, sha in changes if path.endswith(".timer")]
    paths = [path for path, _ in changes]
    if len(timers) == 1:
        path, sha = timers[0]
        if any(other not in (path, path.removesuffix(".timer") + ".service") for other in paths):
            return None
        source = _live_source(sha, path)
        if source is None:
            return None
        sources = [source]
        for other, commit in changes:
            if other != path:
                sibling = _live_source(commit, other)
                if sibling is None:
                    return None
                sources.append(sibling)
        declared = {line.strip() for text in sources for line in re.findall(r"^#\s*Live:[ \t]*(.+)$", text, re.M)}
        if declared:
            return next(iter(declared)) if len(declared) == 1 else None
        unit = os.path.basename(path)
        import deadman_check
        try:
            baseline = deadman_check.load_baseline(Path(_HERE, "live_baseline.txt"))
        except (OSError, ValueError):
            baseline = []
        known = [line for line in baseline if deadman_check.subject(line) == "unit=" + unit]
        if known:
            return known[0] if len(known) == 1 else None
        periods = re.findall(r"^OnUnit(?:In)?ActiveSec\s*=\s*(.*?)\s*$", source, re.M)
        if len(periods) == 1 and not re.search(r"^OnCalendar\s*=", source, re.M):
            period = re.fullmatch(r"([1-9][0-9]*)\s*(s|sec|min|h|d|w)?", periods[0])
            if period:
                # Use the same three-period allowance as the deadman baseline.
                seconds = {"s": 1, "sec": 1, "min": 60, "h": 3600, "d": 86400, "w": 604800}
                return "unit=%s max_age=%ds" % (unit, 3 * int(period[1]) * seconds[period[2] or "s"])
    elif len(changes) == 1:
        path, sha = changes[0]
        if path.startswith(".claude/hooks/") and path.endswith((".py", ".sh")) and _live_source(sha, path) is not None:
            return "hook=" + os.path.basename(path)
    return None


def _live_gate(verb, args, it, sha):
    """-> the live line to record | None. DONE MEANS RUNNING (LIVE_PROOF_ENFORCE_DONE_MEANS_RUNNING): a commit touching
    a hook, a unit, the schedule or the ops rules, an Operations alarm, or an item already holding a promise closes
    only on a line that holds right now. Everything else passes untouched: nobody classifies anything."""
    import live_line
    line = getattr(args, "live", None) or (it.live if it is not None else None)
    paths = _sha_paths(sha) if sha else None        # None: a --no-code close, no commit to read
    touched = live_line.needs_line(paths or [])
    alarm = it is not None and args.id.startswith(("OPS_", "LIVE_RESTORE_"))
    if not line and not touched and not alarm:
        return None
    if not line and alarm and not touched and paths and live_line.prose_only(paths):
        line = live_line.DESIGN_ONLY_LINE       # design prose only: nothing runs, recorded as such
    if not line and sha:
        line = _infer_live([(path, sha) for path in touched])
    sha_flag = "--sha %s" % shlex.quote(sha) if sha else "--no-code '<evidence>'"
    retry = "rimflow %s %s %s --live %s" % (verb, args.id, sha_flag, shlex.quote(line) if line else "<line>")
    if not line:
        args.close_retry = "Say what must stay alive, then retry with `%s`." % retry
        die("%s: %s needs a live line: %s.\n\nSay what must stay alive, and rimflow checks it now:\n"
            "    --live \"unit=rm-foo.timer reading=<path> max_age=6h\"\n    --live \"hook=block_foo.py\"\n"
            "    --live \"once: <why this is a real one-off>\"\nThis run can retry with `%s`."
            "\nNothing changed: the item is as it was."
            % (verb, args.id, ("%s touches %s" % (sha, touched[0])) if touched else "it is an Operations alarm",
               retry))
    why = live_line.check_where_run(line, not_before=_sha_time(sha) if sha else 0)
    if why:
        args.close_retry = "When it holds, retry with `%s`." % retry
        die("%s: %s: the live line does not hold: %s\nWhen it holds, this run retries with `%s`."
            "\nNothing changed." % (verb, args.id, why, retry))
    if paths is not None and not line.startswith("once:") \
            and all(p.startswith("infrastructure/state/ledger/") for p in paths):
        die("%s: %s changes only the ledger, so it cannot be what keeps %r alive. Name the commit that did the "
            "work. Nothing changed." % (verb, sha, line))
    return line


def _check_close_live(args, it, evs, seat):
    """Return (live line, pending exit code, refusal). A missing reading leaves the refusal empty."""
    import fcntl
    import list_effect as LE
    import live_line

    root = os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT
    got = LE.live_changes(it.id, root)
    if not got.ok:
        print("close: could not look at %s's published changes: %s" % (it.id, got.cause))
        return None, LE.LIVE_BLIND, None
    changes = got.value
    line = args.live or it.live
    declared = next((body for name, body in read_prose(it.id) if name.lower() == "live" and body), None) if not line else None
    if not changes and not declared:
        return _live_gate("close", args, it, None), None, None

    line = line or declared
    candidates = [line] if line else []
    latest = {}
    for path, sha, _, status in changes if not line else ():
        if path in latest:
            continue
        latest[path] = sha, status
        if status == "D" or not path.endswith((".service", ".timer")):
            continue
        unit = LE._git(root, "show", sha + ":" + path)
        if not unit.ok:
            print("close: could not look at %s's %s: %s" % (it.id, path, unit.cause))
            return None, LE.LIVE_BLIND, None
        candidates.extend(m.strip() for m in re.findall(r"^#\s*Live:[ \t]*(.+)$", unit.value, re.M))
    if not candidates and latest and all(status != "D" for _, status in latest.values()):
        inferred = _infer_live([(path, sha) for path, (sha, _) in latest.items()])
        if inferred:
            candidates.append(inferred)
    since = max((at for _, _, at, _ in changes), default=0)
    why = "no live line was declared"
    for line in candidates:
        why = live_line.check_where_run(line, not_before=since)
        if not why:
            return line, None, None

    where = changes[0][0] if changes else "the item's promise"
    repair = line or "<live line that holds>"
    if not line and where.endswith(".timer"):
        repair = "unit=%s max_age=<cadence>" % os.path.basename(where)
    note = "Live promise needed for %s: %s. To pass once it holds, run `rimflow close %s --no-code 'outcome check holds' --live %s`." % (
        where, why, it.id, shlex.quote(repair))

    def noted(events):
        return any(e.get("id") == it.id and e.get("event") == "note" and
                   str(e.get("text") or "").startswith("Live promise needed for ") for e in events)

    if not noted(evs):
        with open(os.path.join(LE.sdir(), "live-close-note.lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not noted(model.read()):
                _emit({"seat": seat, "event": "note", "id": it.id, "text": note}, quiet=True)
    print(LE.LIVE_WAIT_PREFIX + note)
    return None, 0, note      # publish the note, if written. The close caller reads the pending line above.


def cmd_live(args, seat):
    """The sweep's reading of a promise (deadman_check.py). RUNNER only, by the verb table."""
    _, w = load()
    ev = {"seat": seat, "event": "live", "id": args.id, "result": args.result}
    if args.detail:
        ev["detail"] = fulltext.fit(args.detail, 300)
    if getattr(args, "shared_with", None):
        ev["sharedWith"] = args.shared_with
    if getattr(args, "by", None):
        ev["by"] = args.by
    _emit(ev, w, quiet=True)
    it = _replay_now().items[args.id]
    print("%s live %s -> %s, outage %d" % (args.id, args.result, it.state, it.live_repeats))
    return 0


_LEDGER_ONLY = ("infrastructure/state/ledger/", "infrastructure/state/items/", "infrastructure/state/queue/")
_CITED_PATH_RE = re.compile(r"(?<![\w./-])(?:src|design|skills|infrastructure|world|\.claude)/[\w./-]*\w")


def _cited_paths(iid):
    """-> the repo paths this item's live prose cites; a cited directory counts for everything under it."""
    try:
        with open(os.path.join(model.ITEMS, iid + ".md"), encoding="utf-8") as f:
            return sorted(set(_CITED_PATH_RE.findall(f.read())))
    except OSError:
        return []


def _sha_refusals(iid, sha, excused):
    """-> [("sha", why)]: is `sha` the commit that did this item's work? `excused`: --why or the owner's word, which only
    answers the cited-paths question. The half of the gate that needs git, shared by every verb that can reach done."""
    paths, cited = _sha_paths(sha), _cited_paths(iid)
    if paths is None:
        return [("sha", "%s does not resolve to a commit here (git fetch, if it is another clone's)" % sha)]
    if not [p for p in paths if not p.startswith(_LEDGER_ONLY)]:
        return [("sha", "%s touches nothing but the ledger: name the commit that did the work, or say --no-code "
                        "\"<what>\" on a close" % sha)]
    if cited and not excused and not any(p == c or p.startswith(c.rstrip("/") + "/") for p in paths for c in cited):
        return [("sha", "%s touches none of the %d paths the item cites: say why with --why" % (sha, len(cited)))]
    return []


def _carried_work(it, sha):
    """-> (full sha of the work `implemented --no-code` carries forward, None) or (None, why not). The work is the item's
    recorded build (it.built_sha, set by an earlier `implemented`), and it must still be the work at `sha`: an ancestor of
    it, more than the ledger itself, no commit after it naming the item touches more than the ledger (a later fix, a
    rebuild that did change something), and none of its own paths differs at `sha` (a revert, an edit by another item).
    What changed in between may only be the environment. A ledger-only rebuild on today's main lands for a build that
    already passed (RELENTLESS_NOCODE_REBUILD_IMPLEMENTED_REFUSED: GIZKA_STOWAWAY_UNMEASURED_ROWS_1 gen 8, ad2549a17d
    carrying e87b8495b8). Review of 930b960a8e: any item-named ancestor used to do, a design note or reverted work too."""
    cwd = os.environ.get("RIMFLOW_GIT_CWD") or _HERE

    def run(*a):
        return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    if not getattr(it, "built_sha", None):
        return None, "%s has no build on record to carry: --no-code carries a build forward, it cannot stand for one" % it.id
    r = run("rev-parse", "--verify", "-q", it.built_sha + "^{commit}")
    work = r.stdout.strip()
    if r.returncode or not work:
        return None, "its recorded build %s does not resolve here (git fetch)" % it.built_sha
    if work == sha or run("merge-base", "--is-ancestor", work, sha).returncode:
        return None, "its recorded build %s is not under %s: there is nothing to carry" % (work[:12], sha[:12])
    bad = _sha_refusals(it.id, work, True)
    if bad:
        return None, "its recorded build is no work: %s" % bad[0][1]
    r = run("log", "--no-merges", "--format=%H%x09%s", "-F", "--grep=" + it.id, "%s..%s" % (work, sha))
    if r.returncode:
        return None, "git log %s..%s: %s" % (work[:12], sha[:12], r.stderr)
    name = re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(it.id))
    for line in r.stdout.splitlines():
        h, _, subject = line.partition("\t")
        if name.search(subject) and [p for p in (_sha_paths(h) or ["?"]) if not p.startswith(_LEDGER_ONLY)]:
            return None, ("%s names %s and changed more than the ledger after its build %s: the work changed, so this "
                          "is a new build (implement the commit that did it)" % (h[:12], it.id, work[:12]))
    own = [p for p in _sha_paths(work) or () if p and not p.startswith(_LEDGER_ONLY)]
    r = run("diff", "--name-only", work, sha, "--", *own)
    if r.returncode or r.stdout.strip():
        return None, ("the build %s's own files differ at %s (%s): the work changed, so this is no carry"
                      % (work[:12], sha[:12], ", ".join(r.stdout.split()[:4]) or r.stderr))
    return work, None


def _guard_commit(it, sha):
    """-> the commit that holds the guard test as shown red (exactly, or grown by added lines only: repeat_guard.grown_from):
    `sha` itself, else a commit on top of `sha` where a
    level-tagged pass on this item was recorded after the red (the blind check's candidate); None when neither does.
    A ledger-only candidate closes at its work commit (relentless work_sha), and the guard re-shown red there may have been
    committed after the work, by another item's commit (CLOSE_SHA_FIX_REWINDS_PAST_GUARD: CHECKER_REACH_BUILD_GIT_AND_GH_ADAPTERS
    closes at 8a244abc92, its guard hash b2090c42 is the file at the passing candidate 26e9ec8797, committed by cacd4b457d)."""
    import repeat_guard as RG
    test, want = it.guard["test"], it.guard["testHash"]

    def held(c):
        # the red version itself, or the red version grown by added lines only: a cure that is a row in the test
        # (GUARD_GATE_FIX_CURE_IN_THE_TEST: selftest_conductor_authority.py's OWNER_ONLY row at 7493667ebf)
        return RG.committed_hash(model.ROOT, c, test) == want or RG.grown_from(model.ROOT, c, test, want) is None
    if held(sha):
        return sha
    since = str(it.guard.get("ts") or "")
    for r in reversed(it.runs):
        if r.result != "pass" or not r.level or not r.sha or str(r.ts) < since or model.same_sha(r.sha, sha):
            continue
        if not held(r.sha):
            continue
        anc = subprocess.run(["git", "merge-base", "--is-ancestor", str(sha), str(r.sha)], cwd=model.ROOT,
                             capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
        if anc.returncode == 0:
            return r.sha
    return None


def _guard_refusals(it, sha):
    """-> [("guard", why)]: the guard on record is the test shown red, committed at the close's sha (or at a passing
    candidate on top of it, `_guard_commit`), and it passes now."""
    import repeat_guard as RG
    test = it.guard["test"]
    if _guard_commit(it, sha) is None:
        return [("guard", "%s at %s is not the test shown failing (or is not committed there, nor at a pass recorded on top "
                          "of it since the red; the red version grown by added lines only counts): show the new one red "
                          "with `rimflow guard %s`" % (test, str(sha)[:12], it.id))]
    rc, out = RG.run(model.ROOT, test)
    return [("guard", "%s still fails (exit %d): %s" % (test, rc, out))] if rc else []


def cmd_guard(args, seat):
    """Show a class guard test failing on this instance, and record it. The close then finds it, and reruns it green."""
    import repeat_guard as RG
    _, w = load()
    test = args.test.replace("\\", "/")
    why = RG.test_problem(model.ROOT, test)
    if why:
        die("guard: %s. Nothing recorded." % why)
    if args.id not in w.items:
        die("guard: no item %s." % args.id)
    rc, out = RG.run(model.ROOT, test, args.instance or "")
    why = RG.red_problem(rc, out)
    if why:
        die("guard: %s %s: %s. Nothing recorded." % (test, args.instance or "", why))
    ev = {"seat": seat, "event": "guard", "id": args.id, "test": test, "testHash": RG.file_hash(model.ROOT, test), "redExit": rc,
          "redTail": fulltext.fit(out, 300, tail=True)}
    if args.instance:
        ev["instance"] = args.instance
    _emit(ev, w, quiet=True)
    print("%s guard %s shown failing (exit %d). Commit the test and the ledger shard; the close reruns it green." % (args.id, test, rc))
    return 0


def _true_reading_gate(args, it, words):
    """`close --ring-class true-reading` (RIMMANDRAKE_COUNT_TRUE_ALARM_RING_NOT_AS_DEAD_FIX): a ring that read real state
    truly is no death of the fix. -> the item as the close leaves its deaths, for `_close_gate`; or `die` with the path."""
    if not words:
        die("close: %s: a true-reading close carries its evidence: --evidence \"<the clear reading and the landed work that "
            "cleared it>\" (or --no-code with those words). Nothing changed." % args.id)
    why = model.ring_unclear(it)
    if why:
        die("close: %s. Nothing changed." % why)
    args.true_reading = True        # the deaths it takes back owed no guard: an older guard is not rerun here
    return model.as_true_reading(it)


def _close_gate(args, it, sha, no_code):
    """DONE IS EARNED (CLOSE_GATE_ENFORCE_DONE_IS_EARNED): RO3 and ruling D1(b). -> nothing, or `die` with every reason.
    The item's own half is `model.close_refusals`; what needs git is here."""
    said = bool(model.OWNER_SAID or model.BY_CARD or model.PER_RULING or args.seat_is_owner)
    # his own words, or the Conductor window's act (`--per-ruling` RULING passed conductor_acts.cli_gate in _seat), are
    # never refused for a missing level-tagged pass: the close goes, recorded `uncheckedLifted` (owner 2026-11-20)
    word = bool(model.OWNER_SAID or model.BY_CARD or (args.seat_is_owner and not model.PER_RULING)
                or getattr(model, "PER_RULING", "") == conductor_acts.RULING)   # any --per-ruling stamps OWNER
    # a missing level-tagged pass is a fault of form for every closer (standing_rulings.md §A fault of form is repaired
    # where it is found; three runs on 2026-11-20 typed a `verify --level L0` by hand only to pass it): the close goes,
    # noted and recorded `uncheckedLifted`. A fail, an owed criterion and the guard still refuse: they are the work.
    found = [f for f in model.close_refusals(it, sha, no_code, owner=said, word=word) if f[0] != "unchecked"]
    args.unchecked_lifted = bool(not no_code and any(
        k == "unchecked" for k, _ in model.run_refusals(it, sha, no_code)))
    if not no_code:
        found += _sha_refusals(args.id, sha, said or model.AGENT_WHY)
    if not said and not getattr(args, "true_reading", False) and not model.guard_owed(it) and it.live_repeats and it.guard:
        found += _guard_refusals(it, sha)
    if found:
        die("close: %s has not earned its close at %s:\n%s\n\nA criterion passes with `rimflow verify %s --criterion <C> "
            "--result pass --config <cfg> --evidence <path>`; a fail needs a pass after it (`rimflow close %s --sha %s "
            "--evidence \"<what ran and its result>\"` records one with the close). His word on this close (--owner-said, --by-card), or the Conductor window's act "
            "(--per-ruling %s --why \"<the act and reason>\"), lifts a fail, a guard and a missing pass, recorded. "
            "An owed criterion is a fact that no word lifts: verify it at its level, or change its level with "
            "`rimflow implemented %s --sha %s --criteria-file <file>` (one line per criterion, `A1 L2: <what is "
            "observed>`) and verify it at that level. Nothing changed: the item is as it was."
            % (args.id, sha, "\n".join("  %-9s %s" % f for f in found), args.id, args.id, sha, conductor_acts.RULING,
               args.id, sha))
    marker = None if model.MARKER_FAIL_LOCKS else model.marker_lock(it, sha, no_code)
    if marker:      # MARKER_FAIL_WIRE_INTO_CLOSE_LOCK: seen, not yet locking (operations_design_2026-11-01 §9 step 2)
        print("close: %s: marker  %s. The lock is off until a trust rerun meets the owner's bar (operations_design_2026-11-01 "
              "§9 step 6), so this close goes through; a pass on that sha after the FAIL clears this line."
              % (args.id, marker), file=sys.stderr)


def _close_evidence(args, seat, evs, sha):
    """`close --evidence`: the level-tagged pass a hand close once owed as a command of its own, as one event.
    -> (the verify event or None, the world as it reads with that pass). Nothing is written here."""
    ev = {"seat": seat, "event": "verify", "id": args.id, "result": "pass", "config": args.config or "close",
          "evidence": args.evidence.strip(), "sha": sha, "level": args.level or "L0"}
    _warn_dead_evidence(args.evidence)
    try:
        model.check(ev, _replay_now())
        w2 = model.replay(evs + [dict(ev, ts=model.now(), tsn=time.time_ns())])
    except model.LedgerError as e:
        print("close: %s: --evidence is not recorded as a run (%s); the close goes on without it" % (args.id, e),
              file=sys.stderr)
        return None, None
    return ev, w2


def _remainder_gate(args, seat, evs, w, it, no_code, evidence, notes):
    """A close whose words name unbuilt spec parts with no ticket for them (close_remainder.py; page
    design/specs/2026-11-24-close-files-its-remainder/boundary.md). -> (close fields, parts for this close to file).
    A detached run is answered with the repair; the owner and the Conductor window are noted; any other closer is a
    program with no agent to answer, so its close files the remainder."""
    import close_remainder as CR
    iid = args.id
    if args.no_remainder is not None:
        if not args.no_remainder.strip():
            die("close: --no-remainder needs the reason why nothing is owed. Nothing changed.")
        return {"noRemainder": args.no_remainder.strip()}, []
    if args.remainder:
        if not CR.holds(w.items, iid, args.remainder):
            die("close: --remainder %s: it is not a filed item that can hold the remainder of %s (absent, dropped, or the "
                "item itself). File it, or name the right one. Nothing changed." % (args.remainder, iid))
        return {"remainder": args.remainder}, []
    unit = (os.environ.get("RM_ROLE_UNIT") or "").strip()
    run, boss = unit.startswith("rm-detached-"), principal.who(seat=seat)
    note = CR.last_note_event(evs, iid)
    old = _note_older_than_work(iid, note)
    if old:
        print("close: %s: its last note (%s) is older than %s, a later work commit of its run; it is not read as unbuilt "
              "parts" % (iid, note.get("ts"), old[1][:12]), file=sys.stderr)
    texts = [str((note or {}).get("text") or "") if not old else ""]
    if run or boss:     # a program's close words hold its check's output, which are nobody's statement about the work
        texts += [evidence, no_code, args.reason or "", model.AGENT_WHY or ""]
    spec = "\n".join(b for n, b in read_prose(iid) if n.lower() == "spec")
    parts = CR.owed(iid, [p for t in texts for p in CR.named(t) + CR.untested(t, spec)], w.items)
    parts = list(dict.fromkeys(parts))
    have = CR.linked(iid, evs, w.items) if parts else ""
    if have:
        return {"remainder": have}, []
    if not parts:
        return {}, []
    if boss:
        what = "parts named as not built, with no ticket: %s" % " | ".join(parts)
        principal.form(what, seat=seat, event={"form_notes": notes})
        return {}, []
    if run:
        die(CR.repair(iid, seat, parts, CR.name(iid, w.items)))
    return {}, parts


def _note_older_than_work(iid, note):
    """-> (epoch, sha) of a work commit on origin/main of the note's run (close_remainder.work_commits) made after the
    note, else None; None also when git cannot be read (the note is then read, as before)."""
    import close_remainder as CR
    at = model.epoch(note.get("ts")) if note else None
    if at is None:      # no note, or its time cannot be read: the note is read, as before
        return None
    unit = str(note.get("role_unit") or "").strip()
    args = ["log", gitindex_ref(), "--since=%s" % note["ts"], "--format=%x1e%H%x00%ct%x00%B", "--name-only", "-z",
            "-F", "--grep=" + iid]
    if unit:
        args += ["--grep=Made-in-unit: " + unit]
    try:    # hang guard (call deadline class): one git log of one item since one note, seconds at most
        r = subprocess.run(["git"] + args, cwd=os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT, capture_output=True,
                           text=True, timeout=120, stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode:
        return None
    return CR.stale(at, CR.work_commits(r.stdout, iid, unit))


def _file_remainder(args, seat, w, parts):
    """The program's own filing of the remainder, before its close. -> its id."""
    import close_remainder as CR
    ev = CR.to_file(args.id, seat, parts, w.items)
    _emit(ev, w, quiet=True)
    _emit({"seat": seat, "event": "note", "id": ev["id"], "text": "Filed by the close of %s. Its closer's words:\n%s"
           % (args.id, "\n".join("- " + p for p in parts))}, w, quiet=True)
    print("%s filed: the remainder of %s (%d part(s))" % (ev["id"], args.id, len(parts)))
    return ev["id"]


def _write_close_handoff(record):
    from rimflow import handoff_record as handoff

    path = os.environ.get(handoff.ENV_JOURNAL)
    if not path and os.path.realpath(model.EVENTS) != os.path.join(model.REAL_LEDGER, "events.jsonl"):
        path = os.path.join(os.path.dirname(model.EVENTS), "handoffs.jsonl")
    try:
        handoff.write(dict(record, writer="rimflow_close"), path=path)
    except (OSError, handoff.Refused) as exc:
        print("close: could not record the hand-off: %s" % exc, file=sys.stderr)


def _close_refused(iid, it, said, repair=None):
    from rimflow import list_effect

    state = getattr(it, "state", None)
    record = {"outcome": "refused", "reason": "close-refused", "evidence": said}
    if state is None:
        record["about"] = "run:rimflow-close:" + iid
    else:
        record.update(ticket=iid, ticket_state=state if state in model.TERMINAL else "open")
    match = list_effect.close_repair(iid, said)
    cause, default_repair = match or ("other", "follow the path to pass in the refusal: " + said)
    record.update(kind="close refused (%s)" % cause, next_act=repair or default_repair)
    _write_close_handoff(record)


def cmd_close(args, seat):
    evs, w = load()
    _LAST_DIE.clear()
    try:
        return _close(args, seat, evs, w)
    except SystemExit:
        if _LAST_DIE:
            said = _LAST_DIE[-1]
            _close_refused(args.id, _replay_now().items.get(args.id), said, repair=getattr(args, "close_retry", None))
        raise


def _close(args, seat, evs, w):
    _card_owed_or_die(args, evs)
    no_code = (args.no_code or "").strip()
    evidence = (getattr(args, "evidence", None) or "").strip()
    if no_code and evidence:
        no_code = "%s; evidence: %s" % (no_code, evidence)
    if args.no_code is not None and not no_code:
        die("close: --no-code needs the words: what was finished that no commit shows.")
    if args.sha and no_code:
        die("close: --sha names the commit that did the work, --no-code says there is none. Pick one.")
    if not args.sha and not no_code:
        die("`close` needs --sha <published sha>, or --no-code \"<what was finished that no commit shows>\". HEAD is "
            "never assumed: the sha is what makes a close checkable a year later, and this clone's HEAD is usually "
            "somebody else's commit.\n\n🔑 COMMIT THE WORK FIRST, publish it, and pass the sha `./publish` prints:\n\n"
            "    python3 src/RimMandrake/rimflow/cli.py close %s --sha <sha>\n\n"
            "⚠️  Nothing is lost by the refusal — the item is untouched and still yours." % args.id)
    # with --no-code, HEAD only says where the gates read (the guard's committed test); it is never written on the event:
    # a no-code close names no commit (RIMMANDRAKE_STAMP_NO_CODE_CLOSES_WITH_NO_UNRELATED_SHA: two lane closes of
    # 2026-12-16 cited 98b4f2a742, an unrelated HEAD, as their work)
    sha = args.sha or head_sha()
    if not sha:
        die("close: `git rev-parse --short HEAD` gave nothing: you are outside a repo with commits.")
    bad = _unpublished_commit(sha) if args.sha else None
    if bad:
        die("close: %s (--sha) is a local commit that %s does not contain.\n\n"
            "`./publish` rebases local commits onto origin, so this sha will NOT exist after you\n"
            "publish and the close would cite a commit nobody can find. Publish FIRST, then close\n"
            "with the sha `./publish` prints (PUBLISHED <sha>). If origin/main is merely stale: git fetch origin."
            % (sha, gitindex_ref()))
    # 🔴 A CROSS-SEAT CLOSE NAMES ITSELF — owner's ruling, 2026-09-19. Any seat may
    # close any item it has PROVEN done, dead or superseded; the event's `seat` is the
    # record of who ruled, and `--reason` is what that ruling says. The one-line echo
    # below prints the ruling seat when it is not the owning seat, so the close is
    # attributable on the screen as well as in the ledger.
    stop = _lease_stops_end(w, args.id, "close", seat, getattr(args, "despite_lease", None), args, evs=evs)
    if stop:
        die(stop)
    it = w.items.get(args.id)
    holder = getattr(it, "owner", None)
    form_notes = []     # faults of form waived for a principal (principal.form): they ride on the event
    if it is not None and no_code and _owed().is_owed(it) and not _owed().evidence_ok(no_code):
        # an owed act is discharged by evidence, never by "done"; a principal's free-text evidence goes, noted
        principal.form("evidence form: free text (no sha, run id, path or `told him at <time>`)",
                       _owed().refusal(args.id, no_code), seat=seat, die=die, event={"form_notes": form_notes})
    ran, rest = None, ({}, [])
    if it is not None:
        args.seat_is_owner = seat == "OWNER"
        if it.open:
            rest = _remainder_gate(args, seat, evs, w, it, no_code, evidence, form_notes)
        ran, as_passed = _close_evidence(args, seat, evs, sha) if evidence and not no_code else (None, None)
        gated = as_passed.items.get(args.id) if ran else it
        if getattr(args, "ring_class", None) == "true-reading":
            gated = _true_reading_gate(args, gated, evidence or no_code)
        _close_gate(args, gated, sha, no_code)
    ev = {"seat": seat, "event": "close", "id": args.id, "override": getattr(args, "_lease_override", None)}
    if not no_code:
        ev["sha"] = sha
    if getattr(args, "ring_class", None):
        ev["ringClass"] = args.ring_class
    if getattr(args, "unchecked_lifted", False):
        ev["uncheckedLifted"] = True
        import form_fault as FF
        FF.repaired("%s: no level-tagged pass on %s" % (args.id, str(sha)[:12]),
                    "closed on the closer's own attestation, recorded (uncheckedLifted)", stream=sys.stderr)
    if args.reason:
        ev["reason"] = args.reason
    if no_code:
        ev["noCode"] = no_code
    if form_notes:
        ev["form_notes"] = form_notes
    ev.update(rest[0])
    if no_code and it is not None and it.open and os.environ.get("RM_ROLE_UNIT") in (
            "rm-list-dispatch.service", "rm-list-effect.service"):
        line, pending, refusal = _check_close_live(args, it, evs, seat)
        if pending is not None:
            if refusal:
                _close_refused(args.id, it, refusal, repair=refusal)
            return pending
    else:
        line = _live_gate("close", args, it, None if no_code else sha)
    if line:
        ev["live"] = line
    # The close's own pass can finish a built item that owes nothing above L0 (built -> done). Then the pass IS the
    # close: a close event after it was a second done, refused, and the command wrote nothing. The pass is written alone.
    after = as_passed.items.get(args.id) if ran else None
    pass_closes = bool(ran and it is not None and it.state not in model.TERMINAL
                       and after is not None and after.state == "done")
    if pass_closes and ev.get("live"):
        die("close: %s: its --evidence pass alone finishes it (every owed criterion is L0), so no close event could "
            "carry its live promise (%s); the promise would be lost. Nothing changed." % (args.id, ev["live"]))
    if ran:
        if not pass_closes:
            try:    # the close is checked over the pass first: one that the ledger refuses (done already) writes neither
                model.check(ev, as_passed)
            except model.LedgerError as e:
                die(str(e))
        _emit(ran, w, quiet=True)
    if rest[1]:
        if not pass_closes:
            try:
                model.check(ev, as_passed if ran else w)
            except model.LedgerError as e:
                die(str(e))
        ev["remainder"] = _file_remainder(args, seat, w, rest[1])
    if pass_closes:
        print("%s: its pass on %s finished it (built -> done), so no second close event is written%s."
              % (args.id, str(sha)[:12], ("; remainder " + ev["remainder"]) if ev.get("remainder") else ""))
    else:
        _emit(ev, w, quiet=True)
    _write_close_handoff({"kind": "ticket closed", "outcome": "done", "ticket": args.id, "ticket_state": "done",
                          "evidence": ("no code: " + no_code) if no_code else "sha:" + sha})
    # "closed at" is read by list_effect.close_item (WRITTEN, NOT PUBLISHED); a no-code close names no commit after it
    at = "no commit (no code)" if no_code else sha
    if holder and holder != seat:
        print("%s closed at %s — ruled by %s (%s's item)%s"
              % (args.id, at, seat, holder,
                 (": " + args.reason) if args.reason else ""))
    else:
        print("%s closed at %s." % (args.id, at))
    _prooflint_say(args.id, it, "closed")
    _announce_unblocks(args.id)
    moved = _move_prose_to_closed(args.id)
    if moved:
        print("prose moved: %s -> %s — stage BOTH paths in your commit (./publish naming the ledger shard carries them)." % moved)
    return 0


_EVIDENCE_PATH_RE = re.compile(
    r"(?:observed|infrastructure|src|design|world|skills)[\w./-]*"
    r"\.(?:txt|md|jsonl|json|csv|html|log|xml|png)")


def _dead_evidence(evidence):
    """-> paths named in `evidence` that are not on disk.

    🔴 A VERIFY IS ONLY WORTH ITS EVIDENCE, and a pointer that does not resolve is not
    evidence — it is a claim. Measured 2026-08-22: nine `verify` events cite
    `observed/2026-08-21_Player.log`, which has never existed at that path (logs live in
    `observed/logs/` under a different name), and the 22:44 harvest output they were
    graded from is gone from disk entirely. Those numbers can now only be QUOTED, never
    re-counted, and nothing said so at the time.

    ⚠️ Checked HERE because this is the one moment it is cheap: the seat still has the
    file open and can save it in seconds. An hour later the log has rotated.

    🔑 ONE `observed/`, at the repo root. The former second root at
    `infrastructure/state/observed/` was merged into it on 2026-08-23. Ledger events
    written before that date cite the old prefix, so it is still accepted below and
    rewritten onto the surviving root — never re-add a second search root.
    """
    legacy = "infrastructure/state/observed/"
    out = []
    for m in sorted(set(_EVIDENCE_PATH_RE.findall(evidence or ""))):
        cands = [m, os.path.join(model.ROOT, m)]
        if m.startswith(legacy):
            cands.append(os.path.join(model.ROOT, m[len("infrastructure/state/"):]))
        if not any(os.path.exists(c) for c in cands):
            out.append(m)
    return out


def _resolve_shas(raw, item, idx):
    """-> [sha] as typed, each proven to name a real commit, or `die`. A typo'd sha
    would be recorded and then never match anything, so the re-offer it was meant to
    stop would continue with nothing said."""
    out, bad = [], []
    for tok in raw:
        for sha in tok.replace(",", " ").split():
            sha = sha.strip().lower()
            if not sha:
                continue
            known = (idx is not None and idx.resolve(sha) is not None) or \
                bool(git("rev-parse", "--verify", "-q", sha + "^{commit}"))
            if not known and idx is not None and item is not None:
                known = any(m.sha.startswith(sha) for m in reconcile.evidence(item, idx))
            (out if known else bad).append(sha)
    if bad:
        die("reconcile: %s %s not resolve to a commit here (or on %s). Check the sha "
            "against `rimflow next --peek`'s list." % (", ".join(bad),
                                                      "does" if len(bad) == 1 else "do",
                                                      gitindex_ref()))
    return out


def gitindex_ref():
    return getattr(reconcile.gitindex, "REF", "origin/main")


def cmd_reconcile(args, seat):
    """`rimflow reconcile <ID> --verdict complete|partial|unrelated --sha <sha…>`

    Records a JUDGEMENT of commits that name an item. Changes no state — it never
    closes, starts or claims. `next` stops offering the judged commits; `partial`
    keeps the item offerable and prints `--remaining` in place of the whole spec;
    `complete` stops `next` offering it as build work (it stays open)."""
    _, w = load()
    it = w.items.get(args.id)
    if it is None:
        die("reconcile: %s has never been filed." % args.id)
    idx = reconcile.load_index()
    shas = _resolve_shas(args.sha, it, idx)
    ev = {"seat": seat, "event": "reconcile", "id": args.id, "verdict": args.verdict,
          "sha": " ".join(shas)}
    if args.remaining:
        ev["remaining"] = args.remaining.strip()
    _emit(ev, w, quiet=True)
    print("%s reconciled %s: %s%s" % (args.id, args.verdict, " ".join(shas),
                                      (" — remaining: " + ev["remaining"])
                                      if ev.get("remaining") else ""))
    left = reconcile.assess(_replay_now().items[args.id], idx)
    if left.kind == "reconcile":
        print("⚠️  still unjudged: %s" % reconcile.shas(left))
    return 0


def _published(sha, idx):
    """-> (full_sha, ref) when `sha` is an ancestor of the published ref, else None.

    The git index (`reconcile.load_index`, origin/main — or the test fixture behind
    `RIMFLOW_GITINDEX`) answers first: it holds every commit on the ref. With no index
    (git unknown, or a redirected ledger with no fixture) it asks git directly with
    `merge-base --is-ancestor`, against THIS clone's origin/main — which is only as fresh
    as the last fetch, and the refusal says so."""
    ref = gitindex_ref()
    if idx is not None:
        m = idx.resolve(sha)
        return (m.sha, idx.ref or ref) if m is not None else None
    full = git("rev-parse", "--verify", "-q", sha + "^{commit}")
    if not full:
        return None
    try:
        subprocess.check_call(("git", "merge-base", "--is-ancestor", full, ref),
                              cwd=os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, OSError):
        return None
    return full, ref


def _manifest(args, iid):
    """-> (criteria, source) or `die`. From --criteria-file, else the item's
    `## criteria` section. Every bullet must carry a level tag; none at all is refused
    unless --none-owed says so out loud."""
    if args.criteria_file:
        try:
            with open(args.criteria_file, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as e:
            die("implemented: cannot read --criteria-file %s: %s" % (args.criteria_file, e))
        source = args.criteria_file
        # In a dedicated file EVERY non-blank, non-comment line is a criterion.
        crit, untagged = model.parse_criteria(text)
        untagged += [l.strip() for l in text.splitlines()
                     if l.strip() and not l.lstrip().startswith("#")
                     and not model.CRITERION_LINE_RE.match(l)
                     and not model.BULLET_RE.match(l)]
    else:
        text = "\n".join(b for n, b in read_prose(iid) if n.lower() == "criteria")
        source = "items/%s.md ## criteria" % iid
        crit, untagged = model.parse_criteria(text)
    if untagged:
        die("implemented: %d criterion line(s) in %s carry no level tag, so nothing can "
            "route them\nand the item could reach `done` still owing them:\n%s\n\n"
            "Tag each: `- A1 L1: <what is observed>` — levels %s.\n"
            "L0 = offline (attested by this event); the rest are OWED and decide `needs`."
            % (len(untagged), source,
               "\n".join("    " + l for l in untagged[:10]),
               " ".join(model.LEVELS)))
    if not crit and not args.none_owed:
        die("implemented: %s has no level-tagged criteria (%s). Without a manifest this "
            "would go straight\nto `done`. Either tag the criteria (`- A1 L1: …`), pass "
            "--criteria-file, or say\n--none-owed if nothing beyond L0 is owed." % (iid, source))
    if crit and args.none_owed:
        owed = [c for c in crit if c["level"] != "L0"]
        if owed:
            die("implemented: --none-owed, but the manifest owes %s."
                % ", ".join("%s %s" % (c["id"], c["level"]) for c in owed))
    return crit, source


def cmd_implemented(args, seat):
    """`rimflow implemented <ID> --sha <sha> [--criteria-file F | --none-owed]`

    ONE event: published sha + the level-tagged manifest + the `needs` derived from the
    cheapest owed level. -> `built`, or `done` when nothing beyond L0 is owed and a level-tagged pass is already on the sha.
    A sha `close` would refuse as not the work (ledger-only, none of the cited paths) is refused here, whatever is owed."""
    _, w = load()
    it = w.items.get(args.id)
    if it is None:
        die("implemented: %s has never been filed." % args.id)
    sha = args.sha.strip().lower()
    if not model.SHA_RE.match(sha):
        die("implemented: --sha %r is not a commit sha (7-40 lowercase hex)." % args.sha)
    idx = reconcile.load_index()
    pub = _published(sha, idx)
    if pub is None:
        die("implemented: %s is not an ancestor of %s (or does not resolve here).\n\n"
            "`built` means PUBLISHED — a local or unpushed commit is not built.\n"
            "  land it:   ./publish -m \"<what>\" <paths>   (a commit reaches origin/main only through ./publish)\n"
            "  or fetch:  git fetch origin   (this clone's %s may be stale)\n"
            "then run this again." % (sha, gitindex_ref(), gitindex_ref()))
    full, ref = pub
    crit, source = _manifest(args, args.id)
    # every later verify counts against this sha, so a build the close would refuse never gets to be built
    # (a test's RIMFLOW_GITINDEX fixture publishes shas with no object: git has no paths to read. Unset, unreadable refuses)
    bad = not (os.environ.get("RIMFLOW_GITINDEX") and _sha_paths(full) is None) and _sha_refusals(
        args.id, full, model.OWNER_SAID or model.BY_CARD or model.PER_RULING or model.AGENT_WHY)
    no_code = (getattr(args, "no_code", None) or "").strip()
    if args.no_code is not None and not no_code:
        die("implemented: --no-code needs the words: why this rebuild changed nothing in the work.")
    if bad and no_code and bad[0][1].startswith("%s touches nothing but the ledger" % full):
        work, why = _carried_work(it, full)
        if work is None:
            die("implemented: %s is ledger-only and --no-code cannot carry it: %s.\nNothing changed: the item is as it "
                "was." % (full, why))
        bad = []
        model.AGENT_WHY = ("%s | no-code: %s; the work is %s" % (model.AGENT_WHY, no_code, work[:12])).lstrip(" |")
    if bad:
        die("implemented: %s\nNothing changed: the item is as it was." % bad[0][1])
    owed = [c for c in crit if c["level"] != "L0"]
    needs = model.needs_for_levels([c["level"] for c in owed])
    ev = {"seat": seat, "event": "implemented", "id": args.id, "sha": full[:12],
          "ref": ref, "criteria": crit, "needs": needs}
    line = _live_gate("implemented", args, it, full)
    if line:
        ev["live"] = line
    _emit(ev, w, quiet=True)
    after = _replay_now().items[args.id]
    print("%s implemented at %s (%s) -> %s" % (args.id, full[:12], ref, after.state))
    print("  manifest from %s: %d criteria, %d L0 attested, %d owed"
          % (source, len(crit), len(crit) - len(owed), len(owed)))
    if after.state == "done":
        _announce_unblocks(args.id)
        moved = _move_prose_to_closed(args.id)
        if moved:
            print("prose moved: %s -> %s — stage BOTH paths in your commit (./publish naming the ledger shard carries them)." % moved)
        return 0
    if after.held:
        print("  holds short of done, nothing owed but:\n%s\n  A level-tagged pass on this sha finishes it: rimflow verify "
              "%s --sha %s --level L0 --result pass --config <what ran> --evidence <path>"
              % ("\n".join("    %-9s %s" % f for f in model.run_refusals(after, full[:12])), args.id, full[:12]))
        _announce_unblocks(args.id)
        return 0
    print("  owes %s; cheapest %s -> needs %s"
          % (", ".join("%s %s" % (c["id"], c["level"]) for c in owed),
             after.next_level(), after.needs))
    _prooflint_say(args.id, after, "implemented")
    _announce_unblocks(args.id)                 # a `block --until built` has ended
    print("  never offered as build work again; listed by `rimflow next --acceptance`.")
    return 0


def _after_close(item, sha):
    """Is `sha` a commit the closed one is in? -> True then: a fail there is the closed work failing later, not a stale
    run. The model replays with no git, so the answer is written on the event."""
    if item is None or item.state != "done" or not item.closed_sha or model.same_sha(item.closed_sha, sha):
        return False
    try:
        return subprocess.run(["git", "merge-base", "--is-ancestor", item.closed_sha, sha], capture_output=True,
                              cwd=os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT, timeout=60,
                              stdin=subprocess.DEVNULL).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _move_prose_back(iid):
    """A reopened item is live again: its prose comes back into the live glob. Never clobbers. -> (old, new) | None."""
    old, new = os.path.join(model.CLOSED, iid + ".md"), os.path.join(model.ITEMS, iid + ".md")
    if not os.path.exists(old) or os.path.exists(new):
        return None
    os.rename(old, new)
    ledger_landing.wrote(old)
    ledger_landing.wrote(new)
    return os.path.relpath(old, model.ROOT), os.path.relpath(new, model.ROOT)


def _warn_dead_evidence(evidence):
    """The warning that `verify` and `close --evidence` give for an evidence path that is not on disk (recorded anyway)."""
    dead = _dead_evidence(evidence)
    if dead:
        sys.stderr.write(
            "\u26a0\ufe0f  EVIDENCE THAT DOES NOT RESOLVE — recorded anyway, but say so:\n"
            + "".join("      %s\n" % d for d in dead)
            + "   A pointer nobody can follow is a claim, not evidence. \U0001f511 Save "
              "the file NOW while\n   you still have it — Player.log rotates on the next "
              "launch and is then gone for\n   good. If it truly cannot be kept, put the "
              "numbers themselves in --evidence so\n   they survive without it.\n")


def cmd_verify(args, seat):
    _, w = load()
    _warn_dead_evidence(args.evidence)
    before = w.items.get(args.id)
    # A criterion run defaults its sha to the BUILT sha — the artifact under test — not
    # to this clone's HEAD, which may be anything (addendum rec. 4).
    sha = args.sha or (getattr(before, "built_sha", None) if args.criterion else None) \
        or head_sha()
    # The run carries its LEVEL on the ledger (addendum rec. 4), taken from the
    # manifest when only the criterion was named; the model refuses a contradiction.
    level = args.level or next((c["level"] for c in getattr(before, "criteria", [])
                                if c["id"] == args.criterion), None)
    ev = {"seat": seat, "event": "verify", "id": args.id, "result": args.result,
          "config": args.config, "evidence": args.evidence, "sha": sha,
          "level": level, "criterion": args.criterion}
    if getattr(args, "outcome", None):
        ev["outcome"] = args.outcome
    if _after_close(before, sha):
        ev["afterClose"] = True
    _emit(ev, w, quiet=True)
    it = _replay_now().items[args.id]
    r = it.runs[-1]
    print("%s recorded, result %s%s. The run is IMMUTABLE."
          % (r.name, r.result,
             (" for %s %s" % (r.criterion, r.level)) if r.criterion else
             (" at %s" % r.level) if r.level else ""))
    if before is not None and before.state == "done" and it.state == "ready":
        print("%s REOPENED: a fail on the closed work. done -> ready; the close stands in the log." % args.id)
        moved = _move_prose_back(args.id)
        if moved:
            print("prose moved: %s -> %s — stage BOTH paths in your commit (./publish naming the ledger shard carries them)." % moved)
    elif before is not None and before.state == "validated" and it.state == "built":
        print("%s demoted: validated -> built; owes %s again." % (args.id, ", ".join(it.owed_levels()) or "nothing new"))
    if r.result == "pass" and r.criterion and getattr(it, "built_sha", None) and not model.same_sha(r.sha, it.built_sha):
        print("⚠️  %s is not the built sha %s: this pass does NOT count. It tested another artifact." % (r.sha, it.built_sha))
    if getattr(it, "held", False):
        print("%s holds short of done: %s." % (args.id, "; ".join(w for _, w in model.run_refusals(it, it.built_sha))
                                                or "a guard is owed"))
    if r.level and not r.criterion:
        print("ℹ️  --level without --criterion is recorded on the run and drops nothing; "
              "name the criterion to advance the item.")
    if r.criterion and before is not None and it.state != before.state:
        print("%s: %s -> %s" % (args.id, before.state, it.state))
    if r.criterion and it.state in ("built", "validated"):
        print("  still owes %s (needs %s)" % (", ".join(it.owed_levels()), it.needs))
        if before is not None and before.state != it.state:
            _announce_unblocks(args.id)         # a `block --until validated` has ended
    if it.state == "done" and before is not None and before.state not in ("done", "dropped", "superseded"):
        _announce_unblocks(args.id)
        moved = _move_prose_to_closed(args.id)
        if moved:
            print("prose moved: %s -> %s — stage BOTH paths in your commit (./publish naming the ledger shard carries them)." % moved)
    return 0


def _item_of(ref, w):
    """A finding or spawn names its cause; the item it hangs on is derivable from it."""
    m = model.RUN_RE.match(str(ref))
    if m:
        return m.group("item")
    f = w.findings.get(str(ref))
    if f:
        m = model.RUN_RE.match(str(f.get("from")))
        if m:
            return m.group("item")
        return f.get("from")
    return ref if ref in w.items else None


def cmd_finding(args, seat):
    _, w = load()
    iid = args.id or _item_of(args.from_, w)
    if not iid:
        die("cannot tell which item this finding hangs on. Pass --id, or make --from a "
            "run name like C40/run-3@full-578.")
    ev = {"seat": seat, "event": "finding", "id": iid, "type": args.type,
          "severity": args.severity, "name": args.name}
    ev["from"] = args.from_
    _emit(ev, w, quiet=True)
    print("%s recorded against %s (from %s)." % (args.name, iid, args.from_))
    return 0


def cmd_spawn(args, seat):
    """`spawn --from <cause> --for <SEAT> --name <NEW>` — no host item.

    ⚠️ This used to resolve a host `id`, because `model.spawn` demanded one. It no
    longer does (fixed 2026-08-20): a spawn is about its CAUSE and its PRODUCT, and
    nominating some third item as the host was an artefact of the old schema.
    ⛔ Do not reintroduce `--id` here.
    """
    fg = _filing_door("spawn", args.name, getattr(args, "title", None) or args.name, args.kind, args)   # filing_gate.py
    args.for_ = _unretire(args.for_)
    _reader_or_die(args.for_)
    _, w = load()
    name_note = _mint_or_die(args.name, w)
    known = (args.from_ in w.items or args.from_ in w.findings
             or model.RUN_RE.match(args.from_ or ""))
    if not known:
        die("--from %r names nothing in the ledger. It must be an item id, a finding "
            "name, or a run like C40/run-3@full-578 — `from` IS the causal link, and a "
            "cause that resolves to nothing is not one." % args.from_)
    ev = {"seat": seat, "event": "spawn", "name": args.name,
          "kind": args.kind, "needs": args.needs, "spec": args.spec,
          "this_deployment": args.this_deployment}
    if getattr(args, "title", None):
        ev["title"] = args.title
    if getattr(args, "provider", None):
        ev["provider"] = args.provider
    ev["for"] = args.for_
    ev["from"] = args.from_
    if name_note:
        ev["name_note"] = list(name_note)
    if fg.record:
        ev["not_now"] = fg.record
    _test_scope(ev, getattr(args, "title", None), None, args.kind)
    _emit(ev, w, quiet=True)
    _filed_through_door(args.name, fg)
    print("%s spawned for %s, state proposed, caused by %s."
          % (args.name, args.for_, args.from_))
    print("items/%s.md has no prose yet. Write it when you have something to say; "
          "it can be claimed and started either way." % args.name)
    return 0


def cmd_needs(args, seat):
    """Set `needs` on an existing item.

    🔴 Until 2026-08-21 there was no way to do this: only `file` and `spawn` accepted
    `--needs`, so every migrated item rendered at the filing default and the whole
    game-state axis was dead. 38 of CHECK's 38 items claimed to be offline work while
    several wanted 100 in-game days or a bridge import.
    """
    _, w = load()
    _emit({"seat": seat, "event": "needs", "id": args.id, "to": args.to,
           "reason": args.reason}, w, quiet=True)
    print("%s now needs %s. Lifecycle untouched — this says WHEN it can be worked, "
          "not that anything is wrong." % (args.id, args.to))
    return 0


def cmd_provider(args, seat):
    """Order an item to a provider (codex, gemini, claude), or lift the order (none). Every starter that is not that
    provider leaves the ticket unstarted (start_check.py; design/specs/2026-11-30-one-start-check/boundary.md)."""
    _, w = load()
    if args.from_provider:
        item = w.items.get(args.id)
        if item is None or item.provider != args.from_provider:
            die("%s no longer has the %s provider order; read its current route" % (args.id, args.from_provider))
    _emit({"seat": seat, "event": "provider", "id": args.id, "to": args.to, "reason": args.reason}, w, quiet=True)
    print("%s: %s" % (args.id, "no provider order: any starter may take it" if args.to == "none" else
                      "ordered to %s: every other starter leaves it unstarted; it waits for %s" % (args.to, args.to)
                      if (model.OWNER_SAID or model.BY_CARD) else
                      "marked to %s as a PREFERENCE (no words of the user): every other starter leaves it unstarted, and the "
                      "router lifts the mark when %s has been out of room for over a day; pass --owner-said or --by-card "
                      "to make it his order" % (args.to, args.to)))
    return 0


def cmd_walk(args, seat):
    """The owner's live walk on an item: `staged` (any seat: scene and save ready) or `done` (OWNER: he walked it).
    W1-W4 read these (walk_metrics.py; OWNER_WALK_MEASURE_STAGED_AND_DONE)."""
    if args.phase == "staged" and (args.found is not None or args.findings):
        die("--found and --findings belong to `walk done`: a staged walk has found nothing yet", 2)
    findings = [f.strip() for f in (args.findings or "").split(",") if f.strip()] or None
    _, w = load()
    _emit({"seat": seat, "event": "walk", "id": args.id, "phase": args.phase, "save": args.save,
           "found": args.found, "findings": findings, "detail": args.detail}, w, quiet=True)
    print("walk %s %s%s" % (args.phase, args.id, "" if args.found is None else " (found %d)" % args.found))
    return 0


def cmd_walks(args, seat):
    try:
        from . import walk_metrics
    except ImportError:
        from rimflow import walk_metrics
    m = walk_metrics.measure(_replay_now())
    print(json.dumps(m, indent=1, sort_keys=True) if args.json else walk_metrics.render(m))
    return 0


def cmd_retarget(args, seat):
    _, w = load()
    _emit({"seat": seat, "event": "retarget", "id": args.id, "to": args.to,
           "reason": args.reason}, w, quiet=True)
    print("%s now targets %s. Lifecycle untouched — this is a planning move."
          % (args.id, args.to))
    return 0


def cmd_seat(args, seat):
    _, w = load()
    _emit({"seat": seat, "event": "seat", "state": args.state,
           "reason": args.reason, "item": args.item, "note": args.note},
          w, quiet=True)
    # Shown by display name; a renamed seat names its key in brackets so the line still says which ledger seat
    # wrote the event (handoff.py's seat_from_ready parses both forms).
    shown = model.display(seat)
    print("%s is %s%s%s" % (shown, args.state, " [seat %s]" % seat if shown != seat else "",
                            " (%s)" % args.reason if args.reason else ""))
    if args.note:
        print("  handoff: %s" % args.note)
    return 0


def _idle_seconds(ts):
    """Seconds since an ISO ledger timestamp, or None if there is no readable one.

    ⚠️ Parses through `_epoch` — ONE parser for one timestamp format. This used to
    carry its own `strptime` with a stricter pattern (a trailing `Z` required) and a
    different failure value, so a change to the ledger's stamp format could silently
    move staleness behaviour with nothing to see near the edit. `_epoch` answers 0.0
    for an unreadable stamp, which is 1970 rather than an idle time; that becomes
    None here, which is what every caller already reads as "no evidence the holder
    is alive" — so the failure semantics are unchanged, only the parser is shared.
    """
    if not ts:
        return None
    e = _epoch(ts)
    if not e:
        return None
    return max(0, int(time.time() - e))


def lock_reading(hk=None):
    """-> game_lock.query of bridge `hk`'s game (None: game a) when this machine holds that game's lock, else None:
    another machine's game, or no lock path here (a test ledger without RIMFLOW_DRIVER_LOCK). The lock is the one
    record of who drives a game (game_lock.py); the ledger's bridge events are history, and nothing decides from them
    (RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_RECORDS_DISAGREE: the two disagreed four times on 2026-11-21)."""
    machine, inst = model.split_bridge_host(hk or model.DEFAULT_BRIDGE_HOST)
    if host_guard.local_machine() not in (None, machine):
        return None
    g = inst or game_lock.GAME_A
    path = game_lock.lock_path(g)
    # pipe=False: `pipe off game:<g>` binds pipeline runs, not a window's take (his walk is held by the Conductor's
    # take); a control store that cannot be read must not stop the bridge either
    return game_lock.query(g, pipe=False, path=path) if path else None


# A run whose game a launch kept for it (driver_lock.keep_for_run) and that finds the game held (a holder that took it
# before the keep was written) waits for it instead of ending with no game. budget: danger=a run that waits for good;
# ends no work: the wait ends when the keep ends (driver_lock.RESERVE_S from the launch's choice, or the keep's run
# taking it), and the take then answers as before. A poll every 15 s reads one lock file (~1 ms).
KEEP_POLL_S = 15


def wait_for_kept_game(hk, sleep=time.sleep, read=None):
    """Wait while bridge `hk`'s game is kept for this run (RM_ATTEMPT_ID) and another live process holds it. -> the
    seconds waited, or None when there was nothing to wait for."""
    attempt = driver_lock.my_attempt()
    if not attempt:
        return None
    read = read or lock_reading
    waited = 0
    while True:
        r = read(hk)
        kept = (r or {}).get("kept_for") or {}
        if not r or kept.get("attempt") != attempt or r.get("state") != "HELD" or r.get("mine"):
            return waited or None
        if not waited:
            print("bridge take: %s is kept for this run until %s and held now; waiting for it (%s)" % (
                hk or "the game", time.strftime("%H:%M %Z", time.localtime(kept["until"])), r.get("line")), flush=True)
        sleep(KEEP_POLL_S)
        waited += KEEP_POLL_S


def lock_holder(r, evs=None):
    """-> the seat a lock reading names as holding its game (a live holder, or his OWNER lock live or not), else None.
    evs (the replayed ledger): his OWNER lock whose process is gone and which he deliberately released after it was
    taken is his no longer (host_guard.owner_released: "... or I deliberately release it", owner by card 2026-10-30)."""
    if not r or r.get("state") not in ("HELD", "HIS_HOLD") or not r.get("seat"):
        return None
    if r["seat"] == "OWNER" and not r.get("alive") and evs is not None and host_guard.owner_released(
            {"seat": "OWNER", "acquired": r.get("since"), "heartbeat": r.get("heartbeat"),
             "identity": r.get("holder") or {}}, evs):
        return None
    return r["seat"] if (r.get("alive") or r.get("seat") == "OWNER") else None


def _bridge_holder_now():
    """-> the seat that holds game a now: its driver lock's holder (lock_holder), or the ledger's replay where no lock
    is readable here (another machine, a test ledger without one)."""
    r = lock_reading()
    if r is None:
        _, w3 = load()
        return w3.bridge_holder
    return lock_holder(r)


def _who_lines(r, hk=None):
    """Print a lock reading as `bridge who` always has: the reading's own line, then the habitual holder line.
    -> the exit code: 0 for an answer, 2 when the lock could not be looked at (never read as free or held)."""
    name = game_lock.game_names.show_key(hk) if hk else None    # archmagi.b is the key; people read ArchSmall
    flag = " --host %s" % name if hk else ""
    print(r["line"])
    if r["state"] == "UNKNOWN":
        print("bridge UNKNOWN%s — the lock could not be looked at: %s" % (" (%s)" % name if hk else "", r.get("cause")))
        return 2
    holder = lock_holder(r)
    if holder:
        print("%sbridge held by %s since %s%s" % ("%s " % name if hk else "", holder, r.get("since") or "?",
                                                 ("  for: " + r["purpose"]) if r.get("purpose") else ""))
    else:
        print("%sbridge FREE — take it:  rimflow bridge take%s --for \"<what for>\"" % ("%s " % name if hk else "", flag))
    return 0


def _bridge_who():
    """`bridge who` — game a's driver lock, the one record (game_lock.py). Where no lock is readable here (another
    machine, a test ledger without one) the ledger's history is printed, and said to be history."""
    r = lock_reading()
    if r is not None:
        return _who_lines(r)
    _, w = load()
    holder, since, purpose = w.bridge_holder, w.bridge_since, w.bridge_purpose
    print("(no driver lock is readable here: the ledger's history follows, not a reading of the game)")
    if not holder:
        print("bridge FREE — take it:  rimflow bridge take --for \"<what for>\"")
        return 0
    idle = _idle_seconds(w.last_seen.get(holder))
    print("bridge held by %s since %s%s%s"
          % (holder, since or "?",
             ("  for: " + purpose) if purpose else "",
             ("  (idle %d min)" % (idle // 60)) if idle is not None else ""))
    return 0


def _bridge_give(args, seat, w, holder):
    """`bridge give` — the OWNER's own switch, and nobody else's.

    🔴 THE OWNER'S OWN SWITCH. He is not a seat and does not queue behind one:
    `bridge give FOUNDRY` moves it, `bridge give free` clears it, and both windows see
    the answer in `rimflow bridge who`.

    🔑 THE EVENT CARRIES WHO DID IT. A `give` is emitted under the
    TARGET window's seat, because `_apply` reads `seat` as the new holder and the owner
    is not a window — which made an owner handover byte-identical to that window taking
    the bridge itself. `override` is the field this system already uses
    for "a rule was crossed on purpose, and here is which one" (see `_emit` and
    `model._may`), so it is the field used here too rather than a third shape.
    `--owner-said` still stamps `ownerSaid` alongside it, from `_emit`, unchanged.

    🔴 THE OWNER GATE. Emitting under the TARGET seat means `model._may` sees
    BENCH/FOUNDRY, never OWNER, and never fires — so this branch had NO permission
    check at all: any window could run `bridge give` and write "the OWNER handed the
    bridge to X" into an append-only ledger, bypassing staleness and `--force` on the
    way. ⚠️ Stamping `override` here (2026-09-02) is what made that forgery DURABLE, by
    putting a false claim in the one field this system treats as evidence of a
    deliberate crossing. Caught in review the same day. The gate is the fix; the stamp
    is only honest behind it.
    """
    if seat != "OWNER":
        die("`bridge give` is the OWNER's switch, and you are %s.\n\n"
            "It writes his name onto a permanent ledger event, so a window may not "
            "run it —\nnot even to hand the bridge over politely.\n\n"
            "  take it yourself   rimflow bridge take --for \"<what for>\"\n"
            "  holder still awake rimflow bridge take --force --for \"<what for>\"\n"
            "  release your own   rimflow bridge release\n\n"
            "If HE told you to move it, quote him and it is recorded as his:\n"
            "  rimflow bridge give <seat> --owner-said \"<his verbatim words>\""
            % seat)
    to = (args.to or "").upper()
    if to in ("FREE", "NOBODY", "NONE"):
        _emit({"seat": holder or seat, "event": "bridge", "state": "released",
               "override": "the OWNER cleared the bridge%s"
                           % (" off %s" % holder if holder else "")}, w, quiet=True)
        _driver_release(seat, force="the OWNER cleared the bridge")
        print("bridge FREE — the owner cleared it")
        return 0
    if to not in ("BENCH", "FOUNDRY") + model.CODEX_SEATS:
        die("give it to BENCH, FOUNDRY, a registered CODEX seat, or `free`. Got %r." % args.to)
    ev = {"seat": to, "event": "bridge", "state": "taken",
          "override": "the OWNER handed the bridge to %s%s"
                      % (to, " from %s" % holder if holder and holder != to else "")}
    if args.purpose:
        ev["purpose"] = args.purpose
    _emit(ev, w, quiet=True)
    _driver_release(seat, force="the OWNER handed the bridge to %s; %s takes the driver lock on its next take" % (to, to))
    print("bridge -> %s (the owner said so)" % to)
    return 0


def _his_dead_lock(seat):
    """-> {force, expect} when this release is HIS deliberate one (his words, his card, or his own hands) and the
    Archmagi driver lock is his with its holder process gone: his release frees it ("... or I deliberately release
    it", owner by card 2026-10-30; RIMMANDRAKE_FREE_DEAD_OWNER_DRIVER_LOCK_BLOCKS_EVERY_TAKE). Else {}: a live holder,
    a seat's lock, or a release that carries no decision of his (--per-ruling, --why) frees nothing here."""
    dl = _archmagi_lock_path()
    if seat != "OWNER" or not dl:
        return {}
    probe = {"seat": "OWNER", "event": "bridge", "state": "released"}
    for attr, field in (("OWNER_SAID", "ownerSaid"), ("BY_CARD", "byCard"), ("PER_RULING", "perRuling"),
                        ("AGENT_WHY", "why")):
        if getattr(model, attr, ""):
            probe[field] = getattr(model, attr)
    hands = owner_interaction.agent_hands(_role_file_seat())
    if hands:
        probe["ranBy"] = hands
    if not (any(probe.get(f) for f in owner_interaction.HIS_WORDS) or owner_interaction.is_his_act(probe)):
        return {}
    cur, problem = driver_lock._read(dl)
    if problem or not cur or cur.get("seat") != "OWNER" or driver_lock._alive(cur)[0]:
        return {}
    words = probe.get("ownerSaid") or probe.get("byCard") or "by his own hand"
    return {"force": "the OWNER released his hold (%s); its holder process is gone" % words, "expect": cur}


def _driver_release(seat, force=None, expect=None):
    """Free the process-keyed driver lock if THIS process holds it (or force). Never silent when it stays held.
    expect: the lock a forced release judged; any other lock found inside the fence is left alone."""
    dl = _archmagi_lock_path()
    if not dl:
        return
    judged = {"expect": expect} if expect is not None else {}
    r = driver_lock.release(dl, seat, driver_lock.my_identity(), force=force, **judged)
    if not r["ok"]:
        print("⚠️  %s - the driver lock stays; another take is refused while its holder process lives" % r["why"])
    elif r.get("guard"):
        print(r["guard"])
    return r


def _driver_release_failed(r):
    """-> the reason when a release left a driver lock that may still be OURS (contended fence, unreadable lock), else
    None. Held by another process, or replaced under us, it was never ours to free: the ledger release is the truth."""
    if not r or r["ok"] or "not this process" in r["why"] or "changed under the release" in r["why"]:
        return None
    return r["why"]


def _bridge_lock_path():
    """The bridge lock: beside the dispatcher lock of the ledger in use (a test ledger locks beside itself)."""
    return os.environ.get("RIMFLOW_BRIDGE_LOCK") or os.path.join(os.path.dirname(lease.lock_path()),
                                                                  ".rimflow-bridge.lock")


class _bridge_lock:
    """flock(LOCK_EX) on _bridge_lock_path() for a check+write that must be atomic against another bridge write in
    this clone (release --mine; take's re-check + append). The kernel drops it if the holder dies. Re-entrant within
    one process (a nested use is a no-op), so a take called under it cannot deadlock on itself."""
    _depth = 0

    def __enter__(self):
        self.fd = None
        if _bridge_lock._depth == 0:
            path = _bridge_lock_path()
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            self.fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
            import fcntl
            fcntl.flock(self.fd, fcntl.LOCK_EX)
        _bridge_lock._depth += 1
        return self

    def __exit__(self, *exc):
        _bridge_lock._depth -= 1
        if self.fd is not None:
            os.close(self.fd)               # closing the only fd drops the flock


def _bridge_hold(hk):
    """-> (holder, take_token) of bridge `hk` from a FRESH replay. take_token identifies the take that made the
    current hold (its ts/seat/purpose), so 'still mine' means 'still the take I saw', not just 'my seat's name'."""
    evs, w2 = load()
    holder = (w2.bridge_hosts.get(hk) or {}).get("holder") if hk != model.DEFAULT_BRIDGE_HOST else w2.bridge_holder
    tok = None
    for ev in evs:
        if ev.get("event") == "bridge" and ev.get("state") in ("taken", "given") and \
                (ev.get("host") or model.DEFAULT_BRIDGE_HOST) == hk:
            tok = json.dumps([ev.get(k) for k in ("ts", "tsn", "seat", "to", "purpose")], default=str)
    return holder, tok


def _restore_owed_settings(seat, holder, hk=model.DEFAULT_BRIDGE_HOST):
    """RIMMANDRAKE_WIRE_WRAPUP_RESTORE_ORPHANED_BY_RETIRED_TICK: before a seat gives back its OWN hold, the settings the
    wrap-up register still owes go back through it (wrapup.restore_at_release; outside the bridge lock, which a 90 s
    replay must not hold, so the hold is re-read just before it). A crossed release never replays: the real holder may
    still be working. A take that crosses this seat DURING the replay is an override its taker chose. Never stops the
    release. -> the line printed, or None when not asked."""
    try:
        machine, inst = model.split_bridge_host(hk)
        local = host_guard.local_machine()
        if hk == model.DEFAULT_BRIDGE_HOST:
            if local not in (None, machine) or holder != seat or _bridge_hold(hk)[0] != seat:
                return None
        else:
            if local != machine:
                return None
            r = lock_reading(hk)                 # the local driver lock, before the release takes the bridge lock
            if not r or not r.get("mine") or lock_holder(r) != seat:
                return None
        import wrapup
        code, line = wrapup.restore_at_release(game=inst or game_lock.GAME_A)
    except Exception as e:  # noqa: BLE001
        code, line = None, "%s: %s" % (type(e).__name__, str(e))
    if line.startswith("not run: "):
        return line
    line = "wrapup restore before release: %s%s" % (line, "" if code in (0, None) else " (exit %d)" % code)
    print(line)
    return line


def _bridge_release(seat, w, holder, expect_token=None, force=False):
    """`bridge release` — allowed even on someone else's lock, but never unrecorded.

    ⚠️ `_apply` clears the holder for ANY `released` event, whoever sent it — so a
    window can free a lock it does not hold. That stays ALLOWED, deliberately: this
    system errs toward freeing a wedged bridge, never toward mutual lockout. What was
    wrong is that it happened UNRECORDED. Stamp it, like every other crossing (review
    finding, 2026-09-02).

    🔴 RE-DERIVE THE HOLDER RIGHT BEFORE WRITING, same reasoning as `_bridge_take`'s
    own re-check just below it. `holder` here is whatever `load()` read at the TOP of
    the command; if the real holder released or handed off in the gap since, the
    `override` field stamped on this PERMANENT ledger event would misdescribe what
    happened — either claiming a crossing that had already resolved itself, or
    missing one that occurred in the gap. The bridge-holder state itself is unaffected
    either way (a `released` event unconditionally clears it), so this only fixes the
    audit trail, not a lockout (found in the 2026-09-05 code review wave).
    """
    if expect_token is not None:
        holder, tok = _bridge_hold(model.DEFAULT_BRIDGE_HOST)
        if holder != seat or tok != expect_token:
            print("bridge release --mine: the bridge changed hands before the release (holder now: %s) - "
                  "nothing released" % (holder or "nobody"))
            return 0
    else:
        with _bridge_lock():
            return _bridge_release_locked(seat, w, force)
    return _bridge_release_write(seat, w, holder, lock_reading(), force)


def _ruling_only_owner(seat):
    """Seat OWNER reached by --per-ruling (or --why) alone, with none of his words or cards: a ruling is not his act,
    so it does not cut his OWNER bridge hold (measured 2026-11-19: a launched helper's `bridge take --per-ruling <any
    item>` re-took his fresh hold as OWNER). Only the Conductor's mindful cut, below, does."""
    return seat == "OWNER" and bool(getattr(model, "PER_RULING", "")) and not getattr(model, "OWNER_SAID", "") \
        and not getattr(model, "BY_CARD", "")


CUT_MARK = "the Conductor cut his OWNER hold"


def _hold_events(w, evs):
    """His hold's own event for the 45-min rule, unless the hold's last take was the Conductor's cut (CUT_MARK): that
    take is the Conductor's act, not his interaction, so it does not restart his clock (his other acts still do)."""
    last = None
    for ev in evs or ():
        if ev.get("event") == "bridge" and ev.get("state") == "taken" and ev.get("seat") == "OWNER":
            last = ev
    if last and str(last.get("override") or "").startswith(CUT_MARK):
        return []
    return [("his hold's own event", w.bridge_since)]


def _conductor_cut(owner, purpose, flyer):
    """His OWNER hold, inside the store's away interval, met by a ruling-only OWNER take or release: -> the override text when it
    is the Conductor window's mindful act under the six-acts ruling (owner 2026-11-19: its why names lost: and undo:,
    never for a flyer's flight); else dies with the refusal."""
    if getattr(model, "PER_RULING", "") != conductor_acts.RULING:
        die(_owner_refusal(owner) + "\n  a --per-ruling is not his act; only the Conductor window's mindful act under "
            "%s cuts his hold sooner" % conductor_acts.RULING)
    if flyer or flight_purpose(purpose):
        die("refused: flyer flight stays his (owner 2026-11-19); the Conductor does not cut his hold for it")
    ok, txt = conductor_acts.check("owner bridge hold", getattr(model, "AGENT_WHY", ""))
    if not ok:
        die(txt)
    return CUT_MARK + " inside %d min, its mindful act per %s (%s)" % (
        owner_interaction.window_seconds() // 60, conductor_acts.RULING,
        owner[1] if owner else "his last interaction UNMEASURED")


def _bridge_release_locked(seat, w, force=False):
    """A plain release, decided on game a's lock (the ledger's replay only where no lock is readable here), under the
    bridge lock. A seat may release an OWNER hold after the shared store interval since his last interaction:
    release-then-take must not cut the hold early."""
    evs, w2 = load()
    r = lock_reading()
    holder = lock_holder(r, evs) if r is not None else w2.bridge_holder
    holds = [("his hold's own event", r.get("since") if r is not None else w2.bridge_since)]
    if r is not None and r.get("seat") == "OWNER":
        holds.append(("his driver lock", r.get("heartbeat")))
    if holder == "OWNER" and _ruling_only_owner(seat):
        owner = _owner_verdict(_hold_events(w2, evs) if r is None else holds, evs)
        if not owner[0]:
            _conductor_cut(owner, None, False)
    if holder == "OWNER" and seat != "OWNER":
        owner = _owner_verdict(holds, evs)
        if not owner[0]:
            die(_owner_refusal(owner).replace("His hold is takeable", "A seat may release or take his hold", 1))
    return _bridge_release_write(seat, w, holder, r, force)


def _bridge_release_write(seat, w, holder, r=None, force=False):
    """Free game a's lock when this process tree holds it (or --force, recorded), then write the release as history.
    🔴 A release never says FREE over a lock another live process holds: the 2026-11-21 records disagreed exactly so
    (RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_RECORDS_DISAGREE). A lock whose holder process is gone is already free."""
    if r is not None and r["state"] == "UNKNOWN":
        die("bridge NOT released: %s\n  nothing written; look at the lock, then retry  rimflow bridge release" % r["line"])
    live_other = r is not None and r.get("alive") and not r.get("mine") and r.get("seat") != "OWNER"
    if live_other and not force:
        die("bridge NOT released: %s\n  only its holder process releases it (it frees the moment that process exits);"
            "\n  nothing written.  cut across it (recorded)  rimflow bridge release --force" % r["line"],
            code=host_guard.EX_HELD)
    ev = {"seat": seat, "event": "bridge", "state": "released"}
    crossed = bool(holder and holder != seat) or bool(live_other)
    if crossed:
        ev["override"] = "released the bridge out from under %s%s" % (
            holder or r.get("seat"), " (--force, its holder process alive)" if live_other else "")
    _refuse_before_lock(ev)
    kw = _his_dead_lock(seat)
    if live_other and not kw:
        dl = _archmagi_lock_path()
        kw = {"force": "bridge release --force by %s" % seat, "expect": driver_lock._read(dl)[0] if dl else None}
    failed = _driver_release_failed(_driver_release(seat, **kw))
    if failed:                         # never "released" over an enforcing lock that may still be ours
        die("bridge NOT released: the driver lock did not come free (%s).\n  nothing written: the ledger still "
            "shows %s holding it; retry  rimflow bridge release" % (failed, holder or "nobody"))
    _emit(ev, w, quiet=True)
    if crossed:
        print("bridge released by %s — it was held by %s, and that is on the event"
              % (seat, holder or r.get("seat")))
    else:
        print("bridge released by %s — it is now FREE for the other window" % seat)
    return 0


def _owner_verdict(holds, evs=None):
    """-> (takeable, text) for an OWNER hold: takeable only when every interaction of his is past the store away interval and none
    is UNMEASURED (owner_interaction.py names the sources). holds: [(label, ts)] the hold's own events (a None or
    unreadable ts is UNMEASURED). evs: the replayed ledger (read here when None). Reads transcripts: call it only
    when the holder IS the OWNER."""
    if evs is None:
        evs, _ = load()
    return owner_interaction.measure(evs, holds)


def _owner_refusal(owner):
    minutes = owner_interaction.window_seconds() // 60
    return ("refused: the OWNER holds the bridge. His hold is takeable %d min after his last interaction, or when "
            "he releases it; --force does not cut it.\n  %s\n  check again  rimflow bridge idle --for "
            "\"<what for>\"" % (minutes, owner[1] if owner else "his last interaction is UNMEASURED (not computed)"))


def _take_decision(holder, seat, idle, force, purpose, owner=None):
    """-> (why, refusal). `why` is what to stamp on the event; `refusal` is a message.

    🔑 ERR ON THE SIDE OF ALLOWING (owner, 2026-09-02). One driver at a time is about
    attributability, not about ownership, and the expensive failure here has never been
    two drivers — it is MUTUAL LOCKOUT: a window that crashed or ran out of context
    holds the lock forever and the other sits idle. So a take is refused ONLY while the
    holder is demonstrably alive (an event inside the staleness window), and even then
    the refusal hands over `--force` rather than a dead end.

    ⚠️ `idle is None` means NO EVIDENCE THE HOLDER IS ALIVE — an unreadable or absent
    last-seen stamp — and it must read as stale, not as freshly active. `_idle_seconds`
    answers None rather than `_epoch`'s 1970 sentinel precisely so this branch can be
    written that way round; inverting it would wedge the bridge on a bad timestamp.

    🔴 HIS OWNER HOLD IS THE EXCEPTION, --force included. OWNER, by question card 2026-10-30 ("Should agents ever
    be allowed to take your hold?"), typed: "45 minutes after my last interaction, or I deliberately release it".
    The current interval is `slot_allocator.presence.afk_min` in the control store.
    `owner` is `_owner_verdict(...)`'s (takeable, text); None (not computed) refuses, as UNMEASURED does.

    Pure, so the whole staleness rule is testable without two processes racing.
    """
    if holder in (None, seat):
        return None, None
    if holder == "OWNER":
        if owner and owner[0]:
            return "the OWNER's hold: %s" % owner[1], None
        return None, _owner_refusal(owner)
    if force:
        return "forced", None
    if idle is None or idle >= model.bridge_stale_seconds():
        return "%s went quiet%s" % (
            holder, (" for %d min" % (idle // 60)) if idle is not None else ""), None
    return None, (
        "bridge is held by %s and they are still working (last event %d min ago%s).\n"
        "  wait      — check again with: rimflow bridge who\n"
        "  or take it — rimflow bridge take --force --for \"<what for>\"\n"
        "It frees on its own after %d min of silence, and a wedged bridge is "
        "stuck, not crashed."
        % (holder, idle // 60, ("; for: " + purpose) if purpose else "",
           model.bridge_stale_seconds() // 60))


flight_purpose = game_lock.flight_purpose     # his flight rule has one home: game_lock.py


def _delegated_gate(holder, seat, holder_idle, purpose, flyer, owner=None):
    """The delegated take (`--idle-ok`, kept as the name callers use; owner card 2026-10-26 19:06): -> (event fields,
    refusal). Allowed whenever the bridge is free / ours / its holder is stale by the existing rule and the purpose is
    not a flyer's flight. His OWNER hold counts as stale only after the store's shared away interval since his
    last interaction: `owner` is
    `_owner_verdict(...)`'s (takeable, text), None (not computed) refusing. The owner's presence at the machine is NOT
    read (owner 2026-10-30: "I really, really need you to strip "when I come back to the machine" as an event for
    anything changing. It's causing so many problems and I don't need it."). `why` starts `delegated:` so the daily
    digest lists it."""
    if holder == "OWNER" and not (owner and owner[0]):
        return None, _owner_refusal(owner)
    if holder not in (None, seat, "OWNER") and not (holder_idle is None or holder_idle >= model.bridge_stale_seconds()):
        return None, ("refused: %s holds the bridge and is still working (%d min ago); a delegated take takes only "
                      "a free or stale bridge" % (holder, holder_idle // 60))
    if flyer or flight_purpose(purpose):
        return None, "refused: flyer flight is never delegated (needs a human present)"
    return {"why": "delegated: bridge idle (%s)" % (
        "the OWNER's hold: %s" % owner[1] if holder == "OWNER" and holder != seat
        else "held by %s, stale" % holder if holder not in (None, seat)
        else "ours" if holder == seat else "free")}, None


def _driver_owner_gate(seat, evs):
    """His rule on the Archmagi driver lock: -> (refusal, cleared), cleared being {text, heartbeat} when his lock may be
    cut. The lock shows a hold the ledger may not (his take in the other clone, unpushed), and his
    `bridge take` process exits at once, so a dead process proves nothing (owner, by card 2026-10-30, --force
    included). A lock nobody can read may be his: UNMEASURED refuses while he is not measured quiet."""
    dl = _archmagi_lock_path()
    if not dl or seat == "OWNER":
        return None, None
    st = driver_lock.status(dl)
    state = st.get("state")
    if state == "FREE" or (state in ("HELD", "STALE") and st.get("seat") != "OWNER"):
        return None, None
    his = state in ("HELD", "STALE")
    cur = driver_lock._read(dl)[0] if his else None
    released = host_guard.owner_released(cur, evs) if cur and cur.get("heartbeat") == st.get("heartbeat") else None
    if released:                       # "... or I deliberately release it": his released hold, its process gone
        return None, {"text": released, "heartbeat": cur.get("heartbeat")}
    verdict = _owner_verdict([("his driver lock", st.get("heartbeat"))] if his else [], evs)
    if not verdict[0]:
        return _owner_refusal(verdict).replace(
            "holds the bridge", "holds the driver lock" if his else "may hold the driver lock (it reads %s)" % state,
            1), None
    return None, {"text": verdict[1], "heartbeat": st.get("heartbeat")} if his else None


def _bridge_take(args, seat, w, holder, purpose):
    """`bridge take` — the contended path, and the only one with a race in it.

    🔴 THE WHOLE DECISION IS TAKEN UNDER THE BRIDGE LOCK, ON A FRESH REPLAY (BRIDGE_FIX_RECHECK_LIVENESS_UNDER_LOCK).
    It used to be taken against the world `load()` read at the TOP of the command, with only the holder's NAME
    re-checked under the lock: a holder that wrote a fresh event in between (same name) still lost the bridge as
    "stale". Now the holder, its liveness, his OWNER-hold verdict and the delegated gate are all re-derived after the
    lock is held, so the decision and the append are atomic against every other take and `release --mine` in this
    clone. `w`, `holder` and `purpose` (the command's first read) are not used for the decision. The other clone is
    not under this lock: game a's driver lock, taken below, is what it can see at once."""
    if getattr(args, "idle_ok", False) and args.force:
        die("--idle-ok and --force exclude each other: --idle-ok is the delegated take of a FREE bridge")
    with _bridge_lock():
        evs, w = load()
        return _bridge_take_locked(args, seat, evs, w)


def _lock_view(w, evs, r):
    """-> (holder, idle, his hold's events) for a take or `idle` decision: from game a's lock when it is readable here
    (a live holder reads idle 0; a holder whose process is gone holds nothing), else the ledger's replay."""
    if r is None:
        holder = w.bridge_holder
        return holder, (_idle_seconds(w.last_seen.get(holder)) if holder else None), _hold_events(w, evs)
    holds = (_hold_events(w, evs) if w.bridge_holder == "OWNER" else []) + [("his driver lock", r.get("heartbeat"))]
    return lock_holder(r, evs), (0 if r.get("alive") else None), holds


def _live_other(r, seat, what):
    """-> the refusal when another seat's live process holds game a's lock, else None (the lock's own words)."""
    if r is None or not r.get("alive") or r.get("mine") or r.get("seat") in (None, seat, "OWNER"):
        return None
    return ("%s refused: %s\n  it frees the moment that process exits.\n  check     rimflow bridge who\n"
            "  or cut across it (recorded)  rimflow bridge take --force --for \"<what for>\"" % (what, r["line"]))


def _bridge_take_locked(args, seat, evs, w):
    r = lock_reading()
    if r is not None and r["state"] == "UNKNOWN" and not args.force:
        die("bridge NOT taken: %s\n  look at it; --force breaks an unreadable lock (recorded)" % r["line"])
    if not args.force:
        refusal = _live_other(r, seat, "bridge take")
        if refusal:
            die(refusal, code=host_guard.EX_HELD)
    holder, idle, holds = _lock_view(w, evs, r)
    owner = _owner_verdict(holds, evs) if holder == "OWNER" else None
    cut = None
    if holder == "OWNER" and _ruling_only_owner(seat) and not (owner and owner[0]):
        cut = _conductor_cut(owner, args.purpose, getattr(args, "flyer", False))
    why, refusal = _take_decision(holder, seat, idle, args.force, (r or {}).get("purpose") if r is not None
                                  else w.bridge_purpose, owner=owner)
    if refusal:
        die(refusal)
    idle_ev = None
    if getattr(args, "idle_ok", False):
        idle_ev, refusal = _delegated_gate(holder, seat, idle, args.purpose, getattr(args, "flyer", False), owner=owner)
        if refusal:
            die(refusal)
    ev = {"seat": seat, "event": "bridge", "state": "taken"}
    if idle_ev:
        ev.update(idle_ev)
    if args.purpose:
        ev["purpose"] = args.purpose
    # 🔑 A take that CROSSED SOMEONE goes on the event.
    # Without this, `--force` while the holder was still working produced a ledger
    # line indistinguishable from an ordinary uncontested take, and `events.jsonl` —
    # this module's sole source of truth — could never answer "did that take cut
    # across a live window". Same field as the owner override above, deliberately.
    if why:
        ev["override"] = (
            "took the bridge with --force while %s still held it (%s)" % (holder, why)
            if args.force else "took the bridge: %s" % why)
    if cut:
        ev["override"] = cut
    # The OTHER clone's take is in game a's lock the instant it is made (the lock is on the drive every clone shares),
    # so no second, cross-clone file is consulted here (RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_RECORDS_DISAGREE).
    refusal, cleared = _driver_owner_gate(seat, evs)
    if refusal:
        die(refusal)
    if cleared:
        ev["override"] = "took the OWNER's driver lock: %s" % cleared["text"]
    _refuse_before_lock(ev)
    dl = _archmagi_lock_path()
    if dl:
        force = "bridge take by %s: his hold is takeable" % seat if cleared else \
            ("bridge take --force by %s" % seat) if args.force else None
        got = driver_lock.acquire(dl, seat, args.purpose, driver_lock.my_identity(), force=force,
                                  spare_owner=not cleared, owner_heartbeat=(cleared or {}).get("heartbeat"))
        if not got["ok"]:
            die("%s.\n  The driver lock is keyed on the holder PROCESS, so a second window of the same seat is "
                "refused too.\n  It frees the moment that process exits.\n"
                "  check     rimflow bridge who\n"
                "  or cut across it (recorded)  rimflow bridge take --force --for \"<what for>\"" % got["why"],
                code=host_guard.EX_HELD)
        if got.get("broke") and "override" not in ev:
            ev["override"] = "took the driver lock from a dead or forced holder"
    _emit(ev, w, quiet=True)
    won = _bridge_holder_now()
    if won != seat:
        # Another clone's ledger write cannot race this lock, but a write that bypasses it can (a hand-run
        # `_emit`, an older rimflow). Both events are in the ledger, the later one holds, and the lock says so.
        print("bridge is held by %s — they took it in the same instant you did.\n"
              "  your take IS on the ledger; theirs landed after it, so it stands.\n"
              "  cut across it  rimflow bridge take --force --for \"<what for>\"" % won)
        return 0
    print("bridge taken by %s%s" % (seat, ("  (%s)" % why) if why else ""))
    if not args.purpose:
        print("  tip: --for \"<what for>\" tells the other window whether to wait.")
    return 0


def _archmagi_lock_path():
    """The driver lock of the DEFAULT (Archmagi) bridge, or None. driver_lock.lock_path() is THIS machine's lock, so
    on SteveDesktop it is Steve's game's guard - a host-less take there must not lock Steve's game in Archmagi's
    name (BRIDGE_LOCK_WIDEN_ONE_PER_HOST)."""
    if host_guard.local_host() not in (None, model.DEFAULT_BRIDGE_HOST):
        return None
    return driver_lock.lock_path()


def _refuse_before_lock(ev):
    """An event `_emit` will refuse must not touch, let alone force, a driver lock or a host guard first."""
    probe = {k: v for k, v in ev.items() if v is not None and v != "" and v is not False}
    _stamp_role_unit(probe)
    try:
        model.check(probe, _replay_now())
    except model.LedgerError as e:
        die(str(e))


def _guard_call(hk, args_list):
    """Run a host_guard verb against host `hk`'s own driver lock: in-process when this IS that machine, else over
    ssh in its runner clone. -> (exit code, output)."""
    machine, inst = model.split_bridge_host(hk)
    if host_guard.local_machine() == machine:
        import io
        import contextlib as _cl
        buf = io.StringIO()
        with _cl.redirect_stdout(buf), host_guard.instance_env(inst):
            rc = host_guard.main(args_list)
        return rc, buf.getvalue().strip()
    return host_guard.remote(hk, args_list)


def _guard_status(hk):
    """-> host `hk`'s driver lock status (host_guard status --json), or None when its guard cannot be read."""
    rc, out = _guard_call(hk, ["status", "--json"])
    try:
        st = json.loads(out) if rc == 0 else None
    except ValueError:
        st = None
    return st if isinstance(st, dict) else None


def _guard_owner_hold(hk):
    """-> the status of host `hk`'s driver lock when its holder is the OWNER (alive or not: his rule outlives the
    guard's heartbeat), else None. An unreachable guard answers None: the take then fails at the same guard."""
    st = _guard_status(hk)
    return st if st and st.get("seat") == "OWNER" and st.get("state") in ("HELD", "STALE") else None


def _bridge_other_host(args, seat, w, hk):
    """`bridge take|release|who --host <machine>` for a game other than Archmagi's (BRIDGE_LOCK_WIDEN_ONE_PER_HOST).

    The ledger records the take (host field) so it is attributable; the ENFORCING lock is that machine's own driver
    lock - the same file its testq worker, modcheck and rw_game.sh take through host_guard - so a window and the batch
    lane can never both drive it. Taken from another machine, the lock holds this window's identity, which the far
    side cannot inspect: it lives on its heartbeat (driver_lock.STALE_HEARTBEAT_S, 45 min). Run `take` again to refresh it; `release` when done.
    """
    if args.action not in ("give", "who"):
        # 🔴 decided on a fresh replay under the bridge lock (GPT review of the owner-hold change): the command-start
        # world can miss a take or his fresh interaction that landed since, as on the Archmagi path
        with _bridge_lock():
            _, w = load()
            return _bridge_other_host_locked(args, seat, w, hk)
    return _bridge_other_host_locked(args, seat, w, hk)


def _bridge_other_host_locked(args, seat, w, hk):
    # The game's own lock is its one record: read here for this machine's games (lock_reading), through that machine's
    # guard for another's. The ledger's host entry is history; nothing below decides from it.
    hn = game_lock.game_names.show_key(hk)     # archmagi.b is the key; people read and type ArchSmall
    ident = json.dumps(driver_lock.my_identity())
    if args.action == "give":
        die("`bridge give` is the Archmagi bridge's owner switch; for %s use take/release (--force is recorded)." % hn)
    r = lock_reading(hk)
    if args.action == "who":
        if r is not None:
            return _who_lines(r, hk)
        rc, out = _guard_call(hk, ["status"])
        print("%s guard: %s" % (hn, out if rc in (0,) else "UNREACHABLE (exit %d) %s" % (rc, out)))
        return 0 if rc == 0 else 2
    if r is not None:
        if r["state"] == "UNKNOWN" and not args.force:
            die("%s bridge NOT changed: %s" % (hn, r["line"]))
        holder = lock_holder(r)
        ent = {"since": r.get("since"), "purpose": r.get("purpose")}
    else:
        # another machine's game keeps its lane (the SteveDesktop test lane): its own guard enforces every take there,
        # and its OWNER hold is read from that guard below (_guard_owner_hold); the ledger's entry names the holder
        ent = w.bridge_hosts.get(hk) or {}
        holder = ent.get("holder")
    if args.action == "release":
        if holder == "OWNER" and seat != "OWNER":
            # his rule for release too: release-then-take would cut his hold (owner, by card 2026-10-30)
            owner = _owner_verdict([("his %s hold's own event" % hk, ent.get("since"))])
            if not owner[0]:
                die(_owner_refusal(owner).replace("His hold is takeable", "A seat may release or take his hold", 1))
        ev = {"seat": seat, "event": "bridge", "state": "released", "host": hk}
        if holder and holder != seat:
            ev["override"] = "released the %s bridge out from under %s" % (hk, holder)
        _refuse_before_lock(ev)
        if r is not None and r.get("alive") and not r.get("mine") and r.get("seat") != "OWNER":
            die("%s bridge NOT released: %s\n  only its holder process releases it; nothing written" % (hn, r["line"]),
                code=host_guard.EX_HELD)
        if r is not None and r["state"] == "FREE":
            rc, out = 0, "its lock was already free (%s)" % r["line"]
        else:
            rc, out = _guard_call(hk, ["release", "--seat", seat, "--identity-json", ident])
        if rc != 0 and not (rc == host_guard.EX_HELD and "not this process" in out):
            # 🔴 the guard still holds our take (or could not be reached): the ledger must not say FREE over an
            # enforcing lock that is not (RIMMANDRAKE_HARDEN_BRIDGE_LOCK_OWNER_HOLES). Nothing is written; the hold
            # still goes stale by the 45-min rule, and any take may --force it, so this locks nobody out.
            die("%s guard NOT released (exit %d): %s\n  nothing written: the ledger still shows %s holding %s.\n"
                "  check   rimflow bridge who --host %s\n  retry   rimflow bridge release --host %s"
                % (hn, rc, out, holder or "nobody", hn, hn, hn))
        _emit(ev, w, quiet=True)
        if rc != 0:                    # the guard was another process's, never ours: the ledger release is the truth
            print("%s bridge released by %s (its guard lock is not this window's: %s)" % (hn, seat, out))
        else:
            print("%s bridge released by %s" % (hn, seat))
        return 0
    holder_idle = (0 if r.get("alive") else None) if r is not None else (
        _idle_seconds(w.last_seen.get(holder)) if holder else None)
    if r is not None and not args.force:
        refusal = _live_other(r, seat, "%s bridge take" % hk)
        if refusal and args.action == "idle":
            print("NOT TAKEABLE  " + r["line"])
            return 1
        if refusal:
            die(refusal.replace("rimflow bridge take", "rimflow bridge take --host %s" % hn), code=host_guard.EX_HELD)
    # His OWNER hold on this host uses the shared store interval since his last interaction.
    holds = [("his %s hold's own event" % hk, ent.get("since"))] if holder == "OWNER" else []
    # 🔴 the guard's lock is shared by both clones; this ledger is not. A take of his from the other clone, unpushed,
    # shows here only as `seat: OWNER` on the lock (HOST_OWNER_HOLD_ENFORCE_ACROSS_CLONES)
    guard_hold = _guard_owner_hold(hk) if seat != "OWNER" else None
    if guard_hold:
        holder = "OWNER"
        holds.append(("his %s guard lock" % hk, guard_hold.get("heartbeat")))
    owner = _owner_verdict(holds) if holder == "OWNER" else None
    delegated = None
    if args.action == "idle" or getattr(args, "idle_ok", False):
        # the delegated gate holds on every host (review of 9456c1f533): `idle` is report-only here too (it used to
        # fall through to a real take), and --idle-ok keeps its OWNER-hold and flight refusals off Archmagi
        delegated, refusal = _delegated_gate(holder, seat, holder_idle, args.purpose, getattr(args, "flyer", False),
                                             owner=owner)
        if args.action == "idle":
            print(("NOT TAKEABLE  " + refusal) if refusal else ("TAKEABLE  %s" % delegated["why"]))
            return 1 if refusal else 0
        if args.force:
            die("--idle-ok and --force exclude each other: --idle-ok is the delegated take of a FREE bridge")
        if refusal:
            die(refusal)
    # the holder's purpose, as the local take reads it (the taker's own --for printed as the holder's until 2026-12-11)
    why, refusal = _take_decision(holder, seat, holder_idle, args.force, ent.get("purpose"), owner=owner)
    if refusal:
        die(refusal.replace("rimflow bridge take", "rimflow bridge take --host %s" % hn))
    take = ["take", "--seat", seat, "--for", args.purpose or "(no purpose given)", "--identity-json", ident]
    if guard_hold:       # his rule was just run on this very lock: hand the verdict over, the guard cannot measure it
        take += ["--force", "bridge take --host %s by %s: his hold is takeable" % (hk, seat),
                 "--owner-cleared", owner[1], "--owner-heartbeat", str(guard_hold.get("heartbeat"))]
    elif args.force:
        take += ["--force", "bridge take --host %s --force by %s" % (hk, seat)]
    ev = {"seat": seat, "event": "bridge", "state": "taken", "host": hk}
    if delegated:
        ev.update(delegated)
    if args.purpose:
        ev["purpose"] = args.purpose
    if why:
        ev["override"] = ("took the %s bridge with --force while %s still held it" % (hk, holder)
                          if args.force else "took the %s bridge: %s" % (hk, why))
    _refuse_before_lock(ev)
    rc, out = _guard_call(hk, take)
    if rc == host_guard.EX_HELD:
        die("%s guard refused (exit %d): %s\n  Its own driver lock is held — the batch lane or another window is "
            "driving that game.\n  check   rimflow bridge who --host %s\n  cut across it (recorded)  "
            "rimflow bridge take --host %s --force --for \"<what for>\"" % (hn, rc, out, hn, hn), code=host_guard.EX_HELD)
    if rc != 0:     # not a held lock: the guard could not be reached or could not look; never reported as held
        die("%s bridge NOT taken: its guard could not answer (exit %d): %s\n  check   rimflow bridge who --host %s"
            % (hn, rc, out, hn))
    _emit(ev, w, quiet=True)
    print("%s bridge taken by %s%s" % (hn, seat, ("  (%s)" % why) if why else ""))
    print("  guard: %s\n  pass RM_HOST_GUARD_GEN to what you run there (rw_game.sh, modcheck) so it drives under "
          "this take; re-run take within 45 min to keep it (the lock heartbeat)." % out)
    return 0


def _relayed_owner_command():
    """Seat OWNER, but an agent's hands: the shell is an agent's, or a flag relayed his authority from somewhere that is
    not his own terminal (a flag he typed there himself is his act: OWNER_RELAY_FIX_OWN_TERMINAL_UNCOUNTED)."""
    if owner_interaction.agent_hands(_role_file_seat()) or os.environ.get("RM_ROLE_UNIT"):
        return True
    return bool(model.OWNER_SAID or model.BY_CARD or model.PER_RULING or model.AGENT_WHY) \
        and not owner_interaction.own_terminal()


def _stamp_bare_bridge(w):
    """A bare `./bridge` is one of his deliberate acts and writes no ledger event: stamp it, so his hold's away clock
    restarts. A stamp that cannot be written
    must not leave an OLDER readable stamp to tell a seat he was quiet (OWNER_STAMP_FIX_UNWRITABLE_FAILS_OPEN): the act
    falls back to refreshing the existing stamp's mtime (shared by every clone, read by read_stamp) AND to a ledger
    event of his (this clone's only, until published). Both are tried: the touch alone is what another clone sees, so
    an unpublished fallback event never leaves it reading the older stamp (OWNER_RELAY_FIX_OWN_TERMINAL_UNCOUNTED).
    -> 0 when the act was recorded somewhere a seat reads, 1 when nothing could record it (said loudly)."""
    try:
        owner_interaction.write_stamp("./bridge (bridge who)")
        return 0
    except OSError as e:
        fail = "%s: %s" % (type(e).__name__, e)
    touched = owner_interaction.touch_stamp()
    try:
        _emit({"seat": "OWNER", "event": "seat", "state": "ready",
               "note": "./bridge: the stamp could not be written (%s)" % fail}, w, quiet=True)
        led = None
    except (OSError, SystemExit, model.LedgerError, model.SchemaError) as e:
        led = e
    if led is None:
        print("⚠️  could not write the ./bridge stamp (%s); recorded in the ledger instead%s, your hold's clock restarted"
              % (fail, " and the old stamp's clock refreshed" if touched else
                 " (other clones see it once this clone publishes its ledger)"))
        return 0
    if touched:
        print("⚠️  could not write the ./bridge stamp (%s) nor the ledger (%s); the old stamp's clock was refreshed, "
              "your hold's clock restarted" % (fail, led))
        return 0
    print("🔴 could not record this ./bridge at all (stamp: %s; stamp refresh failed; ledger: %s). Your hold's clock "
          "runs from your last other interaction" % (fail, led))
    return 1


def _refuse_pipe_hold(hk, despite=None):
    """A take of a game under his `./pipe off game:<g>` is refused before any lock or event, --force too (his switch, as
    game_lock.claim does; the one rule is game_lock.pipe_hold). A store that cannot be read is COULD NOT LOOK (exit 2).
    Another machine's game keeps its own guard: nothing is checked here for it. despite (--despite-hold WHY): the
    caller acts on the held game on purpose, as game_lock.claim --despite-hold; the hold is named, and passed
    (game_instance stop --despite-hold reached `bridge idle` with no way through, 2026-11-24 staging his walk)."""
    try:
        g = game_lock.check_game(hk)
    except ValueError:
        return
    hold, cause = game_lock.pipe_hold(g)
    nm = game_lock.game_names.show(g)
    if cause:
        die("bridge NOT taken: COULD NOT LOOK: " + cause, code=game_lock.EX_BLIND)
    if hold and despite:
        sys.stderr.write("rimflow: %s is held (pipe off game:%s: %s); acting anyway: %s\n" % (nm, nm, hold, despite))
        return
    if hold:
        die("bridge NOT taken: HIS HOLD: pipe off game:%s: %s\n  what passes: ./pipe on game:%s --why \"...\"\n"
            "  (--force does not cut his switch)" % (nm, hold, nm), code=game_lock.EX_HIS)


def _helper_ruling_take_seat(args, seat):
    """-> the seat a bridge take holds as. A launched helper (RM_ROLE_UNIT) whose one owner flag is --per-ruling holds
    as its own seat: a ruling that a helper cites never makes his OWNER hold, which no seat, the helper included, may
    release for the away interval (found 2026-12-02: a detached BENCH run's ruling-cited take locked ArchSmall). A fault of
    form: the take goes on as the helper's seat, and a note says so."""
    if (seat != "OWNER" or args.action not in ("take", "idle") or not os.environ.get("RM_ROLE_UNIT")
            or model.OWNER_SAID or model.BY_CARD or not model.PER_RULING):
        return seat
    own = resolve_seat(getattr(args, "seat", None), required=False)
    if not own or own == "OWNER":
        return seat
    print("note: a launched run's --per-ruling %s does not make his OWNER hold; the bridge is taken as %s"
          % (model.PER_RULING, own), file=sys.stderr)
    model.PER_RULING = ""
    return own


def cmd_bridge(args, seat):
    """Dispatch only. Each action is its own function so the take rule — the one piece
    with a real race in it — can be read and tested without the other three."""
    seat = _helper_ruling_take_seat(args, seat)
    seat = model.bridge_identity(seat)      # a worker holds as itself, so every holder-vs-seat check below can tell
    evs, w = load()
    holder, since, purpose = w.bridge_holder, w.bridge_since, w.bridge_purpose

    # ⛔ `to` is a `give`-only positional that argparse accepts for every action.
    # `rimflow bridge take BOGUS --for x` used to exit 0 and print success with the
    # word silently discarded. A target nobody reads is a typo that looks like it
    # worked, so refuse it here — argparse cannot make one positional conditional on
    # another without a subparser per action.
    if args.to and args.action != "give":
        die("`bridge %s` takes no target, and %r was about to be ignored.\n"
            "  a target is for `bridge give`:  rimflow bridge give BENCH|free\n"
            "  what you probably meant:        rimflow bridge %s --for \"<what for>\""
            % (args.action, args.to, args.action))

    try:
        hk = model.bridge_host_key(getattr(args, "host", None) or model.ambient_bridge_host())
    except model.SchemaError as e:          # a typo'd --host: a refusal naming the known hosts, not a traceback
        die(str(e))
    if args.action in ("take", "idle"):
        _refuse_pipe_hold(hk, getattr(args, "despite", None))
    if args.action == "take" and not args.force:
        wait_for_kept_game(hk)
    if getattr(args, "mine", False):
        # `release --mine` (ralph_a loop, ralph_loop_design §1.2): free the bridge ONLY if this seat holds it. A
        # plain release frees anyone's hold (recorded); a loop's after-every-pass release must never cut across
        # another window, so a hold that is not ours is left alone and nothing is written.
        if args.action != "release":
            die("--mine is a `bridge release` flag (got `bridge %s --mine`)" % args.action)
        r = lock_reading(hk)
        if r is not None:                    # the lock says whose it is: this process tree's, or nothing is released
            if not r.get("mine"):
                print("bridge release --mine: this process tree does not hold the %s bridge (%s) - nothing released"
                      % (hk, r["line"]))
                return 0
            _restore_owed_settings(seat, seat, hk)
            if hk != model.DEFAULT_BRIDGE_HOST:
                return _bridge_other_host(args, seat, w, hk)
            return _bridge_release(seat, w, seat)
        now, tok = _bridge_hold(hk)          # no lock readable here: the ledger's hold, as before
        if now != seat:
            print("bridge release --mine: %s does not hold the %s bridge (holder: %s) - nothing released"
                  % (seat, hk, now or "nobody"))
            return 0
        if hk == model.DEFAULT_BRIDGE_HOST:
            _restore_owed_settings(seat, now)
        # 🔴 CHECK + RELEASE ATOMICALLY (review M5, TOCTOU): a take landing between the check above and the release
        # used to be released out from under its seat. Under the bridge lock (which every take's re-check + append
        # also holds) the hold is RE-READ, and released only while it is still THIS seat's take (same holder, same
        # take event) that the check saw.
        with _bridge_lock():
            now2, tok2 = _bridge_hold(hk)
            # the SAME take the check saw, not just our seat's name: another window of this seat may have re-taken it
            # in the gap, and an old loop's cleanup must not release the new window's hold (GPT review 2026-10-30)
            if now2 != seat or tok2 != tok:
                print("bridge release --mine: the %s bridge changed hands before the release (holder now: %s) - "
                      "nothing released" % (hk, now2 or "nobody"))
                return 0
            if hk != model.DEFAULT_BRIDGE_HOST:
                return _bridge_other_host(args, seat, w, hk)
            return _bridge_release(seat, w, holder, expect_token=tok2)
    unrecorded = 0
    if args.action == "who" and seat == "OWNER" and not _relayed_owner_command():
        unrecorded = _stamp_bare_bridge(w)
    if hk != model.DEFAULT_BRIDGE_HOST:
        if args.action == "release":
            _restore_owed_settings(seat, holder, hk)
        return _bridge_other_host(args, seat, w, hk)
    if args.action == "who":
        return _bridge_who() or unrecorded
    if args.action == "give":
        # under the bridge lock on a fresh replay, like take and release: his handover must not interleave with a
        # take's driver-lock acquire + append (GPT review 2026-10-30)
        with _bridge_lock():
            _, w = load()
            return _bridge_give(args, seat, w, w.bridge_holder)
    if args.action == "release":
        _restore_owed_settings(seat, holder)
        return _bridge_release(seat, w, holder, force=args.force)
    if args.action == "idle":
        r = lock_reading()
        if r is not None and r["state"] == "UNKNOWN":
            print("NOT TAKEABLE  " + r["line"])
            return 1
        # The lock's live other-seat holder decides alone, before any store read: since 88faedc870 the away interval
        # is a control-store setting, and a store that could not be read raised a traceback here although the lock
        # had already answered (tip check red on selftest_game_lock, 2026-12-08, RIMMANDRAKE_FIX_TIP_CHECK_RED_BC9943D7).
        from rimflow import control_settings as CS     # the module owner_interaction raises from
        ev, refusal = None, _live_other(r, seat, "a delegated take is")
        if not refusal:
            try:
                holder, idle, holds = _lock_view(w, evs, r)
                owner = _owner_verdict(holds, evs) if holder == "OWNER" else None
                ev, refusal = _delegated_gate(holder, seat, idle, args.purpose, args.flyer, owner=owner)
                refusal = refusal or _driver_owner_gate(seat, evs)[0]
            except CS.SettingUnreadable as e:
                print("NOT TAKEABLE  COULD NOT LOOK: the away interval could not be read: %s" % e)
                return game_lock.EX_BLIND
        dl = None if refusal else _archmagi_lock_path()     # what the take behind this report would refuse on
        refusal = refusal or (driver_lock.refusal(dl, driver_lock.my_identity()) if dl else None)
        if refusal:
            print("NOT TAKEABLE  " + refusal)
            return 1
        print("TAKEABLE  %s" % ev["why"])
        return 0
    return _bridge_take(args, seat, w, holder, purpose)


def sync_game_state(w, seat, announce=True):
    """Measure the game, and correct the record if the machine contradicts it.

    \U0001f534 OWNER, 2026-08-22 12:47: *"there should be precisely ONE place that variable
    is recorded and no more."* That place is the ledger, and this is the only thing that
    writes to it without him. It exists so that no seat ever again reports a disagreement
    between what is recorded and what is true \u2014 there is nothing to report, because
    the reading corrects the record as it takes it.

    Returns (state, reading, corrected_from) where corrected_from is None if nothing moved.
    """
    reading = probe.measure()
    corrected = probe.contradicts(w.game, reading)
    if corrected is None:
        return w.game, reading, None
    was = w.game
    _emit({"seat": seat, "event": "game", "state": corrected, "measured": True,
           "evidence": reading["evidence"]}, w, quiet=True)
    w.game = corrected
    if announce:
        sys.stderr.write("\u2699\ufe0f  game state corrected %s \u2192 %s (measured: %s)\n"
                         % (was, corrected, reading["evidence"]))
    return corrected, reading, was


def cmd_game(args, seat):
    _, w = load()

    # No state given: MEASURE. Any seat, any time, no announcement needed.
    if not getattr(args, "state", None):
        state, reading, was = sync_game_state(w, seat, announce=False)
        print("running   : %s   (%s)"
              % ("RUNNING" if reading["running"] else
                 "NOT RUNNING" if reading["running"] is False else "UNMEASURED",
                 reading["evidence"]))
        if was is None:
            print("recorded  : %s" % state)
        else:
            print("recorded  : %s  \u2192 corrected to %s, measured now" % (was, state))
        return 0

    ev = {"seat": seat, "event": "game", "state": args.state}
    # \u2b50 `seat` here is OWNER whenever broadcast.py is the caller, because it forces
    # RIMFLOW_SEAT — the event says WHOSE authority the state change carries, which is
    # always his. `ranBy` says whose HANDS were on it, which is a different question and
    # the one nobody could answer on 2026-08-25. Absent when the owner ran it himself.
    ran_by = (os.environ.get("RIMFLOW_RAN_BY") or "").strip().upper()
    if ran_by and ran_by != seat:
        ev["ranBy"] = ran_by
    note = (getattr(args, "note", None) or "").strip()
    if note:
        ev["text"] = note
    _emit(ev, w, quiet=True)
    print("game is %s" % args.state)
    if note:
        print("  note: %s" % note)
    # 🔴 DOWN AND ONLY DOWN, because that is what `model._apply` actually does.
    # This read `!= "UP"` and announced a clearing that had not happened for
    # GOING_DOWN, LOADING and DEPLOYING. The clearing itself was narrowed to DOWN
    # deliberately — GOING_DOWN is the moment the flag is most load-bearing, since
    # that is when a seat drops everything postponable and works the this-deployment
    # list before the window shuts — and this line was left behind, telling the seat
    # its urgent list had just been emptied at exactly the moment it had not.
    # ⚠️ One sentence in one place; if `_apply`'s rule ever moves, this moves with it.
    if args.state == "DOWN":
        print("every --this-deployment flag is now cleared.")
    return 0


# ---------------------------------------------------------------------------
# capability — PROJECT_MATURITY_DASHBOARD_1's registry, written ONLY here.
#
# ⛔ NO HOOKS, NO GATE. This command records a self-declared rung; it never
# blocks `file`/`claim`/`close`/anything else, and nothing here checks that a
# rung is "true" before accepting it — that is the ruling, verbatim: the
# lightest proof possible, self-declared through `validated`, and `played`
# gated only by `model._who_refusal`'s existing per-verb permission mechanism
# (the same one `game UP` already uses), not by a new check invented for this.
# ---------------------------------------------------------------------------
def cmd_capability(args, seat):
    _, w = load()
    if args.action == "list":
        return _capability_list(w)
    if not args.system:
        die("`capability %s` needs a system name: "
            "capability set <SYSTEM> --function-rung … --content-rung …" % args.action)
    if args.action == "retire":
        return _capability_retire(args, seat, w)
    return _capability_set(args, seat, w)


def _capability_retire(args, seat, w):
    """Remove a row from the registry — for a system that turned out not to be a
    system at all (a survey error, a folder folded into another mod). The ledger
    keeps the history; the projection and every count drop the row."""
    if args.system not in w.capabilities:
        die("`capability retire`: no row named %r — `capability list` shows what exists."
            % args.system)
    if args.function_rung or args.content_rung:
        die("`capability retire` takes no rungs — it removes the row.")
    ev = {"seat": seat, "event": "capability", "system": args.system,
          "retired": True, "evidence_ref": args.evidence_ref, "note": args.note}
    _emit(ev, w, quiet=True)
    print("capability %s retired — the row leaves every count; ledger history stays."
          % args.system)
    return 0


def _capability_set(args, seat, w):
    if not args.function_rung and not args.content_rung:
        die("`capability set` needs --function-rung and/or --content-rung — "
            "setting neither records nothing.\n"
            "  function ladder: %s\n"
            "  content  ladder: %s"
            % (" -> ".join(model.FUNCTION_RUNGS), " -> ".join(model.CONTENT_RUNGS)))
    ev = {"seat": seat, "event": "capability", "system": args.system,
          "function_rung": args.function_rung, "content_rung": args.content_rung,
          "evidence_ref": args.evidence_ref, "date": args.date, "note": args.note}
    _emit(ev, w, quiet=True)
    cap = _replay_now().capabilities.get(args.system)
    print("capability %s -> function=%s content=%s"
          % (args.system, cap.function_rung if cap else "?",
             cap.content_rung if cap else "?"))
    return 0


def _capability_list(w):
    if not w.capabilities:
        print("(no capabilities recorded yet — seed with `capability set`)")
        return 0
    for name in sorted(w.capabilities):
        cap = w.capabilities[name]
        print("%-40s function=%-13s content=%-11s date=%-11s evidence=%s"
              % (name, cap.function_rung or "-", cap.content_rung or "-",
                 cap.date or "-", cap.evidence_ref or "-"))
    return 0


# ---------------------------------------------------------------------------
# artifact — the one door for a new game artifact
# ---------------------------------------------------------------------------
def cmd_artifact(args, seat):
    """`rimflow artifact accept <path> --kind dump|log|save|modlist [--official]`

    ⛔ DRY RUN unless `--apply`, like the importer and for the same reason: it
    registers an artifact and files work off it, and both are easier to review than to
    undo. ⛔ And it NEVER auto-fixes a dangling reference — that is a decision, not a
    repair. See `artifact.py`.
    """
    # The same dual-import shim as `model`/`priority` at the top of this file — a bare
    # relative import fails when cli.py is run as a SCRIPT, which is how every seat
    # runs it. See the try/except beside `from . import model, priority`.
    try:
        from . import artifact as art
    except ImportError:
        from rimflow import artifact as art
    if args.action != "accept":
        die("only `accept` exists so far")
    text, dangling, provided = art.accept(
        args.path, args.kind, official=args.official, by=seat.lower(),
        write=args.apply)
    # 🔴 A CUT REPORT SAYS IT WAS CUT, AND THE TWO NUMBERS SURVIVE THE CUT. The head of
    # the report was printed at 44 lines with nothing to mark the edge, so a run whose
    # dangling-reference section fell below line 44 read exactly like a run that found
    # none — and `accept` hands back both counts, which this discarded. The counts are
    # the answer the command exists to give; they now print whether or not the prose fit.
    lines = text.splitlines()
    print(text if args.full else "\n".join(lines[:44]))
    if not args.full and len(lines) > 44:
        print("... %d more line(s) NOT SHOWN. Re-run with --full for the whole report."
              % (len(lines) - 44))
    print("%d defName(s) readable in the artifact; %d cited name(s) DANGLING."
          % (len(provided), len(dangling)))
    if not args.apply:
        print("\nDRY RUN — nothing registered, nothing filed, no report written.")
        print("Re-run with --apply to commit this.")
    return 0


# ---------------------------------------------------------------------------
# lint — read-only checks over the repo, never a ledger write
# ---------------------------------------------------------------------------
def cmd_lint(args, seat):
    if getattr(args, "proofs", None):
        w = model.replay(model.read())
        bad = prooflint(args.proofs, w.items.get(args.proofs))
        for b in bad:
            print("REFUSED %s %s" % (args.proofs, b))
        print("%s: %d proof line%s the live lane would refuse" % (args.proofs, len(bad), "" if len(bad) == 1 else "s"))
        return 1 if bad else 0
    if not args.citations:
        die("`lint` needs --citations or --proofs <ID>.")
    import citations_lint
    return citations_lint.main()


# ---------------------------------------------------------------------------
# sweep — LISTS, NEVER DELETES
# ---------------------------------------------------------------------------
def cmd_sweep(args, seat):
    if not args.transient:
        die("`sweep` needs --transient. It is the only sweep there is.")
    import time
    names = set()
    # Transient/ is where transient output lives as of 2026-08-27. The directory is
    # gitignored, so `git ls-files` can no longer find any of it — walk the disk.
    # README.md is the convention itself and is never swept.
    tdir = os.path.join(model.ROOT, "Transient")
    if os.path.isdir(tdir):
        for n in os.listdir(tdir):
            if n != "README.md" and not n.startswith("."):
                names.add(os.path.join("Transient", n))
    # Legacy: root-level TRANSIENT_* from before the move. Kept so a stray one is
    # still reported rather than becoming invisible.
    for line in git("ls-files", "TRANSIENT_*").splitlines():
        names.add(line)
    for n in os.listdir(model.ROOT):
        if n.startswith("TRANSIENT_"):
            names.add(n)
    if not names:
        print("no transient files.")
        return 0
    print("%d transient file(s). ⚠️ THIS LISTS ONLY — nothing here is deleted, ever."
          % len(names))
    # ⚠️ ONE `git log` call for every name, not one PER name. Each subprocess spawn
    # costs ~0.8s on this filesystem regardless of whether the file is even tracked,
    # and Transient/ is explicitly designed to accumulate for ~14 days — 400 files
    # measured 2026-09-08 turned this into a ~5-minute silent hang (all prints are
    # deferred past the loop, so nothing appears on stdout while it runs). `--name-only`
    # with a control-character-prefixed commit header lets one log walk answer "last
    # commit that touched path P" for every P at once.
    log_out = git("log", "--name-only", "--format=\x01%h %ad %an", "--date=short",
                  "--", "Transient", "TRANSIENT_*")
    last_by_name: dict[str, str] = {}
    cur = None
    for line in log_out.splitlines():
        if line.startswith("\x01"):
            cur = line[1:]
        elif line.strip():
            last_by_name.setdefault(line.strip(), cur)
    rows = []
    for n in sorted(names):
        p = os.path.join(model.ROOT, n)
        try:
            age = (time.time() - os.path.getmtime(p)) / 86400.0
        except OSError:
            age = -1
        rows.append((age, n, last_by_name.get(n) or "(untracked — never committed)"))
    for age, n, last in sorted(rows, reverse=True):
        print("  %6s  %-34s %s"
              % ("%.1fd" % age if age >= 0 else "?", n, last))
    print("Deciding one is stale is a judgement. Read it, then delete it by hand.")
    return 0


# ---------------------------------------------------------------------------
# render / reindex — NOT MINE. render.py belongs to another agent.
# ---------------------------------------------------------------------------
def _render_module():
    """-> rimflow.render, or None if that file does not exist yet.

    ⚠️ The outer `except ImportError` used to retry `from rimflow import render` after
    that exact import had already raised — dead code that could only fail a second
    time, and it made the two-shim pattern look like three cases. The two shims that
    matter are the ones every other import in this file uses: relative for
    `python3 -m rimflow.cli`, absolute for the script path every seat actually types.

    🔴 "NOT THERE" AND "WOULD NOT IMPORT" ARE DIFFERENT ANSWERS. An `ImportError` raised
    from INSIDE render.py — a dependency it cannot find, a name it imports that moved —
    looks identical here to the file being absent, and `_delegate` then told the seat
    "render.py does not exist yet ... it is another agent's file", which is a sentence
    about a file sitting right there on disk. The reader goes looking for a missing
    module while the real traceback is the thing they needed. So the absence is
    established by LOOKING, and anything else is re-raised with its own message.
    """
    try:
        from . import render                                    # noqa: F401
        return render
    except ImportError:
        pass
    try:
        from rimflow import render                              # noqa: F401
        return render
    except ImportError as e:
        if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       "render.py")):
            die("rimflow/render.py IS on disk but would not import: %s\n\n"
                "That is a break inside render.py or something it imports — not a "
                "missing file, and\nnot the ledger, which is untouched. Run "
                "`python3 -c \"import rimflow.render\"` for the\nfull traceback, or "
                "ask its owner." % e)
        return None


def _delegate(fnname):
    """Hand the verb to render.py and get out of the way.

    ⚠️ `main(argv)` is preferred over the bare function so that render.py's OWN
    argument handling and OWN output format apply. Calling `render()` directly would
    make this file quietly responsible for how a render is invoked and printed, which
    is how a thin wrapper becomes a second implementation.
    """
    def run(args, seat):
        mod = _render_module()
        if mod is None:
            die("`%s` lives in rimflow/render.py, which does not exist yet — it is "
                "another agent's file and this CLI deliberately does not contain a "
                "second renderer. The ledger is unaffected; %s only rebuilds derived "
                "views from it." % (args.cmd, args.cmd))
        rest = list(getattr(args, "rest", None) or [])
        main_ = getattr(mod, "main", None)
        if callable(main_):
            rc = main_([args.cmd] + rest)
        else:
            fn = getattr(mod, fnname, None)
            if fn is None:
                die("rimflow/render.py exists but exposes neither main() nor %s(). Ask "
                    "its owner for the entry point; nothing was written." % fnname)
            rc = fn()
        return rc if isinstance(rc, int) else 0
    return run


# ---------------------------------------------------------------------------
# ARGUMENTS
# ---------------------------------------------------------------------------
def _filing_flags(s):
    """The filing gate's three ways, on both doors that make work (`file`, `spawn`; filing_gate.py)."""
    s.add_argument("--not-now", dest="not_now", metavar='"<class>: <evidence>"',
                   help="a helper run that files work: why this run cannot do the work now. Classes: no-tool, "
                        "fix-unknown, owner-act, files-held, independent, other-mod (filing_gate.py). With no evidence "
                        "the filing is refused: do the work in the run")
    s.add_argument("--did-it", dest="did_it", metavar="<sha>",
                   help="files NOTHING: the work was done in this run at <sha>, a commit on origin/main that is not "
                        "ledger-only. Resolves a recorded refusal")
    s.add_argument("--not-worth-it", dest="not_worth_it", metavar='"<why>"',
                   help="files NOTHING: the finding is not worth the touch (CLAUDE.md test 1). Resolves a recorded refusal")


def _direct_triage(args, seat):
    """`rimflow direct triage [--dry-run]`: the open mine lines in groups; a line a run finished DONE or a done item took
    over is closed with that evidence, every other line stays (direct_triage.py)."""
    import contextlib
    import io
    import direct_line as DL
    import direct_triage as DT
    import detached_helper as DH
    evs, w = load()
    owed = _owed()
    records, cause = [], None
    try:
        records = list(DH.all_records(create=False))
    except OSError as e:
        cause = "%s: %s" % (type(e).__name__, e)
    if cause:
        print("COULD NOT LOOK at the run records (%s): nothing is closed, because 'no run' cannot be told from an unread folder." % cause)
        return 2

    def closer(iid, said):
        a = build_parser().parse_args(["direct", "close", iid, said])
        a.publish = False
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cmd_direct(a, seat) or 0
        if rc:
            print(buf.getvalue().strip())
        return rc
    DT.run(w, evs, model.canonical(seat), DT.run_facts(records), closer, DL.read_owed,
           os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT, dry_run=getattr(args, "dry_run", False))
    return 0


def cmd_direct(args, seat):
    """`rimflow direct open|mark|release|close` -- the direct line (design/specs/2026-12-05-direct-line/boundary.md).

    A known job is opened in one line and closed in one line, and one worker holds it from its start to its end (owner
    2026-12-05). open: one `file` event of kind direct, no prose, no preflight, no shape; `mine` (the default: no
    dispatcher ever starts it) or `open` (one free worker may start it once, on the short path). mark: one note that
    sets the mark of any item (a filed ticket the Conductor takes into his window). release: hands it back. close: one
    close, with a sha or one line of evidence and no form guard; a sha that changes code asks for its one fresh read
    first (the owner's card "Code yes, the rest no"), and the line stays open until it is read."""
    import direct_line as DL
    words = [w for w in (args.rest or []) if w is not None]
    verb = args.verb
    if verb == "triage":
        return _direct_triage(args, seat)
    if getattr(args, "dry_run", False):
        # --dry-run is triage's alone; open/mark/release/close used to ignore it and write (2026-12-14: a dry open
        # minted a real line, and the real open after it made a second one).
        die("direct %s has no --dry-run: it would write. Only `direct triage --dry-run` changes nothing. "
            "REPAIR: run it without --dry-run when you mean it" % verb)
    if verb == "open":
        mark = "mine"
        if len(words) > 1 and words[0].lower() in model.DIRECT_MARKS:
            mark = words.pop(0).lower()
        line = " ".join(words).strip()
        if not line:
            die("direct open needs its one line: rimflow direct open [mine|open] \"<the job>\"")
        _, w = load()
        iid = args.id_ or DL.mint_id(line, set(w.items))
        args.id = iid
        _emit({"seat": seat, "event": "file", "id": iid, "kind": model.DIRECT_KIND, "title": line,
               "for": args.for_ or seat, "mark": mark}, w, quiet=True)
        print("direct line %s (%s): %s" % (iid, mark, line))
        print("  close it in one line: rimflow direct close %s <sha | \"<one line of evidence>\">" % iid)
        return 0
    if not words:
        die("direct %s needs the item id" % verb)
    iid = args.id = words.pop(0)
    _, w = load()
    it = w.items.get(iid)
    if it is None:
        die("direct %s: no item %s" % (verb, iid))
    if verb == "mark":
        mark = words.pop(0).lower() if words and words[0].lower() in model.DIRECT_MARKS else "mine"
        why = " ".join(words).strip()
        _emit({"seat": seat, "event": "note", "id": iid, "text": "%s %s%s" % (model.DIRECT_NOTE, mark,
                                                                            " - " + why if why else "")}, w, quiet=True)
        print("direct line %s: %s" % (iid, mark))
        return 0
    if verb == "release":
        why = " ".join(words).strip()
        _emit({"seat": seat, "event": "note", "id": iid, "text": "%s %s" % (model.DIRECT_RELEASED, why or "back to the list")},
              w, quiet=True)
        print("direct line %s released: the list's ordinary path holds it again" % iid)
        return 0
    # close
    said = " ".join(words).strip()
    if not said:
        die("direct close needs a sha or one line of evidence: rimflow direct close %s <sha | \"<evidence>\">" % iid)
    sha_given = DL.is_sha(said)
    if not getattr(it, "direct", None):
        print("%s is not a direct line: the ordinary close reads it" % iid)
        cargs = build_parser().parse_args(["close", iid] + (["--sha", said] if sha_given else ["--no-code", said]))
        cargs.publish = getattr(args, "publish", False)
        return cmd_close(cargs, seat)
    ev = {"seat": seat, "event": "close", "id": iid}
    if sha_given:
        root = os.environ.get("RIMFLOW_GIT_CWD") or model.ROOT
        try:
            full, owed = DL.read_owed(root, said)
        except DL.CouldNotLook as e:
            print("COULD NOT LOOK: %s. The line %s stays open; nothing is read as owed or as clear." % (e, iid))
            return 2
        if owed:
            print("READ OWED (%s): %s of %s changes code that has no fresh read yet. The line %s stays open.\n"
                  "  %s\n  then: rimflow direct close %s %s"
                  % (DL.READ_CARD, ", ".join(owed), said, iid, DL.read_command(said, owed), iid, said))
            return 3
        ev.update(sha=said, uncheckedLifted=True, reason="direct line: %s" % (git("log", "-1", "--format=%s", full)
                                                                          or full[:11]))
    else:
        ev.update(sha=head_sha() or "none", noCode=said, reason="direct line")
    _emit(ev, w, quiet=True)
    print("direct line %s closed: %s" % (iid, said))
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="rimflow",
        description="One master queue, derived from an append-only ledger. "
                    "`rimflow next --seat <SEAT>` is the only command you need to "
                    "start work.")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--seat", help="BENCH|FOUNDRY|OWNER (legacy seats replay only). "
                                       "Beaten by RIMFLOW_SEAT; refused if unresolvable.")
    common.add_argument("--target", default="v1",
                        help="active version the priority engine filters on (v1)")
    common.add_argument("--mode", help="afk suppresses items whose needs is `owner`")
    # 🔴 THE OWNER'S WORD IS THE AUTHORIZATION — his ruling, 2026-08-22:
    # *"I need to be able to simply tell you things as the owner and it's understood
    # that that agent now has owner authorization. I don't want to route through weird
    # python calls."* He was pasting `! RIMFLOW_SEAT=OWNER python3 …` lines to exercise
    # his own authority, which proved nothing except that he could paste.
    # 🔑 This is STRICTLY better evidence than the paste was: the ledger now carries
    # what he actually SAID, verbatim, instead of a command anyone could have typed.
    # 🔑 ONE FIELD PER KIND OF AUTHORITY (owner, by card 2026-10-11). His words go in
    # --owner-said; a card he clicked is --by-card; a standing ruling is cited with
    # --per-ruling; the agent's own reason is --why and never his field.
    common.add_argument("--owner-said", dest="owner_said", metavar="\"…\"",
                        help="act as OWNER on his instruction. His words: typo fixes and "
                             "joining his own sentences are fine if the meaning is "
                             "unchanged. Never your own words — those go in --why.")
    common.add_argument("--by-card", dest="by_card", nargs="?", const="yes",
                        metavar="\"question → picked option\"",
                        help="act as OWNER on a decision he took by question card. The "
                             "option label is OUR text, so it goes here, not in "
                             "--owner-said (his typed notes may still go there). The "
                             "WHOLE card (question, picked option's description, other "
                             "options) is found in the card store and stamped as `card`; "
                             "a bare --by-card takes the card answered last.")
    common.add_argument("--per-ruling", dest="per_ruling", metavar="<item-id|event>",
                        help="act as OWNER under a standing ruling of his, cited by its "
                             "item id or ledger event (tsn) instead of re-quoting it. A "
                             "ruling stands until he changes it.")
    common.add_argument("--why", dest="agent_why", metavar="\"…\"",
                        help="the acting agent's own reason, in its own words (e.g. a "
                             "self-initiated restart). Recorded as `why`; grants nothing.")
    common.add_argument("--publish", action="store_true",
                        help="after the write, land exactly the paths it wrote (its ledger shard, OWNER.jsonl for an "
                             "OWNER event, any item prose) with one ./publish, and print PUBLISHED <sha>; exit 4 when "
                             "the write stands but the landing failed (ledger_landing.py)")
    sub = p.add_subparsers(dest="cmd")

    def add(name, help_, fn, parents=(common,)):
        s = sub.add_parser(name, parents=list(parents), help=help_)
        s.set_defaults(fn=fn)
        return s

    s = add("next", "the one item to work now. It LEASES what it offers, under the seat, for a window asking about "
            "itself; asked about another seat (--seat beside a different AGENT_SEAT) it is a read, as --peek",
            cmd_next)
    s.add_argument("--bench", action="store_true",
                   help="REP/OWNER only: the whole board triaged — per-seat "
                        "counts, RIPE, IN TROUBLE, and what needs him")
    s.add_argument("--ringed", action="store_true",
                   help="accepted and ignored (owner 2026-10-30: his presence at the machine withholds nothing)")
    s.add_argument("--peek", action="store_true",
                   help="read-only: writes nothing (no lease, no measured game-state stamp, no "
                        "git-index cache write); shows the recorded game state")
    s.add_argument("--acceptance", action="store_true",
                   help="read-only: built/validated items grouped by the cheapest level "
                        "they owe, for an acceptance sitting (FOUNDRY: L0-GREEN-FULL, "
                        "L3; BENCH: L4; OWNER: all)")

    s = add("implemented", "the implementation is PUBLISHED at --sha (refused unless on "
            "origin/main) and every L0 criterion passes: records the level-tagged "
            "manifest + derived needs in ONE event -> built (or done if nothing owed)",
            cmd_implemented)
    s.add_argument("id")
    s.add_argument("--sha", required=True, help="the published commit (an ancestor of "
                                                "origin/main)")
    s.add_argument("--criteria-file", dest="criteria_file",
                   help="one criterion per line: `A1 L1: what is observed`. Default: "
                        "the item's `## criteria` section, every bullet level-tagged")
    s.add_argument("--none-owed", dest="none_owed", action="store_true",
                   help="say out loud that nothing beyond L0 is owed (-> done on a level-tagged pass at this sha)")
    s.add_argument("--no-code", dest="no_code", metavar="\"<what>\"",
                   help="--sha is a ledger-only rebuild on today's main and nothing in the work changed: say why. "
                        "Accepted only when the item's recorded build is under it, unchanged, with no later work naming the item "
                        "(that build is named in why)")
    s.add_argument("--live", help=LIVE_HELP)

    s = add("reconcile", "judge commits that name an item: complete|partial|unrelated. "
            "Changes NO state; stops `next` re-offering those commits", cmd_reconcile)
    s.add_argument("id")
    s.add_argument("--verdict", required=True, choices=("complete", "partial", "unrelated"))
    s.add_argument("--sha", nargs="+", required=True,
                   help="the commits judged (as `next` lists them)")
    s.add_argument("--remaining", help="one line: what is left. Required for partial")

    s = add("show", "everything the ledger says about one item", cmd_show)
    s.add_argument("id")

    s = add("pilot", "the Test Pilot rule: list what it routes, or print the spawn ticket for one item", cmd_pilot)
    s.add_argument("id", nargs="?")
    s.add_argument("--host", choices=("auto",) + testpilot_route.HOSTS, default="auto")

    s = add("preflight", "report ticket filing facts with --trigger create, or read the recorded timings", cmd_preflight)
    s.add_argument("id", nargs="?")
    s.add_argument("--build-index", action="store_true", help="prepare the installed-mod scan (outside any door)")
    s.add_argument("--sweep", action="store_true", help="every open ticket once, inside a 40 s hang guard, one timing line each")
    s.add_argument("--timing", action="store_true", help="the recorded run time per door: count, p50, p95, max, refusals")
    s.add_argument("--last", type=int, default=200, help="with --timing: the last N runs (0 = all)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--trigger", choices=("create", "pickup"), default="pickup")

    s = add("why", "why is this item not being offered", cmd_why)
    s.add_argument("id")

    s = add("namecheck", "does a proposed item name follow PROJECT_VERB_INTENTION_TWIST?",
            cmd_namecheck)
    s.add_argument("name", nargs="?")
    s.add_argument("--bank", action="store_true", help="retired: prints that the bank is gone")

    s = add("ack", "take ownership of an incident; a ring or a read is not one", cmd_ack)
    s.add_argument("id")
    s.add_argument("--plan", required=True, help="what happens next")
    s.add_argument("--recover-min", dest="recover_min", type=int, help="minutes to recovery (default: the table's)")
    s.add_argument("--trigger", help="the plan's line a program can check: '<metric> <op> <number>' (op < <= > >= == !=, "
                   "metric a status.json key) or 'after <YYYY-MM-DDTHH:MMZ>', joined by ';', any one true calls a run "
                   "(design/specs/2026-11-19-incident-clerk/boundary.md)")

    s = add("incident-read", "record an Operations incident read end record (acks with --plan, or hands to Conductor with --refused)",
            cmd_incident_read)
    s.add_argument("id")
    s.add_argument("--plan", help="what happens next (outcome done; acknowledges the incident)")
    s.add_argument("--trigger", help="the plan's line a program can check (same syntax as rimflow ack --trigger)")
    s.add_argument("--recover-min", dest="recover_min", type=int, help="minutes to recovery (default: the table's)")
    s.add_argument("--refused", metavar="REASON", help="outcome refused with a reason from handoff_routes.json (routes to Conductor)")

    s = add("incident-line", "write the line he sees first; not an ack", cmd_incident_line)
    s.add_argument("id")
    s.add_argument("line")
    s.add_argument("--not-the-same-ask", metavar="WHY", help="the plan's answered ask is not what this line is about")

    s = add("ops-escalate", "a Sonnet Operations run hands what is fishy to one Opus run (ops_escalate.py)", cmd_ops_escalate)
    s.add_argument("--what", required=True, help="what is fishy, in one line the Opus run starts from")
    s.add_argument("--incident", help="the incident it is about, if any")

    s = add("incidents", "the told ledger's open incidents", cmd_incidents)
    s.add_argument("--all", action="store_true")

    s = add("file", "create work — for any seat, including another's", cmd_file)
    s.add_argument("id", help="SUBJECT_INTENT_TWIST, e.g. BRIDGE_HANG_UNSTICK_THIRD_TIME_LUCKY "
                   "(rimflow namecheck)")
    s.add_argument("--for", dest="for_", required=True)
    s.add_argument("--title", required=True)
    s.add_argument("--kind", default="task")
    s.add_argument("--row", help="V1 milestone row; unrowed items sort LAST")
    s.add_argument("--target-field", dest="target_field", default="v1",
                   help="v1|v2 — what this item targets (not the filter)")
    s.add_argument("--needs", choices=model.NEEDS)
    s.add_argument("--provider", choices=model.PROVIDERS,
                   help="the mark 'this runs on <provider>': every other starter leaves the ticket (start_check.py). The mark is the "
                        "user's ORDER only when the act carries the user's words; without the user's words the mark is a "
                        "preference that the router leaves when that provider has been out of room for over a day "
                        "(work_router.stale_order)")
    s.add_argument("--spec", help="path to a draft spec, recorded as provenance")
    s.add_argument("--caused-by", dest="caused_by")
    _filing_flags(s)
    # 🔑 owner, 2026-08-23: "make rimflow file ask - does this replace an existing item?"
    # Nine items were closed by hand at the bench that evening; THREE of them were alive
    # only because a successor took the work over and nobody went back. `supersede` already
    # existed and was simply never reached for - filing is the verb people know. So the ask
    # lives HERE, at the moment the successor is born, not in a rule anyone must remember.
    s.add_argument("--replaces", dest="replaces", metavar="ID",
                   help="this item takes over ID's work: supersede ID in the same act, "
                        "so the parent closes and names its successor")
    s.add_argument("--effect", metavar="CHECK",
                   help="an outcome check a program runs: path-has:<repo path>::<text>, path-lacks:<repo path>::<text> "
                        "or cmd:<command> (exit 0 holds, 1 fails). The check must fail now; the list_effect tick closes the "
                        "item when the check holds (list_effect.py)")
    s.add_argument("--holds-why", dest="holds_why", metavar="WHY",
                   help="the check holds already: why it cannot be seen failing (recorded beside it)")
    s.add_argument("--blocked-on", dest="blocked_on", action="append", metavar="ITEM",
                   help="file it blocked on this predecessor item, in the same act and publish (repeat for several): no "
                        "lane sees the ticket without its order. Checked as `block --on` checks it")
    s.add_argument("--block-until", dest="block_until", choices=model.BLOCK_UNTIL,
                   help="with --blocked-on: the level of the predecessor that ends the block (default done)")
    s.add_argument("--block-reason", dest="block_reason",
                   help="with --blocked-on: the block's reason (default: filed in order: follows <ITEM>)")
    s.add_argument("--wait-until", dest="wait_until", metavar="DATE",
                   help="file it with a dated wait, in the same act and publish (YYYY-MM-DD or ISO time, ahead of now); "
                        "takes --wait-reason")
    s.add_argument("--wait-reason", dest="wait_reason", help="with --wait-until: who acts next and on what")
    s.add_argument("--wakes", metavar="TIMER|SHOW|HIS",
                   help="with --kind owed: what wakes the line when no dated wait or outcome check does: a timer "
                        "(<unit>.timer) whose program acts, SHOW (a look he owes) or HIS (his decision). An owed line "
                        "names one of these four (owed.filing_fault); a later `note --text \"WAKES: <...>\"` sets it")
    s.add_argument("--independent", metavar="WHY",
                   help="no order is needed: why (a filing whose facts suspect an order, and states none, is returned "
                        "until it gives --blocked-on or this; order_signals.py)")

    s = add("file-set", "file several tickets with their order as one act (a JSON plan; order_signals.plan_problems)",
            cmd_file_set)
    s.add_argument("plan", help='a JSON file: {"tickets": [{"id", "for", "title", "blocked_on": [<ID>...] or '
                   '"independent": "<why>", and kind, needs, effect, holds_why, spec, caused_by, not_now, '
                   'block_reason}], "caused_by", "not_now", "set"}')

    s = add("effect", "give an item its outcome check (the list_effect tick closes it when the check holds), or "
            "--clear it", cmd_effect)
    s.add_argument("id")
    s.add_argument("--check", help="path-has:<repo path>::<text> | path-lacks:<repo path>::<text> | cmd:<command>")
    s.add_argument("--holds-why", dest="holds_why", metavar="WHY",
                   help="the check holds now and did not fail at the item's filing: why it cannot be seen failing")
    s.add_argument("--clear", action="store_true", help="remove the item's outcome check")

    s = add("shape", "record the ticket split (each a check with its fooled_by line, "
            "or a route), or --enter to name it for Work intake (list_shape.py)", cmd_shape)
    s.add_argument("id")
    s.add_argument("--parts", help="a JSON list of parts, or @<path> to a file of one: [{\"name\", \"effect\": "
                                   "\"<check>\" or null, \"fooled_by\": \"what would pass this check and leave the need "
                                   "unmet\", \"route\": null or {\"who\": judge|owner|conductor|review, \"ask\", "
                                   "\"resumes\"}, \"holds_why\": optional}]")
    s.add_argument("--size", choices=("small", "large"), default="small",
                   help="size label kept on the ledger (default: small)")
    s.add_argument("--enter", action="store_true", help="make the unshaped item due for Work")
    s.add_argument("--leave", action="store_true", help="take that naming off")

    s = add("home", "the home, group and flag of a list ticket, kept on the ledger (list_home.py prints the list)", cmd_home)
    s.add_argument("id", nargs="?")
    s.add_argument("--home", help="mod:<folder> | pipeline:<part> | game:<need> | machine:<name> | unplaced")
    s.add_argument("--group", help="a lower-case slug: tickets that one run could read together")
    s.add_argument("--flag", default="CANNOT TELL", help="LOOKS CURRENT | LOOKS OVERTAKEN | CANNOT TELL (default)")
    s.add_argument("--reason", help="what overtook it (LOOKS OVERTAKEN), or why no home fits (unplaced)")
    s.add_argument("--from", dest="from_file", metavar="ROWS", help="a file of rows: ID, HOME, GROUP, FLAG, REASON, tabs between")

    s = add("claim", "take it under a LEASE and start it (-> doing); never re-offers it",
            cmd_claim)
    s.add_argument("id")
    s.add_argument("--token", help="the lease token `next` printed when it reserved this "
                                   "item for you (renews it instead of taking a new one)")
    s.add_argument("--despite-park", metavar="WHY", help="claim a parked ticket (a block that holds or a dated wait "
                   "ahead) anyway: why. The Conductor window or the owner only; a launched run is refused")
    s = add("start", "begin work, no lease (kept for scripts); never refused for missing prose; refused on a parked "
            "ticket", _simple("start"))
    s.add_argument("id")
    s.add_argument("--despite-park", metavar="WHY", help="start a parked ticket anyway: why (the Conductor window or "
                   "the owner only)")
    s.add_argument("--despite-lease", metavar="WHY", help="start it although another run holds it under a live lease: why")
    s = add("renew", "keep YOUR lease alive (every 10 min; it lapses at 45)",
            _lease_verb("renew"))
    s.add_argument("id")
    s.add_argument("--token", required=True)
    s = add("release", "give YOUR lease back early, so the item is offered again",
            _lease_verb("release"))
    s.add_argument("id")
    s.add_argument("--token", required=True)

    s = add("live", "the no-AI sweep's reading of a promise; RUNNER only (reopens the same item, or puts it back)",
            cmd_live)
    s.add_argument("id")
    s.add_argument("--result", required=True, choices=("broken", "kept"))
    s.add_argument("--detail")
    s.add_argument("--shared-with", dest="shared_with",
                   help="broken only: the host item this outage is charged to (deadman_check.shared_hosts); the host "
                        "takes the death, this item only reopens")
    s.add_argument("--by", choices=(model.SWEEP_RING,),
                   help="the writer of the reading: `sweep` for the live sweep (deadman_check.py), whose `kept` is the "
                        "clear reading of its own ring (list_dispatch.alarm_facts)")
    s = add("guard", "show a class guard test failing on this instance, and record it; a fix that died closes only with one",
            cmd_guard)
    s.add_argument("id")
    s.add_argument("--test", required=True, help="repo-relative selftest*.py the nightly sweep runs; it must fail now, not crash")
    s.add_argument("--instance", metavar="\"<args>\"", help="arguments that replay the instance, when the fix is already in")
    s = add("direct", "a known job in one line each way (design/specs/2026-12-05-direct-line): open [mine|open] "
            "\"<the job>\" | mark <ID> [mine|open] [why] | release <ID> [why] | close <ID> <sha | \"<evidence>\"> | "
            "triage [--dry-run] (the open mine lines in groups; closes those a run finished DONE or a done item took)",
            cmd_direct)
    s.add_argument("verb", choices=("open", "mark", "release", "close", "triage"))
    s.add_argument("--dry-run", dest="dry_run", action="store_true", help="triage only: print the groups and close nothing; open, mark, release and close refuse it (they would write)")
    s.add_argument("rest", nargs="*", help="open: [mine|open] the line; mark/release/close: the id, then the rest")
    s.add_argument("--id", dest="id_", help="open: the id to file it under (default: minted from the line)")
    s.add_argument("--for", dest="for_", help="open: the seat it is for (default: this seat)")
    s = add("close", "close it against a commit (any seat; --reason if not yours)",
            cmd_close)
    s.add_argument("id")
    s.add_argument("--sha", help="the published commit that did the work; HEAD is never assumed")
    s.add_argument("--no-code", dest="no_code", metavar="\"<what>\"",
                   help="instead of --sha: what was finished that no commit shows")
    s.add_argument("--evidence", help="what ran and its result, or a path: records a pass at --level on this sha with the close")
    s.add_argument("--level", choices=model.LEVELS, help="the level of that pass (default L0). " + model.LEVELS_MEANING)
    s.add_argument("--config", help="what that pass ran on, e.g. full-578 (default: close)")
    s.add_argument("--live", help=LIVE_HELP)
    s.add_argument("--remainder", metavar="<ID>", help="the item that holds the spec parts this close leaves unbuilt")
    s.add_argument("--despite-lease", metavar="WHY", help="close it although another run holds it under a live lease: why")
    s.add_argument("--no-remainder", dest="no_remainder", metavar="\"<why>\"",
                   help="why nothing is owed, where the close's words or the last note read as if a spec part were unbuilt")
    s.add_argument("--reason", help="why it is done/dead — required in practice when "
                                    "the item is another seat's; the ledger records "
                                    "which seat ruled")
    s.add_argument("--ring-class", dest="ring_class", choices=model.RING_CLASSES,
                   help="an alarm item's ring: true-reading (the alarm read real state truly, landed work cleared it, no "
                        "tool at fault: no death, no guard owed; needs --evidence and a clear reading since the ring) or "
                        "tool-fault (a tool was wrong: the guard gate stands)")

    s = add("block", "something is WRONG (this is not `needs`)", cmd_block)
    s.add_argument("id")
    s.add_argument("--reason", required=True)
    s.add_argument("--on", action="append",
                   help="a predecessor item this waits on; repeat for several (all must reach --until)")
    s.add_argument("--until", choices=model.BLOCK_UNTIL,
                   help="the level of --on that ends the wait (default done). Reaching it makes the "
                        "item offerable again at once; the next claim writes the unblock")
    s.add_argument("--kind", choices=model.BLOCK_KINDS,
                   help="what it waits on: item (--on), owner, judge, live (game/bridge), time (--lift-at), external. "
                        "Default: item with --on. `other` (and no --on, no --kind) is refused: it names no lift event")
    s.add_argument("--lift-at", dest="lift_at", help="--kind time: when the wait ends (YYYY-MM-DD or ISO time)")

    s = add("wait", "a dated wait on a slow external: out of focus until the date (RO2)", cmd_wait)
    s.add_argument("id")
    s.add_argument("--until", required=True, help="YYYY-MM-DD or an ISO time, ahead of now")
    s.add_argument("--reason", required=True)

    s = add("unwait", "end a dated wait early", _simple("unwait", (("reason", "reason"),)))
    s.add_argument("id")
    s.add_argument("--reason")

    s = add("unblock", "the wrong thing is fixed", cmd_unblock)
    s.add_argument("id")
    s.add_argument("--reason")
    s.add_argument("--note", help="optional note written on the item in the same act and publish")

    s = add("verify", "record a RUN. Immutable; a fail stands forever", cmd_verify)
    s.add_argument("id")
    s.add_argument("--result", required=True, choices=("pass", "fail", "partial"))
    s.add_argument("--config", required=True, help="e.g. full-578 or min-13")
    s.add_argument("--evidence", help="path to the log, dump or screenshot")
    s.add_argument("--sha", help="defaults to the built sha with --criterion, else "
                                 "git HEAD")
    s.add_argument("--level", choices=model.LEVELS,
                   help="the validation level this run exercised. " + model.LEVELS_MEANING)
    s.add_argument("--outcome", help="what the run ended in, a word of failure_class.py (COULD NOT LOOK, KILLED, "
                   "MOD FAILURE, ...); one that is not the work's own is in no pilot streak")
    s.add_argument("--criterion", help="the outstanding criterion this run tests; a "
                   "pass drops it (built -> validated; the last one -> done). Any seat "
                   "may record one on a built item")

    s = add("finding", "name what a run found", cmd_finding)
    s.add_argument("--from", dest="from_", required=True,
                   help="ITEM/run-N@config")
    s.add_argument("--name", required=True, help="the finding's name, UPPER_SNAKE")
    s.add_argument("--type", required=True)
    s.add_argument("--severity", required=True)
    s.add_argument("--id", help="host item; derived from --from when it is a run")

    s = add("spawn", "turn a finding into work, for any seat", cmd_spawn)
    s.add_argument("--from", dest="from_", required=True, help="a finding or run name")
    s.add_argument("--for", dest="for_", required=True)
    s.add_argument("--name", required=True,
                   help="the new item: SUBJECT_INTENT_TWIST (rimflow namecheck)")
    s.add_argument("--kind", default="task")
    s.add_argument("--needs", choices=model.NEEDS)
    s.add_argument("--provider", choices=model.PROVIDERS,
                   help="the mark 'this runs on <provider>': every other starter leaves the ticket (start_check.py). The mark is the "
                        "user's ORDER only when the act carries the user's words; without the user's words the mark is a "
                        "preference that the router leaves when that provider has been out of room for over a day "
                        "(work_router.stale_order)")
    s.add_argument("--spec")
    s.add_argument("--title", help="one line for the board (default: the name)")
    _filing_flags(s)
    s.add_argument("--this-deployment", dest="this_deployment", action="store_true",
                   help="jumps the queue; cleared automatically when the game leaves UP")
    # ⛔ NO `--id` HERE, and it is not an oversight to re-fix. `spawn` is in
    # `model.ITEMLESS`: the verb refuses an `id` outright ("Its cause is `from` and its
    # product is `name`"), and `cmd_spawn` has never read one. The flag was registered
    # anyway until 2026-09-03, so `rimflow spawn --id FOO …` exited 0, printed success,
    # and discarded the word — the same typo-that-looks-like-it-worked that
    # `cmd_bridge` refuses `bridge take BOGUS` for. Gone, so argparse says so out loud.

    s = add("needs", "set WHEN an item can be worked (offline|deploy|game-up|bridge|"
            "harvest|owner)", cmd_needs)
    s.add_argument("id")
    s.add_argument("--to", required=True,
                   help="offline|deploy|game-up|bridge|harvest|owner")
    s.add_argument("--reason")   # optional since 2026-08-22 — nothing reads it

    s = add("provider", "order an item to a provider: every other starter leaves it (codex|gemini|claude; none lifts)",
            cmd_provider)
    s.add_argument("id")
    s.add_argument("--to", required=True, choices=model.PROVIDERS + ("none",))
    s.add_argument("--from", dest="from_provider", choices=model.PROVIDERS,
                   help="change the order only if it still names this provider")
    s.add_argument("--reason", help="the order's words, or who ordered it")

    s = add("retarget", "move it between v1 and v2 — a planning move", cmd_retarget)
    s.add_argument("id")
    s.add_argument("to", help="v1|v2")
    s.add_argument("--reason")   # optional since 2026-08-22 — nothing reads it

    s = add("reassign", "hand an item to the other window (BENCH, or OWNER overriding)",
            _simple("reassign", (("to", "to"), ("reason", "reason"))))
    s.add_argument("id")
    s.add_argument("--to", required=True)
    s.add_argument("--reason")   # optional since 2026-08-22 — nothing reads it

    s = add("reclaim", "return YOUR OWN abandoned doing item to the ready pool so next offers it again",
            _simple("reclaim", (("reason", "reason"),)))
    s.add_argument("id")
    s.add_argument("--reason")   # optional

    s = add("drop", "this will not be done (refused while open items wait on it, unless --successor or "
            "--release-dependents --why)", cmd_drop)
    s.add_argument("id")
    s.add_argument("--reason", required=True)
    s.add_argument("--successor", metavar="ID", help="the item that replaces it: blocks on it follow ID")
    s.add_argument("--release-dependents", action="store_true",
                   help="release every block waiting on it (needs --why)")
    s.add_argument("--despite-lease", metavar="WHY", help="drop it although another run holds it under a live lease: why")

    s = add("supersede", "a better item replaces it", cmd_supersede)
    s.add_argument("id")
    s.add_argument("--by", required=True)
    s.add_argument("--reason")
    s.add_argument("--despite-lease", metavar="WHY", help="supersede it although another run holds it under a live lease: why")

    s = add("raise", "put an open item at the top of its seat's `next` (escalation)",
            _simple("raise", (("reason", "reason"),)))
    s.add_argument("id")
    s.add_argument("--reason")

    s = add("walk", "the owner's live walk: `staged` (any seat; scene and save ready, pre-reviewed) or `done` "
            "(OWNER: he walked it; relay with --owner-said/--by-card/--per-ruling). W1-W4 read it: `rimflow walks`",
            cmd_walk)
    s.add_argument("phase", choices=("staged", "done"))
    s.add_argument("id")
    s.add_argument("--save", help="staged: the save or scene he will walk")
    s.add_argument("--found", type=int, help="done: findings the automated lanes had missed (a count >= 0)")
    s.add_argument("--findings", help="done: the ids those findings were filed as, comma-separated")
    s.add_argument("--detail", help="one line: what was walked or what it found")

    s = add("walks", "W1-W4 of the owner's live walk (work_allocation_framework §3.6), read from `walk` events",
            cmd_walks)
    s.add_argument("--json", action="store_true")

    s = add("note", "a line of context. Prose belongs in items/<ID>.md",
            _simple("note", (("text", "text"),)))
    s.description = ("A note with --owner-said, --by-card or --per-ruling is the OWNER's (by design, owner card "
                     "2026-10-11): it lands as seat OWNER in OWNER.jsonl, so commit that shard; your own note takes "
                     "--why alone.")
    s.add_argument("id")
    # the text either way (`note <ID> "<text>"` or `--text "<text>"`): a usage error for a positional text was a fault
    # of form that refused the Conductor (RIMMANDRAKE_NEVER_REFUSE_THE_CONDUCTOR_SEVEN_REFUSALS_ONE_NIGHT); _parse joins
    s.add_argument("text_words", nargs="*", metavar="text", help="the note's text (or --text)")
    s.add_argument("--text")

    s = add("seat", "announce what this seat is doing", cmd_seat)
    s.add_argument("state", choices=("ready", "busy", "idle"))
    s.add_argument("--reason")
    s.add_argument("--item")
    # 🔑 The handoff. POLICY.md's 90% ritual names this flag; a fresh seat reads it out
    # of the ledger and resumes without re-deriving anything.
    s.add_argument("--note", help="one line: where you stopped. THIS is the handoff.")

    s = add("bridge", "one driver at a time — two windows driving one game is unattributable",
            cmd_bridge)
    s.add_argument("action", choices=("take", "release", "who", "give", "idle"))
    s.add_argument("to", nargs="?",
                   help="give only: BENCH | free")
    s.add_argument("--for", dest="purpose",
                   help="one line: what you are driving it FOR. The other window reads "
                        "this to judge whether to wait or go do something else.")
    s.add_argument("--force", action="store_true",
                   help="take it even though another window holds it and is awake. "
                        "Records that you did.")
    s.add_argument("--idle-ok", dest="idle_ok", action="store_true",
                   help="delegated take (owner card 2026-10-26 19:06): succeeds without his word whenever the bridge "
                        "is free/ours/stale (his OWNER hold uses the control-store away interval; never flyer "
                        "flight); his presence at the machine is not read "
                        "(owner 2026-10-30)")
    s.add_argument("--flyer", action="store_true",
                   help="the purpose is a flyer's flight: --idle-ok refuses (flight needs a human present). "
                        "`bridge idle` alone reports whether a delegated take would succeed, taking nothing.")
    s.add_argument("--host", default=None,
                   help="which game: archmagi (default) | stevedesktop, or a second game on a machine, stevedesktop.b. "
                        "Each has its own lock. RM_GAME_INSTANCE=b with no --host means this machine's b.")
    s.add_argument("--mine", action="store_true",
                   help="release only: free the bridge only if THIS seat holds it; another's hold is left alone "
                        "and nothing is written (exit 0). For loops that release after every pass")
    s.add_argument("--despite-hold", dest="despite", metavar="WHY", default=None,
                   help="take/idle only: pass his `./pipe off game:<g>` on purpose (the Conductor staging his walk), "
                        "as game_lock.py claim --despite-hold; the hold is named on stderr. Other holds still apply")

    s = add("game","OWNER only — announce the game state", cmd_game)
    s.add_argument("state", nargs="?", choices=model.GAME_STATES,
                   help="omit to MEASURE the game and correct the record from it")
    # 🔑 GAME_STATE_HAS_NO_STAMPER_1's second half. The prose the old game.json
    # carried - what is left to do, where the blocker is, what this load is FOR -
    # had nowhere to go once the state moved into the ledger, so it was being lost
    # at exactly the moment it was most worth keeping. It is optional: a state
    # change with nothing to say should not have to invent something.
    s.add_argument("--note", default=None,
                   help="one line of context for this state change, e.g. what "
                        "the load is for or why it went down")

    s = add("capability", "PROJECT_MATURITY_DASHBOARD_1's registry: a system's "
            "maturity grid (function x content), self-declared", cmd_capability)
    s.add_argument("action", choices=("set", "list", "retire"))
    s.add_argument("system", nargs="?",
                   help="set only: the system/capability name, free text")
    s.add_argument("--function-rung", dest="function_rung",
                   choices=model.FUNCTION_RUNGS,
                   help="planned -> designed -> implemented -> runnable -> validated "
                        "-> played (played is OWNER only)")
    s.add_argument("--content-rung", dest="content_rung", choices=model.CONTENT_RUNGS,
                   help="none -> placeholder -> authored -> final")
    s.add_argument("--evidence-ref", dest="evidence_ref",
                   help="what shows it: a log line, a screenshot path, a session note")
    s.add_argument("--date", help="when the EVIDENCE happened, YYYY-MM-DD "
                                  "(defaults to unset; the event's own ts still records "
                                  "when it was FILED)")
    s.add_argument("--note", help="one line of context")

    s = add("sweep", "list stale TRANSIENT_* files. LISTS ONLY", cmd_sweep)
    s.add_argument("--transient", action="store_true")

    s = add("lint", "read-only repo checks. LISTS ONLY, never writes the ledger",
            cmd_lint)
    s.add_argument("--citations", action="store_true",
                   help="a doc may not cite a closed/dropped/superseded item "
                        "as still live (DETERMINISM_ASSESSMENT.md SS8, C6)")
    s.add_argument("--proofs", metavar="ID",
                   help="the item's live-proof lines the live lane would refuse (cut criterion, `$`, a load, a flyer, "
                        "his ledger, a missing script); exit 1 on any (PROOFLINT_WIRE_AT_FILING_NOT_AT_RUN)")

    s = add("artifact", "accept a new game artifact. DRY RUN unless --apply",
            cmd_artifact)
    s.add_argument("action", choices=["accept"])
    s.add_argument("path")
    s.add_argument("--kind", required=True,
                   choices=["dump", "log", "save", "modlist"])
    s.add_argument("--official", action="store_true",
                   help="freeze it as the design target. Owner only.")
    s.add_argument("--apply", action="store_true",
                   help="register it, write the report, file the item")
    s.add_argument("--full", action="store_true", help="print the whole report")

    s = add("queue", "render this seat's queue view, then print it (render-on-read)",
            cmd_queue)
    s.add_argument("which", nargs="?", default=None,
                   help="BENCH or FOUNDRY (default: this seat)")
    s.add_argument("--path", action="store_true",
                   help="render, then print only the view's path")
    s.add_argument("--full", action="store_true",
                   help="the whole rendered view (the default shows items running or touched today, at most %d)"
                        % COMPACT_SECTIONS)
    s.add_argument("--acceptance", action="store_true",
                   help="print built/validated work grouped by cheapest owed level "
                        "(same as `next --acceptance`); renders nothing")
    s.add_argument("--owed", action="store_true",
                   help="only the open `kind: owed` items (what this seat owes), at most 40 lines; renders nothing")
    s.add_argument("--all", action="store_true", help="with --owed: every line, no 40-line cap")
    s = add("render", "rebuild queue/*.md (owned by render.py)",
            _delegate("render"))
    s.add_argument("rest", nargs=argparse.REMAINDER,
                   help="passed straight through to render.py")
    s = add("reindex", "rebuild every derived view from the ledger (owned by render.py)",
            _delegate("reindex"))
    s.add_argument("rest", nargs=argparse.REMAINDER,
                   help="passed straight through to render.py")
    s = add("pipeline", "the Maturation Pipeline's pause switch and forecast: pipeline pause|resume|next|status "
                        "(owned by maturation_dispatch.py; RIMMANDRAKE_ADD_PAUSE_ALL_AND_UP_NEXT_HOLD_LEAKED)",
            _pipeline)
    s.add_argument("rest", nargs=argparse.REMAINDER,
                   help="passed straight through to maturation_dispatch.py (pause [MOD] --why ... [--until T], "
                        "resume [MOD] --why ..., next [--within 30m], status)")
    return p


def _pipeline(args, seat):
    """`rimflow pipeline ...` -> maturation_dispatch.py's own verbs (one code path, none copied here)."""
    rest = list(args.rest or [])
    if not rest or rest[0] not in ("pause", "resume", "next", "status"):
        print("usage: rimflow pipeline pause|resume|next|status ... (maturation_dispatch.py <verb> --help)")
        return 2
    import maturation_dispatch as MD
    return MD.main(rest)


READ_ONLY = ("show", "why", "sweep", "lint", "render", "reindex", "queue", "pilot", "preflight", "incidents",
             "namecheck", "pipeline")  # namecheck: a pure read the seatless nightly calls (NIGHTLY_COP_FIX_RED_MTJJIN_ODMC)


# \u26d4 Bare assent is not an instruction. These are the words that mean "I agree
# with what you just said" rather than "do this" — the whole class the `--owner-said`
# guard exists to refuse. A short INSTRUCTION ("game up", "drop it") is admitted.
ASSENT_ONLY = frozenset((
    "y", "n", "ok", "okay", "yes", "yep", "yeah", "yup", "sure", "fine", "go",
    "go ahead", "do it", "please", "please do", "approved", "agreed", "correct",
    "right", "confirmed", "sounds good", "good", "great", "perfect", "no", "nope",
))


def _norm_said(said):
    """Lowercase, strip punctuation and collapse space, so 'Yes!' == 'yes'."""
    return " ".join("".join(c for c in said.lower() if c.isalnum() or c.isspace()).split())


def _check_owner_said(said):
    """-> None. His words are recorded as he typed them, never refused for their form (owner 2026-11-20: "When I say
    something I don't want to hear it sounded like a question"; RIMMANDRAKE_STOP_GATES_DEMANDING_OWNER_WORDS_HE_
    ALREADY_SPOKE). A guard that refused a quote ending in "?" refused 30 of his own instructions ("Could you make a big
    excel spreadsheet ...?"). A bare assent ("yes", "do it") is his word on what the Conductor proposed: it is recorded,
    and a note asks for --why to name what he agreed to when none is given. Nobody writes words he did not say here:
    that rule binds the caller, and no form check can enforce it."""
    if _norm_said(said) in ASSENT_ONLY and not (getattr(model, "AGENT_WHY", "") or "").strip():
        print("note: --owner-said %r is recorded as his assent; add --why \"<what he agreed to>\" next time so a reader "
              "knows what it answered" % said[:40], file=sys.stderr)


def _check_per_ruling(ref):
    """`--per-ruling` stamps seat OWNER, so it must name something: an item id, or a ledger event by `<tsn>` or
    `<shard>.jsonl:<tsn>` (RIMFLOW_FIX_PER_RULING_UNCHECKED). A ruling filed in the other clone needs a pull first."""
    evs, w = load()
    if ref in w.items:
        return
    shard, sep, tsn = ref.rpartition(":")
    stem = shard[:-len(".jsonl")] if shard.endswith(".jsonl") else None
    if (not sep or stem) and any(str(ev.get("tsn")) == tsn and (not stem or stem in (ev.get("seat"), "events"))
                                 for ev in evs):
        return
    die("`--per-ruling %s` names no item and no ledger event, and it would stamp this event seat OWNER.\n"
        "  cite  an item id, or the ruling event's <tsn> or <shard>.jsonl:<tsn> (filed in the other clone? pull first)\n"
        "  or    act as your own seat, with --why" % ref[:80])


def _resolve_command_seat(args):
    """-> the seat this invocation acts under. Refuses rather than guessing.

    🔴 HIS QUOTE DECIDES THE SEAT, AND IT IS READ FIRST. The order used to be
    seat-then-quote, so a window with no ambient seat was refused outright — *"I
    cannot tell which seat I am, and I will not guess"* — on a command the OWNER had
    just told it to run, while the verbatim words that answer the question sat unread
    on the same command line. CHARTER.md and the global rules both send an agent to
    `--owner-said` as THE route through a refusal; being refused by the seat guard on
    the way to it is the one outcome that makes that instruction impossible to follow.

    ⚠️ THIS GRANTS NOTHING NEW. `--seat OWNER --owner-said "…"` was always accepted,
    so the old ordering refused exactly one case: nobody had configured a window. And
    a seat that IS named is still validated, because a typo silently discarded is the
    same defect `bridge take BOGUS` was fixed for.
    """
    raw = getattr(args, "owner_said", None)
    said = (raw or "").strip()
    model.AGENT_WHY = (getattr(args, "agent_why", None) or "").strip()
    by_card = (getattr(args, "by_card", None) or "").strip()
    per_ruling = (getattr(args, "per_ruling", None) or "").strip()
    if per_ruling and not re.fullmatch(r"[A-Za-z0-9_.:/-]+", per_ruling):
        die("`--per-ruling` takes a reference — the ruling's item id or ledger event "
            "(e.g. BIOME_SPECIFIC_FAUNA_LAW_1, OWNER.jsonl:1791736328105579900) — not a "
            "quote. %r has spaces or punctuation in it." % per_ruling[:80])
    if per_ruling:
        _check_per_ruling(per_ruling)
    if per_ruling == conductor_acts.RULING:
        # owner 2026-11-19: only six acts stay his; the rest is the Conductor window's, recorded as its act (never his
        # words), its why tagged `delegated: conductor act:` so his daily digest lists it
        ok, txt = conductor_acts.cli_gate(model.AGENT_WHY)
        if not ok:
            die(txt)
        model.AGENT_WHY = conductor_acts.tagged(model.AGENT_WHY)
    if getattr(args, "by_card", None) is not None:
        by_card = _find_card(by_card)
    model.BY_CARD, model.PER_RULING = by_card, per_ruling
    # ⛔ AN EMPTY QUOTE IS NOT "NO QUOTE". `--owner-said ""` (or a shell that expanded a
    # variable to nothing) used to fall straight through to ordinary seat resolution:
    # the command ran under BENCH or FOUNDRY, the authorization the caller believed they
    # had was silently absent, and the ledger recorded a seat acting on its own. Refuse,
    # so the two cases can never be confused — the whole point of the flag is that his
    # words, and only his words, are what lands on the event.
    if raw is not None and not said:
        die("`--owner-said` was passed with nothing in it.\n\n"
            "An empty quote is not authorization, and it must not quietly become a "
            "normal seat\ncommand — that would run under BENCH or FOUNDRY while you "
            "believed it ran as OWNER.\n\n"
            "  quote him   --owner-said \"<his words, verbatim>\"\n"
            "  or drop it  and act as your own seat")
    if said:
        _check_owner_said(said)
        # Validated, then discarded: a named-but-wrong seat still refuses; a missing
        # one no longer does, because his words are the authorization.
        resolve_seat(getattr(args, "seat", None), required=False)
        model.OWNER_SAID = said
        return "OWNER"
    if by_card or per_ruling:
        # His decision (a card he clicked) or his standing ruling: OWNER's authority,
        # recorded in its own field rather than as words he never typed.
        resolve_seat(getattr(args, "seat", None), required=False)
        return "OWNER"
    # `show`, `why` and `sweep` never write, so they must not refuse for want of a
    # seat — debugging the queue is exactly what you do when your window is misconfigured.
    if args.cmd in READ_ONLY:
        seat = (os.environ.get("RIMFLOW_SEAT") or getattr(args, "seat", None)
                or os.environ.get("AGENT_SEAT") or _role_file_seat() or "BUILD")
        seat = model.canonical(seat.strip().upper())
        return seat if seat in model.SEATS else "BUILD"
    return resolve_seat(getattr(args, "seat", None))


def _find_card(by_card):
    """The answered card a --by-card relays, found in the host's card store or this repo's recent transcripts and set on
    model.BY_CARD_FULL, so the event carries the picked option's DESCRIPTION, not just our label
    (RIMMANDRAKE_RECORD_CARD_OPTION_TEXT_LABEL_LOST_THE_ART: "needs bigger art" lived only there and was lost).
    A bare --by-card takes the card answered last, and its summary becomes the text. -> the byCard text to record."""
    import card_capture
    try:
        card = card_capture.find(by_card, session=os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    except Exception as e:  # noqa: BLE001
        card, why = None, "%s: %s" % (type(e).__name__, e)
    else:
        why = "store %s and this repo's recent transcripts" % os.environ.get("RM_CARDS_STORE", "<agent storage>/cards")
    if not card:
        sys.stderr.write("⚠️  --by-card: no answered card matched %r (searched %s). The event records only this text; "
                         "if the picked option had a description, quote it in --why or the item's prose.\n"
                         % (by_card[:80], why))
        return by_card
    model.BY_CARD_FULL = card
    if card_capture.norm(by_card) in ("", "yes"):
        by_card = "; ".join("%s → %s" % (q.get("header") or q.get("question", "")[:80],
                                         ", ".join(o.get("label", "") for o in q.get("picked") or []) or q.get("answer", ""))
                            for q in card.get("questions") or [])
    return by_card


def main(argv=None):
    av = sys.argv[1:] if argv is None else argv
    if av[:1] == ["pipe"]:      # `rimflow pipe ...` is the one-line pipeline control (control.py): no ledger
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import control
        return control.main(av[1:])
    _bind_paths()
    if av[:1] == ["said"]:      # `rimflow said ...`: his typed words and what each is bound to (said.py; page
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # design/specs/2026-12-14-his-words-stay-open)
        import said
        return said.main(av[1:])
    p = build_parser()
    args = p.parse_args(argv)
    if not getattr(args, "cmd", None):
        p.print_help()
        return 1
    if getattr(args, "cmd", None) == "note":       # the text either way: positional words, --text, or both joined
        args.text = " ".join(x for x in ([args.text] if args.text else []) + list(args.text_words or []) if x.strip())
        if not args.text.strip():
            p.error("note needs its text: rimflow note <ID> \"<text>\" (or --text \"<text>\")")
    import clock_times                              # an estimated clock time is returned before any write
    import principal
    found = clock_times.unmarked_in_args(args)
    if found:                                       # a principal's write goes on, the note riding on its event
        try:
            _CLOCK_NOTES.append(principal.form(clock_times.what(found), clock_times.refusal(found),
                                               seat=_resolve_command_seat(args)))
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else 2
    if not getattr(args, "publish", False):
        return args.fn(args, _resolve_command_seat(args)) or 0
    ledger_landing.reset()
    try:
        rc = args.fn(args, _resolve_command_seat(args)) or 0
    except SystemExit as e:             # die(): the verb refused; land nothing, but name what it wrote before it did
        rc = e.code if isinstance(e.code, int) else 1
        if isinstance(e.code, str):
            sys.stderr.write(e.code + "\n")
    return ledger_landing.land(args.cmd, getattr(args, "id", None), rc)


if __name__ == "__main__":
    sys.exit(main())
