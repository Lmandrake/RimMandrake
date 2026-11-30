#!/usr/bin/env python3
"""Settings recovery tests against scratch SQLite stores and a stubbed Git transport."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import control as C
import control_acts_export as X


INITIAL = {"slots.total": 4, "slots.by_host": {"Archmagi": 3, "SteveDesktop": 1},
           "roles.disabled": ["judge"], "lane.enabled": True}
CHANGED = {"slots.total": 6, "roles.disabled": ["judge", "steward"], "lane.enabled": False}
FINAL = {**INITIAL, "slots.total": 5}


def make_store(path):
    """Seed settings history with a multi-key import, a write, an undo, and a later write."""
    C.init(path)
    C.switch("mod:Graffiti", True, "legacy switch", p=path, now=100)
    with C.txn(path) as c:
        c.execute("CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL, act TEXT NOT NULL)")
        imported = C._act(c, "import", "settings", {}, INITIAL, "import fixture from its old file", now=101)
        before = {name: INITIAL[name] for name in CHANGED}
        changed = C._act(c, "set", "settings", before, CHANGED, "change three settings", idem="test-set", now=102)
        undone = C._act(c, "undo", "settings", CHANGED, before, "undo the change", undoes=changed["id"], now=103)
        final = C._act(c, "set", "settings", {"slots.total": 4}, {"slots.total": 5},
                       "increase total\u2028after review", owner_said="Five slots", now=104)
        last_act = dict.fromkeys(INITIAL, imported["id"])
        last_act.update(dict.fromkeys(CHANGED, undone["id"]))
        last_act["slots.total"] = final["id"]
        c.executemany("INSERT INTO settings (name, value, act) VALUES (?, ?, ?)",
                      [(name, json.dumps(value, sort_keys=True), last_act[name]) for name, value in FINAL.items()])


def t_every_act_is_copied_to_git():
    with tempfile.TemporaryDirectory() as root:
        root = Path(root)
        store = root / "source.db"
        make_store(store)
        expected = C._q("SELECT * FROM acts ORDER BY rev", p=store)
        previous = "".join(json.dumps(act, sort_keys=True, ensure_ascii=False) + "\n" for act in expected[:-1])
        replies = {"rev-parse": "base\n", "hash-object": "blob\n", "read-tree": "", "update-index": "",
                   "write-tree": "tree\n", "commit-tree": "new-tip\n"}
        with patch.object(X, "_fetch"), patch.object(X, "_published", return_value=previous), \
                patch.object(X, "_git", side_effect=lambda repo, op, *args, **kwargs: replies[op]) as git, \
                patch.object(X.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as transport:
            code, lines = X.run(repo=str(root), store=store, reading=root / "reading.json")

        assert code == X.OK and lines[-1] == "PUBLISHED new-tip", (code, lines)
        blob = next(c.kwargs["inp"] for c in git.call_args_list if c.args[1] == "hash-object")
        assert [json.loads(line) for line in io.StringIO(blob)] == expected
        assert [c.args for c in git.call_args_list if c.args[1] == "update-index"] == [
            (str(root), "update-index", "--add", "--cacheinfo", "100644,blob,infrastructure/state/control/acts.jsonl")
        ]
        assert transport.call_args_list[0].args[0] == [
            "git", "-C", str(root), "push", "-q", "origin", "new-tip:refs/heads/main"
        ]


def t_the_store_is_restored_from_the_acts_file():
    import control_settings as S

    with tempfile.TemporaryDirectory() as root:
        root = Path(root)
        source, acts, restored = (root / name for name in ("source.db", "acts.jsonl", "restored.db"))
        make_store(source)
        expected = C._q("SELECT * FROM settings ORDER BY name", p=source)
        assert {row["name"]: json.loads(row["value"]) for row in expected} == FINAL
        rev = C._q("SELECT v FROM meta WHERE k='rev'", p=source, one=True)
        assert C.export_acts(acts, p=source) == 5
        source.unlink()

        def restore(path, destination):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = S.main(["restore", "--from", str(path), "--to", str(destination)])
            return code, out.getvalue()

        code, output = restore(acts, restored)
        assert code == 0, output
        assert C._q("SELECT * FROM settings ORDER BY name", p=restored) == expected
        assert C._q("SELECT v FROM meta WHERE k='rev'", p=restored, one=True) == rev
        round_trip = root / "reexport.jsonl"
        assert C.export_acts(round_trip, p=restored) == 5
        assert round_trip.read_bytes() == acts.read_bytes()

        before = restored.read_bytes()
        code, output = restore(acts, restored)
        assert code != 0 and "already exists" in output, output
        assert restored.read_bytes() == before
        active = root / "active.db"
        with patch.dict(os.environ, {"RM_CONTROL_DB": str(active)}):
            code, output = restore(acts, active)
        assert code != 0 and not active.exists(), output

        invalid = root / "invalid.jsonl"
        lines = acts.read_bytes().splitlines(keepends=True)
        invalid.write_bytes(b"".join(lines[:2] + lines[3:]))
        failed = root / "failed.db"
        code, output = restore(invalid, failed)
        assert code != 0 and "line 3" in output and not failed.exists(), output


def t_a_removed_setting_is_absent_after_restore():
    import control_settings as S

    with tempfile.TemporaryDirectory() as root:
        root = Path(root)
        source, acts, restored = (root / name for name in ("source.db", "acts.jsonl", "restored.db"))
        C.init(source)
        with C.txn(source) as c:
            c.execute("CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL, act TEXT NOT NULL)")
            C._act(c, "import", "settings", {}, {"keep": 1, "drop": 2}, "import two", now=1)
            C._act(c, "set", "settings", {"drop": 2}, {}, "remove one", now=2)
        C.export_acts(acts, p=source)
        assert S.restore(acts, restored) == 2
        rows = C._q("SELECT name, value, act FROM settings ORDER BY name", p=restored)
        assert [(r["name"], json.loads(r["value"]), r["act"]) for r in rows] == [("keep", 1, "ct_000001")], rows


def main():
    failed = []
    for test in (t_every_act_is_copied_to_git, t_the_store_is_restored_from_the_acts_file,
                 t_a_removed_setting_is_absent_after_restore):
        try:
            test()
        except Exception:
            import traceback
            traceback.print_exc()
            failed.append(test.__name__)
    if failed:
        print("FAILED " + ", ".join(failed))
        return 1
    print("PASS selftest_control_settings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
