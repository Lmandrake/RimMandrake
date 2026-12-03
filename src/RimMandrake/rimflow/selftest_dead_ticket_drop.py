#!/usr/bin/env python3
"""Selftest for src/RimMandrake/rimflow/dead_ticket_drop.py.

Boundary page: design/specs/2026-12-01-dead-ticket-drop/boundary.md.
Uses only synthetic in-memory fixtures and temporary repositories; never reads live settings or mutates the repo ledger.
"""
import inspect
import json
import os
import shlex
import subprocess
import sys
import tempfile
import traceback
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("RM_UNDER_SELFTEST", "1")

import time_budget  # noqa: E402
import dead_ticket_drop as D  # noqa: E402

TS0 = "2026-11-20T10:00:00Z"
TS1 = "2026-11-21T10:00:00Z"
TS2 = "2026-11-22T10:00:00Z"


def _file_ev(iid, title, *, kind="task", effect=None, target=None, ts=TS0, tsn=1):
    ev = {
        "ts": ts,
        "tsn": tsn,
        "seat": "BENCH",
        "event": "file",
        "id": iid,
        "for": "BENCH",
        "title": title,
        "kind": kind,
    }
    if effect is not None:
        ev["effect"] = effect
    if target is not None:
        ev["target"] = target
    return ev


def _home_ev(iid, home, group="pipe", flag="LOOKS CURRENT", reason=None, ts=TS0, tsn=2):
    ev = {
        "ts": ts,
        "tsn": tsn,
        "seat": "BENCH",
        "event": "home",
        "id": iid,
        "home": home,
        "group": group,
        "flag": flag,
    }
    if reason is not None:
        ev["reason"] = reason
    return ev


def _block_ev(iid, reason, *, on=None, also_on=None, kind="item", lift_at=None, ts=TS1, tsn=3):
    ev = {
        "ts": ts,
        "tsn": tsn,
        "seat": "BENCH",
        "event": "block",
        "id": iid,
        "reason": reason,
        "kind": kind,
    }
    if on is not None:
        ev["on"] = on
    if also_on is not None:
        ev["also_on"] = list(also_on)
    if lift_at is not None:
        ev["lift_at"] = lift_at
    return ev


def _unblock_ev(iid, ts=TS2, tsn=4):
    return {"ts": ts, "tsn": tsn, "seat": "BENCH", "event": "unblock", "id": iid, "reason": "cleared"}


def _drop_ev(iid, reason="obsolete", *, release_dependents=False, ts=TS2, tsn=5):
    ev = {"ts": ts, "tsn": tsn, "seat": "BENCH", "event": "drop", "id": iid, "reason": reason}
    if release_dependents:
        ev["release_dependents"] = True
    return ev


def _supersede_ev(iid, by_id, ts=TS1, tsn=4):
    return {"ts": ts, "tsn": tsn, "seat": "BENCH", "event": "supersede", "id": iid, "by": by_id, "reason": "replaced"}


def _close_ev(iid, ts=TS2, tsn=6):
    return {"ts": ts, "tsn": tsn, "seat": "BENCH", "event": "close", "id": iid, "sha": "abcdef1234567", "noCode": "completed"}


def _dead_map(res):
    return {row["id"]: row for row in res["dead"]}


def t_every_named_path_gone_proves_dead_live_path_kept():
    tree = {
        "publish",
        "src/RimMandrake/rimflow/live_tool.py",
        "src/RimMandrake/Utils/sub/helper.py",
        "design/specs/2026-12-01-slender-pipeline/report.md",
        "src/RimMandrake/Pyrelands/About/About.xml",
    }
    events = [
        # All named concrete paths are gone -> PROVEN DEAD
        _file_ev("RIMMANDRAKE_FIX_RETIRED_FILE_ONLY",
                 "Fix src/RimMandrake/Utils/pipeline_tests.json:12 and design/specs/old_gone/page.md"),
        # One live path, one gone path -> NOT every path is gone -> KEPT
        _file_ev("RIMMANDRAKE_FIX_MIXED_LIVE_AND_GONE",
                 "Update src/RimMandrake/rimflow/live_tool.py:44 and src/RimMandrake/Utils/gone.py"),
        # Live directory path -> directory is live on main -> KEPT
        _file_ev("RIMMANDRAKE_AUDIT_LIVE_SUBDIR",
                 "Audit files under src/RimMandrake/Utils/sub/ for regressions"),
        # No repo paths named at all -> NOT proven dead -> KEPT
        _file_ev("RIMMANDRAKE_NO_PATHS_MENTIONED",
                 "Improve queue fairness across offline workers"),
        # Prose declares `new:` in ## refs -> planned new file, NOT gone -> KEPT
        _file_ev("RIMMANDRAKE_BUILD_NEW_DECLARED_FILE",
                 "Build src/RimMandrake/rimflow/brand_new.py"),
        # Prose declares bulleted/backticked `- new:` in ## refs -> planned new file, NOT gone -> KEPT
        _file_ev("RIMMANDRAKE_BUILD_BULLET_NEW_DECLARED_FILE",
                 "Build src/RimMandrake/rimflow/bullet_brand_new.py"),
        # Outcome check tests `test -f` on its own named deliverable -> NOT gone -> KEPT
        _file_ev("RIMMANDRAKE_BUILD_TEST_F_DELIVERABLE",
                 "Build src/RimMandrake/rimflow/not_built_yet.py",
                 effect="cmd:test -f src/RimMandrake/rimflow/not_built_yet.py"),
        # Ambiguous glob/placeholder/range paths -> CANNOT prove gone -> KEPT
        _file_ev("RIMMANDRAKE_GLOB_PATH_TOKEN",
                 "Check src/RimMandrake/rimflow/missing_*.py and src/RimMandrake/rimflow/gone_only.py"),
        _file_ev("RIMMANDRAKE_TEMPLATE_PATH_TOKEN",
                 "Update src/RimMandrake/rimflow/foo_<id>.py"),
        _file_ev("RIMMANDRAKE_RANGE_PATH_TOKEN",
                 "Check infrastructure/state/art_eval/runs/audit_20261105_g1..g4"),
        # Prose with ## refs `file:` pointing at a gone file -> PROVEN DEAD
        _file_ev("RIMMANDRAKE_REFS_FILE_GONE_PROSE",
                 "Clean up obsolete script"),
        # Prose with bulleted/backticked ## refs `- file:` pointing at a gone top-level file -> PROVEN DEAD
        _file_ev("RIMMANDRAKE_REFS_BULLET_TOPLEVEL_GONE",
                 "Clean up retired top-level wrapper"),
        # Prose with backticked/line-suffixed ## refs `file:` pointing at a live top-level file -> KEPT
        _file_ev("RIMMANDRAKE_REFS_BACKTICK_TOPLEVEL_LIVE",
                 "Tighten top-level publish script"),
        # Target field pointing at a gone file -> PROVEN DEAD
        _file_ev("RIMMANDRAKE_TARGET_FILE_GONE",
                 "Clean up retired target",
                 target="src/RimMandrake/Utils/gone_target.py"),
        # Gone path in title, but plain prose body names a live path -> KEPT
        _file_ev("RIMMANDRAKE_PROSE_BODY_LIVE_KEEPS",
                 "Update src/RimMandrake/Utils/gone_only_in_title.py"),
    ]
    prose = {
        "RIMMANDRAKE_BUILD_NEW_DECLARED_FILE": (
            "## refs\nnew: src/RimMandrake/rimflow/brand_new.py\n",
            None,
        ),
        "RIMMANDRAKE_BUILD_BULLET_NEW_DECLARED_FILE": (
            "## refs\n- new: `src/RimMandrake/rimflow/bullet_brand_new.py`\n",
            None,
        ),
        "RIMMANDRAKE_REFS_FILE_GONE_PROSE": (
            "## refs\nfile: src/RimMandrake/rimflow/retired_runner.py\n",
            None,
        ),
        "RIMMANDRAKE_REFS_BULLET_TOPLEVEL_GONE": (
            "## refs\n- file: `retired_top_wrapper.sh:19`\n",
            None,
        ),
        "RIMMANDRAKE_REFS_BACKTICK_TOPLEVEL_LIVE": (
            "## refs\n- file: `publish:44` (auto)\n",
            None,
        ),
        "RIMMANDRAKE_PROSE_BODY_LIVE_KEEPS": (
            "Still depends on src/RimMandrake/rimflow/live_tool.py in production.\n",
            None,
        ),
    }

    res = D.analyze(
        events,
        tree,
        held_mods={"Graffiti"},
        mod_folders={"Pyrelands", "Graffiti"},
        prose_by_id=prose,
    )
    dead = _dead_map(res)

    assert "RIMMANDRAKE_FIX_RETIRED_FILE_ONLY" in dead, dead
    assert dead["RIMMANDRAKE_FIX_RETIRED_FILE_ONLY"]["proof_kind"] == "paths_gone", dead
    assert "src/RimMandrake/Utils/pipeline_tests.json" in dead["RIMMANDRAKE_FIX_RETIRED_FILE_ONLY"]["proof"]
    assert "RIMMANDRAKE_REFS_FILE_GONE_PROSE" in dead, dead
    assert dead["RIMMANDRAKE_REFS_FILE_GONE_PROSE"]["proof_kind"] == "paths_gone", dead
    assert "RIMMANDRAKE_REFS_BULLET_TOPLEVEL_GONE" in dead, dead
    assert dead["RIMMANDRAKE_REFS_BULLET_TOPLEVEL_GONE"]["proof_kind"] == "paths_gone", dead
    assert "retired_top_wrapper.sh" in dead["RIMMANDRAKE_REFS_BULLET_TOPLEVEL_GONE"]["proof"]
    assert "RIMMANDRAKE_TARGET_FILE_GONE" in dead, dead
    assert dead["RIMMANDRAKE_TARGET_FILE_GONE"]["proof_kind"] == "paths_gone", dead

    for kept in (
        "RIMMANDRAKE_FIX_MIXED_LIVE_AND_GONE",
        "RIMMANDRAKE_AUDIT_LIVE_SUBDIR",
        "RIMMANDRAKE_NO_PATHS_MENTIONED",
        "RIMMANDRAKE_BUILD_NEW_DECLARED_FILE",
        "RIMMANDRAKE_BUILD_BULLET_NEW_DECLARED_FILE",
        "RIMMANDRAKE_BUILD_TEST_F_DELIVERABLE",
        "RIMMANDRAKE_GLOB_PATH_TOKEN",
        "RIMMANDRAKE_TEMPLATE_PATH_TOKEN",
        "RIMMANDRAKE_RANGE_PATH_TOKEN",
        "RIMMANDRAKE_REFS_BACKTICK_TOPLEVEL_LIVE",
        "RIMMANDRAKE_PROSE_BODY_LIVE_KEEPS",
    ):
        assert kept not in dead, f"{kept} should have been left alone, got {dead.get(kept)}"


def t_holding_outcome_check_proves_dead_failing_or_unmeasured_kept():
    tree = {
        "design/specs/2026-12-01-stages-are-report-cards/boundary.md",
        "src/RimMandrake/rimflow/live_tool.py",
    }
    contents = {
        "design/specs/2026-12-01-stages-are-report-cards/boundary.md": "# Boundary\n- **done-promise.** covered.\n",
        "src/RimMandrake/rimflow/live_tool.py": "def live():\n    return 'READY'\n",
    }
    events = [
        _file_ev("RIMMANDRAKE_OUTCOME_PATH_HAS_HOLDS",
                 "Add READY marker to src/RimMandrake/rimflow/live_tool.py",
                 effect="path-has:src/RimMandrake/rimflow/live_tool.py::READY"),
        _file_ev("RIMMANDRAKE_OUTCOME_PATH_LACKS_HOLDS",
                 "Remove PLANNED marker from design/specs/2026-12-01-stages-are-report-cards/boundary.md",
                 effect="path-lacks:design/specs/2026-12-01-stages-are-report-cards/boundary.md::(PLANNED: X)"),
        _file_ev("RIMMANDRAKE_OUTCOME_PATH_HAS_FAILS",
                 "Add MISSING_TOKEN to src/RimMandrake/rimflow/live_tool.py",
                 effect="path-has:src/RimMandrake/rimflow/live_tool.py::MISSING_TOKEN"),
        _file_ev("RIMMANDRAKE_OUTCOME_PATH_LACKS_MISSING_FILE",
                 "Ensure missing file lacks token in src/RimMandrake/rimflow/live_tool.py",
                 effect="path-lacks:src/RimMandrake/rimflow/absent.py::OLD"),
        _file_ev("RIMMANDRAKE_OUTCOME_CMD_HOLDS",
                 "Verify live_tool in src/RimMandrake/rimflow/live_tool.py",
                 effect="cmd:python3 fake_check.py --pass"),
        _file_ev("RIMMANDRAKE_OUTCOME_CMD_FAILS",
                 "Verify live_tool in src/RimMandrake/rimflow/live_tool.py",
                 effect="cmd:python3 fake_check.py --fail"),
        _file_ev("RIMMANDRAKE_OUTCOME_CMD_UNMEASURED",
                 "Verify live_tool in src/RimMandrake/rimflow/live_tool.py",
                 effect="cmd:python3 fake_check.py --error"),
        _file_ev("RIMMANDRAKE_OUTCOME_CMD_VACUOUS",
                 "Vacuous check on src/RimMandrake/rimflow/live_tool.py",
                 effect="cmd:true"),
        _file_ev("RIMMANDRAKE_OUTCOME_UNREADABLE",
                 "Malformed check on src/RimMandrake/rimflow/live_tool.py",
                 effect="not-a-valid-check"),
    ]

    def fake_cmd(effect):
        if "--pass" in effect or effect.strip() == "cmd:true":
            return ("holds", "PASS 1/1")
        if "--fail" in effect:
            return ("fails", "FAIL 0/1")
        return ("unmeasured", "exit 2")

    res = D.analyze(
        events,
        tree,
        held_mods=set(),
        mod_folders=set(),
        tree_contents=contents,
        run_cmd=fake_cmd,
    )
    dead = _dead_map(res)

    for expected in (
        "RIMMANDRAKE_OUTCOME_PATH_HAS_HOLDS",
        "RIMMANDRAKE_OUTCOME_PATH_LACKS_HOLDS",
        "RIMMANDRAKE_OUTCOME_CMD_HOLDS",
    ):
        assert expected in dead, f"{expected} should be proved dead: {dead}"
        assert dead[expected]["proof_kind"] == "outcome_holds", dead[expected]

    for kept in (
        "RIMMANDRAKE_OUTCOME_PATH_HAS_FAILS",
        "RIMMANDRAKE_OUTCOME_PATH_LACKS_MISSING_FILE",
        "RIMMANDRAKE_OUTCOME_CMD_FAILS",
        "RIMMANDRAKE_OUTCOME_CMD_UNMEASURED",
        "RIMMANDRAKE_OUTCOME_CMD_VACUOUS",
        "RIMMANDRAKE_OUTCOME_UNREADABLE",
    ):
        assert kept not in dead, f"{kept} should have been left alone: {dead.get(kept)}"


def t_blocked_on_dropped_item_proves_dead_released_kept():
    tree = {"src/RimMandrake/rimflow/live_tool.py"}
    events = [
        # Blocker dropped WITHOUT release_dependents -> dependent is PROVEN DEAD
        _file_ev("RIMMANDRAKE_BLOCKER_DROPPED", "Base work"),
        _drop_ev("RIMMANDRAKE_BLOCKER_DROPPED", "no longer wanted", release_dependents=False),
        _file_ev("RIMMANDRAKE_WAITING_ON_DROPPED", "Follow-up on src/RimMandrake/rimflow/live_tool.py"),
        _block_ev("RIMMANDRAKE_WAITING_ON_DROPPED", "needs base", on="RIMMANDRAKE_BLOCKER_DROPPED"),

        # Blocker in `also_on` dropped WITHOUT release_dependents -> PROVEN DEAD
        _file_ev("RIMMANDRAKE_BLOCKER_OPEN", "Still open"),
        _file_ev("RIMMANDRAKE_WAITING_ON_ALSO_DROPPED", "Follow-up two on src/RimMandrake/rimflow/live_tool.py"),
        _block_ev("RIMMANDRAKE_WAITING_ON_ALSO_DROPPED", "needs both",
                  on="RIMMANDRAKE_BLOCKER_OPEN", also_on=["RIMMANDRAKE_BLOCKER_DROPPED"]),

        # Blocker superseded -> successor dropped WITHOUT release_dependents -> PROVEN DEAD
        _file_ev("RIMMANDRAKE_BLOCKER_SUPERSEDED", "Old base"),
        _file_ev("RIMMANDRAKE_BLOCKER_SUCCESSOR_DROPPED", "New base"),
        _supersede_ev("RIMMANDRAKE_BLOCKER_SUPERSEDED", "RIMMANDRAKE_BLOCKER_SUCCESSOR_DROPPED"),
        _drop_ev("RIMMANDRAKE_BLOCKER_SUCCESSOR_DROPPED", "scrapped", release_dependents=False),
        _file_ev("RIMMANDRAKE_WAITING_ON_CHAIN_DROPPED", "Follow-up chain on src/RimMandrake/rimflow/live_tool.py"),
        _block_ev("RIMMANDRAKE_WAITING_ON_CHAIN_DROPPED", "needs old base", on="RIMMANDRAKE_BLOCKER_SUPERSEDED"),

        # Blocker dropped WITH release_dependents -> block lifted, dependent MAY RUN -> KEPT
        _file_ev("RIMMANDRAKE_BLOCKER_RELEASED", "Optional work"),
        _drop_ev("RIMMANDRAKE_BLOCKER_RELEASED", "not needed", release_dependents=True),
        _file_ev("RIMMANDRAKE_WAITING_ON_RELEASED", "Independent work on src/RimMandrake/rimflow/live_tool.py"),
        _block_ev("RIMMANDRAKE_WAITING_ON_RELEASED", "waited on optional", on="RIMMANDRAKE_BLOCKER_RELEASED"),

        # Blocked then unblocked before blocker dropped -> KEPT
        _file_ev("RIMMANDRAKE_UNBLOCKED_ITEM", "Cleared block on src/RimMandrake/rimflow/live_tool.py"),
        _block_ev("RIMMANDRAKE_UNBLOCKED_ITEM", "temporarily blocked", on="RIMMANDRAKE_BLOCKER_DROPPED"),
        _unblock_ev("RIMMANDRAKE_UNBLOCKED_ITEM"),

        # Blocked on open, done, unfiled, or non-item (owner/time) -> KEPT
        _file_ev("RIMMANDRAKE_BLOCKER_DONE", "Finished base"),
        _close_ev("RIMMANDRAKE_BLOCKER_DONE"),
        _file_ev("RIMMANDRAKE_WAITING_ON_OPEN", "Waits on open"),
        _block_ev("RIMMANDRAKE_WAITING_ON_OPEN", "open", on="RIMMANDRAKE_BLOCKER_OPEN"),
        _file_ev("RIMMANDRAKE_WAITING_ON_DONE", "Waits on done"),
        _block_ev("RIMMANDRAKE_WAITING_ON_DONE", "done", on="RIMMANDRAKE_BLOCKER_DONE"),
        _file_ev("RIMMANDRAKE_WAITING_ON_UNFILED", "Waits on unfiled"),
        _block_ev("RIMMANDRAKE_WAITING_ON_UNFILED", "missing", on="RIMMANDRAKE_NEVER_FILED_ITEM"),
        _file_ev("RIMMANDRAKE_OWNER_BLOCKED", "Owner decides"),
        _block_ev("RIMMANDRAKE_OWNER_BLOCKED", "waiting on owner", kind="owner"),
        _file_ev("RIMMANDRAKE_TIME_BLOCKED", "Wait for date"),
        _block_ev("RIMMANDRAKE_TIME_BLOCKED", "until next week", kind="time", lift_at="2026-12-10T00:00:00Z"),
        # Supersession cycle -> does not loop and leaves ticket alone -> KEPT
        _file_ev("RIMMANDRAKE_CYCLE_A", "Cycle A"),
        _file_ev("RIMMANDRAKE_CYCLE_B", "Cycle B"),
        _supersede_ev("RIMMANDRAKE_CYCLE_A", "RIMMANDRAKE_CYCLE_B"),
        _supersede_ev("RIMMANDRAKE_CYCLE_B", "RIMMANDRAKE_CYCLE_A"),
        _file_ev("RIMMANDRAKE_WAITING_ON_CYCLE", "Waits on cycle on src/RimMandrake/rimflow/live_tool.py"),
        _block_ev("RIMMANDRAKE_WAITING_ON_CYCLE", "cyclic blocker", on="RIMMANDRAKE_CYCLE_A"),
    ]

    res = D.analyze(events, tree, held_mods=set(), mod_folders=set())
    dead = _dead_map(res)

    for expected in (
        "RIMMANDRAKE_WAITING_ON_DROPPED",
        "RIMMANDRAKE_WAITING_ON_ALSO_DROPPED",
        "RIMMANDRAKE_WAITING_ON_CHAIN_DROPPED",
    ):
        assert expected in dead, f"{expected} should be proved dead: {dead}"
        assert dead[expected]["proof_kind"] == "blocked_on_dropped", dead[expected]

    for kept in (
        "RIMMANDRAKE_WAITING_ON_RELEASED",
        "RIMMANDRAKE_UNBLOCKED_ITEM",
        "RIMMANDRAKE_WAITING_ON_OPEN",
        "RIMMANDRAKE_WAITING_ON_DONE",
        "RIMMANDRAKE_WAITING_ON_UNFILED",
        "RIMMANDRAKE_OWNER_BLOCKED",
        "RIMMANDRAKE_TIME_BLOCKED",
        "RIMMANDRAKE_WAITING_ON_CYCLE",
    ):
        assert kept not in dead, f"{kept} should have been left alone: {dead.get(kept)}"


def t_held_mod_and_mod_work_tickets_are_never_named():
    tree = {
        "src/RimMandrake/Pyrelands/About/About.xml",
        "src/RimMandrake/Graffiti/About/About.xml",
        "src/RimMandrake/rimflow/live_tool.py",
        "src/RimMandrake/Biomes.compose.json",
        "design/concepts/CLEANSE_PLAN.md",
    }
    contents = {"src/RimMandrake/rimflow/live_tool.py": "READY\n"}
    events = [
        # Dropped blocker used to give every test ticket a dead proof if it weren't guarded
        _file_ev("RIMMANDRAKE_DEAD_BASE", "Dead base"),
        _drop_ev("RIMMANDRAKE_DEAD_BASE", "dropped"),

        # 1. Held mod by `home: mod:Graffiti` + gone path + holding check + dropped blocker
        _file_ev("RIMMANDRAKE_HELD_BY_HOME", "Fix src/RimMandrake/Graffiti/gone.xml",
                 effect="path-has:src/RimMandrake/rimflow/live_tool.py::READY"),
        _home_ev("RIMMANDRAKE_HELD_BY_HOME", "mod:Graffiti"),
        _block_ev("RIMMANDRAKE_HELD_BY_HOME", "blocked", on="RIMMANDRAKE_DEAD_BASE"),

        # 2. Held mod by `home: fix:Stillsand` + gone path
        _file_ev("RIMMANDRAKE_HELD_BY_FIX_HOME", "Fix src/RimMandrake/Utils/gone_helper.py"),
        _home_ev("RIMMANDRAKE_HELD_BY_FIX_HOME", "fix:Stillsand"),

        # 3. Held mod by ID/title word (home is `game:biome-cast`, not `mod:`) + gone path
        _file_ev("GELATINOUSSLIME_TITAN_CHUNK_BOMB_1",
                 "Slime giant spec design/RimMandrake/RM_titanoslime_spec.md"),
        _home_ev("GELATINOUSSLIME_TITAN_CHUNK_BOMB_1", "game:biome-cast"),

        # 4. Held mod by repo path touching held mod folder + outside gone path
        _file_ev("RIMMANDRAKE_TOUCHES_HELD_MOD_PATH",
                 "Sync src/RimMandrake/Graffiti/gone_def.xml and src/RimMandrake/Utils/gone_sync.py"),

        # 4b. Held mod by repo path in prose even when `home` is a non-mod home (`game:canonical-save`)
        _file_ev("RIMMANDRAKE_NONMOD_HOME_HELD_PROSE_PATH",
                 "Retire old tombstone once canonical save clears"),
        _home_ev("RIMMANDRAKE_NONMOD_HOME_HELD_PROSE_PATH", "game:canonical-save"),

        # 4c. Held mod by repo path in `target` (no `home`, mod not in id/title/prose)
        _file_ev("RIMMANDRAKE_HELD_MOD_TARGET_PATH",
                 "Retire old target file",
                 target="src/RimMandrake/Graffiti/Defs/gone_target.xml"),

        # 5. Unheld mod work (`home: mod:Pyrelands`) -> NOT a list ticket -> NEVER named
        _file_ev("RIMMANDRAKE_UNHELD_MOD_HOME", "Fix src/RimMandrake/Pyrelands/gone.xml"),
        _home_ev("RIMMANDRAKE_UNHELD_MOD_HOME", "mod:Pyrelands"),

        # 6. Unheld mod work by all paths inside mod folder -> NOT a list ticket -> NEVER named
        _file_ev("RIMMANDRAKE_UNHELD_MOD_PATHS", "Fix src/RimMandrake/Pyrelands/Defs/gone.xml"),

        # 7. Closed ticket (`done`, `dropped`, `superseded`) -> NOT open -> NEVER named
        _file_ev("RIMMANDRAKE_ALREADY_DONE", "Fix src/RimMandrake/Utils/gone.py"),
        _close_ev("RIMMANDRAKE_ALREADY_DONE"),

        # 8. Unreadable prose -> NEVER named, recorded under `unreadable`
        _file_ev("RIMMANDRAKE_UNREADABLE_PROSE", "Fix src/RimMandrake/Utils/gone.py"),

        # 8b. Unreadable home -> NEVER named, recorded under `unreadable`
        _file_ev("RIMMANDRAKE_UNREADABLE_HOME", "Fix src/RimMandrake/Utils/gone.py"),
        _home_ev("RIMMANDRAKE_UNREADABLE_HOME", "malformed_no_colon"),

        # 9. Control: ordinary open list ticket with gone path -> PROVEN DEAD
        _file_ev("RIMMANDRAKE_ORDINARY_DEAD_LIST_TICKET", "Fix src/RimMandrake/Utils/retired_list_file.py"),

        # 10. Loose top-level file under design/concepts/ is NOT a mod folder -> list ticket still checked
        _file_ev("RIMMANDRAKE_LOOSE_CONCEPTS_DOC_TICKET",
                 "Check design/concepts/CLEANSE_PLAN.md",
                 effect="path-has:src/RimMandrake/rimflow/live_tool.py::READY"),
    ]
    prose = {
        "RIMMANDRAKE_UNREADABLE_PROSE": (None, "permission denied reading prose"),
        "RIMMANDRAKE_NONMOD_HOME_HELD_PROSE_PATH": (
            "Touches src/RimMandrake/Graffiti/Defs/gone_tombstone.xml\n",
            None,
        ),
    }

    # Loose top-level files under src/<Tier>/ or design/concepts/ must not be derived as mod folders
    derived_mods = D.derive_mod_folders(tree, {"Graffiti", "Stillsand", "GelatinousSlime"})
    assert "Biomes.compose.json" not in derived_mods, derived_mods
    assert "CLEANSE_PLAN.md" not in derived_mods, derived_mods

    res = D.analyze(
        events,
        tree,
        held_mods={"Graffiti", "Stillsand", "GelatinousSlime"},
        prose_by_id=prose,
        tree_contents=contents,
    )
    dead = _dead_map(res)

    assert set(dead) == {
        "RIMMANDRAKE_ORDINARY_DEAD_LIST_TICKET",
        "RIMMANDRAKE_LOOSE_CONCEPTS_DOC_TICKET",
    }, dead
    assert any(iid == "RIMMANDRAKE_UNREADABLE_PROSE" for iid, _ in res["unreadable"]), res["unreadable"]
    assert any(iid == "RIMMANDRAKE_UNREADABLE_HOME" for iid, _ in res["unreadable"]), res["unreadable"]
    assert res["skipped_held"] >= 6, res


def _init_fixture_repo(root, *, files, ledger_events, holds_doc, items=None):
    os.makedirs(os.path.join(root, "infrastructure", "state", "ledger", "events"), exist_ok=True)
    os.makedirs(os.path.join(root, "infrastructure", "state", "items"), exist_ok=True)
    os.makedirs(os.path.join(root, "src", "RimMandrake", "rimflow"), exist_ok=True)
    for rel, body in files.items():
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(body)
    if holds_doc is not None:
        hpath = os.path.join(root, "src", "RimMandrake", "rimflow", "mod_owner_hold.json")
        with open(hpath, "w", encoding="utf-8") as f:
            if isinstance(holds_doc, str):
                f.write(holds_doc)
            else:
                json.dump(holds_doc, f)
    lpath = os.path.join(root, "infrastructure", "state", "ledger", "events", "BENCH.jsonl")
    with open(lpath, "w", encoding="utf-8") as f:
        for ev in ledger_events:
            f.write(json.dumps(ev) + "\n")
    for iid, body in (items or {}).items():
        with open(os.path.join(root, "infrastructure", "state", "items", iid + ".md"), "w", encoding="utf-8") as f:
            f.write(body)

    def git(*args):
        r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True,
                           timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, f"git {args} failed: {r.stderr}"

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")
    git("add", "-A")
    git("commit", "-q", "-m", "fixture")
    git("update-ref", "refs/remotes/origin/main", "HEAD")


def _tree_snapshot(root):
    snap = {}
    for dp, dns, fns in os.walk(root):
        if ".git" in dns:
            dns.remove(".git")
        for fn in fns:
            p = os.path.join(dp, fn)
            with open(p, "rb") as f:
                snap[os.path.relpath(p, root)] = f.read()
    return snap


def t_plan_and_apply_modes_print_and_change_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        events = [
            _file_ev("RIMMANDRAKE_CLI_DEAD_PATH", "Fix src/RimMandrake/Utils/gone_cli_file.py"),
            _file_ev("RIMMANDRAKE_CLI_DEAD_CHECK", "Remove OLD from src/RimMandrake/rimflow/keep.py",
                     effect="path-lacks:src/RimMandrake/rimflow/keep.py::OLD"),
            _file_ev("RIMMANDRAKE_CLI_LIVE_TICKET", "Edit src/RimMandrake/rimflow/keep.py"),
            _file_ev("RIMMANDRAKE_CLI_HELD_MOD", "Fix src/RimMandrake/Graffiti/gone.xml"),
            _home_ev("RIMMANDRAKE_CLI_HELD_MOD", "mod:Graffiti"),
            _file_ev("RIMMANDRAKE_CLI_TOUCHES_HELD_MOD",
                     "Sync src/RimMandrake/Graffiti/gone_def.xml and src/RimMandrake/Utils/gone_cli_sync.py"),
        ]
        _init_fixture_repo(
            tmp,
            files={
                "src/RimMandrake/rimflow/keep.py": "CLEAN = True\n",
                "src/RimMandrake/Pyrelands/About/About.xml": "<ModMetaData/>",
            },
            ledger_events=events,
            holds_doc={"holds": [{"mod": "Graffiti", "date": "2026-11-18", "said": "hold"}]},
        )
        before = _tree_snapshot(tmp)
        cli_env = dict(os.environ, RM_OWNER_HOLD_FILE=os.path.join(tmp, "src", "RimMandrake", "rimflow", "mod_owner_hold.json"))

        r_plan = subprocess.run(
            [sys.executable, os.path.join(HERE, "dead_ticket_drop.py"), "plan", "--repo", tmp],
            capture_output=True, text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL, env=cli_env,
        )
        assert r_plan.returncode == 0, f"plan failed: {r_plan.stdout}\n{r_plan.stderr}"
        plan_lines = [ln for ln in r_plan.stdout.splitlines() if ln.strip() and not ln.startswith("#")]
        assert len(plan_lines) == 2, plan_lines
        by_id = dict(ln.split("\t", 1) for ln in plan_lines)
        assert set(by_id) == {"RIMMANDRAKE_CLI_DEAD_CHECK", "RIMMANDRAKE_CLI_DEAD_PATH"}, by_id
        assert "outcome check holds" in by_id["RIMMANDRAKE_CLI_DEAD_CHECK"]
        assert "src/RimMandrake/Utils/gone_cli_file.py" in by_id["RIMMANDRAKE_CLI_DEAD_PATH"]

        r_apply = subprocess.run(
            [sys.executable, os.path.join(HERE, "dead_ticket_drop.py"), "apply", "--repo", tmp],
            capture_output=True, text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL, env=cli_env,
        )
        assert r_apply.returncode == 0, f"apply failed: {r_apply.stdout}\n{r_apply.stderr}"
        apply_lines = [ln for ln in r_apply.stdout.splitlines() if ln.strip() and not ln.startswith("#")]
        assert len(apply_lines) == 2, apply_lines
        for ln in apply_lines:
            toks = shlex.split(ln)
            assert toks[:2] == ["rimflow", "drop"], toks
            assert toks[2] in by_id, toks
            assert toks[3] == "--reason" and toks[4] == by_id[toks[2]], toks

        after = _tree_snapshot(tmp)
        assert before == after, "plan/apply mutated files in the repo!"

    # Zero proven-dead tickets prints explicit zero-count line (never silent)
    empty_res = D.analyze(
        [_file_ev("RIMMANDRAKE_ALIVE", "Edit src/RimMandrake/rimflow/keep.py")],
        {"src/RimMandrake/rimflow/keep.py"},
        held_mods=set(),
        mod_folders=set(),
    )
    assert "0 provably dead" in D.format_plan(empty_res)
    assert "0 provably dead" in D.format_apply(empty_res)


def t_unreadable_inputs_report_unmeasured_never_empty():
    # 1. Missing / broken git ref -> exit 2, UNMEASURED on stderr, empty stdout
    with tempfile.TemporaryDirectory() as tmp:
        _init_fixture_repo(
            tmp,
            files={"src/RimMandrake/Pyrelands/About/About.xml": "<ModMetaData/>"},
            ledger_events=[_file_ev("RIMMANDRAKE_ONE", "Task")],
            holds_doc={"holds": []},
        )
        r_ref = subprocess.run(
            [sys.executable, os.path.join(HERE, "dead_ticket_drop.py"), "plan", "--repo", tmp, "--ref", "refs/heads/no_such_ref"],
            capture_output=True, text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL,
        )
        assert r_ref.returncode == 2, f"expected rc 2 on bad ref, got {r_ref.returncode}: {r_ref.stdout} {r_ref.stderr}"
        assert "UNMEASURED" in r_ref.stderr, r_ref.stderr
        assert r_ref.stdout.strip() == "", f"expected empty stdout on UNMEASURED, got {r_ref.stdout!r}"

    # 2. Unreadable control store (owner holds live in control store) -> exit 2, UNMEASURED on stderr, empty stdout
    with tempfile.TemporaryDirectory() as tmp:
        _init_fixture_repo(
            tmp,
            files={"src/RimMandrake/Pyrelands/About/About.xml": "<ModMetaData/>"},
            ledger_events=[_file_ev("RIMMANDRAKE_ONE", "Task")],
            holds_doc={"holds": []},
        )
        r_hold = subprocess.run(
            [sys.executable, os.path.join(HERE, "dead_ticket_drop.py"), "plan", "--repo", tmp],
            capture_output=True, text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL,
            env=dict(os.environ, RM_CONTROL_DB=os.path.join(tmp, "missing.db")),
        )
        assert r_hold.returncode == 2, f"expected rc 2 on unreadable store, got {r_hold.returncode}: {r_hold.stdout} {r_hold.stderr}"
        assert "UNMEASURED" in r_hold.stderr, r_hold.stderr
        assert r_hold.stdout.strip() == "", f"expected empty stdout on UNMEASURED, got {r_hold.stdout!r}"

    # 3. Missing ledger directory -> exit 2, UNMEASURED on stderr, empty stdout
    with tempfile.TemporaryDirectory() as tmp:
        _init_fixture_repo(
            tmp,
            files={"src/RimMandrake/Pyrelands/About/About.xml": "<ModMetaData/>"},
            ledger_events=[],
            holds_doc={"holds": []},
        )
        os.remove(os.path.join(tmp, "infrastructure", "state", "ledger", "events", "BENCH.jsonl"))
        r_led = subprocess.run(
            [sys.executable, os.path.join(HERE, "dead_ticket_drop.py"), "plan", "--repo", tmp],
            capture_output=True, text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL,
        )
        assert r_led.returncode == 2, f"expected rc 2 on missing ledger, got {r_led.returncode}: {r_led.stdout} {r_led.stderr}"
        assert "UNMEASURED" in r_led.stderr, r_led.stderr
        assert r_led.stdout.strip() == "", f"expected empty stdout on UNMEASURED, got {r_led.stdout!r}"

    # 4. Tree with no mod folders -> exit 2, UNMEASURED on stderr, empty stdout
    with tempfile.TemporaryDirectory() as tmp:
        _init_fixture_repo(
            tmp,
            files={"src/RimMandrake/rimflow/keep.py": "OK = True\n"},
            ledger_events=[_file_ev("RIMMANDRAKE_ONE", "Task")],
            holds_doc={"holds": []},
        )
        r_mods = subprocess.run(
            [sys.executable, os.path.join(HERE, "dead_ticket_drop.py"), "plan", "--repo", tmp],
            capture_output=True, text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL,
        )
        assert r_mods.returncode == 2, f"expected rc 2 on missing mod folders, got {r_mods.returncode}: {r_mods.stdout} {r_mods.stderr}"
        assert "UNMEASURED" in r_mods.stderr, r_mods.stderr
        assert r_mods.stdout.strip() == "", f"expected empty stdout on UNMEASURED, got {r_mods.stdout!r}"


def t_planted_faults_turn_checks_red():
    mutants = [
        (
            "live-path-counted-as-gone",
            "_path_is_live",
            "return norm in tree_files or norm in tree_dirs",
            "return False",
            t_every_named_path_gone_proves_dead_live_path_kept,
        ),
        (
            "held-mod-ticket-named",
            "_held_mod_reason",
            "if not held_mods:",
            "if True:",
            t_held_mod_and_mod_work_tickets_are_never_named,
        ),
        (
            "released-drop-counted-as-dead",
            "_blocked_on_dropped_proof",
            "if blocker.state == \"dropped\" and not getattr(blocker, \"released_dependents\", False):",
            "if blocker.state == \"dropped\":",
            t_blocked_on_dropped_item_proves_dead_released_kept,
        ),
    ]
    for label, fn_name, original, replacement, test_fn in mutants:
        test_fn()  # must pass on the real code before mutating
        fn = getattr(D, fn_name)
        src = inspect.getsource(fn)
        assert src.count(original) == 1, f"mutation seam {label!r} not uniquely found in {fn_name}"
        ns = {}
        exec(compile(src.replace(original, replacement, 1), f"<mutant {label}>", "exec"), vars(D), ns)
        failed = False
        with patch.object(D, fn_name, ns[fn_name]):
            try:
                test_fn()
            except AssertionError:
                failed = True
        assert failed, f"planted fault {label!r} was NOT caught (test stayed green!)"


def main():
    tests = [
        t_every_named_path_gone_proves_dead_live_path_kept,
        t_holding_outcome_check_proves_dead_failing_or_unmeasured_kept,
        t_blocked_on_dropped_item_proves_dead_released_kept,
        t_held_mod_and_mod_work_tickets_are_never_named,
        t_plan_and_apply_modes_print_and_change_nothing,
        t_unreadable_inputs_report_unmeasured_never_empty,
        t_planted_faults_turn_checks_red,
    ]
    failures = 0
    for fn in tests:
        try:
            fn()
            print("PASS %s" % fn.__name__)
        except Exception:
            failures += 1
            print("FAIL %s" % fn.__name__)
            traceback.print_exc()
    print("%d/%d passed" % (len(tests) - failures, len(tests)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
