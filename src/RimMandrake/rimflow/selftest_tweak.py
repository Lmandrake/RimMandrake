#!/usr/bin/env python3
"""Offline fixtures for the Tweak boundary."""
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import tempfile

import tweak as T
import control as C


MOD = "Example"
CONCEPT = f"design/concepts/{MOD}"
SOURCE = f"src/RimMandrake/{MOD}"
DEF = f"{SOURCE}/Defs/Rate.xml"
TEST = f"{SOURCE}/selftest_rate.py"
TABLE = f"{CONCEPT}/version/test_table.json"
STAGE = f"{CONCEPT}/version/stage_record.json"
VERSION = f"{CONCEPT}/version/VERSION.json"
EXAM = f"{CONCEPT}/exam.json"
HOLD = "src/RimMandrake/rimflow/mod_owner_hold.json"


def put(root, path, data):
    f = root / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def commit(root, subject, *paths):
    git(root, "add", "--", *paths)
    git(root, "commit", "-qm", subject)
    return git(root, "rev-parse", "HEAD")


@contextmanager
def fixture(*, live_paths=None):
    with tempfile.TemporaryDirectory(prefix="rm-tweak-fixture-") as tmp:
        root = Path(tmp)
        git(root, "init", "-q")
        git(root, "config", "user.name", "Fixture")
        git(root, "config", "user.email", "fixture@example.invalid")
        tests = {"RATE": {"kind": "offline", "reads": [DEF], "file": TEST, "command": "python3 " + TEST}}
        if live_paths:
            tests["WALK"] = {"kind": "live_minimal", "stage": 6, "reads": live_paths}
        for path, data in {
            DEF: "<Defs><ThingDef><defName>Example</defName><rate>2</rate></ThingDef></Defs>",
            TEST: "assert True\n",
            TABLE: {"bars": [], "tests": tests},
            VERSION: {"state": "locked", "version": "0.2.0", "scope_answer": "OWNER:1"},
            STAGE: {"stage": "passed", "moves": [{"to": "passed"}]},
            EXAM: {"state": "signed"},
            HOLD: {"holds": []},
        }.items():
            put(root, path, data)
        base = commit(root, "fixture", DEF, TEST, TABLE, VERSION, STAGE, EXAM, HOLD)
        git(root, "tag", "mod/Example/v0.2.0", base)
        yield root, base


def refuses(call, reason):
    try:
        call()
    except T.Refused as exc:
        assert reason in str(exc), (reason, str(exc))
    else:
        raise AssertionError("accepted a planted fault: " + reason)


def tune(root):
    put(root, DEF, (root / DEF).read_text().replace(">2<", ">3<"))
    return commit(root, "tune", DEF)


def t_live_delta_does_not_reopen_walk():
    with fixture(live_paths=[DEF]) as (root, base):
        new = tune(root)
        refuses(lambda: T.plan(root, MOD, base, new), "WALK")
    with fixture(live_paths=[f"{SOURCE}/Defs/Other.xml"]) as (root, base):
        new = tune(root)
        plan = T.plan(root, MOD, base, new)
        assert set(plan.checks) == {"RATE"}
        assert plan.paths == [DEF]


def t_offline_delta_keeps_certificate():
    with fixture() as (root, base):
        new = tune(root)
        plan = T.plan(root, MOD, base, new)
        assert set(plan.checks) == {"RATE"}
        import judge_certificate as JC
        test = plan.checks["RATE"]
        build = JC.test_build(str(root), test)
        reading = {"ran": True, "rc": 0, "result": "PASS", "build": build, "command": test["command"]}
        rec = {"schema": 1, "id": "one", "mod": MOD, "version": "0.2.0", "reads": ["gemini"],
               "paths": [DEF], "offline": {"RATE": reading}, "subject": "Tune rate"}
        put(root, f"{CONCEPT}/version/tweaks/one.json", rec)
        receipt = commit(root, "receipt", f"{CONCEPT}/version/tweaks/one.json")
        assert JC.effective_stamp(str(root), MOD, "RATE", test, build) == reading
        failed = {"ran": True, "rc": 1, "result": "FAIL", "build": build, "command": test["command"]}
        assert JC.effective_stamp(str(root), MOD, "RATE", dict(test, runs_today=failed), build) == failed
        assert T.certificate_stamp(root, MOD, "RATE", test, "planted-fingerprint") is None
        assert not json.loads((root / TABLE).read_text())["tests"]["RATE"].get("runs_today")
        assert git(root, "rev-parse", receipt + "^") == new


def t_version_and_exam_bytes_stand():
    with fixture() as (root, base):
        for path in (VERSION, STAGE, EXAM, TABLE):
            git(root, "checkout", "-q", "--detach", base)
            put(root, path, {"planted": True})
            new = commit(root, "planted", path)
            refuses(lambda: T.plan(root, MOD, base, new), "full pipeline")
        git(root, "checkout", "-q", "--detach", base)
        new = tune(root)
        T.plan(root, MOD, base, new)
        assert git(root, "diff", base, new, "--", VERSION, STAGE, EXAM, TABLE) == ""
        assert git(root, "rev-parse", "mod/Example/v0.2.0") == base


def t_significant_repair_gets_one_fresh_read():
    calls = []
    verdicts = iter([{"decision": "fix", "case": "example", "repair": "delta", "plant": "fault", "check": "RATE"},
                     {"decision": "pass"}])

    def reader(provider, packet):
        calls.append((provider, packet))
        return next(verdicts)

    def repair(verdict):
        assert verdict["plant"] == "fault"
        calls.extend(["RED", "GREEN"])
        return "repair-only"

    assert T.review("codex", "initial-only", reader, repair) == ["gemini", "codex"]
    assert calls == [("gemini", "initial-only"), "RED", "GREEN", ("codex", "repair-only")]
    calls.clear()
    fault = {"decision": "fix", "case": "example", "repair": "delta", "plant": "fault", "check": "RATE"}
    verdicts = iter([fault, fault])
    flags = []
    refuses(lambda: T.review("codex", "initial-only", reader, repair, flags.append), "third")
    assert flags == ["example"] and len([c for c in calls if isinstance(c, tuple)]) == 2
    with fixture() as (root, base):
        path = f"{CONCEPT}/checks/selftest_added.py"
        put(root, path, f"READS = ({DEF!r},)\nassert 1 == 1, 'fixed calculation'\n")
        new = T.candidate_commit(root, base, [path], root / ".git")
        draft = T.plan(root, MOD, base, new)
        fix = f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
        fix += "@@ -2 +2 @@\n-assert 1 == 1, 'fixed calculation'\n+assert 2 == 2, 'fixed calculation'\n"
        plant = fix.split("@@", 1)[0] + "@@ -2 +2 @@\n-assert 2 == 2, 'fixed calculation'\n"
        plant += "+assert 2 == 1, 'fixed calculation'\n"
        repaired, check_rows, seen = T.draft_repair(root, draft, {"repair": fix, "plant": plant, "check": path})
        assert check_rows[path]["rc"] == 0 and repaired.candidate != new
        assert "fixed calculation" in seen and "assert 2 == 1" not in seen


def t_one_receipt_without_a_ticket():
    with fixture() as (root, base):
        assert T.page_lines(root, MOD) == []
        for ident in ("one", "two"):
            path = f"{CONCEPT}/version/tweaks/{ident}.json"
            put(root, path, {"schema": 1, "id": ident, "mod": MOD, "version": "0.2.0", "subject": ident,
                             "paths": [DEF], "reads": ["gemini"], "offline": {}, "visual": True})
            assert not T.reviewed_commit(root, MOD, commit(root, ident, path))
        assert sum(s.startswith("Tweak ") for s in T.page_lines(root, MOD)) == 2
        assert len(T.visual_offers(root, MOD, T.receipts(root, MOD))) == 2
        assert sum("optional" in s for s in T.page_lines(root, MOD)) == 0
        put(root, f"{CONCEPT}/version/walk_stage.json", {"stations": []})
        assert sum("optional" in s for s in T.page_lines(root, MOD)) == 1
        assert T.receipt_at(root, MOD, "one", "HEAD")
        assert not (root / "infrastructure").exists()
        assert git(root, "diff", base, "HEAD", "--", STAGE, VERSION, EXAM) == ""
        ident = "same-commit"
        path = T.receipt_path(MOD, ident)
        put(root, path, {"schema": 1, "id": ident, "mod": MOD, "version": "0.2.0", "subject": ident,
                         "paths": [DEF], "reads": ["gemini"], "offline": {}})
        put(root, DEF, "<Defs/>")
        sha = commit(root, ident, path, DEF)
        assert T.reviewed_commit(root, MOD, sha)


def t_holds_and_parallel_writers_fence_publish():
    with fixture() as (root, base):
        db = str(root / "control.db")
        C.init(db)
        T.require_idle(root, MOD, "passed", db=db)
        C.switch("all", True, "planted stop", p=db)
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db), "planted stop")
        C.switch("all", False, "fixture lift", p=db)
        put(root, HOLD, {"holds": [{"mod": MOD, "date": "2026-12-01", "said": "planted owner hold"}]})
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db), "planted owner hold")
        put(root, HOLD, {"holds": []})
        spec = {"family": "probe", "unit": "builder", "mod": MOD}
        assert C.admit(spec, p=db)["ok"]
        refuses(lambda: T.require_idle(root, MOD, "passed", db=db), "builder")
        with T.mod_lock(MOD, directory=root):
            refuses(lambda: take_lock(root), "another Tweak")
        new = tune(root)
        plan = T.plan(root, MOD, base, new)
        T.check_drift(root, plan, base)
        put(root, EXAM, {"state": "moved"})
        moved = commit(root, "peer edit", EXAM)
        refuses(lambda: T.check_drift(root, plan, moved), "changed")


def take_lock(root):
    with T.mod_lock(MOD, directory=root):
        pass


def t_publish_door_still_runs():
    # The real publish entry point selects the ordinary door even when a caller supplies a push fence.
    from unittest.mock import patch
    import publish as P
    with fixture() as (root, _):
        called = []
        with patch.object(P, "plant_door"), patch.object(P, "landing_rev", return_value="HEAD"), \
                patch.object(P, "_changed_since_origin", return_value=[TEST]), \
                patch.object(P, "_door_with_form_repair", side_effect=P.Refuse("planted red door")), \
                patch.object(P, "land", side_effect=lambda *a, **k: called.append("pushed")):
            try:
                P.publish(str(root), [], None, push_fence=lambda *a: None)
            except P.Refuse as exc:
                assert "planted red door" in str(exc)
            else:
                raise AssertionError("passed a red publish door")
        assert not called


def main():
    tests = (
        t_live_delta_does_not_reopen_walk,
        t_offline_delta_keeps_certificate,
        t_version_and_exam_bytes_stand,
        t_significant_repair_gets_one_fresh_read,
        t_one_receipt_without_a_ticket,
        t_holds_and_parallel_writers_fence_publish,
        t_publish_door_still_runs,
    )
    for test in tests:
        test()
        print("PASS", test.__name__, flush=True)


if __name__ == "__main__":
    main()
