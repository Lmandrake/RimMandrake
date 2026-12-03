#!/usr/bin/env python3
"""Recheck the five findings from the flight publish against this checkout."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src/RimMandrake"
UTILS = SRC / "Utils"
RIMFLOW = SRC / "rimflow"
sys.path[:0] = [str(UTILS), str(RIMFLOW)]

import control
import gemini_worker
import publish
import time_budget
import time_budget_lint


def run_check(path, *args, **settings):
    with tempfile.TemporaryDirectory() as state:
        env = dict(publish.door_env(), RM_DISPATCHER_STATE=state, **settings)
        result = subprocess.run([sys.executable, str(path), *args], cwd=ROOT, text=True, env=env,
                                capture_output=True, timeout=time_budget.CALL_S)
    if result.returncode:
        raise AssertionError(f"{path.name} exited {result.returncode}\n{result.stdout}{result.stderr}")


def t_close_remainder_fixtures_pass():
    run_check(RIMFLOW / "selftest_close_remainder.py")


def t_lease_fixtures_pass():
    run_check(RIMFLOW / "selftest_lease.py")


def t_dispatch_fixtures_pass():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "caller-control.db")
        control.init(db, seed_settings=True)
        control.import_owner({mod: {"mod": mod, "date": "2026-11-26", "said": "caller fixture hold"}
                              for mod in ("Graffiti", "PyrelandsMechanics")}, p=db)
        run_check(RIMFLOW / "selftest_maturation_dispatch.py", RM_CONTROL_DB=db)


def t_slot_fixture_time_budgets_pass():
    path = "src/RimMandrake/Utils/selftest_treecheck_slots.py"
    budgets = time_budget_lint.budgets_in_py(path, (ROOT / path).read_text(encoding="utf-8"))
    diagnostics = time_budget_lint.judge(budgets, time_budget_lint.load_known())
    if diagnostics:
        raise AssertionError("\n".join(diagnostics))


def t_pending_messages_distinguish_absence_from_failure():
    run_check(UTILS / "could_not_look_lint.py", "--files", str(RIMFLOW / "gemini_worker.py"))
    with tempfile.TemporaryDirectory() as tmp:
        journal = Path(tmp) / "pending_messages.json"
        if gemini_worker._pending_door_messages(journal) != []:
            raise AssertionError("an absent message journal must read as an empty list")
        journal.write_text("{", encoding="utf-8")
        try:
            gemini_worker._pending_door_messages(journal)
        except json.JSONDecodeError:
            pass
        else:
            raise AssertionError("an invalid message journal read as empty")
        with patch.object(Path, "read_text", side_effect=PermissionError("fixture read denied")):
            try:
                gemini_worker._pending_door_messages(journal)
            except PermissionError:
                pass
            else:
                raise AssertionError("an unreadable message journal read as empty")


def main():
    failed = False
    for test in (t_close_remainder_fixtures_pass, t_lease_fixtures_pass, t_dispatch_fixtures_pass,
                 t_slot_fixture_time_budgets_pass, t_pending_messages_distinguish_absence_from_failure):
        try:
            test()
            print(f"PASS {test.__name__}", flush=True)
        except (AssertionError, OSError, subprocess.SubprocessError) as error:
            print(f"FAIL {test.__name__}\n{error}", flush=True)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
