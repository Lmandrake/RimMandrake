#!/usr/bin/env python3
"""role_launch.py — the Dispatcher's role launcher (item DISPATCHER_BUILD_ROLE_LAUNCH_FROM_SCHEDULE; spec
design/RimMandrake/dispatcher_design_2026-10-26.md §3, §6). dispatcher.decide() calls decide_roles(); dispatcher.execute()
calls launch() / stop(). A program: it decides nothing the schedule and the role files do not say.

What it runs: every role in dispatcher_schedule.json `roles` that is `enabled` AND carries the launch keys
(LAUNCH_KEYS: instructions, seat, clone, model, ledger_item). An enabled role without them
is still an ALARM, as in v3.0: switching on a role nobody can run must be loud.

When: the role's clock slots — `quick_checks_local` (Conductor) or `runs_local` (Operations), local "HH:MM" — each
once per local day, launched in the first tick at or after the slot and no later than `slot_late_s` after it (a
missed slot is journaled, never run late). The slot equal to `economy_pass_local` is the economy pass, which carries
that slot's running check with it. A role with `after_role` (Conductor -> Operations) launches a slot only after that role's own
scheduled run for the slot it follows (08:00 -> 07:30, 20:00 -> 19:30; never an alarm run or yesterday's late run)
finished done and none is going (after_ready); it is decided after that role in each tick. Operations
also runs once per OPEN ops_watch alarm crossing, and once per worsening of one (<key>@worse<n>) (`alarm_runs`): `alarms_seen` is pruned to the alarms open now, so
one that clears runs again when it re-crosses (review W, W1); alarms already open when the role is first enabled run
once too (no baseline). One alarm run covers every open alarm not yet run, and alarm runs are at least
`alarm_run_gap_s` apart; alarms are read only from a MEASURED reading whose alarms dict is readable
(a blind tick prunes nothing and runs no alarm). An OPEN alarm whose reading is already back under the line
(clear_seen >= 1) buys no alarm run until it re-breaches (recovering_keys). A run of a mode in `model_by_mode` gets
that model (Operations' alarm runs: sonnet), the message of an alarm run carries its alarm rows and
`scope_by_mode[mode]`, and `launch_args` adds narrowing claude flags (LAUNCH_ARGS_OK) -- OPS_ROLE_SHRINK_RUN_COST.
One run per role at a time.

Weekdays (item DISPATCHER_BUILD_WEEKDAY_AND_EVENT_TRIGGERS): a slot may name its days, "Wed 09:00" or
"Mon,Thu 10:00" (parse_slot; an unreadable slot is an alarm and the role does not run).

Gates, in order, each journaled (and each refusal an ALARM when it needs a human):
  1. off switch: the role's `off_file` exists (its first line is the reason) -> skip the slot, no alarm.
  2. the ops_watch reading (status.json, `ops_status`): REFUSED with an alarm when it is missing, unreadable, older
     than `ops_stale_s` (45 min, conductor.md), its account cannot be resolved, or the account's runway or
     week_left_pct point is UNMEASURED. (conductor.md's table puts UNMEASURED/stale in AMBER; the build brief of
     2026-10-27 says refuse: refusing is the stricter of the two, so a quick run never launches on a blind reading.)
     EXCEPT a role with `degraded_reading_ok: true` (EVERY role by default since owner 2026-11-02, token limits
     advisory everywhere, TOKEN_LIMITS_TAME_BARK_NO_BITE; first Operations, the role that reads the watch; items
     OPERATIONS_FIX_RUNS_BLIND_WHEN_STALE and the 2026-11-01 brief): it launches with a
     noted alarm, its message marking the reading UNMEASURED and saying to diagnose the watch first. Caps and the
     account gate still apply; only a role that sets it false is still refused.
     The account is the switcher-registry label of the account a new process starts on
     (account_usage.new_process_account()): no account is named here.
  3. caps: the run's budget = its cap; it is REFUSED (alarm) when today's spend plus that budget
     passes `daily_token_cap`. Today's spend = tokens of finished runs (measured from the transcript when the result
     is missing) + the full budget of runs still going. A role with `caps_advisory: true` (EVERY role by default
     since owner 2026-11-02: "Nothing gets killed or stopped for that"; first Operations, e7069d65ba) is never refused,
     held, skipped or shrunk by a budget, daily cap or daily alarm-run count: overspend raises an immediate alarm
     instead (overspend_day, overbudget).
  4. account (dispatcher.account_gate, account_pick.py): the schedule's `account_pick` rule, asked at the moment of
     release; a SWITCH pick holds the launch (journaled once per slot) until the machine is switched or the slot is
     missed. The launch records the account it runs on.

Tokens: a finished run's `claude -p --output-format json` usage, ALL FOUR fields (input, cache_creation,
cache_read, output), per model, each weighted by that model's list price for it (MODEL_PRICES, run_tokens: unit
weighted_v2, one uncached Opus 5.5 input token = 1, so a cap measures cost, not context re-reads, and figures of
different models compare; ROLE_CAPS_REMEASURE_ON_REAL_RUNS, RIMMANDRAKE_WEIGH_TOKENS_BY_MODEL_OPUS_INPUT_UNIT). The
result's modelUsage (the whole process, subagents included) is read when present, else its usage as the run's model;
a model not in the table leaves the run UNMEASURED with the name. Every cap, budget, daily spend and overbudget
alarm here is in these units; the raw sum is kept beside it on the run as `raw_tokens`. A run over its budget is an ALARM after the fact: `claude -p` has no
token stop and nothing here stops a run at its token budget: the budget is checked on its result (the dollar
run_budget_usd stop is spend_watchdog.py's, from outside). No role is told its budget or spend (owner 2026-11-16); only a
`token_aware` role (Operations, the Conductor) is told the account's reading in its launch message; every other role is
token-blind and is told neither (owner 2026-10-27; review T, F1/F2). A run still going after
`run_max_s` is stopped (its claude_bounded scope and its unit) with an alarm; it stays `running` and the stop is
re-issued each tick until systemd says the unit AND its claude_bounded scope are inactive/failed (claude lives in the
scope, outside the unit; the scope is resolved while the unit runs). supervise_roles() does this for every persisted
run before PAUSE, a blind tick or a disabled role can end the tick (review round Q).

How it launches (proved 2026-10-27, D:\\ClaudeWork\\rimmandrake\\role_launch_2026-10-27\\proof\\RESULT.md): as its OWN
transient user service, `systemd-run --user --collect --unit rm-role-<name>-<epoch>`, which runs
`claude_bounded.sh -p --model <alias> --output-format json` in the role's clone, its prompt on stdin (launch_argv).
The dispatcher tick is a oneshot unit whose cgroup systemd kills when it exits; a child started there (even setsid) died before
claude_bounded made its scope, while the transient unit ran on and finished. PATH gets claude's directory: the user
manager's PATH has no ~/.local/bin. The model is the schedule's alias; claude resolves it from its own settings
(the GenAiSwitch route vars, genai_env.py's MODEL_VARS), and the id actually used is read back from the result.

Every launch, refusal, finish and stop is a dispatcher action: journaled, and noted on the role's `ledger_item`
(an alarm-run's note goes on its alarm item) when --apply. Dry-run launches nothing.
Names no host, account or model id.
"""
import effort as EF  # the one effort table (RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM)
import job_title as JT  # noqa: E402  the one title door (RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES)
import calendar
import datetime
import glob
import hashlib
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import time
import uuid
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from enomem_read import retry_read  # noqa: E402
import run_tmp  # noqa: E402  (the run's own TMPDIR: TMP_SCRATCH_ENFORCE_MUTANTS_CLEAN_UP)
from pinned_py import PINNED_PY  # noqa: E402  (the one interpreter name)
import role_clones  # noqa: E402  (a role's own clone: RIMMANDRAKE_MOVE_SEAT_CLONE_WRITERS_INTO_OWN_POOL_CLONES)
import act_record as AR  # noqa: E402  (the record a run owes and its end check: census gaps 3 and 4)

AUTH_BACKS_PER_DAY = 2
OVER_REPEAT, OVER_WINDOW_S = 3, 7 * 86400
# overbudget_repeat is a RATE (OPERATIONS_RUN_FIX_HALF_A_MILLION_HABIT): at least OVER_REPEAT overruns in the window
# AND at least OVER_RATE of the role's measured finished runs there. Operations runs ~25 times a day, so a bare
# "3 in 7 days" fired on any budget short of its maximum; a role whose budget sits near p90 overruns ~10%.
OVER_RATE = 0.2
AUTH_TEXT_MAX = 400     # an auth death's result IS the short API error; a long result merely quotes one
AUTH_RX = re.compile(r"failed to authenticate|oauth session expired|login expired|please run /login|"
                     r"authentication_failed", re.I)
# A run the ACCOUNT ended (ROLE_RUNS_BUILD_RESUME_AFTER_ACCOUNT_LOSS; owner 2026-11-04: "You could just poke the agents
# to continue where they were."): claude -p's result says is_error, terminal_reason api_error, api_error
# usage_limit_reached / api_error_status 429 ("You've hit your weekly limit · resets 12pm (America/Los_Angeles)",
# measured on 9 runs of the 2026-11-04 outage). Not a role failure: no role:<name>:failed. After real usage it is
# RESUMABLE: rs["resume"] holds its session, and once the reset its message names has passed (or RESUME_WAIT_S when it
# names none) and the account gate goes, the next tick relaunches it on the same unit template, slice and budget with
# `--resume <session>` and a continue prompt, at most RESUME_MAX times in a chain. A 0-usage death stays a fresh run
# on the normal schedule (it did no work to keep).
ACCOUNT_ERRORS = ("usage_limit_reached", "rate_limit", "rate_limit_error", "overloaded_error")
LIMIT_RX = re.compile(r"hit your (?:\w+ )?limit|usage limit|rate limit", re.I)
# budget: danger=a run resumes on a dead account at every tick; ends no work: a wait before the next try
RESUME_WAIT_S = 3600        # no reset named: try again after an hour (a still-dead account just waits again)
RESUME_MAX = 3              # resumes in a row that did no work; past it the run is given up, said. A leg that did work
#                             and then ended on the account spends none (failure_class: ACCOUNT LIMIT). The danger is a
#                             login that fails only for role runs (10-30: three such runs spent the day's limits)
# A Cloudflare challenge page ("Please run /login · API Error: 403 Attention Required! | Cloudflare", 2026-11-13) is
# transient, not a dead login: a run that did work and died on one is resumed ONCE after CLOUDFLARE_RETRY_S; one that did
# none gets its slot back (auth_failed_back). RIMMANDRAKE_RESCUE_STRANDED_CONDUCTOR_CLOUDFLARE_SAID_LOGIN.
CLOUDFLARE_RETRY_S = 120
CLOUDFLARE_RX = re.compile(r"attention required!?\s*\|\s*cloudflare", re.I)    # = login_watch.CLOUDFLARE_RX
# budget: danger=a resume nobody can launch stays for ever; ends no work: the resume is dropped, said
RESUME_TTL_S = 2 * 86400    # a resume not launchable for this long is dropped, said

LAUNCH_KEYS = ("instructions", "seat", "clone", "model", "ledger_item")
# Token limits are ADVISORY for every role (owner 2026-11-02, TOKEN_LIMITS_TAME_BARK_NO_BITE: "Please make token limits
# advisory at this time everywhere. Nothing gets killed or stopped for that, but it might call attention from another
# agent (Conductor, Operations) to investigate and THAT agent may determine it needs to be killed for evidence-based
# reasons."): caps_advisory and degraded_reading_ok default true, so no budget, daily cap or blind runway reading
# refuses, holds or shrinks a run; overspend_day / overbudget / role:<name>:ops raise the attention line instead. A role
# that sets either key false is back on the strict gates (kept, and tested, for when he lifts this).
# A role's run_max_s, alarm_run_gap_s and chain_max_per_day have one home, the control store (step role-caps,
# role_schedule.roles.<key>): no default here, so a role row without one is refused by validate_role.
ROLE_DEFAULTS = {"slot_late_s": 3600, "caps_advisory": True, "degraded_reading_ok": True}
ALARM_WORSE_SEP = "@worse"             # an alarm re-raised for getting worse is a new key, so it earns a new run: <key>@worse<n>
# extra claude flags a schedule entry may add (`launch_args`): only ones that narrow what a run loads. A role run
# that uses no MCP tool drops every MCP server's tools and instructions (OPS_ROLE_SHRINK_RUN_COST: 56,333 -> 48,098
# tokens of start context, re-read every turn); no flag that touches permissions, settings or auth.
LAUNCH_ARGS_OK = frozenset(("--strict-mcp-config", "--disable-slash-commands", "--exclude-dynamic-system-prompt-sections"))
# `slim_start: true` (RIMMANDRAKE_SLIM_OPERATIONS_START_PACKAGE_HALF_IS_UNRELATED, owner by card 2026-11-19, "Slim the
# start package"): the run's --settings also drop the owner's personal CLAUDE.md (written for his interactive seats) and
# auto-memory. Measured 2026-11-19 by probe: `--setting-sources project,local` does NOT drop ~/.claude/CLAUDE.md (it
# loads as a parent-directory file) and would drop the user settings' promptCacheTtl and plugins; `claudeMdExcludes`
# in --settings does drop it. The project CLAUDE.md stays.
def user_claude_mds():
    """The user-level CLAUDE.md paths a slim run excludes: ~/.claude/CLAUDE.md, CLAUDE_CONFIG_DIR's if set, and each
    account vault's (claude_bounded.sh may route the run to ~/.claude-accounts/<acct>, whose CLAUDE.md links to
    ~/.claude's: design/specs/2026-12-20-per-process-accounts/boundary.md)."""
    out = [os.path.join(os.path.expanduser("~"), ".claude", "CLAUDE.md")]
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    accts = os.environ.get("RM_ACCOUNTS_DIR") or os.path.join(os.path.expanduser("~"), ".claude-accounts")
    vaults = sorted(os.path.join(os.path.dirname(c), "CLAUDE.md")
                    for c in glob.glob(os.path.join(accts, "*", ".credentials.json")))
    for p in ([os.path.join(cfg, "CLAUDE.md")] if cfg else []) + vaults:
        if p not in out:
            out.append(p)
    return out


def slim_settings():
    return {"claudeMdExcludes": user_claude_mds(), "autoMemoryEnabled": False}


ROLE_REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))


def doc_sections(path, headings):
    """-> the `## ` sections of a markdown file whose heading text starts with each of `headings`, in that order, as
    one text. Raises ValueError naming a heading the file lacks (or one that matches twice), OSError if unreadable."""
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    starts = [i for i, ln in enumerate(lines) if ln.startswith("## ")]
    out = []
    for h in headings:
        hit = [i for i in starts if lines[i][3:].startswith(h)]
        if len(hit) != 1:
            raise ValueError("%s: heading %r matches %d sections, not 1" % (path, h, len(hit)))
        end = next((j for j in starts if j > hit[0]), len(lines))
        out.append("\n".join(lines[hit[0]:end]).strip())
    return "\n\n".join(out)


def launch_scope(job):
    """Pure. The `inline_by_mode` key of a due job: "incident" for an incident-only run (run_now_job set its
    `incident`), else its mode; an incident run that covers a slot (`covers`) is that slot's full run, so its mode."""
    return "incident" if job.get("incident") and not job.get("covers") else job["mode"]


def inline_instructions(role, scope, root=None):
    """-> (text, None) with the sections `inline_by_mode[scope]` names from the role's instructions, or (None, None)
    when the scope inlines nothing, or (None, cause) when they could not be read: the launch then says so and the run
    reads the whole file (an Operations run is never refused for a doc; RIMMANDRAKE_SLIM_OPERATIONS_START_PACKAGE_HALF_IS_UNRELATED)."""
    heads = (role.get("inline_by_mode") or {}).get(scope)
    if not heads:
        return None, None
    path = os.path.join(root or ROLE_REPO, role["instructions"])
    try:
        return doc_sections(path, heads), None
    except (OSError, ValueError) as e:
        return None, "%s: %s" % (type(e).__name__, e)
MODELS_OK = ("opus", "sonnet")         # model_by_mode: Sonnet is the floor (Agent_Policy; Haiku banned 2026-10-31)
ALARM_KEY_PREFIX = "alarm:"            # an Operations-only alarm (no ledger item) in alarms_seen: "alarm:<aid>" (V2)
# budget: danger=a dead ops reading read as current; ends no work: the launch gate says that the reading is old
OPS_STALE_S = 45 * 60
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")      # time.localtime().tm_wday order
ACTIVE = ("active", "activating", "deactivating", "reloading")
# the only states that end a run; anything else ("unknown", a failed query) is busy. "not-found" is a unit or scope
# systemd CONFIRMS it has no record of (collected by --collect, or never created because a pre-step failed first):
# absent, so ended() still needs the scope terminal and the marker scan empty (ROLE_UNITSTATE_FIX_GHOST_RUNS_NEVER_LEAVE)
TERMINAL = ("inactive", "failed", "not-found")
NOT_FOUND_RX = re.compile(r"could not be found|not found|not loaded|no such unit", re.I)
FUTURE_TOL_S = 300                     # a reading stamped further ahead than this is a clock fault, not fresh
USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
# The ONE token measure (weighted_v2, RIMMANDRAKE_WEIGH_TOKENS_BY_MODEL_OPUS_INPUT_UNIT; the owner, 2026-11-16: "I
# want you to properly weight tokens by the model as well so they are more comparable."): each usage field weighted
# by THAT model's own list price for it, divided by the list price of one uncached REF_MODEL input token. One
# weighted token = the list cost of one uncached Opus 5.5 input token, whatever model spent it.
# MODEL_PRICES is loaded from the single canonical catalog `~/dev/Lodestar/sync/models.json` (overridable via
# LODESTAR_MODELS_PATH). Source: Anthropic's pricing page, fetched 2026-11-16 (platform.claude.com/docs/en/about-claude/
# pricing.md; copy D:\ClaudeWork\rimmandrake\weighted_v2\pricing_2026-11-16.md). Checked against the CLI's own
# modelUsage costUSD: every costBasis "list" entry of 177 in dispatcher\detached\*.out.json (Opus 5.5 163, Sonnet 5.5
# 12, Fable 5.2 2) matches to 1e-6 (selftest_weighted_v2_by_model V2); the two Fable 5.2 entries with costBasis
# "unknown" are priced by the CLI at Opus 5.5 rates, so a run's costUSD is not trusted for spend. Haiku 5.5 is tiered
# by prompt size and its <=100K-token tier is the row here: 3 of 3 measured entries match it exactly (the residue is
# web-search fees, $10 per 1,000 searches, which weigh no tokens); its >100K tier is 5x and would be undercounted.
# A model not in the table raises UnknownModel by name: there is no fallback weight. Was weighted_v1 (to 2026-11-16):
# weights relative to the SAME model's input token (TOKEN_WEIGHTS below, kept for converting old records), so an
# Opus and a Fable figure were not comparable and Opus 5.5 cache reads weighed 0.1 where their price is 0.05.
def _models_json_candidates():
    cands = []
    env = os.environ.get("LODESTAR_MODELS_PATH", "").strip()
    if env:
        cands.append(os.path.abspath(os.path.expanduser(env)))
    cands.append(os.path.join(os.path.dirname(ROLE_REPO), "Lodestar", "sync", "models.json"))
    home_cand = os.path.expanduser("~/dev/Lodestar/sync/models.json")
    if home_cand not in cands:
        cands.append(home_cand)
    return cands


def _load_model_prices():
    cands = _models_json_candidates()
    for path in cands:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
            if not isinstance(doc, dict) or doc.get("schema_version") != 1:
                raise RuntimeError("invalid model catalog at %s: expected schema_version 1" % path)
            fields = tuple(doc["price_fields"])
            prices = {
                m: {f: Fraction(str(entry["prices"][f])) for f in fields}
                for m, entry in doc["models"].items()
                if isinstance(entry.get("prices"), dict)
            }
            return doc["unit"], doc["ref_model"], fields, prices
    raise RuntimeError(
        "canonical model catalog models.json not found (tried %s; set LODESTAR_MODELS_PATH)"
        % ", ".join(cands)
    )


TOKEN_UNIT, REF_MODEL, PRICE_FIELDS, MODEL_PRICES = _load_model_prices()
# run-now (V3_ROLES_BUILD_EIGHT_CHAIRS_ONE_TABLE): a one-shot run asked for by hand, held in the dispatcher state as
# st["roles"][R]["run_now"] and launched by the next tick through every gate a scheduled run passes. A request the
# ticks could not launch for this long (busy, account hold) expires, said; refusals (off, ops, cap) consume it.
# budget: danger=a hand request starts a run that nobody waits for any more; ends no work: the request expires, said
RUN_NOW_TTL_S = 3600
# The one alias table (design/specs/2026-11-22-run-spend-and-model-alias/boundary.md): the variable that names each
# alias's model id, as genai_env.py's MODEL_VARS (~/dev/Lodestar/bin/lib/genai_env.py) names it. resolve_model prices an alias through it; launch_model gives the id a tier launches as.
MODEL_VARS = {"fable": "ANTHROPIC_DEFAULT_FABLE_MODEL", "opus": "ANTHROPIC_DEFAULT_OPUS_MODEL",
              "sonnet": "ANTHROPIC_DEFAULT_SONNET_MODEL", "haiku": "ANTHROPIC_DEFAULT_HAIKU_MODEL"}
TIERS = ("fable", "opus", "sonnet")   # the owner's ladder 2026-11-12: Sonnet is the floor; Haiku is banned (2026-10-31)
# With no variable set (a subscription), the CLI resolves these aliases itself. It resolved "fable" to claude-fable-5-1
# (measured 2026-11-12 and 2026-11-16), and the ladder means Fable 5.2, so a Fable launch needs its variable.
CLI_ALIASES = ("opus", "sonnet")
SETTINGS = os.path.expanduser("~/.claude/settings.json")


# ---------------------------------------------------------------- paths and readings

def wsl_path(p):
    """D:\\x\\y -> /mnt/d/x/y (schedule paths are written Windows-native for the owner)."""
    if p and len(p) > 2 and p[1] == ":" and p[2] in "\\/":
        return "/mnt/%s/%s" % (p[0].lower(), p[3:].replace("\\", "/"))
    return p


def ops_status_path(sch):
    if sch.get("ops_status"):
        return wsl_path(sch["ops_status"])
    for m in sch.get("measure") or []:
        if m.get("name") == "ops_watch" and m.get("out"):
            return os.path.join(wsl_path(m["out"]), "status.json")
    return None


def utc_epoch(iso_s):
    try:
        return calendar.timegm(time.strptime(iso_s, "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        return None


def finite(v):
    """A real number: int/float, not bool, not NaN/inf (Python's json accepts NaN and Infinity)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def ops_reading(status, account, now, stale_s=OPS_STALE_S, model=None):
    """Pure. status = parsed status.json (or None), account = resolved label (or None).
    -> {"state": "MEASURED", "account", "runway", "runway_m", "week_left", "week_left_m", "at", "week_limit"}
       or {"state": "UNMEASURED", "why"}.
    model = the run's model (alias or id): week_left is then the LOWER of the all-models point and that model's own
    weekly limit (`accounts.<label>.model_week_left_pct.<scope>`, ops_watch), week_limit names which one; a model
    with no such point reads the all-models figure (RIMMANDRAKE_READ_FABLE_WEEKLY_METER_USAGE_LINE_NEVER_SHOWED)."""
    if not isinstance(status, dict):
        return {"state": "UNMEASURED", "why": "ops_watch status.json missing or unreadable"}
    at = utc_epoch(status.get("at"))
    if at is None:
        return {"state": "UNMEASURED", "why": "ops_watch status.json has no readable 'at'"}
    if at - now > FUTURE_TOL_S:
        return {"state": "UNMEASURED", "why": "ops_watch status.json 'at' %s is %d min in the FUTURE (clock or file "
                "wrong)" % (status.get("at"), (at - now) // 60)}
    if now - at > stale_s:
        return {"state": "UNMEASURED", "why": "ops_watch status.json is STALE: at %s, %d min old (> %d)"
                % (status.get("at"), (now - at) // 60, stale_s // 60)}
    if not account:
        return {"state": "UNMEASURED", "why": "the account this machine runs on is not resolved (registry/live email)"}
    pts = status.get("points") or {}
    if not isinstance(pts, dict):
        return {"state": "UNMEASURED", "why": "ops_watch status.json 'points' is not a mapping"}
    out = {"state": "MEASURED", "account": account, "at": status.get("at")}
    for key, name in (("runway", "runway"), ("week_left_pct", "week_left")):
        p = pts.get("accounts.%s.%s" % (account, key)) or {}
        if not isinstance(p, dict):
            p = {}
        if p.get("m") not in ("MEASURED", "ESTIMATE") or not finite(p.get("v")):
            return {"state": "UNMEASURED", "why": "accounts.%s.%s is %s%s%s" % (
                account, key, p.get("m") or "absent", (" (%s)" % p["why"]) if p.get("why") else "",
                "" if p.get("m") not in ("MEASURED", "ESTIMATE") else ", value %r not a finite number" % (p.get("v"),))}
        out[name], out[name + "_m"] = float(p["v"]), p["m"]
    out["week_limit"] = "all models"
    if model:
        import account_usage as AU
        pre = "accounts.%s.model_week_left_pct." % account
        scopes = {k[len(pre):]: v for k, v in pts.items() if k.startswith(pre) and isinstance(v, dict)}
        scope = AU.scope_for(model, scopes)
        p = scopes.get(scope) or {}
        if scope and p.get("m") in ("MEASURED", "ESTIMATE") and finite(p.get("v")) and float(p["v"]) < out["week_left"]:
            out["week_left"], out["week_left_m"], out["week_limit"] = float(p["v"]), p["m"], scope
    return out


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate_role(role):
    """Raises ValueError naming the first schedule value decide_roles cannot use (review round U, N5): a role with a
    bad value is skipped with an alarm, never allowed to raise through the whole tick."""
    if role.get("runner", "claude") not in ("claude", "codex"):
        raise ValueError("runner must be claude or codex")
    if "throttle_bands" in role:
        raise ValueError("throttle_bands are retired (the Conductor, 2026-11-23; nothing reads them): remove the key")
    if "slot_when" in role:
        raise ValueError("slot_when is retired with the Arbiter (CONCEPT_LOCK_UNBLOCK_SIGNER_NEVER_CALLED): remove the key")
    if "cover_window_s" in role and not (_num(role["cover_window_s"]) and role["cover_window_s"] >= 0):
        raise ValueError("cover_window_s %r is not a number >= 0" % (role["cover_window_s"],))
    for k in ("run_token_cap", "quick_token_cap", "economy_token_cap", "daily_token_cap", "incident_token_cap"):
        if role.get(k) is not None and not (_num(role[k]) and role[k] >= 0):
            raise ValueError("%s %r is not a number >= 0" % (k, role[k]))
    # run_budget_usd: the HARD per-run spend stop, enforced from outside by spend_watchdog.py (was claude's --max-budget-usd
    # until owner 2026-11-16: the agent is never told its spend) (owner 2026-11-12: "Don't let any burn go
    # to 90M this time ok?"); the token caps above stay advisory
    if role.get("run_budget_usd") is not None and not (_num(role["run_budget_usd"]) and role["run_budget_usd"] > 0):
        raise ValueError("run_budget_usd %r is not a number > 0" % (role["run_budget_usd"],))
    la = role.get("launch_args", [])
    if not (isinstance(la, list) and all(isinstance(x, str) and x in LAUNCH_ARGS_OK for x in la)):
        raise ValueError("launch_args %r: each must be one of %s" % (la, ", ".join(sorted(LAUNCH_ARGS_OK))))
    mbm = role.get("model_by_mode", {})
    if not (isinstance(mbm, dict) and all(isinstance(v, str) and v in MODELS_OK for v in mbm.values())):
        raise ValueError("model_by_mode %r: each model must be one of %s" % (mbm, ", ".join(MODELS_OK)))
    sbm = role.get("scope_by_mode", {})
    if not (isinstance(sbm, dict) and all(isinstance(v, str) for v in sbm.values())):
        raise ValueError("scope_by_mode %r is not a mapping of mode to text" % (sbm,))
    ibm = role.get("inline_by_mode", {})
    if not (isinstance(ibm, dict) and all(isinstance(v, list) and v and all(isinstance(h, str) and h for h in v)
                                          for v in ibm.values())):
        raise ValueError("inline_by_mode %r is not a mapping of mode to a list of headings" % (ibm,))
    if "slim_start" in role and not isinstance(role["slim_start"], bool):
        raise ValueError("slim_start %r is not true or false" % (role["slim_start"],))
    if "caps_advisory" in role and not isinstance(role["caps_advisory"], bool):
        raise ValueError("caps_advisory %r is not true or false" % (role["caps_advisory"],))
    for k in ("slot_late_s", "run_max_s"):
        # the time bounds are never optional: None would override ROLE_DEFAULTS and crash supervision on every tick;
        # 0 would stop every run at once (review V, V3)
        if not (_num(role.get(k)) and role[k] > 0):
            raise ValueError("%s %r is not a number > 0" % (k, role.get(k)))
    # alarm runs on need their gap, a store row (step role-caps): no code default stands in for it. (The chain cap is
    # read only through the store's consumable, chain_cap, which fails by name on a row without one.)
    if role.get("alarm_runs") and not (_num(role.get("alarm_run_gap_s")) and role["alarm_run_gap_s"] >= 0):
        raise ValueError("alarm_runs is on but alarm_run_gap_s %r is not a number >= 0" % (role.get("alarm_run_gap_s"),))
    # decide_roles reads only TODAY's slots: a late window past local midnight would drop the slot silently after
    # midnight (neither launched nor journaled missed). Refuse it loudly (review night).
    for t in role.get("quick_checks_local") or role.get("runs_local") or []:
        h, m = parse_slot(t)[1].split(":")
        if (int(h) * 60 + int(m)) * 60 + role["slot_late_s"] >= 86400:
            raise ValueError("slot %r + slot_late_s %r crosses local midnight" % (t, role["slot_late_s"]))


def codex_reading():
    """Use the Codex meter, never a Claude account's headroom, for an opted-in run."""
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Utils"))
    import agent_runner
    at_line = None
    try:
        p = agent_runner.quota_gate()
    except agent_runner.AtLine as e:      # a measured reading the plan's line holds: the launch waits (codex_stop)
        p, at_line = e.points, str(e)
    except agent_runner.Refused as e:
        return {"state": "UNMEASURED", "why": str(e)}
    out = {"state": "MEASURED", "account": None, "at": iso(time.time()),
           "runway": p.get("codex.runway", {}).get("v"),
           "week_left": 100 - p["codex.week_used_pct"]["v"],
           "runway_m": p.get("codex.runway", {}).get("m", "UNMEASURED"), "week_left_m": "MEASURED"}
    if at_line:
        out["at_line"] = at_line
    return out


def codex_stop(cfg, r):
    """Pure. A Codex role's launch waits while Codex is at or under its leave line: the account plan's answer that
    codex_reading carries as `at_line` (`./acct can-use codex`; the line is a step of the plan, `./acct line codex N
    --until-reset --why "..."`). No role holds a line of its own (item
    RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS: DesignerCodex's 25 ignored the plan's 0 of a drain
    day). Not a token cap (those stay advisory). -> why, or None."""
    if cfg.get("runner") != "codex" or r.get("state") != "MEASURED" or r.get("degraded") or not r.get("at_line"):
        return None
    return "%s; held until the plan's line or the reading lets it run" % r["at_line"]


def parse_slot(s):
    """Pure. "HH:MM" (every day) | "Wed 09:00" | "Mon,Thu 10:00" -> (frozenset of tm_wday or None, "HH:MM").
    Raises ValueError on anything else: a slot the launcher cannot read is an alarm, never a guess."""
    parts = str(s).split()
    if len(parts) not in (1, 2):
        raise ValueError("slot %r: want 'HH:MM' or 'Ddd[,Ddd] HH:MM'" % (s,))
    hhmm = parts[-1]
    hm = hhmm.split(":")
    if len(hm) != 2 or not all(x.isdigit() for x in hm) or int(hm[0]) > 23 or int(hm[1]) > 59:
        raise ValueError("slot %r: time %r is not HH:MM" % (s, hhmm))
    if len(parts) == 1:
        return None, hhmm
    days = set()
    for d in parts[0].split(","):
        if d.strip().title() not in WEEKDAYS:
            raise ValueError("slot %r: weekday %r is not one of %s" % (s, d, ",".join(WEEKDAYS)))
        days.add(WEEKDAYS.index(d.strip().title()))
    return frozenset(days), hhmm


def weekday(t):
    return time.localtime(t).tm_wday


def slots(role, day=None):
    """-> [(slot, mode, cap)] in schedule order; slot is the schedule's string ("09:00", "Wed 09:00"). day (an epoch)
    keeps only the slots that run on that local weekday. Raises ValueError on an unreadable slot."""
    times = role.get("quick_checks_local") or role.get("runs_local") or []
    quick = "quick_token_cap" in role
    qcap = role.get("quick_token_cap") if role.get("quick_token_cap") is not None else role.get("run_token_cap")
    out = []
    for t in times:
        days, hhmm = parse_slot(t)
        if day is not None and days is not None and weekday(day) not in days:
            continue
        # a cap of 0 is a cap (the launch is then refused), never a fall-back to another cap (review night r3)
        if hhmm == role.get("economy_pass_local") and role.get("economy_token_cap") is not None:
            out.append((t, "economy", role["economy_token_cap"]))
        else:
            out.append((t, "quick" if quick else "run", qcap))
    return out


def slot_epoch(now, slot):
    """The epoch of a slot ("HH:MM" or "Ddd HH:MM": the weekday is the caller's filter) on now's local day."""
    lt = time.localtime(now)
    h, m = (int(x) for x in str(slot).split()[-1].split(":"))
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, m, 0, 0, 0, -1))


def day_of(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def slot_key(day, slot):
    """The ONE done/run key of a scheduled slot: "YYYY-MM-DD <slot as the schedule writes it>" ("2026-10-28 07:30",
    "2026-10-28 Wed 07:30"). Writers (the due list) and readers (after_slots) both build it here, so a weekday slot's
    parent and dependent agree (review dispatcher-full #6)."""
    return "%s %s" % (day_of(day), slot)


def prev_day(now):
    """An epoch on the local CALENDAR day before now's (noon of it): now - 86400 lands two days back just after a
    spring-forward midnight (a 23-hour day) (review dispatcher-full #7). mktime normalises day 0 to the month before."""
    lt = time.localtime(now)
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - 1, 12, 0, 0, 0, 0, -1))


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def read_ledger():
    """The ledger as every production reader sees it (model.read(), no argument: history + every shard) folded into
    a World. Raises on a malformed line (model.read reports, never skips)."""
    import importlib.util
    mod = sys.modules.get("rimflow_model_ro")
    if mod is None:
        spec = importlib.util.spec_from_file_location(
            "rimflow_model_ro", os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.modules["rimflow_model_ro"] = mod
    events = mod.read()
    return {"events": events, "world": mod.replay(events=events)}


def _usage_vals(result):
    """-> the usage dict and its four fields, or (None, None) when any is missing, not a whole non-negative number, or
    a bool: an absent field is unknown spend, never zero (review Q 8)."""
    u = result.get("usage") if isinstance(result, dict) else None
    if not isinstance(u, dict):
        return None, None
    vals = [u.get(k) for k in USAGE_KEYS]
    if not all(finite(v) and v >= 0 and float(v).is_integer() for v in vals):
        return None, None
    return u, dict(zip(USAGE_KEYS, (int(v) for v in vals)))


def raw_tokens(result):
    """Pure. The unweighted sum of the four usage fields (kept on the run for the record), or None (UNMEASURED)."""
    u, v = _usage_vals(result)
    return None if v is None else sum(v.values())


class UnknownModel(KeyError):
    """A model id (or alias) MODEL_PRICES has no row for: weighed by no fallback, it is named and raised."""

    def __str__(self):
        return self.args[0] if self.args else "unknown model"


_MODEL_TAIL_RX = re.compile(r"(\[1m\]|@[\w.:-]+|-v\d+(:\d+)?|-\d{8})$")


def resolve_model(model):
    """-> the MODEL_PRICES key of `model`, or raise UnknownModel naming it. Accepts a bare id, a provider-prefixed id
    (anything before its "claude-" part is dropped), a dated, versioned or [1m] suffix, any case, and a CLI alias
    (MODEL_VARS, read as model_id reads it: the env, then ~/.claude/settings.json; never assumed)."""
    if not isinstance(model, str) or not model.strip():
        raise UnknownModel("no model given: weighted tokens need the model that spent them (MODEL_PRICES)")
    name = model.strip().lower()
    if name in MODEL_VARS:
        env = model_id(name)
        if not env:
            raise UnknownModel("model alias %r: its env var %s is unset, so its model is unknown (MODEL_PRICES)"
                               % (model, MODEL_VARS[name]))
        return resolve_model(env)
    i = name.rfind("claude-")
    mid = name[i:] if i >= 0 else name
    while True:
        cut = _MODEL_TAIL_RX.sub("", mid)
        if cut == mid:
            break
        mid = cut
    if mid not in MODEL_PRICES:
        raise UnknownModel("unknown model %r (as %r): not in role_launch.MODEL_PRICES; add its list prices from "
                           "Anthropic's pricing page, there is no fallback weight" % (model, mid))
    return mid


def tier(model):
    """The ladder tier a model name means: 'claude-fable-5-2', 'Opus' and 'us.anthropic.claude-opus-5-5-v1:0' are
    faults of form, repaired to 'fable' / 'opus' / 'opus'. A name that holds no tier, or two, comes back as given, so a
    gate on TIERS still refuses it (Haiku is banned). Seen 2026-11-21: a full id was refused three times and a mod
    paused."""
    if not isinstance(model, str):
        return model
    low = model.strip().lower()
    hits = [t for t in TIERS if t in low]
    return hits[0] if len(hits) == 1 else model


def launch_model(model, env=None):
    """-> the `claude --model` argument for `model`: its tier's id from the environment (model_id); with no variable,
    the bare alias for a tier the CLI resolves itself (CLI_ALIASES). A Fable launch with no variable raises
    UnknownModel naming it: the CLI's own "fable" launched claude-fable-5-1. A name that is no tier comes back as
    given, for the caller's gate to refuse."""
    t = tier(model)
    if t not in TIERS:
        return model
    v = model_id(t, env)
    if v:
        return v
    if t in CLI_ALIASES:
        return t
    raise UnknownModel("model %r: its env var %s is unset in the environment and in %s, so the id it launches as is "
                       "unknown (the CLI's own alias %r launched claude-fable-5-1)" % (model, MODEL_VARS[t], SETTINGS, t))


def model_weights(model):
    """-> {PRICE_FIELDS: Fraction}: `model`'s list price per field / REF_MODEL's input price (weighted_v2)."""
    ref = MODEL_PRICES[REF_MODEL]["input_tokens"]
    return {k: p / ref for k, p in MODEL_PRICES[resolve_model(model)].items()}


def _whole(x):
    return finite(x) and x >= 0 and float(x).is_integer()


def _weigh(model, inp, w5, w1, read, out):
    """Exact weighted_v2 of one model's usage fields (a Fraction). An all-zero entry weighs 0 without resolving its
    model (the CLI's "<synthetic>" turns spend nothing)."""
    if not (inp or w5 or w1 or read or out):
        return Fraction(0)
    W = model_weights(model)
    return (inp * W["input_tokens"] + w5 * W["cache_write_5m"] + w1 * W["cache_write_1h"]
            + read * W["cache_read_input_tokens"] + out * W["output_tokens"])


def _split(cw, a, b):
    """Cache writes split by TTL when the two parts are whole and add up; else all at the dearer 1h rate."""
    if _whole(a) and _whole(b) and int(a) + int(b) == cw:
        return int(a), int(b)
    return 0, cw


MU_KEYS = ("inputTokens", "cacheCreationInputTokens", "cacheReadInputTokens", "outputTokens")


def _model_usage_tokens(mu):
    """modelUsage {model: {inputTokens, ...}} -> exact weighted_v2 (Fraction), or None when any entry's four fields are
    not whole numbers (UNMEASURED). An absent field reads 0 here: the CLI omits a field it never billed."""
    tot = Fraction(0)
    for m, x in mu.items():
        if not isinstance(x, dict):
            return None
        vals = [x.get(k, 0) for k in MU_KEYS]
        if not all(_whole(v) for v in vals):
            return None
        inp, cw, read, out = (int(v) for v in vals)
        w5, w1 = _split(cw, x.get("cacheCreationEphemeral5mInputTokens"), x.get("cacheCreationEphemeral1hInputTokens"))
        tot += _weigh(m, inp, w5, w1, read, out)
    return tot


def run_tokens(result, model=None):
    """Pure. A `claude -p --output-format json` result -> its spend in weighted_v2 tokens (MODEL_PRICES), rounded up, or
    None (UNMEASURED). Reads result["modelUsage"] when present: the whole process, subagents included, per model (the
    CLI's costUSD is the same sum). Else result["usage"] (four fields, as _usage_vals), weighed as `model`. Cache
    writes are split by TTL when the split adds up, else weighed at the dearer 1h rate (never a guess in the cheap
    direction). An unknown or missing model raises UnknownModel by name: it is never weighed as some other model. The
    run is failed and its spend counted at its budget when UNMEASURED."""
    mu = result.get("modelUsage") if isinstance(result, dict) else None
    if isinstance(mu, dict) and mu:
        tot = _model_usage_tokens(mu)
        return None if tot is None else int(math.ceil(tot))
    u, v = _usage_vals(result)
    if v is None:
        return None
    w5, w1 = (_split(v["cache_creation_input_tokens"], (u.get("cache_creation") or {}).get("ephemeral_5m_input_tokens"),
                     (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens"))
              if isinstance(u.get("cache_creation"), dict) else (0, v["cache_creation_input_tokens"]))
    if not any(v.values()):
        return 0
    return int(math.ceil(_weigh(resolve_model(model), v["input_tokens"], w5, w1, v["cache_read_input_tokens"],
                                v["output_tokens"])))


def model_usage_of(result):
    """-> the four raw fields (and TTL split) per model of a result's modelUsage, for a run record to keep, or None."""
    mu = result.get("modelUsage") if isinstance(result, dict) else None
    if not isinstance(mu, dict) or not mu:
        return None
    keep = MU_KEYS + ("cacheCreationEphemeral5mInputTokens", "cacheCreationEphemeral1hInputTokens")
    return {m: {k: x[k] for k in keep if k in x} for m, x in mu.items() if isinstance(x, dict)}


V1_UNIT = "weighted_v1"


def stored_unit(rec):
    """-> the unit of a stored spend figure (a detached or role run record, a RUN_SPEND line, a stage record's spend
    row): its token_unit, else weighted_v1. Every writer stamps its unit; a record with none was written before the
    weighted_v2 switch (2026-11-16 23:05 PST): 0 of 405 unstamped detached records with tokens ended after it, and the
    committed rows with none were stamped from their run records (measured 2026-11-22,
    design/specs/2026-11-22-run-spend-and-model-alias/equivalence.md). The one reader of a figure's unit."""
    u = rec.get("token_unit") if isinstance(rec, dict) else None
    return u if isinstance(u, str) and u.strip() else V1_UNIT


def tokens_v2(rec):
    """A stored spend record ({tokens, token_unit, model, model_usage?}) -> (weighted_v2 tokens or None, basis).
    basis "v2": already weighted_v2, returned as it is (never weighted twice). "v1_usage": a weighted_v1 record that
    kept its per-model usage, recomputed from it. "v1_bound": a weighted_v1 record with only its figure, times its
    model's input weight -- an UPPER bound (v1 weighed cache reads at 0.1, and no model's read price is above 0.1x its
    input price), marked so. "unmeasured": no figure. "unit <name>": a unit this cannot convert (None). The unit is
    stored_unit's. A model MODEL_PRICES cannot price raises UnknownModel by name."""
    if not isinstance(rec, dict):
        return None, "unmeasured"
    t = rec.get("tokens")
    unit = stored_unit(rec)
    if unit == TOKEN_UNIT:
        return (None if t is None else int(t)), ("v2" if t is not None else "unmeasured")
    if unit != V1_UNIT:
        return None, "unit %s" % unit
    mu = rec.get("model_usage")
    if isinstance(mu, dict) and mu:
        tot = _model_usage_tokens(mu)
        if tot is not None:
            return int(math.ceil(tot)), "v1_usage"
    if t is None:
        return None, "unmeasured"
    return int(math.ceil(int(t) * model_weights(rec.get("model"))["input_tokens"])), "v1_bound"


PROJECTS = os.path.join(os.path.expanduser("~"), ".claude", "projects")


def _transcript_files(run, projects):
    """-> the transcript files of `run`: its pinned session (`--session-id`, launch) and that session's subagents, or
    for a run launched before the pin, the one recent transcript whose first lines name its unit."""
    import glob
    sid = run.get("session")
    if sid:
        return sorted(glob.glob(os.path.join(projects, "*", sid + ".jsonl"))
                      + glob.glob(os.path.join(projects, "*", sid, "subagents", "*.jsonl")))
    tag = "role launch %s]" % run.get("unit")
    for f in glob.glob(os.path.join(projects, "*", "*.jsonl")):
        try:
            if os.path.getmtime(f) < run.get("at", 0) - 60:
                continue
            with open(f, encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh):
                    if i >= 12:
                        break
                    if tag in line and '"type":"user"' in line.replace(" ", ""):
                        return [f]
        except OSError:
            continue
    return []


def transcript_usage(run, projects=PROJECTS):
    """A run with no result (killed at run_max_s, frozen by a stop, a torn out file) is measured from its transcript
    instead of being counted at its budget (OPS_ROLE_DIAGNOSE_STARVED_AT_FOUR_RUNS: a frozen 11-02 run spent 261,105
    weighted and was charged 450,000). -> a `usage` dict in the result's shape (the four USAGE_KEYS and the
    cache_creation TTL split), or None (UNMEASURED: no transcript, or no assistant turn in it). Each API message is
    logged once per content block with the same usage; the last line of each message id is taken (matches the result
    json exactly on rm-role-operations-1793627400). A resumed run (resume_of) counts only turns from its launch on."""
    since = run.get("at") if run.get("resume_of") else None
    per = {}
    for f in _transcript_files(run, projects):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if '"assistant"' not in line:
                        continue
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    m = e.get("message") if isinstance(e, dict) and e.get("type") == "assistant" else None
                    if since is not None and (utc_epoch(str(e.get("timestamp") or "")[:19] + "Z") or 0) < since:
                        continue     # a resumed session's file also holds the turns of the run it continues
                    if isinstance(m, dict) and isinstance(m.get("usage"), dict) and m.get("id"):
                        per[(f, m["id"])] = (m["usage"], m.get("model"))
        except OSError:
            continue
    if not per:
        return None
    return _sum_usage(per.values())


def _sum_usage(pairs):
    """[(message usage, message model)] -> the summed `usage` (USAGE_KEYS + cache_creation when every write was
    split) with "model_usage": the same per model in modelUsage's shape, so run_tokens(transcript_result(tu)) weighs
    each model at its own prices. None when a field is not a whole non-negative number."""
    tot = {k: 0 for k in USAGE_KEYS}
    split = {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": 0}
    whole = True
    mu, unsplit = {}, set()
    for u, model in pairs:
        e = mu.setdefault(str(model or "?"), {"inputTokens": 0, "cacheCreationInputTokens": 0,
                                              "cacheReadInputTokens": 0, "outputTokens": 0,
                                              "cacheCreationEphemeral5mInputTokens": 0,
                                              "cacheCreationEphemeral1hInputTokens": 0})
        for k, mk in zip(USAGE_KEYS, MU_KEYS):
            v = u.get(k) or 0
            if not (finite(v) and v >= 0):
                return None
            tot[k] += int(v)
            e[mk] += int(v)
        c = u.get("cache_creation")
        if isinstance(c, dict):
            for k, mk in (("ephemeral_5m_input_tokens", "cacheCreationEphemeral5mInputTokens"),
                          ("ephemeral_1h_input_tokens", "cacheCreationEphemeral1hInputTokens")):
                split[k] += int(c.get(k) or 0)
                e[mk] += int(c.get(k) or 0)
        elif u.get("cache_creation_input_tokens"):
            whole = False
            unsplit.add(str(model or "?"))
    for m in unsplit:          # a model with an unsplit write: all its writes at the dearer 1h rate (_split)
        mu[m].pop("cacheCreationEphemeral5mInputTokens")
        mu[m].pop("cacheCreationEphemeral1hInputTokens")
    if whole:
        tot["cache_creation"] = split            # run_tokens uses it only when it adds up; else all at the 1h rate
    tot["model_usage"] = mu
    return tot


def transcript_result(tu):
    """A transcript_usage dict -> a result-shaped dict run_tokens weighs per model (its modelUsage), or None."""
    if not isinstance(tu, dict):
        return None
    return {"usage": {k: v for k, v in tu.items() if k != "model_usage"}, "modelUsage": tu.get("model_usage") or {}}


def run_spend(r):
    """A run record's spend in TOKEN_UNIT for a cap: tokens_v2's figure (a weighted_v1 record converted, the model read
    from model_id, else model). UNMEASURED counts its budget: no figure, a unit it cannot convert, or a model
    MODEL_PRICES cannot price. Never 0 for a figure it could not weigh."""
    try:
        t, _basis = tokens_v2(dict(r, model=r.get("model_id") or r.get("model")))
    except UnknownModel:
        t = None
    return r.get("budget", 0) if t is None else t


def spent_today(rs, now):
    day = day_of(now)
    tot = 0
    for r in rs.get("runs") or []:
        if r.get("runner") == "codex":
            continue
        if r.get("day") != day:
            continue
        tot += run_spend(r)
    return tot


def finished_in_window(rs, now):
    """Pure. Measured finished runs in the overrun window: the fin_at stamps, or (state written before fin_at
    existed) the finished runs still on record with tokens, whichever is more; never below 1."""
    fin = len([t for t in rs.get("fin_at") or [] if now - t < OVER_WINDOW_S])
    kept = len([r for r in rs.get("runs") or [] if r.get("state") != "running" and r.get("tokens") is not None
                and now - r.get("at", 0) < OVER_WINDOW_S])
    return max(fin, kept, 1)


def overspend_day(name, rs, item, daily, spent, budget, now, act, did):
    """An advisory-capped role (`caps_advisory`, Operations, owner 2026-11-02) is never refused for money; a day
    that passes its expected total (daily_token_cap) raises an IMMEDIATE alarm instead, once a day: a note on its
    item and a RAISE FIRST line in the Conductor log, so the cost is fixed fast without starving the watch."""
    if rs.get("overspend_day") == day_of(now):
        return
    rs["overspend_day"] = day_of(now)
    act(do="alarm", kind="role:%s:overspend_day" % name, ticket=item, note=True, conductor_log=True,
        why="%s is over its expected day: %d weighted used today%s > daily_token_cap %d; %s" % (
            name, spent, " + %d for this run" % budget if budget else "", daily, did),
        raise_first="%s is spending past its expected day (advisory cap %d): file an item and cut its cost now; "
                    "never starve it." % (name, daily))


def _door_lines(role, unit):
    """The Conductor's headless run carries the owner's unread door lines word for word, and the one command that
    writes them into the Conductor log and marks them read (owner_door.py; page
    design/specs/2026-12-03-owner-message-door/boundary.md). Marks nothing itself: a run that dies first leaves them
    unread for the next reader. Any other role: []."""
    if role.get("name") != "Conductor":
        return []
    try:
        import owner_door
        got, torn = owner_door.unread_with_torn()
    except Exception as e:  # noqa: BLE001 - the launch goes on; the window's wake reads the inbox too
        if type(e).__name__ == "TestDoor":
            return []               # a test process that did not point at a temp door reads none
        return ["HIS WORDS THROUGH THE DOOR: COULD NOT LOOK (%s: %s): run python3 src/RimMandrake/rimflow/owner_door.py "
                "unread" % (type(e).__name__, e)]
    if not got:
        return []
    return [owner_door.render(got, torn),
            "FIRST ACT of this run: python3 src/RimMandrake/rimflow/owner_door.py ack --ids %s --by %s --log (it writes "
            "each line above into the Conductor log, word for word, and marks it read). Then act on his words as the "
            "Conductor, within this run's trigger, or leave them for the Conductor window." % (
                ",".join(r["id"] for r in got), unit)]


def prompt(role, mode, trigger, reading, budget, cap, spent, unit, rows=None, reasons=None,
           scope=None, root=None, packets=None):
    """The launch message. Every role is spend-blind (owner 2026-11-16): no message states its budget, cap or spend. Only
    a `token_aware: true` role (Operations; the Conductor, owner 2026-10-31) is told the ACCOUNT's reading; every other
    role is token-blind (owner 2026-10-27): its message carries no runway, week, budget or cap,
    and no order to watch one (review T, F1). Nothing stops a run at its budget mid-run: the real bounds are
    `run_max_s` (wall time) and the after-the-fact accounting (supervise_roles), both the Dispatcher's (F2).
    `scope` (default `mode`; "incident" for an incident-only run) picks `inline_by_mode`: those sections of the
    instructions ride in the message, so the run does not open the file (RIMMANDRAKE_SLIM_OPERATIONS_START_PACKAGE_HALF_IS_UNRELATED)."""
    from steering_numbers import BRIEF_POINTER
    inline, blind_doc = inline_instructions(role, scope or mode, root)
    lines = ["[RimFlow Dispatcher — a program, not a person; role launch %s]" % unit,
             ("You are the RimFlow %s role, run headless by the Dispatcher. Your instructions for this trigger are "
              "the sections of %s below; do what they say, then stop. Do not open that file on this run." % (
                  role["name"], role["instructions"])) if inline else
             "You are the RimFlow %s role, run headless by the Dispatcher. Read %s and do what it says for this "
             "trigger, then stop." % (role["name"], role["instructions"]),
             ("INLINE INSTRUCTIONS UNAVAILABLE (%s): read the file instead." % blind_doc) if blind_doc else "",
             "Trigger: %s %s." % (mode, trigger), BRIEF_POINTER]
    if mode == "alarm" and rows:
        # the alarm rows and the instructions that apply, so the run does not spend turns finding them
        # (OPS_ROLE_SHRINK_RUN_COST; `scope_by_mode` is schedule data)
        lines += ["The alarms this run covers (ops_watch status.json, at launch):"] + list(rows)
    if mode == "alarm" and packets:
        lines += ["Incident packets (gathered from code and ops_watch before launch; Plan and Trigger are yours):"] + list(packets)
    if reasons:
        # a re-run of a rejected stage close: every reason in full (RELENTLESS_ROLE_LAUNCH_HARDEN_CAUSE_BOOK; the
        # trigger above carries at most four, cut to 400 characters)
        lines += ["Your previous run's result was REJECTED for these %d reason(s); fix every one:" % len(reasons)] + [
            "- %s" % r for r in reasons]
    if role.get("scope_by_mode", {}).get(mode):
        lines.append(role["scope_by_mode"][mode])
    if inline:
        lines += ["----- your instructions (from %s) -----" % role["instructions"], inline, "----- end of instructions -----"]
    lines += _door_lines(role, unit)
    if role.get("token_aware") is True:
        lines += ["Account reading: runway %.2f %s, week left %.0f%% %s; ops_watch status at %s." % (
                      reading["runway"], reading["runway_m"], reading["week_left"], reading["week_left_m"],
                      reading["at"]),
                  ("DEGRADED READING: %s. The ops reading is UNMEASURED (runway and week left above are placeholders, not readings): diagnose the watch first (ops_watch status.json, its unit and timer) and report it before any work that relies on the reading." % reading["degraded"]) if reading.get("degraded") else ""]
        # no line on this run's own budget or spend (owner 2026-11-16: "I don't like how you're telling the agent how
        # much it's spent"): the line above is the account's state, the run's own spend stays on its record
    lines = [x for x in lines if x]
    lines.append("You work as seat %s in %s. Never take the bridge, restart the game or deploy." % (
        role["seat"], role["clone"]))
    return "\n".join(lines)


# ---------------------------------------------------------------- decide (pure but for obs)

def session_part(rs, run, tok, res):
    """-> the weighted tokens `run` itself spent, when it resumed another run's session (any run with resume_of). A
    claude result of a resumed session is the whole session so far (detached_helper.own_part, 26 of 26); a transcript
    measure and a spend_watchdog stop already count this launch only: the run keeps the session's total (the earlier
    total plus its own part), so a later resume of the same session is charged its own part only. None = UNMEASURED."""
    if not run.get("resume_of") or run.get("resumed_fresh") or tok is None:    # a fresh start holds its own turns only
        return tok
    import detached_helper as DH
    had = [r.get("session_tokens") if finite(r.get("session_tokens")) else r.get("tokens")
           for r in rs.get("runs") or [] if r is not run and r.get("session") and r.get("session") == run.get("session")]
    had = [x for x in had if finite(x)]
    this_launch = run.get("token_source") == "transcript" or (
        isinstance(res, dict) and (res.get("stopped_by") == "spend_watchdog"
                                  or (tok == 0 and res.get("is_error"))))
    part, run["session_tokens"] = DH.session_part(tok, max(had) if had else None, this_launch)
    return part


def supervise_roles(sch, st, obs, now, act):
    """Every persisted run still `running`, of every role (enabled or not, in the schedule or not), checked on every
    tick BEFORE anything can end the tick early: PAUSE, a blind `claude agents`, a disabled role (review Q 1). A run
    stays `running` (busy, its budget counted) until systemd says its unit is inactive/failed: a stop is re-issued
    every tick until then (review Q 2), and any other unit state ("unknown", a failed query) is UNMEASURED, busy and
    alarmed, never a finish (review Q 3). -> the set of role names with a run in flight."""
    rst = st.setdefault("roles", {})
    by_name = roles_by_name(sch)
    busy = set()
    # cause attaches a busy book refused (owe_cause_attach): asked again each tick. They stay in the state until
    # execute carries one out (settle_cause_owed), so a tick fenced or killed before it runs loses none
    for o in st.get("cause_owed") or []:
        if isinstance(o, dict) and o.get("key"):
            act(do="role_cause_attach", role=o.get("role"), key=o["key"], said=o.get("said"), at_s=o.get("at_s"),
                note=False, why="%s rejection: attach to cause %s (retried: the book was busy)" % (
                    o.get("role") or "role", o["key"]))
    for name, rs in sorted(rst.items()):
        if not isinstance(rs, dict):
            continue
        try:
            _supervise_one(name, rs, dict(ROLE_DEFAULTS, **(by_name.get(name) or {})), obs, now, act, busy)
        except Exception as e:  # noqa: BLE001 - one role's bad run or value never stops the others' supervision (V3)
            busy.add(name)      # unknown: kept busy, never launched over
            act(do="alarm", kind="role:%s:supervise" % name, ticket=(by_name.get(name) or {}).get("ledger_item"),
                note=True, why="role %s supervision raised %s: %s; its runs are kept as running and checked again "
                "next tick" % (name, type(e).__name__, str(e)))
    return busy


def role_shape_error(r):
    """Pure. -> None, or why this roles entry cannot be keyed or ordered: name must be a nonempty string and
    after_role absent/null or a string. Checked before any map or ordering is built, so a JSON list or object there
    is skipped with an alarm instead of raising TypeError through every role (ROLE_LAUNCH_HARDEN_FLOOR_AND_ODD_NAMES)."""
    if not isinstance(r, dict):
        return "entry is a %s, not a mapping" % type(r).__name__
    if not (isinstance(r.get("name"), str) and r["name"].strip()):
        return "name %r is not a nonempty string" % (r.get("name"),)
    if r.get("after_role") is not None and not isinstance(r["after_role"], str):
        return "role %s: after_role %r is not a string" % (r["name"], r["after_role"])
    return None


def _named(r):
    return isinstance(r, dict) and isinstance(r.get("name"), str) and bool(r["name"].strip())


def roles_by_name(sch):
    """{name: role} over the schedule's roles entries that are mappings with a nonempty string name; anything else is
    skipped here (decide_roles alarms it), so one malformed entry cannot raise through the tick (review V, V3; a list
    as a name is unhashable: ROLE_LAUNCH_HARDEN_FLOOR_AND_ODD_NAMES)."""
    return {r["name"]: r for r in sch.get("roles") or [] if _named(r)}


def decide_order(roles):
    """Pure. Roles in decide order: each after the role its after_role names (whole chains, not just one level:
    review night r3), otherwise schedule order. A cycle or a name not in the list ends the chain; an entry with no
    usable name or a non-string after_role is depth 0 (decide_roles skips it with an alarm before it gets here)."""
    by = {r["name"]: r for r in roles if _named(r)}

    def depth(r):
        seen, d = set(), 0
        while _named(r) and isinstance(r.get("after_role"), str) and r["after_role"] in by and r["name"] not in seen:
            seen.add(r.get("name"))
            r, d = by[r["after_role"]], d + 1
        return d
    return sorted(roles, key=depth)


def max_s_of(run, cfg):
    """A run's wall-time bound: its recorded run_max_s, else the role's run_max_s, whichever is
    first a positive number (a None or 0 from an older schedule never reaches a comparison: review V, V3); neither
    raises ValueError, never a default (the role's run_max_s has one home, the control store's step role-caps)."""
    for v in (run.get("run_max_s"), cfg.get("run_max_s")):
        if _num(v) and v > 0:
            return v
    raise ValueError("no run_max_s: neither the run record nor the role row names one (control store step role-caps)")


def _supervise_one(name, rs, cfg, obs, now, act, busy):
    """One role's persisted runs (supervise_roles' body, guarded per role there)."""
    for run in rs.get("runs") or []:
        if run.get("state") != "running":
            continue
        ustate = obs["unit_state"](run["unit"])
        if ustate in ACTIVE and not run.get("scope") and obs.get("scope"):
            # a run recorded before the scope was named at creation (no `marker`): learn claude_bounded's
            # MainPID-named scope while the unit's MainPID still exists (review round R, D)
            run["scope"] = obs["scope"](run["unit"], run.get("seat") or cfg.get("seat"))
        if ustate in TERMINAL:
            ustate = ended(run, ustate, obs)
        if ustate not in TERMINAL:
            busy.add(name)
            if ustate.startswith("unit "):
                act(do="alarm", kind="role:%s:scope" % name, ticket=run.get("item"), note=True,
                    why="%s run %s: %s; kept as running, checked again next tick" % (name, run["unit"], ustate))
            elif ustate not in ACTIVE:
                act(do="alarm", kind="role:%s:unit" % name, ticket=run.get("item"), note=True,
                    why="%s run %s unit state UNMEASURED (%s): kept as running, retried next tick"
                    % (name, run["unit"], ustate))
            max_s = max_s_of(run, cfg)
            if now - run["at"] >= max_s:
                tries = run.get("stop_tries", 0)
                run["stop_tries"] = tries + 1
                act(do="role_stop", role=name, unit=run["unit"], scope=run.get("scope"),
                    unit_gone=ustate.startswith("unit "),     # stop the scope alone: the unit was collected
                    marker=run.get("marker"), force=tries >= 2,     # TERM the run's stray processes, KILL from #3
                    since=run.get("at"),
                    seat=run.get("seat") or cfg.get("seat"), ticket=run.get("item"), note=tries == 0,
                    why="%s run %s still %s after %d s (run_max_s %d): stop #%d" % (
                        name, run["unit"], ustate, now - run["at"], max_s, tries + 1))
                if tries == 0:
                    act(do="alarm", kind="role:%s:overtime" % name, ticket=run.get("item"), note=True,
                        why="%s run %s passed run_max_s %d" % (name, run["unit"], max_s))
                else:
                    act(do="alarm", kind="role:%s:stop_failed" % name, ticket=run.get("item"), note=True,
                        conductor_log=True, raise_first="%s run will not stop: its slot stays held." % name,
                        why="%s run %s still %s after %d stop(s): NOT confirmed stopped, kept as running"
                        % (name, run["unit"], ustate, tries))
            continue
        res = obs["result"](run)
        refusal = sync_refusal(run, res)
        if refusal:
            # its unit ended at its own ./sync (SYNC_FAILED_EXIT): no model ran, so nothing is charged, and the alarm
            # names the refusal; an untracked blocker is parked so the next ./sync passes (boundary
            # design/specs/2026-11-19-role-clone-level/boundary.md a-sync-refused-run-is-charged-nothing-and-told-by-
            # name: 38 runs ended here 2026-11-23/24, each counted at its budget, and nothing repaired the clone)
            pk = (obs.get("park_untracked") or role_clones.park_untracked)(cfg.get("clone")) if cfg.get("clone") \
                else {"state": "none", "why": "the role names no clone"}
            run.update(state="failed", tokens=0, raw_tokens=0, token_unit=TOKEN_UNIT, by="sync_refused",
                       sync_refused=refusal, parked=pk)
            fixed = pk.get("state") == "parked"
            back = []
            if fixed and run.get("slot"):
                # repaired: the slot it used and any slot it covered are due again (a-parked-repair-gives-the-slot-
                # back); an unrepaired refusal gives nothing back, so the same refused launch is not sent again
                dn = rs.setdefault("done", {})
                back = sorted(k for k, v in dn.items() if (k == run["slot"] and v == "launch")
                              or v == "covered by " + run["slot"])
                for k in back:
                    dn.pop(k)
            elif sync_timeout_back(rs, run, refusal, now):
                p = run["consumed"]
                back = [k for k in (p.get("key"), (p.get("covered") or [None])[0]) if k]
            act(do="role_done", role=name, unit=run["unit"], ticket=run.get("item"), note=True,
                why="%s %s run %s never started: its clone's ./sync refused (%s); no model ran, 0 tokens%s" % (
                    name, run.get("mode"), run["unit"], refusal,
                    "; slot(s) due again: %s" % ", ".join(back) if back else ""),
                blind=blind(name, "failed", run.get("mode"), run["unit"]))
            finish_slot_alarms(rs, run)
            act(do="alarm", kind="role:%s:not_running" % name, ticket=run.get("item"), note=True, conductor_log=True,
                raise_first="%s run never started: its clone's ./sync refused%s." % (
                    name, "; the blocking files are parked and the next run syncs" if fixed else
                    "; a git call of it timed out, and the same run is asked again" if back else
                    "; it stays NOT RUNNING until the refusal is repaired"),
                blind=blind(name, "failed", run.get("mode"), run["unit"]),
                why="%s run %s never started: %s; %s" % (
                    name, run["unit"], refusal, pk.get("why") if fixed else "its launch is given back" if back else "nothing repaired it (%s: %s): repair "
                    "the clone %s as the refusal says" % (pk.get("state"), pk.get("why"), cfg.get("clone"))))
            continue
        is_codex = run.get("runner") == "codex" or (isinstance(res, dict) and res.get("runner") == "codex")
        if is_codex:
            run["runner"] = "codex"
            run["codex_usage"] = codex_usage(run, res)
        alias = run.get("model_id") or (mode_model(cfg, run.get("mode")) if cfg.get("model") else None)
        unknown = None

        def weigh(r):
            nonlocal unknown
            try:
                return run_tokens(r, alias)
            except UnknownModel as e:   # weighed as no other model: UNMEASURED, named in the record and the note
                unknown = str(e)
                return None
        tok = weigh(res)
        res_tok = tok
        raw = raw_tokens(res)
        mu = model_usage_of(res)
        if tok is None and not is_codex and obs.get("transcript"):
            tu = obs["transcript"](run)          # no usable result: measure what it spent, never charge the budget
            if tu is not None:
                tok, raw = weigh(transcript_result(tu)), raw_tokens({"usage": tu})
                mu = tu.get("model_usage")
                run["token_source"] = "transcript"
        tok = session_part(rs, run, tok, res)   # a resumed run: its own part of the session
        run["tokens"] = tok                     # weighted_v2 (MODEL_PRICES): what caps and spend read
        run["raw_tokens"] = raw                 # the unweighted sum, for the record only
        run["token_unit"] = TOKEN_UNIT          # a run without it predates the weighting (its tokens are raw)
        if mu and "session_tokens" in run:
            run["session_model_usage"] = mu     # the whole session's fields, never read as this run's own
        elif mu:
            run["model_usage"] = mu             # raw per-model fields: any later unit is recomputed from these
        if unknown and tok is None:
            run["unknown_model"] = unknown
        run["state"] = "failed" if (not isinstance(res, dict) or res.get("is_error") or
                                    (not is_codex and res_tok is None)) else "done"
        fleet_stop_cause = None
        if run["state"] == "failed" and not isinstance(res, dict) and not run.get("stop_tries"):
            fleet_stop_cause = planned_fleet_stop_void(run, now, obs)
            if fleet_stop_cause:
                run["state"] = "void_system"
                run["void_cause"] = fleet_stop_cause
                run["exit_code"] = 143
        res = res if isinstance(res, dict) else {}
        models = sorted(res.get("modelUsage") or {})
        act_reading = act_record_reading(run, res, obs) if run["state"] == "done" else None
        act(do="role_done", role=name, unit=run["unit"], ticket=run.get("item"), note=True,
            why=("%s %s run %s %s: Codex usage %s; recorded separately from Claude budgets" % (
                name, run.get("mode"), run["unit"], run["state"], json.dumps(run["codex_usage"])) if is_codex else
                "%s %s run %s %s%s: %s weighted tokens of a %d budget (raw %s), model %s, %s" % (
                name, run.get("mode"), run["unit"], run["state"],
                " (after %d stop(s))" % run["stop_tries"] if run.get("stop_tries") else "",
                ("%d (from its transcript, no result)" % tok if run.get("token_source") == "transcript" else tok)
                if tok is not None else "UNMEASURED (counted at its budget%s)" % (
                    ": " + run["unknown_model"] if run.get("unknown_model") else ""),
                run.get("budget") or 0, run["raw_tokens"] if run["raw_tokens"] is not None else "?",
                ",".join(models) or "?",
                # an auth failure reports subtype `success` with is_error: "failed ... success" hid it on 10-30
                "%s%s%s" % (res.get("subtype") or "no result",
                            " but is_error (%s)" % (res.get("terminal_reason") or "?") if res.get("is_error") else "",
                            " (%s)" % fleet_stop_cause if fleet_stop_cause else ""))) + (
                "; ACT RECORD: %s" % act_reading if act_reading else ""),
            # a token-blind role reads its ledger item: its note is a FIXED outcome (blind_note), never the result's
            # subtype or text; the journal and Operations' item keep `why` (review dispatcher-full #2)
            blind=blind(name, "completed" if run["state"] == "done" else "failed", run.get("mode"), run["unit"]))
        finish_slot_alarms(rs, run)
        if act_reading and not act_reading.startswith("OK"):
            act(**act_record_alarm(name, run, act_reading))
        daily = cfg.get("daily_token_cap")
        if cfg.get("caps_advisory") is True and daily is not None and spent_today(rs, now) > daily:
            overspend_day(name, rs, run.get("item") or cfg.get("ledger_item"), daily, spent_today(rs, now), 0, now,
                          act, "its run %s just finished" % run["unit"])
        if tok is not None:      # every measured finish (an overrun counts failed ones too): the OVER_RATE denominator
            rs["fin_at"] = [t for t in rs.get("fin_at") or [] if now - t < OVER_WINDOW_S] + [now]
        if tok is not None and tok > (run.get("budget") or 0):
            # advisory caps (owner 2026-11-02): the overrun is the alarm, at once, in the Conductor log too
            loud = {"conductor_log": True, "raise_first": "%s run %s went over its advisory budget: file an item "
                    "and cut its cost now." % (name, run["unit"])} if cfg.get("caps_advisory") is True else {}
            act(do="alarm", kind="role:%s:overbudget" % name, ticket=run.get("item"), note=True,
                why="%s run %s used %d weighted tokens (raw %s), budget %d" % (
                    name, run["unit"], tok, run["raw_tokens"], run.get("budget") or 0), **loud)
            # the day's spend already counts the real tokens, so the daily cap answers one overrun by itself; a
            # role that keeps overrunning has a wrong budget, and only a person can reset that
            over = [t for t in rs.get("over_at") or [] if now - t < OVER_WINDOW_S] + [now]
            rs["over_at"] = over
            if len(over) >= OVER_REPEAT and len(over) >= OVER_RATE * finished_in_window(rs, now):
                act(do="alarm", kind="role:%s:overbudget_repeat" % name, ticket=run.get("item"), note=True,
                    conductor_log=True, blind=blind(name, "overbudget", run.get("mode"), run["unit"]),
                    why="%s ran over budget %d times in 7 days (of %d measured runs): its budget or its scope is "
                    "wrong" % (name, len(over), finished_in_window(rs, now)),
                    raise_first="%s keeps overrunning: re-set its budget or narrow its scope." % name)
        acct = account_death(res) if run["state"] == "failed" and not is_codex else None
        if acct == "cloudflare" and not run.get("tokens") and not run.get("resume_of"):
            acct = None                                  # no work to resume: its slot comes back (auth_failed_back)
        if fleet_stop_cause:
            # RIMMANDRAKE_QUIET_DEAD_SEAT_ALARM_DURING_PLANNED_FLEET_STOP: exit 143 inside a planned fleet stop is
            # void_system, never a role failure (no role:<name>:failed alarm)
            act(do="role_hold", role=name, ticket=run.get("item"), note=True,
                blind=blind(name, "failed", run.get("mode"), run["unit"]),     # a closed-set outcome: true, and no alarm
                why="%s run %s ended with exit 143 inside a planned fleet stop (void_system: %s), not a role failure" % (
                    name, run["unit"], fleet_stop_cause))
        elif acct:
            # the account ended it, not the role: no role:<name>:failed (ROLE_RUNS_BUILD_RESUME_AFTER_ACCOUNT_LOSS)
            rec, why = resume_record(run, res, acct, now, cfg, resume_account(obs))
            old = rs.get("resume") if isinstance(rs.get("resume"), dict) else None
            if rec and old and old.get("of") != rec["of"]:
                # two chains cut off: the run that did more work is kept, the other one's session is named
                keep = rec if (rec.get("tokens") or 0) >= (old.get("tokens") or 0) else old
                gone = old if keep is rec else rec
                act(do="role_hold", role=name, ticket=gone.get("item"), note=True,
                    why="%s resume of %s dropped for %s's (more work): its work stays in session %s" % (
                        name, gone.get("unit"), keep.get("unit"), gone.get("session")))
                rec = keep
                if keep is old:
                    why = "the pending resume of %s did more work and is kept" % old.get("unit")
            if rec:
                rs["resume"] = rec
            act(do="role_hold", role=name, ticket=run.get("item"), note=True,
                blind=blind(name, "failed", run.get("mode"), run["unit"]),     # a closed-set outcome: true, and no alarm
                why="%s run %s ended on the account (%s), not a role failure: %s" % (
                    name, run["unit"], acct, ("resumable: session %s resumes at %s (resume %d of %d)" % (
                        rec["session"], iso(rec["due"]), rec["n"], RESUME_MAX)) if rec else "not resumed, " + why))
        elif run["state"] == "failed":
            text = res.get("result") or run.get("err_tail") or ""
            back = auth_failed_back(rs, run, text, now) if not is_codex else False
            act(do="alarm", kind="role:%s:failed" % name, ticket=run.get("item"), note=True, conductor_log=True,
                raise_first="%s run failed%s." % (name, ": its slot is given back, it reruns once the login works"
                                                  if back else ""),
                # a blind role's item gets the fixed line only: the result text is outside text (a usage-limit
                # message names no token word); the full why goes to Operations' item (dispatcher.route_note)
                blind=blind(name, "failed", run.get("mode"), run["unit"]),
                why="%s run %s ended without a good result (%s)" % (
                    name, run["unit"], ("usage UNMEASURED%s: " % (" (%s)" % run["unknown_model"]
                                                                if run.get("unknown_model") else "")
                                        if res and tok is None else "")
                    + (text or ("no result text" if res else "no result file"))))
        run.pop("consumed", None)                        # read only just above; runs stay in state for 2 days
    rs["runs"] = [r for r in rs.get("runs") or [] if r.get("state") == "running" or now - r["at"] < 2 * 86400]


def account_death(res):
    """Pure. A claude -p result -> the account error that ended it ("usage_limit_reached", "429", ...), or None. Only an
    is_error result whose api_error / api_error_status / short text says the account refused counts; an auth death
    (AUTH_RX) is login_watch's and auth_failed_back's, not this."""
    if not isinstance(res, dict) or not res.get("is_error"):
        return None
    if len(str(res.get("result") or "")) <= AUTH_TEXT_MAX and CLOUDFLARE_RX.search(str(res.get("result") or "")):
        return "cloudflare"                              # before AUTH_RX: its text says "Please run /login" too
    err = str(res.get("api_error") or res.get("api_error_type") or "")     # the CLI of 2026-11 names it api_error_type
    if err in ACCOUNT_ERRORS:
        return err
    if res.get("api_error_status") == 429:
        return "429"
    text = str(res.get("result") or "")
    if res.get("terminal_reason") == "api_error" and len(text) <= AUTH_TEXT_MAX and LIMIT_RX.search(text) \
            and not AUTH_RX.search(text):
        return "limit"
    return None


def limit_reset_at(text, at):
    """-> the epoch the limit message names as its reset (login_watch.limit_reset), or None."""
    try:
        import login_watch as LW
    except ImportError:
        try:
            from rimflow import login_watch as LW
        except ImportError:
            return None
    return LW.limit_reset(text, at)


def act_record_reading(run, res, obs):
    """-> the act record reading of a run that ended done (act_record.check_run), kept on its record, or None when its
    launch owed no record. The Conductor log path comes from the observers (dispatcher: no_handoff.conductor_log)."""
    if not run.get("act_kind"):
        return None
    try:
        path = obs["conductor_log"]() if obs.get("conductor_log") else None
    except Exception as e:  # noqa: BLE001 - unread path: the reading says so
        run["act_record"] = "UNREAD: the Conductor log path did not resolve: %s: %s" % (type(e).__name__, e)
        return run["act_record"]
    run["act_record"] = AR.check_run(run, res.get("result") if isinstance(res, dict) else None, path)
    return run["act_record"]


def act_record_alarm(name, run, reading):
    """The alarm of a FAULT (raised first in the Conductor log: the run reads done, its act does not) or an UNREAD
    reading (a note: the program could not look)."""
    if reading.startswith("FAULT"):
        return dict(do="alarm", kind="role:%s:act_record" % name, ticket=run.get("item"), note=True,
                    conductor_log=True, why="%s run %s ended done but its act record %s" % (name, run["unit"], reading),
                    raise_first="%s run %s: its act record does not hold (%s); read its result and do what it left "
                    "undone." % (name, run["unit"], reading))
    return dict(do="alarm", kind="role:%s:act_record_unread" % name, ticket=run.get("item"), note=True,
                why="%s run %s: the act record was not read: %s" % (name, run["unit"], reading))


def resume_record(run, res, err, now, cfg, account=None):
    """Pure but for the clock it is handed. -> rs["resume"] for a run the account ended after real usage, or (None, why)
    when it is not resumable. The chain count comes from the run (a resumed run carries resume_n)."""
    n = int(run.get("resume_n") or 0)
    if not run.get("tokens") and not run.get("resume_of"):   # a resume that died at once still holds the chain's work
        return None, "it used no tokens, so the next scheduled run starts fresh"
    if not (res.get("session_id") or run.get("session")):
        return None, "no session id on record to resume"
    import failure_class as FC
    worked = bool(run.get("tokens")) and not FC.read(FC.ACCOUNT, err).counts
    if n >= RESUME_MAX and not worked:
        return None, "it was resumed %d times in a row with no work done (RESUME_MAX)" % n
    if err == "cloudflare" and run.get("resume_error") == "cloudflare":
        return None, "it died on a Cloudflare challenge once already and was retried once"
    text = str(res.get("result") or "")
    reset = None if err == "cloudflare" else limit_reset_at(text, now)
    wait = cfg.get("cloudflare_retry_s", CLOUDFLARE_RETRY_S) if err == "cloudflare" else cfg.get("resume_wait_s", RESUME_WAIT_S)
    return {"of": run.get("resume_of") or run["unit"], "unit": run["unit"], "session": res.get("session_id") or
            run.get("session"), "account": account, "mode": run.get("mode"), "budget": run.get("budget"), "slot": run.get("slot"),
            "item": run.get("item") or cfg.get("ledger_item"), "error": err,
            "tokens": run.get("tokens"), "n": 1 if worked else n + 1, "at": now,
            "due": reset if reset is not None else now + wait,
            # the record it owes and what its end check reads (act_record): the first launch's log offset and alarms
            **{k: run[k] for k in ("act_kind", "log_at", "log_at_why", "seen") if run.get(k) is not None}}, None


def resume_account(obs):
    """-> the account the machine runs on now (obs["account"]), or None unread."""
    try:
        return obs["account"]() if obs.get("account") else None
    except Exception:  # noqa: BLE001 - unread: resume_due waits for the reset instead
        return None


def resume_prompt(cfg, rec, unit):
    """The continue message a resumed run gets (its session already holds the original task and its work)."""
    # states no spend or budget (owner 2026-11-16, RIMMANDRAKE_HIDE_SPEND_FROM_BUILDERS_CAP_NAGGED_EVERY_TURN)
    return ("You are %s, resumed. Your run %s was cut off by the account (%s); the account answers again. Continue "
            "exactly where you left off: finish the task this session was given, and end the way that task says a run "
            "ends. Do not start the task over. This is resume %d of at most %d (unit %s)." % (
                cfg.get("name"), rec["unit"], rec["error"], rec["n"], RESUME_MAX, unit))


def resume_due(name, rs, cfg, now, act, busy, gate, account=None, tick_launch=None):
    """decide_roles' resume step for one role. -> True when this tick is spent on the resume (launched, or held so no
    fresh run is launched over the context it would continue), False to decide the role as usual. Due once the reset
    its message named has passed, or at once when the machine now runs on another account than the one that refused
    it; either way the account gate must go. Kept RESUME_TTL_S past its due time, then dropped, said."""
    rec = rs.get("resume")
    if not isinstance(rec, dict) or not rec.get("unit") or not rec.get("session"):
        rs.pop("resume", None)
        return False
    due = float(rec.get("due") or 0)
    if now - max(float(rec.get("at") or 0), due) > RESUME_TTL_S:
        rs.pop("resume", None)
        act(do="role_hold", role=name, ticket=rec.get("item"), note=True,
            why="%s resume of %s dropped: not launchable for %d s past its due time; its work stays in session %s" % (
                name, rec.get("unit"), RESUME_TTL_S, rec.get("session")))
        return False
    if name in busy:
        return True             # one run at a time; the resume goes once the running one ends
    switched = bool(account and rec.get("account") and account != rec["account"])
    if now < due and not switched:
        if rs.get("resume_hold") != [rec["unit"], "due"]:
            rs["resume_hold"] = [rec["unit"], "due"]
            act(do="role_hold", role=name, why="%s holds for the resume of %s at %s (the account's reset): no fresh "
                "run over the work it continues" % (name, rec["unit"], iso(due)))
        return True
    go, pk = gate("role_launch") if gate else (True, {})
    if not go:
        if rs.get("resume_hold") != [rec["unit"], "gate"]:
            rs["resume_hold"] = [rec["unit"], "gate"]
            act(do="role_hold", role=name, why="%s resume of %s held: %s" % (name, rec["unit"], pk.get("why")))
        return True
    unit = "rm-role-%s-%d" % (name.lower(), int(now))
    # built before anything is consumed: a raise here leaves the resume pending (review V, V7)
    kw = dict(do="role_launch", role=name, unit=unit, ticket=rec.get("item"), note=True, mode=rec.get("mode"),
              budget=rec.get("budget") or 0, slot="resume of %s" % rec["unit"], seat=cfg["seat"],
              run_max_s=max_s_of({}, cfg), account=pk.get("account"), resume=rec["session"],
              resume_of=rec.get("of") or rec["unit"], resume_n=rec.get("n") or 1, resume_error=rec.get("error"),
              **{k: rec[k] for k in ("act_kind", "log_at", "log_at_why", "seen") if rec.get(k) is not None},
              why="%s resume %s of %s (cut off by the account: %s, after %s weighted tokens%s), budget %s, unit %s, "
              "session %s" % (name, rec.get("n"), rec["unit"], rec.get("error"), rec.get("tokens"),
                              "; now on another account" if switched and now < due else "", rec.get("budget"), unit,
                              rec["session"]),
              blind=blind(name, "launched", rec.get("mode"), unit), message=resume_prompt(cfg, rec, unit))
    rs.pop("resume_hold", None)
    rs["pending_launch"] = {"unit": unit, "mode": "resume", "resume": rec}
    rs.pop("resume")
    if tick_launch is not None:
        tick_launch[name] = unit
    act(**kw)
    if tick_launch is not None:
        tick_launch.pop(name, None)
    busy.add(name)
    return True


def auth_failed_back(rs, run, text, now):
    """A run killed by a lost login did no work: its slot and alarm mark go back so it runs again
    (10-30: three such runs spent the day's limits). At most AUTH_BACKS_PER_DAY per role, so a login
    that fails only for role runs cannot loop. -> True when given back."""
    if not (len(str(text)) <= AUTH_TEXT_MAX and (AUTH_RX.search(str(text)) or CLOUDFLARE_RX.search(str(text)))):
        return False
    return launch_back(rs, run, "auth_backs", now)


def sync_timeout_back(rs, run, refusal, now):
    """A run whose own ./sync hung on one git call (a fetch) never started, and the next ./sync may pass: its slot, the
    slot it covered and its ask go back (2026-12-25 5:49 PM PST: the 19:30 check and the read of an incident were lost
    to one hung fetch). Bounded per day as auth_failed_back is. -> True when given back."""
    return "timed out after" in str(refusal) and launch_back(rs, run, "sync_backs", now)


def launch_back(rs, run, counter, now):
    """Undo what the launch of `run` consumed, at most AUTH_BACKS_PER_DAY times a day for one `counter`. An ask that
    came after the launch is kept. -> True when given back."""
    used = rs.get(counter) if (rs.get(counter) or {}).get("day") == day_of(now) else {"day": day_of(now), "n": 0}
    p = run.get("consumed")
    if not p or run.get("tokens") or used["n"] >= AUTH_BACKS_PER_DAY or rs.get("pending_launch"):
        return False
    if any(r.get("at", 0) > run["at"] for r in rs.get("runs") or []):    # a later run already moved the marks
        return False
    later = rs.get("run_now")
    rs["pending_launch"] = p
    if not unlaunch(rs, run["unit"]):
        rs.pop("pending_launch", None)
        return False
    if later is not None:
        rs["run_now"] = later
    used["n"] += 1
    rs[counter] = used
    run["tokens"] = 0                                    # it did no work: its budget is not spent either
    return True


# ---- notes for a token-blind role's ledger item (review dispatcher-full #2). A blind item gets ONLY a text built
# here from closed sets: a known role name, a known mode, a dispatcher unit name, and a fixed outcome. Reasons, error
# output, exception text, result subtypes and triggers (alarm keys, ledger event text) are outside text that can
# carry an account id or a figure in words no token list knows: they go to the journal and Operations' item only.
# The closed sets and the renderer live in contracts.blind_core (stdlib only; the 2-minute tick imports it), with a
# pydantic twin contracts.blind.BlindNote (BLINDVIEW_BUILD_CLOSED_TYPE_LEAKPROOF). These names stay for callers.
_SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SRC not in sys.path:
    sys.path.append(_SRC)
from contracts import blind_core as _BC  # noqa: E402

def blind(role, outcome, mode=None, unit=None):
    """An action's blind-note fields (dispatcher.route_note renders them with blind_note)."""
    return {"role": role, "outcome": outcome, "mode": mode, "unit": unit}


def blind_note(b):
    """Pure. -> the fixed text for a blind item, or None when ANY field is outside its closed set (the note then goes
    to Operations' item, never to the blind one). "dispatcher: Conductor quick run: completed" (the unit name is
    never in the text: its digits are a payload a blind page must not carry). contracts.blind_core.note_text."""
    return _BC.note_text(b)


def ended(run, ustate, obs):
    """The unit is inactive/failed. -> ustate (terminal) only when the run's termination is POSITIVELY established,
    else a "unit ..." reason it is still busy (review dispatcher-full #1). claude lives in claude_bounded's scope,
    outside the unit (its shell traps TERM), so the unit ending is not claude ending:
      - the scope, named at creation (role_scope: claude-seat-<seat>-<unit>.scope, persisted with the run before
        systemd-run), must be inactive/failed too; and
      - no process may still carry the run's RM_ROLE_UNIT=<unit> marker (procs_of: claude and every child inherit
        it), which also covers a clone whose claude_bounded.sh predates CLAUDE_SCOPE_UNIT and named the scope by
        PID. The scan UNMEASURED is busy, never a finish.
    A reboot settles the second point with no scan: no process outlives the boot it started on (`boot`, recorded at the
    launch). The scan cannot: after a reboot systemd --user, (sd-pam) and ssh-agent are younger than the run and
    unreadable, so it is blind for good. The boot id decides, never the boot time: a WSL clock that jumps moves btime.
    A run recorded before markers existed has only its scope; with no scope resolved it is never retired by the
    clock any more (the old run_max_s "UNCONFIRMED" retirement let a surviving claude overlap the next run)."""
    scope = run.get("scope")
    if not scope:
        return "unit %s, scope never resolved: termination UNCONFIRMED, kept busy (stop claude-seat-%s-* by hand)" \
            % (ustate, run.get("seat") or "?")
    sstate = obs["unit_state"](scope)
    if sstate not in TERMINAL:
        return "unit %s but scope %s %s" % (ustate, scope, sstate)
    boot = obs["boot"]() if run.get("boot") and obs.get("boot") else None
    if boot and boot != run["boot"]:
        return ustate
    if run.get("marker"):
        n = obs["procs"](run["marker"], since=run.get("at")) if obs.get("procs") else None
        n = len(n) if isinstance(n, list) else n
        if n is None:
            return "unit %s, scope %s %s, its process check UNMEASURED" % (ustate, scope, sstate)
        if n:
            return "unit %s, scope %s %s, but %d process(es) marked RM_ROLE_UNIT=%s still run" % (
                ustate, scope, sstate, n, run["marker"])
    return ustate


def after_slots(after_cfg, job, now):
    """Pure. The after_role's slots this scheduled job may follow, newest first: its slots at or before the job's slot
    today, then the previous calendar day's (prev_day) after the job's slot time (24 h back at most). -> slot_key()s
    ("YYYY-MM-DD HH:MM" / "YYYY-MM-DD Wed HH:MM", the done/run keys), empty when it has no slots."""
    mine = slot_epoch(now, job["slot"])
    keys = []
    for day in (now, prev_day(now)):
        for t, _, _ in slots(after_cfg, day):
            e = slot_epoch(day, t)
            if mine - 86400 < e <= mine:
                keys.append((e, slot_key(day, t)))
    return [k for _, k in sorted(keys, reverse=True)]


def after_ready(cfg, rst, busy, job, now, after_cfg=None):
    """`after_role` (Conductor: "each after an Operations run", conductor.md; Producer: after the economy pass): a
    scheduled slot waits until that role's OWN scheduled run for the slot it follows (after_slots: Conductor 08:00 ->
    Operations 07:30 today, 20:00 -> 19:30) finished done, and none of its runs is in flight. An alarm run, or yesterday's run launched
    late, never counts (review round R, B). A parent that is not enabled holds every scheduled slot (review
    dispatcher-full #4). -> None when ready, else why it waits."""
    after = cfg.get("after_role")
    if not after or not job["slot"]:
        return None
    if not (after_cfg or {}).get("enabled"):
        # a disabled parent holds its dependent: a run it finished before it was disabled does not stand in for the
        # checks it no longer makes (review dispatcher-full #4)
        return "%s is not enabled" % after
    if after in busy:
        return "an %s run is still going" % after
    keys = after_slots(after_cfg or {}, job, now)
    if not keys:
        return "%s has no scheduled slots to follow" % after
    ars = rst.get(after) or {}
    for key in keys:
        mine = [r for r in ars.get("runs") or [] if r.get("slot") == key and r.get("mode") != "alarm"]
        if any(r.get("state") == "done" for r in mine):
            return None
        if mine:
            return "the %s %s run ended %s" % (after, key, mine[-1].get("state"))
        how = (ars.get("done") or {}).get(key)
        if how and str(how).startswith("covered by "):
            # an incident run took this slot's place (covered_slot): its own run stands in for the slot's
            cov = [r for r in ars.get("runs") or [] if r.get("slot") == str(how)[len("covered by "):]]
            if any(r.get("state") == "done" for r in cov):
                return None
            return "the %s %s slot was covered by a run that %s" % (
                after, key, ("ended " + str(cov[-1].get("state"))) if cov else "is not on record")
        if how:
            return "the %s %s slot was not run (%s)" % (after, key, how)
        return "the %s %s run has not run yet" % (after, key)
    return "%s has no scheduled slots to follow" % after


def decide_roles(sch, st, obs, now, act, busy=None, gate=None):
    """Mutates st["roles"]; calls act(**kw) per action. obs needs: ops() -> status dict|None, account() -> label|None,
    unit_state(unit) -> str, result(run) -> dict|None, off(path) -> first line|None. busy = supervise_roles()'s
    answer (run here when the caller did not). gate("role_launch") -> (go, pick) is the dispatcher's account pick
    (account_pick.py), asked last, at the moment of release: a held launch keeps its slot due (it is missed only
    after slot_late_s, like any wait)."""
    if busy is None:
        busy = supervise_roles(sch, st, obs, now, act)
    rst = st.setdefault("roles", {})
    by_name = roles_by_name(sch)
    reading_cache = {}
    tick_launch = {}      # role -> the unit decide is launching now, until its role_launch action is built (V7)

    def reading(model=None):
        # one status.json read per tick: the alarm keys come from the same snapshot the reading judged (review night r3);
        # a role's model reads the lower of the all-models and that model's weekly limit (same snapshot)
        if "r" not in reading_cache:
            reading_cache["s"] = obs["ops"]()
            reading_cache["acct"] = obs["account"]()
            reading_cache["r"] = ops_reading(reading_cache["s"], reading_cache["acct"], now,
                                             sch.get("ops_stale_s", OPS_STALE_S))
        if not model:
            return reading_cache["r"]
        key = ("r", model)
        if key not in reading_cache:
            reading_cache[key] = ops_reading(reading_cache["s"], reading_cache["acct"], now,
                                             sch.get("ops_stale_s", OPS_STALE_S), model=model)
        return reading_cache[key]

    # a role that runs after another is decided after it, so the one it follows is marked/launched first (R, B)
    bad = [r for r in sch.get("roles") or [] if not isinstance(r, dict)]
    if bad:
        act(do="alarm", kind="role:schedule", note=True,
            why="%d roles entr(y/ies) in the schedule are not mappings (%s): skipped; the other roles are decided"
            % (len(bad), ", ".join(type(r).__name__ for r in bad)))
    odd = [role_shape_error(r) for r in sch.get("roles") or [] if isinstance(r, dict) and role_shape_error(r)]
    if odd:
        act(do="alarm", kind="role:schedule:shape", note=True,
            why="%d roles entr(y/ies) in the schedule cannot be keyed or ordered (%s): skipped; the other roles are "
            "decided" % (len(odd), "; ".join(odd)))
    roles = decide_order([r for r in sch.get("roles") or [] if role_shape_error(r) is None])
    def one(role):
        name = role.get("name", "?")
        req = (rst.get(name) or {}).get("run_now") if isinstance(rst.get(name), dict) else None
        if not role.get("enabled") and not req:
            old = rst[name].pop("resume", None) if isinstance(rst.get(name), dict) else None
            if isinstance(old, dict):     # a disabled role resumes nothing later, unannounced
                act(do="role_hold", role=name, ticket=old.get("item"), note=True,
                    why="%s resume of %s dropped: the role is disabled; its work stays in session %s" % (
                        name, old.get("unit"), old.get("session")))
            return
        missing = [k for k in LAUNCH_KEYS if not role.get(k)]
        if missing:
            act(do="alarm", kind="role:" + name, note=True, conductor_log=True, why="role %s is enabled but cannot be launched: no %s in the schedule"
                % (name, ", ".join(missing)))
            return
        cfg = dict(ROLE_DEFAULTS, **role)
        if (req or {}).get("runner"):
            cfg["runner"] = req["runner"]
        if cfg.get("runner") == "codex":
            cfg.update(daily_token_cap=None, token_aware=False)
        if role.get("enabled") and cfg.get("after_role") and not (by_name.get(cfg["after_role"]) or {}).get("enabled"):
            act(do="alarm", kind="role:%s:after" % name, ticket=role["ledger_item"], note=True,
                blind=blind(name, "after_disabled"),
                why="role %s runs only after a %s run, and %s is not enabled: its scheduled checks will not run"
                % (name, cfg["after_role"], cfg["after_role"]))
        rs = rst.setdefault(name, {})
        rs.setdefault("done", {})
        rs.setdefault("runs", [])
        try:
            validate_role(cfg)
            today = slots(cfg, now)
            if cfg.get("after_role"):
                slots(dict(ROLE_DEFAULTS, **(by_name.get(cfg["after_role"]) or {})), now)
        except ValueError as e:
            act(do="alarm", kind="role:%s:schedule" % name, ticket=role["ledger_item"], note=True,
                blind=blind(name, "schedule_unreadable"),
                why="role %s NOT RUN: its schedule entry is unreadable: %s" % (name, e))
            return
        # ---- a run the account cut off after real work goes first, resumed in its own session (account_death)
        if rs.get("resume") and not req and obs["off"](wsl_path(role.get("off_file") or "")) is None \
                and resume_due(name, rs, cfg, now, act, busy, gate, resume_account(obs), tick_launch):
            return
        # ---- what is due now
        due = []
        for i, (hhmm, mode, cap) in enumerate([] if req else today):      # a run-now goes first; slots next tick
            key = slot_key(now, hhmm)
            t = slot_epoch(now, hhmm)
            if key in rs["done"] or now < t:
                continue
            if now - t > cfg["slot_late_s"]:
                rs["done"][key] = "missed"
                act(do="role_hold", role=name, why="%s slot %s missed (tick %d s late > slot_late_s)%s"
                    % (name, hhmm, now - t, ("; it waited: " + rs["waiting"][1]) if (rs.get("waiting") or [None])[0]
                       == key else ""))
                continue
            due.append({"key": key, "slot": hhmm, "first": i == 0, "mode": mode, "cap": cap,
                        "item": role["ledger_item"], "trigger": "slot %s local" % hhmm})
        if role.get("alarm_runs") and not req:
            # alarms_seen holds the OPEN alarms a run already covered (or a cap/off switch passed over). It is
            # pruned to what is open now, so an alarm that clears is eligible again when it re-crosses (review W, W1).
            # Read only from a MEASURED reading with a readable alarms dict: a blind one would prune every key and
            # re-run every open alarm when it reads again (review R, C). No baseline: alarms already open when the
            # role is first enabled run once. One alarm run covers every unseen open alarm, at most one per
            # alarm_run_gap_s.
            open_items = alarm_reading((reading_cache["s"] or {}).get("alarms")) if reading()["state"] == "MEASURED" \
                else None
            if open_items is None:
                if not rs.get("alarm_blind"):
                    act(do="role_hold", role=name, why="%s alarm runs held: %s; none launches until both read" % (
                        name, reading()["why"] if reading()["state"] != "MEASURED"
                        else "ops_watch alarms unreadable in status.json"))
                rs["alarm_blind"] = True
            else:
                rs.pop("alarm_blind", None)
                rs["alarms_seen"] = [k for k in rs.get("alarms_seen") or [] if k in open_items]
                if rs.get("slot_alarms"):       # cleared mid-run: its re-crossing is news to the run that held it
                    rs["slot_alarms"]["keys"] = [k for k in rs["slot_alarms"]["keys"] if k in open_items]
                fresh = [k for k in open_items if k not in rs["alarms_seen"]]
                # back under the line, clearing (OPS_ROLE_SHRINK_RUN_COST): no paid run for a reading that recovered;
                # left unseen, so a re-breach (clear_seen back to 0) is due at once and a clear prunes it
                rec = sorted(recovering_keys((reading_cache["s"] or {}).get("alarms")) & set(fresh)) if fresh else []
                if rec:
                    fresh = [k for k in fresh if k not in rec]
                    if rs.get("alarm_recover_hold") != rec:      # journal each recovering set once
                        act(do="role_hold", role=name, why="%s alarm run for %s waits: its reading is already back "
                            "under the line (ops_watch clear_seen >= 1); it clears after its clear passes, a "
                            "re-breach makes it due" % (name, ", ".join(rec)))
                    rs["alarm_recover_hold"] = rec
                else:
                    rs.pop("alarm_recover_hold", None)
                # a repeat alarm a program answers (RIMMANDRAKE_QUIET_OPS_REPEATS_AGING_COUNTS_AS_NEWS, owner's card
                # 2026-11-19): its banded program route reads in band, so the runbook line is noted on its item once
                # and no run is bought; left unseen, so the tick its reading leaves the band launches the run
                prog = program_answered(reading_cache["s"]) if fresh else {}
                pa = sorted(k for k in fresh if k in prog)
                if pa:
                    fresh = [k for k in fresh if k not in prog]
                    for k in pa:
                        if k not in (rs.get("program_noted") or []):
                            act(do="role_hold", role=name, note=True, ticket=prog[k][0] or role["ledger_item"],
                                why="%s alarm %s: program answer, no run: %s" % (name, k, prog[k][1]))
                rs["program_noted"] = sorted(k for k in set(rs.get("program_noted") or []) | set(pa) if k in open_items)
                if not rs["program_noted"]:
                    rs.pop("program_noted")
                alarm_items = {k: row.get("item") for k, _aid, row in _open_alarms(
                    reading_cache["s"]["alarms"])} if fresh else {}
                holds = alarm_switch_holds(alarm_items.get(k) for k in fresh) if fresh else {}
                for item, why in holds.items():
                    act(do="role_hold", role=name, ticket=item, note=True, switch_wait=True, why=why)
                fresh = [k for k in fresh if alarm_items.get(k) not in holds]
                # daily limits, held as data in the schedule (review X, X1): at most alarm_runs_per_alarm_per_day runs
                # for one alarm key and alarm_runs_per_day alarm runs in all, so a flapping alarm cannot make a paid
                # run every cycle. Absent = no limit. Limited keys stay unseen: they wait for tomorrow (or clearing).
                ad = rs.get("alarm_day") if (rs.get("alarm_day") or {}).get("day") == day_of(now) else \
                    {"day": day_of(now), "n": 0, "keys": {}}
                per_key, per_day = cfg.get("alarm_runs_per_alarm_per_day"), cfg.get("alarm_runs_per_day")
                if cfg.get("caps_advisory") is True:
                    # no daily COUNT holds a maintenance run (owner 2026-11-02): every new alarm gets its run. The
                    # per-alarm limit stays: the same alarm flapping is not a new reading (the slot checks read it)
                    per_day = None
                if fresh and per_day is not None and ad["n"] >= int(per_day):
                    capped = fresh
                    fresh = []
                elif fresh and per_key is not None:
                    capped = [k for k in fresh if ad["keys"].get(k, 0) >= int(per_key)]
                    fresh = [k for k in fresh if k not in capped]
                else:
                    capped = []
                if capped and rs.get("alarm_limit_hold") != [day_of(now)] + capped:     # journal each set once a day
                    rs["alarm_limit_hold"] = [day_of(now)] + capped
                    act(do="role_hold", role=name, why="%s alarm run for %s waits: the daily alarm-run limit is used "
                        "(alarm_runs_per_alarm_per_day %s, alarm_runs_per_day %s); the scheduled running checks read "
                        "it" % (name, ", ".join(capped), per_key, per_day))
                gap = int(cfg["alarm_run_gap_s"])
                last = rs.get("alarm_last_run")
                if fresh and last is not None and now - last < gap:
                    if rs.get("alarm_gap_hold") != fresh:          # journal each waiting set once
                        act(do="role_hold", role=name, why="%s alarm run for %s waits: the last alarm run was %d s "
                            "ago (alarm_run_gap_s %d)" % (name, ", ".join(fresh), now - last, gap))
                    rs["alarm_gap_hold"] = fresh
                elif fresh:
                    rs.pop("alarm_gap_hold", None)
                    # an account alarm has no ledger item (it is Operations' alone, never on a seat queue: review V,
                    # V2): its run notes on the role's own ledger_item; mark() records every key the run covers
                    item = fresh[0].split(ALARM_WORSE_SEP)[0]
                    due.append({"key": "alarm " + fresh[0], "slot": None, "first": False, "mode": "alarm",
                                "cap": cfg.get("run_token_cap"), "seen": fresh,
                                "rows": alarm_rows((reading_cache["s"] or {}).get("alarms"), fresh),
                                "packets": (obs.get("alarm_packets") or alarm_packets)(reading_cache["s"], fresh),
                                "item": role["ledger_item"] if item.startswith(ALARM_KEY_PREFIX) else item,
                                "trigger": "ops_watch alarm " + ", ".join(fresh)})
        rs["done"] = {k: v for k, v in rs["done"].items() if k[:10] >= day_of(now - 2 * 86400)}
        if req:
            if now - float(req.get("at") or 0) > RUN_NOW_TTL_S:
                refuse_now(rs, "expired", now)
                act(do="role_hold", role=name, why="%s run-now by %s (%s) expired: not launchable for %d s (busy or "
                    "held); ask again" % (name, req.get("by"), req.get("why"), RUN_NOW_TTL_S))
                return
            due = [run_now_job(cfg, req, now)]
        if not due:
            return
        job = due[0]                                      # one launch per role per tick
        off = obs["off"](wsl_path(role.get("off_file") or ""))
        if off is not None:
            mark(rs, job, "off")
            refuse_now(rs, "off switch", now, job)
            act(do="role_hold", role=name, why="%s %s skipped: off switch %s (%s)" % (
                name, job["trigger"], role.get("off_file"), off or "no reason given"))
            return
        if name in busy:
            return                                      # one run at a time: wait for the running one
        if cfg.get("window_name") and obs.get("window_live"):
            # a standing window of this role (Conductor: the Remote Control window, conductor.md) writes the findings
            # itself: no headless `claude -p` beside it. Held, not marked: the slot waits (missed after slot_late_s).
            # Unreadable holds too. Journaled once per slot, not every tick.
            live, why = obs["window_live"](cfg["window_name"])
            if live is not False:
                if rs.get("window_hold") != job["key"]:
                    rs["window_hold"] = job["key"]
                    act(do="role_hold", role=name, why="%s %s not launched: %s (%s)" % (
                        name, job["trigger"], "conductor window live" if live else "window UNMEASURED",
                        "%s; the window does the check" % why if live else why))
                return
            rs.pop("window_hold", None)
        wait = after_ready(cfg, rst, busy, job, now, dict(ROLE_DEFAULTS, **(by_name.get(cfg.get("after_role")) or {})))
        if wait:
            if (rs.get("waiting") or [None])[0] != job["key"]:      # journal the wait once, not every tick
                act(do="role_hold", role=name, why="%s %s waits: runs after a finished %s run; %s" % (
                    name, job["trigger"], cfg["after_role"], wait))
            rs["waiting"] = [job["key"], wait]
            return
        rs.pop("waiting", None)
        cv = covered_slot(rs, today, now, cfg.get("cover_window_s", COVER_WINDOW_S)) if (
            job.get("manual") or {}).get("covers_slot") else None
        if cv is not None and job["manual"].get("revisit"):
            # a run that covers a slot IS that slot's run: its model, never a revisit's (job_model), read and launched alike
            job = dict(job, manual={k: v for k, v in job["manual"].items() if k != "revisit"})
        if cv is not None:
            # it covers the next scheduled slot, so it IS that run: that slot's own mode and cap (07:30 is the economy
            # pass), the incidents first, then the slot's full check; never the memory page alone (review g2r2).
            cm, cc = next((m, c) for hh, m, c in today if hh == cv)
            job = dict(job, mode=cm, cap=cc, covers=cv, trigger=(job.get("incident") or {}).get("trigger", job["trigger"]) +
                       "; INCIDENT RUN that also covers the %s slot (%s): do the incidents first, then that slot's full "
                       "check" % (cv, cm))
        r = (obs.get("codex") or codex_reading)() if cfg.get("runner") == "codex" else reading(
            job_model(cfg, job) if cfg.get("model") else None)
        if r["state"] != "MEASURED" and cfg.get("degraded_reading_ok") is True:
            # the role that reports the problem must not be refused by it (owner-authority brief 2026-11-01, Operations
            # slot 07:30 REFUSED 'accounts.system.runway is absent'): launch, say so
            act(do="alarm", kind="role:%s:ops" % name, ticket=job["item"], note=True,
                why="%s %s LAUNCHED on a degraded ops reading: %s" % (name, job["trigger"], r["why"]))
            r = {"state": "MEASURED", "degraded": r["why"], "account": None, "at": "UNREADABLE", "runway": 0.0,
                 "runway_m": "UNMEASURED", "week_left": 0.0, "week_left_m": "UNMEASURED"}
        if r["state"] != "MEASURED":
            refuse_now(rs, "ops reading " + r["state"], now, job)
            act(do="alarm", kind="role:%s:ops" % name, ticket=job["item"], note=True,
                why="%s %s REFUSED: %s" % (name, job["trigger"], r["why"]))
            return
        stop = codex_stop(cfg, r)
        if stop:
            # the request stays pending: it launches once the weekly reset lifts the meter back over the line
            if (rs.get("codex_stop") or [None])[0] != job["key"]:
                act(do="alarm", kind="role:%s:codex_stop" % name, ticket=job["item"], note=True, conductor_log=True,
                    why="%s %s HELD: %s" % (name, job["trigger"], stop))
            rs["codex_stop"] = [job["key"], stop]
            return
        rs.pop("codex_stop", None)
        # advisory (owner 2026-11-02, e7069d65ba): "a token limit for operations must be advisory only. We can't have the
        # system crash because we couldn't afford to watch." No budget or daily cap refuses, delays, skips or shrinks
        # this role's run; overspend raises an immediate alarm instead (overspend_alarm)
        advisory = cfg.get("caps_advisory") is True
        if not job["cap"] and not advisory:
            refuse_now(rs, "no cap", now, job)
            act(do="alarm", kind="role:" + name, note=True, conductor_log=True, why="role %s has no token cap for %s" % (name, job["mode"]))
            return
        budget = int(job["cap"] or 0)
        spent = spent_today(rs, now)
        daily = cfg.get("daily_token_cap")            # 0 is a cap of zero; only absent (None) is no cap
        if advisory:
            if daily is not None and spent + budget > daily:
                overspend_day(name, rs, job.get("item") or cfg.get("ledger_item"), daily, spent, budget, now, act,
                              "%s %s LAUNCHED anyway (caps are advisory)" % (name, job["trigger"]))
            daily = None
        if daily is not None and (job["mode"] == "alarm" or job.get("manual")):
            # an alarm or run-now may spend only what the day's scheduled runs not yet run leave (review U, N3; X, X1)
            # an incident run (covers_slot) IS the next scheduled run when that slot is due within cover_window_s: it
            # reads the same open incidents first, so it takes that slot's share instead of asking the daily cap for a
            # second one (INCIDENTS_FIX_ONE_READER); a slot further off keeps its run and its reserve
            # (OPS_NIGHT_GAP_FILL_COVERED_SLOT)
            cover = covered_slot(rs, today, now, cfg.get("cover_window_s", COVER_WINDOW_S)) if (job.get("manual") or {}).get("covers_slot") else None
            reserve = sum(int(c) for hh, m, c in (today if role.get("enabled") else [])
                          if hh != cover
                          and c and slot_key(now, hh) not in rs["done"]
                          # a run-now does not keep budget for a slot already past its late window (it never runs)
                          and not (job.get("manual") and now - slot_epoch(now, hh) > float(cfg["slot_late_s"])))
            if job.get("manual") and spent + budget + reserve > daily:
                refuse_now(rs, "daily cap", now, job)
                act(do="alarm", kind="role:%s:cap" % name, ticket=job["item"], note=True,
                    why="%s %s REFUSED: daily_token_cap %d, %d used today + %d budget + %d kept for the day's "
                        "scheduled runs" % (name, job["trigger"], daily, spent, budget, reserve))
                return
            if (reserve or job["mode"] == "alarm") and spent + budget + reserve > daily:
                if rs.get("event_reserve_day") != day_of(now):          # journalled once a day; the run waits
                    rs["event_reserve_day"] = day_of(now)
                    act(do="role_hold", role=name, why="%s %s waits: the day's scheduled run(s) still to come keep "
                        "their share of the daily cap; it runs once they leave room" % (name, job["trigger"]))
                return
        if daily is not None and spent + budget > daily:
            mark(rs, job, "daily cap")
            act(do="alarm", kind="role:%s:cap" % name, ticket=job["item"], note=True,
                why="%s %s REFUSED: daily_token_cap %d, %d used today + %d budget" % (
                    name, job["trigger"], daily, spent, budget))
            return
        go, pk = gate("role_launch") if gate and cfg.get("runner", "claude") == "claude" else (True, {})
        if not go:
            if rs.get("account_hold") != job["key"]:     # journal the hold once per job, not every tick
                act(do="role_hold", role=name, why="%s %s held for the account switch: %s" % (
                    name, job["trigger"], pk.get("why")))
            rs["account_hold"] = job["key"]
            return
        rs.pop("account_hold", None)
        unit = "rm-role-%s-%d" % (name.lower(), int(now))
        # built before anything is consumed: a raise here leaves the slot due (review V, V7)
        message = prompt(cfg, job["mode"], job["trigger"], r, budget, job["cap"] or 0, spent, unit,
                         rows=job.get("rows"), reasons=job.get("reasons"),
                         scope=launch_scope(job), packets=job.get("packets"))
        # the record the run owes and the program that reads it at its end (act_record.py; census gaps 3 and 4)
        act_kind = AR.kind_for(name, job["mode"], job["key"])
        if act_kind:
            message += "\n\n" + "\n".join(AR.prompt_lines(act_kind, unit, job.get("seen") or []))
        tick_launch[name] = unit
        # what the launch consumes, so execute can give it back if the launch does not happen (review U, N6)
        rs["pending_launch"] = {"unit": unit, "mode": job["mode"], "key": job["key"],
                                "done": rs["done"].get(job["key"]), "had_done": job["key"] in rs["done"],
                                "alarms_seen": rs.get("alarms_seen"),
                                "alarm_day": json.loads(json.dumps(rs.get("alarm_day"))),
                                "alarm_last_run": rs.get("alarm_last_run")}
        if job.get("manual"):
            cover = covered_slot(rs, today, now, cfg.get("cover_window_s", COVER_WINDOW_S)) if (job["manual"] or {}).get(
                "covers_slot") else None
            if cover is not None:
                ck = slot_key(now, cover)
                rs["pending_launch"]["covered"] = [ck, rs["done"].get(ck), ck in rs["done"]]
                rs["done"][ck] = "covered by " + job["key"]
            rs["pending_launch"]["run_now"] = rs.get("run_now")
            rs["run_now_last"] = dict(rs.pop("run_now"), outcome="launched", unit=unit, decided=now)
        mark(rs, job, "launch")
        if (job.get("slot") or cv is not None) and role.get("alarm_runs") and reading()["state"] == "MEASURED":
            # (a run covering a slot diagnoses that slot's alarms too: unmarked, they would buy another run, g2r3)
            # finish_slot_alarms: what this scheduled run diagnoses, marked when it finishes done
            alarms = (reading_cache["s"] or {}).get("alarms")
            alarm_items = {k: row.get("item") for k, _aid, row in _open_alarms(alarms)}
            # In-band program answers must stay eligible for a run when the reading leaves the band.
            answered = program_answered(reading_cache["s"]) if alarm_items else {}
            holds = alarm_switch_holds(alarm_items.values())
            keys = [k for k, item in alarm_items.items() if item not in holds and k not in answered]
            if keys:
                rs["slot_alarms"] = {"unit": unit, "keys": keys}
        if job["mode"] == "alarm":
            rs["alarm_last_run"] = now        # the gap runs from launched alarm runs only, not from passed-over ones
            ad = rs.get("alarm_day") if (rs.get("alarm_day") or {}).get("day") == day_of(now) else \
                {"day": day_of(now), "n": 0, "keys": {}}
            ad["n"] += 1
            for k in job.get("seen") or []:
                ad["keys"][k] = ad["keys"].get(k, 0) + 1
            rs["alarm_day"] = ad
        # `seen`: every alarm item the run works, kept on its run record (dispatcher.execute -> runs.json)
        seen = [str(k).split(ALARM_WORSE_SEP)[0] for k in job.get("seen") or []] if job["mode"] == "alarm" else []
        act(do="role_launch", role=name, unit=unit, ticket=job["item"], note=True, mode=job["mode"], budget=budget,
            slot=job["key"], seat=role["seat"], run_max_s=max_s_of({}, cfg), account=pk.get("account"),
            **({"seen": seen} if seen else {}),
            why="%s %s, budget %d, %d used today, unit %s, model %s%s" % (
                name, job["trigger"], budget, spent, unit, job_model(cfg, job),
                (", account %s (%s)" % (pk["account"], pk["state"])) if pk.get("account") else ""),
            **({"act_kind": act_kind} if act_kind else {}),
            # the blind item's note: role, mode, unit and a fixed outcome; execute swaps the outcome for the true one
            # (held / failed: review V, V4), never for a reason or an error text (review dispatcher-full #2)
            blind=blind(name, "launched", job["mode"], unit),
            message=message, **({"run_now": job["manual"], "pre_launch": job.get("pre_launch")} if job.get("manual")
                                else {}))
        tick_launch.pop(name, None)
        busy.add(name)            # launched this tick: a role that runs after it waits for it (R, B)

    for role in roles:
        # one role's bad schedule value (or a malformed reading) skips THAT role with an alarm; the other roles are
        # still decided and the supervise actions already built still execute (review round U, N5)
        try:
            one(role)
        except Exception as e:  # noqa: BLE001
            nm = role.get("name", "?") if isinstance(role, dict) else "?"
            unit = tick_launch.pop(nm, None)
            if unit and isinstance(rst.get(nm), dict):
                unlaunch(rst[nm], unit)     # it raised after consuming its slot/alarm: give it back (V7)
            act(do="alarm", kind="role:%s:schedule" % nm, ticket=(role.get("ledger_item") if isinstance(role, dict)
                                                                 else None), note=True,
                why="role %s NOT RUN this tick: deciding it raised %s: %s" % (nm, type(e).__name__, str(e)))


def unlaunch(rs, unit):
    """Give back what decide consumed for the launch of `unit` (slot or alarm mark) when
    the launch did not happen: a failed systemd-run, or execute's off/PAUSE recheck. -> True if rolled back."""
    p = rs.get("pending_launch") or {}
    if p.get("unit") != unit:
        return False
    rs.pop("pending_launch", None)
    if p["mode"] == "resume":                 # a resume that did not launch is pending again, not lost
        rs["resume"] = p["resume"]
        return True
    if p["mode"] == "alarm":
        rs["alarms_seen"] = p["alarms_seen"]
        if p.get("alarm_day") is None:
            rs.pop("alarm_day", None)
        else:
            rs["alarm_day"] = p["alarm_day"]
        if p.get("alarm_last_run") is None:
            rs.pop("alarm_last_run", None)
        else:
            rs["alarm_last_run"] = p["alarm_last_run"]
    elif p["had_done"]:
        rs.setdefault("done", {})[p["key"]] = p["done"]
    else:
        rs.setdefault("done", {}).pop(p["key"], None)
    if p.get("covered"):                      # the slot an incident run covered is due again
        ck, was, had = p["covered"]
        if had:
            rs.setdefault("done", {})[ck] = was
        else:
            rs.setdefault("done", {}).pop(ck, None)
    if p.get("run_now") is not None:          # a run-now that did not launch is asked again, not lost
        rs["run_now"] = p["run_now"]
        rs.pop("run_now_last", None)
    return True


def _open_alarms(alarms):
    """Pure. -> [(key, aid, row)] for every OPEN alarm with a key (alarm_keys' rule)."""
    out = []
    for aid, a in (alarms or {}).items() if isinstance(alarms, dict) else ():
        if not isinstance(a, dict) or a.get("state") != "OPEN":
            continue
        n = a.get("worse_n")
        tail = "%s%d" % (ALARM_WORSE_SEP, n) if isinstance(n, int) and not isinstance(n, bool) and n > 0 else ""
        if a.get("item"):
            out.append((a["item"] + tail, aid, a))
        elif a.get("for") == "Operations":
            out.append((ALARM_KEY_PREFIX + str(aid) + tail, aid, a))
    return out


def alarm_switch_holds(items):
    """-> {ledger item: why} for the alarm items whose own switch is off (`./pipe off <item>`): such an alarm buys no
    run. Switches that could not be read are a wait too, never "no switch". Reads nothing when no alarm names an item."""
    items = sorted(set(i for i in items if i and not i.startswith(ALARM_KEY_PREFIX)))
    if not items:
        return {}
    import control as C
    out = {}
    try:
        c = C.read()
        try:
            for item in items:
                rows = C.blocking(c, ["item:" + item])
                if rows:
                    out[item] = "Launch waits for %s. Lift with `./pipe on %s --why \"...\"`." % (C.describe(rows[0]), item)
        finally:
            c.close()
    except (C.Unreadable, C.sqlite3.Error):
        return {i: "Launch waits: the switches could not be read (`./pipe why %s` names the cause)." % i for i in items}
    return out


def program_answered(status, table=None):
    """Pure but for reading alarm_routes.json. -> {alarm key: (its ledger item or None, note text)} for each OPEN alarm
    whose every alarm row under that key is on a banded program route reading MEASURED inside its band
    (incident.program_answer): the program writes the runbook line and no alarm run is bought. A routing table that
    does not read answers nothing, so every alarm keeps its run (never a quiet answer on a blind table)."""
    if not isinstance(status, dict):
        return {}
    try:
        import incident as IN
        table = table or IN.load_table()
    except Exception:  # noqa: BLE001 - no table read: no program answers
        return {}
    pts = status.get("points") if isinstance(status.get("points"), dict) else {}
    out, agent = {}, set()
    for k, aid, a in _open_alarms(status.get("alarms")):
        metric = str(aid).split(":", 1)[1] if ":" in str(aid) else str(aid)
        rt = IN.route_of(table, metric)
        ans = IN.program_answer(rt, pts.get(metric))
        if not ans or ans[0] != "program":
            agent.add(k)
            continue
        out[k] = (a.get("item"), "%s (%s; an agent run is called once it leaves the band)" % (rt["runbook"], ans[1]))
    return {k: v for k, v in out.items() if k not in agent}


def alarm_keys(alarms):
    """Pure. ops_watch alarms.json -> the keys of its OPEN alarms: the ledger item filed for it, or, for an alarm
    filed for Operations alone (no ledger item: review V, V2), ALARM_KEY_PREFIX + its alarm id."""
    return {k for k, _aid, _a in _open_alarms(alarms)}


def recovering_keys(alarms):
    """Pure. -> the keys of OPEN alarms whose latest reading is already back under the line (ops_watch's clear
    hysteresis: clear_seen >= 1, it clears after clear_passes such readings; a reading over the line resets it to 0).
    OPS_ROLE_SHRINK_RUN_COST: run 1793686300 (486k weighted) paid for queues.artpipe.stalled_min in exactly this window.
    Such a key buys no alarm run while it recovers; it is not marked seen, so a re-breach makes it due again."""
    out = set()
    for k, _aid, a in _open_alarms(alarms):
        n = a.get("clear_seen")
        if isinstance(n, int) and not isinstance(n, bool) and n >= 1:
            out.add(k)
    return out


def alarm_rows(alarms, keys):
    """Pure. -> one line per alarm key in `keys` (aid, title, since, last reading), in key order, so an alarm run
    starts from the rows instead of spending turns finding them in status.json (OPS_ROLE_SHRINK_RUN_COST)."""
    by = {k: (aid, a) for k, aid, a in _open_alarms(alarms)}
    out = []
    for k in keys:
        if k not in by:
            continue
        aid, a = by[k]
        told = a.get("told") if isinstance(a.get("told"), dict) else {}
        out.append("- %s = %s: %s (since %s, reading %s)" % (k, aid, str(a.get("title") or ""),
                                                              a.get("since"), told.get("v")))
    return out


def alarm_packets(status, keys):
    """Gather incident packets for alarm launch briefs; returns [] under isolated selftest without RM_OPS_WATCH_DIR."""
    if (os.environ.get("RM_UNDER_SELFTEST") or os.environ.get("RM_TEST_LIVE_SETTINGS_REPORT")) and not os.environ.get("RM_OPS_WATCH_DIR"):
        return []
    try:
        import incident_packet as IP
        return IP.alarm_packets(status, keys)
    except Exception:  # noqa: BLE001 - packet failure never blocks an alarm launch
        return []


def alarm_reading(alarms):
    """Pure. -> the sorted keys of the OPEN alarms, or None when the alarms are not readable (absent, not a mapping,
    or ops_watch's UNREADABLE marker): None never prunes alarms_seen."""
    if not isinstance(alarms, dict) or "_alarm_state" in alarms:
        return None
    return sorted(alarm_keys(alarms))


def run_now_cap(cfg, mode):
    """The token cap a run-now of `mode` runs under: the cap the same mode's scheduled run has (slots()). None = the
    role has no run of that mode (the request is refused)."""
    if mode == "economy":
        return cfg.get("economy_token_cap")
    if mode == "quick":
        return cfg.get("quick_token_cap") if "quick_token_cap" in cfg else None
    return cfg.get("run_token_cap") if mode == "run" else None


def run_now_request(sch, a, now):
    """A run-now request (role, by, why, mode) -> the record kept in st["roles"][role]["run_now"], which the next tick
    launches through every gate of an alarm run. Raises ValueError naming the bad field."""
    role = next((r for r in sch.get("roles") or [] if isinstance(r, dict) and r.get("name") == a.get("role")), None)
    if role is None:
        raise ValueError("no role %r in the schedule" % (a.get("role"),))
    cfg = dict(ROLE_DEFAULTS, **role)
    mode = a.get("mode") or ("quick" if "quick_token_cap" in cfg else "run")
    if run_now_cap(cfg, mode) is None:    # 0 is a cap; the launch applies it (g2r4)
        raise ValueError("mode %r: %s has no token cap for it" % (mode, role["name"]))
    return {"at": now, "by": a.get("by"), "why": a.get("why"), "mode": mode}


def run_now_job(cfg, req, now):
    """Pure. The due job for a run-now request: no slot (no slot gate, no after_role wait), its
    mode's cap, no pre-launch steps."""
    trigger = "run-now by %s: %s" % (req.get("by"), req.get("why"))
    cap = run_now_cap(cfg, req.get("mode"))
    incident = None
    if req.get("covers_slot") and cfg.get("incident_token_cap") is not None:
        # an incident run reads the memory page and its incidents, not the whole digest, at a smaller budget
        # (design/RimMandrake/operations_metronome_strategy_2026-11-02.md §5, §8 step 2; OPS_MEMORY_VET_THEN_WIRE_AFTER_WATCH).
        # One that covers a scheduled slot IS that run: decide_roles gives it back the full cap and trigger (incident)
        incident = {"cap": cap, "trigger": trigger}
        cap = cfg["incident_token_cap"]
        trigger += ("; INCIDENT RUN for %s: read memory.md (beside digest.md) and these incidents, not the whole "
                    "digest (your instructions, Incident runs)" % (", ".join(map(str, req.get("ids") or [])) or
                                                                    "the open incidents"))
    return {"key": "%s run-now %s" % (day_of(now), iso(req.get("at") or now)),
            "slot": None, "first": False, "mode": req.get("mode") or "run", "cap": cap,
            "item": cfg["ledger_item"], "trigger": trigger, "manual": req, "pre_launch": None, "incident": incident,
            "reasons": list(req.get("reasons") or [])}


COVER_WINDOW_S = 7200


def covered_slot(rs, today, now, window_s=COVER_WINDOW_S):
    """Pure. The slot (as the schedule writes it) an incident run covers: today's first scheduled run still to come,
    and only when it is due within `window_s` (role key cover_window_s); None otherwise. A slot further off keeps its
    run and its share of the daily cap: on 11-01 a 14:16 incident run covered the 19:30 slot and nothing judged for
    ~17 h (OPS_NIGHT_GAP_FILL_COVERED_SLOT)."""
    for hh, m, c in today:
        if c and slot_key(now, hh) not in rs.get("done", {}) and slot_epoch(now, hh) > now:
            return hh if slot_epoch(now, hh) - now <= window_s else None
    return None


def refuse_now(rs, how, now, job=None):
    """A run-now refused (or expired) is consumed, said once: one-shot, never retried by the ticks. A no-op for
    a scheduled job."""
    if job is not None and not job.get("manual"):
        return
    req = rs.pop("run_now", None)
    if req is not None:
        rs["run_now_last"] = dict(req, outcome="refused: " + how, decided=now)


PRE_DONE_EXIT = 79     # a pre-step that did the run's work itself: the unit ends 0 and the model never starts


def codex_usage(run, res):
    """A Codex run's usage: its result line's, else what agent_runner left beside the run's out file (the spend
    envelope, else the streamed events: a unit stopped at run_max_s never prints a result line). Item
    RIMMANDRAKE_READ_CODEX_SPEND_OF_A_KILLED_DESIGNER_RUN; UNMEASURED only when none of the three is readable."""
    u = res.get("codex_usage") if isinstance(res, dict) else None
    if isinstance(u, dict):
        return u
    if not run.get("out"):
        return "UNMEASURED"
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))
    import agent_runner as AR
    return AR.usage_of_files(run["out"] + ".spend.json", run["out"] + ".events.jsonl")


# RELENTLESS_ROLE_LAUNCH_HARDEN_CAUSE_BOOK: the cause-book seam DECIDES only. It returns the action that carries its
# route out (role_cause_attach), which dispatcher.execute performs through cause_attach, so a dry run (and any decision
# collected without --apply) writes no book.
# budget: danger=a busy cause book holds the tick; ends no work: the attachment is kept and tried again
CAUSE_ATTACH_WAIT_S = 5.0     # cause_attach's wait for the book lock (an ops_watch pass holds it across its filing)
CAUSE_OWED_CAP = 50           # attachments kept to retry while the book stays busy (oldest dropped, said)


def cause_book_path():
    utils = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils")
    if utils not in sys.path:
        sys.path.append(utils)
    import ops_watch
    return ops_watch.ops_dir() / "causes.json"


def cause_attach(key, said, at_s, path=None, wait_s=CAUSE_ATTACH_WAIT_S):
    """dispatcher.execute's role_cause_attach: load-attach-save under the book's writer lock (cause_book.locked, which
    ops_watch holds for its whole pass). -> True attached, False no live record any more. Raises cause_book.Busy when
    the lock stayed held past wait_s: nothing was written, and the caller keeps the attachment to retry."""
    import cause_book as CB
    path = path or cause_book_path()
    with CB.locked(path, wait_s=wait_s):
        book = CB.load(path)
        if CB.live(book, key) is None:
            return False
        CB.attach(book, key, "role-stage", said, at_s)
        CB.save(path, book)
    return True


def cause_busy():
    """The exception class cause_attach raises on a busy book (cause_book.Busy), for dispatcher.execute's except."""
    import cause_book as CB
    return CB.Busy


def _owed_entry(a):
    return {k: a.get(k) for k in ("role", "key", "said", "at_s")}


def settle_cause_owed(st, a):
    """A cause attach carried out (attached, or no live record): it leaves the owed list, if it was there."""
    e = _owed_entry(a)
    owed = [o for o in st.get("cause_owed") or [] if isinstance(o, dict) and o != e]
    if owed:
        st["cause_owed"] = owed
    else:
        st.pop("cause_owed", None)


def owe_cause_attach(st, a):
    """A cause attach the busy book refused: kept in the dispatcher state (once), re-emitted by every supervise_roles
    until carried out. -> the dropped entry when the cap pushed one out, else None."""
    owed = [o for o in st.get("cause_owed") or [] if isinstance(o, dict)]
    if _owed_entry(a) in owed:
        return None
    owed.append(_owed_entry(a))
    dropped = owed[0] if len(owed) > CAUSE_OWED_CAP else None
    st["cause_owed"] = owed[-CAUSE_OWED_CAP:]
    return dropped


def mode_model(role, mode):
    """The model alias a run of `mode` gets: the schedule's `model_by_mode[mode]`, else its `model`
    (OPS_ROLE_SHRINK_RUN_COST: Operations triages alarms on sonnet, owner e7069d65ba "cheaper triage model")."""
    return (role.get("model_by_mode") or {}).get(mode) or role["model"]


def job_model(role, job):
    """The model a due job launches on: its run-now request's own `model` when the Dispatcher pinned one (the incident
    clerk's daily deep read: opus, design/specs/2026-11-19-incident-clerk/boundary.md); a run of revisits only,
    `model_by_mode["revisit"]` (owner's card 2026-11-19, "Sonnet for follow-ups only"; a run that covers a slot is
    that slot's run and is no revisit run: decide_roles drops the flag); else mode_model."""
    req = job.get("manual") or job.get("run_now") or {}
    pinned = req.get("model")
    if pinned in MODELS_OK:
        return pinned
    return mode_model(role, "revisit" if req.get("revisit") else job.get("mode"))


def launch_role(role, a):
    """The schedule entry execute launches for action `a`: the entry itself, or a copy carrying the model for this
    run's mode (mode_model); for a run-now, a copy that is enabled for this one launch."""
    selected = (a.get("run_now") or {}).get("runner")
    if selected:
        role = dict(role, runner=selected)
    model = job_model(role, a)
    if model != role["model"]:
        role = dict(role, model=model)
    if a.get("resume"):                       # account_death: the cut-off run's session, continued
        role = dict(role, resume_session=a["resume"], resume_of=a.get("resume_of"))
    if not a.get("run_now"):
        return role
    out = dict(role, enabled=True)
    if a["run_now"].get("escalation_of"):    # an Opus continuation: launch_argv marks it, so it escalates no further
        out["escalation_of"] = a["run_now"]["escalation_of"]
    if a.get("pre_launch"):
        out["pre_launch"] = a["pre_launch"]
    return out


def finish_slot_alarms(rs, run):
    """A scheduled run diagnosed what was open as it launched: no alarm run minutes later to say it twice
    (ALARM_RUN_DEDUPE_SAID_IT_TWICE; 2026-10-31 economy 07:30, alarm run 250 s later). A failed run covers nothing. The
    prune at the next alarm reading still re-arms an alarm that clears and re-crosses."""
    sa = rs.get("slot_alarms")
    if not sa or sa.get("unit") != run["unit"]:
        return
    rs.pop("slot_alarms")
    if run["state"] == "done":
        rs["alarms_seen"] = sorted(set(rs.get("alarms_seen") or []) | set(sa["keys"]))


def mark(rs, job, how):
    if job["mode"] == "alarm":
        seen = job.get("seen") or [job["item"]]
        rs["alarms_seen"] = sorted(set(rs.get("alarms_seen") or []) | set([seen] if isinstance(seen, str) else seen))
    else:
        rs["done"][job["key"]] = how


# ---------------------------------------------------------------- side effects (dispatcher.execute calls these)

def model_id(alias, env=None):
    """The id the environment names for alias (MODEL_VARS: the env, then SETTINGS' `env`), or None when no variable
    names it."""
    env = os.environ if env is None else env
    v = (env.get(MODEL_VARS.get(alias, "")) or "").strip()
    if not v:
        try:
            with open(SETTINGS, encoding="utf-8") as f:
                v = ((json.load(f).get("env") or {}).get(MODEL_VARS.get(alias, "")) or "").strip()
        except (OSError, ValueError, AttributeError):
            v = ""
    return v.replace("[1m]", "") or None


def run_paths(root, unit):
    d = os.path.join(root, "roles")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, unit + ".json"), os.path.join(d, unit + ".err")


def role_scope(seat, unit):
    """The claude_bounded scope a role run gets, named by the launcher (CLAUDE_SCOPE_UNIT), known before
    systemd-run and persisted with the run: claude-seat-<seat>-<unit>.scope (review dispatcher-full #1)."""
    return "claude-seat-%s-%s.scope" % (seat, unit)


def _started_at(proc, n, btime):
    """Epoch a /proc process started (stat field 22 / CLK_TCK + boot time), or None when not readable."""
    try:
        with open(os.path.join(proc, n, "stat"), "rb") as f:
            rest = f.read().rsplit(b")", 1)[1].split()
        return btime + int(rest[19]) / float(os.sysconf("SC_CLK_TCK"))
    except (OSError, IndexError, ValueError):
        return None


def _proc_state(proc, n):
    """-> the /proc state letter of pid n ("Z" a zombie), "gone" when it exited, or None when stat cannot be read."""
    try:
        with open(os.path.join(proc, n, "stat"), "rb") as f:
            return f.read().rsplit(b")", 1)[1].split()[0].decode("ascii", "replace")
    except FileNotFoundError:
        return "gone"
    except (OSError, IndexError):
        return None


def _boot_time(proc):
    try:
        with open(os.path.join(proc, "stat"), "rb") as f:
            for line in f:
                if line.startswith(b"btime "):
                    return int(line.split()[1])
    except (OSError, ValueError):
        pass
    return None


def _older_parent(proc, n, btime, since, started):
    """An older branch below the service manager cannot inherit this run's marker."""
    try:
        while True:
            with open(os.path.join(proc, n, "stat"), "rb") as f:
                parent = f.read().rsplit(b")", 1)[1].split()[1].decode("ascii")
            if not parent.isdigit() or int(parent) <= 1:
                return False            # an orphan can still carry the marker
            with open(os.path.join(proc, parent, "stat"), "rb") as f:
                head, tail = f.read().rsplit(b")", 1)
            comm = head.split(b"(", 1)[1]
            born = btime + int(tail.split()[19]) / float(os.sysconf("SC_CLK_TCK"))
            if not comm or comm in (b"systemd", b"init") or born > started:
                return False            # launcher/adopter or uncertain ancestry (PID reuse: a parent born after it).
                                        # An equal tick is a fork in the same clock tick, not reuse: a Tailscale
                                        # SSH child born with its be-child blinded every scan (measured 2026-12-07)
            if born < since - SINCE_SLACK_S:
                return True
            n, started = parent, born
    except (OSError, IndexError, ValueError):
        return False


SCAN_RETRIES = 3          # re-reads of an unreadable environ before the scan is called blind
SCAN_RETRY_S = 0.05
SINCE_SLACK_S = 5       # clock-tick rounding and boot-time granularity between a run's `at` and its first process


def scan_marked(marker, proc="/proc", uid=None, since=None):
    """-> (pids carrying RM_ROLE_UNIT=<marker>, None) or (the pids it could see, why the scan is blind).
    Blind (review r2 #3): /proc unlistable, or a process whose environ cannot be read and that is not POSITIVELY
    ruled out. Ruled out: it exited mid-scan (entry gone), it is a zombie (its environ is never readable and it runs
    nothing: one `[python3] <defunct>` of this uid made every scan blind, measured 2026-11-19,
    RIMMANDRAKE_SKIP_ZOMBIES_IN_MARKER_SCAN_ONE_DEFUNCT_BLINDS), it belongs to another uid (a run of ours never changes
    uid), or `since` (the run's start, epoch) puts the process or a non-launching ancestor before the run with
    SINCE_SLACK_S to spare. Measured 2026-10-27: this user's systemd,
    (sd-pam) and ssh-agent are same-uid and unreadable (non-dumpable), so without `since` a real scan is blind."""
    want = ("RM_ROLE_UNIT=%s" % marker).encode()
    try:
        names = os.listdir(proc)
    except OSError as e:
        return [], "%s unlistable (%s)" % (proc, type(e).__name__)
    me, out = os.getpid(), []
    uid = os.getuid() if uid is None else uid
    btime = _boot_time(proc) if since is not None else None
    todo = [n for n in names if n.isdigit() and int(n) != me]
    why = {}
    for attempt in range(SCAN_RETRIES + 1):
        if attempt:
            time.sleep(SCAN_RETRY_S)        # a process mid-exec (or just forked) is unreadable for a moment; a
        why = {}                            # non-dumpable one stays so, and only that one makes the scan blind
        again = []
        for n in todo:
            try:
                with open(os.path.join(proc, n, "environ"), "rb") as f:
                    env = f.read()
            except FileNotFoundError:
                continue                    # exited between listdir and open
            except OSError:
                if _proc_state(proc, n) in ("Z", "gone"):
                    continue                # a zombie or exited: carries no live marker (a None state is not ruled out)
                try:
                    owner = os.stat(os.path.join(proc, n)).st_uid
                except FileNotFoundError:
                    continue                # exited
                except OSError:
                    owner = None            # unknown owner: not ruled out
                if owner is not None and owner != uid:
                    continue                # another user's process: never one of our runs
                started = _started_at(proc, n, btime) if btime is not None else None
                if started is not None and started < since - SINCE_SLACK_S:
                    continue                # older than the run: cannot carry its inherited marker
                if started is not None and _older_parent(proc, n, btime, since, started):
                    continue                # a separate branch, e.g. the child of an older SSH daemon
                why[n] = "pid %s (uid %s) environ unreadable" % (n, owner)
                again.append(n)
                continue
            if want in env.split(b"\0"):
                out.append(int(n))
        todo = again
        if not todo:
            break
    blind = why[sorted(why, key=int)[0]] if why else None
    return out, blind


def procs_of(marker, proc="/proc", uid=None, since=None):
    """-> the pids (not ours) carrying RM_ROLE_UNIT=<marker>, or None when the scan is blind (scan_marked): a
    partial scan is never "none" (review r2 #3)."""
    pids, blind = scan_marked(marker, proc, uid, since)
    return None if blind else pids


# budget: danger=the scope ends a run before the Dispatcher's own stop; never reached in the 14 days to 2026-11-24; no record of
# budget: its run
SCOPE_GRACE_S = 600     # the scope's own bound sits this far past run_max_s: the Dispatcher's stop comes first
# budget: danger=a run that ignores SIGTERM holds its slot; its reach leaves no record; no record of its run
SCOPE_STOP_S = 30       # TERM -> KILL escalation of that bound (TimeoutStopSec)


def scope_bound_s(role):
    """The independent wall-time bound (s) of a role run's unit and claude scope: its run_max_s + SCOPE_GRACE_S."""
    return int(max_s_of({}, dict(ROLE_DEFAULTS, **(role or {})))) + SCOPE_GRACE_S


# danger=Linux refuses one argv string over MAX_ARG_STRLEN (131072 bytes): a Designer packet reached 131,339 bytes
# on 2026-11-27 and two launches died `Argument list too long: 'systemd-run'`. A message over this size with no prompt
# file is refused by name (a caller's test path), never put on the command line.
ARGV_PROMPT_MAX = 32768


def prompt_path(out):
    """The run's prompt file, beside its out and err (run_paths): <unit>.prompt.md."""
    return (out[:-len(".json")] if out.endswith(".json") else out) + ".prompt.md"


def launch_argv(role, unit, msg, out, err, claude, session=None, tmpdir=None, prompt_file=None):
    """The transient unit's argv. A role's `pre_launch` (an argv or a list of argvs, run in its clone) runs first inside the same unit,
    its stdout sent to the err file so `out` stays claude's JSON alone; if it exits non-zero, claude never starts
    (the Designer's coverage_judge.py); PRE_DONE_EXIT ends the unit 0 (stage5_program).
    The prompt: with `prompt_file`, the whole message is written there and the unit reads it as its stdin
    (StandardInput=file:), which `claude -p` and agent_runner.py read when no prompt is on argv; the pre-launch and sync
    steps get /dev/null, so none of them takes it (a-long-prompt-rides-stdin-never-argv,
    design/specs/2026-11-27-role-launch-prompt-by-file/boundary.md). Without one (a test's path), a short message stays
    positional and a longer one is refused."""
    bounded = os.path.join(role["clone"], "src", "RimMandrake", "Utils", "claude_bounded.sh")
    path = os.path.dirname(claude) + ":" + os.environ.get("PATH", "/usr/bin:/bin")
    import form_fault as FF     # every launched brief carries the repair line (standing_rulings.md §A fault of form)
    if FF.BRIEF_LINE.strip() not in msg:
        msg = msg.rstrip() + "\n\n" + FF.BRIEF_LINE
    if prompt_file:
        with open(prompt_file, "w", encoding="utf-8") as f:
            f.write(msg)
    elif len(msg.encode("utf-8")) > ARGV_PROMPT_MAX:
        raise ValueError("role %s: a %d-byte message cannot ride the command line (limit %d here, 131072 in the "
                         "kernel): pass prompt_file=" % (role.get("name"), len(msg.encode("utf-8")), ARGV_PROMPT_MAX))
    on_argv = [] if prompt_file else [msg]
    cmd = [bounded, "-p"] + on_argv + ["--model", role["model"], *JT.title_args("ROLE %s %s" % (role["name"], unit))] \
        + EF.effort_args(role["model"], role.get("effort")) + ["--settings", _control_settings(role)] \
        + list(role.get("launch_args") or []) + ["--output-format", "json", "--dangerously-skip-permissions"] \
        + (["--resume", role["resume_session"]] if role.get("resume_session")      # continues that session (resume_due)
           else ["--session-id", session] if session else [])     # its transcript, found when no result is
    selected = role.get("runner", "claude")
    if selected not in ("claude", "codex"):
        raise ValueError("runner must be claude or codex")
    if selected == "codex":
        if role.get("resume_session"):
            raise ValueError("Codex cannot resume a Claude session")
        cmd = ["python3", os.path.join(role["clone"], "src/RimMandrake/Utils/agent_runner.py"),
               "--cwd", role["clone"]] + (["--prompt", msg] if on_argv else []) + ["--result", out + ".last.txt",
               "--events", out + ".events.jsonl", "--spend", out + ".spend.json",
               "--timeout", str(scope_bound_s(role))]
        for key, flag in (("codex_model", "--model"), ("codex_effort", "--effort"), ("codex_sandbox", "--sandbox")):
            value = role.get(key) or os.environ.get(key.upper())
            if value:
                cmd += [flag, value]
    elif role.get("run_budget_usd") is not None:
        # the hard per-run stop, enforced from outside: never --max-budget-usd, which tells the agent its spend every
        # turn (owner 2026-11-16, RIMMANDRAKE_HIDE_SPEND_FROM_BUILDERS_CAP_NAGGED_EVERY_TURN; spend_watchdog.py)
        import spend_watchdog
        cmd = spend_watchdog.wrap(cmd, role["run_budget_usd"], python="python3")
        mine = os.path.join(role["clone"], "src", "RimMandrake", "rimflow", "spend_watchdog.py")
        cmd[1] = mine if os.path.exists(mine) else cmd[1]
    pre = None if role.get("resume_session") else role.get("pre_launch")    # a resume re-screens nothing
    if pre:
        # one argv, or a list of argvs run in order, each only if the one before exited 0
        steps = pre if isinstance(pre, list) and pre and all(isinstance(x, list) for x in pre) else [pre]
        if not all(isinstance(st, list) and st and all(isinstance(x, str) and x for x in st) for st in steps):
            raise ValueError("role %s: pre_launch must be a non-empty argv list or a list of them, got %r"
                             % (role.get("name"), pre))
        # the pre-steps' words are quoted into the script; the claude argv (the message) stays positional, unquoted
        # </dev/null: the unit's stdin is the prompt (prompt_file), and it is claude's alone
        script = " && ".join(" ".join(shlex.quote(x) for x in st) + " 1>&2 </dev/null" for st in steps)
        # a step exiting PRE_DONE_EXIT did the run's work itself (stage5_program): the unit ends 0, the model never starts
        script = '%s; r=$?; [ "$r" -eq 0 ] && exec "$@"; [ "$r" -eq %d ] && exit 0; exit "$r"' % (script, PRE_DONE_EXIT)
        cmd = ["/bin/sh", "-c", script, "role-pre-launch"] + cmd
    own = role_clones.is_role_clone(role["clone"])
    if own:
        # a role's own clone (role_clones.py) is levelled first, so no step and no model runs stale code; a failed
        # sync ends the unit before anything starts (RIMMANDRAKE_MOVE_SEAT_CLONE_WRITERS_INTO_OWN_POOL_CLONES)
        cmd = ["/bin/sh", "-c", './sync 1>&2 </dev/null || exit %d; exec "$@"' % role_clones.SYNC_FAILED_EXIT,
               "role-sync"] + cmd
    bound = scope_bound_s(role)
    return ["--user", "--quiet", "--collect",      # systemd-run's arguments; control.launch_unit names the unit
            "-p", "StandardOutput=file:" + out, "-p", "StandardError=file:" + err,
            *(["-p", "StandardInput=file:" + prompt_file] if prompt_file else []),
            "--working-directory", role["clone"],
            "--setenv", "AGENT_SEAT=" + role["seat"], "--setenv", "RIMFLOW_SEAT=" + role["seat"],
            # the scope's name, chosen here and persisted with the run, and the marker every process of the run
            # inherits: the two things supervise checks before a run counts as ended (review dispatcher-full #1)
            "--setenv", "CLAUDE_SCOPE_UNIT=" + role_scope(role["seat"], unit)[:-len(".scope")],
            "--setenv", "RM_ROLE_UNIT=" + unit,
            # the run's model and, for an Opus continuation, whose: `rimflow ops-escalate` stamps both (ops_escalate.py)
            "--setenv", "RM_ROLE_MODEL=" + str(role.get("model") or "")] + (
            ["--setenv", "RM_ROLE_CONTINUATION=" + role["escalation_of"]] if role.get("escalation_of") else []) + [
            # the run's own wall-time bound, independent of the Dispatcher (review r2 #2): claude_bounded sets it on
            # the scope (RuntimeMaxSec, TERM, then KILL after SCOPE_STOP_S), and the unit gets the same bound; so a
            # run is ended even if no tick ever supervises it again (timer off, dry-run root, unreadable state)
            "--setenv", "CLAUDE_SCOPE_RUNTIME_MAX=%d" % bound,
            "--setenv", "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0",
            "-p", "RuntimeMaxSec=%d" % bound, "-p", "TimeoutStopSec=%d" % SCOPE_STOP_S] + (
            # what the run left in its own clone is published from there (role_clones.land), however the unit ended
            ["-p", "ExecStopPost=" + land_argv(role, unit)] if own else []) + [
            "-p", "ExecStopPost=" + wrapup_argv(role, unit),
            "--setenv", "PATH=" + path] + tmp_setenv(tmpdir) + ["--"] + cmd


def land_argv(role, unit):
    """role_clones.py land for a role's own clone, from the launcher's copy, in a unit of its own (stoppost_handoff)."""
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "role_clones.py")
    return stoppost_handoff(unit + "-land", [PINNED_PY, tool, "land", "--clone", role["clone"],
                                             "--seat", role["seat"]])


def wrapup_argv(role, unit):
    """The run's deterministic wrap-up (wrapup.py; AGENT_WRAPUP_ENFORCE_ASKING_NEVER_WORKED): systemd runs it however the
    unit ends. The launcher's own copy, not the run's clone (that one may be gone by then). Handed off to its own unit (stoppost_handoff):
    a walled run's InaccessiblePaths hide the launcher's checkout and the state dir from anything run inside the unit."""
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wrapup.py")
    words = [PINNED_PY, tool, "unit", "--unit", unit, "--seat", role["seat"], "--clone", role["clone"]]
    return stoppost_handoff(unit + "-wrapup", words)


# what the wrap-up and the `rimflow bridge release` it may run read from the unit's environment. An unset one arrives
# as '' (systemd-run -E, measured 2026-11-06): wrapup.scrub_handoff_env drops it (= wrapup.HANDOFF_ENV)
HANDOFF_ENV = ("PATH", "AGENT_SEAT", "RIMFLOW_SEAT", "RIMFLOW_BRIDGE_SEAT", "RM_ROLE_UNIT",
               "RM_WRAPUP_DIR", "RM_WRAPUP_SEAT_CLONES", "RM_UNDER_SELFTEST", "RM_DATA_ROOT")


def stoppost_handoff(name, words):
    """-> an ExecStopPost= value that starts `words` as a transient unit of its own, outside the stopping unit's sandbox.
    RELENTLESS_WRAPUP_FIX_STOPPOST_NAMESPACE (measured 2026-11-04, systemd 259, user manager): a "+" post still sets up a
    mount namespace when the unit has BindPaths= or TemporaryFileSystem= (the wall always binds ~/.claude/projects) and
    fails 'Failed to set up mount namespacing: Operation not supported', 3 of 3; InaccessiblePaths= alone passes. A
    systemd-run --user from inside the namespace reaches the manager and runs. "-": a failed handoff never fails the unit;
    --quiet: nothing on success, so the unit's StandardOutput=file: result is never touched."""
    env = sum((["-E", k] for k in HANDOFF_ENV), [])
    argv = ["/usr/bin/systemd-run", "--user", "--quiet", "--no-block", "--collect", "--unit", name] + env + ["--"] + words
    return "-" + " ".join(shlex.quote(w) for w in argv)


def _control_settings(role):
    """The run's PostToolUse hook: the stop channel of `pipe stop --write-now | --at-easy-spot` (control.py); a
    `slim_start` role's also drop the owner's personal CLAUDE.md and auto-memory (slim_settings)."""
    import control as C
    s = C.claude_settings(clone=role.get("clone"))
    if role.get("slim_start") is True:
        s = json.dumps(dict(json.loads(s), **slim_settings()))
    return s


def tmp_setenv(tmpdir):
    """The run's own TMPDIR/TMP/TEMP (run_tmp.py): its launcher owns that dir and deletes it when the run is over."""
    return sum((["--setenv", "%s=%s" % kv] for kv in run_tmp.env(tmpdir).items()), []) if tmpdir else []


def prepare_clone(role, runner=subprocess.run, level=None):
    """A role clone's readiness, before any run record exists -> {"refused": text or None, "lv": level's result}.
    Never raises on a missing clone: its maker unit is started (role_clones.make_in_background) and the refusal starts
    MAKING: (a planned hold). A stranded clone is refused STRANDED: with its fix line. The dispatcher runs this before
    it records the run, so a beat cut here (a fetch in level: 09:07Z and 09:35Z on 2026-11-21) gives the slot back
    instead of tracking a run that never started (RIMMANDRAKE_TRACE_DESIGNER_ROLE_CLONE_VANISHED_OPERATIONS_FAILS)."""
    if not role_clones.is_role_clone(role.get("clone")):
        return {"refused": None, "lv": None}
    kind, said = role_clones.make_in_background(os.path.basename(os.path.normpath(role["clone"])), runner=runner)
    if kind != "ready":
        return {"refused": said, "lv": None}
    level = level or (role_clones.level if runner is subprocess.run else None)
    lv = level(role["clone"]) if level else None
    if lv and lv.get("state") == "stranded":
        return {"refused": "%s role %s is NOT RUNNING: its clone %s holds %s. To pass, run: %s" % (
            role_clones.STRANDED, role.get("name"), role["clone"], lv.get("why"), lv.get("fix")), "lv": lv}
    return {"refused": None, "lv": lv}


def fresh_for_account(role, msg, root):
    """A role run asked to resume a session: whose account is it? -> (role, msg, "") when the session began on the account
    this run starts on. Else the run starts FRESH: (role without the session, the first run's task after a note, the line
    that says so), or (None, None, why) when the first run's task cannot be read. Claude Code refuses to resume a session
    of another account, and resume_due goes at once exactly when the account changed."""
    import detached_helper as DH
    import stop_resume as SR
    utils = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils")
    if utils not in sys.path:
        sys.path.append(utils)
    import account_route
    sid = role["resume_session"]
    transcript = DH.find_transcript(sid)
    why, _account = account_route.resume_elsewhere(transcript)
    if why is None:
        return role, msg, ""
    line, task = DH.FRESH_LINE % (sid, why), ""
    try:
        with open(prompt_path(run_paths(root, role["resume_of"])[0]), encoding="utf-8") as f:
            task = f.read()
    except (OSError, KeyError, TypeError):
        task = (SR.opening(transcript)[2] if transcript else "") or ""
    if not task.strip():
        return None, None, "%s; NOT launched: the task text of run %s cannot be read" % (line, role.get("resume_of"))
    msg = ("Your earlier run %s was cut off by the account. This is a FRESH session with no memory of it (%s). Its task "
           "follows whole. First read `git status`, `git log --oneline -15` and the notes of the item: do not do again "
           "what that run finished. Then do the rest of the task.\n\n---- the task ----\n%s" % (
               role.get("resume_of"), why, task))
    return dict(role, resume_session=None, pre_launch=None), msg, line


def launch(role, unit, msg, root, claude, runner=subprocess.run, level=None):
    """-> (ok, out, run-record fields). Starts the transient unit and returns at once. ok False only when
    systemd-run itself said no; a raise (a timeout) leaves the caller's run record in place, since the unit may be up.
    The scope is named by the launcher (role_scope), never looked up: the caller recorded it before this call.
    A role clone is levelled first (role_clones.level; a test's fake runner gets none unless it passes `level`): a
    stranded ledger-only commit is landed and the launch goes on; any other is refused `STRANDED:` with its fix line,
    before a unit or a run record exists (RIMMANDRAKE_LAND_STRANDED_ROLE_COMMIT_OPERATIONS_DEAD_FOUR_HOURS)."""
    out, err = run_paths(root, unit)
    prep = role.get("_prepared") or prepare_clone(role, runner=runner, level=level)
    if prep.get("refused"):
        return False, prep["refused"], {}
    lv = prep.get("lv")
    if role.get("runner", "claude") == "codex":
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Utils"))
        import agent_runner
        try:
            agent_runner.quota_gate()
        except agent_runner.Refused as e:
            return False, str(e), {}
    resumed_fresh = ""
    if role.get("resume_session"):
        role, msg, resumed_fresh = fresh_for_account(role, msg, root)
        if role is None:
            return False, resumed_fresh, {}
    session = role.get("resume_session") or str(uuid.uuid4())     # claude -p --resume keeps the session id
    # a real launch owns a TMPDIR (run_tmp.py; TMP_SCRATCH_ENFORCE_MUTANTS_CLEAN_UP); a test's fake runner makes no dir
    tmpdir = run_tmp.prepare(unit) if runner is subprocess.run else None
    import control as C     # the one admission point (control.py)
    r = C.launch_unit(launch_argv(role, unit, msg, out, err, claude, session, tmpdir, prompt_file=prompt_path(out)),
                      {"family": "role", "unit": unit, "role": role.get("name"), "model": role.get("model"),
                       "extra_units": [role_scope(role["seat"], unit)]},
                      runner=runner, clone=role.get("clone"), capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)  # budget: danger=a hung launch holds the Dispatcher's tick; longest=1.3s (admission to start of 1057 runs, control.db)
    text = ((r.stdout or "") + (r.stderr or "")).strip()
    if getattr(r, "refused", False):
        return False, "REFUSED by control: %s" % r.why, {}
    if r.returncode:
        return False, "systemd-run exit %d: %s" % (r.returncode, text), {}
    scope = role_scope(role["seat"], unit)
    said = "" if not lv or lv.get("state") in ("level", None) else (
        "; its clone's stranded ledger commit(s) landed: %s" % ", ".join(lv.get("landed") or []) if lv["state"] == "landed"
        else "; its clone could not be checked for stranded commits (%s: %s), the unit's ./sync decides" % (
            lv["state"], lv.get("why")))
    if resumed_fresh:
        said += "; " + resumed_fresh
    return True, "unit %s started (scope %s)%s" % (unit, scope, said), {
        **({"resumed_fresh": resumed_fresh} if resumed_fresh else {}),
        "out": out, "err": err, "scope": scope, "marker": unit,
        "runner": role.get("runner", "claude"),
        "model_id": (role.get("codex_model") or os.environ.get("CODEX_MODEL") or "config")
        if role.get("runner") == "codex" else model_id(role["model"]) or (
            role["model"] if str(role["model"]).startswith("claude-") else None), "session": session}


def scope_of(unit, seat, runner=subprocess.run):
    """claude_bounded's scope for the unit (claude-seat-<seat>-<unit MainPID>.scope), or None when not knowable now."""
    try:
        r = runner(["systemctl", "--user", "show", "-p", "MainPID", "--value", unit], capture_output=True, text=True,
                   timeout=30, stdin=subprocess.DEVNULL)
        main_pid = (r.stdout or "").strip() if not r.returncode else ""
    except Exception:  # noqa: BLE001
        main_pid = ""
    return ("claude-seat-%s-%s.scope" % (seat, main_pid)) if main_pid.isdigit() and main_pid != "0" else None


def unit_state(unit, runner=subprocess.run):
    """ActiveState; "not-found" when systemd CONFIRMS it has no such unit; "unknown" when systemctl fails, times out
    or says nothing (supervise_roles keeps it busy). A failed show is absence only on positive evidence: its stderr
    says the unit is not found / not loaded, or a second query reads LoadState=not-found. Anything else (a bus error,
    a timeout, an invalid name) stays "unknown" (ROLE_UNITSTATE_FIX_GHOST_RUNS_NEVER_LEAVE: a collected unit read
    "unknown" and its run was kept busy and re-stopped forever)."""
    try:
        r = runner(["systemctl", "--user", "show", "-p", "ActiveState", "--value", unit], capture_output=True,
                   text=True, timeout=30, stdin=subprocess.DEVNULL)
        state = (r.stdout or "").strip() if not r.returncode else ""
        if state:
            return state
        if r.returncode and NOT_FOUND_RX.search(r.stderr or ""):
            return "not-found"
    except Exception:  # noqa: BLE001
        return "unknown"
    return "not-found" if load_state(unit, runner) == "not-found" else "unknown"


def load_state(unit, runner=subprocess.run):
    """LoadState ("loaded", "not-found", ...), or None when the query fails, times out or says nothing."""
    try:
        r = runner(["systemctl", "--user", "show", "-p", "LoadState", "--value", unit], capture_output=True,
                   text=True, timeout=30, stdin=subprocess.DEVNULL)
        return ((r.stdout or "").strip() or None) if not r.returncode else None
    except Exception:  # noqa: BLE001
        return None


# RIMMANDRAKE_QUIET_DEAD_SEAT_ALARM_DURING_PLANNED_FLEET_STOP: account_actuator logs fleet-stop after armed_call
# returns (arm + fleet-stop + disarm), so killed Claude processes exit 143 a few seconds before the log timestamp
# (measured 2026-12-08: rm-role-operations-1796735008 exited 143 at 13:05:12.9Z, fleet-stop logged at 13:05:15Z).
# budget: danger=a run killed by fleet-stop before the act finishes logging would alarm as an unknown failure; evidence=2026-12-08 rm-role-operations-1796735008 exited 143 2.1s before fleet-stop logged; longest=600s (account_actuator.run timeout)
FLEET_STOP_LEAD_S = 600


def _plan_dir(plan_dir=None):
    """Directory holding account_plan's switching_plan/log.jsonl; None under selftest unless explicitly pointed."""
    if plan_dir:
        return plan_dir
    env = os.environ.get("RM_SWITCH_PLAN_DIR")
    if env:
        return env
    if os.environ.get("RM_UNDER_SELFTEST"):
        return None
    return "/mnt/d/ClaudeWork/rimmandrake/switching_plan"


def _iso_epoch(s):
    if isinstance(s, (int, float)):
        return float(s)
    try:
        return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp() if s else None
    except ValueError:
        return None


def _act_ok(mapping, key):
    v = mapping.get(key) if isinstance(mapping, dict) else None
    return isinstance(v, list) and bool(v) and v[0] == 0


def fleet_stop_windows(plan_dir=None):
    """Parse switching_plan/log.jsonl acted fleet-stop / fleet-start (or switch: `use`, or a landed `route` with no
    fleet-start of its own to answer for) records into stop windows
    [{stop: {at, ts, why, account}, start_ts, end_ts}]. end_ts is None while the fleet-stop is still active.
    Missing or unreadable log returns [] (never suppresses a real alarm)."""
    d = _plan_dir(plan_dir)
    if not d:
        return []
    path = os.path.join(d, "log.jsonl")
    windows = []
    cur = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for ln in f:
                if not any(k in ln for k in ('"fleet-stop"', '"fleet-start"', '"use"', '"route"')):
                    continue
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if not isinstance(r, dict) or not r.get("acted") or r.get("dry"):
                    continue
                ts = _iso_epoch(r.get("at"))
                if ts is None:
                    continue
                res = r.get("result") if isinstance(r.get("result"), dict) else {}
                brk = r.get("brake") if isinstance(r.get("brake"), dict) else {}
                is_stop = _act_ok(res, "fleet-stop") or _act_ok(brk, "fleet-stop")
                routed = r.get("do") == "switch" and _act_ok(res, "route") and "fleet-start" not in res
                is_start = _act_ok(res, "fleet-start") or ((routed or _act_ok(res, "use")) and not is_stop)
                if is_stop:
                    info = {"at": r.get("at"), "ts": ts, "why": r.get("why") or "", "account": r.get("live")}
                    if cur is None:
                        cur = {"stop": info, "start_ts": ts, "end_ts": None}
                        windows.append(cur)
                    else:
                        cur["stop"] = info
                elif is_start and cur is not None:
                    cur["end_ts"] = ts
                    cur = None
    except OSError:
        return []
    return windows


def active_fleet_stop(plan_dir=None):
    """-> {at, ts, why, account} when the last acted account_plan fleet act is a successful fleet-stop with no
    following fleet-start (or successful switch), else None."""
    ws = fleet_stop_windows(plan_dir)
    return ws[-1]["stop"] if ws and ws[-1]["end_ts"] is None else None


def fleet_stop_for_end(ended_at, plan_dir=None, lead_s=FLEET_STOP_LEAD_S):
    """-> the matching fleet-stop dict when `ended_at` (epoch) falls inside a planned fleet-stop window
    [start_ts - lead_s, end_ts] (or >= start_ts - lead_s while active), else None."""
    if not isinstance(ended_at, (int, float)):
        return None
    for w in reversed(fleet_stop_windows(plan_dir)):
        if ended_at >= w["start_ts"] - lead_s and (w["end_ts"] is None or ended_at <= w["end_ts"]):
            return w["stop"]
    return None


def parse_exit_code(result):
    """Parse control.py's `<SERVICE_RESULT>/<EXIT_CODE>/<EXIT_STATUS>` string -> int exit code, or None."""
    parts = str(result or "").split("/")
    if len(parts) < 3:
        return None
    exit_kind, status = parts[1].strip().lower(), parts[2].strip()
    if exit_kind == "killed" and status.upper() in ("15", "TERM", "SIGTERM"):
        return 143
    if status.isdigit():
        return int(status)
    return None


def unit_exit(unit):
    """-> {code, at, result} for a finished role unit from control.run_state(unit), or None when unavailable."""
    try:
        import control as C
        rec = C.run_state(unit)
    except Exception:  # noqa: BLE001 - unreadable control store never masks a failure
        return None
    if not isinstance(rec, dict):
        return None
    code = parse_exit_code(rec.get("result"))
    if code is None:
        return None
    return {"code": code, "at": rec.get("ended_at"), "result": rec.get("result")}


def planned_fleet_stop_void(run, now, obs):
    """-> void_system cause string when `run` ended with exit 143 inside a planned account_plan fleet-stop window,
    else None. Missing or unreadable exit/plan data returns None (never masks an unknown failure)."""
    uexit_fn = (obs or {}).get("unit_exit")
    stop_fn = (obs or {}).get("fleet_stop_for")
    if not uexit_fn or not stop_fn:
        return None
    try:
        info = uexit_fn(run["unit"])
    except Exception:  # noqa: BLE001
        return None
    if isinstance(info, int):
        code, ended_at = info, now
    elif isinstance(info, dict):
        code = info.get("code")
        ended_at = info.get("at")
        if ended_at is None:
            ended_at = now
    else:
        return None
    if code != 143:
        return None
    try:
        stop = stop_fn(ended_at)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(stop, dict):
        return None
    return "planned fleet stop (account_plan fleet-stop at %s%s)" % (
        stop.get("at") or "?", ": " + stop["why"] if stop.get("why") else "")


def sync_refusal(run, res):
    """Pure. -> the ./sync refusal that ended a run before any model started, or None. A run with no claude
    result whose stderr begins with seat_sync's `REFUSED:` line: launch_argv's first step is `./sync 1>&2 || exit
    SYNC_FAILED_EXIT`, so a good sync's first line is SYNCED or IN SYNC."""
    if isinstance(res, dict):
        return None
    first = next((ln.strip() for ln in str(run.get("err_tail") or "").splitlines() if ln.strip()), "")
    return first if first.startswith("REFUSED:") else None


def read_result(run):
    try:
        with open(run["out"], encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, KeyError, TypeError):
        try:
            # A failed runner can emit megabytes (test_failed_result_keeps_stderr_excerpt). State and alarms
            # need the first refusal and final diagnostic; the complete log stays in run["err"]. The 8 KiB excerpt
            # is a representation bound, split between the first non-empty line and the tail.
            with open(run.get("err") or "", "rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(0)
                if size <= 8192:
                    excerpt = f.read(8192)
                else:
                    first = b""
                    while not first:
                        chunk = f.readline(4096)
                        if not chunk:
                            break
                        first = chunk.strip()
                    f.seek(-4096, os.SEEK_END)
                    excerpt = first + b"\n[stderr excerpt; full log remains on disk]\n" + f.read(4096)
                run["err_tail"] = excerpt.decode("utf-8", errors="replace")
        except OSError:
            pass
        return None


def _stop_call(runner, argv, timeout):
    """One systemctl call, never raising: -> its line for the stop result."""
    try:
        r = runner(argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except Exception as e:  # noqa: BLE001 - a hung or failing systemctl must not skip the other targets (r2 #1)
        return "%s %s raised %s: %s" % (argv[2], argv[-1], type(e).__name__, str(e)[:80])
    if r.returncode == 0:
        return "%s %s ok" % (argv[2], argv[-1])
    return "%s %s exit %d: %s" % (argv[2], argv[-1], r.returncode,
                                  ((r.stdout or "") + (r.stderr or "")).strip())


def _signal_marked(marker, force, procs, kill, since=None):
    """TERM (KILL when force) every process carrying the run's marker that the scan can see, even when it is partly
    blind (the next tick's ended() still holds the run busy then); never raises. -> its line."""
    blind = None
    try:
        if procs:
            pids = procs(marker, since=since)
        else:
            pids, blind = scan_marked(marker, since=since)
    except Exception as e:  # noqa: BLE001
        return "marker scan raised %s: UNMEASURED" % type(e).__name__
    if pids is None:
        return "marker scan UNMEASURED"
    if blind and not pids:
        return "marker scan UNMEASURED (%s)" % blind
    if not pids:
        return "no process marked %s" % marker
    sig, sent = (signal.SIGKILL if force else signal.SIGTERM), 0
    for pid in pids:
        try:
            kill(pid, sig)
            sent += 1
        except Exception:  # noqa: BLE001 - gone, or not ours: the next tick's scan decides
            pass
    return "%s to %d of %d process(es) marked %s%s" % ("KILL" if force else "TERM", sent, len(pids), marker,
                                                       "; scan partly UNMEASURED (%s)" % blind if blind else "")


def stop(unit, scope, runner=subprocess.run, seat=None, unit_gone=False, marker=None, force=False, procs=None,
         kill=os.kill, since=None):
    """The claude process lives in claude_bounded's scope (role_scope, persisted with the run), outside the unit:
    stopping the unit alone would leave it running. Every target is tried on its own and none can stop the others
    (review r2 #1): a systemctl that raises or hangs (its timeout) is one line of the result, never an exit.
      - force (the third stop on): the marked processes get KILL FIRST (no systemd involved, so a hung systemctl
        cannot hold it back), then `systemctl kill --signal=SIGKILL` the scope (its whole cgroup), then the stops;
      - else: `systemctl stop --no-block` the scope, then the unit (queued, never waited on), then TERM the marked.
    A run recorded before scopes were named and with none resolved: resolve it now from the unit's MainPID. Whether
    the stop took is decided by the next tick (supervise: unit, scope AND marker scan), not here. Never raises."""
    said = []
    if not scope and seat and not unit_gone:
        try:
            scope = scope_of(unit, seat, runner)
        except Exception as e:  # noqa: BLE001
            said.append("scope lookup raised %s" % type(e).__name__)
    names = [n for n in (scope, None if unit_gone else unit) if n]
    if marker and force:
        said.append(_signal_marked(marker, True, procs, kill, since))
    if force and scope:
        said.append(_stop_call(runner, ["systemctl", "--user", "kill", "--signal=SIGKILL", scope], 30))
    for n in names:
        said.append(_stop_call(runner, ["systemctl", "--user", "stop", "--no-block", n], 30))
    if marker and not force:
        said.append(_signal_marked(marker, False, procs, kill, since))
    return "; ".join(said) or "nothing to stop (no scope, unit gone, no marker)"


def off_switch(path):
    """-> None when the file is absent, else its first line ('' when empty)."""
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.readline().strip()
    except OSError:
        return "unreadable"


def read_ops(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return None


def resolve_account():
    """The switcher-registry label of the account this machine's new sessions start on (account_usage)."""
    utils = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")
    if utils not in sys.path:
        sys.path.append(utils)
    try:
        import account_usage as AU
        return AU.new_process_account()
    except Exception:  # noqa: BLE001
        return None

