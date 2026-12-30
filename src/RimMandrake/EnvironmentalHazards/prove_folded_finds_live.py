#!/usr/bin/env python3
"""prove_folded_finds_live.py -- do the folded finds of one biome come as its def says? Read in a game, with no picture.

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env <Game>)"                    the game that you hold (game_lock.py)
    python3 src/RimMandrake/EnvironmentalHazards/prove_folded_finds_live.py --biome RM_Stillsand    exit 0 PASS, 1 FAIL, 2 UNMEASURED
        --flight       only this: two real gravship landings on tiles with a find, and the letter that tells of it
        --maps 4       how many kinds get real maps (default: every kind that some painted tile gets)
        --off RimMandrake.TileFeatures.RM_TileFeaturesSettings.landformsEnabled --then RimMandrake.TileFeatures.RM_TileFeatureApplier.Apply
                       only this: with that Mod Setting off (then the mod's own method that applies its settings), the landing tells of no
                       find that is not on the map; with --flight, two real landings on tiles that lose a find by it

The game must be a throwaway test game: the script starts a fresh one, paints 3,000 land tiles without a river as the biome and writes one save, "fold_proof".

Rows. (1) Every land tile of the world is rolled as if it were the biome: each find comes on its stated share of the tiles that can
take it, each kind by its weight, none but a find that says besideAMark on a tile with a called-out mark; a second roll gives the same digest. (2) For each kind, one
tile that gets it: before the map the tile holds only its own mutators; the map holds the find and the landing has its text (none for a silent find); the map
removed and made again has the same terrain and roof in every cell; with the switch off the tile is plain and its ground is another
one, unless the mutator only sets numbers (more animals). Rock ores, ruins and bones are counted and not compared: some come out
another way at each making, on tiles with no find as often as on tiles with one (the control row prints it). (3) A tile that would get a
find, with a mark, once a mutator (Oasis) and once a landmark: the mark stays and no find comes but one that says besideAMark. (4) After a save and a load the tile
still knows its find and gives the same map.
"""
import argparse
import contextlib
import json
import math
import os
import re
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bridgetools"))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
sys.path.insert(0, HERE)
import proof_exit  # noqa: E402

PROOF = "RimMandrake.EnvironmentalHazards.RM_FoldedFindsProof"
SAVE = "fold_proof"
SIZE = 150
PAINTED = 3000
SIGMAS = 4.0      # a true share leaves this band once in about 16,000 readings


def parse_census(text):
    """'land=..;marked=..;on_marked=..;digest=..|find;chance;able;kind:n,kind:n|...' -> (head, {find: (chance, able, {kind: n})})."""
    head, *rows = text.split("|")
    finds = {}
    for r in rows:
        name, chance, able, kinds = r.split(";")
        finds[name] = (float(chance), int(able), dict((k, int(n)) for k, n in (p.split(":") for p in kinds.split(",") if p)))
    return dict((k, int(v)) for k, v in (p.split("=") for p in head.split(";"))), finds


def judge_share(chance, able, got):
    """None, or why `got` finds on `able` tiles is not the stated chance."""
    if able * chance < 10:
        return "only %d tiles can take it: too few to read a share of %s" % (able, chance)
    band = SIGMAS * math.sqrt(able * chance * (1 - chance)) + 0.5
    if abs(got - able * chance) > band:
        return "%d of %d tiles, and %s of them would be %d (+-%d)" % (got, able, chance, able * chance, band)
    return None


class Live:
    def __init__(self):
        self.s = proof_exit.connect(timeout=900.0)
        self.bad = 0

    def call(self, tool, **p):
        r = self.s.call(tool, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except (ValueError, KeyError, IndexError):
                pass
        return r if isinstance(r, dict) else {"raw": r}

    def must(self, tool, **p):
        r = self.call(tool, **p)
        if r.get("success") is not True:
            proof_exit.could_not_look("%s answered %s" % (tool, json.dumps(r)[:400]))
        return r

    def proof(self, method, args):
        r = str(self.must("jawa/static_call", type=PROOF, method=method, args=args).get("result"))
        if r.startswith("refused"):
            proof_exit.could_not_look("%s(%s): %s" % (method, args, r))
        return r

    def row(self, name, fault, reading=""):
        print("%-4s %s: %s" % ("FAIL" if fault else "ok", name, " | ".join(x for x in (reading, fault or "") if x)), flush=True)
        self.bad += bool(fault)

    def tile(self, t):
        d = dict(p.split("=", 1) for p in self.proof("Tile", str(t)).split(";"))
        return dict((k, [x for x in v.split(",") if x] if k in ("now", "roll", "silent", "beside", "record") else v) for k, v in d.items())

    def log(self):
        """What the game has logged so far of an exception or of this rule: {text: how often}. drain_log empties nothing."""
        return Counter(dict((m["text"], m.get("repeats") or 1) for m in self.must("jawa/drain_log", limit=2000).get("messages") or []
                            if re.search(r"xception|folded-finds", m.get("text") or "")))

    def make(self, t):
        """Makes the map of the tile -> (one number over the terrain and one over the roof of every cell; what the game logged meanwhile).
        self.buildings is the number over rock and buildings, and self.ground the counts of each."""
        before = self.log()
        g = self.must("jawa/world_tile_map_generate", tile=t, suggestedMapParent="Settlement", sizeX=SIZE, sizeZ=SIZE)
        if g.get("wasAlreadyGenerated"):
            proof_exit.could_not_look("tile %d already had a map" % t)
        digest, self.ground = self.proof("Ground", str(t)).split("|", 1)
        terrain, roof, self.buildings = digest.split(";")
        return (terrain, roof), [m[:400] for m in self.log() - before]

    def drop(self, t):
        for o in self.call("jawa/world_objects_get", tiles=str(t)).get("objects", []):
            if o.get("isSettlement"):
                self.call("jawa/settlement_remove", mode="settlement", settlementId=o["id"], force=True)
        ids = [str(o["id"]) for o in self.call("jawa/world_objects_get", tiles=str(t)).get("objects", [])]
        if ids:
            self.call("jawa/world_objects_remove", ids=",".join(ids))
        if self.call("jawa/world_objects_get", tiles=str(t)).get("objects"):
            proof_exit.could_not_look("the map of tile %d did not go away" % t)


def shares(live, biome):
    first = live.proof("Census", biome)
    head, finds = parse_census(first)
    for name, (chance, able, kinds) in finds.items():
        got = sum(kinds.values())
        live.row("share of '%s'" % name, judge_share(chance, able, got),
                 "stated %.3f, read %.4f (%d of %d tiles) %s" % (chance, got / max(able, 1), got, able, kinds))
    live.row("tiles with a called-out mark", "%d finds on them that do not say besideAMark" % head["on_marked"] if head["on_marked"] else
             "no marked tile in this world" if not head["marked"] else None, "%d of %d land tiles" % (head["marked"], head["land"]))
    live.row("a second roll of the whole world", None if live.proof("Census", biome) == first else "another answer", "digest %d" % head["digest"])
    return sorted(k for _c, _a, kinds in finds.values() for k in kinds)


def paint(live, biome):
    tiles, at = [], 2000
    while len(tiles) < PAINTED and at < 60000:
        for r in live.must("jawa/world_tile_get", range="%d-%d" % (at, at + 499), limit=500)["tiles"]:
            if not r["waterCovered"] and not r["riverCount"] and r["hilliness"] != "Impassable":   # a river mark throws on a biome without rivers
                tiles.append(r["tile"])
        at += 500
    for i in range(0, len(tiles), 500):
        live.must("jawa/world_tile_set", tiles=",".join(map(str, tiles[i:i + 500])), biome=biome)
    live.painted = tiles
    return len(tiles)


def same(live, t, want):
    """Makes the map of the tile until its ground is `want`, at most twice -> None, or the other ground. Twice, because the floor of a ruin
    may come out another way (read 2026-12-30: 1 of 48 tiles made three times); a find that is not fixed by the tile differs both times."""
    for _ in range(2):
        got, _errors = live.make(t)
        now = live.tile(t)
        live.drop(t)
        if got == want:
            return None, now
    return "another map: %s, %s" % (";".join(got), now), now


def control(live, biome):
    """One tile with no find, made four times: what differs here is not the hidden roll's."""
    t = next((t for t in live.painted if not live.tile(t)["roll"] and not live.call("jawa/world_objects_get", tiles=str(t)).get("objects")), None)
    seen = []
    for _ in range(4):
        ground, _errors = live.make(t)
        seen.append((ground, live.buildings))
        live.drop(t)
    live.row("control: tile %d has no find and is made four times" % t, None if len(set(g for g, _b in seen)) == 1 and not live.tile(t)["roll"]
             else "the ground differs: %s" % seen, "one ground; %d different set(s) of rock and buildings" % len(set(b for _g, b in seen)))


def one_kind(live, kind, t):
    """-> the digest of the tile's map."""
    before = live.tile(t)
    live.row("%s, tile %d before the landing" % (kind, t), "the world map already shows it" if kind in before["now"] or before["record"] != ["-"] else None,
             "the tile holds %s" % (", ".join(before["now"]) or "nothing"))
    first, errors = live.make(t)
    there, letter = live.tile(t), live.proof("Landing", str(t))
    live.row("%s, the map" % kind, "tile holds %s" % there["now"] if kind not in there["now"] else errors[0] if errors else
             "the landing says nothing" if letter == "-" and set(before["roll"]) - set(before["silent"]) else None, "the tile holds %s; landing: %s" % (", ".join(there["now"]), letter))
    live.drop(t)
    reading = "map %s: %s" % (";".join(first), live.ground[:300])
    fault, now = same(live, t, first)
    live.row("%s, the same tile again" % kind, fault or (None if now == there else "the tile holds %s" % now), reading)

    live.proof("SetFolded", "False")
    try:
        plain, _ = live.make(t)
        now = live.tile(t)
        live.row("%s, the same tile with the switch off" % kind, "the tile holds %s" % now["now"] if now["now"] != before["now"] or now["record"] != ["-"] else
                 "the ground is the same with the find and without it: something clears what the find makes" if plain == first and
                 live.proof("LaysGround", kind) == "True" else None, "map %s: %s" % (";".join(plain), live.ground[:300]))
        live.drop(t)
    finally:
        live.proof("SetFolded", "True")
    live.row("%s, the switch on again" % kind, same(live, t, first)[0], "map %s" % ";".join(first))
    return first


def maps(live, biome, kinds, limit):
    done, used = {}, set()   # a tile keeps its finds after its map, so each map of a kind and each mark row takes a tile of its own
    for kind in kinds:
        tiles = [int(x) for x in live.proof("TilesThatGet", "%s,%s" % (biome, kind)).split(",") if x]
        free = [t for t in tiles if t not in used]
        if not free:
            print("     %s: no painted tile without a map gets it, so it got no map" % kind)
        elif len(done) < limit:
            used.add(free[0])
            done[kind] = (tiles, free[0], one_kind(live, kind, free[0]))
    if not done:
        proof_exit.could_not_look("no painted tile gets a find")
    kind, (tiles, visited, folded) = max(done.items(), key=lambda kv: len(kv[1][0]))
    free = [t for t in tiles if t not in used]
    if len(free) < 2:
        proof_exit.could_not_look("only %d painted tiles without a map get %s; the mark rows need two" % (len(free), kind))
    for t, what in ((free[0], "the mutator Oasis"), (free[1], "the landmark Oasis")):
        if "landmark" in what:
            live.must("jawa/world_landmarks_set", action="add", **{"def": "Oasis"}, tiles=str(t), forced=True, checkValid=False)
        else:
            live.must("jawa/world_mutators_set", action="add", mutators="Oasis", tiles=str(t))
        held = live.tile(t)
        live.make(t)
        now = live.tile(t)
        beside = held["beside"]   # of the marked tile's roll, all that it may take
        good = ("Oasis" in now["now"] and not set(held["roll"]) - set(beside) and sorted(now["now"]) == sorted(held["now"] + beside)
                and sorted(now["record"]) == sorted(beside or ["-"]))
        live.row("%s on tile %d, which would get %s" % (what, t, kind), None if good
                 else "before %s, on the map %s, beside a mark %s" % (held["now"], now["now"], beside), "the tile holds %s" % now["now"])
        live.drop(t)

    t = visited
    live.must("rimworld/save_game", saveName=SAVE)
    live.must("rimworld/load_game_ready", saveName=SAVE, timeoutMs=280000)
    after = live.tile(t)
    live.row("after a save and a load, tile %d" % t, same(live, t, folded)[0] if kind in after["record"] else "the record is %s" % after["record"],
             "map %s" % ";".join(folded))


@contextlib.contextmanager
def turned_off(live, setting, then):
    """The Mod Setting off (a number: 0) and applied by the mod's own method, and put back at the end -> the field's name."""
    cls, field = setting.rsplit(".", 1)

    def put(value):
        # restore-check: ok the finally below calls this with the value that was read before
        live.must("jawa/mod_settings_field", typeName=cls, action="set", field=field, value=value)
        if then:
            live.must("jawa/static_call", type=then.rsplit(".", 1)[0], method=then.rsplit(".", 1)[1], args="")

    was = str(live.must("jawa/mod_settings_field", typeName=cls, action="get", field=field)["value"])
    try:
        put("false" if was.lower() in ("true", "false") else "0")
        yield field
    finally:
        put(was.lower())


def switched_off(live, kinds, setting, then):
    """With one Mod Setting off, each find that the landing tells of is on the map. A find that lays ground when all is on, and leaves the
    ground of a plain tile now, is told and not there."""
    tiles, used = [], set()
    for kind in kinds:
        free = [int(x) for x in live.proof("TilesThatGet", "%s,%s" % (live.biome, kind)).split(",") if x and int(x) not in used][:2]
        used.update(free)
        tiles += [(kind, t, live.tile(t)["roll"]) for t in free]
    lays = {k for k in kinds if live.proof("LaysGround", k) == "True"}
    plain = {}
    live.proof("SetFolded", "False")
    try:
        for _kind, t, _roll in tiles:
            plain[t], _errors = live.make(t)
            live.drop(t)
    finally:
        live.proof("SetFolded", "True")

    changed = 0
    with turned_off(live, setting, then) as field:
        for kind, t, roll in tiles:
            first, errors = live.make(t)
            now, letter = live.tile(t), live.proof("Landing", str(t))
            live.drop(t)
            here = [k for k in now["record"] if k != "-"]
            changed += here != roll
            missing = [k for k in here if k in lays and k not in now["silent"] and first == plain[t]]
            live.row("%s off, tile %d, which gets %s with it on" % (field, t, ", ".join(roll)), errors[0] if errors else
                     "the landing tells of %s, and the ground is that of a plain tile" % ", ".join(missing) if missing else
                     "the landing says nothing of %s" % ", ".join(here) if letter == "-" and set(here) - set(now["silent"]) else None,
                     "the tile holds %s; landing: %s" % (", ".join(now["now"]) or "nothing", letter))
    live.row("%s on again" % field, next(("tile %d gets %s, and it got %s" % (t, live.tile(t)["roll"], roll) for _k, t, roll in tiles
                                           if live.tile(t)["roll"] != roll), None), "%d tiles, each with its first finds" % len(tiles))
    if not live.bad and not changed:
        proof_exit.could_not_look("%s takes away no find of this biome, so nothing was tested" % setting)


def flight(live, biome, setting=None, then=None):
    """Two real gravship landings (the harness of prove_arrival_letter.py) on near tiles that get a find: the first tells of it in the
    biome's own letter, when the biome has one, and the second in a letter of its own. With a setting: each on a tile that loses a find
    when the setting is off, and flown with it off; the letters name what is on the tile and not the lost find."""
    import prove_arrival_letter as ship
    ship.fresh_quicktest(live.call)
    ship.build_ship(live.call)
    for nth in ("first", "second"):
        ship.ready_to_fly(live.call)
        t, want, lost = None, [], []
        for x in [int(x) for x in live.proof("NearWithAFind", biome).split(",") if x]:
            if not live.call("jawa/gravship_launch_check", targetTile=x).get("wouldLaunch"):
                continue
            was = live.must("jawa/world_tile_get", tiles=str(x))["tiles"][0]["biome"]
            live.must("jawa/world_tile_set", tiles=str(x), biome=biome)
            live.call("jawa/world_commit")
            want = live.tile(x)["roll"]
            if setting:
                with turned_off(live, setting, then):
                    now = live.tile(x)["roll"]
                lost, want = [k for k in want if k not in now], now
            if lost or not setting:
                t = x
                break
            live.must("jawa/world_tile_set", tiles=str(x), biome=was)
        ship.need(t is not None, "a tile in reach of the ship that %s" % ("loses a find" if setting else "gets a find"))
        with turned_off(live, setting, then) if setting else contextlib.nullcontext():
            got = ship.fly(live.call, t)
            ship.need(got["landed"], "landed on tile %s (%s)" % (t, got["why"]))
            there, says, letters = live.tile(t), live.proof("Landing", str(t)), live.proof("LettersThatTell", str(t))
        newest = letters.split(": ", 1)[1].split("|")[-1] if says != "-" else ""
        told = bool(set(there["record"]) - {"-"} - set(there["silent"]))
        live.row("the %s landing in the biome, on tile %d, which gets %s%s" % (nth, t, want, " and with the setting on %s" % lost if lost else ""),
                 "the tile holds %s" % there["now"] if set(there["record"]) - {"-"} != set(want) else
                 "the landing tells of something" if not told and says != "-" else
                 "no word of it" if told and (says == "-" or not newest) else
                 "not in a letter of its own" if told and nth == "second" and not newest.startswith("Found here") else None,
                 "letter '%s'; %s" % (newest, says))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--biome", required=True)
    ap.add_argument("--maps", type=int, default=99)
    ap.add_argument("--flight", action="store_true")
    ap.add_argument("--off", metavar="CLASS.FIELD")
    ap.add_argument("--then", metavar="CLASS.METHOD")
    a = ap.parse_args()
    live = Live()
    live.biome = a.biome
    started = time.time()
    if a.flight:
        import prove_arrival_letter as ship
        try:
            flight(live, a.biome, a.off, a.then)
        except ship.Unmeasured as e:
            proof_exit.could_not_look("the ship did not fly: %s" % e)
    else:
        if live.call("rimworld/get_ui_state").get("programState") == "Playing":
            live.call("rimworld/go_to_main_menu")
            time.sleep(5)   # wait-for: the main menu; the tool answers before the game has left its map
        live.must("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="playable", pauseIfNeeded=True)
        kinds = (sorted(k for _c, _a, kinds in parse_census(live.proof("Census", a.biome))[1].values() for k in kinds) if a.off
                 else shares(live, a.biome))
        print("     %d land tiles painted as %s" % (paint(live, a.biome), a.biome), flush=True)
        if a.off:
            switched_off(live, kinds, a.off, a.then)
        else:
            control(live, a.biome)
            maps(live, a.biome, kinds, a.maps)
    print("%s: %d row(s) failed, %d s" % ("FAIL" if live.bad else "PASS", live.bad, time.time() - started))
    return 1 if live.bad else 0


if __name__ == "__main__":
    proof_exit.run(main)
