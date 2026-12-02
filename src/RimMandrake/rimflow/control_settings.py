#!/usr/bin/env python3
"""Typed steering in control.db. Values are introduced only by a named migration."""
import argparse
import ast
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
import difflib
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import control as C  # noqa: E402
import time_budget  # noqa: E402

REPO = Path(C.REPO)
MIGRATION_COMMAND = "python3 src/RimMandrake/rimflow/control_settings.py migrate"
STEPS = {
    "ticket-lane-steering": 1,
    "mod-pipeline-steering": 1,
    "holds-and-pauses": 1,
    "caps-and-limits": 2,
    "slot-allocator": 3,
    "role-schedule": 3,
    "account-plan": 3,
}
SCOPE = "settings"
# budget: danger=a locked store holds a launch decision or a settings read; its reach leaves no record; no record of its run
READ_WAIT_S = 3.0


class SettingUnreadable(C.Unreadable):
    """The store could not supply this setting."""


class SettingMissing(C.Refused):
    """The declaration exists and its migration has yet to write a row."""


@dataclass(frozen=True)
class ValueType:
    kind: str
    bounds: tuple | None = None
    choices: tuple = ()
    item: "ValueType | None" = None
    keys: tuple = ()
    fields: tuple = ()
    required: tuple = ()
    key_type: "ValueType | None" = None

    def __post_init__(self):
        if self.kind not in ("bool", "int", "float", "str", "enum", "scalar", "list", "map"):
            raise ValueError(f"unknown setting type {self.kind!r}")
        if self.kind in ("int", "float", "str", "list") or (self.kind == "map" and self.key_type is not None):
            types = (int, float) if self.kind == "float" else (int,)
            if (not isinstance(self.bounds, tuple) or len(self.bounds) != 2
                    or any(type(n) not in types or (type(n) is float and not math.isfinite(n)) for n in self.bounds)
                    or self.bounds[0] > self.bounds[1]
                    or (self.kind in ("str", "list", "map") and self.bounds[0] < 0)):
                raise ValueError(f"{self.kind} needs finite, ordered bounds")
        elif self.bounds is not None:
            raise ValueError(f"{self.kind} does not take bounds")
        if self.key_type is not None:
            if (self.kind != "map" or self.keys or self.fields or self.required
                    or not isinstance(self.key_type, ValueType) or self.key_type.kind not in ("str", "enum")):
                raise ValueError(f"{self.kind} has invalid key_type")
        for field, words, required in (("choices", self.choices, self.kind == "enum"),
                                       ("keys", self.keys, self.kind == "map" and self.key_type is None)):
            if (bool(words) != required or not isinstance(words, tuple)
                    or any(not isinstance(w, str) or not w.strip() for w in words)
                    or len(set(words)) != len(words)):
                raise ValueError(f"{self.kind} has invalid {field}")
        if self.required:
            if (self.kind != "map" or not isinstance(self.required, tuple)
                    or set(self.required) - set(self.keys) or len(set(self.required)) != len(self.required)):
                raise ValueError(f"{self.kind} has invalid required keys")
        if self.fields:
            if (self.kind != "map" or self.item is not None or not isinstance(self.fields, tuple)
                    or any(not isinstance(pair, tuple) or len(pair) != 2
                           or not isinstance(pair[0], str) or not isinstance(pair[1], ValueType)
                           for pair in self.fields)
                    or tuple(k for k, _ in self.fields) != self.keys):
                raise ValueError(f"{self.kind} has invalid fields")
        elif self.kind == "list":
            if not isinstance(self.item, ValueType) or self.item.kind == "list":
                raise ValueError("list needs a scalar or map item type")
        elif self.kind == "map":
            if not isinstance(self.item, ValueType) or (self.key_type is None and self.item.kind in ("list", "map")):
                raise ValueError("map needs a scalar item type or fields")
        elif self.item is not None:
            raise ValueError(f"{self.kind} does not take an item type")

    def allowed(self):
        if self.kind in ("int", "float"):
            return f"{self.kind} in [{self.bounds[0]}, {self.bounds[1]}]"
        if self.kind in ("str", "list"):
            kind = "str" if self.kind == "str" else f"list of {self.item.allowed()}"
            return f"{kind} of length {self.bounds[0]} to {self.bounds[1]}"
        if self.kind == "map":
            if self.key_type is not None:
                return f"map of {self.key_type.allowed()} -> {self.item.allowed()} (size {self.bounds[0]} to {self.bounds[1]})"
            req = f" (required: {', '.join(self.required)})" if self.required else ""
            if self.fields:
                spec = ", ".join(f"{k}: {vt.allowed()}" for k, vt in self.fields)
                return f"map with typed keys ({spec}){req}"
            return f"map with keys from {', '.join(self.keys)} and values of {self.item.allowed()}{req}"
        if self.kind == "enum":
            return f"enum ({', '.join(self.choices)})"
        if self.kind == "scalar":
            return "bool, int, float, or str"
        return "bool (true or false)"

    def checked(self, value):
        """Return a value of this type, or raise ValueError."""
        if self.kind == "bool" and type(value) is bool:
            return value
        if self.kind == "enum" and isinstance(value, str) and value in self.choices:
            return value
        if self.kind == "int" and type(value) is int and self._in_range(value):
            return value
        if self.kind == "float" and type(value) in (int, float) and math.isfinite(value) and self._in_range(value):
            return float(value)
        if self.kind == "str" and isinstance(value, str) and self._in_range(len(value)):
            return value
        if self.kind == "scalar":
            if type(value) in (bool, int, str):
                return value
            if type(value) is float and math.isfinite(value):
                return value
        if self.kind == "list" and isinstance(value, list) and self._in_range(len(value)):
            return [self.item.checked(item) for item in value]
        if self.kind == "map" and isinstance(value, dict):
            if self.key_type is not None:
                if not self._in_range(len(value)):
                    raise ValueError(self.allowed())
                return {self.key_type.checked(k): self.item.checked(v) for k, v in value.items()}
            if value.keys() <= set(self.keys):
                if self.required and not set(self.required) <= value.keys():
                    raise ValueError(self.allowed())
                if self.fields:
                    by_key = dict(self.fields)
                    return {key: by_key[key].checked(item) for key, item in value.items()}
                return {key: self.item.checked(item) for key, item in value.items()}
        raise ValueError(self.allowed())

    def _in_range(self, number):
        return self.bounds[0] <= number <= self.bounds[1]

    def parse(self, text):
        # Scalar strings and enum words are passed as shell text. Other values use JSON.
        if self.kind in ("str", "enum"):
            return self.checked(text)
        return self.checked(json.loads(text, object_pairs_hook=_unique_keys))


@dataclass(frozen=True)
class Declaration:
    name: str
    value_type: ValueType
    group: int
    danger: str
    evidence: str
    step: str
    source: str
    key: tuple
    rules: tuple = ()


@dataclass(frozen=True)
class Rule:
    name: str
    settings: tuple
    check: object


def registry(entries, rules=None):
    """Validate declaration metadata while the module loads."""
    result = {}
    for d in entries:
        for field in ("name", "danger", "evidence", "step", "source"):
            value = getattr(d, field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{d.name!r}: declaration needs {field}")
        if not isinstance(d.value_type, ValueType):
            raise ValueError(f"{d.name}: declaration needs value_type")
        if d.step not in STEPS:
            raise ValueError(f"{d.name}: unknown migration step {d.step}")
        if type(d.group) is not int or d.group != STEPS[d.step]:
            raise ValueError(f"{d.name}: invalid group for {d.step}")
        if not isinstance(d.key, tuple) or not d.key or any(not isinstance(k, str) or not k for k in d.key):
            raise ValueError(f"{d.name}: declaration needs a source key")
        if (not isinstance(d.rules, tuple) or any(not isinstance(r, str) or not r for r in d.rules)
                or len(set(d.rules)) != len(d.rules)):
            raise ValueError(f"{d.name}: invalid rule names")
        if d.name in result:
            raise ValueError(f"duplicate setting declaration {d.name}")
        result[d.name] = d
    if rules is not None:
        for d in result.values():
            for name in d.rules:
                if name not in rules or d.name not in rules[name].settings:
                    raise ValueError(f"{d.name}: invalid reference to rule {name}")
        for name, rule in rules.items():
            if (rule.name != name or not callable(rule.check) or len(set(rule.settings)) < 2
                    or set(rule.settings) - result.keys()
                    or not any(name in result[s].rules for s in rule.settings)):
                raise ValueError(f"invalid cross-setting rule {name}")
    return result


# Step 1 (ticket-lane-steering) declarations: list_dispatch.json steering settings moved into control.db.
_LANE = "src/RimMandrake/rimflow/list_dispatch.json"
_LANE_STEP = "ticket-lane-steering"
_NARROWED_ROW = ValueType(
    "map",
    keys=("setting", "now", "usual", "reach", "what", "since", "until", "said", "why"),
    fields=(
        ("setting", ValueType("str", bounds=(1, 120))),
        ("now", ValueType("scalar")),
        ("usual", ValueType("scalar")),
        ("reach", ValueType("enum", choices=("machine", "stage", "pipeline"))),
        ("what", ValueType("str", bounds=(1, 400))),
        ("since", ValueType("str", bounds=(0, 64))),
        ("until", ValueType("str", bounds=(0, 300))),
        ("said", ValueType("str", bounds=(0, 1000))),
        ("why", ValueType("str", bounds=(0, 1000))),
    ),
    required=("setting", "now", "usual", "what"),
)
_MOD_PIPE = "src/RimMandrake/rimflow/maturation_dispatch.json"
_MOD_STEP = "mod-pipeline-steering"
RULES = {}
DECLARATIONS = registry((
    Declaration("ticket_lane.enabled", ValueType("bool"), 1,
                "The ticket lane keeps launching after a fleet load hold.",
                "The Conductor switched the lane off at load 50 on 14 cores on 2026-11-23.",
                _LANE_STEP, _LANE, ("enabled",)),
    Declaration("ticket_lane.code_review_pause.on", ValueType("bool"), 1,
                "Fix reviews use account room needed for pipeline repairs.",
                "The owner paused fix reviews until the system account reset on 2026-11-29.",
                _LANE_STEP, _LANE, ("code_review_pause", "on")),
    Declaration("ticket_lane.code_review_pause.reason", ValueType("str", bounds=(0, 2000)), 1,
                "Operators lose the owner's words and reason for the code review pause.",
                "The owner paused fix reviews by card on 2026-11-29 and status pages quote the reason.",
                _LANE_STEP, _LANE, ("code_review_pause", "reason")),
    Declaration("ticket_lane.code_review_pause.since", ValueType("str", bounds=(0, 64)), 1,
                "The Restricted-now section cannot show when the code review pause began.",
                "Restricted-now displays pause start timestamps from list_dispatch settings.",
                _LANE_STEP, _LANE, ("code_review_pause", "since")),
    Declaration("ticket_lane.code_review_pause.until", ValueType("str", bounds=(0, 200)), 1,
                "The Restricted-now section cannot show when the code review pause ends.",
                "The owner's card of 2026-11-29 paused fix reviews until the Wed Dec 2 reset.",
                _LANE_STEP, _LANE, ("code_review_pause", "until")),
    Declaration("ticket_lane.game_work_pause.on", ValueType("bool"), 1,
                "Game tickets use the account room reserved for pipeline cleanup.",
                "A crown-shadow game ticket launched on 2026-11-27 after the owner ordered a throttle.",
                _LANE_STEP, _LANE, ("game_work_pause", "on")),
    Declaration("ticket_lane.game_work_pause.reason", ValueType("str", bounds=(0, 2000)), 1,
                "Operators lose the owner's words and reason for the game work pause.",
                "The owner's orders of 2026-11-27 and 2026-11-29 set the game work pause words.",
                _LANE_STEP, _LANE, ("game_work_pause", "reason")),
    Declaration("ticket_lane.game_work_pause.advancing_mods",
                ValueType("list", bounds=(0, 50), item=ValueType("str", bounds=(1, 64))), 1,
                "Game tickets for non-advancing mods launch while game work is paused.",
                "The owner allowed only Pyrelands and FlowWorks on 2026-11-29 while other mods wait.",
                _LANE_STEP, _LANE, ("game_work_pause", "advancing_mods")),
    Declaration("ticket_lane.game_work_pause.since", ValueType("str", bounds=(0, 64)), 1,
                "The Restricted-now section cannot show when the game work pause began.",
                "Restricted-now displays pause start timestamps from list_dispatch settings.",
                _LANE_STEP, _LANE, ("game_work_pause", "since")),
    Declaration("ticket_lane.max_live", ValueType("int", bounds=(0, 14)), 1,
                "Guaranteed ticket slots crowd out mod work even before the lane considers spare room.",
                "On 2026-11-24 the ticket lane counted toward mod slots and held the GimmeSomeSlack walk.",
                _LANE_STEP, _LANE, ("max_live",)),
    Declaration("ticket_lane.steve_slots", ValueType("int", bounds=(0, 6)), 1,
                "Too many ticket runs on SteveDesktop contend with its two test-lane games and spend the account.",
                "Its documented usual limit was six. The owner held it at two on 2026-11-29 to preserve account room.",
                _LANE_STEP, _LANE, ("hosts", "SteveDesktop", "max_live")),
    Declaration("ticket_lane.load_line", ValueType("float", bounds=(0, 28)), 1,
                "Admitting work into spare slots under heavy load makes timing checks fail.",
                "On 2026-11-29 load 37 to 50 on 14 cores coincided with ENOMEM. The line was lowered from 28 to 14.",
                _LANE_STEP, _LANE, ("load_line",)),
    Declaration("ticket_lane.machine_load_per_core", ValueType("float", bounds=(0, 2)), 1,
                "Launching at high load makes timing checks fail even at the guaranteed slots.",
                "Timing checks failed at load 50 on 14 cores. The owner lowered the gate from two to one per core.",
                _LANE_STEP, _LANE, ("machine_load_per_core",)),
    Declaration("ticket_lane.narrowed", ValueType("list", bounds=(0, 50), item=_NARROWED_ROW), 1,
                "Temporarily lowered settings disappear from the Restricted-now status view.",
                "Restricted-now displays dated narrowings so operators see active limits and restore them.",
                _LANE_STEP, _LANE, ("narrowed",)),
    # Step 2 (mod-pipeline-steering): maturation_dispatch.json on/off, advancing list (synced to queue table), slots.
    Declaration("mod_pipeline.enabled", ValueType("bool"), 1,
                "The Maturation Pipeline tick keeps launching mod runs after an operator disables it.",
                "maturation_dispatch.json enabled is the pipeline-wide on/off switch for mod stage launches.",
                _MOD_STEP, _MOD_PIPE, ("enabled",)),
    Declaration("mod_pipeline.advancing",
                ValueType("list", bounds=(0, 50), item=ValueType("str", bounds=(1, 64))), 1,
                "The advancing mod list had two homes (maturation_dispatch.json and control.db queue table).",
                "census.md measured 7 steering acts in 14 days and an uncreated queue table in the live store.",
                _MOD_STEP, _MOD_PIPE, ("advancing",)),
    Declaration("mod_pipeline.max_live", ValueType("int", bounds=(0, 12)), 1,
                "Too many concurrent mod runs push machine load over its line and cause false timing reds.",
                "At load 50 on 14 cores with 10 runs live on 2026-11-23 timing checks failed; owner tuned max_live 5 times.",
                _MOD_STEP, _MOD_PIPE, ("max_live",)),
    # Step 3 (holds-and-pauses): mod_owner_hold (owner layer one home), host_work_switch, raid_pause, red/quiet on/off.
    Declaration("owner_holds.mods",
                ValueType("list", bounds=(0, 200), item=ValueType(
                    "map",
                    keys=("mod", "date", "said", "design_allowed"),
                    fields=(
                        ("mod", ValueType("str", bounds=(1, 64))),
                        ("date", ValueType("str", bounds=(1, 32))),
                        ("said", ValueType("str", bounds=(1, 4000))),
                        ("design_allowed", ValueType(
                            "map",
                            keys=("said", "date"),
                            fields=(("said", ValueType("str", bounds=(1, 4000))),
                                    ("date", ValueType("str", bounds=(1, 32)))),
                            required=("said", "date"),
                        )),
                    ),
                    required=("mod", "date", "said"),
                )), 1,
                "Owner holds had two homes (mod_owner_hold.json and control.db switches owner layer) that drifted.",
                "On 2026-11-18 a hold took 21 min 27 s to bind because a test pinned the hold file (census.md table 3).",
                "holds-and-pauses", "src/RimMandrake/rimflow/mod_owner_hold.json", ("holds",)),
    Declaration("host_work_switch.switches",
                ValueType("list", bounds=(0, 16), item=ValueType(
                    "map",
                    keys=("host", "mode", "date", "said", "per_ruling", "why"),
                    fields=(
                        ("host", ValueType("enum", choices=("SteveDesktop", "Archmagi"))),
                        ("mode", ValueType("enum", choices=("pipeline",))),
                        ("date", ValueType("str", bounds=(1, 32))),
                        ("said", ValueType("str", bounds=(1, 4000))),
                        ("per_ruling", ValueType("str", bounds=(1, 128))),
                        ("why", ValueType("str", bounds=(1, 4000))),
                    ),
                    required=("host", "mode", "date"),
                )), 1,
                "Mod work gets dispatched to a machine restricted to pipeline work when the switch file lags.",
                "On 2026-11-25 an idle filler started a mod job on SteveDesktop while pipeline-only was ordered.",
                "holds-and-pauses", "src/RimMandrake/rimflow/host_work_switch.json", ("switches",)),
    Declaration("raid_pause.paused", ValueType("bool"), 1,
                "Raid-staging scenes run while raid tools are broken, wasting in-game looks and failing exits.",
                "Owner 2026-11-23 paused raid tests until Bridge 2 holds a raid still.",
                "holds-and-pauses", "src/RimMandrake/rimflow/raid_pause.json", ("paused",)),
    Declaration("raid_pause.since", ValueType("str", bounds=(0, 64)), 1,
                "Restricted-now loses when the raid test pause started.",
                "Restricted-now reports the start date of the 2026-11-23 raid test pause.",
                "holds-and-pauses", "src/RimMandrake/rimflow/raid_pause.json", ("since",)),
    Declaration("raid_pause.why", ValueType("str", bounds=(0, 2000)), 1,
                "Operators lose the owner's words and lift condition for the raid test pause.",
                "Owner 2026-11-23 words explain the pause lifts when Bridge 2 holds a raid still.",
                "holds-and-pauses", "src/RimMandrake/rimflow/raid_pause.json", ("why",)),
    Declaration("raid_pause.allow",
                ValueType("list", bounds=(0, 50), item=ValueType("str", bounds=(1, 128))), 1,
                "Items building raid tools cannot stage raids, or unrelated items slip past the raid pause.",
                "raid_pause.allow names the exact tool-building items permitted to stage raids during the pause.",
                "holds-and-pauses", "src/RimMandrake/rimflow/raid_pause.json", ("allow",)),
    Declaration("raid_pause.allow_why",
                ValueType("map", bounds=(0, 50), key_type=ValueType("str", bounds=(1, 128)),
                          item=ValueType("str", bounds=(0, 2000))), 1,
                "Allow-list exemptions lose their recorded authority and justification.",
                "Each Conductor raid_pause allow records its standing-ruling authority and undo path.",
                "holds-and-pauses", "src/RimMandrake/rimflow/raid_pause.json", ("allow_why",)),
    Declaration("red_dispatch.enabled", ValueType("bool"), 1,
                "Nightly red-fix runs keep launching after an operator switches the red-fix lane off.",
                "red_dispatch.json enabled governs the nightly red-fix side lane.",
                "holds-and-pauses", "src/RimMandrake/rimflow/red_dispatch.json", ("enabled",)),
    Declaration("quiet_scan.enabled", ValueType("bool"), 1,
                "Quiet-file scans keep launching or taking files after an operator switches the scan off.",
                "quiet_scan.json enabled governs the standing quiet-file scan lane.",
                "holds-and-pauses", "src/RimMandrake/rimflow/quiet_scan.json", ("enabled",)),
    # Step 5 (caps-and-limits, group 2): run caps, stage ceiling, runs per visit, bundle sizes and retry bounds.
    Declaration("ticket_lane.load_per_run", ValueType("float", bounds=(0.0, 10.0)), 2,
                "Burst launches before the load average reflects them overload Archmagi and cause timing reds.",
                "Measured 2026-11-24: load 14 with 8 live runs (1.75 each, rounded up to 2).",
                "caps-and-limits", _LANE, ("load_per_run",)),
    Declaration("ticket_lane.load_lag_s", ValueType("int", bounds=(0, 3600)), 2,
                "A short dip admits work before 1-min and 5-min load averages see recent launches.",
                "On 2026-11-24 one dip left 10 lane runs live for 2 slots and load 42.5; 300 s reserves load.",
                "caps-and-limits", _LANE, ("load_lag_s",)),
    Declaration("ticket_lane.bundle_hold_h", ValueType("float", bounds=(0.0, 48.0)), 2,
                "With no hold every ticket starts alone and median bundle stays 1; too long delays small homes.",
                "bundle_replay.py sweep 2026-11-27: 4 h is the shortest hold reaching median bundle size 5.",
                "caps-and-limits", _LANE, ("bundle_hold_h",)),
    Declaration("ticket_lane.bundle_full_n", ValueType("int", bounds=(1, 25)), 2,
                "Too small misses the owner's median-5 bundle goal; too large prevents bundles of 5 from forming.",
                "Owner outcome of 2026-11-27: median of 5 or more tickets per bundle.",
                "caps-and-limits", _LANE, ("bundle_full_n",)),
    Declaration("ticket_lane.max_runs_per_item", ValueType("int", bounds=(1, 10)), 2,
                "Unbounded reruns on one ticket create an automatic churn loop spending the account.",
                "Owner condition 2026-11-14: no automatic loops; retired Relentless churned items on 2026-11-05.",
                "caps-and-limits", _LANE, ("max_runs_per_item",)),
    Declaration("ticket_lane.max_chain_depth", ValueType("int", bounds=(0, 10)), 2,
                "Lane runs filing follow-up items that the lane then launches create an unbounded self-feeding chain.",
                "Coordination plan §Shares caps caused_by ancestor lane-run depth at 2.",
                "caps-and-limits", _LANE, ("max_chain_depth",)),
    Declaration("ticket_lane.chain_take", ValueType("bool"), 2,
                "Tickets stopped at max_chain_depth sit idle for days waiting for a hand judgment.",
                "Measured 2026-11-22 to 29: four tickets waited 26 to 52 h at chain_stop.",
                "caps-and-limits", _LANE, ("chain_take",)),
    Declaration("ticket_lane.max_never_started", ValueType("int", bounds=(1, 10)), 2,
                "A launch that cannot start is resent unchanged on every tick without stopping.",
                "CLAUDE.md fault of form: stop after 2 consecutive never-started launches.",
                "caps-and-limits", _LANE, ("max_never_started",)),
    Declaration("ticket_lane.blind_repair_passes", ValueType("int", bounds=(1, 20)), 2,
                "Too small spends repair runs on transient blind checks; too large holds ready work past alarm line.",
                "Measured 2026-11-26/27: transient blind episodes cleared in 1-2 passes, real ones lasted 3-11.",
                "caps-and-limits", _LANE, ("blind_repair_passes",)),
    Declaration("ticket_lane.max_adopt_check_s", ValueType("int", bounds=(10, 600)), 2,
                "Slow acceptance checks attached to tickets exhaust timer memory and time budgets every 10-15 min.",
                "Measured 2026-11-23: modledger_cutover_accept.py ran >3 min and hit the unit's 2 GB cap.",
                "caps-and-limits", _LANE, ("max_adopt_check_s",)),
    Declaration("ticket_lane.sonnet_cap_usd", ValueType("float", bounds=(1.0, 200.0)), 2,
                "Runaway spend by one Sonnet ticket helper drains the account without an external watchdog cap.",
                "Matches red_dispatch and quiet_scan Sonnet watchdog cap ($50 list USD).",
                "caps-and-limits", _LANE, ("sonnet_cap_usd",)),
    Declaration("ticket_lane.opus_cap_usd", ValueType("float", bounds=(1.0, 500.0)), 2,
                "Runaway spend by one Opus ticket helper drains the account without an external watchdog cap.",
                "Matches red_dispatch Opus watchdog cap ($120 list USD).",
                "caps-and-limits", _LANE, ("opus_cap_usd",)),
    Declaration("ticket_lane.onboard_classes",
                ValueType("map", keys=("pipeline", "machine", "mod", "game"),
                          item=ValueType("enum", choices=("on", "off"))), 2,
                "Onboarding old game tickets consumes account room needed for pipeline repairs before resets.",
                "Owner card 2026-11-26 set game onboarding off while pipeline, machine and mod stay on.",
                "caps-and-limits", _LANE, ("onboard_classes",)),
    Declaration("ticket_lane.block_idle_days", ValueType("int", bounds=(1, 30)), 2,
                "Stale blocks whose needs window opened sit unseen for weeks if never aged to Shape.",
                "Measured 2026-11-24: 30 items blocked >3 days, 18 with open windows up to 21.6 days idle.",
                "caps-and-limits", _LANE, ("block_idle_days",)),
    Declaration("ticket_lane.block_window_min", ValueType("int", bounds=(1, 20)), 2,
                "A single brief window opening triggers unnecessary Shape runs on still-valid blocks.",
                "Requiring 2 openings since last event avoids single-blip Shape churn.",
                "caps-and-limits", _LANE, ("block_window_min",)),
    Declaration("ticket_lane.no_home_shape_per_day", ValueType("int", bounds=(0, 100)), 2,
                "Unbounded Shape runs on testless old tickets drain account room before resets.",
                "Measured 2026-11-26: 44 Shape runs median 535k weighted tokens; 5/day bounds burn to ~2.7M/day.",
                "caps-and-limits", _LANE, ("no_home_shape_per_day",)),
    Declaration("ticket_lane.codex_lane.enabled", ValueType("bool"), 2,
                "Codex lane keeps dispatching tickets when an operator needs to route all work elsewhere.",
                "codex_lane.enabled is the one-switch kill for Codex lane launches.",
                "caps-and-limits", _LANE, ("codex_lane", "enabled")),
    Declaration("ticket_lane.codex_lane.max_live", ValueType("int", bounds=(0, 16)), 2,
                "Too many concurrent Codex builds exhaust the 16-clone pool and push machine load over its line.",
                "Owner card 2026-12-01 burn mode: 6 concurrent builds leaves 10 scratch clones for other writers.",
                "caps-and-limits", _LANE, ("codex_lane", "max_live")),
    Declaration("ticket_lane.codex_lane.max_live_reviews", ValueType("int", bounds=(0, 16)), 2,
                "Too many concurrent Codex reviews push machine load over its line alongside build units.",
                "Owner card 2026-12-01 burn mode: 6 review units beside 6 build units.",
                "caps-and-limits", _LANE, ("codex_lane", "max_live_reviews")),
    Declaration("ticket_lane.codex_lane.max_voids_per_item", ValueType("int", bounds=(1, 10)), 2,
                "Repeated voided Codex launches resend the same system failure on every tick.",
                "CLAUDE.md fault of form: cap voided retries at 2 per ticket before handing back.",
                "caps-and-limits", _LANE, ("codex_lane", "max_voids_per_item")),
    Declaration("mod_pipeline.cap_tokens", ValueType("int", bounds=(1_000_000, 250_000_000)), 2,
                "Runaway unattended builder burn spends an entire account in one run.",
                "Owner 2026-11-12: do not let any burn reach 90M; 37.5M weighted_v2 tokens bounds Opus builds.",
                "caps-and-limits", _MOD_PIPE, ("cap_tokens",)),
    Declaration("mod_pipeline.build_batch_bars", ValueType("int", bounds=(0, 50)), 2,
                "Sending dozens of refused bars to one builder stalls it before finishing any bar.",
                "One Graffiti builder given 33 refused bars spent $7.15 of $8 and stalled; batches of 6 converge.",
                "caps-and-limits", _MOD_PIPE, ("build_batch_bars",)),
    Declaration("mod_pipeline.stage_ceiling_tokens", ValueType("int", bounds=(10_000_000, 1_000_000_000)), 2,
                "A non-converging stage launches capped runs repeatedly until the account is spent.",
                "ExplosiveKnockback spent ~90M overnight on 2026-11-12; FlowWorks converged at 253.8M; ceiling 250M.",
                "caps-and-limits", _MOD_PIPE, ("stage_ceiling_tokens",)),
    Declaration("mod_pipeline.settle_s", ValueType("int", bounds=(0, 1800)), 2,
                "Judging a run before its published files reach the dispatch clone triggers duplicate launches.",
                "Dispatch tick runs every 60 s; 180 s settle waits for published files to reach dispatch.",
                "caps-and-limits", _MOD_PIPE, ("settle_s",)),
    Declaration("mod_pipeline.idle_alarm_min", ValueType("int", bounds=(5, 1440)), 2,
                "An advancing mod owing work sits idle unseen if the alarm threshold is too loose.",
                "maturation_dispatch alarms when an owed mod sits idle past 60 min.",
                "caps-and-limits", _MOD_PIPE, ("idle_alarm_min",)),
    Declaration("mod_pipeline.blind_enabled", ValueType("bool"), 2,
                "Blind challenge judges keep launching when an operator needs Stage 4/5 paused.",
                "blind_enabled gates automatic blind challenge judge launches.",
                "caps-and-limits", _MOD_PIPE, ("blind_enabled",)),
    Declaration("mod_pipeline.blind_cap_tokens", ValueType("int", bounds=(1_000_000, 250_000_000)), 2,
                "A runaway blind judge burns excessive weighted tokens on a single round.",
                "50M weighted_v2 tokens bounds one blind challenge judge run.",
                "caps-and-limits", _MOD_PIPE, ("blind_cap_tokens",)),
    Declaration("mod_pipeline.blind_auto_cycles_per_visit", ValueType("int", bounds=(0, 10)), 2,
                "Multiple automatic blind cycles create a reject-and-retry loop.",
                "Owner card 2026-11-29 ('One round, new tests only') set blind_auto_cycles_per_visit to 1.",
                "caps-and-limits", _MOD_PIPE, ("blind_auto_cycles_per_visit",)),
    Declaration("mod_pipeline.ingame_enabled", ValueType("bool"), 2,
                "Live in-game drivers launch automatically when an operator holds Stage 6.",
                "ingame_enabled gates automatic Stage 6 in-game driver launches.",
                "caps-and-limits", _MOD_PIPE, ("ingame_enabled",)),
    Declaration("mod_pipeline.ingame_cap_tokens", ValueType("int", bounds=(1_000_000, 250_000_000)), 2,
                "A runaway live in-game driver burns excessive tokens while holding a RimWorld game.",
                "75M weighted_v2 tokens matches hand launches (Pyrelands visit 1 spent ~$18, cap $30).",
                "caps-and-limits", _MOD_PIPE, ("ingame_cap_tokens",)),
    Declaration("mod_pipeline.ingame_auto_runs_per_visit", ValueType("int", bounds=(0, 10)), 2,
                "Repeating automatic in-game runs on one visit creates an unattended loop.",
                "Owner condition 2026-11-14: 1 automatic driver per visit before steward/Conductor reads exit.",
                "caps-and-limits", _MOD_PIPE, ("ingame_auto_runs_per_visit",)),
    Declaration("mod_pipeline.ingame_share", ValueType("bool"), 2,
                "Free games sit idle while one game runs 40 visit checks sequentially.",
                "Measured 2026-11-28: ArchSmall sat FREE for 2.5 h during FlowWorks visit 14; share splits checks.",
                "caps-and-limits", _MOD_PIPE, ("ingame_share",)),
    Declaration("mod_pipeline.steward_enabled", ValueType("bool"), 2,
                "Steward runs keep launching when an operator needs autonomy paused.",
                "steward_enabled gates automatic steward hand-step resolution runs.",
                "caps-and-limits", _MOD_PIPE, ("steward_enabled",)),
    Declaration("mod_pipeline.steward_cap_tokens", ValueType("int", bounds=(1_000_000, 250_000_000)), 2,
                "A runaway steward run burns excessive tokens reading a single stage transition.",
                "20M weighted_v2 tokens bounds one Opus steward run.",
                "caps-and-limits", _MOD_PIPE, ("steward_cap_tokens",)),
    Declaration("mod_pipeline.fix_cap_tokens", ValueType("int", bounds=(1_000_000, 250_000_000)), 2,
                "A runaway road-back fixer burns excessive tokens on one steward-filed ticket.",
                "25M weighted_v2 tokens bounds one road-back fixer run.",
                "caps-and-limits", _MOD_PIPE, ("fix_cap_tokens",)),
    Declaration("mod_pipeline.steward_max_per_version", ValueType("int", bounds=(1, 500)), 2,
                "A non-converging steward chain on one mod version spends an account with no end.",
                "12 real steward runs reached Stage 6 exit on ExplosiveKnockback/Pyrelands 2026-11-24; 120 is 10x.",
                "caps-and-limits", _MOD_PIPE, ("steward_max_per_version",)),
    Declaration("mod_pipeline.stalled_min", ValueType("int", bounds=(1, 1440)), 2,
                "A stalled mod waiting on nothing goes unseen without an alarm.",
                "OPS_MATURATION_MOD_STALLED fires after 10 min waiting on nothing.",
                "caps-and-limits", _MOD_PIPE, ("stalled_min",)),
    Declaration("mod_pipeline.stage_hosts", ValueType("bool"), 2,
                "Offline mod stages cannot offload to SteveDesktop when Archmagi is over its load line.",
                "Owner 2026-11-29 released SteveDesktop to take offline mod stages when Archmagi is busy.",
                "caps-and-limits", _MOD_PIPE, ("stage_hosts",)),
    Declaration("red_dispatch.max_live", ValueType("int", bounds=(0, 12)), 2,
                "Too many concurrent nightly red-fix runs crowd out primary pipeline slots and load.",
                "Capped at 2 live detached runs on red-fix items at once.",
                "caps-and-limits", "src/RimMandrake/rimflow/red_dispatch.json", ("max_live",)),
    Declaration("red_dispatch.max_launches_per_night", ValueType("int", bounds=(0, 50)), 2,
                "A broken night with dozens of red alarms floods the account with fixer launches.",
                "Bounded at 6 launches per night (03:00 to 03:00 Pacific).",
                "caps-and-limits", "src/RimMandrake/rimflow/red_dispatch.json", ("max_launches_per_night",)),
    Declaration("red_dispatch.sonnet_cap_usd", ValueType("float", bounds=(1.0, 200.0)), 2,
                "Runaway spend by one Sonnet red-fix helper drains the account.",
                "Matches list_dispatch and quiet_scan Sonnet cap ($50 list USD).",
                "caps-and-limits", "src/RimMandrake/rimflow/red_dispatch.json", ("sonnet_cap_usd",)),
    Declaration("red_dispatch.opus_cap_usd", ValueType("float", bounds=(1.0, 500.0)), 2,
                "Runaway spend by one Opus red-fix helper drains the account.",
                "Matches list_dispatch Opus cap ($120 list USD).",
                "caps-and-limits", "src/RimMandrake/rimflow/red_dispatch.json", ("opus_cap_usd",)),
    Declaration("red_dispatch.detail_lines", ValueType("int", bounds=(10, 500)), 2,
                "Huge test failure outputs bloat red-fix briefs and context costs; too few hide the root cause.",
                "60 detail lines per red test keeps briefs focused while showing the failure traceback.",
                "caps-and-limits", "src/RimMandrake/rimflow/red_dispatch.json", ("detail_lines",)),
    Declaration("quiet_scan.quiet_days", ValueType("int", bounds=(1, 90)), 2,
                "Scanning actively rewritten files creates endless review churn.",
                "Measured 2026-11-19: scan converged at median 0.75 commits/week and failed at 11.3; owner set 7 days.",
                "caps-and-limits", "src/RimMandrake/rimflow/quiet_scan.json", ("quiet_days",)),
    Declaration("quiet_scan.files_per_run", ValueType("int", bounds=(1, 50)), 2,
                "Too many files in one scan run grows context cost quadratically across later files.",
                "Bounded at 4 files per fresh scan run before the next tick starts a clean context.",
                "caps-and-limits", "src/RimMandrake/rimflow/quiet_scan.json", ("files_per_run",)),
    Declaration("quiet_scan.reading_max_age_s", ValueType("int", bounds=(60, 7200)), 2,
                "A stopped mod pipeline reading looks like an idle machine and launches scans into live work.",
                "Mod pipeline ticks every minute (943-1438/day measured 2026-11-18 to 23); 600 s flags stale.",
                "caps-and-limits", "src/RimMandrake/rimflow/quiet_scan.json", ("reading_max_age_s",)),
    Declaration("quiet_scan.system_wait_s", ValueType("int", bounds=(60, 86400)), 2,
                "A failed launch is resent into the same system refusal on every tick.",
                "3600 s wait matches list_dispatch.SYSTEM_WAIT_S after the 2026-11-20 repair-launch storm.",
                "caps-and-limits", "src/RimMandrake/rimflow/quiet_scan.json", ("system_wait_s",)),
    Declaration("quiet_scan.sonnet_cap_usd", ValueType("float", bounds=(1.0, 200.0)), 2,
                "Runaway spend by one quiet-scan helper drains the account.",
                "Matches list_dispatch and red_dispatch Sonnet watchdog cap ($50 list USD).",
                "caps-and-limits", "src/RimMandrake/rimflow/quiet_scan.json", ("sonnet_cap_usd",)),
), RULES)
_PRODUCTION_DECLARATIONS = dict(DECLARATIONS)


def _lookup(name, names, noun):
    if not isinstance(name, str) or name not in names:
        nearest = difflib.get_close_matches(str(name), sorted(names), n=3, cutoff=0.3)
        raise C.Refused(f"unknown {noun} {name!r}. Nearest: {', '.join(nearest) or 'none'}")
    return names[name]


def _declaration(name):
    return _lookup(name, DECLARATIONS, "setting")


def _missing(d):
    return SettingMissing(f"{d.name}: MISSING. First row: {MIGRATION_COMMAND} {d.step}")


def _settings_table(conn):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='settings'").fetchone() is not None


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _json(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _decode(d, row):
    try:
        return d.value_type.checked(json.loads(row["value"], object_pairs_hook=_unique_keys))
    except (ValueError, TypeError, OverflowError) as exc:
        raise SettingUnreadable(f"{d.name}: invalid stored value {row['value']!r}: {exc}") from exc


def _owner_holds_from_switches(conn):
    owner_sw = conn.execute(
        "SELECT scope, date, said, why, extra, act FROM switches WHERE layer='owner' AND scope LIKE 'mod:%' "
        "ORDER BY scope").fetchall()
    val = []
    for sr in owner_sw:
        item = {"mod": sr["scope"][4:], "date": sr["date"] or "", "said": sr["said"] or sr["why"]}
        ex = json.loads(sr["extra"]) if sr["extra"] else {}
        if ex.get("design_allowed"):
            item["design_allowed"] = ex["design_allowed"]
        val.append(item)
    return val


def _stored(d, conn):
    if _settings_table(conn):
        row = conn.execute("SELECT value FROM settings WHERE name=?", (d.name,)).fetchone()
        if row is not None:
            if d.name == "owner_holds.mods":
                return _owner_holds_from_switches(conn)
            return _decode(d, row)
    raise _missing(d)


def setting(name, p=None, *, conn=None):
    """Read a named value afresh, or read it on the caller's existing transaction. On SteveDesktop (or when
    RM_CONTROL_SNAPSHOT is set), reads from Archmagi's pushed snapshot copy and stops on stale/missing copy."""
    d = _declaration(name)
    if conn is None and p is None:
        import control_snapshot as SNAP
        if SNAP.use_snapshot():
            return SNAP.snapshot_setting(name)
    try:
        if conn is not None:
            return _stored(d, conn)
        with closing(C.read(p, timeout=READ_WAIT_S)) as db:
            return _stored(d, db)
    except SettingUnreadable:
        raise
    except (C.Unreadable, sqlite3.Error) as exc:
        cause = C._err(exc) if isinstance(exc, sqlite3.Error) else str(exc)
        raise SettingUnreadable(f"{name}: {cause}") from exc


def admission_refusal(conn, expected):
    """A launch decision is stale if any value it used has changed."""
    expected = _validate(expected)
    for name, value in expected.items():
        try:
            current = setting(name, conn=conn)
        except SettingMissing as exc:
            return str(exc)
        if _json(current) != _json(value):
            return f"{name} changed from {_json(value)} to {_json(current)}. Read settings and decide again."
    return None


def _validate(values, *, text=False, decls=None):
    if not isinstance(values, Mapping) or not values:
        raise C.Refused("give at least one setting name and value")
    reg = DECLARATIONS if decls is None else decls
    result = {}
    for name, value in values.items():
        d = _lookup(name, reg, "setting")
        try:
            result[name] = d.value_type.parse(value) if text else d.value_type.checked(value)
        except (ValueError, TypeError, OverflowError) as exc:
            raise C.Refused(f"{name}={value!r} requires {d.value_type.allowed()}") from exc
    return result


def _check_rules(conn, changes):
    for rule in RULES.values():
        if changes.keys().isdisjoint(rule.settings):
            continue
        proposed = {name: changes[name] if name in changes else setting(name, conn=conn) for name in rule.settings}
        if not rule.check(proposed):
            changed = ", ".join(f"{name}={changes[name]!r}" for name in rule.settings if name in changes)
            raise C.Refused(f"{changed} breaks {rule.name}: {_json(proposed)}")


def _check_revision(conn, expected):
    if expected is None:
        return
    if type(expected) is not int or expected < 0:
        raise C.Refused(f"--rev requires a nonnegative integer, got {expected!r}")
    current = C.rev(conn)
    if expected != current:
        row = conn.execute("SELECT id, kind, scope, why FROM acts WHERE rev > ? ORDER BY rev LIMIT 1",
                           (expected,)).fetchone()
        between = f"{row['id']} ({row['kind']} {row['scope']}: {row['why']}) came between. " if row else ""
        raise C.Refused(f"stale --rev {expected}, current revision is {current}. {between}Read pipe settings and retry.")


def _sync_queue(conn, mods, act, *, imported=False):
    """On an explicit set/undo of `mod_pipeline.advancing`, clear older `queue` overrides so the new list is one home."""
    if imported:
        return
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='queue'").fetchone():
        conn.execute("DELETE FROM queue")


def _write(conn, changes, why, *, owner_said=None, by_card=None, per_ruling=None, undoes=None,
           imported=None, now=None, decls=None, check_rules=True):
    changes = _validate(changes, decls=decls)
    before = {} if imported else {name: setting(name, conn=conn) for name in changes}
    if check_rules:
        _check_rules(conn, changes)
    kind = "import" if imported else "undo" if undoes else "set"
    act = C._act(conn, kind, f"{SCOPE}:{imported}" if imported else SCOPE, before, changes, why,
                 owner_said=owner_said, by_card=by_card, per_ruling=per_ruling, undoes=undoes,
                 idem=f"settings-import:{imported}" if imported else None, now=now)
    if imported:
        conn.executemany("INSERT INTO settings (value, rev, act, name) VALUES (?,?,?,?)",
                         [(_json(value), act["rev"], act["id"], name) for name, value in changes.items()])
    else:
        conn.executemany("UPDATE settings SET value=?, rev=?, act=? WHERE name=?",
                         [(_json(value), act["rev"], act["id"], name) for name, value in changes.items()])
    if "mod_pipeline.advancing" in changes:
        _sync_queue(conn, changes["mod_pipeline.advancing"], act, imported=bool(imported))
    return act


def set_values(values, why, *, expected_rev=None, owner_said=None, by_card=None, per_ruling=None, p=None):
    """Validate and change an existing set of rows in one act."""
    if not isinstance(why, str) or not why.strip():
        raise C.Refused('--why is required. Give the reason with --why "..." and retry.')
    if isinstance(values, dict) and "owner_holds.mods" in values:
        raise C.Refused("owner_holds.mods lives in the store's owner layer; use "
                        "python3 src/RimMandrake/rimflow/mod_owner_hold.py hold|lift|allow-design")
    changes = _validate(values)
    with C.txn(p) as conn:
        _check_revision(conn, expected_rev)
        act = _write(conn, changes, why, owner_said=owner_said, by_card=by_card, per_ruling=per_ruling)
    import control_snapshot as SNAP
    SNAP.notify_act(p)
    return act


def undo_in_transaction(conn, act, why, *, owner_said=None, by_card=None, per_ruling=None, now=None):
    """Invert a set or undo through the same validation and serialization as a set."""
    for name, after in json.loads(act["after"]).items():
        if name == "owner_holds.mods":
            raise C.Refused("owner_holds.mods lives in the store's owner layer; use "
                            "python3 src/RimMandrake/rimflow/mod_owner_hold.py hold|lift|allow-design")
        current = setting(name, conn=conn)
        latest = conn.execute("SELECT act FROM settings WHERE name=?", (name,)).fetchone()["act"]
        if latest != act["id"] or _json(current) != _json(_validate({name: after})[name]):
            raise C.Refused(f"{name} is no longer at {act['id']} (current act {latest}). "
                            "Read pipe log and use pipe set to restore an older value.")
        if name == "mod_pipeline.advancing":
            qrow = conn.execute(
                "SELECT id, rev FROM acts WHERE kind='queue' AND rev > ? ORDER BY rev DESC LIMIT 1",
                (act["rev"],),
            ).fetchone()
            if qrow is not None:
                raise C.Refused(f"{name} was changed by queue act {qrow['id']} at rev {qrow['rev']} after {act['id']}. "
                                "Read pipe queue / pipe settings and use pipe set or pipe queue.")
    return _write(conn, json.loads(act["before"]), why, owner_said=owner_said, by_card=by_card,
                  per_ruling=per_ruling, undoes=act["id"], now=now)


def _source_value(raw, key):
    for part in key:
        if not isinstance(raw, dict) or part not in raw:
            raise KeyError(".".join(key))
        raw = raw[part]
    return raw


def _source_json(path):
    try:
        with path.open(encoding="utf-8") as f:
            value = json.load(f, object_pairs_hook=_unique_keys)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path} must hold a JSON object")
    return value


def migrate(step, *, root=None, p=None):
    """Import the exact named step, atomically and once. Returns (act, already_imported)."""
    _lookup(step, STEPS, "migration step")
    declarations = [d for d in DECLARATIONS.values() if d.step == step]
    if not declarations:
        raise C.Refused(f"{step} declares no setting")
    root = Path(REPO if root is None else root)
    with C.txn(p) as conn:
        prior = C._idem_hit(conn, f"settings-import:{step}")
        if prior:
            for d in declarations:
                setting(d.name, conn=conn)
            return prior, True
        sources = {}
        values = {}
        for d in declarations:
            try:
                if d.source not in sources:
                    sources[d.source] = _source_json(root / d.source)
                values[d.name] = _source_value(sources[d.source], d.key)
            except (OSError, ValueError, KeyError) as exc:
                raise C.Refused(f"{step}: cannot import {d.name} from {d.source} ({'.'.join(d.key)}): {exc}") from exc
        # Version 1 stores created before this feature get the table here, with their first settings act.
        conn.execute(C.SETTINGS_SCHEMA)
        for d in declarations:
            if conn.execute("SELECT 1 FROM settings WHERE name=?", (d.name,)).fetchone() is not None:
                raise C.Refused(f"{step}: {d.name} already has a row without this step's recorded import")
        why = f"migrate {step} from {', '.join(sorted(sources))}"
        act = _write(conn, values, why, imported=step)
        if "owner_holds.mods" in values:
            _import_owner_in_txn(conn, values["owner_holds.mods"], act)
    import control_snapshot as SNAP
    SNAP.notify_act(p)
    return act, False


def _import_owner_in_txn(conn, holds_list, act):
    """Ensure every migrated owner hold row is present in `switches` (`layer='owner'`) inside the migration txn."""
    existing = {r["scope"][4:] for r in conn.execute(
        "SELECT scope FROM switches WHERE layer='owner' AND scope LIKE 'mod:%'")}
    lifted = set()
    for a in conn.execute("SELECT after FROM acts WHERE kind='lift' ORDER BY rev"):
        try:
            m, d, w = json.loads(a["after"])["lifted"]
            lifted.add((m, d, w))
        except (ValueError, KeyError, TypeError):
            continue
    for h in holds_list:
        m = C.key(h["mod"])
        if m in existing or (m, h.get("date") or "", h["said"]) in lifted:
            continue
        extra = json.dumps({"design_allowed": h["design_allowed"]}) if h.get("design_allowed") else None
        conn.execute(
            "INSERT OR IGNORE INTO switches (scope, layer, why, said, date, until, act, at_pacific, who, extra) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("mod:" + m, "owner", "his hold (migrated): " + h["said"], h["said"], h.get("date"), None,
             act["id"], act["at_pacific"], act["who"], extra),
        )


def settings(name=None, p=None):
    """Show declared settings and their act provenance from a single SQLite snapshot."""
    decls = [_declaration(name)] if name is not None else sorted(DECLARATIONS.values(), key=lambda d: (d.group, d.name))
    try:
        with closing(C.read(p, timeout=READ_WAIT_S)) as conn:
            conn.execute("BEGIN")
            rows = {}
            if _settings_table(conn):
                rows = {r["name"]: r for r in conn.execute(
                    "SELECT s.name, s.value, s.act, s.rev, a.who, a.at, a.at_pacific, a.why "
                    "FROM settings s LEFT JOIN acts a ON a.id=s.act AND a.rev=s.rev")}
            qrows = C._queue_rows(conn)
            qact = (conn.execute("SELECT id, rev, who, at, at_pacific, why FROM acts WHERE kind='queue' "
                                 "ORDER BY rev DESC LIMIT 1").fetchone() if qrows else None)
            owner_holds_live = _owner_holds_from_switches(conn)
            owner_act = conn.execute(
                "SELECT id, rev, who, at, at_pacific, why FROM acts "
                "WHERE kind IN ('hold', 'lift', 'allow_design') AND scope LIKE 'mod:%' "
                "ORDER BY rev DESC LIMIT 1").fetchone()
            lines = [f"settings at revision {C.rev(conn)}"]
            for d in decls:
                row = rows.get(d.name)
                if row is None:
                    lines.append(str(_missing(d)))
                elif row["why"] is None:
                    raise SettingUnreadable(f"{d.name}: no matching act for {row['act']} at revision {row['rev']}")
                else:
                    val = _decode(d, row)
                    who, at, at_pac, why_s, act_id, rev_n = (
                        row["who"], row["at"], row["at_pacific"], row["why"], row["act"], row["rev"])
                    if d.name == "mod_pipeline.advancing" and qrows:
                        val = C._queue_order(qrows, [C.key(m) for m in val])
                        if qact is not None and qact["rev"] > rev_n:
                            who, at, at_pac, why_s, act_id, rev_n = (
                                qact["who"], qact["at"], qact["at_pacific"], qact["why"], qact["id"], qact["rev"])
                    elif d.name == "owner_holds.mods":
                        val = owner_holds_live
                        if owner_act is not None and owner_act["rev"] > rev_n:
                            who, at, at_pac, why_s, act_id, rev_n = (
                                owner_act["who"], owner_act["at"], owner_act["at_pacific"],
                                owner_act["why"], owner_act["id"], owner_act["rev"])
                    lines.append(f"{d.name} = {_json(val)} | {who} | {at} "
                                 f"({at_pac}) | {_json(why_s)} | {act_id} r{rev_n}")
            return lines
    except sqlite3.Error as exc:
        raise C.Unreadable(C._err(exc)) from exc


def _set_nested(target, key, value):
    cur = target
    for part in key[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[key[-1]] = value


def read_snapshot(names, p=None):
    """Read several declared settings in one SQLite snapshot transaction (or from SteveDesktop's pushed copy)."""
    decls = [_declaration(n) for n in names]
    if p is None:
        import control_snapshot as SNAP
        if SNAP.use_snapshot():
            return SNAP.snapshot_settings(names)
    try:
        with closing(C.read(p, timeout=READ_WAIT_S)) as db:
            db.execute("BEGIN")
            return {d.name: _stored(d, db) for d in decls}
    except (SettingUnreadable, SettingMissing):
        raise
    except (C.Unreadable, sqlite3.Error) as exc:
        cause = C._err(exc) if isinstance(exc, sqlite3.Error) else str(exc)
        raise SettingUnreadable(f"{', '.join(names)}: {cause}") from exc


def overlay_step(step, raw, p=None, *, source=None):
    """Return a copy of `raw` with every setting declared in `step` (optionally filtered to `source`) read from the
    store in one snapshot (or from SteveDesktop's pushed copy)."""
    _lookup(step, STEPS, "migration step")
    decls = [d for d in DECLARATIONS.values() if d.step == step and (source is None or d.source == source)]
    if not decls:
        raise C.Refused(f"{step} declares no setting" + (f" for {source}" if source else ""))
    out = json.loads(json.dumps(raw))
    if p is None:
        import control_snapshot as SNAP
        if SNAP.use_snapshot():
            vals = SNAP.snapshot_settings([d.name for d in decls])
            for d in decls:
                _set_nested(out, d.key, vals[d.name])
            return out
    try:
        with closing(C.read(p, timeout=READ_WAIT_S)) as db:
            db.execute("BEGIN")
            for d in decls:
                _set_nested(out, d.key, setting(d.name, conn=db))
    except (SettingUnreadable, SettingMissing):
        raise
    except (C.Unreadable, sqlite3.Error) as exc:
        cause = C._err(exc) if isinstance(exc, sqlite3.Error) else str(exc)
        raise SettingUnreadable(f"{step}: {cause}") from exc
    return out


def seed_fixture_store(p, *, steps=None, seed_owner_holds=False):
    """Populate a test store at `p` from frozen settings fixtures. Never touches the live store."""
    if C.is_live(p):
        raise C.Refused("seed_fixture_store never writes the live control store")
    import settings_source as SS
    decls_by_step = {}
    for d in _PRODUCTION_DECLARATIONS.values():
        if steps is None or d.step in steps:
            decls_by_step.setdefault(d.step, []).append(d)
    for step in sorted(decls_by_step, key=lambda s: (STEPS.get(s, 99), s)):
        step_decls = decls_by_step[step]
        sources = {}
        values = {}
        ok = True
        for d in step_decls:
            rel = d.source[len("src/RimMandrake/"):] if d.source.startswith("src/RimMandrake/") else d.source
            fixture = SS.PIPELINE_FIXTURE / rel
            if not fixture.is_file():
                ok = False
                break
            if d.source not in sources:
                sources[d.source] = _source_json(fixture)
            try:
                values[d.name] = _source_value(sources[d.source], d.key)
            except KeyError:
                ok = False
                break
        if not ok or not values:
            continue
        imported_now = False
        with C.txn(p) as conn:
            if C._idem_hit(conn, f"settings-import:{step}"):
                continue
            conn.execute(C.SETTINGS_SCHEMA)
            _write(conn, values, f"fixture seed {step}", imported=step,
                   decls=_PRODUCTION_DECLARATIONS, check_rules=False)
            imported_now = True
        if imported_now and seed_owner_holds and "owner_holds.mods" in values and not os.environ.get("RM_OWNER_HOLD_FILE"):
            C.import_owner({C.key(h["mod"]): h for h in values["owner_holds.mods"]}, p=p)


def _tracked(root):
    output = subprocess.run(["git", "-C", os.fspath(root), "ls-files", "-z"], capture_output=True, check=True,
                            timeout=time_budget.CALL_S).stdout
    return {os.fsdecode(path) for path in output.split(b"\0") if path}


def _python_sources(root, tracked, needles):
    for path in sorted(tracked):
        file = Path(path)
        if (file.suffix != ".py" or file.name.startswith(("test_", "selftest_"))
                or "acceptance" in file.parts or file.name == Path(__file__).name):
            continue
        try:
            text = (root / file).read_text(encoding="utf-8")
        except FileNotFoundError:
            continue  # a tracked file removed by the proposed migration
        if any(needle in text for needle in needles):
            tree = ast.parse(text, filename=path)
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    if ast.get_docstring(node, clean=False) is not None:
                        node.body.pop(0)
            yield path, tree


_SETTING_CALLS = frozenset({"setting", "overlay_step", "read_snapshot"})


def setting_readers(root):
    """Tracked production Python callers of setting(), read_snapshot() or overlay_step(), for the boundary checks."""
    root = Path(root)
    for path, tree in _python_sources(root, _tracked(root), ("setting(", "overlay_step(", "read_snapshot(", "control_settings")):
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and (isinstance(node.func, ast.Name) and node.func.id in _SETTING_CALLS
                    or isinstance(node.func, ast.Attribute) and node.func.attr in _SETTING_CALLS):
                yield path
                break


def _key_matches(accessed, declared):
    return len(accessed) == len(declared) and all(a == b or a == "*" for a, b in zip(accessed, declared))


def _key_overridden(key, overridden):
    return any(_key_matches(key, ov) for ov in overridden)


_PATH_FUNCS = frozenset({"open", "Path", "settings_path", "join", "abspath", "normpath", "realpath", "read_text",
                         "with_name", "fspath"})
_JSON_LOADERS = frozenset({"load", "loads", "_json", "_read", "load_json"})


def _legacy_readers(root, tracked, decls):
    """Find file-backed nested-key access by following source values across imports and calls."""
    filenames = {Path(d.source).name for d in decls}
    step_keys = {}
    for d in DECLARATIONS.values():
        step_keys.setdefault(d.step, set()).add(d.key)

    # First find files naming a source file directly, then add files that import them (fast and exact).
    candidates = {}
    for path in sorted(tracked):
        file = Path(path)
        if (file.suffix != ".py" or file.name.startswith(("test_", "selftest_"))
                or "acceptance" in file.parts or file.name == Path(__file__).name):
            continue
        try:
            text = (root / file).read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        candidates[path] = text

    # Select files that mention a source filename directly, plus files that explicitly import them.
    selected = {p for p, text in candidates.items() if any(fn in text for fn in filenames)}
    for _ in range(2):
        stems_now = {Path(p).stem for p in selected}
        added = set()
        for p, text in candidates.items():
            if p in selected:
                continue
            if any((f"import {s}" in text or f"from {s} " in text or f".{s}" in text) for s in stems_now):
                added.add(p)
        if not added:
            break
        selected |= added

    parsed = []
    for path in sorted(selected):
        tree = ast.parse(candidates[path], filename=path)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if ast.get_docstring(node, clean=False) is not None:
                    node.body.pop(0)
        parsed.append((path, tree))

    stems = {Path(path).stem for path, _ in parsed}
    exports = {stem: {} for stem in stems}       # stem -> {var_name: set of taints}
    func_returns = {stem: {} for stem in stems}  # stem -> {func_name: set of taints}
    str_consts = {stem: {} for stem in stems}    # stem -> {var_name: str}

    def _call_name(node):
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return node.attr
        return ""

    def _str_key(node, stem, local_consts):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return local_consts.get(node.id) or str_consts.get(stem, {}).get(node.id)
        return None

    def _run_block(stmts, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink=None):
        def eval_expr(node):
            if node is None:
                return set()
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                name = Path(node.value).name
                return {("path", name)} if name in filenames else set()
            if isinstance(node, ast.Name):
                return set(env.get(node.id, ()))
            if isinstance(node, ast.Attribute):
                base = eval_expr(node.value)
                if isinstance(node.value, ast.Name) and node.value.id in mod_aliases:
                    target_stem = mod_aliases[node.value.id]
                    return set(exports.get(target_stem, {}).get(node.attr, ()))
                return {t for t in base if t[0] == "path"} if node.attr in _PATH_FUNCS else set()
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
                left, right = eval_expr(node.left), eval_expr(node.right)
                return {t for t in (left | right) if t[0] == "path"}
            if isinstance(node, ast.BoolOp):
                out = set()
                for v in node.values:
                    out |= eval_expr(v)
                return out
            if isinstance(node, ast.IfExp):
                eval_expr(node.test)
                return eval_expr(node.body) | eval_expr(node.orelse)
            if isinstance(node, ast.Dict):
                out = set()
                explicit = {k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
                for k, v in zip(node.keys, node.values):
                    if k is None:
                        for t in eval_expr(v):
                            if t[0] == "dict":
                                out.add(("dict", t[1], t[2], t[3] | frozenset((ek,) for ek in explicit)))
                    else:
                        eval_expr(k)
                        eval_expr(v)
                return out
            if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
                for elt in node.elts:
                    eval_expr(elt)
                return set()
            if isinstance(node, ast.Subscript):
                base = eval_expr(node.value)
                eval_expr(node.slice)
                k = _str_key(node.slice, stem, local_consts)
                if k is not None:
                    out = set()
                    for t in base:
                        if t[0] == "dict":
                            full = t[2] + (k,)
                            if not _key_overridden(full, t[3]):
                                accesses.add((t[1], full))
                            out.add(("dict", t[1], full, t[3]))
                    return out
                return set()
            if isinstance(node, ast.Compare):
                eval_expr(node.left)
                lk = _str_key(node.left, stem, local_consts)
                for comp in node.comparators:
                    ct = eval_expr(comp)
                    if lk is not None and any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops):
                        for t in ct:
                            if t[0] == "dict":
                                full = t[2] + (lk,)
                                if not _key_overridden(full, t[3]):
                                    accesses.add((t[1], full))
                return set()
            if isinstance(node, ast.Call):
                cname = _call_name(node.func)
                arg_taints = [eval_expr(a) for a in node.args]
                kw_taints = {kw.arg: eval_expr(kw.value) for kw in node.keywords}
                all_arg = set().union(*arg_taints, *kw_taints.values()) if (arg_taints or kw_taints) else set()
                if isinstance(node.func, ast.Attribute):
                    obj = eval_expr(node.func.value)
                    if cname in ("get", "setdefault", "pop") and node.args:
                        k = _str_key(node.args[0], stem, local_consts)
                        if k is not None:
                            out = set()
                            for t in obj:
                                if t[0] == "dict":
                                    full = t[2] + (k,)
                                    if not _key_overridden(full, t[3]):
                                        accesses.add((t[1], full))
                                    out.add(("dict", t[1], full, t[3]))
                            return out
                        return set()
                    if cname in ("items", "values"):
                        return {("items", t[1], t[2] + ("*",), t[3]) for t in obj if t[0] == "dict"}
                    if cname == "read_text":
                        return {t for t in obj if t[0] == "path"}
                    if cname == "overlay_step" and len(node.args) >= 2:
                        step_name = node.args[0].value if isinstance(node.args[0], ast.Constant) else None
                        ov_add = frozenset(step_keys.get(step_name, ()))
                        return {("dict", t[1], t[2], t[3] | ov_add) for t in arg_taints[1] if t[0] == "dict"}
                    if cname in _JSON_LOADERS:
                        return {("dict", t[1], (), frozenset()) for t in (obj | all_arg) if t[0] == "path"}
                    if cname in _PATH_FUNCS:
                        return {t for t in (obj | all_arg) if t[0] == "path"}
                    if isinstance(node.func.value, ast.Name) and node.func.value.id in mod_aliases:
                        target_stem = mod_aliases[node.func.value.id]
                        return set(func_returns.get(target_stem, {}).get(cname, ()))
                    return set()
                if cname == "overlay_step" and len(node.args) >= 2:
                    step_name = node.args[0].value if isinstance(node.args[0], ast.Constant) else None
                    ov_add = frozenset(step_keys.get(step_name, ()))
                    return {("dict", t[1], t[2], t[3] | ov_add) for t in arg_taints[1] if t[0] == "dict"}
                if cname == "dict" and arg_taints:
                    kw_ov = frozenset((k,) for k in kw_taints if k)
                    return {("dict", t[1], t[2], t[3] | kw_ov) for t in arg_taints[0] if t[0] == "dict"}
                if cname in _JSON_LOADERS:
                    return {("dict", t[1], (), frozenset()) for t in all_arg if t[0] == "path"}
                if cname in _PATH_FUNCS:
                    return {t for t in all_arg if t[0] == "path"}
                if cname in sym_imports:
                    tstem, tsym = sym_imports[cname]
                    return set(func_returns.get(tstem, {}).get(tsym, ()))
                if cname in func_returns.get(stem, {}):
                    return set(func_returns[stem][cname])
                return set()
            for child in ast.iter_child_nodes(node):
                eval_expr(child)
            return set()

        def bind_target(target, taints, value_node=None):
            if isinstance(target, ast.Name):
                env[target.id] = set(taints)
                if isinstance(value_node, ast.Constant) and isinstance(value_node.value, str):
                    local_consts[target.id] = value_node.value
            elif isinstance(target, (ast.Tuple, ast.List)):
                for idx, elt in enumerate(target.elts):
                    if isinstance(elt, ast.Name):
                        if idx == len(target.elts) - 1:
                            env[elt.id] = {("dict", t[1], t[2], t[3]) for t in taints if t[0] == "items"}
                        else:
                            env[elt.id] = set()
            elif isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
                k = _str_key(target.slice, stem, local_consts)
                if k is not None:
                    updated = set()
                    for t in env.get(target.value.id, ()):
                        if t[0] == "dict":
                            updated.add(("dict", t[1], t[2], t[3] | frozenset((t[2] + (k,),))))
                        else:
                            updated.add(t)
                    env[target.value.id] = updated

        for stmt in stmts:
            if isinstance(stmt, ast.Import):
                for a in stmt.names:
                    m = a.name.rsplit(".", 1)[-1]
                    if m in stems:
                        mod_aliases[a.asname or m] = m
            elif isinstance(stmt, ast.ImportFrom):
                parent = stmt.module.rsplit(".", 1)[-1] if stmt.module else ""
                for a in stmt.names:
                    local = a.asname or a.name
                    if a.name in stems:
                        mod_aliases[local] = a.name
                    elif parent in stems:
                        sym_imports[local] = (parent, a.name)
                        if a.name in exports[parent]:
                            env[local] = set(exports[parent][a.name])
            elif isinstance(stmt, ast.Assign):
                val = eval_expr(stmt.value)
                for tgt in stmt.targets:
                    bind_target(tgt, val, stmt.value)
            elif isinstance(stmt, ast.AnnAssign):
                val = eval_expr(stmt.value) if stmt.value else set()
                bind_target(stmt.target, val, stmt.value)
            elif isinstance(stmt, ast.Return):
                val = eval_expr(stmt.value)
                if return_sink is not None:
                    return_sink |= val
            elif isinstance(stmt, ast.With):
                for item in stmt.items:
                    ct = eval_expr(item.context_expr)
                    if item.optional_vars is not None:
                        bind_target(item.optional_vars, ct)
                _run_block(stmt.body, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
            elif isinstance(stmt, ast.For):
                it = eval_expr(stmt.iter)
                if isinstance(stmt.target, ast.Name):
                    env[stmt.target.id] = {("dict", t[1], t[2], t[3]) for t in it if t[0] == "items"}
                else:
                    bind_target(stmt.target, it)
                _run_block(stmt.body, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
                _run_block(stmt.orelse, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
            elif isinstance(stmt, ast.If):
                eval_expr(stmt.test)
                _run_block(stmt.body, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
                _run_block(stmt.orelse, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
            elif isinstance(stmt, ast.Try):
                _run_block(stmt.body, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
                for h in stmt.handlers:
                    _run_block(h.body, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
                _run_block(stmt.orelse, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
                _run_block(stmt.finalbody, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
            elif isinstance(stmt, ast.While):
                eval_expr(stmt.test)
                _run_block(stmt.body, env, mod_aliases, sym_imports, local_consts, stem, accesses, return_sink)
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_env = dict(env)
                fn_mods = dict(mod_aliases)
                fn_syms = dict(sym_imports)
                fn_consts = dict(local_consts)
                for arg, default in zip(reversed(stmt.args.args), reversed(stmt.args.defaults)):
                    fn_env[arg.arg] = eval_expr(default)
                sink = set()
                _run_block(stmt.body, fn_env, fn_mods, fn_syms, fn_consts, stem, accesses, sink)
                if sink:
                    func_returns[stem].setdefault(stmt.name, set()).update(sink)
            elif isinstance(stmt, ast.ClassDef):
                _run_block(stmt.body, dict(env), dict(mod_aliases), dict(sym_imports), dict(local_consts), stem, accesses)
            elif isinstance(stmt, ast.Expr):
                eval_expr(stmt.value)

    # Fixed-point pass over all parsed modules so cross-module exports and function returns settle.
    all_accesses = {}
    for _ in range(4):
        prev_exports = {s: {k: frozenset(v) for k, v in m.items()} for s, m in exports.items()}
        prev_returns = {s: {k: frozenset(v) for k, v in m.items()} for s, m in func_returns.items()}
        all_accesses = {}
        for path, tree in parsed:
            stem = Path(path).stem
            env, mod_aliases, sym_imports, local_consts, accesses = {}, {}, {}, {}, set()
            _run_block(tree.body, env, mod_aliases, sym_imports, local_consts, stem, accesses)
            for k, v in env.items():
                if v:
                    exports[stem].setdefault(k, set()).update(v)
            str_consts[stem].update(local_consts)
            all_accesses[path] = accesses
        cur_exports = {s: {k: frozenset(v) for k, v in m.items()} for s, m in exports.items()}
        cur_returns = {s: {k: frozenset(v) for k, v in m.items()} for s, m in func_returns.items()}
        if cur_exports == prev_exports and cur_returns == prev_returns:
            break

    for path, accesses in sorted(all_accesses.items()):
        for d in sorted(decls, key=lambda d: d.name):
            src_name = Path(d.source).name
            if any(fn == src_name and _key_matches(acc, d.key) for fn, acc in accesses):
                yield f"{path}: legacy settings reader for {d.name} ({d.source}:{'.'.join(d.key)})"


def census(step=None, *, root=None):
    """Report keys and legacy source references in the tracked working tree, without opening control.db."""
    root = Path(REPO if root is None else root)
    if step is not None:
        _lookup(step, STEPS, "migration step")
    steps = STEPS if step is None else (step,)
    decls = [d for d in DECLARATIONS.values() if d.step in steps]
    sources = {d.source for d in decls}
    lines = [f"{s}: no setting declared" for s in steps if not any(d.step == s for d in decls)]
    try:
        tracked = _tracked(root)
        raw = {}
        for source in sorted(sources & tracked):
            try:
                raw[source] = _source_json(root / source)
            except FileNotFoundError:
                continue  # a tracked source removed by the proposed migration
        for d in sorted(decls, key=lambda d: d.name):
            try:
                _source_value(raw[d.source], d.key)
            except KeyError:
                continue
            lines.append(f"{d.name}: unmoved key {d.source}:{'.'.join(d.key)} ({d.step})")
        if decls:
            lines.extend(_legacy_readers(root, tracked, decls))
    except (OSError, ValueError, SyntaxError, subprocess.SubprocessError) as exc:
        return 2, [f"census cannot look: {exc}"]
    return (1, lines) if lines else (0, ["census: no unmoved keys, legacy readers or empty steps"])


# ---------------------------------------------------------------- restore (the-store-is-restored-from-the-acts-file)

def _replay_settings(conn, act):
    """Apply one settings act as _write applied it: an import inserts first rows; a set or an undo updates rows whose
    current values equal the act's before. A file that the store could not have written is refused."""
    kind, after, before = act["kind"], json.loads(act["after"]), json.loads(act["before"])
    if kind not in ("import", "set", "undo") or not isinstance(after, dict) or not isinstance(before, dict) or not after:
        raise ValueError(f"settings act {act['id']} is not an import, a set or an undo of a map")
    if (kind == "import") != (act["scope"] != SCOPE) or (bool(before) if kind == "import" else before.keys() != after.keys()):
        raise ValueError(f"settings act {act['id']}: {kind} in scope {act['scope']} with keys {sorted(before)}")
    for name, value in sorted(after.items()):
        row = conn.execute("SELECT value FROM settings WHERE name=?", (name,)).fetchone()
        if kind == "import":
            if row is not None:
                raise ValueError(f"{name} is imported twice")
            conn.execute("INSERT INTO settings (name, value, rev, act) VALUES (?,?,?,?)",
                         (name, _json(value), act["rev"], act["id"]))
            continue
        if row is None or row["value"] != _json(before[name]):
            raise ValueError(f"{name} is {row['value'] if row else 'absent'} before {act['id']}, "
                             f"the act says {_json(before[name])}")
        conn.execute("UPDATE settings SET value=?, rev=?, act=? WHERE name=?",
                     (_json(value), act["rev"], act["id"], name))


def _replay(source, store):
    """Replay every act of `source` into the new store `store`. -> its revision."""
    C.init(store, seed_settings=False)
    with source.open(encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    with C.txn(store) as conn:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(acts)")]
        for number, line in enumerate(lines, 1):
            try:
                act = json.loads(line)
                if not isinstance(act, dict) or set(act) - set(columns) or set(columns) - set(act) - {"by_card"}:
                    raise ValueError("not a whole act row")
                if type(act["rev"]) is not int or act["rev"] != number or act["id"] != "ct_%06d" % number:
                    raise ValueError("expected act ct_%06d at revision %d" % (number, number))
                conn.execute("INSERT INTO acts (%s) VALUES (%s)" % (",".join(act), ",".join("?" * len(act))),
                             list(act.values()))
                if (act["scope"] or "").split(":", 1)[0] == SCOPE:
                    _replay_settings(conn, act)
            except (ValueError, TypeError, KeyError, sqlite3.Error) as exc:
                raise C.Refused(f"{source} line {number}: {exc}") from exc
        conn.execute("UPDATE meta SET v=? WHERE k='rev'", (str(len(lines)),))
    with closing(sqlite3.connect(store)) as conn:
        busy, _, _ = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if busy:
            raise C.Refused(f"{store}: restore checkpoint could not finish")
    return len(lines)


def restore(source, destination):
    """Build a new store at `destination` from the acts export `source`. Never writes a store in place: an existing
    file, the store this process uses and the live store are refused. -> the revision."""
    source, destination = Path(source), Path(destination)
    stores = {Path(p).resolve() for p in (C.DEFAULT_DB, C.db_path())}
    if destination.resolve() in stores:
        raise C.Refused(f"{destination} is a control store path; restore to a new path")
    if os.path.lexists(destination):
        raise C.Refused(f"{destination} already exists; restore to a new path")
    with tempfile.TemporaryDirectory(prefix=".control-restore-", dir=destination.parent) as tmp:
        staged = Path(tmp) / "restored.db"
        revision = _replay(source, staged)
        os.link(staged, destination)        # whole, and never over a file that appeared meanwhile
    return revision


def handles_set(args):
    """Dispatch two-or-more name/value pairs and the original MOD RESOURCE N form."""
    flags_with_values = {"--why", "--owner-said", "--rev", "--by-card", "--per-ruling"}
    positions = []
    args = iter(args)
    for arg in args:
        flag = arg.split("=", 1)[0]
        if flag in flags_with_values:
            if "=" not in arg:
                next(args, None)
        elif arg == "--":
            positions.extend(args)
            break
        else:
            positions.append(arg)
    return len(positions) != 3 or "." in positions[0] or positions[0] in DECLARATIONS


def write_lines(act):
    lines = [f"{act['before']} -> {act['after']}", f"act {act['id']} rev {act['rev']} at {act['at_pacific']}"]
    if act["kind"] != "import":
        lines.append(f'undo: ./pipe undo {act["id"]} --why "..."')
    return lines


def pipe(argv):
    parser = argparse.ArgumentParser(prog="pipe")
    commands = parser.add_subparsers(dest="command", required=True)
    get = commands.add_parser("settings", help="show declared settings, their values and why they were set")
    get.add_argument("name", nargs="?")
    put = commands.add_parser("set", help="set one or more NAME VALUE pairs",
                              epilog='For resource counts, use pipe set MOD RESOURCE N --why "reason".')
    put.add_argument("pairs", metavar="NAME VALUE", nargs="+")
    put.add_argument("--why")
    put.add_argument("--owner-said")
    put.add_argument("--by-card")
    put.add_argument("--per-ruling")
    put.add_argument("--rev", type=int)
    try:
        args = parser.parse_args(argv)
        if args.command == "settings":
            lines = settings(args.name)
        else:
            values = dict(zip(args.pairs[::2], args.pairs[1::2]))
            if len(args.pairs) % 2 or len(values) * 2 != len(args.pairs):
                raise C.Refused("give each setting once as NAME VALUE")
            act = set_values(_validate(values, text=True), args.why, expected_rev=args.rev,
                             owner_said=args.owner_said, by_card=args.by_card, per_ruling=args.per_ruling)
            lines = write_lines(act)
    except SystemExit as exc:
        return C.REFUSED if exc.code else C.OK
    except C.Refused as exc:
        print(f"pipe: REFUSED: {exc}")
        return C.REFUSED
    except C.Unreadable as exc:
        print(f"CONTROL UNREADABLE: {exc}")
        return C.UNREADABLE
    print("\n".join(lines))
    return C.OK


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("census").add_argument("--step")
    commands.add_parser("migrate").add_argument("step")
    back = commands.add_parser("restore", help="build a new store from an acts export")
    back.add_argument("--from", dest="source", required=True)
    back.add_argument("--to", dest="destination", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "restore":
            code, lines = C.OK, [f"restored revision {restore(args.source, args.destination)} to {args.destination}"]
        elif args.command == "census":
            code, lines = census(args.step)
        else:
            act, already = migrate(args.step)
            code, lines = C.OK, [f"{args.step} already imported by {act['id']}"] if already else write_lines(act)
    except C.Refused as exc:
        print(f"REFUSED: {exc}")
        return 2
    except C.Unreadable as exc:
        print(f"CONTROL UNREADABLE: {exc}")
        return C.UNREADABLE
    except OSError as exc:
        print(f"FAILED: {exc}")
        return C.FAILED
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
