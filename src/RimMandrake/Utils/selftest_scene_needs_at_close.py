#!/usr/bin/env python3
"""selftest_scene_needs_at_close.py - a scene on the scene library that stages a pawn gets the hunger and mood reading
of scene telemetry (design/specs/2026-12-15-scene-telemetry/boundary.md, a-scene-that-stages-a-pawn-reads-its-hunger).

The real path: scene.open, s.stage(cast=...), s.close against the fake game (scene_fake.py), with a telemetry run open as
the bridge client's funnel opens one in a live run. A fake proves what the Python does, never what the game does.
    python3 src/RimMandrake/Utils/selftest_scene_needs_at_close.py [--only <t_name>]
"""
import atexit
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="scene_needs_test_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_SITE_WATCH_DIR"] = os.path.join(TMP, "site")
os.environ["RM_SCENE_TELEMETRY_DIR"] = os.path.join(TMP, "store")
import scene  # noqa: E402
import scene_fake as F  # noqa: E402
import scene_telemetry as ST  # noqa: E402

ST.PLAYER_LOG = os.path.join(TMP, "Player.log")
with open(ST.PLAYER_LOG, "w") as f:
    f.write("")


class FunnelBridge(F.FakeBridge):
    """The fake bridge with the live client's one funnel: every call is noted by scene telemetry (rimbridge_client.RimBridge.call)."""
    port = 5998

    def call(self, tool, args):
        import time
        t0, out, exc = time.time(), None, None
        try:
            if self.closed:     # a live socket closed at the session's put-back answers nothing more
                raise F.CallFailed("%s: the socket is closed" % tool)
            out = F.FakeBridge.call(self, tool, args)
            return out
        except Exception as e:  # noqa: BLE001
            exc = e
            raise
        finally:
            ST.note(tool, args, tool in (ST.NEED_TOOL, ST.BREAK_TOOL), t0, time.time(), out=out, exc=exc, client=self)


class FunnelWorld(F.FakeWorld):
    def connect(self, letter):
        return FunnelBridge(F.FakeWorld.connect(self, letter).game)


def world(funnel=True):
    scene.LAUNCH.update(mode="script", commit=None, script=None)
    scene.WORLD = (FunnelWorld if funnel else F.FakeWorld)(F.FakeGame())
    return scene.WORLD


def need_reply(food_pct, mood=0.6):
    """The jawa/pawn_need list reply's shape (JawaBenchPawnTools.PawnNeed)."""
    return {"success": True, "action": "list", "notes": [], "memories": [], "ticksGame": 900,
            "needs": [{"need": "Food", "level": food_pct * 1.2, "pct": food_pct}, {"need": "Mood", "level": mood, "pct": mood}]}


def break_reply(mood, minor=0.35):
    """The jawa/pawn_break_thresholds reply's shape (JawaBenchNeedsTools.PawnBreakThresholds)."""
    return {"success": True, "curMood": mood, "thresholdMinor": minor, "thresholdMajor": minor - 0.15,
            "thresholdExtreme": minor - 0.3, "marginToMinor": mood - minor, "minorIsImminent": mood < minor,
            "majorIsImminent": False, "extremeIsImminent": False, "blocked": False, "ticksGame": 900}


def a_scene(needs=None, gone=(), pause_fails=False, telemetry=True):
    """One scene: open, stage two colonists, set their needs in the fake game, close. needs: {alias: (food_pct, mood)};
    gone: aliases that died or were vanished before the close. -> (the telemetry record or None, the fake game's log,
    the close receipt)."""
    W = world(funnel=telemetry)
    g = W.game
    with contextlib.redirect_stderr(io.StringIO()):
        if telemetry:
            ST.begin("sc_needs_at_close", port=5998)
        s = scene.open("ArchSmall")
        g.values[("thing:Human9", "def.defName")] = ("ok", "Human")      # a pawn the map held, taken into the cast
        g.values[("thing:Human9", "positionInt")] = ("ok", "3,4")
        cast = s.stage(cast={"cook": dict(kind="Colonist", at=(5, 5)), "hauler": dict(kind="Colonist", at=(6, 5)),
                             "guest": dict(take="Human9")})
        for alias, (food, mood) in (needs or {}).items():
            pid = getattr(cast, alias).id
            g.needs_of[pid] = (need_reply(food, mood), break_reply(mood))
        for alias in gone:
            g.vanished.append(getattr(cast, alias).id)
        if pause_fails:
            g.fail["rimbridge/get_bridge_status"] = "the socket closed"
        try:
            s.close()
        except scene.Fault:
            pass
        rec = None
        if telemetry:
            with open(ST.end()) as f:
                rec = json.load(f)
    return rec, g.log, s.closed_report, cast


def needs_calls(log):
    return [(t, a.get("pawn")) for t, a in log if t in (ST.NEED_TOOL, ST.BREAK_TOOL)]


def t_a_scene_that_stages_a_pawn_reads_its_hunger():
    # a fed cast: each staged pawn is read once at the close, and the reading stays NO TEST FAULT SEEN
    fed, log, _r, cast = a_scene(needs={"cook": (0.8, 0.6), "hauler": (0.7, 0.55)})
    ids = sorted([cast.cook.id, cast.hauler.id, "Human9"])              # made and taken
    assert sorted({p for _t, p in needs_calls(log)}) == ids, needs_calls(log)
    assert len(needs_calls(log)) == 6, needs_calls(log)                 # one need list and one break read a pawn
    stations_cleaned = [i for i, (t, _a) in enumerate(log) if t in ("jawa/destroy_batch", "jawa/pawn_vanish")]
    first_read = min(i for i, (t, _a) in enumerate(log) if t == ST.NEED_TOOL)
    assert not stations_cleaned or first_read < min(stations_cleaned), "the needs were read after the clean"
    h = fed["hunger"]
    assert h["state"] == "READ" and sorted(r["pawn"] for r in h["pawns"]) == ids, h
    assert not h["starving"] and not h["breaking"] and not h["unread"], h
    assert fed["reading"]["state"] != ST.TEST_FAULT, fed["reading"]
    assert not any(f["key"].startswith("hunger:") for f in fed["reading"]["facts"]), fed["reading"]
    # a starving staged pawn reads TEST FAULT (site) through the same path
    hungry, _log, _r, cast = a_scene(needs={"cook": (0.0, 0.6), "hauler": (0.7, 0.55)})
    r = hungry["reading"]
    assert r["state"] == ST.TEST_FAULT and "site" in r["kind"], r
    assert [f["key"] for f in r["facts"] if f["key"].startswith("hunger:")] == ["hunger:starving:%s" % cast.cook.id], r
    # a pawn under its minor break line reads TEST FAULT (site)
    broken, _log, _r, cast = a_scene(needs={"cook": (0.8, 0.6), "hauler": (0.7, 0.2)})
    r = broken["reading"]
    assert r["state"] == ST.TEST_FAULT and "site" in r["kind"], r
    assert [f["key"] for f in r["facts"] if f["key"].startswith("hunger:")] == ["hunger:breaking:%s" % cast.hauler.id], r
    # a pawn gone from the game before the close (dead or vanished) can neither starve nor break: no unread fact, and
    # its break line is not asked for
    left, log, _r, cast = a_scene(needs={"hauler": (0.7, 0.55)}, gone=("cook",))
    rows = {row["pawn"]: row for row in left["hunger"]["pawns"]}
    assert rows[cast.cook.id].get("gone") and not left["hunger"]["unread"], left["hunger"]
    assert (ST.BREAK_TOOL, cast.cook.id) not in needs_calls(log), needs_calls(log)
    assert not any(u.startswith("hunger:") for u in left["reading"]["unread"]), left["reading"]
    # a close that could not reach the game asks nothing more of it: each staged pawn is UNREAD with the reason
    blind, log, rcpt, cast = a_scene(needs={"cook": (0.8, 0.6), "hauler": (0.7, 0.55)}, pause_fails=True)
    assert not needs_calls(log), needs_calls(log)
    assert sorted(u.split(":")[0] for u in blind["hunger"]["unread"]) == sorted([cast.cook.id, cast.hauler.id, "Human9"]), blind["hunger"]
    assert any(u.startswith("hunger:") for u in blind["reading"]["unread"]), blind["reading"]
    # a session with no telemetry run open (a fake bridge, a selftest) sends no needs read: nothing would keep it
    _rec, log, _r, _cast = a_scene(needs={"cook": (0.8, 0.6)}, telemetry=False)
    assert not needs_calls(log), needs_calls(log)


def t_live_probe_requires_the_starvation_fact_and_readable_rows():
    import scene_needs_live_probe as probe

    fed = {"pawn": "Human1", "food_pct": 0.8, "break_minor": 0.35}
    starved = {"pawn": "Human2", "food_pct": 0.0, "break_minor": 0.35, "starving": True}
    fact = "hunger:starving:Human2"

    def check(first, second, key, expected):
        rec = {"hunger": {"pawns": [first, second]}, "reading": {"state": ST.TEST_FAULT, "facts": [{"key": key}]}}
        with patch.object(probe, "scene") as game, patch.object(probe, "ST") as telemetry, contextlib.redirect_stdout(io.StringIO()):
            session = game.open.return_value.__enter__.return_value
            cast = session.stage.return_value
            cast.fed.id, cast.starved.id = "Human1", "Human2"
            session.raw.return_value = {"success": True}
            telemetry.current.return_value.last_record = rec
            assert probe.main(["ArchSmall"]) == expected, rec

    check(fed, starved, fact, 0)
    check(fed, starved, "hunger:starving:Human1", 1)
    check(fed, dict(starved, unread="need failed"), fact, 1)
    check(fed, {**starved, "break": "UNREAD: missing threshold"}, fact, 1)
    check({**fed, "break": "UNREAD: missing threshold"}, starved, fact, 1)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    bad = 0
    for fn in (t_a_scene_that_stages_a_pawn_reads_its_hunger, t_live_probe_requires_the_starvation_fact_and_readable_rows):
        if only and fn.__name__ != only:
            continue
        try:
            fn()
            print("ok   " + fn.__name__)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("%d failed" % bad if bad else "all passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
