#!/usr/bin/env python3
"""maturation_dispatch.py: the Dispatch step of the Maturation Pipeline. It launches capped offline builders for the
advancing mods that stand at the offline build with build work owed, and nothing else. No model, no tokens of its own.

Item RIMMANDRAKE_WIRE_DISPATCH_TO_LAUNCH_BUILDERS_MODS_SAT_IDLE. The owner, 2026-11-14 ~9 PM PST, at the keyboard: "So can
we wire up Operations/Dispatch such that they do advance on these offline builders? This was pretty inefficient and
pointlessly it seems, if I'm reading correctly. As long as we don't have automated loops rejecting/cycling things, we
can't get into too much trouble." (Measured that evening: all four advancing mods sat at Stage 3 for 6 to 9 hours with
no builder on them, because every launch was a Conductor hand step.)

    python3 src/RimMandrake/rimflow/maturation_dispatch.py tick [--apply] [--page]
            one pass: decide per mod, launch (only with --apply), write the reading. MATURATION_NOW is built by its own
            unit, rm-maturation-page.timer, never inside the tick's cgroup; --page also builds it here, by hand
    python3 src/RimMandrake/rimflow/maturation_dispatch.py status        the last reading, one line per mod
    python3 src/RimMandrake/rimflow/maturation_dispatch.py clear MOD --why "..."
            the Conductor lifts a stop on MOD (the next tick may launch on it once)
    python3 src/RimMandrake/rimflow/maturation_dispatch.py releases      every release: spend, amount, why, spent or not
    python3 src/RimMandrake/rimflow/maturation_dispatch.py release MOD --stage STAGE --read-tokens X --tokens R --why "..."
            the Conductor releases MOD past the ceiling at STAGE by R weighted tokens, having read X spent there: one more
            launch, then the mod pauses at the next ceiling (item RIMMANDRAKE_RELEASE_STAGE_CEILING_PER_MOD_ONLY_GLOBAL_KNOB)
    python3 src/RimMandrake/rimflow/maturation_dispatch.py pause [MOD] --why "..." [--until +2h|HH:MM|--until-release]
            [--stop-live]      the pipeline's pause (pipeline_pause.py): nothing in the launch-path census starts on
            MOD (default: anything) from the next tick; live runs finish unless --stop-live; a planned stop, no alarm
    python3 src/RimMandrake/rimflow/maturation_dispatch.py resume [MOD] --why "..."
    python3 src/RimMandrake/rimflow/maturation_dispatch.py next [--within 30m]
            UP NEXT: what WILL start if nobody acts, by this tick's own code in its dry pass on a moving clock
            (item RIMMANDRAKE_ADD_PAUSE_ALL_AND_UP_NEXT_HOLD_LEAKED; the same verbs: `rimflow pipeline pause|resume|next`)

Runs on rm-maturation-dispatch.timer (every 60 s, from the dispatch clone); its own timer, not the Dispatcher's tick,
so a slow ledger read never cuts a Dispatcher beat. Settings: maturation_dispatch.json beside this file.

Per mod on the advancing list, in order, one decision:
  not_offline   the mod's record is at none of the offline build, the blind challenge and in-game acceptance (no record,
                the Designer, any later stage): nothing here; the Designer stays his
  live          a detached run is live on the mod (maturation_now maps runs to mods by item id): nothing; the run is
                watched, and its refused count when first seen is kept
  stopped       the last run on the mod ended and the count of refused bars did NOT fall, or the mod's tokens at the
                stage passed stage_ceiling_tokens, or a launch failed (one that never started on a transient fault is
                launch_retry instead, the same item, up to launch_tries): nothing, and one "Needs Conductor" line. It stays
                stopped while the refused set is the one it stopped on (never a second automatic try at the same
                refusals); `clear` or a change to the refused set by someone else lifts it
  held | blocked a Conductor hold or another non-build refusal (a version mismatch): nothing
  hand_step     only hand steps are left (a steward confirmation): a "Needs Conductor" line
  ready         every exit test passes: the program completes the Offline build card (autocard) and moves the record on;
                a live builder run is not ended and goes on to the next open card
  blind         the run records or the test table cannot be read: nothing (never launch on a blind reading)
  no_cap        the settings have no positive cap_tokens: nothing launches anywhere
  slots_unknown an advancing mod's live runs cannot be read: no launch anywhere (an unknown occupancy is never 0)
  ceiling       blind or in-game: the stage's tokens plus the run's cap pass stage_ceiling_tokens (the cap is reserved)
                and no unspent release fits (below). In-game, with a check owed and a game free (the visit's driver or a
                share), the applied tick writes ONE RAISE FIRST line per ceiling to the Conductor log, with the release
                command (raise_ceilings; RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE)
Ceiling releases (item RIMMANDRAKE_RELEASE_STAGE_CEILING_PER_MOD_ONLY_GLOBAL_KNOB; the owner by card 2026-11-15: the
Conductor may release a stopped mod without asking, each release in his daily digest with the spend). `release` appends
one record to <state dir>/releases.jsonl: mod, stage, who (--by, else the seat), the spend read, the tokens released (weighted_v2),
why. At that mod and stage a record lets ONE launch past the ceiling when the spend it read is still the spend (within
READ_SLACK) and the spend plus the run's cap fits the ceiling plus the release; the launch spends it (state
releases_used), so the next tick pauses at the ceiling again. Another mod's or stage's record, a spent one, a stale read
or a malformed line releases nothing; every ceiling pause names the release command that would lift it.
delegated_digest.py reads the same file (source "release": mod, stage and who; its page is token-blind, so the tokens
and the why are listed by `releases`, not printed there).
The Conductor's hand judgements of 2026-11-13 to 11-15, applied by the tick (census:
design/RimMandrake/pipeline_interventions_census_2026-11-15.md; selftest_maturation_hands.py):
  no stop       a run first seen with 0 refused bars had no build work to resolve and is never judged as a builder; a stop
                written on an empty refused set lifts itself (RIMMANDRAKE_SKIP_BUILDER_STOP_ON_ZERO_REFUSED_BARS); nor is
                a run the tick did not launch as a builder (no launches or pilot_launches entry: a hand design run, an
                exam retake), and a stop written on one lifts itself
                (RIMMANDRAKE_SPARE_HAND_RUNS_FROM_BUILDER_STOP_REWORD_RAN)
  code retry    a launch that failed on a defect (not a transient fault) records the pipeline code it failed on
                (pipeline_code: the git tree of src/RimMandrake/rimflow at this clone's HEAD) and is tried again once
                that code changes, within launch_tries: at Stage 3 the stop lifts, a blind, in-game, steward or fixer
                entry is retriable (RIMMANDRAKE_RETRY_FAILED_LAUNCH_ONCE_CODE_CHANGES)
  refund        a blind or in-game run KILLED from outside keeps its tokens charged to the stage; when those tokens
                alone hold its own retry at the ceiling, the tick gives back what is missing, once per killed run, never
                while the stage reads DIVERGING, as a release record marked auto (by RUNNER, a delegated call the daily
                digest reads). Every other release stays the Conductor's (RIMMANDRAKE_REFUND_KILLED_RUN_DOLLARS_AT_THE_CEILING)
  slow chores   every 30 min: `detached_helper.py backfill-cost --apply`, and finish and return a run on an advancing mod
                dead 10 min with its finish never run (RIMMANDRAKE_SWEEP_RUN_DOLLARS_AND_DEAD_RUNS_ON_TICK)
  hand acts     maturation_hands.observe records every hand act on the pipeline; the reading's hand_acts block counts
                the ones with no follow-up, and one open a day is a Needs Conductor line and the alarm
                OPS_MATURATION_HAND_ACT_UNFOLDED (RIMMANDRAKE_RECORD_HAND_ACTS_TICK_ONLY_SAW_ITS_OWN)
  pilot hands   the Conductor's `pilot-launch` acts of 2026-11-15/16, applied by the tick
                (RIMMANDRAKE_DISPATCH_PILOT_HOLDER_RUN_ITSELF_HAND_LAUNCHED_TWICE; selftest_dispatch_pilot_holder.py): a
                Conductor decision on the move that opened blind cycle N launches cycle N past the visit's automatic
                count (cycle_decision); a pilot whose road-back fixers are spent gets ONE holder run on all its open
                road-back items, another only once that set shrank (pilot_holders); red deciders with no open item at
                the certificate get an item each and one builder (cert_red_decide, never twice at the same reds); a
                certificate refusing only stale stamps gets one zero-token `certificate --run` unit per build key, never a
                builder and never a loop (cert_rerun_decide; RIMMANDRAKE_RERUN_STALE_CERTIFICATE_STAMPS_NOBODY_OWNS_IT); a
                blind judge on a pilot writes JUDGE.<run>, starts with no packet and never in the holder's session,
                and is sealed at its end (judge_open, end_judge_run; `judge-verify MOD` is its verification list);
                the ledger part of a launch fits packet_budget_tokens or is refused (modledger.launch)
  test pilot    a live road-back item at Stage 6 with Relentless's count (run_rules.json pilot_after_live_fails)
                of LEFT OPEN endings since its last sitting gets an rm-testpilot sitting on the pilot model as its next
                run, booked in fixers as ITEM|pilot|<tsn> (maturation_autonomy._pilot_step;
                RIMMANDRAKE_ROUTE_SPENT_LIVE_FIXER_PILOT_BY_HAND: both Explosive Knockback sittings were launched by hand)
  slots_full    max_live live runs on advancing mods already (the Conductor's included)
  waiting       the mod is after the count of mods at once (mod_pipeline.mods_at_once; count_gate): WAITING with its
                place in line, a control parameter and never a stop (design/specs/2026-12-15-temporary-stop/boundary.md)
  account_hold  the Dispatcher's account pick holds role launches (its rule's `hold` list): nothing
  launch        spawn a ledger item under this one (seat RUNNER, as ops_watch files), publish the shard, `maturation.py launch` it (opus, the cap)
At the blind challenge (item RIMMANDRAKE_BUILD_BLIND_CHALLENGE_LAUNCHER_FOUR_MODS_PARKED), per advancing mod, one of:
  launch        cycle N (the record's cycles.total) is owed (no cycle_N folder), nothing live or just ended, no blind run
                since it opened, and an automatic cycle of this visit left: one judge (opus, blind_cap_tokens), item
                RIMMANDRAKE_JUDGE_<MOD>_BLIND_CYCLE_<N>_TESTS_FIRST spawned the same way as a build item
  live | settling   a run is live on it, or one ended under settle_s ago: nothing
  exit_met | exit_not_met | cycle_unfinished   cycle N is recorded (maturation.read_exit): a Needs Conductor line each;
                the steward confirms or opens the next cycle by hand, never the program
  stopped | auto_spent | hand_run_seen   the visit's automatic cycle ended with no record or failed to launch, or was
                already spent (blind_auto_cycles_per_visit), or a hand-launched blind run worked on the cycle and wrote
                nothing: a Needs Conductor line, never a second automatic cycle
  launch_retry  the launch never started on a transient fault (a git lock, its item not yet on origin/main): not the
                visit's cycle; the next tick publishes the filed item again and launches it, up to launch_tries (3),
                then stopped naming the count (RIMMANDRAKE_RETRY_JUDGE_LAUNCH_GIT_LOCK_SPENT_THE_CYCLE; in-game alike).
                A run KILLED from outside before it wrote its result (an account switch SIGTERMs every Claude process:
                detached_helper.killed) is the same: not the cycle. The tick first finishes it (its finish never ran)
                and starts its return, waits for the clone to come back, then relaunches the same item, within the same
                launch_tries; its tokens stay charged to the stage (RIMMANDRAKE_RETRY_RUN_KILLED_BY_ACCOUNT_SWITCH_CYCLE_KEPT)
  held | blocked | blind_off | no_cap | account_hold | slots_full   as for the offline build
At in-game acceptance (item RIMMANDRAKE_BUILD_IN_GAME_STAGE_LAUNCHER_PYRELANDS_ARRIVED_FIRST), per advancing mod, one of:
  launch        visit N (the moves into in_game) is owed (no visit_N folder), nothing live or just ended on it, no
                in-game run since it opened, no automatic run yet this visit, no in-game run live on ANY mod (one
                live-game driver per game, across all mods), and a game is free: one live driver
                (opus, ingame_cap_tokens), item RIMMANDRAKE_DRIVE_<MOD>_IN_GAME_ACCEPTANCE_VISIT_<N> (needs game-up)
  ingame_off    ingame_enabled is false: a Needs Conductor line. It ships false: the timer starts no live run until
                the Conductor has run the first one by hand and set it true
  driver_busy | bridge_held   an in-game run is live on some mod, or the bridge is not takeable (another seat, a live
                driver lock, his OWNER hold): nothing this tick
  exit_met | exit_not_met   visit N is recorded (maturation.read_ingame_exit): a Needs Conductor line
  carry_on -> carried_on | carry_waits | visit_unfinished   visit N's record has no exit block and nothing is live: the
                tick runs its last driver's carry step (left_open_continue.py carry, on the driver's machine); a step
                that answers none or cannot be read is visit_unfinished, a Needs Conductor line
                (design/specs/2026-12-13-tick-carries-stopped-visit-on/boundary.md)
  stopped | auto_spent | hand_run_seen | live | settling | held | blocked | no_cap | account_hold | slots_full
                as for the blind challenge (ingame_auto_runs_per_visit, 1)
The program never judges, rejects or sends a mod back, never takes the bridge or a game, never runs `advance`.

The reading (<RM_DISPATCHER_STATE>/maturation/reading.json, RM_MATURATION_DISPATCH_DIR overrides the folder) carries
idle_owed_max_min: the longest an advancing mod at the offline build has had work owed (build, a hand step, or ready to
advance) with nothing running on it. ops_watch's maturation family reads it; OPS_MATURATION_IDLE_ADVANCING_MOD is its one
fixed alarm (over 60 min). A mod's idle clock counts only time spent idle-owed at offline_build: it stops and records
benched_at on every tick where the mod is live, launched, settling, queued as a whole job, held, paused, owner-waiting,
planned, rested, or outside offline_build/OWED, and never starts earlier than the latest of its last run's end, its
stage's since, benched_at and last_run.ended_seen.
Selftest: selftest_maturation_dispatch.py (fake launcher, temp tree); selftest_maturation.py --launch for slice 4.
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path

_HERE_GN = os.path.dirname(os.path.abspath(__file__))
if _HERE_GN not in sys.path:
    sys.path.insert(0, _HERE_GN)
import game_names as _GN  # noqa: E402  (the one map: a game's letter -> ArchBig, ArchSmall, Steve1, Steve2)
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import control_settings as CS  # noqa: E402

import maturation as M          # noqa: E402
import judge_certificate as JC  # noqa: E402  the pre-judgement certificate, read before a judge or visit launch
import maturation_now as MN     # noqa: E402
import maturation_read_cache     # noqa: E402
from enomem_read import read_json  # noqa: E402
import maturation_autonomy as AUT   # noqa: E402
import own_cgroup               # noqa: E402  landings outside the tick's memory limit
import detached_helper as DH    # noqa: E402
import modledger                # noqa: E402  the mod ledger: stage runs from its packet; holder sessions (resume_plan)
import pipeline_pause as PP          # noqa: E402  the pipeline's pause: one switch, a file (pause.json in sdir)
import pipeline_control as PC       # noqa: E402  the one control store (`pipe`): counts, limits, switches, queue
import mod_owner_hold as OH          # noqa: E402  the owner's hold: a held mod is never decided (mod_owner_hold.json)
import run_void as RV            # noqa: E402  a VOID run spends no trial (RIMMANDRAKE_VOID_SYSTEM_KILLED_RUNS_NO_TRIAL_SPENT)
import mod_model as MM           # noqa: E402  one mod's builders on a pinned model, caps scaled (`pipe model`)
import role_models as RM         # noqa: E402  each role's model and effort, read from the control store (`pipe model`)
import form_fault as FF          # noqa: E402  a fault of form is repaired where it is found, never counted
import role_launch as RL         # noqa: E402  the one dollar<->weighted-token rate (list_usd_to_weighted)
import report_cards as RC        # noqa: E402  a stage is a report card; the stops reach a live run
import bar_text_repair as BTR    # noqa: E402  a look end that holds only flawed bar texts: one repair run, then a look

UNM = "UNMEASURED"
RELEASE_STAGES = ("offline_build", "blind_challenge", "in_game")
READ_SLACK = 125_000     # weighted tokens: a release read at this spend, give or take, is still a reading of it
#                          (was USD 0.5 at 250,000 per list dollar, role_launch.WT_PER_LIST_USD)
# The owner, 2026-11-16 1:08 PM PST: "Please speak in terms of weighted tokens not money. The money quotes don't
# translate meaningfully." Every line a person reads states spend in weighted tokens, unit weighted_v2 (role_launch
# MODEL_PRICES: each field at its model's list price / the Opus 5.5 input price; the owner, 2026-11-16: "I want you to
# properly weight tokens by the model as well so they are more comparable"). Since 2026-11-26 the ceiling, the caps,
# every run's spend and every release are KEPT in weighted_v2 tokens too (ints;
# RIMMANDRAKE_KEEP_STAGE_CEILING_IN_TOKENS_NOT_LIST_DOLLARS): a run counts its record's weighted_v2 `tokens`, never
# the CLI's cost_usd, which priced Fable 5.2 runs (costBasis "unknown") at Opus rates, half their weight. Dollars meet
# the pipeline at two edges only, each through role_launch: a legacy dollar figure (list_usd_to_weighted) and a cap
# reaching a launch's --budget-usd (weighted_to_list_usd).


def wt(tokens):
    """Weighted tokens -> the words a person reads: '≈17.5M weighted tokens'."""
    n = int(round(tokens))
    return "≈%s weighted tokens" % ("%.1fM" % (n / 1e6) if n >= 1e6 else "%dk" % round(n / 1e3) if n >= 1e3 else n)


_DEFAULT_CFG_PATH = os.path.join(HERE, "maturation_dispatch.json")
CFG_PATH = _DEFAULT_CFG_PATH
ALARM_NAME = "OPS_MATURATION_IDLE_ADVANCING_MOD"
CLONE_ALARM_NAME = "OPS_DISPATCH_CLONE_BEHIND_UNSTICK"     # ops_watch_rules.json: maturation.clone_behind_min > 15
ITEM = "RIMMANDRAKE_WIRE_DISPATCH_TO_LAUNCH_BUILDERS_MODS_SAT_IDLE"
OWED = ("build", "certificate", "hand step", "ready to advance")
NON_IDLE_KLASSES = ("paused", "owner", "planned", "held", "rested")
NON_IDLE_DECISIONS = ("launched", "would_launch", "settling", "whole_job_queued")
ONES = ("ZERO ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE THIRTEEN FOURTEEN FIFTEEN SIXTEEN "
        "SEVENTEEN EIGHTEEN NINETEEN").split()
TENS = "_ _ TWENTY THIRTY FORTY FIFTY SIXTY SEVENTY EIGHTY NINETY".split()


def _load_json_file(path):
    with open(settings_path(path), encoding="utf-8") as f:
        return json.load(f)


def load_cfg(path=None):
    if path is not None and os.path.abspath(os.fspath(path)) != os.path.abspath(_DEFAULT_CFG_PATH):
        return _load_json_file(path)
    with open(settings_path(_DEFAULT_CFG_PATH), encoding="utf-8") as f:
        raw = json.load(f)
    import control as C
    import control_settings as S
    out = S.overlay_step("mod-pipeline-steering", raw)
    out = S.overlay_step("caps-and-limits", out, source="src/RimMandrake/rimflow/maturation_dispatch.json")
    out = RM.overlay_mod_pipeline(out)     # each role's model (builder, in-game driver, steward, judge) from the store
    out["advancing"] = C.advancing_mods()
    return out


BUILD_PROVIDER_SETTING = "mod_pipeline.build_provider"
STEWARD_PROVIDER_SETTING = "mod_pipeline.steward_provider"
BLIND_PROVIDER_SETTING = "mod_pipeline.blind_provider"
IN_GAME_PROVIDER_SETTING = "mod_pipeline.in_game_provider"
LAUNCH_PROVIDERS_SETTING = "router.launch_providers"
AUTO_MAX_LIVE_SETTING = "mod_pipeline.auto_max_live"
AUTO_MAX_LIVE_CEILING_SETTING = "mod_pipeline.auto_max_live_ceiling"
BUILD_PROVIDERS = ("claude", "gemini", "codex")
DEFAULT_BUILD_PROVIDER = "claude"
# Live units that run on the Codex or Gemini/Antigravity account, never on the Claude account
# (RIMMANDRAKE_COUNT_ONLY_CLAUDE_RUNS_AGAINST_MOD_LIVE_CAP).
NON_CLAUDE_UNIT_PREFIXES = ("rm-codex-lane-", "rm-codex-job-", "rm-gemini-job-", "whole-job:")
WHOLE_JOB_FAIL_OUTCOMES = ("error", "hang guard", "stalled", "killed", "void")
# danger=a broken whole-job Stage 3 build fails on every tick in an unattended loop; evidence=ticket
# RIMMANDRAKE_BUILD_TICK_SENDS_MOD_BUILDS_TO_GEMINI_BY_ONE_SETTING; ends no work
# permanently (`maturation_dispatch.py clear <Mod> --why ...` lifts the stop)
PROVIDER_STOP_HEAD = "NEEDS CONDUCTOR (build provider)"


def _read_provider_setting(name, p=None):
    """-> probe_result.Answer of control store provider setting `name`.
    SettingMissing (before migration) is PR.empty(); an unreadable store is PR.could_not_look(cause)."""
    import control_settings as S
    import probe_result as PR
    try:
        return PR.value(S.setting(name, p=p))
    except Exception as exc:  # noqa: BLE001 - SettingMissing is unset; unreadable is COULD NOT LOOK
        if type(exc).__name__ == "SettingMissing":
            return PR.empty()
        return PR.could_not_look("%s: %s" % (type(exc).__name__, exc))


def read_build_provider(p=None):
    """-> probe_result.Answer of mod_pipeline.build_provider from the control store.
    SettingMissing (before migration) is PR.empty(); an unreadable store is PR.could_not_look(cause)."""
    return _read_provider_setting(BUILD_PROVIDER_SETTING, p=p)


def read_steward_provider(p=None):
    """-> probe_result.Answer of mod_pipeline.steward_provider from the control store.
    SettingMissing (before migration) is PR.empty(); an unreadable store is PR.could_not_look(cause)."""
    return _read_provider_setting(STEWARD_PROVIDER_SETTING, p=p)


def read_blind_provider(p=None):
    """-> probe_result.Answer of mod_pipeline.blind_provider from the control store.
    SettingMissing (before migration) is PR.empty(); an unreadable store is PR.could_not_look(cause)."""
    return _read_provider_setting(BLIND_PROVIDER_SETTING, p=p)


def read_in_game_provider(p=None):
    """-> probe_result.Answer of mod_pipeline.in_game_provider from the control store.
    SettingMissing (before migration) is PR.empty(); an unreadable store is PR.could_not_look(cause)."""
    return _read_provider_setting(IN_GAME_PROVIDER_SETTING, p=p)


def read_launch_providers(p=None):
    """-> probe_result.Answer of router.launch_providers from the control store.
    SettingMissing (before migration) is PR.empty(); an unreadable store is PR.could_not_look(cause)."""
    import launch_providers as LP
    return LP.read_launch_providers(p=p)


def read_auto_max_live(p=None):
    """-> probe_result.Answer of mod_pipeline.auto_max_live from the control store.
    SettingMissing (before migration) is PR.empty(); an unreadable store is PR.could_not_look(cause)."""
    return _read_provider_setting(AUTO_MAX_LIVE_SETTING, p=p)


def resolve_effective_max_live(cfg, now, fx=None):
    """Resolve the effective Claude mod live-run cap for this tick without mutating `shipped`.

    Reads mod_live_count.json when mod_pipeline.auto_max_live is enabled and falls back cleanly
    to static cfg['max_live'] when disabled, unmigrated, missing, stale, or COULD NOT LOOK.
    Existing selftest harnesses that pass `fx` without `live_count` stay isolated from live host state.
    """
    import mod_live_count as MLC
    fx = fx or {}
    static_max = int(cfg.get("max_live", 2))
    if "live_count" not in fx and fx and not ("auto_max_live" in fx):
        return {
            "max_live": static_max,
            "source": "static",
            "static_max_live": static_max,
            "auto_enabled": False,
            "reading_age_s": None,
            "why": "fixture tick without live_count seam; using cfg max_live=%d" % static_max,
        }
    if "auto_max_live" in fx:
        raw = fx["auto_max_live"]() if callable(fx["auto_max_live"]) else fx["auto_max_live"]
        auto_enabled = bool(raw)
    else:
        ans = read_auto_max_live()
        auto_enabled = bool(ans.value) if (ans.ok and ans.kind == "value") else False

    if "live_count" in fx:
        rd = fx["live_count"]() if callable(fx["live_count"]) else fx["live_count"]
    else:
        rd = MLC.read_live_count()
    return MLC.effective_max_live(static_max, auto_enabled=auto_enabled, reading=rd, now=now)


def _resolve_provider(raw, mod=None, label="build_provider"):
    if isinstance(raw, dict):
        mod_key = os.path.basename(os.path.normpath(str(mod))) if mod else None
        if mod and mod in raw:
            raw = raw[mod]
        elif mod_key and mod_key in raw:
            raw = raw[mod_key]
        else:
            raw = raw.get("default")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return DEFAULT_BUILD_PROVIDER
    if isinstance(raw, str) and raw.strip().lower() in BUILD_PROVIDERS:
        return raw.strip().lower()
    raise ValueError("unknown %s %r (expected one of %s or null)" % (label, raw, ", ".join(BUILD_PROVIDERS)))


def build_provider(cfg, mod=None):
    """-> 'claude', 'gemini', or 'codex': the Stage 3 offline-build provider for `mod` from `cfg`
    (key 'build_provider', populated from control store setting mod_pipeline.build_provider). Unset or None is
    'claude'. Accepts either a single provider word or a {mod/default: provider} map."""
    return _resolve_provider((cfg or {}).get("build_provider"), mod=mod, label="build_provider")


def steward_provider(cfg, mod=None):
    """-> 'claude', 'gemini', or 'codex': the provider for steward, route-back, form-repair, fault-repair,
    offline fixer, and non-resuming offline holder runs for `mod` from `cfg` (key 'steward_provider', populated
    from control store setting mod_pipeline.steward_provider). Unset or None is 'claude'. Accepts either a single
    provider word or a {mod/default: provider} map."""
    return _resolve_provider((cfg or {}).get("steward_provider"), mod=mod, label="steward_provider")


def blind_provider(cfg, mod=None):
    """-> 'claude', 'gemini', or 'codex': the provider for Stages 4 and 5 blind challenge cycles for `mod` from `cfg`
    (key 'blind_provider', populated from control store setting mod_pipeline.blind_provider). Unset or None is
    'claude'. Accepts either a single provider word or a {mod/default: provider} map."""
    return _resolve_provider((cfg or {}).get("blind_provider"), mod=mod, label="blind_provider")


def in_game_provider(cfg, mod=None):
    """-> 'claude', 'gemini', or 'codex': the provider for Stage 6 in-game visits, shares, and live fixers/holders for
    `mod` from `cfg` (key 'in_game_provider', populated from control store setting mod_pipeline.in_game_provider).
    Unset or None is 'claude'. Accepts either a single provider word or a {mod/default: provider} map."""
    return _resolve_provider((cfg or {}).get("in_game_provider"), mod=mod, label="in_game_provider")


def kind_provider(cfg, kind, mod=None):
    """-> 'claude', 'gemini', or 'codex' for canonical launch kind `kind` (launch_providers.resolve:
    router.launch_providers[kind] > stage provider setting > 'claude')."""
    import launch_providers as LP
    return LP.resolve(kind, cfg=cfg, mod=mod)


def _check_agy_bridge_route(cfg, mod, prov, now, fx=None, *, kind="in_game"):
    """Gate an Archmagi bridge/in-game whole-job launch on provider capability, Archmagi sign-in, Archmagi machine load
    line, runnable 'agy models' claude- model, and agy claude+gpt 5-hour pool remainder.
    -> (ok, decision, why, model_or_None, provider_stop_or_None).
    Short/unreadable 5h pool and Archmagi load line ALWAYS wait (never fail, never fall back to Claude)."""
    import gemini_lane as GL
    import whole_jobs as WJ

    fx = fx or {}
    if prov != "gemini":
        stop_why = ("in-game provider %s cannot take bridge work (only claude or gemini with an agy claude- model on "
                    "Archmagi may drive the bridge); not falling back to Claude" % prov)
        pstop = {"mod": mod, "provider": prov, "key": "unsupported|%s|%s|%s" % (kind, mod, prov), "why": stop_why}
        return False, "provider_unavailable", stop_why, None, pstop
    room_fn = fx.get("whole_room") or WJ.read_room
    try:
        reading = room_fn(WJ.ARCH, "gemini")
    except Exception as exc:  # noqa: BLE001 - unreadable Archmagi room waits, never falls back
        return False, "load_wait", "Archmagi room COULD NOT LOOK (%s); waiting" % exc, None, None
    if _is_missing_provider(reading):
        stop_why = ("in-game provider gemini has no sign-in on Archmagi (%s); not falling back to Claude"
                    % (reading.get("why") if isinstance(reading, dict) else "missing sign-in"))
        pstop = {"mod": mod, "provider": "gemini", "key": "nosignin|%s|%s|gemini" % (kind, mod), "why": stop_why}
        return False, "provider_unavailable", stop_why, None, pstop
    load_cfg = dict(cfg.get("load_cfg") or {})
    if "machine_load_per_core" not in load_cfg:
        load_cfg["machine_load_per_core"] = cfg.get("machine_load_per_core", 1.0)
    room_why = WJ.room_refusal(load_cfg, reading if isinstance(reading, dict) else {})
    if room_why:
        return False, "load_wait", "Archmagi: %s; waiting for machine load room" % room_why, None, None
    listed = fx["agy_models"]() if "agy_models" in fx else None
    model = GL.bridge_claude_model(listed=listed, preferred=cfg.get("in_game_agy_model"))
    if not model:
        stop_why = ("in-game provider gemini found no runnable claude- model in 'agy models' for bridge work on "
                    "Archmagi; not falling back to Claude")
        pstop = {"mod": mod, "provider": "gemini", "key": "nomodel|%s|%s|gemini" % (kind, mod), "why": stop_why}
        return False, "provider_unavailable", stop_why, None, pstop
    pools_fn = fx.get("agy_pools") or GL.read_augur_pools
    try:
        pools = pools_fn(now)
    except Exception as exc:  # noqa: BLE001 - unreadable pool meter waits, never fails
        pools = {}
        return False, "pool_wait", ("agy claude+gpt pool remainder could not be read (%s); waiting, never failing" % exc), None, None
    pool_why = GL.agy_bridge_pool_wait(pools, now, min_5h_pct=cfg.get("agy_bridge_min_5h_pct"))
    if pool_why:
        return False, "pool_wait", pool_why, None, None
    return True, None, None, model, None


def _pin_game_letter(name):
    """-> the game id of a pinned game name, letter or key: its letter on this machine ('a', 'b'), else the bridge key
    of another machine's game ('stevedesktop.b' for Steve2: never this machine's game b), or None if unknown."""
    if name is None or not str(name).strip():
        return None
    try:
        return _GN.game_id(name)
    except _GN.GameNameError:
        return None


def router_binds_on(fx=None):
    """-> (on, why) for the `router.binds` switch (Step 3)."""
    fx = fx or {}
    if "router_binds" in fx:
        try:
            val = fx["router_binds"]() if callable(fx["router_binds"]) else fx["router_binds"]
            return (True, "on") if val is True else (False, "router.binds is off")
        except Exception as exc:  # noqa: BLE001
            return False, "COULD NOT LOOK: router.binds (%s)" % exc
    import list_dispatch as LD
    return LD.router_binds_on()


def version_route_for(s, mod, version, request, *, now=None, fx=None):
    """One route for one mod version run (Step 3).

    With `router.binds` on:
      - If `s["version_route"]` already holds a chosen route for `(mod, version)`, REUSE it without asking the
        router again (holds, stops and pinned game locks are still checked on every card/stage/resume).
      - Otherwise ask the router ONCE for `(mod, version)` via `fx["router_route"]` or `work_router.route_start`.
        If the router grants a route, persist it on `s["version_route"]`. If it waits (hold, stop, closed pin,
        account line), persist nothing and return the wait.
    A request with `provider_order` (Stage 3 under mod_pipeline.build_provider = codex|gemini) reuses only a stored
    route of that provider and never stores its own: the version's route still serves its other stages.
    """
    import work_router as WR

    fx = fx or {}
    on, why = router_binds_on(fx)
    if not on:
        return {"bound": False, "provider": None, "why": why}
    ver = str(version or "")
    req = dict(request or {})
    req.setdefault("item", "mod:%s:%s" % (mod, ver or "current"))
    req.setdefault("kind", "mod_stage")
    req.setdefault("mod", mod)
    req.setdefault("version", ver)
    pins = dict(req.get("pins") or {})
    pin_game = WR.canonical_game(pins.get("game") or req.get("pin_game") or req.get("game"))
    if pin_game:
        pins["game"] = pin_game
    req["pins"] = pins

    existing = s.get("version_route") if isinstance(s, dict) else None
    # A provider-ordered request (Stage 3 under mod_pipeline.build_provider = codex|gemini) neither reuses nor replaces
    # the version's route: that route still serves the version's other stages (its in-game visit runs on Claude).
    ordered = str(req.get("provider_order") or "").strip().lower()
    if ordered:
        existing = existing if (isinstance(existing, dict)
                                and str(existing.get("provider") or "").strip().lower() == ordered) else None
    if (isinstance(existing, dict) and str(existing.get("version") or "") == ver
            and existing.get("provider")):
        # Holds, ./pipe stops and pinned game locks still bind even when reusing the version route.
        eff_game = pin_game or existing.get("game")
        hold_why = WR._check_start_hold(mod, holds=fx.get("holds"))
        if hold_why:
            return {"bound": True, "reused": True, "provider": None, "machine": None, "account": None,
                    "model": None, "effort": None, "held": True, "why": hold_why, "game": eff_game}
        stop_why = WR._check_start_stop(req, pin_game=eff_game, stops=fx.get("stops"))
        if stop_why:
            return {"bound": True, "reused": True, "provider": None, "machine": None, "account": None,
                    "model": None, "effort": None, "stopped": True, "why": stop_why, "game": eff_game}
        if eff_game:
            gl_why = WR._check_start_game_lock(eff_game, game_lock=fx.get("game_lock"))
            if gl_why:
                return {"bound": True, "reused": True, "provider": None, "machine": None, "account": None,
                        "model": None, "effort": None, "game": eff_game,
                        "why": "pinned game %s waits: %s" % (eff_game, gl_why)}
        out = dict(existing, bound=True, reused=True)
        if eff_game:
            out["game"] = eff_game
        return out

    if "router_route" in fx:
        route = fx["router_route"](req)
    else:
        route = WR.route_start(
            req, snapshot=fx.get("router_snapshot"), binds=True,
            holds=fx.get("holds"), stops=fx.get("stops"), game_lock=fx.get("game_lock"),
        )
    if not isinstance(route, dict) or not route.get("provider"):
        wait = dict(route) if isinstance(route, dict) else {"provider": None, "why": "router returned no route"}
        wait.setdefault("bound", True)
        wait.setdefault("reused", False)
        return wait

    stored = {
        "version": ver,
        "provider": route["provider"],
        "machine": route.get("machine"),
        "account": route.get("account"),
        "model": route.get("model"),
        "effort": route.get("effort"),
        "game": route.get("game") or pin_game,
        "why": route.get("why"),
        "at": now if now is not None else time.time(),
        "climb_step": 0,
    }
    if isinstance(s, dict) and not ordered:
        s["version_route"] = stored
    return dict(stored, bound=True, reused=False)


def climb_mod_version_run(s, mod, reason, *, failed_check=True, now=None):
    """Mod version run climb (Step 3): effort step only on the same run.

    - On a non-work fault (`failed_check=False`), returns `act='none'` without changing effort.
    - When `effort.effort_next` has a higher effort on the same model/provider, raises `version_route['effort']`
      in place (and updates the Gemini model id if Gemini) and starts NO fresh run (`fresh_run=False`).
    - When already at top effort, returns `act='conductor'` (`fresh_run=False`): a fresh run on another provider
      or model throws away the run's context and needs the Conductor's decision.
    """
    import effort as EF

    if not failed_check:
        return {"act": "none", "fresh_run": False, "same_run": True,
                "why": "not a failed check of the work (%s); mod version run does not climb" % reason}
    vr = s.get("version_route") if isinstance(s, dict) else None
    if not isinstance(vr, dict) or not vr.get("provider") or not vr.get("model"):
        return {"act": "none", "fresh_run": False, "same_run": True,
                "why": "mod %s has no active version_route to climb" % mod}
    prov_label = str(vr["provider"])
    prov = prov_label.strip().lower()
    model = vr["model"]
    cur = vr.get("effort")
    norm = EF.route(prov, model, cur)
    if norm is None:
        return {"act": "conductor", "step": "conductor", "fresh_run": False, "same_run": True,
                "provider": prov_label, "model": model, "effort": cur,
                "why": "%s: model %s has no rung in effort.py; needs the Conductor's decision (will not start a fresh run that throws away context)" % (reason, model)}
    cur_eff = norm[2]
    nxt = EF.effort_next(prov, model, cur_eff)
    if nxt:
        new_model = EF.launch_model(prov, EF.rung_of(prov, model), nxt) if prov == "gemini" else model
        vr["effort"] = nxt
        vr["model"] = new_model
        vr["climb_step"] = int(vr.get("climb_step") or 0) + 1
        if now is not None:
            vr["climbed_at"] = now
        return {
            "act": "effort_up", "step": "effort", "fresh_run": False, "same_run": True,
            "provider": prov_label, "model": new_model, "effort": nxt, "previous_effort": cur_eff,
            "why": "%s: raised effort %s -> %s on the same %s %s run (no fresh run started)"
                   % (reason, cur_eff, nxt, prov_label, new_model),
        }
    return {
        "act": "conductor", "step": "conductor", "fresh_run": False, "same_run": True,
        "provider": prov_label, "model": model, "effort": cur_eff,
        "why": "%s: mod version run is already at top effort %s on %s; a fresh run on another provider or model needs the Conductor's decision because it throws away the run's context"
               % (reason, cur_eff, model),
    }


def _is_missing_provider(reading, why_text=None):
    """-> True when a host room reading or send refusal says the provider's CLI or sign-in is missing."""
    import whole_jobs as WJ
    if isinstance(reading, dict) and reading.get("missing_provider"):
        return True
    text = str(why_text if why_text is not None else ((reading or {}).get("why") if isinstance(reading, dict) else ""))
    return any(phrase in text for phrase in WJ.MISSING_PROVIDER_REASONS)


def _whole_job_state(fx=None):
    """-> {'items': {iid: rec}, 'fleet': [row], 'unread': str|None}: read routed whole-job state."""
    fx = fx or {}
    if "whole_state" in fx:
        got = fx["whole_state"]() if callable(fx["whole_state"]) else fx["whole_state"]
        if isinstance(got, dict):
            return {"items": dict(got.get("items") or {}), "fleet": list(got.get("fleet") or []),
                    "unread": got.get("unread")}
        return {"items": {}, "fleet": [], "unread": "invalid whole_state fixture"}
    import codex_lane as CL
    import whole_jobs as WJ
    unread = None
    items = {}
    try:
        items = dict(CL.saved_status().get("items") or {})
    except FileNotFoundError:
        items = {}
    except (OSError, ValueError) as exc:
        unread = "codex_lane state: %s: %s" % (type(exc).__name__, exc)
    fleet, errors = WJ.fleet_runs()
    if errors and not fleet and not items and "test did not supply" not in str(errors):
        unread = unread or ("whole_jobs fleet: " + "; ".join("%s: %s" % kv for kv in sorted(errors.items())))
    return {"items": items, "fleet": list(fleet or []), "unread": unread}


def _whole_item_mod(iid, rec, mods):
    """-> the mod in `mods` that whole-job item `iid` belongs to, or None."""
    import item_identity as II
    if isinstance(rec, dict) and rec.get("mod") in mods:
        return rec["mod"]
    return II.item_mod(str(iid or ""), mods)


def _tracked_whole_entries(s):
    """-> list of tracked whole-job book dicts on mod state `s` across builds, stewards, fixers, holders and repairs."""
    out = []
    if not isinstance(s, dict):
        return out
    for k in ("whole_job", "whole_job_retry"):
        if isinstance(s.get(k), dict):
            out.append(s[k])
    for book in ("steward", "fixers"):
        for e in (s.get(book) or {}).values():
            if isinstance(e, dict) and e.get("whole_job"):
                out.append(e)
    for book in ("holder_road_back", "form_repairs", "fault_repairs", "blind_auto", "ingame_auto", "ingame_share"):
        for e in s.get(book) or []:
            if isinstance(e, dict) and (e.get("whole_job") or FF.is_whole_repair(e)):
                out.append(e)
            if book == "blind_auto" and isinstance(e, dict) and isinstance(e.get("text_repair"), dict) and e["text_repair"].get("whole_job"):
                out.append(e["text_repair"])
    return out


def overlay_whole_jobs(cfg, st, facts, fx=None):
    """-> facts (copied) enriched with whole-job live/queued/ended runs for advancing mods."""
    fx = fx or {}
    adv = list(cfg.get("advancing") or [])
    needs_read = ("whole_state" in fx or not fx
                  or bool(cfg.get("launch_providers"))
                  or any(build_provider(cfg, m) != DEFAULT_BUILD_PROVIDER
                         or steward_provider(cfg, m) != DEFAULT_BUILD_PROVIDER
                         or blind_provider(cfg, m) != DEFAULT_BUILD_PROVIDER
                         or in_game_provider(cfg, m) != DEFAULT_BUILD_PROVIDER
                         or _tracked_whole_entries((st.get("mods") or {}).get(m))
                         for m in adv))
    if not needs_read:
        return facts
    ws = _whole_job_state(fx)
    lane_items = ws["items"]
    fleet_rows = ws["fleet"]
    out = dict(facts)
    for mod, f in facts.items():
        if not isinstance(f, dict) or not isinstance(f.get("live_units"), list):
            continue
        s = (st.get("mods") or {}).get(mod) or {}
        tracked_entries = _tracked_whole_entries(s)
        tracked_items = {x.get("item") for x in tracked_entries if x.get("item")}
        live = list(f["live_units"])
        # a whole job that only a word of its item id places on the mod (no `mod` in its record, not in the mod's own
        # books) does not work the mod: like a Claude run placed so (live_unit_facts), no stop order of the mod's
        # report card reaches it (act ct_000907, 2026-12-10: a MachineLooks pipe off stopped the Gemini job of the
        # pipeline item RIMMANDRAKE_ROUTE_WHOLE_JOBS_TO_ROOMY_MACHINE_STEVEDESKTOP_IDLE, placed there by MACHINE)
        id_units = list(f.get("id_units") or [])
        last_end = f.get("last_end")
        whole_live, whole_queued, by_item = [], [], {}
        for iid, rec in lane_items.items():
            if not isinstance(rec, dict):
                continue
            by_id = False
            if iid not in tracked_items:
                if not (rec.get("direct") or rec.get("whole")):
                    continue
                if _whole_item_mod(iid, rec, adv) != mod:
                    continue
                by_id = rec.get("mod") != mod
            req = rec.get("request") if isinstance(rec.get("request"), dict) else {}
            prov = str(req.get("provider") or rec.get("provider") or "").strip().lower()
            if not prov:
                kind = str(rec.get("kind") or "").strip().lower()
                unit_hint = str(rec.get("unit") or "")
                if kind.startswith("gemini") or unit_hint.startswith("rm-gemini-job-"):
                    prov = "gemini"
                elif not rec.get("direct") or unit_hint.startswith(("rm-codex-lane-", "rm-codex-job-")):
                    prov = "codex"
                else:
                    bp = build_provider(cfg, mod)
                    prov = bp if bp != DEFAULT_BUILD_PROVIDER else "codex"
            entry = {
                "item": iid, "state": rec.get("state"), "unit": rec.get("unit"),
                "provider": prov, "host": rec.get("host") or "Archmagi",
                "attempt": rec.get("attempt"), "outcome": rec.get("outcome"),
                "ended": rec.get("ended") or rec.get("remote_finished_at"),
                "why": rec.get("why"), "queued_at": rec.get("queued_at") or rec.get("at"),
                "never_started": bool(rec.get("never_started")),
                "game": req.get("game") or rec.get("game"),
            }
            by_item[iid] = entry
            if rec.get("state") == "sent":
                unit = rec.get("unit") or ("whole-job:" + iid)
                entry["unit"] = unit
                if unit not in live:
                    live.append(unit)
                    if by_id and unit not in id_units:
                        id_units.append(unit)
                whole_live.append(entry)
            elif rec.get("state") == "queued":
                whole_queued.append(entry)
            elif rec.get("state") == "whole_returned":
                ended = entry.get("ended")
                if isinstance(ended, (int, float)) and (last_end is None or ended > last_end):
                    last_end = ended
        for row in fleet_rows:
            if not isinstance(row, dict):
                continue
            iid = row.get("item")
            if iid not in tracked_items and _whole_item_mod(iid, row, adv) != mod:
                continue
            by_id = iid not in tracked_items and row.get("mod") != mod
            prov = str(row.get("provider") or "").strip().lower()
            unit = row.get("unit")
            if not prov:
                unit_hint = str(unit or "")
                if unit_hint.startswith("rm-gemini-job-"):
                    prov = "gemini"
                elif unit_hint.startswith(("rm-codex-job-", "rm-codex-lane-")):
                    prov = "codex"
                else:
                    bp = build_provider(cfg, mod)
                    prov = bp if bp != DEFAULT_BUILD_PROVIDER else "codex"
            if row.get("status") == "running" and unit:
                if unit not in live:
                    live.append(unit)
                    if by_id and unit not in id_units:
                        id_units.append(unit)
                if not any(x.get("unit") == unit for x in whole_live):
                    entry = {"item": iid, "state": "sent", "unit": unit, "provider": prov,
                             "host": row.get("host") or "Archmagi", "at": row.get("at")}
                    whole_live.append(entry)
                    by_item.setdefault(iid, entry)
            elif row.get("status") == "finished":
                ended = row.get("ended")
                if isinstance(ended, (int, float)) and (last_end is None or ended > last_end):
                    last_end = ended
                by_item.setdefault(iid, {"item": iid, "state": "whole_returned", "unit": unit,
                                         "provider": prov, "host": row.get("host") or "Archmagi", "ended": ended})
        # When a previously queued whole job (unit=None or whole-job:<item>) is picked up, record its real unit
        # on its tracked steward/fixer/holder/repair entry so autonomy_book and decide recognize it immediately.
        for te in tracked_entries:
            ti = te.get("item")
            got = by_item.get(ti) if ti else None
            if (isinstance(got, dict) and got.get("unit") and not str(got["unit"]).startswith("whole-job:")
                    and (not te.get("unit") or str(te.get("unit")).startswith("whole-job:"))):
                te["unit"] = got["unit"]
        nc = list(f.get("non_claude_units") or [])
        ig_live = list(f.get("ingame_live") or [])
        ig_games = dict(f.get("ingame_games") or {})
        sh_live = list(f.get("share_live") or [])
        tracked_game_by_item = {te.get("item"): te.get("game") for te in tracked_entries
                                if te.get("item") and te.get("game")}
        for e in whole_live:
            u = e.get("unit")
            if u and u not in nc and str(e.get("provider") or "").strip().lower() != DEFAULT_BUILD_PROVIDER:
                nc.append(u)
            egame = e.get("game") or tracked_game_by_item.get(e.get("item"))
            if u and (egame or _is_ingame_item(e.get("item"))):
                if u not in ig_live:
                    ig_live.append(u)
                ig_games[u] = str(egame or "a").strip().lower()
                if _is_share_item(e.get("item")) and u not in sh_live:
                    sh_live.append(u)
        extra = {"live_units": live, "last_end": last_end, "whole_live": whole_live,
                 "whole_queued": whole_queued, "whole_by_item": by_item}
        if ig_live != list(f.get("ingame_live") or []):
            extra["ingame_live"] = ig_live
        if ig_games != dict(f.get("ingame_games") or {}):
            extra["ingame_games"] = ig_games
        if sh_live != list(f.get("share_live") or []):
            extra["share_live"] = sh_live
        if nc:
            extra["non_claude_units"] = nc
        if id_units:
            extra["id_units"] = id_units
        if ws["unread"]:
            extra["whole_job_unread"] = ws["unread"]
        out[mod] = dict(f, **extra)
    return out


def check_provider_hosts(cfg, mod, provider, fx=None):
    """-> (has_permitted_signin, details): check permitted hosts (Archmagi, SteveDesktop) for a Stage 3 whole-job
    provider. Work Desktop takes offline pipeline work only and is never permitted for mod builds. Returns
    (False, details) when every permitted host is excluded or lacks the provider's CLI/sign-in (no room and no
    sign-in on any permitted host)."""
    import whole_jobs as WJ
    fx = fx or {}
    room_fn = fx.get("whole_room") or WJ.read_room
    if "host_switch" in fx:
        sw_fn = fx["host_switch"]
    else:
        import host_work_switch as HWS
        sw_fn = HWS.switched
    not_for = (cfg.get("stage_hosts_not_for") or {}).get(mod) or {}
    reasons = []
    any_signin = False
    for host in (WJ.ARCH, WJ.STEVE):
        if host == WJ.STEVE:
            sw = sw_fn(host)
            if sw:
                reasons.append("%s: %s" % (_GN.show_machine(host), sw))
                continue
            if isinstance(not_for, dict) and not_for.get(host):
                reasons.append("%s: %s" % (_GN.show_machine(host), not_for[host]))
                continue
        try:
            reading = room_fn(host, provider)
        except Exception as exc:  # noqa: BLE001 - unreadable host is not confirmed missing sign-in
            any_signin = True
            reasons.append("%s: COULD NOT LOOK (%s)" % (_GN.show_machine(host), exc))
            continue
        if _is_missing_provider(reading):
            reasons.append("%s: %s" % (_GN.show_machine(host), reading.get("why") or "missing sign-in"))
            continue
        any_signin = True
        why = reading.get("why") if isinstance(reading, dict) else None
        if why:
            reasons.append("%s: %s" % (_GN.show_machine(host), why))
    return any_signin, "; ".join(reasons)


def post_provider_stops(st, rows, now, rd, fx=None):
    """An applied tick's step: each row's provider_stop (missing sign-in on all permitted hosts, or 2x whole-job
    failure on the same ticket) posts ONCE per key to the Conductor log."""
    posted = st.setdefault("provider_posted", {})
    out = []
    for r in rows:
        ps = r.get("provider_stop")
        if not isinstance(ps, dict) or not ps.get("key"):
            continue
        out.append(ps)
        if ps["key"] in posted:
            continue
        text = "%s: %s" % (ps["mod"], ps.get("why") or r.get("why") or "build provider stopped")
        import handoff_record as HR
        rec, _ = HR.shadow_write({"writer": "whole_jobs", "ticket": "none", "about": "mod:" + ps["mod"],
                                  "kind": "provider job failed, no fallback", "outcome": "failed", "reason": "no-tool",
                                  "evidence": "mod:" + ps["mod"], "text": "%s: %s" % (PROVIDER_STOP_HEAD, text)},
                                 now=now)
        DH.conductor_line(text, now, path=(fx or {}).get("conductor_log"), head=PROVIDER_STOP_HEAD,
                          owed=HR.old_line_owed(rec))
        posted[ps["key"]] = {"at": now, "provider": ps.get("provider")}
    if out:
        rd["provider_stops"] = out
    return out


def _whole_job_item_ended(item, root=None, fx=None):
    """-> (True|False|None, cause): whether `item` is done, dropped or superseded on the ledger.
    None means the ledger could not be read (cause names why): could not look never lifts a stop."""
    if not item:
        return False, None
    ended_fn = (fx or {}).get("ended") or (lambda ids: M.ledger_ended(root or REPO, ids))
    try:
        ended = ended_fn([item])
    except Exception as e:  # noqa: BLE001 - could not look never lifts a stop
        return None, "%s: %s" % (type(e).__name__, e)
    return (item in (ended if ended is not None else set())), None


def readiness_stop_row(mod, st=None, *, root=None, state_path=None, fx=None):
    """Read any standing `stopped` state for `mod` in maturation_dispatch state.json as a readiness-list row.
    -> {component, mod, stopped, whole_job_failed, item, item_ended, why, reading, status, markdown_row}.
    An absent or unreadable state.json or ledger returns status='could_not_look' (never clear)."""
    comp = "Dispatch standing stop"
    mod_key = OH.key(mod)
    if st is None:
        sp = state_path or os.path.join(sdir(), "state.json")
        if not os.path.isfile(sp):
            ev = "state.json is absent at %s (dispatch state not read here)" % sp
            rd = "COULD NOT LOOK (%s)" % ev
            return {"component": comp, "mod": mod_key, "stopped": None, "whole_job_failed": False,
                    "item": None, "item_ended": None, "why": ev, "reading": rd, "status": "could_not_look",
                    "markdown_row": "| %s | %s | %s |" % (comp, ev, rd)}
        try:
            st = read_state(sp)
        except (OSError, ValueError, RuntimeError) as e:
            ev = "state.json at %s could not be read (%s)" % (sp, e)
            rd = "COULD NOT LOOK (%s)" % ev
            return {"component": comp, "mod": mod_key, "stopped": None, "whole_job_failed": False,
                    "item": None, "item_ended": None, "why": ev, "reading": rd, "status": "could_not_look",
                    "markdown_row": "| %s | %s | %s |" % (comp, ev, rd)}
    mods_map = st.get("mods") if isinstance(st, dict) else None
    entry = None
    if isinstance(mods_map, dict):
        if mod in mods_map and isinstance(mods_map[mod], dict):
            entry = mods_map[mod]
        else:
            for k, v in mods_map.items():
                if OH.key(k) == mod_key and isinstance(v, dict):
                    entry = v
                    break
    stop = entry.get("stopped") if isinstance(entry, dict) else None
    if not isinstance(stop, dict) or not stop:
        ev = "No standing stop on %s in maturation_dispatch state.json." % mod_key
        rd = "Looked. Clear."
        return {"component": comp, "mod": mod_key, "stopped": False, "whole_job_failed": False,
                "item": None, "item_ended": None, "why": None, "reading": rd, "status": "clear",
                "markdown_row": "| %s | %s | %s |" % (comp, ev, rd)}
    why = str(stop.get("why") or "stopped").replace("|", "/")
    wj = bool(stop.get("whole_job_failed"))
    item = stop.get("item")
    if wj and item:
        ended, err = _whole_job_item_ended(item, root=root, fx=fx)
        if ended is None:
            ev = "whole_job_failed stop on %s (item %s: %s); ledger unreadable (%s)." % (mod_key, item, why, err)
            rd = "COULD NOT LOOK: standing whole_job_failed stop on %s; ledger unreadable (%s)" % (item, err)
            return {"component": comp, "mod": mod_key, "stopped": True, "whole_job_failed": True,
                    "item": item, "item_ended": None, "why": why, "reading": rd, "status": "could_not_look",
                    "markdown_row": "| %s | %s | %s |" % (comp, ev, rd)}
        if ended is True:
            ev = "whole_job_failed stop on %s (item %s: %s); item %s is done, dropped or superseded." % (
                mod_key, item, why, item)
            rd = "STALE STOP (lifts at next tick): item %s is done, dropped or superseded." % item
            return {"component": comp, "mod": mod_key, "stopped": True, "whole_job_failed": True,
                    "item": item, "item_ended": True, "why": why, "reading": rd, "status": "lifts_next_tick",
                    "markdown_row": "| %s | %s | %s |" % (comp, ev, rd)}
        ev = "whole_job_failed stop on %s (item %s is still open): %s." % (mod_key, item, why)
        rd = "BLOCKS: standing whole_job_failed stop on open item %s (`maturation_dispatch.py clear %s --why ...`)." % (
            item, mod_key)
        return {"component": comp, "mod": mod_key, "stopped": True, "whole_job_failed": True,
                "item": item, "item_ended": False, "why": why, "reading": rd, "status": "blocks",
                "markdown_row": "| %s | %s | %s |" % (comp, ev, rd)}
    kind = "whole_job_failed stop" if wj else "standing stop"
    ev = "%s on %s: %s." % (kind, mod_key, why)
    rd = "BLOCKS: %s on %s (`maturation_dispatch.py clear %s --why ...`)." % (kind, mod_key, mod_key)
    return {"component": comp, "mod": mod_key, "stopped": True, "whole_job_failed": wj,
            "item": item, "item_ended": None, "why": why, "reading": rd, "status": "blocks",
            "markdown_row": "| %s | %s | %s |" % (comp, ev, rd)}


def sdir():
    d = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    if not d:
        import doorbell
        d = os.path.join(doorbell.state_dir(), "maturation")
    os.makedirs(d, exist_ok=True)
    return d


def _read(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(p, obj):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(p + ".tmp", p)


STATE_LOCK = "state.lock"


@contextlib.contextmanager
def state_lock(d=None):
    """One writer of state.json at a time: the tick holds it from its read to its write, `clear` likewise
    (RIMMANDRAKE_LOCK_DISPATCH_STATE_CLEAR_LOST_TICK_WRITES: a clear during a tick was overwritten, or resurrected)."""
    with open(os.path.join(d or sdir(), STATE_LOCK), "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def read_state(p):
    """-> state.json, {} when there is none. One that cannot be read raises: an empty state would drop every stop,
    retry count and spent release (RIMMANDRAKE_REFUSE_UNREADABLE_DISPATCH_STATE_RESET_STOPS)."""
    try:
        st = read_json(p)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise RuntimeError("%s cannot be read (%s: %s); nothing runs on a lost state: repair or move it aside" % (
            p, type(e).__name__, e))
    if not isinstance(st, dict):
        raise RuntimeError("%s is not an object; nothing runs on a lost state: repair or move it aside" % p)
    return RV.sync_dispatch(st)     # every reader honours the standing voids (run_void.py)


def pac(t):
    return dt.datetime.fromtimestamp(t, MN.PAC).strftime("%Y-%m-%d %I:%M %p %Z").replace(" 0", " ")


def word(n):
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else "_" + ONES[n % 10])
    return "MANY"


def item_id(mod, count, known):
    """-> a rimflow name for a Stage 3 build item: RIMMANDRAKE_AUTOBUILD_<MOD>_<N>_BARS_LEFT (fit_name)."""
    return fit_name(["RIMMANDRAKE", "AUTOBUILD", "@" + mod, nword(count or 0), "?BARS", "LEFT"], known)


def batch_of(bars, size):
    """-> this run's batch of the refused bars: the whole list at or under size (or size unset), else the first of
    ceil(n / size) even batches (33 at 6 -> 6, 13 -> 5, 7 -> 4). RIMMANDRAKE_SIZE_DISPATCH_BUILDS_THIRTY_THREE_BARS_ONE_RUN:
    one builder given all 33 refused Graffiti bars spent USD 7.15 of its 8 and stalled on its helpers; the steward split
    them by hand into items of about six."""
    bars = list(bars or [])
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0 or len(bars) <= size:
        return bars
    groups = -(-len(bars) // size)
    return bars[:-(-len(bars) // groups)]


# ---- what is true now -----------------------------------------------------------------------------------------------

def _ts(iso_s):
    try:
        return dt.datetime.fromisoformat(str(iso_s)).timestamp()
    except ValueError:
        return None


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def view_tokens(r, *, measured_only=False):
    """-> one run's spend in weighted_v2 tokens (an int), from its run view (maturation_now.run_view): its record's
    `tokens` when they are weighted_v2; else its measured list cost_usd through the one legacy rate
    (role_launch.list_usd_to_weighted: a record from before tokens were weighed); else its launch cap (budget_usd,
    list dollars) the same way; else 0. Never a cost_usd beside v2 tokens: the CLI priced Fable 5.2 at Opus rates
    (costBasis "unknown"), half its weight (RIMMANDRAKE_KEEP_STAGE_CEILING_IN_TOKENS_NOT_LIST_DOLLARS). A run that never
    started (ran(r) False: control refused it, or systemd-run started no unit) spent a measured 0, never its cap: the
    refused Ignition visit 2 driver's 963.85 cap read the stage as spent at 250.0M of 250.0M on 2026-12-04
    (RIMMANDRAKE_FIX_STAGE_CEILING_READS_SPENT_AT_NINE_MILLION_REAL).
    With measured_only=True an unmeasured run returns None, preserving cap provenance for ceiling messages."""
    if not ran(r):
        return 0
    tok = r.get("tokens")
    if r.get("token_unit") == RL.TOKEN_UNIT and isinstance(tok, int) and not isinstance(tok, bool) and tok >= 0:
        return tok
    if _num(r.get("usd")):
        return RL.list_usd_to_weighted(r["usd"])
    if measured_only:
        return None
    if _num(r.get("cap")):
        return RL.list_usd_to_weighted(r["cap"])
    return 0


def is_build_item(item):
    """A run whose item's verb (slot 2 of PROJECT_VERB_INTENTION_TWIST) is BUILD builds the mod it is placed on: the
    version's builder, whether the tick or the Conductor launched it (Ignition 0.1.0, 2026-12-03: a hand-launched builder
    read as a foreign writer, and the blind card's judge never started beside it)."""
    parts = str(item or "").split("_")
    return len(parts) > 2 and parts[1] == "BUILD"


def _is_non_claude_provider(prov):
    """True when a run's provider or model names Codex or Gemini (not the Claude account)."""
    p = str(prov or "").strip().lower()
    return p in ("codex", "gemini") or p.startswith(("codex", "gemini"))


def is_non_claude_unit(unit, f=None):
    """True when `unit` runs on Codex or Gemini (not the Claude account), so it does not count against
    mod_pipeline.max_live (RIMMANDRAKE_COUNT_ONLY_CLAUDE_RUNS_AGAINST_MOD_LIVE_CAP)."""
    u = str(unit or "")
    if u.startswith(NON_CLAUDE_UNIT_PREFIXES):
        return True
    if isinstance(f, dict):
        if u in (f.get("non_claude_units") or ()) or u in (f.get("non_claude_live") or ()):
            return True
        for e in f.get("whole_live") or ():
            if isinstance(e, dict) and e.get("unit") == u:
                if str(e.get("provider") or "").strip().lower() != DEFAULT_BUILD_PROVIDER:
                    return True
    return False


def claude_live_units(f):
    """-> deduplicated list of live Claude mod runs in `f` that count against mod_pipeline.max_live (excluding
    Workshop Pipeline lane_units and Codex/Gemini runs). None when live_units cannot be read."""
    live = (f or {}).get("live_units")
    if not isinstance(live, list):
        return None
    lane = set(f.get("lane_units") or ())
    seen, out = set(), []
    for u in live:
        if u in seen or u in lane or is_non_claude_unit(u, f):
            continue
        seen.add(u)
        out.append(u)
    return out


def far_live(f):
    """-> the live whole-job units of facts `f` (overlay_whole_jobs) that run on another host than this tick's: that
    host's systemd holds them, so the in-game alarm takes this reading and probes no unit here (ops_watch
    ingame_visit_owed; GimmeSomeSlack visit 2 rang "no driver" at 36 min on 2026-12-12 while its Codex job ran on
    SteveDesktop). A host the record does not name is Archmagi, as in overlay_whole_jobs."""
    here = _GN.machine()
    return [e["unit"] for e in f.get("whole_live") or () if isinstance(e, dict) and e.get("unit")
            and e["unit"] in (f.get("live_units") or ()) and _GN.machine(e.get("host") or "Archmagi") != here]


def queued_whole_jobs(f):
    """-> the live units of facts `f` that are whole jobs the lane holds `queued` for a machine with room: the ledger run
    booked as `whole-job:<item>` (own_live counts it live, as it has no run record) or the unit the record names. The lane
    sends it when a host has room, so the in-game alarm reads a queue, not a missing driver (ops_watch
    ingame_visit_owed; GimmeSomeSlack visit 3 rang "no driver" on 2026-12-13 while its steward's Gemini job sat queued
    behind Archmagi's load line)."""
    live = set(f.get("live_units") or ())
    out = []
    for e in f.get("whole_queued") or ():
        if not isinstance(e, dict):
            continue
        for u in (e.get("unit"), "whole-job:%s" % e.get("item") if e.get("item") else None):
            if u and u in live and u not in out:
                out.append(u)
    return out


def live_unit_facts(runs, beside=()):
    """-> {"live_units", "lane_units", "id_units", "non_claude_units"} of a mod's placed runs
    (maturation_now.runs_for_mods). live_units: the live runs placed on the mod, but a lane run beside its files.
    lane_units: those the ticket lane launched. non_claude_units: Codex/Gemini runs that do not count against
    mod_pipeline.max_live. id_units: those that only their item id places on the mod (no RM_CONTROL_MOD at launch:
    a hand-launched pipeline repair or cross-mod run), which no stop order of the mod's report card reaches
    (RIMMANDRAKE_EXEMPT_REPAIR_RUNS_FROM_PIPE_OFF_STOP_DEADLOCK, RIMMANDRAKE_FIX_HOLD_STOPS_RUN_FOR_MOD_WORD_IN_ITEM_ID).
    text_units: those whose launch declared text only
    (RM_CONTROL_WORK=design, or RM_READ_ONLY), a builder aside, which his hold's stop leaves alone when the hold
    allows a design pass (RIMMANDRAKE_FIX_REPORT_CARD_STOP_IGNORES_DESIGN_PASS_ON_HELD_MOD)."""
    live = [r["unit"] for r in runs if r.get("live") and r["unit"] not in beside]
    build = [r["unit"] for r in runs if r["unit"] in live and is_build_item(r.get("item"))]
    return {"live_units": live,
            "build_units": build,
            "text_units": [r["unit"] for r in runs if r["unit"] in live and r["unit"] not in build
                           and (r.get("read_only") or r.get("work") == "design")],
            "lane_units": [r["unit"] for r in runs if r.get("live") and r.get("lane") == LIST_LANE
                           and r["unit"] not in beside],
            "non_claude_units": [r["unit"] for r in runs if r["unit"] in live
                                 and (is_non_claude_unit(r["unit"])
                                      or _is_non_claude_provider(r.get("provider") or r.get("model")))],
            "id_units": [r["unit"] for r in runs if r["unit"] in live and r.get("by") == MN.BY_ITEM_ID]}


def gather(root, cfg, live=True):
    """-> {mod: facts}: maturation.build_facts plus, from maturation_now's run placement, the live units, the last run's
    end and the weighted tokens the stage has spent (run_tokens)."""
    g = MN.gather(root, live=live, tick=True)     # only the facts the tick decides on
    # the page's facts have read the ledger's events; from here the tick reads only its World (model.replay_clone) and
    # the index, so the events are let go (tick_scope.py; design/specs/2026-12-11-dispatch-tick-reads/boundary.md)
    import tick_scope as TS
    TS.forget("ledger")
    by = {m["name"]: m for m in g["mods"]}
    out = {}
    # the one live-game driver is counted over every mod the page reads, not the advancing ones only
    # (RIMMANDRAKE_COUNT_EVERY_MOD_INGAME_DRIVER_NOT_ADVANCING_ONLY)
    other = [r.get("unit") for m in g["mods"] if m.get("name") not in (cfg.get("advancing") or [])
             for r in (m.get("runs") if isinstance(m.get("runs"), list) else []) if r.get("live")
             and _is_ingame_item(r.get("item"))]
    for mod in cfg.get("advancing") or []:
        try:
            f = M.build_facts(root, mod)
        except PC.Unreadable as e:
            # the counts live in the control store (slice 2): an unreadable store is a fact of the mod, and the hold
            # read in _tick then holds every mod as UNREADABLE, never a crash
            # (RIMMANDRAKE_HOLD_UNREADABLE_STORE_TICK_CRASH_BACK_SLICE_TWO)
            f = {"mod": mod, "control_unreadable": "CONTROL UNREADABLE: %s" % e}
        f["arrived"] = arrivals(M.load(root, mod))
        m = by.get(mod) or {}
        runs = m.get("runs", UNM) if m else []
        if isinstance(runs, list):
            # a lane run holds its mod only once it is on the mod's files (lane_on_mod_files); one on pipeline code
            # that names the mod by a title word held FlowWorks with ArchBig free (2026-11-25 9:05 AM PST,
            # RIMMANDRAKE_FIND_WHY_ARCHSMALL_SITS_FREE_TWO_MODS_AT_IN_GAME)
            beside = [r["unit"] for r in runs if r.get("live") and r.get("lane") == LIST_LANE
                      and _beside(lane_on_mod_files(r["unit"], mod))]
            f.update(live_unit_facts(runs, beside))
            if beside:
                f["lane_beside"] = beside
            ends = [r["end"] for r in runs if isinstance(r.get("end"), (int, float))]
            f["last_end"] = max(ends) if ends else None
            box3 = ((m.get("boxes") or {}).get("3") or {}).get("runs") or []
            f["stage_runs"] = {r["unit"]: view_tokens(r) for r in box3 if r.get("unit")}
            f["box_runs"] = {c: {r["unit"]: view_tokens(r) for r in (b.get("runs") or []) if r.get("unit")}
                             for c, b in (m.get("boxes") or {}).items()}
            f["ended_runs"] = [r for r in runs if not r.get("live") and isinstance(r.get("end"), (int, float))
                               and r.get("unit")]
            f["run_tokens"] = {r["unit"]: view_tokens(r) for r in runs if r.get("unit")}
            f["unmeasured_runs"] = [r["unit"] for r in runs if r.get("unit")
                                    and view_tokens(r, measured_only=True) is None]
            for u, tok in card_look_tokens(root, mod).items():
                f["run_tokens"].setdefault(u, tok)
            # for maturation_hands (who launched what) and slow_chores (a dead run whose finish never ran)
            f["runs_seen"] = [{"unit": r["unit"], "item": r.get("item"), "at": r.get("at"), "end": r.get("end"),
                               "ran": ran(r)} for r in runs if r.get("unit")]
            f["dead_unfinished"] = [r["unit"] for r in runs if r.get("unit") and not r.get("live") and r.get("end") is None
                                    and ran(r)]
        else:
            f["live_units"] = UNM
        out[mod] = add_ingame(root, mod, add_blind(root, mod, f, runs if isinstance(runs, list) else []),
                              runs if isinstance(runs, list) else [])
        if f.get("stage") == "pre_human" and os.path.isfile(JC.tpath(root, mod)):
            # the walk brief waits on an open Offline build card: its certificate is read only then, for the one
            # zero-token rerun (decide's pre_human branch; RIMMANDRAKE_START_CERTIFICATE_RERUN_AT_PRE_WALK_WHEN_A_CARD_IS_OPEN)
            f["offline_card_open"] = offline_card_open(root, mod)
            if f["offline_card_open"] and "certificate" not in f:
                add_cert(root, mod, f)
        if "certificate" not in f and (
                (f.get("stage") == "offline_build" and f.get("owed") == "certificate")
                or (f.get("stage") in ("offline_build", "his_walk", "passed")
                    and os.path.isfile(JC.tpath(root, mod)))):
            add_cert(root, mod, f)
        out[mod]["killed"] = killed_runs(runs if isinstance(runs, list) else [])
        out[mod]["ingame_live_other"] = list(other)
        # the tick relates each mod once: its parsed C# must not stay beside the next mod's whole-ledger fold
        # (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG); the forecast gathers once, then shares its reads
        M.BM.RR.forget()
    # the visit goes first (visit_first.py, line 5): what else changes a mod at in_game, and what is read-only
    # the run records the page's facts read this tick, read once (2 reads of ~2,700 records on /mnt/d, 2026-12-11)
    return add_visit_writers(root, out, records=g.get("records_raw"), ledger=_world_items) if live else out


def _world_items():
    """add_visit_writers' ledger reader: the items of the ledger's World (model.replay_clone, kept in the tick scope),
    with no events by id (visit_first.ledger's second part, which add_visit_writers does not read)."""
    import model as MO
    return MO.replay_clone().items, None


def send_mod_build(do_send, item, prov, brief, mod, *, router_route=None, sealed_steward=None,
                   model=None, host=None, game=None, wake_on_end=False):
    """Send a whole-job build, blind cycle, or in-game visit of `mod`. It names the mod (build_mod), so the route
    never places it on the Work Desktop, which takes offline pipeline work only (whole_jobs.place;
    RIMMANDRAKE_FIX_HANDED_BACK_GEMINI_BUILD_STILL_READS_LIVE)."""
    kw = {"brief": brief}
    if _takes(do_send, "build_mod"):
        kw["build_mod"] = mod
    if sealed_steward and _takes(do_send, "sealed_steward"):
        kw["sealed_steward"] = sealed_steward
    if model and _takes(do_send, "model"):
        kw["model"] = model
    if host and _takes(do_send, "host"):
        kw["host"] = host
    if game and _takes(do_send, "game"):
        kw["game"] = game
    if wake_on_end and _takes(do_send, "wake_on_end"):
        kw["wake_on_end"] = True
    if isinstance(router_route, dict) and router_route.get("provider"):
        if router_route.get("model") and not kw.get("model") and _takes(do_send, "model"):
            kw["model"] = router_route["model"]
        if router_route.get("effort") and _takes(do_send, "effort"):
            kw["effort"] = router_route["effort"]
        if router_route.get("machine") and not kw.get("host") and _takes(do_send, "host"):
            kw["host"] = router_route["machine"]
    return do_send(item, prov, **kw)


def prepare_blind_whole_brief(mod, cycle, now, raw_brief, *, use_job_sealed=True):
    """Seal the Steward's decisions out of a blind-challenge brief before sending it as a whole job
    (delegation_policy.md §4; design/specs/2026-11-28-seal-steward-section/boundary.md).
    When `use_job_sealed` is True, the handed brief points at `{job}/steward_decisions.sealed.md` and `whole_jobs.run`
    writes the sealed text to that file on whichever host executes the job (never into `prompt.md`). Otherwise
    `seal_steward` writes `<brief_dir>/<Mod>-blind-<cycle>-<ts>.md.sealed.md`.
    -> (handed_brief, sealed_text, None) on success, or (None, None, refusal_text) when SEAL_MARK is missing."""
    brief_path = os.path.join(M.brief_dir(), "%s-blind-%s-%d.md" % (mod, cycle or 1, int(now)))
    place = (lambda _name, _sealed: "{job}/steward_decisions.sealed.md") if use_job_sealed else None
    handed, sealed = M.seal_steward(raw_brief, brief_path, expect=True, place=place)
    if handed is None:
        return None, None, sealed
    return handed, (sealed if use_job_sealed else None), None


def _takes(fn, name):
    """Does fn take keyword `name` (by name or **kw)?"""
    import inspect
    try:
        ps = inspect.signature(fn).parameters.values()
    except (TypeError, ValueError):
        return True
    return any(p.name == name or p.kind == p.VAR_KEYWORD for p in ps)


def run_game(r):
    """The game a run drives: its own `game`, else RM_GAME_INSTANCE in its unit's record (the env it was launched
    with), else a: a hand launch with no game named drives today's game. A run started on another machine (its record's
    `host`, run_host.py) drives that machine's game: its key, 'stevedesktop.b' for Steve2, never this machine's b."""
    g, host = r.get("game"), r.get("host")
    if not g or not host:
        rec = (DH.read_record(r.get("unit")) if r.get("unit") else None) or {}
        g = g or (rec.get("env") or {}).get("RM_GAME_INSTANCE")
        host = host or rec.get("host")
    g = (g or "a").strip().lower()
    m = str(host or "").strip().lower()
    if len(g) == 1 and m in _GN.MACHINES and m != _GN.machine():
        return m if g == "a" else "%s.%s" % (m, g)
    return g


def driver_games(facts):
    """-> {unit: game} for the live in-game runs, on any mod."""
    out = {}
    for f in facts.values():
        out.update(f.get("ingame_games") or {})
    return out


def withdraw_moot_repairs(s, f, now):
    """-> the owed form repair(s) of mod state `s` withdrawn this call, as a line, or "". A form repair owed for a
    certificate refusal (book cert_rerun) is withdrawn as "no longer refused" when the mod's certificate, read this
    tick, is OK: a hand rerun or a landed fix removed the refusal, and the owed record would else hold the mod at
    `repairing` for ever (WreckedMachines, 2026-12-10: 120 min of repairing on a certificate that read OK since 5:28
    PM PST; the tick decided from the stored refusal and never from the certificate). A repair that is running, a
    certificate that could not be read, and a refusal that still stands (ok not True) are left as they are."""
    cv = (f or {}).get("certificate")
    if not (isinstance(cv, dict) and cv.get("ok") is True):
        return ""
    out = []
    for x in (s or {}).get("form_repairs") or []:
        if isinstance(x, dict) and x.get("state") == "owed" and x.get("book") == "cert_rerun":
            x.update(state="moot", ended_at=now, how="no longer refused: the certificate reads OK")
            out.append(FF.what_of(x.get("what"), 80))
    return "repair withdrawn, no longer refused: %s" % "; ".join(out) if out else ""


def held_games(drivers, games_of):
    """-> {game: unit} of the live drivers that sit on a game. games_of None is the old one-game reading (every driver
    on a); a driver that games_of maps to None is UNPLACED (place_drivers) and holds no game: a default game for it
    named a game its lock read FREE as driven (2026-12-10, ArchBig, while the run held ArchSmall)."""
    if games_of is None:
        return {"a": u for u in drivers}
    return {g: u for u in drivers for g in [games_of.get(u, "a")] if g}


def _lock_reading(game, query=None):
    """-> the lock's answer for local game `game` ({state, role_unit, clone, ...}), or None when it cannot be read here
    (a test tree, another machine, a reading that fails: could not look keeps the run record's word)."""
    import game_lock as GL
    try:
        if _GN.elsewhere(game):
            return None
        if query is not None:
            r = query(game)
        else:
            path = GL.lock_path(game)
            r = GL.query(game, pipe=False, path=path) if path else None
        return r if isinstance(r, dict) and r.get("state") in ("HELD", "FREE", "HIS_HOLD") else None
    except Exception:       # noqa: BLE001  (a lock that cannot be read leaves the record's game standing)
        return None


def place_drivers(cfg, st, facts, fx=None):
    """-> facts (copied) whose live in-game drivers are placed by what the game locks say now (the one-driver rule's
    `held`). A run record's game is only a launch default: a run started by hand with no game named carries
    RM_GAME_INSTANCE=a whatever game it then took (2026-12-10: the Pyrelands visit held ArchSmall by its lock while its
    record said a, so FlowWorks and UtilityCreatures waited beside a FREE ArchBig). Order: (1) a HELD lock that names
    the unit (role_unit, else the record's clone) places it on that game, whatever its record says; (2) a unit the tick
    itself launched (named in a mod's ingame_auto, ingame_share or game_deploy book) keeps its record's game until its
    lock names it, since it has not claimed yet; (3) a record game on another machine, or whose lock cannot be read,
    stands; (4) any other unit is UNPLACED: ingame_games[unit] = None and ingame_unplaced[unit] = why. Two drivers
    still never share a game: a lock names one unit only, and an unplaced driver holds no game rather than a wrong one.
    fx["locks"](game) stands in for the lock reading (a tick with other stand-ins reads none: every record game
    stands). Idempotent: a mod's facts carry ingame_placed once placed."""
    fx = fx or {}
    query = fx.get("locks")
    if query is None and any(k != "_root" for k in fx):
        query = lambda game: None       # noqa: E731  a tick with stand-ins reads no live lock (as repair_launcher)
    todo = {m: f for m, f in facts.items() if isinstance(f, dict) and f.get("ingame_games") and not f.get("ingame_placed")}
    if not todo:
        return facts
    import game_lock as GL
    try:
        games = list(GL.games())
    except Exception:       # noqa: BLE001
        games = list(cfg.get("game_instances") or ["a"])
    locks = {g: _lock_reading(g, query) for g in games}
    ours = set()
    for s in (st.get("mods") or {}).values():
        if isinstance(s, dict):
            ours |= {x.get("unit") for k in ("ingame_auto", "ingame_share") for x in s.get(k) or [] if isinstance(x, dict)}
    ours |= set(game_deploy_drivers(st))
    clones = {}
    for g, r in locks.items():
        if r and r.get("state") == "HELD":
            for key in ("role_unit", "clone"):
                if r.get(key):
                    clones.setdefault((key, r[key]), g)
    out = dict(facts)
    for m, f in todo.items():
        games_of, unplaced = {}, {}
        for u, rec_game in f["ingame_games"].items():
            clone = None
            try:
                clone = ((DH.read_record(u) or {}).get("clone")) if u else None
            except Exception:       # noqa: BLE001
                clone = None
            named = clones.get(("role_unit", u)) or (clone and clones.get(("clone", clone)))
            lock = locks.get(rec_game)
            if named:
                games_of[u] = named
            elif u in ours or _GN.elsewhere(rec_game) or rec_game not in locks or lock is None:
                games_of[u] = rec_game
            else:
                games_of[u] = None
                unplaced[u] = ("could not place %s: its record says %s, whose lock reads %s, and no game lock names it" % (
                    u, _GN.show(rec_game), (lock or {}).get("state", "UNKNOWN") + (
                        " by %s" % lock.get("role_unit") if lock.get("state") == "HELD" and lock.get("role_unit") else "")))
        out[m] = dict(f, ingame_games=games_of, ingame_unplaced=unplaced, ingame_placed=True)
    return out


def unplaced_whys(facts):
    """-> the 'could not place' lines of every live driver that place_drivers could not place."""
    return [w for f in facts.values() if isinstance(f, dict) for w in (f.get("ingame_unplaced") or {}).values()]


def game_hold(game):
    """-> why game `game` is held by `pipe off game:<g>` (control.game_held), or None. A store that cannot be read holds
    the game: could not look is never "not held"."""
    if _GN.elsewhere(game):
        return None     # its `pipe off game:` lives in its own machine's store: its lock reading there carries it
    import control as C
    try:
        return C.game_held(game)
    except C.Unreadable as e:
        return "the control store could not be read, so a hold on game %s cannot be ruled out: %s" % (game, e)


def full_list_only(f):
    """-> the visit's full-list checks when EVERY stage-6 check of it needs his full list, else []. Such a visit cannot
    run on game b beside game a: a full list on b does not fit in memory beside a (about 17.5 GB against 19.6 GB of
    headroom over a 12 GB floor, MEASURED 2026-11-20), so it waits for game a and says so. A visit with any tier check
    may go to b; its full-list checks are UNMEASURED there (game_instance.brief). The checks the visit OWES decide
    (to_run, when the facts carry it), not every check of the table: a visit owing sc_walk alone, with the other rows
    counted, ran on b and left it UNMEASURED again (RIMMANDRAKE_SEND_WALK_ONLY_VISIT_TO_ARCHBIG_NOT_ARCHSMALL)."""
    full = list(f.get("full_list") or [])
    checks = [k for k in f["to_run"] if k in (f.get("checks") or f["to_run"])] if "to_run" in f \
        else list(f.get("checks") or [])
    return [k for k in checks if k in full] if checks and set(checks) <= set(full) else []


STEVE_GAMES = "Guardian (Steve1, Steve2)"


def host_games(cfg):
    """-> the game ids of cfg host_games that are another machine's ('stevedesktop', 'stevedesktop.b' on Archmagi): the
    games a waiting visit's driver may hold beside this machine's, started on their machine (detached_helper.py launch
    --host). A name that is no game is left out; this machine's own games come from game_instances.
    Item RIMMANDRAKE_LET_MODEL_DRIVERS_HOLD_STEVEDESKTOP_GAMES (the owner, 2026-12-10: "Yes to lifting the driver rule
    for SteveDesktop")."""
    out = []
    for x in cfg.get("host_games") or []:
        try:
            g = _GN.game_id(x)
        except _GN.GameNameError:
            continue
        if _GN.elsewhere(g) and g not in out:
            out.append(g)
    return out


def host_switch_refusal(game):
    """-> why another machine's game takes no mod's visit driver now, or None: the host work switch puts its machine on
    pipeline work only (his switch, host_work_switch.py), or the user closed its machine to new launches
    (machine_closed.py; a control store that cannot be read closes it). A switch file that cannot be read reads
    switched. The tick picks a game here before any router decision, so the user's hold on a machine is read here too:
    2026-12-12 4:39 PM PST the tick started WreckedMachines's in-game visit 1 on SteveDesktop while it was closed for
    its disk reconfiguration."""
    far = _GN.elsewhere(game)
    if not far:
        return None
    import run_host
    import host_work_switch as HWS
    name = run_host.NAMES.get(far[0], far[0])
    if HWS.switched(name):
        return ("the host work switch puts %s on pipeline work only, so no mod's visit driver goes there "
                "(python3 src/RimMandrake/rimflow/host_work_switch.py show)" % run_host.show(name))
    import machine_closed as MC
    return MC.closed_texts().get(name)


def steve_feed_off():
    """-> why the visit feed sends SteveDesktop no mod check now, or None (maturation.steve_mod_off, the one reading)."""
    return M.steve_mod_off()


def steve_takes(f, mod, drivers="ArchBig or ArchSmall"):
    """-> the clause a visit's wait for ArchBig or ArchSmall adds about SteveDesktop's two games: what of the owed checks
    the visit feed sends to the lane (a check goes there only with a testq block, testq/visit_feed.py), or that it takes
    none and the command that says why per check. Checks that could not be read read UNMEASURED, never "none". Page
    design/specs/2026-11-23-tick-names-steve-games/boundary.md (RIMMANDRAKE_SEND_MOD_VISITS_TO_STEVEDESKTOP_TICK_SEES_
    TWO_OF_FOUR_GAMES: the line named two of four games, 2026-11-23). drivers: the games a model driver of the visit may
    hold now, as words."""
    owed = f.get("to_run") if isinstance(f.get("to_run"), list) else f.get("checks")
    if not isinstance(owed, list) or not owed or not isinstance(f.get("testq"), list):
        return "%s: UNMEASURED, the visit's owed checks or their testq blocks could not be read" % STEVE_GAMES
    tq = set(f["testq"])
    lane = [k for k in owed if k in tq]
    off = steve_feed_off() if lane else None
    if off:     # the feed sends none of them now: never "sends" (2026-11-25: it said 53 of 65; all 53 ran on ArchBig)
        return ("%s: takes none of its %d checks now: %s; all %d need a model driver on %s (%d carry a "
                "testq block and go to the lane once that is lifted)" % (STEVE_GAMES, len(owed), off, len(owed), drivers,
                                                                         len(lane)))
    if lane:
        return ("%s: the visit feed sends the lane %d of its %d checks (those with a testq block); the other %d need a "
                "model driver on %s" % (STEVE_GAMES, len(lane), len(owed), len(owed) - len(lane), drivers))
    return ("%s: the visit feed takes none of its %d checks, since none carries a testq block (why, per check: python3 "
            "src/RimMandrake/Utils/testq/testq_blocks.py derive %s); all need a model driver on %s" % (
                STEVE_GAMES, len(owed), mod, drivers))


def drivers_text(games):
    """-> the games a visit's model driver may hold, as words: 'ArchBig, ArchSmall, Steve1 or Steve2'."""
    names = [_GN.show(g) for g in games] or ["no game"]
    return names[0] if len(names) == 1 else "%s or %s" % (", ".join(names[:-1]), names[-1])


def lock_says(game, query=None):
    """-> "; the lock now: <its line>" for game `game`, read from its lock at this moment (game_lock.py), or "" when no
    lock is readable here (a test tree, another machine). The tick's words about a game come from the lock."""
    import game_lock as GL
    if _GN.elsewhere(game):
        return ""       # its lock is read on its own machine (maturation.bridge_idle), never here
    try:
        path = GL.lock_path(game)
        if not path and query is None:
            return ""
        return "; the lock now: %s" % (query or GL.query)(game, pipe=False, path=path)["line"]
    except Exception as e:  # noqa: BLE001  (a reading that fails is said, never dropped)
        return "; the lock now: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def pick_game(cfg, bridge, purpose, held=None, hold=None, only=None):
    """-> (the first free game, or None; [why not, per game]). A game is free when no live driver holds it (held:
    {game: unit}) and its own bridge reading says takeable. The games are cfg game_instances (else a); a reading that
    cannot name a game (a one-argument stand-in) reads game a only. RIMMANDRAKE_LAUNCH_BOTH_GAMES_STEAM_REFUSES_A_BESIDE_B:
    the owner, 2026-11-16, "don't forget we have two Rimworld games, so I don't want to hear any 'waiting for game'".
    hold: the per-game hold reader (game_hold: `pipe off game:a` for his walk); a held game is never picked, whoever
    holds its bridge, so his walk is kept even when the Conductor's bridge hold lapses. only: {game: why not} for games
    this run cannot use (a full-list-only visit on game b)."""
    read = bridge or (lambda p, game="a": M.bridge_idle(p, cfg.get("seat", "BENCH"), game=game))
    named = M.takes_game(read)
    games = [g for g in (cfg.get("game_instances") or ["a"])] if named else ["a"]
    whys = []
    import game_names as GN             # each reason names its game: ArchBig, ArchSmall (the one map)
    hold = hold or game_hold
    for g in games:
        if g in (only or {}):
            whys.append("%s: %s" % (GN.show(g), GN.name_text(only[g])))
            continue
        if g in (held or {}):
            # the run record says who; the lock, read now, says whether that is still so (the tick named a dead run
            # as live on 2026-11-21, RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_RECORDS_DISAGREE)
            whys.append("%s: driven by %s%s" % (GN.show(g), held[g], lock_says(g)))
            continue
        h = hold(g)
        if h:
            whys.append("%s: %s" % (GN.show(g), h))
            continue
        go, why = read(purpose, game=g) if named else read(purpose)
        if go:
            return g, whys
        whys.append("%s: %s" % (GN.show(g), GN.name_text(why)))
    return None, whys


def hand_place(cfg, mod, n, f, bridge=None, only_game=None):
    """-> (game, [why not, per game]) for a hand launch of `mod`'s in-game visit `n` (maturation.py launch): the tick's
    own placement (pick_game over game_instances, then host_games; the host work switch and the machine close, and a
    full-list-only visit's game a, as `only`), so a hand launch is never refused on ArchBig while another game is free
    (2026-12-13: `maturation.py launch Pyrelands` read ArchBig only). only_game: the one game `--game` names.
    design/specs/2026-12-13-stage-six-pauses-records-decide/boundary.md, a-hand-launch-places-like-the-tick."""
    games = list(cfg.get("game_instances") or ["a"])
    games += [g for g in host_games(cfg) if g not in games]
    if only_game:
        games = [only_game]
    only = {g: w for g, w in ((g, host_switch_refusal(g)) for g in games) if w}
    full = full_list_only(f or {})
    if full:
        only.update({g: "every check of visit %s needs his full list (%s), which %s cannot hold beside %s" % (
            n, ", ".join(full), _GN.show(g), _GN.show("a")) for g in games if g != "a" and g not in only})
    return pick_game(dict(cfg, game_instances=games), bridge, "%s in-game acceptance visit %s" % (mod, n),
                     only=only or None)


def game_drivers(st, facts, fx=None, but=None):
    """-> (drivers, games_of): the one reading of which game each running unit sits on, lock taken or not, for the
    in-game launch and the walk look alike (held_games makes it {game: unit}): the live in-game drivers as place_drivers
    placed them, the running deploy units, and the running walk-look units of every mod but `but`
    (maturation_autonomy.walk_look_drivers). design/specs/2026-12-13-walk-brief-card-needs-the-look/boundary.md,
    a-walk-look-never-takes-the-game-of-a-live-driver and a-visit-never-takes-the-game-of-a-starting-walk-look."""
    drivers = live_drivers(facts or {})
    games_of = driver_games(facts or {})
    for more in (game_deploy_drivers(st), AUT.walk_look_drivers(st, fx, but=but)):
        drivers += [u for u in more if u not in games_of]
        games_of.update(more)
    return drivers, games_of


def live_drivers(facts):
    """-> the live in-game runs, on any mod: the one-driver rule's list."""
    return list(dict.fromkeys(u for f in facts.values() for u in list(f.get("ingame_live") or []) +
                              list(f.get("ingame_live_other") or [])))


def killed_runs(runs, read=None, runner=subprocess.run):
    """Read killed judges, drivers and cards builders from their detached records."""
    import role_launch as RL
    read = read or DH.read_record
    out = {}
    void = RV.active()      # a VOID run is no kill to retry: it counts nothing (run_void.py)
    for r in runs or []:
        u = r.get("unit")
        item = r.get("item") or ""
        builder = item.startswith("RIMMANDRAKE_AUTOBUILD_")
        if not u or r.get("live") or (not builder and (u in void or not (_is_blind_item(item) or _is_ingame_item(item)))):
            continue
        rec = read(u)
        if builder and ((rec or {}).get("env") or {}).get("RM_REPORT_CARDS") != "1":
            continue
        why = DH.killed(rec, runner) if rec else ""
        if why:
            out[u] = {"why": why, "state": rec.get("status"), "returned": bool(rec.get("returned")),
                      "kept": any(str(x).startswith("KEPT") for x in rec.get("return_steps") or []),
                      "return_going": (not rec.get("returned") and rec.get("status") == "finished"
                                       and RL.unit_state(u + "-return", runner=runner) not in DH.DEAD_STATES)}
    return out


def _is_ingame_item(item):
    """An in-game run's item names IN_GAME_ACCEPTANCE or IN_GAME_VISIT (this step's names, and the one `maturation.py
    next` suggests for a hand launch); a bare IN_GAME is not enough (this launcher's own build item has one)."""
    return bool(re.search(r"IN_GAME_(ACCEPTANCE|VISIT)", str(item or "").upper()))


def _is_share_item(item):
    """A share run's item (share_item_id): RIMMANDRAKE_DRIVE_<MOD>_IN_GAME_VISIT_<N>_SHARE[_<K>]. It is an in-game
    run (_is_ingame_item: it holds its game, one driver per game), never the visit's own driver and never a hand run
    (design/specs/2026-11-28-visit-share-free-game/boundary.md)."""
    return bool(re.search(r"_IN_GAME_VISIT_[A-Z]+_SHARE(_[A-Z]+)?$", str(item or "").upper()))


JUDGE_VERBS = ("JUDGE", "CHALLENGE", "PILOT")


def _is_blind_item(item):
    """A blind run's item has BLIND in it and, when it is a RIMMANDRAKE_<VERB>_... name, a judge's verb (JUDGE as this
    step names it, CHALLENGE and PILOT as the hand launches named it). A builder or fixer whose subject merely mentions
    BLIND is not one (RIMMANDRAKE_PAUSE_HAND_RUN_ONLY_ON_JUDGE_VERB_ITEMS, 2026-11-17: Pyrelands paused hand_run_seen
    416 min on UNSTICK_DISPATCH_BLIND_CYCLES_WAITED_SIX_HOURS, Graffiti 545 min on BUILD_GRAFFITI_..._BLIND_FOUND_ZERO_
    HITS). A name without the RIMMANDRAKE_ prefix names no verb, so BLIND alone still decides."""
    s = str(item or "").upper()
    if "BLIND" not in s:
        return False
    if not s.startswith("RIMMANDRAKE_"):
        return True
    return s[len("RIMMANDRAKE_"):].split("_", 1)[0] in JUDGE_VERBS


TRIED_RX = re.compile(r"LAUNCH (?:FAILED|UNCONFIRMED) (rm-[\w.@-]+?):")


PLAN_LINE_RX = re.compile(r"^(?:REMOTE|LOCAL): ")     # detached_helper's run_host plan verdict, printed before the act
CAUSE_LINE_RX = re.compile(r"(?i)refused|failed|fatal|error|errno|no space left|traceback|could not look|unconfirmed")


def launch_said(out, rc, unit):
    """-> one line for the book from a launch's output: its first line when the launch started; when it did not, also
    the line that decided it (after a REMOTE/LOCAL plan line) and its cause lines (the first three and the last), whole,
    joined by " | ", with a pointer to the whole output when lines were left out. A remote launch prints its plan line first and the failure after it: booked
    as the first line only, FlowWorks's in-game visit 5 (2026-12-11 9:19 AM PST, SteveDesktop's disk full) became a form
    repair whose brief named no cause, and a host's POOL REFUSED never reached wait_refusal
    (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_TEN; selftest_remote_launch_cause.py)."""
    lines = [ln.strip() for ln in str(out or "").splitlines() if ln.strip()]
    if not lines:
        return str(rc)
    if rc == 0 and unit:
        return lines[0]
    keep = lines[:2] if PLAN_LINE_RX.match(lines[0]) and len(lines) > 1 else lines[:1]
    causes = [ln for ln in lines[len(keep):] if CAUSE_LINE_RX.search(ln)]
    keep += causes[:3] + ([causes[-1]] if len(causes) > 3 else [])
    if len(keep) < len(lines):      # the lines left out are kept whole in a side file (fulltext: no silent cut)
        import fulltext as FT
        keep.append("whole output (%d lines): %s" % (len(lines), FT.keep(str(out))))
    return " | ".join(keep)


def tried_unit(text):
    """-> the unit a failed or unconfirmed launch tried, read from detached_helper's own failure line ("LAUNCH FAILED
    <unit>: ..." / "LAUNCH UNCONFIRMED <unit>: ..."), or None when the text names none. A tick launch that failed is
    booked unit=None, but its launch record exists under this unit; booked as `tried`, the hand-act reader knows it as
    the tick's own (RIMMANDRAKE_BOOK_FAILED_TICK_LAUNCHES_THREE_FALSE_HANDS: Gimme Some Slack's in-game launches
    1794831340 and 1794834319 read as hand launches)."""
    m = TRIED_RX.search(str(text or ""))
    return m.group(1) if m else None


def ran(r):
    """False for a run record whose launch failed (systemd-run never started a unit): it worked on nothing, so it is
    neither an in-game or blind run of the visit nor a dead run whose finish never ran (2026-11-16: Gimme Some Slack
    paused hand_run_seen on its own failed launch). Nor did one control refused at launch: no unit was started
    (2026-11-21: slow_chores reaped refused records as "killed: unknown", and their returns bundled the clone the next
    launch had reused; RIMMANDRAKE_FIX_OFFLINE_STEWARD_REFUSED_BY_GAME_A_WALK_HOLD)."""
    return r.get("state") not in ("launch_failed", "refused")


def last_driver(runs, t0, void=()):
    """-> {unit, item, at} of the newest in-game run of a visit opened at t0 (the tick's own or a hand run, 10 min of
    slack as add_ingame's), never a share, a void run or a launch that never ran; None when there is none. Its
    continuation is the tick's own launch at visit_unfinished (design/specs/2026-12-13-tick-carries-stopped-visit-on/
    boundary.md, the-tick-carries-the-last-driver-on)."""
    if t0 is None:
        return None
    them = [r for r in runs or [] if _is_ingame_item(r.get("item")) and not _is_share_item(r.get("item")) and ran(r)
            and r.get("unit") and r["unit"] not in void and isinstance(r.get("at"), (int, float)) and r["at"] >= t0 - 600]
    if not them:
        return None
    r = max(them, key=lambda x: x["at"])
    return {"unit": r["unit"], "item": r.get("item"), "at": r["at"]}


def no_game_runs(units, read=None, now=None, gates=None):
    """-> {unit: {why, reading, returned}} for ended in-game runs: left_open_continue.no_game's reading of each (why set
    when it had no game in its whole life). A first driver carries no continue_games_free; the game its launch names
    (the tick picks only a free game) is read as the game free at its launch, and a record that names no game keeps
    no_game's own reading. A record that cannot be read is left out: no reading, so its stop stands
    (design/specs/2026-12-13-tick-carries-stopped-visit-on/boundary.md, a-first-driver-that-had-no-game-is-a-system-
    failure)."""
    import game_lock as GL
    import left_open_continue as LOC
    read, now = read or DH.read_record, time.time() if now is None else now
    out = {}
    for u in units or []:
        rec = read(u)
        if not isinstance(rec, dict):
            continue
        rec = dict(rec)
        if rec.get("continue_games_free") is None:
            g = rec.get("game") or (rec.get("env") or {}).get("RM_GAME_INSTANCE")
            if not g:
                out[u] = {"why": None, "reading": "its launch named no game, so no game was free for it on record",
                          "returned": bool(rec.get("returned"))}
                continue
            rec["continue_games_free"] = [GL.game_names.show(g)]
        try:
            why, reading = LOC.no_game(rec, rec.get("ended") or now, gates)
        except Exception as e:  # noqa: BLE001  could not look keeps the stop
            why, reading = None, "its no-game reading failed (%s: %s)" % (type(e).__name__, e)
        out[u] = {"why": why, "reading": reading, "returned": bool(rec.get("returned"))}
    return out


def host_killed_runs(units, read=None):
    """-> {unit: {host, result}} for ended in-game runs of another machine whose host reports a kill that stop_resume
    carries on there (detached_helper.stop_resume_may_carry: a kill, not `pipe stop --kill`). This machine holds only a
    stub of such a run; its host's stop_resume is the one that resumes it, with its session and bundle, so the tick asks
    the host's carry step (left_open_continue.carry) and launches no driver of its own. A run of this machine is not
    read here: the tick retries its own killed runs (retriable). Pyrelands visit 6, 2026-12-14: SteveDesktop's driver
    ...1797268204 was killed by the account end's stop at 10:22 AM PST, and the tick read "ended and wrote no record"
    (stopped) while stop_resume resumed it there (RIMMANDRAKE_AFTER_AN_ACCOUNT_SWITCH_THE_OTHER_MACHINE_AND_AN)."""
    read = read or DH.read_record
    out = {}
    for u in units or []:
        rec = read(u)
        he = rec.get("host_end") if isinstance(rec, dict) else None
        if not (isinstance(he, dict) and rec.get("host")):
            continue
        res = str(he.get("result") or "")
        if DH.stop_resume_may_carry(res):
            out[u] = {"host": rec["host"], "result": res}
    return out


def add_ingame(root, mod, f, runs):
    """ingame_live (every mod): the live runs whose item names an in-game run (_is_ingame_item), for the one-driver rule.
    At in-game acceptance also maturation.ingame_facts (visit, exit reading, owed) and ingame_runs, the in-game runs
    started since the visit opened (10 min of slack, as for the blind challenge)."""
    f["ingame_live"] = [r.get("unit") for r in runs or [] if r.get("live") and _is_ingame_item(r.get("item"))]
    f["ingame_games"] = {r.get("unit"): run_game(r) for r in runs or [] if r.get("live") and _is_ingame_item(r.get("item"))}
    f["share_live"] = [r.get("unit") for r in runs or [] if r.get("live") and _is_share_item(r.get("item"))]
    if f.get("stage") != "in_game":
        return f
    f.update(M.ingame_facts(root, mod, deploy_stamp=True))
    f["certificate"] = M.certificate(root, mod, "in_game")
    f["known_red"] = known_red(root, mod)          # cert_wait's red-decider route reads which items owe them
    f["cert_rerun_result"] = rerun_result(mod)     # cert_wait's zero-token rerun reads its last result
    f["cert_rerun_landed"] = rerun_landed(root, f["cert_rerun_result"])
    f["red_seen_replay"] = JC.replayable_red_seen(root, mod, f["certificate"])
    t0 = _ts(f.get("opened"))
    void = RV.active()      # a VOID run worked on nothing the visit counts (run_void.py)
    hand = [r for r in runs or [] if _is_ingame_item(r.get("item")) and ran(r) and not _is_share_item(r.get("item"))
            and r.get("unit") not in void and isinstance(r.get("at"), (int, float)) and t0 is not None
            and r["at"] >= t0 - 600]
    f["ingame_runs"] = [r.get("unit") for r in hand]
    f["visit_last"] = last_driver(runs, t0, void)      # whose continuation the tick starts at visit_unfinished
    # what the ledger says of each ended one: a settled run pauses nothing (decide_ingame's hand_run_seen;
    # design/specs/2026-12-13-stage-six-pauses-records-decide/boundary.md). Read only when one has ended.
    ended = {r["unit"]: {"item": r.get("item"), "at": r["at"]} for r in hand if r.get("unit") and not r.get("live")}
    f["hand_reads"] = M.ledger_hand_runs(root, ended) if ended else {}
    # whether each ended one had a game: a driver that had none ended on a system failure (decide_ingame)
    f["no_game"] = no_game_runs(sorted(ended))
    f["host_killed"] = host_killed_runs(sorted(ended))      # a driver its host's stop_resume carries on (decide_ingame)
    add_share_facts(root, mod, f)
    return f


RANGE_VISIT = "range_live.py visit "     # a test-table command that visits the mod's saved range


def add_share_facts(root, mod, f):
    """visit_decided: the checks with a PASS or FAIL row of the open visit that is not spoiled (live_kinds.spoiled);
    lane_scripts: the checks whose testq block sends them by their own script to the test lane (the visit feed takes
    those). decide_share reads both; a reading that fails sets share_facts_error and leaves visit_decided unset."""
    try:
        n = f.get("visit")
        rows = M.BM.carried_rows(root, mod, n) if n else {}
        f["visit_decided"] = sorted(t for t, r in rows.items() if t and isinstance(r, dict) and r.get("_visit") == n
                                    and str(r.get("verdict") or "").upper() in ("PASS", "FAIL")
                                    and not M.BM.LK.spoiled(r))
        tt, terr = M.read_json(root, mod, "version/test_table.json")
        if tt is None:
            raise ValueError("version/test_table.json: %s" % terr)
        f["lane_scripts"] = sorted(k for k, t in ((tt or {}).get("tests") or {}).items() if isinstance(t, dict)
                                   and isinstance(t.get("testq"), dict) and isinstance(t["testq"].get("check"), dict))
        # a saved-range visit reads the original save bytes on the game that rehearsed the range COMPLETE; on any other
        # game range_live.py visit refuses before a live call (LeaningScrub visit 1, 2026-12-13: a share deployed and
        # launched on ArchBig while the range was INCOMPLETE on Steve1, for two COULD NOT LOOK rows)
        f["range_visit"] = sorted(k for k, t in ((tt or {}).get("tests") or {}).items() if isinstance(t, dict)
                                  and RANGE_VISIT in str(t.get("command") or ""))
        rr, _ = M.read_json(root, mod, "version/range_rehearsal.json")
        f["range_host"] = (rr.get("game") or None) if isinstance(rr, dict) and rr.get("state") == "COMPLETE" else None
    except Exception as e:      # noqa: BLE001  could not look: no share is decided on it, and the row says why
        f.pop("visit_decided", None)
        f["share_facts_error"] = "%s: %s" % (type(e).__name__, e)
    return f


def known_red(root, mod):
    """-> the test table's known_red marks {test: item} (cert_red_decide reads which red deciders an item already owes)."""
    tt, _ = JC.read_table(root, mod)
    return {tid: t["known_red"] for tid, t in ((tt or {}).get("tests") or {}).items()
            if isinstance(t, dict) and isinstance(t.get("known_red"), str)}


def offline_card_open(root, mod):
    """-> True when the Offline build card reads OPEN on a mod the mod-built reading calls BUILT (so the open card is
    the certificate's wait, no unbuilt mod), False when it does not, None when it could not be read (COULD NOT LOOK:
    no rerun is decided on it)."""
    try:
        import mod_built as MB
        built = RC.mod_built(root, mod)
        if built.get("state") != MB.BUILT:
            return False if built.get("state") == MB.NOT_BUILT else None
        st = RC.read_states(root, mod, built=built)["offline_build"][0]
        return None if st == RC.CNL else st == RC.OPEN
    except Exception:       # noqa: BLE001  could not look is neither open nor closed
        return None


def add_cert(root, mod, f):
    """At the offline build waiting on its certificate: the certificate's rows and the test table's known_red marks."""
    f["certificate"] = M.certificate(root, mod, "blind_challenge")
    f["known_red"] = known_red(root, mod)
    f["cert_rerun_result"] = rerun_result(mod)
    f["cert_rerun_landed"] = rerun_landed(root, f["cert_rerun_result"])
    f["red_seen_replay"] = JC.replayable_red_seen(root, mod, f["certificate"])
    return f


def add_blind(root, mod, f, runs):
    """At the blind challenge: maturation.blind_facts (cycle, visit, exit reading, owed) and blind_runs, the runs whose
    item names a blind run (_is_blind_item) that started since the cycle opened (10 min of slack for a launch that beat
    its own advance to origin/main). Any other stage: f unchanged."""
    if f.get("stage") != "blind_challenge":
        return f
    f.update(M.blind_facts(root, mod))
    if f.get("owed") == "exit met" and f.get("cycle") and not f.get("round_not_opened"):
        import judge_beside as JB
        if not JB.cycle_inputs_current(root, mod, f["cycle"], "HEAD"):
            f.update(owed="exit not met", exit=dict(f["exit"], state="not_met",
                     why=["the blind cycle's sealed reading is absent or its judged inputs changed"]))
    # the certificate of the move this reading leads to: an exit met moves the record into in_game, and advance reads
    # judge_certificate --to in_game there (RIMMANDRAKE_REPAIR_GRAFFITI_FORM_REFUSAL_AT_THE_GATE); a cycle to launch
    # reads it --to blind_challenge
    f["certificate"] = M.certificate(root, mod, "in_game" if f.get("owed") == "exit met" else "blind_challenge")
    f["known_red"] = known_red(root, mod)          # cert_wait's red-decider route reads which items owe them
    f["cert_rerun_result"] = rerun_result(mod)     # cert_wait's zero-token rerun reads its last result
    f["cert_rerun_landed"] = rerun_landed(root, f["cert_rerun_result"])
    f["red_seen_replay"] = JC.replayable_red_seen(root, mod, f["certificate"])
    f["cycle_decision"] = cycle_decision(M.load(root, mod) or {})
    f["look_cal"] = look_cal_facts(root)       # decide_blind launches no card look under an uncalibrated brief
    try:        # how each card look of the tick ended (decide_blind reads a STOPPED look by its cause: look_end)
        f["look_ends"] = loop_events(root, mod, "blind_round")
        f["look_rows"] = look_rows(root, mod, "blind_round")
        f["fix_look_rows"] = look_rows(root, mod, "code_fix")      # the judge loop's validation looks (loop_passed)
        f["text_repairs"] = BTR.records(root, mod)      # the bar-text repair runs' records (decide_blind, BTR.route)
    except OSError as e:     # could not look: the stop then says so, never "wrote no record"
        f["look_ends"] = None
        f["look_ends_error"] = "%s: %s" % (type(e).__name__, e)
    t0 = _ts(f.get("opened"))
    void = RV.active()      # a VOID run worked on nothing the cycle counts (run_void.py)
    f["blind_runs"] = [r.get("unit") for r in runs or [] if _is_blind_item(r.get("item")) and ran(r)
                       and r.get("unit") not in void
                       and isinstance(r.get("at"), (int, float)) and t0 is not None and r["at"] >= t0 - 600]
    f["blind_run_at"] = {r.get("unit"): r.get("at") for r in runs or [] if r.get("unit") in f["blind_runs"]}
    if isinstance(f.get("void_run"), dict):     # a voided judge's own session, to resume (decide_blind)
        try:
            f["void_session"] = DH.run_session(f["void_run"]["unit"])
        except Exception as e:      # noqa: BLE001  could not look: the cycle then opens fresh, said
            f["void_session"] = (None, None, "the session could not be read: %s: %s" % (type(e).__name__, e))
    return f


def cycle_decision(rec):
    """-> {"at", "text"} when the move that opened the blind cycle now open (the record's last move into the blind
    challenge) carries a recorded Conductor decision (`maturation.py advance <Mod> --to blind_challenge
    --conductor-decision ...`), else None. That decision allows that one cycle, past the visit's automatic cycles
    (RIMMANDRAKE_DISPATCH_PILOT_HOLDER_RUN_ITSELF_HAND_LAUNCHED_TWICE: GimmeSomeSlack read "auto_spent (cycle 2, 3, 4)"
    after the Conductor opened cycle 5, and the cycle was launched by hand)."""
    if not isinstance(rec, dict) or rec.get("stage") != "blind_challenge":
        return None
    moves = [m for m in rec.get("moves") or [] if isinstance(m, dict) and m.get("to") == "blind_challenge"]
    text = ((moves[-1].get("confirmed") or {}).get("conductor_decision") if moves else None)
    return {"at": moves[-1].get("at"), "text": str(text)} if text else None


def account_gate(sched_path=None, dstate=None):
    """-> (go, why): the Dispatcher's own account pick (its state.json `account_pick`), held only when its rule's `hold`
    list names role_launch and the pick is SWITCH or HOLD, the way the Dispatcher holds a role launch."""
    import control_settings as S
    try:
        if sched_path:
            sch = _read(settings_path(sched_path), {})
        else:
            import dispatcher as D
            sch = D.load_schedule()
        rule = sch.get("account_pick") or {}
        if dstate is None:
            import doorbell
            dstate = _read(os.path.join(doorbell.state_dir(), "state.json"), {})
        key = str((dstate.get("account_pick") or {}).get("key") or UNM)
        state = key.split()[0]
        if rule.get("enabled") and "role_launch" in (rule.get("hold") or []) and state in ("SWITCH", "HOLD"):
            return False, "the Dispatcher's account pick reads %s and its rule holds role launches" % key
        return True, "the Dispatcher's account pick reads %s (hold list %s)" % (key, rule.get("hold"))
    except (S.SettingUnreadable, S.SettingMissing):
        raise
    except Exception as e:  # noqa: BLE001
        return True, "account pick unreadable (%s): the Dispatcher holds nothing on it either" % e


# ---- the decision ---------------------------------------------------------------------------------------------------

def autonomy_book(s, unit, item=None):
    """-> the steward, fixers or holder_road_back book that launched `unit` (or `item`) for this mod, else None.
    RIMMANDRAKE_EXEMPT_STEWARD_RUNS_FROM_BUILDER_PROGRESS_STOP: Graffiti's preflight steward moved it into the offline
    build while still live, and its end was judged as a builder's ("stopped, 33 -> 33")."""
    if not unit and not item:
        return None
    for book in ("steward", "fixers"):
        for e in (s.get(book) or {}).values():
            if isinstance(e, dict) and ((unit and e.get("unit") == unit) or (item and e.get("item") == item)):
                return book
    if any(isinstance(e, dict) and ((unit and e.get("unit") == unit) or (item and e.get("item") == item))
           for e in s.get("holder_road_back") or []):
        return "holder_road_back"
    return None


def _is_repair_run(s, unit, item=None):
    """-> True when `unit` or `item` is a form-repair or fault-loop repair run booked on mod state `s`."""
    if not unit and not item:
        return False
    for book in ("form_repairs", "fault_repairs"):
        for e in (s or {}).get(book) or []:
            if isinstance(e, dict) and ((unit and e.get("unit") == unit) or (item and e.get("item") == item)):
                return True
    return False


def tick_builder(s, unit):
    """-> True when `unit` is a builder the tick launched for this mod (its `launches` or `pilot_launches` book). The
    builder-progress stop guards the tick's own automatic tries; a run launched by another hand (a design reword, an
    exam retake) is no builder of the stage, and its end says nothing about build work
    (RIMMANDRAKE_SPARE_HAND_RUNS_FROM_BUILDER_STOP_REWORD_RAN: ExplosiveKnockback 2026-11-25)."""
    return bool(unit) and any(isinstance(x, dict) and x.get("unit") == unit
                              for book in ("launches", "pilot_launches") for x in s.get(book) or [])


_STOP_RUN = re.compile(r"^run (\S+) ended and ")
_STOP_RENAME = re.compile(r"^run (\S+) ended and refused bar\(s\) (.+) appeared that were not refused before "
                          r"\(a rename is not progress\)$")


def stage3_title(mod, row):
    """The title of a Stage 3 build item: the checks of the bars not runnable, and the mod itself when it has no
    game-side build a game can load (RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME)."""
    ids = row.get("refused_ids") or []
    nb = len([i for i in ids if i not in M.NON_BAR_REFUSALS])
    checks = "the checks for %s bars not runnable" % (
        "%d of the %d" % (len(row["batch"]), nb) if row.get("batch") else "the %d" % nb)
    if "game_side_build" in ids:
        what = "build the mod (code, defs, DLL)%s" % (" and %s" % checks if nb else " and run its checks")
        return "%s Stage 3: %s, offline and on a free game (launched by the Dispatch step)" % (mod, what)
    return "%s Stage 3: build %s, offline (launched by the Dispatch step)" % (mod, checks)


def progressed(w, ids, fp_now):
    """-> (progress?, why). RIMMANDRAKE_DERIVE_CHECKS_FROM_LOCKED_BARS: progress is a refused bar resolved, by ids, not
    a fall in the count: no id may appear that was not refused before (a rename), and a resolved bar whose checks are
    unchanged is a flag flipped. A watch with no ids (an older state) falls back to the count.
    RIMMANDRAKE_SPARE_EXPOSED_BAR_FROM_RENAME_STOP_SLACK_STALLED: a new id is a rename only when the watch's table
    (its `fp`, one entry per bar) never held it. A bar it held that is newly refused (a table fix showed it was never
    runnable) is no rename: the run still progressed when the refused count fell and a resolved bar's checks moved.
    The count must fall, so two runs that trade refusals never pass as progress."""
    was, before = w.get("refused"), w.get("ids")
    n = len(ids) if isinstance(ids, list) else None
    if not isinstance(before, list) or not isinstance(ids, list):
        ok = isinstance(was, int) and isinstance(n, int) and n < was
        return ok, "the refused bars went %s -> %s%s" % (was, n, "" if ok else ", not down")
    new = sorted(set(ids) - set(before))
    gone = sorted(set(before) - set(ids))
    fp0 = w.get("fp") or {}
    # a non-bar refusal (mod_built, game_side_build, table_version) is never in the bar-keyed `fp`: it is newly owed
    # build work, never a rename (RIMMANDRAKE_SPARE_NON_BAR_REFUSAL_FROM_RENAME_STOP_WRECKED: WreckedMachines' builder
    # took 7 refused bars to 0, and mod_built, a clause added after its run, stopped the mod as a "rename")
    renamed = [b for b in new if b not in fp0 and b not in M.NON_BAR_REFUSALS]
    if renamed:
        return False, "refused bar(s) %s appeared that were not refused before (a rename is not progress)" % ", ".join(
            renamed[:6])
    if not gone:
        return False, "the refused bars went %s -> %s, none resolved" % (was, n)
    if new and not len(ids) < len(before):
        return False, "refused bar(s) %s appeared as %s resolved: the refused bars went %s -> %s, not down" % (
            ", ".join(new[:6]), ", ".join(gone[:6]), was, n)
    flipped = [b for b in gone if fp0.get(b) and (fp_now or {}).get(b) == fp0.get(b)]
    if flipped and len(flipped) == len(gone):
        return False, "bar(s) %s turned runnable with their checks unchanged (a flag flipped, not a check built)" % (
            ", ".join(flipped[:6]))
    nb = [b for b in new if b in M.NON_BAR_REFUSALS]
    nbar = [b for b in new if b not in nb]
    return True, "refused bars resolved: %s%s%s" % (", ".join(gone[:6]), (
        "; newly refused, already bars of the table: %s" % ", ".join(nbar[:6])) if nbar else "", (
        "; newly owed, naming no bar: %s" % ", ".join(nb)) if nb else "")


def control_env(mod, stage):
    """-> the env that records a launch's mod and stage in its run record: maturation_now.runs_for_mods places the run
    by it, so the next tick reads the mod live whatever the item is called. The red-decider builder records no stage:
    it works the offline build while the row may stand at a later stage, and a stage switch refusing that launch after
    the tick's own switch check would be booked as its one spent try."""
    return dict({"RM_CONTROL_MOD": mod}, **({"RM_CONTROL_STAGE": stage} if stage else {}))


def own_live(st, facts, record, status=None):
    """-> facts (copied) with each mod's un-ended ledger runs (s["ledger_runs"]) counted live, whatever placement read:
    one live run per mod, as pilot_launch holds it (RIMMANDRAKE_REFUSE_SECOND_HOLDER_WHILE_FIRST_LIVES_FENCED_AGAIN: a
    holder on an item naming no mod read as nothing live, and the next launch's lease fenced it). A voided trial can
    still have a live unit while a cooperative stop is pending. A record that is absent, unreadable or without a
    status is never an end: its unit is live, and named in live_unread."""
    status = status or DH.live_status
    out = dict(facts)
    for mod, f in facts.items():
        if not isinstance(f, dict) or not isinstance(f.get("live_units"), list):
            continue        # an unreadable reading stays one: nothing launches on it already
        live, unread, own = list(f["live_units"]), [], []
        s = (st.get("mods") or {}).get(mod) or {}
        voided = [m["entry"] for m in s.get("voided") or [] if m.get("book") == "ledger_runs"]
        for entry in s.get("blind_auto") or []:
            if entry.get("program_look") and entry.get("unit") and entry["unit"] not in live:
                import control as C
                try:
                    reading = C.run_state("run_" + entry["unit"])
                except C.Unreadable:
                    unread.append(entry["unit"])
                    reading = {"state": "admitted"}
                if reading and reading["state"] in C.LIVE_STATES:
                    live.append(entry["unit"])
        for r in (s.get("ledger_runs") or []) + voided:
            u = r.get("unit")
            if not u or r.get("ended") or u in own:
                continue
            if u in live:
                own.append(u)
                continue
            try:
                rec = record(u)
            except Exception:       # noqa: BLE001  could not look is never "ended"
                rec = None
            # a void's record read as nothing is pruned only when its unit is gone too; a pending cooperative stop's
            # record that one tick cannot read still holds the mod (its unit works on to its stopping point)
            if rec is None and r in voided and status({"unit": u, "status": "running"}) not in ("launching", "running"):
                continue
            if not isinstance(rec, dict) or not rec.get("status"):
                unread.append(u)
            elif status(rec) not in ("launching", "running"):
                continue
            live.append(u)
            own.append(u)
        out[mod] = dict(f, live_units=live, **dict({"own_live": own} if own else {},
                                                  **({"live_unread": unread} if unread else {})))
    return out


def cards_fx(cfg, st, facts, releases, root, fx=None):
    """-> the readers and acts report_cards.observe and read_kill_splits use: the real ones, or a caller's (fx["cards"],
    a selftest's fakes, which stand in whole)."""
    if (fx or {}).get("cards"):
        return fx["cards"]
    return {"order": RC.order_run, "kill": RC.cut_run, "acts": lambda u: RC.run_acts(u, root),
            "session": RC.run_session, "usage": RC.run_usage, "progressed": progressed,
            "order_active": RC.order_active,
            "pipe_off": RC.pipe_off,
            "ceiling": lambda mod: live_ceiling(cfg, st, facts, mod, releases),
            "killed": lambda mod, f, s: sorted(system_killed(f, s))}


def live_ceiling(cfg, st, facts, mod, releases=None, live_usage=None):
    """-> why the spend at the mod's stage has passed the stage ceiling while a run is live there (past the releases
    that its launches used), None when under/no ceiling, or probe_result.could_not_look when unread (no stop order on a
    blind read). The ceiling and its number are his; a passed line reaches the live run as a stop order.
    A live run is counted at its transcript spend (live_usage, default report_cards.run_usage), never at the static
    count beside it: the run view of a live run holds no tokens, so that count is its launch cap, a reservation, and a
    pilot holder's cap is the whole line left (holder_cap). Counted at its cap, one builder alone read 75.1M of a 75M
    line four minutes after its start (RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR). A live run whose
    spend cannot be read is left out of the sum: when the rest passes the line, the stop names it; when only its
    reservation would pass the line, the answer is could-not-look (no stop order on a blind read)."""
    f, s = facts.get(mod) or {}, (st.get("mods") or {}).get(mod) or {}
    stage = f.get("stage")
    if stage not in RELEASE_STAGES:
        return None
    try:
        c = MM.for_mod(cfg, mod)
        if stage == "offline_build":
            spent_map = dict(f.get("stage_runs") or {})
            for x in s.get("launches") or []:
                if x.get("stage") == "offline_build" and x.get("unit") not in spent_map:
                    spent_map[x["unit"]] = (f.get("run_tokens") or {}).get(x["unit"], entry_tokens(x))
            counted_by_unit = _off_ceiling(f, s, spent_map, "offline_build", units=True)
            spent = int(round(sum(counted_by_unit.values())))
        else:
            counted_by_unit = stage_spent(f, stage, [], s, units=True)
            spent = int(round(sum(counted_by_unit.values())))
        used, ceiling = stage_spend(c, mod, stage, spent)
    except Exception as e:       # noqa: BLE001  could not look
        import probe_result as PR
        return PR.could_not_look("stage spend unreadable: %s" % e)
    if not (_amount_ok(ceiling, True) and _amount_ok(used)):
        return None
    # each live run at its transcript spend in place of its static count (its launch cap); an unread one is left out
    lane = set(f.get("lane_units") or ())
    live = [u for u in (f.get("live_units") if isinstance(f.get("live_units"), list) else []) if u not in lane]
    unread, held = [], 0
    usage_reader = live_usage or RC.run_usage
    for u in live:
        counted_u = counted_by_unit.get(u, 0) if _amount_ok(counted_by_unit.get(u)) else 0
        try:
            pts = usage_reader(u)
        except Exception:   # noqa: BLE001  an unreadable live transcript: the run's spend is unknown, not its cap
            pts = None
        if isinstance(pts, list) and pts:
            live_tok = sum(n for _t, n in pts if isinstance(n, (int, float)) and not isinstance(n, bool) and n > 0)
            used += live_tok - counted_u
        else:
            unread.append(u)
            used -= counted_u
            held += counted_u
    used = int(round(used))
    recs = (releases or ([], 0))[0]
    took = s.get("releases_used") or {}
    allow = sum(r["release_tokens"] for r in recs if r.get("id") in took and r.get("mod") == mod
                and r.get("stage") == stage and _amount_ok(r.get("release_tokens"), True))
    if used <= ceiling + allow:
        if unread and used + held > ceiling + allow:
            import probe_result as PR
            return PR.could_not_look("the spend of live run(s) %s could not be read: %s counted without them, under "
                                     "the %s line; their launch caps of %s are a reservation, not a spend"
                                     % (", ".join(unread), wt(used), wt(ceiling), wt(held)))
        return None
    return "%s spent at %s, past the %s ceiling%s%s" % (
        wt(used), M.label(stage), wt(ceiling), " and its releases of %s" % wt(allow) if allow else "",
        " (live run(s) %s unread, not counted)" % ", ".join(unread) if unread else "")


def builder_units(s):
    """-> the units of the mod's builder runs that the tick launched (report_cards.builder_units)."""
    return RC.builder_units(s)


def one_run_fence(facts, rows, launches):
    """The last word on one live ledger run per mod, whatever layer asked for the launch: a run taking a slot on a mod
    whose own ledger run is live (own_live) waits for its end. Before it, a live run that advanced its own mod's stage
    met the next stage's steward there, whose lease fenced it (the steward stages read no live run). -> launches."""
    for row in rows:
        own = (facts.get(row["mod"]) or {}).get("own_live")
        if row.get("beside") and set(own or ()) <= set(row["beside"]):
            continue    # a judge beside the builder run holds no lease of its own, so it fences nothing
        if own and (takes_slot(row) or row.get("whole_job")) and (row["mod"] in launches or row.get("decision") == "slots_full"):
            row.update(decision="live", aut=None, waits_on=", ".join(own), why="%s is live on it: one ledger run per "
                       "mod; it was: %s" % (", ".join(own), row.get("why")))
            row.pop("need", None)
            launches = [m for m in launches if m != row["mod"]]
        unread = (facts.get(row["mod"]) or {}).get("live_unread")
        if unread and row.get("decision") == "live":
            row["why"] = "%s; the run record of %s cannot be read: counted live, never ended" % (
                row.get("why"), ", ".join(unread))
    return launches


LIST_LANE = "list_dispatch"     # detached_helper's next_act_owner on every Workshop Pipeline run


def _beside(answer):
    """True only for a looked answer of False: a lane run that could not be read is held, never free."""
    return bool(answer.ok and answer.value is False)


def _mod_paths(paths, mod):
    import mod_work as MW
    hits = []
    for p in paths:
        m = MW.PATH_RX.match(str(p).strip().strip('"').replace("\\", "/"))
        if m and MW.place(m.groups(), {mod}) == mod:
            hits.append(p)
    return hits


def lane_on_mod_files(unit, mod, record=None, run=None):
    """-> probe_result value(True) when the Workshop Pipeline run `unit` is on `mod`'s files (src/<Tier>/<mod>/, design/concepts/<mod>/): its
    clone's working tree, its commits not on origin/main, or its commits since launch that name its item touch one.
    value(False) when it touches none; could_not_look(cause) for no record, no clone or a git error: held, never free.
    A lane run names its mod by a title word (list_dispatch.mod_of), so one on pipeline code held the mod for nothing.
    The lane launches beside a live mod run with no such guard, so the window a lane run opens before its first mod
    edit is the one it already has (design/specs/2026-11-23-list-dispatch/boundary.md, a-lane-run-on-a-mod-takes-no-mod-slot)."""
    import probe_result as PR
    import time_budget as TB
    run = run or subprocess.run
    try:
        rec = (record or DH.read_record)(unit)
    except Exception as e:       # noqa: BLE001  could not look is held
        return PR.could_not_look("the run record of %s could not be read (%s: %s)" % (unit, type(e).__name__, e))
    clone, item, at = (rec or {}).get("clone"), (rec or {}).get("item"), (rec or {}).get("at")
    if not (clone and os.path.isdir(os.path.join(str(clone), ".git")) and item):
        return PR.could_not_look("%s has no record, no item or no clone on disk (%s)" % (unit, clone))
    reads = [["status", "--porcelain", "--untracked-files=all"],
             ["log", "--format=", "--name-only", "origin/main..HEAD"],
             ["log", "--format=", "--name-only", "--fixed-strings", "--grep", str(item), "HEAD"]
             + (["--since=@%d" % int(at - 3600)] if isinstance(at, (int, float)) else [])]
    paths = []
    for a in reads:
        try:
            r = run(["git", "-C", str(clone)] + a, capture_output=True, text=True, timeout=TB.CALL_S,
                    stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError) as e:
            return PR.could_not_look("git %s in %s: %s: %s" % (a[0], clone, type(e).__name__, e))
        if r.returncode:
            return PR.could_not_look("git %s in %s exited %d: %s" % (a[0], clone, r.returncode, (r.stderr or "")))
        for ln in (r.stdout or "").splitlines():
            ln = ln[3:] if a[0] == "status" else ln
            paths += [x for x in ln.split(" -> ") if x.strip()]
    return PR.value(bool(_mod_paths(paths, mod)))


def _read_only(rec):
    return str(((rec or {}).get("env") or {}).get("RM_READ_ONLY") or "").strip() not in ("", "0")


TITLE_PATH_RX = re.compile(r"(?<![\w.-])(?:src|design|infrastructure|skills|world|observed|tools)[/\\][\w./\\-]+")


def title_paths(title):
    """-> the whole repo paths that a ticket title names (the roots of mod_work.PATH_RX), once each, in order; [] for
    no title. Pure."""
    return list(dict.fromkeys(m.group(0).rstrip(".") for m in TITLE_PATH_RX.finditer(str(title or ""))))


def visit_writers(mod, placed, records, home_of, fast_adds, probe=None, named=None, known_off=()):
    """The reading of the live runs that change a mod (visit_first.py, line 5): it holds the mod's owed visit
    (decide_ingame) and its certificate rerun at every gate (cert_rerun_decide). -> {"writers": [unit],
    "why": {unit: words}, "read_only": [unit], "unread": {unit: cause}}. A live run that the page placed on no mod is a
    writer of `mod` when its item is a fast add of the mod, its item's home is the mod (home_of), its item or a member
    of its work bundle names the mod's files (named(rec) -> paths), or its clone touches the mod's files (probe:
    lane_on_mod_files), whatever its home: a Workshop Pipeline run too (a fresh-reader bundle, home pipeline:read-other,
    landed FlowWorks commits 464e69c624 and dabe3e0b12 under a certificate rerun, 2026-11-28 3:18 to 5:12 PM PST;
    RIMMANDRAKE_HOLD_CERTIFICATE_WHILE_READER_CHANGES_MOD_FILES). A lane run's RM_CONTROL_MOD is a title word, so it
    places nothing (maturation_nonmod.lane_launched); `known_off` are the units gather's own probe read off the mod's
    files (lane_beside): no second probe. A run declared read-only at launch (RM_READ_ONLY) is no writer, and one the
    page placed on the mod is listed in read_only. A probe that could not look is unread: named, never a writer (an
    unrelated run with no clone must not hold a visit for good)."""
    import maturation_nonmod as MNM
    probe = probe or lane_on_mod_files
    out = {"writers": [], "why": {}, "read_only": [], "unread": {}}
    placed, known_off = set(placed or ()), set(known_off or ())
    for rec in records or []:
        unit = rec.get("unit")
        if not unit or (rec.get("live_state") or rec.get("status")) not in ("launching", "running"):
            continue
        if _read_only(rec):
            if unit in placed:
                out["read_only"].append(unit)
            continue
        if unit in placed:
            continue        # placed already: it is in live_units
        lane = MNM.lane_launched(rec)
        said = str((rec.get("env") or {}).get("RM_CONTROL_MOD") or "").strip()
        if not lane and said and said.lower() != "none":
            continue        # its launch placed it on its own mod
        item = str(rec.get("item") or "")
        hits = []
        if named is not None:
            try:
                hits = _mod_paths(named(rec), mod)      # a list; a names reading that fails raises
            except Exception as e:      # noqa: BLE001  the names could not be read: the clone probe still decides
                out.setdefault("names_unread", {})[unit] = "%s: %s" % (type(e).__name__, e)
        if not lane and item in fast_adds:
            why = "%s is a fast add of %s" % (item, mod)
        elif not lane and home_of(item) == mod:
            why = "the home of %s is mod:%s" % (item, mod)
        elif hits:
            why = "its work names %s's files (%s)" % (mod, ", ".join(hits[:3]))
        elif unit in known_off:
            continue
        else:
            r = probe(unit, mod)
            if r is None:
                continue
            if not r.ok:
                out["unread"][unit] = getattr(r, "why", None) or "could not look"
                continue
            if not r.value:
                continue
            why = "its clone changes %s's files" % mod
        out["writers"].append(unit)
        out["why"][unit] = why
    return out


def add_visit_writers(root, out, records=None, ledger=None):
    """gather's step for the advancing mods at in_game, and for a mod at any stage whose certificate refuses only stale
    stamps (its zero-token rerun may start): f["visit_writers"], f["visit_writer_why"], f["read_only_units"],
    f["visit_unread"]. A reading that could not be made is said on the mod (visit_unread_all) and adds no writer: the
    visit then waits only for what the page placed, as before."""
    ing = [m for m, f in out.items() if isinstance(f, dict) and isinstance(f.get("live_units"), list)
           and (f.get("stage") == "in_game" or rerun_key(f.get("certificate"), f.get("red_seen_replay")))]
    if not ing:
        return out
    import visit_first as VF
    try:
        recs = DH.all_records() if records is None else records
        recs = list(recs)
        cache = {}

        def title_of(item, _c=cache):
            if "items" not in _c:
                _c["items"] = (ledger or VF.ledger)()[0]
            return getattr(_c["items"].get(item), "title", None)

        def named(rec, _b={}):
            # the run's own item and, for a work bundle, each member: a bundle on another machine has no record here,
            # so its lead alone is read
            ids = [rec.get("item")]
            bid = str((rec.get("env") or {}).get("RM_WORK_BUNDLE") or "")
            if bid:
                if bid not in _b:
                    import work_bundle as WB
                    got = WB.store_read(bid)    # None: no record in this store (a remote bundle); raises when unreadable
                    _b[bid] = list(got["members"]) if isinstance(got, dict) and isinstance(got.get("members"), list) \
                        else []
                ids += _b[bid]
            return [p for i in dict.fromkeys(x for x in ids if x) for p in title_paths(title_of(i))]

        def home_of(item, _c=cache):
            if "items" not in _c:
                import mod_work as MW
                _c["items"] = (ledger or VF.ledger)()[0]
                _c["mods"] = MW.mods()
            if item not in _c:
                import mod_work as MW
                it = _c["items"].get(item)
                r = MW.reading(it, _c["mods"]) if it is not None else None
                _c[item] = r.get("mod") if isinstance(r, dict) else None
            return _c[item]
        for mod in ing:
            f = out[mod]
            st = VF.mod_state(root, mod)
            vw = visit_writers(mod, f["live_units"], recs, home_of, st["fast_adds"], named=named,
                               known_off=f.get("lane_beside"))
            f.update(visit_writers=vw["writers"], visit_writer_why=vw["why"], read_only_units=vw["read_only"],
                     visit_unread=vw["unread"], **({"names_unread": vw["names_unread"]} if vw.get("names_unread")
                                                   else {}))
    except Exception as e:  # noqa: BLE001 - said, never a launch on a reading that raised
        for mod in ing:
            out[mod]["visit_unread_all"] = "%s: %s" % (type(e).__name__, e)
    return out


def occupancy(facts):
    """-> the live Claude runs on advancing mods that count against mod_pipeline.max_live, or None when any mod's live
    runs cannot be read: an unknown occupancy is never counted as zero (RIMMANDRAKE_RESERVE_CAP_BEFORE_LAUNCH; it used
    to skip a non-list and launch). Excludes Workshop Pipeline lane_units (that lane has its own max_live:
    design/specs/2026-11-23-list-dispatch/boundary.md, a-lane-run-on-a-mod-takes-no-mod-slot) and Codex/Gemini runs
    (mod_pipeline.max_live guards Claude runs on the Claude account:
    RIMMANDRAKE_COUNT_ONLY_CLAUDE_RUNS_AGAINST_MOD_LIVE_CAP)."""
    total = 0
    for f in facts.values():
        cu = claude_live_units(f)
        if cu is None:
            return None
        total += len(cu)
    return total


def no_slot(cfg, live_total, put):
    """True (the row put) when no Claude launch slot is free: max_live reached, or the occupancy unknown (fails closed)."""
    if live_total is None:
        put("slots_unknown", "the live runs of an advancing mod cannot be read, so the live count is unknown; nothing "
            "launches on an unknown occupancy")
        return True
    if live_total >= int(cfg.get("max_live", 2)):
        put("slots_full", "%d live Claude runs on advancing mods, the most is %s" % (live_total, cfg.get("max_live", 2)))
        return True
    return False


def over_ceiling(spent, cap, ceiling, where):
    """-> why the next run may not start, or None; every figure weighted tokens. The cap is reserved before launch:
    spent plus the run's cap must fit the ceiling (RIMMANDRAKE_RESERVE_CAP_BEFORE_LAUNCH: `spent >= ceiling` let USD 59
    of 60 launch a USD 15 run)."""
    if not _num(ceiling):
        return None
    if spent >= ceiling:
        return "%s spent at %s, at or past the %s ceiling" % (wt(spent), where, wt(ceiling))
    if spent + cap > ceiling:
        return "%s spent at %s plus the next run's %s cap passes the %s ceiling" % (wt(spent), where, wt(cap),
                                                                                   wt(ceiling))
    return None


def releases_path():
    return os.path.join(sdir(), "releases.jsonl")


def _amount_ok(v, positive=False):
    return _num(v) and (v > 0 if positive else v >= 0)


def release_tokens(r):
    """-> the release record with read_tokens/release_tokens (ints, weighted_v2), or None. A record written before
    2026-11-26 holds read_usd/release_usd (list dollars): it converts through role_launch.list_usd_to_weighted, the
    one legacy rate, and is a whole record, not a malformed one."""
    if not isinstance(r, dict):
        return r
    if "read_tokens" in r or "release_tokens" in r:
        return r
    if _amount_ok(r.get("read_usd")) and _amount_ok(r.get("release_usd"), True):
        return dict(r, read_tokens=RL.list_usd_to_weighted(r["read_usd"]),
                    release_tokens=RL.list_usd_to_weighted(r["release_usd"]))
    return r


def release_ok(r):
    """Is one parsed releases.jsonl line (after release_tokens) a whole release record?"""
    return (isinstance(r, dict) and all(isinstance(r.get(k), str) and r[k].strip() for k in ("id", "ts", "mod", "by", "why"))
            and r.get("stage") in RELEASE_STAGES and _amount_ok(r.get("read_tokens"))
            and _amount_ok(r.get("release_tokens"), True))


def read_releases(path=None):
    """-> (records, malformed count). No file is no release; a line that is not a whole record is counted, never used."""
    recs, bad = [], 0
    try:
        with open(path or releases_path(), encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except FileNotFoundError:
        return recs, 0
    for line in lines:
        if not line.strip():
            continue
        try:
            r = release_tokens(json.loads(line))
        except ValueError:
            r = None
        if release_ok(r):
            recs.append(r)
        else:
            bad += 1
    return recs, bad


def release_cmd(mod, stage, spent, cap, ceiling):
    need = max(1, int(-(-(spent + cap - ceiling) // 1)))
    return ('python3 src/RimMandrake/rimflow/maturation_dispatch.py release %s --stage %s --read-tokens %d --tokens %d '
            '--why "..."' % (mod, stage, int(round(spent)), need))


# over_ceiling's words, in dollars before 2026-11-16 and in weighted tokens since: a stop written before the flag
CEILING_WHY = re.compile(r"^(USD [0-9.]+|≈[0-9.]+[kM]? weighted tokens) spent at ")


def ceiling_stop(stop):
    """Is this stop the ceiling's (lifted by a release)? By its flag, or a legacy stop in over_ceiling's words; never a
    substring: a progress stop naming a bar with "ceiling" in it is not one (RIMMANDRAKE_MATCH_CEILING_STOP_BY_FLAG_NOT_SUBSTRING)."""
    return bool(stop) and bool(stop.get("ceiling") or CEILING_WHY.match(str(stop.get("why") or "")))


# The stages whose ceiling a builder model pin scales (item RIMMANDRAKE_PRICE_CEILING_AND_DESIGNER_TOKENS_FOR_PINNED_MODEL;
# design/specs/2026-11-19-mod-model-pin/boundary.md): every run of the offline build is a builder on the pin, and a
# weighted token weighs the pin's price, so the ceiling is scaled as the build caps are and stops at the same amount of
# work. The blind challenge and in-game acceptance keep the shipped ceiling: their judge and live driver are never
# pinned, and those runs spend most of those stages.
PIN_PRICED_STAGES = ("offline_build",)


def stage_spend(cfg, mod, stage, spent):
    """-> (the stage's spend, its ceiling) in weighted tokens, through the mod's weighted-token account for the stage
    in the control store (`pipe set|add|reset|limit <Mod> spend_<stage> ...`, PC.SPEND_RES): every ceiling reader (the
    gate, the killed-run refund, a pilot holder's cap) asks this, never stage_ceiling_tokens itself. A stage with no
    account, no ceiling or no readable spend reads the pipeline's own numbers. A pinned mod's ceiling at a
    PIN_PRICED_STAGES stage is stage_ceiling_tokens times the pin's price ratio (mod_model.for_mod, from the tick's read
    of the pins or the store's now); a Conductor's `pipe limit` on the mod stands as typed."""
    ceiling = cfg.get("stage_ceiling_tokens")
    if stage in PIN_PRICED_STAGES and _amount_ok(ceiling, True):
        import control as C
        try:
            pin = MM.for_mod(cfg, mod).get("_pin")
        except C.Unreadable as e:   # the pins, as the account below: could not look is said, never "unpinned"
            raise PC.Unreadable("the control store: %s" % e)
        if pin:
            ceiling = int(round(MM.scaled(ceiling, pin["model"])))
    if stage not in PC.SPEND_RES or not _amount_ok(ceiling, True) or not _amount_ok(spent):
        return spent, ceiling
    return (PC.used(mod, PC.SPEND_RES[stage], int(round(spent))),
            PC.limit(mod, PC.SPEND_RES[stage], int(round(ceiling))))


def live_growth(r, units):
    """-> the weighted tokens that the runs live at release r spent since its read (now, in units: {unit: counted
    tokens}, less what each held in r["live"]), or 0 when the record names no live run or units is not read. A run
    live at the release that is counted no more (void) gives its whole read back (a negative growth). Page
    design/specs/2026-11-29-release-live-run/boundary.md (RIMMANDRAKE_KEEP_CEILING_RELEASE_VALID_WHILE_LIVE_RUN_SPENDS)."""
    live = r.get("live")
    if not isinstance(live, dict) or not isinstance(units, dict):
        return 0
    return int(round(sum((units.get(u) if _num(units.get(u)) else 0) - t for u, t in live.items() if _num(t))))


def ceiling_gate(cfg, s, mod, stage, spent, cap, where, releases, units=None):
    """-> (why the next run may not start, or None; the release record id that lets it start past the ceiling, or
    None). releases: read_releases()'s (records, malformed); s: the mod's state (its releases_used); units: the stage's
    counted spend by run ({unit: weighted tokens}), which lets a release that names its live runs (r["live"]) stay a
    reading of the spend while those runs spend on (live_growth): its read and its size are both taken at its read."""
    spent, ceiling = stage_spend(cfg, mod, stage, spent)      # weighted tokens
    over = over_ceiling(spent, cap, ceiling, where)
    if not over:
        return None, None
    recs, bad = releases or ([], 0)
    used = s.get("releases_used") or {}
    mine = [r for r in recs if r["mod"] == mod and r["stage"] == stage]
    fresh = [r for r in mine if r["id"] not in used]
    at_read = {r["id"]: spent - live_growth(r, units) for r in fresh}     # the spend now, less the live runs' growth
    stale = [r for r in fresh if abs(r["read_tokens"] - at_read[r["id"]]) > READ_SLACK]
    fit = [r for r in fresh if r not in stale and at_read[r["id"]] + cap <= ceiling + r["release_tokens"]]
    if fit:
        return None, fit[-1]["id"]
    notes = []
    if mine and not fresh:
        notes.append("its release is spent")
    if stale:
        notes.append("a release read %s, the spend is now %s" % (wt(stale[-1]["read_tokens"]), wt(spent)))
    if len(fresh) > len(stale):
        notes.append("a release of %s does not cover the next run's cap" % wt([r for r in fresh if r not in stale][-1]
                                                                             ["release_tokens"]))
    if bad:
        notes.append("%d malformed release line(s) ignored" % bad)
    return "%s%s; release it: %s" % (over, " (%s)" % "; ".join(notes) if notes else "",
                                     release_cmd(mod, stage, spent, cap, ceiling)), None


def void_units(f, s):
    """-> the units whose spend does not count toward the stage ceiling: a standing hand void, an entry the mod's
    `voided` list holds (hand or void_system), and a run killed before it wrote a result (f["killed"]). The owner, by
    card 2026-11-18 11:06 AM PST (design/specs/2026-11-18-pipeline-control-surface/03-merged.md, Rulings 1): a void
    run's spend "Does not count": the ceiling measures what the mod cost on its merits; the system-fault alarm
    catches a fault loop (run_void.py). An in-game run that had no game in its life (f["no_game"], why set) ended on a
    system failure too (a-first-driver-that-had-no-game-is-a-system-failure)."""
    out = set(RV.active()) | set((f or {}).get("killed") or {})
    out |= {m.get("unit") for m in (s or {}).get("voided") or [] if m.get("unit")}
    out |= {u for u, r in ((f or {}).get("no_game") or {}).items() if isinstance(r, dict) and r.get("why")}
    return out


def system_killed(f, s):
    """-> the units that a system kill or the report cards' cut ended: killed before a result (f["killed"]), voided as a
    system fault (run_void's void_system class), or cut (s["cut"]). A hand void is not one: it stays off whole."""
    out = set((f or {}).get("killed") or {}) | set(((s or {}).get("cut") or {}))
    out |= {m.get("unit") for m in (s or {}).get("voided") or [] if m.get("unit") and m.get("class") == "void_system"}
    return out


def arrivals(rec):
    """-> {stage: epoch} the mod's latest arrival at each stage: its newest move into it from another stage (a cycle or
    visit opened inside the stage, a road back from == to, is not an arrival), else the record's since for its stage."""
    out = {}
    for mv in (rec or {}).get("moves") or []:
        t = _ts(mv.get("at"))
        if t is not None and mv.get("to") and mv.get("from") != mv.get("to"):
            out[mv["to"]] = max(out.get(mv["to"], t), t)
    t = _ts((rec or {}).get("since"))
    if t is not None and (rec or {}).get("stage") and rec["stage"] not in out:
        out[rec["stage"]] = t
    return out


def _off_ceiling(f, s, spent, stage=None, units=False, ats=None):
    """Drop the void units, and every run started before the mod's latest arrival at the stage (it was spent on an
    earlier pass: RIMMANDRAKE_TRACE_SLACK_STAGE_SIX_SPEND_BEFORE_FIRST_VISIT), from {unit: weighted tokens}; -> (kept,
    void), each an int, or with units=True the kept {unit: weighted tokens}. An unread arrival counts every run.
    ats: {unit: launch epoch} of this step's own book entries, for a unit runs_seen does not hold (a card look)."""
    came = (f.get("arrived") or {}).get(stage)
    at = dict(ats or {})
    at.update({r.get("unit"): r.get("at") for r in f.get("runs_seen") or []})
    if came is not None:
        spent = {u: v for u, v in spent.items() if not (isinstance(at.get(u), (int, float)) and at[u] < came)}
    void = void_units(f, s) | set(((s or {}).get("cut") or {}))
    # a system kill (or the cut of a run that took no stop order) gives back only the act in flight: the tokens of its
    # completed acts stay on the stage (report_cards.kill_split, read before decide; his answer of 2026-12-01). A split
    # read UNMEASURED gives back nothing; a kill whose split is not read yet is off whole, as before. A hand void stays
    # off whole.
    sk, split = system_killed(f, s), (s or {}).get("kill_split") or {}
    kept = {u: (n if u not in void else RC.counted_after_kill(n, split[u]) if u in sk and u in split else 0)
            for u, n in spent.items()}
    if units:
        return {u: kept[u] for u in spent if u not in void or kept[u]}
    v = int(round(sum(n - kept[u] for u, n in spent.items() if u in void)))
    return int(round(sum(kept.values()))), v


def entry_tokens(x):
    """-> a launches entry's cap in weighted tokens: cap_tokens (since 2026-11-26), else a legacy entry's cap (list
    dollars, the launch's budget) through role_launch.list_usd_to_weighted, else 0."""
    if _num(x.get("cap_tokens")):
        return int(x["cap_tokens"])
    return RL.list_usd_to_weighted(x["cap"]) if _num(x.get("cap")) else 0


def _entry_non_claude(x):
    """True when a book entry ran on Gemini or Codex: its provider, its whole_job mark or its unit's prefix."""
    return bool(_is_non_claude_provider(x.get("provider")) or x.get("whole_job")
                or str(x.get("unit") or "").startswith(NON_CLAUDE_UNIT_PREFIXES))


def _book_spent(f, ours):
    """-> ({unit: weighted tokens}, {unit: launch epoch}, [units counted at their cap]) of this step's own book entries
    that the status page has not placed: each at its measured run_tokens, else 0 for a Gemini or Codex job (it spends
    no weighted Claude tokens; its own provider's spend is its job record's), else its cap, a reservation read
    UNMEASURED. A killed attempt a retry replaced is counted the same way, at no launch time of its own."""
    spent, ats, capped = {}, {}, []
    rt = f.get("run_tokens") or {}
    for x in ours or []:
        for u in [x.get("unit")] + list(x.get("killed_before") or []):
            if not u or u in spent:
                continue
            if u in rt:
                spent[u] = rt[u]
            elif _entry_non_claude(x) or is_non_claude_unit(u):
                spent[u] = 0
            else:
                spent[u] = entry_tokens(x)
                if spent[u]:
                    capped.append(u)
        if x.get("unit") and _num(x.get("at")):
            ats.setdefault(x["unit"], x["at"])
    return spent, ats, capped


def stage_spent(f, stage, ours, s=None, both=False, units=False):
    """-> weighted tokens spent at this stage on the mod's merits: every run the status page placed in its box
    (view_tokens: its weighted_v2 tokens, else legacy dollars converted, else its cap), plus this step's own launches
    there not yet placed (_book_spent: measured tokens, else 0 for a Gemini or Codex job, else their cap), less every
    VOID run (void_units; shown apart as void spend) and every run or launch from before the mod's arrival at the stage.
    both=True -> (counted, void); units=True -> the counted {unit: weighted tokens}.
    Ignition, 2026-12-07T00:06Z: the blind challenge read 100.0M of 100.0M with an empty box: two card-look entries at
    their 50M caps, one from visit 0.1.0 before the arrival (card looks are not in runs_seen, so its start was never
    read) (RIMMANDRAKE_FIX_STAGE_SPEND_CHARGES_GEMINI_JOB_ITS_WHOLE_CAP)."""
    spent = dict((f.get("box_runs") or {}).get(M.COL[stage]) or {})
    book, ats, _capped = _book_spent(f, ours)
    for u, n in book.items():
        spent.setdefault(u, n)
    if units:
        return _off_ceiling(f, s, spent, stage, units=True, ats=ats)
    kept, void = _off_ceiling(f, s, spent, stage, ats=ats)
    return (kept, void) if both else kept


def unmeasured_units(f, stage, ours, s=None):
    """-> the units that stage_spent counts at their launch cap, no tokens read (UNMEASURED), sorted: a ceiling stop
    names them, so the Conductor reads a reservation apart from a spend."""
    _book, _ats, capped = _book_spent(f, ours)
    box = (f.get("box_runs") or {}).get(M.COL[stage]) or {}
    kept = stage_spent(f, stage, ours, s, units=True)
    reserved = (set(capped) - set(box)) | (set(f.get("unmeasured_runs") or []) & set(box))
    return sorted(u for u in reserved if kept.get(u))


REFUND_STAGE = {"blind_challenge": "4+5", "in_game": "6"}       # maturation_convergence's stage keys


def refund(cfg, s, f, stage, used, cap, unit):
    """-> (refund, why not). The Conductor's judgement of 2026-11-15 12:25 PM PST, as a rule: "cycle 3 was killed
    mid-run by the account switch, not failed ... The mod is converging." A run KILLED from outside before it wrote a
    result (f["killed"]) bought no judging, yet its tokens stay charged to the stage; when they alone hold its own
    retry at the ceiling, the tick gives them back once: the amount still missing, never more than that run spent,
    never twice for one run, and not while the stage reads DIVERGING. Any other release stays the Conductor's hand."""
    if not unit or unit not in (f.get("killed") or {}):
        return None, ""
    if unit in void_units(f, s):    # its tokens are already off the ceiling (void spend): nothing to give back
        return None, ""
    if unit in (s.get("refunds") or {}):
        return None, "; the killed run %s was refunded once already" % unit
    used, ceiling = stage_spend(cfg, f.get("mod"), stage, used)
    spent = (f.get("run_tokens") or {}).get(unit)
    if not (_amount_ok(spent, True) and _amount_ok(ceiling, True)):
        return None, ""
    need = int(round(used + cap - ceiling))
    if need > spent + READ_SLACK:
        return None, "; the killed run %s spent %s, less than the %s missing" % (unit, wt(spent), wt(need))
    word = (s.get("convergence") or {}).get(REFUND_STAGE.get(stage)) or UNM
    if word == "DIVERGING":
        return None, "; no refund of the killed run %s's tokens while the stage reads DIVERGING" % unit
    return {"unit": unit, "stage": stage, "read_tokens": int(round(used)), "tokens": max(need, 1), "spent": spent,
            "word": word}, ""


def book_refunds(st, rows, now, path=None):
    """Each refund a launch used becomes one release record (marked auto, by RUNNER, a delegated call: the daily
    digest reads the same file), spent at once; the killed run is marked refunded. -> the record ids."""
    out = []
    for r in rows:
        ref = r.get("refund")
        if not ref or r.get("decision") != "launched":
            continue
        rec = {"ts": dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "mod": r["mod"],
               "stage": ref["stage"], "by": "RUNNER", "read_tokens": int(ref["read_tokens"]),
               "release_tokens": int(ref["tokens"]), "auto": True,
               "why": "delegated: killed-run refund: run %s was killed from outside before it wrote a result (not a "
                      "failed run); %s of the %s charged for it is given back once so the same %s can "
                      "finish; the stage's convergence reads %s (the Conductor's rule of 2026-11-15, "
                      "RIMMANDRAKE_REFUND_KILLED_RUN_DOLLARS_AT_THE_CEILING)" % (
                          ref["unit"], wt(ref["tokens"]), wt(ref["spent"]),
                          "cycle" if ref["stage"] == "blind_challenge" else "visit", ref["word"])}
        rec["id"] = "rel-%s" % hashlib.sha1(json.dumps(rec, sort_keys=True).encode()).hexdigest()[:12]
        with open(path or releases_path(), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
        s = st["mods"][r["mod"]]
        s.setdefault("releases_used", {})[rec["id"]] = {"at": now, "stage": ref["stage"], "tokens": ref["read_tokens"],
                                                         "unit": r.get("unit")}
        s.setdefault("refunds", {})[ref["unit"]] = {"at": now, "tokens": rec["release_tokens"], "release": rec["id"]}
        r["why"] = "%s; killed-run refund %s (%s)" % (r.get("why"), rec["id"], wt(rec["release_tokens"]))
        out.append(rec["id"])
    return out


RAISE_HEAD = "CEILING SPENT, A GAME SITS FREE (RAISE FIRST)"


def ceiling_free_game(cfg, row, stage, cap, game, checks, releases):
    """The ceiling refused a run at `stage` while `game` is free and `checks` are owed: row["ceiling_raise"], which
    raise_ceilings writes as ONE Conductor log line per key (mod, stage, ceiling, count of release records there). Page
    design/specs/2026-11-29-ceiling-raise-free-game/boundary.md (RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE:
    the FlowWorks Stage 6 ceiling held its share run for hours on 2026-11-28 while ArchSmall sat free)."""
    mod = row["mod"]
    spent, ceiling = stage_spend(cfg, mod, stage, row.get("stage_tokens"))
    if not (_amount_ok(spent) and _amount_ok(ceiling, True)):
        return None
    n = len([r for r in (releases or ([], 0))[0] if r.get("mod") == mod and r.get("stage") == stage])
    row["ceiling_raise"] = {"mod": mod, "stage": stage, "game": game, "checks": list(checks),
                            "spent": int(round(spent)), "ceiling": int(round(ceiling)),
                            "release": release_cmd(mod, stage, spent, cap, ceiling),
                            "key": "%s|%s|%d|%d" % (mod, stage, int(round(ceiling)), n)}
    return row["ceiling_raise"]


def raise_ceilings(st, rows, now, rd, fx=None):
    """An applied tick's step: each row's ceiling_raise (ceiling_free_game) is ONE line in the Conductor log, head
    RAISE_HEAD, with the free game, the owed checks and the release command, once per key (st["ceiling_raised"]); every
    tick's reading lists the raises that stand (rd["ceiling_raise"])."""
    raised = st.setdefault("ceiling_raised", {})
    out = []
    for r in rows:
        cr = r.get("ceiling_raise")
        if not isinstance(cr, dict) or not cr.get("key"):
            continue
        out.append(cr)
        if cr["key"] in raised:
            continue
        ch = cr.get("checks") or []
        text = ("%s at %s: the stage ceiling is spent (%s of %s) and %s is FREE, with %d owed check(s) (%s). Release "
                "it or say why not: %s" % (cr["mod"], M.label(cr["stage"]), wt(cr["spent"]), wt(cr["ceiling"]),
                                           _GN.show(cr["game"]), len(ch), ", ".join(ch[:8]) + (", ..." if len(ch) > 8
                                                                                           else ""), cr["release"]))
        import handoff_record as HR
        rec, _ = HR.shadow_write({"writer": "maturation_dispatch", "ticket": "none", "about": "mod:" + cr["mod"],
                                  "kind": "stage ceiling spent while a game sits free", "outcome": "alarm",
                                  "reason": "-", "evidence": "mod:" + cr["mod"],
                                  "text": "%s: %s" % (RAISE_HEAD, text)}, now=now)
        DH.conductor_line(text, now, path=(fx or {}).get("conductor_log"), head=RAISE_HEAD, owed=HR.old_line_owed(rec))
        raised[cr["key"]] = {"at": now, "game": cr["game"]}
    rd["ceiling_raise"] = out
    return out


def reserve_refused(cfg, f, row, put, cap, stage, ours, s=None, releases=None, killed=None):
    """The ceiling at the blind challenge and in-game acceptance, as at the offline build: True (the row put) when the
    stage's spend plus this run's cap passes stage_ceiling_tokens. Read every tick, never stored: raising the ceiling or a
    Conductor's release (`release`) lifts it, the release once. killed: the killed run this launch retries, if any
    (refund)."""
    spent, void = stage_spent(f, stage, ours, s, both=True)
    row["stage_tokens"] = spent
    if void:
        row["void_tokens"] = void      # shown apart: off the ceiling by his card of 2026-11-18
    units = stage_spent(f, stage, ours, s, units=True)
    live = f.get("live_units") if isinstance(f.get("live_units"), list) else []
    # the live runs' counted spend: a release made from this reading names them (release-live-run boundary page)
    row["stage_live"] = {u: int(round(n)) for u, n in units.items() if u in live and _num(n)}
    over, rid = ceiling_gate(cfg, s or {}, row["mod"], stage, spent, cap, M.label(stage), releases, units=units)
    if over:
        ref, why_not = refund(cfg, s or {}, f, stage, spent, cap, killed)
        if ref:
            row["refund"] = ref
            return False
        over += why_not
        cap_read = unmeasured_units(f, stage, ours, s)
        if cap_read:        # said before the release command, which ends the line
            said = "; %s of it is launch caps read UNMEASURED (no tokens read): %s" % (
                wt(sum(units.get(u) or 0 for u in cap_read)), ", ".join(cap_read))
            head, sep, tail = over.partition("; release it: ")
            over = head + said + sep + tail
        put("ceiling", over, "the ceiling, %s; nothing more launches on it until the Conductor reads the spend" % over)
        return True
    if rid:
        row["release"] = rid
    return False


def decide(cfg, st, facts, now, account=(True, ""), bridge=None, releases=None, fx=None):
    """-> (rows, launches). Reads live steering settings, mutates st (watch, stop, owed_since), and returns one row per
    advancing mod and the mods to launch, in list order. Never launches on a mod twice in one tick, and at most one
    in-game run in all. bridge(purpose) -> (takeable, why) is asked only for an in-game launch otherwise decided."""
    rows, launches = [], []
    mods = st.setdefault("mods", {})
    facts = place_drivers(cfg, st, facts, fx)       # each live driver sits on the game its lock names (idempotent)
    cfg = base = dict(cfg, _unplaced=unplaced_whys(facts),
                      _deploy_first=dict(game_deploy_first(st, now, cfg.get("advancing")), **(cfg.get("_reserved") or {})))
    live_total = occupancy(facts)
    drivers, games_of = game_drivers(st, facts, fx)
    for mod in cfg.get("advancing") or []:
        f = facts.get(mod) or {"stage": UNM}
        s = mods.setdefault(mod, {})
        ids = M.refused_ids(f) if f.get("stage") == "offline_build" else None
        n = len(ids) if ids is not None else None
        row = {"mod": mod, "stage": f.get("stage", UNM), "owed": f.get("owed"), "refused": n,
               "refused_ids": ids, "live": f.get("live_units"), "hand_steps": f.get("hand_steps"),
               "bar_fp": f.get("bar_fp")}
        if isinstance(f.get("live_units"), list):
            nc_live = [u for u in f["live_units"] if is_non_claude_unit(u, f)]
            if nc_live:
                row["non_claude_live"] = nc_live
            far = far_live(f)
            if far:
                row["far_live"] = far
            queued = queued_whole_jobs(f)
            if queued:
                row["whole_queued"] = queued
        if f.get("version"):
            row["version"] = f["version"]
        rows.append(row)

        def put(decision, why, need=None):
            # every tick line names a game by its name, ArchBig or ArchSmall (game_names.name_text), never "game a"
            row["decision"], row["why"] = decision, _GN.name_text(why) if isinstance(why, str) else why
            if need:
                row["need"] = "%s: %s" % (mod, _GN.name_text(need))
        put.row = row
        gone = withdraw_moot_repairs(s, f, now)     # a certificate refusal that no longer stands owes no repair run
        if gone:
            row["repair_withdrawn"] = gone

        try:
            prov = build_provider(base, mod)
            sprov = steward_provider(base, mod)
            blprov = blind_provider(base, mod)
            igprov = in_game_provider(base, mod)
        except ValueError as e:
            put("provider_unknown", str(e), str(e))
            continue
        row["build_provider"] = prov
        row["steward_provider"] = sprov
        row["blind_provider"] = blprov
        row["in_game_provider"] = igprov
        try:    # the mod's own settings: a pinned mod's builders on its model, their caps scaled (mod_model.for_mod)
            cfg = MM.for_mod(base, mod)
        except KeyError as e:       # role_launch.UnknownModel: a pin it cannot price launches nothing, said by name
            put("model_unknown", str(e), "its builder model pin cannot be priced (%s); `pipe model %s default` lifts it"
                % (e, mod))
            continue
        cap = cfg.get("cap_tokens")
        cap_ok = isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0
        if cfg.get("_pin"):
            row["pin"] = cfg["_pin"]
        if f.get("stage") == "blind_challenge":
            bench(st, [mod], now)
            s.pop("watch", None)
            if decide_blind(cfg, s, f, row, put, now, account, live_total, releases, fx=fx):
                # a zero-token rerun, a non-Claude whole job, or a look riding beside a live builder run takes no Claude slot
                if live_total is not None and not (row.get("cert_rerun_key") or row.get("beside") or row.get("whole_job")):
                    live_total += 1
                launches.append(mod)
            continue
        if f.get("stage") == "in_game":
            bench(st, [mod], now)
            s.pop("watch", None)
            if decide_ingame(cfg, s, f, row, put, now, account, live_total, drivers, bridge, releases, games_of, fx=fx):
                if row.get("carry_on"):             # the driver carried on keeps its own game; it may take a slot
                    if live_total is not None:
                        live_total += 1
                elif row.get("cert_reds"):            # the offline builder on red deciders: a Claude slot if Claude, no game
                    if live_total is not None and not row.get("whole_job"):
                        live_total += 1
                elif not row.get("cert_rerun_key"):     # a zero-token rerun takes no run slot and drives no game
                    if live_total is not None and not (row.get("game_deploy_start") or row.get("whole_job")):
                        live_total += 1      # a deploy unit or non-Claude whole job drives a game, no Claude slot
                    drivers.append("(this tick: %s)" % mod)
                    games_of[drivers[-1]] = row.get("game", "a")
                launches.append(mod)
            continue
        if f.get("stage") != "offline_build":
            bench(st, [mod], now)
            s.pop("watch", None)
            if f.get("stage") == "pre_human" and f.get("offline_card_open") is True:
                # the walk brief waits on the open Offline build card; a certificate that refuses only stale stamps
                # gets the one zero-token rerun of the earlier gates (same book, key and tries), nothing live but that
                # rerun itself. Anything else stays not_offline, and the autonomy layer reads cards_open.
                live = f.get("live_units")
                mine = (s.get("cert_rerun") or {}).get("unit") if isinstance(s.get("cert_rerun"), dict) else None
                if isinstance(live, list) and all(u == mine for u in live) and isinstance(f.get("certificate"), dict) \
                        and not f["certificate"].get("ok", True) \
                        and cert_rerun_decide(cfg, s, f, row, put, now, to="blind_challenge",
                                              what="the walk brief (the Offline build card)",
                                              why=None, fix=None) in ("launch", "decided"):
                    if row.get("cert_rerun_key"):
                        launches.append(mod)    # zero tokens: no run slot, no game
                    continue
            put("not_offline", "stands at %s; only the offline build, the blind challenge and in-game acceptance "
                "launch from here%s" % (
                f.get("stage"), " (the Designer stays his)" if f.get("stage") in (UNM, "designer", "intake") else ""))
            continue
        live = f.get("live_units")
        if not isinstance(live, list):
            put("blind", "the detached-run records could not be read; nothing launches on a blind reading",
                "the run records are unreadable, so the Dispatch step launches nothing on it")
            continue
        if f.get("whole_job_unread") and (prov != DEFAULT_BUILD_PROVIDER or s.get("whole_job")):
            put("blind", "the whole-job records could not be read (%s); nothing launches on a blind reading"
                % f["whole_job_unread"],
                "the whole-job records are unreadable (%s), so the Dispatch step launches nothing on it"
                % f["whole_job_unread"])
            continue
        whole_live = f.get("whole_live") or []
        whole_live_by_unit = {x["unit"]: x for x in whole_live if isinstance(x, dict) and x.get("unit")}
        if live:
            w = s.get("watch")
            wl = whole_live_by_unit.get(live[0])
            wl_item = wl.get("item") if wl else None
            is_non_builder = bool(autonomy_book(s, live[0], wl_item) or _is_repair_run(s, live[0], wl_item))
            if not w or w.get("unit") not in live:
                if wl and not is_non_builder:
                    s["watch"] = {"unit": live[0], "refused": n, "ids": ids, "at": now, "fp": f.get("bar_fp"),
                                  "ours": True, "whole_job": True, "provider": wl.get("provider") or prov,
                                  "item": wl.get("item"), "attempt": wl.get("attempt")}
                else:
                    s["watch"] = {"unit": live[0], "refused": n, "ids": ids, "at": now, "fp": f.get("bar_fp"),
                                  "ours": any(x.get("unit") == live[0] for x in s.get("launches") or [])}
            if wl and not is_non_builder:
                prev_wj = s.get("whole_job") if isinstance(s.get("whole_job"), dict) else {}
                fails_prev = prev_wj.get("fails", 0) if prev_wj.get("item") == wl.get("item") else 0
                s["whole_job"] = {"item": wl.get("item"), "provider": wl.get("provider") or prov,
                                  "unit": live[0], "attempt": wl.get("attempt"), "host": wl.get("host"),
                                  "state": "sent", "at": prev_wj.get("at") or now, "refused": s["watch"]["refused"],
                                  "ids": s["watch"]["ids"], "fp": s["watch"].get("fp"), "fails": fails_prev}
            bench(st, [mod], now)
            if f.get("owed") == "ready to advance" and set(live) <= builder_units(s):
                # a stage is a report card: the Offline build card's exit is met while its builder run lives; the
                # program completes the card (autocard), and the run goes on to the next card: nothing launches on the
                # mod and nothing stops (RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT)
                row["beside"] = list(live)
                put("ready", "every exit test passes, read beside the live builder run %s, which goes on" % ", ".join(
                    live))
                continue
            if wl:
                put("live", "%s (%s whole job on %s) is live on it (refused bars %s when first seen)" % (
                    live[0], wl.get("provider") or prov, _GN.show_machine(wl.get("host") or "Archmagi"), s["watch"]["refused"]))
            else:
                put("live", "%s is live on it (refused bars %s when first seen)" % (", ".join(live), s["watch"]["refused"]))
            continue
        whole_queued = f.get("whole_queued") or []
        if whole_queued:
            bench(st, [mod], now)
            q = whole_queued[0]
            qprov = q.get("provider") or prov
            qwhy = q.get("why") or "waiting for pickup"
            avail_q, details_q = check_provider_hosts(cfg, mod, qprov, fx)
            if not avail_q:
                stop_why = ("build provider %s has no room and no sign-in on any permitted host (%s); "
                            "not falling back to Claude" % (qprov, details_q or qwhy))
                row["provider_stop"] = {"mod": mod, "provider": qprov, "item": q.get("item"),
                                        "key": "nosignin|%s|%s" % (mod, qprov), "why": stop_why}
                put("provider_unavailable", stop_why, stop_why)
                continue
            put("whole_job_queued", "%s whole job for %s is queued for room (%s); not falling back to Claude" % (
                qprov, q.get("item"), qwhy))
            # a named wait, or maturation_autonomy._klass reads "waiting on nothing running" and raises a false stall
            row["waits_on"] = "the queued %s whole job %s (room: %s)" % (qprov, q.get("item"), qwhy)
            continue
        # If a queued whole job started and finished between ticks (never seen live), synthesize its watch so settle_s
        # and end-reading treat it identically to one observed live.
        if not s.get("watch") and isinstance(s.get("whole_job"), dict):
            wj = s["whole_job"]
            wj_rec = (f.get("whole_by_item") or {}).get(wj.get("item"))
            if isinstance(wj_rec, dict) and wj_rec.get("state") == "whole_returned":
                s["watch"] = {"unit": wj_rec.get("unit") or wj.get("unit") or ("whole-job:" + str(wj.get("item"))),
                              "refused": wj.get("refused"), "ids": wj.get("ids"), "at": wj.get("at"),
                              "fp": wj.get("fp"), "ours": True, "whole_job": True,
                              "provider": wj.get("provider") or prov, "item": wj.get("item")}
        le = f.get("last_end")
        settle = float(cfg.get("settle_s", 180))
        if (f.get("owed") != "ready to advance" and s.get("watch") and isinstance(le, (int, float))
                and 0 <= now - le < settle):
            # a 60 s tick can land seconds after the unit ends, before its published files reach this clone: the refused
            # count read now may still be the old one. Keep the watch, judge it on a later tick.
            bench(st, [mod], now)
            put("settling", "run %s ended %d s ago; its result is judged %d s after the end, not before" % (
                s["watch"].get("unit"), now - le, settle))
            continue
        w = s.pop("watch", None)
        if w:       # a run ended since the last tick: did the refused count fall?
            was = w.get("refused")
            if w.get("whole_job") and not autonomy_book(s, w.get("unit"), w.get("item")) and not _is_repair_run(s, w.get("unit"), w.get("item")):
                wj_item = w.get("item")
                wj_prov = w.get("provider") or prov
                wj_rec = (f.get("whole_by_item") or {}).get(wj_item) or {}
                outcome = str(wj_rec.get("outcome") or "").strip().lower()
                s["last_run"] = {"unit": w.get("unit"), "refused_before": was, "refused_after": n, "ended_seen": now,
                                 "provider": wj_prov, "whole_job": True, "item": wj_item, "outcome": outcome or None}
                prog, pwhy = progressed(w, ids, f.get("bar_fp"))
                idle = was == 0 and not w.get("ids")
                if idle:
                    s["last_run"]["not_judged"] = "no build work was owed when it started (0 refused bars)"
                vwhy = void_why(w.get("unit")) or stop_ended_why(s, w.get("unit"))
                prev_wj = s.get("whole_job_retry") or s.get("whole_job") or {}
                prior_fails = int(prev_wj.get("fails") or 0) if prev_wj.get("item") == wj_item else 0
                s.pop("whole_job", None)
                if f.get("owed") == "ready to advance" or prog:
                    s.pop("whole_job_retry", None)
                elif vwhy:
                    s["last_run"]["not_judged"] = "VOID: %s" % vwhy
                elif wj_rec.get("never_started"):
                    # a machine handed it back before pickup: it never started, so it spends no try (CLAUDE.md §Stops
                    # that the work did not cause); the same build is sent again, and the route places it elsewhere
                    wj_why = wj_rec.get("why") or outcome
                    s["last_run"]["not_judged"] = "NEVER STARTED: %s" % wj_why
                    s["whole_job_retry"] = {
                        "item": wj_item, "provider": wj_prov, "fails": prior_fails, "at": now, "refused": n,
                        "ids": ids, "last_unit": w.get("unit"), "last_outcome": outcome, "last_why": wj_why,
                        "never_started": True,
                    }
                elif outcome in WHOLE_JOB_FAIL_OUTCOMES:
                    fails = prior_fails + 1
                    wj_why = wj_rec.get("why") or outcome
                    if fails >= CS.setting("mod_pipeline.whole_job_max_fails"):
                        s.pop("whole_job_retry", None)
                        s["stopped"] = {
                            "ids": ids, "at": now, "whole_job_failed": True, "item": wj_item,
                            "provider": wj_prov, "fails": fails,
                            "why": "%s whole job on %s failed %d times (last: %s: %s); not falling back to Claude"
                                   % (wj_prov, wj_item, fails, outcome, wj_why),
                        }
                    else:
                        s["whole_job_retry"] = {
                            "item": wj_item, "provider": wj_prov, "fails": fails, "at": now, "refused": n,
                            "ids": ids, "last_unit": w.get("unit"), "last_outcome": outcome, "last_why": wj_why,
                        }
                elif not idle:
                    s.pop("whole_job_retry", None)
                    s["stopped"] = {
                        "ids": ids, "at": now, "whole_job_failed": True, "item": wj_item, "provider": wj_prov,
                        "why": "run %s (%s whole job) ended and %s; not falling back to Claude"
                               % (w.get("unit"), wj_prov, pwhy),
                    }
            else:
                s["last_run"] = {"unit": w.get("unit"), "refused_before": was, "refused_after": n, "ended_seen": now}
                book = autonomy_book(s, w.get("unit"))
                if book:    # the steward, fixer and road-back holder books govern their own retries
                    s["last_run"]["autonomy"] = book
                prog, pwhy = progressed(w, ids, f.get("bar_fp"))
                # a run first seen with no refused bars had no build work to resolve: it was no builder (a hand-launched
                # fix on a mod standing here read "0 -> 0, none resolved", and a stop on an empty set could never lift)
                idle = was == 0 and not w.get("ids")
                if idle:
                    s["last_run"]["not_judged"] = "no build work was owed when it started (0 refused bars)"
                hand = not book and not idle and not tick_builder(s, w.get("unit"))
                if hand:
                    s["last_run"]["not_judged"] = "not a builder the tick launched (no launches or pilot_launches entry)"
                # a VOID run (hand, or killed / timed out / no result of its own: run_void.py) is never judged: it spends
                # no try at these refusals (RIMMANDRAKE_VOID_SYSTEM_KILLED_RUNS_NO_TRIAL_SPENT)
                vwhy = void_why(w.get("unit")) or stop_ended_why(s, w.get("unit"))
                if vwhy:
                    s["last_run"]["not_judged"] = "VOID: %s" % vwhy
                elif not prog and not book and not idle and not hand:
                    binds_on_w, _ = router_binds_on(fx)
                    if (binds_on_w and isinstance(s.get("version_route"), dict)
                            and str(s["version_route"].get("version") or "") == str(f.get("version") or "")):
                        climb = climb_mod_version_run(s, mod, "run %s ended and %s" % (w.get("unit"), pwhy),
                                                      failed_check=True, now=now)
                        s["last_run"]["effort_climb"] = climb
                        if climb["act"] == "conductor":
                            s["stopped"] = {"ids": ids, "at": now, "why": climb["why"], "climb_exhausted": True}
                        elif climb["act"] != "effort_up":
                            s["stopped"] = {"ids": ids, "at": now, "why": "run %s ended and %s" % (w.get("unit"), pwhy)}
                    else:
                        s["stopped"] = {"ids": ids, "at": now, "why": "run %s ended and %s" % (w.get("unit"), pwhy)}
        owed = f.get("owed")
        if owed in OWED:
            # benched_at: the last tick that held, paused, ran, queued or launched the mod (bench()); ended_seen:
            # when a watched run was last seen ended. Neither a stale owed_since nor a delayed host_end can drag the
            # idle clock back across non-idle time (OPS_MATURATION_IDLE_ADVANCING_MOD_CBFQ_PJIH).
            ended_seen = (s.get("last_run") or {}).get("ended_seen")
            cands = [x for x in (f.get("last_end"), _ts(f.get("since")), s.get("benched_at"), ended_seen)
                     if isinstance(x, (int, float))]
            floor = max(cands) if cands else None
            if not s.get("owed_since"):
                s["owed_since"] = floor if floor is not None else now
            elif floor is not None and floor > s["owed_since"]:
                s["owed_since"] = floor
        else:
            bench(st, [mod], now)
        row["idle_min"] = max(0, round((now - s["owed_since"]) / 60)) if s.get("owed_since") else 0
        if owed == "blocked":
            what = ", ".join(f.get("other_refusals") or [])
            if (f.get("other_refusals") or []) == ["road_back_items"]:
                road_back_decide(mod, f, row, put)
                continue
            put("held" if "hold" in (f.get("other_refusals") or []) else "blocked", "refused by %s, not build work" % what)
            continue
        if owed == "certificate":
            got = cert_red_decide(cfg, s, f, row, put, now, account, live_total, cap if cap_ok else 0, releases, fx=fx)
            got = got or cert_rerun_decide(cfg, s, f, row, put, now)
            if got == "launch":
                if live_total is not None and not (row.get("cert_rerun_key") or row.get("whole_job")):
                    live_total += 1     # a zero-token rerun or non-Claude whole job takes no Claude slot
                launches.append(mod)
            elif not got:
                cert_put(put, mod, "blind_challenge", f.get("certificate_why"), f.get("certificate_fix"),
                         "the move into the blind challenge")
            continue
        if owed == "ready to advance":
            put("ready", "every exit test passes", "ready to advance: every Stage 3 exit test passes "
                "(maturation.py advance %s --to blind_challenge, a Conductor step)" % mod)
            continue
        if owed == "hand step":
            put("hand_step", "only hand steps are left: %s" % ", ".join(f.get("hand_steps") or []),
                "hand step %s (%s)" % (", ".join(f.get("hand_steps") or []), "; ".join(
                    str(v) for k, v in (f.get("observed") or {}).items() if k in (f.get("hand_steps") or []))))
            continue
        if ids is None:
            te = (": %s" % f["table_error"]) if f.get("table_error") else ""
            put("blind", "the test table cannot be read" + te, "the test table cannot be read%s; no builder launches on "
                "it" % te)
            continue
        spent = offline_tokens(f, s)
        row["stage_tokens"] = spent
        over, rid = ceiling_gate(cfg, s, mod, "offline_build", spent, cap if cap_ok else 0, "the offline build", releases)
        stop = s.get("stopped")
        if ceiling_stop(stop) and rid:
            s.pop("stopped")
            row["stop_lifted"], stop = "a ceiling release (%s)" % rid, None
        lr = s.get("last_run") or {}
        if (stop and lr.get("unit") and str(stop.get("why")).startswith("run %s ended and " % lr["unit"])
                and autonomy_book(s, lr["unit"])):
            # a stop written before the progress test exempted this book
            s.pop("stopped")
            row["stop_lifted"], stop = "it judged the %s run %s as a builder" % (
                autonomy_book(s, lr["unit"]), lr["unit"]), None
        sm = _STOP_RUN.match(str((stop or {}).get("why") or ""))
        if (stop and sm and stop.get("ids") != [] and not stop.get("ceiling") and not stop.get("launch_failed")
                and not autonomy_book(s, sm.group(1)) and not tick_builder(s, sm.group(1))):
            # a stop written before the progress test spared runs the tick did not launch as builders
            s.pop("stopped")
            row["stop_lifted"], stop = "it judged run %s, not a builder the tick launched, as a builder" % (
                sm.group(1)), None
        rn = _STOP_RENAME.match(str((stop or {}).get("why") or ""))
        # the builder's own launch entry holds the count it started from: last_run may be a later steward's by now
        rl = [x.get("refused") for x in (s.get("launches") or []) + (s.get("pilot_launches") or [])
              if isinstance(x, dict) and rn and x.get("unit") == rn.group(1) and isinstance(x.get("refused"), int)]
        if (stop and rn and rl and not stop.get("ceiling") and isinstance(stop.get("ids"), list)
                and all(x in M.NON_BAR_REFUSALS for x in rn.group(2).split(", "))
                and len(stop["ids"]) < rl[-1]):
            # written before progressed() spared a non-bar refusal from the rename reading: the run brought the count
            # down and the only new id names no bar (RIMMANDRAKE_SPARE_NON_BAR_REFUSAL_FROM_RENAME_STOP_WRECKED)
            s.pop("stopped")
            row["stop_lifted"], stop = "its rename reading named %s, a refusal that names no bar, after the run took " \
                "the refused count %d -> %d" % (rn.group(2), rl[-1], len(stop["ids"])), None
        sb = [b for b in (stop or {}).get("ids") or [] if b not in M.NON_BAR_REFUSALS]
        now_ok = [b for b in sb if isinstance(ids, list) and b not in ids and b in (f.get("bar_fp") or {})]
        if (stop and now_ok and not stop.get("ceiling") and not stop.get("launch_failed")
                and str(stop.get("why")).startswith("run ")):
            # a bar the stop named is runnable now and still a bar of the table: it was resolved, whatever else is
            # refused. The subset test below never saw it when the set fell to 0 (the mod stood at the certificate) and
            # a new version then locked new bars (RIMMANDRAKE_LIFT_STOP_WHOSE_BARS_TURNED_RUNNABLE_SLACK_SAT_FIVE_DAYS:
            # GimmeSomeSlack held 2026-12-01 to 12-06 on a stop whose two bars a fixer had built)
            s.pop("stopped")
            row["stop_lifted"], stop = "bar(s) it named are runnable now: %s" % ", ".join(now_ok[:6]), None
        if (stop and stop.get("ids") == [] and str(stop.get("why")).startswith("run ") and not stop.get("ceiling")
                and " 0 -> " in str(stop.get("why"))):
            # written before a run seen with no refused bars stopped being judged as a builder: nothing shrinks an
            # empty set, so it held the mod for good
            s.pop("stopped")
            row["stop_lifted"], stop = "it was written on a run that had no refused bars to resolve", None
        if (stop and stop.get("launch_failed") and stop.get("code") and cfg.get("_code")
                and stop["code"] != cfg["_code"] and AUT.tries_left(cfg, mod, stop.get("tries"))):
            # the launch failed on a defect, not a transient fault, and the pipeline's code has changed since: one more
            # try on the same item (the Conductor's hand `clear` after a fix landed, 2026-11-15 12:18 PM PST)
            s["launch_retry"] = {"item": stop.get("item"), "filed": bool(stop.get("filed")),
                                 "tries": int(stop.get("tries") or 1), "at": now, "refused": n,
                                 "failed": stop.get("why")}
            s.pop("stopped")
            row["stop_lifted"], stop = "the pipeline's code changed since the failed launch (%s -> %s)" % (
                str(stop["code"])[:10], str(cfg["_code"])[:10]), None
        if stop and stop.get("whole_job_failed") and stop.get("item"):
            wj_ended, _wj_err = _whole_job_item_ended(stop["item"], root=(fx or {}).get("_root"), fx=fx)
            if wj_ended is True:
                wj_item = stop["item"]
                s.pop("stopped")
                if isinstance(s.get("whole_job_retry"), dict) and s["whole_job_retry"].get("item") == wj_item:
                    s.pop("whole_job_retry", None)
                row["stop_lifted"], stop = "its whole-job item %s is done, dropped or superseded" % wj_item, None
        # a stop lifts only when refused bars were resolved (the set shrank); a renamed id is not a resolution
        if stop and not (isinstance(ids, list) and isinstance(stop.get("ids"), list)
                         and set(ids) < set(stop["ids"])):
            if stop.get("whole_job_failed"):
                row["provider_stop"] = {
                    "mod": mod, "provider": stop.get("provider") or prov, "item": stop.get("item"),
                    "key": "fail|%s|%s|%s" % (mod, stop.get("item"), stop.get("fails") or 0),
                    "why": stop.get("why"),
                }
            put("stopped", stop.get("why"), "stopped, %s; never a second automatic try at the same refusals "
                "(`maturation_dispatch.py clear %s --why ...` lifts it)" % (stop.get("why"), mod))
            continue
        if stop:
            s.pop("stopped")
            row["stop_lifted"] = "the refused set changed since the stop (%s)" % stop.get("why")
        binds_on, _ = router_binds_on(fx)
        if binds_on:
            pin_game = cfg.get("pin_game") or f.get("pin_game")
            vreq = {
                "item": "mod:%s:%s" % (mod, f.get("version") or "current"),
                "kind": "mod_stage",
                "mod": mod,
                "stage": "offline_build",
                "version": f.get("version"),
                "needs": "offline",
                "model": cfg.get("model"),
                "keep_model": bool(cfg.get("_pin")),
                "pins": {"game": pin_game} if pin_game else {},
            }
            if prov != DEFAULT_BUILD_PROVIDER:
                # mod_pipeline.build_provider decides Stage 3's provider; the router places the run within it. Unordered,
                # a stored Claude version route launched a Claude builder that maturation.py's gate refused
                # (LeaningScrub, 2026-12-11; RIMMANDRAKE_REPAIR_LEANINGSCRUB_FORM_REFUSAL_AT_THE_GATE)
                vreq["provider_order"] = prov
            vr = version_route_for(s, mod, f.get("version"), vreq, now=now, fx=fx)
            if not vr.get("provider"):
                put("held" if vr.get("held") else "router_wait", vr.get("why") or "no open route for mod stage")
                continue
            if prov != DEFAULT_BUILD_PROVIDER and str(vr["provider"]).strip().lower() != prov:
                put("router_wait", "mod_pipeline.build_provider is %s and the router offered %s for Stage 3 (%s); "
                    "not falling back to Claude" % (prov, vr["provider"], vr.get("why") or UNM))
                continue
            row["router_route"] = vr
            row["model"] = vr.get("model")
            row["effort"] = vr.get("effort")
            row["account"] = vr.get("account")
            if vr.get("machine"):
                row["host"] = vr["machine"]
            prov = str(vr["provider"]).strip().lower()
            row["build_provider"] = prov
        if prov != DEFAULT_BUILD_PROVIDER:
            if not binds_on:
                avail, details = check_provider_hosts(cfg, mod, prov, fx)
                if not avail:
                    stop_why = ("build provider %s has no room and no sign-in on any permitted host (%s); "
                                "not falling back to Claude" % (prov, details or "no permitted host signed in"))
                    row["provider_stop"] = {"mod": mod, "provider": prov,
                                            "key": "nosignin|%s|%s" % (mod, prov), "why": stop_why}
                    put("provider_unavailable", stop_why, stop_why)
                    continue
            bars = [i for i in ids if i not in M.NON_BAR_REFUSALS]
            whole = mod == "Ignition" and f.get("version") == "0.1.0"
            batch = bars if whole else batch_of(bars, cfg.get("build_batch_bars"))
            if len(batch) < len(bars):
                row["batch"] = batch
            row["provider"] = prov
            row["whole_job"] = True
            wj_retry = s.get("whole_job_retry")
            if (isinstance(wj_retry, dict) and wj_retry.get("provider") == prov
                    and wj_retry.get("ids") == ids and wj_retry.get("item")):
                retry_ended, _ = _whole_job_item_ended(wj_retry["item"], root=(fx or {}).get("_root"), fx=fx)
                if retry_ended is True:
                    s.pop("whole_job_retry", None)
                else:
                    row["whole_job_retry"] = dict(wj_retry)
            put("launch", "%d bars refused as build work%s, sending to %s as a whole job" % (
                n, ", this run takes a batch of %d" % len(batch) if row.get("batch") else "", prov))
            launches.append(mod)
            continue
        if over:
            s["stopped"] = {"ids": ids, "at": now, "why": over, "ceiling": True}
            put("stopped", s["stopped"]["why"], "stopped, %s" % s["stopped"]["why"])
            continue
        if rid:
            row["release"] = rid
        if not cap_ok:
            put("no_cap", "the settings have no positive cap_tokens; nothing launches without a cap")
            continue
        if not account[0]:
            put("account_hold", account[1])
            continue
        if no_slot(cfg, live_total, put):
            continue
        live_total += 1
        bars = [i for i in ids if i not in M.NON_BAR_REFUSALS]
        # The first report-card pilot holds this scoped version in one builder brief.
        whole = mod == "Ignition" and f.get("version") == "0.1.0"
        batch = bars if whole else batch_of(bars, cfg.get("build_batch_bars"))
        if len(batch) < len(bars):
            row["batch"] = batch
        put("launch", "%d bars refused as build work%s, nothing live on it (%s)" % (
            n, ", this run takes a batch of %d" % len(batch) if row.get("batch") else "", account[1]))
        launches.append(mod)
    return rows, launches


def offline_tokens(f, s):
    """-> the mod's weighted tokens at the offline build: the runs the status page places there, plus this step's
    launches there it does not place yet (at their measured tokens, else their cap)."""
    spent = dict(f.get("stage_runs") or {})
    for x in s.get("launches") or []:
        if x.get("stage") == "offline_build" and x.get("unit") not in spent:
            spent[x["unit"]] = (f.get("run_tokens") or {}).get(x["unit"], entry_tokens(x))
    return _off_ceiling(f, s, spent, "offline_build")[0]     # less every VOID run: his card of 2026-11-18 (void_units)


def stale_red(cv):
    """-> the deciders a certificate refuses on ran_on_this_build: their recorded run (red or green) is of an older build
    or command, so only a rerun can say what they read now (design/specs/2026-11-23-stale-red-rerun-first/boundary.md)."""
    return {r.get("test") for r in (cv.get("rows") or [] if isinstance(cv, dict) else [])
            if r.get("status") == "REFUSED" and r.get("clause") == "ran_on_this_build" and r.get("test")}


def red_deciders(f):
    """-> the offline deciders the certificate refuses as recorded red (clause green) on THIS build, sorted. A red run that
    is also stale is the zero-token rerun's, never a builder's (stale_key;
    RIMMANDRAKE_RERUN_STALE_RED_DECIDER_BEFORE_ANY_BUILDER_RUNS: Explosive Knockback's T_SETTINGS_SCREEN was red on its
    old unscoped command)."""
    cv = f.get("certificate")
    if not isinstance(cv, dict):
        return []
    stale = stale_red(cv)
    return sorted({r.get("test") for r in cv.get("rows") or [] if r.get("status") == "REFUSED"
                   and r.get("clause") == "green" and r.get("test") and r.get("test") not in stale})


def red_seen_owed(f):
    """-> the deciders a certificate refuses on red_seen ALONE (every refused row is clause red_seen: an edited decider
    owes its planted-fault proof), sorted; [] when it refuses anything else too, or nothing. Measured 2026-11-20: Gimme
    Some Slack sat about 2.5 h on such a certificate, because stale_key drops red_seen and cert_red_decide read only
    green (RIMMANDRAKE_RESUME_WRONG_CHECK_WORKER_WITH_MOD_FIX_EXTENSION)."""
    cv = f.get("certificate")
    ref = [r for r in (cv.get("rows") or [] if isinstance(cv, dict) else []) if r.get("status") == "REFUSED"]
    if not ref or any(r.get("clause") != "red_seen" for r in ref):
        return []
    return sorted({r.get("test") for r in ref if r.get("test")})


CERT_BOOK = {"red": "cert_red", "red_seen": "cert_red_seen"}     # the state each kind books its one try in


def red_seen_paid(f, since):
    """-> the deciders refused on red_seen whose newest red proof was recorded after SINCE (epoch s): a try launched at
    SINCE was paid, so the refusal is of a later edit and is new work (Gimme Some Slack, 2026-11-23 7:20 PM PST: a try of
    2026-11-21 stopped the mod on deciders proved on 11-23 and edited after). An absent or unreadable time pays nothing."""
    paid, cv = set(), f.get("certificate")
    for r in (cv.get("rows") or [] if isinstance(cv, dict) else []):
        if r.get("status") != "REFUSED" or r.get("clause") != "red_seen" or not r.get("test"):
            continue
        try:
            at = dt.datetime.strptime(str(r.get("proof_at")), "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=dt.timezone.utc).timestamp()
        except ValueError:
            continue
        if at > since:
            paid.add(r["test"])
    return paid


def cert_red_decide(cfg, s, f, row, put, now, account, live_total, cap, releases=None, to="blind_challenge",
                    what="the move into the blind challenge", fx=None):
    """At the offline build waiting on its certificate, with deciders recorded red (FlowWorks, 2026-11-16 1:36 AM PST:
    "owes nothing launchable at offline_build (certificate) and has no open road-back item", reds
    T_FETCH_FALLEN_OFFLINE, T_LIQUID_COATING_OFFLINE, T_TOSS_FLAME_OFFLINE). -> "launch" (row["cert_reds"]: execute
    files the item that owes each red decider and launches ONE builder on them, cert_launch), "decided" (the row put:
    settling, stopped, or a gate), or None (no reds: the certificate wait stands; stale stamps alone are
    `certificate --run`). Never a second automatic try at the same reds: another only once the red set shrank, or a
    launch that never started on a transient fault, within launch_tries. The same route serves a red decider found at
    the blind cycle or in-game visit gate (cert_wait; TO and WHAT name the gate the certificate refuses): the builder is
    the offline build's, at its cap and ceiling, booked as offline_build spend, and the record does not move
    (RIMMANDRAKE_ROUTE_RED_DECIDER_AT_VISIT_AND_CYCLE_GATES). A try booked at another stage is not this gate's try."""
    mod = row["mod"]
    reds, kind = red_deciders(f), "red"
    if not reds:
        if _red_seen_replay_pending(s, f):
            return None     # let cert_rerun_decide replay the stored red_seen patch with zero tokens first
        # a certificate that refuses on red_seen alone gets the same one run, whose brief records the proof
        reds, kind = red_seen_owed(f), "red_seen"
    if not reds:
        return None
    row["cert_reds"], row["cert_kind"] = reds, kind
    row["cert_gate"] = {"stage": f.get("stage"), "to": to, "what": what}
    clause = "green" if kind == "red" else "red_seen"
    row["certificate"] = {"rows": [r for r in (f.get("certificate") or {}).get("rows") or []
                                   if r.get("clause") == clause and r.get("test") in reds]}
    row["known_red"] = {t: (f.get("known_red") or {}).get(t) for t in reds if (f.get("known_red") or {}).get(t)} \
        if kind == "red" else {}
    prior = s.get(CERT_BOOK[kind]) if isinstance(s.get(CERT_BOOK[kind]), dict) else None
    if prior and prior.get("stage", "offline_build") != f.get("stage"):
        prior = None
    if prior and prior.get("unit") and 0 <= now - float(prior.get("at") or 0) < float(cfg.get("settle_s", 180)):
        put("settling", "the builder %s on red deciders %s started %d s ago" % (
            prior["unit"], ", ".join(prior.get("tests") or []), now - float(prior.get("at") or 0)))
        return "decided"
    # a launch that never started is tried again on a transient fault, or once the pipeline's code has changed since it
    # failed (FlowWorks' first was refused over the packet line before the packet builder learned to fit it), within
    # launch_tries (RIMMANDRAKE_RETRY_FAILED_LAUNCH_ONCE_CODE_CHANGES)
    retry = bool(prior and not prior.get("unit") and AUT.tries_left(cfg, mod, prior.get("tries"))
                 and (AUT.transient(str(prior.get("failed") or "")) or (
                     cfg.get("_code") and prior.get("code") != cfg["_code"])))
    # "the same reds" share a test with the last try; a disjoint set is new work that try never saw (Pyrelands' T_SITE
    # after a 2026-11-22 try on T_FUZZ and T_SETTINGS_SCREENS read as the same, 2026-11-23: test a-new-set-gets-its-own-try)
    same = set(reds) & set((prior or {}).get("tests") or [])
    if same and kind == "red_seen" and prior.get("unit"):
        same -= red_seen_paid(f, float(prior.get("at") or 0))
    if prior and not retry and same and not set(reds) < set(prior.get("tests") or []):
        # a red_seen set is green: its stop never says "red" (2026-11-23: the Conductor filed four red deciders to repair)
        on = "red deciders" if kind == "red" else "edited deciders (green, red proof owed)"
        why = ("the %s %s on %s %s ended and %s %s" % (
            "builder" if kind == "red" else "red-proof run", prior["unit"], on, ", ".join(prior.get("tests") or []),
            ", ".join(reds), "still red" if kind == "red" else
            "still owe a recorded red proof (maturation.py red-seen)") if prior.get("unit") else
            "the launch on %s %s failed: %s" % (on, ", ".join(prior.get("tests") or []), prior.get("failed")))
        put("stopped", why, "stopped, %s; never a second automatic try at the same deciders (items %s; "
            "`maturation_dispatch.py clear %s --why ...` lifts it)" % (
                why, ", ".join(sorted(set((prior.get("items") or {}).values()))) or "none filed", mod))
        return "decided"
    prov = build_provider(cfg, mod)
    if prov != DEFAULT_BUILD_PROVIDER:
        avail, details = check_provider_hosts(cfg, mod, prov, fx)
        if not avail:
            stop_why = ("build provider %s has no room and no sign-in on any permitted host (%s); "
                        "not falling back to Claude" % (prov, details or "no permitted host signed in"))
            row["provider_stop"] = {"mod": mod, "provider": prov,
                                    "key": "nosignin|%s|%s" % (mod, prov), "why": stop_why}
            put("provider_unavailable", stop_why, stop_why)
            return "decided"
        row["provider"] = prov
        row["whole_job"] = True
        put("launch", "its certificate refuses %d %s (%s) and nothing is live on it: sending to %s as a whole job%s" % (
            len(reds), "red decider(s)" if kind == "red" else
            "edited decider(s) on red_seen alone (no recorded red run)", ", ".join(reds), prov,
            ", a retry after a transient fault" if retry else ""))
        return "launch"
    spent = offline_tokens(f, s)
    row["stage_tokens"] = spent
    over, rid = ceiling_gate(cfg, s, mod, "offline_build", spent, cap, "the offline build", releases)
    if over:
        put("stopped", over, "stopped, %s" % over)
        return "decided"
    if rid:
        row["release"] = rid
    if not cap:
        put("no_cap", "the settings have no positive cap_tokens; nothing launches without a cap")
        return "decided"
    if not account[0]:
        put("account_hold", account[1])
        return "decided"
    if no_slot(cfg, live_total, put):
        if row.get("decision") == "slots_full":
            row["waits_on"] = cert_red_waits(row)
        return "decided"
    row["cap"] = cap
    put("launch", "its certificate refuses %d %s (%s) and nothing is live on it: the item owing each and "
        "one %s on them%s (%s)" % (len(reds), "red decider(s)" if kind == "red" else
                                   "edited decider(s) on red_seen alone (no recorded red run)", ", ".join(reds),
                                   "builder" if kind == "red" else "run that records the proof (maturation.py red-seen)",
                                   ", a retry after a transient fault" if retry else "", account[1]))
    return "launch"


def cert_red_waits(row, ahead=()):
    """-> what a red-decider row past max_live waits on: the offline builder, never its certificate."""
    return "a free slot for one offline builder on red deciders %s (the road back to the offline build%s)%s" % (
        ", ".join(row.get("cert_reds") or []), ", from %s" % row["cert_gate"]["what"]
        if (row.get("cert_gate") or {}).get("stage") not in (None, "offline_build") else "",
        " (launch priority: %s first)" % ", ".join(ahead) if ahead else "")


# A visit stopped by its spend cap is continued once by detached_helper's own continuation, never left at
# visit_unfinished for a hand (RIMMANDRAKE_RESUME_CAPPED_VISIT_BY_TICK_PYRELANDS_SAT_IDLE: Pyrelands visit 2 had 42 of
# 46 rows when capped, 2026-11-20 9:37 PM PST, and sat 85 min). The continuation count now lives in
# mod_pipeline.ingame_continue_on_cap in the control store; its danger and evidence are beside the declaration.

RERUN_MAX_S = 15 * 3600     # a certificate rerun unit's bound (RuntimeMaxSec); FlowWorks' C# suite alone ran 531 s # budget: danger=a hung rerun holds the one pool clone; longest=5325s (control.db, 31 cert_rerun runs, 14 days to 2026-11-24)


def stale_key(cv):
    """-> a key for a certificate whose every refusal is a stale stamp (clause ran_on_this_build): the stale deciders and
    the build each must carry now (would_pass names it), so a new build is a new key. None when it does not refuse, or
    refuses on anything a rerun cannot pass (a red decider on this build, an unregistered one, a bar with no decider). A red_seen
    refusal (an edited decider owes a planted-fault proof) neither starts nor blocks the rerun: the rerun clears the stale
    stamps and the red proof stays the certificate's own wait, with its fix (RIMMANDRAKE_RECORD_RED_SEEN_PER_TEST_OR_PASSED_GREEN)."""
    if not isinstance(cv, dict):
        return None
    stale = stale_red(cv)
    # a green refusal of a stale decider is a red read on an older build or command: the rerun decides it
    ref = [r for r in cv.get("rows") or [] if isinstance(r, dict) and r.get("status") == "REFUSED"
           and r.get("clause") != "red_seen" and not (r.get("clause") == "green" and r.get("test") in stale)]
    if not ref or any(r.get("clause") != "ran_on_this_build" for r in ref):
        return None
    want = sorted({(str(r.get("test")), str(r.get("would_pass"))) for r in ref})
    return hashlib.sha1(json.dumps(want).encode("utf-8")).hexdigest()[:12]


def red_seen_replay_key(cv, replayable):
    """-> a 12-char key for `red_seen` refusals whose stored patch in version/evidence/red_seen.json still applies
    (tests listed in `replayable`), or None when none qualify or the certificate also refuses on a clause a zero-token
    rerun/replay cannot clear (fresh red decider, registered, decided, plant_left, asks_on_empty_game)."""
    if not isinstance(cv, dict) or not replayable:
        return None
    stale = stale_red(cv)
    other = [r for r in cv.get("rows") or [] if isinstance(r, dict) and r.get("status") == "REFUSED"
             and r.get("clause") not in ("ran_on_this_build", "red_seen")
             and not (r.get("clause") == "green" and r.get("test") in stale)]
    if other:
        return None
    want_set = set(replayable)
    ref = [r for r in cv.get("rows") or [] if isinstance(r, dict) and r.get("status") == "REFUSED"
           and r.get("clause") == "red_seen" and r.get("test") in want_set]
    if not ref:
        return None
    want = sorted({(str(r.get("test")), str(r.get("test_blob") or r.get("observed") or ""),
                    str(r.get("proof_at") or "")) for r in ref})
    return hashlib.sha1(json.dumps(want).encode("utf-8")).hexdigest()[:12]


def rerun_key(cv, replayable=None):
    """-> the zero-token certificate rerun key: stale_key(cv) unchanged when no red_seen replay applies;
    `rs-<rk>` when only replayable red_seen refusals stand; `<sk>+rs-<rk>` when both stand; None when neither does."""
    sk = stale_key(cv)
    rk = red_seen_replay_key(cv, replayable)
    if sk and rk:
        return "%s+rs-%s" % (sk, rk)
    if sk:
        return sk
    if rk:
        return "rs-" + rk
    return None


def _red_seen_replay_pending(s, f):
    """True when `f` has replayable red_seen refusals and no finished cert_rerun has already tried this key."""
    cv = f.get("certificate")
    replay = f.get("red_seen_replay")
    rk = rerun_key(cv, replay)
    if not rk or not red_seen_replay_key(cv, replay):
        return False
    prior = s.get("cert_rerun") if isinstance(s.get("cert_rerun"), dict) else None
    res = f.get("cert_rerun_result") if isinstance(f.get("cert_rerun_result"), dict) else None
    mine = res if res and prior and prior.get("unit") and res.get("unit") == prior["unit"] else None
    if prior and prior.get("key") == rk and mine and f.get("cert_rerun_landed") is not False:
        return False
    if prior and prior.get("key") == rk and not prior.get("unit"):
        return False
    return True


def cert_rerun_decide(cfg, s, f, row, put, now, to="blind_challenge", what="the move into the blind challenge",
                      why=None, fix=None, allow_repair=True):
    """At the offline build waiting on a certificate that refuses only stale stamps (no red decider: cert_red_decide
    returned None) -> "launch" (row["cert_rerun_key"]: execute starts ONE detached zero-token `certificate <Mod> --run`,
    cert_rerun_unit), "decided" (the row put), or None (not stale-only: the certificate wait stands). Also covers
    refused `red_seen` rows whose stored patch still applies (`f["red_seen_replay"]`). Once per build key,
    never a loop: the same key again is a Needs Conductor line once its run ended; a run whose own result left the new
    key stale (a decider that rewrites what it reads) is one too. A start that failed is tried again on a transient
    fault or once the pipeline's code changed, within launch_tries (RIMMANDRAKE_RERUN_STALE_CERTIFICATE_STAMPS_NOBODY_OWNS_IT:
    Explosive Knockback waited for a hand on 11 stale bars, 2026-11-16 12:28 PM PST). The same rerun runs at the blind
    cycle and in-game visit gates (cert_wait: TO and WHAT name the gate, WHY and FIX its certificate's reading;
    RIMMANDRAKE_RERUN_STALE_CERTIFICATE_AT_VISIT_AND_CYCLE_GATES: Gimme Some Slack sat 137 min at in-game visit 2 on 29
    stale stamps, 2026-11-17 11:45 AM PST)."""
    replay = list(f.get("red_seen_replay") or [])
    key = rerun_key(f.get("certificate"), replay)
    if not key:
        return None
    has_replay = bool(red_seen_replay_key(f.get("certificate"), replay))
    has_stale = bool(stale_key(f.get("certificate")))
    mod = row["mod"]
    row["stale_key"] = key
    prior = s.get("cert_rerun") if isinstance(s.get("cert_rerun"), dict) else None
    res = f.get("cert_rerun_result") if isinstance(f.get("cert_rerun_result"), dict) else None
    mine = res if res and prior and prior.get("unit") and res.get("unit") == prior["unit"] else None

    def wait(said):
        if not allow_repair:
            return None     # a mod under OFF never queues a token-spending form repair or second rerun
        if mod in ((cfg or {}).get("_landing_held") or ()):
            # A finished form repair's fix is not yet in the code this tick runs (form_fault.landing): never book the
            # same refusal as "did not hold" or owe a second repair run before landing_wait checks the running code
            # (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_FOUR).
            row.pop("need", None)
            put("certificate", "waiting on its certificate: %s" % (why or f.get("certificate_why") or said))
            return "decided"
        # never a wait for a hand (form_fault; RIMMANDRAKE_FILE_FLOWWORKS_TICK_NEVER_RERAN_ITS_OWN_CERTIFICATE: FlowWorks
        # sat on this line 80 min, 2026-11-20): the rerun is not repeated on this build, and one repair run is owed
        # with the evidence (form_repair_step starts it; the same evidence after a finished repair counts once)
        cert_put(put, mod, to, why or f.get("certificate_why"), fix or f.get("certificate_fix"), what)
        text = "%s; %s; the step never reruns the same build" % (row.pop("need", None) or "%s: certificate at %s" % (
            mod, what), said)
        held = FF.owe_repair(s, text, "%s certificate" % mod, now, book="cert_rerun", key=key)
        if held:
            s.setdefault("system_faults", []).append({"at": now, "book": "cert_rerun", "key": key, "unit": None,
                                                      "cause": held, "n": 1})
        row["why"] = "%s; repairing: %s" % (row.get("why") or "", FF.what_of(text))
        return "decided"
    age = now - float((prior or {}).get("at") or 0)
    if prior and prior.get("unit") and not mine and 0 <= age < RERUN_MAX_S:
        # still running, on this build or an older one: never a second worker beside it in the one pool clone
        put("live", "certificate rerun %s (zero tokens) started %d s ago on %s" % (
            prior["unit"], age, "this build" if prior.get("key") == key else "an older build; this build reruns after it"))
        # the rerun is the named wait: unnamed, the classifier read 'waiting on nothing running' and called the mod
        # stalled while the rerun worked (RIMMANDRAKE_NAME_CERT_RERUN_AS_THE_WAIT_NOT_A_STALL)
        row["waits_on"] = "%s (zero-token certificate rerun)" % prior["unit"]
        return "decided"
    void = None
    if prior and prior.get("key") == key:
        # a rerun that left no result of its own by its bound was killed or timed out: void_system, it spends no rerun
        # of this build, so it is started again within launch_tries (RIMMANDRAKE_CLOSE_VOID_GAPS_REVIEW_FOUND_SIX_MORE)
        if prior.get("unit") and not mine and AUT.tries_left(cfg, mod, prior.get("tries")):
            void = "the rerun %s left no result within %d s (killed or timed out): void_system" % (
                prior["unit"], RERUN_MAX_S)
        elif prior.get("unit") and mine and mine.get("published") and mine.get("key_after") != key \
                and f.get("cert_rerun_landed") is False:
            # the rerun cleared this key in its pool clone and published; this tree has not synced that commit, so the
            # certificate read here is older than the rerun: wait for the sync, never a repair (False only: an
            # unreadable tree keeps the route below, so this is never a silent wait)
            row["waits_on"] = "%s's published %s to reach this tree (zero-token certificate rerun)" % (
                prior["unit"], mine["published"])
            put("live", "certificate rerun %s published %s; this tree has not synced it yet, so the certificate read "
                "here predates it" % (prior["unit"], mine["published"]))
            return "decided"
        elif prior.get("unit") and mine and (mine.get("race") or AUT.wait_refusal(str(mine.get("error") or ""))
                                             or derived_conflict(mine.get("error"), mod)
                                             or stranded_stamp(mine.get("error"), mod)):
            # the rerun was refused a pool clone, a cause that ends by itself: it starts again, no try spent, never a
            # form repair (RIMMANDRAKE_UNBLOCK_PYRE_VISIT_SIX_HELD_BY_AN_ART_PICK_THAT_IS_HIS)
            void = "the rerun %s waited on a cause that ends by itself (no try spent): %s" % (
                prior["unit"], FF.what_of(mine["error"]))
            row["cert_rerun_wait"] = True
        elif prior.get("unit"):
            return wait("the zero-token certificate rerun %s on this build %s" % (prior["unit"], (
                "ended (ok %s, published %s%s)" % (mine.get("ok"), mine.get("published") or "nothing",
                                                   ", error: %s" % mine["error"] if mine.get("error") else "")
                if mine else "left no result within %d s" % RERUN_MAX_S)))
        retry = void or AUT.tries_left(cfg, mod, prior.get("tries")) and (
            AUT.transient(str(prior.get("failed") or "")) or code_changed(cfg, prior))
        if not retry:
            return wait("the certificate rerun on this build did not start (%s)" % prior.get("failed"))
    elif mine and mine.get("key_after") == key:
        return wait("the certificate rerun %s left its own build stale (a decider that changes what it reads?)"
                    % prior["unit"])
    ro = set(f.get("read_only_units") or ())
    writers = [u for u in f.get("visit_writers") or [] if u not in ro]
    if writers:
        # a run that changes or names the mod's files would leave the rerun's stamps stale at its first commit: the
        # rerun waits for its end, whatever the run's home (RIMMANDRAKE_HOLD_CERTIFICATE_WHILE_READER_CHANGES_MOD_FILES)
        wy = f.get("visit_writer_why") or {}
        put("live", "%s is live on it; its certificate rerun waits for its end" % ", ".join(
            "%s (%s)" % (u, wy[u]) if u in wy else u for u in writers))
        row["waits_on"] = ", ".join(writers)
        return "decided"
    row["cert_rerun_key"] = key
    if has_replay:
        row["red_seen_replay"] = sorted(set(replay))
    if void:
        row["cert_rerun_void"] = void
    n = len({r.get("test") for r in (f.get("certificate") or {}).get("rows") or [] if r.get("status") == "REFUSED"})
    if has_replay and not has_stale:
        put("launch", "its certificate refuses %d red_seen proof(s) whose stored patch still applies (%s): one "
            "zero-token `maturation.py red-seen %s --replay`, detached, for this build%s" % (
                len(row["red_seen_replay"]), ", ".join(row["red_seen_replay"]), mod,
                "; again: %s" % void if void else ""))
    elif has_replay:
        put("launch", "its certificate refuses stale stamps and %d replayable red_seen proof(s) (%s), no decider "
            "red: one zero-token `maturation.py certificate %s --run` + `red-seen --replay`, detached, for this build%s"
            % (len(row["red_seen_replay"]), ", ".join(row["red_seen_replay"]), mod,
               "; again: %s" % void if void else ""))
    else:
        put("launch", "its certificate refuses only stale stamps (%d decider(s) last run on an older build), no decider "
            "red: one zero-token `maturation.py certificate %s --run`, detached, for this build%s" % (
                n, mod, "; again: %s" % void if void else ""))
    return "launch"


def cert_rerun_launch(cfg, st, row, now, fx):
    """execute's act for cert_rerun_decide's launch: start the unit, book it against the build key. -> True when up."""
    mod, s, key = row["mod"], st["mods"][row["mod"]], row["cert_rerun_key"]
    prior = s.get("cert_rerun") if isinstance(s.get("cert_rerun"), dict) else {}
    # The applying tick (`tick --apply`) has no fx["running_code"], so run_code is None and the rerun stamps at HEAD's
    # code and bytes; the tick in its runner clone reads each laid pipeline file as HEAD holds it
    # (judge_certificate._head_view), so the stamp and the reading agree. Only a caller that stands in running_code (the
    # forecast, a selftest) hands a code here: laid in the pool clone, a run's stamp hashes the pointer's bytes of a
    # pipeline file the test reads (as_run), which the runner reads as stale until the pointer reaches HEAD
    # (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_SIX, 2026-12-11).
    run_code =code_commit(fx["running_code"]())[0] if "running_code" in fx else None
    try:
        start = fx.get("cert_rerun") or cert_rerun_unit
        rc, text, unit = start(mod, key, code=run_code) if run_code else start(mod, key)
    except Exception as e:      # noqa: BLE001  a start that raised is a start that failed
        rc, text, unit = 1, "%s: %s" % (type(e).__name__, e), None
    unit = unit if rc == 0 else None
    s["cert_rerun"] = {"key": key, "unit": unit, "at": now, "failed": None if unit else str(text), "code": cfg.get("_code"),
                       "run_code": run_code,
                       "tries": int(prior.get("tries") or 1) if row.get("cert_rerun_wait") and prior.get("key") == key
                       else int(prior.get("tries") or 1) + 1 if prior.get("key") == key and (
                           not prior.get("unit") or row.get("cert_rerun_void")) else 1}
    if unit:
        row.update(decision="launched", unit=unit, why=text)
        return True
    row.update(decision="launch_failed", why=str(text), need="%s: the zero-token certificate rerun did not start (%s)"
               % (mod, text))
    return False


def rerun_dir():
    d = os.path.join(sdir(), "cert_rerun")
    os.makedirs(d, exist_ok=True)
    return d


def rerun_result(mod):
    """-> the last certificate rerun's result for mod (cert_rerun_worker writes it), or None."""
    r = _read(os.path.join(rerun_dir(), "%s.json" % mod), None)
    return r if isinstance(r, dict) else None


def rerun_landed(root, res):
    """-> True when the rerun's published commit is in root's HEAD, False when root is a git tree that does not hold it
    yet (the tick's tree syncs after the rerun's pool clone published), None when there is no published commit or the
    tree cannot be read. RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_THREE (2026-11-21): FlowWorks' rerun
    published b65672378c and the tick, 41 s later in a tree without it, read the old stale stamps and owed a repair."""
    sha = res.get("published") if isinstance(res, dict) else None
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{7,40}", sha):
        return None
    try:
        h = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", "HEAD"], capture_output=True, text=True,
                           timeout=60)
        if h.returncode != 0:
            return None
        c = subprocess.run(["git", "-C", root, "cat-file", "-e", sha + "^{commit}"], capture_output=True, text=True,
                           timeout=60)
        if c.returncode != 0:
            return False                     # not even fetched here yet
        a = subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", sha, "HEAD"], capture_output=True,
                           text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return {0: True, 1: False}.get(a.returncode)


def cert_rerun_unit(mod, key, runner=None, now=None, code=None):
    """Start `maturation_dispatch.py cert-rerun MOD` as its own transient user unit (bounded by RERUN_MAX_S; the 60 s
    tick never waits on it). -> (rc, text, unit). runner None: control's own, whose test-process guard refuses a real
    start from a test (an explicit subprocess.run passes that guard). code: the commit whose code the tick runs; the
    unit stamps at it (cert_rerun_worker)."""
    unit = "rm-cert-rerun-%s-%d" % (re.sub(r"[^a-z0-9]+", "-", mod.lower()).strip("-"), int(now or time.time()))
    log = os.path.join(rerun_dir(), "%s.log" % mod)
    argv = ["--user", "--quiet", "--collect", "-p", "RuntimeMaxSec=%d" % RERUN_MAX_S,
            "-p", "StandardOutput=append:" + log, "-p", "StandardError=append:" + log, "--working-directory", REPO,
            "--setenv", "PATH=" + os.environ.get("PATH", "/usr/bin:/bin"), "--setenv", "RM_MATURATION_DISPATCH_DIR=" + sdir(),
            "--", sys.executable, os.path.abspath(__file__), "cert-rerun", mod, "--key", key, "--unit", unit] + (["--code", code] if code else [])
    import control as C     # the one admission point (control.py)
    try:
        r = C.launch_unit(argv, {"family": "cert_rerun", "unit": unit, "mod": mod}, runner=runner, capture_output=True,
                          # budget: danger=a hung launch holds the dispatch tick; longest=1.3s (admission to start of 1057 runs,
                          # budget: control.db)
                          text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return 1, "systemd-run failed: %s: %s" % (type(e).__name__, e), None
    if r.returncode:
        return r.returncode, "systemd-run exit %d: %s" % (r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()), None
    return 0, "STARTED %s: certificate %s --run, zero tokens (log %s)" % (unit, mod, log), unit


def support_reds(clone, mod, run):
    """-> ({test: {build, command, at, rc, last}}, None): the offline tests that the certificate run `run` (its "run"
    field, judge_certificate.run_offline's reading) ran red NOW, whose stamp in clone's table reads FAIL (a test that
    could not start or was cut reads UNMEASURED: no red), and that no bar decides (decides, offline_decides); a red
    decider is the certificate's own refusal (cert_red_decide). ({}, None) for none; (None, why) when it could not look.
    Page design/specs/2026-12-02-red-supporting-test-routed/boundary.md."""
    if not isinstance(run, dict) or run.get("error"):
        return None, "the certificate run gave no reading (%s)" % ((run or {}).get("error") if isinstance(run, dict)
                                                                     else "no run field")
    tt, err = JC.read_table(clone, mod)
    if tt is None:
        return None, "the test table could not be read: %s" % err
    dec = set()
    for b in tt.get("bars") or []:
        for k in ("decides", "offline_decides"):
            v = b.get(k) if isinstance(b, dict) else None
            dec |= {str(x) for x in v if x} if isinstance(v, list) else set()
    out = {}
    for tid in run.get("failed") or []:
        t = (tt.get("tests") or {}).get(tid)
        st = t.get("runs_today") if isinstance(t, dict) else None
        if tid in dec or not isinstance(st, dict) or st.get("result") != "FAIL":
            continue
        out[tid] = {k: st.get(k) for k in ("build", "command", "at", "rc", "last")}
    return out, None


def support_book_path(mod):
    return os.path.join(rerun_dir(), "%s.support.json" % mod)


def route_support_reds(mod, reds, book, known, ended, do_file, now):
    """Give each red supporting test of `reds` (support_reds) ONE owner in the list: reuse the open item that the book
    {test: {item, build}} names (never an item found by name alone: two tests whose words were cut to fit share a
    name); file one (a free name, known) (do_file(name, title, why) -> (ok, text)) when there
    is none or it ended; never file again for an item that ended while the test stayed red on the same build (an item
    dropped as not worth the touch is not refiled by every rerun). ended(ids) -> the subset that ended. The item is
    advisory: it adds no certificate refusal and blocks no gate. Mutates book and known. -> {test: {item, filed, why}}
    ({item: None, error} when the filing failed)."""
    routes = {}
    cands = {t: (book.get(t) or {}).get("item") for t in reds}
    gone = ended([c for c in cands.values() if c]) if any(cands.values()) else set()
    for t in sorted(reds):
        red, prev, cand = reds[t], book.get(t) or {}, cands[t]
        if cand and cand not in gone:
            book[t] = {"item": cand, "build": prev.get("build") or red.get("build")}
            routes[t] = {"item": cand, "filed": False, "why": "its item is open"}
            continue
        if cand and prev.get("item") == cand and prev.get("build") == red.get("build"):
            routes[t] = {"item": cand, "filed": False, "why": "its item ended while it stayed red on this same build "
                         "(%s): not filed again until its build changes" % red.get("build")}
            continue
        name = cert_item_id(mod, t, known, "support")
        title = ("%s: supporting offline test %s is red on its build %s (it decides no bar, so no gate stops on it); "
                 "make it green or retire it (filed by the certificate rerun)" % (mod, t, red.get("build")))
        why = ("delegated: maturation_dispatch.py cert-rerun; %s ran %s red (rc %s, %s) at %s and no open item owes it, "
               "measured %s" % (mod, t, red.get("rc"), red.get("last"), red.get("at"), pac(now)))
        # an advisory item, never a whole build job: no provider (route_support_reds has no tick row; 09f523fa93
        # named one here and every red supporting test raised NameError)
        ok, text = do_file(name, title, why) if name else (False, "no free item name")
        if not ok:
            routes[t] = {"item": None, "filed": False, "error": str(text)}
            continue
        known.add(name)
        book[t] = {"item": name, "build": red.get("build")}
        routes[t] = {"item": name, "filed": True, "why": str(text)}
    return routes


def _route_support(clone, mod, cv, fx, now):
    """The worker's advisory step: support_reds, then route_support_reds against the dispatch clone's ledger, with the
    book kept beside the rerun result. -> (routes, error)."""
    reds, err = support_reds(clone, mod, cv.get("run"))
    if reds is None:
        return None, err
    if not reds:
        return {}, None
    path = support_book_path(mod)
    book = _read(path, {})
    book = book if isinstance(book, dict) else {}
    known = (fx.get("known") or known_items)()
    if not known:       # known_items reads 0 only blind: no name can be checked free, so nothing is filed
        return None, "the ledger's item names could not be read (0 read)"
    routes = route_support_reds(mod, reds, book, set(known), fx.get("ended") or (lambda ids: M.ledger_ended(REPO, ids)),
                                fx.get("file") or file_and_publish, now)
    _write(path, book)
    return routes, None


def rerun_derived(mod):
    """-> the files a certificate rerun writes and publishes for mod: derived, so its stamp commit may be dropped."""
    return ("design/concepts/%s/version/test_table.json" % mod, "design/concepts/%s/version/evidence/red_seen.json" % mod)


def conflict_paths(text):
    """-> the paths a publish's replay conflict lists ("stopped on a conflict in: a, b. Your commit ..."), [] when none.
    The list is read whole: a first-path read kept its comma and missed a two-file conflict
    (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_NINE)."""
    m = re.search(r"stopped on a conflict in: (.+?)(?:\. Your commit|\.?\s*$)", str(text or ""), re.M)
    return [x.strip() for x in m.group(1).split(",") if x.strip()] if m else []


def derived_conflict(text, mod):
    """-> True when a publish's replay conflict lies only in mod's derived rerun files (a race, never a hand merge)."""
    got = conflict_paths(text)
    return bool(got) and set(got) <= set(rerun_derived(mod))


_STRANDED = re.compile(r"reused (\S+) but its \./sync failed \(exit \d+\): REFUSED: local commit [0-9a-f]+ "
                       r"maturation: (\S+) certificate rerun on its build")


def stranded_stamp(error, mod):
    """-> the pool clone that a ./sync refused for mod's own certificate-rerun stamp commit, or None
    (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_NINE: a stamp commit left by a failed publish wedged every
    later rerun of WreckedMachines)."""
    m = _STRANDED.search(str(error or ""))
    return m.group(1) if m and m.group(2) == mod else None


def drop_stranded_stamp(clone, mod, runner, kw):
    """In mod's certificate-rerun pool clone, drop the local commits and edits that ./sync refused when they touch only
    the derived rerun files (the clone has one owner; the next run writes them again). -> a line saying what was
    dropped, or None when anything else is touched (it is kept: the refusal stands)."""
    ahead = ["git", "log", "--format=", "--name-only", "refs/remotes/origin/main..HEAD"]
    log = runner(ahead, cwd=clone, timeout=120, **kw)  # budget: class=call
    st = runner(["git", "status", "--porcelain", "--untracked-files=no"], cwd=clone, timeout=120, **kw)  # budget: class=call
    if log.returncode or st.returncode:
        return None
    paths = {ln.strip() for ln in (log.stdout or "").splitlines() if ln.strip()}
    paths |= {ln[3:].strip() for ln in (st.stdout or "").splitlines() if len(ln) > 3}
    if not paths or not paths <= set(rerun_derived(mod)):
        return None
    r = runner(["git", "reset", "--hard", "refs/remotes/origin/main"], cwd=clone, timeout=120, **kw)  # budget: class=call
    if r.returncode:
        return None
    return "dropped its own stranded stamp commit (%s) in %s" % (", ".join(sorted(paths)), clone)


def cert_rerun_worker(mod, key, unit, runner=subprocess.run, take=None, now=time.time, fx=None, code=None):
    """The unit's body: in its own full pool clone (synced to origin/main), refuse a slim clone when deciders read
    media, run `maturation.py certificate MOD --run --resume`, replay any applicable stored `red_seen` patches,
    publish changed evidence files by explicit path, route each red supporting test to one advisory item
    (_route_support: support_routes, or support_error), and write the result the tick reads (rerun_result). -> result.
    code: the commit whose code the tick runs. Its code files are laid over the pool clone for the certificate run and
    the replay (_look_cal_lay; a mod's own files stay at HEAD, as in the tick's clone) and put back before the publish:
    a stamp is a build id, and a stamp hashed by another build function than the tick's never matches its reading
    (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_THREE, 2026-12-10: the tick at the pointer b8c434fe05
    read ed6d9423 where origin/main's code had stamped 00947d43, and seven bars stayed stale after every rerun)."""
    res = {"mod": mod, "unit": unit, "key": key, "at": now(), "ok": None, "key_after": None, "published": None,
           "error": None, "code": code}
    clone, laid = None, []
    rel = "design/concepts/%s/version/test_table.json" % mod
    rel_red = "design/concepts/%s/version/evidence/red_seen.json" % mod
    kw = {"capture_output": True, "text": True, "stdin": subprocess.DEVNULL}
    take = take or (lambda item: DH.take_clone(item, full=True))
    try:
        try:
            clone, said = take("RIMMANDRAKE_RERUN_%s_CERTIFICATE" % mod.upper())
        except RuntimeError as e:
            # a stamp commit a failed publish left behind is derived: dropped, then the clone is taken again (repair and
            # continue; RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_NINE)
            stuck = stranded_stamp(str(e), mod)
            healed = stuck and drop_stranded_stamp(stuck, mod, runner, kw)
            if not healed:
                raise
            res["healed"] = healed
            clone, said = take("RIMMANDRAKE_RERUN_%s_CERTIFICATE" % mod.upper())
        res["clone"] = clone
        if code:
            laid = _look_cal_lay(clone, code, runner, kw)
            res["laid"] = len(laid)
        media_err = JC.clone_media_refusal(clone, mod)
        if media_err:
            raise RuntimeError(media_err)
        r = runner([sys.executable, os.path.join("src", "RimMandrake", "rimflow", "maturation.py"), "certificate", mod,
                    "--run", "--resume", "--json"], cwd=clone, timeout=RERUN_MAX_S, **kw)
        try:
            cv = json.loads(r.stdout or "")
        except ValueError:
            raise RuntimeError("certificate --run exit %d printed no verdict: %s" % (
                r.returncode, (r.stdout or "") + (r.stderr or "")))
        if isinstance(cv.get("run"), dict) and cv["run"].get("error"):
            raise RuntimeError(str(cv["run"]["error"]))
        orig_run = cv.get("run")
        has_rs = any(isinstance(x, dict) and x.get("status") == "REFUSED" and x.get("clause") == "red_seen"
                     for x in cv.get("rows") or [])
        if has_rs:
            rp = runner([sys.executable, os.path.join("src", "RimMandrake", "rimflow", "maturation.py"),
                         "red-seen", mod, "--replay", "--json"], cwd=clone, timeout=RERUN_MAX_S, **kw)
            try:
                rp_doc = json.loads(rp.stdout or "")
            except ValueError:
                rp_doc = {"error": "red-seen --replay exit %d printed no JSON: %s" % (
                    rp.returncode, (rp.stdout or "") + (rp.stderr or ""))}
            res["red_seen_replay"] = {k: rp_doc.get(k) for k in ("replayed", "failed", "skipped", "error")
                                      if k in rp_doc}
            if isinstance(rp_doc.get("certificate"), dict):
                cv = rp_doc["certificate"]
        res.update(ok=bool(cv.get("ok")), key_after=rerun_key(cv, JC.replayable_red_seen(clone, mod, cv)),
                   ran=orig_run)
        try:        # advisory: a red that decides no bar still gets one owner; its failure never stops the rerun
            res["support_routes"], err = _route_support(clone, mod, dict(cv, run=orig_run), fx or {}, now())
        except Exception as e:      # noqa: BLE001  the result says why
            res["support_routes"], err = None, "%s: %s" % (type(e).__name__, e)
        if err:
            res["support_error"] = err
        # the derived testq blocks are a file a tool makes: write them here so the same publish carries them (Pyrelands
        # reached Stage 6 on 2026-11-29 with 4 takeable checks and no block; the fifth hand resync). Exit 2 is its
        # refusal before the blind challenge, where the table stays as the judge saw it
        q = runner([sys.executable, os.path.join("src", "RimMandrake", "Utils", "testq", "testq_blocks.py"), "apply", mod],
                   cwd=clone, timeout=120, **kw)  # budget: class=call
        if q.returncode not in (0, 2):
            res["testq_error"] = "testq_blocks.py apply exit %d: %s" % (q.returncode, (q.stdout or "") + (q.stderr or ""))
        if laid:        # the clone's own code back before anything is published: only the records go out
            b = runner(["git", "checkout", "HEAD", "--", *laid], cwd=clone, timeout=300, **kw)  # budget: class=call
            if b.returncode:
                raise RuntimeError("git checkout HEAD exit %d: %s" % (b.returncode, b.stderr))
            laid = []
        watch = [rel, rel_red] if has_rs else [rel]
        g = runner(["git", "status", "--porcelain", "--", *watch], cwd=clone, timeout=120, **kw)  # budget: class=call
        dirty_paths = {ln[3:].strip() for ln in (g.stdout or "").splitlines() if len(ln) > 3 and ln[3:].strip()}
        changed = [pth for pth in watch if pth in dirty_paths]
        if changed:
            p = runner(["./publish", "-m", "maturation: %s certificate rerun on its build (dispatch, zero tokens)" % mod,
                        *changed], cwd=clone, timeout=21600, **kw)  # budget: class=publish
            m = re.search(r"PUBLISHED ([0-9a-f]{7,40})", (p.stdout or "") + (p.stderr or ""))
            out = (p.stdout or "") + (p.stderr or "")
            if m:
                res["published"] = m.group(1)
            elif derived_conflict(out, mod):
                # a newer table reached origin while the rerun worked (Pyrelands, 2026-11-22: a testq-blocks commit in
                # its 449 s): the stamp commit is derived and this clone has one owner, so it is dropped and the tick
                # starts the rerun again on the new table (cert_rerun_decide), never a hand merge
                runner(["git", "reset", "--hard", "origin/main"], cwd=clone, timeout=120, **kw)  # budget: class=call
                res.update(race=True, error="RERUN RACE: a newer %s reached origin while the rerun worked; its stamp "
                                            "commit was dropped and the rerun starts again" % ", ".join(conflict_paths(out)))
            else:
                res["error"] = "publish exit %d: %s" % (p.returncode, out)
        else:
            res["note"] = "the table did not change"
    except Exception as e:      # noqa: BLE001  the result says what failed; the tick reads it
        res["error"] = "%s: %s" % (type(e).__name__, e)
    finally:
        if clone and laid:      # the pool clone goes back as it came: the laid code never outlives the unit
            try:
                runner(["git", "checkout", "HEAD", "--", *laid], cwd=clone, timeout=300, **kw)  # budget: class=call
            except (OSError, subprocess.SubprocessError) as e:
                res["error"] = (res.get("error") or "") + "; laid code not put back: %s: %s" % (type(e).__name__, e)
    res["end"] = now()
    _write(os.path.join(rerun_dir(), "%s.json" % mod), res)
    return res


def card_look_refusal_spends(text, wait=None):
    """-> True when a card look's refused launch books a failed try. A wait spends none (AUT.wait_refusal), and a form
    refusal (form_fault.refusal: the fault is in an input and it names its REPAIR) spends none either: the repair run
    fixes the input and the look starts again."""
    if wait is None:
        wait = AUT.wait_refusal(text)
    return not (wait or str(text or "").startswith(FF.FORM_HEAD))


def launch_card_look(root, mod, model, cycle, cap, now, runner=None, *, maker_session=None, router_fx=None):
    import control as C
    import judge_beside as JB

    sha = RC.git_head(root)
    if not isinstance(sha, str):
        return 2, "The commit for the blind look could not be read", None
    # The look judges a commit origin/main holds (judge_beside.published_commit). The tick's own ledger commit is HEAD
    # until its push: Ignition's look on d75dd3de3023 (a "ledger: DISPATCHER notes" commit made 7 s before) exited 2 at
    # once on 2026-12-07 08:52 PST, wrote no record, and spent the visit's automatic cycle. Exit 1 of the ancestry test
    # is "not yet there": a wait that spends nothing; any other result goes on (published_commit refuses it by name).
    try:
        anc = subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", sha, "origin/main"],
                             capture_output=True, text=True, timeout=60).returncode  # budget: class=call
    except (OSError, subprocess.SubprocessError):
        anc = None
    if anc == 1:
        return 2, "%s the blind look of %s waits: this tree's HEAD %s is not on origin/main yet (its push is owed)" % (
            M.WAIT_MARK, mod, sha[:12]), None
    try:    # a blind look starts only on a built mod (design/specs/2026-12-03-mod-built-check/boundary.md)
        JB.built_or_refuse(root, mod, sha)
    except (JB.Refused, JB.CouldNotLook) as exc:
        return 2, "The blind look of %s did not start: %s" % (mod, exc), None
    try:    # a judge that answered malformed twice is not asked again until the Conductor lifts its stop (a wait: no try is spent)
        JB.refuse_if_malformed_stopped(mod, "blind_round")
    except JB.MalformedStop as exc:
        return 2, str(exc), None
    except JB.CouldNotLook as exc:
        return 2, "The blind look of %s did not start: %s" % (mod, exc), None
    rfx = dict(router_fx or {})
    binds_on, _ = router_binds_on(rfx)
    if binds_on:
        # the room question the judge loop asks first (judge_beside.look_route), asked here before any pool clone is made
        # or unit started: a "wait" here launches nothing and the wait with its reason goes on the mod's line
        try:
            jroute = JB.look_route(mod, "blind_round", model, maker_session=maker_session,
                                   rfx=dict(rfx, router_binds=True))
        except JB.RouteWait as exc:     # no room, a hold, a stop: ends by itself, no repair owed (AUT.wait_refusal)
            return 2, "%s the blind look of %s waits on router: %s" % (M.WAIT_MARK, mod, exc), None
        except JB.Refused as exc:
            return 2, "The blind look of %s was refused by the router: %s" % (mod, exc), None
        model = jroute.get("model") or model
    try:    # the room builds dry before the unit starts: an input it cannot read is found here and spends no try
        JB.dry_room_or_refuse(root, mod, "blind_round", sha)
    except JB.Refused as exc:
        return 2, str(exc), None
    except JB.CouldNotLook as exc:
        return 2, "The blind look of %s did not start: %s" % (mod, exc), None
    unit = "rm-card-look-%s-%d-%s" % (mod.lower(), cycle, sha[:12])
    store = JB.look_store()
    os.makedirs(store, exist_ok=True)
    log = os.path.join(store, unit + ".log")
    script = os.path.join(HERE, "judge_beside.py")
    argv = ["--user", "--quiet", "--collect", "-p", "RuntimeMaxSec=%d" % RERUN_MAX_S,
            "-p", "StandardOutput=append:" + log, "-p", "StandardError=inherit",
            "--working-directory", root, "--setenv", "PATH=" + os.environ.get("PATH", "/usr/bin:/bin"),
            "--setenv", "RM_CARDS_LOOK_STORE=" + store, "--setenv", "RM_ROLE_UNIT=" + unit,
            "--setenv", "RM_CONTROL_DB=" + C.db_path(), *DH.machine_setenv(),
            "--", sys.executable, script, "look", mod, "blind_round", "--sha", sha, "--model", model,
            "--cycle", str(cycle), "--cap-tokens", str(cap)]
    try:
        out = C.launch_unit(argv, {"family": "card_look", "mod": mod, "stage": "blind_challenge", "unit": unit},
                            runner=runner, text=True, capture_output=True, timeout=60,  # budget: class=call
                            stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "Judge launch: %s" % exc, None
    if out.returncode:
        return out.returncode, getattr(out, "why", None) or ((out.stdout or "") + (out.stderr or "")).strip(), None
    return 0, "STARTED %s beside %s (log %s)" % (unit, mod, log), unit


# ---- the look judges' brief is calibrated before a card look (RIMMANDRAKE_FIX_BLIND_LOOK_REFUSED_EVERY_BAR_ON_PACKET_FAULTS;
# design/specs/2026-12-01-stages-are-report-cards/boundary.md). ExplosiveKnockback 0.3.0, 2026-12-06: the card look ran
# about 1.5 M tokens under a blind_round brief that read UNTESTED (an edit of judge_beside.py's look reset it after the
# 03:31Z calibration). Only a CALIBRATED brief's refusal starts a repair, so the REFUSE had no consequence and the tick
# paused for a hand calibration; the four look rows had been calibrated by hand four times in four days. Now the tick
# calibrates the brief in its own unit, before any card look, and launches no card look under a brief that is not
# CALIBRATED. One book for the machine (the brief is one for every mod): sdir()/look_cal/book.json {key, unit, at,
# tries, families}; the unit writes result.json.
# The brief is read at the code the tick runs (RIMMANDRAKE_REPAIR_LOOK_CALIBRATION_HASH_THE_TICK_DOES_NOT_READ, Ignition
# 2026-12-07): ~/rm/dispatch runs the verified pointer's code under a newer HEAD (verified_pointer.py), and the card look
# runs judge_beside.py from there, so the tick's key is the pointer's brief. The unit calibrated its pool clone at
# origin/main instead (rows at c05ba83a731dbf82 against key b347538ad3b5669e) twice, and Ignition stopped on spent tries.
# The tick now hands the unit its running commit; the unit lays that commit's code, checks the key before it spends,
# and a unit at another hash names itself and costs no try.

LOOK_CAL_FAMILIES = ("blind_round", "code_fix")     # the card look and its judge loop's validation looks
# budget: danger=a calibration unit that never ends holds every card look behind it; the bound is the sum of the two
# budget: rows' timeout_s (each the sum of its per-call deadlines: blind_round 68400 s, code_fix 10800 s) and one publish
# budget: (21600 s); longest=305 s (blind_round paid run, waitalive 2026-12-02)
LOOK_CAL_MAX_S = 68400 + 10800 + 21600


def look_cal_dir():
    d = os.path.join(sdir(), "look_cal")
    os.makedirs(d, exist_ok=True)
    return d


def look_cal_key(rows, root, families=LOOK_CAL_FAMILIES):
    """-> the key of the look judges' brief: "family:hash,..." of each family's brief files read in root."""
    import refusal_contract as RCON
    return ",".join("%s:%s" % (fam, RCON.brief_hash((rows.get(fam) or {}).get("brief") or [], root))
                    for fam in families)


def look_cal_facts(root):
    """-> what decide_blind reads of the look judges' calibration: {"status": {family: status}, "key": the briefs' hash
    in root, "code": the commit whose code root runs (running_code; None when unread), "book": the last launch,
    "result": its unit's result, "live": True/False/None (could not look), "landed": rerun_landed of the result's
    publish}; {"error": why} when the registry could not be read."""
    try:
        import refusal_contract as RCON
        reg = RCON.load_calibration()["families"]
        status = {fam: RCON.status(fam) for fam in LOOK_CAL_FAMILIES}
        key = look_cal_key(reg, RCON.calibration_root())
    except Exception as e:      # noqa: BLE001  could not look: the row says why and no look launches on it
        return {"error": "%s: %s" % (type(e).__name__, e)}
    code = None
    if any(st != "CALIBRATED" for st in status.values()):     # only a launch reads it: one git call, then
        code, _why = code_commit(running_code(root))
    d = look_cal_dir()
    book, res = _read(os.path.join(d, "book.json"), None), _read(os.path.join(d, "result.json"), None)
    book = book if isinstance(book, dict) else None
    res = res if isinstance(res, dict) else None
    live = False
    if book and book.get("unit") and not (res and res.get("unit") == book["unit"]):
        live = unit_active(book["unit"])
    return {"status": status, "key": key, "code": code, "book": book, "result": res, "live": live,
            "landed": rerun_landed(root, res) if res else None}


def look_cal_said(lc):
    """-> None when a card look may launch: each family of LOOK_CAL_FAMILIES reads CALIBRATED, or lc is None (a caller
    that did not read it). Else (decision, why, need): "look_cal" starts the calibration unit; "live" waits for a live
    unit or for this tree to take its publish; "stopped" when the brief FAILED (a fault of substance: the brief judges a
    planted case wrong) or mod_pipeline.look_cal_tries units on this brief gave no CALIBRATED row; "blind" when it could not look."""
    if lc is None:
        return None
    if lc.get("error"):
        return ("blind", "the look judges' calibration could not be read (%s); no card look launches on a blind "
                "reading" % lc["error"], None)
    todo = [fam for fam in LOOK_CAL_FAMILIES if (lc.get("status") or {}).get(fam) != "CALIBRATED"]
    if not todo:
        return None
    said = ", ".join("%s %s" % (fam, lc["status"].get(fam)) for fam in todo)
    key, book, res = lc.get("key"), lc.get("book") or {}, lc.get("result") or {}
    mine = bool(key) and book.get("key") == key
    if mine and lc.get("live"):
        return ("live", "the look judges' brief (%s) is being calibrated by %s; the card look waits for it"
                % (said, book.get("unit")), None)
    if mine and lc.get("live") is None:
        return ("blind", "the calibration unit %s could not be read; no card look launches on a blind reading"
                % book.get("unit"), None)
    ended = mine and res.get("unit") == book.get("unit")
    if ended and res.get("key_mismatch"):
        why = ("the calibration unit %s would have calibrated another brief than the tick reads (%s); a fault of the "
               "unit, not of the brief: it spent nothing and counts no try" % (book.get("unit"), res["key_mismatch"]))
        return ("stopped", why, "%s; a fixer repairs look_cal_worker in maturation_dispatch.py (it lays the tick's "
                "running code in its clone before it hashes the brief), and the tick calibrates again" % why)
    got = res.get("status") if ended and isinstance(res.get("status"), dict) else {}
    failed = [fam for fam in todo if got.get(fam) == "FAILED"]
    if failed:
        why = ("the look judges' brief FAILED its calibration (%s, unit %s: a planted case came out the other way)"
               % (", ".join(failed), book.get("unit")))
        return ("stopped", why, "%s; nothing launches on a brief that judges a planted case wrong: a fixer repairs the "
                "brief in judge_beside.py (JUDGE_INSTRUCTIONS, the look prompts) until the cases of "
                "look_judge_calibration.py come out as planted, and the tick calibrates it again when it changes" % why)
    if ended and res.get("published") and all(got.get(fam) == "CALIBRATED" for fam in todo) \
            and lc.get("landed") is not True:
        return ("live", "the calibration %s published %s; this tree has not synced it yet" % (
            book.get("unit"), res["published"]), None)
    tries = int(book.get("tries") or 0) if mine else 0
    if tries >= CS.setting("mod_pipeline.look_cal_tries"):
        why = ("the look judges' brief (%s) was calibrated %d times at this brief and gave no CALIBRATED row (last: %s)"
               % (said, tries, res.get("error") or res.get("status") or "no result"))
        return ("stopped", why, "%s; nothing launches: the Conductor reads %s" % (why, os.path.join(look_cal_dir(),
                                                                                                  "result.json")))
    return ("look_cal", "the look judges' brief reads %s; the tick calibrates it in its own unit before any card look, "
            "so no look is spent under a brief whose refusal could start nothing" % said, None)


def watch_cal_dir():
    """The judge calibration watch's unit results and log (judge_calibration_watch.py): one result file per family."""
    d = os.path.join(look_cal_dir(), "watch")
    os.makedirs(d, exist_ok=True)
    return d


def watch_cal_max_s(families):
    """The hang guard of a watch unit: the longest `timeout_s` of its rows (the sum of their per-call deadlines) and one
    publish (21600 s) and an hour for the clone."""
    import refusal_contract as RCON
    reg = RCON.load_calibration()["families"]
    return max([int((reg.get(f) or {}).get("timeout_s") or 600) for f in families] or [600]) + 21600 + 3600


def look_cal_unit(families, key, runner=None, now=None, code=None, watch=False):
    """Start `maturation_dispatch.py look-cal` as its own transient user unit (bounded by LOOK_CAL_MAX_S; the tick never
    waits on it). -> (rc, text, unit). code: the commit whose code the tick runs (the unit calibrates the brief there).
    watch: the judge calibration watch's unit (any family, bounded by its row's deadline; its result is in watch_cal_dir).
    runner None: control's own, whose test-process guard refuses a real start from a test (a selftest of 2026-12-06
    that passed subprocess.run here started a real unit)."""
    unit = "rm-%s-%d" % ("judge-cal" if watch else "look-cal", int(now or time.time()))
    log = os.path.join(watch_cal_dir() if watch else look_cal_dir(), "look_cal.log")
    max_s = watch_cal_max_s(families) if watch else LOOK_CAL_MAX_S
    argv = ["--user", "--quiet", "--collect", "-p", "RuntimeMaxSec=%d" % max_s,
            "-p", "StandardOutput=append:" + log, "-p", "StandardError=append:" + log, "--working-directory", REPO,
            "--setenv", "PATH=" + os.environ.get("PATH", "/usr/bin:/bin"), "--setenv", "RM_MATURATION_DISPATCH_DIR=" + sdir(),
            "--", sys.executable, os.path.abspath(__file__), "look-cal", ",".join(families), "--key", key, "--unit", unit] + (
                ["--code", code] if code else []) + (["--watch"] if watch else [])
    import control as C     # the one admission point (control.py)
    spec = {"family": "look_cal", "unit": unit, "work": "pipeline"}
    if not watch:
        spec["stage"] = "blind_challenge"
    try:
        r = C.launch_unit(argv, spec, runner=runner,
                          capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)  # budget: class=call
    except (OSError, subprocess.SubprocessError) as e:
        return 1, "systemd-run failed: %s: %s" % (type(e).__name__, e), None
    if r.returncode:
        return r.returncode, getattr(r, "why", None) or "systemd-run exit %d: %s" % (
            r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()), None
    return 0, "STARTED %s: the %s brief calibrated (%s; log %s)" % (
        unit, "judge's" if watch else "look judges'", ",".join(families), log), unit


def look_cal_launch(row, now, fx):
    """execute's act for a row whose decision is look_cal: start the unit once per brief and tick, book it. -> True when
    a unit is up (this row's, or one another row of this tick started)."""
    key = row["look_cal_key"]
    for k in ("release", "refund"):     # the card look these belong to has not started: its own launch spends them
        row.pop(k, None)
    path = os.path.join(look_cal_dir(), "book.json")
    prior = _read(path, None)
    prior = prior if isinstance(prior, dict) else {}
    if prior.get("key") == key and prior.get("at") == now and prior.get("unit"):
        row.update(decision="live", waits_on=prior["unit"], why="%s calibrates the look judges' brief (started this "
                   "tick); the card look launches on a later tick" % prior["unit"])
        return True
    try:
        rc, text, unit = (fx.get("look_cal") or look_cal_unit)(row["look_cal_families"], key,
                                                               code=row.get("look_cal_code"))
    except Exception as e:      # noqa: BLE001  a start that raised is a start that failed
        rc, text, unit = 1, "%s: %s" % (type(e).__name__, e), None
    unit = unit if rc == 0 else None
    if not unit and AUT.wait_refusal(text):
        row.update(decision="launch_wait", why=str(text))
        return False
    # a try is a unit that did not start or that ended with its result; a unit killed before its result (a system
    # failure) spends none (CLAUDE.md §Stops that the work did not cause)
    res = _read(os.path.join(look_cal_dir(), "result.json"), None)
    ended = not prior.get("unit") or (isinstance(res, dict) and res.get("unit") == prior.get("unit"))
    if ended and prior.get("unit") and res.get("key_mismatch"):     # the unit's own fault: no try of the brief
        ended = False
    tries = (int(prior.get("tries") or 0) + (1 if ended else 0)) if prior.get("key") == key else 1
    _write(path, {"key": key, "unit": unit, "at": now, "families": list(row["look_cal_families"]),
                  "failed": None if unit else str(text), "tries": max(tries, 1)})
    if unit:
        row.update(decision="live", waits_on=unit, why="%s; the card look launches on a later tick, once the brief "
                   "reads CALIBRATED" % text)
        return True
    row.update(decision="launch_failed", why=str(text), need="%s: the look judges' calibration did not start (%s)"
               % (row["mod"], text))
    return False


def _look_cal_lay(clone, code, runner, kw):
    """Lay `code`'s bytes of every code file (verified_pointer.is_code) that differs from the clone's HEAD and that
    `code` holds, as the verified-pointer overlay lays them in the tick's clone. -> the paths laid."""
    import verified_pointer as VP
    d = runner(["git", "diff", "--name-only", "-z", "--no-renames", "HEAD", code], cwd=clone, timeout=300, **kw)  # budget: class=call
    if d.returncode:
        raise RuntimeError("git diff HEAD %s exit %d: %s" % (code, d.returncode, d.stderr))
    paths = [p for p in (d.stdout or "").split("\0") if p and VP.is_code(p)]
    if not paths:
        return []
    t = runner(["git", "ls-tree", "-r", "-z", "--name-only", code, "--", *paths], cwd=clone, timeout=300, **kw)  # budget: class=call
    if t.returncode:
        raise RuntimeError("git ls-tree %s exit %d: %s" % (code, t.returncode, t.stderr))
    held = [p for p in (t.stdout or "").split("\0") if p]
    if held:
        c = runner(["git", "checkout", code, "--", *held], cwd=clone, timeout=300, **kw)  # budget: class=call
        if c.returncode:
            raise RuntimeError("git checkout %s exit %d: %s" % (code, c.returncode, c.stderr))
    return held


def look_cal_worker(families, key, unit, runner=subprocess.run, take=None, now=time.time, code=None, watch=False):
    """The unit's body: in its own pool clone (synced to origin/main), with the code of `code` (the commit the tick
    runs) laid over it, check that the brief there hashes to `key` before anything spends; then `refusal_contract.py
    calibrate --model <families>` (a paid run of the planted cases), put the clone back, publish only the families' rows
    by path, and write the result the tick reads: {unit, key, calibrated_key, status: {family: status}, published,
    error, key_mismatch}. A brief at another hash than `key` is the unit's own fault (key_mismatch): nothing runs.
    watch: the judge calibration watch's unit: the key is the families' own (look_cal_key over `families`), the calibrate
    run is bounded by the rows' deadlines, and the result is <watch_cal_dir>/<family>.json."""
    import refusal_contract as RCON
    res = {"unit": unit, "key": key, "code": code, "families": list(families), "at": now(), "status": None,
           "published": None, "error": None}
    reg = "infrastructure/state/judge_calibration"
    kw = {"capture_output": True, "text": True, "stdin": subprocess.DEVNULL}
    clone, laid = None, []
    try:
        clone, _said = (take or DH.take_clone)("RIMMANDRAKE_CALIBRATE_LOOK_JUDGE_BRIEFS")
        res["clone"] = clone
        if code:
            laid = _look_cal_lay(clone, code, runner, kw)
            res["laid"] = len(laid)
        here = look_cal_key(RCON.load_calibration(os.path.join(clone, reg))["families"], clone,
                            families=tuple(families) if watch else LOOK_CAL_FAMILIES)
        res["calibrated_key"] = here
        if here != key:
            res["key_mismatch"] = "the tick asked for %s; unit %s read %s in %s at code %s" % (
                key, unit, here, clone, code or "HEAD (none given)")
            raise RuntimeError(res["key_mismatch"])
        r = runner([sys.executable, os.path.join("src", "RimMandrake", "rimflow", "refusal_contract.py"), "calibrate",
                    "--model", ",".join(families)], cwd=clone, timeout=watch_cal_max_s(families) if watch else LOOK_CAL_MAX_S,
                   **kw)
        res["out"] = (r.stdout or "") + (r.stderr or "")     # whole: a status table of one line per family
        if r.returncode:
            raise RuntimeError("calibrate exit %d: %s" % (r.returncode, res["out"]))
        status = {}
        stale = {}
        for fam in families:
            with open(os.path.join(clone, reg, fam + ".json"), encoding="utf-8") as fh:
                row_data = json.load(fh)
            if isinstance(row_data, dict):
                status[fam] = row_data.get("status") or "UNTESTED"
                stale[fam] = bool(row_data.get("hash") != RCON.brief_hash(row_data.get("brief") or [], clone))
            else:
                status[fam] = "UNTESTED"
                stale[fam] = True
        res["status"] = status
        res["stale"] = stale
        g = runner(["git", "status", "--porcelain", "--untracked-files=no"], cwd=clone, timeout=120, **kw)  # budget: class=call
        if g.returncode:
            raise RuntimeError("git status exit %d: %s" % (g.returncode, g.stderr))
        changed = [ln[3:].strip() for ln in (g.stdout or "").splitlines() if ln[3:].strip()]
        mine = {"%s/%s.json" % (reg, fam) for fam in families}
        rels = [p for p in changed if p in mine]
        # another family's row that the laid code re-hashed, and any other tracked file that the calibrate run rewrote
        # (the set-down judge's agreement table), is not this unit's to publish: it goes back, so the pool clone is not
        # left dirty and stranded (work_belt-20261207190254: disk.pool_breach on judge_agreement.md)
        laid += [p for p in changed if p not in mine and p not in laid]
        if laid:
            b = runner(["git", "checkout", "HEAD", "--", *laid], cwd=clone, timeout=300, **kw)  # budget: class=call
            if b.returncode:
                raise RuntimeError("git checkout HEAD exit %d: %s" % (b.returncode, b.stderr))
            laid = []
        if rels:
            msg = ("maturation: the look judges' brief calibrated before a card look (%s: %s; dispatch unit %s)"
                   % (key, ", ".join("%s %s" % kv for kv in sorted(status.items())), unit))
            why = ("The tick calibrates the look judges' brief in its own unit "
                   "before it launches a card look (RIMMANDRAKE_FIX_BLIND_LOOK_REFUSED_EVERY_BAR_ON_PACKET_FAULTS), "
                   "at the code the tick runs (%s)." % (code or "HEAD"))
            if watch:
                if any(stale.values()):
                    parts = ["%s %s%s" % (k, v, " (stale: no verdict)" if stale.get(k) else "")
                             for k, v in sorted(status.items())]
                    msg = ("judge calibration: %s attempt recorded with no verdict (%s; dispatch unit %s)"
                           % (",".join(families), ", ".join(parts), unit))
                    why = ("judge_calibration_watch.py started this unit because the judge's own words changed since "
                           "its last calibration (RIMMANDRAKE_KEEP_JUDGE_AUTHORITY_WHEN_A_NEARBY_FILE_CHANGES); the "
                           "attempt gave no verdict, so the row records last_attempt and keeps its earlier status "
                           "until renewed.")
                else:
                    msg = ("judge calibration: %s calibrated after its words changed (%s; dispatch unit %s)"
                           % (",".join(families), ", ".join("%s %s" % kv for kv in sorted(status.items())), unit))
                    why = ("judge_calibration_watch.py started this unit because the judge's own words changed since its last "
                           "calibration (RIMMANDRAKE_KEEP_JUDGE_AUTHORITY_WHEN_A_NEARBY_FILE_CHANGES); the row keeps its "
                           "earned status until this run ends, and only a FAILED result removes it.")
            p = runner(["./publish", "-m", msg, "-m", why] + rels,
                       cwd=clone, timeout=21600, **kw)  # budget: class=publish
            out = (p.stdout or "") + (p.stderr or "")
            m = re.search(r"PUBLISHED ([0-9a-f]{7,40})", out)
            if not m:
                raise RuntimeError("publish exit %d: %s" % (p.returncode, out))
            res["published"] = m.group(1)
        else:
            res["note"] = "the rows did not change"
    except Exception as e:      # noqa: BLE001  the result says what failed; the tick reads it
        res["error"] = "%s: %s" % (type(e).__name__, e)
    finally:
        if clone and laid:      # the pool clone goes back as it came: the laid code never outlives the unit
            try:
                runner(["git", "checkout", "HEAD", "--", *laid], cwd=clone, timeout=300, **kw)  # budget: class=call
            except Exception as e:      # noqa: BLE001  said in the result; the next ./sync of the clone reads it
                res["error"] = (res["error"] or "") + "; the laid code could not go back: %s: %s" % (
                    type(e).__name__, e)
    res["end"] = now()
    _write(os.path.join(watch_cal_dir(), "%s.json" % ",".join(families)) if watch
           else os.path.join(look_cal_dir(), "result.json"), res)
    return res


# ---- the deploy of a mod's game copy, in its own unit (RIMMANDRAKE_RUN_VISIT_DEPLOY_OUTSIDE_TICK_HELD_IT_FOURTEEN_MIN;
# design/specs/2026-11-24-game-deploy-own-unit/boundary.md): the plan, the --apply and the second plan held the tick 998 s
# on 2026-11-24, and no other mod could start. One book per mod, s["game_deploy"]: {unit, game, kind, key, at, tries,
# ended, result, stale}. Only the tick writes it; the unit writes its result file.

DEPLOY_MAX_S = 10 * 998    # the unit's hang guard: a hung deploy would hold the game's lock for good; the one measured ran 998 s  # budget: class=deploy


def game_deploy_dir():
    d = os.path.join(sdir(), "game_deploy")
    os.makedirs(d, exist_ok=True)
    return d


def game_deploy_result(mod):
    """-> the last deploy unit's result for mod (game_deploy_worker writes it), or None."""
    r = _read(os.path.join(game_deploy_dir(), "%s.json" % mod), None)
    return r if isinstance(r, dict) else None


def game_deploy_unit(mod, game, kind, purpose, seat="BENCH", now=None):
    """Start `maturation_dispatch.py game-deploy MOD` as its own transient user unit. -> (rc, text, unit)."""
    unit = "rm-game-deploy-%s-%d" % (re.sub(r"[^a-z0-9]+", "-", mod.lower()).strip("-"), int(now or time.time()))
    log = os.path.join(game_deploy_dir(), "%s.log" % mod)
    argv = ["--user", "--quiet", "--collect", "-p", "RuntimeMaxSec=%d" % DEPLOY_MAX_S, "-p", "Nice=10",
            "-p", "StandardOutput=append:" + log, "-p", "StandardError=append:" + log, "--working-directory", REPO,
            "--setenv", "PATH=" + os.environ.get("PATH", "/usr/bin:/bin"), "--setenv", "RM_MATURATION_DISPATCH_DIR=" + sdir(),
            "--", sys.executable, os.path.abspath(__file__), "game-deploy", mod, "--game", game, "--kind", kind,
            "--purpose", purpose, "--seat", seat, "--unit", unit]
    import control as C     # the one admission point (control.py)
    try:
        r = C.launch_unit(argv, {"family": "game_deploy", "unit": unit, "mod": mod}, capture_output=True, text=True,
                          timeout=1800, stdin=subprocess.DEVNULL)  # budget: class=call
    except (OSError, subprocess.SubprocessError) as e:
        return 1, "systemd-run failed: %s: %s" % (type(e).__name__, e), None
    if r.returncode:
        return r.returncode, "systemd-run exit %d: %s" % (r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()), None
    return 0, "STARTED %s: %s on %s, zero tokens (log %s)" % (unit, purpose, _GN.show(game), log), unit


def game_deploy_worker(mod, game, kind, purpose, unit, seat="BENCH", runner=subprocess.run, take=None, now=time.time):
    """The unit's body: in a pool clone synced to origin/main (the tick's own tree may sync under a deploy), one per game,
    `maturation.py game-repair`; its verdict is written for the tick (game_deploy_result). -> the result."""
    res = {"mod": mod, "unit": unit, "game": game, "kind": kind, "at": now(), "state": "fail", "text": UNM, "sha": None,
           "generation": None, "paths": []}
    try:
        clone, said = (take or DH.take_clone)("RIMMANDRAKE_DEPLOY_GAME_BUILD_TO_%s" % _GN.show(game).upper())
        res["clone"] = clone
        r = runner([sys.executable, os.path.join("src", "RimMandrake", "rimflow", "maturation.py"), "game-repair", mod,
                    "--game", game, "--kind", kind, "--purpose", purpose, "--seat", seat], cwd=clone,
                   capture_output=True, text=True, stdin=subprocess.DEVNULL)    # bounded by the unit's RuntimeMaxSec
        got = None
        for ln in reversed((r.stdout or "").strip().splitlines()):
            try:
                got = json.loads(ln)
                break
            except ValueError:
                continue
        if isinstance(got, dict) and got.get("state") in ("ok", "wait", "fail"):
            res.update({k: got.get(k) for k in ("state", "text", "sha", "generation", "paths")})
        else:
            res["text"] = "game-repair exit %d printed no verdict: %s" % (
                r.returncode, (r.stdout or "") + (r.stderr or ""))
    except Exception as e:      # noqa: BLE001  the result says what failed; the tick reads it
        res["text"] = "%s: %s" % (type(e).__name__, e)
        if AUT.wait_refusal(res["text"]):
            res["state"] = "wait"
    res["end"] = now()
    _write(os.path.join(game_deploy_dir(), "%s.json" % mod), res)
    return res


def unit_active(unit):
    """-> True when the unit runs, False when systemd says it ended or is not there, None when it could not look."""
    import role_launch as RL
    state = RL.unit_state(unit)
    return None if state == "unknown" else state not in ("inactive", "failed", "not-found")


def _generation(game):
    import game_lock as GL
    return GL.query(game, pipe=False).get("generation")


def deploy_stale(root, res, generation=None):
    """-> why an ended visit deploy no longer says what the game plays, or None. A source change under its paths, another
    run's hold of that game since (a helper may have deployed its own build), or a reading that could not be made. A tree
    that does not hold the deploy's commit yet is behind the game's copy, so it is not stale."""
    sha = res.get("sha")
    if not sha:
        return "the deploy recorded no commit"
    try:
        if (generation or _generation)(res.get("game")) != res.get("generation"):
            return "another run took a hold of %s since the deploy" % _GN.show(res.get("game") or "a")
        kw = {"capture_output": True, "text": True, "timeout": 60, "stdin": subprocess.DEVNULL}
        if subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", "HEAD"], **kw).returncode:
            return "the tree's commit could not be read"
        if subprocess.run(["git", "-C", root, "cat-file", "-e", sha + "^{commit}"], **kw).returncode:
            return None
        if subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", sha, "HEAD"], **kw).returncode == 1:
            return None
        rc = subprocess.run(["git", "-C", root, "diff", "--quiet", sha, "HEAD", "--"] + list(res.get("paths") or ["src"]),
                            **kw).returncode
    except Exception as e:      # noqa: BLE001  could not look is never fresh
        return "the deploy's freshness could not be read (%s: %s)" % (type(e).__name__, e)
    return None if rc == 0 else "%s changed since %s" % (", ".join(res.get("paths") or ["src"]), sha[:10]) \
        if rc == 1 else "git diff exited %d" % rc


def game_deploy_first(st, now, advancing):
    """-> {game: mod}: each game where an advancing mod's deploy ended at THIS tick with an ok, fresh result. That mod's
    visit is the next act on the game, so for this one tick no other mod starts a deploy there. One tick only: a mod
    that cannot launch then (slots, load, a hold) keeps no claim, so the game never waits on it.
    The danger: 2026-12-12, 11:03 to 11:20 PM PST: three mods and one free game; the mod earlier in the list started a
    deploy on the game where another mod's deploy had just ended, its hold made that deploy stale (deploy_stale), and
    13 deploy units ran with no visit."""
    out = {}
    for mod in advancing or []:
        gd = ((st.get("mods") or {}).get(mod) or {}).get("game_deploy")
        res = (gd.get("result") or {}) if isinstance(gd, dict) else {}
        if (isinstance(gd, dict) and gd.get("ended") == now and res.get("state") == "ok" and not gd.get("stale")
                and gd.get("game")):
            out.setdefault(gd["game"], mod)
    return out


def deploy_first_games(cfg, mod, games):
    """-> (the games `mod` may pick now, a why for each game left to another mod's fresh deploy)."""
    first = cfg.get("_deploy_first") or {}
    mine = [g for g in games if first.get(g) in (None, mod)]
    return mine, ["%s: the deploy of %s ended on it, so that visit goes first" % (_GN.show(g), first[g])
                  for g in games if g not in mine]


def game_reservations(games):
    """-> {game: reservation} of the local games a deploy kept for a visit (driver_lock.reserve), expired ones too. A game
    whose lock path or record cannot be read is left out: a reservation is a courtesy, never a stop."""
    import game_lock as GL
    out = {}
    for g in games or []:
        try:
            rec = None if _GN.elsewhere(g) else GL.reservation(g)
        except Exception:       # noqa: BLE001  could not look: no claim (the one-tick claim of game_deploy_first stays)
            rec = None
        if rec and not rec.get("attempt"):     # a run keep ends by its own rule (driver_lock.run_keep), not here
            out[g] = rec
    return out


def game_reserve_sync(cfg, advancing, now, fx=None):
    """Before the decision: the games a deploy kept for a visit are read, and each one that ended is freed. -> ({game: mod}
    of the reservations that stand, the lines that say what was freed). One ends at its `until` (driver_lock.RESERVE_S: a
    mod whose driver never starts must not keep a game from all others) or when its mod no longer advances (a hold, a
    pause: that visit will not start); a take by the served mod ended it already, at the take."""
    import game_lock as GL
    fx = fx or {}
    games = [g for g in (cfg.get("game_instances") or ["a"]) if not _GN.elsewhere(g)]
    read = fx.get("reservations") or game_reservations
    kept, said = {}, []
    for g, rec in (read(games) or {}).items():
        mod = rec.get("mod")
        if now >= rec.get("until", 0):
            why = "ended unused after %d min: that visit's driver did not take the game in time" % ((now - rec.get("at", now)) // 60)
        elif mod not in (advancing or []):
            why = "was freed: %s no longer advances, so that visit will not start" % mod
        else:
            kept[g] = mod
            continue
        GL.unreserve(g, mod)
        said.append("%s: the reservation for %s's visit %s" % (_GN.show(g), mod, why))
    return kept, said


def game_deploy_running(s):
    gd = s.get("game_deploy")
    return gd if isinstance(gd, dict) and gd.get("unit") and not gd.get("ended") else None


def game_deploy_sync(root, st, now, fx=None):
    """Before the decision: each mod's running deploy unit is read. Its own result ends it; a unit that systemd says is
    gone with no result ended as `lost`; one that could not be looked at still runs. An ended visit deploy's freshness is
    read again (deploy_stale)."""
    fx = fx or {}
    active, stale = fx.get("unit_active") or unit_active, fx.get("deploy_stale") or deploy_stale
    for mod, s in (st.get("mods") or {}).items():
        gd = s.get("game_deploy") if isinstance(s, dict) else None
        if not isinstance(gd, dict):
            continue
        if game_deploy_running(s):
            res = game_deploy_result(mod)
            if not (res and res.get("unit") == gd["unit"]):
                if active(gd["unit"]) is not False:
                    continue
                res = game_deploy_result(mod)       # it may have written its result between the two reads
                if not (res and res.get("unit") == gd["unit"]):
                    res = {"unit": gd["unit"], "state": "lost", "game": gd.get("game"), "text":
                           "the deploy unit %s ended and left no result (killed, or it never ran)" % gd["unit"]}
            gd.update(ended=now, result=res)
        if (gd.get("result") or {}).get("state") == "ok" and gd.get("kind") in ("visit", "share"):
            gd["stale"] = stale(root, gd["result"])


def game_deploy_drivers(st):
    """-> {unit: game} of the running deploy units: each drives its game as a live driver does (it may not hold the lock
    yet: its clone is synced first)."""
    out = {}
    for s in (st.get("mods") or {}).values():
        gd = game_deploy_running(s) if isinstance(s, dict) else None
        if gd:
            out[gd["unit"]] = gd.get("game") or "a"
    return out


def game_deploy_ended(cfg, mod, s, kind, key):
    """-> the ended deploy's result that this act may use, or None when a deploy is to be started (none yet, another act's,
    a wait, a stale one, or a lost one with a try left)."""
    gd = s.get("game_deploy")
    if not isinstance(gd, dict) or not gd.get("ended") or (gd.get("kind"), gd.get("key")) != (kind, key):
        return None
    res = gd.get("result") or {}
    if res.get("state") == "wait" or (res.get("state") == "ok" and gd.get("stale")):
        return None
    if res.get("state") == "lost" and AUT.tries_left(cfg, mod, gd.get("tries")):
        return None
    return res


def game_deploy_live(put, gd, what):
    """The row of a mod whose deploy unit runs: live, and the unit is what it waits on."""
    put("live", "the deploy unit %s (zero tokens) on %s: %s" % (gd["unit"], _GN.show(gd.get("game") or "a"), what))


def game_deploy_launch(cfg, st, row, kind, key, game, purpose, now, fx):
    """Start the deploy unit and book it. A start that failed for a cause that ends by itself is a wait; any other is the
    deploy's failure, which the act it serves reads on the next tick. -> True when up. Tries count the units that were
    lost or never started, for one act. kind share (decide_share) is booked as share and deploys as a visit does (the
    mod's copy and the companion; `maturation.py game-repair --kind` takes visit or walk)."""
    mod, s = row["mod"], st["mods"][row["mod"]]
    prior = s.get("game_deploy") if isinstance(s.get("game_deploy"), dict) else {}
    same = (prior.get("kind"), prior.get("key")) == (kind, key)
    tries = int(prior.get("tries") or 1) if same else 1
    if same and (prior.get("result") or {}).get("state") == "lost":
        tries += 1
    try:
        rc, text, unit = (fx.get("game_deploy") or game_deploy_unit)(mod, game, "visit" if kind == "share" else kind,
                                                                     purpose, cfg.get("seat", "BENCH"))
    except Exception as e:      # noqa: BLE001  a start that raised is a start that failed
        rc, text, unit = 1, "%s: %s" % (type(e).__name__, e), None
    unit = unit if rc == 0 else None
    gd = {"unit": unit, "game": game, "kind": kind, "key": key, "at": now, "tries": tries}
    for k in ("release", "refund"):     # the run these belong to has not started: its own launch spends them
        row.pop(k, None)
    if unit:
        s["game_deploy"] = gd
        row.update(decision="live", aut=None, waits_on="%s (zero-token deploy of its game copy)" % unit,
                   why="%s; the mod is live until it ends, and the act it serves runs on the next tick" % text)
        return True
    if AUT.wait_refusal(text):
        row.update(decision="launch_wait", aut=None, why="the deploy of %s waits on a cause that ends by itself: %s" % (
            mod, text))
        return False
    s["game_deploy"] = dict(gd, ended=now, result={"unit": None, "state": "fail", "game": game, "text":
                                                   "the deploy unit did not start: %s" % text})
    row.update(decision="launch_wait", aut=None, why="the deploy unit of %s did not start, and the next tick reads that: %s"
               % (mod, text))
    return False


# RIMMANDRAKE_RUN_PREFLIGHT_PROGRAM_WHEN_RECORD_NAMES_OLD_VERSION (design/specs/2026-12-06-preflight-own-unit/boundary.md):
# Stage 2 of a newly opened version had no launcher, so its old record paused the mod. The one preflight program
# (preflight.py) runs its offline tests, measured 43 s (Ignition 0.2.0) to over 12 min (GimmeSomeSlack 0.4.0) on
# 2026-12-06: too long for the tick, so it runs in its own unit as the game deploy does, and the tick reads its result.
# budget: danger=a hung test keeps the mod live for good; evidence=none of a hang; longest=720s (the preflight program's
# budget: whole run: 43 s (Ignition 0.2.0) to over 12 min (GimmeSomeSlack 0.4.0), 2026-12-06); preflight.py guards each test on its own
PREFLIGHT_MAX_S = 6 * 3600  # the unit's hang guard


def preflight_dir():
    d = os.path.join(sdir(), "preflight")
    os.makedirs(d, exist_ok=True)
    return d


def preflight_result(mod):
    """-> the last preflight unit's result for mod (preflight_worker writes it), or None."""
    r = _read(os.path.join(preflight_dir(), "%s.json" % mod), None)
    return r if isinstance(r, dict) else None


def preflight_unit(mod, seat="BENCH", now=None):
    """Start `maturation_dispatch.py preflight-unit MOD` as its own transient user unit. -> (rc, text, unit)."""
    unit = "rm-preflight-%s-%d" % (re.sub(r"[^a-z0-9]+", "-", mod.lower()).strip("-"), int(now or time.time()))
    log = os.path.join(preflight_dir(), "%s.log" % mod)
    argv = ["--user", "--quiet", "--collect", "-p", "RuntimeMaxSec=%d" % PREFLIGHT_MAX_S, "-p", "Nice=10",
            "-p", "StandardOutput=append:" + log, "-p", "StandardError=append:" + log, "--working-directory", REPO,
            "--setenv", "PATH=" + os.environ.get("PATH", "/usr/bin:/bin"), "--setenv", "RM_MATURATION_DISPATCH_DIR=" + sdir(),
            "--", sys.executable, os.path.abspath(__file__), "preflight-unit", mod, "--seat", seat, "--unit", unit]
    import control as C     # the one admission point (control.py)
    try:
        r = C.launch_unit(argv, {"family": "preflight", "unit": unit, "mod": mod}, capture_output=True, text=True,
                          timeout=1800, stdin=subprocess.DEVNULL)  # budget: class=call
    except (OSError, subprocess.SubprocessError) as e:
        return 1, "systemd-run failed: %s: %s" % (type(e).__name__, e), None
    if r.returncode:
        return r.returncode, "systemd-run exit %d: %s" % (r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()), None
    return 0, "STARTED %s: preflight.py run %s --write, zero tokens (log %s)" % (unit, mod, log), unit


def preflight_worker(mod, unit, seat="BENCH", runner=subprocess.run, take=None, now=time.time):
    """The unit's body: in a pool clone synced to origin/main, `preflight.py run MOD --write`, then land its
    preflight.json (and version/test_table.json when missing runnable flags were repaired). Its result is written
    for the tick (preflight_result). -> the result."""
    import designer_stage as DS
    res = {"mod": mod, "unit": unit, "at": now(), "state": "fail", "text": UNM, "sha": None}
    rel = "design/concepts/%s/version/preflight.json" % mod
    trel = "design/concepts/%s/version/test_table.json" % mod
    try:
        clone, _ = (take or DH.take_clone)("RIMMANDRAKE_RUN_PREFLIGHT_%s" % re.sub(r"[^A-Z0-9]+", "_", mod.upper()))
        res["clone"] = clone
        pf_cmd = [sys.executable, os.path.join("src", "RimMandrake", "rimflow", "preflight.py"), "run", mod, "--write"]
        r = runner(pf_cmd, cwd=clone, capture_output=True, text=True, stdin=subprocess.DEVNULL)  # bounded by the unit's RuntimeMaxSec
        repaired_flags = []
        if r.returncode == 1:
            # RIMMANDRAKE_FIX_PREFLIGHT_PASSED_TEST_TABLE_TICK_CANNOT_READ: missing runnable-today flags are a fault
            # of form — compute and write them from the table and measured runs, then rerun preflight.py.
            pf_obj, _ = M.read_json(clone, mod, "version/preflight.json")
            if isinstance(pf_obj, dict) and any(
                isinstance(x, dict) and x.get("check") == "runnable_flags"
                for x in (pf_obj.get("refusals") or [])
            ):
                rf = M.repair_missing_runnable_flags(clone, mod, runs=pf_obj.get("runs"))
                if rf.get("changed"):
                    repaired_flags = list(rf.get("repaired") or [])
                    r = runner(pf_cmd, cwd=clone, capture_output=True, text=True, stdin=subprocess.DEVNULL)  # bounded by the unit's RuntimeMaxSec
        lines = [ln for ln in (r.stdout or "").strip().splitlines() if ln.strip()]
        verdict = next((ln for ln in reversed(lines) if "verdict" in ln), None) or (lines[-1] if lines else "")
        if r.returncode not in (0, 1):
            res["text"] = "preflight.py exit %d, it could not look (nothing written): %s" % (
                r.returncode, (verdict or (r.stderr or "").strip()))
        else:
            paths = [trel, rel] if repaired_flags else [rel]
            note = "; repaired runnable flags on %d bar(s)" % len(repaired_flags) if repaired_flags else ""
            p = runner([DS.LAND, "-m", "maturation: the preflight program reads %s (%s)%s" % (mod, verdict, note)] + paths,
                       cwd=clone, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                       env=dict(os.environ, LAND_REPO=clone))  # bounded by the unit's RuntimeMaxSec
            last = ((p.stdout or "").strip().splitlines() or [""])[-1]
            m = re.search(r"PUBLISHED\s+([0-9a-f]{7,40})", p.stdout or "")
            if p.returncode == 0 and m:
                res.update(state="ok", sha=m.group(1), text="%s%s; %s" % (verdict, note, last))
            else:
                res["text"] = "land.sh exit %d: %s" % (p.returncode, ((p.stdout or "") + (p.stderr or "")).strip())
    except Exception as e:      # noqa: BLE001  the result says what failed; the tick reads it
        res["text"] = "%s: %s" % (type(e).__name__, e)
    res["end"] = now()
    _write(os.path.join(preflight_dir(), "%s.json" % mod), res)
    return res


# RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK (design/specs/2026-12-13-walk-brief-card-needs-the-look/
# boundary.md): the Walk brief card stages the walk on a free game and a fresh judge looks at close captures of
# every station (walk_stage.py --keep-guard), in its own unit as the preflight and the game deploy run; the tick reads
# the landed record (maturation.walk_look_read) on a later tick.
# The unit's hang guard sits above walk_stage.py's own bounds of each step (STEP_S, PHASE_S, LOOK_S), so it never cuts one short.
# budget: danger=a hung staging or judge holds a game for good; evidence=none of a hang; longest=780s (the Gimme Some Slack look, 12 min for nine stations, 2026-12-13, page's proof run, plus about 60 s staging)
WALK_LOOK_MAX_S = 8 * 3600


def walk_look_dir():
    d = os.path.join(sdir(), "walk_look")
    os.makedirs(d, exist_ok=True)
    return d


def walk_look_result(mod):
    """-> the last walk-look unit's result for mod (walk_look_worker writes it), or None."""
    r = _read(os.path.join(walk_look_dir(), "%s.json" % mod), None)
    return r if isinstance(r, dict) else None


def walk_look_unit(mod, game, seat="BENCH", now=None, runner=subprocess.run, keep=None):
    """Start `maturation_dispatch.py walk-look-unit MOD --game G` as its own transient user unit. -> (rc, text, unit).
    Another machine's game (Steve2 read on Archmagi): the unit starts on that machine (walk_look_remote_start), whose
    stager drives its own game. The unit gets a working WSL interop socket and the Windows dirs on its PATH: walk_stage.py
    runs python.exe for each bridge phase, and the tick's service has neither. It carries the machine's own settings
    (detached_helper.machine_setenv): without RM_BIG_ROOT a unit on SteveDesktop took its clone on the full disk and was
    refused (POOL REFUSED, 4.44 GB free, 2026-12-13 9:05 PM PST). keep: keep_game for a real start (the tick's and the
    host's walk-look-start): the game is kept for the unit until walk_stage.py takes it; None keeps nothing."""
    if _GN.elsewhere(game):
        return walk_look_remote_start(mod, game, seat, runner=runner)
    unit = "rm-walk-look-%s-%d" % (re.sub(r"[^a-z0-9]+", "-", mod.lower()).strip("-"), int(now or time.time()))
    log = os.path.join(walk_look_dir(), "%s.log" % mod)
    # the game chosen for the look is kept for its unit until walk_stage.py takes it (keep_chosen_game)
    attempt = keep_chosen_game({"game": game}, mod, "%s walk look (%s)" % (mod, unit), keep)
    soc = DH.unit_interop()
    argv = ["--user", "--quiet", "--collect", "-p", "RuntimeMaxSec=%d" % WALK_LOOK_MAX_S, "-p", "Nice=10",
            "-p", "StandardOutput=append:" + log, "-p", "StandardError=append:" + log, "--working-directory", REPO,
            "--setenv", "PATH=" + DH.unit_path(os.environ.get("PATH", "/usr/bin:/bin"), sys.executable),
            *(["--setenv", "WSL_INTEROP=" + soc] if soc else []), "--setenv", "RM_MATURATION_DISPATCH_DIR=" + sdir(),
            *(["--setenv", "RM_ATTEMPT_ID=" + attempt] if attempt else []),
            *DH.machine_setenv(), "--", sys.executable, os.path.abspath(__file__), "walk-look-unit", mod, "--game", game, "--seat", seat,
            "--unit", unit]
    import control as C     # the one admission point (control.py)
    try:
        r = C.launch_unit(argv, {"family": "walk_look", "unit": unit, "mod": mod, "game": game}, capture_output=True,
                          text=True, timeout=1800, stdin=subprocess.DEVNULL)  # budget: class=call
    except (OSError, subprocess.SubprocessError) as e:
        r = e
    if attempt:     # started: the keep lives while the unit does; else no run will take it, and the game is free at once
        import game_lock as GL
        if isinstance(r, Exception) or r.returncode:
            GL.unkeep(game, attempt)
        else:
            GL.keep(game, attempt, "%s walk look (%s)" % (mod, unit), mod=mod, unit=unit)
    if isinstance(r, Exception):
        return 1, "systemd-run failed: %s: %s" % (type(r).__name__, r), None
    if r.returncode:
        return r.returncode, "systemd-run exit %d: %s" % (r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()), None
    return 0, "STARTED %s: walk_stage.py %s --game %s --keep-guard, then its look record landed (log %s)" % (
        unit, mod, _GN.show(game), log), unit


def _remote_json(game, cmd, runner, sync=False):
    """-> (the last JSON line that `cmd` printed in the seat clone of game's machine, as a dict, or None; the text). The
    command runs over the machine's door (run_host); sync: after `./sync` (run_host.in_bench), as a remote launch does."""
    import run_host
    far = _GN.elsewhere(game)
    target = run_host.door(far[0]) if far else None
    if not target:
        return None, "no door to the machine of %s (run_host.HOSTS)" % _GN.show(game)
    line = run_host.in_bench(cmd) if sync else "cd %s && %s" % (run_host.BENCH, cmd)
    try:
        r = runner(run_host._ssh(target, line), capture_output=True, text=True, stdin=subprocess.DEVNULL,
                   timeout=1800)  # budget: class=call
    except (OSError, subprocess.SubprocessError) as e:
        return None, "%s over %s: %s: %s" % (_GN.show(game), target, type(e).__name__, e)
    text = ((r.stdout or "") + (r.stderr or "")).strip()
    for ln in reversed((r.stdout or "").splitlines()):
        if ln.strip().startswith("{"):
            try:
                got = json.loads(ln)
            except ValueError:
                continue
            if isinstance(got, dict):
                return got, text
    return None, "exit %s over %s: %s" % (r.returncode, target, " | ".join(text.splitlines()[-3:]) or "no output")


def keep_game(game, attempt, purpose, mod=None, runner=subprocess.run):
    """Keep `game` for launch `attempt` until its run takes it (game_lock.keep; on another machine's game, over its door,
    as remote_idle reads it). -> (True, line) or (False, why not kept). The launch goes on either way: the run's host
    keeps it again at its launch (detached_helper.keep_chosen_game)."""
    import game_lock as GL
    if not _GN.elsewhere(game):
        import driver_lock
        r = GL.keep(game, attempt, purpose, mod=mod, keeper=driver_lock._fence_identity())
        return r["ok"], r["line"]
    got, text = _remote_json(game, "python3 src/RimMandrake/rimflow/game_lock.py keep %s --attempt %s --for %s%s --json" % (
        shlex.quote(_GN.show(game)), shlex.quote(attempt), shlex.quote(purpose),
        " --mod %s" % shlex.quote(mod) if mod else ""), runner)
    return (bool(got.get("ok")), got.get("line") or text) if got else (False, text)


def unkeep_game(game, attempt, runner=subprocess.run):
    """Drop the keep of a launch that started no run (keep_game). -> True when one was removed or none stood there."""
    import game_lock as GL
    if not _GN.elsewhere(game):
        return GL.unkeep(game, attempt) or True
    got, _text = _remote_json(game, "python3 src/RimMandrake/rimflow/game_lock.py keep %s --attempt %s --for - --unkeep "
                              "--json" % (shlex.quote(_GN.show(game)), shlex.quote(attempt)), runner)
    return bool(got and got.get("ok"))


def real_launcher(fx):
    """True when this tick's launch starts a real run: no launch stand-in (fx["launch"]) and no stand-in detached helper
    (MATURATION_DETACHED_HELPER, the selftests'). Only a real run's game is kept (a stand-in's game is no live game)."""
    return "launch" not in fx and not os.environ.get("MATURATION_DETACHED_HELPER")


def keep_chosen_game(row, mod, purpose, keeper):
    """The Dispatch step keeps the game it chose (row["game"]) for the run it launches, before the item is filed: from
    the choice to the run's first take no other taker wins it (RIMMANDRAKE_THE_GAME_THE_DISPATCH_STEP_CHOSE_FOR_A_RUN:
    Steve2 read free at 8:37 AM PST 2026-12-14 was taken by a hand-launched worker at 8:40, and the visit found no game
    at 8:42). -> the launch attempt (its run carries RM_ATTEMPT_ID), or None when no keep was written. keeper: keep_game
    or a stand-in (game, attempt, purpose, mod) -> (ok, line); None keeps nothing (a selftest's launch stand-in)."""
    import uuid
    game = row.get("game")
    if not game or not keeper:
        return None
    attempt = uuid.uuid4().hex
    try:
        ok, line = keeper(game, attempt, purpose, mod)
    except Exception as e:  # noqa: BLE001  a keep that cannot be written never stops the launch
        ok, line = False, "%s: %s" % (type(e).__name__, e)
    row["game_kept"] = line
    return attempt if ok else None


def walk_look_remote_start(mod, game, seat="BENCH", runner=subprocess.run):
    """The walk-look unit of another machine's game, started there: `walk-look-start` in its seat clone after `./sync`.
    -> (rc, text, unit); a start that printed nothing readable is a failure that names what it printed."""
    import run_host
    got, text = _remote_json(game, "python3 src/RimMandrake/rimflow/maturation_dispatch.py walk-look-start %s --game %s "
                             "--seat %s" % (shlex.quote(mod), shlex.quote(_GN.show(game)), shlex.quote(seat)), runner,
                             sync=True)
    host = run_host.show(_GN.elsewhere(game)[0])
    if not got:
        return 1, "%s: the walk-look start there printed no result: %s" % (host, text), None
    rc, unit = int(got.get("rc") or 0), got.get("unit")
    return (rc if rc or unit else 1), "%s: %s" % (host, got.get("text")), (unit if rc == 0 else None)


def walk_look_state(mod, unit, game, runner=subprocess.run):
    """-> (running: True, False or None when it could not look; the last result for mod or None) of a walk-look unit,
    read on the machine of its game (`walk-look-state` there for another machine's game)."""
    if not _GN.elsewhere(game):
        active = unit_active(unit)
        return active, (walk_look_result(mod) if active is False else None)
    got, _text = _remote_json(game, "python3 src/RimMandrake/rimflow/maturation_dispatch.py walk-look-state %s --unit %s"
                              % (shlex.quote(mod), shlex.quote(unit)), runner)
    if not got or got.get("active") not in (True, False):
        return None, None
    res = got.get("result")
    return got["active"], (res if isinstance(res, dict) else None)


def _walk_stage_verdict_line(stdout, stderr=""):
    """-> walk_stage.py's verdict line from stdout (or collapsed stderr when stdout is empty). If a NOT READY or READY
    verdict spanned multiple lines (such as a raw RimWorld exception stack trace), join from the last verdict-headed
    line onward into one space-collapsed line so walk_look_record never loses the NOT READY prefix."""
    lines = [ln.strip() for ln in (stdout or "").strip().splitlines() if ln.strip()]
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].startswith(("READY ", "NOT READY ")):
            return " ".join(lines[i:])
    return lines[-1] if lines else " ".join((stderr or "").strip().split())


def walk_look_record(mod, n, rc, last, look, build, bwhy, sha, game, out, unit, at):
    """-> the walk look record the unit lands (maturation.WALK_LOOK), from walk_stage.py's exit, its last line and the
    look's walk_look.json (or None). READY only on exit 0 with a READY look; NOT READY from the look's faults, or from
    a staging step that failed before the look (a staging fault is the builder's); else COULD NOT LOOK (a NOT READY that
    names no fault included: its steward would have nothing to fix). It keeps the look's WALK_LOOK_KEEP: its defects
    with named_by, its passes' states and how many of the last look's defects it still names."""
    look = look if isinstance(look, dict) else None
    if build is None:
        state, lines, why = "COULD NOT LOOK", [], "the build that was staged could not be read: %s" % bwhy
    elif rc == 0 and look and look.get("state") == "READY":
        state, lines, why = "READY", [], None
    elif look and look.get("state") == "NOT READY" and look.get("lines"):    # a NOT READY naming no fault is no look
        state, lines, why = "NOT READY", [str(x) for x in look.get("lines") or []], last
    elif rc == 1 and str(last).startswith("NOT READY"):
        state, lines, why = "NOT READY", [" ".join(str(last).split())], "a staging step failed before the look"
    else:
        state, lines, why = "COULD NOT LOOK", [], "walk_stage.py exit %s: %s" % (rc, last or "(no output)")
    rec = {"mod": mod, "arrival": n, "state": state, "lines": lines, "why": why, "build": build, "sha": sha,
           "game": _GN.show(game), "captures": out, "model": (look or {}).get("model"), "unit": unit, "at": at}
    if look and look.get("passes"):     # the look's defects, passes and carry (a one-pass record has none: it reads as before)
        rec.update({k: look.get(k) for k in WALK_LOOK_KEEP})
    return rec


# what the landed record keeps of the look (walk_look.py): the defects with named_by, the passes, the last look's carry
WALK_LOOK_KEEP = ("passes", "pass_states", "defects", "named_by", "carried", "could_not_look", "last", "tokens")


def walk_look_subject(mod, rec, game):
    """The landing's subject line: the look's state and its defects by named_by with the last look's defects it still
    names (walk_look.look_summary), never a line count to set beside another look's."""
    import walk_look as WL
    return "maturation: %s's walk look reads %s on %s: %s" % (mod, rec["state"], _GN.show(game), WL.look_summary(rec))


_WALK_LOOK_REC_TAIL = re.compile(r"^version/walk_brief/walk_look_arrival_\d+\.json$")
_WALK_LOOK_DIRTY = re.compile(
    r"reused (\S+) but its \./sync failed \(exit \d+\): (?:sync: )?REFUSED: \d+ "
    r"(?:dirty file\(s\) really overlap upstream's change|untracked file\(s\) sit where upstream adds a DIFFERENT file):"
)


def walk_look_side_effect(path, mod, include_record=True):
    """-> True when `path` is a walk_stage.py or walk_look_worker side effect for `mod`: version/scene_runs.jsonl
    (scene.py accept during walk rebuild), look_cells/* (look_changed_labels.record during walk rebuild), or (when
    include_record) version/walk_brief/walk_look_arrival_<N>.json (an unlanded look record)."""
    p = str(path or "").replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if ".." in p.split("/"):
        return False
    prefix = "design/concepts/%s/" % mod
    if not p.startswith(prefix):
        return False
    tail = p[len(prefix):]
    if tail == "version/scene_runs.jsonl":
        return True
    if tail.startswith("look_cells/") and len(tail) > len("look_cells/"):
        return True
    return bool(include_record and _WALK_LOOK_REC_TAIL.match(tail))


def stranded_walk_look_dirty(error):
    """-> the pool clone path refused by ./sync for dirty or untracked files overlapping upstream, or None
    (RIMMANDRAKE_REPAIR_IGNITION_FORM_REFUSAL_AT_THE_RUN_THIRTEEN: Ignition's walk_stage.py rebuild ran scene.py accept
    and left design/concepts/Ignition/version/scene_runs.jsonl dirty in its reused pool clone)."""
    m = _WALK_LOOK_DIRTY.search(str(error or ""))
    return m.group(1) if m else None


def _parse_porcelain(stdout):
    """-> [(xy, path)] from `git -c core.quotePath=false status --porcelain -uall`, or None on malformed/rename lines."""
    rows = []
    for raw in (stdout or "").splitlines():
        ln = raw.rstrip("\r\n")
        if not ln:
            continue
        if len(ln) <= 3 or ln[2] != " " or ln[0] not in " MADRCU?!" or ln[1] not in " MADRCU?!":
            return None
        xy, path = ln[:2], ln[3:]
        if "R" in xy or "C" in xy:
            return None
        rows.append((xy, path))
    return rows


def clean_walk_look_side_effects(clone, mod, runner, kw, strict_all=True, include_record=True):
    """Restore/remove walk-look side effects in `clone` for `mod`.
    When strict_all is True (healing a clone refused by ./sync): requires zero unlanded local commits ahead of
    origin/main and requires every dirty or untracked file in `clone` to satisfy walk_look_side_effect(path, mod),
    leaving anything else untouched (returns None).
    When strict_all is False (cleanup after walk_stage.py or on exit): scopes git status to `mod`'s side-effect paths
    and restores/removes only matching paths, never touching unrelated edits.
    -> a summary line naming cleaned paths, or None when nothing was cleaned or a safety check refused."""
    if not (clone and os.path.isdir(os.path.join(clone, ".git"))):
        return None
    if strict_all:
        ahead = runner(["git", "rev-list", "--count", "refs/remotes/origin/main..HEAD"], cwd=clone, timeout=120, **kw)  # budget: class=call
        if ahead.returncode or (ahead.stdout or "").strip() != "0":
            return None
        st_argv = ["git", "-c", "core.quotePath=false", "status", "--porcelain", "-uall"]
    else:
        pathspecs = ["design/concepts/%s/version/scene_runs.jsonl" % mod, "design/concepts/%s/look_cells" % mod]
        if include_record:
            pathspecs.append("design/concepts/%s/version/walk_brief" % mod)
        st_argv = ["git", "-c", "core.quotePath=false", "status", "--porcelain", "-uall", "--", *pathspecs]
    st = runner(st_argv, cwd=clone, timeout=120, **kw)  # budget: class=call
    if st.returncode:
        return None
    rows = _parse_porcelain(st.stdout)
    if not rows:
        return None
    if strict_all:
        if any(not walk_look_side_effect(p, mod, include_record=include_record) for _xy, p in rows):
            return None
        chosen = rows
    else:
        chosen = [(xy, p) for xy, p in rows if walk_look_side_effect(p, mod, include_record=include_record)]
        if not chosen:
            return None
    base_dir = os.path.abspath(clone)
    remove_files = []
    for xy, p in chosen:
        if xy == "??" or xy[0] == "A":
            full = os.path.abspath(os.path.join(base_dir, p))
            if not full.startswith(base_dir + os.sep) or os.path.isdir(full):
                if strict_all:
                    return None
                continue
            remove_files.append(full)
    staged = [p for xy, p in chosen if xy[0] not in (" ", "?")]
    if staged:
        r = runner(["git", "reset", "-q", "HEAD", "--", *staged], cwd=clone, timeout=120, **kw)  # budget: class=call
        if r.returncode:
            return None
    in_head = [p for xy, p in chosen if xy != "??" and xy[0] != "A"]
    if in_head:
        r = runner(["git", "checkout", "HEAD", "--", *in_head], cwd=clone, timeout=120, **kw)  # budget: class=call
        if r.returncode:
            return None
    for full in remove_files:
        if os.path.lexists(full):
            os.unlink(full)
    return "cleaned walk-look side effect(s) (%s) in %s" % (", ".join(sorted({p for _xy, p in chosen})), clone)


def sweep_stranded_walk_look_clones(clones_dirs, grace_s, runner=subprocess.run, now=time.time):
    """-> one line per pool clone RIMMANDRAKE_LOOK_AT_WALK_OF_<MOD>.det that a walk-look unit left dirty and nobody has
    touched for grace_s: the unit died (killed, rebooted) before walk_look_worker's own `finally` ran, and its detached
    record does not exist, so `detached_helper return --all` found no run to return. The walk rebuild's side effects
    (scene_runs.jsonl, look_cells/*) are restored by clean_walk_look_side_effects (strict: only when every dirty path is
    such a side effect and no commit is unlanded), so CLONE_POOL_BREACH (stranded) stops ringing for a clone that holds
    nothing of value (RIMMANDRAKE_LAND_SCENE_RUN_ROW_AT_WALK_LOOK_END)."""
    out, kw = [], {"capture_output": True, "text": True, "stdin": subprocess.DEVNULL}
    for cdir in clones_dirs:
        try:
            names = sorted(os.listdir(cdir))
        except OSError:
            continue
        for name in names:
            if not (name.startswith("RIMMANDRAKE_LOOK_AT_WALK_OF_") and name.endswith(".det")):
                continue
            clone = os.path.join(cdir, name)
            if not os.path.isdir(os.path.join(clone, ".git")):
                continue
            st = runner(["git", "-c", "core.quotePath=false", "status", "--porcelain", "-uall"], cwd=clone, timeout=120, **kw)  # budget: class=call
            rows = _parse_porcelain(st.stdout) if not st.returncode else None
            if not rows:
                continue
            mods = {m.group(1) for _xy, p in rows for m in [re.match(r"design/concepts/([^/]+)/", p)] if m}
            try:
                newest = max(os.path.getmtime(os.path.join(clone, p)) for _xy, p in rows if os.path.lexists(os.path.join(clone, p)))
            except (OSError, ValueError):
                continue
            if len(mods) != 1 or now() - newest < grace_s:
                continue
            said = clean_walk_look_side_effects(clone, mods.pop(), runner, kw, strict_all=True, include_record=True)
            if said:
                out.append(said)
    return out


def walk_look_worker(mod, game, unit, seat="BENCH", runner=subprocess.run, take=None, now=time.time, showings=None):
    """The unit's body: in a pool clone synced to origin/main, `walk_stage.py MOD --game G --keep-guard --out DIR`, then
    the walk look record (walk_look_record) written and landed. Exit 75 (the game was taken before the lock) lands
    nothing: the result reads `wait`. The result is written for the tick (walk_look_result). -> the result."""
    import designer_stage as DS
    res = {"mod": mod, "unit": unit, "game": game, "at": now(), "state": "fail", "text": UNM, "sha": None, "look": None}
    kw = {"capture_output": True, "text": True, "stdin": subprocess.DEVNULL}
    clone = None
    item_name = "RIMMANDRAKE_LOOK_AT_WALK_OF_%s" % re.sub(r"[^A-Z0-9]+", "_", mod.upper())
    take_fn = take or DH.take_clone
    try:
        try:
            clone, _ = take_fn(item_name)
        except RuntimeError as e:
            # RIMMANDRAKE_REPAIR_IGNITION_FORM_REFUSAL_AT_THE_RUN_THIRTEEN: a walk-stage rebuild or failed landing
            # left mod side effects dirty in this unit's own pool clone; clean them when nothing else is dirty and
            # retry take_clone (repair and continue).
            stuck = stranded_walk_look_dirty(str(e))
            healed = stuck and clean_walk_look_side_effects(stuck, mod, runner, kw, strict_all=True, include_record=True)
            if not healed:
                raise
            res["healed"] = healed
            clone, _ = take_fn(item_name)
        res["clone"] = clone
        rec = M.load(clone, mod) or {}
        p = M.walk_look_rel(rec)
        build, bwhy = M.walk_look_build(clone, mod)
        h = runner(["git", "-C", clone, "rev-parse", "HEAD"], capture_output=True, text=True, stdin=subprocess.DEVNULL)  # bounded by the unit's RuntimeMaxSec
        sha = (h.stdout or "").strip() if h.returncode == 0 else None
        if showings is None:
            from rmpaths import rm_str
            showings = rm_str("showings")
        # one folder per unit: a folder that two runs share would hand the later run the earlier look's walk_look.json
        out = os.path.join(showings, "walk_look_%s_%s_%s" % (re.sub(r"\W+", "_", mod), time.strftime(
            "%Y%m%d_%H%M%S", time.localtime(now())), re.sub(r"\W+", "_", unit)))
        r = runner([sys.executable, os.path.join("src", "RimMandrake", "Utils", "walk_stage.py"), mod, "--game",
                    _GN.show(game), "--keep-guard", "--out", out], cwd=clone, capture_output=True, text=True,
                   stdin=subprocess.DEVNULL)    # bounded by the unit's RuntimeMaxSec
        # restore walk_stage.py rebuild side effects (scene_runs.jsonl, look_cells/*) before land.sh so its post-push
        # seat_sync sees a clean clone and the pool clone never stays dirty for the next run
        clean_walk_look_side_effects(clone, mod, runner, kw, strict_all=False, include_record=False)
        last = _walk_stage_verdict_line(r.stdout, r.stderr)
        if r.returncode == 75:
            res.update(state="wait", text="the game was taken before the walk stager's lock: %s" % last)
        else:
            look = _read(os.path.join(out, "walk_look.json"), None)
            rec_ = walk_look_record(mod, int(rec.get("pre_human_arrivals") or 0), r.returncode, last, look, build, bwhy,
                                    sha, game, out, unit, dt.datetime.now().astimezone().isoformat(timespec="seconds"))
            res["look"] = rec_["state"]
            M.write_text(clone, mod, p, json.dumps(rec_, indent=1) + "\n")
            rp = M.rel(mod, p)
            land = runner([DS.LAND, "-m", walk_look_subject(mod, rec_, game), rp], cwd=clone, capture_output=True,
                text=True, stdin=subprocess.DEVNULL, env=dict(os.environ, LAND_REPO=clone))  # bounded by the unit's RuntimeMaxSec
            m = re.search(r"PUBLISHED\s+([0-9a-f]{7,40})", land.stdout or "")
            if land.returncode == 0 and m:
                res.update(state="ok", sha=m.group(1), text="the look reads %s; %s" % (rec_["state"], last))
            else:
                res["text"] = "land.sh exit %d: %s" % (land.returncode, ((land.stdout or "") + (land.stderr or "")).strip())
    except Exception as e:      # noqa: BLE001  the result says what failed; the tick reads it
        res["text"] = "%s: %s" % (type(e).__name__, e)
        if AUT.wait_refusal(res["text"]):
            res["state"] = "wait"
    finally:
        if clone:
            try:
                clean_walk_look_side_effects(clone, mod, runner, kw, strict_all=False,
                                             include_record=(res.get("state") != "ok"))
            except (OSError, subprocess.SubprocessError):
                pass
    res["end"] = now()
    _write(os.path.join(walk_look_dir(), "%s.json" % mod), res)
    return res


def cert_item_id(mod, test, known, kind="red"):
    """-> a rimflow name for the item owing red decider `test`: RIMMANDRAKE_GREEN_<MOD>_<TEST words>_RED_DECIDER (kind
    red_seen: RIMMANDRAKE_PROVE_<MOD>_<TEST words>_RED_SEEN_OWED; kind support, a red test that decides no bar:
    RIMMANDRAKE_GREEN_<MOD>_<TEST words>_SUPPORT_RED), test words dropped from the end until it fits
    (fit_name)."""
    words = ["?" + w for w in re.split(r"[^A-Z0-9]+", str(test).upper()) if w]
    head, tail = {"red": (["RIMMANDRAKE", "GREEN"], ["RED", "DECIDER"]),
                  "support": (["RIMMANDRAKE", "GREEN"], ["SUPPORT", "RED"])}.get(
        kind, (["RIMMANDRAKE", "PROVE"], ["RED", "SEEN", "OWED"]))
    return fit_name(head + ["@" + mod] + words + tail, known)


RESUME_WARM_S = 55 * 60     # a resume within the 1 h prompt-cache TTL reads its context warm; measured 2026-11-20, 15 warm
                            # resumes cost 0.85M weighted against 13.8M for 18 cold ones (report, context-kept-not-reloaded)


def _decider_files(root, mod, tests):
    tt, _ = M.read_json(root, mod, "version/test_table.json")
    return {t: ((tt or {}).get("tests") or {}).get(t, {}).get("file") for t in tests}


def _commit_time(root, path):
    """-> a probe_result answer: the commit time of the last change to path on HEAD (value, epoch seconds), empty when
    no commit touched it, or could_not_look naming why."""
    import probe_result as PR
    try:
        r = subprocess.run(["git", "-C", root, "log", "-1", "--format=%ct", "--", path], capture_output=True, text=True,
                           timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return PR.could_not_look("git log %s: %s" % (path, e))
    if r.returncode != 0:
        return PR.could_not_look("git log %s exited %d" % (path, r.returncode))
    out = r.stdout.strip()
    return PR.value(float(out)) if out.isdigit() else PR.empty()


def editing_session(root, mod, tests, now, fx=None):
    """-> (session, unit, why): the one detached run whose window [at, ended] holds the last commit to a decider's
    file, when it ended under RESUME_WARM_S ago and recorded its session; else (None, None, why it starts fresh). The run
    that edited the test holds the knowledge of the fault it planted (report, context-kept-not-reloaded, change 5)."""
    fx = fx or {}
    files = (fx.get("decider_files") or _decider_files)(root, mod, tests)
    read = [(fx.get("commit_time") or _commit_time)(root, p) for p in sorted({p for p in files.values() if p})]
    times = [float(t.value) for t in read if getattr(t, "kind", None) == "value"]
    if not times:
        return None, None, "no decider file with a commit git can read (%s)" % (
            "; ".join(str(t) for t in read) or "the test table names no file")
    try:
        import detached_helper as DH
        recs = fx["records"]() if "records" in fx else list(DH.all_records())
    except Exception as e:      # noqa: BLE001  the records cannot be read: start fresh, and say so
        return None, None, "the run records could not be read (%s: %s)" % (type(e).__name__, e)
    ct = max(times)
    hits = [r for r in recs if isinstance(r.get("at"), (int, float)) and isinstance(r.get("ended"), (int, float))
            and r["at"] <= ct <= r["ended"] + 60]
    if len(hits) != 1:
        return None, None, "%d runs were live at the decider's last commit" % len(hits)
    r = hits[0]
    if not r.get("session"):
        return None, None, "the run %s recorded no session" % r.get("unit")
    if now - r["ended"] >= RESUME_WARM_S:
        return None, None, "the run %s ended %d min ago (its cache is cold)" % (r.get("unit"), (now - r["ended"]) // 60)
    return r["session"], r.get("unit"), "the run %s that edited the decider ended %d min ago" % (
        r.get("unit"), (now - r["ended"]) // 60)


def red_seen_brief(mod, chosen, cap, bars, gate=None):
    """The brief of the one run that records the red_seen proof a certificate refuses on alone."""
    g = gate or {}
    lines = ["# Record the red run each edited decider of %s owes (its certificate refuses on red_seen alone)" % mod, "",
             "Items: %s. Seat BENCH. Offline only: no game, no bridge, no helpers." % ", ".join(sorted(set(
                 chosen.values()))), "",
             "`maturation.py certificate %s --to %s` refuses these deciders on `red_seen`: each one's test file changed "
             "after its last recorded red run, so nobody has seen it fail since. Every other clause passes." % (
                 mod, g.get("to") or "blind_challenge"), ""]
    lines += ["- `%s` (bars %s): item %s" % (t, ", ".join(bars.get(t) or []) or "-", it) for t, it in sorted(
        chosen.items())]
    lines += ["", "For each test: write a planted fault as a patch to the CODE the test reads (never the test itself: "
              "red-seen refuses that), and run `python3 src/RimMandrake/rimflow/maturation.py red-seen %s <test> "
              "--patch <the patch>` for each one, e.g. `python3 src/RimMandrake/rimflow/maturation.py red-seen %s %s "
              "--patch <the patch>`. It applies the fault, wants the test red, and reverses it; only a red run is "
              "recorded in `design/concepts/%s/version/evidence/red_seen.json`. A planted fault the test does not "
              "catch is a real finding about the test: repair the test (red first), then record again." % (
                  mod, mod, sorted(chosen)[0] if chosen else "<test>", mod),
              "", "Land `version/evidence/red_seen.json` with `./publish -m ... <paths>`, rerun the certificate "
              "(`python3 src/RimMandrake/rimflow/maturation.py certificate %s --to %s`), and close each item with the "
              "published sha." % (mod, g.get("to") or "blind_challenge"), "", M.RED_SEEN_RULE, "", M.SELF_FIX_RULE]
    return "\n".join(lines) + "\n"


def cert_brief(mod, chosen, cap, bars, gate=None):
    """GATE (row["cert_gate"]): where the certificate refuses; None or the offline build -> the move into the blind
    challenge."""
    g = gate or {}
    to, what = g.get("to") or "blind_challenge", g.get("what") or "the move into the blind challenge"
    later = g.get("stage") not in (None, "offline_build")
    lines = ["# Find why %s's offline deciders are red, and make each one hold (%s)" % (
                 mod, "the certificate before %s; the road back to the offline build" % what if later else
                 "Stage 3: the certificate before the blind challenge"), "",
             "Items: %s. Seat BENCH. Offline only: no game, no bridge, no helpers." % (
                 ", ".join(sorted(set(chosen.values()))),), "",
             "`maturation.py certificate %s --to %s` refuses %s: these offline deciders are recorded red, and the "
             "Dispatch step routes them to you (items RIMMANDRAKE_DISPATCH_PILOT_HOLDER_RUN_ITSELF_HAND_LAUNCHED_TWICE"
             "%s):" % (mod, to, what, ", RIMMANDRAKE_ROUTE_RED_DECIDER_AT_VISIT_AND_CYCLE_GATES" if later else ""), ""]
    lines += ["- `%s` (bars %s): item %s" % (t, ", ".join(bars.get(t) or []) or "-", it) for t, it in sorted(
        chosen.items())]
    lines += ["", "1. First run `python3 src/RimMandrake/rimflow/maturation.py certificate %s --run` (zero tokens): it "
              "reruns every offline decider and stamps its build. A decider that turns green needs nothing more: land "
              "`design/concepts/%s/version/test_table.json` and close its item with that sha." % (mod, mod),
              "2. For each decider still red, first learn what it is telling you. Was it green before the last change? "
              "Then it is evidence about that change. Search for every other check that reads the same thing. If the "
              "fix that greens it would redden another, two bars are in conflict: map where each holds and use the "
              "moves of \"How a bar is shown to hold\" below, not a new number (on Gimme Some Slack this certificate's "
              "red was such a pair). Otherwise fix the mod, or the test where the test is wrong (never loosen a "
              "north-star bar); the failing test first, seen failing; land with `./publish -m ... <paths>`; close its "
              "item with the published sha.",
              "3. Rerun `certificate %s --run`, land the table, and end with `maturation.py certificate %s --to %s` "
              "exiting 0, or a note starting `LEFT OPEN:` on each item still red: what remains, what you tried, and the "
              "map or the experiment that would settle it." % (mod, mod, to), "", M.HOW_A_BAR_HOLDS, "", M.RED_SEEN_RULE]
    return "\n".join(lines) + "\n"


def cert_launch(root, cfg, st, row, now, fx, known, do_file):
    """execute's act for cert_red_decide's launch: reuse the open item a red decider already has (its known_red, or
    the one filed for it before, or an open item under the exact name this route would file: one filed by hand), file
    one for each other, then ONE builder on all of them (a pilot's from its ledger packet as its holder). Booked in
    s["cert_red"]: the reds, the items, the unit, the stage it was found at. -> True when it started."""
    mod, s = row["mod"], st["mods"][row["mod"]]
    cfg = MM.for_mod(cfg, mod)      # its builder on red deciders: the mod's pin (idempotent on execute's own view)
    reds, kr, kind = row["cert_reds"], row.get("known_red") or {}, row.get("cert_kind") or "red"
    mine = s.setdefault("cert_red_items" if kind == "red" else "cert_red_seen_items", {})
    own = {t: cert_item_id(mod, t, set(), kind) for t in reds}
    cand = {t: kr.get(t) or mine.get(t) or (own[t] if own[t] in known else None) for t in reds}
    ended = (fx.get("ended") or (lambda ids: M.ledger_ended(root, ids)))([v for v in cand.values() if v])
    bars = {}
    for r in ((row.get("certificate") or {}).get("rows") or []):
        if r.get("test") in reds and r.get("clause") == ("green" if kind == "red" else "red_seen"):
            bars.setdefault(r["test"], []).append(r.get("bar"))
    chosen, failed = {}, None
    gate = row.get("cert_gate") or {}
    prior = s.get(CERT_BOOK[kind]) if isinstance(s.get(CERT_BOOK[kind]), dict) else {}
    if prior.get("stage", "offline_build") != gate.get("stage", "offline_build"):
        prior = {}
    for t in reds:
        if cand.get(t) and cand[t] not in ended:
            chosen[t] = cand[t]
            continue
        name = cert_item_id(mod, t, known, kind)
        title = ("%s Stage 3: offline decider %s is recorded red; make it green, offline (filed by the Dispatch step)"
                 % (mod, t) if kind == "red" else "%s: decider %s was edited and has no recorded red run; record it "
                 "with maturation.py red-seen (filed by the Dispatch step)" % (mod, t))
        why = ("delegated: maturation_dispatch.py; the certificate refuses %s as %s with no open item owing it, "
               "measured %s" % (t, "recorded red" if kind == "red" else "red_seen alone", pac(now)))
        ok, text = (do_file(name, title, why, provider=row["provider"])
                    if name and row.get("whole_job") and _takes(do_file, "provider")
                    else do_file(name, title, why) if name else (False, "no free item name"))
        if not ok:
            failed = text
            break
        mine[t] = name
        chosen[t] = name
        known.add(name) if isinstance(known, set) else None
    unit, text = None, failed
    if not failed and row.get("whole_job"):
        prov = row.get("provider") or build_provider(cfg, mod)
        cap = row.get("cap") or cfg.get("cap_tokens") or 0
        item = sorted(set(chosen.values()))[0]
        brief = (cert_brief if kind == "red" else red_seen_brief)(mod, chosen, cap, bars, gate)
        if "whole_send" in fx:
            do_send = fx["whole_send"]
        else:
            import whole_jobs as WJ
            do_send = WJ.send
        try:
            res = send_mod_build(do_send, item, prov, brief, mod)
        except Exception as exc:  # noqa: BLE001 - treat send error as refusal, never fall back to Claude
            res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
        if isinstance(res, dict) and res.get("decision") == "queued":
            unit = res.get("unit")
            book_unit = unit or ("whole-job:" + item)
            s["whole_job"] = {
                "item": item, "provider": prov, "unit": unit, "attempt": res.get("attempt"),
                "host": res.get("host"), "state": "sent" if unit else "queued", "at": now,
                "refused": 0, "ids": [], "fp": row.get("bar_fp"), "fails": 0, "why": res.get("why"),
            }
            s.setdefault("launches", []).append({
                "unit": book_unit, "item": item, "at": now, "cap_tokens": 0,
                "stage": "offline_build", "cert_reds": reds, "provider": prov, "whole_job": True,
            })
            if unit:
                s["watch"] = {
                    "unit": unit, "refused": 0, "ids": [], "at": now, "ours": True, "fp": row.get("bar_fp"),
                    "whole_job": True, "provider": prov, "item": item, "attempt": res.get("attempt"),
                }
            s[CERT_BOOK[kind]] = {
                "tests": reds, "items": chosen, "unit": book_unit, "at": now, "failed": None,
                "code": cfg.get("_code"), "stage": gate.get("stage", "offline_build"),
                "tries": int(prior.get("tries") or 0) + 1 if not prior.get("unit") and prior else 1,
                "provider": prov, "whole_job": True,
            }
            row.update(decision="launched", unit=unit, item=item, provider=prov,
                       why=res.get("why") or "queued", items=sorted(set(chosen.values())))
            return True
        rwhy = (res.get("why") if isinstance(res, dict) else None) or "whole-job send refused"
        s[CERT_BOOK[kind]] = {
            "tests": reds, "items": chosen, "unit": None, "at": now, "failed": rwhy,
            "code": cfg.get("_code"), "stage": gate.get("stage", "offline_build"),
            "tries": int(prior.get("tries") or 0) + 1 if not prior.get("unit") and prior else 1,
            "provider": prov, "whole_job": True,
        }
        if _is_missing_provider(res, rwhy):
            stop_why = ("build provider %s has no room and no sign-in on any permitted host (%s); "
                        "not falling back to Claude" % (prov, rwhy))
            row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                    "key": "nosignin|%s|%s" % (mod, prov), "why": stop_why}
            row.update(decision="provider_unavailable", why=stop_why, need="%s: %s" % (mod, stop_why))
        else:
            stop_why = "%s whole-job send on red deciders %s refused (%s); not falling back to Claude" % (
                prov, ", ".join(reds), rwhy)
            row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                    "key": "refused|%s|%s" % (mod, item), "why": stop_why}
            row.update(decision="launch_failed", why=stop_why, need="%s: %s" % (mod, stop_why))
        return False
    if not failed:
        cap = row.get("cap") or cfg["cap_tokens"]
        item = sorted(set(chosen.values()))[0]
        brief = MM.with_fanout((cert_brief if kind == "red" else red_seen_brief)(mod, chosen, cap, bars, gate),
                               RM.cfg_model(cfg, "model"))     # a Fable builder may start subagents
        do_brief = fx.get("launch_brief") or AUT.launch_brief
        # the red_seen proof: resume the run that edited the decider while its context is warm, else start fresh
        sess, sunit, swhy = editing_session(root, mod, reds, now, fx) if kind == "red_seen" else (None, None, None)
        if sess:
            do_brief = (lambda b, sid: lambda *a, **k: b(*a, session=sid, **k))(do_brief, sess)
        if (fx.get("pilot") or pilot_ledger)(root, mod):
            try:
                led = ledger_open(root, mod, "builder", brief, stage="offline_build", now=now, fx=fx)
            except Exception as e:      # noqa: BLE001  a refused grant is a launch that never started
                led, text = None, "REFUSED: %s's ledger launch failed: %s: %s" % (mod, type(e).__name__, e)
            if led:
                rc, text, unit = do_brief(item, led["brief"], RM.cfg_model(cfg, "model"), cap, cfg.get("seat", "BENCH"),
                                          env=dict(led["env"], **control_env(mod, None)))
                unit = unit if rc == 0 else None
                text = "%s; %s" % (launch_said(text, rc, unit),
                                   ledger_after(root, st, mod, led, unit, item, now, fx))
        else:
            rc, text, unit = do_brief(item, brief, RM.cfg_model(cfg, "model"), cap, cfg.get("seat", "BENCH"),
                                      env=control_env(mod, None))
            unit = unit if rc == 0 else None
        if unit:
            s.setdefault("launches", []).append({"unit": unit, "item": item, "at": now, "cap_tokens": cap,
                                                 "stage": "offline_build", "cert_reds": reds})
    s[CERT_BOOK[kind]] = {"tests": reds, "items": chosen, "unit": unit, "at": now, "failed": None if unit else text,
                          "code": cfg.get("_code"), "stage": gate.get("stage", "offline_build"),
                          "tries": int(prior.get("tries") or 0) + 1 if not prior.get("unit") and prior else 1}
    if kind == "red_seen" and not failed:
        s[CERT_BOOK[kind]].update(resumed=sunit if sess else None, resume_why=swhy)
    if unit:
        row.update(decision="launched", unit=unit, item=sorted(set(chosen.values()))[0], why=text,
                   items=sorted(set(chosen.values())))
        return True
    row.update(decision="launch_failed", why=str(text), need="%s: the launch on red deciders %s failed (%s); the step "
               "will not retry it on its own" % (mod, ", ".join(reds), text))
    return False


def retriable(cfg, x, killed=None, mod=None):
    """-> True when a blind or in-game book entry is a launch that NEVER STARTED on a transient fault (a git lock, its
    item not yet on origin/main: maturation_autonomy.transient) with tries left (launch_tries, 3). Such a launch judged
    nothing, so it is not the visit's automatic run; one that started, or failed any other way, is
    (RIMMANDRAKE_RETRY_JUDGE_LAUNCH_GIT_LOCK_SPENT_THE_CYCLE). An older entry without tries reads as its first try.
    killed ({unit: ...}, killed_runs): a run that started and was KILLED before it wrote a result is retried the same
    way (RIMMANDRAKE_RETRY_RUN_KILLED_BY_ACCOUNT_SWITCH_CYCLE_KEPT); one that ended by itself with no record is not."""
    if not isinstance(x, dict):
        return False
    if x.get("unit"):
        # a started run's retries count its KILLS (killed_before plus this one), not the launch faults before it
        # started: Gimme Some Slack's visit 1 started on launch try 3, was stopped for his look, and stood stopped
        # (RIMMANDRAKE_ENACT_TOKENS_NOT_DOLLARS_NO_LIVE_HOLD, 2026-11-16)
        kills = len(x.get("killed_before") or []) + 1
        return not x.get("failed") and x["unit"] in (killed or {}) and AUT.tries_left(cfg, mod, kills)
    if x.get("wait") and x.get("failed"):  # a wait refusal (AUT.wait_refusal) spent nothing: always tried again
        return True
    if not AUT.tries_left(cfg, mod, x.get("tries")):
        return False
    if not (x.get("failed") and x.get("never_started", True)):
        return False
    # a launch that failed on a defect (a rule that refused the spawn, say) is tried again once the pipeline's code
    # has changed since: the fix may have landed. Before this the Conductor fixed the cause, then cleared by hand.
    return AUT.transient(x["failed"]) or code_changed(cfg, x)


def code_changed(cfg, x):
    return bool(x.get("code") and cfg.get("_code") and x["code"] != cfg["_code"])


def pipeline_code(root, rev="HEAD"):
    """-> the git tree id of src/RimMandrake/rimflow at rev of this clone, or None. The tick passes running_code's
    commit: in a runner clone HEAD's tree is not the code that runs."""
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "%s:src/RimMandrake/rimflow" % rev], capture_output=True,
                           text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def running_code(root):
    """-> probe_result: value(the commit whose code this clone runs) or could_not_look(why). A runner clone
    (verified_pointer.py) whose overlay is laid runs the last-verified pointer's code under a newer HEAD; any other
    clone runs HEAD. Read at the start of a tick, before its sync moves the clone: the code this process loaded.
    RIMMANDRAKE_REPAIR_GRAFFITI_FORM_REFUSAL_AT_THE_RUN_TWO (2026-12-05 9:01 PM PST): the dispatch clone's HEAD held
    Graffiti's fix (dca31056d5) while its overlay ran the pointer 9d0e46b533, and the tick resent the refused act.
    """
    import probe_result as PR
    import time_budget as TB
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", "HEAD"], capture_output=True, text=True,
                           timeout=TB.CALL_S, stdin=subprocess.DEVNULL)   # hang guard (class call)
        head = r.stdout.strip() if r.returncode == 0 else ""
        if not head:
            return PR.could_not_look("the HEAD of %s cannot be read (git rev-parse exited %d)" % (root, r.returncode))
        import verified_pointer as VP
        if VP.is_runner(root):
            doc, _why = VP._read_json(VP._overlay_path(root))
            if isinstance(doc.get("pointer"), str) and doc["pointer"] and VP.laid_paths(root):
                return PR.value(doc["pointer"])
        return PR.value(head)
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as e:
        return PR.could_not_look("%s: %s" % (type(e).__name__, e))


def code_commit(answer):
    """-> (commit or None, why it is None): running_code's answer (or a bare commit a caller stands in) as the tick
    reads it."""
    if answer is None or isinstance(answer, str):
        return answer or None, None if answer else "the code's commit was not read"
    return (answer.value, None) if answer.ok else (None, str(answer))


def repair_landing(root, code_at, cause=None):
    """-> landed(rec) -> (True | False | None, why): does the code this tick runs (code_at, running_code's commit) hold
    rec's tip, the head of origin/main the first time it was read after the repair run ended (written on rec, once)? Every
    commit the repair published is in that tip. The tip is the clone's refs/remotes/origin/main, never HEAD: a runner
    clone's HEAD can be a local commit (a ledger note) that origin never holds under that name, so no pointer could ever
    hold it (RIMMANDRAKE_MAKE_THE_MOD_TICK_S_REPAIR_WAIT_NAME_A, 2026-12-07 4:45 AM PST: Ignition read `repairing:` 85
    minutes after its repair was in the code the tick ran). A record that stores a tip origin/main does not hold (written
    by the code before this) is given origin/main's head at its next read and rec["tip_note"] says so. The head is read
    after a best-effort `git fetch origin main`, so a repair published since the last sync is in it; a failed fetch reads
    the ref as the clone knows it. None is could not look (no origin/main, no code, git failed): the mod waits."""
    import time_budget as TB

    def git(*a):
        return subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=TB.CALL_S,
                              stdin=subprocess.DEVNULL)   # hang guard (class call)

    def origin_head():
        """-> the commit of refs/remotes/origin/main, or None."""
        try:
            git("fetch", "-q", "origin", "main")       # best effort: a failed fetch leaves the ref as it was
        except (OSError, subprocess.SubprocessError):
            pass
        try:
            r = git("rev-parse", "--verify", "-q", "refs/remotes/origin/main^{commit}")
        except (OSError, subprocess.SubprocessError):
            r = None
        return r.stdout.strip() if r is not None and r.returncode == 0 and r.stdout.strip() else None

    def landed(rec):
        tip = rec.get("tip")
        if tip:
            try:
                held = git("merge-base", "--is-ancestor", tip, "refs/remotes/origin/main")
            except (OSError, subprocess.SubprocessError):
                held = None
            if held is not None and held.returncode == 1:     # origin/main does not hold the stored tip: correct it
                head = origin_head()
                if head:
                    rec["tip_note"] = ("the tip %s is not on origin/main (a commit of %s only); it is now origin/main's "
                                       "head %s" % (tip[:12], root, head[:12]))
                    rec["tip"] = head
        else:
            rec["tip"] = origin_head()
        tip = rec.get("tip")
        if not tip:
            return None, "could not look: origin/main cannot be read in %s" % root
        if not code_at:
            return None, "could not look: the commit of the code this tick runs cannot be read (%s)" % (
                cause or "no commit given")
        try:
            a = git("merge-base", "--is-ancestor", tip, code_at)
        except (OSError, subprocess.SubprocessError) as e:
            return None, "could not look: git merge-base: %s: %s" % (type(e).__name__, e)
        if a.returncode == 0:
            return True, "the code this tick runs (%s) holds %s" % (code_at[:12], tip[:12])
        if a.returncode == 1:
            return False, ("the code this tick runs (%s) does not hold %s, the head of origin/main as the repair ended; "
                           "it does once the verified pointer passes it (verified_pointer.py show)" % (
                               code_at[:12], tip[:12]))
        return None, "could not look: git merge-base exited %d: %s" % (a.returncode, a.stderr.strip())
    return landed


def reap_wait(f, retry, put, n, what):
    """A retry of a KILLED run waits for its clone: -> True (decided, nothing launches) while the run is not finished or
    its return has not given the clone back. row["reap"] asks the tick to run the missing steps."""
    k = (f.get("killed") or {}).get((retry or {}).get("unit"))
    if not k or k.get("returned"):
        return False
    u = retry["unit"]
    if k.get("kept"):
        put("stopped", "%s %s was killed (%s) and its return KEPT its clone" % (what, n, k["why"]),
            "%s %s was killed (%s); its return kept the clone, so the relaunch would be refused: detached_helper.py "
            "return --unit %s (or read what it left), then the next tick relaunches" % (what, n, k["why"], u))
        return True
    if k.get("return_going"):
        put("launch_retry", "%s %s was killed (%s); its return is giving the clone back, then it relaunches" % (
            what, n, k["why"]))
        return True
    put("launch_retry", "%s %s was killed (%s); this tick %s, the next relaunches it" % (
        what, n, k["why"], "finishes it and starts its return" if k.get("state") != "finished" else "starts its return"))
    put.row["reap"] = u
    return True


def spent_tries(x):
    """-> ' N times on a transient fault, the last' for an entry whose transient tries ran out, else ''."""
    if x.get("failed") and not x.get("unit") and AUT.transient(x["failed"]):
        return " %d times on a transient fault, the last" % int(x.get("tries") or 1)
    return ""


def retried(cfg, retry, mod=None):
    return (", try %d of %d after %s" % (
        len(retry.get("killed_before") or []) + 2 if retry.get("unit") else int(retry.get("tries") or 1) + 1,
        AUT.tries_most(cfg, mod),
        "a run killed before it wrote a result (%s)" % retry["unit"] if retry.get("unit")
        else "a failed launch, the pipeline's code having changed since" if code_changed(cfg, retry)
        and not AUT.transient(str(retry.get("failed") or ""))
        else "a launch that never started on a transient fault")) if retry else ""


def cert_put(put, mod, to, why, fix, what):
    if getattr(put, "row", None) is not None:
        put.row["waits_on"] = "its certificate (smallest fix: %s)" % fix
    put("certificate", "waiting on its certificate: %s" % why,
        "%s: waiting on its certificate, which refuses (%s); nothing goes in until `maturation.py certificate %s --to %s` "
        "exits 0. Smallest fix: %s" % (what, why, mod, to, fix))


def cert_wait(f, put, mod, to, what, rerun=None, red=None, fx=None):
    """PRE_JUDGEMENT_CERTIFICATE (RIMMANDRAKE_CERTIFY_BARS_BEFORE_JUDGE_RED_TEST_WENT_IN): True (the row put) when the
    certificate refuses; read before every judge or visit launch, since a mod can go red between cycles. A certificate
    that did not run lets the launch through. RERUN (cfg, s, row, now): a certificate refusing only stale stamps gets
    cert_rerun_decide's one zero-token rerun per build key -> "launch" (row["cert_rerun_key"]) or "decided"
    (RIMMANDRAKE_RERUN_STALE_CERTIFICATE_AT_VISIT_AND_CYCLE_GATES). RED (account, live_total, releases), with RERUN:
    a certificate refusing a decider recorded red takes the offline build's red-decider route first (cert_red_decide at
    the offline cap) -> "launch" (row["cert_reds"]) or "decided" (RIMMANDRAKE_ROUTE_RED_DECIDER_AT_VISIT_AND_CYCLE_GATES)."""
    cv = f.get("certificate")
    if not isinstance(cv, dict) or cv.get("ok", True):
        return False
    ref = [r for r in cv.get("rows") or [] if r.get("status") == "REFUSED"]
    why = JC.summary(cv) + "".join("; %s/%s %s: %s" % (r["bar"], r["test"], r["clause"], r["observed"]) for r in ref[:2])
    if rerun:
        cfg, s, row, now = rerun
        if red:
            account, live_total, releases = red
            cap = cfg.get("cap_tokens")
            cap = cap if isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0 else 0
            got = cert_red_decide(cfg, s, f, row, put, now, account, live_total, cap, releases, to, what, fx=fx)
            if got:
                return got
        got = cert_rerun_decide(cfg, s, f, row, put, now, to, what, why, JC.first_fix(cv))
        if got:
            return got
    cert_put(put, mod, to, why, JC.first_fix(cv), what)
    return True


def decide_blind(cfg, s, f, row, put, now, account, live_total, releases=None, fx=None):
    """One decision for an advancing mod at the blind challenge -> True to launch its judge. The owner's condition, 2026-11-14
    ~9 PM PST: "As long as we don't have automated loops rejecting/cycling things, we can't get into too much trouble."
    So at most blind_auto_cycles_per_visit automatic cycles per visit (a visit is keyed by the version and the visit's
    first cycle number); a cycle already in a cycle_N folder, live, ended under settle_s ago, or worked by a blind run
    that wrote nothing is never launched again; every ended cycle (exit met, not met, or no exit block) is a Needs
    Conductor line, and the program never advances: the steward's confirmation stays a hand step."""
    mod, n = f.get("mod"), f.get("cycle")
    blprov = blind_provider(cfg, mod)
    ex = f.get("exit") or {}
    vid = "%s#%s" % (f.get("version"), f.get("visit_first"))
    ours = [x for x in s.get("blind_auto") or [] if x.get("visit_id") == vid]
    row.update(cycle=n, exit=ex.get("state"))
    summ = "%s/SUMMARY.md" % ex.get("record", "the cycle record")
    live = f.get("live_units")
    if not isinstance(live, list):
        put("blind", "the detached-run records could not be read; nothing launches on a blind reading",
            "the run records are unreadable, so the Dispatch step launches nothing on it")
        return False
    if f.get("whole_job_unread") and (blprov != DEFAULT_BUILD_PROVIDER
                                      or any(isinstance(x, dict) and x.get("whole_job") for x in ours)):
        put("blind", "the whole-job records could not be read (%s); nothing launches on a blind reading"
            % f["whole_job_unread"],
            "the whole-job records are unreadable (%s), so the Dispatch step launches nothing on it"
            % f["whole_job_unread"])
        return False
    # An item-id association does not work this stage. A pipeline repair must be able to observe its retry.
    live = [u for u in live if u not in (f.get("id_units") or [])]
    builders = [u for u in live if u in builder_units(s) or u in (f.get("build_units") or [])]
    cv = f.get("certificate")
    if [u for u in live if u not in builders] or (builders and isinstance(cv, dict) and not cv.get("ok", True)):
        # a red certificate with the builder live: the builder repairs it, so no judge and no second builder start
        put("live", "%s is live on it (blind cycle %s)" % (", ".join(live), n))
        return False
    if builders:
        # a stage is a report card: the builder run goes on across the cards, and the card that owes a look gets its
        # judge beside it from today's launcher (RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT)
        row["beside"] = builders
    whole_queued = f.get("whole_queued") or []
    if whole_queued:
        q = whole_queued[0]
        qprov = q.get("provider") or (blprov if blprov != DEFAULT_BUILD_PROVIDER else steward_provider(cfg, mod))
        qwhy = q.get("why") or "waiting for pickup"
        avail_q, details_q = check_provider_hosts(cfg, mod, qprov, fx)
        if not avail_q:
            stop_why = ("blind provider %s has no room and no sign-in on any permitted host (%s); "
                        "not falling back to Claude" % (qprov, details_q or qwhy))
            row["provider_stop"] = {"mod": mod, "provider": qprov, "item": q.get("item"),
                                    "key": "nosignin|blind|%s|%s" % (mod, qprov), "why": stop_why}
            put("provider_unavailable", stop_why, stop_why)
            return False
        put("whole_job_queued", "%s whole job for %s is queued for room (%s); not falling back to Claude" % (
            qprov, q.get("item"), qwhy))
        row["waits_on"] = "the queued %s whole job %s (room: %s)" % (qprov, q.get("item"), qwhy)
        return False
    le, settle = f.get("last_end"), float(cfg.get("settle_s", 180))
    if f.get("owed") != "exit met" and isinstance(le, (int, float)) and 0 <= now - le < settle:
        put("settling", "a run ended %d s ago; blind cycle %s is read %d s after the end, not before" % (now - le, n, settle))
        return False
    owed = f.get("owed")
    if owed == "blocked":
        b = "; ".join(f.get("blocked") or [])
        put("held" if "hold" in b else "blocked", b)
        return False
    if owed == "resume":
        return decide_void_resume(cfg, s, f, row, put, n, vid, account, live_total, releases, fx=fx)
    if owed == "exit met":
        # the move the exit makes is refused by advance's judge_certificate clause while the certificate refuses: read
        # it first and take the gates' routes (zero-token rerun, red-decider builder, red-proof run, or the named wait),
        # never an exit_met that the autonomy layer completes as a card advance then refuses
        # (RIMMANDRAKE_REPAIR_GRAFFITI_FORM_REFUSAL_AT_THE_GATE: Graffiti, 2026-12-05 8:40 PM PST)
        cw = cert_wait(f, put, mod, "in_game", "the move into in-game acceptance", (cfg, s, row, now),
                       (account, live_total, releases), fx=fx)
        if cw:
            return cw == "launch"
        put("exit_met", "blind cycle %s: exit met (%s)" % (n, (ex.get("why") or ["-"])[0]),
            "blind cycle %s: exit met (a program's reading of %s); the steward reads it and confirms: maturation.py "
            "advance %s --to in_game --steward-confirms \"...\" (a Conductor step; the program never advances)"
            % (n, summ, mod))
        return False
    if owed == "exit not met":
        put("exit_not_met", M.reasons_said(ex.get("why")),
            "blind cycle %s ended, exit not met (%s); nothing more launches on it: the Conductor reads %s and decides "
            "(one round per version: maturation.py advance %s --to blind_challenge --conductor-decision \"...\" opens "
            "cycle %s)" % (
                n, M.reasons_said(ex.get("why")), summ, mod, (n or 0) + 1))
        return False
    mine = [x for x in ours if x.get("cycle") == n]
    last = mine[-1] if mine else None
    end = look_end(f, last) if last and last.get("unit") not in (f.get("killed") or {}) else None
    retry, retry_kind = None, None
    if last and last.get("whole_job"):
        wj_rec = (f.get("whole_by_item") or {}).get(last.get("item")) if last.get("item") else None
        if isinstance(wj_rec, dict) and wj_rec.get("state") == "whole_returned":
            w_out = str(wj_rec.get("outcome") or "").strip().lower()
            if wj_rec.get("never_started"):
                retry, retry_kind = last, "never_started"
            elif w_out in ("void", "killed") and AUT.tries_left(cfg, mod, len(last.get("killed_before") or []) + 1):
                retry, retry_kind = last, "killed"
    if not retry and last and retriable(cfg, last, f.get("killed"), mod):
        retry, retry_kind = last, ("killed" if last.get("unit") else None)
    elif last and look_retriable(cfg, last, end, mod):
        retry, retry_kind = last, "stopped"     # real stop or uncalibrated refusal with tries left: a fresh look, on HEAD
    elif last and loop_passed(f, end):
        retry, retry_kind = last, "stopped"     # its judge loop repaired and a validation look passed: a fresh look, on HEAD
    elif last and look_answered(last, end):
        retry, retry_kind = last, "stopped"     # a clear answered this look's end: a fresh look, on HEAD
    text = BTR.route(last, end, f.get("text_repairs")) if last and end and not retry else None
    if text and text["state"] == "repaired":
        retry, retry_kind = last, "stopped"     # its flawed bar texts were repaired: a fresh look, on HEAD, no try spent
    resume = retry_kind == "killed"     # a killed judge's half-written cycle is resumed, not unfinished
    if owed == "no exit block" and not resume:
        put("cycle_unfinished", "nothing is live and %s has no exit block" % summ,
            "blind cycle %s has a record (%s) with no exit block and nothing live on it; nothing launches: the "
            "Conductor reads it" % (n, summ))
        return False
    if owed != "cycle" and not (resume and owed == "no exit block"):
        put("blind", "the blind challenge's state cannot be read (%s)" % owed,
            "the blind challenge's state cannot be read (%s); nothing launches" % owed)
        return False
    if mine and not retry:
        x = mine[-1]
        if text:
            return decide_text_repair(cfg, s, f, row, put, n, x, end, text, account, live_total, releases, fx=fx)
        if end:
            why, need, act = look_stop_said(cfg, n, x, end, mod)
            put("stopped", why, need)
            if act:
                row["act"] = _GN.name_text(act)
            return False
        why = ("the automatic launch of cycle %s failed%s: %s" % (n, spent_tries(x), x.get("failed"))
               if x.get("failed") else "the automatic cycle %s (%s) ended and wrote no record%s" % (
                   n, x.get("unit"), " (its look records could not be read: %s)" % f.get("look_ends_error")
                   if x.get("program_look") and f.get("look_ends") is None else ""))
        put("stopped", why, "stopped, %s; never a second automatic try" % why)
        return False
    per = PC.limit(mod, "blind_cycles_visit", int(cfg.get("blind_auto_cycles_per_visit", 1)))
    dec = f.get("cycle_decision")
    if dec:     # the Conductor's recorded decision opened this cycle: it allows this one, past the visit's count
        row["conductor_decision"] = "%s: %s" % (dec.get("at"), str(dec.get("text")))
    if PC.used(mod, "blind_cycles_visit", len([x for x in ours if x is not retry
                                               and not stopped_launch(look_end(f, x))])) >= per and not dec:
        put("auto_spent", "the visit's %d automatic cycle(s) are spent (cycle %s)" % (
            per, ", ".join(str(x.get("cycle")) for x in ours)),
            "blind cycle %s is open; the Dispatch step runs %d automatic cycle(s) per visit (cycle %s was), so launch "
            "it by hand: maturation.py launch %s --budget-usd <cap> --item <ID>" % (
                n, per, ", ".join(str(x.get("cycle")) for x in ours), mod))
        return False
    hand = [u for u in f.get("blind_runs") or [] if u not in (f.get("killed") or {})]
    if hand:
        put("hand_run_seen", "blind run(s) %s worked on cycle %s and wrote no cycle_%s folder" % (
            ", ".join(hand), n, n),
            "blind run(s) %s worked on cycle %s since it opened and wrote no record; nothing launches: the Conductor "
            "reads what it left" % (", ".join(hand), n))
        return False
    if reap_wait(f, retry, put, n, "blind cycle"):
        return False
    cw = cert_wait(f, put, mod, "blind_challenge", "blind cycle %s" % n, (cfg, s, row, now),
                   (account, live_total, releases), fx=fx)
    if cw:
        return cw == "launch"   # the offline builder on red deciders (row["cert_reds"]), a zero-token rerun
        # (row["cert_rerun_key"]), or the certificate's wait
    if not cfg.get("blind_enabled"):
        put("blind_off", "blind_enabled is off in maturation_dispatch.json",
            "blind cycle %s is owed with nothing live; the Dispatch step's blind launches are off" % n)
        return False
    if blprov != DEFAULT_BUILD_PROVIDER:
        binds_on, _ = router_binds_on(fx)
        if binds_on:
            vreq = {
                "item": "mod:%s:%s" % (mod, f.get("version") or "current"),
                "kind": "mod_stage",
                "mod": mod,
                "stage": "blind_challenge",
                "version": f.get("version"),
                "needs": "offline",
                "provider_order": blprov,
            }
            vr = version_route_for(s, mod, f.get("version"), vreq, now=now, fx=fx)
            if not vr.get("provider"):
                put("held" if vr.get("held") else "router_wait", vr.get("why") or "no open route for blind cycle")
                return False
            if str(vr["provider"]).strip().lower() != blprov:
                put("router_wait", "mod_pipeline.blind_provider is %s and the router offered %s for blind cycle (%s); "
                    "not falling back to Claude" % (blprov, vr["provider"], vr.get("why") or UNM))
                return False
            row["router_route"] = vr
            row["model"] = vr.get("model")
            row["effort"] = vr.get("effort")
            row["account"] = vr.get("account")
            if vr.get("machine"):
                row["host"] = vr["machine"]
        else:
            avail, details = check_provider_hosts(cfg, mod, blprov, fx)
            if not avail:
                stop_why = ("blind provider %s has no room and no sign-in on any permitted host (%s); "
                            "not falling back to Claude" % (blprov, details or "no permitted host signed in"))
                row["provider_stop"] = {"mod": mod, "provider": blprov,
                                        "key": "nosignin|blind|%s|%s" % (mod, blprov), "why": stop_why}
                put("provider_unavailable", stop_why, stop_why)
                return False
        row.update(cap=0, visit_id=vid, provider=blprov, whole_job=True)
        if retry:
            row["retry_of"] = dict(retry)
            row["retry_kind"] = retry_kind
        again = (", retrying %s after hand-back before pickup" % retry.get("item")
                 if retry_kind == "never_started" and retry else retried(cfg, retry, mod))
        put("launch", "blind cycle %s owed, nothing live or recorded on it, sending to %s as a whole job%s" % (
            n, blprov, again))
        return True
    cap = cfg.get("blind_cap_tokens")
    if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
        put("no_cap", "the settings have no positive blind_cap_tokens; no judge launches without a cap")
        return False
    if reserve_refused(cfg, f, row, put, cap, "blind_challenge", s.get("blind_auto"), s, releases,
                       killed=retry["unit"] if resume else None):
        return False
    if not account[0]:
        put("account_hold", account[1])
        return False
    if row.get("beside"):
        # A look beside a live builder run rides on its run's slot under the machine load line (report_cards.admit_look_slot)
        if f.get("machine_load") is not None:
            adm = RC.admit_look_slot(mod, row["beside"], cfg.get("max_live", 2), live_total,
                                     f["machine_load"], cfg.get("load_cfg"))
            if not adm["admit"]:
                put("load_wait", adm["why"])
                return False
    elif no_slot(cfg, live_total, put):
        return False
    cal = look_cal_said(f.get("look_cal"))
    if cal:     # no card look under a brief whose refusal starts nothing: the tick calibrates it first (look_cal_*)
        decision, why, need = cal
        if decision != "look_cal":
            put(decision, why, need)
            return False
        row.update(look_cal_key=f["look_cal"]["key"], look_cal_families=list(LOOK_CAL_FAMILIES),
                   look_cal_code=f["look_cal"].get("code"))
        put("launch", why)
        return True
    row.update(cap=cap, visit_id=vid)
    if retry:
        row["retry_of"] = dict(retry)
        row["retry_kind"] = retry_kind
        if retry_kind == "stopped" and (end or {}).get("cause") == "wait":
            row["retry_wait"] = True        # the look it follows ended on a wait: it spent no trial (card_look_entry)
        if text and text["state"] == "repaired":
            # the look it follows ended with flawed bar texts that a repair run read: no trial spent (card_look_entry)
            row["retry_text"] = {"bars": sorted(f_["bar"] for f_ in text["flaws"]),
                                 "record_at": text["record"].get("at")}
    if row.get("retry_text"):
        again = ", a fresh look after look %s ended with flawed bar texts (%s) and the repair run's record of %s; no " \
                "trial spent" % (retry.get("unit"), ", ".join(row["retry_text"]["bars"]), row["retry_text"]["record_at"])
    elif retry_kind == "stopped" and look_answered(retry, end):
        again = ", a fresh look after look %s ended %s and a clear answered it" % (
            retry.get("unit"), (end or {}).get("cause") or "-")
    elif retry_kind == "stopped" and row.get("retry_wait"):
        again = ", a fresh look after look %s ended on a wait (%s); no trial spent" % (
            retry.get("unit"), str((end or {}).get("why") or "-"))
    elif retry_kind == "stopped":
        what = ("an uncalibrated refusal" if (end or {}).get("cause") == "uncalibrated_refusal"
                else "a real stop")
        again = ", try %d of %d after look %s ended on %s (%s)" % (
            len(retry.get("stopped_before") or []) + 2, AUT.tries_most(cfg, mod), retry.get("unit"),
            what, str((end or {}).get("why") or "-"))
    else:
        again = retried(cfg, retry, mod)
    put("launch", "blind cycle %s owed, nothing live or recorded on it, the visit's first automatic cycle%s (%s)" % (
        n, again, account[1]))
    return True


LOOK_RECORD = "design/concepts/%s/version/judge_looks/verdicts.jsonl"     # judge_beside.SEALED_REL


def loop_events(root, mod, kind):
    """-> the judge_loop records of `mod`'s `kind` looks in its verdicts file, oldest first: each look's end, PASS or
    STOPPED, with its cause (validated, circle, loop_reading, spend_line, real_stop; judge_beside.run_card_remediation).
    Read here, not in judge_beside.py: a code edit of that file resets the look judge's calibration (its brief). A
    missing file is []; an unreadable one raises OSError."""
    p = os.path.join(root, LOOK_RECORD % mod)
    if not os.path.isfile(p):
        return []
    out = []
    with open(p, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            if isinstance(rec, dict) and rec.get("kind") == "judge_loop" and rec.get("look_kind") == kind:
                out.append(rec)
    return out


def look_rows(root, mod, kind):
    """-> the sealed look rows of `mod`'s `kind` looks in its verdicts file, oldest first. A look whose first verdict
    starts no repair (a PASS, or a REFUSE from a brief that is not CALIBRATED) returns before the loop and writes no
    judge_loop record: look_end reads it by this row."""
    p = os.path.join(root, LOOK_RECORD % mod)
    if not os.path.isfile(p):
        return []
    out = []
    with open(p, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            if isinstance(rec, dict) and rec.get("sealed") and rec.get("kind") == kind:
                out.append(rec)
    return out


def _valid_token_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def card_look_tokens(root, mod, look_store_dir=None):
    """-> {unit: weighted_v2 tokens} for `mod`'s card-look units (`rm-card-look-*`) whose spend is completely measured
    (RIMMANDRAKE_MEASURE_CARD_LOOK_SPEND_PER_UNIT_NOT_CAP):
    1. `<look_store>/<unit>.spend.json` written by judge_beside.card_launch_runner / run_cycle / main (complete=True,
       unmeasured=False, weighted_v2). An in-progress (`complete=False`) or `unmeasured=True` spend file explicitly
       withholds the unit so stage_spent keeps its launch cap and UNMEASURED word.
    2. A `judge_loop` record in `verdicts.jsonl` carrying the unit's full `spend_tokens` (and not `spend_unmeasured`).
    3. Sealed look rows in `verdicts.jsonl` with known `spend_tokens` when no unmeasured fixer or neutral-reader process
       ran (either referenced by a `judge_loop` with non-empty `looks`, empty `repairs`/`neutral_reads` and no
       `starts_fix` look, or a direct sealed `blind_round` look with `starts_fix` false and no `judge_loop`).
    Unreadable files or incomplete units are omitted (never guessed as 0), keeping their launch cap UNMEASURED."""
    measured, unmeasured = {}, set()
    prefix = "rm-card-look-%s-" % mod.lower()
    store = look_store_dir if look_store_dir is not None else (
        os.environ.get("RM_CARDS_LOOK_STORE") or os.path.join(os.path.dirname(sdir()), "judge_looks")
    )
    if store and os.path.isdir(store):
        try:
            names = sorted(os.listdir(store))
        except OSError:
            names = []
        for fn in names:
            if not (fn.startswith(prefix) and fn.endswith(".spend.json")):
                continue
            u = fn[:-len(".spend.json")]
            rec = _read(os.path.join(store, fn), None)
            if not isinstance(rec, dict):
                unmeasured.add(u)
                continue
            u = rec.get("unit") if isinstance(rec.get("unit"), str) and rec["unit"].startswith("rm-card-look-") else u
            if (rec.get("complete") is True and not rec.get("unmeasured")
                    and rec.get("token_unit") == RL.TOKEN_UNIT and _valid_token_int(rec.get("tokens"))):
                measured[u] = rec["tokens"]
            else:
                unmeasured.add(u)

    p = os.path.join(root, LOOK_RECORD % mod)
    if not os.path.isfile(p):
        return measured
    looks_by_id, loops_by_unit, sealed_by_unit = {}, {}, {}
    try:
        with open(p, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                try:
                    rec = json.loads(ln)
                except ValueError:
                    continue
                if not isinstance(rec, dict):
                    continue
                if rec.get("kind") == "judge_loop":
                    u = rec.get("unit")
                    if isinstance(u, str) and u.startswith("rm-card-look-"):
                        loops_by_unit.setdefault(u, []).append(rec)
                elif rec.get("sealed"):
                    lid = rec.get("look_id")
                    if isinstance(lid, str) and lid:
                        looks_by_id[lid] = rec
                    u = rec.get("unit")
                    if not (isinstance(u, str) and u.startswith("rm-card-look-")):
                        if (rec.get("kind") == "blind_round" and isinstance(rec.get("cycle"), int)
                                and not isinstance(rec.get("cycle"), bool)
                                and isinstance(rec.get("commit"), str) and len(rec["commit"]) >= 12):
                            u = "rm-card-look-%s-%d-%s" % (mod.lower(), rec["cycle"], rec["commit"][:12])
                        else:
                            u = None
                    if u:
                        sealed_by_unit.setdefault(u, []).append(rec)
    except OSError:
        return measured

    for u, evs in loops_by_unit.items():
        if u in measured or u in unmeasured:
            continue
        if any(ev.get("spend_unmeasured") for ev in evs):
            unmeasured.add(u)
            continue
        explicit = [ev["spend_tokens"] for ev in evs
                    if _valid_token_int(ev.get("spend_tokens")) and ev.get("token_unit") in (None, RL.TOKEN_UNIT)]
        if explicit:
            measured[u] = explicit[-1]
            continue
        ev = evs[-1]
        lids = ev.get("looks") if isinstance(ev.get("looks"), list) else []
        if not lids or ev.get("repairs") or ev.get("neutral_reads"):
            continue
        rows = [looks_by_id.get(lid) for lid in lids]
        if any(not isinstance(r, dict) or not _valid_token_int(r.get("spend_tokens")) or r.get("starts_fix")
               for r in rows):
            continue
        measured[u] = sum(r["spend_tokens"] for r in rows)

    for u, rows in sealed_by_unit.items():
        if u in measured or u in unmeasured or u in loops_by_unit:
            continue
        if any(r.get("starts_fix") or not _valid_token_int(r.get("spend_tokens")) for r in rows):
            continue
        measured[u] = sum(r["spend_tokens"] for r in rows)
    return measured


def look_end(f, x):
    """-> the judge_loop record that the tick's card look `x` (a blind_auto entry with program_look and unit) wrote when
    it ended, or None. A record that names a unit is matched by it (judge_beside writes the look's RM_ROLE_UNIT since
    2026-12-03); an older record with no unit is matched by time: the newest at or after the launch. The tick runs one
    look per mod and cycle at a time. A look that PASSED wrote its cycle_N folder and is never read here; one that ended STOPPED wrote only
    this record."""
    if not (isinstance(x, dict) and x.get("program_look") and x.get("unit")):
        return None
    evs = [e for e in f.get("look_ends") or [] if isinstance(e, dict)]
    ours = [e for e in evs if e.get("unit") == x["unit"]]
    t0 = x.get("at")
    if not ours and _num(t0):
        ours = [e for e in evs if not e.get("unit") and (_ts(e.get("at")) or 0) >= t0]
    if ours:
        return ours[-1]
    # no loop record: a look whose first verdict started no repair returned before the loop (its sealed row only)
    rows = [r for r in f.get("look_rows") or [] if isinstance(r, dict) and _num(t0) and (_ts(r.get("at")) or 0) >= t0]
    if not rows:
        return None
    r = rows[-1]
    cal = r.get("calibration_status") or "-"
    if r.get("verdict") == "REFUSE" and not r.get("starts_fix"):
        why = ("look %s REFUSED under a %s judge brief, and only a CALIBRATED brief's refusal starts a repair "
               "(refusal_contract.py)" % (r.get("look_id"), cal))
        return {"cause": "uncalibrated_refusal", "why": why, "at": r.get("at")}
    open_exit = (" (its cycle did not close: %s)" % r["cycle_close_open"]) if r.get("cycle_close_open") else ""
    end = {"cause": "look_%s" % str(r.get("verdict") or "-").lower(), "at": r.get("at"),
           "why": "look %s ended %s (brief %s) and wrote no cycle record%s" % (
               r.get("look_id"), r.get("verdict"), cal, open_exit)}
    if r.get("bar_flawed"):     # the row's flawed texts and whether it holds another stop (bar_text_repair.flaws)
        end.update(bar_flawed=list(r["bar_flawed"]), looks=[r.get("look_id")],
                   other_stops=bool(r.get("refusals") or r.get("could_not_look")))
    return end


def stopped_launch(end):
    """-> True when a card look's end is a launch that never looked: its judge loop ended on a wait (cause "wait": no room,
    a hold, a stop) with no look made. Such a unit is a stopped launch, not a look: it spent no trial (look_retriable)
    and no cycle of the visit's count (Ignition 2026-12-10: five loops ended `wait`, looks [], spend 0, and the visit's
    count read them as five looks)."""
    return bool(isinstance(end, dict) and end.get("cause") == "wait" and not end.get("looks"))


def loop_passed(f, end):
    """-> True when the tick's card look ended with a CALIBRATED refusal (cause look_refuse: a repair starts) and the
    judge loop's newest validation look (code_fix) after that refusal PASSED. The validation look writes no cycle record,
    so the card owes a fresh card look on HEAD, which writes it (Ignition 2026-12-03: the loop passed at
    LOOK-Ignition-code_fix-1-3b5634 and the tick still paused on the card look's REFUSE). A judge loop that wrote its
    own record with cause "validated" (it repaired what its look refused and its validation look passed; judge_beside)
    passed the same way and owes the same fresh card look (DirectSun 2026-12-11: the tick read that record as STOPPED
    and paused the mod)."""
    if end and end.get("cause") == "validated" and not end.get("stopped") and not end.get("needs_conductor"):
        return True
    if not (end and end.get("cause") == "look_refuse"):
        return False
    rows = f.get("fix_look_rows")
    if not isinstance(rows, list):      # the look records could not be read (look_ends_error): no fresh look on a blind read
        return False
    t0 = _ts(end.get("at"))
    if t0 is None:      # the refusal's time cannot be read: no look can be shown to follow it
        return False
    timed = [(_ts(r.get("at")), r) for r in rows if isinstance(r, dict)]
    later = sorted(((t, r) for t, r in timed if t is not None and t > t0), key=lambda tr: tr[0])
    return bool(later) and later[-1][1].get("verdict") == "PASS"


def look_retriable(cfg, x, end, mod=None):
    """-> True when the tick's card look ended STOPPED on a real stop (a hold or the account's line met in the loop, a
    look that could not be taken, a repair that found its refused fault already repaired on the tree) or on an
    uncalibrated refusal (a REFUSE under a brief that was not CALIBRATED, so it started no repair; look_cal_said
    calibrates the brief before the fresh look) with tries left (launch_tries, counted by stopped_before). Such a look
    did not judge the mod to its end, so a fresh look on HEAD goes on (CLAUDE.md §A stage is a report card: the loop
    repeats until a judge passes). A circle, a loop reading and the card's spend line are the loop's own stops: never
    retried (look_stop_said)."""
    if end and end.get("cause") == "wait" and not x.get("failed"):
        return True         # a wait ends by itself and spends no trial (standing_rulings.md §No trial is spent by a system failure)
    return bool(end and end.get("cause") in ("real_stop", "uncalibrated_refusal") and not x.get("failed")
                and AUT.tries_left(cfg, mod, len(x.get("stopped_before") or []) + 1))


def look_answered(x, end):
    """-> True when `clear` answered this card look's end: the entry carries the clear's time (cleared_at) and the
    look's judge_loop record is at or before it. The stop of a card look is derived on every tick from its book entry
    and that record, so a clear that kept the entry left the stop standing (Ignition 2026-12-07: cleared 12:17 AM
    PST, stopped again on the same circle record at 12:21 AM PST). An end recorded after the clear, or one whose
    time cannot be read, is not answered."""
    at = x.get("cleared_at") if isinstance(x, dict) else None
    t = _ts((end or {}).get("at"))
    return (bool(end) and isinstance(at, (int, float)) and not isinstance(at, bool) and t is not None and t <= at)


def look_stop_said(cfg, n, x, end, mod):
    """-> (why, need, act) for a card look that ended STOPPED and is not retried: its cause, its words and its record;
    act: the smallest act that clears the stop, by whom, or None where the Conductor must first read the record. The
    page reads who acts from the tick's class, never from these words
    (RIMMANDRAKE_REWORD_CHART_PAUSE_NAMES_WHO_ACTS_NOT_HOLDING_FOR_USER)."""
    cause = end.get("cause") or "-"
    words = str(end.get("why") or "; ".join(str(w) for w in end.get("needs_conductor") or []) or "-")
    why = "the automatic cycle %s's look (%s) ended %s, %s: %s (record: %s at %s)" % (
        n, x.get("unit"), "with a refusal that starts no repair" if cause == "uncalibrated_refusal" else "STOPPED",
        cause, words, LOOK_RECORD % mod, end.get("at"))
    act = None
    if cause == "uncalibrated_refusal":
        # tries spent on an uncalibrated refusal (rare since look_cal_said calibrates before each card look: e.g. a
        # brief edited while the look ran). `pipe add <Mod> launch_tries -1` gives one more look via look_retriable,
        # and the tick calibrates the brief itself before that look
        act = ("the Conductor reads the refused record and gives one more look (./pipe add %s launch_tries -1); the "
               "tick calibrates the look judges' brief itself before that look" % mod)
        then = "nothing launches until %s" % act
    elif cause == "real_stop":
        then = ("its %d automatic tries are spent; nothing launches: the Conductor reads the record (one more try: "
                "./pipe add %s launch_tries -1)" % (len(x.get("stopped_before") or []) + 1, mod))
    elif cause in ("circle", "loop_reading"):
        then = "the judge loop stops here by design; nothing launches: the Conductor reads the record and decides"
    elif cause == "spend_line":
        then = ("the card reached its spend line; nothing launches: the Conductor reads the record and releases the "
                "stage ceiling or decides (maturation_dispatch.py release %s --stage blind_challenge ...)" % mod)
    else:
        then = "nothing launches: the Conductor reads the record"
    return why, "stopped, %s; %s" % (why, then), act


def decide_text_repair(cfg, s, f, row, put, n, x, end, text, account, live_total, releases=None, fx=None):
    """One decision for a card look `x` whose end holds flawed bar texts and no other stop (bar_text_repair.route ->
    `text`; design/specs/2026-12-01-stages-are-report-cards/boundary.md §A look that ends with a flawed bar text). Its
    owed repair run launches (row["bar_text_repair"]: execute's text_repair_launch files its item and starts it) within
    the blind switch, the steward cap, the stage ceiling, the account and a Claude slot (or as a whole job under
    router.launch_providers['maturation.bar_text_repair'] / mod_pipeline.steward_provider); a run killed by a system
    failure is started again (it spent nothing); a run that did not start or ended with no record, and a flawed text
    again on a bar a repair read, stop for the Conductor; a record whose bar the user must choose waits in the class
    owner, naming both texts. A record on the tree is not decided here: decide_blind's fresh look on HEAD takes it.
    -> True to launch."""
    mod = f.get("mod")
    state, book = text["state"], text.get("book") or {}
    where = "%s at %s" % (LOOK_RECORD % mod, end.get("at"))
    if state == "repairing" and book.get("unit") in (f.get("killed") or {}):
        state = "owed"      # killed before its record by a system failure: it spent nothing, so it starts again
    if state == "repairing" and book.get("unit") in (f.get("live_units") or []):
        put("live", "the bar-text repair run %s is live on it (look %s, bars %s)" % (
            book["unit"], x.get("unit"), ", ".join(book.get("bars") or [])))
        return False
    if state in ("repairing", "failed"):
        why = ("the bar-text repair run %s of look %s's end (%s) ended and wrote no record" % (
            book.get("unit"), x.get("unit"), where) if state == "repairing" else
            "the bar-text repair run of look %s's end (%s) did not start: %s" % (x.get("unit"), where, book.get("failed")))
        put("stopped", why, "stopped, %s; nothing launches: the Conductor reads its item %s (one repair run for each "
            "look end)" % (why, book.get("item")))
        return False
    if state == "again":
        why = ("look %s ended (%s) with a flawed text again on bar %s after a bar-text repair run read it: one repair "
               "run for each look end, so no second one starts" % (x.get("unit"), where, ", ".join(text["bars"])))
        put("stopped", why, "stopped, %s; nothing launches: the Conductor reads the look's rows and the repair's record "
            "in %s" % (why, LOOK_RECORD % mod))
        return False
    if state == "his_choice":
        why = ("the bar-text repair of look %s's end (%s) changed nothing on %s: %s; the user chooses (the record: %s, "
               "kind bar_text_repair, at %s)" % (x.get("unit"), end.get("at"), ", ".join(b.get("bar") for b in text["bars"]),
                                                 BTR.choice_said(text["bars"]), LOOK_RECORD % mod, text["record"].get("at")))
        put("owner", why, why)
        return False
    if not cfg.get("blind_enabled"):
        put("blind_off", "blind_enabled is off in maturation_dispatch.json",
            "a bar-text repair run is owed on look %s's end; the Dispatch step's blind launches are off" % x.get("unit"))
        return False
    trprov = kind_provider(cfg, "maturation.bar_text_repair", mod)
    bars = [f_["bar"] for f_ in text["flaws"]]
    if trprov != DEFAULT_BUILD_PROVIDER:
        avail, details = check_provider_hosts(cfg, mod, trprov, fx)
        if not avail:
            stop_why = ("bar-text repair provider %s has no room and no sign-in on any permitted host (%s); "
                        "not falling back to Claude" % (trprov, details or "no permitted host signed in"))
            row["provider_stop"] = {"mod": mod, "provider": trprov,
                                    "key": "nosignin|bar_text_repair|%s|%s" % (mod, trprov), "why": stop_why}
            put("provider_unavailable", stop_why, stop_why)
            return False
        row.update(cap=0, whole_job=True, provider=trprov,
                   bar_text_repair={"look_unit": x.get("unit"), "end_at": end.get("at"), "bars": bars,
                                    "flaws": text["flaws"], "looks": list(end.get("looks") or [])})
        put("launch", "blind cycle %s: look %s ended (%s) with flawed bar texts (%s) and no other stop: sending "
            "bar-text repair to %s as a whole job" % (n, x.get("unit"), where, ", ".join(bars), trprov))
        return True
    cap = cfg.get("steward_cap_tokens")
    if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
        put("no_cap", "the settings have no positive steward_cap_tokens; no bar-text repair run launches without a cap")
        return False
    if reserve_refused(cfg, f, row, put, cap, "blind_challenge", s.get("blind_auto"), s, releases):
        return False
    if not account[0]:
        put("account_hold", account[1])
        return False
    if no_slot(cfg, live_total, put):
        return False
    row.update(cap=cap, bar_text_repair={"look_unit": x.get("unit"), "end_at": end.get("at"), "bars": bars,
                                         "flaws": text["flaws"], "looks": list(end.get("looks") or [])})
    put("launch", "blind cycle %s: look %s ended (%s) with flawed bar texts (%s) and no other stop: one bar-text repair "
        "run, then a fresh look on HEAD (%s)" % (n, x.get("unit"), where, ", ".join(bars), account[1]))
    return True


def text_repair_launch(cfg, st, row, now, fx, known, do_file):
    """execute's act for decide_text_repair's launch: file the run's item (one name per look end, kept on the entry for
    a launch that waits), start ONE run on bar_text_repair.brief (or a whole job under router.launch_providers /
    steward_provider), and book it on the look's blind_auto entry (`text_repair`: unit, item, at, end_at, bars, failed).
    A refusal whose cause ends by itself books no run: the next tick tries again. -> True when it started."""
    mod, s = row["mod"], st["mods"][row["mod"]]
    plan = row["bar_text_repair"]
    entry = next((e for e in s.get("blind_auto") or [] if isinstance(e, dict) and e.get("unit") == plan["look_unit"]
                  and e.get("cycle") == row.get("cycle")), None)
    name = (entry or {}).get("text_repair_item") or fit_name(BTR.item_words(mod), known)
    prov = row.get("provider") if row.get("whole_job") else None
    text = None
    if not name:
        text = "no free item name for the bar-text repair run"
    elif not (entry or {}).get("text_repair_item"):
        title = ("%s: restate the flawed bar text of %s that card look %s classed (filed by the Dispatch step)"
                 % (mod, ", ".join(plan["bars"]), plan["look_unit"]))
        why = ("delegated: maturation_dispatch.py; look %s ended at %s with flawed bar texts and no other stop "
               "(bar_text_repair.py), measured %s" % (plan["look_unit"], plan["end_at"], pac(now)))
        fkw = {"provider": prov} if prov and _takes(do_file, "provider") else {}
        filed, ftext = do_file(name, title, why, **fkw)
        if filed:
            known.add(name) if isinstance(known, set) else None
            if entry is not None:
                entry["text_repair_item"] = name
        else:
            text = ftext
    unit = None
    if text is None:
        brief = BTR.brief(mod, name, {"unit": plan["look_unit"]}, {"at": plan["end_at"], "looks": plan.get("looks")},
                          plan["flaws"])
        if row.get("whole_job") and prov:
            if "whole_send" in fx:
                do_send = fx["whole_send"]
            else:
                import whole_jobs as WJ
                do_send = WJ.send
            try:
                res = send_mod_build(do_send, name, prov, brief, mod)
            except Exception as exc:  # noqa: BLE001 - never fall back to Claude
                res = {"item": name, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
            if isinstance(res, dict) and res.get("decision") == "queued":
                unit = res.get("unit") or ("whole-job:" + name)
                text = "%s whole job: %s" % (prov, res.get("why") or "queued")
            else:
                unit = None
                text = "%s whole-job send refused (%s); not falling back to Claude" % (
                    prov, (res.get("why") if isinstance(res, dict) else None) or "send refused")
        else:
            do_brief = fx.get("launch_brief") or AUT.launch_brief
            rc, text, unit = do_brief(name, brief, cfg.get("steward_model", "opus"), row["cap"], cfg.get("seat", "BENCH"),
                                      env=control_env(mod, None))
            unit = unit if rc == 0 else None
    if not unit and (AUT.wait_refusal(text) or AUT.transient(text)):
        row.update(decision="launch_wait", why="the bar-text repair run waits on a cause that ends by itself (no try "
                   "spent); the next tick tries it again: %s" % text)
        return False
    book = {"unit": unit, "item": name, "at": now, "end_at": plan["end_at"], "bars": list(plan["bars"]),
            "failed": None if unit else str(text)}
    if row.get("whole_job") and prov:
        book.update(whole_job=True, provider=prov)
    if entry is not None:
        entry["text_repair"] = book
    if unit:
        row.update(decision="launched", unit=unit, item=name, why=text)
        return True
    row.update(decision="launch_failed", why=str(text), need="%s: the bar-text repair run of look %s did not start "
               "(%s); never retried on its own" % (mod, plan["look_unit"], text))
    return False


def card_look_entry(row, now, unit):
    """-> the blind_auto book entry of a card look the tick launched (unit None: it did not start). A relaunch carries
    the units before it: killed_before (retriable) and stopped_before (look_retriable) count its tries."""
    prior = row.get("retry_of") or {}
    entry = {"cycle": row["cycle"], "visit_id": row.get("visit_id"), "at": now, "program_look": True}
    for key in ("killed_before", "stopped_before", "text_repaired"):
        if prior.get(key):
            entry[key] = list(prior[key])
    if row.get("retry_text"):   # the bars a repair run read: a second flawed text on one of them stops (BTR.route)
        entry["text_repaired"] = sorted(set(entry.get("text_repaired") or []) | set(row["retry_text"]["bars"]))
    kind = row.get("retry_kind")
    if prior.get("unit") and kind in ("killed", "stopped") and not (
            kind == "stopped" and (row.get("retry_wait") or row.get("retry_text"))):
        key = kind + "_before"
        entry[key] = list(entry.get(key) or []) + [prior["unit"]]
    if unit:
        entry.update(unit=unit, cap_tokens=row.get("cap"))
    return entry


def decide_void_resume(cfg, s, f, row, put, n, vid, account, live_total, releases=None, fx=None):
    """Blind cycle n's newest booked judge run was VOIDED (maturation.blind_facts owed "resume"): it gave no verdict,
    so its exit block is interim and nothing is handed to the Conductor. The SAME judge resumes its own session
    (row["judge_resume"]: its ledger run, session and unit); with no session, or one at or past
    holder_context_ceiling_tokens, a fresh judge opens the cycle (row["judge_fresh"]). It is the cycle's own run, not a
    new automatic cycle, and it is past the certificate (which gates a cycle's opening); a blind run that started
    after the void stops it (design/specs/2026-11-23-resume-voided-blind-judge/boundary.md). -> True to launch."""
    vr = f.get("void_run") or {}
    unit = vr.get("unit")
    entry = dict(vr.get("entry") or {})
    at = entry.get("at") if isinstance(entry.get("at"), (int, float)) else 0
    after = [u for u in f.get("blind_runs") or [] if u != unit and u not in (f.get("killed") or {})
             and isinstance((f.get("blind_run_at") or {}).get(u), (int, float)) and f["blind_run_at"][u] > at]
    if after:
        put("hand_run_seen", "blind run(s) %s worked on cycle %s after its voided judge %s" % (
            ", ".join(after), n, unit),
            "blind run(s) %s worked on cycle %s after its judge %s was voided; nothing launches: the Conductor reads "
            "what they left" % (", ".join(after), n, unit))
        return False
    sid, ctx, how = (list(f.get("void_session") or ()) + [None, None, "no session reading"])[:3]
    ceiling = modledger.config()["holder_context_ceiling_tokens"]
    if sid and isinstance(ctx, int) and not isinstance(ctx, bool) and ctx < ceiling:
        row["judge_resume"] = {"run": vr.get("run"), "session": sid, "unit": unit, "context_tokens": ctx}
        what = "resume its session %s (%d of %d context tokens; %s)" % (sid, ctx, ceiling, how)
    else:
        why = (how if not sid else "session %s at %s context tokens, at or past the %d ceiling" % (
            sid, ctx if isinstance(ctx, int) else UNM, ceiling))
        row["judge_fresh"] = {"unit": unit, "why": why}
        what = "open the cycle fresh, its session cannot be resumed: %s" % why
    if not cfg.get("blind_enabled"):
        put("blind_off", "blind_enabled is off in maturation_dispatch.json",
            "blind cycle %s's voided judge is owed its resume with nothing live; the Dispatch step's blind launches "
            "are off" % n)
        return False
    blprov = blind_provider(cfg, row["mod"])
    if row.get("judge_fresh") and blprov != DEFAULT_BUILD_PROVIDER:
        binds_on, _ = router_binds_on(fx)
        if binds_on:
            vreq = {
                "item": "mod:%s:%s" % (row["mod"], f.get("version") or "current"),
                "kind": "mod_stage",
                "mod": row["mod"],
                "stage": "blind_challenge",
                "version": f.get("version"),
                "needs": "offline",
                "provider_order": blprov,
            }
            vroute = version_route_for(s, row["mod"], f.get("version"), vreq, now=time.time(), fx=fx)
            if not vroute.get("provider"):
                put("held" if vroute.get("held") else "router_wait", vroute.get("why") or "no open route for blind cycle")
                return False
            if str(vroute["provider"]).strip().lower() != blprov:
                put("router_wait", "mod_pipeline.blind_provider is %s and the router offered %s for blind cycle (%s); "
                    "not falling back to Claude" % (blprov, vroute["provider"], vroute.get("why") or UNM))
                return False
            row["router_route"] = vroute
        else:
            avail, details = check_provider_hosts(cfg, row["mod"], blprov, fx)
            if not avail:
                stop_why = ("blind provider %s has no room and no sign-in on any permitted host (%s); "
                            "not falling back to Claude" % (blprov, details or "no permitted host signed in"))
                row["provider_stop"] = {"mod": row["mod"], "provider": blprov,
                                        "key": "nosignin|blind|%s|%s" % (row["mod"], blprov), "why": stop_why}
                put("provider_unavailable", stop_why, stop_why)
                return False
        row.update(cap=0, visit_id=vid, retry_of=entry, void_run=unit, provider=blprov, whole_job=True)
        put("launch", "blind cycle %s: its judge %s was voided (%s), so its exit block is interim, no verdict; "
            "%s, sending to %s as a whole job" % (n, unit, vr.get("void") or vr.get("class"), what, blprov))
        return True
    cap = cfg.get("blind_cap_tokens")
    if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
        put("no_cap", "the settings have no positive blind_cap_tokens; no judge launches without a cap")
        return False
    if reserve_refused(cfg, f, row, put, cap, "blind_challenge", s.get("blind_auto"), s, releases, killed=unit):
        return False
    if not account[0]:
        put("account_hold", account[1])
        return False
    if row.get("beside"):
        # A look beside a live builder run rides on its run's slot under the machine load line (report_cards.admit_look_slot)
        if f.get("machine_load") is not None:
            adm = RC.admit_look_slot(row["mod"], row["beside"], cfg.get("max_live", 2), live_total,
                                     f["machine_load"], cfg.get("load_cfg"))
            if not adm["admit"]:
                put("load_wait", adm["why"])
                return False
    elif no_slot(cfg, live_total, put):
        return False
    row.update(cap=cap, visit_id=vid, retry_of=entry, void_run=unit)
    put("launch", "blind cycle %s: its judge %s was voided (%s), so its exit block is interim, no verdict; %s (%s)" % (
        n, unit, vr.get("void") or vr.get("class"), what, account[1]))
    return True


# The Needs Conductor line after a visit whose exit is not met (RIMMANDRAKE_REFUSE_OWN_MOD_HANDOFF_DRIVER_RENAMED_NOTHING;
# the owner, 2026-11-25: "I want Option (3) absolutely."; maturation.FIX_IN_SITTING_RULE). selftest_wrong_check_fixed_in_sitting.py.
INGAME_NOT_MET = (
    "in-game visit %s ended, exit not met (%s); nothing more launches on it: the Conductor reads %s. Only two kinds of "
    "line go down a road back, each with its red deciding test or its open hunt item: a mod fault whose cause stays "
    "unknown after a sincere attempt by the driver (its row names each thing tried), and an undecided bar. A mod fault "
    "with a known fix that the driver left is a defect of that visit: the next act is a run that fixes it on a free game "
    "(red test first, then the checks that the fix touches), not a road back. A wrong check or scene never goes back")


SHARE_MIN_CHECKS = 2    # with one undecided check the live driver keeps it: a share would run the same check twice


def share_checks(f, s, vid, game):
    """-> (the checks a share run on GAME takes, None) or (None, why none). The candidates are the visit's checks to run
    (to_run, in order) with no PASS or FAIL row of this visit (visit_decided), less those the test lane takes by their
    own script (lane_scripts), those his full list needs when GAME is not ArchBig (full_list), the saved-range visits
    (range_visit) when the range is not COMPLETE on GAME (range_host), and those an earlier share of this visit holds. The share takes the last half of them: the driver walks to_run from its start."""
    run, done = f.get("to_run"), f.get("visit_decided")
    if not isinstance(run, list) or not isinstance(done, list):
        return None, "could not look at the visit's checks or rows (%s)" % (f.get("share_facts_error") or "not read")
    held = {c for x in s.get("ingame_share") or [] if x.get("visit_id") == vid for c in x.get("checks") or []}
    skip = set(done) | set(f.get("lane_scripts") or []) | held | (set(f.get("full_list") or []) if game != "a" else set())
    off_range = []
    if f.get("range_host") != _GN.show(game):     # the saved range is not COMPLETE on this game: its visits refuse here
        off_range = [k for k in run if k in set(f.get("range_visit") or []) and k not in skip]
        skip |= set(off_range)
    cands = [k for k in run if k not in skip]
    if len(cands) < SHARE_MIN_CHECKS:
        return None, "%d undecided check(s) %s could run: the driver keeps %s%s" % (
            len(cands), _GN.show(game), "it" if len(cands) == 1 else "them",
            "; %d saved-range check(s) need the range COMPLETE on %s (it is on %s)" % (
                len(off_range), _GN.show(game), f.get("range_host") or "no game") if off_range else "")
    return cands[-(len(cands) // 2):], None


def decide_share(cfg, s, f, row, put, now, account, live_total, drivers, bridge, releases, games_of, live, fx=None):
    """While the visit's own driver is live, a free game takes a share of the visit's undecided checks -> True with
    row["share"] {game, checks, visit_id, visit, beside} (and row game, cap), else False with row["share_why"] said in
    the row's why. Page design/specs/2026-11-28-visit-share-free-game/boundary.md (item
    RIMMANDRAKE_SPREAD_VISIT_CHECKS_THREE_GAMES_IDLE_ONE_DRIVES_FORTY: ArchSmall sat FREE while FlowWorks visit 14 ran its
    checks one by one on ArchBig, 2026-11-28). A share runs only while the visit has its record open (owed `exit not
    met` or `no exit block`), only beside in-game runs (never beside a writer), at most one automatic share per game per
    visit, on a free game (pick_game), inside the run slots, the account and the stage ceiling (or as a whole job under
    router.launch_providers['maturation.in_game_share'] / mod_pipeline.in_game_provider), with ingame_share on."""
    def no(why):
        row["share_why"] = why
        row["why"] = "%s; share: %s" % (row.get("why") or "", why)
        return False
    if cfg.get("ingame_share") is not True:
        return no("off (ingame_share is not true in maturation_dispatch.json)")
    if not cfg.get("ingame_enabled"):
        return no("in-game launches are off (ingame_enabled)")
    if f.get("owed") not in ("exit not met", "no exit block"):
        return no("the visit has no open record yet (owed %s)" % f.get("owed"))
    other = [u for u in live if u not in (f.get("ingame_live") or [])]
    if other:
        return no("a run that is not an in-game driver is live on the mod (%s)" % ", ".join(other))
    if not [u for u in live if u not in (f.get("share_live") or [])]:
        return no("only share runs are live on the visit: its driver ended, and the steward reads the visit")
    gd = game_deploy_running(s)
    if gd:
        return no("the deploy unit %s runs" % gd.get("unit"))
    mod = f.get("mod")
    shprov = kind_provider(cfg, "maturation.in_game_share", mod)
    use_whole = shprov != DEFAULT_BUILD_PROVIDER
    agy_model = None
    if use_whole:
        ok_br, _bdec, bwhy, agy_model, pstop = _check_agy_bridge_route(cfg, mod, shprov, now, fx, kind="in_game_share")
        if not ok_br:
            if pstop:
                row["provider_stop"] = pstop
            return no(bwhy)
    else:
        if not account[0]:
            return no("account: %s" % account[1])
        cap = cfg.get("ingame_cap_tokens")
        if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
            return no("no positive ingame_cap_tokens")
        if live_total is None or live_total >= int(cfg.get("max_live", 2)):
            return no("no run slot (%s live, the most is %s)" % (live_total, cfg.get("max_live", 2)))
        # the share's run starts on this machine, beside the game: at the load line its launch is refused, and a deploy
        # before a refused launch holds the game for nothing (2026-12-13: three deploys of one share in 14 min)
        ml = f.get("machine_load")
        if isinstance(ml, dict):
            import machine_line as MLN
            try:
                over, lwhy = MLN.over_line(ml, cfg.get("load_cfg"))
            except (KeyError, TypeError, ValueError):       # a reading with a field missing gives no verdict
                over, lwhy = None, None
            if over:
                return no("this machine is at its load line, so the share's launch would wait; no deploy before it (%s)"
                          % lwhy)
    n, vid = f.get("visit"), "%s#%s" % (f.get("version"), f.get("visit"))
    held = held_games(drivers, games_of)
    games = (cfg.get("game_instances") or ["a"]) if (bridge is None or M.takes_game(bridge)) else ["a"]
    if use_whole:
        games = [g for g in games if not _GN.elsewhere(g)]
    # one automatic share per game per visit: a share that ended (or failed to start) is never relaunched by itself
    # on that game, so a share that dies cannot spin a launch every tick
    only = {x.get("game"): "a share of visit %s ran on it (%s)" % (n, x.get("unit") or x.get("failed") or "-")
            for x in s.get("ingame_share") or [] if x.get("visit_id") == vid and not x.get("wait")}
    gd = s.get("game_deploy") if isinstance(s.get("game_deploy"), dict) else {}
    if gd.get("kind") == "share" and str(gd.get("key") or "").startswith(vid + "@") and gd.get("game") in games:
        games = [gd["game"]] + [g for g in games if g != gd["game"]]     # the game its copy was deployed to first
    games, left = deploy_first_games(cfg, f.get("mod"), games)
    game, whys = (pick_game(dict(cfg, game_instances=games), bridge, "%s in-game visit %s share" % (f.get("mod"), n),
                            held, only=only) if games else (None, []))
    whys = left + whys + list(cfg.get("_unplaced") or [])
    if not game:
        return no("no game is free: %s" % "; ".join(whys))
    checks, why = share_checks(f, s, vid, game)
    if not checks:
        return no(why)
    if not use_whole:
        sink = []
        if reserve_refused(cfg, f, row, lambda d, w, need=None: sink.append(w), cap, "in_game",
                           [x for x in s.get("ingame_auto") or [] if x.get("visit_id") == vid]
                           + [x for x in s.get("ingame_share") or [] if x.get("visit_id") == vid], s, releases):
            ceiling_free_game(cfg, row, "in_game", cap, game, checks, releases)      # one RAISE FIRST line (raise_ceilings)
            return no("the stage ceiling: %s" % "; ".join(sink))
    sk = "%s@%s" % (vid, game)
    import whole_jobs as WJ
    if use_whole:
        row.update(cap=0, visit_id=vid, game=game, whole_job=True, provider=shprov, model=agy_model, host=WJ.ARCH,
                   share={"game": game, "checks": checks, "visit_id": vid, "visit": n, "beside": list(live), "key": sk})
    else:
        row.update(cap=cap, visit_id=vid, game=game, share={"game": game, "checks": checks, "visit_id": vid, "visit": n,
                                                            "beside": list(live), "key": sk})
    ended = game_deploy_ended(cfg, f.get("mod"), s, "share", sk)
    if cfg.get("_deploy_unit") and not ended:
        row["game_deploy_start"] = True
        put("launch", "in-game visit %s: a share of %d undecided checks (%s) for %s beside %s; its game copy is read and "
            "deployed first, in its own unit" % (n, len(checks), ", ".join(checks), _GN.show(game), ", ".join(live)))
        return True
    if ended:
        row["game_repaired"] = ended
    if use_whole:
        put("launch", "in-game visit %s: a share of %d undecided checks (%s) on %s beside %s, sending to %s (%s on "
            "Archmagi) as a whole job" % (n, len(checks), ", ".join(checks), _GN.show(game), ", ".join(live), shprov, agy_model))
    else:
        put("launch", "in-game visit %s: a share of %d undecided checks (%s) on %s beside %s (%s)" % (
            n, len(checks), ", ".join(checks), _GN.show(game), ", ".join(live), account[1]))
    return True


def decide_ingame(cfg, s, f, row, put, now, account, live_total, drivers, bridge, releases=None, games_of=None, fx=None):
    """One decision for an advancing mod at in-game acceptance -> True to launch its live driver. At most
    ingame_auto_runs_per_visit (1) automatic runs per visit (keyed by the version and the visit number), one live-game
    driver per game across all mods (drivers: the live in-game runs; games_of: the game each drives, a when unknown),
    only on a FREE game (pick_game: no live driver on it, its own bridge takeable), set as row["game"], and only with
    ingame_enabled true (it ships false: the Conductor runs the first visit by hand). Every ended visit is a Needs
    Conductor line; the program never advances and never takes the bridge itself. Under mod_pipeline.in_game_provider
    (or router.launch_providers['maturation.in_game_visit']) = gemini, routes to Archmagi with a runnable claude- model
    of 'agy models' outside Claude slots, waiting (never failing) when the agy claude+gpt 5-hour pool is short.
    An early-look fault in the open set while only the visit's drivers are live puts `batch_fix` beside them."""
    mod, n = f.get("mod"), f.get("visit")
    igprov = kind_provider(cfg, "maturation.in_game_visit", mod)
    ex = f.get("exit") or {}
    vid = "%s#%s" % (f.get("version"), n)
    ours = [x for x in s.get("ingame_auto") or [] if x.get("visit_id") == vid]
    row.update(visit=n, exit=ex.get("state"), in_game_provider=igprov)
    summ = "%s/SUMMARY.md" % ex.get("record", "the visit record")
    live = f.get("live_units")
    if not isinstance(live, list):
        put("blind", "the detached-run records could not be read; nothing launches on a blind reading",
            "the run records are unreadable, so the Dispatch step launches nothing on it")
        return False
    if f.get("whole_job_unread") and (igprov != DEFAULT_BUILD_PROVIDER
                                      or any(isinstance(x, dict) and x.get("whole_job") for x in ours)):
        put("blind", "the whole-job records could not be read (%s); nothing launches on a blind reading"
            % f["whole_job_unread"],
            "the whole-job records are unreadable (%s), so the Dispatch step launches nothing on it"
            % f["whole_job_unread"])
        return False
    # the visit waits for every run that changes the mod's files, and for no read-only run (visit_first.py, line 5)
    ro = set(f.get("read_only_units") or ())
    writers = [u for u in f.get("visit_writers") or [] if u not in live]
    live = [u for u in live if u not in ro] + writers
    if live and set(live) <= builder_units(s) and f.get("owed") == "exit met":
        # a stage is a report card: the builder run goes on across the cards, and a met exit is read beside it, so
        # the program completes the card while the run lives (RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT)
        row["beside"], live = list(live), []
    blocking = (f.get("open_set") or {}).get("blocking") or []
    drivers_only = [u for u in live if u not in (f.get("ingame_live") or [])] == []
    if live and drivers_only and any(x.get("source") == "early_look" for x in blocking):
        # his card of 10:55 PM PST 2026-12-04 ("Same-day fix, no hold"; item
        # RIMMANDRAKE_START_EARLY_LOOK_FAULT_FIX_THE_SAME_DAY_NO_HOLD): a fault he named at an early look starts its fix
        # now, beside the live driver, not after its pass ends (2026-12-04: 14.5 h). The pass goes on and a fix that
        # lands later re-runs only the scenes it touches. Once the fix is live it is a writer: no share starts.
        row["open_set"] = [x["ref"] for x in blocking]
        row["beside"] = list(live)
        put("batch_fix", "%s; the batch fix starts beside %s, in-game visit %s's live driver" % (
            f.get("batch_fix") or M.batch_fix_text(n, f.get("open_set") or {}), ", ".join(live), n),
            "in-game visit %s's driver %s is live on the deployed build: do not deploy, and do not take its game; "
            "fix and land offline, and the visit then re-runs only the scenes your change touches" % (
                n, ", ".join(live)))
        return False
    if live:
        wy = f.get("visit_writer_why") or {}
        put("live", "%s is live on it (in-game visit %s)" % (", ".join(
            "%s (%s)" % (u, wy[u]) if u in wy else u for u in live), n))
        # the live runs are the named wait: a writer is not in live_units, so unnamed, the classifier read 'waiting on
        # nothing running' and called the mod stalled while a fast add worked (OPS_MATURATION_MOD_STALLED_KHOT_RRON)
        row["waits_on"] = ", ".join(live)
        # a free game takes the visit's undecided checks beside the live driver (decide_share)
        return decide_share(cfg, s, f, row, put, now, account, live_total, drivers, bridge, releases, games_of, live, fx=fx)
    if ro:
        row["read_only_beside"] = sorted(ro)
    whole_queued = f.get("whole_queued") or []
    if whole_queued:
        q = whole_queued[0]
        qprov = q.get("provider") or (igprov if igprov != DEFAULT_BUILD_PROVIDER else steward_provider(cfg, mod))
        qwhy = q.get("why") or "waiting for pickup"
        put("whole_job_queued", "%s whole job for %s is queued for room (%s); not falling back to Claude" % (
            qprov, q.get("item"), qwhy))
        row["waits_on"] = "the queued %s whole job %s (room: %s)" % (qprov, q.get("item"), qwhy)
        return False
    gd = game_deploy_running(s)
    if gd:      # its game copy is half written: no exit is read from it, and nothing launches
        row["waits_on"] = "%s (zero-token deploy of its game copy)" % gd["unit"]
        game_deploy_live(put, gd, "in-game visit %s" % n)
        return False
    le, settle = f.get("last_end"), float(cfg.get("settle_s", 180))
    if f.get("owed") != "exit met" and isinstance(le, (int, float)) and 0 <= now - le < settle:
        put("settling", "a run ended %d s ago; in-game visit %s is read %d s after the end, not before" % (
            now - le, n, settle))
        return False
    owed = f.get("owed")
    if owed == "blocked":
        b = "; ".join(f.get("blocked") or [])
        put("held" if "hold" in b else "blocked", b)
        return False
    stamp = ((ex.get("build_match") or {}).get("walk") or {}).get("deploy_stamp")
    forecast = (" Dispatch used the last composed deploy's build. Verify the current build with maturation.py next %s."
                % mod) if stamp else ""
    if owed == "exit met":
        put("exit_met", "in-game visit %s: exit met (%s)" % (n, (ex.get("why") or ["-"])[0]),
            "in-game visit %s: exit met (a program's reading of %s, its build match counting every check on the walk "
            "build); the steward reads it and confirms: maturation.py advance %s --to pre_human --steward-confirms "
            "\"...\" (a Conductor step; the program never advances)"
            % (n, summ, mod) + forecast)
        return False
    if owed == "exit not met":
        failed = M.reasons_said(ex.get("why"))
        op = [x["ref"] for x in (f.get("open_set") or {}).get("blocking") or []]
        put("exit_not_met", failed, INGAME_NOT_MET % (n, failed, summ) + forecast + (
            " The mod's open set is open too (%s): the fixer of this road back takes it with the visit's lines, in one "
            "run, before the next judging." % "; ".join(op) if op else ""))
        return False
    mine = [x for x in ours if x.get("visit") == n]
    last = mine[-1] if mine else None
    retry, retry_kind = None, None
    if last and last.get("whole_job"):
        wj_rec = (f.get("whole_by_item") or {}).get(last.get("item")) if last.get("item") else None
        if isinstance(wj_rec, dict) and wj_rec.get("state") == "whole_returned":
            w_out = str(wj_rec.get("outcome") or "").strip().lower()
            if wj_rec.get("never_started"):
                retry, retry_kind = last, "never_started"
            elif w_out in ("void", "killed") and AUT.tries_left(cfg, mod, len(last.get("killed_before") or []) + 1):
                retry, retry_kind = last, "killed"
    if not retry and last and retriable(cfg, last, f.get("killed"), mod):
        retry, retry_kind = last, ("killed" if last.get("unit") else None)
    resume = bool(retry and retry.get("unit") and retry_kind == "killed")     # a killed driver's half-written visit is resumed, not unfinished
    # the visit's driver that ended with no game in its life (left_open_continue.no_game) ended on a system failure: it
    # spends no trial and stops nothing, and the driver is launched again when a game is free (boundary
    # 2026-12-13-tick-carries-stopped-visit-on, a-first-driver-that-had-no-game-is-a-system-failure)
    ng = (f.get("no_game") or {}).get(last.get("unit")) if last and last.get("unit") and not last.get("failed") else None
    if not retry and owed == "run" and isinstance(ng, dict) and ng.get("why"):
        retry, retry_kind = last, "no_game"
        row["no_game"] = ng["why"]
    if owed == "no exit block" and not resume and not mine and ex.get("no_summary") is True:
        # a visit folder is a driver's unfinished visit only when a driver ran on it: with no SUMMARY.md and no launch
        # of this tick for the visit, other writers' files (a ticket's visit-row rows, its scripts/ and evidence/)
        # are no driver's record, so its driver is owed (RIMMANDRAKE_A_VISIT_FOLDER_THAT_ONLY_A_TICKET_S_VISIT:
        # Pyrelands visit 2 paused with 42 checks unrun, 2026-12-11). Once this tick launched it, `mine` holds the
        # launch and a driver that again leaves no SUMMARY.md pauses below: never a second launch. A hand driver that
        # ran on the visit pauses at hand_run_seen.
        op = f.get("open_set") or {}
        owed = "fix" if (op.get("blocking") or op.get("unread")) else "run"
        if owed == "fix" and not f.get("batch_fix"):
            f["batch_fix"] = M.batch_fix_text(n, op)
        row["unrun_visit"] = "%s has no SUMMARY.md and this tick never launched its driver" % ex.get("record")
    drv = f.get("visit_last") if isinstance(f.get("visit_last"), dict) else None
    if owed == "no exit block" and not resume and drv and drv.get("unit") and cfg.get("ingame_enabled"):
        # the visit's last driver ended with no exit block: the tick's own launch is that driver's continuation
        # step, on the machine whose record it is, and the step's own guard stops a second start (the Conductor,
        # 11:55 AM PST 2026-12-13; design/specs/2026-12-13-tick-carries-stopped-visit-on/boundary.md)
        row["carry_on"] = {"unit": drv["unit"], "item": drv.get("item"), "visit": n, "record": ex.get("record"),
                           "host": None}
        put("carry_on", "nothing is live and %s has no exit block: the tick carries on the visit's last driver %s "
            "(its continuation step)" % (summ, drv["unit"]))
        return True
    if owed == "no exit block" and not resume:
        put("visit_unfinished", "nothing is live and %s has no exit block" % summ,
            "in-game visit %s has a record (%s) with no exit block and nothing live on it; nothing launches: the "
            "Conductor reads it (and checks the game was left closed or healthy)" % (n, summ))
        return False
    if owed == "fix":
        # the open set is fixed in ONE run before the counted pass starts (owner, 2026-12-05;
        # design/specs/2026-12-05-batch-fix-before-counted-pass/boundary.md): no driver launches while it is open
        row["open_set"] = [x["ref"] for x in (f.get("open_set") or {}).get("blocking") or []]
        put("batch_fix", f.get("batch_fix") or "the open set", "in-game visit %s waits: %s; the tick launches one "
            "batch-fix run on all of it, and the visit then runs only the scenes the fix touched" % (
                n, f.get("batch_fix") or "the open set"))
        return False
    if owed != "run" and not (resume and owed == "no exit block"):
        put("blind", "in-game acceptance's state cannot be read (%s)" % owed,
            "in-game acceptance's state cannot be read (%s); nothing launches" % owed)
        return False
    hk = (f.get("host_killed") or {}).get(last.get("unit")) if last and last.get("unit") and not last.get("failed") else None
    if mine and not retry and hk and cfg.get("ingame_enabled"):
        # killed on another machine by a stop that its stop_resume carries on there: the host's carry step follows its
        # chain to the resume, or asks stop_resume (host_killed_runs); never a second driver from here
        row["carry_on"] = {"unit": last["unit"], "item": last.get("item"), "visit": n, "record": ex.get("record"),
                           "host": hk["host"]}
        put("carry_on", "the automatic in-game visit %s (%s) was killed on %s (%s): the tick carries it on through its "
            "carry step there (stop_resume resumes it with its session and bundle)" % (n, last["unit"], _GN.show_machine(hk["host"]),
                                                                                        hk["result"]))
        return True
    if mine and not retry:
        x = mine[-1]
        said = (ng or {}).get("reading") if x is last else None
        why = ("the automatic launch of in-game visit %s failed%s: %s" % (n, spent_tries(x), x.get("failed"))
               if x.get("failed") else "the automatic in-game visit %s (%s) ended and wrote no record%s" % (
                   n, x.get("unit"), " (it had a game: %s)" % said if said else ""))
        put("stopped", why, "stopped, %s; never a second automatic try" % why)
        return False
    per = PC.limit(mod, "ingame_runs_visit", int(cfg.get("ingame_auto_runs_per_visit", 1)))
    if PC.used(mod, "ingame_runs_visit", len([x for x in ours if x is not retry])) >= per:
        put("auto_spent", "the visit's %d automatic run(s) are spent" % per,
            "in-game visit %s is open and its automatic run is spent; launch it by hand: maturation.py launch %s "
            "--budget-usd <cap> --item <ID>" % (n, mod))
        return False
    hand = [u for u in f.get("ingame_runs") or [] if u not in (f.get("killed") or {})
            and not (retry_kind == "no_game" and u == retry.get("unit"))]
    # a hand run the ledger settles (its item closed with a verify since it began, every bridge it took released)
    # pauses nothing: its work is concluded and no game is left to it. The rest pause, each with the record that is
    # missing; an unread ledger (None) settles none (design/specs/2026-12-13-stage-six-pauses-records-decide/boundary.md)
    reads = f.get("hand_reads") if isinstance(f.get("hand_reads"), dict) else {}
    settled = [u for u in hand if (reads.get(u) or {}).get("settled") is True]
    hand = [u for u in hand if u not in settled]
    if hand:
        said = "; ".join("%s: %s" % (u, (reads.get(u) or {}).get("why") or (
            "the ledger could not be read" if f.get("hand_reads") is None else "no ledger reading")) for u in hand)
        put("hand_run_seen", "in-game run(s) %s worked on visit %s and wrote no visit_%s folder" % (
            ", ".join(hand), n, n),
            "in-game run(s) %s worked on visit %s since it opened and wrote no record, and the records do not settle "
            "them (%s); nothing launches: the Conductor reads what it left (and checks the game was left closed or "
            "healthy)" % (", ".join(hand), n, said))
        return False
    if settled:
        row["hand_settled"] = settled
    if reap_wait(f, retry, put, n, "in-game visit"):
        return False
    if retry_kind == "no_game" and not ng.get("returned"):
        put("launch_retry", "in-game visit %s's driver %s had no game (%s); its return is giving the clone back, then it "
            "launches again" % (n, retry["unit"], ng["why"]))
        return False
    cw = cert_wait(f, put, mod, "in_game", "in-game visit %s" % n, (cfg, s, row, now),
                   (account, live_total, releases), fx=fx)
    if cw:
        return cw == "launch"   # the offline builder on red deciders (row["cert_reds"]), a zero-token rerun
        # (row["cert_rerun_key"]), or the certificate's wait
    if not cfg.get("ingame_enabled"):
        put("ingame_off", "ingame_enabled is off in maturation_dispatch.json",
            "in-game visit %s is owed; the Dispatch step's live launches are off until the Conductor has run the first "
            "by hand (maturation.py launch %s --budget-usd <cap> --item <ID>, then ingame_enabled true)" % (n, mod))
        return False
    held = held_games(drivers, games_of)
    games = (cfg.get("game_instances") or ["a"]) if (bridge is None or M.takes_game(bridge)) else ["a"]
    if igprov != DEFAULT_BUILD_PROVIDER:
        # Bridge whole jobs run on Archmagi only (whole_jobs.allows_bridge): pick only from Archmagi games, keep every
        # hold, the machine load line, and the agy claude+gpt 5-hour pool remainder guard; skip Claude slots & account.
        import whole_jobs as WJ
        games = [g for g in games if not _GN.elsewhere(g)]
        switched = {g: w for g, w in ((g, host_switch_refusal(g)) for g in games) if w}
        drv = drivers_text([g for g in games if g not in switched])
        if games and all(g in held or g in switched for g in games):
            put("driver_busy", "an in-game run is live on every Archmagi game (%s): one live-game driver per game "
                "across all mods" % "; ".join("%s: %s" % (_GN.show(g), held.get(g) or switched.get(g)) for g in games))
            return False
        ok_br, bdec, bwhy, agy_model, pstop = _check_agy_bridge_route(cfg, mod, igprov, now, fx, kind="in_game")
        if not ok_br:
            if pstop:
                row["provider_stop"] = pstop
                put(bdec, bwhy, bwhy)
            else:
                row["waits_on"] = bwhy
                put(bdec, bwhy)
            return False
        full = full_list_only(f)
        pin_game = cfg.get("pin_game") or f.get("pin_game") or (s.get("version_route") or {}).get("game")
        binds_on, _ = router_binds_on(fx)
        if pin_game:
            pin_letter = _pin_game_letter(pin_game)
            if not pin_letter or _GN.elsewhere(pin_letter):
                put("bridge_held", "pinned game %r is not an Archmagi game for %s bridge work" % (pin_game, igprov))
                return False
            games = [pin_letter]
        only_map = dict(switched, **({g: "every check of visit %s needs his full list (%s), which %s cannot hold beside %s" % (
            n, ", ".join(full), _GN.show(g), _GN.show("a")) for g in games if g != "a"} if full else {}))
        only = only_map if only_map else None
        if binds_on:
            vreq = {
                "item": "mod:%s:%s" % (mod, f.get("version") or "current"),
                "kind": "mod_stage",
                "mod": mod,
                "stage": "in_game",
                "version": f.get("version"),
                "needs": "bridge",
                "model": agy_model,
                "provider_order": igprov,
                "pins": {"game": _GN.show(pin_game)} if pin_game else {},
            }
            vr = version_route_for(s, mod, f.get("version"), vreq, now=now, fx=fx)
            if not vr.get("provider"):
                put("held" if vr.get("held") else "router_wait", vr.get("why") or "no open route for in-game visit")
                return False
            if str(vr["provider"]).strip().lower() != igprov:
                put("router_wait", "mod_pipeline.in_game_provider is %s and the router offered %s for in-game visit (%s); "
                    "not falling back to Claude" % (igprov, vr["provider"], vr.get("why") or UNM))
                return False
            row["router_route"] = vr
            row["account"] = vr.get("account")
            vr_letter = _pin_game_letter(vr.get("game"))
            if vr_letter and not _GN.elsewhere(vr_letter):
                games = [vr_letter]
        gd = s.get("game_deploy") if isinstance(s.get("game_deploy"), dict) else {}
        ended = game_deploy_ended(cfg, mod, s, "visit", vid)
        if ended and gd.get("game") in games:
            games = [gd["game"]] + [g for g in games if g != gd["game"]]
        games, left = deploy_first_games(cfg, mod, games)
        game, whys = (pick_game(dict(cfg, game_instances=games), bridge, "%s in-game acceptance visit %s" % (mod, n),
                                held, only=only) if games else (None, []))
        whys = left + whys + list(cfg.get("_unplaced") or [])
        if not game:
            pin_note = ("WAITS FOR pinned game %s: " % _GN.show(pin_game)) if pin_game else ""
            if games:
                row["games_full"] = [_GN.show(g) for g in games]    # a game queue the tick drives (game-queue-is-driven)
            put("bridge_held", "%s%sno Archmagi game is free: %s" % (
                pin_note, "WAITS FOR %s, full list (%s): " % (_GN.show("a"), ", ".join(full)) if full else "",
                "; ".join(whys)))
            return False
        row.update(cap=0, visit_id=vid, game=game, whole_job=True, provider=igprov, model=agy_model, host=WJ.ARCH)
        if cfg.get("_deploy_unit"):
            if ended and gd.get("game") == game:
                row["game_repaired"] = ended
            else:
                row["game_deploy_start"] = True
                old = "; the deploy %s is read again: %s" % (gd.get("unit"), gd["stale"]) if gd.get("stale") else ""
                put("launch", "in-game visit %s owed: the game copy on %s is read and deployed first, in its own unit%s" % (
                    n, _GN.show(game), old))
                return True
        if retry:
            row["retry_of"] = dict(retry)
            row["retry_kind"] = retry_kind
        put("launch", "in-game visit %s owed, nothing live or recorded on it, sending to %s (%s on Archmagi) as a whole "
            "job on %s%s" % (n, igprov, agy_model, _GN.show(game), " (%s)" % "; ".join(whys) if whys else ""))
        return True
    cap = cfg.get("ingame_cap_tokens")
    if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
        put("no_cap", "the settings have no positive ingame_cap_tokens; no live driver launches without a cap")
        return False
    if bridge is None or M.takes_game(bridge):      # a waiting visit's driver may hold another machine's game too
        games = list(games) + [g for g in host_games(cfg) if g not in games]
    switched = {g: w for g, w in ((g, host_switch_refusal(g)) for g in games) if w}
    if reserve_refused(cfg, f, row, put, cap, "in_game", s.get("ingame_auto"), s, releases,
                       killed=retry["unit"] if resume else None):
        # a free game sits idle behind the spent ceiling: one RAISE FIRST line to the Conductor (raise_ceilings)
        free, _ = pick_game(dict(cfg, game_instances=games), bridge, "%s in-game acceptance visit %s" % (mod, n), held,
                            only=switched)
        if free:
            ceiling_free_game(cfg, row, "in_game", cap, free, list(f.get("to_run") or []) or ["visit %s" % n],
                              releases)
        return False
    if not account[0]:
        put("account_hold", account[1])
        return False
    drv = drivers_text([g for g in games if g not in switched])
    if all(g in held or g in switched for g in games):
        put("driver_busy", "an in-game run is live on every game (%s): one live-game driver per game across all mods; %s"
            % ("; ".join("%s: %s" % (_GN.show(g), held.get(g) or switched.get(g)) for g in games),
               steve_takes(f, mod, drv)))
        return False
    if no_slot(cfg, live_total, put):
        return False
    full = full_list_only(f)
    pin_game = cfg.get("pin_game") or f.get("pin_game") or (s.get("version_route") or {}).get("game")
    binds_on, _ = router_binds_on(fx)
    if pin_game:
        pin_letter = _pin_game_letter(pin_game)
        if not pin_letter:
            put("bridge_held", "unknown pinned game %r (games: %s)" % (pin_game, _GN.known()))
            return False
        games = [pin_letter]
    only_map = dict(switched, **({g: "every check of visit %s needs his full list (%s), which %s cannot hold beside %s" % (
        n, ", ".join(full), _GN.show(g), _GN.show("a")) for g in games if g != "a"} if full else {}))
    only = only_map if only_map else None
    if binds_on:
        vreq = {
            "item": "mod:%s:%s" % (mod, f.get("version") or "current"),
            "kind": "mod_stage",
            "mod": mod,
            "stage": "in_game",
            "version": f.get("version"),
            "needs": "bridge",
            "model": RM.cfg_model(cfg, "ingame_model"),
            "pins": {"game": _GN.show(pin_game)} if pin_game else {},
        }
        vr = version_route_for(s, mod, f.get("version"), vreq, now=now, fx=fx)
        if not vr.get("provider"):
            put("held" if vr.get("held") else "router_wait", vr.get("why") or "no open route for in-game visit")
            return False
        row["router_route"] = vr
        row["model"] = vr.get("model")
        row["effort"] = vr.get("effort")
        row["account"] = vr.get("account")
        vr_letter = _pin_game_letter(vr.get("game"))
        if vr_letter:
            games = [vr_letter]
    gd = s.get("game_deploy") if isinstance(s.get("game_deploy"), dict) else {}
    ended = game_deploy_ended(cfg, mod, s, "visit", vid)
    if ended and gd.get("game") in games:       # the game the copy was deployed to comes first
        games = [gd["game"]] + [g for g in games if g != gd["game"]]
    games, left = deploy_first_games(cfg, mod, games)
    game, whys = (pick_game(dict(cfg, game_instances=games), bridge, "%s in-game acceptance visit %s" % (mod, n), held,
                            only=only) if games else (None, []))
    whys = left + whys + list(cfg.get("_unplaced") or [])   # a live driver that no lock places is said, never defaulted
    if not game:
        pin_note = ("WAITS FOR pinned game %s: " % _GN.show(pin_game)) if pin_game else ""
        if games:
            # every game it tried is taken: the tick launches when one frees, so the in-game alarm reads a queue, not a
            # missing driver (ops_watch.ingame_visit_owed; boundary 2026-11-24-ingame-visit-owed, game-queue-is-driven)
            row["games_full"] = [_GN.show(g) for g in games]
        put("bridge_held", "%s%sno game is free: %s; %s" % (
            pin_note, "WAITS FOR %s, full list (%s): " % (_GN.show("a"), ", ".join(full)) if full else "",
            "; ".join(whys), steve_takes(f, mod, drv)))
        return False
    row.update(cap=cap, visit_id=vid, game=game)
    if cfg.get("_deploy_unit") and not _GN.elsewhere(game):
        # another machine's game is read and deployed by its driver there (maturation.launch_mod's brief: game-repair)
        # the visit plays a copy that was read and deployed in its own unit, never in the tick
        if ended and gd.get("game") == game:
            row["game_repaired"] = ended
        else:
            row["game_deploy_start"] = True
            old = "; the deploy %s is read again: %s" % (gd.get("unit"), gd["stale"]) if gd.get("stale") else ""
            put("launch", "in-game visit %s owed: the game copy on %s is read and deployed first, in its own unit%s (%s)" % (
                n, _GN.show(game), old, account[1]))
            return True
    if retry:
        row["retry_of"] = dict(retry)
        row["retry_kind"] = retry_kind
    put("launch", "in-game visit %s owed, nothing live or recorded on it, the visit's automatic run%s, on %s%s (%s)" % (
        n, retried(cfg, retry, mod), _GN.show(game), " (%s)" % "; ".join(whys) if whys else "", account[1]))
    return True


NAME_MAX_LEN, NAME_MAX_WORDS = 64, 9     # rimflow model's name grammar (`rimflow namecheck`); `file` only warns now
# budget: danger=an endless search on a wrong known set; ends no work: a count of names, no time
RUN_MAX = 99    # runs tried per name. Danger: an endless search on a wrong known set. Evidence: boundary page LIMITS


def nword(n):
    """-> the number as ONE name word (TWENTYTHREE, not TWENTY_THREE, which costs two of the nine words)."""
    return word(n).replace("_", "")


def mod_words(mod):
    return [w for w in re.split(r"[^A-Z0-9]+", str(mod).upper()) if w]


def short_mod(mod, room):
    """-> the mod as one word of at most `room` chars: whole when it fits, else a prefix + 4 hex of its SHA-1, so two
    long mods with one prefix still differ. None when even the hash has no room."""
    m = "".join(mod_words(mod))
    if len(m) <= room:
        return m
    if room < 4:
        return None
    return m[:room - 4] + hashlib.sha1(str(mod).encode("utf-8")).hexdigest()[:4].upper()


def _fit_one(words, run):
    tail = ["RUN", nword(run)] if run else []

    def render(ws, room=None):
        out = []
        for w in ws:
            if w.startswith("@"):
                out += mod_words(w[1:]) if room is None else [short_mod(w[1:], room)]
            else:
                out.append(w.lstrip("?"))
        return None if None in out else out + tail

    def fits(ps):
        return ps is not None and len(ps) <= NAME_MAX_WORDS and len("_".join(ps)) <= NAME_MAX_LEN

    ws = list(words)
    ps = render(ws)
    while not fits(ps) and any(w.startswith("?") for w in ws):
        del ws[max(i for i, w in enumerate(ws) if w.startswith("?"))]
        ps = render(ws)
    if fits(ps):
        return "_".join(ps)
    mod = next((w[1:] for w in ws if w.startswith("@")), None)
    if mod is None:
        return None
    full = render(ws, room=10 ** 6)
    room = len("".join(mod_words(mod))) - max(0, len("_".join(full)) - NAME_MAX_LEN)
    ps = render(ws, room=room)
    return "_".join(ps) if fits(ps) else None


def fit_name(words, known=(), runs=RUN_MAX):
    """THE tick's naming rule (RIMMANDRAKE_FIX_TICK_NAMER_RUN_THREE_NAME_TOO_LONG;
    design/specs/2026-11-20-tick-names-never-refused/boundary.md) -> the first of the name, then the name + RUN_<N> for
    N = 2..runs, that fits rimflow's grammar (9 words, 64 chars) and is not in `known`; None past `runs`.
    words: the name's words in order. "?W" may be dropped, "@Mod" is the mod; every other word is always kept. A
    candidate too long drops its "?" words right to left, then shortens the mod (short_mod). The old namers cut the
    base and added _RUN_<N> unchecked: GimmeSomeSlack's ..._VISIT_ONE_FAILURES_BACK_RUN_THREE was 66 chars and was
    refused three times (2026-11-20, about 11 PM PST)."""
    for run in [None] + list(range(2, runs + 1)):
        n = _fit_one(words, run)
        if n and n not in known:
            return n
    return None


def ingame_item_id(mod, visit, known):
    """-> a rimflow name for the live driver's item: RIMMANDRAKE_DRIVE_<MOD>_IN_GAME_ACCEPTANCE_VISIT_<N> (fit_name).
    Every name carries its visit word: the RUNNER spawn guard (model.RUNNER_INGAME_NAME) refuses a bare
    ..._IN_GAME_VISIT (2026-11-20 7:11 PM PST, Pyrelands after a clear)."""
    return fit_name(["RIMMANDRAKE", "DRIVE", "@" + mod, "IN", "GAME", "?ACCEPTANCE", "VISIT", nword(visit or 0)], known)


def share_item_id(mod, visit, known):
    """-> a rimflow name for a share run's item: RIMMANDRAKE_DRIVE_<MOD>_IN_GAME_VISIT_<N>_SHARE, then ..._SHARE_<K> for
    K = 2..RUN_MAX (a share relaunched after a void, say), the first that fits the grammar and is not in `known` (the
    fit rule of fit_name; None past RUN_MAX). Not fit_name's RUN_<K>: the 8-word base plus RUN_<K> is 10 words, so every
    second name was None and the relaunch failed "no free item name". The RUNNER spawn guard (model.RUNNER_INGAME_NAME)
    takes it as an in-game visit's name."""
    words = ["RIMMANDRAKE", "DRIVE", "@" + mod, "IN", "GAME", "VISIT", nword(visit or 0), "SHARE"]
    for k in [None] + list(range(2, RUN_MAX + 1)):
        n = _fit_one(words + ([nword(k)] if k else []), None)
        if n and n not in known:
            return n
    return None


def blind_item_id(mod, cycle, known):
    """-> a rimflow name for the judge's item: RIMMANDRAKE_JUDGE_<MOD>_BLIND_CYCLE_<N>_TESTS_FIRST (fit_name)."""
    return fit_name(["RIMMANDRAKE", "JUDGE", "@" + mod, "BLIND", "CYCLE", nword(cycle or 0), "?TESTS", "?FIRST"], known)


# ---- the acts -------------------------------------------------------------------------------------------------------

def _ingest():
    import importlib.util
    path = os.path.join(REPO, "src", "RimMandrake", "Utils", "testq", "ingest.py")
    spec = importlib.util.spec_from_file_location("maturation_dispatch_ingest", path)
    ing = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ing)
    return ing


def game_item_prose(item, title, why):
    """-> the items/<ID>.md text of a game-up item the Dispatch step files (an in-game driver or a share run): a `## refs`
    block with one confirmed `none:` line (the claim preflight's E12), and spec, verify and criteria that point at the
    brief. Pure. Page design/specs/2026-11-29-dispatch-game-item-prose/boundary.md."""
    return ("# %s\n\n%s\n\nFiled by the Dispatch step (maturation_dispatch.py): %s\n\n"
            "## refs\n"
            "none: a live run of the Maturation Pipeline; its brief (maturation.py brief) names the mod, the game, the "
            "checks and the visit folder it writes\n\n"
            "## spec\nThe brief that the launcher writes for this item (RM_BRIEF): run the checks it names on the game "
            "it names and record one row per run in the visit's rows.jsonl.\n\n"
            "## verify\n`python3 src/RimMandrake/rimflow/maturation.py next <Mod>` reads the visit's record against "
            "the files.\n\n"
            "## criteria\n- each check the brief names has a row of this run, classed when not PASS\n"
            "- the game's bridge and driver lock released at the end\n" % (item, title, why))


def write_game_item_prose(item, title, why, needs, items_dir=None):
    """Write items/<ID>.md for a game-up item when it has none (game_item_prose). -> its path, or None when nothing was
    written (another `needs`, a file that exists, or a write that failed: the claim preflight then names the repair)."""
    if needs != "game-up":
        return None
    d = items_dir or os.path.join(_ingest().REPO, "infrastructure", "state", "items")
    path = os.path.join(d, "%s.md" % item)
    if os.path.exists(path):
        return None
    try:
        with open(path, "x", encoding="utf-8") as f:
            f.write(game_item_prose(item, title, why))
    except OSError:
        return None
    return path


def _refuse_test_filing():
    """-> the refusal text when this process is a test that brought no ledger of its own, else None. A test that wants the
    effect binds RIMFLOW_LEDGER (test_process.py: a test brings its own target). Without it, file_and_publish would spawn in
    this checkout's ledger and publish_filed would push its RUNNER shard: on 2026-12-10 a fixture mod's Stage 3 ticket
    (RIMMANDRAKE_AUTOBUILD_BETA_ONE_BARS_LEFT) sat in the Workshop lane that way. Page:
    design/specs/2026-11-18-pipeline-control-surface/boundary.md."""
    import test_process
    if os.environ.get("RIMFLOW_LEDGER") or not test_process.under_test():
        return None
    return ("a test process may not file or publish in this checkout's ledger: bind a ledger of the test's own "
            "(RIMFLOW_LEDGER) or pass fx['file'] and fx['publish']; nothing filed")


def file_and_publish(item, title, why, needs="offline", spec=None, provider=None):
    """Spawn the build item as RUNNER under this item (the way ops_watch files its alarms: DISPATCHER only notes) and
    publish the RUNNER shard, under the dispatch clone's ingest lock; detached_helper refuses an item not filed on
    origin/main. A game-up item gets its items/<ID>.md (write_game_item_prose), published in the shard's commit
    (ingest.repair_prose_paths). -> (ok, text)."""
    refused = _refuse_test_filing()
    if refused:
        return False, refused
    import dispatcher as D
    lk = D.git_lock()
    if lk is None:
        return False, "ingest.lock stayed busy; nothing filed"
    try:
        ing = _ingest()
        rc, out = ing.rimflow("spawn", "--from", ITEM, "--for", "BENCH", "--needs", needs, "--name", item,
                              "--title", title, *(["--spec", spec] if spec else []),
                              *(["--provider", provider] if provider else []), "--why", why)
        if rc:
            return False, "spawn refused: %s" % out
        write_game_item_prose(item, title, why, needs)
        pub = ing.publish(1, message="ledger: maturation dispatch filed %s" % item)
        return True, "filed %s; publish: %s" % (item, str(pub))
    finally:
        lk.close()


def publish_filed(item):
    """Publish the RUNNER shard again for an item filed on an earlier tick whose publish or launch failed on a
    transient fault (a git index.lock): under the same ingest lock as file_and_publish. -> (ok, text); the launch that
    follows tells the truth if the item is still not on origin/main."""
    refused = _refuse_test_filing()
    if refused:
        return False, refused.replace("nothing filed", "nothing published")
    import dispatcher as D
    lk = D.git_lock()
    if lk is None:
        return False, "ingest.lock stayed busy; nothing published"
    try:
        return True, "publish: %s" % _ingest().publish(0, message="ledger: maturation dispatch filed %s" % item)
    finally:
        lk.close()


def known_items():
    import helper_checkpoint as HC
    return HC.known_items()


def launch_counted(cfg, s, row, now, book, where, new_item, do_file, do_publish, launch):
    """The blind and in-game act: file the item (or, retrying a launch that never started after it was filed, publish
    it again and reuse it), launch, and write ONE book entry for the cycle or visit (a retry replaces its never-started
    entry, so a retry never counts as a second run). -> (ok, item, unit, text, entry)."""
    retry = row.get("retry_of") or {}
    no_game = bool(retry) and row.get("retry_kind") == "no_game"    # a driver that had no game spent no try
    tries = int(retry.get("tries") or 1) + (0 if no_game else 1) if retry else 1
    if retry.get("item") and retry.get("filed", str(retry.get("failed") or "").startswith("filed ")):
        item, filed = retry["item"], True
        ok, text = do_publish(item)
        text = "retry %d of %s, filed earlier; %s" % (tries, item, text)
    else:
        item = new_item()
        ok, text = do_file(item) if item else (False, "no free item name")
        filed = ok
    unit = None
    if ok:
        rc, text2, unit = launch(item)
        text = "%s; %s" % (text, launch_said(text2, rc, unit))
        ok = rc == 0 and bool(unit)
    wait = not ok and AUT.wait_refusal(text)
    if wait:        # a wait spends no try: the entry keeps the tries before it
        tries = int(retry.get("tries") or 0)
    entry = dict(where, unit=unit if ok else None, item=item, at=now, cap_tokens=row.get("cap"), failed=None if ok else text,
                 tries=tries, filed=filed, never_started=not unit, tried=None if ok else tried_unit(text))
    if wait:
        entry["wait"] = True
    if not ok and cfg.get("_code"):
        entry["code"] = cfg["_code"]        # the pipeline code it failed on: retriable() tries again once it changes
    lst = s.setdefault(book, [])
    if retry:
        kb = list(retry.get("killed_before") or []) + ([retry["unit"]] if retry.get("unit") and not no_game else [])
        if kb:      # a never-started retry carries them on
            entry["killed_before"] = kb
        ngb = list(retry.get("no_game_before") or []) + ([retry["unit"]] if no_game and retry.get("unit") else [])
        if ngb:     # drivers that had no game: no kill try spent, named on the entry
            entry["no_game_before"] = ngb
        lst[:] = [x for x in lst if (x.get("unit") and x.get("unit") != retry.get("unit"))
                  or any(x.get(k) != v for k, v in where.items())]
    lst.append(entry)
    return ok, item, unit, text, entry


def share_launch(cfg, s, row, sh, now, known, do_file, do_publish, do_launch, fx=None, root=None):
    """File the share's item, launch it on its game with its checks, and book it in s["ingame_share"] (launch_counted:
    one entry per visit and game). Under router.launch_providers['maturation.in_game_share'] /
    mod_pipeline.in_game_provider = gemini, sends a whole job on Archmagi with an agy claude- model and game_lock.
    The visit's own book (ingame_auto) is not touched."""
    mod = row["mod"]
    title = ("%s Stage 6: in-game visit %s, a share run on %s for %d undecided checks beside its driver (launched by the "
             "Dispatch step)" % (mod, sh["visit"], _GN.show(sh["game"]), len(sh["checks"])))
    why = ("delegated: maturation_dispatch.py; in-game visit %s is open with %d undecided checks a free game can run "
           "(%s), its driver %s live on another game, %s free, measured %s" % (
               sh["visit"], len(sh["checks"]), ", ".join(sh["checks"]), ", ".join(sh["beside"]), _GN.show(sh["game"]),
               pac(now)))
    if row.get("whole_job"):
        import whole_jobs as WJ
        fx = fx or {}
        prov = row.get("provider") or kind_provider(cfg, "maturation.in_game_share", mod)
        item = share_item_id(mod, sh["visit"], known)
        fkw = {"needs": "game-up"}
        if _takes(do_file, "provider"):
            fkw["provider"] = prov
        ok, text = do_file(item, title, why, **fkw) if item else (False, "no free item name")
        res = None
        if ok:
            base_brief = (fx["brief"](root, mod) if "brief" in fx and root is not None
                          else M.brief_text(root or REPO, mod)[0])
            head, _, rest = base_brief.partition("\n\n")
            brief = "\n".join([head, ""] + M.share_lines(mod, sh["visit"], list(sh["checks"]), sh["game"],
                                                         list(sh.get("beside") or []))) + "\n" + rest
            brief = brief.rstrip("\n") + "\n\n" + M.game_brief(sh["game"])
            do_send = fx.get("whole_send") or WJ.send
            try:
                res = send_mod_build(do_send, item, prov, brief, mod, model=row.get("model"),
                                     host=WJ.ARCH, game=sh["game"], wake_on_end=True)
            except Exception as exc:  # noqa: BLE001 - never fall back to Claude
                res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
        sent_ok = ok and isinstance(res, dict) and res.get("decision") == "queued"
        unit = res.get("unit") if sent_ok else None
        entry = {
            "visit_id": sh["visit_id"], "visit": sh["visit"], "game": sh["game"], "checks": list(sh["checks"]),
            "unit": unit, "item": item, "at": now, "cap_tokens": 0,
            "failed": None if sent_ok else ((res.get("why") if isinstance(res, dict) else None) or text),
            "tries": 1, "filed": ok, "never_started": not sent_ok, "tried": None,
            "whole_job": True, "provider": prov, "model": row.get("model"), "host": WJ.ARCH,
            "attempt": res.get("attempt") if isinstance(res, dict) else None,
        }
        s.setdefault("ingame_share", []).append(entry)
        gd = s.get("game_deploy") if isinstance(s.get("game_deploy"), dict) else {}
        if row.get("game_repaired") and gd.get("kind") == "share":
            s.pop("game_deploy", None)
        if sent_ok:
            row.update(decision="launched", unit=unit, item=item, provider=prov,
                       why="%s; %s" % (text, res.get("why") or "queued"))
            known.add(item) if isinstance(known, set) else None
            return True
        rwhy = entry["failed"] or "whole-job send refused"
        row.update(decision="launch_failed", why=rwhy,
                   need="%s: the %s whole-job share run of visit %s on %s did not start (%s); never relaunched on that "
                        "game for this visit" % (mod, prov, sh["visit"], _GN.show(sh["game"]), rwhy))
        return False
    kw = {"repaired": row["game_repaired"]} if row.get("game_repaired") else {}
    ok, item, unit, text, entry = launch_counted(
        cfg, s, row, now, "ingame_share", {"visit_id": sh["visit_id"], "visit": sh["visit"], "game": sh["game"],
                                           "checks": list(sh["checks"])},
        lambda: share_item_id(mod, sh["visit"], known), lambda it: do_file(it, title, why, needs="game-up"), do_publish,
        lambda it: do_launch(mod, row["cap"], it, game=sh["game"], share=dict(sh), **kw))
    gd = s.get("game_deploy") if isinstance(s.get("game_deploy"), dict) else {}
    if row.get("game_repaired") and not entry.get("wait") and gd.get("kind") == "share":
        s.pop("game_deploy", None)      # used: a launch that waits keeps it for the next tick
    if ok:
        row.update(decision="launched", unit=unit, item=item, why=text)
        known.add(item) if isinstance(known, set) else None
    elif entry.get("wait"):
        row.update(decision="launch_wait", why="the share launch waits on a cause that ends by itself (no fault, no try "
                   "spent); the next tick tries it again: %s" % text)
    else:
        row.update(decision="launch_failed", why=text, need="%s: the share run of visit %s on %s did not start (%s); "
                   "never relaunched on that game for this visit" % (mod, sh["visit"], _GN.show(sh["game"]), text))
    return ok


ROLE_OF_STAGE = {"offline_build": "builder", "blind_challenge": "blind_judge", "in_game": "live_driver"}


READY_TEST = os.path.join(HERE, "acceptance", "modledger_backfill_accept.py")


def ledger_ready(root, mod):
    """-> (ready, its last line): the mod's ledger passes its backfill acceptance (plan step 3; ~0.2 s)."""
    # budget: danger=a hung ledger test holds the dispatch tick; longest=0.2s (the docstring's reading, 2026-11-16)
    r = subprocess.run([sys.executable, READY_TEST, mod], capture_output=True, text=True, timeout=300,
                       stdin=subprocess.DEVNULL, cwd=root)
    return r.returncode == 0, ((r.stdout or "").strip().splitlines() or ["no output"])[-1]


def pilot_ledger(root, mod):
    """-> True for a pilot mod (modledger.json pilot_mods) whose ledger is ready (ledger_ready): its stage runs start
    from the packet. A half-built ledger (a backfill still running) launches the old way, never from a wrong packet."""
    try:
        return (mod in (modledger.config().get("pilot_mods") or []) and bool(modledger.read(root, mod))
                and ledger_ready(root, mod)[0])
    except Exception:       # noqa: BLE001  an unreadable ledger launches the old way, never not at all
        return False


def pilot_refusal(root, mod):
    """-> why pilot_ledger refuses `mod`, in words: not a pilot, no mod ledger, or the readiness test's last line."""
    try:
        if mod not in (modledger.config().get("pilot_mods") or []):
            return "%s is not a ledger pilot" % mod
        if not modledger.read(root, mod):
            return "%s's mod ledger holds no events" % mod
        ok, line = ledger_ready(root, mod)
        return ("%s's mod ledger is ready" % mod) if ok else (
            "%s's mod ledger is not ready (%s: %s)" % (mod, os.path.relpath(READY_TEST, REPO), line))
    except Exception as e:  # noqa: BLE001
        return "%s's mod ledger could not be read (%s: %s)" % (mod, type(e).__name__, e)


def ledger_paths(root, mods):
    """-> the DISPATCH shard and every view of each mod's ledger (closed_<version>.md too: landing only the three
    fixed views left a closed view stale on origin/main, RIMMANDRAKE_LAND_EVERY_LEDGER_VIEW_CLOSED_WENT_STALE),
    repo-relative, that exist."""
    out = []
    for mod in mods:
        d = modledger.ledger_dir(root, mod)
        try:
            views = sorted(set(modledger.VIEWS) | set(os.listdir(os.path.join(d, "views"))))
        except OSError:
            views = list(modledger.VIEWS)
        for rel in ["DISPATCH.jsonl"] + ["views/" + v for v in views]:
            if os.path.exists(os.path.join(d, rel)):
                out.append(os.path.relpath(os.path.join(d, rel), root))
    return out


def origin_views(root, mods):
    """Rebuild these mods' views in the root's worktree from origin/main's shards (fetched now) plus the root's own
    DISPATCH shard, so a landed view never drops a peer's shard the root has not pulled
    (RIMMANDRAKE_FIX_DISPATCH_VIEWS_LANDED_BLIND_TO_PEER_SHARDS). No peer shard is written into the root: the shards
    are assembled in a temp dir; only the derived views are rewritten. -> None, or the refusal line (nothing landed).
    A root that is not a clone's top (a selftest) or RM_STAGE_LAND=0 is left as is. A peer landing between this fetch
    and land.sh's push is caught by land_ledger, which rebuilds and lands again (views_differ)."""
    import shutil
    import tempfile
    if os.environ.get("RM_STAGE_LAND") == "0":
        return None
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=120)
        if r.returncode != 0 or os.path.realpath(r.stdout.strip()) != os.path.realpath(root):
            return None
        f = subprocess.run(["git", "-C", root, "fetch", "-q", "origin", "main"], capture_output=True, text=True,
                           # budget: class=call
                           timeout=180)
    except (OSError, subprocess.SubprocessError) as e:
        return "views not landed: fetch failed: %s: %s" % (type(e).__name__, e)
    if f.returncode:
        return "views not landed: git fetch origin main exited %d: %s" % (f.returncode, f.stderr.strip())
    try:
        tmp = tempfile.mkdtemp(prefix="dispatch_views_")
    except OSError as e:
        return "views not landed: no temp dir: %s" % e
    try:
        for mod in mods:
            d = modledger.ledger_dir(root, mod)
            rel = os.path.relpath(d, root).replace(os.sep, "/")
            ls = subprocess.run(["git", "-C", root, "ls-tree", "--name-only", "origin/main", rel + "/"],
                                capture_output=True, text=True, timeout=120)
            if ls.returncode:       # an unreadable listing is no empty ledger
                return "views not landed: cannot list origin/main:%s (git ls-tree exited %d)" % (rel, ls.returncode)
            td = modledger.ledger_dir(tmp, mod)
            os.makedirs(td)
            for name in ls.stdout.split():
                name = name.rsplit("/", 1)[-1]
                if not name.endswith(".jsonl"):
                    continue
                g = subprocess.run(["git", "-C", root, "show", "origin/main:%s/%s" % (rel, name)],
                                   capture_output=True, timeout=120)
                if g.returncode:
                    return "views not landed: cannot read origin/main:%s/%s" % (rel, name)
                with open(os.path.join(td, name), "wb") as fh:
                    fh.write(g.stdout)
            mine = os.path.join(d, "DISPATCH.jsonl")
            if os.path.exists(mine):
                with open(mine, "rb") as fh:
                    data = fh.read()
                theirs = os.path.join(td, "DISPATCH.jsonl")
                if os.path.exists(theirs):
                    with open(theirs, "rb") as fh:
                        if not data.startswith(fh.read()):
                            return ("views not landed: origin/main's %s/DISPATCH.jsonl is not a prefix of this root's "
                                    "(%s): pull before landing" % (rel, NOT_PREFIX))
                with open(theirs, "wb") as fh:
                    fh.write(data)
            if not modledger.shard_names(tmp, mod):
                continue
            vd = modledger.views_dir(root, mod)
            os.makedirs(vd, exist_ok=True)
            for name, text in modledger.render_views(tmp, mod).items():
                p = os.path.join(vd, name)
                with open(p + ".tmp%d" % os.getpid(), "w", encoding="utf-8") as fh:
                    fh.write(text)
                os.replace(p + ".tmp%d" % os.getpid(), p)
    except (OSError, subprocess.SubprocessError, modledger.ModLedgerError) as e:
        return "views not landed: %s: %s" % (type(e).__name__, e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return None


LAND_VIEW_TRIES = 3
# The DISPATCH shard has more than one writing clone: the tick, and maturation.py's stage records in a steward's or
# the Conductor's clone. So origin's copy can hold a line this root lacks (2026-11-26 4:08 AM PST: a steward's line
# made the tick's 4:11 landing refuse, and its two lines stayed unlanded for six hours).
NOT_PREFIX = "a peer clone appended to it"
SEAT_SYNC = os.path.join(os.path.dirname(HERE), "Utils", "seat_sync.py")
LEDGER_SHARD_GLOB = "design/concepts/*/ledger/DISPATCH.jsonl"
# budget: danger=a hung git fetch or reset holds the tick's state lock; evidence=seat_sync --dry-run in the dispatch
# budget: clone took 2.5 s, fetch included (2026-11-26 10:30 AM PST); ends no work: the next tick tries again
SEAT_SYNC_S = 600


def seat_sync(root):
    """Bring the root level with origin/main by seat_sync.py (a fetch, then `git reset --keep` that carries a dirty
    append-only shard on top of upstream's lines). `git pull --ff-only` refuses any dirty file that an incoming commit
    also changes, so it never moved the tick's clone past an unlanded DISPATCH line. It runs in a cgroup of its own
    (own_cgroup): its child held 240-314 MB private and up to 133 MB of file pages inside the tick's 1G limit (Archmagi,
    2026-11-29). -> seat_sync's last line."""
    try:
        p = own_cgroup.run([sys.executable, SEAT_SYNC, "--repo", root], capture_output=True, text=True,
                           timeout=SEAT_SYNC_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return "seat_sync failed: %s: %s" % (type(e).__name__, e)
    lines = (p.stdout.strip() or p.stderr.strip()).splitlines()
    return lines[-1] if lines else "seat_sync exited %d and said nothing" % p.returncode


def unlanded_ledger_mods(root):
    """-> probe_result: value(the mods whose DISPATCH shard in the root differs from HEAD, tracked and changed or new:
    lines that a refused or failed landing left behind), or could_not_look(why) when git cannot say."""
    import probe_result as PR
    import time_budget as TB
    try:
        r = subprocess.run(["git", "-C", root, "status", "--porcelain", "--untracked-files=all", "--",
                            LEDGER_SHARD_GLOB], capture_output=True, text=True, timeout=TB.CALL_S)
    except (OSError, subprocess.SubprocessError) as e:
        return PR.could_not_look("git status: %s: %s" % (type(e).__name__, e))
    if r.returncode:
        return PR.could_not_look("git status exited %d: %s" % (r.returncode, r.stderr.strip()))
    mods = set()
    for ln in r.stdout.splitlines():
        parts = ln[3:].strip().split("/")
        if len(parts) == 5 and parts[:2] == ["design", "concepts"] and parts[3:] == ["ledger", "DISPATCH.jsonl"]:
            mods.add(parts[2])
    return PR.value(sorted(mods))


def restore_deleted(root):
    """-> probe_result: value(the tracked files put back from HEAD: each one missing from the root's working tree,
    with nothing staged, that origin/main changes or deletes), or could_not_look(why) when git cannot say or put them
    back. seat_sync refuses such a path ("no merge is defined"), and the tick's clone then sat 77 behind for over
    30 min (2026-12-02 1:59 PM PST, selftest_gemini_worker_slots.py went missing, by a hand not found). A deletion
    holds no bytes, so putting HEAD's file back loses nothing, and the move then gives it origin's bytes. A file with
    any bytes of its own is never touched."""
    import probe_result as PR
    import time_budget as TB

    def git(*a):
        r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=TB.CALL_S,
                           stdin=subprocess.DEVNULL)
        if r.returncode:
            raise RuntimeError("git %s: %s" % (a[0], r.stderr.strip()))
        return [p for p in r.stdout.split("\0") if p]
    try:
        gone = set(git("ls-files", "-d", "-z"))
        if not gone:
            return PR.value([])
        gone &= set(git("diff", "--name-only", "-z", "--no-renames", "HEAD", "origin/main"))
        gone -= set(git("diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD"))
        if gone:
            import verified_pointer as VP
            gone -= VP.laid_paths(root)
            if gone:
                gone -= VP.pointer_code_paths(root, gone)
        back = sorted(p for p in gone if not os.path.lexists(os.path.join(root, p)))
        if back:
            git("checkout", "--", *back)
        return PR.value(back)
    except (OSError, subprocess.SubprocessError, RuntimeError) as e:
        return PR.could_not_look("%s: %s" % (type(e).__name__, e))


def restore_stale(root, depth=200):
    """-> probe_result: value(the dirty tracked files put back to HEAD's bytes because their bytes are an older committed
    version of the same path, one of its last `depth` versions reachable from HEAD), or could_not_look(why). Such a
    file holds no bytes of its own, but seat_sync carries it as an edit, merging the old bytes onto each new origin
    commit, so every timer of this clone runs the old code: 2026-12-04 from about 6:35 PM PST, 19 files, among them
    outside_review_lander.py at 910d66d63d and detached_helper.py at 986c987a55 under a HEAD that held both later fixes
    (RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN). A union-merged shard (only appended to), a path
    that holds the verified overlay's bytes (verified_pointer.laid_paths) and a file staged or holding bytes that no
    commit holds are never touched."""
    import probe_result as PR
    import time_budget as TB

    def git(*a, z=True):
        r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=TB.CALL_S,
                           stdin=subprocess.DEVNULL)
        if r.returncode:
            raise RuntimeError("git %s: %s" % (a[0], r.stderr.strip()))
        return [p for p in r.stdout.split("\0" if z else "\n") if p]
    try:
        dirty = set(git("diff", "--name-only", "-z", "--no-renames", "--diff-filter=M"))
        dirty -= set(git("diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD"))
        # a runner clone's overlay (verified_pointer.py: the last-verified pointer's code, laid after each sync) is the
        # pointer's committed bytes by design, not a stale file: putting HEAD's back ran unverified code until the next
        # sync laid it again, and cost a history read per overlaid path each tick (13 on Archmagi, 2026-12-05). Even if
        # rm-verified-overlay.json missed a newly-protected file (e.g. displaced commit or kill before overlay.apply(),
        # Archmagi 2026-12-09), pointer_code_paths still recognizes the pointer's bytes and leaves them untouched.
        import verified_pointer as VP
        dirty -= VP.laid_paths(root)
        if dirty:
            dirty -= VP.pointer_code_paths(root, dirty)
        back = []
        for path in sorted(dirty):
            full = os.path.join(root, path)
            if os.path.islink(full) or not os.path.isfile(full):
                continue
            attr = git("check-attr", "merge", "--", path, z=False)
            if attr and attr[0].rstrip().endswith(": union"):
                continue
            here = git("hash-object", "--", path, z=False)[0].strip()
            head = (git("rev-parse", "-q", "--verify", "HEAD:" + path, z=False) or [""])[0].strip()
            if here == head:
                continue
            if here in history_blobs(root, path, depth):
                back.append(path)
        if back:
            git("checkout", "--", *back)
        return PR.value(back)
    except (OSError, subprocess.SubprocessError, RuntimeError) as e:
        return PR.could_not_look("%s: %s" % (type(e).__name__, e))


def history_blobs(root, path, depth):
    """-> the blob ids that `path` held before and after each of its last `depth` commits reachable from HEAD, read by
    one `git log --raw` through own_cgroup.run. That log walks the clone's whole pack (237 MB peak RSS against the 11 GB
    pack of ~/rm/dispatch, 2026-12-05), and the pack pages it reads stay as page cache in the cgroup that read them;
    before, it ran in the tick's 1G cgroup, followed by one `rev-parse <commit>^:<path>` per commit
    (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG). Raises RuntimeError when git fails."""
    import time_budget as TB
    r = own_cgroup.run(["git", "-C", root, "log", "--raw", "--no-abbrev", "--no-renames", "--format=", "-n", str(depth),
                        "HEAD", "--", ":(literal)" + path], capture_output=True, text=True, timeout=TB.CALL_S,
                       stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("git log: %s" % r.stderr.strip())
    blobs = set()
    for ln in r.stdout.splitlines():
        meta = ln.split("\t", 1)[0].split()       # :<old mode> <new mode> <old blob> <new blob> <status>
        if ln.startswith(":") and len(meta) >= 4:
            blobs.update(b for b in meta[2:4] if b.strip("0"))
    return blobs


def sync_clone(root, fx=None):
    """Each applying tick, first: move the tick's clone level with origin/main (seat_sync), then land any DISPATCH
    lines a refused or failed landing left (land_ledger; its land.sh syncs the clone again after the push). Every
    timer runs from this clone, so a clone stuck behind runs old code on an old tree. -> one line for the reading.
    A root that is not a clone's top (a selftest) or RM_STAGE_LAND=0 is left as is."""
    if (fx or {}).get("sync_clone"):
        return fx["sync_clone"]()
    if os.environ.get("RM_STAGE_LAND") == "0":
        return "skipped: RM_STAGE_LAND=0"
    import time_budget as TB
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=TB.CALL_S)
    except (OSError, subprocess.SubprocessError) as e:
        return "could not look: git rev-parse: %s" % e
    if r.returncode != 0 or os.path.realpath(r.stdout.strip()) != os.path.realpath(root):
        return "skipped: %s is not a clone's top" % root
    out = []
    try:        # before the fetch: git's automatic packing never runs inside the tick's unit (clone_pack.py's page)
        import clone_pack
        wrote = clone_pack.hold(root)
        if wrote:
            out.append("hold wrote %s" % ",".join(wrote))
    except (ImportError, RuntimeError, OSError, subprocess.SubprocessError) as e:
        out.append("hold failed: %s: %s" % (type(e).__name__, e))
    stale = restore_stale(root)     # before the move: an older committed version is never carried as an edit
    if not stale.ok:
        out.append("restore_stale: %s" % stale)
    elif stale.value:
        out.append("put back HEAD's bytes in %d file(s) that held an older committed version of themselves: %s"
                   % (len(stale.value), ", ".join(stale.value[:4])))
    synced = seat_sync(root)
    if "REFUSED" in synced:
        back = restore_deleted(root)
        if not back.ok:
            out.append("restore_deleted: %s" % back)
        elif back.value:
            out.append("put back %d file(s) missing from the clone that origin changes (a deletion holds no bytes): "
                       "%s" % (len(back.value), ", ".join(back.value[:4])))
            synced = seat_sync(root)
    out.append("sync: %s" % synced)
    mods = unlanded_ledger_mods(root)
    if not mods.ok:
        out.append("unlanded lines: %s" % mods)
    elif mods.value:
        out.append("unlanded %s: %s" % (", ".join(mods.value), land_ledger(
            root, mods.value, "lines a refused or failed landing left unlanded")))
    return "; ".join(out)


def land_ledger(root, mods, what, fx=None):
    """Land the DISPATCH shard and views of these mods' ledgers (land.sh, as land_spend does). The views landed are
    rebuilt from origin/main's shards plus this root's DISPATCH shard first (origin_views). After a landing the views
    are rebuilt again from a fresh fetch: a peer shard that landed between the fetch and the push leaves them unlike
    origin's, and they land again, up to LAND_VIEW_TRIES landings (RIMMANDRAKE_REBUILD_DISPATCH_VIEWS_ON_EACH_LAND_RETRY:
    before, land.sh's retry re-landed the same views and origin read VIEW_STALE until the next Dispatch landing)."""
    if (fx or {}).get("land_ledger"):
        paths = ledger_paths(root, mods)
        return fx["land_ledger"](paths) if paths else "nothing to land"
    if (fx or {}).get("land_spend"):
        paths = ledger_paths(root, mods)
        return land_spend(root, paths, dict(fx, land_msg="modledger: %s (Dispatch step)" % what)) if paths \
            else "nothing to land"
    out = None
    for n in range(LAND_VIEW_TRIES + 1):
        refused = origin_views(root, mods)
        if refused and NOT_PREFIX in refused:   # a peer appended to the shard on origin: pull it in, ours on top
            synced = seat_sync(root)
            refused = origin_views(root, mods)
            if refused:
                refused = "%s (after seat_sync: %s)" % (refused, synced)
        if refused:
            return refused if out is None else "%s; then %s" % (out, refused)
        paths = ledger_paths(root, mods)
        if not paths:
            return out or "nothing to land"
        if out is not None:
            if not views_differ(root, paths):
                return out
            if n == LAND_VIEW_TRIES:
                return "%s; views still unlike origin's after %d landings (a peer kept landing): the next Dispatch " \
                       "landing repairs them" % (out, LAND_VIEW_TRIES)
        if (fx or {}).get("after_views"):       # the selftest's race seam: a peer lands between the fetch and the push
            fx["after_views"]()
        got = land_spend(root, paths, dict(fx or {}, land_msg="modledger: %s (Dispatch step)%s" % (
            what, "" if out is None else ", views rebuilt after a peer landing")))
        out = got if out is None else "%s; again: %s" % (out, got)
        if not str(got).startswith("PUBLISHED"):
            return out
    return out


def views_differ(root, paths):
    """-> True when these paths in the root's worktree (views just rebuilt by origin_views from a fresh fetch) differ
    from origin/main's, blob by blob (the index is never consulted: a file land.sh published through its temp index may
    be untracked here); an unreadable read is True (land again rather than leave them stale)."""
    for rel in paths:
        try:
            o = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", "origin/main:%s" % rel],
                               capture_output=True, text=True, timeout=120)
            here = os.path.exists(os.path.join(root, rel))
            w = subprocess.run(["git", "-C", root, "hash-object", "--", rel], capture_output=True, text=True,
                               timeout=120) if here else None
        except (OSError, subprocess.SubprocessError):
            return True
        if w is not None and w.returncode:
            return True
        if (o.stdout.strip() if o.returncode == 0 else None) != (w.stdout.strip() if w is not None else None):
            return True
    return False


def ledger_open(root, mod, role, brief, stage=None, now=None, fx=None, session=None, reconcile=None, remote=False):
    """A pilot holder's run begins: modledger.launch grants the lease and records run.start, and the ledger lands
    before any launch cuts the holder's clone from origin/main (RIMMANDRAKE_LAND_HOLDER_GRANT_BEFORE_LAUNCH_CLONE_BLIND:
    landed after, the clone lacks its own grant and the holder's first append is refused "lease never granted");
    -> {"brief": the packet and holder lines, then `brief`, "env": the unit's RM_MODLEDGER_WRITER/TOKEN, "run",
    "stage", "landed"}. session/reconcile: the holder session this run resumes and why it reconciles first (resume_plan),
    recorded on its run.start. remote: the run starts on another host (stage_host), whose process this machine's timer
    cannot see, so the brief always carries the renewal line (SteveDesktop had no rm-run-alive.timer, measured
    2026-11-29 4:13 AM PST)."""
    now = now or time.time()
    lease = "run-%d" % int(now)
    import run_alive    # the timer renews a detached run's lease from its process; the brief asks only while no timer lives
    by_program = run_alive.timer_live() and not remote
    out = modledger.launch(root, mod, lease, role, stage=stage, by_program=by_program, resume_session=session,
                           reconcile=bool(reconcile))
    landed = land_ledger(root, [mod], "run %s on %s granted" % (lease, mod), fx)
    return {"run": lease, "stage": out["stage"], "packet": out["brief"], "landed": landed,
            "brief": out["brief"].rstrip("\n") + (
                "" if by_program else "\n\n" + renew_line(mod, out["writer"], out["token"])) + (
                "\n\n---\n\n" + brief if brief else ""),
            "env": {"RM_MODLEDGER_WRITER": out["writer"], "RM_MODLEDGER_TOKEN": str(out["token"])}}


def renew_line(mod, writer, token):
    """-> the holder's lease-renewal instruction: a lease idle past lease_idle_minutes lapses, and every later append,
    the closing checkpoint included, is refused (GimmeSomeSlack blind cycle 5, 2026-11-16 1:03 AM PST)."""
    idle = modledger.config()["lease_idle_minutes"]
    return ("Your lease lapses after %d minutes with no append from you, and then every append is refused, your closing "
            "checkpoint included. Renew it at least every %d minutes of work (and before a long build or test):\n\n"
            "    python3 src/RimMandrake/rimflow/modledger.py append --mod %s --writer %s --token %d --kind lease.renew "
            "--subject lease" % (idle, max(5, idle * 2 // 3), mod, writer, token))


JUDGE_ME = "python3 src/RimMandrake/rimflow/modledger.py"


def judge_open(root, mod, stage=None, now=None, fx=None):
    """A blind judge's run on a pilot mod begins (spec §3.6): DISPATCH records run.start naming role blind_judge and the
    writer JUDGE.<run>; no holder lease is granted (a judge holds none, so none lapses), and the brief carries NO ledger
    packet: the judge is told nothing an earlier judge or the holder found. It writes its findings and its verdicts on
    claimed fixes to its own shard, sealed at its end (end_ledger_runs). The ledger lands before the launch, as a
    holder's grant does. -> the dict ledger_open returns, with "judge": True and "writer"."""
    now = now or time.time()
    run = "judge-%d" % int(now)
    w = "JUDGE.%s" % run
    lines = judge_lines(mod, run, stage)
    modledger.append(root, mod, "DISPATCH", "run.start", "run", run=run,
                     body={"run": run, "role": "blind_judge", "writer": w, "stage": stage,
                           "packet_tokens": modledger.tokens(lines)})
    landed = land_ledger(root, [mod], "judge run %s on %s started" % (run, mod), fx)
    return {"run": run, "stage": stage, "packet": lines, "landed": landed, "brief": lines, "judge": True,
            "writer": w, "env": {"RM_MODLEDGER_WRITER": w}}


def judge_reopen(root, mod, run, stage=None, why="", fx=None):
    """A voided blind judge resumes its own session: DISPATCH reopens the seal of its JUDGE.<run> (modledger.unseal),
    so its lines land; no new judge run starts. Its run end seals the shard again (end_ledger_runs). -> the dict
    judge_open returns, with "reopened": True."""
    w = "JUDGE.%s" % run
    lines = judge_lines(mod, run, stage)
    modledger.unseal(root, mod, run, why)
    landed = land_ledger(root, [mod], "judge run %s on %s reopened" % (run, mod), fx)
    return {"run": run, "stage": stage, "packet": lines, "landed": landed, "brief": lines, "judge": True,
            "writer": w, "env": {"RM_MODLEDGER_WRITER": w}, "reopened": True}


def void_judge_runs(s):
    """-> {ledger run: its void record} for the judge runs of one mod's Dispatch state that are VOID (their
    `ledger_runs` entry moved to `voided`, or a unit that a standing hand void names)."""
    out = {}
    hand = RV.active()
    for m in (s or {}).get("voided") or []:
        e = (m or {}).get("entry") or {}
        if m.get("book") == "ledger_runs" and str(e.get("writer") or "").startswith("JUDGE.") and e.get("run"):
            out[e["run"]] = m
    for e in (s or {}).get("ledger_runs") or []:
        if isinstance(e, dict) and e.get("unit") in hand and str(e.get("writer") or "").startswith("JUDGE."):
            out.setdefault(e["run"], {"unit": e["unit"], "void": hand[e["unit"]].get("id"), "class": "void_hand"})
    return out


def reopen_void_judge(root, st, mod, run, lines_file=None, why=""):
    """`judge-reopen MOD --run R [--lines FILE]`: a VOIDED judge's sealed shard takes its own lines. Refuses a run that
    is not void. Reopens the seal, appends from FILE only the lines whose writer is JUDGE.<run> and whose run is R
    (skipping one the shard holds already), then seals it again. -> (rc, text, [repo paths written])."""
    v = void_judge_runs(((st or {}).get("mods") or {}).get(mod))
    if run not in v:
        return 2, ("REFUSED: %s's judge run %s is not void (no voided ledger_runs entry, no standing hand void): only "
                   "a voided run's seal reopens" % (mod, run)), []
    shard = "JUDGE.%s" % run
    path = os.path.join(modledger.ledger_dir(root, mod), shard + ".jsonl")
    keep, skipped = [], 0
    if lines_file:
        for ln in open(lines_file, encoding="utf-8").read().splitlines():
            try:
                ev = json.loads(ln)
            except ValueError:
                ev = None
            if isinstance(ev, dict) and ev.get("writer") == shard and ev.get("run") == run:
                keep.append(ln)
            elif ln.strip():
                skipped += 1
    have = set(open(path, encoding="utf-8").read().splitlines()) if os.path.exists(path) else set()
    new = [ln for ln in keep if ln not in have]
    eid = modledger.unseal(root, mod, run, why or "run %s was voided (%s)" % (run, (v[run] or {}).get("void")),
                           void=(v[run] or {}).get("void"))
    if new:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("".join(ln + "\n" for ln in new))
    seal_id = modledger.seal(root, mod, run)
    bad = [x for x in modledger.lint(root, mod)[0] if str(x[1]).endswith(shard + ".jsonl")]
    paths = [os.path.relpath(p, root) for p in [path] if os.path.exists(p)] + ledger_paths(root, [mod])
    return (1 if bad else 0), ("%s: seal %s reopened (%s), %d line(s) of its own landed, %d other line(s) refused, "
                               "sealed again (%s)%s" % (
                                   shard, "was" if eid else "was not", eid or "nothing to reopen", len(new), skipped,
                                   seal_id, "; LINT: %s" % bad if bad else "")), paths


def judge_lines(mod, run, stage):
    w = "JUDGE.%s" % run
    a = "%s append --mod %s --writer %s --run %s" % (JUDGE_ME, mod, w, run)
    return "\n".join([
        "## You judge %s blind: run %s, stage %s; you write the mod ledger as `%s`" % (mod, run, stage or "-", w), "",
        "You hold no lease and are not the mod's holder. You are told nothing an earlier judge or the holder found: "
        "until your lane 1 is recorded, do not open `design/concepts/%s/ledger/` (its shards and views) and do not run "
        "`modledger.py packet`, `find`, `show` or `since` on %s." % (mod, mod), "",
        "**Discovery (blind).** Each fault you find goes in as you find it, with the precise fix you would make (it goes "
        "back to the holder fully informed):", "",
        "    %s --kind finding.open --subject finding:<NAME> --text \"<what fails>\" \\" % a,
        "      --fix \"<file: the change>\" --accept \"<command and its expected result>\" --bars <ids> "
        "--evidence <ref>", "",
        "**Verification (after your lane 1 is recorded).** Only then print the findings the holder claims fixed (each "
        "finding's text, reproduction and the claim's test, never the holder's story):", "",
        "    python3 src/RimMandrake/rimflow/maturation_dispatch.py judge-verify %s" % mod, "",
        "and rule on each, against the commit you judged:", "",
        "    %s --kind finding.verified --subject <finding> --code-sha <sha> --text \"<how you checked>\"" % a,
        "    %s --kind finding.reopened --subject <finding> --code-sha <sha> --text \"<what still fails>\"" % a, "",
        "Tests you run go in as `--kind test.run` (result, command). Your shard is sealed when your run ends: write "
        "every verdict before you stop."])


def judge_verify_text(root, mod):
    """-> `judge-verify MOD`: the mod's findings the holder claims fixed, for a judge's verification phase: each one's
    finding text, its accept command, its bars and the test the claim names, never the claim's text (the holder's
    story, spec §3.6). 'none' when there are none."""
    events = modledger.read(root, mod)
    st = modledger.reduce(events)
    tests = {}
    for e in events:
        if e.get("kind") == "finding.claimed_fixed":
            tests[e.get("subject")] = (e.get("body") or {}).get("test")
    out = ["# %s: findings claimed fixed, to verify (judge-verify)" % mod, ""]
    n = 0
    for subj, f in sorted((st.get("findings") or {}).items()):
        if f.get("status") != "claimed_fixed":
            continue
        n += 1
        out += ["- `%s` (%s; bars %s)" % (subj, f.get("class") or "-", ", ".join(f.get("bars") or []) or "none"),
                "  finding: %s" % f.get("text"), "  reproduce: %s" % (f.get("accept") or "none recorded"),
                "  the claim's test: %s" % (tests.get(subj) or "none named"),
                "  claimed at code %s" % (f.get("code_sha") or UNM)]
    out.append("" if n else "none: no finding is claimed fixed")
    return "\n".join(out) + "\n"


def ledger_after(root, st, mod, led, unit, item, now, fx=None):
    """After the launch: remember a started run for its end (end_ledger_runs), or record run.end at once for one that
    never started; land the ledger. -> one line for the launch text."""
    if unit:
        st.setdefault("mods", {}).setdefault(mod, {}).setdefault("ledger_runs", []).append(
            {"run": led["run"], "unit": unit, "item": item, "at": now, "stage": led["stage"],
             "writer": led.get("writer") or led["env"].get("RM_MODLEDGER_WRITER")})
    elif led.get("judge"):
        end_judge_run(root, mod, led["run"], "never_started")
    else:
        modledger.end_run(root, mod, led["run"], "never_started")
    land_ledger(root, [mod], "run %s on %s %s" % (led["run"], mod, "started" if unit else "never started"), fx)
    return "ledger run %s (packet %d tokens)" % (led["run"], modledger.tokens(led["packet"]))


def game_items_text(ids):
    """-> the brief's block for the spent road-back items an in-game driver carries (AUT._road_back's game_items), or ""."""
    if not ids:
        return ""
    return ("\n## Road-back items only the live game shows\n\nThis run holds the game for the owed visit. These open "
            "road-back items each had their one offline fixer run, which could not see the fault: %s. Work them on "
            "this game first: deploy, read the fault, fix it test first, and close each with its test; write a note "
            "starting LEFT OPEN: on each one that stays open. Then run the visit's owed checks on the build you "
            "leave.\n" % ", ".join(ids))


def launch_stage(root, cfg, st, mod, cap, item, now=None, fx=None, launch=None, *, cards=False, **kw):
    """The Dispatch step's stage launch. A pilot mod's run starts from its ledger (plan step 5): modledger.launch grants
    the holder lease and records run.start at the stage the mod stands at, the brief opens with the packet, then the
    stage's own brief, and the unit carries RM_MODLEDGER_WRITER=HOLDER.<lease>; a launch that never started records
    its run.end at once. Any other mod launches as before. -> (rc, text, unit)."""
    launch = launch or M.launch_mod
    stage = (M.load(root, mod) or {}).get("stage")
    cfg = MM.for_mod(cfg, mod)      # its builders' pin; the judge and the live driver keep theirs
    env = kw.pop("env", None)
    if env is None:
        env = {}
    else:
        env = dict(env)
    router_route = kw.pop("router_route", None)
    if cards and stage == "offline_build":
        env = dict(env, RM_REPORT_CARDS="1")
    model = (RM.cfg_model(cfg, "ingame_model") if stage == "in_game" else MM.judge_model(cfg)
             if stage == "blind_challenge" else RM.cfg_model(cfg, "model"))
    if isinstance(router_route, dict) and router_route.get("provider"):
        if router_route.get("model"):
            model = router_route["model"]
        if (router_route.get("account") and not router_route.get("reused")
                and same_machine(kw.get("host"), router_route.get("machine"))):
            # the account is the login of the route's machine: a run that starts elsewhere binds its own machine's
            # login, never a refusal (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_NINE). A reused route's
            # account is that machine's login when the route was chosen, maybe hours ago; the account plan may have
            # switched the login since, so the run binds the live login (RIMMANDRAKE_REPAIR_DIRECTSUN_FORM_REFUSAL_AT_THE_GATE)
            env.setdefault("RM_PICKED_ACCOUNT", str(router_route["account"]))
        env["RM_ROUTER_DECIDED"] = "1"
        env["RM_MOD_VERSION_ROUTE"] = json.dumps(router_route, sort_keys=True)
        if router_route.get("effort") and _takes(launch, "effort"):
            kw.setdefault("effort", router_route["effort"])
    jr = kw.pop("judge_resume", None)       # a voided judge's own session (decide_void_resume)
    gi = game_items_text(kw.pop("game_items", None))
    if jr and jr.get("session"):
        kw["session"] = jr["session"]
    if kw.get("share") or not pilot_ledger(root, mod):
        # a share run is never the mod's holder: the visit's driver holds the ledger lease (decide_share)
        if gi:
            kw["preface"] = (kw.get("preface") or "") + gi
        return launch(root, mod, RL.weighted_to_list_usd(cap), item, seat=cfg.get("seat", "BENCH"), model=model,
                      **(dict(kw, env=env) if env else kw))
    now = now or time.time()
    try:
        if stage == "blind_challenge" and jr and jr.get("run"):     # the same judge writes its own reopened shard
            led = judge_reopen(root, mod, jr["run"], stage=stage, why="its run %s was voided; the same judge resumes "
                               "session %s" % (jr.get("unit"), jr.get("session")), fx=fx)
        elif stage == "blind_challenge":      # a judge is never the holder: it writes JUDGE.<run>, blind (spec §3.6)
            led = judge_open(root, mod, stage=stage, now=now, fx=fx)
        else:
            led = ledger_open(root, mod, ROLE_OF_STAGE.get(stage, "holder"), "", stage=stage, now=now, fx=fx,
                              session=kw.get("session"), reconcile=kw.get("reconcile"),
                              **({"remote": True} if kw.get("host") else {}))
    except Exception as e:      # noqa: BLE001  a refused grant is a launch that never started, said in its words
        return 2, "REFUSED: %s's ledger launch failed: %s: %s" % (mod, type(e).__name__, e), None
    game = kw.pop("game", None)
    rc, text, unit = launch(root, mod, RL.weighted_to_list_usd(cap), item, seat=cfg.get("seat", "BENCH"), model=model,
                            preface=led["brief"] + gi,
                            env=dict({**env, **led["env"]}, **({"RM_GAME_INSTANCE": game} if game else {})), **kw)
    unit = unit if rc == 0 else None
    return rc, "%s; %s" % (text, ledger_after(root, st, mod, led, unit, item, now, fx)), unit


def live_units_on(root, mod):
    """-> the units maturation_now places on `mod` that are live, or UNM when the run records cannot be read."""
    try:
        g = MN.gather(root, live=True)
    except Exception as e:      # noqa: BLE001  an unreadable record is a refusal, said, never a launch
        return "%s: %s" % (UNM, type(e).__name__)
    m = next((x for x in g.get("mods") or [] if x.get("name") == mod), None)
    runs = (m or {}).get("runs", [] if m is None else UNM)
    return [r["unit"] for r in runs if r.get("live") and r.get("unit")] if isinstance(runs, list) else UNM


def pilot_launch(root, cfg, mod, why, item=None, tokens=None, fx=None, now=None):
    """`pilot-launch MOD`: start one pilot holder run from the ledger packet at the stage the mod stands at, through
    the Dispatch step's own launches (the Conductor's act, on a mod the tick has paused or not reached). Refuses a mod
    that is not a pilot, a ledger its backfill acceptance does not pass, and a mod owing nothing launchable. At a
    stage with work owed (a build, a blind cycle, a visit) it is that stage's launch for `item` (required: a filed
    item); on an open road back whose fixers are spent it is one holder run on all the open road-back items together
    (`item` or the first of them). -> (rc, text)."""
    fx = fx or {}
    now = now or time.time()
    if mod not in (modledger.config().get("pilot_mods") or []):
        return 2, "REFUSED: %s is not a pilot mod (modledger.json pilot_mods)" % mod
    ok, line = (fx.get("ready") or ledger_ready)(root, mod)
    if not ok:
        return 2, "REFUSED: %s's ledger is not ready: %s (%s)" % (mod, line, READY_TEST)
    cap = tokens or cfg["cap_tokens"]
    with state_lock():
        p = os.path.join(sdir(), "state.json")
        st = read_state(p)
        s = st.setdefault("mods", {}).setdefault(mod, {})
        # one run per mod: the tick launched GimmeSomeSlack's cycle-6 judge at 01:53 PST 2026-11-16 and a hand
        # pilot-launch started a second on the same cycle at 01:54 (RIMMANDRAKE_DISPATCH_PILOT_HOLDER_RUN_ITSELF_HAND_
        # LAUNCHED_TWICE)
        rec_of = fx.get("record") or DH.read_record
        live = [r["unit"] for r in s.get("ledger_runs") or [] if r.get("unit") and not r.get("ended")
                and (rec_of(r["unit"]) or {}).get("status") != "finished"]
        if live:
            return 2, ("REFUSED: %s already has a ledger run live (%s); one run per mod. Its end is recorded by the "
                       "tick, which launches what is owed next" % (mod, ", ".join(live)))
        brief_body, f = M.brief_text(root, mod, cap)
        stage, owed = f.get("stage"), f.get("owed")
        rb = s.get("road_back")
        opened = AUT.road_back_open(s, rb, fx.get("open_items") or (
            lambda ids, **kw: M.ledger_items_caused_by(root, ids, **kw)), mod=mod) if rb else []
        if owed == "build" or (stage in ("blind_challenge", "in_game") and owed in ("cycle", "run")):
            if not item:
                return 2, "REFUSED: %s owes %s at %s; name the filed item it runs under: --item <ID>" % (mod, owed, stage)
            if stage == "offline_build" and owed == "build":
                if "build_provider" in fx:
                    bp_val = fx["build_provider"]() if callable(fx["build_provider"]) else fx["build_provider"]
                    pcfg = dict(cfg, build_provider=bp_val)
                elif "build_provider" in cfg:
                    pcfg = cfg
                else:
                    bp_ans = read_build_provider()
                    if not bp_ans.ok:
                        return 2, ("REFUSED: mod_pipeline.build_provider could not be read (%s); not falling back to "
                                   "Claude" % bp_ans.cause)
                    pcfg = dict(cfg, build_provider=bp_ans.value if bp_ans.kind == "value" else None)
                prov = build_provider(pcfg, mod)
                if prov != DEFAULT_BUILD_PROVIDER:
                    avail, details = check_provider_hosts(pcfg, mod, prov, fx)
                    if not avail:
                        return 2, ("REFUSED: build provider %s has no room and no sign-in on any permitted host (%s); "
                                   "not falling back to Claude" % (prov, details or "no permitted host signed in"))
                    if "whole_send" in fx:
                        do_send = fx["whole_send"]
                    else:
                        import whole_jobs as WJ
                        do_send = WJ.send
                    try:
                        res = send_mod_build(do_send, item, prov, brief_body, mod)
                    except Exception as exc:  # noqa: BLE001 - never fall back to Claude
                        res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
                    if isinstance(res, dict) and res.get("decision") == "queued":
                        unit = res.get("unit")
                        rids = M.refused_ids(f)
                        rids_list = rids if isinstance(rids, list) else []
                        s["whole_job"] = {
                            "item": item, "provider": prov, "unit": unit, "attempt": res.get("attempt"),
                            "host": res.get("host"), "state": "sent" if unit else "queued", "at": now,
                            "refused": len(rids_list), "ids": rids_list,
                            "fp": f.get("bar_fp"), "fails": 0, "why": res.get("why"),
                        }
                        s.setdefault("pilot_launches", []).append({
                            "at": now, "item": item, "unit": unit or ("whole-job:" + item),
                            "why": why, "stage": stage, "provider": prov, "whole_job": True,
                        })
                        _write(p, st)
                        return 0, "LAUNCHED %s (%s whole job): %s" % (mod, prov, res.get("why") or "queued")
                    rwhy = (res.get("why") if isinstance(res, dict) else None) or "whole-job send refused"
                    return 2, "REFUSED: %s whole-job send on %s failed (%s); not falling back to Claude" % (
                        prov, item, rwhy)
            if stage in ("blind_challenge", "in_game"):
                # one judge per cycle, one driver per visit: a run the tick launched a moment ago has not written its
                # cycle_N folder yet, so "owed" still reads open (RIMMANDRAKE_GUARD_PILOT_LAUNCH_TWO_JUDGES_ONE_CYCLE)
                live = (fx.get("live_units") or live_units_on)(root, mod)
                if not isinstance(live, list) or live:
                    return 2, ("REFUSED: %s at %s: %s; a second %s on the same %s is never started (stop it first, "
                               "or wait for its end)" % (
                                   mod, stage, "run(s) %s are live on it" % ", ".join(live) if isinstance(live, list)
                                   else "the run records cannot be read (%s), so nothing launches on a blind reading" % live,
                                   "judge" if stage == "blind_challenge" else "driver",
                                   "cycle" if stage == "blind_challenge" else "visit"))
            if stage == "blind_challenge" and owed == "cycle":
                if "blind_provider" in fx:
                    bl_val = fx["blind_provider"]() if callable(fx["blind_provider"]) else fx["blind_provider"]
                    pcfg = dict(cfg, blind_provider=bl_val)
                elif "blind_provider" in cfg:
                    pcfg = cfg
                else:
                    bl_ans = read_blind_provider()
                    if not bl_ans.ok:
                        return 2, ("REFUSED: mod_pipeline.blind_provider could not be read (%s); not falling back to "
                                   "Claude" % bl_ans.cause)
                    pcfg = dict(cfg, blind_provider=bl_ans.value if bl_ans.kind == "value" else None)
                blprov = blind_provider(pcfg, mod)
                if blprov != DEFAULT_BUILD_PROVIDER:
                    avail, details = check_provider_hosts(pcfg, mod, blprov, fx)
                    if not avail:
                        return 2, ("REFUSED: blind provider %s has no room and no sign-in on any permitted host (%s); "
                                   "not falling back to Claude" % (blprov, details or "no permitted host signed in"))
                    if "whole_send" in fx:
                        do_send = fx["whole_send"]
                    else:
                        import whole_jobs as WJ
                        do_send = WJ.send
                    # A blind judge is never the holder: it opens JUDGE.<run> with zero holder packet, and its sealed
                    # Steward's decisions stay out of the brief (delegation_policy.md §4).
                    led = judge_open(root, mod, stage=stage, now=now, fx=fx)
                    raw_brief = led["brief"].rstrip("\n") + "\n\n---\n\n" + brief_body
                    handed, sealed, seal_err = prepare_blind_whole_brief(
                        mod, f.get("cycle"), now, raw_brief, use_job_sealed=_takes(do_send, "sealed_steward"))
                    if handed is None:
                        ledger_after(root, st, mod, led, None, item, now, fx)
                        return 2, seal_err
                    try:
                        res = send_mod_build(do_send, item, blprov, handed, mod, sealed_steward=sealed)
                    except Exception as exc:  # noqa: BLE001 - never fall back to Claude
                        res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
                    if isinstance(res, dict) and res.get("decision") == "queued":
                        unit = res.get("unit")
                        led_unit = unit or ("whole-job:" + item)
                        ledger_after(root, st, mod, led, led_unit, item, now, fx)
                        vid = "%s#%s" % (f.get("version"), f.get("visit_first"))
                        s.setdefault("blind_auto", []).append({
                            "visit_id": vid, "cycle": f.get("cycle"), "unit": unit, "item": item, "at": now,
                            "cap_tokens": 0, "failed": None, "tries": 1, "filed": True, "never_started": False,
                            "whole_job": True, "provider": blprov, "host": res.get("host"),
                            "attempt": res.get("attempt"),
                        })
                        s.setdefault("pilot_launches", []).append({
                            "at": now, "item": item, "unit": led_unit,
                            "why": why, "stage": stage, "provider": blprov, "whole_job": True,
                        })
                        _write(p, st)
                        return 0, "LAUNCHED %s (%s whole job): %s" % (mod, blprov, res.get("why") or "queued")
                    ledger_after(root, st, mod, led, None, item, now, fx)
                    rwhy = (res.get("why") if isinstance(res, dict) else None) or "whole-job send refused"
                    return 2, "REFUSED: %s whole-job send on %s failed (%s); not falling back to Claude" % (
                        blprov, item, rwhy)
            gkw = {}
            if stage == "in_game":      # a free game of the two, never "waiting for game" while one is free
                if "in_game_provider" in fx:
                    ig_val = fx["in_game_provider"]() if callable(fx["in_game_provider"]) else fx["in_game_provider"]
                    pcfg = dict(cfg, in_game_provider=ig_val)
                elif "in_game_provider" in cfg:
                    pcfg = cfg
                else:
                    ig_ans = read_in_game_provider()
                    if not ig_ans.ok:
                        return 2, ("REFUSED: mod_pipeline.in_game_provider could not be read (%s); not falling back to "
                                   "Claude" % ig_ans.cause)
                    pcfg = dict(cfg, in_game_provider=ig_ans.value if ig_ans.kind == "value" else None)
                igprov = kind_provider(pcfg, "maturation.in_game_visit", mod)
                if igprov != DEFAULT_BUILD_PROVIDER:
                    import whole_jobs as WJ
                    local_games = [g for g in (pcfg.get("game_instances") or ["a"]) if not _GN.elsewhere(g)]
                    game, whys = pick_game(dict(pcfg, game_instances=local_games), fx.get("bridge"),
                                           "%s in-game visit (pilot-launch)" % mod)
                    if not game:
                        return 2, "REFUSED: %s at in_game: no Archmagi game is free: %s" % (mod, "; ".join(whys))
                    ok_br, _bdec, bwhy, agy_model, _pstop = _check_agy_bridge_route(pcfg, mod, igprov, now, fx, kind="in_game")
                    if not ok_br:
                        return 2, "REFUSED: %s (%s); not falling back to Claude" % (mod, bwhy)
                    do_send = fx.get("whole_send") or WJ.send
                    led = ledger_open(root, mod, "live_driver", brief_body + "\n\n" + M.game_brief(game),
                                      stage=stage, now=now, remote=True, fx=fx)
                    try:
                        res = send_mod_build(do_send, item, igprov, led["brief"], mod, model=agy_model,
                                             host=WJ.ARCH, game=game, wake_on_end=True)
                    except Exception as exc:  # noqa: BLE001 - never fall back to Claude
                        res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
                    if isinstance(res, dict) and res.get("decision") == "queued":
                        unit = res.get("unit")
                        led_unit = unit or ("whole-job:" + item)
                        ledger_after(root, st, mod, led, led_unit, item, now, fx)
                        vid = "%s#%s" % (f.get("version"), f.get("visit"))
                        s.setdefault("ingame_auto", []).append({
                            "visit_id": vid, "visit": f.get("visit"), "unit": unit, "item": item, "at": now,
                            "cap_tokens": 0, "failed": None, "tries": 1, "filed": True, "never_started": False,
                            "whole_job": True, "provider": igprov, "model": agy_model, "host": WJ.ARCH, "game": game,
                            "attempt": res.get("attempt"),
                        })
                        s.setdefault("pilot_launches", []).append({
                            "at": now, "item": item, "unit": led_unit, "why": why, "stage": stage,
                            "provider": igprov, "model": agy_model, "game": game, "whole_job": True,
                        })
                        _write(p, st)
                        return 0, "LAUNCHED %s (%s whole job on %s, %s): %s" % (
                            mod, igprov, _GN.show(game), agy_model, res.get("why") or "queued")
                    ledger_after(root, st, mod, led, None, item, now, fx)
                    rwhy = (res.get("why") if isinstance(res, dict) else None) or "whole-job send refused"
                    return 2, "REFUSED: %s whole-job send on %s failed (%s); not falling back to Claude" % (
                        igprov, item, rwhy)
                game, whys = pick_game(cfg, fx.get("bridge"), "%s in-game visit (pilot-launch)" % mod)
                if not game:
                    return 2, "REFUSED: %s at in_game: no game is free: %s" % (mod, "; ".join(whys))
                gkw["game"] = game
            rc, text, unit = launch_stage(root, cfg, st, mod, cap, item, now, fx, launch=fx.get("launch"), **gkw)
        elif opened:
            rc, text, unit, item = road_back_holder(root, cfg, st, mod, stage, opened, item, cap, now, fx)
            if rc is None:      # refused before any launch
                return 2, text
        else:
            return 2, "REFUSED: %s owes nothing launchable at %s (%s) and has no open road-back item" % (mod, stage, owed)
        s.setdefault("pilot_launches", []).append({"at": now, "item": item, "unit": unit, "why": why, "stage": stage})
        _write(p, st)
    return (0 if unit else 1), "%s %s: %s" % ("LAUNCHED" if unit else "NOT STARTED", mod, text)


def road_back_decide(mod, f, row, put):
    """The offline build's exit is refused by the stage record's road back alone (road_back_items): its open items that
    the stage can work are the mod's work. Their holder bundle is launched by pilot_holders (the row stays `blocked`
    through the autonomy layer and carries road_back_items and road_back_at); a hold that could not be read is `blind`
    (could not look); every open item on a dated wait is `road_back_wait`, a named wait.
    design/specs/2026-11-25-tick-launches-road-back-hold/boundary.md"""
    rb = f.get("road_back_hold")
    if not isinstance(rb, dict) or rb.get("unread"):
        put("blind", "refused by road_back_items, and the road back could not look: %s; nothing launches on a blind "
            "reading" % ("; ".join(rb["unread"]) if isinstance(rb, dict) else "no reading of the hold"),
            "the road back's items could not be read (could not look), so the Dispatch step launches nothing on it")
        return
    waits = rb.get("waits") or {}
    work = [x for x in rb.get("open") or [] if x.get("id") not in waits]
    s6 = [x["id"] for x in rb.get("stage6") or []]
    later = "%s" % ("; Stage 6 work, for in-game acceptance: %s" % ", ".join(s6) if s6 else "")
    if not work:
        on = "; ".join("%s %s" % (x["id"], waits[x["id"]]) for x in rb.get("open") or [])
        put("road_back_wait", "refused by road_back_items: every open road-back item is on a dated wait (%s)%s" % (
            on, later))
        row["waits_on"] = _GN.name_text("the dated wait of %s%s" % (on, later))
        return
    ids = [x["id"] for x in work]
    row.update(road_back_items=work, road_back_at=rb.get("move_at"))
    put("blocked", "refused by road_back_items: %d open road-back item(s) the stage can work (%s)%s%s; they are the "
        "work of the mod's holder bundle" % (len(ids), ", ".join(ids), "; left out on a dated wait: %s" % ", ".join(
            "%s %s" % kv for kv in sorted(waits.items()) if kv[0] in [x["id"] for x in rb.get("open") or []])
            if any(x["id"] in waits for x in rb.get("open") or []) else "", later))


def road_back_holder(root, cfg, st, mod, stage, opened, item, cap, now, fx, game=None):
    """One pilot holder run on every open road-back item together (`opened`, [{id, needs}]), from the ledger packet:
    pilot-launch's road back, and the tick's once the fixers are spent (pilot_holders). Items only a game can show get
    no run at an offline stage, unless `game` names the free game pilot_holders picked for them (the version's offline
    Problems are spent: design/specs/2026-11-20-tick-game-only-exit/boundary.md); at Stage 6 a live-only set gets the
    live brief on the first free game (pick_game).
    -> (rc, text, unit, item); rc None is a refusal before any launch, said in its words, nothing booked. Booked in s["holder_road_back"] with
    the item set it ran on (holder_spent reads it)."""
    have = M.ledger_needs(root, [x["id"] for x in opened if not x.get("needs")])
    opened = [dict(x, needs=x.get("needs") or have.get(x["id"])) for x in opened]
    # offline stages never wait for a game: at one, an item only the game can show is Stage 6 work, given no
    # run here (RIMMANDRAKE_CLOSE_OFFLINE_STAGE_ITEMS_OFFLINE_GAME_WAS_DEMANDED)
    given = game
    game6 = [x["id"] for x in opened if x["needs"] in M.LIVE_NEEDS] if not (M.game_takeable(stage) or given) else []
    ids = [x["id"] for x in opened if x["id"] not in game6]
    if not ids:
        return None, ("REFUSED: %s stands at %s, an offline stage, and every open road-back item (%s) needs a "
                   "game: no offline run can close one, and no game was picked for them. They are Stage 6 "
                   "work; return the record there: %s" % (mod, stage, ", ".join(game6),
                                                          M.game_only_cmd(mod, game6))), None, item
    # an item a live run is working in its own <ITEM>.det is that run's: the holder neither takes its clone nor works
    # it (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_FIVE); every item busy is a wait, nothing booked
    live_on = fx.get("item_live", item_live_run)
    seen = {i: live_on(i) for i in ids}
    busy = {i: u for i, u in seen.items() if isinstance(u, str) and u}
    blind = ["%s (%s)" % (i, u) for i, u in sorted(seen.items()) if u is not None and not isinstance(u, str)]
    ids = [i for i in ids if i not in busy]
    if not ids:
        return None, ("%s every open road-back item of %s has its own live run (%s); the holder runs once they end"
                      % (M.WAIT_MARK, mod, ", ".join("%s: %s" % kv for kv in sorted(busy.items())))), None, item
    item = item if item and item not in game6 and item not in busy else ids[0]
    # at Stage 6, every open item needs the live game: the holder takes the bridge and the game, one holder at a
    # time (RIMMANDRAKE_LET_HOLDER_TAKE_BRIDGE_ALL_ITEMS_NEED_GAME)
    live = (M.game_takeable(stage) or bool(given)) and AUT.live_only(opened)
    needs_of = {x["id"]: x.get("needs") for x in opened}
    if not live and needs_of.get(item) in M.LIVE_NEEDS:
        item = next((i for i in ids if needs_of.get(i) not in M.LIVE_NEEDS), item)
    game = given if live else None
    if live and not game:   # a free game (pick_game), its bridge takeable; none free is a refusal with each reason
        game, whys = pick_game(cfg, fx.get("bridge"), "%s live holder run" % mod)
        if not game:
            return None, ("REFUSED: %s's open items all need a game and no game is free (%s); "
                          "one bridge holder per game" % (mod, "; ".join(whys))), None, item
    # the holder is the mod's one work bundle: its road back and its ready tickets with a test (work_bundle.py; design
    # design/specs/2026-11-24-work-bundles section 6); a live bundle of the mod is a wait, nothing booked
    import work_bundle as WB
    bundle, bnote, bcause = None, "", None
    try:
        extra = (fx.get("bundle_extra") or (lambda m, ex: WB.mod_members(m, ex, now)))(mod, set(ids) | set(game6) | set(busy))
        brc, bundle = WB.holder_bundle(mod, item, ids, extra, now)
        if brc:
            return None, "%s %s" % (M.WAIT_MARK, bundle), None, item
        w_items = WB.world().items if extra else {}
        bnote = WB.holder_note(bundle, w_items, WB.tests_text(extra, w_items, WB.prose_reader()) if extra else {})
    except Exception as e:  # noqa: BLE001 - could not look: the holder runs as before, and its line says so
        bundle, bcause = None, "work bundle UNMEASURED (%s: %s)" % (type(e).__name__, e)
    plan = modledger.resume_plan(root, mod)     # the holder's recorded session is resumed, not restarted
    rkw = {"session": plan["session_id"]} if plan.get("action") == "resume" and plan.get("session_id") else {}
    sprov = kind_provider(cfg, "maturation.holder_offline", mod)
    hprov_live = kind_provider(cfg, "maturation.holder_live", mod)
    use_whole_offline = (sprov != DEFAULT_BUILD_PROVIDER and not live and not rkw.get("session")
                         and needs_of.get(item) not in M.LIVE_NEEDS)
    use_whole_live = (live and hprov_live != DEFAULT_BUILD_PROVIDER and not rkw.get("session")
                      and game and not _GN.elsewhere(game))
    use_whole = use_whole_offline or use_whole_live
    wprov = hprov_live if use_whole_live else sprov
    wmodel = None
    if use_whole_live:
        ok_br, _bdec, bwhy, wmodel, _pstop = _check_agy_bridge_route(cfg, mod, hprov_live, now, fx, kind="holder_live")
        if not ok_br:
            if bundle:
                WB.holder_launched(bundle["id"], None, now, bwhy)
            return None, "%s %s" % (M.WAIT_MARK, bwhy), None, item
    try:
        led = ledger_open(root, mod, "fixer", AUT.fixer_brief(item, mod, cap, live=live) + (
            "\nReconcile first: %s.\n" % plan["why"] if plan.get("reconcile") else "") + (
            "\nThis is the mod's %sholder run: work every open road-back item together, from the packet above: %s. "
            "Close each one its acceptance test passes; a note starting LEFT OPEN: on each that is not.\n"
            % ("live " if live else "", ", ".join(ids)) + (
            "Not yours: %s need%s a game, Stage 6 work; work none of them here.\n" % (
                ", ".join(game6), "s" if len(game6) == 1 else "") if game6 else "") + (
            "\n" + M.game_brief(game) if game else "") + (
            "Not yours: %s, each worked by its own live run; work none of them here.\n" % ", ".join(
                "%s (%s)" % kv for kv in sorted(busy.items())) if busy else "") + bnote), stage=stage, now=now, fx=fx,
            session=rkw.get("session"), reconcile=plan.get("reconcile"),
            **({"remote": True} if use_whole else {}))
        if use_whole:
            import whole_jobs as WJ
            do_send = fx.get("whole_send") or WJ.send
            try:
                skw = {"model": wmodel, "host": WJ.ARCH, "game": game, "wake_on_end": True} if use_whole_live else {}
                res = send_mod_build(do_send, item, wprov, AUT.card_brief(item, led["brief"]), mod, **skw)
            except Exception as exc:  # noqa: BLE001 - treat send error as refusal, never fall back to Claude
                res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
            if isinstance(res, dict) and res.get("decision") == "queued":
                rc = 0
                unit = res.get("unit") or ("whole-job:" + item)
                text = "%s whole job: %s" % (wprov, res.get("why") or "queued")
            else:
                rc = 1
                unit = None
                text = "%s whole-job send refused (%s); not falling back to Claude" % (
                    wprov, (res.get("why") if isinstance(res, dict) else None) or "send refused")
        else:
            hmodel = RM.cfg_model(MM.for_mod(cfg, mod), "steward_model")
            rc, text, unit = (fx.get("launch_brief") or AUT.launch_brief)(
                item, MM.with_fanout(led["brief"], hmodel), hmodel, cap, cfg.get("seat", "BENCH"),
                env=dict(led["env"], **control_env(mod, stage), **({"RM_GAME_INSTANCE": game} if game else {}),
                         **({WB.ENV: bundle["id"]} if bundle else {})), **rkw)
    except BaseException as e:      # a raise leaves no `launching` bundle record: that state blocks the mod
        if bundle:
            WB.holder_launched(bundle["id"], None, now, "the holder launch raised %s: %s" % (type(e).__name__, e))
        raise
    unit = unit if rc == 0 else None
    if bundle:
        WB.holder_launched(bundle["id"], unit, now, text)
    text = "%s%s%s; %s%s" % ("live holder on %s (bridge and game allowed): " % _GN.show(game) if live else "",
                             "%s; " % plan["why"] if rkw else "",
                             launch_said(text, rc, unit),
                             ledger_after(root, st, mod, led, unit, item, now, fx),
                             "; live run UNMEASURED on %s: worked as free, the launcher's clone gate decides" % (
                                 ", ".join(blind)) if blind else "") + ("; " + bcause if bcause else "")
    if not unit and AUT.wait_refusal(text):     # a wait is no try at the items: nothing booked, the next tick decides
        return rc, text, unit, item
    st.setdefault("mods", {}).setdefault(mod, {}).setdefault("holder_road_back", []).append(
        dict({"at": now, "ids": sorted(ids), "item": item, "unit": unit, "stage": stage,
              "tried": None if unit else tried_unit(text)},
             **({"whole_job": True, "provider": wprov, **({"game": game, "model": wmodel} if use_whole_live else {})}
                if use_whole else {}),
             **({} if unit else {"failed": str(text)})))
    return rc, text, unit, item


def item_live_run(item):
    """-> the unit of a live run (launching or running) in <ITEM>.det; None when it looked and none is live; a
    probe_result could_not_look(cause) when the run records cannot be read (road_back_holder says it, and the launcher's
    own clone gate, detached_helper.hold_until_returned, still refuses a held clone, as a wait)."""
    import probe_result as PR
    try:
        return (DH.live_holders(DH.find_clone(item + ".det") or os.path.join(DH.pool_root(), "clones", item + ".det"))
                or [None])[0]
    except Exception as e:  # noqa: BLE001
        return PR.could_not_look("run records of %s.det: %s: %s" % (item, type(e).__name__, e))


def holder_spent(s, open_ids, t0=None):
    """-> why no automatic holder run goes on these open road-back items, or None. The last holder run on the road back
    (the tick's or a hand pilot-launch since it opened) ran on a set of items; it ended with those still open (the
    set did not shrink) or it never started: never a second automatic try at the same items. A run that closed every
    item of its set leaves no try on new items. A hand launch recorded
    before the set was booked counts as having run on today's open set plus its own item."""
    rb = s.get("road_back") or {}
    if not isinstance(t0, (int, float)):    # t0: the stage record's road-back move (pilot_holders on a road-back hold)
        t0 = rb.get("at") if isinstance(rb.get("at"), (int, float)) else 0
    runs = [dict(x, ids=x["ids"]) for x in s.get("holder_road_back") or [] if (x.get("at") or 0) >= t0]
    runs += [dict(x, ids=sorted(set(open_ids) | {x.get("item")}), hand=True) for x in s.get("pilot_launches") or []
             if (x.get("at") or 0) >= t0 and x.get("item") and not any(
                 abs((y.get("at") or 0) - (x.get("at") or 0)) < 1 for y in s.get("holder_road_back") or [])]
    if not runs:
        return None
    last = max(runs, key=lambda x: x.get("at") or 0)
    if not last.get("unit"):
        return "the last holder run on them (%s) never started" % last.get("item")
    if set(open_ids) < set(last["ids"]) or not set(open_ids) & set(last["ids"]):
        return None     # shrunk, or none of its items is open: it closed its set, and these are new items
    return "%sholder run %s on %s ended with them still open" % ("the hand " if last.get("hand") else "the ",
                                                                  last.get("unit"), ", ".join(last["ids"]))


def pilot_holders(root, cfg, st, facts, rows, launches, now, fx=None):
    """After the autonomy layer: a PILOT mod whose road-back fixers are spent (fixer_spent), whose ledger is ready
    (pilot_ledger) and with nothing live on it gets ONE holder run on every open road-back item together, from the
    tick (it was the Conductor's `pilot-launch` by hand on 2026-11-15/16: Explosive Knockback and FlowWorks). Another
    only once the open set has shrunk (holder_spent); within max_live and the account gate; a non-pilot is untouched.
    -> (rows, launches); a launched row carries holder_items and no aut, so execute starts it."""
    fx = fx or {}
    open_items = fx.get("open_items", lambda ids, **kw: M.ledger_items_caused_by(root, ids, **kw))
    account = fx["account"]() if "account" in fx else account_gate()
    base = occupancy(facts)
    for row in rows:
        mod = row["mod"]
        s = st.setdefault("mods", {}).setdefault(mod, {})
        # a pilot's holder runs FIRST on all the open road-back items, before any one-fixer-per-item run (the report
        # context-kept-not-reloaded, change 4: FlowWorks' road back ran a router and four fresh fixers, 2.20M of 4.20M
        # weighted spent reading the same mod again); a per-item fixer row whose holder already ran on the same set
        # keeps its fixer
        first = row.get("decision") == "fixer" and row.get("aut") == "fixer"
        # the stage record's road-back hold, the exit's only non-build refusal: its open items are the holder's work
        # (road_back_decide; RIMMANDRAKE_LAUNCH_ROAD_BACK_BUNDLE_BY_TICK_READS_BLOCKED)
        hold = row.get("decision") == "blocked" and bool(row.get("road_back_items"))
        if ((row.get("decision") != "fixer_spent" and not first or not s.get("road_back")) and not hold) or (
                facts.get(mod) or {}).get("live_units"):
            continue
        # only the launches ahead of it on the advancing list count against it: a later mod's launch is evicted by
        # prioritise, never the other way round (RIMMANDRAKE_LAUNCH_PYRELANDS_FIRST_AT_ONE_SLOT)
        planned = None if base is None else base + slots_ahead(rows, launches, mod)
        if not (fx.get("pilot") or pilot_ledger)(root, mod):
            if hold:
                no = (fx.get("pilot_why") or pilot_refusal)(root, mod)
                row["why"] = "%s; %s, so the tick runs no holder: `./pipe bundle %s --why ...` runs them by hand" % (
                    row.get("why"), no, mod)
                row["need"] = "%s: the open road-back items wait on a hand bundle (`./pipe bundle %s --why ...`): %s" % (
                    mod, mod, no)
            continue
        items = list(row["road_back_items"]) if hold else AUT.road_back_open(s, s["road_back"], open_items, mod=mod)
        # an item that cannot start (kind owed, a dated wait ahead, `pipe off item:`) gets no holder and holds no visit
        # (AUT.cannot_start_reader; RIMMANDRAKE_REPAIR_VISIT_FIRST_FIXER_RAN_BEFORE_OWED_VISIT)
        no = fx.get("cannot_start") or AUT.cannot_start_reader(now)
        items = [x for x in items or [] if not no(str((x or {}).get("id") if isinstance(x, dict) else x))]
        if not items:
            continue
        game_set = not M.game_takeable(row.get("stage")) and all((x or {}).get("needs") in M.LIVE_NEEDS for x in items)
        if game_set and row.get("decision") != "fixer_spent":
            # every item needs a game, the stage is offline and the version's own Problem fixer is owed: it goes first,
            # it may change the build the game-only items test (RIMMANDRAKE_UNPARK_FLOWWORKS_STUCK_AT_OFFLINE_STAGE_
            # EIGHT_HOURS). Once those fixers are spent no pipeline act changes the build: the items go to a free game
            # below (RIMMANDRAKE_DEFINE_BOTH_GAMES_EVERYWHERE_WAITING_SAID_AGAIN; FlowWorks sat behind one spent owner
            # look with game b free, 2026-11-20)
            continue
        ids = sorted(x["id"] for x in items)

        def put(decision, why, need=None):
            row.update(decision=decision, why=_GN.name_text(why) if isinstance(why, str) else why, aut=None)
            if need:
                row["need"] = "%s: %s" % (mod, _GN.name_text(need))
        spent = holder_spent(s, ids, row.get("road_back_at") if hold else None)
        if spent and first:
            continue        # the holder ran on this set: the per-item fixers take it from here, as before
        if spent:
            put("holder_spent", spent, "PAUSED, %s; the pipeline gives one holder run per set of open road-back items "
                "(pilot-launch %s --why ... starts another by hand)" % (spent, mod))
            continue
        sprov = kind_provider(cfg, "maturation.holder_offline", mod)
        hprov_live = kind_provider(cfg, "maturation.holder_live", mod)
        is_live_holder = game_set or (M.game_takeable(row.get("stage")) and AUT.live_only(items))
        hplan = modledger.resume_plan(root, mod) if (sprov != DEFAULT_BUILD_PROVIDER or hprov_live != DEFAULT_BUILD_PROVIDER) else {}
        is_resuming = bool(hplan.get("action") == "resume" and hplan.get("session_id"))
        use_whole_holder = (sprov != DEFAULT_BUILD_PROVIDER and not is_live_holder and not is_resuming)
        use_whole_live_holder = (is_live_holder and hprov_live != DEFAULT_BUILD_PROVIDER and not is_resuming)
        hmodel_live = None
        if use_whole_holder:
            avail_h, details_h = check_provider_hosts(cfg, mod, sprov, fx)
            if not avail_h:
                stop_why = ("steward provider %s has no room and no sign-in on any permitted host (%s); "
                            "not falling back to Claude" % (sprov, details_h or "no permitted host signed in"))
                row["provider_stop"] = {"mod": mod, "provider": sprov,
                                        "key": "nosignin|holder|%s|%s" % (mod, sprov), "why": stop_why}
                put("provider_unavailable", stop_why, stop_why)
                continue
        elif use_whole_live_holder:
            ok_br, bdec, bwhy, hmodel_live, pstop = _check_agy_bridge_route(cfg, mod, hprov_live, now, fx, kind="holder_live")
            if not ok_br:
                if pstop:
                    row["provider_stop"] = pstop
                    put(bdec, bwhy, bwhy)
                else:
                    row["waits_on"] = bwhy
                    put(bdec, bwhy)
                continue
        elif not account[0]:
            put("account_hold", account[1])
            continue
        if not (use_whole_holder or use_whole_live_holder) and no_slot(cfg, planned, put):
            continue
        game, whys = None, []
        if game_set:        # the game-only items, on the first free game: a driven game, or one taken this tick, is not
            taken = {g: u for u, g in driver_games(facts).items() if g and u in live_drivers(facts)}
            taken.update({g: u for u, g in game_deploy_drivers(st).items()})
            taken.update({g: "the visit of %s, its deploy ended there" % m
                          for g, m in (cfg.get("_deploy_first") or {}).items() if m != mod})
            taken.update({r.get("game") or r.get("holder_game"): "a launch of this tick (%s)" % r["mod"]
                          for r in rows if r["mod"] in launches and (r.get("game") or r.get("holder_game"))})
            pick_cfg = (dict(cfg, game_instances=[g for g in (cfg.get("game_instances") or ["a"]) if not _GN.elsewhere(g)])
                        if use_whole_live_holder else cfg)
            game, whys = pick_game(pick_cfg, fx.get("bridge"), "%s live holder run on its game-only road-back items" % mod,
                                   taken, hold=fx.get("hold"))
            if not game:
                put("no_game_free", "every open road-back item (%s) needs a game, %s's offline Problems are spent, and "
                    "no game is free: %s" % (", ".join(ids), mod, "; ".join(whys)))
                row.pop("need", None)   # a wait that ends by itself when a game frees: no hand is asked for
                row["waits_on"] = _GN.name_text("a free game: %s" % "; ".join(whys))
                continue
            row.pop("need", None)       # the PAUSED hold of fixer_spent is lifted: the run goes to a game
        if use_whole_holder:
            row.update(holder_items=items, cap=0, whole_job=True, provider=sprov)
            put("launch", "%s and its ledger is ready: one %s whole-job holder run on all %d open items (%s)"
                % ("its exit is refused by its road back alone (road_back_items)" if hold else
                   "its road back opened (the holder goes first, before any per-item fixer)" if first else
                   "its road-back fixers are spent", sprov, len(ids), ", ".join(ids)))
        elif use_whole_live_holder:
            import whole_jobs as WJ
            row.update(holder_items=items, cap=0, whole_job=True, provider=hprov_live, model=hmodel_live, host=WJ.ARCH,
                       **({"holder_game": game} if game else {}))
            put("launch", "%s and its ledger is ready: one %s (%s on Archmagi) whole-job live holder run on all %d open "
                "items (%s)%s" % ("its exit is refused by its road back alone (road_back_items)" if hold else
                                  "its road back opened (the holder goes first, before any per-item fixer)" if first else
                                  "every open road-back item needs a game and its offline Problems are spent",
                                  hprov_live, hmodel_live, len(ids), ", ".join(ids),
                                  " on %s" % _GN.show(game) if game else ""))
        else:
            row.update(holder_items=items, cap=MM.for_mod(cfg, mod).get("cap_tokens"),
                       **({"holder_game": game} if game else {}))
            put("launch", "%s and its ledger is ready: one holder run on all %d open items (%s)%s, nothing live on it (%s)"
                % ("its exit is refused by its road back alone (road_back_items)" if hold else
                   "its road back opened (the holder goes first, before any per-item fixer)" if first else
                   "its road-back fixers are spent" if not game else
                   "every open road-back item needs a game and its offline Problems are spent", len(ids), ", ".join(ids),
                   " on %s%s" % (_GN.show(game), " (%s)" % "; ".join(whys) if whys else "") if game else "", account[1]))
        launches = [m for m in launches if m != mod] + [mod]
    return rows, launches


NO_SLOT_AUT = AUT.ACTS     # the pipeline's acts on a concept, not runs: no slot (one list, so a new act is never a run)


def takes_slot(row):
    """True when ROW's launch takes a Claude run slot (mod_pipeline.max_live): a zero-token certificate rerun, a deploy
    unit, a look riding beside a live builder run (`beside`), a non-Claude whole job (`whole_job`), and the pipeline's
    acts take none."""
    return (not row.get("cert_rerun_key") and not row.get("game_deploy_start")
            and not row.get("beside") and not row.get("whole_job") and row.get("aut") not in NO_SLOT_AUT)


def slots_ahead(rows, launches, mod):
    """-> the slot-taking launches in LAUNCHES on mods ahead of MOD in ROWS (ROWS run in advancing-list order)."""
    order = [r["mod"] for r in rows]
    cut = order.index(mod) if mod in order else len(order)
    return sum(1 for r in rows[:cut] if r["mod"] in launches and takes_slot(r))


def prioritise(cfg, st, facts, rows, launches, root=None):
    """Launch priority is the advancing list's order across every layer (item
    RIMMANDRAKE_LAUNCH_PYRELANDS_FIRST_AT_ONE_SLOT; the owner by card 2026-11-17, "Which mod gets the next run" ->
    "Pyrelands"). decide grants slots in list order, but the steward and fixer runs maturation_autonomy.resolve adds
    were gated on every launch of the tick, a later mod's included: at max_live 1 a later mod's build or blind cycle
    took the slot from an earlier mod's fixer (measured 2026-11-17). One pass, in list order: a mod whose run just
    ended (settling, read again in settle_s) keeps its slot; a steward or fixer run refused only for a slot a later
    mod took is granted again; a launch past max_live is put back to slots_full. -> launches."""
    base = occupancy(facts)
    if base is None:
        return launches
    most = int(cfg.get("max_live", 2))
    taken, ahead = base, []
    for row in rows:
        mod = row["mod"]
        if mod in launches:
            if not takes_slot(row):
                continue
            if taken < most:
                taken += 1
                ahead.append(mod)
                continue
            launches = [m for m in launches if m != mod]
            row.update(decision="slots_full", slots_occupied=bool(taken > 0), aut=None,
                       waits_on=cert_red_waits(row, ahead) if row.get("cert_reds")
                       else "a free slot%s" % (" (launch priority: %s first)" % ", ".join(ahead) if ahead else ""),
                why="%d live Claude runs on advancing mods%s, the most is %d; it was: %s" % (
                    base, " plus %s ahead of it on the advancing list (launch priority)" % ", ".join(ahead)
                    if ahead else "", most, row.get("why")))
            continue
        if row.get("decision") == "settling" and not (facts.get(mod) or {}).get("live_units"):
            if taken < most:
                taken += 1
                ahead.append("%s (settling)" % mod)
            continue
        w = str(row.get("waits_on") or "")
        aut = next((a for a in ("fixer", "steward") if w.startswith("a free slot for the %s run" % a)), None)
        if row.get("decision") == "slots_full" and aut and taken < most:
            s = st.setdefault("mods", {}).setdefault(mod, {})
            f = facts.get(mod) or {}
            ver = f.get("version") or ((M.load(root, mod) or {}).get("version") if root else None)
            trial = dict(row, aut=aut)
            ok, why = AUT._gate(cfg, s, trial, taken, ver)
            if ok:
                trial.pop("waits_on", None)
                trial.pop("slots_occupied", None)
                trial.update(decision=aut, why="its %s run on %s, first on the advancing list for the slot%s" % (
                    aut, trial.get("fix_item") or trial.get("steward_kind"),
                    "; it was for: %s" % trial["steward_why"] if trial.get("steward_why") else ""))
                row.clear()
                row.update(trial)
                taken += 1
                ahead.append(mod)
                launches = launches + [mod]
    return launches


def end_ledger_runs(root, st, facts, now, fx=None):
    """A pilot run whose unit has ended -> its run.end, with the run record's result and the flags
    (modledger.end_run: NO_CHECKPOINT when its holder wrote none). -> {mod: ["<run> <status> <flags>"]}."""
    fx = fx or {}
    rec_of = fx.get("record") or DH.read_record
    out, mods = {}, []
    for mod, s in (st.get("mods") or {}).items():
        for r in s.get("ledger_runs") or []:
            if r.get("ended"):
                continue
            rec = rec_of(r["unit"]) or {}
            done = {x.get("unit") for x in (facts.get(mod) or {}).get("ended_runs") or []}
            wj_rec = ((facts.get(mod) or {}).get("whole_by_item") or {}).get(r.get("item"))
            wj_ended = isinstance(wj_rec, dict) and wj_rec.get("state") == "whole_returned"
            if rec.get("status") != "finished" and r["unit"] not in done and not wj_ended:
                continue
            status = ((wj_rec.get("outcome") or "ended") if wj_ended else None) or rec.get("result") or rec.get("status") or "ended"
            judge = str(r.get("writer") or "").startswith("JUDGE.")
            try:
                flags = end_judge_run(root, mod, r["run"], status) if judge else modledger.end_run(
                    root, mod, r["run"], status)
            except Exception as e:      # noqa: BLE001  said in the reading; the next tick tries again
                out.setdefault(mod, []).append("%s: run.end failed: %s: %s" % (r["run"], type(e).__name__, e))
                continue
            r.update(ended=now, status=status, flags=flags)
            if judge:       # a judge's session is never the holder's: the next holder never resumes a judge
                out.setdefault(mod, []).append("%s %s %s" % (r["run"], status, ",".join(flags) or "sealed"))
                mods.append(mod)
                continue
            try:        # Option B: the holder's session, resumed by the next launch (holder_launch)
                r["session"] = record_holder_session(root, mod, r, fx)
            except Exception as e:      # noqa: BLE001  said in the reading; the next launch starts from the packet
                r["session"] = "session.id failed: %s: %s" % (type(e).__name__, e)
            out.setdefault(mod, []).append("%s %s %s" % (r["run"], status, ",".join(flags) or "checkpointed"))
            mods.append(mod)
    if mods:
        out["_land"] = land_ledger(root, sorted(set(mods)), "run.end of ended pilot runs", fx)
    return out


def end_judge_run(root, mod, run, status):
    """A judge run's end: DISPATCH seals JUDGE.<run> (its hash and lines) and records run.end. -> its flags: NO_VERDICTS
    when the shard holds nothing (a judge holds no lease and writes no checkpoint, so NO_CHECKPOINT never applies)."""
    seal_id = modledger.seal(root, mod, run, views=False)
    lines = [e for e in modledger.read(root, mod) if e.get("_shard") == "JUDGE.%s" % run]
    flags = [] if lines else ["NO_VERDICTS"]
    modledger.append(root, mod, "DISPATCH", "run.end", "run", run=run,
                     body={"run": run, "writer": "JUDGE.%s" % run, "status": str(status), "flags": flags,
                           "sealed": seal_id})
    return flags


VISIT_WAITS_GAME = ("bridge_held", "driver_busy")     # decide_ingame's words for a visit ready but for a game


def visit_games(reading):
    """-> {"games": {game name: the visit that waits for it}} from the tick's reading (reading.json): each in-game visit
    that is ready but for a game (bridge_held with games_full, or driver_busy: every game), for the ticket lane, which
    leaves those games to it; {"unread": why} when there is no reading (design/specs/
    2026-12-13-tick-carries-stopped-visit-on/boundary.md, a-free-game-goes-first-to-a-waiting-visit)."""
    if not isinstance(reading, dict) or not isinstance(reading.get("mods"), dict):
        return {"unread": "the Maturation tick's reading could not be read"}
    out = {}
    for mod, r in reading["mods"].items():
        if not isinstance(r, dict) or r.get("decision") not in VISIT_WAITS_GAME:
            continue
        games = r.get("games_full") or ([g[0] for g in _GN.GAMES] if r.get("decision") == "driver_busy" else [])
        for g in games:
            out.setdefault(_GN.show(g), "%s's in-game visit %s (ready but for a game%s)" % (
                mod, r.get("visit"), ", %s min" % r["for_min"] if r.get("for_min") is not None else ""))
    return {"games": out}


def read_visit_games(path=None):
    """visit_games of the tick's reading.json on this machine; a file that cannot be read is {"unread": why}."""
    p = path or os.path.join(sdir(), "reading.json")
    try:
        return visit_games(read_json(p))
    except Exception as e:  # noqa: BLE001  could not look: the lane says so and goes on
        return {"unread": "%s: %s: %s" % (p, type(e).__name__, e)}


CARRY_ACTS = ("started", "live", "waits", "none")


def carry_argv(unit, host):
    """-> the argv of the carry step of `unit` (left_open_continue.py carry): here for a run of this machine, else on
    its host's seat clone after `./sync`, through run_host's door (the host holds the record and its plan)."""
    import run_host as RH
    me = os.path.join(HERE, "left_open_continue.py")
    if not host or RH._norm(host) in RH.LOCAL_NAMES:
        return [sys.executable, me, "carry", "--unit", unit, "--json"]
    door = RH.door(host)
    if not door:
        raise ValueError("no ssh door to %s" % _GN.show_machine(host))
    return RH._ssh(door, RH.in_bench("python3 %s carry --unit %s --json" % (
        "src/RimMandrake/rimflow/left_open_continue.py", shlex.quote(unit))))


def carry_step(unit, host, runner=subprocess.run):
    """-> the carry step's answer {act, unit, why}, or {act: unread, why} when it could not be run or read (never
    carried). One call per tick while the visit waits."""
    try:
        argv = carry_argv(unit, host)
        r = runner(argv, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)  # budget: danger=a hung ssh or host sync holds the tick with no end; evidence=run_host's remote launch runs the same ./sync; longest=9.9s (Archmagi to SteveDesktop ./sync and the carry step, 3 runs measured 2026-12-13)
    except Exception as e:  # noqa: BLE001  could not look is named, never carried
        return {"act": "unread", "why": "the carry step of %s could not run (%s: %s)" % (unit, type(e).__name__, e)}
    lines = [ln for ln in (r.stdout or "").splitlines() if ln.strip().startswith("{")]
    try:
        ans = json.loads(lines[-1]) if lines else None
    except ValueError:
        ans = None
    if not isinstance(ans, dict) or ans.get("act") not in CARRY_ACTS:
        tail = " ".join(((r.stderr or "") + " " + (r.stdout or "")).split())[-300:]  # cut-ok: a reason line; the run keeps its own log
        return {"act": "unread", "why": "the carry step of %s on %s exited %s with no answer: %s" % (
            unit, _GN.show_machine(host or "this machine"), r.returncode, tail or "no output")}
    return ans


def carry_on_act(row, ans):
    """The carry step's answer sets the row (the-step-answers-the-row): started or live -> carried_on, waits ->
    carry_waits, none or unread -> visit_unfinished with its Needs Conductor line."""
    c = row.get("carry_on") or {}
    act, why, unit = (ans or {}).get("act"), str((ans or {}).get("why") or "no answer"), (ans or {}).get("unit")
    where = c.get("host") or "this machine"
    row["carry_answer"] = dict(ans or {})
    if act in ("started", "live"):
        row.update(decision="carried_on", need=None, waits_on=unit or c.get("unit"),
                   why="in-game visit %s: the driver %s is carried on (%s on %s: %s)" % (
                       c.get("visit"), c.get("unit"), "its continuation step started" if act == "started"
                       else "%s is live" % unit, where, why))
    elif act == "waits":
        row.update(decision="carry_waits", need=None, waits_on=why,
                   why="in-game visit %s: the continuation of %s on %s waits: %s" % (c.get("visit"), c.get("unit"),
                                                                                    where, why))
    else:
        summ = "%s/SUMMARY.md" % (c.get("record") or "the visit record")
        row.update(decision="visit_unfinished", why="nothing is live and %s has no exit block; %s: %s" % (
            summ, "the carry step of %s" % c.get("unit"), why),
            need="%s: in-game visit %s has a record (%s) with no exit block and nothing live on it, and its last "
                 "driver %s is not carried on (%s on %s: %s); nothing launches: the Conductor reads it (and checks the "
                 "game was left closed or healthy)" % (row.get("mod"), c.get("visit"), summ, c.get("unit"),
                                                       "could not look" if act not in CARRY_ACTS else act, where, _GN.name_text(why)))
    return row


def carry_on_launch(row, fx=None):
    """execute's act for a carry_on row: the host from the driver's record (a remote run's record names it), then the
    step. -> the row."""
    fx = fx or {}
    c = row["carry_on"]
    if not c.get("host"):
        try:
            rec = DH.read_record(c["unit"]) or {}
        except Exception:  # noqa: BLE001  a record that cannot be read: the step is asked here, which says what it finds
            rec = {}
        c["host"] = rec.get("host")     # a remote run's record names its host; a local one names none
    ans = (fx.get("carry") or carry_step)(c["unit"], c.get("host"))
    return carry_on_act(row, ans)


def execute(root, cfg, st, rows, launches, now, fx=None):
    fx = fx or {}
    base = cfg
    do_file = fx.get("file", file_and_publish)
    do_publish = fx.get("publish", publish_filed)
    do_launch = fx.get("launch", lambda mod, cap, item, **kw: launch_stage(root, cfg, st, mod, cap, item, now, fx, **kw))
    known = fx["known"]() if "known" in fx else known_items()

    def launch_holder(mod, s, row, cap, item, **kw):     # a pilot mod's run is its holder (holder_launch)
        hcap, hkw = holder_launch(root, cfg, s, row, cap, fx)
        game = kw.get("game")
        if kw.get("game") == "a" and not _takes(do_launch, "game"):     # a one-game launcher: game a is its only game
            kw.pop("game")
        kw = placed_kw(cfg, mod, dict(hkw, **kw), row, fx, do_launch, game=game)
        return booked_host(kw, do_launch(mod, hcap, item, **kw))
    done = []
    for row in rows:
        if row["mod"] not in launches:
            continue
        mod, s = row["mod"], st["mods"][row["mod"]]
        cfg = MM.for_mod(base, mod)     # decide priced this pin already; the closures above read this binding
        if row.get("carry_on"):         # a stopped visit's driver: its own continuation step, where its record is
            carry_on_launch(row, fx)
            continue
        if row.get("cert_rerun_key"):   # stale stamps only: one zero-token certificate rerun (cert_rerun_launch)
            if cert_rerun_launch(cfg, st, row, now, fx):
                done.append(row)
            continue
        if row.get("cert_reds"):        # red deciders: their items and one builder (cert_launch)
            if cert_launch(root, cfg, st, row, now, fx, known, do_file):
                done.append(row)
            continue
        if row.get("look_cal_key"):     # the look judges' brief first, then the card look (look_cal_said)
            look_cal_launch(row, now, fx)
            continue
        if row.get("bar_text_repair"):  # a look end with only flawed bar texts: one repair run (decide_text_repair)
            if text_repair_launch(cfg, st, row, now, fx, known, do_file):
                done.append(row)
            continue
        blind = row.get("stage") == "blind_challenge"
        if blind and row.get("whole_job"):
            prov = row.get("provider") or blind_provider(base, mod)
            prior = row.get("retry_of") or {}
            retry_kind = row.get("retry_kind")
            tries = int(prior.get("tries") or 0) + (0 if retry_kind == "never_started" else 1)
            if prior.get("item") and (retry_kind == "never_started"
                                      or prior.get("filed", str(prior.get("failed") or "").startswith("filed "))):
                item, filed = prior["item"], True
                if retry_kind == "never_started":
                    ok, text = True, "retrying %s on %s after hand-back" % (item, prov)
                else:
                    ok, text = do_publish(item)
                    text = "retry %d of %s, filed earlier; %s" % (tries, item, text)
            else:
                item = blind_item_id(mod, row.get("cycle"), known)
                title = ("%s Stages 4 and 5: blind challenge cycle %s, tests first, offline (launched by the Dispatch "
                         "step)" % (mod, row.get("cycle")))
                why = ("delegated: maturation_dispatch.py; blind cycle %s is owed (no cycle_%s folder), nothing live "
                       "or recorded on it, the visit's first automatic cycle, measured %s" % (
                           row.get("cycle"), row.get("cycle"), pac(now)))
                if item:
                    if _takes(do_file, "provider"):
                        ok, text = do_file(item, title, why, provider=prov)
                    else:
                        ok, text = do_file(item, title, why)
                else:
                    ok, text = False, "no free item name"
                filed = ok
            led = None
            res = None
            seal_err = None
            if ok:
                raw_brief = (fx["brief"](root, mod) if "brief" in fx else M.brief_text(root, mod)[0])
                if pilot_ledger(root, mod):
                    try:
                        led = judge_open(root, mod, stage="blind_challenge", now=now, fx=fx)
                        raw_brief = led["brief"].rstrip("\n") + "\n\n---\n\n" + raw_brief
                    except Exception as exc:  # noqa: BLE001 - refused judge shard never falls back to Claude
                        seal_err = "REFUSED: %s's blind judge ledger launch failed: %s: %s" % (
                            mod, type(exc).__name__, exc)
                if seal_err is None:
                    if "whole_send" in fx:
                        do_send = fx["whole_send"]
                    else:
                        import whole_jobs as WJ
                        do_send = WJ.send
                    handed, sealed, seal_err = prepare_blind_whole_brief(
                        mod, row.get("cycle"), now, raw_brief, use_job_sealed=_takes(do_send, "sealed_steward"))
                if seal_err is not None:
                    if led:
                        ledger_after(root, st, mod, led, None, item, now, fx)
                    row.update(decision="launch_failed", why=seal_err, need="%s: %s" % (mod, seal_err))
                    continue
                try:
                    res = send_mod_build(do_send, item, prov, handed, mod, router_route=row.get("router_route"),
                                         sealed_steward=sealed)
                except Exception as exc:  # noqa: BLE001 - treat send error as refusal, never fall back to Claude
                    res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
            if ok and isinstance(res, dict) and res.get("decision") == "queued":
                unit = res.get("unit")
                if led:
                    led_unit = unit or ("whole-job:" + str(item))
                    text = "%s; %s" % (text, ledger_after(root, st, mod, led, led_unit, item, now, fx))
                book = s.setdefault("blind_auto", [])
                if prior:
                    book[:] = [x for x in book if not (
                        x.get("cycle") == row.get("cycle") and x.get("visit_id") == row.get("visit_id")
                        and (x.get("item") == prior.get("item") or x.get("unit") == prior.get("unit")))]
                entry = {
                    "visit_id": row.get("visit_id"), "cycle": row.get("cycle"),
                    "unit": unit, "item": item, "at": now, "cap_tokens": 0, "failed": None,
                    "tries": max(1, tries), "filed": filed, "never_started": False, "tried": None,
                    "whole_job": True, "provider": prov, "host": res.get("host"), "attempt": res.get("attempt"),
                }
                if retry_kind == "killed" and prior.get("unit"):
                    entry["killed_before"] = list(prior.get("killed_before") or []) + [prior["unit"]]
                elif prior.get("killed_before"):
                    entry["killed_before"] = list(prior["killed_before"])
                book.append(entry)
                row.update(decision="launched", unit=unit, item=item, provider=prov,
                           why="%s; %s" % (text, res.get("why") or "queued"))
                known.add(item) if isinstance(known, set) else None
                done.append(row)
            else:
                if led:
                    ledger_after(root, st, mod, led, None, item, now, fx)
                rwhy = (res.get("why") if isinstance(res, dict) else None) or text or "whole-job send refused"
                if _is_missing_provider(res, rwhy):
                    stop_why = ("blind provider %s has no room and no sign-in on any permitted host (%s); "
                                "not falling back to Claude" % (prov, rwhy))
                    row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                            "key": "nosignin|blind|%s|%s" % (mod, prov), "why": stop_why}
                    row.update(decision="provider_unavailable", why=stop_why, need="%s: %s" % (mod, stop_why))
                elif AUT.transient(rwhy) and AUT.tries_left(cfg, mod, tries):
                    book = s.setdefault("blind_auto", [])
                    if prior:
                        book[:] = [x for x in book if not (
                            x.get("cycle") == row.get("cycle") and x.get("visit_id") == row.get("visit_id")
                            and x.get("item") == prior.get("item"))]
                    book.append({
                        "visit_id": row.get("visit_id"), "cycle": row.get("cycle"),
                        "unit": None, "item": item, "at": now, "cap_tokens": 0, "failed": rwhy,
                        "tries": max(1, tries), "filed": filed, "never_started": True, "tried": None,
                        "whole_job": True, "provider": prov,
                    })
                    row.update(decision="launch_retry",
                               why="the blind %s whole-job send hit a transient fault (try %d of %d), the next "
                                   "tick tries it again: %s" % (prov, tries, AUT.tries_most(cfg, mod), rwhy))
                else:
                    stop_why = "%s blind whole-job send on %s refused (%s); not falling back to Claude" % (
                        prov, item, rwhy)
                    row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                            "key": "refused|blind|%s|%s" % (mod, item), "why": stop_why}
                    row.update(decision="launch_failed", why=stop_why, need="%s: %s" % (mod, stop_why))
            continue
        cards = any(entry.get("cards") and (entry.get("unit") in (row.get("beside") or [])
                    or entry.get("version") and entry["version"] == row.get("version"))
                    for entry in s.get("launches") or [])
        if blind and cards and not resume_kw(row):
            rc, text, unit = launch_card_look(root, mod, MM.judge_model(cfg), row["cycle"], row["cap"], now,
                                              runner=fx.get("judge_unit_runner"), router_fx=fx)
            book = s.setdefault("blind_auto", [])
            prior = row.get("retry_of") or {}
            if prior and prior in book:
                book.remove(prior)
            entry = card_look_entry(row, now, unit)
            if unit:
                book.append(entry)
                row.update(decision="launched", unit=unit, why=text)
                done.append(row)
            else:
                wait = AUT.wait_refusal(text)
                if card_look_refusal_spends(text, wait):
                    book.append(dict(entry, failed=text or "judge service exited %s" % rc, never_started=True,
                                     tries=int(prior.get("tries") or 0) + 1, code=cfg.get("_code")))
                elif prior:
                    book.append(prior)
                row.update(decision="launch_wait" if wait else "launch_failed", why=text)
                if not wait:
                    row["need"] = "%s: judge for blind cycle %s did not start (%s)" % (mod, row["cycle"], text)
            continue
        if row.get("holder_items"):     # pilot_holders: one holder run on the open road-back items
            rc, text, unit, item = road_back_holder(root, cfg, st, mod, row.get("stage"), row["holder_items"], None,
                                                    row.get("cap") or cfg["cap_tokens"], now, fx,
                                                    game=row.get("holder_game"))
            if unit:
                s.setdefault("launches", []).append({"unit": unit, "item": item, "at": now, "cap_tokens": row.get("cap"),
                                                     "stage": row.get("stage"), "holder": True})
                row.update(decision="launched", unit=unit, item=item, why=text)
                done.append(row)
            elif AUT.wait_refusal(text):     # a cause that ends by itself: no try spent, the next tick decides again
                row.update(decision="launch_wait", why="the holder run waits on a cause that ends by itself (no fault, "
                           "no try spent); the next tick tries it again: %s" % text)
            else:
                row.update(decision="launch_failed", why=text, need="%s: the holder run on its road-back items did not "
                           "start (%s); never retried on its own" % (mod, text))
            continue
        sh = row.get("share") if isinstance(row.get("share"), dict) else None
        if row.get("game_deploy_start"):    # the visit's game copy is read and deployed in its own unit first
            game_deploy_launch(cfg, st, row, "share" if sh else "visit", sh["key"] if sh else row.get("visit_id"),
                               row.get("game", "a"), "deploy %s before %s in-game visit %s" % (
                                   mod, "a share of its" if sh else "its", row.get("visit")), now, fx)
            continue
        if sh:      # a share of the visit's undecided checks on a free game, beside its live driver (decide_share)
            share_launch(cfg, s, row, sh, now, known, do_file, do_publish, do_launch, fx=fx, root=root)
            if row.get("decision") == "launched":
                done.append(row)
            continue
        if row.get("stage") == "in_game" and row.get("whole_job"):
            import whole_jobs as WJ
            prov = row.get("provider") or kind_provider(base, "maturation.in_game_visit", mod)
            game = row.get("game", "a")
            agy_model = row.get("model")
            prior = row.get("retry_of") or {}
            retry_kind = row.get("retry_kind")
            tries = int(prior.get("tries") or 0) + (0 if retry_kind == "never_started" else 1)
            if prior.get("item") and (retry_kind == "never_started"
                                      or prior.get("filed", str(prior.get("failed") or "").startswith("filed "))):
                item, filed = prior["item"], True
                if retry_kind == "never_started":
                    ok, text = True, "retrying %s on %s after hand-back" % (item, prov)
                else:
                    ok, text = do_publish(item)
                    text = "retry %d of %s, filed earlier; %s" % (tries, item, text)
            else:
                item = ingame_item_id(mod, row.get("visit"), known)
                title = ("%s Stage 6: in-game acceptance visit %s, one live driver on the bridge (launched by the Dispatch "
                         "step)" % (mod, row.get("visit")))
                why = ("delegated: maturation_dispatch.py; in-game visit %s is owed (no visit_%s folder), nothing live or "
                       "recorded on it, no other live-game driver, the bridge takeable, measured %s" % (
                           row.get("visit"), row.get("visit"), pac(now)))
                if item:
                    fkw = {"needs": "game-up"}
                    if _takes(do_file, "provider"):
                        fkw["provider"] = prov
                    ok, text = do_file(item, title, why, **fkw)
                else:
                    ok, text = False, "no free item name"
                filed = ok
            led = None
            res = None
            if ok:
                brief = (fx["brief"](root, mod) if "brief" in fx else M.brief_text(root, mod)[0])
                gi = game_items_text(row.get("game_items"))
                if gi:
                    brief = gi + "\n" + brief
                brief = brief.rstrip("\n") + "\n\n" + M.game_brief(game)
                if pilot_ledger(root, mod):
                    try:
                        led = ledger_open(root, mod, "live_driver", brief, stage="in_game", now=now, remote=True, fx=fx)
                        brief = led["brief"]
                    except Exception as exc:  # noqa: BLE001 - refused ledger open never falls back to Claude
                        ok, text = False, "REFUSED: %s's in-game ledger launch failed: %s: %s" % (
                            mod, type(exc).__name__, exc)
            if ok:
                do_send = fx.get("whole_send") or WJ.send
                try:
                    res = send_mod_build(do_send, item, prov, brief, mod, router_route=row.get("router_route"),
                                         model=agy_model, host=WJ.ARCH, game=game, wake_on_end=True)
                except Exception as exc:  # noqa: BLE001 - treat send error as refusal, never fall back to Claude
                    res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
            if ok and isinstance(res, dict) and res.get("decision") == "queued":
                unit = res.get("unit")
                if led:
                    led_unit = unit or ("whole-job:" + str(item))
                    text = "%s; %s" % (text, ledger_after(root, st, mod, led, led_unit, item, now, fx))
                book = s.setdefault("ingame_auto", [])
                if prior:
                    book[:] = [x for x in book if not (
                        x.get("visit") == row.get("visit") and x.get("visit_id") == row.get("visit_id")
                        and (x.get("item") == prior.get("item") or x.get("unit") == prior.get("unit")))]
                entry = {
                    "visit_id": row.get("visit_id"), "visit": row.get("visit"),
                    "unit": unit, "item": item, "at": now, "cap_tokens": 0, "failed": None,
                    "tries": max(1, tries), "filed": filed, "never_started": False, "tried": None,
                    "whole_job": True, "provider": prov, "model": agy_model, "host": WJ.ARCH, "game": game,
                    "attempt": res.get("attempt"),
                }
                if retry_kind == "killed" and prior.get("unit"):
                    entry["killed_before"] = list(prior.get("killed_before") or []) + [prior["unit"]]
                elif prior.get("killed_before"):
                    entry["killed_before"] = list(prior["killed_before"])
                book.append(entry)
                if row.get("game_repaired"):
                    s.pop("game_deploy", None)
                row.update(decision="launched", unit=unit, item=item, provider=prov,
                           why="%s; %s" % (text, res.get("why") or "queued"))
                known.add(item) if isinstance(known, set) else None
                if row.get("game_items"):
                    s.setdefault("game_item_runs", []).append({"ids": list(row["game_items"]), "unit": unit, "at": now})
                done.append(row)
            else:
                if led:
                    ledger_after(root, st, mod, led, None, item, now, fx)
                rwhy = (res.get("why") if isinstance(res, dict) else None) or text or "whole-job send refused"
                if _is_missing_provider(res, rwhy):
                    stop_why = ("in-game provider %s has no sign-in on Archmagi (%s); not falling back to Claude"
                                % (prov, rwhy))
                    row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                            "key": "nosignin|in_game|%s|%s" % (mod, prov), "why": stop_why}
                    row.update(decision="provider_unavailable", why=stop_why, need="%s: %s" % (mod, stop_why))
                elif AUT.transient(rwhy) and AUT.tries_left(cfg, mod, tries):
                    book = s.setdefault("ingame_auto", [])
                    if prior:
                        book[:] = [x for x in book if not (
                            x.get("visit") == row.get("visit") and x.get("visit_id") == row.get("visit_id")
                            and x.get("item") == prior.get("item"))]
                    book.append({
                        "visit_id": row.get("visit_id"), "visit": row.get("visit"),
                        "unit": None, "item": item, "at": now, "cap_tokens": 0, "failed": rwhy,
                        "tries": max(1, tries), "filed": filed, "never_started": True, "tried": None,
                        "whole_job": True, "provider": prov, "model": agy_model, "host": WJ.ARCH, "game": game,
                    })
                    row.update(decision="launch_retry",
                               why="the in-game %s whole-job send hit a transient fault (try %d of %d), the next "
                                   "tick tries it again: %s" % (prov, tries, AUT.tries_most(cfg, mod), rwhy))
                else:
                    stop_why = "%s in-game whole-job send on %s refused (%s); not falling back to Claude" % (
                        prov, item, rwhy)
                    row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                            "key": "refused|in_game|%s|%s" % (mod, item), "why": stop_why}
                    row.update(decision="launch_failed", why=stop_why, need="%s: %s" % (mod, stop_why))
            continue
        if row.get("stage") == "in_game":
            title = ("%s Stage 6: in-game acceptance visit %s, one live driver on the bridge (launched by the Dispatch "
                     "step)" % (mod, row.get("visit")))
            why = ("delegated: maturation_dispatch.py; in-game visit %s is owed (no visit_%s folder), nothing live or "
                   "recorded on it, no other live-game driver, the bridge takeable, measured %s" % (
                       row.get("visit"), row.get("visit"), pac(now)))
            # the game it chose is kept for this run from now until the run takes it (keep_chosen_game)
            attempt = keep_chosen_game(row, mod, "%s in-game visit %s (the Dispatch step's launch)" % (
                mod, row.get("visit")), fx.get("keep") or (keep_game if real_launcher(fx) else None)) \
                if _takes(do_launch, "env") else None
            # launched or failed, it is the visit's automatic run (the owner's condition), unless it never started on a
            # transient fault: then the next tick tries the same item again, up to launch_tries
            ok, item, unit, text, entry = launch_counted(
                cfg, s, row, now, "ingame_auto", {"visit_id": row.get("visit_id"), "visit": row.get("visit")},
                lambda: ingame_item_id(mod, row.get("visit"), known),
                lambda it: do_file(it, title, why, needs="game-up"), do_publish,
                lambda it: launch_holder(mod, s, row, row["cap"], it, **dict(
                    resume_kw(row), game=row.get("game", "a"),
                    **({"env": {"RM_ATTEMPT_ID": attempt}} if attempt else {}),
                    **({"router_route": row["router_route"]} if row.get("router_route") and _takes(do_launch, "router_route") else {}),
                    **({"game_items": list(row["game_items"])} if row.get("game_items") else {}),
                    **({"continue_on_cap": CS.setting("mod_pipeline.ingame_continue_on_cap")} if _takes(do_launch, "continue_on_cap") else {}),
                    **({"repaired": row["game_repaired"]} if row.get("game_repaired") else {}))))
            if row.get("game_repaired") and not entry.get("wait"):
                s.pop("game_deploy", None)      # used: a launch that waits keeps it for the next tick
            if attempt and not ok:      # no run will take it: the game is free again at once
                (fx.get("unkeep") or unkeep_game)(row["game"], attempt)
            if ok:
                row.update(decision="launched", unit=unit, item=item, why=text)
                known.add(item) if isinstance(known, set) else None
                done.append(row)
                if row.get("game_items"):   # the live game's one try at the spent road-back items (AUT.game_items_run)
                    s.setdefault("game_item_runs", []).append({"ids": list(row["game_items"]), "unit": unit, "at": now})
            elif entry.get("wait"):
                row.update(decision="launch_wait", why="the in-game launch waits on a cause that ends by itself (no "
                           "fault, no try spent); the next tick tries it again: %s" % text)
            elif retriable(cfg, entry, mod=mod):
                row.update(decision="launch_retry", why="the in-game launch never started on a transient fault (try %d "
                           "of %d), the next tick tries it again: %s" % (entry["tries"], AUT.tries_most(cfg, mod),
                                                                         text))
            else:
                row.update(decision="launch_failed", why=text,
                           need="%s: the in-game launch failed%s (%s); the step will not retry it on its own" % (
                               mod, spent_tries(entry), text))
            continue
        if blind:
            item = blind_item_id(mod, row.get("cycle"), known)
            title = ("%s Stages 4 and 5: blind challenge cycle %s, tests first, offline (launched by the Dispatch step)"
                     % (mod, row.get("cycle")))
            why = ("delegated: maturation_dispatch.py; blind cycle %s is owed (no cycle_%s folder), nothing live or "
                   "recorded on it, the visit's first automatic cycle, measured %s" % (
                       row.get("cycle"), row.get("cycle"), pac(now)))
        else:
            item = item_id(mod, row["refused"], known)
            title = stage3_title(mod, row)
            why = ("delegated: maturation_dispatch.py; maturation.py refuses %d bars as build work (%s), nothing live on "
                   "it, measured %s" % (row["refused"], ", ".join(row["refused_ids"][:12]), pac(now)))
        if blind:
            # launched or failed, it is the visit's automatic cycle (the owner's condition), unless it never started on
            # a transient fault: then the next tick tries the same item again, up to launch_tries
            ok, item, unit, text, entry = launch_counted(
                cfg, s, row, now, "blind_auto", {"visit_id": row.get("visit_id"), "cycle": row.get("cycle")},
                lambda: item, lambda it: do_file(it, title, why), do_publish,
                lambda it: launch_holder(mod, s, row, row["cap"], it, **resume_kw(row)))
            if ok:
                row.update(decision="launched", unit=unit, item=item, why=text)
                known.add(item) if isinstance(known, set) else None
                done.append(row)
            elif retriable(cfg, entry, mod=mod):
                row.update(decision="launch_retry", why="the blind launch never started on a transient fault (try %d "
                           "of %d), the next tick tries it again: %s" % (entry["tries"], AUT.tries_most(cfg, mod),
                                                                         text))
            else:
                row.update(decision="launch_failed", why=text,
                           need="%s: the blind launch failed%s (%s); the step will not retry it on its own" % (
                               mod, spent_tries(entry), text))
            continue
        # Stage 3 whole-job send (mod_pipeline.build_provider = gemini | codex): file the AUTOBUILD ticket with that
        # provider, send it as a whole job with `maturation.py brief <Mod>`, and start no Claude builder.
        if row.get("whole_job"):
            prov = row.get("provider") or build_provider(base, mod)
            wj_retry = row.get("whole_job_retry") if isinstance(row.get("whole_job_retry"), dict) else None
            retry = s.get("launch_retry") if isinstance(s.get("launch_retry"), dict) else {}
            if retry.get("refused") != row["refused"]:
                retry = {}
            tries = int(retry.get("tries") or 0) + 1
            if wj_retry and wj_retry.get("item"):
                item, filed = wj_retry["item"], True
                ok, text = True, "retrying %s on %s (attempt %d)" % (item, prov, int(wj_retry.get("fails") or 0) + 1)
            elif retry.get("item") and retry.get("filed"):
                item, filed = retry["item"], True
                ok, text = do_publish(item)
                text = "retry %d of %s, filed earlier; %s" % (tries, item, text)
            else:
                if item:
                    if _takes(do_file, "provider"):
                        ok, text = do_file(item, title, why, provider=prov)
                    else:
                        ok, text = do_file(item, title, why)
                else:
                    ok, text = False, "no free item name"
                filed = ok
            res = None
            if ok:
                brief = (fx["brief"](root, mod, row.get("batch")) if "brief" in fx
                         else M.brief_text(root, mod, bars=row.get("batch"))[0])
                if "whole_send" in fx:
                    do_send = fx["whole_send"]
                else:
                    import whole_jobs as WJ
                    do_send = WJ.send
                try:
                    res = send_mod_build(do_send, item, prov, brief, mod, router_route=row.get("router_route"))
                except Exception as exc:  # noqa: BLE001 - treat send error as refusal, never fall back to Claude
                    res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
            if ok and isinstance(res, dict) and res.get("decision") == "queued":
                unit = res.get("unit")
                fails_so_far = int((wj_retry or {}).get("fails") or 0)
                s["whole_job"] = {
                    "item": item, "provider": prov, "unit": unit, "attempt": res.get("attempt"),
                    "host": res.get("host"), "state": "sent" if unit else "queued", "at": now,
                    "refused": row["refused"], "ids": row["refused_ids"], "fp": row.get("bar_fp"),
                    "fails": fails_so_far, "why": res.get("why"),
                }
                s.setdefault("launches", []).append({
                    "unit": unit or ("whole-job:" + item), "item": item, "at": now, "refused": row["refused"],
                    "ids": row["refused_ids"], "cap_tokens": 0, "stage": "offline_build", "provider": prov,
                    "whole_job": True, "version": row.get("version"),
                })
                if unit:
                    s["watch"] = {
                        "unit": unit, "refused": row["refused"], "ids": row["refused_ids"], "at": now,
                        "ours": True, "fp": row.get("bar_fp"), "whole_job": True, "provider": prov,
                        "item": item, "attempt": res.get("attempt"),
                    }
                bench(st, [mod], now)
                s.pop("launch_retry", None)
                row.update(decision="launched", unit=unit, item=item, provider=prov,
                           why="%s; %s" % (text, res.get("why") or "queued"))
                known.add(item) if isinstance(known, set) else None
                done.append(row)
            else:
                rwhy = (res.get("why") if isinstance(res, dict) else None) or text or "whole-job send refused"
                if _is_missing_provider(res, rwhy):
                    stop_why = ("build provider %s has no room and no sign-in on any permitted host (%s); "
                                "not falling back to Claude" % (prov, rwhy))
                    s.pop("launch_retry", None)
                    row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                            "key": "nosignin|%s|%s" % (mod, prov), "why": stop_why}
                    row.update(decision="provider_unavailable", why=stop_why, need="%s: %s" % (mod, stop_why))
                elif AUT.transient(rwhy) and AUT.tries_left(cfg, mod, tries):
                    s["launch_retry"] = {"item": item, "filed": filed, "tries": tries, "at": now,
                                         "refused": row["refused"], "failed": rwhy}
                    row.update(decision="launch_retry",
                               why="the Stage 3 %s whole-job send hit a transient fault (try %d of %d), the next "
                                   "tick tries it again: %s" % (prov, tries, AUT.tries_most(cfg, mod), rwhy))
                else:
                    s.pop("launch_retry", None)
                    stop_why = "%s whole-job send on %s refused (%s); not falling back to Claude" % (prov, item, rwhy)
                    row["provider_stop"] = {"mod": mod, "provider": prov, "item": item,
                                            "key": "refused|%s|%s" % (mod, item), "why": stop_why}
                    row.update(decision="launch_failed", why=stop_why, need="%s: %s" % (mod, stop_why))
            continue
        # a Stage 3 launch that never started on a transient fault (a git lock, its item not yet on origin/main) retries
        # the same item on the next tick, up to launch_tries, like the blind and in-game launches
        # (RIMMANDRAKE_RETRY_STAGE_THREE_LAUNCH_TRANSIENT_FAULT_NOT_STOPPED)
        retry = s.get("launch_retry") if isinstance(s.get("launch_retry"), dict) else {}
        if retry.get("refused") != row["refused"]:
            retry = {}
        tries = int(retry.get("tries") or 0) + 1
        if retry.get("item") and retry.get("filed"):
            item, filed = retry["item"], True
            ok, text = do_publish(item)
            text = "retry %d of %s, filed earlier; %s" % (tries, item, text)
        else:
            ok, text = do_file(item, title, why) if item else (False, "no free item name")
            filed = ok
        if ok:
            hcap, hkw = holder_launch(root, cfg, s, row, cfg["cap_tokens"], fx)
            kw = placed_kw(cfg, mod, dict(hkw, **({"bars": row["batch"]} if row.get("batch") else {})), row, fx,
                           do_launch)
            if row.get("router_route") and _takes(do_launch, "router_route"):
                kw["router_route"] = row["router_route"]
            if "launch" not in fx:
                kw["cards"] = True
            rc, text2, unit = booked_host(kw, do_launch(mod, hcap, item, **kw))
            text = "%s; %s" % (text, launch_said(text2, rc, unit))
            ok = rc == 0 and bool(unit)
        else:
            unit = None
        if ok:
            s.setdefault("launches", []).append({"unit": unit, "item": item, "at": now, "refused": row["refused"],
                                                 "ids": row["refused_ids"], "cap_tokens": hcap,
                                                 "stage": "offline_build", "cards": True,
                                                 "version": row.get("version")})
            s["watch"] = {"unit": unit, "refused": row["refused"], "ids": row["refused_ids"], "at": now, "ours": True,
                          "fp": row.get("bar_fp")}
            bench(st, [mod], now)
            s.pop("launch_retry", None)
            row.update(decision="launched", unit=unit, item=item, why=text)
            known.add(item) if isinstance(known, set) else None
            done.append(row)
        elif not unit and AUT.transient(text) and AUT.tries_left(cfg, mod, tries):
            s["launch_retry"] = {"item": item, "filed": filed, "tries": tries, "at": now, "refused": row["refused"],
                                 "failed": text}
            row.update(decision="launch_retry", why="the Stage 3 launch never started on a transient fault (try %d of "
                       "%d), the next tick tries it again: %s" % (tries, AUT.tries_most(cfg, mod), text))
        else:
            # a launch that never started is a fault of form (form_fault): never counted, never `stopped`; the tick
            # starts a repair run on it; the same refusal after a finished repair counts once
            s.pop("launch_retry", None)
            if FF.fault_class(text) == "wait":
                row.update(decision="launch_wait", why="the Stage 3 launch waits on a cause that ends by itself (no "
                           "fault): %s" % text)
                continue
            held = FF.owe_repair(s, text, "%s stage 3 launch" % mod, now, book="launches", key=item)
            if held:
                s.setdefault("system_faults", []).append({"at": now, "book": "launches", "key": item,
                                                          "unit": None, "cause": held, "n": 1})
            row.update(decision="repairing", why="repairing: %s (the Stage 3 launch never started; a repair run "
                       "starts)" % FF.what_of(text))
    return done


def placed_kw(cfg, mod, kw, row, fx, do_launch, game=None):
    """-> the launch's keywords with `host` added when stage_host places the run on a host (Archmagi at its load line,
    the host with room; design/specs/2026-11-29-stage-host/boundary.md). A run that drives a game, shares a visit or
    resumes a session stays here. The row says where and why (host, host_why). A launcher that takes no `host` gets none."""
    import stage_host as SH
    session = kw.get("session") or (kw.get("judge_resume") or {}).get("session")
    far = _GN.elsewhere(game or kw.get("game"))
    if far:
        # it drives a game of another machine (host_games): it starts on that machine, whose bridge it takes
        import run_host
        row["host_why"] = "it drives %s, a game of %s" % (_GN.show(game or kw.get("game")),
                                                          run_host.show(far[0]))
        if _takes(do_launch, "host"):
            row["host"] = far[0]
            kw = dict(kw, host=far[0])
            if kw.get("session"):
                # a holder session is a transcript of this machine, and detached_helper refuses --resume beside --host:
                # the driver starts on its game's machine fresh from the packet, as a rotate does
                # (RIMMANDRAKE_REPAIR_GIMMESOMESLACK_FORM_REFUSAL_AT_THE_RUN_SIX)
                sid = kw.pop("session")
                if isinstance(row.get("holder"), dict):
                    row["holder"] = dict(row["holder"], action="packet", session_id=None, rotated_from=sid,
                                         why="%s; session %s stays on this machine: the run drives %s there, fresh "
                                         "from the packet" % (row["holder"].get("why") or "", sid,
                                                              _GN.show(game or kw.get("game"))))
            return kw
        return kw
    route = row.get("router_route") if isinstance(row.get("router_route"), dict) else {}
    keep = (SH.stays(game or kw.get("game"), session, live=bool(kw.get("share"))) or not cfg.get("stage_hosts", True)
            or (cfg.get("stage_hosts_not_for") or {}).get(mod))   # these keep it here: stage_host.where says why
    if route.get("machine") and not keep:
        # the router's route binds the machine with its account (one-decider step 3): Stage 3 started on Archmagi with
        # SteveDesktop's account and was refused (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_NINE)
        host = None if same_machine(None, route["machine"]) else route["machine"]
        why = "the router's route for this version names %s" % _GN.show_machine(route["machine"])
    else:
        host, why = SH.where(cfg, mod, game=game or kw.get("game"), session=session, live=bool(kw.get("share")), fx=fx)
    row["host_why"] = why
    if host and _takes(do_launch, "host"):
        row["host"] = host
        return dict(kw, host=host)
    return kw


def same_machine(host, machine):
    """True when a launch given `host` (None: this machine) starts on `machine` (a router route's machine name)."""
    import run_host
    here = lambda h: (h or "").strip().lower() in run_host.LOCAL_NAMES
    return here(host) and here(machine) or (host or "").strip().lower() == (machine or "").strip().lower()


def booked_host(kw, result):
    """The launch's (rc, text, unit), unchanged; a run started on a host is booked there, so this tick's next placement
    counts it in the host's room."""
    if kw.get("host") and result[0] == 0 and result[2]:
        import stage_host as SH
        SH.booked(kw["host"])
    return result


def holder_launch(root, cfg, s, row, cap, fx=None):
    """Option B (RIMMANDRAKE_RESUME_HOLDER_SESSIONS_TO_400K_KILL_AND_RESUME; spec §3.4): a pilot mod's run is its holder.
    modledger.resume_plan decides from the last `session.id` (end_ledger_runs records it): resume that session
    (`--resume`), rotate at or past holder_context_ceiling_tokens, or start from the packet; after a killed or lost run
    (its run.end, or this launch retrying a killed unit) the brief opens with the reconcile step. The holder's cap is per
    mod and stage, not per run: what is left of stage_ceiling_tokens at this stage (never less than the run cap).
    -> (cap, launch_mod keyword arguments). A mod outside modledger.json's pilot_mods, or with no ledger: (cap, {})."""
    mod = row["mod"]
    if not pilot_ledger(root, mod):
        return cap, {}
    plan = modledger.resume_plan(root, mod)
    killed = None if row.get("judge_fresh") else (row.get("retry_of") or {}).get("unit")
    if killed and not plan["reconcile"]:
        plan = dict(plan, reconcile=True, why="%s; this launch retries killed run %s: reconcile the clone, unpublished "
                    "commits and the bridge first" % (plan["why"], killed))
    if row.get("stage") == "blind_challenge" and plan["action"] == "resume":
        # a blind judge never resumes the holder's warm session (spec §3.6): it starts cold, from its own brief
        plan = dict(plan, action="packet", session_id=None, why="a blind judge starts cold, never in the holder's "
                    "session %s" % plan.get("session_id"))
    row["holder"] = plan
    kw = {}
    if plan["action"] == "resume":
        kw["session"] = plan["session_id"]
    if plan["reconcile"]:
        kw["reconcile"] = plan["why"]
    spent, ceiling = stage_spend(cfg, mod, row.get("stage"), row.get("stage_tokens"))
    if _amount_ok(ceiling, True) and _amount_ok(spent):
        cap = row["cap"] = holder_cap(cfg, row, cap)
    return cap, kw


def holder_cap(cfg, row, cap):
    """A pilot holder's cap is per mod and stage, not per run: what is left of stage_ceiling_tokens at this stage, never
    less than the run cap (holder_launch; launch_kind reads the same rule for the forecast)."""
    spent, ceiling = stage_spend(cfg, row.get("mod"), row.get("stage"), row.get("stage_tokens"))
    if _amount_ok(ceiling, True) and _amount_ok(spent):
        return max(cap, int(round(ceiling - spent)))
    return cap


def record_holder_session(root, mod, r, fx=None):
    """An ended pilot run's claude session and its context (detached_helper.session_of) -> a `session.id` under that
    run's lease, so the next launch can resume it. -> a reading line, or None when the run left no session."""
    sid, ctx = (fx or {}).get("session_of", DH.session_of)(r["unit"])
    if not sid:
        return None
    got = modledger.record_session(root, mod, sid, ctx, lease=r["run"])
    return "session %s (%s context tokens)%s" % (sid, ctx if isinstance(ctx, int) else UNM,
                                                 "" if got else ": no lease to record it under")


def resume_kw(row):
    """The launch's resume argument for a retry of a KILLED run (its unit; never a card look's), else none. A voided blind judge
    (decide_void_resume) also carries judge_resume (its own session and ledger run), or only fresh_of (a fresh judge:
    no resume section)."""
    if row.get("judge_fresh"):
        return {"fresh_of": dict(row["judge_fresh"])}
    prior = row.get("retry_of") or {}
    # a card look (program_look) is a judge_beside unit, not a session: its relaunch is a fresh look (launch_card_look)
    u = None if prior.get("program_look") else prior.get("unit")
    kw = {"resume": u} if u else {}
    if row.get("judge_resume"):
        kw["judge_resume"] = dict(row["judge_resume"])
    return kw


def reap_run(unit):
    """A killed run's finish (never run: its unit vanished) and its return, started as the unit's own ExecStopPost
    would: -> one line of what happened."""
    me = os.path.join(HERE, "detached_helper.py")
    said = []
    rec = DH.read_record(unit) or {}
    if rec.get("status") != "finished":
        r = subprocess.run([sys.executable, me, "finish", "--unit", unit], capture_output=True, text=True, timeout=21600,  # budget: class=publish
                           stdin=subprocess.DEVNULL)
        said.append("finish exit %d" % r.returncode)
        rec = DH.read_record(unit) or {}
    if rec.get("status") == "finished" and not rec.get("returned"):
        # budget: danger=a hung start of the return unit holds the dispatch tick; never reached in the 14 days to 2026-11-24; no
        # budget: record of its run
        r = subprocess.run(DH.return_argv(rec), capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        said.append("return started exit %d" % r.returncode)
    return "reaped %s: %s" % (unit, ", ".join(said) or "nothing owed")


def run_stages(r):
    """-> the stage words an ended run worked in: where the status page placed it, else its item's name (a blind or
    in-game item of this step's naming), else [] (not recorded: a guess is never a spend row)."""
    st = [M.WORD_OF_COL[c] for c in (r.get("stages") or []) if c in M.WORD_OF_COL]
    if st:
        return st
    if _is_blind_item(r.get("item")):
        return ["blind_challenge"]
    if _is_ingame_item(r.get("item")):
        return ["in_game"]
    return []


def land_spend(root, paths, fx=None):
    """Land the RUN_SPEND files just written (land.sh -m: a temp index from origin/main; one writer, so nothing of a
    steward's is overwritten). A root that is not a git clone (a selftest) or RM_STAGE_LAND=0 lands nothing."""
    if (fx or {}).get("land_spend"):
        return fx["land_spend"](paths)
    if os.environ.get("RM_STAGE_LAND") == "0":
        return "skipped: RM_STAGE_LAND=0"
    try:    # a hung git or push is a line in the reading, never a lost tick: the launches are already made
        # (RIMMANDRAKE_CATCH_SPEND_LANDING_TIMEOUT_TICK_LOST_LAUNCHES); the rows stay and land with the next tick's
        r = subprocess.run(["git", "-C", root, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=120)
        if r.returncode != 0 or os.path.realpath(r.stdout.strip()) != os.path.realpath(root):
            return "skipped: %s is not a clone's top" % root
        import designer_stage as DS
        p = own_cgroup.run([DS.LAND, "-m", (fx or {}).get("land_msg") or "maturation: spend rows of ended runs (Dispatch step)"]
                           + paths, cwd=root,
                           capture_output=True, text=True, timeout=21600, env=dict(os.environ, LAND_REPO=root))  # budget: class=publish
    except (OSError, subprocess.SubprocessError) as e:
        return "land failed: %s: %s" % (type(e).__name__, e)
    if p.returncode and "nothing to land" not in p.stderr:
        return "land.sh exited %d: %s" % (p.returncode, p.stderr.strip())
    return (p.stdout.strip().splitlines() or ["nothing to land"])[-1]


def record_spend(root, facts, fx=None):
    """Every advancing mod's ended runs not yet recorded -> RUN_SPEND rows, then one landing. -> {mod: rows written}."""
    wrote, paths = {}, []
    for mod, f in facts.items():
        try:
            rows = M.record_run_spend(root, mod, f.get("ended_runs") or [], run_stages)
        except (OSError, ValueError) as e:
            wrote[mod] = "failed: %s" % e
            continue
        if rows:
            wrote[mod] = len(rows)
            paths.append("design/concepts/%s/%s" % (mod, M.RUN_SPEND))
    if paths:
        wrote["_land"] = land_spend(root, paths, fx)
    return wrote


CHORES_S = 1800         # the slow chores run this often, not every 60 s tick
# budget: danger=the tick finishes a run whose own finish still runs; ends no work: the tick leaves the run for a later tick
DEAD_WAIT_S = 600       # a dead run is finished by the tick only after this long dead (its own finish may be running)


def slow_chores(st, facts, now, fx=None):
    """Two hand chores of 2026-11-13 to 11-15, done by the tick every CHORES_S: read back the dollars of finished runs
    that recorded none (`detached_helper.py backfill-cost --apply`), and finish and return a run on an advancing mod
    whose unit died with its finish never run (`detached_helper.py finish --unit`: it read "running" for good). A
    killed blind or in-game run is left to its retry path (reap_wait). -> what was said, or None between passes. A
    chore that fails says so and never costs the tick."""
    fx = fx or {}
    c = st.setdefault("chores", {})
    dead = {u: mod for mod, f in facts.items() for u in (f.get("dead_unfinished") or [])
            if u not in (f.get("killed") or {})}
    seen = c.get("dead") or {}
    c["dead"] = {u: seen.get(u, now) for u in dead}
    if now - float(c.get("at") or 0) < CHORES_S:
        # between passes, only a run that a machine restart killed: its own finish died with the machine, so nothing
        # is gained by waiting, and its mod's work waits on it (RIMMANDRAKE_CONTINUE_RUNS_KILLED_BY_MACHINE_RESTART_NOT_LEFT_DEAD)
        early = launched_before_boot(c["dead"], fx.get("boot"), fx.get("record")) if c["dead"] else []
        if not early:
            return None
        said = reap_dead({u: c["dead"][u] for u in early}, now, fx.get("reap"), boot=fx.get("boot"),
                         record=fx.get("record"))
        c["said"] = (list(c.get("said") or []) + said)[-8:]
        return said
    c["at"] = now
    said = []
    try:
        said.append(str((fx.get("backfill") or (lambda: DH.backfill_cost(apply=True)[1].splitlines()[0]))()))
    except Exception as e:      # noqa: BLE001
        said.append("backfill-cost failed: %s: %s" % (e.__class__.__name__, str(e)))
    said += reap_dead(c["dead"], now, fx.get("reap"), boot=fx.get("boot"), record=fx.get("record"))
    c["said"] = said[-8:]
    return said


def launched_before_boot(units, boot=None, record=None):
    """-> the units of `units` whose run record was launched before this machine's boot (DH.boot_facts; `boot` a test's
    stand-in): their own finish died with the machine, so none can still be running. An unreadable boot or record names
    none."""
    if not units:
        return []
    b = (boot or DH.boot_facts)()
    bt = b.get("boot") if isinstance(b, dict) else None
    if not isinstance(bt, (int, float)):
        return []
    out = []
    for u in sorted(units):
        try:
            rec = (record or DH.read_record)(u)
        except Exception:  # noqa: BLE001 - a record that cannot be read waits as before
            rec = None
        if isinstance(rec, dict) and isinstance(rec.get("at"), (int, float)) and rec["at"] < bt:
            out.append(u)
    return out


def reap_dead(seen, now, reap=None, boot=None, record=None):
    """The one rule that ends a dead run, for this tick and the ticket lane's (list_dispatch.reap_dead_lane_runs):
    each unit of `seen` ({unit: when first seen dead}) dead for DEAD_WAIT_S or more is finished and returned
    (reap_run). A unit launched before this machine's boot is finished at once (launched_before_boot: its own finish
    died with the machine). -> the lines said. One reap that raises is a line, never the caller's crash."""
    said = []
    young = [u for u, since in seen.items() if now - since < DEAD_WAIT_S]
    early = set(launched_before_boot(young, boot, record)) if young else set()
    for u, since in sorted(seen.items()):
        if now - since < DEAD_WAIT_S and u not in early:
            continue
        try:
            said.append(str((reap or reap_run)(u)))
        except Exception as e:  # noqa: BLE001
            said.append("finishing dead run %s failed: %s: %s" % (u, e.__class__.__name__, e))
    return said


def _row_takes_claude_slot(r):
    """True when row `r` currently holds or claims a Claude advancing-mod run slot."""
    non_claude = set(r.get("non_claude_live") or ())
    live = r.get("live")
    if isinstance(live, list):
        if any(isinstance(u, str) and u and u not in non_claude and not u.startswith(NON_CLAUDE_UNIT_PREFIXES)
               for u in live):
            return True
    if r.get("decision") in ("launched", "would_launch", "settling"):
        if (not r.get("whole_job") and not r.get("cert_rerun_key")
                and not r.get("game_deploy_start") and not r.get("beside")):
            return True
    return False


def _slots_occupied(r, rows=None):
    """True when a `slots_full` row is queued behind live, launching, or settling Claude advancing-mod runs filling
    the slot cap, rather than held at zero capacity (`max_live == 0` with no Claude advancing-mod run live)."""
    if r.get("decision") != "slots_full":
        return False
    if "slots_occupied" in r:
        return bool(r["slots_occupied"])
    why = str(r.get("why") or "")
    m = re.match(r"^\s*(\d+)\s+live Claude runs on advancing mods", why)
    if m:
        return int(m.group(1)) > 0 or " ahead of it on the advancing list" in why
    if rows:
        return any(x.get("mod") != r.get("mod") and _row_takes_claude_slot(x) for x in rows)
    return False


def _is_idle_owed(r, rows=None):
    """True when row `r` is an advancing offline-build mod currently counted as idle-owed (nothing running, nothing
    launched, not paused/held/owner/planned/rested/settling/whole_job_queued, and not queued at `slots_full` behind
    active Claude advancing-mod runs filling the slot cap)."""
    return (r.get("stage") == "offline_build"
            and r.get("owed") in OWED
            and not r.get("live")
            and r.get("decision") not in NON_IDLE_DECISIONS
            and r.get("klass") not in NON_IDLE_KLASSES
            and not r.get("pipeline_paused")
            and not _slots_occupied(r, rows))


def reading(cfg, rows, now):
    owed = [r for r in rows if _is_idle_owed(r, rows)]
    mx = max([r.get("idle_min") or 0 for r in owed] or [0])
    over = [r["mod"] for r in owed if (r.get("idle_min") or 0) > cfg.get("idle_alarm_min", 60)]
    return {"schema": 1, "at": now, "at_pac": pac(now), "enabled": bool(cfg.get("enabled")),
            "build_provider": cfg.get("build_provider"),
            "steward_provider": cfg.get("steward_provider"),
            "blind_provider": cfg.get("blind_provider"),
            "in_game_provider": cfg.get("in_game_provider"),
            "idle_owed_max_min": mx, "idle_owed_mods": over, "idle_alarm_min": cfg.get("idle_alarm_min", 60),
            "launched": [{"mod": r["mod"], "unit": r.get("unit"), "item": r.get("item"),
                          **({"provider": r["provider"]} if r.get("provider") else {})} for r in rows
                         if r.get("decision") == "launched"],
            "needs_conductor": [r["need"] for r in rows if r.get("need")],
            "mods": {r["mod"]: {k: r.get(k) for k in ("decision", "why", "stage", "owed", "refused", "live",
                                                       "non_claude_live", "idle_min", "stage_tokens", "stage_live",
                                                       "cycle", "visit", "exit", "klass", "stop_lifted", "batch",
                                                       "launch", "pipeline_paused", "build_provider",
                                                       "steward_provider", "blind_provider", "in_game_provider",
                                                       "stopped", "landing", "far_live", "whole_queued",
                                                       "games_full")
                                if k not in ("non_claude_live", "stopped", "landing", "far_live", "whole_queued",
                                             "games_full") or r.get(k)}
                     for r in rows}}


CLONE_FETCH_S = 30          # the tick's fetch of its own clone
# budget: danger=the tick launches from a clone that is behind origin; ends no work: the tick launches nothing and says so; the
# budget: next tick reads again
CLONE_STALE_MIN = 5.0     # the tick's own launch stop (the alarm's line is 15 min): past it the tick launches nothing
# budget: danger=a refused fetch read as level with origin; ends no work: the reading says: could not look
CLONE_BLIND_S = 900         # a refused fetch with origin/main's ref unmoved this long is no reading, not "level"


def clone_counts(root):
    """-> (behind, ahead) of this clone's HEAD against origin/main after a fetch, or (None, why). The timers run from
    this clone (/home/mandrake/rm/dispatch), so behind origin they run stale code with every other reading sane: it sat
    ahead 7 / behind 49 for 40 min on 2026-11-15 (RIMMANDRAKE_UNJAM_DISPATCH_CLONE_TWO_WRITERS_BLOCK_EACH_REBASE). A
    refused fetch leaves the old ref, which reads 0 behind however far origin went: past CLONE_BLIND_S that is blind."""
    def git(*a, t=60):
        return subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=t)
    try:
        got = git("fetch", "-q", "origin", "main", t=CLONE_FETCH_S)
        if got.returncode:
            gd = git("rev-parse", "--absolute-git-dir").stdout.strip()
            try:
                age = time.time() - os.stat(os.path.join(gd, "logs", "refs", "remotes", "origin", "main")).st_mtime
            except OSError:
                age = None
            if age is None or age > CLONE_BLIND_S:
                return None, "fetch refused and origin/main %s: %s" % (
                    "has no reflog" if age is None else "unmoved for %d min" % (age // 60), got.stderr.strip())
        r = git("rev-list", "--left-right", "--count", "HEAD...origin/main")
    except (OSError, subprocess.SubprocessError) as e:
        return None, "clone unreadable: %s" % e
    n = r.stdout.split()
    if r.returncode or len(n) != 2:
        return None, "clone unreadable: %s" % (r.stderr.strip() or r.stdout.strip())
    return int(n[1]), int(n[0])


def clone_head(root):
    """-> probe_result value(sha of the newest origin/main commit HEAD holds: their merge-base), or
    could_not_look(why) when git cannot say. The tick passes a blind answer to clone_reading as head=None, which never
    restarts the clock."""
    import probe_result as PR
    try:
        r = subprocess.run(["git", "-C", root, "merge-base", "HEAD", "origin/main"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return PR.could_not_look("git merge-base HEAD origin/main: %s" % e)
    sha = r.stdout.strip()
    if r.returncode or not sha:
        return PR.could_not_look("git merge-base HEAD origin/main: rc %s %s" % (r.returncode, r.stderr.strip()))
    return PR.value(sha)


def _head_sha(answer):
    """clone_head's answer as clone_reading's head: the sha, or None for a blind read (unknown never resets)."""
    return answer.value if getattr(answer, "ok", False) else (answer if isinstance(answer, str) else None)


def clone_reading(st, now, got, head=None):
    """The clone's distance from origin/main and how long it has been behind, carried in state.json between ticks:
    behind_since is the first tick that saw THIS HEAD behind, level_at the last tick that saw it level (its last good
    sync). The danger is old code, and the code is as old as the clone's last pull: under steady origin churn the clone
    fast-forwards every ~90 s and still reads behind on every tick, which crossed CLONE_STALE_MIN on a healthy clone
    (RIMMANDRAKE_MEASURE_CLONE_LAG_FROM_LAST_PULL_CHURN_TRIPS, 2026-11-19). `head` is the newest origin/main commit
    the clone holds (clone_head), so a known one that moved since the last tick restarts the clock, whatever the clone
    holds unpushed: a ledger commit waiting for its push read as a 17.8 min stick on a clone that pulled 25 times in
    25 min, and held every launch (OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW, 2026-12-10). An unknown one (None) never
    restarts it, and local commits do not move it, so a clone that pulls nothing keeps counting. Minutes count from behind_since, not from
    commit dates: a commit pushed hours after it was made is new here."""
    c = st.setdefault("clone", {})
    behind, ahead = got
    out = {"at": now, "level_at": c.get("level_at"), "level_pac": pac(c["level_at"]) if c.get("level_at") else None}
    if behind is None:
        return dict(out, measured=False, why=ahead)
    moved = bool(head and c.get("head") and head != c["head"])
    if head:
        c["head"] = head
    if behind:
        if moved:
            c["behind_since"] = now
        c.setdefault("behind_since", now)
    else:
        c.pop("behind_since", None)
        c["level_at"] = now
    since = c.get("behind_since")
    return dict(out, measured=True, behind=behind, ahead=ahead, behind_since=since,
                behind_min=round((now - since) / 60.0, 1) if since else 0.0,
                level_at=c.get("level_at"), level_pac=pac(c["level_at"]) if c.get("level_at") else None)


TICK_UNIT, TICK_S = "rm-maturation-dispatch.timer", 60     # the timer that writes the reading, and its interval
UNIT_RX = re.compile(r"\brm-[A-Za-z0-9_@-]+(?:\.service)?")


def clone_line(c):
    if not c.get("measured"):
        return "clone: UNMEASURED (%s); last level %s" % (c.get("why"), c.get("level_pac") or "never seen")
    if c.get("behind"):
        return "clone: BEHIND origin/main by %d (ahead %d) for %s min; last level %s: its timers run old code" % (
            c["behind"], c.get("ahead") or 0, c.get("behind_min"), c.get("level_pac") or "never seen")
    return "clone: level with origin/main%s" % (" (ahead %d, not yet pushed)" % c["ahead"] if c.get("ahead") else "")


def stale_clone_line(c, clone_sync=None):
    """-> the tick's Needs Conductor / journal stale_clone line, naming `clone_sync` (e.g. a verified_pointer
    import mismatch or other seat_sync refusal) as its cause when present."""
    cause = "; cause: %s" % clone_sync if clone_sync else ""
    return "stale_clone: nothing launched; %s%s (OPS_DISPATCH_CLONE_BEHIND_UNSTICK)" % (clone_line(c), cause)


def running_code_part(rd):
    """-> suffix naming the commit whose code the tick loaded (e.g. a verified-pointer overlay under a newer HEAD),
    or empty when no running_code reading is present on rd."""
    if rd.get("running_code"):
        return "; running code %s" % str(rd["running_code"])[:10]
    if rd.get("running_code_why"):
        return "; running code UNMEASURED (%s)" % rd["running_code_why"]
    return ""


def status_lines(rd, now, unit_state=None):
    """`status`: the reading's age leads when it is older than two ticks (then nothing below it is current), and a
    "waiting on <unit>" whose unit has ended says DEAD, so a stopped tick cannot leave a dead run reading as live.
    A run still on record as running on another host is that host's to judge: this machine's systemd never holds it."""
    if unit_state is None:
        import role_launch as RL
        unit_state = RL.unit_state
    age = now - float(rd.get("at") or 0)
    if age > 2 * TICK_S:
        t = unit_state(TICK_UNIT)
        head = "reading is %d min old: the tick is %s; nothing below is current (reading at %s)" % (
            age // 60, "paused/stopped (%s %s)" % (TICK_UNIT, t) if t in DH.DEAD_STATES else
            "not writing it (%s %s; see journalctl --user -u rm-maturation-dispatch)" % (TICK_UNIT, t), rd["at_pac"])
    else:
        head = "reading at %s" % rd["at_pac"]
    out = [head] + ([clone_line(rd["clone"]) + running_code_part(rd)] if rd.get("clone") else [])
    for mod, r in rd["mods"].items():
        txt = r.get("status") or r["why"]
        if r.get("klass") == "wait" or "waiting on" in (txt or ""):
            units = list(dict.fromkeys(UNIT_RX.findall(txt or "") + [u for u in (r.get("live") or [])
                                                                    if isinstance(u, str)]))
            records = {u: DH.read_record(u, create=False) for u in units}
            far = {u: x["host"] for u, x in records.items()
                   if x and x.get("host") and x.get("status") in ("launching", "running")}
            dead = ["%s %s" % (u, st) for u, st in ((u, unit_state(u)) for u in units if u not in far)
                    if st in DH.DEAD_STATES]
            if far:
                txt = "%s [on %s: not read from here]" % (txt, ", ".join(sorted(set(map(_GN.show_machine, far.values())))))
            if dead:
                txt = "%s [DEAD: %s; the next tick re-decides]" % (txt, ", ".join(dead))
        out.append("%-20s %-7s %-13s %s (%s min)" % (mod, r.get("klass"), r["decision"], txt, r.get("for_min", "?")))
    for k in ("paused", "owner", "stalled"):
        if rd.get(k):
            out.append("%s: %s" % (k, "; ".join(rd[k])))
    out += rd.get("voids") or []
    return out


def void_why(unit, record=None):
    """-> why a run is VOID (a standing hand void, or a system cause on its record), or "" (it counts; or its record
    cannot be read: UNMEASURED, judged as before)."""
    if not unit:
        return ""
    v = RV.active().get(unit)
    if v:
        return "hand void %s: %s" % (v.get("id"), v.get("why"))
    return RV.system_cause((record or DH.read_record)(unit))


def stop_ended_why(s, unit):
    """-> why a run's end is no try at its refusals: it ended on a stop order of the report cards (his hold, a `pipe
    off`, a passed spend line) or was cut for not taking one (report_cards.observe); "" otherwise. A run stopped from
    outside spent no trial (RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT)."""
    if unit and unit in ((s or {}).get("cut") or {}):
        return "cut by its stop order: only the act in flight is void"
    if unit and unit in ((s or {}).get("stop_ordered") or {}):
        return "ended on its stop order (a real stop reached the live run)"
    return ""


def still_retried(cfg, book, x, mod=None):
    """-> True for a never-started launch the tick still tries again (its tries are the retry's own, not a trial):
    a blind or in-game one by retriable, a steward or fixer one by the gate's own rule (maturation_autonomy._gate)."""
    if book in ("blind_auto", "ingame_auto"):
        return retriable(cfg, x, mod=mod)
    if book in ("steward", "fixers"):
        if isinstance(x, dict) and x.get("wait") and x.get("failed"):
            return True
        return bool((AUT.transient(x.get("failed")) or code_changed(cfg, x)) and AUT.tries_left(cfg, mod, x.get("tries")))
    return book != "holder_road_back"    # a holder run that never started is no try at its items


def kill_resumed(cfg, book, x, why, mod=None):
    """-> True for a KILLED blind or in-game run the tick still resumes (retriable: fewer than launch_tries kills)."""
    return (book in ("blind_auto", "ingame_auto") and str(why).startswith(("killed", "its unit died"))
            and not x.get("failed") and AUT.tries_left(cfg, mod, len(x.get("killed_before") or []) + 1))


def entry_mods(st):
    """-> {id(entry): mod} for every book entry in the tick's state (a list's dicts, a dict's dict values)."""
    out = {}
    for mod, s in ((st or {}).get("mods") or {}).items():
        for v in (s.values() if isinstance(s, dict) else ()):
            for x in (v if isinstance(v, list) else v.values() if isinstance(v, dict) else ()):
                if isinstance(x, dict):
                    out[id(x)] = mod
    return out


def system_fault_stop(cfg, st, rows, launches):
    """A mod with run_void.SYSTEM_FAULT_LIMIT system faults since its last clear launches nothing and reads
    system_fault (alarm OPS_MATURATION_SYSTEM_FAULT_LOOP): an endless relaunch is stopped without spending a trial."""
    most = int(cfg.get("system_fault_limit", RV.SYSTEM_FAULT_LIMIT))
    for r in rows:
        s = (st.get("mods") or {}).get(r["mod"]) or {}
        n = RV.faults(s)
        if n >= most and r["mod"] in launches:
            last = ([f for f in s.get("system_faults") or [] if RV.counted_fault(f)] or [{}])[-1]
            r.update(decision="system_fault", why="%s: %d system faults since the last clear (limit %d), the last %s: "
                     "%s; no trial is spent; read the cause, then `maturation_dispatch.py clear %s --why ...`" % (
                         RV.ALARM_ID, n, most, last.get("unit") or "a launch", last.get("cause"), r["mod"]))
            launches = [m for m in launches if m != r["mod"]]
    return launches


# rows the repair gate leaves as they are: a run live on the mod, or a stop someone chose
REPAIR_KEEP = {"live", "owner_hold", "pipeline_paused", "control_off", "not_advancing", "disabled", "stale_clone",
               "system_fault"}
# Repair retry counts live in the control store. Each next decision reads its current setting.
# budget: danger=a launch is sent again every tick into the same refusal (the night of 2026-11-20); ends no work: a wait before
# budget: the next try
VOID_REPAIR_WAIT_S = 3600   # after a killed repair run (danger and evidence: as mod_pipeline.repair_launch_most, a launch re-sent each tick)


def repair_launch(root, cfg, mod, records, kind="form", item=None, fx=None):
    """The tick's repair run: file one item for it (fit_name), publish, and launch form_fault.repair_brief on it.
    Under `mod_pipeline.steward_provider` = gemini|codex, sends a whole job (`whole_jobs.send`, build_mod=mod) and
    never falls back to Claude; when unset or claude, launches through detached_helper (opus, fix_cap_tokens).
    -> (ok, text, unit). A launcher that repaired the input in place returns (True, how, None): the repair is done at
    once and the mod goes on in the same tick."""
    fx = fx or {}
    prov = steward_provider(cfg, mod)
    if prov != DEFAULT_BUILD_PROVIDER:
        avail, details = check_provider_hosts(cfg, mod, prov, fx)
        if not avail:
            return False, ("repair provider %s has no room and no sign-in on any permitted host (%s); "
                           "not falling back to Claude" % (prov, details or "no permitted host signed in")), None
    do_file = fx.get("file", file_and_publish)
    do_publish = fx.get("publish", publish_filed)
    known = fx["known"]() if "known" in fx else known_items()
    what = FF.what_of(records[0].get("text") or records[0].get("cause") or "", 120)
    if item:        # a try that filed its item and then failed: the same item again, published, never a new one
        ok, text = do_publish(item)
        text = "retry of %s, filed earlier; %s" % (item, text)
    else:
        item = fit_name(["RIMMANDRAKE", "REPAIR", "@" + mod, "FORM" if kind == "form" else "FAULT",
                         "REFUSAL" if kind == "form" else "LOOP", "?AT", "?THE", "?GATE"], known)
        if not item:
            return False, "no free item name", None
        fkw = {"provider": prov} if prov != DEFAULT_BUILD_PROVIDER and _takes(do_file, "provider") else {}
        ok, text = do_file(item, "Repair %s's %s refusal where it was found: %s" % (
            mod, "form" if kind == "form" else "fault-loop", what),
            "the tick's repair run (form_fault): %s" % what, **fkw)
    if not ok:
        return False, text, None
    brief = FF.repair_brief(mod, records, kind)
    if prov != DEFAULT_BUILD_PROVIDER:
        if "whole_send" in fx:
            do_send = fx["whole_send"]
        else:
            import whole_jobs as WJ
            do_send = WJ.send
        try:
            res = send_mod_build(do_send, item, prov, brief, mod)
        except Exception as exc:  # noqa: BLE001 - treat send error as refusal, never fall back to Claude
            res = {"item": item, "decision": "refused", "why": "%s: %s" % (type(exc).__name__, exc)}
        if isinstance(res, dict) and res.get("decision") == "queued":
            # Keep a non-None sentinel unit when queued for room so form_repair_step never mistakes it for route-1 done.
            unit = res.get("unit") or ("whole-job:" + item)
            return True, "%s; %s" % (text, res.get("why") or "queued"), unit
        rwhy = (res.get("why") if isinstance(res, dict) else None) or "whole-job send refused"
        return False, "%s; %s whole-job send refused (%s); not falling back to Claude" % (text, prov, rwhy), None
    cap = cfg.get("fix_cap_tokens") or 2_500_000
    do_brief = fx.get("launch_brief", AUT.launch_brief)
    rc, out, unit = do_brief(item, brief, "opus", cap)
    return bool(rc == 0 and unit), "%s; %s" % (text, launch_said(out, rc, unit)), unit


def repair_launcher(fx):
    """-> the repair launcher for this tick: fx["repair_launch"]; the real repair_launch ONLY when the tick runs with no
    fixtures at all (fx empty: the live tick). A tick with stand-ins (a selftest) and no repair launcher gets None and
    launches nothing real (2026-11-21 12:48 AM PST: the first draft fell back to the real launcher inside selftests,
    which filed 4 real items and started 3 real runs)."""
    if "repair_launch" in (fx or {}):
        return fx["repair_launch"]
    return None if fx else repair_launch


def repair_sync(st, now, fx=None):
    """At the tick's start, before the fault loop reads its count: each running repair run (form and fault-loop) whose
    run ended is marked done (form_fault.sync_repairs); an ended fault-loop repair resets the count."""
    fx = fx or {}
    has_whole = any(
        isinstance(r, dict) and r.get("state") == "running" and FF.is_whole_repair(r)
        for s in ((st or {}).get("mods") or {}).values() if isinstance(s, dict)
        for kind in ("form_repairs", "fault_repairs") for r in s.get(kind) or []
    )
    ws = _whole_job_state(fx) if has_whole else None
    return FF.sync_repairs(st, fx.get("record") or DH.read_record, now, live=fx.get("live", DH.live_status),
                           whole_state=ws)


def form_repair_step(root, cfg, st, rows, launches, now, apply, fx=None, landing=None):
    """A mod that owes a form repair (form_fault.owe_repair) launches nothing of its own: the tick never re-sends a
    refused input unchanged. It starts ONE repair run with the refusals as its brief (apply only), and the mod's row
    reads `repairing: <what>`. A running repair whose run ended is marked done first; the mod then launches again once
    the code the tick runs holds the repair's fix (landing, repair_landing; None: no wait, a caller with stand-ins).
    -> the launches left."""
    fx = fx or {}
    do = repair_launcher(fx)
    mods = st.get("mods") or {}
    for r in rows:
        s = mods.get(r["mod"])
        # an owed record whose refusal ends by itself (a pool clone refused: AUT.wait_refusal) is no fault of form: it
        # owes no repair run, and the mod's act is tried again (RIMMANDRAKE_UNBLOCK_PYRE_VISIT_SIX_HELD_BY_AN_ART_PICK_
        # THAT_IS_HIS). State "wait" is neither open nor done, so its fingerprint never reads as a repair that did not hold
        for x in (s.get("form_repairs") or []) if isinstance(s, dict) else []:
            if isinstance(x, dict) and x.get("state") == "owed" and FF.fault_class(x.get("text")) == "wait":
                x.update(state="wait", ended_at=now, how="a cause that ends by itself, no repair owed")
        rep = FF.open_repair(s) if isinstance(s, dict) else None
        if not rep:
            launches = landing_wait(r, s, launches, landing, now)
            continue
        owed = [x for x in s.get("form_repairs") or [] if isinstance(x, dict) and x.get("state") == "owed"]
        if apply and do and owed and not any(x.get("state") == "running" for x in s.get("form_repairs") or []):
            if int(rep.get("repair_tries") or 0) >= CS.setting("mod_pipeline.repair_launch_most"):
                r["need"] = ("%s: the repair run for %s was refused %d times (the last: %s); the Conductor reads it" % (
                    r["mod"], rep["what"], rep["repair_tries"], FF.what_of(rep.get("launch_failed"))))
            else:
                filed = next((x.get("item") for x in owed if x.get("item")), None)
                try:
                    ok, text, unit = do(root, cfg, r["mod"], owed, kind="form",
                                        **({"item": filed} if filed and _takes(do, "item") else {}))
                except Exception as e:      # noqa: BLE001  the repair launcher failing is that row's line, never a crash
                    ok, text, unit = False, "%s: %s" % (type(e).__name__, e), None
                m = re.search(r"\b(?:filed|retry of) (RIMMANDRAKE_[A-Z0-9_]+)", str(text))
                rep_item = (m.group(1) if m else
                            (unit[len("whole-job:"):] if isinstance(unit, str) and unit.startswith("whole-job:") else filed))
                sprov = steward_provider(cfg, r["mod"])
                is_wj = bool(unit and (str(unit).startswith(("rm-gemini-job-", "rm-codex-job-", "whole-job:"))
                                       or sprov != DEFAULT_BUILD_PROVIDER))
                for x in owed:
                    if rep_item:
                        x["item"] = rep_item
                    if ok and not unit:     # the launcher repaired it in place (route 1): done, the mod goes on now
                        x.update(state="done", started_at=now, ended_at=now, how=text)
                    elif ok:
                        x.update(state="running", unit=unit, started_at=now)
                        if is_wj:
                            x.update(whole_job=True, provider=sprov)
                    elif FF.fault_class(text) == "wait":     # a cause that ends by itself: no try spent
                        x.update(launch_failed=text)
                    else:
                        x.update(launch_failed=text, repair_tries=int(x.get("repair_tries") or 0) + 1)
                if not ok and _is_missing_provider(None, text):
                    r["provider_stop"] = {"mod": r["mod"], "provider": sprov, "item": rep_item,
                                          "key": "nosignin|repair|%s|%s" % (r["mod"], sprov), "why": text}
        rep = FF.open_repair(s)
        if not rep:
            continue
        sprov = steward_provider(cfg, r["mod"])
        if rep.get("unit"):
            how = ("%s whole-job repair %s" % (rep.get("provider") or sprov, rep["unit"])
                   if FF.is_whole_repair(rep) else "repair run %s" % rep["unit"])
            if rep.get("shared_from"):
                how = "%s's %s of the same refusal" % (rep["shared_from"], how)
        elif rep.get("launch_failed"):
            how = "the repair launch was refused: %s" % FF.what_of(rep.get("launch_failed"))
        elif sprov != DEFAULT_BUILD_PROVIDER:
            r["repair_provider"] = sprov
            r["repair_whole_job"] = True
            how = "a %s whole-job repair run starts" % sprov if apply and do else "would start a %s whole-job repair run" % sprov
        else:
            how = "a repair run starts" if apply and do else "would start a repair run"
        line = "repairing: %s (%s)" % (rep["what"], how)
        r["repairing"] = line
        if r["mod"] in launches:
            launches = [m for m in launches if m != r["mod"]]
            r.update(decision="repairing", why="%s; it would have launched: %s" % (line, r.get("why") or "-"))
        elif r.get("decision") not in REPAIR_KEEP:
            r.update(decision="repairing", why=line)
    return launches


def fault_repair_step(root, cfg, st, rows, now, apply, fx=None):
    """When the fault loop trips (a row reads system_fault), the tick starts the repair itself: ONE repair run with the
    faults' causes as its brief, said on the row. When it ends, form_fault.sync_repairs resets the count (auto_cleared).
    A trip after mod_pipeline.fault_repairs_most repair runs since the last hand clear names the Conductor and starts none."""
    fx = fx or {}
    do = repair_launcher(fx)
    mods = st.get("mods") or {}
    for r in rows:
        s = mods.get(r["mod"])
        if r.get("decision") != "system_fault" or not isinstance(s, dict):
            continue
        hand = max([c.get("at") or 0 for c in s.get("cleared") or [] if isinstance(c, dict)] or [0])
        reps = [x for x in s.get("fault_repairs") or [] if isinstance(x, dict) and (x.get("at") or 0) > hand]
        dead = reps[-1] if reps and reps[-1].get("state") == "void" else None
        reps = [x for x in reps if x.get("state") != "void"]     # a killed repair run is none of them (failure_class)
        live = next((x for x in reps if x.get("state") == "running"), None)
        if live:
            r["why"] += "; repairing: repair run %s is on it" % live.get("unit")
            continue
        if len(reps) >= CS.setting("mod_pipeline.fault_repairs_most"):
            r["need"] = ("%s: the fault loop tripped again after %d repair runs (%s): the fix is unknown; the Conductor "
                         "reads it" % (r["mod"], len(reps), ", ".join(str(x.get("unit")) for x in reps)))
            r["why"] += "; " + r["need"]
            continue
        if dead and now < (dead.get("ended_at") or 0) + VOID_REPAIR_WAIT_S:
            r["why"] += "; repair run %s did not count (%s): the next one in %d min" % (
                dead.get("unit"), dead.get("void"), ((dead.get("ended_at") or 0) + VOID_REPAIR_WAIT_S - now) / 60)
            continue
        if not (apply and do):
            sprov = steward_provider(cfg, r["mod"])
            if sprov != DEFAULT_BUILD_PROVIDER:
                r["repair_provider"] = sprov
                r["repair_whole_job"] = True
                r["why"] += "; would start a %s whole-job repair run" % sprov
            else:
                r["why"] += "; would start a repair run"
            continue
        t0 = max([hand] + [x.get("at") or 0 for x in s.get("auto_cleared") or [] if isinstance(x, dict)])
        causes = [{"where": "%s %s" % (f.get("book"), f.get("unit") or f.get("key") or ""), "text": f.get("cause")}
                  for f in s.get("system_faults") or [] if RV.counted_fault(f) and (f.get("at") or 0) > t0]
        try:
            ok, text, unit = do(root, cfg, r["mod"], causes or [{"text": r.get("why")}], kind="fault")
        except Exception as e:      # noqa: BLE001
            ok, text, unit = False, "%s: %s" % (type(e).__name__, e), None
        sprov = steward_provider(cfg, r["mod"])
        if ok and not unit:     # repaired in place: the count resets now
            s.setdefault("fault_repairs", []).append({"at": now, "unit": None, "state": "done", "n": RV.faults(s),
                                                      "ended_at": now, "how": text})
            s.setdefault("auto_cleared", []).append({"at": now, "why": "the tick's repair on the fault loop: %s" % text})
            r["why"] += "; repaired in place: %s" % text
        elif ok:
            m = re.search(r"\b(?:filed|retry of) (RIMMANDRAKE_[A-Z0-9_]+)", str(text))
            rep_item = (m.group(1) if m else
                        (unit[len("whole-job:"):] if isinstance(unit, str) and unit.startswith("whole-job:") else None))
            is_wj = bool(str(unit).startswith(("rm-gemini-job-", "rm-codex-job-", "whole-job:"))
                         or sprov != DEFAULT_BUILD_PROVIDER)
            frec = {"at": now, "unit": unit, "state": "running", "n": RV.faults(s)}
            if rep_item:
                frec["item"] = rep_item
            if is_wj:
                frec.update(whole_job=True, provider=sprov)
            s.setdefault("fault_repairs", []).append(frec)
            r["why"] += "; repairing: the tick started %s %s on it" % (
                "%s whole-job repair" % sprov if is_wj else "repair run", unit)
        else:
            if _is_missing_provider(None, text):
                r["provider_stop"] = {"mod": r["mod"], "provider": sprov,
                                      "key": "nosignin|fault_repair|%s|%s" % (r["mod"], sprov), "why": text}
            r["why"] += "; the repair run did not start (%s): the next tick tries again" % FF.what_of(text)
    return rows


def resolve_landings(st, landing, now, mods=None):
    """Evaluate pending form-repair landings once before decide() runs, so a certificate refusal read on older code
    never books 'did not hold' or owes a second repair run before landing_wait runs
    (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_FOUR). Records whose landing returns True get
    landed_at = now; records still waiting return {mod: (rec, got, why)} for reuse by decide() and landing_wait()."""
    held = {}
    if not landing:
        return held
    scope = set(mods) if mods is not None else None
    for mod, s in ((st or {}).get("mods") or {}).items():
        if scope is not None and mod not in scope:
            continue
        if not isinstance(s, dict) or FF.open_repair(s):
            continue
        w = FF.landing(s)
        if not w:
            continue
        try:
            got, why = landing(w)
        except Exception as e:      # noqa: BLE001  could not look: the mod waits, said
            got, why = None, "could not look: %s: %s" % (type(e).__name__, e)
        if got is True:
            w["landed_at"] = now
        else:
            held[mod] = (w, got, why)
    return held


def landing_wait(row, s, launches, landing, now):
    """A repair run that ended done (form_fault.landing) whose fix the code this tick runs does not hold yet: the mod
    launches nothing and its row reads `repairing:` with the reason, a wait that ends by itself when the clone's code
    moves (RIMMANDRAKE_REPAIR_GRAFFITI_FORM_REFUSAL_AT_THE_RUN_TWO: the act resent on the pointer's older code came
    back refused, was booked as a repair that did not hold, and cost a second repair run). True from landing ends the
    wait for good (landed_at). -> the launches left."""
    w = FF.landing(s) if isinstance(s, dict) and landing else None
    if not w:
        return launches
    try:
        got, why = landing(w)
    except Exception as e:      # noqa: BLE001  could not look: the mod waits, said
        got, why = None, "could not look: %s: %s" % (type(e).__name__, e)
    if got is True:
        w["landed_at"] = now
        return launches
    line = "repairing: %s (%srepair run %s ended; its fix acts once the code this tick runs holds it: %s)" % (
        w.get("what"), "%s's " % w["shared_from"] if w.get("shared_from") else "", w.get("unit") or "?", why)
    row["repairing"] = line
    # the wait as data for the reading (ops_watch.ingame_visit_owed): held False is a wait the verified pointer ends
    row["landing"] = {"held": got, "unit": w.get("unit"), "tip": w.get("tip")}
    if row["mod"] in launches:
        launches = [m for m in launches if m != row["mod"]]
        row.pop("need", None)
        row.update(decision="repairing", why="%s; it would have launched: %s" % (line, row.get("why") or "-"))
    elif row.get("decision") not in REPAIR_KEEP:
        row.pop("need", None)
        row.update(decision="repairing", why=line)
    return launches


def form_repair_rows(st, rows, now):
    """After execute: a launch this tick refused for a fault of form owes its repair now (form_fault.owe_repair) and its
    row reads `repairing:`, never launch_failed (a launch_failed row has no retry left); a wait keeps its wait."""
    for r in rows:
        if r.get("decision") != "launch_failed":
            continue
        text = str(r.get("why") or "")
        if FF.fault_class(text) != "form":
            continue
        s = (st.get("mods") or {}).get(r["mod"])
        if not isinstance(s, dict):
            continue
        held = FF.owe_repair(s, text, "%s %s" % (r["mod"], r.get("stage") or "launch"), now)
        if held:
            s.setdefault("system_faults", []).append({"at": now, "book": "launch", "key": r.get("item"), "unit": None,
                                                      "cause": held, "n": 1})
        new = s["form_repairs"][-1]
        other = (FF.share_repair(st, r["mod"], new) if new.get("state") == "owed" and new.get("at") == now
                 and new.get("seen") == 1 else None)
        how = ("%s's repair %s of the same refusal answers it; no repair run of its own" % (other, new.get("unit"))
               if other else "the next tick starts a repair run")
        r.update(decision="repairing", why="repairing: %s (refused for a fault of form; %s)" % (FF.what_of(text), how),
                 need=None)


def drain_gate(rows, launches, drain):
    """While the account drains before a planned switch (detached_helper.drain_refusal's text, or None), nothing
    launches: each row that would have launched reads account_hold, "waiting: account switch", a wait that counts no
    fault (RIMMANDRAKE_STOP_COUNTING_DRAIN_REFUSALS_AS_SYSTEM_FAULTS: three drain refusals paused FlowWorks). -> the
    launches left. Stage 3 whole-job builds (gemini/codex) use no Claude account and pass through."""
    if not drain:
        return launches
    kept = []
    for r in rows:
        if r["mod"] in launches:
            if r.get("whole_job"):
                kept.append(r["mod"])
                continue
            r.update(decision="account_hold", why="waiting: account switch: %s; it would have launched: %s" % (
                drain, r.get("why") or "-"))
    return kept


def _aut(rows, mod):
    return any(r["mod"] == mod and r.get("aut") for r in rows)


def builder_pass_units(st, mod, locks):
    """-> (units, why): the units of `mod`'s live ledger runs of an EARLIER stage than the visit (the builder or fixer run
    that moved the mod on and still goes) that hold an Arch game now (the lock's role_unit is the run's unit), or why the
    locks could not be read ([] and why: the caller sends as before, and says so). Such a run is writing early rows, which
    reach origin/main only when it lands; the lane's visit feed reads main, so it would run the same checks on the same
    build (FlowWorks 0.2.0 visit 2, 2026-12-09: 39 checks twice). The visit's own driver (stage in_game) holds games for
    the checks that carry no testq block; it holds back nothing."""
    runs = [r for r in (((st or {}).get("mods") or {}).get(mod) or {}).get("ledger_runs") or []
            if isinstance(r, dict) and r.get("unit") and not r.get("ended") and r.get("stage") != "in_game"]
    if not runs:
        return [], None
    bad = [l for l in locks or [] if not isinstance(l, dict) or l.get("state") == "UNKNOWN" or l.get("code") == 2]
    if bad:
        return [], "; ".join(str(l.get("cause") or l.get("state") or l) for l in bad if isinstance(l, dict)) or "a lock is unreadable"
    held = {l.get("role_unit") for l in locks or [] if l.get("state") == "HELD" and l.get("role_unit")}
    return sorted(r["unit"] for r in runs if r["unit"] in held), None


def ingame_testq(root, facts, holds, st=None, locks=None):
    """-> {mod: entry} for every in-game mod this tick read (the reading's `ingame_testq` block; page
    design/specs/2026-11-22-steve-idle-takeable/boundary.md): visit, opened, owed, blocked, held (the owner's hold),
    hold_unreadable, ran_in_visit (testq checks with a row in this visit's own folder) and scripts {id: {tier, build}}:
    the checks the visit runs (to_run) whose testq block goes by their own script on a tier (testq/stage6_checks.py), less
    those with a row of this visit. bridge_checks lists the checks the visit's driver owes: those with no testq block and
    no row in this visit, and those whose block names only modcheck chains and that have no row that counts in this
    visit. A chain job runs on modcheck's own list, which is no tier's list, so the lane never takes such a check for a
    visit (111 COULD NOT LOOK rows, 2026-12-06..12; design/RimMandrake/could_not_look_census_2026-12-13.md); its key
    `checks` is gone from the block.
    ops_watch reads this block (ingame_facts costs 5-16 s a mod, measured 2026-11-22; the tick already pays it).
    A mod that could not be read carries `error`, never an empty list."""
    out = {}
    for mod, f in sorted((facts or {}).items()):
        if not isinstance(f, dict) or f.get("stage") != "in_game":
            continue
        try:
            n = f.get("visit")
            tt, terr = M.read_json(root, mod, "version/test_table.json")
            tests = (tt or {}).get("tests") or {}
            # a run of the visit is a row in its own folder: an early row of the visit (carried_rows' `_early`) is one that
            # to_run already read, so a check it holds is owed again (a change since touched it), never ran
            # (OPS_INGAME_VISIT_NO_PROGRESS_FYQL: FlowWorks visit 2 owed 37 checks after three fixes, and the lane sent none)
            own_p = os.path.join(M.mod_dir(root, mod), M.INGAME_DIR, "visit_%s" % n, "rows.jsonl")
            own = M._jsonl(own_p) if os.path.exists(own_p) else []     # no file: the visit has yet to record a row
            if own is None:     # there and unreadable: the mod reads `error` (below), never as a visit with no runs
                raise ValueError("visit_%s/rows.jsonl is there and cannot be read" % n)
            ran = {r.get("test") or r.get("id") for r in own if isinstance(r, dict) and not M.BM.LK.spoiled(r)} - {None, ""}
            tq = set(f.get("testq") or [])
            chain_only, scripts = [], {}
            for k in f.get("to_run") or []:
                q = (tests.get(k) or {}).get("testq") if isinstance(tests.get(k), dict) else None
                if k in tq and isinstance(q, dict) and k not in ran:
                    if isinstance(q.get("check"), dict) and q["check"].get("tier"):
                        scripts[k] = {"tier": str(q["check"]["tier"]), "build": str(q["check"].get("build") or "release")}
                    elif any(isinstance(c, str) and c for c in q.get("chains") or []):
                        chain_only.append(k)        # the driver's: a chain job's row counts in no visit
            h = (holds or {}).get(OH.key(mod))
            out[mod] = {"visit": n, "opened": f.get("opened"), "owed": f.get("owed"),
                        "blocked": list(f.get("blocked") or []), "held": bool(h),
                        "hold_unreadable": bool(h and h.get("unreadable")), "ran_in_visit": sorted(ran & tq),
                        "scripts": scripts}
            units, bp_why = builder_pass_units(st, mod, locks)
            if bp_why:
                out[mod]["builder_pass_unread"] = bp_why
            elif units and scripts:      # its early rows are not on main yet: the lane waits for them
                out[mod]["builder_pass"] = {"units": units, "held_back": sorted(scripts)}
                out[mod]["scripts"] = {}
            if tt is None:
                out[mod]["error"] = "version/test_table.json: %s" % terr
                continue
            try:
                bridge = [k for k in f["to_run"] if "testq" not in tests[k]]
                if bridge:
                    path = os.path.join(M.mod_dir(root, mod), M.INGAME_DIR, "visit_%s" % n, "rows.jsonl")
                    try:
                        with open(path, encoding="utf-8") as rows:
                            recorded = M.BM.last_rows(json.loads(line) for line in rows if line.strip())
                    except FileNotFoundError:
                        recorded = {}     # a visit without rows has yet to record its checks
                    bridge = [k for k in bridge if k not in recorded]
                out[mod]["bridge_checks"] = bridge + [k for k in chain_only if k not in bridge]
            except (OSError, ValueError, KeyError, AttributeError, TypeError) as e:
                out[mod]["bridge_checks_error"] = "%s: %s" % (type(e).__name__, e)
        except Exception as e:      # noqa: BLE001  one mod unread is said, the others still read
            out[mod] = {"error": "%s: %s" % (type(e).__name__, e)}
    return out


def count_gate(cfg, rows, launches, holds):
    """The count of mods at once (`mod_pipeline.mods_at_once`, a control parameter and never a stop: his words of 8:28
    AM PST 2026-12-15): the first N unfinished advancing mods that are neither stopped nor held are worked; every launch
    of a mod after them is withheld, its row reads WAITING with its place in line. A count not yet set works every mod.
    -> the launches left (page design/specs/2026-12-15-temporary-stop/boundary.md)."""
    import temporary_stop as TS
    n = cfg.get("mods_at_once")
    stages = {r["mod"]: r.get("stage") for r in rows}
    order = TS.count_order([OH.key(m) for m in cfg.get("advancing") or []], set(holds or {}), n, stages=stages)
    waiting = {m for m, st in order.items() if st[0] == "waiting"}
    for r in rows:
        if r["mod"] in waiting and r["mod"] in launches:
            r.update(decision="waiting", klass="planned", why="%s; it would have launched: %s" % (
                TS.count_label(order[r["mod"]], n), r.get("why") or "-"))
    return [m for m in launches if m not in waiting]


def one_mod_gate(shipped, rows, launches):
    """-> `launches` less every mod that is not on the advancing list (the store's mod_pipeline.advancing, in `pipe
    queue` order and membership): his ruling of 9:28 AM PST 2026-12-02, only one mod advances at first. widen() adds each
    discovered concept to the tick's list, so a mod that waits reached a builder, a steward, an autolock or a certificate
    rerun once its hold and OFF switch were lifted (the noon rehearsal, design/specs/2026-12-02-noon-holds-off/
    runbook.md). Its row reads not_advancing, class held; a row that starts nothing is left as it is. Page:
    design/specs/2026-12-02-noon-holds-off/boundary.md, promise a-mod-off-the-advancing-list-gets-no-tick-launch."""
    base = list(shipped.get("advancing") or [])
    try:
        import control as C
        listed = C.queue_apply(base)
    except Exception:   # noqa: BLE001  the queue cannot be read: the store's own list stands (admission refuses anyway)
        listed = base
    keys = {OH.key(m) for m in listed}
    for r in rows:
        if r["mod"] in launches and OH.key(r["mod"]) not in keys:
            why = ("%s is not on the advancing list (mod_pipeline.advancing: %s), so its %s does not start; his "
                   "ruling of 9:28 AM PST 2026-12-02: only the mods on that list advance. To add it: ./pipe set "
                   "mod_pipeline.advancing '[...]' --why \"...\" (the owner or the Conductor)" % (
                       r["mod"], ", ".join(listed) or "none", r.get("aut") or "launch"))
            r.update(decision="not_advancing", klass="held", why=why, status=why)
            launches = [m for m in launches if m != r["mod"]]
    return launches


def bench(st, mods, now):
    """Each of `mods` is held or paused at this tick, so nothing is owed on it now: its idle clock stops (owed_since
    goes) and benched_at marks the tick, so that the clock starts again no earlier than the hold or pause's end
    (OPS_MATURATION_IDLE_ADVANCING_MOD_CBFQ_PJIH: a mod 4 min out of his hold read 121 min idle)."""
    for mod in mods:
        s = st.setdefault("mods", {}).setdefault(mod, {})
        s.pop("owed_since", None)
        s["benched_at"] = now


def _ensure_replay_facts(root, mod, f):
    """Fill f['red_seen_replay'] from root when f has a certificate with red_seen refusals and no precomputed list."""
    if not isinstance(f, dict) or "red_seen_replay" in f:
        return f
    cv = f.get("certificate")
    if isinstance(cv, dict) and any(isinstance(r, dict) and r.get("status") == "REFUSED"
                                    and r.get("clause") == "red_seen" for r in cv.get("rows") or []):
        f = dict(f, red_seen_replay=JC.replayable_red_seen(root, mod, cv))
    return f


def decide_off_cert_rerun(root, cfg, st, facts, off_mods, now):
    """For advancing mods parked under a control switch (`pipe off <Mod>`, never owner holds or unreadable stores):
    decide zero-token certificate restamp and applicable stored-patch `red_seen` replay only. Never launches a
    token-spending builder, judge, fixer or form repair, and never drives a game. -> (rows, launches)."""
    rows, launches = [], []
    for mod in off_mods:
        f = _ensure_replay_facts(root, mod, facts.get(mod) or {})
        if not isinstance(f, dict):
            continue
        live = [u for u in f.get("live_units") or [] if isinstance(u, str)]
        if live:
            continue
        s = st.setdefault("mods", {}).setdefault(mod, {})
        row = {"mod": mod, "stage": f.get("stage", UNM), "owed": f.get("owed"), "live": []}

        def put(decision, why, need=None, _row=row):
            _row.update(decision=decision, why=why)
            if need:
                _row["need"] = need

        got = cert_rerun_decide(cfg, s, f, row, put, now, allow_repair=False)
        if got == "launch":
            row["off_cert_rerun"] = True
            rows.append(row)
            launches.append(mod)
        elif got == "decided":
            row["off_cert_rerun"] = True
            rows.append(row)
    return rows, launches


def _standing_stop_for(st, mod):
    """-> a copy of `mod`'s standing stopped dict in state.json, or None."""
    if not isinstance(st, dict):
        return None
    mods_map = st.get("mods")
    if not isinstance(mods_map, dict):
        return None
    mod_key = OH.key(mod)
    entry = mods_map.get(mod)
    if not isinstance(entry, dict):
        entry = next((v for k, v in mods_map.items() if OH.key(k) == mod_key and isinstance(v, dict)), None)
    stop = entry.get("stopped") if isinstance(entry, dict) else None
    return dict(stop) if isinstance(stop, dict) and stop else None


def held_rows(holds, facts, st=None):
    """One row per mod the owner holds (mod_owner_hold.py): decision owner_hold, klass held, status HELD BY OWNER with his
    words, date and lift command. A run live on it is named and left to finish; a standing stop in state.json is surfaced."""
    out = []
    for mod, h in sorted(holds.items()):
        f = next((v for k, v in facts.items() if OH.key(k) == mod), None) or {}
        live = [u for u in f.get("live_units") or [] if isinstance(u, str)]
        nc = [u for u in live if is_non_claude_unit(u, f)]
        stop = _standing_stop_for(st, mod)
        txt = OH.status(h) + ("; %s live on it, allowed to finish" % ", ".join(live) if live else "")
        if stop:
            txt += "; standing stop: %s" % (stop.get("why") or "stopped")
        row = {"mod": mod, "stage": f.get("stage", UNM), "live": live, "decision": "owner_hold", "klass": "held",
               "status": txt, "why": txt, **({"non_claude_live": nc} if nc else {})}
        if stop:
            row["stopped"] = stop
        out.append(row)
    return out


def paused_rows(pz, mods, facts, st=None):
    """One row per mod paused alone (pipeline_pause.py): decision pipeline_paused, class planned (no alarm), the why,
    who and until; a run live on it is named and left to finish; a standing stop in state.json is surfaced."""
    out = []
    for mod in mods:
        f = facts.get(mod) or {}
        live = [u for u in f.get("live_units") or [] if isinstance(u, str)]
        nc = [u for u in live if is_non_claude_unit(u, f)]
        stop = _standing_stop_for(st, mod)
        txt = PP.reason(pz, mod) + ("; %s live on it, allowed to finish" % ", ".join(live) if live else "")
        if stop:
            txt += "; standing stop: %s" % (stop.get("why") or "stopped")
        row = {"mod": mod, "stage": f.get("stage", UNM), "live": live, "decision": "pipeline_paused",
               "klass": "planned", "pipeline_paused": txt, "status": txt, "why": txt,
               **({"non_claude_live": nc} if nc else {})}
        if stop:
            row["stopped"] = stop
        out.append(row)
    return out


@maturation_read_cache.reading()
def tick(root, cfg, apply, fx=None, now=None, page=False):
    """One tick; with apply, under the state lock from its read of state.json to its write. The tick's reads are
    shared inside one tick scope (tick_scope.py): the ledger is parsed, indexed and folded once, and a tick with no
    fixtures keeps the ledger's index across ticks in sdir()/kept (ledger_index.py;
    design/specs/2026-12-11-dispatch-tick-reads/boundary.md)."""
    import tick_scope as TS
    with TS.scope(kept_dir=None if fx else os.path.join(sdir(), "kept")):
        if not apply:
            return _tick(root, cfg, apply, fx, now, page)
        with state_lock():
            return _tick(root, cfg, apply, fx, now, page)


def size_spend_lines(root, cfg, st, now, fx=None):
    """A version at its lock gets its three stage spend lines from measured tokens per new or changed bar, before its
    first launch reads them (spend_lines.py; RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR). -> what each
    mod got, or {"_error": why} (no line written: the ceiling stands, said in the reading)."""
    try:
        import spend_lines as SL
        return SL.set_at_lock(root, cfg, st, cfg.get("advancing") or [], now, **((fx or {}).get("spend_lines") or {}))
    except Exception as e:      # noqa: BLE001  one step's fault never costs the tick
        return {"_error": "%s: %s" % (type(e).__name__, e)}


IDLE_SKIP_QUIET_DECISIONS = frozenset((
    "owner_hold", "control_off", "pipeline_paused", "disabled", "not_advancing",
    "owner", "blocked", "designer_blocked", "cards_open", "cycle_limit",
    "fixer_spent", "fix_chain_ended", "coverage_stop", "system_fault",
    "refused", "seed_refused", "designer_chain_cap",
))


def _stat_sig(path):
    """-> [mtime_ns, size_or_ctime_ns] | 'absent' | ('err', cause). Used by idle_fingerprint (never guesses unchanged)."""
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return "absent"
    except OSError as e:
        return ("err", "%s: %s" % (type(e).__name__, e))
    return [st.st_mtime_ns, st.st_ctime_ns if os.path.isdir(path) else st.st_size]


def _git_head(root):
    """-> (sha, None) | (None, why). One cheap rev-parse HEAD; failure disables idle skip."""
    import time_budget as TB
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True,
                           timeout=TB.CALL_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "git rev-parse: %s: %s" % (type(e).__name__, e)
    if r.returncode != 0 or not (r.stdout or "").strip():
        return None, "git rev-parse failed (rc=%s)" % r.returncode
    return r.stdout.strip(), None


def _ledger_sig(root):
    """-> ([[name, mtime_ns, size], ...], None) | (None, why) for infrastructure/state/ledger/events/."""
    d = os.path.join(root, "infrastructure", "state", "ledger", "events")
    if not os.path.isdir(d):
        return [], None
    try:
        rows = []
        for e in os.scandir(d):
            if e.is_file():
                s = e.stat()
                rows.append([e.name, s.st_mtime_ns, s.st_size])
        rows.sort()
        return rows, None
    except OSError as e:
        return None, "ledger scandir: %s: %s" % (type(e).__name__, e)


def _live_mod_units(fx):
    """-> (sorted unit list, None) | (None, why). Any live detached or Designer unit forces a full tick."""
    if fx and "live_mod_units" in fx:
        got = fx["live_mod_units"]() if callable(fx["live_mod_units"]) else fx["live_mod_units"]
        return (sorted(str(x) for x in got), None) if isinstance(got, (list, tuple, set)) else (None, "invalid fixture")
    import time_budget as TB
    try:
        r = subprocess.run(["systemctl", "--user", "list-units", "--state=active,activating", "--no-legend",
                            "--no-pager", "rm-detached-*", "rm-role-designer-*"],
                           capture_output=True, text=True, timeout=TB.CALL_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "systemctl list-units: %s: %s" % (type(e).__name__, e)
    if r.returncode != 0:
        return None, "systemctl list-units failed (rc=%s)" % r.returncode
    units = sorted(ln.split()[0] for ln in (r.stdout or "").splitlines() if ln.split())
    return units, None


def _control_idle_sig(now):
    """-> ({rev, runs, has_end}, None) | (None, why). Unreadable control store always forces a full tick."""
    import control as C
    try:
        c = C.read()
        try:
            r = C.rev(c)
            runs = sorted([row[0], row[1]] for row in c.execute(
                "SELECT unit, state FROM runs WHERE state IN ('admitted', 'started') "
                "AND ((mod IS NOT NULL AND mod != '') OR role='Designer' OR (stage IS NOT NULL AND stage != ''))"
            ).fetchall())
            has_end = c.execute(
                "SELECT 1 FROM switches WHERE (extra IS NOT NULL AND extra LIKE '%\"end\"%') "
                "OR (until IS NOT NULL AND until <= ?) LIMIT 1", (now,)
            ).fetchone() is not None
        finally:
            c.close()
        return {"rev": r, "runs": runs, "has_end": has_end}, None
    except Exception as e:      # noqa: BLE001  unreadable store never permits idle skip
        return None, "control store: %s: %s" % (type(e).__name__, e)


def _has_live_tracked_run(st):
    """True when state.json tracks any live or in-flight mod run, repair, deploy, or watched card."""
    if not isinstance(st, dict):
        return True
    if (st.get("cards") or {}).get("watch"):
        return True
    for s in (st.get("mods") or {}).values():
        if not isinstance(s, dict):
            continue
        if game_deploy_running(s):
            return True
        for kind in ("form_repairs", "fault_repairs"):
            if any(isinstance(r, dict) and r.get("state") == "running" for r in s.get(kind) or []):
                return True
        if any(isinstance(r, dict) and not r.get("ended") for r in s.get("ledger_runs") or []):
            return True
        if any(isinstance(r, dict) and r.get("program_look") and not r.get("ended") for r in s.get("blind_auto") or []):
            return True
        if any(e.get("state") in ("queued", "sent", "running") for e in _tracked_whole_entries(s)):
            return True
    return False


def _prev_reading_is_quiet(prev_rd):
    """True only when the last reading had no live run, no launch, no error, no clone lag, and only quiet decisions."""
    if not isinstance(prev_rd, dict) or not isinstance(prev_rd.get("mods"), dict):
        return False
    if prev_rd.get("launched") or prev_rd.get("idle_owed_mods") or prev_rd.get("stalled"):
        return False
    if any(k.endswith("_error") and v for k, v in prev_rd.items()):
        return False
    prev_clone = prev_rd.get("clone")
    if isinstance(prev_clone, dict) and ((prev_clone.get("behind") or 0) > 0 or (prev_clone.get("ahead") or 0) > 0):
        return False
    for r in prev_rd["mods"].values():
        if not isinstance(r, dict) or r.get("live") or r.get("decision") not in IDLE_SKIP_QUIET_DECISIONS:
            return False
    return True


def _pause_has_due_expiry(now):
    """True when pause.json holds an active entry whose `until` has reached or passed `now`."""
    try:
        doc = PP.load()
    except Exception:       # noqa: BLE001  unreadable pause file forces a full tick
        return True
    entries = []
    if isinstance(doc.get("all"), dict):
        entries.append(doc["all"])
    for e in (doc.get("mods") or {}).values():
        if isinstance(e, dict):
            entries.append(e)
    return any(isinstance(e.get("until"), (int, float)) and now >= e["until"] for e in entries)


def idle_fingerprint(root, cfg, st, code_at, now, fx=None):
    """-> (fp_dict, None) | (None, why). Captures every input that can change a quiet Maturation tick's answer:
    HEAD commit, running code commit, ledger shards, control store rev & mod runs, detached run records dir,
    live mod systemd units, holds/pause/releases/config/concepts files. Any unreadable input returns (None, why)
    so the tick falls back to a full gather."""
    head, why = _git_head(root)
    if why:
        return None, why
    led, why = _ledger_sig(root)
    if why:
        return None, why
    ctl, why = _control_idle_sig(now)
    if why:
        return None, why
    if ctl["has_end"]:
        return None, "active switch with end condition or due expiry"
    if ctl["runs"]:
        return None, "live mod run(s) in control store: %s" % ctl["runs"]
    live_units, why = _live_mod_units(fx)
    if why:
        return None, why
    if live_units:
        return None, "live mod unit(s): %s" % live_units
    sigs = {
        "runs_dir": _stat_sig(DH.runs_dir(create=False)),
        "holds_file": _stat_sig(OH._explicit_file() or OH.PATH),
        "pause_file": _stat_sig(PP.path()),
        "releases_file": _stat_sig(releases_path()),
        "cfg_file": _stat_sig(CFG_PATH),
        "concepts_dir": _stat_sig(os.path.join(root, "design", "concepts")),
    }
    for k, v in sigs.items():
        if isinstance(v, tuple) and v[0] == "err":
            return None, "%s: %s" % (k, v[1])
    fp = {
        "head": head,
        "code_at": code_at,
        "ledger": led,
        "control_rev": ctl["rev"],
        "enabled": bool(cfg.get("enabled")),
        "advancing": list(cfg.get("advancing") or []),
        **sigs,
    }
    if any(_tracked_whole_entries(s) for s in ((st or {}).get("mods") or {}).values() if isinstance(s, dict)):
        try:
            import list_dispatch as LD
            fp["codex_lane"] = _stat_sig(os.path.join(LD.sdir(), "state.json"))
        except Exception as e:      # noqa: BLE001
            return None, "codex_lane state: %s: %s" % (type(e).__name__, e)
    return fp, None


# The seconds between two full passes while the count of mods at once is 0 (his order stops the pipeline: no mod can
# start). danger: a full pass each minute that can start nothing: 1,329 passes and 24,949 processor-seconds on Archmagi in
# the 24 h to 2026-12-27 1:25 PM PST, 0 passes skipped by the idle gate, because a landing or a ledger line came each minute.
STOPPED_FULL_EVERY_S = 600


def stopped_sig(cfg, now, fx=None):
    """-> what must stay the same for a tick to go without a full pass while the count of mods at once is 0, or None when
    the count is not 0, a mod's run is live in the control store, a switch or a pause is due, or an input cannot be read
    (each of these takes the full pass). `./pipe set mod_pipeline.mods_at_once 1`, `./pipe on`, or any other act on the
    store moves the revision, so the next tick is a full one."""
    import temporary_stop as TS
    count = fx["mods_at_once"] if fx and "mods_at_once" in fx else (
        cfg["mods_at_once"] if "mods_at_once" in cfg else None if fx else TS.read_count()[0])
    if isinstance(count, bool) or count != 0 or _pause_has_due_expiry(now):
        return None
    ctl, why = _control_idle_sig(now)
    if why or ctl["has_end"] or ctl["runs"]:
        return None
    return {"control_rev": ctl["rev"], "enabled": bool(cfg.get("enabled")), "advancing": list(cfg.get("advancing") or []),
            "files": [_stat_sig(p) for p in (OH._explicit_file() or OH.PATH, PP.path(), releases_path())]}


def _reuse_reading(d, st, prev_rd, now, since, clone, clone_sync, code_at):
    """The tick that takes no full pass: the last reading with this tick's clock and clone, and its line in ticks.jsonl."""
    import control as C
    C.heartbeat("tick_read")
    rd = dict(prev_rd, at=now, at_pac=pac(now), skipped_gather=True, unchanged_since=since or prev_rd.get("at"), clone=clone,
              clone_sync=clone_sync)
    _write(os.path.join(d, "state.json"), st)
    _write(os.path.join(d, "reading.json"), rd)
    with open(os.path.join(d, "ticks.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": now, "skipped_gather": True,
                            "decisions": {m: [r.get("decision"), r.get("refused"), r.get("klass")]
                                          for m, r in (rd.get("mods") or {}).items() if isinstance(r, dict)},
                            "launched": [], **({"running_code": code_at[:10]} if code_at else {})}) + "\n")
    return rd


def _read_prev_reading(path):
    """-> (prior_reading_dict, None) | (None, why). Unreadable prior reading disables idle skip."""
    try:
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError) as e:
        return None, "%s: %s" % (type(e).__name__, e)
    return (got, None) if isinstance(got, dict) else (None, "not a dict")


# The readings that a tick's `why` and `status` text carries and that move between ticks with no change of what the
# tick decided: the game lock's clock ("HELD by BENCH since 23:39 PST (121 min)"), a run's age ("a run ended 65 s ago")
# and a closed machine's live load ("1.31 per CPU (load 18.35, 14 CPUs)"). A sig that held them started a page build
# (33 s CPU) on most ticks while any mod waited (measured 2026-12-13 1:00 to 2:12 AM PST: 45 builds in an hour). The
# clock time after "since" and the line of the machine stay in the text, so a new holder or an opened machine still
# changes the sig.
_VOLATILE = ((re.compile(r" \(\d+ min\)"), ""),
             (re.compile(r"\b\d+ s ago\b"), "S s ago"),
             (re.compile(r"\d+\.\d+ per CPU \(load \d+(?:\.\d+)?, "), "N per CPU (load N, "))


def _steady(text):
    for rx, sub in _VOLATILE:
        text = rx.sub(sub, text)
    return text


def _reading_change_sig(rd):
    """Stable non-clock summary of a tick reading: changes here trigger an on-change rm-maturation-page.service build."""
    if not isinstance(rd, dict):
        return None
    mods = {}
    for m, r in sorted((rd.get("mods") or {}).items()):
        if isinstance(r, dict):
            mods[m] = {k: r.get(k) for k in ("stage", "decision", "klass", "live", "why", "refused", "status", "unit")}
            for k in ("why", "status"):
                if isinstance(mods[m][k], str):
                    mods[m][k] = _steady(mods[m][k])
    return {
        "enabled": rd.get("enabled"),
        "running_code": rd.get("running_code"),
        "launched": list(rd.get("launched") or []),
        "idle_owed_mods": list(rd.get("idle_owed_mods") or []),
        "stalled": list(rd.get("stalled") or []),
        "needs_conductor": list(rd.get("needs_conductor") or []),
        "voids": list(rd.get("voids") or []),
        "pipeline_pause": rd.get("pipeline_pause"),
        "mods": mods,
    }


def trigger_page(fx=None):
    """Ask systemd to run rm-maturation-page.service in its own cgroup (non-blocking) when tick state changed.
    Never starts maturation_now.py as a child of the tick. Fixtures only trigger when fx supplies 'page_trigger'."""
    if fx and "page_trigger" in fx:
        return fx["page_trigger"]()
    if fx:
        return None
    unit = os.environ.get("RM_MATURATION_PAGE_UNIT", "rm-maturation-page.service")
    if not unit:
        return None
    import time_budget as TB
    try:
        r = subprocess.run(["systemctl", "--user", "start", "--no-block", unit],
                           capture_output=True, text=True, timeout=TB.CALL_S, stdin=subprocess.DEVNULL)
        return "page build started" if r.returncode == 0 else "page build NOT started (rc=%d)" % r.returncode
    except (OSError, subprocess.SubprocessError) as e:
        return "page build NOT started (%s: %s)" % (type(e).__name__, e)


class _Phases:
    """Seconds of the tick's steps, each from the mark before it: the split of an applying tick's wall, written in its
    ticks.jsonl row and journal (design/specs/2026-12-11-dispatch-tick-reads/boundary.md)."""

    def __init__(self):
        self.t, self.s = time.monotonic(), {}

    def mark(self, name):
        t = time.monotonic()
        self.s[name] = round(self.s.get(name, 0) + t - self.t, 1)
        self.t = t


def _tick(root, cfg, apply, fx=None, now=None, page=False):
    fx = fx or {}
    now = now or time.time()
    ph = _Phases()
    d = sdir()
    st = read_state(os.path.join(d, "state.json"))
    prev_rd = _read_prev_reading(os.path.join(d, "reading.json"))[0] if apply else None
    record = fx.get("record") or DH.read_record
    mod_of = entry_mods(st)     # sync_system's callbacks name no mod: each entry's own, for its launch_tries account
    RV.sync_system(st, record, keep_failed=lambda b, x: still_retried(cfg, b, x, mod_of.get(id(x))),
                   kills_left=lambda b, x, why: kill_resumed(cfg, b, x, why, mod_of.get(id(x))), now=now)
    repair_sync(st, now, fx)
    # the commit whose code this process loaded, read before the sync below moves the clone (running_code)
    code_at, code_why = code_commit(fx["running_code"]() if "running_code" in fx else
                                    (None if fx else running_code(root)))
    landing = fx["repair_landed"] if "repair_landed" in fx else (
        repair_landing(root, code_at, code_why) if not fx or "running_code" in fx else None)
    ph.mark("start_and_repair_landing")
    # the clone every timer runs from, moved level first, its unlanded DISPATCH lines landed (sync_clone); a caller
    # with fixtures (a selftest) syncs nothing unless it stands one in
    clone_sync = sync_clone(root, fx) if apply and (not fx or "sync_clone" in fx) else None
    ph.mark("sync_clone")
    # Idle-skip gate (RIMMANDRAKE_CUT_IDLE_UPKEEP_CPU_TICKS_RECOMPUTE_UNCHANGED_FACTS, user cadence ruling 2026-12-07):
    # with no live mod run, no new commit, ledger line, control store revision, run end or pause expiry since the last
    # quiet pass, reuse the prior reading without running gather(), while keeping tick_read, reading.json and ticks.jsonl fresh.
    if apply and "facts" not in fx and not page and _prev_reading_is_quiet(prev_rd) and not _has_live_tracked_run(st) \
            and not _pause_has_due_expiry(now):
        prior_skip = st.get("_idle_skip")
        fp, _ = idle_fingerprint(root, cfg, st, code_at, now, fx)
        if fp is not None and isinstance(prior_skip, dict) and fp == prior_skip.get("fp"):
            clone = clone_reading(st, now, (fx.get("clone") or (lambda: clone_counts(root)))(),
                                  head=_head_sha((fx.get("clone_head") or (lambda: clone_head(root)))()))
            if not ((clone or {}).get("behind") or (clone or {}).get("ahead")):
                return _reuse_reading(d, st, prev_rd, now, prior_skip.get("since"), clone, clone_sync, code_at)
    # the pipeline is stopped by the count of mods at once (0): a full pass at most every STOPPED_FULL_EVERY_S
    stopped = stopped_sig(cfg, now, fx) if apply and "facts" not in fx and not page else None
    full = st.get("_stopped_full")
    if stopped is not None and isinstance(full, dict) and isinstance((prev_rd or {}).get("mods"), dict) \
            and full.get("sig") == stopped and 0 <= now - full.get("at", 0) < STOPPED_FULL_EVERY_S:
        clone = clone_reading(st, now, (fx.get("clone") or (lambda: clone_counts(root)))(),
                              head=_head_sha((fx.get("clone_head") or (lambda: clone_head(root)))()))
        return _reuse_reading(d, st, dict(prev_rd, launched=[]), now, full["at"], clone, clone_sync, code_at)
    aut = fx.get("autonomy", True)      # False: the per-stage decision alone (selftest_maturation_dispatch's layer)
    shipped = cfg                       # the file's own values, before widen adds discovered mods (maturation_hands)
    cfg = AUT.widen(root, cfg, st, apply, fx) if aut else cfg   # Designer concepts seen and seeded; the game queue
    ph.mark("widen")
    # the code this tick runs: the rimflow tree of the commit it loaded (a runner clone's pointer, not HEAD)
    cfg = dict(cfg, _code=(fx["code"]() if "code" in fx else pipeline_code(REPO, code_at or "HEAD")))
    # a caller that stands in for the launch stands in for its deploy too, unless it gives a stand-in unit
    cfg["_deploy_unit"] = "game_deploy" in fx or "launch" not in fx
    facts = place_drivers(cfg, st, own_live(st, fx["facts"]() if "facts" in fx else gather(root, cfg), record), fx)
    ph.mark("gather")
    if "facts" not in fx or "machine_load" in fx:
        import machine_line as MLN
        ml = fx["machine_load"]() if "machine_load" in fx else MLN.read_local()
        facts = {m: dict(f, machine_load=ml) if isinstance(f, dict) and "machine_load" not in f else f
                 for m, f in facts.items()}
    game_deploy_sync(root, st, now, fx)
    reserved, freed = game_reserve_sync(cfg, cfg.get("advancing"), now, fx)
    cfg = dict(cfg, _reserved=reserved)     # the games a deploy kept for a visit: no other mod picks them (decide)
    for line in freed:
        print("game reservation: " + line, flush=True)
    ph.mark("machine_load_and_game_deploy_sync")
    # each judge keeps the status its last calibration earned; the watch starts the run that renews it after the judge's
    # own words change, and rings the one alarm for a FAILED or a long-UNTESTED family (judge_calibration_watch.py;
    # design/specs/2026-12-07-keep-judge-authority/boundary.md). A caller with fixtures runs none.
    if apply and not fx:
        try:
            import judge_calibration_watch as JCW
            watched = JCW.tick(now)
            if watched["launched"] or watched["rang"]:
                print("judge calibration watch: started %s; alarm %s" % (watched["launched"] or "none",
                                                                      watched["rang"] or "none"), flush=True)
        except Exception as e:      # noqa: BLE001  one step's fault never costs the tick; the next tick reads again
            print("judge calibration watch: %s: %s" % (type(e).__name__, e), flush=True)
    ph.mark("judge_calibration_watch")
    account = fx["account"]() if "account" in fx else account_gate()
    releases = fx["releases"]() if "releases" in fx else read_releases()
    # a `pipe off` whose end condition reads true is lifted first, as a program act (pipe_off_end.py, his card of
    # 2026-11-26 "Program lifts it"); a condition it cannot read lifts nothing. A caller with fixtures sweeps only when
    # it stands one in.
    # a Temporary Stop at its age-out is lifted, as a program act with one Conductor log line (temporary_stop.py, his
    # ruling of 8:27 AM PST 2026-12-15); admission already stopped reading it at its `until`
    if apply and (not fx or "temporary_stop" in fx):
        import temporary_stop as TS
        aged, aged_cause = fx["temporary_stop"](now) if "temporary_stop" in fx else TS.safe_sweep(True, now)
        for r in aged or []:
            print("temporary stop on %s aged out and lifted (act %s)" % (r["scope"], r["act"]), flush=True)
        if aged_cause:
            print("temporary_stop: %s; no stop was lifted" % aged_cause, flush=True)
    if apply and (not fx or "pipe_off_end" in fx):
        import pipe_off_end as POE
        swept, swept_cause = (fx["pipe_off_end"](now) if "pipe_off_end" in fx else POE.safe_sweep(True, now))
        for r in swept or []:
            if r.get("lifted"):
                print("pipe off %s lifted by its end condition %s: %s; %s" % (r["scope"], r["end_text"], r["reading"],
                                                                             r["undo"]), flush=True)   # the act is in the store
        if swept_cause:
            print("pipe_off_end: %s; no off was lifted" % swept_cause, flush=True)
    # The owner's hold (mod_owner_hold.py): a held mod is read (its live run finishes, its spend and ledger rows are still
    # recorded below) but never decided, so nothing launches on it and it joins no idle, paused or stalled list.
    try:
        holds = OH.load()
        if apply:       # the live tick read the control store: its heartbeat (the item's --live reading)
            import control as C
            C.heartbeat("tick_read")
    except OH.Unreadable as e:
        # the control store (or his hold file) cannot be read: every mod is held, said, and nothing launches
        # (control.py: an unreadable store admits nothing; "could not look" is never "no holds")
        holds = {OH.key(m): {"mod": OH.key(m), "date": "", "said": str(e), "unreadable": True}
                 for m in cfg.get("advancing") or []}
    if "mods_at_once" not in cfg:   # the count of mods at once; not yet set (before its migration) works every mod
        import temporary_stop as TS
        cfg = dict(cfg, mods_at_once=fx["mods_at_once"] if "mods_at_once" in fx else
                   (None if fx else TS.read_count()[0]))
    import control as C     # `pipe queue` (slice 3): the store's order and membership of the advancing list
    try:
        cfg = dict(cfg, advancing=C.queue_apply(cfg.get("advancing") or []))
    except C.Unreadable:    # the shipped order stands: the hold read above already holds every mod as UNREADABLE
        pass
    # `pipe model` (mod_model.py): the builder model pins, read once for this tick's decide and execute; pins that
    # cannot be read hold every mod, said, so a pinned mod never launches on the shipped model by a blind read
    try:
        cfg = dict(cfg, **{MM.PINS_KEY: fx["pins"]() if "pins" in fx else MM.read_pins()})
    except C.Unreadable as e:
        for m in cfg.get("advancing") or []:
            holds.setdefault(OH.key(m), {"mod": OH.key(m), "date": "", "said": "model pins: %s" % e, "unreadable": True})
    # `mod_pipeline.build_provider`: read fresh from the control store unless cfg or fx supplies it; an unreadable
    # store holds every advancing mod rather than falling back to Claude.
    if "build_provider" in fx:
        bp_val = fx["build_provider"]() if callable(fx["build_provider"]) else fx["build_provider"]
        cfg = dict(cfg, build_provider=bp_val)
    elif "build_provider" not in cfg:
        bp_ans = read_build_provider()
        if bp_ans.ok:
            cfg = dict(cfg, build_provider=bp_ans.value if bp_ans.kind == "value" else None)
        else:
            for m in cfg.get("advancing") or []:
                holds.setdefault(OH.key(m), {"mod": OH.key(m), "date": "", "said": "build_provider: %s" % bp_ans.cause,
                                             "unreadable": True})
    # `mod_pipeline.steward_provider`: read fresh from the control store unless cfg or fx supplies it; an unreadable
    # store holds every advancing mod rather than falling back to Claude.
    if "steward_provider" in fx:
        sp_val = fx["steward_provider"]() if callable(fx["steward_provider"]) else fx["steward_provider"]
        cfg = dict(cfg, steward_provider=sp_val)
    elif "steward_provider" not in cfg:
        sp_ans = read_steward_provider()
        if sp_ans.ok:
            cfg = dict(cfg, steward_provider=sp_ans.value if sp_ans.kind == "value" else None)
        else:
            for m in cfg.get("advancing") or []:
                holds.setdefault(OH.key(m), {"mod": OH.key(m), "date": "", "said": "steward_provider: %s" % sp_ans.cause,
                                             "unreadable": True})
    # `mod_pipeline.blind_provider`: read fresh from the control store unless cfg or fx supplies it; an unreadable
    # store holds every advancing mod rather than falling back to Claude.
    if "blind_provider" in fx:
        bl_val = fx["blind_provider"]() if callable(fx["blind_provider"]) else fx["blind_provider"]
        cfg = dict(cfg, blind_provider=bl_val)
    elif "blind_provider" not in cfg:
        bl_ans = read_blind_provider()
        if bl_ans.ok:
            cfg = dict(cfg, blind_provider=bl_ans.value if bl_ans.kind == "value" else None)
        else:
            for m in cfg.get("advancing") or []:
                holds.setdefault(OH.key(m), {"mod": OH.key(m), "date": "", "said": "blind_provider: %s" % bl_ans.cause,
                                             "unreadable": True})
    # `mod_pipeline.in_game_provider`: read fresh from the control store unless cfg or fx supplies it; an unreadable
    # store holds every advancing mod rather than falling back to Claude.
    if "in_game_provider" in fx:
        ig_val = fx["in_game_provider"]() if callable(fx["in_game_provider"]) else fx["in_game_provider"]
        cfg = dict(cfg, in_game_provider=ig_val)
    elif "in_game_provider" not in cfg:
        ig_ans = read_in_game_provider()
        if ig_ans.ok:
            cfg = dict(cfg, in_game_provider=ig_ans.value if ig_ans.kind == "value" else None)
        else:
            for m in cfg.get("advancing") or []:
                holds.setdefault(OH.key(m), {"mod": OH.key(m), "date": "", "said": "in_game_provider: %s" % ig_ans.cause,
                                             "unreadable": True})
    # `router.launch_providers`: unified table of launch kind -> provider; an unreadable store holds advancing mods.
    if "launch_providers" in fx:
        lp_val = fx["launch_providers"]() if callable(fx["launch_providers"]) else fx["launch_providers"]
        cfg = dict(cfg, launch_providers=lp_val)
    elif "launch_providers" not in cfg:
        lp_ans = read_launch_providers()
        if lp_ans.ok:
            cfg = dict(cfg, launch_providers=lp_ans.value if lp_ans.kind == "value" else {})
        else:
            for m in cfg.get("advancing") or []:
                holds.setdefault(OH.key(m), {"mod": OH.key(m), "date": "", "said": "launch_providers: %s" % lp_ans.cause,
                                             "unreadable": True})
    # `mod_pipeline.auto_max_live`: apply the account manager's live-run count to `cfg` (never to `shipped`, so
    # maturation_hands.observe records only genuine hand edits to control.db mod_pipeline.max_live).
    live_count_info = resolve_effective_max_live(cfg, now, fx)
    cfg = dict(cfg, max_live=live_count_info["max_live"])
    facts = overlay_whole_jobs(cfg, st, facts, fx)
    held_out = [m for m in cfg.get("advancing") or [] if OH.key(m) in holds]
    off_advancing = [m for m in held_out if holds[OH.key(m)].get("control") and not holds[OH.key(m)].get("unreadable")]
    cfg = dict(cfg, advancing=[m for m in cfg.get("advancing") or [] if OH.key(m) not in holds])
    facts = {m: (_ensure_replay_facts(root, m, f) if m in cfg["advancing"] else f) for m, f in facts.items()}
    # The pipeline's pause (pipeline_pause.py; RIMMANDRAKE_ADD_PAUSE_ALL_AND_UP_NEXT_HOLD_LEAKED), read at the moment of
    # deciding, no git hop; an --until that has passed resumes by itself (an applying tick moves it to history and says
    # so). A mod paused alone leaves the advancing list before any slot is granted (its live runs still count: facts
    # keep it), so it never takes a slot from a mod behind it; under a pause of everything every row is decided and
    # its launch withheld below.
    pause_said = PP.expire(now) if apply else []
    pz = fx["pause"](now) if "pause" in fx else PP.state(now)
    paused_alone = [] if PP.reason(pz) else [m for m in cfg.get("advancing") or [] if PP.reason(pz, m)]
    cfg = dict(cfg, advancing=[m for m in cfg.get("advancing") or [] if m not in paused_alone])
    bench(st, held_out + paused_alone, now)
    cfx = cards_fx(cfg, st, facts, releases, root, fx) if apply else None
    if cfx:     # a system kill gives back only its act in flight: split before decide reads the stage ceilings
        try:
            RC.read_kill_splits(st, facts, cfx)
        except Exception as e:      # noqa: BLE001  a split not read leaves the kill off whole, as before
            print("report_cards: kill splits not read: %s: %s" % (type(e).__name__, e), flush=True)
    lines_said = size_spend_lines(root, cfg, st, now, fx) if apply and aut and (not fx or "spend_lines" in fx) \
        else None
    # Resolve pending form-repair landings once before decide() so cert_rerun_decide never books "did not hold" or
    # owes another repair on older pointer code before landing_wait runs.
    landing_held = resolve_landings(st, landing, now, mods=set(cfg.get("advancing") or ()) | set(off_advancing))
    if landing_held:
        cfg = dict(cfg, _landing_held=tuple(sorted(landing_held)))
        _base_landing = landing

        def landing(rec, _held=landing_held, _base=_base_landing):
            for w, got, why in _held.values():
                if w is rec:
                    return got, why
            return _base(rec)
    decide_fx = fx if "_root" in fx else dict(fx, _root=root)
    rows, launches = decide(cfg, st, facts, now, account, bridge=fx.get("bridge"), releases=releases, fx=decide_fx)
    if aut:
        rows, launches = AUT.resolve(root, cfg, st, facts, rows, launches, now, fx)
        rows, launches = pilot_holders(root, cfg, st, facts, rows, launches, now, dict(fx, account=lambda: account))
    # Advancing mods parked under `pipe off <Mod>` still get zero-token certificate restamp / red_seen stored-patch
    # replay (never owner holds, never token-spending runs, never game drives).
    off_rows, off_launches = decide_off_cert_rerun(root, cfg, st, facts, off_advancing, now)
    rows += off_rows
    launches += off_launches
    launches = one_run_fence(facts, rows, launches)     # before the slots: a mod that waits on its own run takes none
    launches = one_mod_gate(shipped, rows, launches)    # before slots: a non-advancing mod takes no slot from one that is
    launches = prioritise(cfg, st, facts, rows, launches, root)     # one slot order over every layer: the list's
    # the pause's gate on every layer's launch row: pipeline_paused (class planned: no alarm); a live run is left alone.
    # A mod's own `pipe off <Mod>` is also its pause (pipeline_pause.state reads that switch), so the zero-token restamp
    # decided above for a parked mod passes this gate; a pause of everything still withholds it (boundary
    # 2026-12-08-restamp-parked-mod-certificates; on 2026-12-09 this gate withheld every parked restamp).
    restamp = set() if PP.reason(pz) else {r["mod"] for r in off_rows if r["mod"] in launches}
    for r in rows:
        why = PP.reason(pz, r["mod"])
        if why:
            r["pipeline_paused"] = why
            bench(st, [r["mod"]], now)
            if r["mod"] in launches and r["mod"] not in restamp:
                r.update(decision="pipeline_paused", why="%s; it would have launched: %s" % (why, r.get("why") or "-"))
    launches = [m for m in launches if m in restamp or not PP.reason(pz, m)]
    ctl = PC.state()    # `pipe off all|item:<ID>|stage:<S>` (a mod's own switch reads as a hold, above): nothing launches
    for r in rows:
        if r["mod"] in launches:
            why = PC.off(item=r.get("item") or r.get("fix_item"), stage=r.get("stage"), st=ctl)
            if why:
                r.update(decision="control_off", klass="held", why=why, status=why)
                launches = [m for m in launches if m != r["mod"]]
    launches = one_mod_gate(shipped, rows, launches)
    launches = count_gate(cfg, rows, launches, holds)   # the count of mods at once: a mod after it WAITS (never OFF)
    launches = system_fault_stop(cfg, st, rows, launches)
    # the account drain (drain_gate); a caller that stands in for the account gate (a selftest) stands in for this too
    launches = drain_gate(rows, launches, fx["drain"](now) if "drain" in fx else
                          None if "account" in fx else DH.drain_refusal(now))
    # the fault loop's own repair, and the form repairs owed: the tick never re-sends a refused input unchanged
    fault_repair_step(root, cfg, st, rows, now, apply, fx)
    launches = form_repair_step(root, cfg, st, rows, launches, now, apply, fx, landing=landing)
    if not cfg.get("enabled"):
        for r in rows:
            if r["mod"] in launches:
                r.update(decision="disabled", why="the step is disabled in maturation_dispatch.json")
        launches = []
    # measured before any launch: a clone behind past CLONE_STALE_MIN read an old tree, so it launches nothing
    # (RIMMANDRAKE_HOLD_TICK_LAUNCHES_ON_STALE_CLONE_GHOST_STEWARD: 51 min behind, it launched a steward run for a
    # blind record whose exit block had landed 5 min before)
    # the dry pass (the forecast) gates on the counts the last applying tick measured (fx clone_seen), aged to its own
    # clock by the same clone_reading (counts held, behind_since kept), so it refuses where the applying tick would
    seen = fx.get("clone_seen")
    clone = (clone_reading(st, now, (fx.get("clone") or (lambda: clone_counts(root)))(),
                           head=_head_sha((fx.get("clone_head") or (lambda: clone_head(root)))())) if apply else
             clone_reading({"clone": {k: seen.get(k) for k in ("behind_since", "level_at") if seen.get(k)}}, now,
                           (seen.get("behind"), seen.get("ahead"))) if isinstance(seen, dict) and seen.get("measured")
             else seen)
    stale = bool(clone and clone.get("measured") and (clone.get("behind_min") or 0) > CLONE_STALE_MIN)
    if stale:
        cause = "; cause: %s" % clone_sync if clone_sync else ""
        for r in rows:
            if r["mod"] in launches:
                r.update(decision="stale_clone", why="this clone is %s%s; nothing launches on its reading" % (
                    clone_line(clone)[len("clone: "):], cause))
        launches = []
    if not apply:
        for r in rows:
            if r["mod"] in launches:
                r.update(decision="would_launch")
        launches = []
    for r in rows:      # a killed run's missing stop steps, before its retry (RIMMANDRAKE_RETRY_RUN_KILLED_BY_ACCOUNT_SWITCH_CYCLE_KEPT)
        if r.get("reap"):
            r["why"] += "; " + ((fx.get("reap") or reap_run)(r["reap"]) if apply else "would reap %s" % r["reap"])
    # a walk look takes a freed game before a mod at an earlier stage (design/specs/2026-12-13-walk-brief-card-needs-the-
    # look/boundary.md, a-walk-look-takes-a-freed-game-first): its pick is made before any launch of this tick
    cfg = dict(cfg, _facts=facts)       # the walk look reads the live drivers as decide placed them (game_drivers)
    launches = AUT.walk_looks_first(cfg, st, rows, launches, fx)
    execute(root, cfg, st, rows, [m for m in launches if not _aut(rows, m)], now, fx)
    AUT.execute(root, cfg, st, rows, [m for m in launches if _aut(rows, m)], now, fx)
    if apply:
        form_repair_rows(st, rows, now)
    for r in rows:      # a release lets one launch: the launch spends it
        if r.get("release") and r.get("decision") == "launched":
            st["mods"][r["mod"]].setdefault("releases_used", {})[r["release"]] = {
                "at": now, "stage": r.get("stage"), "tokens": r.get("stage_tokens"), "unit": r.get("unit")}
    if apply:
        book_refunds(st, rows, now)
    AUT.classify(cfg, st, rows, now)
    # Every mod not currently counted as idle-owed stops its idle clock here so non-idle time (paused/blind/stopped,
    # held/control_off/not_advancing, owner, planned, rested, launched by autonomy, live, whole_job_queued, settling,
    # or slots_full queued behind active Claude advancing-mod runs filling max_live) is never billed as idle minutes
    # when it later returns to waiting (OPS_MATURATION_IDLE_ADVANCING_MOD_CBFQ_PJIH).
    for r in rows:
        if not _is_idle_owed(r, rows):
            bench(st, [r["mod"]], now)
            if "idle_min" in r:
                r["idle_min"] = 0
    for r in rows:      # the forecast's and the status's word for what a launch row starts (launch_kind)
        if r.get("decision") in ("would_launch", "launched"):
            r["launch"] = launch_kind(cfg, r, root)
    rows += paused_rows(pz, paused_alone, facts, st=st)
    handled = {OH.key(r["mod"]) for r in rows}
    rows += held_rows({m: h for m, h in holds.items() if m not in handled}, facts, st=st)
    if apply and aut:
        AUT.post_cards(rows, st, now, fx)
    rd = AUT.annotate(reading(cfg, rows, now), rows)
    rd["effective_max_live"] = live_count_info["max_live"]
    rd["live_count"] = live_count_info
    if code_at:
        rd["running_code"] = code_at
    elif code_why:
        rd["running_code_why"] = code_why
    rd["pipeline_pause"] = PP.summary(pz)
    if lines_said:
        rd["spend_lines"] = lines_said
    for x in pause_said:
        if x not in rd["pipeline_pause"]["said"]:
            rd["pipeline_pause"]["said"].append(x)
    rd["voids"] = RV.status_lines(st, record)
    try:    # in-game checks owed to SteveDesktop and the Arch drivers (ops_watch reads this block)
        try:
            import game_lock as GL
            locks = fx["game_locks"]() if callable(fx.get("game_locks")) else GL.query_all(pipe=False)
        except Exception as e:      # noqa: BLE001  locks not read: the checks wait as before, and the entry says so
            locks = [{"state": "UNKNOWN", "code": 2, "cause": "game locks: %s: %s" % (type(e).__name__, e)}]
        rd["ingame_testq"] = ingame_testq(root, facts, holds, st=st, locks=locks)
    except Exception as e:      # noqa: BLE001  this reading failing never costs the tick; ops_watch reads UNMEASURED
        rd["ingame_testq_error"] = "%s: %s" % (e.__class__.__name__, str(e))
    try:    # a DIVERGING stage is a Needs Conductor line; it pauses nothing (maturation_convergence.py)
        conv = fx.get("convergence")    # a selftest's fixture source (RIMMANDRAKE_ISOLATE_DISPATCH_SELFTEST_FROM_CONVERGENCE)
        if conv is None:
            import maturation_convergence as MC     # noqa: E402
            conv = MC.annotate_reading
        conv(root, rd)
    except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
        rd["convergence_error"] = "%s: %s" % (e.__class__.__name__, str(e))
    for mod, c in (rd.get("convergence") or {}).items():    # the next tick's refund rule reads the word per stage
        if mod in st.get("mods", {}) and isinstance(c, dict):
            st["mods"][mod]["convergence"] = {k: (v or {}).get("verdict") for k, v in c.items()}
    if apply:
        rd["clone"] = clone
        rd["clone_sync"] = clone_sync
        if stale:
            rd.setdefault("needs_conductor", []).append(stale_clone_line(clone, clone_sync))
        if stale:       # both are idempotent: the first level tick writes what these held back
            rd["spend_rows"] = rd["ledger_runs"] = "held: the clone reads an old tree (stale_clone)"
        else:
            rd["spend_rows"] = record_spend(root, facts, fx)
            rd["ledger_runs"] = end_ledger_runs(root, st, facts, now, fx)
        if aut:
            rd["chores"] = slow_chores(st, facts, now, fx)
        try:        # every hand act on the pipeline, recorded; one left a day with no follow-up alarms
            import maturation_hands as MH       # noqa: E402
            MH.observe(root, shipped, st, facts, now, rd, fx.get("hands"))
        except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
            rd["hand_acts_error"] = "%s: %s" % (e.__class__.__name__, e)
        try:        # a mod going round the same ground: a Fable Rescue PROPOSED to the Conductor, never launched
            import maturation_rescue as MR      # noqa: E402  (RIMMANDRAKE_PROPOSE_RESCUE_WHEN_MOD_CIRCLES_BOTH_HAND_LAUNCHED)
            MR.observe(root, cfg, st, facts, rows, now, rd, fx.get("rescue"))
        except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
            rd["rescue_error"] = "%s: %s" % (e.__class__.__name__, e)
        try:        # the stops reach a live run; the cut; each hour and each segment read (report_cards.py)
            real_holds = {m: holds[OH.key(m)] for m in facts if OH.key(m) in holds
                          and not (isinstance(holds[OH.key(m)], dict) and holds[OH.key(m)].get("unreadable"))}
            RC.observe(cfg, st, facts, rows, real_holds, now, rd, cfx)
        except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
            rd["cards_error"] = "%s: %s" % (e.__class__.__name__, e)
        try:        # a spent ceiling with a free game: the Conductor is asked, once per ceiling (ceiling_free_game)
            raise_ceilings(st, rows, now, rd, fx)
        except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
            rd["ceiling_raise_error"] = "%s: %s" % (e.__class__.__name__, e)
        try:        # a build-provider stop (no sign-in on any permitted host, or 2x failure on same ticket): posted once
            post_provider_stops(st, rows, now, rd, fx)
        except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
            rd["provider_stop_error"] = "%s: %s" % (e.__class__.__name__, e)
        try:        # an unmarked scene short of its X of Y: the Conductor is asked, once (marked scenes decide themselves)
            import shortfall as SF      # noqa: E402
            SF.observe(facts, st, now, rd, dict({"holds": {OH.key(m) for m in holds}}, **(fx.get("shortfall") or {})))
        except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
            rd["shortfall_error"] = "%s: %s" % (e.__class__.__name__, e)
        try:        # a live mod run with over an hour on one check: the Conductor is asked, once (owner, 2026-11-24)
            import run_peek as RP       # noqa: E402  (RIMMANDRAKE_PEEK_AT_LIVE_MOD_RUNS_HE_SAID_IT_IS_THE_CONDUCTORS_JOB)
            RP.observe(now, rd, fx.get("peek"), d, facts)
        except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
            rd["peek_error"] = "%s: %s" % (e.__class__.__name__, e)
        try:        # a run or a Stage 6 brief that measures more than its change touches: its cause's item, filed at once
            import overmeasure as OM    # noqa: E402  (RIMMANDRAKE_FLAG_OVER_MEASURING_RUNS_BY_PROGRAM_NOT_BY_HAND; owner, 2026-11-30)
            if not stale and (not fx or "overmeasure" in fx):
                OM.observe(root, st, facts, now, rd, fx.get("overmeasure"))
        except Exception as e:      # noqa: BLE001  this reading failing never costs the tick
            rd["overmeasure_error"] = "%s: %s" % (e.__class__.__name__, e)
        if "facts" not in fx and _prev_reading_is_quiet(rd) and not _has_live_tracked_run(st) and not stale \
                and not ((clone or {}).get("behind") or (clone or {}).get("ahead")):
            post_fp, _ = idle_fingerprint(root, shipped, st, code_at, now, fx)
            if post_fp is not None:
                st["_idle_skip"] = {"fp": post_fp, "since": now}
            else:
                st.pop("_idle_skip", None)
        else:
            st.pop("_idle_skip", None)
        # read again: an act of this pass (an aged-out stop lifted) moved the store's revision and is already decided on
        after = stopped_sig(shipped, now, fx) if stopped is not None else None
        if after is not None:
            st["_stopped_full"] = {"at": now, "sig": after}
        else:
            st.pop("_stopped_full", None)
        ph.mark("decide_and_execute")
        print("tick seconds: %s" % ", ".join("%s %.1f" % kv for kv in ph.s.items()), flush=True)
        _write(os.path.join(d, "state.json"), st)
        _write(os.path.join(d, "reading.json"), rd)
        with open(os.path.join(d, "ticks.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": now, "decisions": {r["mod"]: [r.get("decision"), r.get("refused"), r.get("klass")]
                                                         for r in rows},
                                "launched": rd["launched"], "phase_s": ph.s,
                                **({"running_code": code_at[:10]} if code_at else {})}) + "\n")
        # a stopped pipeline's page is the timer's alone (every 15 min); no pass asks for one more
        if not page and stopped is None and (prev_rd is None or _reading_change_sig(rd) != _reading_change_sig(prev_rd)):
            trigger_page(fx)
    # The page is built by its own unit (rm-maturation-page.timer), not here: as a child of the tick it ran in the tick's
    # cgroup, ~326 MB beside the tick's ~340 MB and 46 s of each tick's wall; the unit read 1G peaks and a 5 min tick at
    # its 1G MemoryMax (journal 2026-11-23 02:15-02:31 PST; RIMMANDRAKE_SLIM_TICK_MEMORY_PAGE_BUILD_HITS_ONE_GIG_TICK_TOOK_FIVE_MIN,
    # boundary design/specs/2026-11-23-tick-page-own-unit/boundary.md). page=True (`tick --page`) is a hand tick's.
    if page and apply:
        regen = fx.get("page") or (lambda: subprocess.run([sys.executable, os.path.join(
            # budget: danger=a hung page build holds a hand tick; longest=124s (1228 rm-maturation-page runs, user journal, 14
            # budget: days to 2026-11-24)
            REPO, "src", "RimMandrake", "Utils", "maturation_now.py")], capture_output=True, text=True, timeout=1800))
        r = regen()
        rd["page"] = "regenerated" if getattr(r, "returncode", 0) == 0 else "page failed: %s" % (
            (getattr(r, "stdout", "") or "") + (getattr(r, "stderr", "") or ""))
    return rd


# ---- the pipeline's pause and its "up next" forecast (RIMMANDRAKE_ADD_PAUSE_ALL_AND_UP_NEXT_HOLD_LEAKED) ---------------
# The owner, 2026-11-18 ~10:27 AM PST: "perhaps some kind of "up next" feature we can ping that says what WILL happen in
# some amount of time if we do nothing, so we can confirm using its own code..."
VOID_ITEM = "RIMMANDRAKE_VOID_SYSTEM_KILLED_RUNS_NO_TRIAL_SPENT"


def launch_kind(cfg, r, root=None):
    try:
        cfg = MM.for_mod(cfg, r.get("mod"))
    except Exception as e:      # noqa: BLE001  unknown is said, never the shipped model shown as the truth
        return {"kind": r.get("aut") or r.get("stage") or "run", "model": "%s (%s)" % (UNM, e), "cap_tokens": None,
                "rule": "model pin"}
    return _launch_kind(cfg, r, root)


def _launch_kind(cfg, r, root=None):
    """-> {"kind", "model", "cap_tokens", "rule"}: what a launch row starts, read from the row the tick hands execute (a
    stage run on a pilot mod is its holder: its cap is holder_cap's, as execute will set it)."""
    if r.get("aut") in NO_SLOT_AUT:
        return {"kind": r["aut"], "model": "none (an act: one landing, no run)", "cap_tokens": 0,
                "rule": "maturation_autonomy %s" % r["aut"]}
    if r.get("aut"):
        if r.get("whole_job"):
            p = r.get("provider") or "gemini"
            return {"kind": "%s (%s whole job)" % (r["aut"], p), "model": p, "cap_tokens": 0,
                    "rule": "maturation_autonomy %s%s (mod_pipeline.steward_provider)" % (
                        r["aut"], " on %s" % r["fix_item"] if r.get("fix_item") else "")}
        return {"kind": r["aut"], "model": RM.cfg_model(cfg, "steward_model"),
                "cap_tokens": cfg.get("fix_cap_tokens" if r["aut"] == "fixer" else "steward_cap_tokens"),
                "rule": "maturation_autonomy %s%s" % (r["aut"], " on %s" % r["fix_item"] if r.get("fix_item") else "")}
    if r.get("holder_items"):
        if r.get("whole_job"):
            p = r.get("provider") or "gemini"
            return {"kind": "holder (%s whole job)" % p, "model": p, "cap_tokens": 0,
                    "rule": "pilot_holders on %s (mod_pipeline.steward_provider)" % ", ".join(
                        str(x.get("id") if isinstance(x, dict) else x) for x in r["holder_items"])}
        return {"kind": "holder", "model": RM.cfg_model(cfg, "steward_model"), "cap_tokens": r.get("cap") or cfg.get("cap_tokens"),
                "rule": "pilot_holders on %s" % ", ".join(
                    str(x.get("id") if isinstance(x, dict) else x) for x in r["holder_items"])}
    if r.get("game_deploy_start"):
        return {"kind": "game copy deploy", "model": "none (zero tokens)", "cap_tokens": 0, "rule": "decide_ingame"}
    if r.get("cert_rerun_key"):
        return {"kind": "certificate rerun", "model": "none (zero tokens)", "cap_tokens": 0, "rule": "cert_rerun_decide"}
    if r.get("bar_text_repair"):
        if r.get("whole_job"):
            p = r.get("provider") or "gemini"
            return {"kind": "bar-text repair (%s whole job)" % p, "model": p, "cap_tokens": 0,
                    "rule": "decide_text_repair on %s (router.launch_providers)" % ", ".join(r["bar_text_repair"].get("bars") or [])}
        return {"kind": "bar-text repair", "model": cfg.get("steward_model", "opus"), "cap_tokens": r.get("cap"),
                "rule": "decide_text_repair on %s" % ", ".join(r["bar_text_repair"].get("bars") or [])}
    if r.get("cert_reds"):
        if r.get("whole_job"):
            p = r.get("provider") or "gemini"
            return {"kind": "builder on red deciders (%s whole job)" % p, "model": p, "cap_tokens": 0,
                    "rule": "cert_red_decide (mod_pipeline.build_provider)"}
        return {"kind": "builder on red deciders", "model": RM.cfg_model(cfg, "model"), "cap_tokens": r.get("cap") or
                cfg.get("cap_tokens"), "rule": "cert_red_decide"}
    if r.get("whole_job"):
        p = r.get("provider") or "gemini"
        if r.get("share"):
            return {"kind": "live_driver share (%s whole job)" % p, "model": r.get("model") or p, "cap_tokens": 0,
                    "rule": "decide_share (mod_pipeline.in_game_provider)"}
        if r.get("stage") == "in_game":
            return {"kind": "live_driver (%s whole job)" % p, "model": r.get("model") or p, "cap_tokens": 0,
                    "rule": "decide_ingame (mod_pipeline.in_game_provider)"}
        if r.get("stage") == "blind_challenge":
            return {"kind": "blind_judge (%s whole job)" % p, "model": p, "cap_tokens": 0,
                    "rule": "decide_blind (mod_pipeline.blind_provider)"}
        return {"kind": "builder (%s whole job)" % p, "model": p, "cap_tokens": 0,
                "rule": "decide (offline build, mod_pipeline.build_provider)"}
    stage = r.get("stage")
    cap = r.get("cap") or cfg.get({"blind_challenge": "blind_cap_tokens", "in_game": "ingame_cap_tokens"}.get(stage, "cap_tokens"))
    if root is not None and isinstance(cap, (int, float)) and pilot_ledger(root, r["mod"]):
        cap = holder_cap(cfg, r, cap)
    return {"kind": ROLE_OF_STAGE.get(stage, "run"),
            "model": (RM.cfg_model(cfg, "ingame_model") if stage == "in_game" else MM.judge_model(cfg)
                      if stage == "blind_challenge" else RM.cfg_model(cfg, "model")),
            "cap_tokens": cap, "rule": {"blind_challenge": "decide_blind", "in_game": "decide_ingame"}.get(
                stage, "decide (offline build)")}


STOP_RUNNER = [subprocess.run]     # stop_live's runner (a selftest swaps it; nothing else does)


def stop_live(root, cfg, mod=None, facts=None, runner=None):
    """--stop-live: stop every live run on the advancing mods (mod: on that one). -> [{"mod", "unit", "rc", "said"}].
    Each stopped run is recorded for voiding (VOID_ITEM's mechanism when it lands: a system-killed run spends no
    trial); until then the record is the pause store's history, act stop_live, void_owed true."""
    facts = facts if facts is not None else gather(root, cfg)
    runner = runner or STOP_RUNNER[0]
    out = []
    for m, f in sorted(facts.items()):
        if mod and OH.key(m) != OH.key(mod):
            continue
        if not isinstance(f.get("live_units"), list):     # unknown occupancy is never "nothing live"
            out.append({"mod": m, "unit": None, "rc": 2, "said": "its live runs cannot be read (UNMEASURED): nothing "
                        "was stopped on it and nothing proves none is live"})
            continue
        for u in f.get("live_units"):
            if not isinstance(u, str):
                continue
            try:
                # budget: danger=a hung stop holds the tick; evidence=`stop` waits for the unit's stop steps, TimeoutStopSec 600 s
                # budget: (detached_helper.STOP_S), so a 120 s wait read a working stop as a failed one; longest=584s (the stop
                # budget: steps hold a publish: the longest of 636, detached_helper.STOP_S)
                r = runner(["systemctl", "--user", "stop", u], capture_output=True, text=True, timeout=6000)
                rc, said = r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
            except Exception as e:      # noqa: BLE001  a stop that fails is said, never read as stopped
                rc, said = 1, "%s: %s" % (type(e).__name__, e)
            out.append({"mod": m, "unit": u, "rc": rc, "said": said})
    return out


def forecast(root, cfg, within_s=1800, step_s=None, fx=None, now=None):
    """What WILL start within within_s if nobody acts, by the tick's own code: _tick in its dry pass (apply False)
    over ONE observation of the world (the facts, account, releases and code read once), the clock moved step by
    step, so settle timers, waits on time and a pause's --until end as they will. -> {"at", "within_s", "launches":
    [{"mod", "at", "at_pac", "launch", "why"}], "blocked": [{"mod", "decision", "why"}], "unmeasured": [why],
    "roles": [line]}. A launch is the mod's FIRST one; what follows a launch is not forecast (it depends on the
    run). A live run's end cannot be forecast: its mod reads UNMEASURED, never "nothing"."""
    fx = dict(fx or {})
    now = time.time() if now is None else now
    step = float(TICK_S if step_s is None else step_s)
    if not (step > 0 and step == step and step != float("inf")):
        raise ValueError("--step must be a positive number of seconds, not %r" % step_s)
    unmeasured = []
    if "facts" not in fx:
        st0 = read_state(os.path.join(sdir(), "state.json"))
        wcfg = AUT.widen(root, cfg, st0, False, fx) if fx.get("autonomy", True) else cfg
        f0 = gather(root, wcfg)
        fx["facts"] = lambda: f0
    if "account" not in fx:
        a0 = account_gate()
        fx["account"] = lambda: a0
    if "releases" not in fx:
        r0 = read_releases()
        fx["releases"] = lambda: r0
    if "running_code" not in fx:
        rc0 = running_code(REPO)
        fx["running_code"] = lambda: rc0
    if "code" not in fx:
        c0 = pipeline_code(REPO, code_commit(fx["running_code"]())[0] or "HEAD")
        fx["code"] = lambda: c0
    if "walk_owed" not in fx:       # the in-game checks owed before his walk: git and walk-folder reads that do not move
        seen = {}                   # with the forecast's clock, read once per mod like the facts (about 50 s a tick on
                                    # 2026-11-25 kept `next --within 30m` past 30 minutes)

        def walk_owed_once(root_, mod, rec=None):
            if (root_, mod) not in seen:
                seen[(root_, mod)] = M.walk_owed(root_, mod, rec, deploy_stamp=True)
            return seen[(root_, mod)]
        fx["walk_owed"] = walk_owed_once
    if "clone_seen" not in fx:      # the stale-clone gate reads what the last applying tick measured
        fx["clone_seen"] = (_read(os.path.join(sdir(), "reading.json"), None) or {}).get("clone")
    first, last, t = {}, {}, now
    while t <= now + within_s + 1e-6:
        rd = _tick(root, cfg, False, fx=fx, now=t, page=False)
        for mod, r in (rd.get("mods") or {}).items():
            if mod in first:
                continue
            if r.get("decision") == "would_launch":
                first[mod] = {"mod": mod, "at": t, "at_pac": pac(t), "launch": r.get("launch") or {}, "why": r.get("why")}
            else:
                last[mod] = {"mod": mod, "decision": r.get("decision"), "why": r.get("status") or r.get("why"),
                             "live": r.get("live")}
        t += step
    blocked = [v for m, v in sorted(last.items()) if m not in first]
    for b in blocked:
        if isinstance(b.get("live"), list) and b["live"]:
            unmeasured.append("%s: UNMEASURED after its live run(s) %s end: a run's end cannot be forecast, so what "
                              "starts then is not read here" % (b["mod"], ", ".join(map(str, b["live"]))))
        elif b.get("live") is not None and not isinstance(b.get("live"), list):
            unmeasured.append("%s: UNMEASURED, its live runs cannot be read" % b["mod"])
    if not isinstance(fx.get("clone_seen"), dict):
        unmeasured.append("the dispatch clone's distance from origin/main has no reading: a stale clone launches "
                          "nothing, and this forecast could not check it")
    return {"at": now, "at_pac": pac(now), "within_s": within_s, "step_s": step,
            "launches": sorted(first.values(), key=lambda x: x["at"]), "blocked": blocked, "unmeasured": unmeasured,
            "roles": forecast_roles(now, within_s, fx.get("schedule"))}


def forecast_roles(now, within_s, sched=None):
    """The Dispatcher's pipeline roles (chain_stages: Designer, DesignerCodex) and red_dispatch, in the same
    forecast: blocked by the pause (pipeline_pause.reason, the gate role_launch reads), off, disabled, or a scheduled
    slot inside the window. A chain or sweep run starts when a Designer stage closes or a concept sits orphaned: that
    depends on a run's end and reads UNMEASURED, never as nothing."""
    out = []
    try:
        if sched is None:
            import dispatcher as D
            sched = D.load_schedule()
        import role_launch as RL
    except Exception as e:      # noqa: BLE001
        return ["Dispatcher roles: UNMEASURED, the schedule cannot be read (%s: %s)" % (type(e).__name__, e)]
    pz = PP.state(now)
    for role in sched.get("roles") or []:
        if not isinstance(role, dict) or role.get("chain_stages") is not True:
            continue
        name = role.get("name", "?")
        why = PP.reason(pz)
        ends = (pz.get("all") or {}).get("until") if not pz.get("error") else None
        if why and not (ends and ends <= now + within_s):
            out.append("%s: nothing starts in the window, %s" % (name, why))
            continue
        if why:
            why = "nothing starts until the pause ends at %s (%s); after that" % (pac(ends), why)
        if not role.get("enabled"):     # decide_roles still sweeps a disabled chain role and launches its run-now
            out.append("%s: no scheduled slot (the role is disabled in dispatcher_schedule.json); a run-now its chain "
                       "sweep or a person asks still launches: UNMEASURED here; paused concepts: %s" % (
                           name, ", ".join(sorted(pz.get("mods") or {})) or "none")
                       if not why else "%s: %s no scheduled slot (the role is disabled); a run-now its chain sweep or "
                       "a person asks then launches: UNMEASURED here" % (name, why))
            continue
        off = RL.off_switch(RL.wsl_path(role.get("off_file") or ""))
        if off is not None:
            out.append("%s: nothing (off switch %s: %s)" % (name, role.get("off_file"), off or "no reason given"))
            continue
        try:
            due = [(sl, RL.slot_epoch(now + d, sl)) for d in (0, 86400) for sl, _m, _c in RL.slots(
                dict(RL.ROLE_DEFAULTS, **role), now + d)]
            due = [(sl, t) for sl, t in due if now <= t <= now + within_s]
        except Exception as e:      # noqa: BLE001
            out.append("%s: UNMEASURED, its slots cannot be read (%s)" % (name, e))
            continue
        def at(sl, t):
            w = PP.reason(PP.state(t))      # the pause as it will stand at the slot (an --until may have ended)
            return "%s at %s%s" % (sl, pac(t), " (paused then: it will not start)" if w else "")
        out.append("%s: %s%s; chained and swept runs (a stage closing, an orphaned concept, a run-now) are UNMEASURED: "
                   "they start on a run's end, which this forecast cannot see; paused concepts: %s" % (
                       name, "%s: " % why if why else "",
                       "scheduled slot(s) %s" % ", ".join(at(sl, t) for sl, t in due) if due
                       else "no scheduled slot in the window", ", ".join(sorted(pz.get("mods") or {})) or "none"))
    why = PP.reason(pz)
    ends = (pz.get("all") or {}).get("until") if not pz.get("error") else None
    out.append(("red_dispatch: nothing starts until %s (%s); after that UNMEASURED here" % (pac(ends), why))
               if why and ends and ends <= now + within_s else "red_dispatch: nothing starts, %s" % why if why else
               "red_dispatch: UNMEASURED here (its own dry pass: `red_dispatch.py tick`)")
    return out


def forecast_lines(fc):
    mins = int(fc["within_s"] // 60)
    out = ["UP NEXT from %s, the next %d min, by the tick's own decision code (dry, the clock moved every %d s%s):" % (
        fc["at_pac"], mins, fc["step_s"], "" if fc["step_s"] <= TICK_S else
        "; coarser than the %d s tick, so each time is approximate, up to %d s late" % (TICK_S, fc["step_s"]))]
    if fc["launches"]:
        for x in fc["launches"]:
            k = x.get("launch") or {}
            out.append("  WILL START %s (+%d min): %s %s (model %s, cap %s), by %s; %s" % (
                x["at_pac"], (x["at"] - fc["at"]) // 60, x["mod"], k.get("kind", "run"), k.get("model", UNM),
                wt(k["cap_tokens"]) if isinstance(k.get("cap_tokens"), (int, float)) and k["cap_tokens"] > 0 else "none",
                k.get("rule", UNM), x.get("why") or ""))
    else:
        out.append("  NOTHING WILL START in the tick's layers in the next %d min%s" % (
            mins, " (but see UNMEASURED below)" if fc["unmeasured"] else ""))
    for b in fc["blocked"]:
        out.append("  not starting: %-20s %s: %s" % (b["mod"], b["decision"], b["why"]))
    for u in fc["unmeasured"]:
        out.append("  %s" % u)
    for r in fc["roles"]:
        out.append("  %s" % r)
    return out


def _within(text):
    m = PP.REL.match(str(text).strip().lower().lstrip("+")) or PP.REL.match("+" + str(text).strip().lower())
    if not m:
        raise ValueError("--within %r: give 30m, 2h or 1d" % text)
    return float(m.group(1)) * {"m": 60, "min": 60, "h": 3600, "hr": 3600, "d": 86400}[m.group(2)]


def _by(o):
    import doorbell
    import model
    return model.canonical((getattr(o, "by", None) or doorbell.seat_name() or "").strip()) or "unknown"


HAND_NOTE = ("This is a hand act on the pipeline (id %s): the tick records it, and one with no follow-up within a day "
             "alarms. Name the item that makes this hand unnecessary in --why, or `maturation_hands.py fold <id> --item "
             "<ID>` once it is filed.")


def main(argv=None):
    import ledger_index     # the ledger's reads and folds here are the machine's kept current state, equal to a
    ledger_index.share()    # whole read and fold (design/specs/2026-12-12-ledger-current-state/boundary.md)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=REPO)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--apply", action="store_true", help="launch and write state; without it, a dry pass")
    t.add_argument("--page", action="store_true", help="also build MATURATION_NOW (by hand; the timed tick never does: "
                   "rm-maturation-page.timer builds it in its own cgroup)")
    t.add_argument("--no-page", action="store_true", help=argparse.SUPPRESS)    # the default now; kept for old callers
    sub.add_parser("status")
    rd_p = sub.add_parser("readiness", help="print a mod's Dispatch standing-stop row for its readiness list")
    rd_p.add_argument("mod")
    rd_p.add_argument("--json", action="store_true")
    c = sub.add_parser("clear")
    c.add_argument("mod")
    c.add_argument("--why", required=True)
    r = sub.add_parser("release", help="release MOD past the stage ceiling at STAGE once (the Conductor, told after)")
    r.add_argument("mod")
    r.add_argument("--stage", required=True, choices=RELEASE_STAGES)
    r.add_argument("--read-tokens", type=int, help="the stage's spend you read, in the pause line's weighted tokens")
    r.add_argument("--tokens", type=int, help="weighted tokens released past the ceiling, for one more run")
    r.add_argument("--why", required=True)
    r.add_argument("--by", default=None, help="who releases (default: this window's seat)")
    pl = sub.add_parser("pilot-launch", help="start one pilot holder run from MOD's ledger packet at its current stage "
                                              "(the Conductor's act; the run's end is recorded by the tick)")
    pl.add_argument("mod")
    pl.add_argument("--why", required=True)
    pl.add_argument("--item", help="the filed item the run works under (default on a road back: its first open item)")
    pl.add_argument("--tokens", type=int, help="the run's spend cap in weighted tokens (default maturation_dispatch.json "
                                               "cap_tokens)")
    sub.add_parser("releases", help="every ceiling release with its spend, amount and why, and whether a launch spent it")
    jv = sub.add_parser("judge-verify", help="a blind judge's verification list: MOD's findings claimed fixed (finding "
                                             "text, reproduction, the claim's test; never the holder's story)")
    jv.add_argument("mod")
    jr = sub.add_parser("judge-reopen", help="a VOIDED judge's sealed shard takes its own lines: reopen the seal, "
                                             "append FILE's lines of that run, seal again; prints the paths to land")
    jr.add_argument("mod")
    jr.add_argument("--run", required=True, help="the judge's ledger run (judge-<epoch>)")
    jr.add_argument("--lines", help="a JSONL file holding the run's own shard lines (a bundle's copy)")
    jr.add_argument("--why", default="")
    lc = sub.add_parser("look-cal", help="the look calibration unit's body: refusal_contract.py calibrate --model "
                                         "FAMILIES in a pool clone, publish the rows, write the result the tick reads")
    lc.add_argument("families")
    lc.add_argument("--key", required=True)
    lc.add_argument("--unit", required=True)
    lc.add_argument("--code", help="the commit whose code the tick runs: the brief is calibrated there")
    lc.add_argument("--watch", action="store_true", help="the judge calibration watch's unit (judge_calibration_watch.py)")
    cr = sub.add_parser("cert-rerun", help="the certificate rerun unit's body: certificate MOD --run in a pool clone, "
                                           "publish the table, write the result the tick reads (zero tokens)")
    cr.add_argument("mod")
    cr.add_argument("--key", required=True)
    cr.add_argument("--unit", required=True)
    cr.add_argument("--code", help="the commit whose code the tick runs: the stamps are hashed there")
    gu = sub.add_parser("game-deploy", help="the game copy deploy unit's body: game-repair MOD in a pool clone, the result "
                                            "written for the tick (zero tokens)")
    gu.add_argument("mod")
    for k in ("--game", "--kind", "--purpose", "--unit"):
        gu.add_argument(k, required=True)
    gu.add_argument("--seat", default="BENCH")
    pu = sub.add_parser("preflight-unit", help="the preflight unit's body: preflight.py run MOD --write in a pool clone, "
                                               "its record landed, the result written for the tick (zero tokens)")
    pu.add_argument("mod")
    pu.add_argument("--unit", required=True)
    pu.add_argument("--seat", default="BENCH")
    wu = sub.add_parser("walk-look-unit", help="the walk-look unit's body: walk_stage.py MOD --game G --keep-guard in a pool "
                                               "clone, its look record landed, the result written for the tick")
    wu.add_argument("mod")
    wu.add_argument("--game", required=True)
    wu.add_argument("--unit", required=True)
    wu.add_argument("--seat", default="BENCH")
    ws = sub.add_parser("walk-look-start", help="start MOD's walk-look unit on this machine's game G; prints {rc, text, "
                                                "unit} as one JSON line (the tick runs it here over the door for a game "
                                                "of this machine)")
    ws.add_argument("mod")
    ws.add_argument("--game", required=True)
    ws.add_argument("--seat", default="BENCH")
    wq = sub.add_parser("walk-look-state", help="MOD's walk-look unit UNIT on this machine: prints {active, result} as one "
                                                "JSON line (active true, false, or null when it could not look)")
    wq.add_argument("mod")
    wq.add_argument("--unit", required=True)
    pz = sub.add_parser("pause", help="pause the whole pipeline (or MOD): nothing starts until resume or --until; live "
                                      "runs finish unless --stop-live")
    pz.add_argument("mod", nargs="?", help="one mod only (default: every pipeline path)")
    pz.add_argument("--why", required=True)
    g = pz.add_mutually_exclusive_group()
    g.add_argument("--until", help="+90m, +2h, HH:MM (local), an ISO date-time or an epoch: then it resumes by itself")
    g.add_argument("--until-release", action="store_true", help="until `resume` (the default)")
    pz.add_argument("--stop-live", action="store_true", help="also stop the runs live on it now, recorded for voiding")
    pz.add_argument("--by", default=None, help="who pauses (default: this window's seat)")
    rs_ = sub.add_parser("resume", help="lift the pause on the whole pipeline (or on MOD)")
    rs_.add_argument("mod", nargs="?")
    rs_.add_argument("--why", required=True)
    rs_.add_argument("--by", default=None)
    nx = sub.add_parser("next", help="what WILL start if nobody acts, by the tick's own decision code (a dry pass "
                                     "on a moving clock)")
    nx.add_argument("--within", default="30m", help="the window: 30m, 2h, 1d (default 30m)")
    nx.add_argument("--step", type=float, default=None, help="seconds between simulated ticks (default within/30, "
                                                                "at least 60)")
    nx.add_argument("--json", action="store_true")
    for name, hlp in (("void", "a run that died of a system cause, or that the owner or Conductor stopped or declares "
                               "void, spends no trial (run_void.py): one line per run, its Designer runs and judges"),
                      ("unvoid", "reverse a void: the run counts again")):
        vp = sub.add_parser(name, help=hlp)
        vp.add_argument("units", nargs="*", help="run units (rm-detached-..., rm-coverage-judge-..., rm-role-...)")
        if name == "void":
            vp.add_argument("--item", help="every run of this item")
            vp.add_argument("--mod", help="with --since: every run on this mod since then")
            vp.add_argument("--since", help="ISO time, or local Pacific 'YYYY-MM-DD HH:MM'")
        vp.add_argument("--why", required=True)
        vp.add_argument("--owner-said", help="his words, when it is his call")
        vp.add_argument("--by", default=None, help="who (default: this window's seat)")
        vp.add_argument("--no-land", action="store_true", help="write the repo files, do not ./publish them")
    sub.add_parser("voids", help="every void and unvoid line, and what stands")
    o = ap.parse_args(argv)
    if o.cmd in ("void", "unvoid"):
        with state_lock():
            return _void(o)
    if o.cmd == "voids":
        return _voids()
    if o.cmd in ("pause", "resume"):
        return _pause_verb(o)
    if o.cmd == "next":
        try:
            within = _within(o.within)
        except ValueError as e:
            print("REFUSED: %s" % e)
            return 2
        try:
            fc = forecast(os.path.abspath(o.root), load_cfg(), within, o.step)
        except ValueError as e:
            print("REFUSED: %s" % e)
            return 2
        print(json.dumps(fc, indent=1, default=str) if o.json else "\n".join(forecast_lines(fc)))
        return 0
    if o.cmd == "look-cal":
        res = look_cal_worker([f for f in o.families.split(",") if f], o.key, o.unit, code=o.code, watch=o.watch)
        print(json.dumps(res, indent=1))
        return 1 if res.get("error") else 0
    if o.cmd == "cert-rerun":
        res = cert_rerun_worker(o.mod, o.key, o.unit, code=o.code)
        print(json.dumps(res, indent=1))
        return 1 if res.get("error") else 0
    if o.cmd == "preflight-unit":
        res = preflight_worker(o.mod, o.unit, seat=o.seat)
        print(json.dumps(res, indent=1))
        return 0 if res["state"] == "ok" else 1
    if o.cmd == "walk-look-start":
        rc, text, unit = walk_look_unit(o.mod, o.game, o.seat, keep=keep_game)
        print(json.dumps({"rc": rc, "text": text, "unit": unit}))
        return 0
    if o.cmd == "walk-look-state":
        active = unit_active(o.unit)
        print(json.dumps({"active": active, "result": walk_look_result(o.mod) if active is False else None}))
        return 0
    if o.cmd == "walk-look-unit":
        res = walk_look_worker(o.mod, o.game, o.unit, seat=o.seat)
        print(json.dumps(res, indent=1))
        return {"ok": 0, "wait": 75}.get(res["state"], 1)
    if o.cmd == "game-deploy":
        res = game_deploy_worker(o.mod, o.game, o.kind, o.purpose, o.unit, seat=o.seat)
        print(json.dumps(res, indent=1))
        return {"ok": 0, "wait": 75}.get(res["state"], 1)
    cfg = load_cfg()
    if o.cmd == "tick":
        rd = tick(os.path.abspath(o.root), cfg, o.apply, page=o.page and not o.no_page)
        for mod, r in rd["mods"].items():
            print("%-20s %-7s %-13s %s" % (mod, r.get("klass"), r["decision"], r.get("status") or r["why"]))
        if isinstance(rd.get("clone"), dict):   # the journal shows the clone's state and its sync, stale_clone included
            print("%s%s%s" % (clone_line(rd["clone"]), "; %s" % rd["clone_sync"] if rd.get("clone_sync") else "",
                              running_code_part(rd)))
        for x in rd.get("needs_conductor") or []:
            if x.startswith("stale_clone"):
                print(x)
        print("idle owed max %s min%s; launched %d; page %s" % (
            rd["idle_owed_max_min"], (" (over %s: %s)" % (rd["idle_alarm_min"], ", ".join(rd["idle_owed_mods"])))
            if rd["idle_owed_mods"] else "", len(rd["launched"]), rd.get("page", "built by rm-maturation-page.timer")))
        return 0
    if o.cmd == "judge-verify":
        print(judge_verify_text(os.path.abspath(o.root), o.mod), end="")
        return 0
    if o.cmd == "judge-reopen":
        rc, text, paths = reopen_void_judge(os.path.abspath(o.root), read_state(os.path.join(sdir(), "state.json")),
                                            o.mod, o.run, o.lines, o.why)
        print(text)
        print("PATHS %s" % " ".join(paths) if paths else "PATHS none")
        return rc
    if o.cmd == "pilot-launch":
        rc, text = pilot_launch(os.path.abspath(o.root), cfg, o.mod, o.why, item=o.item, tokens=o.tokens)
        print(text)
        return rc
    if o.cmd == "status":
        for x in PP.status_lines(PP.state()):    # the switch as it stands now, ahead of the last reading
            print(x)
        rd = _read(os.path.join(sdir(), "reading.json"), None)
        if not rd:
            print("no reading yet")
            return 1
        print("\n".join(status_lines(rd, time.time())))
        return 0
    if o.cmd == "readiness":
        row = readiness_stop_row(o.mod, root=os.path.abspath(o.root))
        print(json.dumps(row, indent=1, sort_keys=True) if o.json else row["markdown_row"])
        return 0
    if o.cmd == "release":
        import doorbell
        import model
        # a ledger seat key ("CONDUCTOR" -> BENCH): the digest's closed seat set drops any other name, losing "who"
        by = model.canonical((o.by or doorbell.seat_name() or "").strip())
        # the pause line's weighted tokens, kept as they are: the ceiling's own unit (2026-11-26)
        if o.read_tokens is None or o.tokens is None:
            print("REFUSED: pass --read-tokens and --tokens (the pause line's release command)")
            return 2
        bad = ("%s is not on the advancing list" % o.mod if o.mod not in (cfg.get("advancing") or []) else
               "--by %s is not a ledger seat (%s)" % (by, ", ".join(model.SEATS)) if by and by not in model.SEATS else
               "--tokens must be above 0" if not _amount_ok(o.tokens, True) else
               "--read-tokens must be 0 or more" if not _amount_ok(o.read_tokens) else
               "--why is empty" if not o.why.strip() else
               "no seat: pass --by" if not by else None)
        if bad:
            print("REFUSED: %s" % bad)
            return 2
        last = ((_read(os.path.join(sdir(), "reading.json"), None) or {}).get("mods") or {}).get(o.mod) or {}
        seen = last.get("stage_tokens") if _num(last.get("stage_tokens")) else (    # a reading from before 2026-11-26
            RL.list_usd_to_weighted(last["stage_usd"]) if _num(last.get("stage_usd")) else None)
        seen = seen if last.get("stage") == o.stage else None
        rec = {"ts": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "mod": o.mod, "stage": o.stage,
               "by": by, "read_tokens": o.read_tokens, "release_tokens": o.tokens, "why": o.why.strip()}
        live = last.get("stage_live")
        if seen is not None and abs(seen - o.read_tokens) <= READ_SLACK and isinstance(live, dict) and live:
            # the read is the reading's: its live runs' spend then, so their later spend leaves the release a reading
            # of the spend (ceiling_gate, live_growth); a read that is not the reading's names no live run
            rec.update(seen_tokens=int(round(seen)), live={u: int(t) for u, t in live.items() if _num(t)})
        rec["id"] = "rel-%s" % hashlib.sha1(json.dumps(rec, sort_keys=True).encode()).hexdigest()[:12]
        with open(releases_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
        print("RELEASED %s at %s by %s (read %s, by %s; %s): the next tick may launch on it once%s" % (
            o.mod, o.stage, wt(o.tokens), wt(o.read_tokens), by, rec["id"],
            "" if seen is None or abs(seen - o.read_tokens) <= READ_SLACK else
            "; WARNING the last reading shows %s there, so this release reads stale and frees nothing" % wt(seen)))
        print(HAND_NOTE % rec["id"])
        return 0
    if o.cmd == "releases":
        recs, bad = read_releases()
        st = _read(os.path.join(sdir(), "state.json"), {})
        for r in recs:
            u = ((st.get("mods") or {}).get(r["mod"]) or {}).get("releases_used", {}).get(r["id"])
            print("%s %s %-18s %-15s read %s, released %s, by %s: %s [%s]" % (
                r["ts"], r["id"], r["mod"], r["stage"], wt(r["read_tokens"]), wt(r["release_tokens"]), r["by"], r["why"],
                "spent by %s" % (u.get("unit") or "a launch") if u else "unspent"))
        print("%d release(s), %d malformed line(s) in %s" % (len(recs), bad, releases_path()))
        return 0
    if o.cmd == "clear":
        with state_lock():
            return _clear(o)
    return 2


def _pause_verb(o):
    """`pause` / `resume`: write the pause store (pipeline_pause.py); the next tick (within 60 s) reads it, with no
    git hop. --stop-live stops the live runs and records them for voiding."""
    by = _by(o)
    if not o.why.strip():
        print("REFUSED: --why is empty")
        return 2
    scope = OH.key(o.mod) if o.mod else "the whole pipeline"
    import control as C     # the one control store: `pause` IS `pipe off all|<Mod>`, binding the moment it commits
    cscope = "mod:" + OH.key(o.mod) if o.mod else "all"
    if o.cmd == "resume":
        try:
            r = C.switch(cscope, False, o.why)
        except C.Unreadable as e:
            print("REFUSED: the control store cannot be read, so nothing is resumed over it (it reads PAUSED): %s" % e)
            return 1
        fwas = None
        try:        # pause.json is retired; an old entry still standing there is lifted too, so it stops holding
            d = PP.load()
            if (d["mods"].get(OH.key(o.mod)) if o.mod else d["all"]):
                fwas = PP.resume(o.mod, o.why, by)
        except PP.Unreadable:
            pass
        still = PP.reason(PP.state(), o.mod)
        tick = C.tick_now() if not still else None
        print("RESUMED %s by %s: %s (was: %s)%s%s" % (scope, by, o.why.strip(), "paused" if r.get("had") or fwas
                                                    else "not paused", "; STILL %s" % still if still else "",
                                                    "; " + tick if tick else ""))
        return 0
    try:
        until = PP.parse_until(o.until) if o.until else None
    except ValueError as e:
        print("REFUSED: %s" % e)
        return 2
    try:
        r = C.switch(cscope, True, o.why, until=until)
    except C.Unreadable as err:
        print("NOTHING STARTS ALREADY: the control store cannot be read, so it admits no launch; the pause is not "
              "written (repair: pipe doctor): %s" % err)
        return 1
    e = {"why": o.why.strip(), "by": by, "at": r["act"]["ts"], "until": until, "until_release": until is None}
    print("PAUSED %s: %s. It binds now: every launch reads the control store at the moment it starts (`pipe show`)%s"
          % (scope, PP.line(e), "; cancelled before start: %s" % ", ".join(r["cancelled"]) if r["cancelled"] else ""))
    if o.stop_live:
        # the launch scope the tick decides over: the shipped list widened by the concepts it discovers, plus MOD
        cfg = load_cfg()
        try:
            cfg = AUT.widen(os.path.abspath(o.root), cfg, read_state(os.path.join(sdir(), "state.json")), False, {})
        except Exception as err:    # noqa: BLE001  the shipped list still stops; the gap is said
            print("  WARNING the discovered concepts could not be read (%s): only the shipped list is stopped" % err)
        if o.mod and OH.key(o.mod) not in [OH.key(m) for m in cfg.get("advancing") or []]:
            cfg = dict(cfg, advancing=list(cfg.get("advancing") or []) + [OH.key(o.mod)])
        stopped = stop_live(os.path.abspath(o.root), cfg, o.mod)
        C.note("stop_live", cscope, o.why, {"units": stopped, "void_owed": True, "void_item": VOID_ITEM, "by": by})
        for x in stopped:
            print("  %s %s on %s (rc %s)%s" % ("STOPPED" if x["rc"] == 0 else "STOP FAILED", x["unit"], x["mod"],
                                               x["rc"], ": " + x["said"] if x["said"] else ""))
        print("  %s; recorded in the control store for voiding (`pipe log`); the three stop modes are `pipe stop <scope> "
              "--write-now | --at-easy-spot | --kill`" % (
                  "%d live run(s) stopped" % sum(1 for x in stopped if x["rc"] == 0) if stopped else "no run was live"))
        if any(x["rc"] != 0 for x in stopped):
            return 1
    else:
        live = [u for f in gather(os.path.abspath(o.root), load_cfg()).values() for u in f.get("live_units") or []
                if isinstance(u, str)] if not o.mod else []
        if live:
            print("  live runs finish (no --stop-live): %s" % ", ".join(live))
    return 0


def _voids():
    """`voids`: every void and unvoid line, the ones that stand marked."""
    recs, bad = RV.read()
    cur = RV.active(recs=recs)
    for r in recs:
        print("%s %s %-6s %s %s (%s, by %s%s): %s%s" % (
            r["ts"], r.get("id"), r["act"].upper(), r["unit"], r.get("mod") or "-", r.get("item") or "-",
            r.get("by"), ", his words: %s" % r["owner_said"] if r.get("owner_said") else "", r["why"],
            " [STANDS]" if r["act"] == "void" and (cur.get(r["unit"]) or {}).get("id") == r.get("id") else ""))
    print("%d line(s), %d standing void(s), %d malformed line(s) in %s" % (len(recs), len(cur), bad, RV.path()))
    return 0


def _void(o):
    """`void` / `unvoid`, under the state lock: the void lines, then state.json and each touched concept's stage.json
    (and a void judge's verdict file) made to agree, then the repo files landed with ./publish."""
    import doorbell
    import model
    import designer_stage as DS
    by = model.canonical((o.by or doorbell.seat_name() or "").strip()) or RV.UNM
    p = os.path.join(sdir(), "state.json")
    try:
        st = read_state(p)
    except RuntimeError as e:
        print("REFUSED: %s" % e)
        return 1
    root = os.path.abspath(o.root)
    if o.cmd == "void":
        since = None
        if o.since or o.mod:
            since = RV.parse_time(o.since) if o.since else None
            if since is None or not o.mod:
                print("REFUSED: --mod and --since go together (--since an ISO time or 'YYYY-MM-DD HH:MM' Pacific)")
                return 2
        if not (o.units or o.item or o.mod):
            print("REFUSED: name the runs: units, --item ID, or --mod MOD --since TIME")
            return 2
        lines, bad = RV.void(root, st, o.units, o.item, o.mod, since, o.why, by, o.owner_said)
    else:
        if not o.units:
            print("REFUSED: name the units to unvoid")
            return 2
        lines, bad = RV.unvoid(o.units, o.why, by, o.owner_said)
    if bad:
        print("REFUSED: %s" % bad)
        return 2
    cur = RV.active()
    RV.sync_dispatch(st, cur)
    _write(p, st)
    paths = []
    for mod in sorted({ln.get("mod") for ln in lines if ln.get("mod")}):
        d = os.path.join(root, "design", "concepts", mod)
        if os.path.isfile(DS.state_path(d)):
            DS.write_json(DS.state_path(d), DS.load_state(d))    # load_state syncs it: the committed file agrees
            paths.append(os.path.relpath(DS.state_path(d), root))
        for ln in lines:
            if ln.get("mod") == mod and str(ln["unit"]).startswith("rm-coverage-judge-"):
                paths += RV.swap_verdict(root, mod, ln["unit"], back=o.cmd == "unvoid")
    for ln in lines:
        print("%s %s %s (%s, %s): %s" % (ln["act"].upper(), ln["unit"], ln.get("mod") or "-", ln.get("item") or "-",
                                          ln["id"], ln["why"]))
    for x in RV.status_lines(st):
        print(x)
    paths = list(dict.fromkeys(paths))
    keep = RV.landable(root, paths)
    same = [p for p in paths if p not in keep]
    if same:    # a rewritten file equal to HEAD is nothing to land, not a failed landing
        print("nothing to land (equal to HEAD): %s" % " ".join(same))
        paths = [p for p in paths if p not in same]
    if paths and not o.no_land:
        r = subprocess.run([os.path.join(root, "publish"), "-m", "%s: %d run(s), %s" % (
            o.cmd, len(lines), o.why[:80])] + paths, cwd=root, capture_output=True, text=True, timeout=21600)  # budget: class=publish
        last = [x for x in (r.stdout or "").splitlines() if x.startswith("PUBLISHED")]
        if r.returncode != 0 or not last:
            print("%s WRITTEN, NOT LANDED: ./publish exited %d; land these by hand: %s\n%s" % (
                o.cmd.upper(), r.returncode, " ".join(paths), ((r.stdout or "") + (r.stderr or ""))[-800:]))  # cut-ok: terminal display
            return 1
        print(last[-1])
    elif paths:
        print("not landed (--no-land): %s" % " ".join(paths))
    return 0


def _clear(o):
    """`clear`, under the state lock; an unreadable state.json refuses (nothing is written over it)."""
    p = os.path.join(sdir(), "state.json")
    try:
        st = read_state(p)
    except RuntimeError as e:
        print("REFUSED: %s" % e)
        return 1
    s = (st.get("mods") or {}).get(o.mod) or {}
    was = s.pop("stopped", None)
    for book in CERT_BOOK.values():     # a stop on red deciders or on red proofs owed (cert_red_decide) lifts the same way
        if s.get(book):
            gone = s.pop(book)
            was = was or {book: gone}
    if s.get("cert_rerun"):     # a certificate rerun spent on a build (cert_rerun_decide) may run once more
        was = was or {"cert_rerun": s.pop("cert_rerun")}
        s.pop("cert_rerun", None)
    if (s.get("game_deploy") or {}).get("ended"):       # an ended deploy is read again; a running one keeps its game
        s.pop("game_deploy")
    # a steward or fixer key that never launched, or ended outside an open road back, is released: the next tick
    # may run it once more (RIMMANDRAKE_RETRY_STEWARD_LAUNCH_GIT_LOCK_COUNTED_AS_SPENT: clear left those spent)
    released = {}
    for book in ("steward", "fixers"):
        for k, x in list((s.get(book) or {}).items()):
            if AUT.releasable(s, k, x):
                released.setdefault(book, {})[k] = s[book].pop(k)
    # so is a blind or in-game launch that never started (refused at the spawn, say): it judged nothing, and left
    # in its book it stops the next tick again (RIMMANDRAKE_ADMIT_INGAME_SPAWN_RUNNER_REFUSES_GAME_UP); and so is a
    # run that started and has ENDED with no record: the tick derives `stopped` from it on every pass, so leaving it
    # made clear answer "was: not stopped" and lift nothing (RIMMANDRAKE_ENACT_TOKENS_NOT_DOLLARS_NO_LIVE_HOLD). A run
    # still live (or whose record cannot be read) stays the visit's automatic run.
    ended = []
    for book in ("blind_auto", "ingame_auto", "ingame_share"):
        gone = [x for x in s.get(book) or [] if isinstance(x, dict) and (
            (x.get("failed") and not x.get("unit"))
            or (x.get("unit") and ((DH.read_record(x["unit"]) or {}).get("status") == "finished")))]
        if gone:
            s[book] = [x for x in s[book] if not any(x is g for g in gone)]
            released[book] = gone
            ended += [x["unit"] for x in gone if x.get("unit")]
    # a card look (program_look) has no detached record, so it is never released above; its stop is derived on each
    # tick from the entry and its judge_loop record. Stamp the clear on it: an end at or before this time is answered
    # and gets a fresh look on HEAD (look_answered); an end after it stops again.
    stamped = []
    for x in s.get("blind_auto") or []:
        if isinstance(x, dict) and x.get("program_look") and x.get("unit"):
            x["cleared_at"] = time.time()
            stamped.append(x["unit"])
    if stamped:
        released["answered_looks"] = stamped
        was = was or {"why": "a stop of card look(s) %s recorded up to now is answered" % ", ".join(stamped)}
    if ended and not was:
        was = {"why": "the automatic run(s) %s ended and wrote no record" % ", ".join(ended)}
    s.setdefault("cleared", []).append({"at": time.time(), "why": o.why, "was": was, "released": released})
    st.setdefault("mods", {})[o.mod] = s
    _write(p, st)
    print("CLEARED %s (was: %s; released %d steward, %d fixer key(s), %d blind/in-game launch(es) that never started "
          "or ended with no record)" % (
              o.mod, (was or {}).get("why", "not stopped"), len(released.get("steward") or {}),
              len(released.get("fixers") or {}),
              len(released.get("blind_auto") or []) + len(released.get("ingame_auto") or [])
              + len(released.get("ingame_share") or [])))
    if released.get("answered_looks"):
        print("ANSWERED card look(s) %s: an end recorded up to now gets a fresh look on HEAD; a later end stops again"
              % ", ".join(released["answered_looks"]))
    print(HAND_NOTE % ("clear-%s-%d" % (o.mod, s["cleared"][-1]["at"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
