"""
Selftest: handoff.py's gates fire when they should, and only then.

Both bugs proven here were live in the first draft of that script, and both
made the gate USELESS rather than wrong-looking — which is the dangerous kind:

  1. `previous_handoff()` picked the newest handoff ON DISK. The file being
     written is uncommitted, so it selected itself, the window start became
     "now", and the doing-scope silently vanished — the gate then listed 47
     items from three sessions back, which a seat learns to scroll past.
  2. The doing-check had no window at all, so every item this seat had ever
     started and not closed was a "problem". A gate that fires every time is
     a gate nobody reads.

So the assertions here are mostly about the gate being SILENT when it should
be, which is the property that was broken and the one a passing-looking test
would miss.
"""

import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# The seat is pinned: the handoff-selection checks read the repo's real handoffs, and only BENCH is sure to have them.
# Run from a worker seat with none (CLAUDE_ARCHMAGI_OFFLINE3, 2026-11-11) they failed on the window, not the code.
os.environ["RIMFLOW_SEAT"] = "BENCH"

import handoff  # noqa: E402

fails = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        fails.append(what)


print("handoff: the judgement sections cannot be quietly dropped")
check(len(handoff.JUDGEMENT_SECTIONS) >= 4,
      "at least four sections a script cannot write (%d)"
      % len(handoff.JUDGEMENT_SECTIONS))
check(all(t and p for t, p in handoff.JUDGEMENT_SECTIONS),
      "every section carries both a title and a prompt")
check(handoff.TODO in ("<<< WRITE THIS >>>",),
      "the unfilled marker is the loud one the doc promises")

print("handoff: todo_scan enforces the audited content contract")


def _doc(half_done="- `AN_ITEM_1` — parked at step 2; NEXT: run the probe",
         traps="- a tool lied about a count (filed: lessons)",
         extra=""):
    """A template-conforming handoff with substitutable judgment bodies."""
    bodies = {
        "The one thing to carry forward": "nothing this wave",
        "What the owner should see": "nothing",
        "What is half-done, and where it stops": half_done,
        "Traps learned": traps,
    }
    parts = ["# X_REBOOT_HANDOFF_000000000000 — READ FIRST on wake", ""]
    for t, _p in handoff.JUDGEMENT_SECTIONS:
        parts += ["## %s" % t, "", bodies.get(t, "x"), ""]
    parts += ["## Closed since the last handoff (0)", "", "none", "",
              "## Filed and still open (0) — the next seat's queue", "",
              "none", "", "## Commits", "", "```", "(none)", "```", "",
              "## Game / bridge / tree state at wrap", "", "- ok", extra, ""]
    return "\n".join(parts)


def _tmp(text):
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False,
                                     encoding="utf-8") as fh:
        fh.write(text)
        return fh.name


fixtures = {
    "unfilled": _tmp(_doc(half_done=handoff.TODO, traps=handoff.TODO)
                     + "\n%s\n" % handoff.TODO),
    "filled": _tmp(_doc()),
    "offtemplate": _tmp("# x\n\nall written out, nothing left\n"),
    "no_next": _tmp(_doc(half_done="- `AN_ITEM_1` — parked, someone should look")),
    "unfiled_trap": _tmp(_doc(traps="- a long re-explanation of a known trap")),
    "whose": _tmp(_doc(extra="\n```\n M some/file.xml   %s\n```" % handoff.WHOSE)),
}
try:
    p = handoff.todo_scan(fixtures["unfilled"])
    check(any("3 unfilled" in x for x in p),
          "three markers report as three unfilled sections (%r)" % (p[:1],))
    check(handoff.todo_scan(fixtures["filled"]) == [],
          "a fully written, template-conforming handoff scans clean")
    check(len(handoff.todo_scan(fixtures["filled"] + ".nope")) == 1,
          "a missing handoff file is itself a problem, not a pass")
    p = handoff.todo_scan(fixtures["offtemplate"])
    check(any("heading" in x for x in p),
          "a hand-written file without the canonical headings is refused "
          "(it used to pass trivially)")
    p = handoff.todo_scan(fixtures["no_next"])
    check(any("NEXT:" in x for x in p),
          "a half-done pointer without a NEXT: action is refused")
    p = handoff.todo_scan(fixtures["unfiled_trap"])
    check(any("filed" in x for x in p),
          "a trap with no (filed:/see:) citation is refused")
    p = handoff.todo_scan(fixtures["whose"])
    check(any("WHOSE" in x for x in p),
          "an unattributed dirty-tree line is refused")
finally:
    for f in fixtures.values():
        try:
            os.unlink(f)
        except OSError:
            pass

print("handoff: a (filed: X) citation naming an item id must name an item on the ledger")
_items = {"AN_ITEM_1", "RIMMANDRAKE_REAL_FILED_ITEM"}


def _no_read():
    raise AssertionError("the ledger was read for a citation naming no item id")


def _blind():
    raise OSError("ledger shard unreadable")


cites = {
    "ghost_trap": _tmp(_doc(traps="- a tool lied about a count (filed: RIMMANDRAKE_NO_SUCH_ITEM_EVER_FILED)")),
    "real_trap": _tmp(_doc(traps="- a tool lied about a count (filed: `RIMMANDRAKE_REAL_FILED_ITEM`)")),
    "ghost_ptr": _tmp(_doc(half_done="- `AN_ITEM_1` — parked; NEXT: run the probe (filed: GHOST_POINTER_ITEM_X)")),
    "words": _tmp(_doc(traps="- one (filed: lessons)\n- two (filed: LESSONS)\n- three (filed: "
                             "infrastructure/state/lessons/20261119T1-BENCH-x.md)\n- four (filed: CANONICAL_SAVE.md)")),
    "mixed": _tmp(_doc(traps="- a trap (filed: lessons; RIMMANDRAKE_REAL_FILED_ITEM, GHOST_SECOND_ITEM_Y)")),
}
try:
    p = handoff.todo_scan(cites["ghost_trap"], items=_items)
    check(any("RIMMANDRAKE_NO_SUCH_ITEM_EVER_FILED" in x and "not an item" in x for x in p),
          "a trap citing (filed: X) for an X never filed is refused, naming X (%r)" % (p[:1],))
    check(handoff.todo_scan(cites["real_trap"], items=_items) == [],
          "a trap citing (filed: X) for an X on the ledger passes")
    p = handoff.todo_scan(cites["ghost_ptr"], items=_items)
    check(any("GHOST_POINTER_ITEM_X" in x for x in p), "a half-done pointer citing an unfiled X is refused (%r)" % (p[:1],))
    try:
        p = handoff.todo_scan(cites["words"], items=_no_read)
        check(p == [], "(filed: lessons), a lesson path and a file name are not item ids: no refusal (%r)" % (p[:1],))
    except AssertionError as e:
        check(False, str(e))
    p = handoff.todo_scan(cites["mixed"], items=_items)
    check(len(p) == 1 and "GHOST_SECOND_ITEM_Y" in p[0] and "RIMMANDRAKE_REAL_FILED_ITEM" not in p[0],
          "a citation naming two ids refuses only the unfiled one (%r)" % (p[:1],))
    p = handoff.todo_scan(cites["ghost_trap"], items=_blind)
    check(len(p) == 1 and "could not look" in p[0] and "not an item" not in p[0],
          "an unreadable ledger is 'could not look', a refusal that is neither a pass nor 'not an item' (%r)" % (p[:1],))
    real = _tmp(_doc(traps="- real (filed: RIMMANDRAKE_FIX_FOUR_SMALL_DEFECTS_FOUND_AT_TODAYS_WAKE)\n"
                           "- ghost (filed: RIMMANDRAKE_NO_SUCH_ITEM_EVER_FILED)"))
    cites["real"] = real
    p = handoff.todo_scan(real)
    check(len(p) == 1 and "RIMMANDRAKE_NO_SUCH_ITEM_EVER_FILED" in p[0]
          and "RIMMANDRAKE_FIX_FOUR_SMALL_DEFECTS_FOUND_AT_TODAYS_WAKE" not in p[0],
          "sanity probe on the real ledger: a filed item passes, a ghost is refused (%r)" % (p[:1],))
finally:
    for f in cites.values():
        try:
            os.unlink(f)
        except OSError:
            pass

print("handoff: previous_handoff picks the newest COMMITTED file, never itself")
name, ts = handoff.previous_handoff()
check(name is None or ts,
      "whatever it returns carries a git timestamp, so the window has a start")
if name:
    newest_on_disk = sorted(
        fn for fn in os.listdir(handoff.HANDOFFS)
        if fn.startswith(handoff.seat() + "_REBOOT_HANDOFF_") and fn.endswith(".md"))
    check(bool(newest_on_disk),
          "this seat has handoffs on disk to choose between (%d)" % len(newest_on_disk))

print("handoff: the doing-gate is scoped, and a handoff discharges it")
# A future timestamp means "nothing was started in this window" — the gate must
# then be silent about `doing` no matter how much old work is open.
future = "2999-01-01T00:00:00Z"
# gates() asks `rimflow bridge who`; these checks are about the doing-gate, so the bridge reading is stubbed
_real_sh = handoff.sh
handoff.sh = lambda *a, **k: "bridge is FREE" if a[-2:] == ("bridge", "who") else _real_sh(*a, **k)
problems = handoff.gates(future)
check(not any("still open" in p for p in problems),
      "with an empty window, the doing-gate says nothing (%d other problem(s))"
      % len(problems))

# And with no window at all it must have something to say, or the scoping above
# proved nothing.
unscoped = handoff.gates(None)
check(any("still open" in p for p in unscoped),
      "with NO window the doing-gate does fire — so the empty-window silence "
      "above is the scoping working, not the check being dead")

# Accounting for each id on its own half-done pointer, with a NEXT:, clears them. A bare mention no longer does
# (RIMMANDRAKE_HARDEN_HANDOFF_CHECK_FOUR_HOLES_CODEX_FOUND: a mention in the auto-listed queue or inside a longer id
# discharged an item whose pointer had been deleted; selftest_handoff_holes.py holds those cases).
ids = []
for p in unscoped:
    if "still open" in p:
        ids = [x.strip() for x in p.split(":\n")[-1].split(",") if x.strip()]
with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False,
                                 encoding="utf-8") as fh:
    fh.write("# handoff\n\n## What is half-done, and where it stops\n\n"
             + "\n".join("- `%s` — left mid-flight; NEXT: pick it up" % i for i in ids) + "\n")
    accounted = fh.name
try:
    cleared = handoff.gates(None, accounted)
    check(not any("still open" in p for p in cleared),
          "a half-done pointer with a NEXT: for every open item discharges the gate (%d ids)"
          % len(ids))
finally:
    try:
        os.unlink(accounted)
    except OSError:
        pass
    handoff.sh = _real_sh

print("handoff: selection is by timestamp, and filenames are not a clock")
# This repo has BOTH schemes live: ..._20260906C and ..._202609062326. Digits sort
# before letters, so a fresh numeric-stamped handoff sorts BEFORE the older
# letter-suffixed ones and alphabetical selection silently picks a stale file.
#
# The property to assert is not "name-order and time-order disagree" -- they may
# happen to agree today, and an assertion that demands a coincidence fails for the
# wrong reason. It is: whatever previous_handoff returns has the LATEST commit
# time of all the candidates.
names = handoff.handoff_files()
check(len(names) >= 1, "this seat has handoffs to choose between (%d)" % len(names))
stamped = []
for fn in names:
    # Mirror production: both paths (pre-move handoffs live in history under
    # items/) and A, the commit that ADDED the file, so neither the rename
    # commit nor a later edit is mistaken for authorship.
    rel = os.path.join("infrastructure", "state", "handoffs", fn)
    old_rel = os.path.join("infrastructure", "state", "items", fn)
    ts = handoff.sh("git", "log", "-M", "-1", "--format=%cI", "--diff-filter=A", "--",
                    rel, old_rel)
    if ts:
        stamped.append((handoff._to_utc_z(ts), fn))
picked_name, picked_ts = handoff.previous_handoff()
if stamped:
    latest_ts = max(t for t, _ in stamped)
    check(picked_ts == latest_ts,
          "previous_handoff picked the LATEST commit time (%s), not a filename"
          % picked_ts)
    check(picked_name in [f for t, f in stamped if t == latest_ts],
          "and the name it returned is one that actually carries that timestamp")
    both_schemes = (any(f[:-3][-1].isdigit() for f in names)
                    and any(f[:-3][-1].isalpha() for f in names))
    print("      note: mixed naming schemes present = %s" % both_schemes)
else:
    check(picked_name is None,
          "with no committed handoff it returns nothing rather than guessing")

print("handoff: a block/close from a PRIOR spell must not hide a later restart")
# DROID_TILES_SOURED_TERRAIN_1 lived this for real: blocked in August, unblocked
# and restarted by FOUNDRY on 2026-09-03, never closed since -- but the first
# draft of open_this_window() excluded any id with a close/block/drop/supersede
# ANYWHERE in its history, so a live "doing" item vanished from the gate.
_fake_events = [
    {"id": "REOPENED_ITEM_1", "event": "block", "seat": "FOUNDRY", "ts": "2026-01-01T00:00:00Z"},
    {"id": "REOPENED_ITEM_1", "event": "unblock", "seat": "FOUNDRY", "ts": "2026-01-02T00:00:00Z"},
    {"id": "REOPENED_ITEM_1", "event": "start", "seat": "FOUNDRY", "ts": "2026-01-02T00:00:01Z"},
]
import types  # noqa: E402
_world = types.SimpleNamespace(items={"REOPENED_ITEM_1": types.SimpleNamespace(state="doing", blocked=False)})
_orig_events, _orig_seat = handoff.events, handoff.seat
handoff.events = lambda: _fake_events
handoff.seat = lambda: "FOUNDRY"
try:
    check("REOPENED_ITEM_1" in handoff.open_this_window(None, _world),
          "a restarted-after-block id is open, not suppressed by its old block")
    check("REOPENED_ITEM_1" in handoff.open_this_window("2026-01-01T12:00:00Z", _world),
          "and it counts as started IN a window that only covers the restart")
    check("REOPENED_ITEM_1" not in handoff.open_this_window("2026-01-03T00:00:00Z", _world),
          "but not in a window that starts after the restart itself")
finally:
    handoff.events, handoff.seat = _orig_events, _orig_seat

print("handoff: since_ts is UTC-normalized, not a raw local-offset git timestamp")
# Measured live 2026-09-08: git's %cI gives a LOCAL-offset timestamp
# ('...-07:00'), and every ledger `ts` is 'Z'-suffixed UTC. A bare string `>`
# between the two formats does not know that '13:07:06Z' (13:07 UTC) is
# EARLIER than '06:19:54-07:00' (13:19:54 UTC) -- it only sees '13' > '06'
# and calls it later. This silently pulled a genuinely-prior-window start
# into "started this window".
check(handoff._to_utc_z("2026-09-08T06:19:54-07:00") == "2026-09-08T13:19:54Z",
      "a local-offset git timestamp converts to the matching UTC instant")
check(not ("2026-09-08T13:07:06Z" > handoff._to_utc_z("2026-09-08T06:19:54-07:00")),
      "and once normalized, an event 13 minutes BEFORE the cutoff no longer "
      "reads as after it")

print("handoff: an empty window is ALREADY HANDED OFF, not a second handoff")
# The say-once rule. A window whose start is in the future contains nothing by
# construction, so window_is_empty must agree -- and must NOT agree when there
# is no window at all, or the emptiness test would suppress every handoff.
check(handoff.window_is_empty("HEAD", future) is True,
      "no closes/filings/commits since the window start reads as empty")
check(handoff.window_is_empty(None, None) is False,
      "with no previous handoff, nothing is suppressed -- the first one must write")

print("handoff: --wake prints the short view, the file stays whole")
_h = ("# T_HANDOFF — READ FIRST\n\n## The one thing to carry forward\nCARRY\n\n## What the owner should see\nSEE\n\n"
      "## What is half-done, and where it stops\n- `A_B_C_D` — x\n\n## Traps learned\nTRAPX\n\n## Closed since the last handoff (1)\nCLOSEDX\n\n"
      "## Filed and still open (1)\nFILEDX\n\n## Commits\nCOMMITX\n\n## Game / bridge / tree state at wrap\n- running: UP\n\n"
      "Uncommitted (replace the placeholder):\n\n```\nM dirtyfile\n```\n")
_v = handoff._wake_view(_h, "/p/H.md")
check(all(k in _v for k in ("CARRY", "SEE", "A_B_C_D", "running: UP", "/p/H.md")), "keeps the five parts and the full path")
check(not any(k in _v for k in ("TRAPX", "CLOSEDX", "FILEDX", "COMMITX", "dirtyfile")), "drops traps, closed, filed, commits, uncommitted")

print("handoff: --wake keeps a section by what its heading says, and says what it left out")
_h2 = ("# T2\n\n## Half-done\n- `H_D_ONE` -- x\nUncommitted edits to foo.py are mine; NEXT: commit them\n- `H_D_TWO` -- y\n"
       "```\n## not a heading, inside a fence\n```\nTEXT_AFTER_FENCE\n\n## Game and bridge state\n- running: DOWN\n"
       "Uncommitted:\nM dirty2\n\n## Tree state at wrap\nTREEX\n\n## Session context (a Mac window)\nCTXX\n")
_v2 = handoff._wake_view(_h2, "/p/H2.md")
check(all(k in _v2 for k in ("H_D_ONE", "commit them", "H_D_TWO", "TEXT_AFTER_FENCE", "running: DOWN")),
      "heading variants kept; an Uncommitted line outside the game section and a fenced ## are text")
check(not any(k in _v2 for k in ("dirty2", "TREEX", "CTXX")), "the game section's uncommitted list, git's tree and others left out")
check("(Left out of this view, in the full handoff /p/H2.md: the uncommitted list; Tree state at wrap; "
      "Session context (a Mac window))" in _v2,
      "the closing line names every heading it left out")
check("Traps learned; Closed since the last handoff (1); Filed and still open (1); Commits; the uncommitted list" in _v,
      "the template's dropped sections are named in the closing line")

print("handoff: pointer_ids reads the template's `- ID -- state; NEXT:` form")
_ptxt = "- `A_ONE_1` -- x; NEXT: y\n- B_TWO_2 -- s; NEXT: t\n- C_THREE_3 \u2014 s; NEXT: t\n- not an id -- z\n"
check(handoff.pointer_ids(_ptxt) == ["A_ONE_1", "B_TWO_2", "C_THREE_3"], "backtick, double hyphen and em dash pointers all found")

print("handoff: a BENCH wake reads CONDUCTOR_HANDOFF_* too (one seat, two spellings)")
with tempfile.TemporaryDirectory(prefix="selftest_handoff_alias.") as _hd:
    for _n in ("CONDUCTOR_HANDOFF_202611110123.md", "BENCH_REBOOT_HANDOFF_202611111355.md", "CODEX_X_REBOOT_HANDOFF_202611110000.md"):
        open(os.path.join(_hd, _n), "w").close()
    _old = (handoff.HANDOFFS, os.environ.get("RIMFLOW_SEAT"))
    handoff.HANDOFFS = _hd
    try:
        for _s in ("BENCH", "CONDUCTOR"):
            os.environ["RIMFLOW_SEAT"] = _s
            check(sorted(handoff.handoff_files()) == ["BENCH_REBOOT_HANDOFF_202611111355.md", "CONDUCTOR_HANDOFF_202611110123.md"],
                  "seat %s sees both spellings and no other seat's: %s" % (_s, sorted(handoff.handoff_files())))
        for _raw in ("Conductor", "CONDUCTOR", "BENCH"):
            os.environ["RIMFLOW_SEAT"] = _raw
            check(handoff.seat() == "BENCH", "RIMFLOW_SEAT=%s is seat BENCH, as rimflow resolves it: %r" % (_raw, handoff.seat()))
    finally:
        handoff.HANDOFFS = _old[0]
        if _old[1] is None:
            os.environ.pop("RIMFLOW_SEAT", None)
        else:
            os.environ["RIMFLOW_SEAT"] = _old[1]

print("handoff: the bridge gate judges the holder's process, not the seat name")
# RIMMANDRAKE_FREE_HANDOFF_GATE_FROM_DETACHED_RUNS_DRIVER_LOCK: measured 2026-11-17, handoff refused "BRIDGE still held by
# BENCH ... driver lock: HELD BENCH 2360170" while 2360170 was a detached run (parent systemd). Process tree below is
# fake: window 100 -> child 150; detached run 900 -> parent 1 (init).
_TREE = {150: 100, 100: 50, 50: 1, 900: 1}
_ident = lambda pid: {"platform": "wsl", "pid": pid}
_real = (handoff.sh, getattr(handoff, "read_bridge", None), getattr(handoff, "window_pid", None),
         getattr(handoff, "ppid_of", None))
handoff.sh = lambda *a, **k: ("bridge held by BENCH since now" if a[-2:] == ("bridge", "who") else _real[0](*a, **k))
handoff.window_pid = lambda: 100
handoff.ppid_of = lambda p: _TREE.get(p)


def _gate(reading):
    handoff.read_bridge = lambda me: reading
    return [p for p in handoff.gates(future) if "BRIDGE" in p]


try:
    _drv = lambda pid: {"state": "MEASURED", "holders": ["BENCH"], "bridge": [], "driver": {"seat": "BENCH", "identity": _ident(pid)}}
    _r = _gate(_drv(900))
    check(not _r, "driver lock held by a detached run (pid 900, parent init) does not refuse: %s" % _r)
    for _pid in (100, 150):
        _r = _gate(_drv(_pid))
        check(len(_r) == 1 and "window" in _r[0], "driver lock held by the window / its child (pid %d) refuses: %s" % (_pid, _r))
    _r = _gate({"state": "MEASURED", "holders": ["BENCH"], "bridge": ["BENCH"], "shared": {"identity": _ident(100)}})
    check(len(_r) == 1 and "ArchBig's lock is the window's" in _r[0], "ArchBig's lock held by the window refuses: %s" % _r)
    _r = _gate(_drv(777))       # 777 has no parent entry: ancestry unreadable
    check(len(_r) == 1 and "UNMEASURED" in _r[0], "an unplaceable holder pid refuses and says UNMEASURED: %s" % _r)
finally:
    handoff.sh, handoff.read_bridge, handoff.window_pid, handoff.ppid_of = _real

print("\n%s: %d failure(s)" % (os.path.basename(__file__), len(fails)))
sys.exit(1 if fails else 0)
