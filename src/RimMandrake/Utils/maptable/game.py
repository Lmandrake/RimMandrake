"""game.py - the Map Table's one link to the running game: read the planet, write tiles, move the camera, take a picture.

Every answer is read back from the game. A call that the game refuses raises GameSays with the game's own words.
"""
import functools
import json
import os
import shutil
import subprocess
import sys
import time

import planet as P

HERE = os.path.dirname(os.path.abspath(__file__))
# budget: class=bridge_call
CALL_S = 900
MENU_S = 120.0            # danger: a game that never leaves holds the command. It leaves in under 10 s.
ASK_S = 60.0              # danger: a helper program that hangs holds the command. Each answers in about half a second.
SHOT_S = 60.0             # danger: a picture that never lands holds the command. A picture lands in under 3 s.


class GameSays(RuntimeError):
    pass


@functools.lru_cache(maxsize=None)
def storage_root():
    """Asked once: each ask of the helper takes about half a second."""
    return os.environ.get("AGENT_STORAGE_ROOT") or subprocess.run(
        [sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")], capture_output=True, text=True, check=True, timeout=ASK_S).stdout.strip()


def store(*parts):
    """A folder of this tool under the agent storage root (never in the repo)."""
    d = os.path.join(storage_root(), *parts)
    os.makedirs(d, exist_ok=True)
    return d


@functools.lru_cache(maxsize=None)
def win(path):
    return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True, check=True, timeout=ASK_S).stdout.strip()


def unix(path):
    return subprocess.run(["wslpath", "-u", path], capture_output=True, text=True, check=True, timeout=ASK_S).stdout.strip()


def use_game(name):
    """Point this process, and the pump it starts, at one named game of this machine."""
    import game_instance
    for k, v in game_instance.env(name).items():
        os.environ[k] = v


class Game(object):
    def __init__(self, folder=None):
        self.folder = folder or store("rimmandrake", "map_table")
        self.pump = None

    def __enter__(self):
        self.pump = subprocess.Popen(["python.exe", win(os.path.join(HERE, "pump.py")), str(CALL_S)], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", cwd="/mnt/c")
        first = self._answer()
        if not first.get("ok"):
            raise GameSays("no game answers: %s" % first.get("error"))
        return self

    def __exit__(self, *exc):
        if self.pump and self.pump.poll() is None:
            self.pump.stdin.close()
            try:
                self.pump.wait(20)
            except subprocess.TimeoutExpired:
                self.pump.kill()

    def _answer(self):
        line = self.pump.stdout.readline()
        if not line:
            raise GameSays("the bridge program ended: %s" % self.pump.stderr.read()[-600:])
        return json.loads(line)

    def call(self, tool, **params):
        """The game's answer. A refusal (success false) raises GameSays."""
        self.pump.stdin.write(json.dumps({"tool": tool, "params": params}) + "\n")
        self.pump.stdin.flush()
        a = self._answer()
        if not a["ok"]:
            raise GameSays("%s: %s" % (tool, a["error"]))
        r = a["result"]
        if isinstance(r, dict) and r.get("success") is False:
            raise GameSays("%s refused: %s %s" % (tool, r.get("message") or "", json.dumps(
                r.get("details") or r.get("errors") or r.get("mismatches") or r.get("notFound") or "")[:900]))
        return r

    def has_type(self, name):
        """Whether the running game has a class of this name, as a savegame writes it (Area_Home, Vehicles.Area_Road)."""
        def ask(n):
            r = self.call("jawa/static_call", type="Verse.GenTypes", method="GetTypeInAnyAssembly", args=n + "|Verse")["result"]
            return str(r).rsplit(".", 1)[-1] == n.rsplit(".", 1)[-1]
        if not ask("Area_Home"):
            raise GameSays("the game does not say which classes it has: it has no Area_Home")
        return ask(name)

    def to_menu(self):
        """Leave the game that is loaded. On the small list the game's own
        way out of the world save throws (Game.Dispose, a null reference) and nothing is queued; the maps are then cleared first."""
        def inside():
            return self.call("rimworld/get_game_info")["status"] != "no_game"
        if not inside():
            return
        try:
            self.call("rimworld/go_to_main_menu")
        except GameSays:
            self.call("jawa/static_call", type="Verse.Profile.MemoryUtility", method="ClearAllMapsAndWorld")
            self.call("jawa/static_call", type="Verse.GenScene", method="GoToMainMenu")
        end = time.time() + MENU_S
        while inside():
            if time.time() > end:
                raise GameSays("the main menu did not come in %d s" % MENU_S)
            time.sleep(0.5)

    # ---- reading ---------------------------------------------------------------------------------------------------
    def dump(self, name):
        """The whole planet to <folder>/<name>/ and back as a Planet."""
        d = os.path.join(self.folder, name)
        os.makedirs(d, exist_ok=True)
        n = self.call("jawa/world_info_get")["tilesCount"]
        r = self.call("jawa/world_state_get", range="0-%d" % (n - 1), path=win(d) + "\\states.txt")
        if r["count"] != n:
            raise GameSays("the planet has %d tiles and %d were read" % (n, r["count"]))
        for file, rows in (("places.json", self.places()), ("regions.json", self.regions())):
            with open(os.path.join(d, file), "w", encoding="utf-8") as fh:
                json.dump(rows, fh)
        with open(os.path.join(d, "states.txt"), encoding="utf-8") as fh:
            names = {P.Tile.parse(l).biome for l in fh if l.strip()}
        with open(os.path.join(d, "dry.json"), "w", encoding="utf-8") as fh:
            json.dump(self.dry_biomes(names), fh)
        return P.read_dump(d)

    def dry_biomes(self, names):
        """Those of the named biomes that let no river show."""
        r = self.call("jawa/get_defs", defs=";".join("BiomeDef/" + n for n in sorted(names)), fields="allowRivers", limit=1000)
        rows = {d["defName"]: d.get("fields", {}).get("allowRivers") for d in r["defs"] if d["found"]}
        odd = [n for n in names if str(rows.get(n)).lower() not in ("true", "false")]
        if odd:
            raise GameSays("the game does not say whether %s lets a river show" % ", ".join(sorted(odd)))
        return sorted(n for n in names if str(rows[n]).lower() == "false")

    def places(self):
        return self.call("jawa/world_objects_get", limit=100000)["objects"]

    def regions(self):
        return self.call("jawa/world_features_get", limit=100000)["features"]

    def tiles(self, ids):
        ids = list(dict.fromkeys(ids))
        out = {}
        for start in range(0, len(ids), 2000):
            batch = ids[start:start + 2000]
            r = self.call("jawa/world_state_get", tiles=",".join(map(str, batch)))
            states = {t.id: t for t in map(P.Tile.parse, r["lines"])}
            if states.keys() != set(batch) or len(r["lines"]) != len(batch):
                raise GameSays("tile readback did not match the requested tiles")
            out.update(states)
        return out

    def selected(self):
        """The surface tile the user has clicked, or None."""
        r = self.call("jawa/world_selection")
        return r["tile"] if r["tile"] >= 0 and r["isSurface"] else None

    # ---- writing ---------------------------------------------------------------------------------------------------
    def put(self, tiles):
        """Write tile states, whole and all or nothing; the game reads each one back."""
        if not tiles:
            return
        path = os.path.join(self.folder, "put.txt")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(t.line() for t in tiles))
        self.call("jawa/world_state_put", path=win(path))

    def show_edit(self):
        self.call("jawa/world_commit")

    # ---- looking ---------------------------------------------------------------------------------------------------
    def look(self, tile=None, altitude=None, select=True):
        self.call("jawa/world_view", show=True, northUp=True, **{k: v for k, v in
                  (("centerTile", tile), ("altitude", altitude)) if v is not None})
        if tile is not None and select:
            self.call("jawa/world_selection", select=tile)

    def picture(self, to):
        """A picture of the game window, with no menus over it, copied to `to`. The selected tile is selected again after."""
        was = self.selected()
        self.call("jawa/clear_ui")
        name = "maptable_%d" % int(time.time() * 1000)
        src = unix(self.call("jawa/take_screenshot", fileName=name)["filePath"])
        end, size = time.time() + SHOT_S, -1
        while time.time() < end:
            now = os.path.getsize(src) if os.path.exists(src) else -1
            if now > 0 and now == size:
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.move(src, to)
                if was is not None:
                    self.call("jawa/world_selection", select=was)
                return to
            size = now
            time.sleep(0.25)
        raise GameSays("no picture landed at %s in %d s" % (src, SHOT_S))
