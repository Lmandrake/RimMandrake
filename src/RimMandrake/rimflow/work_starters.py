#!/usr/bin/env python3
"""work_starters.py: the one list of every program that starts work with no person at the command, and the census
that is red when a starter does not read a decision that binds it. Deterministic Python: no model, no tokens.

Promise each-starter-of-work-reads-what-binds-it of design/specs/2026-11-29-one-control-store/boundary.md. Item
RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT. The owner, 2026-11-30: "Will SteveDesktop filler be connected
into the 'one authority' system we're building so that our decisions will be honored by such automated systems?" The
case: the idle filler of the test queue never read the game work pause and queued one Scarlands test 37 times in two
days (RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY).

Words:
  a starter   a program that starts a run, a job or a game visit with no person at the command (a timer's tick).
  a kind      a kind of decision that stops work (KINDS): his hold on a mod, the game work pause, the code review pause,
              the raid pause, `pipe off`, the SteveDesktop work switch, the load line, the account line.
  a reader    a function that reads one kind of decision at its home (READERS). A starter reads a kind when one of the
              kind's readers is reachable from the starter's path (its tick) in the call graph below.
  a start     a call that starts work (START_DOORS, START_ARGV): a detached launch, a systemd unit start, a test
              queue job, a game launch, a call of a launch door.

STARTERS names each starter, its file, its path (the functions where its decision to start begins) and, for each kind,
either the reader that it reads the decision through ("reads") or why the decision does not apply ("na").

The census (census()) is red:
  - for a starter with neither entry for a kind, or both;
  - for a "reads" entry that names a function that is not a reader of that kind;
  - for a "reads" entry whose reader is not reachable from the starter's path (the reader is not called on its way to
    the start);
  - for a function that makes a start call and that no starter's path reaches, in a file or function that NOT_STARTERS
    does not name (a program that starts work and is not on the list);
  - for a NOT_STARTERS entry that makes no start call now (a stale entry would excuse a new start there).

The call graph is read from the source (ast), over rimflow/ and Utils/ (tests, acceptance scripts and mutants aside).
A call resolves by the name of a function of the same file, an imported name, a module alias (`import x as X`, at any
depth), a module loaded by its path through a local loader function (`_moh().held`, `X = _ld()`), and a door program
run by its file and verb (PROGRAM_VERBS: `detached_helper.py launch` reaches the launch door's own reads). What the
census does not see: a reader called through a value that the graph cannot name (a dict of functions built at run time,
getattr); a reading that is on the path but does not refuse the start; a start of a form that START_DOORS and START_ARGV
do not name. Its page names each (DOES NOT SURVIVE).

    python3 src/RimMandrake/rimflow/work_starters.py census          exit 0 none, 1 faults (each named), 2 could not look
    python3 src/RimMandrake/rimflow/work_starters.py show <starter>  the readers of each kind that its path reaches
    python3 src/RimMandrake/rimflow/work_starters.py starts          every function that makes a start call, and who covers it
"""
import ast
import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, ".."))       # src/RimMandrake: every path below is relative to it

SUBS = ("rimflow", "Utils")
SKIP_DIRS = ("fixtures", "__pycache__", "acceptance")


def _skip_file(fn):
    return (not fn.endswith(".py") or fn.startswith("selftest_") or fn.endswith("_accept.py")
            or fn.endswith("_mutants.py"))


# ---- the kinds of decision and their readers ------------------------------------------------------------------------

KINDS = ("owner_hold", "game_pause", "review_pause", "raid_pause", "pipe_off", "host_switch", "load_line",
         "account_line")

# kind -> {"what": the decision, "readers": the functions that read it at its home, "<module>.<function>"}
READERS = {
    "owner_hold": {"what": "his hold on a mod (mod_owner_hold.json, the store's owner layer)",
                   "readers": ("mod_owner_hold.load", "mod_owner_hold.held", "control.mod_holds")},
    "game_pause": {"what": "the game work pause (list_dispatch.json game_work_pause and its advancing list)",
                   "readers": ("list_dispatch._game_pause_setting",)},
    "review_pause": {"what": "the code review pause (list_dispatch.json code_review_pause)",
                     "readers": ("list_dispatch._pause_setting",)},
    "raid_pause": {"what": "the raid pause (raid_pause.json: no scene that stages a raid starts)",
                   "readers": ("raid_pause.paused", "raid_pause.chain_paused")},
    "pipe_off": {"what": "`pipe off` and the pipeline pause (the control store's switches)",
                 "readers": ("control.admit", "control.blocked", "control.blocking", "control.switches",
                             "pipeline_control.off", "pipeline_pause.state")},
    "host_switch": {"what": "the Guardian work switch (host_work_switch.json)",
                    "readers": ("host_work_switch.switched",)},
    "load_line": {"what": "the load line (list_dispatch.json load_line and machine_load_per_core)",
                  "readers": ("machine_line.loadavg", "machine_line.read_local", "machine_line.over_line")},
    "account_line": {"what": "the account line (the account plan's gate, `./acct can-use`; the Dispatcher's account pick, "
                             "which applies the plan's order and lines to a role launch)",
                     "readers": ("account_plan.launch_gate", "account_plan.can_use", "account_plan.new_run_gate",
                                 "account_pick.pick")},
}

# ---- the starters ---------------------------------------------------------------------------------------------------

# Reasons that several starters share.
_CARRIED = ("it carries on a run that another starter or a person started (a ticket-lane run's next act is the lane's own: "
            "next_act_owner), and the account plan's carried rule calls that the run finishing, not new work; the start "
            "that began the run read this decision, and a live run is not stopped by it")
_ARCHMAGI = "it launches on Archmagi only (no --host), so Guardian's switch has nothing to hold"
_NO_MODEL = "its job makes no model call (a token-free test), so no account is spent"
_TEST_BRAKES = ("its job runs on the test lane's games, under the test lane's own machine brakes (fault_monitor, "
                "brake_release); the load line gates agent runs on Archmagi")
_NOT_REVIEW = "it starts no code review (its brief is not roles/code_review.md and no review ticket is its work)"
_REPAIR = ("it answers a fault or an alarm (the load alarm among them); a load stop would hold the run that answers the "
           "load")

# name -> {"file", "path": [the functions where its decision to start begins], "what", "reads": {kind: reader},
#          "na": {kind: why the decision does not apply}}
STARTERS = {
    "ticket_lane": {
        "file": "rimflow/list_dispatch.py", "path": ["tick"],
        "what": "the Workshop Pipeline's tick (rm-list-dispatch.timer): Shape and Work runs, work bundles, onboarding, "
                "the Codex lane, Guardian's lane runs",
        "reads": {"owner_hold": "mod_owner_hold.load", "game_pause": "list_dispatch._game_pause_setting",
                  "review_pause": "list_dispatch._pause_setting", "raid_pause": "raid_pause.paused",
                  "pipe_off": "control.blocked", "host_switch": "host_work_switch.switched",
                  "load_line": "machine_line.loadavg", "account_line": "account_plan.launch_gate"}},
    "maturation_tick": {
        "file": "rimflow/maturation_dispatch.py", "path": ["tick"],
        "what": "the Maturation Pipeline's tick (rm-maturation-dispatch.timer): builders, judges, live drivers, stewards, "
                "fixers of the mods",
        "reads": {"owner_hold": "mod_owner_hold.load", "game_pause": "list_dispatch._game_pause_setting",
                  "raid_pause": "raid_pause.paused", "pipe_off": "pipeline_control.off",
                  "host_switch": "host_work_switch.switched", "load_line": "machine_line.loadavg",
                  "account_line": "account_plan.launch_gate"},
        "na": {"review_pause": "it starts mod stage runs; the code review pause holds review tickets of the ticket lane, "
                               "and no stage run is one"}},
    "testq_idle_filler": {
        "file": "Utils/testq/testq.py", "path": ["fill_once"],
        "what": "the test queue's idle filler (testq-tick.timer, `testq.py fill <mod>`): guard jobs on the idle games",
        "reads": {"owner_hold": "mod_owner_hold.load", "game_pause": "list_dispatch._game_pause_setting",
                  "raid_pause": "raid_pause.chain_paused", "pipe_off": "control.switches",
                  "host_switch": "host_work_switch.switched"},
        "na": {"review_pause": _NOT_REVIEW, "load_line": _TEST_BRAKES, "account_line": _NO_MODEL}},
    "idle_play": {
        "file": "Utils/idle_play/fill.py", "path": ["tick", "take"],
        "what": "the filler of the idle headless games (rm-idle-play.timer; `take` is its part on Guardian): long plays of the finished "
                "builds, which write no mod's files",
        "reads": {"pipe_off": "control.blocked", "host_switch": "host_work_switch.switched", "load_line": "machine_line.over_line"},
        "na": {"owner_hold": "it plays finished builds and changes no mod; a hold stops work on a mod",
               "game_pause": "the pause parks tickets that drive his games while he plays; it drives headless games only, which show no "
                             "picture and which he never plays, and starts no ticket",
               "review_pause": _NOT_REVIEW,
               "raid_pause": "the pause is for the pipeline's raid tests; one small raid in each ten-day play is the Conductor's order of "
                             "2026-12-27, through HanSolo's tools, which let a raid through",
               "account_line": _NO_MODEL}},
    "testq_fault_rerun": {
        "file": "Utils/testq/fault_monitor.py", "path": ["rerun_job"],
        "what": "the fault-window rerun of the test queue (rm-steve-fault.timer): a job that a machine fault spoiled is "
                "queued again",
        "reads": {"owner_hold": "mod_owner_hold.load", "game_pause": "list_dispatch._game_pause_setting",
                  "raid_pause": "raid_pause.chain_paused", "pipe_off": "control.switches",
                  "host_switch": "host_work_switch.switched"},
        "na": {"review_pause": _NOT_REVIEW, "load_line": _TEST_BRAKES, "account_line": _NO_MODEL}},
    "red_dispatch": {
        "file": "rimflow/red_dispatch.py", "path": ["tick"],
        "what": "the nightly red dispatcher (rm-red-dispatch.timer): one fixer per nightly red",
        "reads": {"owner_hold": "mod_owner_hold.load", "game_pause": "list_dispatch._game_pause_setting",
                  "raid_pause": "raid_pause.paused", "pipe_off": "pipeline_pause.state",
                  "load_line": "machine_line.loadavg", "account_line": "account_plan.launch_gate"},
        "na": {"review_pause": "a red fix makes a failing test pass; " + _NOT_REVIEW, "host_switch": _ARCHMAGI}},
    "quiet_scan": {
        "file": "rimflow/quiet_scan.py", "path": ["tick"],
        "what": "the standing scan of quiet files (rm-quiet-scan.timer): a clean/dirty code review on Sonnet",
        "reads": {"owner_hold": "mod_owner_hold.load", "game_pause": "list_dispatch._game_pause_setting",
                  "review_pause": "list_dispatch._pause_setting", "raid_pause": "raid_pause.paused",
                  "pipe_off": "control.blocked", "load_line": "machine_line.loadavg",
                  "account_line": "account_plan.launch_gate"},
        "na": {"host_switch": _ARCHMAGI}},
    "role_schedule": {
        "file": "rimflow/dispatcher.py", "path": ["tick"],
        "what": "the Dispatcher's role schedule (rm-dispatcher.timer): Conductor and Operations role runs, the Designer "
                "chain",
        "reads": {"owner_hold": "mod_owner_hold.load", "raid_pause": "raid_pause.paused", "pipe_off": "control.admit",
                  "account_line": "account_pick.pick"},
        "na": {"game_pause": "its roles are pipeline seats (Conductor, Operations); the Designer chain writes design "
                             "text, which his hold and the game work pause allow; no role builds or fixes a mod",
               "review_pause": _NOT_REVIEW, "host_switch": _ARCHMAGI, "load_line": _REPAIR}},
    "left_open_continuation": {
        "file": "rimflow/left_open_continue.py", "path": ["run", "kick"],
        "what": "the continuation of a run that ended with a LEFT OPEN note (its own unit, started at the run's finish)",
        "reads": {"owner_hold": "mod_owner_hold.held", "raid_pause": "raid_pause.paused", "pipe_off": "control.blocked",
                  "load_line": "machine_line.loadavg", "account_line": "account_plan.launch_gate"},
        "na": {"game_pause": _CARRIED, "review_pause": _CARRIED, "host_switch": _CARRIED}},
    "result_form_repair": {
        "file": "rimflow/result_form_repair.py", "path": ["kick"],
        "what": "the one resume of a run whose RESULT was faulty in form (its own unit `<unit>-form`, started at the run's finish)",
        "reads": {"pipe_off": "control.admit"},
        "na": {"owner_hold": _CARRIED, "raid_pause": _CARRIED, "game_pause": _CARRIED, "review_pause": _CARRIED,
               "host_switch": _CARRIED, "load_line": _CARRIED, "account_line": _CARRIED}},
    "stop_resume": {
        "file": "rimflow/stop_resume.py", "path": ["kick", "sweep"],
        "what": "the resume of runs that a fleet stop killed (account_actuator's pass kicks it)",
        "reads": {"owner_hold": "mod_owner_hold.held", "raid_pause": "raid_pause.paused", "pipe_off": "control.blocked",
                  "load_line": "machine_line.loadavg", "account_line": "account_plan.launch_gate"},
        "na": {"game_pause": _CARRIED, "review_pause": _CARRIED, "host_switch": _CARRIED}},
    "steward_wake": {
        "file": "Utils/testq/steward.py", "path": ["maybe_wake"],
        "what": "the test lane steward's capped repair wake (testq steward pass): one headless BENCH session per incident",
        "reads": {"owner_hold": "mod_owner_hold.load", "raid_pause": "raid_pause.paused", "pipe_off": "control.admit",
                  "account_line": "account_plan.launch_gate"},
        "na": {"game_pause": "it repairs the test lane (pipeline machinery), no mod's files",
               "review_pause": _NOT_REVIEW, "host_switch": _ARCHMAGI, "load_line": _REPAIR}},
    "crystallize_weekly": {
        "file": "Utils/crystallize_weekly.py", "path": ["main"],
        "what": "the weekly Crystallize pass (rm-crystallize.timer): one detached run that improves the agents",
        "reads": {"owner_hold": "mod_owner_hold.load", "raid_pause": "raid_pause.paused", "pipe_off": "control.blocked",
                  "load_line": "machine_line.loadavg", "account_line": "account_plan.launch_gate"},
        "na": {"game_pause": "its work is the agents' skills, rules and briefs, no mod's files",
               "review_pause": _NOT_REVIEW, "host_switch": _ARCHMAGI}},
    "follow_through": {
        "file": "Utils/follow_through.py", "path": ["main"],
        "what": "the weekly follow-through audit (rm-follow-through.timer): the reader run that judges the week's needs",
        "reads": {"owner_hold": "mod_owner_hold.load", "raid_pause": "raid_pause.paused", "pipe_off": "control.blocked",
                  "load_line": "machine_line.loadavg", "account_line": "account_plan.launch_gate"},
        "na": {"game_pause": "it audits whether asked work reached its result, no mod's files",
               "review_pause": "it judges needs against their results; " + _NOT_REVIEW, "host_switch": _ARCHMAGI}},
    "mutation_nightly": {
        "file": "Utils/mutation/run_mutation.py", "path": ["cmd_launch"],
        "what": "the nightly mutation run (mutation-nightly.timer): offline mutants of pipeline tools, in systemd units",
        "reads": {},
        "na": {"owner_hold": "its targets are pipeline tools (TARGETS), no mod",
               "game_pause": "its targets are pipeline tools (TARGETS), no mod",
               "review_pause": "it runs tests on mutants; " + _NOT_REVIEW,
               "raid_pause": "it stages no scene", "pipe_off": "it starts no pipeline run: no family of control.FAMILIES "
                                                               "is its, and it writes nothing that a run reads",
               "host_switch": "no Claude work", "load_line": "its own slice caps it (mutation.slice CPUQuota, Nice 19, "
                                                               "idle IO), so its load yields to every run",
               "account_line": _NO_MODEL}},
    "outside_reviewer_keeper": {
        "file": "rimflow/outside_reviewer_keeper.py", "path": ["tick"],
        "what": "the Archmagi Gemini outside reviewer keeper (rm-outside-reviewer-keep.timer): keeps one standing "
                "Gemini review session running",
        "reads": {"pipe_off": "control.blocked"},
        "na": {"owner_hold": "it keeps one standing Gemini outside-reviewer session across the repo, not a mod build "
                             "or game visit; it modifies no held mod",
               "game_pause": "it runs the outside reviewer (code reviews, pipeline scan, rulings digest, def audit), "
                             "no mod build or game run",
               "review_pause": "ticket_lane.code_review_pause saves Claude and Codex account room on the ticket lane; "
                               "this keeper runs Gemini via agy and is paused by pipe off family:outside_reviewer_keep",
               "raid_pause": "it stages no scene",
               "host_switch": _ARCHMAGI,
               "load_line": "it keeps at most one standing Nice=10 Gemini CLI session on Archmagi (waiting on remote "
                            "model calls), not a pool of local Claude runs; pipe off family:outside_reviewer_keep "
                            "pauses it",
               "account_line": "it runs Gemini through agy (checked by agy models), not the Claude or Codex accounts "
                               "that account_plan meters"}},
    "tip_check_rescue": {
        "file": "Utils/tip_check.py", "path": ["start_rescue"],
        "what": "the tip check's held-pointer rescue (rm-tip-rescue-*): lifts stop, raises ticket, and runs the "
                "Workshop Pipeline's run-now on the red check's fix ticket",
        "reads": {"owner_hold": "mod_owner_hold.load", "game_pause": "list_dispatch._game_pause_setting",
                  "review_pause": "list_dispatch._pause_setting", "raid_pause": "raid_pause.paused",
                  "pipe_off": "control.admit", "host_switch": "host_work_switch.switched",
                  "load_line": "machine_line.loadavg", "account_line": "account_plan.launch_gate"}},
}

# ---- what makes a start ---------------------------------------------------------------------------------------------

# A call of one of these functions starts work: "<module>.<function>".
START_DOORS = (
    "detached_helper.launch",       # a detached run
    "list_dispatch.launch",         # the ticket lane's launch of a detached run (the Codex lane calls it)
    "work_bundle.launch_bundle",    # a work bundle
    "work_bundle.launch_remote",
    "control.launch_unit",          # THE systemd-run of pipeline work (control.py)
    "schema.make_job",              # a test queue job (testq/schema.py)
    "game_instance.launch",         # a game
)
# argv forms that start work: a list or tuple literal that holds these strings (a ".py" one matches by its end)
# Written as words, split here: a literal list that begins with "systemd-run" is a call site to control.call_sites.
START_ARGV = tuple(tuple(form.split()) for form in (
    "--by-program",
    "systemd-run",
    "systemctl start",
    "systemctl restart",
    "testq.py submit",
    "testq.py fill",
    "game_instance.py launch",
))

# A door program that a starter runs by its file and a verb, and the functions that its verb runs before the start (an
# edge of the call graph): a starter that runs `detached_helper.py launch` passes the launch door's own reads.
PROGRAM_VERBS = {
    ("detached_helper.py", "launch"): ("detached_helper.launch", "detached_helper.hand_park_hold",
                                       "detached_helper.hand_load_hold", "detached_helper.launch_on_host"),
    ("list_dispatch.py", "tick"): ("list_dispatch.tick",),
}

# Files whose start calls are not a starter's, with the reason. A function that no starter's path reaches and that makes
# a start call, in a file not named here, is a fault of the census.
# "<file>" names a whole file; "<file>::<function>" names one function of a starter's file.
NOT_STARTERS = {
    "rimflow/upkeep.py": "it starts the drain of the hand launches that the Conductor already gave (each one runs through "
                         "`detached_helper.py launch` again, with that launch's checks) and ticket_close.py, which starts no run",
    "Utils/door_cgroup.py::_scope_argv": "it wraps one publish door check in a transient memory scope for its caller "
                                          "(./publish, the tip verifier): a bound on a check already started, no new job",
    "Utils/clone_mem_probe.py": "a probe that a person runs: it starts a transient unit only to measure a clone's memory",
    "Utils/design_triage.py": "the web server of one review page on this machine: it starts no run and no ticket work",
    "Utils/focus_probe.py": "a probe that a person runs against a game window",
    "Utils/game_instance.py": "the game door itself (`game_instance.py launch <name>`): a person or a starter calls it",
    "Utils/metronome_chores.py": "it starts the oneshot units of timed chores on their clock and decides nothing; a "
                                 "chore that starts work is on this list by its own program",
    "Utils/nomad_game.py": "it starts the keeper of NomadH1, the test game on Nomad, for the run that holds the game: the "
                            "keeper carries the connection and stops the game, and starts no run",
    "Utils/northstar_driver/live_session.py": "a tool that a live driver run or a person runs to bring a game up for its "
                                              "own session; a starter on this list started that run",
    "Utils/run_selftests.py": "it runs tests in a memory scope for its caller (./publish, a person, the nightly)",
    "Utils/scene_sitting_run.py": "a sitting tool that a person or a live run runs over a manifest of scenes; it "
                                  "launches only its own game again after that game stopped answering mid-manifest",
    "Utils/scratch_reap.py": "it starts the scratch reap under disk pressure (maintenance)",
    "Utils/testq/steward.py::restart_tick": "it restarts the test lane's own tick unit after a fault: a repair, no new job",
    "Utils/timers_guard.py": "it pauses and restarts timers on an order; it is a guard of the timers",
    "rimflow/control.py::schedule_escalation": "control's own escalation step of a stop order",
    "rimflow/control.py::reap_detached": "control's own reap of a stopped run",
    "rimflow/control_agent_drill.py": "a drill that a person runs (a throwaway probe unit)",
    "rimflow/control_kill_drill.py": "a drill that a person runs (a throwaway probe unit)",
    "rimflow/designer_cleanse.py": "a person's command (the fleet cleanse of the Designer), on no timer",
    "rimflow/detached_helper.py::_main": "the launch door at a person's command (a hand launch reads its own park and "
                                         "load holds); a starter that runs it is read through PROGRAM_VERBS",
    "rimflow/fast_add.py": "the Conductor's command (fast_add.py open)",
    "rimflow/job_watch.py::real_fx.start": "the job watcher starts the art daemon's own service, or Guardian's part of the "
                                           "drawing, again after it stopped with pictures waiting: a repair; the daemon "
                                           "reads its own stops",
    "rimflow/preflight_backtest.py": "a backtest that plants a fake launch; it starts nothing",
    "rimflow/publish_watchdog.py::_kick_verifier": "it starts the tip verifier's door-reads refresh unit when the "
                                                   "verifier lags: a repair of a reading (offline checks), no run, job "
                                                   "or game visit",
    "rimflow/seat_restart.py": "it restarts a seat window that was already running, on the seat's own handoff or a "
                               "person's order",
    "rimflow/visit_fix_reads.py::launch_helper": "it starts the ledger-filing helper for an existing visit's fix reads; "
                                               "the helper files items only, and the normal work router starts their "
                                               "readers through its own gates: no run, test job or game visit",
    "rimflow/work_bundle.py::bundle_command": "a person's command (work_bundle.py bundle)",
}


class Unreadable(Exception):
    """The census could not look: a file it must read is missing or does not parse."""


# ---- the call graph -------------------------------------------------------------------------------------------------

def own_nodes(node):
    """-> every node inside function `node`, less the bodies of the functions and classes that it defines (each of those
    is a function of its own in Mod.funcs)."""
    todo = list(ast.iter_child_nodes(node))
    while todo:
        n = todo.pop()
        yield n
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            todo.extend(ast.iter_child_nodes(n))


# A file whose text holds none of these cannot make a start call, and is not parsed for one (speed: the census reads
# every file of rimflow/ and Utils/).
START_HINTS = ("--by-program", "systemd-run", "systemctl", "testq.py", "game_instance", "launch", "make_job")


def files(root):
    """-> {path relative to root: absolute path} of every module the census reads."""
    out = {}
    for sub in SUBS:
        for dp, dn, fns in os.walk(os.path.join(root, sub)):
            dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
            for fn in sorted(fns):
                if not _skip_file(fn):
                    p = os.path.join(dp, fn)
                    out[os.path.relpath(p, root).replace(os.sep, "/")] = p
    return out


_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$")


def _split_lines(text):
    """-> the lines of `text` with their ends, split as ast.get_source_segment splits them (at \\r\\n, \\r, \\n only)."""
    return _LINE.findall(text)


def _segment(lines, node):
    """-> the source of `node` from its module's `lines` (_split_lines), as ast.get_source_segment gives it, or None. The
    module is split once for all its functions; get_source_segment split it again for each one."""
    end, endcol = getattr(node, "end_lineno", None), getattr(node, "end_col_offset", None)
    if end is None or endcol is None:
        return None
    first, col = node.lineno - 1, node.col_offset
    if end - 1 == first:
        return lines[first].encode()[col:endcol].decode()
    return "".join([lines[first].encode()[col:].decode()] + lines[first + 1:end - 1]
                   + [lines[end - 1].encode()[:endcol].decode()])


class Mod(object):
    """One parsed module: its functions (qualified names), its imports and aliases."""

    def __init__(self, rel, src, tree):
        self.rel, self.src, self.tree = rel, src, tree
        self.name = os.path.basename(rel)[:-3]
        self.funcs = {}      # qualified name ("f", "Class.f", "f.inner") -> node
        self.top = {}        # simple name -> qualified name (the first one seen)
        self.alias = {}      # local name -> module name, for `import x as X` at any depth
        self.fromimp = {}    # local name -> (module name, name), for `from x import name`
        self._asg = None
        self._lines = None
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    self.alias[a.asname or a.name.split(".")[0]] = a.name.split(".")[-1]
            elif isinstance(n, ast.ImportFrom):
                for a in n.names:
                    if n.module:
                        self.fromimp[a.asname or a.name] = (n.module.split(".")[-1], a.name)
                    self.alias.setdefault(a.asname or a.name, a.name)       # `from rimflow import control as C`

        def walk(node, stack):
            for ch in ast.iter_child_nodes(node):
                if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    q = ".".join(stack + [ch.name])
                    self.funcs[q] = ch
                    self.top.setdefault(ch.name, q)
                    walk(ch, stack + [ch.name])
                elif isinstance(ch, ast.ClassDef):
                    walk(ch, stack + [ch.name])
                else:
                    walk(ch, stack)
        walk(tree, [])

    def lines(self):
        """-> the source lines of the module (split once)."""
        if self._lines is None:
            self._lines = _split_lines(self.src)
        return self._lines

    def assigned(self):
        """-> {name: [local function]} for each `name = L(...)` in the module (any scope), L a function of it."""
        if self._asg is None:
            self._asg = collections.defaultdict(list)
            for a in ast.walk(self.tree):
                if isinstance(a, ast.Assign) and isinstance(a.value, ast.Call) and isinstance(a.value.func, ast.Name) \
                        and a.value.func.id in self.top:
                    for t in a.targets:
                        if isinstance(t, ast.Name):
                            self._asg[t.id].append(a.value.func.id)
        return self._asg


class Graph(object):
    """The call graph of the modules under one root. Modules are parsed when first reached. overlay: {rel: source text}
    that stands for (or adds) a file, so that a test plants a fault without a copy of the tree. share: another Graph of
    the same root whose parsed modules are reused (each file that the overlay names is parsed again)."""

    def __init__(self, root, overlay=None, share=None):
        self.root = root
        self.overlay = dict(overlay or {})
        self.paths = files(root)
        for rel in self.overlay:
            self.paths[rel] = os.path.join(root, rel)
        self.by_name = collections.defaultdict(list)
        for rel in self.paths:
            self.by_name[os.path.basename(rel)[:-3]].append(rel)
        self._mods, self._edges, self._named = {}, {}, {}
        if share is not None:
            # the parse of every file that the overlay does not name, and the edges of every module that names no
            # overlaid module (an edge into an overlaid module is read again)
            names = {os.path.basename(r)[:-3] for r in self.overlay}
            self._mods = {k: v for k, v in share._mods.items() if k not in self.overlay}
            keep = {k for k, v in self._mods.items() if v is not None and not any(n in v.src for n in names)}
            self._edges = {k: v for k, v in share._edges.items() if k[0] in keep}
            self._named = {k: v for k, v in share._named.items() if k[0] in keep}

    def text(self, rel):
        """-> the source of `rel` (the overlay's, else the file's), or None."""
        if rel in self.overlay:
            return self.overlay[rel]
        if self._mods.get(rel) is not None:
            return self._mods[rel].src      # parsed already: its text is held, not read from disk again
        p = self.paths.get(rel)
        if p is None:
            return None         # no such module under the root: no file, not a file that could not be read
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError as e:
            raise Unreadable("%s cannot be read: %s" % (rel, e))

    def mod(self, rel, src=None):
        """-> the Mod of `rel`, or None (no such file). Raises Unreadable when the file cannot be read or parsed. src: the
        text of `rel` that the caller has read already (Graph.text), so that the file is not read again."""
        if rel not in self._mods:
            m = None
            src = self.text(rel) if src is None else src
            if src is not None:
                try:
                    m = Mod(rel, src, ast.parse(src, rel))
                except (SyntaxError, ValueError) as e:    # a module the census cannot read: it could not look
                    raise Unreadable("%s does not parse: %s" % (rel, e))
            self._mods[rel] = m
        return self._mods[rel]

    def pick(self, name, near):
        """-> the file of module `name` (the one beside `near` when several share the name), or None."""
        rels = self.by_name.get(name) or []
        if len(rels) == 1:
            return rels[0]
        same = [r for r in rels if os.path.dirname(r) == os.path.dirname(near)]
        return same[0] if len(same) == 1 else None

    def func(self, name, near):
        """`module.function` -> (rel, qualified name) or None."""
        mn, _, fn = name.partition(".")
        rel = self.pick(mn, near)
        m = self.mod(rel) if rel else None
        return (rel, m.top[fn]) if m and fn in m.top else None

    def _named_in(self, rel, q):
        """-> the modules that the source of function q names (a loader names the module that it loads)."""
        key = (rel, q)
        if key not in self._named:
            m = self.mod(rel)
            text = _segment(m.lines(), m.funcs[q])
            if text is None:
                raise Unreadable("%s: the source of %s() has no position to read" % (rel, q))
            out = []
            for tok in sorted(set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))):
                if tok in self.by_name and tok != m.name:
                    r = self.pick(tok, rel)
                    if r:
                        out.append(r)
            self._named[key] = out
        return self._named[key]

    def _loaders(self, m, v):
        calls = []
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id in m.top:
            calls.append(v.func.id)
        elif isinstance(v, ast.Name) and v.id not in m.alias:
            calls.extend(m.assigned().get(v.id, ()))
        out = []
        for c in calls:
            out.extend(self._named_in(m.rel, m.top[c]))
        return out

    def _target(self, rel, name):
        r = self.pick(name, rel)
        mm = self.mod(r) if r else None
        return r, mm

    def edges(self, rel, q):
        """-> the set of (rel, qualified name) that function q of rel calls, names, or runs as a program."""
        key = (rel, q)
        if key in self._edges:
            return self._edges[key]
        m = self.mod(rel)
        node = m.funcs[q]
        out = set()
        discarded = set()
        for n in own_nodes(node):
            # A bare reference is discarded. References passed as callbacks can still be reached.
            if isinstance(n, ast.Expr) and isinstance(n.value, (ast.Name, ast.Attribute)):
                discarded.add(n.value)
            if n in discarded:
                continue
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                if n.id in m.top:
                    out.add((rel, m.top[n.id]))
                elif n.id in m.fromimp:
                    r, mm = self._target(rel, m.fromimp[n.id][0])
                    if mm and m.fromimp[n.id][1] in mm.top:
                        out.add((r, mm.top[m.fromimp[n.id][1]]))
            elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load):
                v = n.value
                if isinstance(v, ast.Name) and v.id in ("self", "cls"):
                    if n.attr in m.top:
                        out.add((rel, m.top[n.attr]))
                    continue
                if isinstance(v, ast.Name) and v.id in m.alias:
                    r, mm = self._target(rel, m.alias[v.id])
                    if mm and n.attr in mm.top:
                        out.add((r, mm.top[n.attr]))
                    continue
                for r in self._loaders(m, v):
                    mm = self.mod(r)
                    if mm and n.attr in mm.top:
                        out.add((r, mm.top[n.attr]))
            elif isinstance(n, (ast.List, ast.Tuple)):
                # a door program run by its file and verb: `[sys.executable, os.path.join(HERE, "x.py"), "verb", ...]`
                strs = _strs(n)
                for (prog, verb), targets in PROGRAM_VERBS.items():
                    if verb in strs and any(x == prog or x.endswith("/" + prog) for x in strs):
                        for t in targets:
                            hit = self.func(t, rel)
                            if hit:
                                out.add(hit)
        self._edges[key] = out
        return out

    def reach(self, starts):
        """-> every (rel, qualified name) reachable from `starts`."""
        seen, todo = set(), list(starts)
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            m = self.mod(k[0])
            if m is None or k[1] not in m.funcs:
                continue
            seen.add(k)
            todo.extend(self.edges(*k) - seen)
        return seen


# ---- the census -----------------------------------------------------------------------------------------------------

def _strs(node):
    """-> the strings of a list or tuple literal: its string elements, and the string arguments of its call elements
    (`os.path.join(HERE, "x.py")`)."""
    out = []
    for e in node.elts:
        if isinstance(e, ast.Constant) and isinstance(e.value, str):
            out.append(e.value)
        elif isinstance(e, ast.Call):
            out.extend(a.value for a in e.args if isinstance(a, ast.Constant) and isinstance(a.value, str))
    return out


def _argv_start(strs):
    for form in START_ARGV:
        if all(any(s == w or (w.endswith(".py") and s.endswith(w)) for s in strs) for w in form):
            return " ".join(form)
    return None


def start_calls(g, rel):
    """-> [(qualified function, line, what)] of each start call in the file `rel`."""
    text = g.text(rel)
    if text is None or not any(h in text for h in START_HINTS):
        return []
    m = g.mod(rel, text)
    if m is None:
        return []
    doors = {}
    for d in START_DOORS:
        mn, _, fn = d.partition(".")
        doors[(mn, fn)] = d
    out = []
    for q, node in m.funcs.items():
        for n in own_nodes(node):
            what = None
            if isinstance(n, ast.Call):
                f = n.func
                if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in m.alias:
                    what = doors.get((m.alias[f.value.id], f.attr))
                elif isinstance(f, ast.Attribute):
                    for r in g._loaders(m, f.value):
                        what = what or doors.get((os.path.basename(r)[:-3], f.attr))
                elif isinstance(f, ast.Name) and f.id in m.fromimp:
                    what = doors.get(m.fromimp[f.id])
                elif isinstance(f, ast.Name) and f.id in m.top and m.top[f.id] != q:
                    what = doors.get((m.name, f.id))      # the door's own file calls it by its bare name
            elif isinstance(n, (ast.List, ast.Tuple)):
                what = _argv_start(_strs(n))
            if what:
                out.append((q, n.lineno, what))
    return out


def _check_entry(name, spec, g):
    bad = []
    rel = spec["file"]
    m = g.mod(rel)
    if m is None:
        return ["%s: its file %s is missing" % (name, rel)], set()
    starts = []
    for q in spec["path"]:
        if q not in m.funcs:
            bad.append("%s: %s has no function %s(); name the new home of its path" % (name, rel, q))
        else:
            starts.append((rel, q))
    reached = g.reach(starts)
    reads, na = spec.get("reads") or {}, spec.get("na") or {}
    for k in sorted(set(reads) | set(na)):
        if k not in KINDS:
            bad.append("%s: %r is not a kind of decision (KINDS)" % (name, k))
    for k in KINDS:
        if k in reads and k in na:
            bad.append("%s: %s is both read and does-not-apply; keep one" % (name, k))
        elif k not in reads and k not in na:
            bad.append("%s: says nothing of %s (%s): name the reader it reads it through, or why it does not apply"
                       % (name, k, READERS[k]["what"]))
        elif k in na and not str(na[k]).strip():
            bad.append("%s: %s does not apply, with no reason" % (name, k))
        elif k in reads:
            r = reads[k]
            if r not in READERS[k]["readers"]:
                bad.append("%s: %s is not a reader of %s (its readers: %s)" % (name, r, k,
                                                                              ", ".join(READERS[k]["readers"])))
                continue
            node = g.func(r, rel)
            if node is None:
                bad.append("%s: the reader %s of %s is gone" % (name, r, k))
            elif node not in reached:
                bad.append("%s: is blind to %s: its path (%s:%s) never calls %s" % (
                    name, k, rel, ",".join(spec["path"]), r))
    return bad, reached


def census(root=SRC, starters=None, not_starters=None, graph=None):
    """-> [one line per fault]. Raises Unreadable when the tree or a reader's module cannot be read. graph: a Graph of
    `root` to read (a test's, with an overlay); else one is built."""
    starters = STARTERS if starters is None else starters
    not_starters = NOT_STARTERS if not_starters is None else not_starters
    if not os.path.isdir(os.path.join(root, "rimflow")):
        raise Unreadable("no rimflow/ under %s" % root)
    g = graph or Graph(root)
    for k, spec in READERS.items():
        for r in spec["readers"]:
            if g.func(r, "rimflow/x.py") is None and g.func(r, "Utils/x.py") is None:
                raise Unreadable("the reader %s of %s cannot be found under %s" % (r, k, root))
    bad, covered = [], set()
    for name in sorted(starters):
        b, reached = _check_entry(name, starters[name], g)
        bad.extend(b)
        covered |= reached
    excused = set()
    for rel in sorted(g.paths):
        calls = start_calls(g, rel)
        if rel in not_starters:
            if calls:
                excused.add(rel)
            continue
        for q, line, what in calls:
            if "%s::%s" % (rel, q) in not_starters:
                excused.add("%s::%s" % (rel, q))
            if (rel, q) not in covered and "%s::%s" % (rel, q) not in not_starters:
                bad.append("%s:%d %s() starts work (%s) and no starter on the list reaches it: add it to STARTERS, "
                           "or to NOT_STARTERS with its reason" % (rel, line, q, what))
    for k in sorted(set(not_starters) - excused):
        bad.append("NOT_STARTERS names %s, which makes no start call now: delete the entry (a stale entry would excuse "
                   "a new start there)" % k)
    return bad


def show(name, root=SRC):
    """-> lines: for each kind, the readers that the starter's path reaches."""
    spec = STARTERS[name]
    g = Graph(root)
    reached = g.reach([(spec["file"], q) for q in spec["path"]])
    out = ["%s (%s:%s), %d functions reached" % (name, spec["file"], ",".join(spec["path"]), len(reached))]
    for k in KINDS:
        got = [r for r in READERS[k]["readers"] if g.func(r, spec["file"]) in reached]
        out.append("  %-13s reaches %s" % (k, ", ".join(got) or "NONE"))
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    verb = argv[0] if argv else "census"
    if verb == "census":
        try:
            bad = census()
        except Unreadable as e:
            print("COULD NOT LOOK: %s" % e)
            return 2
        for b in bad:
            print("FAULT " + b)
        print("work starters census: %d starters, %d kinds, %d faults" % (len(STARTERS), len(KINDS), len(bad)))
        return 1 if bad else 0
    if verb == "show" and len(argv) == 2 and argv[1] in STARTERS:
        print("\n".join(show(argv[1])))
        return 0
    if verb == "starts":
        g = Graph(SRC)
        covered = {}
        for name, spec in STARTERS.items():
            for k in g.reach([(spec["file"], q) for q in spec["path"]]):
                covered.setdefault(k, name)
        for rel in sorted(g.paths):
            for q, line, what in start_calls(g, rel):
                ns = NOT_STARTERS.get(rel) or NOT_STARTERS.get("%s::%s" % (rel, q))
                who = covered.get((rel, q)) or ("NOT A STARTER: " + ns if ns else "NOT ON THE LIST")
                print("%s:%d %s() %s  <- %s" % (rel, line, q, what, who))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
