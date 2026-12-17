#!/usr/bin/env python3
"""walk_dense_stage.py - build Ignition's 200x200 dense stage map fresh on the current build inside walk_stage.py.

Run under Windows python.exe by walk_stage.py's _rebuild (step 0 of design/concepts/Ignition/version/walk_stage.json),
with the game already up on Ignition's small list, RimBridge aimed, lineage exported, and the driver lock held by
walk_stage.py:

    python.exe src/RimMandrake/Ignition/northstar/walk_dense_stage.py --game <Game> [--size 200] [--save NAME]

Why (RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_SIX):
- Ignition's walk_stage.json previously declared `loads: ["RM_Stage_{game}_dense"]`. When walk_stage.py ran on
  ArchSmall (2026-12-14), RM_Stage_ArchSmall_dense.rws (saved 2026-12-03) still named three classes removed in
  Ignition 0.2.0 (RM_MapComponent_ThresholdSmokeColumn, MapComponent_RM_FoamPath, MapComponent_RM_SmokeWeather),
  stopping the walk look at decide before the rebuild even began.
- Building RM_Stage_<game>_dense fresh from a new quicktest colony at step 0 guarantees every rebuild on ArchBig,
  ArchSmall, Steve1, Steve2, or Steve3 runs on a clean current-build 200x200 stage map with zero pre-existing saves
  loaded by the rebuild.

Exit 0 = built and saved; 1 = refused (named); 2 = could not look (no bridge or unreadable state).
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
IGN = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(IGN, "..", "..", ".."))
for _p in (os.path.join(IGN, "scenes"),
           os.path.join(REPO, "src", "RimMandrake", "Utils"),
           os.path.join(REPO, "src", "RimMandrake", "rimflow")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dense  # noqa: E402
import game_names  # noqa: E402
import stage_map  # noqa: E402

# budget: danger=a game stuck leaving a map to the main menu holds the rebuild lock; matches stage_map.make's 120 s wait
MENU_WAIT_S = 120


def resolve_game(raw):
    """-> canonical game display name (e.g. 'ArchSmall', 'Steve1'). Raises stage_map.Stop(1) on unknown game."""
    try:
        key = game_names.key(raw)
    except game_names.GameNameError as e:
        raise stage_map.Stop(1, str(e))
    if not key:
        raise stage_map.Stop(1, "no game named (games: %s)" % game_names.known())
    return game_names.show_key(key)


def ensure_entry(c, say, timeout_s=MENU_WAIT_S):
    """Ensure the game stands settled at the main menu (Entry) so stage_map.make always starts a fresh quicktest."""
    try:
        st = stage_map.call(c, "rimworld/get_game_info")
    except Exception as e:  # bridge errors can occur after connecting
        raise stage_map.Stop(2, "the game state could not be read: %s: %s" % (type(e).__name__, e)) from e
    if st.get("success") is False or not isinstance(st.get("state"), dict):
        raise stage_map.Stop(2, "the game state could not be read: %s" % str(st))
    state = st["state"]
    prog = state.get("programState")
    if prog == "Entry" and not state.get("longEventPending"):
        return
    if prog != "Entry":
        say("game stands at %s: leaving for the main menu to build a fresh dense stage on the current build" % prog)
        stage_map.must(stage_map.call(c, "rimworld/go_to_main_menu"), "go_to_main_menu")
    last = state
    for _ in range(int(timeout_s)):
        try:
            st = stage_map.call(c, "rimworld/get_game_info")
        except Exception as e:  # noqa: BLE001 - bridge can transiently drop while unloading a map
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(1)
            continue
        if isinstance(st, dict) and st.get("success") is not False and isinstance(st.get("state"), dict):
            last = st["state"]
            if last.get("programState") == "Entry" and not last.get("longEventPending"):
                return
        else:
            last = st
        time.sleep(1)
    raise stage_map.Stop(1, "the game did not reach the main menu in %d s: %s" % (timeout_s, last))


def _stage_cleanup_call(c, method):
    res = stage_map.must(
        stage_map.call(
            c,
            "jawa/static_call",
            type="RimMandrake.Ignition.RM_CompAirFixture",
            method=method,
            args="current",
        ),
        method,
    )
    try:
        return int(str(res.get("result", "0")).strip())
    except ValueError as e:
        raise stage_map.Stop(1, "%s returned non-integer %r" % (method, res.get("result"))) from e


def clear_undestroyables(c, save, say):
    """Despawn non-pawn indestructible mapgen things (e.g. SteamGeyser) and wipe ghost FlowWorks mapgen pond beds
    left by jawa/clear_area, then re-save once if either cleared anything."""
    removed = _stage_cleanup_call(c, "DespawnUndestroyablesForStage")
    beds = _stage_cleanup_call(c, "ClearForeignStageBedsForStage")
    if removed > 0 or beds > 0:
        stage_map.must(stage_map.call(c, "rimworld/pause_game", pause=True), "pause after clearing stage leftovers")
        stage_map.must(stage_map.call(c, "rimworld/save_game", saveName=save), "save_game after clearing stage leftovers")
        say("cleared %d undestroyable(s) and %d foreign stage bed entry(ies) from %s and re-saved"
            % (removed, beds, save))
    return removed + beds


def verify_quiet_site(c, say):
    """Read jawa/site_census across every loaded map (green room map 0 and stage map 1) and refuse if any hostile,
    dormant, fogged, lord, threat structure, fire, downed/mental colonist or foreign game condition remains."""
    import site_watch as SW
    import walk_look as WL
    reading = SW.census(lambda tool, params: stage_map.call(c, tool, **params), trigger="walk_dense_stage")
    j = SW.judge([reading], list(WL.WALK_DECLARED))
    if j["state"] == SW.BREACH:
        raise stage_map.Stop(1, "dense stage is not quiet after make: %s" % "; ".join(SW.lines(j["breaches"])[:8]))
    if j["state"] == SW.UNREAD:
        raise stage_map.Stop(2, "dense stage quiet census is incomplete: %s" % "; ".join(j["unread"][:4]))
    say("dense stage site_census QUIET over %d map(s)" % len(reading.get("maps") or []))
    return j


def main(argv=None):
    ap = argparse.ArgumentParser(prog="walk_dense_stage.py")
    ap.add_argument("--game", required=True, help="game name (ArchBig, ArchSmall, Steve1, Steve2, Steve3)")
    ap.add_argument("--size", type=int, default=dense.DENSE_SIZE, help="square stage size in cells (default 200)")
    ap.add_argument("--save", default=None, help="override stage save name (default RM_Stage_<Game>_dense)")
    a = ap.parse_args(argv)
    say = lambda s: print(s, flush=True)  # noqa: E731
    try:
        game = resolve_game(a.game)
    except stage_map.Stop as e:
        say("REFUSED: %s" % e.why)
        return e.code
    save = a.save or dense.dense_save(game)
    try:
        c = stage_map.connect()
    except Exception as e:  # noqa: BLE001 - no bridge is could-not-look, named
        say("COULD NOT LOOK: no bridge: %s: %s" % (type(e).__name__, e))
        return 2
    try:
        ensure_entry(c, say)
        rc = stage_map.make(c, "settlement", a.size, save, say)
        if rc != 0:
            return rc
        clear_undestroyables(c, save, say)
        verify_quiet_site(c, say)
        return 0
    except stage_map.Stop as e:
        say("%s: %s" % ("REFUSED" if e.code == 1 else "COULD NOT LOOK", e.why))
        return e.code
    finally:
        if hasattr(c, "close"):
            try:
                c.close()
            except Exception:  # noqa: BLE001 - best-effort socket close before the next rebuild step connects
                pass


if __name__ == "__main__":
    sys.exit(main())
