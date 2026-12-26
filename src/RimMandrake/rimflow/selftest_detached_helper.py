#!/usr/bin/env python3
"""selftest_detached_helper.py — the detached launcher (CONDUCTOR_RESTART_REDESIGN_NEVER_FREEZE_HIM).

All in a temp state dir with a faked runner: no systemd unit, no claude, no real clone, ledger write, or log.
  refuse     an unknown item, a blind ledger read, a bad model, an empty brief, an out-of-range bound: nothing starts
  argv       role_launch's shape: systemd-run --user, claude_bounded.sh -p, the model, RuntimeMaxSec and the scope
             bound, spend_watchdog --cap-usd (never --max-budget-usd), ExecStopPost=finish, RM_DISPATCHER_STATE for the finish step, the brief footer
  record     a launch records the run; a systemd-run refusal marks it launch_failed
  same-second  a second launch of one item in the same second gets its own unit name; its failure never
             overwrites the first (running) run's record (DETACHED_LAUNCH_FIX_SAME_SECOND_CLOBBER)
  finish     a note on the item, the shard published from the clone, one Conductor log line, tokens read; once only
  killed     a run killed at its bound (no result JSON) still finishes, with the stderr tail
  guard      the real Conductor log is refused from a test process
  return     RIMMASTER_RELEASE_POOL_FROZEN_ITEMS_HOLD_CLONES (2026-11-07): the run's last step gives its pool <ITEM>.det
             clone back. Planted: a clean clone is landed, levelled and released; one with leftovers is bundled first and
             the item is told where; a bundle that fails keeps the clone; a --clone the caller gave, a path outside the
             pool, a busy clone, a clone another live run holds and a run not finished are never touched; once only;
             --all sweeps strays; the unit's third ExecStopPost starts it; and through the real Effects and git the
             commit and the dirty file leave in the bundle and the clone is gone
  hook       the spawn hook's drain refusal points at this launcher
  origin     an item filed only in a local shard (OWNER.jsonl from --owner-said, 2026-11-07) is refused with exit 2 before
             any clone or unit, naming the shard to publish; one fetch, then a search of the shards at origin/main; allowed
             when a `file` event's id or a `spawn` event's name is the item (a mention, a spawn's `from` and a longer id
             are not); a failed fetch is said only on a refusal; an unreadable git is a refusal, not a pass
  midreturn  RIMMANDRAKE_HOLD_DET_CLONE_UNTIL_RETURNED (2026-11-13/14, two runs lost, ~0.67 USD each): a launch whose
             <ITEM>.det is still being returned by the run before WAITS until the return lands, then makes a fresh clone;
             one still returning past the wait, one a live run holds, one whose run is dead (unit inactive, record
             'running') and one whose return kept it are REFUSED before any sync or unit, naming the command that passes;
             a dead run reads 'dead', never 'running', in status and never blocks a return; the ExecStopPost steps run
             when the clone is gone (WorkingDirectory=-), and finish records a run whose clone is gone
  whole      RIMMANDRAKE_KEEP_RUN_RESULT_WHOLE_FINISH_WRITES_OVER (2026-11-15: 238 of 248 result files began "FINISHED",
             dollars lost): out and err are append:, the finish step's line goes to <unit>.finish.log even when handed
             the result file at offset 0, the record and note carry measured dollars; recover_cost reads what survives
             of a written-over file (a total, else the whole modelUsage sum, else UNMEASURED); backfill-cost
  owed       RIMMANDRAKE_FLAG_DETACHED_SUCCESS_LEAVING_ITEM_OPEN (2026-11-15: a run fixed 17 Pyrelands gaps, exited 0, its
             item stayed `proposed`): the brief says claim at start, close or note `LEFT OPEN:` at the end; finish reads
             the item in the clone and, for a success with the item open and no such note since the run began, puts one
             plain line in the note, the Conductor log and the record; the status page lists it while the item stays open;
             a closed item, a LEFT OPEN note, a failed run and an unreadable ledger flag nothing
  gate       GATE_FIRST (RIMMANDRAKE_RUN_LAUNCH_CHECKS_FIVE_STEWARDS_HIT_GATES): the item's `## launch-checks` block, read
             from its prose or the spec of the event that filed it in the run's clone, runs before any unit: a must-fail
             that passes refuses (exit 2, nothing started, no record); --skip-launch-checks launches and is recorded;
             a check that cannot run launches with one "did not run" line on the output and the record
  timeout    RIMMANDRAKE_UNSTICK_DISPATCH_CLONE_PUBLISH_LINT_REFUSES_HEAD (2026-11-16: the tick's systemd-run passed its
             60 s, the launch raised, its record stayed "launching" with no unit and held the clone, so the next two
             launches were refused): a systemd-run that does not answer ends launch_failed when systemd reads no unit,
             holding nothing; running when the unit is up after all; never a traceback
  raised     RIMMANDRAKE_REAP_DEAD_LANE_RUN_HOLDS_CLONE_AND_ITEM (2026-11-28): any exception past the record asks systemd:
             no unit -> launch_failed with the exception and its last frames, no clone held; a unit up -> running;
             unreadable -> LAUNCH UNCONFIRMED, still launching; a record its finish already wrote keeps what it wrote
  scopegone  RIMMANDRAKE_QUIET_CLEAN_FINISH_SCOPE_ALREADY_GONE: a scope systemd already collected reads clean; any
             other kill failure reads FAILED and the stop is still tried
"""
import json
import time
import re
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_detached_helper_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(TMP, "handoffs.jsonl")
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402

FAILS = []
T0 = 1_800_000_000.0
KNOWN = {"SOME_ITEM_TO_BUILD"}
CLONE = os.path.join(TMP, "clone")
# a --clone that exists is one a unit can start in (RIMMANDRAKE_GUARD_HELPER_LAUNCH_ON_MISSING_CLONE_TWO_RUNS_DIED_UNSTARTED)

def brief_path(argv):
    """The file a launch's systemd-run argv hands claude its brief in: the one RM_BRIEF names (a shared start: stdin is
    then the fixed prompt that sends the run there, detached_helper.shared_start_plan), else the StandardInput file."""
    f = next((a[len("RM_BRIEF="):] for a in argv if a.startswith("RM_BRIEF=")), "")
    return f or next((a[len("StandardInput=file:"):] for a in argv if a.startswith("StandardInput=file:")), "")


def brief_of(argv):
    """The brief a launch's systemd-run argv hands claude, by file (brief_path; never an argument)."""
    f = brief_path(argv)
    return open(f, encoding="utf-8").read() if f and os.path.isfile(f) else ""

def _bounded(path):
    """Make `path` a clone a unit can start in: the claude_bounded.sh the unit's argv runs."""
    os.makedirs(os.path.join(path, "src", "RimMandrake", "Utils"), exist_ok=True)
    open(os.path.join(path, "src", "RimMandrake", "Utils", "claude_bounded.sh"), "w").close()


for _c in (CLONE, CLONE + "-other"):
    _bounded(_c)
os.makedirs(CLONE, exist_ok=True)        # a clone that stands: finish notes and publishes from it (a gone one is skipped)


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


class R:
    def __init__(self, rc=0, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


GIT_CALLS = []     # the origin check's fetch and grep, kept apart from `calls` so each test's calls[0] stays systemd-run
ORIGIN = {"events": None, "fetch_rc": 0, "grep_rc": None}   # the fake origin/main: ledger event lines; None = KNOWN, filed


def origin_events():
    if ORIGIN["events"] is not None:
        return ORIGIN["events"]
    return [json.dumps({"seat": "BENCH", "event": "file", "id": i, "title": "t", "for": "BENCH"}, separators=(",", ":"))
            for i in sorted(KNOWN)]


def fake_origin_git(argv, kw):
    GIT_CALLS.append((argv, kw))
    if argv[:2] == ["git", "fetch"]:
        return R(ORIGIN["fetch_rc"], "")
    needle = argv[argv.index("-e") + 1]      # git grep -F: the lines that hold the id, as `git grep -h` prints them
    out = [ln for ln in origin_events() if needle in ln]
    return R(ORIGIN["grep_rc"] if ORIGIN["grep_rc"] is not None else (0 if out else 1), "\n".join(out))


def recorder(rc=0, out=""):
    calls = []

    def run(argv, **kw):
        if argv[:2] in (["git", "fetch"], ["git", "grep"]):
            return fake_origin_git(argv, kw)
        calls.append((argv, kw))
        return R(rc, out)
    return calls, run


def non_systemctl(calls):
    """finish's calls past its scope stop (the note, the publish)."""
    return [c for c in calls if c[0][0] != "systemctl"]


def test_refuse():
    calls, run = recorder()
    for args, word in (((("BENCH", "NOT_AN_ITEM", "b", "sonnet", 600, 5)), "not a ledger item"),
                       ((("BENCH", "SOME_ITEM_TO_BUILD", "b", "gpt", 600, 5)), "model"),
                       ((("BENCH", "SOME_ITEM_TO_BUILD", "  ", "sonnet", 600, 5)), "empty brief"),
                       ((("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 30, 5)), "--max-s"),
                       ((("NOPE", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5)), "seat")):
        rc, text = DH.launch(*args, now=T0, runner=run, known=KNOWN, clone=CLONE)
        check(rc == 2 and word in text, "refuse: %s (%s)" % (word, text[:60]))
    rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0, runner=run, known=set(),
                         clone=CLONE)
    check(rc == 2 and "blind" in text, "refuse: a ledger read of 0 items is blind, not a pass")
    check(calls == [], "refuse: nothing was started")
    check([c[0][:2] for c in GIT_CALLS] == [["git", "fetch"], ["git", "grep"]],
          "refuse: an item that this clone's ledger lacks is looked for on origin/main once, before its refusal")
    calls, run = recorder()
    keep, DH.origin_gate = DH.origin_gate, lambda *a, **k: "refused: the stand-in next gate"    # nothing starts
    try:
        rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0, runner=run,
                             known={"ANOTHER_ITEM"}, clone=CLONE)
    finally:
        DH.origin_gate = keep
    check("the stand-in next gate" in text, "refuse: an item on origin/main that a clone behind it lacks is no unknown item (%s)" % text[:80])


def test_launch_and_finish():
    calls, run = recorder()
    rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Build the thing.", "opus", 1800, 12, now=T0, runner=run,
                         known=KNOWN, clone=CLONE)
    check(rc == 0 and "DETACHED rm-detached-bench-some-item-to-build-" in text, "launch: ok (%s)" % text[:70])
    argv = calls[0][0]
    j = " ".join(argv)
    check(argv[:3] == ["systemd-run", "--user", "--quiet"] and "claude_bounded.sh" in j, "argv: systemd-run + claude_bounded")
    check(argv[argv.index("--model") + 1] == DH._RL().launch_model("opus") and "-p" in argv[argv.index("--"):], "argv: the model, -p")
    check("RuntimeMaxSec=%d" % (1800 + DH.GRACE_S) in argv and "CLAUDE_SCOPE_RUNTIME_MAX=%d" % (1800 + DH.GRACE_S) in argv,
          "argv: wall time bounded twice (unit and scope)")
    check("--max-budget-usd" not in argv and argv[argv.index("--cap-usd") + 1] == "12",
          "argv: spend bounded from outside by spend_watchdog --cap-usd, never --max-budget-usd")
    calls2, run2 = recorder()
    rc2, _ = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Build the thing.", "opus", DH.DEFAULT_MAX_S, 12, now=T0,
                       runner=run2, known=KNOWN, clone=CLONE)
    a2 = calls2[0][0]
    check(rc2 == 0 and DH.DEFAULT_MAX_S is None, "unbounded: the default is no limit")
    check(not any(x.startswith("RuntimeMaxSec=") or x.startswith("CLAUDE_SCOPE_RUNTIME_MAX") for x in a2),
          "unbounded: argv carries no RuntimeMaxSec and no scope bound")
    msg2 = brief_of(a2)
    check("no wall-time bound" in msg2 and "Wall-time bound" not in msg2, "unbounded: footer says no wall-time bound")
    check(a2[a2.index("--cap-usd") + 1] == "12", "unbounded: spend bound kept")
    check(DH.parse_max_s("none") is None and DH.parse_max_s("0") is None and DH.parse_max_s("900") == 900, "parse_max_s")
    check(any(a.startswith("ExecStopPost=/home/mandrake/ClaudeWork/python/py ") and a.endswith("finish --unit " + argv[argv.index("--unit") + 1])
              for a in argv), "argv: ExecStopPost runs finish for this unit")
    check("RM_DISPATCHER_STATE=" + os.environ["RM_DISPATCHER_STATE"] in argv, "argv: the finish step finds the record")
    msg = brief_of(argv)
    check(msg.startswith("Build the thing.") and "cli.py note SOME_ITEM_TO_BUILD" in msg and "./publish" in msg,
          "argv: the brief carries the note-and-publish footer")
    unit = argv[argv.index("--unit") + 1]
    rec = DH.read_record(unit)
    check(rec and rec["status"] == "running" and rec["clone"] == CLONE, "record: the run is recorded running")
    src = (rec or {}).get("brief_src") or ""
    check(os.path.isfile(src) and open(src, encoding="utf-8").read() == "Build the thing.",
          "record: the brief as given is saved (brief_src), so a killed run can be relaunched (stop_resume)")
    with open(rec["out"], "w") as f:
        json.dump({"result": "Built it; sha abc123.", "usage": {"input_tokens": 10, "output_tokens": 5,
                   "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
                   "modelUsage": {"claude-opus-5-5": {"inputTokens": 10, "outputTokens": 5, "cacheReadInputTokens": 0,
                                                      "cacheCreationInputTokens": 0}}}, f)   # as claude -p writes it
    fcalls, frun = recorder(out="PUBLISHED abcdef1234567")
    frun_calls = fcalls
    rc, text = DH.finish(unit, now=T0 + 600, env={"SERVICE_RESULT": "success", "EXIT_CODE": "exited",
                                                  "EXIT_STATUS": "0"}, runner=frun)
    fcalls = non_systemctl(fcalls)
    note = fcalls[0][0]
    check(note[2:4] == ["note", "SOME_ITEM_TO_BUILD"] and "--text" in note and fcalls[0][1].get("cwd") == CLONE,
          "finish: a note on the item, from the clone")
    nt = note[note.index("--text") + 1]
    check("success" in nt and "Built it" in nt and "600 s" in nt, "finish: the note says how it ended (%s)" % nt[:80])
    check(fcalls[1][0][0] == "./publish" and fcalls[1][0][-1] == "infrastructure/state/ledger/events/BENCH.jsonl",
          "finish: the seat shard is published")
    msg2 = brief_of(argv)
    check("OWNER.jsonl" in msg2, "argv: the footer says an OWNER-authority event's shard is published too")
    with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
        log = f.read()
    check(log.count("DETACHED RUN ENDED") == 1 and "SOME_ITEM_TO_BUILD" in log, "finish: one Conductor log line")
    rec = DH.read_record(unit)
    check(rec["status"] == "finished" and isinstance(rec["tokens"], int) and "publish abcdef1234" in text,
          "finish: recorded finished with tokens and the publish sha (%s)" % text[-60:])
    n_before = len(frun_calls)
    rc, text = DH.finish(unit, now=T0 + 700, env={}, runner=frun)
    check(rc == 0 and "already" in text and len(frun_calls) == n_before, "finish: a second call changes nothing")


def test_a_finish_wakes_before_its_log_line():
    """finish posts the wake first and writes the log line after it, so no poll of the window sees the line of an end
    whose wake is not there yet (design/specs/2026-11-23-wake-carries-result/boundary.md, one-run-end-makes-one-wake)."""
    calls, run = recorder()
    DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0 + 3, runner=run, known=KNOWN, clone=CLONE)
    unit = calls[0][0][calls[0][0].index("--unit") + 1]
    lines = lambda: [ln for ln in open(os.environ["RM_CONDUCTOR_LOG"], encoding="utf-8")  # noqa: E731
                     if "DETACHED RUN ENDED: " + unit in ln]
    at_wake = []
    DH.finish(unit, now=T0 + 900, env={"SERVICE_RESULT": "timeout", "EXIT_CODE": "killed", "EXIT_STATUS": "TERM"},
              runner=recorder()[1], waker=lambda *a: at_wake.append(len(lines())) or "woke")
    check(at_wake == [0] and len(lines()) == 1,
          "finish: the wake is posted before the log line is written (%r, %d)" % (at_wake, len(lines())))


def test_killed_and_failed_launch():
    calls, run = recorder()
    DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0 + 1, runner=run, known=KNOWN, clone=CLONE)
    unit = calls[0][0][calls[0][0].index("--unit") + 1]
    rec = DH.read_record(unit)
    with open(rec["err"], "w") as f:
        f.write("Terminated\n")
    fcalls, frun = recorder()
    rc, text = DH.finish(unit, now=T0 + 800, env={"SERVICE_RESULT": "timeout", "EXIT_CODE": "killed",
                                                  "EXIT_STATUS": "TERM"}, runner=frun)
    scope = "claude-seat-BENCH-%s.scope" % unit
    sysc = [c[0] for c in fcalls if c[0][0] == "systemctl"]
    check(["systemctl", "--user", "kill", "--signal=SIGKILL", scope] in sysc
          and ["systemctl", "--user", "stop", "--no-block", scope] in sysc,
          "killed: finish KILLs and stops the run's claude scope, where the orphan lived (%s)" % sysc[:2])
    first_other = next(i for i, c in enumerate(fcalls) if c[0][0] != "systemctl")
    check(all(c[0][0] == "systemctl" for c in fcalls[:first_other]) and first_other >= 2,
          "killed: the scope is stopped BEFORE the note and publish (ExecStopPost has TimeoutStopSec=30)")
    check(any(scope in s and "now" in s for s in DH.read_record(unit)["steps"]),
          "killed: the record says what the scope stop did and the scope's state after")
    margv = calls[0][0]
    check("CLAUDE_SCOPE_UNIT=claude-seat-BENCH-%s" % unit in margv,
          "launch and finish name the same scope")
    fcalls = non_systemctl(fcalls)
    nt = fcalls[0][0][fcalls[0][0].index("--text") + 1]
    with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
        klog = [ln for ln in f.read().splitlines() if unit in ln and "DETACHED RUN ENDED" in ln]
    check(rc == 0 and "timeout" in nt and "Terminated" in nt and klog and "UNMEASURED" in klog[-1],
          "killed: a run killed at its bound still ends with a note; its tokens read UNMEASURED in the log line (%s)"
          % nt[:90])
    calls, run = recorder(rc=1, out="Failed to start transient service unit")
    rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0 + 2, runner=run, known=KNOWN,
                         clone=CLONE)
    unit = calls[0][0][calls[0][0].index("--unit") + 1]
    check(rc == 1 and DH.read_record(unit)["status"] == "launch_failed", "record: a refused systemd-run is launch_failed")


def test_same_second():
    calls, run = recorder()
    rc, _ = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "opus", 600, 5, now=T0 + 50, runner=run, known=KNOWN,
                      clone=CLONE)
    first = calls[0][0][calls[0][0].index("--unit") + 1]
    before = DH.read_record(first)
    fcalls, frun = recorder(rc=1, out="Failed to start transient service unit: Unit already exists")
    rc2, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0 + 50, runner=frun,
                          known=KNOWN, clone=CLONE + "-other")
    second = fcalls[0][0][fcalls[0][0].index("--unit") + 1]
    check(rc == 0 and second != first, "same-second: the second launch gets its own unit name (%s vs %s)" % (second, first))
    after = DH.read_record(first)
    check(after == before and after["status"] == "running" and after["model"] == "opus" and after["clone"] == CLONE,
          "same-second: the running run's record is untouched (status, model, clone)")
    check(rc2 == 1 and DH.read_record(second)["status"] == "launch_failed", "same-second: the failure lands on its own record")
    third = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0 + 50, runner=run, known=KNOWN,
                      clone=CLONE)[1].split()[1]
    check(third not in (first, second), "same-second: a third gets a third name (%s)" % third)


def test_guard():
    try:
        DH.conductor_line("x", T0, path=DH.REAL_LOG)
        ok = False
    except RuntimeError:
        ok = True
    check(ok, "guard: the real Conductor log is refused from a test process")


POOL = os.path.join(TMP, "pool")
LAND_REL = os.path.join("src", "RimMandrake", "Utils", "conversations_land.py")


def det_clone(item, how=None, status="finished", unit=None, path=None, state=None):
    """A pool clone <pool>/clones/<ITEM>.det on disk (a stub tree) and the record of the run that used it."""
    path = path or os.path.join(POOL, "clones", item + ".det")
    os.makedirs(os.path.join(path, os.path.dirname(LAND_REL)), exist_ok=True)
    open(os.path.join(path, LAND_REL), "w").close()
    _bounded(path)
    unit = unit or "rm-detached-%s-%d" % (item.lower().replace("_", "-"), len(os.listdir(DH.runs_dir())))
    rec = {"seat": "BENCH", "item": item, "clone": path, "model": "sonnet", "max_s": 600, "budget_usd": 5.0, "at": T0,
           "state": os.environ["RM_DISPATCHER_STATE"], "status": status, "unit": unit,
           "out": os.path.join(TMP, unit + ".out"), "err": os.path.join(TMP, unit + ".err"),
           "clone_how": how if how is not None else "made " + path}
    DH.write_record(rec)
    return unit, path


def sh_runner(shard_dirty=False, others=()):
    """Records every call; `git status` on the shard says dirty or clean (`others`: more dirty shards, e.g. OWNER),
    ./publish prints a sha."""
    calls = []

    def run(argv, **kw):
        calls.append(list(argv))
        if argv[:3] == ["git", "status", "--porcelain"]:
            return R(0, (" M infrastructure/state/ledger/events/BENCH.jsonl\n" if shard_dirty else "")
                     + "".join(" M infrastructure/state/ledger/events/%s.jsonl\n" % o for o in others))
        if argv[0] == "./publish":
            return R(0, "PUBLISHED abcdef1234567")
        return R(0, "")
    return calls, run


def fake_evictor(bundle=None, kept=None, remove=True, raises=False):
    """Stands for evict_clone: runs `before` when there is a bundle (as Effects.remove_clone does), then removes the clone."""
    seen = []

    def ev(item, clone, before=None):
        seen.append((item, clone))
        if raises:
            raise RuntimeError("boom")
        if bundle and before:
            before(bundle)
        if remove and not kept:
            shutil.rmtree(clone)
        return bundle, kept
    return seen, ev


def not_busy(c):
    return False


def test_return():
    os.environ["RM_DETACHED_POOL"] = POOL
    try:
        _test_return()
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)


def _test_return():
    # a clean clone: landed, shard clean, levelled, released; nothing to bundle
    unit, clone = det_clone("CLEAN_RUN")
    calls, run = sh_runner(shard_dirty=False)
    seen, ev = fake_evictor()
    rc, text = DH.return_clone(unit, now=T0 + 10, runner=run, evictor=ev, busy=not_busy)
    names = [c[0] if c[0] != "python3" else os.path.basename(c[1]) for c in calls]
    check(rc == 0 and text.startswith("RETURNED") and seen == [("CLEAN_RUN", clone)] and not os.path.exists(clone),
          "return: a clean finished .det clone is released (%s)" % text[:70])
    check(names[:1] == ["conversations_land.py"] and "./sync" in names and "./publish" not in names and names[-1] == "./sync",
          "return: its conversation records are landed first, a clean shard is not published (%s)" % names)
    check(DH.read_record(unit).get("returned") == T0 + 10, "return: the record says returned")
    n = len(calls)
    rc, text = DH.return_clone(unit, now=T0 + 20, runner=run, evictor=ev, busy=not_busy)
    check(rc == 0 and "already returned" in text and len(calls) == n and len(seen) == 1, "return: a second call changes nothing")

    # RIMMANDRAKE_RETRY_CARRY_ON_REFUSED_BY_DRAIN_FOUR_RUNS_STRANDED (2026-11-24 4:37 to 4:53 PM PST): the continuation
    # step wrote "waits for the account switch" into the record while the return step worked on its own old copy, and
    # the return's last write took the mark away: four runs were never started after the switch
    unit, clone = det_clone("WAITS_RUN")
    r0 = DH.read_record(unit)
    r0["continue_plan"] = {"act": "continue", "why": "as planned at finish"}
    DH.write_record(r0)
    calls, run0 = sh_runner(shard_dirty=False)

    def run_mid(argv, **kw):
        if argv[0] == "./sync":     # the continuation step's write lands while the return step works
            r = DH.read_record(unit)
            r["continue_waits"] = {"at": T0 + 11, "why": "refused: the account lukas is draining"}
            r["continue_plan"] = {"act": "continue", "why": "written during the return"}
            DH.write_record(r)
        return run0(argv, **kw)
    seen, ev = fake_evictor()
    rc, text = DH.return_clone(unit, now=T0 + 12, runner=run_mid, evictor=ev, busy=not_busy)
    got = DH.read_record(unit)
    check(rc == 0 and got.get("returned") == T0 + 12 and (got.get("continue_waits") or {}).get("at") == T0 + 11,
          "return: a mark that another step wrote into the record during the return is kept (%s)" % sorted(got))
    check(got["continue_plan"]["why"] == "written during the return" and got.get("return_steps"),
          "return: a field that the other step changed keeps its new value, beside the return's own fields")
    import left_open_continue as LOC
    import control as C
    pd = os.path.join(TMP, "plan_after_switch")
    os.makedirs(pd, exist_ok=True)
    with open(os.path.join(pd, "notice.json"), "w") as f:
        json.dump({"state": "none", "at": DH.iso(T0 + 300)}, f)
    with open(os.path.join(pd, "log.jsonl"), "w") as f:
        f.write(json.dumps({"do": "normal", "at": DH.iso(T0 + 300)}) + "\n")
    kicks = []

    class Ran:
        returncode, stdout, stderr, refused, why = 0, "", "", False, ""
    real, C.launch_unit = C.launch_unit, lambda argv, spec, **k: kicks.append(spec) or Ran()
    try:
        said = LOC.kick_waiting(T0 + 330, plan_dir=pd)
        check([k["unit"] for k in kicks if k["unit"].startswith(unit)] == [unit + "-continue"],
              "return: so the first timed pass after the switch starts the carry-on (%s)" % said)
        LOC.kick_waiting(T0 + 400, plan_dir=pd)
        check(len([k for k in kicks if k["unit"].startswith(unit)]) == 1, "return: and starts it once")
    finally:
        C.launch_unit = real

    # a dirty shard is published before the sync, and --no-publish-ledger leaves it for the bundle
    unit, clone = det_clone("DIRTY_SHARD")
    calls, run = sh_runner(shard_dirty=True)
    seen, ev = fake_evictor()
    DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    pubs = [i for i, c in enumerate(calls) if c[0] == "./publish"]
    sync = [i for i, c in enumerate(calls) if c[0] == "./sync"]
    check(len(pubs) == 1 and calls[pubs[0]][-1].endswith("events/BENCH.jsonl") and pubs[0] < sync[0],
          "return: a shard the run left dirty is published, before the clone is levelled")
    # RIMMANDRAKE_PUBLISH_EVERY_DIRTY_SHARD_OWNER_FILES_WENT_UNSENT: a --per-ruling / --owner-said / --by-card event
    # lands in OWNER.jsonl, not the seat's shard; a return that published only the seat's shard bundled two file events
    unit, clone = det_clone("OWNER_SHARD")
    calls, run = sh_runner(shard_dirty=True, others=("OWNER",))
    seen, ev = fake_evictor()
    DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    pubs = [c for c in calls if c[0] == "./publish"]
    check(len(pubs) == 1 and pubs[0][-2:] == ["infrastructure/state/ledger/events/BENCH.jsonl",
                                             "infrastructure/state/ledger/events/OWNER.jsonl"],
          "return: every dirty shard is published, the OWNER shard a --per-ruling filing wrote included (%s)" % pubs)
    unit, clone = det_clone("OWNER_ONLY")
    calls, run = sh_runner(shard_dirty=False, others=("OWNER",))
    seen, ev = fake_evictor()
    DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    pubs = [c for c in calls if c[0] == "./publish"]
    check(len(pubs) == 1 and pubs[0][-1] == "infrastructure/state/ledger/events/OWNER.jsonl",
          "return: a dirty OWNER shard alone is published too (%s)" % pubs)
    check(DH.dirty_shards("/nonexistent/clone", "BENCH") == [], "dirty_shards: a clone git cannot read answers []")
    unit, clone = det_clone("OLD_RELEASE")
    calls, run = sh_runner(shard_dirty=True)
    seen, ev = fake_evictor(bundle="/store/orphans/bundles/OLD_RELEASE-1")
    rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy, publish_ledger=False)
    check(all(c[0] not in ("./publish",) and c[:2] != ["git", "status"] and c[2:3] != ["note"] for c in calls) and len(seen) == 1,
          "return: with publish_ledger off nothing is published, not even the bundle note (its lines ride in the bundle)")
    check(rc == 0 and DH.read_record(unit).get("bundle") == "/store/orphans/bundles/OLD_RELEASE-1", "return: and the bundle is on the record")

    # leftovers: the order is land, sync, then eviction; the item is told where the bundle is, and that is published
    unit, clone = det_clone("LEFTOVERS")
    calls, run = sh_runner(shard_dirty=False)
    seen, ev = fake_evictor(bundle="/store/orphans/bundles/LEFTOVERS-1")
    rc, text = DH.return_clone(unit, now=T0 + 5, runner=run, evictor=ev, busy=not_busy)
    notes = [c for c in calls if len(c) > 3 and c[2:4] == ["note", "LEFTOVERS"]]
    check(rc == 0 and len(notes) == 1 and "/store/orphans/bundles/LEFTOVERS-1" in notes[0][notes[0].index("--text") + 1],
          "return: leftovers are bundled and the item gets a note naming the bundle")
    check(calls[-1][0] == "./publish" and calls[-1][-1].endswith("events/BENCH.jsonl"), "return: and that note is published")
    rec = DH.read_record(unit)
    check(rec.get("bundle") == "/store/orphans/bundles/LEFTOVERS-1" and rec.get("returned") == T0 + 5,
          "return: the record keeps the bundle path")
    with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
        check("LEFTOVERS" in f.read() and "bundled at /store/orphans/bundles/LEFTOVERS-1" in open(os.environ["RM_CONDUCTOR_LOG"]).read(),
              "return: the Conductor log says where the leftovers went")
    # polish of design/specs/2026-11-19-run-return-reap/polish.md: SteveDesktop has no Conductor log, and every return there
    # ended "conductor log FAILED: [Errno 2]" (rm-clone-return.service, 2026-11-28)
    unit, clone = det_clone("NO_LOG_HOST")
    calls, run = sh_runner(shard_dirty=False)
    seen, ev = fake_evictor(bundle="/store/orphans/bundles/NO_LOG_HOST-1")
    nolog = os.path.join(TMP, "no_conductor_dir", "log.md")
    rc, text = DH.return_clone(unit, now=T0 + 6, runner=run, evictor=ev, busy=not_busy, log_path=nolog)
    check(rc == 0 and "no conductor log on this host" in text and "FAILED" not in text and not os.path.exists(nolog),
          "return: a host with no Conductor log says so, and is no failure (%s)" % text[-120:])

    # a bundle that cannot be made keeps the clone, loudly; an evictor that raises does too
    for what, kw in (("a failed bundle", dict(kept="the clone stayed: its bundle failed")), ("a raising evictor", dict(raises=True))):
        unit, clone = det_clone("KEEP_" + ("FAIL" if "failed" in what else "RAISE"))
        calls, run = sh_runner()
        seen, ev = fake_evictor(**kw)
        rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
        check(rc == 1 and text.startswith("KEPT") and os.path.isdir(clone) and not DH.read_record(unit).get("returned"),
              "return: %s keeps the clone, exits 1 and does not mark it returned" % what)

    # never touched
    unit, clone = det_clone("GIVEN_CLONE", how="given /somewhere")
    calls, run = sh_runner()
    seen, ev = fake_evictor()
    rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy, scan=lambda u, since=None: ([], None))
    names = [os.path.basename(c[1]) if c[0] == "python3" else c[0] for c in calls]
    check(rc == 0 and "left alone" in text and seen == [] and names == ["conversations_land.py"] and os.path.isdir(clone)
          and not DH.read_record(unit).get("returned"),
          "return: a clone the caller gave with --clone is left alone but for its transcripts (%s)" % names)
    unit, clone = det_clone("ELSEWHERE", path=os.path.join(TMP, "not_the_pool", "ELSEWHERE.det"))
    seen, ev = fake_evictor()
    rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    check("left alone" in text and seen == [] and os.path.isdir(clone), "return: a path outside <pool>/clones/<ITEM>.det is left alone")
    unit, clone = det_clone("WRONG_NAME", path=os.path.join(POOL, "clones", "SOME_OTHER_ITEM.det"))
    seen, ev = fake_evictor()
    rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    check("left alone" in text and seen == [] and os.path.isdir(clone), "return: another item's .det clone is left alone")
    unit, clone = det_clone("BUSY_ONE")
    seen, ev = fake_evictor()
    calls, run = sh_runner()
    rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=lambda c: c == clone)
    check(rc == 0 and "kept" in text and seen == [] and calls == [] and os.path.isdir(clone),
          "return: a clone a process works in is kept, and nothing is landed or synced into it")
    unit, clone = det_clone("STILL_GOING", status="running")
    seen, ev = fake_evictor()
    rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    check("kept" in text and "not finished" in text and seen == [] and os.path.isdir(clone), "return: a run not yet finished keeps its clone")
    unit, clone = det_clone("SHARED_CLONE")
    other, _ = det_clone("SHARED_CLONE", status="running", path=clone, unit="rm-detached-shared-clone-second")
    seen, ev = fake_evictor()
    rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    check("kept" in text and other in text and seen == [] and os.path.isdir(clone),
          "return: a clone another live run of the item holds is kept")
    unit, clone = det_clone("GONE_ALREADY")
    shutil.rmtree(clone)
    seen, ev = fake_evictor()
    rc, text = DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    check(rc == 0 and "already gone" in text and DH.read_record(unit).get("returned") == T0, "return: a clone already gone is just recorded")

    # --all: strays only
    stray, sclone = det_clone("STRAY_ONE")
    given, gclone = det_clone("STRAY_GIVEN", how="given " + os.path.join(POOL, "clones", "STRAY_GIVEN.det"))
    fresh, fclone = det_clone("JUST_ENDED")
    rec = DH.read_record(fresh)
    rec["ended"] = T0 + 100000 - 600           # ended ten minutes before the sweep
    DH.write_record(rec)
    seen, ev = fake_evictor()
    calls, run = sh_runner()
    rc, text = DH.return_all(runner=run, evictor=ev, busy=not_busy, now=T0 + 100000)
    check(os.path.isdir(fclone) and ("JUST_ENDED", fclone) not in seen, "return --all: a run that ended ten minutes ago is not swept")
    check(("STRAY_ONE", sclone) in seen and ("STRAY_GIVEN", gclone) not in seen and os.path.isdir(gclone) and not os.path.exists(sclone)
          and "STRAY_GIVEN" not in text, "return --all: a finished run's stray .det clone goes back, a given clone is not even visited")

    # the unit starts it, last, in a unit of its own
    calls, run = recorder()
    rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Build.", "sonnet", 600, 5, now=T0 + 99, runner=run, known=KNOWN, clone=CLONE)
    argv = calls[0][0]
    # control.py's own end receipt (launch_unit adds it: `control.py ended <run>`) is not one of the helper's steps
    rcpt = lambda a, verb: "control.py" in a and "-- %s " % verb in a     # its resolver: candidates, --, the verb
    posts = [a for a in argv if a.startswith("ExecStopPost=") and not rcpt(a, "ended")]
    check(any(a.startswith("ExecCondition=") and rcpt(a, "condition") for a in argv)
          and any(rcpt(a, "ended") for a in argv), "argv: control.py's start check and end receipt ride along")
    unit = argv[argv.index("--unit") + 1]
    check(len(posts) == 3 and posts[0].endswith("finish --unit " + unit) and "wrapup.py" in posts[1]
          and posts[2].startswith("ExecStopPost=-/usr/bin/systemd-run ") and "--no-block" in posts[2]
          and "detached_helper.py" in posts[2] and posts[2].endswith(" -- return --unit " + unit),
          "argv: the unit's third and last ExecStopPost starts the return step, detached from TimeoutStopSec=30 (%s)" % posts[-1][-90:])


def test_return_real_git():
    """Through the real Effects, Store and git: a finished run's .det clone with an unpushed commit and a dirty file leaves
    in a bundle that holds both, and a clean one leaves with none. Nothing in the real pool or store is touched."""
    pool = os.path.join(TMP, "realpool")
    os.makedirs(os.path.join(pool, "clones"))
    os.environ["RM_DETACHED_POOL"] = pool
    try:
        def git(c, *a):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=c, check=True,
                                  capture_output=True, text=True).stdout
        o = os.path.join(pool, "o.git")
        git(pool, "init", "-q", "--bare", o, "-b", "main")
        names = {}
        for item in ("REAL_LEFTOVERS", "REAL_CLEAN"):
            c = os.path.join(pool, "clones", item + ".det")
            git(pool, "clone", "-q", o, c)
            with open(os.path.join(c, item + ".txt"), "w") as f:
                f.write("base\n")
            git(c, "add", item + ".txt")
            git(c, "commit", "-qm", "base")
            git(c, "push", "-q", "origin", "HEAD")
            unit = "rm-detached-%s-1" % item.lower().replace("_", "-")
            DH.write_record({"seat": "BENCH", "item": item, "clone": c, "model": "sonnet", "max_s": 600, "budget_usd": 5.0,
                             "at": T0, "state": os.environ["RM_DISPATCHER_STATE"], "status": "finished", "unit": unit,
                             "out": os.path.join(TMP, unit + ".out"), "err": os.path.join(TMP, unit + ".err"),
                             "clone_how": "made " + c})
            names[item] = (unit, c)
        unit, c = names["REAL_LEFTOVERS"]
        with open(os.path.join(c, "work.cs"), "w") as f:
            f.write("committed work\n")
        git(c, "add", "work.cs")
        git(c, "commit", "-qm", "work")
        with open(os.path.join(c, "dirty.cs"), "w") as f:
            f.write("not committed\n")
        calls, run = sh_runner()
        rc, text = DH.return_clone(unit, now=T0, runner=run, busy=not_busy)
        b = DH.read_record(unit).get("bundle")
        check(rc == 0 and b and not os.path.exists(c), "real: the dirty clone is released with a bundle (%s)" % text[:90])
        held = []
        if b and os.path.isdir(b):
            for f in os.listdir(b):
                if f.endswith(".tar"):
                    import tarfile
                    with tarfile.open(os.path.join(b, f)) as t:
                        held += t.getnames()
        check(b and os.path.exists(os.path.join(b, "commits.bundle")) and any(n.endswith("dirty.cs") for n in held),
              "real: the bundle holds the unpushed commit and the dirty file (%s)" % held)
        unit, c = names["REAL_CLEAN"]
        rc, text = DH.return_clone(unit, now=T0, runner=run, busy=not_busy)
        check(rc == 0 and not DH.read_record(unit).get("bundle") and not os.path.exists(c),
              "real: the clean clone is released with no bundle (%s)" % text[:90])
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)


def t_a_returned_clone_takes_its_lock_file_with_it():
    """RIMMANDRAKE_CLEAN_STALE_LOCKS_AND_LEFTOVERS_OF_RETIRED_ERAS (2026-11-25: 915 <ITEM>.det.lock files with no clone
    beside them in the pool): a return that gives the clone back also removes its lock file, unless a launch holds it;
    a return that keeps the clone keeps the lock, and a lock that a launch holds stays."""
    pool = os.path.join(TMP, "lockpool")
    os.makedirs(os.path.join(pool, "clones"))
    os.environ["RM_DETACHED_POOL"] = pool
    try:
        for item, kept in (("LOCK_GIVEN_BACK", False), ("LOCK_KEPT", True)):
            unit = "rm-detached-%s-1" % item.lower().replace("_", "-")
            c = os.path.join(pool, "clones", item + ".det")
            os.makedirs(c)
            with DH.clone_lock(c):
                pass
            DH.write_record({"seat": "BENCH", "item": item, "clone": c, "model": "sonnet", "max_s": 600,
                             "budget_usd": 5.0, "at": T0, "state": os.environ["RM_DISPATCHER_STATE"], "status": "finished",
                             "unit": unit, "out": os.path.join(TMP, unit + ".out"), "err": os.path.join(TMP, unit + ".err"),
                             "clone_how": "made " + c})
            calls, run = sh_runner()
            DH.return_clone(unit, now=T0, runner=run, busy=not_busy, evictor=fake_evictor(kept="planted" if kept else None,
                                                                                          remove=not kept)[1])
            lk = DH.clone_lock_path(c)
            if kept:
                check(os.path.exists(lk), "lock: a kept clone keeps its lock file")
            else:
                check(not os.path.exists(lk), "lock: a returned clone's lock file is removed (%s)" % lk)
        held = os.path.join(pool, "clones", "HELD.det")
        with DH.clone_lock(held):
            check(DH.drop_clone_lock(held) is False and os.path.exists(DH.clone_lock_path(held)),
                  "lock: a lock that a launch holds is never removed")
        check(DH.drop_clone_lock(held) is True and not os.path.exists(DH.clone_lock_path(held)),
              "lock: a free lock is removed")
        check(DH.drop_clone_lock(held) is True, "lock: a lock file already gone is a removal, not a failure")
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)


def t_a_launch_never_holds_an_unlinked_lock_file():
    """A drop that unlinks <clone>.lock while a launch waits on it: the launch lets that file go and takes the one
    that stands now, so two launches never both hold a lock on one clone."""
    pool = os.path.join(TMP, "lockpool2")
    os.makedirs(os.path.join(pool, "clones"))
    try:
        swapped = os.path.join(pool, "clones", "SWAPPED.det")
        lk = DH.clone_lock_path(swapped)
        once = []

        def unlink_first(path):     # a drop that unlinked the file while this launch waited on it
            if not once:
                once.append(1)
                os.unlink(path)
        with DH.clone_lock(swapped, _acquired=unlink_first) as fh:
            same = os.path.exists(lk) and os.fstat(fh.fileno()).st_ino == os.stat(lk).st_ino
            check(same and once, "lock: a launch whose lock file was unlinked under it takes the file that stands now")
    finally:
        pass


def shard_line(event, **kw):
    return json.dumps(dict({"seat": "BENCH", "event": event}, **kw))


def test_origin():
    """Run as a launched run (the refusal path), whoever runs this test: the Conductor's own launch repairs the
    refusal by publishing (selftest_never_refuse_conductor.py)."""
    real_unit = os.environ.get("RM_ROLE_UNIT")
    os.environ["RM_ROLE_UNIT"] = "rm-detached-selftest-origin-caller"
    try:
        _test_origin()
    finally:
        if real_unit is None:
            os.environ.pop("RM_ROLE_UNIT", None)
        else:
            os.environ["RM_ROLE_UNIT"] = real_unit


def _test_origin():
    """The item must be filed on origin/main before a clone is made or a unit starts. The fake origin holds the lines that
    `git grep` would print; the temp repo holds the working-tree shards the refusal names."""
    item = "SOME_ITEM_TO_BUILD"
    repo = os.path.join(TMP, "originrepo")
    events = os.path.join(repo, *DH.EVENTS_REL.split("/"))
    os.makedirs(events, exist_ok=True)
    with open(os.path.join(events, "OWNER.jsonl"), "w") as f:       # filed by --owner-said: only here
        f.write(shard_line("file", id=item, title="t", seat="OWNER") + "\n")
    with open(os.path.join(events, "BENCH.jsonl"), "w") as f:       # mentions it, files something else
        f.write(shard_line("note", id=item, text="x") + "\n" + shard_line("file", id="OTHER_ITEM_ELSEWHERE") + "\n")
    real_repo, real_pool = DH.REPO, os.environ.get("RM_DETACHED_POOL")
    DH.REPO, os.environ["RM_DETACHED_POOL"] = repo, os.path.join(TMP, "originpool")
    try:
        def launch(runner, known=None, clone=CLONE, it=item):
            return DH.launch("BENCH", it, "Build.", "sonnet", 600, 5, now=T0 + 300, runner=runner, known=known or {it},
                             clone=clone)

        def reset(**kw):
            GIT_CALLS.clear()
            ORIGIN.update(dict({"events": [], "fetch_rc": 0, "grep_rc": None}, **kw))

        runs_before = len(os.listdir(DH.runs_dir()))
        # refused: not on origin/main, filed only in OWNER.jsonl; with a clone given, and with none (take_clone not reached)
        for clone in (CLONE, None):
            reset()
            calls, run = recorder()
            rc, text = launch(run, clone=clone)
            check(rc == 2 and text == "refused: %s is not on origin/main; to pass, run in %s: ./publish -m \"ledger: %s filed\" "
                  "%s/OWNER.jsonl" % (item, repo, item, DH.EVENTS_REL),
                  "origin: refused, exit 2, one line naming the shard that holds the event (clone=%s): %s" % (bool(clone), text))
            check(calls == [] and len(os.listdir(DH.runs_dir())) == runs_before,
                  "origin: refused before any clone or unit, no record written (clone=%s)" % bool(clone))
        check([c[0][:2] for c in GIT_CALLS] == [["git", "fetch"]] + [["git", "grep"]] and GIT_CALLS[0][1].get("cwd") == repo,
              "origin: one fetch, then one search, in the repo")
        check(GIT_CALLS[1][0][-4:] == [DH.ORIGIN_REF, "--", DH.EVENTS_REL, DH.LEGACY_EVENTS_REL]
              and item in GIT_CALLS[1][0],
              "origin: the search is of every shard under the events dir and the legacy events.jsonl at origin/main, for the id (%s)"
              % GIT_CALLS[1][0][-4:])
        # a lookalike on origin does not file it: a note that mentions it, a spawn whose `from` is it, a longer id
        reset(events=[shard_line("note", id=item, text="x"), shard_line("spawn", **{"from": item, "name": "CHILD_OF_IT", "for": "BENCH"}),
                      shard_line("file", id=item + "_TWO", title="t")])
        calls, run = recorder()
        rc, text = launch(run)
        check(rc == 2 and "is not on origin/main" in text and calls == [],
              "origin: a note, a spawn's `from` and a longer id are not the item (%s)" % text[:60])
        # a second shard holding it is named too
        with open(os.path.join(events, "RUNNER.jsonl"), "w") as f:
            f.write(shard_line("spawn", **{"from": "X", "name": item, "for": "BENCH"}) + "\n")
        reset()
        rc, text = launch(recorder()[1])
        check(rc == 2 and text.endswith('filed" %s/OWNER.jsonl %s/RUNNER.jsonl' % (DH.EVENTS_REL, DH.EVENTS_REL)),
              "origin: every local shard that holds it is named (%s)" % text[-70:])
        # nowhere locally either: said, not guessed
        reset()
        rc, text = launch(recorder()[1], known={"GHOST_ITEM_IN_NO_SHARD"}, it="GHOST_ITEM_IN_NO_SHARD")
        check(rc == 2 and "is not on origin/main; no local shard holds it either" in text, "origin: no shard holds it: %s" % text)
        # a failed fetch: said on a refusal (origin/main may be stale), not on a pass
        reset(fetch_rc=1)
        rc, text = launch(recorder()[1])
        check(rc == 2 and "fetch exit 1" in text and "may be stale" in text and text.count("\n") == 0,
              "origin: a failed fetch is named on the same refusal line (%s)" % text[-70:])
        reset(fetch_rc=1, events=[shard_line("file", id=item, title="t")])
        calls, run = recorder()
        rc, text = launch(run)
        check(rc == 0 and "fetch" not in text and calls and calls[0][0][0] == "systemd-run",
              "origin: the item found on origin/main is allowed even when the fetch failed (%s)" % text[:40])
        # an unreadable git is a refusal, not a pass
        reset(grep_rc=128)
        calls, run = recorder()
        rc, text = launch(run)
        check(rc == 2 and "cannot read origin/main" in text and calls == [], "origin: git grep failing is a refusal, not a pass (%s)" % text[:70])
        # allowed: filed on origin/main as a `file` event (compact and spaced JSON), one fetch then one search, the unit starts
        for line in (json.dumps({"seat": "OWNER", "event": "file", "id": item, "title": "t"}),
                     json.dumps({"seat": "OWNER", "event": "file", "id": item, "title": "t"}, separators=(",", ":"))):
            reset(events=[shard_line("note", id=item, text="x"), line])
            calls, run = recorder()
            rc, text = launch(run)
            check(rc == 0 and calls and calls[0][0][0] == "systemd-run" and "DETACHED " in text and
                  [c[0][:2] for c in GIT_CALLS] == [["git", "fetch"], ["git", "grep"]],
                  "origin: filed on origin/main -> allowed, the unit starts (%s)" % text[:40])
        # allowed: a `spawn` event carries the id in `name` (RUNNER spawns files nothing with an id)
        spawned = "SPAWNED_BY_RUNNER_FIX_X"
        reset(events=[shard_line("spawn", **{"from": item, "name": spawned, "for": "BENCH", "title": "t"})])
        calls, run = recorder()
        rc, text = launch(run, known={spawned}, it=spawned)
        check(rc == 0 and calls and calls[0][0][0] == "systemd-run" and ("--unit" in calls[0][0]),
              "origin: a spawn event whose name is the item files it -> allowed (%s)" % text[:40])
        reset(events=[shard_line("spawn", **{"from": spawned, "name": "CHILD_OF_SPAWNED", "for": "BENCH"})])
        rc, text = launch(recorder()[1], known={spawned}, it=spawned)
        check(rc == 2 and "is not on origin/main" in text, "origin: being only the `from` of a spawn does not file it")
    finally:
        DH.REPO = real_repo
        if real_pool is None:
            os.environ.pop("RM_DETACHED_POOL", None)
        else:
            os.environ["RM_DETACHED_POOL"] = real_pool
        ORIGIN.update({"events": None, "fetch_rc": 0, "grep_rc": None})


def units_runner(states, log=None):
    """Answers `systemctl --user show -p ActiveState` from `states` (unit -> state; absent = not-found) and the origin check;
    any other call (./sync, scratch_clone, systemd-run) is logged and succeeds."""
    log = [] if log is None else log

    def run(argv, **kw):
        if argv[:2] in (["git", "fetch"], ["git", "grep"]):
            return fake_origin_git(argv, kw)
        if argv[:3] == ["systemctl", "--user", "show"]:
            u = argv[-1]
            if states.get(u, "") is None:       # systemd says it has no such unit (a collected one)
                r = R(1, "")
                r.stderr = "Unit %s not found." % u
                return r
            if u in states:
                return R(0, states[u] + "\n") if "ActiveState" in argv else R(0, "loaded\n")
            return R(0, "inactive\n") if "ActiveState" in argv else R(0, "not-found\n")
        log.append((list(argv), kw))
        if argv and argv[0] == "python3" and "scratch_clone.py" in argv[1] and argv[2:3] == ["clone"]:  # a fresh clone at --name
            os.makedirs(os.path.join(POOL, "clones", argv[argv.index("--name") + 1], ".git"), exist_ok=True)
            open(os.path.join(POOL, "clones", argv[argv.index("--name") + 1], "sync"), "w").close()
        return R(0, "")
    return log, run


def test_midreturn():
    os.environ["RM_DETACHED_POOL"] = POOL
    real_wait = getattr(DH, "RETURN_WAIT_S", None)
    try:
        _test_midreturn()
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
        if real_wait is not None:
            DH.RETURN_WAIT_S = real_wait


def keeping_returner(text):
    """Stands for return_clone when it keeps the clone again: records `text` as the run's steps, never `returned`."""
    seen = []

    def ret(unit, now=None, runner=None, root=None, **kw):
        seen.append(unit)
        rec = DH.read_record(unit, root)
        rec["return_steps"] = [text]
        DH.write_record(rec, root)
        return 1, text
    return seen, ret


def giving_returner():
    """Stands for return_clone when it gives the clone back: the clone goes and the record reads returned."""
    seen = []

    def ret(unit, now=None, runner=None, root=None, **kw):
        seen.append(unit)
        rec = DH.read_record(unit, root)
        if os.path.isdir(rec["clone"]):
            shutil.rmtree(rec["clone"])
        rec.update(returned=now or T0, return_steps=["bundle none (nothing left to bundle)"])
        DH.write_record(rec, root)
        return 0, "RETURNED %s: bundle none (nothing left to bundle)" % unit
    return seen, ret


def _kept_launch(item, states, returner, sleep=lambda s: None):
    """A launch of `item` with DH.CLONE_RETURNER standing in for return_clone, in the test pool."""
    real_pool, real_ret = os.environ.get("RM_DETACHED_POOL"), getattr(DH, "CLONE_RETURNER", None)
    os.environ["RM_DETACHED_POOL"] = POOL
    DH.CLONE_RETURNER = returner
    ORIGIN.update({"events": [json.dumps({"seat": "BENCH", "event": "file", "id": item, "title": "t"})]})
    log, run = units_runner(states)
    try:
        rc, text = _mr_launch(item, run, sleep)
    finally:
        DH.CLONE_RETURNER = real_ret
        ORIGIN.update({"events": None, "fetch_rc": 0, "grep_rc": None})
        if real_pool is None:
            os.environ.pop("RM_DETACHED_POOL", None)
        else:
            os.environ["RM_DETACHED_POOL"] = real_pool
    return rc, text, log


def t_a_kept_clone_is_returned_by_the_launch():
    """Boundary page design/specs/2026-11-21-launch-returns-a-kept-clone/boundary.md. Measured 2026-11-21 1:40 PM PST:
    four finished Pyrelands runs held RIMMANDRAKE_ROUTE_PYRELANDS_VISIT_THREE_FAILURES_BACK.det, each return had kept it
    ("a process is working in it": a sibling run was still in it), and the tick's launch was refused twice."""
    os.environ["RM_DETACHED_POOL"] = POOL
    try:
        item = "KEPT_CLONE_RETURNED_BY_LAUNCH"
        u1, clone = det_clone(item, status="finished")
        u2, _ = det_clone(item, status="finished", path=clone)
        os.makedirs(os.path.join(clone, ".git"), exist_ok=True)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
    seen, ret = giving_returner()
    rc, text, log = _kept_launch(item, {}, ret)
    check(rc == 0 and sorted(seen) == sorted([u1, u2]) and len(_mr_starts(log)) == 1,
          "kept: the launch runs each kept holder's return itself, once, and goes on (rc %s, returned %s): %s"
          % (rc, seen, text[:160]))
    check(text.count("NOTE (form, repaired): ") >= 1 and u1 in text and u2 in text,
          "kept: the launch text carries one form NOTE naming each unit it returned: %s" % text[-300:])


def t_a_return_that_keeps_again_is_refused_with_its_reason():
    os.environ["RM_DETACHED_POOL"] = POOL
    try:
        item = "KEPT_CLONE_KEPT_AGAIN"
        unit, clone = det_clone(item, status="finished")
        os.makedirs(os.path.join(clone, ".git"), exist_ok=True)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
    why = "kept %s: a process is working in it" % clone
    seen, ret = keeping_returner(why)
    rc, text, log = _kept_launch(item, {}, ret)
    check(rc == 2 and seen == [unit] and "return --unit " + unit in text and "--clone " + clone in text
          and "a process is working in it" in text and _mr_starts(log) == [] and _mr_syncs(log) == [],
          "kept: a return that keeps the clone again is refused once, naming return, --clone and its reason: %s" % text[:300])


def t_a_live_or_dead_holder_is_never_returned_by_the_launch():
    os.environ["RM_DETACHED_POOL"] = POOL
    try:
        item = "KEPT_CLONE_BESIDE_A_LIVE_RUN"
        kept, clone = det_clone(item, status="finished")
        live, _ = det_clone(item, status="running", path=clone)
        dead_item = "KEPT_CLONE_DEAD_RUN"
        dead, dclone = det_clone(dead_item, status="running")
        returning_item = "KEPT_CLONE_STILL_RETURNING"
        ret_unit, rclone = det_clone(returning_item, status="finished")
        for c in (clone, dclone, rclone):
            os.makedirs(os.path.join(c, ".git"), exist_ok=True)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
    seen, ret = giving_returner()
    rc, text, log = _kept_launch(item, {live: "active"}, ret)
    check(rc == 2 and seen == [] and live in text and _mr_starts(log) == [],
          "kept: a live run beside a kept one: no return runs, refused at once: %s" % text[:160])
    rc, text, log = _kept_launch(dead_item, {}, ret)
    check(rc == 2 and seen == [] and "finish --unit " + dead in text and _mr_starts(log) == [],
          "kept: a dead run (finish never ran) is never returned by the launch: %s" % text[:160])
    real_wait = DH.RETURN_WAIT_S
    DH.RETURN_WAIT_S = 0
    try:
        rc, text, log = _kept_launch(returning_item, {ret_unit + "-return": "active"}, ret)
    finally:
        DH.RETURN_WAIT_S = real_wait
    check(rc == 2 and seen == [] and ret_unit + "-return" in text,
          "kept: a run still giving the clone back is waited for, never returned again: %s" % text[:160])


def t_a_kept_return_records_why():
    os.environ["RM_DETACHED_POOL"] = POOL
    try:
        # a long pool path, as at ./publish's checkout: the reason must survive the refusal's clip
        unit, clone = det_clone("KEPT_RETURN_RECORDS_WHY_BUSY_ON_A_LONG_POOL_PATH" + "_LONG" * 24)
        rc, text = DH.return_clone(unit, now=T0 + 10, runner=units_runner({})[1], evictor=fake_evictor()[1],
                                   busy=lambda c: True, scan=lambda u, since=None: ([], ""))
        rec = DH.read_record(unit)
        check("a process is working in it" in " ".join(rec.get("return_steps") or []) and not rec.get("returned"),
              "kept: a busy return writes its reason into return_steps, never returned: %s" % rec.get("return_steps"))
        held = DH.clone_holders(clone, units_runner({})[1], now=T0 + 20)
        check(held and "left no steps" not in held[0][2] and "a process is working in it" in held[0][2],
              "kept: the later refusal names why the return kept it: %s" % (held[0][2][:200] if held else held))
        unit, clone = det_clone("KEPT_RETURN_RECORDS_WHY_MATE")
        mate, _ = det_clone("KEPT_RETURN_RECORDS_WHY_MATE", status="running", path=clone)
        DH.return_clone(unit, now=T0 + 10, runner=units_runner({mate: "active"})[1], evictor=fake_evictor()[1],
                        busy=not_busy)
        rec = DH.read_record(unit)
        check(mate in " ".join(rec.get("return_steps") or []) and not rec.get("returned"),
              "kept: a return kept for a live mate names the mate in return_steps: %s" % rec.get("return_steps"))
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)


def t_a_launch_failed_record_whose_unit_came_up_holds_its_clone():
    """RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE: on 2026-11-21 six runs of one item shared one pool clone.
    launch() writes `launch_failed` when systemd-run does not answer and systemd reads the unit dead at that instant;
    the unit may still come up after. clone_holders then skipped the record, so the next tick launched into the clone a
    live run held. A launch_failed record counts as a holder exactly when systemd reads its unit up."""
    os.environ["RM_DETACHED_POOL"] = POOL
    try:
        cases = 0
        for st, held_want in (("active", True), ("activating", True), ("deactivating", True), ("reloading", True),
                              ("inactive", False), ("failed", False), (None, False), ("absent", False)):
            item = "LAUNCH_FAILED_UNIT_" + st.upper() if st else "LAUNCH_FAILED_UNIT_COLLECTED"
            unit, clone = det_clone(item, status="launch_failed")
            states = {} if st in (None, "absent") else {unit: st}
            if st is None:
                states = {unit: None}       # systemd: Unit not found
            held = DH.clone_holders(clone, units_runner(states)[1], now=T0 + 20)
            mine = [h for h in held if h[0] == unit]
            ok = bool(mine) == held_want and (not mine or (not mine[0][1] and " in it; " in mine[0][2]))
            live = DH.live_holders(clone, units_runner(states)[1], now=T0 + 20)
            ok = ok and ((unit in live) == held_want)
            check(ok, "launch_failed+unit %s: clone held=%s (want %s), live_holders=%s: %s"
                  % (st, bool(mine), held_want, unit in live, mine[0][2][:120] if mine else "-"))
            cases += 1
        print("launch_failed holder sweep: %d cases read" % cases)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)


def _mr_launch(item, run, sleep=None, clone=None):
    kw = {} if sleep is None else {"sleep": sleep}
    try:
        return DH.launch("BENCH", item, "Build.", "sonnet", None, 5, now=T0 + 900, runner=run, known={item}, clone=clone, **kw)
    except TypeError:               # a launch with no wait at all (the base): run its real path, so the race shows
        return DH.launch("BENCH", item, "Build.", "sonnet", None, 5, now=T0 + 900, runner=run, known={item}, clone=clone)


def _mr_starts(log):
    return [c for c in log if c[0][:1] == ["systemd-run"]]


def _mr_syncs(log):
    return [c for c in log if c[0][:1] == ["./sync"]]


def _test_midreturn():
    global ORIGIN
    # 1. the race as measured: the run before has FINISHED (Conductor log line written) and its return unit is still
    # bundling. Launch must wait, see the record returned and the clone gone, then make a fresh clone, never ./sync the old one.
    item = "RACE_ITEM_RETURNING"
    ORIGIN.update({"events": [json.dumps({"seat": "BENCH", "event": "file", "id": item, "title": "t"})]})
    unit, clone = det_clone(item, status="finished")
    os.makedirs(os.path.join(clone, ".git"), exist_ok=True)
    states = {unit: "inactive", unit + "-return": "active"}
    log, run = units_runner(states)
    slept = []

    def sleep(s):                   # the return lands while launch waits
        slept.append(s)
        if len(slept) == 2:
            shutil.rmtree(clone)
            rec = DH.read_record(unit)
            rec["returned"] = T0 + 905
            DH.write_record(rec)
            states[unit + "-return"] = "inactive"
    rc, text = _mr_launch(item, run, sleep)
    check(rc == 0 and len(slept) >= 2 and _mr_syncs(log) == [] and len(_mr_starts(log)) == 1 and "made " in text,
          "midreturn: a launch while the clone is being returned waits for the return, then makes a fresh clone "
          "(rc %s, slept %d, syncs %d): %s" % (rc, len(slept), len(_mr_syncs(log)), text[:120]))
    # 2. still returning when the wait runs out: refused before any sync or unit, naming the return unit and what passes
    item = "RACE_ITEM_STILL_RETURNING"
    ORIGIN.update({"events": [json.dumps({"seat": "BENCH", "event": "file", "id": item, "title": "t"})]})
    unit, clone = det_clone(item, status="finished")
    os.makedirs(os.path.join(clone, ".git"), exist_ok=True)
    log, run = units_runner({unit: "inactive", unit + "-return": "active"})
    DH.RETURN_WAIT_S = 30
    rc, text = _mr_launch(item, run, lambda s: None)
    check(rc == 2 and text.startswith("refused:") and unit + "-return" in text and "launch again" in text
          and _mr_syncs(log) == [] and _mr_starts(log) == [] and os.path.isdir(clone),
          "midreturn: a clone still returning after the wait is refused, nothing synced or started: %s" % text[:160])
    # 2b. the unit itself still deactivating (finish, wrapup and the return's start are its ExecStopPost) also waits
    log, run = units_runner({unit: "deactivating"})
    rc, text = _mr_launch(item, run, lambda s: None)
    check(rc == 2 and "deactivating" in text and _mr_starts(log) == [],
          "midreturn: a finished run whose unit is still in its stop steps holds the clone: %s" % text[:140])
    # 3. a live run holds it: refused at once (no waiting on a run that may last hours)
    item = "RACE_ITEM_LIVE_RUN"
    ORIGIN.update({"events": [json.dumps({"seat": "BENCH", "event": "file", "id": item, "title": "t"})]})
    unit, clone = det_clone(item, status="running")
    os.makedirs(os.path.join(clone, ".git"), exist_ok=True)
    log, run = units_runner({unit: "active"})
    slept = []
    rc, text = _mr_launch(item, run, slept.append)
    check(rc == 2 and unit in text and "running" in text and slept == [] and _mr_starts(log) == [] and _mr_syncs(log) == [],
          "midreturn: a clone a live run holds is refused at once: %s" % text[:140])
    # 4. a dead run (record 'running', unit gone: the 2026-11-14 stale records) is refused with the finish/return commands
    log, run = units_runner({})
    rc, text = _mr_launch(item, run, slept.append)
    check(rc == 2 and "finish --unit " + unit in text and "return --unit " + unit in text and _mr_starts(log) == [],
          "midreturn: a dead run's clone is refused, naming finish then return: %s" % text[:160])
    check(DH.live_status(DH.read_record(unit), runner=run, now=T0 + 900) == "dead"
          if hasattr(DH, "live_status") else False, "midreturn: a run whose unit is gone reads 'dead'")
    st = DH.status(runner=run)
    line = [ln for ln in st.splitlines() if unit in ln]
    check(line and "running" not in line[0].split("item")[0] and "dead" in line[0].lower(),
          "midreturn: status never reads 'running' for a run whose unit is gone: %s" % (line[0][:120] if line else st[:120]))
    log, run = units_runner({unit: None})
    check(DH.live_status(DH.read_record(unit), runner=run, now=T0 + 900) == "dead"
          if hasattr(DH, "live_status") else False, "midreturn: a run whose unit systemd no longer knows (not-found) reads 'dead'")
    # 4b. a fresh 'launching' record (systemd-run not yet returned) is not dead
    young = {"status": "launching", "unit": "rm-young", "at": T0 + 890}
    check(hasattr(DH, "live_status") and DH.live_status(young, runner=run, now=T0 + 900) == "launching",
          "midreturn: a record launching a few seconds ago is not called dead")
    # 4c. a dead run no longer blocks another run's return of the same clone
    mate, _ = det_clone(item, status="finished", path=clone)
    rc, text = DH.return_clone(mate, now=T0 + 950, runner=run, evictor=fake_evictor()[1], busy=not_busy)
    check(text.startswith("RETURNED") and unit not in text,
          "midreturn: a dead run's stale record does not keep another run's clone: %s" % text[:120])
    # 5. a clone its return KEPT (a bundle failed): refused, naming return --unit and the --clone escape
    item = "RACE_ITEM_KEPT"
    ORIGIN.update({"events": [json.dumps({"seat": "BENCH", "event": "file", "id": item, "title": "t"})]})
    unit, clone = det_clone(item, status="finished")
    os.makedirs(os.path.join(clone, ".git"), exist_ok=True)
    log, run = units_runner({})
    real_returner = getattr(DH, "CLONE_RETURNER", None)
    DH.CLONE_RETURNER = keeping_returner("KEPT %s: bundle failed" % unit)[1]   # the launcher's own return keeps it again
    try:
        rc, text = _mr_launch(item, run, lambda s: None)
    finally:
        DH.CLONE_RETURNER = real_returner
    check(rc == 2 and "return --unit " + unit in text and "--clone " + clone in text and _mr_starts(log) == [],
          "midreturn: a clone its return kept is refused, naming return and --clone: %s" % text[:160])
    rc, text = _mr_launch(item, run, lambda s: None, clone=clone)
    check(rc == 0 and len(_mr_starts(log)) == 1, "midreturn: --clone takes a kept clone as it stands: %s" % text[:80])
    # 5b. a returned record and an old finished one whose clone is gone do not block: the clone is simply reused
    item = "RACE_ITEM_CLEAR"
    ORIGIN.update({"events": [json.dumps({"seat": "BENCH", "event": "file", "id": item, "title": "t"})]})
    unit, clone = det_clone(item, status="finished")
    rec = DH.read_record(unit)
    rec["returned"] = T0
    DH.write_record(rec)
    os.makedirs(os.path.join(clone, ".git"), exist_ok=True)
    open(os.path.join(clone, "sync"), "w").close()   # a whole clone has its ./sync
    log, run = units_runner({})
    rc, text = _mr_launch(item, run, lambda s: None)
    check(rc == 0 and len(_mr_syncs(log)) == 1 and "reused " in text, "midreturn: a returned run's clone is reused: %s" % text[:80])
    # 6. the stop steps run when the clone is gone: the working directory carries systemd's '-' (missing is not fatal)
    argv = ([c for c in log if c[0][:1] == ["systemd-run"]] or [([], {})])[-1][0]
    check("--working-directory" not in argv and "WorkingDirectory=-" + clone in argv,
          "midreturn: the unit's WorkingDirectory is '-'-prefixed, so ExecStopPost survives a gone clone (measured: runs in /)")
    # 7. finish on a run whose clone is gone records it finished and logs it; no note is attempted in a missing dir
    unit, clone = det_clone("RACE_ITEM_GONE_FINISH", status="running")
    shutil.rmtree(clone)
    calls = []

    def frun(argv, **kw):
        if kw.get("cwd") and not os.path.isdir(kw["cwd"]):
            raise FileNotFoundError(kw["cwd"])
        calls.append(argv)
        return R(0, "")
    try:
        rc, text = DH.finish(unit, now=T0 + 999, env={}, runner=frun)
    except Exception as e:  # noqa: BLE001
        rc, text = 99, "raised %r" % e
    check(rc == 0 and DH.read_record(unit)["status"] == "finished" and "gone" in text,
          "midreturn: finish records a run whose clone is gone, and says so: %s" % text[:120])
    ORIGIN.update({"events": None, "fetch_rc": 0, "grep_rc": None})


def _claude_json(total=1.25, models=(("claude-opus-5-5", 1.0), ("claude-haiku-5-5", 0.25)), result="Built it."):
    """A claude -p result in the key order measured 2026-11-15 (total_cost_usd near the head, result near the end)."""
    d = {"duration_api_ms": 1, "stop_reason": "end_turn", "session_id": "s"}
    if total is not None:
        d["total_cost_usd"] = total
    d["usage"] = {"input_tokens": 10, "output_tokens": 5, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    if models is not None:
        d["modelUsage"] = {m: {"inputTokens": 1, "outputTokens": 0, "cacheReadInputTokens": 0,
                               "cacheCreationInputTokens": 0, "costUSD": c} for m, c in models}
    d.update(is_error=False, subtype="success", result=result, type="result", uuid="u")
    return json.dumps(d)


def _overwrite_head(text, head):
    """What systemd's StandardOutput=file: did: a later writer starts at offset 0 and writes over the first bytes."""
    return head + text[len(head):] if len(head) < len(text) else head


def test_result_kept_whole():
    """RIMMANDRAKE_KEEP_RUN_RESULT_WHOLE_FINISH_WRITES_OVER (measured 2026-11-15: 238 of 248 result files began
    "FINISHED rm-detached-...", total_cost_usd gone)."""
    calls, run = recorder()
    DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "opus", 600, 15, now=T0 + 3, runner=run, known=KNOWN, clone=CLONE)
    argv = calls[0][0]
    unit = argv[argv.index("--unit") + 1]
    rec = DH.read_record(unit)
    check(not any(a.startswith(("StandardOutput=file:", "StandardError=file:")) for a in argv)
          and "StandardOutput=append:" + rec["out"] in argv and "StandardError=append:" + rec["err"] in argv,
          "whole: the unit's out and err are opened append:, never file: (a later writer cannot overwrite the head)")
    # the finish step's own line: run main's finish path in a child whose stdout and stderr are the result file opened
    # at offset 0 without O_APPEND, exactly as systemd's file: hands it to every ExecStopPost
    body = _claude_json()
    with open(rec["out"], "w") as f:
        f.write(body)
    child = ("import sys; sys.path.insert(0, %r); import detached_helper as DH\n"
             "DH.finish = lambda unit, **k: (0, 'FINISHED %%s: scope gone; note exit 0; ' %% unit + 'x' * 400)\n"
             "sys.exit(DH.main(['finish', '--unit', %r]))\n" % (HERE, unit))
    fd = os.open(rec["out"], os.O_WRONLY)
    try:
        p = subprocess.run([sys.executable, "-c", child], stdout=fd, stderr=fd, stdin=subprocess.DEVNULL, timeout=60,
                           env=dict(os.environ))
    finally:
        os.close(fd)
    with open(rec["out"]) as f:
        after = f.read()
    try:
        whole = json.loads(after) == json.loads(body)
    except ValueError:
        whole = False
    check(p.returncode == 0 and whole, "whole: the finish line never lands in the result file (it begins %r)" % after[:40])
    try:
        with open(DH.finish_log_path(unit)) as f:
            flog = f.read()
    except (AttributeError, OSError):
        flog = ""
    check("FINISHED " + unit in flog, "whole: the finish line goes to the run's own finish log instead")
    # the record carries the measured dollars and tokens, read before anything else touches the file
    fcalls, frun = recorder(out="PUBLISHED abcdef1234567")
    DH.finish(unit, now=T0 + 900, env={"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"},
              runner=frun)
    r2 = DH.read_record(unit)
    check(r2.get("cost_usd") == 1.25 and isinstance(r2.get("tokens"), int) and r2.get("token_unit") == "weighted_v2",
          "cost: finish records claude's total_cost_usd and the weighted_v2 tokens (%s, %s %s)"
          % (r2.get("cost_usd"), r2.get("tokens"), r2.get("token_unit")))
    # a result whose model is not in role_launch.MODEL_PRICES is UNMEASURED by name, never weighed as another model
    nop = os.path.join(TMP, "noprice.out")
    with open(nop, "w") as f:
        json.dump({"result": "x", "usage": {"input_tokens": 10, "output_tokens": 5, "cache_creation_input_tokens": 0,
                                            "cache_read_input_tokens": 0}}, f)
    nrec = {"out": nop, "err": nop + ".err", "model": "claude-nonesuch-9-9"}
    _, ntok, _ = DH.outcome(nrec, {"SERVICE_RESULT": "success"})
    check(ntok is None and "claude-nonesuch-9-9" in (nrec.get("unknown_model") or ""),
          "cost: a model not in the price table is UNMEASURED by name (%s, %r)" % (ntok, nrec.get("unknown_model")))
    nt = non_systemctl(fcalls)[0][0]
    nt = nt[nt.index("--text") + 1]
    # the owner, 2026-11-16 1:08 PM PST: "Please speak in terms of weighted tokens not money." The record keeps its
    # dollars; the Conductor log line says weighted tokens and no dollar figure (RIMMANDRAKE_ENACT_TOKENS_NOT_DOLLARS_
    # NO_LIVE_HOLD). The item note, which a resumed or continued run reads, carries no spend figure at all
    # (RIMMANDRAKE_HIDE_CAP_STOP_FROM_RESUMED_RUN_READER_TRIMMED)
    with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
        clog = [ln for ln in f.read().splitlines() if unit in ln and "DETACHED RUN ENDED" in ln]
    check(clog and "weighted tokens" in clog[-1] and not re.search(r"USD|\$\s*\d", clog[-1]),
          "cost: the log line says weighted tokens, never a dollar figure (%s)" % (clog[-1][:160] if clog else "no line"))
    check("weighted tokens" not in nt and not re.search(r"USD|\$\s*\d", nt),
          "cost: the item note carries no spend figure (%s)" % nt[:160])
    # the pure readers
    check(DH.result_cost(json.loads(_claude_json(total=None))) == (1.25, "sum of modelUsage costUSD"),
          "cost: no total_cost_usd -> the sum of modelUsage costUSD (equal on the 10 whole files of 2026-11-15)")
    check(DH.result_cost(json.loads(_claude_json(total=None, models=None)))[0] is None
          and DH.result_cost(None)[0] is None and DH.result_cost({"total_cost_usd": True})[0] is None,
          "cost: no dollars in the result -> None (UNMEASURED), never 0")
    head = "FINISHED %s: scope ...; publish 88d758f130\n" % unit
    lost_total = _overwrite_head(_claude_json(), head[:120])
    check(DH.recover_cost(lost_total) == (1.25, "sum of modelUsage costUSD in the surviving tail"),
          "recover: total overwritten, modelUsage whole -> its sum (%s)" % (DH.recover_cost(lost_total),))
    lost_all = _overwrite_head(_claude_json(), head + "y" * (_claude_json().index('"is_error"') - len(head)))
    check(DH.recover_cost(lost_all)[0] is None and "UNMEASURED" in DH.recover_cost(lost_all)[1],
          "recover: total and modelUsage overwritten -> UNMEASURED, never one model's costUSD as the total")
    tail_total = 'FINISHED x\n', '"session_id":"s","total_cost_usd":2.5,"usage":{}}'
    check(DH.recover_cost("".join(tail_total)) == (2.5, "total_cost_usd in the surviving tail"),
          "recover: total_cost_usd survives -> it")
    sneaky = _overwrite_head(_claude_json(total=None, models=None, result='I saw "total_cost_usd": 9.0 here'), head[:60])
    check(DH.recover_cost(sneaky)[0] is None, "recover: a total_cost_usd quoted inside the result text is not a measurement")
    check(DH.recover_cost(_claude_json()) == (1.25, "total_cost_usd"), "recover: a whole file -> its total")
    # the backfill of runs finished before this: what survives is read back, the rest marked UNMEASURED, nothing guessed
    broot = os.path.join(TMP, "backfill")
    old = {"lost_total": lost_total, "lost_all": lost_all, "empty": ""}
    for name, body in list(old.items()) + [("recent", lost_total)]:
        out = os.path.join(broot, name + ".out.json")
        os.makedirs(broot, exist_ok=True)
        with open(out, "w") as f:
            f.write(body)
        DH.write_record({"unit": name, "status": "finished", "out": out,
                         "ended": T0 + (9000 if name == "recent" else 0)}, root=broot)
    rc, said = DH.backfill_cost(root=broot, now=T0 + 9100)
    check(rc == 0 and "1 measured, 2 UNMEASURED, 1 ended under an hour ago" in said
          and "cost_usd" not in DH.read_record("lost_total", root=broot),
          "backfill: a dry run counts and writes nothing (%s)" % said.splitlines()[0])
    DH.backfill_cost(apply=True, root=broot, now=T0 + 9100)
    got = {n: DH.read_record(n, root=broot).get("cost_usd") for n in list(old) + ["recent"]}
    check(got == {"lost_total": 1.25, "lost_all": "UNMEASURED", "empty": "UNMEASURED", "recent": None},
          "backfill: --apply writes the recovered dollars and UNMEASURED, and leaves a run that just ended (%s)" % got)


def scope_runner(kill_out, kill_rc=1, stop_out="", stop_rc=5, state="inactive"):
    said = []

    def run(argv, **kw):
        said.append(argv)
        if argv[:3] == ["systemctl", "--user", "kill"]:
            return R(kill_rc, kill_out)
        if argv[:3] == ["systemctl", "--user", "stop"]:
            return R(stop_rc, stop_out)
        if argv[:3] == ["systemctl", "--user", "show"]:
            return R(0, state)
        return R(0, "")
    return said, run


def test_scope_quiet_when_gone():
    """RIMMANDRAKE_QUIET_CLEAN_FINISH_SCOPE_ALREADY_GONE: claude left its scope and systemd collected it, so a clean
    finish read 'kill ... exit 1: Failed to kill unit ...: Unit ... not loaded.; stop ... exit 5' on every run."""
    sc = "claude-seat-BENCH-u.scope"
    _, run = scope_runner("Failed to kill unit %s: Unit %s not loaded." % (sc, sc), 1,
                          "Failed to stop %s: Unit %s not loaded." % (sc, sc), 5)
    line = DH.stop_scope("BENCH", "u", run)
    check("already gone" in line and "Failed" not in line and "exit" not in line and "FAILED" not in line,
          "scope: a scope systemd no longer has reads clean (%s)" % line)
    said, run = scope_runner("Failed to kill unit %s: Access denied" % sc, 1, "", 0, "active")
    line = DH.stop_scope("BENCH", "u", run)
    check("FAILED" in line and "Access denied" in line and any(a[:3] == ["systemctl", "--user", "stop"] for a in said),
          "scope: a kill that fails any other way stays loud, and the stop is still tried (%s)" % line[:90])
    said, run = scope_runner("", 0, "", 0, "inactive")
    line = DH.stop_scope("BENCH", "u", run)
    check("FAILED" not in line and "kill" in line and "inactive" in line,
          "scope: a scope that was still there is killed and said so (%s)" % line[:90])


def test_hook_points_here():
    hook = os.path.join(HERE, "..", "..", "..", ".claude", "hooks", "block_agent_over_slots.py")
    with open(hook, encoding="utf-8") as f:
        src = f.read()
    check("detached_helper.py launch" in src, "hook: the drain refusal names detached_helper.py launch")


def test_owed_close():
    """RIMMANDRAKE_FLAG_DETACHED_SUCCESS_LEAVING_ITEM_OPEN: a run that ends success with its item still open says so."""
    foot = DH.brief_message("b", "SOME_ITEM_TO_BUILD", "BENCH", "C")
    check("cli.py claim SOME_ITEM_TO_BUILD" in foot and "cli.py close SOME_ITEM_TO_BUILD --sha" in foot
          and DH.LEFT_OPEN in foot, "owed: the brief says claim at start, close or note LEFT OPEN: at the end")
    check("cli.py wait SOME_ITEM_TO_BUILD --until" in foot and "left_open_continue.py" in foot,
          "owed: the brief says to put a dated wait on an item whose left work is the owner's or the Conductor's "
          "(RIMMANDRAKE_TEACH_HELPER_WAIT_OWNERS_TURN_RELAUNCHED_FABLE)")
    ok_env = {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"}

    def ended(state, notes, env=None, item="SOME_ITEM_TO_BUILD", unreadable=False, report=None, rest=None):
        unit, _ = det_clone(item, status="running", path=CLONE)
        with open(os.path.join(TMP, unit + ".out"), "w") as f:
            json.dump({"result": report or "Fixed 17 gaps; PUBLISHED abc.", "usage": {"input_tokens": 1, "output_tokens": 1}}, f)
        open(os.environ["RM_CONDUCTOR_LOG"], "w").close()
        calls, run = recorder(out="PUBLISHED abcdef1234567")
        seen = []

        def reader(clone, it):
            seen.append((clone, it))
            return None if unreadable else {"state": state, "notes": notes, "rest": dict(rest, unit=unit) if rest else {}}
        DH.finish(unit, now=T0 + 900, env=ok_env if env is None else env, runner=run, item_reader=reader)
        note = [c[0] for c in non_systemctl(calls) if c[0][2:4] == ["note", item]]
        with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
            log = f.read()
        return unit, (note[0][note[0].index("--text") + 1] if note else ""), log, DH.read_record(unit), seen

    line = "item SOME_ITEM_TO_BUILD is still proposed: close it with its published sha or say what is left"
    unit, nt, log, rec, seen = ended("proposed", [])
    check(seen == [(CLONE, "SOME_ITEM_TO_BUILD")], "owed: finish reads the item in the run's clone (%s)" % seen)
    check(("run %s ended success; " % unit) + line in nt, "owed: the note names the open item (%s)" % nt[-160:])
    check(line in log and ("run %s ended success" % unit) in log, "owed: the Conductor log line names it (%s)" % log[-200:])
    check(line in (rec.get("owed_close") or ""), "owed: the record carries the line for the status page")
    for what, args in (("a closed item", ("done", [])),
                       ("a LEFT OPEN note since the start", ("claimed", [
                           {"event": "note", "id": "SOME_ITEM_TO_BUILD", "ts": DH.iso(T0 + 60),
                            "text": "LEFT OPEN: the live test is UNRUN (command in the item)"}])),
                       ("an unreadable ledger", ("proposed", [], None, "SOME_ITEM_TO_BUILD", True))):
        _, nt, log, rec, _ = ended(*args)
        check("is still" not in nt and "is still" not in log and not rec.get("owed_close"),
              "owed: %s flags nothing (%s)" % (what, nt[-120:]))
    _, nt, log, rec, _ = ended("proposed", [{"event": "note", "id": "SOME_ITEM_TO_BUILD", "ts": DH.iso(T0 - 3600),
                                             "text": "LEFT OPEN: an older run's note"}])
    check(rec.get("owed_close"), "owed: a LEFT OPEN note from before this run does not excuse it")
    _, nt, log, rec, _ = ended("proposed", [], env={"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "1"})
    check(not rec.get("owed_close") and "is still" not in nt, "owed: a failed run is not flagged as an owed close")
    _, _, _, rec, _ = ended("proposed", [])

    class It:
        def __init__(self, state):
            self.state = state
    # page 2026-11-24-close-files-its-remainder: finish files the remainder that a closed run's report declares
    said = "I closed the item.\n\n- **Not built:** the boundary page.\n"
    _, nt, log, rd, _ = ended("done", [], report=said, rest={"linked": "", "name": "RIMMANDRAKE_FINISH_SOME_UNBUILT_PARTS", "held": []})
    check("Remainder filed: RIMMANDRAKE_FINISH_SOME_UNBUILT_PARTS" in nt and "remainder filed" in " ".join(rd["steps"]),
          "remainder: finish files it and the note and the record say so (%s | %s)" % (nt[-160:], rd["steps"]))
    _, nt, log, rd, _ = ended("done", [], report=said, rest={"linked": "RIMMANDRAKE_X_Y_Z", "name": "N", "held": []})
    check("emainder" not in nt, "remainder: a linked remainder files nothing (%s)" % nt[-160:])
    _, nt, log, rd, _ = ended("done", [], report=said)
    check("could not look" in nt and rd["status"] == "finished", "remainder: an unread ledger is said and the finish goes on")

    lines = DH.owed_lines([rec, dict(rec, unit="other", owed_close="")], {"SOME_ITEM_TO_BUILD": It("proposed")}, [])
    check(len(lines) == 1 and line in lines[0], "owed: the status page line stands while the item is open (%s)" % lines)
    check(DH.owed_lines([rec], {"SOME_ITEM_TO_BUILD": It("done")}, []) == [],
          "owed: the status page line goes once the item closes")
    check(DH.owed_lines([rec], {"SOME_ITEM_TO_BUILD": It("claimed")}, [
        {"event": "note", "id": "SOME_ITEM_TO_BUILD", "ts": DH.iso(T0 + 2000), "text": "LEFT OPEN: the live half"}]) == [],
        "owed: the status page line goes once a LEFT OPEN note names what is left")
    # RIMMANDRAKE_SWEEP_DETAIL_PAGE_STALE_ASKS_HE_SAYS_NEED_CONDUCTOR: on 2026-12-04 three of four owed-close lines under
    # "Needs Conductor" named items that wait (a dated wait to 2026-12-10, set by the run itself); the no-home count calls
    # such a run's end homed (no_home.ended_runs), so the page asked the Conductor for an act already done.
    waiting = It("doing")
    waiting.wait_until = DH.iso(time.time() + 6 * 86400)
    check(DH.owed_lines([rec], {"SOME_ITEM_TO_BUILD": waiting}, []) == [],
          "owed: an item with a dated wait ahead has a home: no owed line")
    parked = It("proposed")
    parked.blocked = True
    check(DH.owed_lines([rec], {"SOME_ITEM_TO_BUILD": parked}, []) == [],
          "owed: a blocked item has a home: no owed line")
    lapsed = It("doing")
    lapsed.wait_until = DH.iso(time.time() - 86400)
    check(len(DH.owed_lines([rec], {"SOME_ITEM_TO_BUILD": lapsed}, [])) == 1,
          "owed: a dated wait that has ended is no home: the line stands")


def t_a_run_that_gives_its_item_to_a_mod_leaves_it_parked_on_the_mod():
    """RIMMANDRAKE_PARK_ITEM_GIVEN_TO_MOD_TWO_WAKES_OWED_A_HAND: a run that gives its item a mod home and stops leaves the
    item waiting on its mod (not `doing`), with a LEFT OPEN: note, and the run-end wake prints no OWED line. The reader
    and the runner share one fake ledger, so the steps the program takes are what the next read sees."""
    import mod_park
    item = "SOME_ITEM_TO_BUILD"
    vdir = os.path.join(CLONE, "design", "concepts", "FlowWorks", "version")
    os.makedirs(vdir, exist_ok=True)
    with open(os.path.join(vdir, "VERSION.json"), "w") as f:
        json.dump({"mod": "FlowWorks", "version": "0.1.0", "state": "locked"}, f)
    ok_env = {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"}
    bad_env = {"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "1"}

    def home(kind="mod:FlowWorks", at=T0 + 100):
        return {"home": kind, "group": "flowworks-tick-cost", "flag": "CANNOT TELL", "reason": "one mod's work", "at": DH.iso(at)}

    def ended(state="doing", hm=None, wait=None, notes=(), env=None, fail=()):
        w = {"state": state, "wait_until": wait, "notes": list(notes), "home": hm, "rest": {}}
        verbs, woke = [], []
        unit, _ = det_clone(item, status="running", path=CLONE)
        with open(os.path.join(TMP, unit + ".out"), "w") as fh:
            json.dump({"result": "I handed the item to its mod.", "usage": {"input_tokens": 1, "output_tokens": 1}}, fh)
        open(os.environ["RM_CONDUCTOR_LOG"], "w").close()

        def run(argv, **kw):
            if argv[:2] in (["git", "fetch"], ["git", "grep"]):
                return fake_origin_git(argv, kw)
            if argv[:1] == ["systemctl"]:
                return R(0, "")
            verb = argv[2] if len(argv) > 2 and argv[1].endswith("cli.py") else argv[0]
            if verb == "note" and argv[argv.index("--text") + 1].startswith("DETACHED run"):
                return R(0, "")     # finish's own end-of-run note: not a step of the park
            if verb in ("note", "wait", "reclaim"):
                verbs.append(verb)
            if verb in fail:
                return R(1, "refused")
            if verb == "note":
                w["notes"].append({"event": "note", "id": item, "ts": DH.iso(T0 + 850), "text": argv[argv.index("--text") + 1]})
            elif verb == "wait":
                w["wait_until"] = argv[argv.index("--until") + 1] + "T00:00:00Z"
                w["wait_reason"] = argv[argv.index("--reason") + 1]
            elif verb == "reclaim":
                w["state"] = "ready"
            return R(0, "PUBLISHED abcdef1234567" if verb == "./publish" else "")
        DH.finish(unit, now=T0 + 900, env=env or ok_env, runner=run, item_reader=lambda c, i: json.loads(json.dumps(w)),
                  waker=lambda u, st, out, it, owed: woke.append(owed) or "woke")
        return w, verbs, woke, DH.read_record(unit)

    w, verbs, woke, rec = ended(hm=home())
    notes = [n["text"] for n in w["notes"] if n["text"].startswith("LEFT OPEN:")]
    check(w["state"] == "ready", "park: the item leaves doing and reads ready (%s)" % w["state"])
    check(w["wait_until"] and mod_park._epoch(w["wait_until"]) > T0 + 900,
          "park: the item waits, the date ahead of the run's end (%s)" % w["wait_until"])
    check("FlowWorks" in w.get("wait_reason", "") and "0.1.0" in w.get("wait_reason", "")
          and "Conductor" not in w.get("wait_reason", ""),
          "park: the wait names the mod and its Design Version, and not the Conductor (%s)" % w.get("wait_reason"))
    check(len(notes) == 1 and "FlowWorks" in notes[0], "park: one note starts LEFT OPEN: and names the mod (%s)" % notes)
    check(woke == [""] and not rec.get("owed_close"), "park: the wake carries no OWED line (%s | %s)" % (woke, rec.get("owed_close")))
    check("parked on mod FlowWorks" in " ".join(rec["steps"]), "park: the record says what the program did (%s)" % rec["steps"])
    for what, kw in (("a home older than the run", dict(hm=home(at=T0 - 50))),
                     ("a home that is not a mod's", dict(hm=home("pipeline:Workshop"))),
                     ("no home", dict(hm=None)),
                     ("a closed item", dict(state="done", hm=home())),
                     ("a failed run", dict(hm=home(), env=bad_env))):
        w, verbs, woke, rec = ended(**kw)
        check("wait" not in verbs and "reclaim" not in verbs and not w["notes"], "park: %s parks nothing (%s)" % (what, verbs))
    w, verbs, woke, rec = ended(hm=home(), notes=[{"event": "note", "id": item, "ts": DH.iso(T0 + 300), "text": "LEFT OPEN: by hand"}],
                                wait=DH.iso(T0 + 86400 * 9))
    check(verbs == ["reclaim"] and w["state"] == "ready",
          "park: a hand-parked item (note and wait there) only leaves doing (%s)" % verbs)
    w, verbs, woke, rec = ended(hm=home(), fail=("wait",))
    check(any("wait FAILED" in x for x in rec["steps"]) and w["notes"] and w["state"] == "ready",
          "park: a failed wait is said in the record and the other steps still run (%s)" % rec["steps"])
    steps, _ = mod_park.plan(item, "doing", home(), None, [], T0, T0 + 900)
    check(steps == ["note", "wait", "reclaim"], "park: plan of a fresh gift is note, wait, reclaim (%s)" % steps)
    steps, why = mod_park.plan(item, "proposed", home(), None, [], T0, T0 + 900)
    check(steps == [] and "proposed" in why, "park: a proposed item is not parked (%s)" % why)


def test_windows_path():
    """RIMMANDRAKE_GIVE_DETACHED_UNITS_WINDOWS_PATH_PYTHON_EXE_VANISHED: a unit started from a timer had no /mnt/c on PATH
    and no WSL_INTEROP, so python.exe, tasklist.exe and ./game 'did not exist' (FlowWorks visit 1, 2026-11-15)."""
    apps = "/mnt/c/Users/U/AppData/Local/Microsoft/WindowsApps"
    p = DH.unit_path("/usr/bin:/bin", "/home/u/.local/bin/claude", exists=lambda x: True, isdir=lambda x: True,
                     globber=lambda pat: [apps])
    parts = p.split(":")
    check(parts[:3] == ["/home/u/.local/bin", "/usr/bin", "/bin"], "winpath: claude's dir, then the launcher's PATH")
    check("/mnt/c/Windows/System32" in parts and apps in parts and
          "/mnt/c/Windows/System32/WindowsPowerShell/v1.0" in parts, "winpath: System32, PowerShell, WindowsApps added on WSL")
    p2 = DH.unit_path("/usr/bin:/mnt/c/Windows/System32", "/usr/bin/claude", exists=lambda x: True,
                      isdir=lambda x: True, globber=lambda pat: [])
    check(p2.split(":").count("/mnt/c/Windows/System32") == 1 and p2.split(":").count("/usr/bin") == 1,
          "winpath: a dir already on PATH is not added twice (%s)" % p2)
    p3 = DH.unit_path("/usr/bin:/bin", "/usr/local/bin/claude", exists=lambda x: False, isdir=lambda x: True,
                      globber=lambda pat: [apps])
    check(p3 == "/usr/local/bin:/usr/bin:/bin", "winpath: off WSL the PATH is unchanged (%s)" % p3)
    # RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR (2026-12-14): a unit resumed by stop_resume.py had only the
    # Store stubs; the first (another Windows user's) failed "Invalid argument" on python.exe, and the real
    # C:\Program Files\Python313 was not on PATH: every python.exe tool of the run failed.
    py = "/mnt/c/Program Files/Python313"
    p4 = DH.unit_path("/usr/bin:/bin", "/usr/bin/claude", exists=lambda x: True, isdir=lambda x: True,
                      globber=lambda pat: [py] if "Python" in pat else [apps])
    parts4 = p4.split(":")
    check(py in parts4 and apps in parts4 and parts4.index(py) < parts4.index(apps),
          "winpath: an installed Windows Python is on PATH ahead of the Store stubs (%s)" % p4)
    check(DH.unit_interop({}, exists=lambda x: x == DH.WSL_SOCKET, works=lambda s: True, globber=lambda pat: []) == DH.WSL_SOCKET,
          "interop: a launcher without WSL_INTEROP gives the unit the machine's socket")
    check(DH.unit_interop({"WSL_INTEROP": "/run/WSL/9_interop"}, exists=lambda x: True, works=lambda s: True,
                            globber=lambda pat: []) == "/run/WSL/9_interop",
          "interop: a live inherited socket is kept")
    check(DH.unit_interop({"WSL_INTEROP": "/run/WSL/9_interop"}, exists=lambda x: False, works=lambda s: True,
                            globber=lambda pat: ["/run/WSL/3_interop"]) is None,
          "interop: nothing alive, nothing set")
    # RIMMANDRAKE_DRIVE_GIMMESOMESLACK_IN_GAME_VISIT_THREE_RUN_FOUR (2026-12-13): after a WSL restart the machine's
    # socket /run/WSL/1_interop existed and took a connect, but every Windows exe through it failed "Invalid
    # argument", while /run/WSL/1952_interop ran them; a unit given 1_interop could run no python.exe or game.
    dead = {"/run/WSL/1_interop", "/run/WSL/2_interop"}
    socks = ["/run/WSL/1952_interop", "/run/WSL/1_interop", "/run/WSL/2_interop", "/run/WSL/597_interop"]
    got = DH.unit_interop({}, exists=lambda x: True, works=lambda s: s not in dead, globber=lambda pat: list(socks))
    check(got in ("/run/WSL/1952_interop", "/run/WSL/597_interop"),
          "interop: a socket that exists but runs no Windows exe is passed over for one that does (%s)" % got)
    got = DH.unit_interop({"WSL_INTEROP": "/run/WSL/1_interop"}, exists=lambda x: True,
                          works=lambda s: s not in dead, globber=lambda pat: list(socks))
    check(got in ("/run/WSL/1952_interop", "/run/WSL/597_interop"),
          "interop: a dead inherited socket is passed over too (%s)" % got)
    check(DH.unit_interop({}, exists=lambda x: True, works=lambda s: False, globber=lambda pat: list(socks)) is None,
          "interop: no socket runs a Windows exe, nothing set")
    calls, run = recorder()
    rc, _ = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Build the thing.", "opus", 600, 5, now=T0, runner=run,
                      known=KNOWN, clone=CLONE)
    argv = calls[0][0]
    path = [a for a in argv if a.startswith("PATH=")]
    check(rc == 0 and len(path) == 1 and path[0][5:] == DH.unit_path(os.environ.get("PATH"), DH.claude_bin()),
          "argv: the unit's PATH is unit_path's")
    soc = DH.unit_interop()
    check(("WSL_INTEROP=" + soc in argv) if soc else not any(a.startswith("WSL_INTEROP=") for a in argv),
          "argv: WSL_INTEROP set exactly when a socket is alive")


def test_launch_checks():
    gclone = os.path.join(TMP, "gate_clone")
    items = os.path.join(gclone, "infrastructure", "state", "items")
    os.makedirs(items)
    _bounded(gclone)
    with open(os.path.join(items, "SOME_ITEM_TO_BUILD.md"), "w", encoding="utf-8") as fh:
        fh.write("## spec\nmust-pass: false (prose never refuses)\n\n## launch-checks\nmust-fail: echo still green; true\n")

    def go(t, **kw):
        calls, run = recorder()
        rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Build.", "sonnet", 600, 5, now=T0 + t, runner=run, known=KNOWN,
                             clone=gclone, **kw)
        unit = text.split()[1] if text.startswith("DETACHED ") else None
        return rc, text, [c for c in calls if c[0][0] == "systemd-run"], DH.read_record(unit) if unit else None
    rc, text, units, rec = go(700)
    check(rc == 2 and text.startswith("refused: launch check") and "still green" in text and "already passes" in text
          and "smallest fix" in text and not units, "gate: a must-fail that passes refuses before any unit (%s)" % text[:60])
    rc, text, units, rec = go(701, skip_launch_checks="Conductor: rerun wanted anyway")
    check(rc == 0 and units and (rec or {}).get("launch_checks_skipped") == "Conductor: rerun wanted anyway",
          "gate: --skip-launch-checks launches and the why is on the record")
    os.remove(os.path.join(items, "SOME_ITEM_TO_BUILD.md"))
    ev = os.path.join(gclone, *DH.EVENTS_REL.split("/"))
    os.makedirs(ev)
    with open(os.path.join(ev, "RUNNER.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"event": "spawn", "from": "X", "for": "RELENTLESS", "name": "SOME_ITEM_TO_BUILD",
                             "spec": "## launch-checks\nmust-pass: /no/such/gate --to x\n"}) + "\n")
    rc, text, units, rec = go(702)
    check(rc == 0 and units and "launch check did not run" in text
          and len((rec or {}).get("launch_checks_did_not_run") or []) == 1,
          "gate: a check that cannot run (exit 127) launches, said on the output and the record")
    with open(os.path.join(ev, "RUNNER.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"event": "spawn", "from": "X", "for": "RELENTLESS", "name": "SOME_ITEM_TO_BUILD",
                             "spec": "## launch-checks\nmust-pass: echo 28 of 42 bars not runnable; false\n"}) + "\n")
    rc, text, units, rec = go(703)
    check(rc == 2 and "28 of 42" in text and not units, "gate: a spawn's --spec block is read from the clone's shard")


def timeout_runner(state):
    """systemd-run never answers (TimeoutExpired); systemctl show reads `state` for the unit; the origin check passes."""
    calls = []

    def run(argv, **kw):
        if argv[:2] in (["git", "fetch"], ["git", "grep"]):
            return fake_origin_git(argv, kw)
        calls.append((list(argv), kw))
        if argv and argv[0].endswith("systemd-run"):
            raise subprocess.TimeoutExpired(argv, kw.get("timeout") or 60)
        if argv[:3] == ["systemctl", "--user", "show"]:
            return R(0, state + "\n") if "ActiveState" in argv else R(0, ("not-found" if state == "inactive"
                                                                           else "loaded") + "\n")
        return R(0, "")
    return calls, run


def test_launch_timeout():
    for n, (state, want_rc, want_status) in enumerate((("inactive", 1, "launch_failed"), ("active", 0, "running"))):
        calls, run = timeout_runner(state)
        try:
            rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0 + 900 + n, runner=run,
                                 known=KNOWN, clone=CLONE)
        except Exception as e:  # noqa: BLE001
            check(False, "timeout: a systemd-run past its timeout raised %s out of launch" % type(e).__name__)
            continue
        unit = next(c[0][c[0].index("--unit") + 1] for c in calls if c[0][0].endswith("systemd-run"))
        rec = DH.read_record(unit)
        check(rc == want_rc and rec["status"] == want_status,
              "timeout: unit %s after a silent systemd-run -> rc %s, record %s (%s)" % (state, rc, rec["status"],
                                                                                      text[:90]))
        if state == "inactive":
            check("did not answer" in (rec.get("why") or ""), "timeout: the record says systemd-run did not answer")
            later = DH.clone_holders(CLONE, run, now=T0 + 900 + DH.LAUNCH_GRACE_S + 60)
            check(not any(h[0] == unit for h in later), "timeout: the failed launch holds no clone (%d other holder(s))" % len(later))


def t_a_launch_that_raises_records_its_cause_and_holds_no_clone():
    """RIMMANDRAKE_REAP_DEAD_LANE_RUN_HOLDS_CLONE_AND_ITEM (2:05 AM PST 2026-11-28): the launch raised past its record
    (a traceback, cut to 300 characters on the lane's row, and no control row), so the record stayed `launching` with
    no unit and held its clone. Now an exception of any kind after the record exists asks systemd: no unit ->
    `launch_failed` with the exception in `why`, the clone free; a unit up -> `running`; systemd unreadable -> the
    record stays `launching`, said as unconfirmed (the lane's dead-run chore resolves it). A record that its finish
    already wrote (a helper that ended at once, before the launch raised) keeps what the finish wrote."""
    for n, (state, want_rc, want_status) in enumerate((("inactive", 1, "launch_failed"), ("active", 0, "running"),
                                                       ("unknown", 1, "launching"), ("finished", 1, "finished"))):
        calls = []

        def run(argv, **kw):
            if argv[:2] in (["git", "fetch"], ["git", "grep"]):
                return fake_origin_git(argv, kw)
            calls.append(list(argv))
            if argv and argv[0].endswith("systemd-run"):
                if state == "finished":     # the unit ran and its finish step wrote the record, then the launch raised
                    u = argv[argv.index("--unit") + 1]
                    DH.write_record(dict(DH.read_record(u), status="finished", outcome="planted finish"))
                raise RuntimeError("planted: the launch broke past its record")
            if argv[:3] == ["systemctl", "--user", "show"]:
                if state == "unknown":
                    return R(1, "")
                gone = state in ("inactive", "finished")
                return R(0, ("inactive" if gone else state) + "\n") if "ActiveState" in argv else R(
                    0, ("not-found" if gone else "loaded") + "\n")
            return R(0, "")
        try:
            rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0 + 960 + n, runner=run,
                                 known=KNOWN, clone=CLONE)
        except Exception as e:  # noqa: BLE001
            check(False, "raised launch: unit %s: the exception left launch (%s: %s)" % (state, type(e).__name__, e))
            continue
        unit = next(c[c.index("--unit") + 1] for c in calls if c[0].endswith("systemd-run"))
        rec = DH.read_record(unit)
        check(rc == want_rc and rec["status"] == want_status,
              "raised launch: unit %s -> rc %s, record %s (%s)" % (state, rc, rec["status"], text[:120]))
        if state == "inactive":
            why = rec.get("why") or ""
            check("planted: the launch broke" in why and "RuntimeError" in why,
                  "raised launch: the record keeps the exception (%s)" % why[:160])
            check(re.search(r"\(at File \"[^\"]*\", line \d+, in \w+", why) is not None,
                  "raised launch: the record keeps the exception's last frames (%s)" % why[-160:])
            later = DH.clone_holders(CLONE, run, now=T0 + 960 + DH.LAUNCH_GRACE_S + 60)
            check(not any(h[0] == unit for h in later), "raised launch: the failed launch holds no clone")
        if state == "unknown":
            check(text.startswith("LAUNCH UNCONFIRMED %s" % unit), "raised launch: systemd unreadable says LAUNCH "
                                                                   "UNCONFIRMED (%s)" % text[:80])
        if state == "finished":
            check(rec.get("outcome") == "planted finish" and "LAUNCH RAISED" in text,
                  "raised launch: a record its finish already wrote keeps what the finish wrote (%s, %s)"
                  % (rec.get("outcome"), text[:80]))
        DH.write_record(dict(rec, status="finished", returned=T0))     # no holder for the next case


def t_permission_error_writing_the_brief_releases_the_clone():
    calls, run = units_runner({})
    denied = []
    real_open = open
    now = T0 + 965

    def open_brief(path, mode="r", **kw):
        if mode == "w" and os.fspath(path).endswith(".brief.md"):
            unit = os.path.basename(path).removesuffix(".brief.md")
            denied.append(unit)
            raise PermissionError("planted: cannot write launch brief")
        return real_open(path, mode, **kw)

    with tempfile.TemporaryDirectory(dir=TMP) as root, patch.dict(os.environ, {"RM_DISPATCHER_STATE": root}):
        with patch.object(DH, "open", side_effect=open_brief, create=True):
            try:
                rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=now,
                                     runner=run, known=KNOWN, clone=CLONE)
            except PermissionError as exc:
                check(False, "brief write: PermissionError escaped launch (%s)" % exc)
                return
        check(rc == 1 and len(denied) == 1 and not _mr_starts(calls),
              "brief write: launch fails without starting a unit (%s)" % text[:120])
        if not denied:
            return
        unit = denied[0]
        rec = DH.read_record(unit) or {}
        why = rec.get("why") or ""
        check(rec.get("status") == "launch_failed" and "PermissionError" in why
              and "cannot write launch brief" in why,
              "brief write: the reserved record keeps the failure (%s)" % why)
        holders = DH.clone_holders(CLONE, run, now=now)
        check(not any(h[0] == unit for h in holders), "brief write: the failed launch holds no clone")


def test_long_brief():
    """2026-11-16: Gimme Some Slack's in-game brief (94.5 KB) plus its holder packet passed Linux's 128 KB cap on one
    argument, so systemd-run failed with E2BIG on every launch. A brief that long goes in by file on stdin."""
    calls, run = recorder()
    brief = "Long brief. " + "x" * 150000
    rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", brief, "sonnet", 600, 5, now=T0 + 950, runner=run, known=KNOWN,
                         clone=CLONE)
    argv = next((c[0] for c in calls if c[0][0].endswith("systemd-run")), [])
    big = max((len(a.encode()) for a in argv), default=0)
    stdin = [a for a in argv if a.startswith("StandardInput=file:")]
    body = brief_of(argv)
    check(rc == 0 and big < DH.ARG_BRIEF_MAX and stdin and brief in body,
          "longbrief: a 150 KB brief goes in by file on stdin, no argument over the cap (rc %s, biggest %d bytes, %s)"
          % (rc, big, stdin[:1]))

    def e2big(argv, **kw):
        if argv[:2] in (["git", "fetch"], ["git", "grep"]):
            return fake_origin_git(argv, kw)
        if argv and argv[0].endswith("systemd-run"):
            raise OSError(7, "Argument list too long")
        if argv[:3] == ["systemctl", "--user", "show"]:
            return R(0, "inactive\n") if "ActiveState" in argv else R(0, "not-found\n")
        return R(0, "")
    rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "b", "sonnet", 600, 5, now=T0 + 952, runner=e2big, known=KNOWN,
                         clone=CLONE)
    check(rc == 1 and "Argument list too long" in text and "did not answer" not in text,
          "longbrief: an exec failure is recorded with its own words, not as a silent systemd-run (%s)" % text[:120])


def t_a_brief_never_rides_in_a_wrappers_argv():
    """RIMMANDRAKE_STOP_KILLING_WORKING_JUDGE_AT_FORTY_FIVE_MIN (2026-11-23): the ExplosiveKnockback blind-cycle-6 judge
    ran `kill -TERM $(pgrep -f 'lane2/plant_faults[.]py' | head -1)` to stop its own background job. Its brief named
    lane2/plant_faults.py and the brief rode in spend_watchdog.py's argv, so pgrep matched the run's own main process;
    the unit sat 600 s in stop-sigterm and then killed the working judge. A brief of any length goes in by file on
    stdin: no argument the unit's processes carry holds a phrase of it."""
    calls, run = recorder()
    phrase = "Run them with `lane2/plant_faults.py`, then SUMMARY."
    rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Short brief. " + phrase, "sonnet", 600, 5, now=T0 + 951,
                         runner=run, known=KNOWN, clone=CLONE)
    argv = next((c[0] for c in calls if c[0][0].endswith("systemd-run")), [])
    stdin = [a for a in argv if a.startswith("StandardInput=file:")]
    body = brief_of(argv)
    leaked = [a[:60] for a in argv if "plant_faults" in a or "Short brief." in a]
    check(rc == 0 and stdin and phrase in body and not leaked,
          "argv: a short brief goes in by file on stdin and no argument carries it (rc %s, stdin %s, leaked %s)"
          % (rc, stdin[:1], leaked[:2]))


def t_a_run_carries_its_machines_settings():
    """RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS (2026-11-30): SteveDesktop's settings live in
    testcentre_env.sh, which .bashrc sources; a detached run's Bash tool runs a non-interactive bash from Claude Code's
    shell snapshot, which exports PATH only, so its publishes ran with two tree-check slots and a text tree where the
    machine keeps one. The launch carries each MACHINE_ENV variable that its own environment sets into the unit, and no
    variable that it does not set."""
    calls, run = recorder()
    saved = {k: os.environ.get(k) for k in DH.MACHINE_ENV}
    try:
        for k in DH.MACHINE_ENV:
            os.environ.pop(k, None)
        os.environ["RM_TREECHECK_SLOTS"], os.environ["PUBLISH_TEXT_IN_SLOT"] = "1", "1"
        # the machine's kept-tree folder (SteveDesktop's 1 TB disk, 2026-12-03): without it a unit's publish made its
        # check trees on the 80 GB volume again
        os.environ["RM_TREECHECK_KEPT_ROOT"] = "/home/mandrake/rm-trees/treecheck-kept"
        # the seat temp folder on the fast disk (2026-12-23): without it each run's TMPDIR was on Guardian's hard disk
        os.environ["SEAT_TMP_ROOT"] = "/home/mandrake/rmbig/seat-tmp"
        # Augur's folder (2026-12-23): without it a run on Guardian read no level of the Gemini account
        os.environ["AUGUR_HOME"] = "/mnt/d/ClaudeWork/augur"
        rc, _text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Short brief.", "sonnet", 600, 5, now=T0 + 953,
                              runner=run, known=KNOWN, clone=CLONE)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    argv = next((c[0] for c in calls if c[0][0].endswith("systemd-run")), [])
    env = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--setenv"]
    check(rc == 0 and "RM_TREECHECK_SLOTS=1" in env and "PUBLISH_TEXT_IN_SLOT=1" in env
          and "RM_TREECHECK_KEPT_ROOT=/home/mandrake/rm-trees/treecheck-kept" in env
          and "SEAT_TMP_ROOT=/home/mandrake/rmbig/seat-tmp" in env
          and "AUGUR_HOME=/mnt/d/ClaudeWork/augur" in env
          and not any(e.startswith("RM_POOL_FLOOR_GB=") for e in env),
          "a-run-carries-its-machines-settings: the unit gets the machine settings the launcher has, and none it lacks "
          "(rc %s, %s)" % (rc, [e for e in env if e.split("=")[0] in ("RM_TREECHECK_SLOTS", "PUBLISH_TEXT_IN_SLOT",
                                                                       "RM_POOL_FLOOR_GB", "RM_PUBLISH_CHECK_SLOTS",
                                                                       "RM_TREECHECK_KEPT_ROOT")]))
    import shlex
    ret_post = next((a for a in argv if a.startswith("ExecStopPost=") and "return --unit" in a), "")
    ret_toks = shlex.split(ret_post.split("=", 1)[1]) if ret_post else []
    ret_env = [ret_toks[i + 1] for i, a in enumerate(ret_toks[:-1]) if a == "--setenv"]
    check("RM_TREECHECK_SLOTS=1" in ret_env and "PUBLISH_TEXT_IN_SLOT=1" in ret_env
          and "RM_TREECHECK_KEPT_ROOT=/home/mandrake/rm-trees/treecheck-kept" in ret_env
          and not any(e.startswith("RM_POOL_FLOOR_GB=") for e in ret_env),
          "a-run-carries-its-machines-settings: the return unit gets the machine settings the launcher has, and none it lacks (%s)"
          % [e for e in ret_env if e.split("=")[0] in ("RM_TREECHECK_SLOTS", "PUBLISH_TEXT_IN_SLOT",
                                                       "RM_POOL_FLOOR_GB", "RM_PUBLISH_CHECK_SLOTS")])


def t_a_run_carries_its_machines_game_paths():
    """RIMMANDRAKE_RESOLVE_MOD_LISTS_ON_STEVEDESKTOP_TWENTY_ONE_CHECKS_RERUN (measured 2026-12-01): a unit on SteveDesktop
    got no RM_STEAMAPPS, so game_paths read Archmagi's C:\\ Steam folder (an unrelated install there), every tier read
    "missing", and a Stage 6 brief built there owed 21 checks a rerun. The launch carries the machine's game paths that
    its environment sets; a named game's own path (game_instance.env) stands, and is set once."""
    calls, run = recorder()
    saved = {k: os.environ.get(k) for k in DH.MACHINE_ENV}
    real_env = DH.game_env
    b_env = {"RM_GAME_INSTANCE": "b", "RM_GAME_USERDATA": "/inst/b/data", "WSLENV": "RM_GAME_INSTANCE:RM_GAME_USERDATA/p"}
    try:
        for k in DH.MACHINE_ENV:
            os.environ.pop(k, None)
        os.environ.update(RM_STEAMAPPS="/mnt/d/SteamLibrary/steamapps", RM_GAME_USERDATA="/mnt/c/low/a",
                          RM_DATA_ROOT="/mnt/d/RimTest/data", WSLENV="RM_STEAMAPPS/p:RM_GAME_USERDATA/p")
        rc_a, _ = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Short brief.", "sonnet", 600, 5, now=T0 + 954,
                            runner=run, known=KNOWN, clone=CLONE)
        n_a = len(calls)
        DH.game_env = lambda env: dict(b_env)
        rc_b, _ = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Short brief.", "sonnet", 600, 5, now=T0 + 955,
                            runner=run, known=KNOWN, clone=CLONE)
    finally:
        DH.game_env = real_env
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def setenv(cs):
        argv = next((c[0] for c in cs if c[0][0].endswith("systemd-run")), [])
        return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--setenv"]
    ea, eb = setenv(calls[:n_a]), setenv(calls[n_a:])
    users_b = [e for e in eb if e.startswith("RM_GAME_USERDATA=")]
    wsl_b = [e for e in eb if e.startswith("WSLENV=")]
    check(rc_a == 0 and rc_b == 0 and "RM_STEAMAPPS=/mnt/d/SteamLibrary/steamapps" in ea
          and "RM_GAME_USERDATA=/mnt/c/low/a" in ea and "RM_DATA_ROOT=/mnt/d/RimTest/data" in ea
          and "WSLENV=RM_STEAMAPPS/p:RM_GAME_USERDATA/p" in ea
          and users_b == ["RM_GAME_USERDATA=/inst/b/data"] and wsl_b == ["WSLENV=" + b_env["WSLENV"]]
          and "RM_STEAMAPPS=/mnt/d/SteamLibrary/steamapps" in eb,
          "a-run-carries-its-machines-game-paths: the unit gets the machine's game paths, and a named game's own path "
          "stands, once (rc %s/%s, a %s, b %s)" % (rc_a, rc_b, [e for e in ea if e.startswith(("RM_STEAM", "RM_GAME_U",
                                                                                             "WSLENV"))], users_b + wsl_b))


def test_resumed_part():
    """RIMMANDRAKE_COUNT_RESUMED_RUN_TOKENS_ONCE_SESSION_TOTAL_LOGGED (measured 2026-11-19: 26 of 26 resumed runs
    recorded their whole session): a resumed run's result reports the session so far; finish records its own part."""
    import role_launch as RL
    ok_env = {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"}

    def result(sid, inp, out, usd, **kw):
        d = {"type": "result", "subtype": "success", "is_error": False, "result": "r", "session_id": sid,
             "total_cost_usd": usd, "modelUsage": {RL.REF_MODEL: {"inputTokens": inp, "outputTokens": out,
                                                                  "cacheReadInputTokens": 0,
                                                                  "cacheCreationInputTokens": 0, "costUSD": usd}}}
        d.update(kw)
        return d

    def run(name, at, res, resume=None, done=False, **extra):
        unit = "rm-detached-bench-resumed-part-%s" % name
        out = os.path.join(TMP, unit + ".out")
        with open(out, "w") as f:
            json.dump(res, f)
        rec = {"unit": unit, "out": out, "err": out + ".err", "model": RL.REF_MODEL, "at": T0 + at, "clone": CLONE,
               "seat": "BENCH", "item": "SOME_ITEM_TO_BUILD", "status": "finished" if done else "running"}
        if resume:
            rec["resume_session"] = resume
        rec.update(extra)
        DH.write_record(rec)
        if not done:
            DH.finish(unit, now=T0 + at + 100, env=ok_env, runner=recorder(out="PUBLISHED abcdef1234567")[1],
                      item_reader=lambda c, i: None)
        return DH.read_record(unit), RL.run_tokens(res, RL.REF_MODEL)

    # an earlier run recorded before the fix (no session fields: its result file is read), then two resumes of it
    a_res = result("sess-r", 1000, 100, 2.0)
    a, a_tok = run("a", 5000, a_res, done=True, tokens=RL.run_tokens(a_res), ended=T0 + 5090)
    b, b_tot = run("b", 5100, result("sess-r", 3000, 300, 5.0), resume="sess-r")
    check(b.get("tokens") == b_tot - a_tok and b.get("session_tokens") == b_tot and b.get("session") == "sess-r",
          "resumed: a resume records its own part (%s, want %d), the session total under its own name (%s)"
          % (b.get("tokens"), b_tot - a_tok, b.get("session_tokens")))
    check(abs((b.get("cost_usd") or 0) - 3.0) < 1e-9 and b.get("session_cost_usd") == 5.0,
          "resumed: its dollars are its own part too (%s of a 5.0 session)" % b.get("cost_usd"))
    c, c_tot = run("c", 5300, result("sess-r", 4000, 400, 6.5), resume="sess-r")
    check(c.get("tokens") == c_tot - b_tot, "resumed: a second resume subtracts the largest earlier session total "
          "(%s, want %d)" % (c.get("tokens"), c_tot - b_tot))
    # a resume the spend watchdog stopped: its figure is already its own turns (spend_watchdog measures from launch)
    w, w_tok = run("w", 5500, {"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "session_id":
                               "sess-r", "stopped_by": "spend_watchdog", "total_cost_usd": 1.0,
                               "usage": {"input_tokens": 500, "output_tokens": 50, "cache_creation_input_tokens": 0,
                                         "cache_read_input_tokens": 0}}, resume="sess-r")
    check(w.get("tokens") == w_tok and w.get("session_tokens") == c_tot + w_tok,
          "resumed: a watchdog stop keeps its own figure; the session total adds it (%s, %s)"
          % (w.get("tokens"), w.get("session_tokens")))
    # a resume whose earlier total is unreadable: UNMEASURED with its cause, never the session total, never 0
    u, u_tot = run("u", 5700, result("sess-lost", 9000, 900, 9.0), resume="sess-lost")
    with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
        line = [ln for ln in f.read().splitlines() if u["unit"] in ln][-1]
    check(u.get("tokens") is None and "sess-lost" in (u.get("tokens_why") or "") and u.get("session_tokens") == u_tot
          and u.get("cost_usd") == "UNMEASURED" and "UNMEASURED (" in line and "{:,}".format(u_tot) not in
          line.split("weighted tokens")[0], "resumed: an unreadable earlier total is UNMEASURED with its cause (%s; %s)"
          % (u.get("tokens_why"), line[:200]))
    # a run that does not resume is recorded exactly as before
    n, n_tot = run("n", 5900, result("sess-new", 700, 70, 1.5))
    check(n.get("tokens") == n_tot and n.get("cost_usd") == 1.5 and not n.get("tokens_why"),
          "resumed: a run that does not resume records its whole result (%s, want %d)" % (n.get("tokens"), n_tot))


def _skill_warnings(text):
    return [ln for ln in text.splitlines() if ln.startswith("WARNING:") and "skills/BY_WORK.md" in ln]


def t_a_brief_naming_no_skill_gets_one_warning():
    """Boundary page design/specs/2026-11-19-brief-skill-paths/boundary.md: most skills are not registered, so a brief
    that names no skill path hands the helper none (owner, 2026-11-19)."""
    for i, brief in enumerate(("Build the thing.", "Use the rimbridge skill.", "Map: skills/BY_WORK.md, pick one.")):
        calls, run = recorder()
        rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", brief, "sonnet", 600, 5, now=T0 + 1300 + i, runner=run,
                             known=KNOWN, clone=CLONE)
        check(rc == 0 and len(_skill_warnings(text)) == 1 and text.rstrip().splitlines()[-1].startswith("WARNING:"),
              "skillwarn: a brief naming no skill path ends with one WARNING naming skills/BY_WORK.md (%r: rc %s, %r)"
              % (brief, rc, text[-160:]))


def t_a_brief_naming_a_skill_gets_no_warning():
    for i, brief in enumerate(("Read skills/rimbridge/SKILL.md first.",
                               "Read `~/dev/MandrakeWorkflows/skills/efficient-subagents/SKILL.md`.",
                               r"Read D:\Luke\dev\RimMandrake\skills\rimworld-modding\SKILL.md first.")):
        calls, run = recorder()
        rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", brief, "sonnet", 600, 5, now=T0 + 1310 + i, runner=run,
                             known=KNOWN, clone=CLONE)
        check(rc == 0 and not _skill_warnings(text) and "WARNING: the brief names no skill" not in text,
              "skillwarn: a brief naming a skill path gets no WARNING (%r: rc %s)" % (brief, rc))


def t_the_warning_refuses_nothing():
    calls, run = recorder()
    rc, text = DH.launch("BENCH", "SOME_ITEM_TO_BUILD", "Build the thing.", "sonnet", 600, 5, now=T0 + 1320, runner=run,
                         known=KNOWN, clone=CLONE)
    check(rc == 0 and any(c[0][0].endswith("systemd-run") for c in calls),
          "skillwarn: a warned launch still starts its unit (rc %s)" % rc)
    rc, text = DH.launch("BENCH", "NOT_AN_ITEM", "Build the thing.", "sonnet", 600, 5, now=T0 + 1321, runner=run,
                         known=KNOWN, clone=CLONE)
    check(rc == 2 and not _skill_warnings(text) and text.startswith("refused:"),
          "skillwarn: a refused launch's text stays the gate's own, no warning added (%r)" % text[:100])


def _origin_repo(name, shards):
    """A temp repo whose working-tree ledger holds `shards` (file name -> event lines); -> its path."""
    repo = os.path.join(TMP, name)
    events = os.path.join(repo, *DH.EVENTS_REL.split("/"))
    os.makedirs(events, exist_ok=True)
    for n, lines in shards.items():
        with open(os.path.join(events, n), "w") as f:
            f.write("".join(ln + "\n" for ln in lines))
    return repo


def _origin_launch(repo, item, runner, seat="BENCH"):
    real_repo, real_pool = DH.REPO, os.environ.get("RM_DETACHED_POOL")
    real_unit = os.environ.get("RM_ROLE_UNIT")
    DH.REPO, os.environ["RM_DETACHED_POOL"] = repo, os.path.join(TMP, "originpool2")
    # the caller is a launched run: the refusal path (the Conductor's own launch publishes the shard itself, tested in
    # selftest_never_refuse_conductor.py), whoever runs this test
    os.environ["RM_ROLE_UNIT"] = "rm-detached-selftest-origin-caller"
    try:
        GIT_CALLS.clear()
        ORIGIN.update({"events": [], "fetch_rc": 0, "grep_rc": None})
        return DH.launch(seat, item, "Build.", "sonnet", 600, 5, now=T0 + 330, runner=runner, known={item}, clone=CLONE)
    finally:
        DH.REPO = real_repo
        if real_unit is None:
            os.environ.pop("RM_ROLE_UNIT", None)
        else:
            os.environ["RM_ROLE_UNIT"] = real_unit
        if real_pool is None:
            os.environ.pop("RM_DETACHED_POOL", None)
        else:
            os.environ["RM_DETACHED_POOL"] = real_pool
        ORIGIN.update({"events": None, "fetch_rc": 0, "grep_rc": None})


def t_an_unpublished_item_refusal_prints_the_publish_command():
    """Boundary page design/specs/2026-11-19-launch-unpublished-item/boundary.md: the refusal names the exact command
    (Crystallize 2026-W47 cluster 1: seven lessons, the refusal kept being met)."""
    item = "UNPUBLISHED_ITEM_FILED_BY_CARD"
    repo = _origin_repo("unpub1", {"OWNER.jsonl": [shard_line("file", id=item, title="t", seat="OWNER")],
                                   "BENCH.jsonl": [shard_line("spawn", **{"from": "X", "name": item, "for": "BENCH"})],
                                   "RUNNER.jsonl": [shard_line("note", id=item, text="mentions it only")]})
    rc, text = _origin_launch(repo, item, recorder()[1])
    want = 'to pass, run in %s: ./publish -m "ledger: %s filed" %s/BENCH.jsonl %s/OWNER.jsonl' % (
        repo, item, DH.EVENTS_REL, DH.EVENTS_REL)
    check(rc == 2 and text.count("\n") == 0 and text.endswith(want),
          "unpub: the refusal ends with the exact ./publish command for every shard that files it (%r)" % text)
    ORIGIN_FETCH = 1
    real = DH.REPO
    DH.REPO = repo
    try:
        GIT_CALLS.clear()
        ORIGIN.update({"events": [], "fetch_rc": ORIGIN_FETCH, "grep_rc": None})
        text = DH.origin_check(item, runner=recorder()[1], repo=repo, seat="BENCH")
    finally:
        DH.REPO = real
        ORIGIN.update({"events": None, "fetch_rc": 0, "grep_rc": None})
    check(text and want in text and text.index(want) < text.index("fetch exit 1") and text.count("\n") == 0,
          "unpub: a failed fetch is named after the command, on the same line (%r)" % text)


def t_an_unpublished_item_refusal_publishes_nothing():
    item = "UNPUBLISHED_ITEM_NO_AUTO_PUBLISH"
    repo = _origin_repo("unpub2", {"OWNER.jsonl": [shard_line("file", id=item, title="t", seat="OWNER")]})
    runs_before = len(os.listdir(DH.runs_dir()))
    calls, run = recorder()
    rc, text = _origin_launch(repo, item, run)
    git = [c[0][:2] for c in GIT_CALLS]
    check(rc == 2 and calls == [] and git == [["git", "fetch"], ["git", "grep"]]
          and len(os.listdir(DH.runs_dir())) == runs_before,
          "unpub: refused with one fetch and one search only; no commit, push, clone, unit or record (%s, %d calls)"
          % (git, len(calls)))


def t_an_item_filed_nowhere_here_names_where_to_publish():
    item = "ITEM_FILED_IN_ANOTHER_CLONE"
    repo = _origin_repo("unpub3", {"BENCH.jsonl": [shard_line("note", id=item, text="x")]})
    rc, text = _origin_launch(repo, item, recorder()[1], seat="STEVE")
    want = ('no local shard holds it either; to pass, run in the clone that filed it: ./publish -m "ledger: %s filed" '
            '%s/STEVE.jsonl %s/OWNER.jsonl' % (item, DH.EVENTS_REL, DH.EVENTS_REL))
    check(rc == 2 and text.count("\n") == 0 and text.endswith(want),
          "unpub: filed nowhere here -> the command for the clone that filed it, with the launch seat's shard (%r)" % text)


def _cli_launch(extra, records=()):
    """main(['launch', ...] + extra) with launch() stubbed (no clone, no unit, no model run): -> (rc, text, caps the
    stub was handed). `records` are run records written for this call, in their own state dir."""
    import contextlib
    import io
    real_launch, real_state = DH.launch, os.environ["RM_DISPATCHER_STATE"]
    os.environ["RM_DISPATCHER_STATE"] = tempfile.mkdtemp(prefix="cap_", dir=TMP)
    caps = []
    DH.launch = lambda *a, **k: caps.append(a[5]) or (0, "DETACHED stub")
    buf = io.StringIO()
    try:
        for r in records:
            DH.write_record(r)
        with contextlib.redirect_stdout(buf):
            try:
                rc = DH.main(["launch", "--seat", "BENCH", "--item", "SOME_ITEM_TO_BUILD", "--brief", "b"] + extra)
            except SystemExit as e:
                rc = e.code
    finally:
        DH.launch, os.environ["RM_DISPATCHER_STATE"] = real_launch, real_state
    return rc, buf.getvalue(), caps


def _cap_rec(name, at, budget, **kw):
    return dict({"unit": "rm-detached-bench-cap-%s" % name, "at": T0 + at, "budget_usd": budget, "seat": "BENCH",
                 "item": "SOME_ITEM_TO_BUILD", "status": "finished"}, **kw)


def t_a_launch_without_a_cap_is_refused():
    """Boundary page design/specs/2026-11-19-launch-spend-cap/boundary.md: no default level (four runs stopped by $15)."""
    rc, text, caps = _cli_launch([])
    check(rc == 2 and caps == [] and "--budget-usd <USD>" in text and "--budget-usd 0" in text,
          "cap: a launch with no --budget-usd and no --resume is refused before anything runs (rc %s, %s, %r)"
          % (rc, caps, text[:160]))


def t_an_explicit_cap_is_carried_unchanged():
    got = [_cli_launch(["--budget-usd", v])[::2] for v in ("0", "40")]
    check(got == [(0, [0.0]), (0, [40.0])], "cap: --budget-usd 0 and 40 reach the launch unchanged (%s)" % got)
    rc, text, caps = _cli_launch(["--budget-usd", "-1"])
    check(rc == 2 and caps == [], "cap: a negative cap is refused (rc %s, %r)" % (rc, text[:100]))


def t_a_resume_carries_the_earlier_cap():
    out = os.path.join(TMP, "cap-result.out")
    with open(out, "w") as f:
        json.dump({"type": "result", "session_id": "sess-capfile"}, f)
    recs = [_cap_rec("old", 10, 15.0, session="sess-cap"), _cap_rec("zero", 20, 0.0, resume_session="sess-cap"),
            _cap_rec("other", 30, 99.0, session="sess-other"), _cap_rec("file", 40, 33.0, out=out)]
    rc, text, caps = _cli_launch(["--resume", "sess-cap"], recs)
    check(rc == 0 and caps == [0.0] and "rm-detached-bench-cap-zero" in text,
          "cap: --resume carries the newest record's cap, 0 as 0, and names it (rc %s, %s, %r)" % (rc, caps, text[:200]))
    rc, text, caps = _cli_launch(["--resume", "sess-capfile"], recs)
    check(rc == 0 and caps == [33.0], "cap: a record read by its result file's session id carries its cap (%s)" % caps)


def t_a_resume_with_a_cap_takes_the_stated_cap():
    rc, text, caps = _cli_launch(["--resume", "sess-cap", "--budget-usd", "60"], [_cap_rec("old", 10, 15.0, session="sess-cap")])
    check(rc == 0 and caps == [60.0], "cap: --resume with --budget-usd takes the stated cap (%s)" % caps)


def t_a_resume_whose_earlier_cap_cannot_be_read_is_refused():
    for recs, why in (([], "no record"), ([_cap_rec("nocap", 10, None, session="sess-lost")], "no numeric budget_usd")):
        rc, text, caps = _cli_launch(["--resume", "sess-lost"], recs)
        check(rc == 2 and caps == [] and "sess-lost" in text and "--budget-usd" in text,
              "cap: a resume whose earlier cap cannot be read is refused, no number guessed (%s: rc %s, %r)"
              % (why, rc, text[:160]))


def t_remote_host_launch_refuses_local_only_or_invalid_flags():
    """`launch --host SteveDesktop` must refuse --resume, --clone, non-RM_ --env, missing --budget-usd, and negative
    --budget-usd locally (rc 2) before probing the remote host or writing any run record."""
    import contextlib
    import io
    real_inner, real_park = DH._launch_on_host, DH.PARK_READER
    real_claim = DH.router_claim_refusal
    real_state, real_pool = os.environ["RM_DISPATCHER_STATE"], os.environ.get("RM_DETACHED_POOL")
    remote_calls = []

    def spy_inner(*a, **k):
        remote_calls.append((a, k))
        return 0

    DH._launch_on_host = spy_inner
    DH.PARK_READER = lambda: {}
    DH.router_claim_refusal = lambda *a, **k: None
    os.environ["RM_DISPATCHER_STATE"] = tempfile.mkdtemp(prefix="host_flags_", dir=TMP)
    os.environ["RM_DETACHED_POOL"] = tempfile.mkdtemp(prefix="host_pool_", dir=TMP)
    try:
        cases = (
            (["--host", "SteveDesktop", "--budget-usd", "5", "--resume", "sess-local-1"], "--resume"),
            (["--host", "SteveDesktop", "--budget-usd", "5", "--clone", "/tmp/local_clone"], "--clone"),
            (["--host", "SteveDesktop", "--budget-usd", "5", "--env", "BAD_VAR=1"], "--env"),
            (["--host", "SteveDesktop", "--budget-usd", "-5"], "--budget-usd"),
            (["--host", "SteveDesktop"], "--budget-usd"),
        )
        for extra, word in cases:
            remote_calls.clear()
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = DH.main(["launch", "--seat", "BENCH", "--item", "SOME_ITEM_TO_BUILD", "--brief", "b"] + extra)
            out = buf.getvalue()
            check(rc == 2 and remote_calls == [] and DH.record_units() == [] and word in out,
                  "host-flags: %s refused locally before SSH/record (rc %s, calls %d, out %r)"
                  % (extra, rc, len(remote_calls), out[:160]))
    finally:
        DH._launch_on_host, DH.PARK_READER = real_inner, real_park
        DH.router_claim_refusal = real_claim
        os.environ["RM_DISPATCHER_STATE"] = real_state
        if real_pool is None:
            os.environ.pop("RM_DETACHED_POOL", None)
        else:
            os.environ["RM_DETACHED_POOL"] = real_pool


def t_launch_host_guardian_is_that_machine():
    """`launch --host Guardian` (any letter case) and `--host SteveDesktop` reach one machine: one ssh door, one stored
    name; the words printed say Guardian. RIMMANDRAKE_SHOW_THE_MACHINE_NAME_GUARDIAN_IN_PLACE_OF, 2026-12-22."""
    import contextlib
    import io
    import run_host
    real = DH.launch_on_host, DH.PARK_READER, DH.router_claim_refusal
    env_before, got = dict(os.environ), []
    facts = {"reachable": True, "claude": True, "account": "a", "picked_account": "a", "push": True, "launcher": True,
             "clone": "~/rm/runs/clones/SOME_ITEM_TO_BUILD.det", "free_gb": 50}

    def spy(args, *a, **k):
        got.append(args.host)
        return 0

    DH.launch_on_host, DH.PARK_READER, DH.router_claim_refusal = spy, (lambda: {}), (lambda *a, **k: None)
    os.environ["RM_DISPATCHER_STATE"] = tempfile.mkdtemp(prefix="host_name_", dir=TMP)
    os.environ["RM_DETACHED_POOL"] = tempfile.mkdtemp(prefix="host_name_pool_", dir=TMP)
    try:
        for name in ("Guardian", "guardian", "SteveDesktop"):
            del got[:]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                rc = DH.main(["launch", "--seat", "BENCH", "--item", "SOME_ITEM_TO_BUILD", "--brief", "b",
                              "--host", name, "--budget-usd", "5"])
            check(rc == 0 and got == ["SteveDesktop"], "host-name: --host %s is stored as SteveDesktop (rc %s, %s, %r)"
                  % (name, rc, got, out.getvalue()[:200]))
            pl = run_host.plan(name, "SOME_ITEM_TO_BUILD", "/tmp/b.md", facts, budget=5)
            check(pl["verdict"] == "REMOTE" and run_host.HOSTS["stevedesktop"] in pl["argv"] and "Guardian" in pl["why"],
                  "host-name: %s starts through that machine's door and is called Guardian (%s)" % (name, pl["why"]))
    finally:
        DH.launch_on_host, DH.PARK_READER, DH.router_claim_refusal = real
        os.environ.clear()
        os.environ.update(env_before)


def t_an_offline_run_at_the_in_game_stage_names_no_game():
    """RIMMANDRAKE_FIX_OFFLINE_STEWARD_REFUSED_BY_GAME_A_WALK_HOLD (2026-11-21, 12:27 PM to 1:18 PM PST: eight launches of
    Pyrelands' offline steward run were refused by his walk hold on game a). Game a is stamped on an in-game run only:
    its RM_GAME_INSTANCE, else an item that names IN_GAME_ACCEPTANCE or IN_GAME_VISIT. A steward run at stage in_game
    names no game, so `pipe off game:a` does not refuse it; an in-game visit naming no game is still refused."""
    import control as C
    saved = os.environ.get("RM_CONTROL_DB")
    db = os.path.join(TMP, "control-game-stamp.db")
    os.environ["RM_CONTROL_DB"] = db
    try:
        C.init(db)
        C.switch("game:a", True, "his walk (test)", p=db)
        stage = {"RM_CONTROL_MOD": "Pyrelands", "RM_CONTROL_STAGE": "in_game"}
        for item, env, refused, what in (
                ("RIMMANDRAKE_ROUTE_PYRELANDS_VISIT_THREE_FAILURES_BACK", stage, False,
                 "a steward run at stage in_game, no game named"),
                ("RIMMANDRAKE_RUN_PYRELANDS_IN_GAME_VISIT_FOUR", stage, True,
                 "an in-game visit naming no game drives game a"),
                ("RIMMANDRAKE_RUN_PYRELANDS_IN_GAME_VISIT_FIVE", dict(stage, RM_GAME_INSTANCE="b"), False,
                 "an in-game visit on game b"),
                ("RIMMANDRAKE_RUN_PYRELANDS_IN_GAME_VISIT_SIX", dict(stage, RM_GAME_INSTANCE="a"), True,
                 "an in-game visit on game a")):
            KNOWN.add(item)     # filed on the fake origin/main
            calls, run = recorder()
            rc, text = DH.launch("BENCH", item, "Do the work.", "opus", None, 5, now=T0, runner=run, known={item},
                                 clone=CLONE, env=env)
            started = any(c[0][:1] == ["systemd-run"] for c in calls)
            ok = (rc == 2 and ("game:" + __import__("game_names").show("a")) in text and not started) if refused else (rc == 0 and started)
            check(ok, "game stamp: %s is %s while game a is held (rc %s: %s)" % (
                what, "refused" if refused else "launched", rc, " ".join(text.split())[:140]))
        C.switch("game:a", False, "walk over (test)", p=db)
    finally:
        KNOWN.intersection_update({"SOME_ITEM_TO_BUILD"})
        if saved is None:
            os.environ.pop("RM_CONTROL_DB", None)
        else:
            os.environ["RM_CONTROL_DB"] = saved


def t_a_launch_on_a_missing_clone_takes_a_pool_clone_instead():
    """Boundary page design/specs/2026-11-22-launch-missing-clone/boundary.md. Measured 2026-11-22: two runs given
    --clone <path the pool had taken back> started and died in one second (FileNotFoundError claude_bounded.sh) while the
    launch printed DETACHED."""
    item = "SOME_ITEM_TO_BUILD"
    gone = os.path.join(TMP, "pool-took-it-back", "clone")
    pool = os.path.join(TMP, "missingpool")
    os.makedirs(os.path.join(pool, "clones", item + ".det", ".git"), exist_ok=True)   # the pool clone a launch reuses
    open(os.path.join(pool, "clones", item + ".det", "sync"), "w").close()   # a whole clone has its ./sync (a half-made one is replaced)
    os.environ["RM_DETACHED_POOL"] = pool
    try:
        rc, text = DH.launch("BENCH", item, "Build.", "sonnet", 600, 5, now=T0 + 7, runner=recorder()[1], known=KNOWN,
                             clone=gone)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
    check(not os.path.exists(gone), "missing clone: the launch never made the path it was given")
    check("--clone %s" % gone in text and text.count("NOTE (form, repaired): ") == 1
          and rc == 0 and "clone %s (reused" % os.path.join(pool, "clones", item + ".det") in text,
          "missing clone: no unit started in the missing path, one NOTE says the pool clone was taken (rc %s): %s"
          % (rc, text[:400]))


def test_clone_shape():
    """RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG: a mod run (or one that asks) gets every file, every
    other run a slim clone; a slim clone's brief says the media are left out, not gone."""
    check(DH.clone_full("X", {"RM_CONTROL_MOD": "Pyrelands"}) and DH.clone_full("RIMMANDRAKE_PYRELANDS_IN_GAME_VISIT_3")
          and DH.clone_full("X", {"RM_CLONE_FULL": "1"}) and not DH.clone_full("RIMMANDRAKE_FIX_A_TOOL", {})
          and not DH.clone_full("X", None) and not DH.clone_full("X", {"RM_CLONE_FULL": "0"}),
          "shape: a mod run, an in-game item and RM_CLONE_FULL=1 get a full clone; any other run a slim one")
    d = tempfile.mkdtemp(prefix="shape-", dir=TMP)
    subprocess.run(["git", "init", "-q", d], check=True)
    check(DH.slim_line(d) == "" and DH.slim_line(os.path.join(d, "absent")) == "", "shape: a full clone's brief has no slim line")
    subprocess.run(["git", "-C", d, "sparse-checkout", "set", "--no-cone", *DH_SC().SLIM_PATTERNS], check=True,
                   capture_output=True)
    line = DH.slim_line(d)
    check("slim" in line and "png" in line and "shape . --full" in line, "shape: a slim clone's brief says so: %r" % line[:80])


def DH_SC():
    import scratch_clone
    return scratch_clone


def t_origin_check_reads_the_legacy_ledger_file_too():
    """RIMMANDRAKE_LAUNCH_OLD_LEDGER_ITEMS_PAINT_LIST_REFUSED_TWICE: an old item is filed in the frozen legacy
    `ledger/events.jsonl`, not a shard. On a REAL git origin (the fake runner ignores pathspecs): the item filed only in the
    legacy file, one filed only in a shard, and an id no file names."""
    base = os.path.join(TMP, "legacy_origin")
    origin, work = os.path.join(base, "origin.git"), os.path.join(base, "work")
    led = os.path.join(work, "infrastructure", "state", "ledger")

    def git(*a, cwd=work):
        r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                           cwd=cwd, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("git %s: %s" % (a, r.stderr))
        return r
    os.makedirs(base, exist_ok=True)
    git("init", "-q", "--bare", "-b", "main", origin, cwd=base)
    git("init", "-q", "-b", "main", work, cwd=base)
    os.makedirs(os.path.join(led, "events"), exist_ok=True)
    with open(os.path.join(led, "events.jsonl"), "w") as f:
        f.write(shard_line("file", id="OLD_ITEM_FILED_IN_LEGACY_FILE", title="t") + "\n")
    with open(os.path.join(led, "events", "BENCH.jsonl"), "w") as f:
        f.write(shard_line("file", id="NEW_ITEM_FILED_IN_A_SHARD", title="t") + "\n")
        f.write(shard_line("note", id="ONLY_A_NOTE_NAMES_THIS_ITEM", text="t") + "\n")
    git("add", "-A")
    git("commit", "-q", "-m", "ledger")
    git("remote", "add", "origin", origin)
    git("push", "-q", "origin", "main")
    got = {i: DH.origin_check(i, runner=subprocess.run, repo=work, seat="BENCH")
           for i in ("OLD_ITEM_FILED_IN_LEGACY_FILE", "NEW_ITEM_FILED_IN_A_SHARD", "ONLY_A_NOTE_NAMES_THIS_ITEM",
                     "NO_SUCH_ITEM_EVER")}
    check(got["OLD_ITEM_FILED_IN_LEGACY_FILE"] is None, "legacy: an item filed only in the legacy events.jsonl is on origin/main (%r)"
          % got["OLD_ITEM_FILED_IN_LEGACY_FILE"])
    check(got["NEW_ITEM_FILED_IN_A_SHARD"] is None, "legacy: an item filed in a shard is still on origin/main")
    check(all(got[i] and "is not on origin/main" in got[i] for i in ("ONLY_A_NOTE_NAMES_THIS_ITEM", "NO_SUCH_ITEM_EVER")),
          "legacy: a note's mention and an unknown id are still refused")


class RE:
    """A runner answer with its own stdout, stderr and exit code."""
    def __init__(self, rc=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


def publish_steps(publish_answer, bundle):
    """Runs one return whose ./publish answers `publish_answer`; -> the return steps. bundle=None: the shard publish (the run
    left a dirty shard); a path: the bundle note's publish."""
    unit, clone = det_clone("PUBSTEP_%d" % len(os.listdir(DH.runs_dir())))
    calls, base = sh_runner(shard_dirty=bundle is None)

    def run(argv, **kw):
        if argv[0] == "./publish":
            calls.append(list(argv))
            return publish_answer
        return base(argv, **kw)
    seen, ev = fake_evictor(bundle=bundle)
    os.environ["RM_DETACHED_POOL"] = POOL
    try:
        DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
    return [x for x in DH.read_record(unit).get("return_steps", []) if x.startswith("publish")]


def t_a_return_step_says_failed_only_for_a_failure():
    """RIMMANDRAKE_FIX_RETURN_STEP_SAYS_FAILED_WHEN_PUBLISH_LANDED: a push-lock line of 600 characters on stderr pushed
    `PUBLISHED <sha>` out of the last 400 characters, and a publish that landed was written as FAILED."""
    lock = "waiting for the push lock held by: ./publish --ledger -m ledger: SOME_OTHER_ITEM " + "x" * 520
    for name, bundle in (("publish", None), ("publish note", "/store/orphans/bundles/PUBSTEP")):
        landed = "an earlier line\nPUBLISHED 0123456789ab\n"
        steps = " | ".join(publish_steps(RE(0, landed, lock), bundle))
        check("0123456789" in steps and "FAILED" not in steps,
              "%s: a landed publish shows its sha when a long push-lock line follows on stderr (%s)" % (name, steps[:90]))
        steps = " | ".join(publish_steps(RE(0, landed, ""), bundle))
        check("0123456789" in steps and "FAILED" not in steps, "%s: a landed publish with an empty stderr shows its sha" % name)
        steps = " | ".join(publish_steps(RE(1, "something else\n", "the end of stderr"), bundle))
        check("FAILED (exit 1)" in steps and "the end of stderr" in steps and "no PUBLISHED line" not in steps,
              "%s: a non-zero exit reads FAILED with the exit code and the end of stderr (%s)" % (name, steps[:90]))
        steps = " | ".join(publish_steps(RE(0, "nothing printed that lands\n", lock), bundle))
        check("no PUBLISHED line" in steps and "FAILED" not in steps,
              "%s: exit 0 with no PUBLISHED line reads \"no PUBLISHED line\", not FAILED (%s)" % (name, steps[:90]))
    unit, _ = det_clone("PUBSTEP_NOTHING")
    calls, run = sh_runner(shard_dirty=False)
    seen, ev = fake_evictor()
    os.environ["RM_DETACHED_POOL"] = POOL
    try:
        DH.return_clone(unit, now=T0, runner=run, evictor=ev, busy=not_busy)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
    steps = DH.read_record(unit).get("return_steps", [])
    check("publish nothing to publish" in steps and "FAILED" not in " ".join(steps) and all(c[0] != "./publish" for c in calls),
          "publish: nothing to publish runs no publish and the step says so (%s)" % steps)


def t_live_builder_reloads_under_one_unit():
    import game_lock

    with tempfile.TemporaryDirectory(dir=TMP) as root:
        unit = "rm-cards-fixture"
        brief = os.path.join(root, "brief.md")
        with open(brief, "w", encoding="utf-8") as fh:
            fh.write("Build Fixture 0.1.0")
        rec = {"unit": unit, "clone": root, "seat": "BENCH", "item": "FIXTURE", "state": root,
               "brief_file": brief, "out": brief + ".out", "err": brief + ".err", "budget_usd": 0,
               "model": "opus", "env": {"RM_REPORT_CARDS": "1", "RM_CONTROL_MOD": "Fixture"}}
        cmd = DH.launch_argv(rec, "", "claude")
        check("segments" in cmd, "the production unit body wraps the builder command")
        if "segments" not in cmd:
            return
        calls, released = [], []
        import control
        db = os.path.join(root, "control.sqlite")
        control.init(db)
        def session(argv, **kw):
            calls.append((kw["cwd"], kw["env"]["RM_DRIVER_PID"], kw["input"], list(argv)))
            if len(calls) == 1:
                with open(kw["env"]["RM_CARDS_STATE"] + ".json", "w", encoding="utf-8") as fh:
                    json.dump({"game": "ArchSmall", "deployed_build": "fixture-build", "scene_save": "fixture-save"}, fh)
            result = "state saved, restart me" if len(calls) <= 2 else "cards complete"
            return subprocess.CompletedProcess(argv, 0, json.dumps({"result": result, "session_id": argv[-1]}))

        with patch.dict(os.environ, {"RM_CONTROL_DB": db}), \
             patch.object(game_lock, "query_all", return_value=[{"game": "b", "holder": {"pid": os.getpid()}}]), \
             patch.object(game_lock, "release", side_effect=lambda game: released.append(game)), \
             patch.object(game_lock, "aim_env", side_effect=lambda _, env: env):
            rc = DH.run_card_unit(rec, cmd[cmd.index("segments") + 4:], runner=session)
        check(rc == 0 and len(calls) == 3 and all(row[:2] == (root, str(os.getpid())) for row in calls)
              and len({row[3][-1] for row in calls}) == 3 and released == ["b"],
              "one unit keeps one staged game, clone and sole lock holder across three fresh sessions")
        check(len(calls) == 3 and all("Reconcile first" in row[2] for row in calls[1:]),
              "each next session takes the staged checkpoint")
        import report_cards as RC
        check(RC.run_session(unit, record=lambda _: rec) == calls[-1][3][-1],
              "the tick sees the second session under the original unit")


def t_holder_checkpoint_reads_its_earlier_dispatch_grant():
    from datetime import datetime, timezone

    import modledger

    now = int(time.time())
    def epoch(seconds):
        return datetime.fromtimestamp(seconds, timezone.utc).isoformat()

    events = [
        {"id": "grant", "writer": "DISPATCH", "ts": epoch(now - 10), "kind": "lease.grant",
         "body": {"lease": "u1", "token": 1}},
        {"id": "save", "writer": "HOLDER.u1", "ts": epoch(now + 1), "kind": "session.checkpoint", "token": 1,
         "body": {"game": "ArchSmall", "deployed_build": "fixture-build", "scene_save": "fixture-save"}},
    ]
    with patch.object(modledger, "read", return_value=events):
        checkpoint, _, _ = DH.card_segment_evidence(TMP, "Fixture", "HOLDER.u1", now)
    check(checkpoint and checkpoint["scene_save"] == "fixture-save", "the holder checkpoint keeps its grant")


def t_a_despite_load_launch_notes_the_item_in_the_ledger():
    """RIMMANDRAKE_RECORD_DESPITE_LOAD_LAUNCH_IN_LEDGER_NOT_RUN_FILE_ONLY: a launch started over the machine's load
    line with --despite-load ALSO writes one ledger `note` event on the run's item holding the reason and all three
    load readings (1m/5m/15m). The launch does not publish the note: on 2026-12-24 that publish kept two launches
    waiting 4 and 3.5 min on a loaded Guardian after their runs had started, and the list tick behind them. The note
    lands with the run's next ledger landing (its finish step lands the seat's shard at the latest). A normal launch without --despite-load, a failed launch, and a refused
    blank-reason launch write no note. A ledger-note failure warns without failing an already-started run."""
    import contextlib
    import io
    import machine_line as ML
    import selftest_ledger_landing as LL

    item = "SOME_ITEM_TO_BUILD"
    reason = "urgent publish fix cannot wait for Archmagi load"
    line, _, _ = ML.line_of(14)
    over = {"load1": round(line + 3.0, 1), "load5": round(line + 0.9, 1), "load15": round(line + 0.5, 1), "cores": 14}
    under = {"load1": round(max(0.5, line - 2.0), 1), "load5": round(max(0.5, line - 3.0), 1),
             "load15": round(max(0.5, line - 4.0), 1), "cores": 14}
    real_cli = os.path.join(HERE, "cli.py")

    def run_case(extra_argv, reading, systemd_rc=0, note_rc=None):
        root = tempfile.mkdtemp(prefix="despite_load_", dir=TMP)
        state = os.path.join(root, "state")
        with patch.object(LL, "TMP", root):
            clone = LL.fixture("launch")
        _bounded(clone)
        bench_shard = os.path.join(clone, LL.SEAT_SHARD)
        with open(bench_shard, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"seat": "BENCH", "event": "file", "id": item, "title": "t", "kind": "fix",
                                 "for": "BENCH", "ts": "2026-12-02T20:00:00Z", "tsn": 1796241600000000000},
                                separators=(",", ":")) + "\n")
        LL.git(clone, "add", "--", LL.SEAT_SHARD)
        LL.git(clone, "commit", "-m", "file the fixture item", "--", LL.SEAT_SHARD)
        LL.git(clone, "push", "origin", "HEAD:main")

        note_calls = []
        sysd_calls = []

        def fake_runner(argv, **kw):
            if argv[:2] in (["git", "fetch"], ["git", "grep"]):
                return fake_origin_git(argv, kw)
            if len(argv) >= 4 and argv[1].endswith("cli.py") and argv[2] == "note":
                note_calls.append((list(argv), kw.get("cwd")))
                if note_rc is not None:
                    return R(note_rc, "WRITTEN, NOT PUBLISHED: simulated push failure")
                # The real note and publish run against the fixture's bare origin.
                with patch.object(LL, "TMP", root):
                    env = LL.cli_env(clone)
                env["RIMFLOW_SEAT"] = kw.get("env", os.environ)["RIMFLOW_SEAT"]
                return subprocess.run([sys.executable, real_cli, *argv[2:]], cwd=clone,
                                      capture_output=True, text=True, env=env, timeout=60)
            sysd_calls.append((list(argv), dict(kw)))
            return R(systemd_rc, "systemd-run failed" if systemd_rc else "")

        saved = (DH.launch, DH.LOAD_READER, DH.PARK_READER, os.environ["RM_DISPATCHER_STATE"])
        os.environ["RM_DISPATCHER_STATE"] = state
        DH.LOAD_READER = lambda: dict(reading)
        DH.PARK_READER = lambda: {}

        def wrapped_launch(*a, **k):
            k["runner"] = fake_runner
            k["known"] = {item}
            k["admit"] = None
            return DH.OWN_LAUNCH(*a, **k)

        DH.launch = wrapped_launch
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), patch.dict(os.environ, {"RIMFLOW_SEAT": "BUILD"}):
                try:
                    rc = DH.main(["launch", "--seat", "BENCH", "--item", item, "--brief", "Do the work.",
                                  "--model", "sonnet", "--budget-usd", "5", "--clone", clone] + extra_argv)
                except SystemExit as e:
                    rc = e.code
        finally:
            DH.launch, DH.LOAD_READER, DH.PARK_READER, os.environ["RM_DISPATCHER_STATE"] = saved

        LL.git(clone, "fetch", "--quiet", "origin", "main")
        events = [json.loads(ln) for ln in LL.git(clone, "show", "origin/main:" + LL.SEAT_SHARD).splitlines()]
        landed = [e for e in events if e.get("event") == "note" and e.get("id") == item]
        with open(bench_shard, encoding="utf-8") as fh:
            notes = [e for e in map(json.loads, fh) if e.get("event") == "note" and e.get("id") == item]
        if note_rc is None:
            check(landed == [], "despite-load: the launch waits for no publish of the note (%r)" % (landed,))
        rdir = DH.runs_dir(state, create=False)
        units = [f[:-5] for f in os.listdir(rdir) if f.endswith(".json")] if os.path.isdir(rdir) else []
        rec = DH.read_record(units[0], state) if units else None
        return rc, buf.getvalue(), sysd_calls, note_calls, notes, rec, clone

    # 1. --despite-load over the line: launches AND leaves one `note` event on the item with reason + 3 load readings
    rc, text, sysd, ncalls, notes, rec, clone = run_case(["--despite-load", reason], over)
    check(rc == 0 and len(sysd) == 1, "despite-load: launch succeeded (rc %s, %d systemd calls)" % (rc, len(sysd)))
    check(len(ncalls) == 1 and ncalls[0][1] == clone and "--publish" not in ncalls[0][0]
          and ncalls[0][0][2:4] == ["note", item],
          "despite-load: one cli.py note call on the item from the clone, with no publish (%r)" % (ncalls,))
    nt = (notes[0].get("text") or "") if notes else ""
    check(len(notes) == 1 and reason in nt,
          "despite-load: the clone's BENCH shard holds one `note` on %s with the reason (%d notes, %r)"
          % (item, len(notes), nt[:200]))
    check(all(("%.1f" % over[k]) in nt for k in ("load1", "load5", "load15")) and "per CPU (load" in nt and "14 CPUs" in nt
          and "--despite-load" in nt,
          "despite-load: ledger note text holds all three load readings (1m/5m/15m) and cores (%r)" % (nt[:200],))

    check((rec or {}).get("despite_load_note", "").startswith("written"),
          "despite-load: launch records a written note (%r)" % (rec or {}).get("despite_load_note"))
    # the landing that finish runs (ledger_landing.publish_argv on the seat's shard) carries the note to origin/main
    import ledger_landing
    with patch.object(LL, "TMP", os.path.dirname(clone)):
        env = LL.cli_env(clone)
    pub = subprocess.run(ledger_landing.publish_argv("ledger: detached run on %s ended" % item, [LL.SEAT_SHARD],
                                                     pub=[sys.executable, ledger_landing.PUBLISH_PY]),
                         cwd=clone, capture_output=True, text=True, env=env, timeout=120)
    LL.git(clone, "fetch", "--quiet", "origin", "main")
    check(reason in LL.git(clone, "show", "origin/main:" + LL.SEAT_SHARD),
          "despite-load: the run's next ledger landing carries the note to origin/main (%r)" % (
              (pub.stdout + pub.stderr)[-400:],))

    # 2. Normal launch without --despite-load: no ledger note
    rc2, _text2, sysd2, ncalls2, notes2, _rec2, _c2 = run_case([], under)
    check(rc2 == 0 and len(sysd2) == 1 and ncalls2 == [] and notes2 == [],
          "despite-load: normal launch without --despite-load writes no ledger note (rc %s, %d calls, %d notes)"
          % (rc2, len(ncalls2), len(notes2)))

    # 3. Failed launch with --despite-load: systemd-run fails -> no ledger note
    rc3, _text3, _sysd3, ncalls3, notes3, _rec3, _c3 = run_case(["--despite-load", reason], over, systemd_rc=1)
    check(rc3 == 1 and ncalls3 == [] and notes3 == [],
          "despite-load: failed launch writes no ledger note (rc %s, %d calls, %d notes)"
          % (rc3, len(ncalls3), len(notes3)))

    # 4. Refused blank --despite-load: held -> no launch and no ledger note
    rc4, _text4, sysd4, ncalls4, notes4, _rec4, _c4 = run_case(["--despite-load", "   "], over)
    check(rc4 in (2, 3) and sysd4 == [] and ncalls4 == [] and notes4 == [],    # 3: queued (hand_queue.QUEUED_RC)
          "despite-load: blank reason is held and writes no ledger note (rc %s)" % rc4)

    # 5. Ledger note failure does not fail an already-started run, records status and warns in output
    rc5, text5, sysd5, ncalls5, _notes5, rec5, _c5 = run_case(["--despite-load", reason], over, note_rc=4)
    check(rc5 == 0 and len(sysd5) == 1 and len(ncalls5) == 1 and (rec5 or {}).get("status") == "running"
          and "failed" in ((rec5 or {}).get("despite_load_note") or "").lower()
          and "despite-load" in text5.lower() and "exit 4" in text5.lower(),
          "despite-load: note failure keeps running launch rc 0, records status and warns (rc %s, status %r, rec_note %r)"
          % (rc5, (rec5 or {}).get("status"), (rec5 or {}).get("despite_load_note")))


def t_a_conductor_hand_launch_passes_all_off_and_a_helper_is_refused():
    """RIMMANDRAKE_LET_CONDUCTOR_LAUNCH_PAST_ALL_OFF_LANE_LEAKED_TWO: with `all` off, the Conductor window's hand launch
    with --despite-off WHY carries the pass on its record and into the control spec, control admits it (one
    despite_off act, no switch moved), and a tick's launch beside it starts nothing. A launched run's and a program's
    launch with the flag are refused before any start. A launch on another host carries the flag to the host's launcher.
    Red on the parent: the flag does not exist (argparse exits 2)."""
    import contextlib
    import io
    import control as C
    import run_host as RH
    seen = []

    def stand_in(seat, item, brief, mdl, max_s, budget, **kw):
        seen.append({"item": item, "extra": dict(kw.get("extra") or {})})
        return 0, "launched (stand-in)"
    real, real_reader, env_before = DH.launch, DH.PARK_READER, dict(os.environ)
    DH.launch, DH.PARK_READER = stand_in, (lambda: {})
    db = os.path.join(TMP, "despite_off_control.db")
    os.environ.update(RM_CONTROL_DB=db, RM_CONTROL_UNSEEDED="1", AGENT_SEAT="BENCH", RIMFLOW_SEAT="BENCH")
    why = "the Conductor launches one ticket while the lanes stay off"
    argv = ["launch", "--seat", "BENCH", "--item", "SOME_ITEM_TO_BUILD", "--brief", "work it", "--model", "sonnet",
            "--budget-usd", "1", "--env", "RM_CONTROL_WORK=pipeline"]

    def main_out(args):
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = DH.main(args)
        except SystemExit as e:
            rc = e.code
        return rc, buf.getvalue()
    try:
        os.environ["RM_ROLE_UNIT"] = "rm-detached-bench-some-helper-1796035934"
        rc, out = main_out(argv + ["--despite-off", "a helper tries it"])
        check(rc == 2 and not seen and "launched run" in out, "a helper's launch with --despite-off is refused "
              "before any start (rc %r: %s)" % (rc, out[-300:]))
        os.environ.pop("RM_ROLE_UNIT", None)       # the Conductor window launches by hand
        rc, out = main_out(argv + ["--despite-off", why, "--by-program", "list_dispatch"])
        check(rc == 2 and not seen and "program" in out, "a program's launch with --despite-off is refused (rc %r: %s)"
              % (rc, out[-300:]))
        rc, out = main_out(argv + ["--despite-off", why])
        check(rc == 0 and len(seen) == 1 and seen[0]["extra"].get("despite_off") == why,
              "the Conductor's launch with --despite-off goes on and its record carries WHY (rc %r: %s; %r)"
              % (rc, out[-300:], seen))
        rec = dict(seen[0]["extra"] if seen else {}, env={})
        sp = DH.control_spec(rec, "rm-detached-bench-conductor-probe-1", "SOME_ITEM_TO_BUILD", "sonnet", "BENCH")
        check(sp.get("despite_off") == why, "the control spec carries the pass (%r)" % sp)
        C.init(db)
        C.switch("all", True, "his order: the lanes stop", p=db)
        a = C.admit(sp, p=db)
        check(a["ok"] and a.get("despite_off_act"), "with all off, control admits the Conductor's launch by its own "
              "act (%r)" % a)
        tick = DH.control_spec({"env": {}}, "rm-detached-bench-lane-tick-probe-1", "OTHER_ITEM", "sonnet", "BENCH")
        t = C.admit(tick, p=db)
        check(not t["ok"] and "OFF (all" in (t["why"] or ""), "a tick's launch beside it starts nothing (%r)" % t)
        check([r["scope"] for r in C.switches(p=db)] == ["all"], "no switch moved")
        facts = {"reachable": True, "claude": True, "account": "x", "picked_account": "x", "push": True,
                 "launcher": True, "clone": "/home/x/rm/bench", "free_gb": 50}
        pl = RH.plan("stevedesktop", "SOME_ITEM_TO_BUILD", "/tmp/b.md", facts, budget=1, despite_off=why)
        cmd = " ".join(pl.get("argv") or [])
        check(pl["verdict"] == "REMOTE" and "--despite-off" in cmd and "lanes stay off" in cmd,
              "a launch on SteveDesktop carries --despite-off to the host's launcher (%r)" % pl)
    finally:
        DH.launch, DH.PARK_READER = real, real_reader
        os.environ.clear()
        os.environ.update(env_before)


def t_an_ordered_fix_launch_passes_its_mod_off():
    """RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD: the owner ordered a FlowWorks guard landed while
    `pipe off FlowWorks` stood, and the launcher refused it (2026-12-05). The Conductor window's hand launch with
    --ordered-fix WHY carries the order (who, why) on its record and into the control spec, and control admits it past
    the mod's off by one ordered_fix act. With no order the same launch is refused; a launched run's and a program's
    launch with the flag are refused before any start; a launch on another host carries the flag. Red on the parent:
    the flag does not exist (argparse exits 2)."""
    import contextlib
    import io
    import control as C
    import run_host as RH
    seen = []

    def stand_in(seat, item, brief, mdl, max_s, budget, **kw):
        seen.append({"item": item, "extra": dict(kw.get("extra") or {})})
        return 0, "launched (stand-in)"
    real, real_reader, env_before = DH.launch, DH.PARK_READER, dict(os.environ)
    DH.launch, DH.PARK_READER = stand_in, (lambda: {})
    db = os.path.join(TMP, "ordered_fix_control.db")
    os.environ.update(RM_CONTROL_DB=db, RM_CONTROL_UNSEEDED="1", AGENT_SEAT="BENCH", RIMFLOW_SEAT="BENCH",
                      RM_CONTROL_MODS="Pyrelands,Graffiti")
    why = "Conductor: the owner ordered the guard landed now"
    argv = ["launch", "--seat", "BENCH", "--item", "SOME_ITEM_TO_FIX", "--brief", "fix it", "--model", "sonnet",
            "--budget-usd", "1", "--env", "RM_CONTROL_MOD=Pyrelands"]

    def main_out(args):
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = DH.main(args)
        except SystemExit as e:
            rc = e.code
        return rc, buf.getvalue()
    try:
        os.environ["RM_ROLE_UNIT"] = "rm-detached-bench-some-helper-1796035934"
        rc, out = main_out(argv + ["--ordered-fix", "a helper orders itself"])
        check(rc == 2 and not seen and "launched run" in out, "a helper's launch with --ordered-fix is refused "
              "before any start (rc %r: %s)" % (rc, out[-300:]))
        os.environ.pop("RM_ROLE_UNIT", None)       # the Conductor window launches by hand
        rc, out = main_out(argv + ["--ordered-fix", why, "--by-program", "list_dispatch"])
        check(rc == 2 and not seen and "program" in out, "a program's launch with --ordered-fix is refused (rc %r: %s)"
              % (rc, out[-300:]))
        rc, out = main_out(argv + ["--ordered-fix", why])
        order = seen[0]["extra"].get("ordered_fix") if seen else None
        check(rc == 0 and len(seen) == 1 and order and order.get("why") == why and order.get("by") == "conductor",
              "the Conductor's launch with --ordered-fix goes on and its record carries who and why (rc %r: %s; %r)"
              % (rc, out[-300:], seen))
        rec = dict(seen[0]["extra"] if seen else {}, env={"RM_CONTROL_MOD": "Pyrelands"})
        sp = DH.control_spec(rec, "rm-detached-bench-ordered-probe-1", "SOME_ITEM_TO_FIX", "sonnet", "BENCH")
        check(sp.get("ordered_fix") == order, "the control spec carries the order (%r)" % sp)
        C.init(db)
        import control_settings as S
        S.seed_fixture_store(db, steps={"mod-pipeline-steering"})
        C.switch("mod:Pyrelands", True, "his word: Pyrelands does not start yet", p=db)
        a = C.admit(sp, p=db)
        check(a["ok"], "with Pyrelands off, control admits the ordered launch (%r)" % a)
        acts = [dict(x) for x in C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)]
        check(len(acts) == 1 and acts[0]["why"] == why, "by one ordered_fix act with its why (%r)" % acts)
        plain = DH.control_spec({"env": {"RM_CONTROL_MOD": "Pyrelands"}}, "rm-detached-bench-plain-probe-1",
                                "SOME_ITEM_TO_FIX", "sonnet", "BENCH")
        t = C.admit(plain, p=db)
        check(not t["ok"] and "mod:Pyrelands" in (t["why"] or ""), "planted: the same launch with no order is "
              "refused by the off (%r)" % t)
        # the same pair for the one-mod rule's NOT ADVANCING refusal (item
        # RIMMANDRAKE_CARRY_ORDERED_FIX_INTO_FRESH_READER_REPAIR_SESSION): the launch's order passes it by its own act
        S.set_values({"mod_pipeline.advancing": ["Graffiti"]}, "ordered fix launch test", p=db)
        C.switch("mod:Pyrelands", False, "lifted for the one-mod rule case", p=db)
        sp2 = DH.control_spec(rec, "rm-detached-bench-ordered-probe-2", "SOME_ITEM_TO_FIX", "sonnet", "BENCH")
        a2 = C.admit(sp2, p=db)
        acts = [dict(x) for x in C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)]
        check(a2["ok"] and "NOT ADVANCING" in acts[-1]["before"] and acts[-1]["why"] == why,
              "off the advancing list, the ordered launch is admitted by an ordered_fix act that names NOT ADVANCING "
              "(%r; %r)" % (a2, acts[-1:]))
        plain2 = DH.control_spec({"env": {"RM_CONTROL_MOD": "Pyrelands"}}, "rm-detached-bench-plain-probe-2",
                                 "SOME_ITEM_TO_FIX", "sonnet", "BENCH")
        t2 = C.admit(plain2, p=db)
        check(not t2["ok"] and "NOT ADVANCING" in (t2["why"] or ""), "planted: the same launch with no order is "
              "refused by the one-mod rule (%r)" % t2)
        facts = {"reachable": True, "claude": True, "account": "x", "picked_account": "x", "push": True,
                 "launcher": True, "clone": "/home/x/rm/bench", "free_gb": 50}
        pl = RH.plan("stevedesktop", "SOME_ITEM_TO_FIX", "/tmp/b.md", facts, budget=1, ordered_fix=why)
        cmd = " ".join(pl.get("argv") or [])
        check(pl["verdict"] == "REMOTE" and "--ordered-fix" in cmd and "guard landed now" in cmd,
              "a launch on SteveDesktop carries --ordered-fix to the host's launcher (%r)" % pl)
    finally:
        DH.launch, DH.PARK_READER = real, real_reader
        os.environ.clear()
        os.environ.update(env_before)


def t_a_brief_naming_an_off_mod_is_said_at_launch():
    """RIMMANDRAKE_MAKE_DETACHED_HELPER_PY_LAUNCH_FROM_THE_CONDUCTOR: three workers on 2026-12-14 landed a fix on a
    switched-off mod (GimmeSomeSlack, LeaningScrub) and could not run their own fresh read; the Conductor read each by
    hand (acts ct_001064 to ct_001074). A Conductor hand launch whose brief names files of a mod that `pipe off` holds,
    with no --ordered-fix, says so at launch and names the flag; his hold is said too (no order passes it); a program's
    launch and a launched run get no note; a store that cannot be read is said, never "no off". With --ordered-fix the
    order carries the brief's mods, so a gate inside a run whose spec names no mod (a direct line) passes the off
    (control.gate_order). Red on the parent: brief_off_note does not exist, and the order covers no mod."""
    import contextlib
    import io
    import types
    import control as C
    check(DH.brief_mods("fix src/RimMandrake/Pyrelands/Source/Heat.cs and "
                        "/home/mandrake/rm/bench/src/RimMandrake/GimmeSomeSlack/Patches/x.xml. Also read "
                        "design/concepts/Stillsand/version/live_plan.md and src/RimMandrake/rimflow/control.py")
          == ["GimmeSomeSlack", "Pyrelands", "Stillsand"], "the brief's mods are read from its paths, pipeline files "
          "name none (%r)" % DH.brief_mods("src/RimMandrake/Pyrelands/a.cs"))
    off = {"Pyrelands": {"mod": "Pyrelands", "control": True, "act": "ct_9", "at_pacific": "now", "said": "off"}}
    mine = types.SimpleNamespace(seat="BENCH", by_program=None, ordered_fix=None)
    brief = "Fix src/RimMandrake/Pyrelands/Source/Heat.cs now."
    note, mods = DH.brief_off_note(mine, brief, env={}, holds=lambda: off)
    check(note and note.startswith("NOTE") and "Pyrelands" in note and "This launch is the order" in note
          and "fresh_reader.py read --ordered" in note and mods == ["Pyrelands"],
          "no flag: the launch says the off and that its own launch order passes it (%r)" % note)
    ordered = types.SimpleNamespace(seat="BENCH", by_program=None, ordered_fix="the owner ordered it")
    check(DH.brief_off_note(ordered, brief, env={}, holds=lambda: off) == (None, ["Pyrelands"]),
          "with --ordered-fix nothing is said, and the mods go to the order")
    check(DH.brief_off_note(mine, "Fix src/RimMandrake/rimflow/control.py", env={}, holds=lambda: off) == (None, []),
          "planted: a brief of pipeline files says nothing")
    check(DH.brief_off_note(mine, brief, env={}, holds=lambda: {})[0] is None, "planted: no off, no note")
    prog = types.SimpleNamespace(seat="BENCH", by_program="list_dispatch", ordered_fix=None)
    check(DH.brief_off_note(prog, brief, env={}, holds=lambda: off)[0] is None, "a program's launch gets no note")
    check(DH.brief_off_note(mine, brief, env={"RM_ROLE_UNIT": "rm-detached-bench-x-1"}, holds=lambda: off)[0] is None,
          "a launched run's launch gets no note")
    his = {"Pyrelands": {"mod": "Pyrelands", "date": "2026-11-16", "said": "Pyrelands waits"}}
    n2 = DH.brief_off_note(ordered, brief, env={}, holds=lambda: his)[0]
    check(n2 and "HELD BY OWNER" in n2 and "No order passes" in n2, "his hold is said even with an order (%r)" % n2)
    import mod_owner_hold as MOH

    def unreadable():
        raise MOH.Unreadable("planted")
    n3 = DH.brief_off_note(mine, brief, env={}, holds=unreadable)[0]
    check(n3 and "could not be read" in n3 and "planted" in n3, "an unreadable store is said (%r)" % n3)
    # end to end: the Conductor's launch of a direct-line-shaped run (no RM_CONTROL_MOD) on a real control store
    seen = []

    def stand_in(seat, item, brief, mdl, max_s, budget, **kw):
        seen.append({"item": item, "extra": dict(kw.get("extra") or {})})
        return 0, "launched (stand-in)"
    real, real_reader, env_before = DH.launch, DH.PARK_READER, dict(os.environ)
    DH.launch, DH.PARK_READER = stand_in, (lambda: {})
    db = os.path.join(TMP, "brief_off_control.db")
    os.environ.update(RM_CONTROL_DB=db, RM_CONTROL_UNSEEDED="1", AGENT_SEAT="BENCH", RIMFLOW_SEAT="BENCH",
                      RM_CONTROL_MODS="Pyrelands,Graffiti")
    for k in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_OWNER_HOLD_FILE", "RM_CONTROL_SNAPSHOT"):
        os.environ.pop(k, None)
    argv = ["launch", "--seat", "BENCH", "--item", "SOME_ITEM_TO_FIX", "--brief", brief, "--model", "sonnet",
            "--budget-usd", "1"]

    def main_out(args):
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = DH.main(args)
        except SystemExit as e:
            rc = e.code
        return rc, buf.getvalue()
    try:
        C.init(db)
        import control_settings as S
        S.seed_fixture_store(db, steps={"mod-pipeline-steering"})
        C.switch("mod:Pyrelands", True, "pipe off Pyrelands", p=db)
        rc, out = main_out(argv)
        check(rc == 0 and len(seen) == 1 and "NOTE: the brief names files of Pyrelands" in out,
              "the launch with no order goes on and says the off (rc %r: %s)" % (rc, out[-400:]))
        rc, out = main_out(argv + ["--ordered-fix", "the owner ordered it"])
        order = seen[-1]["extra"].get("ordered_fix") if len(seen) == 2 else None
        check(rc == 0 and order and order.get("mods") == ["Pyrelands"] and "WARNING" not in out,
              "with --ordered-fix the order carries the brief's mods (rc %r: %r; %s)" % (rc, order, out[-300:]))
        unit = "rm-detached-bench-brief-off-probe-1"
        sp = DH.control_spec(dict(seen[-1]["extra"], env={}), unit, "SOME_ITEM_TO_FIX", "sonnet", "BENCH")
        check(not sp.get("mod") and not sp.get("mods"), "the spec names no mod, as a direct line's (%r)" % sp)
        a = C.admit(sp, p=db)
        check(a["ok"], "control admits it (%r)" % a)
        c = C.read(db)
        try:
            g = C.gate_order(c, ["Pyrelands"], env={"RM_ROLE_UNIT": unit})
            check(g and g["why"] == "the owner ordered it", "a gate inside that run passes the brief's off mod (%r)" % g)
            check(C.gate_order(c, ["Graffiti"], env={"RM_ROLE_UNIT": unit}) is None,
                  "planted: a mod the brief does not name stays uncovered")
        finally:
            c.close()
    finally:
        DH.launch, DH.PARK_READER = real, real_reader
        os.environ.clear()
        os.environ.update(env_before)


def t_a_conductor_launch_carries_its_own_order_for_its_gates():
    """RIMMANDRAKE_A_WORKER_THE_CONDUCTOR_WINDOW_LAUNCHES_ON_A_PIPE: two runs the Conductor window launched on 2026-12-15
    fixed code of Pyrelands and LeaningScrub (`pipe off`) and ended FRESH READ: NOT RUN, because the launch carried no
    --ordered-fix; the Conductor ordered each read by hand. A hand launch from the Conductor window with no flag now
    carries a launch order (the line's job or the item's title as WHY, the brief's mods), and the run's own fresh read
    of that mod's files passes the off. A launch from another seat, a program's launch, a stop with his words and his
    hold stay refused; admission is unchanged. Red on the parent: the record carries no launch_order and the read is
    refused "OFF by pipe"."""
    import contextlib
    import io
    import control as C
    import fresh_read_beside as FRB
    seen = []

    def stand_in(seat, item, brief, mdl, max_s, budget, **kw):
        seen.append({"item": item, "extra": dict(kw.get("extra") or {})})
        return 0, "launched (stand-in)"
    real, real_reader, env_before = DH.launch, DH.PARK_READER, dict(os.environ)
    DH.launch, DH.PARK_READER = stand_in, (lambda: {})
    db = os.path.join(TMP, "launch_order_control.db")
    holds = os.path.join(TMP, "launch_order_holds.json")
    with open(holds, "w") as fh:
        fh.write('{"holds": []}')
    if os.path.exists(db):
        os.remove(db)
    os.environ.update(RM_CONTROL_DB=db, RM_CONTROL_UNSEEDED="1", AGENT_SEAT="BENCH", RIMFLOW_SEAT="BENCH",
                      RM_CONTROL_MODS="Pyrelands,Graffiti", RM_OWNER_HOLD_FILE=holds)
    for k in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_CONTROL_SNAPSHOT", "RM_CONTROL_ITEM"):
        os.environ.pop(k, None)
    brief = "Fix src/RimMandrake/Pyrelands/Source/Heat.cs now."
    path = ["src/RimMandrake/Pyrelands/Source/Heat.cs"]
    argv = ["launch", "--seat", "BENCH", "--item", "SOME_ITEM_TO_FIX", "--brief", brief, "--model", "sonnet",
            "--budget-usd", "1"]

    def main_out(args):
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = DH.main(args)
        except SystemExit as e:
            rc = e.code
        return rc, buf.getvalue()

    def read_in(unit, extra_env=None):
        """-> "PASSED <why>" or "REFUSED <text>": the fresh reader's stop check inside run `unit`."""
        keep = dict(os.environ)
        os.environ.update(RM_ROLE_UNIT=unit, RIMFLOW_SEAT="", AGENT_SEAT="", **(extra_env or {}))
        try:
            got = FRB.check_stops(path)
            return "PASSED %s" % ((got or {}).get("order") or {}).get("why")
        except FRB.CouldNotLook as e:
            return "REFUSED %s" % e
        finally:
            os.environ.clear()
            os.environ.update(keep)
    try:
        C.init(db)
        import control_settings as S
        S.seed_fixture_store(db, steps={"mod-pipeline-steering"})
        C.switch("mod:Pyrelands", True, "pipe off Pyrelands", p=db)
        rc, out = main_out(argv)
        lo = seen[-1]["extra"].get("launch_order") if seen else None
        check(rc == 0 and lo and lo.get("by") == "conductor" and "SOME_ITEM_TO_FIX" in lo.get("why", "")
              and lo.get("mods") == ["Pyrelands"] and not seen[-1]["extra"].get("ordered_fix"),
              "a Conductor hand launch with no flag carries a launch order with the item as WHY and the brief's mods "
              "(rc %r: %r; %s)" % (rc, lo, out[-300:]))
        unit = "rm-detached-bench-launch-order-probe-1"
        sp = DH.control_spec(dict(seen[-1]["extra"] if seen else {}, env={}), unit, "SOME_ITEM_TO_FIX", "sonnet",
                             "BENCH")
        check(sp.get("launch_order") and not sp.get("ordered_fix"), "the spec carries it as launch_order (%r)" % sp)
        a = C.admit(sp, p=db)
        acts = [dict(x) for x in C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)]
        check(a["ok"] and not acts, "admission is unchanged: no order act at launch (%r; %r)" % (a, acts))
        got = read_in(unit)
        check(got.startswith("PASSED") and "Conductor launch" in got, "the run's own fresh read of the pipe-off "
              "mod's fix passes by the launch order (%s)" % got)
        acts = [dict(x) for x in C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)]
        check(len(acts) == 1 and '"launch_order": true' in acts[0]["after"], "the pass is one ordered_fix act marked "
              "launch_order (%r)" % acts)
        # a direct line: the one-line job is the WHY (launch_order alone: a direct launch opens a line in the ledger)
        lo = DH.launch_order(types_ns(seat="BENCH", by_program=None, ordered_fix=None, item=None,
                                      direct="shorten and check every heat call"), env={})
        check(lo == {"launch_order": {"why": "Conductor launch: shorten and check every heat call", "by": "conductor"}},
              "a direct line's launch order names its job (%r)" % lo)
        lo = DH.launch_order(types_ns(seat="BENCH", by_program=None, ordered_fix=None, item="SOME_ITEM", direct=None),
                             reader=lambda: {"SOME_ITEM": types_ns(title="fix the heat sum")}, env={})
        check(lo["launch_order"]["why"] == "Conductor launch: fix the heat sum (SOME_ITEM)",
              "an item's launch order names its title (%r)" % lo)
        check(DH.launch_order(types_ns(seat="BENCH", by_program=None, ordered_fix="the owner said", item="X",
                                       direct=None), env={}) == {}, "an explicit --ordered-fix wins: no launch order")
        # planted: a launch from another seat carries no order, and its run's read is refused
        n = len(seen)
        rc, out = main_out(["launch", "--seat", "LANE", "--item", "SOME_ITEM_TO_FIX", "--brief", brief, "--model",
                            "sonnet", "--budget-usd", "1"])
        other = seen[-1]["extra"] if len(seen) > n else {}
        check(not other.get("launch_order"), "a launch from another seat carries no launch order (rc %r: %r)"
              % (rc, other))
        sp_o = DH.control_spec(dict(other, env={}), "rm-detached-bench-other-probe-1", "SOME_ITEM_TO_FIX", "sonnet",
                               "LANE")
        C.admit(sp_o, p=db)
        got = read_in("rm-detached-bench-other-probe-1")
        check(got.startswith("REFUSED") and "OFF by pipe" in got, "planted: that run's read is refused (%s)" % got)
        check(DH.launch_order(types_ns(seat="BENCH", by_program="list_dispatch", ordered_fix=None,
                                       direct=None, item="X"), env={}) == {},
              "planted: a program's launch carries no launch order")
        check(DH.launch_order(types_ns(seat="BENCH", by_program=None, ordered_fix=None, direct=None, item="X"),
                              env={"RM_ROLE_UNIT": "rm-detached-bench-x-1"}) == {},
              "planted: a launched run's launch carries no launch order")
        # admission is unchanged: an item on the off mod with only a launch order is refused as before
        sp_i = DH.control_spec(dict(seen[0]["extra"], env={"RM_CONTROL_MOD": "Pyrelands"}),
                               "rm-detached-bench-item-probe-1", "SOME_ITEM_TO_FIX", "sonnet", "BENCH")
        t = C.admit(sp_i, p=db)
        check(not t["ok"] and "mod:Pyrelands" in (t["why"] or "") and "--ordered-fix" in (t["why"] or ""),
              "planted: an item launch on the off mod is still refused at admission, with its path (%r)" % t)
        # planted: a stop with his words is never passed by a launch order
        C.switch("mod:Pyrelands", True, "his stop", owner_said="stop Pyrelands", p=db)
        got = read_in(unit)
        check(got.startswith("REFUSED") and "his stop" in got, "a pipe off with his words refuses the launch "
              "order's read (%s)" % got)
        C.switch("mod:Pyrelands", True, "pipe off Pyrelands", p=db)
        check(read_in(unit).startswith("PASSED"), "the Conductor's own off again passes")
        C.switch("mod:Pyrelands", True, "his hold", layer="owner", said="hold Pyrelands", p=db)
        got = read_in(unit)
        check(got.startswith("REFUSED") and "HELD BY OWNER" in got, "planted: his hold refuses the read (%s)" % got)
    finally:
        DH.launch, DH.PARK_READER = real, real_reader
        os.environ.clear()
        os.environ.update(env_before)


def t_a_launch_on_another_host_carries_the_order_of_its_caller():
    """RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E: the router places many Conductor launches on
    SteveDesktop, where the host's own launcher decides the launch order (launch_order) from what the ssh command
    carries. That command named `--seat BENCH` and no caller, so the host read every launch as the Conductor window's,
    a launched run's included. The remote command now carries the caller's RM_ROLE_UNIT: the host's launcher decides
    the order as this machine would. Here: _launch_on_host's real remote command, run through the host's launcher (this
    file's code, a stand-in for the run's start), then the run's fresh read on the host. Red on the parent: the
    launched run's remote launch carries a launch order and its run's fresh read passes the off."""
    import contextlib
    import io
    import shlex
    import control as C
    import fresh_read_beside as FRB
    import run_host as RH
    seen, sent = [], []

    def stand_in(seat, item, brief, mdl, max_s, budget, **kw):
        seen.append({"item": item, "extra": dict(kw.get("extra") or {})})
        return 0, "launched (stand-in)"

    def ssh(argv, **kw):        # the host refuses (rc 2): nothing is recorded here; the command is what is read
        sent.append(argv)
        return types_ns(returncode=2, stdout="REFUSED: stand-in host", stderr="")
    facts = {"reachable": True, "claude": True, "account": "acct", "picked_account": "acct", "push": True,
             "launcher": True, "clone": "~/rm/runs/clones/SOME_ITEM_TO_FIX.det", "free_gb": 50}
    real, real_reader, env_before = DH.launch, DH.PARK_READER, dict(os.environ)
    DH.launch, DH.PARK_READER = stand_in, (lambda: {})
    db = os.path.join(TMP, "remote_order_control.db")
    holds = os.path.join(TMP, "remote_order_holds.json")
    with open(holds, "w") as fh:
        fh.write('{"holds": []}')
    if os.path.exists(db):
        os.remove(db)
    os.environ.update(RM_CONTROL_DB=db, RM_CONTROL_UNSEEDED="1", AGENT_SEAT="BENCH", RIMFLOW_SEAT="BENCH",
                      RM_CONTROL_MODS="Pyrelands,Graffiti", RM_OWNER_HOLD_FILE=holds,
                      RM_DISPATCHER_STATE=tempfile.mkdtemp(prefix="remote_order_", dir=TMP))
    for k in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_CONTROL_SNAPSHOT", "RM_CONTROL_ITEM"):
        os.environ.pop(k, None)
    brief = "Fix src/RimMandrake/Pyrelands/Source/Heat.cs now."
    brief_file = os.path.join(TMP, "remote_order_brief.md")
    with open(brief_file, "w") as fh:
        fh.write(brief)
    path = ["src/RimMandrake/Pyrelands/Source/Heat.cs"]
    args = types_ns(host="SteveDesktop", item="SOME_ITEM_TO_FIX", model="sonnet", budget_usd=1.0, seat="BENCH",
                    next_act_owner=None, effort=None, by_program=None, despite_load=None, despite_park=None,
                    despite_off=None, ordered_fix=None, why_chosen=None)

    def host_launch(caller_env):
        """-> the run record's extra fields the host's launcher writes for a remote launch from `caller_env`."""
        keep = dict(os.environ)
        os.environ.update(caller_env)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                DH._launch_on_host(args, brief, {"RM_ROUTER_DECIDED": "1"}, ssh, lambda *a: dict(facts))
        finally:
            os.environ.clear()
            os.environ.update(keep)
        last = sent[-1][-1].rsplit(" && ", 1)[-1]     # the host's launcher command, after `./sync`
        words = shlex.split(last)
        host_env = {}
        while words and re.match(r"^[A-Z_][A-Z0-9_]*=", words[0]):
            k, _, v = words.pop(0).partition("=")
            host_env[k] = v
        words = words[2:]       # python3 <launcher>
        words[words.index("--brief-file") + 1] = brief_file
        keep = dict(os.environ)
        for k in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT"):  # an ssh login carries none of this machine's environment
            os.environ.pop(k, None)
        os.environ.update(host_env)
        n = len(seen)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc = DH.main(words)
        except SystemExit as e:
            rc = e.code
        finally:
            os.environ.clear()
            os.environ.update(keep)
        return rc, (seen[-1]["extra"] if len(seen) > n else None)

    def read_in(unit):
        keep = dict(os.environ)
        os.environ.update(RM_ROLE_UNIT=unit, RIMFLOW_SEAT="", AGENT_SEAT="")
        try:
            got = FRB.check_stops(path)
            return "PASSED %s" % ((got or {}).get("order") or {}).get("why")
        except FRB.CouldNotLook as e:
            return "REFUSED %s" % e
        finally:
            os.environ.clear()
            os.environ.update(keep)
    try:
        C.init(db)
        import control_settings as S
        S.seed_fixture_store(db, steps={"mod-pipeline-steering"})
        C.switch("mod:Pyrelands", True, "pipe off Pyrelands", p=db)
        rc, extra = host_launch({})
        lo = (extra or {}).get("launch_order")
        check(rc == 0 and lo and lo.get("by") == "conductor" and lo.get("mods") == ["Pyrelands"],
              "remote: the Conductor window's launch placed on SteveDesktop carries its launch order there (rc %r: %r)"
              % (rc, extra))
        check(not any("RM_ROLE_UNIT=" in w for w in sent[-1]), "remote: the Conductor's command names no launched run")
        unit = "rm-detached-bench-remote-order-1"
        C.admit(DH.control_spec(dict(extra or {}, env={}), unit, "SOME_ITEM_TO_FIX", "sonnet", "BENCH"), p=db)
        got = read_in(unit)
        check(got.startswith("PASSED") and "Conductor launch" in got,
              "remote: the run's fresh read on the host passes the pipe off by its launch order (%s)" % got)
        # planted: a launched run's launch placed on the host carries no order there, and its run's read is refused
        rc, extra = host_launch({"RM_ROLE_UNIT": "rm-detached-bench-caller-1"})
        check("RM_ROLE_UNIT=rm-detached-bench-caller-1" in sent[-1][-1],
              "remote: a launched run's command carries its RM_ROLE_UNIT (%s)" % sent[-1][-1][-200:])
        check(extra is not None and not extra.get("launch_order"),
              "remote: a launched run's launch carries no launch order on the host (rc %r: %r)" % (rc, extra))
        unit2 = "rm-detached-bench-remote-order-2"
        C.admit(DH.control_spec(dict(extra or {}, env={}), unit2, "SOME_ITEM_TO_FIX", "sonnet", "BENCH"), p=db)
        got = read_in(unit2)
        check(got.startswith("REFUSED") and "OFF by pipe" in got,
              "remote: that run's fresh read on the host is refused (%s)" % got)
        # planted: a program's launch placed on the host carries none
        args.by_program = "list_dispatch"
        rc, extra = host_launch({})
        check(extra is not None and not extra.get("launch_order"),
              "remote: a program's launch carries no launch order on the host (rc %r: %r)" % (rc, extra))
    finally:
        args.by_program = None
        DH.launch, DH.PARK_READER = real, real_reader
        os.environ.clear()
        os.environ.update(env_before)


def types_ns(**kw):
    import types
    return types.SimpleNamespace(**kw)


def t_an_ordered_fix_covers_the_mod_its_brief_names_and_rides_the_remote_record():
    """RIMMANDRAKE_A_HAND_LAUNCH_WITH_ORDERED_FIX_THAT_RUNS_REMOTE: three Conductor hand launches with --ordered-fix on
    SteveDesktop (1797348177 Ignition cinders, 1797348499 wall lamps, 1797348384 span sway, 2026-12-15) had their
    fresh_reader.py and judge_beside.py calls refused by the mod's pipe off. The host's record held the order, but its
    `mods` was empty: one brief named its mod's folder as `src/RimMandrake/Ignition/` (the trailing slash fell off the
    path, which then named no mod), two named the mod only in prose ("Gimme Some Slack"). The order covered no mod, the
    gates read "no order", and Archmagi's record of the remote run held no trace of the flag. Now: a mod folder with a
    trailing slash names its mod; a switched-off mod named in the brief's prose is covered; an order that still covers
    no switched-off mod is said at launch; the local record of a remote run carries the order; a gate inside a run whose
    order does not cover the mod says what the order covers, never "carries no order". Red on the parent: brief_mods
    of the folder is [], the prose names nothing, the remote record has no ordered_fix, control.order_gap is missing."""
    import argparse
    import contextlib
    import io
    import subprocess
    import types
    import control as C
    check(DH.brief_mods("Find the cinder code and art in `src/RimMandrake/Ignition/`.") == ["Ignition"],
          "a mod folder with a trailing slash names its mod (%r)" % DH.brief_mods("`src/RimMandrake/Ignition/`"))
    check(DH.brief_mods("read `src/RimMandrake/Utils/` and src/RimMandrake/rimflow/") == [],
          "planted: a pipeline folder names no mod")
    off = {"GimmeSomeSlack": {"mod": "GimmeSomeSlack", "control": True, "act": "ct_001031", "at_pacific": "now",
                              "said": "off"},
           "Ignition": {"mod": "Ignition", "control": True, "act": "ct_001030", "at_pacific": "now", "said": "off"}}
    ordered = types.SimpleNamespace(seat="CONDUCTOR", by_program=None, ordered_fix="his walk fault of 7:25 AM PST")
    note, mods = DH.brief_off_note(ordered, "Gimme Some Slack walk fault he saw on ArchBig: on ONE wall lamp only",
                                   env={}, holds=lambda: off)
    check(mods == ["GimmeSomeSlack"] and note is None, "a switched-off mod named in prose is covered (%r, %r)"
          % (note, mods))
    check(DH.brief_off_note(ordered, "the IGNITION cinders stutter", env={}, holds=lambda: off)[1] == ["Ignition"],
          "the name is read whatever its case")
    check(DH.brief_off_note(ordered, "Pyrelands heat and the ignitions", env={}, holds=lambda: off)[1] != ["Ignition"],
          "planted: a longer word is not the mod's name")
    note2, mods2 = DH.brief_off_note(ordered, "fix the span sway", env={}, holds=lambda: off)
    check(mods2 == [] and note2 and "covers no" in note2 and "GimmeSomeSlack" in note2,
          "an order that covers no switched-off mod is said at launch, with the offs (%r)" % note2)
    plain = types.SimpleNamespace(seat="CONDUCTOR", by_program=None, ordered_fix=None)
    check(DH.brief_off_note(plain, "fix the span sway", env={}, holds=lambda: off) == (None, []),
          "planted: no order and no named mod says nothing")
    # the local record of a remote launch carries the order
    args = argparse.Namespace(host="SteveDesktop", item="RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULT", model="opus",
                              seat="CONDUCTOR", budget_usd=40, next_act_owner=None, effort="high",
                              ordered_fix="his walk fault of 7:25 AM PST", why_chosen=None, direct=None)
    order = {"why": "his walk fault of 7:25 AM PST", "by": "conductor", "mods": ["GimmeSomeSlack"]}
    facts = {"reachable": True, "claude": "2", "account": "a", "picked_account": "a", "push": True, "launcher": True,
             "clone": "~/rm/runs/clones/X.det", "free_gb": 9}
    sent = []

    def host(argv, **kw):
        sent.append(argv[-1])
        return subprocess.CompletedProcess(argv, 0, "DETACHED rm-detached-bench-gss-remote-probe-1\n", "")
    state = tempfile.mkdtemp(prefix="ordered_remote_", dir=TMP)
    with patch.dict(os.environ, {"RM_DISPATCHER_STATE": state}), \
            patch.object(DH, "_journal_detached_start", lambda *a, **k: None):
        with contextlib.redirect_stdout(io.StringIO()):
            rc = DH._launch_on_host(args, "Gimme Some Slack walk fault", {"RM_ATTEMPT_ID": "ordprobe"}, host,
                                    lambda *a: facts, extra={"ordered_fix": order})
        rec = DH.read_record("rm-detached-bench-gss-remote-probe-1") or {}
    check(rc == 0 and rec.get("ordered_fix") == order and any("--ordered-fix" in s for s in sent),
          "the local record of a remote launch carries the order, and the host's launcher gets the flag (rc %r: %r)"
          % (rc, rec.get("ordered_fix")))
    # a gate inside a run whose order does not cover the mod says what the order covers
    db = os.path.join(TMP, "order_gap_control.db")
    env_before = dict(os.environ)
    os.environ.update(RM_CONTROL_DB=db, RM_CONTROL_UNSEEDED="1", AGENT_SEAT="BENCH", RIMFLOW_SEAT="BENCH")
    os.environ.pop("RM_ROLE_UNIT", None)
    try:
        C.init(db)
        import control_settings as S
        S.seed_fixture_store(db, steps={"mod-pipeline-steering"})
        C.switch("mod:GimmeSomeSlack", True, "pipe off GimmeSomeSlack", p=db)
        unit = "rm-detached-bench-order-gap-probe-1"
        rec2 = {"env": {}, "ordered_fix": {"why": "his walk fault", "by": "conductor"}}
        a = C.admit(DH.control_spec(rec2, unit, "SOME_ITEM_TO_FIX", "opus", "BENCH"), p=db)
        check(a["ok"], "control admits the ordered run (%r)" % a)
        c = C.read(db)
        try:
            run_env = {"RM_ROLE_UNIT": unit}
            check(C.gate_order(c, ["GimmeSomeSlack"], env=run_env) is None, "an order of no mod does not pass the off")
            gap = C.order_gap(c, ["GimmeSomeSlack"], env=run_env)
            check("his walk fault" in gap and "GimmeSomeSlack" in gap and "covers no mod" in gap
                  and "fresh_reader.py read --ordered" in gap,
                  "the gate says the run's order and what it does not cover (%r)" % gap)
            check(C.order_gap(c, ["GimmeSomeSlack"], env={"RM_ROLE_UNIT": "rm-detached-bench-no-such-1"}) == "",
                  "planted: a run with no admitted order gets no such line")
        finally:
            c.close()
    finally:
        os.environ.clear()
        os.environ.update(env_before)


def t_a_return_unit_is_not_ended_by_the_clock_while_it_works():
    """2026-12-07: 3 of 1251 return units in the journal (2026-11-26, 12-03, 12-06) were ended by RuntimeMaxSec=3600 while they
    worked (51 min to 2 h 50 min of CPU); the longest uncut was 1174 s. The bound is DH.RETURN_MAX_S (10 times the 3,602 s
    that the cut ones reached, at least), on both ways a return unit is started (return_argv, control's reap), and a launch
    waits for a live return as long as the return may run."""
    argv = DH.return_argv({"state": "/tmp/x", "seat": "BENCH", "unit": "rm-detached-bench-x-1", "out": "/tmp/x.out"})
    got = [a for a in argv if a.startswith("RuntimeMaxSec=")]
    check(got == ["RuntimeMaxSec=%d" % DH.RETURN_MAX_S], "return-unit-bound: return_argv carries RETURN_MAX_S (%s)" % got)
    check(DH.RETURN_MAX_S >= 10 * 3602, "return-unit-bound: at least 10 times the longest return seen (%d s)" % DH.RETURN_MAX_S)
    check(DH.RETURN_WAIT_S >= DH.RETURN_MAX_S, "return-unit-bound: a launch waits for a live return as long as it may run")
    ctl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "control.py"), encoding="utf-8").read()
    check("RuntimeMaxSec=3600" not in ctl and "RuntimeMaxSec=%d\" % DH.RETURN_MAX_S" in ctl,
          "return-unit-bound: control's reap unit takes the same bound")


def main():
    t_holder_checkpoint_reads_its_earlier_dispatch_grant()
    if sys.argv[1:] == ["--cards-only"]:
        t_live_builder_reloads_under_one_unit()
        return bool(FAILS)
    if sys.argv[1:] == ["--despite-load-only"]:
        t_a_despite_load_launch_notes_the_item_in_the_ledger()
        print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
        return 1 if FAILS else 0
    if sys.argv[1:] == ["--despite-off-only"]:
        t_a_conductor_hand_launch_passes_all_off_and_a_helper_is_refused()
        print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
        return 1 if FAILS else 0
    if sys.argv[1:] == ["--ordered-fix-only"]:
        t_an_ordered_fix_launch_passes_its_mod_off()
        print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
        return 1 if FAILS else 0
    if sys.argv[1:] == ["--brief-off-only"]:
        t_a_brief_naming_an_off_mod_is_said_at_launch()
        print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
        return 1 if FAILS else 0
    if sys.argv[1:] == ["--launch-order-only"]:
        t_a_conductor_launch_carries_its_own_order_for_its_gates()
        t_a_launch_on_another_host_carries_the_order_of_its_caller()
        print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
        return 1 if FAILS else 0
    if sys.argv[1:] == ["--ordered-remote-only"]:
        t_an_ordered_fix_covers_the_mod_its_brief_names_and_rides_the_remote_record()
        print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
        return 1 if FAILS else 0
    if sys.argv[1:] == ["--host-flags-only"]:
        t_remote_host_launch_refuses_local_only_or_invalid_flags()
        print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
        return 1 if FAILS else 0
    t_live_builder_reloads_under_one_unit()
    t_a_conductor_hand_launch_passes_all_off_and_a_helper_is_refused()
    t_an_ordered_fix_launch_passes_its_mod_off()
    t_a_brief_naming_an_off_mod_is_said_at_launch()
    t_a_conductor_launch_carries_its_own_order_for_its_gates()
    t_an_ordered_fix_covers_the_mod_its_brief_names_and_rides_the_remote_record()
    t_a_launch_on_another_host_carries_the_order_of_its_caller()
    test_clone_shape()
    test_refuse()
    t_a_launch_on_a_missing_clone_takes_a_pool_clone_instead()
    test_launch_and_finish()
    test_a_finish_wakes_before_its_log_line()
    test_killed_and_failed_launch()
    test_same_second()
    test_guard()
    test_return()
    test_return_real_git()
    test_origin()
    t_origin_check_reads_the_legacy_ledger_file_too()
    test_midreturn()
    test_result_kept_whole()
    test_scope_quiet_when_gone()
    test_launch_timeout()
    t_a_launch_that_raises_records_its_cause_and_holds_no_clone()
    t_permission_error_writing_the_brief_releases_the_clone()
    test_long_brief()
    t_a_brief_never_rides_in_a_wrappers_argv()
    t_a_run_carries_its_machines_settings()
    t_a_run_carries_its_machines_game_paths()
    test_owed_close()
    t_a_run_that_gives_its_item_to_a_mod_leaves_it_parked_on_the_mod()
    test_hook_points_here()
    test_windows_path()
    test_launch_checks()
    test_resumed_part()
    t_a_brief_naming_no_skill_gets_one_warning()
    t_a_brief_naming_a_skill_gets_no_warning()
    t_the_warning_refuses_nothing()
    t_an_unpublished_item_refusal_prints_the_publish_command()
    t_an_unpublished_item_refusal_publishes_nothing()
    t_an_item_filed_nowhere_here_names_where_to_publish()
    t_a_launch_without_a_cap_is_refused()
    t_an_explicit_cap_is_carried_unchanged()
    t_a_resume_carries_the_earlier_cap()
    t_a_resume_with_a_cap_takes_the_stated_cap()
    t_a_resume_whose_earlier_cap_cannot_be_read_is_refused()
    t_remote_host_launch_refuses_local_only_or_invalid_flags()
    t_launch_host_guardian_is_that_machine()
    t_an_offline_run_at_the_in_game_stage_names_no_game()
    t_a_kept_clone_is_returned_by_the_launch()
    t_a_return_that_keeps_again_is_refused_with_its_reason()
    t_a_live_or_dead_holder_is_never_returned_by_the_launch()
    t_a_kept_return_records_why()
    t_a_launch_failed_record_whose_unit_came_up_holds_its_clone()
    t_a_returned_clone_takes_its_lock_file_with_it()
    t_a_return_step_says_failed_only_for_a_failure()
    t_a_launch_never_holds_an_unlinked_lock_file()
    t_a_return_unit_is_not_ended_by_the_clock_while_it_works()
    t_a_despite_load_launch_notes_the_item_in_the_ledger()
    print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
