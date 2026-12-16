#!/usr/bin/env python3
"""measure.py - step 1 of the system integration of the pipeline: for each component, the inputs it was offered and the
outputs it gave, from the record. Item RIMMANDRAKE_MEASURE_COMPONENT_INPUTS_OUTPUTS_BEFORE_ROUTING_EVERY_CASE.

    python3 design/specs/2026-12-06-pipeline-integration/measure.py [--since D] [--until T] [--out components.json]

The period is fixed by default (since the Pacific day 2026-11-22, until UNTIL below), so a second run on the same
record gives the same data: no field holds the time of the run, every list is sorted, and each example is the earliest
record of its kind. A record written after UNTIL is not read. The data names each rule that grouped it.

Three answers stay apart in every count:
  a number      measured: the source was read and the rule counted it (0 = measured zero, looked and found none);
  "COULD NOT LOOK: <why>"  the source exists in principle but could not be read here;
  "NOT LOOKED: <why>"      this run did not read that source (the reason says why).

Read-only. It writes only the --out file. Exit 0 = written; 2 = the Conductor log could not be read (nothing written).
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
import conductor_measure as CM  # noqa: E402  (the one parser of the Conductor log's line forms)

UTC = dt.timezone.utc
SINCE = "2026-11-22"                 # a Pacific day: the brief's "from the record of 2026-11-22"
UNTIL = "2026-12-07T00:00:00Z"       # 2026-12-06 4:00 PM PST, before this run started: the fixed end of the period
ROOT = os.environ.get("RM_CLAUDEWORK", "/mnt/d/ClaudeWork")
RMW = os.path.join(ROOT, "rimmandrake")
DISP = os.path.join(RMW, "dispatcher")
SRC = {
    "conductor_log": CM.LOG,
    "ledger": os.path.join(REPO, "infrastructure", "state", "ledger", "events"),
    "ops_journal": os.path.join(DISP, "journal.jsonl"),
    "maturation_ticks": os.path.join(DISP, "maturation", "ticks.jsonl"),
    "maturation_hand_acts": os.path.join(DISP, "maturation", "hand_acts.jsonl"),
    "maturation_rescues": os.path.join(DISP, "maturation", "rescue_proposals.jsonl"),
    "maturation_voids": os.path.join(DISP, "maturation", "voids.jsonl"),
    "maturation_releases": os.path.join(DISP, "maturation", "releases.jsonl"),
    "list_dispatch_ticks": os.path.join(DISP, "list_dispatch", "ticks.jsonl"),
    "list_effect_ticks": os.path.join(DISP, "list_effect", "ticks.jsonl"),
    "red_dispatch_ticks": os.path.join(DISP, "red_dispatch", "ticks.jsonl"),
    "detached_records": os.path.join(DISP, "detached"),
    "run_end_classes": os.path.join(DISP, "run_end_classes.jsonl"),
    "filing_refusals": os.path.join(DISP, "filing_refusals"),
    "incident_store": os.path.join(RMW, "ops_watch", "told.jsonl"),
    "publish_door": os.path.join(ROOT, "logs", "rimmandrake", "publish_door.jsonl"),
    "publish_watchdog": os.path.expanduser("~/rm/.publish-watchdog/outcomes.jsonl"),
    "conductor_jobs": os.path.expanduser("~/rm/runs/conductor_jobs"),
    "testq_done": os.path.join(RMW, "testq", "done"),
    "judge_looks": os.path.join(REPO, "design", "concepts", "*", "version", "judge_looks", "verdicts.jsonl"),
}
ITEM = re.compile(r"\b((?:[A-Z][A-Z0-9]*_){2,}[A-Z0-9]+)\b")
ITEM_NAMED = re.compile(r"; item ((?:[A-Z][A-Z0-9]*_){2,}[A-Z0-9]+)(?=\s+RAISE FIRST|\s*$)")   # the line's own last word
INCIDENT = re.compile(r"\bINCIDENT ([a-z_]+-\d{14})\b")
HAND_SEATS = ("CONDUCTOR", "OWNER")
STATE_EVENTS = ("close", "drop", "supersede", "wait", "block")   # an event that settles where an item stands


# ---- the rules -------------------------------------------------------------------------------------------------------
# One row per output kind of the Conductor log: (component, origin, kind, outcome, receiver, regex on the entry's first
# line after the time). component = the program that wrote the line. origin = the component whose output or refusal
# the line reports (the hand-off that failed is component != origin). outcome: success | failure | refusal | alarm |
# act | info. receiver: who the line is for. The first rule that matches names the kind.
C_LD, C_LE, C_CLOSE = "ticket lane (list_dispatch.py)", "outcome checker (list_effect.py)", "rimflow close"
C_LAUNCH, C_END, C_LOC = "launcher (detached_helper.py)", "run end step (run_end_class.py)", "left-open continuation"
C_JOBS, C_ORL, C_DOOR = "Gemini/Codex job runner (conductor jobs)", "outside-review lander", "Work Desktop door"
C_OPS, C_INC, C_RST = "Ops dispatcher tick (dispatcher.py)", "incident ladder (incident.py)", "seat restart"
C_ROLE, C_SCR, C_TIMER = "role launcher (role_launch.py)", "scratch cleaner", "timer watch"
C_LOGIN, C_HELP, C_MAT = "login watch (login_watch.py)", "helper watch", "Dispatch tick (maturation_dispatch.py)"
C_WB, C_PW, C_ACCT = "work bundle", "publish watchdog", "account plan (account_plan.py)"
C_PUB, C_RED, C_OVER = "./publish", "red dispatch (red_dispatch.py)", "over-measure (overmeasure.py)"
C_CW, C_CR = "Conductor window", "Conductor role (headless runs)"
C_RA = "lane look (run_alive.py)"
COND, OWNER, NOBODY = "Conductor", "owner", "nobody"
NC = r"^NEEDS CONDUCTOR \(%s\):?\s*"
DE = r"^DISPATCHER ESCALATION \(%s"
LANE_NC = r"^NEEDS CONDUCTOR: rm-[\w-]+ \((?:relayed from [^;)]+; )?lane job\b[^)]*\): "   # run_alive._tell_lane's line
RULES = [
    # ticket lane
    (C_LD, C_LD, "lane idle while a machine is free", "alarm", COND, NC % "list_dispatch" + r"the Workshop lane holds"),
    (C_LD, "shape run", "shape run ended, still no check and no route", "failure", COND,
     NC % "list_dispatch" + r".*Shape run \S+ ended and the item still has neither"),
    (C_LD, C_LD, "no outcome check and no route", "refusal", COND, NC % "list_dispatch" + r".*neither an outcome check nor a route"),
    (C_LD, C_LAUNCH, "run ended with no LEFT OPEN note, check fails", "failure", COND,
     NC % "list_dispatch" + r".*ended with no LEFT OPEN"),
    (C_LD, C_LAUNCH, "work runs ended, check still fails", "failure", COND, NC % "list_dispatch" + r".*Work runs .*ended and the check still fails"),
    (C_LD, C_CLOSE, "close-fix run ended, close still refused (guard)", "refusal", COND,
     NC % "list_dispatch" + r".*close-fix run .*still refuses \(a guard\)"),
    (C_LD, C_CLOSE, "close-fix run ended, close still refused (owed criterion)", "refusal", COND,
     NC % "list_dispatch" + r".*close-fix run .*still refuses \(an owed criterion\)"),
    (C_LD, C_CLOSE, "close-fix run ended, close still refused (other)", "refusal", COND,
     NC % "list_dispatch" + r".*close-fix run .*still refuses"),
    (C_LD, C_LAUNCH, "launches in a row never started", "failure", COND, NC % "list_dispatch" + r".*launches in a row never started"),
    (C_LD, C_WB, "work bundle refused the ticket", "refusal", COND, NC % "list_dispatch" + r".*work bundle \S+ refused it"),
    (C_LD, C_LD, "the lane's own gates held the ticket", "refusal", COND, NC % "list_dispatch" + r".*each tick's gates held them"),
    (C_LD, C_CLOSE, "check holds, close refused", "refusal", COND, NC % "list_dispatch" + r".*outcome check (?:\S+ )?holds"),
    (C_LD, C_LD, "check still fails (other cause)", "failure", COND, NC % "list_dispatch" + r".*still fails"),
    # outcome checker
    (C_LE, C_CLOSE, "check holds, close refused: owed criterion", "refusal", COND, NC % "list_effect" + r".*close refused \(an owed criterion\)"),
    (C_LE, C_CLOSE, "check holds, close refused: operational item needs a live line", "refusal", COND,
     NC % "list_effect" + r".*close refused \(an operational item needs its live line\)"),
    (C_LE, C_CLOSE, "check holds, close refused: nothing to publish (already closed)", "refusal", COND,
     NC % "list_effect" + r".*nothing to publish"),
    (C_LE, C_CLOSE, "check holds, close refused: other refusal", "refusal", COND, NC % "list_effect" + r".*close refused"),
    (C_LE, C_LE, "check holds and item closed, still told", "success", COND, NC % "list_effect" + r".*\bclosed at\b"),
    (C_LE, C_CLOSE, "check holds, close refused (cause not on the line)", "refusal", COND, NC % "list_effect"),
    # job runner, lander, door
    (C_JOBS, C_JOBS, "job ended: done", "success", COND, NC % "slender job ended" + r".*: done\b"),
    (C_JOBS, C_JOBS, "job ended: void", "failure", COND, NC % "slender job ended" + r".*: void\b"),
    (C_JOBS, C_JOBS, "job ended: stalled", "failure", COND, NC % "slender job ended" + r".*: stalled\b"),
    (C_JOBS, C_JOBS, "job ended: failed", "failure", COND, NC % "slender job ended" + r".*: (?:failed|error)\b"),
    (C_JOBS, C_JOBS, "job unit inactive, read its result", "info", COND, NC % "slender job ended" + r".*is inactive"),
    (C_JOBS, C_JOBS, "job ended: other state", "info", COND, NC % "slender job ended"),
    (C_JOBS, C_JOBS, "no listed job active", "alarm", COND, NC % "slender jobs"),
    (C_JOBS, C_JOBS, "night watch RED on main", "failure", COND, NC % r"slender night watch RED[^)]*"),
    (C_JOBS, C_JOBS, "provider job failed, no fallback", "failure", COND, NC % "build provider"),
    (C_ORL, C_ORL, "outside-review branch not landed", "refusal", COND, NC % "outside_review_lander" + r".*is not landed"),
    (C_ORL, C_ORL, "other", "info", COND, NC % "outside_review_lander"),
    (C_DOOR, C_DOOR, "message: DONE of an order", "success", COND, NC % "work desktop door" + r".*from the Work Desktop: (?:DONE|ACK)"),
    (C_DOOR, C_DOOR, "message: hourly update or rollup", "info", COND,
     NC % "work desktop door" + r".*from the Work Desktop: (?:Hourly|HOUR \d+ ROLLUP|.*ROLLUP)"),
    (C_DOOR, C_DOOR, "message: alert or finding", "alarm", COND, NC % "work desktop door" + r".*from the Work Desktop: (?:URGENT|LEAK|ALERT|BLOCKED|STUCK)"),
    (C_DOOR, C_DOOR, "message: other", "info", COND, NC % "work desktop door"),
    # small programs that ask the Conductor
    (C_OVER, C_OVER, "checks ran that no change touched", "alarm", COND, NC % "overmeasure"),
    ("repairs-told (repairs_told)", "repairs-told (repairs_told)", "tell him a line", "info", COND, NC % "repairs_told"),
    (C_RED, C_LAUNCH, "fix attempt ended, red item still ready", "failure", COND, NC % "red_dispatch"),
    (C_CW, C_CW, "a timed wake the window set", "info", COND, NC % r"noon wake[^)]*"),
    # the lane look (run_alive.py): a lane job's hang or a freeze no record owns, here or relayed from another host
    (C_RA, C_RA, "lane job: frozen, no freeze record names it", "alarm", COND, LANE_NC + r"FROZEN:"),
    (C_RA, C_RA, "lane job: no sign of work", "alarm", COND, LANE_NC + r"NO SIGN OF WORK"),
    # the Ops dispatcher's escalations, by origin
    (C_OPS, C_INC, "incident unacked: maturation.paused", "alarm", COND, DE % r"incident:maturation-.*: maturation\.paused"),
    (C_OPS, C_INC, "incident unacked: maturation (other)", "alarm", COND, DE % r"incident:maturation-"),
    (C_OPS, C_INC, "incident unacked: disk.pool or seat dirt", "alarm", COND, DE % r"incident:(?:work_belt|disk)-.*disk\.(?:pool_breach|seat_dirt)"),
    (C_OPS, C_INC, "incident unacked: scratch dirt", "alarm", COND, DE % r"incident:disk-.*(?:scratch_dirty|scratch:sanity)"),
    (C_OPS, C_INC, "incident unacked: machine load over line", "alarm", COND, DE % r"incident:disk-.*load_over_line"),
    (C_OPS, C_INC, "incident unacked: RimWorld version off", "alarm", COND, DE % r"incident:disk-.*rimworld_version_off"),
    (C_OPS, C_INC, "incident unacked: seat restart stuck", "alarm", COND, DE % r"incident:seats-"),
    (C_OPS, C_INC, "incident unacked: queues stalled or blind", "alarm", COND, DE % r"incident:queues-"),
    (C_OPS, C_INC, "incident unacked: red test on origin (unrouted)", "alarm", COND, DE % r"incident:unrouted-.*tip:red"),
    (C_OPS, C_INC, "incident unacked: red tree check at publish", "alarm", COND, DE % r"incident:publish-"),
    (C_OPS, C_INC, "incident unacked: SteveDesktop lane", "alarm", COND, DE % r"incident:steve-"),
    (C_OPS, C_INC, "incident unacked: testing red", "alarm", COND, DE % r"incident:testing-"),
    (C_OPS, C_INC, "incident unacked: long helper", "alarm", COND, DE % r"incident:helpers-"),
    (C_OPS, C_INC, "incident unacked: refusals that nothing could pass", "alarm", COND, DE % r"incident:refusals-"),
    (C_OPS, C_INC, "incident unacked: timers failed", "alarm", COND, DE % r"incident:timers-"),
    (C_OPS, C_INC, "incident unacked: roles", "alarm", COND, DE % r"incident:roles-"),
    (C_OPS, C_INC, "incident unacked: accounts", "alarm", OWNER, DE % r"incident:accounts-"),
    (C_OPS, C_INC, "incident unacked: other cause", "alarm", COND, DE % r"incident:"),
    (C_OPS, C_RST, "seat restart held: background command running", "refusal", COND, DE % r"restart:\w+:held(?:_first)?\): .*background command"),
    (C_OPS, C_RST, "seat restart held: helper alive", "refusal", COND, DE % r"restart:\w+:held(?:_first)?\): .*helper\(s\) alive"),
    (C_OPS, C_RST, "seat restart held: quiet window", "refusal", COND, DE % r"restart:\w+:held(?:_first)?\): .*quiet window"),
    (C_OPS, C_RST, "seat restart held: other", "refusal", COND, DE % r"restart:\w+:held"),
    (C_OPS, C_RST, "seat over the hard token line, no safe boundary", "failure", COND, DE % r"restart:\w+:hard_"),
    (C_OPS, C_RST, "seat restart: other", "alarm", COND, DE % r"restart:"),
    (C_OPS, C_ROLE, "role run failed", "failure", COND, DE % r"role:\w+:failed"),
    (C_OPS, C_ROLE, "role run over budget", "alarm", COND, DE % r"role:\w+:overbudget"),
    (C_OPS, C_ROLE, "role over its expected day", "alarm", COND, DE % r"role:\w+:overspend_day"),
    (C_OPS, C_ROLE, "role run void (system fault)", "failure", COND, DE % r"role:\w+:system_fault"),
    (C_OPS, C_ROLE, "role waits on the owner", "info", OWNER, DE % r"role:\w+:waiting_owner"),
    (C_OPS, C_ROLE, "role: other", "alarm", COND, DE % r"role:"),
    (C_OPS, C_SCR, "scratch cleaner left dirt (end of run)", "failure", COND, DE % r"scratch:sanity:end"),
    (C_OPS, C_SCR, "scratch dirt at start of run", "alarm", COND, DE % r"scratch:sanity:start"),
    (C_OPS, C_TIMER, "a timer unit failed, no safe repair", "failure", COND, DE % r"timer:"),
    (C_OPS, C_LOGIN, "login deadline ahead", "alarm", OWNER, DE % r"login:deadline"),
    (C_OPS, C_LOGIN, "login dead", "failure", OWNER, DE % r"login:expired"),
    (C_OPS, C_LOGIN, "login back", "success", COND, DE % r"login:back"),
    (C_OPS, C_HELP, "Conductor helper ran long", "alarm", COND, DE % r"long_helper:"),
    (C_OPS, C_HELP, "window ended, helpers or reports lost", "failure", COND, DE % r"helper_lost:"),
    (C_OPS, C_HELP, "seat has no window", "failure", COND, DE % r"dead:"),
    (C_OPS, C_PUB, "ledger publish stuck", "failure", COND, DE % r"publish:"),
    (C_OPS, C_OPS, "other escalation", "alarm", COND, r"^DISPATCHER ESCALATION"),
    # launcher and run end
    (C_LAUNCH, C_LAUNCH, "run ended: success", "success", "run end step (program); the Conductor if delivered",
     r"^DETACHED RUN ENDED: \S+ on \S+(?: \([A-Z]+ seat\))?(?: on \w+)?: success\b"),
    (C_LAUNCH, C_LAUNCH, "run ended: killed by a pipe stop", "failure", COND, r"^DETACHED RUN ENDED: .*: killed: killed by pipe stop"),
    (C_LAUNCH, C_LAUNCH, "run ended: killed, exit code", "failure", COND, r"^DETACHED RUN ENDED: .*: killed: exit-code"),
    (C_LAUNCH, C_LAUNCH, "run ended: killed, cause unknown, no result", "failure", COND, r"^DETACHED RUN ENDED: .*: killed: unknown"),
    (C_LAUNCH, C_LAUNCH, "run ended: killed (other cause)", "failure", COND, r"^DETACHED RUN ENDED: .*: killed\b"),
    (C_LAUNCH, C_LAUNCH, "run ended: timeout", "failure", COND, r"^DETACHED RUN ENDED: .*: timeout\b"),
    (C_LAUNCH, C_LAUNCH, "run ended: claude error", "failure", COND, r"^DETACHED RUN ENDED: .*: exit-code/claude-error"),
    (C_LAUNCH, C_LAUNCH, "run ended: exit code", "failure", COND, r"^DETACHED RUN ENDED: .*: exit-code"),
    (C_LAUNCH, C_LAUNCH, "run ended: account limit", "failure", COND, r"^DETACHED RUN ENDED: .*: (?:account|limit|quota)"),
    (C_END, C_END, "clone returned, leftovers bundled", "info", "run end step (program); a continuation or a hand",
     r"^DETACHED RUN ENDED: .*clone \S+ returned, leftovers bundled"),
    (C_END, C_END, "clone returned clean", "success", NOBODY, r"^DETACHED RUN ENDED: .*clone \S+ returned"),
    (C_END, C_END, "clone kept, not returned", "failure", COND, r"^DETACHED RUN ENDED: .*clone \S+ KEPT"),
    (C_END, C_END, "clone not returned", "failure", COND, r"^DETACHED RUN ENDED: .*clone \S+ (?:not returned|kept|could not)"),
    (C_LAUNCH, C_LAUNCH, "run ended: outcome unknown (no exit read)", "failure", COND, r"^DETACHED RUN ENDED: [^:]*: unknown \("),
    (C_LAUNCH, C_LAUNCH, "run ended: other", "info", COND, r"^DETACHED RUN ENDED"),
    (C_LOC, C_LOC, "continue limit reached", "failure", COND, r"^LEFT OPEN CONTINUE: ALARM DETACHED_CONTINUE_LIMIT_REACHED"),
    (C_LOC, C_LOC, "a left-open run relaunched", "success", "launcher (program)", r"^LEFT OPEN CONTINUE"),
    (C_LOC, C_LAUNCH, "a stopped run resumed or parked", "success", NOBODY, r"^STOP RESUME"),
    # maturation
    (C_MAT, C_MAT, "rescue proposed", "alarm", COND, r"^RESCUE PROPOSED"),
    (C_MAT, C_LAUNCH, "a run long on one check", "alarm", COND, r"^LONG ON ONE CHECK"),
    (C_MAT, C_MAT, "stage ceiling spent while a game sits free", "alarm", COND, r"^CEILING SPENT"),
    (C_MAT, C_MAT, "hunt opened", "alarm", COND, r"^HUNT OPENED"),
    # work bundle
    (C_WB, C_WB, "bundle ended, every member has an outcome", "success", NOBODY, r"^WORK BUNDLE: .*ENDED: every member has an outcome"),
    (C_WB, C_WB, "bundle not restarted (alarm)", "failure", COND, r"^WORK BUNDLE: ALARM .*not restarted"),
    (C_WB, C_WB, "bundle fresh reader event", "info", COND, r"^WORK BUNDLE: .*fresh reader"),
    (C_WB, C_WB, "bundle refused or stopped", "refusal", COND, r"^WORK BUNDLE: .*(?:REFUSED|refused|stopped|STOPPED)"),
    (C_WB, C_WB, "other bundle line", "info", COND, r"^WORK BUNDLE"),
    (C_WB, C_WB, "monitor report written", "info", COND, r"^TEMPORARY WORK BUNDLE MONITOR"),
    # publish watchdog, account plan, pager
    (C_PW, C_PUB, "a check slot holder died", "failure", NOBODY, r"^PUBLISH WATCHDOG: .*(?:died without|dead waiter|no longer holds)"),
    (C_PW, C_PUB, "origin/main cannot be read", "failure", COND, r"^PUBLISH WATCHDOG: .*cannot be read"),
    (C_PW, C_PUB, "reading again", "success", NOBODY, r"^PUBLISH WATCHDOG: .*(?:can be read again|reads again)"),
    (C_PW, C_PW, "other watchdog line", "info", COND, r"^PUBLISH WATCHDOG"),
    (C_ACCT, C_ACCT, "account needs his ruling", "info", OWNER, r"^ACCOUNT END: .*needs your ruling"),
    (C_ACCT, C_ACCT, "switch, save order, warning or emergency", "act", NOBODY, r"^ACCOUNT END"),
    ("pager (pager.py)", "pager (pager.py)", "page sent", "info", OWNER, r"^PAGER"),
    # ops_watch, the Dispatch tick's owner stops, hand-written asks
    ("ops_watch (ops_watch.py)", "ops_watch (ops_watch.py)", "Ops alarm opened", "alarm", COND, r"^ops_watch ALARM"),
    ("ops_watch (ops_watch.py)", "ops_watch (ops_watch.py)", "Ops alarm worse", "alarm", COND, r"^ops_watch WORSE"),
    (C_MAT, C_MAT, "a stop that is his: card for the owner", "info", OWNER, r"^Maturation Pipeline: a stop that is his"),
    (C_INC, C_INC, "incident healed (note)", "success", COND, r"^INCIDENT \S+ \(rung \d+\): .*healed"),
    ("hand-written ask (no program)", "hand-written ask (no program)", "an ask written by a window or a headless run",
     "info", COND, r"^NEEDS CONDUCTOR(?::| [a-z_]+-\d{14}:)"),
    # the Conductor's own lines and headless runs
    (C_CR, C_CR, "headless Conductor run note", "act", COND,
     r"^(?:\(Conductor, incident run\)|\(headless quick run|Conductor headless run|HEADLESS CONDUCTOR|[Qq]uick run|"
     r"— quick run|scheduled quick check|Dispatcher ring |incident [a-z_]+-\d{14} |\d{1,2}:\d\d PST Conductor role)"),
    (C_CW, C_CW, "goodbye or handoff", "act", COND, r"^(?:GOODBYE|HANDOFF|AFTER GOODBYE)"),
    (C_CR, C_CR, "headless Conductor run report", "act", COND,
     r"^(?:CONDUCTOR ROLE|Conductor role|headless Conductor|QUICK RUN|QUICK CHECK|Operations)"),
    (C_CW, C_CW, "the window's own note or report", "act", COND,
     r"^(?:CONDUCTOR|WAKE|CLOSE-OUT|CODEX FLIGHT|Conductor window|Conductor wake|.*Conductor window)"),
]
RULES_C = [(c, o, k, oc, rc, re.compile(rx, re.S)) for c, o, k, oc, rc, rx in RULES]
ASKS = re.compile(r"^(?:NEEDS CONDUCTOR|DISPATCHER ESCALATION)")
REFUSAL = re.compile(r"\brefus", re.I)
SPLIT_TAGS = re.compile(r"^(RESCUE PROPOSED): (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ) (.*)")   # a tag written with no "T — "


def classify(first):
    for c, o, k, oc, rc, rx in RULES_C:
        if rx.search(first):
            return c, o, k, oc, rc, rx.pattern
    return None


# ---- small helpers ---------------------------------------------------------------------------------------------------

def ts_of(v):
    """an ISO text or an epoch number -> aware UTC datetime, or None."""
    if isinstance(v, (int, float)):
        return dt.datetime.fromtimestamp(v, UTC)
    if isinstance(v, str) and re.fullmatch(r"\d{9,}(?:\.\d+)?", v):
        return dt.datetime.fromtimestamp(float(v), UTC)
    if isinstance(v, str) and v:
        try:
            t = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
            return t if t.tzinfo else t.replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def norm(s, n=70):
    """the grouping rule for free text in journals: ids, paths, numbers and hashes become '#', then the first n chars."""
    s = str(s)
    s = re.sub(r"(?:/[\w.\-]+)+", "<path>", s)
    s = ITEM.sub("<ID>", s)
    s = re.sub(r"\b[0-9a-f]{7,40}\b", "#", s)
    s = re.sub(r"\d[\d,.]*", "#", s)
    return s[:n].strip()


NORM_RULE = ("free text grouped by measure.norm: a path -> <path>, an item id -> <ID>, a hex hash or a number -> '#', "
             "then the first 70 characters")


def jsonl(path, since, until, tkey=("at", "ts")):
    """-> (rows in [since, until), skipped) or raises OSError. skipped = {"unparsed": lines that are not JSON, "no_time":
    rows with no readable time under any of tkey}: a row this reader cannot place in time is counted, never dropped
    unseen (a silent drop would read as a measured zero)."""
    keys = (tkey,) if isinstance(tkey, str) else tuple(tkey)
    rows, bad, notime = [], 0, 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                bad += 1
                continue
            t = next((ts_of(r.get(k)) for k in keys if isinstance(r, dict) and ts_of(r.get(k))), None)
            if t is None:
                notime += 1
            elif since <= t < until:
                rows.append(r)
    return rows, {"unparsed": bad, "no_time": notime}


def kinds(counter, examples=None, limit=None):
    out = []
    for k, n in sorted(counter.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        row = {"kind": k, "count": n}
        if examples and k in examples:
            row["example"] = examples[k]
        out.append(row)
    return out[:limit] if limit else out


def hours(a, b):
    return round((b - a).total_seconds() / 3600.0, 2)


def could_not(why):
    return "COULD NOT LOOK: %s" % why


def not_looked(why):
    return "NOT LOOKED: %s" % why


# ---- the Conductor log ---------------------------------------------------------------------------------------------

def log_entries(since, until):
    with open(SRC["conductor_log"], encoding="utf-8", errors="replace") as f:
        es = CM.entries(f, since, until)
    out = []
    for e in es:
        lines = e["text"].split("\n")
        body = "\n".join([e["body"]] + lines[1:])
        first = body.split("\n\n")[0].replace("\n", " ")   # the entry's first paragraph: a check command may span lines
        out.append({"ts": e["ts"], "first": first, "text": e["text"]})
        for ln in lines[1:]:                      # a RESCUE PROPOSED line carries its own time after the tag
            m = SPLIT_TAGS.match(ln)
            if m:
                t = CM.parse_ts(m.group(2))
                if t and since <= t < until:
                    out.append({"ts": t, "first": m.group(1) + ": " + m.group(3), "text": ln})
    out.sort(key=lambda x: (x["ts"], x["first"]))
    return out


def classify_log(es):
    rows = []
    for e in es:
        hit = classify(e["first"])
        r = {"ts": e["ts"], "first": e["first"], "ask": bool(ASKS.match(e["first"])),
             "refusal_word": bool(REFUSAL.search(e["first"]))}
        if hit:
            r.update(dict(zip(("component", "origin", "kind", "outcome", "receiver", "rule"), hit)))
        else:
            r.update(component="unclassified", origin="unclassified", kind="unclassified", outcome="unclassified",
                     receiver=COND, rule=None)
        m = re.match(r"^NEEDS CONDUCTOR \([^)]*\):?\s*(?:\[[^\]]*\]\s*)?", e["first"])
        body = e["first"][m.end():] if m else e["first"]
        if e["first"].startswith(("DISPATCHER ESCALATION", "PUBLISH WATCHDOG", "ACCOUNT END", "PAGER")):
            im = ITEM_NAMED.search(body)          # these lines quote commands and paths: only "item <ID>" names the case
        else:
            im = ITEM.search(body)
        r["item"] = im.group(1) if im else None
        inc = INCIDENT.search(e["first"])
        r["incident"] = inc.group(1) if inc else None
        rows.append(r)
    return rows


# ---- the ledger: what the hands did on an item, and when it settled ----------------------------------------------------

def read_ledger(since, until):
    by_item = collections.defaultdict(list)
    n = 0
    for p in sorted(glob.glob(os.path.join(SRC["ledger"], "*.jsonl"))):
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                t = ts_of(r.get("ts"))
                if not t or t < since or t >= until or not r.get("id"):
                    continue
                n += 1
                hand = r.get("seat") in HAND_SEATS and not r.get("role_unit")
                by_item[r["id"]].append((t, r.get("event"), hand, r.get("seat")))
    for v in by_item.values():
        v.sort()
    return by_item, n


def incident_timelines(since, until):
    """-> {incident id: [(t, ev, hand, by)]} from the incident store: an ack or a close settles an incident; an ack by a
    seat other than Operations is a hand (the Conductor window or a headless Conductor run)."""
    rows, _ = jsonl(SRC["incident_store"], since, until)
    tl = collections.defaultdict(list)
    for r in rows:
        ev = r.get("ev")
        if ev not in ("acked", "closed", "opened"):
            continue
        by = str(r.get("ack_by") or "")
        tl[r.get("id")].append((ts_of(r.get("at")), "close" if ev == "closed" else ev,
                                ev == "acked" and by not in ("", "Operations"), by or "program"))
    for v in tl.values():
        v.sort(key=lambda x: (x[0], x[1]))
    return tl


def case_waits(rows, ledger, incidents, until):
    """Each Conductor-bound line that names an item (or an incident) is one case per (component, kind, item): from its
    first line to the first event after it that settles the item (a close, drop, supersede, wait or block, or any act of
    a hand) or the incident (an ack or a close). A case whose item was already closed, dropped or superseded when the
    line was written is 'already settled when told': it waited 0 and needed nothing."""
    cases = {}
    for r in rows:
        if r["receiver"] not in (COND, OWNER) or r["outcome"] == "act":
            continue
        ref = ("incident", r["incident"]) if r["incident"] else (("item", r["item"]) if r["item"] else None)
        if ref and ref[0] == "item" and ref[1] not in ledger:   # an upper-case word that is no ledger item (an env name)
            ref = None
        if not ref:
            continue
        key = (r["component"], r["kind"], ref)
        c = cases.setdefault(key, {"first": r["ts"], "lines": 0})
        c["lines"] += 1
    out = collections.defaultdict(lambda: {"cases": 0, "lines": 0, "already_settled_when_told": 0, "settled": 0,
                                           "open_at_end": 0, "waits_h": [], "hand_acts": 0,
                                           "hand_act_kinds": collections.Counter(), "settled_by": collections.Counter(),
                                           "keyed_by": collections.Counter(), "example_ref": None})
    for (comp, kind, ref), c in sorted(cases.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2], kv[1]["first"])):
        o = out[(comp, kind)]
        o["cases"] += 1
        o["lines"] += c["lines"]
        o["keyed_by"][ref[0]] += 1
        o["example_ref"] = o["example_ref"] or ref[1]
        tl = (incidents if ref[0] == "incident" else ledger).get(ref[1], [])
        prior = [x for x in tl if x[0] < c["first"]]
        if prior and prior[-1][1] in ("close", "drop", "supersede"):
            o["already_settled_when_told"] += 1
            o["waits_h"].append(0.0)
            continue
        end = None
        for x in tl:
            if x[0] < c["first"]:
                continue
            if x[1] in STATE_EVENTS + ("acked",) or x[2]:
                end = x
                break
        if end:
            o["settled"] += 1
            o["waits_h"].append(hours(c["first"], end[0]))
            o["settled_by"]["%s by %s" % (end[1], ("a hand (%s)" % end[3]) if end[2] else "a program or run")] += 1
        else:
            o["open_at_end"] += 1
            o["waits_h"].append(hours(c["first"], until))
        stop = end[0] if end else until
        for x in tl:
            if c["first"] <= x[0] <= stop and x[2]:
                o["hand_acts"] += 1
                o["hand_act_kinds"][x[1]] += 1
    res = {}
    for k, o in out.items():
        w = o.pop("waits_h")
        o["wait_h_sum"] = round(sum(w), 1)
        o["wait_h_median"] = round(statistics.median(w), 2) if w else None
        o["wait_h_max"] = max(w) if w else None
        for f in ("hand_act_kinds", "settled_by", "keyed_by"):
            o[f] = dict(sorted(o[f].items()))
        res[k] = o
    return res


# ---- the incident store -----------------------------------------------------------------------------------------------

def read_incidents(since, until):
    rows, bad = jsonl(SRC["incident_store"], since, until, tkey=("at", "ts", "told_at"))
    ev = collections.Counter(r.get("ev") or "told (an alarm row with no incident event)" for r in rows)
    opened = {}
    for r in rows:
        if r.get("ev") == "opened":
            opened[r["id"]] = r
    first_ack, first_close, ack_by = {}, {}, collections.Counter()
    for r in rows:
        i, t = r.get("id"), ts_of(r.get("at"))
        if r.get("ev") == "acked" and i not in first_ack:
            first_ack[i] = t
            ack_by[str(r.get("ack_by") or r.get("by") or "unknown")] += 1
        if r.get("ev") == "closed" and i not in first_close:
            first_close[i] = t
    by_cause = collections.defaultdict(lambda: {"opened": 0, "acked": 0, "closed": 0, "open_at_end": 0, "ack_h": [],
                                                "close_h": [], "reader": collections.Counter()})
    for i, r in sorted(opened.items()):
        t0 = ts_of(r.get("at"))
        b = by_cause[r.get("cause") or "unknown"]
        b["opened"] += 1
        b["reader"][str(r.get("reader"))] += 1
        if i in first_ack:
            b["acked"] += 1
            b["ack_h"].append(hours(t0, first_ack[i]))
        if i in first_close:
            b["closed"] += 1
            b["close_h"].append(hours(t0, first_close[i]))
        else:
            b["open_at_end"] += 1
    out = {}
    for c, b in sorted(by_cause.items()):
        out[c] = {"opened": b["opened"], "acked": b["acked"], "closed": b["closed"], "open_at_end": b["open_at_end"],
                  "readers": dict(sorted(b["reader"].items())),
                  "ack_h_median": round(statistics.median(b["ack_h"]), 2) if b["ack_h"] else None,
                  "close_h_median": round(statistics.median(b["close_h"]), 2) if b["close_h"] else None,
                  "close_h_sum": round(sum(b["close_h"]), 1)}
    return {"events": dict(sorted((str(k), v) for k, v in ev.items())), "bad_lines": bad, "by_cause": out,
            "acked_by": dict(sorted(ack_by.items()))}


# ---- the journals of each component -----------------------------------------------------------------------------------

def read_ops_journal(since, until):
    rows, bad = jsonl(SRC["ops_journal"], since, until)
    c, ex = collections.Counter(), {}
    for r in rows:
        k = "%s | %s" % (r.get("do"), norm(r.get("result")) if r.get("result") is not None else "(no result)")
        if r.get("do") == "alarm":
            k = "alarm %s | %s" % ((r.get("kind") or "").split(":")[0], norm(r.get("result")) if r.get("result") else "(no result)")
        c[k] += 1
        ex.setdefault(k, {"at": r.get("at"), "why": str(r.get("why"))[:300], "result": str(r.get("result"))[:200]})
    return {"rows": len(rows), "bad_lines": bad, "rule": "key = do | norm(result); an alarm adds its kind's first word. " + NORM_RULE,
            "kinds": kinds(c, ex, 60), "kinds_total": len(c)}


def read_maturation(since, until):
    ticks, bad = jsonl(SRC["maturation_ticks"], since, until)
    dec, launched = collections.Counter(), collections.Counter()
    for r in ticks:
        for mod, d in sorted((r.get("decisions") or {}).items()):
            if isinstance(d, list) and d:
                dec["%s -> %s" % (d[0], d[-1])] += 1
        for u in r.get("launched") or []:
            launched[norm(re.sub(r"-\d{9,}$", "", str(u)), 50)] += 1
    out = {"ticks": len(ticks), "bad_lines": bad,
           "inputs_rule": "each mod's decision per tick: [reason, n, act] -> 'reason -> act'",
           "decisions": kinds(dec), "launches": sum(launched.values()), "launch_kinds": kinds(launched, limit=25)}
    for name, key, field in (("hand_acts", "maturation_hand_acts", "kind"), ("rescues", "maturation_rescues", "kind"),
                             ("voids", "maturation_voids", "act")):
        try:
            rows, b2 = jsonl(SRC[key], since, until, tkey=("at", "ts", "recorded"))
            c, ex = collections.Counter(), {}
            for r in rows:
                k = str(r.get(field)) if r.get(field) is not None else (
                    "a time correction of an earlier act (at_fix)" if "at_fix" in r else "(no %s field)" % field)
                if name == "voids":
                    k = "%s by %s (%s)" % (r.get("act"), "a hand" if r.get("kind") == "hand" else "the tick", r.get("kind"))
                c[k] += 1
                ex.setdefault(k, {"at": r.get("at"), "mod": r.get("mod"), "what": str(r.get("what") or r.get("why") or "")[:300]})
            out[name] = {"rows": len(rows), "skipped": b2, "kinds": kinds(c, ex)}
        except OSError as e:
            out[name] = could_not(str(e))
    return out


def read_list_ticks(key, since, until):
    rows, bad = jsonl(SRC[key], since, until)
    states, n_launch, n_closed = collections.Counter(), 0, 0
    for r in rows:
        for k, v in (r.get("counts") or {}).items():
            if isinstance(v, (int, float)):
                states[k] += v
        n_launch += len(r.get("launched") or [])
        n_closed += len(r.get("closed") or [])
    return {"ticks": len(rows), "bad_lines": bad, "launched": n_launch, "closed": n_closed,
            "rule": "each tick's counts summed: ticket-ticks offered in each state (one ticket counts once per tick)",
            "ticket_ticks_by_state": kinds(states)}


RESULT_RULES = [
    ("success", r"^success\b"), ("timeout", r"^timeout\b"), ("killed: pipe stop", r"^killed: killed by pipe stop"),
    ("killed: exit code", r"^killed: exit-code"), ("killed: unknown", r"^killed: unknown"), ("killed: other", r"^killed"),
    ("exit-code/claude-error", r"^exit-code/claude-error"), ("exit code", r"^exit-code"), ("never started", r"never started|refused"),
    ("account limit", r"limit|quota"), ("void", r"void"),
]


def read_detached(since, until):
    c, ex, status, seat, steps = collections.Counter(), {}, collections.Counter(), collections.Counter(), collections.Counter()
    n = 0
    for p in sorted(glob.glob(os.path.join(SRC["detached_records"], "rm-detached-*.json"))):
        if p.endswith(".out.json"):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
        except (OSError, ValueError):
            c["(record unreadable)"] += 1
            continue
        if not isinstance(r, dict):          # a .json beside the records that is not a run record (a list)
            continue
        t = ts_of(r.get("at"))
        if not t or not (since <= t < until):
            continue
        n += 1
        res = str(r.get("result") or (r.get("host_end") or {}).get("result") or "")   # a remote run's end is in host_end
        if r.get("status") == "refused":                 # a launch that did not start: its reason is in `why`
            k = "launch refused: %s" % norm(re.split(r"\s*[(:]", str(r.get("why") or "no reason"))[0], 40)
            res = str(r.get("why") or "")
        else:
            k = None
        k = k or ("(no result: %s)" % r.get("status") if not res else next(
            (name for name, rx in RESULT_RULES if re.search(rx, res)), "unclassified"))
        c[k] += 1
        ex.setdefault(k, {"unit": r.get("unit"), "result": res[:200]})
        status[str(r.get("status"))] += 1
        seat[str(r.get("seat"))] += 1
        for s in r.get("steps") or []:
            steps[norm(s, 40)] += 1
    return {"records": n, "rule": "result text matched by RESULT_RULES, first match", "result_rules": RESULT_RULES,
            "results": kinds(c, ex), "status": kinds(status), "seats": kinds(seat), "end_steps": kinds(steps, limit=20)}


def read_run_end(since, until):
    rows, bad = jsonl(SRC["run_end_classes"], since, until)
    c, ex = collections.Counter(), {}
    for r in rows:
        k = "%s | class %s | %s | %s" % (r.get("kind"), r.get("class"), "delivered" if r.get("delivered") else "not delivered",
                                         norm((r.get("reasons") or [""])[0], 60))
        c[k] += 1
        ex.setdefault(k, {"at": r.get("at"), "unit": r.get("unit"), "reasons": r.get("reasons")})
    first = min((ts_of(r.get("at")) for r in rows), default=None)
    return {"rows": len(rows), "bad_lines": bad, "first_row": iso(first),
            "rule": "kind | class | delivered | norm(first reason). " + NORM_RULE, "kinds": kinds(c, ex)}


def read_filing_refusals(since, until):
    c, ex, n, skipped = collections.Counter(), {}, 0, collections.Counter()
    for p in sorted(glob.glob(os.path.join(SRC["filing_refusals"], "*.jsonl"))):
        rows, bad = jsonl(p, since, until)
        skipped.update(bad)
        for r in rows:
            n += 1
            k = "%s | %s" % (r.get("kind") or r.get("resolved") or "?", r.get("cause") or r.get("class") or r.get("checked") or "")
            c[k] += 1
            ex.setdefault(k, {k2: str(v)[:160] for k2, v in sorted(r.items())[:6]})
    return {"rows": n, "skipped": dict(sorted(skipped.items())), "rule": "kind-or-resolved | cause-or-class-or-checked",
            "kinds": kinds(c, ex)}


PUB_RULES = [
    ("PUBLISHED", r"^PUBLISHED\b"), ("LANDED, CLONE NOT MOVED", r"LANDED, CLONE NOT MOVED"),
    ("refused: pipeline check red", r"pipeline check\(s\) red"), ("refused: whole-tree check red", r"whole-tree check\(s\) red"),
    ("refused: nothing to publish", r"nothing to publish"), ("refused: pre-push hook", r"pre-push hook"),
    ("refused: replay conflict", r"stopped on a conflict"), ("refused: DLL rebuild failed", r"rebuild of .* failed"),
    ("refused: git add pathspec", r"git add .*failed"), ("refused: branch not moved", r"branch was not moved"),
    ("refused: polish door", r"polish"), ("refused: other", r"^REFUSED"),
    ("error: SystemExit", r"SystemExit"), ("error: KeyboardInterrupt", r"KeyboardInterrupt"), ("error: other", r"^ERROR"),
]


def read_publish(since, until):
    rows, bad = jsonl(SRC["publish_door"], since, until, tkey="start")
    c, ex, lane, waits = collections.Counter(), {}, collections.Counter(), collections.defaultdict(list)
    for r in rows:
        res = str(r.get("result") or "")
        k = next((name for name, rx in PUB_RULES if re.search(rx, res)), "unclassified")
        c[k] += 1
        ex.setdefault(k, {"start": r.get("start"), "run": r.get("run"), "result": res[:240]})
        lane[str(r.get("lane"))] += 1
        if isinstance(r.get("slot_wait_s"), (int, float)):
            waits[k].append(r["slot_wait_s"])
    first = min((ts_of(r.get("start")) for r in rows), default=None)
    return {"rows": len(rows), "bad_lines": bad, "first_row": iso(first), "rule": "result text matched by PUB_RULES",
            "pub_rules": PUB_RULES, "results": kinds(c, ex), "lanes": kinds(lane),
            "slot_wait_h_sum_by_result": {k: round(sum(v) / 3600.0, 1) for k, v in sorted(waits.items())}}


def read_watchdog(since, until):
    rows, bad = jsonl(SRC["publish_watchdog"], since, until)
    c, ex = collections.Counter(), {}
    for r in rows:
        k = str(r.get("kind"))
        c[k] += 1
        ex.setdefault(k, {"at": r.get("at"), "text": str(r.get("text"))[:240]})
    return {"rows": len(rows), "bad_lines": bad, "rule": "the row's kind field", "kinds": kinds(c, ex)}


def read_jobs(since, until):
    c, ex, prov, n = collections.Counter(), {}, collections.Counter(), 0
    fresh = collections.Counter()
    for d in sorted(glob.glob(os.path.join(SRC["conductor_jobs"], "*"))):
        try:
            with open(os.path.join(d, "run.json"), encoding="utf-8") as f:
                run = json.load(f)
        except (OSError, ValueError):
            c["(no readable run.json)"] += 1
            continue
        t = ts_of(run.get("at"))
        if not t or not (since <= t < until):
            continue
        n += 1
        prov[str(run.get("provider"))] += 1
        try:
            with open(os.path.join(d, "done.json"), encoding="utf-8") as f:
                done = json.load(f)
            st = str(done.get("state") or "")
            if not st and done.get("run") is not None:           # a Codex job's done.json holds its run (a text), not a state
                st = "codex run %s" % ("error" if re.search(r"is_error'?\"?:\s*True", str(done["run"])) else "ended")
            k = "%s | ok=%s" % (norm(st, 60), done.get("ok"))
        except FileNotFoundError:
            k, st = "(no done.json: running or died)", ""
        except (OSError, ValueError):
            k, st = "(done.json unreadable)", ""
        c[k] += 1
        ex.setdefault(k, {"job": os.path.basename(d), "item": run.get("item"), "state": st[:200]})
        for fr in ("fresh-review.json",):
            p = os.path.join(d, fr)
            if os.path.exists(p):
                try:
                    with open(p, encoding="utf-8") as f:
                        v = json.load(f)
                    fresh[norm(v.get("verdict") or v.get("state") or v.get("result") or "?", 40)] += 1
                except (OSError, ValueError):
                    fresh["(unreadable)"] += 1
    return {"jobs": n, "rule": "norm(done.json state) | ok; " + NORM_RULE, "providers": kinds(prov), "ends": kinds(c, ex),
            "fresh_review_verdicts": kinds(fresh)}


def read_testq(since, until):
    c, ex, lane, n = collections.Counter(), {}, collections.Counter(), 0
    for p in sorted(glob.glob(os.path.join(SRC["testq_done"], "*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
        except (OSError, ValueError):
            c["(unreadable)"] += 1
            continue
        t = ts_of(r.get("finished"))
        if not t or not (since <= t < until):
            continue
        n += 1
        res = r.get("result") or {}
        ing = r.get("ingested") or {}
        k = "cancelled" if r.get("cancelled") else "%s | ingested %s" % (
            norm(res.get("outcome") or res.get("status") or res.get("verdict") or "?", 30), ing.get("result", "no"))
        c[k] += 1
        ex.setdefault(k, {"job": (r.get("job") or {}).get("id"), "mod": (r.get("job") or {}).get("mod")})
        lane[str((r.get("job") or {}).get("lane"))] += 1
    return {"jobs": n, "rule": "cancelled, else norm(result outcome|status|verdict) | ingested result", "ends": kinds(c, ex),
            "lanes": kinds(lane)}


def read_judge_looks(since, until):
    c, ex, n, skipped = collections.Counter(), {}, 0, collections.Counter()
    for p in sorted(glob.glob(SRC["judge_looks"])):
        rows, bad = jsonl(p, since, until)
        skipped.update(bad)
        mod = p.split(os.sep)[-4]
        for r in rows:
            n += 1
            k = "%s | %s" % (r.get("kind"), r.get("cause") or r.get("verdict") or r.get("calibration_status") or "?")
            c[k] += 1
            ex.setdefault(k, {"mod": mod, "at": r.get("at"), "why": str(r.get("why") or "")[:200]})
    return {"rows": n, "skipped": dict(sorted(skipped.items())), "rule": "kind | cause-or-verdict-or-calibration_status",
            "kinds": kinds(c, ex)}


def guard(fn, *a):
    try:
        return fn(*a)
    except FileNotFoundError as e:
        return could_not("missing: %s" % e.filename)
    except OSError as e:
        return could_not("%s: %s" % (type(e).__name__, e))


# ---- assumptions: each one a rule over the log rows, counted where the record shows it broken ---------------------------

ASSUMPTIONS = [
    (C_LD, "every ticket it is offered has an outcome check or a route", [C_LD + "|no outcome check and no route",
                                                                          C_LD + "|shape run ended, still no check and no route"]),
    (C_LD, "a work run that does not finish leaves a LEFT OPEN note or a wait", [C_LD + "|run ended with no LEFT OPEN note, check fails"]),
    (C_LD, "a launch it makes starts", [C_LD + "|launches in a row never started"]),
    (C_LD, "a close-fix run can make `rimflow close` accept", [C_LD + "|close-fix run ended, close still refused (guard)",
                                                               C_LD + "|close-fix run ended, close still refused (owed criterion)",
                                                               C_LD + "|close-fix run ended, close still refused (other)"]),
    (C_LD, "a work bundle takes each ticket it is given", [C_LD + "|work bundle refused the ticket"]),
    (C_LE, "`rimflow close` accepts a close when the outcome check holds",
     [C_LE + "|check holds, close refused: owed criterion", C_LE + "|check holds, close refused: operational item needs a live line",
      C_LE + "|check holds, close refused: nothing to publish (already closed)", C_LE + "|check holds, close refused: other refusal",
      C_LE + "|check holds, close refused (cause not on the line)"]),
    (C_OPS, "a seat restart finds no background command or helper running",
     [C_OPS + "|seat restart held: background command running", C_OPS + "|seat restart held: helper alive"]),
    (C_OPS, "an incident is acked by a reader within its ack time", ["%s|%s" % (C_OPS, k) for k in [
        "incident unacked: maturation.paused", "incident unacked: maturation (other)", "incident unacked: disk.pool or seat dirt",
        "incident unacked: scratch dirt", "incident unacked: machine load over line", "incident unacked: RimWorld version off",
        "incident unacked: seat restart stuck", "incident unacked: queues stalled or blind", "incident unacked: red test on origin (unrouted)",
        "incident unacked: red tree check at publish", "incident unacked: SteveDesktop lane", "incident unacked: testing red",
        "incident unacked: long helper", "incident unacked: refusals that nothing could pass", "incident unacked: timers failed",
        "incident unacked: roles", "incident unacked: accounts", "incident unacked: other cause"]]),
    (C_OPS, "a timer unit that fails has a safe automatic repair", [C_OPS + "|a timer unit failed, no safe repair"]),
    (C_OPS, "the live login stays alive", [C_OPS + "|login dead", C_OPS + "|login deadline ahead"]),
    (C_OPS, "a role run ends within its budget and its day", [C_OPS + "|role run over budget", C_OPS + "|role over its expected day",
                                                             C_OPS + "|role run failed"]),
    (C_JOBS, "a provider job needs no live game and no Claude fallback", [C_JOBS + "|job ended: void", C_JOBS + "|provider job failed, no fallback"]),
    (C_JOBS, "a job's end is taken up by a program", [C_JOBS + "|job ended: done", C_JOBS + "|job unit inactive, read its result",
                                                      C_JOBS + "|job ended: other state"]),
    (C_ORL, "a reviewer branch can be landed by the program", [C_ORL + "|outside-review branch not landed"]),
    (C_LAUNCH, "a run ends with a result file", [C_LAUNCH + "|run ended: killed, cause unknown, no result"]),
    (C_PW, "origin/main is readable", [C_PW + "|origin/main cannot be read"]),
    (C_PW, "a check-slot holder releases its slot", [C_PW + "|a check slot holder died"]),
    (C_LOC, "a left-open run finishes within the continue limit", [C_LOC + "|continue limit reached"]),
]


# ---- inputs: each kind a component was offered, marked valid, held (valid, but a gate or a hold waits) or invalid -----
# (component, source name, field, [(regex on the kind, class, what the component did with it)]). The first row that
# matches classes a kind; a kind no row matches is "valid". "what it did" names only acts the record shows.
INPUT_CLASSES = [
    (C_LD, "ticks.jsonl", "ticket_ticks_by_state", [
        (r"^close_refused$", "invalid", "the check holds but `rimflow close` refuses: a close-fix run, then a NEEDS CONDUCTOR line"),
        (r"^launch_failed$|^codex_launch_failed$|^host_refused$", "invalid", "retried each tick; after the third, a NEEDS CONDUCTOR line"),
        (r"^reshape$|^adopt_too_heavy$|^adopt_refused$", "invalid", "no check and no route, or too wide to adopt: a shape run, then a NEEDS CONDUCTOR line"),
        (r"^not_found$|^no_bundle$|^codex_void$|^codex_lander_failed$|^codex_returned_to_claude$", "invalid",
         "skipped or handed back; no NEEDS CONDUCTOR kind of its own in the log"),
        (r"^(?:off|waiting|walk_wait|blocked|pipeline_paused|waits_on|slots_full|machine_load|held|bundle_hold|chain_stop|"
         r"account_hold|system_wait|pool_full|judge_waits_game|gemini_waits|codex_order_waits|codex_waits|codex_parked|stopped|"
         r"queued|owed)$", "held", "waits; the next tick looks again"),
    ]),
    (C_LE, "ticks.jsonl", "ticket_ticks_by_state", [
        (r"^close_refused$", "invalid", "a NEEDS CONDUCTOR line, then no second close until the item or its check changes"),
        (r"^(?:off|pipeline_paused|blind|run_live)$", "held", "waits; the next tick looks again"),
    ]),
    (C_MAT, "maturation journals", "decisions", [
        (r"^(?:system_fault|launch_retry|visit_unfinished|coverage_stop|cycle_limit|designer_chain_cap|fixer_spent|"
         r"steward_spent|holder_spent|ceiling|blind|blocked|stopped) ->", "invalid",
         "the mod paused (the act field); a rescue proposal or an incident line follows for some kinds"),
        (r"^(?:owner_hold|owner|not_advancing|control_off|held|rested|pipeline_paused) ->", "held", "held by a hold or a rule"),
        (r"^(?:slots_full|bridge_held|driver_busy|account_hold|load_wait|launch_wait|whole_job_queued|designer_wait|"
         r"settling|repairing|live) ->", "held", "waits; the next tick looks again"),
    ]),
    (C_LAUNCH, "detached run records", "results", [
        (r"^launch refused", "invalid", "the run never started; the record says why (a control OFF or a mod not advancing)"),
        (r"^\(no result", "invalid", "a record with no result: the run died, still runs, or its end was not written"),
    ]),
    (C_PUB, "publish door log", "results", [
        (r"nothing to publish|git add pathspec|branch not moved|replay conflict", "invalid",
         "refused to the calling run, with the repair named; nothing pushed"),
        (r"check red|pre-push hook|DLL rebuild", "invalid", "refused to the calling run (a fault of substance or a red check); commit kept"),
        (r"^error", "invalid", "the publish stopped (SystemExit or a kill); the calling run sees the exit"),
    ]),
    ("SteveDesktop test lane (testq)", "testq done records", "ends", [
        (r"^(?:REFUSED|INVALID)", "invalid", "the job ends refused or invalid; ingest records nothing for it"),
        (r"^cancelled", "invalid", "cancelled; no verdict"),
    ]),
]


def inputs_view(comp):
    for c, src, field, rows in INPUT_CLASSES:
        v = comp.get(c, {}).get("sources", {}).get(src)
        if not isinstance(v, dict) or field not in v:
            if c in comp:
                comp[c]["inputs"] = v if isinstance(v, str) else not_looked("no %s field in %s" % (field, src))
            continue
        out, tot = [], collections.Counter()
        for x in v[field]:
            cls, did = "valid", "worked"
            for rx, k, what in rows:
                if re.search(rx, str(x["kind"])):
                    cls, did = k, what
                    break
            out.append({"kind": x["kind"], "count": x["count"], "class": cls, "what_it_did": did})
            tot[cls] += x["count"]
        comp[c]["inputs"] = {"source": src, "field": field, "rule": "INPUT_CLASSES, first regex that matches; else valid",
                             "totals": dict(sorted(tot.items())), "kinds": out}


# ---- the whole measurement --------------------------------------------------------------------------------------------

def measure(since, until):
    es = log_entries(since, until)
    rows = classify_log(es)
    ledger, n_ledger = read_ledger(since, until)
    try:
        incidents = incident_timelines(since, until)
    except OSError:
        incidents = {}
    waits = case_waits(rows, ledger, incidents, until)

    comp = collections.OrderedDict()
    def C(name):
        return comp.setdefault(name, {"component": name, "log_outputs": [], "sources": {}, "assumptions": []})

    by = collections.defaultdict(lambda: {"count": 0, "asks": 0, "example": None, "first": None, "last": None, "items": set()})
    for r in rows:
        key = (r["component"], r["origin"], r["kind"], r["outcome"], r["receiver"], r["rule"])
        b = by[key]
        b["count"] += 1
        b["asks"] += r["ask"]
        if r["item"]:
            b["items"].add(r["item"])
        if b["example"] is None:
            b["example"] = r["first"][:600]
            b["first"] = iso(r["ts"])
        b["last"] = iso(r["ts"])
    for key, b in sorted(by.items(), key=lambda kv: (kv[0][0], -kv[1]["count"], kv[0][2])):
        c, o, k, oc, rc, rule = key
        w = waits.get((c, k))
        C(c)["log_outputs"].append({
            "kind": k, "origin": o, "outcome": oc, "receiver": rc, "count": b["count"], "asks_conductor_lines": b["asks"],
            "distinct_items": len(b["items"]), "first": b["first"], "last": b["last"], "rule": rule,
            "example": b["example"], "conductor_wait": w if w else (
                not_looked("the lines name no item and no incident, so no later act can be tied to them") if rc in (COND, OWNER) and oc != "act"
                else None)})

    for c, text, keys in ASSUMPTIONS:
        n = 0
        for (cc, o, k, oc, rc, rule), b in by.items():
            if "%s|%s" % (cc, k) in keys:
                n += b["count"]
        C(c)["assumptions"].append({"assumption": text, "broken_lines": n, "rule": "the sum of the log kinds: " + "; ".join(keys)})

    # journals, each under its component
    C(C_MAT)["sources"]["maturation journals"] = guard(read_maturation, since, until)
    C(C_LD)["sources"]["ticks.jsonl"] = guard(read_list_ticks, "list_dispatch_ticks", since, until)
    C(C_LE)["sources"]["ticks.jsonl"] = guard(read_list_ticks, "list_effect_ticks", since, until)
    C(C_RED)["sources"]["ticks.jsonl"] = guard(read_list_ticks, "red_dispatch_ticks", since, until)
    C(C_LAUNCH)["sources"]["detached run records"] = guard(read_detached, since, until)
    C(C_END)["sources"]["run_end_classes.jsonl"] = guard(read_run_end, since, until)
    C(C_OPS)["sources"]["journal.jsonl"] = guard(read_ops_journal, since, until)
    C(C_INC)["sources"]["incident store (told.jsonl)"] = guard(read_incidents, since, until)
    C(C_PUB)["sources"]["publish door log"] = guard(read_publish, since, until)
    C(C_PW)["sources"]["outcomes.jsonl"] = guard(read_watchdog, since, until)
    C(C_JOBS)["sources"]["conductor_jobs folders"] = guard(read_jobs, since, until)
    C("SteveDesktop test lane (testq)")["sources"]["testq done records"] = guard(read_testq, since, until)
    C("judge_beside.py")["sources"]["judge_looks verdicts"] = guard(read_judge_looks, since, until)
    C("filing gate (rimflow file)")["sources"]["filing_refusals"] = guard(read_filing_refusals, since, until)
    C(C_CLOSE)["sources"]["refusals"] = not_looked(
        "`rimflow close` prints its refusal and keeps no record of it; its refusals are counted where a program reported "
        "them (the outcome checker's and the ticket lane's lines, origin rimflow close)")
    C("fresh reader (fresh_reader.py)")["sources"]["sealed reads"] = not_looked(
        "the sealed reads sit beside each job (counted under the job runner: fresh_review_verdicts); no single record of "
        "every read was found in this run")
    C("report_cards.py")["sources"]["cards"] = not_looked("the cards are state per mod version, with no history of offers")
    C("game lock (game_lock.py)")["sources"]["lock"] = not_looked("one live lock file per game, no history; the ledger's bridge "
                                                                 "events are counted under the ledger row")
    C("dead-man check (deadman_check.py)")["sources"]["promises"] = not_looked(
        "its rechecks write `rimflow live` events, counted in the ledger row; its own state file holds no history")
    C("Codex lane")["sources"]["lane"] = not_looked("its jobs are counted under the job runner (provider Codex)")
    C("machine load (shared resource)")["sources"]["load"] = (
        "its signals are counted elsewhere: the incident cause 'disk' (load_over_line), the publish waits for check slots, "
        "and the Ops journal's tick-budget kills (owed_sources KILLED, publish KILLED)")

    inputs_view(comp)
    for c in comp.values():
        c.setdefault("inputs", not_looked("no record of the inputs this component was offered was read in this run; its "
                                          "outputs above are the measured side"))

    # the ledger as a whole: who wrote what
    ev = collections.Counter()
    for item, evs in ledger.items():
        for t, e, hand, seat in evs:
            ev["%s by %s" % (e, "a hand" if hand else "a program or run")] += 1
    ledger_row = {"events": n_ledger, "items": len(ledger),
                  "rule": "a hand = seat CONDUCTOR or OWNER with no role_unit (ESTIMATE: a timer that calls rimflow with no "
                          "unit also reads as a hand)", "kinds": kinds(ev)}

    # the period's totals and the checks of the brief's level
    asks = [r for r in rows if r["ask"]]
    refusal_lines = [r for r in rows if r["refusal_word"]]
    unc = [r for r in rows if r["component"] == "unclassified"]
    unc_by = collections.Counter(re.sub(r"[0-9a-f]{8,}|\d+", "#", r["first"])[:60] for r in unc)
    totals = {
        "log_entries": len(rows),
        "asks_lines": len(asks), "asks_classified": sum(1 for r in asks if r["component"] != "unclassified"),
        "refusal_word_lines": len(refusal_lines),
        "refusal_word_lines_classified": sum(1 for r in refusal_lines if r["component"] != "unclassified"),
        "unclassified": {"count": len(unc), "by_start": kinds(unc_by),
                         "asks": sum(1 for r in unc if r["ask"]), "refusal_word": sum(1 for r in unc if r["refusal_word"])},
        "by_receiver": dict(sorted(collections.Counter(r["receiver"] for r in rows).items())),
        "by_outcome": dict(sorted(collections.Counter(r["outcome"] for r in rows).items())),
        "handoff_failures": sum(1 for r in rows if r["origin"] != r["component"] and r["outcome"] in ("failure", "refusal")),
    }
    # the costliest kinds: by summed wait, by hand acts, by lines that ask the Conductor
    cost = []
    for c in comp.values():
        for o in c["log_outputs"]:
            w = o["conductor_wait"] if isinstance(o["conductor_wait"], dict) else None
            if o["receiver"] not in (COND, OWNER) or o["outcome"] == "act":
                continue
            cost.append({"component": c["component"], "kind": o["kind"], "origin": o["origin"], "lines": o["count"],
                         "wait_h_sum": w["wait_h_sum"] if w else "NOT MEASURED", "hand_acts": w["hand_acts"] if w else "NOT MEASURED",
                         "wait_h_median": w["wait_h_median"] if w else None,
                         "already_settled_when_told": w["already_settled_when_told"] if w else None,
                         "cases": w["cases"] if w else None, "open_at_end": w["open_at_end"] if w else None})
    inc = comp[C_INC]["sources"]["incident store (told.jsonl)"]
    if isinstance(inc, dict):
        for cause, b in inc["by_cause"].items():
            cost.append({"component": C_INC, "kind": "incident cause %s (opened to closed)" % cause, "origin": C_INC,
                         "lines": b["opened"], "wait_h_sum": b["close_h_sum"], "hand_acts": "NOT MEASURED",
                         "wait_h_median": b["close_h_median"], "already_settled_when_told": None,
                         "cases": b["opened"], "open_at_end": b["open_at_end"]})
    def wkey(x):
        return -(x["wait_h_sum"] if isinstance(x["wait_h_sum"], (int, float)) else -1)
    by_wait = sorted(cost, key=lambda x: (wkey(x), -x["lines"], x["kind"]))
    by_acts = sorted(cost, key=lambda x: (-(x["hand_acts"] if isinstance(x["hand_acts"], int) else -1), -x["lines"], x["kind"]))
    by_lines = sorted(cost, key=lambda x: (-x["lines"], x["kind"]))
    return {
        "item": "RIMMANDRAKE_MEASURE_COMPONENT_INPUTS_OUTPUTS_BEFORE_ROUTING_EVERY_CASE",
        "period": {"since": iso(since), "until": iso(until), "since_rule": "the Pacific day %s" % SINCE},
        "answers": {"a number": "measured; 0 = looked and found none",
                    "COULD NOT LOOK": "the source could not be read here; the reason follows",
                    "NOT LOOKED": "this run did not read that source; the reason follows",
                    "NOT MEASURED": "the field has no instrument (said beside it)"},
        "sources": {k: v for k, v in sorted(SRC.items())},
        "log_rules": [{"component": c, "origin": o, "kind": k, "outcome": oc, "receiver": rc, "regex": rx}
                      for c, o, k, oc, rc, rx in RULES],
        "totals": totals,
        "costliest": {"by_wait_hours": by_wait[:25], "by_hand_acts": by_acts[:25], "by_lines": by_lines[:25]},
        "ledger": ledger_row,
        "components": [comp[k] for k in sorted(comp)],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--since", default=SINCE)
    ap.add_argument("--until", default=UNTIL)
    ap.add_argument("--out", default=os.path.join(HERE, "components.json"))
    a = ap.parse_args(argv)
    since, until = CM.day_bound(a.since), CM.day_bound(a.until)
    try:
        data = measure(since, until)
    except OSError as e:
        print("COULD NOT LOOK: %s (nothing written)" % e, file=sys.stderr)
        return 2
    tmp = a.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=False, ensure_ascii=False, default=str)
        f.write("\n")
    os.replace(tmp, a.out)
    t = data["totals"]
    print("WROTE %s: %d log entries, %d ask lines (%d classed), %d unclassified, %d components" % (
        a.out, t["log_entries"], t["asks_lines"], t["asks_classified"], t["unclassified"]["count"], len(data["components"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
