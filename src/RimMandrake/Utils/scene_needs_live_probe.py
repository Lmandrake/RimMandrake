#!/usr/bin/env python3
"""scene_needs_live_probe.py - the live reading of the needs read at a scene's close (scene.Session._read_needs and
scene_telemetry.check_needs; design/specs/2026-12-15-scene-telemetry/boundary.md, a-scene-that-stages-a-pawn-reads-its-hunger).

On one game that this run holds (game_lock.py claim): a fresh quicktest map, one station, two staged colonists; the
second is starved with jawa/pawn_need (Food to 0); the close reads both. It prints the telemetry record's hunger rows.
The reading WORKS when the fed pawn's row has food_pct and break_minor and no `unread`, and the starved pawn reads
starving with the fact hunger:starving:<id>. It FAILS when a row reads `unread` or `break: UNREAD ...` (the reply's field
names do not match what scene_telemetry reads).

    python3 src/RimMandrake/Utils/scene_needs_live_probe.py <Game> [--at X,Z]
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene  # noqa: E402
import scene_telemetry as ST  # noqa: E402


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    game = argv[0]
    x, z = (int(v) for v in argv[argv.index("--at") + 1].split(",")) if "--at" in argv else (120, 120)
    began = time.time()
    ST.begin("scene_needs_live_probe", game=game)
    with scene.open(game, needs={"map": "fresh:quicktest"}) as s:
        # cells inside the station are given from its corner (scene_names._plan_stage)
        cast = s.stage(cast={"fed": dict(kind="Colonist", at=(1, 1)), "starved": dict(kind="Colonist", at=(3, 1))},
                       station=(x - 1, z - 1, 5, 3))
        print("staged: fed %s, starved %s" % (cast.fed.id, cast.starved.id))
        r = s.raw("jawa/pawn_need", pawn=cast.starved.id, action="need", need="Food", level=0.0)
        print("starve reply: %s" % json.dumps(r, default=str)[:600])  # cut-ok: a printed line; the record keeps the reading
    print("close: %s" % "; ".join(s.closed_report.did + s.closed_report.could_not_look) if getattr(s, "closed_report", None) else "close: no receipt")
    run = ST.current()
    path = ST.end()
    rec = getattr(run, "last_record", None) if run is not None else None
    if rec is None:
        # from WSL the bridge calls run in the relay's process (scene_world.RelayBridge), and the relay keeps the record
        import game_instance
        path = next(iter(ST.records_for(game_instance.port(s.letter))), None)
        if path and os.path.getmtime(path) >= began:
            with open(path, encoding="utf-8") as f:
                rec = json.load(f)
    if rec is None:
        print("no telemetry record: %s" % (path or "the run was not kept"))
        return 1
    print("record: %s" % path)
    print(json.dumps(rec["hunger"], indent=1, default=str))
    keys = [f["key"] for f in rec["reading"]["facts"]]
    print("reading: %s %s" % (rec["reading"]["state"], keys))
    rows = {r["pawn"]: r for r in rec["hunger"].get("pawns") or []}
    fed, starved = rows.get(cast.fed.id) or {}, rows.get(cast.starved.id) or {}
    works = ("food_pct" in fed and "break_minor" in fed and starved.get("starving") is True
             and "hunger:starving:%s" % cast.starved.id in keys
             and all("unread" not in row and not str(row.get("break")).startswith("UNREAD") for row in (fed, starved)))
    print("PARSES" if works else "DOES NOT PARSE: see the rows above")
    return 0 if works else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
