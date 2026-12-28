#!/usr/bin/env python3
"""list_dispatch.py: the Workshop Pipeline's Waiting, Ready and Work stages. No model, no tokens of its own.

Item RIMMANDRAKE_BUILD_LIST_LANE_ON_RED_DISPATCH_GOALS_FIRST, step 2 of
design/specs/2026-11-22-coordination-every-agent-must-use/plan.md. Page design/specs/2026-11-23-list-dispatch/boundary.md;
selftest selftest_list_dispatch.py; acceptance acceptance/step2_list_lane_accept.py. Why: on 2026-11-23 about 918 open list
items waited for the Conductor's hand, because no program launched them. The shape of red_dispatch.py.

    python3 src/RimMandrake/rimflow/list_dispatch.py tick [--apply] [--only ID...]   one pass; acts only with --apply
    python3 src/RimMandrake/rimflow/list_dispatch.py status              the last reading
    python3 src/RimMandrake/rimflow/list_dispatch.py clear ITEM --why "..."   the Conductor lifts a stop: one more run

Per open list item that carries an outcome check (step 1, list_effect.py), raised items first (`rimflow raise`), then
oldest item that another waits on, then oldest filing, one decision:
  close           the check holds (work already done): closed as the pipeline's act; nothing launches
  alarm_clear_wait  an alarm item whose check holds and whose close was refused for the died-N guard or for no clear
                  reading: it waits for ops_watch's cleared note since the newest ring, then closes --ring-class
                  true-reading; still not clear ALARM_CLEAR_TELL_S after the refusal: stopped, one Needs Conductor line
  blind | no_effect  the check is unmeasured | the item has no check
  adopt           no check, but its ## verify names an existing *_accept.py: attached as `cmd:python3 <path>` (seen
                  failing by the step-1 gate); nothing launches on that tick
  owed            a ticket of kind owed, or a job the user does himself, is its filer's own act (list_shape.filer_owns):
                  nothing is shaped, adopted, closed, bundled or launched on it, with or without a check
  no check       a due unshaped ticket starts Work. The worker filters it against current code, records the split
                 and does the work it can. A refused or heavy acceptance script may need a new check in that run.
  routed          a part routed to owner, conductor or review and not yet answered (with or without a check):
                  nothing launches; the party that answers shapes the item again (list_shape.py)
  judge           a part routed to a judge: the old-work filter first (judge_facts: an ask whose every named repo path
                  is gone is stale, and reads stopped, for the Conductor), then one fresh judge run (opus, judge_brief_text)
                  through every gate below, never in a work bundle. An ask on in-game captures takes a free game
                  (game_lock.py); none free reads judge_waits_game with the games' lines, and games that could not be
                  read read blind. A judge run that ended and left its route reads stopped, by the Work run rule
  live            a detached run is live on it
  waits_game      its check is a live check (needs bridge, game-up or deploy) that exited 2: no game ran what it reads.
                  A free game of Archmagi takes it (one per row of a tick): a Work run, never in a bundle, whose brief
                  claims, deploys and releases that game; none free reads waits_game with the games' lines (no
                  could-not-look: the alarm counts it not); games that could not be read read blind
  waits_on | blocked | waiting | reshape   it waits on an open item | is blocked | has a dated wait ahead | its dated
                  wait passed and the check fails on an old item that nobody named (a date never launches old work). A due
                  item with no check whose wait passed starts Work with intake. A lane item (named, or filed after shape_from) whose
                  wait passed gets one second look: a Work run, opus, inside max_runs_per_item. An old item that a
                  Shape split gave its check counts as named. The age line: a block
                  idle past block_idle_days whose `needs` window (game UP, a bridge free) opened block_window_min times
                  since is stale; it does not stop the lane, and an item with no check it makes due for intake. A block
                  with no end (block_end) is stale after block_idle_days whatever its needs, where its route is open
  lane cause      a SteveDesktop lane-cause ticket that the steward holds blocked (lane_ticket.py) carries no check. Its
                  cause ended in two incidents and none is live: one Work run (opus, kind lane_cause, never in a bundle)
                  past the block, whose brief names each incident's end, alarm and recovery; a Work run since the latest
                  ended incident spends the offer, a third ended incident offers one more. One ended incident or a live
                  one reads blocked; a record that cannot be read reads blind
  mod_work        its home is mod:<folder>, or every repo path it names is inside one mod's folder (mod_work.of): it
                  waits for that mod's Maturation Pipeline run; no check runs, nothing is adopted, closed or launched.
                  A home that cannot be read reads blind ("could not look")
  take            a passed dated wait whose reason names the Conductor (owed.names_conductor), with no WINDOW ACT: note
                  since the wait and no lane run since the date: one take run (opus, take_brief_text) under the
                  Evidence-for-Ask rule, with or without a check, past reshape and an open Conductor route; blocks, holds
                  and every gate still stop it; never in a bundle (design/specs/2026-11-29-conductor-waits-taken-by-run)
  chain take      chain_take on: an item at max_chain_depth that no chain take run has judged (its own, or an
                  ancestor's): one take run (opus, kind chain_take, chain_take_brief_text, Archmagi, never in a bundle)
                  past the chain stop; it drops or reshapes a loop and clears an item that is no loop. After it the item
                  reads chain_stop until a clear (design/specs/2026-11-23-list-dispatch, a-ticket-at-the-chain-stop-...)
  held | off      its mod is held by the owner | a `pipe off` (all, family:list_dispatch, family:detached, item, mod)
  stopped         a run ended on its own merits and the check fails with no named next act, or after max_runs_per_item
                  such runs, or a launch refused for its form: a Needs Conductor line, once
  system_wait     the last run died of a cause outside the work, or max_never_started launches in a row never started:
                  nothing is spent (failure_class), the next launch waits SYSTEM_WAIT_S; or its check cannot run
                  because it names a file that this runner clone holds absent at the last-verified pointer
                  (verified_pointer.held_absent): it waits for the tip check, never blind, never a repair run
  disabled | pipeline_paused | account_hold | chain_stop | machine_load | slots_full | pool_full   the gates
                  machine_load: the larger of the 1 and 5 minute load averages is at or over machine_load_per_core times
                  the cores: nothing launches on this machine, own slots included (a host with room still takes it); a
                  load or core count that cannot be read is said on the row (load_could_not_look) and the launch goes on.
                  A ticket on an advancing mod's path (advancing_path_why: BLOCKS, heading, parent or cause) goes first
                  and takes one of the own slots over that line, under the alarm line (alarm_load_per_core; path_room)
                  slots_full: the own slots are full and load plus recent and same-tick launches leaves no spare room
  launch          one detached helper (detached_helper.py launch --next-act-owner list_dispatch), sonnet when the check
                  runs a selftest or acceptance script, else opus. A host of cfg["hosts"] (SteveDesktop) with room takes
                  it first (host_first: its runs, its account's leave line, its disk's clones, its work switch, and the
                  ticket's needs offline); Archmagi's own slots and spare load take the rest
  in_bundle | bundled | bundle_live   work bundles (work_bundle.py, design/specs/2026-11-24-work-bundles): the launch rows
                  of one system (its home, else item:<ID>) are ONE bundle run; the first leads and takes the slot, the
                  others (and slots_full rows of that system) read bundled; a member of a live bundle reads in_bundle; a
                  ready row of a system whose bundle is live reads bundle_live; a member its bundle refused reads stopped;
                  a lead whose room is a host runs its whole bundle on that host (work_bundle.launch_remote)
  old tickets    the row `-onboard` records which homes admit testless tickets. Eligible members join their home's
                 Work Bundle, and may lead it when the home has no checked ticket. One run takes the ready members.
                 The row names held and unreadable members with their reasons.
The no-home step (reading.json `old`; old_step): an applied full tick writes the rule homes of the old tickets with no
test and no home (list_home.rule_home), then names for intake the oldest that no rule places, no_home_shape_per_day in
any 24 h, from no_home_shape_from.
A run's end is read from the item: closed (done), a wait (Waiting), a `LEFT OPEN:` note (its next act: one more run),
nothing (stopped). The tick files no item.
Runs on rm-list-dispatch.timer from the dispatch clone. Reading: <RM_DISPATCHER_STATE>/list_dispatch/reading.json
(RM_LIST_DISPATCH_DIR overrides).
"""
import argparse
import datetime as dt
import fcntl
import json
import os
import re
import shlex
import subprocess
import sys
import time
from zoneinfo import ZoneInfo
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import failure_class as FC  # noqa: E402
from enomem_read import read_json  # noqa: E402
from form_fault import FORM_HEAD  # noqa: E402
from game_names import show_machine as _shown  # noqa: E402
import new_machinery_review as NMR  # noqa: E402
from kind_bundles import ledger_stamp  # noqa: E402
import start_check as SC  # noqa: E402
ONE_RUN = "ONE LIVE RUN PER ITEM"     # detached_helper.ONE_RUN: the launch found a live run on the item (item_held)
POOL_NO = "POOL REFUSED: "      # scratch_clone.make: the clone pool had no room (its cap or its disk floor): a wait

ITEM = "RIMMANDRAKE_BUILD_LIST_LANE_ON_RED_DISPATCH_GOALS_FIRST"
UNIT = "rm-list-dispatch.service"
FAMILY = "list_dispatch"
_DEFAULT_CFG_PATH = os.path.join(HERE, "list_dispatch.json")
CFG_PATH = _DEFAULT_CFG_PATH
CLOSED = ("done", "dropped", "superseded")
# after a run or launches that did not count: the danger is a launch sent again every tick into the same refusal (the
# night of 2026-11-20, maturation_dispatch.REPAIR_LAUNCH_MOST)
# budget: danger=a launch is sent again every tick into the same refusal (the night of 2026-11-20); ends no work: a wait before
# budget: the next try
SYSTEM_WAIT_S = 3600
PAC = ZoneInfo("America/Los_Angeles")      # PST or PDT by the date: a fixed UTC-8 printed each time one hour early from the clock change
ACCEPT_RX = re.compile(r"python3\s+((?:design|src)/[^\s'\"`]+?_accept\.py)\b")
WRITTEN_NOT_LANDED = 4      # a rimflow write's --publish exit: the event stands, its landing failed (ledger_landing.py)
# Hang guard (the class of call_deadline_lint.py) for one `detached_helper.py launch` (a clone sync, a fetch).
LAUNCH_TIMEOUT_S = 10800  # budget: class=launch
# Hang guard for `rimflow effect` (it runs the check once, then publishes).
EFFECT_TIMEOUT_S = 6000  # budget: danger=a hung outcome check holds the list tick; longest=584s (rm-list-effect.service, user journal, 14 days to 2026-11-24)


def _override_cfg_path(path):
    target = CFG_PATH if path is None else path
    if os.path.abspath(os.fspath(target)) == os.path.abspath(_DEFAULT_CFG_PATH):
        return None
    return target


def _store_settings():
    import control_settings as S
    return S


def _load_json_file(path):
    with open(settings_path(path), encoding="utf-8") as f:
        return json.load(f)


def load_cfg(path=None):
    if path is not None and os.path.abspath(os.fspath(path)) != os.path.abspath(_DEFAULT_CFG_PATH):
        return _load_json_file(path)
    with open(settings_path(_DEFAULT_CFG_PATH), encoding="utf-8") as f:
        raw = json.load(f)
    s = _store_settings()
    out = s.overlay_step("ticket-lane-steering", raw)
    out = s.overlay_step("caps-and-limits", out, source="src/RimMandrake/rimflow/list_dispatch.json")
    out = s.overlay_step("lane-flags", out, source="src/RimMandrake/rimflow/list_dispatch.json")
    out["alarm_load_per_core"] = s.setting("ticket_lane.alarm_load_per_core")
    names = [name for name in s.DECLARATIONS if name.startswith("ticket_lane.kind_bundles.")]
    for name, value in s.read_snapshot(names).items():
        out["kind_bundles"][name.rsplit(".", 1)[1]]["value"] = value
    return out


def sdir(create=True):
    d = os.environ.get("RM_LIST_DISPATCH_DIR")
    if not d:
        import doorbell
        d = os.path.join(doorbell.state_dir(), "list_dispatch")
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def _read(p, default):
    try:
        return read_json(p)
    except (OSError, ValueError):
        return default


def saved_status(name="reading.json"):
    """Read a published lane status without creating its directory or hiding an I/O error."""
    path = os.path.join(sdir(create=False), name)
    row = read_json(path)
    if not isinstance(row, dict) or not row:
        raise ValueError("%s has no lane status object" % path)
    return row


def ticket_line(item):
    """-> this lane's newest row for list ticket `item` ("ticket lane at <time>: <decision>: <why>"), or None when the
    newest reading has no row for that id or cannot be read (control.why, `pipe why`, then reads the name as a mod, as
    before)."""
    try:
        rd = saved_status("reading.json")
        row = (rd.get("items") or {}).get(str(item))
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(row, dict):
        return None
    return "ticket lane at %s: %s: %s" % (rd.get("at_pac") or "an unknown time", row.get("decision"), row.get("why") or "")


def _write(p, obj):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def pac(t):
    return dt.datetime.fromtimestamp(t, PAC).strftime("%Y-%m-%d %I:%M %p %Z").replace(" 0", " ")


def _one(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


# ---- pure helpers ---------------------------------------------------------------------------------------------------

def order_ids(items):
    """-> item ids: raised items first in raise order (`rimflow raise`, model.raise_key), then an item another open item
    waits on, then the oldest filing, then the id."""
    return sorted(items, key=lambda i: ((items[i] or {}).get("raised") or (1, "", 0), not (items[i] or {}).get("blocks_others"),
                                        (items[i] or {}).get("filed") or 9e18, i))


def accept_script(text, exists=None):
    """-> the first existing `*_accept.py` that the item's ## verify or ## criteria runs with python3, or None."""
    exists = exists or (lambda p: os.path.isfile(os.path.join(REPO, p)))
    for sec in re.findall(r"^## (?:verify|criteria)[ \t]*\n(.*?)(?=^## |\Z)", text or "", re.M | re.S):
        for p in ACCEPT_RX.findall(sec):
            if exists(p):
                return p
    return None


def mod_of(iid, title, mods):
    """-> the first mod whose name is a word of the item's id or title, or None."""
    words = set(w.upper() for w in re.split(r"[^A-Za-z0-9]+", "%s %s" % (iid or "", title or "")) if w)
    for m in mods:
        if m and m.upper() in words:
            return m
    return None


def run_mod(it):
    """-> the mod a launched run is recorded on (RM_CONTROL_MOD), or None. Only mod_work's reading ties a run to a mod
    (home mod:<folder>, or every repo path inside that mod's folder)."""
    mw = (it or {}).get("mod_work")
    return mw.get("mod") if isinstance(mw, dict) and mw.get("mod") else None


def time_script(path, limit, runner=None):
    """-> probe_result: value(seconds one `python3 <path>` run took from the repo root), or could_not_look(cause) when it
    did not end inside `limit` or could not start: either way it cannot be a beat's check. The script runs in a scope of
    its own from a user service (own_cgroup.run), so its memory is not the tick's; a test's own runner is used as given."""
    import probe_result as PR
    if runner is None:
        import own_cgroup
        runner = own_cgroup.run
    t0 = time.time()
    try:
        runner(["python3", path], cwd=REPO, capture_output=True, text=True, timeout=limit, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return PR.could_not_look("it did not end inside %gs" % limit)
    except OSError as e:
        return PR.could_not_look("it could not start: %s" % e)
    return PR.value(round(time.time() - t0, 1))


def timed_accept(iid, path, events, st, limit, runner=None):
    """-> the script's seconds, or None with the cause kept in st (over the bound, or it could not start). Measured once
    per (path, item event count, bound) and kept in st."""
    s = st.setdefault("items", {}).setdefault(iid, {})
    got = s.get("accept_timed") or {}
    if got.get("fp") != [path, events, limit]:
        r = time_script(path, limit, runner)
        got = s["accept_timed"] = {"fp": [path, events, limit], "s": r.value if r.ok else None,
                                   "why": None if r.ok else r.cause}
    return got.get("s")


def spent(attempts):
    """The lane runs that count: launched, and not ended by a cause outside the work (failure_class)."""
    return [a for a in attempts or [] if not a.get("failed") and not a.get("void")]


def chain_grant(s, done):
    """-> the item's newest hand `cleared` record when no spent run launched after it, else None. A clear by a hand grants one
    lane run past the chain stop; the run spends it at launch (its attempt's `at` is the launch time). A launch that
    never started, or a run that did not count (void), spends nothing; auto-clears (`auto: True`) grant nothing."""
    c = [x for x in ((s or {}).get("cleared") or []) if isinstance(x, dict) and not x.get("auto")]
    last = c[-1] if c else None
    if not last:
        return None
    return None if any((a.get("at") or 0) >= (last.get("at") or 0) for a in done) else last


def chain_taken(s):
    """-> the item's spent chain take run (kind chain_take), its own or one that a clear moved under `cleared`, else None.
    One take run per item, ever: after it, the chain limit holds the item for a hand (or that run's own clear)
    (boundary a-ticket-at-the-chain-stop-gets-one-take-run)."""
    runs = spent([a for c in (s or {}).get("cleared") or [] if isinstance(c, dict) for a in c.get("attempts") or []]
                 + ((s or {}).get("attempts") or []))
    took = [a for a in runs if a.get("kind") == "chain_take"]
    return took[-1] if took else None


def chain_taken_above(iid, parent_of, st):
    """-> the nearest caused_by ancestor that had a spent chain take run, else None. A take run never feeds a chain: a
    child of a judged chain reads chain_stop at the limit, with no take run of its own."""
    items, seen, cur = (st or {}).get("items") or {}, {iid}, parent_of(iid)
    while cur and cur not in seen:
        seen.add(cur)
        if chain_taken(items.get(cur)):
            return cur
        cur = parent_of(cur)
    return None


def chain_depth(iid, parent_of, st, filed_by=None):
    """-> the lane runs (spent attempts) on the item's caused_by ancestors, the item itself excluded. filed_by(id) -> the
    role unit that filed the item (None: a hand): a link counts only when a lane run on the parent filed the child, so a
    child that a hand, the Conductor or another run filed ends the chain (the danger is the lane feeding itself;
    boundary a-chain-counts-only-links-that-a-lane-run-filed). filed_by None: every ancestor counts."""
    items, seen, n = (st or {}).get("items") or {}, {iid}, 0
    child, cur = iid, parent_of(iid)
    while cur and cur not in seen:
        seen.add(cur)
        par = items.get(cur) or {}
        # the runs that a clear moved under `cleared` still filed children (boundary a-clear-keeps-the-runs-in-the-chain)
        runs = spent([a for c in par.get("cleared") or [] for a in c.get("attempts") or []] + (par.get("attempts") or []))
        if filed_by is not None and filed_by(child) not in set(a.get("unit") for a in runs if a.get("unit")):
            break
        n += len(runs)
        child, cur = cur, parent_of(cur)
    return n


def _shipped():
    """The shipped settings, for a key a partial cfg leaves out. An unreadable file raises: no guessed cap."""
    return load_cfg()


def _setting(cfg, key):
    """-> cfg's value of `key`, or the shipped one when cfg leaves the key out: the shipped settings are read only then
    (`cfg.get(key, _shipped().get(key))` read them on every call, 3.4 ms each on Archmagi, 2026-12-13)."""
    return cfg[key] if key in cfg else _shipped().get(key)


def _role_model(role):
    """-> a Workshop role's model (builder: a judgement; fixer: a ticket whose check is a test), read from the control
    store at launch (./pipe model builder|fixer; role_models.py)."""
    import role_models as RM
    return RM.model(role)


FIXER_WHY = "the check runs a selftest or an acceptance script, which proves the fix"


def pick_model(cfg, effect):
    rx = _setting(cfg, "sonnet_if_check_regex")
    if rx and re.search(rx, effect or ""):
        return _role_model("fixer"), FIXER_WHY
    return _role_model("builder"), "the check is not a test of code"


# ---- the decision ---------------------------------------------------------------------------------------------------

def slot_free(cfg, live_total, new, load, *, recent=0):
    """-> (free, why not). The lane's own max_live slots always; past them, spare room on the machine: the load average
    plus load_per_run for each recent or same-tick launch stays under load_line. None means no reading and no spare."""
    most = int(cfg.get("max_live", 2))
    if live_total < most:
        return True, None
    line = cfg.get("load_line")
    why = "%d live Workshop Pipeline runs, the lane's own slots are %d" % (live_total, most)
    if not line:
        return False, why
    if load is None:
        return False, why + "; the load average could not be read, so no spare room is counted"
    if recent is None:
        return False, why + "; recent launch records could not be read, so no spare room is counted"
    est = load + float(cfg.get("load_per_run", 0)) * (new + recent)
    if est < float(line):
        return True, None
    return False, "%s; load average %.1f plus %d recent and %d same-tick launches reaches the machine's line of %g" % (
        why, load, recent, new, float(line))


def machine_load(cfg, load, cores):
    """-> (over, why, could_not_look). The machine's own line, before any slot: load (the larger of the 1 and 5 minute
    load averages) at or over machine_load_per_core * cores launches nothing here. A load or a core count that cannot be
    read is no verdict: it is said (could_not_look) and the launch goes on, never read as 0. Pure."""
    per = cfg.get("machine_load_per_core")
    if not per:
        return False, None, None
    if load is None:
        return False, None, "the load average could not be read, so the machine_load gate did not look"
    if not cores:
        return False, None, "the core count could not be read, so the machine_load gate did not look"
    line = float(per) * int(cores)
    if float(load) >= line:
        import machine_line
        return True, "%s is at or over the machine's line of %g (%g per core)" % (
            machine_line.per_cpu_text(float(load), int(cores)), line, float(per)), None
    return False, None, None


def advancing_path_why(iid, mw, parent_mw, parent_id, advancing, blocks):
    """-> why a Workshop ticket is on the path of an advancing mod (mod_pipeline.advancing), or None. On the path: the
    readiness list of an advancing mod marks it BLOCKS (work_bundle.readiness_blocks); its title heading names an
    advancing mod (mod_work "heading"); its nearest homed ancestor's home is an advancing mod's (mod_work "parent"); or
    its parent (caused_by) is the work of an advancing mod by mod_work's own reading (parent_mw). advancing None (the
    list could not be read) puts no ticket on a path: each waits the machine line, as before. Pure. Item
    RIMMANDRAKE_PASS_ADVANCING_MOD_BLOCKERS_OVER_LOAD_LINE_LIST_WORK_FILLED_IT (boundary
    design/specs/2026-11-23-list-dispatch/boundary.md, an-advancing-mod-path-ticket-starts-at-the-load-line)."""
    if advancing is None:
        return None
    adv = set(advancing)
    mw = mw if isinstance(mw, dict) else {}
    if (blocks or {}).get(iid) in adv:
        return "the readiness list of the advancing mod %s marks it BLOCKS" % blocks[iid]
    for m in mw.get("heading") or []:
        if m in adv:
            return "its title heading names the advancing mod %s" % m
    par = mw.get("parent") or {}
    for m in par.get("mods") or []:
        if m in adv:
            return "its parent %s has the home %s, an advancing mod's" % (par.get("id"), par.get("home"))
    pm = (parent_mw or {}).get("mod") if isinstance(parent_mw, dict) else None
    if pm in adv and not (parent_mw or {}).get("unreadable"):
        return "it was caused by %s, the work of the advancing mod %s" % (parent_id, pm)
    return None


def path_room(cfg, load, cores, live_total):
    """-> (ok, why) for a ticket on an advancing mod's path when the machine line holds every other launch here: it
    takes one of the lane's own max_live slots while the load is under the alarm line (alarm_load_per_core times the
    cores, at or over machine_load_per_core; the line of the ENOMEM of 2026-11-29). No alarm line, a load or a core
    count that cannot be read, or no free own slot: not ok, with why. Pure."""
    per, alarm = cfg.get("machine_load_per_core"), cfg.get("alarm_load_per_core")
    if not (isinstance(alarm, (int, float)) and not isinstance(alarm, bool) and per and float(alarm) >= float(per)):
        return False, "no alarm_load_per_core at or over machine_load_per_core, so the advancing mod path waits the line too"
    if load is None or not cores:
        return False, "the load or the core count could not be read"
    line = float(alarm) * int(cores)
    if float(load) >= line:
        return False, "load average %.1f is at or over the alarm line of %g, which holds the advancing mod path too" % (
            float(load), line)
    most = int(cfg.get("max_live", 2))
    if live_total >= most:
        return False, "the lane's own %d slots are taken, and an advancing mod path takes no room past them" % most
    return True, ("load average %.1f is over the machine's line but under the alarm line of %g: on the path of an "
                  "advancing mod, it takes one of the lane's own %d slots" % (float(load), line, most))


def switch_refuses(host, it):
    """-> why HOST takes no room for ticket IT, or None. A host on pipeline work only (rimflow/host_work_switch.py)
    takes no mod work: a ticket that mod_work reads as a mod's, one whose mod reading could not be made, or one that
    names a path inside a mod's folder (mod_work's "names")."""
    import host_work_switch as HWS
    sw = HWS.switched(host)
    if not sw:
        return None
    mw = it.get("mod_work") or {}
    if mw.get("unreadable"):
        return "%s: its mod could not be read (%s), and %s" % (_shown(host), mw["unreadable"], sw)
    if mw.get("mod") or it.get("mod"):
        return "%s takes no mod work (%s): %s" % (_shown(host), mw.get("mod") or it.get("mod"), sw)
    if str(it.get("home") or "").startswith("game:"):    # a game home's tickets build or fix mods, not the pipeline
        return "%s takes no game work (%s): %s" % (_shown(host), it["home"], sw)
    if mw.get("names"):     # a mod's files beside a design doc: may build that mod (measured 2026-11-27, crown shadows)
        return "%s takes no ticket that names a mod's files (%s): %s" % (_shown(host), ", ".join(mw["names"]), sw)
    return None


def host_room(cfg, hosts, new=0):
    """-> (host, why not). A host of cfg["hosts"] that has fewer live lane runs (its own, plus `new` placed there this
    tick) than its max_live, whose own account gate
    lets a new run start (`gate`, run_host.host_gate: the gate the host's launcher asks; a drain there refused 27 launches
    on 2026-11-26 while the account read 50% left), and whose disk holds another helper clone (pool_more,
    rm-pool-room.timer's count, when it is a number; else the host's own pool_admit decides at launch). A reading that is
    missing (None) is no room; a facts dict with no `gate` key at all was made by no reader of it (host_facts always
    sets it). Pure."""
    whys = []
    for name, hc in sorted((cfg.get("hosts") or {}).items()):
        f = (hosts or {}).get(name) or {}
        most = int(hc.get("max_live", 0))
        floor = hc.get("min_left_pct")  # old caller fixtures and explicit earlier configurations
        placed = new.get(name, 0) if isinstance(new, dict) else int(new or 0)
        if f.get("live") is None:
            whys.append("%s: its live lane runs could not be read" % _shown(name))
        elif f["live"] + placed >= most:
            whys.append("%s: %d live and %d placed this tick, its max_live is %d" % (_shown(name), f["live"], placed, most))
        elif f.get("left") is None:
            whys.append("%s: what is left on its account could not be read (%s)" % (_shown(name), f.get("left_why") or "no reading"))
        elif floor is not None and float(f["left"]) <= float(floor):
            whys.append("%s: its account has %g%% of the week left, the line is %g%%" % (_shown(name), f["left"], floor))
        elif "gate" in f and f["gate"] is not True:
            whys.append("%s: its own account gate %s (%s)" % (
                _shown(name), "refuses a new run" if f["gate"] is False else "could not be read", f.get("gate_why") or "no line"))
        elif isinstance(f.get("pool_more"), int) and placed >= f["pool_more"]:
            whys.append("%s: its disk holds %d more helper clone(s) and %d were placed this tick (%s)"
                        % (_shown(name), f["pool_more"], placed, f.get("pool_why") or "its clone room"))
        else:
            return name, None
    return None, "; ".join(whys) or "no host is configured"


# A ticket that needs a thing only Archmagi has stays on Archmagi: its `needs` (model.NEEDS) is anything but offline
# (deploy, game-up, bridge and harvest name Archmagi's games and dumps; owner, the owner at Archmagi).
HOST_NEEDS = ("offline",)


def host_first(cfg, hosts, placed, it):
    """-> (host, why not). A ready ticket goes to a host with room first (host_room), unless its `needs` is not offline
    or the host's work switch refuses it (switch_refuses). Pure but for the switch file. Item
    RIMMANDRAKE_SEND_PIPELINE_TICKETS_TO_STEVEDESKTOP_FIRST_IT_SAT_IDLE."""
    if not cfg.get("hosts"):
        return None, None
    needs = it.get("needs") or "offline"
    if needs not in HOST_NEEDS:
        return None, "the ticket needs %s, which only Archmagi has" % needs
    host, why = host_room(cfg, hosts, placed)
    no = host and switch_refuses(host, it)
    if no:
        return None, no
    return host, why


def host_refusals(cfg, it):
    """-> {host: None or why}: for each host of cfg["hosts"], why it never takes ticket IT (its `needs`, or the host's work
    switch), room aside; None: the host takes it once it has room (a-ready-row-says-which-host-would-take-it). Pure but
    for the switch file."""
    needs = it.get("needs") or "offline"
    return {name: ("the ticket needs %s, which only Archmagi has" % needs) if needs not in HOST_NEEDS
            else switch_refuses(name, it) for name in sorted(cfg.get("hosts") or {})}


# The host's own clone admission, read fresh (scratch_clone.pool_admit on a pool_reading with no git: about 0.4 s on
# SteveDesktop, 2026-12-02), and rm-pool-room.timer's hourly reading for the size of a new clone. Sent on stdin to a
# python3 in the host's seat clone; the ssh login shell carries the host's floor (RM_POOL_FLOOR_GB, testcentre_env.sh).
# A host with two disks (work_disk: SteveDesktop) is read twice: the disk a helper's clone goes to (refusal, margin_bytes)
# and the disk a mod run's clone goes to (refusal_mod, margin_bytes_mod); design/specs/2026-12-11-stevedesktop-two-disks/.
# A host whose seat clone has no pool_root_for yet is read once, as before.
ROOM_PROBE = """import json, os, sys
out = {}
try:
    import scratch_clone as S
    pick = getattr(S, "pool_root_for", None)
    for key, kind in (("", "helper"), ("_mod", "mod")):
        root = pick(kind) if pick else S.pool_root()
        try:
            r = S.pool_reading(risk=False, root=root)
        except TypeError:
            r = S.pool_reading(risk=False)
        out["refusal" + key] = S.pool_admit(root / "list-dispatch-probe.det", r)
        out["margin_bytes" + key] = r.get("margin_bytes")
        if not pick:
            break
except Exception as e:
    out["fresh_error"] = "%s: %s" % (type(e).__name__, e)
try:
    with open(os.path.expanduser("~/.local/state/rm-ssd/pool_room.json")) as f:
        out["timer"] = json.load(f)
except Exception as e:
    out["timer_error"] = "%s: %s" % (type(e).__name__, e)
print(json.dumps(out))
"""


def pool_room(host, runner=subprocess.run):
    """-> probe_result of {"more": the helper clones the host's disk still holds, "why": its words or None}, or
    could_not_look(cause) (no door, the ssh failed, or neither reading could be made). The host's own pool_admit, read
    fresh, decides: a refusal is more 0 with its words; an admission is 1 + the margin over the floor / a new clone's
    size (1 when the size cannot be read). With no fresh reading, rm-pool-room.timer's count (ROOM or SHORT) stands.
    Page: design/specs/2026-11-23-list-dispatch/boundary.md, a-host-reads-its-clone-room-fresh-at-the-tick."""
    import probe_result as PR
    import run_host
    import time_budget
    target = run_host.door(host)
    if not target:
        return PR.could_not_look("no ssh door to %s" % _shown(host))
    try:
        r = runner(run_host._ssh(target, "cd %s/src/RimMandrake/Utils && python3 -" % run_host.BENCH), input=ROOM_PROBE,
                   capture_output=True, text=True, timeout=time_budget.CALL_S)
        if r.returncode:
            return PR.could_not_look("reading the clone room on %s exited %s" % (_shown(host), r.returncode))
        rec = json.loads(r.stdout)
    except Exception as e:  # noqa: BLE001
        return PR.could_not_look("the clone room on %s: %s: %s" % (_shown(host), type(e).__name__, e))
    timer = rec.get("timer") if isinstance(rec.get("timer"), dict) else {}
    if "refusal" in rec:
        size = timer.get("new_clone_gb")

        def room(key):
            if rec.get("refusal" + key):
                return 0, "%s, read now: %s" % (_shown(host), rec["refusal" + key])
            margin = rec.get("margin_bytes" + key)
            ok = isinstance(size, (int, float)) and size > 0 and isinstance(margin, (int, float)) and margin >= 0
            return (1 + int(margin // (size * 1e9)) if ok else 1), None
        more, why = room("")
        out = {"more": more, "why": why}
        if "refusal_mod" in rec:        # a mod run's clone goes to another disk: its room is read apart
            out["more_mod"], out["why_mod"] = room("_mod")
        return PR.value(out)
    more = timer.get("more_clones")
    if timer.get("verdict") in ("ROOM", "SHORT") and isinstance(more, int):
        return PR.value({"more": more, "why": "rm-pool-room.timer's count (the fresh reading failed: %s)"
                                              % (rec.get("fresh_error") or "no reading")})
    return PR.could_not_look("the clone room on %s: %s; pool_room.json: %s" % (
        _shown(host), rec.get("fresh_error") or "no fresh reading", rec.get("timer_error") or timer.get("verdict")))


def host_load(host, runner=subprocess.run):
    """-> probe_result of {"load": max(load1, load5), "cores": int}, or could_not_look(cause). Reads the host's
    /proc/loadavg and core count over ssh via machine_line.REMOTE_CMD."""
    import machine_line
    import probe_result as PR
    import run_host
    import time_budget

    target = run_host.door(host)
    if not target:
        return PR.could_not_look("no ssh door to %s" % _shown(host))
    try:
        r = runner(run_host._ssh(target, machine_line.REMOTE_CMD), stdin=subprocess.DEVNULL,
                   capture_output=True, text=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as e:
        return PR.could_not_look("reading machine load on %s: %s: %s" % (_shown(host), type(e).__name__, e))
    if r.returncode:
        detail = ((r.stderr or "") + (r.stdout or "")).strip()
        return PR.could_not_look("reading machine load on %s exited %s%s" % (
            _shown(host), r.returncode, (": " + detail) if detail else ""))
    measured = machine_line.parse(r.stdout)
    if "could_not_look" in measured:
        return PR.could_not_look("machine load on %s: %s" % (_shown(host), measured["could_not_look"]))
    return PR.value({"load": max(measured["load1"], measured["load5"]), "cores": measured["cores"]})


def host_facts(cfg, live, runner=None):
    """{host: {"live", "left", "left_why", "pool_more", "pool_why", "load", "cores", "load_why", "gate", "gate_why"}}:
    live lane runs per host (from _runs), the week left on the host's live account, read from account_usage's latest
    readings by the name the host itself reports, the helper clones its disk still holds (pool_room), its OS load and
    core count (host_load), and the host's own account gate (run_host.host_gate)."""
    out = {}
    for name in (cfg.get("hosts") or {}):
        d = {"live": live.get(name, 0), "left": None, "left_why": None, "pool_more": None,
             "load": None, "cores": None, "load_why": None}
        try:
            import run_host
            # every Claude run on the host counts, not only the lane runs this machine recorded (2026-11-24: 9 there
            # against max_live 6); an unread count is no room
            there = run_host.live_units(name, **({"runner": runner} if runner else {}))
            d["live"] = None if there is None else max(there, d["live"])
            pr = pool_room(name, **({"runner": runner} if runner else {}))
            d["pool_more"], d["pool_why"] = (pr.value["more"], pr.value["why"]) if pr.ok else (None, pr.cause)
            if pr.ok and "more_mod" in pr.value:
                d["pool_more_mod"], d["pool_why_mod"] = pr.value["more_mod"], pr.value["why_mod"]
            import account_usage as AU
            acct = run_host.read_account(name, **({"runner": runner} if runner else {}))     # the account only: 1 ssh, not 7
            d["account"] = acct
            row = (AU.read_now().get("accounts") or {}).get(acct) if acct else None
            if not acct:
                d["left_why"] = "the host's live account could not be read"
            elif not row:
                d["left_why"] = "account_usage has no reading of %s" % acct
            else:
                d["left"] = AU.week_left_for(row)[0]
        except Exception as e:  # noqa: BLE001 - could not look: no room
            d["left_why"] = "%s: %s" % (type(e).__name__, e)
        try:
            hl = host_load(name, **({"runner": runner} if runner else {}))
            if hl.ok:
                d["load"], d["cores"], d["load_why"] = hl.value["load"], hl.value["cores"], None
            else:
                d["load_why"] = hl.cause
        except Exception as e:  # noqa: BLE001 - could not look: stays None
            d["load_why"] = "%s: %s" % (type(e).__name__, e)
        try:
            import run_host
            d["gate"], d["gate_why"] = run_host.host_gate(name, **({"runner": runner} if runner else {}))
        except Exception as e:  # noqa: BLE001 - could not look: no room
            d["gate"], d["gate_why"] = None, "%s: %s" % (type(e).__name__, e)
        out[name] = d
    return out


def lane_off(fx=None):
    """-> why a family-wide switch (`pipe off all` or `family:list_dispatch`, or `family:detached`) holds every ticket
    of the lane, or None. `_off` asks the same switches with the ticket's item and mod; a spec with neither meets the
    same family rows and the same allowances (the lane passes none of them), so a reading here is a reading for every
    ticket. A store that cannot be read is None: the tick gathers everything, as before."""
    fx = fx or {}
    if "lane_off" in fx:
        return fx["lane_off"]()
    if "facts" in fx:       # the facts are given: nothing is gathered, so there is nothing to skip
        return None
    try:
        import control as C
        for fam in (FAMILY, "detached"):
            why = C.blocked({"family": fam})
            if why:
                return why
    except Exception:  # noqa: BLE001 - could not look: the lane gathers all, and `_off` says it per ticket
        return None
    return None


def pool_of(facts):
    """-> the clone pool's refusal text (or None) of this tick's facts. A tick's gather leaves it as `pool_fn`, read at
    the first row that would take an Archmagi slot and kept for the tick: a tick with no such row never walks the pool."""
    if "pool" in facts:
        return facts["pool"]
    fn = facts.get("pool_fn")
    return fn() if fn else None


def once(fn):
    """-> fn, called at most once; later calls give the first answer."""
    cell = []

    def run():
        if not cell:
            cell.append(fn())
        return cell[0]
    return run


ROOM_NOT_READ = "launch room is not read"    # the words of a host row that the tick did not read because the lane is off


def host_facts_unread(cfg, live, why):
    """-> host_facts' shape with no host read: the live lane runs this machine recorded, and `why` on every field that a
    launch would read (a launch is not made while the lane is off)."""
    return {name: {"live": live.get(name, 0), "left": None, "left_why": why, "pool_more": None, "pool_why": why,
                   "load": None, "cores": None, "load_why": why, "gate": None, "gate_why": why, "account": None}
            for name in (cfg.get("hosts") or {})}


def load_now():
    """-> probe_result: the larger of the 1 and 5 minute load averages, or could_not_look(cause)."""
    import machine_line
    import probe_result as PR
    try:
        return PR.value(max(machine_line.loadavg()[:2]))
    except OSError as e:
        return PR.could_not_look("%s" % e)


_NEED_READS = {"holds": "holds, but `rimflow close` refused it (the stop is the close, not the check)",
               "unmeasured": "is unmeasured"}   # any other verdict, or none read: "still fails" (today's line)


def _need(iid, it, why, smallest):
    """-> the Needs Conductor parts. The outcome says what the check READ through monitor_read.live_verdict_phrase:
    holds, unmeasured, could_not_look, and failed are never told as 'still fails'."""
    import monitor_read as MR
    if it.get("effect"):
        reads = MR.live_verdict_phrase(it.get("verdict"), default_missing="still fails")
        outcome = "%s: its outcome check %s %s (%s)" % (iid, it.get("effect"), reads, _one(it.get("out"), 160))
    else:
        outcome = "%s: no program can close it; it has neither an outcome check nor a route" % iid
    return {"outcome": outcome, "why_not_recovered": why, "smallest_act": smallest}


def slot_items(facts):
    """-> the lane's items whose runs take this machine's own slots (sorted): the ones with a check, a route or intake due.
    --only narrows `items`; the slots are the whole lane's (lane_items)."""
    lane = (facts or {}).get("lane_items") or (facts or {}).get("items") or {}
    return sorted(i for i in lane if any((lane[i] or {}).get(key) for key in ("effect", "shape_due", "route")))


def own_live(facts):
    """-> the live lane runs on this machine's own slots: runs on slot_items, less the ones on a host."""
    runs = (facts or {}).get("runs") or {}
    return sum(len((runs.get(i) or {}).get("live") or []) - len((runs.get(i) or {}).get("host_live") or [])
               for i in slot_items(facts))


def own_live_now(items, since):
    """-> probe_result: own_live as this machine's run records say it now, for a caller whose tick reading of `since`
    is stale (work_router.machines_of; 2026-12-24). items: that reading's slot_items. A live local run counts when its
    item is one of them, or when it started since the reading and is no direct line (its item may be new to the lane):
    a count that missed one would start a run past the slots. A record written since the reading that cannot be read,
    a folder that cannot be listed, or a reading that names no slot items is could-not-look, never a count."""
    import detached_helper as DH
    import probe_result as PR
    if not isinstance(items, list):
        return PR.could_not_look("the tick's reading does not name the items that take this machine's slots")
    ids, blind, n, now = set(items), [], 0, time.time()

    def unread(name):
        why = _could_be_recent(os.path.join(DH.runs_dir(), name), now, now - since)
        if why:
            blind.append("the run record %s could not be read and %s" % (name, why))
    try:
        for rec in reapable_records(unreadable=unread):
            if rec.get("host") or rec.get("status") not in LIVE_ON_DISK:
                continue
            at = rec.get("at")
            old = type(at) in (int, float) and at <= since
            if (rec.get("item") in ids or not (old or rec.get("direct"))) and DH.live_status(rec) in LIVE_ON_DISK:
                n += 1
    except OSError as e:
        return PR.could_not_look("the run-record folder could not be listed (%s: %s)" % (type(e).__name__, e))
    return PR.could_not_look(blind[0]) if blind else PR.value(n)


def machine_reading(cfg, facts):
    """-> {machine: its room as this tick measured it}, for the page (maturation_nonmod.machines). Archmagi: its own
    live lane runs, the items that take its slots (own_live_now counts by them), max_live, load, load_line and machine
    line; each host of cfg["hosts"]: its facts (None where they could not be read) with its max_live, min_left_pct, load,
    cores and machine line. Pure."""
    import machine_line as ML
    cores = (facts or {}).get("cores")
    out = {"Archmagi": {"live": own_live(facts) if (facts or {}).get("items") is not None else None,
                        "max_live": int(cfg.get("max_live", 2)), "load": (facts or {}).get("load"),
                        "slot_items": slot_items(facts) if (facts or {}).get("items") is not None else None,
                        "load_line": cfg.get("load_line"), "cores": cores,
                        "machine_line": ML.line_of(cores, cfg)[0]}}
    for name, hc in sorted((cfg.get("hosts") or {}).items()):
        f = ((facts or {}).get("hosts") or {}).get(name) or {}
        cx = f.get("codex") if isinstance(f.get("codex"), dict) else {}
        hload = f.get("load") if f.get("load") is not None else cx.get("load")
        hcores = f.get("cores") if f.get("cores") is not None else cx.get("cores")
        hline = ML.line_of(hcores, cfg)[0]
        row = dict({"live": None, "left": None, "left_why": "the host's facts were not read", "pool_more": None,
                    "load": None, "cores": None, "machine_line": None}, **f)
        row.update(load=hload, cores=hcores, machine_line=hline,
                   max_live=int(hc.get("max_live", 0)), min_left_pct=float(hc.get("min_left_pct", 5)))
        out[name] = row
    return out


# ready: it waits for room, for its home's live bundle, the hold, or a route of the router's plan; its wait counts
# from its first such tick. router_waits is ready: the next plan reads the lane's reading and offers it again.
READY_ROWS = ("launch", "slots_full", "bundled", "bundle_hold", "bundle_live", "machine_load", "pool_full",
              "router_waits")


# ---- the router binds the lane (step 1 of the one decider) -----------------------------------------------------------
# design/specs/2026-12-07-one-decider/step1_lanes_launch_the_plan.md; promises: design/specs/2026-12-07-one-decider/
# boundary.md, tests selftest_router_binds.py. With the setting on, a ready ticket starts only on the route that
# `work_router.py plan` gave it; with it off, or a plan that cannot be read, the lane keeps its own rule.
ROUTER_BINDS = "router.binds"
ROUTER_PROVIDERS = ("Claude", "Gemini", "Codex")
# budget: danger=a hung plan read holds the lane's tick lock and every ticket start; ends no work: the lane uses its
# own rule for that pass. Measured 2026-12-07 5:00 PM PST: `work_router.py plan` took 8.1 s and 8.9 s; 120 s is over
# 10 times the longest.
ROUTER_PLAN_HANG_S = 120


def router_binds_on(fx=None):
    """-> (on, why): the control store's switch router.binds (`./pipe settings`; ships off). A switch that cannot be
    read is off, with its cause: every lane keeps its own rule."""
    fx = fx or {}
    try:
        if "router_binds" in fx:
            value = fx["router_binds"]()
        else:
            import control_settings as S
            value = S.setting(ROUTER_BINDS)
    except Exception as e:  # noqa: BLE001 - an unread switch keeps the lanes' own rules, by name
        return False, "COULD NOT LOOK at the switch %s (%s: %s): the lanes' own rules" % (
            ROUTER_BINDS, type(e).__name__, _one(e, 200))
    if value is True:
        return True, "on"
    return False, "the switch %s is off: the lanes' own rules" % ROUTER_BINDS


ROUTER_WORLD_ENV = "RM_ROUTER_WORLD_PICKLE"


def _world_for_child():
    """-> the path of a file that holds this tick's folded World, for the router child to load instead of reading and
    folding the whole ledger a second time (17.0 s of child, 4.4 s of it the ledger), or None: outside a tick scope there
    is no shared World, and the child reads for itself."""
    import tick_scope as TS
    if not TS.active():
        return None
    try:
        import model as LM
        import pickle
        import tempfile
        world = LM.replay_clone()
        fd, path = tempfile.mkstemp(prefix="router_world_", suffix=".pickle")
        with os.fdopen(fd, "wb") as f:
            pickle.dump(world, f, protocol=pickle.HIGHEST_PROTOCOL)
        return path
    except Exception:  # noqa: BLE001 - the child reads the ledger itself, as before
        return None


def _router_plan_run(bundles=None, admit=True):
    """The live plan: `work_router.py plan` in its own process, so that a crash or a hang of the router is one fault of
    this pass, never of the lane. When `bundles` is given, passes the grouped bundles on stdin so the router evaluates
    each bundle once. `--admit` writes the router's waiting-start state, so only an applied tick passes it (a dry tick
    writes nothing: a-dry-tick-writes-nothing)."""
    argv = [sys.executable, os.path.join(HERE, "work_router.py"), "plan"] + (["--admit"] if admit else [])
    kw = {"stdin": subprocess.DEVNULL}
    if bundles is not None:
        argv += ["--bundles", "-"]
        kw = {"input": json.dumps({"bundles": bundles})}
    world_file = _world_for_child()
    env = dict(os.environ, **({ROUTER_WORLD_ENV: world_file} if world_file else {}))
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=ROUTER_PLAN_HANG_S, cwd=REPO, env=env, **kw)
    finally:
        if world_file:
            try:
                os.remove(world_file)
            except OSError:
                pass
    if r.returncode:
        raise RuntimeError("work_router.py plan exited %d: %s" % (r.returncode, _one(r.stderr or r.stdout, 300)))
    return json.loads(r.stdout)


def _call_router_plan(fn, bundles):
    """Call fx['router_plan'] with `bundles` when it accepts an argument, else 0-arg (legacy fakes)."""
    import inspect
    if bundles is not None:
        sig = inspect.signature(fn)
        params = list(sig.parameters.values())
        takes_arg = any(p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD,
                                   inspect.Parameter.VAR_POSITIONAL) for p in params)
        if takes_arg:
            return fn(bundles)
    return fn()


def router_child_idle(fx=None):
    """-> True when `work_router.py plan` over an empty bundle list can only answer no rows and change nothing: the
    waiting-start rule (`router.waiting_starts`) is off and its state holds no frozen unit to thaw. A reading that
    cannot be made is False: the child runs. Measured 2026-12-11: the child took 17.0 s and 320 MB to answer 0 rows."""
    fx = fx or {}
    try:
        if "waiting_idle" in fx:
            return bool(fx["waiting_idle"]())
        import waiting_starts as WS
        return not WS.policy().get("enabled") and not WS.read().get("frozen")
    except Exception:  # noqa: BLE001 - could not look: the child runs, as before
        return False


def router_routes(fx=None, bundles=None, apply=True):
    """-> ({item: plan row}, None) from the router's plan, or (None, "COULD NOT LOOK: <cause>") when the plan cannot be
    read: an error, a timeout or a malformed plan. Each row names its item, its provider (one of ROUTER_PROVIDERS, or
    None for a wait) and the router's reason. No bundle to plan and nothing waiting to thaw: no child, no rows."""
    fx = fx or {}
    if bundles is not None and not bundles and "router_plan" not in fx and router_child_idle(fx):
        return {}, None
    try:
        data = (_call_router_plan(fx["router_plan"], bundles) if "router_plan" in fx
                else _router_plan_run(bundles, admit=apply))
        rows = data.get("rows") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise ValueError("the plan has no list of rows")
        routes = {}
        for r in rows:
            if (not isinstance(r, dict) or not isinstance(r.get("item"), str) or not r["item"]
                    or r.get("provider") not in ROUTER_PROVIDERS + (None,) or not isinstance(r.get("why"), str)):
                raise ValueError("a malformed plan row: %s" % _one(json.dumps(r, default=str), 200))
            routes[r["item"]] = r
        return routes, None
    except Exception as e:  # noqa: BLE001 - one router fault never stops every ticket start: the lane's own rule
        return None, "COULD NOT LOOK at the router's plan (%s: %s): the lanes' own rules for this pass" % (
            type(e).__name__, _one(e, 300))


def router_fault_note(text):
    """One note of a router fault, in the lane's journal (the reading names it on every tick)."""
    print("list_dispatch: %s" % text, file=sys.stderr)


def router_reading(st, fx, now, apply, only, bundles=None):
    """-> (routes or None, reading): this tick's plan when the setting is on and the plan reads; None keeps the lanes'
    own rules (the setting off, unread, a run-now, or a plan fault). A fault that changes is noted once (applied
    ticks only); its reading is on every tick."""
    on, why = router_binds_on(fx)
    reading = {"at": now, "binds": on, "why": why}
    if not on or only:
        if only and on:
            reading["why"] = "a run-now is the Conductor's act: the lane's own rule"
        return None, reading
    routes, fault = router_routes(fx, bundles=bundles, apply=apply)
    if fault:
        reading["fault"] = fault
        if apply and (st.get("router") or {}).get("fault") != fault:
            router_fault_note(fault)
        return None, reading
    reading["rows"] = len(routes)
    return routes, reading


def _codex_bundle_holds(st):
    """-> (held_ids, routed_bundle_members) from st['codex_lane']['items'].
    held_ids: every ticket currently held by a queued/sent/built/landing whole job, including all members of any
    routed multi-member bundle. routed_bundle_members: {member_id: (lead_id, provider, state)} for non-lead members."""
    codex_items = ((st or {}).get("codex_lane") or {}).get("items") or {}
    held_ids = set()
    routed_members = {}
    for iid, rec in codex_items.items():
        if not isinstance(rec, dict) or rec.get("state") not in ("queued", "sent", "built", "landing", "unknown"):
            continue
        held_ids.add(iid)
        req = rec.get("request") or {}
        prov = str(req.get("provider") or ("gemini" if str(rec.get("kind") or "").startswith("gemini") else "codex")).lower()
        for m in req.get("bundle_members") or rec.get("bundle_members") or ():
            held_ids.add(m)
            if m != iid:
                routed_members[m] = (iid, prov, rec.get("state"))
    return held_ids, routed_members


def climb_enabled(cfg):
    """-> True when the climb switch (`codex_lane.climb` in list_dispatch.json, default on) is enabled."""
    return ((cfg or {}).get("codex_lane") or {}).get("climb", True) is not False


def climb_state(codex_rec=None, attempts=None, item=None):
    """Read a ticket's climb route and `routes_tried` (RIMMANDRAKE_ENFORCE_CLIMB_ROUTE_IN_CLAUDE_LANE).
    Pure over its inputs. -> {has_record, pending, tried, tried_list, conflict}.
    - A ticket with neither `climb` nor `routes_tried` has `has_record=False` and is untouched.
    - When `codex_lane.climb_routed` climbed to a route, `routes_tried` carries that pending route as its single
      trailing element; until the Claude lane starts it (`started_at` or a matching non-failed attempt at/after
      `climb["at"]`), `pending` names that route and `tried` holds the prior tried routes.
    - Once started (or if `climb["to"]` was already tried earlier), `pending` is None and `tried` includes it."""
    import effort as EF

    codex_rec = codex_rec if isinstance(codex_rec, dict) else {}
    item = item if isinstance(item, dict) else {}
    raw_tried = []
    for src in (codex_rec.get("routes_tried"), item.get("routes_tried")):
        for entry in src or ():
            s = str(entry or "").strip()
            if s:
                p = EF.parse_route_key(s)
                raw_tried.append(p["key"] if p else s)
    c_rec = codex_rec.get("climb") if isinstance(codex_rec.get("climb"), dict) else None
    c_it = item.get("climb") if isinstance(item.get("climb"), dict) else None
    if c_rec and c_it:
        climb = c_it if (c_it.get("at") or 0) >= (c_rec.get("at") or 0) else c_rec
    else:
        climb = c_it or c_rec
    if not raw_tried and not climb:
        return {"has_record": False, "pending": None, "tried": frozenset(), "tried_list": [], "conflict": None}

    climb_to = str((climb or {}).get("to") or "").strip()
    parsed = EF.parse_route_key(climb_to) if climb_to else None
    climb_key = parsed["key"] if parsed else climb_to

    started = False
    if climb:
        if climb.get("started_at") or climb.get("started_unit"):
            started = True
        else:
            climb_at = climb.get("at") or 0
            for a in attempts or ():
                if a.get("failed") or a.get("void"):
                    continue
                ak = a.get("climb_route") or a.get("route") or EF.route_key("claude", a.get("model"), a.get("effort"))
                if ak == climb_key and (a.get("at") or 0) >= climb_at:
                    started = True
                    break

    prior_tried = list(raw_tried)
    if climb and not started and climb_key:
        if prior_tried and prior_tried[-1] == climb_key and prior_tried.count(climb_key) == 1:
            prior_tried = prior_tried[:-1]
    seen_order = []
    for k in prior_tried:
        if k not in seen_order:
            seen_order.append(k)
    for a in attempts or ():
        if a.get("failed") or a.get("void"):
            continue
        ak = a.get("climb_route") or a.get("route") or EF.route_key("claude", a.get("model"), a.get("effort"))
        if ak and ak not in seen_order:
            seen_order.append(ak)
    if started and climb_key and climb_key not in seen_order:
        seen_order.append(climb_key)

    pending = None
    conflict = None
    if climb and not started and climb_to:
        if parsed is None:
            conflict = "climb named unknown route %r (not in effort.py; valid models: %s); refusing to guess" % (
                climb_to, EF.valid_model_names())
        elif climb_key in seen_order:
            conflict = ("climb named %s, which is already in routes_tried (%s); never starting a tried route again"
                        % (climb_key, ", ".join(seen_order)))
        else:
            pending = dict(parsed, at=climb.get("at"), step=climb.get("step"), why=climb.get("why") or "")
    return {
        "has_record": True,
        "pending": pending,
        "tried": frozenset(seen_order),
        "tried_list": seen_order,
        "conflict": conflict,
    }


def _is_refusal(failed_text):
    return "REFUSED" in str(failed_text or "").upper()


def _repeat_refusal(att, current_fp=None):
    """-> the refusal text when the last two consecutive failed launches returned the same REFUSED refusal for the
    same input (failure repeat-refusal of tripped_us.md: never send the same refused input a third time), else None."""
    if not att or len(att) < 2:
        return None
    a1, a2 = att[-2], att[-1]
    if not a1.get("failed") or not a2.get("failed"):
        return None
    f1, f2 = _one(a1.get("failed"), 400), _one(a2.get("failed"), 400)
    if not (_is_refusal(f1) and f1 == f2):
        return None
    fp1, fp2 = a1.get("input_fp"), a2.get("input_fp")
    if fp1 is not None and fp2 is not None:
        if fp1 != fp2:
            return None
        if current_fp is not None and list(current_fp) != list(fp2):
            return None
        return f2
    k1 = (a1.get("model"), a1.get("effort"), a1.get("climb_route"))
    k2 = (a2.get("model"), a2.get("effort"), a2.get("climb_route"))
    if k1 != k2:
        return None
    if current_fp is not None and tuple(current_fp[:3]) != k2:
        return None
    return f2


def _member_offer(iid, it, cfg, now, *, system=None, host_no=None, codex_rec=None, attempts=None):
    """Build one member's offer dict for whole-bundle routing (work_router.merge_bundle_offer / plan)."""
    import codex_lane as CL
    import fresh_reader as FR
    import new_machinery_review as NMR
    import work_router as WR
    rx = CL.check_rx(cfg or {})
    test_proven, _ = CL.eligible(it, rx, now)
    model = it.get("model")
    if not model:
        if it.get("after_gemini") or NMR.is_review(it):
            model = _role_model("builder")
        elif it.get("effect"):
            model, _ = pick_model(cfg, it.get("effect"))
    out = dict(
        item=iid,
        system=system,
        needs=it.get("needs") or "offline",
        provider_order=it.get("provider"),
        provider_user=bool(it.get("provider_user")),
        model=model,
        effect=it.get("effect"),
        art=CL.graphics(it),
        audio=WR._is_audio_job(it),
        picture=CL.picture_product(it),
        has_check=bool(it.get("effect")),
        home=it.get("home"),
        test_proven=test_proven,
        codex_kind=CL.kind_of(it),
        read_only=bool(FR.is_reader(it) or NMR.is_review(it)),
        host_no=dict(host_no or {}),
    )
    if it.get("after_gemini"):
        out["after_gemini"] = True
    if NMR.is_review(it):
        out["is_review"] = True
    if it.get("effort"):
        out["effort"] = it["effort"]
    if it.get("mod_work"):
        out["mod_work"] = it["mod_work"]
    if it.get("reserved"):
        out["reserved"] = it["reserved"]
    if climb_enabled(cfg):
        cs = climb_state(codex_rec, attempts=attempts, item=it)
        if cs["has_record"]:
            if cs["tried_list"]:
                out["routes_tried"] = list(cs["tried_list"])
            if cs["pending"]:
                out["climb"] = {
                    "at": cs["pending"].get("at"),
                    "step": cs["pending"].get("step"),
                    "to": cs["pending"]["key"],
                    "why": cs["pending"].get("why") or "",
                }
            elif cs["conflict"]:
                out["climb"] = dict((codex_rec or {}).get("climb") or it.get("climb") or {})
                out["routes_tried"] = list(cs["tried_list"])
    return out


# ---- the one gate: is a ticket ready (ready_bundles) and what does a row say (_decide) -------------------------------
# ready_bundles offers the ready tickets to the router and _decide gives each ticket its row; both asked the same
# questions in two copies. Each question below is asked once, by both (item RIMMANDRAKE_LAUNCH_THE_LIST_DISPATCH_PY_WASTE_
# FIXES_WHEN, fix 10; boundary design/specs/2026-11-23-list-dispatch/boundary.md, a-ticket-is-ready-by-one-gate).

def void_by_system(att, run, now, *, copy=False):
    """-> the attempts, with each one whose run the run records say ended by a cause outside the work marked void at
    `now` (that mark is what makes it not count). copy False marks the stored attempt (the tick's own step), True
    marks a copy (a reading that must not write the state)."""
    system = run.get("system") or {}
    out = []
    for a in att or []:
        if not a.get("failed") and not a.get("void") and a.get("unit") in system:
            a = dict(a) if copy else a
            a.update(void=system[a["unit"]], void_at=now)
        out.append(a)
    return out


def conductor_take(it, done, claimed, now, s=None):
    """-> (take, date): a passed wait whose reason names the Conductor gets one take run, unless a WINDOW ACT: note keeps
    it for the window or a lane run launched since the date was that take (boundary
    2026-11-29-conductor-waits-taken-by-run, a-passed-wait-that-names-the-conductor-gets-one-take-run). A run that an
    alarm clear moved under `cleared` (s) counts too: a done alarm item keeps its old passed wait, and each ring that
    reopens it launched one more take run of that wait (OPS_SEAT_CLONE_DIRT_RESTORE_VTLF: 12-02, 12-10, 12-12)."""
    cwu = SC.passed_wait(it, now)       # the date of a passed wait: the shared check owns the reading
    moved = spent([a for c in (s or {}).get("cleared") or [] if isinstance(c, dict) for a in c.get("attempts") or []])
    take = (bool(it.get("conductor_wait")) and not it.get("window_act") and cwu is not None
            and not claimed and (it.get("route") or {}).get("who") != "judge"
            and not any((a.get("at") or 0) >= cwu for a in list(done) + moved))
    return take, cwu


def lane_offer(it, done, claimed):
    """-> (word, why) of the steward's lane-cause offer on a ticket the steward holds blocked (lane_ticket.py), or
    (None, None) when it has none or a lease holds it: "offer" (two incidents ended: one Work run between incidents,
    past the steward's block), "could_not_look", or "blocked"."""
    lc = it.get("lane_cause")
    if lc is None or claimed:
        return None, None
    return _lane_ticket().offer(lc, [a.get("at") or 0 for a in done])


def busy_word(run, claimed):
    """-> "in_bundle", "live" or "claimed" when a run or a lease already works the ticket, else None."""
    if run.get("bundle"):
        return "in_bundle"
    if run.get("live"):
        return "live"
    if claimed:
        return "claimed"
    return None


def intake_word(it, s, run, claimed, *, solo, kind_intake):
    """-> the word that reads a ticket with no outcome check (and no take, offer or close handoff): "in_bundle", "live",
    "claimed", "routed", "adopt_refused", "adopt_too_heavy", "adopt", "no_effect" (each holds it), or "judge" or
    "shape" (each goes on through the gates)."""
    busy = busy_word(run, claimed)
    if busy:
        return busy
    acc = it.get("accept")
    ref = s.get("adopt_refused") or {}
    refused = bool(acc) and ref.get("fp") == [acc, it.get("events")]
    heavy = bool(acc) and "accept_s" in it and it["accept_s"] is None
    route = it.get("route")
    if route and route.get("who") == "judge":
        return "judge"        # the lane starts the judge (part 2)
    if route:
        return "routed"       # routed first: no script is adopted (or said refused) past an open route
    if (refused or heavy) and it.get("shape_due"):
        return "shape"        # its script cannot be its check, so a due item gets one from Shape
    if refused:
        return "adopt_refused"
    if heavy:
        return "adopt_too_heavy"
    if acc:
        return "adopt"
    if it.get("shape_due") or kind_intake or solo:
        return "shape"
    return "no_effect"


def route_word(it, take, close_handoff):
    """-> "judge" when an open route asks a judge, "routed" when another open routed part holds the ticket (its answer
    re-shapes it, list_shape.py), else None."""
    r = it.get("route")
    if not r or close_handoff:
        return None
    if r.get("who") == "judge":
        return "judge"
    return None if take else "routed"


def check_gate(cfg, it, s, run):
    """-> (word, n), always, for a ticket whose check cannot say fails: "in_bundle" or "live" (a run works it), "pointer"
    (the runner clone lacks the file the check names), "blind" (the first ticks that the check cannot look), "repair"
    (n ticks in a row: a Work run repairs the check) or "live_game" (no game runs what the live check reads). Each holds
    the ticket back from a bundle."""
    busy = busy_word(run, None)
    if busy:
        return busy, None
    if it.get("pointer_held"):
        return "pointer", None
    if waits_for_game(it):
        return "live_game", None
    # one item's check that cannot look: blind for its first ticks (a file or an event that lands minutes later clears
    # it), then a Work run that repairs the check (RELAPSE_MATURATION_FIX_DIED_TWICE)
    rp = _setting(cfg, "blind_repair_passes")
    n = int(s.get("blind_n") or 0) + 1      # this tick is the n-th in a row
    if not (isinstance(rp, int) and not isinstance(rp, bool) and rp > 0) or n < rp:
        return "blind", n
    return "repair", n


def _gate_refusal(decision, why, **kw):
    return dict(decision=decision, why=why, **kw)


def park_gate(cfg, iid, it, s, att, run, done, now, *, bound, shape, judge, offer, take, solo, close_fix):
    """-> (refusal, look, work, tail): the gates between a ticket's check and its launch, in the order that the lane applies
    them. refusal: None, or {"decision", "why"} with "stop" ({"smallest", "reason", "unit"}: the row needs the
    Conductor) or "never" (a launch that never started waits; the row tells it once). look: a passed wait gets its second
    look. work: the Work runs that count against max_runs_per_item. tail: the launches in a row that never started. `bound`: the router's plan binds the lane
    (an order to another provider parks only for a Claude starter that the plan did not route). Pure."""
    max_runs = int(cfg.get("max_runs_per_item", 2))
    max_never = int(cfg.get("max_never_started", 2))
    # the park: start_check, the one answer of every launcher (design/specs/2026-11-30-one-start-check). Two passes stay
    # the tick's own: an aged block with no end goes to Shape (block_stale), and the steward's lane-cause offer (offer)
    # works a ticket past the steward's block; a dated wait ahead still parks either
    pk = SC.check_facts(it, now)
    if pk is not None and pk.kind == "blocked" and (it.get("block_stale") or offer):
        pk = SC.check_facts(dict(it, blocked=False), now)
    if pk is not None and pk.kind == "ordered":     # an order to another provider: no Claude run, ever
        if not bound:
            return _gate_refusal("ordered", pk.why), False, [], 0
        # router.binds: re-check non-provider parks for its ordered provider; if ready, it groups into its bundle and
        # asks the router once for that bundle
        pk = SC.check_facts(it, now, starter=it.get("provider"))
        if pk is not None and pk.kind == "blocked" and (it.get("block_stale") or offer):
            pk = SC.check_facts(dict(it, blocked=False), now, starter=it.get("provider"))
    if pk is not None and pk.kind == "waits_on":
        return _gate_refusal("waits_on", "it waits on the open item(s) %s" % ", ".join(pk.on)), False, [], 0
    if pk is not None and pk.kind == "blocked":
        return _gate_refusal("blocked", "the item is blocked: %s" % (pk.reason or "no reason given")), False, [], 0
    if pk is not None and pk.kind == "waiting":
        return _gate_refusal("waiting", ("it waits until %s: %s" % (pac(pk.until), pk.reason or "no reason given"))
                             if pk.until else pk.why), False, [], 0
    wu = SC.passed_wait(it, now)        # pk above parks a wait still ahead or unreadable: this one has passed
    # a wait that passed on a lane item: one second look, unless a lane run launched since the date was that look
    since = bool(wu) and any((a.get("at") or 0) >= wu for a in done)
    look = bool(wu) and not shape and bool(it.get("second_look")) and not since
    if wu and not look and not take and not since and not shape:
        # a due item with no check goes on to Shape: that is the second look (a wait ahead parked above)
        return _gate_refusal(
            "reshape", "its wait to %s passed and the check still fails; it is an old item that nobody named, and a "
                       "date never launches old work: name it (`rimflow shape %s --enter`) for a second look"
                       % (pac(wu), iid)), look, [], 0
    if it.get("held"):
        return _gate_refusal("held", it["held"]), look, [], 0
    if att and att[-1].get("void") and now < (att[-1].get("void_at") or 0) + SYSTEM_WAIT_S:
        return _gate_refusal("system_wait", "run %s did not count: %s; the next launch from %s" % (
            att[-1].get("unit"), _one(att[-1]["void"], 200), pac(att[-1]["void_at"] + SYSTEM_WAIT_S))), look, [], 0
    # A split written by a party that is no run of this item (an answered route, a hand shape) starts the count again
    # (boundary a-reshape-by-another-party-starts-the-run-count-again); the item's own run never does.
    sat = it.get("shape_at")
    own = set(a.get("unit") for a in att) | set(run.get("live") or []) | set(run.get("ended") or [])
    fresh = [a for a in done if a.get("at", 0) > sat] if sat and it.get("shape_unit") not in own else done
    # Historical large Shape attempts ended before Work and did not spend a Work attempt.
    # a chain take run judged the chain; it is no Work run (boundary a-ticket-at-the-chain-stop-gets-one-take-run)
    work = [a for a in fresh if not (a.get("kind") == "shape" and it.get("shape_size") == "large")
            and a.get("kind") != "chain_take"]
    if judge:   # a judge counts only judge runs: the Work run that routed the part to a judge did its act by routing
        work = [a for a in fresh if a.get("kind") == "judge"]
    if done and done[-1].get("unit") not in (run.get("ended") or []):
        return _gate_refusal("unseen", "run %s is neither live nor seen ended in the run records; no second launch"
                             % done[-1].get("unit")), look, work, 0
    refused = run.get("bundle_refused")
    if refused and work and not solo and not close_fix:     # the old path while the work bundle shadows its refusals
        import monitor_read as MR
        latest_work_at = max((a.get("at") or 0 for a in work), default=0)
        after_at = max(latest_work_at, sat or 0)
        refused = MR.newest_refusal([dict(refused, outcome="refused")], after=after_at or None)
    if refused and work and not solo and not close_fix:     # the old path while the work bundle shadows its refusals
        if refused.get("classified"):
            return _gate_refusal("stopped", "work bundle %s recorded its refusal: %s" % (
                refused["id"], _one(refused["why"], 300))), look, work, 0
        return _gate_refusal(
            "stopped", "work bundle %s refused it: %s" % (refused.get("id"), _one(refused.get("why"), 300)),
            stop=dict(smallest="read the refusal on %s, then act on its reason: drop it, re-home it, or "
                               "`list_dispatch.py clear %s --why ...` for one more run" % (iid, iid),
                      reason=None, unit=None)), look, work, 0
    if work and not offer and not close_fix and not take and not solo:
        # An offer's new incident is its own reason to run; close_fix is set ONLY when the closing run has already
        # ended and counts only close-fix runs
        last = work[-1]
        if len(work) >= max_runs:
            return _gate_refusal(
                "stopped", "%d Work runs (%s) ended and the check still fails; %d is the most" % (
                    len(work), ", ".join(str(a.get("unit")) for a in work), max_runs),
                stop=dict(smallest="read the runs' notes on %s, then do the rest by hand, put a wait on it, drop it, or "
                                   "`list_dispatch.py clear %s --why ...` for one more run" % (iid, iid),
                          reason="fix-unknown", unit=last.get("unit"))), look, work, 0
        if last is done[-1] and not last.get("next") and not look and not run.get("bundle_resume"):
            return _gate_refusal(
                "stopped", "run %s ended with no LEFT OPEN: note (no next act of its own) and no wait, and the check "
                           "still fails or is missing" % last.get("unit"),
                stop=dict(smallest="read run %s's note on %s, then do the rest by hand, put a wait on it, drop it, or "
                                   "`list_dispatch.py clear %s --why ...` for one more run" % (last.get("unit"), iid, iid),
                          reason="fix-unknown", unit=last.get("unit"))), look, work, 0
    tail = 0
    for a in reversed(att):
        if not a.get("failed"):
            break
        tail += 1
    never = FC.of_launch(att[-1].get("failed")) if tail else None
    form = bool(tail) and FORM_HEAD in str(att[-1].get("failed"))
    rep_early = _repeat_refusal(att) if tail >= max_never else None
    if rep_early and att[-1].get("input_fp") is not None and att[-1]["input_fp"][3] != it.get("events"):
        rep_early = None
    if tail >= max_never and not form and not rep_early and not never.counts:     # it ran no work: it waits and says so, once
        due = (att[-1].get("at") or 0) + SYSTEM_WAIT_S
        if now < due:
            return _gate_refusal(
                "system_wait", "%d launches in a row never started (%s: %s); the next from %s" % (
                    tail, never.word, _one(never.why, 200), pac(due)),
                never=dict(unit=att[-1].get("unit"))), look, work, 0
    elif tail >= max_never and (form or never.counts):
        return _gate_refusal(
            "stopped", "%d launches in a row never started; the last: %s" % (tail, _one(att[-1].get("failed"), 200)),
            stop=dict(smallest="clear the cause the launch names, then `list_dispatch.py clear %s --why ...`" % iid,
                      reason="launch-failed", unit=att[-1].get("unit"))), look, work, 0
    return None, look, work, tail


def chain_gate(cfg, it, s, done, claimed):
    """-> (word, grant, took): a ticket at the chain limit: "under" (below it), "grant" (a hand's clear grants one run
    past it), "take" (one chain take run judges the chain) or "stop" (it waits for a hand)."""
    if int(it.get("depth") or 0) < int(cfg.get("max_chain_depth", 2)):
        return "under", None, None
    grant = chain_grant(s, done)
    took = chain_taken(s)
    if grant:
        return "grant", grant, took
    if cfg.get("chain_take") and not took and not it.get("chain_taken_above") and not claimed:
        return "take", None, took      # boundary a-ticket-at-the-chain-stop-gets-one-take-run
    return "stop", None, took


def ready_bundles(cfg, st, facts, now, *, takes=None, codex_held=None):
    """Group the tick's ready routable tickets into work bundles FIRST, before asking the router.
    -> (bundles, held_map, member_to_bundle, bundle_keys).
    - Members held by lane_hold (Stage 3 builds, filer-owned acts, open Work Desktop takes) are left out and recorded
      in held_map with their reason.
    - Members held by codex_held (order_rulings: already held by another provider) are left out.
    - Within one system, two members with different provider orders split into separate bundles; a single provider
      order among unordered members stays one bundle and takes that order.
    - Each bundle carries the strictest need of its members (via work_router.merge_bundle_offer)."""
    import codex_lane as CL
    import work_router as WR

    items = (facts or {}).get("items")
    if items is None:
        return [], {}, {}, {}
    urgent = {i: d.get("urgent") for i, d in items.items() if (d or {}).get("urgent")}
    if urgent:
        items = dict([(i, items[i]) for i in items if i in urgent] + [(i, items[i]) for i in items if i not in urgent])
    facts_u = own_path_systems(dict(facts, items=items))
    items = facts_u["items"]
    systems = facts_u.get("systems")
    bundles_live = facts_u.get("bundles_live") or {}
    join = facts_u.get("join") or {}
    runs_blind = "runs" in facts_u and facts_u["runs"] is None
    runs = facts_u.get("runs") or {}
    paused = facts_u.get("paused")
    sti = (st or {}).get("items") or {}
    codex_held = set(codex_held or ())

    held_map = {}
    ready_order = []     # [(iid, system_or_None, offer_dict, is_kind_bundle)]
    if not cfg.get("enabled") or paused or runs_blind:
        return [], held_map, {}, {}

    for iid, it in items.items():
        it = it or {}
        if iid in codex_held:
            continue
        if it.get("state") in CLOSED:
            continue
        s = sti.get(iid) or {}
        run = runs.get(iid) or {}
        att = void_by_system(s.get("attempts") or [], run, now, copy=True)   # the row's own reading of a run that did not count
        done = spent(att)
        handoff = (facts_u.get("bundle_handoffs") or {}).get(iid)
        recovery = bundle_recovery(handoff, att, run, it)
        solo = recovery is not None
        close_handoff = (facts_u.get("close_handoffs") or {}).get(iid)
        if handoff and handoff["route_row"] in BUNDLE_PARK_ROUTES and not solo:
            continue
        mw = it.get("mod_work")
        if isinstance(mw, dict) and (mw.get("unreadable") or mw.get("mod")):
            continue
        if it.get("off_unreadable") or it.get("off") or tweak_offline_refusal(it):
            continue
        lh = lane_hold(iid, it, takes)
        if lh:
            held_map[iid] = lh
            continue
        dline = it.get("direct") == "open"
        if dline and (done or run.get("live") or run.get("bundle")):
            continue
        claimed = it.get("claimed") if not att else None
        kind = it.get("kind_bundle")
        kind_intake = bool(kind and not it.get("effect"))
        shape = judge = offer = False
        take, _cwu = conductor_take(it, done, claimed, now, s)
        take = take or dline
        lword, _lwhy = lane_offer(it, done, claimed)
        if lword == "offer":
            offer = True
        elif lword is not None:
            continue
        if not it.get("effect") and not offer and not take and not close_handoff:
            iw = intake_word(it, s, run, claimed, solo=solo, kind_intake=kind_intake)
            if iw == "judge":
                judge = True
            elif iw == "shape":
                shape = True
            else:
                continue
        rw = route_word(it, take, close_handoff)
        if rw == "judge":
            judge = True
        elif rw == "routed":
            continue
        verdict = it.get("verdict")
        if not shape and not judge and (verdict == "holds" or (close_handoff and not it.get("effect"))):
            continue
        if not shape and not judge and not offer and not take and verdict != "fails":
            continue    # check_gate gives every such ticket a word that holds it back from a bundle
        if busy_word(run, claimed):
            continue
        refusal, look, _work, _tail = park_gate(cfg, iid, it, s, att, run, done, now, bound=True, shape=shape, judge=judge,
                                         offer=offer, take=take, solo=solo, close_fix=None)
        if refusal:
            continue
        if judge and (it.get("judge") or {}).get("live"):
            continue
        if chain_gate(cfg, it, s, done, claimed)[0] not in ("under", "grant"):
            continue
        if judge or take or solo or offer or dline:
            continue
        only_home = (cfg.get("archmagi_only_homes") or {}).get(it.get("home"))
        gated = dict(it, needs="archmagi (%s)" % only_home) if only_home else it
        hno = host_refusals(cfg, gated) if cfg.get("hosts") else {}
        sys_name = systems.get(iid) if (isinstance(systems, dict) and not kind) else None
        if sys_name and sys_name in bundles_live:
            continue
        codex_rec = ((st or {}).get("codex_lane") or {}).get("items", {}).get(iid)
        m_offer = _member_offer(iid, it, cfg, now, system=sys_name, host_no=hno,
                                codex_rec=codex_rec, attempts=att)
        is_climb_solo = bool(m_offer.get("climb") or m_offer.get("routes_tried"))
        ready_order.append((iid, sys_name, m_offer, bool(kind) or is_climb_solo))

    entries = []
    by_sys = {}
    for iid, sys_name, m_offer, is_kind in ready_order:
        if is_kind or not sys_name or str(sys_name).startswith("item:"):
            entries.append(("single", (iid, sys_name, m_offer)))
        else:
            if sys_name not in by_sys:
                by_sys[sys_name] = []
                entries.append(("system", sys_name))
            by_sys[sys_name].append((iid, m_offer))

    bundles = []
    member_to_bundle = {}
    bundle_keys = {}
    for ekind, val in entries:
        if ekind == "single":
            iid, sys_name, m_offer = val
            b = dict(
                item=iid,
                system=sys_name,
                members=[iid],
                provider_order=m_offer.get("provider_order"),
                needs=m_offer.get("needs") or "offline",
                member_offers=[m_offer],
            )
            bundles.append(b)
            member_to_bundle[iid] = b
            if sys_name:
                bundle_keys[iid] = sys_name
            continue
        sys_name = val
        group = by_sys[sys_name]
        member_ids = {i for i, _ in group}
        joiners = [
            j for j in sorted(join)
            if join[j] == sys_name and not str(sys_name).startswith(("item:", "mod:"))
            and j not in member_ids and j not in codex_held and (takes is None or j not in takes)
        ]
        orders = {WR._effective_order(m) for _, m in group if WR._effective_order(m) is not None}
        if len(orders) <= 1 and "__unreadable__" not in orders:
            subgroups = [(None, [m for _, m in group], joiners)]
        else:
            buckets, keys = {}, []
            for _, m in group:
                k = WR._effective_order(m)
                if k not in buckets:
                    buckets[k] = []
                    keys.append(k)
                buckets[k].append(m)
            subgroups = [(k, buckets[k], joiners if k is None else []) for k in keys]
        split = len(subgroups) > 1
        for k, m_offers, sub_join in subgroups:
            all_offers = list(m_offers)
            for j in sub_join:
                all_offers.append({"item": j, "system": sys_name, "needs": "offline", "has_check": False,
                                   "home": sys_name if ":" in str(sys_name) else None})
            merged = WR.merge_bundle_offer(sys_name, all_offers)
            b = dict(
                item=merged["item"],
                system=sys_name,
                members=list(merged["members"]),
                provider_order=merged.get("provider_order"),
                needs=merged.get("needs") or "offline",
                member_offers=all_offers,
            )
            bundles.append(b)
            bkey = (sys_name, k) if split else sys_name
            for m_id in b["members"]:
                member_to_bundle[m_id] = b
                bundle_keys[m_id] = bkey
    return bundles, held_map, member_to_bundle, bundle_keys


def _routed_bundle_brief(bundle, items, route):
    """Whole-job brief for a multi-member bundle routed to Gemini or Codex."""
    members = bundle["members"]
    sys_name = bundle.get("system") or "work bundle"
    lines = ["Work bundle for %s (%d members), routed to %s on %s." % (
        sys_name, len(members), route.get("provider"), _shown(route.get("machine") or "Archmagi"))]
    lines.append("Work every member in this bundle and close each one whose outcome check holds:")
    for m in members:
        it = (items or {}).get(m) or {}
        title = _one(it.get("title"), 160) if it.get("title") else m
        eff = it.get("effect") or "no outcome check"
        lines.append("- `%s` %s (check: %s)" % (m, title, eff))
    return "\n".join(lines) + "\n"


def _validate_plan_model(provider, model, effort):
    """Validate `(provider, model, effort)` on a plan row against `effort.py` (or usable `agy` claude-* models).
    -> (resolved_model, resolved_effort, error_or_None). Never guesses an unknown model."""
    import effort as EF
    import gemini_lane as GL

    prov = str(provider or "").strip().lower()
    if prov == "gemini" and model and GL.is_claude_model(model) and GL.usable_model(model):
        emb = next((lv for lv in ("xhigh", "high", "medium", "low") if str(model).endswith("-" + lv)), None)
        eff = effort or emb or "high"
        if eff not in EF.LEVELS:
            return None, None, "unknown effort %r (valid efforts: %s)" % (eff, ", ".join(EF.LEVELS))
        if emb and effort and emb != effort:
            return None, None, "conflicting gemini model %r and effort %r" % (model, effort)
        return model, eff, None
    return EF.resolve_model(prov, model, effort)


def router_check(routes, iid):
    """-> (decision, why) of a ready ticket under the router's plan: None for a Claude route (the lane's present
    launch goes on), "router_send" for a Gemini or Codex route, "router_waits" for a wait, no row yet, or unknown model."""
    r = routes.get(iid)
    if r is None:
        return "router_waits", ("the router's plan has no row for it yet (the plan reads the lane's last tick); "
                                "it waits for the next plan")
    if r["provider"] is None:
        return "router_waits", "the router's plan: no route now: %s" % r["why"]
    if r.get("model") is not None or r.get("effort") is not None:
        _m, _e, err = _validate_plan_model(r["provider"], r.get("model"), r.get("effort"))
        if err:
            print("list_dispatch: %s: %s" % (iid, err), file=sys.stderr)
            return "router_waits", "the router's plan named an unknown model or effort: %s" % err
    if r["provider"] == "Claude":
        return None, "the router's plan: Claude: %s" % r["why"]
    return "router_send", "the router's plan: %s on %s: %s" % (r["provider"], _shown(r.get("machine") or "Archmagi"), r["why"])


def lane_hold(iid, it, takes=None):
    """-> why the ticket lanes start nothing on this ticket whatever the router's plan says, else None: the lanes' own
    gates that come before the plan. A Stage 3 build (maturation_dispatch's), its filer's own act (list_shape.filer_owns:
    kind owed, a direct line held, a window claim) and an open Work Desktop take (takes: codex_lane.desktop_takes).
    it: a model.Item or a lane facts dict. work_router.plan reads this function, so its wait and the lane's reason are
    one text (boundary a-ticket-the-lane-holds-is-a-plan-wait-with-the-lanes-reason)."""
    import codex_lane as CL
    held = CL.dispatch_owned(iid, it)       # a Stage 3 build, or any other item the Dispatch step filed and starts
    if held:
        return held
    own = _filer_owns(it)
    if own:
        return own
    if takes is not None and iid in takes:     # takes None: unread, so no take holds it (as the lane reads it)
        return CL.DESKTOP_TAKE_WHY
    return None


def gemini_slots_full(cst, machine, fx):
    """-> why the machine's Gemini slots are all held now, else None. The plan reads the held count once at the start of
    the tick, so a tick that sends many rows must count its own sends: the lane's cap (ticket_lane.gemini_max_live, and
    ticket_lane.gemini_guardian_max_live on Guardian; its danger is memory, ENOMEM on Archmagi on 2026-11-29) holds for the bound path as for the lane's own path."""
    import codex_lane as CL
    import control_settings as CS
    from gemini_lane import WORK_DESKTOP
    from whole_jobs import ARCH, STEVE

    if machine == STEVE:
        most = CS.setting("ticket_lane.gemini_guardian_max_live")
        return "its %d Gemini slots are full" % most if CL.gemini_guardian_held(cst.get("items")) >= most else None
    try:
        landed = (fx.get("desktop_landed") or CL.desktop_landed)()
    except (OSError, ValueError):
        landed = {}         # unread: every sent job counts against its machine (as work_router.machines_of reads it)
    arch, desk = CL.gemini_slots_held(cst.get("items") or {}, landed)
    if machine in (None, ARCH):
        held, most = arch, CS.setting("ticket_lane.gemini_max_live")
    elif machine == WORK_DESKTOP:
        held, most = desk, CS.setting("ticket_lane.gemini_desktop_max_live")
    else:
        return None
    return "its %d Gemini slots are full" % most if held >= most else None


def bundle_wait_rows(lead, rows):
    """Members still waiting on this lead share its refusal; keep individual live/left-out readings."""
    members = (lead.get("bundle") or {}).get("members") or ()
    for row in rows:
        if row is not lead and row.get("decision") == "bundled" and row["item"] in members:
            row.update(decision=lead["decision"], why=lead["why"])


def router_sends(cfg, st, rows, routes, now, fx, apply, items=None):
    """Start each router_send row by the whole-job send (codex_lane.queue_routed, then its pickup in this tick, as
    `work_router.py send` does). A dry tick says what it would send and writes nothing. A multi-member bundle sends
    once with a bundle brief, combined owned paths and bundle_members on the request."""
    import codex_lane as CL
    import gemini_lane as GL
    from whole_jobs import owned_paths

    cst = st.setdefault("codex_lane", {})
    path = os.path.join(sdir(), "state.json")
    # a build or a fix takes a free Gemini slot before a review read (codex_lane.placement_rank); rows keep their order
    # in the list that this function returns
    for row in sorted(rows, key=lambda r: CL.placement_rank(r.get("item"), (items or {}).get(r.get("item")) or {})):
        if row.get("decision") != "router_send":
            continue
        iid = row["item"]
        route = routes[iid]
        provider = route["provider"].lower()
        model, effort, merr = _validate_plan_model(provider, route.get("model"), route.get("effort"))
        if merr:
            print("list_dispatch: %s: %s" % (iid, merr), file=sys.stderr)
            row.update(decision="router_waits", why="the router's plan named an unknown model or effort: %s" % merr)
            bundle_wait_rows(row, rows)
            continue
        row["model"] = model
        row["effort"] = effort
        if not apply:
            row["decision"] = "would_route"
            continue
        full = gemini_slots_full(cst, route.get("machine"), fx) if provider == "gemini" else None
        if full:
            row.update(decision="router_waits", why="%s; %s on %s" % (row["why"], full, _shown(route.get("machine") or "Archmagi")))
            bundle_wait_rows(row, rows)
            continue
        b = row.get("bundle")
        members = list(b["members"]) if b and len(b.get("members") or ()) > 1 else [iid]
        try:
            paths = []
            for m in members:
                for p in (fx.get("owned_paths") or owned_paths)(m, ""):
                    if p not in paths:
                        paths.append(p)
        except (OSError, ValueError) as e:
            row.update(decision="router_waits", why="%s; COULD NOT LOOK at its owned files: %s" % (
                row["why"], _one(e, 200)))
            bundle_wait_rows(row, rows)
            continue
        brief = _routed_bundle_brief(b, items, route) if len(members) > 1 else ""
        rec = CL.queue_routed(cst, iid, provider, model, route.get("machine"), now, brief=brief, paths=paths,
                              effort=effort)
        if len(members) > 1:
            rec["request"]["bundle_members"] = list(members)
            rec["request"]["bundle_system"] = b.get("system")
            rec["bundle_members"] = list(members)
            rec["bundle_system"] = b.get("system")
        hand = fx["facts"](st) if "facts" in fx else CL.hand_facts(iid, now)
        if b and b.get("needs") and b["needs"] != "offline" and isinstance((hand.get("items") or {}).get(iid), dict):
            hand = dict(hand, items=dict(hand["items"], **{iid: dict(hand["items"][iid], needs=b["needs"])}))
        try:
            CL.dispatch_queued(cfg, cst, iid, hand, now, dict(fx, persist_lane=lambda: _write(path, st)))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
            cst["items"][iid]["why"] = "COULD NOT LOOK: routed job pickup: %s" % _one(e, 200)
        rec = cst["items"][iid]
        row.update(decision="router_sent" if rec.get("state") == "sent" else "router_queued",
                   why="%s; %s" % (row["why"], _one(rec.get("why"), 300)))
    return rows


def closing_run_hold(it, run, done, runs_blind, claimed=None, recent=None):
    """-> (kind, why) when a closing run still holds the item, cannot be proven ended, or is unseen; else (None, None).
    Pure over its inputs (design/specs/2026-12-01-close-repaired-in-run/boundary.md): a refused close returns to the
    closing run to repair and close again in the same run; a cold close_fix run starts ONLY when this returns (None, None)."""
    run = run or {}
    it = it or {}
    if run.get("live"):
        return "live", "run %s is live on it" % ", ".join(run["live"])
    if run.get("bundle"):
        return "in_bundle", "the live work bundle %s holds it" % run["bundle"]
    if it.get("run_hold"):
        return "live", str(it["run_hold"])
    if claimed:
        return "live", str(claimed)
    if runs_blind or it.get("run_hold_blind"):
        why = it.get("run_hold_blind")
        if not why:
            why = str(recent) if recent is not None else "run records unreadable"
        return "blind", str(why)
    if done and done[-1].get("unit") not in (run.get("ended") or []):
        return "unseen", "closing run %s is neither live nor seen ended in the run records" % done[-1].get("unit")
    return None, None


def decide(cfg, st, facts, now, account=(True, "")):
    """-> (rows, launches). Pure over (cfg, st, facts, now, account); writes only st. One row per item, in order; an
    urgent ticket's row first (work_bundle.urgent_why). The hold (work_bundle.hold_systems, design/specs/2026-11-24-work-
    bundles/boundary.md a-home-holds-until-five-or-the-hold-time): a pass on a copy of st finds the systems whose lead
    bundle waits; the real pass holds their rows before the room gates, so a held home takes no slot from another home.
    Each ready row's first ready tick is kept in st (ready_at), the start of its wait."""
    import copy
    items = (facts or {}).get("items")
    if items is not None:
        urgent = {i: d.get("urgent") for i, d in items.items() if (d or {}).get("urgent")}
        if urgent:
            facts = dict(facts, items=dict([(i, items[i]) for i in items if i in urgent]
                                           + [(i, items[i]) for i in items if i not in urgent]))
        facts = own_path_systems(facts)
    hold, until, yielded = {}, {}, {}
    if items is not None and facts.get("systems") is not None:
        import work_bundle as WB
        sti = (st or {}).get("items") or {}
        since = {i: (sti.get(i) or {}).get("ready_at", now) for i in items}
        urgent = {i: d.get("urgent") for i, d in items.items() if (d or {}).get("urgent")}
        hold_h = cfg.get("bundle_hold_h")
        hold_s = hold_h * 3600.0 if isinstance(hold_h, (int, float)) and not isinstance(hold_h, bool) else None
        for _n in range(len(set(facts["systems"].values())) + 1):     # each pass holds one more system at least
            rows, _l = _decide(cfg, copy.deepcopy(st), facts, now, account, hold)
            new = {s: w for s, w in WB.hold_systems(rows, since, urgent, now, hold_s, cfg.get("bundle_full_n", 5),
                                                    until=until).items() if s not in hold}
            if not new:
                break
            hold.update(new)
        yielded = yield_to_room(cfg, st, facts, now, account, hold, until)
    rows, launches = _decide(cfg, st, facts, now, account, hold)
    if yielded:
        for r in rows:
            s = (r.get("bundle") or {}).get("system")
            if s in yielded and r["item"] in launches:
                r["hold_yielded"] = yielded[s]
                r["why"] = "%s; the hold yielded: a lane slot was free and no fuller bundle was ready for it (it %s)" % (
                    r.get("why", ""), _one(yielded[s].replace("holds for", "held for", 1), 200))
    for r in rows:
        if r.get("decision") == "bundle_hold":
            r.setdefault("hold_until", until.get((facts.get("systems") or {}).get(r["item"])))     # lane_sweep: what ends it
    if items is not None:
        sti = st.setdefault("items", {})
        for r in rows:
            s = sti.get(r["item"])
            if r.get("decision") in READY_ROWS:
                sti.setdefault(r["item"], {}).setdefault("ready_at", now)
            elif s and "ready_at" in s:
                s.pop("ready_at")
    return rows, launches


# Not a limit that ends work: a ticket that waits for Gemini room under codex_lane.MOD_BUILDS_ONLY this long is listed
# for the Conductor once (the order: "A ticket that waits this way for more than a day is listed for the Conductor").
LEAN_TELL_S = 86400


def lean_hold(row, put, iid, it, s, st, now):
    """Hold a list ticket's Claude run under codex_lane.MOD_BUILDS_ONLY: its row says why it waits (Gemini's room, or
    that Gemini does not take this run), and a wait of LEAN_TELL_S or more is listed for the Conductor once per wait."""
    import codex_lane as CL
    gw, kind = it.get("gemini_wait"), gw_kind(it)
    why = ("%s (%s)" % (CL.LEAN_WAIT, gw) if gw else
           "%s waits: Gemini does not take %s" % (CL.LEAN_HEAD, kind) if kind else
           "%s (Gemini did not take it this tick)" % CL.LEAN_WAIT)
    put("gemini_waits", "%s; `rimflow provider %s --to claude` gives it a Claude run, or `./pipe set %s false --why "
        "...` restores today's routes" % (why, iid, CL.MOD_BUILDS_ONLY))
    since = ((st or {}).get("kind_since") or {}).get(iid)
    if (isinstance(since, list) and len(since) == 2 and since[0] == "gemini_waits"
            and isinstance(since[1], (int, float)) and now - since[1] >= LEAN_TELL_S):
        fp = ["gemini_waits", since[1]]
        if s.get("told_lean") != fp:
            row["need"] = _need(iid, it, "it has waited since %s: %s" % (pac(since[1]), why),
                                "order it to Claude (`rimflow provider %s --to claude`), turn %s off, or let it wait"
                                % (iid, CL.MOD_BUILDS_ONLY))
            row["told_key"], row["told_fp"] = "told_lean", fp


def gw_kind(it):
    """-> what run the lane would start on a ticket that Gemini does not take first (codex_lane.gemini_list_fit)."""
    if (it.get("route") or {}).get("who") == "judge" or it.get("judge"):
        return "a judge of a routed part"
    if it.get("lane_cause") is not None:
        return "a lane-cause diagnosis"
    if it.get("kind_bundle"):
        return "a kind bundle"
    if it.get("verdict") == "holds":
        return "a close-fix run"
    return None


def own_path_systems(facts):
    """-> facts, where each ticket on an advancing mod's path (mod_path) whose system is a cause (cause:<parent>, a
    grouping by parent, not by files) with a live bundle reads its own system item:<id>: it leads its own bundle
    instead of waiting behind an unrelated fix of the same cause. A real home keeps one live bundle. Pure (a copy)."""
    systems, live = (facts or {}).get("systems"), (facts or {}).get("bundles_live") or {}
    if not systems or not live:
        return facts
    moved = {i: "item:%s" % i for i, d in (facts.get("items") or {}).items()
             if (d or {}).get("mod_path") and str(systems.get(i) or "").startswith("cause:") and systems.get(i) in live}
    return dict(facts, systems=dict(systems, **moved)) if moved else facts


def yield_to_room(cfg, st, facts, now, account, hold, until):
    """The hold yields to idle room (boundary design/specs/2026-11-24-work-bundles/boundary.md the-hold-yields-to-idle-
    room; item RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING). Pops from hold (and until)
    each held system whose bundle starts now, as a bundle of what is ready, because a lane slot is free and no fuller
    bundle is ready for it; -> {system: the hold's why} of those. A system is released when, with its hold lifted, its
    lead launches and every launch of the tick without it still launches (it took a free slot, not another's). The
    fuller held bundle is tried first, then the older; a system that found no room is not tried again this tick (room
    only shrinks as systems are released), so the passes are at most twice the held systems. Writes only hold, until."""
    import copy
    out = {}
    if not hold:
        return out
    systems, join = facts.get("systems") or {}, facts.get("join") or {}
    rows, base = _decide(cfg, copy.deepcopy(st), facts, now, account, hold)
    base, tried = set(base), set()
    while True:
        size = {}
        for r in rows:
            if r.get("decision") == "bundle_hold":
                size[systems.get(r["item"])] = size.get(systems.get(r["item"]), 0) + 1
        for i, s in join.items():
            if s in size:
                size[s] += 1
        took = None
        for s in sorted((x for x in hold if x not in tried), key=lambda x: (-size.get(x, 0), until.get(x, 0), x)):
            trial = dict((k, v) for k, v in hold.items() if k != s)
            r2, l2 = _decide(cfg, copy.deepcopy(st), facts, now, account, trial)
            if base <= set(l2) and any((r.get("bundle") or {}).get("system") == s and r["item"] in l2 for r in r2):
                took, rows, base = s, r2, set(l2)
                break
            tried.add(s)
        if took is None:
            return out
        out[took] = hold.pop(took)
        until.pop(took, None)


BUNDLE_RUN_ROUTES = {
    "fix-unknown-first": "work",
    "fix-unknown-consult": "consult",
    "fix-unknown-pilot": "pilot",
    "other-unit": "work",
    "independent": "review",
    "files-held-ticket": "work",
    "elsewhere": "work",
}
BUNDLE_PARK_ROUTES = {"owner-act-ticket", "next-version", "held", "files-held-ticket", "other-mod", "elsewhere"}


def bundle_inbox(now):
    """Read this writer's delivered refusals, including the work router's offers that this lane must leave alone."""
    import handoff_record as HR
    import work_bundle as WB
    from test_process import under_test

    if under_test() and not os.environ.get(HR.ENV_JOURNAL):
        return {}
    table = HR.load_routes()
    if not HR.live(table, "work_bundle"):
        return {}
    at = HR.dt.datetime.fromtimestamp(now, HR.dt.timezone.utc)
    records = HR.inbox("list_dispatch", now=at, table=table) + HR.inbox("work_router", now=at, table=table)
    picked = {}
    for r in sorted(records, key=lambda r: r["seq"], reverse=True):
        if r["writer"] == "work_bundle" and r["kind"] == WB.BUNDLE_REFUSAL_KIND:
            picked.setdefault(r["ticket"], r)
    return picked


def safe_bundle_inbox(now):
    try:
        return bundle_inbox(now)
    except (OSError, ValueError, RuntimeError) as err:
        print("list_dispatch: could not read the bundle refusal inbox: %s" % err, file=sys.stderr)
        return {}


def router_alarms(now):
    """-> the work router's unsettled records that no lane step takes: each one that bundle_inbox leaves (route
    `elsewhere`: a launch-failed or no-tool alarm of a writer other than a bundle's refusal)."""
    import handoff_record as HR
    import work_bundle as WB
    from test_process import under_test

    if under_test() and not os.environ.get(HR.ENV_JOURNAL):
        return []
    at = HR.dt.datetime.fromtimestamp(now, HR.dt.timezone.utc)
    return [r for r in HR.inbox("work_router", now=at)
            if not (r["writer"] == "work_bundle" and r["kind"] == WB.BUNDLE_REFUSAL_KIND)]


def router_alarm_answers(records, state_of, park_of, attempts):
    """-> {key: (receiver, act)}: each work router record about a ticket that the ticket's own state answers: the
    ticket is closed, it is parked (a wait or block, not a provider order), or a run started on it after the record.
    A record with no ticket, or whose ticket is open, unparked and not run since, stays: past its inbox limit the
    Conductor reads it as a late receiver. state_of(iid) -> the ledger state or None; park_of(iid) -> a start_check
    Park or None; attempts: {iid: the lane's attempts}. Pure."""
    import handoff_record as HR

    out = {}
    for r in records:
        iid = r.get("ticket")
        state = state_of(iid) if iid not in (None, "", "none") else None
        if state is None:
            continue
        if state in CLOSED:
            out[r["key"]] = (r["to"], "ticket is %s" % state)
            continue
        pk = park_of(iid)
        if pk is not None and pk.kind != "ordered":
            out[r["key"]] = (r["to"], "already parked (%s): %s" % (pk.kind, _one(pk.why, 300)))
            continue
        since = HR.parse_iso(r.get("at"))
        ran = [a for a in attempts.get(iid) or () if a.get("unit") and not a.get("failed")
               and since is not None and (a.get("at") or 0) > since.timestamp()]
        if ran:
            out[r["key"]] = (r["to"], "work started as %s" % ran[-1]["unit"])
    return out


def safe_router_answers(now, items, st):
    """router_alarm_answers on the live inbox and the ledger's items; a journal that cannot be read answers none."""
    try:
        return router_alarm_answers(
            router_alarms(now), lambda i: getattr(items.get(i), "state", None),
            lambda i: SC.check_facts(SC.facts(items, items[i], now), now),
            {i: s.get("attempts") or [] for i, s in ((st or {}).get("items") or {}).items()})
    except (OSError, ValueError, RuntimeError) as err:
        print("list_dispatch: could not read the work router's records: %s" % err, file=sys.stderr)
        return {}


def bundle_recovery(pending, attempts, run, ticket):
    """Choose the routed action. A red, completed solo step advances an existing fix-unknown episode."""
    if pending:
        if pending["route_row"] == "files-held-ticket" and not pending.get("holder_ended"):
            return None
        if pending["route_row"] == "elsewhere":
            refused = run.get("bundle_refused") or {}
            if pending["evidence"] != "run:" + str(refused.get("unit")) or not refused.get("host"):
                return None
            return dict(pending, exclude_host=refused["host"])
        return pending if pending["route_row"] in BUNDLE_RUN_ROUTES else None
    last = next((a for a in reversed(attempts) if not a.get("failed")), {})
    prior = last.get("bundle_handoff")
    if not prior or prior["reason"] != "fix-unknown":
        return None
    if last.get("void"):
        return prior
    if (prior["try"] >= 3 or last["unit"] not in (run.get("ended") or ())
            or (ticket.get("effect") and ticket.get("verdict") != "fails")
            or (ticket.get("shape_at") or 0) > last["at"]):
        return None
    import handoff_record as HR

    follow = {**prior, "try": prior["try"] + 1, "previous_unit": last["unit"], "from_inbox": False}
    _, act, route_row = HR.route(follow)
    return dict(follow, route_row=route_row, next_act=act + "\n" + prior["next_act"])


CLOSE_HANDOFF_PREFIX = "one close-fix run whose brief is the refusal's own repair:"


def close_inbox(now):
    """Read delivered close-refused hand-offs for the ticket lane.
    -> (newest_by_ticket, all_by_ticket) for unsettled close-refused-first records.
    Each record carries `close_episode`, the count of earlier closed/done records for its ticket in the journal,
    so a reopen after a close starts a fresh close-fix episode for every cause."""
    import handoff_record as HR
    from test_process import under_test

    if (under_test() or os.environ.get("RIMFLOW_LEDGER")) and not os.environ.get(HR.ENV_JOURNAL):
        return {}, {}
    table = HR.load_routes()
    at = HR.dt.datetime.fromtimestamp(now, HR.dt.timezone.utc)
    all_state = HR.state(HR.read_events())
    closed_seqs = {}
    for rec in all_state.values():
        t = rec.get("ticket")
        if t and t != "none" and (HR.closes_ticket(rec) or rec.get("ticket_state") in HR.CLOSED):
            closed_seqs.setdefault(t, []).append(rec.get("seq") or 0)
    records = HR.inbox(FAMILY, now=at, table=table)
    newest, all_recs = {}, {}
    for r in sorted(records, key=lambda r: r["seq"], reverse=True):
        if (r["reason"] == "close-refused" and r.get("route_row") == "close-refused-first"
                and r.get("ticket") not in (None, "", "none")):
            iid = r["ticket"]
            ep = sum(1 for seq in closed_seqs.get(iid, ()) if seq < (r.get("seq") or 0))
            enriched = dict(r, close_episode=ep)
            newest.setdefault(iid, enriched)
            all_recs.setdefault(iid, []).append(enriched)
    return newest, all_recs


def safe_close_inbox(now):
    try:
        return close_inbox(now)
    except (OSError, ValueError, RuntimeError) as err:
        print("list_dispatch: could not read the close-refused inbox: %s" % err, file=sys.stderr)
        return {}, {}


def _close_handoff_cause(rec, iid):
    """-> (cause, why, repair): canonical cause, refusal evidence, and repair instruction from a close-refused hand-off."""
    import list_effect as LE

    kind = str(rec.get("kind") or "")
    evidence = str(rec.get("evidence") or "").strip()
    if evidence in ("", str(rec.get("writer") or "").strip()):
        # a Conductor need line's own record (_shadow_list_dispatch_line) names only its writer as evidence: the
        # refusal is in its text, and a brief that quotes "list_dispatch" as the refusal names no repair
        text = str(rec.get("text") or "").strip()
        evidence = text.split(": ", 1)[1] if text.startswith("NEEDS CONDUCTOR (") and ": " in text else (text or evidence)
    next_act = str(rec.get("next_act") or "").strip()
    repair = next_act[len(CLOSE_HANDOFF_PREFIX):].strip() if next_act.startswith(CLOSE_HANDOFF_PREFIX) else next_act
    if repair == CLOSE_HANDOFF_PREFIX.rstrip(":"):
        repair = ""     # the route's bare default names no repair; the refusal's known cause supplies it below
    cause = None
    if kind.startswith("close refused (") and kind.endswith(")"):
        cause = kind[len("close refused ("):-1]
    if not cause or cause == "other":
        matched = LE.close_repair(iid, evidence)
        if matched:
            cause = matched[0]
            if not repair:
                repair = matched[1]
    cause = cause or "other"
    why = evidence or repair or kind
    if not repair:
        matched = LE.close_repair(iid, why)
        repair = matched[1] if matched else ("follow the path to pass in the refusal: " + why)
    return cause, why, repair


def _close_fix_failed_kind(cause):
    if cause == "a guard":
        return "close-fix run ended, close still refused (guard)"
    if cause == "an owed criterion":
        return "close-fix run ended, close still refused (owed criterion)"
    return "close-fix run ended, close still refused (other)"


def _prior_close_fixes(done, cause, episode=0):
    """-> spent close_fix attempts for `cause` in `episode`. Legacy attempts with no recorded cause or episode match
    only episode 0."""
    out = []
    for a in done:
        if a.get("kind") != "close_fix":
            continue
        a_ep = a.get("close_episode")
        if a_ep is None:
            if episode != 0:
                continue
        elif a_ep != episode:
            continue
        if a.get("close_cause") in (None, cause):
            out.append(a)
    return out


def close_handoff_brief_text(iid, it, row):
    """Brief for a close-fix run launched from a close-refused hand-off (design.md §5.3).
    For a guard refusal on a non-alarm item, states only the `rimflow guard` act."""
    rec = row["close_handoff"]
    cause = row.get("close_cause") or "other"
    evidence = _one(row.get("close_fix") or rec.get("evidence") or "", 4000)
    repair = row.get("close_handoff_repair") or rec.get("next_act") or ""
    if cause == "a guard":
        alarm_note = (
            "\nAlarm alternative: if every ring since the debt was settled read real state truly (landed work cleared "
            "it, no tool at fault) and ops_watch's `cleared at` note or the sweep's `kept` is recorded since the "
            "newest ring, close with `python3 src/RimMandrake/rimflow/cli.py close %s --ring-class true-reading "
            "--evidence \"<clear reading and landed work>\" --publish` instead.\n" % iid
        ) if it.get("alarm") else ""
        return (
            "Close-fix run for {item} (hand-off {key}, cause: {cause}).\n"
            "Title: {title}\n\n"
            "The closing run has ended and `rimflow close` refused:\n"
            "  {evidence}\n\n"
            "Your ONE act:\n"
            "  {repair}\n"
            "{alarm_note}\n"
            "Do only this guard test and close. Do not redo the ticket's work. If `cli.py close` refuses again during "
            "this run, repair what its path to pass names in this same run and run `cli.py close` again.\n"
        ).format(item=iid, key=rec.get("key") or "-", cause=cause, title=it.get("title") or "-",
                 evidence=evidence, repair=repair, alarm_note=alarm_note)
    status = ("The outcome check holds now (%s).\n" % it["effect"]) if (
        it.get("verdict") == "holds" and it.get("effect")) else ""
    return (
        "Close-fix run for {item} (hand-off {key}, cause: {cause}).\n"
        "Title: {title}\n"
        "{status}\n"
        "The closing run has ended and `rimflow close` refused:\n"
        "  {evidence}\n\n"
        "Required repair:\n"
        "  {repair}\n\n"
        "Do only the repair that this refusal names, then run `python3 src/RimMandrake/rimflow/cli.py close {item} ...` "
        "again. If `cli.py close` refuses again during this run, repair what its path to pass names in this same run "
        "and close again.\n"
    ).format(item=iid, key=rec.get("key") or "-", cause=cause, title=it.get("title") or "-",
             status=status, evidence=evidence, repair=repair)


def _decide(cfg, st, facts, now, account=(True, ""), hold=None):
    """-> (rows, launches): one pass of decide. hold: {system: why} of the systems whose rows wait for a larger bundle."""
    import codex_lane as CL
    items = (facts or {}).get("items")
    if items is None:
        why = "the ledger could not be read; nothing launches"
        return [{"item": "-", "decision": "blind", "why": why, "could_not_look": why}], []
    sti = st.setdefault("items", {})
    for iid_done, clear_note in ((facts or {}).get("alarm_clear_done") or {}).items():
        s_done = sti.get(iid_done)
        if _has_lane_stop(s_done):
            _clear_alarm_stop(s_done, now, "alarm item is done and ops_watch read it clear: %s"
                              % _one(clear_note, 200))
    runs_blind = "runs" in facts and facts["runs"] is None     # the run-record folder could not be listed
    runs = facts.get("runs") or {}
    live_total = own_live(facts)
    # the spare-load estimate counts only the runs that this tick starts on Archmagi (live_total - live0): a bundle join
    # starts no run and a host run loads its host (OPS_LANE_HOLDS_STARTABLE_WORK_BESIDE_IDLE_ROOM_MSKC: len(launches)
    # held a ticket at slots_full on "5 same-tick launches" with one run started, while free_room read Archmagi free)
    live0 = live_total
    placed = {}     # this tick's launches per host
    kind_ready = {}  # ready kind tickets, before room and bundle packing
    led = set()     # the systems whose bundle a launch row of this tick leads (work_bundle.group)
    games_taken = set()     # the games this tick's judge launches took: a second judge never takes the same one
    paused = facts.get("paused")
    claude_hold = claude_pause_reason(cfg)
    recent = facts.get("recent")
    max_runs = int(cfg.get("max_runs_per_item", 2))
    max_never = int(cfg.get("max_never_started", 2))
    routes_all = facts.get("router_routes")
    member_bundle = facts.get("router_member_bundle") or {}
    router_held = facts.get("router_held") or {}
    bundle_keys = facts.get("router_bundle_keys") or {}
    routed_bundle_members = facts.get("routed_bundle_members") or {}
    codex_items = (st.get("codex_lane") or {}).get("items") or {}
    climb_on = climb_enabled(cfg)
    climb_solo_ids = set()
    rows, launches = [], []
    for iid in list(items):
        it = items[iid] or {}
        s = sti.get(iid) or {}
        att = s.get("attempts") or []
        run = runs.get(iid) or {}
        void_by_system(att, run, now)
        done = spent(att)
        handoff = (facts.get("bundle_handoffs") or {}).get(iid)
        recovery = bundle_recovery(handoff, att, run, it)
        solo = recovery is not None
        close_handoff = (facts.get("close_handoffs") or {}).get(iid)
        row = {"item": iid}
        rows.append(row)

        def put(decision, why, row=row):
            row["decision"], row["why"] = decision, why
            if decision == "blind":
                row["could_not_look"] = why     # held on a reading that could not be made (blind_hold counts it)

        def stop(why, smallest, *, reason=None, unit=None):
            put("stopped", why)
            fp = [len(att), it.get("events")]
            if s.get("told") != fp:
                row["need"] = _need(iid, it, why, smallest)
                row["told_fp"] = fp
                if shape and reason:
                    row["shape_failure"] = (reason, unit)

        kind = it.get("kind_bundle")
        kind_intake = bool(kind and not it.get("effect"))
        if it.get("state") in CLOSED:
            if it.get("state") == "done" and it.get("alarm") and it.get("ring_clear") and _has_lane_stop(s):
                s = sti.setdefault(iid, {})
                _clear_alarm_stop(s, now, "alarm item is done and ops_watch read it clear: %s"
                                  % _one(it.get("clear_note") or "ops_watch read the alarm clear", 200))
                put("closed", "the item is done and its alarm read clear; lane stop cleared")
            else:
                put("closed", "the item is %s" % it.get("state"))
            continue
        if handoff and handoff["route_row"] in BUNDLE_PARK_ROUTES and not solo:
            if not cfg.get("enabled") or paused or it.get("off") or it.get("off_unreadable"):
                put("off", paused or it.get("off") or it.get("off_unreadable") or "list_dispatch is disabled")
            elif runs_blind or run.get("bundle") or run.get("live") or it.get("claimed"):
                put("handoff_wait", "the bundle refusal waits until the ticket is free")
            else:
                put("handoff_park", handoff["next_act"])
                row["handoff"] = handoff
            continue
        mw = it.get("mod_work")     # mod_work.of: a mod's ticket is the Maturation Pipeline's, never the lane's
        if isinstance(mw, dict) and mw.get("unreadable"):
            put("blind", "could not look whether it is mod work: %s; nothing launches it" % mw["unreadable"])
            continue
        # a mod's alarm item that read clear goes on to its close below; the close starts nothing on the mod
        mod_clear = isinstance(mw, dict) and mw.get("mod") and mod_alarm_closes(it)
        if isinstance(mw, dict) and mw.get("mod") and it.get("walk_wait") and not mod_clear:
            # the visit goes first (visit_first.py): an off-path ticket of a mod with an owed visit waits for the walk
            put("walk_wait", it["walk_wait"])
            if run.get("live") or run.get("bundle"):
                row["live_run"] = True
            continue
        if isinstance(mw, dict) and mw.get("mod") and not mod_clear:
            put("mod_work", "waits for the Maturation Pipeline run of %s (%s); the Workshop Pipeline does not work it"
                % (mw["mod"], mw.get("why") or "it is that mod's work"))
            if run.get("live") or run.get("bundle"):
                row["live_run"] = True      # row_stage: a live run on it shows as Work, as list_pipeline.stage_of says
            continue
        if not cfg.get("enabled"):          # the lane's own acts all stop: no close, no adoption, no launch
            put("disabled", "list_dispatch.json has enabled: false")
            continue
        if paused:
            put("pipeline_paused", paused)
            continue
        if it.get("off_unreadable"):
            put("blind", it["off_unreadable"])
            continue
        if it.get("off"):
            put("off", it["off"])
            continue
        tweak_fault = tweak_offline_refusal(it)
        if tweak_fault:
            put("off", tweak_fault)
            continue
        from codex_lane import picture_product

        if picture_product(it) and routes_all is None:
            put("provider_waits", "the product requires a picture-producing provider")
            continue
        own = _filer_owns(it)
        if own:     # its filer's own act: state, not a wait by time, keeps the lane off it (boundary an-owed-ticket-is-not-the-lanes)
            put("owed", own)
            if run.get("live") or run.get("bundle"):
                row["live_run"] = True
            continue
        # an open direct line (boundary 2026-12-05-direct-line, the owner's card "I mark each line"): one free worker
        # starts it once, on the short path; after that run's launch the line is that run's to its end
        dline = it.get("direct") == "open"
        if dline and (done or run.get("live") or run.get("bundle")):
            put("owed", "an open direct line already taken by %s: one worker holds a job from its start to its end, so "
                        "no second run starts on it" % ((done[-1].get("unit") or "a run") if done else
                                                         ", ".join(run.get("live") or [str(run.get("bundle"))])))
            continue
        claimed = it.get("claimed") if not att else None     # the lease of a run of ours never stops our next run
        shape = judge = live_game = repair = offer = False
        # a passed wait whose reason names the Conductor: one take run under the Evidence-for-Ask rule, unless a WINDOW
        # ACT: note keeps it for the window or a lane run launched since the date (boundary
        # 2026-11-29-conductor-waits-taken-by-run, a-passed-wait-that-names-the-conductor-gets-one-take-run)
        take, cwu = conductor_take(it, done, claimed, now, s)
        take = take or dline     # like a take run, an open direct line launches with no check, past every gate below
        lc = it.get("lane_cause")       # a lane-cause ticket the steward holds blocked (lane_ticket.py): it has no check
        word, lwhy = lane_offer(it, done, claimed)
        if word == "offer":
            offer = True        # two incidents ended: one Work run between incidents, past the steward's block
        elif word == "could_not_look":
            put("blind", "the incident record of its lane cause could not be read (%s); nothing launches it" % lwhy)
            continue
        elif word is not None:
            busy = busy_word(run, None)
            if busy:
                row["live_run"] = True
                put(busy, "its lane-cause Work run is still live: %s" % (
                    run.get("bundle") or ", ".join(run.get("live") or [])))
            else:
                put("blocked", "%s; the item is blocked: %s" % (lwhy, it.get("blocked_reason") or "no reason given"))
            continue
        if mod_clear or (it.get("alarm") and it.get("ring_clear") and not it.get("effect") and not close_handoff):
            # a mod's alarm item (mod_clear), or one with no check of its own: its alarm's clear reading is its check, so the lane closes it
            # past any route left from an earlier ring (RIMMANDRAKE_FIND_WHY_CLEARED_ALARM_ITEMS_STAY_READY_FOR_DAYS:
            # OPS_RED_OVERDUE_CHASE_AEUZ_LOAN had no row, OPS_DESIGNER_UNSTICK_READY_AND_WAITING_GZKV read routed)
            _alarm_clear_close(it, s, row, run, done, runs_blind, claimed, facts, put, stop)
            continue
        if not it.get("effect") and not offer and not take and not close_handoff:
            acc = it.get("accept")
            ref = s.get("adopt_refused") or {}
            iw = intake_word(it, s, run, claimed, solo=solo, kind_intake=kind_intake)
            if iw == "in_bundle":
                put("in_bundle", "its live work bundle %s owns intake" % run["bundle"])
                continue
            if iw == "live":
                put("live", "%s is live on it and owns intake" % ", ".join(run["live"]))
                continue
            if iw == "claimed":
                put("claimed", "%s; the holder works it, so its check is not attached" % claimed)
                continue
            if iw == "judge":
                judge = True        # the lane starts the judge (part 2): it goes on through the gates below
            elif iw == "routed":     # routed first: no script is adopted (or said refused) past an open route
                r = it["route"]
                put("routed", "routed to %s: %s; resumes on: %s" % (r.get("who"), r.get("ask"), r.get("resumes")))
            elif iw == "shape":
                shape = True        # its script cannot be its check, so a due item gets one from Shape
            elif iw == "adopt_refused":
                put("adopt_refused", "attaching %s was refused: %s" % (acc, _one(ref.get("why"), 200)))
            elif iw == "adopt_too_heavy":
                put("adopt_too_heavy", "its ## verify runs %s: %s; a check runs on every beat of two timers, so it is "
                                       "not attached (a Work run can give it a lighter check after `rimflow "
                                       "shape %s --enter`)"
                    % (acc, it.get("accept_why") or "it did not end inside %ss" % _setting(
                        cfg, "max_adopt_check_s"), iid))
            elif iw == "adopt":
                put("adopt", "no outcome check; its ## verify runs %s, attached as its check this tick" % acc)
                row["accept"] = acc
            else:
                put("no_effect", "the item carries no outcome check and is not due for intake: %s"
                    % (it.get("shape_why") or "not named"))
            if not shape and not judge:
                continue
        rw = route_word(it, take, close_handoff)
        if rw == "judge":
            judge = True
        elif rw == "routed":     # an open routed part holds the item: its answer re-shapes it (list_shape.py)
            r = it["route"]
            put("routed", "a part is routed to %s: %s; resumes on: %s" % (r.get("who"), r.get("ask"), r.get("resumes")))
            continue
        verdict = it.get("verdict")
        close_fix = None    # cold close-fix fallback ONLY after the closing run has already ended (boundary
        close_cause = None
        close_handoff_rec = None
        close_handoff_repair = None
        close_episode = 0
        if not shape and not judge and (verdict == "holds" or (close_handoff and not it.get("effect"))):  # 2026-12-01-close-repaired-in-run)
            import form_fault as FF
            import list_effect as LE
            ref = s.get("close_refused") or {}
            hold_kind, hold_why = closing_run_hold(it, run, done, runs_blind, claimed=claimed, recent=facts.get("recent"))
            ch_cause = ch_why = ch_repair = None
            if close_handoff:
                ch_cause, ch_why, ch_repair = _close_handoff_cause(close_handoff, iid)
            active_why = ch_why if close_handoff else ref.get("why")
            if (close_handoff or ref) and hold_kind in ("live", "in_bundle"):
                repair_msg = LE.same_run_refusal(iid, active_why)
                if repair_msg:
                    row["close_repair"] = repair_msg
                    put(hold_kind, "the check holds and %s, so the refusal returns to that run to repair and "
                        "close again in the same run: %s" % (hold_why, _one(FF.repair_of(repair_msg) or repair_msg, 260)))
                else:
                    put(hold_kind, "the check holds and %s, so that run owns the close that `rimflow close` "
                        "refused: %s" % (hold_why, _one(active_why, 200)))
                continue
            same_ring = (True if close_handoff else
                         (ref.get("ring_n") == it.get("ring_n") if ref.get("ring_n") is not None
                          else ref.get("fp") == [it.get("effect"), it.get("events")]))
            why_s = str(active_why or "")
            alarm_wait_match = ((it.get("guard_owed", True) and ALARM_REFUSAL.search(why_s))
                                or (it.get("reading_settled") and STALE_GUARD_REFUSAL.search(why_s)))
            if ((close_handoff or ref) and it.get("alarm") and alarm_wait_match and same_ring
                    and hold_kind not in ("blind", "unseen")):
                tried = ref.get("ring_class") and ref.get("fp") == [it.get("effect"), it.get("events")]
                if it.get("ring_clear") and not tried:
                    row["ring_class"] = "true-reading"
                    put("close", "the check holds and ops_watch read the alarm clear since its newest ring: the ring "
                        "read real state truly, so the lane closes it --ring-class true-reading (the plain close was "
                        "refused: %s)" % _one(active_why, 160))
                    continue
                if not tried:
                    since = None
                    if close_handoff:
                        import handoff_record as HR
                        parsed_at = HR.parse_iso(close_handoff.get("at"))
                        since = parsed_at.timestamp() if parsed_at else None
                    if since is None:
                        since = ref.get("at") if isinstance(ref.get("at"), (int, float)) else now
                    if now - since < ALARM_CLEAR_TELL_S:
                        put("alarm_clear_wait", "the check holds and `rimflow close` refused (%s); the alarm has not "
                            "read clear since its newest ring, so the lane waits for ops_watch's cleared note and then "
                            "closes it --ring-class true-reading (waited %d of %d min)"
                            % (_one(active_why, 160), (now - since) // 60, ALARM_CLEAR_TELL_S // 60))
                        continue
                    stop("the check holds but the alarm has not read clear in %d min since `rimflow close` refused "
                         "(%s): the check and the alarm disagree" % ((now - since) // 60, _one(active_why, 300)),
                         "read ops_watch's reading of the alarm and the item's check: if the alarm is wrong, repair it "
                         "(a guard shown failing, then close); if the check is wrong, give the item a right check")
                    if close_handoff:
                        row["settle_close"] = (iid, "alarm did not clear within %d min; escalated to Conductor"
                                               % (ALARM_CLEAR_TELL_S // 60))
                    continue
            waits = None if close_handoff else settled_ring_waits(it)
            if waits and hold_kind not in ("live", "in_bundle", "blind"):
                put("alarm_clear_wait", waits)
                continue
            if not close_handoff and ref.get("fp") != [it.get("effect"), it.get("events")]:
                # a run that still works the item closes it, or this tick does after that run ends (item
                # RIMMANDRAKE_HOLD_EFFECT_CLOSE_WHILE_RUN_LIVE_TWO_MISFIRES: two closes under a live run on 2026-12-01)
                if hold_kind in ("live", "in_bundle"):
                    put(hold_kind, "the check holds and %s%s" % (hold_why, LE.HOLD_TAIL))
                    continue
                if hold_kind == "blind":
                    put("blind", "the check holds, but whether a run holds it is unknown (%s), so no close" % hold_why)
                    continue
                if it.get("alarm") and it.get("reading_settled"):   # it read clear (settled_ring_waits): its reading closes it
                    row["ring_class"] = "true-reading"
                put("close", "the check holds: the work is done (%s)" % _one(it.get("out"), 160))
                continue
            if hold_kind == "blind":
                put("blind", "the check holds and `rimflow close` refused, but whether the closing run has ended is "
                    "unknown (%s), so no cold close-fix run" % hold_why)
                continue
            if hold_kind == "unseen":
                put("unseen", "%s; no cold close-fix run until it ends" % hold_why)
                continue
            if close_handoff:
                cause = ch_cause
                episode = int(close_handoff.get("close_episode") or 0)
                fixes = _prior_close_fixes(done, cause, episode=episode)
                if fixes:
                    last = fixes[-1]
                    stop("close-fix run %s ended and `rimflow close` still refuses (%s): %s" % (
                        last.get("unit"), cause, _one(ch_why, 400)),
                        "read run %s's notes on %s, then do the repair that the refusal names by hand, drop it, or "
                        "`list_dispatch.py clear %s --why ...` for one more run" % (last.get("unit"), iid, iid))
                    if row.get("need"):
                        row["close_fix_failure"] = (cause, last.get("unit"), ch_why)
                    row["settle_close"] = (iid, "escalated to Conductor after close-fix run %s still failed (%s)"
                                           % (last.get("unit"), cause))
                    continue
                close_fix = ch_why
                close_cause = cause
                close_handoff_rec = close_handoff
                close_handoff_repair = ch_repair
                close_episode = episode
            else:
                cause = LE.run_can_repair(ref.get("why"))
                fixes = _prior_close_fixes(done, cause, episode=0)
                if not cause:
                    put("close_refused", "the check holds but `rimflow close` refused: %s" % _one(ref.get("why"), 200))
                    continue
                if fixes:
                    last = fixes[-1]
                    stop("close-fix run %s ended and `rimflow close` still refuses (%s): %s" % (
                        last.get("unit"), cause, _one(ref.get("why"), 400)),
                        "read run %s's notes on %s, then do the repair that the refusal names by hand, drop it, or "
                        "`list_dispatch.py clear %s --why ...` for one more run" % (last.get("unit"), iid, iid))
                    if row.get("need"):
                        row["close_fix_failure"] = (cause, last.get("unit"), ref.get("why"))
                    continue
                close_fix = ref.get("why")
                close_cause = cause
        if not shape and not judge and not offer and not take and verdict != "fails" and not close_fix:
            cw, cn = check_gate(cfg, it, s, run)
            if cw in ("in_bundle", "live"):    # a live run on it holds nothing back: say so, not blind
                put(cw, "its check is unmeasured (%s), but %s works it"
                    % (_one(it.get("out") or verdict, 120), "the live work bundle %s" % run["bundle"]
                       if run.get("bundle") else ", ".join(run["live"])))
                continue
            if cw == "pointer":      # the check is sound; the runner clone runs the pointer's code, which lacks the file it names
                ph = it["pointer_held"]
                put("system_wait", "its check names %s, which this runner clone holds absent at the last-verified "
                    "pointer %s (code the tip check has not passed yet): it reads again when the pointer passes it, "
                    "not a fault of the check" % (ph.get("path"), str(ph.get("pointer") or "unknown")[:10]))
                continue
            if cw == "live_game":
                live_game = True    # its live check cannot look: no game runs what it reads. A free game takes the work
            else:
                row["check_blind"] = True       # tick() counts the item's streak of these rows (blind_n)
                if cw == "blind":
                    put("blind", "the check is unmeasured: %s" % _one(it.get("out") or verdict, 200))
                    continue
                repair = cn
        jf = (it.get("judge") or {}) if judge else {}
        if judge:
            row["judge"] = True     # work_bundle.group never folds a judge row into a bundle: a judge is its own run
            if jf.get("stale"):     # the old-work filter (CLAUDE.md, Old work is filtered) comes before any launch
                stop("the judge ask is stale: %s" % jf["stale"],
                     "read the ask on %s against now, then re-shape it (`rimflow shape %s --parts ...`) or drop it"
                     % (iid, iid))
                continue
        if runs_blind:
            put("blind", "whether a run is live on it is unknown (%s); nothing launches it" % facts.get("recent"))
            continue
        if run.get("bundle"):      # work_bundle.py: the bundle's run works it, restarts included
            put("in_bundle", "a member of the live work bundle %s; that bundle's run works it" % run["bundle"])
            continue
        if run.get("live"):
            put("live", "%s is live on it" % ", ".join(run["live"]))
            continue
        if iid in routed_bundle_members:
            lead_id, prov, _ = routed_bundle_members[iid]
            put("%s_live" % prov, "a member of the live %s bundle led by %s" % (prov, lead_id))
            continue
        if claimed:
            put("claimed", "%s and no lane run is on it" % claimed)
            continue
        if CL.dispatch_owned(iid, it):
            # A Stage 3 build is maturation_dispatch's, ordered or not, and so is every other item its Dispatch step
            # filed (a steward run, RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_THE_RUN_FOUR): one with no provider order (a fixture mod's ticket,
            # a build that outlived its stage) never reaches the lane's gates, where it read bundle_hold for 30 min and
            # would have started a Claude Work run (RIMMANDRAKE_STOP_SELFTEST_FILING_FIXTURE_MOD_TICKET_IN_LIVE_LEDGER)
            put("ordered", lane_hold(iid, it))
            continue
        if routes_all is not None and iid in router_held:
            hwhy = router_held[iid]
            put("gemini_waits" if hwhy == CL.DESKTOP_TAKE_WHY else "router_waits", hwhy)
            continue
        routes = facts.get("router_routes")
        refusal, look, work, tail = park_gate(cfg, iid, it, s, att, run, done, now, bound=routes is not None, shape=shape,
                                        judge=judge, offer=offer, take=take, solo=solo, close_fix=close_fix)
        if refusal:
            if refusal.get("stop"):
                stop(refusal["why"], refusal["stop"]["smallest"], reason=refusal["stop"]["reason"],
                     unit=refusal["stop"]["unit"])
            else:
                put(refusal["decision"], refusal["why"])
                if refusal.get("never"):
                    fp = ["never", it.get("events")]
                    if s.get("told_never") != fp:
                        row["need"] = _need(iid, it, refusal["why"], "clear the cause the launch names")
                        row["told_key"], row["told_fp"] = "told_never", fp
                        if shape:
                            row["shape_failure"] = ("launch-failed", refusal["never"]["unit"])
            continue
        wu = SC.passed_wait(it, now)
        game = None
        # a judge on captures, or a live check that no game could feed, takes a free game (CLAUDE.md, The bridge is
        # passed through one file: a stage that reads "needs the live game" while a game is free is a pipeline defect)
        if (judge and jf.get("live")) or live_game:
            need = ("the judge needs in-game captures" if judge else
                    "its live check cannot look until a game runs what it reads (%s)" % _one(it.get("out"), 160))
            games = facts.get("games")
            if not isinstance(games, list):     # None, or a could-not-look result from _games
                put("blind", "%s and whether a game is free could not be read (%s); nothing launches it"
                    % (need, getattr(games, "cause", None) or "no reading"))
                continue
            free = [g for g in games if g.get("state") == "FREE" and g.get("game") not in games_taken]
            # a mod's in-game visit that is ready but for a game goes first: the lane leaves it the games it waits for
            # (2026-12-13 11:34 AM PST: a scene-port ticket took ArchBig; design/specs/
            # 2026-12-13-tick-carries-stopped-visit-on/boundary.md, a-free-game-goes-first-to-a-waiting-visit)
            vg = facts.get("visit_games") if isinstance(facts.get("visit_games"), dict) else {}
            if vg.get("unread"):
                row["visit_games"] = "could not look whether a mod visit waits for a game (%s)" % vg["unread"]
            behind = [(g, (vg.get("games") or {})[_game_show(g.get("game"))]) for g in free
                      if _game_show(g.get("game")) in (vg.get("games") or {})]
            if behind and len(behind) == len(free):
                put("judge_waits_game" if judge else "waits_game", "%s and the free game goes first to a waiting mod "
                    "visit: %s" % (need, "; ".join("%s to %s" % (g.get("game"), w) for g, w in behind)))
                continue
            free = [g for g in free if g not in [b[0] for b in behind]]
            if not free:
                put("judge_waits_game" if judge else "waits_game", "%s and no game is free: %s" % (
                    need, "; ".join("%s (taken by a launch of this tick)" % g.get("game") if g.get("game") in games_taken
                                    else str(g.get("line") or g.get("game")) for g in games) or "no game on this machine"))
                continue
            game = free[0]["game"]
        ctake = False   # a chain take run: one Opus run judges a ticket at the chain limit (chain_take_brief_text)
        cword, grant, took = chain_gate(cfg, it, s, done, claimed)
        if cword != "under":
            if cword == "take":
                ctake, game = True, None    # boundary a-ticket-at-the-chain-stop-gets-one-take-run
            elif cword == "stop":
                spent_by = (s.get("cleared") or [{}])[-1].get("at")
                put("chain_stop", "its chain of causes already holds %s lane runs; %s is the most%s%s" % (
                    it.get("depth"), cfg.get("max_chain_depth", 2),
                    "; the clear of %s was spent by run %s" % (pac(spent_by), done[-1].get("unit"))
                    if spent_by and done else "",
                    "; its chain take run %s of %s left it at the limit" % (took.get("unit"), pac(took.get("at")))
                    if took else "; the chain take run on %s judged its chain" % it["chain_taken_above"]
                    if it.get("chain_taken_above") else ""))
                continue
        only = (cfg.get("archmagi_only_homes") or {}).get(it.get("home"))   # its tools are on Archmagi only
        if game:
            only = "its %s takes %s, a game of Archmagi" % ("judge" if judge else "live check", game)
        if ctake:   # its clear writes this lane's state.json, which lives on Archmagi
            only = "a chain take run clears the lane's state on Archmagi"
        cs = (climb_state(codex_items.get(iid), attempts=att, item=it)
              if climb_on else {"has_record": False, "pending": None, "tried": frozenset(), "tried_list": [], "conflict": None})
        if cs["has_record"]:
            climb_solo_ids.add(iid)
        if cs["conflict"]:
            put("climb_tried", cs["conflict"])
            continue
        routes = facts.get("router_routes")
        if cs["pending"] and cs["pending"]["provider"] != "claude" and routes is None:
            put("climb_waits", "climb named %s; the Claude lane does not start a %s route"
                % (cs["pending"]["key"], cs["pending"]["provider"]))
            continue
        rbundle = member_bundle.get(iid) if routes is not None else None
        hs0 = (facts.get("systems") or {}).get(iid)
        live_sys = hs0 is not None and hs0 in (facts.get("bundles_live") or {})
        if routes is not None and not live_sys and not (judge or game or repair or close_fix or take or ctake or solo
                                                        or offer):
            # router.binds: the lane grouped ready tickets into bundles first (ready_bundles) and asked the router
            # once per bundle. Every member of a bundle gets that bundle's one route.
            ask_id = rbundle["item"] if rbundle else iid
            rdec, rwhy = router_check(routes, ask_id)
            if rdec and ask_id not in routes:
                row["router_unplanned"] = rwhy      # the lane's own pauses first: the plan never offers an `off` row
            elif rdec == "router_send":
                if rbundle and iid != rbundle["item"]:
                    put("bundled", "joins the %s bundle of %s that %s leads this tick" % (
                        routes[ask_id]["provider"], rbundle.get("system") or "work", rbundle["item"]))
                    continue
                row["router_route"] = routes[ask_id]
                if rbundle and (len(rbundle["members"]) > 1 or rbundle.get("system")):
                    row["bundle"] = dict(
                        system=rbundle.get("system"),
                        members=list(rbundle["members"]),
                        needs=rbundle.get("needs") or "offline",
                        **({"provider_order": rbundle["provider_order"]} if rbundle.get("provider_order") else {}),
                    )
                put(rdec, rwhy)
                continue
            elif rdec:
                put(rdec, rwhy)
                continue
            else:
                row["router"] = rwhy
                row["router_route"] = routes[ask_id]
                if it.get("provider") not in (None, "claude") and not (rbundle and rbundle.get("provider_order") in (None, "claude")):
                    # defensive: never let a non-Claude ordered ticket start on Claude
                    put("ordered", SC.ordered_park(it).why)
                    continue
                if CL.picture_product(it):
                    import work_router as WR
                    res = WR.reservation_for({"picture": True, "art": True, "home": it.get("home")})
                    put("router_waits", "refused: Claude never starts a picture job (%s)" % (
                        WR.format_reservation(res) if res else "reserved to Codex"))
                    continue
        special_kind = (
            "list.chain_take" if ctake else
            "list.bundle_recovery" if (solo and not close_fix) else
            "list.close_fix" if close_fix else
            "list.judge" if judge else
            "list.lane_cause" if offer else
            "list.take" if (take and not dline) else
            "list.repair_check" if repair else
            "list.live_check" if game else None
        )
        if special_kind and (cfg.get("launch_providers") or (special_kind == "list.live_check" and cfg.get("in_game_provider"))):
            import gemini_lane as GL
            import launch_providers as LP
            import whole_jobs as WJ

            sprov = LP.resolve(special_kind, cfg=cfg)
            if sprov != LP.DEFAULT_PROVIDER:
                smodel = None
                if game:
                    if sprov != "gemini":
                        put("provider_waits", "%s needs %s and provider %s cannot drive the bridge; not falling back to Claude"
                            % (special_kind, game, sprov))
                        continue
                    smodel = GL.bridge_claude_model()
                    if not smodel:
                        put("provider_waits", "%s found no runnable claude- model in 'agy models'; not falling back to Claude"
                            % special_kind)
                        continue
                    pools = facts.get("agy_pools")
                    if pools is not None:
                        pwhy = GL.agy_bridge_pool_wait(pools, now, min_5h_pct=cfg.get("agy_bridge_min_5h_pct"))
                        if pwhy:
                            put("pool_wait", pwhy)
                            continue
                shost = WJ.ARCH if (only or game) else None
                row.update(whole_job=True, provider=sprov, model=smodel or sprov, cap=0,
                           **({"host": shost} if shost else {}))
                if ctake:
                    row.pop("judge", None)
                    row.update(run_n=len(done) + 1, kind="chain_take")
                    put("launch", "a chain take run (%s whole job on Archmagi): %s" % (sprov, special_kind))
                elif solo and not close_fix:
                    row.update(run_n=recovery["try"], handoff=recovery, kind=BUNDLE_RUN_ROUTES[recovery["route_row"]])
                    put("launch", "bundle recovery (%s whole job): %s" % (sprov, recovery["next_act"]))
                elif judge:
                    if game:
                        games_taken.add(game)
                    row.update(run_n=len(work) + 1, kind="judge", **({"game": game} if game else {}))
                    put("judge", "judge run %d (%s whole job): %s" % (
                        len(work) + 1, sprov, _one((it.get("route") or {}).get("ask"), 160)))
                elif offer:
                    row.update(run_n=len(work) + 1, kind="lane_cause", lane_cause=lc["ended"])
                    put("launch", "Work run %d (%s whole job): lane cause diagnosis" % (len(work) + 1, sprov))
                elif take:
                    row.update(run_n=len(work) + 1, kind="take", take=it.get("wait_reason") or "no reason given")
                    put("launch", "Work run %d, a take run (%s whole job)" % (len(work) + 1, sprov))
                else:
                    row.update(run_n=len(work) + 1)
                    if game:
                        games_taken.add(game)
                        row["game"] = game
                    if repair:
                        row["repair_check"] = repair
                    if close_fix:
                        repair_msg = LE.same_run_refusal(iid, close_fix)
                        row.update(kind="close_fix", close_fix=close_fix, close_cause=close_cause,
                                   close_episode=close_episode)
                        if close_handoff_rec:
                            row.update(close_handoff=close_handoff_rec, close_handoff_repair=close_handoff_repair)
                        if repair_msg:
                            row["close_repair"] = repair_msg
                    put("launch", "Work run %d (%s whole job via router.launch_providers[%s])" % (
                        len(work) + 1, sprov, special_kind))
                launches.append(iid)
                continue
        if facts.get("claude_lean") and not row.get("router") and not (cs["pending"] and cs["pending"]["provider"] == "claude"):
            keep = ("its %s takes %s, a live game" % ("judge" if judge else "live check", game) if game
                    else CL.claude_keeps(iid, it))
            if not keep:
                lean_hold(row, put, iid, it, s, st, now)
                continue
            row["claude_keeps"] = keep
        if claude_hold:
            put("off", claude_hold)
            continue
        if shape:
            pause = intake_pause(iid, it, facts.get("game_pause"))
            if pause:
                put("off", pause)
                continue
            row["intake"] = True
        if row.get("router_unplanned"):
            put("router_waits", row.pop("router_unplanned"))
            continue
        if kind and not (judge or offer or game or repair or close_fix or take or ctake or solo or cs["has_record"]):
            row["local_only"] = True    # launch_kinds: the kind bundle runs on Archmagi, so no host's room fits it
            if not account[0]:
                # the account gate, not a room gate: slots_full here read as startable beside a free Archmagi
                put("account_hold", account[1] or "the account gate holds launches")
                continue
            kind_ready[iid] = row
            put("kind_ready", "ready for a kind bundle")
            continue
        gated = dict(it, needs="archmagi (%s)" % only) if only else it
        if rbundle and rbundle.get("needs") and rbundle["needs"] != "offline" and not only:
            gated = dict(gated, needs=rbundle["needs"])
        if cfg.get("hosts"):
            row["host_no"] = host_refusals(cfg, gated)      # the page counts what SteveDesktop could take
        from work_router import workshop_host
        import reserve_work as RW

        # A reserve job spends one expiring account, so it starts only on the machine the plan gave it (that account
        # is live there). Host-first moved two to another account (2026-12-23, incident reserve-work:steven).
        pool_host = (row.get("router_route") or {}).get("machine") if RW.is_reserve(iid) else None
        if pool_host == "Archmagi":
            gated = dict(gated, needs="archmagi (its expiring account is live there)")
        host_cfg = cfg
        if pool_host and pool_host != "Archmagi":
            hmap = cfg.get("hosts") or {}
            host_cfg = dict(cfg, hosts={pool_host: hmap[pool_host]} if pool_host in hmap else {})
        exclude_host = recovery.get("exclude_host") if recovery else None
        host, hwhy = workshop_host("claude", host_cfg, facts, gated, placed,
                                   **({"exclude": exclude_host} if exclude_host else {}))
        if pool_host and (host or "Archmagi") != pool_host:
            put("router_waits", "reserve work waits for %s, where its expiring account is live: %s" % (
                _shown(pool_host), hwhy or "the lane placed it on %s" % _shown(host or "Archmagi")))
            continue
        if not host and exclude_host == "Archmagi":
            put("handoff_wait", "the work router found no alternate host: %s" % (hwhy or "none configured"))
            continue
        climb_prefix = ("climb route %s waits: " % cs["pending"]["key"]) if cs["pending"] else ""
        if not host and not account[0]:
            put("account_hold", climb_prefix + (account[1] or "the account gate holds launches"))
            continue
        hs = (facts.get("systems") or {}).get(iid)
        bk = bundle_keys.get(iid, hs) if routes is not None else hs
        if hold and hs in hold and not (judge or offer or game or repair or close_fix or take or ctake or solo or cs["has_record"]):
            put("bundle_hold", hold[hs])        # work_bundle.hold_systems: before the room gates, so it takes no slot
            continue
        if hs is not None and (bk in led or hs in (facts.get("bundles_live") or {})) and not (
                judge or offer or game or repair or close_fix or take or ctake or solo or cs["has_record"]):
            # a bundle is one run: a member of a bundle that leads this tick, or of a live bundle, takes no slot of its
            # own; work_bundle.group reads it bundled or bundle_live (a-bundle-takes-one-slot)
            put("launch", "joins the bundle of %s" % hs)
            launches.append(iid)
            continue
        # a host with room first (boundary a-ready-ticket-goes-to-a-host-with-room-first); Archmagi takes the rest
        arch = archmagi_room(cfg, facts, account=account, live_total=live_total, new=live_total - live0,
                             clone_exists=bool(it.get("clone_exists")), mod_path=it.get("mod_path"), host=host)
        ocnl, path_pass = arch["load_cnl"], arch["path_pass"]
        if ocnl:
            row["load_could_not_look"] = ocnl
        if arch["gate"] in ("machine_load", "slots_full"):
            put(arch["gate"], climb_prefix + arch["why"]
                + ("; nothing launches on this machine" if arch["gate"] == "machine_load" else "")
                + ("; no host has room: " + hwhy if cfg.get("hosts") and hwhy else ""))
            if arch["cnl"]:
                row["could_not_look"] = arch["cnl"]
            continue
        if arch["gate"] == "pool_full":
            put("pool_full", climb_prefix + arch["why"])
            continue
        climb_effort = None
        if cs["pending"] and cs["pending"]["provider"] == "claude" and not (judge or ctake or dline or solo or close_fix):
            model = cs["pending"]["model"]
            climb_effort = cs["pending"]["effort"]
            mwhy = "climb named %s (%s)" % (cs["pending"]["key"], _one(cs["pending"].get("why"), 160) or cs["pending"].get("step") or "climb")
            row["effort"] = climb_effort
            row["climb_route"] = cs["pending"]["key"]
        elif (row.get("router_route") and row["router_route"].get("provider") == "Claude"
              and row["router_route"].get("model")
              and not (judge or ctake or dline or solo or close_fix or shape or offer or take or look or repair)):
            rmodel, reffort, rerr = _validate_plan_model("claude", row["router_route"].get("model"),
                                                         row["router_route"].get("effort"))
            if rerr:
                print("list_dispatch: %s: %s" % (iid, rerr), file=sys.stderr)
                put("router_waits", "the router's plan named an unknown model or effort: %s" % rerr)
                continue
            model = rmodel
            climb_effort = reffort
            row["effort"] = reffort
            mwhy = "the router's plan named %s at %s effort" % (rmodel, reffort)
        elif solo and not ctake and not close_fix:
            model, mwhy = _role_model("builder"), recovery["next_act"]
            if recovery["route_row"] == "fix-unknown-pilot":
                import maturation_autonomy as MA
                model = MA.pilot_run_model(REPO, model)
        elif dline:
            model, mwhy = _role_model("builder"), "an open direct line: a known job one worker does on the short path"
        elif ctake:
            model, mwhy = _role_model("builder"), "judging whether a chain at its limit is a loop is a judgement"
        elif shape:
            model, mwhy = _role_model("builder"), "the worker gives the ticket its first outcome check"
        elif offer:
            model, mwhy = _role_model("builder"), "finding the cause of a lane stop is a diagnosis that no test proves"
        elif take:
            model, mwhy = _role_model("builder"), "taking a wait that named the Conductor under the Evidence-for-Ask rule is a judgement"
        elif judge:
            model, mwhy = _role_model("builder"), "a judge run is a judgement on work it did not make"
        elif look:
            model, mwhy = _role_model("builder"), "a second look is a judgement"
        elif repair:
            model, mwhy = _role_model("builder"), "the repair of a check that cannot look is a judgement"
        elif it.get("after_gemini"):    # codex_lane.after_gemini: Gemini's tries failed; Opus, never Sonnet
            model, mwhy = _role_model("builder"), it["after_gemini"]
        elif NMR.is_review(it):
            if not NMR.parse_title(it["title"])[0]:
                put("blind", "the machinery review ticket does not name its files and writer")
                continue
            model, mwhy = _role_model("builder"), "new pipeline machinery gets a blind Opus review"
        else:
            model, mwhy = pick_model(cfg, it.get("effect"))
        if not climb_effort and not row.get("effort"):
            import role_models as RM
            reff = RM.effort_override("fixer" if mwhy == FIXER_WHY else "builder", model)
            if reff:        # the role's effort, set in the store away from the table's level for its model
                climb_effort = reff
                row["effort"] = reff
        if cs["has_record"]:
            import effort as EF
            cand_eff = climb_effort or EF.level(model)
            cand_key = EF.route_key("claude", model, cand_eff)
            if cand_key and cand_key in cs["tried"]:
                row.pop("effort", None)
                row.pop("climb_route", None)
                put("climb_tried", "route %s is in routes_tried (%s); never starting a tried route again"
                    % (cand_key, ", ".join(cs["tried_list"])))
                continue
        if tail >= max_never:
            cand_fp = [model, climb_effort, row.get("climb_route"), it.get("events")]
            rep = _repeat_refusal(att, cand_fp)
            if rep:
                row.pop("effort", None)
                row.pop("climb_route", None)
                stop("the same launch refusal came twice for the same input and is not sent a third time: %s"
                     % _one(rep, 240),
                     "repair the cause the refusal names, change the ticket or route, or `list_dispatch.py clear %s --why ...`"
                     % iid, reason="launch-failed", unit=att[-1].get("unit"))
                continue
        cap = _setting(cfg, "%s_cap_usd" % model)   # a partial cfg keeps the shipped cap
        if cap is None and (cs["pending"] or row.get("router_route")):
            import effort as EF
            mtier = EF.tier(model)
            if mtier:
                cap = _setting(cfg, "%s_cap_usd" % mtier)
            if cap is None:
                cap = _setting(cfg, "opus_cap_usd")
        if solo and recovery["route_row"] == "fix-unknown-pilot" and cap is None:
            cap = _setting(cfg, "opus_cap_usd")
        if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
            put("no_cap", "list_dispatch.json has no positive %s_cap_usd; nothing launches without a cap" % model)
            continue
        if host:
            placed[host] = placed.get(host, 0) + 1
            row["host"] = host
        else:
            live_total += 1
        if hs is not None and not (judge or offer or game or repair or close_fix or take or ctake or dline or solo or cs["has_record"]):
            led.add(bk)     # its other ready tickets join this run, as work_bundle.group groups them
        if ctake:
            row.pop("judge", None)      # the take run judges the chain, not the routed ask
            row.update(model=model, cap=cap, run_n=len(done) + 1, kind="chain_take")
            put("launch", "a chain take run: %s (%s); its chain of causes already holds %s lane runs (%s is the most) "
                          "and no take run has judged it" % (model, mwhy, it.get("depth"), cfg.get("max_chain_depth", 2)))
        elif solo and not close_fix:
            row.update(model=model, cap=cap, run_n=recovery["try"], handoff=recovery,
                       kind=BUNDLE_RUN_ROUTES[recovery["route_row"]])
            put("launch", mwhy)
        elif dline:
            row.update(model=model, cap=cap, run_n=1, kind="direct")
            put("launch", "an open direct line: one short-path run, %s (%s); that run holds it to its end" % (model, mwhy))
        elif judge:
            if game:
                games_taken.add(game)
            row.update(model=model, cap=cap, run_n=len(work) + 1, kind="judge", **({"game": game} if game else {}))
            put("judge", "judge run %d: %s (%s); the ask: %s%s" % (
                len(work) + 1, model, mwhy, _one((it.get("route") or {}).get("ask"), 160),
                "; it takes %s for its captures" % game if game else ""))
        elif offer:
            row.update(model=model, cap=cap, run_n=len(work) + 1, kind="lane_cause", lane_cause=lc["ended"])
            put("launch", "Work run %d: %s (%s); its lane cause ended in %d incidents and no Work run is on it since the "
                          "latest (%s)" % (len(work) + 1, model, mwhy, len(lc["ended"]), _one(it.get("blocked_reason"), 100)))
        elif take:
            row.update(model=model, cap=cap, run_n=len(work) + 1, kind="take", take=it.get("wait_reason") or "no reason given")
            put("launch", "Work run %d, a take run: %s (%s); its wait to %s named the Conductor: %s" % (
                len(work) + 1, model, mwhy, pac(cwu), _one(it.get("wait_reason"), 160)))
        elif shape:
            row.update(model=model, cap=cap, run_n=len(work) + 1, kind="work")
            if it.get("block_stale"):
                row["stale_block"] = it["block_stale"]
            put("launch", "Work run %d begins with intake: %s (%s); %s" % (
                len(work) + 1, model, mwhy, it.get("shape_why") or "no outcome check"))
        else:
            row.update(model=model, cap=cap, run_n=len(work) + 1)
            if look:
                row["look"] = it.get("wait_reason") or "no reason given"
            if it.get("blocked") and it.get("block_stale"):
                row["stale_block"] = it["block_stale"]
            if game:
                games_taken.add(game)
                row["game"] = game      # brief_text tells the run to claim it; work_bundle.group keeps it its own run
            if repair:
                row["repair_check"] = repair    # brief_text: repair the check first; work_bundle.group: its own run
            if close_fix:
                repair_msg = LE.same_run_refusal(iid, close_fix)
                row.update(kind="close_fix", close_fix=close_fix, close_cause=close_cause,
                           close_episode=close_episode)  # brief_text: the refusal; group: its own run
                if close_handoff_rec:
                    row.update(close_handoff=close_handoff_rec, close_handoff_repair=close_handoff_repair)
                if repair_msg:
                    row["close_repair"] = repair_msg
            put("launch", "Work run %d%s%s: %s (%s); %s" % (
                len(work) + 1, ", a second look (its wait to %s passed)" % pac(wu) if look else "",
                ", past a stale block" if row.get("stale_block") else "", model, mwhy,
                "its live check cannot look until a game runs what it reads (%s); it takes %s"
                % (_one(it.get("out"), 120), game) if game else
                "its check could not look on %d ticks in a row (%s); the run repairs the check" % (
                    repair, _one(it.get("out"), 120)) if repair else
                "the check holds, `rimflow close` refused (%s), and the closing run has already ended; one cold "
                "close-fix fallback run does the repair that the refusal names" % _one(
                    close_fix, 200) if close_fix else "the check fails: %s" % _one(it.get("out"), 120)))
        if grant:
            row["chain_grant"] = grant.get("at")
            row["why"] = "%s; past the chain stop (depth %s) by the clear of %s: %s" % (
                row.get("why", ""), it.get("depth"), pac(grant.get("at")), _one(grant.get("why"), 160))
        if host:
            row["why"] = "%s; on %s: the host goes first and has room" % (row.get("why", ""), _shown(host))
        elif hwhy:
            row["why"] = "%s; on Archmagi: %s" % (row.get("why", ""), hwhy)
        if ocnl:
            row["why"] = "%s; machine load: could not look (%s)" % (row.get("why", ""), ocnl)
        if path_pass:
            row["path_pass"] = path_pass
            row["why"] = "%s; %s" % (row.get("why", ""), path_pass)
        launches.append(iid)
    if facts.get("systems") is not None:     # work_bundle.py: one bundle per system, the first launch row leads it
        import work_bundle as WB
        systems_for_group = ({k: v for k, v in facts["systems"].items() if k not in climb_solo_ids}
                             if climb_solo_ids else facts["systems"])
        if routes_all is not None and bundle_keys:
            join_in = {j: s for j, s in (facts.get("join") or {}).items()
                       if j in bundle_keys and j not in climb_solo_ids and not any(
                           r.get("decision") == "router_send" and j in ((r.get("bundle") or {}).get("members") or ())
                           for r in rows)}
            rows, launches = WB.group(rows, launches, systems_for_group, facts.get("bundles_live") or {}, join_in,
                                      group_key=bundle_keys)
        else:
            join_plain = ({j: s for j, s in (facts.get("join") or {}).items() if j not in climb_solo_ids}
                          if climb_solo_ids and facts.get("join") else facts.get("join"))
            rows, launches = WB.group(rows, launches, systems_for_group, facts.get("bundles_live") or {}, join_plain)
    if kind_ready or facts.get("onboard") is not None:
        # Both routes take a slot only once per bundle.
        room_st = {"live_total": live_total}

        def room(home=None, *, local_only=False, clone_exists=False):
            """-> (host, None) | ("", None) for Archmagi | (None, why): the room a launch row takes, through its gates.
            A home of cfg archmagi_only_homes needs Archmagi's own tools, and a home with a member that needs more
            than offline (its `needs`: a deploy, the game, a harvest) needs Archmagi's games, so neither takes a host."""
            if not cfg.get("enabled"):
                return None, "list_dispatch.json has enabled: false"
            if paused:
                return None, paused
            if claude_hold:
                return None, claude_hold
            ticket_home = home.removeprefix("art:") if home else None
            only = (cfg.get("archmagi_only_homes") or {}).get(ticket_home)
            needs = (((facts.get("onboard") or {}).get("homes") or {}).get(home) or {}).get("needs") or {}
            if not only and needs:
                only = "; ".join("%s needs %s" % kv for kv in sorted(needs.items()))
            # The remote bundle door re-sorts by home and cannot carry a cross-home plan.
            host, hwhy = (None, "the kind bundle runs on Archmagi") if local_only else host_first(
                cfg, facts.get("hosts"), placed,
                {"home": home, "needs": "archmagi (%s)" % only if only else "offline"})
            if host:
                placed[host] = placed.get(host, 0) + 1
                return host, None
            arch = archmagi_room(cfg, facts, account=account, live_total=room_st["live_total"],
                                 new=room_st["live_total"] - live0, clone_exists=clone_exists)
            if arch["gate"] in ("machine_load", "slots_full"):
                return None, arch["why"] + (("; no host has room: " + hwhy) if hwhy else "")
            if arch["gate"]:
                return None, arch["why"]
            room_st["live_total"] += 1
            return "", None
        if kind_ready:
            launch_kinds(cfg, sti, now, items, kind_ready, launches, room)
        if facts.get("onboard") is not None and facts.get("claude_lean"):
            # codex_lane.MOD_BUILDS_ONLY: an onboarding Work bundle is an Opus run on old list tickets
            rows.append({"item": "-onboard", "decision": "gemini_waits",
                         "why": "%s old tickets by home start no Opus Work bundle and join none while the switch %s "
                                "is on" % (CL.LEAN_HEAD, CL.MOD_BUILDS_ONLY)})
        elif facts.get("onboard") is not None:
            rows, launches = onboard_step(cfg, rows, launches, facts["onboard"],
                                          facts.get("bundles_live") or {}, room, router_routes=facts.get("router_routes"))
    return rows, launches




def launch_kinds(cfg, state, now, items, ready, launches, room):
    """Assign one local slot per capped bundle of tickets that passed the Work gates."""
    import kind_bundles as KB

    settings = cfg.get("kind_bundles")
    if settings is None:
        settings = _shipped()["kind_bundles"]
    try:
        packed = KB.pack([(iid, items[iid]["kind_bundle"]) for iid in ready], settings)
        hold_s = KB.threshold(settings, "hold_hours") * 3600
    except ValueError as e:
        for row in ready.values():
            row.update(decision="blind", why=str(e), could_not_look=str(e))
        return
    bmodel = _role_model("builder")     # a bundle's run is the builder role's (./pipe model builder)
    cap = _setting(cfg, "%s_cap_usd" % bmodel)
    for kind, members in packed:
        lead = members[0]
        system = KB.system(kind, lead)
        full = KB.threshold(settings, KB.LIMITS.get(kind, "N_T3"))
        since = min((state.get(i) or {}).get("ready_at", now) for i in members)
        wait = since + hold_s
        if hold_s and len(members) < full and now < wait and not any(items[i].get("urgent") for i in members):
            for iid in members:
                ready[iid].update(decision="bundle_hold", hold_until=wait,
                                  why="holds for more %s tickets until %s" % (kind, pac(wait)))
            continue
        if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
            for iid in members:
                ready[iid].update(decision="no_cap", why="the Opus spend cap must be positive")
            continue
        host, why = room(local_only=True, clone_exists=items[lead].get("clone_exists"))
        if host is None:
            for iid in members:
                ready[iid].update(decision="slots_full", why=why)
            continue
        ready[lead].update(decision="launch", model=bmodel, cap=cap, kind="work",
                           bundle={"system": system, "members": members, "kind": kind,
                                   "offline": kind.startswith("T")},
                           why="%s bundle of %d ready ticket(s)" % (kind, len(members)))
        launches.append(lead)
        for iid in members[1:]:
            ready[iid].update(decision="bundled", why="joins the %s bundle led by %s" % (kind, lead))



def onboard_step(cfg, rows, launches, ob, live, room, router_routes=None):
    """Add eligible old tickets to their home's work bundle, or start that bundle with the old tickets.
    Eligibility and room are the existing old-home rules. The launch uses the ordinary work brief.
    The -onboard row records which old tickets could enter and which still wait."""
    import work_bundle as WB
    if ob.get("could_not_look"):
        why = "could not look at the old tickets by home (%s); they wait" % ob["could_not_look"]
        rows.append({"item": "-onboard", "decision": "blind", "why": why, "could_not_look": why})
        return rows, launches
    classes = cfg.get("onboard_classes")
    if classes is None:
        classes = _shipped().get("onboard_classes") or {}
    homes = ob.get("homes") or {}
    # A ticket whose own row is any hold (a live run, a lease, system_wait, chain_stop, blind ...) or launches it as work joins
    # no onboarding run: two rows under one id made execute() take the `live` row as a launch (KeyError 'model' on
    # every tick, 2026-11-26 01:10 PST). It is left out with its row's reason.
    held = {r["item"]: "%s: %s" % (r["decision"], _one(r.get("why"), 200)) for r in rows
            if r.get("decision") not in ("bundled", "launch") or r["item"] in launches}
    homes = {
        s: dict(h, members=[i for i in h.get("members", ()) if i not in held],
                left_out={**(h.get("left_out") or {}),
                          **{i: "its own row holds it (%s)" % held[i]
                             for i in h.get("members", ()) if i in held}})
        for s, h in homes.items()
    }
    go, no = WB.onboard_pick(homes, live, classes)
    bmodel = _role_model("builder")     # a bundle's run is the builder role's (./pipe model builder)
    cap = _setting(cfg, "%s_cap_usd" % bmodel)
    leads = {r["bundle"]["system"]: r for r in rows if r.get("bundle") and r["item"] in launches}
    started = []
    # A home with a lead already has room. Attach its old tickets before taking any new slots.
    for s in sorted(go, key=lambda s: s not in leads):
        mem = list(homes[s]["members"])
        if s in leads:
            lead = leads[s]
            b = lead["bundle"]
            if b.get("host"):
                local = homes[s].get("needs") or {}
                homes[s].setdefault("left_out", {}).update(
                    {i: "this member needs %s on Archmagi" % local[i] for i in mem if i in local})
                mem = [i for i in mem if i not in local]
            b["members"] += [i for i in mem if i not in b["members"]]
            lead["why"] = "%s; the same run takes %d old ticket(s) of %s" % (lead.get("why", ""), len(mem), s)
        else:
            if router_routes is not None:
                no[s] = "the router owns starts; this old home has no Claude lead this tick"
                continue
            host, why = room(s)
            if host is None:
                no[s] = "no room: %s" % why
                continue
            lead = {"item": mem[0], "decision": "launch", "kind": "work", "model": bmodel, "cap": cap, "run_n": 1,
                    "bundle": dict({"system": s, "members": mem}, **({"host": host} if host else {})),
                    "why": "Work bundle of %s: %d old ticket(s); on %s" % (s, len(mem), _shown(host or "Archmagi"))}
            if host:
                lead["host"] = host
            rows.append(lead)
            launches.append(lead["item"])
        started.append({"system": s, "lead": lead["item"], "members": list(lead["bundle"]["members"]),
                        "host": lead["bundle"].get("host")})
    left = {s: dict(h["left_out"]) for s, h in homes.items() if h.get("left_out")}
    head = "; ".join("%s (%d member(s), led by %s%s)" % (x["system"], len(x["members"]), x["lead"],
                                                       ", on %s" % _shown(x["host"]) if x["host"] else "") for x in started)
    nots = "; ".join("%s: %s" % kv for kv in list(no.items())[:6])
    rows.append({"item": "-onboard", "decision": "onboard",
                 "why": "Work bundles taking old tickets: %s | not started: %d home(s)%s" % (
                     head or "none", len(no), (" (" + nots + ("; ..." if len(no) > 6 else "") + ")") if no else ""),
                 "onboard": {"started": started, "not_started": no, "left_out": left,
                             "no_system": ob.get("no_system") or {}}})
    return rows, launches


# ---- what is true now -----------------------------------------------------------------------------------------------

def _mods():
    out = []
    try:
        import control as C
        out += C.known_mods()
    except Exception:  # noqa: BLE001 - no mod list: the hold file below still names the held ones
        pass
    try:
        import mod_owner_hold as MOH
        out += [m for m in MOH.load() if m not in out]
    except Exception:  # noqa: BLE001
        pass
    return sorted(set(out), key=lambda m: (-len(m), m))


def _held(mod, ordered_fix=None):
    if not mod:
        return None
    import mod_owner_hold as MOH
    h = MOH.held(mod)
    if not h:
        return None
    # Control decides each mentioned mod too, including a secondary destination of the ticket.
    if ordered_fix and h.get("control") and not h.get("unreadable"):
        import control as C
        rows = [r for r in C.switches() if r["scope"] == "mod:" + C.key(mod)]
        if rows and all(C.ordered_fix_passes(r, {"mod": mod, "ordered_fix": ordered_fix}) for r in rows):
            return None
    if h.get("control") or h.get("unreadable"):
        return "%s: %s" % (mod, MOH.status(h))
    return "HELD BY OWNER: %s (%s): %s (lift: %s)" % (
        mod, h.get("date") or "-", _one(h.get("said"), 120), MOH.LIFT % mod)


def held_work(item, mods, items_dir, ordered_fix=None):
    import mod_work
    from list_home import is_art_work

    reading = mod_work.hold_reading(item, mods, items_dir)
    destinations = dict.fromkeys((reading["mod"], *reading["names"]))
    if is_art_work(getattr(item, "home", None)):
        import control as C

        # Read explicit pipe stops even when an owner hold on the same mod masks them in mod_owner_hold.load().
        scopes = {"mod:" + C.key(mod) for mod in destinations if mod}
        if scopes:
            for switch in C.switches():
                if switch["layer"] == "control" and switch["scope"] in scopes:
                    if ordered_fix and C.ordered_fix_passes(switch, {"mods": list(destinations), "ordered_fix": ordered_fix}):
                        continue
                    return C.describe(switch)
    else:
        for mod in destinations:
            why = _held(mod, ordered_fix=ordered_fix) if ordered_fix else _held(mod)
            if why:
                return why
    return reading["unreadable"]


def readiness_texts(root=None):
    """-> {mod: the text of its newest readiness list} for each advancing mod (maturation_dispatch.json `advancing`) that
    the owner does not hold, in any of its forms (pipe_off_end.newest_readiness, the one owner of a mod's list). Raises
    when a list cannot be read (work_bundle.urgent_why then reads none: the ticket waits at most the hold time)."""
    import control as C
    import pipe_off_end as POE
    root = root or POE.CONCEPTS
    out = {}
    mods = [m for m in C.known_mods(advancing_only=True) if not _held(m)]
    lists = [POE.readiness_files(m, root) for m in mods]
    POE.prime_git_times([p for files in lists if len(files) > 1 for p in files])     # one git read for every mod
    for mod in mods:
        newest = POE.newest_readiness(mod, root)
        if newest:
            with open(newest, encoding="utf-8") as f:
                out[mod] = f.read()
    return out


PAUSE_KEY = "code_review_pause"
PAUSE_PREFIX = "code review is paused: "


def _file_pause_setting(path):
    with open(settings_path(path), encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        raise ValueError("%s holds %s, not an object" % (os.path.basename(CFG_PATH), type(raw).__name__))
    s = raw.get(PAUSE_KEY)
    if s is None:
        return None
    if not isinstance(s, dict) or not isinstance(s.get("on"), bool):
        raise ValueError("%s needs an object with a true/false `on`" % PAUSE_KEY)
    pats = s.get("id_patterns")
    if s["on"] and (not isinstance(pats, list) or not all(isinstance(p, str) for p in pats)):
        raise ValueError("%s.id_patterns must be a list of regexes" % PAUSE_KEY)
    for p in pats or []:
        re.compile(p)
    return s


def _pause_setting(path=None):
    """-> the code review pause: from the control store for the default path (with id_patterns from list_dispatch.json),
    or from an explicit test file path. Raises when unreadable or malformed: a pause that cannot be read is never off."""
    explicit = _override_cfg_path(path)
    if explicit is not None:
        return _file_pause_setting(explicit)
    S = _store_settings()
    snap = S.read_snapshot(("ticket_lane.code_review_pause.on", "ticket_lane.code_review_pause.reason",
                            "ticket_lane.code_review_pause.since", "ticket_lane.code_review_pause.until"))
    on = snap["ticket_lane.code_review_pause.on"]
    reason = snap["ticket_lane.code_review_pause.reason"]
    since = snap["ticket_lane.code_review_pause.since"]
    until = snap["ticket_lane.code_review_pause.until"]
    with open(settings_path(_DEFAULT_CFG_PATH), encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        raise ValueError("%s holds %s, not an object" % (os.path.basename(_DEFAULT_CFG_PATH), type(raw).__name__))
    pats = (raw.get(PAUSE_KEY) or {}).get("id_patterns")
    if on and (not isinstance(pats, list) or not all(isinstance(p, str) for p in pats)):
        raise ValueError("%s.id_patterns must be a list of regexes" % PAUSE_KEY)
    for p in pats or []:
        re.compile(p)
    out = {"on": on, "reason": reason, "id_patterns": pats or []}
    if since:
        out["since"] = since
    if until:
        out["until"] = until
    return out


def _pause_cnl(e):
    return "could not look whether code review is paused: %s (%s: %s)" % (
        os.path.basename(CFG_PATH), type(e).__name__, _one(e, 200))


class KindUnread(ValueError):
    """The kind and title of a ticket could not be read."""


REVIEW_BRIEF = "roles/code_review.md"
REVIEW_WORDS = re.compile(r"\b(fresh\s+read(er)?|full-file\s+(read|review)|code\s+review)\b", re.I)


def review_reading(iid, facts, patterns):
    """-> why the ticket is a code review ticket, or None when it is not. Pure; could not look is never "not a review".
    The pause holds a review by what it is, not only by its name (item
    RIMMANDRAKE_PAUSE_REVIEWS_BY_KIND_HAND_NAMED_READER_RAN: a hand-named fresh read ran during the pause): its id matches a pattern; its title carries the prefix of the filer of a fresh read or of a blind
    machinery review, or its check runs that filer's check; its title or check names the code review brief; or its kind
    is review and its title says a fresh read, a full-file read or a code review. Raises KindUnread when `facts` holds
    neither its kind nor its title."""
    if any(re.search(p, iid) for p in patterns):
        return "its id matches a review pattern"
    if not isinstance(facts, dict) or ("kind" not in facts and "title" not in facts):
        raise KindUnread("the kind and title of %s could not be read" % iid)
    import fresh_reader as FR
    import new_machinery_review as NMR
    title, check, kind = str(facts.get("title") or ""), str(facts.get("effect") or ""), str(facts.get("kind") or "")
    if title.startswith((FR.PREFIX, NMR.PREFIX)):
        return "its title is a review filer's"
    if re.search(r"(^|[\s/])(fresh_reader\.py holds|new_machinery_review\.py)\b", check):
        return "its check is a review filer's"
    if REVIEW_BRIEF in title or REVIEW_BRIEF in check:
        return "it names the code review brief"
    if kind.lower() == "review" and REVIEW_WORDS.search(title):
        return "its kind is review and its title says a code review"
    return None


def _pause_value(pauses, key, reader):
    """Share one pause reading, including a failed read, within one gather only."""
    if pauses is None:
        return reader()
    if key not in pauses:
        try:
            value = reader()
            if key == "review" and value:
                value = dict(value, id_patterns=[re.compile(p) for p in value.get("id_patterns") or []])
            pauses[key] = value
        except Exception as e:
            pauses[key] = e
    value = pauses[key]
    if isinstance(value, Exception):
        raise value
    return value


def _paused_class(iid, facts=None, pauses=None):
    """-> (why the ticket is held by the code review pause or None, could-not-look text or None). The pause holds a
    code review ticket (`review_reading`) while `on` is true (his order of 2026-11-27: the pipeline works before
    hardening). facts: the ticket's kind, title and check (`work_of`). No run is stopped, and nothing is refused at
    filing."""
    try:
        s = _pause_value(pauses, "review", _pause_setting)
        if not s or not s["on"]:
            return None, None
        if review_reading(iid, facts, s["id_patterns"]):
            return PAUSE_PREFIX + (str(s.get("reason") or "no reason written")), None
    except KindUnread as e:
        return None, "could not look whether this is a code review ticket while code review is paused: %s" % e
    except Exception as e:  # noqa: BLE001 - could not look is never "the pause is off"
        return None, _pause_cnl(e)
    return None, None


def pause_reading(items, pauses=None):
    """-> the pause as the reading says it: {"on", "reason", "held"} (held: the lane's tickets that it holds), or
    {"could_not_look": text}."""
    try:
        s = _pause_value(pauses, "review", _pause_setting)
    except Exception as e:  # noqa: BLE001
        return {"could_not_look": _pause_cnl(e)}
    if not s or not s["on"]:
        return {"on": False, "reason": (s or {}).get("reason"), "held": 0}
    return {"on": True, "reason": s.get("reason"),
            "held": sum(1 for d in (items or {}).values() if str((d or {}).get("off") or "").startswith(PAUSE_PREFIX))}


CLAUDE_PAUSE_KEY = "claude_pause"


def claude_pause_reason(cfg):
    """Return the reason Claude starts wait, or None when this pause is off."""
    pause = cfg.get(CLAUDE_PAUSE_KEY, {"on": False})
    if not isinstance(pause, dict) or not isinstance(pause.get("on"), bool):
        return "Claude start pause: UNMEASURED (claude_pause needs a boolean `on`); Claude starts wait"
    if not pause["on"]:
        return None
    until = "; until %s" % pause["until"] if pause.get("until") else ""
    return "Claude start pause: on (%s%s)" % (pause.get("reason") or "no reason written", until)


GAME_PAUSE_KEY = "game_work_pause"
GAME_PAUSE_PREFIX = "game work is paused: "
GAME_LIFT = ('python3 src/RimMandrake/rimflow/list_dispatch.py pause game off --why "..." (the owner or the Conductor '
             'window); it is written in the control store and binds at once')


def _file_game_pause_setting(path):
    with open(settings_path(path), encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        raise ValueError("%s holds %s, not an object" % (os.path.basename(CFG_PATH), type(raw).__name__))
    s = raw.get(GAME_PAUSE_KEY)
    if s is None:
        return None
    if not isinstance(s, dict) or not isinstance(s.get("on"), bool):
        raise ValueError("%s needs an object with a true/false `on`" % GAME_PAUSE_KEY)
    am = s.get("advancing_mods")
    if not isinstance(am, list) or not all(isinstance(m, str) and m for m in am):
        raise ValueError("%s.advancing_mods must be a list of mod folder names" % GAME_PAUSE_KEY)
    return s


def _game_pause_setting(path=None):
    """-> the game work pause: from the control store for the default path, or from an explicit test file path.
    Reads advancing_mods from the one advancing list (`mod_pipeline.advancing`, in `pipe queue` order and membership).
    Raises when unreadable or malformed: a pause that cannot be read is never off."""
    explicit = _override_cfg_path(path)
    if explicit is not None:
        return _file_game_pause_setting(explicit)
    S = _store_settings()
    snap, am = S.read_snapshot_and_advancing(("ticket_lane.game_work_pause.on",
                                              "ticket_lane.game_work_pause.reason",
                                              "ticket_lane.game_work_pause.since"))
    on = snap["ticket_lane.game_work_pause.on"]
    reason = snap["ticket_lane.game_work_pause.reason"]
    since = snap["ticket_lane.game_work_pause.since"]
    out = {"on": on, "reason": reason, "advancing_mods": am}
    if since:
        out["since"] = since
    return out


def work_of(x, mw, *, intake=False):
    """-> the facts `game_work` reads of one ledger item `x`: its own home, whether it holds a live promise (or its
    promise broke), and its mod reading `mw` (a mod_work.of dict, or a function that makes one when it is needed)."""
    h = getattr(x, "home", None)
    return {"home": h.get("home") if isinstance(h, dict) else None,
            "group": h.get("group") if isinstance(h, dict) else None,
            "live": bool(getattr(x, "live", None) or getattr(x, "live_broken", None)), "mod_work": mw,
            "kind": getattr(x, "kind", None), "title": getattr(x, "title", None), "effect": getattr(x, "effect", None),
            "intake": intake}


def game_work(iid, work, advancing):
    """-> (is game work, why). Pure. Art work, an Ops alarm item (OPS_*), a live promise item, a pipeline: or machine:
    home and the work of an advancing mod are not game work; a game: home is; else a ticket that mod_work reads as one mod's work, or
    that names a mod's files (`names`), or whose title opens with one mod's heading (`heading`, a ticket with no home:
    design/specs/2026-12-02-noon-holds-off/boundary.md), or whose nearest homed ancestor has a mod:/fix: home (`parent`,
    a ticket with no home and no mod evidence of its own), is game work when that mod is not in `advancing`; such an
    ancestor's game: home makes it game work. Raises
    ValueError when the mod reading could not be made: could not look is never "not game work"."""
    from list_home import is_art_work

    if is_art_work(work):
        return False, "its ledger home group is art"
    home = str(work.get("home") or "")
    if str(iid).startswith("OPS_"):
        return False, "an Ops alarm item"
    if work.get("live"):
        return False, "a live promise item"
    if home.startswith(("pipeline:", "machine:")):
        return False, "its home is %s" % home
    if home.startswith("game:"):
        return True, "its home is %s" % home
    if home.startswith("fix:"):
        fmod = home.partition(":")[2]
        if fmod and fmod not in advancing:
            return True, "its home is %s, not an advancing mod (advancing: %s)" % (
                home, ", ".join(advancing) or "none")
        if fmod:
            return False, "its home is %s (an advancing mod)" % home
    mw = work.get("mod_work")
    mods = work_mods(iid, work)
    heading = list(mw.get("heading") or []) if home in ("", "unplaced") else []
    par = (mw.get("parent") or {}) if home in ("", "unplaced") else {}
    if str(par.get("home") or "").startswith("game:"):
        return True, "it has no home and its parent %s has home %s" % (par.get("id"), par["home"])
    other = [m for m in mods if m not in advancing]
    if other:
        return True, "%s %s, not an advancing mod (advancing: %s)" % (
            "it is the work of" if mw.get("mod") in other else "its title heading names" if set(other) <= set(heading)
            else ("it has no home and its parent %s has home %s: the work of" % (par.get("id"), par.get("home")))
            if set(other) <= set(par.get("mods") or []) else "it names the files of",
            ", ".join(other), ", ".join(advancing) or "none")
    return False, ("it is the work of an advancing mod (%s)" % ", ".join(mods)) if mods else "it names no mod's files"


def work_mods(iid, work):
    """-> the mods whose game work a ticket is, whatever the advancing list (sorted): [] for art work, an Ops alarm item,
    a live promise item, a pipeline:, machine: or game: home (a game: home names no one mod); a fix:<Mod> home's mod;
    else mod_work's mod, the mods whose files it names and, with no home, its title heading's mod or its parent's mod
    (mod_work.of `parent`). Pure. game_work and a
    hand launch (detached_helper.hand_game_mods) read it. Raises ValueError when the mod reading could not be made."""
    from list_home import is_art_work

    home = str(work.get("home") or "")
    if (is_art_work(work) or str(iid).startswith("OPS_") or work.get("live")
            or home.startswith(("pipeline:", "machine:", "game:"))):
        return []
    if home.startswith("fix:") and home.partition(":")[2]:
        return [home.partition(":")[2]]
    mw = work.get("mod_work")
    if not isinstance(mw, dict) or mw.get("unreadable"):
        raise ValueError("its mod reading could not be made (%s)" % (
            mw.get("unreadable") if isinstance(mw, dict) else "no mod reading was given"))
    heading = list(mw.get("heading") or []) if home in ("", "unplaced") else []
    parent = list((mw.get("parent") or {}).get("mods") or []) if home in ("", "unplaced") else []
    return sorted(set(([mw["mod"]] if mw.get("mod") else []) + list(mw.get("names") or []) + heading + parent))


def _game_paused(iid, work, pauses=None):
    """-> (why the game work pause holds the ticket or None, could-not-look text or None). The setting is not read for
    a ticket that is never game work (art, an Ops alarm, a live promise, a pipeline: or machine: home), so a setting that
    cannot be read holds no pipeline repair. work: work_of's dict, or None when the caller read no facts."""
    from list_home import is_art_work

    w = work or {}
    if (is_art_work(w) or str(iid).startswith("OPS_") or w.get("live")
            or str(w.get("home") or "").startswith(("pipeline:", "machine:"))):
        return None, None
    try:
        s = _pause_value(pauses, "game", _game_pause_setting)
    except Exception as e:  # noqa: BLE001 - could not look is never "the pause is off"
        return None, "could not look whether game work is paused: %s (%s: %s)" % (
            os.path.basename(CFG_PATH), type(e).__name__, _one(e, 200))
    if not s or not s["on"]:
        return None, None
    try:
        if work is None:
            raise ValueError("its home and mod reading were not read")
        mw = w.get("mod_work")
        game, why = game_work(iid, dict(w, mod_work=mw() if callable(mw) else mw), s["advancing_mods"])
    except Exception as e:  # noqa: BLE001 - a ticket the pause cannot class is held, and says so
        return None, "could not look whether it is game work, so the game work pause holds it: %s: %s" % (
            type(e).__name__, _one(e, 200))
    if not game:
        return None, None
    return "%s%s; %s; lift: %s" % (GAME_PAUSE_PREFIX, s.get("reason") or "no reason written", why, GAME_LIFT), None


def intake_pause(iid, it, gp):
    """Under the standing one-mod rule, a homeless ticket with no check is held only when game_work classes it as game
    work (or unreadable), never blindly parked waiting for a pause that will not lift
    (design/specs/2026-12-02-noon-holds-off/boundary.md)."""
    from list_home import is_art_work

    gp = gp or {}
    home = str(it.get("home") or "")
    if (is_art_work(it) or iid.startswith("OPS_") or it.get("live_promise") or it.get("live")
            or home.startswith(("pipeline:", "machine:"))):
        return None
    if gp.get("could_not_look"):
        return gp["could_not_look"]
    if not gp.get("on"):
        return None
    mw = it.get("mod_work")
    try:
        work = dict(it, live=bool(it.get("live") or it.get("live_promise")),
                    mod_work=mw() if callable(mw) else mw)
        game, why = game_work(iid, work, gp.get("advancing_mods") or [])
    except Exception as e:  # noqa: BLE001 - could not look is never "not game work"
        return "could not look whether it is game work, so the game work pause holds it: %s: %s" % (
            type(e).__name__, _one(e, 200))
    if not game:
        return None
    return "%s%s; %s; lift: %s" % (GAME_PAUSE_PREFIX, gp.get("reason") or "no reason written", why, GAME_LIFT)


def game_pause_reading(items, pauses=None):
    """-> the game work pause as the reading says it: {"on", "reason", "advancing_mods", "held"} (held: the lane's rows
    that it holds), or {"could_not_look": text}."""
    try:
        s = _pause_value(pauses, "game", _game_pause_setting)
    except Exception as e:  # noqa: BLE001
        return {"could_not_look": "could not look whether game work is paused: %s (%s: %s)" % (
            os.path.basename(CFG_PATH), type(e).__name__, _one(e, 200))}
    if not s or not s["on"]:
        return {"on": False, "reason": (s or {}).get("reason"), "advancing_mods": (s or {}).get("advancing_mods"),
                "held": 0}
    return {"on": True, "reason": s.get("reason"), "advancing_mods": s.get("advancing_mods"),
            "held": sum(1 for d in (items or {}).values()
                        if str((d or {}).get("off") or "").startswith(GAME_PAUSE_PREFIX))}


def _off(iid, mod, work=None, families=None, pauses=None, *, provider=None, model=None, ordered_fix=None):
    """-> (why it is off or None, could-not-look text or None). work: work_of's facts of the ticket, which the game work
    pause reads (every route of the lane passes them). families: the switch families asked (default: the ticket lane's
    and "detached"). A build or repair that the Maturation tick sends for a mod passes ("detached",): the mod's own
    switch decides mod work, and the ticket lane's family switch does not (ExplosiveKnockback, 2026-12-11: `pipe off
    family:list_dispatch` refused its Codex repair for 58 minutes while the mod read ON)."""
    import control as C
    from list_home import is_art_work
    art = {"work": "art"} if is_art_work(work or {}) else {}     # art passes the one-mod rule (control.game_mods)
    try:
        for fam in (families or (FAMILY, "detached")):
            why = C.blocked(dict({"family": fam, "item": iid, "mod": mod,
                                  "provider": provider, "model": model, "ordered_fix": ordered_fix}, **art))
            if why:
                return why, None
    except Exception as e:  # noqa: BLE001 - could not look is never "nothing is off"
        return None, "the control store could not be read (%s: %s)" % (type(e).__name__, e)
    why, cnl = _game_paused(iid, work, pauses)
    return (why, cnl) if why or cnl else _paused_class(iid, work, pauses)


def _pool():
    """-> the clone pool's refusal for a new Archmagi clone, or None. Sizes come from the pool's last walk when it is under
    an hour old (scratch_clone.SIZE_MAX_AGE_S): only the count and the free space are read live (9 `find` walks of the
    clones, 1.1 s and 460 MB of kernel slab, measured 2026-12-11)."""
    try:
        import scratch_clone as SC
        dest = SC.pool_root_for("helper") / "list-dispatch-probe.det"
        return SC.pool_admit(dest, SC.pool_reading(risk=False, cached_sizes=True, root=dest.parent))
    except Exception as e:  # noqa: BLE001 - a pool that cannot be read admits no new clone
        return "the clone pool could not be read (%s: %s)" % (type(e).__name__, e)


def _clone_exists(iid):
    import detached_helper as DH
    return DH.find_clone(iid + ".det") is not None


def _could_be_recent(path, now, lag):
    """-> None when the record file at `path` was last written `lag` or more seconds before `now`, so the launch it holds
    cannot be inside the lag (a record is written at launch, and only rewritten later); else the cause why it may be."""
    try:
        age = now - os.stat(path).st_mtime
    except OSError as e:
        return "its file time could not be read (%s: %s)" % (type(e).__name__, e)
    return None if age >= lag else "it was written %d s ago, inside the %d s lag" % (max(age, 0), lag)


RECORD_CACHE = "run_records_cache.json"     # in sdir(): the ended run records the last kept tick read (_runs_kept)
RECORD_CACHE_V = 2
LIVE_ON_DISK = ("launching", "running")


def _runs_kept(ids, now, lag, hosts=None, unread_old=None, keep=False, path=None):
    """_runs with the record cache of the last kept tick (RECORD_CACHE in sdir()): an ended record whose file has the
    inode of its entry is not opened again. keep: write the cache back (an applied tick; a dry tick writes nothing).
    A cache that cannot be read is an empty one: every record is read, as before the cache."""
    path = path or os.path.join(sdir(create=keep), RECORD_CACHE)
    got = _read(path, None)
    cache = got["ended"] if isinstance(got, dict) and got.get("v") == RECORD_CACHE_V and isinstance(
        got.get("ended"), dict) else {}
    before = dict(cache)
    out = _runs(ids, now, lag, hosts, unread_old, cache=cache)
    if keep and out[0] is not None and cache != before:
        try:
            _write(path, {"v": RECORD_CACHE_V, "ended": cache})
        except OSError as e:     # the next tick reads every record again; the answer is the same
            print("list_dispatch: the run-record cache %s could not be written (%s: %s)" % (path, type(e).__name__, e),
                  file=sys.stderr)
    return out


def _runs(ids, now, lag, hosts=None, unread_old=None, cache=None):
    """-> ({item: {"live", "ended", "system"?}}, probe_result of the recent lane launches). hosts: filled with {host:
    live lane runs there}; such runs stay live on their item, and take no own slot. An unreadable record blinds
    the recent count only when it could hold a recent launch (_could_be_recent); an older one goes to `unread_old`
    (a list) and changes no answer. A folder that cannot be listed blinds the count.
    cache: {unit: [inode, item, system cause or None]} of the records whose file says they ended, filled in place to
    what the folder holds now. An entry whose inode is the file's inode now (os.scandir, no stat) stands for the
    record: a record is replaced whole (detached_helper.write_record), so a rewritten one has a new inode and is read
    again. A record that is live on disk is read on every tick (its unit's state is asked, as before)."""
    import detached_helper as DH
    import probe_result as PR
    out, unreadable, recent = {}, [], 0
    hosts = {} if hosts is None else hosts
    seen = {}

    def unread(name):
        p = os.path.join(DH.runs_dir(), name)
        why = _could_be_recent(p, now, lag)
        if why:
            unreadable.append("the run record %s could not be read and %s" % (p, why))
        elif unread_old is not None:
            unread_old.append(p)
    def records():      # DH.all_records, past the entries of the cache
        if cache is None:
            for rec in DH.all_records(unreadable=unread):
                yield rec, None
            return
        with os.scandir(DH.runs_dir()) as it:
            ents = sorted((u, e.inode()) for e in it for u in (DH.record_unit(e.name),) if u)
        for u, ino in ents:
            c = cache.get(u)
            if isinstance(c, list) and len(c) == 3 and c[0] == ino:
                seen[u] = c
                yield None, (u, c[1], c[2])
                continue
            rec = DH.read_record(u)
            if DH.is_record(rec, u):
                if rec.get("status") not in LIVE_ON_DISK and not DH.remote_end_pending(rec):
                    fc = FC.of_run(rec)
                    seen[u] = [ino, rec.get("item"), None if fc.counts else "%s (%s)" % (fc.word, fc.why)]
                yield rec, None
            elif rec is None:
                unread(u + ".json")
    try:
        for rec, ended in records():
            if ended:       # an ended record, as the cache holds it: what the branches below give an ended record
                u, item, system = ended
                if item in ids:
                    r = out.setdefault(item, {"live": [], "ended": []})
                    r["ended"].append(u)
                    if system is not None:
                        r.setdefault("system", {})[u] = system
                continue
            item = rec.get("item")
            lane = rec.get("next_act_owner") == FAMILY
            if item not in ids and not lane:
                continue
            live = DH.live_status(rec) in ("launching", "running")
            if rec.get("host") and not live:
                # live_status wrote the host's end (host_end) into a new record on disk: class that one, not the
                # running record read before it (a success read UNCLASSED and its attempt was voided for good: trial C,
                # boundary a-remote-run-is-classed-by-its-hosts-end-at-first-sight)
                now_rec = DH.read_record(rec["unit"])
                rec = now_rec if DH.is_record(now_rec, rec["unit"]) else rec
            if rec.get("host"):
                if live and lane:
                    hosts[rec["host"]] = hosts.get(rec["host"], 0) + 1
                if live and item in ids:
                    out.setdefault(item, {"live": [], "ended": []}).setdefault("host_live", []).append(rec["unit"])
            elif live and lane:
                at = rec.get("at")
                if type(at) not in (int, float) or not 0 < at < float("inf"):
                    unreadable.append("the run record %s has no readable launch time" % DH.record_path(rec["unit"]))
                elif 0 < now - at < lag:
                    recent += 1
            if item in ids:
                r = out.setdefault(item, {"live": [], "ended": []})
                r["live" if live else "ended"].append(rec["unit"])
                fc = FC.of_run(rec)
                if not live and not fc.counts:
                    r.setdefault("system", {})[rec["unit"]] = "%s (%s)" % (fc.word, fc.why)
    except OSError as e:     # no run is seen at all: which items have a live run is unknown too (runs None)
        return None, PR.could_not_look("the run-record folder could not be listed (%s: %s)" % (type(e).__name__, e))
    if cache is not None:
        cache.clear()
        cache.update(seen)
    return out, PR.could_not_look(unreadable[0]) if unreadable else PR.value(recent)


def reapable_records(path=None, unreadable=None):
    """The run records that reap_dead_lane_runs can act on: each record of the folder past the ones that RECORD_CACHE
    says ended (its entry has the inode of the file now; a record is replaced whole, so a rewritten one is read again).
    A record that has ended reads "ended" to `detached_helper.unit_reading` and is never reaped, so it is not opened
    (2,712 records, 10.1 s of an applied tick, measured 2026-12-11). A cache that cannot be read is an empty one. An
    OSError when the folder cannot be listed, as DH.all_records raises it. unreadable: called with the file name of each
    record that cannot be read (as DH.all_records does)."""
    import detached_helper as DH
    got = _read(path or os.path.join(sdir(create=False), RECORD_CACHE), None)
    cache = got["ended"] if isinstance(got, dict) and got.get("v") == RECORD_CACHE_V and isinstance(
        got.get("ended"), dict) else {}
    with os.scandir(DH.runs_dir()) as it:
        ents = sorted((u, e.inode()) for e in it for u in (DH.record_unit(e.name),) if u)
    for u, ino in ents:
        c = cache.get(u)
        if isinstance(c, list) and len(c) == 3 and c[0] == ino:
            continue
        rec = DH.read_record(u)
        if DH.is_record(rec, u):
            yield rec
        elif rec is None and unreadable:
            unreadable(u + ".json")


def _paused(now):
    try:
        import pipeline_pause as PP
        return PP.blocks(None, now)
    except Exception as e:  # noqa: BLE001 - a pause that cannot be read is a pause
        return "the pause store could not be read (%s: %s)" % (type(e).__name__, e)


def _read_next(st, iids, runs):
    """Fill `next` on each spent attempt whose run is seen ended and not yet read: the run's LEFT OPEN: note since it
    began, or None. One ledger read, only when an attempt needs it."""
    need = [(i, a) for i in iids for a in spent(((st.get("items") or {}).get(i) or {}).get("attempts"))
            if "next" not in a and a.get("unit") in ((runs.get(i) or {}).get("ended") or [])]
    if not need:
        return
    import left_open_continue as LOC
    import model as LM
    ids = {i for i, _ in need}
    evs = [e for e in LM.read() if e.get("id") in ids and e.get("event") == "note"]
    for i, a in need:
        n = LOC.last_left_open(evs, i, a.get("at") or 0)
        a["next"] = str(n.get("text")) if n else None


def lane_cause_facts(x, op):
    """-> the incidents of a SteveDesktop lane-cause ticket that the steward holds blocked (lane_ticket.incidents), or None
    for any other ticket. The ticket's own ledger events are the record: a steward block is one ended incident, and a
    lift is a live one (lane_ticket.py). A record that cannot be read is {"unreadable": why}, never zero incidents."""
    try:
        LT = _lane_ticket()
        if not (LT.CAUSE_ITEM.fullmatch(x.id) and x.blocked and (x.blocked_reason or "").startswith(LT.WAIT)):
            return None
        return LT.incidents(op.cause_record(x.id))
    except Exception as e:  # noqa: BLE001 - lane_ticket.py could not be loaded: could not look, never "no incidents"
        return {"unreadable": "%s: %s" % (type(e).__name__, e)}


# The age line (P-5 of the retired Producer's weekly backlog review, revived by the Conductor 2026-11-25 as a line of
# this lane; table design/RimMandrake/retired_v3_role_duties_2026-11-23.md). Measured 2026-11-24: 30 items blocked past
# 3 days, 18 of them with a `needs` window that had opened since, and no program looked at one. Only these two `needs`
# have a ledger event that opens their window; offline, deploy, harvest and owner have none, so no proxy is invented.
WINDOW_EVENTS = {"game-up": ("game", "UP", "the game came UP"), "bridge": ("bridge", "released", "a bridge went free")}


def _lane_ticket():
    """The steward's pure lane_ticket.py, loaded by path: it lives in Utils/testq, whose other modules share names with
    this folder's (schema, testq), so that folder is never put on sys.path."""
    global _LT
    if _LT is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "lane_ticket", os.path.join(REPO, "src", "RimMandrake", "Utils", "testq", "lane_ticket.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _LT = mod
    return _LT


_LT = None


class Openings(object):
    """A replay observer: each item's last own event, the times each `needs` window opened, and the events of each
    SteveDesktop lane-cause ticket (lane_ticket.incidents reads them). One pass, no reread."""

    def __init__(self):
        self.last, self.opened = {}, {k: [] for k in WINDOW_EVENTS}
        self.owner_answer = {}  # newest OWNER stamp after the most recent split
        self.shape_stamp = {}   # the stamp of the split, including its nanoseconds
        self.filed = {}     # {item: the role unit that filed it, None for a hand} (chain_depth)
        self.block_at = {}  # {item: epoch of its current block event}
        self.drop_reason = {}  # {item: reason of its drop event}
        self.cause_events = {}      # {lane-cause ticket: its events, oldest first; a time that cannot be read stays as written}
        self.cause_order = []       # (ticket, event) of every lane-cause ticket, in ledger order (cause_record)
        self.joined = {}            # {ticket: the ticket it was superseded into}

    def cause_record(self, iid):
        """-> the events lane_ticket.incidents reads for lane-cause ticket IID: those of every ticket of its cause key (its
        _R<n> copies) and of every ticket superseded into one of them, in ledger order (RIMMANDRAKE_JOIN_STEVE_LANE_IDLE_
        ITEMS_SEVEN_EACH_WAIT_ALONE: HBVIWH_R2 read 1 incident beside its closed copy's three). None when nothing was seen."""
        if iid not in self.cause_events:
            return None
        cm = _lane_ticket().CAUSE_ITEM

        def key(t):
            m = cm.fullmatch(t)
            return t[:m.end(1)] if m else t
        mine = {t for t in self.cause_events if key(t) == key(iid)}
        grew = True
        while grew:
            more = {t for t, by in self.joined.items() if by in mine and t not in mine}
            more |= {t for t in self.cause_events if key(t) in {key(m) for m in more} and t not in mine}
            mine |= more
            grew = bool(more)
        return [ev for t, ev in self.cause_order if t in mine]

    def observe(self, ev, world, ok):
        if not ok:
            return
        who = ev.get("id") or ev.get("name")    # reads only ev and ok, never world: `world_free` below
        if who and who.startswith("STEVE_LANE_UNSTICK_") and _lane_ticket().CAUSE_ITEM.fullmatch(who):
            rec = {k: ev.get(k) for k in ("event", "ts", "reason", "text", "title") if ev.get(k) is not None}
            self.cause_events.setdefault(who, []).append(rec)
            self.cause_order.append((who, rec))
            if ev.get("event") == "supersede" and ev.get("by"):
                self.joined[who] = ev["by"]
        import model as LM
        t = LM.epoch(ev.get("ts")) if ev.get("ts") else None
        if t is None:
            return
        if ev.get("id"):
            iid = ev["id"]
            self.last[iid] = t
            ev_kind = ev.get("event")
            if ev_kind == "block":
                self.block_at[iid] = t
            elif ev_kind in ("unblock", "close", "drop", "supersede"):
                self.block_at.pop(iid, None)
                if ev_kind == "drop" and ev.get("reason"):
                    self.drop_reason[iid] = ev["reason"]
            if ev_kind == "shape" and isinstance(ev.get("parts"), list):
                self.shape_stamp[iid] = ledger_stamp(ev)
                self.owner_answer.pop(iid, None)
            elif ev.get("seat") == "OWNER":
                self.owner_answer[iid] = ledger_stamp(ev)
        born = ev.get("id") or ev.get("name")     # an item's first event is its filing (a spawn names it in `name`)
        if born and born not in self.filed:
            self.filed[born] = ev.get("role_unit")
        for k, (verb, state, _w) in WINDOW_EVENTS.items():
            if ev.get("event") == verb and ev.get("state") == state:
                self.opened[k].append(t)



Openings.observe.world_free = True     # list_effect._world calls it over a kept fold (model.replay_observer)

def _epoch_of(v):
    """An epoch, or an ISO time -> epoch; None when it cannot be read."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    import model as LM
    return LM.epoch(v) if v else None      # model.epoch reads an unreadable date as None; callers say so


def block_end(x):
    """-> the event that lifts a block that holds with no open predecessor, or None when it has none: the owner's act
    (kind owner), its date (kind time with a lift date), an outside event (kind external with a reason), a `needs`
    window that a ledger event opens (kind live, needs game-up or bridge). No kind (or other), item or judge with no
    open predecessor, time with no date, external with no reason and live with no window have no end."""
    kind = (getattr(x, "blocked_kind", None) or "").strip()
    if kind == "owner":
        return "the owner's act (`rimflow unblock`)"
    if kind == "time":
        lift = getattr(x, "blocked_lift_at", None)
        import model as LM
        return ("its date %s" % lift) if lift and LM.iso_epoch(lift) is not None else None
    if kind == "external":
        return "an outside event, lifted by `rimflow unblock`" if getattr(x, "blocked_reason", None) else None
    if kind == "live":
        w = WINDOW_EVENTS.get(getattr(x, "needs", None))
        return ("the age line, once %s often enough" % w[2]) if w else None
    return None


DROPPED_DEP_KIND = "blocked on a dropped item"


def _fmt_wait_age(age_s):
    """Format a wait age in seconds as a compact duration, or COULD NOT LOOK when unmeasured."""
    if not isinstance(age_s, (int, float)) or isinstance(age_s, bool):
        return "COULD NOT LOOK"
    sec = max(0.0, float(age_s))
    if sec < 60:
        return "%ds" % round(sec)
    if sec < 3600:
        return "%dm" % round(sec / 60.0)
    hours = sec / 3600.0
    if hours < 48:
        return "%.1fh" % hours
    return "%.1fd" % (hours / 24.0)


def block_wait_scan(w, open_, op, now):
    """Scan every open ledger item's block and dated wait against the present state.

    Returns {"clear": [...], "dropped": [...], "no_end": [...]}:
    - clear: item-blocks whose predecessors all reached the requested level (to unblock with one note).
    - dropped: item-blocks whose predecessor was dropped without --release-dependents (to hand off to Conductor).
    - no_end: holding blocks or dated waits that name no event that ends the wait (shown on status with age).
    """
    clear, dropped, no_end = [], [], []
    for iid in sorted(open_):
        x = open_[iid]
        rd = SC.dependency_reading(w, x, now, block_end_fn=block_end)
        kind = rd.get("kind")
        if kind == "clear":
            rel = rd["reason"]
            clear.append({
                "item": iid,
                "ons": list(rd.get("ons") or ()),
                "until": rd.get("until") or "done",
                "reason": "auto: " + rel,
                "note": "Unblocked %s by program (list_dispatch): %s." % (iid, rel),
                "events": len(getattr(x, "history", ()) or ()),
            })
        elif kind == "dropped":
            blocker = rd["blocker"]
            breason = (getattr(op, "drop_reason", None) or {}).get(blocker) or "no reason given"
            dropped.append({
                "item": iid,
                "blocker": blocker,
                "blocker_state": rd.get("blocker_state") or "dropped",
                "blocker_reason": breason,
                "ons": list(rd.get("ons") or ()),
                "until": rd.get("until") or "done",
                "events": len(getattr(x, "history", ()) or ()),
            })
        elif kind == "no_end_wait":
            wkind = rd.get("wait_kind") or "block"
            if wkind == "wait":
                since = _epoch_of(rd.get("wait_at")) or (getattr(op, "last", None) or {}).get(iid) \
                    or _epoch_of(getattr(x, "created_at", None))
                why = "wait date %r cannot be read (%s)" % (
                    rd.get("bad_date"), _one(rd.get("reason") or "no reason given", 120))
            else:
                since = (getattr(op, "block_at", None) or {}).get(iid) or (getattr(op, "last", None) or {}).get(iid) \
                    or _epoch_of(getattr(x, "created_at", None))
                why = "block has kind %s and names no lift event (%s)" % (
                    rd.get("blocked_kind") or "none", _one(rd.get("reason") or "no reason given", 120))
            age_s = round(max(0.0, now - since), 1) if isinstance(since, (int, float)) else None
            no_end.append({
                "item": iid,
                "kind": wkind,
                "why": why,
                "since": since,
                "age_s": age_s,
                "age": _fmt_wait_age(age_s),
            })
    return {"clear": clear, "dropped": dropped, "no_end": no_end}


def unblock_item(iid, reason, note, publish=True):
    """Run `rimflow unblock <iid> --reason <reason> --note <note>` as the pipeline's act. -> (rc, output)."""
    from test_process import under_test
    argv = [sys.executable, os.path.join(HERE, "cli.py"), "unblock", iid,
            "--reason", reason, "--note", note, "--seat", "BENCH",
            "--why", "pipeline act (list_dispatch tick, %s): blocking predecessor reached requested level" % UNIT]
    if publish and not under_test():
        argv.append("--publish")
    env = dict(os.environ, RM_ROLE_UNIT=os.environ.get("RM_ROLE_UNIT") or UNIT, RIMFLOW_SEAT="BENCH")
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
        env.pop(k, None)
    try:
        r = subprocess.run(argv, cwd=REPO, env=env, capture_output=True, text=True, timeout=EFFECT_TIMEOUT_S,
                           stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 99, "%s: %s" % (type(e).__name__, e)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def report_dropped_dependency(iid, entry, now):
    """Write one hand-off record to Conductor for a ticket blocked on a dropped item. -> (record, what) or (None, why)."""
    import handoff_record as HR
    from test_process import under_test
    if (under_test() or os.environ.get("RIMFLOW_LEDGER")) and not os.environ.get(HR.ENV_JOURNAL):
        return None, "test-skip"
    blocker = entry["blocker"]
    breason = _one(entry.get("blocker_reason") or "no reason given", 200)
    next_act = ("%s is blocked on %s, which was dropped (%s): the work may be dead; unblock %s, block %s on a live "
                "item, or drop %s" % (iid, blocker, breason, iid, iid, iid))
    try:
        return HR.write({
            "writer": FAMILY,
            "ticket": iid,
            "ticket_state": "open",
            "kind": DROPPED_DEP_KIND,
            "outcome": "alarm",
            "evidence": "dropped:%s" % blocker,
            "next_act": next_act,
        }, now=dt.datetime.fromtimestamp(now, dt.timezone.utc))
    except (OSError, HR.Refused) as e:
        print("list_dispatch: could not write dropped-dependency hand-off for %s: %s" % (iid, e), file=sys.stderr)
        return None, str(e)


def block_wait_step(st, bw, now, fx=None, write=False):
    """Apply (or dry-report) the block-clearing and dropped-dependency hand-off actions of one tick."""
    fx = fx or {}
    if not isinstance(bw, dict):
        return None
    clear = bw.get("clear") or []
    dropped = bw.get("dropped") or []
    if not write:
        return {
            "would_unblock": [c["item"] for c in clear],
            "would_handoff_dropped": [d["item"] for d in dropped],
        }
    out = {"unblocked": [], "unblock_failed": {}, "dropped_handoffs": [], "dropped_failed": {}}
    do_unblock = fx.get("unblock", unblock_item)
    do_dropped = fx.get("handoff_dropped", report_dropped_dependency)
    sti = st.setdefault("items", {})
    for c in clear:
        iid = c["item"]
        rc, said = do_unblock(iid, c["reason"], c["note"])
        if rc in (0, WRITTEN_NOT_LANDED):
            out["unblocked"].append(iid)
        else:
            out["unblock_failed"][iid] = _one(said, 300)
    for d in dropped:
        iid = d["item"]
        s = sti.setdefault(iid, {})
        fp = [d["blocker"], d.get("events")]
        if s.get("dropped_told") == fp:
            continue
        rec, what = do_dropped(iid, d, now)
        if rec is not None:
            s["dropped_told"] = fp
            out["dropped_handoffs"].append(iid)
        elif what != "test-skip":
            out["dropped_failed"][iid] = _one(what, 300)
    return out


def collect_no_end_waits(bw, rows, facts, ks, now):
    """Combine ledger waits/blocks without end events and lane rows with no end event, sorted oldest first."""
    by_id = {}
    if isinstance(bw, dict):
        for entry in bw.get("no_end") or []:
            by_id[entry["item"]] = dict(entry)
    items = (facts or {}).get("items") or {}
    ks = ks or {}
    for row in rows or ():
        iid = row.get("item")
        if not iid or iid.startswith("-") or iid in by_id:
            continue
        dec = row.get("decision")
        it = items.get(iid) or {}
        since_ks = ks[iid][1] if iid in ks and isinstance(ks[iid], list) and len(ks[iid]) == 2 else None
        kind, why, since = None, None, None
        if dec == "chain_stop":
            kind = "chain_stop"
            why = "chain limit reached with no next step (%s)" % _one(row.get("why"), 120)
            since = since_ks
        elif dec == "reshape":
            kind = "reshape"
            why = "old item wait passed with no next step (%s)" % _one(row.get("why"), 120)
            since = SC.passed_wait(it, now) or since_ks
        elif dec == "routed":
            rt = it.get("route") if isinstance(it.get("route"), dict) else {}
            if not str(rt.get("resumes") or "").strip():
                kind = "route"
                why = "routed to %s with no resumes event (%s)" % (rt.get("who") or "?", _one(rt.get("ask"), 100))
                since = _epoch_of(it.get("shape_at")) or since_ks
        elif dec == "waiting" and it.get("wait_unreadable"):
            kind = "wait"
            why = "wait date cannot be read (%s)" % _one(it.get("wait_unreadable"), 120)
            since = since_ks
        if kind is None:
            continue
        age_s = round(max(0.0, now - since), 1) if isinstance(since, (int, float)) else None
        by_id[iid] = {
            "item": iid,
            "kind": kind,
            "why": why,
            "since": since,
            "age_s": age_s,
            "age": _fmt_wait_age(age_s),
        }
    return sorted(by_id.values(), key=lambda e: (-(e["age_s"] if isinstance(e["age_s"], (int, float)) else -1.0), e["item"]))


def endless_stale(x, since, now, cfg):
    """-> why the block of `x` has no end (block_end) and sat idle block_idle_days since `since` (its last own event),
    or None. A program reads it, never a hand: list_dispatch.block_age and work_bundle.mod_members."""
    if not getattr(x, "blocked", None) or block_end(x) is not None or since is None:
        return None
    idle = (now - since) / 86400.0
    if idle < float(cfg.get("block_idle_days", 3)):
        return None
    return "its block has no end (kind %s, no `--on`, no lift date) and is idle %.1f d" % (
        getattr(x, "blocked_kind", None) or "none", idle)


def endless_route_shut(system, cfg, now):
    """-> why the route of a ticket of `system` does not take it now, or None. A mod's ticket goes to its mod's bundle,
    never a lane Work run; a home whose class is off waits for its class; a ticket with no home waits for
    no_home_shape_from (the date the Conductor gave the lane's no-home step)."""
    kind = str(system or "").partition(":")[0]
    if kind == "mod":
        return ("one mod's work: its mod's own bundle takes it past this block (work_bundle.mod_members), never a lane "
                "Work run")
    if kind in ("item", "cause"):
        t = _epoch_of(cfg.get("no_home_shape_from"))
        if t is None or now < t:
            return "it has no home: the lane takes such a ticket from %s (no_home_shape_from)" % (
                cfg.get("no_home_shape_from") or "a date not set yet")
        return None
    if kind and (cfg.get("onboard_classes") or {}).get(kind) == "off":
        return "its home class %s: is off in list_dispatch.json onboard_classes, so it waits for its class" % kind
    return None


def block_age(x, op, now, cfg, system=None):
    """-> (due, why). Due for intake: a block idle past block_idle_days (since the item's last own event) whose `needs`
    window opened block_window_min times or more since; or a block with no end (block_end) idle past block_idle_days,
    whatever its needs, when the route of its system is open (endless_route_shut). Pure over (x, op, now, cfg, system)."""
    if not getattr(x, "blocked", None):
        return False, "not blocked"
    if block_end(x) is None:
        since = op.last.get(x.id)
        if since is None:
            return False, "its last own event could not be read"
        why = endless_stale(x, since, now, cfg)
        if not why:
            return False, "its block has no end; idle %.1f d of %g" % ((now - since) / 86400.0,
                                                                       float(cfg.get("block_idle_days", 3)))
        shut = endless_route_shut(system, cfg, now)
        if shut:
            return False, "%s; %s" % (why, shut)
        return True, ("%s (%s). First read the ticket against now: drop it with its reason when it is stale or wrong "
                      "(`rimflow drop %s --reason ...`). Else type the block (`rimflow block %s --kind "
                      "<owner|time|external|live> ...`, with its lift) or lift it when its reason is gone (`rimflow "
                      "unblock %s --reason ...`). When it is one mod's work, give it that mod's home (`rimflow home %s "
                      "--home mod:<folder> --reason ...`) and stop: the Maturation Pipeline works a mod"
                      % (why, _one(getattr(x, "blocked_reason", None) or "no reason given", 120), x.id, x.id, x.id, x.id))
    kind = getattr(x, "blocked_kind", None)
    if kind in ("owner", "time"):       # his word, or its own date, lifts it; a game window is never its lift event
        return False, "a block of kind %s lifts on its own event, not on a needs window" % kind
    w = WINDOW_EVENTS.get(getattr(x, "needs", None))
    if w is None:
        return False, "needs %s: no ledger event opens that window" % getattr(x, "needs", None)
    since = op.last.get(x.id)
    if since is None:
        return False, "its last own event could not be read"
    idle = (now - since) / 86400.0
    days, least = float(cfg.get("block_idle_days", 3)), int(cfg.get("block_window_min", 2))
    n = sum(1 for t in op.opened.get(x.needs, ()) if t > since)
    if idle < days or n < least:
        return False, "its block idle %.1f d; %s %d time(s) since" % (idle, w[2], n)
    reason = _one(getattr(x, "blocked_reason", None) or "no reason given", 120)
    return True, ("its block (%s) idle %.1f d; %s %d times since, so the block may be stale: read its reason against "
                  "now, and lift it (`rimflow unblock %s --reason ...`) when the reason is gone, or block it again with "
                  "today's reason. When it is one mod's work, give it that mod's home (`rimflow home %s --home "
                  "mod:<folder> --reason ...`) and stop: the Maturation Pipeline works a mod"
                  % (reason, idle, w[2], n, x.id, x.id))


# ---- the no-home step: old tickets with no test and no home (the Conductor, 2026-11-26, question 1 of
# design/specs/2026-11-26-testless-tickets/conductor_decisions.md). The applied full tick writes the rule homes
# (list_home.rule_home), then names for intake the oldest of the tickets that no rule places, no_home_shape_per_day in
# any 24 h, from no_home_shape_from. Before this, nothing ended such a ticket: Shape takes an old ticket only when
# someone names it, and onboarding never starts an item: or cause: home (266 tickets, measured 2026-11-26).

def no_home_names(cands, cfg, named, now):
    """-> ([ids to name now], why). cands {id: filed epoch}; named {id: epoch the lane named it}. Pure."""
    frm = cfg.get("no_home_shape_from")
    if not frm:
        return [], "no_home_shape_from is not set: the lane names no old ticket with no home"
    t = _epoch_of(frm)
    if t is None:
        return [], "no_home_shape_from %r cannot be read: the lane names none" % (frm,)
    if now < t:
        return [], "the lane names old tickets with no home for Shape from %s (no_home_shape_from)" % pac(t)
    per = int(cfg.get("no_home_shape_per_day", 5))
    recent = sum(1 for v in (named or {}).values() if isinstance(v, (int, float)) and 0 <= now - v < 86400)
    order = sorted(cands, key=lambda i: (cands[i], i))
    pick = order[:max(0, per - recent)]
    return pick, "%d named in the last 24 h of %d a day; %d old ticket(s) with no home wait, oldest first" % (
        recent, per, len(order))


def no_home_cands(items, cfg, system, parked, off, held, leased, placed):
    """-> {id: filed epoch} of the old tickets that the lane may name for Shape: open, no test, no route, no split
    (list_shape.needs_shape_run), never named, filed before shape_from, of an item: or cause: system (no home, not one
    mod's work), not given a rule home this tick (`placed`), not parked, off, held or under a live lease. A fact that
    cannot be read keeps the ticket out. Pure over its inputs."""
    import list_shape as LS
    frm = _epoch_of(cfg.get("shape_from"))
    if frm is None:
        return {}
    out = {}
    for i in sorted(items):
        x = items[i]
        try:
            if getattr(x, "state", None) in CLOSED or i in placed:
                continue
            sf = LS.facts(x)
            if LS.filer_owns(x) or not LS.needs_shape_run(sf) or sf.get("named") or sf.get("filed") is None \
                    or sf["filed"] >= frm:
                continue
            s = system(i)
            if not s or not str(s).startswith(("item:", "cause:")):
                continue
            if parked(i) or off(i) or held(i) or leased(i):
                continue
        except Exception:  # noqa: BLE001 - a fact that cannot be read keeps this ticket out
            continue
        out[i] = sf["filed"]
    return out


def old_facts(w, open_, now, cfg, mw_mods, mw_cause, mods, pauses=None, mw_read=None):
    """-> {"homes": list_home.place_rows, "cands": no_home_cands}. Raises when it could not look."""
    import list_home as LH
    import model as LM
    import mod_work as MW
    import work_bundle as WB
    if mw_mods is None:
        raise RuntimeError(mw_cause or "the mod folders could not be read")
    before = _epoch_of(cfg.get("shape_from"))
    if before is None:
        return {"homes": [], "cands": {}}
    cache = {}

    def reading(it):
        if mw_read is not None:     # gather's reader: one read a gather, shared with its other routes
            return mw_read(it)
        k = getattr(it, "id", None)
        if k not in cache:
            cache[k] = MW.reading(it, mw_mods, LM.ITEMS)
        return cache[k]
    homes = LH.place_rows(open_, reading, mods, before)
    placed = set(i for i, _f in homes)

    def parked(i):      # start_check: the one answer of every launcher
        return SC.check(w.items, open_[i], now) is not None

    def off(i):
        mw = reading(open_[i])
        o, cnl = _off(i, mw.get("mod"), work_of(open_[i], mw), pauses=pauses)
        return o or cnl
    cands = no_home_cands(open_, cfg, system=lambda i: WB.system_of(open_[i], reading, w.items), parked=parked,
                          off=off, held=lambda i: held_work(open_[i], set(mods) | mw_mods, LM.ITEMS),
                          leased=lambda i: open_[i].state == "doing" and LM.lease_status(open_[i], now) == "live",
                          placed=placed)
    return {"homes": homes, "cands": cands}


NO_HOME_WHY = ("pipeline act (list_dispatch tick): an old ticket with no test that no rule gives a home, named for intake "
               "(the Conductor's decision of 2026-11-26, design/specs/2026-11-26-testless-tickets/conductor_decisions.md "
               "question 1)")


def write_homes(rows):
    import list_home as LH
    return LH.write_rows(rows, LH.PLACE_WHY + " (list_dispatch tick)")


def name_for_shape(iid, why):
    """`rimflow shape <iid> --enter --publish` as the pipeline's act. -> (rc, output)."""
    argv = [sys.executable, os.path.join(HERE, "cli.py"), "shape", iid, "--enter", "--seat", "BENCH", "--why", why,
            "--publish"]
    env = dict(os.environ, RM_ROLE_UNIT=os.environ.get("RM_ROLE_UNIT") or UNIT, RIMFLOW_SEAT="BENCH")
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
        env.pop(k, None)
    try:
        r = subprocess.run(argv, cwd=REPO, env=env, capture_output=True, text=True, timeout=EFFECT_TIMEOUT_S,
                           stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 99, "%s: %s" % (type(e).__name__, e)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def old_step(cfg, st, old, now, fx=None, write=False):
    """The no-home step of one tick. -> its reading. write=False (a dry tick, a run-now tick): what it would do."""
    fx = fx or {}
    if not isinstance(old, dict):
        return None
    if old.get("could_not_look"):
        return {"could_not_look": "could not look: %s" % _one(old["could_not_look"], 300), "homed": 0, "named": []}
    homes = old.get("homes") or []
    log = dict(st.get("no_home_named") or {})
    names, why = no_home_names(old.get("cands") or {}, cfg, log, now)
    if not write:
        return {"would_home": len(homes), "would_name": names, "why": why}
    out = {"homed": 0, "named": [], "why": why}
    if homes:
        rc, said = fx.get("home", write_homes)(homes)
        if rc in (0, WRITTEN_NOT_LANDED):
            out["homed"] = len(homes)
        else:
            out["home_failed"] = _one(said, 300)
    for i in names:
        rc, said = fx.get("name", name_for_shape)(i, NO_HOME_WHY)
        if rc in (0, WRITTEN_NOT_LANDED):
            log[i] = now
            out["named"].append(i)
        else:
            out.setdefault("name_failed", {})[i] = _one(said, 200)
    st["no_home_named"] = {i: v for i, v in log.items() if isinstance(v, (int, float)) and now - v < 30 * 86400}
    return out

def join_candidates(cands, now, want, system, facts, lease, off, held, refused):
    """-> {ticket: system} of the open tickets that have no lane row (no check) and may join their system's bundle this
    tick: no live lease, no block, no wait ahead, not off, not held, not refused by a bundle or in a live one, and a
    system in `want` (the lane's own systems; so only a home that has a lead can take it) that is not item: or mod:.
    cands: {id: model.Item}; the others are functions of one ticket. A fact that cannot be read keeps the ticket out
    (it is never "ready"). Why: RIMMANDRAKE_BUNDLE_LIST_TICKETS_BY_HOME_TEN_OF_TWELVE_HELD_ONE, ten of twelve bundles of
    2026-11-25 held one ticket while the hand bundle of a home took the whole home."""
    out = {}
    for i in sorted(cands):
        x = cands[i]
        try:
            if lease(x) == "live" or refused(i) or _filer_owns(x) or getattr(x, "provider", None):
                continue
            wu = getattr(x, "wait_until", None)
            if wu:
                import model as LM
                t = LM.epoch(wu)
                if t is None or t > now:
                    continue
            s = system(i)
            if not s or s not in want or s.startswith(("item:", "mod:")):
                continue
            waits, blocked = facts(x)
            if waits or blocked:
                continue
            o, cnl = off(i)
            if o or cnl or held(i):
                continue
            import work_bundle as WB
            if WB.age_refusal(x, None, now):   # a joiner has no check: only a newer ticket with a recorded failure joins
                continue
        except Exception:  # noqa: BLE001 - a fact that cannot be read keeps this ticket out of every bundle
            continue
        out[i] = s
    return out


def _filer_owns(x):
    """list_shape.filer_owns: why the lane leaves a ticket (an Item or a row dict) to its filer, or None."""
    import list_shape as LS
    return LS.filer_owns(x)


def onboard_facts_safe(fn):
    """-> fn(), or {"could_not_look": cause} when it raises: an unread list is never an empty one."""
    try:
        return fn()
    except Exception as e:  # noqa: BLE001 - could not look: no onboarding run starts, and the row says so
        return {"could_not_look": "%s: %s" % (type(e).__name__, _one(e, 300))}


def onboard_facts(open_, now, systems, ordered, w, mw_mods, mw_cause, bundles, mods, pauses=None, ref=None, ended=None,
                  mw_read=None):
    """-> work_bundle.onboard_homes over the open old tickets of the ledger, with `items` ({id: {"title", "state"}}) for
    the brief. A ticket is left out, with its reason, under a live lease or a launched run's lapsed one
    (work_bundle.lease_hold), with a wait ahead, blocked or waiting on an
    open item, `pipe off`, held by the owner, refused by a bundle since its last other event, or in a live bundle.
    ref, ended: gather's own WB.refusals and WB.ended_runs of this tick's ledger, when it read them (else read here).
    mw_read: gather's mod reading of an item, read once a gather (else mod_work.reading here)."""
    import model as LM
    import mod_work as MW
    import work_bundle as WB
    old = {i: x for i, x in open_.items() if not (ordered.get(i) or {}).get("kind_bundle") and WB.is_old(x)}
    if ref is None or ended is None:
        evs = LM.read()
        ref = WB.refusals(evs) if ref is None else ref
        ended = WB.ended_runs(evs) if ended is None else ended
    busy = {}
    for b in bundles.values():
        if b.get("state") in WB.LIVE_STATES:
            for m in b.get("members") or []:
                busy[m] = b["id"]

    def mw_of(i):
        return (ordered.get(i) or {}).get("mod_work") or (
            {"mod": None, "unreadable": mw_cause} if mw_mods is None
            else mw_read(old[i]) if mw_read is not None else MW.reading(old[i], mw_mods, LM.ITEMS))

    def system(i):
        if i in (systems or {}):
            return systems[i]
        mw = mw_of(i)
        return WB.system_of(old[i], lambda it, m=mw: m, w.items)

    def left_out(i):
        x = old[i]
        lw = WB.lease_hold(x, now, ended)       # a live lease, or a launched run whose lease lapsed
        if lw:
            return lw if isinstance(lw, str) else "it is under a live lease (%s)" % x.owner
        pk = SC.check(w.items, x, now)     # start_check: the one answer of every launcher
        if pk is not None:
            return pk.why
        mw = mw_of(i)
        o, cnl = _off(i, mw.get("mod"), work_of(x, mw, intake=True), pauses=pauses)
        if o or cnl:
            return o or cnl
        h = held_work(x, set(mods) | (mw_mods or set()), LM.ITEMS)
        if h:
            return h
        if ref.get(i):
            return "a bundle refused it since its last other event: %s" % _one(ref[i], 200)
        if i in busy:
            return "it is a member of the live bundle %s" % busy[i]
        return None
    got = WB.onboard_homes(old, system, left_out)
    got["items"] = {i: {"title": old[i].title, "state": old[i].state} for h in got["homes"].values() for i in h["members"]}
    return got


def listed(effect, acc, shape_due, route, lane_cause, walk_wait, take=False, alarm_clear=False):
    """True when an open item gets a row: it has a check, an acceptance script, a Shape due, a route or a lane cause,
    or it waits for its mod's walk (visit_first.py, line 4: each such ticket shows its waiting state), or a wait that
    names the Conductor passed (take: one take run, boundary 2026-11-29-conductor-waits-taken-by-run), or its alarm
    read clear since its newest ring (alarm_clear: the lane closes it, `_decide`)."""
    return bool(effect or acc or shape_due or route or lane_cause is not None or walk_wait or take or alarm_clear)


def runs_check(d, paused, cnl):
    """-> True when gather reads the gate facts of ticket facts `d` and runs its check: a row that may launch (a check,
    due for intake, or a judge route, whose launch passes every gate too, the owner's hold and the chain depth included).
    No check runs where the lane may not act, with two exceptions: a mod's alarm item that read clear, which the lane
    closes when its check holds (mod_alarm_closes), and a review ticket that only his code review pause switches off,
    which the Codex lane reads under the pause (codex_lane.review_pause; item
    RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_IDLE_SEVEN_HOURS: on 2026-12-01 23 such tickets read no verdict and the
    Codex lane sent nothing)."""
    mwd = d.get("mod_work") or {}
    if (not (d.get("effect") or d.get("shape_due") or d.get("judge") or d.get("kind_bundle")
             or d.get("provider") == "codex") or paused or cnl
            or (mwd.get("mod") and not d.get("ring_clear")) or mwd.get("unreadable")):
        return False
    if d.get("off"):
        import codex_lane as CL
        import fresh_reader as FR
        return bool(CL.review_pause(d) or FR.is_reader(d))
    return True


def tweak_offline_refusal(it):
    """A Tweak has one mod and an offline check, with no live promise or in-game judgement."""
    kind = it.get("kind_bundle") or {}
    if kind.get("kind") != "TWEAK":
        return None
    if (not kind["mod"] or (it.get("needs") or "offline") != "offline" or it.get("live_promise")
            or (it.get("judge") or {}).get("live")):
        return "a Tweak needs one mod home and offline work through the Tweak door"
    return None



def kind_facts(item, owner_at, shape_at=None):
    """Project the same class and active route for live dispatch and offline replay."""
    import kind_bundles as KB
    import list_shape as LS

    kind = KB.ticket(item, owner_at, shape_at)
    shape = getattr(item, "shape", None)
    parts = shape.get("parts") if isinstance(shape, dict) else None
    if not isinstance(parts, list):
        parts = []
    if kind and kind["kind"] == "INSTALL":
        parts = [p for p in parts if not (isinstance(p, dict) and KB.install_route(p.get("route")))]
    return {"kind_bundle": kind, "route": LS.first_route(parts)}



def filing_handoffs(items):
    """Read filing records once their ticket is visible in this tick's ledger."""
    import handoff_record as HR

    if os.environ.get("RIMFLOW_LEDGER") and not os.environ.get(HR.ENV_JOURNAL):
        return {}
    return {r["ticket"]: r for r in HR.inbox(FAMILY)
            if r["writer"] == "rimflow_file" and r["reason"] == "no-check" and r["ticket"] in items}


def gather(st, now=None, root=None, load_lag_s=None, keep=False, run_many=None, lane_off=None):
    import list_effect as LE
    pauses = {}     # one snapshot per pause per gather; discarded before the next tick
    now = time.time() if now is None else now
    root = root or LE.check_root()
    try:
        op = Openings()
        w = LE._world(observe=op.observe)
    except Exception:  # noqa: BLE001 - the ledger could not be read: one blind row
        return {"items": None, "runs": {}}
    import model as LM
    open_ = {i: x for i, x in w.items.items() if x.state not in CLOSED}
    alarm_clear_done = {}
    for iid_st, s_st in ((st or {}).get("items") or {}).items():
        if not _has_lane_stop(s_st) or iid_st not in w.items:
            continue
        x_st = w.items[iid_st]
        if x_st.state == "done":
            af_st = alarm_facts(x_st)
            if af_st.get("alarm") and af_st.get("ring_clear"):
                alarm_clear_done[iid_st] = af_st.get("clear_note") or "ops_watch read the alarm clear"
    intake_handoffs = {}
    try:
        intake_handoffs = filing_handoffs(w.items)
    except OSError as e:
        print("list_dispatch: could not read the Shape hand-offs: %s" % e, file=sys.stderr)
    intake_answers = {iid: "ticket is %s" % w.items[iid].state for iid in intake_handoffs if iid not in open_}
    handoffs = safe_bundle_inbox(now)
    close_handoffs, close_handoffs_all = safe_close_inbox(now)
    closed_handoffs = {r["key"]: (r["to"], "ticket is " + w.items[i].state) for i, r in handoffs.items()
                       if i in w.items and w.items[i].state in CLOSED}
    closed_handoffs.update(safe_router_answers(now, w.items, st))
    for i, recs in list(close_handoffs_all.items()):
        if i in w.items and w.items[i].state in CLOSED:
            for r in recs:
                closed_handoffs[r["key"]] = (r["to"], "ticket is " + w.items[i].state)
            close_handoffs.pop(i, None)
            close_handoffs_all.pop(i, None)
    recovering = {i for i, s in ((st or {}).get("items") or {}).items()
                  if (s.get("attempts") or [{}])[-1].get("bundle_handoff")}
    for record in handoffs.values():
        if record["route_row"] == "files-held-ticket":
            import detached_helper as DH
            holder = re.search(r"\brun:([A-Za-z0-9_.@-]+)", record["next_act"])
            if holder:
                try:
                    owner = DH.read_record(holder[1])
                    record["holder_ended"] = bool(owner and owner.get("status") == "finished")
                except (OSError, ValueError):
                    pass
    waited_on = set()
    for x in open_.values():
        for b in (x.blocked_on,) + tuple(x.blocked_also or ()):
            if b:
                waited_on.add(b)
    import list_shape as LS
    import mod_work as MW
    import owed as OW
    mods = _mods()
    try:
        mw_mods, mw_cause = MW.mods(), None
    except Exception as e:  # noqa: BLE001 - no mod list: every item reads "could not look", none is launched
        mw_mods, mw_cause = None, "the mod folders could not be read (%s: %s)" % (type(e).__name__, e)
    mw_seen = {}    # each ledger item's mod_work.reading, read once a gather: every route of the tick shares it

    def mw_read(x):
        k = getattr(x, "id", None)
        if k not in mw_seen:
            mw_seen[k] = MW.reading(x, mw_mods, LM.ITEMS)
        return mw_seen[k]
    adopt_ok = os.path.isdir(LM.ITEMS)
    cfg = _shipped()
    items, take_due = {}, set()
    vfw = None      # visit_first.Waits, made at the first mod ticket (the visit goes first)
    import work_bundle as WB_
    ended = None    # the units whose end note is on the ledger (work_bundle.ended_runs), read at the first doing item
    ref = None      # the bundle refusals (work_bundle.refusals), read with the join candidates; onboard_facts reuses both
    for iid, x in open_.items():
        acc = None
        kf = kind_facts(x, op.owner_answer.get(iid), op.shape_stamp.get(iid))
        sf = LS.facts(x)
        sf["route"] = kf["route"]
        sdue, swhy = LS.due(sf, cfg, now)
        stale = None
        pk0 = SC.check(w.items, x, now)
        if pk0 is not None and pk0.kind == "blocked":     # a block that holds, with no open predecessor
            bmw = ({"mod": None, "why": mw_cause, "unreadable": mw_cause} if mw_mods is None else mw_read(x))
            import work_bundle as WB
            bdue, bwhy = block_age(x, op, now, cfg, system=WB.system_of(x, lambda it, m=bmw: m, w.items))
            if bdue:
                stale = bwhy
                if LS.needs_shape_run(sf):     # no check, no route, no split: the age line makes it due, and an item
                    # already due by itself launches past its block now, so its Shape why names the block either way
                    sdue, swhy = True, ("%s; and %s" % (swhy, bwhy)) if sdue else bwhy
        if not x.effect and adopt_ok:
            p = os.path.join(LM.ITEMS, iid + ".md")
            if os.path.isfile(p):
                with open(p, encoding="utf-8", errors="replace") as f:
                    acc = accept_script(f.read())
        lane_cause = lane_cause_facts(x, op)
        mw = {"mod": None, "why": mw_cause, "unreadable": mw_cause} if mw_mods is None else mw_read(x)
        ww = None
        if isinstance(mw, dict) and mw.get("mod") and not mw.get("unreadable"):
            try:
                if vfw is None:
                    import visit_first as VF
                    # the World this tick folded, not a second read and fold of the ledger (the events are the tick's
                    # shared read inside tick_scope)
                    vfw = VF.Waits(w.items, ledger_fn=lambda: (w.items, VF.events_by_id(LM.read())))
                ww = vfw.of(mw["mod"], iid)
            except Exception as e:  # noqa: BLE001 - could not look: it waits as a mod ticket does, and says so
                ww = "could not look whether it is on the path of %s's owed visit (%s: %s), so it waits and holds no " \
                     "visit" % (mw["mod"], type(e).__name__, e)
        cwait = bool(x.wait_until) and OW.names_conductor(x.wait_reason)
        wact = bool(cwait and OW.window_act(x))
        cdue = LM.epoch(x.wait_until) if cwait and not wact else None
        tdue = cdue is not None and cdue <= now
        if iid in intake_handoffs and (not LS.needs_shape_run(sf) or LS.filer_owns(sf) or mw.get("mod")):
            intake_answers[iid] = "the ledger now gives the ticket a check, route or holder"
        af = alarm_facts(x)     # an alarm's ring and its clear reading: the lane closes a true ring itself (decide)
        if (iid not in handoffs and iid not in close_handoffs and iid not in recovering and not kf["kind_bundle"]
                and getattr(x, "provider", None) != "codex" and
                not listed(x.effect, acc, sdue, sf["route"], lane_cause, ww,
                           take=tdue or LS._direct_mark(x, x.kind) == "open",     # an open direct line gets a row
                           alarm_clear=af.get("ring_clear"))):
            continue
        if tdue:
            take_due.add(iid)
        d = dict(SC.facts(w.items, x, now))     # the park's facts (start_check): waits_on, blocked, wait_until, ...
        d.update(kf, state=x.state)
        d.update({"effect": x.effect, "events": len(x.history), "title": x.title, "kind": x.kind,
             "filed": LM.epoch(x.created_at) if x.created_at else None, "blocks_others": iid in waited_on,
             "caused_by": x.caused_by, "needs": getattr(x, "needs", None), "owner": x.owner, "home": (getattr(x, "home", None) or {}).get("home"), "group": (getattr(x, "home", None) or {}).get("group"), "mod_work": mw, "lane_cause": lane_cause, "shape_due": sdue, "shape_why": swhy, "route": sf["route"],
             "shape_size": sf["size"], "shape_at": sf["shape_at"], "shape_unit": sf["shape_unit"],
             "raised": LM.raise_key(x) if x.raised is not None else None, "block_stale": stale,
             "live_promise": bool(getattr(x, "live", None) or getattr(x, "live_broken", None)),
             # a recorded split qualifies a ticket for a second look when its wait passes
             "second_look": bool(sf["named"] or sf["shape_at"] or (sf["filed"] and cfg.get("shape_from")
                                                 and sf["filed"] >= LS._epoch(cfg["shape_from"])))})
        if iid in intake_handoffs:
            d["shape_why"] = "filing hand-off %s: %s" % (intake_handoffs[iid]["key"], swhy)
        if ww:
            d["walk_wait"] = ww
        d.update(af)
        # the direct line and the window claim (boundary 2026-12-05-direct-line): list_shape.filer_owns reads both
        d["direct"] = x.direct[2] if getattr(x, "direct", None) else None
        d["window_claim"] = bool(getattr(x, "window_claim", False))
        if x.state == "doing" and LM.lease_status(x, now) == "live":
            d["claimed"] = "doing under %s, whose lease is live to %s" % (x.owner, (x.lease or {}).get("expires"))
        # a run that holds an open item (doing, built, validated) holds its close (list_effect.run_hold)
        if x.effect or iid in close_handoffs or af.get("ring_clear"):
            try:
                if ended is None:
                    ended = WB_.ended_runs(LM.read())
                hold = LE.run_hold(x, now, ended)
            except Exception as e:  # noqa: BLE001 - could not look whether a run holds it: decide sends no close
                d["run_hold_blind"] = "%s: %s" % (type(e).__name__, _one(e, 200))
            else:
                if hold:
                    d["run_hold"] = hold
        if cwait:
            d["conductor_wait"] = True      # its reason names the Conductor: a take run at its date (decide)
            if wact:
                d["window_act"] = True      # a WINDOW ACT: note since the wait: it stays for the window
        if (sf["route"] or {}).get("who") == "judge":
            d["judge"] = judge_facts(sf["route"].get("ask"), root)
        if acc:
            d["accept"] = acc
            if not d.get("claimed") and not (mw.get("mod") or mw.get("unreadable")):   # a mod's script is not timed
                d["accept_s"] = timed_accept(iid, acc, d["events"], st, float(cfg.get("max_adopt_check_s")))
                d["accept_why"] = ((st.get("items") or {}).get(iid) or {}).get("accept_timed", {}).get("why")
        items[iid] = d
    ordered = {i: items[i] for i in order_ids(items)}
    import work_bundle as WB
    try:        # an urgent ticket never waits for a bundle (work_bundle.urgent_why)
        blocks = WB.readiness_blocks(readiness_texts())
    except Exception as e:  # noqa: BLE001 - could not look: no ticket reads urgent by BLOCKS; each waits the hold at most
        print("readiness lists: could not look (%s: %s); no ticket reads urgent by BLOCKS" % (type(e).__name__, e),
              file=sys.stderr)
        blocks = {}
    try:        # an-advancing-mod-path-ticket-starts-at-the-load-line: the mods whose path goes first
        import control as C
        advancing = list(C.known_mods(advancing_only=True))
    except Exception as e:  # noqa: BLE001 - could not look: no ticket reads on a path; each waits the line, as before
        print("advancing mods: could not look (%s: %s); no ticket reads on an advancing mod's path" % (
            type(e).__name__, e), file=sys.stderr)
        advancing = None
    parent_mw = {}

    def parent_reading(pid):
        if pid not in parent_mw:
            px = w.items.get(pid) if pid else None
            parent_mw[pid] = (None if px is None else {"mod": None, "unreadable": mw_cause} if mw_mods is None
                              else mw_read(px))
        return parent_mw[pid]
    for iid, d in ordered.items():
        d["urgent"] = WB.urgent_why(iid, getattr(open_[iid], "live_broken", None), blocks)
        if blocks.get(iid):      # codex_lane.claude_keeps reads the two apart from urgent, which also holds mod_path
            d["blocks"] = blocks[iid]
        if getattr(open_[iid], "live_broken", None):
            d["live_broken"] = open_[iid].live_broken
        mwd = d.get("mod_work") or {}
        if advancing and not mwd.get("mod") and not mwd.get("unreadable"):
            pid = open_[iid].caused_by
            path = advancing_path_why(iid, mwd, parent_reading(pid) if pid else None, pid, advancing, blocks)
            if path:
                d["mod_path"] = path
                d["urgent"] = d["urgent"] or path
    on_hosts, unread_old = {}, []
    runs, recent = _runs_kept(set(ordered), now, cfg["load_lag_s"] if load_lag_s is None else load_lag_s, on_hosts,
                              unread_old, keep=keep)
    systems, bundles_live, join, bundles = None, {}, {}, {}
    if runs is not None:
        import work_bundle as WB
        try:
            bundles = WB.all_bundles()
        except Exception as e:  # noqa: BLE001 - which items a live bundle holds is unknown: nothing launches
            runs, recent = None, PR_could_not_look("the work-bundle store could not be read (%s: %s)" % (type(e).__name__, e))
        else:
            import detached_helper as DH
            def unit_live(u):       # a record that cannot be read counts live: never a second launch on its members
                rec = DH.read_record(u)
                return rec is None or DH.live_status(rec) in ("launching", "running")
            try:    # a bundle launched on a host: the host's own record says when it ends (work_bundle.refresh_remote)
                WB.refresh_remote(bundles, now, events=LM.read)
            except Exception as e:  # noqa: BLE001 - a marker that cannot be refreshed stays as it was: live holds
                print("work_bundle.refresh_remote: %s: %s" % (type(e).__name__, e), file=sys.stderr)
            if keep:
                for bundle in bundles.values():
                    WB.deliver_refusals(bundle, now)
            runs = WB.overlay(runs, ordered, bundles, live=unit_live)
            bundles_live = WB.live_bundles(bundles)
            systems = {}
            for iid, d in ordered.items():
                mwd = d.get("mod_work") or {}
                if not (mwd.get("mod") or mwd.get("unreadable") or d.get("kind_bundle")):
                    systems[iid] = WB.system_of(w.items[iid], lambda it, m=mwd: m, w.items)
            try:        # a bundle another machine launched (SteveDesktop's own store) is live by its ledger acts
                evs = LM.read()
                cands = {i: x for i, x in open_.items() if i not in ordered}
                cand_sys = {}
                cand_mods = {}

                def mod_reading(i):
                    if i not in cand_mods:
                        cand_mods[i] = ({"mod": None, "unreadable": mw_cause} if mw_mods is None else
                                        mw_read(cands[i]))
                    return cand_mods[i]

                def sys_of(i):
                    if i not in cand_sys:
                        cand_sys[i] = WB.system_of(cands[i], lambda it: mod_reading(i), w.items)
                    return cand_sys[i]
                for s, bid in WB.cited_live(evs, now, bundles, set(systems.values())).items():
                    bundles_live.setdefault(s, bid)
                ref = WB.refusals(evs)
                busy = set(m for b in bundles.values() if b.get("state") in WB.LIVE_STATES for m in b.get("members") or [])
                join = join_candidates(cands, now, want=set(systems.values()), system=sys_of,
                                       facts=lambda x: SC.block_facts(w, x, now), lease=lambda x: LM.lease_status(x, now),
                                       off=lambda i: _off(i, mod_reading(i).get("mod"),
                                                          work_of(cands[i], mod_reading(i), intake=True), pauses=pauses),
                                       held=lambda i: held_work(cands[i], set(mods) | (mw_mods or set()), LM.ITEMS),
                                       refused=lambda i: ref.get(i) or (i in busy))
            except Exception as e:  # noqa: BLE001 - which systems a remote bundle holds is unknown: nothing launches
                runs, recent = None, PR_could_not_look("the ledger's bundle citations or the tickets that may join a "
                                                       "bundle could not be read (%s: %s)" % (type(e).__name__, e))
    if runs is None:
        onboard = {"could_not_look": "the run records or the work-bundle store could not be read (%s)" % recent}
    else:
        onboard = onboard_facts_safe(lambda: onboard_facts(
            open_, now, systems, ordered, w, mw_mods, mw_cause, bundles, mods, pauses=pauses, ref=ref, ended=ended,
            mw_read=mw_read))
    _read_next(st, ordered, runs or {})
    paused = _paused(now)
    go, extra_gates = [], []
    for iid, d in ordered.items():
        d["mod"] = (d.get("mod_work") or {}).get("mod")
        work = work_of(open_[iid], d.get("mod_work"), intake=d.get("shape_due"))
        d["group"] = work["group"]
        # a mod's own switch stops new starts on it: the close of its cleared alarm item starts nothing (mod_alarm_closes)
        d["off"], cnl = _off(iid, None if d.get("ring_clear") else d["mod"], work, pauses=pauses)
        if cnl:
            d["off_unreadable"] = cnl
        if (d.get("kind_bundle") or d.get("provider") == "codex") and not (paused or cnl or d.get("off")):
            try:
                d["held"] = held_work(open_[iid], set(mods) | (mw_mods or set()), LM.ITEMS)
            except Exception as e:  # noqa: BLE001
                d["off_unreadable"] = "the owner's mod holds could not be read (%s: %s)" % (type(e).__name__, e)
            if d.get("held") or d.get("off_unreadable") or tweak_offline_refusal(d):
                continue
        if runs_check(d, paused, cnl):
            go.append(iid)
        else:
            mwd = d.get("mod_work") or {}
            if (not paused and not cnl and not d.get("off") and not mwd.get("mod") and not mwd.get("unreadable")
                    and (iid in take_due or d.get("lane_cause") is not None or iid in close_handoffs)):
                extra_gates.append(iid)
    # each check once, in parallel under a bound, a kept result where its reads are unchanged: the list_effect timer
    # reads the same kept results (check_once.py)
    import check_once
    ran, cstats = (run_many or check_once.run_many)([ordered[i]["effect"] for i in go if ordered[i].get("effect")],
                                                    root, world=w, write=keep)
    rp = cfg.get("blind_repair_passes")
    for iid in go + extra_gates:
        d = ordered[iid]
        try:
            if "held" not in d:
                d["held"] = held_work(open_[iid], set(mods) | (mw_mods or set()), LM.ITEMS)
        except Exception as e:  # noqa: BLE001
            d["off_unreadable"] = "the owner's mod holds could not be read (%s: %s)" % (type(e).__name__, e)
        if d.get("effect"):
            d["verdict"], d["out"] = ran.get(d["effect"]) or ("unmeasured", "the check was not run")
            sti_i = ((st or {}).get("items") or {}).get(iid) or {}
            may_close_fix = (d["verdict"] == "holds"
                             and ((sti_i.get("close_refused") or {}).get("fp") == [d.get("effect"), d.get("events")]
                                  or iid in close_handoffs))
            may_repair = (d["verdict"] == "unmeasured" and isinstance(rp, int) and not isinstance(rp, bool)
                          and rp > 0 and int(sti_i.get("blind_n") or 0) + 1 >= rp)
            if (d["verdict"] != "fails" and not waits_for_game(d) and not d.get("judge")
                    and not may_close_fix and not may_repair and iid not in take_due):
                continue
        d["depth"] = chain_depth(iid, lambda i: (w.items.get(i).caused_by if w.items.get(i) else None), st,
                                 filed_by=op.filed.get)
        above = chain_taken_above(iid, lambda i: (w.items.get(i).caused_by if w.items.get(i) else None), st)
        if above:
            d["chain_taken_above"] = above
        d["clone_exists"] = _clone_exists(iid)
    mark_pointer_held(ordered, root)
    live = None if runs is None else sum(len(r["live"]) for r in runs.values())
    load = load_now()
    block_wait = block_wait_scan(w, open_, op, now)
    old = onboard_facts_safe(lambda: old_facts(w, open_, now, cfg, mw_mods, mw_cause, mods, pauses=pauses,
                                                       mw_read=mw_read))
    # a lane that a family-wide switch holds off launches nothing, so its launch room is not read: no ssh to a host, no
    # clone pool walk (measured 2026-12-11: about 12 s of a 46 s tick)
    skipped = ("the ticket lane is switched off (%s): %s" % (_one(lane_off, 120), ROOM_NOT_READ)) if lane_off else None
    hosts = host_facts_unread(cfg, on_hosts, skipped) if lane_off else host_facts(cfg, on_hosts)
    if not lane_off and (cfg.get("codex_lane") or {}).get("whole_first"):
        from codex_host import room as codex_room

        for name, host in hosts.items():
            host["codex"] = codex_room(name, host.get("pool_more"),
                                       load=host.get("load"), cores=host.get("cores"))
    return {"items": ordered, "runs": runs, "paused": paused, "systems": systems,
            "intake_handoffs": intake_handoffs, "intake_answers": intake_answers,
            "bundle_handoffs": handoffs,
            "close_handoffs": close_handoffs, "close_handoffs_all": close_handoffs_all,
            "closed_handoffs": closed_handoffs,
            "alarm_clear_done": alarm_clear_done,
            "pause": pause_reading(ordered, pauses), "game_pause": game_pause_reading(ordered, pauses),
            "bundles_live": bundles_live, "join": join, "onboard": onboard, "old": old,
            "block_wait": block_wait,
            **({"pool": skipped} if skipped else {"pool_fn": once(_pool)}), "live_lane": live, "load": load.value if load.ok else None, "recent": recent,
            "cores": os.cpu_count(), "checks": cstats,
            "hosts": hosts, "unread_old": unread_old,
            # which game is free, read only when a row may take one (games_wanted)
            "games": _games() if games_wanted(ordered) else [],
            "visit_games": _visit_games() if games_wanted(ordered) else {}}


def account_gate(gate=None, drain=None, now=None):
    """-> (go, why): the switching plan's drain first (detached_helper.drain_refusal: a launch now would be refused, and
    a refusal is not the item's fault), then the Dispatcher's account pick (maturation_dispatch.account_gate)."""
    import detached_helper as DH
    import maturation_dispatch as MD
    why = (drain or DH.drain_refusal)(time.time() if now is None else now)
    if why:
        return False, why
    return (gate or MD.account_gate)()


# ---- the acts -------------------------------------------------------------------------------------------------------

def brief_text(iid, it, row):
    from list_shape import intake_text

    if NMR.is_review(it) and not (row.get("intake") or row.get("close_fix") or row.get("repair_check")):
        return NMR.brief_text(iid, it)
    return """Work list item {item} (the Workshop Pipeline's Work stage, run {n} of at most 2).

Title: {title}
{check_status}

The check is the judge of "done". The item is done when the check holds on origin/main, and not before.
{look}{stale}
Steps:
0. Start the item, before anything else:
   python3 src/RimMandrake/rimflow/cli.py start {item} --seat BENCH --why "Workshop Pipeline Work run (list_dispatch.py)" --publish
1. Read it whole: the ITEM PACKET below holds its prose, its notes and what earlier runs left. Run
   python3 src/RimMandrake/rimflow/cli.py show {item}
   only for a part that the packet left out or could not read, or when this brief holds no packet.
{intake}
2. Do the work the item asks for. The need is what the item says, not only the check's text: a check that you can pass
   while the need stays unmet is wrong, and you say so in a note instead of passing it.
3. Run the check in your clone until it reads holds:
   python3 src/RimMandrake/rimflow/list_effect.py check {check_q}
4. Land and close with the checked landing command:
   python3 src/RimMandrake/Utils/finish.py {item} -m "{item}: <what>" --evidence "<what ran and its result>" --seat BENCH -- <explicit paths>
   (an operational item also takes its --live promise).
   If `cli.py close` refuses, do NOT end this run: read the refusal's path to pass / `REPAIR:` line (missing or
   failing --live line, a class guard with `cli.py guard`, an owed criterion, card work, or an unbuilt remainder),
   repair it here in this same run, and run `cli.py close` again (CLAUDE.md §A fault of form is repaired where it is
   found). A cold close-fix run starts only as a fallback if the closing run has already ended without closing.
5. If you cannot finish, end with exactly one of these on the item, and nothing else:
   - a note whose text starts `LEFT OPEN:` and names the ONE next act that a second run of yours would do. The lane gives
     the item at most one more run, and only on that note.
   - a dated wait (`cli.py wait {item} --until <YYYY-MM-DD> --reason "<who acts next and on what>"`) when the next act is
     someone else's (the owner's, the Conductor's, a date).
   Do not file a new item for your own next step.
""".format(item=iid, n=row.get("run_n", 1), title=it.get("title") or "-",
           check_status=("Its outcome check: %s\nWhat the check printed: %s" %
                         (it["effect"], _one(it.get("out"), 600) or "(nothing)"))
           if it.get("effect") else "Give the ticket its outcome check during intake.",
           check_q=shlex.quote(it["effect"]) if it.get("effect") else "'<check recorded during intake>'",
           intake=intake_text(iid),
           look=LOOK % _one(row["look"], 400) if row.get("look") else "",
           stale=STALE.replace("{item}", iid) % _one(row["stale_block"], 600) if row.get("stale_block") else "") + (
        GAME % {"game": row["game"], "item": iid} if row.get("game") else "") + (
        REPAIR % {"n": row["repair_check"], "item": iid} if row.get("repair_check") else "") + (
        CLOSE_FIX % {"why": row.get("close_repair") or _one(row["close_fix"], 1200), "item": iid}
        if row.get("close_fix") else "") + _reader(it)


def take_brief_text(iid, it, row):
    """The brief of a take run: a dated wait that named the Conductor passed, and no WINDOW ACT: note keeps it for the
    window (boundary design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md, the-take-brief-carries-evidence-for-ask)."""
    eff = it.get("effect")
    check = ("Its outcome check, which fails now:   %s\nWhat the check printed: %s\nThe check is the judge of \"done\". "
             "Run it in your clone with: python3 src/RimMandrake/rimflow/list_effect.py check %s"
             % (eff, _one(it.get("out"), 600) or "(nothing)", shlex.quote(eff))) if eff else (
        "The item has no outcome check. If you do its work, give it one first (`cli.py shape %s --parts ...`, the intake "
        "steps in src/RimMandrake/rimflow/roles/list_shape.md), so that a program can say it is done." % iid)
    return TAKE.format(item=iid, n=row.get("run_n", 1), title=it.get("title") or "-", check=check,
                       reason=_one(row.get("take") or it.get("wait_reason"), 800)) + _reader(it)


def chain_take_brief_text(iid, it, row):
    """The brief of a chain take run: the item's chain of causes is at max_chain_depth, and no take run has judged it
    (boundary design/specs/2026-11-23-list-dispatch/boundary.md, the-chain-take-brief-judges-the-loop)."""
    eff = it.get("effect")
    check = ("Its outcome check, which fails now:   %s\nWhat the check printed: %s"
             % (eff, _one(it.get("out"), 600) or "(nothing)")) if eff else (
        "The item has no outcome check. A Work run after your clear records one in its first step.")
    return CHAIN_TAKE.format(item=iid, title=it.get("title") or "-", check=check, depth=it.get("depth"),
                             cause=it.get("caused_by") or "(not read)") + _reader(it)


def lane_cause_brief_text(iid, it, row):
    """The brief of the one Work run that a lane-cause ticket gets between incidents. It names no outcome check: the ticket
    has none. It carries each ended incident: when it ended, its alarm text and its recovery."""
    inc = []
    for k, e in enumerate(row.get("lane_cause") or [], 1):
        inc.append("  incident %d, ended %s\n    alarm:    %s\n    recovery: %s" % (
            k, e.get("ended") or "-", _one(e.get("alarm"), 600) or "(no alarm text on the ticket)",
            _one(e.get("recovery"), 600) or "(no recovery note on the ticket)"))
    return """Work list item {item} (the Workshop Pipeline's Work stage, a lane-cause run, run {n}).

Title: {title}

This ticket names the cause of a Guardian test-lane stop that has now come back. The steward blocks the ticket while the
lane is healthy and lifts the block when the cause returns, so no run looked for the cause between incidents. The ticket
lane offers this one run now, between incidents, while the lane is healthy. The ticket has no outcome check.

The ended incidents (the whole record of each is the ITEM PACKET below):
{inc}

Steps:
0. Start the item, before anything else:
   python3 src/RimMandrake/rimflow/cli.py start {item} --seat BENCH --why "Workshop Pipeline lane-cause run (list_dispatch.py)" --publish
1. First read the ticket against now (CLAUDE.md, Old work is filtered): when the cause is already fixed by a later commit,
   close the ticket with that sha; when it is stale or wrong, drop it with the reason. Else read the ITEM PACKET below,
   then the lane's own record of those times: steward.jsonl, tick.log and
   infrastructure/stevedesktop/RUNBOOK.md. Find what the incidents have in common, and whether the alarm was true or a
   fault of the alarm's own timing or reading.
2. Fix the cause where you find it, in this run, test first (CLAUDE.md, Touching code has a cost).
3. End with exactly one of these on the item:
   - `python3 src/RimMandrake/Utils/finish.py {item} -m "{item}: <what>" --evidence "<what shows the cause is gone>"
     --seat BENCH -- <explicit paths>`, when you fixed the cause and the fix is running (an operational fix closes
     with its --live promise). If `cli.py close` refuses, do NOT end this run: repair what the refusal's path to pass
     names in this same run and run `cli.py close` again.
   - a note whose text starts `LEFT OPEN:` with what you found and the ONE next act, when the cause is known and not
     fixed. The ticket stays blocked by the steward until its next incident.
   - a note with your evidence, when you found no cause. Do not close the ticket then.
""".format(item=iid, n=row.get("run_n", 1), title=it.get("title") or "-", inc="\n".join(inc) or "  (none)")


GAME = """
Its check reads a running game, and no game ran what it reads, so it exited 2 (could not look). The ticket lane saw
%(game)s free. Take it first: python3 src/RimMandrake/rimflow/game_lock.py claim %(game)s --for "live check of %(item)s"
(exit 75 or 3: it was taken since; end with `LEFT OPEN: live check: no game was free at claim`). Deploy to %(game)s the
small list of the mod that the check reads (design/concepts/<Mod>/version/small_list.json; the rimworld-deploy skill;
for ArchSmall pass --instance ArchSmall), load it, and run the check against %(game)s until it reads. Release the game
the moment the check has read: python3 src/RimMandrake/rimflow/game_lock.py release %(game)s. Never fullscreen or focus
the game. A flyer's flight is fast and hard to capture: stills show its airborne state, track and speed, not
animation smoothness.
"""


CLOSE_FIX = """
Read this before the steps above, which it changes: the check HOLDS now, the closing run has already ended without
closing, and `rimflow close` was refused:
  %(why)s
This is the one fallback close-fix run. Do the repair that the refusal names (a class guard test shown failing on the
instance with `rimflow guard %(item)s --test <selftest*.py>`, a criterion verified at its level, a --live promise for
an operational item, or the close's words naming each piece of a card's work), then run `cli.py close` again. If
`cli.py close` refuses again during this run, do NOT end the run: repair what its path to pass names in this same run
and close again. When the item was an alarm that reopened, read the reopen's detail in the packet first: a new cause
that the old check cannot see needs a check that sees it (shape it again) and its fix. A guard refusal on an alarm
item has a second route: when each ring since the debt was settled read real state truly (landed work cleared it, no
tool at fault), the ring is no death, and you close it with `cli.py close %(item)s --ring-class true-reading --evidence
"<the clear reading and the landed work that cleared it>"`. That close needs the alarm's clear reading since its newest
ring: ops_watch's note "ops_watch: cleared at ..." on the item, or the sweep's `kept`. If a tool was at fault, the guard
is owed. The lane rings the Conductor only if this run ends with the close still refused.
"""


REPAIR = """
Its check could not look on %(n)s ticks of the lane in a row: it neither holds nor fails (see what it printed above). A
check that cannot look is a fault of the check or of the program that runs it, not a verdict on the work, so this run
repairs the check first. Run the check in your clone (the command of step 3). If it reads there, find why the lane's
clone could not read it (a file not yet on origin/main, a tool missing from the timer's PATH, a ledger event not yet
landed) and repair that cause. If it cannot look in your clone either, give the item a check that can look: shape it
again with the same split and that part's check repaired, python3 src/RimMandrake/rimflow/cli.py shape %(item)s --parts
'<json list>' --seat BENCH --why "repair of a check that cannot look" --publish. When every check of one form fails the
same way, repair the runner (src/RimMandrake/rimflow/list_effect.py) instead. Then do the work.
"""


# ---- the judge (RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 2: owner by card 2026-11-26, "Ticket lane starts
# it (Recommended)": the lane first checks that the ask is still true, then launches one fresh judge run) -------------

# A repo path an ask names: a top folder of this repo, then a path with no placeholder or glob in it.
JUDGE_PATH_RX = re.compile(r"(?<![\w/.-])((?:design|src|infrastructure|skills|world|observed)/[^\s'\"`,;:()<>*{}\[\]]+)")
# An ask that a judge answers from captures of a running game.
JUDGE_LIVE_RX = re.compile(r"\bin-game\b|\bin game\b|\bscreenshots?\b|\bcaptures?\b|\blive game\b|\bon this build\b", re.I)


def judge_facts(ask, root):
    """-> {"stale": why or None, "live": bool}: the program's part of the old-work filter on a judge ask. Stale when the ask
    names repo paths and every one of them is gone from `root` (the thing to judge is gone); an ask that names no path,
    or one path of now, is read against now by the judge run itself (its brief's step 1). live: the ask is answered from
    in-game captures, so the run takes a free game."""
    ask = str(ask or "")
    paths = sorted(set(m.rstrip(".") for m in JUDGE_PATH_RX.findall(ask)))
    gone = [q for q in paths if not os.path.exists(os.path.join(root, q))]
    stale = ("every repo path the ask names is gone now: %s" % ", ".join(gone)) if paths and len(gone) == len(paths) else None
    return {"stale": stale, "live": bool(JUDGE_LIVE_RX.search(ask)), "paths": paths}


# A check that reads a running game (OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, outage 5, 2026-11-27): its
# item needs one of Archmagi's games (model.NEEDS) and the check exited 2, a live check's "could not look: no running
# game has what I read". Its work is a deploy and a load on a free game, not a hold. Every other unmeasured check (exit
# 127, a deadline, a missing file) stays blind: that is a fault of the check, and the alarm names it.
GAME_NEEDS = ("bridge", "game-up", "deploy")


def waits_for_game(it):
    """-> True when the item's check is a live check that could not look for lack of a game that runs what it reads."""
    it = it if isinstance(it, dict) else {}
    return (it.get("needs") in GAME_NEEDS and it.get("verdict") == "unmeasured"
            and str(it.get("out") or "").startswith("exit 2 "))


# A check whose file the runner clone holds back (OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, 2026-12-10
# 20:31Z to 21:06Z): the runner clone runs the last-verified pointer's code, so a file that landed after the pointer is
# absent there. A check naming it exits 2 ("can't open file") though nothing is wrong with the check. At least eight items read
# blind and rang LIST_GATE_BLIND while the pointer stood at b8c434fe05. A missing file the pointer does not hold stays blind.
MISSING_FILE_RX = re.compile(r"can't open file '([^']+)'|No such file or directory: '([^']+)'"
                             r"|([^\s:'\"]+): No such file or directory")


def _missing_paths(out, root):
    """-> the repo-relative paths that a check's output says are missing (absolute paths outside `root` left out)."""
    found = []
    for m in MISSING_FILE_RX.finditer(str(out or "")):
        p = next(g for g in m.groups() if g)
        if os.path.isabs(p):
            rel = os.path.relpath(p, root)
            if rel.startswith(".."):
                continue
            p = rel
        p = os.path.normpath(p)
        if p not in found:
            found.append(p)
    return found


def mark_pointer_held(ordered, root, held_absent=None):
    """Set d["pointer_held"] = {"path", "pointer"} on each unmeasured check whose missing file this runner clone holds
    absent at the last-verified pointer. One read of the overlay record for the whole tick; an unreadable record marks
    nothing (the row stays blind and the alarm names it)."""
    want = {iid: _missing_paths(d.get("out"), root) for iid, d in (ordered or {}).items()
            if isinstance(d, dict) and d.get("verdict") == "unmeasured"}
    paths = sorted({p for ps in want.values() for p in ps})
    if not paths:
        return
    if held_absent is None:
        from verified_pointer import held_absent
    try:
        held, pointer = held_absent(root, paths)
    except Exception:  # noqa: BLE001 - an unread overlay holds nothing back: the row reads blind, as before
        return
    for iid, ps in want.items():
        hit = next((p for p in ps if p in held), None)
        if hit:
            ordered[iid]["pointer_held"] = {"path": hit, "pointer": pointer}


def games_wanted(ordered):
    """-> True when a row of this tick may take a game: a judge on in-game captures, or a live check that waits for a game."""
    return any((d.get("judge") or {}).get("live") or waits_for_game(d) for d in (ordered or {}).values())


def _game_show(name):
    """A game's name as the Maturation tick's reading writes it (game_names.show), whatever form the lock gave."""
    import game_names as GN
    return GN.show(name)


def _visit_games():
    """-> maturation_dispatch.read_visit_games: the games that a mod's ready in-game visit waits for."""
    try:
        import maturation_dispatch as MD
        return MD.read_visit_games()
    except Exception as e:  # noqa: BLE001  could not look: the row says so, the lane goes on
        return {"unread": "%s: %s" % (type(e).__name__, e)}


def _games():
    """-> [game_lock.query] for each game of this machine, or a could-not-look result naming its cause."""
    try:
        import game_lock as GL
        return [{"game": r.get("game"), "state": r.get("state"), "line": r.get("line")} for r in GL.query_all()]
    except Exception as e:  # noqa: BLE001 - which game is free is unknown: a live judge reads blind, with the cause
        return PR_could_not_look("the games could not be read (%s: %s)" % (type(e).__name__, e))


JUDGE_ART = "design/RimMandrake/art_judge_brief.md"
JUDGE_ART_RX = re.compile(r"art_judge_brief|\bart\b|sprite|picture|texture|facing|coat|redraw|re-bake|icon|graphics", re.I)


def judge_brief_text(iid, it, row, makers=()):
    r = it.get("route") or {}
    art = bool(JUDGE_ART_RX.search(str(r.get("ask") or "")))
    game = row.get("game")
    who = ", ".join(sorted(set(m for m in makers if m))) or "the runs that made the work"
    return """Judge list item {item}: you are a fresh judge run that the Workshop Pipeline's ticket lane launched (judge run {n}).

You are not {who}: you did not make the work you judge. If you find that you made it (your own commit, your own note),
end at once with a note that says so; never judge your own work.

Title: {title}
The ask routed to a judge: {ask}
What resumes the item: {resumes}

Read first: design/RimMandrake/standing_rulings.md sections "The judge refuses flaws, not polish" and "A refusal carries its
path to pass".{art}

Steps:
0. Start the item: python3 src/RimMandrake/rimflow/cli.py start {item} --seat BENCH --why "ticket lane judge run (list_dispatch.py)" --publish
1. The old-work filter (CLAUDE.md, Old work is filtered before any process takes it): read the ask against the state of
   now (the files, the item's later notes, his later words). If his later words, a later ruling or the code of now already
   answer it, the ask is STALE: re-shape the item without that route (`python3 src/RimMandrake/rimflow/cli.py shape {item}
   --parts ...`) with the reason in --why, and end. Judge nothing that is stale.
2. Judge what the ask names, and only that. The level that is enough: a flaw that the player would see, or a broken
   promise of the ask's own brief. When to stop looking: when you can rule on each thing the ask names; do not hunt for
   more. A finding below that level is not worth the touch: write it as one line on the polish.md beside the work (the
   polish route), never a ticket. A refusal names the flaw and its path to pass.
3. Write the verdict where the ask says, with your run's name as the judge, land it with ./publish and explicit paths,
   then re-shape the item so the routed part reads your verdict (a check that a program can read), or close it when its
   check holds.
4. If you cannot finish, end with a note that starts `LEFT OPEN:` and names the one next act, or a dated wait that names
   who acts next.
{game}
A creature flyer's flight may be tested live, but it is fast and hard to capture: stills show its airborne state, track
and speed, not animation smoothness (CLAUDE.md, If it flies in the fiction).
Change no mod, no bar and no version. Start no helper of your own.
""".format(item=iid, n=row.get("run_n", 1), who=who, title=it.get("title") or "-", ask=_one(r.get("ask"), 1200),
           resumes=_one(r.get("resumes"), 400),
           art=("\nThis is an art ask: judge against %s and the subject's canon entry; read that brief whole." % JUDGE_ART)
           if art else "",
           game=("\nThis ask is answered from in-game captures. The ticket lane saw %s free. Take it first: python3 "
                 "src/RimMandrake/rimflow/game_lock.py claim %s --for \"judge captures for %s\" (exit 75 or 3: it was taken "
                 "since; end with `LEFT OPEN: judge: no game was free at claim`). Release it the moment the captures "
                 "are taken: python3 src/RimMandrake/rimflow/game_lock.py release %s. Never fullscreen or focus the game.\n"
                 % (game, game, iid, game)) if game else "")


def _reader(it):
    """The reader part of a fresh-reader ticket's brief (fresh_reader.py), else ""."""
    import fresh_reader as FR
    return FR.brief_block(it) if FR.is_reader(it) else ""


TAKE = """Take list item {item} (the Workshop Pipeline's Work stage, a take run, run {n}).

Title: {title}
{check}

This item had a dated wait whose reason names the Conductor window, and the date passed. The wait was for:
  {reason}
A stage that needs the Conductor window is a pipeline defect (CLAUDE.md, Mods keep their own state). You take the wait
now, as the Conductor would, under the Evidence-for-Ask rule: take the obvious answer, write it and its evidence on the
item, and act on it. Log a call that you take for the Conductor or the owner with
  --per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "delegated: evidence-for-ask: <the call and why>"
Only these acts stay for the Conductor window. They are the window acts:
  - a looser bar (a bar that is cut, weakened or deleted);
  - one of the owner's acts (a replacement of art that he kept; the pass at his walk;
    a money spend; publication outside the private repos): the window carries it to him;
  - a lift of an owner hold (mod_owner_hold.py) or of his OWNER bridge hold.
When what is left is a window act, and only then, write one note whose text starts `WINDOW ACT:` and names the class,
the one act asked, and its evidence, then a dated wait for that act. The Conductor offers each window act on one card.
Concrete evidence against the obvious answer also goes in a `WINDOW ACT:` note, with that evidence.

Steps:
0. Start the item, before anything else:
   python3 src/RimMandrake/rimflow/cli.py start {item} --seat BENCH --why "Workshop Pipeline take run (list_dispatch.py)" --publish
1. Read it whole: the ITEM PACKET below holds its prose, its notes and what earlier runs left. Read the item against now
   (CLAUDE.md, Old work is filtered): find if the thing that the wait was for happened.
2. Then do exactly one of these:
   - the work is done by other work: close it with that sha;
   - the work is stale, wrong or not worth the touch: drop it with the reason;
   - the wait was for a reading, a page or a decision that is not a window act: read it, take the obvious answer, write
     the answer and its evidence as a note, and do the work that follows, in this run, test first;
   - the thing has not happened yet and only another party or a later date can make it happen: put a new dated wait
     whose reason names who acts next and on what. Name the Conductor in it only for a window act;
   - what is left is a window act: the `WINDOW ACT:` note and its dated wait (above).
3. Land and close (an operational item also takes its --live promise):
   python3 src/RimMandrake/Utils/finish.py {item} -m "{item}: <what>" --evidence "<what ran and its result>" --seat BENCH -- <explicit paths>
   If `cli.py close` refuses, do NOT end this run: repair what the refusal's path to pass names in this same run and
   run `cli.py close` again.
4. If you cannot finish, end with a note whose text starts `LEFT OPEN:` and names the ONE next act. Do not file a new item
   for your own next step.
"""


CHAIN_TAKE = """CHAIN TAKE of list item {item} (the Workshop Pipeline, a chain take run).

Title: {title}
{check}

The chain limit holds this item: its chain of causes (the caused_by ancestors, from {cause} up) already holds {depth} lane
runs, and max_chain_depth (the owner's no-loops condition of 2026-11-14) is the most. The limit stays. A stop that waits
for the Conductor window is a pipeline defect (CLAUDE.md, Mods keep their own state), so you judge it now, once, as the
Conductor would, under the Evidence-for-Ask rule. This is the only take run this item gets.

The question: is this chain a loop? A loop is a chain where each run files the next item for the same unfinished need,
the work turns in a circle, or the item restates its parent. A chain is no loop when this item is a new, real need
that its parent's run found, and one run can do it.

Do not do the item's work in this run. Do not file a new item: a take run never feeds a chain.

Log each call that you take for the Conductor with
  --per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "delegated: evidence-for-ask: <the call and why>"
Only these acts stay for the Conductor window. They are the window acts:
  - a looser bar (a bar that is cut, weakened or deleted);
  - one of the owner's acts (a replacement of art that he kept; the pass at his walk;
    a money spend; publication outside the private repos);
  - a lift of an owner hold (mod_owner_hold.py) or of his OWNER bridge hold.

Steps:
0. Start the item, before anything else:
   python3 src/RimMandrake/rimflow/cli.py start {item} --seat BENCH --why "Workshop Pipeline chain take run (list_dispatch.py)" --publish
1. Read it whole: the ITEM PACKET below, and its caused_by ancestors (`python3 src/RimMandrake/rimflow/cli.py show <ID>`,
   their notes and the commits that name them). Read the item against now (CLAUDE.md, Old work is filtered).
2. Then do exactly one of these, and write a note on the item that starts `CHAIN TAKE:` with your verdict and its
   evidence (the ancestors that you read and what each run did):
   - the work is done by other work: close it with that sha;
   - a real loop, or stale, wrong or not worth the touch: drop it with the reason:
     python3 src/RimMandrake/rimflow/cli.py drop {item} --reason "<why>" --seat BENCH --why "chain take" --publish
   - a real loop around a need that is still real: reshape it so one run can finish it, then clear it:
     python3 src/RimMandrake/rimflow/cli.py shape {item} --parts '<json list>' --size small --seat BENCH --why "chain take" --publish
   - no loop: clear it, so the next tick gives it its one run:
     python3 src/RimMandrake/rimflow/list_dispatch.py clear {item} --why "chain take: not a loop: <evidence>"
   - what is left is a window act, or you have concrete evidence against the obvious answer: write one note whose
     text starts `WINDOW ACT:` and names the class, the one act asked and its evidence, then a dated wait for it.
3. End. The item stays open unless you closed or dropped it; your clear is the grant of its next run.
"""


LOOK = """
This run is a second look. The item had a dated wait, the date passed, and the check still fails. The wait was for: %s
First find if that thing happened, and if the work is still worth the touch (CLAUDE.md, Touching code has a cost). Not
worth it: drop the item with the reason. Already done by other work: close it with that sha. Not happened yet, and only
someone else can make it happen: put a new dated wait that names who and what. Otherwise do the work now.
"""

STALE = """
The item is blocked, and the block looks stale (the lane's age line): %s
First settle the block. Its reason gone: lift it (python3 src/RimMandrake/rimflow/cli.py unblock {item} --reason
"<why it is gone>" --seat BENCH --publish), then do the work. Its reason still true: block it again with today's reason,
and end with a dated wait that names who acts next.
"""


def PR_could_not_look(cause):
    import probe_result as PR
    return PR.could_not_look(cause)


def _router_why(row):
    """-> the work router plan's non-empty reason text for this launch row, or None."""
    route = (row or {}).get("router_route")
    if not isinstance(route, dict):
        return None
    why = " ".join(str(route.get("why") or "").split()).strip()
    return why or None


def launch(item, model, cap, brief, seat, mod, host=None, env=None, effort=None, why_chosen=None):
    d = os.path.join(sdir(), "briefs")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "%s-%d.md" % (item, int(time.time())))
    with open(path, "w", encoding="utf-8") as f:
        f.write(brief)
    argv = [sys.executable, os.path.join(HERE, "detached_helper.py"), "launch", "--by-program", "list_dispatch", "--seat", seat, "--item", item,
            "--brief-file", path, "--model", model, "--budget-usd", "%g" % cap, "--next-act-owner", FAMILY]
    if effort:
        argv += ["--effort", effort]
    if why_chosen:
        argv += ["--why-chosen", why_chosen]
    if mod:
        argv += ["--env", "RM_CONTROL_MOD=%s" % mod]
    if host:
        argv += ["--host", host]
    for k, v in sorted((env or {}).items()):
        argv += ["--env", "%s=%s" % (k, v)]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=LAUNCH_TIMEOUT_S, stdin=subprocess.DEVNULL)
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    m = re.search(r"^DETACHED (\S+)", r.stdout or "", re.M)
    return r.returncode, out, (m.group(1) if m and not r.returncode else None)


def reap_dead_lane_runs(st, now, fx=None):
    """The chore that ends a dead lane run (RIMMANDRAKE_REAP_DEAD_LANE_RUN_HOLDS_CLONE_AND_ITEM: a launch at 2:05 AM PST
    2026-11-28 left its record `launching` with no unit; the record held its pool clone and its ticket for 52 minutes,
    until a hand ran finish and return). Each record of this lane (next_act_owner list_dispatch) whose unit reads dead
    (detached_helper.unit_reading: past the launch grace, on this machine, inactive, failed or not found) gets its dead
    clock in st["reap"]["seen"]; maturation_dispatch.reap_dead finishes and returns it once dead DEAD_WAIT_S, the same
    rule as the Maturation tick's. A young record, another host's run, a finished run (`pipe stop --kill` records its
    kill as finished) and a live unit are not touched. A unit systemd cannot read finishes nothing and is said as could
    not look. -> the lines said (also st["reap"]["said"])."""
    import detached_helper as DH
    import maturation_dispatch as MD
    fx = fx or {}
    runner = fx.get("runner") or subprocess.run
    c = st.setdefault("reap", {})
    seen, said, dead = c.get("seen") or {}, [], {}
    try:
        recs = list(fx["records"]() if "records" in fx else reapable_records())
    except OSError as e:
        said.append("could not look: the run-record folder could not be listed (%s: %s); no dead run is finished"
                    % (type(e).__name__, e))
        recs = None
    for rec in recs or []:
        if rec.get("next_act_owner") != FAMILY or rec.get("host"):     # another host's run is its host's to end
            continue
        r = DH.unit_reading(rec, runner, now)
        if r == "dead":
            dead[rec["unit"]] = seen.get(rec["unit"], now)
        elif r == DH.UNIT_COULD_NOT_LOOK:
            said.append("could not look: systemd cannot read the unit of %s (record %s): it is not finished"
                        % (rec["unit"], rec.get("status")))
    if recs is not None:    # an unlisted folder keeps the clocks and finishes nothing on them
        c["seen"] = dead
        said += MD.reap_dead(dead, now, fx.get("reap"))
    c.update(at=now, said=said[-8:])
    return said


def attach(iid, check, why):
    """`rimflow effect <iid> --check <check> --publish` as the pipeline's act. -> (rc, output)."""
    argv = [sys.executable, os.path.join(HERE, "cli.py"), "effect", iid, "--check", check, "--seat", "BENCH",
            "--why", why, "--publish"]
    env = dict(os.environ, RM_ROLE_UNIT=os.environ.get("RM_ROLE_UNIT") or UNIT, RIMFLOW_SEAT="BENCH")
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
        env.pop(k, None)
    try:
        r = subprocess.run(argv, cwd=REPO, env=env, capture_output=True, text=True, timeout=EFFECT_TIMEOUT_S,
                           stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 99, "%s: %s" % (type(e).__name__, e)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def close(iid, text, why, publish=True, ring_class=None, live=None):
    import list_effect as LE
    os.environ["RM_ROLE_UNIT"] = os.environ.get("RM_ROLE_UNIT") or UNIT
    return LE.close_item(iid, text, why, publish, ring_class=ring_class, live=live)


# An alarm item whose check holds and whose close the gate refused for the died-N guard, or for no clear reading since its
# newest ring, waits for ops_watch's cleared note and then closes --ring-class true-reading (item
# RIMMANDRAKE_FIX_ALARM_CLOSE_WAITS_FOR_CLEAR_NOT_CONDUCTOR; OPS_INGAME_VISIT_DRIVE_DPOF on 2026-12-06: refused at 22:15Z,
# cleared at 22:35Z, closed by the Conductor's hand).
ALARM_REFUSAL = re.compile(r"this fix died \d+ time|no clear reading of its alarm")
STALE_GUARD_REFUSAL = re.compile(r"is not the test shown failing")
# Not a limit that ends work: the wait after which an alarm that has not read clear while its check holds is told to the
# Conductor once. The danger: the check and the alarm disagree, and only a reader can say which one is wrong. The ticket
# names an hour; the one measured clear came 20 min after the refused close.
ALARM_CLEAR_TELL_S = 3600
# The live line of a no-check alarm item the lane closes on its clear reading: its next ring reopens the same id.
ALARM_ONCE_LINE = "once: alarm item; the alarm id reopens on a repeat"


def alarm_facts(x):
    """-> {"alarm": True, "ring_clear": bool, "ring_n": int, "guard_owed": bool, "reading_settled": bool,
    "live_line": bool, ["clear_note": str]} for a ledger item an alarm rang (a RUNNER `live` broken), else {}.
    ring_clear: the clear reading of the writer that rang arrived since the newest ring. For a ring of ops_watch (or of
    any writer but the live sweep) that is ops_watch's own cleared note (`ops_watch: cleared at ...`), whether or not
    the sweep wrote `kept` in between: the sweep's `kept` reads the item's promise, not that alarm. For an outage only
    the live sweep rang (`by: sweep`), the sweep's `kept` is the clear reading of that same promise
    (RIMMANDRAKE_FIND_WHY_CLEARED_ALARM_ITEMS_STAY_READY_FOR_DAYS: LIVE_RESTORE_RM_POOL_ROOM waited on a note that
    ops_watch never writes for a sweep ring). live_line: the item holds a live line (a close needs one)."""
    n = getattr(x, "live_repeats", 0) or 0
    if not n:
        return {}
    import model as LM
    note = getattr(x, "ring_clear_note", None)
    clear_text = note[1] if isinstance(note, tuple) and len(note) == 2 and note[1] else None
    kept = getattr(x, "ring_kept", None)
    if not clear_text and isinstance(kept, tuple) and len(kept) == 2 and not getattr(x, "ring_other", True):
        clear_text = "the live sweep read the promise kept at %s (%s) since the sweep's newest ring" % kept
    return {"alarm": True,
            "ring_clear": bool(clear_text),
            "ring_n": n,
            "guard_owed": bool(LM.guard_owed(x)),
            "reading_settled": bool(getattr(x, "reading_settled", False)),
            "live_line": bool(getattr(x, "live", None)),
            **({"clear_note": clear_text} if clear_text else {})}


def settled_ring_waits(facts):
    """-> why an alarm item (`alarm_facts`) that a true-reading close settled gets no close yet, else None. Its newest ring
    has no clear reading, and it owes no guard, so no gate would refuse the plain close: the check would close it and the
    alarm ring it again each beat (OPS_MATURATION_MOD_PAUSED_FYEB_TQUY, 22 closes in 4 h, 2026-12-21)."""
    if facts.get("alarm") and facts.get("reading_settled") and not facts.get("ring_clear"):
        return ("the check holds, but its alarm has not read clear since its newest ring, so the close waits for the "
                "clear reading")
    return None


def mod_alarm_closes(it):
    """-> True when the lane closes a mod's alarm item past the mod's walk and its own pipeline: the alarm read clear
    since its newest ring, and the item has no outcome check or its check holds. Any other reading leaves the item
    the mod's (SELFTEST_FIX_FLOWWORKS_PIT_DRAW_CENSUS_KFMH read walk_wait after its clear, 2026-12-27)."""
    return bool(it.get("alarm") and it.get("ring_clear") and (not it.get("effect") or it.get("verdict") == "holds"))


def _alarm_clear_close(it, s, row, run, done, runs_blind, claimed, facts, put, stop):
    """Decide the row of an alarm item whose alarm read clear since its newest ring, for an item with no check or a
    mod's item (mod_alarm_closes). No branch launches a run: a run
    that holds it owns its close; a run that cannot be seen holds it too; a true-reading close of this ring that
    `rimflow close` refused is told to the Conductor once and never sent again unchanged; else one close
    `--ring-class true-reading` (boundary 2026-11-29-true-reading-ring, the-lane-closes-a-no-check-alarm-once-it-reads-clear)."""
    hold_kind, hold_why = closing_run_hold(it, run, done, runs_blind, claimed=claimed, recent=facts.get("recent"))
    if hold_kind in ("live", "in_bundle"):
        put(hold_kind, "its alarm read clear and %s, so that run owns the close" % hold_why)
        return
    if hold_kind in ("blind", "unseen"):
        put("blind", "its alarm read clear, but whether a run holds it is unknown (%s), so no close" % hold_why)
        return
    ref = s.get("close_refused") or {}
    if ref.get("ring_class") == "true-reading" and ref.get("ring_n") == it.get("ring_n"):
        stop("its alarm read clear but `rimflow close --ring-class true-reading` was refused: %s"
             % _one(ref.get("why"), 300),
             "read the refusal: repair what it names and close the item by hand, or show a guard failing if a tool "
             "was at fault")
        return
    row["ring_class"] = "true-reading"
    put("close", "%s and its alarm read clear since its newest ring (%s): the ring read real state truly, so the lane "
        "closes it --ring-class true-reading" % ("its outcome check holds" if it.get("effect") else
                                                 "the item has no outcome check", _one(it.get("clear_note"), 200)))


def _has_lane_stop(s):
    """-> True when state entry `s` holds a lane stop, close refusal, or prior attempts that a clear lifts."""
    return bool(s and (s.get("attempts") or s.get("close_refused")
                       or s.get("told") or s.get("told_never") or s.get("told_lean")))


def _clear_alarm_stop(s, now, why):
    """Clear a done+clear alarm item's lane stop in place, keeping earlier attempts under `cleared` for chain_depth
    (marked `auto: True` so an auto-clear is not a hand chain_grant)."""
    att = s.get("attempts") or []
    if att:
        s["cleared"] = s.get("cleared", []) + [{"at": now, "why": why, "attempts": att, "auto": True}]
    s["attempts"] = []
    for k in ("close_refused", "told", "told_never", "told_lean"):
        s.pop(k, None)


_SHADOW_LD_RULES = (
    (r"the Workshop lane holds", "lane idle while a machine is free", "alarm", "-"),
    (r"Shape run \S+ ended and the item still has neither", "shape run ended, still no check and no route", "failed", "fix-unknown"),
    (r"neither an outcome check nor a route", "no outcome check and no route", "refused", "no-check"),
    (r"ended with no LEFT OPEN", "run ended with no LEFT OPEN note, check fails", "failed", "fix-unknown"),
    (r"Work runs .*ended and the check still fails", "work runs ended, check still fails", "failed", "fix-unknown"),
    (r"close-fix run .*still refuses \(a guard\)", "close-fix run ended, close still refused (guard)", "refused", "close-refused"),
    (r"close-fix run .*still refuses \(an owed criterion\)", "close-fix run ended, close still refused (owed criterion)", "refused", "close-refused"),
    (r"close-fix run .*still refuses", "close-fix run ended, close still refused (other)", "refused", "close-refused"),
    (r"launches in a row never started", "launches in a row never started", "failed", "launch-failed"),
    (r"work bundle \S+ refused it", "work bundle refused the ticket", "refused", "fix-unknown"),
    (r"each tick's gates held them", "the lane's own gates held the ticket", "refused", "held"),
    (r"outcome check (?:\S+ )?holds|holds, but `rimflow close` refused", "check holds, close refused", "refused",
     "close-refused"),
    (r"still fails", "check still fails (other cause)", "failed", "fix-unknown"),
)
_SHADOW_ITEM_RX = re.compile(r"\b((?:[A-Z][A-Z0-9]*_){2,}[A-Z0-9]+)\b")


def _shadow_list_dispatch_line(text, now):
    import handoff_record as HR
    kind, outcome, reason = "check still fails (other cause)", "failed", "fix-unknown"
    for rx, k, oc, rs in _SHADOW_LD_RULES:
        if re.search(rx, text):
            kind, outcome, reason = k, oc, rs
            if kind == "no outcome check and no route" and re.search(r"never started", text):
                reason = "launch-failed"
            break
    m_item = _SHADOW_ITEM_RX.search(text)
    return HR.shadow_write({"writer": FAMILY, "ticket": m_item.group(1) if m_item else "none",
                            "about": "run:" + FAMILY, "kind": kind, "outcome": outcome, "reason": reason,
                            "evidence": "list_dispatch", "text": "NEEDS CONDUCTOR (list_dispatch): " + text},
                           now=now)[0]


def conductor_need(text, now, path=None, *, emit_handoff=True, owed=True):
    """One Needs Conductor line in the Conductor log (the guards red_dispatch.conductor_need uses). The hand-off record
    is written first; the line only while it is owed (handoff_record.old_line_owed: design.md §7 step 3). owed: the
    caller's own record already decided it (emit_handoff False)."""
    import detached_helper as DH
    import doorbell
    import conductor_log_guard
    path = path or DH.conductor_log_path()
    if (os.path.abspath(path) == os.path.abspath(DH.REAL_LOG)
            and os.environ.get("RM_DISPATCHER_STATE", doorbell.DEFAULT_STATE) != doorbell.DEFAULT_STATE):
        raise RuntimeError("refusing to write the REAL conductor log from a test process: " + path)
    conductor_log_guard.refuse_if_test(path)
    if emit_handoff:
        import handoff_record as HR
        owed = HR.old_line_owed(_shadow_list_dispatch_line(text, now))
    if owed:
        conductor_log_guard.append(path, "\n%s — NEEDS CONDUCTOR (list_dispatch): %s\n" % (DH.iso(now), text))
    return path


def _need_text(n):
    return "%s | not recovered: %s | smallest act: %s" % (n["outcome"], n["why_not_recovered"], n["smallest_act"])


def _report_shape_failure(row, now):
    import handoff_record as HR

    reason, unit = row["shape_failure"]
    kind = ("shape run ended, still no check and no route" if reason == "fix-unknown"
            else "no outcome check and no route")
    need = row["need"]
    try:
        return HR.write({"writer": FAMILY, "ticket": row["item"], "ticket_state": "open", "kind": kind,
                  "outcome": "failed" if reason == "fix-unknown" else "refused", "reason": reason,
                  "evidence": "run:%s" % unit if unit else need["why_not_recovered"],
                  "text": "NEEDS CONDUCTOR (list_dispatch): " + _need_text(need)},
                 now=dt.datetime.fromtimestamp(now, dt.timezone.utc))[0]
    except (OSError, HR.Refused) as e:
        row["handoff_failed"] = str(e)
        print("list_dispatch: could not write the Shape failure for %s: %s" % (row["item"], e), file=sys.stderr)


def _report_close_fix_failure(row, now):
    import handoff_record as HR
    from test_process import under_test

    if (under_test() or os.environ.get("RIMFLOW_LEDGER")) and not os.environ.get(HR.ENV_JOURNAL):
        return None
    cause, unit, refusal = row["close_fix_failure"]
    kind = _close_fix_failed_kind(cause)
    need = row["need"]
    try:
        return HR.write({"writer": FAMILY, "ticket": row["item"], "ticket_state": "open", "kind": kind,
                  "outcome": "refused", "reason": "close-refused",
                  "evidence": "run:%s" % unit if unit else refusal,
                  "next_act": "read run %s's notes on %s and the refusal (%s)"
                              % (unit or "?", row["item"], _one(refusal, 400)),
                  "text": "NEEDS CONDUCTOR (list_dispatch): " + _need_text(need)},
                 now=dt.datetime.fromtimestamp(now, dt.timezone.utc))[0]
    except (OSError, HR.Refused) as e:
        row["handoff_failed"] = str(e)
        print("list_dispatch: could not write the close-fix failure for %s: %s" % (row["item"], e), file=sys.stderr)


def _collect_close_settlements(facts, rows, settled):
    pending = facts.get("close_handoffs") or {}
    if not pending:
        return
    all_recs = facts.get("close_handoffs_all") or {i: [r] for i, r in pending.items()}
    items = facts.get("items") or {}

    def mark(iid, act):
        newest = pending.get(iid)
        if not newest:
            return
        for r in all_recs.get(iid, (newest,)):
            if r["key"] == newest["key"]:
                settled[r["key"]] = (r["to"], act)
            else:
                settled[r["key"]] = (r["to"], "superseded by newer close refusal %s (%s)" % (newest["key"], act))

    for row in rows:
        iid = row["item"]
        if iid not in pending or row.get("need_failed") or row.get("handoff_failed"):
            continue
        if row.get("settle_close"):
            mark(*row["settle_close"])
            continue
        dec = row["decision"]
        if dec == "closed_by_check":
            mark(iid, "closed by check")
        elif dec == "closed":
            mark(iid, "ticket is closed")
        elif dec in ("mod_work", "walk_wait", "owed"):
            mark(iid, "%s: %s" % (dec, _one(row["why"], 200)))
        elif (items.get(iid) or {}).get("verdict") == "fails" and dec in (
                "launched", "bundled", "gemini_sent", "codex_sent", "stopped"):
            mark(iid, "check fails; %s: %s" % (dec, row.get("unit") or _one(row["why"], 160)))


def _settle_filing_handoffs(facts, rows, now):
    import handoff_record as HR

    records = facts.get("intake_handoffs") or {}
    if not records:
        return
    answers = dict(facts.get("intake_answers") or {})
    for row in rows:
        decision = row["decision"]
        if decision in ("launched", "gemini_sent", "gemini_live", "codex_sent", "codex_live",
                        "live", "claimed", "adopted", "closed_by_check", "waits_on", "waiting", "routed"):
            answers[row["item"]] = "%s: %s" % (decision, row.get("unit") or row["why"])
    for iid in answers.keys() & records.keys():
        try:
            HR.settle(records[iid]["key"], FAMILY, answers[iid], now=dt.datetime.fromtimestamp(now, dt.timezone.utc))
        except (OSError, HR.Refused) as e:
            print("list_dispatch: could not settle the Shape hand-off for %s: %s" % (iid, e), file=sys.stderr)


def _bundle_waits(rows, facts, now=None):
    """The applied tick's step: each local live bundle's record takes the tickets that wait on it (work_bundle.waiting_of,
    note_waiting), so its next restart takes them (a-live-bundle-takes-its-homes-new-tickets-at-restart). A record that
    cannot be written is said on stderr; it never stops the tick."""
    import work_bundle as WB
    now = time.time() if now is None else now
    live = facts.get("bundles_live") or {}
    waits = WB.waiting_of(rows, facts.get("join") or {}, live)
    for bid in sorted(set(live.values())):
        try:
            WB.note_waiting(bid, waits.get(bid, []), now)
        except Exception as e:  # noqa: BLE001
            print("list_dispatch: the waiting tickets of %s not written: %s: %s" % (bid, type(e).__name__, e),
                  file=sys.stderr)


def park_for_bundle(iid, args):
    """Record a bundle route's wait, block or home through rimflow."""
    argv = [sys.executable, os.path.join(HERE, "cli.py"), args[0], iid, *args[1:], "--seat", "BENCH",
            "--why", "pipeline act (list_dispatch): apply the bundle hand-off", "--publish"]
    env = dict(os.environ, RM_ROLE_UNIT=os.environ.get("RM_ROLE_UNIT") or UNIT, RIMFLOW_SEAT="BENCH")
    for key in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
        env.pop(key, None)
    try:
        r = subprocess.run(argv, cwd=REPO, env=env, capture_output=True, text=True, timeout=EFFECT_TIMEOUT_S,
                           stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as err:
        return 99, str(err)
    return r.returncode, (r.stdout + r.stderr).strip()


def apply_bundle_park(row, ticket, now, write):
    import handoff_record as HR

    rec = row["handoff"]
    route = rec["route_row"]
    reason = rec["next_act"]
    if route in ("elsewhere", "files-held-ticket"):
        row.update(decision="handoff_wait", why=reason)
        return
    park = SC.check_facts(ticket, now)
    if park is not None and park.kind != "ordered":
        # the ticket already holds a wait or block (most often the bundle's own): the refusal's park is in place, and
        # the record is settled with it; left unsettled it passed its inbox limit and read as a late receiver
        # (2026-12-14: 4 of 7 open work_bundle records, each on a parked ticket)
        row.update(decision=park.kind, why=park.why,
                   settle_bundle=(rec["key"], (rec["to"], "already parked (%s): %s" % (park.kind, _one(park.why, 300)))))
        return
    already = False     # a wait or block in place settled above; only a home can already be the route's
    if route == "owner-act-ticket":
        due = HR.iso(HR.dt.datetime.fromtimestamp(now + 86400, HR.dt.timezone.utc))
        reason = "owner-act: " + reason
        args = ["wait", "--until", due, "--reason", reason]
    elif route == "other-mod":
        match = re.search(r"\bmod:([A-Za-z][A-Za-z0-9_]*)\b", reason)
        if not match:
            row.update(decision="handoff_wait", why=reason + ". The bundle must name the destination as mod:<name>.")
            return
        home = "mod:" + match[1]
        args = ["home", "--home", home, "--group", ticket.get("group") or "work",
                "--flag", "CANNOT TELL", "--reason", reason]
        already = ticket.get("home") == home
    else:
        target = re.search(r"\bitem:([A-Z][A-Z0-9_]+)\b", reason)
        args = ["block", *(["--on", target[1]] if target else ["--kind", "external"]), "--reason", reason]
    rc, said = (0, "") if already else write(row["item"], args)
    if rc in (0, WRITTEN_NOT_LANDED):
        row.update(decision={"wait": "waiting", "block": "blocked", "home": "rehomed"}[args[0]],
                   settle_bundle=(rec["key"], (rec["to"], "%s recorded on the ticket" % args[0])))
    else:
        row.update(decision="handoff_wait", why=_one(said, 600) or "rimflow returned %s" % rc)


def bundle_run_brief(iid, it, row):
    rec = row["handoff"]
    evidence = "\n\nBundle hand-off, try %d. Earlier run: %s.\n%s\n" % (
        rec["try"], rec["evidence"], rec["next_act"])
    if rec.get("previous_unit"):
        evidence += "The lane's preceding run was %s.\n" % rec["previous_unit"]
    kind = row["kind"]
    if kind == "consult":
        return ("Read the ticket and both earlier runs' notes for %s (use rimflow show). Return the failed "
                "approaches and hypotheses, each with an observation that would test it. Change nothing.\n" % iid
                + evidence), {"RM_CLAUDE_AGENT": "rm-consult"}
    if kind == "pilot":
        import testpilot_route as TR
        return (TR.brief({"id": iid, "why": rec["next_act"]}, None, detached=True, agent=True) + evidence,
                {"RM_CLAUDE_AGENT": "rm-testpilot"})
    if kind == "review":
        return ("Read the ticket %s and the work named by the bundle's evidence. Follow "
                "src/RimMandrake/rimflow/roles/code_review.md as the independent reader.\n" % iid + evidence), {}
    return brief_text(iid, it, row) + evidence, {}


def execute(cfg, st, rows, launches, facts, now, fx=None):
    import list_effect as LE
    fx = fx or {}
    do_launch, do_need = fx.get("launch", launch), fx.get("need", conductor_need)
    do_close, do_attach = fx.get("close", close), fx.get("effect", attach)
    items = dict(((facts.get("onboard") or {}).get("items") or {}), **(facts.get("items") or {}))   # + old members' titles
    sti = st.setdefault("items", {})
    for row in rows:
        iid = row["item"]
        it = items.get(iid) or {}
        s = sti.setdefault(iid, {}) if not iid.startswith("-") else {}
        if row["decision"] == "handoff_park":
            apply_bundle_park(row, it, now, fx.get("handoff_park", park_for_bundle))
            continue
        if row.get("need"):
            import monitor_read as MR
            from test_process import under_test
            live_st = it.get("state")
            live_fn = fx.get("live_state")
            if live_fn is not None:
                st_ans = MR.read_with_retry(lambda: live_fn(iid), retries=1, delay_s=0, label="live_state %s" % iid)
                if st_ans.ok and st_ans.value is not None:
                    live_st = st_ans.value
            elif do_need is conductor_need and not under_test() and not os.environ.get("RIMFLOW_LEDGER"):
                def _live_item_state():
                    w_live = LE._world()
                    item_live = w_live.items.get(iid)
                    return item_live.state if item_live is not None else None
                st_ans = MR.read_with_retry(_live_item_state, retries=1, label="live_state %s" % iid)
                if st_ans.ok and st_ans.value is not None:
                    live_st = st_ans.value
            if not MR.is_still_open(live_st, CLOSED):
                row.pop("need", None)
                row.pop("told_fp", None)
                row["decision"] = "closed"
                row["why"] = "the item is %s (live check before alarm)" % live_st
                continue
            own = []                       # the records these rows wrote: their line is written only while owed
            if row.get("shape_failure"):
                own.append(_report_shape_failure(row, now))
            if row.get("close_fix_failure"):
                own.append(_report_close_fix_failure(row, now))
            try:
                if (row.get("shape_failure") or row.get("close_fix_failure")) and do_need is conductor_need:
                    import handoff_record as HR
                    do_need(_need_text(row["need"]), now, emit_handoff=False,
                            owed=all(HR.old_line_owed(r) for r in own))
                else:
                    do_need(_need_text(row["need"]), now)
                s[row.pop("told_key", "told")] = row.pop("told_fp")
            except Exception as e:  # noqa: BLE001 - the line stays owed and is said on the row
                row["need_failed"] = "%s: %s" % (type(e).__name__, e)
        if row["decision"] == "close":
            text = "outcome check holds (list_dispatch, before a Work run): %s | output: %s" % (
                it.get("effect"), _one(it.get("out"), 400) or "(none)")
            kw = {}
            if not it.get("effect") and it.get("alarm"):     # _alarm_clear_close: the clear reading is its check
                text = "alarm's clear reading is its check: the item carries no outcome check (list_dispatch)"
                if not it.get("live_line"):     # an Operations alarm closes on a live line (cli._live_gate)
                    kw["live"] = ALARM_ONCE_LINE
            if row.get("ring_class"):
                kw["ring_class"] = row["ring_class"]
                clear_note = _one(it.get("clear_note"), 300)
                if clear_note:
                    text = "%s; the alarm read real state truly and its %s" % (clear_note, text)
                else:
                    text = ("the alarm read real state truly: ops_watch read it clear since its newest ring, and its %s"
                            % text)
            rc, said = do_close(iid, text, "pipeline act (list_dispatch tick, %s): the item's outcome check holds" % UNIT,
                                **kw)
            if rc in (0, WRITTEN_NOT_LANDED):
                s.pop("close_refused", None)
                row["decision"] = "closed_by_check"
                if rc:
                    row["why"] = "closed; the event is written, not landed yet: %s" % _one(said, 200)
            elif rc in (LE.LIVE_WAIT, LE.LIVE_BLIND):
                row.update(decision="blind" if rc == LE.LIVE_BLIND else "close_refused", why=_one(said, 600))
                if rc == LE.LIVE_BLIND:
                    row["could_not_look"] = row["why"]
            else:
                s["close_refused"] = {"fp": [it.get("effect"), it.get("events")], "why": _one(said, 600), "at": now,
                                      **({"ring_class": row["ring_class"]} if row.get("ring_class") else {}),
                                      **({"ring_n": it["ring_n"]} if it.get("ring_n") is not None else {})}
                row.update(decision="close_refused", why=_one(said, 300))
            continue
        if row["decision"] == "adopt":
            rc, said = do_attach(iid, "cmd:python3 %s" % row["accept"],
                                 "pipeline act (list_dispatch tick, %s): its ## verify runs this acceptance script" % UNIT)
            if rc in (0, WRITTEN_NOT_LANDED):
                row["decision"] = "adopted"
                if rc:
                    row["why"] = "attached; the event is written, not landed yet: %s" % _one(said, 200)
            else:
                s["adopt_refused"] = {"fp": [row["accept"], it.get("events")], "why": _one(said, 600), "at": now}
                row.update(decision="adopt_refused", why=_one(said, 300))
            continue
        if iid not in launches or row["decision"] not in ("launch", "judge"):
            continue        # a second row under a launched id (a hold row) is never a launch: it has no model
        if row.get("bundle"):       # work_bundle.py: one run for every ready member of the system
            launch_bundle_row(cfg, st, row, items, now, do_launch, remote=fx.get("remote"), rows=rows)
            continue
        agent_env = {}
        if row.get("handoff"):
            brief, agent_env = bundle_run_brief(iid, it, row)
        elif row.get("close_handoff"):
            brief = close_handoff_brief_text(iid, it, row)
        elif row.get("kind") == "lane_cause":
            brief = lane_cause_brief_text(iid, it, row)
        elif row.get("kind") == "take":
            brief = take_brief_text(iid, it, row)
        elif row.get("kind") == "direct":
            brief = direct_brief_text(iid, it)
        elif row.get("kind") == "chain_take":
            brief = chain_take_brief_text(iid, it, row)
        elif row.get("kind") == "judge":
            brief = judge_brief_text(iid, it, row, makers=[a.get("unit") for a in s.get("attempts") or [] if a.get("unit")]
                                     + ([it["shape_unit"]] if it.get("shape_unit") else []))
        else:
            brief = brief_text(iid, it, row)
        if row.get("whole_job"):
            import whole_jobs as WJ
            prov = row.get("provider") or "gemini"
            do_send = fx.get("whole_send") or WJ.send
            skw = {"brief": brief}
            if row.get("host"):
                skw["host"] = row["host"]
            if row.get("game"):
                skw["model"] = row.get("model")
                skw["game"] = row["game"]
                skw["wake_on_end"] = True
            try:
                res = do_send(iid, prov, **skw)
            except Exception as exc:  # noqa: BLE001 - never fall back to Claude
                res = {"item": iid, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
            ok = isinstance(res, dict) and res.get("decision") == "queued"
            unit = (res.get("unit") or ("whole-job:" + iid)) if ok else None
            text = (res.get("why") if isinstance(res, dict) else None) or "whole-job send refused"
            s.pop("told", None)
            attempt = {"at": now, "unit": unit, "model": row.get("model") or prov, "cap": 0,
                       "provider": prov, "whole_job": True,
                       **({"host": row["host"]} if row.get("host") else {}),
                       "kind": row.get("kind") or "work",
                       **({"close_cause": row["close_cause"]} if row.get("close_cause") else {}),
                       **({"close_episode": row["close_episode"]} if "close_episode" in row else {}),
                       "failed": None if ok else "never started: " + _one(text, 400)}
            s.setdefault("attempts", []).append(attempt)
            if ok:
                row.update(decision="launched", unit=unit)
                if row.get("handoff"):
                    rec = row["handoff"]
                    attempt["bundle_handoff"] = rec
                    if rec.get("from_inbox", True):
                        row["settle_bundle"] = rec["key"], (rec["to"], "%s started as %s" % (row["kind"], unit))
                if row.get("close_handoff"):
                    rec = row["close_handoff"]
                    attempt["close_handoff_key"] = rec["key"]
                    row["settle_close"] = (iid, "close_fix started as %s (%s)" % (unit, row.get("close_cause") or rec["kind"]))
            else:
                row.update(decision="launch_failed", why=_one(text, 300))
            continue
        # a row that decide launched past the ticket's park by the tick's own rule (an aged endless block, the steward's
        # lane-cause offer): the run's own `rimflow claim` of this one ticket passes the door (start_check.ENV)
        pk = SC.check_facts(it, now)
        kw = {"host": row["host"]} if row.get("host") else {}
        if pk is not None:
            kw["env"] = {SC.ENV: "%s: the ticket lane launched a %s run past its park by its own rule (%s)" % (
                iid, row.get("kind") or "work", _one(pk.why, 200))}
        from list_home import is_art_work
        if is_art_work(it) and run_mod(it):   # an art ticket of a mod says so: art passes the one-mod rule (control)
            kw["env"] = dict(kw.get("env") or {}, RM_CONTROL_WORK="art")
        if agent_env:
            kw["env"] = dict(kw.get("env") or {}, **agent_env)
        if row.get("effort"):
            kw["effort"] = row["effort"]
        if row.get("router_route"):
            kw["env"] = dict(kw.get("env") or {}, RM_ROUTER_DECIDED="1")
        route_why = _router_why(row)
        if route_why:
            kw["why_chosen"] = route_why
        rc, text, unit = do_launch(iid, row["model"], row["cap"], brief, cfg.get("seat", "BENCH"), run_mod(it), **kw)
        if rc and ONE_RUN in (text or ""):    # a run that landed after this tick read the records holds it: no attempt
            row.update(decision="live", why="at launch: " + (_one(text, 300) or "a live run holds it"))
            continue
        if rc and POOL_NO in (text or ""):    # no room for its clone: a wait, no attempt (a-launch-refused-for-disk-room-is-a-wait)
            row.update(decision="pool_full", why="at launch: " + _one(text[text.index(POOL_NO):], 300))
            continue
        ok = rc == 0 and bool(unit)
        s.pop("told", None)
        import effort as EF
        rkey = row.get("climb_route") or (EF.route_key("claude", row["model"], row.get("effort")) if row.get("effort") else None)
        attempt = {"at": now, "unit": unit, "model": row["model"], "cap": row["cap"],
                   **({"effort": row["effort"]} if row.get("effort") else {}),
                   **({"climb_route": row["climb_route"]} if row.get("climb_route") else {}),
                   **({"route": rkey} if rkey else {}),
                   **({"host": row["host"]} if row.get("host") else {}),
                   "kind": row.get("kind") or "work",
                   **({"close_cause": row["close_cause"]} if row.get("close_cause") else {}),
                   **({"close_episode": row["close_episode"]} if "close_episode" in row else {}),
                   **({"input_fp": [row["model"], row.get("effort"), row.get("climb_route"), it.get("events")]} if not ok else {}),
                   "failed": None if ok else "never started: " + (_one(text, 400) or "rc %s" % rc)}
        s.setdefault("attempts", []).append(attempt)
        if ok:
            row.update(decision="launched", unit=unit)
            if row.get("climb_route"):
                crec = st.setdefault("codex_lane", {}).setdefault("items", {}).setdefault(iid, {})
                if isinstance(crec.get("climb"), dict):
                    crec["climb"]["started_at"] = now
                    crec["climb"]["started_unit"] = unit
                tried = crec.setdefault("routes_tried", [])
                if row["climb_route"] not in tried:
                    tried.append(row["climb_route"])
            if row.get("handoff"):
                rec = row["handoff"]
                attempt["bundle_handoff"] = rec
                if rec.get("from_inbox", True):
                    row["settle_bundle"] = rec["key"], (rec["to"], "%s started as %s" % (row["kind"], unit))
            if row.get("close_handoff"):
                rec = row["close_handoff"]
                attempt["close_handoff_key"] = rec["key"]
                row["settle_close"] = (iid, "close_fix started as %s (%s)" % (unit, row.get("close_cause") or rec["kind"]))
        else:
            row.update(decision="launch_failed", why=_one(text, 300) or "rc %s" % rc)


def direct_brief_text(iid, it):
    """The short path of an open direct line (boundary 2026-12-05-direct-line): the line, and the one-line close. The
    run's footer is detached_helper's DIRECT_FOOTER (it reads the line's mark); nothing here asks for a shape."""
    return ("# Direct line %s\n\n%s\n\nThis is a known job the Conductor opened as an open line: you are its one "
            "worker, from its start to its end. Do the job, test it, commit and publish it.\n" % (iid, it.get("title") or iid))


def launch_bundle_row(cfg, st, row, items, now, do_launch, remote=None, rows=()):
    """A lead row launches its system's bundle (work_bundle.launch_bundle writes the record first). Each member gets the
    same attempt, so its own run count and stop rule read the bundle's run. Opus for a bundle of more than one (design
    section 5); a bundle of one keeps the row's model. A lead whose room is another host launches the whole bundle on
    that host (work_bundle.launch_remote: the host's own `./pipe bundle`, Opus, the host's own cap, so the attempt
    records no cap); only the members the host took get the attempt, and a `bundled` row the host left out reads
    `host_left_out` with the host's reason. remote: the ssh runner (a test's fake)."""
    import work_bundle as WB
    b = row["bundle"]
    model = row["model"] if len(b["members"]) == 1 and not b.get("host") else _role_model("builder")
    cap = row["cap"] if model == row["model"] else _setting(cfg, "%s_cap_usd" % model)
    mod = run_mod(items.get(b["members"][0]))
    why = "the Workshop Pipeline's ready tickets of %s (list_dispatch tick, %s)" % (b["system"], UNIT)
    intake = any(not items.get(i, {}).get("effect") for i in b["members"])
    if b.get("host"):
        rc, rec = WB.launch_remote(b["host"], b["system"], b["members"], why, "workshop", now=now,
                                   launched_by=UNIT, onboard=intake, **({"runner": remote} if remote else {}))
    else:
        def launcher(rec, text):
            lkw = {"env": {WB.ENV: rec["id"]}}
            if row.get("effort"):
                lkw["effort"] = row["effort"]
            if row.get("router_route"):
                lkw["env"]["RM_ROUTER_DECIDED"] = "1"
            route_why = _router_why(row)
            if route_why:
                lkw["why_chosen"] = route_why
            return do_launch(rec["lead"], model, cap, text, cfg.get("seat", "BENCH"), mod, **lkw)
        rc, rec = WB.launch_bundle(b["system"], b["members"], items, why, "workshop", now=now, launcher=launcher,
                                   launched_by=UNIT, onboard=intake)
    sti = st.setdefault("items", {})
    if rc == 2:
        row.update(decision="bundle_live", why=str(rec))
        bundle_wait_rows(row, rows)
        return
    for r in rows:
        if r is not row and r["item"] in (rec.get("left_out") or {}):
            if b.get("host"):
                r.update(decision="host_left_out", why="the sort on %s left it out of the bundle: %s" % (
                    _shown(b["host"]), rec["left_out"][r["item"]]))
            else:       # work_bundle.run_holds: a live run of its own (a hand launch) took it first
                r.update(decision="live", why="left out of the bundle: %s" % rec["left_out"][r["item"]])
    if rc == 3:         # the host launched nothing and said why (its own live bundle, its sort closed all, a refusal)
        own = (rec.get("left_out") or {}).get(row["item"])     # the lead left out too: its own row names the host's reason
        row.update(decision=rec["decision"], why=_one(rec["launch_out"], 300) + (
            "; its own: %s" % own if own else ""))
        bundle_wait_rows(row, rows)
        return
    if b.get("host"):
        cap = None
    unit = (rec.get("units") or [{}])[-1].get("unit") if rc == 0 else None
    out = str(rec.get("launch_out") or "")
    if not unit and POOL_NO in out:     # no room for its clone: a wait for every member, no attempt
        why = "at launch of work bundle %s: %s" % (rec.get("id"), _one(out[out.index(POOL_NO):], 300))
        row.update(decision="pool_full", why=why)
        bundle_wait_rows(row, rows)
        return
    for m in (rec.get("members") if unit else None) or b["members"]:
        s = sti.setdefault(m, {})
        s.pop("told", None)
        m_events = (items.get(m) or {}).get("events")
        s.setdefault("attempts", []).append({"at": now, "unit": unit, "model": model, "cap": cap, "kind": "work",
                                             **({"effort": row["effort"]} if row.get("effort") else {}),
                                             **({"host": b["host"]} if b.get("host") else {}),
                                             **({"input_fp": [model, row.get("effort"), row.get("climb_route"), m_events]} if not unit else {}),
                                             "bundle": rec.get("id"), "failed": None if unit else
                                             "never started: " + (_one(rec.get("launch_out"), 400) or "rc %s" % rc)})
    if unit:
        gone = (rec.get("left_out") or {}).get(row["item"]) if not b.get("host") else None
        row.update(decision="launched", unit=unit, model=model, bundle_id=rec["id"],
                   why="work bundle %s of %s: %d member(s), %s%s%s" % (
                       rec["id"], b["system"], len(rec["members"]), model, " on %s" % _shown(b["host"]) if b.get("host") else "",
                       "; led by %s, as this row's own ticket was left out: %s" % (rec.get("lead"), gone) if gone else ""))
    else:
        row.update(decision="launch_failed", why=_one(rec.get("launch_out"), 300))
        bundle_wait_rows(row, rows)


def _held_by(p, rows, prefix):
    """-> the pause reading `p` with `held` counted from the tick's rows: a row that reads off for that pause. A ticket
    whose row another decision took first (mod_work, closed, the pipeline's pause) is not held by it (measured
    2026-11-27: four mod: tickets of mods that do not advance were counted held, though their rows read mod_work)."""
    if not isinstance(p, dict) or "held" not in p:
        return p
    return dict(p, held=sum(1 for r in rows if r.get("decision") == "off" and str(r.get("why") or "").startswith(prefix)))


def tick(cfg, apply, fx=None, now=None, only=None):
    """One tick of the lane. The ledger is read once inside it (tick_scope.py: the events, the fold and the shard
    index that maturation's ledger questions use), and the index is kept across applied ticks in the Dispatcher's
    folder. A dry tick writes nothing, so it keeps nothing."""
    import tick_scope as TS
    kept = None
    if apply and not fx:
        import maturation_dispatch as MD
        kept = os.path.join(MD.sdir(), "kept")
    if apply and not fx and not only and not lane_off():
        import reserve_work as RW
        try:
            RW.pass_once(apply=True)
        except Exception as exc:  # a missing reserve input never blocks ordinary jobs
            print("list_dispatch: COULD NOT LOOK at reserve work: %s" % exc, file=sys.stderr)
    with TS.scope(kept_dir=kept):
        return _tick(cfg, apply, fx, now, only)


def _tick(cfg, apply, fx=None, now=None, only=None):
    fx = fx or {}
    now = time.time() if now is None else now
    d = sdir(create=apply)
    lock = None
    if apply:
        lock = open(os.path.join(d, "tick.lock"), "w")
        fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        st = _read(os.path.join(d, "state.json"), {})     # a dry tick reads it and writes nothing
        if "launch_providers" in fx:
            lp_v = fx["launch_providers"]() if callable(fx["launch_providers"]) else fx["launch_providers"]
            cfg = dict(cfg, launch_providers=lp_v)
        elif "launch_providers" not in cfg:
            import launch_providers as LP
            lp_ans = LP.read_launch_providers()
            if lp_ans.ok and lp_ans.kind == "value":
                cfg = dict(cfg, launch_providers=lp_ans.value)
        off_all = None if only else lane_off(fx)    # a run-now is the Conductor's act and reads every gate
        facts = (fx["facts"](st) if "facts" in fx else
                 gather(st, now, load_lag_s=cfg.get("load_lag_s"), keep=apply, lane_off=off_all))
        # Starts below can wait on remote launches for minutes. Publish room before any of them, keeping the
        # previous ticket rows and their date until the completed tick replaces them. Room has its own date.
        # Boundary: room-is-published-before-launches; selftest_list_dispatch.t_room_is_published_before_launches.
        machines = machine_reading(cfg, facts)
        if apply:
            previous = _read(os.path.join(d, "reading.json"), None)
            if not isinstance(previous, dict):
                previous = {"schema": 1, "apply": True, "partial": True, "at": now, "at_pac": pac(now),
                            "items": {}, "counts": {}, "launched": []}
            _write(os.path.join(d, "reading.json"), dict(previous, machines=machines, machines_at=now))
        if "bundle_handoffs" not in facts:
            facts = dict(facts, bundle_handoffs=safe_bundle_inbox(now))
        if "close_handoffs" not in facts:
            ch_newest, ch_all = safe_close_inbox(now)
            facts = dict(facts, close_handoffs=ch_newest, close_handoffs_all=ch_all)
        pending = dict(facts["bundle_handoffs"])
        pending_close = dict(facts["close_handoffs"])
        close_all = dict(facts.get("close_handoffs_all") or {i: [r] for i, r in pending_close.items()})
        settled = dict(facts.get("closed_handoffs") or {})
        attempts = {i: s.get("attempts") or [] for i, s in (st.get("items") or {}).items()}
        for iid, record in list(pending.items()):
            for attempt in attempts.get(iid, ()):
                if (attempt.get("bundle_handoff") or {}).get("key") == record["key"] and attempt.get("unit"):
                    settled[record["key"]] = record["to"], "run %s already started" % attempt["unit"]
                    del pending[iid]
                    break
        for iid, record in list(pending_close.items()):
            for attempt in attempts.get(iid, ()):
                if attempt.get("close_handoff_key") == record["key"] and attempt.get("unit"):
                    for r in close_all.get(iid, (record,)):
                        settled[r["key"]] = r["to"], "close_fix run %s already started" % attempt["unit"]
                    del pending_close[iid]
                    break
        facts = dict(facts, bundle_handoffs=pending, close_handoffs=pending_close, close_handoffs_all=close_all)
        if "account" in fx:
            account = fx["account"]()
        elif off_all:       # every row reads off before it reads the account: the gate (4.0 s) decides nothing
            account = (False, "the ticket lane is switched off (%s): the account gate was not read" % _one(off_all, 120))
        else:
            account = account_gate()
        gone = []
        if only and facts.get("items") is not None:     # the Conductor's run-now: these items, every gate
            gone = [i for i in only if i not in facts["items"]]
            only_set = set(only)
            facts = dict(facts, lane_items=facts["items"],
                         items={i: facts["items"][i] for i in only if i in facts["items"]},
                         alarm_clear_done={i: v for i, v in (facts.get("alarm_clear_done") or {}).items()
                                           if i in only_set})
        # router.binds: group ready tickets into work bundles FIRST, then ask the router once per bundle.
        import codex_lane as CL
        binds_on, _binds_why = router_binds_on(fx)
        if binds_on and not only and facts.get("items") is not None:
            try:
                takes = (fx["gemini_desktop_takes"] if "gemini_desktop_takes" in fx else CL.desktop_takes)()
            except (OSError, ValueError):
                takes = None
            codex_held, routed_bundle_members = _codex_bundle_holds(st)
            bundles, held_map, member_to_bundle, bundle_keys = ready_bundles(
                cfg, st, facts, now, takes=takes, codex_held=codex_held)
            routes, router = router_reading(st, fx, now, apply, only, bundles=bundles)
            if routes is not None:
                facts = dict(facts, router_routes=routes, router_bundles=bundles, router_held=held_map,
                             router_member_bundle=member_to_bundle, router_bundle_keys=bundle_keys,
                             routed_bundle_members=routed_bundle_members)
        else:
            routes, router = router_reading(st, fx, now, apply, only)
        # The Codex lane takes test-proven tickets and repairs Codex orders with unfinished checks.
        # A run-now (--only) is the Conductor's and goes to Claude.
        if not only and facts.get("items") is not None:
            # the switch codex_lane.MOD_BUILDS_ONLY: a Claude run on a list ticket only for claude_keeps(); read once
            # per tick. A run-now (--only) is the Conductor's act and is not held by it
            lean_on, lean_why = CL.mod_builds_only_on(fx)
            if lean_on and routes is not None:     # the plan names the provider of what it routes (_decide)
                lean_why = "on for what the router's plan does not route; the plan chooses the provider of the rest"
            st["claude_for_mod_builds"] = {"at": now, "on": lean_on, "why": lean_why}
            facts = dict(facts, claude_lean=lean_on)
        items = facts.get("items") or {}
        codex_items = (st.get("codex_lane") or {}).get("items") or {}
        reserved = {i for i in pending.keys() | attempts.keys() if i in items
                    and items[i].get("provider") in (None, "claude")
                    and (codex_items.get(i) or {}).get("state") not in ("queued", "sent", "built", "landing")
                    and (i in pending or bundle_recovery(None, attempts.get(i, ()),
                                                         (facts.get("runs") or {}).get(i) or {}, items[i]))}
        reserved |= {i for i in pending_close if i in items and items[i].get("verdict") != "fails"}
        facts = dict(facts, bundle_recovery_items=reserved)
        if reserved and isinstance(facts.get("join"), dict):
            facts = dict(facts, join={i: system for i, system in facts["join"].items() if i not in reserved})
        lane_facts, cx_rows = (facts, []) if only else CL.step(cfg, st, facts, now, fx, apply, account)
        if only and lane_facts.get("items") is not None:
            claims = {iid: CL.claim_refusal(iid, st.get("codex_lane") or {}) for iid in lane_facts["items"]}
            lane_facts = CL.take_out(lane_facts, [iid for iid, why in claims.items() if why])
            cx_rows = [{"item": iid, "decision": "codex_claim", "why": why} for iid, why in claims.items() if why]
        rows, launches = decide(cfg, st, lane_facts, now, account)
        if routes is not None:
            rows = router_sends(cfg, st, rows, routes, now, fx, apply, items=items)
        rows = cx_rows + rows
        try:
            bw_in = facts.get("block_wait")
            if only and isinstance(bw_in, dict):
                only_set = set(only)
                bw_in = {k: [e for e in (bw_in.get(k) or []) if e.get("item") in only_set]
                         for k in ("clear", "dropped", "no_end")}
            blocks_res = block_wait_step(st, bw_in, now, fx,
                                         write=apply and bool(cfg.get("enabled")) and not facts.get("paused"))
        except Exception as e:  # noqa: BLE001 - block clearing never stops the lane's own rows; the reading says it
            blocks_res = {"could_not_look": "could not look: the block pass raised %s: %s" % (type(e).__name__, _one(e, 300))}
        try:
            old = old_step(cfg, st, facts.get("old"), now, fx, write=apply and not only)
        except Exception as e:  # noqa: BLE001 - the no-home step never stops the lane's own rows; the reading says it
            old = {"could_not_look": "could not look: the no-home step raised %s: %s" % (type(e).__name__, _one(e, 300))}
        rows += [{"item": i, "decision": "not_found",
                  "why": "not an open item with an outcome check, an acceptance script, a route, or due for intake"}
                 for i in gone]
        if apply:
            execute(cfg, st, rows, launches, facts, now, fx)
            if not only and facts.get("systems") is not None:
                (fx.get("bundle_waits") or _bundle_waits)(rows, facts, now)
        # after the launches: a run it finishes now gives its clone back by its -return unit, and the next tick offers
        # its ticket again (a launch on this tick would wait inside the tick for that return)
        reaped = None
        if apply and not only:
            try:
                reaped = (fx.get("reap_chore") or reap_dead_lane_runs)(st, now, fx)
            except Exception as e:  # noqa: BLE001 - the chore never costs the lane its rows; the reading says it
                reaped = ["could not look: the dead-run chore raised %s: %s" % (type(e).__name__, _one(e, 300))]
        else:
            for r in rows:
                r["decision"] = {"launch": "would_launch", "close": "would_close", "adopt": "would_adopt",
                                 "judge": "would_judge"}.get(
                    r["decision"], r["decision"])
                r.pop("need", None)
        counts = {}
        for r in rows:
            counts[r["decision"]] = counts.get(r["decision"], 0) + 1
        # since: when each item took its decision (conductor_stops reads a stop's age from it); a decision that changes,
        # even for one tick, starts again. Only a full applied tick writes it.
        ks_old, ks = st.get("kind_since") or {}, {}
        for r in rows:
            prev = ks_old.get(r["item"])
            ks[r["item"]] = [r["decision"], prev[1] if isinstance(prev, list) and len(prev) == 2
                             and prev[0] == r["decision"] and isinstance(prev[1], (int, float)) else now]
        if apply and not only:
            st["kind_since"] = ks
            # each item's streak of ticks whose check could not look (decide reads blind_n); a launch, or any other
            # reading of the check, ends it. A dry or run-now tick neither counts nor ends it, as blind_hold
            sti = st.setdefault("items", {})
            for r in rows:
                if r.get("check_blind") and r.get("decision") != "launched":
                    sti.setdefault(r["item"], {})["blind_n"] = int((sti.get(r["item"]) or {}).get("blind_n") or 0) + 1
                elif r["item"] in sti:
                    sti[r["item"]].pop("blind_n", None)
        # a run-now (--only) tick sees part of the lane: it neither counts nor ends the streak; a dry tick writes nothing
        bh = blind_hold(st.get("blind_hold"), rows, now) if apply and not only else st.get("blind_hold")
        if apply and not only:
            st["blind_hold"] = bh
        # startable work beside free room is told once per cause (idle_room); a dry or run-now tick writes and tells
        # nothing, and keeps the last applied reading
        ir = st.get("idle_room")
        if apply and not only:
            ir, tell = idle_room(st.get("idle_room"), rows, launches, cfg, facts,
                                 {i: (v or {}).get("ready_at", now) for i, v in (st.get("items") or {}).items()}, now,
                                 account=account)
            st["idle_room"] = ir
            if tell:
                try:
                    fx.get("need", conductor_need)(tell, now)
                except Exception as e:  # noqa: BLE001 - a log that cannot be written is said on the reading, never lost
                    ir["told"], ir["tell_failed"] = None, "%s: %s" % (type(e).__name__, _one(e, 200))
        if apply and not only:
            st["router"] = router
        no_end_waits = collect_no_end_waits(facts.get("block_wait"), rows, facts, ks, now)
        rd = {"schema": 1, "router": router, "blind_hold": bh, "idle_room": ir, "at": now, "at_pac": pac(now), "apply": apply, "account": list(account), "counts": counts,
              "old": old, "blocks": blocks_res, "no_end_waits": no_end_waits,
              "pause": _held_by(facts.get("pause"), rows, PAUSE_PREFIX),
              "game_pause": _held_by(facts.get("game_pause"), rows, GAME_PAUSE_PREFIX),
              "checks": facts.get("checks"),       # the outcome checks' batch (check_once.run_many)
              "reap": reaped,                      # the dead-run chore's lines (reap_dead_lane_runs); None: it did not run
              "machines": machines, "machines_at": now,
              "launched": [{"item": r["item"], "unit": r.get("unit"), "model": r.get("model")} for r in rows
                           if r.get("decision") == "launched"],
              "items": {r["item"]: dict({k: r.get(k) for k in ("decision", "why", "model", "unit", "need", "hold_until")
                                         + (("onboard",) if r.get("onboard") else ())
                                         + (("bundle",) if r.get("bundle") else ())
                                         + (("host_no",) if "host_no" in r else ())},
                                        stage=row_stage((facts.get("items") or {}).get(r["item"]), r, now),
                                        since=ks[r["item"]][1], **_mod_fields((facts.get("items") or {}).get(r["item"]), r))
                        for r in rows}}
        if apply:
            # an entry that holds nothing is not kept (1,297 of 2,532 held nothing, 2026-12-11): every reader of an item's
            # entry reads `.get(iid) or {}`
            _write(os.path.join(d, "state.json"), dict(st, items={i: v for i, v in st["items"].items() if v})
                   if "items" in st else st)
            if not only:
                _settle_filing_handoffs(facts, rows, now)
            import handoff_record as HR
            settled.update(r["settle_bundle"] for r in rows if r.get("settle_bundle"))
            _collect_close_settlements(facts, rows, settled)
            settle_at = dt.datetime.fromtimestamp(now, dt.timezone.utc)
            for key, (receiver, act) in settled.items():
                try:
                    HR.settle(key, receiver, act, now=settle_at)
                except (OSError, ValueError) as err:
                    print("list_dispatch: could not settle hand-off %s: %s" % (key, err), file=sys.stderr)
            _write(os.path.join(d, "reading.json"), run_now_reading(
                _read(os.path.join(d, "reading.json"), None), rd, only, set(facts.get("lane_items") or ()))
                if only else rd)
            with open(os.path.join(d, "ticks.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(dict({"at": now, "counts": counts, "launched": rd["launched"]},
                                        **({"only": list(only)} if only else {}))) + "\n")
        return rd
    finally:
        if lock:
            lock.close()


def run_now_reading(prev, rd, only, lane):
    """-> the reading.json that an applied run-now (--only) tick writes. Readers (status, repairs_told, ops_watch, the
    page) take reading.json for the whole lane, so a run-now tick never replaces it with its few rows: over the last
    full applied reading `prev` it writes its rows for the items of the lane (`lane`; a not_found row is no lane item),
    the counts of the merged rows, and `run_now` {at, at_pac, items, launched}; the full tick's time and its other
    fields stay. With no full applied reading before it, it writes its own reading marked `partial`, which a reader
    of the whole lane reads as could not look. Pure. Boundary a-run-now-tick-keeps-the-whole-lane-reading."""
    mark = {"at": rd["at"], "at_pac": rd["at_pac"], "items": list(only), "launched": rd["launched"]}
    if not (isinstance(prev, dict) and prev.get("apply") and not prev.get("partial")
            and isinstance(prev.get("items"), dict) and isinstance(prev.get("at"), (int, float))):
        return dict(rd, partial=True, run_now=mark)
    out = dict(prev, items=dict(prev["items"]), run_now=mark)
    out["items"].update({i: r for i, r in rd["items"].items() if i in lane})
    counts = {}
    for r in out["items"].values():
        dec = str(r.get("decision") or "unmeasured") if isinstance(r, dict) else "unmeasured"
        counts[dec] = counts.get(dec, 0) + 1
    out["counts"] = counts
    return out


def _mod_fields(it, row):
    """A mod_work row names its mod and the ticket's own dated wait (conductor_stops: a resting mod's tickets)."""
    if row.get("decision") not in ("mod_work", "walk_wait") or not isinstance(it, dict):
        return {}
    mw = it.get("mod_work") if isinstance(it.get("mod_work"), dict) else {}
    return {"mod": mw.get("mod"), "wait_until": it.get("wait_until")}


# A gate that holds a startable ticket while a host it fits has a free lane slot (boundary design/specs/2026-11-23-list-
# dispatch/boundary.md idle-room-beside-startable-work-is-told; item
# RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING: 2026-11-28 7:45 PM PST seven tickets sat
# in bundle_hold up to 4 h while both machines had free slots, and nothing told).
IDLE_GATES = ("slots_full", "bundle_hold", "machine_load", "pool_full")
# budget: danger=a line for each ticket that is ready for one tick before the lane starts it (the lane ticks every 10
# budget: min, and a ready row waits up to two ticks for a slot or its bundle); ends no work: the line waits, nothing stops
IDLE_ALARM_S = 1800


def archmagi_room(cfg, facts, *, account=(True, ""), live_total, new, clone_exists=True, mod_path=None, host=None):
    """-> {"gate", "why", ...}: the room a launch takes on Archmagi, through the gates in the order that every start
    asks them: the account gate, the machine's own load line (an advancing mod's path ticket keeps its own slots under
    the alarm line: `mod_path`), the lane's slots (slot_free) and the clone pool (a run whose clone is not there yet).
    gate: None when there is room, else "account_hold", "machine_load", "slots_full" or "pool_full", with `why`.
    Also: load_cnl (the load line could not be read), path_pass (the text when the path's slots passed it) and cnl
    (a slot count made on a reading that could not be taken). `host`: a host already took the launch, so Archmagi's
    room is not asked. The one answer of the tick's rows, of `room` (kind and onboard bundles) and of `free_room`.
    Pure but for the pool walk (pool_of, once a tick)."""
    over, owhy, ocnl = machine_load(cfg, facts.get("load"), facts.get("cores"))
    out = {"gate": None, "why": None, "load_cnl": ocnl, "path_pass": None, "cnl": None}
    if host:
        return out
    if not account[0]:
        out.update(gate="account_hold", why=account[1] or "the account gate holds launches")
        return out
    if over and mod_path:      # an-advancing-mod-path-ticket-starts-at-the-load-line: its own slots, under the alarm line
        pok, pwhy = path_room(cfg, facts.get("load"), facts.get("cores"), live_total)
        if pok:
            over, out["path_pass"] = False, "%s (%s)" % (pwhy, _one(mod_path, 160))
        else:
            owhy = "%s; on the path of an advancing mod (%s), but %s" % (owhy, _one(mod_path, 160), pwhy)
    if over:
        out.update(gate="machine_load", why=owhy)
        return out
    if not out["path_pass"]:
        recent = facts.get("recent")
        free, full = slot_free(cfg, live_total, new, facts.get("load"),
                               recent=0 if recent is None else recent.value if recent.ok else None)
        if not free and recent is not None and not recent.ok:
            full += " (%s)" % recent
        if not free:
            if cfg.get("load_line") and (facts.get("load") is None or (recent is not None and not recent.ok)):
                # no spare room was counted only because a reading could not be made, not because the room is used
                out["cnl"] = ("the load average could not be read" if facts.get("load") is None else recent.cause)
            out.update(gate="slots_full", why=full)
            return out
    if not clone_exists and pool_of(facts):     # Archmagi's pool: a host run makes its clone there
        out.update(gate="pool_full", why=pool_of(facts))
    return out


def free_room(cfg, facts, rows, launches, account=(True, "")):
    """-> {"Archmagi": True?, host: True?}: the lane rooms left free after this tick's launches. Archmagi: not at its
    machine line, no pool refusal, and its own slots or spare load free (slot_free, counting the tick's Archmagi
    launches); a host of cfg["hosts"]: host_room with the tick's launches placed there. A reading that cannot be made is
    no room (host_room, slot_free). Pure."""
    ids = set(launches)
    started = [r for r in rows if r["item"] in ids and r.get("decision") not in ("launch_failed",)]
    placed, arch = {}, 0
    for r in started:
        if r.get("host"):
            placed[r["host"]] = placed.get(r["host"], 0) + 1
        else:
            arch += 1
    out = {}
    if cfg.get("hosts"):
        host, _w = host_room(cfg, facts.get("hosts"), placed)
        if host:
            out[host] = True
    if archmagi_room(cfg, facts, account=account, live_total=own_live(facts) + arch, new=arch,
                     clone_exists=False)["gate"] is None:
        out["Archmagi"] = True
    return out


def idle_room(prev, rows, launches, cfg, facts, ready_at, now, line_s=IDLE_ALARM_S, account=(True, "")):
    """-> (block, tell): the tick's reading of startable work beside free room, and the Needs Conductor text to write now
    or None. A ticket counts when its row reads a room gate (IDLE_GATES), it has been ready over line_s (ready_at), and
    a free room fits it: Archmagi free fits any ticket; a host free fits one that the host does not refuse (`host_no`
    names no reason for that host) and that is not `local_only` (a kind bundle).
    One line per cause: the cause is the free rooms and the gates; the same cause on the next tick tells nothing, a
    new cause or the cause back after a clear tells again. block: {"n", "minutes", "free", "tickets", "key", "since",
    "told", "at"}; ops_watch reads n (OPS_LANE_HOLDS_STARTABLE_WORK_BESIDE_IDLE_ROOM). Pure."""
    free = free_room(cfg, facts, rows, launches, account)
    old = []
    for r in rows:
        if r.get("decision") not in IDLE_GATES or str(r["item"]).startswith("-"):
            continue
        w = now - float(ready_at.get(r["item"], now))
        fits = [h for h in sorted(free)
                if h == "Archmagi" or not (r.get("local_only") or (r.get("host_no") or {}).get(h))]
        if w >= line_s and fits:
            old.append((w, r, fits))
    if not old:
        return {"n": 0, "minutes": 0, "free": sorted(free), "at": now}, None
    old.sort(key=lambda x: (-x[0], x[1]["item"]))
    hosts = sorted({h for _w, _r, f in old for h in f})
    gates = sorted({r["decision"] for _w, r, _f in old})
    key = "%s#%s" % ("+".join(hosts), "+".join(gates))
    p = prev if isinstance(prev, dict) and prev.get("n") else {}
    same = p.get("key") == key
    block = {"n": len(old), "minutes": int(old[0][0] // 60), "free": hosts, "key": key,
             "since": p.get("since", now) if same else now, "told": p.get("told") if same else None, "at": now,
             "tickets": [{"item": r["item"], "gate": r["decision"], "waited_min": int(w // 60),
                          "why": _one(r.get("why"), 200)} for w, r, _f in old[:8]]}
    if same and p.get("told"):
        return block, None
    block["told"] = now
    text = ("the Workshop lane holds %d startable ticket(s) for over %d min while %s %s a free lane slot that fits them: "
            "%s%s | not recovered: each tick's gates held them, and the room stayed free | smallest act: read `python3 "
            "src/RimMandrake/rimflow/list_dispatch.py status`, repair the gate that it names (a pipeline defect), or start "
            "one now with `list_dispatch.py tick --apply --only <ID>`" % (
                len(old), line_s // 60, " and ".join(hosts), "has" if len(hosts) == 1 else "have",
                "; ".join("%s (%s %d min: %s)" % (t["item"], t["gate"], t["waited_min"], _one(t["why"], 140))
                          for t in block["tickets"][:5]),
                " and %d more" % (len(old) - 5) if len(old) > 5 else ""))
    return block, text


def blind_hold(prev, rows, now):
    """-> the streak of applied ticks in a row that held work on a could-not-look: {"passes": n, "since", "held": the
    count of items held this tick, "gate": decision of the first, "cause": its reading that could not be made, "items":
    the first few}. passes 0 when this tick held nothing on one. ops_watch reads it from reading.json and raises
    OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK past its line (design/specs/2026-11-23-list-dispatch/boundary.md
    §a-gate-held-on-could-not-look-is-told)."""
    held = [r for r in rows if r.get("could_not_look")]
    if not held:
        return {"passes": 0, "held": 0, "at": now}
    prev = prev if isinstance(prev, dict) and isinstance(prev.get("passes"), int) and prev["passes"] > 0 else {}
    first = held[0]
    return {"passes": prev.get("passes", 0) + 1, "since": prev.get("since", now), "at": now, "held": len(held),
            "gate": "list_dispatch %s" % first.get("decision"), "cause": _one(first["could_not_look"], 300),
            "items": [r["item"] for r in held[:4]]}


def row_stage(it, row, now):
    """-> the Workshop Pipeline stage of one tick row, from list_pipeline.stage_of over the tick's own facts (the page calls
    the same function over the ledger, design/specs/2026-11-23-list-stage-view/boundary.md)."""
    import list_pipeline as LP
    if not it:
        return "unmeasured"         # the blind row, or an --only id that is not an item of the lane
    dec = row.get("decision")
    waits = None
    if it.get("waits_on"):
        waits = {"on": ", ".join(it["waits_on"]), "resumes": "%s closes" % " and ".join(it["waits_on"]), "until": None}
    elif it.get("wait_until"):
        waits = {"on": "a date: %s" % _one(it.get("wait_reason") or "no reason given", 90),
                 "resumes": "the date %s" % pac(it["wait_until"]), "until": it["wait_until"]}
    elif it.get("blocked"):
        waits = {"on": "a block: %s" % _one(it.get("blocked_reason") or "no reason given", 90),
                 "resumes": "the block is lifted", "until": None}
    live = dec in ("live", "launched", "claimed", "in_bundle") or bool(row.get("live_run"))
    f = {"state": it.get("state"), "effect": it.get("effect"), "verdict": LP.lane_verdict(dec, bool(it.get("effect"))),
         "route": it.get("route"), "waits": waits,
         "run": ("live_work" if it.get("effect") else "live_shape") if live else None,
         "stopped": dec == "stopped", "note": "%s: %s" % (dec, _one(row.get("why"), 140)),
         "mod_work": it.get("mod_work")}
    return LP.stage_of(f, now)["stage"]


def _pause_line(p):
    if not isinstance(p, dict):
        return "code review pause: UNMEASURED (the reading carries none)"
    if p.get("could_not_look"):
        return p["could_not_look"]
    if not p.get("on"):
        return "code review pause: off"
    return "%s%s; %d ticket(s) held" % (PAUSE_PREFIX, p.get("reason"), p.get("held") or 0)


def _game_pause_line(p):
    if not isinstance(p, dict):
        return "game work pause: UNMEASURED (the reading holds no game_pause)"
    if p.get("could_not_look"):
        return p["could_not_look"]
    if not p.get("on"):
        return "game work pause: off"
    return "%s%s; advancing: %s; %d ticket(s) held" % (GAME_PAUSE_PREFIX, p.get("reason"),
                                                      ", ".join(p.get("advancing_mods") or []) or "none", p.get("held") or 0)


def _game_status():
    """`pause game status`: the setting now, and the count of held tickets of the last applied tick. -> rc (2 when that
    count is unmeasured)."""
    now = game_pause_reading({})
    if now.get("could_not_look"):
        print(now["could_not_look"])
        return 2
    head = ("game work pause: on; reason: %s; advancing: %s" % (now.get("reason"), ", ".join(now.get(
        "advancing_mods") or []) or "none")) if now.get("on") else "game work pause: off"
    p = os.path.join(sdir(create=False), "reading.json")
    rd = _read(p, None)
    gp = (rd or {}).get("game_pause") if isinstance(rd, dict) else None
    if not isinstance(gp, dict) or not isinstance(gp.get("held"), int):
        print("%s; held: UNMEASURED (%s holds no game pause count of an applied tick)" % (head, p))
        return 2
    print("%s; %d ticket(s) held at the last applied tick (%s)" % (head, gp["held"], rd.get("at_pac") or "-"))
    return 0


def _claude_status():
    import control as C
    try:
        cfg = load_cfg(CFG_PATH)
        if not isinstance(cfg, dict):
            raise ValueError("list_dispatch.json needs a settings object")
        reason = claude_pause_reason(cfg)
    except (OSError, ValueError, C.Unreadable, C.Refused) as e:
        print("Claude start pause: UNMEASURED (%s)" % e)
        return 2
    print(reason or "Claude start pause: off")
    return 0


def _print(rd):
    print(_pause_line(rd.get("pause")))
    print(_game_pause_line(rd.get("game_pause")))
    for iid, r in rd["items"].items():
        print("%-64s %-16s %s" % (iid, r["decision"], _one(r.get("why"), 170)))
    no_end = rd.get("no_end_waits") or []
    if no_end:
        print("waits with no end event (%d):" % len(no_end))
        for w_entry in no_end:
            print("  %-64s no end event  age %s  %s" % (
                w_entry["item"], w_entry.get("age") or "COULD NOT LOOK", _one(w_entry.get("why"), 140)))
    for line in rd.get("reap") or []:
        print("dead-run chore: %s" % _one(line, 300))
    print("list_dispatch %s at %s: %d item(s); %s" % ("tick" if rd.get("apply") else "dry tick", rd["at_pac"],
                                                     len(rd["items"]),
                                                     ", ".join("%s %d" % kv for kv in sorted(rd["counts"].items()))))
    rn = rd.get("run_now") if isinstance(rd.get("run_now"), dict) else None
    if rd.get("partial"):
        print("PARTIAL: this reading holds only the run-now tick of %s (%s); no full tick reading lies under it, so it "
              "says nothing about the rest of the lane" % ((rn or {}).get("at_pac") or "-", ", ".join((rn or {}).get(
                  "items") or [])))
    elif rn:
        print("run-now tick at %s took %s; its rows are merged into the full tick above"
              % (rn.get("at_pac") or "-", ", ".join(rn.get("items") or [])))


def drain_hand_queue(drain=None):
    """The hand queue's drain, before the lane's own starts: the Conductor's hand launches refused for machine load or
    full slots start here, oldest first, when a host has room (hand_queue.py; page
    design/specs/2026-12-15-hand-launch-queue/boundary.md). A drain that raises is said and the lane tick goes on."""
    try:
        if drain is None:
            import hand_queue
            drain = hand_queue.drain
        return drain()
    except Exception as e:  # noqa: BLE001 - the lane's tick never stops for the hand queue
        return "hand queue: DRAIN FAILED (%s: %s); the lane tick goes on" % (type(e).__name__, e)


def main(argv=None):
    import ledger_index     # every read and fold of the ledger here is the machine's kept current state (equal to a
    ledger_index.share()    # whole read and fold; design/specs/2026-12-12-ledger-current-state/boundary.md)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--apply", action="store_true", help="act and write state; without it, a dry pass")
    t.add_argument("--only", nargs="+", metavar="ID", help="the Conductor's run-now: decide only these items (every "
                                                          "gate and slot still applies)")
    sub.add_parser("status")
    pz = sub.add_parser("pause", help="code review: on|off|show; game work: game on|off|status; "
                                      "Claude starts: claude on|off|status")
    pz.add_argument("words", nargs="+", metavar="[game|claude] on|off|show|status")
    pz.add_argument("--why", help="the reason, written in the setting (on)")
    c = sub.add_parser("clear")
    c.add_argument("item")
    c.add_argument("--why", required=True)
    o = ap.parse_args(argv)
    if o.cmd == "tick":
        if o.apply and not o.only:
            print(drain_hand_queue())
        _print(tick(load_cfg(), o.apply, only=o.only))
        return 0
    if o.cmd == "status":
        pause_rc = _claude_status()
        try:
            rd = saved_status()
        except (OSError, ValueError):
            print("UNMEASURED: no reading yet at %s" % os.path.join(sdir(create=False), "reading.json"))
            return 2
        _print(rd)
        return pause_rc
    if o.cmd == "pause":
        targets = {"game": (GAME_PAUSE_KEY, "game work", _game_status),
                   "claude": (CLAUDE_PAUSE_KEY, "Claude start", _claude_status)}
        target = targets.get(o.words[0])
        mode = o.words[-1]
        modes = ("on", "off", "show", "status") if target else ("on", "off", "show")
        if len(o.words) != (2 if target else 1) or mode not in modes:
            print("REFUSED: pause takes on|off|show, game on|off|status, or claude on|off|status; got %r"
                  % " ".join(o.words))
            return 2
        if target and mode in ("status", "show"):
            return target[2]()
        if mode == "show":
            print(_pause_line(pause_reading({})))
            return 0
        key, label = target[:2] if target else (PAUSE_KEY, "code review")
        S = _store_settings()
        import control as C
        prefix = "ticket_lane.%s" % key
        try:
            was_on = S.setting("%s.on" % prefix)
            want_on = mode == "on"
            changes = {"%s.on" % prefix: want_on}
            if o.why:
                changes["%s.reason" % prefix] = o.why
            if want_on and not was_on:
                changes["%s.since" % prefix] = dt.datetime.fromtimestamp(time.time(), PAC).isoformat(timespec="seconds")
            elif not want_on:
                changes["%s.since" % prefix] = ""
            act = S.set_values(changes, o.why)
        except (C.Refused, C.Unreadable) as e:
            print("REFUSED: %s" % e)
            return 2
        print("%s pause %s in the control store (%s, rev %d); it binds immediately" % (
            label, mode, act["id"], act["rev"]))
        return 0
    # The tick's lock: an applied tick reads state.json, decides for minutes and writes its copy back, so a clear written
    # in between was lost (2026-11-27 10:10 AM PST). The clear waits for a running tick and writes on top of its state.
    with open(os.path.join(sdir(), "tick.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        p = os.path.join(sdir(), "state.json")
        st = _read(p, {})
        s = st.setdefault("items", {}).setdefault(o.item, {})
        s["cleared"] = s.get("cleared", []) + [{"at": time.time(), "why": o.why, "attempts": s.get("attempts") or []}]
        s.pop("told", None)
        s.pop("close_refused", None)
        s["attempts"] = []
        _write(p, st)
    print("CLEARED %s: the next tick may launch one more run (earlier attempts kept under `cleared`)" % o.item)
    return 0


if __name__ == "__main__":
    sys.exit(main())
