#!/usr/bin/env python3
"""rimflow/model.py — the event ledger, and the only thing allowed to interpret it.

WHAT THIS REPLACES AND WHY
==========================
Six hand-edited markdown queues, 827 KB across 167 items, four seats sharing one
working tree. Measured 2026-08-20: 68 of 142 items carried a `state:` no tool could
parse, `state: done` had been written three times in the project's history while 116
items had actually closed, and the board reported 0 done and 0 blocked. Items did not
get closed, they got deleted — so the numerator could never rise while the denominator
shrank.

None of that was carelessness. It is what a **shared editable file** does when several
writers each hold a partial view: every edit is a read-modify-write over someone else's
state, and the last writer silently wins.

So the truth moves to an **append-only event log**, and every view is derived from it.

    THE LEDGER IS THE TRUTH. Everything else — queue/<SEAT>.md, the board, this
    module's own `Item` objects — is a projection that can be thrown away and rebuilt.

⚠️ THE LEDGER IS NOW SEVERAL FILES: the frozen `events.jsonl` plus one shard per seat
under `events/`. `read()` merges them and `append()` routes by `ev["seat"]`; see
`SHARD_DIR` below for why (two seats appending to one git-tracked file conflict on
rebase, and the only safe resolution is manual plumbing surgery).

🔴 WHY APPENDING NEEDS A LOCK HERE, AND THE PLAN'S ARGUMENT WAS WRONG
====================================================================
The design's stated safety argument was: on Linux a `write()` to a file opened
`O_APPEND` is atomic below `PIPE_BUF` (4096 bytes), so four seats can append at once
with no coordination. That is true — **on a local filesystem.**

⛔ **This repo is not on one.** `/mnt/d` is a **9p / DrvFs** mount (WSL2 talking to a
Windows drive), and 9p does not serialise concurrent writes. Measured 2026-08-20,
12 processes × 250 events of ~160 bytes each, run twice:

    filesystem            lines written   distinct events   torn lines
    /tmp   (tmpfs)          3000 / 3000      3000 / 3000          0
    /mnt/d (the repo, 9p)    857 / 3000       502 / 3000        355
                             657 / 3000       496 / 3000        161

**Five of every six events vanished, and hundreds of lines were torn in half** — in
the one file that is supposed to be the truth, on the filesystem the repo actually
lives on. The PIPE_BUF argument was quoted from POSIX and never run here.

✅ **`flock` fixes it completely**: 3000/3000, zero torn, twice, at ~2 ms per event.
Isolated further — flock alone is sufficient and re-seeking under the lock changes
nothing, so the failure is that 9p does not serialise the *writes*, not that it
mishandles the append offset.

⚠️ **`flock` is ADVISORY.** It only protects against writers that also take it, which
means `append()` below is the ONLY sanctioned way to write this file. A shell `>>`,
an editor, or any other appender bypasses the lock and can still tear a line.

🔑 The PIPE_BUF ceiling is KEPT anyway, and not as superstition: it bounds an event to
one plausible write, keeps prose out of the ledger, and preserves the no-lock
guarantee for anyone who later moves this to ext4. Prose belongs in `items/<ID>.md`.

⚠️ If the repo ever moves to a native Linux filesystem, or to NFS/SMB, re-run
`selftest_concurrency.py` **in the repo** before trusting anything here. That test's
first version defaulted to `tempfile.mkdtemp()`, which is `/tmp`, and passed 3600/3600
while the real filesystem was losing 83% of writes — a green test measuring the wrong
disk.

NO FIELD EXISTS TWICE
=====================
`items/<ID>.md` holds **prose only** — spec, verify, criteria, notes — and no
front-matter, no `state:`, no title. Every scalar lives in the ledger. A field cannot
drift out of sync with itself if it exists in exactly one place, and drift between two
copies of one field is the single failure this whole design is aimed at.

Stdlib only, and no daemon. Everything is a file in git.
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
_rm_sys.path.append(str(_rm_pl.Path(__file__).resolve().parent))   # tick_scope, for a `from rimflow import model`
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import bridge_holder  # noqa: E402
import ledger_index as _LI  # noqa: E402  (the kept current state of the ledger, for a program that opts in)
try:                                    # the one record of the paths this process wrote (ledger_landing.py)
    from . import ledger_landing as _landing
except ImportError:
    import ledger_landing as _landing  # noqa: E402
import calendar
import copy
import datetime
import fcntl
import json
import os
import re
import socket
import subprocess
import sys
import time

# 🔴 EVERY PATH BELOW IS RESOLVED AT CALL TIME, NEVER BOUND AS A DEFAULT ARGUMENT.
# `def read(path=EVENTS)` binds the production ledger at import, so reassigning
# `model.EVENTS` — which is exactly what a test does — silently leaves read() and
# append() pointed at the real, append-only file. Worse, `check()` calls `read()` with
# no argument, so a redirected test would have replayed production state and, on any
# write path, appended to it. There is no undo for that file. Found 2026-08-20 by the
# CLI's selftest, which had to rebind `read.__defaults__` to work around it.
# ⛔ Do not "simplify" these back to default arguments.
PIPE_BUF = 4096
ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
STATE = os.path.join(ROOT, "infrastructure", "state")
LEDGER = os.path.join(STATE, "ledger")
EVENTS = os.path.join(LEDGER, "events.jsonl")
DEFAULT_EVENTS = EVENTS
# The ledger of the checkout this file is in, whatever ROOT or EVENTS were rebound to: a test never appends to it
# (append; test_process.py).
REAL_LEDGER = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                                            "infrastructure", "state", "ledger"))
ITEMS = os.path.join(STATE, "items")

# 🔑 Prose for an item that has REACHED A TERMINAL STATE lives one level down, in
# items/closed/. Moved 2026-09-19 on the owner's word: 581 of the 730 files in items/
# belonged to done/dropped/superseded work, and FOUNDRY.md sends every seat to grep
# that directory for "what else it settled" — so four fifths of every such sweep was
# walking finished tickets. Nothing is deleted; git holds the provenance either way.
CLOSED = os.path.join(ITEMS, "closed")

# ---------------------------------------------------------------------------
# 🔴 THE LEDGER IS SHARDED BY SEAT, AND `events.jsonl` IS FROZEN HISTORY.
#
# WHAT THIS FIXES. `events.jsonl` is one git-tracked file that BENCH and FOUNDRY both
# append to and both commit. Two seats appending locally and then pushing produces a
# real git CONFLICT inside an append-only file, and the only safe resolution is manual
# plumbing surgery: build the union outside the repo, prove every line parses,
# `git hash-object -w` + `update-index --cacheinfo` + `checkout-index -f`. Done twice
# (`36de6942c`, and again 2026-09-23). ⛔ `checkout --ours/--theirs` silently DISCARDS
# a whole seat's events, which is the loss this ledger exists to prevent.
#
# 🔑 GIT NEVER CONFLICTS ACROSS TWO DIFFERENT FILES. So every NEW event goes to
# `<ledger>/events/<SEAT>.jsonl` — one file per seat, derived from `ev["seat"]` alone —
# and the conflict class becomes structurally impossible rather than carefully handled.
#
# ⛔ `events.jsonl` IS NOT SPLIT, MIGRATED OR REFORMATTED. Its 10,889 historical lines
# stay exactly as committed and stay readable at that path forever; `read()` merges them
# with every shard. Rewriting them would be a history rewrite of the one append-only
# file in this repo, for no gain.
#
# ⚠️ The directory name is the one `append()`'s docstring already anticipated for a
# future monthly roll (`events/2026-08.jsonl`). The two schemes coexist: a seat name is
# uppercase letters, a month is digits, and `ledger_files()` reads whatever is there.
SHARD_DIR = "events"


def _events_path(path=None):
    """Explicit paths and rebound EVENTS win; otherwise honor the process ledger redirect."""
    return path or (EVENTS if EVENTS != DEFAULT_EVENTS else os.environ.get("RIMFLOW_LEDGER") or EVENTS)


def shard_dir(path=None):
    """-> the directory holding the per-seat shards for the ledger IN USE.

    🔑 RELATIVE TO THE LEDGER IN USE, NEVER A HARDCODED ABSOLUTE PATH. `RIMFLOW_LEDGER`
    and a reassigned `model.EVENTS` point the whole tool at a throwaway ledger, and a
    shard path bound to the module constant would let a selftest's appends escape into
    the real repo's ledger — the one file with no undo.
    """
    return os.path.join(os.path.dirname(_events_path(path)) or ".", SHARD_DIR)


def shard_path(seat, path=None):
    """-> the one file every event from `seat` is appended to. Deterministic from the
    seat name alone — no registry, no external state, no per-window configuration."""
    if seat not in SEATS + BRIDGE_HOLDERS:
        raise SchemaError("seat %r is not one of %s" % (seat, ", ".join(SEATS)))
    return os.path.join(shard_dir(path), "%s.jsonl" % seat)


def ledger_files(path=None):
    """-> every file the ledger is spread across, HISTORY FIRST then shards by name.

    The order is the tie-break's outer key (see `read()`), so it is fixed, not
    incidental: the frozen `events.jsonl` precedes every shard, and shards sort by
    filename — which, since a shard is named for its seat, means alphabetically by seat.
    """
    head = _events_path(path)
    out = [head] if os.path.exists(head) else []
    d = shard_dir(head)
    try:
        names = sorted(n for n in os.listdir(d) if n.endswith(".jsonl"))
    except OSError:
        names = []
    return out + [os.path.join(d, n) for n in names]


def item_path(iid, for_write=False):
    """-> where this item's prose IS, live path first, then items/closed/.

    ⚠️ Resolve, never assume. A reader that hardcodes items/<ID>.md silently
    reports "no prose" for every closed item, which reads exactly like an item that
    never had any — the failure this system exists to stop. `for_write=True` always
    returns the LIVE path: new prose is never authored into the archive.
    """
    live = os.path.join(ITEMS, "%s.md" % iid)
    if for_write:
        return live
    if os.path.exists(live):
        return live
    closed = os.path.join(CLOSED, "%s.md" % iid)
    return closed if os.path.exists(closed) else live

# BENCH and FOUNDRY are the live windows (redesign #4, 2026-08-27). The four retired
# seats stay listed so the ledger's history replays and legacy items keep their owners.
# RUNNER (2026-10-25, owner by card: "a new RUNNER record of its own") is no window: the
# test queue's dispatcher writes it from its own clone (~/rm/dispatch) to record what a
# SteveDesktop run measured. It may emit RUNNER_VERBS only - see `_who_refusal`.
# DISPATCHER (2026-10-26, RimFlow v3.0, design/RimMandrake/dispatcher_design_2026-10-26.md §2: "a program, not an AI
# ... records") is no window either: `rimflow/dispatcher.py` notes on an item what it handed out, woke, verified
# or gave up on. It may emit DISPATCHER_VERBS only — it never claims, closes or files.
# Explicit seat registry, not the item-id/namecheck grammar. Future loops register CODEX_<MACHINE>_<LANE> here.
CODEX_SEATS = bridge_holder.CODEX_SEATS
SEATS = ("BENCH", "FOUNDRY", "OWNER", "DECIDE", "BUILD", "CHECK", "REP", "RUNNER", "DISPATCHER") + CODEX_SEATS
# A retired seat -> the seat that inherits its open items (owner by card 2026-11-02, "What should happen to FOUNDRY?"
# -> "Retire it"). The one copy; cli.RETIRED_SEATS is this dict.
RETIRED_SEATS = {"FOUNDRY": "BENCH"}
# Who may hold the bridge without being a seat (RELENTLESS_SEAT_UNTANGLE_FROM_BENCH): a worker that shares the key BENCH
# holds as its own name, so a hold keyed on BENCH never reads as "ours" from both sides. Only `bridge` events carry one
# of these; nobody files for, or runs as, a holder.
# RETIRED_RUN_SEAT is the name the retired build tick wrote (its shard events/RELENTLESS.jsonl, and `seat`/`for`/`to` on
# BENCH lines until 2026-11-30). It is READ ONLY: old lines fold to BENCH (a `bridge` line keeps it, the holder it was),
# and nothing writes it (RIMMANDRAKE_RETIRE_RELENTLESS_NAMES_RENAME_LIVE_ONES_TO_MODERN_PIPELINES).
RETIRED_RUN_SEAT = "RELENTLESS"
BRIDGE_HOLDERS, BRIDGE_SEAT_ENV = bridge_holder.HOLDERS + (RETIRED_RUN_SEAT,), bridge_holder.ENV
bridge_identity = bridge_holder.identity
# 🔑 DISPLAY NAME vs SEAT KEY (CONDUCTOR_NAME_RENAME_BENCH_STEPS_ASIDE, owner 2026-10-28: "make the Conductor
# actually be named the Conductor, instead of Bench"). The v3 Conductor keeps seat KEY "BENCH" — every past event,
# the shard events/BENCH.jsonl, `--seat BENCH`, the role file "AGENT BENCH" and BRIDGE holder names all carry it —
# and is SHOWN as "CONDUCTOR", including its session `--name` since CONDUCTOR_RCNAME_RENAME_DISPATCHER_ALIAS (the
# Dispatcher and seat_restart match "CONDUCTOR" and the alias "AGENT BENCH", session_match.names_of). Anything a
# human or agent reads says `display(seat)`; anything that keys, stores or matches uses the seat itself.
# `canonical()` lets "CONDUCTOR" be typed wherever a seat is accepted; it is never written to the ledger.
SEAT_DISPLAY = {"BENCH": "CONDUCTOR"}
SEAT_ALIAS = {v: k for k, v in SEAT_DISPLAY.items()}


def display(seat):
    """-> the name a human or agent reads for `seat` ("BENCH" -> "CONDUCTOR"); any other seat is itself."""
    return SEAT_DISPLAY.get(seat, seat)


def canonical(seat):
    """-> the ledger seat key for a typed name ("CONDUCTOR" -> "BENCH"); any other name is itself."""
    return SEAT_ALIAS.get(seat, seat)


# 🔑 BENCH IS A READ ALIAS, NO LONGER WRITTEN (SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP, owner 2026-11-03: "1+2
# yes, 3 hold for later ... Let's not break ourselves for name correctness."). In memory the shared key stays "BENCH",
# so every permission check, owner compare and route below is untouched. On DISK a new event from BENCH, and an item
# filed or reassigned to BENCH (`for`/`to`), says CONDUCTOR. Reading folds CONDUCTOR and RETIRED_RUN_SEAT back to BENCH,
# exactly as FOUNDRY's old lines still replay. The shard file stays events/BENCH.jsonl: a path, and the folder/path
# rename is the step he held.
WRITE_NAMES = ("CONDUCTOR",)
_SEAT_FIELDS = {"file": ("for",), "spawn": ("for",), "reassign": ("to",)}


def write_name(seat, env=None):
    """-> the name an event from `seat` is written under: BENCH -> CONDUCTOR; any other seat is itself. `env` is kept for
    the callers that pass it."""
    return "CONDUCTOR" if seat == "BENCH" else seat


def read_name(name, verb=None):
    """-> the in-memory seat key for a name read from disk: CONDUCTOR and RETIRED_RUN_SEAT are BENCH, except a `bridge`
    event's RETIRED_RUN_SEAT, which keeps the holder it was."""
    if name == "CONDUCTOR" or (name == RETIRED_RUN_SEAT and verb != "bridge"):
        return "BENCH"
    return name


def to_disk(ev, env=None):
    """Rename BENCH in `ev` to the names written on disk (in place). -> ev."""
    if ev.get("seat") == "BENCH":
        ev["seat"] = write_name("BENCH", env)
    for f in _SEAT_FIELDS.get(ev.get("event"), ()):
        if ev.get(f) == "BENCH":
            ev[f] = "CONDUCTOR"
    return ev


def from_disk(ev):
    """Fold the written names in `ev` back to the shared key (in place). -> ev."""
    if not isinstance(ev, dict):
        return ev
    verb = ev.get("event")
    if "seat" in ev:
        ev["seat"] = read_name(ev["seat"], verb)
    for f in _SEAT_FIELDS.get(verb, ()):
        if f in ev:
            ev[f] = read_name(ev[f])
    return ev
RUNNER_VERBS = ("verify", "finding", "note", "spawn", "raise", "live")
DISPATCHER_VERBS = ("note",)
# 🔑 RUNNER may also `drop`, but only a HARNESS_REPAIR_ item it spawned itself and nobody has started: testq ingest
# withdraws a repair whose every sighting a fault window invalidated (TESTQ_QUARANTINE_BUILD_WITHDRAW_UNSUPPORTED).
RUNNER_DROPS = "HARNESS_REPAIR_"
# RUNNER may also `unblock` an item whose block names a program's reading as what wakes it (`block --kind external
# --reason "WAKES ON <reading>: ..."`): the SteveDesktop fault tracker wakes the sleeping fault ticket this way.
RUNNER_WAKES = "WAKES ON "


def runner_may_wake(item):
    return item is not None and item.blocked and str(item.blocked_reason or "").startswith(RUNNER_WAKES)


def runner_may_withdraw(item):
    return (item is not None and item.id.startswith(RUNNER_DROPS) and item.spawned_by == "RUNNER"
            and item.state in ("proposed", "ready"))
# 🔑 `spawn` and `raise` joined 2026-10-26 for the no-LLM SteveDesktop steward
# (STEVE_STEWARD_BUILD_NO_LLM_OWNER, design/RimMandrake/work_allocation_framework_2026-10-26.md
# §6.4): an idle lane nobody owns escalates as WORK, so the steward must be able to file
# it. Narrowly: a RUNNER spawn is for BENCH (needs offline) or for OWNER (needs owner)
# and nothing else; see RUNNER_SPAWN_TO and `_who_refusal`. FOUNDRY (needs offline) since
# RETEST_RULE_ONCE_PER_CODE_VERSION: a FlowWorks harness repair is that lane's.
RUNNER_SPAWN_TO = {"BENCH": "offline", "FOUNDRY": "offline", "OWNER": "owner"}
# One more, and only this one (RIMMANDRAKE_ADMIT_INGAME_SPAWN_RUNNER_REFUSES_GAME_UP): the maturation dispatch
# (maturation_dispatch.ITEM, asserted equal in selftest_maturation_dispatch.py) files each in-game acceptance visit as
# RUNNER for BENCH with needs game-up, under its ingame_item_id name.
RUNNER_INGAME_FROM = "RIMMANDRAKE_WIRE_DISPATCH_TO_LAUNCH_BUILDERS_MODS_SAT_IDLE"
RUNNER_INGAME_NAME = re.compile(r"^RIMMANDRAKE_DRIVE_[A-Z0-9_]+_IN_GAME_(ACCEPTANCE_)?VISIT_[A-Z_]+$")

# Item lifecycle. `proposed` means "filed, not yet taken". 🔴 It is NO LONGER a
# completeness gate — the owner removed that on 2026-08-21 (see `start`). An item may be
# claimed and started with no spec, verify or criteria at all.
STATES = ("proposed", "ready", "doing", "built", "validated",
          "done", "dropped", "superseded")

# 🔑 `built` and `validated` — rimflow redesign STEP 2 (2026-10-07; design:
# `design/RimMandrake/rimflow_gpt_review_2026-10-07.md` §2 and
# `rimflow_validation_levels_addendum_2026-10-07.md`, owner decisions at its end).
#   built      the implementation is published (its sha is on origin/main) and every L0
#              (offline) criterion passes; live levels are still owed.
#   validated  at least one live level has passed; more are still owed.
#   done       nothing is owed.
# Entered ONLY by `implemented` (-> built, or done when nothing is owed and the sha has earned it) and by
# a passing `verify --criterion` (built -> validated, -> done on the last one). Neither is
# ever offered by `priority.rank()` (which offers `ready` only) — a built item is
# ACCEPTANCE work, listed by `rimflow next --acceptance`, never implementation work.
# ⚠️ `claim`/`start` on a built item still move it to ready/doing (corrective work) —
# unchanged on purpose; leases are step 3.
OPEN_STATES = ("proposed", "ready", "doing", "built", "validated")
# `block --until`: the levels a blocker can reach that satisfy a block, cheapest first.
BLOCK_UNTIL = ("built", "validated", "done")
# `block --kind`: WHAT an item waits on, as data (PLAN_BUILD_BLOCKED_BY_IS_TEXT_ONLY, owner 2026-11-02: "queued items
# correctly state what they are blocked on and ... not ever be offered to Relentless if blocked"). `item` waits on
# --on ids (lifts at read time when they reach --until), `time` on --lift-at; the rest hold until `unblock`.
# Unset: `item` with --on, else `other` (priority.block_kind). `other` survives here so old events replay; a new one is
# refused at `rimflow block` (it names no lift event).
BLOCK_KINDS = ("item", "owner", "judge", "live", "time", "external", "other")

# The validation ladder, cheapest first (addendum §"The levels that exist today").
# L0 offline · L1 resolved-live on the minimal list · L2 behaviour gauntlet ·
# GREEN-MIN / GREEN-FULL north-star on the minimal / full list · L3 Opus evaluation ·
# L4 human. The ORDER is load-bearing: "cheapest outstanding level" is the first of
# these an item still owes, and that decides its `needs` and its acceptance group.
LEVELS = ("L0", "L1", "L2", "GREEN-MIN", "GREEN-FULL", "L3", "L4")
# the levels in plain words, for a help text that a run reads (selftest_footer_prose.py)
# (at most 260 characters: brief_commands.HELP_CHARS cuts a flag's help at 300)
LEVELS_MEANING = ("Levels, cheapest first: L0 = offline; L1 = the defs load in the live game; L2 = a behaviour test in "
                  "the live game; GREEN-MIN, GREEN-FULL = the north-star bars on the small, the full mod list; "
                  "L3 = an Opus evaluation; L4 = the owner")
# What each level needs to be worked. GREEN-FULL is `bridge` too — the full list is
# not a `needs` value; the acceptance view groups by LEVEL, which carries it.
LEVEL_NEEDS = {"L0": "offline", "L1": "bridge", "L2": "bridge", "GREEN-MIN": "bridge",
               "GREEN-FULL": "bridge", "L3": "bridge", "L4": "owner"}
CRITERION_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,23}$")
CRITERION_TEXT_MAX = 160          # legacy cut length, also a size budget for a spilled criterion
CRITERION_SPILL_PREFIX = "\n[whole criterion: "
# One criterion line: `- A1 L1: defs resolve on the minimal list`. The bullet, the colon
# and the text are optional; the id and the level are not.
CRITERION_LINE_RE = re.compile(
    r"^\s*(?:[-*]|\d+[.)])?\s*(?:\[[ xX]\]\s*)?(?P<cid>[A-Za-z][A-Za-z0-9_.-]{0,23})\s+"
    r"(?P<level>L0|L1|L2|L3|L4|GREEN-MIN|GREEN-FULL)(?![A-Za-z0-9-])\s*[:—-]?\s*"
    r"(?P<text>.*)$")
BULLET_RE = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+\S")


def level_rank(level):
    return LEVELS.index(level) if level in LEVELS else len(LEVELS)


def cheapest_level(levels):
    """-> the first level on the ladder among `levels`, or None for none."""
    levels = [l for l in levels if l in LEVELS]
    return min(levels, key=level_rank) if levels else None


def needs_for_levels(levels):
    """-> the `needs` an item owing `levels` has: that of its CHEAPEST outstanding level
    (addendum rec. 2 — the cheapest, not the first written). None when nothing is owed."""
    c = cheapest_level(levels)
    return LEVEL_NEEDS[c] if c else None


def parse_criteria(text):
    """-> (criteria, untagged). `criteria` = [{"id", "level", "text"}] from every line
    carrying `<ID> <LEVEL>`; `untagged` = bullet lines that carry no level tag — the
    caller refuses on those, because a criterion with no level cannot be routed and
    silently dropping it would let an item reach `done` owing it."""
    crit, untagged = [], []
    for raw in (text or "").splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = CRITERION_LINE_RE.match(line)
        if m:
            crit.append({"id": m.group("cid"), "level": m.group("level"),
                         "text": m.group("text").strip()})
        elif BULLET_RE.match(line):
            untagged.append(line.strip())
    return crit, untagged

# ⚠️ `blocked` is NOT a state. It is a flag, because an item can be blocked while
# proposed, ready or doing, and collapsing it into the state enum is what made the old
# queues unable to say "ready, but waiting on an answer". Same for `needs`.
NEEDS = ("offline", "deploy", "game-up", "bridge", "harvest", "owner")
# The providers a ticket may be ordered to (the `provider` verb, `file --provider`); "none" on the verb lifts an order.
# start_check.PROVIDERS reads this tuple.
PROVIDERS = ("claude", "codex", "gemini")

# 🔑 `needs` is the coupling between the game and the queue, and it is a DIFFERENT
# axis from `blocked`. blocked means something is WRONG. needs means the WINDOW IS
# CLOSED. The old queues wrote both into one prose field, so the board could read
# neither, and "waiting for the game to come up" was indistinguishable from "broken".
# 🔴 FIVE STATES, NOT FOUR. `GOING_DOWN` was missing until 2026-08-20, which meant the
# OWNER COULD NOT ANNOUNCE A STATE HIS OWN DOCTRINE REQUIRES — `rimflow game GOING_DOWN`
# was refused outright, against `infrastructure/GAME_STATE_WORKFLOW.md`, which is a
# permanent doctrine file every seat is bound by.
#
# ⚠️ It is not a synonym for DOWN and collapsing them loses the only thing it says: the
# game is STILL UP and the window is closing. CHECK drops postponable offline work and
# runs live items only. In DOWN the game is gone and everyone is offline.
GAME_STATES = ("DOWN", "DEPLOYING", "LOADING", "UP", "GOING_DOWN")

# ---------------------------------------------------------------------------
# CAPABILITY REGISTRY — PROJECT_MATURITY_DASHBOARD_1 (ruled 2026-09-07)
#
# Two independent ladders per system. Kept GENERIC on purpose — the owner may
# reuse this schema outside RimWorld — so nothing here names a mod, a def type
# or anything else specific to this project.
#
# 🔴 EVIDENCE IS LIGHTEST-POSSIBLE, PER THE RULING. `planned`/`designed`/
# `implemented` are self-declared: zero friction, no evidence required.
# `runnable` falls out of a load already being paid for (harvest_log.py), never
# a load spent to prove it. `validated` is likewise self/evidence-declared —
# it means the system's own validation gameplay scripts have been run and
# passed, not that a human sat down with it. `played` is the one expensive
# rung — a human has actually sat down and played with it to their
# satisfaction — and is gated below to the OWNER, exactly the way `game UP`
# is already gated — this is the ledger's existing per-verb permission
# mechanism, not a new hook. (Split from a single `checked-out` rung into
# `validated` + `played`, 2026-09-08 — the owner's ruling: self/evidence-
# declared validation is not the same claim as a human having played it.)
FUNCTION_RUNGS = ("planned", "designed", "implemented", "runnable", "validated", "played")
CONTENT_RUNGS = ("none", "placeholder", "authored", "final")

# The item-ID grammar, and the ONLY place it is written down. It admits the
# SUBJECT_INTENT_TWIST form, the legacy THREE_WORDS_# form and the legacy B58 / D5 form,
# which is why legacy items still close under their own number. The stricter grammar for
# NEW ids is `mint_problems` below; this one only has to admit every id ever written.
# 🔑 It is also the `Closes:` trailer grammar: `importer.py` walks those trailers out of
# git, and a name this regex rejects is a trailer nothing will ever match.
# ⛔ Do not restate this in a doctrine file. POLICY.md and CLAUDE.md both once named
# `derive_matrix.py` as the authority here; its CLI is superseded for the generated
# queues, and prose kept saying otherwise for days after the code moved.
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
# A run is the ONE exception to "no opaque IDs", and it is never seen alone.
RUN_RE = re.compile(r"^(?P<item>[A-Za-z][A-Za-z0-9._-]*)/run-(?P<n>\d+)@(?P<config>[\w.-]+)$")


class LedgerError(Exception):
    """Base for every refusal. These are REFUSALS, not crashes: each one names a rule."""


class EventTooLargeError(LedgerError):
    pass


class SchemaError(LedgerError):
    pass


class UnknownFieldError(SchemaError):
    """A KNOWN verb carrying a field this reader does not know. Refused on the writing
    path like any SchemaError; tolerated by non-strict `replay` (see there)."""


class PermissionError_(LedgerError):
    pass


class TransitionError(LedgerError):
    pass


# ---------------------------------------------------------------------------
# THE VOCABULARY — 18 verbs, deliberately small.
#
# ⚠️ The plan says "16 verbs" and lists 18. Its table pairs `claim · start`,
# `block · unblock` and `drop · supersede` on shared rows, and the count was taken off
# the rows. Corrected here rather than by cutting two verbs to match a number: all
# eighteen are read by the board, the priority engine or the causal graph.
#
# ⛔ Adding a verb is a design change, not a convenience. Every verb here is one the
# board, the priority engine or the causal graph actually reads; a verb nothing reads
# is a note, and `note` already exists for that.
#
# `who`: which seat may emit it.
#   "any"   — any seat
#   "owner" — the seat that OWNS the item (not the human owner; see OWNER below)
#   a tuple — exactly those seats. "OWNER" in a tuple means the human.
# ---------------------------------------------------------------------------
PREFLIGHT_FIELDS = ("preflight_run", "preflight_ms", "preflight")

VERBS = {
    # `preflight_run` / `preflight_ms` / `preflight` (RIMMANDRAKE_BACKTEST_PREFLIGHT_OVER_REAL_PAST_TICKETS): the door's
    # shadow preflight, its run id (= the line in ~/.local/state/rimmandrake/preflight/runs.jsonl), time and verdict.
    # Informational: nothing replays them. An older reader strips them (_tolerate_unknown_fields).
    "file":      {"who": "any",   "req": ("for", "title", "kind"),
                  "opt": ("row", "target", "needs", "spec", "from", "name_note", "effect", "effectSeen", "not_now",
                          "independent", "set", "provider", "test_scope", "mark", "wakes")
                  + PREFLIGHT_FIELDS},   # mark: a direct line's mine|open (boundary 2026-12-05-direct-line)   # not_now: filing_gate.at_door, {"class", "evidence"} or {"program"} (2026-11-24)
    # test_scope: the fault of an acceptance test that names a whole suite or no test (tests_name_their_part.ticket_fault;
    # design/specs/2026-12-04-tests-name-their-part/boundary.md): the mark that the item packet shows to the work run.
    # independent: why a filing that the order signals suspect needs no order; set: the id of the set that
    # `rimflow file-set` filed it in (order_signals.py, design/specs/2026-11-30-file-carries-its-order)
    # `despite_park`: the why of a claim or start of a parked ticket that the Conductor or the owner passed
    # (start_check.py; design/specs/2026-11-30-one-start-check/boundary.md)
    "claim":     {"who": "owner", "req": (), "opt": PREFLIGHT_FIELDS + ("despite_park",)},
    "start":     {"who": "owner", "req": (), "opt": PREFLIGHT_FIELDS + ("despite_park",)},
    # `until` (RIM-1, 2026-10-25): the level of `on` that SATISFIES this block,
    # built|validated|done; absent means done. Satisfaction is only ever ANNOUNCED
    # (priority.block_frontier), never applied: the block stays until a seat lifts it.
    # ⚠️ The CLI writes `until` only when it is not `done`, so a default block stays
    # byte-identical for old readers; a reader from step 2 on strips it (stricter, safe).
    "block":     {"who": "owner", "req": ("reason",), "opt": ("on", "until", "kind", "lift_at", "also_on")},
    "unblock":   {"who": "owner", "req": (), "opt": ("reason",)},
    # A dated wait (RO2): the item is on a slow external until `until`, so it is neither offered nor counted as focus
    # while that date is ahead (priority.wait_running). It ends by itself; the cap on waits is priority/cli's, at write.
    "wait":      {"who": "owner", "req": ("until", "reason"), "opt": ()},
    "unwait":    {"who": "owner", "req": (), "opt": ("reason",)},
    # `level` / `criterion` (step 2): a pass naming an OUTSTANDING criterion of a built
    # item drops it, built -> validated, and the last one -> done. ⚠️ A reader older than
    # step 2 refuses these two fields and collects the WHOLE run into `world.errors`
    # readers from step 2 on strip unknown
    # fields instead (`replay`, UnknownFieldError).
    "verify":    {"who": "owner", "req": ("result", "config"),
                  "opt": ("evidence", "sha", "level", "criterion", "afterClose", "outcome")},
    # 🔑 `implemented` (rimflow redesign step 2): the implementation is published at `sha`
    # (the CLI refuses a sha that is not an ancestor of `ref`, origin/main) and every L0
    # criterion passes. `criteria` is the level-tagged manifest, [{"id","level","text"}];
    # the non-L0 ones are what is still OWED, and `needs` is derived from the cheapest of
    # them IN THIS SAME EVENT (review §2: never two separately forgettable writes).
    # Enters `built`, or `done` when nothing is owed. Any seat, like `close`.
    # ⚠️ A reader older than step 2 refuses the unknown verb into `world.errors`: the item
    # keeps its previous state and needs there.
    "implemented": {"who": "any", "req": ("sha",), "opt": ("ref", "criteria", "needs", "live")},
    "finding":   {"who": "any",   "req": ("from", "type", "severity", "name"), "opt": ()},
    # ⚠️ `spawn` carries no `id`. Its cause is `from` — a finding name, a run name, or
    # an item id — and its product is `name`. Requiring an `id` too forced the caller to
    # nominate some existing HOST item, which is not what §4 describes
    # (`spawn --from BLACKSTAR_SPAWNS_VESSELLESS_1 --for BUILD --name …`) and made the
    # documented command impossible. Found 2026-08-20 by the renderer, which tried it.
    "spawn":     {"who": "any",   "req": ("from", "for", "name"),
                  "opt": ("kind", "needs", "this_deployment", "spec", "title", "name_note", "not_now", "test_scope",
                          "provider")},   # name_note: cli._mint_or_die; not_now: filing_gate; test_scope/provider: as on file
    # ⚠️ `reason` moved from `req` to `opt` on these three — owner's ruling, 2026-08-22.
    # Nothing reads them: no renderer, no `priority.rank()` branch, no `derive_matrix`
    # case. They were a required justification that only a human ever reads, which is
    # what `note` is for — and a required field with nothing to put in it is answered
    # with filler, which is worse than silence because it looks like a reason.
    # 🔑 `drop`, `block` and `admin` KEEP theirs: there the reason is the ONLY record of
    # the decision, and the Tribal Furniture reversal was lost precisely because it lived
    # in a drop reason nobody propagated. Those are load-bearing; these three are not.
    "retarget":  {"who": ("BENCH", "DECIDE", "owner"), "req": ("to",), "opt": ("from", "reason")},
    # 🔴 `needs` had NO setter until 2026-08-21, and that broke the axis POLICY.md added
    # precisely so "waiting for the game" stops looking like "ready". Only `file` and
    # `spawn` accepted it, so every migrated item rendered at the filing default: 38 of
    # CHECK's 38 read `offline` while several of them wanted 100 in-game days or a
    # 21,872-tile bridge import, and his WAITING ON A WINDOW section was empty.
    # ⚠️ It is `("DECIDE", "owner")` like `retarget`, not owner-only: a mis-stamped
    # `needs` is exactly the kind of thing a seat notices about ANOTHER seat's item, and
    # the item's owner may be the one seat that cannot see the problem.
    "needs":     {"who": ("BENCH", "DECIDE", "owner"), "req": ("to",), "opt": ("reason",)},
    # `provider` (RIMMANDRAKE_BIND_PROVIDER_ORDER_ON_EVERY_STARTER_BOTH_MACHINES): the order "this runs on Codex" (codex,
    # gemini, claude; none lifts it), also an option of `file`. start_check parks the ticket for every starter that is
    # not that provider (design/specs/2026-11-30-one-start-check/boundary.md). Any seat: the Conductor orders another
    # seat's ticket. A reader older than this entry refuses the verb into `world.errors` and the item keeps no order.
    "provider":  {"who": "any", "req": ("to",), "opt": ("reason",)},
    "reassign":  {"who": ("BENCH", "DECIDE") + CODEX_SEATS, "req": ("to",), "opt": ("reason",)},
    # A seat un-sticks its OWN abandoned `doing` item back to `ready`. `next` offers
    # only `ready` and `doing` is invisible by design, but `reassign` — the other
    # doing->ready path — is BENCH/DECIDE-only, so before this a seat could not
    # re-offer its own abandoned work and its queue starved (39 FOUNDRY items stuck,
    # FOUNDRY_QUEUE_NOT_OFFERING_READY_1). `who` is the "owner" sentinel: the item's
    # owning seat (and the human OWNER) may reclaim; nobody reclaims another seat's.
    "reclaim":   {"who": "owner", "req": (), "opt": ("reason",)},
    # 🔴 ANY SEAT MAY END AN ITEM — owner's ruling, 2026-09-19. Verbatim: *"when any
    # queue item is found to have been completed, totally invalidated or superceded, or
    # otherwise rendered into something no longer worthy of being considered for
    # activity, ANY SEAT may denote this in its log, record which seat ruled this, and
    # CLOSE it completely. Too many tickets are being left open, and this is one way to
    # prevent that."* The seat that can SEE an item is dead is routinely not the seat
    # that owns it, and an observation routed to the owning seat was simply never made.
    # 🔑 The event's own `seat` field IS the record of who ruled — no new mechanism.
    # `reason` on `close` carries WHY, and is what a cross-seat close writes instead of
    # a shrug. ⛔ The BAR is unchanged: done means proven, dead means probed. This
    # removes the seat boundary, never the evidence requirement.
    "close":     {"who": "any",   "req": ("sha",), "opt": ("reason", "live", "noCode", "uncheckedLifted", "form_notes", "remainder", "noRemainder",
                                                   "ringClass")},
    # `live` on close and implemented is the promise (LIVE_PROOF_ENFORCE_DONE_MEANS_RUNNING, live_line.py). The verb
    # `live` is the no-AI sweep's reading of it, RUNNER only: `broken` takes a done item back to ready, ONE OF THE TWO PATHS
    # OUT OF `done` (the other is a `fail` verify on the closed work, `_earned_run`), because the record of the close stands in the log and the same id must count the repeat; `kept`
    # returns it. A reader older than this entry refuses the verb into `world.errors` and leaves the item as it was.
    "live":      {"who": ("RUNNER",), "req": ("result",), "opt": ("detail", "sharedWith", "by")},
    # `guard`: the class guard test a fix that died owes, shown failing on the instance by the cli (repeat_guard.py). State does
    # not move. A reader older than this entry refuses the verb into `world.errors` and leaves the item as it was.
    "guard":     {"who": "any",   "req": ("test", "testHash", "redExit"), "opt": ("redTail", "instance")},
    # `release_dependents` (RIMFLOW_FIX_BLOCKS_LIFT_ON_CLOSE): the dropper releases every block waiting on this item (cli
    # refuses a drop with dependents without it or `--successor`). A reader older than this field strips it: `confirm`.
    "drop":      {"who": "any",   "req": ("reason",), "opt": ("release_dependents",)},
    "supersede": {"who": "any",   "req": ("by",), "opt": ("reason",)},
    "note":      {"who": "any",   "req": ("text",), "opt": ()},
    # 🔑 `effect` (RIMMANDRAKE_BUILD_LIST_OUTCOME_CHECKS_SEVEN_DONE_NEVER_CLOSED; list_effect.py): the item's outcome
    # check, a string a program runs (`check`), with the attach reading that shows it can fail (`seen`); `cleared`
    # removes it. `file --effect` writes the same two as `effect`/`effectSeen`. State does not move: only the
    # list_effect tick's `close` does. A reader older than this entry refuses the verb into `world.errors`.
    "effect":    {"who": "any",   "req": (), "opt": ("check", "seen", "cleared")},
    # 🔑 `shape` (RIMMANDRAKE_BUILD_SHAPE_STAGE_CHECK_TESTS_THE_NEED_NOT_PAPER; list_shape.py): the Shape stage's facts.
    # `enter` names the item for a Shape run; `leave` takes that naming off. `parts` is the split, each part a check with its `fooled_by` line or a
    # route {who, ask, resumes}; `size` small|large; `check`/`seen` the item's one outcome check derived from the parts
    # (absent when every part is routed, which clears the item's check). One event, never two separately forgettable
    # writes. State does not move. A reader older than this entry refuses the verb into `world.errors`.
    "shape":     {"who": "any",   "req": (), "opt": ("enter", "leave", "parts", "size", "check", "seen")},
    # `home` (RIMMANDRAKE_GROUP_OLD_TICKETS_BY_HOME_AND_KEEP_THE_LIST_FOR_GOOD; list_home.py): where a list ticket belongs
    # (mod:<folder>, pipeline:<part>, game:<need>, machine:<name>, unplaced), its group and its flag. The last one stands.
    # State does not move and nothing launches. A reader older than this entry refuses the verb into `world.errors`.
    "home":      {"who": "any",   "req": ("home", "group", "flag"), "opt": ("reason",)},
    # 🔑 `raise` (2026-10-26, STEVE_STEWARD_BUILD_NO_LLM_OWNER, design §6.4 T+30): puts an
    # OPEN item at the top of its seat's `next`, ahead of rows and `this_deployment`.
    # Unlike `this_deployment` nothing clears it but the item ending, so an escalation
    # cannot fall off the queue because the game went DOWN. Any seat, like `note`.
    # ⚠️ A reader older than this entry refuses the unknown verb into `world.errors`.
    "raise":     {"who": "any",   "req": (), "opt": ("reason",)},
    # 🔑 `walk` (2026-11-05, OWNER_WALK_MEASURE_STAGED_AND_DONE; work_allocation_framework_2026-10-26.md §3.6 W1-W4):
    # the owner's live walk on an item. `phase` staged|done. `staged`: an agent has the scene and save ready and
    # pre-reviewed (`save` names it); any seat. `done`: HE walked it; OWNER only (an agent relays it with --owner-said,
    # --by-card or --per-ruling), `found` = how many findings the automated lanes had missed (an int >= 0), `findings`
    # the ids they were filed as. State does not move; walk_metrics.py reads W1-W4 off `item.walks`. A walk may land on
    # a closed item: he often walks what is already done. ⚠️ A reader older than this entry refuses the unknown verb
    # into `world.errors` and applies nothing.
    "walk":      {"who": "any",   "req": ("phase",), "opt": ("save", "found", "findings", "detail")},
    # 🔑 `reconcile` (rimflow redesign step 1, 2026-10-07): a seat's JUDGEMENT of commits
    # that name an item — `complete` (the item's scope is built), `partial` (some of it;
    # `remaining` says what is left) or `unrelated` (the commits only mention it).
    # `sha` is the judged commits, space-separated. It CHANGES NO STATE: it never closes,
    # starts or claims anything; `next` reads it so the same commits are not re-offered
    # (cli.cmd_next, reconcile.py). Any seat, like `note` and `close`: the seat that read
    # the commits is the one that can say what they are. ⚠️ A reader older than this
    # entry refuses the unknown verb and collects it into `world.errors` — counted,
    # never fatal, and no state or rank depends on it — so old clones stay correct.
    "reconcile": {"who": "any",   "req": ("verdict", "sha"), "opt": ("remaining",)},
    # 🔑 `lease` (rimflow redesign step 3, 2026-10-07): an expiring reservation of ONE
    # action on an item, held by an opaque `token`. `action` take|renew|release;
    # `expires` (take/renew) is the absolute UTC stamp it lapses at. `next` takes one on
    # the item it offers and `claim` takes one and starts the item, both under
    # `lease.dispatch_lock`. Rules in `_apply_lease`: only the holder renews/releases,
    # renewal needs a live lease, liveness is `expires` vs the clock and nothing else.
    # Owner-seat verb, like `claim`. ⚠️ A reader older than this entry refuses the
    # unknown verb into `world.errors` and applies nothing (selftest_lease.py measures
    # it); the `claim`+`start` pair the new `claim` writes is what an old clone sees.
    # ⛔ Protects ONE clone's agents only — see lease.py's docstring.
    "lease":     {"who": "owner", "req": ("action", "token"), "opt": ("expires",)},
    # ⚠️ `note` is the HANDOFF and POLICY.md's 90% ritual instructs it by name:
    # `rimflow seat idle --reason context-exhausted --note "<where I stopped>"`.
    # It was missing from this table, so the documented command errored out — a rule
    # nobody could follow. Found 2026-08-20 by the first seat that tried to follow it.
    "seat":      {"who": "self",  "req": ("state",), "opt": ("reason", "item", "note")},
    # Either live window may drive; one at a time is enforced by cmd_bridge's holder
    # guard (redesign #4, 2026-08-27 — CHECK's monopoly retired with the seat).
    # `purpose` is what `--for` lands in: one line saying what the holder is driving
    # it FOR, which `rimflow bridge who` and `game_lock.py query` print so the other window
    # can judge whether to wait or go offline. Optional — a take without one is still a take.
    # `host` (BRIDGE_LOCK_WIDEN_ONE_PER_HOST, 2026-10-25): which machine's game. Absent means Archmagi, so every
    # event written before the widening still reads as the Archmagi bridge it was.
    "bridge":    {"who": ("BENCH", "FOUNDRY", "CHECK", RETIRED_RUN_SEAT) + CODEX_SEATS, "req": ("state",), "opt": ("purpose", "host", "idleProbe")},
    # 🔑 `text` is what --note lands in, and it was MISSING here until
    # 2026-08-23: cmd_game has always set ev["text"], so every `rimflow game
    # --note` and every `./game up "note"` raised SchemaError instead. The flag
    # was advertised in --help and dead on arrival - it is GAME_STATE_HAS_NO_STAMPER_1's
    # second half, the prose game.json used to carry, and it had nowhere to go.
    # ⭐ `ranBy` records whose HANDS ran the command when the authority is the
    # owner's - an agent relaying his spoken words through `./game --said`. It was
    # added to cmd_game on 2026-08-25 and NOT added here, so every agent relay
    # broadcast to all four windows and then failed schema on the stamp: the seats
    # heard the new state and the ledger kept the old one, which is the exact
    # split-brain `./game` exists to prevent. Caught 2026-08-25 on a real `down`.
    "game":      {"who": ("OWNER",), "req": ("state",),
                  "opt": ("measured", "evidence", "text", "ranBy")},
    # `admin` (an OWNER-only audited correction) was removed 2026-08-27: defined
    # 2026-08-20, fired zero times ever. Git holds it if the need materialises.
    #
    # PROJECT_MATURITY_DASHBOARD_1: a system's maturity grid, two axes, one event
    # per update. `who` is "any" — self-declaration up through `validated` costs
    # nothing, per the ruling — and the one expensive rung (`played`) is
    # gated in `_who_refusal`, not here, the same way `game UP` gates on
    # `measured` rather than in this table. Itemless: a system is not a rimflow
    # item and carries no item id.
    "capability": {"who": "any", "req": ("system",),
                  "opt": ("function_rung", "content_rung", "evidence_ref", "date", "note",
                          "retired")},
}

# Events that do not name an item. Everything else must carry an `id`.
# Events that do not name an EXISTING item. `spawn` is here because it CREATES one —
# it is about its `from` (the cause) and its `name` (the product), never about a host.
# `capability` is here for the same reason: it describes a SYSTEM (a free-text name),
# never an existing rimflow item.
ITEMLESS = ("seat", "bridge", "game", "spawn", "capability")


# LEGACY: THREE_DESCRIPTIVE_WORDS_# — the naming rule 2026-08-20 → 2026-10-10. 2,714 of
# 2,846 items end in `_1`; the number never varied. Every such id stays valid forever
# and is never renamed, but no NEW item is minted in this form (see mint_problems).
# Older legacy IDs (B58, D55, C40) match neither form and are never renamed either.
NAMED_ID = re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)+_\d+$")

# NEW (2026-10-10): SUBJECT_INTENT_TWIST — design/RimMandrake/ticket_naming_2026-10-10.md.
# The FIRST word (at position >= 1) found in INTENT_WORDS is the hinge: everything before
# it is the SUBJECT (what the item is about, greppable), the hinge is the INTENT at filing
# time (never live state — the ledger shows that beside the id), everything after it is
# the TWIST (a true, readable comic aside about how it is going).
# ⚠️ Keep nouns that are common SUBJECTS in this project out of the bank (PATCH, MAP, SHIP,
# PLANT, REVIEW, TEST, PAINT, PORT, SPEC …): the first bank word wins, so a subject word in
# the bank splits the name in the wrong place. `rimflow namecheck <ID>` shows the parse.
INTENT_WORDS = frozenset("""
    AUDIT CENSUS MEASURE REMEASURE PROBE PROVE VERIFY VET JUDGE BENCHMARK BISECT
    DEBUG DIAGNOSE HUNT CHASE
    BUILD CODE WIRE REWIRE FILL POPULATE INSTALL DEPLOY FINISH POLISH WIDEN SHRINK
    FIX MEND REPAIR UNSTICK UNTANGLE UNBLOCK HARDEN ENFORCE SILENCE CORRECT
    RECONCILE SYNC UNIFY MERGE DEDUPE
    EXCISE CULL PRUNE DELETE RETIRE
    SALVAGE RESCUE RESTORE REVIVE ABSORB MIGRATE RENAME RESKIN REDRAW
    DRAIN TAME TUNE BALANCE
    DESIGN REDESIGN RETHINK SKETCH DECIDE ASK HARVEST DOCUMENT EXPLAIN MONITOR
    REBUILD RETRY
""".split())
# Words that make a twist vague or mean. Not exhaustive — the doc's rules are the bar;
# this only refuses the cheapest failures.
BANNED_NAME_WORDS = frozenset("""
    MISC STUFF THINGS ETC LOL WIP TODO TBD IDK WHATEVER MAYBE FOO
    STUPID DUMB IDIOT MORON LAZY INCOMPETENT PATHETIC
""".split())
# Owner 2026-11-05 (~/.claude/CLAUDE.md "EVERY ITEM IS NAMED"): a NEW name is PROJECT_VERB_INTENTION_TWIST.
# Slot 1 is a registry Id or Name (Lodestar sync/registry.md), slot 2 any verb (no bank), 4-9 words, <= 64 chars.
# Rules mirror ~/dev/Lodestar/bin/lib/ticketname.py. The OLD bank above (INTENT_WORDS) is retired for
# minting and survives only so parse_name/is_new_name still read the names filed under it.
NAME_MAX_LEN = 64
NAME_MIN_WORDS, NAME_MAX_WORDS = 4, 9
_NEW_SHAPE = re.compile(r"^[A-Z0-9]+(?:_[A-Z0-9]+)*$")
THROWAWAY_SLOTS = ("PROJNOW", "PROJTEMP")
_SLOT_CACHE = {}


def _read_pointer(path):
    """First non-comment line of a Lodestar data-root pointer file, expanded, or '' if absent."""
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    return os.path.abspath(os.path.expanduser(line))
    except OSError:
        pass
    return ""


def _data_root():
    """Lodestar's data root, in the order of Lodestar's own lib/paths.data_root(), so the two never read two registries:
    $LODESTAR_DATA_ROOT; else an explicit $LODESTAR_DATA_ROOT_POINTER file (unreadable: the code root); else, when
    $LODESTAR_ROOT is set, that root (a sandbox never reads the live pointer); else ~/.config/lodestar/data-root; else
    the code root (~/dev/Lodestar)."""
    code_root = os.environ.get("LODESTAR_ROOT") or os.path.expanduser("~/dev/Lodestar")
    env_root = (os.environ.get("LODESTAR_DATA_ROOT") or "").strip()
    if env_root:
        return os.path.abspath(os.path.expanduser(env_root))
    explicit = (os.environ.get("LODESTAR_DATA_ROOT_POINTER") or "").strip()
    if explicit:
        return _read_pointer(explicit) or code_root
    if os.environ.get("LODESTAR_ROOT"):
        return code_root
    return _read_pointer("~/.config/lodestar/data-root") or code_root


def registry_path():
    """Lodestar's registry, <data root>/sync/registry.md, named in every error. The registry left ~/dev/Lodestar for
    ~/dev/MandrakePrivateData/lodestar on 2026-12-25; only the data-root pointer says so."""
    return os.path.join(_data_root(), "sync", "registry.md")


def project_slots():
    """-> (slots frozenset, error or None). Slot-1 values: registry Id and Name squashed to A-Z0-9, upper,
    plus the throwaway slots. An unreadable registry is an ERROR the caller must show, never a silent pass."""
    path = registry_path()
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
    except OSError as e:
        return frozenset(THROWAWAY_SLOTS), ("cannot read %s (%s); set LODESTAR_DATA_ROOT or write the data root into "
                                           "~/.config/lodestar/data-root" % (path, e.strerror))
    if _SLOT_CACHE.get("key") != key:
        ids, cols = set(), None
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.startswith("|"):
                    continue
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if cols is None:
                    if "Id" in cells and "Name" in cells:
                        cols = (cells.index("Id"), cells.index("Name"))
                    continue
                if cols[0] < len(cells) and cells[cols[0]] and not set(cells[cols[0]]) <= set("-: "):
                    for col in cols:
                        if col < len(cells):
                            ids.add(re.sub(r"[^A-Z0-9]", "", cells[col].upper()))
        _SLOT_CACHE["key"], _SLOT_CACHE["slots"] = key, frozenset(ids - {""})
    return _SLOT_CACHE["slots"] | frozenset(THROWAWAY_SLOTS), (
        None if _SLOT_CACHE["slots"] else "no Id column rows found in %s" % path)


def parse_name(iid):
    """-> (subject_words, intent, twist_words), or None.

    New form (slot 1 a registry Id or Name): ([PROJECT], VERB, rest). Old form: the first INTENT_WORDS word at
    position >= 1 with at least one word after it is the hinge."""
    words = str(iid or "").split("_")
    if len(words) >= NAME_MIN_WORDS and words[0] in project_slots()[0] and words[0] not in THROWAWAY_SLOTS:
        return words[:1], words[1], words[2:]
    for i in range(1, len(words) - 1):
        if words[i] in INTENT_WORDS:
            return words[:i], words[i], words[i + 1:]
    return None


def is_new_name(iid):
    """Shape + hinge only (the free-text detector). Use mint_problems to MINT."""
    s = str(iid or "")
    return bool(_NEW_SHAPE.match(s)) and not NAMED_ID.match(s) and parse_name(s) is not None


def is_named_id(iid):
    """Is this token a named item id in either form (legacy `_N`, or a hinge form)?"""
    return bool(NAMED_ID.match(str(iid or ""))) or is_new_name(iid)


PROJECT_SLOT = "RIMMANDRAKE"    # current project Name; the stable registry Id remains rimmaster


def with_project_slot(name):
    """A machine-minted name gets slot 1 if it lacks one: OPS_FIX_X -> RIMMANDRAKE_OPS_FIX_X. Idempotent."""
    return name if str(name).split("_")[0] in project_slots()[0] else PROJECT_SLOT + "_" + name


# Machine-generated id families whose FORMAT other code parses (first_touch.SUFFIX, owner_queue):
# the machines that mint them predate the owner's 2026-11-05 grammar and their regexes would all have to move with a rename.
# Closed list, each entry a whole shape; a human-chosen name never matches one. Move a family out by changing its minter
# and its parsers together, then delete its line here.
MACHINE_FAMILIES = (
    re.compile(r"^GAMEENV_FIX_[A-Z]+_[0-9A-F]{8}_ITEMS_WAIT$"),     # relentless_game.REPAIR_FMT
    re.compile(r"^[A-Z0-9]+_DESIGN_FIRST_TOUCH$"),                  # first_touch.SUFFIX
    re.compile(r"^(OPS|LIVE_RESTORE|STEVE_LANE_UNSTICK)_[A-Z0-9_]+$"),  # ops_watch / steward alarms
    re.compile(r"^AUDIT_HARDFLAG_FIX_[A-Z0-9]+$"),                  # the retired audit_hardflag_file (past names)
    re.compile(r"^HARNESS_REPAIR_CAUSE_[0-9A-F]{8}(_[0-9]+)?$"),    # testq retest.repair_base / repair_slot
)


def mint_problems(iid, known_ids, strict=None):
    """-> [reason, ...] why `iid` may not be minted as a NEW item; [] means it may.

    Mint-time only. Replay never calls this: every id already in the ledger, of every older form, stays
    valid forever. The verb in slot 2 is never checked against a list.

    `strict` defaults to True; a MACHINE minter (ops_watch alarms, steward: ~60 fixed alarm
    prefixes, minted by code, not written by an agent) declares itself with RIMFLOW_MACHINE_MINT=1 and gets the
    same relaxed mode; under a TEST ledger (RIMFLOW_LEDGER set, never the real one) it defaults to False,
    which skips only slot 1 and the 4-word floor so the ~40 selftests that file fixture ids like CODE_FIX_ALPHA keep
    working. Length, charset, trailing digits and banned words always apply."""
    if strict is None:
        strict = not (os.environ.get("RIMFLOW_LEDGER") or os.environ.get("RIMFLOW_MACHINE_MINT"))
    s = str(iid or "")
    if s not in known_ids and len(s) <= NAME_MAX_LEN and any(f.match(s) for f in MACHINE_FAMILIES):
        return []
    if s in known_ids:
        return ["%s already exists — give the new item its own name" % s]
    if not _NEW_SHAPE.match(s):
        return ["only UPPER_SNAKE ASCII: A-Z, 0-9 and single underscores"]
    probs = []
    words = s.split("_")
    if not (NAME_MIN_WORDS if strict else 3) <= len(words) <= NAME_MAX_WORDS:
        probs.append("%d words; a name has %d-%d words: PROJECT_VERB_INTENTION_TWIST"
                     % (len(words), NAME_MIN_WORDS, NAME_MAX_WORDS))
    if len(s) > NAME_MAX_LEN:
        probs.append("%d chars; too long, the cap is %d" % (len(s), NAME_MAX_LEN))
    if not re.search(r"[A-Z]", words[-1]):
        probs.append("last word is a bare number: numbered ids are the retired form")
    banned = sorted(set(words) & BANNED_NAME_WORDS)
    if banned:
        probs.append("vague or mean word(s) %s: a twist must be specific and kind" % ", ".join(banned))
    slots, err = project_slots()
    if not strict:
        pass
    elif err:
        probs.append("cannot check slot 1: " + err)
    elif words[0] not in slots:
        near = sorted(p for p in slots if p.startswith(words[0][:4]) and p not in THROWAWAY_SLOTS)
        probs.append("slot 1 %r is not a project: it must be a registry Id or Name%s (this project is RIMMANDRAKE), "
                     "or %s for something that belongs to no project"
                     % (words[0], " (did you mean %s?)" % ", ".join(near[:3]) if near else "",
                        " / ".join(THROWAWAY_SLOTS)))
    return probs


def refusing_name_problems(iid, known_ids):
    """-> [reason, ...] that `file` and `spawn` still REFUSE: an id that already exists, or one that is not
    UPPER_SNAKE ASCII. Both are identity, not grammar: the ledger cannot hold two items with one id, and other code
    splits ids on `_`. Every other mint_problems line is a NAME NOTE the door prints and records on the event, never a
    refusal (owner by card 2026-11-20, RIMMANDRAKE_ENACT_GPT_STREAMLINE_REVIEW_TRUST_NOT_SUSPICION: "Keep grammar, never
    refuse"; design/specs/2026-11-20-tick-names-never-refused/boundary.md)."""
    s = str(iid or "")
    if s in known_ids:
        return ["%s already exists — give the new item its own name" % s]
    if not _NEW_SHAPE.match(s):
        return ["only UPPER_SNAKE ASCII: A-Z, 0-9 and single underscores"]
    return []


def is_item_heading(token, body_lines):
    """Is `## <token> …` a filed ITEM, or a prose section that merely starts with a word?

    🔴 ONE DEFINITION, USED BY BOTH THE IMPORTER AND THE OVERWRITE GUARD. They disagreed
    on 2026-08-20 and it nearly cost the migration: the guard counted any heading whose
    first token was a legal ID, so `## A (DECIDE, 2026-08-14) to BUILD's B6 question`
    counted `A` as an item, and `## FYI …`, `## The …`, `## Four …`, `## Q …` likewise.
    The ledger held 144 items and the guard insisted the queues held 149, so it refused
    to let the overwrite proceed — correctly refusing, for a wrong reason.

    ⚠️ That is the dangerous shape of a bad guard: it does not fail open, it cries wolf.
    A guard that miscounts is one people learn to `--force` past, and forcing past this
    particular guard is how 853 lines of owner briefings would have died.

    The discriminator is that a real item carries a `state:` field at column 0, or is
    named in either named form (legacy `_N` or SUBJECT_INTENT_TWIST). Prose sections
    have neither.
    """
    if not ID_RE.match(token or ""):
        return False
    if is_named_id(token):
        return True
    return any(re.match(r"state\s*:", l) for l in body_lines)


def now():
    """UTC, second resolution, sortable. Seconds are enough: ordering inside the file
    is what matters and appends are serialised by the kernel, not by the clock."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(_clock()))


# ---------------------------------------------------------------------------
# WRITING
# ---------------------------------------------------------------------------
# 🔑 THE CHECKS ARE SEPARATE FUNCTIONS SO EACH CAN BE TESTED ON ITS OWN, and
# `validate` below is the ORDER they run in. The order is not incidental: the message
# a caller sees is the FIRST refusal its event trips, and several are pinned by name in
# the selftests. Add a check by adding a function AND a line in `validate`.
# `tsn` (2026-10-02): wall-clock nanoseconds stamped by `append()`. `ts` is to the second,
# and since the shards union-merge the reader may not use file position to order a
# same-second burst, so the order needs a CONTENT field that carries it. See
# `canonical_order`.
# `why` / `byCard` / `perRuling` (owner, by card 2026-10-11): one field per KIND of
# authority, so nothing lands in `ownerSaid` by mistake. `ownerSaid` = his words (light
# tidying allowed, meaning unchanged); `byCard` = a decision he took by question card;
# `perRuling` = a standing ruling cited by its item id or event (it stands until he
# changes it); `why` = the acting agent's own words.
# `role_unit` (V3_HEALTH_BUILD_DAILY_PULSE_DAY_ONE, spec v3_health_daily_check §8 step 1): the
# systemd unit of the headless role run that wrote the event, stamped by cli._write_one from
# RM_ROLE_UNIT. The v3 health trace counts a role's outputs by it; absent = not a role run.
# `ranBy` (OWNER_CLOCK_FIX_RELAYED_ORDERS_WEAR_HAT): whose hands wrote an event under seat OWNER (cli._stamp_owner_and_override).
# `hisHands` (OWNER_RELAY_FIX_OWN_TERMINAL_UNCOUNTED): True when he typed a relay-flagged OWNER command at his own
# terminal, so it still runs his clock (owner_interaction.is_his_act). An older reader strips it: not his act, as before.
# `session` (WRAPUP_CLAIMS_FIX_ROBOT_BLAMED_ON_WINDOW): the Claude Code session that wrote a `claim`/`start`, stamped by
# cli._stamp_session from CLAUDE_CODE_SESSION_ID (never in a Relentless process). The wrap-up's session census counts
# a window's claims by it, not by seat: the Conductor's windows and the Relentless supervisor share the BENCH key.
# `card` (RIMMANDRAKE_RECORD_CARD_OPTION_TEXT_LABEL_LOST_THE_ART): the whole answered card a `--by-card` relays (question,
# picked label AND description, his words, the other labels), stamped by cli from card_capture; `byCard` stays the summary.
# `form_notes` (RIMMANDRAKE_NEVER_REFUSE_THE_CONDUCTOR_SEVEN_REFUSALS_ONE_NIGHT): the faults of form a gate waived for the
# owner or the Conductor window (principal.form), one string each; the act went on and the note says what was missing.
UNIVERSAL_FIELDS = ("ts", "tsn", "seat", "event", "id", "caused_by", "override", "ownerSaid",
                    "why", "byCard", "perRuling", "role_unit", "ranBy", "hisHands", "session", "card", "form_notes")


_KNOWN_FIELDS = {verb: frozenset(spec["req"]) | frozenset(spec["opt"]) | frozenset(UNIVERSAL_FIELDS)
                 for verb, spec in VERBS.items()}
_SEAT_SET = frozenset(SEATS)
_BRIDGE_HOLDER_SET = frozenset(BRIDGE_HOLDERS)
_ITEMLESS_SET = frozenset(ITEMLESS)


def _check_verb(ev):
    """-> the verb's spec. Refuses a verb the vocabulary does not contain."""
    verb = ev.get("event")
    spec = VERBS.get(verb)
    if not spec:
        raise SchemaError("unknown verb %r. The vocabulary is %d verbs and adding one "
                          "is a design change: %s"
                          % (verb, len(VERBS), ", ".join(sorted(VERBS))))
    return spec


def _check_seat(ev):
    seat = ev.get("seat")
    if isinstance(seat, str) and ev.get("event") == "bridge" and seat in _BRIDGE_HOLDER_SET:
        return
    if not isinstance(seat, str) or seat not in _SEAT_SET:
        raise SchemaError("seat %r is not one of %s" % (seat, ", ".join(SEATS)))


def _check_stamp(ev):
    """Every event carries a `ts`, and a missing one must REFUSE rather than crash.

    🔴 WITHOUT THIS THE REFUSAL WAS A KeyError. `_apply` reads `ev["ts"]`
    unconditionally — `world.last_seen`, `item.created_at`, every `Run` — so one line
    missing the stamp raised KeyError, which is NOT a `LedgerError`, so
    `replay(strict=False)` could not collect it and EVERY tool that reads the ledger
    died on that one line. That is precisely the one-bad-line-breaks-everything
    failure non-strict replay exists to prevent, and an append-only file cannot have
    the bad line taken back out. `append()` and `check()` both stamp BEFORE
    validating, so nothing written through this module ever reaches this refusal; a
    line that does was written by something that bypassed the lock.
    """
    ts = ev.get("ts")
    if not ts or not isinstance(ts, str):
        raise SchemaError(
            "every event needs a `ts` string and this one has %r. `append()` and "
            "`check()` stamp it for you — a line without one was written by something "
            "that bypassed them, and the whole projection reads it." % (ts,))


def _check_item_reference(ev):
    """An itemless verb must NOT name an item; every other verb MUST name a legal one."""
    verb = ev["event"]
    if verb in _ITEMLESS_SET:
        if ev.get("id"):
            raise SchemaError(
                "`%s` is not about an existing item; drop the id.%s" % (
                    verb,
                    " Its cause is `from` and its product is `name`."
                    if verb == "spawn" else ""))
        return
    iid = ev.get("id")
    if not iid or not ID_RE.match(str(iid)):
        raise SchemaError(
            "`%s` needs an item id (got %r). New items are SUBJECT_INTENT_TWIST; "
            "Legacy IDs like B58 still resolve and are never renamed." % (verb, iid))


def _check_required(ev, spec):
    verb = ev["event"]
    for f in spec["req"]:
        if f == "sha" and verb == "close" and str(ev.get("noCode") or "").strip():
            continue        # a no-code close names no commit (RIMMANDRAKE_STAMP_NO_CODE_CLOSES_WITH_NO_UNRELATED_SHA)
        if ev.get(f) in (None, ""):
            raise SchemaError(
                "`%s` requires --%s. Every field this verb needs:\n"
                "    required  %s\n"
                "    optional  %s\n"
                "\u2705 python3 src/RimMandrake/rimflow/cli.py %s <ID> %s"
                % (verb, str(f).replace("_", "-"),
                   ", ".join("--" + x.replace("_", "-") for x in spec["req"]) or "(none)",
                   ", ".join("--" + x.replace("_", "-") for x in spec["opt"]) or "(none)",
                   verb,
                   " ".join("--%s <%s>" % (x.replace("_", "-"), x) for x in spec["req"])))


def _check_no_unknown_fields(ev, spec):
    # ⚠️ `override` is legal on EVERY verb because the OWNER may override every verb.
    # It holds the rule that was crossed, so the bypass is in the record rather than
    # being invisible — see `_may`. No seat passes it on a command line: `_emit`
    # stamps it from `OVERRIDE_NOTICES`, and `cmd_bridge` stamps it for the two
    # bridge crossings `_may` cannot see (an OWNER `give`, which is emitted under the
    # target window's seat, and a `--force`/stale take across a live holder).
    known = _KNOWN_FIELDS[ev["event"]]
    for f in ev:
        if f not in known:
            raise UnknownFieldError(
                "`%s` has no field %r. Prose belongs in items/<ID>.md, not in the "
                "ledger — a scalar that exists in two places drifts."
                % (ev["event"], f))


def _check_enums(ev):
    """The closed vocabularies.

    ⚠️ RUNS AFTER `_check_required`, and that is what makes the direct `ev[...]` reads
    below safe: every field named here is in its verb's `req`, so a missing one has
    already been refused with a message naming the flag. `spawn`'s name-shape check
    used to run BEFORE that, reading `ev["name"]` directly — so `spawn` with no
    `--name` raised KeyError rather than the refusal, and KeyError is not a
    LedgerError, so non-strict replay could not collect it either.
    """
    verb = ev["event"]
    if verb == "seat" and ev["state"] not in ("ready", "busy", "idle"):
        raise SchemaError("seat state must be ready|busy|idle")
    if verb == "bridge" and ev["state"] not in ("taken", "released"):
        raise SchemaError("bridge state must be taken|released")
    if verb == "game" and ev["state"] not in GAME_STATES:
        raise SchemaError("game state must be one of %s" % ", ".join(GAME_STATES))
    if verb in ("file", "spawn") and ev["for"] not in SEATS:
        raise SchemaError("%s --for must name a seat" % verb)
    if verb == "spawn" and not ID_RE.match(str(ev["name"])):
        raise SchemaError("spawn --name must be an item id, SUBJECT_INTENT_TWIST "
                          "(got %r)" % ev["name"])
    # Without this, `rimflow spawn --for FOUNRDY ...` or `rimflow reassign X
    # --to BULID` succeeded and wrote an item owned by a seat that does not
    # exist: priority.rank() filters on item.owner, so no seat is ever
    # offered it and `next` never mentions it — the item goes silently
    # unofferable until someone notices and reassigns it back by hand.
    if verb == "reassign" and ev["to"] not in SEATS:
        raise SchemaError("reassign --to must name a seat")
    if verb == "verify" and ev["result"] not in ("pass", "fail", "partial"):
        raise SchemaError("verify result must be pass|fail|partial")
    if verb == "verify":
        lv, cid = ev.get("level"), ev.get("criterion")
        if lv is not None and lv not in LEVELS:
            raise SchemaError("verify --level must be one of %s (got %r)"
                              % (", ".join(LEVELS), lv))
        if cid is not None and not CRITERION_ID_RE.match(str(cid)):
            raise SchemaError("verify --criterion must be a criterion id like A1 "
                              "(got %r)" % (cid,))
    if verb == "implemented":
        _check_implemented(ev)
    if verb == "reconcile":
        if ev["verdict"] not in RECONCILE_VERDICTS:
            raise SchemaError("reconcile --verdict must be %s (got %r)"
                              % ("|".join(RECONCILE_VERDICTS), ev["verdict"]))
        shas = str(ev["sha"]).split()
        bad = [x for x in shas if not SHA_RE.match(x)]
        if not shas or bad:
            raise SchemaError("reconcile --sha takes commit shas, 7-40 lowercase hex "
                              "(got %r)" % (bad or ev["sha"],))
        if ev["verdict"] == "partial" and not str(ev.get("remaining") or "").strip():
            raise SchemaError(
                "reconcile --verdict partial needs --remaining \"<what is left, one "
                "line>\" — `next` prints that line instead of the whole spec, so the "
                "next builder works the remainder rather than rebuilding the item.")
    if verb == "block" and ev.get("kind") is not None and ev["kind"] not in BLOCK_KINDS:
        raise SchemaError("block --kind must be %s (got %r)" % ("|".join(BLOCK_KINDS), ev["kind"]))
    if verb == "block" and (ev.get("kind") == "time") != bool(ev.get("lift_at")):
        raise SchemaError("block --kind time takes --lift-at <ISO time>, and --lift-at only goes with --kind time.")
    if verb == "block" and ev.get("also_on") is not None and not (
            isinstance(ev["also_on"], list) and ev.get("on") and all(isinstance(x, str) and x for x in ev["also_on"])):
        raise SchemaError("block also_on is a list of item ids after the first --on.")
    if verb == "block" and ev.get("until") is not None:
        if ev["until"] not in BLOCK_UNTIL:
            raise SchemaError("block --until must be %s (got %r)"
                              % ("|".join(BLOCK_UNTIL), ev["until"]))
        if not ev.get("on"):
            raise SchemaError("block --until names a level OF the --on item; give --on.")
    if verb == "lease":
        if ev["action"] not in LEASE_ACTIONS:
            raise SchemaError("lease action must be %s (got %r)"
                              % ("|".join(LEASE_ACTIONS), ev["action"]))
        if not LEASE_TOKEN_RE.match(str(ev["token"])):
            raise SchemaError("lease token must be 8-80 chars of [A-Za-z0-9._-] "
                              "(got %r)" % (ev["token"],))
        exp = ev.get("expires")
        if ev["action"] in ("take", "renew"):
            if not isinstance(exp, str) or not TS_RE.match(exp):
                raise SchemaError("lease %s needs `expires`, a UTC stamp like "
                                  "2026-10-07T01:20:00Z (got %r)" % (ev["action"], exp))
        elif exp is not None:
            raise SchemaError("lease release takes no `expires`")


def _check_implemented(ev):
    """The `implemented` manifest: a list of {id, level, text?}, ids unique, levels on
    the ladder, and `needs` equal to the cheapest OWED (non-L0) level's — derived in the
    same event, so a built item can never carry the stale `offline` it was filed with."""
    if not SHA_RE.match(str(ev["sha"])):
        raise SchemaError("implemented --sha takes one commit sha, 7-40 lowercase hex "
                          "(got %r)" % (ev["sha"],))
    crit = ev.get("criteria", [])
    if not isinstance(crit, list):
        raise SchemaError("implemented `criteria` must be a list (got %s)"
                          % type(crit).__name__)
    seen = set()
    for c in crit:
        if not isinstance(c, dict) or set(c) - {"id", "level", "text"}:
            raise SchemaError("each implemented criterion is {id, level, text} "
                              "(got %r)" % (c,))
        if not CRITERION_ID_RE.match(str(c.get("id") or "")):
            raise SchemaError("criterion id %r is not like A1" % (c.get("id"),))
        if c.get("level") not in LEVELS:
            raise SchemaError("criterion %s: level %r is not one of %s"
                              % (c.get("id"), c.get("level"), ", ".join(LEVELS)))
        if c["id"] in seen:
            raise SchemaError("criterion %s is listed twice" % c["id"])
        seen.add(c["id"])
    owed = needs_for_levels([c["level"] for c in crit if c["level"] != "L0"])
    if owed and ev.get("needs") != owed:
        raise SchemaError(
            "implemented: the cheapest owed level makes `needs` %r, and the event says "
            "%r. They are written in ONE event so they cannot disagree." % (owed, ev.get("needs")))


def _check_caused_by(ev):
    cb = ev.get("caused_by")
    if cb is not None and not (ID_RE.match(str(cb)) or RUN_RE.match(str(cb))):
        raise SchemaError(
            "caused_by must NAME the cause — an item id, a finding name, or a run like "
            "C40/run-3@full-578 — not a line number. Line numbers do not survive the "
            "monthly roll of events.jsonl. Got %r" % (cb,))


def _check_needs(ev):
    n = ev.get("needs")
    if n and n not in NEEDS:
        raise SchemaError("needs must be one of %s" % ", ".join(NEEDS))
    # The `needs` VERB carries its value in `to`, the same shape `retarget` uses. Without
    # this, `rimflow needs <ID> --to offlien` would append a typo that renders as a needs
    # nothing satisfies, and the item would simply stop being offered with no error.
    if ev.get("event") == "needs" and ev.get("to") not in NEEDS:
        raise SchemaError(
            "needs --to must be one of %s (got %r)" % (", ".join(NEEDS), ev.get("to")))


def _check_provider(ev):
    """A provider order names one of PROVIDERS (`provider --to none` lifts it): a typo would park the ticket for every
    starter, the ordered one included, with no error."""
    if ev.get("event") in ("file", "spawn") and ev.get("provider") is not None and ev["provider"] not in PROVIDERS:
        raise SchemaError("%s --provider must be one of %s (got %r)" % (ev["event"], ", ".join(PROVIDERS), ev["provider"]))
    if ev.get("event") == "provider" and ev.get("to") not in PROVIDERS + ("none",):
        raise SchemaError("provider --to must be one of %s (got %r)" % (", ".join(PROVIDERS + ("none",)), ev.get("to")))


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RECONCILE_VERDICTS = ("complete", "partial", "unrelated")
SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
# A sha cited in a note's free text: 7-40 hex with at least one digit, so an all-letter
# word ("defaced") is never read as a commit. Membership on the published ref is checked
# by `gitindex.Index.resolve`, which is what actually filters false positives.
CITED_SHA_RE = re.compile(r"(?<![0-9A-Za-z])(?=[0-9a-f]*\d)[0-9a-f]{7,40}(?![0-9A-Za-z])")

# Leases (step 3). `LEASE_MAX_S` caps how far ahead one take/renew may push `expires`,
# so a typo or a hand-written event cannot reserve an item for a week; the CLI default
# is lease.LEASE_TTL_S (45 min).
LEASE_ACTIONS = ("take", "renew", "release")
LEASE_TOKEN_RE = re.compile(r"^[A-Za-z0-9._-]{8,80}$")
LEASE_MAX_S = 4 * 3600
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def epoch(ts):
    """-> seconds since the epoch for a ledger stamp, or None if it is not one."""
    import calendar as _cal
    try:
        return _cal.timegm(time.strptime(str(ts), "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        return None


def iso_epoch(s):
    """-> seconds since the epoch of an ISO date or time (a date with no time is local midnight), or None."""
    try:
        return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def epoch_now():
    return int(_clock())


def _clock():
    """-> the epoch seconds that `now()` and `epoch_now()` read: the wall clock, or `RIMFLOW_TEST_NOW`.

    `RIMFLOW_TEST_NOW` (epoch seconds) is a fake clock for selftests that lay a lease's life out in time
    (selftest_lease.py): on the wall clock, a CLI start slower than the gap between two steps made a 6 s lease
    lapse at the ./publish door (RIMMANDRAKE_STEADY_LEASE_RENEW_TEST_WALL_CLOCK_SIX_SECONDS). It is honoured only
    with a test ledger (`RIMFLOW_LEDGER` outside this checkout's ledger); with the real ledger it raises, so a stray
    variable can never stamp or judge a real event at a false time."""
    raw = os.environ.get("RIMFLOW_TEST_NOW")
    if not raw:
        return time.time()
    led = os.environ.get("RIMFLOW_LEDGER")
    if not led or os.path.realpath(led).startswith(REAL_LEDGER + os.sep):
        raise RuntimeError("RIMFLOW_TEST_NOW is set, but the ledger in use is not a test ledger "
                           "(RIMFLOW_LEDGER=%r). Unset RIMFLOW_TEST_NOW, or bind a ledger of the test's own." % led)
    try:
        return float(raw)
    except ValueError:
        raise RuntimeError("RIMFLOW_TEST_NOW=%r is not epoch seconds." % raw)


def stamp(epoch_s, plus=0):
    """-> the ledger stamp for `epoch_s + plus` seconds."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(epoch_s) + int(plus)))


def raise_key(item):
    """-> the sort key that puts raised items first, IN RAISE ORDER (first-raise `ts`, then `tsn`),
    and every unraised item after them all (RAISE_ORDER_FIX_FILING_DATE_OUTRANKS_PLAN, 2026-10-29:
    sorting raised items by created_at lost the raiser's order)."""
    if item.raised is None:
        return (1, "", 0)
    return (0, item.raised, item.raised_tsn)


def lease_status(item, now_epoch):
    """-> None (never leased since the last revoke), "live", "lapsed" (expired, never
    released) or "released". Judged from the lease's own `expires` stamp and nothing
    else — review §"Claims should be leases": not notes, not claims, not item activity."""
    ls = getattr(item, "lease", None)
    if not ls:
        return None
    if ls.get("released"):
        return "released"
    exp = epoch(ls.get("expires"))
    if exp is not None and now_epoch is not None and exp > now_epoch:
        return "live"
    return "lapsed"


def _check_capability(ev):
    """`capability` — a system's maturity update. Not in `_check_enums` because it
    needs two related fields checked together (at least one axis given, each rung
    legal for its own ladder), which that function's one-line-per-verb shape does
    not fit.
    """
    if ev.get("event") != "capability":
        return
    if not str(ev.get("system") or "").strip():
        raise SchemaError("`capability` needs --system naming the system/capability.")
    fr, cr = ev.get("function_rung"), ev.get("content_rung")
    if ev.get("retired"):
        # a retire names the system and nothing else — it is a removal, not an update
        if fr or cr:
            raise SchemaError("`capability retire` takes no rungs — it removes the row.")
        return
    if not fr and not cr:
        raise SchemaError(
            "`capability` needs at least one of --function-rung or --content-rung — "
            "setting neither records nothing.")
    if fr and fr not in FUNCTION_RUNGS:
        raise SchemaError("--function-rung must be one of %s (got %r)"
                          % (", ".join(FUNCTION_RUNGS), fr))
    if cr and cr not in CONTENT_RUNGS:
        raise SchemaError("--content-rung must be one of %s (got %r)"
                          % (", ".join(CONTENT_RUNGS), cr))
    d = ev.get("date")
    if d and not DATE_RE.match(str(d)):
        raise SchemaError("--date must be YYYY-MM-DD (got %r)" % (d,))


def validate(ev):
    """Refuse a malformed event BEFORE it reaches the file.

    🔑 There is no repair path for a bad line: the ledger is append-only, so a wrong
    event can only be corrected by a later `admin` event, never removed. Validation
    is therefore the last point at which a mistake is cheap.

    ⛔ EVERY REFUSAL RAISED FROM HERE IS A `LedgerError`, and nothing below may raise a
    KeyError, an AttributeError or a TypeError on a hand-written line. `replay()`
    catches only `LedgerError`; anything else takes down every tool that reads the
    ledger instead of being collected into `world.errors`.
    """
    spec = _check_verb(ev)
    _check_seat(ev)
    _check_stamp(ev)
    _check_item_reference(ev)
    _check_required(ev, spec)
    _check_no_unknown_fields(ev, spec)
    _check_enums(ev)
    _check_caused_by(ev)
    _check_needs(ev)
    _check_provider(ev)
    _check_capability(ev)
    return ev


# ── one bridge per HOST (BRIDGE_LOCK_WIDEN_ONE_PER_HOST, 2026-10-25) ───────────────────────────
# Two machines each run a game: Archmagi (interactive) and SteveDesktop (the batch test centre). A take names its
# host; absent means Archmagi, the only game there was before. Keys are lower-case machine names. A second game on one
# machine is a key of its own, machine.instance ('stevedesktop.b'; game_instance.py): same lock rules, separate lock.
DEFAULT_BRIDGE_HOST = "archmagi"
BRIDGE_HOSTS = ("archmagi", "stevedesktop")


def bridge_host_key(host):
    """Normalise a host name to its key ('SteveDesktop' -> 'stevedesktop'); None/'' -> the default host.
    An unknown name raises, so a typo can never open a third, imaginary lock."""
    k = (host or DEFAULT_BRIDGE_HOST).strip().lower()
    try:                                # a game's name (ArchSmall, steve2, any case) is its key (game_names.py)
        from . import game_names
    except ImportError:
        import game_names
    k = game_names.name_key(k) or k     # not a name: the old key, read by the one rule below
    machine, dot, inst = k.partition(".")
    machine = game_names.machine_key(machine) or machine        # Guardian is the machine whose key is stevedesktop
    if machine not in BRIDGE_HOSTS or (dot and not re.fullmatch("[a-z]", inst)):
        raise SchemaError("unknown bridge host %r (games: ArchBig, ArchSmall, Steve1, Steve2; the old keys %s, each "
                          "optionally .<instance letter>, still work)" % (host, ", ".join(BRIDGE_HOSTS)))
    return machine if inst == "a" else machine + dot + inst        # .a is today's game, so the same lock as no suffix


def split_bridge_host(hk):
    """'stevedesktop.b' -> ('stevedesktop', 'b'); 'stevedesktop' -> ('stevedesktop', None)."""
    machine, _dot, inst = bridge_host_key(hk).partition(".")
    return machine, inst or None


def ambient_bridge_host():
    """The bridge key RM_GAME_INSTANCE names on this machine, or None with today's game: a process told which game it
    drives must not take Archmagi's bridge by leaving out --host. Never read during replay, which must not vary."""
    inst = (os.environ.get("RM_GAME_INSTANCE") or "").strip().lower()
    if not inst:
        return None
    return _instance_bridge_host(inst)


def written_game_bridge_host():
    """The bridge key of the game whose files this process writes: game_paths follows RM_GAME_INSTANCE, and unset is
    this machine's game a (Steve1 on SteveDesktop, whose `game_instance.py env` sets nothing). A gate over a write to a
    game's own files (modset_builder's list) reads this, never ambient_bridge_host: unset there means Archmagi's bridge,
    so a run holding Steve1 was refused "holder: nobody" and told to take ArchBig's bridge (2026-12-14)."""
    return _instance_bridge_host((os.environ.get("RM_GAME_INSTANCE") or "").strip().lower() or "a")


def _instance_bridge_host(inst):
    machine = (os.environ.get("RM_HOST") or socket.gethostname()).strip().lower()
    if inst == "a":
        # A NAMED game a is this machine's game a: on SteveDesktop that is Steve1, whose lock the test lane honours. Read
        # as Archmagi's, the take wrote the ledger only and the lane's filler took Steve1 from under a live visit driver
        # (2026-12-11, RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_VISIT_THREE). Unset still means the default bridge.
        return machine if machine in BRIDGE_HOSTS and machine != DEFAULT_BRIDGE_HOST else None
    return "%s.%s" % (machine, inst)

# How long a holder may be silent before another window may simply take the bridge.
# 🔑 The number exists to prevent MUTUAL LOCKOUT, which is the failure mode the owner
# named (2026-09-02): a window that crashed, was closed, or ran out of context holds
# the lock forever, and the other window sits idle waiting for a release that is never
# coming. Staleness is measured against the holder's LAST LEDGER EVENT of any kind, so
# a window that is working is never stolen from, and a window that is gone is never
# in the way.
def bridge_stale_seconds():
    """Read the shared away interval for a bridge decision."""
    if __package__:
        from . import owner_interaction
    else:
        import owner_interaction
    return owner_interaction.window_seconds()



# ── game a's holder, read from its driver lock (game_lock.py) ─────────────────────────────────────────────────────
# The cross-clone file BRIDGE_SHARED.json is retired (RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_RECORDS_DISAGREE): it was
# a second record of who drives game a, written beside the driver lock, and on 2026-11-21 it named a finished run's hold
# as live while the lock read free. Its readers now read the lock, the one record. Nothing writes a second copy.
def _game_lock():
    try:
        from . import game_lock
    except ImportError:
        import game_lock
    return game_lock


def _host_guard():
    try:
        from . import host_guard
    except ImportError:
        import host_guard
    return host_guard


def game_a_lock_path(g="a", machine=None):
    """-> this machine's lock of game g (default a of Archmagi; pass machine=<host> for any local game host),
    or None: a game of another machine (read there), or no lock path here (a test ledger without
    RIMFLOW_DRIVER_LOCK / RM_INSTANCES_ROOT, the Mac)."""
    want = machine or DEFAULT_BRIDGE_HOST
    local = _host_guard().local_machine()
    if local != want and not (local is None and want == DEFAULT_BRIDGE_HOST):
        return None
    return _game_lock().lock_path(g)


def game_a_lock_record(g="a", machine=None):
    """-> game g's holder (default a of Archmagi; pass machine=<host> for any local game host) from its driver lock:
    {holder, since, touched, purpose, clone, identity, role_unit, alive}, or None when nobody holds it, or when no lock
    is readable here (a test ledger without RIMFLOW_DRIVER_LOCK, the Mac). holder is the seat of a live holder, or OWNER
    (his lock holds live or not; game_lock.query). touched is now for a live holder, else its last heartbeat. Raises
    game_lock.Blind when the lock could not be looked at: never free."""
    gl = _game_lock()
    path = game_a_lock_path(g, machine=machine)
    if not path:
        return None
    r = gl.query(g, pipe=False, path=path)
    if r.get("state") == "UNKNOWN":
        raise gl.Blind(r.get("cause") or "could not look at %s's lock" % ("ArchBig" if g == "a" else "game " + g))
    seat = r.get("seat")
    if not seat or not (r.get("alive") or seat == "OWNER"):
        return None
    return {"holder": seat, "since": r.get("since"), "touched": now() if r.get("alive") else r.get("heartbeat"),
            "purpose": r.get("purpose"), "clone": r.get("clone"), "identity": r.get("holder"),
            "role_unit": r.get("role_unit"), "alive": bool(r.get("alive"))}


def touched_age_seconds(d):
    try:
        return max(0, int(time.time() - calendar.timegm(time.strptime(d["touched"], "%Y-%m-%dT%H:%M:%SZ"))))
    except (KeyError, TypeError, ValueError):
        return None


def append(ev, path=None):
    """Validate, then write ONE line under an exclusive lock. Returns the byte offset.

    🔴 IT RETURNS A BYTE OFFSET, NOT A LINE INDEX, AND `caused_by` IS A NAME.
    The plan specified `caused_by` as "the index of the event that caused this one".
    That cannot work here for two independent reasons, both found while building it:

    1. **Computing the index means counting the whole file on every append** — O(n²)
       over the ledger's life, and under 12 concurrent writers on 9p the re-read
       itself failed with ENODATA. The offset comes free from the lock we already hold.
    2. 🔑 **Line indices do not survive the monthly roll.** The design rolls
       `events.jsonl` into `events/2026-08.jsonl` past ~5 MB, at which point every
       index restarts at zero and every stored `caused_by` silently points at a
       different event. A causal graph that quietly relabels itself is worse than none.

    So `caused_by` carries a **name** — an item id, a finding name, or a run name like
    `C40/run-3@full-578`. Those are already unique, already what §4's commands pass
    (`--from C40/run-3@full-578`), and they survive any amount of rolling.

    The returned offset is a convenience for the CURRENT file only. Do not store it.

    🔑 WITH NO `path`, THE WRITE GOES TO THIS SEAT'S SHARD — `<ledger>/events/<SEAT>.
    jsonl` — not to `events.jsonl`. That is the whole point of the sharding (see
    `SHARD_DIR` above): two seats can never append to the same git-tracked file, so
    they can never conflict in one. Every safety property here is unchanged — same
    `flock`, same O_APPEND, same PIPE_BUF ceiling, same short-write refusal — because
    the lock moves to the shard. Git is checked only if the shard needs to be created.

    ⚠️ WITH AN EXPLICIT `path` IT WRITES EXACTLY THERE, unsharded, exactly as before.
    That is the contract `selftest_concurrency.py` and several `selftest_model.py`
    cases are written against, and the escape hatch for anything that genuinely wants
    one literal file.
    """
    # 🔑 STAMP FIRST, THEN VALIDATE. `validate` now REFUSES an event with no `ts`
    # (see `_check_stamp`: a stamp-less line made `_apply` raise KeyError, which
    # non-strict replay cannot collect), and callers legitimately hand this function
    # an unstamped dict. Validating before stamping would refuse every one of them.
    if os.path.realpath(path or os.path.join(shard_dir(), "x")).startswith(REAL_LEDGER + os.sep):
        try:
            from . import test_process as _tp
        except ImportError:
            import test_process as _tp
        _tp.refuse("append to this checkout's ledger", "bind a ledger of the test's own (a path, RIMFLOW_LEDGER, or model.EVENTS)")
    ev.setdefault("ts", now())
    # Sub-second order as CONTENT (reader invariant 3): a same-second burst from one
    # window — `game UP` then `game DOWN`, `file` then `claim` — must replay in the order
    # it was written, and after a union merge nothing but the event itself says what
    # that order was. Only breaks ties WITHIN one `ts`, so a caller-supplied `ts` that
    # disagrees with the clock cannot reorder anything across seconds.
    ev.setdefault("tsn", time.time_ns())
    validate(ev)
    # ⚠️ AFTER `validate`, never before: `_check_seat` is what guarantees `ev["seat"]`
    # is one of SEATS, and therefore that it is a safe, bounded filename. A seat
    # resolved before validation could carry a path separator.
    guard_shard = path is None
    path = path or shard_path(ev["seat"])
    ev = to_disk(dict(ev))      # validated as BENCH, written as CONDUCTOR (see WRITE_NAMES)
    line = json.dumps(ev, separators=(",", ":"), ensure_ascii=False) + "\n"
    blob = line.encode("utf-8")
    if len(blob) >= PIPE_BUF:
        ev, line, blob = _spill_prose(ev, line, blob)
    if len(blob) >= PIPE_BUF:
        raise EventTooLargeError(
            "event is %d bytes; O_APPEND is only atomic below %d, and a torn line "
            "corrupts the ledger irrecoverably. Move the prose into items/%s.md."
            % (len(blob), PIPE_BUF, ev.get("id", "<ID>")))
    directory = os.path.dirname(path) or "."
    if guard_shard and not os.path.isdir(directory):
        # Refuse before creating a missing ledger directory. The open under its lock checks again if needed.
        _refuse_missing_tracked_shard(path)
    os.makedirs(directory, exist_ok=True)
    dlock = _dir_lock(directory)
    try:
        off = _append_locked(path, blob, guard_shard=guard_shard)
    finally:
        if dlock is not None:
            os.close(dlock)
    _landing.wrote(path)        # the one record of what this process wrote: `rimflow ... --publish` lands exactly it
    return off


def _dir_lock(d):
    """A SHARED flock on the shard's directory, held for the whole append. relentless level_books takes it EXCLUSIVE
    while git replaces the shards, so no writer creates or appends a shard mid-checkout. -> the fd, or None where the
    filesystem has no directory flock (9p/drvfs): there the per-file lock below still serialises writers."""
    try:
        fd = os.open(d, os.O_RDONLY)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)
    except OSError:
        os.close(fd)
        return None
    return fd


SPILL_FIELDS = ("text", "reason", "detail", "why", "note", "noCode", "evidence", "redTail")
SPILL_KEEP = 300                # chars of a spilled field kept on the line, pointer included


def _spill_prose(ev, line, blob):
    """An event over the line bound keeps its prose WHOLE in a side file instead of being refused or cut: the largest
    free-text field (SPILL_FIELDS; never an owner quote, an id or a sha) becomes its head plus
    `[+N chars; whole text (M chars): <path>]` until the line fits (RIMMANDRAKE_STORE_TEXT_WHOLE_NO_CUTS, spec T9).
    Long criteria can also spill. Their preview and store-relative reference fit in the old cut's byte budget.
    -> (ev, line, blob), still too large when the rest of the event is."""
    try:
        from . import fulltext
    except ImportError:
        import fulltext  # noqa: E402
    ev = dict(ev)
    fields = [(ev, k, SPILL_KEEP) for k in SPILL_FIELDS]
    if ev.get("event") == "implemented" and ev.get("criteria"):
        ev["criteria"] = [dict(c) for c in ev["criteria"]]
        fields.extend((c, "text", CRITERION_TEXT_MAX) for c in ev["criteria"])
    spillable = [(row, key, limit) for row, key, limit in fields
                 if isinstance(row.get(key), str) and len(row[key]) > limit]
    for row, key, limit in sorted(spillable, key=lambda field: (field[0] is ev, -len(field[0][field[1]].encode("utf-8")))):
        text = row[key]
        if row is ev:
            row[key] = fulltext.fit(text, limit)
        else:
            ref = os.path.basename(fulltext.keep(text))
            row[key] = text[:limit // 2] + CRITERION_SPILL_PREFIX + ref + "]"
        line = json.dumps(ev, separators=(",", ":"), ensure_ascii=False) + "\n"
        blob = line.encode("utf-8")
        if len(blob) < PIPE_BUF:
            break
    return ev, line, blob


def _refuse_missing_tracked_shard(path):
    """Ask the Git worktree containing the shard, even when its whole ledger directory is absent."""
    path = os.path.abspath(path)
    parent = os.path.dirname(path)
    while not os.path.isdir(parent):
        parent = os.path.dirname(parent)
    git = ["git", "-C", parent]
    # Hang guard: a wedged Git or filesystem must not stall a writer (including under the shard directory lock).
    # Measured need: 0.01-0.03 s on ext4 (2026-11-25); git on drvfs takes about 2 s a call, so 60 s is far above both.
    timeout = 60
    try:
        tracked = subprocess.run([*git, "--literal-pathspecs", "ls-files", "--error-unmatch", "--",
                                  os.path.relpath(path, parent)], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, timeout=timeout)
    except FileNotFoundError:
        return
    except subprocess.TimeoutExpired as e:
        raise LedgerError("timed out checking Git for missing ledger shard %s" % path) from e
    if tracked.returncode != 0:
        return
    try:
        root = os.fsdecode(subprocess.check_output([*git, "rev-parse", "--show-toplevel"],
                                                 stderr=subprocess.DEVNULL, timeout=timeout).rstrip(b"\n"))
    except (OSError, subprocess.SubprocessError):
        root = parent
    raise LedgerError("The checkout at %s does not hold its ledger on disk (sparse cone or deleted file). "
                      "This write would cut tracked shard %s." % (root, path))


def _append_locked(path, blob, *, guard_shard=False):
    flags = os.O_WRONLY | os.O_APPEND
    for _ in range(5):
        try:
            fd = os.open(path, flags if guard_shard else flags | os.O_CREAT, 0o644)
        except FileNotFoundError:
            if not guard_shard:
                raise
            _refuse_missing_tracked_shard(path)
            fd = os.open(path, flags | os.O_CREAT, 0o644)
        # ⛔ DO NOT REMOVE THE LOCK "because O_APPEND is atomic". It is, on ext4 and
        # tmpfs. This repo is on 9p, where it is not, and without this lock five of
        # every six events are lost — measured, not theorised. See the module
        # docstring for the numbers and `selftest_concurrency.py` to re-run them.
        fcntl.flock(fd, fcntl.LOCK_EX)
        # The file we locked must still be the one at `path`: relentless level_books renames
        # an untracked shard away under this lock, and an event written to the moved inode
        # never reaches the ledger. Moved: reopen the path and lock again.
        try:
            here = os.stat(path)
        except FileNotFoundError:
            here = None
        st = os.fstat(fd)
        if here is not None and (here.st_dev, here.st_ino) == (st.st_dev, st.st_ino):
            break
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
    else:
        raise LedgerError("%s kept moving under its lock: event not written" % path)
    try:
        try:
            offset = os.lseek(fd, 0, os.SEEK_END)
            written = os.write(fd, blob)
            # A short write means a torn line, which is the one thing that cannot be
            # tolerated in an append-only file. Silence would be the worst response.
            if written != len(blob):
                raise LedgerError(
                    "short write: %d of %d bytes. The ledger may be torn at the tail "
                    "— inspect it before writing again." % (written, len(blob)))
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)
    return offset


def _read_lines(path):
    # Shared lock, so a reader cannot observe a write mid-flight — append()
    # takes LOCK_EX for the duration of its write, and this is the reader's
    # half of that same discipline. Advisory locks only bind other callers
    # that also take one, which every writer in this module does.
    fd = os.open(path, os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_SH)
        except OSError:
            pass  # DrvFs/9p may refuse advisory locks; best-effort.
        try:
            with os.fdopen(os.dup(fd), encoding="utf-8") as fh:
                return fh.readlines()
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
    finally:
        os.close(fd)


def read(path=None):
    """-> [event], the WHOLE ledger, chronologically ordered.

    With no `path` this merges the frozen `events.jsonl` and every per-seat shard (see
    `SHARD_DIR`). With an explicit `path` it reads exactly that one file and merges
    nothing — the old single-file contract, which the selftests and
    `repair_torn_ledger.py` are written against.

    🔴 SO EVERY PRODUCTION READER CALLS `read()` WITH NO ARGUMENT. `model.read(model.
    EVENTS)` now means "the history, without today" — it is not wrong, it is a
    narrower question, and asking it by accident hides every event written since the
    cutover. Every caller in this repo was converted on 2026-09-23; if you are adding
    one, pass nothing.

    🔑 THE READER INVARIANT (git plan §2.5, Phase 4, 2026-10-02)
    ==============================================================
    The shards are merged by git with `merge=union` (`.gitattributes`). Union does not
    dedupe, gives no order, and keeps BOTH lines when two sides add the same one — so
    file position means nothing once two clones of one seat have merged. Hence, and
    forever:
      1. every line is parsed (a bad one raises, see below);
      2. an event's identity is its CONTENT — identical events (same canonical JSON)
         collapse to one, wherever and however often they appear;
      3. the order is `canonical_order()` — `ts`, then `tsn` (nanoseconds, stamped by
         `append()` since 2026-10-02; absent = 0 on older events), then subject
         (`id`/`name`/`system`), then a fixed verb rank, then seat, then canonical JSON. FILE POSITION AND
         SOURCE FILE NEVER ENTER IT, so every clone folds the same ledger into the
         same `World` regardless of how its union merges happened to interleave.
    The verb rank (`VERB_RANK`) puts a same-second `file` before `claim` before
    `start` before `close`, which is the causal order one window writes them in; it
    was checked against the live ledger on 2026-10-02 to project identically to the
    old file-position order (`selftest_reader_invariant.py`).
    `ledger_lint.py` is the other half: it refuses a non-append edit, a torn line or a
    missing newline before any of them can reach origin.

    ⚠️ A malformed line is REPORTED, never skipped silently. Skipping one would make
    the ledger quietly lie, which is precisely the failure mode the ledger exists to
    end. A torn tail is recoverable by a human; a silently ignored one is not, because
    nobody learns it happened.
    """
    if path is None:
        return read_clone(None)
    return _read_one(path)


def read_clone(head):
    """-> the WHOLE ledger of the clone whose frozen head is `head` (None: this one), as `read()` orders it. Inside a
    tick scope (tick_scope.py) the files are parsed once while none changes, and every caller gets the same list: it
    must not change it."""
    files = ledger_files(head)
    import tick_scope as TS

    def make():
        if _LI.sharing():       # the machine's kept current state (ledger_index.current), when this program opted in
            return _LI.current(_LI.TreeSource(_events_path(head), M=_rm_sys.modules[__name__]), events=True, world=False).events
        events = []
        for f in files:
            events.extend(_read_one(f))
        return canonical_order(events)
    return TS.kept(("ledger",) + tuple(os.path.abspath(f) for f in files), files, make)


# A second `claim` on an item already held, landing within this many seconds of the
# holding claim, is a CONCURRENT claim (two windows raced); a later one is a seat
# re-claiming its own long-held work, which is routine (226 such in the ledger,
# measured 2026-10-02) and not reported.
CONTEST_WINDOW_S = 1800


def _seconds_between(a, b):
    import datetime as _dt
    try:
        f = lambda t: _dt.datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
        return abs((f(b) - f(a)).total_seconds())
    except (TypeError, ValueError):
        return float("inf")


# Same-second causal order of one window's writes. A verb not listed ranks with `note`.
VERB_RANK = {
    "file": 0, "spawn": 1, "finding": 1,
    "block": 2, "unblock": 2, "wait": 2, "unwait": 2, "needs": 2, "retarget": 2, "provider": 2,
    "reassign": 3, "reclaim": 3, "lease": 3.5,
    "claim": 4, "start": 5,
    "note": 7, "effect": 7, "reconcile": 7, "live": 7, "guard": 7, "implemented": 7.5, "verify": 8,
    "close": 9, "drop": 9, "supersede": 9,
}
_BRIDGE_RANK = {"released": 0, "taken": 1}


def event_key(ev):
    """-> canonical JSON of one event: its identity for dedupe (reader invariant 2)."""
    return json.dumps(ev, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _order_key(ev, canon):
    subj = ev.get("id") or ev.get("name") or ev.get("system") or ""
    verb = ev.get("event")
    rank = VERB_RANK.get(verb, 7)
    if verb == "bridge":
        rank += _BRIDGE_RANK.get(ev.get("state"), 2) / 10.0
    # `str(...)`: a non-string `ts` is refused by `_check_stamp` on the way in, but a
    # line that bypassed the lock can carry one, and comparing int to str raises
    # TypeError — which is not a LedgerError, so it would take down every reader.
    tsn = ev.get("tsn")
    tsn = tsn if isinstance(tsn, int) and not isinstance(tsn, bool) else 0
    return (str(ev.get("ts") or ""), tsn, str(subj), rank, str(ev.get("seat") or ""), canon)


def canonical_order(events):
    """Reader invariant 2+3: collapse identical events, order by content, never by
    position. Pure function; `read()` with no path is `canonical_order` of every file.

    The order is `_order_key` (ts, tsn, subject, verb rank, seat, canonical JSON). Two identical events share every
    field of that key, so the events are first sorted on the key without its canonical JSON, and the canonical JSON is
    made only inside a run of events equal on the rest: the order and the collapse are the same, and the ledger's
    canonical JSON is no longer held whole at once (278 MB of a 175 MB ledger's read, 2026-12-11;
    design/specs/2026-12-11-dispatch-tick-reads/boundary.md)."""
    if not isinstance(events, (list, tuple)):     # indexed below: a one-pass iterable (ops_ledger) is listed first
        events = list(events)
    keyed = sorted(((_order_key(ev, ""), i) for i, ev in enumerate(events)), key=lambda t: t[0])
    out = []
    j, n = 0, len(keyed)
    while j < n:
        k = j + 1
        while k < n and keyed[k][0] == keyed[j][0]:
            k += 1
        if k == j + 1:
            out.append(events[keyed[j][1]])
        else:       # a run equal on all but the canonical JSON: collapse identical ones (first kept), order by it
            seen = {}
            for _, i in sorted(keyed[j:k], key=lambda t: t[1]):
                c = event_key(events[i])
                if c not in seen:
                    seen[c] = events[i]
            out.extend(ev for _, ev in sorted(seen.items(), key=lambda t: t[0]))
        j = k
    return out


def _interned(ev):
    """-> ev with its keys interned: one copy of each field name across the ledger, not one per event (42 MB of a
    175 MB ledger, 2026-12-11). The event is equal to the one parsed."""
    return {sys.intern(k): v for k, v in ev.items()} if isinstance(ev, dict) else ev


def _read_one(path):
    """-> [event] from exactly one ledger file, in file order. The single-file reader
    every path above is built out of."""
    out = []
    if not os.path.exists(path):
        return out
    lines = _read_lines(path)
    for i, line in enumerate(lines):
        lines[i] = None                 # parsed events replace their raw text; keep length for tail retry
        line = line.strip()
        if not line:
            continue
        try:
            out.append(from_disk(_interned(json.loads(line))))
        except ValueError as e:
            # The shared lock above rules out a write caught mid-flight for
            # every OTHER writer in this module, but it cannot see one that
            # bypassed the lock (a lock refused by the filesystem, or a
            # future writer that forgets to take it) — and only the LAST
            # line can ever be a genuinely in-flight append, since this file
            # is append-only. So: re-read once, but only for a failure on
            # the tail; a bad line earlier in the file is real corruption,
            # not a race, and retrying would just hide it behind a random
            # chance of catching the writer between flock calls.
            if i == len(lines) - 1:
                retry = _read_lines(path)
                if len(retry) > i:
                    retried = retry[i].strip()
                    if retried:
                        try:
                            out.append(from_disk(json.loads(retried)))
                            continue
                        except ValueError:
                            pass
            # ⚠️ NAME THE FLAG FOR THE FILE THAT IS ACTUALLY TORN. Since the sharding,
            # a torn line is far likelier to be in `events/<SEAT>.jsonl` than in the
            # frozen `events.jsonl`, and the repair tool takes a SEAT, never a path.
            seat_flag = ""
            base = os.path.basename(path)
            if os.path.basename(os.path.dirname(path)) == SHARD_DIR and \
                    base[:-6] in SEATS + BRIDGE_HOLDERS:
                seat_flag = " --seat %s" % base[:-6]
            raise LedgerError(
                "%s line %d is not valid JSON (%s). The ledger is append-only, so "
                "this is almost certainly a torn write — do NOT edit around it by "
                "hand. Use src/RimMandrake/Utils/repair_torn_ledger.py%s (dry run by "
                "default; --apply --owner-said \"…\" to write) — it removes ONLY lines "
                "that fail to parse, backs up first to Transient/, and refuses past a "
                "sanity cap of bad lines. Then commit and push the repaired file "
                "deliberately." % (path, i + 1, e, seat_flag))
    return out


# ---------------------------------------------------------------------------
# READING — the projection
#
# 🔑 Everything below is DERIVED. Delete every file but the ledger itself — that is
# `events.jsonl` AND `events/<SEAT>.jsonl`, since the sharding — and `reindex`
# rebuilds all of it. That is the test of whether the ledger really is the truth, and
# it is worth running for real rather than believing.
# ---------------------------------------------------------------------------
class Run(object):
    """One verification attempt. IMMUTABLE, forever, including the failures.

    ⭐ A failed run is not a defect in the record — it IS the record. The old queues
    reopened an item when its check failed, which erased the fact that it had ever
    failed and made "how many times did we try this" unanswerable. Here a `fail`
    stands permanently; what it does to the item's state is `_earned_run`.
    """

    __slots__ = ("item", "n", "config", "result", "evidence", "sha", "ts", "index",
                 "level", "criterion", "seat", "outcome")

    def __init__(self, item, n, config, result, evidence, sha, ts, index,
                 level=None, criterion=None, seat=None, outcome=None):
        self.seat = seat
        self.outcome = outcome      # a failure_class word, when the writer knew it (an older run: None)
        self.item, self.n, self.config = item, n, config
        self.result, self.evidence, self.sha = result, evidence, sha
        self.ts, self.index = ts, index
        self.level, self.criterion = level, criterion

    @property
    def name(self):
        return "%s/run-%d@%s" % (self.item, self.n, self.config)

    def __repr__(self):
        return "<Run %s %s>" % (self.name, self.result)


class Item(object):
    """The projection of one item. Rebuilt from the ledger every time; never stored."""

    __slots__ = ("id", "title", "kind", "owner", "row", "target", "needs", "state",
                 "blocked", "blocked_reason", "blocked_on", "blocked_until", "blocked_kind", "blocked_also",
                 "blocked_lift_at", "wait_until", "wait_reason", "wait_at", "window_note", "wakes", "started_at",
                 "provider", "provider_reason", "provider_user",
                 "this_deployment",
                 "created_at", "created_index", "closed_sha", "superseded_by",
                 "live", "live_broken", "live_repeats", "deaths", "live_from", "guard",
                 "open_deaths", "settled_deaths", "ring_clear", "ring_clear_note", "ring_kept", "ring_other",
                 "reading_settled",
                 "runs", "findings", "history", "caused_by", "spawned_by", "claim_ts",
                 "reconciles", "cited_shas",
                 "built_sha", "built_ref", "built_at", "built_by", "makers", "criteria", "outstanding",
                 "passed", "level_reached", "lease", "raised", "raised_tsn",
                 "held", "done_index", "walks", "released_dependents", "effect", "effect_seen",
                 "shape", "shape_named", "home", "file_set", "parent_home", "direct", "window_claim")

    def __init__(self, iid, index):
        self.id, self.created_index = iid, index
        self.title = self.kind = self.owner = None
        self.row = self.target = None
        self.needs = "offline"
        self.state = "proposed"
        self.blocked = False
        self.blocked_reason = self.blocked_on = self.blocked_until = None
        self.blocked_kind = self.blocked_lift_at = None
        self.blocked_also = ()
        self.wait_until = self.wait_reason = None   # a dated wait (RO2)
        self.provider = self.provider_reason = None  # the mark "this runs on <provider>" (start_check: PROVIDERS)
        self.provider_user = False  # True: the mark's event carries his words (ownerSaid / byCard) = an ORDER; else a preference
        self.wait_at = None         # when the current wait was set (owed.window_act reads a WINDOW ACT: note against it)
        self.window_note = None     # (ts, text) of the newest note starting WINDOW ACT: (owed.WINDOW_NOTE)
        self.wakes = None           # an owed line's timer or class: `file --wakes`, then the newest WAKES: note (owed.py)
        # the direct line (boundary 2026-12-05-direct-line): (ts, text, mark, unit). mark "mine" (the Conductor works it;
        # no lane starts it), "open" (one free worker may start it on the short path), "taken" (a run started an open
        # line: it holds it to its end, `unit`). Set by a `file` of kind direct and by a note "DIRECT LINE: [mine|open]";
        # lifted by a note "DIRECT LINE RELEASED:".
        self.direct = None
        self.window_claim = False   # the item's claim is the Conductor window's own (BENCH/OWNER, no role_unit)
        self.started_at = None                      # the last `start`: focus is read from it and the lease's `taken`
        self.this_deployment = False
        self.created_at = None
        self.closed_sha = self.superseded_by = self.caused_by = None
        self.spawned_by = None          # the seat whose `spawn` made it (RUNNER may withdraw only its own repairs)
        self.done_index = None          # the ledger index of the event that last made it done: a close's receipt, which
                                        # a later note does not move and a reopen-and-reclose does
        self.live = self.live_broken = self.live_from = None   # the promise, why it broke now, the state it broke from
        self.live_repeats = 0           # outages of this promise: the same id counts every return
        self.deaths = 0                 # the outages that broke a fix (settled when it broke): what owes a guard (`guard_owed`)
        self.guard = None               # the class guard test shown failing here: {test, testHash, redExit, outages, ts, ...}
        self.open_deaths = 0            # deaths since the debt was last settled (a guard, a done): what a true-reading close takes back
        self.settled_deaths = 0         # the deaths a true-reading close left standing, each settled by then (`guard_owed`)
        self.ring_clear = False         # the sweep read the alarm clear (a RUNNER `kept`, or ops_watch's cleared note) since its newest ring
        self.ring_clear_note = None     # (ts, text) of the newest RUNNER `ops_watch: cleared at` note since the newest ring
        self.ring_kept = None           # (ts, detail) of the live sweep's `kept` since the newest ring
        self.ring_other = False         # a ring of this outage came from a writer other than the live sweep (`by` is not
                                        # SWEEP_RING) and no ops_watch cleared note came since: the sweep's kept is not its clear
        self.reading_settled = False    # a true-reading close settled it: no fix exists to die, so a ring is no death (`_apply_live`)
        self.claim_ts = None            # ts of the claim that holds it (earliest wins)
        self.runs, self.findings, self.history = [], [], []
        # `reconcile` verdicts, in ledger order: [{ts, seat, verdict, shas, remaining}]
        self.reconciles = []
        # shas cited in this item's `note` texts, in ledger order (a build commit that
        # names no item is often linked ONLY by its note: WEBWORK_TRACTION_LANCE_BUILD_1)
        self.cited_shas = []
        # step 2 — set by `implemented`, advanced by `verify --criterion`:
        self.built_sha = self.built_ref = self.built_at = None
        self.criteria = []              # the manifest, [{"id","level","text"}], in order
        self.outstanding = []           # criterion ids still OWED (never L0), in order
        self.passed = []                # [{"criterion","level","run","ts"}] since built
        self.level_reached = None       # highest level passed since built (L0 at built)
        self.built_by = None            # the seat of the last `implemented`
        self.makers = []                # every seat that took it up or built it, past owners too
        self.held = False               # nothing is owed, and only a refused run or an owed guard keeps it from done
        # step 3 — the current lease, or None: {token, seat, taken, expires, renewed,
        # released}. Liveness is a function of the clock: see `lease_status`.
        self.lease = None
        self.raised = None              # ts of the first `raise`, or None
        self.released_dependents = False    # a `drop --release-dependents`: blocks on it end (priority.follow)
        self.walks = []                 # `walk` events, in ledger order: [{ts, seat, phase, save, found, findings, detail}]
        self.effect = self.effect_seen = None   # the outcome check and its attach reading (list_effect.py)
        self.shape = None               # the last `shape` split: {parts, size, at, seat, unit} (list_shape.py)
        self.shape_named = None         # ts of the first `shape --enter` since the last `--leave`: named for a Shape run
        self.home = None                # the last `home`: {home, group, flag, reason, at, seat} (list_home.py)
        self.file_set = None            # the set id of `rimflow file-set` that filed it, or None (order_signals.py)
        self.parent_home = None         # the nearest caused_by ancestor's placed home: {id, home, group} (link_parent_homes)
        self.raised_tsn = 0             # tsn of that same first `raise` (0 when absent): `ts` is to the
        #                                 second, so a run raising C, A, B in one run needs it for order

    @property
    def open(self):
        return self.state in OPEN_STATES

    def owed_levels(self):
        """-> the levels still owed, cheapest first, one each."""
        lv = {c["level"] for c in self.criteria if c["id"] in self.outstanding}
        return sorted(lv, key=level_rank)

    def next_level(self):
        """-> the cheapest level still owed, or None."""
        return cheapest_level(self.owed_levels())

    def __repr__(self):
        return "<Item %s %s%s>" % (self.id, self.state,
                                   " BLOCKED" if self.blocked else "")


class Capability(object):
    """The projection of one system's maturity grid. Rebuilt from the ledger every
    time; never stored. Generic schema — `system`, `function_rung`, `content_rung`,
    `evidence_ref`, `date` — nothing RimWorld-specific, per PROJECT_MATURITY_DASHBOARD_1.

    An event may set one axis or both; a field it does not carry leaves that axis
    where it was. `history` keeps every event verbatim, in ledger order, which is
    what makes the regression view (rung-over-time, so a DROP is visible) derivable
    without a second read of anything.
    """

    __slots__ = ("system", "function_rung", "content_rung", "evidence_ref", "date",
                 "updated_at", "updated_by", "history")

    def __init__(self, system):
        self.system = system
        self.function_rung = None
        self.content_rung = None
        self.evidence_ref = None
        self.date = None
        self.updated_at = None
        self.updated_by = None
        self.history = []          # [{ts, seat, function_rung, content_rung, evidence_ref, date, note}]

    def __repr__(self):
        return "<Capability %s function=%s content=%s>" % (
            self.system, self.function_rung, self.content_rung)


class World(object):
    """Everything the ledger says, at one moment: items, seats, bridge, game state."""

    def __init__(self):
        self.items = {}
        self.deployment_items = set()    # only spawn can set this_deployment; DOWN empties it
        self.seats = {}                 # seat -> {"state":…, "reason":…, "item":…}
        self.bridge_holder = None
        self.bridge_since = None        # ts of the take/release that set the line above
        self.bridge_purpose = None      # what the holder said they were driving it FOR
        # host -> {"holder", "since", "purpose"} for EVERY host's bridge (BRIDGE_LOCK_WIDEN_ONE_PER_HOST). The three
        # fields above stay the Archmagi entry, so every reader written before the widening is unchanged.
        self.bridge_hosts = {}
        self.last_seen = {}             # seat -> ts of its most recent event of any kind
        self.game = "DOWN"
        self.findings = {}              # name -> {"from":…, "type":…, "severity":…}
        self.errors = []                # refusals a replay found ALREADY IN the file
        # events applied with fields this reader does not know stripped (written by
        # newer code): [(index, verb, [field, …])] — see `_tolerate_unknown_fields`
        self.tolerated = []
        self.capabilities = {}          # system -> Capability (latest state + full history)
        # Concurrent claims (git plan §2.5): two windows of one seat can both `claim` an
        # item and both events survive the union merge. Earliest `ts` wins — it is the
        # first one `canonical_order` folds — and every later claim landing while the
        # item is still held is recorded here so `rimflow next` can tell the loser.
        # [{"id", "seat", "winner_ts", "loser_ts"}]
        self.contested_claims = []

    def open_items(self):
        return [i for i in self.items.values() if i.open]


# 🔴 TERMINAL MEANS TERMINAL. Nothing leaves these states, ever.
#
# ⚠️ This general rule is here because enumerating the forbidden PAIRS was not enough
# and the selftest caught it: `claim` on a closed item computed `done -> proposed`,
# which was not in the table, so a closed item could be quietly reopened through a
# state nobody thought to forbid. A blocklist of pairs fails open on the pair you did
# not think of; a terminal set fails closed. Prefer the second wherever the states are
# few and the consequence is losing the record.
TERMINAL = ("done", "dropped", "superseded")
WALK_PHASES = ("staged", "done")    # the `walk` verb's phases (OWNER_WALK_MEASURE_STAGED_AND_DONE)

# The named refusals. Their value is the MESSAGE — the terminal rule above already
# stops all of them, and each entry here replaces "refused" with a sentence saying
# what to do instead. ⛔ Every one of these happened in the markdown queues.
FORBIDDEN = {
    ("done", "ready"): "an item that closed cannot be reopened. File a NEW item and "
                       "link it with caused_by — the record of the close stands.",
    ("done", "doing"): "an item that closed cannot be restarted. File a new one.",
    ("done", "blocked"): "an item that closed cannot be blocked.",
    ("dropped", "ready"): "a dropped item cannot be revived. File a new one, and say "
                          "in its notes why the drop was wrong.",
    ("dropped", "doing"): "a dropped item cannot be started.",
    ("superseded", "ready"): "a superseded item cannot be revived; work its successor.",
}


# Filled by `_may` when the OWNER overrides a seat restriction, drained by the CLI so
# the override is WARNED about as well as recorded. Cleared at the top of `check()`.
OVERRIDE_NOTICES = []

# The OWNER's verbatim instruction, when a seat is acting on his spoken word rather than
# from his own shell. Set by the CLI's `--owner-said`, stamped onto the event as
# `ownerSaid`. 🔑 It is the authorization AND the record — see the flag's own comment.
OWNER_SAID = ""
# The other three provenance fields, set by the CLI's `--by-card`, `--per-ruling` and `--why`.
BY_CARD = ""
BY_CARD_FULL = None     # the matched card (card_capture.match), stamped as `card`
PER_RULING = ""
AGENT_WHY = ""


def _who_refusal(ev, item):
    """The refusal `who` would produce, or None if this seat may emit the event.

    Split out of `_may` so the OWNER override has ONE thing to bypass and ONE sentence
    to quote back. Keeping the checks inline meant every new verb had to remember to
    exempt him, and `reassign` did not — see `_may`.
    """
    verb, seat = ev["event"], ev["seat"]
    # RUNNER records what a queued test run measured, on whichever seat's item the run was
    # FOR (a run is an immutable fact, like a criterion run from any seat), and nothing
    # else: it never claims, closes, files or drives anything.
    # Every other RUNNER verb was refused in `_apply`, above `file`.
    if seat == "RUNNER":
        if verb == "spawn":
            want = RUNNER_SPAWN_TO.get(ev.get("for"))
            ingame = (ev.get("for") == "BENCH" and ev.get("needs") == "game-up"
                      and ev.get("from") == RUNNER_INGAME_FROM and RUNNER_INGAME_NAME.match(ev.get("name") or ""))
            if not ingame and (want is None or (ev.get("needs") or "offline") != want):
                return ("RUNNER spawns only for BENCH or FOUNDRY with needs offline or for OWNER with "
                        "needs owner (the steward's escalations), or the maturation dispatch's in-game visit for BENCH "
                        "with needs game-up; got --for %s --needs %s"
                        % (ev.get("for"), ev.get("needs")))
        return None
    # 🔴 `played` IS THE ONE EXPENSIVE RUNG, ENTERED ONLY BY OWNER DECISION —
    # PROJECT_MATURITY_DASHBOARD_1's ruling, in deliberate batches
    # (MINIMAL_LIST_MOD_RETROSPECTIVE_1), never demanded at check-in. `validated`
    # (a system's own validation gameplay scripts passed) stays self/evidence-
    # declared like every earlier rung — it is `played` (a human has sat down
    # and played with it to their satisfaction) that is gated, the same way
    # `game UP` is gated on `measured` rather than in the VERBS table — a
    # value-specific check, not a new mechanism.
    if verb == "walk" and ev.get("phase") == "done" and seat != "OWNER":
        return ("only the OWNER records a walk `done`: W3 and W4 count HIS walks, so an agent's own word cannot "
                "make one.\n\n"
                "✅ If he walked it, relay his words (or his card, or the standing ruling):\n"
                "    python3 src/RimMandrake/rimflow/cli.py walk done <ID> --found N --owner-said \"<his words>\"")
    if verb == "capability" and ev.get("function_rung") == "played" and seat != "OWNER":
        return ("only the OWNER enters `played` — the expensive rung, entered "
                "ONLY by his decision, in deliberate batches, never at check-in.\n\n"
                "✅ If he told you to mark this played, quote him — his words are "
                "the authorization:\n"
                "    python3 src/RimMandrake/rimflow/cli.py capability set <SYSTEM> "
                "--function-rung played --owner-said \"<his words, verbatim>\"")
    # 🔑 ACCEPTANCE IS NOT THE BUILDER'S — owner, 2026-10-06: *"Foundry is supposed to own
    # automated processes. Bench is about human interaction"*. A run naming a criterion of
    # a built/validated item may come from ANY seat, so the FOUNDRY sitting can record a
    # pass on a BENCH-owned item (and BENCH an L4 one on FOUNDRY's). A run with no
    # criterion keeps the owning-seat rule.
    if verb == "verify" and ev.get("criterion") and item is not None and \
            (item.state in ("built", "validated") or
             (item.state == "done" and str(ev.get("ts") or EARNED_FROM) >= EARNED_FROM)):  # a later catch: whoever makes it
        return None
    who = VERBS[verb]["who"]
    if who in ("any", "self"):
        return None                             # a seat may only speak for itself
    if who == "owner":
        if item is None:
            # ⛔ NOT overridable, and it is in this function only because that is where
            # the lookup lands. "This id does not exist" is not a seat boundary — it is
            # a typo, and letting the OWNER override it would file events against
            # nothing. Raised, not returned, so `_may` never offers it to him.
            raise PermissionError_("`%s` names an item that does not exist" % verb)
        if item.owner == "OWNER" and seat == "BENCH":
            # \ud83d\udd34 An item under his name is the Conductor's to move \u2014 owner, 2026-11-03: *"That is bizarre that a
            # ticket lands under my name therefore you can't verify it. ... You should be able to verify it."*
            # A relayed --owner-said claim stamps the item OWNER, which then locked BENCH out of verifying the
            # sitting it ran with him (DESIGNER_LESSONS_ABSORB_JOINT_SESSION_DAY). The Conductor carries his
            # authority (CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM), so his items never refuse it.
            return None
        if item.owner and RETIRED_SEATS.get(item.owner) == seat:
            return None                         # the heir moves a retired seat's items (cli.RETIRED_SEATS)
        if item.owner and item.owner != seat:
            # \u26a0\ufe0f Narrow, and the message must SAY it is narrow. Owner's ruling
            # 2026-09-19: correctness outranks seat ownership, and a cross-seat edit to
            # an item's PROSE now only warns (queue_lint.py). What is still refused is
            # this \u2014 a lifecycle verb that moves work someone else has in flight.
            # An earlier version of this sentence said "changing another seat's item is
            # refused", which now reads as forbidding the correction he requires.
            return ("%s may not `%s` %s \u2014 it belongs to %s.\n\n"
                    "\u26d4 This verb moves work that is IN FLIGHT for another seat, which is "
                    "theirs to move.\n"
                    "\u2705 Correcting FALSE PROSE in their item file is different, and is "
                    "expected of you:\n"
                    "   edit infrastructure/state/items/%s.md, then commit it by explicit "
                    "path saying\n   what was wrong (owner, 2026-09-19 \u2014 correctness "
                    "outranks seat ownership).\n"
                    "\u2705 Filing work FOR them is always fine: rimflow file --for %s \u2026"
                    % (seat, verb, item.id, item.owner, item.id, item.owner))
        return None
    # ⚠️ `who` may MIX seat names with the sentinel "owner" — `retarget` is
    # ("DECIDE", "owner"), meaning DECIDE may retarget anything and a seat may
    # retarget its own. Treating the tuple as a literal seat list made the sentinel
    # match nothing, so no seat could ever retarget its own item. Found 2026-08-20 by
    # the CLI's selftest, which tried it; the model's own tests had only ever
    # exercised the pure-tuple case.
    if "owner" in who and (seat == "OWNER" or (item is not None and
                                               item.owner in (None, seat))):
        return None                             # the rule admits him; not an override
    if seat in who:
        return None
    if verb == "bridge":
        return ("only a live window or a worker that holds as itself takes the bridge, one at a time. "
                "This is not a formality: two seats driving one live game produce "
                "results neither can attribute.")
    if verb == "game":
        # \U0001f534 OWNER, 2026-08-22: the MEASUREMENT wins, silently. A seat that RAN
        # the probe is not guessing on anyone's behalf - it looked. Those events carry
        # `measured: true` and are admitted from any seat, because the alternative is
        # what he was tired of: a seat that can SEE the game is down, is forbidden to
        # say so, and writes a paragraph about the disagreement instead.
        # \u26d4 An INFERRED state is still refused. `measured` is set by probe.py and
        # nowhere else; writing it by hand to bypass this is the one thing it cannot
        # survive, and it would put a guess in the one place that is supposed to be true.
        if ev.get("measured"):
            return None
        return ("only the OWNER announces game state \u2014 unless you MEASURED it.\n\n"
                "\u2705 To read and correct it from the machine, which any seat may do:\n"
                "    python3 src/RimMandrake/rimflow/cli.py game\n\n"
                "A seat that INFERS 'the game is up' and tells everyone is still "
                "guessing on other people's behalf.\n\n"
                "\u2705 But if he SAID it, quoting him is not inferring — stamp it now:\n"
                "    python3 src/RimMandrake/rimflow/cli.py game <STATE> "
                "--owner-said \"<his words>\"\n"
                "\u26a0\ufe0f  That stamps the LEDGER only. Waking the other windows is "
                "still his, and\n    `./game up` does both in one word.")
    # 🔴 A REFUSAL THAT DOES NOT NAME THE ROUTE THROUGH IT STOPS THE WRONG PERSON.
    # Owner, 2026-08-24 01:3x, after REP was refused `needs` on work HE had just ordered,
    # reported the refusal back to him and stopped — while `--owner-said` was sitting right
    # there and REP had used it a dozen times the same night. The rule was never the
    # problem; the message was. Every other refusal in this file teaches the way through,
    # and this one — the generic seat rule, the one hit most often — did not.
    # ⛔ Do not shorten this back to one line. ⛔ And do not widen the rule instead: the seat
    # boundary is real and the override is supposed to be RECORDED, which is exactly what
    # `--owner-said` does.
    return ("only %s may `%s` (seat is %s)\n\n"
            "\u2705 If the OWNER told you to do this, that is not a refusal — quote him and "
            "it lands,\n   with his words recorded on the event as the authorization:\n"
            "    python3 src/RimMandrake/rimflow/cli.py %s %s \u2026 --owner-said "
            "\"<his words, verbatim>\"\n\n"
            "\u26a0\ufe0f  Pass what he ACTUALLY said. Bare assent (\"yes\", \"ok\", "
            "\"go ahead\") is refused on\n    purpose — that is him agreeing to something "
            "YOU said, and the ledger would record\n    your words as his. A short "
            "instruction is fine.\n\n"
            "\u2705 If the CONDUCTOR told you to, it carries his authority: same command with\n"
            "    --per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why \"<the Conductor's text>\"\n\n"
            "\u26d4 If neither did, the rule stands. Route it to %s instead."
            % (" or ".join("the owning seat" if w == "owner" else w for w in who),
               verb, seat, verb, ev.get("id") or "<ID>",
               " or ".join("its owning seat" if w == "owner" else w for w in who)))


def _may(ev, item, world):
    """Who may emit this. Raises PermissionError_ naming the rule, never a bare False.

    🔴 THE OWNER IS NEVER REFUSED BY A SEAT RULE — owner's ruling, 2026-08-22.
    He was told `reassign` was DECIDE-only and that *"OWNER is not exempt for that
    verb, so even you can't do it"*. His answer: *"That's bullshit. OWNER absolutely
    can and should be able to override and shift items between agents if necessary.
    A warning may be appropriate, but I have to be able to override."*

    Every `who` rule here exists to stop one SEAT from reaching into another seat's
    work. The owner is not a seat — he is the human the seats work for, and he is the
    only one who can correct a seat that has wedged itself. A rule that refuses him is
    not protecting anything; it is a tool telling its owner no.

    ⚠️ **The override is recorded and warned about, never silent.** The event carries
    `override: "<the rule bypassed>"`, so a year later the ledger says he crossed a
    seat boundary deliberately rather than the boundary appearing not to have existed.

    ⛔ **What this does NOT unlock, deliberately.** `_may` governs WHO. It is not the
    state machine: `TERMINAL` and `FORBIDDEN` are checked elsewhere and still refuse
    him, so he cannot reopen a closed item by being the owner. Reviving a decision is
    a new item, for him as for everyone — that record is the one thing nobody edits.
    """
    reason = _who_refusal(ev, item)
    if reason is None:
        return
    if ev["seat"] == "OWNER":
        OVERRIDE_NOTICES.append(reason)
        return
    raise PermissionError_(reason)


def _transition(item, state):
    """The lifecycle gate, and the ONLY thing that assigns `item.state`.

    Lifted out of `_apply` (2026-09-03) so the state machine can be exercised on a bare
    `Item` without building a world and a ledger around it.

    🔴 A SECOND `close`/`drop`/`supersede` IS REFUSED, and it used to be a silent
    success. The `state == item.state` short-circuit below sat ABOVE the terminal
    check, so `done -> done` returned early and `_apply_item_verb` carried straight on
    to `item.closed_sha = ev["sha"]` — the projection quietly adopted the SECOND sha
    (and `supersede` the second `by`, and `close` cleared a `blocked` flag) while the
    ledger held both events. `rimflow close X` on an item closed days ago by another
    seat exited 0 and printed "X closed at <sha>", so the seat had no way to learn it
    had closed nothing. Fired FOUR times in the live ledger (two `close`, one `drop`,
    one `supersede`), measured 2026-09-03; those four now surface in `world.errors`,
    which is what that list is for — refusals found ALREADY IN an append-only file.
    ⛔ Do not "fix" them by loosening this back: the first record is the one that
    stands, and the terminal rule is only worth anything if it also refuses the pair
    nobody thought of — see the comment over `TERMINAL`.
    """
    if item.state in TERMINAL and state == item.state:
        raise TransitionError(
            "%s is already `%s`, and this would be a SECOND one. The first record "
            "stands — a repeat cannot be told apart from the original in any view, "
            "but it would silently replace the sha, the reason or the successor the "
            "projection reports. If something more happened, file a NEW item and link "
            "it with caused_by." % (item.id, item.state))
    if state == item.state:
        return
    pair = (item.state, state)
    if pair in FORBIDDEN:
        raise TransitionError("%s: %s -> %s refused. %s"
                              % (item.id, item.state, state, FORBIDDEN[pair]))
    if item.state in TERMINAL:
        raise TransitionError(
            "%s: %s -> %s refused. `%s` is terminal and cannot be reopened, "
            "revived or restarted — the record of it standing IS the deliverable. "
            "File a NEW item and link it with caused_by."
            % (item.id, item.state, state, item.state))
    item.state = state


DIRECT_KIND = "direct"
DIRECT_NOTE, DIRECT_RELEASED = "DIRECT LINE:", "DIRECT LINE RELEASED:"
DIRECT_MARKS = ("mine", "open")
WINDOW_SEATS = ("BENCH", "OWNER")    # the Conductor window's seat and the owner's; a launched run carries a role_unit


def direct_mark_of(text):
    """The mark word of a DIRECT LINE note's text after the prefix: its first word if mine or open, else mine (the
    owner's card 2026-12-05, "I mark each line": mine is the default)."""
    w = (str(text or "").strip().split() or [""])[0].strip(".,;:-").lower()
    return w if w in DIRECT_MARKS else "mine"


def _fold_direct_note(item, ev):
    t = str(ev.get("text") or "").strip()
    if t.startswith(DIRECT_RELEASED):
        item.direct = None
    elif t.startswith(DIRECT_NOTE):
        item.direct = (ev.get("ts"), t, direct_mark_of(t[len(DIRECT_NOTE):]), None)


def _apply_file(ev, index, world):
    """`file` — the ordinary way an item comes into existence."""
    iid = ev["id"]
    existing = world.items.get(iid)
    if existing is not None:
        raise SchemaError("%s already exists (filed at line %d)"
                          % (iid, existing.created_index + 1))
    item = Item(iid, index)
    item.title, item.kind, item.owner = ev["title"], ev["kind"], ev["for"]
    # ⚠️ `or`, not a get() default. A key that is PRESENT AND NULL — which `append()`
    # accepts and only `cli._emit`'s strip happens to prevent — makes `get(k, default)`
    # hand back None, and a `needs` of None matches nothing in `priority.BY_GAME`: the
    # item fails open into UNKNOWN_NEEDS and is offered with no window check at all,
    # reported as an unrecognised `needs` nobody can grep for. The default belongs to
    # the projection, not to the presence of a key.
    item.row, item.target = ev.get("row"), ev.get("target") or "v1"
    item.needs = ev.get("needs") or "offline"
    item.created_at = ev["ts"]
    item.caused_by = ev.get("caused_by")
    item.effect, item.effect_seen = ev.get("effect") or None, ev.get("effectSeen")
    item.file_set = ev.get("set") or None
    item.provider = ev.get("provider") or None
    item.provider_user = _provider_is_order(ev, item.provider)
    item.wakes = ev.get("wakes") or None    # an owed line's timer or class (owed.filing_fault)
    if item.kind == DIRECT_KIND:
        item.direct = (ev["ts"], item.title, ev.get("mark") if ev.get("mark") in DIRECT_MARKS else "mine", None)
    # 🔑 THE FILING IS THE ITEM'S FIRST HISTORY ENTRY — the same reason `spawn` records
    # its own, and it was missing here until 2026-09-03. Three live items rendered
    # "history (0 events)" while plainly existing, which reads as a gap in the record
    # rather than as its beginning. It also cost `cli._distress`'s reassign-direction
    # heuristic outright: that loop seeds the previous owner from an event carrying a
    # `for`, and for a FILED item the only such event was the one not in the list — so
    # `prev` stayed None and an upstream reassign could never be counted.
    item.history.append(index)
    world.items[iid] = item
    return item


def _deployment_ids(world):
    """Reconstruct once for a World unpickled from a checkpoint made before this index."""
    if not hasattr(world, "deployment_items"):
        world.deployment_items = {it.id for it in world.items.values() if it.this_deployment}
    return world.deployment_items


def _apply_spawn(ev, index, world):
    """`spawn` — an item born from a finding, a run or another item."""
    name = ev["name"]
    clash = world.items.get(name)
    if clash is not None:
        # 🔴 SPAWN USED TO OVERWRITE. `world.items[name] = new` replaced whatever was
        # already there, so `spawn --name <a live item>` silently discarded that item's
        # state, history, runs and findings from every derived view while the ledger
        # still held both halves — the projection quietly disagreeing with the truth,
        # which is the single failure this whole design exists to end. `file` has always
        # refused this; `spawn` did not. Never hit live (checked across all 4217 events,
        # 2026-09-03); found by code review the same day.
        raise SchemaError(
            "%s already exists (created at line %d). `spawn` CREATES an item — "
            "spawning onto a live one would replace its state, history, runs and "
            "findings in every view while the ledger still holds both. Give the new "
            "item its own name, or `note` the existing one."
            % (name, clash.created_index + 1))
    new = Item(name, index)
    new.title = ev.get("title") or name
    new.kind = ev.get("kind") or "task"          # `or`, not a get() default — see _apply_file
    new.owner = ev["for"]
    new.needs = ev.get("needs") or "offline"
    new.this_deployment = bool(ev.get("this_deployment"))
    if new.this_deployment:
        _deployment_ids(world).add(name)
    new.created_at, new.caused_by = ev["ts"], ev["from"]
    new.spawned_by = ev.get("seat")
    new.provider = ev.get("provider") or None
    new.provider_user = _provider_is_order(ev, new.provider)
    # The spawn IS the new item's first history entry. Without this the item
    # renders with "history (0 events)" while plainly existing, which reads as a
    # gap in the record rather than as its beginning.
    new.history.append(index)
    world.items[name] = new
    return new


def _apply_itemless(ev, seat, world):
    """`seat`, `bridge`, `game` — the three verbs that describe the WORLD, not an item."""
    verb = ev["event"]
    if verb == "seat":
        world.seats[seat] = {"state": ev["state"], "reason": ev.get("reason"),
                             "item": ev.get("item"), "note": ev.get("note"),
                             "at": ev["ts"]}
        return
    if verb == "bridge":
        taken = ev["state"] == "taken"
        host = bridge_host_key(ev.get("host"))
        world.bridge_hosts[host] = {"holder": seat if taken else None, "since": ev["ts"],
                                    "purpose": ev.get("purpose") if taken else None}
        if host != DEFAULT_BRIDGE_HOST:
            return                      # another machine's game: the Archmagi lock is untouched
        world.bridge_holder = seat if taken else None
        world.bridge_since = ev["ts"]
        world.bridge_purpose = ev.get("purpose") if taken else None
        return
    if verb == "game":
        world.game = ev["state"]
        # 🔑 `--this-deployment` is cleared on entering DOWN — and ONLY on DOWN.
        # ⚠️ This used to fire on any state that was not UP, which cleared the flag at
        # GOING_DOWN: exactly the moment the flag is most load-bearing, because
        # GOING_DOWN is when CHECK drops everything postponable and works the
        # this-deployment list before the window shuts. The doctrine file says "cleared
        # on entering DOWN" and the doctrine file is right.
        # The flag means "do this before the window closes"; carrying it PAST the close
        # would turn it into false urgency nobody could trace to a cause.
        if ev["state"] == "DOWN":
            deployed = _deployment_ids(world)
            for iid in deployed:
                world.items[iid].this_deployment = False
            deployed.clear()
        return
    if verb == "capability":
        system = str(ev["system"]).strip()
        if ev.get("retired"):
            # removal, not an update: the row leaves every count. History stays
            # in the ledger; a later `set` on the same name starts a fresh row.
            world.capabilities.pop(system, None)
            return
        cap = world.capabilities.get(system)
        if cap is None:
            cap = world.capabilities[system] = Capability(system)
        if ev.get("function_rung"):
            cap.function_rung = ev["function_rung"]
        if ev.get("content_rung"):
            cap.content_rung = ev["content_rung"]
        if ev.get("evidence_ref"):
            cap.evidence_ref = ev["evidence_ref"]
        # `date` is when the EVIDENCE happened, distinct from `ts` (when the event
        # was filed) — incidental evidence is routinely dated after the fact.
        cap.date = ev.get("date") or cap.date
        cap.updated_at = ev["ts"]
        cap.updated_by = seat
        cap.history.append({
            "ts": ev["ts"], "seat": seat,
            "function_rung": ev.get("function_rung"),
            "content_rung": ev.get("content_rung"),
            "evidence_ref": ev.get("evidence_ref"),
            "date": ev.get("date"),
            "note": ev.get("note"),
        })
        return


def _live_promise(ev, item):
    """A close or implemented that names a promise; either one ends an outage, its check having passed at the CLI."""
    item.live = ev.get("live") or item.live
    item.live_broken = item.live_from = None


def deaths(item):
    """How often this fix died: outages that broke it while settled (`_apply_live`). Before DEATHS_FROM every outage counted."""
    n = getattr(item, "deaths", None)
    return getattr(item, "live_repeats", 0) or 0 if n is None else n


def guard_owed(item):
    """A fix that already died (`deaths`) owes a class guard test, shown failing on the instance. A guard recorded before
    the newest death did not stop it, so that death owes a new look (design idea 5). A LIVE_RESTORE_ item's first outage
    is its first sighting, not a death: the sweep filed it broken, and no fix had yet been made to die
    (GUARD_SEAM_DECIDE_KEPT_WALKS_OUT_UNGUARDED)."""
    n = deaths(item)
    g = getattr(item, "guard", None)
    guarded = (g.get("deaths", g.get("outages")) or 0) if g else 0
    return n > max(guarded, getattr(item, "settled_deaths", 0) or 0)


def guard_why(item):
    return ("this fix died %d time(s), so it closes only with a class guard test shown failing on the instance: "
            "`rimflow guard %s --test <selftest*.py> [--instance \"<args>\"]` before the fix lands, then commit the test and the "
            "ledger shard. A ring that read real state truly, cleared by landed work with no tool at fault, is no death: "
            "close it `--ring-class true-reading --evidence \"<the clear reading and the work that cleared it>\"` once the "
            "alarm reads clear" % (deaths(item), item.id))


RING_CLASSES = ("true-reading", "tool-fault")
CLEARED_NOTE = "ops_watch: cleared at"      # ops_watch's note on the alarm's item when its reading clears
SWEEP_RING = "sweep"     # the `by` of a `live` event the live sweep (deadman_check.py) writes: its `kept` clears its own ring


def ring_unclear(item):
    """-> why a `--ring-class true-reading` close of `item` cannot go now, or None. The alarm must have read clear since its
    newest ring (RIMMANDRAKE_COUNT_TRUE_ALARM_RING_NOT_AS_DEAD_FIX)."""
    if getattr(item, "ring_clear", False):
        return None
    return ("%s: no clear reading of its alarm since its newest ring (the sweep's `kept`, or ops_watch's \"%s\" note). "
            "A true reading clears when the work lands: close with --ring-class true-reading after the alarm reads clear, "
            "or show a guard failing if a tool was at fault" % (item.id, CLEARED_NOTE))


def _take_back_true_rings(item):
    """A true-reading close: the deaths since the debt was last settled were rings that read real state truly, so they
    were never deaths of the fix. Earlier deaths stay counted, each settled by its guard or its close."""
    item.deaths = max(0, (item.deaths or 0) - (item.open_deaths or 0))
    item.open_deaths = 0
    item.settled_deaths = item.deaths


def as_true_reading(item):
    """-> a copy of `item` as a true-reading close would leave its deaths (for the cli's gate). `item` is unchanged."""
    import copy
    it = copy.copy(item)
    _take_back_true_rings(it)
    return it


def _provider_is_order(ev, provider):
    """-> True when a provider mark is an ORDER: its event carries his words (`ownerSaid`) or his card (`byCard`). Any
    other mark (a filer's, a program's, a standing ruling's `perRuling`) is a preference that the router leaves when its
    provider has been out of room for over a day (work_router.stale_order). Page: standing_rulings.md §Any provider can do
    any pipeline job."""
    return bool(provider) and bool(ev.get("ownerSaid") or ev.get("byCard"))


def _owner_word(ev):
    return any(ev.get(k) for k in ("ownerSaid", "byCard", "perRuling")) or ev.get("seat") == "OWNER"


def _guard_holds(ev, item):
    """Every way to done past a close (`implemented`, a `verify` pass) stops at built while a guard is owed."""
    return str(ev["ts"]) >= GUARD_GATE_FROM and guard_owed(item) and not _owner_word(ev)


def _apply_guard(ev, item):
    item.guard = {k: ev[k] for k in ("test", "testHash", "redExit", "redTail", "instance", "ts") if k in ev}
    item.guard["outages"] = item.live_repeats
    item.guard["deaths"] = item.deaths
    item.open_deaths = 0


def shared_outage(ev, item, items):
    """A `broken` reading the sweep charged to another item: `sharedWith` names an item the ledger holds that is not this
    one (RIMMANDRAKE_CHARGE_SHARED_OUTAGE_ONCE_FORTY_FIVE_DEATHS). One stop of one shared timer is one death, the host's,
    not one per fix whose promise names it. Anything else (itself, unknown, empty, not a string) excuses nothing."""
    host = ev.get("sharedWith")
    return isinstance(host, str) and host != item.id and host in (items or {})


def _apply_live(ev, item, items=None):
    """The sweep's reading. `broken` opens the item, counting the outage once (and a death when it broke a settled fix,
    unless the outage is `shared_outage`: then the host takes the death; an item a true-reading close settled holds no
    fix, so its ring is no death: `reading_settled`); `kept` puts it back, except a fix that died
    and owes a guard: from KEPT_GATE_FROM that one stays open, since done reached past the close would never meet the
    guard gate (GUARD_SEAM_DECIDE_KEPT_WALKS_OUT_UNGUARDED)."""
    if ev["result"] not in ("broken", "kept"):
        raise SchemaError("live: result must be broken or kept, got %r" % ev["result"])
    if ev["result"] == "broken":
        if item.state in ("dropped", "superseded"):
            raise TransitionError("%s is %s: a retired item holds no promise" % (item.id, item.state))
        # an outage that another writer rang (ops_watch, tip_check, ...) stays that writer's to clear until its cleared
        # note; a ring of a done item starts a new outage (RIMMANDRAKE_FIND_WHY_CLEARED_ALARM_ITEMS_STAY_READY_FOR_DAYS)
        still_other = (item.ring_other and item.ring_clear_note is None
                       and item.state not in ("done", "built", "validated"))
        item.ring_other = ev.get("by") != SWEEP_RING or still_other
        item.ring_clear = False
        item.ring_clear_note = None
        item.ring_kept = None
        if not item.live_broken:
            item.live_repeats += 1
            if (str(ev["ts"]) < DEATHS_FROM or item.state in ("done", "built", "validated")) \
                    and not item.reading_settled and not shared_outage(ev, item, items):
                item.deaths += 1
                item.open_deaths += 1
        item.live_broken = ev.get("detail") or "broken"
        if item.state in ("done", "built", "validated"):
            item.live_from, item.state = item.state, "ready"
        return
    if not item.live_broken:
        raise TransitionError("%s has no outage for `kept` to end" % item.id)
    item.live_broken = None
    item.ring_clear = True
    item.ring_kept = (ev.get("ts"), ev.get("detail") or "kept")     # only the live sweep writes `kept`
    if str(ev["ts"]) >= KEPT_GATE_FROM and guard_owed(item):
        return                                   # the outage ended, the debt did not: it stays open until a guard closes it
    if item.state in ("ready", "proposed"):      # a repair someone started stays theirs: kept never closes a doing
        item.state, item.live_from = item.live_from or "done", None
        item.open_deaths = 0                     # no guard owed: each death so far is settled


# 🔴 DONE IS EARNED (CLOSE_GATE_ENFORCE_DONE_IS_EARNED, RO3, ruling D1(b) 2026-11-01). A `verify` from this moment on moves
# state in both directions; an earlier one replays exactly as it was written, so no old item changes under a reader.
EARNED_FROM = "2026-11-01T17:30:00Z"
DONE_GATE_FROM = "2026-11-01T18:35:00Z"     # the same, for `implemented`: from here on it reaches done only as `close` does
GUARD_GATE_FROM = "2026-11-04T03:30:00Z"    # from here a fix that died reaches done only with a guard (`guard_owed`); earlier closes replay as written
DEATHS_FROM = "2026-11-06T12:30:00Z"        # from here only an outage of a settled fix is a death; earlier ones all count, as written
KEPT_GATE_FROM = "2026-11-06T12:30:00Z"     # from here `kept` leaves a guard-owing fix open; an earlier kept replays as written
CLOSE_FOLD_FROM = "2026-11-01T19:15:00Z"    # from here the fold judges a `close` too: a clone's old cli cannot write a done


def same_sha(a, b):
    """Two shas name one commit. A sha is a prefix of unknown length on the ledger (close records 12, implemented 40)."""
    a, b = str(a or "").lower(), str(b or "").lower()
    return bool(a and b) and (a.startswith(b) or b.startswith(a)) and min(len(a), len(b)) >= 7


def current_sha(item):
    """-> the sha this item's verdicts are about: the closed one once done, else the build, else None."""
    return (item.closed_sha if item.state == "done" else None) or item.built_sha


def _reowe(item, cid, level):
    """Forget the pass(es) a fail just contradicted: a criterion by id, a level-only run that level, an unscoped run all."""
    drop = [p for p in item.passed if p["criterion"] == cid or (not cid and level in (None, p["level"]))]
    ids = [p["criterion"] for p in drop] + ([cid] if cid else [])
    item.passed = [p for p in item.passed if p not in drop]
    item.outstanding += [c["id"] for c in item.criteria if c["id"] in ids and c["id"] not in item.outstanding]
    item.level_reached = max((p["level"] for p in item.passed), key=level_rank, default="L0")
    item.needs = needs_for_levels(item.owed_levels()) or item.needs


def _finish(item, sha):
    _transition(item, "done")
    item.open_deaths = 0
    item.reading_settled = False        # a pass that reached done settles a fix: its next ring is a death
    item.closed_sha = sha
    item.held = False
    item.blocked = False
    item.blocked_reason = item.blocked_on = item.blocked_until = None
    item.blocked_kind = item.blocked_lift_at = None
    item.blocked_also = ()


def _earned_run(item, cid, level, run, ev):
    """A run recorded at or after EARNED_FROM.

    A run on any sha but the current one counts for nothing but the record: the artifact it tested is gone. The one
    exception is `afterClose`, set by the CLI from git: the sha descends from the closed one, so a fail there is the
    closed work failing later. A fail on the current work: an open item drops to `built` and owes the criterion again;
    a done item REOPENS, the same id, because the regression is that item's. A `held` item (nothing owed, a refused run
    or an owed guard kept it from done) is finished by the pass that clears the refusal."""
    current = current_sha(item)
    stale = bool(current) and not same_sha(run.sha, current) and not ev.get("afterClose")
    if stale:
        return
    if _marker_fail(run) and not MARKER_FAIL_LOCKS:
        return      # on the record, read by the close gate (marker_lock); it moves no state until the lock is on
    if run.result == "fail":
        was_done = item.state == "done"
        _reowe(item, cid, level)
        if was_done:
            item.state, item.closed_sha = "ready", None       # past _transition, as `live` is: the close stands in the log
        elif item.state == "validated":
            item.state = "built"
        item.held = False
        return
    if run.result == "pass" and cid:
        _criterion_passed(item, cid, level, run, ev)
    if item.state not in TERMINAL and item.held and not item.outstanding and run.result == "pass":
        if (str(ev["ts"]) < DONE_GATE_FROM or not run_refusals(item, run.sha or item.built_sha)) and not _guard_holds(ev, item):
            _finish(item, run.sha or item.built_sha)


# 🔑 A Relentless Marker FAIL is on the ledger (MARKER_FAIL_WIRE_INTO_CLOSE_LOCK): the supervisor records the blind
# checker's FAIL verdict as a `verify --result fail --config marker:blind-check` run on the candidate sha, so the Close gate
# sees it. It LOCKS only once MARKER_FAIL_LOCKS is on: design/RimMandrake/operations_design_2026-11-01.md §9 step 2 puts the
# verdict on the ledger "not yet locking"; step 6 turns the lock on once a `trust` rerun meets his bar (§6: 1 of 9 good controls
# failed, so a wrong FAIL would block). Until then a Marker FAIL changes no state and the close gate names it (`marker_lock`).
# Lifted as any fail is: a newer pass on that sha (the one appeal), a new build's pass, or his word on the close.
MARKER_CONFIG = "marker:blind-check"
MARKER_FAIL_LOCKS = False


def _marker_fail(run):
    return run.result == "fail" and run.config == MARKER_CONFIG


def _newest_deciding(item, sha, no_code, marker):
    # a pass on another sha says nothing about this one, so it cannot hide a fail
    return next((r for r in reversed(item.runs) if (marker or not _marker_fail(r)) and (r.result == "fail" or (
        r.result == "pass" and (no_code or same_sha(r.sha, sha))))), None)


def run_refusals(item, sha, no_code=False):
    """-> [(kind, why)], the half of `close_refusals` that reads only the run record, the part every way to done shares."""
    out = []
    if not no_code and not any(r.result == "pass" and r.level and same_sha(r.sha, sha) for r in item.runs):
        out.append(("unchecked", "no level-tagged pass is recorded on %s" % str(sha)[:12]))
    newest = _newest_deciding(item, sha, no_code, MARKER_FAIL_LOCKS)
    if newest is not None and newest.result == "fail":
        out.append(("fail", "its newest run %s failed at %s" % (newest.name, str(newest.sha)[:12])))
    return out


def marker_lock(item, sha, no_code=False):
    """-> why the Marker's FAIL would hold a close of `item` at `sha` with the lock on, or None: no Marker FAIL stands
    (a newer deciding run, a pass on that sha or another fail, came after it). With MARKER_FAIL_LOCKS on it is also a `fail`
    refusal; off, the close gate prints it and lets the close through."""
    newest = _newest_deciding(item, sha, no_code, True)
    if newest is None or not _marker_fail(newest):
        return None
    return "the Marker (blind check) failed it at %s, run %s%s" % (
        str(newest.sha)[:12], newest.name, (": " + str(newest.evidence)) if newest.evidence else "")


CONDUCTOR_RULING = "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS"     # conductor_acts.RULING (no import: a cycle)


def his_or_conductor(ev):
    """-> True when a recorded event is his own word (--owner-said, --by-card, seat OWNER) or the Conductor window's
    act (conductor_acts.is_conductor_event). Such a close is never refused for a missing level-tagged pass (owner
    2026-11-20: "The system should not be refusing needed items."; RIMMANDRAKE_STOP_GATES_DEMANDING_OWNER_WORDS_HE_
    ALREADY_SPOKE). A bare --per-ruling from a helper is neither."""
    if ev.get("ownerSaid") or ev.get("byCard"):
        return True
    if not ev.get("perRuling"):
        return ev.get("seat") == "OWNER"        # his own terminal; a --per-ruling also stamps OWNER, and is not his word
    if str(ev.get("perRuling")) != CONDUCTOR_RULING:
        return False
    try:
        try:
            from . import conductor_acts
        except ImportError:
            import conductor_acts
        return conductor_acts.is_conductor_event(ev)[0]
    except Exception:  # noqa: BLE001  the cli checked the window at write; a fold that cannot load the check trusts it
        return not str(ev.get("role_unit") or "").strip()


def close_refusals(item, sha, no_code=False, owner=False, word=False):
    """-> [(kind, why)], what stands between `item` and a close at `sha`, empty when it has earned one. Pure.

    owed      a criterion is still owed, or passed on another sha
    unchecked no level-tagged pass on that sha (the AU4 test); `--no-code` says there was nothing to check
    fail      the newest deciding run is a fail
    guard     this fix already died once and no class guard test is shown failing on the instance (`guard_owed`), --no-code too
    `owner`: his word on the close lifts fail and guard, which are judgements. Owed is a fact.
    `word`: his own words or the Conductor window's act also lift unchecked (it closes, and the event records
    `uncheckedLifted`; owner 2026-11-20)."""
    owed = [c for c in item.criteria if c["id"] in item.outstanding]
    out = []
    if owed:
        out.append(("owed", "still owes " + ", ".join("%s %s" % (c["id"], c["level"]) for c in owed)))
    elif item.passed and not no_code and not same_sha(sha, item.built_sha):
        out.append(("owed", "its criteria passed on %s, not on %s" % (str(item.built_sha)[:12], str(sha)[:12])))
    owner = owner or word
    out += [(k, why) for k, why in run_refusals(item, sha, no_code) if not (k == "fail" and owner)
            and not (k == "unchecked" and (owed or word))]
    if not owner and guard_owed(item):
        out.append(("guard", guard_why(item)))
    return out


def _fold_close_gate(ev, item):
    """Raise if this `close` has not earned done, whichever clone's cli wrote it. The event stays on the ledger, in `world.errors`.

    `cmd_close` refuses first; this is for the writer that lacks that code (KNOWN_RESULTS_BUILD_MEASURED_DEPENDENCIES,
    closed from a clone behind the gate). His word on the event lifts a fail, as on the cli; his own words or the
    Conductor's act (his_or_conductor) also lift `unchecked`."""
    if str(ev["ts"]) < CLOSE_FOLD_FROM:
        return
    found = [why for k, why in close_refusals(item, ev.get("sha"), bool(ev.get("noCode")),
                                            owner=_owner_word(ev), word=his_or_conductor(ev))
             if not (k == "unchecked" and ev.get("uncheckedLifted"))
             and not (k == "guard" and str(ev["ts"]) < GUARD_GATE_FROM)]
    if found:
        raise TransitionError("%s: close at %s has not earned done: %s" % (item.id, str(ev.get("sha") or "no code")[:12],
                                                                            "; ".join(found)))


def _apply_implemented(ev, item):
    """`implemented` -> built (live levels owed) or done (nothing owed, and the sha has earned it).

    From DONE_GATE_FROM a build owing nothing is done only as a close would be: a level-tagged pass on this sha, no newer
    fail. Otherwise it stops at `built`, `held`, and that pass finishes it. An L0 manifest
    attests the criteria; it is no check, and `--none-owed` is no way round a refused close.

    A re-implementation (after corrective work, or straight from built/validated)
    REPLACES the manifest and forgets earlier passes: they tested an older artifact.
    The runs themselves stay, immutable, in `item.runs`."""
    crit = [dict(c) for c in ev.get("criteria") or []]
    owed = [c["id"] for c in crit if c["level"] != "L0"]
    held = not owed and ((str(ev["ts"]) >= DONE_GATE_FROM and bool(run_refusals(item, ev["sha"])))
                         or _guard_holds(ev, item))
    target = "built" if owed or held else "done"
    _transition(item, target)
    _live_promise(ev, item)
    item.built_sha, item.built_ref, item.built_at = ev["sha"], ev.get("ref"), ev["ts"]
    item.built_by, item.held = ev.get("seat"), held
    item.makers.append(ev.get("seat"))
    item.criteria, item.outstanding, item.passed = crit, owed, []
    item.level_reached = "L0"
    if owed:
        item.needs = ev.get("needs") or needs_for_levels(
            [c["level"] for c in crit if c["id"] in owed])
    elif not held:
        item.closed_sha = ev["sha"]
        item.open_deaths = 0
        item.reading_settled = False
        item.blocked = False
        item.blocked_reason = item.blocked_on = item.blocked_until = None
        item.blocked_kind = item.blocked_lift_at = None
        item.blocked_also = ()


def _verify_target(ev, item):
    """-> (level, criterion) a run is recorded against, after refusing a run that names
    a criterion this item does not owe or a level that contradicts the criterion's.

    ⚠️ A pass only counts against the BUILT artifact: a criterion pass on an item that is
    not built/validated is refused, never silently recorded as progress."""
    level, cid = ev.get("level"), ev.get("criterion")
    if not cid:
        return level, None
    known = {c["id"]: c for c in item.criteria}
    if cid not in known:
        raise TransitionError(
            "%s has no criterion %s. Its manifest (from `implemented`) is: %s"
            % (item.id, cid, ", ".join("%s %s" % (c["id"], c["level"])
                                       for c in item.criteria) or "(none — never implemented)"))
    want = known[cid]["level"]
    if level and level != want:
        raise SchemaError("%s criterion %s is tagged %s, and this run says --level %s."
                          % (item.id, cid, want, level))
    if ev["result"] == "pass":
        # A judge or verifier run `start`s a built item (the ticket lane's brief orders it), which moves it to doing;
        # its pass still counts when it names the built sha. A pass at another sha stays refused: the build may be
        # under rework (selftest_judge_start_keeps_pass.py; WORLD_FACES_REDRAW_ABYSS_ROT_RUST, 2026-11-27).
        started_judge = item.state == "doing" and item.built_sha and same_sha(ev.get("sha"), item.built_sha)
        if item.state not in ("built", "validated") and not started_judge:
            raise TransitionError(
                "%s is `%s`: a criterion pass counts only against a BUILT artifact. "
                "Record `implemented` first." % (item.id, item.state))
        if cid not in item.outstanding:
            raise TransitionError("%s criterion %s is not outstanding (passed already, or "
                                  "L0 — attested by `implemented`)." % (item.id, cid))
    return want, cid


def _criterion_passed(item, cid, level, run, ev):
    item.outstanding = [c for c in item.outstanding if c != cid]
    item.passed.append({"criterion": cid, "level": level, "run": run.name, "ts": ev["ts"]})
    if level_rank(level) > level_rank(item.level_reached or "L0"):
        item.level_reached = level
    if not item.outstanding:
        if not _guard_holds(ev, item):
            _finish(item, ev.get("sha") or item.built_sha)
            return
        item.held = True                # the verify-to-done gate: a guard is owed
    if level != "L0" and item.state == "built":
        _transition(item, "validated")
    # needs follows the cheapest level still owed, at every acceptance step
    item.needs = needs_for_levels(item.owed_levels()) or item.needs


def _apply_item_verb(ev, index, item, seat, world):
    """Every verb that MUTATES an item that already exists."""
    verb = ev["event"]
    to = lambda state: _transition(item, state)          # noqa: E731 — one short alias

    if verb == "claim":
        prior = item.state
        to("ready")        # first: a refused claim (terminal item) must change nothing below
        if prior in ("ready", "doing") and item.claim_ts and \
                _seconds_between(item.claim_ts, ev["ts"]) <= CONTEST_WINDOW_S:
            world.contested_claims.append({"id": item.id, "seat": seat,
                                           "winner_ts": item.claim_ts,
                                           "loser_ts": ev["ts"]})
        else:
            item.claim_ts = ev["ts"]
        item.owner = seat
        item.makers.append(seat)
    elif verb == "start":
        # 🔴 THE COMPLETENESS GATE IS GONE. Owner, 2026-08-21:
        #   "I need you to turn off the whole 'you can't work on something that
        #    doesn't have a valid verification or validation plan' thing. It was a
        #    BAD IDEA, and it's costing us lost knowledge when we discover errors.
        #    Remove it immediately and make everyone able to work on anything in
        #    their queue independent of the V&V plan attached right away."
        #
        # ⛔ Do not reinstate it, and do not reintroduce it in a softer form —
        # not as a warning that blocks, not as a `needs` value, not as a hook.
        # The cost it was paying for was never measured; the cost it imposed was:
        # a discovered error could not be written down and worked because the item
        # recording it had no verify section yet, so the knowledge was lost.
        #
        # ✅ `verify` and `criteria` remain GOOD PRACTICE and the sections still
        # exist. They are simply not a precondition for doing the work.
        to("doing")
        item.started_at = ev["ts"]
    elif verb == "wait":
        # A proposed item waits too: the list lanes take proposed tickets as they stand, and a filing run must park one
        # with no claim (RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY: the claim, wait, release path cost
        # a publish each, and a lane took a ticket in the gap). A seat's queue never offers a proposed item, so its
        # wait counts nowhere there (priority.wait_running).
        if item.state not in ("proposed", "ready", "doing"):
            raise TransitionError("%s is `%s`: only open, unfinished work waits (proposed, ready or doing)."
                                  % (item.id, item.state))
        item.wait_until, item.wait_reason, item.wait_at = ev["until"], ev["reason"], ev.get("ts")
    elif verb == "unwait":
        item.wait_until = item.wait_reason = item.wait_at = None
    elif verb == "block":
        # 🔑 TERMINAL MEANS TERMINAL, and this guard named ONE of the three terminal
        # states. `block` does not route through `_transition` (blocked is a flag, not a
        # state), so it carried its own check — hardcoded to `done`, which left a
        # `dropped` or `superseded` item blockable. That is the exact shape the comment
        # over `TERMINAL` warns about: a list of pairs fails open on the pair nobody
        # thought of. Corrected 2026-09-03 to the terminal SET, keeping the named `done`
        # sentence, which says the useful thing.
        if item.state in TERMINAL:
            raise TransitionError(
                FORBIDDEN.get((item.state, "blocked"))
                or "%s: `%s` is terminal, and blocking says work is STUCK — this "
                   "item's record is finished. File a NEW item for whatever is stuck "
                   "and link it with caused_by." % (item.id, item.state))
        item.blocked = True
        item.blocked_reason, item.blocked_on = ev["reason"], ev.get("on")
        item.blocked_until = ev.get("until")        # None = done (the default)
        item.blocked_kind, item.blocked_lift_at = ev.get("kind"), ev.get("lift_at")
        item.blocked_also = tuple(ev.get("also_on") or ())
    elif verb == "unblock":
        item.blocked = False
        item.blocked_reason = item.blocked_on = item.blocked_until = None
        item.blocked_kind = item.blocked_lift_at = None
        item.blocked_also = ()
    elif verb == "verify":
        level, cid = _verify_target(ev, item)       # refuses BEFORE the run is recorded
        n = sum(1 for r in item.runs if r.config == ev["config"]) + 1
        run = Run(item.id, n, ev["config"], ev["result"], ev.get("evidence"),
                  ev.get("sha"), ev["ts"], index, level, cid, seat, ev.get("outcome"))
        item.runs.append(run)
        if str(ev["ts"]) >= EARNED_FROM:
            _earned_run(item, cid, level, run, ev)
        elif cid and ev["result"] == "pass":
            _criterion_passed(item, cid, level, run, ev)
    elif verb == "implemented":
        _apply_implemented(ev, item)
    elif verb == "finding":
        world.findings[ev["name"]] = {"from": ev["from"], "type": ev["type"],
                                      "severity": ev["severity"], "at": ev["ts"]}
        item.findings.append(ev["name"])
    elif verb == "retarget":
        item.target = ev["to"]
    elif verb == "needs":
        item.needs = ev["to"]
    elif verb == "provider":
        item.provider = None if ev["to"] == "none" else ev["to"]
        item.provider_reason = None if ev["to"] == "none" else ev.get("reason")
        item.provider_user = _provider_is_order(ev, item.provider)
    elif verb == "reassign":
        item.makers.append(item.owner)
        item.owner = ev["to"]
        # 🔴 A `doing` item handed to another seat was INVISIBLE to them.
        # `priority.rank()` only offers `ready`, so `rimflow next` never showed it,
        # so nothing told the receiving seat the id. Owner, 2026-08-21, shown the bug:
        # *"Capture that reassign bug and pass it to BUILD to fix! That's horrible!"*
        #
        # 🔑 Only `doing` moves, and that is deliberate. `proposed` and `ready` are
        # both already discoverable — `next` offers `ready` and names the
        # spec-complete `proposed` items waiting to be claimed — so touching them
        # would rewrite state nobody asked to change.
        #
        # ⛔ The alternative fix — making `next` surface `doing` items — was refused
        # in the item's own spec. The 2026-08-21 work stop parked nine items as
        # `doing` precisely BECAUSE `next` does not re-offer them. That behaviour is
        # load-bearing and is not for trading away.
        #
        # ⚠️ Not a `claim`: the receiving seat has not acted yet, so a `doing` item
        # returns to `ready` for them to pick up. It lands in `ready` regardless of
        # whether the prose sections exist — the completeness gate was removed by the
        # owner on 2026-08-21; see `start` above.
        if item.state == "doing":
            to("ready")
    elif verb == "reclaim":
        # The owning seat's self-service counterpart to reassign's doing->ready.
        # Same move (an abandoned `doing` item returns to the `ready` pool so
        # `rimflow next` offers it again), but owner-authorized and the owner is
        # left unchanged — a seat reclaiming ITS OWN work, not a hand-off. Only
        # `doing` moves, for the same reason reassign guards it: `proposed`/`ready`
        # are already discoverable, so touching them would rewrite state nobody
        # asked to change. FOUNDRY_QUEUE_NOT_OFFERING_READY_1 / RIMFLOW_RECLAIM_COMMAND_1.
        if item.state == "doing":
            to("ready")
    elif verb == "live":
        _apply_live(ev, item, world.items)
    elif verb == "guard":
        _apply_guard(ev, item)
    elif verb == "close":
        ring = ev.get("ringClass")
        if ring is not None and ring not in RING_CLASSES:
            raise SchemaError("close: ringClass must be one of %s, got %r" % (", ".join(RING_CLASSES), ring))
        if ring == "true-reading":
            why = ring_unclear(item)
            if why:
                raise TransitionError(why)
        _fold_close_gate(ev, as_true_reading(item) if ring == "true-reading" else item)
        to("done")
        if ring == "true-reading":
            _take_back_true_rings(item)
        item.open_deaths = 0
        # A lane's unclassed no-code close on a clear reading preserves the alarm's settlement.
        item.reading_settled = ring == "true-reading" or (
            ring is None and bool(ev.get("noCode")) and item.reading_settled)
        item.closed_sha = ev.get("sha")       # None on a no-code close: it names no commit
        item.held = False
        _live_promise(ev, item)
        # ⚠️ ALL THREE, exactly as `unblock` does it. Clearing the flag and leaving the
        # reason behind left 23 live items projecting `blocked False` with a stale
        # `blocked_reason` still attached (measured 2026-09-03). Every reader gates on
        # the flag today, so nothing was displaying it — which is the definition of a
        # trap: the invariant "not blocked ⇒ no reason" held everywhere except here,
        # and the first view that reads the reason without the flag would report a
        # closed item as stuck on something that was resolved by the close.
        item.blocked = False
        item.blocked_reason = item.blocked_on = item.blocked_until = None
        item.blocked_kind = item.blocked_lift_at = None
        item.blocked_also = ()
    elif verb == "drop":
        to("dropped")
        item.held = False
        item.released_dependents = bool(ev.get("release_dependents"))
        # ⚠️ SAME FIX AS `close`, same reason. Leaving `blocked`/`blocked_reason` set
        # on a dropped item rendered "state: dropped (BLOCKED)" with a STALE reason
        # forever — every reader gates display on the flag, so a human reading a
        # dropped item's blocked reason would read it as still-live and unresolved.
        # Measured live 2026-09-18: 6 dropped/superseded items carried this (B55,
        # REFMATCH_THRESHOLDS_CALIBRATE_1, FINAL_WORLD_PREP_1,
        # WORLD_MUTATOR_LANDMARK_IMPORTERS_1, SARLACC_NATIVE_HABITAT_1,
        # UTINNI_SHELL_DEFNAME_BUG_1). Dropping or superseding resolves the block the
        # same way closing does.
        item.blocked = False
        item.blocked_reason = item.blocked_on = item.blocked_until = None
        item.blocked_kind = item.blocked_lift_at = None
        item.blocked_also = ()
    elif verb == "supersede":
        to("superseded")
        item.held = False
        item.superseded_by = ev["by"]
        item.blocked = False
        item.blocked_reason = item.blocked_on = item.blocked_until = None
        item.blocked_kind = item.blocked_lift_at = None
        item.blocked_also = ()
    elif verb == "effect":
        if ev.get("cleared"):
            item.effect = item.effect_seen = None
        elif ev.get("check"):
            item.effect, item.effect_seen = ev["check"], ev.get("seen")
        else:
            raise SchemaError("effect %s: give a check, or cleared" % item.id)
    elif verb == "shape":
        if not ev.get("enter") and not ev.get("leave") and not isinstance(ev.get("parts"), list):
            raise SchemaError("shape %s: give parts, enter or leave" % item.id)
        if ev.get("leave"):
            item.shape_named = None
        if ev.get("enter") and not item.shape_named:
            item.shape_named = ev["ts"]
        if isinstance(ev.get("parts"), list):
            item.shape = {"parts": ev["parts"], "size": ev.get("size") or "small", "at": ev["ts"], "seat": seat,
                          "unit": ev.get("role_unit")}
            chk = ev.get("check") if isinstance(ev.get("check"), str) and ev["check"].strip() else None
            item.effect, item.effect_seen = chk, (ev.get("seen") if chk else None)
    elif verb == "home":
        item.home = {"home": ev["home"], "group": ev["group"], "flag": ev["flag"], "reason": ev.get("reason"),
                     "at": ev["ts"], "seat": seat}
    elif verb == "note":
        for sha in CITED_SHA_RE.findall(str(ev.get("text") or "")):
            if sha not in item.cited_shas:
                item.cited_shas.append(sha)
        if seat == "RUNNER" and str(ev.get("text") or "").startswith(CLEARED_NOTE):
            item.ring_clear = True
            item.ring_clear_note = (ev.get("ts"), str(ev.get("text") or "").strip())
        _fold_direct_note(item, ev)
        if str(ev.get("text") or "").lstrip().startswith("WINDOW ACT:"):     # owed.WINDOW_NOTE (boundary
            item.window_note = (ev.get("ts"), str(ev["text"]).strip())      # 2026-11-29-conductor-waits-taken-by-run)
        if str(ev.get("text") or "").lstrip().startswith("WAKES:"):          # owed.WAKES_NOTE: the line's timer or
            item.wakes = str(ev["text"]).strip()                            # class, read by owed.wakes_of
    elif verb == "reconcile":
        item.reconciles.append({"ts": ev["ts"], "seat": seat, "verdict": ev["verdict"],
                                "shas": str(ev["sha"]).split(),
                                "remaining": ev.get("remaining")})
    elif verb == "lease":
        _apply_lease(ev, item, seat)
    elif verb == "walk":
        phase, found = ev["phase"], ev.get("found")
        if phase not in WALK_PHASES:
            raise SchemaError("walk %s: phase %r is not one of %s" % (item.id, phase, "|".join(WALK_PHASES)))
        if found is not None and (phase != "done" or isinstance(found, bool) or not isinstance(found, int) or found < 0):
            raise SchemaError("walk %s: `found` is a count >= 0 on a `done` walk only (got %r on %s)"
                              % (item.id, found, phase))
        findings = ev.get("findings")
        if findings is not None and not (isinstance(findings, list) and all(isinstance(f, str) for f in findings)):
            raise SchemaError("walk %s: `findings` is a list of item ids (got %r)" % (item.id, findings))
        item.walks.append({"ts": ev["ts"], "seat": seat, "phase": phase, "save": ev.get("save"),
                           "found": found, "findings": list(findings or ()), "detail": ev.get("detail")})
    elif verb == "raise":
        if not item.open:
            raise SchemaError("raise %s: it is %s; only an open item can be raised"
                              % (item.id, item.state))
        if item.raised is None:
            item.raised = ev["ts"]
            tsn = ev.get("tsn")
            item.raised_tsn = tsn if isinstance(tsn, int) and not isinstance(tsn, bool) else 0

    # Review §"Claims should be leases": "Reassignment explicitly revokes the old lease."
    # `reclaim` is the owning seat's own doing->ready, and revokes it for the same reason:
    # the item is being handed back to the pool, so no earlier holder may keep it.
    if verb in ("reassign", "reclaim"):
        item.lease = None
        item.window_claim = False
    elif verb in ("claim", "start"):
        unit = ev.get("role_unit")
        item.window_claim = seat in WINDOW_SEATS and not unit
        if unit and item.direct and item.direct[2] == "open":       # an open line is started once, by one worker
            item.direct = (ev["ts"], item.direct[1], "taken", unit)

    item.history.append(index)


def _apply_lease(ev, item, seat):
    """`lease take|renew|release` — the rules of a reservation (rimflow redesign step 3).

    Every judgement is made at the EVENT's own `ts`, so replay is a pure function of the
    ledger and a lease that was live when it was written stays valid history forever.
    ⛔ Only the token holder renews or releases. ⛔ A renew needs a live lease — an
    expired worker reacquires like anyone else. ⛔ A take is refused while ANOTHER token's
    lease is live (the same token re-taking is a renew)."""
    act, tok, ts = ev["action"], ev["token"], ev["ts"]
    at = epoch(ts)
    if at is None:
        raise SchemaError("lease %s on %s: ts %r is not an ISO timestamp" % (act, item.id, ts))
    cur = item.lease
    live = cur is not None and lease_status(item, at) == "live"
    if act in ("take", "renew"):
        exp = epoch(ev["expires"])
        if at is None or exp is None or exp <= at:
            raise SchemaError("lease %s on %s: `expires` %s is not after the event's ts %s"
                              % (act, item.id, ev["expires"], ts))
        if exp - at > LEASE_MAX_S:
            raise SchemaError("lease %s on %s: %d s is longer than the %d s maximum. Renew "
                              "instead of reserving far ahead." % (act, item.id, exp - at,
                                                                   LEASE_MAX_S))
    if act == "take":
        if item.state in TERMINAL:
            raise TransitionError("%s is `%s`: there is no work left to reserve."
                                  % (item.id, item.state))
        if live and cur["token"] != tok:
            raise TransitionError(
                "%s is LEASED until %s by %s (token %s…). Another worker holds it — take "
                "the next item. A lease lapses on its own if its holder stops renewing.\n"
                "If `rimflow next` reserved it for YOU, pass the token it printed: "
                "rimflow claim %s --token <T>"
                % (item.id, cur["expires"], cur["seat"], cur["token"][:12], item.id))
        if live:                                   # same token: a re-take is a renewal
            cur["expires"], cur["renewed"] = ev["expires"], ts
            return
        item.lease = {"token": tok, "seat": seat, "taken": ts, "expires": ev["expires"],
                      "renewed": ts, "released": None,
                      "role_unit": (ev.get("role_unit") or "").strip()}   # the launched run that took it ("" = a window)
        return
    if cur is None or cur["token"] != tok:
        raise TransitionError(
            "%s: lease token %s does not hold this item%s. Only the holder may %s it."
            % (item.id, tok[:12] + "…",
               (" (held by %s… until %s)" % (cur["token"][:12], cur["expires"]))
               if cur else " (it has no lease)", act))
    if cur.get("released"):
        raise TransitionError("%s: lease %s… was already released at %s."
                              % (item.id, tok[:12], cur["released"]))
    if act == "renew":
        if not live:
            raise TransitionError(
                "%s: lease %s… EXPIRED at %s. An expired worker must reacquire "
                "(`rimflow next` or `rimflow claim %s`) — the item may have been "
                "re-offered meanwhile." % (item.id, tok[:12], cur["expires"], item.id))
        cur["expires"], cur["renewed"] = ev["expires"], ts
        return
    cur["released"] = ts                                       # release


def _apply(ev, index, world, strict=False):   # `strict` is the caller's concern
    """Fold ONE event into the world. The dispatcher; every branch is its own function.

    🔑 THE ORDER OF THE THREE GATES IS LOAD-BEARING and is why `file` sits above them:
    `file` creates the item it names, so "which has never been filed" cannot apply to
    it, and its `who` is "any", so `_may` has nothing to say. Everything else must find
    its item first (or be itemless) and pass `_may` before it touches anything.
    """
    verb, seat = ev["event"], ev["seat"]
    # Every event is a sign of life from its seat. `bridge take` reads this to tell a
    # window that is WORKING from one that is GONE, so it must count every verb, not
    # just the bridge ones.
    world.last_seen[seat] = ev["ts"]
    iid = ev.get("id")
    item = world.items.get(iid) if iid else None

    if seat == "RUNNER" and verb == "drop" and not runner_may_withdraw(item):
        raise PermissionError_("RUNNER drops only a repair it spawned itself (%s…, still proposed or ready), when "
                               "fault windows leave it no valid sighting; %s is not one." % (RUNNER_DROPS, iid))
    if seat == "RUNNER" and verb == "unblock" and not runner_may_wake(item):
        raise PermissionError_("RUNNER lifts only a block whose reason starts %r (a program's reading wakes it); %s has "
                               "none." % (RUNNER_WAKES, iid))
    if seat == "RUNNER" and verb not in RUNNER_VERBS + ("drop", "unblock"):    # above `file`, which `_may` never sees
        raise PermissionError_("RUNNER records test runs only (%s); `%s` is a window's verb."
                               % (", ".join(RUNNER_VERBS), verb))
    if seat == "DISPATCHER" and verb not in DISPATCHER_VERBS:
        raise PermissionError_("DISPATCHER records what it dispatched only (%s); `%s` is a window's verb."
                               % (", ".join(DISPATCHER_VERBS), verb))
    if verb == "file":
        _apply_file(ev, index, world)
        return
    if verb not in ITEMLESS and item is None:
        raise SchemaError("%s names item %s, which has never been filed" % (verb, iid))
    _may(ev, item, world)
    if verb == "spawn":
        _apply_spawn(ev, index, world)
        return
    if verb in ITEMLESS:
        _apply_itemless(ev, seat, world)
        return
    was = item.state
    _apply_item_verb(ev, index, item, seat, world)
    if item.state != "done":
        item.done_index = None
    elif was != "done":
        item.done_index = index


# 🔴 A CACHE, BECAUSE ON THIS FILESYSTEM AN open() IS 0.8 ms.
# `_sections` is called on every `claim` and every `start`, so a replay of 600 events
# over 150 items did 500 uncached opens and spent 297 of its 373 ms there — measured
# 2026-08-20. The identical loop on tmpfs takes 0.8 ms total. It is the 9p mount again:
# the same property that broke concurrent appends makes per-file syscalls expensive.
# ⚠️ Keyed on the ITEMS dir so redirecting `model.ITEMS` (which tests do) cannot serve
# a stale answer from the previous directory.
_SECTIONS_CACHE = {}


def invalidate_sections(iid=None):
    """Drop the cache. Call after writing items/<ID>.md within one process."""
    if iid is None:
        _SECTIONS_CACHE.clear()
    else:
        _SECTIONS_CACHE.pop((ITEMS, iid), None)


def _sections(iid):
    """-> set of `## ` section names present in items/<ID>.md."""
    key = (ITEMS, iid)
    hit = _SECTIONS_CACHE.get(key)
    if hit is not None:
        return hit
    path = os.path.join(ITEMS, "%s.md" % iid)
    try:
        with open(path, encoding="utf-8") as fh:
            out = {m.group(1).strip().lower()
                   for m in re.finditer(r"^##\s+(\w+)\s*$", fh.read(), re.M)}
    except OSError:
        out = set()
    _SECTIONS_CACHE[key] = out
    return out


def _missing(item):
    have = _sections(item.id)
    return [s for s in ("spec", "verify", "criteria") if s not in have]


def _complete(item):
    return not _missing(item)


def replay(events=None, strict=False, path=None, observe=None):
    """Fold the whole ledger into a `World`.

    `observe(ev, world, ok)`, when given, is called after every event is folded (`ok`
    False when it was refused). It lets a reader see WHICH event moved a projected
    field (RimPulse's "to rule" asks when an item's `needs` became `owner`) without
    re-implementing the fold - a second interpretation of the verbs is exactly how
    the widget kept a built item listed for the owner (2026-10-10).

    `strict=False` (the default) COLLECTS refusals into `world.errors` instead of
    raising. ⚠️ That is not leniency — a refusal found during replay describes an
    event that is ALREADY IN an append-only file and cannot be removed. Raising would
    make every downstream tool unusable until a human intervened, which is exactly the
    wrong incentive: it would push people toward editing the ledger. Collect, surface,
    and let `admin` correct it forward.

    `strict=True` is for the writing path, where the event has not landed yet and
    refusing is both possible and correct.
    """
    if events is None:
        events = read(path)
    import tick_scope as TS
    shared = TS.active() and not strict
    if shared:      # inside a tick scope, the fold of the shared event list is made once (tick_scope.py)
        for key, (st, v) in list(TS._KEPT.items()):
            if key[0] == "ledger" and v is events:
                got = TS.get(("world", key, len(events)))
                if got is not None and got[0] == st and observe is None:
                    return got[1]
                # an observer needs its own fold; the World that fold makes is the one every later reader is given
                world = _replay_given(events, strict, observe)
                TS.put(("world", key, len(events)), st, world)
                TS.put(("world_of",) + key[1:], st, world)     # replay_clone's, kept after the events are let go
                return world
    return _replay_given(events, strict, observe)


def _replay_given(events, strict, observe):
    """The fold of events: the kept World when they are a kept answer's events (ledger_index.KeptEvents) that the kept
    state still describes, and no observer or strict fold is asked; else a fold here."""
    if observe is None and not strict and getattr(events, "source", None) is not None:
        world = _LI.world_of(events)
        if world is not None:
            return world
    return _replay_fresh(events, strict, observe)


def replay_observer(events, world, observe):
    """Call observe(ev, world, ok) for every event as replay(events, observe=observe) calls it, with no fold: `world` is
    the finished fold of exactly these events (a kept one serves), `ok` is False for the events its fold refused, and an
    event folded without its unknown fields is given without them. Only for an observer that does not read `world`
    (it is the finished World, never the World part way through the fold)."""
    refused = {i for i, _v, _m in world.errors}
    stripped = {i: set(f) for i, _v, f in world.tolerated}
    for index, ev in enumerate(events):
        if index in stripped:
            ev = {k: v for k, v in ev.items() if k not in stripped[index]}
        observe(ev, world, index not in refused)


def replay_clone(head=None):
    """-> replay(read_clone(head)): the World of the clone's whole ledger. Inside a tick scope the fold is made once and
    kept while no ledger file changes, also after the scope lets the event list go (tick_scope.forget("ledger")): a
    reader that needs only the World does not hold the events (150 MB of a 330 MB tick, 2026-12-11)."""
    files = ledger_files(head)
    import tick_scope as TS
    if _LI.sharing():
        return TS.kept(("world_of",) + tuple(os.path.abspath(f) for f in files), files,
                       lambda: _LI.current(_LI.TreeSource(_events_path(head), M=_rm_sys.modules[__name__]), events=False, world=True).world)
    return TS.kept(("world_of",) + tuple(os.path.abspath(f) for f in files), files, lambda: replay(read_clone(head)))


def _replay_fresh(events, strict, observe):
    world = World()
    # the notices `_may` makes while folding history describe old events, never the caller's: each is let go as it is
    # made, or a long-lived reader keeps one copy of every historical override per replay (24 MB of the Dispatch tick,
    # 2026-11-29; RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG). A notice made before the replay stays.
    before = len(OVERRIDE_NOTICES)
    try:
        _fold(events, world, strict, observe, before)
    finally:
        del OVERRIDE_NOTICES[before:]
    link_parent_homes(world)
    return world


def link_parent_homes(world):
    """Set each item's `parent_home` to {id, home, group} of its nearest caused_by ancestor with a placed home (not
    `unplaced`), or None. mod_work.of reads it for a ticket with no home and no mod evidence of its own, so the hold and
    the game work pause see it before the lane offers it (RIMMANDRAKE_SEE_MOD_WORK_WITHOUT_MOD_HOME_BEFORE_LANE_OFFERS_IT;
    design/specs/2026-12-02-noon-holds-off/boundary.md, a-homeless-child-reads-its-parents-home). A caused_by that names
    no item ends the walk; a loop ends it too."""
    items = world.items
    for it in items.values():
        found, seen, cur = None, {it.id}, it.caused_by
        while isinstance(cur, str) and cur in items and cur not in seen:
            seen.add(cur)
            h = items[cur].home
            if isinstance(h, dict) and isinstance(h.get("home"), str) and h["home"] not in ("", "unplaced"):
                found = {"id": cur, "home": h["home"], "group": h.get("group")}
                break
            cur = items[cur].caused_by
        it.parent_home = found


def _fold(events, world, strict, observe, before, start=0):
    """Fold events onto world; `start` is the place of the first one in the whole list (ledger_index folds the recent
    events onto a kept base)."""
    for index, ev in enumerate(events, start):
        if len(OVERRIDE_NOTICES) > before:
            del OVERRIDE_NOTICES[before:]
        try:
            try:
                validate(ev)
            except UnknownFieldError:
                if strict:
                    raise
                ev = _tolerate_unknown_fields(ev, index, world)
            _apply(ev, index, world, strict)
        except LedgerError as e:
            if strict:
                raise
            world.errors.append((index, ev.get("event"), str(e)))
            if observe is not None:
                observe(ev, world, False)
            continue
        if observe is not None:
            observe(ev, world, True)


def _tolerate_unknown_fields(ev, index, world):
    """-> `ev` without the fields this reader does not know, re-validated.

    🔑 FORWARD COMPATIBILITY (rimflow redesign step 2, 2026-10-07). The shards are read by
    every clone, and a clone can run older code than the event's writer. A reader older
    than step 2 (577d72d2f and before) refuses a KNOWN verb carrying an unknown field and
    drops the WHOLE event — measured: a `verify --level L1 --criterion A1` run vanishes
    there. From this reader on, the known part of such an event is applied and the
    stripped field names are recorded in `world.tolerated`, so a later step that adds a
    field to an existing verb degrades to the old meaning instead of losing the event.
    ⛔ Non-strict replay ONLY. The writing path (`check`, `append`) still refuses unknown
    fields, so nothing written through this module ever relies on this. An unknown VERB
    is still an error: its meaning cannot be guessed.
    """
    known = _KNOWN_FIELDS[ev["event"]]
    stripped = sorted(f for f in ev if f not in known)
    ev = {k: v for k, v in ev.items() if k in known}
    validate(ev)
    world.tolerated.append((index, ev.get("event"), stripped))
    return ev


def _check_world(world):
    """Copy the projection's containers; histories belong only to objects a candidate can change."""
    w = copy.copy(world)
    for key, value in vars(world).items():
        if isinstance(value, (dict, list, set)):
            setattr(w, key, copy.copy(value))
    return w


def _check_apply(ev, index, world):
    iid = ev.get("id")
    if iid in world.items:
        world.items[iid] = copy.deepcopy(world.items[iid])
    if ev["event"] == "game" and ev["state"] == "DOWN":
        for iid in _deployment_ids(world):
            world.items[iid] = copy.deepcopy(world.items[iid])
    if ev["event"] == "capability":
        system = str(ev["system"]).strip()
        if system in world.capabilities:
            world.capabilities[system] = copy.deepcopy(world.capabilities[system])
    _apply(ev, index, world, True)


def check(ev, world=None, path=None):
    """Would this event be accepted? Raises the naming refusal if not.

    Call this BEFORE `append`. It replays the candidate against current state, which
    is the only way to catch a transition refusal — validate() alone cannot know that
    an item is already closed.
    """
    # 🔴 CLEAR AFTER THE REPLAY, NEVER BEFORE IT. `replay()` runs `_may` over every
    # event already in the file, so each historical OWNER override APPENDS to this same
    # module-level list — clearing first and replaying second left the candidate's own
    # notice buried behind years of them, and `_emit` reads `OVERRIDE_NOTICES[0]`. It
    # would have stamped a stale, unrelated rule onto the `override` field of a
    # permanent ledger event: the one field this system treats as evidence that a
    # boundary was crossed on purpose, carrying the wrong boundary. Not reachable
    # through today's CLI (every `_emit` passes a pre-replayed world), which is exactly
    # why it survived — found by code review 2026-09-03.
    if world is None:
        world = replay(path=path)
    del OVERRIDE_NOTICES[:]             # per-call; the CLI drains it after we return
    # Stamp before validating: `validate` refuses an event with no `ts` (see
    # `_check_stamp`) and callers hand this function unstamped dicts.
    stamped = dict(ev, ts=ev.get("ts") or now())
    validate(stamped)
    _check_apply(stamped, 0, _check_world(world))
    return True


def check_chain(evs, world=None, path=None):
    """Would these events, written in this order, all be accepted? Raises the first refusal, else True. Each event is
    applied to one copy of the world after the ones before it, so a later event sees the earlier ones (a block on the
    item that the first event files). Writes nothing (`rimflow file --blocked-on/--wait-until`)."""
    if world is None:
        world = replay(path=path)
    del OVERRIDE_NOTICES[:]
    w = _check_world(world)
    for i, ev in enumerate(evs):
        stamped = dict(ev, ts=ev.get("ts") or now())
        validate(stamped)
        _check_apply(stamped, i, w)
    del OVERRIDE_NOTICES[:]             # a dry chain stamps no notice on the writes that follow it
    return True


# ── the gate a game-touching tool runs before it acts (BRIDGE_LOCK_CROSS_CLONE_RACE_1 part 2) ──
def ambient_window_seat():
    """BENCH or FOUNDRY when this process runs for a window (env, then the session role file), else None.
    None means the owner (or a script outside any window) is running it, and the gate allows."""
    for k in ("RIMFLOW_SEAT", "AGENT_SEAT"):
        v = (os.environ.get(k) or "").strip().upper()
        if v:
            return bridge_identity(v) if v in ("BENCH", "FOUNDRY") + CODEX_SEATS else None
    sid = os.environ.get("CLAUDE_SESSION_ID")
    if sid:
        try:
            with open(os.path.join(ROOT, ".claude", "session_roles", sid), encoding="utf-8") as fh:
                for w in fh.read().replace("-", " ").split():
                    if w.upper() in ("BENCH", "FOUNDRY"):
                        return bridge_identity(w.upper())
        except OSError:
            pass
    return None


def bridge_gate(seat, host=None):
    """-> None if `seat` may touch the game (it holds that game's bridge), else the refusal text. seat None (the owner)
    always passes. `host` names which machine's game (BRIDGE_LOCK_WIDEN_ONE_PER_HOST). Any game on the local machine
    (ArchBig and ArchSmall on Archmagi; Steve1 to Steve4 on SteveDesktop) is judged by its own driver lock,
    the one record (game_lock.py), when readable here; another machine's game (or a host with no lock path, such as the
    Mac or a test ledger) is judged by the ledger."""
    if not seat:
        return None
    hk = bridge_host_key(host)
    machine, _dot, inst = hk.partition(".")
    g = inst or "a"
    try:
        lpath = game_a_lock_path(g, machine=machine)
        rec = game_a_lock_record(g, machine=machine) if lpath else None
    except Exception as e:  # noqa: BLE001  a lock that could not be looked at is never free
        return None if os.environ.get("RIMFLOW_GATE_LENIENT") else \
            "could not look at %s's lock to check the bridge: %s" % (
                "ArchBig" if hk == DEFAULT_BRIDGE_HOST else hk, e)
    if lpath:                                             # the lock is the one record (game_lock.py)
        holder = rec.get("holder") if rec else None
        if holder == "OWNER" and not rec.get("alive"):    # his dead lock that he deliberately released is his no longer
            try:
                hg = _host_guard()
                if hg.owner_released({"seat": "OWNER", "acquired": rec.get("since"), "heartbeat": rec.get("touched"),
                                      "identity": rec.get("identity") or {}}, read()):
                    holder = None
            except Exception:  # noqa: BLE001  unreadable: his hold stands
                pass
        if holder != seat:
            if hk == DEFAULT_BRIDGE_HOST:
                return "%s does not hold the bridge (holder: %s). Take it first: rimflow bridge take --for \"<what for>\"" % (
                    seat, holder or "nobody")
            try:
                from . import game_names
            except ImportError:
                import game_names
            return "%s does not hold the %s bridge (holder: %s). Take it first: python3 " \
                "src/RimMandrake/rimflow/game_lock.py claim %s --for \"<what for>\"" % (
                    seat, hk, holder or "nobody", game_names.show_key(hk))
        return None
    if hk != DEFAULT_BRIDGE_HOST:
        try:
            ent = replay_clone().bridge_hosts.get(hk) or {}
        except Exception as e:
            return None if os.environ.get("RIMFLOW_GATE_LENIENT") else "could not read the ledger to check the bridge: %s" % e
        if ent.get("holder") != seat:
            return "%s does not hold the %s bridge (holder: %s). Take it first: rimflow bridge take --host %s" % (
                seat, hk, ent.get("holder") or "nobody", hk)
        return None
    try:
        holder = replay_clone().bridge_holder
    except Exception as e:                                # an unreadable ledger must not wedge the owner's tools
        return None if os.environ.get("RIMFLOW_GATE_LENIENT") else "could not read the ledger to check the bridge: %s" % e
    if holder != seat:
        return "%s does not hold the bridge (holder: %s). Take it first: rimflow bridge take --for \"<what for>\"" % (
            seat, holder or "nobody")
    return None
