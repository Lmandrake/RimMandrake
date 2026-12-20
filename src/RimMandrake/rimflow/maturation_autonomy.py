#!/usr/bin/env python3
"""maturation_autonomy.py: the layer of the Dispatch step that leaves no mod waiting on the Conductor's hand.

Item RIMMANDRAKE_AUTOMATE_MATURATION_HAND_STEPS_MODS_SAT_WAITING. The owner, 2026-11-15: "we're not going to just
manually frog walk things along anymore. It's taking days because you let things sit. Get the automation going so things
can keep moving even if that means we have to pause them to fix something. But at least then it's paused animation
instead of manual replication of no automation."

maturation_dispatch.decide() still makes the per-stage decision; resolve() runs after it, on the same tick, and gives
every mod exactly one class:
  launch   a run starts this tick: a builder, a blind judge or a live driver (decide's own), a STEWARD run (the
           Conductor's old hand step: confirm an exit it reads, route a not-met visit's failed lines back as named items,
           advance a mod whose exit tests all pass, the locked-change chain), or a FIXER on a road-back item
  wait     on a named running unit, a busy game driver (queue order recorded), a held bridge, full slots, an account
           hold, a settling run, or the Designer's own launcher
  paused   the pipeline stops that mod and says why and what un-pauses it; ops_watch raises ONE alarm with a fixed id
           (OPS_MATURATION_MOD_PAUSED) while any mod is paused, so a repeat reopens it; a pause whose cause is a
           filed open fix item (coverage stopped, or a Designer blocked on a named item) launches that item's one
           fixer run itself (_stop_tickets), and stays paused meanwhile
  rested   a passed version: nothing runs and nothing is asked; the next version opens only on his answer to its
           scope proposal page, which the Conductor brings him
  owner    a stop that is genuinely his (his walk, a Designer turn waiting on him, a lock
           with recorded evidence against 0.1.0): a ready-to-ask card text goes in the Conductor log once, and it
           quotes the evidence (his Evidence-for-Ask ruling, 2026-11-15)
A new mod whose concept tree is locked and whose Design Version is not is LOCKED AT 0.1.0 BY THE PIPELINE (autolock:
locked_by "pipeline", per_ruling M.EVIDENCE_FOR_ASK, one delegated record in his daily digest) unless version_evidence()
reads recorded evidence that 0.1.0 is wrong; only then does it go to him, with that evidence in the card.
A steward or fixer run is tried ONCE per state (its key); if it ends and the state has not moved, the mod is PAUSED,
never retried (the owner's condition, 2026-11-14: "As long as we don't have automated loops rejecting/cycling things,
we can't get into too much trouble."). A launch that never started on a TRANSIENT fault (a git lock, its item not yet
on origin/main: transient()) is not a run: the next tick tries it again on the same item, up to launch_tries (3), then
PAUSED naming the count and the last fault (RIMMANDRAKE_RETRY_STEWARD_LAUNCH_GIT_LOCK_COUNTED_AS_SPENT).
`maturation_dispatch.py clear MOD` releases a mod's never-launched keys and its ended runs outside an open road back. A mod in `wait` with nothing named running, or with no class, for stalled_min
(10) raises maturation.stalled (OPS_MATURATION_MOD_STALLED).

Never: certify, lock (except the autolock above), loosen a bar, take the bridge or a game, launch on a mod with a
live unit. Convergent or Divergent is the Conductor's call. The steward brief says so, and a steward is opus (judging another agent's work, Agent_Policy.md).
Selftest: selftest_maturation_autonomy.py.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import maturation as M          # noqa: E402
import pipeline_control as PC   # noqa: E402  the one control store (`pipe`)
import control_settings as CS  # noqa: E402
import role_launch as RL         # noqa: E402  a cap's one dollar edge: --budget-usd
import report_cards as RC        # noqa: E402  a stage is a report card: a program completes it (autocard)
from enomem_read import read_file  # noqa: E402

UNM = "UNMEASURED"
EXCLUDE_MARKER = ".maturation-exclude"      # a concept folder holding it is never discovered (test fixtures)
WAIT = {"live", "settling", "driver_busy", "bridge_held", "slots_full", "slots_unknown", "account_hold", "designer_wait",
        "whole_job_queued", "pool_wait", "load_wait",
        "queued", "launch_retry", "upstream_wait", "certificate", "launch_wait", "no_game_free",
        "repairing",     # the tick's own repair run on a fault of form (form_fault): a named wait, never a pause
        "road_back_wait",   # every open item of the stage record's road back is on a dated wait (road_back_decide)
        # a stopped visit's driver carried on by its own continuation step (maturation_dispatch.carry_on_act;
        # design/specs/2026-12-13-tick-carries-stopped-visit-on/boundary.md): a named wait, never a pause
        "carry_on", "carried_on", "carry_waits"}
# a launch that never started on one of these is retried (measured 2026-11-15: a git index.lock at publish, then the
# launcher's "not on origin/main" refusal, read as a spent steward run; 2026-12-13: land.sh push-race exhaustion on
# Ignition's walk look, RIMMANDRAKE_REPAIR_IGNITION_FORM_REFUSAL_AT_THE_RUN_TWELVE)
TRANSIENT = re.compile(r"index\.lock|is not on origin/main|ingest\.lock stayed busy|publish stopped|another "
                       r"ingest/publish holds|systemd-run did not answer|push rejected \d+ times: origin keeps moving")
# a refusal no retry can pass: the clone is held by a run whose finish never ran (detached_helper.clone_holders). It
# read transient when the filing's own publish line said "publish stopped", and three tries went in two minutes
# (RIMMANDRAKE_UNSTICK_DISPATCH_CLONE_PUBLISH_LINT_REFUSES_HEAD, 2026-11-16)
NEVER_TRANSIENT = re.compile(r"finish step never ran")


# a refusal whose cause ends by itself: the account drain before a planned switch (detached_helper.drain_refusal) and
# launch_mod's WAIT_MARK (a held bridge, his hold on the game). It is no system fault and spends no try: the tick
# waits and launches the same thing again (design/specs/2026-11-20-launch-refusal-wait-and-deploy/boundary.md)
# ... and control's admission refusal (a `./pipe` stop or limit someone chose: it ends when they lift it)
# ... and scratch_clone.pool_admit's refusal (the pool is at its clone count, over its GB line, or under its disk floor):
# it ends when a run returns its clone or disk frees, which the next launch reuses without that check; an unreadable floor
# config (`the pool's disk floor ... cannot be read`) stays a fault of form; the pool's own alarm (disk.pool_breach) owns
# a pool that never frees (RIMMANDRAKE_UNBLOCK_PYRE_VISIT_SIX_HELD_BY_AN_ART_PICK_THAT_IS_HIS; GimmeSomeSlack on Steve2,
# 2026-12-13, RIMMANDRAKE_REPAIR_GIMMESOMESLACK_FORM_REFUSAL_AT_THE_RUN_SEVEN)
# ... and control's switch read by a lane that sends work (control.off_text: "OFF (<scope>, act ct_N at ...)"), and the
# work router's wait for a slot of the stated model ("stated model opus waits: ...: no free Claude slots"). Each ends when
# the switch is lifted or a slot frees. Read as faults of form they owed a repair run that had nothing to repair:
# ExplosiveKnockback sat 85 min at `repairing` on 2026-12-11, its Codex send refused by the ticket lane switch, then the
# repair run of that refusal refused three times for a Claude slot, after a50812467b93 had removed the refusal
# ... and the work router's refusal of a pinned machine whose host wait holds ("pinned machine <host> is closed: ..."),
# or any Claude slot wait (": no free Claude slots"), or a machine at its load line ("... is at or over the machine's
# line"): each comes from _claude_wait_reason (slots, load, account line, disk floor, pause, route mark) and ends when
# room returns. Pyrelands read `repairing` on load line (2026-12-12 4:39 AM PST) and on "pinned machine Archmagi is
# closed: Archmagi: no free Claude slots" (2026-12-13 12:04 AM PST, RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_FOURTEEN)
# ... and the ticket lane's Claude start pause ("Claude start pause: on (...)", list_dispatch.claude_pause_reason): when
# work_router._route_offer_core pauses every candidate host for claude_pause, it joins "<host>: Claude start pause: on
# (...)" directly before the pinned-machine or stated-model wait prefix. It is a deliberate stop chosen by the owner or
# Conductor and ends when lifted (DirectSun in_game, 2026-12-16 12:00 PM PST,
# RIMMANDRAKE_REPAIR_DIRECTSUN_FORM_REFUSAL_AT_THE_RUN_THREE). An unreadable pause config ("Claude start pause:
# UNMEASURED (...)") stays a fault of form because a corrupt setting does not clear by itself.
# ... and the user's hold on a machine ("<machine> is closed to new launches by ...", machine_closed.CLOSED_MARK): it ends
# when he lifts it, and a repair run has nothing to repair (design/specs/2026-12-12-machine-closed/boundary.md)
WAIT_REFUSAL = re.compile(r"ACCOUNT GATE \(|is (?:draining|out) \(switching plan notice|REFUSED \S+ by control:"
                          r"|POOL REFUSED: (?:pool (?:full|at )|disk floor:)"
                          r"|\bOFF \([^()]*\bact ct_\d+ at |\bstated model \S+ waits: |\bpinned machine \S+ is closed: "
                          r"|\bClaude start pause: on \(|: no free Claude slots\b|is at or over the machine's line"
                          r"|is closed to new launches by|%s"
                          % re.escape(M.WAIT_MARK))


# detached_helper.clone_holders' refusal of a clone a LIVE run holds ("run U is running in it ... launch again after
# that") ends by itself when that run returns the clone: a wait, never a fault of form
# (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_FIVE). A holder that never ends by itself (a dead run, a return
# that kept the clone) beside it keeps the whole refusal a fault of form, with its own repair.
CLONE_LIVE = re.compile(r"refused: clone \S+ is held: run \S+ is (?:launching|running) in it")
CLONE_STUCK = re.compile(r"is recorded running but its unit is gone|finished but its return did not give the clone back")


def wait_refusal(text):
    """-> True when a launch's refusal text names a cause that ends by itself (WAIT_REFUSAL; a clone only a live run
    holds, CLONE_LIVE), or rimflow refused the
    tick's own item name (name_refusal): that is the namer's defect, not a system fault, and the next tick names the item
    again against a fresh known set (RIMMANDRAKE_FIX_TICK_NAMER_RUN_THREE_NAME_TOO_LONG: three such refusals paused
    GimmeSomeSlack, 2026-11-20 about 11 PM PST)."""
    t = str(text or "")
    return bool(text) and bool(WAIT_REFUSAL.search(t) or name_refusal(text)
                               or (CLONE_LIVE.search(t) and not CLONE_STUCK.search(t)))


NAME_REFUSAL = re.compile(r"spawn refused: .*is not a new-style item name")     # cli._mint_or_die's refusal head


def name_refusal(text):
    """-> True when the text is rimflow's refusal of the item name the tick itself built (file_and_publish's
    "spawn refused: ... is not a new-style item name")."""
    return bool(text) and bool(NAME_REFUSAL.search(str(text)))


def transient(text):
    """-> True when a launch failure's text names a transient fault (a lock, an unpublished shard, a silent
    systemd-run that left no unit), and no refusal a retry cannot pass."""
    return bool(text) and bool(TRANSIENT.search(str(text))) and not NEVER_TRANSIENT.search(str(text))


def releasable(s, key, x):
    """-> True when `clear` may release book entry x: it never launched, or it ended outside the open road back and
    no closed road back re-keyed after it (those keys are the road back's own record)."""
    if not isinstance(x, dict):
        return False
    if x.get("failed") and not x.get("unit"):
        return True
    if x.get("road_back_closed"):
        return False
    rb = s.get("road_back") or {}
    book = s.get("steward") or {}
    opener = next((k for k, v in book.items() if isinstance(v, dict) and v.get("item") == rb.get("caused_by")), None)
    return not (opener and str(key).split("|")[:4] == opener.split("|")[:4])


LAUNCH = {"launch", "launched", "would_launch"}
# a Conductor hold stands: nothing automatic is routed past it, a road-back fixer included
# (RIMMANDRAKE_HONOUR_CONDUCTOR_HOLD_ROAD_BACK_FIXER_IGNORED_IT)
HOLDS = {"held"}
# a stop someone chose: class planned, never an alarm. "waiting" is maturation_dispatch.count_gate's mod after the count
# of mods at once, a control parameter (selftest_maturation_autonomy.count_wait_checks)
PLANNED = {"pipeline_paused", "disabled", "designer_first_run", "waiting"}
STEWARD_ON = {"hand_step", "ready", "exit_met", "exit_not_met", "batch_fix"}
OWNER_STAGES = {"his_walk": "his live walk (Stage 8): the version passes on his words alone"}
# A passed version rests (spec: "pass record written; the mod rests"). Nothing here opens its next version: the version
# opens only on his answer to the scope proposal page, which the Conductor brings him (owner 2026-11-26,
# standing_rulings.md §Mod Design Versions); `maturation.py next-version` refuses without that recorded answer.
RESTED = ("the version passed and the mod rests; its next version opens only on his answer to the Designer's scope "
          "proposal page (version/next_version/scope_proposal_<version>.md), which the Conductor brings him; then "
          "`maturation.py next-version`")
CHAIN_AFTER = ("coverage_release", "coverage_stop", "lock")
ROAD_BACK_STAGES = ("offline_build", "blind_challenge", "in_game")


def _h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:8]


def _iso_ts(s):
    try:
        import datetime as dt
        return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


# ---- discovery: a concept the Designer is working is seen, seeded when it has no record ------------------------------

def discovered(root):
    """-> concept folders under design/concepts with a stage.json (the Designer works them) and no EXCLUDE_MARKER."""
    d = os.path.join(root, "design", "concepts")
    out = []
    for m in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = os.path.join(d, m)
        if os.path.isfile(os.path.join(p, "stage.json")) and not os.path.exists(os.path.join(p, EXCLUDE_MARKER)):
            out.append(m)
    return out


def seed_and_land(root, mod):
    """Seed the mod's maturation record in this clone and land it (land.sh -m: a temp index, nothing else touched)."""
    rec, made = M.seed_mod(root, mod)
    if not made:
        return "had a record"
    import designer_stage as DS
    try:
        p = subprocess.run([DS.LAND, "-m", "maturation: seed %s's stage record (Dispatch step, a Designer concept with "
                            "no record)" % mod, "design/concepts/%s/%s" % (mod, M.RECORD)], cwd=root,
                           capture_output=True, text=True, timeout=21600, env=dict(os.environ, LAND_REPO=root))  # budget: class=publish
    except subprocess.TimeoutExpired as e:      # the same cleanup as a refusal (RIMMANDRAKE_CLEAN_SEED_RECORD_WHEN_LANDING_TIMES_OUT)
        p = subprocess.CompletedProcess(e.cmd, 124, "", "timed out after %ss" % e.timeout)
    except OSError as e:    # land.sh could not start (RIMMANDRAKE_CLEAN_SEED_RECORD_WHEN_LAND_CANNOT_START)
        p = subprocess.CompletedProcess(DS.LAND, 126, "", "%s: %s" % (type(e).__name__, e))
    if p.returncode:
        # the record made here never reached origin/main: remove it, so the next tick seeds again (a kept one read as
        # "had a record" and its seed_refused stood for good; RIMMANDRAKE_RETRY_SEED_LANDING_LOCAL_RECORD_KEPT_REFUSAL)
        try:
            os.remove(os.path.join(M.mod_dir(root, mod), M.RECORD))
        except OSError:
            pass
        raise RuntimeError("land.sh exited %d: %s" % (p.returncode, p.stderr.strip()))
    return (p.stdout.strip().splitlines() or ["PUBLISHED ?"])[-1]


def widen(root, cfg, st, apply, fx=None):
    """-> cfg with the discovered concepts appended to `advancing` (seeding each with no record, only with apply), and
    the in-game candidates ordered by how long they have queued (fair across mods: the one live game goes to the
    longest waiter). Seed refusals are kept in st for resolve() to PAUSE on."""
    fx = fx or {}
    cfg = dict(cfg)
    adv = list(cfg.get("advancing") or [])
    orig = set(adv)
    found = fx["discovered"]() if "discovered" in fx else discovered(root)
    seed = fx.get("seed", seed_and_land)
    st.setdefault("seed_refused", {})
    import mod_owner_hold as OH
    try:
        held = OH.load()
    except OH.Unreadable:   # the control store cannot be read: seed nothing (the tick holds every mod and says why)
        held = {OH.key(m): None for m in list(found) + adv}
    for m in found:
        if m not in adv:
            adv.append(m)
        if m in held:
            continue        # the owner holds it (mod_owner_hold.py): not seeded; the tick lists it HELD BY OWNER
        if not os.path.isfile(os.path.join(root, "design", "concepts", m, M.RECORD)) and apply:
            try:
                st["seed_refused"].pop(m, None)
                st.setdefault("seeded", {})[m] = seed(root, m)
            except Exception as e:   # noqa: BLE001
                st["seed_refused"][m] = "%s: %s" % (type(e).__name__, e)
    q = st.get("ingame_queue") or {}
    # Keep advancing mods ahead of discovered non-advancing concepts so a waiting mod in ingame_queue cannot take a
    # slot ahead of an advancing mod before one_mod_gate runs.
    adv.sort(key=lambda m: (0 if m in orig else 1, 0 if m in q else 1, q.get(m, 0)))     # stable among the rest
    cfg["advancing"] = adv
    return cfg


# ---- the Designer lane and the locked-change chain -------------------------------------------------------------------

def designer_state(root, mod):
    """-> stage.json, with the titles of record.json's asks under "_asks" (for an owner card), or None."""
    try:
        with open(os.path.join(root, "design", "concepts", mod, "stage.json"), encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(st, dict):    # a wrong-shaped file is unreadable, never a crash of the tick
        return None
    import run_void     # the standing voids, as designer_stage.load_state reads them
    run_void.sync_stage(st)
    try:
        with open(os.path.join(root, "design", "concepts", mod, "record.json"), encoding="utf-8") as f:
            st["_asks"] = [a.get("title") or a.get("id") for a in json.load(f).get("asks") or [] if isinstance(a, dict)]
    except (OSError, ValueError, AttributeError):
        pass
    return st


# The Designer's Dispatcher lanes: Claude's and Codex's (dispatcher_schedule.json, item
# RIMMANDRAKE_DRAFT_BIOME_DESIGNER_PASSES_WITH_CODEX_BEFORE_RESET); a reader of one lane alone calls a Codex run "nothing".
DESIGNER_ROLES = ("Designer", "DesignerCodex")


def designer_unit(mod, tail=600):
    """-> the Dispatcher's Designer role unit live on this concept, or None: the newest Designer launch for
    design/concepts/<mod> in the Dispatcher's journal, if systemd says it is active."""
    try:
        import doorbell
        lines = read_file(os.path.join(doorbell.state_dir(), "journal.jsonl"), lambda stream: stream.readlines()[-tail:])
    except (OSError, ImportError):
        return None
    seen, other = set(), None
    for ln in reversed(lines):
        if '"Designer' not in ln or '"launched"' not in ln:
            continue
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if (e.get("blind") or {}).get("role") not in DESIGNER_ROLES:
            continue
        unit, concept = (e.get("blind") or {}).get("unit"), os.path.basename(str(e.get("concept") or ""))
        if not unit or unit in seen:
            continue
        seen.add(unit)
        r = subprocess.run(["systemctl", "--user", "is-active", unit + ".service", unit + ".scope"],
                           capture_output=True, text=True, timeout=30)
        live = "active" in (r.stdout or "").split()
        if concept == mod:
            return unit if live else other
        if live and other is None:      # the Designer slot is busy on another concept: a named wait, not a stall
            other = "the Designer slot (%s on %s)" % (unit, concept)
    return other


def designer_hold(mod):
    """-> why a Designer run-now asked for this concept is held, or None: a Designer role's Dispatcher state carries a
    standing Codex hold (role_launch.codex_stop) and the concept is its pending or queued request. An unreadable state
    names no wait, so the stall reading stands."""
    try:
        import doorbell
        with open(os.path.join(doorbell.state_dir(), "state.json"), encoding="utf-8") as f:
            roles = json.load(f)["roles"]
        import role_launch as RL      # the one rule (RL.codex_held), shared with ops_watch's designer stall reader
        for name in DESIGNER_ROLES:
            why = RL.codex_held(roles.get(name) or {}, mod)
            if why:
                return "Codex room for its queued %s run (%s)" % (name, why)
            # role_launch.judge_waited keeps the concept it holds on a calibrated coverage brief in rs["judge_waits"]
            # (keyed by the concept's path); the calibration's own alarm stands, so this is a named wait
            for path, w in ((roles.get(name) or {}).get("judge_waits") or {}).items():
                if os.path.basename(os.path.normpath(str(path))) == mod:
                    return "a calibrated coverage brief (%s)" % str((w or {}).get("why") or "judge wait")[:160]  # cut-ok: a one-line display of the wait in the status text
    except (OSError, ImportError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return None
    return None


def designer_chain(mod, now, raw=False):
    """-> (chained runs on this concept today, chain_max_per_day) from the Dispatcher's state and schedule, through the
    control store (`pipe set|limit <Mod> chain_runs_day`, as role_launch.chain_cap reads them), or None when either
    cannot be read. role_launch.chain_ask asks no run-now past the cap, so a ready concept at it sits. raw=True: the
    Dispatcher's own count and cap, before the store (`pipe show`'s measure), or None."""
    try:
        import control as C
        import dispatcher as D
        import doorbell
        import role_launch as RL
        with open(os.path.join(doorbell.state_dir(), "state.json"), encoding="utf-8") as f:
            allrs = json.load(f).get("roles") or {}
        # the role's chain_max_per_day is a store row (step role-caps), overlaid by the Dispatcher's own reader
        sched = D.load_schedule()
    except (OSError, ValueError, ImportError, AttributeError, C.Unreadable, C.Refused, D.ScheduleInvalid):
        return None
    cap = next((r.get("chain_max_per_day") for r in sched.get("roles") or []
                if isinstance(r, dict) and r.get("name") == "Designer"), None)
    if not isinstance(cap, int) or isinstance(cap, bool):
        return None         # no cap read: could not look, never a code default
    lanes = [allrs.get(n) or {} for n in DESIGNER_ROLES]
    rs = {"chain_day": {}, "chain_cap_said": []}
    for lane in lanes:
        for k, v in (lane.get("chain_day") or {}).items():
            if isinstance(v, int):
                rs["chain_day"][k] = rs["chain_day"].get(k, 0) + v
        rs["chain_cap_said"] += list(lane.get("chain_cap_said") or [])
    day = RL.day_of(now)
    n = sum(v for k, v in (rs.get("chain_day") or {}).items() if isinstance(v, int) and str(k).startswith(day + " ")
            and os.path.basename(os.path.normpath(str(k).split(" ", 1)[1])) == mod)
    # past the cap a stage not chained today still chains (role_launch.chain_ask: the cap brakes loops, not forward
    # stages), so the cap holds a concept only once the Dispatcher has refused it today (chain_cap_said)
    said = any(str(k).startswith(day + " ") and os.path.basename(os.path.normpath(str(k).split(" ", 1)[1])) == mod
               for k in rs.get("chain_cap_said") or [])
    if raw:
        return n, cap
    n, cap = PC.used(mod, "chain_runs_day", n), PC.limit(mod, "chain_runs_day", cap)
    if n >= cap and not said and n < 2 * cap:
        return None
    return n, cap


def coverage_stopped(dst):
    """-> the coverage_stop event judging stands stopped on, or None: the concept is blocked and its newest coverage
    event (stop, release, locked change, lock) is a stop. A locked change after the stop owes the chain instead."""
    if not isinstance(dst, dict) or dst.get("status") != "blocked" or "OWNER HOLD" in str(dst.get("blocked_on") or ""):
        return None
    ev = [h for h in dst.get("history") or [] if isinstance(h, dict) and h.get("what") in CHAIN_AFTER + ("locked_change",)]
    if not ev:
        return None
    last = max(ev, key=lambda h: _iso_ts(h.get("at")) or 0)
    return last if last.get("what") == "coverage_stop" else None


def chain_owed(dst):
    """-> the locked_change event a chain is owed for, or None. Owed when the newest locked_change is newer than every
    coverage release, coverage stop and lock, and the concept is not locked again (a re-signed tree has had its look)."""
    if not isinstance(dst, dict) or dst.get("status") == "locked":
        return None
    hist = [h for h in dst.get("history") or [] if isinstance(h, dict)]
    lc = [h for h in hist if h.get("what") == "locked_change"]
    if not lc:
        return None
    t = _iso_ts(lc[-1].get("at")) or 0
    after = [_iso_ts(h.get("at")) or 0 for h in hist if h.get("what") in CHAIN_AFTER]
    return lc[-1] if all(t > a for a in after) else None


def coverage_signed(root, mod):
    """-> True when the concept's tree carries a valid coverage signature on its current tree and sheet (a judge's, or
    the owner certificate, carried or not), False when it carries none, else a could-not-look answer (probe_result)
    naming why. Only True spares the chain (the caller tests `is True`). A chain's one look is moot on a signed tree:
    coverage_judge.plan skips it ("already signed"), so no chain is owed for it
    (RIMMANDRAKE_SKIP_CHAIN_LOOK_ON_SIGNED_TREE_CARRIED_CERTIFICATE)."""
    import concept_tree as CT
    import probe_result as PR
    d = os.path.join(root, "design", "concepts", mod)
    try:
        tree = CT.load(d)
    except (OSError, ValueError) as e:
        return PR.could_not_look("tree.json of %s unreadable: %s" % (mod, e))
    if not isinstance(tree, dict):
        return PR.could_not_look("tree.json of %s is not an object" % mod)
    try:
        return CT.coverage_problem(d, root, tree) is None
    except (OSError, ValueError, KeyError, TypeError) as e:
        return PR.could_not_look("coverage signature of %s unreadable: %s" % (mod, e))


def final_stop(dst):
    """-> (release, stop) when judging stopped after the FINAL look (a release coverage_judge applied from his grant,
    RIMMANDRAKE_GRANT_LOOK_AFTER_FIXES_CLOSE) and nothing he does (a lock, another release) has followed the stop: the
    next step is his, so a later locked change owes no chain and no fixer runs. Else None."""
    if not isinstance(dst, dict) or not isinstance(dst.get("coverage_releases"), list) or not dst["coverage_releases"]:
        return None
    rel = dst["coverage_releases"][-1]
    if not (isinstance(rel, dict) and rel.get("final")):
        return None
    t = _iso_ts(rel.get("at")) or 0
    import designer_stage as DS
    lift = DS.hold_lift_at(dst)
    if lift is not None and t <= lift:
        return None     # his hold lift since that final look restarted the coverage counts (coverage_judge.releases)
    hist = [h for h in dst.get("history") or [] if isinstance(h, dict)]
    stops = [h for h in hist if h.get("what") == "coverage_stop" and (_iso_ts(h.get("at")) or 0) > t]
    if not stops:
        return None
    ts = _iso_ts(stops[-1].get("at")) or 0
    if any(h.get("what") in ("coverage_release", "lock") and (_iso_ts(h.get("at")) or 0) > ts for h in hist):
        return None
    return rel, stops[-1]


_LEDGER = {}


def ledger_items():
    """-> {id: Item} from the whole ledger (model.replay), read once per process."""
    if "items" not in _LEDGER:
        import model
        _LEDGER["items"] = model.replay(model.read()).items
    return _LEDGER["items"]


def stop_tickets(dst, s, items):
    """-> [{id}] the coverage-stopped concept's OWN open fix tickets, in order: the items his granted look waits on
    (coverage_release_granted.after), its open road back's items (any kind), and the kind-fix items caused by the
    concept's item. RIMMANDRAKE_RUN_FIX_TICKETS_WHILE_PAUSED: they get their fixer runs while the mod stays paused."""
    import model
    want, out = [], []
    g = dst.get("coverage_release_granted") if isinstance(dst, dict) else None
    want += [i for i in (g or {}).get("after") or [] if i in items]
    rb = (s or {}).get("road_back")
    cbs = set(_road_back_ids(s, rb)) if rb else set()
    want += sorted(i for i, x in items.items() if cbs and x.caused_by in cbs)
    if isinstance(dst, dict) and dst.get("item"):
        want += sorted(i for i, x in items.items() if x.kind == "fix" and x.caused_by == dst["item"])
    # RIMMANDRAKE_FIND_CHAIN_STEWARD_FIXES_WHILE_STOPPED_TICK_BLIND: the locked-change chain steward's look is what
    # stops judging, and it files the gaps caused by its own item; without this they waited on no fixer
    chains = {v.get("item") for k, v in ((s or {}).get("steward") or {}).items()
              if isinstance(v, dict) and v.get("item") and str(k).split("|")[1:2] == ["chain"]}
    want += sorted(i for i, x in items.items() if x.kind == "fix" and x.caused_by in chains)
    for i in want:
        if i not in out and items[i].state and items[i].state not in model.TERMINAL:
            out.append(i)
    return [{"id": i} for i in out]


# the pipeline's acts on a concept: one landing each (autodeploy: one deploy), no run, no slot
ACTS = ("autolock", "autorepin", "autounblock", "autogameonly", "autovisit", "autodeploy", "autocard", "autoexit",
        "autopreflight", "autotableflags", "autorelease", "autowalklook")
ITEM_NAME = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){3,}\b")


def blocked_tickets(dst, items):
    """-> [{id}] the open ledger items a blocked Designer's blocked_on names, in the order named (an alarm name or
    unknown word is no item; a closed item is no ticket). RIMMANDRAKE_BUDGET_DESIGNER_EXAM_HELPERS_FIVE_READERS_ZERO_SLOTS:
    a Designer run that ends blocked on a pipeline defect files its fix item and names it; the tick launches it."""
    import model
    out = []
    for i in ITEM_NAME.findall(str((dst or {}).get("blocked_on") or "") if isinstance(dst, dict) else ""):
        x = items.get(i)
        if x is not None and x.state and x.state not in model.TERMINAL and i not in out:
            out.append(i)
    return [{"id": i} for i in out]


def blocked_closed(dst, items):
    """-> [ids]: the ledger items a blocked Designer's blocked_on names, in the order named, when it names at least one
    and every one named is closed (done, dropped, superseded); else []. A word the ledger does not hold (an alarm name,
    an unknown id) is no lift: it may name a condition that still stands
    (RIMMANDRAKE_LIFT_DESIGNER_BLOCK_NAMING_DONE_ITEM_SLIME_WAITS, design/specs/2026-11-19-tick-pauses/boundary.md)."""
    import model
    named = []
    for i in ITEM_NAME.findall(str((dst or {}).get("blocked_on") or "") if isinstance(dst, dict) else ""):
        if i not in named:
            named.append(i)
    if not named or any(items.get(i) is None or items[i].state not in model.TERMINAL for i in named):
        return []
    return named


def unblock_key(dst):
    """The steward key of the pipeline's one lift of this block: the reason's own text, hashed (a new reason is a new
    block, and gets its own one lift)."""
    return "unblock|%s" % hashlib.sha1(str((dst or {}).get("blocked_on") or "").encode("utf-8")).hexdigest()[:12]


def unblock_and_land(root, mod, items, now=None, land=None, unblock=None):
    """The pipeline's lift of a Designer block whose named items are all closed: designer_stage.unblock, then stage.json
    landed in one landing. -> the landing's last line. An unlanded lift is no lift: stage.json is put back byte for
    byte, and the act's own retry count decides."""
    import designer_stage as DS
    d = M.mod_dir(root, mod)
    rel = "design/concepts/%s/stage.json" % mod
    with open(os.path.join(root, rel), "rb") as f:
        was = f.read()
    why = ("every item the block names is closed (%s): the Maturation tick lifts it once, and the Designer's next run "
           "re-reads its gate (RIMMANDRAKE_LIFT_DESIGNER_BLOCK_NAMING_DONE_ITEM_SLIME_WAITS)" % ", ".join(items))
    subject = "maturation: the pipeline lifts %s's Designer block, its items closed (%s)" % (mod, ", ".join(items))
    try:
        (unblock or DS.unblock)(d, why)
        if land:
            return land(subject, [rel])
        p = subprocess.run([DS.LAND, "-m", subject, rel], cwd=root, capture_output=True, text=True, timeout=21600,  # budget: class=publish
                           env=dict(os.environ, LAND_REPO=root))
        if p.returncode:
            raise RuntimeError("land.sh exited %d: %s" % (p.returncode, p.stderr.strip()))
        return (p.stdout.strip().splitlines() or ["PUBLISHED ?"])[-1]
    except Exception:
        with open(os.path.join(root, rel), "wb") as f:
            f.write(was)
        raise


def repair_table_flags_and_land(root, mod, land=None):
    """Compute and write missing runnable-today flags in version/test_table.json and land the file in one landing.
    An unlanded repair is no repair: test_table.json is restored byte for byte. -> the landing's last line.
    RIMMANDRAKE_FIX_PREFLIGHT_PASSED_TEST_TABLE_TICK_CANNOT_READ."""
    import designer_stage as DS
    rel = "design/concepts/%s/version/test_table.json" % mod
    full = os.path.join(root, rel)
    with open(full, "rb") as f:
        was = f.read()
    try:
        rf = M.repair_missing_runnable_flags(root, mod)
        if not rf.get("ok"):
            raise RuntimeError(rf.get("why") or "could not repair %s" % rel)
        if not rf.get("changed"):
            return "no missing runnable flags in %s" % rel
        subject = "maturation: compute missing runnable flags on %d bar(s) of %s test table" % (
            len(rf["repaired"]), mod)
        if land:
            return land(subject, [rel])
        p = subprocess.run([DS.LAND, "-m", subject, rel], cwd=root, capture_output=True, text=True, timeout=21600,  # budget: class=publish
                           env=dict(os.environ, LAND_REPO=root))
        if p.returncode:
            raise RuntimeError("land.sh exited %d: %s" % (p.returncode, p.stderr.strip()))
        return (p.stdout.strip().splitlines() or ["PUBLISHED ?"])[-1]
    except Exception:
        with open(full, "wb") as f:
            f.write(was)
        raise


def _unblock_route(fx, row, s, dst):
    """A blocked Designer with no open fix ticket whose reason names only closed items: the pipeline lifts the block
    once (autounblock, an act like the autorepin: no brief, no run, one landing). The same reason standing again after
    that lift is not lifted again: the row names the closed items, the earlier lift and the hand command."""
    try:
        closed = (fx["blocked_closed"](row["mod"], dst) if "blocked_closed" in fx
                  else blocked_closed(dst, ledger_items()))
    except Exception:       # noqa: BLE001  an unreadable ledger leaves the plain pause
        return
    if not closed:
        return
    mod, key, ids = row["mod"], unblock_key(dst), ", ".join(closed)
    x = (s.get("steward") or {}).get(key)
    if x and x.get("landed") and not x.get("failed"):
        at = time.strftime("%Y-%m-%d %H:%M %Z", time.localtime(float(x.get("at") or 0)))
        row["why"] = ("%s; it names only closed items (%s), and the pipeline lifted this same block once (%s: %s): the "
                      "Designer blocked on it again, so what its reason says is still owed" % (
                          str(row.get("why") or ""), ids, at, x.get("landed")))
        row["need"] = ("%s: PAUSED, the Designer re-blocked on the reason the pipeline lifted once (%s); its items (%s) "
                       "are closed, so what is owed is the reason's own text: %s. Hand lift: `python3 src/RimMandrake/"
                       "rimflow/designer_stage.py unblock design/concepts/%s --why ...`" % (
                           mod, at, ids, str(dst.get("blocked_on")), mod))
        return
    row.update(aut="autounblock", decision="autounblock", steward_key=key, need=None, unblock_items=list(closed),
               why="the Designer is blocked on %s, and every item it names is closed (%s): the pipeline lifts the "
                   "block once, and the Designer's next run re-reads its gate" % (str(dst.get("blocked_on")), ids))
    row["steward_why"] = "the lift of a Designer block whose items are closed (%s)" % ids


def version_bugs(mod, ver, items):
    """-> [{id, needs}] the open offline Problems of MOD's version VER, oldest filed first: ledger items of kind bug, in
    no live-game window, whose title starts `<mod> <ver>` (the Problem items the review files, e.g. `FlowWorks 0.1.0,
    Convergent (a Problem): ...`). None when the version is unknown. ITEMS: {id: Item} (ledger_items()).
    RIMMANDRAKE_UNPARK_FLOWWORKS_STUCK_AT_OFFLINE_STAGE_EIGHT_HOURS: they are built before the record goes back to the
    game, so the game-only items are never tried on a build those fixes then change."""
    import model
    if not ver:
        return None
    head = re.compile(r"^%s %s(?![\w.])" % (re.escape(mod), re.escape(ver)))
    out = [x for x in items.values() if x.kind == "bug" and x.state and x.state not in model.TERMINAL
           and (x.needs or "offline") not in M.LIVE_NEEDS and head.match(str(x.title or ""))]
    return [{"id": x.id, "needs": x.needs} for x in sorted(out, key=lambda x: (x.created_index or 0, x.id))]


def read_version_bugs(mod, ver):
    """version_bugs over the whole ledger, or a could-not-look answer (probe_result) naming why it cannot be read."""
    import probe_result as PR
    if not ver:
        return PR.could_not_look("%s has no version to read its Problems by" % mod)
    try:
        return version_bugs(mod, ver, ledger_items())
    except Exception as e:  # noqa: BLE001  an unreadable ledger is no exit, never a guess
        return PR.could_not_look("the ledger cannot be read: %s: %s" % (type(e).__name__, e))


def gameonly_key(ver, stage, ids):
    """The steward key of the pipeline's one game-only exit for this set of items at this stage."""
    return "%s|%s|game_only|%s" % (ver, stage, hashlib.sha1(",".join(sorted(ids)).encode("utf-8")).hexdigest()[:12])


class MovedMeanwhile(RuntimeError):
    """The record left the stage the tick planned an act on: another run moved it between the plan and the act. No
    fault of form and no fault of substance: the act is no longer owed, and the next tick plans from the new stage
    (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_SEVEN: FlowWorks went to offline_build at 8:16 PM PST
    2026-11-25 and the visit move planned at his_walk was refused `order` at 8:18 PM, filing a form repair)."""


def _left_stage(root, mod, stage, what):
    """-> the MovedMeanwhile to raise when the record no longer stands at `stage` (None: no stage planned, or it does)."""
    if not stage:
        return None
    rec = M.load(root, mod)
    if rec is None:     # could not look: never read as a move; the move itself names the record it cannot read
        return None
    here = rec.get("stage")
    if here == stage:
        return None
    return MovedMeanwhile("%s of %s is no longer owed: the record stands at %s now, not the %s the tick planned it on; "
                          "nothing moved, and the next tick plans from %s" % (what, mod, here, stage, here))


def _move_and_land(root, mod, what, move, subject, land=None, stage=None, extra=()):
    """Make one stage move (`move()` -> maturation.advance's result) and land every file it wrote under
    design/concepts/<mod>/ in one landing. -> the landing's last line. A refused move raises and writes nothing; an
    unlanded move is no move: every changed file is put back byte for byte and every new one removed. stage: the stage
    the act was planned on; a record that left it raises MovedMeanwhile and moves nothing."""
    import designer_stage as DS
    gone = _left_stage(root, mod, stage, what)
    if gone:
        raise gone
    d = M.mod_dir(root, mod)

    def snap():
        # the files a move to in_game writes: the record and journal (commit_move, no extra for in_game) and the mod
        # ledger with its views (ledger_stage_move); the top-level files of the mod and of version/ are read too, so a
        # write the move gains later is still put back. Evidence folders (18 MB of FlowWorks' 20) are never read.
        out = {}
        for top, sub, fs in os.walk(d):
            rel = os.path.relpath(top, d).replace(os.sep, "/")
            if rel not in (".", "version") and rel.split("/")[0] != "ledger":
                sub[:] = []
                continue
            for n in fs:
                p = os.path.join(top, n)
                with open(p, "rb") as f:
                    out[p] = f.read()
        for p in extra:
            path = os.path.join(d, p)
            if os.path.isdir(path):
                for top, _, files in os.walk(path):
                    for f in files:
                        fp = os.path.join(top, f)
                        with open(fp, "rb") as fh:
                            out[fp] = fh.read()
            else:
                try:
                    with open(path, "rb") as f:
                        out[path] = f.read()
                except FileNotFoundError:
                    pass
        return out

    absent_extra = [os.path.join(d, p) for p in extra if not os.path.lexists(os.path.join(d, p))]
    was = snap()
    try:
        res = move()
        if not res.get("ok"):
            gone = _left_stage(root, mod, stage, what)
            if gone:
                raise gone
            top = {k: res.get(k) for k in ("malformed", "moved_meanwhile", "submit_error", "why") if res.get(k)}
            refs = [r for r in ((res.get("verdict") or {}).get("refusals") or []) if isinstance(r, dict)]
            clauses = [r.get("clause") for r in refs]
            obs = "; ".join("%s: %s" % (r.get("clause") or "?", str(r.get("observed") or "").strip())
                            for r in refs if r.get("observed"))
            all_blind = bool(not top and refs and all(M.BLIND_MATCH in str(r.get("observed") or "") for r in refs))
            detail = json.dumps(top or clauses) + (" — %s" % obs if not top and obs else "")
            prefix = "%s " % M.WAIT_MARK if all_blind else ""
            raise RuntimeError("%s%s of %s was refused: %s" % (prefix, what, mod, detail))
        now_files = snap()
        rels = sorted(os.path.relpath(p, root).replace(os.sep, "/") for p in was.keys() | now_files.keys()
                      if was.get(p) != now_files.get(p))
        # The stage lock and any other ignored scratch files stay out of the landing.
        ign = subprocess.run(["git", "-C", root, "check-ignore", "--stdin"], input="\n".join(rels),
                             capture_output=True, text=True, timeout=60) if rels else None
        if ign is not None and ign.returncode in (0, 1):
            ignored = set(ign.stdout.splitlines())
            rels = [x for x in rels if x not in ignored]
        if not rels:
            raise RuntimeError("%s of %s wrote no file" % (what, mod))
        if land:
            return land(subject, rels)
        p = subprocess.run([DS.LAND, "-m", subject] + rels, cwd=root, capture_output=True, text=True, timeout=21600,  # budget: class=publish
                           env=dict(os.environ, LAND_REPO=root, LAND_EXPECT=land_base(root, rels, was)))
        if p.returncode:
            if LAND_BASE_MOVED in p.stderr:
                raise _OriginMoved("%s of %s is no move: origin/main changed a file it writes since this clone read "
                                   "it (%s); the files are put back, and the next tick plans from origin's record"
                                   % (what, mod, p.stderr.strip()))
            raise RuntimeError("land.sh exited %d: %s" % (p.returncode, p.stderr.strip()))
        return (p.stdout.strip().splitlines() or ["PUBLISHED ?"])[-1]
    except MovedMeanwhile:
        raise
    except Exception as e:
        now_files = snap()
        for p in now_files.keys() - was.keys():
            os.remove(p)
        for p, b in was.items():
            if now_files.get(p) != b:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f:
                    f.write(b)
        for p in absent_extra:
            if os.path.isdir(p):
                for top, _, _ in os.walk(p, topdown=False):
                    os.rmdir(top)
        if isinstance(e, _OriginMoved):
            raise MovedMeanwhile(str(e)) from e
        raise


# land.sh's words when a LAND_EXPECT base no longer holds on origin (land.sh expect_base)
LAND_BASE_MOVED = "since the base this landing was made from"


class _OriginMoved(RuntimeError):
    """land.sh refused the act's landing: origin changed a file the move writes. Put back like any failed landing,
    then raised as MovedMeanwhile (design/specs/2026-12-11-stage-act-lands-on-its-base/boundary.md)."""


def land_base(root, rels, was):
    """-> LAND_EXPECT for an act's landing: one "<blob> <path>" line for each landed path that is not a mod ledger file
    (its shards are union-merged and its views are printed from them), naming the bytes the move read before it wrote
    (`absent` for a file the move made). land.sh refuses when origin's tip holds other bytes there, so an act made on a
    clone that did not see origin's newer record never overwrites it (trial C,
    design/specs/2026-11-29-one-week-of-mods/trial_c_result.md)."""
    lines = []
    for r in rels:
        if "/ledger/" in r:
            continue
        b = was.get(os.path.join(root, *r.split("/")))
        if b is None:
            lines.append("absent %s" % r)
            continue
        # --path: the blob `git add` would make of these bytes (the path's clean filters, autocrlf), as origin holds it
        import time_budget as TB
        h = subprocess.run(["git", "-C", root, "hash-object", "--stdin", "--path", r], input=b, capture_output=True,
                           timeout=TB.CALL_S)
        if h.returncode:
            raise RuntimeError("git hash-object could not read the base of %s: %s" % (r, h.stderr.decode(errors="replace")))
        lines.append("%s %s" % (h.stdout.decode().strip(), r))
    return "\n".join(lines)


def gameonly_and_land(root, mod, ids, now=None, land=None, advance=None, stage=None):
    """The pipeline's game-only exit: `maturation.py advance <mod> --to in_game --game-only <ids>` by DISPATCH, then
    every file the move wrote under design/concepts/<mod>/ (the stage record, journal.md, the mod ledger and its views)
    landed in one landing. -> the landing's last line. A refused move raises and writes nothing; an unlanded move is no
    move: every changed file is put back byte for byte and every new one removed, and the act's own retry count
    decides (RIMMANDRAKE_UNPARK_FLOWWORKS_STUCK_AT_OFFLINE_STAGE_EIGHT_HOURS)."""
    why = ("every open road-back item (%s) is a fault only the game can show, and the version's offline Problems are "
           "closed: the Maturation tick takes the game-only exit back to Stage 6 "
           "(RIMMANDRAKE_UNPARK_FLOWWORKS_STUCK_AT_OFFLINE_STAGE_EIGHT_HOURS)" % ", ".join(ids))
    subject = "maturation: the pipeline takes %s's game-only exit to Stage 6 (%s)" % (mod, ", ".join(ids))
    return _move_and_land(root, mod, "the game-only exit", lambda: (advance or M.advance)(
        root, mod, "in_game", "DISPATCH", why, game_only=list(ids)), subject, land, stage=stage)


def visit_and_land(root, mod, checks, now=None, land=None, advance=None, stage=None):
    """Open the next visit for checks owed before preparation of his walk."""
    stage = stage or "pre_human"
    if stage != "pre_human":
        raise MovedMeanwhile("the visit is no longer owed after the record reaches his walk")
    why = ("in-game checks are owed before he walks (%s): the Maturation tick opens the next visit for only these "
           "(RIMMANDRAKE_FIX_CHANGE_RELATION_BLIND_TO_CSHARP_NINE_ROWS_MISSED)" % ", ".join(checks))
    return _move_and_land(root, mod, "the visit move", lambda: (advance or M.advance)(
        root, mod, "in_game", "DISPATCH", why),
        "maturation: %s goes back to Stage 6, %d in-game check(s) owed before his walk" % (mod, len(checks)), land,
        stage=stage)


def ticket_runs(item):
    """-> [(unit, status)] of the detached runs launched on this item (a hand launch counts as its one fixer run), and of
    each live work bundle that holds it as a member: its units read "running" (the bundle id while its run is starting).
    A bundle's run can work on another machine, whose detached records this store does not hold: on 2026-12-06 a road
    back launched a second builder on RIMMANDRAKE_BUILD_WRECKEDMACHINES_RULE_ROWS_LIFT_AND_OLD_SAVE while a bundle's run on
    SteveDesktop held it (RIMMANDRAKE_STOP_SECOND_LAUNCH_ON_A_LEASED_ITEM_ROAD_BACK; selftest_ticket_runs_bundle.py). A
    bundle store that cannot be read adds nothing; the local records still answer."""
    import detached_helper as DH
    out = [(r.get("unit"), r.get("status")) for r in DH.all_records(shared=True) if r.get("item") == item]
    try:
        import work_bundle as WB
        bundles = list(WB.all_bundles().values())
    except Exception:   # noqa: BLE001  an unreadable bundle store holds nothing here
        bundles = []
    for b in bundles:
        if b.get("state") in WB.LIVE_STATES and item in (b.get("members") or []):
            units = [u.get("unit") for u in b.get("units") or [] if u.get("unit")]
            for u in units or ["bundle:%s" % b.get("id")]:
                if (u, "running") not in out:
                    out.append((u, "running"))
    return out


# RIMMANDRAKE_RETAKE_ONLY_TOUCHED_EXAM_SCENARIOS_CARD_ASKED_TWICE: a retake after a repair re-runs only the scenarios
# the repair touched when the read map can tell; the whole exam otherwise (exam_retake.py)
RETAKE_STEP = ("first run `python3 src/RimMandrake/rimflow/exam_retake.py plan design/concepts/%s`: PARTIAL re-runs "
               "only the scenarios it names through two fresh Readers, with a control Reader on the whole scenario set "
               "on a fresh `designer_stage.py exam-control` copy, then `exam_retake.py carry <dir> --fresh <file>` "
               "carries the other answers forward; NONE_TOUCHED means nothing any scenario read changed: run that carry "
               "with --fresh on a file holding {} to restamp the exam's inputs, retaking nothing; CANNOT_RUN means the "
               "plan could not read an input or carry refused the fresh answers (unreadable, or a field missing or "
               "stale): fix what it names and rerun the command that refused, never retake on it; WHOLE means ")


def exam_gate(root, mod):
    """-> (errors, tree hash): the gate coverage_judge.plan reads before a stage-5 look (an exam that does not pass makes
    it skip). ([], None) when the concept is not at stage 5, is parked, or has no real tree."""
    import concept_tree as CT
    import designer_stage as DS
    d = os.path.join(root, "design", "concepts", mod)
    st = DS.read_json(os.path.join(d, "stage.json"), {}) or {}
    if st.get("stage") != 5 or DS.standing_park(st, d, root):
        return [], None
    try:
        tree = CT.load(d)
    except (OSError, ValueError):
        return [], None
    if not isinstance(tree, dict) or tree.get("dry_walk") is True:
        return [], None
    return DS.exam_errors(DS.read_json(os.path.join(d, "exam.json")), d, st, root), CT.tree_hash(tree)


def version_locked(root, mod):
    v, _ = M.read_json(root, mod, "version/VERSION.json")
    return isinstance(v, dict) and str(v.get("state") or "").startswith("locked")


UPSTREAM_WAIT = re.compile(r"waits for ([A-Za-z0-9_]+) (\d+\.\d+\.\d+) to pass")


def upstream_wait(root, mod):
    """RIMMANDRAKE_READ_STALE_OWNER_HOLD_AS_WAITING: (mod, version, where it stands) when this mod's VERSION.json state
    says it waits for another mod's version to pass ("waits for Pyrelands 0.1.0 to pass", his card 2026-11-13) and that
    version's version/stage_record.json does not yet read stage passed; None when nothing upstream explains a wait."""
    v, _ = M.read_json(root, mod, "version/VERSION.json")
    m = UPSTREAM_WAIT.search(str((v if isinstance(v, dict) else {}).get("state") or ""))
    if not m:
        return None
    up, uv = m.group(1), m.group(2)
    rec, err = M.read_json(root, up, "version/stage_record.json")
    rec = rec if isinstance(rec, dict) else {}
    if rec.get("version") == uv and rec.get("stage") == "passed":
        return None
    return up, uv, (err or ("at %s" % rec.get("stage") if rec.get("version") == uv else
                            "its stage record names version %s" % rec.get("version")))


SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def version_evidence(root, mod):
    """-> the recorded evidence that 0.1.0 is NOT this mod's Design Version (his Evidence-for-Ask ruling, 2026-11-15:
    the pipeline takes the obvious answer unless evidence says otherwise). Each entry names its file and quotes it; []
    means a new mod, and the pipeline locks 0.1.0 itself."""
    ev = []
    v, err = M.read_json(root, mod, "version/VERSION.json")
    if err and err != "no file":
        ev.append("version/VERSION.json is %s" % err)
    elif v is not None and not isinstance(v, dict):
        ev.append("version/VERSION.json is not an object")
    v = v if isinstance(v, dict) else {}
    if v.get("version") not in (None, "", "0.1.0"):
        ev.append("version/VERSION.json names version %r, not 0.1.0" % v.get("version"))
    state = str(v.get("state") or "")
    if state and not re.match(r"^(open|locked)\b", state):
        ev.append("version/VERSION.json state reads %r" % state)
    rec, _ = M.read_json(root, mod, M.RECORD)
    rec = rec if isinstance(rec, dict) else {}
    rv = str(rec.get("version") or "")
    if SEMVER.match(rv) and rv != "0.1.0":
        ev.append("%s names version %s" % (M.RECORD, rv))
    if rec.get("stage") == "passed":
        ev.append("%s reads stage passed (a version already passed)" % M.RECORD)
    vd = os.path.join(M.mod_dir(root, mod), "version")
    for fn in sorted(os.listdir(vd)) if os.path.isdir(vd) else []:
        m = re.match(r"^stage_record_(.+)\.json$", fn)
        if m and SEMVER.match(m.group(1)):
            ev.append("version/%s exists (an earlier Design Version's record)" % fn)
    r, _ = M.read_json(root, mod, "record.json")
    if isinstance(r, dict) and r.get("version_objection"):
        ev.append("record.json version_objection reads %r" % str(r["version_objection"]))
    return ev


def _measure(fn):
    try:
        return fn()
    except Exception:
        return UNM


def landed_lock_commit(root, mod, upstream="origin/main"):
    """The commit that a lock names is one that every clone can read (item
    RIMMANDRAKE_ADVANCE_WRECKEDMACHINES_LOCKED_VERSION_TO_PREFLIGHT found the fault; page
    design/specs/2026-11-27-lock-commit-is-landed/boundary.md). HEAD when origin/main holds it. When
    HEAD holds commits that origin/main lacks (a ledger commit that the next landing replays under another sha), the
    landed commit under them, and only if each locked file is the same there as at HEAD. A locked file that differs
    raises: that lock would name bars that no other clone can read. -> a sha, or UNMEASURED outside a git clone."""
    def git(*a):
        p = subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, timeout=1800)  # budget: class=call
        return p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else None
    head = git("rev-parse", "--verify", "-q", "HEAD^{commit}")
    if not head:
        return UNM
    if not git("rev-parse", "--verify", "-q", upstream + "^{commit}"):
        return head     # a clone with no such ref (a test's bare tree): nothing says that HEAD is not landed
    base = git("merge-base", head, upstream)
    if base == head:
        return head
    if not base:
        raise RuntimeError("the lock of %s: HEAD %s and %s share no commit, so no landed lock commit can be named"
                           % (mod, head[:10], upstream))
    differ = [f for f in M.LOCK_PINNED
              if M._git_blob(root, base, M.rel(mod, f)) != M._git_blob(root, head, M.rel(mod, f))]
    if differ:
        raise RuntimeError("the lock of %s: %s differ(s) between HEAD %s and %s, the last commit of this clone that %s "
                           "holds. Land the mod's concept files first; the lock then names a commit that every clone "
                           "can read" % (mod, ", ".join(differ), head[:10], base[:10], upstream))
    return base


def autolock_and_land(root, mod, now=None, land=None):
    """Lock a new mod's Design Version at 0.1.0 as the pipeline (his Evidence-for-Ask ruling), write the delegated
    record his daily digest reads, and land both in one landing. -> the landing's last line (PUBLISHED <sha>).
    Numbers are measured or UNMEASURED; no owner_words (they are not his)."""
    import coverage_judge as CJ
    now = now or time.time()
    d = M.mod_dir(root, mod)
    stj, _ = M.read_json(root, mod, "stage.json")
    stj = stj if isinstance(stj, dict) else {}
    tree, _ = M.read_json(root, mod, "tree.json")
    spent = (stj.get("budget") or {}).get("spent")
    commit = landed_lock_commit(root, mod)      # raises before anything is written
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    why = ("the concept tree is locked and no recorded evidence says 0.1.0 is wrong: a new mod's first Design Version "
           "is 0.1.0 (his Evidence-for-Ask ruling, 2026-11-15)")
    v = {"mod": mod, "version": "0.1.0", "state": "locked", "locked_on": day, "locked_by": "pipeline",
         "per_ruling": M.EVIDENCE_FOR_ASK, "why": why,
         "bars_total": _measure(lambda: len(CJ.required_ids(d, tree)) if isinstance(tree, dict) else UNM),
         "bars_met": UNM,
         "judge_rounds": _measure(lambda: len(CJ.rounds(stj, d))),
         "tokens_spent": spent if isinstance(spent, int) else UNM,
         "locked_from_commit": commit,
         "measured_from": {"bars_total": "coverage_judge.required_ids(record.json inventory + tree.json leaves)",
                           "judge_rounds": "coverage_judge.rounds(stage.json)", "tokens_spent": "stage.json budget.spent",
                           "bars_met": "not measured at the lock: the preflight and judges measure it"},
         "caveats": ["stage.json `locked` is the concept tree's gate; this file is the Design Version lock",
                     "locked by the pipeline under his Evidence-for-Ask ruling, not on his card: "
                     "version_evidence() read no recorded evidence against 0.1.0"]}
    vrel = "design/concepts/%s/version/VERSION.json" % mod
    drel = "infrastructure/state/delegated/%s/%s-design-version-0.1.0.json" % (day, mod)
    dg = {"item": M.EVIDENCE_FOR_ASK, "subject": "%s Design Version 0.1.0" % mod, "class": "design",
          "decision": "locked 0.1.0 (the pipeline, Evidence-for-Ask ruling: no recorded evidence against it)",
          "reasons": why, "evidence": vrel, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))}
    was = {}
    subject = "maturation: the pipeline locks %s's Design Version at 0.1.0 (Evidence-for-Ask ruling)" % mod
    try:
        # written inside the try: a failure writing the second file puts the first back too
        # (RIMMANDRAKE_ROLL_BACK_AUTOLOCK_WHEN_RECORD_DIR_FAILS)
        for rel, obj in ((vrel, v), (drel, dg)):
            try:
                with open(os.path.join(root, rel), "rb") as f:
                    b = f.read()
            except FileNotFoundError:
                b = None    # only a missing file is absent: one that cannot be read is never overwritten
            except NotADirectoryError:
                b = None
            was[rel] = b    # (RIMMANDRAKE_ABORT_AUTOLOCK_WHEN_BACKUP_UNREADABLE: any other read error raises here)
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            with open(os.path.join(root, rel), "w", encoding="utf-8") as f:
                json.dump(obj, f, indent=2)
                f.write("\n")
        if land:
            return land(subject, [vrel, drel])
        import designer_stage as DS
        p = subprocess.run([DS.LAND, "-m", subject, vrel, drel], cwd=root, capture_output=True, text=True, timeout=21600,  # budget: class=publish
                           env=dict(os.environ, LAND_REPO=root))
        if p.returncode:
            raise RuntimeError("land.sh exited %d: %s" % (p.returncode, p.stderr.strip()))
        return (p.stdout.strip().splitlines() or ["PUBLISHED ?"])[-1]
    except Exception:
        # an unlanded lock is no lock: put both files back, so the next tick reads the version unlocked and the
        # autolock's own retry count decides (a kept local lock routed on to preflight unpublished;
        # RIMMANDRAKE_RESTORE_VERSION_FILE_WHEN_AUTOLOCK_LANDING_FAILS)
        for rel, b in was.items():
            p_ = os.path.join(root, rel)
            try:
                if b is None:
                    os.remove(p_)
                else:
                    with open(p_, "wb") as f:
                        f.write(b)
            except OSError:
                pass
        raise


REPIN_WAIT = "the re-pin ("     # how coverage_judge.grant_waits names the locked_change a LOCKED concept's grant waits on


def repin_owed(root, mod, dst, items=None):
    """RIMMANDRAKE_REPIN_WHEN_GRANT_ITEMS_CLOSE -> True when the standing grant waits on nothing but the re-pin: every
    --after item is closed, the concept is LOCKED, and no locked_change follows the stop the grant lifts (read by
    coverage_judge.grant_waits itself). Before this, no stage, ticket or brief owed that re-pin, and the grant never
    came due unless a hand-filed item carried "then one re-pin"."""
    import coverage_judge as CJ
    items = ledger_items() if items is None else items
    w = CJ.grant_waits(dst or {}, lambda ids: {i: getattr(items.get(i), "state", None) for i in ids},
                       d=M.mod_dir(root, mod))
    return bool(w) and all(str(x).startswith(REPIN_WAIT) for x in w)


def release_due(root, mod, dst, items=None):
    """RIMMANDRAKE_FIX_GRANTED_LOOK_NEVER_APPLIED_ON_UNLOCKED_CONCEPT -> True when the standing grant waits on nothing
    (coverage_judge.grant_waits reads []). Asked only on a coverage-stopped concept: a LOCKED one gets there through its
    re-pin's locked_change, which owes the chain whose release applies the grant; an unlocked one owes no chain, so its
    due grant had no applier (GelatinousSlime stayed paused 2026-12-10 with its fix item closed)."""
    import coverage_judge as CJ
    items = ledger_items() if items is None else items
    return CJ.grant_waits(dst or {}, lambda ids: {i: getattr(items.get(i), "state", None) for i in ids},
                          d=M.mod_dir(root, mod)) == []


def release_and_land(root, mod, now=None, land=None, release=None):
    """The pipeline applies a due grant: coverage_judge.release (the one final look), then stage.json landed in one
    landing. -> the landing's last line. An unlanded release is no release: stage.json is put back byte for byte, and
    the act's own retry count decides."""
    import coverage_judge as CJ
    import designer_stage as DS
    d = M.mod_dir(root, mod)
    rel = "design/concepts/%s/stage.json" % mod
    with open(os.path.join(root, rel), "rb") as f:
        was = f.read()
    why = ("the grant's --after items are closed and nothing else is owed: the Maturation tick applies the one granted "
           "look (RIMMANDRAKE_FIX_GRANTED_LOOK_NEVER_APPLIED_ON_UNLOCKED_CONCEPT)")
    subject = "maturation: the pipeline applies %s's granted coverage look" % mod
    try:
        (release or CJ.release)(d, why)
        if land:
            return land(subject, [rel])
        p = subprocess.run([DS.LAND, "-m", subject, rel], cwd=root, capture_output=True, text=True, timeout=21600,  # budget: class=publish
                           env=dict(os.environ, LAND_REPO=root))
        if p.returncode:
            raise RuntimeError("land.sh exited %d: %s" % (p.returncode, p.stderr.strip()))
        return (p.stdout.strip().splitlines() or ["PUBLISHED ?"])[-1]
    except Exception:
        with open(os.path.join(root, rel), "wb") as f:
            f.write(was)
        raise


def repin_and_land(root, mod, sources, now=None, land=None, repin=None):
    """The pipeline's re-pin of a LOCKED concept whose grant waits on it: designer_stage.repin with the sources
    designer_stage.repin_sources found (his cards only, every check a hand re-pin passes), then stage.json landed in one
    landing. -> the landing's last line. An unlanded re-pin is no re-pin: stage.json is put back byte for byte, and the
    act's own retry count decides."""
    import designer_stage as DS
    d = M.mod_dir(root, mod)
    rel = "design/concepts/%s/stage.json" % mod
    with open(os.path.join(root, rel), "rb") as f:
        was = f.read()
    why = ("the grant's --after items are closed and it waits on the re-pin: the Maturation tick re-pins citing the "
           "cards of his each fix carries out (RIMMANDRAKE_REPIN_WHEN_GRANT_ITEMS_CLOSE)")
    subject = "maturation: the pipeline re-pins locked %s for its granted look (%s)" % (mod, ", ".join(sources))
    try:
        (repin or DS.repin)(d, list(sources), why, repo=root)
        if land:
            return land(subject, [rel])
        p = subprocess.run([DS.LAND, "-m", subject, rel], cwd=root, capture_output=True, text=True, timeout=21600,  # budget: class=publish
                           env=dict(os.environ, LAND_REPO=root))
        if p.returncode:
            raise RuntimeError("land.sh exited %d: %s" % (p.returncode, p.stderr.strip()))
        return (p.stdout.strip().splitlines() or ["PUBLISHED ?"])[-1]
    except Exception:
        with open(os.path.join(root, rel), "wb") as f:
            f.write(was)
        raise


# ---- one class per mod -----------------------------------------------------------------------------------------------

def _steward(row, kind, key, why, brief_need):
    row.update(aut="steward", steward_kind=kind, steward_key=key, decision="steward", why=why, need=None)
    row["steward_need"], row["steward_why"] = brief_need, why


def resolve(root, cfg, st, facts, rows, launches, now, fx=None):
    """-> (rows, launches): every row gets `klass` and a plain `status`; hand-step decisions become steward or fixer
    launches (within max_live and the caps), paused or owner. Mutates st (steward/fixer keys, queue, class clocks)."""
    fx = fx or {}
    mods = st.setdefault("mods", {})
    import maturation_dispatch as MD
    base = MD.occupancy(facts)      # the live runs; this tick's planned launches are counted at each gate, so a
    # launch taken back (a road-back fixer replacing a mod's own build) gives its slot back
    # (RIMMANDRAKE_RETURN_SLOT_OF_REPLACED_LAUNCH_FIXER_NEVER_RAN: at max_live 1 the fixer read slots_full for good)
    open_items = fx.get("open_items", lambda ids, **kw: M.ledger_items_caused_by(root, ids, **kw))
    endings = fx.get("live_endings", lambda ids: M.ledger_live_endings(root, ids))
    vbugs = fx.get("version_bugs", read_version_bugs)
    dstate = fx.get("designer_state", lambda m: designer_state(root, m))
    locked = fx.get("version_locked", lambda m: version_locked(root, m))
    evidence = fx.get("version_evidence", lambda m: version_evidence(root, m))
    queue = st.setdefault("ingame_queue", {})
    acts = set()    # autolock / autorepin mods this tick: acts, not runs, so they take no slot at the gates below
    # (RIMMANDRAKE_COUNT_NO_SLOT_FOR_AUTOLOCK_OR_REPIN_ACTS)
    for row in rows:
        mod, f = row["mod"], facts.get(row["mod"]) or {}
        s = mods.setdefault(mod, {})
        dec = row.get("decision")
        ver = f.get("version") or (M.load(root, mod) or {}).get("version")
        if row.get("stage") in ROAD_BACK_STAGES:
            # a Stage 8 walk that did not pass sends its findings down a road no tick steward opened
            fx.get("adopt_walk", adopt_walk_road_back)(root, mod, s)
        # the in-game queue: a visit owed waits its turn by first-seen time. Only the launch of its game driver is its
        # turn: a zero-token certificate rerun or the offline builder on red deciders drives no game
        # (maturation_dispatch's in_game branch) and keeps the place (OPS_INGAME_VISIT_NO_PROGRESS_FYQL: Pyrelands lost
        # its place at three reruns and GimmeSomeSlack, queued later, took ArchSmall)
        driven = dec in LAUNCH and not (row.get("cert_rerun_key") or row.get("cert_reds"))
        if row.get("stage") == "in_game" and f.get("owed") == "run" and not driven:
            queue.setdefault(mod, now)
        elif driven or f.get("owed") not in ("run", "fix"):     # a batch fix keeps the visit's place
            queue.pop(mod, None)
        _mark_worked(s, ver, row.get("stage"), f.get("live_units"), now, f.get("ended_runs"))
        # a Conductor hold reads no Designer state either: no stop route may launch past it
        # (RIMMANDRAKE_KEEP_CONDUCTOR_HOLD_ABOVE_COVERAGE_STOP_FIXERS)
        dst = None if dec in ("live", "settling") or dec in HOLDS else dstate(mod)
        fs, cs = final_stop(dst), coverage_stopped(dst)
        if fs:
            rel, stop = fs
            row.update(decision="owner", aut=None,
                       why="judging stopped %s after the final look he granted (%s): %s" % (
                           stop.get("at"), rel.get("granted_at") or rel.get("at"),
                           str(stop.get("why") or "no reason written")),
                       card="%s: the final look (granted %s, after %s) ran at %s and judging stopped %s: %s. Judging "
                            "stays stopped; the next step is his. Evidence: design/concepts/%s/coverage_verdict.json "
                            "and stage.json." % (mod, rel.get("granted_at") or "-", ", ".join(rel.get("after") or [])
                                                 or "nothing", rel.get("at"), stop.get("at"),
                                                 str(stop.get("why") or "no reason written"), mod))
            row["need"] = "%s: OWNER, judging stopped after the final look; the next step is his" % mod
            launches = [m for m in launches if m != mod]
        elif cs:
            row.update(decision="coverage_stop", aut=None, why="judging stopped %s: %s; `coverage_judge.py release "
                       "design/concepts/%s --why ...` (one more look, on his word) un-pauses it" % (
                           cs.get("at"), str(cs.get("why") or "no reason written"), mod))
            # its Needs Conductor line says the pause, not decide's stage reading (Pyrelands read "ready to advance")
            row["need"] = ("%s: PAUSED, coverage judging stopped %s; nothing moves on it until `coverage_judge.py "
                           "release design/concepts/%s --why ...` (one more look, on his word)" % (mod, cs.get("at"), mod))
            launches = [m for m in launches if m != mod]
            _stop_tickets(fx, row, s, dst, now, root=root, ver=ver, cfg=cfg)
        elif (dec in LAUNCH or (dec == "account_hold" and MD.steward_provider(cfg, mod) != MD.DEFAULT_BUILD_PROVIDER)) \
                and s.get("road_back") and row.get("stage") in ROAD_BACK_STAGES:
            saved_row = dict(row) if dec == "account_hold" else None
            if _road_back(s, row, open_items, now, moved=(dec in LAUNCH), endings=endings, cfg=cfg, ver=ver,
                          version_bugs=vbugs, paused_items=lambda ids: M.paused_scene_items(root, row["mod"], ids),
                          runs_of=fx.get("ticket_runs", ticket_runs),
                          cannot_start=fx.get("cannot_start") or cannot_start_reader(now),
                          from_game=fx.get("from_game") or (lambda m: M.came_from_stage6(M.load(root, m)))):
                if saved_row is not None and row.get("aut") == "fixer" and fixer_needs_game(root, row, fx):
                    # A live-game fixer still needs Claude, so Claude's account_hold stands.
                    row.clear()
                    row.update(saved_row)
                else:
                    # RIMMANDRAKE_RUN_ROAD_BACK_FIXERS_SAME_STAGE_SKIPPED_THEM: the road back's items get their fixers
                    # before the next cycle or visit launches (and an offline Gemini fixer/holder runs past Claude's
                    # account_hold).
                    launches = [m for m in launches if m != mod]
        elif dec in WAIT or dec in LAUNCH or dec in HOLDS:
            pass
        elif (st.get("seed_refused") or {}).get(mod):
            row.update(decision="seed_refused", why="its stage record could not be seeded: %s" % st["seed_refused"][mod])
        else:
            _route(root, cfg, s, f, row, ver, dstate, locked, open_items, fx.get("designer_unit", designer_unit),
                   fx.get("designer_chain", lambda m: designer_chain(m, now)), now=now,
                   fx_dhold=fx.get("designer_hold", designer_hold), fx_evidence=evidence,
                   fx_exam=fx.get("exam_gate", lambda m: exam_gate(root, m)), endings=endings, fx_version_bugs=vbugs,
                   fx_walk_owed=fx.get("walk_owed"), fx_walk_game=fx.get("walk_game"),
                   fx_signed=fx.get("coverage_signed"), fx_ticket_runs=fx.get("ticket_runs", ticket_runs),
                   fx_cannot_start=fx.get("cannot_start") or cannot_start_reader(now), fx_walk_prep=fx.get("walk_prep"),
                   fx_from_game=fx.get("from_game"),
                   fx_cards=fx.get("cards_states"), fx_plan=fx.get("live_plan"), fx_walk_look=fx.get("walk_look"))
            if row.get("decision") == "designer_blocked":
                # a Designer blocked on a filed fix item (a pipeline defect) gets that item's one fixer run; the mod
                # stays paused meanwhile (RIMMANDRAKE_BUDGET_DESIGNER_EXAM_HELPERS_FIVE_READERS_ZERO_SLOTS)
                _stop_tickets(fx, row, s, dst, now, kind="blocked", cfg=cfg)
        if row.get("aut") in ACTS:
            # the pipeline's lock (re-pin, lift) is an act, not a run: no slot; tried once (transient faults up to
            # launch_tries)
            x = (s.get("steward") or {}).get(row["steward_key"])
            if row["aut"] == "autopreflight" and _preflight_unit_holds(row, x, root, fx):
                continue
            if row["aut"] == "autowalklook" and _walk_look_unit_holds(row, s, root, fx):
                continue
            x = (s.get("steward") or {}).get(row["steward_key"])     # _walk_look_unit_holds may drop a wait's entry
            # a walk look that failed is looked at again once the tick's pipeline code changed since (the fix of a
            # pipeline fault may have landed, as _retriable reads a failed launch), before any form repair run
            # (RIMMANDRAKE_NO_SECOND_WALK_LOOK_OF_A_MOD_WHILE_THE: Ignition waited 65 min and two repair runs on a
            # fault b9fae97bfb had fixed on main)
            fresh = row["aut"] == "autowalklook" and MD.code_changed(cfg, x or {})
            if x and not (x.get("failed") and (wait_refusal(x.get("failed"))
                                               or ((transient(x.get("failed")) or fresh)
                                                   and tries_left(cfg, row["mod"], x.get("tries"))))):
                row.update(decision="launch_failed", aut=None,
                           why=({"autolock": "the pipeline's 0.1.0 lock of %s was tried (%s) and VERSION.json still "
                                             "reads unlocked; ",
                                 "autorepin": "the pipeline's re-pin of %s was tried (%s) and the grant still waits on "
                                              "the re-pin; ",
                                 "autorelease": "the pipeline's release of %s's granted look was tried (%s) and "
                                                "judging still reads stopped; ",
                                 "autounblock": "the pipeline's lift of %s's Designer block was tried (%s) and stage.json "
                                                "still reads blocked; ",
                                 "autogameonly": "the pipeline's game-only exit of %s to Stage 6 was tried (%s) and the "
                                                 "record still reads an offline stage; ",
                                 "autovisit": "the pipeline's move of %s back to Stage 6 for its owed checks was tried "
                                              "(%s) and the record still reads its walk stage; ",
                                 "autodeploy": "the pipeline's deploy of %s's walk build was tried (%s) and the walk "
                                               "folder still reads stale; ",
                                 "autoexit": "the program exit of %s was tried (%s) and the stage has not changed; ",
                                 "autopreflight": "the preflight unit of %s ran (%s) and preflight.json still is not "
                                                  "this version's; ",
                                 "autotableflags": "the pipeline's repair of %s's test_table.json runnable flags was "
                                                   "tried (%s) and the table still lacks runnable flags; ",
                                 "autocard": "the program's completion of a card of %s was tried (%s) and the record "
                                             "still reads it open; ",
                                 "autowalklook": "the walk look of %s on this build was tried (%s) and no READY or NOT "
                                                 "READY look record of it stands; "}[row["aut"]])
                           % (mod, str(x.get("failed") or x.get("landed") or "ended")) +
                           "`maturation_dispatch.py clear %s --why ...` un-pauses it" % mod)
                if row.get("repin_sources") is not None:
                    row["need"] = "%s: PAUSED, the grant waits on the re-pin; the pipeline's re-pin was tried (%s): %s" % (
                        mod, str(x.get("failed") or x.get("landed") or "ended"), _repin_cmd(mod, row["repin_sources"]))
            else:
                row["retry_of"] = dict(x or {})
                launches = [m for m in launches if m != mod] + [mod]
                acts.add(mod)
            continue
        # one automatic run per state, then a steward or fixer within the caps
        if row.get("aut"):
            launches = [m for m in launches if m != mod]
            ok, why = _gate(cfg, s, row,
                            None if base is None else base + sum(
                                1 for r in rows if r["mod"] in launches and r["mod"] not in acts and MD.takes_slot(r)),
                            ver, live=f.get("live_units"), f=f, root=root, fx=fx)
            if ok:
                launches = launches + [mod]
            else:
                if why[0] == "slots_full":
                    row["waits_on"] = "a free slot for the %s run on %s" % (
                        row["aut"], row.get("fix_item") or row.get("steward_kind"))
                elif why[0] == "live":
                    row["waits_on"] = why[1]
                elif why[0] == "provider_unavailable":
                    row["need"] = "%s: %s" % (mod, why[1])
                row.update(decision=why[0], aut=None, why=why[1] + (
                    "; it was for: %s" % str(row["steward_why"]) if row.get("steward_why") else ""))
    return rows, launches


def _repin_cmd(mod, sources):
    return "python3 src/RimMandrake/rimflow/designer_stage.py repin design/concepts/%s %s --why \"...\"" % (
        mod, " ".join("--source %s" % sv for sv in sources) or "--source OWNER:<tsn>@<commit> ...")


def _repin_route(fx, root, row, dst, ver):
    """RIMMANDRAKE_REPIN_WHEN_GRANT_ITEMS_CLOSE: the grant waits on the re-pin alone. designer_stage.repin_sources
    finds the cards of his each fix carries out (the checks of a hand re-pin, its dry run the last word): found, the
    pipeline re-pins as an act (autorepin, like the autolock: no brief, no run, one landing); refused, the mod stays
    PAUSED and its line names the wait, the hand command and the refusal record. Never a CONDUCTOR source."""
    import designer_stage as DS
    mod, g = row["mod"], (dst or {}).get("coverage_release_granted") or {}
    try:
        sources, refusal = (fx["repin_plan"](mod) if "repin_plan" in fx
                            else DS.repin_sources(M.mod_dir(root, mod), repo=root))
    except Exception as e:      # noqa: BLE001  an unreadable history is a refusal, never the tick's crash
        sources, refusal = [], {"clause": DS.REPIN_CLAUSE, "evidence": ["%s: %s" % (type(e).__name__, e)],
                                "observed": "the commits since the pin could not be read",
                                "would_pass": DS.REPIN_WOULD_PASS,
                                "smallest_fix": {"what": "repair what the error names; the next tick tries again",
                                                 "attainable": "yes", "cost": "rerun"}}
    lead = "judging stopped; the grant (%s) has its --after items closed and waits on the re-pin" % g.get("at")
    if refusal is None:
        row.update(aut="autorepin", decision="autorepin", steward_key="%s|repin|%s" % (ver, g.get("at")), need=None,
                   repin_sources=list(sources),
                   why="%s: the pipeline re-pins, citing %s (his cards; TEXT@ is a change of scene test text only, no bar; "
                       "designer_stage.repin's own checks passed dry)" % (
                       lead, ", ".join(sources)))
        row["steward_why"] = "the re-pin the grant waits on, citing %s" % ", ".join(sources)
        return
    fix = refusal.get("smallest_fix") or {}
    said = "refused (%s): %s; evidence: %s; would pass: %s; smallest fix: %s" % (
        refusal.get("clause"), refusal.get("observed"), "; ".join(str(e) for e in refusal.get("evidence") or []),
        refusal.get("would_pass"), fix.get("what") if isinstance(fix, dict) else fix)
    row["refusal"] = refusal
    row["why"] = "%s; %s, and the pipeline's re-pin %s" % (str(row.get("why") or ""), lead, said)
    row["need"] = "%s: PAUSED, the grant waits on the re-pin: %s; the pipeline's re-pin %s" % (
        mod, _repin_cmd(mod, sources), said)


def _stop_tickets(fx, row, s, dst, now, kind="stop", root=None, ver=None, cfg=None):
    """RIMMANDRAKE_RUN_FIX_TICKETS_WHILE_PAUSED: a coverage-stopped mod stays paused, but its own open fix tickets get
    one fixer run each (the road-back fixer, extended): a live run on a ticket is waited on and booked as its run, an
    earlier run on it counts as spent, and the status names the ticket. No ticket or an unreadable ledger: as before.
    RIMMANDRAKE_REPIN_WHEN_GRANT_ITEMS_CLOSE: once no ticket run is live and the grant waits on the re-pin alone, the
    re-pin is owed before any other ticket (_repin_route)."""
    lead = "judging stopped" if kind == "stop" else "the Designer is blocked"
    try:
        if kind == "blocked":
            tk = (fx["blocked_tickets"](row["mod"], dst) if "blocked_tickets" in fx
                  else blocked_tickets(dst, ledger_items()))
        else:
            tk = fx["stop_tickets"](row["mod"], dst, s) if "stop_tickets" in fx else stop_tickets(dst, s, ledger_items())
    except Exception:       # noqa: BLE001  an unreadable ledger leaves the plain pause
        tk = None
    runs_of = fx.get("ticket_runs", ticket_runs)
    fixed = s.setdefault("fixers", {}) if tk else {}
    for t in tk or []:
        for unit, status in runs_of(t["id"]):
            if status == "launch_failed":
                continue
            fixed.setdefault(t["id"], {"item": t["id"], "unit": unit, "hand": True, "at": now})
            if status in ("launching", "running"):
                row.update(decision="live", waits_on="%s (fix ticket %s)" % (unit, t["id"]), need=None,
                           why="%s and stays paused; its fix ticket %s has a live run %s" % (lead, t["id"], unit))
                return
    if kind == "blocked" and tk == []:
        _unblock_route(fx, row, s, dst)
        return
    if kind == "stop" and root is not None and tk is not None:
        try:
            owed = repin_owed(root, row["mod"], dst, fx["ledger_items"]() if "ledger_items" in fx else None)
        except Exception:   # noqa: BLE001  an unreadable grant or ledger leaves the plain pause
            owed = False
        if owed:
            _repin_route(fx, root, row, dst, ver)
            return
        try:
            due = release_due(root, row["mod"], dst, fx["ledger_items"]() if "ledger_items" in fx else None)
        except Exception:   # noqa: BLE001  an unreadable grant or ledger leaves the plain pause
            due = False
        if due:
            at = dst["coverage_release_granted"].get("at")
            row.update(aut="autorelease", decision="autorelease", steward_key="%s|release|%s" % (ver, at), need=None,
                       why="judging stopped; the grant (%s) waits on nothing: the pipeline applies its one granted "
                           "look" % at)
            row["steward_why"] = "the granted coverage look that is due"
            return
    if not tk:
        return
    # untried tickets first, then any whose fixer launch failed (no unit): _gate retries or spends it
    # (RIMMANDRAKE_RETRY_FAILED_FIX_TICKET_LAUNCH_WHILE_PAUSED)
    todo = [t["id"] for t in tk if t["id"] not in fixed] + [
        t["id"] for t in tk if t["id"] in fixed and _retriable(fixed[t["id"]], cfg, row["mod"])]
    ids = ", ".join(t["id"] for t in tk)
    if todo:
        row.update(aut="fixer", fix_item=todo[0], decision="fixer", need=None, fix_for=kind,
                   why="%s; its fix ticket %s (of %d open: %s) gets one fixer run while the mod stays "
                       "paused" % (lead, todo[0], len(tk), ids))
    else:
        row["why"] = str(row.get("why") or "") + "; every open fix ticket (%s) has had its one fixer run and is still open" % ids
        row["need"] = (row.get("need") or "%s: PAUSED, %s" % (row["mod"], lead)) + \
            "; its open fix tickets (%s) have each had their one fixer run" % ids


def classify(cfg, st, rows, now):
    """After the acts: one class per row (launched, failed and waiting rows read as they ended this tick)."""
    queue = st.get("ingame_queue") or {}
    for row in rows:
        _klass(cfg, st.setdefault("mods", {}).setdefault(row["mod"], {}), row, now, queue)
    return rows


def _road_back_ids(s, rb):
    """-> the steward items whose filings make up this road back: the run that opened it and every steward run on the
    same state (version, stage, decision, cycle or visit: the first four fields of its key). A second steward on the
    same cycle replaces s["road_back"], so its sibling's open items are found here, never dropped."""
    book = s.get("steward") or {}
    opener = next((k for k, v in book.items() if isinstance(v, dict) and v.get("item") == rb.get("caused_by")), None)
    ids = [rb.get("caused_by")]
    if opener:
        pre = opener.split("|")[:4]
        ids += [v.get("item") for k, v in sorted(book.items()) if isinstance(v, dict) and v.get("item")
                and k.split("|")[:4] == pre and v.get("item") not in ids]
    # the in-game driver or blind judge files its own failures, caused by its own item (owner, 2026-11-20;
    # RIMMANDRAKE_RESUME_WRONG_CHECK_WORKER_WITH_MOD_FIX_EXTENSION): the last visit or cycle launched before the road
    # back opened is read too. Measured: FlowWorks visit 2's driver filed 8 items the tick never saw.
    t0 = rb.get("at") if isinstance(rb.get("at"), (int, float)) else None
    runs = [x for x in (s.get({"in_game": "ingame_auto", "blind_challenge": "blind_auto"}.get(rb.get("from"), "")) or [])
            if isinstance(x, dict) and x.get("item") and isinstance(x.get("at"), (int, float))
            and (t0 is None or x["at"] <= t0)]
    if runs:
        last = max(runs, key=lambda x: x["at"])["item"]
        if last not in ids:
            ids.append(last)
    return ids


def pilot_after():
    """-> rules.pilot_after_live_fails from run_rules.json: Relentless's own count of live endings since the
    last sitting that makes the next run a Test Pilot sitting (TEST_PILOT_WIRE_INTO_THE_PIPELINE_EARLY), reused
    unchanged, no new key (the Relentless freeze, 2026-11-06); 0 turns the step off; None when it cannot be read."""
    try:
        with open(settings_path(os.path.join(HERE, "run_rules.json")), encoding="utf-8") as fh:
            return int(json.load(fh).get("pilot_after_live_fails") or 0)
    except (OSError, ValueError, TypeError):
        return None


def _pilot_step(s, row, items, endings):
    """-> True when a live road-back item at Stage 6 owes a Test Pilot sitting (RIMMANDRAKE_ROUTE_SPENT_LIVE_FIXER_PILOT_BY_HAND:
    Explosive Knockback's walk-raid item ended LEFT OPEN three times live and both sittings were launched by hand). Its
    LEFT OPEN endings (M.ledger_live_endings: one per run, after its last TESTPILOT_SAT note) are counted from the launch
    of its last tick sitting that started (booked in s["fixers"] under ITEM|pilot|<tsn>; that sitting's own notes count
    nothing; a launch that never started is no sitting, so its key stays owed and _gate retries it);
    at pilot_after() of them the row is that sitting, keyed by the tsn of the ending that made it owed, so a sitting
    the void rule moved out of the book (killed) is the same sitting, retried. Fewer: False, the fixer path decides."""
    live = [x for x in items if (x or {}).get("needs") in M.LIVE_NEEDS]
    if not (live and M.game_takeable(row.get("stage")) and endings):
        return False
    n = pilot_after()
    if n == 0:          # the step is off
        return False
    got = endings([x["id"] for x in live]) if n else None
    if n is None or got is None:
        row["pilot_step"] = "UNMEASURED: %s" % ("run_rules.json pilot_after_live_fails cannot be read"
                                                if n is None else "the ledger cannot be read for the LEFT OPEN endings")
        return False
    book = s.get("fixers") or {}
    for x in live:
        e = got.get(x["id"]) or {}
        sat = [v for k, v in book.items() if str(k).startswith(x["id"] + "|pilot|") and isinstance(v, dict)
               and v.get("unit")]
        since = max([int(e.get("sat") or 0)] + [int((v.get("at") or 0) * 1e9) for v in sat])
        mine = {v.get("unit") for v in sat if v.get("unit")}
        ends = [y for y in e.get("ends") or [] if y.get("tsn", 0) > since and y.get("unit") not in mine]
        if len(ends) >= n:
            row.update(aut="fixer", pilot=True, fix_item=x["id"], fix_key="%s|pilot|%d" % (x["id"], ends[n - 1]["tsn"]),
                       decision="pilot", why="road-back item %s ended LEFT OPEN %d time(s) live since its last sitting "
                       "(the run store's count is %d): its next run is a Test Pilot sitting" % (x["id"], len(ends), n))
            return True
    return False


def pilot_brief(root, item, mod, why):
    """-> the brief of a tick sitting: testpilot_route's sitting brief (the run IS the rm-testpilot, any free host),
    then the bridge rules and the close rules every road-back run carries."""
    import testpilot_route as TR
    return ("# Test Pilot sitting: %s (%s)\n\nItem: %s. Seat BENCH. Launched by the Maturation tick's Test Pilot step.\n\n"
            "%s\n\nWhen the item's acceptance passes, land the fix with `./publish -m ... <paths>` and close the item "
            "with the published sha; otherwise write a note starting LEFT OPEN: on what still fails, after the "
            "TESTPILOT_SAT note. Drop nothing.\n%s\n%s" % (
                item, mod, item, TR.brief({"id": item, "why": why}, None, detached=True, agent=True), M.SELF_FIX_RULE,
                live_rules("%s Test Pilot sitting on %s" % (mod, item), mod)))


PILOT_AGENT = "rm-testpilot"


def pilot_env(env):
    """-> the env of a tick sitting: the run starts as `claude --agent rm-testpilot` (detached_helper.AGENT_ENV), so its
    role file is the system prompt, not a Read (RIMMANDRAKE_STOP_RESUME_REWRITING_CONTEXT_A_MILLION_AT_ONCE)."""
    import detached_helper as DH
    return dict(env or {}, **{DH.AGENT_ENV: PILOT_AGENT})


def pilot_run_model(root, default):
    """-> the tier a sitting runs on: run_store.pilot_tier, the agent file's own `model:` line (Fable 5.2, owner
    2026-11-16), repaired to its tier (role_launch.tier), which detached_helper's H4 gate takes and launches as its id.
    A full id was refused, "model 'claude-fable-5-2' is not one of fable, opus, sonnet", and FlowWorks paused
    (RIMMANDRAKE_PASS_PILOT_ALIAS_TO_THE_LAUNCH_GATE, 2026-11-21)."""
    import role_launch
    import run_store
    return role_launch.tier(run_store.pilot_tier(root, "rm-testpilot", default))


def open_road_back(root, row, item, now):
    """-> the road back a steward launch opens: {caused_by, at, from}, and after an in-game visit `cited`, the items its
    failed lines name (M.visit_cited_items), or `cited_unread` with the cause when its rows.jsonl cannot be read.
    design/specs/2026-11-21-visit-wait-cited-items/boundary.md."""
    rb = {"caused_by": item, "at": now, "from": row.get("stage")}
    if row.get("stage") == "in_game" and row.get("visit"):
        got = M.visit_cited_items(root, row["mod"], row["visit"])
        if got is None:
            rb["cited_unread"] = "visit_%s/rows.jsonl cannot be read" % row["visit"]
        elif got:
            rb["cited"] = got
    return rb


def adopt_walk_road_back(root, mod, s, rec=None):
    """Stage 8 has no tick steward, so the tick learns a walk's road back here
    (design/specs/2026-11-22-walk-result/boundary.md): when the record's newest move carrying `confirmed.walk_result`
    is newer than the tick's road back (or none is open), s["road_back"] becomes {caused_by: the result's item, at: the
    move's time, from: his_walk, cited: its fix and scene ids, walk_result, groups}. Each result is adopted once
    (s["walk_road_backs"]); pick and next-version items are never cited, so no fixer runs on them. -> True when
    adopted."""
    rec = M.load(root, mod) if rec is None else rec
    mv = next((m for m in reversed((rec or {}).get("moves") or []) if isinstance(m, dict)
               and (m.get("confirmed") or {}).get("walk_result")), None)
    if not mv:
        return False
    path = mv["confirmed"]["walk_result"]
    done = s.setdefault("walk_road_backs", [])
    if path in done:
        return False
    at = M._instant(mv.get("at"))
    rb = s.get("road_back")
    if isinstance(rb, dict) and isinstance(rb.get("at"), (int, float)) and at is not None and rb["at"] >= at:
        return False        # a newer road back decides first; this walk's is adopted when that one closes
    wr = M.read_walk_result(root, mod)
    data = wr.get("data") if wr.get("path") == path else None
    if not data:
        return False        # unreadable or replaced: the walk gate at Stage 7 refuses on it and says so
    s["road_back"] = {"caused_by": data.get("item") or path, "at": at, "from": "his_walk", "walk_result": path,
                      "cited": list(dict.fromkeys(list(data.get("fix") or []) + list(data.get("scene") or []))),
                      "groups": [list(g) for g in data.get("groups") or []]}
    done.append(path)
    return True


def walk_group(rb, item):
    """-> the fixer group of a walk road back that holds item (item first), or [item]."""
    for g in (rb or {}).get("groups") or []:
        if item in g:
            return [item] + [x for x in g if x != item]
    return [item]


def off_mod(x, mod):
    """-> the home of the open item x when that home places it off `mod`'s work (pipeline:, game:, machine:, fix:, another
    mod), else None. No home and `unplaced` are no reading: the item stays the mod's road-back work, as before. A home is
    the decision (mod_work.of, rule 3): measured 2026-11-27, 75 of 93 past road-back items name no home and no path, and
    a path alone misplaces a FlowWorks fix whose prose cites only its design/specs page."""
    h = (x or {}).get("home") if isinstance(x, dict) else None
    if not isinstance(h, str) or not h or h == "unplaced" or not mod or h == "mod:%s" % mod:
        return None
    return h


def game_items_run(s, ids, rb):
    """-> the newest live run booked on this road back (s["game_item_runs"], written when execute launched the visit's
    driver with row["game_items"]) that carried every one of `ids`, else None: the live game had its one try at them."""
    t0 = rb.get("at") if isinstance(rb.get("at"), (int, float)) else 0
    runs = [g for g in s.get("game_item_runs") or [] if isinstance(g, dict) and g.get("unit")
            and (g.get("at") or 0) >= t0 and set(ids) <= set(g.get("ids") or [])]
    return runs[-1] if runs else None


def road_back_open(s, rb, open_items, mod=None):
    """-> open_items over the road back's caused_by ids (_road_back_ids), and the items its visit's failed lines cite
    (rb["cited"]) as well; open_items is called without `named` when nothing is cited (the readers the selftests fake).
    mod: the mod whose road back it is; an item whose ledger home is not that mod's (off_mod) is left out. It is not the
    mod's work, so it gets no holder or fixer run of the mod and holds none of its stages: the Conductor filed the
    pipeline repair RIMMANDRAKE_SEAL_STEWARD_SECTION_BLIND_JUDGE_READ_IT_FIRST caused by FlowWorks' blind cycle 5, the
    tick ran FlowWorks' holder on it, and visit 14 waited on a free game (RIMMANDRAKE_FIX_REPAIR_RUN_HOLDS_MOD_VISIT_
    WAITS_GAME_IDLE; design/specs/2026-11-27-road-back-holds-own-work/boundary.md)."""
    cited = [c for c in rb.get("cited") or [] if c]
    ids = _road_back_ids(s, rb)
    got = open_items(ids, named=cited) if cited else open_items(ids)
    if got is not None and mod:
        got = [x for x in got if off_mod(x, mod) is None]
    # a walk's road back is its fix and scene lists, nothing more: the route run files every ticket of the walk with
    # caused_by the route item, pick, next-version and another mod's tickets too (FlowWorks walk 3, 2026-11-25), and
    # none of those gets a fixer run (design/specs/2026-11-22-walk-result/boundary.md, tick-runs-no-fixer-on-pick-or-next)
    if got is not None and rb.get("from") == "his_walk":
        got = [x for x in got if (x or {}).get("id") in cited]
    return got


def _book_live_runs(s, items, runs_of, now, row=None):
    """-> [(item, unit)] of the items whose detached run is live now. Each such run is booked as the item's one fixer run
    (s["fixers"], hand: True), so the tick starts no second run on it, then or after it ends: the Conductor launched the
    water drill of FlowWorks walk 3 before the walk result named it (tick-books-a-live-run-on-a-cited-item). runs_of None
    books nothing (the readers the selftests fake). A run store that cannot be read books nothing for that item and is
    said on `row` (runs_unread: UNMEASURED, the items and the first cause); the clone guard still refuses a twin."""
    live, unread = [], []
    if runs_of is None:
        return live
    fixed = s.setdefault("fixers", {})
    for x in items:
        iid = (x or {}).get("id")
        try:
            runs = runs_of(iid) if iid else []
        except Exception as e:   # noqa: BLE001  an unreadable run store books nothing; the clone guard still refuses a twin
            runs = []
            unread.append((iid, "%s: %s" % (type(e).__name__, e)))
        for unit, status in runs or []:
            if status in ("launching", "running"):
                if iid not in fixed or _retriable(fixed[iid], None):
                    fixed[iid] = {"item": iid, "unit": unit, "hand": True, "at": now}
                if fixed[iid].get("unit") == unit:
                    live.append((iid, unit))
                break
    if unread and row is not None:
        row["runs_unread"] = "UNMEASURED: the run store could not be read for %d of %d item(s) (%s): %s; no live run " \
                             "booked for them" % (len(unread), len(items), ", ".join(i for i, _ in unread), unread[0][1])
    return live


def cannot_start_reader(now=None, items=None, switches=None):
    """-> fn(item id) -> why no run can start on it now, or None (visit_first.cannot_start with owner False: an owner
    item keeps its one fixer). Kind owed, a dated wait ahead and a `./pipe off item:<ID>` switch. The ledger is read
    once per process (ledger_items); a control store that cannot be read gives no switch here (the launch's own
    `pipe off` gate in maturation_dispatch.tick still refuses on it, said)."""
    import visit_first as VF
    cache = {}

    def why(iid):
        if "items" not in cache:
            try:
                cache["items"] = items if items is not None else ledger_items()
            except Exception:   # noqa: BLE001 - a ledger that cannot be read classes nothing; open_items said it
                cache["items"] = {}
            try:
                cache["sw"] = switches if switches is not None else VF.item_switches()
            except Exception:   # noqa: BLE001
                cache["sw"] = {}
        return VF.cannot_start(cache["items"].get(iid), now, cache["sw"], owner=False)
    return why


def walk_prep_tickets(mod, root=None):
    """-> the open tickets of `mod` that visit_first sides on the path as walk tickets ("from his walk: before his
    walk"): his walk's work that no check of the visit reads, owed before his next walk. The mod's files are read
    under `root` (the tick's root; None reads this clone, VF.REPO). Raises when the mod's files or the ledger cannot be
    read (the caller says it)."""
    import visit_first as VF
    st = VF.add_switches(VF.mod_state(root or VF.REPO, mod))
    if not st.get("window"):
        return []
    items, by = VF.ledger()
    g = VF.gate(VF.mod_tickets(mod, items), st, items, by, VF.prose_reader(), VF.road_back(mod))
    return [i for i in g["on"] if str((g["sides"].get(i) or {}).get("why") or "").startswith(VF.WALK_SIDE)]


def _walk_prep(s, row, cfg, reader):
    """At Stage 7 (pre_human), before the walk-brief reader: each open walk ticket of the mod (walk_prep_tickets) gets
    one fixer run, the walk-finding brief (fix_for walk), one per tick. -> True when the row is that fixer. A ticket
    whose one run ended with it open is spent: the walk brief goes on and names nothing new (its reader reads the open
    tickets). A reading that could not be made is said on the row (walk_prep_unread) and the walk brief runs as before.
    Why: a walk ticket waits while the visit is owed (visit_first: "from his walk: before his walk, after the visit
    starts"); the visit's driver holds the mod's one run until it ends, so this is the first stage where it can run
    (RIMMANDRAKE_REPAIR_VISIT_FIRST_FIXER_RAN_BEFORE_OWED_VISIT)."""
    mod = row["mod"]
    try:
        ids = list(reader(mod))
    except Exception as e:  # noqa: BLE001
        row["walk_prep_unread"] = "%s: %s" % (type(e).__name__, e)
        return False
    fixed = s.setdefault("fixers", {})
    todo = [i for i in ids if i not in fixed] + [i for i in ids if i in fixed and _retriable(fixed[i], cfg, mod)]
    if not todo:
        if ids:
            row["walk_prep_spent"] = ids
        return False
    row.update(aut="fixer", fix_item=todo[0], fix_for="walk", decision="fixer", need=None,
               why="walk ticket %s (of %d open: %s) gets one fixer run before the walk brief: it is from his walk and "
                   "owed before his walk; no check of the visit read it" % (todo[0], len(ids), ", ".join(ids)))
    return True


def _road_back(s, row, open_items, now=None, moved=False, endings=None, cfg=None, ver=None, version_bugs=None,
               paused_items=None, runs_of=None, cannot_start=None, from_game=None):
    """-> True when the mod's open road back decides the row: a fixer on its next open item, fixers spent, or an
    unreadable ledger. Keyed on the road back being open, never on a stage change: blind_challenge -> blind_challenge
    is the road back ROADS_BACK draws for a blind cycle, so the stage never changes.
    With no open item it returns False, and the road back closes (is popped) when a tick saw it hold items (its fixers
    closed them) or when the mod has moved (moved: a next cycle or visit is owed, so the steward's landing is in this
    clone). Then the steward runs it covers are marked road_back_closed, so the state they read is a new state
    (_after_road_backs). An empty road back on an unmoved mod stays open: the clone's ledger may not hold the steward's
    filings yet; a steward that filed nothing stays spent.
    endings: the ledger reader of the Test Pilot step (_pilot_step); None leaves the step out.
    ver, version_bugs: the version and the reader of its open offline Problems (read_version_bugs), read when every
    open item needs the live game at an offline stage: they get their fixer runs first, then the game-only exit.
    paused_items: the reader of the items that only a paused raid scene cites (M.paused_scene_items); None reads none.
    runs_of: the reader of an item's detached runs (ticket_runs); a live run on an open item is booked as its fixer run
    (_book_live_runs). None books nothing.
    cannot_start: fn(id) -> why no run can start on the item now (cannot_start_reader), or None, which reads none. Such
    an item gets no fixer and holds nothing: with no other item left to work the row keeps the stage's own decision
    (the owed visit) and names them in cannot_start_items; the road back stays open (RIMMANDRAKE_REPAIR_VISIT_FIRST_
    FIXER_RAN_BEFORE_OWED_VISIT: at 2:05 PM PST 2026-11-28 the tick ran a holder on an owed reading of visit 14 in
    place of visit 14).
    from_game: fn(mod) -> M.came_from_stage6 of its record (True, False, or None when it cannot be read); None reads
    True (the readers the selftests fake). The game-only exit goes back to Stage 6 only on a record that came here from
    Stage 6, as the move's `game_only` clause requires; on any other answer the game-only items hold nothing and the
    stage runs (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_TEN: a road back of Pyrelands 0.2.0 outlived the
    version, and the exit was refused `game_only` on 0.3.0, which came to offline_build from preflight)."""
    rb = s.get("road_back")
    if not rb:
        return False
    ids = _road_back_ids(s, rb)
    items = road_back_open(s, rb, open_items, mod=row.get("mod"))
    if items is None:
        row.update(decision="blind", why="the ledger cannot be read for the road-back items")
        return True
    if items:
        rb["had_items"] = True      # a tick saw it hold items: its closing is a new state
        live_runs = _book_live_runs(s, items, runs_of, now, row)
        # offline stages never wait for a game: at one, an item only the game can show gets no run; it is Stage 6 work
        # (RIMMANDRAKE_CLOSE_OFFLINE_STAGE_ITEMS_OFFLINE_GAME_WAS_DEMANDED)
        game = ([x for x in items if (x or {}).get("needs") in M.LIVE_NEEDS]
                if row.get("stage") in M.OFFLINE_STAGES else [])
        work = [x for x in items if x not in game]
        if not work and M.WORDS.index(row.get("stage")) + 1 == M.WORDS.index("in_game"):
            # at Stages 4/5 the move to in_game is the FORWARD exit (the cycle's exit reading, the steward's confirm,
            # the certificate): a DISPATCH game-only exit there is refused every time, so the game-only items hold
            # nothing here; the blind cycle runs and its steward advances (Pyrelands' cycle 5 was replaced by that
            # refused act, RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_FIVE)
            row["game_only_items"] = [x["id"] for x in game]
            return False
        if not work and from_game is not None and from_game(row.get("mod")) is not True:
            # no move from in_game on this record (a road back that outlived its version, or a record that cannot be
            # read): the move's `game_only` clause refuses the exit every time, so the game-only items hold nothing
            # here and the stage's own decision runs; they are Stage 6 work when the version gets there
            row["game_only_items"] = [x["id"] for x in game]
            return False
        if not work:
            # the record goes back to Stage 6 by the tick's own act, once the version's offline Problems are built: the
            # game-only items are never tried on a build those fixes then change
            # (RIMMANDRAKE_UNPARK_FLOWWORKS_STUCK_AT_OFFLINE_STAGE_EIGHT_HOURS; it printed the move for a hand, and
            # FlowWorks sat at Stage 3 for 515 minutes)
            ids6 = [x["id"] for x in game]
            mod, stage = row.get("mod"), row.get("stage")
            vb = (version_bugs or read_version_bugs)(mod, ver)
            if vb is None or getattr(vb, "ok", True) is False:
                row.update(decision="blind", aut=None, why="every open road-back item (%s) needs a game, and "
                           "%s %s's own open Problems cannot be read (%s): no game-only exit on a guess" % (
                               ", ".join(ids6), mod, ver or "(version unknown)",
                               getattr(vb, "cause", None) or "no answer"))
                return True
            if not vb:
                row.update(aut="autogameonly", decision="autogameonly", steward_key=gameonly_key(ver, stage, ids6),
                           game_only_items=list(ids6), need=None,
                           why="every open road-back item (%s) is a fault only the game can show, %s is an offline "
                               "stage, and %s %s has no open offline Problem: the pipeline takes the game-only exit "
                               "back to Stage 6" % (", ".join(ids6), stage, mod, ver))
                row["steward_why"] = "the game-only exit of %s at %s (%s)" % (mod, stage, ", ".join(ids6))
                return True
            fixed = s.setdefault("fixers", {})
            todo = [x for x in vb if x["id"] not in fixed] + [
                x for x in vb if x["id"] in fixed and _retriable(fixed[x["id"]], cfg, mod)]
            names = ", ".join(x["id"] for x in vb)
            if todo:
                row.update(aut="fixer", fix_item=todo[0]["id"], fix_for="version", decision="fixer", need=None,
                           why="every open road-back item (%s) needs a game; first %s %s's open offline Problem "
                               "%s (of %d: %s) gets one fixer run, then the pipeline takes the game-only exit" % (
                               ", ".join(ids6), mod, ver, todo[0]["id"], len(vb), names))
            else:
                row.update(decision="fixer_spent", aut=None,
                           why="every open road-back item (%s) needs a game, and %s %s's open offline Problems "
                               "(%s) have each had their one fixer run and are still open; for a pilot mod the tick "
                               "sends the game-only items to the first free game (pilot_holders), any other mod waits "
                               "on the hand move below" % (", ".join(ids6), mod, ver, names),
                           need="%s: PAUSED, the game-only exit waits on %s %s's open offline Problems (%s), each "
                                "fixer-run once; close them, or take the exit by hand: %s" % (
                                mod, mod, ver, names, M.game_only_cmd(mod, ids6)))
            return True
        items = work
        if cannot_start:
            no = {x["id"]: cannot_start(x["id"]) for x in items}
            no = {i: w for i, w in no.items() if w}
            if no:
                row["cannot_start_items"] = no
                items = [x for x in items if x["id"] not in no]
                if not items:
                    return False        # nothing of the road back can start: the stage's own decision stands
        if _pilot_step(s, row, items, endings):
            return True
        fixed = s.setdefault("fixers", {})
        # a fixer whose launch failed (no unit) goes back to _gate, which retries it or calls it spent
        # (RIMMANDRAKE_RETRY_ROAD_BACK_FIXER_AFTER_TRANSIENT_LAUNCH_FAIL)
        # untried items first, so a failure whose retries are spent never starves the items behind it
        todo = [x for x in items if x["id"] not in fixed] + [
            x for x in items if x["id"] in fixed and _retriable(fixed[x["id"]], cfg, row["mod"])]
        if not todo and live_runs:
            row.update(decision="live", aut=None, need=None, waits_on=", ".join("%s (road-back item %s)" % (u, i)
                                                                               for i, u in live_runs),
                       why="every open road-back item has had its run booked; %s still running" % ", ".join(
                           "%s on %s" % (u, i) for i, u in live_runs))
            return True
        if todo:
            row.update(aut="fixer", fix_item=todo[0]["id"], decision="fixer",
                       why="road-back item %s (of %d open, caused by %s) gets one fixer run" % (
                           todo[0]["id"], len(items), " or ".join(ids)))
            if rb.get("from") == "his_walk":    # his finding: never dropped as a wrong check (walk-result page)
                row.update(fix_for="walk", walk_result=rb.get("walk_result"), walk_group=walk_group(rb, todo[0]["id"]))
            elif rb.get("from") == "in_game" and len(todo) > 1:
                # the faults an in-game visit sent back are fixed together in ONE run before the next judging (owner,
                # 2026-12-05; design/specs/2026-12-05-batch-fix-before-counted-pass/boundary.md)
                row.update(fix_items=[x["id"] for x in todo],
                           why="road-back items %s (of %d open, caused by %s) get ONE fixer run that fixes them all" % (
                               ", ".join(x["id"] for x in todo), len(items), " or ".join(ids)))
            return True
        # a spent item whose window is `owner` waits for his act, not a pipeline one: it holds the next cycle or visit
        # only when a failed line of the visit cites it (a bar rests on it) or the visit record was not read
        # (RIMMANDRAKE_UNBLOCK_PYRE_VISIT_SIX_HELD_BY_AN_ART_PICK_THAT_IS_HIS; design/specs/2026-11-21-visit-wait-
        # cited-items/boundary.md §The rule for an item that waits for him)
        cited = set(c for c in rb.get("cited") or [] if c)
        his = [x for x in items if (x or {}).get("needs") == "owner" and x["id"] not in cited
               and not rb.get("cited_unread")]
        if his:
            row["owner_items"] = [x["id"] for x in his]
        # an item that only a paused raid scene's failed rows cite: the paused scene makes no road back and pauses no mod
        # (design/specs/2026-11-23-raid-tests-paused/boundary.md; FlowWorks visit 9)
        shut = set(paused_items([x["id"] for x in items if x not in his])) if paused_items else set()
        if shut:
            row["paused_raid_items"] = sorted(shut)
        rest = [x for x in items if x not in his and x["id"] not in shut]
        if not rest:
            return False
        if M.game_takeable(row.get("stage")) and all((x or {}).get("needs") in M.LIVE_NEEDS for x in rest):
            # at Stage 6 every spent item is a fault only the live game shows: its offline fixer could not see it. The
            # stage's own decision (the owed visit's driver, on a free game by pick_game, under every hold, ceiling and
            # spend stop of decide_ingame) carries them, once (RIMMANDRAKE_BUILD_TICK_STARTS_LIVE_RUN_WHEN_FIXER_SPENT_
            # NEEDS_GAME: Graffiti paused fixer_spent at 21:29Z on 2026-12-06 with ArchBig and ArchSmall free)
            gids = [x["id"] for x in rest]
            ran = game_items_run(s, gids, rb)
            if not ran or row.get("decision") == "live":
                row["game_items"] = gids
                row["why"] = "%s; it carries the open road-back item(s) %s, each a fault only the live game shows, " \
                             "whose one fixer run is spent%s" % (row.get("why"), ", ".join(gids), (
                                 " (%s carries them)" % ran["unit"]) if ran else "")
                return False
            row.update(decision="fixer_spent", why="every open road-back item (%s) needs the live game, had its one "
                       "fixer run and its one live run (%s), and is still open" % (", ".join(gids), ran["unit"]))
            return True
        row.update(decision="fixer_spent", why="every open road-back item (%s) has had its one fixer run and "
                   "is still open" % ", ".join(x["id"] for x in rest))
        return True
    if not (rb.get("had_items") or moved):
        return False
    s.pop("road_back", None)        # every road-back item closed: the mod moves on (visit N+1 when it arrives)
    for v in (s.get("steward") or {}).values() if rb.get("had_items") else ():
        if isinstance(v, dict) and v.get("item") in ids:
            v.setdefault("road_back_closed", now)
    row["road_back_closed"] = rb["caused_by"]
    return False


def _after_road_backs(s, key):
    """-> (key, [items]): a steward key whose run opened a road back now closed names a new state (its fixers ran and
    closed what it filed), so the key grows `|after:<item>` once per closed road back; one whose state another run
    worked after it ended (_mark_worked) grows `|worked:<t>`. Unmarked keys are unchanged."""
    book, after = s.get("steward") or {}, []
    while isinstance(book.get(key), dict) and (book[key].get("road_back_closed") or book[key].get("worked_after")):
        if book[key].get("road_back_closed"):
            after.append(book[key].get("item"))
            key = "%s|after:%s" % (key, book[key].get("item"))
        else:
            key = "%s|worked:%d" % (key, int(book[key]["worked_after"]))
    return key, after


def _mark_worked(s, ver, stage, live, now, ended=None):
    """A steward run that ended on an unmoved state is spent for that state, but a run of another unit (a builder, a
    fixer) live on the mod at the same stage after it ended is new work: the next reading of that state is a new state.
    Pyrelands 2026-11-16: its 'ready' steward refused a false pass, builders closed the owed tickets, and the same
    'every exit test passes' key read steward_spent for good (RIMMANDRAKE_UNSTICK_FIVE_STILL_MODS_TWO_OF_TWELVE_MOVING).
    A run that began and ended between two ticks of this reading is never seen live, so an ended run of another unit
    whose end is later than the steward's own end counts too (`ended`, the mod's ended runs with their `end`): Gimme
    Some Slack 2026-11-17, a Fable run worked stage 6 for hours after the visit steward ended and the key still read
    steward_spent (RIMMANDRAKE_SEE_RESCUE_RUN_ON_ITS_MOD)."""
    live = [u for u in live or [] if u]
    ends = {r.get("unit"): r.get("end") for r in ended or []
            if isinstance(r, dict) and r.get("unit") and isinstance(r.get("end"), (int, float))}
    if not live and not ends:
        return
    for k, v in (s.get("steward") or {}).items():
        if not (isinstance(v, dict) and v.get("unit") and not v.get("worked_after") and v["unit"] not in live
                and str(k).startswith("%s|%s|" % (ver, stage))):
            continue
        if live:
            v["worked_after"] = now
            continue
        mine = ends.get(v["unit"])          # the steward's own end; unread means it is not known to have ended
        later = [e for u, e in ends.items() if u != v["unit"] and mine is not None and e > mine]
        if later:
            v["worked_after"] = max(later)


def walk_game(letter="a"):
    """-> None when nothing guards a look on the game that holds the walk savegame (ArchBig unless it is ArchSmall's), else
    the line that says what does (his hold, a stop, or a record that cannot be read)."""
    try:
        import game_lock as GL
        r = GL.query(letter)
    except Exception as e:      # noqa: BLE001
        return "who holds the walk game could not be read (%s: %s)" % (type(e).__name__, e)
    return r.get("line") if r.get("code") in (GL.EX_HIS, GL.EX_BLIND) else None


def _walk_owed(root, row, ver, owed=None):
    """Route owed checks before his walk and show them as findings once the walk is ready."""
    mod, stage = row["mod"], row["stage"]
    wo = owed(root, mod) if owed else M.walk_owed(root, mod, deploy_stamp=True)
    checks = sorted(wo["owed"])
    if not checks:
        if wo["why"]:
            row["walk_note"] = "Whether an in-game check is owed could not be read: %s" % "; ".join(wo["why"])
        return False
    said = "%d in-game check(s) owed before he walks: %s" % (len(checks), ", ".join(checks))
    if stage == "his_walk":
        row["walk_note"] = "Checks owed on the record: %s" % ", ".join(checks)
        return False
    row.update(aut="autovisit", decision="autovisit", visit_checks=checks, need=None,
               why="%s; the pipeline sends the mod back to Stage 6 for only these" % said, steward_why=said,
               steward_key="%s|%s|autovisit|%d|%s" % (
                   ver, stage, len(M.ingame_openings(M.load(root, mod))), _h(checks)))
    return True


def _stale_walk(f):
    """-> the exit's one reason when an ended in-game visit owes only the deploy of the walk build, else None. A steward
    may not stop a game, and no DLL is written under a running one (Explosive Knockback, 2026-11-24: a steward waited two
    hours for an ArchBig that was never both free and down), so that deploy is the pipeline's, in its own unit (maturation_dispatch.game_deploy_launch, kind walk)."""
    why = [str(x) for x in ((f.get("exit") or {}).get("why") or [])]
    return why[0] if len(why) == 1 and why[0].startswith(M.STALE_WALK) else None


def _blind_match(f):
    """-> the exit's reason that says the build match could not look (a read that ends by itself), else None. A steward
    can do nothing about it (Explosive Knockback, 2026-11-24 8:46 AM PST: ENOMEM on two DLC About.xml files read as
    missing DLC, and a steward was launched)."""
    return next((str(x) for x in (f.get("exit") or {}).get("why") or [] if str(x).startswith(M.BLIND_MATCH)), None)


def _fix_chain_ended(f):
    """-> the exit's reason that says a fix chain ended (a fresh reader's fix, fixed again by its validator), else None.
    A steward would be the third reader, so none is launched (maturation.FIX_CHAIN_ENDED)."""
    return next((str(x) for x in (f.get("exit") or {}).get("why") or [] if M.FIX_CHAIN_ENDED in str(x)), None)


def _route(root, cfg, s, f, row, ver, dstate, locked, open_items, fx_dunit=designer_unit, fx_dchain=None, now=None,
           fx_evidence=None, fx_exam=None, endings=None, fx_version_bugs=None, fx_walk_owed=None, fx_walk_game=None,
           fx_signed=None, fx_ticket_runs=None, fx_cannot_start=None, fx_walk_prep=None, fx_cards=None, fx_plan=None,
           fx_from_game=None, fx_dhold=None, fx_walk_look=None):
    mod, dec, stage = row["mod"], row.get("decision"), row.get("stage")
    if stage == "passed":
        row.update(decision="rested", why=RESTED)
        return
    if stage == "his_walk":
        _walk_owed(root, row, ver, fx_walk_owed)
        if walk_look_route(root, row, ver, fx_walk_look, s=s, f=f):      # the look is owed before any walk is offered
            row["why"] = "%s; the walk is not offered to him until the look reads READY (the stage stays)" % row["why"]
            return
        try:
            failed = sorted(t for t, r in M.BM.carried_rows(root, mod).items() if t
                            and str(r.get("verdict") or "").upper() == "FAIL" and not M.LK.spoiled(r))
        except (OSError, ValueError) as e:
            failed = []
            unread = "Could not read the recorded checks (%s)" % e
        else:
            unread = None
        findings = M.read_walk_result(root, mod)
        notes = [row.get("walk_note"), "Recorded failing checks: %s" % ", ".join(failed) if failed else None,
                 unread, findings["path"], *findings["why"]]
        why = ". ".join([OWNER_STAGES[stage]] + [x for x in notes if x])
        row.update(decision="owner", why=why, card="%s %s. %s." % (mod, ver, why))
        return
    dst = dstate(mod)
    lc = chain_owed(dst)
    if lc and (fx_signed or (lambda m: coverage_signed(root, m)))(mod) is True:
        lc = None       # a signed tree has had its look (the owner certificate carried past the change included)
    if lc:
        # RIMMANDRAKE_SPARE_EXAM_RETAKE_WHEN_ONLY_SCENES_MOVED: an exam still passing its gate on the current tree and
        # sheet (a change that moved only scenes) stands; its Readers would re-answer identical inputs
        xerrs, xth = fx_exam(mod) if fx_exam else ([], None)
        exam_step = ("the Cold Reader exam passes its gate on the current tree %s and sheet (the change left both as "
                     "examined), so it stands: no retake; confirm the gate reads clean (`coverage_judge.py status` names "
                     "no exam error) just before the look" % str(xth)[:12]) if xth and not xerrs else (
                    "retake the Cold Reader exam on the new tree: " + RETAKE_STEP % mod + "retake it by "
                    "src/RimMandrake/rimflow/roles/designer_exam.md in full (the Challenger's scenarios and the control "
                    "copy included: an exam failing its gate makes the judge skip); once it passes, record its read "
                    "map (`exam_retake.py record design/concepts/%s`) and land exam_reads.json with exam.json" % mod)
        _steward(row, "chain", "%s|chain|%s" % (ver, lc.get("at")),
                 "a locked change landed %s and no coverage look has followed it: re-pin, Cold Reader exam %s, "
                 "ONE coverage-judge look" % (lc.get("at"), "check" if xth and not xerrs else "retake"),
                 "the locked change of %s (%s): check its re-pin (designer_stage.py repin, already done when the history "
                 "says re-pinned), %s, then give it ONE coverage-judge look "
                 "(coverage_judge.py release <dir> --why ...; when stage.json holds coverage_release_granted, that plain "
                 "release applies the grant as the final look and refuses until its `after` items close: add no "
                 "release of your own, and close an `after` item whose notes say its work landed, with its published "
                 "sha, after checking that sha is on origin/main). The release lifts the block, so publish it with "
                 "your stage-4 `designer_stage.py open <dir> --run <id>`; after the stage-4 close, claim stage 5 the "
                 "same way and publish the claim BEFORE `coverage_judge.py run <dir>`, so the launcher's stage-5 run "
                 "(whose pre-step is the judge) cannot open beside it; after the look, close the claim with "
                 "`RM_ROLE_UNIT=<id> python3 src/RimMandrake/rimflow/role_launch.py stage5-program <dir>`, or, when "
                 "judging stopped, `designer_stage.py close <dir> --run <id> --tokens 0` with no result.json (the "
                 "block stays for him; stage5-program would return the gaps to stage 3) "
                 "(RIMMANDRAKE_GUARD_ONE_COVERAGE_LOOK_STEWARD_LAUNCHER_BOTH_RAN). Before the look, write "
                 "coverage_fixes.json against the last verdict's judge: one claim per gap whose fix landed, its "
                 "evidence the fix's sha and acceptance test; a gap with no claim is carried open whatever the judge "
                 "finds (RIMMANDRAKE_CLAIM_FIXED_GAPS_BEFORE_FINAL_LOOK_JUDGE_AGREED). Never a second look." % (
                     lc.get("at"), str(lc.get("why")), exam_step))
        return
    # an open road back: its filed items are fixed before the mod moves on, whether or not the steward moved its stage
    if stage in ROAD_BACK_STAGES and _road_back(s, row, open_items, now, endings=endings, cfg=cfg, ver=ver,
                                                version_bugs=fx_version_bugs,
                                                paused_items=lambda ids: M.paused_scene_items(root, mod, ids),
                                                runs_of=fx_ticket_runs, cannot_start=fx_cannot_start,
                                                from_game=fx_from_game or (
                                                    lambda m: M.came_from_stage6(M.load(root, m)))):
        return
    if row.get("road_back_closed") and dec == "stopped":
        s.pop("stopped", None)
    if stage == "pre_human" and _walk_owed(root, row, ver, fx_walk_owed):
        return
    if stage in (UNM, "designer", "intake") or stage is None:
        _designer_lane(row, mod, ver, dst, locked, fx_dunit, fx_dchain, evidence=fx_evidence, exam=fx_exam,
                       root=root, dhold=fx_dhold)
        return
    if stage in ("preflight", "pre_human") and dec == "not_offline":
        live = [u for u in f.get("live_units") or [] if u]
        if live and (stage == "preflight" or not set(live) <= RC.builder_units(s)):
            names = ", ".join(live)
            row.update(decision="live", waits_on=names, why="waiting for %s to finish writing the record" % names)
            return
        if live:
            row["beside"] = live
    if stage in EARLIER_CARD_STAGES and _redo_earlier_card(root, row, ver, f, s, fx_cards):
        return
    if stage == "preflight" and dec == "not_offline":
        ok, why = M.read_preflight_exit(root, mod, ver)
        if ok:
            _autoexit(row, ver, "offline_build", why, (f.get("arrived") or {}).get(stage))
        elif _preflight_owed(root, mod, ver, why):
            # RIMMANDRAKE_RUN_PREFLIGHT_PROGRAM_WHEN_RECORD_NAMES_OLD_VERSION: no record of this version yet, so the
            # one preflight program runs in its own unit (zero tokens); its record is read on a later tick
            row.update(aut="autopreflight", decision="autopreflight", need=None,
                       steward_key="%s|preflight|autopreflight" % ver,
                       why="%s: the program runs `preflight.py run %s --write` in its own unit" % (why, mod))
        elif _table_refusals(root, mod, ver):
            # RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_RUN_THREE: refusals that route to Stage 2 are this
            # stage's own work (the table is absent or wrong): one steward run per set of refusals repairs the table
            refs = _table_refusals(root, mod, ver)
            _steward(row, "preflight_table", "%s|preflight|preflight_table|%s" % (
                ver, _h(sorted("%s %s %s" % (r.get("check"), r.get("line"), r.get("evidence")) for r in refs))),
                "%s: %d refusal(s) route to Stage 2; a steward run repairs the test table" % (why, len(refs)),
                "\n".join("- %s | %s | %s | fix: %s" % (r.get("check"), r.get("line"), r.get("evidence"),
                                                       r.get("smallest_fix")) for r in refs))
        else:
            row.update(decision="blocked", why=why, need=why)
        return
    if stage == "pre_human" and dec == "not_offline":
        if _walk_prep(s, row, cfg, fx_walk_prep or (lambda m: walk_prep_tickets(m, root))) or _cards_wait(root, row, ver, fx_cards):
            return
        err = M.walk_stage_why(root, mod)
        if err:     # RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK: the pipeline builds it, never a stop
            _steward(row, "walk_config", "%s|pre_human|walk_config|%s" % (ver, _h(err)),
                     "%s's walk config does not read as walk_stage.py needs it (%s); a steward run writes it" % (mod, err),
                     WALK_CONFIG_TASK % {"mod": mod, "err": err})
            return
        if walk_look_route(root, row, ver, fx_walk_look, s=s, f=f):
            return
        _autocard(row, ver, stage, stage, "his_walk", "the walk was staged and a fresh judge's look reads READY on the "
                  "build of now")
        return
    stop = s.get("stopped") or {}
    if (dec == "blind" and stage == "offline_build"
            and f.get("table_error") == M.MISSING_RUNNABLE_FLAGS_ERROR):
        # RIMMANDRAKE_FIX_PREFLIGHT_PASSED_TEST_TABLE_TICK_CANNOT_READ: a table that reached Stage 3 without
        # every_decider_runnable_today is a fault of form — compute and write the missing flags in one landing.
        raw_tt = M.read_text(root, mod, "version/test_table.json")
        if raw_tt is not None:
            row.update(aut="autotableflags", decision="autotableflags", need=None,
                       steward_key="%s|offline_build|autotableflags|%s" % (ver, _h(raw_tt)),
                       why="the test table lacks runnable-today flags (%s): the pipeline computes and writes them"
                       % f.get("table_error"))
            return
    if (dec == "stopped" and stage == "offline_build" and str(stop.get("why")).startswith("run ")
            and not stop.get("ceiling") and not stop.get("launch_failed") and not stop.get("whole_job_failed")):
        # a builder ended and resolved none of its refused bars: the cause is unknown until someone reads the run, so
        # one steward reads it and files what it finds (RIMMANDRAKE_TRIAGE_STALLED_BUILDER_GRAFFITI_WAITED_ON_HELPERS).
        # Never a second builder at the same refusals: the stop lifts only when a refused bar is resolved.
        # Read the stopped run's unit from stop["why"] (not last_run): once the first steward ends while the stop still
        # stands (e.g. before a pipeline fix crosses the verified pointer), last_run is that steward, which hashed a new
        # key and launched a second steward naming the first steward as the stalled builder
        # (RIMMANDRAKE_HUNT_TICK_KEPT_RENAME_STOP_AFTER_FIX_WRECKEDMACHINES, 2026-12-05 7:32 PM PST).
        sm = re.match(r"^run (\S+) ended and ", str(stop.get("why") or ""))
        unit = sm.group(1) if sm else (s.get("last_run") or {}).get("unit")
        item = next((x.get("item") for x in (s.get("launches") or []) + (s.get("pilot_launches") or [])
                     if isinstance(x, dict) and x.get("unit") == unit), None)
        key, after = _after_road_backs(s, "%s|offline_build|builder_stalled|%s" % (ver, _h([unit, stop.get("ids")])))
        _steward(row, "builder_stalled", key, stop.get("why"),
                 "builder run %s (item %s; its result file is <dispatcher state>/detached/%s.out.json, its end line is "
                 "in the Conductor log) ended and %s refused bars stand: %s" % (
                     unit, item or "not launched by the tick: find it with `detached_helper.py status --all`", unit,
                     len(stop.get("ids") or []), ", ".join((stop.get("ids") or [])[:40])))
        if after:
            row["road_back_after"] = after
        return
    # a blind cycle's record with no exit block and nothing live: the night of 2026-11-14 each one got a reconcile run
    # by hand. One steward completes the record from its files or says what judging is missing. An unfinished in-game
    # visit stays a hand: the game it left needs a look, and a steward never takes the bridge.
    if dec == "exit_not_met" and stage == "in_game" and _blind_match(f):
        row.update(decision="launch_wait", need=None, why="the reading of %s's visit waits on a cause that ends by itself "
                   "(no fault, no try spent); the next tick reads it again: %s" % (mod, _blind_match(f)))
        return
    if dec == "exit_not_met" and stage == "in_game" and _stale_walk(f):
        row.update(aut="autodeploy", decision="autodeploy", need=None, why="%s; the pipeline deploys it" % _stale_walk(f),
                   steward_why=_stale_walk(f), steward_key="%s|%s|autodeploy|%s|%s" % (
                       ver, stage, row.get("visit"), _h([_stale_walk(f)])))
        return
    if dec == "exit_not_met" and _fix_chain_ended(f):
        # a reader's fix that its validator fixed again: the chain ends, no third reader is launched (owner,
        # 2026-11-25; maturation.review_state): the Conductor reads the last fix and writes its row
        row.update(decision="fix_chain_ended", need=None, why="%s; nothing more launches on it until the Conductor's row "
                   "lands" % _fix_chain_ended(f))
        return
    if dec == RC.MET_DECISION.get(stage):
        # a stage is a report card (RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT): the tick's own reading of the
        # exit is met, so the program completes the card and moves the record on; no steward run confirms it
        if RC.NEXT.get(stage) == "in_game" and _live_plan_owed(root, row, fx_plan):
            _plan_run(row, ver, stage, f, s)
            return
        _autocard(row, ver, stage, stage, RC.NEXT[stage], row.get("why"))
        return
    if dec in STEWARD_ON or (dec == "cycle_unfinished" and stage == "blind_challenge"):
        n = row.get("visit") if stage == "in_game" else row.get("cycle") if stage == "blind_challenge" else None
        if dec == "exit_not_met" and stage == "blind_challenge" and (PC.used(mod, "blind_cycles_total", f.get("total") or 0)
                                                                        >= PC.limit(mod, "blind_cycles_total", CS.setting("mod_pipeline.blind_cycles_per_version"))):
            row.update(decision="cycle_limit", why="the version's blind-round limit is spent after an unmet exit; "
                       "the Conductor decides (maturation.py advance %s --to "
                       "blind_challenge --conductor-decision \"...\" un-pauses it)" % mod)
            return
        key, after = _after_road_backs(s, "%s|%s|%s|%s|%s" % (ver, stage, dec, n, _h(row.get("refused_ids") or
                                                                                      row.get("open_set") or row.get("why"))))
        _steward(row, dec, key, row.get("why"), row.get("need") or row.get("why"))
        if after:
            row["road_back_after"] = after


def _preflight_owed(root, mod, ver, why):
    """-> True when Stage 2 holds no preflight record of this version (absent, unreadable or another version's) and
    VERSION.json reads this version, locked: then the preflight program is owed, not a hand."""
    if not str(why).startswith("preflight.json for "):
        return False
    v, _ = M.read_json(root, mod, "version/VERSION.json")
    return isinstance(v, dict) and str(v.get("version")) == str(ver) and bool(M.design_version_locked(root, v))


def _table_refusals(root, mod, ver):
    """-> the Stage 2 refusals of this version's preflight record when every refusal routes to Stage 2 or Stage 3 and
    at least one to Stage 2 (the table is this stage's work), else [] (no record of this version, or a Stage 1 refusal:
    the design is wrong, and the row stays blocked)."""
    pf, _ = M.read_json(root, mod, "version/preflight.json")
    if not isinstance(pf, dict) or str(pf.get("version")) != str(ver) or pf.get("verdict") != "refuse":
        return []
    refs = [r for r in pf.get("refusals") or [] if isinstance(r, dict)]
    routes = [str(r.get("route") or "").strip().lower() for r in refs]
    if not refs or any(x not in ("stage 2", "stage 3") for x in routes):
        return []
    return [r for r, x in zip(refs, routes) if x == "stage 2"]


# RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK (design/specs/2026-12-13-walk-brief-card-needs-the-look/
# boundary.md): the Walk brief card stages the walk and needs a fresh judge's look READY on the build of now; a mod
# at his_walk with no such look is owed it before any walk is offered. No OPEN line is read: OPEN also holds his picks.
WALK_CONFIG_TASK = (
    "%(mod)s stands at the Walk brief stage and its walk config does not read as walk_stage.py needs it: %(err)s. Write "
    "design/concepts/%(mod)s/version/walk_stage.json after design/concepts/GimmeSomeSlack/version/walk_stage.json: the "
    "walk save, the `rebuild` steps that build it on a fresh map when the save is absent (walk_stage.py runs them), and "
    "one station per thing he must see, each with its rect, `look` and `test_now` lines (read the locked bars and the "
    "walk brief of this arrival). Check it offline with `python3 -c \"import sys; sys.path.insert(0, "
    "'src/RimMandrake/Utils'); import walk_stage as W; W.load_config('%(mod)s')\"` and land it with ./publish. Do not "
    "stage the walk yourself and take no game: the tick's walk-look unit stages it on a free game and a fresh judge "
    "looks before the mod reaches his walk.")
WALK_FAULTS_TASK = (
    "Fresh judges looked at close captures of every station of %(mod)s's walk (walk_stage.py, then walk_look.py, in "
    "independent passes) and read NOT READY on the build of now: %(summary)s. The list below is every defect that any "
    "pass named, those named by the most passes first, grouped by kind. A defect named by one pass is as real as the "
    "others (10 of 10 such defects drawn on 2026-12-13 were in the pictures; a judge misses, it does not invent): fix "
    "each one. A KIND line names the stations where that kind of defect was named: look for the same kind at their "
    "sibling stations and fix it there too. Fix each defect in the mod (or in its walk config when the defect is the "
    "staging's), test first where an offline test can show it, and land with ./publish. The record: %(path)s; the "
    "capture folder with the tiles and walk_look.md: %(captures)s (on the machine that ran it, %(game)s's host; reach "
    "Archmagi with `ssh mandrake@archmagi-wsl`). Do not stage the walk or judge it yourself: the fix changes the build, "
    "and the tick's walk-look unit stages and looks again. A defect you find is the judge's error, not the mod's: say so "
    "with the tile and what it shows in a named item caused by this item, and change nothing for it.\n\nThe defects:\n%(lines)s")


def _faults_run_live(s, f, rec, lines):
    """-> ((unit, item), None) while the fix run of a NOT READY look (its walk_look_faults steward entry, keyed on the
    look's build and lines) is live or queued for room; (None, why) when the live runs cannot be read and such a run is
    booked; (None, None) when none runs. Read as _gate reads a run of its key: the unit among the mod's live units, or a
    whole job live or queued by its item or unit."""
    suffix = "|walk_look_faults|%s" % _h([rec.get("build")] + list(lines))
    for k, x in sorted((s or {}).get("steward", {}).items()):
        if not (k.endswith(suffix) and isinstance(x, dict)) or (x.get("failed") and not x.get("unit")):
            continue
        unit, item, f = x.get("unit"), x.get("item"), f or {}
        if not isinstance(f.get("live_units"), list):
            return None, "the live runs could not be read, and the fix run %s of the look is booked" % (unit or item)
        if unit and unit in f["live_units"]:
            return (unit, item), None
        for e in list(f.get("whole_live") or []) + list(f.get("whole_queued") or []):
            if isinstance(e, dict) and ((item and e.get("item") == item) or (unit and e.get("unit") == unit)):
                return (e.get("unit") or unit or item, item), None
    return None, None


def _faults_run_booked(s, rec, lines):
    """-> True when the fix run of a NOT READY look (its walk_look_faults steward entry, keyed on the look's build and
    lines) was ever booked: a unit, an item or a landing stands in its entry. A look whose fix run was never booked
    still has every fault it named."""
    suffix = "|walk_look_faults|%s" % _h([rec.get("build")] + list(lines))
    return any(k.endswith(suffix) and isinstance(x, dict) and (x.get("unit") or x.get("item") or x.get("landed"))
               for k, x in (s or {}).get("steward", {}).items())


# the ends of a whole job that ran no fix to its end (gemini_lane's receipt states, the lane's void and kill)
UNLANDED_ENDS = ("error", "void", "killed", "stalled", "hang guard", "failed")


def _faults_run_unlanded(s, f, rec, lines, same_build):
    """-> why, when the booked fix run of a NOT READY look ended and landed no fix; else None (none booked, or one that
    returned on a build the look did not see). Not landed: its launch failed; its whole job ended with a runner error,
    a void or a kill, or never started (whole_by_item); or (same_build) the build of now is still the look's build, so
    no commit changed the mod since the look. Call it only when no fix run of the look is live (_faults_run_live)."""
    suffix = "|walk_look_faults|%s" % _h([rec.get("build")] + list(lines))
    for k, x in sorted((s or {}).get("steward", {}).items()):
        if not (k.endswith(suffix) and isinstance(x, dict) and (x.get("unit") or x.get("item"))):
            continue
        run = x.get("unit") or x.get("item")
        if x.get("failed") and not x.get("unit"):
            return "its launch failed: %s" % x["failed"]
        wj = ((f or {}).get("whole_by_item") or {}).get(x.get("item")) if x.get("item") else None
        out = str((wj or {}).get("outcome") or "").strip().lower() if isinstance(wj, dict) else ""
        if isinstance(wj, dict) and wj.get("state") == "whole_returned" and (wj.get("never_started")
                                                                             or out in UNLANDED_ENDS):
            return "its run %s ended %s: %s" % (run, "before it started" if wj.get("never_started") else out,
                                                str(wj.get("why") or "no cause written")[:300])  # cut-ok: a reason line
        if same_build:
            return "its run %s ended and no commit changed the mod since the look's build" % run
    return None


def walk_look_route(root, row, ver, fx_walk_look=None, s=None, f=None):
    """At the Walk brief stage (its card's exit) and at his_walk: -> True when the walk look decides the row. A READY
    record on the build of now decides nothing (False). A NOT READY record on the build of now is one steward run on its
    faults (kind walk_look_faults); a NOT READY record of another build while that fix run is live (or queued, or the
    live runs cannot be read) is a wait on it: a commit that is not the fix changes the build too, and a look then can
    only find the same faults (RIMMANDRAKE_NO_SECOND_WALK_LOOK_OF_A_MOD_WHILE_THE: FlowWorks 2026-12-13 10:15 PM PST,
    a second look on Steve2 while the fix run of the first ran); a NOT READY record of another build whose fix run was
    never booked is that fix run, not a look. Any other state (no record, another build after its fix run, COULD NOT
    LOOK) is the act autowalklook, keyed on the build, which starts the walk-look unit on a free game. A build that
    cannot be read is a wait."""
    mod, stage = row["mod"], row.get("stage")
    try:
        wl = (fx_walk_look or (lambda m: M.walk_look_read(root, m)))(mod)
    except Exception as e:      # noqa: BLE001  could not look is never READY
        wl = {"ready": False, "build_now": None, "why": ["%s: %s" % (type(e).__name__, e)]}
    row["walk_look"] = wl.get("path")
    if wl.get("ready"):
        return False
    bn, rec = wl.get("build_now"), wl.get("record") or {}
    why = "; ".join(wl.get("why") or [])
    if bn is None:
        row.update(decision="launch_wait", aut=None, why="the walk look of %s waits on a reading the next tick makes "
                   "again: %s" % (mod, why))
        return True
    def fix_run(build, since):
        lines = wl.get("lines") or []
        import walk_look as WL
        summary = WL.look_summary(rec)      # the look's defects by named_by, never a count to set beside another look's
        _steward(row, "walk_look_faults", "%s|%s|walk_look_faults|%s" % (ver, stage, _h([build] + lines)),
                 "a fresh judge's look at %s's walk reads NOT READY on %s (%s): the mod's builder "
                 "fixes them, then the tick looks again" % (mod, since, summary),
                 WALK_FAULTS_TASK % {"mod": mod, "path": wl.get("path"), "captures": rec.get("captures"),
                                     "game": rec.get("game"), "summary": summary,
                                     "lines": "\n".join("- %s" % x for x in lines)})
        return True
    if wl.get("state") == "NOT READY" and rec.get("build") == bn:
        unlanded = s is not None and not s.get("walk_look_unit") and _faults_run_unlanded(
            s, f, rec, wl.get("lines") or [], True)
        if unlanded:        # the gate runs it again under launch_tries, then stops for the Conductor (_gate)
            row["fix_unlanded"] = unlanded
        return fix_run(bn, "the build of now")
    if wl.get("state") == "NOT READY" and rec.get("build"):
        who, unread = _faults_run_live(s, f, rec, wl.get("lines") or [])
        if who or unread:
            row.update(decision="live" if who else "launch_wait", aut=None, waits_on=who[0] if who else None,
                       why="the walk look of %s waits: %s; the look of build %s read NOT READY and a look before its fix "
                           "lands finds the same faults" % (
                           mod, "the fix run %s (%s) of that look is live" % who if who else unread,
                           str(rec["build"])[:12]))
            return True
        if s is not None and not _faults_run_booked(s, rec, wl.get("lines") or []):
            # The build changed while the look ran or before its fix run was booked (Ignition, 2026-12-14 6:11 AM PST:
            # two commits of other tickets landed during the look of 5:34 AM; it read NOT READY, 17 defects, at 6:10 AM
            # and the tick started a new look on Steve3 one minute later, with no fix run and FlowWorks 42 min in the
            # queue for a game). The faults are still there: the fix run goes first, keyed on the look's own build.
            return fix_run(rec["build"], "build %s, and no fix run of that look was ever booked (the commits since "
                           "are not its fix)" % str(rec["build"])[:12])
        unlanded = s is not None and not s.get("walk_look_unit") and _faults_run_unlanded(
            s, f, rec, wl.get("lines") or [], False)
        if unlanded:
            # A fix run that ended with an error is no landed fix (FlowWorks, 2026-12-14: the fix run of the look of
            # 6:51 AM ended at 7:48 AM on "[Errno 7] Argument list too long: agy", an art commit of another ticket had
            # changed the build, and the tick started a look of it on Steve3 at 7:56 AM that could find only the same
            # 123 defects). The fix run goes again, keyed on the look's own build; the gate bounds it (_gate).
            row["fix_unlanded"] = unlanded
            return fix_run(rec["build"], "build %s, and its fix run landed no fix (%s)" % (
                str(rec["build"])[:12], unlanded))
    row.update(aut="autowalklook", decision="autowalklook", need=None, walk_look_build=bn,
               steward_key="%s|%s|autowalklook|%s" % (ver, stage, bn),
               why="%s; the pipeline stages the walk on a free game and a fresh judge looks at every station "
                   "(walk_stage.py --keep-guard, its record landed)" % why)
    return True


def _walk_look_ended(mod, wu, fx):
    """-> True when the walk-look unit of record `wu` has ended; its end and result are then written on the record, as
    the act's own wait writes them. A unit that runs, or whose state cannot be read, has not ended."""
    if wu.get("ended"):
        return True
    active, got = _walk_look_state(mod, wu["unit"], wu.get("game"), fx)
    if active is not False:
        return False
    wu.update(ended=True, result=got if isinstance(got, dict) and got.get("unit") == wu["unit"] else {
        "state": "fail", "text": "the walk-look unit %s ended and left no result" % wu["unit"]})
    return True


def walk_look_drivers(st, fx=None, but=None):
    """-> {unit: game} of the running walk-look units of every mod but `but`, lock taken or not. Each unit is read now:
    the act's own wait reads a unit's end only while its mod's row is the walk look act, so the record of a mod that
    waits on the fix run of its look named a dead unit as the driver of its game (2026-12-13 11:55 PM PST: ArchBig and
    Steve2 read driven by ended looks; ExplosiveKnockback's look waited 26 min beside a free Steve2)."""
    out = {}
    for m, s in ((st or {}).get("mods") or {}).items():
        wu = s.get("walk_look_unit") if isinstance(s, dict) else None
        if m != but and isinstance(wu, dict) and wu.get("unit") and not _walk_look_ended(m, wu, fx or {}):
            out[wu["unit"]] = wu.get("game") or "a"
    return out


def _walk_look_held(st, rows, mod, fx=None, facts=None):
    """-> {game: who} that a walk look may not pick: every game a running unit sits on (maturation_dispatch.game_drivers:
    live in-game drivers, lock taken or not, from the tick's placed facts; running deploy units; other mods' running
    walk-look units), and the games of runs this tick launches (their drivers may not hold the lock yet). 2026-12-14
    2:05 AM PST: a driver launched by the tick before, still making its clone, lost Steve3 to Ignition's walk look."""
    import maturation_dispatch as MD
    held = MD.held_games(*MD.game_drivers(st, facts, fx, but=mod))
    for r in rows or []:
        if r.get("mod") != mod and r.get("game") and r.get("decision") in LAUNCH:
            held.setdefault(r["game"], "(this tick: %s)" % r["mod"])
    return held


def walk_look_games(cfg):
    """-> (cfg with the walk look's games, {game: why not} or None): a visit's placement (maturation_dispatch.hand_place):
    this machine's game_instances first, then host_games (SteveDesktop's), a host game whose machine the host work switch
    or the machine close refuses given as `only`."""
    import maturation_dispatch as MD
    games = list(cfg.get("game_instances") or ["a"])
    games += [g for g in MD.host_games(cfg) if g not in games]
    only = {g: w for g, w in ((g, MD.host_switch_refusal(g)) for g in games) if w}
    return dict(cfg, game_instances=games), only or None


def _stage_rank(stage):
    return M.WORDS.index(stage) if stage in M.WORDS else None


def walk_looks_first(cfg, st, rows, launches, fx=None):
    """A walk look takes a freed game before a mod at an earlier stage: before the tick's launches, each walk look owed
    (his_walk first) picks its game (walk_look_pick, which walk_look_launch then starts on). A game this tick gave a row
    of a mod at an earlier stage is free to the look; that row then reads launch_wait, the look named, and leaves the
    launches, so the next tick places it again (2026-12-13 7:52 PM PST: the tick gave ArchBig to a LeaningScrub share at
    Stage 6 while three walk looks at his_walk waited). A game a running unit holds is never taken, and two walk looks
    never pick one game. -> launches."""
    import maturation_dispatch as MD
    import game_names as GN
    fx = fx or {}
    looks = sorted((r for r in rows if r.get("aut") == "autowalklook" and r["mod"] in launches),
                   key=lambda r: r.get("stage") != "his_walk")
    if not looks:
        return launches
    gcfg, only = walk_look_games(cfg)
    picked = {}
    for row in looks:
        mod, rank = row["mod"], _stage_rank(row.get("stage"))
        bump = {r["game"]: r for r in rows if rank is not None and r.get("mod") != mod and r.get("game")
                and r.get("decision") in LAUNCH and r["mod"] in launches and r.get("aut") != "autowalklook"
                and _stage_rank(r.get("stage")) is not None and _stage_rank(r.get("stage")) < rank}
        ids = {id(r) for r in bump.values()}
        held = _walk_look_held(st, [r for r in rows if id(r) not in ids], mod, fx, cfg.get("_facts"))
        for g, m in picked.items():
            held.setdefault(g, "(this tick: %s's walk look)" % m)
        game, whys = (fx.get("pick_game") or MD.pick_game)(gcfg, fx.get("bridge"), "%s's walk look before his walk" % mod,
                                                           held=held, only=only)
        row["walk_look_pick"] = (game, whys)
        if not game:
            continue
        picked[game] = mod
        r2 = bump.get(game)
        if r2 is not None:
            launches = [m for m in launches if m != r2["mod"]]
            r2.update(decision="launch_wait", aut=None, waits_on="%s's walk look on %s" % (mod, GN.show(game)),
                      why="%s goes first to %s's walk look (a walk look takes a freed game before a mod at an earlier "
                          "stage); the next tick places this again; it was: %s" % (GN.show(game), mod, r2.get("why")))
    return launches


def walk_look_launch(cfg, st, rows, row, now, fx=None):
    """The act autowalklook: a free game (its walk_looks_first pick, else maturation_dispatch.pick_game over
    walk_look_games), then the walk-look unit on it, on the game's own machine. No free game, or a start that failed for
    a cause that ends by itself, is a wait that books nothing: the next tick tries again."""
    import maturation_dispatch as MD
    import game_names as GN
    fx = fx or {}
    mod, s, key = row["mod"], st["mods"][row["mod"]], row["steward_key"]
    pick = row.pop("walk_look_pick", None)
    if pick is None:
        gcfg, only = walk_look_games(cfg)
        pick = (fx.get("pick_game") or MD.pick_game)(gcfg, fx.get("bridge"), "%s's walk look before his walk" % mod,
                                                     held=_walk_look_held(st, rows, mod, fx, cfg.get("_facts")), only=only)
    game, whys = pick
    if not game:
        row.update(decision="launch_wait", aut=None, why="the walk look of %s waits for a free game: %s" % (
            mod, "; ".join(whys) or "no game is configured"))
        return
    # a real start keeps the game for its unit until walk_stage.py takes it (MD.keep_chosen_game)
    rc, text, unit = (fx["walk_look_unit"](mod, game, cfg.get("seat", "BENCH")) if "walk_look_unit" in fx
                      else MD.walk_look_unit(mod, game, cfg.get("seat", "BENCH"), keep=MD.keep_game))
    unit = unit if rc == 0 else None
    if not unit and wait_refusal(text):
        row.update(decision="launch_wait", aut=None, why="the walk look of %s waits on a cause that ends by itself: %s"
                   % (mod, text))
        return
    s.setdefault("steward", {})[key] = {"item": None, "unit": unit, "at": now, "failed": None if unit else text,
                                        "landed": None, "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1,
                                        **({"code": cfg["_code"]} if cfg.get("_code") else {})}
    if unit:
        s["walk_look_unit"] = {"unit": unit, "game": game, "key": key, "at": now}
    row.update(decision="live" if unit else "launch_failed", aut=None, waits_on=unit, game=game,
               why="the pipeline stages %s's walk on %s and a fresh judge looks: %s" % (mod, GN.show(game), text))


def _walk_look_state(mod, unit, game, fx):
    """-> (running: True, False or None; the unit's result when it ended): the selftests' stand-ins (fx unit_active,
    walk_look_result), else maturation_dispatch.walk_look_state on the machine of the unit's game."""
    import maturation_dispatch as MD
    if "unit_active" in fx or "walk_look_result" in fx:
        active = (fx.get("unit_active") or MD.unit_active)(unit)
        return active, ((fx.get("walk_look_result") or MD.walk_look_result)(mod) if active is False else None)
    return (fx.get("walk_look_state") or MD.walk_look_state)(mod, unit, game)


def _walk_look_unit_holds(row, s, root, fx):
    """The walk look act's own wait. -> True (the row says live, settling or launch_wait) while its unit runs, when the
    unit landed a record this tree does not hold yet, or when its game was taken before its lock (a wait: the entry is
    dropped, so the next tick tries again). An ended unit's failure or COULD NOT LOOK is written on its entry, which the
    act's one-try rule then reads; False when the act is to be tried or read as tried."""
    wu = s.get("walk_look_unit")
    if not isinstance(wu, dict) or not wu.get("unit"):
        return False
    unit = wu["unit"]
    if not _walk_look_ended(row["mod"], wu, fx):
        import game_names as GN
        row.update(decision="live", aut=None, waits_on="%s (the walk look on %s)" % (unit, GN.show(wu.get("game"))),
                   why="the walk-look unit %s stages %s's walk and a fresh judge looks" % (unit, row["mod"]))
        return True
    res = wu.get("result") or {}
    x = (s.get("steward") or {}).get(wu.get("key"))
    if res.get("state") == "wait" or (res.get("state") != "ok" and wait_refusal(res.get("text"))):
        (s.get("steward") or {}).pop(wu.get("key"), None)
        s.pop("walk_look_unit", None)
        why_fmt = ("the walk look of %s waits for a free game: %s" if res.get("state") == "wait"
                   else "the walk look of %s waits on a cause that ends by itself: %s")
        row.update(decision="launch_wait", aut=None, why=why_fmt % (row["mod"], res.get("text")))
        return True
    if res.get("state") == "ok" and res.get("sha") and not (fx.get("tree_holds") or _tree_holds)(root, res["sha"]):
        row.update(decision="settling", aut=None, why="the walk-look unit landed %s; this tree has not synced it yet"
                   % res["sha"])
        return True
    s.pop("walk_look_unit", None)
    if isinstance(x, dict):
        x["landed"] = res.get("text")
        if res.get("state") != "ok" or res.get("look") == "COULD NOT LOOK":
            x["failed"] = res.get("text") or "ended"
    return False


def _preflight_unit_holds(row, x, root, fx):
    """The preflight act's own wait. -> True (the row says live or settling) while its unit runs, or when the unit
    landed a commit that this tree does not hold yet; False when the act is to be tried or read as tried."""
    import maturation_dispatch as MD
    unit = (x or {}).get("unit")
    if not unit or (x or {}).get("failed"):
        return False
    if (fx.get("unit_active") or MD.unit_active)(unit) is not False:
        row.update(decision="live", aut=None, waits_on="%s (zero-token preflight)" % unit,
                   why="the preflight unit %s runs preflight.py for %s" % (unit, row["mod"]))
        return True
    got_res = (fx.get("preflight_result") or MD.preflight_result)(row["mod"])
    res = got_res if isinstance(got_res, dict) else {}
    mine = res.get("unit") == unit
    x["landed"] = res.get("text") if mine else "the unit ended and left no result"
    if not (mine and res.get("state") == "ok"):
        x["failed"] = x["landed"]       # a transient fault (a lock at landing) is tried again within launch_tries
    sha = res.get("sha") if mine and res.get("state") == "ok" else None
    if sha and not (fx.get("tree_holds") or _tree_holds)(root, sha):
        row.update(decision="settling", aut=None, why="the preflight unit landed %s; this tree has not synced it yet"
                   % sha)
        return True
    return False


def _tree_holds(root, sha):
    try:
        return subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", sha, "HEAD"], capture_output=True,
                              timeout=60).returncode == 0       # budget: class=call
    except (OSError, subprocess.SubprocessError):
        return True     # could not look: read the record as it is


def _autoexit(row, ver, to, why, arrival=None):
    stage = row["stage"]
    row.update(aut="autoexit", decision="autoexit", exit_to=to, why=why, need=None,
               steward_key="%s|%s|autoexit|%s|%s" % (ver, stage, arrival, _h(why)))


def program_exit_and_land(root, mod, stage, to, why, land=None):
    """Record a read of the locked design or preflight and land the next stage."""
    confirmed = {"program_exit": True}
    rec = M.load(root, mod)
    if rec is None:
        raise MovedMeanwhile("the program exit could not read %s's stage record" % mod)
    version, _ = M.read_json(root, mod, "version/VERSION.json")
    old = rec.get("version")
    version_change = to == "preflight" and isinstance(version, dict) and old != version.get("version")
    evidence = M.numbered_evidence(root, mod) if version_change else []
    aside = "%s/%s" % (M.PREVIOUS_DIR, re.sub(r"[^0-9A-Za-z.-]", "_", str(old)))
    watched = evidence + ["%s/%s" % (aside, p.removeprefix("version/")) for p in evidence]

    def exit_move(at):
        if to == "preflight":
            if not isinstance(version, dict):
                return {"ok": False, "why": "VERSION.json could not be read"}
            if not M.design_version_locked(root, version):
                return {"ok": False, "why": "VERSION.json does not record an authorized lock"}
            if not M.locked_bars(root, mod, version)[0]:
                locked = M.lock_bars(root, mod, "RUNNER", why)
                if not locked["ok"]:
                    return locked
            if version_change:
                return M.next_version(root, mod, "RUNNER", why, confirmed=confirmed)
        return M.advance(root, mod, to, "RUNNER", why, expect_stage=at, confirmed_extra=confirmed)

    def move():
        if M.held(M.read_text(root, mod, "journal.md"), stage):
            return {"ok": False, "why": "the Conductor's hold stands on %s" % stage}
        if not (to == "preflight" and stage == "intake"):
            return exit_move(stage)
        # the Designer was pressed on a record that still stood at intake, and its Design Version is locked: the
        # admission move was never recorded, and intake -> preflight is two stages (`order` refuses it). Record the
        # move the Designer's run already made true, then take the exit, in one landing
        # (RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_THE_GATE: UtilityCreatures was refused `order` on every
        # tick, 2026-12-06)
        if not (isinstance(version, dict) and M.design_version_locked(root, version)):
            return {"ok": False, "why": "the record stands at intake and VERSION.json does not record an authorized lock"}
        admit = M.advance(root, mod, "designer", "RUNNER", "the Designer ran on this mod and its Design Version is "
                          "locked; the admission move was not recorded: %s" % why, expect_stage=stage,
                          confirmed_extra=confirmed)
        if not admit.get("ok"):
            return admit
        res = exit_move("designer")
        if not res.get("ok"):
            # raised, not returned: the record has left intake, and a returned refusal would read as MovedMeanwhile and
            # keep the unlanded admission; a raise puts every file back
            raise RuntimeError("the program exit of %s was refused after its admission move: %s" % (mod, json.dumps(
                {k: res.get(k) for k in ("malformed", "moved_meanwhile", "submit_error", "why") if res.get(k)} or
                [r.get("clause") for r in ((res.get("verdict") or {}).get("refusals") or [])])))
        return res

    return _move_and_land(root, mod, "the program exit", move,
                          "maturation: program reads %s's %s exit" % (mod, M.label(stage)), land,
                          stage=stage, extra=watched)


def _live_plan_owed(root, row, fx_plan=None):
    """The move into in-game acceptance waits for a landed live plan (owner, 2026-12-03: "dense overlapping minimal live
    test scenarios as a prerequisite before any live testing"; design/specs/2026-12-03-live-plan-before-live-card/
    boundary.md). -> True (the row says live_plan_owed and names the path to pass) when the plan does not read OK."""
    import live_plan as LP
    mod = row["mod"]
    try:
        plan = (fx_plan or (lambda m: LP.read(root, m)))(mod)
    except Exception as e:      # noqa: BLE001  could not look is never landed
        plan = {"state": LP.CNL, "why": ["%s: %s" % (type(e).__name__, e)], "path": LP.path_to_pass(mod)}
    if (plan or {}).get("state") == LP.OK:
        return False
    why = "; ".join((plan or {}).get("why") or ["not read"])
    row.update(decision="live_plan_owed", need="%s: the live card waits for its live plan (%s); %s" % (
        mod, why, (plan or {}).get("path") or LP.path_to_pass(mod)),
               why="the Blind challenge exit reads met, but the live plan is %s: %s" % (
                   "unreadable (COULD NOT LOOK)" if (plan or {}).get("state") == LP.CNL else "not landed and sound", why))
    return True


def _plan_run(row, ver, stage, f, s):
    """A live_plan_owed row (OPS_MATURATION_MOD_PAUSED_FYEB_TQUY, FlowWorks 2026-12-10 03:30Z: the mod read PAUSED while
    its own builder run, which writes the plan by roles/builder.md, was live and landed it two minutes later; with no
    run live, nothing ever wrote it). A live builder run of the mod -> the row waits on it; nothing live -> one steward
    run drafts, checks and lands the plan; another run live, or a plan that cannot be read -> the row stays
    live_plan_owed (the next tick reads it again)."""
    if "unreadable" in str(row.get("why")):
        return
    live = [u for u in (f or {}).get("live_units") or [] if u]
    if live and set(live) <= RC.builder_units(s or {}):
        names = ", ".join(live)
        row.update(decision="live", waits_on=names, need=None,
                   why="%s; the builder run %s holds the version and writes the plan" % (row.get("why"), names))
    elif not live:
        need = row.get("need")
        _steward(row, "live_plan", "%s|%s|live_plan|%s" % (ver, stage, _h([need])), row.get("why"),
                 "%s. Done when `python3 src/RimMandrake/rimflow/live_plan.py check %s` exits 0 on origin/main." % (
                     need, row["mod"]))


def _autocard(row, ver, stage, card, to, why, opened=None):
    """The row becomes the act `autocard`: the program completes `card` (and moves the record from `stage` to `to`, or
    nothing when `to` is None: a card read again after its stage). One try per state, as every act. opened: the reading
    that says why the card is open now (card_state's why, which names the completion a later change opened): a card
    opened again after a landed completion is a new state, so its completion is a new act, not the same act tried
    again (Ignition 0.1.0, 2026-12-04: the tick paused it as "tried and the record still reads it open")."""
    parts = [why, row.get("refused_ids")] + ([opened] if opened else [])
    row.update(aut="autocard", decision="autocard", card=card, card_to=to, card_why=str(why or "-"), need=None,
               steward_key="%s|%s|autocard|%s|%s" % (ver, stage, card, _h(parts)),
               why="%s: its exit reading is met (%s); the program completes the card%s" % (
                   RC.CARD_NAME.get(card, card), str(why or "-"), " and moves the record to %s" % M.label(to) if to
                   else ""))


# the stages whose earlier cards a later change can open again (the walk-brief stage has _cards_wait)
EARLIER_CARD_STAGES = ("blind_challenge", "in_game")


def _earlier_states(root, mod, stage):
    """-> read_states plus "_met" for each OPEN card before `stage`'s own card whose exit reads met on the mod now. Only
    the earlier cards are read again (the Offline build card's reading runs the offline certificate)."""
    states = RC.read_states(root, mod)
    met = {}
    for c in RC.CARDS[:RC.CARDS.index(stage)]:
        if states[c][0] == RC.OPEN and RC.reread_met(root, mod, c).get("met") is True:
            met[c] = True
    states["_met"] = met
    return states


def _redo_earlier_card(root, row, ver, f, s, fx_cards=None):
    """In Stages 4 and 5 or the in-game stage, an earlier card that a later change opened and whose exit reads met on
    the mod now is completed again by the program, with no move (Ignition 0.1.0, 2026-12-03: the Offline build card
    stayed open in Stages 4 and 5 with a green certificate, and the live gate stayed refused). Not while a run other
    than the builder writes the stage record. -> True when the row became that completion."""
    mod, stage = row["mod"], row["stage"]
    live = [u for u in (f or {}).get("live_units") or [] if u]
    if live and not set(live) <= RC.builder_units(s or {}):
        return False
    try:
        states = (fx_cards or (lambda m: _earlier_states(root, m, stage)))(mod)
    except Exception as e:      # noqa: BLE001  could not look: every card reads COULD NOT LOOK, nothing completes
        states = {c: (RC.CNL, "%s: %s" % (type(e).__name__, e)) for c in RC.CARDS}
    earlier = RC.CARDS[:RC.CARDS.index(stage)]
    redo = [c for c in earlier if (states.get(c) or (None,))[0] == RC.OPEN and (states.get("_met") or {}).get(c)]
    if not redo:
        return False
    _autocard(row, ver, stage, redo[0], None, "its exit reads met on the mod now", (states.get(redo[0]) or (None, None))[1])
    return True


def _cards_wait(root, row, ver, fx_cards=None):
    """Wait for an unreadable or open card, or complete it again when its exit reads met."""
    mod = row["mod"]
    try:
        states = (fx_cards or (lambda m: RC.states_with_rereads(root, m)))(mod)
    except Exception as e:      # noqa: BLE001  could not look: the walk brief waits, said
        states = {c: (RC.CNL, "%s: %s" % (type(e).__name__, e)) for c in RC.CARDS}
    ok, why = RC.walk_brief_may_start(states)
    if ok:
        return False
    redo = [c for c in RC.CARDS if (states.get(c) or (None,))[0] == RC.OPEN and (states.get("_met") or {}).get(c)]
    if redo:
        _autocard(row, ver, "pre_human", redo[0], None, "its exit reads met on the mod now",
                  (states.get(redo[0]) or (None, None))[1])
        return True
    row.update(decision="cards_open", why=why, need="%s: %s; the builder run repairs it (no stage record moves back)"
               % (mod, why))
    return True


def card_and_land(root, mod, card, to, why, now=None, land=None, advance=None, stage=None, head=None, write=None):
    """The program completes a card: the stage record gets the completion (by program, the commit the reading was made
    on) and, when `to` is named, the move to it (by RUNNER, with the program's reading in place of a steward's word),
    landed as one landing (_move_and_land). A commit that cannot be read completes nothing (COULD NOT LOOK). The commit
    is one that origin/main holds (RC.published_head): the tick's local ledger commit is in no other clone."""
    commit = (head or RC.published_head)(root)
    if not isinstance(commit, str) or not commit:
        raise RuntimeError("the commit of %s could not be read: COULD NOT LOOK, no card completed (%s)" % (root, commit))
    now = now or time.time()
    reading = {"met": True, "why": why}
    brief = None
    if card == "pre_human" and to == "his_walk":
        rec = M.load(root, mod)
        if rec is None:
            raise MovedMeanwhile("the walk brief could not read %s's stage record" % mod)
        brief = M.walk_brief_rel(rec)
    created = False

    def move():
        nonlocal created
        if brief and M.read_text(root, mod, brief) is None:
            M.write_text(root, mod, brief, M.render_walk_brief(root, mod))
            created = True
        try:
            if to:
                res = (advance or M.advance)(root, mod, to, "RUNNER", "%s complete: %s" % (RC.CARD_NAME.get(card, card), why),
                                             steward="the program's reading of the exit on %s: %s" % (commit[:12], why),
                                             confirmed_extra={"card": card, "card_by": RC.PROGRAM, "card_commit": commit})
                if not res.get("ok"):
                    if created:
                        os.remove(os.path.join(M.mod_dir(root, mod), brief))
                    return res
            state, c = (write or RC.write_card)(root, mod, card, reading, commit, now)
            return {"ok": bool(c), "why": "the completion was not written: %s" % state}
        except Exception:
            if created:
                os.remove(os.path.join(M.mod_dir(root, mod), brief))
            raise
    subject = "maturation: the program completes %s's %s card on %s%s" % (
        mod, RC.CARD_NAME.get(card, card), commit[:12], " and moves it to %s" % M.label(to) if to else "")
    return _move_and_land(root, mod, "the completion of the %s card" % RC.CARD_NAME.get(card, card), move, subject,
                          land, stage=stage, extra=[brief] if brief else ())


def _designer_lane(row, mod, ver, dst, locked, dunit=designer_unit, dchain=None, evidence=None, exam=None,
                   root=None, dhold=None):
    if dst is None:
        row.update(decision="designer_unreadable", why="design/concepts/%s/stage.json cannot be read" % mod)
        return
    stt, stg = dst.get("status"), dst.get("stage")
    if dst.get("running") or dst.get("open_run"):
        run = dst.get("running") or dst.get("open_run")
        row.update(decision="designer_wait", waits_on=str(run.get("run") if isinstance(run, dict) else run),
                   why="the Designer's run %s is open (stage %s)" % (run.get("run") if isinstance(run, dict) else run, stg))
    elif stt == "waiting_owner":
        last = (dst.get("history") or [{}])[-1]
        row.update(decision="owner", why="a Designer turn waits on him (stage %s)" % stg,
                   card="%s, Designer stage %s, waits on you: %s Pending: %s Its asks: %s. Evidence: "
                        "design/concepts/%s/record.json (asks), park_summary.md and stage.json." % (
                            mod, stg, str(last.get("why") or ""), str(dst.get("pending_decision") or "none"),
                            "; ".join(str(x) for x in (dst.get("_asks") or [])[:6]) or "none written", mod))
    elif stt == "blocked" and "OWNER HOLD" in str(dst.get("blocked_on") or "") and root and upstream_wait(root, mod):
        # the hold's own condition is met; what it waits for is another mod's version (the hold stays, nothing launches)
        up, uv, at = upstream_wait(root, mod)
        row.update(decision="upstream_wait", waits_on="%s %s to pass" % (up, uv),
                   why="its Design Version waits for %s %s to pass (%s; design/concepts/%s/version/VERSION.json); the "
                       "hold on the Designer (stage %s) stays until then" % (up, uv, at, mod, stg))
    elif stt == "blocked" and "OWNER HOLD" in str(dst.get("blocked_on") or ""):
        row.update(decision="owner", why="an owner hold stands on the Designer (stage %s)" % stg,
                   card="%s, Designer stage %s, is held for you: %s Evidence: design/concepts/%s/stage.json." % (
                       mod, stg, str(dst.get("blocked_on")), mod))
    elif stt == "blocked":
        row.update(decision="designer_blocked", why="%s (designer_stage.py unblock or the named release un-pauses "
                   "it)" % str(dst.get("blocked_on") or "no reason written"))
    elif (stt == "locked" or stg == 5) and locked(mod):
        # RIMMANDRAKE_GATE_DESIGNER_LOCKED_ON_VERSION_FILE_NOT_TREE: the Design Version lock is VERSION.json (his word),
        # never stage.json's `locked` (the concept tree passed its gate)
        _autoexit(row, ver, "preflight", "the program reads the locked Design Version")
    elif stt == "locked":
        # his Evidence-for-Ask ruling (2026-11-15): a new mod's first Design Version is 0.1.0; the pipeline locks it
        # unless recorded evidence says otherwise, and only then asks him, quoting that evidence
        ev = (evidence or (lambda m: []))(mod)
        if not ev:
            row.update(aut="autolock", decision="autolock", steward_key="%s|designer|autolock" % ver, need=None,
                       why="the concept tree is locked and no Design Version is: the pipeline locks 0.1.0 (his "
                           "Evidence-for-Ask ruling, %s); no recorded evidence says 0.1.0 is wrong" % M.EVIDENCE_FOR_ASK)
        else:
            q = "; ".join(ev)
            row.update(decision="owner", why="the concept tree is locked, and recorded evidence says 0.1.0 may not be "
                       "its Design Version: %s" % q,
                       card="Which Design Version is %s? The Designer finished Lock (stage.json reads locked, stage %s). "
                            "A new mod is locked at 0.1.0 by the pipeline, but recorded evidence says 0.1.0 may be "
                            "wrong here: %s. On his answer: write version/VERSION.json (state locked, locked_by owner, "
                            "owner_words), then `maturation.py next-version %s`. Evidence: design/concepts/%s/version/ "
                            "and record.json." % (mod, stg, q, mod, mod))
    else:
        unit = dunit(mod)
        cc = None if unit or dchain is None else dchain(mod)
        if cc and cc[0] >= cc[1]:
            row.update(decision="designer_chain_cap", why="the Designer stands at stage %s (%s) and the Dispatcher "
                       "chained %d runs on it today, the most is %d (chain_max_per_day): no run-now is asked until "
                       "tomorrow; look at its stage history, then `role_launch.py run-now --role Designer --concept "
                       "design/concepts/%s --by Conductor --why \"...\" --apply` un-pauses it" % (stg, stt, cc[0], cc[1], mod))
            return
        errs, th = exam(mod) if exam and stg == 5 and not unit else ([], None)
        if errs:
            # RIMMANDRAKE_RETAKE_FAILING_EXAM_NOT_SILENT: coverage_judge skips a stage-5 concept whose exam fails its
            # gate, so nothing ever moved it; the retake is owed work, once per tree
            _steward(row, "exam_retake", "%s|exam_retake|%s" % (ver, str(th)[:12]),
                     "exam fails its gate: %s" % "; ".join(errs), "; ".join(errs))
            return
        if not unit and RL.never_opened(dst):
            # the sweep and the stall reader skip a never-opened concept: only a hand run-now starts it
            row.update(decision="designer_first_run", waits_on="its first Designer run-now (a hand act: `role_launch.py "
                       "run-now --role Designer --concept design/concepts/%s --by Conductor --why \"...\" --apply`)" % mod,
                       why="a new concept at stage 0: no run has opened it, and the Dispatcher's sweep never starts one; "
                           "its first run is a hand run-now once its readiness list reads READY")
            return
        held = None if unit or dhold is None else dhold(mod)
        row.update(decision="designer_wait", waits_on=unit or held,
                   why="the Designer stands at stage %s (%s): %s" % (stg, stt, "its run %s is live" % unit if unit else
                       "it waits for %s" % held if held else
                       "the Dispatcher's Designer launcher runs it (no Designer run live now)"))


def tries_most(cfg, mod):
    """-> launch_tries for `mod` through the control store (`pipe limit <Mod> launch_tries N`)."""
    return PC.limit(mod, "launch_tries", int((cfg or {}).get("launch_tries", 3)))


def tries_left(cfg, mod, tries):
    """True while a booked launch that has spent `tries` (a started run: its kills) may try again: its count through
    the control store (`pipe add <Mod> launch_tries -1` gives every failed launch of the mod one more) under
    tries_most. Every launch-retry reader of the tick and of autonomy asks this; none compares launch_tries itself."""
    return PC.used(mod, "launch_tries", int(tries or 1)) < PC.limit(mod, "launch_tries",
                                                                     int((cfg or {}).get("launch_tries", 3)))


def _retriable(x, cfg, mod=None):
    """A booked launch that failed (no unit) and may be tried again: a transient fault, or a defect whose code changed
    since (maturation_dispatch.code_changed), under launch_tries. One rule for _gate and the fixer selectors
    (RIMMANDRAKE_SHARE_GATE_RETRY_RULE_WITH_FIXER_SELECTORS: a spent failure first in line starved a retriable one)."""
    cfg = cfg or {}
    if not (isinstance(x, dict) and x.get("failed") and not x.get("unit")):
        return False
    if x.get("wait"):       # a wait refusal spent nothing: always tried again
        return True
    fresh_code = bool(x.get("code") and cfg.get("_code") and x["code"] != cfg["_code"])
    return (transient(x["failed"]) or fresh_code) and tries_left(cfg, mod, x.get("tries"))


def is_run(entry):
    """False for a book entry that is a program's own act (a game_only key: no unit launched, its `landed` line set). It is
    no run, so it spends none of the version's count (FlowWorks 2026-11-23: 12 of 12 with 10 runs launched)."""
    return not (isinstance(entry, dict) and not entry.get("unit") and entry.get("landed"))


def fixer_needs_game(root, row, fx=None):
    """-> True when a fixer row holds a live game (a Test Pilot sitting, or any item whose ledger `needs` is in
    M.LIVE_NEEDS). Such runs stay on Claude and never route to a Gemini/Codex whole job."""
    if row.get("pilot"):
        return True
    grp = [i for i in row.get("fix_items") or [] if i] or ([row["fix_item"]] if row.get("fix_item") else [])
    if not grp:
        return False
    if fx and "item_needs" in fx:
        got_needs = fx["item_needs"](grp)
        needs = got_needs if isinstance(got_needs, dict) else {}
    elif root:
        needs = M.ledger_needs(root, grp)
    else:
        needs = {}
    return any(needs.get(i) in M.LIVE_NEEDS for i in grp)


def _gate(cfg, s, row, live_total, ver, live=None, f=None, root=None, fx=None):
    """-> (go, (decision, why)) for a steward or fixer launch: once per key, the version's count, the cap, the slots.
    A run of this key whose unit is still among the mod's live units (`live`) is waited on, never read spent
    (RIMMANDRAKE_SEE_LIVE_STEWARD_BEFORE_CALLING_IT_SPENT: a preflight steward read PAUSED 24 min into its run)."""
    import maturation_dispatch as MD
    if row.get("aut") == "fixer":
        key, done = row.get("fix_key") or row["fix_item"], s.setdefault("fixers", {})
    else:
        key, done = row["steward_key"], s.setdefault("steward", {})
    needs_game = row.get("aut") == "fixer" and fixer_needs_game(root, row, fx)
    if row.get("aut") == "steward":
        sprov = MD.kind_provider(cfg, "maturation.steward", row["mod"])
    elif needs_game:
        sprov = MD.kind_provider(cfg, "maturation.fixer_live", row["mod"])
    else:
        sprov = MD.kind_provider(cfg, "maturation.fixer_offline", row["mod"])
    use_whole = sprov != MD.DEFAULT_BUILD_PROVIDER
    use_whole_live = use_whole and needs_game
    prior_whole = isinstance(done.get(key), dict) and bool(done[key].get("whole_job"))
    if isinstance(f, dict) and f.get("whole_job_unread") and (use_whole or prior_whole):
        return False, ("blind", "the whole-job records could not be read (%s); nothing launches on a blind reading"
                       % f["whole_job_unread"])
    if key in done:
        x = done[key]
        if isinstance(x, dict) and x.get("unit") and isinstance(live, list) and x["unit"] in live:
            return False, ("live", "%s is live on it (the automatic %s run on this state)" % (x["unit"], row["aut"]))
        never_started_wj = False
        if isinstance(x, dict) and x.get("whole_job") and isinstance(f, dict):
            x_item = x.get("item")
            wl = next((e for e in f.get("whole_live") or []
                       if isinstance(e, dict) and ((x_item and e.get("item") == x_item)
                                                   or (x.get("unit") and e.get("unit") == x.get("unit")))), None)
            if wl:
                if wl.get("unit"):
                    x["unit"] = wl["unit"]
                return False, ("live", "%s (%s whole job) is live on it (the automatic %s run on this state)" % (
                    x.get("unit") or wl.get("unit") or x_item, wl.get("provider") or x.get("provider") or sprov,
                    row["aut"]))
            wq = next((e for e in f.get("whole_queued") or []
                       if isinstance(e, dict) and x_item and e.get("item") == x_item), None)
            if wq:
                qprov = wq.get("provider") or x.get("provider") or sprov
                qwhy = wq.get("why") or "waiting for pickup"
                avail_q, details_q = MD.check_provider_hosts(cfg, row["mod"], qprov, fx)
                if not avail_q:
                    stop_why = ("steward provider %s has no room and no sign-in on any permitted host (%s); "
                                "not falling back to Claude" % (qprov, details_q or qwhy))
                    row["provider_stop"] = {"mod": row["mod"], "provider": qprov, "item": x_item,
                                            "key": "nosignin|%s|%s|%s" % (row["aut"], row["mod"], qprov),
                                            "why": stop_why}
                    return False, ("provider_unavailable", stop_why)
                row["waits_on"] = "the queued %s whole job %s (room: %s)" % (qprov, x_item, qwhy)
                return False, ("whole_job_queued", "%s whole job for %s is queued for room (%s); not falling back "
                               "to Claude" % (qprov, x_item, qwhy))
            wj_rec = (f.get("whole_by_item") or {}).get(x_item) if x_item else None
            if isinstance(wj_rec, dict) and wj_rec.get("state") == "whole_returned":
                w_out = str(wj_rec.get("outcome") or "").strip().lower()
                if wj_rec.get("never_started") or w_out in ("void", "killed"):
                    never_started_wj = True
        tries = int(x.get("tries") or 1)
        # a launch that failed on a defect is tried again once the pipeline's code changed since (the fix may have
        # landed); before this the Conductor cleared it by hand (maturation_dispatch.code_changed)
        if never_started_wj:
            row["retry_of"] = dict(x, tries=int(x.get("tries") or 0), never_started=True)
        elif row.get("fix_unlanded") and not x.get("failed"):
            # the fix run of a walk look that ended with no landed fix (walk_look_route): run again under launch_tries.
            # Danger: a fix run that fails the same way spends a run each tick; at the limit it stops for the Conductor
            if not tries_left(cfg, row["mod"], tries):
                return False, ("steward_spent", "the fix run %s of the walk look ended %d time(s) with no landed fix, "
                               "the last: %s; no look starts on a build its fix never reached. Un-pause: "
                               "`maturation_dispatch.py clear %s --why ...` after reading it" % (
                                   x.get("item") or x.get("unit"), tries, row["fix_unlanded"], row["mod"]))
            row["retry_of"] = dict(x, tries=tries)
        elif not _retriable(x, cfg, row["mod"]):
            what = ("failed to launch %d times on a transient fault, the last: %s" % (tries, x["failed"])
                    if x.get("failed") and transient(x["failed"]) else "failed to launch: %s" % x["failed"]
                    if x.get("failed") else "ended and the state has not moved")
            return False, ("steward_spent" if row["aut"] == "steward" else "fixer_spent",
                           "the automatic %s run on this state (%s) %s; un-pause: `maturation_dispatch.py clear %s "
                           "--why ...` after reading it" % (row["aut"], x.get("unit") or x.get("item"), what,
                                                             row["mod"]))
        else:
            row["retry_of"] = dict(x, tries=tries)
    if not cfg.get("steward_enabled", True):
        return False, ("steward_off", "steward_enabled is off in maturation_dispatch.json")
    n = len([k for k, x in done.items() if k != key and is_run(x)
             and (row["aut"] != "steward" or str(k).startswith(str(ver)))])
    # through the control store: `pipe set|limit <Mod> steward_runs|fixer_runs ...`
    if row["aut"] == "steward":
        n, most = PC.used(row["mod"], "steward_runs", n), PC.limit(row["mod"], "steward_runs",
                                                                  int(cfg.get("steward_max_per_version", 12)))
    else:
        n, most = PC.used(row["mod"], "fixer_runs", n), PC.limit(row["mod"], "fixer_runs",
                                                                int(cfg.get("steward_max_per_version", 12)))
    if n >= most:
        # stewards are counted at this version; fixers over every version of the mod (the count above)
        return False, ("steward_spent", "%d automatic %s runs on %s %s, the most is %d" % (
            n, row["aut"], row["mod"], "at this version" if row["aut"] == "steward" else "over every version", most))
    if use_whole_live:
        import whole_jobs as WJ
        ok_br, bdec, bwhy, agy_model, pstop = MD._check_agy_bridge_route(
            cfg, row["mod"], sprov, time.time(), fx, kind="fixer_live")
        if not ok_br:
            if pstop:
                row["provider_stop"] = pstop
            else:
                row["waits_on"] = bwhy
            return False, (bdec, bwhy)
        local_games = [g for g in (cfg.get("game_instances") or ["a"]) if not MD._GN.elsewhere(g)]
        game, whys = MD.pick_game(dict(cfg, game_instances=local_games), (fx or {}).get("bridge"),
                                  "%s live fixer %s" % (row["mod"], row.get("fix_item") or ""))
        if not game:
            row["waits_on"] = "a free Archmagi game: %s" % "; ".join(whys)
            return False, ("bridge_held", "no Archmagi game is free for live fixer: %s" % "; ".join(whys))
        row["cap"] = 0
        row["whole_job"] = True
        row["provider"] = sprov
        row["model"] = agy_model
        row["host"] = WJ.ARCH
        row["game"] = game
        return True, None
    if use_whole:
        avail, details = MD.check_provider_hosts(cfg, row["mod"], sprov, fx)
        if not avail:
            stop_why = ("steward provider %s has no room and no sign-in on any permitted host (%s); "
                        "not falling back to Claude" % (sprov, details or "no permitted host signed in"))
            row["provider_stop"] = {"mod": row["mod"], "provider": sprov,
                                    "key": "nosignin|%s|%s|%s" % (row["aut"], row["mod"], sprov), "why": stop_why}
            return False, ("provider_unavailable", stop_why)
        row["cap"] = 0
        row["whole_job"] = True
        row["provider"] = sprov
        return True, None
    import mod_model as MM
    try:        # a pinned mod's steward and fixer caps are scaled to its builders' model (mod_model.for_mod)
        cap = MM.for_mod(cfg, row["mod"]).get("fix_cap_tokens" if row["aut"] == "fixer" else "steward_cap_tokens")
    except KeyError as e:       # role_launch.UnknownModel: named, nothing launches
        return False, ("model_unknown", str(e))
    if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
        return False, ("no_cap", "no positive %s in the settings" % ("fix_cap_tokens" if row["aut"] == "fixer"
                                                                    else "steward_cap_tokens"))
    if live_total is None:
        return False, ("slots_unknown", "the live runs of an advancing mod cannot be read; the %s run waits on a "
                       "readable occupancy" % row["aut"])
    if live_total >= int(cfg.get("max_live", 2)):
        return False, ("slots_full", "%d live Claude runs on advancing mods, the most is %s; the %s run (%s) waits for a slot" % (
            live_total, cfg.get("max_live", 2), row["aut"], row.get("steward_kind") or row.get("fix_item")))
    row["cap"] = cap
    return True, None


PAUSE_WHY = {
    "stopped": "the last automatic run did not move it", "blind": "an input cannot be read",
    "blocked": "a non-build refusal", "held": "a Conductor hold (a release line in the journal un-pauses it)",
    "no_cap": "no spend cap", "blind_off": "blind launches are off", "ingame_off": "in-game launches are off",
    "launch_failed": "a launch failed", "launch_retry": "a launch is retried", "auto_spent": "the automatic runs of this visit are spent",
    "hand_run_seen": "a hand-launched run worked here and wrote no record", "steward_spent": "the steward run is spent",
    "fixer_spent": "the fixer runs are spent",
    "game_only": "its open road-back items need a game: Stage 6 work, the record goes back there",
    "cycle_unfinished": "a cycle record has no exit block",
    "visit_unfinished": "a visit record has no exit block", "cycle_limit": "the version round allowance ended not met: the Conductor decides",
    "seed_refused": "its record cannot be seeded", "designer_blocked": "the Designer is blocked",
    "cards_open": "an earlier report card reads open, so the walk brief waits (no stage record moves back)",
    "live_plan_owed": "the live card waits for a landed live plan (version/live_plan.md, live_plan.py check)",
    "designer_unreadable": "its stage.json cannot be read", "disabled": "the step is disabled",
    "steward_off": "steward runs are off", "designer_chain_cap": "the Designer's daily chain cap is reached",
    "coverage_stop": "coverage judging stopped on it (REFUSAL_NOTHING_COULD_EVER_PASS)",
    "ceiling": "the stage's spend plus the next run's cap passes stage_ceiling_tokens", "not_offline": "no automatic step exists for its stage",
    "system_fault": "runs keep dying of a system cause (OPS_MATURATION_SYSTEM_FAULT_LOOP); no trial is spent",
    "fix_chain_ended": "a fresh reader's fix was fixed again by its validator: no third read, the Conductor reads it",
}


def _klass(cfg, s, row, now, queue):
    dec = row.get("decision")
    if dec in LAUNCH or (row.get("aut") and dec in ("steward", "fixer", "pilot") + ACTS):
        k, txt = "launch", "moving: %s %s" % (row.get("aut") or "run", row.get("unit") or row.get("item") or "")
        if row.get("fix_item") and row["fix_item"] not in txt:
            txt = "%s on %s" % (txt.rstrip(), row["fix_item"])
        if row.get("steward_why"):
            txt = "%s for: %s" % (txt.rstrip(), str(row["steward_why"]))
    elif dec in PLANNED:
        # a planned stop (the pipeline's pause, or enabled: false): no paused, stalled or idle reading counts it
        # (RIMMANDRAKE_ADD_PAUSE_ALL_AND_UP_NEXT_HOLD_LEAKED)
        k, txt = "planned", row.get("why") or dec
    elif dec in WAIT:
        on = row.get("waits_on")
        if on is None and dec != "designer_wait":
            live = row.get("live") if isinstance(row.get("live"), list) else []
            on = ", ".join(live) or None
        if dec == "driver_busy" and row["mod"] in queue:
            pos = sorted(queue, key=lambda m: queue[m]).index(row["mod"]) + 1
            row["queue"] = pos
            on = "%s (game queue position %d of %d)" % (re.sub(r".*\((rm-[^)]*)\).*", r"\1", row.get("why") or ""),
                                                         pos, len(queue))
        if dec in ("bridge_held", "slots_full", "account_hold", "settling") and not on:
            on = dec.replace("_", " ")
        if dec == "launch_retry":
            on = "a retry next tick (%s)" % row.get("why")
        if dec == "repairing":
            on = row.get("repairing") or row.get("why")
        if dec == "launch_wait" and not on:     # the refusal that made the launch wait names the cause
            on = row.get("why")
        row["waits_on"] = on
        k, txt = "wait", "waiting on %s" % (on or "nothing running (%s)" % dec)
        # a lane job's own reading (run_alive's lane look) after its name: NO SIGN OF WORK with its evidence, where the
        # record alone read live for 4 h 19 min (RIMMANDRAKE_A_LANE_JOB_THAT_HANGS_ON_A_DEAD_CHILD)
        try:
            import run_alive as RA
            txt = RA.with_lane_notes(txt)
        except Exception:  # noqa: BLE001  a note is never worth a tick
            pass
    elif dec == "owner":
        k, txt = "owner", "OWNER %s" % row.get("why")
    elif dec in ("control_off", "not_advancing"):   # `pipe off` (pipeline_control.py), or the one-mod rule
        k, txt = "held", row.get("why")             # (maturation_dispatch.one_mod_gate): a planned stop, never an alarm
    elif dec == "rested":
        k, txt = "rested", "RESTED %s" % row.get("why")
    else:
        k = "paused"
        txt = "PAUSED %s: %s" % (PAUSE_WHY.get(dec, dec), row.get("why"))
    row["klass"], row["status"] = k, txt
    prev = s.get("klass_since") or {}
    named = bool(row.get("waits_on"))
    # a named wait that ends (a Designer run closed) restarts the clock: the stall counts from when nothing ran
    if prev.get("k") != k or prev.get("d") != dec or prev.get("w", named) != named:
        s["klass_since"] = {"k": k, "d": dec, "w": named, "at": now}
    row["for_min"] = round((now - s["klass_since"]["at"]) / 60)
    # the paused clock (OPS_MATURATION_MOD_PAUSED_FYEB_TQUY): one stretch in the paused class, whatever pause reason each
    # tick gives (cards_open then blocked is one stretch); ops_watch rings MATURATION_PAUSED only past its line
    if k == "paused":
        s.setdefault("paused_since", now)
        row["paused_min"] = round((now - s["paused_since"]) / 60)
    else:
        s.pop("paused_since", None)
    stuck = (k == "wait" and not row.get("waits_on")) or k not in ("launch", "wait", "paused", "owner", "rested", "held",
                                                                   "planned")
    # a mod under the pipeline's pause waits on the pause by plan: never stalled
    row["stalled"] = bool(stuck and row["for_min"] >= int(cfg.get("stalled_min", 10))) and not row.get("pipeline_paused")


# ---- the acts: steward and fixer launches, owner cards ---------------------------------------------------------------

STEWARD_RULES = """Rules (the owner's, carried; every one binds you):
- You are the Maturation Pipeline's STEWARD for this one state: you do what the Conductor used to do by hand here, with
  his authority for this step only (CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM). Read the evidence first; write what you read.
- Never certify a concept tree, lock a version (the Dispatch tick itself locks a new mod at 0.1.0 under his
  Evidence-for-Ask ruling), loosen a bar, change his rulings, or pass his walk. If the state needs one of those, stop
  and write the ready-to-ask card text (question, options, evidence paths) in your ledger note; the pipeline shows it
  to him.
- Whether a change is Convergent or Divergent (this Design Version or the next), and each move to a Polish list, is the
  Conductor's to decide (his card, 2026-11-23). Never card him on it and never stop for it: file the change with the
  class you recommend and its evidence, and head the line in your ledger note `FOR THE CONDUCTOR:`. Go on with the rest.
- Evidence-for-Ask (his ruling, 2026-11-15): any other choice you meet, take the obvious answer and log it as a
  delegated call (`--why "delegated: <class>"`). Write a card only with recorded evidence that the obvious answer is
  wrong, and the card quotes that evidence.
- Never take the bridge, start or stop a game, or launch another run yourself: the Dispatch tick launches the next run
  when your move lands. Never open a fourth blind cycle in one visit.
- No trial is spent by a system failure (his ruling, 2026-11-18): a run that was killed, timed out, never started or
  was stopped by the Conductor counts as no cycle, visit, look or steward run. Never count one as a failure on the
  mod's merits; void one the tick did not class itself with `python3 src/RimMandrake/rimflow/maturation_dispatch.py
  void <unit> --why "..."` and say so in your note.
- File a NAMED item (`rimflow file <NAME> --for BENCH --caused-by %(item)s ...`; name grammar
  PROJECT_VERB_INTENTION_TWIST, `rimflow namecheck`) only for a line that still goes back and that the driver or judge
  did not file itself (a row or fault that names `filed` is filed): a mod wrong line not fixed in the sitting; a line
  with no class that you class mod wrong from its evidence; a needed check or scene that the driver could not repair
  (`unrepaired`), with the evidence why (no tools; the cause still unknown after a sincere attempt, with each thing
  tried; another run holds the files). Each carries its
  acceptance test (a command that fails now and passes on a fix, or `Acceptance test: none, <reason>`). A check or
  scene repaired and shown both ways, a needless check removed, and a mod fix made in the sitting get no item.
  `maturation.py next` reads each line's class (`lines`), the undecided bars and the fix readers owed.
- You are the one fresh reader of each mod fix made in the sitting (owner, 2026-11-20): you did not make it, and this
  run starts fresh. When the reading names `fix_readers_owed` (a visit) or `fix_reader_owed` (a blind cycle), read only
  that fix, once: its diff (`git show <sha>`), its before/after test (run it at the parent and at the fix), and the
  check it repairs. Write one row per fix to the record's `fix_reviews.jsonl` (`{"fix": <sha>` for a visit, `"fault":
  <id>` for a cycle`, "reader": <your unit>, "verdict": "sound"|"unsound"|"fixed", "why": ...}`) and land it. Sound:
  the reading can turn met, and you advance. A fault in the fix that you can fix, you fix in this run (owner,
  2026-11-25: "A blind judge absolutely CAN fix and SHOULD fix!"), test first: a test red on the fix as it stands, your
  fix, the test green; then write `"verdict": "fixed"` with `"fixed_at": <your commit>`, `"red": {"cmd", "rc"}` and
  `"green": {"cmd", "rc"}`, and land it. Your row is no pass of your own fix: the tick then launches one new fresh
  reader, a run that made neither fix and starts fresh, that reads your fix the same way (its row keyed `"fix":
  <your fixed_at>`). When a reading names a reader's fix as the one owed, you are that validator: read that fix only.
  A validator that also fixes writes `fixed` too, and the chain ends there: no third read, the Conductor reads it.
  Your fix changes the mod or its tests, never a bar, the judge's brief, rubric or calibration; only the checks that it
  touches run again. Unsound, and you cannot fix it (the fix is not known after a real attempt, a tool is missing, or
  the fix would move a bar or is one of his four acts): file it as a named item with what you found, what you tried and
  what would pass; it goes down the road back. Never read a fix a second time, and never read your own fix.
- Move the mod only with `python3 src/RimMandrake/rimflow/maturation.py advance <Mod> --to <stage> --by BENCH --why
  "..." [--steward-confirms "<what you read and the verdict>"]`, forward one stage or along a drawn road back.
- Land with `./publish -m "subject" <explicit paths>` (the record, the journal, the ledger shard); a move that is not on
  origin/main did not happen. Close this item with the published sha.
- Judge the judge first (the Conductor's night rule, 2026-11-15). Before you act on a blind cycle's or a visit's record,
  sort every reason `maturation.py next` gives for "not met" into one of three and say which in your note:
  RECORD GAP (the run did it but did not record it in the form the reader wants): redo the demonstration for real (a
  fix: its test red at the commit before, green at HEAD), never write it from the report.
  CRITERION FLAW (the check demands what no correct build could give): a wrong check. Never loosened by you or by the
  builder. When a bar would go undecided without it, file it as a named item for a neutral fixer with a refusal record
  (evidence, would_pass, smallest_fix); otherwise it is one polish line, no item. If the bar keeps
  its meaning, the criterion's text is repaired and re-pinned (next rule); if the bar's words are wrong, it is his card.
  REAL MISS (a Problem left open, a rerun not done): file it down the road back.
  Then read `tests_edited.json` and the diff of every test the judge touched: an assertion weakened, skipped or
  deleted is a REAL MISS, filed, and the cycle's verdict does not stand on that test.
- Re-pin rule (his standing decision, 2026-11-14): a locked file that changed after the lock ONLY in test text, check
  wording or bookkeeping fields, the bar's meaning unchanged, is re-pinned in `version/bars.md` with a journal line
  saying what changed and why the meaning is the same. A changed bar (its words, its numbers, what decides it, which
  version holds it) is never re-pinned by you: that is his card, with the before and after text.
""" + M.WRONG_CHECK_RULE + "\n" + M.LK.STEWARD_RULE + "\n" + M.SELF_FIX_RULE + "\n"


# a Stage 6 failure goes to the lowest stage that can show it (spec Stage 6 road back; "Offline stages never wait for a
# game"): RIMMANDRAKE_CLOSE_OFFLINE_STAGE_ITEMS_OFFLINE_GAME_WAS_DEMANDED, after FlowWorks and Explosive Knockback sat at
# Stage 3 with twelve items only the game could close
STAGE6_ROAD = (
    "Sort each line you file (a mod wrong line, or a wrong check a bar needs that the driver could not repair) by the "
    "lowest stage that can show its fault, and say which in its item:\n"
    "- An offline test can show it (a selftest against a fake bridge or map, a pure-function check, a criterion text): "
    "file it with `--needs offline`; its body names that offline acceptance command (red on the old code), and its "
    "in-game check (the test table's stage-6 id and its exact live command), which its fixer records UNRUN with "
    "`maturation.py unrun` when it closes the item on the offline test: the fixer runs no live test, and the next live "
    "pass runs the scenarios that the repairs touch, recorded with `maturation.py live-row` (owner, 2026-12-03).\n"
    "- Only the game can show it (the cause is unknown until a live experiment, or the fault lives in the engine's "
    "behaviour no fake models): file it with `--needs game-up`; it is Stage 6 work, game-only, and is never sent to "
    "Stage 3. When every failed line is game-only, advance --to in_game (the next visit), never --to offline_build.\n"
    "- A mix: advance --to offline_build for the offline lines; the tick gives the game-only ones no run there, and "
    "when only they are open the record goes back with `maturation.py advance <Mod> --to in_game --game-only <IDS>`.")


def steward_brief(root, mod, row):
    try:
        nx = M.next_step(root, mod)
        nxt = nx.get("next")
        refs = "\n".join("- %s: %s" % (r["clause"], r["observed"]) for r in nx.get("refusals") or [])
    except Exception as e:      # noqa: BLE001
        nxt, refs = "maturation.py next failed: %s" % e, ""
    kind = row.get("steward_kind")
    task = {
        "exit_not_met": "The %s ended NOT met. Read its SUMMARY.md and rows, and the class of each failed or "
                        "UNMEASURED line (mod wrong, check wrong, scene wrong: the rule below). File a named item "
                        "(caused by this item) only for the lines the rules below name; when a line's check is an OFFLINE command (a selftest or offline check "
                        "that runs in under 120 s, never a bridge, game or live run), its item's prose (items/<ID>.md) "
                        "carries `## launch-checks` then `must-fail: <that command>`, so a fixer whose red already passes "
                        "is refused at launch. Then send the mod down its road back (%s) only for a mod wrong line whose "
                        "cause stays unknown after a sincere attempt (its row names each thing tried), or an "
                        "undecided bar, each with its red deciding test or its open hunt item: a wrong check or scene "
                        "never sends the mod back. A mod wrong line with a known fix that the driver left is a defect "
                        "of that visit, not a road back: when an offline test can show it, fix it in this run (the "
                        "three duties below; a later run that did not make your fix reads it); else file it with "
                        "`--needs game-up` and its red test, saying the driver left a known fix, so a holder run fixes "
                        "it on a free game. If the reading says only "
                        "fresh readers of mod fixes are owed, you are that reader (the rule below): read each fix once, "
                        "write the reviews, and when the reading then reads met, advance. The tick runs a pilot mod's "
                        "holder on all the items first (any other mod: one fixer takes ALL the items an in-game visit sends back, one per item after a blind cycle), and the next visit or cycle "
                        "when they close.%s" % (
                            "in-game visit" if row.get("stage") == "in_game" else "blind cycle",
                            "advance --to offline_build for a mod wrong line, or --to blind_challenge when every line "
                            "that sends it back is an undecided bar whose blind-lane check the driver could not repair, "
                            "or --to in_game when every such line is game-only; see below"
                            if row.get("stage") == "in_game" else "advance --to blind_challenge opens the next cycle",
                            "\n\n" + STAGE6_ROAD if row.get("stage") == "in_game" else ""),
        "batch_fix": "The mod's next in-game visit cannot start its counted pass: its open set is not empty (%s). "
                     "Fix ALL of it in this one run, test first, before any judging (owner, 2026-12-05: \"gather more "
                     "than one fault, then sit and fix them ALL at the same time before the next judging\"):\n"
                     "- each open ticket: fix it, test first (red on today's code, green after), and close it with "
                     "the sha (`rimflow close <ID> --sha <sha>`); one that is not the mod's, or needs his act, you "
                     "place or say so on the item, never leave silent;\n"
                     "- his early look's findings: fix each point, test first, then record it: `python3 "
                     "src/RimMandrake/rimflow/early_look.py resolve %s --sha <sha> --why \"what each point got\"`;\n"
                     "- a mod fix that owes a fresh read: you did not write it, so read it: `python3 "
                     "src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <paths>`, and record the review it asks "
                     "for; a fix you make in this run is read by a fresh reader you do not brief with your verdict.\n"
                     "Re-prove only what you changed; never re-run the whole suite for one fix. Land with ./publish. "
                     "The visit then runs only the scenes your change touches (`python3 "
                     "src/RimMandrake/rimflow/build_match.py check %s` names them and why); nothing else is judged "
                     "again. Do not launch the visit yourself: the tick does when the open set is empty." % (
                         row.get("why"), mod, mod),
        "preflight_table": "The preflight program (`python3 src/RimMandrake/rimflow/preflight.py run %s --write`) "
                           "refuses this version's test table, and Stage 2 is the stage that repairs it. Its Stage 2 "
                           "refusals:\n%s\n\nWrite or repair `design/concepts/%s/version/test_table.json` in the common "
                           "form (design/specs/2026-12-05-preflight-one-program/boundary.md, the-common-table; read an "
                           "existing table such as design/concepts/WreckedMachines/version/test_table.json first): one "
                           "row in `bars` per id of version/locked_bars.json with its deciding tests, and one entry in "
                           "`tests` per test, with kind, stage, file and reads. A test that is not written yet is "
                           "marked `new` (it is owed to the offline build, Stage 3); a live test carries why_game; "
                           "each acceptance scene of scenes.json decides the bars it is required for. Read the locked "
                           "design (record.json, scenes.json, tree.json, plan.md) for which test decides which bar; "
                           "never change the locked design. Then run `python3 src/RimMandrake/rimflow/preflight.py run %s "
                           "--write` and land the table and version/preflight.json with ./publish. When only Stage 3 "
                           "refusals are left the tick moves the mod to the offline build; do not advance it yourself. "
                           "A refusal that says the locked design itself is wrong is not yours: file it as a named "
                           "item caused by this item." % (
                               mod, row.get("steward_need") or row.get("why"), mod, mod),
        "exit_met": "The program reads the exit as met. Read SUMMARY.md and the rows yourself; if they bear it out, "
                    "advance with --steward-confirms naming the run and the verdict read; if not, file what is wrong "
                    "as named items caused by this item and do not advance.",
        "ready": "Every exit test passes: advance the mod one stage (no confirmation is owed).",
        "exam_retake": "The concept stands at Designer stage 5 and its Cold Reader exam fails its gate, so the coverage "
                       "judge skips it and nothing else moves it. The gate reads: %s. To retake it, %sretake "
                       "it by src/RimMandrake/rimflow/roles/designer_exam.md IN FULL (read the whole file first): frozen "
                       "inputs, the Examiner's scenarios, the Challenger's scenarios (a second fresh agent), the "
                       "Readers, and the control copy (`designer_stage.py exam-control design/concepts/%s --leaf <id>`, "
                       "its control Reader's missed_ids). Its Examiner, Challenger, Readers and control Reader are "
                       "fresh subagents you start (opus or sonnet), as that file says; they are not pipeline runs. "
                       "Never edit tree.json, the sheet or the scenes. Done when `coverage_judge.py status "
                       "design/concepts/%s` no longer reads \"the exam does not pass\" (it runs the exam gate; a "
                       "retake opens no Designer run, so there is no result.json to check); then record its read map with "
                       "`python3 src/RimMandrake/rimflow/exam_retake.py record design/concepts/%s` (it prints MAP "
                       "RECORDED or why not) and land exam.json, exam_reads.json, exam_retake_plan.json and "
                       "exam_control/ with ./publish." % (
                           row.get("steward_need") or row.get("why"), RETAKE_STEP % mod, mod, mod, mod),
        "cycle_unfinished": "The blind cycle's record has no Exit block and nothing is live on it, so no program can "
                            "read whether it was met. Read the record folder (SUMMARY.md, lane1, lane2, "
                            "tests_edited.json) and `maturation.py next`. If the judging is all there and only its "
                            "form is missing (no Exit block, a row with no command, a result in the wrong folder), "
                            "that is a RECORD GAP: complete the record from the files, redoing any red-then-green "
                            "demonstration for real, and never write a verdict the files do not hold. If the lanes are "
                            "not all there (the judge stopped before it finished judging), do not judge in its place: "
                            "write in your note exactly which lanes and rows are missing and stop; the Conductor "
                            "decides between resuming this cycle and opening the next.",
        "live_plan": "The Blind challenge exit reads met, but the version has no landed and sound live plan, so the "
                     "in-game card cannot open, and no builder run is live to write it. Write the live plan by "
                     "src/RimMandrake/rimflow/roles/builder.md, section 'The live plan' (read it whole first): `python3 "
                     "src/RimMandrake/rimflow/live_plan.py draft %s` writes the frame; fill the matrix of every locked "
                     "bar (version/locked_bars.json) against dense, overlapping, minimal scenarios that name the test "
                     "table's stage-6 checks, each with its PASS and FAIL readings written before any run; land it "
                     "with ./publish; `live_plan.py check %s` must exit 0. Do not run any live test, change the mod, or "
                     "move the stage record: the next tick completes the card. The reading: %s" % (
                         mod, mod, row.get("steward_need") or row.get("why")),
        "builder_stalled": "An offline builder ended and resolved NONE of the refused bars, so nothing more is built "
                           "on this mod until someone knows why. Find out; do not build the checks yourself. Read the "
                           "builder's item to its end (`rimflow show <item>`), its result file, what it published "
                           "(`git log origin/main --grep <item>`) and the bundle its end line names. Say which of "
                           "these it was, with the evidence, in your note:\n"
                           "- STOPPED EARLY: its last words wait on helpers or a background command, or its bound ran "
                           "out with work unlanded (a headless run ends with its turn; what it left running died). "
                           "File the bars it did not reach as named items of about six bars each, each with the "
                           "command that shows its bars refused now, caused by this item: one fixer builds each.\n"
                           "- WRONG KIND OF WORK: the bars are refused for something no builder can build (a hand "
                           "step, his decision, a check only the live game can run). File or card each as what it is.\n"
                           "- PIPELINE DEFECT: the table, the reader or a tool refused correct work. The self-fix rule "
                           "below: file it, fix it, tests first.\n"
                           "- TOO BIG for one run: split it into named items as under STOPPED EARLY.\n"
                           "Never run `maturation_dispatch.py clear` and never launch a builder: the stop lifts by "
                           "itself when a refused bar is resolved, and the tick runs one fixer per item you file.",
        "hand_step": "Only hand steps remain (%s): read what each asks and pass --steward-confirms if it holds; if it "
                     "does not, file the gap as a named item caused by this item." % ", ".join(row.get("hand_steps") or []),
    }.get(kind, row.get("steward_need") or row.get("why"))
    if row.get("road_back_after"):
        task = ("%s\n\nThis state was read before: the road back %s opened is CLOSED (every item it filed is closed, each "
                "through its fixer run). File nothing already filed; read whether the fixes owe a new blind judge or "
                "visit, and if they do, advance (--to blind_challenge for a blind cycle) so a judge who did not see the "
                "fixes judges them." % (task, " then ".join(str(x) for x in row["road_back_after"])))
    return "\n".join([
        "# Maturation steward run: %s, %s (%s)" % (mod, M.label(row.get("stage")) if row.get("stage") in M.WORDS
                                                   else row.get("stage"), kind),
        "", "Item: %(item)s. Seat BENCH.", "",
        "## The state the Dispatch tick read", "", "- decision: %s" % row.get("decision"),
        "- why: %s" % row.get("why"), "- maturation.py next: %s" % nxt, refs, "",
        "## Your task", "", str(task), "", "Detail: %s" % (row.get("steward_need") or ""), "",
        STEWARD_RULES, "", M.FIX_IN_SITTING_RULE, "",
        "Before you stop, write a ledger note (`rimflow note %(item)s --text ... --seat BENCH --why \"steward run\"`) "
        "saying what you read, what you moved or filed, and anything that is the owner's (as card text).", ""])


LIVE_NEEDS = M.LIVE_NEEDS


def live_only(items):
    """True when there are items and every one needs the live game (its ledger `needs` in LIVE_NEEDS): at a Stage 6
    record (M.game_takeable) a holder run on them is given the live brief (RIMMANDRAKE_LET_HOLDER_TAKE_BRIDGE_ALL_ITEMS_
    NEED_GAME); at an offline stage they get no run at all, the record goes back to Stage 6
    (RIMMANDRAKE_CLOSE_OFFLINE_STAGE_ITEMS_OFFLINE_GAME_WAS_DEMANDED)."""
    return bool(items) and all((x or {}).get("needs") in LIVE_NEEDS for x in items)


def live_rules(purpose, mod, seat="BENCH"):
    """-> the live half of a holder or fixer brief: maturation.BRIDGE_RULES (the in-game driver's rules) plus bringing
    the game up and running each item's live acceptance commands."""
    rules = M.bridge_rules(purpose, mod, seat)
    return ("\n## The bridge and the game (this run may use them; each rule binds)\n\n"
            "Every item here needs a game, so this run drives one: the game that `## Your game` names, else game a; one "
            "bridge holder per game, and a game that another run drives is never yours.\n%s\n"
            "- Bring the game up on the tier the test needs, after the bridge is yours (holding the bridge is blanket "
            "authorization to start Steam and launch the game): swap the list if the test names one, deploy, then "
            "`./game --idle-ok --why \"%s\" up` once it is at a usable menu or map.\n"
            "- The live acceptance commands are in each item's newest note starting `LEFT OPEN:` (`python3 "
            "src/RimMandrake/rimflow/cli.py show <ITEM>`). First `python3 src/RimMandrake/rimflow/report_cards.py "
            "live-gate %s` must read OPEN; when it reads REFUSED, do its path to pass first (a landed live plan that "
            "runs these commands). Run them as one pass, each once: diagnose by experiment through the bridge while the "
            "game is up, but do not change the mod inside the pass (owner, 2026-12-03: \"These two processes shouldn't "
            "even be coupled.\"). After the pass, make the repairs offline as one batch, test first, redeploy once, and "
            "run again only the commands that the repairs touch, until each passes or you know why it cannot.\n"
            "- Before you end: the game is at a clean state or closed, and the bridge is released.\n" % (
                "\n".join(rules), purpose, mod)) + M.FREE_GAME_RULE + "\n\n" + M.FRESH_JUDGE + "\n"


# the offline half of a road-back item (RIMMANDRAKE_CLOSE_OFFLINE_STAGE_ITEMS_OFFLINE_GAME_WAS_DEMANDED; spec Stage 3 exit and
# Stage 6 road back): it closes on an offline test; it runs no live test, and records its in-game check UNRUN for the
# next live pass (owner, 2026-12-03; M.FIXER_LIVE_RULE)
def offline_close():
    """The offline-close text, built on first use: it carries M.FRESH_JUDGE, which reads builder.md (item
    RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED: no read of builder.md at import)."""
    return (
        "The item closes on its OFFLINE acceptance test (an offline test that fails on the old code, written first, run "
        "and seen passing on the fix). Its in-game check (the test table's stage-6 id) is not run here: record it UNRUN for "
        "the next live pass with its exact command, `python3 "
        "src/RimMandrake/rimflow/maturation.py unrun %(mod)s --item %(item)s --check <the test table's stage-6 id> --command "
        "\"<its exact live command>\" --offline \"<the offline test>\" --sha <the sha it is green at>`. Land "
        "`design/concepts/%(mod)s/version/in_game/unrun.jsonl` with the fix, then close the item. If "
        "no offline test can show the fault, say why in a note starting LEFT OPEN: and set `rimflow needs %(item)s --to "
        "game-up`: it is Stage 6 work, and the record goes back there.\n") + M.FIXER_LIVE_RULE + "\n\n" + M.FRESH_JUDGE.replace("%", "%%")


def __getattr__(name):
    if name == "OFFLINE_CLOSE":
        return offline_close()
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


def fixer_brief(item, mod, cap, fix_for=None, live=False, walk_result=None, group=None):
    if fix_for == "walk":
        # design/specs/2026-11-22-walk-result/boundary.md: a finding of his Stage 8 walk, not a failed check line
        others = [x for x in group or [] if x != item]
        return ("# Walk finding fix: %s (%s)\n\nItem: %s. Seat BENCH.\n\nRead `python3 "
                "src/RimMandrake/rimflow/cli.py show %s` to its end, and the walk result `%s`: this item is his finding "
                "from his Stage 8 walk, his words on the item, and %s cannot reach his walk again until it closes. It is "
                "never a wrong check: never drop it as \"not worth the touch\", and never close it without the fix. "
                "%sFind the cause by experiment where the item says so, write a test that fails on the base first, fix "
                "it, see the test pass, land with `./publish -m ... <paths>`, and close the item with the published "
                "sha. His objection closes for good only on his own later look: say in the close what he will see. If "
                "the fix is his pick (one of his four acts), do every part that is yours, then write a note starting "
                "LEFT OPEN: naming the pick. A long fix is still yours.\n%s\n\n%s\n\n%s\n" % (
                    item, mod, item, item, walk_result or "version/walk_brief/", mod,
                    ("It shares one cause or the same files with %s: fix them in this run and close each one. " %
                     ", ".join(others)) if others else "",
                    ("Its acceptance test needs a game: use it as the section below says." if live else
                     offline_close() % {"mod": mod, "item": item}), M.SELF_FIX_RULE, M.OFFLINE_MODEL)
                + (live_rules("%s walk fix on %s" % (mod, item), mod) if live else ""))
    if fix_for == "blocked":
        return ("# Pipeline-defect fix: %s (%s)\n\nItem: %s. Seat BENCH.\n\nRead `python3 "
                "src/RimMandrake/rimflow/cli.py show %s` to its end: %s's Designer ended blocked on it, a defect in the "
                "pipeline's own machinery, and the mod is PAUSED until it is fixed. Fix it, its acceptance test first "
                "(watch it fail on the base), land with `./publish -m ... <paths>`, close the item with the published "
                "sha, then un-block the Designer: `python3 src/RimMandrake/rimflow/designer_stage.py unblock "
                "design/concepts/%s --why \"%s fixed at <sha>\"` and land design/concepts/%s/stage.json. If the fix "
                "needs one of his four acts or a looser bar (the Conductor's act), write that in a note starting LEFT "
                "OPEN: and drop nothing. A ruling that the standing rules settle is yours. A live check of the fix may "
                "take a free game (`python3 src/RimMandrake/rimflow/game_lock.py query all`; CLAUDE.md §The bridge is "
                "passed through one file).\n%s\n" % (
                    item, mod, item, item, mod, mod, item, mod, M.SELF_FIX_RULE))
    if fix_for == "version":
        # RIMMANDRAKE_UNPARK_FLOWWORKS_STUCK_AT_OFFLINE_STAGE_EIGHT_HOURS: an open offline Problem of the version, built
        # before the record goes back to the game; never a line of a visit to drop when the check is wrong
        return ("# Version Problem fix: %s (%s)\n\nItem: %s. Seat BENCH.\n\nRead `python3 "
                "src/RimMandrake/rimflow/cli.py show %s` to its end: it is an open Problem of %s's version, filed by "
                "its review, and the record goes back to Stage 6 only after it closes (the game-only items there must "
                "not be tried on a build this fix then changes). Build it to its own spec and acceptance test, the "
                "test first (watch it fail on the base), land with `./publish -m ... <paths>`, and close the item with "
                "the published sha. If what it owes is his pick or his look, do every part that "
                "is yours, then write a note starting LEFT OPEN: that says what landed and what is owed, and by whom. "
                "Drop nothing: it is his Problem, not a check to judge.\n%s\n\n%s\n\n"
                "%s\n\n%s\n" % (item, mod, item, item, mod, offline_close() % {"mod": mod, "item": item},
                                M.SELF_FIX_RULE, M.HOW_A_BAR_HOLDS, M.OFFLINE_MODEL))
    return ("# Road-back fix: %s (%s)\n\nItem: %s. Seat BENCH.\n\nRead `python3 "
            "src/RimMandrake/rimflow/cli.py show %s` to its end: it is one failed line of %s's in-game visit or blind "
            "cycle, sent back by the steward. Class it first, by the rule below: if the check or the scene is wrong, "
            "not the mod, and no bar goes undecided without it, drop the item with `--why \"not worth the touch: "
            "<why>\"` and its one `record:` polish line; if a bar needs it, repair the check, never the mod, and show it FAIL on "
            "a planted fault and PASS on the real build. A line sent back is one symptom: before you fix it, read the other failed "
            "lines of the same visit or cycle that touch the same system, and if two or more share a cause, fix the "
            "cause. If this line has come back before (its item history shows it), do not tune it again: say what the "
            "earlier fixes changed and why they did not hold. Fix it, run its acceptance test (watch it fail first if "
            "it is new), land "
            "with `./publish -m ... <paths>`, and close the item with the published sha. If it cannot be fixed "
            "offline, or the fix needs a looser bar (the Conductor's act) or another of his four acts, write that in a note and drop "
            "nothing. %s%s\n%s\n\n%s\n\n%s\n\n%s\n" % (item, mod, item, item, mod, (
                "\n\nThis run takes ALL of the visit's open road-back items, not this one alone: %s. Read each to its "
                "end first, fix them all in this one run (shared causes once), re-prove only what each fix changed, "
                "and close each one with the published sha." % ", ".join(x for x in group if x != item))
                if group and [x for x in group if x != item] else "", "Its acceptance test needs a game: use it "
                                               "as the section below says, and write a note starting LEFT OPEN: on "
                                               "what still fails." if live else offline_close() % {"mod": mod, "item": item},
                                               M.WRONG_CHECK_RULE, M.SELF_FIX_RULE, M.HOW_A_BAR_HOLDS, M.OFFLINE_MODEL)
            + (live_rules("%s holder run on %s" % (mod, item), mod) if live else ""))


ADVANCE_KINDS = ("ready",)     # a steward that only advances; designer_locked's own steps (lock-bars, next-version) can
                               # turn the gate's version clause, so a launch check there would refuse a good run


def advance_checks(row):
    """-> the `## launch-checks` block for a steward item the code files that a gate can refuse, or None: an advance
    re-reads `maturation.py gate`; an exam retake re-reads the Designer's own open gate (`designer_stage.py open
    --preview`), so a retake on a concept that is blocked, parked or stopped never launches
    (RIMMANDRAKE_PREVIEW_THREE_GATES_READ_ONLY_FOR_LAUNCH_CHECKS)."""
    import launch_checks
    if row.get("steward_kind") == "exam_retake":
        return launch_checks.block_for("designer_open", mod=row["mod"])
    stage = row.get("stage")
    if row.get("steward_kind") not in ADVANCE_KINDS or stage not in M.WORDS or M.WORDS.index(stage) + 1 >= len(M.WORDS):
        return None
    return launch_checks.block_for("advance", mod=row["mod"], to=M.WORDS[M.WORDS.index(stage) + 1])


def item_name(row, known):
    """-> the steward item's name for `row` (MD.fit_name: valid for every mod, stage, number and run; an over-long name
    drops its "?" words, then shortens the mod), or None past MD.RUN_MAX runs."""
    import maturation_dispatch as MD
    mod = "@" + row["mod"]
    n = MD.nword(M_num(row.get("visit") if row.get("stage") == "in_game" else row.get("cycle")))
    kind = row.get("steward_kind")
    what = "VISIT" if row.get("stage") == "in_game" else "CYCLE"
    stage = [w for w in str(row.get("stage")).upper().split("_") if w]
    words = {"exit_not_met": ["ROUTE", mod, what, n, "?FAILURES", "?BACK"],
             # ?SET: 8 kept words + RUN_<N> was 10, so a second batch fix before one visit had no name ("no free
             # item name", Ignition visit 3, 2026-12-05); maturation._STEWARD_ITEM_RE reads it with or without SET
             "batch_fix": ["FIX", mod, "OPEN", "?SET", "BEFORE", what, n],
             "exit_met": ["CONFIRM", mod, what, n, "EXIT", "?MET"],
             "ready": ["ADVANCE", mod, "PAST"] + stage,
             "hand_step": ["CONFIRM", mod] + stage + ["HAND", "?STEPS"],
             "chain": ["RETAKE", mod, "EXAM", "AFTER", "?LOCKED", "?CHANGE"],
             "exam_retake": ["RETAKE", mod, "EXAM", "FAILING", "?ITS", "?GATE"],
             "designer_locked": ["ADVANCE", mod, "LOCKED", "?VERSION", "?TO", "?PREFLIGHT"],
             "preflight_table": ["WRITE", mod, "TEST", "TABLE", "?AT", "?PREFLIGHT"],
             "stage": ["STEWARD", mod] + stage + ["?STAGE"],
             "builder_stalled": ["TRIAGE", mod, "BUILDER", "?RESOLVED", "?NOTHING"],
             "live_plan": ["WRITE", mod, "LIVE", "PLAN", "?BEFORE", "?STAGE", "?SIX"],
             "cycle_unfinished": ["COMPLETE", mod, "CYCLE", n, "?RECORD", "?NO", "?EXIT"],
             "walk_config": ["WRITE", mod, "WALK", "CONFIG", "?BEFORE", "?HIS", "?WALK"],
             "walk_look_faults": ["FIX", mod, "WALK", "LOOK", "FAULTS", "?BEFORE", "?HIS", "?WALK"],
             }.get(kind, ["STEWARD", mod, "HAND", "?STEP"])
    return MD.fit_name(["RIMMANDRAKE"] + words, known)


def M_num(n):
    return n if isinstance(n, int) and not isinstance(n, bool) else 1


def card_brief(item, text, events_dir=None):
    """-> text, with "## What the card said" and each of the item's cards (as a launched agent may read them) appended
    when a picked description is not in it: a tick brief on a by-card item is otherwise refused at launch by gate I3
    (FlowWorks' pits fixer, three refusals, 2026-11-20). text unchanged for an item with no card or a brief carrying it."""
    import card_capture as CC
    cards = CC.item_cards(item, events_dir=events_dir or CC.EVENTS)
    if not CC.brief_missing(text, cards):
        return text
    return "%s\n\n%s\n\nThe owner decided this item by card; its whole text, word for word:\n\n%s\n" % (
        text.rstrip("\n"), CC.HEADING, "\n\n".join(CC.flatten(c, brief=True) for c in cards))


def launch_brief(item, text, model, cap, seat="BENCH", runner=subprocess.run, env=None, session=None, host=None):
    """One detached run on `text`. `cap` is weighted_v2 tokens; it meets dollars only here, at detached_helper's
    --budget-usd (role_launch.weighted_to_list_usd), and never reaches the brief. host: the run starts there
    (detached_helper.py launch --host; stage_host placed it)."""
    text = card_brief(item, text)
    stem, n = os.path.join(M.brief_dir(), "%s-%d" % (item, int(time.time()))), 1
    while True:     # "x": a second launch of one item in the same second gets its own file, never the first one's
        path = "%s.md" % stem if n == 1 else "%s-%d.md" % (stem, n)
        try:
            fh = open(path, "x", encoding="utf-8")
            break
        except FileExistsError:
            n += 1
    with fh:
        fh.write(text)
    # --by-program on every launch: the tick placed it under its own load gate (stage_host), so detached_helper's hand
    # load hold never holds it again (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_NINE)
    argv = [sys.executable, M.detached_helper_path(), "launch", "--by-program", "maturation", "--seat", seat, "--item",
            item, "--brief-file", path, "--model", model, "--budget-usd", "%g" % RL.weighted_to_list_usd(cap)]   # cap: weighted tokens
    for k, v in sorted((env or {}).items()):        # a pilot holder's RM_MODLEDGER_WRITER (maturation_dispatch.ledger_open)
        argv += ["--env", "%s=%s" % (k, v)]
    if session:     # a pilot holder's recorded session (modledger.resume_plan), resumed
        argv += ["--resume", session, "--planned-resume"]     # resume_plan decided it: not the 150k continuation rule
    if host and not session:     # a session's transcript is on this machine: a resumed run never goes to a host
        argv += ["--host", host]
    r = M.launcher(runner)(argv, capture_output=True, text=True, timeout=10800, stdin=subprocess.DEVNULL)  # budget: class=launch
    m = re.search(r"^DETACHED (\S+)", r.stdout or "", re.M)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip(), (m.group(1) if m and not r.returncode else None)


def execute(root, cfg, st, rows, launches, now, fx=None):
    """Launch the steward and fixer rows named in launches. Each try is recorded under its key BEFORE the result is
    known, so a failure is never retried on its own."""
    import maturation_dispatch as MD
    fx = fx or {}
    do_file = fx.get("file", MD.file_and_publish)
    do_launch = fx.get("launch_brief", launch_brief)
    do_publish = fx.get("publish", MD.publish_filed)
    known = fx["known"]() if "known" in fx else MD.known_items()
    for row in rows:
        if row["mod"] not in launches or not row.get("aut"):
            continue
        try:
            if row["aut"] == "autolock":     # the pipeline's own act: no brief, no run, one landing
                text = fx.get("autolock", autolock_and_land)(root, row["mod"], now=now)
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": M.EVIDENCE_FOR_ASK, "unit": None, "at": now, "failed": None,
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1, "landed": text}
                row.update(decision="launched", why="the pipeline locked %s at 0.1.0 (his Evidence-for-Ask ruling): %s"
                           % (row["mod"], text))
                continue
            if row["aut"] == "autounblock":  # RIMMANDRAKE_LIFT_DESIGNER_BLOCK_NAMING_DONE_ITEM_SLIME_WAITS: an act too
                text = fx.get("autounblock", unblock_and_land)(root, row["mod"], row["unblock_items"], now=now)
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None, "items": list(row["unblock_items"]),
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1, "landed": text}
                row.update(decision="launched", why="the pipeline lifted %s's Designer block, every item it named closed "
                           "(%s): %s" % (row["mod"], ", ".join(row["unblock_items"]), text))
                continue
            if row["aut"] == "autogameonly":     # RIMMANDRAKE_UNPARK_FLOWWORKS_STUCK_AT_OFFLINE_STAGE_EIGHT_HOURS
                text = fx.get("autogameonly", gameonly_and_land)(root, row["mod"], row["game_only_items"], now=now,
                                                                 stage=row.get("stage"))
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None, "items": list(row["game_only_items"]),
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1, "landed": text}
                row.update(decision="launched", why="the pipeline took %s's game-only exit to Stage 6, its open "
                           "road-back items all faults only the game can show (%s): %s" % (
                               row["mod"], ", ".join(row["game_only_items"]), text))
                continue
            if row["aut"] == "autovisit":    # RIMMANDRAKE_FIX_CHANGE_RELATION_BLIND_TO_CSHARP_NINE_ROWS_MISSED
                text = fx.get("autovisit", visit_and_land)(root, row["mod"], row["visit_checks"], now=now,
                                                           stage=row.get("stage"))
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None, "items": list(row["visit_checks"]),
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1, "landed": text}
                row.update(decision="launched", why="the pipeline sent %s back to Stage 6 for %d owed in-game check(s) "
                           "(%s): %s" % (row["mod"], len(row["visit_checks"]), ", ".join(row["visit_checks"]), text))
                continue
            if row["aut"] == "autodeploy":   # RIMMANDRAKE_LET_TICK_DEPLOY_STALE_WALK_BUILD_STEWARD_MAY_NOT_STOP_GAME
                # in its own unit: started on one tick, its result read on the tick after it ended
                s, key = st["mods"][row["mod"]], row["steward_key"]
                res = MD.game_deploy_ended(cfg, row["mod"], s, "walk", key)
                if not res:
                    MD.game_deploy_launch(cfg, st, row, "walk", key, (fx.get("walk_letter") or M.walk_letter)(
                        root, row["mod"]), "deploy %s's walk build" % row["mod"], now, fx)
                    continue
                state, text = res.get("state"), str(res.get("text"))
                s.pop("game_deploy", None)
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None if state == "ok" else text,
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1, "landed": text}
                row.update(decision="launched" if state == "ok" else "launch_failed",
                           why="the pipeline's deploy of %s's walk build: %s" % (row["mod"], text))
                continue
            if row["aut"] == "autoexit":
                text = fx.get("autoexit", program_exit_and_land)(root, row["mod"], row["stage"], row["exit_to"], row["why"])
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None, "landed": text,
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1}
                row.update(decision="launched", why="the program read %s's exit: %s" % (row["mod"], text))
                continue
            if row["aut"] == "autowalklook":     # RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK
                walk_look_launch(cfg, st, rows, row, now, fx)
                continue
            if row["aut"] == "autopreflight":    # RIMMANDRAKE_RUN_PREFLIGHT_PROGRAM_WHEN_RECORD_NAMES_OLD_VERSION
                rc, text, unit = (fx.get("preflight_unit") or MD.preflight_unit)(row["mod"], cfg.get("seat", "BENCH"))
                unit = unit if rc == 0 else None
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": unit, "at": now, "failed": None if unit else text, "landed": None,
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1}
                row.update(decision="live" if unit else "launch_failed", aut=None, waits_on=unit,
                           why="the pipeline runs %s's preflight in its own unit: %s" % (row["mod"], text))
                continue
            if row["aut"] == "autotableflags":   # RIMMANDRAKE_FIX_PREFLIGHT_PASSED_TEST_TABLE_TICK_CANNOT_READ
                text = fx.get("autotableflags", repair_table_flags_and_land)(root, row["mod"])
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None, "landed": text,
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1}
                row.update(decision="launched", why="the pipeline computed and wrote %s's missing runnable flags: %s"
                           % (row["mod"], text))
                continue
            if row["aut"] == "autocard":     # RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT: no steward run
                text = fx.get("autocard", card_and_land)(root, row["mod"], row["card"], row.get("card_to"),
                                                         row.get("card_why"), now=now, stage=row.get("stage"))
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None, "card": row["card"],
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1, "landed": text}
                row.update(decision="launched", why="the program completed %s's %s card%s: %s" % (
                    row["mod"], RC.CARD_NAME.get(row["card"], row["card"]),
                    " and moved it to %s" % M.label(row["card_to"]) if row.get("card_to") else "", text))
                continue
            if row["aut"] == "autorelease":  # RIMMANDRAKE_FIX_GRANTED_LOOK_NEVER_APPLIED_ON_UNLOCKED_CONCEPT: an act
                text = fx.get("autorelease", release_and_land)(root, row["mod"], now=now)
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None,
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1, "landed": text}
                row.update(decision="launched", why="the pipeline applied %s's granted coverage look: %s" % (
                    row["mod"], text))
                continue
            if row["aut"] == "autorepin":    # RIMMANDRAKE_REPIN_WHEN_GRANT_ITEMS_CLOSE: an act like the autolock
                text = fx.get("autorepin", repin_and_land)(root, row["mod"], row["repin_sources"], now=now)
                st["mods"][row["mod"]].setdefault("steward", {})[row["steward_key"]] = {
                    "item": None, "unit": None, "at": now, "failed": None, "sources": list(row["repin_sources"]),
                    "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1, "landed": text}
                row.update(decision="launched", why="the pipeline re-pinned %s for its granted look, citing his cards "
                           "%s: %s" % (row["mod"], ", ".join(row["repin_sources"]), text))
                continue
            _execute_one(root, cfg, st, row, now, do_file, do_launch, known, do_publish, fx=fx)
        except MovedMeanwhile as e:     # the act is no longer owed: no failure, no booking, no form repair
            row.update(decision="settling", aut=None, why=str(e))
        except Exception as e:      # noqa: BLE001  one row's failure is that row's PAUSE, never the tick's crash
            book = st["mods"][row["mod"]].setdefault("fixers" if row.get("aut") == "fixer" else "steward", {})
            book[row.get("fix_key") or row.get("fix_item") or row.get("steward_key")] = {
                "item": row.get("item") or row.get("filed_item"), "unit": None, "at": now, "failed": "%s: %s" % (type(e).__name__, e),
                "tries": int((row.get("retry_of") or {}).get("tries") or 0) + 1,
                # the code it failed on: _gate retries once the code changed
                # (RIMMANDRAKE_BOOK_CODE_ON_LAUNCH_EXCEPTION_FRESH_FIX_SEEN)
                **({"code": cfg["_code"]} if cfg.get("_code") else {}),
                **({"filed": True} if row.get("filed_item") else {})}
            row.update(decision="launch_failed", why="%s: %s" % (type(e).__name__, e))


def _execute_whole_one(root, cfg, st, row, now, do_file, known, do_publish=None, fx=None):
    """Send a steward or offline fixer run as a Gemini/Codex whole job (`mod_pipeline.steward_provider`), never
    falling back to Claude."""
    import maturation_dispatch as MD
    fx = fx or {}
    mod, s = row["mod"], st["mods"][row["mod"]]
    prov = row.get("provider") or MD.steward_provider(cfg, mod)
    retry = row.get("retry_of") or {}
    tries = int(retry.get("tries") or 0) + (0 if retry.get("never_started") else 1)
    filed = False
    if row["aut"] == "fixer":
        item, ok, text = row["fix_item"], True, "road-back item filed by the steward"
        is_live = bool(row.get("game"))
        brief = fixer_brief(item, mod, 0, row.get("fix_for"), live=is_live, walk_result=row.get("walk_result"),
                            group=row.get("walk_group") or row.get("fix_items"))
        if is_live:
            brief = brief.rstrip("\n") + "\n\n" + M.game_brief(row["game"])
        book, key = s.setdefault("fixers", {}), row.get("fix_key") or item
    else:
        key, book = row["steward_key"], s.setdefault("steward", {})
        if retry.get("item") and retry.get("never_started"):
            item, ok, text = retry["item"], True, "retrying %s on %s after hand-back" % (retry["item"], prov)
            row["filed_item"] = item
            filed = True
        elif retry.get("item") and retry.get("filed", str(retry.get("failed") or "").startswith("filed ")):
            item = retry["item"]
            row["filed_item"] = item
            ok, text = (do_publish or MD.publish_filed)(item)
            text = "retry %d of %s, filed earlier; %s" % (tries, item, text)
            filed = True
        else:
            item = item_name(row, known)
            title = "%s: maturation steward run, %s at %s (launched by the Dispatch step)" % (
                mod, row.get("steward_kind"), row.get("stage"))
            why = "delegated: maturation_autonomy.py; %s; measured %s" % (str(row.get("why")), MD.pac(now))
            spec = advance_checks(row)
            fkw = {}
            if spec:
                fkw["spec"] = spec
            if MD._takes(do_file, "provider"):
                fkw["provider"] = prov
            ok, text = (do_file(item, title, why, **fkw) if item else (False, "no free item name"))
            filed = ok
        if filed:
            row["filed_item"] = item
        brief = (steward_brief(root, mod, row).replace("%(item)s", str(item)).replace("%(cap)s", "0") if ok else "")
    led = None
    if ok:
        brief = card_brief(item, brief)
        if MD.pilot_ledger(root, mod):
            led = MD.ledger_open(root, mod, row["aut"], brief, stage=row.get("stage"), now=now, remote=True, fx=fx)
            brief = led["brief"]
    res = None
    if ok:
        if "whole_send" in fx:
            do_send = fx["whole_send"]
        else:
            import whole_jobs as WJ
            do_send = WJ.send
        try:
            skw = {}
            if row.get("game"):
                skw.update(model=row.get("model"), host=row.get("host"), game=row.get("game"), wake_on_end=True)
            res = MD.send_mod_build(do_send, item, prov, brief, mod, **skw)
        except Exception as exc:  # noqa: BLE001 - treat send error as refusal, never fall back to Claude
            res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
    sent_ok = ok and isinstance(res, dict) and res.get("decision") == "queued"
    unit = res.get("unit") if sent_ok else None
    if led:
        try:
            led_unit = (unit or ("whole-job:" + str(item))) if sent_ok else None
            text = "%s; %s" % (text, MD.ledger_after(root, st, mod, led, led_unit, item, now, fx=fx))
        except Exception as e:  # noqa: BLE001
            text = "%s; ledger step after the launch FAILED (%s: %s)" % (text, type(e).__name__, e)
    if sent_ok:
        entry = {"item": item, "unit": unit, "at": now, "cap_tokens": 0, "failed": None,
                 "tries": max(1, tries), "filed": filed, "tried": None, "provider": prov, "whole_job": True,
                 "host": res.get("host"), "attempt": res.get("attempt")}
        book[key] = entry
        if row["aut"] == "fixer":
            for i in row.get("fix_items") or []:
                if i and i != key:
                    book[i] = dict(entry)
        if row["aut"] == "steward" and row.get("steward_kind") in ("exit_not_met", "exit_met", "builder_stalled"):
            s["road_back"] = open_road_back(root, row, item, now)
        row.update(decision="launched", unit=unit, item=item, provider=prov,
                   why="%s; %s" % (text, res.get("why") or "queued"))
        known.add(item) if isinstance(known, set) else None
        return
    rwhy = (res.get("why") if isinstance(res, dict) else None) or text or "whole-job send refused"
    full = "%s; %s" % (text, rwhy) if rwhy != text else text
    if MD._is_missing_provider(res, rwhy):
        stop_why = ("steward provider %s has no room and no sign-in on any permitted host (%s); "
                    "not falling back to Claude" % (prov, rwhy))
        row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                "key": "nosignin|%s|%s|%s" % (row["aut"], mod, prov), "why": stop_why}
        row.update(decision="provider_unavailable", why=stop_why, need="%s: %s" % (mod, stop_why))
        return
    entry = {"item": item, "unit": None, "at": now, "cap_tokens": 0, "failed": full, "tries": max(1, tries),
             "filed": filed, "tried": None, "provider": prov, "whole_job": True}
    if cfg.get("_code"):
        entry["code"] = cfg["_code"]
    book[key] = entry
    if row["aut"] == "fixer":
        for i in row.get("fix_items") or []:
            if i and i != key:
                book[i] = dict(entry)
    if transient(full) and tries_left(cfg, row["mod"], max(1, tries)):
        row.update(decision="launch_retry", why="the %s %s whole-job send hit a transient fault (try %d of %d), the "
                   "next tick tries it again: %s" % (row["aut"], prov, max(1, tries), tries_most(cfg, row["mod"]), rwhy))
    else:
        stop_why = "%s whole-job send on %s refused (%s); not falling back to Claude" % (prov, item, rwhy)
        row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                "key": "refused|%s|%s|%s" % (row["aut"], mod, item), "why": stop_why}
        row.update(decision="launch_failed", why=stop_why, need="%s: %s" % (mod, stop_why))


def _hand_route(item, model, env, host=None):
    """-> the work router's answer to a launch of `item` (detached_helper.route_hand_launch, the launcher's own call): None
    when the router does not bind, else {"ok", "why"|"route"}. host: where the run would start (None: here)."""
    import detached_helper as DH
    args = argparse.Namespace(item=item, host=host, resume=None, model=model, effort=None, despite_off=None,
                              ordered_fix=None, despite_load=None, by_program="maturation")
    return DH.route_hand_launch(args, dict(env), model_stated=True)


def live_fixer_elsewhere(cfg, mod, item, row, fx, do_launch, model, env):
    """-> (placing, why). A live fixer (its items need a game) that is not a Test Pilot sitting starts on a free
    SteveDesktop game when Archmagi cannot take it: the work router refuses it a Claude slot (a wait), or no game of
    Archmagi is free. placing: {"host", "game", "letter"}, or None (the fixer starts where it did: Archmagi keeps it).
    Item RIMMANDRAKE_FIND_OUT_WHETHER_A_LIVE_FIXER_MUST_STAY_ON (2026-12-13: Pyrelands' fixer read launch_wait 315 min on
    "pinned machine Archmagi is closed: no free Claude slots" while SteveDesktop had 3 free slots and a free game).
    Page: design/specs/2026-11-29-stage-host/boundary.md, "A live fixer on a SteveDesktop game". Could not look is never
    "free": a reading that fails keeps the fixer on Archmagi, and the why says so."""
    import maturation_dispatch as MD
    import game_names as GN
    if row.get("pilot"):
        return None, "Archmagi keeps it: it is a Test Pilot sitting"
    if not MD._takes(do_launch, "host"):
        return None, "Archmagi keeps it: the launcher takes no host"
    if not cfg.get("stage_hosts", True):
        return None, "Archmagi keeps it: maturation_dispatch.json stage_hosts is false"
    if (cfg.get("stage_hosts_not_for") or {}).get(mod):
        return None, "Archmagi keeps it: %s is not for a host: %s" % (mod, cfg["stage_hosts_not_for"][mod])
    route = fx.get("hand_route")
    if route is None:
        import test_process
        if test_process.under_test():
            return None, "Archmagi keeps it: a test process reads no router (give fx hand_route)"
        route = _hand_route
    purpose = "%s live fix %s" % (mod, item)
    try:
        arch = route(item, model, env, None)
        if not isinstance(arch, dict):
            return None, "Archmagi keeps it: no router reading for Archmagi"
        slot_wait = not arch.get("ok") and wait_refusal(arch.get("why"))
        if not arch.get("ok") and not slot_wait:
            return None, "Archmagi keeps it: its refusal is no wait for room: %s" % str(arch.get("why"))
        arch_game = None
        if not slot_wait:
            arch_game, arch_whys = MD.pick_game(cfg, fx.get("bridge"), purpose)
            if arch_game:
                return None, "Archmagi keeps it: it has a Claude slot and %s is free" % GN.show(arch_game)
        cause = str(arch.get("why")) if slot_wait else "no game of Archmagi is free (%s)" % "; ".join(arch_whys)
        switched = {g: w for g, w in ((g, MD.host_switch_refusal(g)) for g in MD.host_games(cfg)) if w}
        games = [g for g in MD.host_games(cfg) if g not in switched]
        game, whys = (MD.pick_game(dict(cfg, game_instances=games), fx.get("bridge"), purpose, only=switched)
                      if games else (None, ["no SteveDesktop game is named in host_games"] if not switched else
                                     ["%s: %s" % (GN.show(g), w) for g, w in switched.items()]))
        if not game:
            return None, "Archmagi keeps it (%s); no SteveDesktop game is free: %s" % (cause, "; ".join(whys))
        far = GN.elsewhere(game)
        steve = route(item, model, dict(env, RM_GAME_INSTANCE=far[1]), far[0])
        if not isinstance(steve, dict):
            return None, "Archmagi keeps it (%s); no router reading for SteveDesktop" % cause
        if not steve.get("ok"):
            return None, "Archmagi keeps it (%s); SteveDesktop refused it: %s" % (cause, str(steve.get("why")))
    except Exception as e:      # noqa: BLE001  could not look: the fixer starts where it did, and the row says why
        return None, "Archmagi keeps it: the placement reading failed (%s: %s)" % (type(e).__name__, e)
    return ({"host": far[0], "game": game, "letter": far[1]},
            "Archmagi cannot take it (%s); %s is free on SteveDesktop" % (cause, GN.show(game)))


def steve_fixer_brief(brief, mod, item, game):
    """-> the live fixer's brief with the section that names its SteveDesktop game and the repair its run makes first."""
    far = M._far_game(game)
    return (brief.rstrip("\n") + "\n\n" + M.game_brief(game) + "\n" +
            "This run starts on SteveDesktop, not Archmagi: %s is a game of this machine. A C# build here is `python3 "
            "src/RimMandrake/Utils/winbuild.py <Mod>` (the net472 mods build here; there is no .NET 10 SDK, so the "
            "companion DLL comes from the lane's staged copy), and VFE Factory and def dump captures are not here.\n"
            "- **Before your first live act**, run `python3 src/RimMandrake/rimflow/maturation.py game-repair %s --game %s "
            "--kind visit --purpose \"%s live fix %s\"`. It reads, deploys and reads again %s's copy of each repo mod of "
            "the small list and its companion. Its last line is the verdict: on `\"state\": \"ok\"` go on; on any other, "
            "do the fix offline, record the in-game check UNRUN with its command, and end.\n" % (
                M._gn(game), mod, M._gn(game), mod, item, M._gn(game))) if far else brief


def _execute_one(root, cfg, st, row, now, do_file, do_launch, known, do_publish=None, fx=None):
    if row.get("whole_job"):
        return _execute_whole_one(root, cfg, st, row, now, do_file, known, do_publish, fx=fx)
    import maturation_dispatch as MD
    mod, s = row["mod"], st["mods"][row["mod"]]
    live = False
    import mod_model as MM
    import role_models as RM
    model = RM.cfg_model(MM.for_mod(cfg, mod), "steward_model")     # a pinned mod's steward and fixer: its pin
    retry = row.get("retry_of") or {}
    tries, filed = int(retry.get("tries") or 0) + 1, False
    if row["aut"] == "fixer":
        item, ok, text = row["fix_item"], True, "road-back item filed by the steward"
        # one fixer takes every item of an in-game road back (fix_items; owner, 2026-12-05): it is given the game when
        # any of them needs it (RIMMANDRAKE_LET_HOLDER_TAKE_BRIDGE_ALL_ITEMS_NEED_GAME), for every mod, pilot or not:
        # the offline brief bars live tests, so on a game-up item it can only set the item down
        # (RIMMANDRAKE_FIX_LAUNCHER_SENDS_GAME_UP_ITEM_TO_OFFLINE_BRIEF: DirectSun, no pilot ledger, 2026-12-16 20:34Z)
        grp = [i for i in row.get("fix_items") or [] if i] or [item]
        needs = M.ledger_needs(root, grp) if (row.get("fix_for") != "blocked"
                                              and M.game_takeable(row.get("stage"))) else {}
        live = any(live_only([{"needs": needs.get(i)}]) for i in grp) if needs else False
        brief = fixer_brief(item, mod, row["cap"], row.get("fix_for"), live=live, walk_result=row.get("walk_result"),
                            group=row.get("walk_group") or row.get("fix_items"))
        if row.get("pilot"):        # the Test Pilot step (_pilot_step): an rm-testpilot sitting on the pilot model
            brief, model = pilot_brief(root, item, mod, row.get("why")), pilot_run_model(root, model)
        book = s.setdefault("fixers", {})
        key = row.get("fix_key") or item
    else:
        key, book = row["steward_key"], s.setdefault("steward", {})
        if retry.get("item") and retry.get("filed", str(retry.get("failed") or "").startswith("filed ")):
            # the last try filed its item and the launch never started: publish again, launch the same item
            item = retry["item"]
            row["filed_item"] = item        # before the republish: a raise there keeps the filing
            ok, text = (do_publish or MD.publish_filed)(item)
            text = "retry %d of %s, filed earlier; %s" % (tries, item, text)
        else:
            item = item_name(row, known)
            title = "%s: maturation steward run, %s at %s (launched by the Dispatch step)" % (
                mod, row.get("steward_kind"), row.get("stage"))
            why = "delegated: maturation_autonomy.py; %s; measured %s" % (str(row.get("why")), MD.pac(now))
            spec = advance_checks(row)      # the launch re-reads the gate first (GATE_FIRST)
            ok, text = (do_file(item, title, why, **({"spec": spec} if spec else {})) if item else
                        (False, "no free item name"))
        # an established filing is never undone by a failed republish, and the row carries the filed item so a raise
        # below books it (RIMMANDRAKE_KEEP_FILED_STEWARD_ITEM_ACROSS_LAUNCH_FAILURES)
        filed = ok or bool(retry.get("item") and retry.get("item") == item and retry.get("filed"))
        if filed:
            row["filed_item"] = item
        brief = (steward_brief(root, mod, row).replace("%(item)s", str(item)).replace("%(cap)s", str(row["cap"]))
                 if ok else "")
    if not row.get("pilot"):        # a Fable fixer or steward may start subagents; the Test Pilot sits alone
        brief = MM.with_fanout(brief, model)
    unit, led, full = None, None, None
    # a steward, and a fixer whose items need no game, may start on a host while Archmagi is at its load line
    # (stage_host; design/specs/2026-11-29-stage-host/boundary.md); a Test Pilot sitting stays here, and a live fixer
    # starts on a SteveDesktop game only when Archmagi cannot take it (live_fixer_elsewhere)
    # the game the launcher pins from the item's name (detached_helper.run_game) places the run with that game: placed
    # elsewhere, the router refused it, "pinned game ArchBig runs on Archmagi, not pinned machine SteveDesktop"
    # (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_ELEVEN)
    # one answer to "this fixer runs on a game": `_gate` (fixer_needs_game) and the launcher's pin from the item's name
    # treat every fixer on a game-up item as a run on a game. Pyrelands (no pilot ledger) read "Archmagi keeps it: it
    # drives a" and was never offered a SteveDesktop game, and a non-IN_GAME_VISIT game-up fixer on a non-pilot mod at
    # Archmagi's load line went through offline placed_kw without RM_GAME_INSTANCE, steve_fixer_brief, or
    # game-lock/router checks.
    on_game = row.get("pilot") or live or (row.get("aut") == "fixer" and fixer_needs_game(root, row, fx))
    hkw = MD.placed_kw(cfg, mod, {}, row, fx or {}, do_launch, game=MD.DH.run_game(item, {})) if ok and not on_game else {}
    steve_env = {}
    if not hkw and ok and on_game:
        # a live fixer starts on a free SteveDesktop game when Archmagi cannot take it (the work router's wait for a
        # Claude slot, or no free game); a Test Pilot sitting never does (RIMMANDRAKE_FIND_OUT_WHETHER_A_LIVE_FIXER_MUST_STAY_ON)
        placing, row["host_why"] = live_fixer_elsewhere(
            cfg, mod, item, row, fx or {}, do_launch, model,
            dict(RM_CONTROL_MOD=mod, RM_CONTROL_ROLE="fixer", **({"RM_CONTROL_STAGE": row["stage"]} if row.get("stage") else {})))
        if placing:
            hkw = {"host": placing["host"]}
            steve_env = {"RM_GAME_INSTANCE": placing["letter"]}
            row.update(host=placing["host"], game=placing["game"])
            brief = steve_fixer_brief(brief, mod, item, placing["game"])
    if ok and MD.pilot_ledger(root, mod):       # a pilot mod's run starts from its ledger packet (modledger.launch)
        led = MD.ledger_open(root, mod, row["aut"], brief, stage=row.get("stage"), now=now,
                             **({"remote": True} if hkw.get("host") else {}))
        brief = led["brief"]
    if ok:
        cenv = dict(led["env"] if led else {}, RM_CONTROL_MOD=mod,
                    RM_CONTROL_ROLE=row["aut"],
                    **({"RM_CONTROL_STAGE": row["stage"]} if row.get("stage") else {}))
        if row.get("pilot") and row["aut"] == "fixer":
            cenv = pilot_env(cenv)
        cenv = dict(cenv, **steve_env)
        lkw = dict(hkw)
        if on_game and not hkw and MD._takes(do_launch, "host"):
            # Archmagi keeps a run on a game: it starts here, where its game is. With no pin, the work router read it
            # as offline work (no game in its item name or env) and started it on SteveDesktop with no game
            # (RIMMANDRAKE_FIX_LAUNCHER_SENDS_GAME_UP_ITEM_TO_OFFLINE_BRIEF)
            lkw["host"] = "local"
        rc, text2, unit = MD.booked_host(hkw, do_launch(item, brief, model, row["cap"], cfg.get("seat", "BENCH"),
                                                       env=cenv, **lkw))
        ok = rc == 0 and bool(unit)
        # the failure record and the transient test read the whole output; the row's why shows its first line
        # (RIMMANDRAKE_READ_WHOLE_LAUNCH_OUTPUT_FOR_TRANSIENT_FAULTS)
        full = "%s; %s" % (text, " | ".join(ln for ln in (text2 or "").splitlines() if ln.strip()) if text2 else rc)
        text = "%s; %s" % (text, (text2 or "").splitlines()[0] if text2 else rc)
    if led:
        try:
            text = "%s; %s" % (text, MD.ledger_after(root, st, mod, led, unit if ok else None, item, now))
        except Exception as e:  # noqa: BLE001  a started run is still started: its unit is booked, the fault is said
            # (RIMMANDRAKE_KEEP_LAUNCHED_UNIT_WHEN_LEDGER_AFTER_FAILS)
            text = "%s; ledger step after the launch FAILED (%s: %s)" % (text, type(e).__name__, e)
    full = full or text     # no launch was tried: the filing's own text
    wait = not ok and wait_refusal(full)
    if wait:        # a wait spends no try: the entry keeps the tries before it
        tries = int(retry.get("tries") or 0)
    book[key] = {"item": item, "unit": unit, "at": now, "cap_tokens": row.get("cap"), "failed": None if ok else full,
                 "tries": tries, "filed": filed, "tried": None if ok else MD.tried_unit(full)}
    if wait:
        book[key]["wait"] = True
    if not ok and cfg.get("_code"):
        book[key]["code"] = cfg["_code"]
    if row["aut"] == "fixer":       # each item the one run takes is booked to it (its retry and its live wait)
        for i in row.get("fix_items") or []:
            if i and i != key:
                book[i] = dict(book[key])
    if ok and row["aut"] == "steward" and row.get("steward_kind") in ("exit_not_met", "exit_met", "builder_stalled"):
        s["road_back"] = open_road_back(root, row, item, now)
    if ok:
        row.update(decision="launched", unit=unit, item=item, why=text)
        known.add(item) if isinstance(known, set) else None
    elif wait:
        row.update(decision="launch_wait", why=("the %s filing was refused for the tick's own item name (a namer "
                   "defect: no fault, no try spent); the next tick names it again: %s" if name_refusal(full) else
                   "the %s launch waits on a cause that ends by itself (no fault, no try spent); the next tick tries it "
                   "again: %s") % (row["aut"], text))
        if row.get("host_why"):     # a waiting live fixer says whether a SteveDesktop game was tried, and why not
            row["why"] += "; placement: %s" % row["host_why"]
    elif transient(full) and tries_left(cfg, row["mod"], tries):
        row.update(decision="launch_retry", why="the %s launch failed on a transient fault (try %d of %d), the next "
                   "tick tries it again: %s" % (row["aut"], tries, tries_most(cfg, row["mod"]), text))
    else:
        row.update(decision="launch_failed", why=text)


def conductor_log():
    p = os.environ.get("RM_CONDUCTOR_LOG")
    if p:
        return p
    import doorbell
    return os.path.join(os.path.dirname(doorbell.state_dir()), "conductor", "log.md")


def post_cards(rows, st, now, fx=None):
    """Write each OWNER row's card text in the Conductor log once per (mod, card)."""
    import maturation_dispatch as MD
    fx = fx or {}
    write = fx.get("card", None)
    posted = st.setdefault("owner_cards", {})
    out = []
    for row in rows:
        if row.get("klass") != "owner" or not row.get("card"):
            continue
        key = "%s|%s" % (row["mod"], _h(row["card"]))
        if key in posted:
            continue
        text = ("\n## %s Maturation Pipeline: a stop that is his (%s)\n\nCard, ready to ask (question-card skill): %s\n"
                % (MD.pac(now), row["mod"], row["card"]))
        try:
            import handoff_record as HR
            rec, _ = HR.shadow_write({"writer": "maturation_dispatch", "ticket": "none", "about": "mod:" + row["mod"],
                                      "kind": "a stop that is his: card for the owner", "outcome": "info",
                                      "reason": "-", "evidence": "mod:" + row["mod"],
                                      "text": "Maturation Pipeline: a stop that is his (%s)" % row["mod"]}, now=now)
            if not HR.old_line_owed(rec):
                pass                  # the record carries it (design.md §7 step 3)
            elif write:
                write(text)
            else:
                with open(conductor_log(), "a", encoding="utf-8") as f:
                    f.write(text)
            posted[key] = now
            out.append(row["mod"])
        except OSError as e:
            row["card_error"] = str(e)
    return out


def annotate(rd, rows):
    """Add the classes to the dispatch reading: per mod klass/status/for_min/paused_min, and the paused, owner and
    stalled lists ops_watch counts (maturation.paused, past its paused_min line; maturation.stalled)."""
    for r in rows:
        m = rd["mods"].setdefault(r["mod"], {})
        for k in ("klass", "status", "for_min", "paused_min", "waits_on", "queue", "unit", "item"):
            if r.get(k) is not None:
                m[k] = r.get(k)
        m["decision"], m["why"] = r.get("decision"), r.get("why")
    # under the pipeline's pause nothing is counted paused or stalled (a planned stop raises no alarm); a mod's own
    # stop stays on its status line and is counted again the tick the pause ends
    rd["paused"] = ["%s: %s" % (r["mod"], r.get("status")) for r in rows if r.get("klass") == "paused"
                    and not r.get("pipeline_paused")]
    rd["owner"] = ["%s: %s" % (r["mod"], r.get("card") or r.get("why")) for r in rows if r.get("klass") == "owner"]
    rd["stalled"] = [r["mod"] for r in rows if r.get("stalled") and not r.get("pipeline_paused")]
    return rd
