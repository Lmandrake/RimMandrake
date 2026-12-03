"""common.py -- what the 19 Ignition scenes share: readings with three states, check rows, the live runner.

A scene module (sc_<name>.py in this folder) has five parts:
  BAR, SCENE, FEATURE   the bar it decides, its scenes.json id, the settings switch its planted fault turns off
  contract()            the scene library contract: it reads only vanilla state of staged things, so an absent Ignition
                        runtime can never stop the run as "unknown"; the mod is decided by the check rows
  collect(s, rd)        the live half: stage, play, read. Every value goes through `rd` (a Reader) into one dict
  decide(readings)      the pure half: readings -> check rows [{"id", "verdict", "text"}]; offline-testable
  GOOD, PLANTS          readings of a game that has the behaviour, and named wrong games (selftest_ignition_scenes.py)

Frames. A scene writes every cell in STATION cells (relative to its station's corner), as s.stage takes them. Map-sized
fields, picture rectangles, act cells and positions are MAP cells in the game. `stage(s, rd, ...)` stages and records the
station's corner (read back from what the game made); the Reader then turns each station cell into a map cell for a read,
a picture or an act (`rd.at`), and each position it reads back into a station cell (`rd.pos`). A corner that could not be
read back stops the scene (never a silent (0, 0)).

A reading is a dict {"state": "ok"|"absent"|"unread", "v": value, "detail": text}:
  ok      the value was read
  absent  the mod is loaded (scene.open required it) and a name that runtime_surface.md promises is not there: the
          behaviour is missing, so a row that needs it is FAIL (test first: red where the behaviour is missing)
  unread  the game could not give the value (gone, unbound, an engine error): the row is UNMEASURED, never PASS or 0
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import surface as S  # noqa: E402

GAME = "ArchSmall"                 # a scene's default game; `scene.py accept <file> --game <name>` names another
MAP = None                         # None: the game's stage save (stage_map.py make <game> --kind settlement), which gives
                                   # s.stage(station=dict(...)) its allocator; a fresh quicktest map has none (NO_STAGE)


def stage_save(game):
    """-> the stage save name stage_map.py makes on a game: RM_Stage_<Game>_settlement."""
    return "RM_Stage_%s_settlement" % game

OK, ABSENT, UNREAD = "ok", "absent", "unread"
_PROMISED = S.all_names()
_MISSING_NAME = re.compile(
    r"\b(?:no field|no comp of class|(?:no|unknown) \w*def(?: named)?) '([\w.]+)'",
    re.IGNORECASE,
)
_NO_COMPS = re.compile(r"step 'comp<([\w.]+)>': [\w.+]+ has no comps$")


def ok(v):
    return {"state": OK, "v": v, "detail": ""}


def absent(detail="not in the runtime"):
    return {"state": ABSENT, "v": None, "detail": detail}


def unread(detail="could not look"):
    return {"state": UNREAD, "v": None, "detail": detail}


def classify(state, v, detail):
    """Classify an explicit missing surface name as absent and other read faults as unread."""
    if state == "ok":
        return ok(v)
    d = str(detail or "")
    if state == "error":
        missing = _MISSING_NAME.search(d) or _NO_COMPS.search(d)
        if missing and missing[1].rsplit(".", 1)[-1] in _PROMISED:
            return absent(d)
    return unread("%s: %s" % (state, d))


class FrameUnknown(Exception):
    """The station's corner was not read back, so no station cell can be turned into a map cell."""


def stage(s, rd, station=None, cast=None, things=None, terrain=None):
    """s.stage, then record the station's corner on the Reader (rd.origin). -> the Cast."""
    got = s.stage(station=station, cast=cast, things=things, terrain=terrain)
    rd.origin = origin_of(got, station, cast, things)
    return got


def _cell_of(made):
    cell = getattr(made, "cell", None)
    if isinstance(cell, (tuple, list)) and len(cell) >= 2 and getattr(made, "state", "ok") == "ok":
        return int(cell[0]), int(cell[1])
    return None


def origin_of(got, station, cast=None, things=None):
    """-> the map cell of the station's corner: (x, z) of a rectangle station; (0, 0) with no station (positions are map
    cells); else read back from the first staged single cell whose made cell the game reported; None when none was."""
    if station is None:
        return (0, 0)
    if isinstance(station, (tuple, list)) and len(station) == 4:
        return (int(station[0]), int(station[1]))
    for specs in (things or {}, cast or {}):
        for alias, spec in specs.items():
            at = spec.get("at") if isinstance(spec, dict) else None
            made = (got or {}).get(alias) if hasattr(got, "get") else None
            if isinstance(at, tuple) and len(at) == 2 and not isinstance(made, list):
                c = _cell_of(made)
                if c is not None:
                    return (c[0] - at[0], c[1] - at[1])
            if isinstance(at, list) and at and isinstance(made, list) and len(made) == len(at):
                c = _cell_of(made[0])
                if c is not None:
                    return (c[0] - at[0][0], c[1] - at[0][1])
    return None


def pos_cell(v):
    """A positionInt value ("x,y,z", "x,z" or a list) -> (x, z) map cell, or None."""
    try:
        if isinstance(v, str):
            p = [int(float(n)) for n in v.strip("() ").split(",")]
        elif isinstance(v, (list, tuple)):
            p = [int(n) for n in v]
        else:
            return None
        return (p[0], p[2]) if len(p) == 3 else (p[0], p[1])
    except (TypeError, ValueError, IndexError):
        return None


class Reader(object):
    """Reads through one open scene library session into one dict of readings."""

    def __init__(self, s):
        self.s, self.r, self.origin = s, {}, None

    def at(self, c):
        """A station cell -> its map cell (for an act's cell or at). Raises FrameUnknown before the corner is known."""
        if self.origin is None:
            raise FrameUnknown("the station's corner is unknown: stage with common.stage(s, rd, ...) first")
        return (self.origin[0] + int(c[0]), self.origin[1] + int(c[1]))

    def rect(self, r):
        """A station rectangle (x, z, w, h) -> the map rectangle."""
        x, z = self.at((r[0], r[1]))
        return (x, z, r[2], r[3])

    def pos(self, key, target, path="positionInt"):
        """Read a position and keep it as a STATION cell (x, z)."""
        got = self.read(key, target, path)
        if got["state"] == OK:
            c = pos_cell(got["v"])
            if c is None or self.origin is None:
                got = unread("the position %r could not be turned into a station cell" % (got["v"],))
            else:
                got = ok((c[0] - self.origin[0], c[1] - self.origin[1]))
            self.r[key] = got
        return got

    def read(self, key, target, path):
        try:
            val = self.s.read(target, path)
            got = classify(getattr(val, "state", "error"), getattr(val, "v", None) if getattr(val, "state", "") == "ok" else None,
                           getattr(val, "detail", ""))
        except Exception as e:   # a refusal or a fault of one read is that reading's state, never a number
            got = classify("error", None, "%s: %s" % (type(e).__name__, e))
        self.r[key] = got
        return got

    def map_field(self, key, field, cell=None):
        """A map-component field; `cell` (a station cell) for a map-sized array."""
        return self.read(key, "map", S.mp(field, None if cell is None else self.at(cell)))

    def cells(self, key, field, cells):
        """One reading per cell of a map-sized field, in one call on one tick: key -> list of values (a list reading)."""
        cells = [self.at(c) for c in cells]
        try:
            vals = self.s.read_many(reads=[("map", S.mp(field, c)) for c in cells])
            per = [classify(getattr(x, "state", "error"), getattr(x, "v", None) if getattr(x, "state", "") == "ok" else None,
                            getattr(x, "detail", "")) for x in vals]
        except Exception as e:
            per = [classify("error", None, "%s: %s" % (type(e).__name__, e))] * len(cells)
        self.r[key] = merge(per)
        return self.r[key]

    def put(self, key, reading):
        self.r[key] = reading
        return reading

    def shot(self, key, rect, name):
        """A picture for the fresh judge; never a row. Its path is kept with the readings. rect: a STATION rectangle."""
        try:
            sh = self.s.shot(rect=self.rect(rect), name=name)
            self.r[key] = ok(getattr(sh, "path", None))
        except Exception as e:
            self.r[key] = unread("%s: %s" % (type(e).__name__, e))
        return self.r[key]


def thing_gone(reading):
    """A position read of a staged thing that is no longer on the map (destroyed, burned, cut): the library says the
    alias is unbound and no thing of that id was found."""
    d = str((reading or {}).get("detail", ""))
    return reading.get("state") != OK and ("gone" in d or "no thing" in d)


def merge(per):
    """A list of readings -> one reading of a list: absent when any is absent, unread when any is unread."""
    if any(p["state"] == ABSENT for p in per):
        return absent(next(p["detail"] for p in per if p["state"] == ABSENT))
    if any(p["state"] == UNREAD for p in per):
        return unread(next(p["detail"] for p in per if p["state"] == UNREAD))
    return ok([p["v"] for p in per])


def norm(readings):
    """Readings in the three-state form; a plain value (a fixture's shorthand) is an ok reading."""
    out = {}
    for k, v in (readings or {}).items():
        out[k] = v if isinstance(v, dict) and v.get("state") in (OK, ABSENT, UNREAD) else ok(v)
    return out


class Rows(object):
    """Check rows for scene.judge(checks=...). One row per program-decidable clause of the bar's pass and control."""

    def __init__(self, readings):
        self.r, self.rows = norm(readings), []

    def check(self, rid, text, pred, *keys):
        got = [self.r.get(k, unread("never read: %s" % k)) for k in keys]
        miss_abs = [k for k, g in zip(keys, got) if g["state"] == ABSENT]
        miss_un = [k for k, g in zip(keys, got) if g["state"] == UNREAD]
        if miss_abs:
            self.rows.append({"id": rid, "verdict": "FAIL", "text": "%s -- the mod does not store %s (behaviour missing)"
                              % (text, ", ".join(miss_abs))})
        elif miss_un:
            self.rows.append({"id": rid, "verdict": "UNMEASURED", "text": "%s -- could not read %s" % (text, ", ".join(miss_un))})
        else:
            try:
                good = bool(pred(*[g["v"] for g in got]))
                self.rows.append({"id": rid, "verdict": "PASS" if good else "FAIL",
                                  "text": "%s -- read %s" % (text, short([g["v"] for g in got]))})
            except (TypeError, ValueError, ZeroDivisionError, IndexError, KeyError) as e:
                self.rows.append({"id": rid, "verdict": "UNMEASURED", "text": "%s -- the readings could not be compared: %s"
                                  % (text, e)})
        return self.rows[-1]

    def staged(self, rid, text, pred, *keys):
        """A staging check: the opportunity really happened. FAIL here is INVALID (an apparatus fault), never the mod's."""
        row = self.check(rid, text, pred, *keys)
        if row["verdict"] == "FAIL" and "behaviour missing" not in row["text"]:
            row["verdict"] = "INVALID"
        return row


def short(v, n=160):
    t = json.dumps(v, default=str)
    return t if len(t) <= n else t[:n] + "..."


def verdict_of(rows):
    """-> PASS when every row passes; FAIL when one fails; INVALID / UNMEASURED otherwise (as scene.judge orders them)."""
    vs = [r["verdict"] for r in rows]
    if not vs:
        return "UNMEASURED"
    if "FAIL" in vs:
        return "FAIL"
    if "INVALID" in vs:
        return "INVALID"
    if "UNMEASURED" in vs:
        return "UNMEASURED"
    return "PASS"


# ---------------------------------------------------------------- geometry helpers the scenes share
import math  # noqa: E402


def ang(a, b):
    """The smallest difference between two bearings, in degrees (0..180)."""
    d = (float(a) - float(b)) % 360.0
    return d if d <= 180.0 else 360.0 - d


def bearing(x, z):
    """The bearing of a vector (degrees, CCW from +x), or None for a zero vector."""
    if abs(x) < 1e-9 and abs(z) < 1e-9:
        return None
    return math.degrees(math.atan2(z, x)) % 360.0


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


# ---------------------------------------------------------------- the live runner
def plant_overlay(feature):
    """The planted fault of every scene: its feature's switch off for the whole session (a declared settings overlay,
    put back at close). A green run has no overlay."""
    return {"name": "%s_off" % feature, "entries": [{"typeName": S.SETTINGS, "field": feature, "value": "False"}]}


def run(module):
    """`scene.py accept src/RimMandrake/Ignition/scenes/<sc>.py [--plant feature_off] [--game G]`: one session, the
    readings, the rows, the judge. Exit 0 SUCCESS, else the judge's code."""
    import scene
    planted = scene.plant()
    game = scene.LAUNCH.get("game") or getattr(module, "GAME", GAME)
    needs = {"mods": [S.MOD] + list(getattr(module, "NEEDS_MODS", [])),
             "map": getattr(module, "MAP", MAP) or stage_save(game), "calm": "standard"}
    if planted:
        feature = getattr(module, "FEATURE", None)
        if planted != "%s_off" % feature:
            raise scene.Refused("BAD_ARGS", "this scene plants only %s_off" % feature)
        needs["overlay"] = plant_overlay(feature)
    con = module.contract()
    with scene.open(game, contract=con, needs=needs) as s:
        rd = Reader(s)
        module.collect(s, rd)
        folder = s.run_dir
    rows = module.decide(rd.r)
    with open(os.path.join(folder, "readings.json"), "w", encoding="utf-8") as f:
        json.dump({"scene": module.SCENE, "bar": module.BAR, "plant": planted, "readings": rd.r, "rows": rows}, f,
                  indent=1, default=str)
    for row in rows:
        print("%-10s %s  %s" % (row["verdict"], row["id"], row["text"]))
    v = scene.judge(folder, checks=rows)
    print(v)
    out = getattr(v, "outcome", None) or (v.get("outcome") if isinstance(v, dict) else None)
    sys.exit(0 if out == "SUCCESS" else 1)


def final_run(s, con):
    """The judged run: the last run of the session plays the contract's end (scene_contracts/contract.md)."""
    return s.run(until=con.end, limit=con.limit)


def play(s, ticks):
    """Play n ticks and stop paused (a sampling step, not the judged run)."""
    return s.run(until=int(ticks), limit=int(ticks) + 60)


def standard_contract(claim, anchors, ticks=60):
    """A contract over vanilla state only: every anchor alias stands (exposure), the run plays `ticks` (success), and no
    anchor is gone (forbidden). The bar is decided by the check rows."""
    from scene import cond as c
    import scene
    return scene.contract(
        claim=claim, kind="A",
        exposure=[c.state(a, "positionInt") == "ok" for a in anchors],
        success=[c.played(ticks)] + [c.state(a, "positionInt") == "ok" for a in anchors],
        forbidden=[c.state(a, "positionInt") == "gone" for a in anchors],
        end=ticks, limit=ticks + 60)
