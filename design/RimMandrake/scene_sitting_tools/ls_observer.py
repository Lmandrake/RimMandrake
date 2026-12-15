"""Sitting observer for LeaningScrub (2026-12-14): runs the pipeline's own command, range_live.py rehearse LeaningScrub, and
watches it. It changes no mod, scene, test or pipeline file; it wraps three calls of range_live._SingleMapDriver in memory:

  stage(scene, bay)  -> wall time of each scene's staging
  save(name)         -> wall time of the range save
  read(scene, staged)-> BEFORE the read: pause, camera on the scene's bay, capture, keeper save; then the read goes on;
                        per scene: wall time and split (load / clock / reads / other / outside). The written keeper is
                        checked (keeper_check.guard): EMPTY or DIRTY renames it REFUSED_<ANSWER>_<name>, so no tool loads
                        it as the scene.

Usage (WSL python3 from the clone root):
  python3 Transient/ls_observer.py <outdir> [--game Steve3] [--speed Superfast] [--no-keep] [--scene <scene>] [--read-only <scene>] [--rebuild <reason> --evidence <text>]
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for p in (ROOT / "src/RimMandrake/Utils", ROOT / "src/RimMandrake/rimflow", ROOT / "src/RimMandrake/LeaningScrub"):
    sys.path.insert(0, str(p))
import rimbridge_client as RC       # noqa: E402
import keeper_check as KC           # noqa: E402

outdir = Path(sys.argv[1])
args = sys.argv[2:]
game = args[args.index("--game") + 1] if "--game" in args else "Steve3"
speed = args[args.index("--speed") + 1] if "--speed" in args else "Normal"
keep = "--no-keep" not in args
only_scene = args[args.index("--scene") + 1] if "--scene" in args else None
read_only = args[args.index("--read-only") + 1] if "--read-only" in args else None
rebuild = (args[args.index("--rebuild") + 1], args[args.index("--evidence") + 1]) if "--rebuild" in args else None
outdir.mkdir(parents=True, exist_ok=True)
LOG = outdir / ("observer_leaningscrub_%s.jsonl" % only_scene if only_scene else ("observer_leaningscrub_read_only_%s.jsonl" % read_only if read_only else "observer_leaningscrub.jsonl"))
ORDER = ["weather_plain", "home_routes_expedition", "vine_rooms", "runway_ecology", "sweetline_economy",
         "fire_accountability", "loaded_colony"]


def note(row):
    row["at"] = time.strftime("%H:%M:%S")
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, default=str) + "\n")
    print("OBSERVER " + json.dumps(row, default=str)[:700], flush=True)


ACC = {"load": 0.0, "ticks": 0.0, "reads": 0.0, "other": 0.0, "keeper_pause": 0.0}
CALLS = {}
LOAD_TOOLS = ("rimworld/save_game", "rimworld/load_game_ready", "rimworld/load_game", "jawa/world_tile_map_generate",
              "jawa/map_drop", "jawa/world_commit", "jawa/world_tile_set")


def classify(tool):
    if tool in LOAD_TOOLS:
        return "load"
    leaf = tool.split("/", 1)[-1]
    if leaf.startswith(RC.READ_ONLY_PREFIXES) or tool in RC.READ_ONLY_TOOLS or tool == "jawa/static_call":
        return "reads"
    return "other"


RUN = {"depth": 0, "nested": 0.0}


def timed_look(orig):
    def look(tool, **kw):
        t0 = time.time()
        try:
            return orig(tool, **kw)
        finally:
            dt = time.time() - t0
            ACC[classify(tool)] += dt
            if RUN["depth"]:
                RUN["nested"] += dt
            CALLS[tool] = CALLS.get(tool, 0) + 1
    return look


def timed_run(orig):
    def run(*a, **kw):
        t0 = time.time()
        RUN["depth"] += 1
        n0 = RUN["nested"]
        try:
            return orig(*a, **kw)
        finally:
            RUN["depth"] -= 1
            ACC["ticks"] += (time.time() - t0) - (RUN["nested"] - n0)
    return run


def snapshot(driver, scene, index):
    s = driver.s
    look = s._look
    name = scene["name"]
    rec = {"ev": "keeper", "scene": name, "index": index}
    t = time.time()
    try:
        look("rimworld/pause_game", pause=True)
        mi = look("jawa/map_info") or {}
        rec.update(tick=(look("jawa/time_clock") or {}).get("ticksGame"), map=mi.get("mapId"),
                   size=[mi.get("sizeX"), mi.get("sizeZ")], tile=mi.get("tile"), biome=mi.get("biome"))
        bay = (getattr(driver, "bays", None) or {}).get(name) or {}
        rect = bay.get("rect")
        rec["bay_rect"] = rect
        if rect:
            cx, cz = rect[0] + rect[2] // 2, rect[1] + rect[3] // 2
            zoom = 24.0
        else:
            cx, cz, zoom = (mi.get("sizeX") or 250) // 2, (mi.get("sizeZ") or 250) // 2, 24.0
        rec["focus_cell"] = [cx, cz]
        for tool, kw in (("jawa/set_fog", dict(action="unfogAll")), ("jawa/clear_ui", {}),
                         ("rimworld/jump_camera_to_cell", dict(x=cx, z=cz)), ("rimworld/set_camera_zoom", dict(rootSize=zoom))):
            try:
                r = look(tool, **kw)
                if isinstance(r, dict) and r.get("success") is False:
                    rec.setdefault("step_faults", []).append("%s: %s" % (tool, str(r.get("message") or r)[:160]))
            except Exception as e:  # noqa: BLE001
                rec.setdefault("step_faults", []).append("%s: %s" % (tool, str(e)[:160]))
        try:
            sys.path.insert(0, str(ROOT / "src/RimMandrake/Utils/rimbench"))
            import shotsettle
            shot = shotsettle.settled_shot(lambda tool, **kw: look(tool, **kw), "SITTING_LeaningScrub_%d_%s" % (index, name), True)
            gp = str(shot.get("path") or "")
            rec["shot_game_path"] = gp
            if len(gp) > 2 and gp[1] == ":":
                gp = "/mnt/" + gp[0].lower() + gp[2:].replace("\\", "/")
            dst = outdir / ("%s_play_zoom.png" % name)
            try:
                shutil.copy(gp, dst)
                rec["capture"] = str(dst)
            except Exception as e:  # noqa: BLE001
                rec["capture_copy_fault"] = str(e)[:200]
            rec["camera_root"] = (look("rimworld/get_camera_state") or {}).get("rootSize")
        except Exception as e:  # noqa: BLE001
            rec["capture_fault"] = "%s: %s" % (type(e).__name__, str(e)[:300])
        if keep:
            save = "SITTING_LeaningScrub_%d_%s" % (index, name)
            rec["save_name"] = save
            import range_saves
            # the range's quiet profile leaves for the save and the range arms it again (driver.quiet), and no forced
            # weather is in the bytes (keeper_check.save_keeper)
            k = KC.save_keeper(look, save, os.path.join(str(range_saves.game_saves_dir(game)), save + ".rws"),
                               rearm=lambda: driver.quiet(scene), session=s, root=ROOT)
            rec.update(save_reply=str(k["reply"])[:300], calm=k["calm"], weather_aside=k["aside"],
                       weather_put_back=k["put_back"])
            v = k.get("verdict")
            if v:
                rec.update(check=v["answer"], check_line=v["line"], save_path=v["path"])
            else:
                rec["check"] = "UNREAD: the save call did not answer success"
            rec["ticks_after_save"] = (look("jawa/time_clock") or {}).get("ticksGame")
    except Exception as e:  # noqa: BLE001
        rec["fault"] = "%s: %s" % (type(e).__name__, str(e)[:300])
    rec["took_s"] = round(time.time() - t, 1)
    ACC["keeper_pause"] += time.time() - t
    note(rec)


import range_live as RL  # noqa: E402

orig_stage, orig_read, orig_save = RL._SingleMapDriver.stage, RL._SingleMapDriver.read, RL._SingleMapDriver.save
STAGE_T = {}
READ_N = [0]


def stage(self, scene, bay):
    t0 = time.time()
    s0 = dict(ACC)
    if not getattr(self.s, "_obs_timed", False):
        self.s._look = timed_look(self.s._look)
        self.s.run = timed_run(self.s.run)
        self.s._obs_timed = True
    note({"ev": "stage_start", "scene": scene["name"]})
    try:
        return orig_stage(self, scene, bay)
    finally:
        d = {k: round(ACC[k] - s0[k], 1) for k in ACC}
        d["wall"] = round(time.time() - t0, 1)
        d["outside"] = round(d["wall"] - sum(v for k, v in d.items() if k != "wall"), 1)
        note({"ev": "stage_end", "scene": scene["name"], "split_s": d})


def save(self, name):
    t0 = time.time()
    note({"ev": "range_save_start", "save": name})
    try:
        return orig_save(self, name)
    finally:
        note({"ev": "range_save_end", "save": name, "took_s": round(time.time() - t0, 1)})


def read(self, scene, staged):
    if not getattr(self.s, "_obs_timed", False):
        self.s._look = timed_look(self.s._look)
        self.s.run = timed_run(self.s.run)
        self.s._obs_timed = True
    READ_N[0] += 1
    name = scene["name"]
    if read_only and name != read_only:
        note({"ev": "read_skipped", "scene": name, "why": "this run stages every scene and reads only %s" % read_only})
        return {}
    index = ORDER.index(name) + 1 if name in ORDER else 90 + READ_N[0]
    t0 = time.time()
    snapshot(self, scene, index)
    t1 = time.time()
    s0 = dict(ACC)
    out, err = None, None
    note({"ev": "read_start", "scene": name})
    try:
        out = orig_read(self, scene, staged)
        return out
    except BaseException as e:  # noqa: BLE001
        err = "%s: %s" % (type(e).__name__, str(e)[:300])
        raise
    finally:
        d = {k: round(ACC[k] - s0[k], 1) for k in ACC}
        d["wall"] = round(time.time() - t1, 1)
        d["outside"] = round(d["wall"] - sum(v for k, v in d.items() if k not in ("wall", "keeper_pause")), 1)
        rows = {}
        if isinstance(out, dict):
            for bar, r in out.items():
                rows[bar] = (r.get("value") if isinstance(r, dict) else str(r)[:40])
        note({"ev": "read_end", "scene": name, "split_s": d, "error": err, "readings": rows})


RL._SingleMapDriver.stage = stage
RL._SingleMapDriver.read = read
RL._SingleMapDriver.save = save

t_all = time.time()
note({"ev": "start", "game": game, "speed": speed, "keep": keep})
rc = RL.main(["rehearse", "LeaningScrub", "--game", game] + (["--speed", speed] if speed != "Normal" else []) + (["--scene", only_scene] if only_scene else []) + (["--rebuild", rebuild[0], "--evidence", rebuild[1]] if rebuild else []))
note({"ev": "end", "rc": rc, "wall_s": round(time.time() - t_all, 1)})
sys.exit(rc)
