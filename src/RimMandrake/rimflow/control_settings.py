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

    def __post_init__(self):
        if self.kind not in ("bool", "int", "float", "str", "enum", "list", "map"):
            raise ValueError(f"unknown setting type {self.kind!r}")
        if self.kind in ("int", "float", "str", "list"):
            types = (int, float) if self.kind == "float" else (int,)
            if (not isinstance(self.bounds, tuple) or len(self.bounds) != 2
                    or any(type(n) not in types or (type(n) is float and not math.isfinite(n)) for n in self.bounds)
                    or self.bounds[0] > self.bounds[1]
                    or (self.kind in ("str", "list") and self.bounds[0] < 0)):
                raise ValueError(f"{self.kind} needs finite, ordered bounds")
        elif self.bounds is not None:
            raise ValueError(f"{self.kind} does not take bounds")
        for field, words, required in (("choices", self.choices, self.kind == "enum"),
                                       ("keys", self.keys, self.kind == "map")):
            if (bool(words) != required or not isinstance(words, tuple)
                    or any(not isinstance(w, str) or not w.strip() for w in words)
                    or len(set(words)) != len(words)):
                raise ValueError(f"{self.kind} has invalid {field}")
        if self.kind in ("list", "map"):
            if not isinstance(self.item, ValueType) or self.item.kind in ("list", "map"):
                raise ValueError(f"{self.kind} needs a scalar item type")
        elif self.item is not None:
            raise ValueError(f"{self.kind} does not take an item type")

    def allowed(self):
        if self.kind in ("int", "float"):
            return f"{self.kind} in [{self.bounds[0]}, {self.bounds[1]}]"
        if self.kind in ("str", "list"):
            kind = "str" if self.kind == "str" else f"list of {self.item.allowed()}"
            return f"{kind} of length {self.bounds[0]} to {self.bounds[1]}"
        if self.kind == "map":
            return f"map with keys from {', '.join(self.keys)} and values of {self.item.allowed()}"
        if self.kind == "enum":
            return f"enum ({', '.join(self.choices)})"
        return "bool (true or false)"

    def checked(self, value):
        """Return a value of this type, or raise ValueError."""
        if self.kind == "bool" and type(value) is bool:
            return value
        if self.kind == "enum" and isinstance(value, str) and value in self.choices:
            return value
        if self.kind == "int" and type(value) is int and self._in_range(value):
            return value
        if self.kind == "float" and type(value) in (int, float) and self._in_range(value):
            return float(value)
        if self.kind == "str" and isinstance(value, str) and self._in_range(len(value)):
            return value
        if self.kind == "list" and isinstance(value, list) and self._in_range(len(value)):
            return [self.item.checked(item) for item in value]
        if self.kind == "map" and isinstance(value, dict) and value.keys() <= set(self.keys):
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


# These declarations describe the current source keys. The ticket-lane move will change their readers.
_LANE = "src/RimMandrake/rimflow/list_dispatch.json"
_LANE_STEP = "ticket-lane-steering"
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
    Declaration("ticket_lane.game_work_pause.on", ValueType("bool"), 1,
                "Game tickets use the account room reserved for pipeline cleanup.",
                "A crown-shadow game ticket launched on 2026-11-27 after the owner ordered a throttle.",
                _LANE_STEP, _LANE, ("game_work_pause", "on")),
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
), RULES)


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


def _stored(d, conn):
    if _settings_table(conn):
        row = conn.execute("SELECT value FROM settings WHERE name=?", (d.name,)).fetchone()
        if row is not None:
            return _decode(d, row)
    raise _missing(d)


def setting(name, p=None, *, conn=None):
    """Read a named value afresh, or read it on the caller's existing transaction."""
    d = _declaration(name)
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


def _validate(values, *, text=False):
    if not isinstance(values, Mapping) or not values:
        raise C.Refused("give at least one setting name and value")
    result = {}
    for name, value in values.items():
        d = _declaration(name)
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


def _write(conn, changes, why, *, owner_said=None, by_card=None, per_ruling=None, undoes=None,
           imported=None, now=None):
    changes = _validate(changes)
    before = {} if imported else {name: setting(name, conn=conn) for name in changes}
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
    return act


def set_values(values, why, *, expected_rev=None, owner_said=None, by_card=None, per_ruling=None, p=None):
    """Validate and change an existing set of rows in one act."""
    if not isinstance(why, str) or not why.strip():
        raise C.Refused('--why is required. Give the reason with --why "..." and retry.')
    changes = _validate(values)
    with C.txn(p) as conn:
        _check_revision(conn, expected_rev)
        return _write(conn, changes, why, owner_said=owner_said, by_card=by_card, per_ruling=per_ruling)


def undo_in_transaction(conn, act, why, *, owner_said=None, by_card=None, per_ruling=None, now=None):
    """Invert a set or undo through the same validation and serialization as a set."""
    for name, after in json.loads(act["after"]).items():
        current = setting(name, conn=conn)
        latest = conn.execute("SELECT act FROM settings WHERE name=?", (name,)).fetchone()["act"]
        if latest != act["id"] or _json(current) != _json(_validate({name: after})[name]):
            raise C.Refused(f"{name} is no longer at {act['id']} (current act {latest}). "
                            "Read pipe log and use pipe set to restore an older value.")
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
        return _write(conn, values, why, imported=step), False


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
            lines = [f"settings at revision {C.rev(conn)}"]
            for d in decls:
                row = rows.get(d.name)
                if row is None:
                    lines.append(str(_missing(d)))
                elif row["why"] is None:
                    raise SettingUnreadable(f"{d.name}: no matching act for {row['act']} at revision {row['rev']}")
                else:
                    lines.append(f"{d.name} = {_json(_decode(d, row))} | {row['who']} | {row['at']} "
                                 f"({row['at_pacific']}) | {_json(row['why'])} | {row['act']} r{row['rev']}")
            return lines
    except sqlite3.Error as exc:
        raise C.Unreadable(C._err(exc)) from exc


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


def setting_readers(root):
    """Tracked production Python callers of setting(), for the boundary checks."""
    root = Path(root)
    for path, tree in _python_sources(root, _tracked(root), ("setting(", "control_settings")):
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and (isinstance(node.func, ast.Name) and node.func.id == "setting"
                    or isinstance(node.func, ast.Attribute) and node.func.attr == "setting"):
                yield path
                break


def _legacy_readers(root, tracked, decls):
    """Find file-backed key access in source readers and users of their modules."""
    filenames = {Path(d.source).name for d in decls}
    keys = {d.key[0] for d in decls}
    modules = {}
    for path, tree in _python_sources(root, tracked, filenames | keys):
        references, imports, accesses = set(), set(), set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                references.add(Path(node.value).name)
            elif isinstance(node, ast.Import):
                imports.update(a.name.rsplit(".", 1)[-1] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.add(node.module.rsplit(".", 1)[-1])
                else:
                    imports.update(a.name for a in node.names)
            elif isinstance(node, ast.Subscript):
                if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                    accesses.add(node.slice.value)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in ("get", "setdefault", "pop") and node.args:
                    key = node.args[0]
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        accesses.add(key.value)
            elif isinstance(node, ast.Compare) and isinstance(node.left, ast.Constant):
                if isinstance(node.left.value, str) and any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops):
                    accesses.add(node.left.value)
        modules[path] = (references & filenames, imports, accesses & keys)

    # Resolve shared readers through imports. A module must also access a declared key to be reported.
    by_module = {}
    for path, (files, _, _) in modules.items():
        by_module.setdefault(Path(path).stem, set()).update(files)
    changed = True
    while changed:
        changed = False
        for path, (files, imports, _) in modules.items():
            known = by_module[Path(path).stem]
            reachable = files.union(*(by_module[name] for name in imports if name in by_module))
            if reachable - known:
                known.update(reachable)
                changed = True
    for path, (files, imports, accesses) in modules.items():
        reachable = files.union(*(by_module[name] for name in imports if name in by_module))
        for d in sorted(decls, key=lambda d: d.name):
            if d.key[0] in accesses and Path(d.source).name in reachable:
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
    C.init(store)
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
