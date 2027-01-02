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
import re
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
    "steering-judges": 2,
    "steering-context": 2,
    "steering-rest": 2,
    "steering-testing": 2,
    "steering-restart": 2,
    "ticket-lane-steering": 1,
    "holds-and-pauses": 1,
    "caps-and-limits": 2,
    "slot-allocator": 3,
    "role-schedule": 3,
    "role-caps": 3,
    "account-plan": 3,
    "machine-closed": 2,
    "detached-claude-limit": 2,
    "seat-window-models": 2,
    "role-models": 2,
    "role-model-fresh-reader-claude": 2,
    "role-model-codex-art": 2,
    "art-drawing": 2,
}
SCOPE = "settings"
# budget: danger=a locked store holds a launch decision or a settings read; its reach leaves no record; no record of its run
READ_WAIT_S = 3.0


# These older public keys are unit projections of one owner-presence policy, not independent controls.
SETTING_ALIASES = {
    "slot_allocator.presence.bench_min": ("slot_allocator.presence.afk_min", 1),
    "slot_allocator.conductor_window.open_min": ("slot_allocator.presence.afk_min", 1),
    "role_schedule.seat_restart.bench.backstop_human_idle_s": ("slot_allocator.presence.afk_min", 60),
}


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
    elements: tuple = ()
    nullable: bool = False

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
        if self.elements and self.kind != "list":
            raise ValueError(f"{self.kind} does not take elements")
        if self.fields:
            if (self.kind != "map" or self.item is not None or not isinstance(self.fields, tuple)
                    or any(not isinstance(pair, tuple) or len(pair) != 2
                           or not isinstance(pair[0], str) or not isinstance(pair[1], ValueType)
                           for pair in self.fields)
                    or tuple(k for k, _ in self.fields) != self.keys):
                raise ValueError(f"{self.kind} has invalid fields")
        elif self.kind == "list":
            if self.elements:
                if (self.item is not None or not isinstance(self.elements, tuple)
                        or any(not isinstance(e, ValueType) for e in self.elements)
                        or self.bounds != (len(self.elements), len(self.elements))):
                    raise ValueError("list has invalid elements")
            elif not isinstance(self.item, ValueType):
                raise ValueError("list needs an item type")
        elif self.kind == "map":
            if not isinstance(self.item, ValueType) or (self.key_type is None and self.item.kind in ("list", "map")):
                raise ValueError("map needs a scalar item type or fields")
        elif self.item is not None:
            raise ValueError(f"{self.kind} does not take an item type")

    def allowed(self):
        base = self._allowed_non_null()
        return f"{base} or null" if self.nullable else base

    def _allowed_non_null(self):
        if self.kind in ("int", "float"):
            return f"{self.kind} in [{self.bounds[0]}, {self.bounds[1]}]"
        if self.kind in ("str", "list"):
            if self.kind == "list" and self.elements:
                spec = ", ".join(e.allowed() for e in self.elements)
                return f"tuple-list [{spec}]"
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

    def checked(self, value, unknown=None):
        """Return a value of this type, or raise ValueError. unknown: None for a writer, which refuses a map key that the
        declaration does not name; a list for a reader (_readable), which keeps such a key as stored and puts its name there."""
        if value is None and self.nullable:
            return None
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
            if self.elements:
                if len(value) != len(self.elements):
                    raise ValueError(self.allowed())
                return [vt.checked(item, unknown) for vt, item in zip(self.elements, value)]
            return [self.item.checked(item, unknown) for item in value]
        if self.kind == "map" and isinstance(value, dict):
            if self.key_type is not None:
                if not self._in_range(len(value)):
                    raise ValueError(self.allowed())
                return {self.key_type.checked(k): self.item.checked(v, unknown) for k, v in value.items()}
            extra = value.keys() - set(self.keys)
            if not extra or unknown is not None:
                if self.required and not set(self.required) <= value.keys():
                    raise ValueError(self.allowed())
                if extra:
                    unknown.extend(sorted(extra))
                by_key = dict(self.fields)
                return {key: item if key in extra else by_key.get(key, self.item).checked(item, unknown)
                        for key, item in value.items()}
        raise ValueError(self.allowed())

    def _in_range(self, number):
        return self.bounds[0] <= number <= self.bounds[1]

    def parse(self, text):
        # Scalar strings and enum words are passed as shell text. Other values use JSON.
        if self.nullable and isinstance(text, str) and text.strip().lower() == "null":
            return None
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


_SEED = "src/RimMandrake/rimflow/steering_numbers.seed.json"


def _reset_day_line_ok(vals):
    floor = max(1.0, float(vals["account_plan.numbers.floor_pct"]))
    for kind, target in vals["account_plan.numbers.reset_day.line"].items():
        if target == "floor":
            continue
        if not isinstance(target, (int, float)) or isinstance(target, bool):
            return False
        lo = 0.0 if kind == "meter" else floor
        if not (lo <= float(target) <= 100.0):
            return False
    return True


def _seat_window_models_ok(vals):
    import effort as EF
    return all(EF._claude_known_entry(vals[k]) is not None
               for k in ("seat_windows.conductor.model", "seat_windows.messenger.model"))


# Every role's model and effort (item RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE; page
# design/specs/2026-12-09-seat-model-in-store/boundary.md): the migration seed, the one copy in code. Each value is the one
# today's code launched on at commit c5a54c00b4 (2026-12-11), where it was a constant, a JSON key or an agent file's line;
# an effort of None is a role whose launch states none (Gemini and Codex runs, scheduled mode runs, agent files with no
# `effort:` line). role_models.py holds what each role is; the control store holds its live value (`./pipe model`).
# The seat windows keep their own rows (seat_windows.*, step seat-window-models) in the same table.
ROLE_SEEDS = {
    "conductor-check": ("opus", "high"),
    "operations": ("opus", "high"),
    "operations-alarm": ("sonnet", None),
    "operations-revisit": ("sonnet", None),
    "scene-look-judge": ("opus", "high"),
    "guiding-prose-reader": ("opus", "high"),
    "fresh-reader": ("gpt-6.2-sol", None),
    "fresh-reader-claude": ("sonnet", "high"),
    # The owner, S20261221T071816Z-3ee5, 2026-12-20 11:18 PM PST: "I want to really utilize the creativity of CODEX here and
    # leverage the awesome abilities of the recently released Astra, so please utilize that model when calling Codex for art."
    "codex-art": ("gpt-6.3-astra", None),
    "gemini-lane": ("gemini-4-neon-high", None),
    "art-image": ("gemini-3-pro-image", None),
    "rm-bridge": ("opus", None),
    "rm-builder": ("opus", None),
    "rm-consult": ("opus", None),
    "rm-fixer": ("sonnet", None),
    "rm-judge": ("opus", None),
    "rm-testpilot": ("fable", None),
}
ROLE_MODEL_STEP = "role-models"
# A role added after the `role-models` import has its own step: `migrate` imports a step once, so a row added to a step
# that a store already imported would read MISSING there for good (the live store imported `role-models` on 2026-12-11).
ROLE_STEPS = {"fresh-reader-claude": "role-model-fresh-reader-claude", "codex-art": "role-model-codex-art"}


def role_setting(role, field):
    """-> the setting name of a role's `model` or `effort` (role_models.<role with _>.<field>)."""
    return "role_models.%s.%s" % (role.replace("-", "_"), field)


def _role_pair_ok(role):
    def check(vals):
        import role_models as RM
        return RM.pair_fault(role, vals[role_setting(role, "model")], vals[role_setting(role, "effort")]) is None
    return check


RULES = {
    **{"role_models.%s.valid" % r.replace("-", "_"): Rule(
        "role_models.%s.valid" % r.replace("-", "_"), (role_setting(r, "model"), role_setting(r, "effort")),
        _role_pair_ok(r)) for r in ROLE_SEEDS},
    "account_plan.reset_day_line_above_floor": Rule(
        "account_plan.reset_day_line_above_floor",
        ("account_plan.numbers.reset_day.line", "account_plan.numbers.floor_pct"),
        _reset_day_line_ok,
    ),
    "seat_windows.known_claude_models": Rule(
        "seat_windows.known_claude_models",
        ("seat_windows.conductor.model", "seat_windows.messenger.model"),
        _seat_window_models_ok,
    ),
}
_SCHED = "src/RimMandrake/rimflow/dispatcher_schedule.json"
_TOKENS = ValueType("int", bounds=(1, 200_000_000))
_LOCAL_TIMES = ValueType("list", bounds=(0, 24), item=ValueType("str", bounds=(5, 5)))


def _role_cap(key, item, danger, evidence):
    """A role-caps declaration: a map of role name to the role row's `key` (dispatcher_schedule.json roles[*].key)."""
    return Declaration("role_schedule.roles." + key,
                       ValueType("map", bounds=(1, 32), key_type=ValueType("str", bounds=(1, 64)), item=item), 3,
                       danger, evidence, "role-caps", _SCHED, ("roles", "*", key))


DECLARATIONS = registry((

    Declaration('ticket_lane.alarm_load_per_core', ValueType("float", bounds=(0.0, 20.0)), 2,
                "Operational capacity and alarm lines can starve work or overload a machine.",
                "Preserves the currently deployed routing and load alarm settings.",
                "steering-rest", _SEED, ('ticket_lane.alarm_load_per_core',)),

    Declaration('judge.malformed_limit', ValueType("int", bounds=(1, 1000000)), 2,
                'A broken brief repeatedly produces malformed refusals.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', _SEED, ('judge.malformed_limit',)),
    Declaration('context.resume_max_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'An ordinary continuation rereads too much context.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-context', _SEED, ('context.resume_max_tokens',)),
    Declaration('context.checkpoint_resume_max_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'A saved continuation rereads too much context.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-context', _SEED, ('context.checkpoint_resume_max_tokens',)),
    # Retired by RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK (2026-12-11): no program read these four, so a set of
    # them changed nothing. testing.mutation.max_full_runs_per_target_per_week, testing.selftest.slow_test_flag_s (run_selftests --slowest names slow tests),
    # testing.code_review.full_review_quiet_hours (no program reads quiet files) and
    # testing.gpt_review.max_rounds_before_conditional_pass (no program counts GPT review rounds). Their rows stay.
    Declaration('testing.art_eval.regen_rounds_before_escalate', ValueType("int", bounds=(0, 1000000)), 2,
                'rimworld-art-evaluation pipeline: 3 rounds, then escalate',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', _SEED, ('testing.art_eval.regen_rounds_before_escalate',)),
    Declaration('role_schedule.seat_restart.bench.backstop_quiet_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'A quiet restart interrupts a reading or waits for a hard context restart.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-restart', _SEED, ('role_schedule.seat_restart.bench.backstop_quiet_tokens',)),
    Declaration('role_schedule.seat_restart.bench.backstop_quiet_idle_s', ValueType("int", bounds=(1, 2000000)), 2,
                'A short wait interrupts the user reading or typing; a long wait reaches the hard context line during conversation.',
                "Recorded measurement: MEASURED 2026-12-05 by quiet_restart_replay.py over 210 Conductor windows. "
                "Waits of 300, 600, 900 and 1200 seconds gave 68, 53, 36 and 23 quiet kills, with 13, 19, 30 and 33 "
                "hard-line kills. The user kept the measured policy by card on 2026-12-07. "
                "Reading: design/specs/2026-12-05-conductor-finish/boundary_quiet_replay.md. "
                "The current value lives only in the control store.",
                'steering-restart', _SEED, ('role_schedule.seat_restart.bench.backstop_quiet_idle_s',)),

    Declaration("ticket_lane.machine_load_per_core", ValueType("float", bounds=(0, 2)), 1,
                "Launching at high load makes timing checks fail even at the guaranteed slots.",
                "Timing checks failed at load 50 on 14 cores. The owner lowered the gate from two to one per core.",
                "ticket-lane-steering", _SEED, ("ticket_lane.machine_load_per_core",)),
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
                "On 2026-11-25 an idle filler started a mod job on Guardian while pipeline-only was ordered.",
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
    Declaration("ticket_lane.load_per_run", ValueType("float", bounds=(0.0, 10.0)), 2,
                "Runs started before the load average shows them overload the machine (stop_resume.load_wait).",
                "Measured 2026-11-24: load 14 with 8 live runs (1.75 each, rounded up to 2).",
                "caps-and-limits", _SEED, ("ticket_lane.load_per_run",)),
    Declaration("ticket_lane.load_lag_s", ValueType("int", bounds=(0, 3600)), 2,
                "A short dip admits work before the 1-min and 5-min load averages see recent launches.",
                "On 2026-11-24 one dip left 10 lane runs live for 2 slots and load 42.5; 300 s reserves load.",
                "caps-and-limits", _SEED, ("ticket_lane.load_lag_s",)),
    Declaration("ticket_lane.opus_cap_usd", ValueType("float", bounds=(1.0, 500.0)), 2,
                "Runaway spend by one Opus ticket helper drains the account without an external watchdog cap.",
                "The Opus watchdog cap ($120 list USD).",
                "caps-and-limits", _SEED, ("ticket_lane.opus_cap_usd",)),
    Declaration("machine_closed.machines",
                ValueType("list", bounds=(0, 4), item=ValueType(
                    "map",
                    keys=("machine", "reason", "ends_when", "date", "said", "per_ruling", "why"),
                    fields=(
                        ("machine", ValueType("enum", choices=("SteveDesktop",))),
                        ("reason", ValueType("str", bounds=(1, 4000))),
                        ("ends_when", ValueType("str", bounds=(1, 4000))),
                        ("date", ValueType("str", bounds=(1, 32))),
                        ("said", ValueType("str", bounds=(1, 4000))),
                        ("per_ruling", ValueType("str", bounds=(1, 128))),
                        ("why", ValueType("str", bounds=(1, 4000))),
                    ),
                    required=("machine", "reason", "ends_when", "date"),
                )), 2,
                "A program or a hand starts new work on a machine whose disks the user ordered reconfigured, and the "
                "reconfiguration meets a new clone, game load or build on the disk it is moving.",
                "Owner order 2026-12-12: do NOT launch anything else on SteveDesktop until its disks are reconfigured "
                "(design/specs/2026-12-12-machine-disk-layout/study.md); before this setting no switch carried it "
                "(design/specs/2026-12-12-machine-closed/boundary.md).",
                "machine-closed", _SEED, ("machine_closed.machines",)),
    Declaration("detached.claude_at_once",
                ValueType("map", keys=("n", "until"), required=("n", "until"),
                          fields=(("n", ValueType("int", bounds=(1, 20))), ("until", ValueType("str", bounds=(20, 40))))), 2,
                "More detached runs at once than the week of the Claude accounts can carry: every account reaches its line "
                "before the first refill, and all new work then stops.",
                "Measured 2027-01-01: detached runs were 51% of a day's Claude use, and the forecast was 146 points short of "
                "Wed Jan 6 (OPS DECISION OP-20270101T1505Z). until: ISO time with its offset; past it there is no limit.",
                "detached-claude-limit", _SEED, ("detached.claude_at_once",)),
    # How the art daemon draws (design/specs/2026-12-25-art-drawn-together/boundary.md). Read by drawtogether.Way while the
    # daemon runs; no restart.
    Declaration("art.program_finishes", ValueType("bool"), 2,
                "The Codex agent spends three to five turns on each picture to copy, resize and look at it.",
                "Measured 2026-12-25 over 1571 pictures: 64 s and 89k input tokens for each, of which the image tool took 38 s. "
                "Off: the agent finishes each picture itself, one picture to a request.",
                "art-drawing", _SEED, ("art.program_finishes",)),
    Declaration("art.pictures_per_request", ValueType("int", bounds=(1, 8)), 2,
                "Each request pays for its start and its context again; and a request that dies early sends its later pictures back.",
                "Measured 2026-12-25 with 4 to a request: design/specs/2026-12-25-art-drawn-together/measured.md. 1: one picture "
                "to a request. It counts only while art.program_finishes is on.",
                "art-drawing", _SEED, ("art.pictures_per_request",)),
    # Step 6 (slot-allocator, group 3): rules of src/RimMandrake/Utils/slot_rules.json.
    Declaration("slot_allocator.conductor_window.open_min", ValueType("int", bounds=(1, 240)), 3,
                "Too long leaves the Conductor window uncapped after the owner steps away; too short caps live work.",
                "Owner ruling 2026-10-29: open policy applies within 20 min of the owner's last typed message.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("conductor_window", "open_min")),
    Declaration("slot_allocator.conductor_window.cap_n", ValueType("int", bounds=(0, 20)), 3,
                "Uncapped background Conductor helpers drain the account after the owner stops typing.",
                "Owner ruling 2026-10-29: relax to 2 subagents after the 20-minute open window.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("conductor_window", "cap_n")),
    Declaration("slot_allocator.advisory.enabled", ValueType("bool"), 3,
                "Token pacing unexpectedly cuts placed seats or fails to restore pacing when toggled.",
                "Owner ruling 2026-11-02: token limits stay advisory so pacing advises without cutting seats.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("advisory", "enabled")),
    Declaration("slot_allocator.advisory.n_total", ValueType("int", bounds=(0, 30)), 3,
                "Advisory mode places too few seats to keep work moving or too many for the machine.",
                "Owner ruling 2026-11-04 raised advisory placed total to 10 (matching total_max).",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("advisory", "n_total")),
    Declaration("slot_allocator.role_runs",
                ValueType("map", bounds=(0, 32), key_type=ValueType("str", bounds=(1, 128)),
                          item=ValueType("int", bounds=(0, 20))), 3,
                "Role runs either get starved by CONDUCTOR N=0 or fan out unbounded subagents on the shared account.",
                "Measured 2026-11-15 to 20: Designer/retake exams need 5, detached runs 5, rewrite batches 1 reader.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("role_runs",)),
    Declaration("slot_allocator.split.rule", ValueType("enum", choices=("v3",)), 3,
                "Wrong split rule starves the Maturation Pipeline or crashes without a v2 builder_share.",
                "v3 gives Maturation the machine total while Conductor gets conductor_session_n when active.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("split", "rule")),
    Declaration("slot_allocator.split.conductor_session_n", ValueType("int", bounds=(0, 20)), 3,
                "Too small blocks interactive Conductor work; too large crowds out Maturation.",
                "Baseline 3 helpers for the active BENCH/Conductor session.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("split", "conductor_session_n")),
    Declaration("slot_allocator.total_max", ValueType("int", bounds=(1, 30)), 3,
                "Unbounded concurrent helpers overload Archmagi with diminishing returns.",
                "Operating modes §3.1: more than about 10 helpers at once never paid.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("total_max",)),
    Declaration("slot_allocator.fallback_n",
                ValueType("map", bounds=(1, 16), key_type=ValueType("str", bounds=(1, 64)),
                          item=ValueType("int", bounds=(0, 20))), 3,
                "When usage readings are UNMEASURED, spawning without a declared seat bound risks runaway fanout.",
                "Conductor call 2026-11-30: declared UNMEASURED-usage fallback (BENCH 3, MATURATION 1), never a missing-row default.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("fallback_n",)),
    Declaration("slot_allocator.burn_account", ValueType("str", bounds=(1, 64)), 3,
                "Allocator paces against the wrong account when pinned stale or misconfigured.",
                "auto follows the account whose latest MEASURED reading came from this machine's live login.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("burn_account",)),
    Declaration("slot_allocator.token.dark.n", ValueType("int", bounds=(0, 10)), 3,
                "Launching helpers in DARK mode exhausts the remaining 2% weekly quota.",
                "Operating modes §1.1: DARK places 0 helpers.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "DARK", "n")),
    Declaration("slot_allocator.token.dark.enter_pct_used_ge", ValueType("int", bounds=(50, 100)), 3,
                "Entering DARK too late hits 100% exhaustion; too early leaves quota stranded.",
                "Operating modes §1.1: enter DARK at >= 98% weekly quota used.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "DARK", "enter_pct_used_ge")),
    Declaration("slot_allocator.token.almost_out.n", ValueType("int", bounds=(0, 10)), 3,
                "Placing too many helpers at low runway burns out the week early.",
                "Operating modes §1.1: ALMOST_OUT limits pacing to 1 helper.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "ALMOST_OUT", "n")),
    Declaration("slot_allocator.token.almost_out.enter_p_lt", ValueType("float", bounds=(0.0, 5.0)), 3,
                "Missing low pace ratio lets heavy burn continue into quota exhaustion.",
                "Operating modes §1.1: enter ALMOST_OUT when pace ratio P < 0.5.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "ALMOST_OUT", "enter_p_lt")),
    Declaration("slot_allocator.token.almost_out.leave_p_gt", ValueType("float", bounds=(0.0, 5.0)), 3,
                "Without hysteresis the allocator flaps rapidly between ALMOST_OUT and CRUISE.",
                "Operating modes §1.1: leave ALMOST_OUT only once P > 0.8.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "ALMOST_OUT", "leave_p_gt")),
    Declaration("slot_allocator.token.almost_out.leave_hold_h", ValueType("int", bounds=(0, 48)), 3,
                "Leaving ALMOST_OUT on a brief meter spike resumes burn prematurely.",
                "Operating modes §1.1: require P > 0.8 held for 2 h before leaving ALMOST_OUT.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "ALMOST_OUT", "leave_hold_h")),
    Declaration("slot_allocator.token.cruise.n", ValueType("int", bounds=(1, 20)), 3,
                "Too high burns the week ahead of pace; too low idles healthy quota.",
                "Operating modes §1.1: nominal CRUISE ceiling is 6 helpers.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "CRUISE", "n")),
    Declaration("slot_allocator.token.cruise.steps",
                ValueType("list", bounds=(0, 20),
                          item=ValueType("list", bounds=(2, 2),
                                         elements=(ValueType("float", bounds=(0.0, 10.0)),
                                                   ValueType("int", bounds=(0, 30))))), 3,
                "Without unmeasured-rate steps, CRUISE either overshoots or stalls before burn slope is known.",
                "Operating modes §1.1: P < 0.8 -> 2, < 1.0 -> 3, < 1.2 -> 4, else cruise.n.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "CRUISE", "steps")),
    Declaration("slot_allocator.token.burn.n", ValueType("int", bounds=(1, 30)), 3,
                "Too low strands expiring weekly quota before reset; too high overloads the machine.",
                "Operating modes §1.1: BURN allows up to 10 helpers when surplus approaches reset.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "BURN", "n")),
    Declaration("slot_allocator.token.burn.enter_p_gt", ValueType("float", bounds=(0.5, 10.0)), 3,
                "Entering BURN without real surplus exhausts the week early.",
                "Operating modes §1.1: enter BURN when P > 1.5.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "BURN", "enter_p_gt")),
    Declaration("slot_allocator.token.burn.enter_reset_h_lt", ValueType("int", bounds=(1, 168)), 3,
                "Entering BURN too early in the week burns quota needed later.",
                "Operating modes §1.1: enter BURN only within 48 h of weekly reset.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "BURN", "enter_reset_h_lt")),
    Declaration("slot_allocator.token.burn.leave_p_lt", ValueType("float", bounds=(0.5, 10.0)), 3,
                "Staying in BURN after surplus shrinks drains the final hours.",
                "Operating modes §1.1: leave BURN when P < 1.2.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "BURN", "leave_p_lt")),
    Declaration("slot_allocator.token.burn.leave_reset_h_lt", ValueType("int", bounds=(0, 168)), 3,
                "Staying at max burn right up to reset risks hitting 100% before reset lands.",
                "Operating modes §1.1: leave BURN within 6 h of reset.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "BURN", "leave_reset_h_lt")),
    Declaration("slot_allocator.token.sweep.n", ValueType("int", bounds=(0, 20)), 3,
                "Post-reset SWEEP too high burns a fresh week before slope calibrates.",
                "Operating modes §1.1: SWEEP places 3 helpers right after reset.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "SWEEP", "n")),
    Declaration("slot_allocator.token.sweep.hold_h", ValueType("int", bounds=(0, 72)), 3,
                "Too short leaves SWEEP before fresh-week burn rate stabilizes.",
                "Operating modes §1.1: hold SWEEP for 12 h after reset.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "SWEEP", "hold_h")),
    Declaration("slot_allocator.token.cross_hold_h", ValueType("int", bounds=(0, 48)), 3,
                "Stepping up immediately on a noisy reading causes mode oscillation.",
                "Operating modes §1.1: require 2 h hold before stepping up a token mode.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "cross_hold_h")),
    Declaration("slot_allocator.token.min_mode_min", ValueType("int", bounds=(0, 1440)), 3,
                "Rapid upward mode changes destabilize pacing.",
                "Operating modes §1.1: minimum 60 min in a mode before stepping up.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "min_mode_min")),
    Declaration("slot_allocator.token.session_brake_pct_used_gt", ValueType("int", bounds=(50, 100)), 3,
                "Launching helpers into a nearly exhausted 5-hour window causes immediate API refusals.",
                "Operating modes §1.5 rule 2: stop new helpers when 5-hour session window exceeds 90% used.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("token", "session_brake_pct_used_gt")),
    Declaration("slot_allocator.fit.window_h", ValueType("int", bounds=(1, 48)), 3,
                "Too short amplifies noise in burn-rate fit; too long lags real load shifts.",
                "Operating modes §9: 3 h window for measured burn-rate fit.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("fit", "window_h")),
    Declaration("slot_allocator.fit.slope_min_points", ValueType("int", bounds=(2, 100)), 3,
                "Fitting a burn slope from too few meter points produces wild helper estimates.",
                "Operating modes §9: require at least 4 usage series points before using slope.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("fit", "slope_min_points")),
    Declaration("slot_allocator.fit.slope_min_span_h", ValueType("float", bounds=(0.1, 48.0)), 3,
                "Computing slope over a tiny span exaggerates quantization jitter.",
                "Operating modes §9: require at least 1.5 h span across series points.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("fit", "slope_min_span_h")),
    Declaration("slot_allocator.fit.msgs_per_pct", ValueType("int", bounds=(10, 100000)), 3,
                "Bad message-to-percent calibration misprices helpers before meter slope is available.",
                "Calibrated 2026-10-26 from 6 days of usage ledger message counts against weekly % (1460 msgs/%).",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("fit", "msgs_per_pct")),
    Declaration("slot_allocator.fit.min_mean_helpers", ValueType("float", bounds=(0.01, 20.0)), 3,
                "Dividing by near-zero mean helpers blows up the pace fit.",
                "Operating modes §9: require mean helpers >= 0.5 over window.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("fit", "min_mean_helpers")),
    Declaration("slot_allocator.fit.raise_step", ValueType("int", bounds=(1, 10)), 3,
                "Jumping N up by many slots in one check overshoots sustainable burn.",
                "Operating modes §9: raise fitted total by at most 1 per 15-min check; lower at once.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("fit", "raise_step")),
    Declaration("slot_allocator.spare.min_pct_left", ValueType("int", bounds=(0, 100)), 3,
                "Recommending nearly empty spare accounts wastes operator switches.",
                "Only recommend unburned spare accounts with at least 10% weekly quota left.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("spare", "min_pct_left")),
    # slot_allocator.lent_accounts is retired (RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS): a second,
    # stale copy of Steven's rule beside his step in account_plan.steps. The lent set is account_plan.accounts `lent`;
    # the line is the step's (slot_allocator.lent_allowance reads account_plan.loan). Its row stays outside the declared setting interface.
    Declaration("slot_allocator.queue.paydown_enter",
                ValueType("map", keys=("A1_gt", "D1_ge"), item=ValueType("int", bounds=(0, 10000)),
                          required=("A1_gt", "D1_ge")), 3,
                "Queue backlog grows unchecked without entering paydown mode.",
                "Operating modes §1.2: enter paydown when A1 > 100 or D1 >= 10.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("queue", "paydown_enter")),
    Declaration("slot_allocator.queue.paydown_leave",
                ValueType("map", keys=("A1_lt", "D1_lt"), item=ValueType("int", bounds=(0, 10000)),
                          required=("A1_lt", "D1_lt")), 3,
                "Leaving paydown too early causes oscillation on queue backlog.",
                "Operating modes §1.2: leave paydown when A1 < 60 and D1 < 5.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("queue", "paydown_leave")),
    Declaration("slot_allocator.presence.bench_min", ValueType("int", bounds=(1, 240)), 3,
                "Treating the owner as absent too soon starts payback during active work; too late delays payback.",
                "Active BENCH presence lasts 20 min from last typed message: AFK is 20 min everywhere (owner 2026-12-07).",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("presence", "bench_min")),
    Declaration("slot_allocator.presence.afk_min", ValueType("int", bounds=(1, 240)), 3,
                "Misclassifying AFK status delays or misreports presence state.",
                "20 min idle marks owner AFK: \"I already answered that 20-minutes should be the new norm everywhere for AFK, everywhere.\" (owner 2026-12-07).",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("presence", "afk_min")),
    Declaration("slot_allocator.overage.finish_margin_h", ValueType("int", bounds=(0, 48)), 3,
                "Spreading overage payback right up to reset leaves no margin before exhaustion.",
                "Pay back owed helper-hours with 6 h margin before weekly reset.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("overage", "finish_margin_h")),
    Declaration("slot_allocator.overage.min_window_h", ValueType("int", bounds=(1, 48)), 3,
                "Dividing owed hours by a near-zero window causes extreme payback cuts.",
                "Minimum 1 h payback divisor window.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("overage", "min_window_h")),
    Declaration("slot_allocator.overage.default_window_h", ValueType("int", bounds=(1, 168)), 3,
                "When reset time is unknown, payback needs a bounded horizon.",
                "24 h default payback horizon when weekly reset time is unavailable.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("overage", "default_window_h")),
    Declaration("slot_allocator.overage.bench_floor", ValueType("int", bounds=(0, 10)), 3,
                "Payback cutting BENCH to 0 locks the Conductor out completely.",
                "BENCH never drops below 1 helper during payback.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("overage", "bench_floor")),
    Declaration("slot_allocator.overage.max_accrual_dt_h", ValueType("int", bounds=(1, 24)), 3,
                "A long gap between checks invents phantom overage hours.",
                "Cap single-interval overage accrual at 1 h.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("overage", "max_accrual_dt_h")),
    Declaration("slot_allocator.helpers.live_window_s", ValueType("int", bounds=(60, 7200)), 3,
                "Too short drops active silent helpers from slot count; too long holds dead slots.",
                "900 s (above 600 s silence kill) treats ambiguous active transcripts as running.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("helpers", "live_window_s")),
    Declaration("slot_allocator.ops.stale_min", ValueType("int", bounds=(1, 240)), 3,
                "A dead ops_watch reading silently steers allocator brakes with stale numbers.",
                "Ignore ops_watch status older than 45 min and report it stale.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("ops", "stale_min")),
    Declaration("slot_allocator.ops.disk_brake_free_gb", ValueType("int", bounds=(10, 2000)), 3,
                "Clones and helpers fill the root filesystem without a shared disk floor.",
                "210 GB matches DISK_LOW (one worst day of scratch growth: 207 GB on 2026-10-26).",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("ops", "disk_brake_free_gb")),
    Declaration("slot_allocator.ops.disk_brake_total", ValueType("int", bounds=(0, 10)), 3,
                "Too high under disk brake keeps filling the disk; 0 blocks cleanup helpers.",
                "1 helper under disk brake: enough to clear scratch without filling disk.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("ops", "disk_brake_total")),
    Declaration("slot_allocator.ops.steve_stall_min", ValueType("int", bounds=(1, 240)), 3,
                "A stalled Guardian test lane goes unseen.",
                "Flag Guardian lane as stalled after 30 min without progress.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("ops", "steve_stall_min")),
    Declaration("slot_allocator.ops.steve_invalid_streak", ValueType("int", bounds=(1, 20)), 3,
                "Repeated invalid Guardian test results go unnoticed.",
                "Flag Guardian lane after 3 consecutive invalid results.",
                "slot-allocator", "src/RimMandrake/Utils/slot_rules.json", ("ops", "steve_invalid_streak")),
    # Step 7 (role-schedule, group 3): steering settings of src/RimMandrake/rimflow/dispatcher_schedule.json
    # (role rows remain in git as definitions; on/off of roles moves as role_schedule.roles_enabled).
    Declaration("role_schedule.ops_stale_s", ValueType("int", bounds=(60, 86400)), 3,
                "A dead ops_watch reading silently steers Dispatcher role launches.",
                "2700 s (45 min) flags stale ops readings at the role gate.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("ops_stale_s",)),
    Declaration("role_schedule.tick_budget_s", ValueType("int", bounds=(30, 3600)), 3,
                "A hung Dispatcher tick stalls every beat until systemd kills it mid-write.",
                "Longest measured --apply tick was 97 s (2026-11-06); 1000 s is >10x safety guard.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("tick_budget_s",)),
    Declaration("role_schedule.tick_s", ValueType("int", bounds=(10, 3600)), 3,
                "Wrong tick cadence either floods polls or delays role launches and recovery.",
                "Dispatcher ticks every 120 s in production.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("tick_s",)),
    Declaration("role_schedule.stall_after_s", ValueType("int", bounds=(10, 3600)), 3,
                "Too short rings active windows prematurely; too long leaves idle windows with work waiting.",
                "60 s idle before ringing an idle seat window with ready work.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("stall_after_s",)),
    Declaration("role_schedule.verify_s", ValueType("int", bounds=(10, 3600)), 3,
                "A ring that nobody took goes unnoticed and is never retried.",
                "300 s window to verify that a rung seat consumed its doorbell.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("verify_s",)),
    Declaration("role_schedule.handoff_s", ValueType("int", bounds=(10, 3600)), 3,
                "A consumed ring that never claims work stalls the queue unseen.",
                "600 s window to verify hand-off (claim/start/lease) after doorbell consumption.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("handoff_s",)),
    Declaration("role_schedule.max_retries", ValueType("int", bounds=(0, 20)), 3,
                "Unbounded wake retries ring an unresponsive window forever.",
                "At most 2 retries before cooldown.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("max_retries",)),
    Declaration("role_schedule.cooldown_s", ValueType("int", bounds=(60, 86400)), 3,
                "An unresponsive window gets rung on every tick without a cooldown.",
                "3600 s cooldown after max_retries unanswered rings.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("cooldown_s",)),
    Declaration("role_schedule.dead_after_s", ValueType("int", bounds=(60, 7200)), 3,
                "Too short triggers false dead-window alarms; too long leaves dead windows unrecovered.",
                "600 s missing from agent session list marks a seat window dead.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("dead_after_s",)),
    Declaration("role_schedule.recover_verify_s", ValueType("int", bounds=(30, 3600)), 3,
                "A failed seat recovery goes unnoticed and unretried.",
                "300 s to verify a recovered window came back live.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("recover_verify_s",)),
    Declaration("role_schedule.alarm_every_s", ValueType("int", bounds=(60, 172800)), 3,
                "Repeated identical alarms flood the ledger and Conductor log.",
                "21600 s (6 h) repeat floor unless impact worsens past alarm_worse.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("alarm_every_s",)),
    Declaration("role_schedule.publish_stuck_s", ValueType("int", bounds=(60, 86400)), 3,
                "A stuck publish lock stalls landings silently without an alarm.",
                "1800 s stuck publish threshold for signal_watch.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("publish_stuck_s",)),
    Declaration("role_schedule.ledger_notes", ValueType("bool"), 3,
                "Turning ledger notes off silences Dispatcher alarm records; leaving on during drills pollutes ledger.",
                "Production Dispatcher writes alarm/recovery notes to its ledger shard.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("ledger_notes",)),
    Declaration("role_schedule.publish", ValueType("bool"), 3,
                "Unpublished Dispatcher notes never reach other seats; disabling holds pushes during incidents.",
                "Production Dispatcher publishes its ledger shard after writing notes.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("publish",)),
    Declaration("role_schedule.caps.wakes_per_seat_hour", ValueType("int", bounds=(0, 120)), 3,
                "Too low starves triage windows; too high lets a ring loop spam a seat.",
                "Raised from 6 to 12/h on 2026-10-29 after 6/h left a triage window idle 35 min/h.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("caps", "wakes_per_seat_hour")),
    Declaration("role_schedule.caps.wakes_per_seat_day", ValueType("int", bounds=(0, 1000)), 3,
                "Unbounded daily wakes per seat allow day-long wake storms.",
                "96 wakes/seat/day matches the 2026-10-29 raised triage cadence.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("caps", "wakes_per_seat_day")),
    Declaration("role_schedule.caps.wakes_per_day", ValueType("int", bounds=(0, 2000)), 3,
                "Unbounded fleet-wide wakes allow cascading ring storms across seats.",
                "120 total wakes/day bounds fleet wake budget.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("caps", "wakes_per_day")),
    Declaration("role_schedule.no_handoff.rering_s",
                ValueType("list", bounds=(1, 10), item=ValueType("int", bounds=(30, 86400))), 3,
                "Too long strands full queues for an hour after a no-handoff; too short spams rings.",
                "Measured 2026-10-29: [300, 900, 1800] s backs off rings while keeping 798-item queues moving.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("no_handoff", "rering_s")),
    Declaration("role_schedule.no_handoff.escalate_after", ValueType("int", bounds=(1, 20)), 3,
                "A window that repeatedly fails to hand off sits stuck without alerting the Conductor.",
                "Escalate idle_full_queue after 3 consecutive woke_no_handoff cycles.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("no_handoff", "escalate_after")),
    Declaration("role_schedule.long_helper.enabled", ValueType("bool"), 3,
                "Long-running Conductor helpers go unseen past the owner's 1-hour alarm rule.",
                "Owner ruling 2026-10-29: raise an alarm in Conductor for long-standing runs beyond 1 h.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("long_helper", "enabled")),
    Declaration("role_schedule.long_helper.alarm_after_s", ValueType("int", bounds=(60, 86400)), 3,
                "Too short fires noisy alarms on normal helpers; too long hides stuck runs.",
                "Owner ruling 2026-10-29: alarm after 3600 s (1 hour).",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("long_helper", "alarm_after_s")),
    Declaration("role_schedule.helper_budget.enabled", ValueType("bool"), 3,
                "Disabling stops publishing helper_budget.json so spawn hooks fall back to slower computation.",
                "Dispatcher publishes helper_budget.json every tick.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("helper_budget", "enabled")),
    Declaration("role_schedule.helper_budget.pacing_attention", ValueType("bool"), 3,
                "Turning on raises token-pacing alerts to Conductor after owner rescinded token limits.",
                "Owner ruling 2026-11-04: token pacing attention off while per-item spend monitoring stays.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("helper_budget", "pacing_attention")),
    Declaration("role_schedule.incident.enabled", ValueType("bool"), 3,
                "Disabling silences incident signaling and opening from Dispatcher ticks.",
                "Production incident ledger signaling is enabled.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("incident", "enabled")),
    Declaration("role_schedule.signal_watch.enabled", ValueType("bool"), 3,
                "Disabling stops automated failed-unit repair and unfiled ops alarm detection.",
                "Production signal_watch runs each Dispatcher tick.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("signal_watch", "enabled")),
    Declaration("role_schedule.login_watch.enabled", ValueType("bool"), 3,
                "Disabling leaves dead logins undetected so runs fail silently.",
                "login_watch probes live login every tick and alerts within 4 min on loss.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("login_watch", "enabled")),
    Declaration("role_schedule.login_watch.auto_switch", ValueType("bool"), 3,
                "Auto-switching without hold guard can switch accounts unexpectedly; off prevents recovery.",
                "Enabled, gated by owner hold_file.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("login_watch", "auto_switch")),
    Declaration("role_schedule.seats.bench.enabled", ValueType("bool"), 3,
                "Disabling stops Dispatcher tracking of the interactive BENCH seat.",
                "BENCH seat is enabled for tracking.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seats", "BENCH", "enabled")),
    Declaration("role_schedule.seats.bench.wake", ValueType("bool"), 3,
                "Enabling Dispatcher ring-ladder wakes on BENCH interrupts interactive owner sessions.",
                "BENCH uses run-end wakes, not Dispatcher ring-ladder wakes (wake=false).",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seats", "BENCH", "wake")),
    Declaration("role_schedule.seats.bench.recover_dead", ValueType("bool"), 3,
                "Auto-relaunching BENCH outside golive disrupts owner terminal control.",
                "BENCH recover_dead stays false unless explicitly added to golive.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seats", "BENCH", "recover_dead")),
    # Seat window model and effort (RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH): set in <1s via `./pipe model` with no publish.
    Declaration("seat_windows.conductor.model", ValueType("str", bounds=(1, 80)), 2,
                "Changing the Conductor window's model in git takes over two minutes in ./publish and slows urgent quota switches.",
                "Change of 12:03 PM PST 2026-12-09 (commit 531f7fe89d7) took 2 min 16 s; RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH.",
                "seat-window-models", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seats", "BENCH", "model"),
                rules=("seat_windows.known_claude_models",)),
    Declaration("seat_windows.conductor.effort", ValueType("enum", choices=("low", "medium", "high", "xhigh", "max")), 2,
                "Holding the Conductor window's effort only in effort.py requires a code edit and publish to change thinking level.",
                "Owner 2026-12-05 (commit 3db3605a71b) and 2026-12-09 noon PST tuned Conductor effort operationally; RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH.",
                "seat-window-models", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_windows", "conductor", "effort")),
    Declaration("seat_windows.messenger.model", ValueType("str", bounds=(1, 80)), 2,
                "Holding the Messenger window's model only in install_wt_seat_profiles.py requires a code edit and publish to switch models.",
                "Messenger ships on sonnet; RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH moves Conductor and Messenger model/effort to the store.",
                "seat-window-models", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_windows", "messenger", "model"),
                rules=("seat_windows.known_claude_models",)),
    Declaration("seat_windows.messenger.effort", ValueType("enum", choices=("low", "medium", "high", "xhigh", "max")), 2,
                "Holding the Messenger window's effort only in effort.py requires a code edit and publish to adjust effort.",
                "Owner 2026-12-03 1:58 PM PST set Messenger default effort to low; RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH.",
                "seat-window-models", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_windows", "messenger", "effort")),
    *(Declaration(role_setting(r, field), vt, 2,
                  "A role's %s held in code or in a git file takes a code edit and a publish to switch (the seat window's "
                  "took 2 min 16 s), and two copies of one model disagreed (tunables census ranks 7 and 10)." % field,
                  "Seeded from today's launch value (ROLE_SEEDS, commit c5a54c00b4); the owner, 2026-12-09: \"Please "
                  "capture all model role definitions into the control store along with the conductor one so switching "
                  "models and effort is trivial.\"",
                  ROLE_STEPS.get(r, ROLE_MODEL_STEP), _SCHED, ("role_models", r, field),
                  rules=("role_models.%s.valid" % r.replace("-", "_"),))
      for r in ROLE_SEEDS
      for field, vt in (("model", ValueType("str", bounds=(1, 80))),
                        ("effort", ValueType("enum", choices=("low", "medium", "high", "xhigh", "max"), nullable=True)))),
    Declaration("role_schedule.restart_reconcile_s", ValueType("int", bounds=(60, 7200)), 3,
                "A lost seat restart goes untold without a reconciliation deadline.",
                "600 s reconciliation bound for unmatched restart requests.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("restart_reconcile_s",)),
    Declaration("role_schedule.restart_reconcile_held_s", ValueType("int", bounds=(60, 28800)), 3,
                "A restart held waiting on helpers for too long goes uncancelled and unreported.",
                "3900 s (65 min) bound matches observed up to 64 min helper wait.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("restart_reconcile_held_s",)),
    Declaration("role_schedule.restart_reconcile_hold_fresh_s", ValueType("int", bounds=(30, 7200)), 3,
                "A legitimately held restart is falsely alarmed as lost when a tick runs slow.",
                "480 s covers worst measured tick (237 s) plus two 120 s passes.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("restart_reconcile_hold_fresh_s",)),
    Declaration("role_schedule.restart_reconcile_pass_s", ValueType("int", bounds=(10, 3600)), 3,
                "Mismatch with timer period distorts restart reconciliation alarm timing.",
                "120 s matches the reconciliation pass timer cadence.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("restart_reconcile_pass_s",)),
    Declaration("role_schedule.restart_reconcile_slack_s", ValueType("int", bounds=(10, 3600)), 3,
                "Too little slack misses deadlines; too much exceeds restart_reconcile_s.",
                "60 s slack inside the 600 s reconciliation window.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("restart_reconcile_slack_s",)),
    Declaration("role_schedule.restart_reconcile_lookback_s", ValueType("int", bounds=(300, 604800)), 3,
                "Too short misses older unmatched restarts; too long scans stale history.",
                "86400 s (24 h) lookback window.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("restart_reconcile_lookback_s",)),
    Declaration("role_schedule.seat_restart.enabled", ValueType("bool"), 3,
                "Disabling stops context backstop and goodbye restarts so windows hit context bloat.",
                "Enabled per owner rulings 2026-10-28 and 2026-11-01.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "enabled")),
    Declaration("role_schedule.seat_restart.dry", ValueType("bool"), 3,
                "Leaving dry=true prevents actual restarts while logging would-SIGTERM only.",
                "False in production once enable steps completed.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "dry")),
    Declaration("role_schedule.seat_restart.bench.enabled", ValueType("bool"), 3,
                "Disabling stops BENCH goodbye and context backstop restarts.",
                "Owner ruling 2026-10-29 and 2026-11-01: keep BENCH goodbye and backstop restarts on.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "enabled")),
    Declaration("role_schedule.seat_restart.bench.grace_s", ValueType("int", bounds=(0, 3600)), 3,
                "Killing immediately without grace can cut the owner's last words.",
                "20 s grace period before non-goodbye restart.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "grace_s")),
    Declaration("role_schedule.seat_restart.bench.quiet_s", ValueType("int", bounds=(0, 3600)), 3,
                "Restarting while transcript is actively writing drops in-flight output.",
                "20 s transcript quiet check before backstop restart.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "quiet_s")),
    Declaration("role_schedule.seat_restart.bench.goodbye_quiet_s", ValueType("int", bounds=(0, 3600)), 3,
                "Delaying goodbye restart leaves a finished window open unexpectedly.",
                "Owner ruling 2026-11-01: goodbye restart fires instantly (0 s quiet).",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "goodbye_quiet_s")),
    Declaration("role_schedule.seat_restart.bench.backstop", ValueType("bool"), 3,
                "Without context backstop, long sessions silently re-read huge context on every turn.",
                "Owner card 2026-11-01 enabled context backstop on BENCH.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "backstop")),
    Declaration("role_schedule.seat_restart.bench.backstop_ctx_tokens", ValueType("int", bounds=(10000, 1000000)), 3,
                "Too low restarts windows prematurely; too high wastes cache reads on soft line.",
                "110000 tokens soft context backstop line.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "backstop_ctx_tokens")),
    Declaration("role_schedule.seat_restart.bench.backstop_busy", ValueType("bool"), 3,
                "Disabling prevents hard context line from firing during busy sessions.",
                "True per owner card 2026-11-01.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "backstop_busy")),
    Declaration("role_schedule.seat_restart.bench.backstop_hard_tokens", ValueType("int", bounds=(50000, 1000000)), 3,
                "Too low loses valuable Conductor context; too high re-reads massive context each turn.",
                "Owner 2026-11-20 raised Conductor hard line from 200k to 400k tokens.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "backstop_hard_tokens")),
    Declaration("role_schedule.seat_restart.bench.backstop_hard_alarm_s", ValueType("int", bounds=(60, 86400)), 3,
                "A hard backstop held past an hour goes unnoticed.",
                "3600 s alarm threshold for held hard backstop.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "backstop_hard_alarm_s")),
    Declaration("role_schedule.seat_restart.bench.backstop_idle_s", ValueType("int", bounds=(60, 86400)), 3,
                "Soft backstop firing too soon interrupts active turns; too late misses idle resets.",
                "1800 s (30 min) idle threshold for soft context backstop.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "backstop_idle_s")),
    Declaration("role_schedule.seat_restart.bench.backstop_human_idle_s", ValueType("int", bounds=(60, 14400)), 3,
                "Soft backstop interrupts an active human session if human-idle window is too short.",
                "1200 s (20 min) human idle on the soft line: AFK is 20 min everywhere (owner 2026-12-07); was 14400 s (4 h).",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "backstop_human_idle_s")),
    Declaration("role_schedule.seat_restart.bench.helper_stale_s", ValueType("int", bounds=(60, 86400)), 3,
                "A dead helper transcript blocks a pending seat restart forever.",
                "1800 s (30 min) silent helper no longer holds a restart.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "helper_stale_s")),
    Declaration("role_schedule.seat_restart.bench.hold_ceiling_tokens", ValueType("int", bounds=(100000, 2000000)), 3,
                "A held window left on indefinitely grows toward the context window limit.",
                "Conductor choice 2026-11-20: 600k safety ceiling (1.5x the 400k hard line).",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "hold_ceiling_tokens")),
    Declaration("role_schedule.seat_restart.bench.hold_max_s", ValueType("int", bounds=(60, 86400)), 3,
                "A reset hold left on permanently prevents context resets forever.",
                "14400 s (4 h) safety ceiling on interactive reset hold.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_restart", "seats", "BENCH", "hold_max_s")),
    Declaration("role_schedule.roles_enabled",
                ValueType("map", bounds=(1, 32), key_type=ValueType("str", bounds=(1, 64)),
                          item=ValueType("bool")), 3,
                "Enabling an unintended role launches scheduled runs; disabling Conductor or Operations blinds fleet.",
                "Owner switch 2026-10-28 enabled Conductor and Operations; Designer lanes stay on-demand (false).",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("roles", "*", "enabled")),
    Declaration("role_schedule.account_pick.enabled", ValueType("bool"), 3,
                "Disabling blinds the Dispatcher to account switch recommendations before releasing work.",
                "Owner ruling 2026-10-27 enabled account pick checks.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("account_pick", "enabled")),
    Declaration("role_schedule.account_pick.act", ValueType("enum", choices=("recommend", "off")), 3,
                "Wrong act mode either silences switch advice or alters expected recommend-only behavior.",
                "recommend advises switches without auto-running account switch.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("account_pick", "act")),
    Declaration("role_schedule.account_pick.hold",
                ValueType("list", bounds=(0, 3), item=ValueType("enum", choices=("role_launch", "ring", "recover"))), 3,
                "Holding launches on advisory token switch violates owner's 2026-11-02 advisory-only ruling.",
                "Owner ruling 2026-11-02 keeps hold [] so SWITCH alarms without blocking launches.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("account_pick", "hold")),
    Declaration("role_schedule.account_pick.switch_when",
                ValueType("map", keys=("week_left_pct_lt", "runway_lt"),
                          fields=(
                              ("week_left_pct_lt", ValueType("int", bounds=(0, 100))),
                              ("runway_lt", ValueType("float", bounds=(0.0, 10.0))),
                          )), 3,
                "Switching too early leaves system quota stranded; too late runs into exhaustion.",
                "Owner card 2026-11-01: burn system down to 10% week left before recommending switch.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("account_pick", "switch_when")),
    Declaration("role_schedule.account_pick.target_min",
                ValueType("map", keys=("runway_ge", "week_left_pct_ge", "m"),
                          fields=(
                              ("runway_ge", ValueType("float", bounds=(0.0, 10.0))),
                              ("week_left_pct_ge", ValueType("int", bounds=(0, 100))),
                              ("m", ValueType("list", bounds=(1, 2),
                                              item=ValueType("enum", choices=("MEASURED", "ESTIMATE")))),
                          ),
                          required=("runway_ge", "week_left_pct_ge", "m")), 3,
                "Recommending a nearly empty or unmeasured target causes immediate churn to another switch.",
                "Require MEASURED candidate with runway >= 1.2 and >= 20% week left.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("account_pick", "target_min")),
    Declaration("role_schedule.account_pick.rank", ValueType("enum", choices=("soonest_reset", "most_runway")), 3,
                "Wrong ranking wastes expiring weekly quota on accounts resetting sooner.",
                "soonest_reset prefers use-it-or-lose-it candidates after account plan priority.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("account_pick", "rank")),
    Declaration("role_schedule.account_pick.lent_min_draw_pct", ValueType("int", bounds=(0, 100)), 3,
                "Switching onto a lent account for tiny remaining draw disrupts sessions for negligible gain.",
                "Require at least 10% allowed lent draw before recommending a lent account.",
                "role-schedule", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("account_pick", "lent_min_draw_pct")),
    # Step role-caps (group 3): each role's quotas, token caps, run lengths, run times and alarm-run limits of
    # dispatcher_schedule.json (item RIMMANDRAKE_MOVE_ROLE_CAPS_INTO_STORE_ONE_HOME). Each value is a map of role name to
    # value; dispatcher.load_schedule overlays it on the role rows, which stay in git as definitions. A role that has no
    # entry in a map has no such key. golive.roles stays in git: it bounds which roles a store write may switch on.
    _role_cap("run_budget_usd", ValueType("int", bounds=(1, 1000)),
              "A run past its spend stop runs on unwatched; a stop too low ends useful runs early.",
              "Per-run spend stop that spend_watchdog.py enforces from outside the run (owner 2026-11-16: no role is "
              "told its budget); Conductor 120, Operations 60, Designer 80, DesignerCodex 80 as shipped."),
    _role_cap("quick_token_cap", _TOKENS,
              "A quick check over its cap raises a false overbudget alarm, or a real overrun goes unseen.",
              "Advisory cap (owner 2026-11-02, TOKEN_LIMITS_TAME_BARK_NO_BITE); 1.58x the first measured role run "
              "(285,538 weighted), in weighted_v2 tokens."),
    _role_cap("run_token_cap", _TOKENS,
              "A run over its cap raises a false overbudget alarm, or a real overrun goes unseen.",
              "Advisory cap (owner 2026-11-02); Operations 16 runs 2026-10-29..11-02 measured 247k-440k weighted_v1."),
    _role_cap("economy_token_cap", _TOKENS,
              "The morning economy pass over its cap raises a false overbudget alarm.",
              "Advisory cap of the Operations run that adds the economy pass (dispatcher_schedule.json _caps_why)."),
    _role_cap("incident_token_cap", _TOKENS,
              "An incident run over its cap raises a false overbudget alarm, or a real overrun goes unseen.",
              "Advisory cap of an incident run (operations_metronome_strategy_2026-11-02.md section 5): 0.7x the first "
              "measured Operations alarm run."),
    _role_cap("daily_token_cap", _TOKENS,
              "A day over the expected spend goes unseen, or the overspend_day alarm rings on a normal day.",
              "The EXPECTED day, advisory (owner 2026-11-02, ledger e7069d65ba): passing it raises "
              "role:<name>:overspend_day; nothing is refused."),
    _role_cap("caps_advisory", ValueType("bool"),
              "False puts a role back on strict budget gates: an Operations run refused for spend leaves alarms unwatched.",
              "Owner 2026-11-02: \"a token limit for operations must be advisory only. We can't have the system crash "
              "because we couldn't afford to watch.\""),
    _role_cap("run_max_s", ValueType("int", bounds=(60, 172800)),
              "A hung claude or codex run holds its role slot with no end; a bound too short cuts a working run.",
              "2 of 126 Operations runs were cut at 1800 s while they worked (2026-11-21, 2026-11-22); longest Conductor "
              "run 887 s, Designer 464 s (control.db, 14 days to 2026-11-24)."),
    _role_cap("slot_late_s", ValueType("int", bounds=(60, 43200)),
              "A slot launched too late runs at the wrong time of day; too short drops a slot after a busy tick.",
              "3600 s for every role; role_launch.validate_role refuses a window that crosses local midnight."),
    _role_cap("runs_local", _LOCAL_TIMES,
              "Wrong run times leave the fleet unwatched for a half day, or double the role's daily spend.",
              "Operations runs at 07:30 and 19:30 local (v3.2, twice a day plus alarms)."),
    _role_cap("quick_checks_local", _LOCAL_TIMES,
              "Wrong quick-check times leave the Conductor's digest unread for a half day.",
              "Conductor quick checks at 08:00 and 20:00 local, after the Operations runs (after_role)."),
    _role_cap("economy_pass_local", ValueType("str", bounds=(5, 5)),
              "The economy pass runs on the wrong slot or on none, and the account economy goes unread for a day.",
              "07:30: the morning Operations slot adds the economy pass."),
    _role_cap("alarm_runs", ValueType("bool"),
              "Off: an alarm waits for the next scheduled run, up to 12 hours.",
              "Operations runs on alarms between its two slots (v3.2)."),
    _role_cap("alarm_runs_per_day", ValueType("int", bounds=(0, 48)),
              "Too many alarm runs a day spend without new readings; too few leave alarms waiting for a slot.",
              "2 a day (OPS_ROLE_DIAGNOSE_STARVED_AT_FOUR_RUNS, 2026-11-02); advisory caps do not refuse incident runs."),
    _role_cap("alarm_runs_per_alarm_per_day", ValueType("int", bounds=(0, 48)),
              "A flapping alarm earns a run on each ring and spends without a new reading.",
              "1 run per alarm key a day; an alarm that gets worse is a new key (ALARM_WORSE_SEP)."),
    _role_cap("alarm_run_gap_s", ValueType("int", bounds=(60, 86400)),
              "Alarm runs back to back read the same state twice; a gap too long leaves a new alarm waiting.",
              "3600 s between two alarm runs of a role (role_launch review W, W1)."),
    Declaration("role_schedule.alarm_worse",
                ValueType("list", bounds=(0, 32),
                          item=ValueType("map", keys=("match", "factor"),
                                         fields=(("match", ValueType("str", bounds=(1, 120))),
                                                 ("factor", ValueType("float", bounds=(1.0, 100.0)))),
                                         required=("match", "factor"))), 3,
                "A repeated alarm is told again while nothing got worse, or one that doubled stays silent.",
                "Factor 2 for long_helper, idle_full_queue, seat_declined and dead alarms (dispatcher.alarm_worse).",
                "role-caps", "src/RimMandrake/rimflow/dispatcher_schedule.json", ("alarm_worse",)),
    # Step 8 (account-plan, group 3, last): the account plan previously stored in ~/.local/state/rimmandrake/account_plan/plan.json.
    # Note: floor_pct (>= 1.0), last_account_floor_pct (>= 2.0) and account_end.emergency_pct (>= 1.0) keep code-defined
    # machine-safety brake floors (the Conductor, 2026-11-30); the store's value may only be stricter.
    Declaration("account_plan.rev", ValueType("int", bounds=(0, 1_000_000)), 3,
                "Resetting plan revision breaks published-decision freshness checks and undo revision addressing.",
                "new_run_gate compares decision.json rev against plan rev so every plan change binds at once.",
                "account-plan", "account_plan/plan.json", ("rev",)),
    Declaration("account_plan.accounts",
                ValueType("map", bounds=(1, 32), key_type=ValueType("str", bounds=(1, 64)),
                          item=ValueType("map", keys=("kind", "lent"),
                                         fields=(("kind", ValueType("str", bounds=(1, 16))),
                                                 ("lent", ValueType("bool"))),
                                         required=("kind",))), 3,
                "Dropping or misclassifying an account blinds the plan to its leave line or stops switches; an "
                "account lent to us read as our own is drawn before the owned ones.",
                "account_plan requires every account to declare its kind so leave lines and switches bind. `lent` "
                "(./acct account lend) is the one home of the lent set since "
                "RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS retired slot_allocator.lent_accounts.",
                "account-plan", "account_plan/plan.json", ("accounts",)),
    Declaration("account_plan.steps",
                ValueType("list", bounds=(1, 100), item=ValueType(
                    "map",
                    keys=("name", "use", "leave", "schedule", "warn", "until", "when", "from", "ends",
                          "ends_at_reset_of", "keep_window", "reserve_for", "why", "by"),
                    fields=(
                        ("name", ValueType("str", bounds=(1, 128))),
                        ("use", ValueType("str", bounds=(1, 64))),
                        ("leave", ValueType("scalar")),
                        ("schedule", ValueType("str", bounds=(1, 1000), nullable=True)),
                        ("warn", ValueType("float", bounds=(0.0, 100.0), nullable=True)),
                        ("until", ValueType("str", bounds=(1, 500), nullable=True)),
                        ("when", ValueType("str", bounds=(1, 500), nullable=True)),
                        ("from", ValueType("str", bounds=(1, 64), nullable=True)),
                        ("ends", ValueType("str", bounds=(1, 64), nullable=True)),
                        ("ends_at_reset_of", ValueType("str", bounds=(1, 64), nullable=True)),
                        ("keep_window", ValueType("str", bounds=(1, 128), nullable=True)),
                        ("reserve_for", ValueType("str", bounds=(1, 128), nullable=True)),
                        ("why", ValueType("str", bounds=(0, 4000), nullable=True)),
                        ("by", ValueType("str", bounds=(0, 128), nullable=True)),
                    ),
                    required=("name", "use", "leave"),
                )), 3,
                "Wrong step order, leave line or schedule switches onto a spent account or stops the fleet early.",
                "The account plan steps decide every account's leave line, schedule, window and next-account order.",
                "account-plan", "account_plan/plan.json", ("steps",)),
    Declaration("account_plan.holds",
                ValueType("list", bounds=(0, 100), item=ValueType(
                    "map",
                    keys=("id", "at", "ends", "why"),
                    fields=(
                        ("id", ValueType("str", bounds=(1, 64))),
                        ("at", ValueType("str", bounds=(1, 64))),
                        ("ends", ValueType("str", bounds=(1, 64))),
                        ("why", ValueType("str", bounds=(0, 4000), nullable=True)),
                    ),
                    required=("id", "at", "ends"),
                )), 3,
                "Losing an active hold lets an automatic pass switch accounts during an operator hold.",
                "acct hold writes a dated hold that makes the timed pass passive until its end time.",
                "account-plan", "account_plan/plan.json", ("holds",)),
    Declaration("account_plan.pins",
                ValueType("list", bounds=(0, 100), item=ValueType(
                    "map",
                    keys=("account", "at", "ends", "why"),
                    fields=(
                        ("account", ValueType("str", bounds=(1, 64))),
                        ("at", ValueType("str", bounds=(1, 64))),
                        ("ends", ValueType("str", bounds=(1, 64))),
                        ("why", ValueType("str", bounds=(0, 4000), nullable=True)),
                    ),
                    required=("account", "at", "ends"),
                )), 3,
                "Losing an active pin allows rescue switches to leave an account the operator pinned live.",
                "acct pin prevents rescue switches off the pinned account until its expiry.",
                "account-plan", "account_plan/plan.json", ("pins",)),
    Declaration("account_plan.requests",
                ValueType("list", bounds=(0, 100), item=ValueType(
                    "map",
                    keys=("to", "at", "ends", "now", "why"),
                    fields=(
                        ("to", ValueType("str", bounds=(1, 64))),
                        ("at", ValueType("str", bounds=(1, 64))),
                        ("ends", ValueType("str", bounds=(1, 64))),
                        ("now", ValueType("bool")),
                        ("why", ValueType("str", bounds=(0, 4000), nullable=True)),
                    ),
                    required=("to", "at", "ends"),
                )), 3,
                "Dropping a switch request ignores an operator order to move to a requested account.",
                "acct switch records a dated switch request checked once against the switcher log.",
                "account-plan", "account_plan/plan.json", ("requests",)),
    Declaration("account_plan.machines",
                ValueType("map", bounds=(0, 16), key_type=ValueType("str", bounds=(1, 64)),
                          item=ValueType("map", keys=("ssh",),
                                         fields=(("ssh", ValueType("str", bounds=(1, 128))),),
                                         required=("ssh",))), 3,
                "Dropping a follower machine stops sending account notices and switches to that machine.",
                "Listed machines receive notices and account-end switches each pass (Guardian).",
                "account-plan", "account_plan/plan.json", ("machines",)),
    Declaration("account_plan.ledger_item", ValueType("str", bounds=(0, 200), nullable=True), 3,
                "Losing the ledger item stops flushing owner-authority account plan notes to the ledger.",
                "flush_ledger posts owner-authority account plan changes to the configured rimflow item.",
                "account-plan", "account_plan/plan.json", ("ledger_item",)),
    Declaration("account_plan.numbers.floor_pct", ValueType("float", bounds=(1.0, 100.0)), 3,
                "A leave line under 1% exhausts an account to 0% where every window and helper errors.",
                "Machine-safety brake floor (the Conductor, 2026-11-30): floor_pct >= 1.0; store may only be stricter.",
                "account-plan", "account_plan/plan.json", ("numbers", "floor_pct"),
                rules=("account_plan.reset_day_line_above_floor",)),
    Declaration("account_plan.numbers.last_account_floor_pct", ValueType("float", bounds=(2.0, 100.0)), 3,
                "Exhausting the last live account below 2% leaves no room to save and stop before 0%.",
                "Machine-safety brake floor (the Conductor, 2026-11-30): last_account_floor_pct >= 2.0; store may only be stricter.",
                "account-plan", "account_plan/plan.json", ("numbers", "last_account_floor_pct")),
    Declaration("account_plan.numbers.blind_pct", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Treating an unreadable near-empty meter as healthy lets runs exhaust an account to 0%.",
                "account_plan treats an unmeasured reading at or under blind_pct (1%) as empty.",
                "account-plan", "account_plan/plan.json", ("numbers", "blind_pct")),
    Declaration("account_plan.numbers.entry_margin_pct", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Switching onto an account inside its warning zone immediately triggers warnings and churn.",
                "Owner card 2026-10-28 (soft line then hard stop): require 2 points above warning line before entry.",
                "account-plan", "account_plan/plan.json", ("numbers", "entry_margin_pct")),
    Declaration("account_plan.numbers.switch_cost_pts", ValueType("float", bounds=(0.0, 1000.0)), 3,
                "A too-low switch cost triggers churn switches that kill live runs and lose prompt caches.",
                "Measured 2026-11-18: one switch with 9 live runs cost 4.73M weighted tokens in cache misses; 3 pts weight.",
                "account-plan", "account_plan/plan.json", ("numbers", "switch_cost_pts")),
    Declaration("account_plan.numbers.idle_weight", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Wrong idle weight distorts forecast comparisons between erased points and stopped fleet time.",
                "Plan week-ahead cost weights idle points at 1 beside erased points and switches.",
                "account-plan", "account_plan/plan.json", ("numbers", "idle_weight")),
    Declaration("account_plan.numbers.evening_share_pct", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Hidden evening reserves distort effective leave lines if kept in prose instead of data.",
                "Stored explicitly as 0% data rather than prose per account-plan boundary specification.",
                "account-plan", "account_plan/plan.json", ("numbers", "evening_share_pct")),
    Declaration("account_plan.numbers.request_default_h", ValueType("float", bounds=(0.0, 168.0)), 3,
                "A switch request with no expiry outlives its reason and switches accounts unexpectedly later.",
                "Default 24 h lifetime bounds non-immediate switch requests.",
                "account-plan", "account_plan/plan.json", ("numbers", "request_default_h")),
    Declaration("account_plan.numbers.rescue.drain_h", ValueType("float", bounds=(0.0, 2000.0), nullable=True), 3,
                "Too long blocks starts behind one stuck run; null forces rescues to wait for an idle pass.",
                "Measured 2026-11-20 over 724 runs: p50 24 min, p95 122 min; 2 h bounds rescue and high-line drains.",
                "account-plan", "account_plan/plan.json", ("numbers", "rescue", "drain_h")),
    Declaration("account_plan.numbers.forecast.burn_window_h", ValueType("float", bounds=(0.0, 168.0)), 3,
                "A too-short burn window misreads one busy hour as the whole week's burn rate.",
                "24 h rolling burn sample smooths forecast and rescue decisions.",
                "account-plan", "account_plan/plan.json", ("numbers", "forecast", "burn_window_h")),
    Declaration("account_plan.numbers.forecast.step_min", ValueType("float", bounds=(0.0, 1440.0)), 3,
                "Too coarse misses reset boundaries; too fine slows status and forecast commands.",
                "30 min simulation step keeps status and forecast under 1 second.",
                "account-plan", "account_plan/plan.json", ("numbers", "forecast", "step_min")),
    Declaration("account_plan.numbers.reset_day.hours", ValueType("float", bounds=(0.0, 168.0)), 3,
                "Wrong reset-day window drops lines too early or leaves expiring allowance unused before reset.",
                "Owner ruling: on the day of an account reset (24 h window), lift flat reserve lines to floor.",
                "account-plan", "account_plan/plan.json", ("numbers", "reset_day", "hours")),
    Declaration("account_plan.numbers.reset_day.accounts",
                ValueType("list", bounds=(0, 32), item=ValueType("str", bounds=(1, 64))), 3,
                "Including a lent account in reset-day lift violates its owner reserve; omitting strands quota.",
                "Lists accounts eligible for reset-day floor lift while keeping lent accounts at their line.",
                "account-plan", "account_plan/plan.json", ("numbers", "reset_day", "accounts")),
    Declaration("account_plan.numbers.reset_day.line",
                ValueType("map", bounds=(1, 8), key_type=ValueType("str", bounds=(1, 16)), item=ValueType("scalar")), 3,
                "Wrong reset-day target either strands expiring quota or drains a primary account below its floor.",
                "Reset-day rule lowers meter accounts to 0 and primary accounts to floor unless dated/scheduled.",
                "account-plan", "account_plan/plan.json", ("numbers", "reset_day", "line"),
                rules=("account_plan.reset_day_line_above_floor",)),
    Declaration("account_plan.numbers.burn_mode.window_h", ValueType("float", bounds=(0.0, 168.0)), 3,
                "Wrong burn-mode window raises pace too early or misses expiring allowance on reset day.",
                "Owner words: on the day of an account reset (24 h window).",
                "account-plan", "account_plan/plan.json", ("numbers", "burn_mode", "window_h")),
    Declaration("account_plan.numbers.burn_mode.min_at_risk_pts", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Too small turns Burn Mode on for noise within the meter's 1-point rounding grain.",
                "Meter reads whole points (~2 pt uncertainty over 24 h); 5 pts minimum avoids noise triggers.",
                "account-plan", "account_plan/plan.json", ("numbers", "burn_mode", "min_at_risk_pts")),
    Declaration("account_plan.numbers.burn_mode.max_load_per_core", ValueType("float", bounds=(0.0, 20.0)), 3,
                "Raising pace on an overloaded machine causes flaky timing checks and ENOMEM.",
                "Measured 2026-11-24: load 41-64 on 14 cores (2.9-4.6/core) broke tests; 1.5/core caps raises.",
                "account-plan", "account_plan/plan.json", ("numbers", "burn_mode", "max_load_per_core")),
    Declaration("account_plan.numbers.account_end.warn_pct", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Too low leaves live runs no time to save notes and publish before hitting the leave line.",
                "Account-end brake: warn live runs at 2% left under normal burn.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "warn_pct")),
    Declaration("account_plan.numbers.account_end.warn_fast_pct", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Under fast or stale burn, warning too late leaves runs unable to finish saving before 1%.",
                "Account-end brake: raise warning to 3% when burn is fast, stale or unknown.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "warn_fast_pct")),
    Declaration("account_plan.numbers.account_end.emergency_pct", ValueType("float", bounds=(1.0, 100.0)), 3,
                "Emergency pause under 1% allows live runs to exhaust the account to 0% before switching.",
                "Machine-safety brake floor (the Conductor, 2026-11-30): emergency_pct >= 1.0; store may only be stricter.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "emergency_pct")),
    Declaration("account_plan.numbers.account_end.emergency_max_line", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Running emergency termination on a high reserve line kills runs needlessly far from 0%.",
                "Accounts with leave line <= 10% have an emergency step; higher lines use bounded drain.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "emergency_max_line")),
    Declaration("account_plan.numbers.account_end.save_need_min", ValueType("float", bounds=(0.0, 120.0)), 3,
                "Underestimating save time triggers warnings too late for runs to write notes and publish.",
                "Measured 2026-11-24: 17 of 19 save orders ended p50 5.0 min, p90 9.5 min; 10 min sizes warning.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "save_need_min")),
    Declaration("account_plan.numbers.account_end.burn_window_min", ValueType("float", bounds=(0.0, 1440.0)), 3,
                "A burn window that is too short or too long mis-sizes the warning line and emergency pause.",
                "45 min recent burn slope sizes account-end warning and pause timing.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "burn_window_min")),
    Declaration("account_plan.numbers.account_end.burn_min_span_min", ValueType("float", bounds=(0.0, 1440.0)), 3,
                "Computing burn slope over a tiny span magnifies 1-point meter jitter into false fast/slow rates.",
                "Require at least 10 min of measured span before trusting the burn slope.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "burn_min_span_min")),
    Declaration("account_plan.numbers.account_end.stale_min", ValueType("float", bounds=(0.0, 1440.0)), 3,
                "Using a stale burn rate from before load changed under-sizes the warning and pause.",
                "Readings older than 20 min read stale and use conservative safe values.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "stale_min")),
    Declaration("account_plan.numbers.account_end.poll_min", ValueType("float", bounds=(0.0, 60.0)), 3,
                "Polling too slowly near the leave line lets an account burn past 1% unseen.",
                "0.5 min (30 s) poll cadence inside the account-end warning zone.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "poll_min")),
    Declaration("account_plan.numbers.account_end.pause_share", ValueType("float", bounds=(0.0, 1.0)), 3,
                "Too large a pause share before emergency switch risks hitting 0% during the pause.",
                "0.2 share of remaining time to zero keeps chance of hitting 0% under 10%.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "pause_share")),
    Declaration("account_plan.numbers.account_end.pause_from_pct", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Overestimating remaining percentage at emergency pause makes the pause dangerously long.",
                "0.5% conservative headroom estimate accounts for whole-point meter rounding at 1%.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "pause_from_pct")),
    Declaration("account_plan.numbers.account_end.pause_max_s", ValueType("float", bounds=(0.0, 86400.0)), 3,
                "An unbounded emergency pause lets live runs hit 0% before the switch fires.",
                "180 s upper bound on emergency pause before switching.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "pause_max_s")),
    Declaration("account_plan.numbers.account_end.pause_min_s", ValueType("float", bounds=(0.0, 86400.0)), 3,
                "Zero pause gives live runs no chance to record their LEFT OPEN checkpoint note.",
                "20 s minimum emergency pause when burn is fast or stale.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "pause_min_s")),
    Declaration("account_plan.numbers.account_end.clear_pct", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Clearing account-end state too close to the line causes repeated warning churn.",
                "Clear warning/end state once level rises to 5% or above.",
                "account-plan", "account_plan/plan.json", ("numbers", "account_end", "clear_pct")),
    Declaration("account_plan.numbers.fresh.near_pct", ValueType("float", bounds=(0.0, 100.0)), 3,
                "Too narrow skips freshness checks near the warning line; too wide polls unnecessarily far away.",
                "Check meter freshness within 3 points of the warning line before admitting work.",
                "account-plan", "account_plan/plan.json", ("numbers", "fresh", "near_pct")),
    Declaration("account_plan.numbers.fresh.max_age_min", ValueType("float", bounds=(0.0, 1440.0)), 3,
                "Acting on a reading older than the timer beat near the line misses exhaustion.",
                "6 min max reading age near the warning line matches the 5 min timed pass beat.",
                "account-plan", "account_plan/plan.json", ("numbers", "fresh", "max_age_min")),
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


_SAID_UNKNOWN = set()       # (setting, field) that this process has named on stderr


def _readable(d, value):
    """The one check of a STORED value for a reader. A field that this code's declaration does not name came from newer code:
    the value stands with the field in it, and stderr names the field once per process. A writer refuses it (_validate), so
    older code never drops the field. Danger guarded: on 2026-12-30 one new optional field in account_plan.steps made the
    account plan unreadable for every frozen tool copy and every clone behind main, and their gates sent the jobs."""
    unknown = []
    value = d.value_type.checked(value, unknown)
    new = sorted({(d.name, field) for field in unknown} - _SAID_UNKNOWN)
    if new:
        _SAID_UNKNOWN.update(new)
        print(f"control_settings: {d.name} has field(s) {', '.join(f for _, f in new)} that this copy of the code does not "
              f"know ({HERE}); every other field is read", file=sys.stderr)
    return value


def _decode(d, row):
    try:
        return _readable(d, json.loads(row["value"], object_pairs_hook=_unique_keys))
    except (ValueError, TypeError, OverflowError) as exc:
        raise SettingUnreadable(f"{d.name}: invalid stored value {row['value']!r}: {exc}") from exc


def _owner_holds_from_switches(conn):
    owner_sw = conn.execute(
        "SELECT scope, date, said, why, extra, act FROM switches WHERE layer='owner' AND scope LIKE 'mod:%' "
        "ORDER BY scope").fetchall()
    val = []
    for sr in owner_sw:
        item = {"mod": sr["scope"][4:], "date": sr["date"] or "", "said": sr["said"] or sr["why"]}
        if sr["extra"]:
            try:
                ex = json.loads(sr["extra"], object_pairs_hook=_unique_keys)
            except (ValueError, TypeError) as exc:
                raise SettingUnreadable(f"owner_holds.mods: invalid switches.extra for {sr['scope']}: {exc}") from exc
            if not isinstance(ex, dict):
                raise SettingUnreadable(
                    f"owner_holds.mods: invalid switches.extra for {sr['scope']}: expected JSON object")
        else:
            ex = {}
        if ex.get("design_allowed"):
            item["design_allowed"] = ex["design_allowed"]
        val.append(item)
    return val


def _stored(d, conn):
    if d.name in SETTING_ALIASES:
        source, factor = SETTING_ALIASES[d.name]
        return _stored(_declaration(source), conn) * factor
    if _settings_table(conn):
        row = conn.execute("SELECT value FROM settings WHERE name=?", (d.name,)).fetchone()
        if row is not None:
            if d.name == "owner_holds.mods":
                return _owner_holds_from_switches(conn)
            return _decode(d, row)
    raise _missing(d)


def _stored_many(decls, conn):
    """Read and validate one batch, resolving aliases from the same canonical rows and revision."""
    if not decls:
        return {}, 0
    sources = {SETTING_ALIASES.get(d.name, (d.name, 1))[0] for d in decls}
    rows = {}
    if _settings_table(conn):
        rows = {row["name"]: row for row in conn.execute(
            "SELECT name, value, rev FROM settings WHERE name IN (%s)" % ",".join("?" * len(sources)),
            sorted(sources))}
    decoded, values = {}, {}
    for d in decls:
        source, factor = SETTING_ALIASES.get(d.name, (d.name, 1))
        declaration = _declaration(source)
        if source not in rows:
            raise _missing(declaration)
        if source not in decoded:
            decoded[source] = (_owner_holds_from_switches(conn) if source == "owner_holds.mods"
                               else _decode(declaration, rows[source]))
        values[d.name] = decoded[source] * factor if d.name in SETTING_ALIASES else decoded[source]
    return values, max(int(row["rev"]) for row in rows.values())


def setting(name, p=None, *, conn=None):
    """Read a named value afresh, or read it on the caller's existing transaction. On SteveDesktop (or when
    RM_CONTROL_SNAPSHOT is set), reads from Archmagi's pushed snapshot copy and stops on stale/missing copy."""
    d = _declaration(name)
    if name in SETTING_ALIASES:
        source, factor = SETTING_ALIASES[name]
        return setting(source, p=p, conn=conn) * factor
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
    expected = _validate(expected, read=True)
    for name, value in expected.items():
        try:
            current = setting(name, conn=conn)
        except SettingMissing as exc:
            return str(exc)
        if _json(current) != _json(value):
            return f"{name} changed from {_json(value)} to {_json(current)}. Read settings and decide again."
    return None


def _validate(values, *, text=False, decls=None, read=False):
    """The values under their canonical names, each checked. read: they were read from the store, by _readable's rule."""
    if not isinstance(values, Mapping) or not values:
        raise C.Refused("give at least one setting name and value")
    reg = DECLARATIONS if decls is None else decls
    result = {}
    for name, value in values.items():
        d = _lookup(name, reg, "setting")
        try:
            checked = d.value_type.parse(value) if text else _readable(d, value) if read else d.value_type.checked(value)
            source, factor = SETTING_ALIASES.get(name, (name, 1))
            if source not in reg:
                source, factor = name, 1
            if factor != 1:
                if checked % factor:
                    raise ValueError("the presence duration must be whole minutes")
                checked //= factor
            checked = _readable(reg[source], checked) if read else reg[source].value_type.checked(checked)
            if source in result and result[source] != checked:
                raise ValueError("conflicting writes to the same presence duration")
            result[source] = checked
        except (ValueError, TypeError, OverflowError) as exc:
            raise C.Refused(f"{name}={value!r} requires {d.value_type.allowed()}: {exc}") from exc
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


def _write(conn, changes, why, *, owner_said=None, by_card=None, per_ruling=None, undoes=None,
           imported=None, idem=None, now=None, decls=None, check_rules=True):
    if imported:
        changes = {name: value for name, value in changes.items() if name not in SETTING_ALIASES}
    changes = _validate(changes, decls=decls)
    before = {} if imported else {name: setting(name, conn=conn) for name in changes}
    if check_rules:
        _check_rules(conn, changes)
    kind = "import" if imported else "undo" if undoes else "set"
    act = C._act(conn, kind, f"{SCOPE}:{imported}" if imported else SCOPE, before, changes, why,
                 owner_said=owner_said, by_card=by_card, per_ruling=per_ruling, undoes=undoes,
                 idem=(f"settings-import:{imported}" if imported else idem), now=now)
    if imported:
        conn.executemany("INSERT INTO settings (value, rev, act, name) VALUES (?,?,?,?)",
                         [(_json(value), act["rev"], act["id"], name) for name, value in changes.items()])
    else:
        conn.executemany("UPDATE settings SET value=?, rev=?, act=? WHERE name=?",
                         [(_json(value), act["rev"], act["id"], name) for name, value in changes.items()])
    # Existing physical aliases serve deployed older readers. They are derived mirrors, never separate controls.
    for alias, (canonical, factor) in SETTING_ALIASES.items():
        if canonical in changes:
            conn.execute("UPDATE settings SET value=?,rev=?,act=? WHERE name=?",
                         (_json(changes[canonical] * factor), act["rev"], act["id"], alias))
    return act


def set_values(values, why, *, expected_rev=None, owner_said=None, by_card=None, per_ruling=None, idem=None, p=None):
    """Validate and change an existing set of rows in one act."""
    if not isinstance(why, str) or not why.strip():
        raise C.Refused('--why is required. Give the reason with --why "..." and retry.')
    if isinstance(values, dict) and "owner_holds.mods" in values:
        raise C.Refused("owner_holds.mods lives in the store's owner layer; use "
                        "python3 src/RimMandrake/rimflow/mod_owner_hold.py hold|lift")
    import control_snapshot as SNAP
    if p is None and SNAP.use_snapshot():
        # SteveDesktop's readers read Archmagi's copy only: a row written to the local db would change nothing they read
        raise C.Refused("this machine reads Archmagi's copy of the store, so a write here changes nothing: set it on "
                        "Archmagi (ssh archmagi-wsl, then ./pipe set ... in ~/rm/dispatch)")
    changes = _validate(values)
    with C.txn(p) as conn:
        _check_revision(conn, expected_rev)
        act = _write(conn, changes, why, owner_said=owner_said, by_card=by_card, per_ruling=per_ruling, idem=idem)
    SNAP.notify_act(p)
    return act


def undo_in_transaction(conn, act, why, *, owner_said=None, by_card=None, per_ruling=None, now=None):
    """Invert a set or undo through the same validation and serialization as a set."""
    for name, after in json.loads(act["after"]).items():
        if name == "owner_holds.mods":
            raise C.Refused("owner_holds.mods lives in the store's owner layer; use "
                            "python3 src/RimMandrake/rimflow/mod_owner_hold.py hold|lift")
        if name in SETTING_ALIASES:
            canonical, _ = SETTING_ALIASES[name]
            raise C.Refused(f"{name} is a compatibility alias of {canonical}; "
                            f"use pipe set {canonical} to restore the presence duration.")
        current = setting(name, conn=conn)
        row = conn.execute("SELECT act FROM settings WHERE name=?", (name,)).fetchone()
        if row is None:
            raise C.Refused(f"{name} has no physical setting row; read pipe settings before restoring a value.")
        latest = row["act"]
        if latest != act["id"] or _json(current) != _json(_validate({name: after})[name]):
            raise C.Refused(f"{name} is no longer at {act['id']} (current act {latest}). "
                            "Read pipe log and use pipe set to restore an older value.")
    return _write(conn, json.loads(act["before"]), why, owner_said=owner_said, by_card=by_card,
                  per_ruling=per_ruling, undoes=act["id"], now=now)


def _strip_doc_keys(value):
    """Strip inline `_`-prefixed JSON documentation keys when importing settings maps from files."""
    if isinstance(value, dict):
        return {k: _strip_doc_keys(v) for k, v in value.items() if not str(k).startswith("_")}
    if isinstance(value, list):
        return [_strip_doc_keys(v) for v in value]
    return value


def _source_value(raw, key):
    for i, part in enumerate(key):
        if part == "*" and isinstance(raw, list):
            rest = key[i + 1:]
            found = {}
            for item in raw:
                if isinstance(item, dict) and isinstance(item.get("name"), str):
                    try:
                        found[item["name"]] = _source_value(item, rest)
                    except KeyError:
                        continue
            if not found:
                raise KeyError(".".join(key))
            return found
        if not isinstance(raw, dict) or part not in raw:
            raise KeyError(".".join(key))
        raw = raw[part]
    return _strip_doc_keys(raw)


def _source_json(path):
    try:
        with path.open(encoding="utf-8") as f:
            value = json.load(f, object_pairs_hook=_unique_keys)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path} must hold a JSON object")
    return value


def _resolve_source_path(source, root=None):
    """Resolve a declaration source path. `account_plan/plan.json` lives in account_plan.plan_dir() when root is None."""
    if root is None and source == "account_plan/plan.json":
        import account_plan as AP
        return AP.plan_dir() / "plan.json"
    return Path(REPO if root is None else root) / source


def _clean_numbers(obj):
    if isinstance(obj, dict):
        return {k: _clean_numbers(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_numbers(v) for v in obj]
    if isinstance(obj, float) and obj.is_integer():
        return int(obj)
    return obj


_OPTIONAL_SOURCE_DEFAULTS = {
    ("account_plan/plan.json", ("machines",)): {},
    ("account_plan/plan.json", ("ledger_item",)): None,
    # Seat window model and effort (RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH): Conductor and Messenger.
    ("src/RimMandrake/rimflow/dispatcher_schedule.json", ("seats", "BENCH", "model")): "claude-fable-5-2",
    ("src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_windows", "conductor", "effort")): "medium",
    ("src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_windows", "messenger", "model")): "sonnet",
    ("src/RimMandrake/rimflow/dispatcher_schedule.json", ("seat_windows", "messenger", "effort")): "low",
    # Every other role's model and effort (RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE): ROLE_SEEDS.
    **{(_SCHED, ("role_models", r, field)): seed[i] for r, seed in ROLE_SEEDS.items()
       for i, field in enumerate(("model", "effort"))},
}


def migrate(step, *, root=None, p=None):
    """Import the exact named step, atomically and once. Returns (act, already_imported)."""
    _lookup(step, STEPS, "migration step")
    declarations = [d for d in DECLARATIONS.values() if d.step == step]
    if not declarations:
        raise C.Refused(f"{step} declares no setting")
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
                    sources[d.source] = _source_json(_resolve_source_path(d.source, root))
                try:
                    values[d.name] = _source_value(sources[d.source], d.key)
                except KeyError:
                    opt_key = (d.source, d.key)
                    if opt_key in _OPTIONAL_SOURCE_DEFAULTS:
                        values[d.name] = _OPTIONAL_SOURCE_DEFAULTS[opt_key]
                    else:
                        raise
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


def unmigrate(step, *, root=None, p=None):
    """Write the store's current values for `step` back into its old source file form (Group 3 undo path)."""
    _lookup(step, STEPS, "migration step")
    decls = [d for d in DECLARATIONS.values() if d.step == step]
    if not decls:
        raise C.Refused(f"{step} declares no setting")
    vals = read_snapshot([d.name for d in decls], p=p)
    by_source = {}
    for d in decls:
        by_source.setdefault(d.source, []).append(d)
    restored = {}
    for src, src_decls in sorted(by_source.items()):
        target = _resolve_source_path(src, root)
        pre_store = target.with_name(target.name + ".pre-store")
        if pre_store.is_file():
            doc = _source_json(pre_store)
        elif target.is_file():
            doc = _source_json(target)
        else:
            doc = {"schema": 1} if src == "account_plan/plan.json" else {}
        for d in src_decls:
            v = vals[d.name]
            if src == "account_plan/plan.json":
                if d.key == ("ledger_item",) and v is None:
                    doc.pop("ledger_item", None)
                    continue
                if d.key[0] == "numbers":
                    v = _clean_numbers(v)
            _set_nested(doc, d.key, v)
        if src == "account_plan/plan.json":
            doc["schema"] = 1
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(target.parent))
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, str(target))
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        restored[src] = sorted(d.name for d in src_decls)
    return restored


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
    """Show declared settings and their act provenance from a single SQLite snapshot. On SteveDesktop (no `p`) they
    come from Archmagi's pushed copy, the one its readers read (copy_settings)."""
    decls = [_declaration(name)] if name is not None else sorted(DECLARATIONS.values(), key=lambda d: (d.group, d.name))
    if p is None:
        import control_snapshot as SNAP
        if SNAP.use_snapshot():
            return copy_settings(decls, SNAP)
    try:
        with closing(C.read(p, timeout=READ_WAIT_S)) as conn:
            conn.execute("BEGIN")
            rows = {}
            if _settings_table(conn):
                rows = {r["name"]: r for r in conn.execute(
                    "SELECT s.name, s.value, s.act, s.rev, a.who, a.at, a.at_pacific, a.why "
                    "FROM settings s LEFT JOIN acts a ON a.id=s.act AND a.rev=s.rev")}
            owner_holds_live = _owner_holds_from_switches(conn)
            owner_act = conn.execute(
                "SELECT id, rev, who, at, at_pacific, why FROM acts "
                "WHERE kind IN ('hold', 'lift', 'allow_design') AND scope LIKE 'mod:%' "
                "ORDER BY rev DESC LIMIT 1").fetchone()
            lines = [f"settings at revision {C.rev(conn)}"]
            for d in decls:
                if d.name in SETTING_ALIASES:
                    source, factor = SETTING_ALIASES[d.name]
                    lines.append(f"{d.name} -> {source} (unit factor {factor}); read pipe settings {source}")
                    continue
                row = rows.get(d.name)
                if row is None:
                    lines.append(str(_missing(d)))
                elif row["why"] is None:
                    raise SettingUnreadable(f"{d.name}: no matching act for {row['act']} at revision {row['rev']}")
                else:
                    val = _decode(d, row)
                    who, at, at_pac, why_s, act_id, rev_n = (
                        row["who"], row["at"], row["at_pacific"], row["why"], row["act"], row["rev"])
                    if d.name == "owner_holds.mods":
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


def copy_settings(decls, SNAP):
    """-> `pipe settings` lines read from SteveDesktop's copy of Archmagi's store, the copy every reader there reads.
    SteveDesktop's own control.db keeps settings rows that nobody reads; showing them answered with a stale revision
    and MISSING rows (measured 2026-12-09: local revision 45 against the copy's 878). The copy carries values, not
    acts: who set a row and why is read on Archmagi. A stale or missing copy raises SettingUnreadable, as for readers."""
    doc = SNAP.read_copy()
    lines = ["settings from Archmagi's copy at revision %d, sent %s: the copy this machine's readers read (who and why: "
             "./pipe settings on Archmagi)" % (doc["rev"], doc.get("sent_at_utc") or doc["sent_at"])]
    for d in decls:
        if d.name in SETTING_ALIASES:
            source, factor = SETTING_ALIASES[d.name]
            lines.append(f"{d.name} -> {source} (unit factor {factor}); read pipe settings {source}")
            continue
        if d.name not in doc["settings"]:
            lines.append(str(_missing(d)))
            continue
        try:
            val = _readable(d, doc["settings"][d.name])
        except (ValueError, TypeError, OverflowError) as exc:
            lines.append(f"{d.name}: UNREADABLE in the copy: {exc}")
            continue
        lines.append(f"{d.name} = {_json(val)} | copy r{doc['rev']}")
    return lines

def _set_nested(target, key, value):
    cur = target
    for i, part in enumerate(key[:-1]):
        if part == "*" and isinstance(cur, list) and isinstance(value, dict):
            rest = key[i + 1:]
            for item in cur:
                if not isinstance(item, dict):
                    continue
                if item.get("name") in value:
                    _set_nested(item, rest, value[item["name"]])
                elif len(rest) == 1:
                    item.pop(rest[0], None)
            return
        nxt = cur.get(part)
        if not isinstance(nxt, dict) and not (isinstance(nxt, list) and key[i + 1] == "*"):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[key[-1]] = value


def _snapshot_values(names, SNAP, doc):
    canonical = [SETTING_ALIASES.get(name, (name, 1))[0] for name in names]
    read = SNAP.snapshot_settings(canonical, doc=doc)
    return {name: read[source] * factor if name in SETTING_ALIASES else read[source]
            for name in names for source, factor in [SETTING_ALIASES.get(name, (name, 1))]}


def read_snapshot(names, p=None, *, with_rev=False):
    """Read several declared settings in one SQLite snapshot transaction (or from SteveDesktop's pushed copy)."""
    decls = [_declaration(n) for n in names]
    if p is None:
        import control_snapshot as SNAP
        if SNAP.use_snapshot():
            doc = SNAP.read_copy()
            vals = _snapshot_values(names, SNAP, doc)
            if not with_rev:
                return vals
            return vals, int(doc.get("rev") or 0)
    try:
        with closing(C.read(p, timeout=READ_WAIT_S)) as db:
            db.execute("BEGIN")
            vals, revision = _stored_many(decls, db)
            return (vals, revision) if with_rev else vals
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
            vals = read_snapshot([d.name for d in decls], p=p)
            for d in decls:
                _set_nested(out, d.key, vals[d.name])
            return out
    try:
        with closing(C.read(p, timeout=READ_WAIT_S)) as db:
            db.execute("BEGIN")
            vals, _ = _stored_many(decls, db)
            for d in decls:
                _set_nested(out, d.key, vals[d.name])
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
    sources = {}
    to_seed = []
    for step in sorted(decls_by_step, key=lambda s: (STEPS.get(s, 99), s)):
        step_decls = decls_by_step[step]
        values = {}
        ok = True
        for d in step_decls:
            if d.source not in sources:
                rel = d.source[len("src/RimMandrake/"):] if d.source.startswith("src/RimMandrake/") else d.source
                fixture = SS.PIPELINE_FIXTURE / rel
                sources[d.source] = _source_json(fixture) if fixture.is_file() else None
            if sources[d.source] is None:
                ok = False
                break
            try:
                values[d.name] = _source_value(sources[d.source], d.key)
            except KeyError:
                ok = False
                break
        if ok and values:
            to_seed.append((step, values))
    if not to_seed:
        return
    owner_holds = None
    with C.txn(p) as conn:
        conn.execute(C.SETTINGS_SCHEMA)
        for step, values in to_seed:
            if C._idem_hit(conn, f"settings-import:{step}"):
                continue
            _write(conn, values, f"fixture seed {step}", imported=step,
                   decls=_PRODUCTION_DECLARATIONS, check_rules=False)
            if "owner_holds.mods" in values:
                owner_holds = values["owner_holds.mods"]
    if owner_holds is not None and seed_owner_holds and not os.environ.get("RM_OWNER_HOLD_FILE"):
        C.import_owner({C.key(h["mod"]): h for h in owner_holds}, p=p)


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
    for path, tree in _python_sources(root, _tracked(root),
                                      ("setting(", "overlay_step(", "read_snapshot(", "control_settings")):
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and (isinstance(node.func, ast.Name) and node.func.id in _SETTING_CALLS
                    or isinstance(node.func, ast.Attribute) and node.func.attr in _SETTING_CALLS):
                yield path
                break


# ---------------------------------------------------------------- restore (the-store-is-restored-from-the-acts-file)

def _replay_alias_restoration(conn, act, before, after):
    """Recognize only empty/null-before restoration of already-derived compatibility values."""
    if act["kind"] != "set" or act["scope"] != SCOPE or not set(after) <= SETTING_ALIASES.keys():
        return False
    if before and (before.keys() != after.keys() or any(value is not None for value in before.values())):
        return False
    for name, value in after.items():
        canonical, factor = SETTING_ALIASES[name]
        source = conn.execute("SELECT value FROM settings WHERE name=?", (canonical,)).fetchone()
        declaration = DECLARATIONS.get(name)
        if source is None or declaration is None or _json(value) != _json(json.loads(source["value"]) * factor):
            return False
        declaration.value_type.checked(value)
    conn.executemany("INSERT INTO settings(name,value,rev,act) VALUES(?,?,?,?) "
                     "ON CONFLICT(name) DO UPDATE SET value=excluded.value,rev=excluded.rev,act=excluded.act",
                     [(name, _json(value), act["rev"], act["id"]) for name, value in after.items()])
    return True


def _materialize_replayed_aliases(conn):
    """Derive current mirror rows after historical exact-before comparisons have all finished."""
    for alias, (canonical, factor) in SETTING_ALIASES.items():
        source = conn.execute("SELECT value,rev,act FROM settings WHERE name=?", (canonical,)).fetchone()
        mirror = conn.execute("SELECT value,rev FROM settings WHERE name=?", (alias,)).fetchone()
        if source is None or mirror is None:
            continue
        value = _json(json.loads(source["value"]) * factor)
        if mirror["value"] != value or mirror["rev"] < source["rev"]:
            conn.execute("UPDATE settings SET value=?,rev=?,act=? WHERE name=?",
                         (value, source["rev"], source["act"], alias))


def _replay_settings(conn, act):
    """Apply one settings act as _write applied it: an import inserts first rows; a set or an undo updates rows whose
    current values equal the act's before. A file that the store could not have written is refused."""
    kind, after, before = act["kind"], json.loads(act["after"]), json.loads(act["before"])
    if kind not in ("import", "set", "undo") or not isinstance(after, dict) or not isinstance(before, dict) or not after:
        raise ValueError(f"settings act {act['id']} is not an import, a set or an undo of a map")
    if _replay_alias_restoration(conn, act, before, after):
        return
    if (kind == "import") != (act["scope"] != SCOPE) or (bool(before) if kind == "import" else before.keys() != after.keys()):
        raise ValueError(f"settings act {act['id']}: {kind} in scope {act['scope']} with keys {sorted(before)}")
    for name, value in sorted(after.items()):
        # Retired settings keep their rows even though their declarations are gone.
        declaration = DECLARATIONS.get(name)
        if declaration is not None:
            try:
                _readable(declaration, value)
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError(f"{name}={value!r} requires {declaration.value_type.allowed()}") from exc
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


SWITCH_COLUMNS = ("scope", "layer", "why", "said", "date", "until", "act", "at_pacific", "who", "extra")
# the fields of a switch row that every switch act gives exactly; an act written before acts carried the whole row
# leaves said, date and extra to be derived, and a later act's record of the row (its before) settles them
_EXACT = ("scope", "layer", "why", "until", "act", "at_pacific", "who")
# the why that control.import_live gave a hold read from mod_owner_hold.json; an act written before acts carried the
# whole row holds the hold's words only after it
OWNER_IMPORT_WHY = "his hold (mod_owner_hold.json): "


def _switch_row(conn, scope, layer):
    row = conn.execute("SELECT * FROM switches WHERE scope=? AND layer=?", (scope, layer)).fetchone()
    return dict(row) if row else None


def _put_switch(conn, row):
    conn.execute("INSERT OR REPLACE INTO switches (%s) VALUES (%s)" % (",".join(SWITCH_COLUMNS),
                                                                      ",".join("?" * len(SWITCH_COLUMNS))),
                 [row.get(k) for k in SWITCH_COLUMNS])


def _legacy_switch_fields(act, after):
    """-> (said, date) of a switch act written before acts carried the whole row: his words, or the words of an
    imported hold after its fixed why; the date in the hold's key, or the act's day."""
    said = act["owner_said"]
    if said is None and after["layer"] == "owner" and act["why"].startswith(OWNER_IMPORT_WHY):
        said = act["why"][len(OWNER_IMPORT_WHY):]
    parts = (act["idem"] or "").split(":")
    date = parts[3] if (len(parts) >= 4 and parts[:2] in (["import", "owner"], ["hold", "owner"])
                        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[3])) else act["at"][:10]
    return said, date


def _same_but_extra_bytes(before, row):
    """True when two switch rows differ only in how their extra JSON text is written (key order, spacing)."""
    if not (isinstance(before, dict) and isinstance(row, dict) and set(before) == set(row)):
        return False
    if any(before[k] != row[k] for k in before if k != "extra"):
        return False
    a, b = before.get("extra"), row.get("extra")
    if not (isinstance(a, str) and isinstance(b, str)):
        return False
    try:
        return json.loads(a) == json.loads(b)
    except ValueError:
        return False


def _check_read(conn, act, scope, layer, before, legacy):
    """An act that read a switch row recorded it as its before. The replayed row must be that row; a row rebuilt from
    an act written before acts carried the whole row takes the recorded row when their exact fields agree."""
    row = _switch_row(conn, scope, layer)
    if before == row:
        legacy.discard((scope, layer))
        return
    if _same_but_extra_bytes(before, row):
        # A classify act (temporary_stop.migrate) wrote extra in its own key order, but its act holds the extra
        # sorted, so the replay can only rebuild the sorted bytes. The recorded row holds the live bytes: take it.
        _put_switch(conn, before)
        legacy.discard((scope, layer))
        return
    if (row is not None and isinstance(before, dict) and (scope, layer) in legacy and set(before) == set(row)
            and all(before[k] == row[k] for k in _EXACT)):
        _put_switch(conn, before)
        legacy.discard((scope, layer))
        return
    raise ValueError(f"switch {scope} ({layer}) is {json.dumps(row, sort_keys=True)} before {act['id']}, "
                     f"the act says {json.dumps(before, sort_keys=True)}")


def _replay_switch(conn, act, legacy):
    """Apply one act to the switches table as its writer in control.py applied it (switch, lift_owner,
    allow_design_owner, stop, undo). `legacy` collects the rows rebuilt from acts that did not carry the whole row."""
    kind, scope = act["kind"], act["scope"] or ""
    before, after = json.loads(act["before"] or "null"), json.loads(act["after"] or "null")
    if kind in ("off", "hold") and isinstance(after, dict) and "layer" in after:
        layer = after["layer"]
        _check_read(conn, act, scope, layer, before, legacy)
        if "said" in after:
            said, date, extra = after["said"], after["date"], after["extra"]
            legacy.discard((scope, layer))
        else:
            (said, date), extra = _legacy_switch_fields(act, after), None
            legacy.add((scope, layer))
        _put_switch(conn, {"scope": scope, "layer": layer, "why": act["why"], "said": said, "date": date,
                           "until": after["until"], "act": act["id"], "at_pacific": act["at_pacific"],
                           "who": act["who"], "extra": extra})
    elif kind in ("on", "lift"):
        layer = "control" if kind == "on" else "owner"
        _check_read(conn, act, scope, layer, before, legacy)
        conn.execute("DELETE FROM switches WHERE scope=? AND layer=?", (scope, layer))
        legacy.discard((scope, layer))
    elif kind == "allow_design":
        _check_read(conn, act, scope, "owner", before, legacy)
        if before is None:
            raise ValueError(f"allow_design {act['id']}: {scope} is not held")
        ex = json.loads(before["extra"]) if before["extra"] else {}
        allowed = after["design_allowed"]      # in the key order allow_design_owner writes: the row's bytes match
        ex["design_allowed"] = {"said": allowed["said"], "date": allowed["date"]}
        conn.execute("UPDATE switches SET extra=? WHERE scope=? AND layer='owner'", (json.dumps(ex), scope))
    elif kind == "stop" and isinstance(after, dict) and "deadline_s" in after and not scope.startswith("unit:"):
        # control.stop() on a scope; an order_runs stop (its after names "units") writes no switch
        _check_read(conn, act, scope, "control", before, legacy)
        _put_switch(conn, {"scope": scope, "layer": "control", "why": "stopped (%s): %s" % (after["mode"], act["why"]),
                           "said": act["owner_said"], "date": act["at"][:10], "until": after.get("switch_until"),
                           "act": act["id"], "at_pacific": act["at_pacific"], "who": act["who"],
                           "extra": after.get("switch_extra")})
        legacy.discard((scope, "control"))
    elif kind == "classify" and isinstance(after, dict):
        # temporary_stop.migrate: the class of a row written before the Temporary Stop (only extra and until change)
        _check_read(conn, act, scope, "control", before, legacy)
        conn.execute("UPDATE switches SET extra=?, until=? WHERE scope=? AND layer='control'",
                     (json.dumps(after["extra"]), after["until"], scope))
    elif kind == "undo" and act["undoes"]:
        target = conn.execute("SELECT kind, before FROM acts WHERE id=?", (act["undoes"],)).fetchone()
        if target is None:
            raise ValueError(f"undo {act['id']}: no act {act['undoes']}")
        if target["kind"] == "off":
            _check_read(conn, act, scope, "control", before, legacy)
            prior = after
        elif target["kind"] == "stop" and isinstance(after, dict) and after.get("switch_lifted"):
            prior = json.loads(target["before"] or "null")
        else:
            return
        if isinstance(prior, dict) and prior.get("layer") == "control" and prior.get("scope") == scope:
            _put_switch(conn, prior)
        else:
            conn.execute("DELETE FROM switches WHERE scope=? AND layer='control'", (scope,))
        legacy.discard((scope, "control"))


def _replay(source, store):
    """Replay every act of `source` into the new store `store`. -> its revision."""
    C.init(store, seed_settings=False)
    with source.open(encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    legacy = set()
    with C.txn(store) as conn:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(acts)")]
        if tuple(row["name"] for row in conn.execute("PRAGMA table_info(switches)")) != SWITCH_COLUMNS:
            raise C.Refused(f"{store}: the switches table has columns the restore does not know")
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
                    after = json.loads(act["after"])
                    if act["kind"] == "import" and "owner_holds.mods" in after:     # as migrate() writes it
                        _import_owner_in_txn(conn, after["owner_holds.mods"], act)
                else:
                    _replay_switch(conn, act, legacy)
            except (ValueError, TypeError, KeyError, sqlite3.Error) as exc:
                raise C.Refused(f"{source} line {number}: {exc}") from exc
        _materialize_replayed_aliases(conn)
        conn.execute("UPDATE meta SET v=? WHERE k='rev'", (str(len(lines)),))
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('restore_legacy_switches', ?)",
                     (json.dumps(sorted("%s (%s)" % key for key in legacy)),))
    with closing(sqlite3.connect(store)) as conn:
        busy, _, _ = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if busy:
            raise C.Refused(f"{store}: restore checkpoint could not finish")
    return len(lines)


def restore(source, destination):
    """Build a new store at `destination` from the acts export `source`: its acts, its settings and its switches (his
    holds and every off, stop and undo). Never writes a store in place: an existing file, the store this process uses
    and the live store are refused. -> the revision."""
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


def restored_legacy_switches(store):
    """-> the switch rows ("scope (layer)") of a restored store whose extra no act recorded."""
    with closing(C.read(store, timeout=READ_WAIT_S)) as conn:
        row = conn.execute("SELECT v FROM meta WHERE k='restore_legacy_switches'").fetchone()
    return json.loads(row["v"]) if row else []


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
    commands.add_parser("migrate").add_argument("step")
    unmig = commands.add_parser("unmigrate", help="write current store values of a step back into its old file form")
    unmig.add_argument("step")
    unmig.add_argument("--root")
    back = commands.add_parser("restore", help="build a new store from an acts export")
    back.add_argument("--from", dest="source", required=True)
    back.add_argument("--to", dest="destination", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "restore":
            code, lines = C.OK, [f"restored revision {restore(args.source, args.destination)} to {args.destination}"]
            legacy = restored_legacy_switches(args.destination)
            if legacy:
                lines.append(f"{len(legacy)} switch row(s) rebuilt from acts that did not carry the whole row: their "
                             f"extra (design_allowed, design_ok, end) is unknown and left empty, so each holds as a "
                             f"plain switch: {', '.join(legacy)}")
        elif args.command == "unmigrate":
            res = unmigrate(args.step, root=args.root)
            code = C.OK
            lines = [f"unmigrated {args.step}: wrote {len(names)} setting(s) to {src}"
                     for src, names in sorted(res.items())]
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
