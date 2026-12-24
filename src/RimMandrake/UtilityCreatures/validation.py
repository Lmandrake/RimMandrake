#!/usr/bin/env python3
"""validation.py -- modcheck and live-acceptance suite for RimMandrake Utility Creatures
(mandrake.rm.utilitycreatures).

Implements the four live entries named in design/concepts/UtilityCreatures/version/test_table.json:
  - sc_command_yard     (bars: two_beasts, trained_command, clear_trees, dig_pit, refused_at_drag,
                         given_up and their inv_*; readings: T_SPEED_READING, T_LOG_CLEAN)
  - sc_left_to_nature   (bars: digger_nature, feller_nature, pen_holds and their inv_*; reading: T_RATE_READING)
  - sc_whole_season     (bar: whole_utility; reading: T_LOG_CLEAN)
  - st_settings_page    (bar: settings / LIVE_SETTINGS_PAGE)

Run offline static checks:
    python3 src/RimMandrake/UtilityCreatures/validation.py

Run one live scene against a held, deployed RimWorld game (WSL python3 re-runs itself under python.exe, because the
bridge binds Windows loopback):
    python3 src/RimMandrake/UtilityCreatures/validation.py --scene sc_command_yard [--out F] [--shots WINDIR]
    python3 src/RimMandrake/UtilityCreatures/validation.py --scene sc_command_yard --plant commands_off

Each scene collects one verdict per claim (PASS / FAIL / UNMEASURED with its evidence) and goes on after a FAIL
where the next claim does not depend on it. A bridge call that could not ask (a refusal, an undeclared parameter, a
site that did not read back clear, an advance that stopped) ends the scene UNMEASURED. Exit 0 PASS, 1 FAIL,
2 UNMEASURED.

--plant <name> sets a known-bad state after the settings reset (the check's own mutant switch, used to show a
repaired check red): commands_off, natures_off, default_changed.

Harness repair, visit 1 of Stage 6 (RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_ACCEPTANCE_VISIT_ONE): the scenes as
built never ran against the live tool surface (ImportError of RimBridgeClient; 16 of 20 tools called with parameter
names the tools do not declare; drain_log read with keys it never returns, so the log check was blind; string pawn
ids passed where the proof methods parse numbers). Every call below was read against the live schemas.

## anti-guessing notes

Test Pilot sitting of 2026-12-10 on RIMMANDRAKE_CATCH_UTILITYCREATURES_COMMAND_DROP_BY_JOB_LOG (ArchSmall, tier
utilitycreatures_list, sc_command_yard). Report: a dig order ends with give-up OtherJob at depth 1 in 2 of 10 runs.
- CAUSE (MOD, fixed in the same commit as these notes): a handler's forced Wait. Vanilla's PawnUtility.ForceWait starts
  Wait with resumeCurJobAfterwards, which suspends the animal's current job into its job queue.
  (a) A roper stops the loose digger: FollowRoper is suspended. A command accepted in that window left the queue
  alone, and at the command's first job boundary Verse.AI.ThinkNode_QueuedJob started the stale FollowRoper (first
  given by RimWorld.JobGiver_FollowRoper); the mod read that start as OtherJob. On demand: 3 of 3 drops.
  (b) A trainer's interaction in the middle of a command: the Wait itself was read as OtherJob. On demand: 1 of 1.
  TryIssueCommand now clears the animal's queued jobs, and a Wait that vanilla resumes is a pause. Checks that go red
  for this reason: the live claims given_up.rope_wait_keeps_command and given_up.training_pause_keeps_command (both
  read "giveUp OtherJob depth 1" on build 43ca46b63eb), and offline T_COMMAND_OVER_FORCED_WAIT and T_ORDER_KERNEL.
- CAUSE (MOD, fixed in the same commit; a second fault, met in run 11 of the series on the first fix): the digger digs
  the square under its feet. The dig job walks with PathEndMode.Touch, which is met ON the square, and the command
  picks the nearest square first, which is the animal's own. The digger stood in a pit of depth 6, deeper than it
  climbs (FlowWorks RM_PitTrapMath.ClimbLimit); every later drag read AreaUnreachable, the handler read "No path", and
  its food job ended ErroredPather. The scene then read given_up.hunger_drops and given_up.second_drag_finishes FAIL.
  The dig job now steps beside the square first. Checks that go red for this reason: the live claim
  dig_pit.stands_beside_its_pit, and offline T_DIG_STANDS_BESIDE and T_ORDER_KERNEL (RM_StandBesideRule).
- RULED OUT: FlowWorks JobGiver_RM_AnimalDrink takes the digger. No job log of any run names that giver.
- RULED OUT: a temperature injury sends the digger to shelter. The maps read 54F and 61F in spring, and no job log
  names SeekSafeTemperature.
- RULED OUT: the floor reservation is refused and the animal wanders. The job that ends the command comes from
  ThinkNode_QueuedJob, never from a wander giver.
- RULED OUT: vanilla's Wait after an errored job. The Wait carries the handler as target A and the end condition
  InterruptForced, never Errored.
- RULED OUT (in-game visit 2): the nature urge, a path error, no food, the step size of the advance, and the first run
  after a launch.
- INSTRUMENT: vanilla's per-pawn job log (debug action "T: Toggle Job Logging") is not saved. A scene that saves and
  loads loses the log; turn it on again after the load, or the second half of the scene is untraced.
- INSTRUMENT: FlowWorks keeps maxDigDepth at 4 or more. A scene that sets 3 still digs to 4; read the cap, never set
  a smaller one to shorten a run.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PROOF_TYPE = "RimMandrake.UtilityCreatures.RM_UtilityCreaturesProof"
FW_SETTINGS = "RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings"
SETTINGS_FIELDS = (
    "commandsEnabled",
    "diggerNatureEnabled",
    "fellerNatureEnabled",
    "diggerNatureFrequency",
    "fellerNatureFrequency",
    "commandWorkSpeedMultiplier",
)
SPECIES = ("RM_UtilityDigger", "RM_UtilityFeller")
PLANTS = {
    "commands_off": "commandsEnabled=false",
    "natures_off": "diggerNatureEnabled=false,fellerNatureEnabled=false",
    "default_changed": "diggerNatureFrequency=2",
}
RELOAD_SAVE = "RM_UtilityCreatures_reload"


class CouldNotAsk(Exception):
    """The check could not ask the game (UNMEASURED), never a FAIL of the mod."""


# --------------------------------------------------------------------------------------------------------------- calls

def _call(bridge, tool, **kwargs):
    """One bridge call. The client refuses an undeclared parameter (UnknownParameterError) and a refused or
    failed call is a could-not-ask, never a soft pass."""
    try:
        res = bridge.call(tool, kwargs) if hasattr(bridge, "call") else bridge(tool, kwargs)
    except Exception as e:  # noqa: BLE001 - every transport or parameter fault is a could-not-ask
        raise CouldNotAsk("%s %s raised %s: %s" % (tool, json.dumps(kwargs)[:160], type(e).__name__, e))
    if not isinstance(res, dict) or res.get("success") is not True:
        raise CouldNotAsk("%s %s answered %s" % (tool, json.dumps(kwargs)[:160], json.dumps(res, default=str)[:400]))
    return res


def _static(bridge, method, arg=""):
    # jawa/static_call matches by parameter count: an empty args string calls a 0-parameter overload, which the proof
    # methods do not have; one space is a 1-parameter call with a blank string (each method reads blank as "no arg").
    res = _call(bridge, "jawa/static_call", type=PROOF_TYPE, method=method, args=arg if arg else " ")
    return str(res.get("result") or "")


def _kv(text):
    out = {}
    for tok in str(text or "").split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out.setdefault(k, v)
    return out


def _state(bridge, nid):
    text = _static(bridge, "ProofPawnState", str(nid))
    st = _kv(text)
    m = re.search(r" inspect=(.*)$", text)
    if m:
        st["inspect"] = m.group(1).strip()  # the inspect line holds spaces: the rest of the reply
    if st.get("id") != str(nid):
        raise CouldNotAsk("ProofPawnState found no pawn %s" % nid)
    return st


def _drag(bridge, nid, x0, z0, x1, z1):
    return _kv(_static(bridge, "ProofTriggerDrag", "%d,%d,%d,%d,%d" % (nid, x0, z0, x1, z1)))


def _rect(x0, z0, x1, z1):
    return "%d,%d,%d,%d" % (min(x0, x1), min(z0, z1), abs(x1 - x0) + 1, abs(z1 - z0) + 1)


def _spawn(bridge, kind, x, z, faction="player"):
    res = _call(bridge, "jawa/spawn_pawn", kindDef=kind, faction=faction, x=x, z=z)
    pawns = res.get("pawns") or []
    if not pawns or not pawns[0].get("ok") or not pawns[0].get("spawned"):
        raise CouldNotAsk("spawn of %s at %d,%d failed: %s" % (kind, x, z, json.dumps(res)[:300]))
    sid = pawns[0]["id"]
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import scene_cast   # the fixed cast: no random backstory, trait or age disables the work the scene orders
    if scene_cast.humanlike(kind):
        try:
            scene_cast.fix(lambda tool, **a: _call(bridge, tool, **a), sid)
        except scene_cast.CastFault as e:
            raise CouldNotAsk("fixed cast of %s refused: %s" % (sid, e))
    m = re.search(r"(\d+)$", sid)
    if not m:
        raise CouldNotAsk("spawned pawn id %r carries no thingIDNumber" % sid)
    CAST_NIDS.add(m.group(1))
    return {"sid": sid, "nid": int(m.group(1)), "name": pawns[0].get("name")}


def _capable_colonist(bridge, x, z, skill, tries=8):
    """A spawned colonist set to skill 20 in `skill`. A colonist whose backstory disables the skill is refused by
    jawa/set_pawn_skill; it stays on the map with its work switched off by the scene, and another is spawned."""
    last = None
    for _ in range(tries):
        c = _spawn(bridge, "Colonist", x, z)
        try:
            _call(bridge, "jawa/set_pawn_skill", pawn=c["sid"], skill=skill, level=20)
            return c
        except CouldNotAsk as e:
            last = e
    raise CouldNotAsk("no colonist of %d could take %s 20: %s" % (tries, skill, last))


_SINCE_PROTECT = [0]
_SINCE_READY = [0]
READY = []  # commanded animals whose needs the advance keeps full during a command section (emptied for a needs test)
CAST_NIDS = set()
STOP_ON = "death,colony_loss,colonist_hostile,hostile_arrival,threat_structure,modal_stuck,clock_discontinuity"
STOPS_PASSED = []


def _advance(bridge, ticks):
    """Advance through jawa/safe_advance. The quick-test colony has no food stock, so its colonists starve within a
    day; every 2,500 advanced ticks their food and rest are topped up (debug_process.md, A long clock advance: the
    colony is protected, and no row of these scenes is about health, needs, damage or death)."""
    _SINCE_PROTECT[0] += int(ticks)
    _SINCE_READY[0] += int(ticks)
    if READY and _SINCE_READY[0] >= 1000:
        # A long command section outlasts an animal's rest: it falls asleep and gives the command up (visit 1, the
        # second-drag pit). The section is about the command; the needs test stages its own hunger with READY empty.
        _SINCE_READY[0] = 0
        _ready(bridge, *READY)
    if _SINCE_PROTECT[0] >= 2500:
        _SINCE_PROTECT[0] = 0
        _protect_colony(bridge)
    left, res = int(ticks), None
    for _ in range(8):
        try:
            # Stops that end the colony's safety only; the cast's own state (downed, hungry, dead) is read by each claim,
            # and wild animals downed far from the site stopped an advance eight times (visit 1).
            res = bridge.call("jawa/safe_advance", {"ticks": left, "timeoutMs": max(60000, left * 100), "stopOn": STOP_ON})
        except Exception as e:  # noqa: BLE001
            raise CouldNotAsk("safe_advance raised %s: %s" % (type(e).__name__, e))
        done = int((res or {}).get("executed") or 0)
        if isinstance(res, dict) and res.get("state") == "done" and done == left:
            return int(res.get("ticksGame") or res.get("tickTo") or 0)
        stop = (res or {}).get("stopBy") or {}
        subject = str(stop.get("subjectId"))
        if res is None or res.get("state") != "stopped" or subject in CAST_NIDS or stop.get("kind") in (
                "colony_loss", "modal_stuck", "clock_discontinuity", "colonist_hostile", "hostile_arrival",
                "threat_structure", "specimen_lost"):
            raise CouldNotAsk("safe_advance did not finish %d ticks: state %s executed %s stop %s" % (
                ticks, (res or {}).get("state"), done, json.dumps(stop)[:300]))
        # A stop on a pawn outside the scene's cast (a wild animal downed elsewhere, a debug colonist starving) is
        # recorded and the advance goes on: it cannot touch what the scene reads.
        STOPS_PASSED.append({"kind": stop.get("kind"), "subject": stop.get("subject"), "tick": stop.get("tick"),
                             "detail": stop.get("detail")})
        _protect_colony(bridge)
        left -= done
        if left <= 0:
            return int(res.get("tickTo") or 0)
    raise CouldNotAsk("safe_advance stopped 8 times in one advance of %d ticks: %s" % (ticks, STOPS_PASSED[-3:]))


def _things(bridge, rect, defname=None, group=None):
    kw = {"rect": rect, "limit": 500}
    if defname:
        kw["defName"] = defname
    if group:
        kw["group"] = group
    res = _call(bridge, "jawa/list_things", **kw)
    if not res.get("isCompleteList", True):
        raise CouldNotAsk("list_things %s was not a complete list" % rect)
    return res.get("things") or []


def _trees(bridge, cells):
    """Plant grown trees (growth 1.0) on the given (def, x, z) cells. A spawned plant is a sprout at growth 0, whose
    chop yields no wood, so the wood readings need grown trees (jawa/set_plants sets the growth stage)."""
    by = {}
    for d, x, z in cells:
        by.setdefault(d, []).append("%s:%d,%d" % (d, x, z))
    for d, ops in by.items():
        r = _call(bridge, "jawa/set_plants", ops=";".join(ops), growth=1.0)
    return True


def _count(bridge, rect, defname):
    return sum(int(t.get("stackCount") or 1) for t in _things(bridge, rect, defname=defname))


def _depth(bridge, x, z):
    r = _call(bridge, "jawa/flowworks_excavation_report", x=x, z=z)
    if "depth" not in r:
        raise CouldNotAsk("no FlowWorks depth at %d,%d: %s" % (x, z, json.dumps(r)[:200]))
    return int(r["depth"])


def _colonist_dig_ticks(bridge, cells, rect, depth_cap, guard_ticks=120000, step=250):
    """The ticks a colonist takes to dig `cells` to depth_cap, from this call's own start -> (ticks or None, depths).
    A plain FlowWorks order is one cut, so the order is put back after each cut (checked every `step` ticks, as a
    player gives the next order); the colonist drinks, eats and rests as in play. None when the cells were already at
    depth (no digging timed) or the guard ran out. guard_ticks is a hang guard (one cut measured 7,000-15,000 ticks at
    depth 2-3 on 2026-12-10), not a speed bar."""
    if all(_depth(bridge, *c) >= depth_cap for c in cells):
        return None, [_depth(bridge, *c) for c in cells]
    r = _call(bridge, "jawa/designate_batch", action="add", designation="RM_DigCanal", rect=rect)
    if int(r.get("added") or 0) != len(cells):
        raise CouldNotAsk("the colonist control's RM_DigCanal order on %s placed %s of %d" % (rect, r.get("added"),
                                                                                           len(cells)))
    elapsed = 0
    while elapsed < guard_ticks:
        _advance(bridge, step)
        elapsed += step
        if all(_depth(bridge, *c) >= depth_cap for c in cells):
            return elapsed, [_depth(bridge, *c) for c in cells]
        if not _call(bridge, "jawa/designate_batch", action="query", designation="RM_DigCanal", rect=rect).get("total"):
            _call(bridge, "jawa/designate_batch", action="add", designation="RM_DigCanal", rect=rect)
    return None, [_depth(bridge, *c) for c in cells]


def _colonists(bridge, rect=None):
    scope = {"rect": rect} if rect else {}
    res = _call(bridge, "jawa/list_pawns", faction="player", limit=200, **scope)
    return [p for p in res.get("pawns") or [] if p.get("intelligence") == "Humanlike" and not p.get("dead")]


def _home_after_builds(bridge, site_rect, home_rect=None):
    """Vanilla's auto home area adds home around every player building as it spawns, so the fences and walls a scene
    builds put its pens back into the home area, where a pit by nature is never dug (visit 1: penned diggers made no
    act until home was cleared after the builds). Called after the last build: the site's home is cleared and the
    scene's own home rect painted."""
    _call(bridge, "jawa/paint_area", area="home", ops=site_rect, value=False)
    if home_rect:
        _call(bridge, "jawa/paint_area", area="home", ops=home_rect, value=True)


def _ready(bridge, *animals):
    """Food and rest full for the commanded animals before a command section: the section is about the command, and
    a hunger or sleep that falls in it is the given_up claim's own test, staged on purpose (visit 1: a clearing after
    the load gave itself up on hunger)."""
    for a in animals:
        # RM_Thirst is FlowWorks' (on the small list): a thirsty penned animal paths to water it cannot reach, its
        # path errors, vanilla starts Wait and the command reads that as an interruption (visit 1).
        for need in ("Food", "Rest", "RM_Thirst"):
            _call(bridge, "jawa/pawn_need", pawn=a["sid"], action="need", need=need, level=1.0)


def _protect_colony(bridge, extra=()):
    """The colony's safety for a clock advance longer than a day (debug_process.md, A long clock advance): every
    colonist's food and rest, and the needs of the named animals, are topped up. Rows of these scenes are not about
    health, needs, damage or death; the topping is in each row's `held` list."""
    for p in _colonists(bridge):
        for need in ("Food", "Rest", "RM_Thirst"):
            try:
                _call(bridge, "jawa/pawn_need", pawn=p["id"], action="need", need=need, level=1.0)
            except CouldNotAsk:
                pass
    for sid in extra:
        for need in ("Food", "RM_Thirst"):
            _call(bridge, "jawa/pawn_need", pawn=sid, action="need", need=need, level=1.0)


def _clear_site(bridge, x0, z0, x1, z1):
    """Clear the rect (things, plants, rock, roof and any pawn in it) and read it back empty: an unclear site is
    UNMEASURED/SITE, never a mod FAIL."""
    rect = _rect(x0, z0, x1, z1)
    inside = [p["id"] for p in _call(bridge, "jawa/list_pawns", rect=rect, faction="player", limit=50).get("pawns") or []
              if p.get("intelligence") == "Humanlike"]
    if inside:
        # GenDebug.ClearArea destroys pawns too: clearing a colonist ends the colony (GameEnder, visit 1).
        raise CouldNotAsk("site %s holds colonists %s; it is not cleared" % (rect, inside))
    _call(bridge, "jawa/clear_area", rect=rect, dryRun=False)
    # The quick-test colony's home area reaches into the site, and a pit by nature is never dug in the home area: a
    # penned digger had no ground to dig (visit 1). The site starts with no home; each scene paints its own.
    _call(bridge, "jawa/paint_area", area="home", ops=rect, value=False)
    left = _things(bridge, rect)
    pawns = _call(bridge, "jawa/list_pawns", rect=rect, limit=50).get("pawns") or []
    if left or pawns:
        raise CouldNotAsk("site %s did not read back clear: things %s pawns %s" % (
            rect, [t.get("def") for t in left][:10], [p.get("id") for p in pawns][:10]))
    return {"rect": rect, "clear": True}


def _log_mark(bridge):
    res = _call(bridge, "jawa/drain_log", errorsOnly=True, limit=1000)
    return {(m.get("type"), m.get("text")): int(m.get("repeats") or 1) for m in res.get("messages") or []}


# Known noise of the small list, never charged to the mod: Cherry Picker (on the list) removes ResearchProjectDef/
# Deathrest; vanilla ResearchManager.GetProgress adds a progress key for any project it is asked about, so a save made
# after anything asked about a Deathrest building's prerequisite carries a key the load cannot resolve (visit 1:
# seen on some scene reloads; controls of every non-mod scene step and of the commanded animals alone were clean;
# neither UtilityCreatures nor FlowWorks holds research code). Each one seen is listed in LOG_NOISE_SEEN.
LOG_NOISE = (re.compile(r"^Could not load reference to Verse\.ResearchProjectDef named Deathrest$"),
             re.compile(r"^Null key while loading dictionary of Verse\.ResearchProjectDef and System\.Single\. label=progress$"))
LOG_NOISE_SEEN = []


def _log_new(bridge, mark):
    """Errors and warnings logged since `mark` (a message counts again when its repeat count grew). Every Error and
    Exception counts; a warning counts when it names this mod or FlowWorks. LOG_NOISE is recorded, not charged."""
    bad = []
    for (kind, message), repeats in _log_mark(bridge).items():
        if repeats <= mark.get((kind, message), 0):
            continue
        text = str(message or "")
        if any(rx.match(text.strip()) for rx in LOG_NOISE):
            LOG_NOISE_SEEN.append(text[:200])
            continue
        if kind in ("Error", "Exception") or re.search(r"UtilityCreatures|RM_Utility|FlowWorks", text):
            bad.append("%s: %s" % (kind, text[:300]))
    return bad


def _reload(bridge, name=RELOAD_SAVE):
    """Save the running game under `name` and load it back. An autosave alone never loads, so it cannot show that a
    load keeps a command."""
    _call(bridge, "rimworld/save_game", saveName=name)
    time.sleep(3.0)
    _call(bridge, "rimworld/load_game_ready", saveName=name, readiness="playable", pauseIfNeeded=True,
          timeoutMs=300000)
    # 300 s is a hang guard (a load of the small list takes seconds), never a speed bar.
    for _ in range(300):
        try:
            mi = bridge.call("jawa/map_info", {})
        except Exception:  # noqa: BLE001 - the bridge answers nothing while the load runs
            mi = None
        if isinstance(mi, dict) and mi.get("success") is True and mi.get("sizeX"):
            return
        time.sleep(1.0)
    raise CouldNotAsk("save %r did not load back to a map within 300 s" % name)


def _calm(S):
    """Arm the bridge's calm profile (standard/1) with clear=true: storyteller, raids, quests, random mental states
    and disease held; hostiles and predators cleared. Weather is not forced (pits fill with rain as in play). The
    arm's own reply is kept in the scene's notes; a refused arm leaves the scene to its other guards."""
    try:
        r = _call(S.bridge, "jawa/calm_profile", action="arm", driver="BENCH",
                  spec=json.dumps({"profile": "standard", "version": 1, "clear": True, "minutes": 240}))
        S.notes["calm"] = json.dumps(r, default=str)[:600]
        S.held.append("calm profile standard/1 with clear (storyteller, incidents, predators); weather not forced")
    except CouldNotAsk as e:
        S.notes["calm"] = "not armed: %s" % e


def _settings_reset(bridge, plant):
    _static(bridge, "ProofSettings", "reset")
    if plant:
        _static(bridge, "ProofSettings", PLANTS[plant])


def _signs(bridge):
    """All active nature signs -> [(x, z, text)]."""
    text = _static(bridge, "ProofCellSign", "all")
    out = []
    if text.strip() in ("", "none"):
        return out
    for part in text.split(" | "):
        m = re.match(r"\s*(-?\d+),(-?\d+)=(.*)$", part)
        if m:
            out.append((int(m.group(1)), int(m.group(2)), m.group(3).strip()))
    return out


def _in(x, z, box):
    x0, z0, x1, z1 = box
    return x0 <= x <= x1 and z0 <= z <= z1


def _roster_from_xml():
    """Each species' BiomeDef wildAnimals homes, read as XML (the mod's own BiomeDefs and its patches), as the blind
    challenge's lane 1 asked ('wildAnimals read as XML')."""
    homes = {s: [] for s in SPECIES}
    for sub in ("Defs", "Patches"):
        base = os.path.join(HERE, sub)
        for root_dir, _dirs, files in os.walk(base):
            for f in files:
                if not f.endswith(".xml"):
                    continue
                path = os.path.join(root_dir, f)
                try:
                    root = ET.parse(path).getroot()
                except ET.ParseError:
                    continue
                for biome in root.iter("BiomeDef"):
                    for wa in biome.iter("wildAnimals"):
                        for child in wa:
                            if child.tag in homes:
                                homes[child.tag].append(biome.findtext("defName") or path)
                for op in root.iter("Operation"):
                    xp = op.findtext("xpath") or ""
                    val = op.find("value")
                    if "wildAnimals" in xp and val is not None:
                        for child in val.iter():
                            if child.tag in homes:
                                homes[child.tag].append(xp)
    return homes


class Scene:
    def __init__(self, name, bridge, shots=None):
        self.name, self.bridge, self.shots = name, bridge, shots
        self.claims, self.notes, self.held = {}, {}, []
        self.shot_paths = []

    def claim(self, cid, ok, evidence):
        self.claims[cid] = {"verdict": "PASS" if ok else "FAIL", "evidence": evidence}
        return ok

    def unmeasured(self, cid, why):
        self.claims[cid] = {"verdict": "UNMEASURED", "evidence": why}

    def reload(self):
        _reload(self.bridge)

    def shot(self, label, x0, z0, x1, z1):
        if not self.shots:
            return
        try:
            _call(self.bridge, "jawa/clear_ui", devWindows=True, clearSelection=True)
            res = _call(self.bridge, "rimworld/screenshot_cell_rect", x=min(x0, x1), z=min(z0, z1),
                        width=abs(x1 - x0) + 1, height=abs(z1 - z0) + 1, paddingCells=2,
                        fileName="%s_%s" % (self.name, label), suppressMessage=True)
            self.shot_paths.append(res.get("path") or res.get("filePath") or res.get("screenshotPath")
                                   or json.dumps(res)[:200])
        except CouldNotAsk as e:
            self.shot_paths.append("COULD NOT TAKE %s: %s" % (label, e))

    def result(self, aborted=None):
        verdicts = [c["verdict"] for c in self.claims.values()]
        if "FAIL" in verdicts:
            verdict = "FAIL"
        elif aborted or "UNMEASURED" in verdicts or not verdicts:
            verdict = "UNMEASURED"
        else:
            verdict = "PASS"
        self.notes["advance_stops_passed"] = list(STOPS_PASSED)
        self.notes["log_noise_seen"] = list(LOG_NOISE_SEEN)
        return {"scene": self.name, "verdict": verdict, "aborted": aborted, "claims": self.claims,
                "notes": self.notes, "held": self.held, "shots": self.shot_paths}


GROWS_TREES = ("TemperateForest", "TemperateSwamp", "AridShrubland", "BorealForest", "TropicalRainforest",
               "TropicalSwamp", "ColdBog")


def _fresh_map(bridge, tries=6):
    """A new quick-test colony for the scene, so no pit depth, nature sign or animal of an earlier run stands in the
    site (clear_area removes things, never FlowWorks depths or the sign component's records). The scenes plant
    oaks, birches, pines and poplars, so the map's biome must grow trees; another map is drawn when it does not."""
    seen = []
    for _ in range(tries):
        _call(bridge, "rimworld/go_to_main_menu")
        time.sleep(2.0)
        _call(bridge, "rimworld/start_debug_game_ready", readiness="playable", pauseIfNeeded=True, timeoutMs=240000)
        info = _call(bridge, "jawa/map_info")
        hostile = [p.get("def") for p in _call(bridge, "jawa/list_pawns", faction="hostile", limit=20).get("pawns") or []]
        seen.append((info.get("mapBiome"), hostile[:5]))
        # A map that starts with hostiles (a mech cluster, an ancient danger) stops every advance: draw another.
        if info.get("mapBiome") in GROWS_TREES and not hostile:
            # A dormant hive or a mech cluster is a threat structure: safe_advance stops on it from the first chunk.
            probe = bridge.call("jawa/safe_advance", {"ticks": 60, "timeoutMs": 60000})
            if isinstance(probe, dict) and probe.get("state") == "done":
                return {"biome": info.get("mapBiome"), "tile": info.get("tile"), "drawn": seen}
            seen.append(("advance stopped", ((probe or {}).get("stopBy") or {}).get("detail")))
    raise CouldNotAsk("no quick-test map of %d grew trees with no hostile on it: %s" % (tries, seen))


def _map_centre(bridge):
    """The scene's site centre: 40 cells east of the map centre, clear of the quick-test colony, whose colonists start
    at the centre and are drafted where they stand (_hold_home_colonists)."""
    info = _call(bridge, "jawa/map_info")
    return int(info["sizeX"]) // 2 + 40, int(info["sizeZ"]) // 2, info.get("mapBiome")


def _yard(S, bay, radius):
    if bay is None:
        cx, cz, biome = _map_centre(S.bridge)
    else:
        x, z, width, height = bay["rect"]
        if min(width, height) < 2 * radius + 3:
            raise CouldNotAsk("site: %s cannot fit the staged plot and perimeter" % bay["name"])
        cx, cz = x + width // 2, z + height // 2
        biome = _call(S.bridge, "jawa/map_info").get("mapBiome")
    S.notes["map"] = {"centre": [cx, cz], "biome": biome}
    return cx, cz, _rect(cx - radius, cz - radius, cx + radius, cz + radius)


def _hold_home_colonists(S):
    """Draft every colonist on the map before the scene spawns its own, so none walks into the site, works its
    trees or ropes its animals. Their food and rest are topped up (_protect_colony)."""
    held = []
    for p in _colonists(S.bridge):
        _call(S.bridge, "jawa/set_draft", pawnId=p["id"], drafted=True)
        held.append(p["id"])
    S.notes["home_colonists_drafted"] = held
    if held:
        S.held.append("the quick-test colony's own colonists drafted at the map centre")


# ------------------------------------------------------------------------------------------------------------- static

def static_checks():
    """Offline structural check of About.xml, Defs, DLL, and Settings fields."""
    bad = []
    about = os.path.join(HERE, "About", "About.xml")
    if not os.path.isfile(about):
        bad.append("missing About/About.xml")
    else:
        root = ET.parse(about).getroot()
        if (root.findtext("packageId") or "").strip() != "mandrake.rm.utilitycreatures":
            bad.append("About.xml packageId != mandrake.rm.utilitycreatures")

    dll = os.path.join(HERE, "Assemblies", "RimMandrakeUtilityCreatures.dll")
    if not os.path.isfile(dll):
        bad.append("missing Assemblies/RimMandrakeUtilityCreatures.dll")

    mod_cs = os.path.join(HERE, "Source", "UtilityCreaturesMod.cs")
    if not os.path.isfile(mod_cs):
        bad.append("missing Source/UtilityCreaturesMod.cs")
    else:
        src = open(mod_cs, encoding="utf-8").read()
        for f in SETTINGS_FIELDS:
            if f not in src:
                bad.append(f"UtilityCreaturesMod.cs missing setting field {f}")

    return bad


# ----------------------------------------------------------------------------------------------------- sc_command_yard

def sc_command_yard(S, plant=None):
    """Scene sc_command_yard: two_beasts, trained_command, clear_trees, dig_pit, refused_at_drag, given_up (and their
    inv_* bars); readings T_SPEED_READING and T_LOG_CLEAN."""
    _calm(S)
    _hold_home_colonists(S)
    mark = _log_mark(S.bridge)
    _settings_reset(S.bridge, plant)
    _read_command_yard(S, _stage_command_yard(S), mark)


def _stage_command_yard(S, bay=None):
    b = S.bridge
    cx, cz, site_rect = _yard(S, bay, 18)
    if bay is None:
        S.notes["site"] = _clear_site(b, cx - 18, cz - 18, cx + 18, cz + 18)
    _call(b, "jawa/set_terrain_batch", ops="Soil:%s" % _rect(cx - 16, cz - 16, cx + 16, cz + 16))
    _call(b, "jawa/set_terrain_batch", ops="TileGranite:%s" % _rect(cx + 12, cz - 1, cx + 12, cz + 1))
    # The second pit (given_up hunger) lies on gravel ground: FlowWorks leaves spoil only from rubble and rock ("Dirt makes
    # no chunks"), and an ordered pit is one level deep, so a soil pit leaves none (measured 2026-12-11: 0 gravel from
    # every animal and colonist cut on soil at depth 1). A cut at a new depth on rubble leaves one gravel, with no roll.
    _call(b, "jawa/set_terrain_batch", ops="Gravel:%s" % _rect(cx + 6, cz + 2, cx + 7, cz + 2))
    _call(b, "jawa/paint_area", area="home", ops=_rect(cx + 4, cz - 1, cx + 4, cz + 1), value=True)
    stand1 = (cx - 10, cz + 6, cx - 7, cz + 6)
    stand2 = (cx - 10, cz + 10, cx - 7, cz + 10)
    _trees(b, [("Plant_TreeOak", x, z) for x in range(cx - 10, cx - 6) for z in (cz + 6, cz + 10)]
           + [("Plant_Berry", cx - 10, cz + 7), ("Plant_TallGrass", cx - 9, cz + 7)])
    _call(b, "jawa/spawn_batch", ops="ChunkGranite:%d,%d" % (cx - 8, cz + 7))
    _call(b, "jawa/build_batch", ops="Wall:%d,%d" % (cx - 7, cz + 7), stuff="BlocksGranite", faction="player")
    # Grass beside the pits: a hungry animal on bare soil finds no food and wanders, so its give-up reads OtherJob
    # instead of hunger (visit 1); in play a field holds grass.
    _call(b, "jawa/set_plants", ops="Plant_Grass:%s" % _rect(cx + 1, cz + 4, cx + 3, cz + 6), growth=1.0)
    keep = [(cx - 10, cz + 7, "Plant_Berry"), (cx - 9, cz + 7, "Plant_TallGrass"),
            (cx - 8, cz + 7, "ChunkGranite"), (cx - 7, cz + 7, "Wall")]
    fence = ["Fence:%d,%d" % (x, z) for x in range(cx - 15, cx - 9) for z in (cz - 2, cz + 2)]
    fence += ["Fence:%d,%d" % (x, z) for x in (cx - 15, cx - 10) for z in range(cz - 1, cz + 2)]
    fence += ["FenceGate:%d,%d" % (cx - 12, cz + 2)]
    _call(b, "jawa/build_batch", ops=";".join(fence), stuff="WoodLog", faction="player")
    _call(b, "jawa/build_batch", ops="PenMarker:%d,%d" % (cx - 12, cz), faction="player")
    pen_box = (cx - 14, cz - 1, cx - 11, cz + 1)

    dig = _spawn(b, "RM_UtilityDigger", cx + 2, cz)
    dig_u = _spawn(b, "RM_UtilityDigger", cx + 2, cz - 4, faction="none")
    fel = _spawn(b, "RM_UtilityFeller", cx - 13, cz)
    fel_u = _spawn(b, "RM_UtilityFeller", cx - 12, cz - 6, faction="none")
    mv = _spawn(b, "Megavole", cx, cz - 6)
    mu = _spawn(b, "Muffalo", cx - 3, cz - 6)
    col = _capable_colonist(b, cx - 6, cz + 10, "Plants")
    col2 = _capable_colonist(b, cx + 10, cz + 11, "Mining")
    # The handler who takes the feller back to its pen after the command (vanilla's rope work).
    handler = _capable_colonist(b, cx - 6, cz - 10, "Animals")
    S.notes["cast"] = {k: v["sid"] for k, v in dict(dig=dig, dig_u=dig_u, fel=fel, fel_u=fel_u, megavole=mv,
                                                    muffalo=mu, colonist_cut=col, colonist_dig=col2,
                                                    handler=handler).items()}
    # Matched colonist jobs: skill 20 in Plants (stand 2) and in Mining with a shovel (the colonist pit).
    # Every other colonist leaves the plants, the haul and the digging to the matched pair.
    for p in _colonists(b, rect=site_rect) if bay else _colonists(b):
        for wt in ("PlantCutting", "Mining", "Hauling", "Handling"):
            _call(b, "jawa/set_work_priority", pawnId=p["id"], workType=wt, priority=0)
    _call(b, "jawa/set_work_priority", pawnId=col["sid"], workType="PlantCutting", priority=1)
    _call(b, "jawa/set_work_priority", pawnId=handler["sid"], workType="Handling", priority=1)
    _call(b, "jawa/set_work_priority", pawnId=col2["sid"], workType="Mining", priority=1)
    _call(b, "jawa/spawn_batch", ops="RM_Shovel:%d,%d" % (cx + 10, cz + 12), stuff="Steel")
    shovels = _things(b, _rect(cx + 10, cz + 12, cx + 10, cz + 12), defname="RM_Shovel")
    if shovels:
        _call(b, "jawa/inventory_transfer", pawn=col2["sid"], mode="add", thing=shovels[0]["id"])

    for a, tr in ((dig, "RM_Train_DigPit"), (fel, "RM_Train_ClearTrees")):
        _call(b, "jawa/animal_train", pawn=a["sid"], trainable="Obedience", complete=True)
        _call(b, "jawa/animal_train", pawn=a["sid"], trainable=tr, complete=True)
    if bay is not None:
        _home_after_builds(b, site_rect, _rect(cx + 4, cz - 1, cx + 4, cz + 1))
    _trees(b, [("Plant_TreeOak", x, cz + 13) for x in range(cx - 4, cx - 1)])
    return dict(cx=cx, cz=cz, stand1=stand1, stand2=stand2, keep=keep, pen_box=pen_box,
                dig=dig, dig_u=dig_u, fel=fel, fel_u=fel_u, mv=mv, mu=mu, handler=handler)


def _read_command_yard(S, staged, mark):
    b = S.bridge
    cx, cz, stand1, stand2 = staged["cx"], staged["cz"], staged["stand1"], staged["stand2"]
    keep, pen_box, dig, dig_u = staged["keep"], staged["pen_box"], staged["dig"], staged["dig_u"]
    fel, fel_u, mv, mu = staged["fel"], staged["fel_u"], staged["mv"], staged["mu"]

    # two_beasts / inv_two_new_species: the defs load, and each species lives wild in exactly one home biome.
    defs = _call(b, "jawa/get_defs", defs=";".join("ThingDef/%s;PawnKindDef/%s" % (s, s) for s in SPECIES)
                 + ";TrainableDef/Obedience;TrainableDef/RM_Train_DigPit;TrainableDef/RM_Train_ClearTrees",
                 fields="defName,label,listPriority,specialTrainable")
    S.notes["defs"] = [(d.get("requested"), d.get("found"), d.get("label"), d.get("fields")) for d in defs["defs"]]
    homes = _roster_from_xml()
    S.notes["home_biomes"] = homes
    S.claim("two_beasts.defs_load", defs.get("foundCount") == 7, "%s of 7 defs resolved" % defs.get("foundCount"))
    S.claim("two_beasts.one_home_biome", all(len(homes[s]) == 1 for s in SPECIES),
            "wildAnimals homes read as XML: %s" % homes)
    pri = {d["defName"]: (d.get("fields") or {}).get("listPriority") for d in defs["defs"] if d.get("found")}
    S.claim("trained_command.column_after_obedience",
            all(isinstance(pri.get(t), (int, float)) and pri[t] < pri.get("Obedience", 0)
                for t in ("RM_Train_DigPit", "RM_Train_ClearTrees")),
            "listPriority (higher shows first on the Animals tab): %s" % pri)

    tamed = {}
    for animal, species in zip((dig_u, fel_u), SPECIES):
        before = _state(b, animal["nid"])
        result = _call(b, "jawa/instant_recruit", pawn=animal["sid"], recruiter=staged["handler"]["sid"])
        after = _state(b, animal["nid"])
        tamed[species] = (before.get("fac"), after.get("fac"), after.get("def"), result.get("isAnimal"))
        _call(b, "jawa/animal_train", pawn=animal["sid"], trainable="Obedience", complete=True)
    S.claim("two_beasts.tame", all(row == ("other", "player", species, True) for species, row in tamed.items()),
            "vanilla taming success path (before, after, def, animal): %s" % tamed)

    _advance(b, 1)

    st_fel = _state(b, fel["nid"])
    if st_fel.get("pen") == "none":
        raise CouldNotAsk("site: the trained feller is not in its pen before the command: %s" % st_fel)
    S.notes["feller_pen_marker"] = st_fel.get("pen")
    S.shot("staged", cx - 16, cz - 8, cx + 14, cz + 12)

    # trained_command / inv_training_directs: the button only on a trained beast.
    giz = {}
    for k, a, want in (("dig", dig, "True"), ("dig_untrained", dig_u, "False"), ("fel", fel, "True"),
                       ("fel_untrained", fel_u, "False"), ("megavole", mv, "False"), ("muffalo", mu, "False")):
        giz[k] = (_state(b, a["nid"]).get("gizmo"), want)
    S.claim("trained_command.gizmo_rule", all(g == w for g, w in giz.values()), "gizmo (got, want): %s" % giz)
    trainables = ("RM_Train_DigPit", "RM_Train_ClearTrees")
    offered = {}
    for animal, want in ((dig_u, [trainables[0]]), (fel_u, [trainables[1]]), (mv, []), (mu, [])):
        rows = _call(b, "jawa/animal_trainable_visibility", pawn=animal["sid"],
                     trainables=",".join(trainables)).get("rows")
        if not isinstance(rows, list) or {r.get("trainable") for r in rows} != set(trainables):
            raise CouldNotAsk("Animal Training tab visibility census is missing for " + animal["sid"])
        offered[animal["sid"]] = (sorted(r["trainable"] for r in rows if r.get("visible")), want)
    S.claim("trained_command.species_columns", all(got == want for got, want in offered.values()),
            "Training tab visibility (got, want): %s" % offered)

    # refused_at_drag / inv_refuse_at_click: refused at once with its reason, nothing stored, nothing dug.
    bare = _drag(b, fel["nid"], cx - 4, cz - 12, cx - 2, cz - 10)
    mixed = _drag(b, dig["nid"], cx + 11, cz, cx + 12, cz)
    untrained = _drag(b, dig_u["nid"], cx + 6, cz - 4, cx + 7, cz - 4)
    S.claim("refused_at_drag.bare_ground", bare.get("accepted") == "False" and bare.get("reason") == "NoTreesInArea"
            and bare.get("msg") not in (None, "none"), "feller over bare ground: %s" % bare)
    S.claim("refused_at_drag.mixed_soil_tile",
            mixed.get("accepted") == "False" and mixed.get("reason") == "CellCannotBeDug"
            and mixed.get("msg") not in (None, "none"), "digger over soil+tile: %s" % mixed)
    S.claim("refused_at_drag.untrained", untrained.get("accepted") == "False", "untrained digger: %s" % untrained)
    st_after_refusal = {k: _state(b, a["nid"]) for k, a in (("fel", fel), ("dig", dig))}
    S.claim("refused_at_drag.nothing_stored",
            all(s.get("activeCmd") == "False" and s.get("remCells") == "0" for s in st_after_refusal.values()),
            "after the refusals: %s" % {k: (s.get("activeCmd"), s.get("remCells")) for k, s in st_after_refusal.items()})

    newly_trained = {}
    for animal, trainable in zip((dig_u, fel_u), trainables):
        outcome = _call(b, "jawa/animal_train", pawn=animal["sid"], trainable=trainable,
                        trainer=staged["handler"]["sid"], complete=True)
        newly_trained[trainable] = ((outcome.get("after") or {}).get("learned"),
                                    _state(b, animal["nid"]).get("gizmo"))
    S.claim("trained_command.unlocked_after_training", all(row == (True, "True") for row in newly_trained.values()),
            "training and button readback (learned, gizmo): %s" % newly_trained)

    # The two valid commands, and the matched colonist jobs started on the same tick.
    _ready(b, fel, dig, mv, mu)
    # The megavole and muffalo graze: fed, they leave the stand's bush and grass to the clearing claim (visit 1: the
    # tall grass was gone after a run, eaten or not).
    READY[:] = [fel, dig, mv, mu]
    fell_ok = _drag(b, fel["nid"], cx - 10, cz + 6, cx - 7, cz + 7)
    dig_ok = _drag(b, dig["nid"], cx + 4, cz, cx + 5, cz)
    S.claim("clear_trees.drag_takes_trees_only", fell_ok.get("accepted") == "True" and fell_ok.get("cells") == "4",
            "feller over 4 oaks + bush, grass, chunk, wall: %s" % fell_ok)
    S.claim("dig_pit.drag_accepted", dig_ok.get("accepted") == "True" and dig_ok.get("cells") == "2"
            and dig_ok.get("targetDepth") == "1",
            "digger over 2 level soil cells at ground, one in the home area (a flat area goes one level down: target 1): %s"
            % dig_ok)
    # Trees take vanilla's chop-wood order (HarvestPlant); CutPlant skips a tree as the wrong type. The colonist's pit
    # is ordered in its own timed section below (_colonist_dig_ticks), never here: a one-cut order given now stands
    # done through the later sections, and that idle time would count as the colonist's digging.
    r = _call(b, "jawa/designate_batch", action="add", designation="HarvestPlant", rect=_rect(*stand2))
    if int(r.get("added") or 0) != 4:
        raise CouldNotAsk("the colonist control's HarvestPlant order on %s placed %s of 4" % (_rect(*stand2),
                                                                                          r.get("added")))
    depth_cap = int(float(_call(b, "jawa/mod_settings_field", typeName=FW_SETTINGS, action="get",
                                field="maxDigDepth").get("value")))
    S.notes["flowworks_maxDigDepth"] = depth_cap

    t0 = None
    done = {"fel": None, "dig": None, "col_cut": None, "col_dig": None}
    gave_up = {}
    left_pen, wood1_at_done, wood2_at_done = False, None, None
    poll = 250
    for i in range(240):  # 60,000 ticks: a hang guard (measured: colonist's 4 oaks 5,500; one animal cut 2,900+)
        tick = _advance(b, poll)
        t0 = t0 if t0 is not None else tick - poll
        el = tick - t0
        sf, sd = _state(b, fel["nid"]), _state(b, dig["nid"])
        if sf.get("pen") == "none":
            left_pen = True
        if done["fel"] is None and sf.get("activeCmd") == "False":
            done["fel"] = el
            gave_up["fel"] = sf.get("giveUp")
            wood1_at_done = _count(b, _rect(cx - 12, cz + 4, cx - 5, cz + 8), "WoodLog")
        if done["dig"] is None and sd.get("activeCmd") == "False":
            done["dig"] = el
            gave_up["dig"] = sd.get("giveUp")
        if done["col_cut"] is None and not _things(b, _rect(*stand2), defname="Plant_TreeOak"):
            done["col_cut"] = el
            wood2_at_done = _count(b, _rect(cx - 12, cz + 9, cx - 5, cz + 12), "WoodLog")
        if all(done[k] is not None for k in ("fel", "dig", "col_cut")):
            break
    S.notes["done_ticks"] = dict(done)
    S.notes["command_end_reason"] = gave_up
    S.notes["wood"] = {"feller_stand1": wood1_at_done, "colonist_stand2": wood2_at_done}
    S.shot("commands_done", cx - 16, cz - 8, cx + 14, cz + 12)

    trees1 = _things(b, _rect(*stand1), defname="Plant_TreeOak")
    S.claim("clear_trees.fells_every_tree", done["fel"] is not None and not trees1,
            "feller finished at %s ticks; oaks left in stand 1: %d" % (done["fel"], len(trees1)))
    kept = {}
    for x, z, _ in keep:
        kept["%d,%d" % (x, z)] = [t.get("def") for t in _things(b, _rect(x, z, x, z))]
    S.claim("clear_trees.leaves_non_trees", all(d in kept["%d,%d" % (x, z)] for x, z, d in keep),
            "bush, grass, chunk, wall after the clearing: %s" % kept)
    S.claim("clear_trees.left_pen", left_pen, "the feller's pen read 'none' during the command: %s" % left_pen)
    S.claim("clear_trees.wood_matches_colonist",
            wood1_at_done is not None and wood2_at_done is not None and wood1_at_done > 0
            and abs(wood1_at_done - wood2_at_done) <= max(2, 0.25 * wood2_at_done),
            "wood on the ground at the end of each cut: feller %s, skill-20 colonist %s" % (wood1_at_done,
                                                                                           wood2_at_done))
    pit = {"%d,%d" % (x, cz): _depth(b, x, cz) for x in (cx + 4, cx + 5)}
    S.claim("dig_pit.flat_ground_goes_one_level", done["dig"] is not None and all(v == 1 for v in pit.values()),
            "pit depths %s after one drag over level ground (one level down, the colonist depth is %d; home-area cell "
            "%d,%d included)" % (pit, depth_cap, cx + 4, cz))
    S.notes["spoil_ordered_pit"] = _count(b, _rect(cx + 2, cz - 2, cx + 7, cz + 2), "RM_Gravel")
    mixed_depth = {"%d,%d" % (x, cz): _depth(b, x, cz) for x in (cx + 11, cx + 12)}
    S.claim("refused_at_drag.mixed_not_dug", all(v == 0 for v in mixed_depth.values()),
            "depths of the refused soil+tile footprint: %s" % mixed_depth)
    sd = _state(b, dig["nid"])
    S.claim("dig_pit.stands_free", sd.get("activeCmd") == "False" and not sd.get("job", "").startswith("RM_"),
            "digger after the pit: job %s activeCmd %s" % (sd.get("job"), sd.get("activeCmd")))

    # T_SPEED_READING (inv_exceptional_at_task), fell half: at most half the colonist's time on the matched job.
    # A command that was given up has no finishing time (its end is not the job done).
    ok_end = ("None", "Completed")
    a_fel = done["fel"] if gave_up.get("fel") in ok_end and not trees1 else None
    sp = {"fell": {"animal": a_fel, "colonist": done["col_cut"], "animal_end": gave_up.get("fel"),
                   "ratio": (a_fel / float(done["col_cut"])) if a_fel and done["col_cut"] else None}}
    S.notes["speed"] = sp
    S.claim("inv_exceptional_at_task.fell_half", sp["fell"]["ratio"] is not None and sp["fell"]["ratio"] <= 0.5,
            "fell ticks animal/colonist: %s" % sp["fell"])

    # The feller goes back to its pen by vanilla's handlers (pen animal, roamMtbDays).
    back = None
    for _ in range(24):  # 6,000 ticks
        _advance(b, 250)
        sf = _state(b, fel["nid"])
        if sf.get("pen") != "none" and _in(*map(int, sf["pos"].split(",")), pen_box):
            back = sf
            break
    S.claim("clear_trees.back_in_pen", left_pen and back is not None,
            "left the pen %s; back in its pen: %s" % (left_pen, back or _state(b, fel["nid"])))

    # Uneven area: flattened to its DEEPEST square, none dug below it (the user's ruling at his walk, 2026-12-11). One
    # square is made two levels deep and its neighbour left at ground; the spoil count is read after the staging so
    # the staging's own spoil is not counted as the animal's.
    _call(b, "jawa/flowworks_excavation_drive", x=cx + 8, z=cz, deepenLevels=2)
    flat_cap_cell = (cx + 10, cz)
    _call(b, "jawa/flowworks_excavation_drive", x=flat_cap_cell[0], z=flat_cap_cell[1], deepenLevels=depth_cap)
    S.notes["spoil_after_staging"] = _count(b, _rect(cx + 2, cz - 3, cx + 10, cz + 4), "RM_Gravel")
    before_mixed = [_depth(b, cx + 8, cz), _depth(b, cx + 9, cz)]
    _ready(b, dig)
    mixed_ok = _drag(b, dig["nid"], cx + 8, cz, cx + 9, cz)
    for _ in range(480):  # 120,000 ticks: a hang guard (measured: one level at ground 2,000 to 3,000)
        _advance(b, 250)
        if _state(b, dig["nid"]).get("activeCmd") == "False":
            break
    after_mixed = [_depth(b, cx + 8, cz), _depth(b, cx + 9, cz)]
    S.notes["mixed_end"] = {k: _state(b, dig["nid"]).get(k) for k in ("activeCmd", "giveUp", "remCells")}
    S.claim("dig_pit.mixed_area_flattens_to_deepest", mixed_ok.get("accepted") == "True"
            and mixed_ok.get("targetDepth") == "2" and mixed_ok.get("cells") == "1" and before_mixed == [2, 0]
            and after_mixed == [2, 2],
            "depths before %s, drag %s, depths after %s (the deep square is not dug below 2)" % (before_mixed, mixed_ok,
                                                                                               after_mixed))
    # A flat area already at the colonist depth is refused whole and stays as it is.
    cap_drag = _drag(b, dig["nid"], flat_cap_cell[0], flat_cap_cell[1], flat_cap_cell[0], flat_cap_cell[1])
    S.claim("dig_pit.flat_at_cap_refused", cap_drag.get("accepted") == "False"
            and _state(b, dig["nid"]).get("activeCmd") == "False" and _depth(b, *flat_cap_cell) == depth_cap,
            "drag over a level square already at the colonist depth %d: %s; depth %d" % (depth_cap, cap_drag,
                                                                                         _depth(b, *flat_cap_cell)))

    # given_up (save and load): the loaded game continues the same clearing with no new drag.
    _ready(b, fel)
    fell2 = _drag(b, fel["nid"], cx - 4, cz + 13, cx - 2, cz + 13)
    _advance(b, 100)
    before = _state(b, fel["nid"])
    S.reload()
    after = _state(b, fel["nid"])
    S.claim("given_up.load_keeps_command", fell2.get("accepted") == "True" and before.get("activeCmd") == "True"
            and after.get("activeCmd") == "True" and after.get("remCells") == before.get("remCells"),
            "drag %s; before load %s/%s, after load %s/%s" % (fell2.get("accepted"), before.get("activeCmd"),
                                                             before.get("remCells"), after.get("activeCmd"),
                                                             after.get("remCells")))
    for _ in range(60):
        _advance(b, 250)
        sf2 = _state(b, fel["nid"])
        if sf2.get("activeCmd") == "False":
            break
    trees2 = _things(b, _rect(cx - 4, cz + 13, cx - 2, cz + 13), defname="Plant_TreeOak")
    S.claim("given_up.loaded_clearing_finishes", sf2.get("activeCmd") == "False" and not trees2,
            "after the load, no new drag: %s; oaks left %d" % ({k: sf2.get(k) for k in ("activeCmd", "giveUp")},
                                                               len(trees2)))

    # given_up (hunger): the hungry digger gives the command up, says why, does not return; a second drag finishes.
    pit2 = [(cx + 6, cz + 2), (cx + 7, cz + 2)]
    _ready(b, dig)
    READY[:] = [fel, mv, mu]  # the hunger window: the digger is not topped up until its give-up is read
    dig2 = _drag(b, dig["nid"], cx + 6, cz + 2, cx + 7, cz + 2)
    _advance(b, 250)
    _call(b, "jawa/pawn_need", pawn=dig["sid"], action="need", need="Food", level=0.0)
    _advance(b, 600)
    sd_h = _state(b, dig["nid"])
    S.notes["hungry_digger"] = sd_h
    S.claim("given_up.hunger_drops", dig2.get("accepted") == "True" and sd_h.get("activeCmd") == "False"
            and sd_h.get("giveUp") == "Hunger" and "look for food" in sd_h.get("inspect", "").lower(),
            "after hunger: activeCmd %s giveUp %s inspect %s" % (sd_h.get("activeCmd"), sd_h.get("giveUp"),
                                                                sd_h.get("inspect")))
    _ready(b, dig)
    rest = [c for c in pit2 if _depth(b, *c) < 1]
    READY[:] = [fel, dig, mv, mu]
    _advance(b, 1500)
    sd_nr = _state(b, dig["nid"])
    S.claim("given_up.no_return", sd_nr.get("activeCmd") == "False" and all(_depth(b, *c) < 1 for c in rest),
            "fed, no new drag, 1,500 ticks: activeCmd %s, depths %s" % (sd_nr.get("activeCmd"),
                                                                       [_depth(b, *c) for c in pit2]))
    if not rest:
        S.unmeasured("given_up.second_drag_finishes", "the digger finished the pit before hunger reached it")
    else:
        xs, zs = [c[0] for c in rest], [c[1] for c in rest]
        again = _drag(b, dig["nid"], min(xs), min(zs), max(xs), max(zs))
        for _ in range(480):  # 120,000 ticks: a hang guard
            _advance(b, 250)
            if _state(b, dig["nid"]).get("activeCmd") == "False":
                break
        d2 = [_depth(b, *c) for c in pit2]
        S.claim("given_up.second_drag_finishes", again.get("accepted") == "True" and all(d >= 1 for d in d2),
                "second drag %s; depths %s" % (again.get("accepted"), d2))

    # T_SPEED_READING, dig half: the skill-20 colonist with a shovel digs its 2-cell pit one level, as the animal's drag over level ground does, timed
    # from this section's own start (_colonist_dig_ticks); the animal's pit time is its own command's duration.
    col_cells = [(cx + 11, cz + 10), (cx + 12, cz + 10)]
    a_dig = done["dig"] if gave_up.get("dig") in ok_end and all(v >= 1 for v in pit.values()) else None
    done["col_dig"], col_depths = _colonist_dig_ticks(b, col_cells, _rect(cx + 11, cz + 10, cx + 12, cz + 10),
                                                      1)
    S.notes["spoil_colonist_pit"] = _count(b, _rect(cx + 9, cz + 8, cx + 14, cz + 12), "RM_Gravel")
    sp["dig"] = {"animal": a_dig, "animal_end": gave_up.get("dig"), "colonist": done["col_dig"],
                 "colonist_depths": col_depths,
                 "ratio": (a_dig / float(done["col_dig"])) if a_dig and done["col_dig"] else None}
    if done["col_dig"] is None:
        S.unmeasured("inv_exceptional_at_task.dig_half", "the skill-20 colonist did not finish its 2-cell pit inside "
                     "the 120,000-tick guard: %s" % sp["dig"])
    else:
        S.claim("inv_exceptional_at_task.dig_half", sp["dig"]["ratio"] is not None and sp["dig"]["ratio"] <= 0.5,
                "dig ticks animal/colonist: %s" % sp["dig"])

    # dig_pit spoil: the animal's cut goes through FlowWorks' own RM_DigDiscovery.OnCut, the call a colonist's cut makes.
    # Soil leaves no spoil, rubble leaves one gravel for each cut at a new depth; the second pit lies on gravel ground
    # (staged above), so its cuts must leave gravel; the soil pits are read together with it.
    animal_cells = [(cx + 4, cz), (cx + 5, cz), (cx + 8, cz), (cx + 9, cz)] + pit2
    S.notes["animal_cuts_depths"] = [_depth(b, *c) for c in animal_cells]
    spoil = _count(b, _rect(cx + 2, cz - 3, cx + 10, cz + 4), "RM_Gravel")
    spoil_staged = S.notes.get("spoil_after_staging") or 0
    S.claim("dig_pit.spoil", spoil > spoil_staged, "RM_Gravel beside the animal's pits after every cut: %d, %d of it there before "
            "the animal's cuts (depths %s; colonist pit's %s)" % (spoil, spoil_staged, S.notes["animal_cuts_depths"], S.notes.get("spoil_colonist_pit")))

    # Last, so that every reading above keeps the timing it was measured at (run 21 of the sitting of 2026-12-10: with
    # these sections before the colonist's pit, the colonist started a night later and missed the 120,000-tick guard).
    _handler_pauses(S, staged)
    _own_square_pit(S, staged)

    bad = _log_new(b, mark)
    S.claim("T_LOG_CLEAN.command_yard", not bad, "new errors: %s" % bad[:5])
    S.shot("end", cx - 16, cz - 8, cx + 14, cz + 14)


def _handler_pauses(S, staged):
    """given_up, the handler's pauses (in-game visit 2: 2 of 10 runs gave a dig up as OtherJob; caught by the job log in
    the sitting of 2026-12-10). Vanilla's ForceWait (a handler's rope, training or tending) starts Wait on the animal and
    suspends its job in hand into the job queue. A pause is not another job that takes the animal: neither claim holds a
    hunger, a sleep or a danger, and each command must reach its target (one level down on level ground) with no give-up.

    Force used: the training is ordered through the game's own Train giver (jawa/order level=giver), and the rope is the
    handler's own; the range runner checks the animal's job each tick. The scene waits for the rope: a staged
    rope would step past the handler's choice, which is what collides with the command."""
    b, cx, cz, dig, handler = S.bridge, staged["cx"], staged["cz"], staged["dig"], staged["handler"]
    READY[:] = [staged["fel"], dig, staged["mv"], staged["mu"]]
    # The handler has worked through the whole scene with no bed and no meal: fed and rested, it ropes and trains.
    for need in ("Food", "Rest"):
        try:
            _call(b, "jawa/pawn_need", pawn=handler["sid"], action="need", need=need, level=1.0)
        except CouldNotAsk:
            pass

    def finish(step_ticks):
        """Advance until the digger's command ends: at most 120,000 ticks, the scene's hang guard (measured: one cell to
        depth 4 in 9,600 ticks). -> the last state, and whether a Wait was read while the command was active."""
        sd, paused, done = {}, False, 0
        if step_ticks < 250 and hasattr(b, 'wait_pawn'):
            sd, done = b.wait_pawn(dig, 'pause_or_end', 4000)
            paused = sd.get('job') == 'Wait' and sd.get('activeCmd') == 'True'
            if sd.get('activeCmd') == 'False':
                return sd, paused
            step_ticks = 250
        while done < 120000:
            # 20-tick reads until the pause is over (a forced Wait lasts about 45 to 270 ticks), then the scene's 250.
            step = step_ticks if (done < 4000 and step_ticks < 250) or sd.get("job") == "Wait" else 250
            _advance(b, step)
            done += step
            sd = _state(b, dig["nid"])
            if sd.get("job") == "Wait" and sd.get("activeCmd") == "True":
                paused = True
            if sd.get("activeCmd") == "False":
                break
        return sd, paused

    # The pause BEFORE the command: the handler ropes the loose digger, the roper's forced Wait suspends its FollowRoper
    # into the queue, and the command is dragged during that Wait. No training is wanted yet, so the only forced Wait on
    # the digger is the roper's. A digger that stands in the pen is not roped: one pit outside brings it out first.
    if _state(b, dig["nid"]).get("pen") != "none":
        _ready(b, dig)
        _drag(b, dig["nid"], cx + 13, cz - 6, cx + 13, cz - 6)
        finish(250)
    cell = (cx + 11, cz - 6)
    _ready(b, dig)
    waited, sd, asked = None, {}, None
    # 6,000 ticks for the handler's own rope (measured: 270 to 2,300 ticks after the digger's job; run 43 of the sitting
    # of 2026-12-10: none in 6,000 at the scene's end). Then the player's prioritized order on the game's own rope giver
    # (TakeToPen), as for the training below, and 3,000 ticks more: the roper's forced Wait is the same either way.
    if hasattr(b, 'wait_pawn'):
        sd, _ = b.wait_pawn(dig, 'rope', 6000)
        if sd.get('job') != 'Wait' or sd.get('activeCmd') != 'False':
            try:
                asked = _call(b, 'jawa/order', actor=handler['sid'], level='giver', giver='TakeToPen', target=dig['sid'])
            except CouldNotAsk as e:
                asked = {'given': False, 'reason': str(e)[:200]}
            sd, _ = b.wait_pawn(dig, 'rope', 3000)
        if sd.get('job') == 'Wait' and sd.get('activeCmd') == 'False':
            waited = sd
    else:
        for i in range(1800):
            sd = _state(b, dig["nid"])
            if sd.get("job") == "Wait" and sd.get("activeCmd") == "False":
                waited = sd
                break
            if i == 1200:
                try:
                    asked = _call(b, "jawa/order", actor=handler["sid"], level="giver", giver="TakeToPen", target=dig["sid"])
                except CouldNotAsk as e:
                    asked = {"given": False, "reason": str(e)[:200]}
            _advance(b, 5)
    how = "the handler's own rope" if asked is None else "a prioritized rope order (given %s: %s)" % (
        asked.get("given"), asked.get("reason"))
    if waited is None:
        S.unmeasured("given_up.rope_wait_keeps_command", "no forced Wait on the loose digger in 9,000 ticks, %s: job %s "
                     "pen %s" % (how, sd.get("job"), sd.get("pen")))
    else:
        depth_before = _depth(b, *cell)
        rdrag = _drag(b, dig["nid"], cell[0], cell[1], cell[0], cell[1])
        sd, _ = finish(250)
        evidence = "dragged during the roper's forced Wait (%s; pen %s): square at depth %d before; drag %s (target %s); end " \
                   "activeCmd %s giveUp %s depth %d, target %d" % (how, waited.get("pen"), depth_before, rdrag.get("accepted"),
                                                                   rdrag.get("targetDepth"), sd.get("activeCmd"),
                                                                   sd.get("giveUp"), _depth(b, *cell), depth_before + 1)
        S.notes["rope_wait"] = evidence
        # The rule: a lone level square goes one level down from where it stands. The loose digger may have dug this
        # square on its own in the long wait for the rope (run 1 of the visit of 2026-12-11 read depth 2), so the
        # target is read from the square's depth before the drag, not taken as 1.
        S.claim("given_up.rope_wait_keeps_command", rdrag.get("accepted") == "True" and sd.get("activeCmd") == "False"
                and sd.get("giveUp") == "None" and rdrag.get("targetDepth") == str(depth_before + 1)
                and _depth(b, *cell) == depth_before + 1, evidence)

    # The pause DURING the command: a training interaction forces a Wait on the digging animal.
    # Four squares in a row: one square is done before the handler walks up to train, so no Wait falls inside the command
    # (UNMEASURED in runs 1 and 2 of the visit of 2026-12-11); a row of four takes four times as long.
    cells = [(cx + 5 + i, cz - 8) for i in range(4)]
    depths_before = [_depth(b, *c) for c in cells]
    _ready(b, dig)
    tdrag = _drag(b, dig["nid"], cells[0][0], cells[0][1], cells[-1][0], cells[-1][1])
    _advance(b, 100)
    _call(b, "jawa/animal_train_wanted", pawn=dig["sid"], trainable="Release", wanted=True)
    hx, hz = [int(v) for v in _state(b, handler["nid"])["pos"].split(",")]
    _call(b, "jawa/spawn_batch", ops="Kibble:%d,%d,75" % (hx + 1, hz))
    order = _call(b, "jawa/order", actor=handler["sid"], level="giver", giver="Train", target=dig["sid"])
    sd, paused = finish(20)
    _call(b, "jawa/animal_train_wanted", pawn=dig["sid"], trainable="Release", wanted=False)
    depths_after = [_depth(b, *c) for c in cells]
    evidence = "drag %s (target %s); Train order given %s (%s); a Wait read on the digger mid-command: %s; end activeCmd %s " \
               "giveUp %s depths %s -> %s" % (tdrag.get("accepted"), tdrag.get("targetDepth"), order.get("given"),
                                             order.get("reason"), paused, sd.get("activeCmd"), sd.get("giveUp"),
                                             depths_before, depths_after)
    S.notes["training_pause"] = evidence
    # A command that the pause dropped ends inside the Wait: its drop is the FAIL reading, read before "no pause seen".
    dropped = sd.get("activeCmd") == "False" and sd.get("giveUp") != "None"
    if tdrag.get("accepted") != "True" or str(order.get("given")).lower() != "true" or not (paused or dropped):
        S.unmeasured("given_up.training_pause_keeps_command", "no training pause fell in the command: " + evidence)
    else:
        S.claim("given_up.training_pause_keeps_command", sd.get("activeCmd") == "False" and sd.get("giveUp") == "None"
                and depths_after == [d + 1 for d in depths_before], evidence)


def _own_square_pit(S, staged):
    """dig_pit, the square under the animal (caught in the sitting of 2026-12-10, run 11: the digger stood on the square
    of a one-square order, dug it to depth 6 and stayed in a pit deeper than it climbs; every later command read
    AreaUnreachable). The order is dragged over the square the digger stands on, read on the same paused tick. The
    working reading: the pit reaches its target (one level, from level ground) and the digger stands beside it on ground it can leave. The
    failing reading: the digger's square is the pit's square."""
    b, dig = S.bridge, staged["dig"]
    READY[:] = [staged["fel"], dig, staged["mv"], staged["mu"]]
    _ready(b, dig)
    cell = tuple(int(v) for v in _state(b, dig["nid"])["pos"].split(","))
    odrag = _drag(b, dig["nid"], cell[0], cell[1], cell[0], cell[1])
    if odrag.get("accepted") != "True":
        S.unmeasured("dig_pit.stands_beside_its_pit", "the order over the digger's own square %s was refused: %s"
                     % (cell, odrag.get("reason")))
        return
    sd = {}
    for _ in range(480):  # 120,000 ticks: the scene's hang guard (measured: one square to depth 4 in 9,600 ticks)
        _advance(b, 250)
        sd = _state(b, dig["nid"])
        if sd.get("activeCmd") == "False":
            break
    pos = tuple(int(v) for v in sd["pos"].split(","))
    under = _depth(b, *pos)
    evidence = "order over the digger's own square %s: end activeCmd %s giveUp %s; pit depth %d, target %d; the digger stands " \
               "on %s at depth %d" % (cell, sd.get("activeCmd"), sd.get("giveUp"), _depth(b, *cell), 1, pos, under)
    S.notes["own_square_pit"] = evidence
    S.claim("dig_pit.stands_beside_its_pit", sd.get("activeCmd") == "False" and sd.get("giveUp") == "None"
            and _depth(b, *cell) == 1 and pos != cell and under < 1, evidence)


# --------------------------------------------------------------------------------------------------- sc_left_to_nature

def sc_left_to_nature(S, plant=None):
    """Scene sc_left_to_nature: digger_nature, feller_nature, pen_holds (and their inv_* bars); reading
    T_RATE_READING."""
    _calm(S)
    _hold_home_colonists(S)
    mark = _log_mark(S.bridge)
    _settings_reset(S.bridge, plant)
    _read_left_to_nature(S, _stage_left_to_nature(S), mark)


def _stage_left_to_nature(S, bay=None):
    b = S.bridge
    cx, cz, site_rect = _yard(S, bay, 20)
    if bay is None:
        S.notes["site"] = _clear_site(b, cx - 20, cz - 20, cx + 20, cz + 20)
    _call(b, "jawa/set_terrain_batch", ops="Soil:%s" % _rect(cx - 18, cz - 18, cx + 18, cz + 18))
    home = (cx - 8, cz - 4, cx - 1, cz + 4)
    _call(b, "jawa/paint_area", area="home", ops=_rect(*home), value=True)

    # Rock in and out of the home area; a pit with spoil beside it and one with none.
    _call(b, "jawa/spawn_batch", ops="Granite:%d,%d;Granite:%d,%d;Granite:%d,%d" % (
        cx + 4, cz - 2, cx + 4, cz - 1, cx - 4, cz + 2))
    _call(b, "jawa/spawn_batch", ops="RM_Gravel:%d,%d,5" % (cx + 2, cz + 3))
    pit_spoil, pit_bare = (cx + 2, cz + 2), (cx - 14, cz - 14)
    for pc in (pit_spoil, pit_bare):
        _call(b, "jawa/flowworks_excavation_drive", x=pc[0], z=pc[1], deepenLevels=3)
    d0 = {"spoil": _depth(b, *pit_spoil), "bare": _depth(b, *pit_bare)}
    gravel0 = _count(b, _rect(cx + 1, cz + 1, cx + 3, cz + 4), "RM_Gravel")

    # Trees of two kinds near the loose feller, sand beside them, a fourth kind it cannot reach (walled in).
    _trees(b, [("Plant_TreeOak", x, cz + 6) for x in range(cx - 12, cx - 8)]
           + [("Plant_TreeMaple", x, cz + 8) for x in range(cx - 12, cx - 8)]
           + [("Plant_TreeOak", x, cz + 3) for x in range(cx - 8, cx - 5)]
           + [("Plant_TreeWillow", cx - 16, cz + 16)])
    sand = (cx - 12, cz + 10, cx - 9, cz + 10)
    _call(b, "jawa/set_terrain_batch", ops="Sand:%s" % _rect(*sand))
    box = ["Wall:%d,%d" % (x, z) for x in range(cx - 17, cx - 14) for z in range(cz + 15, cz + 18)
           if (x, z) != (cx - 16, cz + 16)]
    _call(b, "jawa/build_batch", ops=";".join(box), stuff="BlocksGranite", faction="player")

    # The wild-ground pen (fenced soil with pines): a penned feller and a penned digger.
    wild = (cx + 9, cz - 13, cx + 13, cz - 9)
    _trees(b, [("Plant_TreeTeak", x, cz - 11) for x in range(cx + 10, cx + 13)])
    fence = ["Fence:%d,%d" % (x, z) for x in range(cx + 8, cx + 15) for z in (cz - 14, cz - 8)]
    fence += ["Fence:%d,%d" % (x, z) for x in (cx + 8, cx + 14) for z in range(cz - 13, cz - 8)]
    _call(b, "jawa/build_batch", ops=";".join(fence), stuff="WoodLog", faction="player")
    _call(b, "jawa/build_batch", ops="PenMarker:%d,%d" % (cx + 11, cz - 13), faction="player")

    # The tiled, treeless pen (stone tiles inside built walls), with soil and trees just outside its walls.
    tiled = (cx + 9, cz + 9, cx + 13, cz + 13)
    walls = ["Wall:%d,%d" % (x, z) for x in range(cx + 8, cx + 15) for z in (cz + 8, cz + 14)]
    walls += ["Wall:%d,%d" % (x, z) for x in (cx + 8, cx + 14) for z in range(cz + 9, cz + 14)]
    _call(b, "jawa/build_batch", ops=";".join(walls), stuff="BlocksGranite", faction="player")
    _call(b, "jawa/set_terrain_batch", ops="TileGranite:%s" % _rect(*tiled))
    _call(b, "jawa/build_batch", ops="PenMarker:%d,%d" % (cx + 11, cz + 11), faction="player")
    _trees(b, [("Plant_TreeOak", x, cz + 16) for x in range(cx + 9, cx + 12)])

    # The yard: a wall ring with no pen marker. The loose animals are not penned (no pen reach applies), but they stay
    # in reach of the staged rock, spoil pit and trees; on an open map they roamed it whole and the staged targets were
    # never in reach of an act (visit 1, first run).
    if bay is None:
        ring = ["Wall:%d,%d" % (x, z) for x in range(cx - 19, cx + 20) for z in (cz - 19, cz + 19)]
        ring += ["Wall:%d,%d" % (x, z) for x in (cx - 19, cx + 19) for z in range(cz - 18, cz + 19)]
        _call(b, "jawa/build_batch", ops=";".join(ring), stuff="BlocksGranite", faction="player")
    _home_after_builds(b, _rect(cx - 20, cz - 20, cx + 20, cz + 20), _rect(*home))
    ld = _spawn(b, "RM_UtilityDigger", cx + 2, cz)
    lf = _spawn(b, "RM_UtilityFeller", cx - 10, cz + 4)
    pd = _spawn(b, "RM_UtilityDigger", cx + 10, cz + 11)
    pf = _spawn(b, "RM_UtilityFeller", cx + 12, cz + 11)
    wd = _spawn(b, "RM_UtilityDigger", cx + 10, cz - 10)
    wf = _spawn(b, "RM_UtilityFeller", cx + 12, cz - 10)
    cast = dict(loose_digger=ld, loose_feller=lf, tiled_digger=pd, tiled_feller=pf, wild_digger=wd, wild_feller=wf)
    if bay is not None:
        _ready(b, *cast.values())
    S.notes["cast"] = {k: (v["sid"], v["name"]) for k, v in cast.items()}
    return dict(cx=cx, cz=cz, home=home, pit_spoil=pit_spoil, pit_bare=pit_bare, d0=d0, gravel0=gravel0, sand=sand, wild=wild, cast=cast, ld=ld, lf=lf)


def _read_left_to_nature(S, staged, mark):
    b = S.bridge
    cx, cz, home, pit_spoil = staged["cx"], staged["cz"], staged["home"], staged["pit_spoil"]
    pit_bare, d0, gravel0, sand = staged["pit_bare"], staged["d0"], staged["gravel0"], staged["sand"]
    wild, cast, ld, lf = staged["wild"], staged["cast"], staged["ld"], staged["lf"]

    if any(_state(b, p["nid"]).get("natureActs") != "0" for p in cast.values()):
        raise CouldNotAsk("site: a saved nature specimen acted before the observation window")
    _advance(b, 1)
    pens = {k: _state(b, cast[k]["nid"]).get("pen") for k in ("tiled_digger", "tiled_feller", "wild_digger",
                                                               "wild_feller")}
    if any(v == "none" for v in pens.values()):
        raise CouldNotAsk("site: a penned animal is not in its pen at the start: %s" % pens)
    S.notes["pens"] = pens
    S.shot("staged", cx - 18, cz - 16, cx + 16, cz + 18)

    S.held.append("colonists' food and rest and every cast animal's food and thirst topped up each 5,000 ticks "
                  "(long clock advance; this scene is not about needs)")
    # Every cast animal is fed: the walled yard and the pens hold no grass, and the loose pair starved to death in a
    # six-day advance (visit 1).
    penned_sids = [v["sid"] for v in cast.values()]

    site = (cx - 20, cz - 20, cx + 20, cz + 20)

    def bay_signs():
        return [(x, z, text) for x, z, text in _signs(b) if _in(x, z, site)]

    def seen(sg):
        lab_d, lab_f = " by " + str(ld["name"]), " by " + str(lf["name"])
        felled = [(x, z) for x, z, text in sg if text.startswith("Tree felled") and text.endswith(lab_f)]
        return {"fell_home": any(_in(x, z, home) for x, z in felled),
                "fell_outside": any(not _in(x, z, home) for x, z in felled),
                "pit": any(t.startswith("Pit dug") and t.endswith(lab_d) for _x, _z, t in sg),
                "mine": any(t.startswith("Rock mined") and t.endswith(lab_d) for _x, _z, t in sg),
                "refill": any((x, z) == pit_spoil and t.startswith("Pit refilled") for x, z, t in sg),
                "sapling": any(t.startswith("Sapling planted") and t.endswith(lab_f) for _x, _z, t in sg)}

    # Two game days at least (the rate reading's window), then on until each staged act has been seen, at most six
    # days (360,000 ticks: a guard; acts are drawn at random among the kinds in reach).
    total = 0
    while True:
        _protect_colony(b, penned_sids)
        _advance(b, 5000)
        total += 5000
        if total >= 120000 and (all(seen(bay_signs()).values()) or total >= 360000):
            break
    S.notes["advanced_ticks"] = total
    st = {k: _state(b, v["nid"]) for k, v in cast.items()}
    signs = bay_signs()
    acts_seen = seen(signs)
    S.notes["acts_seen"] = acts_seen
    S.claim("feller_nature.fells_in_and_out_of_home", acts_seen["fell_home"] and acts_seen["fell_outside"],
            "loose feller trace inside home: %s, outside home: %s" %
            (acts_seen["fell_home"], acts_seen["fell_outside"]))
    S.notes["states"] = {k: {f: s.get(f) for f in ("pos", "pen", "natureActs", "natureTicks", "felledMem", "inspect")}
                         for k, s in st.items()}
    S.notes["signs"] = signs
    S.shot("after_two_days", cx - 18, cz - 16, cx + 16, cz + 18)

    def by(key):
        lab = str(cast[key]["name"] or "")
        return [(x, z, t) for x, z, t in signs if t.endswith(" by " + lab)]

    acts_ld, acts_lf = int(st["loose_digger"].get("natureActs", 0)), int(st["loose_feller"].get("natureActs", 0))
    S.claim("digger_nature.acts", acts_ld >= 1, "loose digger acts %d" % acts_ld)
    S.claim("feller_nature.acts", acts_lf >= 1, "loose feller acts %d" % acts_lf)
    pits_all = [(x, z) for x, z, t in by("loose_digger") if t.startswith("Pit dug")]
    pits_in_home = [(x, z) for x, z in pits_all if _in(x, z, home)]
    S.claim("inv_digger_own_digging.pits_outside_home", bool(pits_all) and not pits_in_home,
            "loose digger's pits inside the home area: %s; its signs %s" % (pits_in_home, by("loose_digger")))
    d1 = {"spoil": _depth(b, *pit_spoil), "bare": _depth(b, *pit_bare)}
    gravel1 = _count(b, _rect(cx + 1, cz + 1, cx + 3, cz + 4), "RM_Gravel")
    S.notes["pits"] = {"depth_before": d0, "depth_after": d1, "gravel_before": gravel0, "gravel_after": gravel1}
    refilled = [s for s in signs if tuple(s[:2]) == tuple(pit_spoil) and s[2].startswith("Pit refilled")]
    S.claim("inv_digger_backfills.raise_with_spoil", bool(refilled) and d1["spoil"] < d0["spoil"] and gravel1 < gravel0,
            "pit with spoil: depth %d->%d, gravel %d->%d, refill sign %s" % (d0["spoil"], d1["spoil"], gravel0,
                                                                            gravel1, refilled))
    S.claim("inv_digger_backfills.bare_never_raised", d1["bare"] >= d0["bare"],
            "pit with no spoil near it: depth %d->%d" % (d0["bare"], d1["bare"]))
    rock = [s for s in by("loose_digger") if s[2].startswith("Rock mined")]
    S.claim("digger_nature.mines_rock", bool(rock), "rock mined by the loose digger: %s" % rock)

    # Saplings: only of the kinds the feller felled, only where they grow (never on sand), never the unreached kind.
    felled = set(filter(None, (st["loose_feller"].get("felledMem") or "").split(";")))
    def plants_at(x, z):
        # A chopped stump shares the Plant group; only living plants count as what grows there.
        return [th.get("def") for th in _things(b, _rect(x, z, x, z), group="Plant") if th.get("def") != "ChoppedStump"]

    sap = []
    for x, z, t in by("loose_feller"):
        if t.startswith("Sapling planted"):
            here = plants_at(x, z)
            sap.append({"cell": [x, z], "plants": here, "on_sand": _in(x, z, sand)})
    wrong = [s for s in sap if s["on_sand"] or not s["plants"] or not all(p in felled for p in s["plants"])
             or "Plant_TreeWillow" in s["plants"]]
    S.claim("inv_feller_replants.kinds_and_soil", bool(sap) and not wrong and "Plant_TreeWillow" not in felled,
            "felled kinds %s; saplings %s; wrong %s" % (sorted(felled), sap, wrong))
    wf_sap = [(x, z, plants_at(x, z)) for x, z, t in by("wild_feller") if t.startswith("Sapling planted")]
    S.claim("inv_feller_replants.wild_pen_third_kind_only",
            all(p and set(p) <= {"Plant_TreeTeak"} for _x, _z, p in wf_sap),
            "wild-pen feller's saplings: %s" % wf_sap)

    # pen_holds: tiled/treeless pens change nothing; wild-ground pens change only inside their fence.
    tiled_acts = {k: int(st[k].get("natureActs", 0)) for k in ("tiled_digger", "tiled_feller")}
    S.claim("pen_holds.tiled_change_nothing", all(v == 0 for v in tiled_acts.values()) and not by("tiled_digger")
            and not by("tiled_feller"), "tiled pen acts %s signs %s" % (tiled_acts, by("tiled_digger") + by("tiled_feller")))
    outside = [(k, s) for k in ("wild_digger", "wild_feller") for s in by(k) if not _in(s[0], s[1], wild)]
    S.claim("pen_holds.wild_only_inside", not outside,
            "wild-pen signs outside the fence: %s; all wild-pen signs %s" % (outside, by("wild_digger") + by("wild_feller")))
    S.notes["wild_pen_acts"] = {k: int(st[k].get("natureActs", 0)) for k in ("wild_digger", "wild_feller")}
    for role in ("digger", "feller"):
        inspect = st["loose_" + role].get("inspect")
        S.claim(role + "_nature.names_last_act", inspect not in (None, "", "none"),
                "inspect line names the last own act: %s" % inspect)

    # T_RATE_READING: under a tenth of its time on its own work.
    shares = {role: int(st["loose_" + role]["natureTicks"]) / float(total) for role in ("digger", "feller")}
    S.notes["rate_window_ticks"] = total
    S.notes["time_shares"] = shares
    for role, share in shares.items():
        S.claim("T_RATE_READING." + role + "_share", share < 0.10, "%s work share: %s" % (role, share))

    # Control: each nature switched off -> that species changes nothing more.
    before = {k: int(_state(b, cast[k]["nid"]).get("natureActs", 0)) for k in ("loose_digger", "loose_feller")}
    try:
        _static(b, "ProofSettings", "diggerNatureEnabled=false,fellerNatureEnabled=false")
        for _ in range(6):
            _protect_colony(b, penned_sids)
            _advance(b, 5000)
        after = {k: int(_state(b, cast[k]["nid"]).get("natureActs", 0)) for k in ("loose_digger", "loose_feller")}
    finally:
        _static(b, "ProofSettings", "reset")
    for role in ("digger", "feller"):
        key = "loose_" + role
        S.claim("settings." + role + "_nature_off", after[key] == before[key],
                "acts with %s nature off: %s -> %s" % (role, before[key], after[key]))

    bad = _log_new(b, mark)
    S.claim("T_LOG_CLEAN.left_to_nature", not bad, "new errors: %s" % bad[:5])


# ----------------------------------------------------------------------------------------------------- sc_whole_season

def sc_whole_season(S, plant=None):
    """Scene sc_whole_season: whole_utility (commands in both orders around a save and load, the penned feller out
    and back for each clearing, both natures on both sides of the load); reading T_LOG_CLEAN."""
    _calm(S)
    _hold_home_colonists(S)
    mark = _log_mark(S.bridge)
    _settings_reset(S.bridge, plant)
    _read_whole_season(S, _stage_whole_season(S), mark)


def _stage_whole_season(S, bay=None):
    b = S.bridge
    cx, cz, site_rect = _yard(S, bay, 18)
    if bay is None:
        S.notes["site"] = _clear_site(b, cx - 18, cz - 18, cx + 18, cz + 18)
    _call(b, "jawa/set_terrain_batch", ops="Soil:%s" % _rect(cx - 16, cz - 16, cx + 16, cz + 16))
    _trees(b, [("Plant_TreeOak", x, z) for x in range(cx - 8, cx - 5) for z in (cz + 7, cz + 10)]
           + [("Plant_TreeMaple", x, cz - 12) for x in range(cx - 14, cx - 10)])
    _call(b, "jawa/spawn_batch", ops="Granite:%d,%d;Granite:%d,%d" % (cx + 12, cz - 12, cx + 12, cz - 11))
    # The pen holds open soil enough for both natures: after its commands the digger is roped into this pen too, and
    # a small pen the feller had filled with saplings left it no ground to dig (visit 1: 0 digger acts in 240,000 ticks).
    fence = ["Fence:%d,%d" % (x, z) for x in range(cx - 12, cx - 2) for z in (cz - 4, cz + 4)]
    fence += ["Fence:%d,%d" % (x, z) for x in (cx - 12, cx - 3) for z in range(cz - 3, cz + 4)]
    fence += ["FenceGate:%d,%d" % (cx - 6, cz + 4)]
    _call(b, "jawa/build_batch", ops=";".join(fence), stuff="WoodLog", faction="player")
    _call(b, "jawa/build_batch", ops="PenMarker:%d,%d" % (cx - 6, cz), faction="player")
    pen_box = (cx - 11, cz - 3, cx - 4, cz + 3)

    _home_after_builds(b, _rect(cx - 18, cz - 18, cx + 18, cz + 18))
    d = _spawn(b, "RM_UtilityDigger", cx + 2, cz)
    f = _spawn(b, "RM_UtilityFeller", cx - 7, cz)
    for a, tr in ((d, "RM_Train_DigPit"), (f, "RM_Train_ClearTrees")):
        _call(b, "jawa/animal_train", pawn=a["sid"], trainable="Obedience", complete=True)
        _call(b, "jawa/animal_train", pawn=a["sid"], trainable=tr, complete=True)
    handler = _capable_colonist(b, cx - 5, cz + 5, "Animals")
    S.notes["handler"] = handler["sid"]
    _call(b, "jawa/set_work_priority", pawnId=handler["sid"], workType="Handling", priority=1)
    return dict(cx=cx, cz=cz, d=d, f=f, pen_box=pen_box)


def _read_whole_season(S, staged, mark):
    b = S.bridge
    cx, cz, d, f = staged["cx"], staged["cz"], staged["d"], staged["f"]
    pen_box = staged["pen_box"]

    _advance(b, 1)
    if _state(b, f["nid"]).get("pen") == "none":
        raise CouldNotAsk("site: the feller is not in its pen at the start")
    S.held.append("colonists' food and rest topped up each 5,000 ticks (long clock advance; not about needs)")

    def run_until_free(label, guard=30000):
        out, left = None, False
        for _ in range(guard // 500):
            _advance(b, 500)
            sd, sf = _state(b, d["nid"]), _state(b, f["nid"])
            left = left or sf.get("pen") == "none"
            if sd.get("activeCmd") == "False" and sf.get("activeCmd") == "False":
                out = (sd, sf)
                break
        S.notes[label] = {"done": out is not None, "feller_left_pen": left}
        return out, left

    def back_in_pen(label):
        for _ in range(30):
            _protect_colony(b)
            _advance(b, 500)
            sf = _state(b, f["nid"])
            if sf.get("pen") != "none" and _in(*map(int, sf["pos"].split(",")), pen_box):
                return True
        return False

    def nature_once(label):
        start = {k: int(_state(b, a["nid"]).get("natureActs", 0)) for k, a in (("d", d), ("f", f))}
        now = dict(start)
        for _ in range(24):  # 120,000 ticks guard: each nature acts at least once in two days (T_RATE_READING)
            _protect_colony(b)
            _advance(b, 5000)
            now = {k: int(_state(b, a["nid"]).get("natureActs", 0)) for k, a in (("d", d), ("f", f))}
            if all(now[k] > start[k] for k in start):
                break
        S.notes[label] = {"before": start, "after": now}
        return all(now[k] > start[k] for k in start)

    # A flat area at ground goes one level down per order (the user's ruling at his walk, 2026-12-11).
    cap = 1

    def plot_finished(order, tree_z, pit_z):
        oaks = _count(b, _rect(cx - 8, tree_z, cx - 6, tree_z), "Plant_TreeOak")
        depths = [_depth(b, x, pit_z) for x in (cx + 4, cx + 5)]
        end = [state.get("giveUp") for state in order] if order is not None else []
        return oaks == 0 and depths == [cap, cap] and end == ["None", "None"], (oaks, depths, end)

    # Order 1: clearing, then pit.
    _ready(b, d, f)
    READY[:] = [d, f]
    r1 = _drag(b, f["nid"], cx - 8, cz + 7, cx - 6, cz + 7)
    r2 = _drag(b, d["nid"], cx + 4, cz + 2, cx + 5, cz + 2)
    o1, left1 = run_until_free("order1")
    completed, plot = plot_finished(o1, cz + 7, cz + 2)
    S.claim("whole_utility.order1_finishes", r1.get("accepted") == "True" and r2.get("accepted") == "True"
            and completed, "drags %s/%s; trees, depths and end reasons %s" % (r1.get("accepted"), r2.get("accepted"), plot))
    S.claim("whole_utility.order1_pen_out_and_back", left1 and back_in_pen("order1_back"),
            "feller left the pen %s and came back %s" % (left1, S.notes.get("order1_back", "read")))
    S.claim("whole_utility.natures_before_load", nature_once("nature_before"), "%s" % S.notes.get("nature_before"))

    # Order 2 (reversed): pit first with a save and load in the middle, then the clearing.
    r3 = _drag(b, d["nid"], cx + 4, cz + 6, cx + 5, cz + 6)
    _advance(b, 250)
    mid = _state(b, d["nid"])
    S.reload()
    mid2 = _state(b, d["nid"])
    S.claim("whole_utility.load_keeps_pit", r3.get("accepted") == "True" and mid.get("activeCmd") == "True"
            and mid2.get("activeCmd") == "True" and mid2.get("remCells") == mid.get("remCells"),
            "before load %s/%s after %s/%s" % (mid.get("activeCmd"), mid.get("remCells"), mid2.get("activeCmd"),
                                               mid2.get("remCells")))
    r4 = _drag(b, f["nid"], cx - 8, cz + 10, cx - 6, cz + 10)
    o2, left2 = run_until_free("order2")
    completed, plot = plot_finished(o2, cz + 10, cz + 6)
    S.claim("whole_utility.order2_finishes", r3.get("accepted") == "True" and r4.get("accepted") == "True" and completed,
            "clearing drag %s; trees, depths and end reasons %s" % (r4.get("accepted"), plot))
    S.claim("whole_utility.order2_pen_out_and_back", left2 and back_in_pen("order2_back"), "left %s" % left2)
    S.claim("whole_utility.natures_after_load", nature_once("nature_after"), "%s" % S.notes.get("nature_after"))

    # The give-up and its second drag, after the load.
    READY[:] = []  # the give-up window
    g = _drag(b, d["nid"], cx + 8, cz - 6, cx + 9, cz - 6)
    _advance(b, 250)
    _call(b, "jawa/pawn_need", pawn=d["sid"], action="need", need="Food", level=0.0)
    _advance(b, 600)
    sg = _state(b, d["nid"])
    _call(b, "jawa/pawn_need", pawn=d["sid"], action="need", need="Food", level=1.0)
    rest = [(x, cz - 6) for x in (cx + 8, cx + 9) if _depth(b, x, cz - 6) < cap]
    _ready(b, d)
    READY[:] = [d, f]
    ok2 = False
    if rest:
        again = _drag(b, d["nid"], rest[0][0], cz - 6, rest[-1][0], cz - 6)
        # The digger's job sequence through the section (each change, every 50 ticks), so a give-up names the job that
        # took the animal (visit 1: a second drag given up 'interrupted' with the cause unread).
        seq, el = [], 0
        for _ in range(2400):  # 120,000 ticks: a hang guard (2 cells one level down: measure it on the next run)
            _advance(b, 50)
            el += 50
            sd2 = _state(b, d["nid"])
            row = (sd2.get("job"), sd2.get("activeCmd"), sd2.get("giveUp"))
            if not seq or seq[-1][1:] != row:
                seq.append((el,) + row)
            if sd2.get("activeCmd") == "False":
                break
        S.notes["second_drag_jobs"] = seq[-12:]
        ok2 = again.get("accepted") == "True" and all(_depth(b, x, cz - 6) >= cap for x in (cx + 8, cx + 9))
    S.claim("whole_utility.given_up_second_drag", g.get("accepted") == "True" and sg.get("activeCmd") == "False"
            and sg.get("giveUp") not in ("None", "Completed") and bool(rest) and ok2,
            "give-up %s/%s; rest %s; second drag finished %s" % (sg.get("activeCmd"), sg.get("giveUp"), rest, ok2))

    signs = _signs(b)
    site = (cx - 16, cz - 16, cx + 16, cz + 16)
    labels = (str(d["name"]), str(f["name"]))
    stray = [s for s in signs if _in(s[0], s[1], site) and not s[2].endswith(labels)]
    S.notes["signs"] = signs
    S.claim("whole_utility.every_change_named", not stray, "signs in the site naming another animal: %s" % stray)
    bad = _log_new(b, mark)
    S.claim("T_LOG_CLEAN.whole_season", not bad, "new errors: %s" % bad[:5])
    S.shot("end", cx - 16, cz - 16, cx + 16, cz + 16)


# ---------------------------------------------------------------------------------------------------- st_settings_page

def st_settings_page(S, plant=None):
    """Live check LIVE_SETTINGS_PAGE (bar settings): the shipped defaults read in a live load, every switch off ticks
    with a clean log, the defaults restored."""
    b = S.bridge
    mark = _log_mark(b)
    _settings_reset(b, plant)
    _read_settings_page(S, {}, mark)


def _read_settings_page(S, staged, mark):
    b = S.bridge
    defaults = _kv(_static(b, "ProofSettings", ""))
    expected = {"commandsEnabled": "True", "diggerNatureEnabled": "True", "fellerNatureEnabled": "True",
                "diggerNatureFrequency": "1", "fellerNatureFrequency": "1", "commandWorkSpeedMultiplier": "1"}
    S.notes["defaults"] = defaults
    S.claim("settings.shipped_defaults", all(defaults.get(k) == v for k, v in expected.items()),
            "read %s, want %s" % (defaults, expected))
    # The page itself: the settings class the Mod Settings window draws, read through the game's own type.
    page = _call(b, "jawa/mod_settings_field", typeName="RimMandrake.UtilityCreatures.UtilityCreaturesSettings",
                 action="list")
    S.notes["settings_type_fields"] = json.dumps(page, default=str)[:1500]
    S.claim("settings.page_fields", all(f in json.dumps(page) for f in SETTINGS_FIELDS),
            "the live settings type lists %s" % [f for f in SETTINGS_FIELDS if f in json.dumps(page)])
    try:
        off = _kv(_static(b, "ProofSettings", "commandsEnabled=false,diggerNatureEnabled=false,fellerNatureEnabled=false"))
        S.claim("settings.all_off_set", all(off.get(k) == "False" for k in ("commandsEnabled", "diggerNatureEnabled",
                                                                            "fellerNatureEnabled")), "%s" % off)
        _advance(b, 500)
        bad = _log_new(b, mark)
        S.claim("settings.all_off_clean_log", not bad, "new errors with every switch off: %s" % bad[:5])
    finally:
        restored = _kv(_static(b, "ProofSettings", "reset"))
    S.claim("settings.defaults_restored", all(restored.get(k) == v for k, v in expected.items()),
            "restored %s, want %s" % (restored, expected))


CHAINS = {
    "sc_command_yard": sc_command_yard,
    "sc_left_to_nature": sc_left_to_nature,
    "sc_whole_season": sc_whole_season,
    "st_settings_page": st_settings_page,
}


def _reexec_windows(argv):
    """From WSL the bridge is unreachable (Windows loopback, NAT-mode WSL2): run the same command under python.exe
    from the same working directory, passing its exit code through."""
    script = os.path.relpath(os.path.abspath(__file__), os.getcwd())
    r = subprocess.run(["python.exe", script] + list(argv))
    return r.returncode


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(description="UtilityCreatures validation suite")
    ap.add_argument("--scene", choices=sorted(CHAINS.keys()), help="Run one live scene against the active RimBridge game")
    ap.add_argument("--plant", choices=sorted(PLANTS), help="known-bad state set after the settings reset")
    ap.add_argument("--out", help="also write the result JSON to this file")
    ap.add_argument("--shots", help="Windows directory for the scene's captures")
    ap.add_argument("--keep-map", action="store_true",
                    help="run on the loaded map instead of a fresh quick-test colony (exploring only: a kept map "
                         "carries pits and signs of earlier runs)")
    args = ap.parse_args(argv)

    if not args.scene:
        bad = static_checks()
        print(f"METRICS[validation_static]: cases_read={len(SETTINGS_FIELDS) + 3} worst_faults={len(bad)} limit=0")
        for line in bad:
            print("FAIL:", line, file=sys.stderr)
        return 0 if not bad else 1

    if sys.platform.startswith("linux") and os.path.isdir("/mnt/c"):
        return _reexec_windows(argv)

    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    from rimbridge_client import RimBridge, resolve_endpoint  # noqa: E402

    host, port, token = resolve_endpoint()
    with RimBridge(host, port, token) as bridge:
        redrawn = []
        for attempt in range(3):
            S = Scene(args.scene, bridge, shots=args.shots)
            S.notes["plant"] = args.plant
            S.notes["sites_redrawn"] = list(redrawn)
            CAST_NIDS.clear()
            aborted = None
            try:
                if not args.keep_map and args.scene != "st_settings_page":
                    S.notes["fresh_map"] = _fresh_map(bridge)
                CHAINS[args.scene](S, plant=args.plant)
            except CouldNotAsk as e:
                aborted = str(e)
            finally:
                try:
                    _static(bridge, "ProofSettings", "reset")
                except CouldNotAsk:
                    pass
            # A site that does not read back clear on a fresh map (a steam geyser, a ruin) is the map's, not the
            # mod's: draw another map, at most three in all.
            if aborted and aborted.startswith("site ") and "did not read back clear" in aborted and not args.keep_map:
                redrawn.append(aborted[:200])
                continue
            break
        res = S.result(aborted)
    text = json.dumps(res, indent=2, default=str)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print("VERDICT %s %s" % (args.scene, res["verdict"]))
    return {"PASS": 0, "FAIL": 1}.get(res["verdict"], 2)


if __name__ == "__main__":
    sys.exit(main())
