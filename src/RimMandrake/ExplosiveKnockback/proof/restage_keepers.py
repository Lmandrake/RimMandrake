#!/usr/bin/env python3
"""restage_keepers.py - stage Explosive Knockback's runner scenes again on the standing stage map, one fresh load each,
and keep each as its sitting keeper only when the quiet reading of every map allows it.

Why (RIMMANDRAKE_RESTAGE_ROUND_2_OF_THE_EXPLOSIVEKNOCKBACK_SITTING): the 35 keepers of the 2026-12-14 sitting's second
round were staged on a fresh quicktest map whose generator put a sleeping three-mech lord in an ancient danger room
(design/RimMandrake/quiet_enforcement_2026-12-14.md §1). This tool stages the same scenes, by the same proof class, on
the stage map RM_Stage_ExplosiveKnockback (bare soil, emptied by stage_map.py), whose first-round keepers scanned clean.

    python.exe src\\RimMandrake\\ExplosiveKnockback\\proof\\restage_keepers.py [--only mortar_throw,pit_fetch] [--no-verdict]

Run it under `game_lock.py run <Game> -- ...` with python.exe (the bridge binds Windows loopback), the mod's PROOF build
deployed (testq/proof_build.py) and the mod's small list loaded. Per keeper:
  1 load the stage map (rimworld/load_game_ready), wait until the proof class answers, pause, hold the storyteller
    (jawa/calm_profile arm: the storyteller switch is a static of the session, not written into the save);
  2 the census before: site_watch.census of every map; anything but QUIET refuses the keeper (the map is not clean);
  3 stage: RM_KnockbackProof Settings reset, Clear, Stage("<scene>,<origin>"); walk_frames_colony runs
    stage_walk_colony.py, which saves the keeper itself;
  4 the census after: a finding is the scene's own only when its id was absent before and the clock moved less than
    site_watch.SAMPLE_TICKS between the two readings (paused, storyteller held: only Stage can have made it); any other
    finding refuses the keeper (it is not saved, or the colony keeper is renamed <name>_REFUSED);
  5 camera on the scene's origin at play zoom, save the keeper, read the file back (name and fresh time);
  6 unless --no-verdict: advance the scene's ticks and read RM_KnockbackProof.Verdict (the scene is real, not empty).
One JSON line per keeper (KEEPER {...}) and a summary; exit 0 only when every keeper was saved on a quiet reading.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.abspath(os.path.join(HERE, ".."))
UTILS = os.path.abspath(os.path.join(MOD, "..", "Utils"))
for _p in (UTILS, MOD):
    if _p not in sys.path:
        sys.path.insert(0, _p)

STAGE_MAP = "RM_Stage_ExplosiveKnockback"
PREFIX = "SITTING_ExplosiveKnockback_"
PLAY_ZOOM = 18
# The bridge refuses the proof class until the loaded game has settled (the sitting of 2026-12-14: "REFUSED in the
# CAMPAIGN profile" right after the map came up, for a few seconds). Danger guarded: a run that waits for ever on a game
# that never settles. Same limit as range_live.ENTER_WAIT_S (a wait of about five minutes was seen, never longer).
SETTLE_WAIT_S = 600.0
LOAD_TIMEOUT_MS = 240000
# The calm's weather control adds a permanent WeatherController (GameCondition_ForceWeather) to the map, and a save keeps
# it: the offline scan read it as an interferer in all 22 keepers of the live run of 2026-12-15. The census cannot see it
# (the armed calm owns it), so the weather control is taken off; the storyteller hold is all the staging needs.
CALM_SPEC = {"profile": "standard", "version": 1, "clear": False, "except": "weather"}
DRIVER = "ek_restage_keepers"

# keeper suffix -> (runner scene, ticks before the verdict); the pairs and ticks are the sitting page's Table B
# (design/RimMandrake/scene_sitting_ExplosiveKnockback_2026-12-14.md).
SCENES = [
    ("1_pawn_flight_and_obstacles__mortar_throw", "calibration", 300),
    ("1_pawn_flight_and_obstacles__over_sandbags", "over_sandbags", 300),
    ("1_pawn_flight_and_obstacles__pawn_arc", "pawn_arc", 900),
    ("1_pawn_flight_and_obstacles__spared", "spared_states", 300),
    ("1_pawn_flight_and_obstacles__mass_and_power", "mass_and_power", 300),
    ("1_pawn_flight_and_obstacles__recovery", "immunity_window", 300),
    ("1_pawn_flight_and_obstacles__wall_stop", "wall_stop", 300),
    ("1_pawn_flight_and_obstacles__pawn_hits_pawn", "pawn_hits_pawn", 300),
    ("1_pawn_flight_and_obstacles__door_water", "door_stop", 300),
    ("1_pawn_flight_and_obstacles__shield", "shield_counter", 300),
    ("2_goods_storage_and_weapons__storeroom_mortar", "goods_fly_wild", 300),
    ("2_goods_storage_and_weapons__goods_obstacles", "goods_obstacles", 600),
    ("2_goods_storage_and_weapons__killed_thrown", "killed_by_blast", 300),
    ("2_goods_storage_and_weapons__all_fly_no_cap", "all_fly_no_cap", 300),
    ("2_goods_storage_and_weapons__open_storage", "open_storage", 300),
    ("2_goods_storage_and_weapons__closed_containers", "closed_containers", 300),
    ("2_goods_storage_and_weapons__heavy_knock", "heavy_knock", 300),
    ("2_goods_storage_and_weapons__blast_kinds", "blast_kinds", 300),
    ("2_goods_storage_and_weapons__only_explosions", "only_explosions", 300),
    ("2_goods_storage_and_weapons__lookup", "lookup_projectile", 300),
    ("3_pits_hoses_and_gas__gas_chain", "gas_chain", 300),
    ("3_pits_hoses_and_gas__cauldron_gas", "gas_census", 300),
    ("3_pits_hoses_and_gas__cover_breaks", "cover_breaks", 300),
    ("3_pits_hoses_and_gas__pit_fall", "pit_colonist", 300),
    ("3_pits_hoses_and_gas__pit_enemy", "pit_enemy", 300),
    ("3_pits_hoses_and_gas__pit_fetch", "pit_goods_fetch", 5000),
    ("3_pits_hoses_and_gas__no_careless_fall", "no_cross_ordered", 2000),
    ("3_pits_hoses_and_gas__hose_drop", "hose_carry_drop", 300),
    ("5_settings_and_switches__settings_off", "settings_off", 300),
    ("5_settings_and_switches__settings_sweep", "settings_sweep", 300),
    ("6_save_reload_in_air__save_in_air_items_stage", "items", 300),
    ("7_frame_budget_and_probe__frame_probe_check", "frame_probe_selfcheck", 0),
    ("7_frame_budget_and_probe__barrage_perf_off", "barrage_perf_off", 0),
    ("7_frame_budget_and_probe__barrage_perf", "barrage_perf", 0),
    ("7_frame_budget_and_probe__walk_frames_colony", None, 0),
]
SCENE_HALF = 7                  # RM_KnockbackProof.Stage: Prepare(o, 7) and CellRect.CenteredOn(o, 7)
COLONY_RECT = (92, 31, 18, 19)  # stage_walk_colony.RECT
# Frame scenes run unpaused for real time before their verdict (knockback_runner --ticks 0 --real-seconds 8 / 25, the
# sitting page's Table B); paused, the probe reads "paused: 13 of 13 rows" and the self-check fails, and both barrage
# scenes refuse to stage without a self-check passed in the session.
REAL_SECONDS = {"frame_probe_selfcheck": 8.0, "barrage_perf_off": 25.0, "barrage_perf": 25.0}
COLONY_ARGS = ["--storeroom", "97,37,7,7", "--cover", "102,36", "--gas", "100,41"]   # validation.py's flags for the colony
COLONY_PLACE = (100, 40)


def scene_rect(x, z, half=SCENE_HALF):
    """-> (x0, z0, w, h): the rect RM_KnockbackProof.Stage prepares and builds in, CellRect.CenteredOn(origin, 7)."""
    return (x - half, z - half, 2 * half + 1, 2 * half + 1)


def _inside(cell, rect):
    try:
        cx, cz = (int(v) for v in str(cell).split(","))
    except ValueError:
        return False
    return rect[0] <= cx < rect[0] + rect[2] and rect[1] <= cz < rect[1] + rect[3]


def _own_fire(r, before_rows, rect, stage_map_id):
    """A fire row is the scene's own when it is on the staged map, that map was clear, every fire's cell was read, and each cell
    lies in the scene's rect: the blast of a staged shell lights it; a fire anywhere else is foreign."""
    if r["kind"] != "fire" or rect is None or stage_map_id is None or r.get("map") != stage_map_id:
        return False
    if any(b["kind"] == "fire" and b.get("map") == r.get("map") for b in before_rows):
        return False
    cells = r.get("cells") or []
    return bool(cells) and len(cells) == r.get("count") and all(_inside(c, rect) for c in cells)


def scene_own(before, after, tick_before, tick_after, sample_ticks, rect=None, stage_map_id=None):
    """-> (own, foreign): split the census-after findings. A finding is the scene's own only when it carries an id that no
    finding of the census-before carried and the clock moved less than sample_ticks between the two readings; a finding
    with no id (the storyteller, a queued incident, a condition, a hostile lord) or one that was already there is
    foreign. A lord counts as the scene's own only beside an own hostile pawn of the same faction; a fire (it has no id)
    only by _own_fire inside `rect` on `stage_map_id`."""
    import site_watch as SW
    before_rows = SW.findings(before)
    seen = {r.get("id") for r in before_rows if r.get("id")}
    rows = SW.findings(after)
    moved = None if tick_before is None or tick_after is None else tick_after - tick_before
    paused = moved is not None and 0 <= moved < sample_ticks
    own, foreign = [], []
    for r in rows:
        if paused and ((r.get("id") and r["id"] not in seen) or _own_fire(r, before_rows, rect, stage_map_id)):
            own.append(r)
    own_factions = {r.get("faction") for r in own if r["kind"] in SW.HOSTILE_KINDS}
    for r in rows:
        if r in own:
            continue
        if paused and r["kind"] == "lord" and r.get("faction") in own_factions:
            own.append(r)
            continue
        foreign.append(r)
    return own, foreign


def real_seconds(scene):
    return REAL_SECONDS.get(scene, 0.0)


def map_that_fits(maps, rect):
    """-> the mapId of the first loaded map (rows of jawa/map_info: mapId, sizeX, sizeZ) that holds all of rect, or None."""
    for m in maps:
        if (m.get("sizeX") or 0) >= rect[0] + rect[2] and (m.get("sizeZ") or 0) >= rect[1] + rect[3]:
            return m.get("mapId")
    return None


def declared_of(own):
    """-> site_watch declarations for the scene's own findings: each pawn by its id, a lord by its faction, so a hostile
    the scene did not make still breaches the verdict's reading."""
    out = []
    for r in own:
        d = {"kind": r["kind"], "why": "staged by the scene's own Stage call"}
        for k in ("id", "faction"):
            if r.get(k):
                d[k] = r[k]
        out.append(d)
    return out


def keeper_verdict(before_state, own, foreign, saved_ok):
    """-> KEPT | REFUSED_MAP | REFUSED_SITE | NOT_SAVED: the one reading of whether a keeper stands."""
    if before_state != "QUIET":
        return "REFUSED_MAP"
    if foreign:
        return "REFUSED_SITE"
    return "KEPT" if saved_ok else "NOT_SAVED"


class Game(object):
    def __init__(self, b, saves_dir):
        self.b, self.saves_dir = b, saves_dir

    def call(self, tool, **kw):
        return self.b.call(tool, kw)

    def proof(self, method, arg):
        import knockback_runner as KR
        return KR.call(self.b, method, arg)

    def tick(self):
        gi = self.call("rimworld/get_game_info")
        return gi.get("ticksGame") if isinstance(gi, dict) else None

    def census(self, trigger):
        import site_watch as SW
        return SW.census(lambda t, p: self.b.call(t, p), trigger=trigger)

    def load_stage(self):
        r = self.call("rimworld/load_game_ready", saveName=STAGE_MAP, timeoutMs=LOAD_TIMEOUT_MS)
        if isinstance(r, dict) and r.get("success") is False:
            raise RuntimeError("load of %s refused: %s" % (STAGE_MAP, json.dumps(r)[:300]))
        end = time.monotonic() + SETTLE_WAIT_S
        while True:
            try:
                names = self.proof("Names", "x")
                if "REFUSED" not in names:
                    break
                why = names
            except Exception as e:                       # noqa: BLE001 - a refusal while the game settles is waited on
                why = "%s: %s" % (type(e).__name__, e)
            if time.monotonic() > end:
                raise RuntimeError("the proof class did not answer within %d s: %s" % (SETTLE_WAIT_S, why[:300]))
            time.sleep(2.0)  # wait-for: the loaded game to settle so the proof class answers (poll between asks)
        from proof_build_gate import require_proof_build
        require_proof_build(names)
        self.call("rimworld/pause_game", pause=True)
        try:
            self.call("jawa/calm_profile", action="leave", driver=DRIVER)
        except Exception:                                # noqa: BLE001 - nothing armed is the usual answer
            pass
        self.call("jawa/calm_profile", action="arm", driver=DRIVER, spec=json.dumps(CALM_SPEC))

    def fit_map(self, rect):
        """Make current the first loaded map that holds rect (the stage save opens on its 100x100 map; the colony needs
        x to 110) and read it back -> its mapId, or None when no loaded map holds it."""
        info = self.call("jawa/map_info")
        if map_that_fits([info], rect) is not None:
            return info.get("mapId")
        probe = self.b.call("jawa/set_current_map", {"mapId": -999999}, check=False) or {}
        ids = [m.get("mapId") for m in (probe.get("loadedMaps") or (probe.get("details") or {}).get("loadedMaps") or [])]
        rows = []
        for mid in ids:
            self.call("jawa/set_current_map", mapId=mid)
            rows.append(self.call("jawa/map_info"))
        pick = map_that_fits(rows, rect)
        if pick is not None:
            self.call("jawa/set_current_map", mapId=pick)
            if self.call("jawa/map_info").get("mapId") != pick:
                return None
        return pick

    def camera(self, x, z):
        try:
            self.call("jawa/world_view", show=False)
        except Exception:                                # noqa: BLE001 - an older companion; the jump still works
            pass
        self.call("rimworld/jump_camera_to_cell", x=x, z=z)
        self.call("rimworld/set_camera_zoom", rootSize=PLAY_ZOOM)

    def save(self, name):
        path = os.path.join(self.saves_dir, name + ".rws")
        t0 = time.time()
        r = self.call("rimworld/save_game", saveName=name)
        ok = (not (isinstance(r, dict) and r.get("success") is False) and os.path.isfile(path)
              and os.path.getmtime(path) >= t0 - 2)
        return ok, path, r


def saves_dir():
    """The Saves folder of the game this process names: game a (Steve1, ArchBig) has no instance folder, its saves lie in
    LocalLow (game_instance.a_saves_dir); a named game keeps them in its own data folder."""
    import game_instance as GI
    if GI.current() == GI.DEFAULT:
        return GI.a_saves_dir()
    return os.path.join(GI.data_dir(), "Saves")


def run_one(g, suffix, scene, ticks, verdict=True):
    import knockback_runner as KR
    import site_watch as SW
    name = PREFIX + suffix
    rec = {"keeper": name, "scene": scene or "stage_walk_colony", "t0": time.time()}
    g.load_stage()
    before = g.census("restage: before staging %s" % name)
    jb = SW.judge([before])
    rec["before"] = {"state": jb["state"], "tick": before.get("tick"), "breaches": SW.lines(jb["breaches"]),
                     "unread": jb["unread"]}
    if jb["state"] != "QUIET":
        rec["result"] = keeper_verdict(jb["state"], [], [], False)
        return rec
    snap = KR.snapshot_settings(g.b) if scene else {}
    try:
        if scene:
            g.proof("Settings", "reset")
            g.proof("Clear", "x")
            org = g.proof("Origins", "1").split(";")[0]
            rec["map"] = g.call("jawa/map_info").get("mapId")
            staged = g.proof("Stage", "%s,%s" % (scene, org))
            rec["origin"], rec["staged"] = org, staged[:300]
            if not staged.startswith("STAGED"):
                rec["result"] = "NOT_STAGED"
                return rec
            g.call("rimworld/pause_game", pause=True)
            x, z = (int(v) for v in org.split(","))
        else:
            picked = g.fit_map(COLONY_RECT)
            rec["map"] = picked
            if picked is None:
                rec["staged"], rec["result"] = "no loaded map holds the colony rect %s" % (COLONY_RECT,), "NOT_STAGED"
                return rec
            out = subprocess.run([sys.executable, os.path.join(HERE, "stage_walk_colony.py"), "--save", name],
                                 capture_output=True, text=True, timeout=1800)
            rec["staged"] = (out.stdout or "")[-600:] + (out.stderr or "")[-300:]
            if out.returncode != 0:
                rec["result"] = "NOT_STAGED"
                return rec
            x, z = COLONY_PLACE
        after = g.census("restage: after staging %s" % name)
        own, foreign = scene_own(before, after, before.get("tick"), after.get("tick"), SW.SAMPLE_TICKS,
                                 scene_rect(x, z) if scene else COLONY_RECT, rec["map"])
        rec["after"] = {"tick": after.get("tick"), "own": SW.lines(own), "foreign": SW.lines(foreign),
                        "unread": after.get("unread") or []}
        if after.get("unread"):
            foreign = foreign + [{"kind": "unread", "what": u} for u in after["unread"]]
        if foreign:
            if not scene:                                # the colony script saved before the census: set the file aside
                p = os.path.join(g.saves_dir, name + ".rws")
                if os.path.isfile(p):
                    os.replace(p, os.path.join(g.saves_dir, name + "_REFUSED.rws"))
            rec["result"] = keeper_verdict("QUIET", own, foreign, False)
            return rec
        g.camera(x, z)
        ok, path, reply = g.save(name)
        rec["save"] = {"ok": ok, "path": path, "bytes": os.path.getsize(path) if os.path.isfile(path) else None,
                       "reply": json.dumps(reply)[:200]}
        rec["result"] = keeper_verdict("QUIET", own, [], ok)
        if scene and verdict and ok:
            adv = KR.advance_scene(g.b, ticks) if ticks > 0 else None
            if real_seconds(scene) > 0:                  # a frame scene measures the running game
                g.call("rimworld/pause_game", pause=False)
                time.sleep(real_seconds(scene))  # wait-for: the frame probe to record rows of the running game
                g.call("rimworld/pause_game", pause=True)
            st, _, detail = KR.parse_verdict(g.proof("Verdict", scene))
            if adv is not None and not adv["reached"] and st != "ERROR":
                st, detail = "INVALID", "advance short (%s of %s ticks)" % (adv["advanced"], ticks)
            rec["verdict"] = {"status": st, "detail": detail[:400]}
            last = g.census("restage: after the verdict of %s" % name)
            rec["verdict"]["site"] = SW.judge([last], declared=declared_of(own))["state"]
        return rec
    finally:
        if scene:
            KR.restore_settings(g.b, snap)
        rec["wall_s"] = round(time.time() - rec.pop("t0"), 1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="", help="comma list of keeper suffixes or their scene part (after __)")
    ap.add_argument("--no-verdict", action="store_true")
    ap.add_argument("--out", default=os.path.join(MOD, "..", "..", "..", "Transient", "explosive_knockback",
                                                  "restage_%s.jsonl" % time.strftime("%Y%m%dT%H%M%S")))
    a = ap.parse_args(argv)
    want = {w.strip() for w in a.only.split(",") if w.strip()}
    todo = [s for s in SCENES if not want or s[0] in want or s[0].split("__", 1)[1] in want]
    if want and len(todo) != len(want):
        print("REFUSED: unknown keeper(s): %s" % sorted(want - {s[0] for s in todo} - {s[0].split("__", 1)[1] for s in todo}))
        return 3
    from rimbridge_client import RimBridge, resolve_endpoint
    host, port, token = resolve_endpoint()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    results = []
    with RimBridge(host=host, port=port, token=token) as b:
        g = Game(b, saves_dir())
        try:
            for suffix, scene, ticks in todo:
                try:
                    rec = run_one(g, suffix, scene, ticks, verdict=not a.no_verdict)
                except Exception as e:                   # noqa: BLE001 - one keeper's fault is its line, the rest go on
                    rec = {"keeper": PREFIX + suffix, "scene": scene, "result": "ERROR",
                           "error": "%s: %s" % (type(e).__name__, str(e)[:400])}
                results.append(rec)
                print("KEEPER " + json.dumps(rec), flush=True)
                with open(a.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
        finally:
            try:
                g.call("jawa/calm_profile", action="leave", driver=DRIVER)
            except Exception:                            # noqa: BLE001 - the lease ends it anyway
                pass
    kept = sum(1 for r in results if r.get("result") == "KEPT")
    print("SUMMARY %d of %d keepers KEPT on a quiet reading -> %s" % (kept, len(results), a.out))
    for r in results:
        if r.get("result") != "KEPT":
            print("  %s %s %s" % (r["keeper"], r.get("result"), json.dumps({k: r.get(k) for k in ("before", "after", "staged",
                                                                                                  "error") if r.get(k)})[:500]))
    return 0 if kept == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
