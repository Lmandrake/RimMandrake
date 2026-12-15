"""The production Ignition scenes on the shared saved range."""
from contextlib import contextmanager
import json
from pathlib import Path
import sys

# LibraryDriver loads the adapter by filename without adding its directory to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import common as K
import dense
from scene_range import RangeFault
from scene_stations import Stage

# The scenarios and their members load by name at run time, never by a static import here: the range fingerprints each bay
# by the import walk of its row's module (range_live.bay_fingerprints), and every row once named this file, so an edit to any
# one scene restaged all 13 bays (about 75 minutes on ArchSmall, 2026-12-15). Each bay's module is now bay_<scenario>.py,
# which imports this core and, statically, only its own scenario and members.
SCENARIO_NAMES = ("dn_ash_storm", "dn_calm_air", "dn_each_effect_once", "dn_embers", "dn_fire_edge", "dn_fire_rules",
                  "dn_fire_weather", "dn_red_sun", "dn_steady_front", "dn_steady_works", "dn_turn_north", "dn_turning_wind")
MEMBER_NAMES = ("sc_ash", "sc_ash_storm", "sc_black", "sc_blast", "sc_breathing", "sc_cover", "sc_each_effect_once",
                "sc_embers", "sc_fan", "sc_fire_edge", "sc_fire_orders", "sc_fire_sense", "sc_fire_start_mark",
                "sc_fire_weather", "sc_foam_path_through_fire", "sc_hot_wall", "sc_incoming_fire_upwind", "sc_plumes",
                "sc_red_sun", "sc_settings", "sc_shelter", "sc_shimmer", "sc_turning_wind", "sc_whole_fire")
SETTINGS, BLAST = "sc_settings", "sc_blast"


def _load(name):
    import importlib
    return importlib.import_module(name)


class _ByName(dict):
    """{key: module}, each module imported on first use by its name (see SCENARIO_NAMES)."""

    def __init__(self, names, key):
        super().__init__()
        self._names, self._key, self._full = names, key, False

    def _fill(self):
        if not self._full:
            for name in self._names:
                module = _load(name)
                dict.__setitem__(self, getattr(module, self._key), module)
            self._full = True

    def __getitem__(self, k):
        self._fill()
        return dict.__getitem__(self, k)

    def __iter__(self):
        self._fill()
        return dict.__iter__(self)

    def __len__(self):
        self._fill()
        return dict.__len__(self)

    def __contains__(self, k):
        self._fill()
        return dict.__contains__(self, k)

    def get(self, k, default=None):
        self._fill()
        return dict.get(self, k, default)

    def keys(self):
        self._fill()
        return dict.keys(self)

    def values(self):
        self._fill()
        return dict.values(self)

    def items(self):
        self._fill()
        return dict.items(self)


SCENARIOS = _ByName(SCENARIO_NAMES, "SCENARIO")
MEMBERS = _ByName(MEMBER_NAMES, "SCENE")

# The old dense map was 200 cells across. Preserve that station packing and give
# the bay wall a separate margin: Ignition's wind shadow reaches eight cells.
DENSE_WIDTH = 200
WALL_MARGIN = 10

BLAST_ROWS = {
    "blast_show_smoke": {"staged_door_shut", "staged_clean", "smoke_is_blast",
                         "smoke_downwind", "smoke_drifts"},
    "blast_show_soot_on_things": {"staged_soot_clean", "soot_wall_facing", "soot_wall_far_clean", "soot_floor"},
    "blast_show_soot_on_pawns": {"staged_soot_clean", "soot_on_pawns", "soot_far_clean"},
}


def members_of(name):
    if name == SETTINGS:
        return [MEMBERS[SETTINGS]]
    return [MEMBERS[member] for member in SCENARIOS[name].MEMBERS]


def stations(name):
    """Relative stations with the original first-fit order and member clear margins."""
    allocator = Stage(name, "settlement", (DENSE_WIDTH, DENSE_WIDTH))
    margin = getattr(SCENARIOS.get(name), "MARGIN", 0)
    for member in members_of(name):
        request = dict(member.STATION)
        request["margin"] = max(margin, request.get("margin", 0))
        x, z, w, h = allocator.give(**request)["rect"]
        yield member, (x + WALL_MARGIN, z + WALL_MARGIN, w, h)


def bay_size(name):
    rects = [rect for _, rect in stations(name)]
    return [max(rect[axis] + rect[axis + 2] for rect in rects) + WALL_MARGIN for axis in (0, 1)]


def starts_activity(def_name):
    # Fixture comps can register emitters or change map state at spawn, on a
    # later tick, or again after load. Their clocks start at trial tick zero.
    return def_name in {"Fire", "Campfire"} or def_name.startswith("RM_IgnitionFixture_")


def _checked(session, tool, **args):
    result = session._look(tool, **args)
    if not isinstance(result, dict) or result.get("success") is not True:
        raise RangeFault(f"{tool}: {result}")
    return result


class BayStation:
    def __init__(self, session, member, rect):
        self.session, self.tag, self.rect = session, dense.tag_of(member), rect
        self.aliases, self.acts, self.pawns = [], [], []

    def stage(self, *, station, things=None, cast=None, terrain=None):
        x, z, w, h = self.rect
        if tuple(station["size"]) != (w, h):
            raise RangeFault(f"{self.tag}: saved station size disagrees with the scene")
        inert = {}
        for alias, spec in (things or {}).items():
            if starts_activity(spec["thing"]):
                self.acts.append((alias, spec))
            else:
                inert[alias] = spec
        self.aliases = list(inert) + list(cast or {})
        prefix = self.tag + "_"
        quiet_cast = {}
        for alias, spec in (cast or {}).items():
            dx, dz = spec["at"]
            hostile = spec.get("faction") == "hostile"
            quiet_cast[prefix + alias] = dict(spec, faction="none") if hostile else spec
            self.pawns.append({"alias": prefix + alias, "cell": [x + dx, z + dz], "hostile": hostile})
        made = self.session.stage(station=self.rect, things={prefix + k: v for k, v in inert.items()},
                                  cast=quiet_cast, terrain={prefix + k: v for k, v in (terrain or {}).items()})
        return {alias.removeprefix(prefix): value for alias, value in made.items()}


def _pin(session, pawns):
    if not pawns:
        return
    ids = {session._aliases[p["alias"]]: p["cell"] for p in pawns}
    result = _checked(session, "jawa/pen_pin", pawns=",".join(ids), includeHumanlike=True,
                      restore=False, ticks=600000)
    actual = {row["pawn"]: [row["x"], row["z"]] for row in result["pawns"] if row["job"] == "Wait"}
    # pen_pin selects animals and humanlikes. A mech is a real cast member too.
    # Order Wait without advancing the clock and confirm both job and position.
    missing = set(ids) - set(actual)
    for pawn in sorted(missing):
        job = _checked(session, "jawa/ordered_job", pawnId=pawn, jobDef="Wait", waitTicks=0)
        if job.get("afterJobDef") != "Wait" or job.get("nowRunningRequested") is not True:
            raise RangeFault(f"range cast did not take Wait: {pawn}: {job}")
    if missing:
        rows = _checked(session, "jawa/list_pawns", limit=10000)["pawns"]
        actual.update({p["id"]: [p.get("x"), p.get("z")] for p in rows if p["id"] in missing})
    if actual != ids:
        raise RangeFault(f"range cast did not wait at the saved stations: expected {ids}, got {actual}")


def clear_undestroyables(session):
    """Despawn the map-generation things that clear_area cannot destroy (a SteamGeyser) before a bay is staged on them.
    Danger it guards: a plant staged on a geyser's cell is dropped when the saved range loads, and the bay's group alias then
    names a thing that is gone (UNKNOWN_THING: Plant_Grass64063 on SteamGeyser49171 at (39, 97), dn_steady_front and
    dn_fire_edge, sitting of 2026-12-14). No Ignition fixture is undestroyable, so earlier bays lose nothing.
    -> the number despawned."""
    got = _checked(session, "jawa/static_call", type="RimMandrake.Ignition.RM_CompAirFixture",
                   method="DespawnUndestroyablesForStage", args="current")
    try:
        return int(str(got.get("result", "0")).strip())
    except ValueError:
        raise RangeFault(f"DespawnUndestroyablesForStage returned {got.get('result')!r}")


def stage(session, bay):
    name = bay["name"]
    x, z, w, h = bay["rect"]
    needed = bay_size(name)
    if w < needed[0] or h < needed[1]:
        raise RangeFault(f"{name}: bay {bay['rect']} cannot hold stations requiring {needed}")
    state = {"name": name, "members": {}, "undestroyables_cleared": clear_undestroyables(session)}
    pawns = []
    for member, (dx, dz, sw, sh) in stations(name):
        rect = (x + dx, z + dz, sw, sh)
        station = BayStation(session, member, rect)
        reader = K.Reader(station)
        member.stage_trial(station, reader)
        pawns.extend(station.pawns)
        state["members"][station.tag] = {"origin": rect[:2], "aliases": station.aliases,
                                         "acts": station.acts, "pawns": station.pawns}
    _pin(session, pawns)
    _checked(session, "jawa/map_commit")
    return state


def _hostile_faction(session):
    factions = _checked(session, "jawa/list_factions", includeHidden=True)["factions"]
    hostile = list(dict.fromkeys(row["defName"] for row in factions if row["hostile"]))
    if not hostile:
        raise RangeFault("cover: the saved world has no hostile faction")
    wanted = ";".join("FactionDef/" + name for name in hostile)
    defs = _checked(session, "jawa/get_defs", defs=wanted, fields="humanlikeFaction")["defs"]
    humanlike = {row["defName"] for row in defs if row.get("fields", {}).get("humanlikeFaction") is True}
    for name in hostile:
        if name in humanlike:
            return name
    raise RangeFault(f"cover: no hostile humanlike faction among {hostile}")


def _activate(session, members, state):
    """Release only the trial's cast and place only the deferred emitters."""
    hostile_ids = []
    hostile_faction = None
    for member in members:
        tag = dense.tag_of(member)
        part = state[tag]
        for pawn in part.get("pawns", ()):
            alias = pawn["alias"]
            pos = K.Reader(session).read("pos", alias, "positionInt")
            if pos["state"] != K.OK or K.pos_cell(pos["v"]) != tuple(pawn["cell"]):
                raise RangeFault(f"{alias}: saved cast should be at {pawn['cell']}, read {pos}")
            result = _checked(session, "jawa/stop_job", pawnId=session._aliases[alias], mode="stopall")
            if result.get("beforeJob") != "Wait" or result.get("afterJob") == "Wait":
                raise RangeFault(f"{alias}: could not release the saved Wait job: {result}")
            if pawn["hostile"]:
                if hostile_faction is None:
                    hostile_faction = _hostile_faction(session)
                pawn_id = session._aliases[alias]
                _checked(session, "jawa/set_pawn_faction", pawn=pawn_id, faction=hostile_faction)
                hostile_ids.append(pawn_id)
        x, z = part["origin"]
        things = {}
        for alias, spec in part["acts"]:
            at = spec["at"]
            grouped = isinstance(at[0], (list, tuple))
            cells = [(x + dx, z + dz) for dx, dz in (at if grouped else [at])]
            things[tag + "_" + alias] = dict(spec, at=cells if grouped else cells[0])
        if things:
            # Absolute cells omit the station clear. This only adds the tick-zero
            # acts, including grouped fixtures whose aliases the readers need.
            session.stage(things=things)
    if hostile_ids:
        pawns = _checked(session, "jawa/list_pawns", faction="hostile", limit=10000)["pawns"]
        if set(hostile_ids) != {pawn["id"] for pawn in pawns}:
            raise RangeFault(f"cover: hostile census differs from the staged crossers: expected {hostile_ids}, got {pawns}")


def play_members(session, members, state, advance=None):
    def collect(member, member_session, reader):
        part = state[member_session.tag]
        member_session.own.update(part["aliases"])
        member_session.own.update(alias for alias, _ in part["acts"])
        reader.origin = tuple(part["origin"])
        member_session.staged.set()
        member.read_trial(member_session, reader)

    _activate(session, members, state)
    return dense.collect_all(session, members, collect=collect, real_run=advance)


@contextmanager
def _settings_overlay(session, setting_aliases):
    if setting_aliases is None:
        yield
        return

    # The existing bridge applies and restores a settings overlay with its hand.
    # Reopen the hand on the same paused map and bind the same saved things.
    import scene

    def end():
        session._end_hand("close", session.id)
        session._insession = False

    def arm(overlay=None):
        rec = session._receipt("ignition.range.settings")
        session._arm({"did": []}, session.contract, rec, overlay=overlay)
        scene.names._bind(session, rec, setting_aliases)

    end()
    try:
        arm(json.dumps(MEMBERS[SETTINGS].overlay()))
        yield
    finally:
        if session._insession:
            end()
        arm()


def _reading(rows, readings, *, error=None, capture=None):
    evidence = {"rows": rows, "observations": readings}
    if error:
        evidence["cause"] = error
    if capture:
        shot = readings.get(capture)
        if not shot or shot["state"] != K.OK or not shot["v"]:
            error = f"{capture}: {shot or 'capture was never attempted'}"
            evidence["cause"] = error
    verdicts = {r["verdict"] for r in rows}
    if error or not rows or verdicts & {"INVALID", "UNMEASURED"}:
        if not error and verdicts & {"INVALID", "UNMEASURED"}:
            evidence["cause"] = [row["text"] for row in rows if row["verdict"] in {"INVALID", "UNMEASURED"}]
        return {"value": "UNMEASURED", "evidence": evidence}
    return {"value": "FAIL" if "FAIL" in verdicts else "PASS", "evidence": evidence}


def read(session, staged):
    name = staged["name"]
    members = members_of(name)

    def advance(ticks):
        result = session.run(until=ticks, limit=ticks + 60)
        if result.why != "hit" or result.tick - result.tick_from != ticks:
            raise RangeFault(f"Ignition trial clock did not advance {ticks} ticks: {result}")

    try:
        settings = staged["members"].get("settings")
        aliases = ["settings_" + alias for alias in settings["aliases"]] if settings is not None else None
        with _settings_overlay(session, aliases):
            observed, _ = play_members(session, members, staged["members"], advance=advance)
    except Exception as exc:
        bars = [member.BAR for member in members]
        if any(m.SCENE == BLAST for m in members):
            bars += list(BLAST_ROWS)
        return {bar: _reading([], {}, error=f"{type(exc).__name__}: {exc}") for bar in bars}

    readings = {}
    for member in members:
        reader, _, error = observed[member.SCENE]
        rows = member.decide(reader.r)
        readings[member.BAR] = _reading(rows, reader.r, error=error)
        if member.SCENE == BLAST:
            for bar, ids in BLAST_ROWS.items():
                # The live smoke shape is kept for the fresh judge. The original
                # numeric rows decide the smoke's material and movement.
                capture = "shot.smoke_show" if bar == "blast_show_smoke" else None
                readings[bar] = _reading([r for r in rows if r["id"] in ids], reader.r,
                                         error=error, capture=capture)
    return readings
