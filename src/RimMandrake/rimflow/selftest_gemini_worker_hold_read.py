#!/usr/bin/env python3
"""Selftests for Work Desktop Gemini worker control replica reads and advancing-mod gating.

Promise covered (design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md):
  - control_replica_reads_holds_and_advancing_and_fails_closed
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)

import gemini_worker as GW


NOW = 1796234400.0  # 2026-12-02 10:00 PST


def _act(rev, kind, scope, before, after, why="fixture"):
    return {
        "id": "ct_%06d" % rev,
        "rev": rev,
        "ts": NOW + rev,
        "at": "2026-12-02T18:00:%02dZ" % rev,
        "at_pacific": "2026-12-02 10:00:%02d AM PST" % rev,
        "who": "BENCH@Archmagi",
        "kind": kind,
        "scope": scope,
        "before": json.dumps(before, sort_keys=True),
        "after": json.dumps(after, sort_keys=True),
        "why": why,
        "owner_said": None,
        "per_ruling": None,
        "by_card": None,
        "undoes": None,
        "idem": None,
    }


def _migrated_hold(mod):
    """The switch row that the settings import of act 1 writes for a migrated hold (control_settings._import_owner_in_txn),
    and so the before of an act that lifts it."""
    return {"scope": "mod:" + mod, "layer": "owner", "why": "his hold (migrated): biome hold", "said": "biome hold",
            "date": "2026-11-16", "until": None, "act": "ct_000001", "at_pacific": "2026-12-02 10:00:01 AM PST",
            "who": "BENCH@Archmagi", "extra": None}


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _make_repo(tmp_dir, acts):
    repo = Path(tmp_dir) / "repo"
    (repo / "infrastructure" / "agents" / "gemini_worker" / "jobs").mkdir(parents=True)
    (repo / "infrastructure" / "state" / "gemini_worker").mkdir(parents=True)
    (repo / "infrastructure" / "state" / "control").mkdir(parents=True)
    (repo / "infrastructure" / "state" / "items").mkdir(parents=True)
    (repo / "src" / "RimMandrake" / "rimflow").mkdir(parents=True)
    (repo / "src" / "RimMandrake" / "Ignition").mkdir(parents=True)
    (repo / "src" / "RimMandrake" / "Pyrelands").mkdir(parents=True)
    (repo / "src" / "RimMandrake" / "FeverWood").mkdir(parents=True)
    (repo / "src" / "RimMandrake" / "Stillsand").mkdir(parents=True)

    (repo / GW.HANDS_OFF_REL).write_text("# none\n", encoding="utf-8")
    (repo / GW.LOG_REL).write_text("# Log\n", encoding="utf-8")
    # Real repo stub (no "holds" list): forces replica restore from acts.jsonl.
    (repo / GW.HELD_MODS_REL).write_text(json.dumps({"moved": "control.db"}) + "\n", encoding="utf-8")
    (repo / GW.ACTS_REL).write_text(
        "".join(json.dumps(a, sort_keys=True) + "\n" for a in acts),
        encoding="utf-8",
    )

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture")
    _git(repo, "config", "user.email", "fixture@example.invalid")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "fixture base")
    return repo


def _file_ev(tid, title, effect="cmd:true", provider="gemini", idx=1):
    return {
        "event": "file",
        "id": tid,
        "title": title,
        "kind": "fix",
        "needs": "offline",
        "for": "BENCH",
        "seat": "OWNER",
        "provider": provider,
        "effect": effect,
        "ts": "2026-12-02T17:00:%02dZ" % idx,
    }


def _home_ev(tid, home_str, group="mod", idx=10):
    return {
        "event": "home",
        "id": tid,
        "seat": "BENCH",
        "home": home_str,
        "group": group,
        "flag": "active",
        "ts": "2026-12-02T17:00:%02dZ" % idx,
    }


def t_control_replica_reads_holds_and_advancing_and_fails_closed():
    with tempfile.TemporaryDirectory(prefix="gw_hold_read_") as td:
        state = Path(td) / "state"
        state.mkdir()

        # 1. Pre-noon acts: 2 owner-held mods + advancing list of 2 mods.
        acts_pre = [
            _act(1, "import", "settings:holds-and-pauses", {}, {
                "owner_holds.mods": [
                    {"mod": "Stillsand", "date": "2026-11-16", "said": "biome hold"},
                    {"mod": "FeverWood", "date": "2026-11-16", "said": "biome hold"},
                ],
                "host_work_switch.switches": [],
            }),
            _act(2, "import", "settings:mod-pipeline-steering", {}, {
                "mod_pipeline.advancing": ["Pyrelands", "FlowWorks"],
            }),
        ]
        repo = _make_repo(td, acts_pre)
        head1 = _git(repo, "rev-parse", "HEAD")

        cs1 = GW.read_control_state(
            repo=str(repo),
            state_dir=str(state),
            held_mods_path=str(repo / GW.HELD_MODS_REL), now=NOW, use_door=False,
        )
        assert cs1["held_mods"] == ["FeverWood", "Stillsand"], cs1
        assert cs1["advancing_mods"] == ["Pyrelands", "FlowWorks"], cs1
        assert cs1["commit"] == head1, cs1
        replica1 = Path(cs1["replica"])
        assert replica1.is_file(), replica1
        assert replica1.resolve().is_relative_to(state.resolve()), replica1
        assert not replica1.resolve().is_relative_to(repo.resolve()), replica1

        # The restore rebuilt the switches table: the replica holds each migrated hold as the store wrote it.
        import control as C
        from contextlib import closing
        with closing(C.connect(replica1)) as conn:
            rows = {r["scope"]: dict(r) for r in conn.execute("SELECT * FROM switches WHERE layer='owner'")}
        assert rows == {"mod:" + m: _migrated_hold(m) for m in ("FeverWood", "Stillsand")}, rows

        # 2. Noon enactment: owner holds lifted via `lift` acts, advancing set to ["Ignition"].
        acts_noon = list(acts_pre) + [
            _act(3, "lift", "mod:Stillsand", _migrated_hold("Stillsand"),
                 {"lifted": ["Stillsand", "2026-11-16", "biome hold"]}, "noon lift"),
            _act(4, "lift", "mod:FeverWood", _migrated_hold("FeverWood"),
                 {"lifted": ["FeverWood", "2026-11-16", "biome hold"]}, "noon lift"),
            _act(5, "set", "settings", {"mod_pipeline.advancing": ["Pyrelands", "FlowWorks"]},
                 {"mod_pipeline.advancing": ["Ignition"]}, "noon only Ignition advances"),
        ]
        (repo / GW.ACTS_REL).write_text(
            "".join(json.dumps(a, sort_keys=True) + "\n" for a in acts_noon),
            encoding="utf-8",
        )
        _git(repo, "add", GW.ACTS_REL)
        _git(repo, "commit", "-m", "noon acts")
        head2 = _git(repo, "rev-parse", "HEAD")
        assert head2 != head1

        cs2 = GW.read_control_state(
            repo=str(repo),
            state_dir=str(state),
            held_mods_path=str(repo / GW.HELD_MODS_REL), now=NOW, use_door=False,
        )
        assert cs2["held_mods"] == [], cs2
        assert cs2["advancing_mods"] == ["Ignition"], cs2
        assert cs2["commit"] == head2, cs2
        assert not replica1.exists(), "stale replica for older commit should be cleaned up"

        # 3. Advancing-list enforcement on marked tickets and whole jobs.
        modset = {"Ignition", "Pyrelands", "FeverWood", "Stillsand"}
        events = [
            _file_ev("T_PYRE_HOME", "Fix ashwallow", idx=1),
            _home_ev("T_PYRE_HOME", "mod:Pyrelands", "mod", idx=11),
            _file_ev("T_FEVER_PATH", "Fix src/RimMandrake/FeverWood/Foo.cs", idx=2),
            _file_ev("T_STILL_TITLE", "Stillsand: fix drazzik offset", idx=3),
            _file_ev("T_GAME_HOME", "Fix src/RimMandrake/FeverWood/Foo.cs", idx=6),
            _home_ev("T_GAME_HOME", "game:ArchBig", "game", idx=16),
            _file_ev("T_IGNITION_OK", "Fix ignition boot", idx=4),
            _home_ev("T_IGNITION_OK", "mod:Ignition", "mod", idx=14),
            _file_ev("T_PIPE_OK", "Fix src/RimMandrake/rimflow/foo.py mentioning Pyrelands", idx=5),
            _home_ev("T_PIPE_OK", "pipeline:rimflow", "pipeline", idx=15),
        ]
        sel = GW.select_marked_tickets(
            events, [],
            held_mods=cs2["held_mods"],
            advancing_mods=cs2["advancing_mods"],
            modset=modset,
            now=NOW,
        )
        elig_ids = [it.id for it in sel["eligible"]]
        hb_map = {it.id: why for it, why in sel["hand_backs"]}
        assert elig_ids == ["T_IGNITION_OK", "T_PIPE_OK"], (elig_ids, hb_map)
        assert "Pyrelands" in hb_map.get("T_PYRE_HOME", "") and "advancing" in hb_map.get("T_PYRE_HOME", ""), hb_map
        assert "FeverWood" in hb_map.get("T_FEVER_PATH", "") and "advancing" in hb_map.get("T_FEVER_PATH", ""), hb_map
        assert "Stillsand" in hb_map.get("T_STILL_TITLE", "") and "advancing" in hb_map.get("T_STILL_TITLE", ""), hb_map

        wj_bad = GW.whole_job_refusal_reason(
            "fix_fever", "FEVER_FIX", "Edit src/RimMandrake/FeverWood/Foo.cs",
            held_mods=[], advancing_mods=["Ignition"], modset=modset,
        )
        assert wj_bad and "FeverWood" in wj_bad and "advancing" in wj_bad, wj_bad
        wj_ok = GW.whole_job_refusal_reason(
            "fix_ignition", "IGNITION_FIX", "Edit src/RimMandrake/Ignition/Bar.cs",
            held_mods=[], advancing_mods=["Ignition"], modset=modset,
        )
        assert wj_ok is None, wj_ok

        assert "FeverWood" in hb_map.get("T_GAME_HOME", ""), hb_map

        # Missing or invalid control must stop a real pickup even with a marked mod ticket.
        def no_pickup(reason, now=NOW):
            attempts = []
            candidate = [ev for ev in events if ev["id"] == "T_IGNITION_OK"]
            with patch.object(GW, "ensure_slot_checkout", return_value=str(repo)) as checkout:
                result = GW.run_slots_pass(
                    repo=str(repo), state_dir=str(state), slots=1, now_fn=lambda: now,
                    signin_check=lambda: (True, "ok"), syncer=lambda: (True, "SYNCED"),
                    events_reader=lambda: candidate, door_cmd=["/nonexistent/fixture-door"],
                    slot_publisher=lambda *a: (False, "fixture refuses claims", None),
                    resetter=lambda: None, session_runner=lambda *a, **k: attempts.append(a),
                )
            assert not checkout.called, ("attempted pickup", reason, result)
            assert result["action"] == "control_unreadable" and reason in result["message"], result
            assert not attempts and not (repo / GW.CLAIMS_REL).exists(), attempts

        no_pickup("git replay is stale", now=NOW + 1800)
        with C.txn(cs2["replica"]) as conn:
            conn.execute("UPDATE settings SET value='null' WHERE name='mod_pipeline.advancing'")
        no_pickup("mod_pipeline.advancing")
        with C.txn(cs2["replica"]) as conn:
            conn.execute("UPDATE settings SET value='[\"Ignition\"]' WHERE name='mod_pipeline.advancing'")
        with C.txn(cs2["replica"]) as conn:
            conn.execute("DELETE FROM settings WHERE name='owner_holds.mods'")
        no_pickup("owner_holds.mods")
        (repo / GW.ACTS_REL).unlink()
        no_pickup("missing acts export")

        # 4. Corrupt acts.jsonl fails closed: raises ControlReplicaError and takes nothing, writing one line in STATUS.md.
        (repo / GW.ACTS_REL).write_text("{corrupt json\n", encoding="utf-8")
        _git(repo, "add", GW.ACTS_REL)
        _git(repo, "commit", "-m", "corrupt acts")
        raised = False
        try:
            GW.read_control_state(
                repo=str(repo),
                state_dir=str(state),
                held_mods_path=str(repo / GW.HELD_MODS_REL), now=NOW, use_door=False,
            )
        except GW.ControlReplicaError:
            raised = True
        assert raised, "corrupt acts.jsonl must fail closed with ControlReplicaError"

        session_called = []
        res_slots = GW.run_slots_pass(
            repo=str(repo),
            state_dir=str(state),
            machine="Fixture",
            slots=2,
            door_cmd=["/nonexistent/fixture-door"],
            now_fn=lambda: NOW,
            signin_check=lambda: (True, "ok"),
            syncer=lambda: (True, "SYNCED"),
            events_reader=lambda: events,
            session_runner=lambda *a, **k: session_called.append(1),
            printer=lambda *a, **k: None,
        )
        assert res_slots["action"] == "control_unreadable", res_slots
        assert not session_called
        status_txt = (repo / GW.STATUS_REL).read_text(encoding="utf-8")
        assert "control replica unreadable" in status_txt.lower(), status_txt

        # 5. Failed sync takes nothing and writes one line in STATUS.md.
        res_sync = GW.run_slots_pass(
            repo=str(repo),
            state_dir=str(state),
            machine="Fixture",
            slots=2,
            now_fn=lambda: NOW,
            signin_check=lambda: (True, "ok"),
            syncer=lambda: (False, "network unreachable"),
            events_reader=lambda: events,
            session_runner=lambda *a, **k: session_called.append(1),
            printer=lambda *a, **k: None,
        )
        assert res_sync["action"] == "sync_failed", res_sync
        assert not session_called
        status_sync = (repo / GW.STATUS_REL).read_text(encoding="utf-8")
        assert "sync failed" in status_sync.lower() and "network unreachable" in status_sync, status_sync


def main():
    tests = [
        t_control_replica_reads_holds_and_advancing_and_fails_closed,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as exc:
            failed += 1
            print("FAIL", fn.__name__, "->", repr(exc))
            import traceback
            traceback.print_exc()
    print("%d/%d passed" % (len(tests) - failed, len(tests)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
