#!/usr/bin/env python3
"""stage_review.py -- one-shot CLEAN STAGING of a live map for visual review.

The job this exists for: put a biome / roster / structure in front of the owner
as a screenshot that shows the THING and nothing that fights it -- no hostiles
mid-slaughter, no rock or ruins the subject spawned inside, no midnight murk, no
debug log window over the subject. Every one of those has ruined a review shot.

It composes tools that already exist (nothing here is new engine capability):
  jawa/list_pawns + T:Damage To Death   -> remove hostiles first
  jawa/list_things + jawa/destroy_batch -> clear chunks (only) / filth / (opt) buildings
  rimworld/get_cell_info                 -> VERIFY each spawn cell is open+right terrain
  jawa/spawn_pawn faction:"none"         -> WILD subjects (no combat, no fleeing)
  jawa/glow_at + jawa/time_set_ticks     -> a local hour in 10-14 h, read back
  jawa/weather_set + step_game_ticks     -> clear weather, then signature weather
  jawa/set_fog unfog                     -> a subject in unseen fog photographs as nothing
  jawa/clear_ui + rimworld/frame_cell_rect + take_screenshot
  rimworld/save_game                     -> a keeper the owner can walk later

🔴 Run with python.exe from WSL (the bridge binds Windows loopback). Read
   skills/rimworld-live-review/SKILL.md before using this -- it explains WHY each
   step is here and when to reach for the manual path instead.

Everything is read back. `success:true` is never taken as proof (that law is the
whole reason this project's bridge tooling exists).

Usage:
  # stage a roster of wild animals on verified-open grass, midday, and shoot:
  python.exe stage_review.py --map 1 \
      --clear chunks,filth --kill-hostiles \
      --spawn "RM_FireHawk:2,AA_Barbslinger:1,Anooba:2,Gizka:2" \
      --at 85,205 --spread 6 \
      --frame 60,190,120,40 --daylight --shot pyrelands_animals \
      --save PYRELANDS_REVIEW

  # just clean + reframe + shoot an already-staged scene:
  python.exe stage_review.py --map 1 --frame 40,40,80,80 --shot foo

  # signature-weather second pass (no respawn):
  python.exe stage_review.py --map 1 --weather RM_FE_Weather_AshFall \
      --settle 4000 --frame 60,190,120,40 --shot pyrelands_ashfall
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rimbridge_client import RimBridge, resolve_endpoint
from game_paths import LOCALLOW
import scene_cast    # noqa: E402  the fixed cast of prep_worker
import wrapup_debt   # a stage that dies half-done is on the wrap-up's register (AGENT_WRAPUP_ENFORCE_ASKING_NEVER_WORKED)

SCREENSHOT_DIR = os.path.join(LOCALLOW, "Screenshots")


def connect():
    host, port, token = resolve_endpoint()
    return RimBridge(host=host, port=port, token=token).connect()


def ensure_map(rb, map_id):
    """Make map_id current AND confirm it -- set_current_map refuses an unknown
    id and lists what IS loaded, so a wrong id fails loud instead of shooting the
    wrong map."""
    if map_id is None:
        return rb.call("jawa/map_info", {})
    s = rb.call("jawa/set_current_map", {"mapId": int(map_id)})
    if not s.get("success"):
        sys.exit("set_current_map(%s) refused: %s\n  loaded: %s"
                 % (map_id, s.get("message"), s.get("details")))
    return rb.call("jawa/map_info", {})


def pause(rb):
    """Stage and shoot PAUSED. An unpaused map resolves combat, wanders animals
    out of frame, and burns daylight while you read a screenshot."""
    rb.call("rimworld/set_time_speed", {"speed": 0})
    a = rb.call("rimworld/get_game_info", {}).get("ticksGame")
    time.sleep(1.5)
    b = rb.call("rimworld/get_game_info", {}).get("ticksGame")
    return a == b  # equal => genuinely paused (set_time_speed can lie)


def kill_hostiles(rb, rounds=6):
    """Remove EVERYTHING hostile, so nothing starts a fight when time moves. Do
    this BEFORE spawning subjects, so a stray unpause can't wipe the scene.

    Two hard-won details (owner caught both, 2026-09-17):
      * The pawn id field from jawa/list_pawns is `id`, NOT `thingId` (that key is
        null) -- passing thingId killed nothing.
      * `T: Damage To Death` only targets PLAYER colonists; hostiles can't be
        reached that way. `jawa/damage {thingId:<id>, damageDef:"Bomb", amount}`
        works on ANY faction. (Yes, the param is named thingId but wants the `id`.)
      * Use the `hostile` boolean, not a faction-name guess -- "PirateYttakin",
        "Ohnaka Gang" etc. are hostile and no substring catches them all.
    Tough targets (mechanoids) survive one bomb, so sweep until the count is
    stable at 0. Player colonists and wild animals are never touched."""
    removed = 0
    for _ in range(rounds):
        lp = rb.call("jawa/list_pawns", {"limit": 300})
        h = [p for p in lp.get("pawns", []) if p.get("hostile")]
        if not h:
            break
        for p in h:
            r = rb.call("jawa/damage",
                        {"thingId": p.get("id"), "damageDef": "Bomb", "amount": 9999})
            removed += 1 if r.get("success") else 0
    # read back: how many hostiles remain (0 is the target)
    lp = rb.call("jawa/list_pawns", {"limit": 300})
    left = len([p for p in lp.get("pawns", []) if p.get("hostile")])
    return {"damage_calls": removed, "hostiles_left": left}


def prep_worker(rb, x, z, name=None):
    """When a colonist must DO a job for a test (build, haul, operate), the job
    silently never happens unless the pawn can actually reach and perform it.
    Owner's checklist, 2026-09-17: put a HEALTHY, fully-satisfied colonist right
    next to the job, and clear hostiles for the duration. The colonist is the
    fixed cast (scene_cast.fix), never a random one. This satisfies needs
    and heals so the pawn works instead of collapsing, fleeing, or breaking.

    Returns the pawn id staged, or None if no colonist found."""
    # spawn a fresh healthy colonist AT the job cell so distance never stalls it; stage THAT pawn
    sr = rb.call("jawa/spawn_pawn", {"kindDef": "Colonist", "x": int(x), "z": int(z),
                                     "count": 1, "faction": "player"})
    if not (isinstance(sr, dict) and sr.get("success")):
        raise RuntimeError("prep_worker: spawn_pawn failed: %s" % str(sr))
    row = (sr.get("pawns") or [{}])[0]
    pid = row.get("id")
    if not pid:
        raise RuntimeError("prep_worker: spawn_pawn returned no pawn id: %s" % str(sr))
    # the fixed cast: a random colonist's backstory, age or traits can disable the job (Hauling, Plants), and the job
    # then silently never happens. scene_cast.fix raises CastFault (a RuntimeError) when a work type stays disabled.
    scene_cast.fix(lambda tool, **a: rb.call(tool, a), pid)
    # whole-body heal (healAll; 'restore' with no bodyPart is always refused). Check the reply.
    # The pawn tools key on `pawn`, not thingId.
    hr = rb.call("jawa/pawn_health", {"pawn": pid, "action": "healAll", "confirmDestructive": True})
    if not (isinstance(hr, dict) and hr.get("success")):
        raise RuntimeError("pawn_health healAll failed: %s" % str(hr))
    # top up every need (food, rest, recreation, mood inputs)
    rr = rb.call("jawa/pawn_refresh_needs", {"pawn": pid})
    if not (isinstance(rr, dict) and rr.get("success")):
        raise RuntimeError("pawn_refresh_needs failed: %s" % str(rr))
    for need in ("Food", "Rest", "Joy", "Comfort", "Beauty", "Outdoors"):
        nr = rb.call("jawa/pawn_need", {"pawn": pid, "action": "need", "need": need, "level": 1.0})
        if not (isinstance(nr, dict) and nr.get("success")):
            print("  WARNING: pawn_need %s not set: %s" % (need, str(nr)), file=sys.stderr)
    return pid


def clear(rb, kinds, rect):
    """kinds: subset of {chunks,filth,buildings,plants,items}. rect 'x,z,w,h' or
    None for whole map. `chunks` takes chunks only; `items` takes every loose item. Buildings/structures are cleared only when asked -- that
    is the destructive one, and the point of clearing before a structure test is
    to stop the map's own ruins interacting with what you build."""
    catmap = {"filth": "Filth", "items": "Item", "buildings": "Building", "plants": "Plant"}
    rects = rect or "0,0,250,250"
    out = {}
    for k in kinds:
        if k == "chunks":
            out[k] = clear_chunks(rb, rect)
            continue
        cat = catmap.get(k)
        if not cat:
            continue
        d = rb.call("jawa/destroy_batch", {"rects": rects, "categories": cat})
        out[k] = d.get("destroyed", d.get("message"))
    return out


def _list_group(rb, group, rect):
    p = {"group": group, "limit": 100000}
    if rect:
        p["rect"] = rect
    r = rb.call("jawa/list_things", p)
    if not (isinstance(r, dict) and r.get("success")) or r.get("isCompleteList") is False:
        raise RuntimeError("list_things group=%s unreadable or cut short: %s" % (group, str(r)[:300]))  # cut-ok: exception message
    return r.get("things") or []


def clear_chunks(rb, rect=None):
    """Destroy loose rock and slag chunks, and nothing else, with a read-back.

    destroy_batch filters by category, and a chunk's category is Item, so it is asked for the chunk's own cells only. A
    cell that also holds another item is left alone (its chunk stays, and the report counts it)."""
    chunks = _list_group(rb, "Chunk", rect)
    if not chunks:
        return {"destroyed": 0, "left_beside_items": 0}
    ids = {t["id"] for t in chunks}
    # every other loose item: HaulableEver holds items, chunks and corpses
    shared = {(t["x"], t["z"]) for t in _list_group(rb, "HaulableEver", rect) if t["id"] not in ids}
    cells = sorted({(t["x"], t["z"]) for t in chunks} - shared)
    for i in range(0, len(cells), 4000):     # destroy_batch takes at most 4096 rects
        d = rb.call("jawa/destroy_batch", {"rects": ";".join("%d,%d" % c for c in cells[i:i + 4000]), "categories": "Item"})
        if not d.get("success"):
            raise RuntimeError("destroy_batch on chunk cells failed: %s" % d.get("message"))
    left = _list_group(rb, "Chunk", rect)
    stuck = [t for t in left if (t["x"], t["z"]) not in shared]
    if stuck:
        raise RuntimeError("%d chunk(s) survived the clear, e.g. %s" % (len(stuck), str(stuck[0])[:200]))  # cut-ok: exception message
    return {"destroyed": len(chunks) - len(left), "left_beside_items": len(left)}


def cell_open(rb, x, z, want_terrain_prefix=None):
    """A subject spawned into rock/wall/water is the #1 review-shot defect. Verify
    the cell is walkable-ish and (optionally) on the terrain family you want."""
    gr = rb.call("rimworld/get_cell_info", {"x": int(x), "z": int(z)})
    if not isinstance(gr, dict) or not gr.get("cell"):
        # an unreadable cell is NOT an open cell (empty dict used to read as open grass)
        raise RuntimeError("get_cell_info(%s,%s) unreadable: %s" % (x, z, str(gr)))
    ci = gr["cell"]
    terr = ci.get("terrainDefName", "")
    things = ci.get("things") or []
    blocked = any((t.get("category") in ("Building",)) or ("Wall" in str(t.get("defName", "")))
                  for t in things)
    # Water/bare-Rock terrain blocks a spawn; a walkable "_Rough" floor of the
    # same stone (Marble_Rough etc.) does not. This used to be a dead `if ...:
    # pass` that computed the condition and threw it away, so every non-water
    # Rock terrain silently passed as open — exactly the "#1 review-shot
    # defect" this function exists to catch. Fixed 2026-09-24 (wave 40).
    impassable_terrain = ("Water" in terr or "Rock" in terr
                          or (terr.endswith("_Rough") is False and "Marble" in terr))
    if want_terrain_prefix and not terr.startswith(tuple(want_terrain_prefix.split(","))):
        return False, terr
    return (not blocked and not impassable_terrain), terr


def find_open_grid(rb, cx, cz, n, spread, terrain_prefix):
    """Return n verified-open cells near (cx,cz). Walks an outward ring so the
    subjects cluster tightly in one photogenic patch instead of a fixed row that
    can cross rock/gravel/buildings (the row was exactly the bug)."""
    got = []
    r = 0
    while len(got) < n and r <= spread + 12:
        for dx in range(-r, r + 1):
            for dz in (-r, r) if r else (0,):
                x, z = cx + dx * spread // max(1, r or 1), cz + dz
                ok, _ = cell_open(rb, x, z, terrain_prefix)
                if ok and (x, z) not in got:
                    got.append((x, z))
                    if len(got) >= n:
                        return got
        r += 1
    # simple fallback: straight scan
    x = cx
    while len(got) < n and x < cx + 60:
        ok, _ = cell_open(rb, x, cz, terrain_prefix)
        if ok:
            got.append((x, cz))
        x += 2
    return got


def spawn_roster(rb, roster, at, spread, terrain_prefix, layout="grid"):
    """roster: [(kind,count)]. Spawn WILD (faction 'none') so nothing fights or
    flees.

    layout decides spacing, and the choice is an ART vs VIBE tradeoff (owner,
    2026-09-17): a tight cluster reads as "a herd in the biome" but tall pawns
    overlap and hide each other, so it is wrong for judging one creature's art.
      grid    -> each kind on its own well-spaced cell (default). Legible for
                 per-creature art review; --spread is the gap between kinds.
      cluster -> one anchor cell, counts pop out around it. Dense herd vibe,
                 crowded for tall pawns.
    Each target cell is verified open+right-terrain first; a subject in rock is
    the defect this whole helper exists to stop."""
    cx, cz = at
    results = []
    if layout == "cluster":
        ok, terr = cell_open(rb, cx, cz, terrain_prefix)
        base = (cx, cz) if ok else (find_open_grid(rb, cx, cz, 1, spread, terrain_prefix) or [(cx, cz)])[0]
        for kind, count in roster:
            r = rb.call("jawa/spawn_pawn",
                        {"kindDef": kind, "x": int(base[0]), "z": int(base[1]),
                         "count": int(count), "faction": "none"})
            results.append((kind, base[0], base[1], r.get("success"), str(r.get("message"))[:60]))
        return results
    # grid: spaced row(s), each kind its own verified-open cell
    cells = []
    x = cx
    for _ in range(len(roster)):
        # walk right to the next open cell at least `spread` from the last
        tries = 0
        while tries < 40:
            ok, _t = cell_open(rb, x, cz, terrain_prefix)
            if ok:
                cells.append((x, cz))
                x += spread
                break
            x += 1
            tries += 1
        else:
            cells.append((x, cz))
            x += spread
    for i, (kind, count) in enumerate(roster):
        gx, gz = cells[i]
        r = rb.call("jawa/spawn_pawn",
                    {"kindDef": kind, "x": int(gx), "z": int(gz),
                     "count": int(count), "faction": "none"})
        results.append((kind, gx, gz, r.get("success"), str(r.get("message"))[:60]))
    return results


def face(rb, direction="south", who="all"):
    """Turn pawns to a facing and LOCK it, so they hold the pose against the
    engine while you frame the shot. 'south' faces the CAMERA — the front view
    you want for art review. Without this, subjects face wherever the sim last
    pointed them and you photograph backs and flanks.
    (owner, 2026-09-17: drafting+moving induces facing, but this is the direct
    control — jawa/set_pawn_rotation with debugRotLocked.)"""
    r = rb.call("jawa/set_pawn_rotation",
                {"pawnId": who, "dir": direction, "lockRotation": True})
    return r.get("turned"), r.get("notVisible")


DAY_FROM, DAY_TO = 10.0, 14.0     # the hours whose light shows true colour
TRANSITION_TICKS = 4000           # WeatherManager: a new weather is fully in after 4000 ticks


def local_hour(rb):
    """(local hour, ticksGame) of the current map. Raises when the hour cannot be read: an unread hour is not midday."""
    r = rb.call("jawa/glow_at", {"cells": "0,0"})
    h, t = r.get("hour"), r.get("ticksGame")
    if not r.get("success") or h is None or t is None:
        raise RuntimeError("the local hour cannot be read (jawa/glow_at): %s" % str(r)[:300])  # cut-ok: exception message
    return float(h) % 24, int(t)


def daylight(rb, ticks_after=0):
    """Bring the map to an hour in 10-14 h and read it back -> ticksGame. A map that is there already is left alone.

    ticks_after: ticks the caller will run before its shot (a weather settle). The hour is picked so that those ticks
    still end by 14 h, as far as a start at 10 h allows.

    The clock is JUMPED forward (jawa/time_set_ticks), never stepped, and never set back:
      * from 14 h the next 10 h is 50,000 ticks away, over the 30,000 that an unprotected colony may be stepped;
      * a jump simulates nothing: nobody starves or fights, animals stay where they were spawned, no map is culled;
      * a clock set back freezes the cached sun glow (infrastructure/state/facts/instrument_traps.md).
    The cost: anything dated by an absolute tick (filth, loose ash) ages by the jump, always under a day. A scene whose
    time-dated things are under test sets its clock before the map exists, and does not use this."""
    hour, tick = local_hour(rb)
    last = max(DAY_FROM + 0.5, DAY_TO - ticks_after / 2500.0)
    if DAY_FROM <= hour <= last:
        return tick
    target = min(12.0, (DAY_FROM + last) / 2)
    jump = int(round(((target - hour) % 24) * 2500))
    r = rb.call("jawa/time_set_ticks", {"ticks": tick + jump, "timeException": True,
                                        "why": "stage_review --daylight: %.1f h to %.1f h for a still shot" % (hour, target)})
    if not r.get("success"):
        raise RuntimeError("time_set_ticks refused the jump to %.1f h: %s" % (target, r.get("message")))
    got, new_tick = local_hour(rb)
    if new_tick <= tick:
        raise RuntimeError("the clock did not advance after the jump: %d -> %d" % (tick, new_tick))
    if not DAY_FROM <= got <= last:
        raise RuntimeError("the clock was jumped to %.1f h, but the map reads %.1f h" % (target, got))
    print("  daylight: %.1f h -> %.1f h (jumped %d ticks; time-dated filth and ash aged by that)" % (hour, got, jump))
    return new_tick


def settle_weather(rb, weather, ticks):
    """Force and lock a weather, then run `ticks`. Raises when the weather did not take or the ticks did not run."""
    r = rb.call("jawa/weather_set", {"weather": weather, "lockWeather": True})
    if not r.get("success") or r.get("after", weather) != weather:
        raise RuntimeError("weather_set %s did not take: %s" % (weather, str(r)[:300]))  # cut-ok: exception message
    start = rb.call("rimworld/get_game_info", {}).get("ticksGame")
    stepped = 0
    while stepped < ticks:
        n = min(2000, ticks - stepped)
        try:
            rb.call("rimworld/step_game_ticks", {"ticks": n})
        except Exception as exc:
            print("  WARNING: step_game_ticks failed while settling weather: %s" % exc, file=sys.stderr)
        stepped += n
    ran = rb.call("rimworld/get_game_info", {}).get("ticksGame", 0) - (start or 0)
    if ran < ticks:
        raise RuntimeError("the weather settle ran %d of %d ticks" % (ran, ticks))


def shoot(rb, frame, name):
    """Unfog the frame, drop the UI, frame the rect, capture. clear_ui matters:
    the debug log window sits exactly where the camera centres and eats the shot."""
    if frame:
        x, z, w, h = [int(v) for v in frame.split(",")]
        rb.call("jawa/set_fog", {"action": "unfog",
                                 "rect": "%d,%d,%d,%d" % (max(0, x - 4), max(0, z - 4), w + 8, h + 8)})
        rb.call("jawa/clear_ui", {})
        # jump FIRST (reliable centring), then frame_cell_rect for zoom-to-fit.
        # frame_cell_rect alone has been observed not to move the camera; the
        # explicit jump to the rect centre is the belt to its suspenders.
        rb.call("rimworld/jump_camera_to_cell", {"x": x + w // 2, "z": z + h // 2})
        rb.call("rimworld/frame_cell_rect",
                {"x": x, "z": z, "width": w, "height": h, "paddingCells": 3})
        cam = rb.call("rimworld/get_camera_state", {})
        print("  camera after frame:", cam.get("mapId"), "root", cam.get("rootSize"))
    else:
        rb.call("jawa/clear_ui", {})
    time.sleep(1.0)
    # take_screenshot appends .png itself -- pass a bare name or you get x.png.png
    base = (name or "review")
    if base.lower().endswith(".png"):
        base = base[:-4]
    r = rb.call("rimworld/take_screenshot", {"fileName": base, "suppressMessage": True})
    return r.get("path")


def save_game(rb, name):
    """Keeper save so the owner can WALK the scene later (his 'options as saves'
    ruling). 🔴 stat the Saves folder yourself -- save_game has written the
    CURRENT slot instead of the name given. Confirm a NEW file appeared."""
    r = rb.call("rimworld/save_game", {"saveName": name})
    time.sleep(2.0)  # the write is not instant; a race here read "not verified"
    path = os.path.join(_saves_dir(), name + ".rws")
    exists = os.path.isfile(path)
    size = os.path.getsize(path) if exists else 0
    return {"reported": r.get("path"), "verified": exists and size > 1000,
            "path": path, "sizeBytes": size}


def _saves_dir():
    return os.path.join(LOCALLOW, "Saves")


def parse_roster(s):
    out = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        kind, _, cnt = part.partition(":")
        out.append((kind.strip(), int(cnt) if cnt else 1))
    return out


def stage_debt(args):
    """Owe the stage before the first change -> token, or None when the run changes nothing (reframe and shoot only)."""
    acts = [n for n, on in (("kill-hostiles", args.kill_hostiles), ("clear " + args.clear, args.clear),
                            ("spawn " + args.spawn, args.spawn), ("face " + str(args.face), args.face),
                            ("daylight", args.daylight), ("weather locked " + str(args.weather), args.weather),
                            ("weather locked " + str(args.two_pass), args.two_pass)) if on]
    if not acts:
        return None
    return wrapup_debt.owe("scene", "stage_review map %s: %s" % (args.map, "; ".join(acts)),
                           "the staged map is disposable: drop it or reload; unlock weather with jawa/weather_set")


def main():
    ap = argparse.ArgumentParser(description="Clean-stage a live map for review.")
    ap.add_argument("--map", type=int, default=None, help="Map.uniqueID to make current")
    ap.add_argument("--kill-hostiles", action="store_true")
    ap.add_argument("--clear", default="", help="comma list: chunks,filth,buildings,plants,items "
                    "(chunks: loose rock and slag only; items: every loose item, chunks included)")
    ap.add_argument("--clear-rect", default=None, help="'x,z,w,h' (default whole map)")
    ap.add_argument("--spawn", default="", help="'Kind:count,Kind:count' -- spawned WILD")
    ap.add_argument("--at", default="125,125", help="anchor cell 'x,z' for spawns")
    ap.add_argument("--spread", type=int, default=6, help="spacing between kinds")
    ap.add_argument("--layout", choices=("grid", "cluster"), default="grid",
                    help="grid=spaced, legible for art review (default); cluster=dense herd vibe")
    ap.add_argument("--terrain", default=None, help="require spawn terrain to start with this (e.g. RM_FE_Ground)")
    ap.add_argument("--daylight", action="store_true", help="jump the clock forward to 10-14 h (local hour "
                    "read before and after; nothing is simulated, but filth and ash age by the jump); --two-pass implies it")
    ap.add_argument("--face", default=None, choices=("south", "north", "east", "west"),
                    help="turn+lock ALL spawned pawns to this facing; 'south' faces the camera (front view for art review)")
    ap.add_argument("--weather", default=None, help="force+lock a weather def before shooting "
                    "(with --two-pass: the weather of the first shot, default Clear)")
    ap.add_argument("--settle", type=int, default=0, help="ticks to run after forcing weather (drifts/growth)")
    ap.add_argument("--frame", default=None, help="'x,z,w,h' rect to frame the shot on")
    ap.add_argument("--shot", default=None, help="screenshot base name")
    ap.add_argument("--two-pass", default=None, metavar="WEATHER",
                    help="ruled default capture in ONE call: settle clear weather, jump to 10-14 h, shoot as "
                         "<shot>_clear, then force+settle WEATHER and shoot <shot>_<weather>. "
                         "Saves an LLM round trip vs two separate runs.")
    ap.add_argument("--settle-weather", type=int, default=4000,
                    help="ticks to settle the --two-pass signature weather (drifts/effects)")
    ap.add_argument("--save", default=None, help="keeper save name")
    args = ap.parse_args()

    shot_path = None
    spawn_failed = False
    rb = connect()
    debt = stage_debt(args)
    mi = ensure_map(rb, args.map)
    print("map:", mi.get("mapId"), mi.get("mapBiome"), "tile", mi.get("tile"))
    print("paused:", pause(rb))

    if args.kill_hostiles:
        print("hostiles removed:", kill_hostiles(rb))
    if args.clear:
        print("cleared:", clear(rb, [k.strip() for k in args.clear.split(",")], args.clear_rect))
    if args.spawn:
        at = tuple(int(v) for v in args.at.split(","))
        for row in spawn_roster(rb, parse_roster(args.spawn), at, args.spread, args.terrain, args.layout):
            print("  spawn", row)
            spawn_failed = spawn_failed or not row[3]
    if args.face:
        print("faced:", face(rb, args.face))
    if args.two_pass:
        # ruled default capture, both passes in one invocation: clear weather settles in first, then the clock, so the
        # clear shot is at midday and the signature weather's settle still ends by 14 h
        settle_weather(rb, args.weather or "Clear", max(args.settle, TRANSITION_TICKS)); pause(rb)
        print("daylight tick:", daylight(rb, args.settle_weather)); pause(rb)
        print("clear shot:", shoot(rb, args.frame, (args.shot or "review") + "_clear"), "at %.1f h" % local_hour(rb)[0])
        settle_weather(rb, args.two_pass, args.settle_weather); pause(rb)
        wname = args.two_pass.split("_")[-1].lower()
        print("weather shot:", shoot(rb, args.frame, (args.shot or "review") + "_" + wname), "at %.1f h" % local_hour(rb)[0])
    else:
        if args.daylight:
            print("daylight tick:", daylight(rb, args.settle if args.weather else 0)); pause(rb)
        if args.weather:
            settle_weather(rb, args.weather, args.settle); pause(rb)
    if not args.two_pass and (args.frame or args.shot):
        shot_path = shoot(rb, args.frame, args.shot)
        print("shot:", shot_path)
    rc = 1 if spawn_failed else 0
    if (args.frame or args.shot) and not args.two_pass and not shot_path:
        print("shot: NO PATH returned -- screenshot not verified", file=sys.stderr)
        rc = 1
    if args.save:
        sv = save_game(rb, args.save)
        print("save:", sv)
        if not sv.get("verified"):
            rc = 1
    if rc == 0:
        # the staged scene IS the deliverable a human is meant to see, so a run that finished it owes nothing; a run
        # that died or failed half-way leaves a half-staged map (and any locked weather) on the register
        wrapup_debt.paid(debt)
    return rc


if __name__ == "__main__":
    sys.exit(main())
