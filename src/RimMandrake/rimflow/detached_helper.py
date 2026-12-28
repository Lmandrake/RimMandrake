#!/usr/bin/env python3
"""detached_helper.py — long helper work that runs OUTSIDE the window (CONDUCTOR_RESTART_REDESIGN_NEVER_FREEZE_HIM).

An in-process helper (the Agent tool) dies with its window, so a window past its context limit cannot restart while
one runs. A detached run lives in its own transient systemd unit and survives the window's restart:

  python3 src/RimMandrake/rimflow/detached_helper.py launch --seat BENCH --item ITEM_ID --brief-file F \
      --budget-usd USD|0 [--model fable|opus|sonnet] [--max-s none|SECONDS] [--resume SESSION] [--continue-on-cap N]
      [--agent NAME]
  python3 src/RimMandrake/rimflow/detached_helper.py launch --seat BENCH --direct "<one line>" --brief-file F \
      --budget-usd USD --model M        (a known job: opens its direct line and starts its one worker; from the
                                         Conductor window the line is `mine`, from anywhere else it opens `open` and
                                         the lane starts it once.
                                         Page: design/specs/2026-12-05-direct-launch/boundary.md)
  ... launch ... --said KEY            (his words of entry KEY go whole at the top of the brief, and the entry is bound to
                                         the run's unit and item once it starts: rimflow/said.py,
                                         design/specs/2026-12-14-his-words-stay-open/boundary.md)
  python3 src/RimMandrake/rimflow/detached_helper.py status [--all]
  python3 src/RimMandrake/rimflow/detached_helper.py finish --unit U     (the unit's ExecStopPost; never by hand)
  python3 src/RimMandrake/rimflow/detached_helper.py return --unit U [--no-publish-ledger]   (the unit's last ExecStopPost)
  python3 src/RimMandrake/rimflow/detached_helper.py backfill-cost [--apply]   (dollars of runs finished before cost_usd)

launch: the item must be on the ledger, and FILED ON origin/main: the helper's clone is made from origin/main, so an item whose
file event sits in an unpublished shard (OWNER.jsonl from --owner-said, say) is one the helper's `rimflow note` refuses for
the whole run (lesson 20261107T214121Z-BENCH-detached-helper-item-not-origin). One fetch, then a search of every shard under
infrastructure/state/ledger/events/ and of the legacy infrastructure/state/ledger/events.jsonl at origin/main; no hit refuses (exit 2) with the exact `./publish` command that passes
(it publishes nothing itself; boundary design/specs/2026-11-19-launch-unpublished-item/boundary.md).
It takes a pool clone <pool>/clones/<ITEM>.det through scratch_clone.py
(reused, synced, when it exists), then starts role_launch's path: systemd-run --user + claude_bounded.sh -p, the
model passed, NO wall-time limit by default (owner, 2026-11-08: "No time limits please"; --max-s none or 0). An explicit
--max-s SECONDS still bounds it twice (the unit's RuntimeMaxSec and claude_bounded's scope). Spend is bounded by
spend_watchdog.py, from outside the agent, at the cap the launch states (required, no default; 0 = none; a --resume
without one carries the newest run record of that session's cap, and refuses when none is readable), never with
claude --max-budget-usd, which tells the agent its spend every turn:
owner 2026-11-16, RIMMANDRAKE_HIDE_SPEND_FROM_BUILDERS_CAP_NAGGED_EVERY_TURN); the brief states no spend or cap. The brief gets a footer: work in the clone, land with ./publish, put state, evidence and one
imperative NEXT on the item as a rimflow note with --publish (the write lands its own shards, ledger_landing.py), and a
PROGRESS: note after each experiment.
--resume SESSION follows the one resume rule (left_open_continue.whole_or_fresh): a session whose context is at or over
RESUME_WHOLE_MAX_TOKENS, when its item holds a progress record, launches FRESH from the brief, that record and the
previous brief; otherwise it resumes. --agent NAME starts claude as that agent (its .claude/agents file is the system
prompt); boundary design/specs/2026-11-21-live-sitting-context-burn/boundary.md.
finish: runs when the unit stops for any reason (done, failed, killed at its bound). It first KILLs and stops the run's
claude_bounded scope (claude-seat-<seat>-<unit>.scope): claude lives there, outside the unit, so a stopped unit alone left
it running and billing (DETACHED_STOP_FIX_ORPHAN_KEEPS_BILLING, 2026-11-03: killed at 15:06:59, ran to ~15:13). It writes the outcome as a note
on the item, publishes the seat's shard from the clone, and appends one line to the Conductor log. Once per run. A run
that ends success with its item still open and no `LEFT OPEN:` note since it began gets one plain OWED line in that note,
that log line and its record (`owed_close`, which MATURATION_NOW's Needs Conductor lists while the item stays open); it
closes nothing (RIMMANDRAKE_FLAG_DETACHED_SUCCESS_LEAVING_ITEM_OPEN, 2026-11-15: a run fixed 17 gaps, exited 0, and its
item stayed `proposed` until a hand closed it).
A run that ends success with work left (its item open with a `LEFT OPEN:` note since it began, or lane tickets of its
brief still open), or one the spend watchdog stopped whose launch carried --continue-on-cap N, gets ONE continuation:
finish plans it and starts left_open_continue.py's own unit, which launches it once the clone is back (at most 3 a day
per item, then an alarm; never for a killed, voided or held run; RIMMANDRAKE_CONTINUE_LEFT_OPEN_RUNS_WITHOUT_A_HAND_RELAUNCH).
return: the run's last step gives the pool clone <ITEM>.det BACK (RIMMASTER_RELEASE_POOL_FROZEN_ITEMS_HOLD_CLONES, 2026-11-07:
three finished .det clones, a stopped pipeline's ten and SHOWINGS held 16 of 16 pool places and 67 of 70 GB while little ran).
It lands the clone's conversation records, publishes the seat shard if the run left it dirty, levels the clone with
./sync, then hands what is still unlanded to Effects.remove_clone, which bundles every commit, stash and dirty file to
the store before the clone goes (or parks it as a warm spare). A bundle that cannot be made KEEPS the clone, and the step
says so; a clone the caller gave with --clone, one a process sits in and one another live run uses are never touched.
A launch never takes a <ITEM>.det another run still holds (RIMMANDRAKE_HOLD_DET_CLONE_UNTIL_RETURNED, 2026-11-13/14: a
relaunch read "ended", started inside the clone the return step deleted seconds later, and two runs spent ~0.67 USD each on
nothing): it WAITS (RETURN_WAIT_S) while the run before is still in its stop steps or its -return unit is going, then
refuses with the command that passes; a live run's clone, a dead run's (record running, unit gone) and one its return
kept are refused at once. A run whose unit is gone reads "dead", never "running" (live_status). The unit's working
directory is "-"-prefixed, so its ExecStopPost steps still run (in /) once the clone is gone; they used to fail
200/CHDIR, finish never ran, and the stale "running" record kept later runs' clones.
Records: <RM_DISPATCHER_STATE>/detached/<unit>.json. Use it for anything expected to run over ~20 min; the Agent
tool stays for short work (roles/conductor_restart.md "Checkpoint, so a drain never freezes him").
"""
import effort as EF  # the one effort table (RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM)
from pinned_py import PINNED_PY  # noqa: E402  (the one interpreter name)
import job_title as JT  # noqa: E402  the one title door (RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES)
import argparse
import contextlib
import copy
import fcntl
import glob
import json
import maturation_read_cache
import tick_scope
from enomem_read import retry_read
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import game_names  # noqa: E402
import own_cgroup  # noqa: E402  a clone checkout outside the calling unit's memory limit
import run_tmp  # noqa: E402  (its own TMPDIR: TMP_SCRATCH_ENFORCE_MUTANTS_CLEAN_UP)
import principal  # noqa: E402  a gate of form never refuses the owner or the Conductor window (principal.form)
import form_fault as FF  # noqa: E402  the brief line: a refusal that names its repair is an instruction
try:                                    # whole text, never a silent cut (RIMMANDRAKE_STORE_TEXT_WHOLE_NO_CUTS)
    from . import fulltext
except ImportError:
    import fulltext  # noqa: E402

DEFAULT_MAX_S = None    # unbounded: no RuntimeMaxSec on the unit, no CLAUDE_SCOPE_RUNTIME_MAX (owner 2026-11-08)
# budget: danger=a wall bound under one minute ends a run before its first turn; ends no work: a launch that asks for it is
# budget: refused, with the repair
MIN_MAX_S = 60
# budget: danger=a stopped run that never ends holds its clone; longest=584s (the stop steps hold a publish: the longest of
# budget: 636); stays=TimeoutStopSec is also how long a stopped run may ignore SIGTERM, and his stops stay as they are
STOP_S = 600           # TimeoutStopSec: the stop-post steps' bound (finish, wrapup, the return's start)
# budget: danger=a run with a wall bound is ended while it finishes and publishes; never reached in the 14 days to 2026-11-24;
# budget: no record of its run
GRACE_S = 120          # finish + publish time on top of the run's own bound
# The per-run stop guards a runaway unattended burn (owner 2026-11-12: "not burn 90M tokens overnight by itself"), and
# has NO default level: a $15 default named no danger and stopped 4 real runs (3 lessons), so a launch states its cap,
# and --resume carries the earlier run's (boundary design/specs/2026-11-19-launch-spend-cap/boundary.md).
# The model tiers, their repair from a full id and the id each launches as: role_launch.TIERS, tier and launch_model,
# the one alias table (design/specs/2026-11-22-run-spend-and-model-alias/boundary.md).
SEATS = ("BENCH", "STEVE", "RUNNER")   # FOUNDRY retired (owner by card 2026-11-02)
REAL_LOG = "/mnt/d/ClaudeWork/rimmandrake/conductor/log.md"
ORIGIN_REF = "origin/main"
# Linux refuses any one argument over 128 KB (MAX_ARG_STRLEN, E2BIG): Gimme Some Slack's in-game brief (94.5 KB) plus
# its holder packet passed it and every launch failed (2026-11-16). Every brief now goes in by file on stdin (a short
# one in argv was matched by the run's own `pgrep -f`, 2026-11-23); this stays the bound no launch argument may reach.
ARG_BRIEF_MAX = 100_000
DEAD_STATES = ("inactive", "failed", "not-found")   # a unit in one of these runs nothing; "unknown" is not proof of death
KILL_STATUSES = ("HUP", "INT", "KILL", "TERM", "129", "130", "137", "143")   # systemd's EXIT_STATUS of a signal stop
# budget: danger=a launching run with no unit yet reads as dead; ends no work: the record reads as a dead launch
LAUNCH_GRACE_S = 120   # a record "launching" this young may simply not have its unit yet
# budget: danger=a hung return holds its pool clone, and the unit's RuntimeMaxSec was the one bound on it; evidence=3 of 1251
# budget: return units in the user journal (2026-11-26, 12-03, 12-06) were ended by the old RuntimeMaxSec=3600 while they
# budget: worked (51 min to 2 h 50 min of CPU); longest=3602s (those three, cut: the true longest is above it; the longest
# budget: uncut was 1174 s). 12 h is 12 times that; a return that works is never ended by the clock.
RETURN_MAX_S = 12 * 3600
# budget: danger=a return that never ends holds the launch; longest=3602s (see RETURN_MAX_S); a launch that waits for a live
# budget: return waits for it as long as the return may run
RETURN_WAIT_S = RETURN_MAX_S    # how long launch waits for the run before to give the clone back (a 3.6 GB bundle takes minutes)
RETURN_POLL_S = 10
# the longest Bash call of a run (BASH_MAX_TIMEOUT_MS in its unit): one long wait (Utils/waitalive.py, 55 min) in place of
# many of 10 min, under the one-hour prompt cache. Tried in real units: design/specs/2026-11-23-long-waits/experiment.json.
# 0 = not set. A Claude Code that does not know the variable ignores it.
BASH_MAX_MS = 3420000
EVENTS_REL = "infrastructure/state/ledger/events"
LEGACY_EVENTS_REL = "infrastructure/state/ledger/events.jsonl"   # the frozen file an old item is filed in (model.ledger_files)
# RIMMANDRAKE_MOVE_BIOME_FEATURE_JUDGE_RULES_OUT_POINTERS_STAY: CLAUDE.md keeps only a pointer for these rule groups, so
# every detached brief names their homes. Boundary: design/specs/2026-11-19-rule-homes-in-briefs/boundary.md.
RULE_HOMES = """- Some rules live outside CLAUDE.md. Read the home file before the work it names. A biome, roster, sea,
  creature or creature name: `design/RimMandrake/biome_rulings.md`. An in-game LLM call, a pit, Direct Sun or shade, or
  a flyer: its section of `design/RimMandrake/standing_rulings.md`. A judge, a gate or a judge brief:
  `design/RimMandrake/standing_rulings.md` §The judge refuses flaws, not polish and §A refusal carries its path to pass.
"""

FOOTER = """

---
You are a DETACHED helper: you run in your own systemd unit, outside any window, in the clone {clone} (your cwd).
Ledger item: {item}. Seat: {seat}. {bound_text}.
- Work only in that clone. Land code with `./publish` and explicit paths (never git add -A, never --force). The command
  lines named below (claim, note, wait, finish, close, publish) stand filled in at the end of this brief.
- Land pipeline code once in a run, at the end of the work: each landing of pipeline code starts a pass of the tip check,
  which runs the tests that the code touches. Text and notes (`--publish`) land at any time. While the door defers tests
  (`./publish` prints it), no publish waits for a tree-check slot, on any machine.
- A commit to HanSolo: commit your named paths in `~/hansolo`, then run `systemctl --user start hansolo-sync.service`,
  which merges and pushes. Never clone HanSolo (23 GB) and never push it by hand.
- Pass `--publish` on every rimflow write (claim, note, wait, close, file): the write lands exactly the files it wrote,
  OWNER.jsonl included when the event is the owner's, and prints `PUBLISHED <sha>`. Exit 4 means written but not
  landed: the line names the cause and the command that passes.
- First, claim your item (the claim line).
- At the end, land and close with the finish line: it publishes your named paths (or finds them landed), runs the
  outcome check and closes only when the check holds; an operational item adds `--live`. Or close with the sha ./publish
  printed (the close line). Or, when
  anything is left, write a note whose text starts `LEFT OPEN:` and says exactly what. A run that ends success with its item open and no such note is
  flagged to the Conductor.
- {fixer}
- {machinery_review}
- An acceptance check can pass on less than the spec. Before you close, read each spec line again, and build each part
  that your work still lacks. A remainder is filed only with the test-2 evidence (`--not-now`), and the close names it with
  `--remainder <its id>`. `close` asks when your words name an unbuilt part.
- A `LEFT OPEN:` note relaunches this brief in a fresh session (left_open_continue.py). When what is left is one of his
  acts, a looser bar, a hold to lift, or a date, put a dated wait that names that act, so it is not relaunched for
  nothing (the wait line). A choice between known fixes is yours: take the one you recommend and log it delegated.
- Before you stop: write your state and evidence paths as a note (the note line). Write a NEXT only for work that
  test-2 evidence stops. A program reads your process for your sign of life: no note is asked by the clock.
- After each experiment or step that changes what you know, write your progress record as a note. The note starts
  `PROGRESS:` and names the theory, the experiment, the reading and the next action (`"PROGRESS: theory: ... |
  experiment: ... | reading: ... | next: ..."`). A stopped run with a large context is carried on by a fresh session that has only this brief and those notes.
- This run ends when your turn ends: a helper or command still running in the background then is killed and its work
  is lost. Run helpers and long commands in the foreground and take their results before your last message; never end
  "waiting" for anything.
- A command that can take over 10 minutes: one Bash call with `timeout` BASH_MAX_MS of
  `python3 src/RimMandrake/Utils/waitalive.py run --name <name> -- <command>`. `waitalive.py run` waits up to 55 minutes,
  and its last line is the verdict: exit 0 FINISHED rc=0, 1 FINISHED rc=N, 3 HUNG, 4 STILL RUNNING, 5 COULD NOT LOOK,
  6 DIED. `waitalive.py` kills nothing. A HUNG is a finding, never noise: its line names the output, each progress
  source and the CPU reading, and what to read next. Read that first, and wait again only when it shows the job moving.
  After 4 or a cut call, `python3 src/RimMandrake/Utils/waitalive.py attach <name>` waits again. A ./publish and a live
  scenario (`scene.py`) need no flag. For any other job whose work is on Windows or another machine, add `--progress
  <the file or folder that it writes>`; exit 5 with the pid still running asks for it. Do not poll with `sleep`.
- Write your final result in the form of `design/specs/2026-12-07-one-decider/result_template.md` as
  `Transient/RESULT.md` and as your final message. Before you end, check it with
  `python3 src/RimMandrake/rimflow/job_result.py check Transient/RESULT.md` and repair any missing or malformed line.
  When your run ends, the launcher runs the same check on that file or on your last message. The launcher writes
  the `RESULT FORM:` line of that check on your run record and on the Conductor's line. A RESULT faulty in form
  resumes your session once, for the form only; a second faulty form goes to the Conductor's line, not resumed.
- Nobody reads your stdout until you end; the note is what the Conductor sees. End with a 5-line summary.
"""
# the fixer statement and its test-2 list: one constant (fixer_rule.py), so this copy cannot drift from the others
import fixer_rule  # noqa: E402
import is_live  # noqa: E402  the one "is this thing live?" test of every reaper (design/specs/2026-12-11-one-live-test)
FOOTER = FOOTER.replace("{machinery_review}", fixer_rule.NEW_MACHINERY_RULE)
FOOTER = FOOTER.replace("{fixer}", fixer_rule.text() + " " + fixer_rule.READER_RULE).replace(
    "BASH_MAX_MS", str(BASH_MAX_MS)) + RULE_HOMES + FF.BRIEF_LINE

# The footer of a direct line's run (owner 2026-12-05, "Known work is done directly; the pipeline is for what must be
# found out", and his addition of 1:45 PM: "just a record keeping system. NO constant ticket updating, kill agent, new
# agent nonsense!!!"). The record is written at open and at close only: no claim, no PROGRESS, no LEFT OPEN relaunch, no
# remainder. Boundary: design/specs/2026-12-05-direct-launch/boundary.md.
DIRECT_FOOTER = """

---
You are a DETACHED helper on a DIRECT LINE: a known job, and you are its one worker from its start to its end. You run
in your own systemd unit in the clone {clone} (your cwd). Line: {item}. Seat: {seat}. {bound_text}.
- Work only in that clone. Land your work with `./publish` and explicit paths (never git add -A, never --force).
  End each commit message with a trailer line `Direct: <what the pipeline did not find>`; ./publish then prints what
  the commit still owes (direct_record.py), and the count of direct fixes per mod reads it.
- The line is already open and yours: claim nothing, write no PROGRESS note and no lease. Nobody kills this run to start
  another; when your context fills, it compacts and this same run goes on.
- When the job is done, close the line in one line with the sha that ./publish printed, or one line of evidence:
  `python3 src/RimMandrake/rimflow/cli.py direct close {item} <sha | "<evidence>"> --seat {seat} --publish`.
  A sha that changes code asks for its one fresh read first; the close prints the read command, and the line closes
  after it.
- When you cannot finish, end with one line that says what is left and why. The Conductor reads it; nothing relaunches
  for the work (only a RESULT faulty in form resumes once, for the form).
- {fixer}
- Write your final result in the form of `design/specs/2026-12-07-one-decider/result_template.md` as
  `Transient/RESULT.md` and as your final message. Before you end, check it with
  `python3 src/RimMandrake/rimflow/job_result.py check Transient/RESULT.md` and repair any missing or malformed line.
  When your run ends, the launcher runs the same check on that file or on your last message. The launcher writes
  the `RESULT FORM:` line of that check on your run record and on the Conductor's line. A RESULT faulty in form
  resumes your session once, for the form only; a second faulty form goes to the Conductor's line, not resumed.
- Run helpers and long commands in the foreground: this run ends when your turn ends. End with a 5-line summary.
"""
DIRECT_FOOTER = DIRECT_FOOTER.replace("{fixer}", fixer_rule.text()) + RULE_HOMES


def dirty_shards(clone, seat, runner=subprocess.run):
    """RIMMANDRAKE_PUBLISH_EVERY_DIRTY_SHARD_OWNER_FILES_WENT_UNSENT: -> every ledger shard under events/ the clone has
    changed, the seat's own first. A --per-ruling/--owner-said/--by-card event lands in OWNER.jsonl, not the seat's
    shard; publishing only the seat's left two file events to ride into an orphan bundle (2026-11-19). [] when git
    cannot answer (then the seat's shard is still published by its caller)."""
    try:
        r = runner(["git", "status", "--porcelain", "--untracked-files=all", "--", EVENTS_REL], cwd=clone,
                   capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except Exception:  # noqa: BLE001
        return []
    if getattr(r, "returncode", 1):
        return []
    paths = {ln[3:].strip() for ln in (r.stdout or "").splitlines() if ln[3:].strip().endswith(".jsonl")}
    own = "%s/%s.jsonl" % (EVENTS_REL, seat)
    return sorted(paths, key=lambda p: (p != own, p))


def state_dir():
    import doorbell
    return doorbell.state_dir()


# Folders runs_dir made in this process. A mkdir of a folder that exists is one round trip to the Windows drive: one
# dry tick of 2026-11-28 made 3,983 of them, one for each record it read (design/specs/2026-11-28-record-reads-make-no-
# folder/boundary.md). So each folder is made once per process; the writers here make it again if it went since.
_RUNS_DIRS = set()


def runs_dir(root=None, *, create=True):
    d = os.path.join(root or state_dir(), "detached")
    if create and d not in _RUNS_DIRS:
        os.makedirs(d, exist_ok=True)
        _RUNS_DIRS.add(d)
    return d


def _remade(path):
    """The folder of path, made again after a write found it gone; forgets it from _RUNS_DIRS first."""
    d = os.path.dirname(path)
    _RUNS_DIRS.discard(d)
    os.makedirs(d, exist_ok=True)
    _RUNS_DIRS.add(d)


def record_path(unit, root=None, *, create=True):
    d = runs_dir(root) if create else runs_dir(root, create=False)
    return os.path.join(d, unit + ".json")


def read_record(unit, root=None, *, create=True):
    try:
        p = record_path(unit, root) if create else record_path(unit, root, create=False)
        return maturation_read_cache.read_json(p)
    except (OSError, ValueError):
        return None


def write_record(rec, root=None):
    p = record_path(rec["unit"], root)
    # a temp name of its own: two writers sharing <record>.tmp could publish a half-written file
    # (RIMMANDRAKE_UNIQUE_TEMP_PER_RECORD_WRITE_SHARED_TMP)
    tmp = "%s.%d.%d.tmp" % (p, os.getpid(), time.monotonic_ns())
    try:
        f = open(tmp, "w", encoding="utf-8")
    except FileNotFoundError:
        _remade(tmp)
        f = open(tmp, "w", encoding="utf-8")
    with f:
        json.dump(rec, f, indent=1)
    os.replace(tmp, p)


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def unit_name(seat, item, now, n=1):
    slug = re.sub(r"[^a-z0-9]+", "-", item.lower()).strip("-")[:40].strip("-")
    return "rm-detached-%s-%s-%d%s" % (seat.lower(), slug, int(now), "" if n == 1 else "-%d" % n)


def reserve_record(rec, root=None, tries=100):
    """Claim a unit name no other run holds: create its record with O_EXCL, bumping a -N suffix on a clash.
    Two launches of one item in the same second used to share a name, so the second one's systemd-run failed and
    its launch_failed record overwrote the RUNNING helper's (DETACHED_LAUNCH_FIX_SAME_SECOND_CLOBBER)."""
    for n in range(1, tries + 1):
        unit = unit_name(rec["seat"], rec["item"], rec["at"], n)
        p = record_path(unit, root)
        try:
            try:
                fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            except FileNotFoundError:
                _remade(p)
                fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            continue
        d = runs_dir(root)
        rec.update(unit=unit, out=os.path.join(d, unit + ".out.json"), err=os.path.join(d, unit + ".err"))
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1)
        return unit
    raise RuntimeError("no free unit name for %s after %d tries" % (rec["item"], tries))


def pool_root():
    return os.environ.get("RM_DETACHED_POOL") or os.path.expanduser("~/rm/runs")


def big_pool_root():
    """-> the large volume's pool root (<RM_BIG_ROOT>/runs, work_disk.big_pool) or None. None while RM_DETACHED_POOL names
    a fixture pool: a test's launch never reaches the machine's large volume. Tests of two roots patch this."""
    if os.environ.get("RM_DETACHED_POOL"):
        return None
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import work_disk
    big = work_disk.big_pool()
    return str(big) if big is not None else None


def pool_roots():
    """Every pool root of the machine, the fast one first (design/specs/2026-12-11-stevedesktop-two-disks/boundary.md)."""
    big = big_pool_root()
    return [pool_root()] + ([big] if big and os.path.realpath(big) != os.path.realpath(pool_root()) else [])


def pool_root_for(full):
    """-> the pool root a new clone of this run goes in: work_disk decides by the job's kind, `mod` for a full clone (a mod
    run) and `helper` for a slim one (a-kind-on-the-big-list-goes-to-the-big-root)."""
    big = big_pool_root()
    if not big:
        return pool_root()
    import work_disk
    on_big = os.path.realpath(str(work_disk.root_for("mod" if full else "helper"))) != os.path.realpath(str(work_disk.FAST_ROOT))
    return big if on_big else pool_root()


def find_clone(name):
    """-> the path of the pool clone `name` (<ITEM>.det) in whichever root holds it, or None (a-clone-is-found-in-either-root)."""
    for r in pool_roots():
        p = os.path.join(r, "clones", name)
        if os.path.isdir(p):
            return p
    return None


def clone_dest(name, full):
    """-> where the pool clone `name` stands: its path when a root holds it already, else its place in the root that
    pool_root_for(full) names."""
    return find_clone(name) or os.path.join(pool_root_for(full), "clones", name)


def pool_root_of(path):
    """-> the pool root whose clones folder holds `path`, or None."""
    d = os.path.dirname(os.path.realpath(path or ""))
    for r in pool_roots():
        if d == os.path.realpath(os.path.join(r, "clones")):
            return r
    return None


def filed_ids(lines):
    """The ids the ledger's own reader (helper_checkpoint.known_items) takes from event lines: a `file` event's `id` and a
    `spawn` event's `name`. A line that merely mentions an id (a note, a spawn's `from`, a longer id) files nothing."""
    ids = set()
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        if ev.get("event") == "file" and ev.get("id"):
            ids.add(ev["id"])
        elif ev.get("event") == "spawn" and ev.get("name"):
            ids.add(ev["name"])
    return ids


def local_shards(item, repo=None):
    """-> the ledger shards in this clone's working tree (repo-relative) that file `item`, sorted. These are the ones to publish."""
    repo = repo or REPO
    d = os.path.join(repo, *EVENTS_REL.split("/"))
    try:
        names = sorted(n for n in os.listdir(d) if n.endswith(".jsonl"))
    except OSError:
        return []
    found = []
    for n in names:
        try:
            with open(os.path.join(d, n), encoding="utf-8", errors="replace") as f:
                if item in filed_ids(ln for ln in f if item in ln):
                    found.append(EVENTS_REL + "/" + n)
        except OSError:
            continue
    return found


def publish_command(item, shards):
    """The one command that puts `item`'s filing on origin/main (boundary design/specs/2026-11-19-launch-unpublished-item:
    seven lessons said "publish the shard first" and agents kept meeting the refusal). origin_check prints it; origin_gate
    runs it for a principal. A write in this clone lands its own shards with `rimflow ... --publish` (ledger_landing.py)."""
    return './publish -m "ledger: %s filed" %s' % (item, " ".join(shards))


def origin_check(item, runner=subprocess.run, repo=None, seat=None):
    """-> None when `item` is filed on origin/main, else the one-line refusal text, holding the exact command that passes.

    One fetch (the ref could be stale), then `git grep` of every shard under EVENTS_REL and of the legacy file LEGACY_EVENTS_REL
    (an old item is filed there) at origin/main for lines holding the
    id, kept only if filed_ids() reads the item from one: a `file` event's id or a `spawn` event's name. An item found is
    allowed even when the fetch failed; one not found says so when it did, since origin/main may then be stale. A git that
    cannot be read at all (not 0 or 1) refuses too: a blind instrument is not a pass."""
    repo = repo or REPO
    stale = ""
    try:
        r = runner(["git", "fetch", "-q", "--no-tags", "origin", "main"], cwd=repo, capture_output=True, text=True,
                   # budget: class=call
                   timeout=120, stdin=subprocess.DEVNULL)
        if r.returncode:
            stale = "fetch exit %d: %s" % (r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()[-80:])
    except (OSError, subprocess.SubprocessError) as e:
        stale = "fetch failed: %s" % str(e)[-80:]
    try:
        r = runner(["git", "grep", "-h", "-F", "-I", "-e", item, ORIGIN_REF, "--", EVENTS_REL, LEGACY_EVENTS_REL], cwd=repo,
                   capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return "refused: cannot read %s to check %s on it (%s)" % (ORIGIN_REF, item, str(e)[-80:])
    if r.returncode not in (0, 1):
        return "refused: cannot read %s to check %s on it (git grep exit %d: %s)" % (
            ORIGIN_REF, item, r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()[-80:])
    if item in filed_ids((r.stdout or "").splitlines()):
        return None
    shards = local_shards(item, repo)
    if shards:
        say = "to pass, run in %s: %s" % (repo, publish_command(item, shards))
    else:       # filed in another clone: its seat's shard (a plain file) and OWNER.jsonl (a provenance flag's)
        say = "no local shard holds it either; to pass, run in the clone that filed it: %s" % publish_command(
            item, ["%s/%s.jsonl" % (EVENTS_REL, s) for s in (seat or "<SEAT>", "OWNER")])
    return "refused: %s is not on %s; %s%s" % (item, ORIGIN_REF, say, " (%s; %s may be stale)" % (stale, ORIGIN_REF) if stale else "")


def origin_gate(item, runner=subprocess.run, repo=None, seat=None, env=None):
    """origin_check, and its repair for a principal (the owner or the Conductor window, principal.form): when shards in
    this clone file the item, the launcher runs the one ./publish itself and checks again, instead of refusing
    (RIMMANDRAKE_NEVER_REFUSE_THE_CONDUCTOR_SEVEN_REFUSALS_ONE_NIGHT). Anyone else gets origin_check's refusal unchanged.
    -> None when the item is on origin/main (now), else the refusal text, which names what the publish said."""
    text = origin_check(item, runner=runner, repo=repo, seat=seat)
    if not text:
        return None
    repo = repo or REPO
    shards = local_shards(item, repo)
    if not shards or not principal.form("%s was not on %s: the launcher publishes %s itself" % (
            item, ORIGIN_REF, " ".join(shards)), env=env):
        return text
    import ledger_landing
    argv = ledger_landing.publish_argv("ledger: %s filed" % item, shards)    # waits for no peer's publish (publish.land_ledger)
    try:
        r = runner(argv, cwd=repo, capture_output=True, text=True, timeout=21600, stdin=subprocess.DEVNULL)  # budget: class=publish
    except (OSError, subprocess.SubprocessError) as e:
        return "%s; the launcher's own publish could not run (%s)" % (text, str(e))
    again = origin_check(item, runner=runner, repo=repo, seat=seat)     # fetches first: a publish that exited non-zero may
    if r.returncode:                                                    # still find the item landed (another publish won)
        if again is None:
            principal.form("the launcher's own publish exited %d (%s) but %s is on %s now: going on" % (
                r.returncode, _tail(r, 120), item, ORIGIN_REF), env=env)
            return None
        return "%s; the launcher's own publish exited %d: %s" % (text, r.returncode, _tail(r, 200))
    return again


UNIT_COULD_NOT_LOOK = "could not look"


def remote_end_pending(rec):
    """The host's finish has not confirmed this machine's dead reading yet."""
    end = rec.get("host_end")
    return bool(rec.get("host") and rec.get("status") == "dead" and isinstance(end, dict)
                and end.get("status") in ("launching", "running"))


def unit_reading(rec, runner=subprocess.run, now=None):
    """What this machine can say of a record's unit: "ended" when the record is not "launching" or "running" (a status
    copied from another host's end is terminal unless remote_end_pending finds a contradiction); "young" (a "launching" record inside LAUNCH_GRACE_S: its unit may not exist yet), "remote" (a run on another host,
    run_host.py: this machine does not judge it), "dead" (its unit is inactive, failed or not found: finish never ran),
    UNIT_COULD_NOT_LOOK (systemd cannot be read: no proof of death) or "live"."""
    st = rec.get("status")
    if remote_end_pending(rec):
        return "remote"
    if st not in ("launching", "running"):
        return "ended"
    if st == "launching" and (now or time.time()) - (rec.get("at") or 0) < LAUNCH_GRACE_S:
        return "young"
    if rec.get("host"):
        return "remote"
    import role_launch as RL
    us = RL.unit_state(rec["unit"], runner=runner)
    return "dead" if us in DEAD_STATES else UNIT_COULD_NOT_LOOK if us == "unknown" else "live"


def live_status(rec, runner=subprocess.run, now=None, *, root=None):
    """The record's status as its unit sees it (unit_reading): "launching" or "running" whose unit is inactive, failed
    or not found is "dead" (finish never ran: the 2026-11-14 stale records). A young "launching" record and an
    unreadable unit keep theirs. A run on another host reads its host's status (remote_live_status)."""
    r = unit_reading(rec, runner, now)
    if r == "remote":       # a run on another host (run_host.py): its live state and its end are the host's own
        st = remote_live_status(rec, runner, root=root, now=now)
        return rec.get("status") if st == UNIT_COULD_NOT_LOOK and not remote_end_pending(rec) else st
    return "dead" if r == "dead" else rec.get("status")


def remote_live_status(rec, runner=subprocess.run, root=None, now=None):
    """The host's reading of a remote run; an end it reports is copied into this machine's record (host_end)."""
    import run_host
    st, host_rec = run_host.remote_status(rec, runner=runner, now=now)
    if st not in ("launching", "running", UNIT_COULD_NOT_LOOK):
        host_rec = host_rec or {}
        keep = {k: v for k, v in host_rec.items()
                if k in ("status", "ended", "outcome", "cost_usd", "rc", "result", "note", "why")}
        rec = dict(rec, status=st, host_end=keep or None)
        if st == "finished":
            rec.update({key: host_rec.get(key, "UNMEASURED") for key in ("model_seconds", "tool_seconds")})
            if "seconds_why" in host_rec:
                rec["seconds_why"] = host_rec["seconds_why"]
            # the host's measured spend: without it the backfill wrote UNMEASURED here (no result file on this
            # machine) and the stage ceiling charged the run at its cap (design/specs/2026-11-29-remote-run-spend)
            if host_rec.get("token_unit") and _num(host_rec.get("tokens")):
                rec.update(tokens=host_rec["tokens"], token_unit=host_rec["token_unit"])
            if _num(host_rec.get("cost_usd")):
                rec.update(cost_usd=host_rec["cost_usd"],
                           cost_how="host %s: %s" % (game_names.show_machine(rec.get("host")), host_rec.get("cost_how") or "cost_usd"))
        try:
            write_record(rec, root)
        except OSError:
            pass
    return st


# The run-record folder is shared: run_alive.py writes <unit>.alive.json there, finish <unit>.out.json, and .err, .log,
# .md and .jsonl files sit beside them. A reader that took every *.json for a record read 123 sign-of-life files as
# broken records, and list_dispatch then counted no spare room and held 11 ready items for about a day (2026-11-24).
# So a reader names what a record is: the file <unit>.json, where a unit holds no dot (unit_name), and the record in
# it names the same unit. Every other file is another writer's, and no reader of run records looks at it.
# (RIMMANDRAKE_SCOPE_COULD_NOT_LOOK_ONE_STRAY_FILE_HELD_ELEVEN_TICKETS; design/specs/2026-11-24-record-readers/boundary.md)
RECORD_NAME = re.compile(r"([^./]+)\.json")


def record_unit(name):
    """-> the unit whose run record a file of this name is, or None when the name is another writer's file."""
    m = RECORD_NAME.fullmatch(os.path.basename(name))
    return m.group(1) if m else None


def is_record(rec, unit):
    """True when `rec` (a parsed <unit>.json) is the run record of `unit`: a dict that names that unit."""
    return isinstance(rec, dict) and rec.get("unit") == unit


def record_units(root=None, *, create=True):
    """-> the sorted units that have a record file in the folder (no other writer's file). An OSError when the folder
    cannot be listed: could not look is never "no records"."""
    d = runs_dir(root) if create else runs_dir(root, create=False)
    return sorted(u for u in map(record_unit, retry_read(os.listdir, d)) if u)


# budget: danger=a tick's fact read (maturation_now.live_facts, maturation_autonomy.ticket_runs) sees a run record's status up
# budget: to ALL_RECORDS_KEEP_S old: a run that ended reads live that long, so a road back that waits on its item waits one
# budget: more tick; a new or deleted record is never missed (the snapshot is made again when the listing changes);
# budget: evidence=a tick of 37 to 76 s read every record 3 times, 8,523 reads, each a stat on /mnt/d (cProfile, Archmagi
# budget: 2026-12-13 1:47 and 3:45 AM PST); one snapshot must outlast the gap between its readers (about 10 s), 30 s does
ALL_RECORDS_KEEP_S = 30


def all_records(root=None, unreadable=None, *, create=True, shared=False):
    """Each run record in the folder. A file named as a record that cannot be read or parsed goes to
    `unreadable(name)`; one that parses but does not name its unit is not a record, and is not looked at, like every
    other writer's file. An OSError when the folder cannot be listed.
    shared=True, inside a tick scope (tick_scope.py): the tick's fact readers share one snapshot of the folder for
    ALL_RECORDS_KEEP_S while the listing of records stands (a new or deleted record is seen at once, a record rewritten under
    its name after the window). The tick read each record 3 times (8,523 reads, 5.7 s of a 54 s tick, Archmagi 2026-12-13).
    The folder's modification time is no sign for the keep: each live run renews its <unit>.alive.json every few seconds.
    A caller gets its own copy of each record. Every other call, a launch gate above all, and every call outside a scope
    reads every record."""
    kw = {} if create else {"create": False}
    units = record_units(root, **kw)
    if not (shared and tick_scope.active()):
        for u in units:
            rec = read_record(u, root, **kw)
            if is_record(rec, u):
                yield rec
            elif rec is None and unreadable is not None:
                unreadable(u + ".json")
        return

    def make():
        recs, bad = [], []
        for u in units:
            rec = read_record(u, root, **kw)
            if is_record(rec, u):
                recs.append(rec)
            elif rec is None:
                bad.append(u + ".json")
        return recs, bad
    folder = runs_dir(root) if create else runs_dir(root, create=False)
    slot = tick_scope.kept(("all_records", folder), [], dict)      # one dict for the scope
    now, listing = time.monotonic(), tuple(units)
    held = slot.get("snapshot")
    if held and held[0] == listing and now - held[1] < ALL_RECORDS_KEEP_S:
        recs, bad = held[2], held[3]
    else:
        recs, bad = make()
        slot["snapshot"] = (listing, now, recs, bad)
    if unreadable is not None:
        for name in bad:
            unreadable(name)
    for rec in recs:
        yield copy.deepcopy(rec)


# One item has one live run, on whichever machine it runs (RIMMANDRAKE_STOP_LANE_SECOND_RUN_ON_ITEM_LIVE_ON_OTHER_HOST).
# On this machine the pool clone <ITEM>.det is the guard (clone_holders), but a run on a host takes the host's own clone:
# on 2026-11-30 the Conductor's run went live here and, 63 s later, the lane started a second run on SteveDesktop on the
# same item, from a tick that had read the records before that run's record landed. So each launch, local or on a host,
# reads the records again under the item's clone lock (clone_lock), just before it starts.
ONE_RUN = "ONE LIVE RUN PER ITEM"


def item_holders(item, remote_only=False, exclude=(), runner=subprocess.run, now=None, root=None):
    """-> [(unit, where)]: each run of this machine's records that is live on `item` (live_status launching or running;
    a run on a host that cannot be read is live). remote_only: only the runs this machine launched on a host (a run here
    holds its pool clone, which clone_holders reads). exclude: units not counted (the run this launch runs inside).
    Raises OSError when the record folder cannot be listed: could not look is never "none"."""
    out = []
    for rec in all_records(root):
        if rec.get("item") != item or rec.get("unit") in exclude or rec.get("status") not in ("launching", "running"):
            continue
        if remote_only and not rec.get("host"):
            continue
        if live_status(rec, runner=runner, now=now, root=root) in ("launching", "running"):
            out.append((rec["unit"], game_names.show_machine(rec.get("host")) or "this machine"))
    return out


def one_run_refusal(item, holders, could_not_look=None):
    """-> the refusal of a second run on `item`: the live run(s), or why the records could not be read, and the path."""
    if could_not_look:
        what = "the run records could not be read (%s), so whether a run is live on %s is unknown" % (could_not_look, item)
    else:
        what = "%s is live on %s" % ("; ".join("%s on %s" % h for h in holders), item)
    return ("REFUSED: %s: %s, and one item has one live run. To pass: wait for that run to end, or stop it "
            "(`./pipe stop <unit>`), then launch again." % (ONE_RUN, what))


def item_held(item, remote_only=False, runner=subprocess.run, now=None):
    """-> the refusal text when a live run holds `item` (item_holders, less the run this launch runs inside), else
    None."""
    try:
        held = item_holders(item, remote_only=remote_only, exclude=tuple(u for u in (parent_of(os.environ),) if u),
                            runner=runner, now=now)
    except OSError as e:
        return one_run_refusal(item, [], "%s: %s" % (type(e).__name__, e))
    return one_run_refusal(item, held) if held else None


def clone_holders(dest, runner=subprocess.run, now=None, root=None, kept_ok=False):
    """-> [(unit, wait, why)] for every run that still holds the clone at `dest`. wait=True: it is giving the clone back
    (its stop steps or its -return unit are going), so launch may wait; False: refuse now. `why` names the command that
    passes. kept_ok: the caller named the clone with --clone, so one a return kept is theirs to take as it stands, and only
    runs that took it as their own pool clone (whose return step may delete it) count; a run on a given clone never does."""
    import role_launch as RL
    me = "python3 src/RimMandrake/rimflow/detached_helper.py"
    out = []
    for rec in all_records(root):
        if os.path.realpath(rec.get("clone") or "") != os.path.realpath(dest) or rec.get("returned"):
            continue
        if kept_ok and not owns_clone(rec):
            continue
        u = rec["unit"]
        st = live_status(rec, runner, now)
        if st == "launch_failed" and not rec.get("host") and RL.unit_state(u, runner=runner) not in DEAD_STATES + ("unknown",):
            # a launch that wrote launch_failed (systemd-run silent, the unit read dead at that instant) whose unit came
            # up after all is a live run in the clone: 2026-11-21, six runs of one item shared one pool clone this way
            # (RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE)
            st = "running"
        if st in ("launching", "running"):
            out.append((u, False, "run %s is %s in it; it ends with a line in the Conductor log, then its return step "
                                  "gives the clone back: launch again after that" % (u, st)))
        elif st == "dead":
            out.append((u, False, "run %s is recorded running but its unit is gone, so its finish step never ran; to pass: "
                                  "%s finish --unit %s, then %s return --unit %s, then launch again" % (u, me, u, me, u)))
        elif st == "finished" and owns_clone(rec) and os.path.isdir(dest):
            going = [(x, s) for x, s in ((u, RL.unit_state(u, runner=runner)),
                                         (u + "-return", RL.unit_state(u + "-return", runner=runner))) if s not in DEAD_STATES]
            if going:
                out.append((u, True, "run %s is still giving the clone back (%s); to pass: wait for it to end "
                                      "(systemctl --user status %s) and launch again"
                                      % (u, ", ".join("%s %s" % g for g in going), going[-1][0])))
            elif not kept_ok:
                steps = "; ".join(rec.get("return_steps") or []) or "its return step left no steps"
                out.append((u, False, "run %s finished but its return did not give the clone back (%s); to pass: %s "
                                      "return --unit %s (it bundles what is left), or launch with --clone %s to take it "
                                      "as it stands" % (u, fulltext.clip(steps, 160, record_path(u, root)), me, u, dest)))
    return out


def live_holders(dest, runner=subprocess.run, now=None, root=None):
    """-> the units of the runs launching or running in the clone at `dest` (clone_holders' live ones; [] = none). A run
    that is giving the clone back, or dead, is not listed: the launcher's own gate says what passes for those."""
    return [u for u, wait, why in clone_holders(dest, runner, now, root)
            if not wait and why.startswith("run %s is " % u) and " in it; " in why]


CLONE_RETURNER = None   # a test's stand-in for return_clone; None = return_clone


def kept_by_return(held):
    """-> the units among `held` that are finished runs whose return KEPT the clone (units gone, record not returned)."""
    return [u for u, wait, why in held if not wait and why.startswith("run %s finished but its return" % u)]


def hold_until_returned(dest, runner=subprocess.run, sleep=time.sleep, now=None, root=None, kept_ok=False, notes=None):
    """-> None when no run holds `dest` (waiting up to RETURN_WAIT_S while one is giving it back), else the refusal line.
    A fault of form repaired here (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_FOUR): when every holder is a
    finished run whose return kept the clone, the launcher runs that return itself (the command the refusal names),
    once per holder, appends one NOTE line to `notes`, and checks again. A live, dead or still-returning holder is never
    returned here. A return that keeps the clone again is refused with its own text."""
    waited = 0
    tried = {}
    while True:
        held = clone_holders(dest, runner, now, root, kept_ok)
        if not held:
            return None
        kept = kept_by_return(held)
        if kept and len(kept) == len(held) and not set(kept) & set(tried):
            import form_fault
            for u in kept:
                try:
                    rc, text = (CLONE_RETURNER or return_clone)(u, now=now, runner=runner, root=root)
                except Exception as e:  # noqa: BLE001  a return that raises is said, and the clone stays held
                    rc, text = 1, "return raised %s: %s" % (type(e).__name__, e)
                tried[u] = text
                if notes is not None:
                    notes.append("%sclone %s was held by finished run %s, whose return had kept it -> the launcher ran "
                                 "its return: %s" % (form_fault.NOTE_HEAD, dest, u, fulltext.clip(text, 240, record_path(u, root))))
            continue
        hard = [h for h in held if not h[1]]
        if hard and tried:
            return "refused: clone %s is held: %s" % (dest, " | ".join(
                h[2] + ("; the launcher's own return: %s" % tried[h[0]] if h[0] in tried else "") for h in hard))
        if hard or waited >= RETURN_WAIT_S:
            return "refused: clone %s is held%s: %s" % (
                dest, "" if hard else " after %d s of waiting" % waited, " | ".join(h[2] for h in (hard or held)))
        sleep(RETURN_POLL_S)
        waited += RETURN_POLL_S


def seat_identity(dest):
    """A reused .det clone takes the seat clone's repo-local commit identity, as a new one does (scratch_clone.set_identity;
    RIMMANDRAKE_SET_HELPER_CLONE_NOREPLY_GMAIL_SLIPS_ONTO_PUBLIC). -> its step line; never raises."""
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
        import scratch_clone as SC
        return SC.set_identity(SC.Path(dest))
    except Exception as e:  # noqa: BLE001
        return "identity NOT set: %s: %s" % (type(e).__name__, e)


def resume_clone_name(item, now):
    """The fresh pool clone a resume takes when <ITEM>.det is held by a finished run: <ITEM>.r<epoch>.det."""
    return "%s.r%d.det" % (item, int(now))


def resume_fresh_clone(item, dest, runner=subprocess.run, now=None, root=None):
    """-> the path of a fresh pool clone for a resume, or None to use `dest`. A resume never depends on a clone that may
    vanish (RIMMANDRAKE_NEVER_REFUSE_THE_CONDUCTOR_SEVEN_REFUSALS_ONE_NIGHT: a resume was refused on a finished run's
    clone, and one given that clone with --clone died at once when the clone was removed under it). Only when every run
    holding `dest` is FINISHED (its return step owns the clone): a live run still refuses (two runs, one clone), and a
    dead one too (its finish never ran, so its work is in that clone and nowhere else)."""
    held = clone_holders(dest, runner, now, root)
    if not held or not all(not wait and why.startswith("run %s finished" % u) for u, wait, why in held):
        return None
    return os.path.join(pool_root_of(dest) or pool_root(), "clones", resume_clone_name(item, now or time.time()))


def session_bundle(session, root=None):
    """-> (bundle dir, unit) from the newest run record of `session` that names one, else (None, why)."""
    best = None
    for r in all_records(root):
        if session in (r.get("session"), r.get("resume_session")) and r.get("bundle") and \
                (best is None or (r.get("at") or 0) > (best.get("at") or 0)):
            best = r
    if best is None:
        return None, "no run record of session %s names a bundle" % session
    if not os.path.isdir(best["bundle"]):
        return None, "the bundle %s of %s is gone" % (best["bundle"], best["unit"])
    return best["bundle"], best["unit"]


def restore_session_bundle(item, session, clone, restorer=None, root=None):
    """The resumed run's fresh clone takes the work its session left in a bundle. -> one line saying what it restored."""
    bundle, unit = session_bundle(session, root)
    if not bundle:
        return "restored nothing: " + unit
    return _restore_into(item, bundle, unit, clone, restorer)


def restore_continued_bundle(item, unit, clone, restorer=None, root=None):
    """A continuation's new clone takes the work its predecessor `unit` left in the bundle its clone return wrote (the
    record's `bundle`). -> one line saying what it restored (design/specs/2026-12-13-tick-carries-stopped-visit-on/
    boundary.md, a-continuation-restores-its-predecessor-s-bundle: LeaningScrub's stopped driver left its rehearsal
    fixes in a bundle, and its continuation's clone stood on origin/main without them, 2026-12-13)."""
    rec = read_record(unit, root) or {}
    bundle = rec.get("bundle")
    if not bundle:
        return "restored nothing: %s left no bundle" % unit
    if not os.path.isdir(bundle):
        return "restored nothing: the bundle %s of %s is gone" % (bundle, unit)
    return _restore_into(item, bundle, unit, clone, restorer)


def continuation_restore(item, extra, resume_session, dest, clone, restorer=None, root=None):
    """-> the clone line of a launch into a new clone: a resume into a fresh .r clone restores its session's bundle (as
    before); any other continuation restores its predecessor's bundle; a launch that continues nothing restores
    nothing (""). A given clone never comes here: it holds the work already."""
    if resume_session and os.path.basename(dest) != item + ".det":
        return restore_session_bundle(item, resume_session, clone)
    if (extra or {}).get("continued_from"):
        return restore_continued_bundle(item, extra["continued_from"], clone, restorer, root)
    return ""


def _restore_into(item, bundle, unit, clone, restorer=None):
    try:
        if restorer is None:
            import run_store as R
            restorer = R.Effects(R.rules(), R.Store(pool_root())).restore_bundle
        bad = restorer(item, bundle, clone)     # -> the parts that did not come back ([] = all of it)
    except Exception as e:  # noqa: BLE001  a failed restore is said, and the bundle stays where it is
        return "restore of %s (run %s) FAILED: %s: %s; the bundle stays there" % (bundle, unit, type(e).__name__, e)
    if not isinstance(bad, list):
        return "restore of %s (run %s) UNMEASURED: the restorer answered %r, not a list of what failed" % (
            bundle, unit, bad)
    return "restored the work of run %s from %s%s" % (unit, bundle, "; NOT restored: " + "; ".join(bad) if bad else "")


_TEST_RETIRED_TREES = []


def retired_trees_root():
    """The agent storage root's retired-trees folder (a half-made clone that holds work is kept here; one holding none is deleted).
    A test process (test_process.under_test) that names no RM_RETIRED_TREES gets a temp folder of its own, made once per
    process, never the real one: 2026-12-01..08, the syncfail case of selftest_codex_review_fixes.py left twelve
    SOME_ITEM_TO_BUILD.det.halfcheckout-<time> folders (each an empty .git) in the real retired-trees
    (promise a-test-never-writes-the-real-retired-trees, selftest_take_clone_half_made.py)."""
    if os.environ.get("RM_RETIRED_TREES"):
        return os.environ["RM_RETIRED_TREES"]
    import test_process
    if test_process.under_test():
        if not _TEST_RETIRED_TREES:
            import tempfile
            _TEST_RETIRED_TREES.append(tempfile.mkdtemp(prefix="rm_retired_trees_of_a_test_"))
        return _TEST_RETIRED_TREES[0]
    sys.path.insert(0, os.path.expanduser("~/dev/Lodestar/bin/lib"))
    import agent_storage
    return agent_storage.subdir("retired-trees", create=True)


def clone_holds_work(dest, runner=subprocess.run):
    """True when `dest` (a git clone whose checkout is incomplete) holds anything a replacement would lose: a commit on no
    remote ref, a changed or added or untracked file. A deleted file is not work (HEAD still has it: a half-made checkout
    reads as thousands of deletions). Any git answer that cannot be read counts as work: moved aside, never lost."""
    def git(*a):
        return runner(["git", *a], cwd=dest, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    try:
        if git("rev-parse", "--verify", "-q", "HEAD").returncode == 0:      # no HEAD: no commit to lose
            r = git("rev-list", "--count", "HEAD", "--not", "--remotes")
            if r.returncode or (r.stdout or "").strip() != "0":
                return True
        r = git("status", "--porcelain", "--untracked-files=all")
        if r.returncode:
            return True
        return any(ln[:2] not in (" D", "D ", "DD") for ln in (r.stdout or "").splitlines() if ln.strip())
    except Exception:  # noqa: BLE001
        return True


def _delete_tree(path):
    """Remove a directory tree; a read-only member is made writable and the removal tried once more. Raises if it stays."""
    shutil.rmtree(path, ignore_errors=True)
    if os.path.lexists(path):
        import time_budget
        subprocess.run(["chmod", "-R", "u+rwx", path], capture_output=True, timeout=time_budget.CALL_S)
        shutil.rmtree(path)


def _only_an_empty_git_dir(dest):
    """True when `dest` holds nothing but a `.git` directory with nothing in it: no commit and no file can be lost."""
    try:
        return os.listdir(dest) == [".git"] and os.path.isdir(os.path.join(dest, ".git")) and not os.listdir(
            os.path.join(dest, ".git"))
    except OSError:
        return False


def move_half_made_aside(dest, name, runner=subprocess.run, now=None):
    """-> one line. `dest` cannot start a unit (its checkout died partway, or it is no clone). One holding no work is
    DELETED (the user's order, 2026-12-20: "delete old things period don't just move aside"); one holding work that exists
    nowhere else (a commit on no remote ref, a changed or untracked file, a git answer that cannot be read, a directory
    with no .git) is kept whole in the retired-trees folder and the line says so."""
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now or time.time()))
    is_git = os.path.isdir(os.path.join(dest, ".git"))
    if not is_git and not os.listdir(dest):
        os.rmdir(dest)
        return "an empty directory stood where the clone goes: taken away"
    unread = ""
    if not (_only_an_empty_git_dir(dest) or (not clone_holds_work(dest, runner) if is_git else False)):
        target = os.path.join(retired_trees_root(), "%s.halfcheckout-%s" % (name, stamp))
        why = "HOLDS WORK that exists nowhere else" if is_git else "is no git clone (its files may be work)"
        same = _same_filesystem(dest, os.path.dirname(target))
        if same.kind != "value" or not same.value:
            # A move across filesystems is a file-by-file copy: 2026-12-09, a cut-off launch's half-made clone went to
            # /mnt/d and the copy outlasted every retry. The work is kept whole on the pool's own disk instead, also when
            # the disks could not be read (a rename that may cross is never risked): the line says so.
            target = os.path.join(pool_root_of(dest) or pool_root(), "retired-trees", "%s.halfcheckout-%s" % (name, stamp))
            if same.kind != "value":
                unread = " (COULD NOT LOOK at the disks, so kept on the pool's own: %s)" % same.cause
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(dest, target)     # never shutil.move: it copies when the rename crosses a filesystem
        return "%s %s, KEPT whole at %s%s" % (dest, why, target, unread)
    _delete_tree(dest)
    return "%s holds no work (a half-made checkout), deleted" % dest


def _same_filesystem(path, folder):
    """A probe_result answer: value(True/False) when a rename of `path` into `folder` (made if absent, judged by its nearest
    existing parent) does or does not stay on one disk; could_not_look when a disk cannot be read (a stat fails). The caller
    never reads a blind answer as "another disk" or as "the same disk"."""
    import probe_result as PR
    while folder and not os.path.exists(folder):
        up = os.path.dirname(folder)
        if up == folder:
            break
        folder = up
    try:
        return PR.value(os.stat(path).st_dev == os.stat(folder).st_dev)
    except OSError as e:
        return PR.could_not_look("%s: %s" % (type(e).__name__, e))


def say(line):
    """One progress line on stderr, at once: a launch that is cut off or waited on is never silent."""
    print("launch: " + line, file=sys.stderr, flush=True)


SCRATCH_CLONE = os.path.join(REPO, "src", "RimMandrake", "Utils", "scratch_clone.py")
FULL_TREE_ENV = "RM_CLONE_FULL"     # --env RM_CLONE_FULL=1: a run that is no mod run but reads media (art) gets every file


def clone_full(item, env=None):
    """True when the run's clone needs every file: a mod run (RM_CONTROL_MOD: a build, a deploy, an in-game visit) or a
    run that asks (RM_CLONE_FULL=1). Every other run gets a slim clone, no media (scratch_clone.SLIM_MEDIA): a full clone
    is 4.7 GB and a slim one 1.4 GB, and ten full ones did not fit SteveDesktop's 80 GB disk
    (RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG)."""
    env = env or {}
    return bool(env.get("RM_CONTROL_MOD") or INGAME_ITEM.search(item or "")
                or str(env.get(FULL_TREE_ENV, "")).strip().lower() in ("1", "yes", "true"))


def take_clone(item, runner=subprocess.run, name=None, full=True):
    """-> (clone path, log line). A pool clone named <ITEM>.det (or `name`, a resume's fresh one): made by
    scratch_clone.py, or reused and synced, every file when `full`, else slim (clone_full). A clone whose checkout is
    incomplete (no ./sync at its root: its first checkout died partway) or that is no clone is moved aside and made
    again, said in one line (RIMMANDRAKE_REPLACE_HALF_MADE_POOL_CLONE_LAUNCH_FAILED_THRICE: three launches died on
    `./sync` missing)."""
    name = name or item + ".det"
    if runner is subprocess.run:    # a checkout is gigabytes of file cache: never in a timed unit's own memory limit
        runner = own_cgroup.run
    dest = clone_dest(name, full)
    root = os.path.dirname(os.path.dirname(dest))
    replaced = ""
    if os.path.isdir(dest) and not (os.path.isdir(os.path.join(dest, ".git")) and os.path.isfile(os.path.join(dest, "sync"))):
        say("%s is a half-made clone: checking it for work: none is deleted, work is kept whole" % dest)
        replaced = "half-made clone replaced: " + move_half_made_aside(dest, name, runner) + "; "
    if os.path.isdir(os.path.join(dest, ".git")):
        say("syncing the reused clone %s (up to minutes)" % dest)
        r = runner(["./sync"], cwd=dest, capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)  # budget: class=call
        said = ((r.stdout or "") + (r.stderr or "")).strip()
        if r.returncode:    # a stale clone builds stale code: refused, as a new clone that fails is
            # (RIMMANDRAKE_REFUSE_STALE_DET_CLONE_WHEN_SYNC_FAILS)
            raise RuntimeError("reused %s but its ./sync failed (exit %d): %s" % (dest, r.returncode, said))
        shaped = "slim" if is_slim(dest) else "full"
        if (shaped == "slim") == full:      # the last run's shape is not this one's
            s = runner(["python3", SCRATCH_CLONE, "shape", dest, "--full" if full else "--slim"], capture_output=True,
                       text=True, timeout=1800, stdin=subprocess.DEVNULL)  # budget: class=call
            shaped = ((s.stdout or "") + (s.stderr or "")).strip()
            if s.returncode:    # a slim clone given to a mod run builds without its textures: refused, as a failed sync is
                raise RuntimeError("reused %s but its shape failed (exit %d): %s" % (dest, s.returncode, shaped))
        return dest, "reused %s (sync exit 0: %s; %s; %s)" % (dest, said, shaped, seat_identity(dest))
    env = dict(os.environ, RM_SCRATCH_ROOT=root, RM_SEAT="clones")
    say("making the clone %s (a checkout: minutes; a cut-off launch leaves it half-made and the next launch deletes it, or keeps it whole when it holds work)"
        % dest)
    r = runner(["python3", SCRATCH_CLONE, "clone",
                "detached run for " + item, "--name", name, "--checkout" if full else "--slim", "--fetch"],
               env=env, capture_output=True, text=True, timeout=10800, stdin=subprocess.DEVNULL)  # budget: class=launch
    if r.returncode or not os.path.isdir(os.path.join(dest, ".git")):
        raise RuntimeError("scratch_clone failed (exit %d): %s" % (r.returncode, ((r.stdout or "") + (r.stderr or ""))))
    return dest, replaced + "made " + dest + ("" if full else " (slim: no media)")


def clone_lock_path(dest):
    """<clone>.lock. A pool clone's lock is on the fast pool whichever root holds the clone, so one name has one lock
    (a local launch on the large volume and a --host launch of the same item wait for each other)."""
    if pool_root_of(dest):
        return os.path.join(pool_root(), "clones", os.path.basename(os.path.abspath(dest).rstrip("/"))) + ".lock"
    return os.path.abspath(dest).rstrip("/") + ".lock"


@contextlib.contextmanager
def clone_lock(dest, _acquired=None):
    """One launch at a time takes a clone: held from the last holder check to the run's record
    (RIMMANDRAKE_LOCK_DET_CLONE_TAKE_TWO_LAUNCHES_ONE_CLONE: two launches of one item both passed the check).
    The return removes the lock file with the clone (drop_clone_lock), so a lock taken on a file that was unlinked
    while this launch waited is let go and taken again on the file that stands now. `_acquired(path)` is a test's seam."""
    lk = clone_lock_path(dest)
    os.makedirs(os.path.dirname(lk), exist_ok=True)
    while True:
        fh = open(lk, "a+")
        try:
            fcntl.flock(fh, fcntl.LOCK_EX)
            if _acquired:
                _acquired(lk)
            try:
                same = os.stat(lk).st_ino == os.fstat(fh.fileno()).st_ino
            except FileNotFoundError:
                same = False
            if same:
                break
        except BaseException:
            fh.close()
            raise
        fh.close()          # closing drops the lock on the unlinked file
    try:
        yield fh
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


def drop_clone_lock(dest):
    """Remove <clone>.lock once the clone is given back (RIMMANDRAKE_CLEAN_STALE_LOCKS_AND_LEFTOVERS_OF_RETIRED_ERAS:
    915 such files stood in the pool with no clone beside them). -> True when the file is gone, False when a launch
    holds it (that launch owns the file and it stays). The file is unlinked while this call holds the lock."""
    lk = clone_lock_path(dest)
    try:
        fh = open(lk, "r")
    except FileNotFoundError:
        return True
    with fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        try:
            if os.stat(lk).st_ino == os.fstat(fh.fileno()).st_ino:
                os.unlink(lk)
        except FileNotFoundError:
            pass
        return True


def claude_bin():
    import shutil
    return os.environ.get("RM_DISPATCHER_CLAUDE") or shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")


def claude_routed():
    """-> the program a DIRECT claude launch runs (one that does not go through claude_bounded.sh): claude_routed.sh,
    which runs claude on the account the plan routes new processes to; a test's RM_DISPATCHER_CLAUDE as it is.
    claude_bin() stays the binary's place (a unit's PATH is built from its folder)."""
    b = claude_bin()
    if os.environ.get("RM_DISPATCHER_CLAUDE"):
        return b
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "Utils", "claude_routed.sh")


INGAME_ITEM = re.compile(r"IN_GAME_(ACCEPTANCE|VISIT)", re.I)     # maturation_dispatch._is_ingame_item's names


def run_game(item, env):
    """-> the game a run drives, for admission (`pipe off game:<g>`): its RM_GAME_INSTANCE, else game a for an in-game
    run (its item names IN_GAME_ACCEPTANCE or IN_GAME_VISIT), else None. The stage is not the test: a steward run at
    stage in_game works offline, and one that needs a game later takes a free one through game_lock, which refuses a
    held game (RIMMANDRAKE_FIX_OFFLINE_STEWARD_REFUSED_BY_GAME_A_WALK_HOLD)."""
    g = ((env or {}).get("RM_GAME_INSTANCE") or "").strip().lower()
    if g:
        return g
    return "a" if INGAME_ITEM.search(str(item or "")) else None


def scope_name(seat, unit):
    """The claude_bounded scope this run's claude lives in (named by CLAUDE_SCOPE_UNIT at launch; role_launch's form)."""
    import role_launch as RL
    return RL.role_scope(seat, unit)


def stop_scope(seat, unit, runner=subprocess.run):
    """KILL the scope's whole cgroup, queue its stop, read its state. -> one line. Never raises.
    Not the RM_ROLE_UNIT marker scan: finish itself runs with the unit's environment and would carry the marker."""
    import role_launch as RL
    scope = scope_name(seat, unit)

    def gone(line):
        return " exit " in line and bool(RL.NOT_FOUND_RX.search(line))
    kill = RL._stop_call(runner, ["systemctl", "--user", "kill", "--signal=SIGKILL", scope], 20)
    if gone(kill):      # the clean finish: claude left its scope and systemd collected it (every run read as an error)
        return "scope %s: already gone (claude left it and systemd collected it)" % scope
    said = [kill, RL._stop_call(runner, ["systemctl", "--user", "stop", "--no-block", scope], 20)]
    said = ["%s: already gone" % s.split(" exit ")[0] if gone(s) else
            s if s.endswith(" ok") else "FAILED " + s for s in said]
    return "scope %s: %s; now %s" % (scope, "; ".join(said), RL.unit_state(scope, runner=runner))


# A stop step's script is resolved when the step runs, never fixed to the launcher's clone
# (RIMMANDRAKE_RUN_FINISH_WITHOUT_LAUNCHER_CLONE_HOLDER_LOST_RESULT: Explosive Knockback's first holder run's finish
# named the clone pilot-launch ran in, deleted by its end: "can't open file", finish never ran, its result read
# "unknown"). The resolver runs the first candidate that exists, with the step's arguments; none left fails naming
# them. No '$' or '%' in it: systemd expands both in an Exec line. No single quote either (shlex.join quotes it whole).
STOP_RESOLVER_MARK = "detached_helper stop resolver"
_RESOLVER = ("import os,sys;a=sys.argv[1:];i=a.index(chr(45)*2);c=[x for x in a[:i] if os.path.isfile(x)];"
             "c or sys.exit(chr(10).join([\"no stop-step script among:\"]+a[:i]));"
             "os.execv(sys.executable,[sys.executable,c[0]]+a[i+1:])#" + STOP_RESOLVER_MARK)


def stop_resolver(candidates, args):
    """-> argv: python runs the first of `candidates` that exists at stop time with `args`."""
    return [PINNED_PY, "-c", _RESOLVER] + list(dict.fromkeys(candidates)) + ["--"] + list(args)


def stop_candidates(rec, name, run_clone_last=False):
    """-> the paths a stop step's script `name` (in src/RimMandrake/rimflow) may run from: the run's own clone (it
    lives until the return, the last step), this launcher's, then the seat clones (wrapup.seat_clones). The return
    deletes the run's clone, so it puts that clone last."""
    rel = os.path.join("src", "RimMandrake", "rimflow", name)
    own = [os.path.join(rec["clone"], rel)] if rec.get("clone") else []
    try:
        import wrapup
        seats = [os.path.join(c, rel) for c in wrapup.seat_clones()]
    except Exception:       # noqa: BLE001  the seat clones are a fallback only
        seats = []
    mine = [os.path.join(HERE, name)]
    return (mine + seats + own) if run_clone_last else (own + mine + seats)


# A machine's own settings, set in its environment file (SteveDesktop: infrastructure/stevedesktop/testcentre_env.sh, which
# .bashrc sources): the pool's disk floor and the machine's tree-check slots (one check tree there, his card of 2026-11-29).
# A run's Bash tool runs a non-interactive bash from Claude Code's shell snapshot, which exports PATH only, so a launch
# carries each one its own environment sets into the unit (RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS).
# The same file sets the machine's game paths (game_paths.py): without them a unit there read Archmagi's C:\ Steam
# folder, an unrelated install on SteveDesktop with no Data or workshop folder, so every tier read "missing" and a Stage 6
# brief built there owed 21 Gimme Some Slack checks a rerun (RIMMANDRAKE_RESOLVE_MOD_LISTS_ON_STEVEDESKTOP_TWENTY_ONE_CHECKS_RERUN,
# measured 2026-12-01). WSLENV carries the /p forms of those paths into a python.exe child.
# RM_TREECHECK_KEPT_ROOT: the folder of the machine's check trees (SteveDesktop: its 1 TB disk, 2026-12-03).
# RM_BIG_ROOT, RM_BIG_KINDS: the machine's large volume and the job kinds placed there (work_disk.py), so a run's return
# step finds a clone there and its scratch trees go where the machine puts them. RM_CHECK_TMPDIR: the temp folder of the
# door's checks (publish.door_env), on the fast disk. SEAT_TMP_ROOT: the folder of a run's TMPDIR (claude_bounded.sh).
# AUGUR_HOME: where the machine's Augur writes; Guardian's RM_DATA_ROOT is not beside it, so Gemini's level read UNMEASURED.
MACHINE_ENV = ("RM_POOL_FLOOR_GB", "RM_TREECHECK_SLOTS", "PUBLISH_TEXT_IN_SLOT", "RM_PUBLISH_CHECK_SLOTS",
               "RM_TREECHECK_KEPT_ROOT", "RM_BIG_ROOT", "RM_BIG_KINDS", "RM_CHECK_TMPDIR", "SEAT_TMP_ROOT",
               "RM_STEAMAPPS", "RM_GAME_USERDATA", "RM_GAME_LOGDIR", "RM_DATA_ROOT", "RM_INSTANCES_ROOT", "WSLENV",
               "AUGUR_HOME")


def machine_setenv(skip=()):
    """-> systemd-run --setenv arguments for each MACHINE_ENV variable this process's environment sets. skip: the names the
    run's own game environment sets (a named game's RM_GAME_USERDATA, its WSLENV): the game's own value stands."""
    return sum((["--setenv", "%s=%s" % (k, os.environ[k])] for k in MACHINE_ENV if os.environ.get(k) and k not in skip), [])


def record_big_root(rec):
    """-> the large volume's root the run's record names, from its clone's place (<big root>/runs/clones/<ITEM>.det), or None
    for a clone in the fast pool or anywhere else. A return unit started by a process that carries no RM_BIG_ROOT (the
    escalation timer unit: SteveDesktop 2026-12-12, two killed runs' clones left alone) finds the clone through this."""
    clone = rec.get("clone")
    if not clone or not str(rec.get("clone_how") or "").startswith(("made ", "reused ")):
        return None
    folder = os.path.dirname(os.path.dirname(os.path.realpath(clone)))      # <big root>/runs
    if os.path.basename(os.path.dirname(os.path.realpath(clone))) != "clones" or os.path.basename(folder) != "runs":
        return None
    if os.path.realpath(folder) == os.path.realpath(pool_root()):
        return None
    return os.path.dirname(folder)


def record_setenv(rec):
    """-> systemd-run --setenv arguments of a return unit started away from the run's own launch: the machine's settings
    this process carries (machine_setenv), and RM_BIG_ROOT from the record's clone when this process carries none."""
    out = machine_setenv()
    big = record_big_root(rec) if not os.environ.get("RM_BIG_ROOT") else None
    return out + (["--setenv", "RM_BIG_ROOT=" + big] if big else [])


def return_argv(rec):
    """The unit's last ExecStopPost: start the return step in a unit of its own and let go (--no-block). ExecStopPost runs
    under the run's TimeoutStopSec=30, and a bundle of a 3.6 GB clone, a landing and a ./sync take longer than that."""
    me = os.path.abspath(__file__)
    env = ["--setenv", "RM_DISPATCHER_STATE=" + rec["state"], "--setenv", "RIMFLOW_SEAT=" + rec["seat"],
           "--setenv", "AGENT_SEAT=" + rec["seat"]]
    for k in ("RM_DETACHED_POOL", "RM_CONDUCTOR_LOG", "RM_RUNS_ROOT"):
        if os.environ.get(k):
            env += ["--setenv", "%s=%s" % (k, os.environ[k])]
    env += machine_setenv()     # the return publishes the run's work: the machine's tree-check settings apply
    return ["/usr/bin/systemd-run", "--user", "--quiet", "--collect", "--no-block", "--unit", rec["unit"] + "-return",
            "-p", "RuntimeMaxSec=%d" % RETURN_MAX_S, "-p", "StandardOutput=file:" + rec["out"] + ".return", "-p", "StandardError=inherit",
            *env, *stop_resolver(stop_candidates(rec, os.path.basename(me), run_clone_last=True),
                                 ["return", "--unit", rec["unit"]])]


def owns_clone(rec):
    """True for the pool clone <pool>/clones/<ITEM>.det that launch made or reused itself. A clone the caller gave with
    --clone is theirs, and so is any other path: this step never touches them."""
    how = rec.get("clone_how") or ""
    item = rec.get("item", "")
    base = os.path.basename(os.path.abspath(rec.get("clone") or ""))
    mine = base == item + ".det" or bool(re.fullmatch(re.escape(item) + r"\.r[0-9]+\.det", base))    # a resume's own
    return how.startswith(("made ", "reused ")) and mine and pool_root_of(rec.get("clone")) is not None


def other_users(rec, root=None, runner=subprocess.run):
    """Units of other runs that are still going and hold this run's clone. A dead one (unit gone, record "running") holds
    nothing: it used to keep later runs' clones forever."""
    return [o["unit"] for o in all_records(root) if o["unit"] != rec.get("unit") and same_path(o.get("clone"), rec.get("clone"))
            and live_status(o, runner) in ("launching", "running")]


def clone_busy(clone):
    """True when a process has its cwd in the clone (scratch_clone's own test; this process is not counted)."""
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import scratch_clone as SC
    return SC.clone_in_use(SC.Path(clone))


# A process that ignores SIGTERM gets SIGKILL after this long. Danger: one that never exits would hold the return step
# (and so the clone) for good; the return unit's own RuntimeMaxSec (RETURN_MAX_S) is the only other bound.
# budget: danger=a process that never exits holds the return, and so the clone; its reach leaves no record; no record of its run
REAP_TERM_WAIT_S = 5
# A marked process in the run's own service cgroup is one of its stop steps (systemd killed every other process there
# before ExecStopPost ran): its last, `control.py ended`, was TERMed by this step and its end receipt never landed
# (RIMMANDRAKE_END_GHOST_RUN_RECEIPT_NEVER_RAN_LUVL, 20 of 26 ghosts on SteveDesktop). The step is waited for, never
# signalled. Danger the wait guards: a stop step that never exits would hold the return; systemd ends it at
# TimeoutStopSec (STOP_S), so the wait is STOP_S and a little more, then it is ended as a leftover.
# budget: danger=a hung stop step holds the return and so the clone; longest=systemd's own TimeoutStopSec bound (STOP_S)
OWN_STOP_STEP_WAIT_S = None     # None: STOP_S + 30, read at call time


def _cgroup_of(pid):
    """-> the text of /proc/<pid>/cgroup, or "" when it cannot be read (a gone process is in no unit)."""
    try:
        with open("/proc/%d/cgroup" % pid, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def in_own_unit(pid, unit, cgroup_of=None):
    """True when the pid sits in the run's own service cgroup (`.../<unit>.service`), where only its stop steps run."""
    want = "/%s.service" % unit
    return any(ln.rstrip().endswith(want) for ln in (cgroup_of or _cgroup_of)(pid).splitlines())


def _alive(pid):
    """True unless the pid is gone or a zombie (a zombie holds no cwd and no clone); a stat that cannot be read is alive:
    could not look is never "gone". Decided by is_live, the one "is this thing live?" test of every reaper."""
    return is_live.process_state(pid) != is_live.NOT_LIVE


def _parent_of_another_uid(proc, n, uid):
    """True when the pid's parent (above pid 1) runs as another effective uid. Such a process was forked by another
    user's program, so it never inherited a run's environment. Measured 2026-11-27: Tailscale SSH's session child
    `tailscaled be-child ssh` runs as this uid with an unreadable environ (errno 13) under a root tailscaled, and blinded
    11 of 90 scans and 7 publishes. A parent that cannot be read is not ruled out."""
    try:
        with open(os.path.join(proc, n, "stat"), "rb") as f:
            parent = f.read().rsplit(b")", 1)[1].split()[1].decode("ascii")
        if not parent.isdigit() or int(parent) <= 1:
            return False
        with open(os.path.join(proc, parent, "status"), "rb") as f:
            for ln in f:
                if ln.startswith(b"Uid:"):
                    return int(ln.split()[2]) != uid
    except (OSError, IndexError, ValueError):
        pass
    return False


def scan_marked_live(marker, since=None, proc="/proc"):
    """role_launch.scan_marked, less its zombie blind spot: a zombie's environ cannot be read, and scan_marked calls the
    whole scan blind for it (measured 2026-11-19: one `[python3] <defunct>` of this uid made every scan blind). A zombie
    holds no cwd and runs nothing, so it is ruled out here. -> (pids, None) or (pids, why blind)."""
    import role_launch as RL
    want = ("RM_ROLE_UNIT=%s" % marker).encode()
    try:
        names = [n for n in os.listdir(proc) if n.isdigit() and int(n) != os.getpid()]
    except OSError as e:
        return [], "%s unlistable (%s)" % (proc, type(e).__name__)
    btime = RL._boot_time(proc) if since is not None else None
    uid, out, todo, why = os.getuid(), [], names, None
    for attempt in range(RL.SCAN_RETRIES + 1):      # a process mid-exec is unreadable for a moment (scan_marked's retry)
        if attempt:
            time.sleep(RL.SCAN_RETRY_S)
        again, why = [], None
        for n in todo:
            try:
                with open(os.path.join(proc, n, "environ"), "rb") as f:
                    env = f.read()
            except FileNotFoundError:
                continue
            except OSError:
                if not _alive(int(n)):
                    continue                    # a zombie or gone
                try:
                    if os.stat(os.path.join(proc, n)).st_uid != uid:
                        continue
                except OSError:
                    continue
                started = RL._started_at(proc, n, btime) if btime is not None else None
                if started is not None and started < since - RL.SINCE_SLACK_S:
                    continue
                if _parent_of_another_uid(proc, n, uid):
                    continue                    # forked by another user's program: it never inherited a run's marker
                why = why or "pid %s environ unreadable" % n
                again.append(n)
                continue
            if want in env.split(b"\0"):
                out.append(int(n))
        todo = again
        if not todo:
            break
    return out, why


def reap_leftovers(rec, scan=None, kill=os.kill, alive=_alive, sleep=time.sleep, cgroup_of=None):
    """End every process a finished run left running: each carries the run's RM_ROLE_UNIT=<unit> marker, whatever
    cgroup it is in (run_selftests.py puts each test in a scope of rm-harness.slice, outside the run's own cgroup, so
    stop_scope never reached it: RIMMANDRAKE_REAP_SELFTEST_CHILD_ENDED_RUN_LEFT_HOLDING_CLONE). TERM, then KILL after
    REAP_TERM_WAIT_S. A process in the run's own service cgroup is a stop step: it is waited for (OWN_STOP_STEP_WAIT_S),
    and ended only if it outlives the wait. A blind scan ends nothing. -> one step line, or "" when the run left nothing
    running."""
    try:
        pids, blind = (scan or scan_marked_live)(rec["unit"], since=rec.get("at"))
    except Exception as e:  # noqa: BLE001
        pids, blind = [], "%s: %s" % (type(e).__name__, e)
    if blind:
        return "leftover scan blind (%s): no process ended" % blind
    pids = [p for p in pids if p != os.getpid()]
    own = [p for p in pids if in_own_unit(p, rec["unit"], cgroup_of)]
    waited_own = ""
    if own:
        bound = OWN_STOP_STEP_WAIT_S if OWN_STOP_STEP_WAIT_S is not None else STOP_S + 30
        waited = 0.0
        while waited < bound and any(alive(p) for p in own):
            sleep(0.1)
            waited += 0.1
        waited_own = "waited %.1f s for %d stop step(s) of the run's own unit (pids %s)" % (
            waited, len(own), ", ".join(map(str, own)))
        pids = [p for p in pids if p not in own or alive(p)]
    if not pids:
        return waited_own
    for p in pids:
        try:
            kill(p, signal.SIGTERM)
        except OSError:
            pass
    waited = 0.0
    while waited < REAP_TERM_WAIT_S and any(alive(p) for p in pids):
        sleep(0.1)
        waited += 0.1
    hard = [p for p in pids if alive(p)]
    for p in hard:
        try:
            kill(p, signal.SIGKILL)
        except OSError:
            pass
    return (waited_own + "; " if waited_own else "") + "ended %d leftover process(es) of the run (pids %s%s)" % (
        len(pids), ", ".join(str(p) for p in pids), "; KILL after TERM: %s" % ", ".join(map(str, hard)) if hard else "")


def evict_clone(item, clone, before=None):
    """-> (bundle dir or None, why the clone stayed or None). relentless Effects.remove_clone: every commit, stash and
    dirty file goes to the store's bundles first, then the clone is parked as a warm spare or removed. A bundle that
    cannot be made keeps the clone (and alarms on the relentless journal)."""
    import run_store as R
    store = R.Store(pool_root())        # one store: its journal and bundles stay on the fast pool
    fx = R.Effects(R.rules(), store)
    fx.clones_dir = os.path.join(pool_root_of(clone) or pool_root(), "clones")     # its warm spare stays on its own disk
    out = fx.remove_clone({"clone": clone, "item": item}, before)
    if os.path.isdir(clone):
        return out, "the clone stayed: its bundle or its removal failed (alarm on the run store journal)"
    return out, None


def _tail(r, n=140):
    return ((getattr(r, "stdout", "") or "") + (getattr(r, "stderr", "") or "")).strip()[-n:]


def publish_step(name, r):
    """The return step text of one ./publish run. FAILED only for a non-zero exit (with the exit code and the end of stderr);
    exit 0 with no PUBLISHED line is "no PUBLISHED line", never FAILED. The search reads the whole stdout: a push-lock line
    on stderr is long and used to push `PUBLISHED <sha>` out of a joined tail."""
    found = re.findall(r"PUBLISHED ([0-9a-f]{7,40})", getattr(r, "stdout", "") or "")
    if found:
        return "%s %s" % (name, found[-1][:10])
    if r.returncode:
        return "%s FAILED (exit %d): %s" % (name, r.returncode, _tail(r, 200))
    return "%s: no PUBLISHED line (exit 0)" % name


def clone_return_text(rec, outcome, steps):
    return "%s on %s: clone %s %s. %s. READ: rimflow show %s." % (
        rec["unit"], rec["item"], rec["clone"], outcome, "; ".join(steps), rec["item"])


def _bundle_detail(bundle_info):
    """-> concise fact string for a bundle inspection result (changed files first, then patch/artifact paths, or why)."""
    if bundle_info["status"] == "unlanded":
        parts = []
        if bundle_info.get("changed_files"):
            parts.append("changed files: %s" % ", ".join(bundle_info["changed_files"]))
        work_paths = list(bundle_info.get("patches") or []) + list(bundle_info.get("artifacts") or [])
        if work_paths:
            parts.append("patches: %s" % ", ".join(work_paths))
        return "; ".join(parts) if parts else bundle_info.get("why") or "unlanded work"
    return bundle_info.get("why") or bundle_info["status"]


def clone_return_handoff(rec, now, steps, root, failure=None, bundle_info=None, line_text=None):
    """Write the clone-return hand-off record in the form. A write fault leaves the return intact.
    -> the hand-off record written (or None when none was written or writing failed)."""
    import handoff_record as H

    try:
        if failure is None:
            H.settle_returned_clone(rec["clone"], now=H.parse_iso(iso(now)))
            if bundle_info is None:
                return None
            if not (os.environ.get(H.ENV_JOURNAL)
                    or os.path.isdir(os.path.dirname(os.path.abspath(H.journal_path())))):
                return None
            status = bundle_info["status"]
            kind = "clone returned clean" if status == "empty" else "clone returned, leftovers bundled"
            outcome = "alarm" if status == "could_not_look" else "info"
            evidence = "run:%s; bundle:%s; %s" % (rec["unit"], bundle_info["bundle"], _bundle_detail(bundle_info))
            raw = {"writer": "detached_helper", "ticket": rec["item"] or "none",
                   "about": "clone:" + rec["clone"], "kind": kind, "outcome": outcome, "reason": "-",
                   "evidence": evidence, "at": iso(now)}
            if line_text:
                raw["text"] = "DETACHED RUN ENDED: " + line_text
            written, _ = H.shadow_write(raw, now=now, once_per_run=True)
            return written
        elif os.path.isdir(os.path.dirname(os.path.abspath(H.journal_path()))):
            ticket = rec["item"]
            ticket_state = H.ledger_state(ticket)
            written, _ = H.write({"writer": "detached_helper", "kind": H.CLONE_KEEP_KIND, "reason": "clone-kept",
                                  "outcome": "failed", "ticket": ticket if ticket_state else "none",
                                  "ticket_state": ticket_state, "about": "clone:" + rec["clone"],
                                  "evidence": record_path(rec["unit"], root), "next_act": failure,
                                  "text": "DETACHED RUN ENDED: " + clone_return_text(rec, "KEPT", steps),
                                  "at": iso(now)})
            return written
    except (OSError, H.Refused) as e:
        steps.append("handoff journal FAILED: %s" % e)
    return None


def kept_why(rec, reason, now, root=None):
    """A finished run's return that keeps its clone writes the reason into return_steps (never `returned`), so a later
    refusal names it instead of "its return step left no steps". The step leaves the clone's path out: the refusal
    names the clone, and a long path pushed the reason past the refusal's clip. -> "kept <clone>: <reason>"."""
    steps = ["kept: " + reason]
    clone_return_handoff(rec, now, steps, root, failure=reason)
    rec["return_steps"] = steps
    write_record(rec, root)
    return "kept %s: %s" % (rec["clone"], "; ".join([reason] + steps[1:]))


def land_borrowed_transcripts(rec, runner=subprocess.run, busy=None, root=None, scan=None, cgroup_of=None):
    """A finished run in a clone the helper does not own (given with --clone, or any other path): its session transcripts
    reach origin/main, and nothing else happens to the clone. conversations_land.py --apply lands them through land.sh -m,
    which builds the commit in a temporary index from origin/main; LAND_SYNC=0 skips land.sh's seat_sync, so the clone's
    HEAD, index, files and stash stay as they are for any other run that works in it. The clone is never returned, bundled
    or deleted. A run not finished, another live run on the clone, or a process working in it: no step (as before).
    RIMMANDRAKE_LAND_TRANSCRIPTS_OF_BORROWED_CLONE_RUNS_AT_END. -> (exit code, text)."""
    clone = rec["clone"]
    left = "left alone: %s is not a pool clone this helper made (%s)" % (clone, rec.get("clone_how", "-"))
    land = os.path.join(clone, "src", "RimMandrake", "Utils", "conversations_land.py")
    if rec.get("status") != "finished" or not os.path.exists(land):
        return 0, left
    if other_users(rec, root, runner):
        return 0, left + "; another live run holds it: its transcripts wait"
    reaped = reap_leftovers(rec, scan, cgroup_of=cgroup_of)      # the run's own leftovers: they are not "a process working in it"
    if (busy or clone_busy)(clone):
        return 0, left + "; a process is working in it: its transcripts wait%s" % ("; " + reaped if reaped else "")
    steps = [reaped] if reaped else []
    # budget: danger=a hung landing holds the return unit; longest=289s (the whole return, an upper bound; 1151 return
    # budget: units, user journal, 14 days to 2026-11-24: the same bound as return_clone's own conversations step)
    r = runner(["python3", land, "--apply"], cwd=clone, capture_output=True, text=True, timeout=3000,
               stdin=subprocess.DEVNULL, env=dict(os.environ, LAND_SYNC="0"))
    steps.append("conversations exit %d" % r.returncode)
    if r.returncode:
        steps.append("conversations: " + _tail(r))
    latest = read_record(rec["unit"], root)
    if latest is not None:
        latest["return_steps"] = steps
        write_record(latest, root)
    return 0, left + "; its transcripts: " + "; ".join(steps)     # as return_clone: a failed landing is said in the steps


def _run_speed_step(rec, now):
    """-> one line for the return steps: the run's row of speed written once (run_speed.run_end_step; never raises).
    Page: design/specs/2026-12-11-run-speed-record/boundary.md, a-run-end-writes-its-row."""
    try:
        import run_speed
        return run_speed.run_end_step(rec, now)
    except Exception as e:  # noqa: BLE001
        return "run speed row NOT WRITTEN: %s: %s" % (type(e).__name__, e)


def return_clone(unit, now=None, runner=subprocess.run, evictor=None, busy=None, publish_ledger=True, root=None, log_path=None,
                 scan=None, cgroup_of=None, kicker=None):
    """The run's last step. -> (exit code, text). Gives the pool clone back after landing what can land and bundling the
    rest; keeps it (exit 1) when a bundle cannot be made. Once per run: a second call changes nothing. A run that
    stop_resume may carry on (stop_resume_may_carry) has its sweep kicked once the clone is back (kicker: a test's
    stand-in for kick_stop_resume)."""
    now = now or time.time()
    rec = read_record(unit, root)
    if not rec:
        return 2, "no record for %s" % unit
    if rec.get("returned"):
        return 0, "already returned %s" % unit
    clone, seat, item = rec["clone"], rec["seat"], rec["item"]
    if not owns_clone(rec):
        return land_borrowed_transcripts(rec, runner, busy, root, scan, cgroup_of)
    if rec.get("status") != "finished":
        return 0, "kept %s: the run is %s, not finished (its finish step has not recorded it)" % (clone, rec.get("status"))
    mates = other_users(rec, root, runner)
    if mates:
        return 0, kept_why(rec, "still in use by %s" % ", ".join(mates), now, root)
    if not os.path.isdir(clone):
        steps = ["clone already gone"]
        clone_return_handoff(rec, now, steps, root)
        rec.update(returned=now, return_steps=steps)
        write_record(rec, root)
        return 0, "returned %s: the clone was already gone" % unit
    reaped = reap_leftovers(rec, scan, cgroup_of=cgroup_of)       # the run's own leftovers first: they are not "a process working in it"
    if (busy or clone_busy)(clone):
        return 0, kept_why(rec, "a process is working in it%s" % ("; " + reaped if reaped else ""), now, root)
    steps = [reaped] if reaped else []
    carry = stop_resume_may_carry(rec.get("result"), _RL().read_result({"out": rec.get("out") or "",
                                                                          "err": rec.get("err") or ""}))

    # budget: danger=a hung return step holds the clone; longest=289s (the whole return, an upper bound; 1151 return units, user
    # budget: journal, 14 days to 2026-11-24)
    def run(argv, what, timeout=3000):
        r = runner(argv, cwd=clone, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        steps.append("%s exit %d" % (what, r.returncode))
        return r
    land = os.path.join(clone, "src", "RimMandrake", "Utils", "conversations_land.py")
    if os.path.exists(land):
        r = run(["python3", land, "--apply"], "conversations")
        if r.returncode:
            steps.append("conversations: " + _tail(r))
    import ledger_landing
    shard = "infrastructure/state/ledger/events/%s.jsonl" % seat
    if publish_ledger:
        shards = dirty_shards(clone, seat, lambda argv, **kw: run(argv, "shard status", 60))
        if shards:
            r = run(ledger_landing.publish_argv("ledger: %s returned its clone" % item, shards), "publish")
            steps.append(publish_step("publish", r))
        else:
            steps.append("publish nothing to publish")
    run(["./sync"], "sync")
    told = []

    def before(bundle):     # the clone still stands: say where its leftovers went
        told.append(bundle)
        if not publish_ledger:  # its dirty ledger lines ride in the bundle; a note's publish would send them upstream too
            return
        import run_store as R
        if R.inspect_bundle(bundle)["status"] == "empty":
            return
        text = ("DETACHED run %s left work no remote had; its clone %s is bundled on %s at %s and goes back to the pool. %s" % (
            unit, clone, socket.gethostname(), bundle, "If an account switch or a fleet stop killed the run, stop_resume.py carries it on and "
            "its brief names this bundle: do not restore it by hand." if carry else "NEXT: restore it from that bundle "
            "(run_store.Effects.restore_bundle) if the work is still wanted."))
        r = run(["python3", os.path.join(clone, "src", "RimMandrake", "rimflow", "cli.py"), "note", item, "--text", text,
                 "--seat", seat, "--why", "detached run clone returned"], "bundle note", 120)
        if r.returncode == 0:
            r = run(ledger_landing.publish_argv("ledger: %s clone bundled" % item, [shard]), "publish note")
            steps.append(publish_step("publish note", r))
    try:
        bundle, kept = (evictor or evict_clone)(item, clone, before)
    except Exception as e:  # noqa: BLE001  never lose the clone to a surprise: it stays
        bundle, kept = None, "eviction raised: %s" % str(e)
    steps.append("bundle " + (bundle or "none (nothing left to bundle)"))
    bundle_info = None
    if bundle and not kept:
        import run_store as R
        bundle_info = R.inspect_bundle(bundle)
    if kept:
        steps.append("KEPT: " + kept)
    elif not os.path.isdir(clone):
        try:
            if not drop_clone_lock(clone):
                steps.append("lock file kept: a launch holds it")
        except OSError as e:
            steps.append("lock file not removed: %s" % e)
    # the return works for seconds to minutes on the record it read at its start. Another step of the same run (the
    # continuation step's "waits for the account switch") writes the record meanwhile: this write adds the return's
    # own fields to the record as it is NOW, and takes nothing away
    latest = read_record(unit, root)
    if latest is not None:      # a record that cannot be read now: the return keeps the copy that it read at its start
        rec = {**rec, **latest}
    rec.update(return_steps=steps, bundle=bundle)
    if not kept:
        rec["returned"] = now
    steps.append(_run_speed_step(rec, now))     # the run's row of speed (run_speed.py); a fault in it stops nothing
    bundle_line_text = None
    if bundle_info is not None:
        bundle_outcome = "returned, leftovers bundled at %s (%s)" % (bundle, _bundle_detail(bundle_info))
        bundle_line_text = clone_return_text(rec, bundle_outcome, steps)
    bundle_rec = clone_return_handoff(
        rec, now, steps, root, failure=kept or None, bundle_info=bundle_info, line_text=bundle_line_text)
    if kept:
        line_owed = True
    elif bundle:
        import handoff_record as _HR
        line_owed = bundle_rec is None or _HR.old_line_owed(bundle_rec)
        if not line_owed:
            steps.append("clone return quiet: %s -> %s" % (bundle_rec.get("kind"), bundle_rec.get("to")))
    else:
        line_owed = False
    write_record(rec, root)
    if carry and not kept:     # stop_resume waits for the return: start its sweep now (RIMMANDRAKE_FIX_ACCOUNT_SWITCH_KILLED_RUNS_GET_NO_CONTINUATION)
        try:
            steps.append((kicker or kick_stop_resume)(unit, root))
        except Exception as e:  # noqa: BLE001  the clone is returned; the plan's next pass still kicks the sweep
            steps.append("stop_resume kick FAILED (%s: %s); the account plan's next pass kicks it" % (type(e).__name__, e))
        latest = read_record(unit, root)
        rec = {**rec, **latest} if latest is not None else rec
        rec["return_steps"] = steps
        write_record(rec, root)
    try:    # silent, beside the delivery (run_end_class.py); never raises
        import run_end_class as REC
        REC.note_end({"kind": "clone_return", "unit": unit, "item": item, "bundle": bundle, "kept": kept,
                      "steps": steps}, bool(line_owed))
    except Exception:  # noqa: BLE001 - classing changes no delivery
        pass
    if line_owed and not os.path.isdir(os.path.dirname(os.path.abspath(log_path or conductor_log_path()))):
        steps.append("no conductor log on this host (%s)" % (log_path or conductor_log_path()))     # SteveDesktop: none
    elif line_owed:
        try:
            if kept:
                conductor_line(clone_return_text(rec, "KEPT", steps), now, log_path)
            else:
                conductor_line(bundle_line_text, now, log_path, record=bundle_rec)
        except Exception as e:  # noqa: BLE001
            steps.append("conductor log FAILED: %s" % e)
    return (1 if kept else 0), "%s %s: %s" % ("KEPT" if kept else "RETURNED", unit, "; ".join(steps))


def finish_argv(unit):
    """-> the argv of a dead run's finish, as its unit's own ExecStopPost runs it (maturation_dispatch.reap_run's too)."""
    return [sys.executable, os.path.abspath(__file__), "finish", "--unit", unit]


def finish_dead(unit):
    """A dead run's finish in a process of its own (finish writes notes and the Conductor log, and may relaunch).
    -> (exit code, text)."""
    # budget: class=publish (finish publishes its notes; the same deadline as maturation_dispatch.reap_run's finish)
    r = subprocess.run(finish_argv(unit), capture_output=True, text=True, timeout=21600, stdin=subprocess.DEVNULL)
    return r.returncode, "finish exit %d%s" % (r.returncode, (": " + _tail(r, 200)) if r.returncode else "")


# budget: danger=a clone is taken from a run whose launcher still reads it; ends no work: the sweep leaves the clone for a later
# budget: sweep
def return_all(runner=subprocess.run, evictor=None, busy=None, publish_ledger=True, root=None, now=None, grace_s=3600,
               finisher=None):
    """Every run whose pool .det clone is still standing and not returned, except a run that ended (or, for a dead one,
    started) less than grace_s ago: whoever launched it may still be reading the clone.
    - a finished run: its return step never ran (systemd skipped it), or it kept the clone; it gets that step now.
    - a dead run (recorded launching or running, its unit inactive, failed or not found: unit_reading "dead"): its finish
      never ran either. It is finished first (finisher, default finish_dead), then returned. A unit systemd cannot read
      is said as could not look and left; a run on another host is its host's."""
    out, worst = [], 0
    now = now or time.time()
    for u in record_units(root):
        rec = read_record(u, root)
        if not (is_record(rec, u) and not rec.get("returned") and owns_clone(rec) and os.path.isdir(rec["clone"])):
            continue
        if rec.get("status") in ("launching", "running"):
            if now - (rec.get("at") or 0) < grace_s:
                continue
            seen = unit_reading(rec, runner, now)
            if seen == UNIT_COULD_NOT_LOOK:
                out.append("could not look: systemd cannot read the unit of %s (record %s): not finished, clone kept"
                           % (u, rec.get("status")))
                continue
            if seen != "dead":
                continue
            frc, ftext = (finisher or finish_dead)(u)
            rec = read_record(u, root)
            if rec is None:
                out.append("could not look: the record of %s cannot be read after the sweep's finish (%s): clone kept"
                           % (u, ftext))
                worst = max(worst, 1)
                continue
            if rec.get("status") != "finished":
                out.append("KEPT %s: its unit is dead and its finish never ran; the sweep's finish did not finish it (%s)"
                           % (u, ftext))
                worst = max(worst, 1)
                continue
            out.append("finished dead run %s (%s)" % (u, ftext))
        elif rec.get("status") != "finished" or now - (rec.get("ended") or rec.get("at") or 0) < grace_s:
            continue
        rc, text = return_clone(u, now=now, runner=runner, evictor=evictor, busy=busy, publish_ledger=publish_ledger, root=root)
        out.append(text)
        worst = max(worst, rc)
    return worst, "\n".join(out) or "no finished or dead run holds a pool clone"


# RIMMANDRAKE_GIVE_DETACHED_UNITS_WINDOWS_PATH_PYTHON_EXE_VANISHED: a launcher started from a timer has no /mnt/c on PATH
# and no WSL_INTEROP, so its unit could not run python.exe, tasklist.exe or ./game (FlowWorks visit 1, 2026-11-15).
WSL_FLAG = "/proc/sys/fs/binfmt_misc/WSLInterop"
WSL_SOCKET = "/run/WSL/1_interop"
WIN_DIRS = ("/mnt/c/Windows/System32", "/mnt/c/Windows", "/mnt/c/Windows/System32/WindowsPowerShell/v1.0")
WIN_APPS_GLOB = "/mnt/c/Users/*/AppData/Local/Microsoft/WindowsApps"
# An installed Windows Python goes ahead of the Store stubs: a stub of another Windows user fails "Invalid argument" and
# the sjlewis stub asks for the Store (SteveDesktop, 2026-12-14: a resumed unit could run no python.exe tool).
WIN_PYTHON_GLOBS = ("/mnt/c/Program Files/Python3*", "/mnt/c/Users/*/AppData/Local/Programs/Python/Python3*")


def unit_path(base, claude, exists=os.path.exists, isdir=os.path.isdir, globber=glob.glob):
    """-> the unit's PATH: claude's dir, the launcher's PATH, and on WSL the Windows dirs it lacks (an installed Windows
    Python, newest first, ahead of the Store stubs), each once."""
    parts = [os.path.dirname(claude)] + (base or "/usr/bin:/bin").split(":")
    if exists(WSL_FLAG):
        pys = sorted((d for g in WIN_PYTHON_GLOBS for d in globber(g) if isdir(d)), reverse=True)
        parts += [d for d in WIN_DIRS if isdir(d)] + pys + sorted(d for d in globber(WIN_APPS_GLOB) if isdir(d))
    out = []
    for d in parts:
        if d and d not in out:
            out.append(d)
    return ":".join(out)


WIN_PROBE = "/mnt/c/Windows/System32/cmd.exe"


def interop_works(sock, timeout=5):   # budget: danger=a dead interop socket holds the launch 37 s before it fails; evidence=SteveDesktop 2026-12-13, /run/WSL/1_interop failed cmd.exe after 37.1 s, live sockets ran it in 0.05-0.06 s; longest=0.06s (one measured run)
    """True when a Windows exe runs through this interop socket. A socket can exist and take a connect while every
    exe through it fails "Invalid argument" (/run/WSL/1_interop after a WSL restart, 2026-12-13)."""
    try:
        r = subprocess.run([WIN_PROBE, "/c", "exit 0"], env=dict(os.environ, WSL_INTEROP=sock), cwd="/",
                           capture_output=True, timeout=timeout)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def unit_interop(environ=os.environ, exists=os.path.exists, works=interop_works, globber=glob.glob):
    """-> the WSL interop socket the unit gets: the first that runs a Windows exe of the launcher's, the machine's,
    then the other /run/WSL sockets (oldest first: the longest-lived so far); None off WSL or when none works."""
    cands, seen = [environ.get("WSL_INTEROP"), WSL_SOCKET], set()
    others = [p for p in globber("/run/WSL/*_interop") if p not in cands]
    try:
        others.sort(key=os.path.getmtime)
    except OSError:
        others.sort()
    for v in cands + others:
        if not v or v in seen:
            continue
        seen.add(v)
        if exists(v) and works(v):
            return v
    return None


PROJECTS = os.path.expanduser("~/.claude/projects")
SESSION_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def project_dir(cwd, projects=None):
    """claude's transcript folder for a working directory: every character but a letter or digit becomes '-'. The
    folder of the path as given, when it exists, else that of its real path (a run that started through a symlinked
    pool path keys its folder by the real one), else the folder of the path as given."""
    keys = [os.path.join(projects or PROJECTS, re.sub(r"[^A-Za-z0-9]", "-", p))
            for p in (os.path.abspath(cwd), os.path.realpath(cwd))]
    return next((k for k in keys if os.path.isdir(k)), keys[0])


def same_path(a, b):
    """True when two recorded clone paths name one directory: a record written before the pool's rename names it
    through the old path's symlink (RIMMANDRAKE_RENAME_RUN_STORE_AND_POOL_OFF_TICK_PATH)."""
    return bool(a) and bool(b) and (a == b or os.path.realpath(a) == os.path.realpath(b))


def find_transcript(session_id, projects=None):
    """-> the newest <session>.jsonl under any project folder, or None."""
    if not SESSION_RE.match(session_id or ""):
        return None
    hits = glob.glob(os.path.join(projects or PROJECTS, "*", session_id + ".jsonl"))
    return max(hits, key=os.path.getmtime) if hits else None


def carry_session(session_id, clone, projects=None):
    """Each run gets its own pool clone: copy the holder's transcript into that clone's project folder (a newer copy
    already there is kept) and refuse a session with no transcript. claude 2.x resumed a session from another
    directory without the copy (measured 2026-11-15, /tmp/rh_a -> /tmp/rh_b); the copy keeps the run independent of
    that lookup. -> the path, or None."""
    src = find_transcript(session_id, projects)
    if not src:
        return None
    dst = os.path.join(project_dir(clone, projects), session_id + ".jsonl")
    if os.path.abspath(src) != os.path.abspath(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
            shutil.copy2(src, dst)
    return dst


def context_tokens(transcript):
    """-> the context the session's last main-thread turn read (input + cache creation + cache read + output), or
    None. A sidechain (a subagent's turn) is not the holder's context."""
    last = None
    try:
        with open(transcript, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if '"usage"' not in line:
                    continue
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                u = (ev.get("message") or {}).get("usage") if isinstance(ev, dict) else None
                if isinstance(u, dict) and not ev.get("isSidechain"):
                    last = u
    except OSError:
        return None
    if not last:
        return None
    return sum(int(last.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                                "cache_read_input_tokens", "output_tokens"))


def session_of(unit, root=None, projects=None):
    """-> (session id, context tokens) of a finished run, from claude's result JSON and its transcript; (None, None)
    when unreadable."""
    rec = read_record(unit, root) or {}
    segments = card_segment_records(rec)
    if not isinstance(segments, list):
        return None, None
    sid = (segments and segments[-1].get("session")) or rec.get("session_id") or rec.get("session")
    if not sid and rec.get("out"):
        try:
            with open(rec["out"], encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            m = re.search(r'"session_id"\s*:\s*"([A-Za-z0-9-]{8,64})"', text)
            sid = m.group(1) if m else None
        except OSError:
            sid = None
    if not sid:
        return None, None
    t = find_transcript(sid, projects)
    return sid, (context_tokens(t) if t else None)


def run_session(unit, root=None, projects=None):
    """-> (session id, context tokens, how) of a run, also one KILLED before it wrote a result (session_of then reads
    nothing): the transcript in its clone's project folder written during the run (from its start to 10 min after its
    end), the newest one. (None, None, why) when none is found (resume a voided judge:
    design/specs/2026-11-23-resume-voided-blind-judge/boundary.md)."""
    sid, ctx = session_of(unit, root, projects)
    if sid:
        return sid, ctx, "its result file"
    rec = read_record(unit, root)
    if not isinstance(rec, dict) or not rec.get("clone"):
        return None, None, "no run record with a clone for %s" % unit
    t0, t1 = [rec.get(k) if _num(rec.get(k)) else None for k in ("at", "ended")]
    d = project_dir(rec["clone"], projects)
    hits = []
    for p in glob.glob(os.path.join(d, "*.jsonl")):
        m = os.path.getmtime(p)
        if SESSION_RE.match(os.path.basename(p)[:-len(".jsonl")]) and (t0 is None or m >= t0) and \
                (t1 is None or m <= t1 + 600):
            hits.append((m, p))
    if not hits:
        return None, None, "no transcript in %s written during the run" % d
    p = max(hits)[1]
    return os.path.basename(p)[:-len(".jsonl")], context_tokens(p), "its clone's transcript %s" % p


def session_records(session, root=None):
    """-> the run records of `session` (their `session`, their `resume_session`, or the session_id in a result file of a
    record from before `session` was kept), oldest first. OSError when the records cannot be read."""
    out = []
    for r in all_records(root):
        sid = r.get("session") or None
        if sid is None and r.get("out"):
            try:
                with open(r["out"], encoding="utf-8", errors="replace") as fh:
                    m = re.search(r'"session_id"\s*:\s*"([A-Za-z0-9-]{8,64})"', fh.read())
                sid = m.group(1) if m else None
            except OSError:
                sid = None
        if session in (sid, r.get("resume_session")) and _num(r.get("at")):
            out.append(r)
    return sorted(out, key=lambda r: r["at"])


def earlier_cap(session, root=None):
    """-> (cap, unit) of the newest run record of `session` (session_records), or (None, why) when no record holds it or
    the newest one has no numeric budget_usd. Never a fallback number: a resume that cannot read its cap is refused by
    its caller."""
    try:
        recs = session_records(session, root)
    except OSError as e:
        return None, "the run records are unreadable (%s)" % e
    if not recs:
        return None, "no run record holds session %s" % session
    best = recs[-1]
    if not _num(best.get("budget_usd")):
        return None, "the newest run record of session %s (%s) has no numeric budget_usd" % (session, best["unit"])
    return float(best["budget_usd"]), best["unit"]


# The context at which a detached run compacts. It goes in the run's own --settings, which beats the machine's shared
# settings.json: that file says 1,000,000, the user's order for his windows (2026-12-23), and every run reads it too.
# The danger: a long run re-reads all of its context at every turn. Evidence (OP-20261225T1515Z, the transcripts of
# Archmagi): with the window at 1,000,000 the part above 400,000 was 17% of the detached runs' spend. The cost: a run
# past this compacts and keeps a summary in place of the detail.
AUTO_COMPACT_WINDOW = 400_000


def _control_settings(rec):
    import control as C
    return json.dumps(dict(json.loads(C.claude_settings(clone=rec.get("clone"))), autoCompactWindow=AUTO_COMPACT_WINDOW))


def game_env(env):
    """-> the run's RM_ variables, plus the whole environment of the game it names (game_instance.env: its port, token,
    folders and the WSLENV that carries them into python.exe) when RM_GAME_INSTANCE names a game other than a. Without
    WSLENV a python.exe child never sees the name, its bridge client falls back to game a's port 5174, and a game-b run
    drives game a (2026-11-20, RIMMANDRAKE_CARRY_WSLENV_INTO_B_RUNS_PROOF_HIT_A). A bad name raises
    ValueError (game_instance.InstanceError)."""
    env = dict(env or {})
    name = (env.get("RM_GAME_INSTANCE") or "").strip().lower()
    if name in ("", "a"):
        return env
    utils = os.path.join(REPO, "src", "RimMandrake", "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import game_instance
    return dict(env, **game_instance.env(name))


MCP_ALL_ENV = "RM_HELPER_MCP_ALL"   # =1: a shared start keeps every MCP server, not only the project's .mcp.json
AGENT_ENV = "RM_CLAUDE_AGENT"     # the run starts as `claude --agent <name>`: .claude/agents/<name>.md is its system prompt


def agent_repair(rec, clone, msg):
    """A run whose env names an agent with no .claude/agents/<name>.md in its clone: a fault of form, repaired here. The
    agent is dropped from the env (no --agent), the record says why, and the brief gets the role-file line. -> msg."""
    name = (rec.get("env") or {}).get(AGENT_ENV)
    if not name:
        return msg
    path = os.path.join(clone or "", ".claude", "agents", "%s.md" % name)
    if re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) and os.path.isfile(path):
        return msg
    rec["env"] = {k: v for k, v in rec["env"].items() if k != AGENT_ENV}
    rec["agent_dropped"] = "agent %r has no %s in the clone: launched without --agent" % (name, path)
    return ("Your launch could not start you as agent %s (no `.claude/agents/%s.md` in your clone). If that file exists "
            "on origin/main, read it in full first, as your role file.\n\n" % (name, name)) + msg


HARD_AGENTS = ("rm-testpilot",)     # a sitting is a hard problem by definition: it starts at high (effort ladder page)


def effort_of(rec):
    """-> the effort the run states: its record's `effort` (checked against its model's floor), else the table's level
    for its model (effort.py: Fable low, Opus and Sonnet high), at least high for a Test Pilot sitting."""
    hard = (rec.get("env") or {}).get(AGENT_ENV) in HARD_AGENTS
    return EF.level(rec.get("model"), rec.get("effort"), hard=hard)


def launch_argv(rec, msg, claude):
    """role_launch.launch_argv's shape, plus ExecStopPost=finish so the outcome is recorded even on a kill."""
    clone, unit, seat = rec["clone"], rec["unit"], rec["seat"]
    bounded = os.path.join(clone, "src", "RimMandrake", "Utils", "claude_bounded.sh")
    bound = int(rec["max_s"]) + GRACE_S if rec.get("max_s") else None     # None: unbounded
    path = unit_path(os.environ.get("PATH"), claude)
    soc = unit_interop()
    finish = shlex.join(stop_resolver(stop_candidates(rec, os.path.basename(os.path.abspath(__file__))),
                                      ["finish", "--unit", unit]))
    wrapup = "-+" + shlex.join(stop_resolver(stop_candidates(rec, "wrapup.py"),
                                             ["unit", "--unit", unit, "--seat", seat, "--clone", clone]))
    back = "-" + shlex.join(return_argv(rec))
    shared = rec.get("shared_start")    # a fresh run's start is the same bytes as the last one's (shared_start_plan)
    # the prompt: claude -p reads it from stdin (StandardInput=file:), never argv; a shared start reads the fixed
    # SHARED_PROMPT (prompt_file), which sends the run to its brief by $RM_BRIEF
    via_file = rec.get("prompt_file") if shared else rec.get("brief_file")
    settings = _control_settings(rec)
    if shared:      # the project CLAUDE.md, headed by its clone's path, leaves message 0 for the system prompt below
        settings = json.dumps(dict(json.loads(settings), claudeMdExcludes=[os.path.join(clone, "CLAUDE.md")]))
    cmd = [bounded, "-p"] + ([] if via_file else [msg]) + [
           "--model", _RL().launch_model(rec["model"]), *EF.effort_args(rec["model"], effort_of(rec)),
           *JT.title_args("DETACHED %s %s" % (seat, rec["item"])),
           "--output-format", "json", "--dangerously-skip-permissions",
           "--settings", settings]     # its PostToolUse hook: the stop channel (`pipe stop --write-now`)
    if rec.get("resume_session"):       # a mod's holder session (modledger.resume_plan), carried into this clone
        cmd += ["--resume", rec["resume_session"]]
    if (rec.get("env") or {}).get(AGENT_ENV):   # its role file is the system prompt: no Read of it, ~15k fewer a request
        cmd += ["--agent", rec["env"][AGENT_ENV]]
    if shared:      # named at launch: its first prompt names no item, so readers find its transcript by this id
        cmd += ["--session-id", rec["session"]]
        md = os.path.join(clone, "CLAUDE.md")
        if os.path.isfile(md):      # the same text, with no path in it: shared by every clone at the same commit
            cmd += ["--append-system-prompt-file", md]
        mcp = os.path.join(clone, ".mcp.json")
        if os.path.isfile(mcp) and (rec.get("env") or {}).get(MCP_ALL_ENV) != "1":
            # one fixed MCP set, the project's: a user server's connection race ("still connecting" in one run,
            # "failed" in the next, measured 2026-11-26) rewrote ~21,600 tokens of the shared start
            cmd += ["--strict-mcp-config", "--mcp-config", mcp]
    # the spend cap is enforced from outside: the agent is never told its spend (owner 2026-11-16, spend_watchdog.py);
    # --budget-usd 0 launches with no cap at all
    if (rec.get("env") or {}).get("RM_REPORT_CARDS") == "1":
        cmd = [sys.executable, os.path.join(clone, "src", "RimMandrake", "rimflow", "detached_helper.py"),
               "segments", "--unit", unit, "--", *cmd]
    elif rec["budget_usd"] > 0:
        import spend_watchdog
        cmd = spend_watchdog.wrap(cmd, rec["budget_usd"], python="python3")
        mine = os.path.join(clone, "src", "RimMandrake", "rimflow", "spend_watchdog.py")
        cmd[1] = mine if os.path.exists(mine) else cmd[1]     # the clone's own copy, as with claude_bounded.sh
    genv = game_env(rec.get("env"))     # a named game's own paths beat the machine's (machine_setenv skips them)
    return ["--user", "--quiet", "--collect",      # systemd-run's arguments; control.launch_unit names the unit
            # append:, never file: — file: hands every ExecStopPost the file at offset 0 and finish's line overwrote the
            # head of claude's JSON (RIMMANDRAKE_KEEP_RUN_RESULT_WHOLE_FINISH_WRITES_OVER); finish also moves its own
            # output off these files (keep_off_result), so the JSON stays whole and alone
            "-p", "StandardOutput=append:" + rec["out"], "-p", "StandardError=append:" + rec["err"],
            *(["-p", "StandardInput=file:" + via_file] if via_file else []),
            "-p", "ExecStopPost=" + finish,
            "-p", "ExecStopPost=" + wrapup,     # the census of what it left (wrapup.py), after finish recorded it
            "-p", "ExecStopPost=" + back,       # last: the pool clone goes back, bundled (return_clone)
            "-p", "WorkingDirectory=-" + clone,    # "-": a gone clone is not fatal, so ExecStopPost still runs (in /)
            "--setenv", "AGENT_SEAT=" + seat, "--setenv", "RIMFLOW_SEAT=" + seat,
            *(sum((["--setenv", "%s=%s" % kv] for kv in run_tmp.env(rec["tmp"]).items()), []) if rec.get("tmp") else []),
            "--setenv", "CLAUDE_SCOPE_UNIT=" + scope_name(seat, unit)[:-len(".scope")],
            "--setenv", "RM_ROLE_UNIT=" + unit, "--setenv", "RM_DETACHED_UNIT=" + unit,
            "--setenv", "RM_DISPATCHER_STATE=" + rec["state"],
            *sum((["--setenv", "%s=%s" % kv] for kv in sorted(genv.items())), []),
            *machine_setenv(skip=genv),
            *(["--setenv", "BASH_MAX_TIMEOUT_MS=%d" % BASH_MAX_MS] if BASH_MAX_MS else []),
            *(["--setenv", "CLAUDE_SCOPE_RUNTIME_MAX=%d" % bound, "-p", "RuntimeMaxSec=%d" % bound] if bound else []),
            # the ExecStopPost steps run inside this bound: finish's note (120 s) and publish (300 s), wrapup and the
            # return start; 30 s killed ten finishes in a week, measured 2026-11-15 (RIMMANDRAKE_COVER_FINISH_IN_TIMEOUTSTOPSEC_TEN_KILLED)
            "-p", "TimeoutStopSec=%d" % STOP_S,
            *(["--setenv", "WSL_INTEROP=" + soc] if soc else []),
            # a shared start: no git status block (origin/main moves every few minutes, and the block sat inside the
            # start: 04-shared-start.md; helpers land with ./publish) and no auto-memory (its folder path, the clone's,
            # sat in the system prompt; each clone's folder held none); RM_BRIEF names the brief the prompt sends it to
            *(["--setenv", "CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1", "--setenv", "CLAUDE_CODE_DISABLE_AUTO_MEMORY=1",
               "--setenv", "RM_BRIEF=" + rec["brief_file"]] if shared else []),
            "--setenv", "PATH=" + path, "--"] + cmd


def card_segment_evidence(clone, mod, writer, since):
    """Read the builder's recorded checkpoint and evidence in the clone that stays with the unit."""
    import modledger

    events = modledger.read(clone, mod)
    current = [e for e in events if e.get("kind") != "session.checkpoint" or
               ((not writer or e.get("writer") == writer)
                and (when := _epoch(e.get("ts"))) is not None and when >= since)]
    checkpoint = modledger.reduce(current).get("checkpoint") if writer else None
    causes = [dict(cause, subject=subject) for subject, cause in modledger.reduce(events)["causes"].items()]
    path = os.path.join(clone, "design", "concepts", mod, "version", "in_game", "early_rows.jsonl")
    rows = []
    try:
        with open(path, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
    except FileNotFoundError:
        pass
    return checkpoint, rows, causes


def card_segment_path(rec):
    return rec["out"] + ".segments.json"


def card_segment_records(rec):
    if (rec.get("env") or {}).get("RM_REPORT_CARDS") != "1" or not rec.get("out"):
        return []
    import probe_result as PR
    try:
        with open(card_segment_path(rec), encoding="utf-8") as fh:
            rows = json.load(fh)
    except FileNotFoundError:
        rows = []
    except (OSError, ValueError) as exc:
        return PR.could_not_look("builder segment receipts: %s" % exc)
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        return PR.could_not_look("builder segment receipts are malformed")
    return rows


def run_card_unit(rec, argv, *, runner=subprocess.run):
    """The body of one builder service. Its process owns any game a session claims."""
    import game_lock as GL
    import left_open_continue as LOC
    import report_cards as RC
    import role_launch as RL
    import spend_watchdog as SW

    unit, clone = rec["unit"], rec["clone"]
    state_file = rec["brief_file"] + ".state.md"
    env = dict(os.environ, RM_DRIVER_PID=str(os.getpid()), RM_CARDS_STATE=state_file)
    mod = rec["env"]["RM_CONTROL_MOD"]
    writer = rec["env"].get("RM_MODLEDGER_WRITER")
    with open(rec["brief_file"], encoding="utf-8") as fh:
        base = fh.read()
    base += ("\nSave your segment state in the file named by $RM_CARDS_STATE before requesting a reload. "
             "If this run has no mod-ledger writer and holds a game, write the same checkpoint fields "
             "as JSON in the file named by $RM_CARDS_STATE with .json appended.\n")
    stop = RC.unit_stop_check(unit)
    receipts, last_out, last_rc = [], "", 0
    remaining = rec["budget_usd"]
    seen_rows, seen_reload_notes = set(), set()
    began = time.time()

    def locks():
        return {g["game"]: g.get("generation") for g in GL.query_all(pipe=False)
                if (g.get("holder") or {}).get("pid") == os.getpid()}

    def session(*, segment, brief, game, **_):
        nonlocal last_out, last_rc, remaining
        begin = time.time()
        order = stop()
        if order and not RC._is_blind(order):
            return {}
        child_env = GL.aim_env(game, dict(env)) if game else dict(env)
        if game:
            generation = locks().get(game)
            if generation is not None:
                child_env.update({GL.GEN_ENV: str(generation), GL.GAME_ENV: game})
                names = child_env.get("WSLENV", "").split(":")
                names += [name for name in (GL.GEN_ENV, GL.GAME_ENV) if name not in names]
                child_env["WSLENV"] = ":".join(name for name in names if name)
        cmd = list(argv)
        if segment > 1:
            for option in ("--resume", "--session-id"):
                if option in cmd:
                    idx = cmd.index(option)
                    del cmd[idx:idx + 2]
        cmd, sid, resumed = SW.pin_session(cmd)
        receipt = {"session": sid, "at": begin, "resume": resumed}
        receipts.append(receipt)

        def save_receipts():
            path = card_segment_path(rec)
            with open(path + ".tmp", "w", encoding="utf-8") as fh:
                json.dump(receipts, fh)
            os.replace(path + ".tmp", path)

        save_receipts()
        if rec.get("shared_start"):
            # Preserve the shared prompt's bytes and point only this child at its segment brief.
            child_env["RM_BRIEF"] = rec["brief_file"] + ".segment-%d" % segment
            with open(child_env["RM_BRIEF"], "w", encoding="utf-8") as fh:
                fh.write(brief)
            brief = SHARED_PROMPT
        if remaining > 0:
            cmd = SW.wrap(cmd, remaining, python=sys.executable)
        # The service's RuntimeMaxSec and the scope's bound cover the subprocess.
        reply = runner(cmd, cwd=clone, env=child_env, input=brief, stdout=subprocess.PIPE, text=True)
        last_out, last_rc = reply.stdout or "", reply.returncode
        try:
            result = json.loads(last_out)
        except ValueError:
            result = None
        if not isinstance(result, dict):
            if not last_rc:
                print("Builder session returned no readable result", file=sys.stderr)
                last_rc = 1
            return {}
        receipt["session"] = result.get("session_id") or sid
        try:
            tokens = RL.run_tokens(result, rec["model"])
        except RL.UnknownModel:
            tokens = None
        tokens, dollars, _ = own_part({"resume_session": rec.get("resume_session"), "at": rec.get("at"), "unit": unit}
                                      if resumed else {}, result, tokens, result_cost(result)[0])
        receipt.update(tokens=tokens, dollars=dollars)
        save_receipts()
        if last_rc or result.get("is_error"):
            return {}
        got = read_item(clone, rec["item"])
        notes = got.get("notes") if isinstance(got, dict) else None
        # Notes have second resolution and reloading an older note would loop after an ordinary end.
        note = LOC.last_reload_note(notes, rec["item"], int(begin))
        left = LOC.last_left_open(notes, rec["item"], int(begin))
        if note and left and _epoch(left["ts"]) > _epoch(note["ts"]):
            return {}
        reload_text = str(result.get("result") or "")
        if note and (note["ts"], note["text"]) not in seen_reload_notes:
            seen_reload_notes.add((note["ts"], note["text"]))
            reload_text = note["text"]
        if not RC.wants_reload(reload_text):
            return {}
        if remaining > 0:
            if tokens is None:
                print("Cannot reload: the segment's spend could not be read", file=sys.stderr)
                last_rc = 1
                return {}
            remaining -= tokens * SW.rate(rec["model"]) / 1e6
            if remaining <= 0:
                print("Cannot reload: the unit's spend cap is reached", file=sys.stderr)
                last_rc = 1
                return {}
        checkpoint, rows, causes = card_segment_evidence(clone, mod, writer, int(began))
        if not checkpoint:
            try:
                if os.path.getmtime(state_file + ".json") >= began:
                    with open(state_file + ".json", encoding="utf-8") as fh:
                        checkpoint = json.load(fh)
            except FileNotFoundError:
                pass
        new_rows = []
        for row in rows:
            key = json.dumps(row, sort_keys=True)
            if key not in seen_rows:
                seen_rows.add(key)
                new_rows.append(row)
        return {"note": reload_text, "session_id": receipt["session"], "rows": new_rows,
                "checkpoint": checkpoint, "causes": causes}

    def stop_segment(_index, _result):
        order = stop()
        return None if RC._is_blind(order) else order

    try:
        reading = RC.run_unit_segments(unit, clone, base, session, held_game_fn=lambda: next(iter(locks()), None),
                                       stop_check_fn=stop_segment, state_file=state_file,
                                       changed_files_since=lambda sha, paths: RC.git_touched(clone, paths)(sha, "HEAD"))
    finally:
        for game in locks():
            GL.release(game)
    if reading["checkpoint_errors"]:
        print("Cannot reload: " + reading["checkpoint_errors"][0], file=sys.stderr)
        last_rc = 1
    if last_out:
        print(last_out, end="" if last_out.endswith("\n") else "\n")
    return last_rc


# A brief that names a skill's folder (skills/<name>/ or skills\<name>\, in this repo or ~/dev): most project skills are not
# registered, so a helper reads only the skills its brief names by path (owner, 2026-11-19). skills/BY_WORK.md alone is the map,
# not a skill. Boundary page: design/specs/2026-11-19-brief-skill-paths/boundary.md.
SKILL_PATH = re.compile(r"skills[/\\][A-Za-z0-9][A-Za-z0-9_.-]*[/\\]")


# The first prompt of every shared start: the same bytes every time, so it is part of what the next start reads from
# the cache. It names no path: the brief's path is in $RM_BRIEF.
SHARED_PROMPT = ("You are a detached RimMandrake helper. Your whole task (your brief, the item packet and your command "
                 "lines) is in the file whose path is in the environment variable RM_BRIEF, written for you by the "
                 "launcher on the Conductor's order. Get the path with `echo \"$RM_BRIEF\"`, read that file whole with "
                 "the Read tool (in parts if it is long), then do what it says, as if its text were typed here. The "
                 "project's CLAUDE.md is in your system prompt.\n")


def shared_start_plan(rec, root=None):
    """A fresh run's first request is made the same bytes as the last fresh run's, so the cache serves it
    (RIMMANDRAKE_SHARE_HELPER_START_ONE_STATUS_LINE_REWRITES_IT; design/specs/2026-11-26-shared-helper-start/boundary.md):
    the fixed SHARED_PROMPT, the project CLAUDE.md in the system prompt instead of under its clone's path, no git
    block, no auto-memory, the project's MCP set. A resume keeps its own start (its transcript already holds one).
    Sets shared_start, session (named at launch) and prompt_file, or shared_start_off and its why. -> None or why not."""
    if rec.get("resume_session"):
        rec["shared_start_off"] = "a resume continues its own transcript"
        return rec["shared_start_off"]
    import uuid
    rec["shared_start"], rec["session"] = True, str(uuid.uuid4())
    rec["prompt_file"] = os.path.join(runs_dir(root), rec["unit"] + ".prompt.md")
    with open(rec["prompt_file"], "w", encoding="utf-8") as fh:
        fh.write(SHARED_PROMPT)
    return None


def skill_path_warning(brief):
    """-> one WARNING line when the brief names no skill path, else None. It refuses nothing."""
    if SKILL_PATH.search(brief or ""):
        return None
    return ("WARNING: the brief names no skill path (skills/<name>/SKILL.md); the helper sees no unregistered skill. "
            "Name the paths for its kind of work from skills/BY_WORK.md")


def _guiding_prose():
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import guiding_prose
    return guiding_prose


def prose_before(brief, item):
    """-> (result or None, text). For the Conductor window or the owner, before the start: a non-empty text names the
    brief's faults with their repairs, and main() starts nothing (exit 5). Once per brief text; never raises."""
    try:
        return _guiding_prose().before_launch(brief, item)
    except Exception:  # noqa: BLE001  a check that cannot load before the start stops nothing; prose_after says so
        return None, ""


def prose_after(brief, item, res=None):
    """-> the faults of the brief's new sentences with their repairs, "" for none (Utils/guiding_prose.py; page
    design/specs/2026-11-23-guiding-prose-check/boundary.md). Run by main() after the start. It refuses nothing.
    `res`: what prose_before already read, so the reader is not asked twice."""
    try:
        return _guiding_prose().after_launch(brief, item, res)
    except Exception as e:  # noqa: BLE001  the run has started
        return "GUIDING PROSE: UNMEASURED, the check did not load (%s: %s). The run has started." % (type(e).__name__, e)


def _account_plan():
    """The account plan tool (src/RimMandrake/Utils/account_plan.py): the one definition of the gate and of a notice."""
    utils = os.path.join(REPO, "src", "RimMandrake", "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import account_plan
    return account_plan


GATE = "ACCOUNT GATE (./acct can-use)"      # the mark of this refusal: maturation_autonomy.WAIT_REFUSAL reads it


def drain_refusal(now, extra=None, resume_session=None, path=None):
    """-> why a NEW run may not start now, or None. The answer is the account plan's (`./acct can-use`,
    account_plan.launch_gate; page design/specs/2026-11-24-account-plan-one-file/boundary.md): no new run while the
    live account drains or is stopped, or while the plan's decision refuses new runs. A continuation of a live run, or
    a resume of its session, is that run finishing and goes until the account is at its line. Between the warning line
    and the line nothing is refused (account_warning). On a machine that takes its plan from another one, a notice
    that is missing or old is COULD NOT LOOK, and nothing new starts. On the deciding machine a gate that cannot answer
    refuses nothing (a broken tool must not hold every launch) and says so on stderr.
    path: a test's notice file; then only that notice is read."""
    extra = extra or {}
    carried = not extra.get("continue_new_account_gate") and bool(extra.get("continued_from") or resume_session)
    try:
        AP = _account_plan()
        if path is not None:
            why = AP.notice_refusal(AP.read_json(path), now, carried)
            return "refused: %s: %s" % (GATE, why) if why else None
        rc, text, role = AP.launch_gate(now, carried)
    except Exception as e:  # noqa: BLE001
        print("account gate: COULD NOT LOOK (%s: %s); nothing is refused" % (type(e).__name__, e), file=sys.stderr)
        return None
    if rc == AP.NO or (rc == AP.COULD_NOT_LOOK and role == "follower"):
        return "refused: %s: %s" % (GATE, text[4:] if text.startswith("NO: ") else text)
    return None


def account_warning(now, path=None):
    """-> the account's warning that a run starting now gets in its start package, or None. The actuator's fresh
    notice carries it while the live account is between its warning line and its line (account_actuator.notice_of):
    the run saves a note, publishes what is done and keeps working. An unreadable or stale notice adds nothing."""
    try:
        AP = _account_plan()
        n = AP.read_json(path or AP.notice_dir() / "notice.json")
        if not AP.fresh_record(n, now):
            return None
    except Exception:  # noqa: BLE001  a warning that cannot be read adds nothing
        return None
    w = n.get("warning")
    return w if isinstance(w, str) and w.strip() else None


def bind_run_account(model, picked, real=True, levels=None, usable=None):
    """The account this launch binds to. -> (account, alone, why): `alone` is the account when the run starts on another one
    than the live account (its unit then carries account_route.RUN_ACCOUNT), `why` the refusal. run_host.bind_account's
    rule stands for every model but one with a weekly meter of its own (Fable): that run goes to an account whose meter
    has room (account_route.for_model), with a router's pick or without one (SteveDesktop, a continuation, a resume).
    A meter that cannot be read refuses nothing. real: False for a test's fake runner, which reads no live meter."""
    import run_host
    account, why = run_host.bind_account(picked) if real or picked else (None, None)
    if not real:
        return account, None, why
    try:
        _account_plan()         # puts Utils on the path
        import account_route as AR
        levels = AR.levels_for(model) if levels is None else levels
        live = account or (run_host.bind_account(None)[0] if levels else None)
        got = AR.for_model(model, live, levels, prefer=picked, usable=usable or AR.usable) if live else None
    except Exception as e:  # noqa: BLE001
        print("the model's own weekly meter: COULD NOT LOOK (%s: %s); it refuses nothing" % (type(e).__name__, e),
              file=sys.stderr)
        got = None
    if got is None:
        return account, None, why
    if got["refused"]:
        return None, None, got["refused"]
    return got["account"], got["account"] if got["account"] != live else None, None


def run_account_env(env, alone):
    """-> the run's env naming the account it alone starts on; the name an earlier run carried is dropped."""
    _account_plan()         # puts Utils on the path
    from account_route import RUN_ACCOUNT
    env = {k: v for k, v in env.items() if k != RUN_ACCOUNT}
    return dict(env, **{RUN_ACCOUNT: alone}) if alone else env


def own_meter(model):
    """True when a Claude account has a weekly meter of `model`'s own, so the launch may bind an account that is not the
    host's login. An unread meter is False: the login rule stands."""
    try:
        _account_plan()
        import account_route as AR
        return AR.levels_for(model) is not None
    except Exception:  # noqa: BLE001
        return False


def card_refusal(item, brief, events_dir=None):
    """-> None, or the text naming what a brief on a by-card item lacks: a picked option's description verbatim. The launch
    no longer refuses on it (card_repair adds the text);
    (RIMMANDRAKE_RECORD_CARD_OPTION_TEXT_LABEL_LOST_THE_ART: "needs bigger art" was retold from memory as "check if the
    sprite is blurry", and no art was made). Whitespace and quote style aside, the description must be in the brief."""
    import card_capture
    cards = card_capture.item_cards(item, events_dir=events_dir or os.path.join(REPO, EVENTS_REL))
    missing = card_capture.brief_missing(brief, cards)
    if not missing:
        return None
    return ("refused: %s was decided by card, and the brief does not carry the picked option's description verbatim:\n%s\n"
            "Smallest fix: paste it into the brief, word for word (e.g. under \"What the card said\"); the card's whole "
            "text: python3 src/RimMandrake/rimflow/card_capture.py show %s"
            % (item, "\n".join("  \u00ab%s\u00bb" % d for d in missing), item))


def card_repair(item, brief, events_dir=None):
    """-> (brief, added): the brief with "## What the card said" and each of the item's cards (as a launched agent may
    read them) appended when a picked option's description is not in it, else unchanged. The launch adds the card's
    words itself and never refuses for their lack, for every caller, a hand launch included (owner 2026-11-20: "The
    system should not be refusing needed items."; RIMMANDRAKE_STOP_GATES_DEMANDING_OWNER_WORDS_HE_ALREADY_SPOKE).
    A card store that cannot be read leaves the brief as it was: the launch goes on."""
    try:
        import card_capture as CC
        cards = CC.item_cards(item, events_dir=events_dir or os.path.join(REPO, EVENTS_REL))
        if not CC.brief_missing(brief, cards):
            return brief, False
        return ("%s\n\n%s\n\nThe owner decided this item by card; its whole text, word for word:\n\n%s\n" % (
            brief.rstrip("\n"), CC.HEADING, "\n\n".join(CC.flatten(c, brief=True) for c in cards))), True
    except Exception as e:  # noqa: BLE001
        print("launch: %s: the card text could not be read (%s: %s); the brief goes as written"
              % (item, type(e).__name__, e), file=sys.stderr)
        return brief, False


def card_footer(item, events_dir=None):
    """-> the footer lines naming each consequence the item's cards state ("needs X"): work owed at close. "" if none."""
    import card_capture
    owed = []
    for c in card_capture.item_cards(item, events_dir=events_dir or os.path.join(REPO, EVENTS_REL)):
        owed += [x for x in card_capture.consequences(c) if x not in owed]
    if not owed:
        return ""
    return ("- This item was decided by card, and the picked option states work owed: %s. Each is yours to do or to file;"
            " your close's --why must name where each was done or filed (`rimflow close` refuses otherwise).\n"
            % "; ".join(owed))


def command_lines(item, seat):
    """-> the run's command lines (brief_commands.filled). A launch never fails on them: what raised is said in the text."""
    try:
        import brief_commands
        return brief_commands.filled(item, seat)["text"]
    except Exception as e:  # noqa: BLE001
        return ("- could not look: the command lines of this run could not be made (%s: %s): run "
                "`python3 src/RimMandrake/rimflow/cli.py --help`\n" % (type(e).__name__, e))


def mark_fresh(rec, brief, session=None, root=None):
    """Return the fresh-start role and leave it on the record's env so a resume or continuation gets no history.
    With a session, read the role from its earlier runs on this item if the brief and env do not say it.
    A role that cannot be read marks nothing and is said."""
    try:
        import item_packet
        role = item_packet.role_of(brief, rec.get("env"))
        for r in session_records(session, root) if session and not role else ():
            if r.get("item") != rec.get("item") or role:
                continue
            first = ""
            if r.get("brief_src") and os.path.isfile(r["brief_src"]):
                with open(r["brief_src"], encoding="utf-8", errors="replace") as fh:
                    first = fh.read()
            role = item_packet.role_of(first, r.get("env"))
        if role:
            rec["env"] = dict(rec.get("env") or {}, **{item_packet.ROLE_ENV: role})
        return role
    except Exception as e:  # noqa: BLE001
        print("launch: the fresh-start role could not be read (%s: %s)" % (type(e).__name__, e), file=sys.stderr)


def item_history(brief, item, clone, env=None):
    """-> the item packet (item_packet.packet) of this run, or one line for a role that starts fresh (blind judge, fresh reader,
    examiner, challenger, coverage judge): no history for it. A launch never fails on it: what raised is said in the text.
    Page design/specs/2026-11-23-item-packet/boundary.md."""
    try:
        import item_packet
        role = item_packet.role_of(brief, env)
        if role:
            return "\n\n---\nYou start fresh (%s): this brief holds no history of the item.\n" % role
        return "\n\n---\n" + item_packet.packet(item, item_packet.gather(item, clone))["text"]
    except Exception as e:  # noqa: BLE001
        return ("\n\n---\nITEM PACKET of %s: could not look (%s: %s): run "
                "`python3 src/RimMandrake/rimflow/cli.py show %s`\n" % (item, type(e).__name__, e, item))


def direct_item(clone, item):
    """-> the one line of `item` when the clone's ledger filed it as a direct line (model.DIRECT_KIND), else None. Read
    from the `file` events in the shards that name it (local_shards), so a dispatcher's launch of an open line and the
    Conductor's `launch --direct` take the same short path. Never raises: a shard that cannot be read is skipped."""
    import model as LM
    for rel in local_shards(item, clone):
        try:
            with open(os.path.join(clone, rel), encoding="utf-8", errors="replace") as fh:
                for ln in fh:
                    if item not in ln or '"file"' not in ln:
                        continue
                    try:
                        ev = json.loads(ln)
                    except ValueError:
                        continue
                    if (isinstance(ev, dict) and ev.get("event") == "file" and ev.get("id") == item
                            and ev.get("kind") == LM.DIRECT_KIND):
                        return str(ev.get("title") or item)
        except OSError:
            continue
    return None


def _truestore():
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import truestore
    return truestore


def truestore_text(brief, item, clone, title="", env=None):
    """-> the Truestore pages of this job's subject, for the run to read first (Utils/truestore.py; page
    design/specs/2026-12-23-truestore-in-use/boundary.md), "" for none and for a role that starts fresh. A launch never
    fails on it: what raised is said in the text."""
    try:
        import item_packet
        if item_packet.role_of(brief, env):
            return ""
        return _truestore().brief_text(item, title, brief, clone)
    except Exception as e:  # noqa: BLE001
        return "\n\n---\nTRUESTORE PAGES: could not look (%s: %s): read design/truestore/INDEX.md\n" % (type(e).__name__, e)


def direct_message(brief, item, seat, clone, max_s=None, machine_text=""):
    """-> the whole text a run on a direct line is given: the brief, DIRECT_FOOTER, its cards' owed work. No item history
    and no command lines: its one command is the close in the footer (owner 2026-12-05, 1:45 PM: a record kept at open
    and close only)."""
    from steering_numbers import BRIEF_POINTER
    bound = ("Wall-time bound: %d s" % max_s) if max_s else "no wall-time bound"
    return (brief.rstrip() + BRIEF_POINTER + truestore_text(brief, item, clone, direct_item(clone, item) or "")
            + DIRECT_FOOTER.format(clone=clone, item=item, seat=seat, bound_text=bound)
            + slim_line(clone) + machine_text + card_footer(item))


def brief_message(brief, item, seat, clone, max_s=None, env=None, machine_text=""):
    """-> the whole text a detached run is given: the brief, the item's history (item_history: item_packet), the footer, its
    cards' owed work, its command lines."""
    from steering_numbers import BRIEF_POINTER
    return (brief.rstrip() + BRIEF_POINTER + truestore_text(brief, item, clone, env=env) + item_history(brief, item, clone, env)
            + FOOTER.format(clone=clone, item=item, seat=seat,
                            bound_text=("Wall-time bound: %d s" % max_s) if max_s else "no wall-time bound")
            + slim_line(clone) + machine_text + card_footer(item) + command_lines(item, seat))


SLIM_LINE = """- This clone is slim: it holds every file but media (%s). git still lists them; the disk holds none. When your
  work reads one, run `python3 src/RimMandrake/Utils/scratch_clone.py shape . --media <folder>...`: it brings those
  folders' media alone. `shape . --full` writes all 6 GB: only for work on every mod. A missing media file here is no finding. ./publish checks a full checkout either way.
"""


def is_slim(clone):
    """scratch_clone.is_slim, the one reading of a clone's shape."""
    utils = os.path.join(REPO, "src", "RimMandrake", "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import scratch_clone
    return scratch_clone.is_slim(clone)


def slim_line(clone):
    """-> SLIM_LINE when `clone` is slim (scratch_clone.is_slim), else "": a run must never read a left-out file as gone."""
    try:
        if not is_slim(clone):          # is_slim puts scratch_clone on the path
            return ""
        import scratch_clone
        return SLIM_LINE % ", ".join(scratch_clone.SLIM_MEDIA)
    except Exception as e:  # noqa: BLE001  the line is a courtesy: a failure to read the shape says so and never blocks a launch
        return "- This clone's shape could not be read (%s: %s); a media file missing here may be left out, not gone.\n" % (
            type(e).__name__, e)


# budget: danger=a hung launch check holds the launch; never reached in the 14 days to 2026-11-24; no record of its run
def launch_check_refusal(item_text, cwd, runner=subprocess.run, timeout_s=120):
    """-> (refusal text or None, notes): the item's `## launch-checks` block run in the run's clone before the unit starts
    (GATE_FIRST, RIMMANDRAKE_RUN_LAUNCH_CHECKS_FIVE_STEWARDS_HIT_GATES). notes: one "launch check did not run: ..." line
    per check that could not run; those never refuse."""
    import launch_checks as LC
    res = LC.run(LC.parse(item_text), cwd, timeout_s=timeout_s, runner=runner)
    notes = ["launch check did not run: " + d for d in res["did_not_run"]]
    if res["ok"]:
        return None, notes
    out = ["refused: launch check: %d of the item's declared checks refuse this launch (%d ms)"
           % (len(res["refusals"]), res["ms"])]
    for r in res["refusals"]:
        out += ["- %s" % r["check"], "  evidence: %s" % r["evidence"].replace("\n", "\n    "),
                "  would pass: %s" % r["would_pass"], "  smallest fix: %s" % r["smallest_fix"]]
    return "\n".join(out + notes), notes


def item_text(clone, item):
    """-> the item's live prose as the run's clone holds it, then the `spec` of each event that filed it (a program's
    filer writes its `## launch-checks` block there: spawn --spec). "" when neither exists: no launch checks."""
    out = []
    try:
        with open(os.path.join(clone, "infrastructure", "state", "items", item + ".md"), encoding="utf-8") as fh:
            out.append(fh.read())
    except OSError:
        pass
    for rel in local_shards(item, clone):
        try:
            with open(os.path.join(clone, rel), encoding="utf-8", errors="replace") as fh:
                for ln in fh:
                    if item not in ln:
                        continue
                    try:
                        ev = json.loads(ln)
                    except ValueError:
                        continue
                    if (isinstance(ev, dict) and ev.get("spec") and item in filed_ids([ln])
                            and item in (ev.get("id"), ev.get("name"))):
                        out.append(str(ev["spec"]))
        except OSError:
            continue
    return "\n".join(out)


def parse_max_s(v):
    """None, 0, "", "none", "0" -> None (unbounded); else whole seconds (ValueError on junk)."""
    if v is None or str(v).strip().lower() in ("", "none", "0", "infinity", "unbounded"):
        return None
    return int(v)


class _NoShadow(object):
    """ticket_preflight could not be imported: every check below runs exactly as before."""

    def __init__(self, why):
        self.why, self.run_id = why, None

    def run(self, **kw):
        return self

    def gate(self, gid, fn, *a, **kw):
        kw.pop("judge", None)
        return fn(*a, **kw)

    def finish(self):
        return "preflight did not run (%s); the launch carries on" % self.why


def _refusal(res):
    """A launch gate's answer (None, or refusal text) as an observation."""
    return ("FAIL", str(res)) if res else ("PASS", "")


def launch(seat, item, brief, model, max_s, budget, now=None, runner=subprocess.run, known=None, clone=None, sleep=time.sleep,
           events_dir=None, skip_launch_checks=None, env=None, resume_session=None, projects=None, extra=None, admit=None):
    """-> (exit code, text). extra: fields the run's record carries from creation (`continue_on_cap`, a
    continuation's chain: left_open_continue.py). admit(item) -> a refusal or None, read under work_bundle.admit_lock
    just before the record is written (main passes work_bundle.hand_admit for a hand launch: boundary
    design/specs/2026-11-24-work-bundles/boundary.md, a-hand-launch-and-a-bundle-never-take-one-ticket). Refuses an unknown item, one not filed on origin/main, a bad model or seat, an empty brief, and
    (a by-card brief missing its card's words is completed by card_repair, never refused)
    a clone another run still holds (after waiting for one that is being given back).
    The ticket preflight runs here and refuses nothing (RIMMANDRAKE_BACKTEST_PREFLIGHT_OVER_REAL_PAST_TICKETS): its new
    checks in the run's clone once there is one, and this door's own checks observed in place; its lines end the text.
    The stop is the run's own claim or start (design/specs/2026-11-26-preflight-stops-at-pickup/boundary.md): no agent
    is here yet to repair the ticket."""
    try:
        import ticket_preflight
        pf = ticket_preflight.Shadow("helper_launch", item, seat,      # a test's fake runner records nothing real
                                     runs_path=None if runner is subprocess.run else os.devnull)
    except Exception as e:  # noqa: BLE001  a preflight that cannot load never stops a launch
        pf = _NoShadow("%s: %s" % (type(e).__name__, e))
    code, text = 1, ""
    # the game it names is kept for this attempt first, before any other step of the launch (18 s of ledger read,
    # origin gate and clone hold came before it: a testq job took Steve2 inside them, 9:50:41 AM PST 2026-12-14)
    kept, keep_notes = None, []
    if runner is subprocess.run:    # a test's fake runner never writes a live game's keep (keep_chosen_game's own test)
        env, kept = keep_chosen_game(env, item, keep_notes)
    try:
        code, text = _launch(seat, item, brief, model, max_s, budget, now, runner, known, clone, sleep, events_dir,
                             skip_launch_checks, pf, env, resume=(resume_session, projects), extra=extra, admit=admit)
    finally:
        if kept and code != 0:      # no run will take it: the game is free again at once
            kept["unkeep"]()
        try:
            tail = pf.finish()
        except Exception as e:  # noqa: BLE001
            tail = "preflight did not run (%s: %s); the launch carries on" % (type(e).__name__, e)
    text = "\n".join([text] + keep_notes) if keep_notes else text
    # a refusal's text stays exactly the gate's own (its line is still in runs.jsonl); a launch shows the preflight's lines
    text = (text + "\n" + tail) if tail and code == 0 else text
    warn = skill_path_warning(brief) if code == 0 else None     # last, so it is the line a launcher's eye lands on
    return code, (text + "\n" + warn) if warn else text


OWN_LAUNCH = launch     # a test's stand-in for launch() starts nothing: main() then checks and records no brief


def _RL():
    import role_launch
    return role_launch


NOT_FILED = "refused: %s is not a ledger item; file it first (rimflow namecheck, then file)"


def _launch(seat, item, brief, model, max_s, budget, now, runner, known, clone, sleep, events_dir, skip_launch_checks, pf,
            env=None, resume=(None, None), extra=None, admit=None):
    now = now or time.time()
    bad = pf.gate("I1", lambda: None if seat in SEATS else "refused: seat %r is not one of %s" % (seat, ", ".join(SEATS)),
                  judge=_refusal)
    if bad:
        return 2, bad
    RL = _RL()
    model = RL.tier(model)   # a full model id is a fault of form: repaired here, never refused

    def h4():
        if model not in RL.TIERS:
            return "refused: model %r is not one of %s" % (model, ", ".join(RL.TIERS))
        try:
            RL.launch_model(model)
        except RL.UnknownModel as e:
            return "refused: %s" % e
        return None
    bad = pf.gate("H4", h4, judge=_refusal)
    if bad:
        return 2, bad
    if not (brief or "").strip():
        return 2, "refused: empty brief"
    brief, carded = card_repair(item, brief, events_dir)     # a by-card brief carries the card's words: added, never refused
    pf.gate("I3", lambda: None, judge=_refusal)
    max_s = parse_max_s(max_s)
    if max_s is not None and max_s < MIN_MAX_S:
        return 2, "refused: --max-s %d is under %d (use none for no limit)" % (max_s, MIN_MAX_S)
    if known is None:
        import helper_checkpoint as HC
        known = HC.known_items()
    if not known:
        return 2, "refused: the ledger read 0 items (blind instrument), cannot check %s" % item
    if item not in known and origin_check(item, runner=runner, seat=seat):   # origin/main holds what this clone lacks
        return 2, NOT_FILED % item
    if runner is subprocess.run:    # a test's fake runner never reads the live switching notice
        draining = drain_refusal(now, extra, resume[0])
        if draining:
            return 2, draining
    unpublished = pf.gate("I6", origin_gate, item, runner=runner, seat=seat, judge=_refusal)    # before a clone or a unit
    if unpublished:
        return 2, unpublished
    notes = []
    if clone and not clone_can_start(clone):    # RIMMANDRAKE_GUARD_HELPER_LAUNCH_ON_MISSING_CLONE_TWO_RUNS_DIED_UNSTARTED
        notes.append("NOTE (form, repaired): --clone %s is missing or has no claude_bounded.sh (the pool took it back); "
                     "this launch took a pool clone for %s instead, as a launch without --clone does." % (clone, item))
        clone = None
    dest = clone or clone_dest(item + ".det", clone_full(item, env))
    if resume[0] and not (clone and (extra or {}).get("crash_resume_of")):      # a crashed run's work stands in its clone
        fresh = resume_fresh_clone(item, dest, runner, now)
        if fresh:       # the clone a finished run still holds may vanish under a resume: the resume takes its own
            dest, clone = fresh, None
    held = hold_until_returned(dest, runner, sleep, now, kept_ok=bool(clone), notes=notes)
    if held:
        return 2, held
    with clone_lock(dest):
        code, text = _launch_locked(seat, item, brief, model, max_s, budget, now, runner, clone, dest, skip_launch_checks,
                                    pf, env, resume=resume, extra=extra, admit=admit)
    return code, "\n".join([text] + notes) if notes else text


def keep_chosen_game(env, item, notes, gl=None):
    """A launch that names a game (RM_GAME_INSTANCE: the Dispatch step's choice, a walk look's, a hand launch's) keeps
    it for this launch attempt first of all its steps (launch), so no other taker wins it before the run's first take
    (driver_lock.keep_for_run; RIMMANDRAKE_THE_GAME_THE_DISPATCH_STEP_CHOSE_FOR_A_RUN: Steve2 was taken 9 s after this
    launch began, and the run found no game). The attempt (RM_ATTEMPT_ID) is set in env so the unit carries it.
    -> (env, {game, attempt, unkeep} or None). A keep that cannot be written is a note; the launch goes on."""
    game = ((env or {}).get("RM_GAME_INSTANCE") or "").strip()
    if not game:
        return env, None
    if gl is None:
        import game_lock as gl
    env = dict(env)
    attempt = env.setdefault("RM_ATTEMPT_ID", uuid.uuid4().hex)
    import driver_lock
    purpose = "%s (%s)" % (item, env.get("RM_CONTROL_MOD") or "hand launch")
    r = gl.keep(game, attempt, purpose, mod=env.get("RM_CONTROL_MOD"), keeper=driver_lock._fence_identity())
    if not r["ok"]:
        notes.append("NOTE: the game %s is not kept for this run: %s" % (game, r["line"]))
        return env, None
    return env, {"game": game, "attempt": attempt, "unkeep": lambda: gl.unkeep(game, attempt)}


def control_spec(rec, unit, item, model, seat):
    """-> the spec control admits the run by (control.admit, the start check): its mod (RM_CONTROL_MOD), stage, the
    kind of work it says it is (RM_CONTROL_WORK: art, design or pipeline pass the one-mod rule), the mods whose game
    work a hand launch's ticket is (the record's game_mods, hand_game_mods) and the game it drives. Pure."""
    cenv = rec.get("env") or {}
    spec = {"family": "detached", "unit": unit, "item": item, "model": model, "mod": cenv.get("RM_CONTROL_MOD"),
            "stage": cenv.get("RM_CONTROL_STAGE"), "extra_units": [scope_name(seat, unit)],
            # the game it drives (`pipe off game:a` keeps every run off ArchBig)
            "game": run_game(item, cenv)}
    if cenv.get("RM_CONTROL_WORK"):
        spec["work"] = cenv["RM_CONTROL_WORK"]
    if cenv.get("RM_CONTROL_ROLE"):
        spec["role"] = cenv["RM_CONTROL_ROLE"]
    if cenv.get("RM_REPORT_CARDS") == "1":
        spec["report_cards"] = True
    if rec.get("game_mods"):
        spec["mods"] = list(rec["game_mods"])
    if rec.get("despite_off"):          # the Conductor's pass of `all` off: control admits it by its own act
        spec["despite_off"] = rec["despite_off"]
    if rec.get("ordered_fix"):          # an ordered fix passes its mods' control off: control admits it by its own act
        spec["ordered_fix"] = rec["ordered_fix"]
    elif rec.get("launch_order"):       # the hand launch is the order, for the gates inside the run only (gate_order)
        spec["launch_order"] = rec["launch_order"]
    return spec


def stop_hold_canary_refusal(clone):
    """Run the Claude Stop hold start canary in `clone` (design section 11.2). -> refusal string on failure, else None."""
    import stop_hold
    res = stop_hold.start_canary("claude", clone)
    if not res.get("ok"):
        return "refused: Claude Stop hold start canary failed (%s): %s" % (res.get("cause"), res.get("why"))
    return None


def clone_can_start(clone):
    """True when a unit can start in `clone`: the directory holds the claude_bounded.sh the unit's argv runs."""
    return os.path.isfile(os.path.join(clone, "src", "RimMandrake", "Utils", "claude_bounded.sh"))


def router_claim_refusal(item, env):
    import codex_lane
    import start_check as SC

    route = (env or {}).get(SC.ROUTE_ENV) or os.environ.get(SC.ROUTE_ENV)
    if route == "%s: codex" % item:
        return None
    return codex_lane.claim_refusal(item)


def _launch_locked(seat, item, brief, model, max_s, budget, now, runner, clone, dest, skip_launch_checks=None, pf=None,
                   env=None, resume=(None, None), extra=None, admit=None):
    resume_session, projects = resume
    pf = pf or _NoShadow("no preflight handed in")
    held = clone_holders(dest, runner, now, kept_ok=bool(clone))     # again, under the lock: no waiting now
    if held:
        return 2, "refused: clone %s was taken while this launch waited: %s" % (dest, " | ".join(h[2] for h in held))
    twin = item_held(item, remote_only=True, runner=runner, now=now)    # a run on a host holds no clone here
    if twin:
        return 2, twin
    claim = router_claim_refusal(item, env) if runner is subprocess.run else None
    if claim:
        return 2, "REFUSED: " + claim
    clone_timing = {}
    if clone:
        how = "given " + clone
    else:
        t_clone, full_clone = time.monotonic(), clone_full(item, env)
        try:
            clone, how = take_clone(item, runner=runner, name=os.path.basename(dest), full=full_clone)
        except Exception as e:  # noqa: BLE001
            return 1, "clone failed: %s" % e
        # the seconds of the clone's making and its shape, kept on the record (run_speed.py reads them)
        clone_timing = {"clone_s": round(time.monotonic() - t_clone, 2), "clone_kind": "mod" if full_clone else "helper"}
        back = continuation_restore(item, extra, resume_session, dest, clone)
        if back:
            how += "; " + back
    notes = []
    if runner is subprocess.run:    # the ticket's new checks, against the copy this run's clone holds (spec 6.2)
        pf.run(root=clone)
    if not skip_launch_checks:      # the item's declared checks, in the clone the run will use (GATE_FIRST)
        # observed as F14: the `## launch-checks` block, whose must-fail line is spec group F's added check (2026-11-15)
        refused, notes = pf.gate("F14", launch_check_refusal, item_text(clone, item), clone,
                                 judge=lambda r: _refusal(r[0]))
        if refused:
            return 2, refused + "\n(the Conductor's bypass: --skip-launch-checks \"<why>\")"
    env = env or {}
    picked = env.get("RM_PICKED_ACCOUNT") or os.environ.get("RM_PICKED_ACCOUNT")
    account, alone, why = bind_run_account(model, picked, real=runner is subprocess.run)
    env = run_account_env(env, alone)
    if why:
        return 2, "REFUSED: " + why
    root = state_dir()
    rec = {"account": account, "attempt": env.get("RM_ATTEMPT_ID") or uuid.uuid4().hex,
           "seat": seat, "item": item, "clone": clone, "model": model, "max_s": max_s,
           "budget_usd": float(budget), "at": now, "state": root, "status": "launching", "clone_how": how,
           "ran_on": socket.gethostname()}      # the machine that runs it (run_speed.py names each row's host from this)
    rec.update(clone_timing)
    rec.update({k: v for k, v in (extra or {}).items() if k not in rec})
    if not rec.get("direct"):       # a dispatcher's launch of an open direct line takes the same short path
        line = direct_item(clone, item)
        if line:
            rec["direct"] = line
    if parent_of(os.environ):        # launched from inside another detached run: it reports to that run (run_wakes)
        rec["parent_unit"] = parent_of(os.environ)
    rec["effort"] = effort_of(rec)      # the record keeps the effort its command states
    if skip_launch_checks:
        rec["launch_checks_skipped"] = skip_launch_checks
    if env:
        rec["env"] = dict(env)
        brief = agent_repair(rec, clone, brief)
    mark_fresh(rec, brief, resume_session, root)
    if resume_session:
        moved = carry_session(resume_session, clone, projects)
        if not moved:
            return 2, ("REFUSED: session %s has no transcript under %s; the holder starts from the packet instead "
                       "(drop --resume)" % (resume_session, projects or PROJECTS))
        rec["resume_session"] = resume_session
        rec["resume_transcript"] = moved
    if notes:
        rec["launch_checks_did_not_run"] = notes
    if getattr(pf, "run_id", None):
        rec["preflight_run"] = pf.run_id
    if admit is None:
        unit = reserve_record(rec, root)    # a name no other run's record holds; never overwrites one
    else:       # the check and the record under one lock: a bundle cannot take the ticket between them
        import work_bundle as WB
        lk = WB.admit_lock()
        try:
            refused = admit(item)
            if refused:
                return 2, refused
            unit = reserve_record(rec, root)
        finally:
            lk.close()
    try:    # past its record a launch never leaves it `launching` unasked (raised_launch)
        try:    # the brief as given, so a run a fleet stop killed can be relaunched without its transcript (stop_resume)
            rec["brief_src"] = os.path.join(runs_dir(root), unit + ".brief.src.md")
            with open(rec["brief_src"], "w", encoding="utf-8") as fh:
                fh.write(brief)
            write_record(rec, root)
        except OSError:
            rec.pop("brief_src", None)
        mtext = ""
        if runner is subprocess.run:        # a test's fake runner makes no ssh call; the route check runs once per launch
            import machine_route as MR      # RIMMANDRAKE_GIVE_STEVEDESKTOP_WORKERS_THE_ROUTE_TO_ARCHMAGI
            routed = MR.launch_text(MR.this_machine(), now=now)
            mtext = routed["text"]
            if routed["printed"]:
                print(routed["printed"])
            if routed["answer"] and routed["answer"] != MR.OPEN:
                rec["route_check"] = {"answer": routed["answer"], "log": routed["log"]}
        msg = (direct_message(brief, item, seat, clone, max_s, machine_text=mtext) if rec.get("direct")
               else brief_message(brief, item, seat, clone, max_s, rec.get("env"), machine_text=mtext))
        if runner is subprocess.run:        # a test's fake runner never reads the live switching notice
            warned = None if alone else account_warning(now)
            if warned:                      # the live account is in its warning zone: this run starts warned
                msg += "\n\n---\n" + warned + "\n"
        if runner is subprocess.run:        # its own TMPDIR, deleted by run_tmp.sweep when the unit is gone
            rec["tmp"] = run_tmp.prepare(unit)
            write_record(rec, root)
        # every brief, of any length, goes in by file on stdin: a phrase of it in a wrapper's argv let the run's own
        # `pgrep -f <phrase>` match spend_watchdog.py and kill it (RIMMANDRAKE_STOP_KILLING_WORKING_JUDGE_AT_FORTY_FIVE_MIN)
        rec["brief_file"] = os.path.join(runs_dir(root), unit + ".brief.md")
        with open(rec["brief_file"], "w", encoding="utf-8") as fh:
            fh.write(msg)
        shared_start_plan(rec, root)
        write_record(rec, root)
        import control as C     # the one admission point (control.py): a switch, his hold or a duplicate refuses here
        import stop_hold as SH
        argv = launch_argv(rec, msg, claude_bin())
        SH.check_no_claude_bare(argv)
        if runner is subprocess.run:
            bad_canary = stop_hold_canary_refusal(clone)
            if bad_canary:
                rec["status"] = "refused"
                rec["why"] = bad_canary
                write_record(rec, root)
                return 2, "REFUSED %s: %s" % (unit, bad_canary)
        cspec = control_spec(rec, unit, item, model, seat)
        try:
            r = C.launch_unit(argv, cspec, runner=runner, clone=rec.get("clone"),
                              # budget: danger=a hung launch holds its caller; longest=1.3s (admission to start of 1057 runs,
                              # budget: control.db)
                              capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        except OSError as e:                # it never ran (E2BIG, ENOENT): no unit can exist, nothing to ask systemd
            rec["status"] = "launch_failed"
            rec["why"] = "systemd-run could not be started: %s" % e
            write_record(rec, root)
            return 1, "LAUNCH FAILED %s: %s" % (unit, rec["why"])
        except subprocess.SubprocessError as e:
            # systemd-run did not answer (2026-11-16: the launch raised and its record stayed "launching" with no unit,
            # holding the clone; the next two launches were refused on it). Ask systemd.
            import role_launch as RL
            st = RL.unit_state(unit, runner=runner)
            if st in DEAD_STATES:
                try:    # no unit now: make sure a start still queued in systemd never runs behind a launch_failed record
                    # budget: danger=a hung systemctl stop holds the launch; ends no work: the stop is best
                    # budget: effort, the record already reads launch_failed
                    runner(["systemctl", "--user", "stop", "--no-block", unit], capture_output=True, text=True, timeout=30,
                           stdin=subprocess.DEVNULL)
                except (subprocess.SubprocessError, OSError):
                    pass
                rec["status"] = "launch_failed"
                rec["why"] = "systemd-run did not answer (%s); systemd reads the unit %s" % (type(e).__name__, st)
                write_record(rec, root)
                return 1, "LAUNCH FAILED %s: %s" % (unit, rec["why"])
            if st == "unknown":
                return 1, ("LAUNCH UNCONFIRMED %s: systemd-run did not answer (%s) and systemd cannot be read; the record "
                           "stays 'launching' (`detached_helper.py status` resolves it)" % (unit, type(e).__name__))
            r = subprocess.CompletedProcess([], 0, "", "")      # the unit is up after all: recorded running below
        if getattr(r, "refused", False):    # control refused it: nothing ran, nothing is charged, no failed-launch alarm
            rec["status"] = "refused"
            rec["why"] = r.why
            write_record(rec, root)
            return 2, "REFUSED %s by control: %s" % (unit, r.why)
        if r.returncode:
            rec["status"] = "launch_failed"
            rec["why"] = ((r.stdout or "") + (r.stderr or "")).strip()
            write_record(rec, root)
            return 1, "LAUNCH FAILED %s: %s" % (unit, rec["why"])
        now_rec = read_record(unit, root) or {}
        if now_rec.get("status") not in (None, "launching"):
            # a helper that ended at once was recorded by its finish step before this line: never `running` over it
            # (RIMMANDRAKE_KEEP_FINISHED_RECORD_LAUNCH_WROTE_RUNNING)
            rec = now_rec
        else:
            rec["status"] = "running"
            write_record(rec, root)
        if runner is subprocess.run:    # a test's fake runner started no unit
            game_kept_by_unit(rec, unit)
        if rec.get("despite_load"):
            load_warn = record_despite_load_note(rec, unit, clone, root, runner)
            if load_warn:
                notes.append(load_warn)
        _journal_detached_start(rec, unit, now)
        return 0, ("DETACHED %s\n  item %s, model %s, bound %s, $%g\n  clone %s (%s)\n  record %s\n"
                   "  it ends with a note on %s and a line in the Conductor log; `detached_helper.py status` lists runs%s"
                   % (unit, item, model, ("%d s" % max_s) if max_s else "none", budget, clone, how, record_path(unit, root), item,
                      "".join("\n  " + n for n in notes + (["launch checks skipped: " + skip_launch_checks]
                                                           if skip_launch_checks else []))))
    except Exception as e:  # noqa: BLE001
        return raised_launch(rec, unit, root, runner, e)


def game_kept_by_unit(rec, unit, gl=None):
    """The started unit now carries the keep of its game (keep_chosen_game): from here the keep lives while the unit
    does, not while this launcher does. Never raises."""
    env = rec.get("env") or {}
    game, attempt = (env.get("RM_GAME_INSTANCE") or "").strip(), env.get("RM_ATTEMPT_ID")
    if not (game and attempt):
        return None
    try:
        if gl is None:
            import game_lock as gl
        kept = gl.reservation(game)
        if not kept or kept.get("attempt") != attempt:
            return None         # never kept, or the run took it already
        return gl.keep(game, attempt, kept.get("purpose"), mod=kept.get("mod"), unit=unit)
    except Exception:  # noqa: BLE001
        return None


def _clean_why(value):
    if value is None:
        return None
    text = " ".join(str(value).split()).strip()
    return text if text else None


def _journal_detached_start(rec, unit, now, machine=None):
    """Record a detached Claude launch in route_journal. Never raises or stops a launch."""
    try:
        import route_journal as RJ
        env = rec.get("env") or {}
        if machine is None:
            try:
                from whole_jobs import local_host
                machine = local_host()
            except Exception:  # noqa: BLE001
                machine = "Archmagi"
        by_prog = rec.get("by_program")
        if env.get("RM_WORK_KIND"):
            kind = env["RM_WORK_KIND"]
        elif rec.get("direct"):
            kind = "direct"
        elif by_prog or rec.get("continued_from") or env.get("RM_CONTROL_WORK"):
            kind = env.get("RM_CONTROL_WORK") or "build"
        else:
            kind = "hand_launch"
        why = _clean_why(rec.get("why_chosen"))
        if not why:
            if rec.get("continued_from"):
                why = "continuation from %s" % rec["continued_from"]
            elif by_prog:
                why = "program launch (%s)" % by_prog
            elif rec.get("direct"):
                why = "direct line launch"
            else:
                why = "hand launch by Conductor"
        step = rec.get("climb_step") if rec.get("climb_step") is not None else (1 if rec.get("continued_from") else 0)
        RJ.safe_record_start(
            job=rec.get("item"),
            kind=kind,
            machine=machine,
            harness="claude",
            provider="claude",
            model=rec.get("model"),
            effort=rec.get("effort"),
            account=rec.get("account"),
            unit=unit,
            why_chosen=why,
            climb_step=step,
            launch_source="detached_helper",
            now=rec.get("at") or now,
        )
    except Exception as exc:  # noqa: BLE001
        print("route_journal: detached start failed for %s: %s" % (unit, exc), file=sys.stderr)


def _journal_detached_end(rec, unit, st, got, refused, left_open, capped, restart, owed, tokens, ended,
                          res_file=None, rep_full=""):
    """Complete the detached run's route_journal line on finish. Never raises or stops a finish."""
    try:
        import job_result as JR
        import role_launch as RL
        import route_journal as RJ
        try:
            rf = JR.read_for_end(result_path=res_file, result_text=rep_full)
        except Exception:  # noqa: BLE001
            rf = None
        outcome, cause, sha = RJ.classify_detached_end(
            rec, st, got, refused, left_open, capped, restart, owed=owed, result_fields=rf,
        )
        usage = {"tokens": tokens, "unit": RL.TOKEN_UNIT} if (isinstance(tokens, (int, float)) and tokens > 0) else RJ.UNMEASURED
        try:
            from whole_jobs import local_host
            machine = rec.get("host") or local_host()
        except Exception:  # noqa: BLE001
            machine = rec.get("host") or "Archmagi"
        env = rec.get("env") or {}
        kind = env.get("RM_WORK_KIND") or ("direct" if rec.get("direct") else
               (env.get("RM_CONTROL_WORK") or "build") if (rec.get("by_program") or rec.get("continued_from")) else "hand_launch")
        RJ.safe_record_end(
            unit=unit,
            job=rec.get("item"),
            kind=kind,
            machine=machine,
            harness="claude",
            provider="claude",
            model=rec.get("model"),
            effort=rec.get("effort"),
            account=rec.get("account"),
            climb_step=rec.get("climb_step") if rec.get("climb_step") is not None else (1 if rec.get("continued_from") else 0),
            outcome=outcome,
            cause=cause,
            landed_sha=sha,
            usage=usage,
            launch_source="detached_helper",
            now=ended,
        )
    except Exception as exc:  # noqa: BLE001
        print("route_journal: detached end failed for %s: %s" % (unit, exc), file=sys.stderr)


def raised_launch(rec, unit, root, runner, e):
    """A launch raised after its record exists (2:05 AM PST 2026-11-28: a traceback, no control row, and the record held
    its clone `launching` for 52 minutes; RIMMANDRAKE_REAP_DEAD_LANE_RUN_HOLDS_CLONE_AND_ITEM). Ask systemd, as for a
    silent systemd-run: no unit -> `launch_failed`, the exception and its last frames in `why`; a unit up -> `running`;
    systemd unreadable -> the record stays `launching`, said as unconfirmed. -> (rc, text)."""
    import traceback
    import role_launch as RL
    tb = traceback.format_exception(type(e), e, e.__traceback__)
    why = "%s: %s (at %s)" % (type(e).__name__, e, " <- ".join(
        ln.strip().splitlines()[0] for ln in reversed(tb[1:-1][-3:])))
    cur = read_record(unit, root) or rec
    if cur.get("status") not in (None, "launching"):     # its finish already wrote it: keep that
        return 1, "LAUNCH RAISED %s after its record read %s: %s" % (unit, cur.get("status"), why)
    st = RL.unit_state(unit, runner=runner)
    if st in DEAD_STATES:
        cur.update(status="launch_failed", why="the launch raised: %s; systemd reads the unit %s" % (why, st))
        write_record(cur, root)
        return 1, "LAUNCH FAILED %s: %s" % (unit, cur["why"])
    if st == "unknown":
        return 1, ("LAUNCH UNCONFIRMED %s: the launch raised (%s) and systemd cannot be read; the record stays "
                   "'launching' (`detached_helper.py status` resolves it)" % (unit, why))
    cur["status"] = "running"
    write_record(cur, root)
    return 0, "DETACHED %s\n  the launch raised after its unit started (%s); recorded running" % (unit, why)


LEFT_OPEN = "LEFT OPEN:"    # a run's note saying what it left (RIMMANDRAKE_FLAG_DETACHED_SUCCESS_LEAVING_ITEM_OPEN)
READ_ITEM = r"""
import json, os, sys
sys.path.insert(0, os.path.join("src", "RimMandrake", "rimflow"))
import model
item = sys.argv[1]
evs = model.read()
items = model.replay(evs).items
it = items.get(item)
rest = {}
try:
    import close_remainder as CR
    ends = [e for e in evs[CR.last_start(evs, item):] if e.get("id") == item and e.get("event") == "close"]
    rest = {"unit": ends[-1].get("role_unit") if ends else None, "sha": ends[-1].get("sha") if ends else None, "linked": CR.linked(item, evs, items) or (ends and (
        ends[-1].get("remainder") or ends[-1].get("noRemainder"))) or "", "name": CR.name(item, items),
        "held": [i for i in items if CR.holds(items, item, i)]}
except Exception as e:
    rest = {"blind": "%s: %s" % (type(e).__name__, e)}
try:
    import time
    import start_check as SC
    start = SC.facts(items, it, time.time())
except Exception as e:
    start = {"unreadable": "%s: %s" % (type(e).__name__, e)}
print(json.dumps({"state": getattr(it, "state", None), "wait_until": getattr(it, "wait_until", None), "rest": rest,
                  "home": getattr(it, "home", None), "needs": getattr(it, "needs", None), "start": start,
                  "notes": [e for e in evs if e.get("id") == item and e.get("event") == "note"]}))
"""


def read_item(clone, item):
    """-> {"state", "wait_until", "home", "needs", "start", "notes"} for the item as the run's clone folds its ledger (the run's
    own close sits there before any other clone pulls it), or None when that cannot be read. start: start_check.facts,
    the item's park."""
    try:
        r = subprocess.run([sys.executable, "-c", READ_ITEM, item], cwd=clone, capture_output=True, text=True,
                           timeout=300, stdin=subprocess.DEVNULL)  # budget: class=rimflow
        return json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _epoch(ts):
    try:
        import datetime
        return datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def left_open_noted(notes, item, since):
    """A note on the item, written at or after `since`, whose text starts LEFT OPEN: (a note with no readable time
    is no excuse: it may be an older run's)."""
    for e in notes or []:
        t = _epoch(e.get("ts")) if isinstance(e, dict) else None
        if (t is not None and t >= since and e.get("id") == item and e.get("event") == "note"
                and str(e.get("text") or "").strip().upper().startswith(LEFT_OPEN)):
            return True
    return False


def _transcript_path(rec, sid):
    """-> the session transcript of the run, or None. claude keeps it under its config dir, in a folder named by the
    run's cwd (the clone) with every non-alphanumeric as '-'."""
    clone = str(rec.get("clone") or "")
    roots = [os.environ.get("CLAUDE_CONFIG_DIR") or "", os.path.expanduser("~/.claude")]
    for root in [r for r in roots if r]:
        p = os.path.join(root, "projects", re.sub(r"[^A-Za-z0-9]", "-", clone), sid + ".jsonl")
        if clone and os.path.isfile(p):
            return p
    for root in [r for r in roots if r]:
        hits = glob.glob(os.path.join(root, "projects", "*", sid + ".jsonl"))
        if hits:
            return hits[0]
    return None


def _transcript_seconds(path, started, ended):
    """Split the observed main-thread wall time, excluding the gaps at launch and exit."""
    first = last = None
    saw_assistant = False
    calls, results = {}, {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            event = json.loads(line)
            if not isinstance(event, dict):
                raise ValueError("invalid transcript row")
            kind = event.get("type")
            if kind not in ("assistant", "user") or event.get("isSidechain"):
                continue
            at = _epoch(event.get("timestamp"))
            if at is None:
                raise ValueError("unreadable transcript timestamp")
            if not started <= at <= ended:
                continue  # a resumed transcript also contains earlier runs
            message = event.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, (str, list)):
                raise ValueError("unreadable transcript message")
            first = at if first is None else min(first, at)
            last = at if last is None else max(last, at)
            saw_assistant = saw_assistant or kind == "assistant"
            if isinstance(content, str):
                continue
            for block in content:
                if not isinstance(block, dict):
                    raise ValueError("invalid transcript content block")
                if block.get("type") == "tool_use":
                    times, tool_id = calls, block.get("id")
                elif block.get("type") == "tool_result":
                    times, tool_id = results, block.get("tool_use_id")
                else:
                    continue
                if not isinstance(tool_id, str) or not tool_id:
                    raise ValueError("missing transcript tool ID")
                times[tool_id] = min(at, times.get(tool_id, at))
    if not saw_assistant or first == last:
        raise ValueError("no timed main-thread span in this run")
    if calls.keys() != results.keys() or any(results[key] < at for key, at in calls.items()):
        raise ValueError("unpaired tool call or result in this run")

    # Merge overlapping calls before subtracting their time from the observed wall clock.
    tool_seconds = 0.0
    covered_until = first
    for start, stop in sorted((at, results[key]) for key, at in calls.items()):
        if stop > covered_until:
            tool_seconds += stop - max(start, covered_until)
            covered_until = stop
    return round(last - first - tool_seconds, 6), round(tool_seconds, 6)


def _run_seconds(rec, ended, result):
    """Timing fields for the detached run record, including why a split could not be measured."""
    result_sid = result.get("session_id") if isinstance(result, dict) else None
    sid = next((s for s in (result_sid, rec.get("resume_session"), rec.get("session_id"), rec.get("session"))
                if isinstance(s, str) and SESSION_RE.fullmatch(s)), None)
    try:
        if not sid:
            raise ValueError("no session ID")
        path = _transcript_path(rec, sid)
        if not path:
            raise ValueError("no transcript for session %s" % sid)
        started = rec.get("at")
        if not _num(started) or not started < ended:
            raise ValueError("invalid run time window")
        model_seconds, tool_seconds = _transcript_seconds(path, started, ended)
    except (OSError, ValueError, OverflowError, RecursionError) as e:
        return {"model_seconds": "UNMEASURED", "tool_seconds": "UNMEASURED", "seconds_why": str(e)}
    return {"model_seconds": model_seconds, "tool_seconds": tool_seconds}


def _turn_finals(path):
    """-> the last main-chain assistant text of each finished turn (a stop_hook_summary ends a turn), oldest first."""
    finals, last = [], None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("type") == "assistant" and not r.get("isSidechain"):
                parts = [c.get("text") for c in ((r.get("message") or {}).get("content") or [])
                         if isinstance(c, dict) and c.get("type") == "text" and c.get("text")]
                if parts:
                    last = "\n".join(parts)
            elif r.get("type") == "system" and r.get("subtype") == "stop_hook_summary" and last is not None:
                finals.append(last)
                last = None
    if last is not None:
        finals.append(last)
    return finals


def run_report(rec, res=None):
    """-> the run's report text. claude's result JSON holds only the LAST turn: when a background task ended after the
    report, the run said one more line and that line was all the result kept (twice on 2026-11-19,
    RIMMANDRAKE_KEEP_RUN_REPORT_WHEN_LATE_REMARK_FOLLOWS). For such a result (result_index >= 1) the final text of each
    of the last result_index + 1 turns is read from the transcript, oldest first. A transcript it cannot read leaves
    the last result, with a line naming the report UNMEASURED; it never passes for the whole report silently."""
    import role_launch as RL
    if res is None:
        res = RL.read_result({"out": rec.get("out") or "", "err": rec.get("err") or ""})
    if not isinstance(res, dict):
        return ""
    last = str(res.get("result") or "")
    n = res.get("result_index")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        return last
    sid = str(res.get("session_id") or "")
    p = _transcript_path(rec, sid) if sid else None
    why = "no session_id" if not sid else ("no transcript for session %s" % sid if not p else "")
    finals = []
    if p:
        try:
            finals = _turn_finals(p)
        except (OSError, AttributeError, TypeError, RecursionError) as e:
            why = "transcript unreadable: %s" % e
    if finals:
        return "\n\n".join(finals[-(n + 1):])
    return "%s\n\n(earlier report UNMEASURED: this is turn %d of the run and %s)" % (
        last, n + 1, why or "the transcript holds no finished turn")


def result_left_open(rec):
    """-> the paragraph of the run's result text that starts LEFT OPEN: (to the next blank line), or "". Two of the 13
    runs that ended owed by 2026-11-19 wrote what was left there and not as a note."""
    t = run_report(rec)
    # A note starts a line or a sentence (optional */_ emphasis). A mention inside a sentence, such as "no `LEFT OPEN:`
    # note", is not one: read as a note it sent an owed run the carry-on brief (2026-11-19 8:01 PM PST,
    # RIMMANDRAKE_FIX_LEFT_OPEN_PARSE_READS_ITS_OWN_DENIAL).
    m = _LEFT_OPEN_AT.search(t)
    return re.split(r"\n\s*\n", t[m.start(1):], maxsplit=1)[0] if m else ""


_LEFT_OPEN_AT = re.compile(r"(?:^|(?<=[.!?]) )[ \t]*([*_]{0,3}" + re.escape(LEFT_OPEN) + ")",
                           re.IGNORECASE | re.MULTILINE)


def file_remainder(rec, got, report, runner=subprocess.run):
    """A run that closed its item while its own report declares unbuilt parts, with no ticket linked: the program files
    the ticket (close_remainder.py), with the report in a note on it. -> one step line, or "" when nothing is owed."""
    import close_remainder as CR
    import spend_talk
    rest = got.get("rest") or {}
    if got.get("state") != "done":
        return ""
    item = rec["item"]
    parts = [p for p in CR.declared(report) if not any(c in (rest.get("held") or ()) for c in CR.ids(p))]
    if not parts:
        return ""
    if rest.get("blind") or not rest:
        return "remainder: could not look (%s); the report declares: %s" % (rest.get("blind") or "no reading", " | ".join(parts))
    if rest.get("linked") or rest.get("unit") != rec.get("unit"):
        return ""
    cli = os.path.join(rec["clone"], "src", "RimMandrake", "rimflow", "cli.py")
    for argv in (["file", rest["name"], "--for", "BENCH", "--title", CR.title(item, [spend_talk.strip(p) for p in parts]),
                  "--caused-by", item],
                 ["note", rest["name"], "--text", "Filed at the end of %s, which closed %s. Its report:\n%s"
                  % (rec["unit"], item, spend_talk.strip(report))]):
        r = runner(["python3", cli] + argv + ["--seat", rec["seat"], "--why", "a run closed its item with parts unbuilt"],
                   cwd=rec["clone"], capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL,  # budget: class=call
                   env=dict(os.environ, RM_FILING_PROGRAM="detached_helper.file_remainder"))  # filing_gate.py: a program
        if r.returncode:
            return "remainder FAILED (%s exit %d: %s)" % (argv[0], r.returncode,
                                                          ((r.stderr or "") + (r.stdout or "")).strip())
    return "remainder filed: " + rest["name"]


def owed_close(rec, state, notes):
    """-> the plain line for a run that ended success with its item still open and no LEFT OPEN: note since it
    began (or in its result text), or "". It closes nothing: only evidence closes an item; left_open_continue
    continues such a run once to close it or say what is left."""
    import model
    if not str(rec.get("result") or "").startswith("success (") or state in model.TERMINAL:
        return ""
    if left_open_noted(notes, rec.get("item"), rec.get("at") or 0) or result_left_open(rec):
        return ""
    return ("run %s ended success; item %s is still %s: close it with its published sha or say what is left "
            "(a note starting %s)" % (rec.get("unit"), rec.get("item"), state or "absent from the ledger", LEFT_OPEN))


DIRECT_NO_CONTINUE = ("continue: none, a direct line is held by its one run (owner 2026-12-05: no kill agent, new agent); "
                      "the Conductor reads its end")


def direct_owed(rec, st, state):
    """-> the plain line for a direct line's run that ended with its line still open, or "". Any end counts, not only
    success: nothing relaunches a direct line, so the Conductor must hear that it is still open."""
    import model
    if state in model.TERMINAL:
        return ""
    return ("direct line %s is still %s after run %s ended %s: close it in one line (`rimflow direct close %s <sha | "
            "\"<evidence>\">`), or resume this run's session; nothing relaunches it"
            % (rec.get("item"), state or "absent from the ledger", rec.get("unit"), str(st).split(" (")[0], rec.get("item")))


def park_to_mod(rec, got, runner, reader, now):
    """A run that gave its item a mod home (`home mod:<Mod>`) and left it open has nothing more to do: that mod's
    Maturation Pipeline works it. The program writes what the Conductor window wrote by hand on 2026-11-25 (twice): the
    `LEFT OPEN:` note, the dated wait that names the mod and its Design Version, and the reclaim that takes the item
    out of `doing` (mod_park.py). -> (the item as read after the steps, step lines). Never raises: the finish goes on."""
    try:
        import mod_park
        item = rec["item"]
        todo, why = mod_park.plan(item, got.get("state"), got.get("home"), got.get("wait_until"), got.get("notes"),
                                  rec.get("at") or 0, now)
        if not todo:
            return got, []
        mod = mod_park.mod_of(got["home"])
        lines = mod_park.park(rec["clone"], rec["seat"], item, todo, mod, got["home"], rec["unit"], now=now, runner=runner)
        again = reader(rec["clone"], item)
        steps = ["parked on mod %s: %s" % (mod, ", ".join(lines))]
        if not isinstance(again, dict):
            return got, steps + ["parked item UNMEASURED (its clone's ledger could not be read after the steps)"]
        return again, steps
    except Exception as e:  # noqa: BLE001  the finish goes on; the OWED line then says what is still owed
        return got, ["park on mod FAILED (%s: %s)" % (type(e).__name__, e)]


def owed_lines(records, items, evs):
    """The status page's lines: every finished run finish flagged (record `owed_close`) whose item is still open, does not
    wait (no block, no dated wait ahead) and has no LEFT OPEN: note since, read against today's ledger (`items` {id: item
    with .state})."""
    out = []
    now = time.time()
    for rec in records or []:
        it = items.get(rec.get("item"))
        # an item that waits (a dated wait ahead, or a block) gave the run's end a home, as no_home.ended_runs reads it:
        # on 2026-12-04 three of four such lines asked the Conductor for an act the runs had already done
        wu = _epoch(getattr(it, "wait_until", None)) if getattr(it, "wait_until", None) else None
        if getattr(it, "blocked", False) or (wu is not None and wu > now):
            continue
        if rec.get("owed_close"):
            line = owed_close(rec, getattr(it, "state", None), evs)
            if line:
                out.append(line)
    return out


def conductor_log_path():
    p = os.environ.get("RM_CONDUCTOR_LOG")
    if p:
        return p
    try:
        import dispatcher
        return dispatcher.no_handoff_rule(dispatcher.load_schedule()).get("conductor_log") or REAL_LOG
    except Exception:  # noqa: BLE001
        return REAL_LOG


_SHADOW_END_RULES = (
    (r": launch failed", "run ended: launch failed, the unit never ran", "failed", "launch-failed"),
    (r": killed: killed by pipe stop", "run ended: killed by a pipe stop", "failed", "killed-by-stop"),
    (r": killed: exit-code", "run ended: killed, exit code", "failed", "killed-system"),
    (r": killed: unknown", "run ended: killed, cause unknown, no result", "failed", "killed-system"),
    (r": killed\b", "run ended: killed (other cause)", "failed", "killed-system"),
    (r": timeout\b", "run ended: timeout", "failed", "killed-system"),
    (r": exit-code/claude-error", "run ended: claude error", "failed", "killed-system"),
    (r": exit-code", "run ended: exit code", "failed", "fix-unknown"),
    (r": (?:account|limit|quota)", "run ended: account limit", "failed", "fix-unknown"),
    (r"clone \S+ (?:not returned|kept|could not)", "clone not returned", "failed", "fix-unknown"),
    (r"^[^:]*: unknown \(", "run ended: outcome unknown (no exit read)", "failed", "no-result"),
)


def _kept_clone_record(text):
    """-> the unsettled kept-clone record that clone_return_handoff wrote for this KEPT line, or None."""
    import handoff_record as HR
    m = re.match(r"^\S+ on \S+: clone (\S+) KEPT\b", text)
    if not m:
        return None
    try:
        for r in HR.state(HR.read_events()).values():
            if (not r["settled"] and r.get("writer") == "detached_helper" and r.get("kind") == HR.CLONE_KEEP_KIND
                    and r.get("about") == "clone:" + m.group(1)):
                return r
    except (OSError, ValueError):
        return None
    return None


_CLONE_LINE = r"^\S+ on \S+: clone \S+ "      # the head of clone_return_text: "<unit> on <item>: clone <path> <outcome>"


def _shadow_run_end_line(text, now):
    """-> the hand-off record beside a run-end line, or None (no record: the line is always written)."""
    if re.match(r"^\S+ on \S+(?: \([A-Z]+ seat\))?(?: on \w+)?: success\b", text):
        return None
    # a clone-return line in its own shape (clone_return_text): a run end's free words may say "once its clone is
    # returned" (STOP_RESUME_CARRIES), and a bare search took that killed run's end for a return and wrote no record
    if re.match(_CLONE_LINE + r"KEPT\b", text):
        return _kept_clone_record(text)
    if re.match(_CLONE_LINE + r"returned\b", text):
        return None
    import handoff_record as HR
    kind, outcome, reason = "run ended: other", "info", "-"
    for rx, k, oc, rs in _SHADOW_END_RULES:
        if re.search(rx, text):
            kind, outcome, reason = k, oc, rs
            break
    unit = text.split(None, 1)[0] if text.strip() else "detached_helper"
    m_item = re.search(r"\bon ((?:[A-Z][A-Z0-9]*_){2,}[A-Z0-9]+)\b", text)
    return HR.shadow_write({"writer": "detached_helper", "ticket": m_item.group(1) if m_item else "none",
                            "about": "run:" + unit, "kind": kind, "outcome": outcome, "reason": reason,
                            "evidence": "run:" + unit, "text": "DETACHED RUN ENDED: " + text}, now=now)[0]


END_WRITER = "detached_helper"
END_READ_KINDS = ("direct line run ended", "run ended: filing refusal left unanswered")
END_LEDGER_PATHS = ("infrastructure/state/ledger/",)      # finish publishes these itself: not unlanded work
CLOSED_STATES = ("done", "dropped", "superseded")


def unlanded_work(clone, runner=subprocess.run):
    """-> one phrase on what the clone still holds that is not on origin/main (commits ahead, changed files other than the
    ledger shards that finish publishes), or `none`, or `COULD NOT LOOK (<why>)`. Never raises."""
    if not os.path.isdir(clone or ""):
        return "COULD NOT LOOK (the clone is gone)"
    try:
        import time_budget
        a = runner(["git", "rev-list", "--count", "origin/main..HEAD"], cwd=clone, capture_output=True, text=True,
                   timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL)
        b = runner(["git", "status", "--porcelain"], cwd=clone, capture_output=True, text=True,
                   timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL)
        if getattr(a, "returncode", 1) or getattr(b, "returncode", 1):
            return "COULD NOT LOOK (git exit %s/%s)" % (getattr(a, "returncode", "?"), getattr(b, "returncode", "?"))
        ahead = (a.stdout or "").strip()
        files = [ln[3:].strip() for ln in (b.stdout or "").splitlines() if ln.strip()
                 and not any(ln[3:].strip().startswith(x) for x in END_LEDGER_PATHS)]
        if not ahead.isdigit():
            return "COULD NOT LOOK (commits ahead read %r)" % ahead[:40]
        if int(ahead) or files:
            return "%s commit(s) ahead of origin/main, %d changed file(s) in %s" % (ahead, len(files), clone)
        return "none"
    except Exception as e:  # noqa: BLE001  a fact that cannot be read is said, never raised
        return "COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def end_ended_by(st, capped, restart):
    """-> who or what ended the run, from the exit facts only."""
    s = str(st)
    if capped:
        return "the spend stop"
    if restart:
        return "the system (a machine restart)"
    if "killed by pipe stop" in s:
        return "a person (a pipe stop)"
    if s.startswith("success"):
        return "the run itself"
    if s.startswith(("killed", "timeout", "unknown", "launch failed")):
        return "the system"
    return "the run itself (it failed)"


def end_kind(rec, st, got, refused, left_open, capped, restart):
    """-> (kind, outcome, reason) of a run's end, from facts the launcher holds: the exit status, who ended the run, the
    ticket's state, the filing refusals and a LEFT OPEN note. The run's own words decide nothing."""
    if rec.get("direct"):
        return "direct line run ended", "info", "-"
    if capped:
        return "a stopped run resumed or parked", "info", "-"
    if restart:
        return "run ended: killed (other cause)", "failed", "killed-system"
    if not str(st).startswith("success"):
        text = "%s: %s" % (rec.get("unit") or "run", st)
        for rx, k, oc, rs in _SHADOW_END_RULES:
            if re.search(rx, text):
                return k, oc, rs
        return "run ended: other", "failed", "fix-unknown"
    if refused:
        return "run ended: filing refusal left unanswered", "refused", "filing-refused"
    if not isinstance(got, dict) or got.get("state") is None:
        return "run ended: outcome unknown (no exit read)", "failed", "no-result"
    if got["state"] in CLOSED_STATES:
        return "run ended: success", "done", "-"
    if left_open:
        return "run ended: work set down (LEFT OPEN)", "info", "-"
    return "run ended: success", "done", "-"


def end_raw(rec, st, got, refused, left_open, capped, restart, unlanded, said, now):
    """-> the hand-off record of a run's end, as the writer gives it (the router fills the receiver)."""
    kind, outcome, reason = end_kind(rec, st, got, refused, left_open, capped, restart)
    unit, item = rec.get("unit"), rec.get("item")
    g = got if isinstance(got, dict) else {}
    state = g.get("state")
    closer = (g.get("rest") or {}).get("unit")
    sha = (g.get("rest") or {}).get("sha")
    facts = ["run:%s" % unit, "exit: %s" % st, "ended by: %s" % end_ended_by(st, capped, restart),
             "ticket %s: %s%s" % (item, state or "NOT READ: the ledger item could not be read",
                                  (", closed by " + (closer or "NOT READ: the closing unit was not recorded")
                                   if state in CLOSED_STATES else "")),
             "landed: %s" % (sha if sha else ("none read" if state in CLOSED_STATES else "none")),
             "unlanded work: %s" % unlanded, "LEFT OPEN: %s" % ("yes" if left_open else "no")]
    facts += ["refused, left unanswered: %s" % x for x in refused or []]
    facts.append("run last words (evidence only): %s" % (said or "NOT READ: no final message was written"))
    ev = "; ".join(facts)
    raw = {"writer": END_WRITER, "ticket": item or "none", "about": "run:%s" % unit, "kind": kind, "outcome": outcome,
           "reason": reason, "evidence": ev, "text": "DETACHED RUN ENDED: " + ev, "at": iso(now)}
    if state in CLOSED_STATES:
        raw["ticket_state"] = state
    elif state:
        raw["ticket_state"] = "open"
    if (outcome in ("refused", "failed") and reason == "no-result") or kind in END_READ_KINDS:
        # an end that someone must read is about the run: a closed ticket would route it to nobody (handoff_record.route)
        raw["ticket"], raw["ticket_state"] = "none", "none"
    return raw


def write_end_record(raw, now, result_path=None, result_text=None):
    """Check the record against the form, repair what is wrong, write it. -> (record or None, step line). Never raises,
    never drops the end: a record the form would refuse is written as an end whose outcome is not known, with the
    refusal named, and goes to the program that reads the result again (design/specs/2026-12-06-pipeline-integration/
    boundary.md, a-run-end-always-gets-a-record). Also reads the run's result template fields via job_result and appends
    them to evidence without ever refusing for missing or malformed fields."""
    try:
        import handoff_record as HR
        import job_result as JR
        try:
            fields = JR.read_for_end(result_path=result_path, result_text=result_text)
        except Exception:  # noqa: BLE001  never refuse or fail on template read
            fields = JR.read_text("")
        ev = raw.get("evidence") or ""
        if JR.EVIDENCE_PREFIX not in ev:
            piece = JR.format_evidence(fields)
            raw = dict(raw, evidence=(ev + "; " + piece) if ev else piece)
        table = HR.load_routes()
        probe = dict(raw, ticket="none", ticket_state=None)       # the field checks; the ledger is read by the writer
        notes = []
        try:
            HR.normalise(probe, table, now=now)
        except HR.Refused as e:
            notes.append("the form refused the first record (%s)" % e)
            raw = dict(raw, kind="run ended: outcome unknown (no exit read)", outcome="failed", reason="no-result",
                       ticket="none", ticket_state="none",
                       evidence="%s; COULD NOT FILE AS GIVEN: %s" % (raw.get("evidence") or "run:" + str(raw.get("about")),
                                                                       fulltext.clip(" ".join(str(e).split()), 300, "the form's own refusal (handoff_record.py normalise)")))
        rec, what = HR.shadow_write(raw, now=now, once_per_run=True)
        if rec is None:
            return None, "hand-off record: not written (%s); the log line stands" % what
        return rec, "hand-off record %s: %s -> %s%s" % (rec.get("key"), rec.get("kind"), rec.get("to"),
                                                       " (" + "; ".join(notes) + ")" if notes else "")
    except Exception as e:  # noqa: BLE001  the end is still delivered by its old line
        return None, "hand-off record: COULD NOT WRITE (%s: %s); the log line stands" % (type(e).__name__, e)


def conductor_line(text, now, path=None, head="DETACHED RUN ENDED", owed=True, record=None):
    """One line in the Conductor log. Same guard as dispatcher.conductor_log: a test process never writes the real log.
    head: the line's kind (stop_resume writes "STOP RESUME"). owed: False when the caller's hand-off record says its
    writer is live and a program takes the record (handoff_record.old_line_owed): the guards run, no line is written.
    A run-end line writes its record first and its line only while owed (design.md §7 step 3). record: the run's own
    hand-off record, written from facts by finish (write_end_record): then no record is written from the line's text."""
    import doorbell
    path = path or conductor_log_path()
    if (os.path.abspath(path) == os.path.abspath(REAL_LOG)
            and os.environ.get("RM_DISPATCHER_STATE", doorbell.DEFAULT_STATE) != doorbell.DEFAULT_STATE):
        raise RuntimeError("refusing to write the REAL conductor log from a test process: " + path)
    import conductor_log_guard
    conductor_log_guard.refuse_if_test(path)
    if head == "DETACHED RUN ENDED":
        import handoff_record as HR
        rec = record if record is not None else _shadow_run_end_line(text, now)
        owed = owed and (rec is None or HR.old_line_owed(rec))
    if not owed:
        return path
    conductor_log_guard.append(path, "\n%s — %s: %s\n" % (iso(now), head, text))
    return path


def cap_stopped(res):
    """True when a run's result JSON is a spend stop: the spend watchdog's, or claude's own budget stop."""
    return isinstance(res, dict) and (res.get("stopped_by") == "spend_watchdog"
                                      or res.get("subtype") == "error_max_budget_usd")


INTERRUPTED = "interrupted before it finished; its session can be resumed"


def outcome(rec, env, exec_reader=None):
    """-> (short status, weighted_v2 tokens or None, result tail). Reads claude's JSON and systemd's ExecStopPost
    variables. A run with no result and no ExecStopPost variables (finished by a later sweep) whose unit the journal says
    failed at EXEC ends "launch failed", naming the path, never "killed: unknown" (exec_reader: unit -> the journal's EXEC
    line, default control.exec_failure; RIMMANDRAKE_PROVISION_PINNED_PY_ON_EVERY_HOST_AND_REFUSE_ABSENT). The tokens come from the result's modelUsage (the whole process, each model at its own list prices),
    else its usage as the record's model; a model not in role_launch.MODEL_PRICES leaves them UNMEASURED, named in
    rec["unknown_model"], never weighed as another model."""
    import role_launch as RL
    res = RL.read_result({"out": rec["out"], "err": rec["err"]})
    svc = env.get("SERVICE_RESULT") or "unknown"
    code = env.get("EXIT_CODE") or "-"
    status = env.get("EXIT_STATUS") or "-"
    tokens = None
    if isinstance(res, dict):
        try:
            tokens = RL.run_tokens(res, rec.get("model"))
        except RL.UnknownModel as e:
            rec["unknown_model"] = str(e)
    if isinstance(res, dict):
        tail = run_report(rec, res)
        if not tail:            # an empty result: its subtype says what kind of end it was
            tail = str(res.get("subtype") or "")
        if res.get("is_error"):
            svc = svc + "/claude-error"
        elif svc != "success" and res.get("subtype") == "success" and (status in KILL_STATUSES or code in ("killed", "dumped")):
            # its turn ended with a complete result, then a signal stopped the process (an account switch's fleet
            # stop): the run ended success, and its finish reads its item and plans its continuation as for any end.
            # DirectSun's driver ...1797232618, 2026-12-14 10:16 AM PST: it obeyed the account end's stop order, wrote
            # LEFT OPEN: STOPPED, then exit 143; read as exit-code, nothing carried it on
            # (RIMMANDRAKE_AFTER_AN_ACCOUNT_SWITCH_THE_OTHER_MACHINE_AND_AN)
            rec["signal_after_result"] = "%s %s" % (code, status)
            svc = "success"
    else:
        try:
            with open(rec["err"], encoding="utf-8", errors="replace") as f:
                tail = "no result JSON; stderr tail: " + f.read()
        except OSError:
            tail = "no result JSON, no stderr"
        said = ""
        if svc == "unknown" and rec.get("unit"):
            if exec_reader is None:
                import control as C
                exec_reader = C.exec_failure
            said = exec_reader(rec["unit"])
        if said:
            svc = "launch failed: the unit never ran, systemd failed it at EXEC (%s)" % said
        elif svc != "timeout" and (svc in ("unknown", "signal") or code in ("killed", "dumped") or status in KILL_STATUSES):
            svc = "killed: " + svc
    return "%s (%s %s)" % (svc, code, status), tokens, " ".join(tail.split())


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def earlier_session_totals(rec, sid, root=None):
    """-> (largest weighted_v2 tokens, largest dollars) an earlier run of claude session `sid` recorded as its session
    total, each None when none is readable. A record from before RIMMANDRAKE_COUNT_RESUMED_RUN_TOKENS_ONCE_SESSION_
    TOTAL_LOGGED has no `session`: its result file is read instead."""
    import role_launch as RL
    best = [None, None]
    try:
        units = record_units(root)
    except OSError:
        return tuple(best)      # the folder cannot be listed: none is readable, as the docstring says
    for u in units:
        r = read_record(u, root)
        if not is_record(r, u) or r.get("unit") == rec["unit"] or not (_num(r.get("at")) and r["at"] < rec["at"]):
            continue
        if "session" in r:
            if r["session"] != sid:
                continue
            got = (r.get("session_tokens"), r.get("session_cost_usd"))
        else:
            res = RL.read_result({"out": r.get("out"), "err": r.get("err")})
            if not isinstance(res, dict) or res.get("session_id") != sid:
                continue
            try:
                got = (RL.run_tokens(res, r.get("model")), result_cost(res)[0])
            except RL.UnknownModel:
                got = (None, result_cost(res)[0])
        best = [max(b, g) if _num(b) and _num(g) else (g if _num(g) else b) for b, g in zip(best, got)]
    return best[0], best[1]


def own_part(rec, res, tokens, usd, root=None):
    """A resumed run's result reports the whole claude session so far (modelUsage, total_cost_usd), earlier runs
    included (measured 2026-11-19: 26 of 26). -> (tokens, dollars, record fields): its own part, the session total
    less the largest one an earlier run of the session recorded; the session totals under their own names. A spend
    watchdog stop already measured this launch's turns only. An unreadable earlier total leaves the part None
    (UNMEASURED), its cause in tokens_why."""
    sid = res.get("session_id") if isinstance(res, dict) else None
    segments = card_segment_records(rec)
    if not isinstance(segments, list):
        return None, None, {"session": sid, "tokens_why": segments.cause}
    if segments and segments[-1].get("session") == sid:
        segment_tokens = [seg.get("tokens") for seg in segments]
        segment_dollars = [seg.get("dollars") for seg in segments]
        return (sum(segment_tokens) if all(_num(t) for t in segment_tokens) else None,
                sum(segment_dollars) if all(_num(d) for d in segment_dollars) else None,
                {"session": sid, "session_tokens": tokens, "session_cost_usd": usd})
    if not rec.get("resume_session"):
        sid = sid or rec.get("session")     # a killed run wrote no result: the session named at launch stays, and with
        #                                     it the cap that a resume by hand reads (earlier_cap)
        return tokens, usd, {"session": sid, "session_tokens": tokens, "session_cost_usd": usd}
    sid = rec["resume_session"]
    pt, pu = earlier_session_totals(rec, sid, root)
    stop = isinstance(res, dict) and res.get("stopped_by") == "spend_watchdog"
    (tp, ts), (up, us) = session_part(tokens, pt, stop), session_part(usd, pu, stop)
    fields = {"session": sid, "session_tokens": ts, "session_cost_usd": us}
    if tp is None and _num(tokens):
        fields["tokens_why"] = "a resume of session %s whose earlier total no run record holds" % sid
    return tp, up, fields


def session_part(total, earlier, watchdog_stop=False):
    """A resumed claude call's figure (tokens or dollars) -> (its own part, the session's total), each None when it
    cannot be read. The CLI's result is the whole session so far, earlier launches included; a spend watchdog stop
    measured this launch only. Shared by own_part and coverage_judge's re-asks."""
    if watchdog_stop:
        return total, (total + earlier if _num(total) and _num(earlier) else None)
    return (total - earlier if _num(total) and _num(earlier) else None), total


def _model_sum(mu):
    """-> the sum of every model's costUSD, or None when any model has none (one model's figure is not the run's)."""
    if not isinstance(mu, dict) or not mu:
        return None
    cs = [m.get("costUSD") if isinstance(m, dict) else None for m in mu.values()]
    return round(sum(cs), 6) if all(_num(c) for c in cs) else None


def result_cost(res):
    """-> (dollars or None, how) from claude's result JSON: total_cost_usd, else the sum of modelUsage costUSD (the two
    were equal on all 10 whole result files of 2026-11-15). None is UNMEASURED, never 0."""
    if not isinstance(res, dict):
        return None, "no result JSON"
    if _num(res.get("total_cost_usd")):
        return float(res["total_cost_usd"]), "total_cost_usd"
    s = _model_sum(res.get("modelUsage"))
    if s is not None:
        return s, "sum of modelUsage costUSD"
    return None, "no dollars in the result JSON"


_TOTAL_RX = re.compile(r'"total_cost_usd"\s*:\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)')
_MODELS_RX = re.compile(r'"modelUsage"\s*:\s*(?=\{)')


def recover_cost(text):
    """-> (dollars or None, how) from a result file's text, whole or with its head written over (the finish line landed
    at offset 0 before RIMMANDRAKE_KEEP_RUN_RESULT_WHOLE_FINISH_WRITES_OVER). Only a key outside any JSON string counts
    (one quoted inside the result text reads \\"total_cost_usd\\" and does not match); a lone surviving costUSD is not the
    run's total."""
    text = text or ""
    try:
        res, _ = json.JSONDecoder().raw_decode(text.lstrip())
    except ValueError:
        res = None
    if isinstance(res, dict):
        usd, how = result_cost(res)
        return (usd, how) if usd is not None else (None, "UNMEASURED: " + how)
    totals = _TOTAL_RX.findall(text)
    if totals:
        return float(totals[-1]), "total_cost_usd in the surviving tail"
    for m in reversed(list(_MODELS_RX.finditer(text))):
        try:
            mu, _ = json.JSONDecoder().raw_decode(text, m.end())
        except ValueError:
            continue
        s = _model_sum(mu)
        if s is not None:
            return s, "sum of modelUsage costUSD in the surviving tail"
    return None, "UNMEASURED: the result file's dollars were written over" if text.strip() else "UNMEASURED: empty result file"


def measured_cost(rec):
    """-> (dollars or None, how) read from the run's result file now."""
    try:
        with open(rec["out"], encoding="utf-8", errors="replace") as f:
            return recover_cost(f.read())
    except (OSError, KeyError, TypeError):
        return None, "UNMEASURED: no result file"


def _usd(v):
    return "UNMEASURED" if not _num(v) else "%.2f" % v


def finish_log_path(unit, root=None):
    """Where finish's own line goes: never the result file (RIMMANDRAKE_KEEP_RUN_RESULT_WHOLE_FINISH_WRITES_OVER)."""
    return os.path.join(runs_dir(root), unit + ".finish.log")


def keep_off_result(unit, root=None):
    """Point this process's stdout and stderr at the run's finish log when they are its result or error file. A unit
    launched before the append: change hands finish those files at offset 0, so its print overwrote claude's JSON.
    -> the fds moved. Never raises."""
    rec = read_record(unit, root) or {}
    ids = set()
    for k in ("out", "err"):
        try:
            st = os.stat(rec[k])
            ids.add((st.st_dev, st.st_ino))
        except (OSError, KeyError, TypeError):
            pass
    moved = []
    for fd, stream in ((1, sys.stdout), (2, sys.stderr)):
        try:
            st = os.fstat(fd)
            if (st.st_dev, st.st_ino) not in ids:
                continue
            stream.flush()
            log = os.open(finish_log_path(unit, root), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
            os.dup2(log, fd)
            os.close(log)
            moved.append(fd)
        except (OSError, ValueError, AttributeError):
            pass
    return moved


def backfill_cost(apply=False, root=None, now=None):
    """Finished runs recorded before finish kept the dollars: read them back from what survives of each result file.
    What cannot be read is marked UNMEASURED, never guessed. -> (0, summary)."""
    now = now or time.time()
    counts, lines = {}, []
    for rec in all_records(root):
        host_usd = (rec.get("host_end") or {}).get("cost_usd") if isinstance(rec.get("host_end"), dict) else None
        if rec.get("status") == "finished" and rec.get("cost_usd") == "UNMEASURED" and _num(host_usd):
            # a run on another host: its result file is there, its measured cost is in host_end (relayed at its end)
            counts["measured"] = counts.get("measured", 0) + 1
            lines.append("%s  %s  host_end" % (rec["unit"], _usd(host_usd)))
            if apply:
                rec.update(cost_usd=host_usd, cost_how="host_end: the host's cost_usd (backfilled %s)" % iso(now))
                write_record(rec, root)
            continue
        if rec.get("status") != "finished" or "cost_usd" in rec:
            continue
        if now - (rec.get("ended") or 0) < 3600:    # its return step may still be writing this record
            counts["skipped"] = counts.get("skipped", 0) + 1
            continue
        usd, how = measured_cost(rec)
        key = "measured" if usd is not None else "UNMEASURED"
        counts[key] = counts.get(key, 0) + 1
        lines.append("%s  %s  %s" % (rec["unit"], _usd(usd), how))
        if apply:
            rec.update(cost_usd=usd if usd is not None else "UNMEASURED", cost_how=how + " (backfilled %s)" % iso(now))
            write_record(rec, root)
    head = "backfill-cost %s: %d measured, %d UNMEASURED, %d ended under an hour ago (left)" % (
        "APPLIED" if apply else "dry run (--apply writes)", counts.get("measured", 0), counts.get("UNMEASURED", 0),
        counts.get("skipped", 0))
    return 0, "\n".join([head] + lines)


def killed(rec, runner=subprocess.run, now=None):
    """-> why, or "" : the run was KILLED from outside before claude wrote its result JSON (an account switch SIGTERMs
    every Claude process, measured 2026-11-15 ~12:00 PM PST: two judge runs, empty out and err files, units gone, finish
    never run). Either its unit died with finish never run (live_status "dead") or finish recorded a signal stop ("killed:"
    from outcome). A run that wrote its result, hit its budget, or was stopped at its own time limit was not killed: it
    ended (RIMMANDRAKE_RETRY_RUN_KILLED_BY_ACCOUNT_SWITCH_CYCLE_KEPT)."""
    if not isinstance(rec, dict):
        return ""
    signalled = str(rec.get("result") or "").startswith("killed")
    unfinished = rec.get("status") in ("launching", "running")
    if not (signalled or unfinished):
        return ""
    import role_launch as RL
    if isinstance(RL.read_result({"out": rec.get("out") or "", "err": rec.get("err")}), dict):
        return ""
    if signalled:
        return "killed with no result JSON (%s)" % rec["result"]
    if live_status(rec, runner, now) == "dead":
        return "its unit died with no result JSON and its finish never ran"
    return ""


# what finish says of a kill that stop_resume.py may carry on: on 2026-12-04 at 6:33 PM PST the account switch killed
# two runs, their lines said only "killed: no result JSON", and the Conductor relaunched both by hand before the sweep
# of 6:40 PM could (RIMMANDRAKE_FIX_ACCOUNT_SWITCH_KILLED_RUNS_GET_NO_CONTINUATION)
STOP_RESUME_CARRIES = ("If an account switch or a fleet stop killed it, stop_resume.py carries it on by itself once its "
                       "clone is returned (a run in the maturation tick's books: that tick): the same session or brief, "
                       "the same model and budget, its unpublished work named. Do not relaunch it by hand")


def stop_resume_may_carry(result, json_result=None):
    """-> True for an end that stop_resume.py may carry on: a signal kill (result "killed...") with no result JSON that
    no `pipe stop --kill` made. His or the Conductor's kill is never carried on: mark_killed names the stop in the
    result (page design/specs/2026-12-05-account-kill-carry-on/boundary.md)."""
    res = str(result or "")
    return res.startswith("killed") and "pipe stop" not in res and not isinstance(json_result, dict)


def kick_stop_resume(unit, root=None):
    """At a killed run's return: start stop_resume's sweep for it now, not at the account plan's next pass (up to 5 min
    later; the Conductor relaunched by hand inside that wait). Never under the plan's HOLD, as the plan's own kick.
    -> one step line."""
    import stop_resume as SR
    if os.path.exists(os.path.join(SR.PLAN_DIR, "HOLD")):
        return "stop_resume: not kicked (the account plan's HOLD is set)"
    line = SR.kick(root=root, only=unit)
    if "nothing owed" in line:      # the switch is logged after the fleet relaunch (up to 600 s): not yet seen
        line += " now (no account stop logged for it yet; the account plan's passes look again)"
    return line


# budget: danger=a run that another cause killed minutes before an unrelated stop reads as a restart kill; ends no work:
# budget: a reading window, not a limit (systemd waits at most 90 s per unit at a stop, DefaultTimeoutStopSec)
SHUTDOWN_S = 300        # a finish this long or less before the previous boot's last journal entry ran at the stop


def boot_facts(proc="/proc", runner=subprocess.run):
    """-> {"boot": this machine's boot time (btime in /proc/stat) or None, "prev_end": the last journal entry of the boot
    before it or None, "boots": [(first, last journal entry)] of each earlier boot that the journal holds, oldest first,
    "why": what could not be read, or ""}. Cheap (measured 0.14 s on Archmagi, 2026-12-04)."""
    out, why = {"boot": _RL()._boot_time(proc), "prev_end": None, "boots": []}, []
    if out["boot"] is None:
        why.append("the boot time could not be read (%s/stat has no btime line)" % proc)
    try:
        r = runner(["journalctl", "--list-boots", "-o", "json", "--no-pager"], capture_output=True, text=True,
                   # budget: class=call (measured 0.14 s; the fleet's call budget reads 4 s as its longest real run)
                   timeout=40, stdin=subprocess.DEVNULL)
        boots = json.loads(r.stdout) if r.returncode == 0 and (r.stdout or "").strip() else None
        out["boots"] = sorted((b["first_entry"] / 1e6, b["last_entry"] / 1e6) for b in boots or [] if isinstance(b, dict)
                              and (b.get("index") or 0) < 0 and _num(b.get("first_entry")) and _num(b.get("last_entry")))
        prev = [b for b in boots or [] if isinstance(b, dict) and b.get("index") == -1]
        if prev and isinstance(prev[0].get("last_entry"), (int, float)):
            out["prev_end"] = prev[0]["last_entry"] / 1e6
        else:
            why.append("the journal holds no previous boot (journalctl exit %d)" % r.returncode)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        why.append("the journal could not be read (%s: %s)" % (type(e).__name__, str(e)[-80:]))
    out["why"] = "; ".join(why)
    return out


def restart_kill(rec, boot=None):
    """-> (why the run was killed by this machine's restart, or "", why not when the boot could not be read, or "").
    A restart kill: a run on this machine (no `host`), with no result JSON, not killed by `pipe stop --kill` (its result
    names the stop), launched before this machine's boot, whose finish had not run before the boot: the record still
    reads launching or running, or its end lies after the boot, or within SHUTDOWN_S before the previous boot's last
    journal entry (a finish that ran during the machine's stop). Such a run's process died with the machine; it did not
    end (RIMMANDRAKE_CONTINUE_RUNS_KILLED_BY_MACHINE_RESTART_NOT_LEFT_DEAD). boot: boot_facts' dict (read when None)."""
    if not isinstance(rec, dict) or rec.get("host"):
        return "", ""
    res = str(rec.get("result") or "")
    unfinished = rec.get("status") in ("launching", "running")
    if not (unfinished or res.startswith("killed")) or "pipe stop" in res:
        return "", ""
    if isinstance(_RL().read_result({"out": rec.get("out") or "", "err": rec.get("err") or ""}), dict):
        return "", ""       # it wrote a result (a cap stop, an end): it ended
    at = rec.get("at")
    if not isinstance(at, (int, float)):
        return "", ""
    b = boot if isinstance(boot, dict) else boot_facts()
    bt = b.get("boot")
    if not isinstance(bt, (int, float)):
        return "", b.get("why") or "the boot time could not be read"
    if at >= bt:
        return "", ""
    ended = rec.get("ended")
    head = "launched %s, before this machine's boot at %s: its process died with the machine" % (
        time.strftime("%I:%M %p %Z", time.localtime(at)), time.strftime("%Y-%m-%d %I:%M:%S %p %Z", time.localtime(bt)))
    if unfinished or not isinstance(ended, (int, float)) or ended >= bt:
        return head + ", and its finish ran only after the boot", ""
    pe = b.get("prev_end")
    if isinstance(pe, (int, float)) and pe - SHUTDOWN_S <= ended <= pe + 1:
        return head + ", its finish ran at the machine's stop", ""
    if not isinstance(pe, (int, float)):
        return "", "its finish ran before the boot, and %s" % (b.get("why") or "the previous boot's end is unknown")
    return "", ""


def mark_killed(unit, why, now=None, root=None):
    """`pipe stop --kill` killed this run's whole cgroup, its own ExecStopPost steps included (measured 2026-11-18: the
    cgroup SIGKILL also kills the stop-post finish, so the record stayed `running` and the clone held). Record it
    finished, result `killed: <why>`, with its finish OWED (finish then writes the note and log line once). -> line."""
    rec = read_record(unit, root)
    if not rec:
        return "no record for %s (not a detached run): nothing to mark" % unit
    if rec.get("status") == "finished":
        return "already finished %s" % unit
    ended = now or time.time()
    result = _RL().read_result({"out": rec.get("out"), "err": rec.get("err")})
    rec.update(status="finished", result="killed: " + why, ended=ended, finish_owed=True,
               **_run_seconds(rec, ended, result))
    write_record(rec, root)
    return "record %s finished (killed), its finish owed" % unit


def finish(unit, now=None, env=None, runner=subprocess.run, log_path=None, item_reader=None, waker=None, continuer=None,
           states_reader=None, plan_gates=None):
    """The unit's ExecStopPost. -> (exit code, text). Once per run: a second call changes nothing. A run `pipe stop
    --kill` marked killed (mark_killed) gets its owed note and log line here, its result kept. A run that a machine
    restart killed (restart_kill) has its item read, and its note says whether stop_resume.py resumes it.
    plan_gates: a test's fakes for left_open_continue.plan (its gates, "boot" a boot_facts stand-in)."""
    now = now or time.time()
    env = os.environ if env is None else env
    rec = read_record(unit)
    if not rec:
        return 2, "no record for %s" % unit
    if rec.get("status") == "finished" and not rec.get("finish_owed"):
        return 0, "already finished %s" % unit
    boot = (plan_gates or {}).get("boot")
    boot = boot() if boot else None
    restart = restart_kill(rec, boot)[0]      # read before the record changes: it still runs
    resumes, restart_said = False, ""
    if restart:
        try:
            import stop_resume as SR
            resumes, restart_said = SR.crash_line(rec, boot or boot_facts())
        except Exception as e:  # noqa: BLE001  the finish goes on; the sweep decides by itself
            restart_said = "whether stop_resume.py resumes it could not be read (%s: %s)" % (type(e).__name__, e)
    ended = now
    st, tokens, tail = outcome(rec, env)
    if rec.get("finish_owed"):
        st = rec.get("result") or st
        ended = rec.get("ended") or now
    usd, how = measured_cost(rec)       # read now, with the tokens, before anything else touches the file
    import role_launch as RL
    result = RL.read_result({"out": rec["out"], "err": rec["err"]})
    tokens, usd, split = own_part(rec, result, tokens, usd)
    if usd is None and split.get("tokens_why"):
        how = "UNMEASURED: " + split["tokens_why"]
    took = int(ended - rec["at"])
    # the owner, 2026-11-16: "Please speak in terms of weighted tokens not money." The dollars stay in the record
    # (cost_usd) for the stage ceiling; what a person reads says weighted tokens only (weighted_v2: MODEL_PRICES,
    # run_tokens)
    why = rec.get("unknown_model") or split.get("tokens_why")
    unmeasured = "UNMEASURED (%s)" % why if why else "UNMEASURED"
    resumed = " (its own part: a resume of session %s)" % rec["resume_session"] if rec.get("resume_session") else ""
    # the item note is what a resumed or continued run reads (`rimflow show`): no spend, no token figure, no path to
    # the result file that holds them, and a spend stop reads only "interrupted" (owner 2026-11-16: no launched agent
    # is told its spend; RIMMANDRAKE_HIDE_CAP_STOP_FROM_RESUMED_RUN_READER_TRIMMED). The Conductor log line below and
    # the record keep the cause, the tokens and the output path.
    capped = cap_stopped(result)
    import spend_talk       # the run's own words may state its spend ("$21.6 of the $30 budget", 2026-11-15)
    text = ("DETACHED run %s ended %s after %d s (model %s). Result: %s. Clone %s."
            % (unit, st, took, rec["model"], INTERRUPTED if capped else (spend_talk.strip(tail) or "-"), rec["clone"]))
    carry = (" " + restart_said + "." if restart_said else "") if restart else \
        " " + STOP_RESUME_CARRIES + "." if stop_resume_may_carry(st, result) else ""
    if restart:
        text += " Killed by a machine restart: %s." % restart
    text += carry
    clone, seat, item = rec["clone"], rec["seat"], rec["item"]
    cli = os.path.join(clone, "src", "RimMandrake", "rimflow", "cli.py")
    steps = [stop_scope(seat, unit, runner)]     # first: the unit is gone but claude is not
    if steps[0].count("FAILED") >= 2 and re.search(r"now (active|activating|reloading)\b", steps[0]):
        # neither the kill nor the stop took and the scope still runs: claude may still be billing. Not finished: the
        # record stays as it was, so a later finish (the tick's dead-run chore) tries again
        # (RIMMANDRAKE_RETRY_FINISH_WHEN_SCOPE_STOP_FAILED_BILLING)
        rec["finish_blocked"] = {"at": now, "why": steps[0]}
        write_record(rec)
        return 1, "NOT FINISHED %s: %s" % (unit, steps[0])
    if not rec.get("finish_owed") or "model_seconds" not in rec or "tool_seconds" not in rec:
        rec.update(_run_seconds(rec, ended, result))
    if not st.startswith("success ("):   # its last sign of life, once, for the run that carries it on (run_alive.py)
        try:
            import run_alive
            text += " " + run_alive.run_line(rec, now)
        except Exception as e:  # noqa: BLE001  the line never stops the finish
            text += " ALIVE: could not look (%s: %s)." % (type(e).__name__, e)
    owed = left = ""
    got = None
    refused = filing_refusal_lines(unit)     # the run ended with a filing refused and not resolved (filing_gate.py)
    steps.extend(refused)
    if not os.path.isdir(clone):                 # deleted under the run: no clone to note from, the log line still goes
        steps.append("clone gone: no note on the item, nothing published")
    else:
        cap_opt = int(rec.get("continue_on_cap") or 0) > int(rec.get("cap_continues_used") or 0)
        if st.startswith("success (") or (cap_opt and not st.startswith("killed")) or restart or rec.get("direct"):
            # its item still open with nothing said: one plain line, everywhere; and what a continuation would carry on
            got = (item_reader or read_item)(clone, item)
            if isinstance(got, dict) and rec.get("direct"):
                # a direct line: no park, no remainder, no LEFT OPEN form; one plain line when it is still open
                owed = "" if resumes else direct_owed(rec, st, got.get("state"))
                steps.append("direct line " + (got.get("state") or "absent") + (": OWED: " + owed if owed else ""))
            elif isinstance(got, dict) and st.startswith("success ("):
                got, parked = park_to_mod(rec, got, runner, item_reader or read_item, now)
                steps.extend(parked)
                owed = owed_close(dict(rec, result=st), got.get("state"), got.get("notes"))
                steps.append("item " + (got.get("state") or "absent") + (": OWED" if owed else ""))
                try:
                    left = file_remainder(rec, got, run_report(rec), runner)
                except Exception as e:  # noqa: BLE001  the filing never stops the finish; its failure is said
                    left = "remainder FAILED (%s: %s)" % (type(e).__name__, e)
                if left:
                    steps.append(left)
                    text += " " + left[0].upper() + left[1:] + "."
            elif not isinstance(got, dict):
                steps.append("item state UNMEASURED (its clone's ledger could not be read)")
        if owed:
            text += " OWED: " + owed + "."
        text += "".join(" " + x + "." for x in refused)
        r = runner(["python3", cli, "note", item, "--text", text, "--seat", seat, "--why", "detached run ended"],
                   cwd=clone, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)  # budget: class=rimflow
        steps.append("note exit %d" % r.returncode)
        import ledger_landing
        own = "infrastructure/state/ledger/events/%s.jsonl" % seat
        shards = [own] + [p for p in dirty_shards(clone, seat) if p != own]
        r = runner(ledger_landing.publish_argv("ledger: detached run on %s ended" % item, shards),
                   cwd=clone, capture_output=True, text=True, timeout=21600, stdin=subprocess.DEVNULL)  # budget: class=publish
        pub = ((r.stdout or "") + (r.stderr or "")).strip()
        m = re.search(r"PUBLISHED ([0-9a-f]{7,40})", pub)
        steps.append("publish " + (m.group(1)[:10] if m else "exit %d: %s" % (r.returncode, pub)))
    # the hand-off record: the outcome from facts the launcher holds, never from the run's prose (design/specs/
    # 2026-12-06-pipeline-integration/boundary.md). Written for every end, a quiet one too
    try:
        import run_end_wake as RW
        rep_t = RW.report_of({"unit": rec.get("unit"), "result": rec.get("out")})
        rep_full = str((rep_t or {}).get("text") or "") if (rep_t or {}).get("status") == "value" else ""
        said_last = fulltext.clip(" ".join(rep_full.split()), 200, rec["out"]) if rep_full else ""
    except Exception:  # noqa: BLE001  the last words are evidence only
        rep_full, said_last = "", ""
    left_open = left_open_noted((got or {}).get("notes") if isinstance(got, dict) else None, item, rec.get("at") or 0)
    res_file = None
    if os.path.isdir(clone):
        for cand in (os.path.join(clone, "Transient", "RESULT.md"), os.path.join(clone, "RESULT.md")):
            if os.path.isfile(cand):
                res_file = cand
                break
    # The launcher checks the run's result against the template at the joint, the same check the brief tells the run
    # to run (job_result.end_reading; it refuses nothing): its one line goes on the record, the steps and the log line.
    try:
        import job_result as _JR
        rec["result_form"] = _JR.end_reading(result_path=res_file, result_text=rep_full)
    except Exception as e:  # noqa: BLE001  the end is never stopped by its own check
        rec["result_form"] = "RESULT FORM: NOT READ: the check did not load (%s)" % type(e).__name__
    steps.append(rec["result_form"])
    try:        # what the run said of the Truestore pages its brief named (truestore.py count); a run with no page keeps nothing
        with open(rec["brief_file"], encoding="utf-8") as fh:
            given = fh.read()
        said_file = ""
        if res_file:
            with open(res_file, encoding="utf-8", errors="replace") as fh:
                said_file = fh.read()
        _truestore().keep_answer(unit, item, given, said_file + "\n" + rep_full)
    except Exception as e:  # noqa: BLE001  a count never stops the end of a run
        if rec.get("brief_file"):
            steps.append("Truestore pages: the run's answer was not kept (%s: %s)" % (type(e).__name__, e))
    # A faulty form of a run that ended by itself resumes its own session once, for the form only; a second faulty form
    # is logged and not resumed (result_form_repair.py: the Conductor's decision on census gap 6).
    form_fix = form_repair_plan(rec, st, res_file, rep_full, capped, restart)
    if form_fix:
        rec["form_repair"] = form_fix
    continues = bool(form_fix) and not rec.get("direct") and not rec.get("form_repair_of") and isinstance(got, dict)
    form_said = form_repair_line(form_fix, continues)
    if form_said:
        steps.append(form_said)
    # The census matches a kept log line by its record's text. Build that text once before the record is written;
    # end_raw's structured exit facts stay in evidence and still decide the kind and receiver.
    conductor_text = ("%s on %s (%s seat): %s, %d s, %s weighted tokens%s. %s. Output %s. %s. READ: rimflow show %s.%s"
                      % (unit, item, seat, st, took, unmeasured if tokens is None else "{:,}".format(tokens), resumed,
                         fulltext.clip(tail, 200, rec["out"]) or "-", rec["out"],
                         rec["result_form"] + ("; " + form_said if form_said else ""), item,
                         (" OWED: " + owed + "." if owed else "") + "".join(" " + x + "." for x in refused) + carry))
    raw = end_raw(rec, st, got, refused, left_open, capped, restart,
                unlanded_work(clone, runner) if os.path.isdir(clone) else "COULD NOT LOOK (the clone is gone)",
                said_last, now)
    raw["text"] = "DETACHED RUN ENDED: " + conductor_text
    end_rec, end_step = write_end_record(raw, now, result_path=res_file, result_text=rep_full)
    steps.append(end_step)
    import handoff_record as _HR
    line_owed = end_rec is None or _HR.old_line_owed(end_rec)    # the switch back: `handoff_record.py writer detached_helper shadow`
    said = "\n".join(x for x in [owed] + refused if x)      # the wake shows each on its own line
    # a remainder filed is news: it reports. A direct line's end always wakes the Conductor: it is his job
    hush = None if rec.get("direct") else self_closed(rec, st, got, said or left or "")
    if not hush and not line_owed:
        hush = "no log line and no wake: its hand-off record goes to %s (the table has a program for it)" % end_rec.get("to")
    if hush:    # it closed its own ticket: the item note above is its record; no log line, no wake, nothing to relay
        rec["quiet_end"] = hush
        steps.append(hush)
    _class_end(rec, st, got, owed, refused, left, restart, not hush)     # silent, beside the delivery (run_end_class.py)
    # the line is kept on the record: a host without this machine's Conductor log (SteveDesktop) has its line relayed
    # from there by Archmagi's run_alive beat (run_host.relay_ends; RIMMANDRAKE_LOG_STEVE_RUN_ENDS_FOR_CONDUCTOR_EIGHT_UNREAD)
    rec["conductor_text"] = None if hush else conductor_text
    if not hush:      # the wake first: the window's log watcher leaves out the line of an end that a wake carries
        quiet = wake_skip(rec, said)
        steps.append(quiet or wake_conductor(unit, st, rec["out"], item, seat, waker, said))
        try:
            path = conductor_line(rec["conductor_text"], now, log_path, record=end_rec)
            steps.append("conductor log " + path)
        except Exception as e:  # noqa: BLE001
            steps.append("conductor log FAILED: %s" % e)
    rec.pop("finish_owed", None)
    if restart:
        rec["restart_kill"] = restart
    rec.update(status="finished", ended=ended, result=st, tokens=tokens, token_unit=RL.TOKEN_UNIT, steps=steps,
               cost_usd=usd if usd is not None else "UNMEASURED", cost_how=how, owed_close=owed,
               filing_refusals=refused, **split)
    write_record(rec)
    _journal_detached_end(rec, unit, st, got, refused, left_open, capped, restart, owed, tokens, ended,
                          res_file=res_file, rep_full=rep_full)
    if (form_fix or {}).get("second"):     # the second faulty form: logged on its own line, never hushed, not resumed
        try:
            conductor_line("%s on %s: %s. %s" % (unit, item, form_said, rec["result_form"]), now, log_path,
                           head="FORM REPAIR")
        except Exception as e:  # noqa: BLE001
            steps.append("FORM REPAIR conductor log FAILED: %s" % e)
    if rec.get("form_repair_of"):     # a form repair does the form only: no continuation, no second repair
        steps.append("continue: none, a form repair run (of %s) does the form only" % rec["form_repair_of"])
        rec["steps"] = steps
        write_record(rec)
    elif rec.get("direct"):       # one worker holds a direct line from its start to its end: no new run is started
        steps.append(form_repair_start(unit, form_fix) or (restart_said if resumes else DIRECT_NO_CONTINUE))
        rec = read_record(unit) or rec
        rec["steps"] = steps
        write_record(rec)
    elif isinstance(got, dict):   # work left: ONE continuation, its own unit (RIMMANDRAKE_CONTINUE_LEFT_OPEN_RUNS_WITHOUT_A_HAND_RELAUNCH)
        try:
            import left_open_continue as LOC
            p, line = LOC.at_finish(read_record(unit) or rec, got, clone, now, runner, continuer, states_reader,
                                    gates=plan_gates)
        except Exception as e:  # noqa: BLE001  the run is finished; a continuation that cannot be planned is said
            p, line = {}, "continue FAILED: %s: %s" % (type(e).__name__, e)
        steps.append(line)
        if (form_fix or {}).get("act") == "resume" and (p or {}).get("act") == "continue":
            form_repair_carried(unit)       # the continuation writes the RESULT again; its own end is checked
        else:
            started = form_repair_start(unit, form_fix)
            if started:
                steps.append(started)
        rec = read_record(unit) or rec      # fresh: the continuation step may already have written to it
        rec["steps"] = steps
        write_record(rec)
    else:
        started = form_repair_start(unit, form_fix)
        if started:
            steps.append(started)
            rec = read_record(unit) or rec
            rec["steps"] = steps
            write_record(rec)
    return 0, "FINISHED %s: %s" % (unit, "; ".join(steps))


def form_repair_plan(rec, st, res_file, rep_full, capped, restart):
    """-> result_form_repair.decide's plan for this end, or None. Never raises: a plan that cannot be made is a plan
    whose act is none, with its cause."""
    try:
        import job_result as _JR
        import result_form_repair as _RFR
        return _RFR.decide(rec, st, rec.get("result_form"),
                           _JR.end_faults(result_path=res_file, result_text=rep_full), capped, restart)
    except Exception as e:  # noqa: BLE001  the end is never stopped by its form repair
        return {"act": "none", "why": "the form repair could not decide (%s: %s)" % (type(e).__name__, e),
                "form": rec.get("result_form")}


def form_repair_line(plan, continues=False):
    """-> the plan's one line, or "" (none planned). continues: a left-open continuation may still take its place."""
    if not plan:
        return ""
    try:
        import result_form_repair as _RFR
        said = _RFR.line(plan)
    except Exception as e:  # noqa: BLE001
        return "FORM REPAIR: line not made (%s: %s)" % (type(e).__name__, e)
    return said + (" when no continuation carries the work on" if continues and plan.get("act") == "resume" else "")


def form_repair_start(unit, plan):
    """Start the form repair's step unit when the plan resumes (the plan is already on the record). -> its line, or ""."""
    if (plan or {}).get("act") != "resume":
        return ""
    try:
        import result_form_repair as _RFR
        r = read_record(unit)
        said = _RFR.kick(r if r and r.get("form_repair") else dict(r or {}, unit=unit, form_repair=plan))
    except Exception as e:  # noqa: BLE001  the run is finished; a step that cannot start is said
        said = "FORM REPAIR: step NOT started: %s: %s" % (type(e).__name__, e)
    r = read_record(unit)
    if r and r.get("form_repair"):
        r["form_repair"]["kick"] = said
        write_record(r)
    return said


def form_repair_carried(unit):
    """A continuation carries the run on: its form is not repaired here (the plan on the record says so)."""
    r = read_record(unit)
    if r and (r.get("form_repair") or {}).get("act") == "resume":
        r["form_repair"].update(act="none", why="a left-open continuation carries the work on: it writes the RESULT "
                                                "again, and its own end is checked")
        write_record(r)


def _class_end(rec, st, got, owed, refused, left, restart, delivered):
    """Write the class of this end beside today's delivery and keep it on the record (the relay copies it). Never
    raises and changes nothing that is delivered (design/specs/2026-12-04-run-end-class/boundary.md)."""
    try:
        import run_end_class as REC
        import run_end_wake as RW
        rep = RW.report_of({"unit": rec.get("unit"), "result": rec.get("out")})
        notes = (got or {}).get("notes") if isinstance(got, dict) else None
        facts = REC.facts_of_finish(rec, st, got, owed, refused, left, restart, rep,
                                    left_open_noted(notes, rec.get("item"), rec.get("at") or 0))
        row = REC.note_end(facts, delivered)
        if row:
            rec["end_class"] = {"class": row["class"], "reasons": row["reasons"], "rule": row["rule"]}
    except Exception:  # noqa: BLE001 - classing changes no delivery
        pass


def self_closed(rec, st, got, said=""):
    """-> the step line when the run's end reaches nobody, else None: it ended success, its clone's ledger shows its item
    `done` by a close that this run wrote (the close event's role_unit), nothing is owed or refused (`said`), and its
    last message is readable and names no LEFT OPEN: or OWED (run_end_wake.needs_hand). A failure, a stop, LEFT OPEN,
    an item another run closed and an end whose ledger or report cannot be read still reach the Conductor
    (design/specs/2026-12-01-slender-pipeline/gates/boundary.md: a run that closed its own ticket reports nothing)."""
    if said or not str(st).startswith("success (") or not isinstance(got, dict) or got.get("state") != "done":
        return None
    closer = (got.get("rest") or {}).get("unit")
    if not closer or closer != rec.get("unit"):
        return None
    try:
        import run_end_wake as RW
        rep = RW.report_of({"unit": rec.get("unit"), "result": rec.get("out")})
        if RW.needs_hand({"state": st, "owed": said}, rep):
            return None
    except Exception:  # noqa: BLE001 - a report that cannot be read is no proof of a clean self-close
        return None
    return "quiet: it closed its own ticket %s; no Conductor log line and no wake (its item note stands)" % rec.get("item")


def filing_refusal_lines(unit):
    """-> one line per filing refusal of the run that it did not resolve (filing_gate.run_end_lines), or the one line
    "filing refusals: could not look (<why>)". Never raises: the finish goes on."""
    try:
        import filing_gate
        return filing_gate.run_end_lines(unit, state_dir())
    except Exception as e:  # noqa: BLE001
        return ["filing refusals: could not look (%s: %s)" % (type(e).__name__, e)]


def run_wakes(rec, owed=""):
    """-> whether this run's end wakes the Conductor window. The standing scan's runs do not: each is routine, and a wake
    costs the window tokens (quiet_scan.py says its own stop). One that owes something does."""
    return bool(owed) or rec.get("next_act_owner") != "quiet_scan"


def parent_of(env):
    """-> the detached run that this launch runs inside (its RM_DETACHED_UNIT), or None from a window or a timer."""
    return (env or {}).get("RM_DETACHED_UNIT") or None


def wake_skip(rec, owed=""):
    """-> the step line when this run's end wakes no window, else None. A run launched by a detached run that still runs
    reports to that run, which reads its record and its item note: 5 probe wakes in 11 minutes, 2026-11-26, each one a
    whole-context read in the Conductor window for nothing (RIMMANDRAKE_SPARE_CONDUCTOR_PROBE_WAKES_FIVE_IN_ELEVEN_MINUTES).
    When that run has ended, nobody reads it there, so it wakes the window as any run."""
    parent = rec.get("parent_unit")
    if parent and parent != rec.get("unit"):
        prec = read_record(parent)      # no record: read as ended, so the probe wakes (the page's DOES NOT SURVIVE)
        if isinstance(prec, dict) and prec.get("status") in ("launching", "running"):
            return "wake: none, its launching run %s still runs and reads it (the log line stands)" % parent
    if not run_wakes(rec, owed):
        return "wake: none for a scan run (the log line stands)"
    return None


def wake_conductor(unit, st, out, item, seat, waker=None, owed=""):
    """A run of the Conductor's seat wakes the live Conductor window with its result and its owed line (run_end_wake.py;
    RIMMANDRAKE_WAKE_CONDUCTOR_ON_RUN_END_LOG_ONLY_TODAY). A test process never posts to the real one: it passes a
    waker. -> the step's line."""
    if seat != "BENCH":
        return "wake: not the Conductor's seat"
    try:
        import conductor_log_guard
        if waker is None:
            if conductor_log_guard.under_test():
                return "wake: skipped under a selftest"
            import run_end_wake
            waker = run_end_wake.post
        p = waker(unit, st, out, item, owed)
        return "wake " + (p if p else "none: no live Conductor window (the log line stands)")
    except Exception as e:  # noqa: BLE001 - the run is finished; the log line is its record
        return "wake FAILED: %s: %s" % (type(e).__name__, e)


def status(show_all=False, runner=subprocess.run):
    import role_launch as RL
    lines = []
    for rec in all_records():
        if rec.get("status") == "finished" and not show_all:
            continue
        st = rec.get("status")
        if rec.get("host"):
            live = "on " + game_names.show_machine(rec["host"])
            if st in ("launching", "running") or remote_end_pending(rec):
                st = remote_live_status(rec, runner)
                if st == UNIT_COULD_NOT_LOOK:
                    st = "COULD NOT LOOK"
                elif st == "dead":
                    st = "DEAD (the host has no live unit or end record)"
                elif st == "running" and rec.get("pending_receipt"):
                    st = "host unit active (attempt receipt found)"
        else:
            live = RL.unit_state(rec["unit"], runner=runner) if st != "finished" else "-"
        if not rec.get("host") and live in DEAD_STATES and (st == "running" or (st == "launching" and time.time() - (rec.get("at") or 0) >= LAUNCH_GRACE_S)):
            st = "DEAD (unit %s, finish never ran: detached_helper.py finish --unit %s)" % (live, rec["unit"])
        lines.append("%s  %s  %s  item %s  %s  started %s" % (rec["unit"], st, live, rec["item"],
                                                               rec.get("model"), iso(rec["at"])))
        if st in ("launching", "running"):
            import run_alive
            lines.append("    " + run_alive.status_text(rec["unit"]))
    return "\n".join(lines) or "no detached runs" + ("" if show_all else " running (--all lists finished ones)")


def host_resume_fault(args):
    """-> why a --resume cannot run on the --host machine, or None. Pure."""
    if not getattr(args, "resume", None):
        return None
    shown = game_names.show_machine(args.host)
    return ("REFUSED: --resume %s cannot run with --host %s (the session transcript is on this machine; "
            "omit --host to resume here, or omit --resume to start fresh on %s)" % (args.resume, shown, shown))


def launch_on_host(args, brief, env, runner=subprocess.run, reader=None, origin=None, extra=None):
    """`launch --host H`: the host's own launcher runs it (run_host.py); this machine keeps a record naming host, unit
    and item. -> rc: 0 started, 2 refused (one is a live run on the item, here or on a host: ONE_RUN; or the item is not
    on origin/main), 5 could not look, else the host's rc. Held under the item's clone lock from the record read to this
    machine's record of the run, as a launch here holds it from its holder check to its record: so a launch here and one
    on a host never both start. `origin(item)` -> refusal text or None: the gate I6 a launch here passes (origin_gate;
    a test's fake runner gets none unless it passes one). The host's clone syncs to origin/main, so an item filed here
    whose publish lost its push reached the host and was refused there as "not a ledger item", a form refusal; here it
    reads "is not on origin/main", which the tick retries (RIMMANDRAKE_REPAIR_EXPLOSIVEKNOCKBACK_FORM_REFUSAL_AT_RUN_TWO,
    2026-12-11)."""
    bad_env = [k for k in (env or {}) if not re.match(r"^RM_[A-Z0-9_]+$", str(k))]
    if bad_env:
        print("REFUSED: --env takes RM_ variables only, not %s" % ", ".join(bad_env))
        return 2
    shown = game_names.show_machine(args.host)
    if resumed := host_resume_fault(args):
        print(resumed)
        return 2
    if getattr(args, "clone", None):
        print("REFUSED: --clone %s cannot run with --host %s (a host run uses its own clone on %s; "
              "omit --host to use this clone here, or publish and omit --clone)"
              % (args.clone, shown, shown))
        return 2
    if getattr(args, "budget_usd", None) is None:
        print("REFUSED: a spend cap is required: --budget-usd <USD> sized to this job, or --budget-usd 0 for "
              "none; there is no default (design/specs/2026-11-19-launch-spend-cap/boundary.md)")
        return 2
    if args.budget_usd < 0:
        print("REFUSED: --budget-usd %g is negative (0 = no cap)" % args.budget_usd)
        return 2
    dest = os.path.join(pool_root(), "clones", args.item + ".det")
    try:
        with clone_lock(dest):
            twin = item_held(args.item, runner=runner)
            if twin:
                print(twin)
                return 2
            claim = router_claim_refusal(args.item, env) if runner is subprocess.run else None
            if claim:
                print("REFUSED: " + claim)
                return 2
            if origin is None and runner is subprocess.run:
                origin = lambda item: origin_gate(item, seat=str(args.seat or "").upper() or None)  # noqa: E731
            unpublished = origin(args.item) if origin else None
            if unpublished:
                print(unpublished)
                return 2
            return _launch_on_host(args, brief, env, runner, reader, extra=extra)
    finally:
        if not os.path.isdir(dest):     # no clone of the item stands here: its lock file goes too
            drop_clone_lock(dest)


# The hand passes a launch here carries onto this machine's record of a run on a host, as a run here carries them: the
# Conductor reads the order here (Archmagi's record of three ordered runs on SteveDesktop held no trace of it, 2026-12-15)
HOST_RECORD_PASSES = ("ordered_fix", "despite_off", "despite_park")


def _launch_on_host(args, brief, env, runner, reader, extra=None):
    import tempfile
    import run_host
    from pathlib import Path

    env = dict(env or {})
    picked = env.get("RM_PICKED_ACCOUNT") or os.environ.get("RM_PICKED_ACCOUNT")
    facts = (reader or run_host.read_facts)(args.host, args.item, picked)
    attempt = env.setdefault("RM_ATTEMPT_ID", uuid.uuid4().hex)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", attempt):
        print("REFUSED: invalid launch attempt ID")
        return 2
    if picked and facts.get("account") and facts["account"] != picked and own_meter(args.model):
        facts = dict(facts, account=picked)     # the host's launcher binds the run to that account's vault there
    if account := facts.get("account"):
        env.setdefault("RM_PICKED_ACCOUNT", account)
    why_chosen = _clean_why(getattr(args, "why_chosen", None))
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as fh:
        fh.write(brief)
    try:
        pl = run_host.plan(args.host, args.item, fh.name, facts, model=args.model, budget=args.budget_usd,
                           seat=args.seat.upper(), next_act_owner=args.next_act_owner,
                           env=["%s=%s" % kv for kv in env.items()], effort=args.effort,
                           by_program=getattr(args, "by_program", None),
                           despite_load=getattr(args, "despite_load", None),
                           despite_park=getattr(args, "despite_park", None),
                           despite_off=getattr(args, "despite_off", None),
                           ordered_fix=getattr(args, "ordered_fix", None),
                           why_chosen=why_chosen, role_unit=os.environ.get("RM_ROLE_UNIT"))
        print("%s: %s" % (pl["verdict"], pl["why"]))
        if pl["verdict"] != "REMOTE":
            return 2 if pl["verdict"] == "REFUSED" else 5
        pending = "rm-attempt-" + attempt
        marker = run_host.record(args.host, args.item, pending, args.model, args.budget_usd, seat=args.seat.upper(),
                                 next_act_owner=args.next_act_owner, env=env, account=account, attempt=attempt)
        write_record(dict(marker, status="launching", pending_receipt=True))
        with open(fh.name, encoding="utf-8") as stdin:
            r = runner(pl["argv"], stdin=stdin, capture_output=True, text=True, timeout=10800)  # budget: class=launch (hang guard; its remote command now runs ./sync: 6.6 s measured 2026-11-25, ssh to SteveDesktop with a real update)
    finally:
        os.unlink(fh.name)
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    pending_path = Path(record_path(pending))
    sync_failed = r.returncode == run_host.SYNC_RC and run_host.SYNC_FAILED in out
    if sync_failed or r.returncode == 2:    # the host's sync failed or its launcher refused this request
        pending_path.unlink(missing_ok=True)
        if not sync_failed:
            args.host_refusal = out     # main queues a refusal that room ends (its own load line there)
        print(out)
        return 5 if sync_failed else 2
    unit = run_host.parse_unit(r.stdout) if r.returncode == 0 else None
    if not unit:
        recovered = run_host.lookup_attempt(args.host, attempt, runner=runner)
        if recovered.kind == "value":
            host_status = recovered.value.get("status")
            if host_status in run_host.FAILED_LAUNCH:
                pending_path.unlink(missing_ok=True)
                print("%s on %s: %s" % (host_status.upper(), game_names.show_machine(args.host), recovered.value.get("why") or out))
                return run_host.FAILED_LAUNCH[host_status]
            unit, account = recovered.value["unit"], recovered.value.get("account")
            out += "\nRecovered host receipt for " + attempt
        elif recovered.kind == "empty" and r.returncode == run_host.FAILED_LAUNCH["launch_failed"]:
            # the host's launcher exited 1 before it wrote a record (its pool refused the clone) and its records hold no
            # such attempt: nothing runs there and nothing will. The marker ends now, or it held the item `launching`
            # (7:16 AM PST 2026-12-04, RIMMANDRAKE_RESTORE_STEVEDESKTOP_CLONE_ROOM_POOL_REFUSES_NEW_RUNS). A lost ssh
            # reply (255) is not this: its host may still be writing the record.
            write_record(dict(marker, status="launch_failed", pending_receipt=True,
                              why="the host's launcher exited 1 and recorded no run for attempt %s: %s" % (attempt, out)))
            print("LAUNCH_FAILED on %s: %s" % (game_names.show_machine(args.host), out))
            return run_host.FAILED_LAUNCH["launch_failed"]
    if unit:
        rec = run_host.record(args.host, args.item, unit, args.model, args.budget_usd, seat=args.seat.upper(),
                              next_act_owner=args.next_act_owner, env=env, account=account, attempt=attempt)
        if why_chosen:
            rec["why_chosen"] = why_chosen
        rec.update({k: (extra or {})[k] for k in HOST_RECORD_PASSES if (extra or {}).get(k)})
        write_record(rec)
        jrec = dict(rec, effort=args.effort or effort_of(rec),
                    **({"by_program": args.by_program} if getattr(args, "by_program", None) else {}),
                    **({"direct": args.direct.strip()} if getattr(args, "direct", None) else {}))
        _journal_detached_start(jrec, unit, rec.get("at") or time.time(), machine=args.host)
        pending_path.unlink(missing_ok=True)
        print("DETACHED %s\nREMOTE on %s, record %s\n%s" % (unit, game_names.show_machine(args.host), record_path(unit), out))
        return 0
    print("COULD NOT LOOK: awaiting host launch receipt for %s\n%s" % (attempt, out))
    return 5


READ_ONLY_ENV = "RM_READ_ONLY"   # a run declared read-only at launch holds no in-game visit (visit_first.py, line 5)


def env_of(args):
    """-> the launch's RM_ variables: each --env, --agent's name, and RM_READ_ONLY=1 for --read-only."""
    env = dict(kv.partition("=")[::2] for kv in args.env or [])
    if getattr(args, "agent", None):
        env[AGENT_ENV] = args.agent
    if getattr(args, "read_only", False):
        env[READ_ONLY_ENV] = "1"
    return env


LOAD_READER = None      # a test's stand-in for machine_line.read_local (a reading dict, or {"could_not_look": why})


def despite_load_note_text(unit, why, load_reading):
    """-> ledger note text for a launch started over the machine's load line with --despite-load
    (RIMMANDRAKE_RECORD_DESPITE_LOAD_LAUNCH_IN_LEDGER_NOT_RUN_FILE_ONLY)."""
    if isinstance(load_reading, dict) and all(k in load_reading for k in ("load1", "load5", "load15")):
        load_str = "1 min %.1f, 5 min %.1f, 15 min %.1f" % (
            float(load_reading["load1"]), float(load_reading["load5"]), float(load_reading["load15"]))
        cores = load_reading.get("cores")
        if cores:
            import machine_line
            load_str = "%s; averages %s" % (machine_line.per_cpu_text(
                max(float(load_reading["load1"]), float(load_reading["load5"])), int(cores)), load_str)
    else:
        load_str = "UNMEASURED (%s)" % (load_reading,)
    return "DETACHED run %s launched with --despite-load (%s): %s" % (unit, load_str, why)


def record_despite_load_note(rec, unit, clone, root, runner):
    """Write one ledger `note` event on `rec['item']` in the run's clone, recording a `--despite-load` launch with its
    reason and three load readings. It is not published here: the launcher, and on a remote launch the list tick
    behind it, waited 3.5 min for that publish after the run had started (Guardian, 2026-12-24, twice in one tick). The
    note lies in the seat's shard, which the run's next ledger landing takes, and finish at the latest. Never fails an
    already-started run: records status on the run record and returns a warning line on failure (None on success)."""
    why = (rec.get("despite_load") or "").strip()
    if not why:
        return None
    cli = os.path.join(clone, "src", "RimMandrake", "rimflow", "cli.py")
    text = despite_load_note_text(unit, why, rec.get("load_at_launch"))
    argv = ["python3", cli, "note", rec["item"], "--text", text, "--seat", rec["seat"],
            "--why", "detached launch over load line"]
    # The caller's seat can differ from the launched run's. rimflow resolves the environment before --seat.
    env = dict(os.environ, RIMFLOW_SEAT=rec["seat"])
    warn = None
    try:
        r = runner(argv, cwd=clone, env=env, capture_output=True, text=True,
                   timeout=300, stdin=subprocess.DEVNULL)  # budget: class=rimflow
    except (OSError, subprocess.SubprocessError) as e:
        status = "failed (%s: %s)" % (type(e).__name__, e)
        warn = "WARNING: --despite-load ledger note %s" % status
    else:
        out = ((r.stdout or "") + (r.stderr or "")).strip()
        if r.returncode == 0:
            status = "written; it lands with the run's next ledger landing"
        else:
            tail = " | ".join(ln.strip() for ln in out.splitlines()[-2:]) or "no output"
            status = "failed (exit %d: %s)" % (r.returncode, tail)
            warn = "WARNING: --despite-load ledger note %s" % status
    latest = read_record(unit, root) or rec
    latest["despite_load_note"] = status
    try:
        write_record(latest, root)
    except OSError:
        pass
    return warn


def hand_load_hold(args, reader=None):
    """-> (held text or None, note or None, extra fields for the run's record). A hand launch (no --by-program) on this
    machine holds while its load is at or over the machine's line (machine_line.hand_hold: list_dispatch.json
    machine_load_per_core times the cores, the lane gate's own line); --despite-load WHY launches anyway, keeps WHY and
    the reading on the run record, and writes one ledger note on the item (record_despite_load_note). A program's launch passed its own load gate and is never held here. A load that cannot be
    read is said and the launch goes on. With no stand-in reader, a test's stand-in launch() reads no machine.
    Page: design/specs/2026-11-29-hand-launch-load-hold/boundary.md."""
    import machine_line as ML
    import socket
    if getattr(args, "by_program", None):
        return None, None, {}
    reader = reader or LOAD_READER
    if reader is None:
        if launch is not OWN_LAUNCH:    # a test's stand-in starts nothing: the real machine's load is no fixture
            return None, None, {}
        reader = ML.read_local
    r = reader()
    held, note = ML.hand_hold(r, host=socket.gethostname() or "this machine")
    why = (getattr(args, "despite_load", None) or "").strip()
    if held and why:
        return None, "NOTE: %s %r passed the machine's load line hold. %s" % (ML.FLAG, why, held), {
            "despite_load": why, "load_at_launch": r}
    return held, note, {}


def hand_off_pass(args, env=None):
    """-> (refusal or None, extra fields for the run's record). --despite-off WHY is the Conductor window's (or the
    owner's) hand launch past a control off of `all` or of the run's family: control admits the run by a `despite_off`
    act of its own and no switch moves, so no lane starts in a gap (item
    RIMMANDRAKE_LET_CONDUCTOR_LAUNCH_PAST_ALL_OFF_LANE_LEAKED_TWO). A launched run (RM_ROLE_UNIT), a seat that is not the
    Conductor's or the owner's, and a program's launch (--by-program) are refused with the flag. Pure but for env."""
    import principal
    why = (getattr(args, "despite_off", None) or "").strip()
    if not why:
        return None, {}
    if getattr(args, "by_program", None):
        return ("REFUSED: --despite-off %r: a program's launch (%s) never passes an off; only the Conductor window's "
                "hand launch gives this flag" % (why, args.by_program)), {}
    if principal.who(env=env, seat=getattr(args, "seat", None)) is None:
        return ("REFUSED: --despite-off %r: a launched run (%s), or a seat that is not the Conductor window or the "
                "owner, never gives this flag" % (why, (env or os.environ).get("RM_ROLE_UNIT") or "seat %s"
                                                   % getattr(args, "seat", None))), {}
    return None, {"despite_off": why}


def hand_order_pass(args, env=None):
    """-> (refusal or None, extra fields for the run's record). --ordered-fix WHY is the Conductor window's (or the
    owner's) order of a fix on a mod that a control off or the one-mod rule keeps from starting: the record carries
    {why, by} and control admits the run past the control off of its own mods by an ordered_fix act; the gates inside
    the run (./tweak, the fresh reader) read the same order from the run's admitted spec (control.gate_order). A
    launched run (RM_ROLE_UNIT), a seat that is not the Conductor's or the owner's, and a program's launch
    (--by-program) are refused with the flag. Item RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD. Pure but
    for env."""
    import principal
    why = (getattr(args, "ordered_fix", None) or "").strip()
    if not why:
        return None, {}
    if getattr(args, "by_program", None):
        return ("REFUSED: --ordered-fix %r: a program's launch (%s) never carries an order; only the Conductor window's "
                "hand launch gives this flag" % (why, args.by_program)), {}
    by = principal.who(env=env, seat=getattr(args, "seat", None))
    if by is None:
        return ("REFUSED: --ordered-fix %r: a launched run (%s), or a seat that is not the Conductor window or the "
                "owner, never gives this flag" % (why, (env or os.environ).get("RM_ROLE_UNIT") or "seat %s"
                                                   % getattr(args, "seat", None))), {}
    return None, {"ordered_fix": {"why": why, "by": by}}


def launch_order(args, reader=None, env=None):
    """-> {"launch_order": {why, by}} for the run's record, or {}. A hand launch from the Conductor window (or the
    owner's) with no --ordered-fix IS the Conductor's order of the run's own fix: the record carries it, with the line's
    one-line job or the item's title as WHY, so ./tweak and the fresh reader inside the run pass a `pipe off <Mod>` of
    the brief's mods (control.gate_order). Admission, the start check and a later off never read it, and it never
    passes a stop that carries his words or his hold. A program's launch (--by-program) and any other seat or launched
    run get none. Two runs the Conductor launched on 2026-12-15 (Pyrelands, LeaningScrub) ended FRESH READ: NOT RUN
    for want of the flag, and the Conductor ordered each read by hand. Item
    RIMMANDRAKE_A_WORKER_THE_CONDUCTOR_WINDOW_LAUNCHES_ON_A_PIPE. `reader`: the launch's one ledger read (-> items)."""
    import principal
    if (getattr(args, "ordered_fix", None) or "").strip() or getattr(args, "by_program", None):
        return {}
    by = principal.who(env=env, seat=getattr(args, "seat", None))
    if by is None:
        return {}
    what = (getattr(args, "direct", None) or "").strip()
    item = getattr(args, "item", None)
    if not what and item:
        title = None
        if reader is not None:
            try:
                it = (reader() or {}).get(item)
                title = getattr(it, "title", None) or (it.get("title") if isinstance(it, dict) else None)
            except Exception:   # noqa: BLE001 - a ledger that cannot be read leaves the item's name as the WHY
                title = None
        what = "%s (%s)" % (title, item) if title else item
    if not what:
        return {}
    return {"launch_order": {"why": "%s launch: %s" % ("Conductor" if by == "conductor" else "owner", what), "by": by}}


# A repo path of a mod's files in a brief: src/<Tier>/<Mod>/... or design/concepts/<Mod>/..., bare or inside a clone's
# absolute path (/home/mandrake/rm/bench/src/...). fresh_read_beside._mod_of_rel decides the mod, as the fresh reader does.
# A folder keeps its trailing slash: `src/RimMandrake/Ignition/` names Ignition, the bare `src/RimMandrake/Ignition` names
# no mod (RIMMANDRAKE_A_HAND_LAUNCH_WITH_ORDERED_FIX_THAT_RUNS_REMOTE).
BRIEF_PATH = re.compile(r"(?<![\w.-])(?:src|design/concepts)/[\w.-]+/[\w./-]*[\w-]/?")


def brief_mods(brief):
    """-> the mods whose files `brief` names, sorted: each repo path in it, read by the fresh reader's own reading
    (fresh_read_beside._mod_of_rel), so the launch and the run's gates name the same mods. Pure but for disk reads."""
    import fresh_read_beside as FRB
    mods = set()
    for m in BRIEF_PATH.finditer(brief or ""):
        mod = FRB._mod_of_rel(m.group(0))
        if mod:
            mods.add(mod)
    return sorted(mods)


def brief_off_note(args, brief, env=None, holds=None):
    """-> (note or None, the brief's mods). A hand launch from the Conductor window (or the owner's) whose brief names
    files of a mod that `pipe off <Mod>` holds, with no --ordered-fix, is told at launch that its launch order
    (launch_order) passes that off in the run's ./tweak and fresh read, and that an off with his words does not (three
    workers on 2026-12-14 landed a fix and could not run their own fresh read). A mod he holds is named too:
    no order passes his hold. The launch goes on either way. A hold store that cannot be read is said, never read as
    "no off". A program's launch and a launched run get no note. `holds`: a test's stand-in for mod_owner_hold.load.
    With --ordered-fix, main() writes the returned mods on the order, so the run's gates cover them
    (control.gate_order). Item RIMMANDRAKE_MAKE_DETACHED_HELPER_PY_LAUNCH_FROM_THE_CONDUCTOR."""
    import principal
    if getattr(args, "by_program", None) or principal.who(env=env, seat=getattr(args, "seat", None)) is None:
        return None, []
    mods = brief_mods(brief)
    import mod_owner_hold as MOH
    try:
        loaded = (holds or MOH.load)()
    except MOH.Unreadable as e:
        if not mods:
            return None, mods
        return ("NOTE: the brief names files of %s; whether a pipe off holds them could not be read (%s). If one does, "
                "the run's ./tweak and fresh read will be refused without --ordered-fix \"<why>\"" % (
                    ", ".join(mods), e)), mods
    # a switched-off mod the brief names in prose ("Gimme Some Slack walk fault") is one of its mods too: the order must cover
    # it, or the run's gates refuse its fresh read (RIMMANDRAKE_A_HAND_LAUNCH_WITH_ORDERED_FIX_THAT_RUNS_REMOTE)
    mods = sorted(set(mods) | {str(h.get("mod") or k) for k, h in (loaded or {}).items()
                               if h and h.get("control") and _names_mod(brief, h.get("mod") or k)})
    held = [(m, loaded.get(MOH.key(m))) for m in mods]
    offs = [(m, h) for m, h in held if h and h.get("control")]
    his = [(m, h) for m, h in held if h and not h.get("control")]
    lines = []
    all_offs = sorted(str(h.get("mod") or k) for k, h in (loaded or {}).items() if h and h.get("control"))
    if (getattr(args, "ordered_fix", None) or "").strip() and not offs and all_offs:
        lines.append(
            "WARNING: this order covers no switched-off mod: the brief names none of %s by its folder "
            "(src/<Tier>/<Mod>/) or its name, so the run's ./tweak and fresh read of such a mod will be refused. Name "
            "the mod in the brief and launch again" % ", ".join(all_offs))
    if offs and not (getattr(args, "ordered_fix", None) or "").strip():
        # the hand launch carries its own launch order (launch_order): the run's gates pass these offs by it
        lines.append(
            "NOTE: the brief names files of %s, switched off: %s. This launch is the order: the run's ./tweak and its "
            "fresh read of those files pass that off by it (an off with his words and his hold still refuse; for "
            "such an off, read the fix from the Conductor window: fresh_reader.py read --ordered \"<why>\" --fix "
            "<sha> <paths>)" % (
                ", ".join(m for m, _ in offs), "; ".join("%s %s" % (m, MOH.status(h)) for m, h in offs)))
    for m, h in his:
        lines.append("WARNING: the brief names files of %s: %s. No order passes his hold: the run cannot land or read "
                     "them" % (m, MOH.status(h)))
    return ("\n".join(lines) or None), mods


def _names_mod(text, mod):
    """-> True when `text` names `mod` (key form or CamelCase words, any case, any space, _ or - between the words) as
    a whole word: GimmeSomeSlack is named by "Gimme Some Slack walk fault", Ignition not by "ignitions". Pure."""
    words = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", str(mod or ""))
    if not words:
        return False
    return re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % r"[\s_-]*".join(map(re.escape, words)), text or "",
                     re.I) is not None


PARK_READER = None      # a test's stand-in for start_check.read_items (-> the ledger's items, or raises)


def hand_park_hold(args, reader=None, now=None, env=None):
    """-> (held text or None, extra fields for the run's record, env for the run). A hand launch (no --by-program) of a
    parked ticket (a block that holds, a dated wait ahead or unreadable: start_check, the one answer of every launcher)
    is refused with the reason and its path to pass; --despite-park WHY launches it anyway (the Conductor window or the
    owner only): the record keeps WHY and the park, and the run's own `rimflow claim` of that one ticket passes the door
    (RM_START_DESPITE_PARK). A program's launch is decided by the program, never held here. A ledger that cannot be
    read holds the launch, named. Page: design/specs/2026-11-30-one-start-check/boundary.md."""
    import principal
    import start_check as SC
    if getattr(args, "by_program", None):
        return None, {}, {}
    why = (getattr(args, "despite_park", None) or "").strip()
    if why and principal.who(env=env) is None:
        return ("REFUSED: %s %r: a launched run, or a seat that is not the Conductor window or the owner, never gives "
                "this flag" % (SC.FLAG, why)), {}, {}
    try:
        items = (reader or PARK_READER or SC.read_items)()
    except Exception as e:  # noqa: BLE001 - could not look: the hand launch holds, and says so
        if why:
            return None, {"despite_park": why, "park": "UNMEASURED: the ledger could not be read (%s)" % e}, {
                SC.ENV: "%s: %s" % (args.item, why)}
        return ("REFUSED: a hand launch of %s: the ledger could not be read (%s: %s), so whether the ticket is parked "
                "is unknown. Give %s \"<why it starts anyway>\" to launch it." % (args.item, type(e).__name__, e,
                                                                                SC.FLAG)), {}, {}
    it = items.get(args.item)
    # the order to a provider is order_hold's (it refused before this, and nothing passes it): read the other parks
    p = SC.check(items, it, time.time() if now is None else now, getattr(it, "provider", None))
    if p is None:
        return None, {}, {}
    if why:
        return None, {"despite_park": why, "park": p.why}, {SC.ENV: "%s: %s" % (args.item, why)}
    return SC.refusal(args.item, p, "a hand launch"), {}, {}


def hand_game_mods(args, env, reader=None, modset=None, prose=None):
    """-> (refusal or None, extra fields for the run's record). A hand launch (no --by-program) that names neither its
    mod (RM_CONTROL_MOD) nor its kind of work (RM_CONTROL_WORK) records the mods whose game work its ticket is
    (list_dispatch.work_mods) as game_mods; control_spec hands them to control's one read (the one-mod rule, a hold, a
    `pipe off <Mod>`), which decides the launch. A ticket whose mod reading cannot be made is refused here, with its
    path to pass. Page: design/specs/2026-12-02-noon-holds-off/boundary.md, promise
    a-hand-launch-carries-its-ticket-mods-to-the-one-read."""
    env = env or {}
    if getattr(args, "by_program", None) or env.get("RM_CONTROL_MOD") or env.get("RM_CONTROL_WORK"):
        return None, {}
    import list_dispatch as LD
    import mod_work as MW
    import start_check as SC
    try:
        it = (reader or PARK_READER or SC.read_items)().get(args.item)
        if it is None:          # not a ledger item: the launch refuses it by name further on
            return None, {}
        if modset is None:
            import control as C
            modset = C.known_mods()
        text, cause = (prose(args.item), None) if prose else MW.prose_of(args.item)
        if cause:
            raise ValueError("its prose could not be read (%s)" % cause)
        mods = LD.work_mods(args.item, LD.work_of(it, MW.of(it, set(modset), prose=text or "")))
    except Exception as e:  # noqa: BLE001 - could not look is never "no mod's game work"
        return ("REFUSED: a hand launch of %s: which mods its game work is of could not be read (%s: %s). Say it: "
                "--env RM_CONTROL_MOD=<Mod>, or --env RM_CONTROL_WORK=pipeline|art|design" % (
                    args.item, type(e).__name__, e)), {}
    return None, ({"game_mods": mods} if mods else {})


def order_hold(args, env, reader=None):
    """-> (held text or None, note or None). Every launch (a hand launch, a program's, one for another host) of a
    ticket ordered to a provider that is not this run's is refused: this launcher starts Claude runs, so its starter is
    claude unless the launch's env carries the provider's route for this one ticket (start_check.ROUTE_ENV: the Codex
    lane's lander). Neither --despite-park nor --skip-launch-checks passes an order. A launch on a host is refused here
    and again by the host's own launcher after its ./sync. A ledger that cannot be read holds nothing here: a hand launch
    is held by hand_park_hold, and a program's run meets the order at its own claim. Page:
    design/specs/2026-11-30-one-start-check/boundary.md. Item RIMMANDRAKE_BIND_PROVIDER_ORDER_ON_EVERY_STARTER_BOTH_MACHINES."""
    import start_check as SC
    try:
        items = (reader or PARK_READER or SC.read_items)()
    except Exception as e:  # noqa: BLE001 - could not look: said, and the run's own claim reads the order
        return None, "NOTE: whether %s is ordered to a provider is UNMEASURED here (the ledger could not be read: %s: " \
                     "%s); the run's own claim reads it" % (args.item, type(e).__name__, e)
    it = items.get(args.item)
    if it is None:
        return None, None
    p = SC.ordered_park({"provider": getattr(it, "provider", None),
                         "provider_reason": getattr(it, "provider_reason", None)}, SC.route_of(args.item, env))
    return (None if p is None else SC.refusal(args.item, p, "a launch of a Claude run")), None


def _read_once(reader):
    """-> a reader that reads the ledger once for this launch: the order hold and the park hold share it."""
    got = []

    def once():
        if not got:
            try:
                got.append((True, reader()))
            except Exception as e:  # noqa: BLE001 - each hold says its own could-not-look
                got.append((False, e))
        ok, v = got[0]
        if not ok:
            raise v
        return v
    return once


def hand_admit_of(args):
    """-> work_bundle.hand_admit for a hand launch (no --by-program, no --skip-launch-checks), else None: a program
    reads the bundles in its own sort, and the bypass is the Conductor's (boundary
    design/specs/2026-11-24-work-bundles/boundary.md, a-hand-launch-and-a-bundle-never-take-one-ticket)."""
    if getattr(args, "by_program", None) or getattr(args, "skip_launch_checks", None):
        return None
    import work_bundle as WB
    return WB.hand_admit


DIRECT_OPENER = None    # a test's stand-in for the rimflow call: (argv) -> (rc, text)
DIRECT_KNOWN = None     # a test's stand-in for helper_checkpoint.known_items: () -> the ledger's ids


def _rimflow(argv):
    p = subprocess.run(["python3", os.path.join(REPO, "src", "RimMandrake", "rimflow", "cli.py")] + argv, cwd=REPO,
                       # budget: class=rimflow
                       capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()


def queued_line(args, reader=None):
    """-> (line, state) of the direct line that an earlier try of this queued launch opened: (None, None) when none was,
    state None when the ledger does not read (the launch goes on, and the run's own claim reads it). The drain names its
    entry (hand_queue.ENTRY_ENV); a launch by hand is matched by its one-line job."""
    import hand_queue as HQ
    import start_check as SC
    line = HQ.line_of(args.direct, args.item, os.environ.get(HQ.ENTRY_ENV))
    if not line:
        return None, None
    try:
        it = (reader or PARK_READER or SC.read_items)().get(line)
    except Exception as e:  # noqa: BLE001 - could not look: said, never read as open or as closed
        print("NOTE: the state of the direct line %s could not be read (%s: %s)" % (line, type(e).__name__, e))
        return line, None
    return line, getattr(it, "state", None)


def open_line_of(line, reader=None):
    """-> the open item that `--direct "<line>"` names: by its id, or a direct line by its own words; None when there is
    none, or when the ledger does not read (said; a new line opens then). One job has one line: on 2026-12-28 the launch
    of one job was given twice, because a `timeout` had cut the first one short while the other machine still started the
    run. The second opened a second line, so ONE_RUN saw two items, and two runs built one change for an hour."""
    import start_check as SC
    try:
        items = (reader or PARK_READER or SC.read_items)()
    except Exception as e:  # noqa: BLE001 - could not look: said, never read as "no line"
        print("NOTE: whether a direct line of this job is open could not be read (%s: %s)" % (type(e).__name__, e))
        return None
    named = items.get(line)
    same = [named] if named is not None else [
        i for i in items.values() if getattr(i, "kind", None) == "direct" and (i.title or "").strip() == line]
    return next((i for i in same if getattr(i, "state", None) not in CLOSED_STATES), None)


def open_direct(args, reader=None):
    """`launch --direct "<line>"`: open the line in the ledger (rimflow direct open, published) and -> (None, text, id)
    to go on to the launch. From the Conductor window the line is `mine`: his own worker holds it, and no dispatcher ever
    starts it. From anywhere else (a launched run, another seat) nothing starts here and nothing is refused: the line
    opens `open`, and the list lane starts it once -> (0, text, id). --item names a filed ticket: it takes the mark
    instead (rimflow direct mark), so the Conductor can take a ticket into his window. A line of the Conductor's that is
    open already for this job is used as it stands (open_line_of). A rimflow call that failed ->
    (its rc, its text, None): no line, so nothing starts."""
    import hand_queue as HQ
    import principal
    ok, why = principal.conductor_window(seat=args.seat)
    eid = os.environ.get(HQ.ENTRY_ENV)
    stands, state = queued_line(args, reader) if ok or eid else (None, None)
    if stands and state in CLOSED_STATES and eid:       # the job ended while its launch waited; a new order opens a new line
        return 2, "REFUSED: direct line %s is %s: it was closed while its launch waited in the queue" % (stands, state), None
    if stands and state not in CLOSED_STATES:   # an earlier try opened the line and its machine had no room: one job, one line
        return None, "direct line %s: open since this queued launch's earlier try" % stands, stands
    mark = "mine" if ok else "open"
    seat = "BENCH" if ok else args.seat
    line = args.direct.strip()
    if args.item:
        if DIRECT_KNOWN is not None:
            known = DIRECT_KNOWN()
        else:
            import helper_checkpoint as HC
            known = HC.known_items()
    else:
        known = ()
    stands = open_line_of(line, reader) if ok and not args.item else None
    if stands is not None:
        if (getattr(stands, "direct", None) or (None, None, None))[2] == "mine":
            return None, "direct line %s: open already for this job, so no second line is opened" % stands.id, stands.id
        args.item, known = stands.id, (stands.id,)
    if args.item and args.item in known:
        argv = ["direct", "mark", args.item, mark, "taken by launch --direct: " + line]
    else:
        argv = ["direct", "open", mark, line] + (["--id", args.item] if args.item else [])
    rc, text = (DIRECT_OPENER or _rimflow)(argv + ["--seat", seat, "--publish"])
    m = re.search(r"direct line (\S+?)[ :]", text or "")
    iid = args.item if args.item and args.item in known else (m.group(1) if m else None)
    if rc not in (0, 4) or not iid:     # 4: written but not landed; the launch's own origin check then says so
        return rc or 1, "the direct line could not be opened (rimflow exit %s): %s" % (rc, text), None
    if not ok:
        return 0, ("%s\n%s: nothing starts here. The line %s is `open`: the list lane starts it once, on the short path."
                   % (text, why, iid)), iid
    return None, text, iid


def caller_faults(args, brief, direct, reader, env=None):
    """-> (rc, text, notes, pre) of a hand launch's faults that its caller can repair: the item is not in the ledger, a
    --resume is given with another host, the brief's prose. main reads them before the check for room, so that the caller
    sees them at once: on 2026-12-26 three launches waited in the hand queue for load, and their start then refused them
    for such a fault. rc 0: nothing holds, and notes is text to print. pre: what the prose check read, for prose_after, so
    that the reader is not asked twice. A direct line's prose faults are notes. A launch that the drain runs
    (hand_queue.ENTRY_ENV) starts with its brief as written: its prose is read after the start (prose_after). A program's
    launch and a test's stand-in launch() are not read.
    Page: design/specs/2026-12-15-hand-launch-queue/boundary.md."""
    import hand_queue as HQ
    if getattr(args, "by_program", None) or launch is not OWN_LAUNCH:
        return 0, "", "", None
    faults = []
    if args.host and args.host.strip().lower() not in ("archmagi", "local") and (resumed := host_resume_fault(args)):
        faults.append(resumed)
    if not direct:
        try:
            known = reader()
        except Exception:  # noqa: BLE001 - could not look: launch() reads the ledger itself and says so
            known = None
        if known and args.item not in known and origin_check(args.item, seat=args.seat):
            faults.append(NOT_FILED % args.item)
    queued = (os.environ if env is None else env).get(HQ.ENTRY_ENV)
    pre, prose = (None, "") if queued else prose_before(brief, args.item)
    if prose and direct:
        return (2 if faults else 0), "\n".join(faults), "NOTES on the brief's wording (nothing held):\n" + prose, pre
    if faults:
        return 2, "\n".join(faults + ([prose] if prose else [])), "", pre
    return (5, prose, "", pre) if prose else (0, "", "", pre)


def capacity_queue(args, raw_argv, brief, text, env=None, line=None, reader=None):
    """-> (rc, text) for a hand launch refused with `text`. A refusal that room ends (machine load or full slots:
    hand_queue.capacity_wait) of a hand launch (no --by-program) is kept in the hand queue with its brief and flags and
    exits hand_queue.QUEUED_RC; the list-dispatch tick starts it when a host has room, first come first served, so the
    Conductor never retries it by hand (owner 2026-12-15: "let the Router/Dispatcher handle machine load, you shouldn't
    have to do that"). A launch the drain runs again (hand_queue.ENTRY_ENV) that still waits exits QUEUED_RC and adds no
    entry. On a machine where no drain runs, the refusal stands with the reason. Any other refusal is unchanged (2).
    line: the direct line that this launch opened before its host refused it; the entry keeps it for the next try.
    Page: design/specs/2026-12-15-hand-launch-queue/boundary.md."""
    import hand_queue as HQ
    env = os.environ if env is None else env
    if getattr(args, "by_program", None) or not HQ.capacity_wait(text):
        return 2, text
    if env.get(HQ.ENTRY_ENV):
        if line:
            HQ.keep_line(env[HQ.ENTRY_ENV], line)
        return HQ.QUEUED_RC, "STILL WAITING (queued launch %s): %s" % (env[HQ.ENTRY_ENV], text)
    import start_check as SC
    ok, why = HQ.drainer_running()
    if not ok:
        return 2, "%s\nNOTE: not queued: no dispatcher drains the hand queue on this machine (%s)" % (text, why)
    if launch is OWN_LAUNCH and args.item and line is None:
        # the drain runs in another clone, which reads no filing that stands only in this one ("is not a ledger item",
        # 2026-12-26): the launcher puts it on origin/main now, or says at once why it cannot
        try:
            here = not args.direct or args.item in (reader or PARK_READER or SC.read_items)()
        except Exception:  # noqa: BLE001 - could not look: origin/main answers
            here = True
        unpublished = origin_gate(args.item, seat=args.seat) if here else None
        if unpublished:
            return 2, "%s\nNOTE: not queued: %s" % (unpublished, text)
    # a line that this launch opened is no --item it was given: the entry keeps the key of its one-line job
    opened = line is not None
    if not opened and args.direct:      # a second order of a queued job keeps the line that its first try opened, while open
        stands, state = queued_line(args, reader)
        line = None if state in CLOSED_STATES else stands
    item = args.item if not opened or any(a.split("=")[0] == "--item" for a in raw_argv) else None
    e, replaced, ahead = HQ.put(raw_argv, brief, item, args.direct, text, environ=env, line=line)
    return HQ.QUEUED_RC, (
        "QUEUED: kept as %s%s: %s\nThe list-dispatch tick (%s) starts it when a host has room, first come first served "
        "(%d ahead of it), and writes one line in the Conductor log when it starts; nothing to retry. See it: "
        "python3 src/RimMandrake/rimflow/hand_queue.py show; withdraw it: python3 src/RimMandrake/rimflow/hand_queue.py "
        "drop %s --why \"<why>\"" % (e["id"], " (replaces the queued launch of %s; it keeps its place)" % e["key"]
                                     if replaced else "", text, HQ.DRAINER_TIMER, ahead, e["id"]))


HAND_ROUTER_FX = None      # a test's stand-in for router.binds / snapshot / holds / stops on hand launches


def route_hand_launch(args, env, *, model_stated=False, router_fx=None):
    """Ask the work router for a hand-launch route when `router.binds` is on (Step 3).

    Returns:
      - None when `router.binds` is off (it reads off on SteveDesktop: work_router.router_binds_on), or when the caller already carries a router decision
        (`RM_ROUTER_DECIDED=1` or a mod version run resume carrying `RM_MOD_VERSION_ROUTE`).
      - `{"ok": True, "route": <route dict>}` when the router grants a route (keeping any stated `--model`).
      - `{"ok": False, "why": <reason>, "route": <wait dict>}` when the router refuses/waits (hold, stop,
        closed pinned machine/game, account line, unknown model).
    """
    env = env or {}
    if env.get("RM_ROUTER_DECIDED") == "1":
        return None
    if getattr(args, "resume", None) and env.get("RM_MOD_VERSION_ROUTE"):
        return None
    rfx = dict(HAND_ROUTER_FX or {})
    if router_fx:
        rfx.update(router_fx)
    import work_router as WR
    fx_on = {k: rfx[k] for k in ("on_stevedesktop",) if k in rfx}
    if "router_binds" in rfx:
        value = rfx["router_binds"]
        fx_on["router_binds"] = (lambda: bool(value() if callable(value) else value))
    on, _ = WR.router_binds_on(fx_on or None)
    if not on:
        return None
    pin_machine = getattr(args, "host", None)
    if pin_machine and str(pin_machine).strip().lower() == "local":
        pin_machine = WR.ARCH
    pin_game = run_game(getattr(args, "item", None), env)
    if pin_game and pin_machine and (env.get("RM_GAME_INSTANCE") or "").strip():
        # a run told to start on a host with its game's letter there ('b' on SteveDesktop): the letter names that host's
        # game, never this machine's (RIMMANDRAKE_FIND_OUT_WHETHER_A_LIVE_FIXER_MUST_STAY_ON)
        import game_names as GN
        if re.fullmatch("[a-zA-Z]", str(pin_game)) and str(pin_machine).strip().lower() in GN.MACHINES:
            pin_game = GN.show(pin_game, str(pin_machine).strip().lower())
    pin_session = getattr(args, "resume", None)
    pins = {}
    if pin_game:
        pins["game"] = pin_game
    if pin_machine:
        pins["machine"] = pin_machine
    if pin_session:
        pins["session"] = pin_session
    stated_model = getattr(args, "model", None) if model_stated else None
    req = {
        "item": getattr(args, "item", None) or "hand_launch",
        "kind": env.get("RM_WORK_KIND") or "hand_launch",
        "mod": env.get("RM_CONTROL_MOD"),
        "stage": env.get("RM_CONTROL_STAGE"),
        "needs": "bridge" if pin_game else "offline",
        # this launcher starts Claude runs only, and the router cannot read what a hand brief needs (a sandboxed whole
        # job cannot ssh, drive a game or close a direct line): the router is offered Claude alone. MEASURED 2026-12-13
        # 1:33 PM PST: the router named gemini-4-neon-high and the launch was refused for the model name (boundary page
        # design/specs/2026-12-01-work-router/boundary.md, hand_launch_is_offered_only_claude)
        "provider_order": "claude",
        "keep_model": bool(model_stated and stated_model),
        "pins": pins,
        "despite_off": getattr(args, "despite_off", None),
        "ordered_fix": getattr(args, "ordered_fix", None),
    }
    if (getattr(args, "despite_load", None) or "").strip() and not getattr(args, "by_program", None):
        req["despite_load"] = args.despite_load.strip()     # the hand launch's pass of the load line (hand_load_hold)
    if stated_model:
        req["model"] = stated_model
    if getattr(args, "effort", None):
        req["effort"] = args.effort
    if "router_route" in rfx:
        route = rfx["router_route"](req)
    else:
        route = WR.route_start(
            req, snapshot=rfx.get("router_snapshot"), binds=True,
            holds=rfx.get("holds"), stops=rfx.get("stops"), game_lock=rfx.get("game_lock"),
        )
    if not isinstance(route, dict) or not route.get("provider"):
        why = (route or {}).get("why") if isinstance(route, dict) else "router returned no route"
        return {"ok": False, "why": str(why or "no open route"), "route": route}
    return {"ok": True, "route": route}


def forget_queued(args, env=None):
    """A hand launch that started takes its item's entry out of the hand queue (a launch past the hold with
    --despite-load, say), or the drain would meet ONE LIVE RUN PER ITEM. A launch the drain runs is taken out by the
    drain itself. -> a line to print, or ""."""
    import hand_queue as HQ
    if (os.environ if env is None else env).get(HQ.ENTRY_ENV):
        return ""
    try:
        gone = HQ.forget(args.item, args.direct)
    except OSError as e:
        return "\nNOTE: the hand queue could not be read to take this item's queued launch out (%s)" % e
    return "\nqueued launch %s taken out of the hand queue: this launch started" % ", ".join(gone) if gone else ""


_SAID_LAUNCH = {}      # a launch with --said: its args, read after the launch to bind the entries (main)


def main(argv=None):
    """The command line. A `launch --said` that started binds each entry to the run's unit (from the launch's printed
    lines) and its item (said.bind_launch)."""
    _SAID_LAUNCH.clear()
    if "--said" not in (sys.argv[1:] if argv is None else argv):
        return _main(argv)
    import io
    import said as SAID

    class Tee(io.TextIOBase):
        def __init__(self, out):
            self.out, self.buf = out, []

        def write(self, s):
            self.buf.append(s)
            return self.out.write(s)

        def flush(self):
            self.out.flush()
    tee, keep = Tee(sys.stdout), sys.stdout
    sys.stdout = tee
    try:
        rc = _main(argv)
    finally:
        sys.stdout = keep
    a = _SAID_LAUNCH.get("args")
    if rc == 0 and a is not None and a.said:
        try:
            print(SAID.bind_launch(a.said, "".join(tee.buf), getattr(a, "item", None)))
        except Exception as e:  # noqa: BLE001 - the run started; the binding is said, never lost silently
            print("said: NOT BOUND (%s: %s); bind by hand: %s" % (type(e).__name__, e, SAID.bind_command(a.said[0])))
    return rc


def _main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    segments = sub.add_parser("segments", help=argparse.SUPPRESS)
    segments.add_argument("--unit", required=True)
    segments.add_argument("argv", nargs=argparse.REMAINDER)
    a = sub.add_parser("launch")
    a.add_argument("--seat", required=True)
    a.add_argument("--item", help="the ledger item (with --direct: an id for the new line, or a filed ticket the "
                                  "Conductor takes into his window)")
    a.add_argument("--direct", metavar="LINE",
                   help="a known job, in one line: opens it as a direct line (mine) and starts its one worker on the short "
                        "path (DIRECT_FOOTER: no claim, no PROGRESS, no relaunch; its end wakes the Conductor). From the "
                        "Conductor window; from anywhere else the line opens `open` and the list lane starts it once")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--brief")
    g.add_argument("--brief-file")
    a.add_argument("--model", default=None)
    a.add_argument("--effort", metavar="LEVEL", help="the run's effort, at or over its model's floor (Fable: low; Opus, "
                                                     "Sonnet: high); a Fable Rescue passes high; default: the table in "
                                                     "rimflow/effort.py for its model")
    a.add_argument("--max-s", default=DEFAULT_MAX_S, help="seconds, or none/0 for no wall-time limit (default)")
    a.add_argument("--budget-usd", type=float, default=None,
                   help="the run's spend cap, stated per job (0 = none); required, no default. A --resume without it "
                        "carries the earlier run's cap")
    a.add_argument("--clone", help="an existing clone to run in (default: a pool clone <ITEM>.det)")
    a.add_argument("--env", action="append", default=[], metavar="RM_KEY=VALUE",
                   help="an RM_ variable the run's unit carries (a pilot holder's RM_MODLEDGER_WRITER, say)")
    a.add_argument("--read-only", action="store_true",
                   help="declare the run read-only (a census, a report): it changes no mod file, so it holds no "
                        "in-game visit of the mod it reads (records RM_READ_ONLY=1; visit_first.py)")
    a.add_argument("--skip-launch-checks", metavar="WHY",
                   help="the Conductor's bypass of the item's ## launch-checks block; WHY is recorded on the run record")
    a.add_argument("--resume", metavar="SESSION", help="resume this claude session (a mod's holder; its transcript is "
                                                        "carried into the run's clone)")
    a.add_argument("--planned-resume", action="store_true",
                   help="the --resume was decided by its caller's own rule (a mod holder's modledger.resume_plan, his "
                        "400k card): launch it as given, outside left_open_continue's 150k resume rule")
    a.add_argument("--agent", metavar="NAME", help="start the run as `claude --agent NAME` (.claude/agents/NAME.md "
                                                    "is its system prompt); sets RM_CLAUDE_AGENT on the run")
    a.add_argument("--continue-on-cap", type=int, default=0, metavar="N",
                   help="a stop by the spend watchdog is carried on by itself up to N times (left_open_continue.py); "
                        "default 0: a cap stop ends the work")
    a.add_argument("--host", metavar="NAME", type=game_names.machine_id, help="start the run on this host (Guardian) as a systemd user unit in its "
                                                   "own clone under ~/rm/list/; default: this machine (run_host.py)")
    a.add_argument("--by-program", metavar="NAME",
                   help="a program wrote the brief (work_bundle, maturation, list_dispatch, ...): its prose faults are "
                        "never returned before the start, even from the Conductor window; they print as a note after")
    a.add_argument("--despite-park", metavar="WHY",
                   help="a hand launch of a parked ticket (a block that holds, a dated wait ahead) is refused; WHY "
                        "launches it anyway (the Conductor window or the owner only), is kept on the run record, and "
                        "lets the run's own claim of that one ticket pass (start_check.py)")
    a.add_argument("--despite-load", metavar="WHY",
                   help="a hand launch over the machine's load line (list_dispatch.json machine_load_per_core times the "
                        "cores) is held; WHY starts it anyway, is kept on the run record, and writes one ledger note "
                        "on the item with WHY and the three load readings")
    a.add_argument("--despite-off", metavar="WHY",
                   help="a hand launch while `all` (or the run's family) is switched off is refused by control; WHY "
                        "launches it anyway without moving the switch (the Conductor window or the owner only): control "
                        "records the pass as a despite_off act, and his holds and every narrow off still refuse it")
    a.add_argument("--ordered-fix", metavar="WHY",
                   help="the owner ordered this fix on a mod that `pipe off <Mod>` or the one-mod rule keeps from "
                        "starting: WHY launches it past the control off of its own mods (the Conductor window or the "
                        "owner only); control records who ordered it and why as an ordered_fix act, and ./tweak and the "
                        "fresh reader inside the run pass the same off by it. His owner hold and every narrow off still "
                        "refuse it")
    a.add_argument("--next-act-owner", metavar="NAME",
                   help="the program that reads this run's LEFT OPEN: note and decides its next run (list_dispatch: the "
                        "Workshop Pipeline's two-run rule); left_open_continue.py does not continue such a run")
    a.add_argument("--said", action="append", default=[], metavar="KEY",
                   help="an entry of his words (rimflow said list): his words go at the top of the brief, whole, and the "
                        "entry is bound to this run's unit and its item once it starts (said.py; page "
                        "design/specs/2026-12-14-his-words-stay-open/boundary.md). Repeat for several")
    a.add_argument("--why-chosen", metavar="TEXT",
                   help="the reason the caller or work router chose this start, kept on the run record and written "
                        "to route_journal's why_chosen field")
    f = sub.add_parser("finish")
    f.add_argument("--unit", required=True)
    b = sub.add_parser("return", help="give the run's pool clone back, bundled (the unit's last step; --all sweeps strays)")
    b.add_argument("--unit")
    b.add_argument("--all", action="store_true", help="every finished run, and every dead run (finished first), whose pool .det clone still stands")
    # budget: danger=a clone is taken from a run whose launcher still reads it; ends no work: the sweep leaves the clone for a
    # budget: later sweep
    b.add_argument("--grace-s", type=int, default=3600, help="with --all: skip a run that ended (a dead one: started) more recently than this")
    b.add_argument("--no-publish-ledger", action="store_true",
                   help="do not publish the seat shard from the clone (its dirty lines ride in the bundle instead)")
    s = sub.add_parser("status")
    s.add_argument("--all", action="store_true")
    c = sub.add_parser("backfill-cost", help="finished runs without cost_usd: read the dollars back from what survives "
                                             "of each result file, UNMEASURED where nothing does")
    c.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "segments":
        rec = read_record(args.unit)
        if not rec or (rec.get("env") or {}).get("RM_REPORT_CARDS") != "1" or args.argv[:1] != ["--"]:
            print("Builder segment command has no matching unit record", file=sys.stderr)
            return 2
        code = run_card_unit(rec, args.argv[1:])
        return 128 - code if code < 0 else code
    if args.cmd == "launch":
        raw_argv = list(sys.argv[1:] if argv is None else argv)    # a launch refused for room is queued as given
        model_stated = args.model is not None
        if args.model is None:
            args.model = "sonnet"
        brief = args.brief
        if args.brief_file:
            with open(args.brief_file, encoding="utf-8") as fh:
                brief = fh.read()
        brief_given = brief     # before --said's block: the queue's replay adds it again
        if args.said:       # his words, whole, at the top of the brief; an unknown key starts nothing
            import said as SAID
            try:
                block, args.said = SAID.brief_block(args.said)
            except SystemExit as e:
                print("REFUSED: %s" % e)
                return 2
            brief = block + brief
            _SAID_LAUNCH["args"] = args
        env = env_of(args)
        bad = [k for k in env if not re.match(r"^RM_[A-Z0-9_]+$", k)]
        if bad:
            print("REFUSED: --env takes RM_ variables only, not %s" % ", ".join(bad))
            return 2
        if args.budget_usd is not None and args.budget_usd < 0:
            print("REFUSED: --budget-usd %g is negative (0 = no cap)" % args.budget_usd)
            return 2
        if args.effort:
            try:
                EF.checked(args.effort, args.model)
            except EF.UnderFloor as e:
                print("REFUSED: --effort %s: %s" % (args.effort, e))
                return 2
        direct_extra, open_later = {}, False
        if args.direct is not None or not args.item:
            if not (args.direct or "").strip():
                print("launch: give --item <ID>, or --direct \"<the job in one line>\"")
                return 2
            import principal
            if principal.conductor_window(seat=args.seat)[0]:
                # the Conductor's line opens (or his ticket is marked mine) only once every refusal below has passed: a
                # refused launch writes nothing (2026-12-12: fifteen refused launches each published a mark)
                open_later = True
            else:
                rc_d, text_d, iid = open_direct(args)
                print(text_d)
                if rc_d is not None:    # the line could not be opened, or it is open for the lane: nothing starts here
                    return rc_d
                args.item = iid
            direct_extra = {"direct": args.direct.strip()}

        def open_now():
            """-> None when the line is open (args.item names it), else the rc to return. Nothing is written before."""
            nonlocal open_later
            if not open_later:
                return None
            open_later = False
            rc_o, text_o, iid_o = open_direct(args, reader=once)
            print(text_o)
            if rc_o is not None:
                return rc_o
            args.item = iid_o
            return None
        import start_check as SC
        once = _read_once(PARK_READER or SC.read_items)
        budget, carried = args.budget_usd, ""
        if budget is None and args.resume:
            budget, src = earlier_cap(args.resume)
            carried = "" if budget is None else "spend cap %g carried from %s (the run this resumes)\n" % (budget, src)
            if budget is None:
                print("REFUSED: --resume %s states no --budget-usd and its earlier cap cannot be read: %s. State it: "
                      "--budget-usd <USD>, or --budget-usd 0 for none" % (args.resume, src))
                return 2
        if budget is None:
            print("REFUSED: a spend cap is required: --budget-usd <USD> sized to this job, or --budget-usd 0 for "
                  "none; there is no default (design/specs/2026-11-19-launch-spend-cap/boundary.md)")
            return 2
        rc_f, faults, notes, pre = caller_faults(args, brief, bool(direct_extra), once)
        if notes:
            print(notes)
        if rc_f:
            print(faults)
            return rc_f
        order_held, order_note = order_hold(args, env, reader=once)
        if order_held:
            print(order_held)
            return 2
        if order_note:
            print(order_note)
        park_held, park_extra, park_env = hand_park_hold(args, reader=once)
        if park_held:
            print(park_held)
            return 2
        env.update(park_env)
        off_held, off_extra = hand_off_pass(args)
        if off_held:
            print(off_held)
            return 2
        order_refused, order_extra = hand_order_pass(args)
        if order_refused:
            print(order_refused)
            return 2
        brief_note, b_mods = brief_off_note(args, brief)
        if brief_note:
            print(brief_note)
        if not order_extra:     # a hand launch with no --ordered-fix is the Conductor's (or the owner's) order
            order_extra = launch_order(args, reader=once)
        for k in ("ordered_fix", "launch_order"):
            if order_extra.get(k) and b_mods:   # the order covers the brief's mods in the run's gates
                order_extra[k]["mods"] = b_mods
        off_extra = dict(off_extra, **order_extra)
        mods_held, mods_extra = hand_game_mods(args, env, reader=once)
        if mods_held:
            print(mods_held)
            return 2
        park_extra = dict(park_extra, **mods_extra, **off_extra)
        routed = route_hand_launch(args, env, model_stated=model_stated)
        if routed is not None:
            if not routed["ok"]:
                rc_q, text_q = capacity_queue(args, raw_argv, brief_given, "REFUSED: %s" % routed["why"], reader=once)
                print(text_q)
                return rc_q
            r_choice = routed["route"]
            if r_choice.get("model"):
                args.model = r_choice["model"]
            if r_choice.get("effort") and not args.effort:
                args.effort = r_choice["effort"]
            if r_choice.get("account"):
                env.setdefault("RM_PICKED_ACCOUNT", str(r_choice["account"]))
            if r_choice.get("machine") and not args.host and not args.resume:
                if str(r_choice["machine"]).strip().lower() not in ("archmagi", "local"):
                    args.host = r_choice["machine"]
            if r_choice.get("why") and not args.why_chosen:
                args.why_chosen = r_choice["why"]
            park_extra = dict(park_extra, why_chosen=args.why_chosen or r_choice.get("why"), router_route=r_choice)
        if args.host and args.host.strip().lower() not in ("archmagi", "local"):
            if routed is not None:
                # the router decided here, where it can read every machine's facts; the host's launcher must not ask
                # again (SteveDesktop cannot read them: every Claude start placed there was refused, 2026-12-08)
                env["RM_ROUTER_DECIDED"] = "1"
            rc_o = open_now()
            if rc_o is not None:
                return rc_o
            rc_h = launch_on_host(args, brief, env, extra=park_extra)
            if rc_h == 0 and not args.by_program:
                msg = forget_queued(args)
                if msg:
                    print(msg.lstrip("\n"))
            if rc_h == 2 and getattr(args, "host_refusal", None):
                # the host's launcher reads the host's load itself, and can hold at its line what the router placed
                rc_h, text_h = capacity_queue(args, raw_argv, brief_given, args.host_refusal,
                                              line=args.item if direct_extra else None)
                if text_h != args.host_refusal:     # else launch_on_host printed it
                    print(text_h)
            return rc_h
        held, load_note, load_extra = hand_load_hold(args)
        if held:
            rc, text = capacity_queue(args, raw_argv, brief_given, held, reader=once)
        elif (rc_open := open_now()) is not None:
            rc, text = rc_open, "nothing starts: the direct line is not open"
        else:
            extra = {"continue_on_cap": args.continue_on_cap} if args.continue_on_cap > 0 else {}
            extra.update(direct_extra)
            extra.update(load_extra)
            extra.update(park_extra)
            if args.effort:
                extra["effort"] = args.effort
            if args.by_program:
                extra["by_program"] = args.by_program
            if args.next_act_owner:
                extra["next_act_owner"] = args.next_act_owner
            why_chosen = _clean_why(getattr(args, "why_chosen", None))
            if why_chosen:
                extra["why_chosen"] = why_chosen
            session, first, written = args.resume, "", brief
            if session and not args.planned_resume:     # the one resume rule (left_open_continue.whole_or_fresh): a large session with a progress
                import left_open_continue as LOC        # record starts fresh from it
                cr = LOC.conductor_resume(session, args.item, brief, env=env)
                session, brief, first = cr["session"], cr["brief"], cr["line"]
                env = cr.get("env", env)
                extra.update(cr["extra"])
            rc, text = launch({"CONDUCTOR": "BENCH"}.get(args.seat.upper(), args.seat.upper()), args.item, brief,
                              args.model, args.max_s, budget, clone=args.clone,
                              skip_launch_checks=args.skip_launch_checks, env=env, resume_session=session,
                              extra=extra or None, admit=hand_admit_of(args))
            text = (first + "\n" if first else "") + carried + text
            if load_note:
                text += "\n" + load_note
            if rc == 0 and not args.by_program:
                text += forget_queued(args)
            if rc == 0 and launch is OWN_LAUNCH:     # the writer reads the faults of the brief's new sentences; it refuses nothing
                prose = prose_after(written, args.item, pre)
                text += "\n" + prose if prose else ""
    elif args.cmd == "finish":
        keep_off_result(args.unit)      # before anything prints: never into claude's result or error file
        rc, text = finish(args.unit)
    elif args.cmd == "backfill-cost":
        rc, text = backfill_cost(apply=args.apply)
    elif args.cmd == "return":
        os.chdir("/")           # the unit's working directory is the clone; a process sitting in it would keep it
        if bool(args.unit) == bool(args.all):
            rc, text = 2, "return: give --unit U, or --all"
        elif args.all:
            rc, text = return_all(publish_ledger=not args.no_publish_ledger, grace_s=args.grace_s)
            import job_clone_return      # the sweep's second half: a stranded Codex clone (cx-*) gets the same return;
            # its third: an ended job's clone that its own return kept (a borrower then) is returned once the gate reads clean
            text = "\n".join([text] + job_clone_return.return_strays() + job_clone_return.return_ended())
            import maturation_dispatch      # its fourth: a walk-look clone that a dead unit left dirty, with no run record
            text = "\n".join([text] + maturation_dispatch.sweep_stranded_walk_look_clones([os.path.join(r, "clones") for r in pool_roots()], args.grace_s))
            import scratch_clone      # its fifth: a clone of another repo that a run made by hand in the pool folder
            text = "\n".join([text] + scratch_clone.return_foreign())
        else:
            rc, text = return_clone(args.unit, publish_ledger=not args.no_publish_ledger)
    else:
        rc, text = 0, status(args.all)
    print(text)
    return rc


if __name__ == "__main__":
    sys.exit(main())
