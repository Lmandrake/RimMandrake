"""Run modcheck chains on a quiet-range bay: the stage half up to the chain's start mark, the read half after the save.

Boundary: design/specs/2026-12-10-quiet-range/boundary.md, "Modcheck chains on the range".
Tests: src/RimMandrake/Utils/selftest_scene_modcheck.py.

A modcheck chain (modcheck/suite.py) stages, acts and reads in one function. A chain that marks the end of its staging
(a `START_MARK(t, sid)` call) splits in two without a rewrite:

- stage: the chain runs live up to its mark. Every bay write it makes (REPLAYED) is recorded with its answer. The mark
  ends the chain. The range saves the bay as it stands.
- read: the chain runs again on the loaded range. Before the mark, each bay write is answered from the record (its
  effect is in the saved range) and is never sent again; every other call (a read, research, Mod Settings, the clock) is
  live, because research and settings are not the bay's: another bay's staging, or the settings file, changed them since.
  After the mark every call is live.

A read never sends a bay write that the stage made. A replayed call that differs from the recorded call (another tool
or other arguments) ends the run UNMEASURED: the instrument, not the mod, diverged.

A run's cast works only in the run's sub-bay (`confine_to`): one allowed area, painted to the active run's rectangle,
binds each colonist the run spawns. On the shared range a free colonist otherwise takes another bay's work (seen live,
2026-12-11: sc_uninstall_during_repair's colonist never delivered to its own repair in 30000 ticks of staging).

Inside a range session, `jawa/safe_advance` (refused by an open scene session) is the session clock, and a save then a
load of the same name is a session-aware reload that re-arms the range pins and the quiet profile.
"""
import json
import sys
import time
import math

# Bay writes: their effect is in the saved range. The stage records them; the read answers them from the record.
REPLAYED = frozenset((
    "jawa/build_batch", "jawa/set_terrain_batch", "jawa/spawn_pawn", "jawa/spawn_batch", "jawa/set_work_priority",
    "jawa/processor_fill", "jawa/comp_set", "jawa/designate_batch", "jawa/destroy_batch", "jawa/install_blueprint",
    "jawa/set_draft", "jawa/storage_settings", "jawa/set_terrain_designation",
))
MAP_TOOLS = ("jawa/world_tile_map_generate",)
RUN_AREA = "RM_RangeRun"    # the allowed area of the active run: its sub-bay, repainted for each run's stage and read


class Staged(BaseException):
    """The chain reached its start mark in the stage half. Subclassed from modcheck's StopAfter at bind time, so a
    component re-raises it instead of scoring it."""


class Diverged(Exception):
    pass


def _norm(args):
    return json.dumps(args, sort_keys=True, default=str)


class RangeBridge(object):
    """The `session` a modcheck TestContext calls, over a scene-library session."""

    def __init__(self, session, mode, record=None, confine=False):
        self.s = session
        self.confine = confine            # bind each player pawn spawned live to RUN_AREA
        self.mode = mode                  # "stage" | "replay" (read, before the mark) | "live" (read, after the mark)
        self.record = [] if record is None else list(record)
        self.replayed = 0
        self.calls = []                   # every call sent live after the mark: (tool, args), for chains that audit acts
        self.maps_made = False
        self.reloads = 0
        self.fail = Diverged              # context() swaps in the chain's own UNMEASURED expectation
        self.rect = None                  # the run's sub-bay (x, z, w, h) when confined; a chain reads it to keep its reads in its bay


    def _send(self, tool, args):
        # Every settings write carries the session's driver: a write without it is a standalone write, whose deviation
        # record then refuses each later write and restore of the session (NOT_THE_DRIVER; DirectSun rehearsal 2026-12-12,
        # the Forge's air heat set through mod_settings_fields' setField).
        if (tool == "jawa/mod_settings_field" and args.get("action") in ("set", "revert")) or (
                tool == "jawa/mod_settings_fields" and args.get("setField")):
            args = dict(args, driver=self.s.id)
        return self.s._look(tool, **args)

    def _ticks(self):
        out = self.s._look("jawa/time_clock")
        return out.get("ticksGame") if isinstance(out, dict) else None

    def advance(self, ticks):
        return self._advanced(self.s.run(until=int(ticks), limit=int(ticks) + 60, speed="Normal"), ticks)

    def advance_recorded(self, ticks, probes):
        """advance() in one s.run that records each probe ({name: a conds.PROBES probe dict}) as it plays: -> advance's
        dict and "track", the run's rows of those probes in trace order ({name, tick, st, v}; a probe's row is written
        on the run's first and last tick and on each tick its value changed). One run instead of a stop and a read
        each N ticks: a DirectSun herd watch of 5,000 ticks read each 30 ticks was 167 runs of about 18 calls each, the
        game paused between them."""
        import scene_cond
        tracks = [scene_cond.ProbeTrack(n, p) for n, p in sorted(probes.items())]
        result = self.s.run(until=int(ticks), limit=int(ticks) + 60, speed="Normal", record=tracks)
        out = self._advanced(result, ticks)
        rows = []
        with open(result.trace, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r.get("rec") == "track" and r.get("name") in probes:
                    rows.append({k: r.get(k) for k in ("name", "tick", "st", "v")})
        out["track"] = rows
        return out

    @staticmethod
    def _advanced(result, ticks):
        done = result.why == "hit" and result.tick - result.tick_from == int(ticks)
        return {"success": done, "state": "done" if done else "stopped", "executed": result.tick - result.tick_from,
                "tickTo": result.tick, "why": "%s%s" % (result.why, (": %s" % result.detail)
                                                        if getattr(result, "detail", None) else "")}

    def reload(self, save):
        """A save made in the scene, loaded back: the range's own load, then its pins and quiet profile again."""
        s = self.s
        # From here to the re-arm the quiet profile is down by this adapter's own act. The range driver renews its controls
        # before any call once a renewal is due (range_live.LibraryDriver.refresh_environment), and it read that gap as
        # 'SITE: quiet profile expired during the scene' (DirectSun rehearsal 7, ArchSmall 2026-12-13: the camp's fourth
        # save at 10:37:47, the fault 4 s later). The session carries the save's name while the gap lasts.
        s.range_quiet_down = save
        if s._insession:
            s._end_hand("close", s.id)
            s._insession = False
        s._load({"did": []}, save, s._receipt("range.chain.reload"))
        s._settle({"did": []}, save)
        self._await_entered()
        print("RELOAD %s: loaded, settled and entered; restore=%s" % (save, callable(getattr(s, "range_restore_scene", None))),
              file=sys.stderr, flush=True)
        if not callable(getattr(s, "range_restore_scene", None)):
            s._arm({"did": []}, s.contract, s._receipt("range.chain.rearm"))
        self.rearm_quiet()
        self.reloads += 1
        return {"success": True, "saveName": save}

    def rearm_quiet(self):
        """The scene's own pins and quiet profile armed again: after the chain's reload, and after a keeper save that took
        the profile down (keeper_check.save_keeper). A multi-map driver's own restore (range_restore_scene) when it set
        one. The session's range_quiet_down mark stays up until the profile is armed."""
        s = self.s
        restore = getattr(s, "range_restore_scene", None)
        if callable(restore):
            restore()
            s.range_quiet_down = None
            return
        # the scene's own pins and quiet profile (range_live.LibraryDriver.quiet sets session.range_quiet from the scene's
        # `disturbs`): every pin re-armed against a scene that disturbs time and temperature read (True, True) against
        # the driver's (False, False), 'pins expired during the scene' (DirectSun's camp reload, Steve1 2026-12-12)
        want = dict({"time": True, "temperature": True}, **(getattr(s, "range_quiet", None) or {}))
        pins = s._look("jawa/range_environment", action="arm", driver=s.id, time=want["time"], temperature=want["temperature"])
        if pins.get("timePinned") is not want["time"] or pins.get("temperaturePinned") is not want["temperature"]:
            raise self.fail("range pins did not re-arm after the chain's reload or keeper save")
        # the driver reads the pins on the maps they were armed on; a save of play loaded here has maps of its own ids
        # (WreckedMachines' from_saves_of_play, ArchSmall 2026-12-13: 'pins expired during the scene' at the next renewal)
        rearmed = getattr(s, "range_pins_rearmed", None)
        if callable(rearmed):
            rearmed(pins)
        pawns = s._look("jawa/list_pawns", limit=10000).get("pawns")
        if not isinstance(pawns, list):
            raise self.fail("cast census unread after the chain's reload or keeper save")
        spec = dict(profile="standard", version=1, clear=False, weather="Clear",
                    holdNeeds=",".join(str(p["id"]) for p in pawns))
        if want.get("except"):
            spec["except"] = want["except"]
        if s._look("jawa/calm_profile", action="arm", driver=s.id, spec=json.dumps(spec)).get("success") is not True:
            raise self.fail("quiet profile did not re-arm after the chain's reload or keeper save")
        s.range_quiet_down = None

    # Right after a load the bridge refuses every quiet-world and debug call until its lifecycle has entered the loaded
    # game; three DirectSun camp reloads on Steve1 (2026-12-12) lost the scene to a refused or dropped re-arm. The limit
    # guards a scene that waits for ever on a game that never enters; the state was seen to clear within about five
    # minutes once the driver stopped calling, so the limit is ten.
    ENTER_WAIT_S = 600.0
    ENTER_POLL_S = 2.0

    def _await_entered(self):
        end = time.monotonic() + self.ENTER_WAIT_S
        while True:
            out = self.s._look("jawa/static_call", type="Verse.Find", method="get_TickManager", args="")
            if not (isinstance(out, dict) and out.get("refused") and "has not entered this game" in str(out.get("error"))):
                return
            if time.monotonic() >= end:
                raise self.fail("the game was not entered %.0f s after the chain's reload: %s" % (
                    self.ENTER_WAIT_S, str(out.get("error"))[:200]))  # cut-ok: error message of a raised fault
            time.sleep(self.ENTER_POLL_S)

    def call(self, tool, **args):
        try:
            return self._route(tool, args)
        except Exception as exc:  # noqa: BLE001 - a refused or broken call says nothing about the mod
            if type(exc).__name__ == "ExpectationFailed" or isinstance(exc, Diverged):
                raise
            raise self.fail("%s: %s: %s" % (tool, type(exc).__name__, str(exc)[:300]))  # cut-ok: a message that a person reads; the record keeps the call itself

    def _route(self, tool, args):
        if self.mode == "replay" and tool in REPLAYED:
            if self.replayed >= len(self.record):
                raise self.fail("read made a bay write the stage never made: %s %s" % (tool, _norm(args)[:160]))  # cut-ok: a message that a person reads; the record keeps the call itself
            row = self.record[self.replayed]
            if row["tool"] != tool or _norm(row["args"]) != _norm(args):
                raise self.fail("read's bay write %s %s differs from the stage's %s %s"
                               % (tool, _norm(args)[:120], row["tool"], _norm(row["args"])[:120]))  # cut-ok: a message that a person reads; the record keeps the call itself
            self.replayed += 1
            return row["result"]
        if tool == "jawa/safe_advance":
            return self.advance(args.get("ticks", 0))
        if tool == "rimworld/save_game":
            # the profile stays down until the scene loads this save back (reload, above): the mark goes up first
            self.s.range_quiet_down = args.get("saveName") or "a scene save"
            self.s._look("jawa/calm_profile", action="leave", driver=self.s.id)
            return self._send(tool, args)
        if tool == "rimworld/load_game_ready":
            return self.reload(args["saveName"])
        if tool in MAP_TOOLS:
            self.maps_made = True
        result = self._send(tool, args)
        if self.confine and tool == "jawa/spawn_pawn" and args.get("faction") == "player":
            for row in (result or {}).get("pawns") or []:
                back = self._send("jawa/set_player_settings", {"pawnId": row.get("id"), "area": RUN_AREA})
                if (back or {}).get("area") != RUN_AREA:
                    raise self.fail("spawned %s did not take the run's area: %s" % (row.get("id"), str(back)[:160]))  # cut-ok: a message that a person reads
        if self.mode == "stage" and tool in REPLAYED:
            self.record.append({"tool": tool, "args": args, "result": result})
        if self.mode == "live":
            self.calls.append((tool, args))
        return result


def bind(validation):
    """The modcheck names this module needs, from the module objects that `validation` imported."""
    import sys
    suite_mod = sys.modules[validation.Suite.__module__]
    global Staged
    if not issubclass(Staged, suite_mod.StopAfter):
        Staged = type("Staged", (suite_mod.StopAfter,), {"__doc__": Staged.__doc__})
    return suite_mod


def context(validation, bridge, anchor):
    """A modcheck TestContext on the bridge, with the range's clock."""
    suite_mod = bind(validation)
    bridge.fail = lambda why: validation.ExpectationFailed("UNMEASURED: replay or reload diverged: " + why)

    class RangeContext(suite_mod.TestContext):
        def wait_ticks(self, n, _chunk=2000):
            if not self._guard():
                return None
            out = bridge.advance(n)
            self._record("wait_ticks(%d) [range clock] -> %s" % (n, out["executed"]), out)
            if not out["success"]:
                raise validation.ExpectationFailed("UNMEASURED: the range clock stopped after %s of %d tick(s): %s"
                                                   % (out["executed"], n, out["why"]))
            return out

        def screenshot(self, *a, **kw):
            try:
                return suite_mod.TestContext.screenshot(self, *a, **kw)
            except Exception as exc:  # noqa: BLE001 - a capture is evidence, never a verdict
                self._record("screenshot failed: %s" % exc, None)
                return None

    t = RangeContext(bridge, anchor=tuple(anchor))
    t.feed = False          # the quiet profile holds every cast need; feeding would move them
    return t


def run_chain(validation, chain, bridge, anchor):
    """Run one registered chain on the bridge. -> (marked, [component dicts])."""
    names = dict(validation.suite.chains)
    t = context(validation, bridge, anchor)
    class IncompleteReplay(Staged):
        """Stop at the mark before the chain can act on an incomplete replay."""

    def range_mark(ctx, sid):
        if bridge.mode == "stage":
            raise Staged(sid)
        if bridge.mode == "replay" and bridge.replayed != len(bridge.record):
            raise IncompleteReplay("read replayed %d of the stage's %d bay writes"
                                   % (bridge.replayed, len(bridge.record)))
        bridge.mode = "live"

    old = validation.START_MARK
    validation.START_MARK = range_mark
    marked = False
    try:
        names[chain](t)
    except IncompleteReplay as exc:
        t.components.append(_unmeasured(validation, "(replay)", "UNMEASURED: %s" % exc))
    except Staged:
        marked = True
    except Diverged as exc:
        t.components.append(_unmeasured(validation, "(replay)", "UNMEASURED: %s" % exc))
    finally:
        validation.START_MARK = old
    if bridge.mode == "live":
        marked = True
    return marked, [dict(name=c.name, verdict=c.verdict, detail=str(c.detail or "")[:1500]) for c in t.components]  # cut-ok: a message that a person reads; the record keeps the call itself


def _unmeasured(validation, name, detail):
    import sys
    c = sys.modules[validation.Suite.__module__].Component(name, None, False)
    c.verdict, c.detail = "UNMEASURED", detail
    return c


def confine(session, rect):
    """Paint RUN_AREA to exactly `rect` (x, z, w, h): the cells where the active run's colonists may work."""
    out = session._look("jawa/paint_area", area=RUN_AREA, ops="%d,%d,%d,%d" % tuple(rect), value=True,
                        clearAreaFirst=True, createIfMissing=True) or {}
    if out.get("success") is not True or out.get("failedVerify") or out.get("trueCountNow") != rect[2] * rect[3]:
        raise Diverged("the run's area did not read back as %s: %s" % (list(rect), str(out)[:200]))  # cut-ok: a message that a person reads


def _confined(validation, session, rect):
    """-> None, or the UNMEASURED component of a run whose area could not be painted."""
    try:
        confine(session, rect)
    except Diverged as exc:
        return _unmeasured(validation, "(area)", "UNMEASURED: %s" % exc)
    return None


def stage_chain(validation, session, chain, anchor, confine_to=None):
    """confine_to: the run's sub-bay; the stage paints the run's area to it and binds each colonist the chain spawns."""
    if confine_to:
        bad = _confined(validation, session, confine_to)
        if bad is not None:
            return dict(chain=chain, anchor=list(anchor), marked=False, record=[],
                        stage_components=[dict(name=bad.name, verdict=bad.verdict, detail=bad.detail)])
    bridge = RangeBridge(session, "stage", confine=bool(confine_to))
    bridge.rect = list(confine_to) if confine_to else None
    marked, components = run_chain(validation, chain, bridge, anchor)
    return dict(chain=chain, anchor=list(anchor), marked=marked, record=bridge.record,
                stage_components=[] if marked else components)


def read_chain(validation, session, staged, live=False, confine_to=None):
    """live=True: a run whose start is placed in its read (it stages nothing in the range): every call is live.
    confine_to: the run's sub-bay, painted as the run's area before the read (its staged cast holds the area in the save)."""
    if confine_to:
        bad = _confined(validation, session, confine_to)
        if bad is not None:
            return dict(marked=False, components=[dict(name=bad.name, verdict=bad.verdict, detail=bad.detail)],
                        maps_made=False, reloads=0, live_calls=0)
    bridge = RangeBridge(session, "live" if live else "replay", staged["record"], confine=bool(confine_to))
    bridge.rect = list(confine_to) if confine_to else None
    marked, components = run_chain(validation, staged["chain"], bridge, staged["anchor"])
    return dict(marked=marked, components=components, maps_made=bridge.maps_made, reloads=bridge.reloads,
                live_calls=len(bridge.calls), windows_closed=close_pausing_windows(session))


def close_pausing_windows(session):
    """Close each game window that a run left open and that pauses the game (forcePause, not a debug window) -> [its
    type and title], [] when none, or ["COULD NOT LOOK: ..."] when the window list is unread. A run that ended with one
    open stalled every later run of the range: the research-finished Dialog_NodeTree of sc_study_opens_first_project
    left each later read of the scene "force-paused" (rehearsal 2026-12-12). The run's own reading stands; the window is
    named beside it."""
    listing = session._look("jawa/window_list_close", action="list") or {}
    if listing.get("success") is not True:
        return ["COULD NOT LOOK: the window list is unread: %s" % str(listing)[:120]]  # cut-ok: a message that a person reads
    closed = []
    for w in sorted(listing.get("windows") or [], key=lambda w: -int(w.get("index") or 0)):
        if w.get("forcePause") and not w.get("isDebug"):
            back = session._look("jawa/window_list_close", action="close", index=w.get("index")) or {}
            closed.append("%s %r%s" % (w.get("type"), w.get("optionalTitle") or (w.get("text") or "")[:80],
                                       "" if back.get("success") else " (NOT closed: %s)" % str(back)[:80]))  # cut-ok: a message that a person reads
    return closed


def run_reading(components):
    """One run's verdict, by the rule "spoiled is not failed": a FAIL decides; an UNMEASURED after it is spoiled_by it."""
    failed = [c for c in components if c["verdict"] == "FAIL"]
    if failed:
        return "FAIL", failed[0]["name"]
    if not components or any(str(c["verdict"]).startswith("UNMEASURED") or c["verdict"] in (None, "NOT_RUN")
                             for c in components):
        return "UNMEASURED", None
    return "PASS", None


def bar_reading(runs):
    """{run: components} of the runs that decide one bar -> {"value", "evidence"}."""
    evidence, values = {}, []
    for run, components in sorted(runs.items()):
        value, by = run_reading(components)
        values.append(value)
        evidence[run] = dict(value=value, components={c["name"]: "%s: %s" % (c["verdict"], c["detail"][:1500])  # cut-ok: a message that a person reads; the record keeps the call itself
                                                      if c["verdict"] != "PASS" else "PASS" for c in components})
        if by:
            evidence[run]["spoiled_by"] = by
    if not values:
        return {"value": "UNMEASURED", "evidence": "no run of this scene decides the bar"}
    value = "FAIL" if "FAIL" in values else "UNMEASURED" if "UNMEASURED" in values else "PASS"
    return {"value": value, "evidence": evidence}


def split_runs(split, deciders, out):
    """A range scene read run by run (split_read.Split): a run whose read raised gets one UNMEASURED component naming
    the error, so only the bars it decides go unread; each such bar's evidence carries `read_error` (scene_range
    records it as a fault) and every reading of a run after the error names it (`read_after_error`). -> out."""
    for bar, reading in out.items():
        for run in deciders.get(bar, ()):
            error = split.error(run)
            if error and isinstance(reading.get("evidence"), dict):
                reading["evidence"].setdefault("read_error", error)
    return split.mark(out, {bar: deciders.get(bar, ()) for bar in out})


def error_components(error):
    """The components of a run whose read raised: one UNMEASURED row that names the error (never a FAIL)."""
    return [dict(name="(read error)", verdict="UNMEASURED", detail="UNMEASURED: the run's read raised %s" % error["why"])]


def pack(sizes):
    """Square sub-bays of the given sides in rows, in order. -> ([(dx, dz, side)], (width, height))."""
    total = sum(s * s for s in sizes)
    limit = max(max(sizes), int(math.ceil(math.sqrt(total) * 1.15)))
    out, x, z, row = [], 0, 0, 0
    for side in sizes:
        if x and x + side > limit:
            x, z, row = 0, z + row, 0
        out.append((x, z, side))
        x += side
        row = max(row, side)
    width = max(dx + s for dx, _, s in out)
    return out, (width, z + row)


def loaded_maps(session):
    """The loaded maps: `jawa/set_current_map mapId=-1` refuses and lists them under `details` (read live, 2026-12-11)."""
    listing = session._look("jawa/set_current_map", mapId=-1) or {}
    return listing.get("loadedMaps") or (listing.get("details") or {}).get("loadedMaps") or []


def home_map(session):
    maps = loaded_maps(session)
    info = session._look("jawa/map_info")
    home = next((m for m in maps if m.get("tile") == info.get("tile")), None)
    if home is None:
        raise Diverged("the range's map is not in the loaded maps: %s" % str(maps)[:200])  # cut-ok: a message that a person reads; the record keeps the call itself
    return home


def go_home(session, home, keep):
    """Back to the range map after a run that generated world maps. Each loaded map whose id is not in `keep` (the maps
    loaded before the run: the range and the green room) is dropped."""
    for m in loaded_maps(session):
        if m.get("tile") != home["tile"] and m.get("mapId") not in keep:
            session._look("jawa/settlement_remove", mode="map", tile=m["tile"])
    session._look("jawa/set_current_map", mapId=home["mapId"])
    if session._look("jawa/map_info").get("tile") != home["tile"]:
        raise Diverged("could not return to the range map on tile %s" % home["tile"])


def go_away(session, home):
    """To a loaded map other than the range map (the scene library's green room): a run that counts what stands on the
    current map before it generates its own must not count the range's bays."""
    other = next((m for m in loaded_maps(session) if m.get("tile") != home["tile"]), None)
    if other is None:
        raise Diverged("no loaded map besides the range map")
    session._look("jawa/set_current_map", mapId=other["mapId"])
    return other

