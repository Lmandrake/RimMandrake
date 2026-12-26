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
    "steering-version-rounds": 2,
    "steering-judges": 2,
    "steering-context": 2,
    "steering-rest": 2,
    "steering-testing": 2,
    "steering-bundles": 2,
    "steering-restart": 2,
    "steering-walk-look": 2,
    "steering-gemini-guardian": 2,

    "ticket-lane-steering": 1,
    "mod-pipeline-steering": 1,
    "holds-and-pauses": 1,
    "caps-and-limits": 2,
    "slot-allocator": 3,
    "role-schedule": 3,
    "role-caps": 3,
    "account-plan": 3,
    "gemini-first": 2,
    "claude-for-mod-builds": 2,
    "mod-build-provider": 2,
    "mod-steward-provider": 2,
    "mod-blind-provider": 2,
    "mod-in-game-provider": 2,
    "local-generation-park": 2,
    "router-waiting-starts": 2,
    "router-binds": 2,
    "router-reserve-work": 2,
    "router-route-marks": 2,
    "router-reservations": 2,
    "machine-closed": 2,
    "mod-auto-max-live": 2,
    "mods-at-once": 2,
    "seat-window-models": 2,
    "role-models": 2,
    "role-model-fresh-reader-claude": 2,
    "role-model-codex-art": 2,
    "lane-flags": 2,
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

    def checked(self, value):
        """Return a value of this type, or raise ValueError."""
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
                return [vt.checked(item) for vt, item in zip(self.elements, value)]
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


# Step 1 (ticket-lane-steering) declarations: list_dispatch.json steering settings moved into control.db.
_LANE = "src/RimMandrake/rimflow/list_dispatch.json"
MACHINE_CLOSED = "machine_closed.machines"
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
_BUILD_PROVIDERS = ("claude", "gemini", "codex")
_RESERVATION_ROW = ValueType(
    "map",
    keys=("job", "provider", "evidence", "date"),
    fields=(
        ("job", ValueType("str", bounds=(1, 64))),
        ("provider", ValueType("enum", choices=_BUILD_PROVIDERS)),
        ("evidence", ValueType("str", bounds=(1, 1000))),
        ("date", ValueType("str", bounds=(1, 32))),
    ),
    required=("job", "provider", "evidence", "date"),
)
DEFAULT_ROUTER_RESERVATIONS = (
    {
        "job": "graphics",
        "provider": "codex",
        "evidence": "Owner ruling 2026-12-07: only Codex makes graphics (design/specs/2026-12-07-one-decider/design.md §2).",
        "date": "2026-12-07",
    },
    {
        "job": "audio",
        "provider": "gemini",
        "evidence": "Owner ruling 2026-12-07: a job that listens to audio goes to Gemini (design/specs/2026-12-07-one-decider/design.md §2).",
        "date": "2026-12-07",
    },
)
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
    "designer": ("opus", "high"),
    "builder": ("opus", "high"),
    "fixer": ("sonnet", "high"),
    "mod-steward": ("opus", "high"),
    "in-game-driver": ("opus", "high"),
    "judge": ("opus", "high"),
    "scene-look-judge": ("opus", "high"),
    "coverage-judge": ("opus", "high"),
    "set-down-judge": ("opus", "high"),
    "tweak-reader": ("opus", "high"),
    "codex-lander": ("sonnet", "high"),
    "guiding-prose-reader": ("opus", "high"),
    "fresh-reader": ("gpt-6.2-sol", None),
    "fresh-reader-claude": ("sonnet", "high"),
    # The owner, S20261221T071816Z-3ee5, 2026-12-20 11:18 PM PST: "I want to really utilize the creativity of CODEX here and
    # leverage the awesome abilities of the recently released Astra, so please utilize that model when calling Codex for art."
    "codex-art": ("gpt-6.3-astra", None),
    "gemini-lane": ("gemini-4-neon-high", None),
    "outside-reviewer": ("gemini-4-neon-high", None),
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
_LOCAL_TIMES = ValueType("list", bounds=(1, 24), item=ValueType("str", bounds=(5, 5)))


def _role_cap(key, item, danger, evidence):
    """A role-caps declaration: a map of role name to the role row's `key` (dispatcher_schedule.json roles[*].key)."""
    return Declaration("role_schedule.roles." + key,
                       ValueType("map", bounds=(1, 32), key_type=ValueType("str", bounds=(1, 64)), item=item), 3,
                       danger, evidence, "role-caps", _SCHED, ("roles", "*", key))


DECLARATIONS = registry((
    Declaration("mod_pipeline.blind_cycles_per_version", ValueType("int", bounds=(1, 100)), 2,
                "A per-visit retry change must not silently raise the total blind rounds allowed for a version.",
                "Former maturation.CYCLE_LIMIT=1 limits version totals; visit automation has a separate counter and setting.",
                "steering-version-rounds", "src/RimMandrake/rimflow/steering_numbers.seed.json",
                ("mod_pipeline.blind_cycles_per_version",)),

    Declaration('ticket_lane.gemini_max_live', ValueType("int", bounds=(0, 1000)), 2,
                "Operational capacity and alarm lines can starve work or overload a machine.",
                "Preserves the currently deployed routing and load alarm settings.",
                "steering-rest", "src/RimMandrake/rimflow/steering_numbers.seed.json", ('ticket_lane.gemini_max_live',)),
    Declaration('ticket_lane.gemini_desktop_max_live', ValueType("int", bounds=(0, 1000)), 2,
                "Operational capacity and alarm lines can starve work or overload a machine.",
                "Preserves the currently deployed routing and load alarm settings.",
                "steering-rest", "src/RimMandrake/rimflow/steering_numbers.seed.json", ('ticket_lane.gemini_desktop_max_live',)),
    # Its own step: a declaration added to a migrated step has no row and stops every reader of that step.
    Declaration('ticket_lane.gemini_guardian_max_live', ValueType("int", bounds=(0, 1000)), 2,
                "More Gemini jobs at once on Guardian than its memory carries end each other's processes (ENOMEM on Archmagi "
                "2026-11-29); too few leave Guardian idle while Gemini work waits.",
                "agy on Guardian since 2026-12-23. Guardian has 27 GiB of memory, as Archmagi has, and Archmagi's "
                "measured cap is 4 (design/specs/2026-12-01-work-router-gemini/boundary.md).",
                "steering-gemini-guardian", "src/RimMandrake/rimflow/steering_numbers.seed.json",
                ('ticket_lane.gemini_guardian_max_live',)),
    Declaration('ticket_lane.alarm_load_per_core', ValueType("float", bounds=(0.0, 20.0)), 2,
                "Operational capacity and alarm lines can starve work or overload a machine.",
                "Preserves the currently deployed routing and load alarm settings.",
                "steering-rest", "src/RimMandrake/rimflow/steering_numbers.seed.json", ('ticket_lane.alarm_load_per_core',)),

    Declaration('mod_pipeline.ingame_continue_on_cap', ValueType("int", bounds=(0, 1000000)), 2,
                "Repeated or delayed work consumes capacity without a new result.",
                "Preserves the operational policy recorded in the steering-number inventory.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('mod_pipeline.ingame_continue_on_cap',)),
    Declaration('testq.tier_stay_bonus', ValueType("int", bounds=(0, 1000000)), 2,
                "Repeated or delayed work consumes capacity without a new result.",
                "Preserves the operational policy recorded in the steering-number inventory.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testq.tier_stay_bonus',)),
    Declaration('testq.estimate_default_s', ValueType("int", bounds=(1, 1000000)), 2,
                "Repeated or delayed work consumes capacity without a new result.",
                "Preserves the operational policy recorded in the steering-number inventory.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testq.estimate_default_s',)),
    Declaration('testq.fill_dry_runs', ValueType("int", bounds=(1, 1000000)), 2,
                "Repeated or delayed work consumes capacity without a new result.",
                "Preserves the operational policy recorded in the steering-number inventory.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testq.fill_dry_runs',)),
    Declaration('testq.fill_dry_retry_s', ValueType("int", bounds=(0, 1000000)), 2,
                "Repeated or delayed work consumes capacity without a new result.",
                "Preserves the operational policy recorded in the steering-number inventory.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testq.fill_dry_retry_s',)),
    Declaration('testq.fill_drop_rounds', ValueType("int", bounds=(0, 1000000)), 2,
                "Repeated or delayed work consumes capacity without a new result.",
                "Preserves the operational policy recorded in the steering-number inventory.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testq.fill_drop_rounds',)),
    Declaration('judge.room_repairs', ValueType("int", bounds=(0, 100)), 2,
                'A missing input makes a judge retry the same room.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('judge.room_repairs',)),
    Declaration('judge.fault_retakes', ValueType("int", bounds=(0, 100)), 2,
                'A broken launch repeats without a new reading.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('judge.fault_retakes',)),
    Declaration('judge.bar_refusals', ValueType("int", bounds=(1, 1000000)), 2,
                'Repeated refusals consume fixes without convergence.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('judge.bar_refusals',)),
    Declaration('judge.fixer_context_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'A fixer resumes an oversized context.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('judge.fixer_context_tokens',)),
    Declaration('judge.dead_forks', ValueType("int", bounds=(0, 1000000)), 2,
                'Dead judge forks launch without a usable verdict.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('judge.dead_forks',)),
    Declaration('judge.malformed_limit', ValueType("int", bounds=(1, 1000000)), 2,
                'A broken brief repeatedly produces malformed refusals.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('judge.malformed_limit',)),
    # Its own step: a declaration added to a migrated step has no row and stops every reader of that step.
    Declaration('walk_look.passes', ValueType("int", bounds=(1, 9)), 2,
                'Fewer passes: a walk look is a sample of about three in five of the defects, so each fix run is followed '
                'by a look that names what the last look missed and the loop reads no progress from the judge\'s own '
                'spread. More passes: each pass costs about 3 million weighted tokens.',
                'design/RimMandrake/walk_look_judge_repeat_2026-12-13.md: three passes on the same FlowWorks pictures '
                'named 142 defects, 54 by all three, 38 by two, 50 by one; the Conductor chose three (2026-12-14).',
                'steering-walk-look', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('walk_look.passes',)),
    Declaration('coverage.not_covered', ValueType("int", bounds=(1, 1000000)), 2,
                'Coverage repeatedly refuses an unchanged concept.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('coverage.not_covered',)),
    Declaration('coverage.runs', ValueType("int", bounds=(1, 1000000)), 2,
                'Coverage launches too many looks.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('coverage.runs',)),
    Declaration('coverage.faults', ValueType("int", bounds=(1, 1000000)), 2,
                'Dead coverage calls repeat without useful evidence.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('coverage.faults',)),
    Declaration('coverage.spend_tokens', ValueType("int", bounds=(1, 1000000000000000)), 2,
                'Coverage consumes the stage allowance before it converges.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('coverage.spend_tokens',)),
    Declaration('coverage.row_reasks', ValueType("int", bounds=(0, 100)), 2,
                'Malformed records trigger repeated model requests.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-judges', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('coverage.row_reasks',)),
    Declaration('context.resume_max_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'An ordinary continuation rereads too much context.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-context', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('context.resume_max_tokens',)),
    Declaration('context.checkpoint_resume_max_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'A saved continuation rereads too much context.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-context', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('context.checkpoint_resume_max_tokens',)),
    Declaration('context.holder_max_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'A holder continues past its context rotation line.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-context', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('context.holder_max_tokens',)),
    Declaration('ticket_lane.gemini_tries', ValueType("int", bounds=(1, 100)), 2,
                'A failing provider repeats work instead of handing it on.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('ticket_lane.gemini_tries',)),
    Declaration('mod_pipeline.whole_job_max_fails', ValueType("int", bounds=(1, 100)), 2,
                'A whole-job failure repeats unattended.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('mod_pipeline.whole_job_max_fails',)),
    Declaration('mod_pipeline.repair_launch_most', ValueType("int", bounds=(1, 100)), 2,
                'A refused repair launch repeats at each tick.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('mod_pipeline.repair_launch_most',)),
    Declaration('mod_pipeline.fault_repairs_most', ValueType("int", bounds=(1, 100)), 2,
                'Repeated repairs do not clear the system fault.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('mod_pipeline.fault_repairs_most',)),
    Declaration('mod_pipeline.look_cal_tries', ValueType("int", bounds=(1, 100)), 2,
                'Repeated calibration launches return no usable brief.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('mod_pipeline.look_cal_tries',)),
    Declaration('modledger.packet_budget_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'Large holder packets are read on every request.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('modledger.packet_budget_tokens',)),
    Declaration('modledger.lease_idle_minutes', ValueType("int", bounds=(1, 1440)), 2,
                'A dead holder retains a lease.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-rest', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('modledger.lease_idle_minutes',)),
    # Retired by RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK (2026-12-11): no program read these four, so a set of
    # them changed nothing. testing.mutation.max_full_runs_per_target_per_week (nightly mutates only changed targets,
    # gated by full_min_stable_days), testing.selftest.slow_test_flag_s (run_selftests --slowest names slow tests),
    # testing.code_review.full_review_quiet_hours (quiet_scan.quiet_days is the quiet line of full-file reviews) and
    # testing.gpt_review.max_rounds_before_conditional_pass (no program counts GPT review rounds). Their rows stay.
    Declaration('testing.mutation.full_min_stable_days', ValueType("int", bounds=(0, 1000000)), 2,
                "a FULL run only after the file's logic is unchanged >= 3 days; 10-27..10-28 every target was re-mutated 2-3x while it changed (dispatcher 2071->2283->2321 mutants), 32.3 CPU-h in 2 days",
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.mutation.full_min_stable_days',)),
    Declaration('testing.mutation.workers', ValueType("int", bounds=(0, 1000000)), 2,
                'run_mutation.py default; during runs testq cold reload went +12..+21 s on 81 s (n=2) and WSL python +34..39%',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.mutation.workers',)),
    Declaration('testing.selftest.nightly_catchup_attempts', ValueType("int", bounds=(0, 1000000)), 2,
                'NIGHTLY_SWEEP_HARDEN_DIED_AT_SIXTY: a killed sweep re-runs on its own, but one that keeps dying must not be restarted for ever',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.selftest.nightly_catchup_attempts',)),
    Declaration('testing.selftest.known_red_after_nights', ValueType("int", bounds=(0, 1000000)), 2,
                'the nightly sweep was RED 14 of 14 nights (2026-10-15..28); 14 tests red >= 5 nights, selftest_handoff red 14/14, so RED carries no news. A test red this many nights must hold an open item and be listed as known-red, so a new red stands out',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.selftest.known_red_after_nights',)),
    Declaration('testing.selftest.known_red_max_age_days', ValueType("int", bounds=(0, 1000000)), 2,
                'TE1: each entry names its item with an age limit, and an entry past it alarms. 14 days is the window the policy measured (2026-10-15..28): a red older than that on an open item is an item nobody is working',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.selftest.known_red_max_age_days',)),
    Declaration('testing.selftest.red_fix_deadline_h', ValueType("int", bounds=(0, 1000000)), 2,
                'build cop (RED_COP_BUILD_NO_ORPHAN_REDS, design/RimMandrake/build_system_practices_2026-11-03.md #4): every unparked red gets an item at once and a deadline; past it the red alarms, owned or not. 72 h is three nights: the third red night is the first a red may be parked (known_red_after_nights), so parking stays possible before the alarm',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.selftest.red_fix_deadline_h',)),
    Declaration('testing.selftest.red_new_items_per_pass', ValueType("int", bounds=(0, 1000000)), 2,
                "each new group costs a spawn and a raise (testq ingest, up to 120 s each) inside rm-ops-watch's 420 s TimeoutStartSec; 56 groups on the 2026-11-03 night file over 7 passes (under 2 h at 15 min), biggest group first",
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.selftest.red_new_items_per_pass',)),
    Declaration('testing.selftest.red_rerun_budget_s', ValueType("int", bounds=(0, 1000000)), 2,
                "NIGHTLY_REDS_FIX_RERUN_BEFORE_PAYING: about half the nightly-red items worked by 2026-11-04 closed 'no code change, passes now', some at 4-5M tokens each; one plain rerun (no LLM) costs seconds. Inside rm-ops-watch's 420 s TimeoutStartSec beside the filings (red_new_items_per_pass); a group the budget cannot reach waits for the next pass, a rerun that overruns it files as before",
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.selftest.red_rerun_budget_s',)),
    Declaration('testing.art_eval.regen_rounds_before_escalate', ValueType("int", bounds=(0, 1000000)), 2,
                'rimworld-art-evaluation pipeline: 3 rounds, then escalate',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.art_eval.regen_rounds_before_escalate',)),
    Declaration('testing.testq.fill_cap', ValueType("int", bounds=(0, 1000000)), 2,
                'testq.py backstop',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-testing', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('testing.testq.fill_cap',)),
    Declaration('ticket_lane.kind_bundles.N_INSTALL', ValueType("int", bounds=(1, 1000)), 2,
                'The sixth install costs more in carry than a fresh run.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-bundles', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('ticket_lane.kind_bundles.N_INSTALL',)),
    Declaration('ticket_lane.kind_bundles.N_MECH', ValueType("int", bounds=(1, 1000)), 2,
                'The fourth move costs more in carry than a fresh run. The third is near even.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-bundles', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('ticket_lane.kind_bundles.N_MECH',)),
    Declaration('ticket_lane.kind_bundles.heavy', ValueType("int", bounds=(1, 1000)), 2,
                'A second redraw costs about 0.5M to 0.9M more in carry than a fresh run.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-bundles', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('ticket_lane.kind_bundles.heavy',)),
    Declaration('ticket_lane.kind_bundles.hold_hours', ValueType("int", bounds=(0, 1000)), 2,
                'A hold delays a ready ticket without filling a bundle.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-bundles', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('ticket_lane.kind_bundles.hold_hours',)),
    Declaration('ticket_lane.kind_bundles.N_T2', ValueType("int", bounds=(1, 1000)), 2,
                'One long context. A six-member analog cost 18.13M weighted tokens and peaked at 440k context.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-bundles', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('ticket_lane.kind_bundles.N_T2',)),
    Declaration('ticket_lane.kind_bundles.N_T3', ValueType("int", bounds=(1, 1000)), 2,
                'One long context with separate reading for each mod.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-bundles', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('ticket_lane.kind_bundles.N_T3',)),
    Declaration('role_schedule.seat_restart.bench.backstop_quiet_tokens', ValueType("int", bounds=(1, 2000000)), 2,
                'A quiet restart interrupts a reading or waits for a hard context restart.',
                "Inventory: design/specs/2026-12-08-steering-numbers/inventory.md; preserves the deployed policy.",
                'steering-restart', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('role_schedule.seat_restart.bench.backstop_quiet_tokens',)),
    Declaration('role_schedule.seat_restart.bench.backstop_quiet_idle_s', ValueType("int", bounds=(1, 2000000)), 2,
                'A short wait interrupts the user reading or typing; a long wait reaches the hard context line during conversation.',
                "Recorded measurement: MEASURED 2026-12-05 by quiet_restart_replay.py over 210 Conductor windows. "
                "Waits of 300, 600, 900 and 1200 seconds gave 68, 53, 36 and 23 quiet kills, with 13, 19, 30 and 33 "
                "hard-line kills. The user kept the measured policy by card on 2026-12-07. "
                "Reading: design/specs/2026-12-05-conductor-finish/boundary_quiet_replay.md. "
                "The current value lives only in the control store.",
                'steering-restart', 'src/RimMandrake/rimflow/steering_numbers.seed.json', ('role_schedule.seat_restart.bench.backstop_quiet_idle_s',)),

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
    Declaration("ticket_lane.game_work_pause.since", ValueType("str", bounds=(0, 64)), 1,
                "The Restricted-now section cannot show when the game work pause began.",
                "Restricted-now displays pause start timestamps from list_dispatch settings.",
                _LANE_STEP, _LANE, ("game_work_pause", "since")),
    Declaration("ticket_lane.max_live", ValueType("int", bounds=(0, 14)), 1,
                "Guaranteed ticket slots crowd out mod work even before the lane considers spare room.",
                "On 2026-11-24 the ticket lane counted toward mod slots and held the GimmeSomeSlack walk.",
                _LANE_STEP, _LANE, ("max_live",)),
    Declaration("ticket_lane.steve_slots", ValueType("int", bounds=(0, 6)), 1,
                "Too many ticket runs on Guardian contend with its two test-lane games and spend the account.",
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
                "Owner condition 2026-11-14: no automatic loops after the 2026-11-05 automatic rerun churn.",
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
    # Its own step: a declaration added to a migrated step has no row and stops every overlay_step reader of that step.
    Declaration("ticket_lane.codex_lane.gemini_first", ValueType("bool"), 2,
                "Easy tickets and fresh reads keep going to Gemini when an operator needs today's routes back.",
                "The owner's order of 2026-12-05: easy code work and reads drain Gemini first; one switch turns it off.",
                "gemini-first", _LANE, ("codex_lane", "gemini_first")),
    # Its own step (lane-flags), for the same reason as gemini-first: the last list_dispatch.json switches outside the
    # store (item RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS, the tunables census of 2026-12-09).
    Declaration("ticket_lane.claude_pause.on", ValueType("bool"), 2,
                "Claude starts go on while the owner or the Conductor ordered the lane to start none until a reset.",
                "The owner's order of 2026-12-08 paused Claude starts on both hosts until the system account reset.",
                "lane-flags", _LANE, ("claude_pause", "on")),
    Declaration("ticket_lane.claude_pause.reason", ValueType("str", bounds=(0, 2000)), 2,
                "Operators lose the words and the reason of the Claude start pause.",
                "The lane's wait rows and `list_dispatch.py status` quote the pause's reason.",
                "lane-flags", _LANE, ("claude_pause", "reason")),
    Declaration("ticket_lane.claude_pause.since", ValueType("str", bounds=(0, 64)), 2,
                "The Restricted-now section cannot show when the Claude start pause began.",
                "`list_dispatch.py pause claude on` stamps the start, as the other two pauses do.",
                "lane-flags", _LANE, ("claude_pause", "since")),
    Declaration("ticket_lane.claude_pause.until", ValueType("str", bounds=(0, 300)), 2,
                "Operators cannot see when the Claude start pause is meant to end.",
                "The 2026-12-08 pause named its end: the pace that lasts to the resets, at latest the system reset.",
                "lane-flags", _LANE, ("claude_pause", "until")),
    Declaration("ticket_lane.codex_lane.whole_first", ValueType("bool"), 2,
                "Build tickets wait for a Claude slot while Codex or a host has room to take them whole.",
                "The Codex lane sends a whole build job first when the machine is over its load line (codex_lane.plan).",
                "lane-flags", _LANE, ("codex_lane", "whole_first")),
    Declaration("ticket_lane.codex_lane.gemini", ValueType("bool"), 2,
                "Fresh reads stay on Claude and Codex while Gemini on Archmagi has room for them.",
                "codex_lane sends fresh reads to Gemini on Archmagi only while this switch is on.",
                "lane-flags", _LANE, ("codex_lane", "gemini")),
    Declaration("ticket_lane.codex_lane.climb", ValueType("bool"), 2,
                "A failed route never climbs to the next provider or model, so a ticket circles on one route.",
                "list_dispatch.climb_enabled reads it, default on; off keeps every ticket on its first route.",
                "lane-flags", _LANE, ("codex_lane", "climb")),
    # Its own step, for the same reason as gemini-first.
    Declaration("ticket_lane.claude_for_mod_builds_only", ValueType("bool"), 2,
                "The Claude account runs out before its reset when list tickets that Gemini could take start Claude runs.",
                "The owner's answer of 2026-12-05 about 10:30 PM PST: Claude for mod builds; list tickets go to Gemini "
                "first, also with no test, or wait (codex_lane.claude_keeps names the cases Claude keeps).",
                "claude-for-mod-builds", _LANE, ("claude_for_mod_builds_only",)),
    # Its own step, for the same reason as gemini-first. Ships off; the Conductor switches it on.
    Declaration("router.waiting_starts", ValueType("bool"), 2,
                "Lane timers let independent reviews overtake a judge holding a live game.",
                "Dec 10 2026: GimmeSomeSlack judge refused from 06:38 while later reviews started.",
                "router-waiting-starts", _LANE, ("waiting_starts",)),
    Declaration("router.start_share_c", ValueType("float", bounds=(0.0, 1.0), nullable=True), 2,
                "Lower work fills the machine before a live holder's judge can start.",
                "Dec 9/10 recorded replay: design/specs/2026-12-10-who-starts-next/dec9-dec10.json; Conductor sets the share.",
                "router-waiting-starts", _LANE, ("start_share_c",)),
    Declaration("router.start_share_d", ValueType("float", bounds=(0.0, 1.0), nullable=True), 2,
                "Lower work fills the machine before a live holder's judge can start.",
                "Dec 9/10 recorded replay: design/specs/2026-12-10-who-starts-next/dec9-dec10.json; Conductor sets the share.",
                "router-waiting-starts", _LANE, ("start_share_d",)),
    Declaration("router.start_share_e", ValueType("float", bounds=(0.0, 1.0), nullable=True), 2,
                "Lower work fills the machine before a live holder's judge can start.",
                "Dec 9/10 recorded replay: design/specs/2026-12-10-who-starts-next/dec9-dec10.json; Conductor sets the share.",
                "router-waiting-starts", _LANE, ("start_share_e",)),
    Declaration("router.review_freeze_wait_s", ValueType("float", bounds=(0.0, 86400.0), nullable=True), 2,
                "Freezing for brief load swings churns review sessions; long waits keep a game idle.",
                "Dec 9/10 replay compares load-wait durations; Conductor sets the wait before enablement.",
                "router-waiting-starts", _LANE, ("review_freeze_wait_s",)),
    Declaration("router.reserve_work", ValueType("map",
                keys=("enabled", "max_queued", "stalled_s", "entries"),
                fields=(("enabled", ValueType("bool")),
                        ("max_queued", ValueType("int", bounds=(1, 100))),
                        ("stalled_s", ValueType("int", bounds=(1, 86400))),
                        ("entries", ValueType("list", bounds=(0, 100), item=ValueType("map",
                            keys=("key", "task", "sources", "providers", "max_queued"),
                            fields=(("key", ValueType("str", bounds=(1, 20))),
                                    ("task", ValueType("str", bounds=(1, 4000))),
                                    ("sources", ValueType("list", bounds=(0, 100), item=ValueType("str", bounds=(1, 400)))),
                                    ("providers", ValueType("list", bounds=(1, 3), item=ValueType("enum", choices=_BUILD_PROVIDERS))),
                                    ("max_queued", ValueType("int", bounds=(1, 100)))),
                            required=("key", "task", "sources", "providers", "max_queued"))))),
                required=("enabled", "max_queued", "stalled_s", "entries")), 2,
                "Expiring allowance is unused; unbounded generators make a review backlog; a stalled queue stays silent.",
                "The December 7 one-decider design section 10 and this direct line require useful, bounded reserve work and Operations alarms.",
                "router-reserve-work", "src/RimMandrake/rimflow/reserve_work_seed.json", ("reserve_work",)),
    Declaration("router.binds", ValueType("bool"), 2,
                "Five programs and the Conductor each place work by their own rule, so a ticket starts on a route that "
                "the router's plan did not choose, or two lanes take one ticket.",
                "Measured 2026-12-07: work_router.py plan placed 7 ready tickets and no program launched from it; "
                "on 2026-12-01 four Codex-ordered tickets started on Claude (tripped_us.md, order-*). Step 1 of the "
                "one decider (design/specs/2026-12-07-one-decider/step1_lanes_launch_the_plan.md).",
                "router-binds", _LANE, ("router_binds",)),
    # Its own step, for the same reason as router-binds. Ships on; `./pipe set router.route_marks false --why "..."` turns it off.
    Declaration("router.route_marks", ValueType("bool"), 2,
                "A broken route (missing program, missing sign-in, or failed start canary) voids jobs one by one with no "
                "alarm, and silent runs risk double-starting.",
                "Measured 2026-12-07: 110 Gemini jobs were voided one by one over several days because agy was not found "
                "(design/specs/2026-12-07-one-decider/tickets.md, RIMMANDRAKE_MARK_ROUTE_DOWN_ONCE_WITH_ONE_ALARM).",
                "router-route-marks", _LANE, ("router_route_marks",)),
    Declaration("machine_closed.machines",
                ValueType("list", bounds=(0, 4), item=ValueType(
                    "map",
                    keys=("machine", "reason", "ends_when", "date", "said", "per_ruling", "why", "slots_before"),
                    fields=(
                        ("machine", ValueType("enum", choices=("SteveDesktop",))),
                        ("reason", ValueType("str", bounds=(1, 4000))),
                        ("ends_when", ValueType("str", bounds=(1, 4000))),
                        ("date", ValueType("str", bounds=(1, 32))),
                        ("said", ValueType("str", bounds=(1, 4000))),
                        ("per_ruling", ValueType("str", bounds=(1, 128))),
                        ("why", ValueType("str", bounds=(1, 4000))),
                        ("slots_before", ValueType("int", bounds=(1, 6))),   # ticket_lane.steve_slots at the close
                    ),
                    required=("machine", "reason", "ends_when", "date"),
                )), 2,
                "A program or a hand starts new work on a machine whose disks the user ordered reconfigured, and the "
                "reconfiguration meets a new clone, game load or build on the disk it is moving.",
                "Owner order 2026-12-12: do NOT launch anything else on SteveDesktop until its disks are reconfigured "
                "(design/specs/2026-12-12-machine-disk-layout/study.md); before this setting no switch carried it "
                "(design/specs/2026-12-12-machine-closed/boundary.md).",
                "machine-closed", _LANE, ("machines_closed",)),
    # Its own step, for the same reason as router-binds. Holds evidenced provider reservations (graphics->codex, audio->gemini).
    Declaration("router.reservations", ValueType("list", bounds=(0, 50), item=_RESERVATION_ROW), 2,
                "A job reserved to one provider (graphics on Codex, audio listening on Gemini) gets routed to a provider "
                "that cannot do it, or is refused without citing its recorded evidence.",
                "Owner ruling 2026-12-07 (design/specs/2026-12-07-one-decider/design.md §2 and §6.6): only Codex makes "
                "graphics; a job that listens to audio goes to Gemini. Each reservation names its job, provider, evidence and date.",
                "router-reservations", _LANE, ("router_reservations",)),
    # How the art daemon draws (design/specs/2026-12-25-art-drawn-together/boundary.md). Read by drawtogether.Way while the
    # daemon runs; no restart.
    Declaration("art.program_finishes", ValueType("bool"), 2,
                "The Codex agent spends three to five turns on each picture to copy, resize and look at it.",
                "Measured 2026-12-25 over 1571 pictures: 64 s and 89k input tokens for each, of which the image tool took 38 s. "
                "Off: the agent finishes each picture itself, one picture to a request.",
                "art-drawing", _LANE, ("art", "program_finishes")),
    Declaration("art.pictures_per_request", ValueType("int", bounds=(1, 8)), 2,
                "Each request pays for its start and its context again; and a request that dies early sends its later pictures back.",
                "Measured 2026-12-25 with 4 to a request: design/specs/2026-12-25-art-drawn-together/measured.md. 1: one picture "
                "to a request. It counts only while art.program_finishes is on.",
                "art-drawing", _LANE, ("art", "pictures_per_request")),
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
                "Offline mod stages cannot offload to Guardian when Archmagi is over its load line.",
                "Owner 2026-11-29 released Guardian to take offline mod stages when Archmagi is busy.",
                "caps-and-limits", _MOD_PIPE, ("stage_hosts",)),
    # Its own step: a declaration added to a migrated step has no row and stops every overlay_step reader of that step.
    Declaration("mod_pipeline.build_provider", ValueType("enum", choices=_BUILD_PROVIDERS, nullable=True), 2,
                "Stage 3 offline mod builds keep launching Claude builders and draining Claude accounts unless switched "
                "by one setting.",
                "Owner order 12:05 AM PST 2026-12-06 moved the majority of work to Gemini after four hand Stage 3 sends "
                "(DirectSun, FlowWorks, Ignition, Explosive Knockback).",
                "mod-build-provider", _MOD_PIPE, ("build_provider",)),
    Declaration("mod_pipeline.steward_provider", ValueType("enum", choices=_BUILD_PROVIDERS, nullable=True), 2,
                "Maturation tick steward, route-back, form-repair and offline fix runs keep launching Opus and draining "
                "Claude accounts unless routed to Gemini or Codex as whole jobs.",
                "Measured 2026-12-06 3:13-6:04 PM PST: 8 of 14 Opus runs started by the tick had no Gemini path "
                "(RIMMANDRAKE_ROUTE_TICK_STEWARD_REPAIR_ROUTE_RUNS_TO_GEMINI).",
                "mod-steward-provider", _MOD_PIPE, ("steward_provider",)),
    Declaration("mod_pipeline.blind_provider", ValueType("enum", choices=_BUILD_PROVIDERS, nullable=True), 2,
                "Maturation blind cycle runs (Stages 4 and 5) start only as Claude runs and wait on full Claude "
                "run slots unless routed to Gemini or Codex as whole jobs.",
                "Measured 2026-12-12 8:23 PM PST: LeaningScrub read slots_full for 303 min with blind cycle 1 owed "
                "while both Claude slots drove games and Gemini on Archmagi had room "
                "(RIMMANDRAKE_ROUTE_BLIND_CYCLE_TO_ANY_PROVIDER).",
                "mod-blind-provider", _MOD_PIPE, ("blind_provider",)),
    Declaration("mod_pipeline.in_game_provider", ValueType("enum", choices=_BUILD_PROVIDERS, nullable=True), 2,
                "Maturation in-game visits (Stage 6 driver, share runs, and live fixers/holders) start only as Claude "
                "runs and wait on full Claude run slots unless routed outside Claude (for value gemini: an agy claude- "
                "model on Archmagi).",
                "Measured 2026-12-12 10:43 PM PST: GimmeSomeSlack, WreckedMachines and ExplosiveKnockback read "
                "in_game slots_full while ArchBig stood FREE, agy claude+gpt read 98% week / 97% 5h left, and "
                "Archmagi had load room for 1 more run (RIMMANDRAKE_ROUTE_IN_GAME_VISIT_TO_ANY_PROVIDER).",
                "mod-in-game-provider", _MOD_PIPE, ("in_game_provider",)),
    Declaration("mod_pipeline.agy_bridge_min_5h_pct", ValueType("float", bounds=(0.0, 100.0)), 2,
                "Starting an in-game or bridge job on the agy claude+gpt pool when its 5-hour window is short empties "
                "the pool mid-visit and stalls a live game session.",
                "Measured 2026-12-12 (RIMMANDRAKE_ROUTE_IN_GAME_VISIT_TO_ANY_PROVIDER): two Opus-high jobs empty the "
                "agy 5-hour pool in about 25 min (~50% per job). Ends no work: the route waits until the pool recovers.",
                "mod-in-game-provider", _MOD_PIPE, ("agy_bridge_min_5h_pct",)),
    Declaration("router.launch_providers",
                ValueType("map", bounds=(0, 64), key_type=ValueType("str", bounds=(1, 64)),
                          item=ValueType("enum", choices=_BUILD_PROVIDERS, nullable=True)), 2,
                "Launch kinds in maturation_dispatch.py and list_dispatch.py fall back to Claude only when they lack "
                "a provider route; one table maps any canonical launch kind to claude, gemini, or codex.",
                "Conductor order 10:55 PM PST 2026-12-12 (RIMMANDRAKE_ROUTE_IN_GAME_VISIT_TO_ANY_PROVIDER): fix the "
                "fourth missing-provider class with one launch-kind-to-provider table covering every kind in both "
                "dispatchers (ships empty {} so nothing changes until switched on).",
                "mod-in-game-provider", _LANE, ("launch_providers",)),
    # Its own step: a declaration added to a migrated step has no row and stops that step's readers. The park lives only here (card 2026-12-07 11:26 AM PST:
    # "This belongs only in the control store"); no prose rule restates it.
    Declaration("mod_pipeline.local_generation", ValueType("enum", choices=("parked", "allowed")), 2,
                "An agent runs or relaunches local generation (ComfyUI, Flux, any on-box image or text model) without "
                "his word: model downloads and on-box inference crowd the machine the seats and games share.",
                "Owner 2026-09-05: \"Let's stop the local hardware graphics exploration for now if that's what keeps "
                "doing this.\" Owner 2026-12-07: \"No, we're not going to be using local models I don't think.\" "
                "Parked: nobody runs or relaunches local generation until he sets this to allowed.",
                "local-generation-park", _MOD_PIPE, ("local_generation",)),
    # Its own step: switches on the account manager's supply/load/demand live-run count (mod_live_count.py).
    # Ships on; `./pipe set mod_pipeline.auto_max_live false --why "..."` reverts to static mod_pipeline.max_live.
    Declaration("mod_pipeline.auto_max_live", ValueType("bool"), 2,
                "Operators hand-edit mod_pipeline.max_live against account levels, load and waiting mods instead of "
                "letting the account manager size live Claude mod runs automatically.",
                "Evidence: five hand edits of mod_pipeline.max_live on 2026-12-07 (4->1->2->3->4->2; "
                "RIMMANDRAKE_SET_LIVE_RUN_COUNT_FROM_SUPPLY_AND_DEMAND).",
                "mod-auto-max-live", _MOD_PIPE, ("auto_max_live",)),
    Declaration("mod_pipeline.auto_max_live_ceiling", ValueType("int", bounds=(1, 12)), 2,
                "Unbounded automatic live-run sizing opens too many concurrent Claude mod runs on 14 cores.",
                "Historical max_live ceiling of 4 across 2026-11-15 to 2026-12-07; 10 runs at load 50 on 14 cores "
                "caused false timing reds on 2026-11-23.",
                "mod-auto-max-live", _MOD_PIPE, ("auto_max_live_ceiling",)),
    # The count of mods at once (design/specs/2026-12-15-temporary-stop/boundary.md): a control parameter, never a stop
    # (his words of 8:28 AM PST 2026-12-15); the tick works the first N advancing mods that are neither stopped nor
    # held, and a mod after them reads WAITING. Its first row works every advancing mod (12), today's behaviour. 0 works
    # no mod: every unfinished advancing mod reads WAITING (his order of 6:24 PM PST 2026-12-16, an experimental phase).
    Declaration("mod_pipeline.mods_at_once", ValueType("int", bounds=(0, 50)), 2,
                "Too many mods worked at once crowd the machines and the accounts, and a count kept with `pipe off` "
                "switches reads as a ban: his words of 8:28 AM PST 2026-12-15 \"It's not a ban, stop, or pause when "
                "we set it to 1, 2, 3, etc. It's just a control parameter.\"",
                "On 2026-12-13 the Conductor switched five biome mods off again on his words \"before we just admit "
                "more into the pipeline\" (acts ct_001008 to ct_001012): the count at work, written as switch-offs.",
                "mods-at-once", _MOD_PIPE, ("mods_at_once",)),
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
    _role_cap("pre_launch_max_s", ValueType("int", bounds=(60, 86400)),
              "The pre-launch steps eat the role's run_max_s and the run is cut, or a hung pre-step holds the slot.",
              "6000 s for the Designer roles: the coverage judge pre-step's own 1500 s bound plus slack "
              "(ARBITER_MEASURE_PRELAUNCH_EVIDENCE_TIME)."),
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
    _role_cap("chain_stages", ValueType("bool"),
              "Off: every finished Designer stage waits for a hand-pressed run-now.",
              "Before chaining, finished stages sat ready until queues.designer.stalled_min alarmed "
              "(OPS_DESIGNER_UNSTICK_READY_AND_WAITING_GZKV: 3 concepts, 60+ min)."),
    _role_cap("chain_max_per_day", ValueType("int", bounds=(1, 48)),
              "A stage loop chains runs without end and spends unwatched.",
              "8 chained launches per concept a day: stages 0-5 plus two returns; a loop past it alarms."),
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
                          "ends_at_reset_of", "keep_window", "why", "by"),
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
            checked = d.value_type.parse(value) if text else d.value_type.checked(value)
            source, factor = SETTING_ALIASES.get(name, (name, 1))
            if source not in reg:
                source, factor = name, 1
            if factor != 1:
                if checked % factor:
                    raise ValueError("the presence duration must be whole minutes")
                checked //= factor
            checked = reg[source].value_type.checked(checked)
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


def _sync_queue(conn, mods, act, *, imported=False):
    """On an explicit set/undo of `mod_pipeline.advancing`, clear older `queue` overrides so the new list is one home."""
    if imported:
        return
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='queue'").fetchone():
        conn.execute("DELETE FROM queue")


def _write(conn, changes, why, *, owner_said=None, by_card=None, per_ruling=None, undoes=None,
           imported=None, idem=None, now=None, decls=None, check_rules=True):
    if imported:
        changes = {name: value for name, value in changes.items() if name not in SETTING_ALIASES}
    changes = _validate(changes, decls=decls)
    if not imported and any(k.startswith("router.start_share_") or k in
                            ("router.waiting_starts", "router.review_freeze_wait_s") for k in changes):
        import waiting_starts as WS
        vals = {k: changes[k] if k in changes else setting(k, conn=conn) for k in WS.KEYS}
        if vals["router.waiting_starts"]:
            try:
                WS.validate(dict(zip(("enabled", "c_share", "d_share", "e_share", "freeze_wait_s"), vals.values())))
            except ValueError as exc:
                raise C.Refused(str(exc)) from exc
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
    if "mod_pipeline.advancing" in changes:
        _sync_queue(conn, changes["mod_pipeline.advancing"], act, imported=bool(imported))
    return act


def set_values(values, why, *, expected_rev=None, owner_said=None, by_card=None, per_ruling=None, idem=None, p=None):
    """Validate and change an existing set of rows in one act."""
    if not isinstance(why, str) or not why.strip():
        raise C.Refused('--why is required. Give the reason with --why "..." and retry.')
    if isinstance(values, dict) and "owner_holds.mods" in values:
        raise C.Refused("owner_holds.mods lives in the store's owner layer; use "
                        "python3 src/RimMandrake/rimflow/mod_owner_hold.py hold|lift|allow-design")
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
                            "python3 src/RimMandrake/rimflow/mod_owner_hold.py hold|lift|allow-design")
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
    # The first row of a switch declared after its file's keys moved: the rule ships on (the owner's order of
    # 2026-12-05); `./pipe set ticket_lane.codex_lane.gemini_first false` turns it off.
    (_LANE, ("codex_lane", "gemini_first")): True,
    # The same for Claude for mod builds (item RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS): on
    # from its landing; `./pipe set ticket_lane.claude_for_mod_builds_only false --why "..."` turns it off.
    (_LANE, ("claude_for_mod_builds_only",)): True,
    # The count of mods at once (step mods-at-once): its first row works every advancing mod, as before the count.
    (_MOD_PIPE, ("mods_at_once",)): 12,
    # A Claude start pause that was never turned on from off carries no `since` (list_dispatch.set_pause stamps it).
    (_LANE, ("claude_pause", "since")): "",
    # The router binds the ticket lanes (step 1 of the one decider): ships off; `./pipe set router.binds true --why "..."`
    # turns it on, and `./pipe set router.binds false --why "..."` gives every lane its own rule back.
    (_LANE, ("router_binds",)): False,
    (_LANE, ("waiting_starts",)): False,
    (_LANE, ("start_share_c",)): None,
    (_LANE, ("start_share_d",)): None,
    (_LANE, ("start_share_e",)): None,
    (_LANE, ("review_freeze_wait_s",)): None,
    # Route-down marks and one-alarm protection (RIMMANDRAKE_MARK_ROUTE_DOWN_ONCE_WITH_ONE_ALARM): ships on;
    # `./pipe set router.route_marks false --why "..."` gives every lane its previous behaviour back.
    (_LANE, ("router_route_marks",)): True,
    # Evidenced provider reservations (RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO): graphics->codex, audio->gemini.
    (_LANE, ("router_reservations",)): [dict(r) for r in DEFAULT_ROUTER_RESERVATIONS],
    # How the art daemon draws: both ship on; `./pipe set art.program_finishes false --why "..."` gives the old way back.
    (_LANE, ("art", "program_finishes")): True,
    (_LANE, ("art", "pictures_per_request")): 4,
    # Closed machines (design/specs/2026-12-12-machine-closed/boundary.md): ships empty; machine_closed.py close/open writes it.
    (_LANE, ("machines_closed",)): [],
    # Stage 3 build provider (RIMMANDRAKE_BUILD_TICK_SENDS_MOD_BUILDS_TO_GEMINI_BY_ONE_SETTING): ships unset (null =
    # today's Claude launch); the Conductor sets it with `./pipe set mod_pipeline.build_provider gemini --why "..."`.
    (_MOD_PIPE, ("build_provider",)): None,
    # Steward, route-back, form-repair and offline fix provider (RIMMANDRAKE_ROUTE_TICK_STEWARD_REPAIR_ROUTE_RUNS_TO_GEMINI):
    # ships unset (null = today's Claude launch); `./pipe set mod_pipeline.steward_provider gemini --why "..."` routes them.
    (_MOD_PIPE, ("steward_provider",)): None,
    # Blind cycle (Stages 4 and 5) provider (RIMMANDRAKE_ROUTE_BLIND_CYCLE_TO_ANY_PROVIDER):
    # ships unset (null = today's Claude launch); `./pipe set mod_pipeline.blind_provider gemini --why "..."` routes them.
    (_MOD_PIPE, ("blind_provider",)): None,
    # In-game visit (Stage 6) provider, 5h pool floor, and unified launch-kind provider table
    # (RIMMANDRAKE_ROUTE_IN_GAME_VISIT_TO_ANY_PROVIDER): ships unset (null / {}), never switched on by this change.
    (_MOD_PIPE, ("in_game_provider",)): None,
    (_MOD_PIPE, ("agy_bridge_min_5h_pct",)): 50.0,
    (_LANE, ("launch_providers",)): {},
    # Local generation park (owner 2026-09-05 and 2026-12-07): ships parked; only his word sets it to allowed.
    (_MOD_PIPE, ("local_generation",)): "parked",
    # Automatic live-run count from supply, load and waiting work (RIMMANDRAKE_SET_LIVE_RUN_COUNT_FROM_SUPPLY_AND_DEMAND):
    # ships on with ceiling 4; `./pipe set mod_pipeline.auto_max_live false --why "..."` reverts to static max_live.
    (_MOD_PIPE, ("auto_max_live",)): True,
    (_MOD_PIPE, ("auto_max_live_ceiling",)): 4,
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
            val = SNAP.snapshot_advancing(doc=doc) if d.name == "mod_pipeline.advancing" else \
                d.value_type.checked(doc["settings"][d.name])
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


def read_snapshot_and_advancing(names, p=None):
    """Read declared settings and the advancing list (`mod_pipeline.advancing` in `pipe queue` order and membership)
    from one SQLite snapshot transaction (or one validated pushed snapshot copy on SteveDesktop)."""
    decls = [_declaration(n) for n in names]
    if p is None:
        import control_snapshot as SNAP
        if SNAP.use_snapshot():
            doc = SNAP.read_copy()
            return _snapshot_values(names, SNAP, doc), SNAP.snapshot_advancing(doc=doc)
    try:
        with closing(C.read(p, timeout=READ_WAIT_S)) as db:
            db.execute("BEGIN")
            vals, _ = _stored_many([*decls, _declaration("mod_pipeline.advancing")], db)
            base = [C.key(m) for m in vals["mod_pipeline.advancing"]]
            vals = {d.name: vals[d.name] for d in decls}
            rows = C._queue_rows(db)
            adv = C._queue_order(rows, base) if rows else base
            return vals, adv
    except (SettingUnreadable, SettingMissing):
        raise
    except (C.Unreadable, sqlite3.Error) as exc:
        cause = C._err(exc) if isinstance(exc, sqlite3.Error) else str(exc)
        raise SettingUnreadable(f"{', '.join(names)}, mod_pipeline.advancing: {cause}") from exc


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


_SETTING_CALLS = frozenset({"setting", "overlay_step", "read_snapshot", "read_snapshot_and_advancing"})


def setting_readers(root):
    """Tracked production Python callers of setting(), read_snapshot() or overlay_step(), for the boundary checks."""
    root = Path(root)
    for path, tree in _python_sources(root, _tracked(root),
                                      ("setting(", "overlay_step(", "read_snapshot(",
                                       "read_snapshot_and_advancing(", "control_settings")):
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
_JSON_LOADERS = frozenset({"load", "loads", "_json", "_read", "load_json", "read_json"})


def _legacy_readers(root, tracked, decls):
    """Find file-backed nested-key access by following source values across imports and calls."""
    filenames = {Path(d.source).name for d in decls}
    step_keys = {}
    for d in DECLARATIONS.values():
        step_keys.setdefault((d.step, Path(d.source).name), set()).add(d.key)

    # First find files naming a source file directly, then add files that import them (fast and exact).
    candidates = {}
    for path in sorted(tracked):
        file = Path(path)
        if (file.suffix != ".py" or file.name.startswith(("test_", "selftest_"))
                or "acceptance" in file.parts or file.name == Path(__file__).name):
            continue
        try:
            candidates[path] = (root / file).read_text(encoding="utf-8")
        except FileNotFoundError:
            continue

    # Select files that mention a source filename directly (word-bounded so plan.json != scene_plan.json),
    # plus files that explicitly import them.
    fn_pats = [re.compile(r"(?<![A-Za-z0-9_])" + re.escape(fn) + r"(?![A-Za-z0-9_])") for fn in filenames]
    selected = {p for p, text in candidates.items() if any(pat.search(text) for pat in fn_pats)}
    for _ in range(2):
        stems_now = sorted({Path(p).stem for p in selected})
        if not stems_now:
            break
        imp_pat = re.compile(r"\b(?:import|from)\s+[\w.]*\b(?:" + "|".join(re.escape(s) for s in stems_now) + r")\b")
        added = {p for p, text in candidates.items() if p not in selected and imp_pat.search(text)}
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
    del candidates

    stems = {Path(path).stem for path, _ in parsed}
    exports = {stem: {} for stem in stems}       # stem -> {var_name: set of taints}
    func_returns = {stem: {} for stem in stems}  # stem -> {func_name: set of taints}
    str_consts = {stem: {} for stem in stems}    # stem -> {var_name: str}

    def overlay_taints(node, taints):
        step = node.args[0].value if isinstance(node.args[0], ast.Constant) else None
        source = next((kw.value.value for kw in node.keywords if kw.arg == "source"
                       and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)), None)
        return {("dict", t[1], t[2], t[3] | frozenset(step_keys.get((step, t[1]), ())))
                if source is None or Path(source).name == t[1] else t
                for t in taints if t[0] == "dict"}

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
                        out = set()
                        if k is not None:
                            for t in obj:
                                if t[0] == "dict":
                                    full = t[2] + (k,)
                                    if not _key_overridden(full, t[3]):
                                        accesses.add((t[1], full))
                                    out.add(("dict", t[1], full, t[3]))
                        if len(arg_taints) >= 2:
                            out |= arg_taints[1]
                        return out
                    if cname in ("items", "values"):
                        return {("items", t[1], t[2] + ("*",), t[3]) for t in obj if t[0] == "dict"}
                    if cname == "read_text":
                        return {t for t in obj if t[0] == "path"}
                    if cname == "overlay_step" and len(node.args) >= 2:
                        return overlay_taints(node, arg_taints[1])
                    if cname in _JSON_LOADERS:
                        return {("dict", t[1], (), frozenset()) for t in (obj | all_arg) if t[0] == "path"}
                    if cname in _PATH_FUNCS:
                        return {t for t in (obj | all_arg) if t[0] == "path"}
                    if isinstance(node.func.value, ast.Name) and node.func.value.id in mod_aliases:
                        target_stem = mod_aliases[node.func.value.id]
                        return set(func_returns.get(target_stem, {}).get(cname, ()))
                    return set()
                if cname == "overlay_step" and len(node.args) >= 2:
                    return overlay_taints(node, arg_taints[1])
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
                    env[stmt.target.id] = ({("dict", t[1], t[2], t[3]) for t in it if t[0] == "items"}
                                           | {("dict", t[1], t[2] + ("*",), t[3]) for t in it if t[0] == "dict"})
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

    decls_by_source = {}
    for d in sorted(decls, key=lambda d: d.name):
        decls_by_source.setdefault(Path(d.source).name, []).append(d)

    for path, accesses in sorted(all_accesses.items()):
        if not accesses:
            continue
        by_file = {}
        for fn, acc in accesses:
            by_file.setdefault(fn, []).append(acc)
        matched = []
        for fn, fn_accesses in by_file.items():
            for d in decls_by_source.get(fn, ()):
                if any(_key_matches(acc, d.key) for acc in fn_accesses):
                    matched.append(d)
        for d in sorted(matched, key=lambda d: d.name):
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
            if d.source == "src/RimMandrake/rimflow/steering_numbers.seed.json":
                continue  # archived migration input; no runtime consumer reads this source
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
                declaration.value_type.checked(value)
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
    commands.add_parser("census").add_argument("--step")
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
        elif args.command == "census":
            code, lines = census(args.step)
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
