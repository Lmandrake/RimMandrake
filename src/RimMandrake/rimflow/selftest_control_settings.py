#!/usr/bin/env python3
"""Exercise typed control settings with scratch stores and named fixtures."""
import ast
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import selectors
import shlex
import sqlite3
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

os.environ["RM_CONTROL_UNSEEDED"] = "1"
import control as C
import control_settings as S


ROOT = Path(C.REPO)
SOURCE = "lane.json"
STEP = "ticket-lane-steering"
ENABLED = "lane.enabled"
TOTAL = "lane.total"
STEVE = "lane.steve"
SOURCE_VALUES = {"enabled": True, "total": 4, "hosts": {"SteveDesktop": {"slots": 2}},
                 "ratio": 1.5, "mode": "open", "tags": ["one"], "weights": {"probe": 2}, "note": "order"}
WHY = "exercise the settings store"
PRODUCTION_DECLARATIONS = S.DECLARATIONS
PRODUCTION_RULES = dict(S.RULES)


def declared(name, value_type, key, group=1, **extra):
    return S.Declaration(name, value_type, group, "launches beyond available room", "fixture capacity",
                         STEP, SOURCE, key, **extra)


def declarations():
    return S.registry([
        declared(ENABLED, S.ValueType("bool"), ("enabled",)),
        declared(TOTAL, S.ValueType("int", bounds=(0, 8)), ("total",), rules=("steve-fits-total",)),
        declared(STEVE, S.ValueType("int", bounds=(0, 8)), ("hosts", "SteveDesktop", "slots")),
        declared("lane.ratio", S.ValueType("float", bounds=(0, 3)), ("ratio",)),
        declared("lane.mode", S.ValueType("enum", choices=("open", "hold")), ("mode",)),
        declared("lane.tags", S.ValueType("list", item=S.ValueType("str", bounds=(1, 12)), bounds=(0, 4)), ("tags",)),
        declared("lane.weights", S.ValueType("map", item=S.ValueType("int", bounds=(0, 5)), keys=("probe",)), ("weights",)),
        declared("lane.note", S.ValueType("str", bounds=(1, 40)), ("note",)),
        S.Declaration("other.switch", S.ValueType("bool"), 2, "runs unbounded", "fixture",
                      "caps-and-limits", "other.json", ("switch",)),
        S.Declaration("schedule.switch", S.ValueType("bool"), 3, "unwanted wakes", "fixture",
                      "role-schedule", "schedule.json", ("switch",)),
    ])


def steve_fits_total(values):
    return values[STEVE] <= values[TOTAL]


def refused(error, fn, *words):
    try:
        fn()
    except error as exc:
        assert all(word in str(exc) for word in words), str(exc)
    else:
        raise AssertionError(f"expected {error.__name__} mentioning {words}")


def command(fn, *args):
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(out):
        code = fn(list(args))
    return code, out.getvalue()


def start(tmp, *, migrate=True, legacy=False):
    db = tmp / "control.db"
    if legacy:
        with closing(sqlite3.connect(db)) as c, c:
            c.executescript("""
                CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
                INSERT INTO meta VALUES ('schema', '1'), ('rev', '0');
                CREATE TABLE acts (id TEXT PRIMARY KEY, rev INTEGER NOT NULL UNIQUE, ts REAL NOT NULL, at TEXT,
                    at_pacific TEXT, who TEXT, kind TEXT NOT NULL, scope TEXT, before TEXT, after TEXT,
                    why TEXT NOT NULL, owner_said TEXT, per_ruling TEXT, idem TEXT UNIQUE, undoes TEXT);
            """)
    else:
        C.init(db)
    os.environ["RM_CONTROL_DB"] = str(db)
    (tmp / SOURCE).write_text(json.dumps(SOURCE_VALUES), encoding="utf-8")
    if migrate:
        S.migrate(STEP, root=tmp)
    return db


def acts(db):
    with closing(C.connect(db)) as c:
        return C.rev(c), [dict(row) for row in c.execute("SELECT * FROM acts ORDER BY rev")]


def accesses(path):
    return ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))


def deterministic(nodes):
    blocked = {"claude", "codex", "gpt_consult", "openai", "anthropic", "claude_cli", "codex_cli", "model_client"}
    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [alias.name for alias in node.names] + [getattr(node, "module", "") or ""]
            assert not any(blocked.intersection(name.lower().split(".")) for name in names), names
        if isinstance(node, ast.Call):
            for part in ast.walk(node):
                if isinstance(part, (ast.Name, ast.Attribute)):
                    name = part.id if isinstance(part, ast.Name) else part.attr
                    assert name.lower() not in blocked, ast.unparse(node)
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    value = part.value
                    assert Path(value).name.lower() not in blocked and not value.endswith(".md"), ast.unparse(node)


def reader_nodes(path):
    """Imports, setting-reading functions, and module-level paths those functions read."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    paths = {}
    for stmt in tree.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            yield stmt
        if isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call):
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    paths[target.id] = stmt.value
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            calls_setting = any(
                isinstance(n, ast.Call) and (
                    (isinstance(n.func, ast.Name) and n.func.id in S._SETTING_CALLS)
                    or (isinstance(n.func, ast.Attribute) and n.func.attr in S._SETTING_CALLS)
                )
                for n in ast.walk(node)
            )
            if calls_setting:
                for part in ast.walk(node):
                    yield part
                    if not isinstance(part, ast.Call):
                        continue
                    method = part.func
                    path = None
                    if isinstance(method, ast.Attribute) and method.attr in {"read_text", "read_bytes", "open"}:
                        path = method.value
                    elif isinstance(method, ast.Name) and method.id == "open" and part.args:
                        path = part.args[0]
                    if isinstance(path, ast.Name) and path.id in paths:
                        yield paths[path.id]


def t_every_act_is_a_program(tmp):
    import control_snapshot as SNAP
    deterministic(accesses(Path(S.__file__)))
    deterministic(accesses(Path(SNAP.__file__)))
    for node in accesses(Path(C.__file__)):
        if isinstance(node, ast.FunctionDef) and node.name in {"admit", "_admit", "condition", "_act", "export_acts"}:
            deterministic(ast.walk(node))
    # every reader of this tree: the background row selftest_settings_legacy_readers.py (reader_checks), at the tip
    for source in ("subprocess.run(['codex'])", "from openai import OpenAI", "Path('policy.md').read_text()",
                   "def read_it():\n    setting('x')\n    subprocess.run(['codex'])\n"):
        refused(AssertionError, lambda s=source: deterministic(ast.walk(ast.parse(s))))

    reader = tmp / "reader.py"
    source = (
        "from pathlib import Path\n"
        "RULE = Path('policy.md')\n"
        "def read_it():\n"
        "    return setting('x') and RULE.read_text()\n"
    )
    for path_read in (source, source.replace("RULE.read_text()", "open(RULE).read()")):
        reader.write_text(path_read, encoding="utf-8")
        refused(AssertionError, lambda: deterministic(reader_nodes(reader)))
        reader.write_text(path_read.replace("policy.md", "config.json"), encoding="utf-8")
        deterministic(reader_nodes(reader))


def t_a_setting_is_declared_in_code(tmp):
    real = PRODUCTION_DECLARATIONS
    assert any(d.source.endswith("list_dispatch.json") for d in real.values())
    assert all(d.name == name and d.danger and d.evidence and d.group in (1, 2, 3) for name, d in real.items())
    entry = declared(TOTAL, S.ValueType("int", bounds=(0, 8)), ("total",))
    refused(ValueError, lambda: S.registry([entry, entry]), TOTAL)
    for field, value in {"name": "", "value_type": None, "group": 0, "danger": "", "evidence": "",
                         "step": "", "source": "", "key": ()}.items():
        refused(ValueError, lambda: S.registry([S.Declaration(**{**vars(entry), field: value})]), field)
    refused(ValueError, lambda: S.ValueType("int"), "bounds")
    refused(ValueError, lambda: S.ValueType("map", item=S.ValueType("bool")), "keys")


def t_a_write_is_checked_against_its_declaration(tmp):
    db = start(tmp)
    snapshot = acts(db)
    for name, value, allowed in (
        (TOTAL, True, "0"), (TOTAL, 9, "8"), (ENABLED, 1, "bool"), ("lane.ratio", float("nan"), "float"),
        ("lane.ratio", "2", "float"), ("lane.mode", "later", "open"), ("lane.tags", ["ok", 1], "str"),
        ("lane.weights", {"wrong": 2}, "probe"), ("lane.weights", {"probe": 6}, "5"), ("lane.note", "", "str"),
    ):
        refused(C.Refused, lambda: S.set_values({name: value}, WHY), name, str(value), allowed)
    refused(C.Refused, lambda: S.setting("lane.enabld"), "lane.enabld", ENABLED)
    refused(C.Refused, lambda: S.set_values({ENABLED: False, "lane.typo": 1}, WHY), "lane.typo")
    assert acts(db) == snapshot and S.setting(ENABLED) is True
    code, output = command(C.main, "set", ENABLED, "false")
    assert code == C.REFUSED and 'Give the reason with --why' in output and acts(db) == snapshot
    code, output = command(C.main, "set", TOTAL, "-1", "--why", WHY)
    assert code == C.REFUSED and TOTAL in output and "int in [0, 8]" in output, output
    assert acts(db) == snapshot
    code, output = command(C.main, "set", "--help")
    assert code == C.OK and "NAME VALUE" in output and "MOD RESOURCE N" in output, output
    assert not S.handles_set(["Graffiti", "coverage_runs", "1", "--by-card", "CARD", "--why", WHY])
    assert S._NARROWED_ROW.checked({"setting": "a", "now": 1, "usual": 2, "what": "x"})["now"] == 1
    for bad_row in ({}, {"setting": "a", "now": 1, "usual": 2}, {"setting": "a", "now": float("nan"), "usual": 2, "what": "x"},
                    {"setting": "a", "now": 1, "usual": 2, "what": "x", "reach": "bogus"}):
        refused(ValueError, lambda r=bad_row: S._NARROWED_ROW.checked(r))
    for name, text, value in (("lane.ratio", "2", 2.0), ("lane.note", "false", "false"),
                              ("lane.mode", "hold", "hold"), ("lane.tags", '["a"]', ["a"]),
                              ("lane.weights", '{"probe": 3}', {"probe": 3})):
        code, output = command(C.main, "set", name, text, "--why", WHY)
        assert code == 0, output
        assert S.setting(name) == value and type(S.setting(name)) is type(value)


def t_the_count_of_mods_at_once_may_be_zero(tmp):
    """His order of 6:24 PM PST 2026-12-16 ("set the number of mods under development to zero"): the count of mods at
    once takes 0 (every unfinished advancing mod reads WAITING); a negative count is still refused."""
    vt = PRODUCTION_DECLARATIONS["mod_pipeline.mods_at_once"].value_type
    assert vt.checked(0) == 0 and vt.parse("0") == 0, vt.allowed()
    refused(ValueError, lambda: vt.checked(-1))
    refused(ValueError, lambda: vt.checked(51))
    # the write through `pipe set` and its read-back, on the production declaration and rules (fresh read of 821d14d)
    name = "mod_pipeline.mods_at_once"
    start(tmp, migrate=False)
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True), patch.dict(S.RULES, PRODUCTION_RULES, clear=True):
        d = S.DECLARATIONS[name]
        source = tmp / d.source
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text('{"mods_at_once": 12}', encoding="utf-8")
        with patch.dict(S.DECLARATIONS, {name: d}, clear=True):
            S.migrate(d.step, root=tmp)
        code, output = command(C.main, "set", name, "0", "--why", WHY)
        assert code == 0 and S.setting(name) == 0 and type(S.setting(name)) is int, (code, output)
        code, output = command(C.main, "set", name, "-1", "--why", WHY)
        assert code == C.REFUSED and "int in [0, 50]" in output and S.setting(name) == 0, (code, output)


def t_a_write_checks_rules_across_settings(tmp):
    db = start(tmp)
    snapshot = acts(db)
    refused(C.Refused, lambda: S.set_values({STEVE: 5}, WHY), STEVE, "5", "steve-fits-total")
    assert acts(db) == snapshot and S.setting(STEVE) == 2
    S.set_values({STEVE: 5, TOTAL: 5}, WHY)
    refused(C.Refused, lambda: S.set_values({TOTAL: 4}, WHY), TOTAL, "steve-fits-total")
    assert S.setting(TOTAL) == 5 and S.setting(STEVE) == 5


def t_a_stale_write_is_refused(tmp):
    db = start(tmp)
    revision, _ = acts(db)
    intervening = C.note("note", "probe", "an act outside the settings table", p=db)
    code, output = command(C.main, "set", ENABLED, "false", "--rev", str(revision), "--why", WHY)
    assert code == C.REFUSED and intervening["id"] in output, output
    assert S.setting(ENABLED) is True and acts(db)[0] == intervening["rev"]
    code, output = command(C.main, "set", ENABLED, "false", "--rev", str(intervening["rev"]), "--why", WHY)
    assert code == 0 and S.setting(ENABLED) is False, output
    revision, _ = acts(db)
    ready = Barrier(2, timeout=5)  # budget: fixture

    def write(value):
        ready.wait()
        try:
            return S.set_values({TOTAL: value}, WHY, expected_rev=revision)
        except C.Refused as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as callers:
        results = list(callers.map(write, (5, 6)))
    winner, = (r for r in results if isinstance(r, dict))
    loser, = (r for r in results if isinstance(r, str))
    assert winner["id"] in loser and acts(db)[0] == winner["rev"] == revision + 1


def t_an_act_binds_at_the_next_launch_decision(tmp):
    db = start(tmp, migrate=False)
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True):
        name = "ticket_lane.enabled"
        d = S.DECLARATIONS[name]
        source = tmp / d.source
        source.parent.mkdir(parents=True)
        source.write_text('{"enabled": true}', encoding="utf-8")
        with patch.dict(S.DECLARATIONS, {name: d}, clear=True):
            S.migrate(d.step, root=tmp)
        spec = {"family": "probe", "unit": "settings-probe", "settings": {name: True}}
        assert S.setting(name) is True
        # A worker already running when the act lands must see it on its next read.
        import time_budget
        probe = """
import sys
import control_settings as settings
print(settings.setting(sys.argv[1]), flush=True)
input()
print(settings.setting(sys.argv[1]))
"""
        with subprocess.Popen([sys.executable, "-c", probe, name], cwd=Path(S.__file__).parent,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
            try:
                with selectors.DefaultSelector() as ready:
                    ready.register(child.stdout, selectors.EVENT_READ)
                    assert ready.select(time_budget.CALL_S), "worker did not report its initial setting"
                    assert child.stdout.readline().strip() == "True"
                S.set_values({name: False}, WHY)
                answer, _ = child.communicate("\n", timeout=time_budget.CALL_S)
                assert child.returncode == 0 and answer.strip() == "False", answer
            finally:
                if child.poll() is None:
                    child.kill()
        original = S.setting

        def read_in_transaction(name, *, conn):
            assert conn.in_transaction
            return original(name, conn=conn)

        with patch.object(S, "setting", side_effect=read_in_transaction):
            result = C.admit(spec, p=db)
            assert not result["ok"] and name in result["why"]
            assert C.run_state("run_settings-probe", p=db) is None
        S.set_values({name: True}, WHY)
        with patch.object(S, "setting", side_effect=read_in_transaction):
            assert C.admit(spec, p=db)["ok"]
        # Fence the admitted-to-ExecCondition race: setting flips after admit -> condition refuses & releases reservations.
        race_spec = {"family": "probe", "unit": "settings-race-1", "mod": "Pyrelands",
                     "resources": [{"resource": "look", "base": 1, "qty": 1}], "settings": {name: True}}
        ad = C.admit(race_spec, p=db)
        assert ad["ok"]
        S.set_values({name: False}, WHY, p=db)
        rc, line = C.condition(ad["run"], p=db)
        assert rc == 1 and name in line and "REFUSED" in line, (rc, line)
        assert C.run_state(ad["run"], p=db)["state"] == "refused"
        res = C._q("SELECT state FROM reservations WHERE run=?", (ad["run"],), p=db)
        assert res == [{"state": "released"}], res
        # Missing row after admit -> condition also refuses & releases reservations.
        S.set_values({name: True}, WHY, p=db)
        miss_spec = {"family": "probe", "unit": "settings-race-2", "mod": "Pyrelands",
                     "resources": [{"resource": "look", "base": 1, "qty": 1}], "settings": {name: True}}
        ad2 = C.admit(miss_spec, p=db)
        assert ad2["ok"]
        with closing(C.connect(db)) as c, c:
            c.execute("DELETE FROM settings WHERE name=?", (name,))
        rc2, line2 = C.condition(ad2["run"], p=db)
        assert rc2 == 1 and "MISSING" in line2 and "REFUSED" in line2, (rc2, line2)
        assert C.run_state(ad2["run"], p=db)["state"] == "refused"
        res2 = C._q("SELECT state FROM reservations WHERE run=?", (ad2["run"],), p=db)
        assert res2 == [{"state": "released"}], res2


def t_one_act_one_record(tmp):
    db = start(tmp)
    before, prior = acts(db)
    code, output = command(C.main, "set", TOTAL, "6", STEVE, "5", "--why", WHY, "--owner-said", "my words",
                           "--by-card", "CARD-1", "--per-ruling", "ruling-1")
    assert code == 0, output
    revision, rows = acts(db)
    assert rows[:-1] == prior and revision == before + 1
    row = rows[-1]
    assert json.loads(row["before"]) == {TOTAL: 4, STEVE: 2}
    assert json.loads(row["after"]) == {TOTAL: 6, STEVE: 5}
    assert row["who"] == C.who() and row["at"].endswith("Z") and row["at_pacific"].endswith(("PST", "PDT"))
    assert (row["why"], row["owner_said"], row["by_card"], row["per_ruling"]) == (WHY, "my words", "CARD-1", "ruling-1")
    assert row["rev"] == revision and row["id"] in output and "undo" in output


def t_undo_is_a_new_act(tmp):
    db = start(tmp)
    act = S.set_values({TOTAL: 6, STEVE: 5}, WHY)
    revision, prior = acts(db)
    code, output = command(C.main, "undo", act["id"], "--why", "restore both", "--by-card", "CARD-2")
    assert code == 0, output
    after, rows = acts(db)
    assert after == revision + 1 and rows[:-1] == prior
    assert rows[-1]["kind"] == "undo" and rows[-1]["undoes"] == act["id"] and rows[-1]["by_card"] == "CARD-2"
    assert (S.setting(TOTAL), S.setting(STEVE)) == (4, 2)
    another = S.set_values({TOTAL: 6}, WHY)
    S.set_values({STEVE: 5}, WHY)
    code, output = command(C.main, "undo", another["id"], "--why", "would break the rule")
    assert code == C.REFUSED and "steve-fits-total" in output and S.setting(TOTAL) == 6, output

    old = S.set_values({TOTAL: 7, STEVE: 6}, WHY)
    S.set_values({TOTAL: 8}, WHY)
    current = S.set_values({TOTAL: 7}, WHY)
    snapshot = acts(db)
    code, output = command(C.main, "undo", old["id"], "--why", "an old command from the digest")
    assert code == C.REFUSED and current["id"] in output, output
    assert acts(db) == snapshot and (S.setting(TOTAL), S.setting(STEVE)) == (7, 6)


def t_an_unreadable_store_starts_nothing(tmp):
    missing = tmp / "absent.db"
    corrupt = tmp / "corrupt.db"
    corrupt.write_text("this is not SQLite", encoding="utf-8")
    locked = tmp / "locked.db"
    C.init(locked)
    spec = {"family": "probe", "unit": "unreadable-probe", "settings": {ENABLED: True}}
    for db, cause in ((missing, "does not exist"), (corrupt, "corrupt")):
        refused(S.SettingUnreadable, lambda: S.setting(ENABLED, p=db), ENABLED, cause)
        refused(S.SettingUnreadable, lambda: C.admit(spec, p=db), ENABLED, cause)
    with closing(sqlite3.connect(locked, isolation_level=None)) as c:
        c.execute("PRAGMA journal_mode=DELETE")
        c.execute("BEGIN EXCLUSIVE")
        refused(S.SettingUnreadable, lambda: S.setting(ENABLED, p=locked), ENABLED, "locked")
        refused(S.SettingUnreadable, lambda: C.admit(spec, p=locked), ENABLED, "locked")
    assert not missing.exists() and C.run_state("run_unreadable-probe", p=locked) is None


def t_a_missing_row_is_a_stop(tmp):
    db = start(tmp, migrate=False)
    for fn in (lambda: S.setting(ENABLED), lambda: S.set_values({ENABLED: True}, WHY)):
        refused(S.SettingMissing, fn, ENABLED, "control_settings.py migrate " + STEP)
    result = C.admit({"family": "probe", "unit": "missing-setting", "settings": {ENABLED: True}}, p=db)
    assert not result["ok"] and ENABLED in result["why"] and STEP in result["why"]
    assert C.run_state("run_missing-setting", p=db) is None and acts(db) == (0, [])


def refuses_start(node):
    return (
        isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)
        and any(isinstance(k, ast.Constant) and k.value == "ok" and isinstance(v, ast.Constant)
                and v.value is False for k, v in zip(node.value.keys, node.value.values))
    )


def no_fallback(nodes):
    for node in nodes:
        if isinstance(node, ast.ExceptHandler) and node.type:
            names = {n.id if isinstance(n, ast.Name) else n.attr for n in ast.walk(node.type)
                     if isinstance(n, (ast.Name, ast.Attribute))}
            if names & {"SettingMissing", "SettingUnreadable"}:
                last = node.body[-1]
                assert isinstance(last, ast.Raise) or refuses_start(last), ast.unparse(node)
                pending = list(node.body)
                while pending:
                    stmt = pending.pop()
                    if isinstance(stmt, ast.Return):
                        assert refuses_start(stmt), ast.unparse(stmt)
                    elif not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        pending.extend(ast.iter_child_nodes(stmt))


def t_no_reader_falls_back_to_a_default(tmp):
    assert "default" not in S.Declaration.__dataclass_fields__
    # every reader of this tree: the background row selftest_settings_legacy_readers.py (reader_checks), at the tip
    for fallback in ("return True", "value = True", "pass",
                     "if name == 'lane.enabled':\n            return True\n        raise"):
        refused(AssertionError, lambda: no_fallback(ast.walk(ast.parse(
            f"def read(name):\n    try:\n        return setting(name)\n"
            f"    except SettingMissing:\n        {fallback}\n"))))
    db = start(tmp, migrate=False, legacy=True)
    refused(S.SettingMissing, lambda: S.setting(ENABLED), ENABLED, STEP)
    with closing(C.connect(db)) as c:
        assert c.execute("SELECT name FROM sqlite_master WHERE name='settings'").fetchone() is None


def t_only_a_migration_step_writes_a_first_row(tmp):
    db = start(tmp, migrate=False, legacy=True)
    code, output = command(C.main, "set", ENABLED, "true", "--why", WHY)
    assert code == C.REFUSED and ENABLED in output and STEP in output, output
    broken = {**SOURCE_VALUES, "total": -1}
    (tmp / SOURCE).write_text(json.dumps(broken), encoding="utf-8")
    refused(C.Refused, lambda: S.migrate(STEP, root=tmp), TOTAL)
    (tmp / SOURCE).write_text(json.dumps({**SOURCE_VALUES, "total": 1}), encoding="utf-8")
    refused(C.Refused, lambda: S.migrate(STEP, root=tmp), "steve-fits-total")
    assert acts(db) == (0, [])
    (tmp / SOURCE).write_text(json.dumps(SOURCE_VALUES), encoding="utf-8")
    with patch.object(S, "REPO", tmp):
        code, output = command(S.main, "migrate", STEP)
    assert code == 0, output
    rev, rows = acts(db)
    assert rev == 1 and len(rows) == 1 and rows[0]["kind"] == "import"
    assert STEP in rows[0]["scope"] and SOURCE in rows[0]["why"]
    assert json.loads(rows[0]["before"]) == {} and S.setting(ENABLED) is True
    with patch.object(S, "REPO", tmp):
        code, output = command(S.main, "migrate", STEP)
    assert "already" in output and acts(db) == (rev, rows), output
    export = tmp / "acts.jsonl"
    C.export_acts(export, p=db)
    published = export.read_bytes()
    S.set_values({ENABLED: False}, WHY, by_card="CARD-3")
    C.export_acts(export, p=db)
    assert export.read_bytes().startswith(published), "adding card provenance changed a previously exported act"
    assert json.loads(export.read_bytes().splitlines()[-1])["by_card"] == "CARD-3"


def t_every_setting_has_a_reader(tmp):
    """The check's planted cases: a setting named only in a docstring, a comment, a test, a fixture or a unit comment is
    unread; one read by name, short name, key path or family is read. The scan of the real tree is the background row
    selftest_store_keys_have_readers.py (about 60 s: every tracked .py)."""
    test = Path(__file__).resolve().parents[1] / "Utils" / "selftest_store_keys_have_readers.py"
    import time_budget
    r = subprocess.run([sys.executable, str(test), "--planted"], capture_output=True, text=True,
                       timeout=time_budget.CALL_S)
    assert r.returncode == 0 and "PASS  planted" in r.stdout, r.stdout + r.stderr


def t_the_census_names_each_unmoved_setting(tmp):
    subprocess.run(["git", "init", "-q", str(tmp)], check=True)
    source = tmp / SOURCE
    source.write_text(json.dumps(SOURCE_VALUES), encoding="utf-8")
    reader = tmp / "reader.py"
    reader.write_text("import json\nconfig = json.load(open('lane.json'))\nprint(config['enabled'])\n", encoding="utf-8")
    indirect = tmp / "indirect.py"
    indirect.write_text("from reader import config\nprint(config.get('total'))\n", encoding="utf-8")
    unrelated = tmp / "definitions.py"
    unrelated.write_text("import json\nprint(json.load(open('lane.json'))['definition'])\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp), "add", SOURCE, reader.name, indirect.name, unrelated.name], check=True)
    with patch.object(S, "REPO", tmp), patch.dict(os.environ, {"RM_CONTROL_DB": str(tmp / "never-open.db")}):
        code, output = command(S.main, "census", "--step", STEP)
        assert code == 1 and all(s in output for s in (ENABLED, TOTAL, STEVE, reader.name, indirect.name)), output
        assert unrelated.name not in output, output
        assert not (tmp / "never-open.db").exists()
        code, output = command(S.main, "census", "--step", "slot-allocator")
        assert code == 1 and "slot-allocator" in output and "no setting" in output, output
        source.write_text("not JSON", encoding="utf-8")
        code, output = command(S.main, "census", "--step", STEP)
        assert code == 2 and SOURCE in output, output
        source.write_text("{}", encoding="utf-8")
        code, output = command(S.main, "census", "--step", STEP)
        assert code == 1 and reader.name in output, output
        indirect.write_text("from control_settings import setting\nprint(setting('lane.total'))\n", encoding="utf-8")
        reader.write_text("from control_settings import setting\nprint(setting('lane.enabled'))\n", encoding="utf-8")
        assert command(S.main, "census", "--step", STEP)[0] == 0
        assert reader.name in S.setting_readers(tmp)


def t_one_command_shows_every_value(tmp):
    start(tmp)
    for filename in ("other.json", "schedule.json"):
        (tmp / filename).write_text('{"switch": false}', encoding="utf-8")
    S.migrate("caps-and-limits", root=tmp)
    act = S.set_values({ENABLED: False}, WHY)
    code, output = command(C.main, "settings")
    assert code == 0 and all(name in output for name in S.DECLARATIONS), output
    assert all(word in output for word in ("false", "MISSING", "role-schedule", "other.switch", WHY,
                                           act["who"], act["at"], act["at_pacific"])), output
    code, output = command(C.main, "settings", ENABLED)
    assert code == 0 and ENABLED in output and STEVE not in output, output
    code, output = command(C.main, "settings", "lane.enabld")
    assert code == C.REFUSED and ENABLED in output, output
    S.migrate("role-schedule", root=tmp)
    code, output = command(C.main, "settings", "schedule.switch")
    assert code == 0 and "schedule.switch = false" in output, output


def history(tmp):
    """A store with an import, a switch act between settings acts, a set, its undo, and a last set whose why holds
    U+2028 (a JSONL line ends only at LF). -> (db, settings rows, revision)."""
    db = start(tmp)
    C.switch("mod:Graffiti", True, "a switch act between settings acts", p=db, now=100)
    act = S.set_values({TOTAL: 6, STEVE: 5}, WHY, owner_said="six and five")
    assert C.undo(act["id"], "put both back", p=db)["ok"]
    S.set_values({"lane.tags": ["one", "two"], "lane.weights": {"probe": 3}}, WHY)
    S.set_values({"lane.ratio": 2.5}, "raise the ratio\u2028after review", per_ruling="ruling-1")
    return db, settings_rows(db), acts(db)[0]


def settings_rows(db):
    with closing(C.connect(db)) as c:
        return [dict(row) for row in c.execute("SELECT * FROM settings ORDER BY name")]


def t_every_act_is_copied_to_git(tmp):
    import control_acts_export as X
    db, _, revision = history(tmp)
    expected = acts(db)[1]
    assert {row["scope"] for row in expected} >= {"settings", f"settings:{STEP}", "mod:Graffiti"}
    for row in expected:
        if row.get("by_card") is None:      # the export leaves out an empty card, as control.export_acts does
            row.pop("by_card", None)
    previous = "".join(json.dumps(act, sort_keys=True, ensure_ascii=False) + "\n" for act in expected[:-1])
    replies = {"rev-parse": "base\n", "hash-object": "blob\n", "read-tree": "", "update-index": "",
               "write-tree": "tree\n", "commit-tree": "new-tip\n"}
    with patch.object(X, "_fetch"), patch.object(X, "_published", return_value=previous), \
            patch.object(X, "_git", side_effect=lambda repo, op, *args, **kwargs: replies[op]) as git, \
            patch.object(X.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as push:
        code, lines = X.run(repo=str(tmp), store=db, reading=tmp / "reading.json")
    assert code == X.OK and lines[-1] == "PUBLISHED new-tip", (code, lines)
    blob = next(c.kwargs["inp"] for c in git.call_args_list if c.args[1] == "hash-object")
    copied = [json.loads(line) for line in blob.split("\n") if line]
    assert copied == expected
    assert json.loads((tmp / "reading.json").read_text(encoding="utf-8"))["rev"] == revision
    assert push.call_args_list[0].args[0] == ["git", "-C", str(tmp), "push", "-q", "origin", "new-tip:refs/heads/main"]


def restore_command(source, destination):
    return command(S.main, "restore", "--from", str(source), "--to", str(destination))


def t_the_store_is_restored_from_the_acts_file(tmp):
    db, rows, revision = history(tmp)
    exported = tmp / "acts.jsonl"
    assert C.export_acts(exported, p=db) == revision
    db.unlink()
    restored = tmp / "restored.db"
    code, output = restore_command(exported, restored)
    assert code == 0 and f"revision {revision}" in output, output
    assert settings_rows(restored) == rows
    assert acts(restored)[0] == revision
    with patch.dict(os.environ, {"RM_CONTROL_DB": str(restored)}):
        assert (S.setting("lane.ratio"), S.setting(TOTAL), S.setting("lane.tags")) == (2.5, 4, ["one", "two"])
    again = tmp / "again.jsonl"
    C.export_acts(again, p=restored)
    assert again.read_bytes() == exported.read_bytes()
    # It never writes over a store: not an existing file, not the store this process uses.
    before = restored.read_bytes()
    code, output = restore_command(exported, restored)
    assert code != 0 and "already exists" in output and restored.read_bytes() == before, output
    live = tmp / "live.db"
    with patch.dict(os.environ, {"RM_CONTROL_DB": str(live)}):
        code, output = restore_command(exported, live)
    assert code != 0 and "control store path" in output and not live.exists(), output
    with patch.object(C, "DEFAULT_DB", str(tmp / "default.db")):
        code, output = restore_command(exported, tmp / "default.db")
    assert code != 0 and not (tmp / "default.db").exists(), output
    process_store = tmp / "process.db"
    with patch.object(C, "db_path", return_value=process_store):
        code, output = restore_command(exported, process_store)
    assert code != 0 and "control store path" in output and not process_store.exists(), output
    # A file that the store could not have written is refused by line, and leaves no store.
    lines = exported.read_text(encoding="utf-8").split("\n")
    gap = tmp / "gap.jsonl"
    gap.write_text("\n".join(lines[:2] + lines[3:]), encoding="utf-8")
    code, output = restore_command(gap, tmp / "gap.db")
    assert code != 0 and "line 3" in output and not (tmp / "gap.db").exists(), output
    last = json.loads(lines[revision - 1])
    last["before"] = json.dumps({"lane.ratio": 9.0})
    forged = tmp / "forged.jsonl"
    forged.write_text("\n".join(lines[:revision - 1] + [json.dumps(last, sort_keys=True, ensure_ascii=False)]) + "\n",
                      encoding="utf-8")
    code, output = restore_command(forged, tmp / "forged.db")
    assert code != 0 and f"line {revision}" in output and "lane.ratio" in output, output
    assert not (tmp / "forged.db").exists()
    last = json.loads(lines[revision - 1])
    last["after"] = json.dumps({"lane.ratio": 9.0})
    forged.write_text("\n".join(lines[:revision - 1] + [json.dumps(last)]) + "\n", encoding="utf-8")
    code, output = restore_command(forged, tmp / "forged.db")
    assert code != 0 and f"line {revision}" in output and "lane.ratio" in output, output
    assert not (tmp / "forged.db").exists()
    first = json.loads(lines[0])
    assert first["kind"] == "import"
    first["before"] = json.dumps({ENABLED: True})
    forged.write_text("\n".join([json.dumps(first), *lines[1:]]), encoding="utf-8")
    code, output = restore_command(forged, tmp / "forged.db")
    assert code != 0 and "line 1" in output and ENABLED in output, output
    assert not (tmp / "forged.db").exists()


def switch_rows(db):
    with closing(C.connect(db)) as c:
        return [dict(row) for row in c.execute("SELECT * FROM switches ORDER BY scope, layer")]


def switch_history(tmp):
    """A store whose switches went through every writer of control.py: his hold, a hold imported from the file, his
    design allowance, his lift, a migrated hold, an off with an extra, an off over it and its undo, a timed off, a
    stop and its undo, and an off switched on. -> (db, settings rows, switch rows, revision)."""
    db = start(tmp, migrate=False)
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS), patch.object(S, "RULES", PRODUCTION_RULES):
        here = tmp / "src/RimMandrake/rimflow"
        here.mkdir(parents=True)
        for name, value in {"mod_owner_hold.json": {"holds": [{"mod": "Contagion", "date": "2026-11-16",
                                                                "said": "migrated words"}]},
                            "host_work_switch.json": {"switches": []},
                            "raid_pause.json": {"paused": False, "since": "", "why": "", "allow": [], "allow_why": {}},
                            "red_dispatch.json": {"enabled": True}, "quiet_scan.json": {"enabled": True}}.items():
            (here / name).write_text(json.dumps(value), encoding="utf-8")
        S.migrate("holds-and-pauses", root=tmp, p=db)
    C.hold_owner("Stillsand", "his words", date="2026-11-16", p=db, now=100)
    C.allow_design_owner("Stillsand", "design text may run", "2026-11-17", p=db, now=101)
    C.switch("mod:Cauldron", True, "his hold (mod_owner_hold.json): file words", layer="owner", said="file words",
             date="2026-11-15", idem="import:owner:Cauldron:2026-11-15:abc", per_ruling="mod_owner_hold.json",
             extra={"design_allowed": {"said": "file allowance", "date": "2026-11-15"}}, p=db, now=102)
    C.hold_owner("FeverWood", "fever words", p=db, now=103)
    C.lift_owner("FeverWood", said="lift it", p=db, now=104)
    C.switch("mod:DirectSun", True, "design text only", extra={"design_ok": True}, p=db, now=105)
    over = C.switch("mod:DirectSun", True, "everything off", owner_said="off for now", p=db, now=106)
    assert C.undo(over["act"]["id"], "put the design-only off back", p=db, now=107)["ok"]
    C.switch("item:SOME_ITEM", True, "timed off", until=5000.0, p=db, now=108)
    C.switch("mod:Graffiti", True, "off, then stopped", p=db, now=109)
    stopped = C.stop("Graffiti", "at_easy_spot", "stop the mod", p=db, now=110)
    assert C.undo(stopped["act"]["id"], "withdraw the stop", p=db, now=111)["ok"]
    C.switch("mod:ColdStorage", True, "off a while", p=db, now=112)
    C.switch("mod:ColdStorage", False, "on again", p=db, now=113)
    return db, settings_rows(db), switch_rows(db), acts(db)[0]


def t_the_restore_rebuilds_the_switches(tmp):
    db, rows, switches, revision = switch_history(tmp)
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS), patch.object(S, "RULES", PRODUCTION_RULES):
        holds = S.setting("owner_holds.mods", p=db)
        assert sorted(h["mod"] for h in holds) == ["Cauldron", "Contagion", "Stillsand"], holds
        exported = tmp / "acts.jsonl"
        assert C.export_acts(exported, p=db) == revision
        restored = tmp / "restored.db"
        code, output = restore_command(exported, restored)
        assert code == 0 and f"revision {revision}" in output and "rebuilt from acts" not in output, output
        assert switch_rows(restored) == switches, (switch_rows(restored), switches)
        assert settings_rows(restored) == rows
        assert S.setting("owner_holds.mods", p=restored) == holds
        # An export written before acts carried the whole row: his holds still hold, with his words and day; an
        # extra that no act recorded is left empty and named; a later act's record of the row settles it.
        lines = []
        for line in exported.read_text(encoding="utf-8").split("\n")[:-1]:
            act = json.loads(line)
            after = json.loads(act["after"])
            if act["kind"] in ("off", "hold") and isinstance(after, dict):
                act["after"] = json.dumps({k: after[k] for k in ("layer", "until", "why")}, sort_keys=True)
            lines.append(json.dumps(act, sort_keys=True, ensure_ascii=False))
        legacy = tmp / "legacy.jsonl"
        legacy.write_text("\n".join(lines) + "\n", encoding="utf-8")
        old = tmp / "legacy.db"
        code, output = restore_command(legacy, old)
        assert code == 0 and "2 switch row(s) rebuilt" in output, output     # no later act read these two rows
        assert "plain switch: item:SOME_ITEM (control), mod:Cauldron (owner)\n" in output + "\n", output
        got = {(r["scope"], r["layer"]): r for r in switch_rows(old)}
        for want in switches:
            row = got.pop((want["scope"], want["layer"]))
            # the two plain rows named above: no later act carried their extra (the control row's class rode on it)
            if (want["scope"], want["layer"]) in (("mod:Cauldron", "owner"), ("item:SOME_ITEM", "control")):
                assert row == dict(want, extra=None), row
            else:
                assert row == want, (row, want)
        assert not got, got
        assert [h["mod"] for h in S.setting("owner_holds.mods", p=old)] == ["Cauldron", "Contagion", "Stillsand"]
    # A switch row that the acts contradict is refused by line, and leaves no store.
    lines = exported.read_text(encoding="utf-8").split("\n")
    number = next(n for n, line in enumerate(lines, 1) if line and json.loads(line)["kind"] == "lift")
    act = json.loads(lines[number - 1])
    act["before"] = json.dumps(dict(json.loads(act["before"]), said="other words"), sort_keys=True)
    forged = tmp / "forged.jsonl"
    forged.write_text("\n".join(lines[:number - 1] + [json.dumps(act, sort_keys=True, ensure_ascii=False)]
                                 + lines[number:]), encoding="utf-8")
    code, output = restore_command(forged, tmp / "forged.db")
    assert code != 0 and f"line {number}" in output and "mod:FeverWood" in output, output
    assert not (tmp / "forged.db").exists()


def t_the_restore_reads_a_classified_row_by_its_meaning(tmp):
    """temporary_stop.migrate writes a row's extra in its own key order while its classify act holds the extra
    sorted. A later act that read the row records those live bytes; the restore takes that row, and still refuses a
    row whose extra means something else (acts.jsonl line 1166, ct_001166, 2026-12-15)."""
    import temporary_stop as TSM
    db = start(tmp, migrate=False)
    # an off written before switch() classed its rows (as ct_001022 was): the row is unclassed until migrate
    with patch.object(TSM, "repair", lambda scope, why, said, until, extra, now: (until, extra, [])):
        C.switch("mod:Graffiti", True, "stop the flailing mod", owner_said="please stop it", p=db, now=100)
    assert [x["scope"] for x in TSM.migrate(True, now=200, p=db)] == ["mod:Graffiti"]
    live = switch_rows(db)[0]["extra"]
    assert live == json.dumps(json.loads(live), sort_keys=True), live     # the writer now writes its act's bytes
    # the rows written before 2026-12-15 hold migrate's insertion order: plant that order (keys reversed)
    def unsorted(v):
        return {k: unsorted(v[k]) for k in reversed(list(v))} if isinstance(v, dict) else v
    planted = json.dumps(unsorted(json.loads(live)))
    assert planted != live and json.loads(planted) == json.loads(live)
    with closing(C.connect(db)) as c, c:
        c.execute("UPDATE switches SET extra=? WHERE scope='mod:Graffiti'", (planted,))
    C.switch("mod:Graffiti", True, "stop it again, by card", owner_said="the card", p=db, now=300)
    switches, revision = switch_rows(db), acts(db)[0]
    exported = tmp / "acts.jsonl"
    assert C.export_acts(exported, p=db) == revision
    code, output = restore_command(exported, tmp / "restored.db")
    assert code == 0 and f"revision {revision}" in output, output
    assert switch_rows(tmp / "restored.db") == switches
    # an extra whose meaning differs is still refused, by line
    lines = exported.read_text(encoding="utf-8").split("\n")
    number = revision
    act = json.loads(lines[number - 1])
    before = json.loads(act["before"])
    ex = json.loads(before["extra"])
    ex["temporary_stop"]["what"] = "something else"
    act["before"] = json.dumps(dict(before, extra=json.dumps(ex)), sort_keys=True)
    forged = tmp / "forged.jsonl"
    forged.write_text("\n".join(lines[:number - 1] + [json.dumps(act, sort_keys=True, ensure_ascii=False)]
                                 + lines[number:]), encoding="utf-8")
    code, output = restore_command(forged, tmp / "forged.db")
    assert code != 0 and f"line {number}" in output and "mod:Graffiti" in output, output
    assert not (tmp / "forged.db").exists()


def digest(tmp, date, cut, db):
    """One daily digest over the store `db` alone (every other source read and empty; db None: a digest from before
    the store source). -> (agents' page, owner file or None)."""
    import delegated_digest as D
    if D.SRC not in sys.path:
        sys.path.insert(0, D.SRC)
    from contracts import blind as BL, blind_core as BC
    reads = {source: D._read() for source in D.SOURCES if source != "store_act"}
    if db is not None:
        reads["store_act"] = D.store_act_read(p=db)
    out, owner = tmp / "out", tmp / "owner"
    fx_rules = (str(ROOT / "src/RimMandrake/rimflow/fixtures/settings/Utils/slot_rules.json"),
                str(ROOT / "src/RimMandrake/rimflow/fixtures/settings/Utils/ops_watch_rules.json"))
    with patch.object(D, "OWNER_DIR", str(owner)), patch.object(BC, "RULE_FILES", fx_rules):
        code = D.main(["--date", date, "--cut", cut, "--state", str(tmp / "state.json"), "--out-dir", str(out),
                       "--errors", str(tmp / "errors.log")], sources=(reads, BL.Identity(frozenset(), frozenset())))
    assert code == 0
    owner = owner / f"store_acts_{date}.md"
    return ((out / f"delegated_digest_{date}.md").read_text(encoding="utf-8"),
            owner.read_text(encoding="utf-8") if db is not None else None)


def t_every_act_reaches_the_digest_with_its_undo(tmp):
    import time
    db = start(tmp, migrate=False)
    S.migrate(STEP, root=tmp)      # an act before every digest that reads the store: never listed (the backlog)
    digest(tmp, "2026-11-28", C.utc(time.time() + 1), None)
    state = json.loads((tmp / "state.json").read_text(encoding="utf-8"))
    del state["digests"]["2026-11-28"]["sources"]["store_act"]      # as a digest written before the source existed
    (tmp / "state.json").write_text(json.dumps(state), encoding="utf-8")
    (tmp / "other.json").write_text('{"switch": true}', encoding="utf-8")
    with patch.object(C.time, "time", return_value=time.time() + 5):
        imported = S.migrate("caps-and-limits", root=tmp)[0]
    with patch.object(C.time, "time", return_value=time.time() + 6):
        C.switch("mod:Graffiti", True, "a switch act", p=db)
        first = S.set_values({TOTAL: 6, STEVE: 5}, WHY)
        lifted = C.switch("mod:Graffiti", False, "switch on again", p=db)["act"]
    cut = C.utc(time.time() + 8)
    page, owner = digest(tmp, "2026-11-30", cut, db)
    for act in (imported, first, lifted):
        line = next(ln for ln in owner.splitlines() if act["id"] in ln)
        undo = f"./pipe undo {act['id']} --why" if act is first else "no undo"
        for part in (act["scope"], act["before"], act["after"], act["who"], act["at_pacific"], undo):
            assert part in line, (part, line)
    assert len([ln for ln in owner.splitlines() if ln.startswith("- ct_")]) == 4, owner
    assert "ct_0" not in page and '"lane.total"' not in page and "store acts" in page, page
    assert "4 store act" in page and "ops_watch" in page, page
    assert f"settings:{STEP}" not in owner, owner
    with patch.object(C.time, "time", return_value=time.time() + 10):
        later = S.set_values({"lane.ratio": 2.0}, WHY)
    page, owner = digest(tmp, "2026-12-01", C.utc(time.time() + 20), db)
    lines = [ln for ln in owner.splitlines() if "./pipe undo ct_" in ln]
    assert len(lines) == 1 and later["id"] in lines[0] and '{"lane.ratio": 1.5}' in lines[0], owner
    assert "1 store act" in page, page


def no_live_reads_lint():
    """The lint of the tests' reads (src/RimMandrake/Utils/selftest_tests_read_no_live_settings.py), imported as code."""
    utils = str(ROOT / "src/RimMandrake/Utils")
    sys.path.insert(0, utils) if utils not in sys.path else None
    import selftest_tests_read_no_live_settings as lint
    return lint


def t_a_test_never_reads_a_live_value(tmp):
    lint = no_live_reads_lint()
    # A test process gets a store of its own: never the live store, which is not even created.
    live = tmp / "live" / "store.db"   # stands for C.DEFAULT_DB, under a name that the lint of live reads does not flag
    with patch.object(C, "DEFAULT_DB", str(live)), patch.dict(os.environ, {"RM_UNDER_SELFTEST": "1"}):
        os.environ.pop("RM_CONTROL_DB", None)
        own = C.db_path()
        assert own != str(live) and Path(own).is_file() and not live.exists(), (own, live)
    # The census of the tests lists each read of a settings file that steers the fleet, and of the live store, by line.
    names = sorted(lint.SETTINGS_NAMES)
    planted = [f'open(HERE / "{name}")' for name in names] + [
        "sqlite3.connect(C.DEFAULT_DB)",
        'sqlite3.connect(Path.home() / ".local/state/rimmandrake/control/control.db")',
        f'open(HERE / "fixtures" / "{names[0]}")',
        'open(tmp / "mod_owner_hold.json")',
    ]
    found = lint.live_paths("\n".join(planted))
    expected = [(line, name) for line, name in enumerate(names, 1)] + [
        (len(names) + 1, "DEFAULT_DB"),
        (len(names) + 2, ".local/state/rimmandrake/control/control.db"),
    ]
    assert found == expected, (found, expected)
    # Each settings file has the fixture that a test process reads in its place.
    for relative in sorted(lint.SETTINGS):
        fixture = lint.PIPELINE_FIXTURE / relative
        assert lint.settings_path(ROOT / "src/RimMandrake" / relative) == fixture, relative
        json.loads(fixture.read_text(encoding="utf-8"))
    # The door is red on a live read of a settings file, through an alias and of the store, and passes a fixture.
    problems = list(lint.guard_problems(tmp))
    assert not problems, problems


def t_each_starter_of_work_reads_what_binds_it(tmp):
    """The census of the starters of work (rimflow/work_starters.py) is green on this tree and red on each planted fault:
    its own tests, run whole (selftest_work_starters_census.py)."""
    # The census's own test is a pipeline test row whose inputs are every rimflow/ and Utils/ module, so the door runs
    # it whenever this promise could break. Run here too, it cost 33 s of each run of this file (item
    # RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED). Red when the row is gone or no longer covers them.
    import shared_lists
    test = "src/RimMandrake/rimflow/selftest_work_starters_census.py"
    rows = [c for c in shared_lists.need_pipeline_tests(ROOT)["tests"] if c["test"] == test]
    assert (ROOT / test).is_file() and len(rows) == 1, rows
    from publish import pipeline_delta
    for probe, added in (("src/RimMandrake/rimflow/work_starters.py", False),
                         ("src/RimMandrake/Utils/a/new_starter.py", True),
                         ("src/RimMandrake/rimflow/new_starter.py", True),
                         ("src/RimMandrake/rimflow/sub/new_starter.py", True)):
        selected = list(pipeline_delta(str(tmp), rows, [probe], {probe} if added else set(), {}, str(ROOT)))
        assert [c["test"] for c, _ in selected] == [test], (probe, rows[0])


def t_each_migration_step_keeps_every_launch_decision(tmp):
    """Offline sweeps (lane_sweep, tick_sweep) and direct readers give equal decisions with the old file and with the
    migrated store for each migrated step."""
    import lane_sweep as LS
    import list_dispatch as LD
    import machine_line as ML
    import maturation_dispatch as MD
    import settings_source as SS

    fixture_file = SS.PIPELINE_FIXTURE / "rimflow/list_dispatch.json"
    mod_fixture = SS.PIPELINE_FIXTURE / "rimflow/maturation_dispatch.json"
    red_fixture = SS.PIPELINE_FIXTURE / "rimflow/red_dispatch.json"
    quiet_fixture = SS.PIPELINE_FIXTURE / "rimflow/quiet_scan.json"
    old_cfg = json.loads(fixture_file.read_text(encoding="utf-8"))
    old_mod_cfg = json.loads(mod_fixture.read_text(encoding="utf-8"))
    old_red_cfg = json.loads(red_fixture.read_text(encoding="utf-8"))
    old_quiet_cfg = json.loads(quiet_fixture.read_text(encoding="utf-8"))
    stage = tmp / "stage"
    for rel_name in ("list_dispatch.json", "maturation_dispatch.json", "mod_owner_hold.json",
                     "host_work_switch.json", "raid_pause.json", "red_dispatch.json", "quiet_scan.json",
                     "dispatcher_schedule.json"):
        dst = stage / "src/RimMandrake/rimflow" / rel_name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text((SS.PIPELINE_FIXTURE / "rimflow" / rel_name).read_text(encoding="utf-8"), encoding="utf-8")

    db = tmp / "migrated.db"
    C.init(db)
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True), \
            patch.dict(os.environ, {"RM_CONTROL_DB": str(db)}):
        for step_name in ("ticket-lane-steering", "mod-pipeline-steering", "holds-and-pauses", "caps-and-limits",
                          "lane-flags", "role-models", "role-model-fresh-reader-claude", "role-model-codex-art"):
            S.migrate(step_name, root=stage)
        S.seed_fixture_store(db, steps=[name for name in S.STEPS if name.startswith("steering-")])
        # Step 1 & Step 5 direct readers: store-backed configs equal pre-move files on every migrated key.
        store_cfg = LD.load_cfg()
        for d in PRODUCTION_DECLARATIONS.values():
            # The new waiting-start controls have no historical lane-file counterpart; their off/null migration
            # and enabled behaviour are exercised by selftest_waiting_starts.t_lower_lines_are_stored.
            # The art daemon had no setting before its two (selftest_drawtogether.py).
            if d.source == "src/RimMandrake/rimflow/list_dispatch.json" and d.step not in ("router-waiting-starts", "art-drawing"):
                assert S._source_value(store_cfg, d.key) == S._source_value(old_cfg, d.key), d.name
        assert LD._pause_setting() == LD._file_pause_setting(fixture_file)
        assert LD._game_pause_setting() == {
            **LD._file_game_pause_setting(fixture_file),
            "advancing_mods": old_mod_cfg["advancing"],
        }
        reading = {"load1": 15.0, "load5": 14.5, "load15": 14.0, "cores": 14}
        assert ML.over_line(reading) == ML.over_line(reading, old_cfg)
        assert ML.hand_hold(reading) == ML.hand_hold(reading, old_cfg)
        # Step 1 fresh-reader fixes: pause CLI requires --why, and writes directly to control.db when given --why.
        rc_no_why, out_no_why = command(LD.main, "pause", "off")
        assert rc_no_why == 2 and "--why" in out_no_why and S.setting("ticket_lane.code_review_pause.on") is True, out_no_why
        rc_ok, out_ok = command(LD.main, "pause", "off", "--why", "test lift")
        assert rc_ok == 0 and S.setting("ticket_lane.code_review_pause.on") is False, out_ok
        rc_on, _ = command(LD.main, "pause", "on", "--why", "test restore")
        assert rc_on == 0 and S.setting("ticket_lane.code_review_pause.on") is True
        # Step 2 & Step 5 direct readers: store-backed maturation config + queue table one-home.
        mod_cfg = MD.load_cfg()
        for d in PRODUCTION_DECLARATIONS.values():
            if d.source == "src/RimMandrake/rimflow/maturation_dispatch.json":
                assert S._source_value(mod_cfg, d.key) == S._source_value(old_mod_cfg, d.key), d.name
        assert C.advancing_mods(p=db) == old_mod_cfg["advancing"]
        last_mod = old_mod_cfg["advancing"][-1]
        a_set = S.set_values({"mod_pipeline.advancing": list(old_mod_cfg["advancing"])}, "explicit set", p=db)
        C.queue_act("top", last_mod, "test queue priority", mods=old_mod_cfg["advancing"], p=db)
        assert MD.load_cfg()["advancing"][0] == last_mod
        assert C.shipped_advancing(p=db) == old_mod_cfg["advancing"]
        # One-command-shows-every-value reflects queue order, and undo refuses when superseded by a queue act.
        shown_adv = "\n".join(S.settings("mod_pipeline.advancing", p=db))
        assert f'["{last_mod}"' in shown_adv, shown_adv
        u_res = C.undo(a_set["id"], "stale undo", p=db)
        assert not u_res["ok"] and "queue act" in (u_res["why"] or ""), u_res
        # Restore original order in queue for sweep comparison.
        S.set_values({"mod_pipeline.advancing": old_mod_cfg["advancing"]}, "restore order", p=db)
        assert MD.load_cfg()["advancing"] == old_mod_cfg["advancing"]
        # Step 3 (holds-and-pauses) & Step 5 (caps-and-limits): verify all readers & writers.
        import control_snapshot as SNAP
        import crystallize_weekly as CW
        import fast_add as FA
        import host_work_switch as HWS
        import mod_owner_hold as MOH
        import quiet_scan as QS
        import raid_pause as RP
        import red_dispatch as RD
        old_holds = MOH.load_file(ROOT / "src/RimMandrake/rimflow/fixtures/settings/rimflow/mod_owner_hold.json")
        store_holds = MOH.load()
        assert set(store_holds) == set(old_holds), (sorted(store_holds), sorted(old_holds))
        for m, h in old_holds.items():
            assert store_holds[m]["said"] == h["said"] and store_holds[m]["date"] == h["date"], m
            assert store_holds[m].get("design_allowed") == h.get("design_allowed"), m
        assert HWS.load() == {} and HWS.switched("SteveDesktop") is None
        HWS.set_switch("SteveDesktop", said="pipeline only today", today="2026-12-01")
        assert HWS.switched("SteveDesktop") and "pipeline only today" in HWS.switched("SteveDesktop")
        HWS.lift("SteveDesktop", said="back to all work", today="2026-12-01")
        assert HWS.switched("SteveDesktop") is None
        old_raid = RP.switch(ROOT / "src/RimMandrake/rimflow/fixtures/settings/rimflow/raid_pause.json")
        store_raid = RP.switch()
        assert store_raid == old_raid, (store_raid, old_raid)
        rc_rp, out_rp = command(lambda a: RP.main(a, env={}), "lift", "--why", "test lift")
        assert rc_rp == 0 and RP.paused() is False, (rc_rp, out_rp)
        rc_show, out_show = command(lambda a: RP.main(a, env={}), "show")
        assert rc_show == 0 and "LIFTED" in out_show and "cannot be read" not in out_show, (rc_show, out_show)
        rc_rp2, out_rp2 = command(lambda a: RP.main(a, env={}), "pause", "--why", old_raid["why"])
        assert rc_rp2 == 0 and RP.paused() is True, (rc_rp2, out_rp2)
        S.set_values({"raid_pause.since": old_raid["since"]}, "restore since", p=db)
        # Step 3 & Step 4 fresh-reader fixes: owner_holds.mods direct pipe set refused; setting()/settings()/snapshot stay in sync with hold provenance.
        refused(C.Refused, lambda: S.set_values({"owner_holds.mods": []}, "try bypass", p=db), "mod_owner_hold.py")
        C.hold_owner("FreshTestMod", "hold for settings check", date="2026-12-01", p=db)
        shown_oh = "\n".join(S.settings("owner_holds.mods", p=db))
        assert "FreshTestMod" in shown_oh and "hold for settings check" in shown_oh, shown_oh
        assert any(h["mod"] == "FreshTestMod" for h in S.setting("owner_holds.mods", p=db))
        assert any(h["mod"] == "FreshTestMod" for h in SNAP.build(p=db)["settings"]["owner_holds.mods"])
        C.lift_owner("FreshTestMod", "lift after settings check", p=db)
        assert "FreshTestMod" not in "\n".join(S.settings("owner_holds.mods", p=db))
        assert not any(h["mod"] == "FreshTestMod" for h in S.setting("owner_holds.mods", p=db))
        rc_hws, out_hws = command(HWS.main, "set", "SteveDesktop", "--said", "pipeline only cli")
        assert rc_hws == 0 and "written to control store" in out_hws and "not landed" not in out_hws, (rc_hws, out_hws)
        rc_hws2, out_hws2 = command(HWS.main, "lift", "SteveDesktop", "--said", "lifted cli")
        assert rc_hws2 == 0 and "written to control store" in out_hws2, (rc_hws2, out_hws2)
        rc_mir, out_mir = command(MOH.main, "mirror")
        assert rc_mir == 0 and "one home" in out_mir, (rc_mir, out_mir)
        red_cfg, quiet_cfg = RD.load_cfg(), QS.load_cfg()
        for d in PRODUCTION_DECLARATIONS.values():
            if d.source == "src/RimMandrake/rimflow/red_dispatch.json":
                assert S._source_value(red_cfg, d.key) == S._source_value(old_red_cfg, d.key), d.name
            elif d.source == "src/RimMandrake/rimflow/quiet_scan.json":
                assert S._source_value(quiet_cfg, d.key) == S._source_value(old_quiet_cfg, d.key), d.name
        assert CW.opus_cap() == old_cfg["opus_cap_usd"] and FA.opus_cap() == old_cfg["opus_cap_usd"]
        # restore() works even when RM_CONTROL_UNSEEDED is unset (Step 2 fresh-reader finding 1).
        acts_dump = tmp / "step3_acts.jsonl"
        C.export_acts(acts_dump, p=db)
        restored_db = tmp / "restored_seeded_env.db"
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("RM_CONTROL_UNSEEDED", None)
            S.restore(acts_dump, restored_db)
        assert S.setting("raid_pause.paused", p=restored_db) is True
        # Lane sweep: compare launch decisions with old file vs migrated store across representative regimes.
        regimes = ("idle", "block", "chain", "load_held", "load_burst", "home")
        LS._MEMO.clear()
        with patch.object(LD, "load_cfg", lambda path=None: json.loads(json.dumps(old_cfg))):
            file_res = LS.sweep(regimes, ticks=48)
        LS._MEMO.clear()
        store_res = LS.sweep(regimes, ticks=48)
        LS._MEMO.clear()
        assert file_res["findings"] == store_res["findings"] == [], (file_res["findings"], store_res["findings"])
        assert file_res["cases"] == store_res["cases"], (file_res["cases"], store_res["cases"])
        assert file_res["bundles"] == store_res["bundles"]
        # Tick sweep: compare mod launch decisions with old files vs migrated store (isolated child process).
        tick_probe = (
            "import json, sqlite3, sys\n"
            "from contextlib import closing\n"
            "from pathlib import Path\n"
            "from unittest.mock import patch\n"
            "sys.path[:0] = [sys.argv[1], sys.argv[2]]\n"
            "import tick_sweep as TS, list_dispatch as LD, maturation_dispatch as MD, control_settings as CS\n"
            "old_cfg = json.loads(Path(sys.argv[3]).read_text(encoding='utf-8'))\n"
            "old_mod = json.loads(Path(sys.argv[4]).read_text(encoding='utf-8'))\n"
            "migrated = Path(sys.argv[5]).as_uri() + '?mode=ro'\n"
            "seed = CS.seed_fixture_store\n"
            "def seed_from_migration(path):\n"
            "    with closing(sqlite3.connect(migrated, uri=True)) as source, closing(sqlite3.connect(path)) as dest:\n"
            "        source.backup(dest)\n"
            "    seed(path)\n"
            "with patch.object(CS, 'seed_fixture_store', seed_from_migration):\n"
            "    for base, window in (('stale', 'calm'), ('mixed', 'calm'), ('mixed', 'account_shut_2h')):\n"
            "        reg = TS.regime(base, window)\n"
            "        with patch.object(LD, 'load_cfg', lambda path=None: json.loads(json.dumps(old_cfg))), \\\n"
            "             patch.object(MD, 'load_cfg', lambda path=None: json.loads(json.dumps(old_mod))):\n"
            "            f_tick = TS.run_regime(reg, hours=4)\n"
            "        s_tick = TS.run_regime(reg, hours=4)\n"
            "        assert f_tick['stuck'] == s_tick['stuck'] == [], (reg['name'], f_tick['stuck'], s_tick['stuck'])\n"
            "        assert f_tick['rows'] == s_tick['rows'], (reg['name'], 'tick_sweep rows differed between file and store')\n"
        )
        import time_budget
        tick_run = subprocess.run(
            [sys.executable, "-c", tick_probe, str(ROOT / "src/RimMandrake/Utils"),
             str(ROOT / "src/RimMandrake/rimflow"), str(fixture_file), str(mod_fixture), str(db)],
            capture_output=True, text=True, timeout=time_budget.CALL_S,
        )
        assert tick_run.returncode == 0, tick_run.stdout + tick_run.stderr
        # Unreadable / missing store stops launch readers cleanly, and status/alarm readers return UNMEASURED/(None, why).
        empty_db = tmp / "empty.db"
        C.init(empty_db)
        with patch.dict(os.environ, {"RM_CONTROL_DB": str(empty_db)}):
            refused(S.SettingMissing, lambda: LD.load_cfg(), "ticket_lane.")
            refused(S.SettingMissing, lambda: LD._pause_setting(), "ticket_lane.code_review_pause.on")
            refused(S.SettingMissing, lambda: LD._game_pause_setting(), "ticket_lane.game_work_pause.on")
            refused(S.SettingMissing, lambda: ML.line_of(14), "ticket_lane.machine_load_per_core")
            refused(S.SettingMissing, lambda: MD.load_cfg(), "mod_pipeline.")
            refused(S.SettingMissing, lambda: C.advancing_mods(), "mod_pipeline.advancing")
            refused(S.SettingMissing, lambda: RD.load_cfg(), "red_dispatch.enabled")
            refused(S.SettingMissing, lambda: QS.load_cfg(), "quiet_scan.enabled")
            refused(S.SettingMissing, lambda: CW.opus_cap(), "ticket_lane.opus_cap_usd")
            refused(S.SettingMissing, lambda: FA.opus_cap(), "ticket_lane.opus_cap_usd")
            assert HWS.switched("SteveDesktop") and HWS.UNREADABLE in HWS.switched("SteveDesktop")
            bad_rp = RP.switch()
            assert bad_rp["paused"] is True and bad_rp["unreadable"], bad_rp
            assert ML.alarm_line_of(14)[0] is None and "MISSING" in ML.alarm_line_of(14)[2]
            assert ML.sustained_over(reading)[0] is None and "MISSING" in ML.sustained_over(reading)[1]
            rc_st, out_st = command(lambda _a: LD._claude_status())
            assert rc_st == 2 and "UNMEASURED" in out_st, (rc_st, out_st)


def t_a_migrated_key_leaves_its_file_in_the_same_commit(tmp):
    """Census catches planted unmoved keys and legacy readers on a fixture repo while ignoring unrelated dicts and
    unmigrated sibling keys. The real tree's census is selftest_settings_legacy_readers.py."""
    # The census of this real tree (77 s, every tracked .py) is selftest_settings_legacy_readers.py, a background row:
    # the refresh runs it at the tip (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED).
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True):
        # Build a scratch git repo mimicking post-move list_dispatch.json and test clean + planted faults.
        repo = tmp / "repo"
        (repo / "src/RimMandrake/rimflow").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        cfg_file = repo / "src/RimMandrake/rimflow/list_dispatch.json"
        cfg_file.write_text(json.dumps({"code_review_pause": {"id_patterns": ["^X$"]}, "hosts": {"SteveDesktop": {}}}),
                            encoding="utf-8")
        (repo / "src/RimMandrake/rimflow/list_dispatch.py").write_text(
            "CFG_PATH = 'list_dispatch.json'\n", encoding="utf-8")
        (repo / "unrelated.py").write_text(
            "from rimflow import list_dispatch\nother = {'enabled': True}\nprint(other['enabled'])\n", encoding="utf-8")
        (repo / "idpats.py").write_text(
            "from rimflow import list_dispatch\nimport json\n"
            "raw = json.load(open(list_dispatch.CFG_PATH))\nprint(raw['code_review_pause']['id_patterns'])\n",
            encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        code, lines = S.census("ticket-lane-steering", root=repo)
        assert code == 0, f"expected clean post-move census, got: {lines}"
        # Plant 1: unmoved key re-added to list_dispatch.json -> red.
        cfg_file.write_text(json.dumps({"enabled": True, "code_review_pause": {"id_patterns": ["^X$"]}}),
                            encoding="utf-8")
        code, lines = S.census("ticket-lane-steering", root=repo)
        assert code == 1 and any("ticket_lane.enabled" in ln and "unmoved" in ln for ln in lines), lines
        cfg_file.write_text(json.dumps({"code_review_pause": {"id_patterns": ["^X$"]}}), encoding="utf-8")
        # Plant 2: legacy reader via `from rimflow import list_dispatch` -> red.
        bad = repo / "planted_reader.py"
        bad.write_text(
            "from rimflow import list_dispatch\nimport json\n"
            "raw = json.load(open(list_dispatch.CFG_PATH))\nprint(raw['enabled'], raw['code_review_pause']['on'])\n",
            encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "planted_reader.py"], check=True)
        code, lines = S.census("ticket-lane-steering", root=repo)
        assert code == 1, lines
        assert any("planted_reader.py" in ln and "ticket_lane.enabled" in ln for ln in lines), lines
        assert any("planted_reader.py" in ln and "ticket_lane.code_review_pause.on" in ln for ln in lines), lines


def _snapshot_keeps_one_revision_during_a_write(tmp):
    import control_snapshot as SNAP

    db = start(tmp)
    revision, _ = acts(db)
    read_revision = C.rev
    write = None

    def advance_after_revision(conn):
        nonlocal write
        seen = read_revision(conn)
        if write is None:
            # Let the writer's own revision reads use the original function.
            with patch.object(C, "rev", read_revision):
                write = S.set_values({ENABLED: False}, WHY, p=db)
        return seen

    with patch.object(C, "rev", side_effect=advance_after_revision):
        copy = SNAP.build(p=db)
    assert write is not None and write["rev"] == revision + 1 and S.setting(ENABLED, p=db) is False
    assert (copy["rev"], copy["settings"][ENABLED]) == (revision, True), (
        copy["rev"], copy["settings"][ENABLED], revision)


def t_archmagi_sends_one_whole_copy(tmp):
    """Promise archmagi-sends-one-whole-copy: build() reads every setting, revision, time, owner holds and advancing
    mods from one SQLite snapshot; push() sends one whole file atomically (temp + rename), records its reading, and
    turns SSH failures/timeouts into UNMEASURED without crashing."""
    import control_snapshot as SNAP
    _snapshot_keeps_one_revision_during_a_write(tmp)
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True):
        db = tmp / "archmagi.db"
        C.init(db, seed_settings=False)
        stage = tmp / "stage"
        (stage / "src/RimMandrake/rimflow").mkdir(parents=True)
        (stage / "src/RimMandrake/Utils").mkdir(parents=True)
        for rel in ("list_dispatch.json", "maturation_dispatch.json", "mod_owner_hold.json",
                    "host_work_switch.json", "raid_pause.json", "red_dispatch.json", "quiet_scan.json",
                    "dispatcher_schedule.json", "steering_numbers.seed.json"):
            src = ROOT / "src/RimMandrake/rimflow/fixtures/settings/rimflow" / rel
            (stage / "src/RimMandrake/rimflow" / rel).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        reserve_seed = ROOT / "src/RimMandrake/rimflow/reserve_work_seed.json"
        (stage / "src/RimMandrake/rimflow/reserve_work_seed.json").write_text(reserve_seed.read_text(), encoding="utf-8")
        slot_fx = ROOT / "src/RimMandrake/rimflow/fixtures/settings/Utils/slot_rules.json"
        (stage / "src/RimMandrake/Utils/slot_rules.json").write_text(slot_fx.read_text(encoding="utf-8"), encoding="utf-8")
        seed_plan = json.loads((ROOT / "src/RimMandrake/Utils/account_plan.seed.json").read_text(encoding="utf-8"))["plan"]
        seed_plan.setdefault("machines", {})
        (stage / "account_plan").mkdir(parents=True)
        (stage / "account_plan/plan.json").write_text(json.dumps(seed_plan), encoding="utf-8")
        for step in ("ticket-lane-steering", "mod-pipeline-steering", "holds-and-pauses",
                     "caps-and-limits", "slot-allocator", "role-schedule", "account-plan", "gemini-first",
                     "claude-for-mod-builds", "mod-build-provider", "mod-steward-provider", "mod-blind-provider", "mod-in-game-provider",
                     "local-generation-park", "router-binds", "router-route-marks", "router-reservations", "machine-closed", "router-waiting-starts", "router-reserve-work",
                     "mod-auto-max-live", "mods-at-once", "seat-window-models", "role-models", "role-model-fresh-reader-claude", "role-model-codex-art", "lane-flags", "art-drawing", "role-caps",
                     "steering-judges", "steering-context", "steering-rest", "steering-testing",
                     "steering-bundles", "steering-restart", "steering-version-rounds", "steering-walk-look", "steering-gemini-guardian"):
            S.migrate(step, root=stage, p=db)
        t0 = 1800000000.0
        scope, until = "item:SELFTEST_TIMED_OFF", t0 + 600
        switched = C.switch(scope, True, "snapshot timed switch", until=until, p=db, now=t0 - 1)
        payload = SNAP.build(p=db, now=t0)
        assert payload["schema"] == SNAP.SCHEMA_VERSION and payload["sent_at"] == t0
        assert payload["rev"] == C.rev(C.read(db))
        assert set(PRODUCTION_DECLARATIONS) <= set(payload["settings"])
        assert "Cauldron" in payload["owner_holds"] and "Pyrelands" in payload["advancing"]
        # Simulated SSH runner executes the exact shell-quoted remote command built by push() via /bin/sh -c.
        dest = tmp / "stevedesktop" / "snapshot.json"
        reading = tmp / "snapshot_push.json"
        dest.parent.mkdir()
        old_snapshot = {"schema": SNAP.SCHEMA_VERSION, "rev": payload["rev"] - 1, "sent_at": t0 - 60}
        dest.write_text(json.dumps(old_snapshot), encoding="utf-8")
        replaced = tmp / "snapshot-replaced.json"
        (tmp / "sitecustomize.py").write_text(
            "import json, os\n"
            "from pathlib import Path\n"
            "original_replace = os.replace\n"
            "def observe_replace(source, destination):\n"
            "    old = json.loads(Path(destination).read_bytes())\n"
            "    new = json.loads(Path(source).read_bytes())\n"
            "    original_replace(source, destination)\n"
            f"    Path({str(replaced)!r}).write_text(json.dumps([old, new]), encoding='utf-8')\n"
            "os.replace = observe_replace\n",
            encoding="utf-8",
        )
        seen_cmds = []

        def fake_ssh(cmd, *, input, capture_output, timeout):
            seen_cmds.append((cmd, timeout))
            remote_cmd = cmd[-1]
            assert "b64decode" not in remote_cmd and "exec(" not in remote_cmd, (
                f"remote SSH command must not use base64/exec obfuscation: {remote_cmd[:160]}"
            )
            assert remote_cmd.startswith("python3 "), remote_cmd[:80]
            shell_cmd = shlex.quote(sys.executable) + remote_cmd[len("python3"):]
            return subprocess.run(["/bin/sh", "-c", shell_cmd],
                                  input=input, capture_output=True, timeout=timeout,
                                  env=dict(os.environ, PYTHONPATH=str(tmp)))

        snap_src = (ROOT / "src/RimMandrake/rimflow/control_snapshot.py").read_text(encoding="utf-8")
        assert "b64decode" not in snap_src and "exec(" not in snap_src, (
            "control_snapshot.py must not use base64/exec remote-execution strings"
        )
        rec = SNAP.push(p=db, host="stevedesktop-wsl", remote_path=str(dest), runner=fake_ssh,
                        now=t0, reading_path=reading)
        assert rec["verdict"] == "pushed" and rec["rev"] == payload["rev"], rec
        assert seen_cmds and seen_cmds[0][1] == SNAP.SEND_DEADLINE_S and SNAP.SEND_DEADLINE_S == 300
        # The unit must outlive the code's own send deadline, or systemd kills a slow send first: the unit goes
        # failed (timers.failed_units) and the send never records UNMEASURED. Seen 18 times in 6 h on 2026-12-06
        # with TimeoutStartSec=45s under SEND_DEADLINE_S=300.
        unit = (ROOT / "src/RimMandrake/Utils/systemd/rm-control-snapshot.service").read_text(encoding="utf-8")
        # systemd uses the last assignment in [Service].
        section = timeout_start = ""
        for line in unit.splitlines():
            line = line.strip()
            if line.startswith("["):
                section = line
            key, _, value = line.partition("=")
            if section == "[Service]" and key.strip() == "TimeoutStartSec":
                timeout_start = value.strip()
        m_unit = re.fullmatch(r"(\d+)s?", timeout_start)
        assert m_unit and int(m_unit.group(1)) > SNAP.SEND_DEADLINE_S + S.READ_WAIT_S, (
            f"rm-control-snapshot.service TimeoutStartSec={m_unit and m_unit.group(1)} must exceed "
            f"SEND_DEADLINE_S={SNAP.SEND_DEADLINE_S} + READ_WAIT_S={S.READ_WAIT_S}")
        assert dest.is_file() and not [f for f in dest.parent.iterdir() if f.name.startswith(".snapshot.")]
        written = json.loads(dest.read_text(encoding="utf-8"))
        assert written == payload
        assert replaced.is_file(), "the receiver did not replace the snapshot atomically"
        assert json.loads(replaced.read_text(encoding="utf-8")) == [old_snapshot, payload]
        live_switch = next((row for row in written.get("switches", []) if row["scope"] == scope), None)
        assert live_switch and live_switch["until"] == until, live_switch
        assert written.get("last_act_at") == switched["act"]["ts"], written.get("last_act_at")
        assert json.loads(reading.read_text(encoding="utf-8"))["verdict"] == "pushed"
        # Truncated SSH payload must fail non-zero and leave the previous good snapshot intact.
        trunc_cmd = shlex.quote(sys.executable) + seen_cmds[0][0][-1][len("python3"):]
        r_trunc = subprocess.run(["/bin/sh", "-c", trunc_cmd],
                                 input=b'{"schema": 1, "rev": ', capture_output=True, timeout=SNAP.SEND_DEADLINE_S)
        assert r_trunc.returncode != 0, r_trunc.stdout
        assert json.loads(dest.read_text(encoding="utf-8")) == payload
        assert not [f for f in dest.parent.iterdir() if f.name.startswith(".snapshot.")]
        # SSH timeout and non-zero exit both record UNMEASURED cleanly (next minute retries).
        def timeout_ssh(cmd, *, input, capture_output, timeout):
            raise subprocess.TimeoutExpired(cmd, timeout)

        rec_to = SNAP.push(p=db, runner=timeout_ssh, now=t0, reading_path=reading)
        assert rec_to["verdict"] == "UNMEASURED" and "timed out" in rec_to["cause"], rec_to

        def fail_ssh(cmd, *, input, capture_output, timeout):
            return subprocess.CompletedProcess(cmd, 255, b"", b"ssh: connect failed")

        rec_err = SNAP.push(p=db, runner=fail_ssh, now=t0, reading_path=reading)
        assert rec_err["verdict"] == "UNMEASURED" and "exit 255" in rec_err["cause"], rec_err


def t_a_windows_reader_reads_the_copy(tmp):
    """Promise a-windows-reader-reads-the-copy: under Windows python (no fcntl; modcheck runs as python.exe on
    SteveDesktop), the reader of the copy imports and reads a whole copy; a missing copy is SettingUnreadable and the
    raid pause reads it as a pause that keeps the chains its file lists, never a crash (HARNESS_REPAIR_CAUSE_4E52E202_3:
    J20261206T010504Z-617442 died at `import fcntl`, no sheet)."""
    good = tmp / "snapshot.json"
    good.write_text(json.dumps({"schema": 1, "rev": 7, "sent_at": time.time(), "settings": {}, "owner_holds": {}}),
                    encoding="utf-8")
    probe = (
        "import json, os, sys\n"
        "sys.modules['fcntl'] = None\n"          # import fcntl raises ImportError, as on Windows python
        "sys.path.insert(0, %r)\n"
        "import control_snapshot as SNAP, control_settings as S, raid_pause as RP\n"
        "assert SNAP.read_copy(sys.argv[1])['rev'] == 7\n"
        "os.environ['RM_CONTROL_SNAPSHOT'] = sys.argv[2]\n"
        "try:\n"
        "    SNAP.read_copy()\n"
        "    raise SystemExit('a missing copy read')\n"
        "except S.SettingUnreadable as e:\n"
        "    assert 'missing' in str(e), e\n"
        "chains = json.load(open(RP.settings_path(RP.SWITCH), encoding='utf-8')).get('chains') or {}\n"
        "s = RP.switch()\n"
        "assert s['paused'] and 'snapshot missing' in (s['unreadable'] or ''), s\n"
        "assert s['chains'] == chains, (s['chains'], chains)\n"
        "for mod, cs in chains.items():\n"
        "    for c in cs:\n"
        "        assert RP.chain_paused(mod, c), (mod, c)\n"
        "print('READ', len(chains))\n"
    ) % str(ROOT / "src/RimMandrake/rimflow")
    env = {k: v for k, v in os.environ.items() if not k.startswith("RM_CONTROL")}
    import time_budget
    r = subprocess.run([sys.executable, "-c", probe, str(good), str(tmp / "missing.json")], env=env,
                       capture_output=True, text=True, timeout=time_budget.CALL_S)
    assert r.returncode == 0 and "READ" in r.stdout, (r.returncode, r.stdout[-500:], r.stderr[-1500:])


def t_a_stale_copy_stops_new_work_on_stevedesktop(tmp):
    """Promise a-stale-copy-stops-new-work-on-stevedesktop: on SteveDesktop, readers read the snapshot copy and raise
    SettingUnreadable naming the age when missing, unreadable or older than STALE_COPY_S; steve_lane_sweep proves zero
    new jobs start while stale and catches a planted mutant that ignores the stale copy."""
    import control_snapshot as SNAP
    import host_work_switch as HWS
    import list_dispatch as LD
    import mod_owner_hold as MOH
    import time_budget
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True):
        db = tmp / "archmagi.db"
        C.init(db, seed_settings=False)
        stage = tmp / "stage"
        (stage / "src/RimMandrake/rimflow").mkdir(parents=True)
        (stage / "src/RimMandrake/Utils").mkdir(parents=True)
        for rel in ("list_dispatch.json", "maturation_dispatch.json", "mod_owner_hold.json",
                    "host_work_switch.json", "raid_pause.json", "red_dispatch.json", "quiet_scan.json",
                    "dispatcher_schedule.json", "steering_numbers.seed.json"):
            src = ROOT / "src/RimMandrake/rimflow/fixtures/settings/rimflow" / rel
            (stage / "src/RimMandrake/rimflow" / rel).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        slot_fx = ROOT / "src/RimMandrake/rimflow/fixtures/settings/Utils/slot_rules.json"
        (stage / "src/RimMandrake/Utils/slot_rules.json").write_text(slot_fx.read_text(encoding="utf-8"), encoding="utf-8")
        seed_plan = json.loads((ROOT / "src/RimMandrake/Utils/account_plan.seed.json").read_text(encoding="utf-8"))["plan"]
        seed_plan.setdefault("machines", {})
        (stage / "account_plan").mkdir(parents=True)
        (stage / "account_plan/plan.json").write_text(json.dumps(seed_plan), encoding="utf-8")
        for step in ("ticket-lane-steering", "mod-pipeline-steering", "holds-and-pauses",
                     "caps-and-limits", "slot-allocator", "role-schedule", "account-plan", "gemini-first",
                     "claude-for-mod-builds", "mod-build-provider", "mod-steward-provider", "mod-blind-provider", "mod-in-game-provider",
                     "local-generation-park", "router-binds", "router-route-marks", "router-reservations", "machine-closed", "router-waiting-starts",
                     "mod-auto-max-live", "mods-at-once", "seat-window-models", "role-models", "role-model-fresh-reader-claude", "role-model-codex-art", "lane-flags", "art-drawing", "role-caps",
                     "steering-judges", "steering-context", "steering-rest", "steering-testing",
                     "steering-bundles", "steering-restart", "steering-version-rounds", "steering-walk-look", "steering-gemini-guardian"):
            S.migrate(step, root=stage, p=db)
        snap_file = tmp / "snapshot.json"
        now = time.time()
        SNAP.write_local(SNAP.build(p=db, now=now), snap_file)
        # Fresh copy: all readers succeed from snapshot even when local RM_CONTROL_DB points to a nonexistent path.
        with patch.dict(os.environ, {"RM_CONTROL_SNAPSHOT": str(snap_file),
                                     "RM_CONTROL_DB": str(tmp / "unused_local.db")}):
            assert SNAP.use_snapshot() is True
            assert S.setting("ticket_lane.enabled") is True
            assert S.setting("ticket_lane.steve_slots") == S.setting("ticket_lane.steve_slots", p=db)
            assert "Cauldron" in MOH.load()
            assert "Pyrelands" in C.advancing_mods()
            assert HWS.switched("SteveDesktop") is None
            assert LD._game_pause_setting()["on"] is True
            ok_fresh, _ = SNAP.check_fresh(now=now + SNAP.STALE_COPY_S - 1)
            assert ok_fresh
            # Stale copy (> STALE_COPY_S): every reader raises SettingUnreadable / fail-closed naming the age.
            old_payload = SNAP.build(p=db, now=now - SNAP.STALE_COPY_S - 45)
            SNAP.write_local(old_payload, snap_file)
            refused(S.SettingUnreadable, lambda: S.setting("ticket_lane.enabled"), "stale", "age")
            refused(S.SettingUnreadable, lambda: S.read_snapshot(("ticket_lane.enabled",)), "stale", "age")
            refused(S.SettingUnreadable, lambda: S.overlay_step("ticket-lane-steering", {}), "stale", "age")
            refused(S.SettingUnreadable, lambda: C.advancing_mods(), "stale", "age")
            refused(MOH.Unreadable, lambda: MOH.load(), "stale", "age")
            sw_stale = HWS.switched("SteveDesktop")
            assert sw_stale and HWS.UNREADABLE in sw_stale and "stale" in sw_stale, sw_stale
            ok_stale, detail = SNAP.check_fresh()
            assert not ok_stale and "stale" in detail and "age" in detail, detail
            # Valid JSON with malformed hold data must also stop.
            malformed_payload = SNAP.build(p=db, now=now)
            malformed_payload["mod_switches"] = [1]
            SNAP.write_local(malformed_payload, snap_file)
            refused(S.SettingUnreadable, SNAP.snapshot_holds, "mod_switches")
            ok_malformed, detail = SNAP.check_fresh()
            assert not ok_malformed and "mod_switches" in detail, detail
            # Corrupt and missing copies also stop.
            snap_file.write_text("{corrupt", encoding="utf-8")
            refused(S.SettingUnreadable, lambda: S.setting("ticket_lane.enabled"), "unreadable")
            snap_file.unlink()
            refused(S.SettingUnreadable, lambda: S.setting("ticket_lane.enabled"), "missing")
        # Offline steve_lane_sweep stale-snapshot regime: 0 violations normally, STALE_COPY_ADMITTED with mutant.
        # 4 h with 1.5 h stale: the jobs queued in the stale hours still finish after it (10 h took 5.3 s, 4 h 2.1 s;
        # item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)
        sweep_probe = (
            "import sys; sys.path.insert(0, sys.argv[1])\n"
            "import steve_lane_sweep as SLS\n"
            "sys.path.insert(0, sys.argv[2])\n"
            "import control as C; C.init()\n"
            "reg = SLS.base(hours=4, stale_snapshot=[[2, 3.5]], events=[{'kind': 'jobs', 'at_h': 2.5, 'n': 4}])\n"
            "clean = SLS.run_regime(reg)\n"
            "assert not clean['violations'], clean['violations']\n"
            "assert clean['measures']['jobs_done'] > 0, clean['measures']\n"
            "mut = SLS.run_regime(reg, plant='stale_copy_ignored')\n"
            "assert any(v['check'] == 'STALE_COPY_ADMITTED' for v in mut['violations']), mut['violations']\n"
        )
        import time_budget
        sr = subprocess.run([sys.executable, "-c", sweep_probe, str(ROOT / "src/RimMandrake/Utils/testq"), str(ROOT / "src/RimMandrake/rimflow")],
                            env=dict(os.environ, RM_CONTROL_DB=str(tmp / "sweep.db"), RM_CONTROL_UNSEEDED="0", RM_UNDER_SELFTEST="1"),
                            capture_output=True, text=True, timeout=time_budget.CALL_S)
        assert sr.returncode == 0, sr.stdout + sr.stderr


def _slot_replay_series(t0):
    """Recorded-style allocator input series exercising BENCH presence, AFK, BURN, ALMOST_OUT, DARK,
    5-hour session brake, disk brake (at 220 GB and 180 GB), and Steve lane status on a fake clock."""
    def ops_val(free_gb, stall_min=0.0, inv=0):
        return {
            "ok": True,
            "root_free_gb": free_gb,
            "steve_unowned_stall_min": stall_min,
            "steve_invalid_streak": inv,
        }
    return [
        # 1. Healthy CRUISE with owner active at BENCH (owner_window_min=3 < bench_min=30)
        (t0, {"account": "system", "week_pct_left": 70.0, "week_pct_used": 30.0, "hours_to_week_reset": 100.0,
              "week_resets_at": "2026-12-08T20:00:00Z", "session_pct_used": 20.0, "source": "MEASURED",
              "owner_window_min": 3.0, "owner_window_t": t0 - 180, "A1": 20, "D1": 2, "ops": ops_val(450.0)}),
        # 2. +2 h: high surplus approaching reset (starts BURN cross_hold) + PAYDOWN
        (t0 + 7200, {"account": "system", "week_pct_left": 60.0, "week_pct_used": 40.0, "hours_to_week_reset": 30.0,
                     "week_resets_at": "2026-12-08T20:00:00Z", "session_pct_used": 35.0, "source": "MEASURED",
                     "owner_window_min": 90.0, "owner_window_t": t0 - 180, "A1": 120, "D1": 12, "ops": ops_val(440.0)}),
        # 3. +5 h (> cross_hold_h=2 h): enters BURN (N=10, capped by total_max!)
        (t0 + 18000, {"account": "system", "week_pct_left": 58.0, "week_pct_used": 42.0, "hours_to_week_reset": 27.0,
                      "week_resets_at": "2026-12-08T20:00:00Z", "session_pct_used": 35.0, "source": "MEASURED",
                      "owner_window_min": 180.0, "owner_window_t": t0 - 180, "A1": 120, "D1": 12, "ops": ops_val(440.0)}),
        # 4. +6 h: Low runway -> ALMOST_OUT
        (t0 + 21600, {"account": "system", "week_pct_left": 10.0, "week_pct_used": 90.0, "hours_to_week_reset": 100.0,
                      "week_resets_at": "2026-12-08T20:00:00Z", "session_pct_used": 50.0, "source": "MEASURED",
                      "owner_window_min": 180.0, "owner_window_t": t0 - 180, "A1": 40, "D1": 1, "ops": ops_val(430.0)}),
        # 5. +7 h: Near exhaustion -> DARK + 5-hour session brake (> 90%)
        (t0 + 25200, {"account": "system", "week_pct_left": 1.0, "week_pct_used": 99.0, "hours_to_week_reset": 80.0,
                      "week_resets_at": "2026-12-08T20:00:00Z", "session_pct_used": 95.0, "source": "MEASURED",
                      "owner_window_min": 1.0, "owner_window_t": t0 + 25140, "A1": 10, "D1": 0, "ops": ops_val(420.0)}),
        # 6. +8 h: Free disk at 220 GB (above 210 floor, below 250 floor when mutated!) + Steve stall
        (t0 + 28800, {"account": "system", "week_pct_left": 70.0, "week_pct_used": 30.0, "hours_to_week_reset": 100.0,
                      "week_resets_at": "2026-12-08T20:00:00Z", "session_pct_used": 10.0, "source": "MEASURED",
                      "owner_window_min": 1.0, "owner_window_t": t0 + 28740, "A1": 10, "D1": 0, "ops": ops_val(220.0, 45.0, 4)}),
        # 7. +9 h: Disk brake (< 210 GB)
        (t0 + 32400, {"account": "system", "week_pct_left": 70.0, "week_pct_used": 30.0, "hours_to_week_reset": 100.0,
                      "week_resets_at": "2026-12-08T20:00:00Z", "session_pct_used": 10.0, "source": "MEASURED",
                      "owner_window_min": 1.0, "owner_window_t": t0 + 32340, "A1": 10, "D1": 0, "ops": ops_val(180.0, 45.0, 4)}),
    ]


def _run_slot_replay(rules, t0):
    import slot_allocator as SA
    state = {}
    out = []
    for ts, inp in _slot_replay_series(t0):
        dec = SA.decide(dict(inp), state, rules, ts)
        state = dec["state"]
        out.append({k: dec[k] for k in ("mode", "token_mode", "queue_mode", "presence",
                                        "n_total", "seats", "n", "why", "ops")})
    # Also exercise lent_allowance on steven inside and outside his 48 h fresh-reset window: his rule is his step in the
    # account plan (the first plan's), the one home since RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS.
    import account_plan as AP
    plan = AP.first_plan()
    lent_in = SA.lent_allowance({"account": "steven", "pct_left": 80.0, "pct_used": 20.0,
                                 "hours_to_reset": 150.0, "resets_at": None}, t0, plan)
    lent_out = SA.lent_allowance({"account": "steven", "pct_left": 80.0, "pct_used": 20.0,
                                  "hours_to_reset": 50.0, "resets_at": None}, t0, plan)
    return out, lent_in, lent_out


def t_the_slot_allocator_reads_the_store(tmp):
    """Promise the-slot-allocator-reads-the-store: slot_allocator.py, scratch_clone.py, account_pick.py and
    blind_core.py read slot_rules.json settings from control.db through setting() and stop cleanly when rows are
    missing; fallback_n is a declared setting, not a missing-row default."""
    import account_pick as AP
    import scratch_clone as SC
    import slot_allocator as SA
    import settings_source as SS
    slot_fx = SS.PIPELINE_FIXTURE / "Utils/slot_rules.json"
    old_rules = json.loads(slot_fx.read_text(encoding="utf-8"))
    stage = tmp / "stage"
    (stage / "src/RimMandrake/Utils").mkdir(parents=True)
    (stage / "src/RimMandrake/Utils/slot_rules.json").write_text(slot_fx.read_text(encoding="utf-8"), encoding="utf-8")
    db = tmp / "slot.db"
    C.init(db, seed_settings=False)
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True), \
            patch.dict(os.environ, {"RM_CONTROL_DB": str(db)}):
        os.environ.pop("RM_SLOT_RULES", None)
        os.environ.pop("RM_POOL_FLOOR_GB", None)
        # Missing rows -> stop cleanly (never fall back to fallback_n or defaults).
        refused(S.SettingMissing, lambda: SA.load_rules(), "slot_allocator.")
        refused(SC.FloorUnreadable, lambda: SC.pool_floor_bytes(), "slot_allocator.ops.disk_brake_free_gb")
        S.migrate("slot-allocator", root=stage, p=db)
        store_rules = SA.load_rules()
        for d in PRODUCTION_DECLARATIONS.values():
            if d.step == "slot-allocator":
                assert S._source_value(store_rules, d.key) == S._source_value(old_rules, d.key), d.name
        # Verify scratch_clone.pool_floor_bytes() and account_pick.load_lent() track live store writes.
        assert SC.pool_floor_bytes() == int(old_rules["ops"]["disk_brake_free_gb"] * 10**9)
        S.set_values({"slot_allocator.ops.disk_brake_free_gb": 250, "slot_allocator.total_max": 8},
                     "test live bind", p=db)
        assert SC.pool_floor_bytes() == 250 * 10**9
        assert SA.load_rules()["total_max"] == 8
        # The lent set is the account plan's (account_plan.accounts `lent`), never slot_rules.json: with no plan rows in
        # this store there is no lent set (fail closed); with them, steven is lent and blind_core names every account.
        lent, fn = AP.load_lent({})
        assert fn is not None and lent is None, lent
        sys.path.insert(0, str(ROOT / "src/RimMandrake/contracts"))
        import blind_core as BC
        refused(BC.RegistryUnavailable, lambda: BC.account_keys(), "account_plan.accounts")
        S.seed_fixture_store(db, steps=["account-plan"])
        lent, fn = AP.load_lent({})
        assert lent == {"steven"} and fn is not None, lent
        assert "steven" in BC.account_keys()
        # Verify pre-store file exists in repo per Group 3 life cycle.
        assert (ROOT / "src/RimMandrake/Utils/slot_rules.json.pre-store").is_file()


def _run_dispatcher_replay(sch, t0, tmp):
    """Offline replay of real dispatcher.decide() over a deterministic sequence of seat observations on a fake clock."""
    import dispatcher as D
    test_sch = json.loads(json.dumps(sch))
    test_sch.setdefault("no_handoff", {})["conductor_log"] = str(tmp / "conductor_log.md")
    # Add a synthetic wakeable seat alongside real BENCH so the replay exercises stall_after_s, caps, verify_s and handoff_s.
    test_sch.setdefault("seats", {})["WORKER"] = {
        "enabled": True, "wake": True, "recover_dead": False,
        "session_name": "AGENT WORKER", "clone": str(tmp / "clone"), "model": "sonnet",
    }
    st = {"seats": {}, "wakes": [], "recovers": [], "alarms": {}}
    base_sessions = [
        {"name": "CONDUCTOR", "status": "idle", "sessionId": "bench-1", "kind": "interactive", "pid": 10},
        {"name": "AGENT WORKER", "status": "idle", "sessionId": "worker-1", "kind": "interactive", "pid": 11},
    ]

    def make_obs(ticket, consumed=None, events=()):
        return {
            "paused": None,
            "agents": {"state": "MEASURED", "sessions": base_sessions},
            "peek": lambda seat: ticket if seat == "WORKER" else {},
            "events": lambda seat, since: list(events),
            "consumed": lambda seat, rid: consumed,
            "armed": lambda seat: {"pid": 999},
            "alive": lambda pid: True,
        }

    ticks = []
    # Fixed timestamps so changing stall_after_s (60 -> 90) genuinely changes tick 2's ring decision!
    # Tick 1 (t0): idle observed -> no ring yet.
    ticks.append(D.decide(test_sch, st, make_obs({"id": "WORK_ITEM_1", "needs": "offline"}), t0, True))
    # Tick 2 (t0 + 60): rings WORKER when stall_after_s=60, holds when stall_after_s=90.
    ticks.append(D.decide(test_sch, st, make_obs({"id": "WORK_ITEM_1", "needs": "offline"}), t0 + 60, True))
    # Tick 3 (t0 + 90): rings WORKER when stall_after_s=90, pending verify when stall_after_s=60.
    ticks.append(D.decide(test_sch, st, make_obs({"id": "WORK_ITEM_1", "needs": "offline"}), t0 + 90, True))
    # Tick 4 (t0 + 400): unanswered ring -> retry or cooldown.
    ticks.append(D.decide(test_sch, st, make_obs({"id": "WORK_ITEM_1", "needs": "offline"}), t0 + 400, True))
    # Snapshot key schedule-steered decisions (enabled roles, seat_restart config, restart_reconcile limits).
    import restart_reconcile as RR
    import seat_restart as SR
    summary = {
        "ticks": ticks,
        "roles_enabled": {r["name"]: r.get("enabled") for r in test_sch.get("roles") or []},
        "restart_seats": sorted(SR.config(test_sch)),
        "reconcile_limits": RR.limits(test_sch),
    }
    return summary


def t_the_role_schedule_reads_the_store(tmp):
    """Promise the-role-schedule-reads-the-store: dispatcher.py and its readers read dispatcher_schedule.json
    settings from control.db through setting() while role rows remain in git as definitions, and stop cleanly
    when rows are missing."""
    import deadman_check as DC
    import dispatcher as D
    import install_wt_seat_profiles as WT
    import maturation_dispatch as MD
    import maturation_restricted as MR
    import restart_reconcile as RR
    import seat_restart as SR
    import settings_source as SS
    sched_fx = SS.PIPELINE_FIXTURE / "rimflow/dispatcher_schedule.json"
    old_sch = json.loads(sched_fx.read_text(encoding="utf-8"))
    stage = tmp / "stage"
    (stage / "src/RimMandrake/rimflow").mkdir(parents=True)
    (stage / "src/RimMandrake/rimflow/dispatcher_schedule.json").write_text(
        sched_fx.read_text(encoding="utf-8"), encoding="utf-8")
    db = tmp / "sched.db"
    C.init(db, seed_settings=False)
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True), \
            patch.dict(os.environ, {"RM_CONTROL_DB": str(db)}):
        os.environ.pop("RM_SEAT_RESTART_SCHEDULE", None)
        # Missing rows -> stop cleanly (never fall back to defaults, account_gate fails closed!).
        refused(S.SettingMissing, lambda: D.load_schedule(), "role_schedule.")
        refused(S.SettingMissing, lambda: MD.account_gate(dstate={"account_pick": {"key": "KEEP"}}), "role_schedule.")
        S.migrate("role-schedule", root=stage, p=db)
        S.seed_fixture_store(db, steps=["slot-allocator", "steering-restart"])
        # Step role-caps: the role caps are store rows too; with them missing the schedule stops cleanly.
        refused(S.SettingMissing, lambda: D.load_schedule(), "role_schedule.roles.")
        S.migrate("role-caps", root=stage, p=db)
        refused(S.SettingMissing, lambda: D.load_schedule(), "seat_windows.")
        S.migrate("seat-window-models", root=stage, p=db)
        # Step role-models: the scheduled roles' models are store rows; with them missing the schedule stops by name.
        import role_models as RM
        refused(RM.RoleUnreadable, lambda: D.load_schedule(), "role_models.")
        S.migrate("role-models", root=stage, p=db)
        store_sch = D.load_schedule()
        for d in PRODUCTION_DECLARATIONS.values():
            if d.step in ("role-schedule", "role-caps"):
                assert S._source_value(store_sch, d.key) == S._source_value(old_sch, d.key), d.name
        # Role definitions stay in git while on/off toggles bind live from the store across all readers.
        assert {r["name"] for r in store_sch["roles"]} == {r["name"] for r in old_sch["roles"]}
        assert SR.config(SR._schedule()).keys() == SR.config(old_sch).keys()
        assert RR.limits(store_sch) == RR.limits(old_sch)
        assert "BENCH" in WT.restart_seats()
        assert DC.excused("role=Conductor max_age=3d") is False
        assert DC.excused("role=Designer max_age=3d") is True
        go_store, _ = MD.account_gate(dstate={"account_pick": {"key": "KEEP"}})
        assert go_store is True
        # Live store change binds on next read across dispatcher & deadman_check.
        S.set_values({
            "role_schedule.tick_s": 90,
            "role_schedule.roles_enabled": {"Conductor": False, "Operations": True,
                                            "Designer": False, "DesignerCodex": False},
        }, "test live role-schedule bind", p=db)
        updated = D.load_schedule()
        assert updated["tick_s"] == 90
        assert {r["name"]: r["enabled"] for r in updated["roles"]}["Conductor"] is False
        assert DC.excused("role=Conductor max_age=3d") is True
        _role_caps_have_one_home(tmp, db, old_sch)


def _role_caps_have_one_home(tmp, db, old_sch):
    """Step role-caps (item RIMMANDRAKE_MOVE_ROLE_CAPS_INTO_STORE_ONE_HOME): a stripped fixture dispatcher_schedule.json
    holds no role cap and the repo holds no pre-store copy; read through the store, it gives every role the same row as
    the old file, so the launcher decides the same; a store write binds at the next read; the undo writes the store's
    caps back into the file's role rows; role_launch has no code default for a cap."""
    import dispatcher as D
    import role_launch as RL
    assert not (ROOT / "src/RimMandrake/rimflow/dispatcher_schedule.json.pre-store").exists()
    raw = json.loads(json.dumps(old_sch))
    caps = [d for d in PRODUCTION_DECLARATIONS.values() if d.step == "role-caps"]
    assert caps
    for d in caps:
        if len(d.key) == 3 and d.key[:2] == ("roles", "*"):
            for r in raw.get("roles") or []:
                r.pop(d.key[2], None)
        elif len(d.key) == 1:
            raw.pop(d.key[0], None)
        else:
            raise AssertionError(f"unexpected role-caps key shape: {d.key}")
    stripped_dir = tmp / "role_caps_stripped"
    stripped_dir.mkdir(parents=True, exist_ok=True)
    stripped = stripped_dir / "dispatcher_schedule.json"
    stripped.write_text(json.dumps(raw, indent=1) + "\n", encoding="utf-8")
    for d in caps:
        refused(KeyError, lambda d=d: S._source_value(raw, d.key), d.key[-1])
    with patch.object(D, "settings_path", lambda path: str(stripped)):
        live = D.load_schedule()

    def rows(sch):      # enabled is step role-schedule's, and this test switched the Conductor off above
        return {r["name"]: {k: v for k, v in r.items() if not k.startswith("_") and k != "enabled"}
                for r in sch["roles"]}
    live_rows, old_rows = rows(live), rows(old_sch)
    diff = {(n, k): (live_rows.get(n, {}).get(k), old_rows[n].get(k)) for n in old_rows
            for k in set(old_rows[n]) | set(live_rows.get(n, {})) if live_rows.get(n, {}).get(k) != old_rows[n].get(k)}
    assert live_rows.keys() == old_rows.keys() and not diff, str(diff)[:2000]
    assert live["alarm_worse"] == old_sch["alarm_worse"]
    t0 = 1800000000.0
    for name, row in rows(live).items():
        cfg = dict(RL.ROLE_DEFAULTS, **row)
        RL.validate_role(cfg)
        old_cfg = dict(RL.ROLE_DEFAULTS, **rows(old_sch)[name])
        assert RL.max_s_of({}, cfg) == RL.max_s_of({}, old_cfg), name
        for day in range(2):
            assert RL.slots(cfg, t0 + day * 86400) == RL.slots(old_cfg, t0 + day * 86400), name
    S.set_values({"role_schedule.roles.run_max_s": dict(S.setting("role_schedule.roles.run_max_s", p=db),
                                                        Operations=12345)}, "test live role-caps bind", p=db)
    with patch.object(D, "settings_path", lambda path: str(stripped)):
        ops = {r["name"]: r for r in D.load_schedule()["roles"]}["Operations"]
    assert ops["run_max_s"] == 12345 and RL.max_s_of({}, dict(RL.ROLE_DEFAULTS, **ops)) == 12345
    # the undo (unmigrate role-caps): the store's current caps go back into the role rows of the old file form
    undo = tmp / "role_caps_undo"
    (undo / "src/RimMandrake/rimflow").mkdir(parents=True)
    (undo / "src/RimMandrake/rimflow/dispatcher_schedule.json").write_text(stripped.read_text(encoding="utf-8"),
                                                                         encoding="utf-8")
    with patch.dict(os.environ, {"RM_CONTROL_DB": str(db)}):
        S.unmigrate("role-caps", root=str(undo), p=db)
    back = json.loads((undo / "src/RimMandrake/rimflow/dispatcher_schedule.json").read_text(encoding="utf-8"))
    want = rows(old_sch)
    want["Operations"]["run_max_s"] = 12345
    got = rows(back)
    assert got == want, str({n: (got.get(n), want[n]) for n in want if got.get(n) != want[n]})[:2000]
    # no code default stands in for a store-owned cap: a row without one is refused by name
    assert "run_max_s" not in RL.ROLE_DEFAULTS
    assert not hasattr(RL, "ALARM_RUN_GAP_S") and not hasattr(RL, "CHAIN_MAX_PER_DAY")
    refused(ValueError, lambda: RL.max_s_of({}, {}), "run_max_s")
    bad = dict(RL.ROLE_DEFAULTS, **rows(old_sch)["Operations"])
    bad.pop("alarm_run_gap_s")
    refused(ValueError, lambda: RL.validate_role(bad), "alarm_run_gap_s")
    refused(KeyError, lambda: RL.chain_cap({}, "design/concepts/Fx", 0), "chain_max_per_day")


def _acct_cmd(*argv, env=None):
    import account_plan as AP
    buf = io.StringIO()
    with patch.dict(os.environ, env or {}, clear=False), redirect_stdout(buf), redirect_stderr(buf):
        rc = AP.main(list(argv))
    return rc, buf.getvalue()


def _acct_sample_frame(now):
    import account_plan as AP

    def r(left, h, age=1.0):
        return {"source": "MEASURED", "week_pct_left": left, "week_pct_used": 100 - left,
                "hours_to_week_reset": h, "week_resets_at": AP.iso(now + h * 3600), "stale": False, "age_min": age}
    return {
        "now": now, "live": "lukas", "runs": [], "burn_h": 4.0,
        "burn_live": {"rate": 4.0 / 60, "stale": False, "age_s": 0},
        "rows": {"steven": r(90, 100), "system": r(80, 110), "lukas": r(18, 120)},
        "switches": [], "hand": False, "markers": {}, "state": {},
        "codex": {"left": 60.0, "ok": True, "state": "MEASURED", "reset": now + 100 * 3600,
                  "reset_passed": False, "age_min": 1.0, "last_left": 60.0, "why": "", "burn_h": 0.5},
        "genai": ["absent", None], "load": 2.0, "ncpu": 14,
    }


def t_the_account_plan_reads_and_writes_the_store(tmp):
    """Promise the-account-plan-reads-and-writes-the-store: account_plan.py reads and writes its plan in control.db
    (not plan.json), each ./acct write is one act, machine-safety brake floors cannot be loosened in the store,
    and an unreadable store refuses new starts while brakes act on the code floors (THE CONDUCTOR'S CALL)."""
    import account_actuator as ACT
    import account_plan as AP
    seed_plan = AP.first_plan()
    seed_plan["machines"] = {"stevedesktop": {"ssh": "stevedesktop-wsl"}}
    stage = tmp / "stage"
    (stage / "account_plan").mkdir(parents=True)
    (stage / "account_plan/plan.json").write_text(json.dumps(seed_plan), encoding="utf-8")
    plan_state = tmp / "plan_state"
    plan_state.mkdir()
    out_dir = tmp / "out"
    out_dir.mkdir()
    frame_file = tmp / "frame.json"
    now = AP.stamp("2026-11-24T14:00:00-08:00")
    frame_file.write_text(json.dumps(_acct_sample_frame(now)), encoding="utf-8")
    db = tmp / "acct.db"
    C.init(db, seed_settings=False)
    env = {
        "RM_CONTROL_DB": str(db),
        "RM_ACCOUNT_PLAN_DIR": str(plan_state),
        "RM_ACCOUNT_PLAN_FRAME": str(frame_file),
        "RM_ACCOUNT_PLAN_NOW": repr(now),
        "RM_SWITCH_PLAN_DIR": str(out_dir),
    }
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True), \
            patch.dict(S.RULES, PRODUCTION_RULES, clear=True), patch.dict(os.environ, env):
        # Missing rows -> load_plan returns NONE (no fallback to plan.json or seed), and launch_gate refuses on decider.
        loaded, why = AP.load_plan()
        assert loaded is None and why.startswith("NONE:"), (loaded, why)
        (plan_state / "plan.json.pre-store").write_text(json.dumps(seed_plan), encoding="utf-8")
        with patch.object(ACT, "OUT", out_dir):
            rc_m, msg_m, role_m = AP.launch_gate(now)
            assert rc_m == AP.NO and role_m == "decider" and "missing" in msg_m.lower(), (rc_m, msg_m, role_m)
        (plan_state / "plan.json.pre-store").unlink()
        # Migrate from staged plan.json into control.db as one import act.
        act, already = S.migrate("account-plan", root=stage, p=db)
        assert not already and act["kind"] == "import" and act["scope"] == "settings:account-plan", act
        loaded, why = AP.load_plan()
        assert why is None and loaded is not None, why
        assert not (plan_state / "plan.json").exists(), "must read from control.db, not create plan.json"
        assert loaded["accounts"] == seed_plan["accounts"]
        assert loaded["steps"] == seed_plan["steps"]
        assert loaded["numbers"] == S._strip_doc_keys(seed_plan["numbers"])
        assert loaded["machines"] == seed_plan["machines"]
        # Each ./acct write is ONE act in control.db and never creates plan.json.
        rev0, rows0 = acts(db)
        rc, out = _acct_cmd("line", "lukas", "9", "--why", "keep 9% on lukas")
        assert rc == 0 and "DONE rev" in out and "undo: ./acct undo" in out, (rc, out)
        rev1, rows1 = acts(db)
        assert rev1 == rev0 + 1 and len(rows1) == len(rows0) + 1
        assert rows1[-1]["kind"] == "set" and rows1[-1]["scope"] == "settings"
        after_keys = set(json.loads(rows1[-1]["after"]))
        assert after_keys == {"account_plan.steps", "account_plan.rev"}, (
            f"./acct write must only touch changed settings, got {sorted(after_keys)}")
        assert not (plan_state / "plan.json").exists(), "./acct write must not write plan.json"
        # A ./pipe set binds immediately, and an unrelated ./acct write does NOT clobber its provenance or break ./pipe undo.
        code_p, out_p = command(C.main, "set", "account_plan.numbers.switch_cost_pts", "5", "--why", "pipe write test")
        assert code_p == 0, out_p
        assert AP.load_plan()[0]["numbers"]["switch_cost_pts"] == 5
        pipe_act = acts(db)[1][-1]["id"]
        rc_h, out_h = _acct_cmd("hold", "--for", "1h", "--why", "unrelated hold")
        assert rc_h == 0, (rc_h, out_h)
        hold_after = set(json.loads(acts(db)[1][-1]["after"]))
        assert hold_after == {"account_plan.holds", "account_plan.rev"}, (
            f"unrelated ./acct hold rewrote extra keys: {sorted(hold_after)}")
        code_u, out_u = command(C.main, "undo", pipe_act, "--why", "undo pipe write after unrelated acct write")
        assert code_u == 0, out_u
        assert AP.load_plan()[0]["numbers"]["switch_cost_pts"] == 3
        rc_rel, out_rel = _acct_cmd("release", "--why", "clear test hold")
        assert rc_rel == 0, (rc_rel, out_rel)
        # ./pipe set on account_plan.* invalidates cached decision.json immediately at the next launch decision.
        plan_now, _ = AP.load_plan()
        f_gate = {**AP.gather(now), "store_rev": AP.plan_store_rev()}
        d_ok = AP.decide(plan_now, f_gate)
        assert d_ok["do"] == "normal", d_ok
        AP.publish_state(plan_now, f_gate, d_ok)
        pub_doc = AP.read_json(plan_state / "decision.json")
        assert pub_doc and pub_doc.get("store_rev") == f_gate["store_rev"], pub_doc
        rc_pre, msg_pre = AP.can_use(plan_now, {**AP.gather(now), "published": pub_doc,
                                                "store_rev": AP.plan_store_rev()}, "lukas")
        assert rc_pre == AP.OK and "the pass of" in msg_pre, (rc_pre, msg_pre)
        tight_steps = [({**st, "leave": 95} if st.get("use") == "lukas" else st) for st in plan_now["steps"]]
        code_ps, out_ps = command(C.main, "set", "account_plan.steps", json.dumps(tight_steps),
                                  "--why", "raise lukas leave via pipe set")
        assert code_ps == 0, out_ps
        tight_act = acts(db)[1][-1]["id"]
        plan_after_ps, _ = AP.load_plan()
        rc_post, msg_post = AP.can_use(plan_after_ps, {**AP.gather(now), "published": pub_doc,
                                                       "store_rev": AP.plan_store_rev()}, "lukas")
        assert rc_post == AP.NO and "decided now" in msg_post, (rc_post, msg_post)
        code_up, out_up = command(C.main, "undo", tight_act, "--why", "restore steps")
        assert code_up == 0, out_up
        # Store acts export + restore reproduces every account_plan.* row cleanly.
        acts_export = tmp / "acct_acts.jsonl"
        C.export_acts(acts_export, p=db)
        restored = tmp / "acct_restored.db"
        S.restore(acts_export, restored)
        assert S.setting("account_plan.steps", p=restored) == S.setting("account_plan.steps", p=db)
        # THE CONDUCTOR'S CALL (2026-11-30): safety brake floors cannot be loosened; stricter values bind.
        for name, loose in (("account_plan.numbers.floor_pct", 0.5),
                            ("account_plan.numbers.last_account_floor_pct", 1.5),
                            ("account_plan.numbers.account_end.emergency_pct", 0.5),
                            ("account_plan.numbers.reset_day.line", {"claude": 0, "meter": 0})):
            refused(C.Refused, lambda n=name, v=loose: S.set_values({n: v}, "try loosen brake", p=db), name)
        for cmd_bad in (("set", "numbers.floor_pct=0.5"),
                        ("set", "numbers.last_account_floor_pct=1"),
                        ("set", "numbers.account_end.emergency_pct=0.5"),
                        ("set", "numbers.reset_day.line.claude=0")):
            rc_b, out_b = _acct_cmd(*cmd_bad)
            assert rc_b == AP.REFUSED, (cmd_bad, rc_b, out_b)
        # Defense in depth: even if a Claude schedule with 0% enters via pipe set, runtime clamps to >= 1% floor.
        plan_base, _ = AP.load_plan()
        sched_steps = [({**st, "leave": 40, "schedule": "Sat 23:59=40 hold; Tue 13:30=0 ramp"}
                        if st.get("use") == "lukas" else st) for st in plan_base["steps"]]
        code_sch, out_sch = command(C.main, "set", "account_plan.steps", json.dumps(sched_steps),
                                    "--why", "probe 0% schedule floor clamp")
        assert code_sch == 0, out_sch
        sch_act = acts(db)[1][-1]["id"]
        p_sch, _ = AP.load_plan()
        t_zero = AP.stamp("2026-11-24T14:00:00-08:00")  # Tue 14:00, after Tue 13:30=0
        env_sch = AP.Env(t_zero, lambda a: 1.0, lambda a: AP.stamp("2026-11-25T15:00:00-08:00"))
        rl_sch = AP.rule_of(p_sch, "lukas", env_sch)
        assert rl_sch is not None and rl_sch["line"] >= AP.SAFETY_LEAVE_FLOOR_PCT, rl_sch
        code_usch, out_usch = command(C.main, "undo", sch_act, "--why", "restore after schedule probe")
        assert code_usch == 0, out_usch
        rc_s, out_s = _acct_cmd("set", "numbers.floor_pct=2", "numbers.last_account_floor_pct=3",
                                "steps.system.leave=2", "--why", "stricter ok")
        assert rc_s == 0, (rc_s, out_s)
        assert S.setting("account_plan.numbers.floor_pct", p=db) == 2.0
        assert S.setting("account_plan.numbers.last_account_floor_pct", p=db) == 3.0
        # THE CONDUCTOR'S CALL: when the store cannot be read, NO NEW RUN STARTS and brakes act on the code floors!
        corrupt_db = tmp / "corrupt_acct.db"
        corrupt_db.write_text("corrupt sqlite", encoding="utf-8")
        with patch.dict(os.environ, {"RM_CONTROL_DB": str(corrupt_db)}), patch.object(ACT, "OUT", out_dir):
            rc_g, msg_g, role_g = AP.launch_gate(now)
            assert rc_g == AP.NO and role_g == "decider" and "unreadable" in msg_g.lower(), (rc_g, msg_g, role_g)
            # Timed pass above floor (15%): refuses new starts (notice soft+drain), does NOT switch or stop fleet.
            sw_calls = []
            sent_orders = []

            live_units = []

            class _FakeOrders:
                def store_runs(self):
                    return list(live_units)

                def send(self, units, mode, text, deadline=None):
                    sent_orders.append((list(units), mode))
                    return "ct_fake", None

                def withdraw(self, acts_, why_):
                    return 0, None

                def saved(self, unit, since):
                    return "running"

            def _fake_run(argv, full=False, timeout=None):
                sw_calls.append(list(argv))
                return 0, "ok"

            rows_above = {"steven": {"source": "MEASURED", "week_pct_left": 15, "week_pct_used": 85,
                                     "hours_to_week_reset": 10, "week_resets_at": AP.iso(now + 36000),
                                     "stale": False, "age_min": 1.0}}
            rows_at_floor = {"steven": {"source": "MEASURED", "week_pct_left": 2, "week_pct_used": 98,
                                        "hours_to_week_reset": 10, "week_resets_at": AP.iso(now + 36000),
                                        "stale": False, "age_min": 1.0}}
            rows_emergency = {"steven": {"source": "MEASURED", "week_pct_left": 1, "week_pct_used": 99,
                                         "hours_to_week_reset": 10, "week_resets_at": AP.iso(now + 36000),
                                         "stale": False, "age_min": 1.0}}
            pauses = []
            clk = [now]

            def _fake_sleep(s):
                pauses.append(s)
                clk[0] += s

            with patch.object(ACT, "run", side_effect=_fake_run), \
                    patch.object(ACT, "switcher_status", return_value={"live": "steven", "machine": "archmagi", "armed": True}), \
                    patch.object(ACT, "notify_stop", lambda st: None), \
                    patch.object(ACT, "clock", side_effect=lambda: clk[0]), \
                    patch.object(ACT, "sleep", side_effect=_fake_sleep), \
                    patch.object(AP, "flush_ledger", lambda p_: None):
                seams_above = {"now": now, "meter_fn": lambda: rows_above, "poll_fn": lambda: None,
                               "runs_fn": lambda: list(live_units), "burn_fn": lambda *a: {"rate": 0.05, "stale": False, "age_s": 0},
                               "orders": _FakeOrders(), "passes": 1}
                with redirect_stdout(io.StringIO()):
                    AP.tick(seams=seams_above)
                notice_above = json.loads((out_dir / "notice.json").read_text(encoding="utf-8"))
                assert notice_above["state"] == "soft" and notice_above["drain"] is True, notice_above
                assert not sw_calls, sw_calls
                # Live runs at the 2% floor: sends save order (account_end=True) while waiting for runs to finish.
                live_units[:] = ["rm-test-run-1.service"]
                seams_save = {**seams_above, "meter_fn": lambda: rows_at_floor}
                with redirect_stdout(io.StringIO()):
                    AP.tick(seams=seams_save)
                notice_save = json.loads((out_dir / "notice.json").read_text(encoding="utf-8"))
                assert notice_save["state"] == "soft" and notice_save.get("account_end") is True, notice_save
                assert sent_orders and sent_orders[-1][1] == "at_easy_spot", sent_orders
                assert not sw_calls, sw_calls
                # Live runs at the 1% emergency floor: orders write_now, pauses runs, and stops the fleet!
                seams_emerg = {**seams_above, "meter_fn": lambda: rows_emergency}
                with redirect_stdout(io.StringIO()):
                    AP.tick(seams=seams_emerg)
                assert any(m == "write_now" for _u, m in sent_orders), sent_orders
                assert pauses and any("fleet-stop" in c for c in sw_calls), (pauses, sw_calls)
                # Idle at the 2% floor (fresh state): safety brake stops the fleet immediately.
                live_units.clear()
                sw_calls.clear()
                ACT.save_state({})
                seams_floor = {**seams_above, "meter_fn": lambda: rows_at_floor}
                with redirect_stdout(io.StringIO()):
                    AP.tick(seams=seams_floor)
                assert any("fleet-stop" in c for c in sw_calls), sw_calls


def t_acct_stays_a_command_on_the_store(tmp):
    """Promise acct-stays-a-command-on-the-store: every ./acct command works on the store with the same output
    form, and ./pipe settings shows the plan."""
    import account_plan as AP
    seed_plan = AP.first_plan()
    stage = tmp / "stage"
    (stage / "account_plan").mkdir(parents=True)
    (stage / "account_plan/plan.json").write_text(json.dumps(seed_plan), encoding="utf-8")
    plan_state = tmp / "plan_state"
    plan_state.mkdir()
    out_dir = tmp / "out"
    out_dir.mkdir()
    frame_file = tmp / "frame.json"
    now = AP.stamp("2026-11-24T14:00:00-08:00")
    frame_file.write_text(json.dumps(_acct_sample_frame(now)), encoding="utf-8")
    db = tmp / "acct_cli.db"
    C.init(db, seed_settings=False)
    env = {
        "RM_CONTROL_DB": str(db),
        "RM_ACCOUNT_PLAN_DIR": str(plan_state),
        "RM_ACCOUNT_PLAN_FRAME": str(frame_file),
        "RM_ACCOUNT_PLAN_NOW": repr(now),
        "RM_SWITCH_PLAN_DIR": str(out_dir),
    }
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True), \
            patch.dict(S.RULES, PRODUCTION_RULES, clear=True), patch.dict(os.environ, env):
        S.migrate("account-plan", root=stage, p=db)
        # Read commands preserve exact output shape.
        for subcmd, expect in (
            (("status",), "ACCOUNTS (what is LEFT)"),
            (("next",), "NORMAL:"),
            (("plan",), "STEPS, in order"),
            (("readings",), "ACCOUNTS (what is LEFT)"),
            (("forecast",), "THE WEEK AHEAD"),
            (("burn-mode",), '"raise_ok"'),
            (("can-use",), "yes"),
            (("can-use", "codex"), "yes: codex"),
        ):
            rc, out = _acct_cmd(*subcmd)
            assert rc == 0 and expect in out, (subcmd, rc, out)
        # whatif writes nothing to the store.
        rev_before, _ = acts(db)
        rc, out = _acct_cmd("whatif", "--", "order", "lukas", "system", "steven")
        assert rc == 0 and "WHAT IF order" in out and acts(db)[0] == rev_before, (rc, out)
        # Write commands all succeed and write one act each to control.db.
        for subcmd in (
            ("order", "lukas", "system", "steven", "--why", "reorder"),
            ("line", "steven", "40", "--why", "raise steven"),
            ("line", "codex", "--schedule", "Sat 23:59=40 hold; Tue 13:30=0 ramp", "--why", "sched"),
            ("line", "codex", "25", "--why", "flat again"),
            ("step", "add", "night", "--use", "lukas", "--leave", "10", "--for", "2h", "--why", "night"),
            ("step", "set", "night", "leave=12", "--why", "bump"),
            ("step", "move", "night", "--last", "--why", "move"),
            ("step", "rm", "night", "--why", "rm"),
            ("set", "numbers.switch_cost_pts=4", "--why", "cost"),
            ("hold", "--for", "2h", "--why", "pause"),
            ("release", "--why", "unpause"),
            ("pin", "lukas", "--for", "2h", "--why", "pin"),
            ("unpin", "--why", "unpin"),
            ("switch", "system", "--why", "switch req"),
            ("machine", "add", "stevedesktop", "--ssh", "stevedesktop-wsl", "--why", "add steve"),
            ("undo", "--why", "undo machine add"),
        ):
            r_pre = acts(db)[0]
            rc, out = _acct_cmd(*subcmd)
            assert rc == 0 and "DONE rev" in out and "undo: ./acct undo" in out, (subcmd, rc, out)
            assert acts(db)[0] == r_pre + 1, (subcmd, acts(db)[0], r_pre)
        # ./pipe settings shows the plan settings.
        code_ps, out_ps = command(C.main, "settings")
        assert code_ps == 0, out_ps
        for key in ("account_plan.steps", "account_plan.numbers.floor_pct",
                    "account_plan.numbers.last_account_floor_pct", "account_plan.holds", "account_plan.requests"):
            assert key in out_ps, (key, out_ps[-600:])


def t_each_group_3_step_shows_equal_decisions_before_it_lands(tmp):
    """Promise each-group-3-step-shows-equal-decisions-before-it-lands: offline replay of real slot_allocator
    decisions and real dispatcher ticks over recorded readings on a fake clock are identical with the old file
    and with the store."""
    import dispatcher as D
    import slot_allocator as SA
    import settings_source as SS
    slot_fx = SS.PIPELINE_FIXTURE / "Utils/slot_rules.json"
    sched_fx = SS.PIPELINE_FIXTURE / "rimflow/dispatcher_schedule.json"
    old_rules = json.loads(slot_fx.read_text(encoding="utf-8"))
    old_sch = json.loads(sched_fx.read_text(encoding="utf-8"))
    stage = tmp / "stage"
    (stage / "src/RimMandrake/Utils").mkdir(parents=True)
    (stage / "src/RimMandrake/rimflow").mkdir(parents=True)
    (stage / "src/RimMandrake/Utils/slot_rules.json").write_text(slot_fx.read_text(encoding="utf-8"), encoding="utf-8")
    (stage / "src/RimMandrake/rimflow/dispatcher_schedule.json").write_text(
        sched_fx.read_text(encoding="utf-8"), encoding="utf-8")
    db = tmp / "group3_replay.db"
    C.init(db, seed_settings=False)
    t0 = 1800000000.0
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True), \
            patch.dict(os.environ, {"RM_CONTROL_DB": str(db)}):
        os.environ.pop("RM_SLOT_RULES", None)
        S.migrate("slot-allocator", root=stage, p=db)
        S.migrate("role-schedule", root=stage, p=db)
        S.migrate("role-caps", root=stage, p=db)
        S.migrate("seat-window-models", root=stage, p=db)
        S.migrate("role-models", root=stage, p=db)
        S.seed_fixture_store(db, steps=["slot-allocator", "steering-restart"])
        file_replay = _run_slot_replay(old_rules, t0)
        store_replay = _run_slot_replay(SA.load_rules(), t0)
        assert file_replay == store_replay, (file_replay, store_replay)
        old_paced = json.loads(json.dumps(old_rules))
        old_paced["advisory"]["enabled"] = False
        S.set_values({"slot_allocator.advisory.enabled": False}, "replay paced mode", p=db)
        assert _run_slot_replay(old_paced, t0) == _run_slot_replay(SA.load_rules(), t0)
        # Step 7 (role-schedule): real dispatcher.decide() replay equal with old file vs store.
        disp_file = _run_dispatcher_replay(old_sch, t0, tmp)
        disp_store = _run_dispatcher_replay(D.load_schedule(), t0, tmp)
        assert disp_file == disp_store, (disp_file, disp_store)
        # Step 8 (account-plan): replay ALL 1321 recorded passes (account_plan_replay.golden.jsonl) equal on file vs store,
        # plus account_plan_sweep quick regime green on store.
        import account_plan as AP
        with patch.dict(os.environ, {}, clear=False):
            import selftest_account_plan as SAP
        golden_lines = (ROOT / "src/RimMandrake/Utils/account_plan_replay.golden.jsonl").read_text(encoding="utf-8").splitlines()
        golden_plan = json.loads(golden_lines[0])["plan"]
        golden_rows = [json.loads(x) for x in golden_lines[1:]]
        assert len(golden_rows) > 1000, len(golden_rows)
        (stage / "account_plan").mkdir(parents=True)
        (stage / "account_plan/plan.json").write_text(json.dumps(golden_plan), encoding="utf-8")
        S.migrate("account-plan", root=stage, p=db)
        store_plan, why = AP.load_plan()
        assert why is None and store_plan is not None, why
        frames = SAP.replay_frames(store_plan)
        store_rows = [json.loads(json.dumps(SAP.replay_row(store_plan, fr), sort_keys=True)) for fr in frames]
        file_rows = [json.loads(json.dumps(SAP.replay_row(golden_plan, fr), sort_keys=True)) for fr in frames]
        assert len(store_rows) == len(golden_rows) and store_rows == file_rows == golden_rows
        # Also verify real account_plan_sweep runs clean on the store-backed account_plan.
        import time_budget
        sw_probe = (
            "import sys; sys.path.insert(0, sys.argv[1])\n"
            "import account_plan_sweep as SW\n"
            "reg = SW.realize(SW.QUICK[0][1], 0, 12)\n"
            "res = SW.run_regime(reg)\n"
            "assert not res['violations'], res['violations']\n"
        )
        sw_run = subprocess.run([sys.executable, "-c", sw_probe, str(ROOT / "src/RimMandrake/Utils")],
                                capture_output=True, text=True, timeout=time_budget.CALL_S)
        assert sw_run.returncode == 0, sw_run.stdout + sw_run.stderr


def t_each_group_3_step_has_a_tested_undo(tmp):
    """Promise each-group-3-step-has-a-tested-undo: for each Group 3 step, run migration, set values in store,
    run `control_settings.py unmigrate <step>`, and show decisions from the unmigrated file equal the store
    decisions with those values set."""
    import dispatcher as D
    import slot_allocator as SA
    import settings_source as SS
    slot_fx = SS.PIPELINE_FIXTURE / "Utils/slot_rules.json"
    sched_fx = SS.PIPELINE_FIXTURE / "rimflow/dispatcher_schedule.json"
    stage = tmp / "stage"
    (stage / "src/RimMandrake/Utils").mkdir(parents=True)
    (stage / "src/RimMandrake/rimflow").mkdir(parents=True)
    fx_text = slot_fx.read_text(encoding="utf-8")
    sched_text = sched_fx.read_text(encoding="utf-8")
    (stage / "src/RimMandrake/Utils/slot_rules.json").write_text(fx_text, encoding="utf-8")
    (stage / "src/RimMandrake/Utils/slot_rules.json.pre-store").write_text(fx_text, encoding="utf-8")
    (stage / "src/RimMandrake/rimflow/dispatcher_schedule.json").write_text(sched_text, encoding="utf-8")
    (stage / "src/RimMandrake/rimflow/dispatcher_schedule.json.pre-store").write_text(sched_text, encoding="utf-8")
    db = tmp / "group3_undo.db"
    C.init(db, seed_settings=False)
    t0 = 1800000000.0
    with patch.dict(S.DECLARATIONS, PRODUCTION_DECLARATIONS, clear=True), \
            patch.dict(os.environ, {"RM_CONTROL_DB": str(db)}):
        os.environ.pop("RM_SLOT_RULES", None)
        # Step 6: slot-allocator undo (verify every mutated setting genuinely changes decisions before undo!)
        S.migrate("slot-allocator", root=stage, p=db)
        baseline_decisions = _run_slot_replay(SA.load_rules(), t0)
        assert baseline_decisions[0][0]["presence"] == "BENCH" and baseline_decisions[0][0]["seats"]["BENCH"] == 3
        assert baseline_decisions[0][2]["token_mode"] == "BURN"
        assert baseline_decisions[0][5]["seats"]["MATURATION"] > 1 and baseline_decisions[0][6]["seats"]["MATURATION"] == 1
        S.set_values({
            "slot_allocator.advisory.enabled": False,
            "slot_allocator.total_max": 5,
            "slot_allocator.ops.disk_brake_free_gb": 250,
        }, "change before unmigrate", p=db)
        store_decisions = _run_slot_replay(SA.load_rules(), t0)
        assert store_decisions != baseline_decisions
        assert store_decisions[0][2]["seats"]["MATURATION"] == 5, store_decisions[0][2]  # BURN capped by total_max=5
        assert store_decisions[0][5]["seats"]["MATURATION"] == 1, store_decisions[0][5]  # 220 GB < 250 disk brake
        (stage / "src/RimMandrake/Utils/slot_rules.json").write_text(
            json.dumps({"schema": 1, "seats": ["BENCH", "MATURATION"], "enforce_seats": ["BENCH"]}), encoding="utf-8")
        rc, out = command(S.main, "unmigrate", "slot-allocator", "--root", str(stage))
        assert rc == 0 and "unmigrated slot-allocator" in out, (rc, out)
        restored_file = json.loads((stage / "src/RimMandrake/Utils/slot_rules.json").read_text(encoding="utf-8"))
        assert restored_file["advisory"]["enabled"] is False
        assert restored_file["total_max"] == 5
        assert restored_file["ops"]["disk_brake_free_gb"] == 250
        file_decisions = _run_slot_replay(restored_file, t0)
        assert file_decisions == store_decisions, (file_decisions, store_decisions)
        # Step 7: role-schedule undo (verify mutated settings change decisions before undo!)
        S.migrate("role-schedule", root=stage, p=db)
        S.migrate("role-caps", root=stage, p=db)
        S.migrate("seat-window-models", root=stage, p=db)
        S.migrate("role-models", root=stage, p=db)
        S.seed_fixture_store(db, steps=["slot-allocator", "steering-restart"])
        baseline_disp = _run_dispatcher_replay(D.load_schedule(), t0, tmp)
        S.set_values({
            "role_schedule.stall_after_s": 90,
            "role_schedule.caps.wakes_per_seat_hour": 6,
            "role_schedule.roles_enabled": {"Conductor": False, "Operations": True,
                                            "Designer": False, "DesignerCodex": False},
        }, "change role-schedule before unmigrate", p=db)
        store_disp = _run_dispatcher_replay(D.load_schedule(), t0, tmp)
        assert store_disp != baseline_disp
        assert store_disp["roles_enabled"]["Conductor"] is False
        (stage / "src/RimMandrake/rimflow/dispatcher_schedule.json").write_text("{}", encoding="utf-8")
        rc2, out2 = command(S.main, "unmigrate", "role-schedule", "--root", str(stage))
        assert rc2 == 0 and "unmigrated role-schedule" in out2, (rc2, out2)
        restored_sched = json.loads(
            (stage / "src/RimMandrake/rimflow/dispatcher_schedule.json").read_text(encoding="utf-8"))
        assert restored_sched["stall_after_s"] == 90
        assert restored_sched["caps"]["wakes_per_seat_hour"] == 6
        assert {r["name"]: r["enabled"] for r in restored_sched["roles"]}["Conductor"] is False
        file_disp = _run_dispatcher_replay(restored_sched, t0, tmp)
        assert file_disp == store_disp, (file_disp, store_disp)
        # Step 8: account-plan undo (migrate, mutate via ./acct, unmigrate -> restored plan.json gives equal decisions!)
        import account_plan as AP
        seed_plan = AP.first_plan()
        seed_plan["machines"] = {"stevedesktop": {"ssh": "stevedesktop-wsl"}}
        (stage / "account_plan").mkdir(parents=True)
        (stage / "account_plan/plan.json").write_text(json.dumps(seed_plan), encoding="utf-8")
        (stage / "account_plan/plan.json.pre-store").write_text(json.dumps(seed_plan), encoding="utf-8")
        plan_state = tmp / "acct_undo_state"
        plan_state.mkdir()
        now = AP.stamp("2026-11-24T14:00:00-08:00")
        sample_f = _acct_sample_frame(now)
        frame_file = tmp / "acct_undo_frame.json"
        frame_file.write_text(json.dumps(sample_f), encoding="utf-8")
        S.migrate("account-plan", root=stage, p=db)
        base_plan = AP.load_plan()[0]
        base_dec = AP.decide(base_plan, sample_f)
        with patch.dict(os.environ, {"RM_ACCOUNT_PLAN_DIR": str(plan_state),
                                     "RM_ACCOUNT_PLAN_FRAME": str(frame_file),
                                     "RM_ACCOUNT_PLAN_NOW": repr(now)}):
            rc_m, out_m = _acct_cmd("line", "lukas", "20", "--why", "raise lukas line above 18% left")
            assert rc_m == 0, (rc_m, out_m)
        store_plan = AP.load_plan()[0]
        store_dec = AP.decide(store_plan, sample_f)
        assert store_dec["do"] != base_dec["do"], (base_dec, store_dec)  # 18% <= 20% triggers switch!
        (stage / "account_plan/plan.json").unlink()
        rc3, out3 = command(S.main, "unmigrate", "account-plan", "--root", str(stage))
        assert rc3 == 0 and "unmigrated account-plan" in out3, (rc3, out3)
        restored_plan = json.loads((stage / "account_plan/plan.json").read_text(encoding="utf-8"))
        assert not AP.problems(restored_plan), AP.problems(restored_plan)
        assert AP.decide(restored_plan, sample_f) == store_dec


def t_a_canonical_write_keeps_derived_rows_for_deployed_readers(tmp):
    """A canonical write keeps physical mirrors for readers deployed before the alias conversion."""
    repo = tmp / "work-clone"
    repo.mkdir()
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()
    git("init", "-q")
    git("config", "user.email", "selftest@example.invalid")
    git("config", "user.name", "Settings selftest")
    source = repo / "src/RimMandrake/rimflow/control_settings.py"
    source.parent.mkdir(parents=True)
    canonical = "slot_allocator.presence.afk_min"
    aliases = dict(S.SETTING_ALIASES)
    declared = [canonical, *aliases]
    source.write_text("DECLARATIONS = [" + ",".join("Declaration(%r)" % name for name in declared) + "]\n")
    git("add", str(source.relative_to(repo)))
    git("commit", "-qm", "published readers require separate rows")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    old_reader_tip = git("rev-parse", "HEAD")
    declarations_text = source.read_text()
    source.write_text(declarations_text + "SETTING_ALIASES = {}\n")
    git("add", str(source.relative_to(repo)))
    git("commit", "-qm", "empty alias map leaves separate rows required")
    empty_alias_tip = git("rev-parse", "HEAD")
    source.write_text(declarations_text + "SETTING_ALIASES = %r\n" % aliases)
    git("add", str(source.relative_to(repo)))
    git("commit", "-qm", "unpublished work reads aliases through one canonical row")
    work_tip = git("rev-parse", "HEAD")
    db = tmp / "isolated-live-control.db"
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS), patch.object(S, "RULES", PRODUCTION_RULES):
        C.init(db, seed_settings=False)
        S.seed_fixture_store(db, steps=["slot-allocator"])
        def restore_legacy_rows():
            with C.txn(db) as conn:
                row = conn.execute("SELECT value,rev,act FROM settings WHERE name=?", (canonical,)).fetchone()
                conn.executemany("INSERT INTO settings(name,value,rev,act) VALUES(?,?,?,?)",
                                 [(name, S._json(json.loads(row["value"]) * factor), row["rev"], row["act"])
                                  for name, (_source, factor) in aliases.items()])
        restore_legacy_rows()
        def physical_rows():
            with closing(C.read(db)) as conn:
                return {row["name"]: row["value"] for row in conn.execute("SELECT name,value FROM settings")}
        with patch.object(S, "REPO", repo), patch.object(C, "DEFAULT_DB", str(db)):
            # A published alias map does not prove that the deployed or already-loaded reader changed.
            for tip, value in ((old_reader_tip, 21), (empty_alias_tip, 22), (work_tip, 23), (None, 24)):
                if tip is None:
                    git("update-ref", "-d", "refs/remotes/origin/main")
                else:
                    git("update-ref", "refs/remotes/origin/main", tip)
                act = S.set_values({canonical: value}, "keep mirrors for the deployed reader", p=db)
                rows = physical_rows()
                assert S.setting(canonical, p=db) == value
                with closing(C.read(db)) as conn:
                    for name, (_source, factor) in aliases.items():
                        # This raw physical-row read is what the old setting reader still does.
                        assert json.loads(rows[name]) == value * factor, (tip, name, rows)
                        row = conn.execute("SELECT rev,act FROM settings WHERE name=?", (name,)).fetchone()
                        assert (row["rev"], row["act"]) == (act["rev"], act["id"])
                        assert S.setting(name, p=db) == value * factor
            alias_act = S.set_values({"role_schedule.seat_restart.bench.backstop_human_idle_s": 1500},
                                     "alias writes still change the canonical presence value", p=db)
            assert S.setting(canonical, p=db) == 25
            rows = physical_rows()
            assert all(json.loads(rows[name]) == 25 * factor for name, (_source, factor) in aliases.items())
            refused(C.Refused, lambda: S.set_values({canonical: 26, "slot_allocator.presence.bench_min": 27},
                                                    "conflicting aliases are no independent controls", p=db))
            assert physical_rows() == rows
            undone = C.undo(alias_act["id"], "undo keeps physical mirrors aligned", p=db)
            assert undone["ok"], undone
            undo_act = undone["act"]
            assert S.setting(canonical, p=db) == 24
            rows = physical_rows()
            with closing(C.read(db)) as conn:
                for name, (_source, factor) in aliases.items():
                    assert json.loads(rows[name]) == 24 * factor, (name, rows)
                    row = conn.execute("SELECT rev,act FROM settings WHERE name=?", (name,)).fetchone()
                    assert (row["rev"], row["act"]) == (undo_act["rev"], undo_act["id"])
                    assert S.setting(name, p=db) == 24 * factor


def _legacy_presence_store(tmp):
    db = tmp / "legacy-presence.db"
    C.init(db, seed_settings=False)
    canonical = "slot_allocator.presence.afk_min"
    values = {canonical: 20, **{name: 20 * factor for name, (_source, factor) in S.SETTING_ALIASES.items()}}
    with C.txn(db) as conn:
        conn.execute(C.SETTINGS_SCHEMA)
        act = C._act(conn, "import", "settings:slot-allocator", {}, values, "legacy separate presence rows")
        conn.executemany("INSERT INTO settings(name,value,rev,act) VALUES(?,?,?,?)",
                         [(name, S._json(value), act["rev"], act["id"]) for name, value in values.items()])
    return db, canonical


def _presence_rows(db):
    names = {"slot_allocator.presence.afk_min", *S.SETTING_ALIASES}
    with closing(C.read(db)) as conn:
        return {row["name"]: (json.loads(row["value"]), row["rev"], row["act"])
                for row in conn.execute("SELECT name,value,rev,act FROM settings") if row["name"] in names}


def t_a_canonical_only_journal_materializes_legacy_mirrors(tmp):
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS), patch.object(S, "RULES", PRODUCTION_RULES):
        db, canonical = _legacy_presence_store(tmp)
        canonical_act = S.set_values({canonical: 21}, "canonical-only act updates derived mirrors", p=db)
        source = tmp / "canonical-only.jsonl"
        C.export_acts(source, p=db)
        restored = tmp / "restored.db"
        S.restore(source, restored)
        assert _presence_rows(restored) == _presence_rows(db), (_presence_rows(restored), _presence_rows(db))
        # Historical states are not rewritten during ordinary act replay: a pre-alias write whose before
        # matches the historical mirror value still replays, then post-replay materialization derives the mirror.
        hist_db = tmp / "historical-seq.db"
        S.restore(source, hist_db)
        with C.txn(hist_db) as conn:
            C._act(conn, "set", "settings", {"slot_allocator.presence.bench_min": 20},
                   {"slot_allocator.presence.bench_min": 25}, "historical pre-alias bench_min edit")
        hist_source = tmp / "historical-seq.jsonl"
        C.export_acts(hist_source, p=hist_db)
        hist_restored = tmp / "historical-seq-restored.db"
        S.restore(hist_source, hist_restored)
        assert _presence_rows(hist_restored) == _presence_rows(db), (
            _presence_rows(hist_restored), _presence_rows(db))
        # Mirror metadata follows the latest identical compatibility restoration when it is newer than the
        # canonical write (not overwritten back to the older canonical act).
        mirrors = {name: 21 * factor for name, (_source, factor) in S.SETTING_ALIASES.items()}
        with C.txn(db) as conn:
            conn.executemany("DELETE FROM settings WHERE name=?", [(name,) for name in mirrors])
            compat_act = C._act(conn, "set", "settings", {}, mirrors, "latest identical compatibility restoration")
            conn.executemany("INSERT INTO settings(name,value,rev,act) VALUES(?,?,?,?)",
                             [(name, S._json(value), compat_act["rev"], compat_act["id"])
                              for name, value in mirrors.items()])
        compat_source = tmp / "compat-latest.jsonl"
        C.export_acts(compat_source, p=db)
        compat_restored = tmp / "compat-latest-restored.db"
        S.restore(compat_source, compat_restored)
        got = _presence_rows(compat_restored)
        assert got == _presence_rows(db), (got, _presence_rows(db))
        assert got[canonical] == (21, canonical_act["rev"], canonical_act["id"])
        for name, value in mirrors.items():
            assert got[name] == (value, compat_act["rev"], compat_act["id"]), (name, got[name], compat_act)
        # A canonical-only store with no prior physical alias rows restores without fabricating alias rows.
        clean_db = tmp / "canonical-only-clean.db"
        C.init(clean_db, seed_settings=False)
        S.seed_fixture_store(clean_db, steps=["slot-allocator"])
        S.set_values({canonical: 21}, "canonical write with no legacy mirror rows", p=clean_db)
        assert set(_presence_rows(clean_db)) == {canonical}
        clean_source = tmp / "canonical-only-clean.jsonl"
        C.export_acts(clean_source, p=clean_db)
        clean_restored = tmp / "canonical-only-clean-restored.db"
        S.restore(clean_source, clean_restored)
        assert _presence_rows(clean_restored) == _presence_rows(clean_db), (
            _presence_rows(clean_restored), _presence_rows(clean_db))


def t_derived_mirror_restorations_preserve_ordinary_before_checks(tmp):
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS), patch.object(S, "RULES", PRODUCTION_RULES):
        db, canonical = _legacy_presence_store(tmp)
        S.set_values({canonical: 21}, "canonical act before historical deletion", p=db)
        mirrors = {name: 21 * factor for name, (_source, factor) in S.SETTING_ALIASES.items()}
        # Reproduce ct_000835 (empty before) and ct_000838 (null before) after unrecorded deletion side effects.
        for before in ({}, dict.fromkeys(mirrors)):
            with C.txn(db) as conn:
                conn.executemany("DELETE FROM settings WHERE name=?", [(name,) for name in mirrors])
                act = C._act(conn, "set", "settings", before, mirrors, "restore compatibility rows after deletion")
                conn.executemany("INSERT INTO settings(name,value,rev,act) VALUES(?,?,?,?)",
                                 [(name, S._json(value), act["rev"], act["id"]) for name, value in mirrors.items()])
            prefix = tmp / f"restoration-{act['rev']}.jsonl"
            restored_prefix = prefix.with_suffix(".db")
            C.export_acts(prefix, p=db)
            S.restore(prefix, restored_prefix)
            expected = _presence_rows(db)
            actual = _presence_rows(restored_prefix)
            assert actual == expected, (act["id"], actual, expected)
        S.set_values({canonical: 22}, "canonical-only act after compatibility restoration", p=db)
        source = tmp / "historical-restorations.jsonl"
        C.export_acts(source, p=db)
        S.restore(source, tmp / "restored.db")
        assert _presence_rows(tmp / "restored.db") == _presence_rows(db)
        original = [json.loads(line) for line in source.read_text().splitlines()]
        def rejects(index, field, replacement, label):
            bad = json.loads(json.dumps(original))
            bad[index][field] = json.dumps(replacement)
            broken = tmp / (label + ".jsonl")
            broken.write_text("".join(json.dumps(row) + "\n" for row in bad))
            destination = tmp / (label + ".db")
            refused(C.Refused, lambda: S.restore(broken, destination), f"line {index + 1}:")
            assert not destination.exists(), destination
        rejects(1, "before", {canonical: 19}, "ordinary-before-mismatch")
        rejects(1, "before", {}, "ordinary-empty-before")
        rejects(1, "before", {canonical: None}, "ordinary-null-before")
        rejects(2, "after", {**mirrors, "slot_allocator.presence.bench_min": 99}, "wrong-derived-mirror")
        rejects(2, "after", {**mirrors, canonical: 21}, "mixed-canonical-and-mirrors")
        rejects(3, "before", dict.fromkeys(mirrors, 999), "non-null-alias-before-mismatch")
        rejects(3, "after", {**mirrors, "slot_allocator.presence.bench_min": 99}, "null-before-wrong-derived-mirror")
        rejects(3, "after", {**mirrors, canonical: 21}, "null-before-mixed-canonical-and-mirrors")



def t_presence_alias_ranges_keep_deployed_readers_readable(tmp):
    """Every accepted presence value remains valid for the deployed mirror declarations."""
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS):
        db, canonical = _legacy_presence_store(tmp)
        refused(C.Refused, lambda: S.set_values({canonical: 300}, WHY, p=db), canonical, "240")
        for name, (_source, factor) in S.SETTING_ALIASES.items():
            for minutes in (1, 240):
                S.set_values({name: minutes * factor}, WHY, p=db)
                with closing(C.read(db)) as conn:
                    for mirror, (_canonical, scale) in S.SETTING_ALIASES.items():
                        row = conn.execute("SELECT value FROM settings WHERE name=?", (mirror,)).fetchone()
                        assert S._decode(PRODUCTION_DECLARATIONS[mirror], row) == minutes * scale
            refused(C.Refused, lambda: S.set_values({name: 0}, WHY, p=db), name)
            refused(C.Refused, lambda: S.set_values({name: 241 * factor}, WHY, p=db), name)
        seconds = "role_schedule.seat_restart.bench.backstop_human_idle_s"
        refused(C.Refused, lambda: S.set_values({seconds: 90}, WHY, p=db), "whole minutes")
        refused(C.Refused, lambda: S.set_values({canonical: 20, seconds: 1260}, WHY, p=db), "conflicting")



def t_census_overlay_is_scoped_to_its_source(tmp):
    """Only keys replaced for this source may hide a legacy file read."""
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS):
        path = tmp / "reader.py"
        decls = [d for d in S.DECLARATIONS.values() if d.step == "ticket-lane-steering"]
        for call in ("S.overlay_step", "overlay_step"):
            for step, source, key, setting in (
                ("caps-and-limits", S._LANE, "max_live", "ticket_lane.max_live"),
                ("holds-and-pauses", S._LANE, "enabled", "ticket_lane.enabled"),
                ("ticket-lane-steering", "wrong.json", "enabled", "ticket_lane.enabled"),
            ):
                path.write_text("import json\nfrom pathlib import Path\nimport control_settings as S\n"
                                f"raw = json.loads(Path('list_dispatch.json').read_text())\n"
                                f"raw = {call}({step!r}, raw, source={source!r})\n"
                                f"print(raw[{key!r}])\n")
                lines = list(S._legacy_readers(tmp, {path.name}, decls))
                assert any(setting in line for line in lines), (call, step, source, lines)
            path.write_text("import json\nfrom pathlib import Path\nimport control_settings as S\n"
                            "raw = json.loads(Path('list_dispatch.json').read_text())\n"
                            f"raw = {call}('ticket-lane-steering', raw, source={S._LANE!r})\n"
                            "print(raw['enabled'])\n")
            assert list(S._legacy_readers(tmp, {path.name}, decls)) == []



def t_batch_reads_fetch_settings_once(tmp):
    """A batch preserves individual readings while issuing one settings fetch, including aliases."""
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS):
        canonical = "slot_allocator.presence.afk_min"
        names = [canonical, *S.SETTING_ALIASES, "mod_pipeline.advancing"]
        original_read = C.read
        statements = []
        def traced(*a, **kw):
            conn = original_read(*a, **kw)
            conn.set_trace_callback(statements.append)
            return conn
        db = tmp / "batch.db"
        C.init(db)
        S.seed_fixture_store(db, steps=("slot-allocator", "mod-pipeline-steering"))
        expected = {n: S.setting(n, p=db) for n in names}
        with closing(C.read(db)) as conn:
            revision = conn.execute("SELECT MAX(rev) FROM settings").fetchone()[0]
        for kind in ("snapshot", "advancing", "overlay"):
            statements.clear()
            with patch.object(C, "read", side_effect=traced):
                if kind == "snapshot":
                    values, rev = S.read_snapshot(names, p=db, with_rev=True)
                    assert values == expected and rev == revision
                elif kind == "advancing":
                    values, advancing = S.read_snapshot_and_advancing(names, p=db)
                    assert values == expected and advancing == [C.key(m) for m in expected["mod_pipeline.advancing"]]
                else:
                    raw = {"definition": "kept"}
                    values = S.overlay_step("slot-allocator", raw, p=db)
                    assert values["definition"] == "kept" and raw == {"definition": "kept"}
                    assert values["presence"]["afk_min"] == expected[canonical]
            fetches = [q for q in statements if q.upper().startswith("SELECT") and "FROM settings" in q]
            probes = [q for q in statements if "sqlite_master" in q and "settings" in q]
            print("batch query measurement", kind, "settings fetches", len(fetches), "table probes", len(probes))
            assert len(fetches) == 1 and len(probes) == 1, statements
        with C.txn(db) as conn:
            conn.execute("DELETE FROM settings WHERE name=?", (canonical,))
        refused(S.SettingMissing, lambda: S.read_snapshot(names, p=db), canonical)



def t_undo_of_legacy_alias_act_is_refused_without_a_crash(tmp):
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS):
        db, canonical = _legacy_presence_store(tmp)
        alias = "slot_allocator.presence.bench_min"
        for before in ({alias: 20}, {}, {alias: None}):
            with C.txn(db) as conn:
                act = C._act(conn, "set", "settings", before, {alias: 20}, "historical alias-only act")
                conn.execute("UPDATE settings SET act=?,rev=? WHERE name=?", (act["id"], act["rev"], alias))
            previous = acts(db)
            result = C.undo(act["id"], WHY, p=db)
            assert not result["ok"] and all(word in result["why"] for word in (alias, canonical, "pipe set")), result
            assert acts(db) == previous
        with C.txn(db) as conn:
            conn.execute("DELETE FROM settings WHERE name=?", (alias,))
        result = C.undo(act["id"], WHY, p=db)
        assert not result["ok"] and alias in result["why"] and canonical in result["why"], result
        canonical_act = S.set_values({canonical: 21}, WHY, p=db)
        undone = C.undo(canonical_act["id"], WHY, p=db)
        assert undone["ok"] and undone["act"]["undoes"] == canonical_act["id"] and S.setting(canonical, p=db) == 20



def t_retired_rows_are_outside_the_repo_census(tmp):
    with patch.object(S, "DECLARATIONS", declarations()), patch.object(S, "RULES", {}):
        db = start(tmp)
        del S.DECLARATIONS[ENABLED]
        with closing(C.read(db)) as conn:
            assert conn.execute("SELECT value FROM settings WHERE name=?", (ENABLED,)).fetchone()[0] == "true"
        refused(C.Refused, lambda: S.setting(ENABLED, p=db), "unknown setting")
        assert not any(line.startswith(ENABLED + " =") for line in S.settings(p=db))
        with patch.object(S, "_tracked", return_value=set()), \
                patch.object(C, "read", side_effect=AssertionError("census must read only the repo")):
            code, lines = S.census(STEP, root=tmp)
        # Retirement preserves historical rows; the repo-only census has no database row inventory.
        assert code == 0 and not any(ENABLED in line for line in lines), (code, lines)


def t_read_snapshot_with_rev_reads_copy_once(tmp):
    """Reading snapshot settings with_rev uses one copy read so values and revision cannot tear."""
    import control_snapshot as SNAP
    docs = [
        {"schema": 1, "rev": 10, "sent_at": 1.0,
         "settings": {"ticket_lane.enabled": True, "slot_allocator.presence.afk_min": 20}},
        {"schema": 1, "rev": 11, "sent_at": 2.0,
         "settings": {"ticket_lane.enabled": False, "slot_allocator.presence.afk_min": 30}},
    ]
    calls = []
    def fake_read_copy(*a, **kw):
        idx = min(len(calls), len(docs) - 1)
        calls.append(idx)
        return docs[idx]
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS), \
            patch.object(SNAP, "use_snapshot", return_value=True), \
            patch.object(SNAP, "read_copy", side_effect=fake_read_copy):
        vals, rev = S.read_snapshot(["ticket_lane.enabled", "slot_allocator.presence.bench_min"], with_rev=True)
        assert len(calls) == 1, f"expected 1 read_copy call, got {len(calls)}"
        assert vals == {"ticket_lane.enabled": True, "slot_allocator.presence.bench_min": 20}, vals
        assert rev == 10, rev
        calls.clear()
        plain = S.read_snapshot(["ticket_lane.enabled", "slot_allocator.presence.bench_min"], with_rev=False)
        assert len(calls) == 1 and plain == vals, (len(calls), plain)


def t_read_snapshot_and_advancing_resolves_aliases(tmp):
    """read_snapshot_and_advancing resolves SETTING_ALIASES on canonical-only snapshots like read_snapshot."""
    import control_snapshot as SNAP
    doc = {
        "schema": 1, "rev": 12, "sent_at": 1.0,
        "settings": {
            "ticket_lane.enabled": True,
            "slot_allocator.presence.afk_min": 20,
            "mod_pipeline.advancing": ["Pyrelands"],
        },
        "advancing": ["Pyrelands"],
    }
    calls = []
    def fake_read_copy(*a, **kw):
        calls.append(1)
        return doc
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS), \
            patch.object(SNAP, "use_snapshot", return_value=True), \
            patch.object(SNAP, "read_copy", side_effect=fake_read_copy):
        names = ["ticket_lane.enabled", "slot_allocator.presence.bench_min",
                 "role_schedule.seat_restart.bench.backstop_human_idle_s"]
        vals, adv = S.read_snapshot_and_advancing(names)
        assert len(calls) == 1, len(calls)
        assert vals == {
            "ticket_lane.enabled": True,
            "slot_allocator.presence.bench_min": 20,
            "role_schedule.seat_restart.bench.backstop_human_idle_s": 1200,
        }, vals
        assert adv == ["Pyrelands"], adv


def t_legacy_readers_releases_sources_and_avoids_per_file_decl_scans(tmp):
    """_legacy_readers releases raw source strings after AST parsing and pre-groups declarations outside the file loop."""
    import gc, weakref
    class TrackedText(str):
        pass
    decls = [d for d in PRODUCTION_DECLARATIONS.values() if d.step == "ticket-lane-steering"]
    tracked = set()
    (tmp / "unrelated.py").write_text("x = 1\n", encoding="utf-8")
    tracked.add("unrelated.py")
    for idx in range(8):
        name = f"clean_{idx}.py"
        (tmp / name).write_text("SRC = 'list_dispatch.json'\n", encoding="utf-8")
        tracked.add(name)
    (tmp / "reader.py").write_text(
        "import json\nfrom pathlib import Path\n"
        "raw = json.loads(Path('list_dispatch.json').read_text())\n"
        "print(raw['enabled'], raw['max_live'])\n",
        encoding="utf-8",
    )
    tracked.add("reader.py")
    refs = {}
    real_read_text = Path.read_text
    def tracked_read_text(self, *a, **kw):
        text = TrackedText(real_read_text(self, *a, **kw))
        if self.parent == tmp and self.name in tracked:
            refs[self.name] = weakref.ref(text)
        return text
    real_path = S.Path
    decl_source_path_calls = 0
    def counting_path(arg, *a, **kw):
        nonlocal decl_source_path_calls
        if arg == S._LANE:
            decl_source_path_calls += 1
        return real_path(arg, *a, **kw)
    with patch.object(S, "DECLARATIONS", {d.name: d for d in decls}), \
            patch.object(Path, "read_text", tracked_read_text), \
            patch.object(S, "Path", side_effect=counting_path):
        gen = S._legacy_readers(tmp, tracked, decls)
        first = next(gen)
        gc.collect()
        assert refs.keys() == tracked, (sorted(refs), sorted(tracked))
        retained = sorted(name for name, ref in refs.items() if ref() is not None)
        assert not retained, f"candidates source text was still retained after AST parsing: {retained}"
        rest = list(gen)
    lines = [first, *rest]
    assert len(lines) == 2 and lines == sorted(lines), lines
    assert any("ticket_lane.enabled" in line for line in lines) and any("ticket_lane.max_live" in line for line in lines)
    # 3 O(decls) passes (filenames, step_keys, decls_by_source), never O(files * decls).
    assert decl_source_path_calls <= 3 * len(decls), (decl_source_path_calls, len(decls))


def t_seed_fixture_store_reads_each_source_once_in_one_txn(tmp):
    """seed_fixture_store parses each fixture file once and writes all unseeded steps in one SQLite transaction."""
    from contextlib import contextmanager
    db = tmp / "seeded.db"
    C.init(db, seed_settings=False)
    json_calls = []
    txn_calls = 0
    orig_json = S._source_json
    orig_txn = C.txn
    def counting_json(path):
        json_calls.append(str(path))
        return orig_json(path)
    @contextmanager
    def counting_txn(*a, **kw):
        nonlocal txn_calls
        txn_calls += 1
        with orig_txn(*a, **kw) as conn:
            yield conn
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS), \
            patch.object(S, "_source_json", side_effect=counting_json), \
            patch.object(C, "txn", side_effect=counting_txn):
        S.seed_fixture_store(db)
        assert len(json_calls) == len(set(json_calls)) and len(json_calls) > 0, (len(json_calls), len(set(json_calls)))
        assert txn_calls == 1, f"expected 1 transaction, got {txn_calls}"
        before_acts = acts(db)
        assert S.setting("ticket_lane.enabled", p=db) in (True, False)
        assert S.setting("slot_allocator.presence.afk_min", p=db) > 0
        assert S.setting("role_models.builder.model", p=db)
        # Re-seeding an already-seeded store is idempotent and writes no extra acts.
        S.seed_fixture_store(db)
        assert acts(db) == before_acts


def t_corrupt_owner_hold_extra_raises_setting_unreadable(tmp):
    """Corrupt or non-object switches.extra on an owner hold raises SettingUnreadable naming owner_holds.mods."""
    with patch.object(S, "DECLARATIONS", PRODUCTION_DECLARATIONS):
        db = tmp / "corrupt_extra.db"
        C.init(db, seed_settings=False)
        S.seed_fixture_store(db, steps=("holds-and-pauses",))
        C.hold_owner("ExtraTestMod", "hold for extra check", date="2026-12-01", p=db)
        assert any(h["mod"] == "ExtraTestMod" for h in S.setting("owner_holds.mods", p=db))
        for bad_extra in ("{corrupt", "[1]"):
            with C.txn(db) as conn:
                conn.execute("UPDATE switches SET extra=? WHERE layer='owner' AND scope='mod:ExtraTestMod'", (bad_extra,))
            refused(S.SettingUnreadable, lambda: S.setting("owner_holds.mods", p=db), "owner_holds.mods")
            refused(S.SettingUnreadable, lambda: S.read_snapshot(["owner_holds.mods"], p=db), "owner_holds.mods")
            refused(S.SettingUnreadable, lambda: S.settings("owner_holds.mods", p=db), "owner_holds.mods")


def main():
    tests = (
        t_corrupt_owner_hold_extra_raises_setting_unreadable,
        t_seed_fixture_store_reads_each_source_once_in_one_txn,
        t_legacy_readers_releases_sources_and_avoids_per_file_decl_scans,
        t_read_snapshot_and_advancing_resolves_aliases,
        t_read_snapshot_with_rev_reads_copy_once,
        t_retired_rows_are_outside_the_repo_census,
        t_undo_of_legacy_alias_act_is_refused_without_a_crash,
        t_batch_reads_fetch_settings_once,
        t_census_overlay_is_scoped_to_its_source,
        t_presence_alias_ranges_keep_deployed_readers_readable,
        t_every_act_is_a_program,
        t_a_setting_is_declared_in_code,
        t_a_write_is_checked_against_its_declaration,
        t_the_count_of_mods_at_once_may_be_zero,
        t_a_write_checks_rules_across_settings,
        t_a_stale_write_is_refused,
        t_an_act_binds_at_the_next_launch_decision,
        t_one_act_one_record,
        t_undo_is_a_new_act,
        t_an_unreadable_store_starts_nothing,
        t_a_missing_row_is_a_stop,
        t_no_reader_falls_back_to_a_default,
        t_only_a_migration_step_writes_a_first_row,
        t_the_census_names_each_unmoved_setting,
        t_every_setting_has_a_reader,
        t_one_command_shows_every_value,
        t_every_act_is_copied_to_git,
        t_the_store_is_restored_from_the_acts_file,
        t_the_restore_rebuilds_the_switches,
        t_the_restore_reads_a_classified_row_by_its_meaning,
        t_every_act_reaches_the_digest_with_its_undo,
        t_a_test_never_reads_a_live_value,
        t_each_starter_of_work_reads_what_binds_it,
        t_archmagi_sends_one_whole_copy,
        t_a_stale_copy_stops_new_work_on_stevedesktop,
        t_a_windows_reader_reads_the_copy,
        t_each_migration_step_keeps_every_launch_decision,
        t_a_migrated_key_leaves_its_file_in_the_same_commit,
        t_the_slot_allocator_reads_the_store,
        t_the_role_schedule_reads_the_store,
        t_the_account_plan_reads_and_writes_the_store,
        t_acct_stays_a_command_on_the_store,
        t_each_group_3_step_shows_equal_decisions_before_it_lands,
        t_each_group_3_step_has_a_tested_undo,
        t_a_canonical_write_keeps_derived_rows_for_deployed_readers,
        t_a_canonical_only_journal_materializes_legacy_mirrors,
        t_derived_mirror_restorations_preserve_ordinary_before_checks,
    )
    rule = S.Rule("steve-fits-total", (STEVE, TOTAL), steve_fits_total)
    for test in tests:
        with TemporaryDirectory(prefix="settings-selftest-") as tmp, patch.dict(os.environ, {"RM_UNDER_SELFTEST": "1"}), \
                patch.object(S, "DECLARATIONS", declarations()), patch.object(S, "RULES", {rule.name: rule}):
            test(Path(tmp))
        print("ok", test.__name__)
    print(f"{len(tests)} settings promises passed")


if __name__ == "__main__":
    main()
