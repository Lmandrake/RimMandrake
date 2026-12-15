"""Sitting observer for DirectSun (2026-12-14): runs the pipeline's own command, range_live.py rehearse DirectSun --scene S,
and watches it. It changes no mod, scene, test or pipeline file; it wraps two calls in memory:

  scene_modcheck.read_chain      -> per run: wall time, bridge-split delta, components
  scene_modcheck.RangeBridge     -> at the first clock advance after the run has placed things (build, roof, plants,
                                    pawns) AND its cast stands on the current map (keeper_check.not_placed: the scene's
                                    keeper contract, or a player pawn): pause, camera, capture, keeper save, then the
                                    advance goes on. Not yet placed: nothing is saved, and the next placing call arms the
                                    next advance again. The written keeper is checked (keeper_check.guard): EMPTY or
                                    DIRTY renames it REFUSED_<ANSWER>_<name>; EMPTY arms the next placement again.

Usage (under Windows python from the clone root):
  python.exe Transient/ds_observer.py <scenario> <index> <outdir> [--game Steve3] [--no-keep]
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for p in (ROOT / "src/RimMandrake/Utils", ROOT / "src/RimMandrake/rimflow", ROOT / "src/RimMandrake/CreatureBehaviors"):
    sys.path.insert(0, str(p))
import scene_modcheck as M          # noqa: E402
import rimbridge_client as RC       # noqa: E402
import keeper_check as KC           # noqa: E402

BUILD_TOOLS = ("jawa/build_batch", "jawa/set_roof_batch", "jawa/set_plants", "jawa/spawn_pawn", "jawa/spawn_batch",
               "jawa/set_terrain_batch")
CELL = re.compile(r"(\d+),(\d+)")

scenario, index, outdir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
game = "Steve3"
keep = True
args = sys.argv[4:]
if "--game" in args:
    game = args[args.index("--game") + 1]
any_adv = args[args.index("--any-advance-runs") + 1].split(",") if "--any-advance-runs" in args else []
speed = "Normal"
if "--speed" in args:
    speed = args[args.index("--speed") + 1]
if "--no-keep" in args:
    keep = False
outdir.mkdir(parents=True, exist_ok=True)
LOG = outdir / ("observer_%s.jsonl" % scenario)


def note(row):
    row["at"] = time.strftime("%H:%M:%S")
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, default=str) + "\n")
    print("OBSERVER " + json.dumps(row, default=str)[:600], flush=True)


ACC = {"load": 0.0, "ticks": 0.0, "reads": 0.0, "other": 0.0, "keeper_pause": 0.0}
LOAD_TOOLS = ("rimworld/save_game", "rimworld/load_game_ready", "rimworld/load_game", "jawa/world_tile_map_generate",
              "jawa/map_drop", "jawa/world_commit", "jawa/world_tile_set")
CALLS = {}


def classify(tool, args_):
    if tool in LOAD_TOOLS:
        return "load"
    leaf = tool.split("/", 1)[-1]
    if leaf.startswith(RC.READ_ONLY_PREFIXES) or tool in RC.READ_ONLY_TOOLS or tool in ("jawa/static_call",):
        return "reads"
    return "other"


def split_now():
    return dict(ACC)


class H(object):
    run = None
    t0 = 0.0
    split0 = None
    placed = False
    keeper = False
    cells = []
    bridge = None
    adv_n = 0
    calls0 = {}
    adv_ticks = 0


def snapshot(bridge, ticks_next, label=""):
    """Pause, frame, capture, save. Never raises into the chain."""
    s = bridge.s
    look = s._look
    run = H.run
    rec = {"ev": "keeper" + label, "run": run, "advance_next": ticks_next}
    t = time.time()
    try:
        look("rimworld/pause_game", pause=True)
        c1 = (look("jawa/time_clock") or {}).get("ticksGame")
        mi = look("jawa/map_info") or {}
        rec.update(tick=c1, map=mi.get("mapId"), size=[mi.get("sizeX"), mi.get("sizeZ")], tile=mi.get("tile"),
                   biome=mi.get("biome"))
        zoom = 18.0
        if H.cells:
            xs, zs = sorted(c[0] for c in H.cells), sorted(c[1] for c in H.cells)
            cx, cz = xs[len(xs) // 2], zs[len(zs) // 2]
            span = max(xs[-1] - xs[0], zs[-1] - zs[0])
            zoom = 14.0 if span <= 14 else 18.0 if span <= 26 else 24.0
            rec["cells_sample"] = H.cells[:16]
        else:
            cx, cz = (mi.get("sizeX") or 120) // 2, (mi.get("sizeZ") or 120) // 2
        rec["focus_cell"] = [cx, cz]
        rec["n_cells"] = len(H.cells)
        for tool, kw in (("jawa/set_fog", dict(action="unfogAll")), ("jawa/clear_ui", {}),
                         ("rimworld/jump_camera_to_cell", dict(x=cx, z=cz)),
                         ("rimworld/set_camera_zoom", dict(rootSize=zoom))):
            try:
                r = look(tool, **kw)
                if isinstance(r, dict) and r.get("success") is False:
                    rec.setdefault("step_faults", []).append("%s: %s" % (tool, str(r.get("message") or r)[:160]))
            except Exception as e:  # noqa: BLE001
                rec.setdefault("step_faults", []).append("%s: %s" % (tool, str(e)[:160]))
        try:
            sys.path.insert(0, str(ROOT / "src/RimMandrake/Utils/rimbench"))
            import shotsettle
            shot = shotsettle.settled_shot(lambda tool, **kw: look(tool, **kw), "SITTING_DirectSun_%s_%s%s" % (index, run, label), True)
            rec["shot_game_path"] = shot.get("path")
            gp = str(shot.get("path") or "")
            if RC.WSL and len(gp) > 2 and gp[1] == ":":
                shot["path"] = "/mnt/" + gp[0].lower() + gp[2:].replace("\\", "/")
            dst = outdir / ("%s%s_%s.png" % (run, label, "play_zoom"))
            try:
                shutil.copy(shot["path"], dst)
                rec["capture"] = str(dst)
            except Exception as e:  # noqa: BLE001
                rec["capture_copy_fault"] = str(e)[:200]
            cam = look("rimworld/get_camera_state") or {}
            rec["camera_root"] = cam.get("rootSize")
        except Exception as e:  # noqa: BLE001
            rec["capture_fault"] = "%s: %s" % (type(e).__name__, str(e)[:300])
        if keep:
            name = keeper_name(run, label)
            rec["save_name"] = name
            import range_saves
            # the scene's quiet profile leaves for the save and the range arms it again (RangeBridge.rearm_quiet; the
            # end-state keeper has no RangeBridge, so its calm stays armed), and no forced weather is in the bytes
            k = KC.save_keeper(look, name, os.path.join(str(range_saves.game_saves_dir(game)), name + ".rws"),
                               rearm=getattr(bridge, "rearm_quiet", None), session=s, root=ROOT)
            rec.update(save_reply=str(k["reply"])[:300], calm=k["calm"], weather_aside=k["aside"],
                       weather_put_back=k["put_back"])
            v = k.get("verdict")
            if v:
                rec.update(check=v["answer"], check_line=v["line"], save_path=v["path"])
                if v["answer"] == KC.EMPTY and not label:
                    H.keeper = H.placed = False      # not the scene yet: the next placement arms the next advance
            else:
                rec["check"] = "UNREAD: the save call did not answer success"
            c2 = (look("jawa/time_clock") or {}).get("ticksGame")
            rec["ticks_after_save"] = c2
    except Exception as e:  # noqa: BLE001
        rec["fault"] = "%s: %s" % (type(e).__name__, str(e)[:300])
    rec["took_s"] = round(time.time() - t, 1)
    note(rec)


orig_route = M.RangeBridge._route
orig_advance = M.RangeBridge.advance
orig_read_chain = M.read_chain


def route(self, tool, args_):
    t0 = time.time()
    try:
        return route_inner(self, tool, args_)
    finally:
        if tool != "jawa/safe_advance":
            k = classify(tool, args_)
            ACC[k] += time.time() - t0
            CALLS[tool] = CALLS.get(tool, 0) + 1


def route_inner(self, tool, args_):
    if H.run and not H.keeper and tool in BUILD_TOOLS:
        H.placed = True
        for key in ("ops", "cell", "x"):
            v = (args_ or {}).get(key)
            if isinstance(v, str):
                for m in list(CELL.finditer(v))[:40]:
                    H.cells.append((int(m.group(1)), int(m.group(2))))
        if tool in ("jawa/spawn_pawn",) and (args_ or {}).get("x") is not None and (args_ or {}).get("z") is not None:
            H.cells.append((int(args_["x"]), int(args_["z"])))
    return orig_route(self, tool, args_)


def keeper_name(run, label=""):
    return "SITTING_DirectSun_%s_%s_%s%s" % (index, scenario, run[len("scene_"):], label)


def advance(self, ticks):
    if H.run and (H.placed or H.run in any_adv) and not H.keeper:
        tk = time.time()
        missing = [] if H.run in any_adv else KC.not_placed(lambda tool, **kw: self.s._look(tool, **kw),
                                                            KC.contract_for(keeper_name(H.run), ROOT)[1])
        if missing:
            H.placed = False                    # ask again after the next placing call, never at every advance
            note({"ev": "keeper_wait", "run": H.run, "not_placed": missing})
        else:
            H.keeper = True
            snapshot(self, ticks)
        ACC["keeper_pause"] = ACC.get("keeper_pause", 0.0) + time.time() - tk
    t0 = time.time()
    out = orig_advance(self, ticks)
    ACC["ticks"] += time.time() - t0
    if H.run:
        H.adv_n += 1
        H.adv_ticks += int((out or {}).get("executed") or 0)
    return out


def read_chain(validation, session, staged, live=False, confine_to=None):
    H.run = staged.get("chain")
    H.t0 = time.time()
    H.split0 = split_now()
    H.placed, H.keeper, H.cells = False, False, []
    H.adv_n, H.adv_ticks = 0, 0
    H.calls0 = dict(CALLS)
    note({"ev": "run_start", "run": H.run})
    out = None
    try:
        out = orig_read_chain(validation, session, staged, live=live, confine_to=confine_to)
        return out
    finally:
        s1 = split_now()
        wall = time.time() - H.t0
        kept0 = H.keeper
        if not H.keeper and keep:
            class _B(object):
                pass
            b = _B()
            b.s = session
            H.keeper = True
            snapshot(b, 0, label="_END_STATE")
        d = {k: round(s1[k] - H.split0[k], 1) for k in s1}
        d["wall"] = round(wall, 1)
        d["outside"] = round(wall - sum(v for k, v in d.items() if k != "wall"), 1)
        d["calls"] = {k: CALLS.get(k, 0) - H.calls0.get(k, 0) for k in CALLS if CALLS.get(k, 0) - H.calls0.get(k, 0)}
        comps = [(c["name"], c["verdict"], str(c["detail"])[:240]) for c in ((out or {}).get("components") or [])]
        note({"ev": "run_end", "run": H.run, "split_s": d, "kept": kept0, "end_state_saved": (not kept0) and keep, "components": comps,
              "advance_calls": H.adv_n, "advanced_ticks": H.adv_ticks, "maps_made": (out or {}).get("maps_made"), "reloads": (out or {}).get("reloads"),
              "live_calls": (out or {}).get("live_calls")})
        H.run = None


M.RangeBridge._route = route
M.RangeBridge.advance = advance
M.read_chain = read_chain

import range_live  # noqa: E402

t_all = time.time()
note({"ev": "start", "scenario": scenario, "game": game, "keep": keep, "speed": speed})
rc = range_live.main(["rehearse", "DirectSun", "--game", game, "--scene", scenario] + (["--speed", speed] if speed != "Normal" else []))
note({"ev": "end", "rc": rc, "wall_s": round(time.time() - t_all, 1), "split_total": split_now()})
sys.exit(rc)
