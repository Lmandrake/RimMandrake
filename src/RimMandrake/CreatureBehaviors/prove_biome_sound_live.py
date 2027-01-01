#!/usr/bin/env python3
"""Live proof of a biome's sound in a running game. Page: design/specs/2026-12-31-sources-and-acoustics/boundary.md.

    python.exe src\\RimMandrake\\CreatureBehaviors\\prove_biome_sound_live.py --biome RM_FeverWood --out <folder>

It needs a game whose mod list holds the biome (its version/small_list.json), with or without a picture; the caller holds the game and
has sourced its environment (game_instance.py env <game>). It makes a new map of the biome, lets it run, and reads the record that
the mod itself writes of each sound it starts (RM_BiomeSoundLog): who called, from where, in which form, and what the engine gave out
for that voice. Nothing is played on a screen or a speaker of anybody: a headless game has no sound device.

Each line: PASS, FAIL or UNMEASURED, the promise, the reading. <out>/<biome>.jsonl holds the quiet stretch, the source of the
recording for the ear (Utils/sound/call_log.py). Exit 0 all PASS, 1 a FAIL, 2 something UNMEASURED.
"""
import argparse
import json
import math
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
from rimbridge_client import RimBridge, RimBridgeError, resolve_endpoint  # noqa: E402

NS = "RimMandrake.CreatureBehaviors."
SETTINGS = NS + "RM_CreatureBehaviorsSettings"
BRIGHT = "RM_Kasselith"    # a voice with high tones, which a far place takes away. The same beast in each place: what differs is the place
# a beast that the biome holds, and the ground that its liquid voice is made of
PLACES = {
    "RM_FeverWood": dict(temp=30, rate=(3, 45), most=50, beast="RM_Chellow", sentinel="RM_Ollareth", liquid="RM_FeverWood_PoolStir", pool="RM_FeverWoodMirrorPool", limb="RM_Sekkulaath_Sentinel", wind=None, giant=None),
    "RM_Stillsand": dict(temp=45, rate=(0.5, 20), most=20, beast="RM_Soorrak", sentinel=None, cast=(("RM_Vekka", 1), ("RM_Qorrax", 1)), liquid=None, pool=None, wind="RM_Stillsand_Wind_Open", giant="RM_Muurrok"),
}


class Game(RimBridge):
    stops = 0

    def do(self, tool, **k):
        return self.call(tool, k or None)

    def ask(self, type, method, *args):
        r = self.do("jawa/static_call", type=NS + type, method=method, **({"args": "|".join(map(str, args))} if args else {}))
        return r.get("result", "")

    def state(self):
        return json.loads(self.ask("RM_MapComponent_BiomeSound", "State"))

    def heard(self):
        """the lines of the record since the last read"""
        return [json.loads(x) for x in str(self.ask("RM_BiomeSoundLog", "Read")).split("\n") if x.startswith("{")]

    def speed(self, name):
        self.do("rimworld/set_time_speed", speed=name)

    def kinds(self):
        """{race: how many} of the animals on the map"""
        n = {}
        for p in self.do("jawa/list_pawns", limit=2000).get("pawns") or []:
            name = str(p.get("def") or p.get("kindDef"))
            n[name] = n.get(name, 0) + 1
        return n

    def setting(self, field, value):
        self.do("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=field, value=str(value))

    def look(self, x, z, size=24):
        self.do("rimworld/set_camera_zoom", rootSize=size)
        self.do("rimworld/jump_camera_to_cell", x=int(x), z=int(z))

    def listen(self, seconds, until=None, keep=None, speed="Normal"):
        """lets the game run at this speed and returns what it wrote"""
        out, end = [], time.time() + seconds
        self.speed(speed)
        tick = None
        while time.time() < end:
            time.sleep(1)      # wait-for: the game plays on; the record is read once a second
            now = self.do("rimworld/get_game_info").get("state") or {}
            if now.get("paused") or now.get("tick") == tick:       # a letter or a naming window stopped the clock
                self.do("jawa/name_colony")
                self.speed(speed)
                end += 1
                self.stops += 1
                if self.stops > 300:
                    raise RimBridgeError("the game does not run: %s" % now)
            tick = now.get("tick")
            new = self.heard()
            out += new
            if keep is not None:
                keep.extend(new)
            if until and until(out):
                break
        self.speed("Paused")
        return out


def started(g):
    info = (g.do("rimworld/get_game_info").get("state") or {}).get("programState")
    if info == "Entry":
        g.do("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
    for _ in range(240):
        if (g.do("rimworld/get_game_info").get("state") or {}).get("programState") == "Playing":
            return
        time.sleep(0.5)        # wait-for: the new game plays
    raise RimBridgeError("no game plays")


def new_map(g, biome, temp, size):
    for _ in range(int(g.do("jawa/read_paths", reads='[{"of": "game", "path": "maps.Count"}]')["values"][0]["v"]) - 1):        # each map takes memory: only the first one stays
        g.do("jawa/map_drop", mapIndex=1, notifyPlayer=False)
    home = g.do("jawa/map_info")["tile"]
    for tile in range(home + 40, home + 8000, 37):
        row = (g.do("jawa/world_tile_get", tiles=str(tile)).get("tiles") or [{}])[0]
        if row.get("elevation", -1) > 50 and row.get("biome") != biome:
            break
    g.do("jawa/world_tile_set", tiles=str(tile), biome=biome, hilliness="SmallHills", temperature=temp)
    g.do("jawa/world_commit")
    made = g.do("jawa/world_tile_map_generate", tile=tile, sizeX=size, sizeZ=size, biome=biome)
    g.do("jawa/set_current_map", mapId=made["mapId"])
    g.do("jawa/name_colony")
    return tile


def pawns_of(g, kind, x, z, count=1):
    r = g.do("jawa/spawn_pawn", kindDef=kind, x=int(x), z=int(z), faction="none", count=count)
    return [p for p in r.get("pawns") or []]


def number(pawn):
    return int("".join(c for c in str(pawn.get("id") or pawn.get("thingId")) if c.isdigit()))


def hour(g, want):
    """the clock of the map jumps on to this hour of the day"""
    now = g.do("jawa/time_clock")["ticksGame"]
    g.do("jawa/time_set_ticks", ticks=int(now + (want - g.state()["hour"]) % 24 * 2500), timeException=True)     # a test map: nobody lives on it
    if abs((g.state()["hour"] - want + 12) % 24 - 12) > 0.3:
        raise RimBridgeError("the clock did not move: %s" % g.state()["hour"])


def for_the_ear(g, biome, place, mid, out):
    """A stretch for a recording: the morning, the camera still, normal speed, nothing touched but this: in the Fever Wood a pool
    lies beside the camera, one ollareth is added, and the sentinel rises after 32 s and is gone after 48 s; in the Stillsand, where a map
    of this size often holds only a handful of beasts, its most common swimmers are added (PLACES, cast)."""
    hour(g, 6.5)
    g.look(mid, mid)
    kept = []
    if place["sentinel"]:
        no_limbs(g, place)
        pawns_of(g, place["sentinel"], mid + 50, mid + 10)
        g.do("jawa/set_terrain", x=mid + 8, z=mid - 20, width=12, height=10, terrainDef=place["pool"])
        g.listen(8)
        g.heard()
        g.listen(32, keep=kept)
        g.do("jawa/build_batch", ops="%s:%d,%d" % (place["limb"], mid + 14, mid - 15), faction="none")
        g.listen(16, keep=kept)
        limb_goes(g, mid + 11, mid - 18)
        g.listen(40, keep=kept)
    else:
        for kind, n in place["cast"]:
            pawns_of(g, kind, mid + 25, mid + 10, n)
        g.listen(8)
        g.heard()
        g.listen(300, keep=kept)
    path = os.path.join(out, biome + ".ear.jsonl")
    with open(path, "w") as f:
        f.writelines(json.dumps(x) + "\n" for x in kept)
    print("for the ear: %s, %d lines; beasts on the map: %s" % (path, len(kept), json.dumps(g.kinds())), flush=True)


def one_voice(g, mid, camx, camz):
    """{clip: (loudest in dB, middle of the tones in Hz, cells off screen)} of calls of a beast in the middle, heard from there: what the engine
    itself gives out, read from the voice after its filters (the loss by distance comes later and is not in it)"""
    out = {}
    g.look(max(camx, 10), camz)
    g.listen(1.2)
    for _ in range(6):
        beast = (pawns_of(g, BRIGHT, mid, mid) or [None])[0]       # a new one each time: it would walk away
        if beast is None:
            break
        mine = "#%d" % number(beast)
        g.heard()
        if g.ask("RM_MapComponent_BiomeSound", "CallNow", number(beast), "call") != "called":
            break
        got = [x for x in g.listen(18, until=lambda o: any(x["kind"] == "heard" and x["who"].endswith(mine) for x in o)) if x.get("who", "").endswith(mine)]
        call, heard = next((x for x in got if x["kind"] == "call"), None), next((x for x in got if x["kind"] == "heard"), None)
        if call and heard:
            out[call["clip"]] = (20 * math.log10(max(1e-3, heard["loudest"]) / 1000), heard["middle"], call["outside"])
    return out


def hurt(g, row, mid):
    """a beast that is hurt cries, without being told to"""
    g.look(mid, mid)
    beast = (pawns_of(g, BRIGHT, mid, mid) or [None])[0]
    if beast is None:
        return row("a-hurt-beast-cries", "no %s could be put on the map" % BRIGHT, None)
    mine = "#%d" % number(beast)
    g.listen(3)
    g.heard()
    g.do("jawa/damage", damageDef="Blunt", amount=2, thingId=str(beast.get("id") or beast.get("thingId")))
    got = [x for x in g.listen(4) if x["kind"] == "alarm"]
    row("a-hurt-beast-cries", "one blow; cries in the 4 s after: %s, of the one that was hit: %s" % ([x["def"] for x in got], any(x["who"].endswith(mine) for x in got)),
        any(x["who"].endswith(mine) for x in got))


def off_and_on(g, row, part, setting, sound):
    """one ground voice falls silent with its switch, and comes back"""
    reading = lambda: round(ground(g.state(), sound)["nearness"], 2)
    before = reading()
    try:
        g.setting(setting, "false")
        g.listen(4)
        off, loops = reading(), sum(x["playing"] for x in g.state()["grounds"] if x["sound"] == sound)
    finally:
        g.setting(setting, "true")
    g.listen(4)
    row("the-switch-of-the-" + part, "%s: nearness %.2f; switched off %.2f, %d loops; on again %.2f" % (sound, before, off, loops, reading()),
        None if before < 0.05 else off == 0 and loops == 0 and reading() > 0.05)


def ground(state, sound):
    return next((x for x in state["grounds"] if x["sound"] == sound), None)


def rumbles_at_rest(lines, rest=4.0):
    """(seconds that loops with a place sounded, seconds of them after the swimmer had stood still for so long)"""
    total = still = 0.0
    last = {}
    for x in lines:
        if x["kind"] != "moving":
            continue
        t, px, pz, since = last.get(x["voice"], (x["t"], x["x"], x["z"], x["t"]))
        step = x["t"] - t
        if step > 1 or abs(x["x"] - px) + abs(x["z"] - pz) > 0.05:
            since = x["t"]
        if 0 < step <= 1:
            total += step
            still += step * (x["t"] - since > rest)
        last[x["voice"]] = (x["t"], x["x"], x["z"], since)
    return total, still


def swimmers(g, row, mid):
    """a swimmer under the sand is heard while it travels, and not when it lies still"""
    g.do("jawa/weather_set", weather="Clear", lockWeather=True)       # a gale drowns the rumble
    g.speed("Superfast")
    time.sleep(6)                  # wait-for: the gale has gone
    for kind in ("RM_Vekka", "RM_Qorrax"):
        pawns_of(g, kind, mid + 15, mid + 15, 3)
    g.look(mid, mid)
    g.listen(5)
    g.heard()
    total, still = rumbles_at_rest(g.listen(90))
    row("only-a-moving-swimmer", "the rumble of 6 more swimmers sounded for %.0f s in 90 s; %.0f s of it from one that lay still" % (total, still),
        None if total < 1 else still < 0.05 * total)
    g.do("jawa/weather_set", unlock=True)


def giant(g, row, kind, mid):
    """a voice that carries from under the sand (fromUnderSand) is heard while its beast is down there and cannot be seen"""
    beast = (pawns_of(g, kind, mid + 50, mid) or [None])[0]
    if beast is None:
        return row("heard-from-under-the-sand", "no %s could be put on the map" % kind, None)
    g.listen(12)
    g.heard()
    mine = "#%d" % number(beast)
    said = g.ask("RM_MapComponent_BiomeSound", "CallNow", number(beast), "call")
    got = g.listen(3)
    call = next((x for x in got if x["kind"] == "call" and x["who"].endswith(mine)), None)
    swims = any(x["kind"] == "moving" and "Rumble" in x["def"] for x in got)
    row("heard-from-under-the-sand", "%s, %s: %s, %s; a rumble under the sand at that moment: %s" % (
        kind, said, (call or {}).get("def"), "%.0f cells off screen" % call["outside"] if call else "no call", swims), None if not swims else bool(call))


def winds(g, row, mid):
    """the loops follow the wind speed, and each has the voice of what the wind meets"""
    g.look(mid, mid)
    seen = []
    for weather in ("Fog", "Clear", "RM_DuneGaleHerald", "RM_DuneGale"):
        g.do("jawa/weather_set", weather=weather, lockWeather=True)
        g.speed("Superfast")
        time.sleep(4)              # wait-for: the new weather has come in whole
        for _ in range(4):
            g.listen(4)
            s = g.state()
            seen.append((s["wind"], ground(s, "RM_Stillsand_Wind_Open")["loudness"], ground(s, "RM_Stillsand_Wind_Sand")["loudness"]))
        g.do("jawa/weather_set", unlock=True)
    seen.sort()
    print("wind, open, sand: " + "; ".join("%.2f %.2f %.2f" % x for x in seen), flush=True)
    low, high = seen[:4], seen[-4:]
    mean = lambda part, i: statistics.mean(x[i] for x in part)
    row("wind-follows-the-wind", "wind %.2f: open %.2f, sand %.2f; wind %.2f: open %.2f, sand %.2f" % (
        mean(low, 0), mean(low, 1), mean(low, 2), mean(high, 0), mean(high, 1), mean(high, 2)),
        None if mean(high, 0) < 1.5 * mean(low, 0) else mean(high, 1) > mean(low, 1) + 0.1 and mean(high, 2) > mean(low, 2) + 0.1)
    g.do("jawa/destroy_batch", rects="%d,%d,90,90" % (mid - 45, mid - 45), categories="Building")       # a ruin of the map has walls too
    g.listen(5)
    bare = ground(g.state(), "RM_Stillsand_Wind_Cloth")["nearness"]
    g.do("jawa/build_batch", ops=";".join("Wall:%d,%d" % (mid - 8 + i, z) for i in range(0, 17) for z in (mid - 6, mid, mid + 6)), stuff="WoodLog", faction="player")
    g.listen(3)
    built = ground(g.state(), "RM_Stillsand_Wind_Cloth")["nearness"]
    off_and_on(g, row, "wind", "biomeWindEnabled", "RM_Stillsand_Wind_Cloth")
    row("wind-has-its-voice", "cloth: %.2f over bare sand, %.2f among 51 walls" % (bare, built), built > bare + 0.15)


def pools(g, row, place, size):
    """a liquid sounds by how near it is"""
    far, near = None, None
    for name, paint in (("none", False), ("pool", True)):
        x = z = size // 5
        g.do("jawa/set_terrain", x=x - 45, z=z - 45, width=90, height=90, terrainDef="Soil")
        if paint:
            g.do("jawa/set_terrain", x=x - 6, z=z - 6, width=12, height=12, terrainDef=place["pool"])
        g.look(x, z)
        g.listen(2)
        g.heard()
        got = [e for e in g.listen(60) if e["kind"] == "liquid"]
        here = ground(g.state(), place["liquid"])["nearness"]
        if paint:
            near = (here, got)
            g.look(x + 30, z)
            g.listen(2)
            far = ground(g.state(), place["liquid"])["nearness"]
        else:
            none = (here, got)
    g.look(x, z)
    g.listen(2)
    off_and_on(g, row, "liquids", "biomeLiquidsEnabled", place["liquid"])
    row("liquid-follows-nearness", "no pool: nearness %.2f, %d sounds a minute; over a pool: %.2f, %d; 30 cells beside it %.2f" % (
        none[0], len(none[1]), near[0], len(near[1]), far), none[0] == 0 and not none[1] and near[0] > far >= 0 and bool(near[1]))


def no_limbs(g, place):
    """the wood raises a sentinel of its own now and then, and the map is quiet while it stands"""
    for t in g.do("jawa/list_things", defName=place["limb"]).get("things") or []:
        g.do("jawa/destroy_batch", rects="%d,%d" % (t["x"], t["z"]), categories="Building")


def limb_goes(g, x, z):
    """while the game runs, as in play: a sound that starts in a pause starts mute"""
    g.speed("Normal")
    g.do("jawa/destroy_batch", rects="%d,%d,7,7" % (x, z), categories="Building")


def hush(g, row, place, mid):
    """the sentinel rises: the bed and the calls stop, after the cry of the beast that warns; it goes: they come back"""
    g.look(mid, mid)
    no_limbs(g, place)
    if g.state()["hushed"]:
        return row("the-sentinel-silences", "the map was quiet before the scene", None)
    crier = pawns_of(g, place["sentinel"], mid + 5, mid)
    g.listen(5)
    g.heard()
    g.do("jawa/set_terrain", x=mid + 10, z=mid + 10, width=5, height=5, terrainDef=place["pool"])
    g.do("jawa/build_batch", ops="%s:%d,%d" % (place["limb"], mid + 12, mid + 12), faction="none")
    first = g.listen(4)
    s = g.state()
    quiet = [x for x in g.listen(40) if x["kind"] in ("call", "answer", "alarm")]
    beds = g.ask("RM_BiomeSoundLog", "Beds")
    cry = [x for x in first if x["kind"] == "alarm"]
    row("the-sentinel-silences", "hushed %s; cry before it: %s; calls in the 40 s after: %d; loops of the bed: %s" % (
        s["hushed"], [x["who"].split("#")[0] for x in cry], len(quiet), beds), s["hushed"] and not quiet and str(beds) == "0")
    row("a-beast-warns-of-it", "%d %s on the map; cry: %s" % (len(crier), place["sentinel"], [x["def"] for x in cry]), None if not crier else any(x["who"].startswith(place["sentinel"]) for x in cry))
    limb_goes(g, mid + 9, mid + 9)
    gone = g.listen(45, until=lambda o: any(x["kind"] == "call" for x in o))
    under = max([x["volume"] for x in gone if "PoolUnder" in x.get("def", "") and "volume" in x] or [0])
    row("the-sound-comes-back", "hushed %s; the limb goes under with a sound of loudness %.2f; calls again: %s; loops of the bed: %s" % (
        g.state()["hushed"], under, any(x["kind"] == "call" for x in gone), g.ask("RM_BiomeSoundLog", "Beds")),
        under > 0.1 and not g.state()["hushed"] and any(x["kind"] == "call" for x in gone) and str(g.ask("RM_BiomeSoundLog", "Beds")) != "0")


def switches_and_crowd(g, row, place, mid):
    """many beasts at once: still bearable and cheap; and the switches of Mod Settings"""
    hour(g, 6.5)               # most of them call in the morning
    g.look(mid, mid)
    herd = pawns_of(g, place["beast"], mid, mid, 30) + pawns_of(g, BRIGHT, mid, mid, 30)
    g.listen(4)
    g.heard()
    a, t0 = g.state(), time.time()
    many = [x for x in g.listen(60) if x["kind"] in ("call", "answer", "alarm")]
    minutes, b = (time.time() - t0) / 60, g.state()
    ms = (b["msPerFrame"] * b["frames"] - a["msPerFrame"] * a["frames"]) / max(1, b["frames"] - a["frames"])
    together = max([sum(x["t"] <= y["t"] < x["t"] + x["length"] for x in many) for y in many] or [0])
    row("a-crowd-is-bearable", "%d beasts more: %.0f calls a minute, at most %d voices at once (the ring counted), %.4f ms a frame" % (
        len(herd), len(many) / minutes, together, ms), 1 <= len(many) / minutes <= place["most"] and ms < 0.1)
    fast = [x for x in g.listen(60, speed="Superfast") if x["kind"] in ("call", "answer")]
    slow = [x for x in many if x["kind"] != "alarm"]
    row("speed-does-not-change-the-pace", "the same crowd: %d calls in a minute at speed 1, %d at speed 3" % (len(slow), len(fast)),
        None if len(slow) < 4 else len(fast) <= place["most"] and len(fast) < 2 * len(slow) + 4)
    try:
        g.setting("biomeCreaturesEnabled", "false")
        g.listen(2)
        g.heard()
        off = [x for x in g.listen(25) if x["kind"] in ("call", "answer", "alarm")]
        g.setting("biomeAcousticsEnabled", "false")
        g.do("jawa/set_terrain", x=mid - 12, z=mid - 12, width=25, height=25, terrainDef="Soil")      # no hunter comes up through it
        plain = one_call(g, mid, mid - 110)
        g.setting("biomeAcousticsEnabled", "true")
        placed = one_call(g, mid, mid - 110)
    finally:
        g.setting("biomeCreaturesEnabled", "true")
        g.setting("biomeAcousticsEnabled", "true")
    row("the-switches-work", "creatures off: %d calls in 25 s; one far call with the acoustics off: tones to %s Hz, ring %s; on: %s Hz, %s" % (
        len(off), *((x or {}).get(k) for x in (plain, placed) for k in ("tones", "ring"))),
        None if not plain or not placed else not off and plain["tones"] > 19999 and plain["ring"] == 0 and placed["tones"] < 5000 and placed["ring"] > 0.1)


def one_call(g, mid, camx):
    """the record of one call of a new beast in the middle, heard from there; None when no beast would call"""
    g.look(max(camx, 10), mid)
    g.listen(1.2)
    for _ in range(4):
        beast = (pawns_of(g, BRIGHT, mid, mid) or [None])[0]       # a new one each time: the herd fights, flees and is eaten
        if beast is None:
            return None
        mine = "#%d" % number(beast)
        g.heard()
        if g.ask("RM_MapComponent_BiomeSound", "CallNow", number(beast), "call") == "called":
            got = next((x for x in g.listen(1.5) if x["kind"] == "call" and x["who"].endswith(mine)), None)
            if got:
                return got
    return None


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--biome", required=True, choices=sorted(PLACES))
    a.add_argument("--out", required=True)
    a.add_argument("--size", type=int, default=250)
    a.add_argument("--minutes", type=float, default=3)
    a.add_argument("--ear", action="store_true", help="only the stretch for the recording: <out>/<biome>.ear.jsonl")
    a.add_argument("--same-map", action="store_true", help="use the map that stands")
    a = a.parse_args()
    place, rows = PLACES[a.biome], []

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-24s %s" % (rows[-1], promise, said), flush=True)

    os.makedirs(a.out, exist_ok=True)
    host, port, token = (resolve_endpoint() + (None,))[:3]
    with Game(host, port, token) as g:
        started(g)
        if not a.same_map:
            print("map of %s on tile %s" % (a.biome, new_map(g, a.biome, place["temp"], a.size)), flush=True)
        g.ask("RM_BiomeSoundLog", "Start")
        if place["sentinel"]:
            no_limbs(g, place)
        mid = a.size // 2
        g.look(mid, mid)
        g.listen(3)
        s = g.state()
        row("the-map-has-a-sound", json.dumps({k: s.get(k) for k in ("biome", "kinds", "beasts", "mayCall", "wind")}), s.get("place") and s.get("biome") == a.biome)

        if a.ear:
            for_the_ear(g, a.biome, place, mid, a.out)
            return 0
        # ---- a quiet stretch as it is played: who calls, in which form, how often, at what cost ----
        g.heard()
        kept, before = [], g.state()
        t0 = time.time()
        g.listen(a.minutes * 60, keep=kept)
        minutes = (time.time() - t0) / 60
        after = g.state()
        with open(os.path.join(a.out, a.biome + ".jsonl"), "w") as f:
            f.writelines(json.dumps(x) + "\n" for x in kept)
        calls = [x for x in kept if x["kind"] in ("call", "answer", "alarm")]
        living = {"%s#%s" % (p.get("def") or p.get("kindDef") or "", number(p)) for p in g.do("jawa/list_pawns", limit=2000).get("pawns") or []} if calls else set()
        ids = {w.rsplit("#", 1)[1] for w in living}
        known = [x for x in calls if x["who"].rsplit("#", 1)[1] in ids]
        row("calls-from-real-pawns", "%d calls of %d beasts of %d kinds, %d of a pawn that the game lists now" % (
            len(calls), len({x["who"] for x in calls}), len({x["who"].split("#")[0] for x in calls}), len(known)), bool(calls) and len(known) >= 0.9 * len(calls))
        out, inside = [x for x in calls if x["outside"] > 1], [x for x in calls if x["outside"] <= 0]
        row("far-form-off-screen", "%d off screen, all far: %s; %d in the picture, none far: %s" % (
            len(out), all(x["far"] and x["tones"] < 20000 for x in out), len(inside), not any(x["far"] for x in inside)),
            None if not out else all(x["far"] and x["tones"] < 20000 for x in out) and not any(x["far"] for x in inside))
        rate = len(calls) / minutes
        gaps = [b["t"] - c["t"] for c, b in zip(calls, calls[1:])]
        row("calls-a-minute", "%.1f a minute over %.1f min; shortest gap %.2f s; by kind %s" % (rate, minutes, min(gaps or [0]), json.dumps(
            {k: sum(x["who"].startswith(k + "#") for x in calls) for k in sorted({x["who"].split("#")[0] for x in calls})})), place["rate"][0] <= rate <= place["rate"][1])
        row("cost-is-small", "%.4f ms a frame in the mean, %d frames" % (after["msPerFrame"], after["frames"]), after["msPerFrame"] < 0.1)

        # ---- one beast, near and far: what the engine itself gives out ----
        hour(g, 9)             # a beast that sleeps does not call
        g.do("jawa/set_terrain", x=mid - 12, z=mid - 12, width=25, height=25, terrainDef="Soil")      # no hunter comes up through it
        near, far = one_voice(g, mid, mid, mid), one_voice(g, mid, mid - 110, mid)
        if near:
            pairs = [(n, f) for clip, n in near.items() for c, f in far.items() if c == clip and f[2] > 45]
            if pairs:
                n, f = pairs[0]
                row("the-engine-obeys", "%s, one clip: near %.1f dB, middle of the tones %.0f Hz; %.0f cells off screen %.1f dB, %.0f Hz" % (
                    BRIGHT, n[0], n[1], f[2], f[0], f[1]), f[1] < 0.8 * n[1] and f[0] < n[0] - 3)
            else:
                row("the-engine-obeys", "no clip was heard both near and far: near %s, far %s" % (near, far), None)
        else:
            row("the-engine-obeys", "no %s could be heard on the map" % BRIGHT, None)
        beast = (pawns_of(g, place["beast"], mid, mid) or [None])[0]
        if beast:
            # ---- the caller is gone: its voice goes with it ----
            g.look(mid, mid)
            g.listen(1.2)
            was = g.state()["stoppedDead"]
            said = g.ask("RM_MapComponent_BiomeSound", "CallNow", number(beast), "call")
            g.do("jawa/pawn_force_incapacitate", pawn=str(beast.get("id") or beast.get("thingId")), action="dead")
            g.listen(1.5)
            after = g.state()["stoppedDead"]
            again = g.ask("RM_MapComponent_BiomeSound", "CallNow", number(beast), "call")
            row("a-dead-caller-is-silent", "called (%s), killed, voices stopped %d; asked again: %s" % (said, after - was, again), said == "called" and after > was and again != "called")
        else:
            row("a-dead-caller-is-silent", "no %s could be put on the map" % place["beast"], None)
        hurt(g, row, mid)
        if place["wind"]:
            winds(g, row, mid)
            swimmers(g, row, mid)
        else:
            g.look(mid, mid)
            g.listen(2)
            s = g.state()
            row("still-air", "wind %.2f, %d loops of a wind" % (s["wind"], sum(x["playing"] for x in s["grounds"])), s["wind"] == 0 and not any(x["playing"] for x in s["grounds"]))
        if place["pool"]:
            pools(g, row, place, a.size)
        if place["sentinel"]:
            hush(g, row, place, mid)
        switches_and_crowd(g, row, place, mid)
        if place["giant"]:
            giant(g, row, place["giant"], mid)
        errors = [m for m in g.do("jawa/drain_log", limit=400, errorsOnly=True).get("messages") or [] if "RimMandrake" in json.dumps(m) and "Sound" in json.dumps(m)]
        row("no-error-of-ours", "%d errors or warnings that name our sound code%s" % (len(errors), ": " + json.dumps(errors[0])[:300] if errors else ""), not errors)
    return 1 if "FAIL" in rows else 2 if "UNMEASURED" in rows else 0


if __name__ == "__main__":
    sys.exit(main())
