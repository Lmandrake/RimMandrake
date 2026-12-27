#!/usr/bin/env python3
"""scene - the scene library: ten names on which a live test of a mod is written. Read `scene.py help` first.

    python3   scene.py help [<name>]             the contract page of a name (no game)
    python3   scene.py judge <run_dir> [--rejudge] judge a kept call (no game)
    python.exe scene.py accept <script.py> [--plant P] [--game G]   run a committed script: clean inputs, commit hash on each
                                                  receipt, no keyboard; --game names the game to run on over the script's own
    python.exe scene.py explore <game> [--map M] an interactive prompt on an open session; each run is EXPLORED
    python.exe scene.py end-session <game>       end the session of a driver that died, and look at nothing (else: scene.attach)
    python3   scene.py tools <words>             find a bridge tool (no game)
    python3   scene.py raw-census                every s.raw call in the committed scenes, a proposal for a reviewer
    python.exe scene.py both-ways <script.py>    the green run, then the red run under the mutant that the program draws from the mod's
                                                  mutants.json, from one fixture save (scene_mutants.py)
    python.exe scene.py compare --plan <plan.py> --arms play1,play3,ultra,step --n 5 [--game ArchSmall]
                                                  one scene in each arm from one save, traces compared tick by tick (scene_compare.py)

A script: `import scene; from scene import cond as c`. Pages: scene_contracts/. Promises, limits and what is not promised:
design/specs/2026-11-23-scene-library/boundary.md. Exit of a command: 0 done, 1 the script stopped, 2 could not look, 3 refused."""
import ast
import difflib
import hashlib
import inspect
import json
import os
import posixpath
import re
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import scene_cond as cond  # noqa: E402
import scene_hands as hands  # noqa: E402
import scene_names as names  # noqa: E402
from scene_names import Contract, contract  # noqa: E402,F401
from scene_core import (CallFailed, Fault, NotBuilt, Receipt, Refused, Reply, ReplyLost, RunResult, Value, text)  # noqa: E402,F401

VERSION = "0.3.0"
PAGES = os.path.join(HERE, "scene_contracts")
NAMES = ("contract", "open", "stage", "run", "act", "read", "judge", "shot", "attach", "raw")
BUILT = NAMES                           # 0.3.0: all ten; verbs and pieces not built refuse NOT_BUILT by name
CONVERT = "RIMMANDRAKE_CONVERT_THREE_SCENES_SHOW_IF_TEN_NAMES_HELP"
OWED = {}
GAME_STATE = "RM_SCENE_STATE"           # the text in the game process: {"pid", "stamps", "session"}
EXPLORED = "EXPLORED"
SPEEDS = ("Normal", "Fast", "Superfast", "Ultrafast", "Step")   # Step: paused, the companion steps the tick (scene_compare.py)
CALM_PROFILES = ("standard",)
CALM_MINUTES = 240                      # the calm tool's own longest lease (design/specs/2026-11-23-calm-map/boundary.md)
# budget: danger=a run whose clock stands still never ends (a window that pauses the game); ends no work: the silence bound of a
# budget: progress guard: a clock that moves starts it again
STALL_S = 60.0                          # boundary.md LIMITS
# budget: danger=a load that never settles holds the scene and its game; never reached in the 14 days to 2026-11-24; no record
# budget: of its run
SETTLE_S = 600.0
CLOSE_RECORD_S = 20.0
CLOSE_SESSION_S = 60.0                  # the companion's writer drain limit (bridge-v2-hands/boundary.md)
POLL_S = 0.3
# The first status read of a run waits FIRST_POLL_S and each next wait doubles up to POLL_S: a run of 30 ticks closes in about
# 50 ms at Superfast, and a first read after a fixed POLL_S held the game paused 0.3 s for each of DirectSun's 690 herd-watch
# runs (208 s of 856 s, ArchBig 2026-12-14). A run that stays live is polled at POLL_S, as before.
FIRST_POLL_S = 0.02
LIFE_CYCLE = re.compile(r"(?:^rimworld/(?:load_game|load_game_ready|start_debug_game|start_debug_game_ready|go_to_main_menu)$)|^jawa/session$|"
                        r"quit|shutdown|restart|set_mods|mod_list_set|enable_mod|disable_mod|modsconfig")
OLD_LAYERS = {"validation_core", "helpers", "quiet_site", "scenelib", "scenes", "rimbridge_client", "modcheck", "clockgate", "rimdrive",
              "load_session", "scene_runner", "scene_world"}
PHASES = ("lock", "identify", "load", "settle", "calm", "provision", "arm")

WORLD = None                            # scene_world.RealWorld(), made on first use; a test puts its fake here
LAUNCH = {"mode": "script", "commit": None, "script": None, "plant": None, "game": None}   # scene.py accept / explore set this
# scene.py both-ways (scene_mutants.py) also sets: "overlay" (the red run's session overlay), "rands" (the green run's random
# states, written back by each s.run of the red run in order) and "run_dirs" (each session's run folder, appended)


def _world():
    global WORLD
    if WORLD is None:
        import scene_world
        WORLD = scene_world.RealWorld()
    return WORLD


def __getattr__(name):
    raise AttributeError("module 'scene' has no attribute %r; the ten names: %s" % (name, ", ".join(NAMES)))


def _not_built(name):
    return NotBuilt("NOT_BUILT", "%s is not built yet: %s builds it. Built today: %s. Until then `s.raw` reaches each tool, and the "
                    "run is EXPLORED" % (name, OWED.get(name, CONVERT), ", ".join(BUILT)))


# ------------------------------------------------------------------------------------------------- open
class PhaseReport(list):
    """Six phases, each {phase, state: done | refused | not reached, did: [], put_back: []}."""

    def __repr__(self):
        return "\n".join("%-9s %-11s %s%s" % (p["phase"], p["state"], "; ".join(p["did"]) or "nothing changed",
                                              " | put back: " + "; ".join(p["put_back"]) if p["put_back"] else "") for p in self)


def _game_key(game):
    sys.path.append(os.path.join(HERE, "..", "rimflow"))
    import game_names
    try:
        key = game_names.name_key(game) or game_names.key(game)
    except game_names.GameNameError:
        key = None
    # ALL, not GAMES: a headless game is taken only by a caller that names it, and this caller does
    if key is None or game_names.show_key(key) not in [n for n, _k, _m, _l in game_names.ALL]:
        raise Refused("UNKNOWN_GAME", "no game %r; the names: %s" % (game, game_names.known()))
    name = game_names.show_key(key)
    try:
        return name, key, game_names.letter(key)
    except game_names.GameNameError:
        raise Refused("GAME_HELD", "%s is driven from its own machine, through its test lane (infrastructure/stevedesktop/RUNBOOK.md); "
                      "from here use ArchSmall" % name)


def open(game, contract=None, needs=None, with_owner=None):  # noqa: A001 - the name of the contract page
    """Take one game, check its build, load the map, arm the recorders (scene_contracts/open.md).
    with_owner: his words that he is present (a scene's `--with-owner`): his sitting passes the game's pipe hold, and
    the lock records the words. Without them a pipe-held game is refused OWNER_HOLD."""
    W = _world()
    game = LAUNCH.get("game") or game        # `accept --game <name>`: the free game, named at the command line (never the environment)
    name, key, letter = _game_key(game)
    needs = dict(needs or {})
    odd = sorted(set(needs) - {"mods", "map", "calm", "overlay", "interferers", "declared", "provision"})
    if odd:
        raise Refused("BAD_ARGS", "needs takes mods, map, calm, overlay, interferers, declared and provision, not %s" % ", ".join(odd))
    provision_off = _provision_off(needs.get("provision"))
    if needs.get("calm") not in (None,) + CALM_PROFILES:
        raise Refused("BAD_ARGS", "no calm profile %r; the profiles: %s" % (needs["calm"], ", ".join(CALM_PROFILES)))
    if LAUNCH.get("overlay"):                  # the drawn mutant of a red run (scene_mutants.py): the scene cannot add its own
        if needs.get("overlay") not in (None, "none"):
            raise Refused("MUTANT_AND_OVERLAY", "a red run's session overlay is its mutant; remove the scene's own overlay from needs")
        needs["overlay"] = LAUNCH["overlay"]
    if "interferers" in needs:
        import scene_range
        declared = needs["interferers"]
        if not isinstance(declared, list):
            raise Refused("BAD_ARGS", "interferers is a list of named range interferers")
        try:
            scene_range.interferers(declared, dict(fires=[], hostiles=[], downed=[], errors=[], weather="Clear"))
        except scene_range.RangeFault as exc:
            raise Refused("BAD_ARGS", str(exc))
    overlay = needs.get("overlay")
    if overlay is not None and overlay != "none":
        if (not isinstance(overlay, dict) or set(overlay) != {"name", "entries"}
                or not isinstance(overlay["name"], str) or not overlay["name"].strip()
                or not isinstance(overlay["entries"], list) or not overlay["entries"]):
            raise Refused("BAD_ARGS", "needs['overlay'] takes 'none' or a name and a nonempty list of settings entries")
        for entry in overlay["entries"]:
            if (not isinstance(entry, dict) or not {"typeName", "field", "value"} <= set(entry)
                    or set(entry) - {"typeName", "field", "value", "key"}
                    or any(not isinstance(value, str) for value in entry.values())):
                raise Refused("BAD_ARGS", "an overlay entry takes string typeName, field, value and optional key")
        overlay = json.dumps(overlay, sort_keys=True)
    where = needs.get("map")
    if where is not None and not isinstance(where, str):
        raise Refused("BAD_ARGS", "needs['map'] is a fixture save by name or 'fresh:<kind>', not %r" % (where,))
    if where and not where.startswith("fresh:"):
        names, starts = W.canonical()
        low = where.lower()
        if low in [n.lower() for n in names] or any(low.startswith(x.lower()) for x in starts):
            raise Refused("CANONICAL_SAVE", "%s is a canonical world save (infrastructure/state/CANONICAL_SAVE.md); name a fixture, or "
                          "fresh:quicktest" % where)
    try:
        wanted = W.wanted(needs["mods"]) if needs.get("mods") else []
    except KeyError as e:
        raise Refused("BAD_ARGS", "needs['mods']: %s" % (e.args[0],))
    import site_watch
    declared = needs.get("declared") or []
    bad = site_watch.check_declared(declared) if isinstance(declared, list) else ["needs['declared'] is a list"]
    if bad:
        raise Refused("BAD_ARGS", "needs['declared'] (what the scene's contract lets stand on the map): " + "; ".join(bad))
    s = Session(W, name, key, letter, contract, with_owner=with_owner)
    s._interferers = needs.get("interferers")
    s._declared = declared
    report = PhaseReport({"phase": p, "state": "not reached", "did": [], "put_back": []} for p in PHASES)
    s.opened = report
    rec = s._receipt("scene.open")
    at = 0
    try:
        for at, step in enumerate((s._lock, lambda p: s._identify(p, wanted, where, rec), lambda p: s._load(p, where, rec),
                                   lambda p: s._settle(p, where), lambda p: s._calm(p, needs.get("calm"), rec),
                                   lambda p: s._provision(p, provision_off, rec), lambda p: s._arm(p, contract, rec, overlay))):
            step(report[at])
            report[at]["state"] = "done"
        s.receipt = s._finish(rec, did=["%s: %s" % (p["phase"], d) for p in report for d in p["did"]])
    except BaseException as e:
        report[at]["state"] = "refused"
        for phase, line in s._put_back():
            next(p for p in report if p["phase"] == phase)["put_back"].append(line)
        s.closed = True
        if isinstance(e, (Refused, Fault)):
            e.report = report
            e.args = ("%s\n%r" % (e, report),)
        raise
    return s


# ------------------------------------------------------------------------------------------------- the session
def _provision_off(value):
    """needs['provision'] -> None (provision: the default) or the reason it is off ("off: <why>"). Anything else refuses."""
    if value is None or value is True:
        return None
    if isinstance(value, str) and value.strip().lower().startswith("off:") and value.split(":", 1)[1].strip():
        return value.split(":", 1)[1].strip()
    raise Refused("BAD_ARGS", "needs['provision'] is absent (the colonists get food, water and full needs) or 'off: <the hunger, "
                  "thirst or scarcity this scene tests>', not %r" % (value,))


class State(object):
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __repr__(self):
        return ", ".join("%s=%r" % i for i in sorted(self.__dict__.items()))


class Session(object):
    def __init__(self, W, name, key, letter, contract=None, with_owner=None):
        self.W, self.game, self.key, self.letter, self.contract = W, name, key, letter, contract
        self.with_owner = with_owner.strip() if isinstance(with_owner, str) and with_owner.strip() else None    # his words that he is present (scene.open)
        # the pipe-hold reason of the run that started this scene (walk_stage.py --despite-hold WHY gives it to its rebuild
        # children in RM_DESPITE_HOLD): it passes the game's pipe hold only; his OWNER lock still refuses
        despite = os.environ.get("RM_DESPITE_HOLD")
        self.despite = despite.strip() if isinstance(despite, str) and despite.strip() else None
        self.id = "scn_" + uuid.uuid4().hex[:12]
        self.bridge, self.closed, self.opened, self.receipt = None, False, None, None
        self.build, self.pid, self.stamps, self.hand = None, None, [], None
        self._locked = self._calmed = self._recorded = self._insession = False
        self._taken = None                      # the id of the dead driver's session, when scene.attach made this one
        self._open_act = None
        self._tools, self._hands, self._run, self._dir, self._loaded = {}, {}, None, None, None
        self._tick = None
        self._aliases, self._shots = {}, set()  # alias -> thing id or [ids] (s.stage); the names of this run's pictures
        self._pawns = []                        # the ids of the cast that s.stage made or took: their needs are read at the close
        self._site = None                       # the cells s.stage put the camera on (test_camera.py); s.shot puts it back
        self._holds = {}                        # station id -> its colony hold (colony_holds.py), put back at the close
        self._stations = []                     # the ids of the stage stations that s.stage took (scene_stations.py)
        self._deviation = None
        self._deviation_supported = False
        self._release = None                    # True: every wanted mod's loaded code is its DLL committed at this commit
        self._map_kind = None                   # the kind its stage file names for the save that _load loaded
        self._stage_kind_error = None
        self._lost_session_open = None
        self._site_since = time.time()          # site_watch: the journal window of this session's quiet readings
        self._declared = []                     # needs['declared']: the interferers its contract lets stand
        self.site_reading = None                # the judged quiet reading written to the run folder at the close
        self.provisioned = None                 # the report of the open's provision phase (provision.py)
        self.fixture = None                     # {"name", "sha256"} of the save that _load loaded (scene_mutants.py: one fixture)
        self._begun = None                      # the status that the last _begin read (s.run starts from it)

    # ---- the bridge
    def _call(self, tool, **args):
        self._hands[tool] = self._hands.get(tool, 0) + 1
        return self.bridge.call(tool, args)

    def _look(self, tool, **args):
        """A call whose failure means that we could not look."""
        try:
            r = self._call(tool, **args)
        except (CallFailed, ReplyLost) as e:
            raise Fault("COULD_NOT_LOOK", detail="%s: %s" % (tool, e)) from e
        return r

    def _catalog(self):
        try:
            return self.bridge.tools()
        except (CallFailed, ReplyLost) as e:
            raise Fault("COULD_NOT_LOOK", detail="the bridge's tool list: %s" % e) from e

    def _get_state(self):
        """The text in the game process. -> dict. Another process's text (a child inherited it) reads as none."""
        r = self._look("jawa/static_call", type="System.Environment", method="GetEnvironmentVariable", args=GAME_STATE)
        if r.get("success") is not True:
            raise Fault("COULD_NOT_LOOK", detail="the process mark could not be read (a campaign game refuses jawa/static_call): %s" % str(r.get("message") or r))
        if r.get("result") in (None, "null", ""):
            return {"pid": self.pid, "stamps": [], "session": None}
        try:
            d = json.loads(r["result"])
            d["stamps"], d["session"], d["pid"]
        except (ValueError, KeyError, TypeError):
            raise Fault("COULD_NOT_LOOK", detail="the process mark is not readable text: %r" % (r["result"],))
        return d if d["pid"] == self.pid else {"pid": self.pid, "stamps": [], "session": None}

    def _set_state(self, d):
        want = json.dumps(d, sort_keys=True).replace("|", "/")      # '|' parts the arguments of jawa/static_call
        self._look("jawa/static_call", type="System.Environment", method="SetEnvironmentVariable", args="%s|%s" % (GAME_STATE, want))
        got = self._get_state()
        if got != json.loads(want):
            raise Fault("MARK_NOT_HELD", detail="the game did not keep the process mark: wrote %s, read %s" % (want, got))

    def _status(self):
        st = self._look("rimbridge/get_bridge_status").get("state")
        if not isinstance(st, dict) or "paused" not in st:
            raise Fault("COULD_NOT_LOOK", detail="the bridge status has no state: %r" % (st,))
        if st.get("tick") is not None:
            self._tick = st["tick"]
        return st

    # ---- receipts
    def _receipt(self, name, request=None):
        self._hands = {}
        rec = Receipt(name, request or name.split(".")[-1] + "_" + uuid.uuid4().hex[:10], commit=LAUNCH["commit"] or "none: not started by scene.py accept")
        rec.game = {"name": self.game, "session": self.id, "tick_before": self._tick, "tick_after": None}
        return rec

    def _begin(self, name, request=None):
        """The first reading of each name on an open session: is this still our process and our session, and how is it marked."""
        if self.closed:
            raise Refused("SESSION_CLOSED", "this session has ended; open a session")
        rec = self._receipt(name, request)
        try:
            d = self._get_state()
            if (d["session"] or {}).get("id") != self.id:
                raise Fault("SESSION_LOST", detail="the game process holds session %r, not %s: the game was restarted, or another driver ended this session" % (
                    (d["session"] or {}).get("id"), self.id))
            self.stamps = d["stamps"]
            self._begun = self._status()        # s.run starts from this read: a second read before its start cannot differ
            rec.game["tick_before"] = self._begun.get("tick")
        except Fault as e:
            raise self._fault_receipt(rec, e)
        return rec

    def _read_deviation(self, reply):
        self._deviation = reply.get("deviation")
        self._deviation_supported |= isinstance(self._deviation, dict)

    def _finish(self, rec, did=(), speed=None):
        """Close a receipt and save it. speed: the speed of an s.run (its receipt then carries the marks, _marks)."""
        rec.did += list(did)
        rec.build = self.build
        if self._deviation_supported:
            if self._insession:
                try:
                    reply = self._look(hands.SESSION, action="state")
                    self._read_deviation(reply if reply.get("success") is True and reply.get("driver") == self.id else {})
                except Fault:
                    self._deviation = None
            rec.deviation = self._deviation
            if self._deviation is None:
                rec.could_not_look.append("the game's deviation record could not be read")
        rec.hands = dict(self._hands)
        rec.game["tick_after"] = self._tick
        rec.stamps = sorted(set(self.stamps) | ({EXPLORED} if LAUNCH["mode"] == "explore" else set()) |
                            ({"PLANTED %s" % LAUNCH["plant"]} if LAUNCH.get("plant") else set()))
        if self._deviation_supported:
            row = self._deviation
            marks = {"DEVIATION_UNREADABLE"} if row is None else {
                stamp for field, stamp in (("tainted", "TUNED"), ("spoiled", "SPOILED"), ("processDirty", "PROCESS_DIRTY"),
                                           ("saveDirty", "SAVE_DIRTY"), ("stationDirty", "STATION_DIRTY")) if row.get(field) is True}
            rec.stamps = sorted(set(rec.stamps) | marks)
        if speed is not None:
            rec.marks = self._marks(speed)
            if self._stage_kind_error is not None:
                rec.could_not_look.append(self._stage_kind_error)
        self.W.save(os.path.join(self.run_dir, "receipts.jsonl"), json.dumps(rec.as_dict(), sort_keys=True, default=str) + "\n", append=True)
        return rec

    @property
    def run_dir(self):
        if self._dir is None:
            self._dir = self.W.run_dir("%s_%s" % (os.path.splitext(os.path.basename(LAUNCH["script"] or LAUNCH["mode"]))[0], self.game))
            acceptance = LAUNCH.get("acceptance")
            run = {
                "session": self.id, "game": self.game, "mode": LAUNCH["mode"], "commit": LAUNCH["commit"], "script": LAUNCH["script"],
                "contract": getattr(self.contract, "hash", None), "library": VERSION, "fixture": self.fixture,
                "plant": LAUNCH.get("plant"), "site_watch": 1}   # the close writes site.json; scene_judge gates on it
            if acceptance is not None:
                run["identity_pending"] = True
                acceptance["folders"][os.path.realpath(self._dir)] = self.id
            self.W.save(os.path.join(self._dir, "run.json"), json.dumps(run, indent=1, sort_keys=True))
            if isinstance(LAUNCH.get("run_dirs"), list):
                LAUNCH["run_dirs"].append(self._dir)
        return self._dir

    # ---- the six phases of open
    def _require_game_health(self):
        from game_watcher import BROKEN
        r = self.W.game_health(self.letter)
        if r.state in BROKEN:
            raise Refused("GAME_BROKEN", "%s: %s (%s). The Conductor must clear the broken game before a run." %
                          (self.game, r.state, r.detail))
        if r.state == "process_gone":
            raise Refused("NO_GAME", "%s: %s. Start the game before opening a scene." % (self.game, r.detail))
        if r.state == "could_not_look":
            return ["%s game watcher: %s" % (self.game, r.detail)]
        return []

    def _lock(self, p):
        purpose = "scene.open %s (%s)" % (self.id, LAUNCH["script"] or LAUNCH["mode"])
        kw = dict({"with_owner": self.with_owner} if self.with_owner else {}, **({"despite": self.despite} if self.despite else {}))
        r = self.W.lock_take(self.letter, purpose, **kw)
        if r["code"] == 75:
            raise Refused("GAME_HELD", "%s; use a free game (game_lock.py query all)" % r["line"])
        if r["code"] == 3:
            raise Refused("OWNER_HOLD", "%s; use ArchSmall, or Guardian through its lane%s" % (
                r["line"], "" if self.with_owner else "; for his own sitting, pass with_owner (--with-owner \"<his words>\")"))
        if r["code"] == 4:
            raise Refused("OLD_COMPANION", r["line"])
        if r["code"] != 0:
            raise Fault("COULD_NOT_LOOK", detail="the driver lock of %s could not be read: %s" % (self.game, r["line"]))
        self._locked = not r.get("inherited")
        p["did"].append("took the driver lock of %s" % self.game if self._locked else "drives under a take that was there: %s" % r["line"])
        if self.with_owner:
            p["did"].append("with the owner present, his words: %s" % self.with_owner)
        if self.despite:
            p["did"].append("past the game's pipe hold: %s" % self.despite)

    def _is_container_name(self, said):
        """A game on Nomad (game_names.RUNS_ON) runs in a container and makes its key from the container's own name, 12 hex
        digits. Its port and its bridge token are its own, so the handshake has said which game it is; the key of any other
        game still reads WRONG_GAME."""
        import game_names
        return game_names.RUNS_ON.get(self.game) is not None and bool(re.fullmatch("[0-9a-f]{12}", str(said)))

    def _identify(self, p, wanted, where, rec):
        rec.could_not_look += self._require_game_health()
        self.bridge = self.W.connect(self.letter)
        descriptors = self._catalog()
        self._tools = {t["name"]: t for t in descriptors if isinstance(t, dict) and t.get("name")}
        if not self._tools:
            raise Fault("COULD_NOT_LOOK", detail="the bridge listed no tool: its companion did not load")
        r = self._look("jawa/running_mods", details=False, assembly="", loadedOf="ours")
        ld, ids = r.get("loaded"), r.get("packageIds")
        if r.get("success") is not True or not isinstance(ld, dict) or not isinstance(ids, list) or not ids:
            raise Fault("COULD_NOT_LOOK", detail="the game did not say what it has loaded (a companion older than the receipt): %s" % str(r))
        said = ld.get("gameKey")
        if said != self.key and not self._is_container_name(said):
            raise Fault("WRONG_GAME", detail="the bridge of %s answers for %s" % (self.game, said))
        self.pid = ld.get("pid")
        comp = ld.get("companion") or {}
        self.build = {
            "list": ld.get("listFingerprint"), "mods": len(ids), "version": ld.get("gameVersion"), "pid": self.pid,
            "dlls": {a.get("name"): {"mvid": a.get("mvid"), "sha256": a.get("fileSha256"), "file_holds_loaded": a.get("fileHoldsLoadedCode")}
                     for m in ld.get("mods") or [] for a in m.get("assemblies") or []},
            "companion": {"mvid": comp.get("mvid"), "source_hash": comp.get("srcHash"), "version": comp.get("version")}}
        src = self.W.companion_hash()
        if src is None or not comp.get("srcHash"):
            rec.could_not_look.append("whether the companion is the source at this commit: a hash could not be read")
        else:
            self.build["companion"]["is_source_at_this_commit"] = src == comp["srcHash"]
        low = [str(i).lower().replace("_steam", "") for i in ids]
        absent = [(n, pid) for n, pid, _part, _d in wanted if pid not in low]
        release = True     # the build kind mark: RELEASE only when every wanted DLL was compared and matched (_marks)
        if absent:
            raise Refused("MOD_NOT_LOADED", "not in the loaded list of %s: %s. Set the list with the game down (python3 "
                          "src/RimMandrake/Utils/modlist_swap.py --enable %s --apply, in that game's environment: game_instance.py env %s), then "
                          "./game --why \"load %s\" down, then up" % (self.game, ", ".join(n for n, _p in absent), " ".join(n for n, _p in absent),
                                                                    self.game, absent[0][0]))
        for n, pid, part, dlls in wanted:
            if dlls is None:
                rec.could_not_look.append("%s: its source folder has no readable DLL list, so its loaded code was not compared" % n)
                release = None
                continue
            if not dlls:
                rec.could_not_look.append("%s ships no DLL: its loaded code cannot be identified" % n)
                continue        # no code, so no PROOF build of it either
            j = self.W.judge_loaded(r, pid, dlls, said, part)
            if j["verdict"] in ("WRONG_BUILD", "NOT_LOADED", "FOREIGN_COPY"):
                raise Refused("WRONG_BUILD", "%s: %s. Deploy it and restart the game: python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod %s "
                              "--instance %s --apply" % (n, "; ".join(str(w) for w in j["why"]), n, self.game))
            if j["verdict"] == "NO_ASSEMBLY":
                rec.could_not_look.append("%s ships no DLL: its loaded code cannot be identified" % n)
                release = None
            elif j["verdict"] != "MATCH":
                raise Fault("COULD_NOT_LOOK", detail="the loaded build of %s: %s %s" % (n, j["verdict"], j["why"]))
        self._release = release
        d = self._get_state()
        self.stamps = d["stamps"]
        open_s = d["session"]
        if open_s is None and hands.SESSION in self._tools:
            st = self._look(hands.SESSION, action="state")
            if st.get("stage") in ("open", "closing"):
                open_s = {"id": st.get("session"), "driver": None, "text": st.get("driver")}
        if open_s is not None:
            alive = self.W.alive(open_s.get("driver")) if open_s.get("driver") else None
            raise Refused("SESSION_OPEN", "session %s is open on %s; its driver %s. When it is dead: scene.attach(%r) takes it over, to read it and end it; "
                          "or python.exe src/RimMandrake/Utils/scene.py end-session %s" % (
                              open_s.get("id"), self.game, {True: "is alive: wait for it, or stop that process", False: "is dead",
                                                            None: "could not be inspected"}[alive], self.game, self.game))
        if where and not where.startswith("fresh:") and not self._has_save(where):
            raise Refused("FIXTURE_MISSING", "%s is not on %s (looked in %s). Copy it there from the game that holds it: cp '<Saves folder of "
                          "that game>/%s.rws' '%s'" % (where, self.game, self._saves, where, self._saves))
        if where and where.startswith("fresh:") and where != "fresh:quicktest":
            raise Refused("FIXTURE_MISSING", "the library makes fresh:quicktest only, not %s; name a fixture save for another map" % where)

    def _has_save(self, name):
        at, self._saves = 0, None
        while True:
            r = self._look("rimworld/list_saves", offset=at)
            if r.get("success") is not True or not isinstance(r.get("saves"), list):
                raise Fault("COULD_NOT_LOOK", detail="the saves of the game could not be listed: %s" % str(r))
            self._saves = r.get("saveFolder")
            if any(str(x.get("name")).lower() == name.lower() for x in r["saves"]):
                return True
            at2 = (r.get("page") or {}).get("nextOffset")
            if not at2 or at2 <= at:
                return False
            at = at2

    def _load(self, p, where, rec):
        if where is None:
            p["did"].append("nothing: no map was asked for")
            rec.could_not_look.append("the map was not loaded by this session: its state is whatever was there")
            return
        fresh = where.startswith("fresh:")
        if fresh and self._status().get("programState") != "Entry":
            self._menu(p)
        tool, args = ("rimworld/start_debug_game_ready", {}) if fresh else ("rimworld/load_game_ready", {"saveName": where})
        # budget: danger=a load that never answers holds the scene and its game; never reached in the 14 days to 2026-11-24; no
        # budget: record of its run
        args.update(timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
        try:
            r = self._call(tool, **args)
        except (CallFailed, ReplyLost) as e:
            raise Fault("LOAD_FAILED", done=["asked for %s; whether the game loaded it is not known" % where], detail=str(e))
        if r.get("success") is not True:
            raise Fault("LOAD_FAILED", done=["asked for %s" % where], detail=str(r.get("message") or r.get("error") or r))
        self._loaded = where
        if not fresh:
            sha, why = self._fixture_sha(where)
            self.fixture = {"name": where, "sha256": sha} if sha else {"name": where, "sha256": None, "could_not_look": why}
        p["did"].append("loaded %s (the game's earlier map is gone)" % where)
        p["did"].append(self.W.stage_loaded(self.key, where))
        if not fresh:
            self._map_kind, self._stage_kind_error = self._stage_kind()
            if self._stage_kind_error is not None:
                rec.could_not_look.append(self._stage_kind_error)
            rec.could_not_look.append("whether %s was saved in a marked process: a save does not carry the mark yet" % where)

    def _stage_kind(self):
        """Return (kind, read error) from the loaded save's live stage file. An absent file gives (None, None)."""
        import scene_stations as ST

        try:
            stage_text = self.W.stage_state(self.key)
            if stage_text is None:
                return None, None
            return ST.Stage.from_json(stage_text).kind, None
        except (Refused, ST.Refused, ValueError, KeyError, TypeError, AttributeError, OSError) as e:
            return None, "the stage file for %s on %s could not be read: %s: %s" % (self._loaded, self.game, type(e).__name__, e)

    def _marks(self, speed):
        """-> the marks of one s.run receipt that the scene verdict ledger reads (scene_judge.MARKS), each from what this
        session measured. A mark that nothing measured is left out, so the ledger counts the run for no bar:
        overlay, tainted: the companion's deviation record of this run (absent: a companion that gives none);
        arm: `reference` for PLAY at speed Normal, else the speed in lower case (`compared` is a comparison's, never set here);
        build_kind: RELEASE when every wanted mod's loaded DLL matched its DLL committed at this commit (the committed DLL is
        the mod's release build; a PROOF build is deployed beside it, never committed), absent when one was not compared;
        map_kind: the kind that the loaded save's stage file names."""
        out = {"arm": "reference" if speed == "Normal" else str(speed).lower()}
        if out["arm"] in (getattr(self, "compared_arms", None) or ()):
            out["compared"] = True      # set by a program that read an AGREE record of this scene (scene_speed.py), never by a scene
        dev = self._deviation if isinstance(self._deviation, dict) else {}
        if isinstance(dev.get("overlay"), str) and dev["overlay"].strip():
            out["overlay"] = dev["overlay"]
        if isinstance(dev.get("tainted"), bool):
            out["tainted"] = dev["tainted"]
        if self._release is True:
            out["build_kind"] = "RELEASE"
        if self._map_kind:
            out["map_kind"] = self._map_kind
        return out

    def _answer_load_windows(self, p):
        """A save made before a mod's factions existed opens VEF's Dialog_NewFactionSpawning, one per missing faction (live on
        ArchBig 2026-11-25: the storeroom-pit fixture under the Knockback small list; the calm then refused NOT_CALM
        force_pause_windows). VEF opens them a few frames after the load returns, so this runs at the end of the settle. Each
        window of quiet_site.MODAL_HANDLERS gets its one approved answer ("Don't ask for this faction again": the save's world stays as it is and the save keeps the answer). Any
        other window stays open, for the calm to refuse by name."""
        md = os.path.join(HERE, "modcheck")
        if md not in sys.path:
            sys.path.append(md)
        import quiet_site

        scene_self = self

        class _Hands(object):
            def call(self, tool, **args):
                return scene_self._look(tool, **args)

        qs = quiet_site.QuietSite(_Hands(), controls=["modal_broker"])
        qs.sleep = self.W.sleep
        got = qs.modals()
        failed = [x for x in qs.problems if not x.startswith("unknown force-pause")]
        if failed:
            raise Fault("LOAD_NOT_SETTLED", done=list(p["did"]), detail="a load window was not answered: %s" % "; ".join(failed))
        if not got["handled"]:
            return "no load window to answer"
        return "answered %d load window(s): %s" % (len(got["handled"]), ", ".join(
            "%s -> %s" % (h["type"].rsplit(".", 1)[-1], h["handler"].split(" ", 1)[-1]) for h in got["handled"]))

    def _fixture_sha(self, name):
        """-> (the sha256 of the save file, None), or (None, why it could not be read): then two runs are never one fixture."""
        try:
            if not getattr(self, "_saves", None):
                self._has_save(name)
            folder = self._saves or ""
            if folder and os.name != "nt":
                import game_paths
                folder = game_paths.win_to_wsl(folder)
            for p in (os.path.join(folder, name + ".rws"), os.path.join(folder, name)):
                if self._saves and os.path.isfile(p):
                    with _file(p, "rb") as f:
                        return hashlib.sha256(f.read()).hexdigest(), None
        except Exception as e:  # noqa: BLE001 - any failure to read it means: not known, so never one fixture with another run
            return None, "the save file could not be read: %s: %s" % (type(e).__name__, e)
        return None, "no file %s(.rws) in the save folder %r" % (name, getattr(self, "_saves", None))

    def _menu(self, p):
        """A fresh map is started from the main menu only (measured 2026-11-23: from a map the start timed out after 280 s)."""
        r = self._look("rimworld/go_to_main_menu")
        if r.get("success") is not True:
            raise Fault("LOAD_FAILED", detail="the game did not go to the main menu: %s" % str(r.get("message") or r))
        self._loaded = "the main menu"
        p["did"].append("left the loaded map for the main menu")
        end = self.W.clock() + SETTLE_S
        while True:
            try:
                st = self._status()
            except Fault as e:                      # the bridge may not answer while the scene changes
                st = {"unread": e.detail}
            if st.get("programState") == "Entry" and not st.get("longEventPending"):
                return
            if self.W.clock() > end:
                raise Fault("LOAD_NOT_SETTLED", done=list(p["did"]), detail="%.0f s and the main menu is not there: %s" % (SETTLE_S, st))
            self.W.sleep(POLL_S)

    def _settle(self, p, where):
        """Playing, a current map, no long event, paused, and the same tick on three reads."""
        end, same, last, st = self.W.clock() + SETTLE_S, 0, None, {}
        while same < 3:
            try:
                st = self._status()
            except Fault as e:
                st = {"unread": e.detail}
            ready = st.get("automationReady") is True and not st.get("longEventPending") and st.get("programState") == "Playing"
            if ready and st.get("paused") is not True:
                self._look("rimworld/pause_game", pause=True)
                if "paused the game" not in p["did"]:
                    p["did"].append("paused the game")
                ready = False
            ready = ready and st.get("tick") is not None
            same = same + 1 if ready and st.get("tick") == last else (1 if ready else 0)
            last = st.get("tick") if ready else None
            if self.W.clock() > end:
                raise Fault("LOAD_NOT_SETTLED", done=list(p["did"]), detail="%.0f s and the game is not ready, paused and still: %s%s" % (
                    SETTLE_S, {k: st.get(k) for k in ("programState", "automationReady", "longEventPending", "paused", "tick", "unread")},
                    "" if where else "; no map was asked for: name one (needs={'map': 'fresh:quicktest'})"))
            if same < 3:
                if not where and st.get("programState") == "Entry":
                    raise Fault("NO_MAP", detail="the game stands at the menu and no map was asked for: needs={'map': 'fresh:quicktest'}")
                self.W.sleep(POLL_S)
        if where:
            p["did"].append(self._answer_load_windows(p))

    def _calm(self, p, profile, rec):
        if getattr(self, "_interferers", None) is not None:
            import range_live
            import scene_range
            try:
                scene_range.require_clear(self._interferers, range_live.LibraryDriver(self, {}).snapshot())
            except scene_range.RangeFault as exc:
                raise Fault("SITE", detail=str(exc))
        if profile is None:
            p["did"].append("nothing: no calm profile was asked for")
            return
        self._calmed = True                     # owed from before the call: a lost reply may have set it
        r = self._look("jawa/quiet_site", action="calm", clear=True, minutes=CALM_MINUTES)
        p["did"] += ["calm: %s" % x for x in r.get("repaired") or []]
        for c in r.get("controls") or []:
            if c.get("status") == "COULD_NOT_READ":
                rec.could_not_look.append("calm control %s: %s" % (c.get("name"), c.get("detail")))
        rec.could_not_look += ["calm does not cover: %s" % x for x in r.get("notCovered") or []]
        if r.get("success") is not True or r.get("verdict") != "CALM":
            raise Fault("NOT_CALM", done=list(p["did"]), detail="%s: %s" % (r.get("verdict") or r.get("message") or r, [
                (c.get("name"), c.get("detail"), c.get("things")) for c in r.get("controls") or [] if c.get("status") in ("NOT_CALM", "COULD_NOT_READ")]))
        self._advance_site_since()

    def _provision(self, p, off, rec):
        """Food and water for the colonists and their needs full (provision.py), unless the scene said why not. A reading
        that failed or fell short is a could-not-look line: the scene's own checks still run."""
        import provision

        def call(tool, **a):
            try:
                return self._call(tool, **a)
            except (CallFailed, ReplyLost) as e:      # an unanswered read is the provisioning's COULD_NOT_LOOK, never a refusal
                return {"success": False, "message": "%s: %s" % (tool, e)}
        rep = provision.provide(call, off=off)
        self.provisioned = rep
        (p["did"] if rep["state"] in (provision.PROVISIONED, provision.OFF, provision.NO_COLONISTS)
         else rec.could_not_look).append(provision.line(rep))

    def _advance_site_since(self):
        """Start the session's site_watch journal window after calm establishes the quiet site, past any pre-calm
        _load/_settle readings already journalled (where DebugSettings.enableStoryteller is still on before
        jawa/quiet_site calm runs)."""
        import math
        import site_watch
        since = time.time()
        try:
            pre = site_watch.window(site_watch.port_of(self.game), self._site_since)
            if pre:
                since = max(since, math.nextafter(max(float(r["at"]) for r in pre), math.inf))
        except Exception:  # noqa: BLE001 - unreadable journal or fake game falls back to wall clock
            pass
        self._site_since = since

    def _arm(self, p, contract, rec, overlay=None):
        d = self._get_state()
        self.stamps = d["stamps"]
        d["session"] = {"id": self.id, "driver": self.W.me(), "script": LAUNCH["script"] or LAUNCH["mode"], "calm": self._calmed}
        self._recorded = True
        self._set_state(d)
        p["did"].append("wrote the session record in the game process")
        if hands.RUN_UNTIL in self._tools and hands.SESSION in self._tools:
            args = {} if overlay is None else {"overlay": overlay}
            self._insession = True
            try:
                r = self._call(hands.SESSION, action="open", driver=self.id, **args)
            except ReplyLost as e:
                self._lost_session_open = e
                raise Fault("COULD_NOT_LOOK", detail=str(e)) from e
            except CallFailed as e:
                self._insession = False
                raise Fault("COULD_NOT_LOOK", detail=str(e)) from e
            if r.get("success") is not True:
                self._insession = False
                raise Fault(r.get("refused") or "SESSION_NOT_OPENED", done=list(p["did"]), detail=str(r.get("message") or r))
            self._read_deviation(r)
            if overlay is not None and not self._deviation_supported:
                raise Fault("COULD_NOT_LOOK", detail="the companion did not return the requested deviation record")
            p["did"].append("opened the game's session %s" % r.get("session"))
            self.hand = hands.RunUntil(self._call, self.id)
        elif overlay is not None:
            raise Fault("NO_HAND", detail="the companion has no session overlay hand")
        elif hands.SLICE in self._tools:
            self.hand = hands.Slice(self._call)
        self._mark_record("scene session %s opened" % self.id, rec)
        if contract is None:
            rec.could_not_look.append("no contract was given, so no recorder was armed for one")
        rec.could_not_look.append("the standard cast taps (spawn, death, damage) are not built (RIMMANDRAKE_BUILD_WORLD_EVENT_TAPS_SECOND_FAMILY), so none was armed")

    def _mark_record(self, why, rec=None):
        """A line in the game's own record. Best effort: what could not be written is said."""
        try:
            r = self._call("jawa/telemetry_mark", why=why)
            bad = None if r.get("success") is True else str(r.get("error") or r.get("message") or r)
        except (CallFailed, ReplyLost) as e:
            bad = str(e)
        if bad and rec is not None:
            rec.could_not_look.append("the game's record has no line for %r: %s" % (why[:60], bad))
        return bad is None

    # ---- the end
    def _hand_state(self):
        r = self._look(hands.SESSION, action="state")
        if r.get("success") is not True or r.get("stage") not in ("none", "open", "closing", "closed", "aborted"):
            raise Fault("COULD_NOT_LOOK", detail="could not read the companion session: %s" % r)
        return r

    def _end_hand(self, how, driver, state=None):
        if state is None or state.get("stage") == "open":
            try:
                state = self._call(hands.SESSION, action=how, driver=driver)
            except ReplyLost as e:
                state = self._hand_state()
                if state.get("driver") != driver or state.get("stage") not in ("closing", "closed", "aborted"):
                    raise Fault("COULD_NOT_LOOK", detail=str(e)) from e
                if e.reconcile is not None:
                    e.reconcile("companion session %s reports %s" % (state.get("session"), state["stage"]))
            except CallFailed as e:
                raise Fault("COULD_NOT_LOOK", detail=str(e)) from e
        if state.get("success") is not True:
            raise Fault(state.get("refused") or "SESSION_NOT_CLOSED", detail=str(state.get("message") or state))
        session = state.get("session")
        end = self.W.clock() + CLOSE_SESSION_S
        while state.get("stage") == "closing" and self.W.clock() < end:
            self.W.sleep(POLL_S)
            state = self._hand_state()
            if state.get("session") != session:
                raise Fault("SESSION_NOT_CLOSED", detail="the companion changed session while %s was closing" % session)
        if state.get("stage") not in ("closed", "aborted"):
            raise Fault("SESSION_NOT_CLOSED", detail="session %s still reports stage %s" % (session, state.get("stage")))
        self._read_deviation(state)
        self._insession = False
        if self._deviation and self._deviation.get("spoiled"):
            raise Fault("SPOILED", detail="the game could not put all deviations back")
        return "the game's session: %s" % state["stage"]

    def _put_back(self, how="close"):
        """-> [(phase, line)], each thing that open changed, in reverse order (`abort` leaves the calm). Never raises."""
        out = []

        def step(phase, fn):
            try:
                line = fn()
            except Exception as e:  # one failed cleanup must leave the others a chance to run
                line = "NOT PUT BACK: %s: %s" % (type(e).__name__, str(e).split("\n")[0])
            out.append((phase, line))
            return line

        def end_session():
            state = None
            if self._lost_session_open is not None:
                state = self._hand_state()
                if state.get("driver") != self.id:
                    raise Fault("COULD_NOT_LOOK", detail="the open reply was lost and its session could not be identified")
                reconcile = self._lost_session_open.reconcile
                if reconcile is not None:
                    reconcile("found companion session %s for driver %s" % (state.get("session"), self.id))
                self._lost_session_open = None
            self._deviation = None
            return self._end_hand(how, self.id, state)

        def forget():
            d = self._get_state()
            self._recorded = False
            if (d["session"] or {}).get("id") != self.id:
                return "the session record was already gone"
            d["session"] = None
            self._set_state(d)
            return "cleared the session record"

        def uncalm():
            self._calmed = False
            r = self._look("jawa/quiet_site", action="release")
            if r.get("success") is not True:
                raise Fault("CALM_NOT_RELEASED", detail=str(r.get("message") or r))
            return "released the calm: %s" % "; ".join(str(x) for x in r.get("restored") or [])

        def unlock():
            self._locked = False
            line = self.W.lock_release(self.letter)
            if not line.startswith(("released", "already free")):
                raise Fault("LOCK_NOT_RELEASED", detail=line)
            return "driver lock: %s" % line
        if self._stations and self.bridge is not None:
            step("stage", lambda: names.put_back_stations(self))
        ended = not self._insession or not step("arm", end_session).startswith("NOT PUT BACK")
        if self._recorded and ended:
            step("arm", forget)
        if self._calmed and how == "close":
            step("calm", uncalm)
        if self._loaded:
            out.append(("load", "NOT PUT BACK: the map that was there before %s was replaced" % self._loaded))
        if self.bridge is not None:
            def disconnect():
                self.bridge.close()
                return "closed the socket"
            step("identify", disconnect)
        if self._locked:
            step("lock", unlock)
        return out

    def abort(self):
        """End the session as aborted: its closing record and the lock. The calm stays until its own lease ends; the game stays paused."""
        self.close(how="abort")

    def close(self, how="close"):
        """End the session: the run, the record, the calm and the lock. The game stays paused."""
        if self.closed:
            return
        self.closed = True
        rec = self._receipt(how)
        if how == "abort" and self._calmed:
            rec.could_not_look.append("the calm was left on: its own lease ends it")
        reached = None
        try:
            live = self.hand.live() if self.hand else None
            if live:
                self.hand.cancel(live)
                rec.did.append("cancelled the live run %s" % live)
            if self._status().get("paused") is not True:
                self._look("rimworld/pause_game", pause=True)
                rec.did.append("paused the game")
        except (Fault, Refused, CallFailed, ReplyLost) as e:
            reached = "the last run and the pause: %s" % str(e).split("\n")[0]
            rec.could_not_look.append(reached)
        self._read_needs(rec, reached)
        self._site_reading(rec)
        self._mark_record("scene session %s %s" % (self.id, "closed" if how == "close" else "aborted"), rec)
        lines = [ln for _ph, ln in self._put_back(how) if "the map that was there before" not in ln]
        self._finish(rec, did=lines)
        self.closed_report = rec
        bad = [x for x in lines if x.startswith("NOT PUT BACK")]
        if bad:
            raise Fault("CLOSE_INCOMPLETE", done=[x for x in lines if x not in bad], detail="; ".join(bad))

    def _read_needs(self, rec, unreached=None):
        """Before the stations are cleaned: the food and mood of each pawn that s.stage made or took, into the open
        scene-telemetry run (a starving pawn, or one under its minor break line, reads TEST FAULT (site); a pawn gone
        from the game is no unread fact). unreached: why the close could not reach the game; then no read is sent (each
        would wait the call limit) and each pawn is UNREAD with that reason. With no telemetry run open (a fake bridge
        with no funnel) nothing would keep the reading, so nothing is sent."""
        import scene_telemetry as ST
        run = ST.current()
        if not self._pawns or run is None:
            return
        if unreached or self.bridge is None:
            why = "not read at the close: %s" % (unreached or "no bridge")
            for pid in self._pawns:
                run.take_needs(ST.NEED_TOOL, pid, {}, time.time(), why=why)
            rec.could_not_look.append("the needs of %d staged pawn(s): %s" % (len(self._pawns), why))
            return
        rows = ST.check_needs(lambda tool, **a: self._call(tool, **a), self._pawns)
        bad = ["%s %s" % (r["pawn"], w) for r in rows for w in ("starving", "breaking") if r.get(w)]
        unread = [r["pawn"] for r in rows if "unread" in r or str(r.get("break", "")).startswith("UNREAD")]
        line = "needs of %d staged pawn(s) read: %s%s" % (len(rows), "; ".join(bad) or "none starving or breaking",
                                                         "; unread: %s" % ", ".join(unread) if unread else "")
        (rec.could_not_look if unread else rec.did).append(line)

    def _site_reading(self, rec):
        """Before the verdict: one more quiet reading of every map, and the journal of the readings that the bridge client
        took since the open (site_watch), judged against needs['declared'] and kept as site.json in the run folder.
        scene_judge reads it: a breach makes the run ENVIRONMENT, an incomplete reading makes it NO LOOK."""
        import site_watch
        verdict = site_watch.census(lambda tool, params: self._call(tool, **params), trigger="verdict")
        try:
            journal = site_watch.window(site_watch.port_of(self.game), self._site_since)
        except Exception as e:  # noqa: BLE001  (an unknown game or an unreadable journal is an unread reading)
            journal = []
            verdict["unread"].append("the journal of %s: %s: %s" % (self.game, type(e).__name__, e))
        judged = site_watch.judge(journal + [verdict], self._declared)
        self.site_reading = dict(judged, since=self._site_since, until=time.time(), game=self.game, declared=self._declared,
                                 verdict_reading=verdict)
        try:
            self.W.save(os.path.join(self.run_dir, "site.json"), json.dumps(self.site_reading, indent=1, sort_keys=True, default=str))
        except OSError as e:
            rec.could_not_look.append("site.json: %s" % e)
        (rec.did if judged["state"] == site_watch.QUIET else rec.could_not_look).append(
            "quiet reading %s: %d reading(s)%s" % (judged["state"], judged["readings"],
                                                    "; " + "; ".join(site_watch.lines(judged["breaches"])[:5]) if judged["breaches"] else ""))

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        try:
            self.close()
        except Fault as e:
            if et is None:
                raise
            sys.stderr.write("scene: the session did not close cleanly: %s\n" % e)   # the first error is the one that is raised
        return False

    # ---- the names built by the conversion ticket (scene_names.py)
    stage, read, read_many, shot, focus = names.stage, names.read, names.read_many, names.shot, names.focus

    @property
    def act(self):
        if self.closed:
            raise Refused("SESSION_CLOSED", "this session has ended; open a session")
        return names.Act(self)

    def _map_size(self):
        """-> (x, z) of the map. A size that could not be read is Fault COULD_NOT_LOOK; the caller says so in its receipt."""
        try:
            r = self._call(names.READ_PATHS, reads=json.dumps([{"of": "map", "path": "info.sizeInt"}]))
        except (CallFailed, ReplyLost) as e:
            raise Fault("COULD_NOT_LOOK", detail="the map's size: %s" % e)
        v = (r.get("values") or [{}])[0]
        size = names._cell(v.get("v")) if v.get("state") == "ok" else None
        if size is None:
            raise Fault("COULD_NOT_LOOK", detail="the map's size reads %r" % (v,))
        return size

    def __getattr__(self, name):
        raise AttributeError("a session has no %r; the names: s.stage, s.run, s.act, s.read, s.read_many, s.shot, s.raw, s.state, "
                             "s.cancel_run, s.close, s.abort, s.run_dir" % name)

    # ---- state
    def _fault_receipt(self, rec, e):
        fault = e
        if not isinstance(e, Fault):
            fault = Fault("COULD_NOT_LOOK", detail=str(e))
            fault.__cause__ = e
        if fault.name == "COULD_NOT_LOOK":
            rec.could_not_look.append(fault.detail)
        fault.receipt = self._finish(rec, did=fault.done)
        return fault

    @property
    def state(self):
        rec = self._begin("s.state")
        try:
            st = self._begun
            live = self.hand.live() if self.hand else None
        except (Fault, CallFailed, ReplyLost) as e:
            raise self._fault_receipt(rec, e)
        out = State(paused=st.get("paused"), tick=st.get("tick"), last_run=self._run, open_act=self._open_act, stamps=list(self.stamps),
                    trace=self._run and self._run.get("trace"), live_run=live)
        out.receipt = self._finish(rec)
        return out

    def cancel_run(self):
        rec = self._begin("s.cancel_run")
        try:
            live = self.hand.live() if self.hand else None
            if live:
                self.hand.cancel(live)
        except (Fault, CallFailed, ReplyLost) as e:
            raise self._fault_receipt(rec, e)
        self._finish(rec, did=["cancelled run %s" % live] if live else [])
        return bool(live)

    # ---- run
    def run(self, until, limit=None, speed="Normal", record=None, rand=None):
        """Let the game play to an exact tick, and record values on every tick (scene_contracts/run.md)."""
        if self.closed:
            raise Refused("SESSION_CLOSED", "this session has ended; open a session")
        self._require_own_driver("a run")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise Refused("NO_LIMIT", "limit=%r: give the most ticks the run may play" % (limit,))
        if speed not in SPEEDS:
            raise Refused("BAD_ARGS", "speed=%r; the speeds: %s" % (speed, ", ".join(SPEEDS)))
        if rand is None and LAUNCH.get("rands"):  # a red run (scene.py both-ways): the green run's random state of this run, in order
            rand = LAUNCH["rands"].pop(0)
        if rand is not None and not (isinstance(rand, str) and rand.isdigit()):
            raise Refused("BAD_ARGS", "rand=%r: the decimal random state of an earlier run's open record" % (rand,))
        tracks = []
        for t in record or []:
            if not isinstance(t, cond.Track):
                raise Refused("BAD_ARGS", "record takes c.track(of, path), not %r" % (t,))
            if isinstance(t, cond.ProbeTrack):
                if t.probe.get("p") not in cond.conds.PROBES:
                    raise Refused("UNRECORDED_VALUE", "no probe %r (`help cond`)" % (t.probe.get("p"),))
                tracks.append(t)
                continue
            why = cond.bad_path(t.of, t.path)
            if why:
                raise Refused("BAD_PATH", "%s (`help read`)" % why)
            tracks.append(t)
        for t in (self.contract.needs_record if self.contract is not None else []):   # an alias not bound yet waits for s.stage
            bound = ":" in t.of or t.of in ("map", "game", "world") or t.of.split("[", 1)[0] in self._aliases
            if bound and t.name not in [x.name for x in tracks]:
                tracks.append(t)
        tree, ticks = cond.compile_until(until)
        health_notes = self._require_game_health()
        rec = self._begin("s.run")
        begun = self._begun
        rec.could_not_look += health_notes
        if self.hand is None:
            raise Fault("NO_HAND", detail="the game has neither %s nor %s" % (hands.RUN_UNTIL, hands.SLICE))
        if (speed == "Step" or rand is not None) and not isinstance(self.hand, hands.RunUntil):
            raise Refused("BAD_ARGS", "speed='Step' and rand= need %s in a session; this game has only %s" % (hands.RUN_UNTIL, hands.SLICE))
        try:
            res = self._play(rec, tree, ticks, tracks, limit, speed, rand, begun)
            if self.contract is not None:       # the last run of a session is the run that the judge reads (contract.md)
                self.W.save(os.path.join(self.run_dir, "contract.json"), json.dumps(self.contract.plan(res.request, res.tick_from), indent=1, sort_keys=True))
            return res
        except (Fault, CallFailed, ReplyLost) as e:
            raise self._fault_receipt(rec, e)

    def _play(self, rec, tree, ticks, tracks, limit, speed, rand=None, st=None):
        """st: the status that _begin read just before (only a read of the live run lies between), or None to read it."""
        live = self.hand.live()
        if live:
            raise Refused("RUN_ACTIVE", "run %s has not ended; read s.state.live_run, then s.cancel_run()" % live)
        st = st if st is not None else self._status()
        if st.get("paused") is not True:
            raise Refused("GAME_RUNNING", "the game is not paused; s.run ends paused, so something else unpaused it: read s.state")
        start = st.get("tick")
        if ticks is not None:
            if start is None:
                raise Fault("COULD_NOT_LOOK", detail="the game's tick could not be read")
            tree = cond.to_tree(cond.game.tick >= start + ticks)
        plan = self.hand.plan(tree, tracks)
        names = [self.hand.name(cond.probe_name(p)) for p, _o in cond.walk(tree) if p["p"] not in (cond.TICK, "value.state")]
        request = rec.entry["request"]
        rec.entry["mode"] = "STEP" if speed == "Step" else "PLAY"     # an arm that was not compared with PLAY at speed 1 counts for no bar
        row, lost = self._start(request, plan, limit, speed, rand)
        if rand is not None and row.get("randWritten") is not True:
            rec.could_not_look.append("the random state %s was not written back: %s" % (rand, row.get("randWhy") or "the game did not say so"))
        row, stalled = self._wait(request, row)
        self._run = dict(row)
        rows = self._trace(row)
        for r in rows:
            if r.get("rec") == "track":
                r["name"] = self.hand.name(r["name"])
        path = os.path.join(self.run_dir, "trace_%s.jsonl" % request)
        self.W.save(path, "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
        self._run["trace"] = path
        bad = hands.trace_fault(rows)
        did = ["the run was played to tick %s" % row.get("tick")]
        if bad:
            raise Fault("TRACE_INCOMPLETE", done=did, detail=bad, request=request, trace=path)
        over = hands.ran_on(rows)
        after = self._status()
        t2 = next(r for r in rows if r["rec"] == "end")["tick"]
        if over is None and after.get("paused") is not True:
            over = ("PAUSE_REFUSED", "read a second time, the game is not paused")
        if over is None and after.get("tick") != t2:
            over = ("RAN_PAST_END", "read a second time, the game stands on tick %s; the run ended on %s" % (after.get("tick"), t2))
        if over:
            raise Fault(over[0], done=did, detail=over[1], request=request, trace=path)
        blind = hands.unreadable(rows)
        for n, (state, first, n_ticks, d) in sorted(blind.items()):
            rec.could_not_look.append("%s was %s on %d tick(s), first on %s (%s)" % (n, state, n_ticks, first, d or "no detail"))
        why, detail = row["why"] or "fault", row.get("detail")
        if stalled:
            why, detail = "fault", "the clock stood still for %.0f s, so the run was cancelled (a window that pauses the game?)" % STALL_S
        elif why in ("hit", "limit", "unknown"):
            free = {self.hand.name(n) for n in cond.excused(tree)}
            unread = [n for n in names if n in blind and n not in free]
            if unread:
                n = unread[0]
                detail = "%s was %s from tick %s%s" % (n, blind[n][0], blind[n][1], "" if why == "unknown" else
                                                       "; the hand went on and said %r on tick %s" % (why, t2))
                why = "unknown"
            elif row.get("unknown") and why == "unknown":
                detail = text(row["unknown"])
        faults = hands.other_faults(rows)
        if faults:
            rec.could_not_look.append("the trace holds fault records: %s" % "; ".join(faults))
        rec.could_not_look += self.hand.note()
        if lost:
            rec.could_not_look.append("the reply to the start was lost; the run was found by its request")
        t1 = row.get("tickFrom") if row.get("tickFrom") is not None else start
        values = {n: Value(n, v[0], v[1], v[3], v[2]) for n, v in hands.last_values(rows).items()}
        values[cond.TICK] = Value(cond.TICK, "ok", t2, t2)
        res = RunResult(request, why, int(t1) if t1 is not None else None, t2, values, path, detail)
        res.replayed = bool(row.get("replayed"))
        self._run.update(why=why)
        res.receipt = self._finish(rec, did=["played ticks %s to %s at speed %s; paused on %s" % (res.tick_from, t2, speed, t2)],
                                   speed=speed)
        return res

    def _start(self, request, plan, limit, speed, rand=None):
        """-> (the run, was the reply lost). A lost reply is looked up by the request; the run is never started twice."""
        try:
            return (self.hand.start(request, plan, limit, speed, rand) if rand is not None else self.hand.start(request, plan, limit, speed)), False
        except CallFailed as e:
            raise Fault("RUN_NOT_STARTED", detail=str(e), request=request)
        except ReplyLost as e:
            why, reconcile = str(e), e.reconcile
        row = self._ask(request)
        if row is None:
            raise Fault("REPLY_LOST", done=["the start of the run was sent"], detail="%s; the game knows no run of this request" % why, request=request)
        if reconcile is not None:
            try:
                reconcile("found run %s for scene request %s" % (row["run"], request))
            except OSError as e:
                raise Fault("COULD_NOT_LOOK", done=["found run %s" % row["run"]],
                            detail="the start marker could not be reconciled: %s" % e, request=request) from e
        return row, True

    def _ask(self, request):
        """The run of this request, over lost replies. -> row, or None (the game says it has no such run)."""
        end = self.W.clock() + STALL_S
        while True:
            try:
                return self.hand.find(request)
            except (ReplyLost, CallFailed) as e:
                last = str(e)
            if self.W.clock() > end:
                raise Fault("REPLY_LOST", done=["the run may be playing"], detail="the status of the run could not be read for %.0f s: %s" % (STALL_S, last), request=request)
            self.W.sleep(1.0)

    def _wait(self, request, row):
        """-> (the closed run, did its clock stand still)."""
        seen, at, stalled = (row.get("tick"), row.get("rows")), self.W.clock(), False
        wait = FIRST_POLL_S
        while row.get("stage") != "closed":
            self.W.sleep(wait)
            wait = min(POLL_S, wait * 2)
            row = self._ask(request)
            if row is None:
                raise Fault("COULD_NOT_LOOK", detail="the running request is no longer known to the bridge", request=request)
            now = (row.get("tick"), row.get("rows"))
            if now != seen:
                seen, at = now, self.W.clock()
            elif self.W.clock() - at > STALL_S:
                if stalled:
                    raise Fault("RUN_NOT_ENDED", done=["the run was cancelled and did not close"], detail="stage %s" % row.get("stage"), request=request)
                stalled, at = True, self.W.clock()
                self.hand.cancel(request)
        return row, stalled

    def _trace(self, row):
        end = self.W.clock() + CLOSE_RECORD_S
        folder, writer = row.get("recordDir"), row.get("writer")
        if not folder and self._insession:
            st = self._look(hands.SESSION, action="state", driver=self.id)
            folder, writer = st.get("recordDir"), st.get("writerSession")
        while True:
            rows = self.W.read_trace(folder, writer, row.get("run"))
            if any(r.get("rec") == "close" for r in rows) or self.W.clock() > end:
                return rows or [{"rec": "none", "n": 0}]
            self.W.sleep(POLL_S)

    def _require_own_driver(self, what):
        if self._taken:
            raise Refused("TAKEN_OVER", "session %s lost its driver and was taken over: it makes no more evidence, so %s is refused. Read it, then s.close() or "
                          "s.abort(); then scene.open" % (self._taken, what))

    # ---- attach
    def _take(self, rec):
        """Take the dead driver's session, stop its run, pause the game."""
        self._lock({"did": rec.did})
        self.bridge = self.W.connect(self.letter)
        self._tools = {t["name"]: t for t in self._catalog()}
        self.pid = (self._look("jawa/running_mods", details=False, assembly="", loadedOf="ours").get("loaded") or {}).get("pid")
        if self.pid is None:
            raise Fault("COULD_NOT_LOOK", detail="the game's process id")
        d = self._get_state()
        old, hand = d["session"], hands.SESSION in self._tools
        st = self._look(hands.SESSION, action="state") if hand else {}
        there = st.get("stage") in ("open", "closing")
        if old is None and not there:
            raise Refused("NO_SESSION", "no session is open on %s: nothing to attach; scene.open" % self.game)
        alive = self.W.alive(old["driver"]) if old and old.get("driver") else None
        if alive is not False and not (old is None and st.get("leaseEnded") is True):
            who = old.get("driver") if old else st.get("driver")
            raise Refused("DRIVER_ALIVE", "the driver of %s %s: %s. Wait for it, or stop that process" % (
                (old or {}).get("id") or st.get("session"), "is alive" if alive else "could not be inspected (its lease has %s s left)" % st.get("leaseLeftS"), who))
        self.stamps, self._calmed = d["stamps"], bool(old and old.get("calm"))
        self._taken = (old or {}).get("id") or st.get("session")
        if there and st.get("stage") == "open":
            r = self._look(hands.SESSION, action="take", driver=self.id, **({"from": st.get("driver")} if st.get("driver") else {}))
            if r.get("success") is not True:
                raise Fault(r.get("refused") or "NOT_TAKEN", detail=str(r.get("message") or r))
            self._insession, self._open_act = True, r.get("openAct")
            self.hand = hands.RunUntil(self._call, self.id)
        elif hands.SLICE in self._tools:
            self.hand = hands.Slice(self._call)
            live = self.hand.live()
            if live:
                self.hand.cancel(live)
        if self._status().get("paused") is not True:
            self._look("rimworld/pause_game", pause=True)
            rec.did.append("paused the game")
        d["session"] = {"id": self.id, "driver": self.W.me(), "script": (old or {}).get("script"), "calm": self._calmed, "taken_from": self._taken}
        self._recorded = True
        self._set_state(d)
        rec.did.append("took the session %s from driver %s, which is dead" % (self._taken, old.get("driver") if old else st.get("driver")))
        self._found_run(rec)

    def _found_run(self, rec):
        """The dead driver's last run: ended or not, why, where its trace is and whether that is whole."""
        end = self.W.clock() + CLOSE_RECORD_S
        while self.hand is not None and self.hand.live() and self.W.clock() < end:
            self.W.sleep(POLL_S)
        last = (self._look(hands.SESSION, action="state").get("lastRun") if self._insession else
                self._look(hands.SLICE, action="status") if isinstance(self.hand, hands.Slice) else None)
        if not isinstance(last, dict) or not last.get("run"):
            return
        row = {k: last.get(k) for k in ("run", "request", "stage", "state", "why", "tick", "tickFrom")}
        row.update(recordDir=last.get("recordDir"), writer=last.get("session") if not self._insession else None)
        try:
            rows = self._trace(row)
            row["trace"] = "whole" if hands.trace_fault(rows) is None else "not whole: %s" % hands.trace_fault(rows)
        except Fault as e:
            row["trace"] = "could not look: %s" % e.detail
        if row["trace"] != "whole":
            rec.could_not_look.append("the trace of run %s is %s" % (row["run"], row["trace"]))
        if row["stage"] != "closed":
            rec.could_not_look.append("the last run is %s: the game may have played past its condition" % row["stage"])
        self._run = row

    # ---- raw
    def raw(self, tool, /, **args):
        """Call any bridge tool by name while you explore (scene_contracts/raw.md)."""
        if self.closed:
            raise Refused("SESSION_CLOSED", "this session has ended; open a session")
        if LIFE_CYCLE.search(tool):
            raise Refused("LIFE_CYCLE_TOOL", "%s would end or replace the session; close the session first (s.act.reload is not built)" % tool)
        d = self._tools.get(tool)
        if d is None:
            raise Refused("UNKNOWN_TOOL", "no tool %r; the nearest: %s; or scene.tools(words)" % (
                tool, ", ".join(difflib.get_close_matches(tool, self._tools, 5, 0.4)) or "none"))
        why = _bad_args(d, args)
        if why:
            raise Refused("BAD_ARGS", "%s: %s. Its schema: %s" % (tool, why, json.dumps(d.get("parameters") or d.get("inputSchema"), default=str)))
        changing = not _read_only(d)
        if changing:
            self._require_own_driver("a raw call that can change the game (%s)" % tool)
        rec = self._begin("s.raw")
        if changing and EXPLORED not in self.stamps:
            st = self._get_state()
            st["stamps"] = sorted(set(st["stamps"]) | {EXPLORED})
            self._set_state(st)                 # before the call: a call that dies half way has marked the process
            self.stamps = st["stamps"]
        self._mark_record("scene raw %s %s" % (tool, json.dumps(args, sort_keys=True, default=str)), rec)
        rec.did = ["raw call of %s; the library does not know what it changed" % tool] if changing else []
        rec.could_not_look.append("the effect of a raw call is not read back")
        try:
            r = self._call(tool, **args)
        except CallFailed as e:
            self._finish(rec)
            raise Fault("RAW_FAILED", done=["the mark %s was set" % EXPLORED] if changing else [], detail=str(e))
        except ReplyLost as e:
            rec.could_not_look.append("the reply was lost: whether the call was done is not known")
            self._finish(rec)
            raise Fault("REPLY_LOST", done=list(rec.did), detail=str(e))
        out = Reply(r)
        try:
            self._status()
        except Fault as e:
            raise self._fault_receipt(rec, e)
        out.receipt = self._finish(rec)
        return out


def _read_only(descriptor):
    """Only the C# declaration says so: a description that begins with READ ONLY. jawa/static_call never."""
    if descriptor.get("name") == "jawa/static_call":
        return False
    return bool(re.match(r"READ[ -]ONLY\b", str(descriptor.get("description") or ""), re.I))


def _bad_args(descriptor, args):
    """Why these arguments do not fit the live schema, or None."""
    sch = descriptor.get("inputSchema")
    params = descriptor.get("parameters")
    if isinstance(params, list):
        known = {p.get("name"): p for p in params}
        required = [p.get("name") for p in params if p.get("required")]
    elif isinstance(sch, dict) and isinstance(sch.get("properties"), dict):
        known, required = sch["properties"], list(sch.get("required") or [])
    else:
        return "the bridge gives no schema for it, so the arguments could not be checked" if args else None
    odd = sorted(set(args) - set(known))
    missing = sorted(set(required) - set(args))
    return "; ".join((["it does not take %s" % ", ".join(odd)] if odd else []) + (["it needs %s" % ", ".join(missing)] if missing else [])) or None


# ------------------------------------------------------------------------------------------------- tools (no session)
class Tool(object):
    def __init__(self, name, what, read_only):
        self.name, self.what, self.read_only = name, what, read_only

    def __repr__(self):
        return "%-36s %-11s %s" % (self.name, "read-only" if self.read_only else "changing", self.what)


_DECL = re.compile(r'\[Tool\(\s*"([a-z_]+/[a-z0-9_]+)"\s*,\s*Description\s*=\s*((?:"(?:[^"\\]|\\.)*"\s*\+?\s*)+)', re.S)


def _catalogue():
    """-> {tool: description} from the committed schema record and the C# declarations. An unreadable record is a Fault."""
    try:
        with _file(os.path.join(HERE, "northstar_driver", "tool_schemas.json"), encoding="utf-8") as f:
            out = {n: "" for n in json.load(f)["tools"]}
    except (OSError, ValueError, KeyError) as e:
        raise Fault("COULD_NOT_LOOK", detail="the schema record: %s" % e)
    top = os.path.join(HERE, "..", "bridgetools", "JawaBench.BridgeTools")
    for n in sorted(os.listdir(top)) if os.path.isdir(top) else []:
        if n.endswith(".cs"):
            with _file(os.path.join(top, n), encoding="utf-8", errors="replace") as f:
                for m in _DECL.finditer(f.read()):
                    out[m.group(1)] = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2)))
    return out


def tools(words):
    """At most ten bridge tools that match the words, one line each (scene_contracts/raw.md). [] means looked and found none."""
    want = [w for w in re.findall(r"[a-z0-9]+", str(words).lower())]
    scored = []
    for n, d in _catalogue().items():
        hay_n, hay_d = n.lower(), d.lower()
        score = sum(5 * (w in hay_n) + (w in hay_d) for w in want)
        if want and all(w in hay_n or w in hay_d for w in want):
            scored.append((-score, n, d))
    return [Tool(n, (d.split(". ")[0] or "(no description in the repo)")[:150], _read_only({"name": n, "description": d})) for _s, n, d in sorted(scored)[:10]]  # cut-ok: short tool listing from the full description


# ------------------------------------------------------------------------------------------------- help
def page(name):
    """-> the text of a help page, or None when there is none of that name."""
    name = re.sub(r"^(?:scene|s)\.", "", name)
    if name == "cond":
        return (cond.__doc__ or "").strip() + "\n\nThe probes: " + ", ".join(sorted(cond.conds.PROBES) + list(cond.VALUE_PROBES))
    if name == "verbs":
        return "The verbs of s.act (the page: help act). Every verb takes name=; a verb that makes a thing takes bind=.\n" + "\n".join(
            "  %-9s %s" % (v, names.VERBS[v]) for v in sorted(names.VERBS))
    f = os.path.join(PAGES, "README.md" if name in ("", "readme") else name + ".md")
    if name and name not in NAMES and name != "readme":
        return None
    with _file(f, encoding="utf-8") as fh:
        return fh.read()


def signature(name):
    """-> the argument names that a built name takes (its own self left out); for act, its verbs."""
    if name == "act":
        return sorted(names.VERBS)
    fn = {"open": open, "run": Session.run, "judge": judge, "raw": Session.raw, "attach": attach, "tools": tools, "contract": contract,
          "stage": names.stage, "read": names.read, "read_many": names.read_many, "shot": names.shot}[name]
    return [p for p in inspect.signature(fn).parameters if p not in ("self", "s")]


def page_arguments(name, text_=None):
    """-> {function: [argument names]} that the page's Accepts table gives (raw.md's table has one row for each call)."""
    t = text_ if text_ is not None else page(name)
    sec = t.split("## Accepts", 1)[1].split("\n## ", 1)[0]
    out = {name: []}
    for ln in sec.splitlines():
        m = re.match(r"\|\s*`([^`]+)`\s*\|", ln)
        if not m:
            continue
        cell = m.group(1)
        call = re.match(r"(?:s|scene)\.(\w+)\((.*)\)$", cell)
        if call:
            out[call.group(1)] = [a.strip().lstrip("*") for a in call.group(2).split(",") if a.strip()]
        else:
            base = re.match(r"\w+", cell)
            if base is None:
                raise ValueError("page %s: the Accepts row %r names no argument" % (name, ln.strip()))
            base = base.group(0)
            if base not in out[name]:
                out[name].append(base)
    return out


# ------------------------------------------------------------------------------------------------- accept, explore
_NAMED = {}     # file -> (its time and size, the module names it imports): one process asks for the same files many times


def _imported_names(f):
    """The module names that the source file F imports or loads by path, parsed once while its time and size stand."""
    st = os.stat(f)
    key = (st.st_mtime_ns, st.st_size)
    if f in _NAMED and _NAMED[f][0] == key:
        return _NAMED[f][1]
    with _file(f, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), f)
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            mods.add(n.module or "")
            mods.update((n.module + "." if n.module else "") + a.name for a in n.names)
        elif isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
            fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            if fn in ("import_module", "__import__", "run_path", "spec_from_file_location"):
                mods.add(n.args[0].value.replace("\\", "/").rsplit("/", 1)[-1].replace(".py", ""))
            if fn == "spec_from_file_location":
                # The location (`HERE / "x.py"`): its first argument is only the module's name, and a module read by
                # its path alone went unread (WreckedMachines' validation.py, 2026-12-11).
                for a in n.args[1:]:
                    for c in ast.walk(a):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value.endswith(".py"):
                            mods.add(c.value.replace("\\", "/").rsplit("/", 1)[-1][:-3])
    _NAMED[f] = (key, sorted(x for x in mods if x))
    return _NAMED[f][1]


def scene_imports(path, repo):
    """Return the repo files read by the import walk and any older layers they import."""
    out, seen, unreadable, todo = [], set(), [], [os.path.abspath(path)]
    prefix = os.path.normcase(repo.rstrip(os.sep) + os.sep)
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        try:
            mods = _imported_names(f)
        except (OSError, UnicodeError, SyntaxError) as exc:
            unreadable.append(str(exc))
            continue
        for m in mods:
            parts = m.split(".")
            if parts[0] in ("scene", "scene_cond", "scene_core"):
                continue
            own = parts[0] == "helpers" and os.path.isfile(os.path.join(os.path.dirname(f), "helpers.py")) and \
                os.path.basename(os.path.dirname(f)) != "modcheck"
            if set(parts) & OLD_LAYERS and not own:
                out.append((f, m))
                continue
            for base in (os.path.dirname(f), HERE):
                stem = os.path.abspath(os.path.join(base, *parts))
                candidates = (os.path.join(stem, "__init__.py"), stem + ".py")
                found = next((p for p in candidates if os.path.normcase(p).startswith(prefix) and os.path.isfile(p)), None)
                if found:
                    todo.append(found)
                    break
    return seen, out, unreadable


SOURCE_TIERS = ("RimMandrake", "RimStarWars", "RimUtinni", "SPLIT_Phase3")
SCENE_TOOLS = {
    "Utils": ("scene", "scene_core", "scene_cond", "scene_hands", "scene_names", "scene_stations", "scene_world",
              "canonical_saves", "colony_holds", "conds", "flight_frames", "game_instance", "game_paths", "game_watcher",
              "load_policy", "modset_builder", "rimbridge_client", "rmpaths", "tickburst_step", "time_budget", "wrapup_debt"),
    "Utils/modcheck": ("clockgate", "helpers", "quiet_site"),
    "rimflow": ("build_match", "driver_lock", "game_lock", "game_names", "host_guard", "live_kinds", "loaded_build",
                "raid_pause", "scene_judge", "scene_verdicts", "test_process"),
    "bridgetools": ("companion_identity",),
}
MOD_BUILD_DIRS = ("Source", "About", "Assemblies", "Defs", "Languages", "Patches", "Textures", "Sounds")


def _linked_build_inputs(git, commit, roots):
    if not roots:
        return set()
    files = _git_read(git, "ls-tree", "-rz", "--name-only", commit, "--", *roots)
    paths = set()
    for stamp in files.split("\0"):
        if not stamp.endswith(".dll.srchash") or "/Assemblies/" not in stamp:
            continue
        content = _git_read(git, "show", commit + ":" + stamp)
        header, _, inputs = content.partition("\n")
        if not header.startswith("# project:"):
            continue
        project = "src/" + header.split(":", 1)[1].strip().replace("\\", "/")
        paths.add(project)
        base = posixpath.dirname(project)
        for line in inputs.splitlines():
            digest, _, filename = line.partition(" ")
            if re.fullmatch(r"[0-9a-fA-F]{64}", digest) and filename:
                path = posixpath.normpath(posixpath.join(base, filename.replace("\\", "/")))
                if path.startswith("src/"):
                    paths.add(path)
    return paths


def accept_paths(rel, imports, both_ways, git, commit):
    """Git pathspecs for the committed script and the repository inputs it can exercise."""
    parts = rel.split("/")
    paths = set(imports)
    paths.add(rel)
    paths.add("infrastructure/state/CANONICAL_SAVE.md")
    directory = "/".join(parts[:-1])
    # Scripts can load siblings by filename, as Ignition's surface loads its extension modules.
    shared = {"src/RimMandrake/" + name for name in SCENE_TOOLS}
    if directory and directory not in shared and not (len(parts) == 4 and parts[0] == "src" and parts[1] in SOURCE_TIERS):
        paths.add(directory)
    for folder, modules in SCENE_TOOLS.items():
        paths.update("src/RimMandrake/%s/%s.py" % (folder, module) for module in modules)

    roots = []
    if parts[:2] == ["design", "concepts"] and len(parts) > 3:
        roots = ["src/%s/%s" % (tier, parts[2]) for tier in SOURCE_TIERS]
    elif len(parts) > 3 and parts[0] == "src" and parts[1] in SOURCE_TIERS and "/".join(parts[:3]) not in shared:
        roots = ["/".join(parts[:3])]
    for root in roots:
        paths.update(root + "/" + name for name in (*MOD_BUILD_DIRS, "LoadFolders.xml"))
    if roots:
        paths.update(_linked_build_inputs(git, commit, roots))
        paths.update(("src/Directory.Build.props", "src/Directory.Build.targets",
                      "src/RimMandrake/Biomes.compose.json",
                      "design/concepts/%s/version/small_list.json" % parts[2]))
    if both_ways:
        paths.update("src/RimMandrake/Utils/%s.py" % name for name in ("scene_mutants", "scene_compare"))
        paths.update("design/concepts/%s/version/%s.json" % (parts[2], name) for name in ("mutants", "locked_bars"))
    return (
        *(":(top,literal)" + path for path in sorted(paths)),
        *(":(top,glob)src/RimMandrake/bridgetools/JawaBench.BridgeTools/**/*" + suffix
          for suffix in (".cs", ".csproj", ".props", ".targets")),
        *(":(top,glob)" + root + "/**/" + name + "/**" for root in roots for name in MOD_BUILD_DIRS),
        ":(top,exclude,glob)design/concepts/*/ledger/**",
        ":(top,exclude,glob)design/concepts/*/version/scene_runs.jsonl",
    )


def _git_read(git, *args):
    rc, out = git(*args)
    if rc:
        raise Fault("COULD_NOT_LOOK", detail="git %s: %s" % (args[0], out.strip()))
    return out.strip("\n")


# The pathspec characters one git call of the comparison carries. Danger: Windows' CreateProcess refuses a command line
# past 32,767 characters, and under python.exe git runs through wsl.exe with every path on that line. FlowWorks visit 1
# (2026-12-07): two fixture scenes named 477 inputs, about 35,200 characters, and every accept read COULD NOT LOOK
# (WinError 206). Half the limit leaves room for the rest of the command (wsl.exe, the clone's path, the git flags).
ACCEPT_PATHSPEC_CHARS = 16000


def _pathspec_chunks(paths, limit=ACCEPT_PATHSPEC_CHARS):
    """paths in runs whose joined length stays under limit; no paths at all is one empty run (git's whole tree)."""
    chunk, size = [], 0
    for p in paths:
        if chunk and size + len(p) + 1 > limit:
            yield chunk
            chunk, size = [], 0
        chunk.append(p)
        size += len(p) + 1
    yield chunk


def _accept_changes(git, commit, paths):
    chunks = list(_pathspec_chunks(list(paths)))
    dirty = "\n".join(x for x in (_git_read(git, "status", "--porcelain", "--no-renames", "--untracked-files=all", "--", *c)
                                  for c in chunks) if x)
    if dirty:
        return dirty
    return "\n".join(x for x in (_git_read(git, "diff", "--no-ext-diff", "--no-renames", "--name-only", commit, "--", *c)
                                 for c in chunks) if x)


def _require_same_inputs(git, commit, paths):
    changed = _accept_changes(git, commit, paths)
    if changed:
        raise Fault("SCENE_INPUTS_CHANGED", detail="The scene inputs changed during the run, so the run has no identity: %s"
                    % changed.splitlines()[0].strip())


def prepare_accept(script, repo, git, both_ways=False):
    """Check the script and its inputs. Return the starting commit and the pathspecs for the run."""
    repo = os.path.abspath(repo)
    full = os.path.abspath(script)
    if not os.path.isfile(full):
        raise Refused("SCRIPT_NOT_IN_REPO", "no file %s" % full)
    rel = os.path.relpath(full, repo).replace("\\", "/") if os.path.splitdrive(full)[0].lower() == os.path.splitdrive(repo)[0].lower() else ".."
    if rel == ".." or rel.startswith("../"):
        raise Refused("SCRIPT_NOT_IN_REPO", "%s is outside %s: a run that counts has one commit" % (full, repo))
    rc, out = git("ls-files", "--error-unmatch", "--", ":(top,literal)" + rel)
    if rc != 0:
        rc2, out2 = git("rev-parse", "--is-inside-work-tree")
        if rc2 != 0:
            raise Fault("COULD_NOT_LOOK", detail="git could not read the tree: %s" % out2.strip())
        raise Refused("SCRIPT_NOT_IN_REPO", "%s is not committed: commit it, then accept" % rel)
    commit = _git_read(git, "rev-parse", "HEAD").strip()
    if not commit:
        raise Fault("COULD_NOT_LOOK", detail="git rev-parse HEAD gave no commit")
    # A run records its starting commit as its build. A commit that origin/main does not hold can be replaced by a
    # landing's replay, and then no reader can resolve the build: the run counts for no bar (Ignition, 2026-12-04: a
    # whole live pass read ZERO). A clone with no origin/main ref (a test tree) is not checked.
    rc, out = git("rev-parse", "--verify", "-q", "refs/remotes/origin/main")
    if rc == 0 and out.strip():
        rc, out = git("merge-base", "--is-ancestor", commit, "refs/remotes/origin/main")
        if rc == 1:
            raise Refused("UNPUBLISHED", "the starting commit %s is not on origin/main, so the run's build could not be "
                          "read later. Land it (./publish), level the clone (./sync), then accept" % commit[:12])
        if rc != 0:
            raise Fault("COULD_NOT_LOOK", detail="git could not tell whether %s is on origin/main: %s" % (commit[:12], out.strip()))
    # Read the script only after checking its own path, so a dirty script with broken syntax is still a dirty-input refusal.
    out = _accept_changes(git, commit, (":(top,literal)" + rel,))
    if out:
        raise Refused("TREE_NOT_CLEAN", "%s differs from the starting commit. Commit it, then accept" % rel)
    imports, old, unreadable = scene_imports(full, repo)
    paths = accept_paths(rel, (os.path.relpath(f, repo).replace("\\", "/") for f in imports), both_ways, git, commit)
    out = _accept_changes(git, commit, paths)
    if out.strip():
        rows = out.strip("\n").split("\n")
        raise Refused("TREE_NOT_CLEAN", "%d path(s) differ from the commit: %s%s. Commit or remove them, then accept" % (
            len(rows), "; ".join(r.strip() for r in rows[:5]), " ..." if len(rows) > 5 else ""))
    if old:
        raise Refused("IMPORTS_OLD_LAYER", "; ".join("%s imports %s" % (os.path.relpath(f, repo), m) for f, m in old) +
                      ". A scene imports scene only; a scene of a mod that already passed keeps its old script and is not accepted again")
    if unreadable:
        raise Fault("COULD_NOT_LOOK", detail="scene imports: " + unreadable[0])
    return commit, paths


def check_accept(script, repo, git):
    """Check the committed inputs and return their starting commit."""
    return prepare_accept(script, repo, git)[0]


def _judge_module():
    folder = os.path.join(HERE, "..", "rimflow")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import scene_judge
    return scene_judge


def judge(run_dir, rejudge=False, checks=None):
    """Read a kept run from disk and return its verdict. checks: the scene's own check rows, computed after its session
    ([{"id", "verdict": PASS|FAIL|INVALID, "text"}]); a FAIL row makes the run no SUCCESS (scene_contracts/judge.md)."""
    result = _judge_module().judge(run_dir, rejudge, checks=checks)
    acceptance = LAUNCH.get("acceptance")
    if acceptance is not None and not rejudge:
        folder = os.path.realpath(run_dir)
        if folder in acceptance["folders"]:
            acceptance["judged"].add(folder)
    return result


def plant():
    """-> the name of the planted fault that `scene.py accept <script> --plant <name>` asked for, or None. A planted run shows that
    the scene can go red; it is never a pass."""
    return LAUNCH.get("plant")


def accept(script, plant_=None, extra=None, game=None, identity=None):
    """Run a committed script as an acceptance run. extra: what scene.py both-ways gives a red run (its overlay, the green run's
    random states). -> exit code."""
    import runpy
    import scene_world
    W = _world()
    repo = getattr(W, "repo", None) or scene_world.REPO
    if identity is None:
        commit, paths = prepare_accept(script, repo, W.git)
    else:
        commit, paths = identity
        _require_same_inputs(W.git, commit, paths)
    extra = extra or {}
    if game is not None:
        _game_key(game)                       # an unknown name is refused before the script runs
    acceptance = {"folders": {}, "judged": set()}
    previous_acceptance = LAUNCH.get("acceptance")
    LAUNCH.update(mode="accept", acceptance=acceptance, plant=plant_, game=game, commit=commit, script=os.path.relpath(os.path.abspath(script), repo).replace("\\", "/"),
                  overlay=extra.get("overlay"), rands=list(extra.get("rands") or []))
    old_in, sys.stdin = sys.stdin, _file(os.devnull)
    print("ACCEPT %s at %s" % (LAUNCH["script"], commit[:12]), flush=True)
    try:
        runpy.run_path(script, run_name="__main__")
        word, rc = "the script ended", 0
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        word = "the script ended with exit %s" % rc
    except Fault as e:
        word, rc = "FAULT %s" % e, 2 if e.name == "COULD_NOT_LOOK" else 1
    except Refused as e:
        word, rc = "REFUSED %s" % e, 3
    finally:
        sys.stdin.close()
        sys.stdin = old_in
        LAUNCH.update(game=None, overlay=None, rands=[], plant=None, acceptance=previous_acceptance)
    _require_same_inputs(W.git, commit, paths)
    for folder, session in acceptance["folders"].items():
        W.save(os.path.join(folder, "identity_confirmed"), session)
        if folder in acceptance["judged"]:
            _judge_module().judge(folder)
    print("ACCEPT %s: %s. For a kept run, use scene.py judge." % (LAUNCH["script"], word), flush=True)
    return rc


def explore(game, where=None):
    """An interactive prompt on an open session. Each run is EXPLORED."""
    import code
    LAUNCH.update(mode="explore", commit=None, script=None)
    with open(game, needs={"map": where} if where else None) as s:
        print(s.opened)
        code.interact(banner="s is the open session on %s; c is scene.cond. Each run here is EXPLORED and counts for no bar." % game,
                      local={"s": s, "scene": sys.modules[__name__], "c": cond}, exitmsg="")
    return 0


def attach(game):
    """Take over the session of a driver that is dead, to read it and to end it (scene_contracts/attach.md)."""
    W = _world()
    name, key, letter = _game_key(game)
    s = Session(W, name, key, letter)
    rec = s._receipt("scene.attach")
    taken = False
    try:
        s._take(rec)
        taken = True
        s.receipt = s._finish(rec)
    except BaseException as e:
        s.closed = True
        if not taken:
            # An incomplete takeover leaves the session available to the next recovery attempt.
            s._calmed = s._insession = s._recorded = False
        s._put_back()
        if isinstance(e, (CallFailed, ReplyLost)):
            raise Fault("COULD_NOT_LOOK", detail=str(e)) from e
        raise
    return s


def end_session(game):
    """End a dead driver's session, including one whose process record was lost."""
    W = _world()
    name, key, letter = _game_key(game)
    s = Session(W, name, key, letter)
    s._lock({"did": []})
    try:
        s.bridge = W.connect(letter)
        s._tools = {t["name"]: t for t in s._catalog()}
        s.pid = (s._look("jawa/running_mods", details=False, assembly="", loadedOf="ours").get("loaded") or {}).get("pid")
        if s.pid is None:
            raise Fault("COULD_NOT_LOOK", detail="the game's process id")
        d = s._get_state()
        rec = d["session"]
        st = s._hand_state() if hands.SESSION in s._tools else {}
        active = st.get("stage") in ("open", "closing")
        if rec is None and not active:
            print("%s: no session is open" % name)
            return 0
        driver = st.get("driver") if active else (rec or {}).get("id")
        ident = (rec or {}).get("driver")
        alive = W.alive(ident) if ident and driver == rec.get("id") else None
        if alive is not False and not (alive is None and active and st.get("leaseEnded") is True):
            raise Refused("DRIVER_ALIVE", "the driver of %s %s: %s" % (
                driver, "is alive" if alive else "could not be inspected", ident))
        did = []
        if active:
            did.append(s._end_hand("abort", driver, st))
        if (rec or {}).get("calm"):
            r = s._look("jawa/quiet_site", action="release")
            if r.get("success") is not True:
                raise Fault("CALM_NOT_RELEASED", detail=str(r.get("message") or r))
            did.append("calm released")
        if "jawa/calm_profile" in s._tools:
            # a range driver arms the calm profile under its own id (range_map_driver, scene_modcheck); a driver that died
            # leaves it armed, and the profile refuses every later driver until its owner leaves it
            prof = s._look("jawa/calm_profile", action="read")
            if prof.get("armed") and prof.get("driver") == driver:
                r = s._look("jawa/calm_profile", action="leave", driver=driver)
                if r.get("success") is not True or r.get("armed"):
                    raise Fault("CALM_NOT_RELEASED", detail=str(r.get("message") or r))
                did.append("calm profile left")
        if rec is not None:
            d["session"] = None
            s._set_state(d)
        print("%s: ended session %s (%s); %s" % (name, driver, (rec or {}).get("script"), "; ".join(did) or "nothing else was owed"))
        return 0
    finally:
        try:
            if s.bridge is not None:
                s.bridge.close()
        finally:
            if s._locked:
                print("driver lock: %s" % W.lock_release(letter))


def raw_census(files=None):
    """-> {typed operation: set of files}: every literal s.raw call in the given (default: committed) scenes."""
    if files is None:
        rc, out = _world().git("ls-files", "*.py")
        if rc != 0:
            raise Fault("COULD_NOT_LOOK", detail="git ls-files: %s" % out)
        import scene_world
        files = [os.path.join(scene_world.REPO, f) for f in out.split("\n") if f]
    ops, looked, blind = {}, 0, []
    for f in files:
        if os.path.basename(f).startswith(("selftest_scene", "scene")):
            continue
        try:
            with _file(f, encoding="utf-8", errors="replace") as fh:
                src = fh.read()
            if not re.search(r"^\s*(?:import|from)\s+scene\b", src, re.M):
                continue
            tree = ast.parse(src)
        except (OSError, SyntaxError, ValueError) as e:
            blind.append("%s: %s" % (f, e))
            continue
        looked += 1
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "raw" and n.args:
                kw = {k.arg: k.value.value for k in n.keywords if isinstance(k.value, ast.Constant)}
                name = n.args[0].value if isinstance(n.args[0], ast.Constant) else "(a name that is not a literal)"
                if name == "jawa/static_call":
                    name += " %s.%s" % (kw.get("type", "?"), kw.get("method", "?"))
                ops.setdefault(name, set()).add(f)
    return ops, looked, blind


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    verb, rest = argv[0], argv[1:]
    try:
        if verb == "help":
            t = page(rest[0] if rest else "")
            if t is None:
                print("no page %r; the pages: %s, cond, verbs" % (rest[0], ", ".join(NAMES)))
                return 3
            print(t)
            return 0
        if verb == "tools":
            got = tools(" ".join(rest))
            print("\n".join(map(repr, got)) if got else "looked: no tool matches %r" % " ".join(rest))
            return 0
        if verb == "accept" and rest and len(rest) % 2 == 1 and set(rest[1::2]) <= {"--plant", "--game"} \
                and len(set(rest[1::2])) == len(rest[1::2]):
            opt = dict(zip(rest[1::2], rest[2::2]))
            return accept(rest[0], opt.get("--plant"), game=opt.get("--game"))
        if verb == "judge":
            return _judge_module().main(rest)
        if verb == "explore" and rest:
            return explore(rest[0], rest[2] if rest[1:2] == ["--map"] and len(rest) > 2 else None)
        if verb == "end-session" and len(rest) == 1:
            return end_session(rest[0])
        if verb == "both-ways" and len(rest) == 1:
            import scene_mutants
            try:
                return scene_mutants.run_live(rest[0])
            except scene_mutants.Refused as e:
                print("REFUSED %s" % e)
                return 3
        if verb == "compare":
            import scene_compare
            return scene_compare.main(rest)
        if verb == "raw-census":
            ops, looked, blind = raw_census()
            print("%d committed scene(s) on the library were read; %d file(s) could not be read%s" % (looked, len(blind), ": " + "; ".join(blind) if blind else ""))
            for op, fs in sorted(ops.items(), key=lambda i: -len(i[1])):
                print("%-60s %d scene(s)%s" % (op, len(fs), "  PROPOSED: a reviewer decides" if len(fs) > 1 else ""))
            return 2 if blind else 0
    except Refused as e:
        print("REFUSED %s" % e)
        return 3
    except Fault as e:
        print("%s %s" % ("COULD NOT LOOK" if e.name == "COULD_NOT_LOOK" else "FAULT", e))
        return 2 if e.name == "COULD_NOT_LOOK" else 1
    print(__doc__)
    return 3


import builtins as _b  # noqa: E402
_file = _b.open               # `open` is the second of the ten names

if __name__ == "__main__":
    import scene                        # the one copy that a script imports too (its LAUNCH is the launcher's)
    sys.exit(scene.main(sys.argv[1:]))
