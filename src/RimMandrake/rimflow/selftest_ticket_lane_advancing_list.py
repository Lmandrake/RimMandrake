#!/usr/bin/env python3
"""selftest_ticket_lane_advancing_list.py - the ticket lane reads mod_pipeline.advancing and the old key is gone.

Item: RIMMANDRAKE_MERGE_TICKET_LANE_ADVANCING_LIST_INTO_ONE_STORE_KEY.
Page: design/specs/2026-12-02-noon-holds-off/boundary.md, design/specs/2026-11-23-list-dispatch/boundary.md.

    python3 src/RimMandrake/rimflow/selftest_ticket_lane_advancing_list.py    exit 0 on PASS, 1 on FAIL
"""
import contextlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_CONTROL_UNSEEDED"] = "1"
os.environ["RM_CONTROL_SNAPSHOT_NO_AUTO"] = "1"

import control as C  # noqa: E402
import control_settings as S  # noqa: E402
import control_snapshot as SNAP  # noqa: E402
import list_dispatch as LD  # noqa: E402

ROOT = Path(C.REPO)
FIXTURES = ROOT / "src/RimMandrake/rimflow/fixtures/settings/rimflow"
OLD_KEY = "ticket_lane.game_work_pause.advancing_mods"

FAILS = []


def ok(cond, msg):
    print("%s  %s" % ("PASS" if cond else "FAIL", msg))
    if not cond:
        FAILS.append(msg)


def _stage_fixtures(stage):
    dst = stage / "src/RimMandrake/rimflow"
    dst.mkdir(parents=True, exist_ok=True)
    for name in ("list_dispatch.json", "maturation_dispatch.json"):
        shutil.copy2(FIXTURES / name, dst / name)


@contextlib.contextmanager
def _store_env(migrate_mod_pipeline=True, seed_legacy_row=False):
    tmp = Path(tempfile.mkdtemp(prefix="adv_one_key_"))
    try:
        stage = tmp / "stage"
        _stage_fixtures(stage)
        db = tmp / "control.db"
        C.init(db, seed_settings=False)
        env = {"RM_CONTROL_DB": str(db), "RM_CONTROL_UNSEEDED": "1", "RM_CONTROL_SNAPSHOT_NO_AUTO": "1"}
        with patch.dict(os.environ, env, clear=False):
            os.environ.pop("RM_CONTROL_SNAPSHOT", None)
            S.migrate("ticket-lane-steering", root=stage, p=db)
            if migrate_mod_pipeline:
                S.migrate("mod-pipeline-steering", root=stage, p=db)
            if seed_legacy_row:
                # Simulate an upgraded live store that still holds a historical row for the retired key.
                with contextlib.closing(sqlite3.connect(db)) as conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO settings (name, value, rev, act) VALUES (?, ?, 1, 'ct_000001')",
                        (OLD_KEY, json.dumps(["FlowWorks"])),
                    )
                    conn.commit()
            yield tmp, db
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_ticket_lane_reads_mod_pipeline_advancing():
    """Sets mod_pipeline.advancing to a mod absent from the old key and checks that the game work pause excepts it."""
    with _store_env(seed_legacy_row=True) as (_tmp, db):
        S.set_values({"ticket_lane.game_work_pause.on": True}, "test pause on", p=db)
        S.set_values({"mod_pipeline.advancing": ["ExplosiveKnockback"]}, "test advancing list", p=db)
        gp = LD._game_pause_setting()
        ok(gp.get("advancing_mods") == ["ExplosiveKnockback"],
           "ticket lane _game_pause_setting reads mod_pipeline.advancing, ignoring retired row (got %r)" % (gp,))
        ek_work = {"home": None, "mod_work": {"mod": None, "names": ["ExplosiveKnockback"]}}
        fw_work = {"home": None, "mod_work": {"mod": None, "names": ["FlowWorks"]}}
        why_ek, cnl_ek = LD._game_paused("RIMMANDRAKE_FIX_EK_TEST", ek_work)
        why_fw, cnl_fw = LD._game_paused("RIMMANDRAKE_FIX_FW_TEST", fw_work)
        ok(why_ek is None and cnl_ek is None,
           "mod on mod_pipeline.advancing is excepted from game work pause (why=%r, cnl=%r)" % (why_ek, cnl_ek))
        ok(bool(why_fw) and "game work is paused" in why_fw and cnl_fw is None,
           "mod absent from mod_pipeline.advancing (even in retired row) is held (why=%r, cnl=%r)" % (why_fw, cnl_fw))


def t_ticket_lane_obeys_pipe_queue_acts():
    """pipe queue add/drop acts on the advancing list bind the ticket lane's game work pause."""
    with _store_env() as (_tmp, db):
        S.set_values({"ticket_lane.game_work_pause.on": True}, "test pause on", p=db)
        S.set_values({"mod_pipeline.advancing": ["ExplosiveKnockback"]}, "test base advancing", p=db)
        C.queue_act("add", "Pyrelands", "add Pyrelands via queue", mods=["ExplosiveKnockback"], p=db)
        C.queue_act("drop", "ExplosiveKnockback", "drop ExplosiveKnockback via queue",
                    mods=["ExplosiveKnockback", "Pyrelands"], p=db)
        gp = LD._game_pause_setting()
        ok(gp.get("advancing_mods") == ["Pyrelands"],
           "ticket lane advancing list follows pipe queue add/drop (got %r)" % (gp.get("advancing_mods"),))


def t_second_key_is_deleted_from_store_declarations():
    """ticket_lane.game_work_pause.advancing_mods is absent from declarations, pipe settings, pipe set and snapshots."""
    with _store_env(seed_legacy_row=True) as (_tmp, db):
        ok(OLD_KEY not in S.DECLARATIONS, "%s is deleted from S.DECLARATIONS" % OLD_KEY)
        try:
            S.setting(OLD_KEY, p=db)
            ok(False, "S.setting(%s) should refuse unknown setting" % OLD_KEY)
        except C.Refused as exc:
            ok("unknown" in str(exc).lower(), "S.setting(%s) refuses unknown setting (%s)" % (OLD_KEY, exc))
        try:
            S.set_values({OLD_KEY: ["FlowWorks"]}, "should fail", p=db)
            ok(False, "S.set_values({%s: ...}) should refuse unknown setting" % OLD_KEY)
        except C.Refused as exc:
            ok("unknown" in str(exc).lower(), "S.set_values(%s) refuses unknown setting (%s)" % (OLD_KEY, exc))
        shown = "\n".join(S.settings(p=db))
        ok(OLD_KEY not in shown, "pipe settings does not list %s" % OLD_KEY)
        snap = SNAP.build(p=db)
        # The sender sends every store row as stored (item RIMMANDRAKE_SEND_UNDECLARED_STORE_ROWS_PAST_OLD_SENDER): it
        # cannot tell a retired row from one that newer code declared. The danger is a reader reading the retired
        # key, so the check is that no reader reads it and the live key travels intact.
        try:
            SNAP.snapshot_settings([OLD_KEY], doc=snap)
            ok(False, "snapshot reader should refuse retired %s" % OLD_KEY)
        except C.Refused as exc:
            ok("unknown" in str(exc).lower(), "snapshot reader refuses retired %s (%s)" % (OLD_KEY, exc))
        ok(snap["settings"].get("mod_pipeline.advancing") == S.setting("mod_pipeline.advancing", p=db),
           "snapshot carries mod_pipeline.advancing as the store holds it")


def t_snapshot_mode_reads_single_advancing_list():
    """On SteveDesktop (RM_CONTROL_SNAPSHOT), _game_pause_setting reads advancing from the snapshot without the old key."""
    with _store_env() as (tmp, db):
        S.set_values({"ticket_lane.game_work_pause.on": True}, "test pause on", p=db)
        S.set_values({"mod_pipeline.advancing": ["GimmeSomeSlack"]}, "test advancing", p=db)
        C.queue_act("add", "Pyrelands", "add Pyrelands via queue", mods=["GimmeSomeSlack"], p=db)
        C.queue_act("drop", "GimmeSomeSlack", "drop GimmeSomeSlack via queue",
                    mods=["GimmeSomeSlack", "Pyrelands"], p=db)
        snap_file = tmp / "snapshot.json"
        now = time.time()
        payload = SNAP.build(p=db, now=now)
        SNAP.write_local(payload, snap_file)
        with patch.dict(os.environ, {"RM_CONTROL_SNAPSHOT": str(snap_file),
                                     "RM_CONTROL_DB": str(tmp / "nonexistent.db")}):
            gp = LD._game_pause_setting()
            ok(gp.get("on") is True and gp.get("advancing_mods") == ["Pyrelands"],
               "snapshot mode reads the effective queue without the old key (got %r)" % (gp,))
            # Stale snapshot fails closed.
            SNAP.write_local(SNAP.build(p=db, now=now - SNAP.STALE_COPY_S - 30), snap_file)
            try:
                LD._game_pause_setting()
                ok(False, "stale snapshot must fail closed")
            except S.SettingUnreadable as exc:
                ok("stale" in str(exc).lower(), "stale snapshot fails closed (%s)" % exc)
    with _store_env(seed_legacy_row=True) as (tmp, db):
        S.set_values({"ticket_lane.game_work_pause.on": True}, "test pause on", p=db)
        S.set_values({"mod_pipeline.advancing": ["GimmeSomeSlack"]}, "test advancing", p=db)
        C.queue_act("add", "Pyrelands", "add Pyrelands via queue", mods=["GimmeSomeSlack"], p=db)
        C.queue_act("drop", "GimmeSomeSlack", "drop GimmeSomeSlack via queue",
                    mods=["GimmeSomeSlack", "Pyrelands"], p=db)
        snap_file = tmp / "snapshot.json"
        payload = SNAP.build(p=db, now=time.time())
        ok(OLD_KEY in payload["settings"],
           "upgraded-store snapshot carries the retired %s row alongside live keys" % OLD_KEY)
        SNAP.write_local(payload, snap_file)
        with patch.dict(os.environ, {"RM_CONTROL_SNAPSHOT": str(snap_file),
                                     "RM_CONTROL_DB": str(tmp / "nonexistent.db")}):
            gp = LD._game_pause_setting()
            ok(gp.get("on") is True and gp.get("advancing_mods") == ["Pyrelands"],
               "snapshot mode reads effective queue and ignores retired row in snapshot (got %r)" % (gp,))


def t_restore_replays_historical_old_key_acts():
    """Restoring acts.jsonl containing historical acts for the retired key succeeds and ignores the retired row."""
    with _store_env() as (tmp, db):
        S.set_values({"mod_pipeline.advancing": ["Pyrelands"]}, "test advancing", p=db)
        acts_file = tmp / "acts.jsonl"
        rev = C.export_acts(acts_file, p=db)
        lines = acts_file.read_text(encoding="utf-8").splitlines()
        # Append a historical import + set act for the retired key (as in live infrastructure/state/control/acts.jsonl).
        hist1 = {
            "id": "ct_%06d" % (rev + 1), "rev": rev + 1, "ts": 1796201344.0,
            "at": "2026-12-02T08:49:04Z", "at_pacific": "2026-12-02 12:49:04 AM PST",
            "who": "BENCH@Archmagi", "kind": "import", "scope": "settings:legacy-old-key",
            "before": "{}", "after": json.dumps({OLD_KEY: ["FlowWorks"]}),
            "why": "historical import of retired key", "owner_said": None, "per_ruling": None,
            "undoes": None, "idem": "settings-import:legacy-old-key",
        }
        hist2 = {
            "id": "ct_%06d" % (rev + 2), "rev": rev + 2, "ts": 1796242172.0,
            "at": "2026-12-02T20:09:32Z", "at_pacific": "2026-12-02 12:09:32 PM PST",
            "who": "BENCH@Archmagi", "kind": "set", "scope": "settings",
            "before": json.dumps({OLD_KEY: ["FlowWorks"]}), "after": json.dumps({OLD_KEY: ["Ignition"]}),
            "why": "historical set of retired key", "owner_said": None, "per_ruling": None,
            "undoes": None, "idem": None,
        }
        lines.extend([json.dumps(hist1, sort_keys=True), json.dumps(hist2, sort_keys=True)])
        acts_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        restored = tmp / "restored.db"
        try:
            restored_rev = S.restore(acts_file, restored)
        except C.Refused as exc:
            ok(False, "restore failed replaying historical retired key acts: %s" % exc)
            return
        ok(restored_rev == rev + 2, "restore replays historical acts for retired key (rev=%s)" % restored_rev)
        with patch.dict(os.environ, {"RM_CONTROL_DB": str(restored)}):
            gp = LD._game_pause_setting()
            ok(gp.get("advancing_mods") == ["Pyrelands"],
               "restored store reads mod_pipeline.advancing, ignoring replayed retired key (got %r)" % (gp,))


def t_missing_mod_pipeline_advancing_fails_closed():
    """When mod_pipeline.advancing is missing from the store, _game_pause_setting fails closed."""
    with _store_env(migrate_mod_pipeline=False) as (_tmp, _db):
        try:
            LD._game_pause_setting()
            ok(False, "_game_pause_setting must fail closed when mod_pipeline.advancing is missing")
        except S.SettingMissing as exc:
            ok("mod_pipeline.advancing" in str(exc),
               "missing mod_pipeline.advancing raises SettingMissing naming it (%s)" % exc)


def main():
    for fn in (
        t_ticket_lane_reads_mod_pipeline_advancing,
        t_ticket_lane_obeys_pipe_queue_acts,
        t_second_key_is_deleted_from_store_declarations,
        t_snapshot_mode_reads_single_advancing_list,
        t_restore_replays_historical_old_key_acts,
        t_missing_mod_pipeline_advancing_fails_closed,
    ):
        fn()
    if FAILS:
        print("\nFAILED (%d): %s" % (len(FAILS), "; ".join(FAILS)))
        return 1
    print("\nALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
