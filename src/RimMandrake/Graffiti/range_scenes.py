"""Graffiti bays on its quiet range: the modcheck chains of validation.py (gathered from scenes/dn_*.py), split at their
START_MARK.

Range: design/concepts/Graffiti/version/range.json. Plan: design/concepts/Graffiti/version/live_plan.md.
Library: src/RimMandrake/Utils/scene_modcheck.py (the stage and read halves of a modcheck chain).
Tests: src/RimMandrake/Graffiti/selftest_graffiti_range.py.

Each scene of the plan is one bay. A run that stages in the bay has its own square sub-bay, its chain's anchor at the
sub-bay's centre. Its colonists work only in that sub-bay (scene_modcheck `confine_to`), and its reads of map-wide
answers (the Who and Marks probes, the colonist list, the Filth sweep) are cut to the sub-bay (validation._run_rect).
A scene reads the bars that the live plan gives it (live_plan.md, `## Scenarios`; range_live check refuses a range
whose bars differ). Each bar's reading joins the runs of this scene that decide it (test_table.json `bars[].decides`),
each run read by "spoiled is not failed". Two bars are decided by runs of two scenes and the plan reads each in one:
inv_mark_art_set in dn_gallery_and_devout (sc_gallery; not sc_spree_variety), inv_viewer_mood in dn_social_wall
(sc_reread_clock; not sc_hostile_thought).

BAY_STAGED: the runs whose whole start is the chain's own bay writes and pawns, placed round its anchor:
- sc_spree_wall: the lane walls, the painters and their cast; the spree is the read's (START_MARK after the walls).

Every other run is LIVE_START: its start is placed in its read, every call live. BAY_LIVE: in its own sub-bay on the
range, confined to it:
- sc_gallery: every page of the gallery is built in the read. Its marks stand on the floor row north of each wall run,
  the wall's hidden face, and the mod moves every mark off a hidden or edge-on face on the first tick after a load
  (MapComponent_GraffitiSocial.MoveOffEdges); a page staged before the range's save read back empty after the load
  (rehearsal r1, ArchBig 2026-12-16: 'gallery placement dropped def(s) [...] (read back {})').

Every other LIVE_START run is OFF_RANGE: on the green room (the quicktest colony that the scene library keeps loaded
beside the range; M.go_away), at that map's centre, with no rect, so the chain reads that map as it did before the
range. The reason of each LIVE_START run is in REASONS; one of:
- CENTRE_SITE: a C# proof or stage site of RM_GraffitiProof / RM_GraffitiStage that builds at a fixed place on the
  current map (its centre, or a fixed origin), not at the anchor: on the range it would build over another bay.
- RECRUITS: RM_GraffitiSocialProof.Recruit spawns the new colonist beside the map's first free colonist, or at the map's
  centre (Source/RM_GraffitiSocialProof.cs:47-67); on the range that is another bay's colonist.
- CASTS_COLONY: RM_GraffitiSocialProof.Cast edits a colonist named on the map, the map's own colony; the range's bays
  hold no colony of their own.
- OWN_SAVE: the chain saves and loads the game itself, or changes world-level state (an ideoligion removed, the classic
  flag), which a bay cannot hold.
- BAY_LIVE: the run's own sub-bay, every write in the read (above).
The side of an OFF_RANGE run is NO_BAY: it places nothing on the range. Moving any of them into a bay needs a C# origin argument on the
site or the recruit (design/concepts/Graffiti/version/next_version/README.md).

Green room: the OFF_RANGE runs of a scene share it, and before visit 3 each chain had a fresh quicktest map of its own
(visit 2: 29 of 30 PASS). Before each OFF_RANGE run after a scene's first run the standing save that the session loaded
is loaded again (scene_modcheck.RangeBridge.reload), so each chain starts on the green room as saved. A sweep of an
earlier run's pawns left its marks, its world flags and its pawns' needs behind (rehearsal r1, ArchBig 2026-12-16:
'marks within 3 cells [RM_Graffiti_Stencil_Fist@129,125]' at mood_returns_to_zero, 'the no-ideoligion flag is on' at
H1_IDEO_RELOAD after sc_settings). Harness housekeeping, never a reading.

Colony: before each RECRUITS or CASTS_COLONY run every pawn of the green room's own colony is vanished, so the chain's
cast stands at the green room's centre, beside its wall. RM_GraffitiSocialProof.Recruit spawns beside the map's first
free colonist, or at the map's centre when none is left; on a fresh quicktest the colony stood inside the chain's cleared
square (_prep_site's clear_area takes its pawns), so the cast came to the centre. The green room's colony stands about 30
cells from its centre, the cast spawned there, and a paint joy job looks for a wall within 12 cells
(GraffitiJobUtility.SearchRadius): diagnostic rehearsal on Steve1, 2026-12-16, sc_own_fun 'GrfFun (joy < 0.3) never seen
on RM_PaintGraffitiJob in 30000 ticks', RM_GraffitiStage.Who 'wall=False give=null' for the colony. The standing save
puts the colony back before the next run.

Small list: a compat row of a foreign pool member that the small list does not load reads UNMEASURED '(member absent)'
(validation._compat_one). It decides no bar of the run: visit 2 recorded sc_spree_wall PASS beside the same two rows
(design/concepts/Graffiti/version/in_game/visit_2/rows.jsonl). The read names such rows in the evidence
(`members_absent`) and reads the run without them.

Quiet profile: the calm profile's gates (JawaBenchGates) are global: while the profile is armed they refuse every
incident and every mental state on every map. The chains force their own (jawa/pawn_force_mental_break of
RM_GraffitiPaintingSpreeBreak and RM_GraffitiCompulsiveCleaningBreak, jawa/storyteller_fire TraderCaravanArrival), and
the mod starts its own (the C# proof sprees, SocialFighting, RaiderPressure's RaidEnemy); before the range no gate stood
(r1: 'CALL REFUSED jawa/pawn_force_mental_break ... started false'; 'TraderCaravanArrival fired False, canFireNow
True'). So a scene's read arms the profile with OPEN_GATES excepted, on the range map, holding the needs of the range's
pawns only; the storyteller and the random mental states and diseases stay off. Every load inside the read (this
module's, and a chain's own) arms it so again through the session's range_restore_scene, and the read ends with the
plain profile armed again. After a chain's own load the scene library re-armed the profile on the current map, the
green room, holding its colonists' needs (r1: sc_own_fun 'joy 0.83: joy now 0.66').
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "Utils"))
import scene_modcheck as M  # noqa: E402
import split_read as SR  # noqa: E402


def _load_validation():
    """validation.py under its own name, registered before it runs: its _gather_scenes then hands the scene modules this
    very module, so their start_mark reads the START_MARK that run_chain swaps. Scene modules cached by an earlier load of
    validation.py would hold that other load's functions, so they go first."""
    for key in [k for k in sys.modules if k.startswith("graffiti_scene_")]:
        del sys.modules[key]
    held = sys.modules.get("validation")
    if held is not None and Path(getattr(held, "__file__", "") or ".").resolve() == HERE / "validation.py":
        del sys.modules["validation"]
    spec = importlib.util.spec_from_file_location("graffiti_validation", HERE / "validation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["graffiti_validation"] = mod
    spec.loader.exec_module(mod)
    return mod


V = _load_validation()

SCENES = {
    "dn_spree_corridor": ("sc_spree_wall", "sc_spree_variety", "sc_wall_closeup", "sc_own_fun", "sc_player_orders"),
    "dn_gallery_and_devout": ("sc_gallery", "sc_beauty_pair", "sc_art_skill", "sc_sigil", "sc_scrub_protection",
                              "sc_wall_loss"),
    "dn_social_wall": ("sc_mockery", "sc_tribute_memorial", "sc_answer_wall", "sc_temperament", "sc_fight_giver",
                       "sc_reread_clock", "sc_mood_returns_to_zero"),
    "dn_after_the_raid": ("sc_exit_tag_held_pawn", "sc_hostile_thought", "sc_going_over", "sc_raid_retaken",
                          "sc_weathered_raid_mark", "sc_pressure_points_read", "sc_visitors", "sc_visit_orders"),
    "dn_reload_settings": ("sc_settings", "H1_IDEO_RELOAD", "sc_marks_survive_reload", "sc_breach_pick_read"),
}
BAY_STAGED = ("sc_spree_wall",)
# side = the chain's _prep_site square + 8 (4 cells of margin each side): spree_wall _prep_site(70) (its lanes reach
# +-23 x, +-19 z), gallery _prep_site(50) (x0 = x-12, z0 = z-10, four pages of 6 rows). selftest_graffiti_range reads
# every staged write against its sub-bay.
RUN_SIDE = {"sc_spree_wall": 78, "sc_gallery": 58}
DEFAULT_SIDE = 48           # _prep_site's default square (40) + 8
NO_BAY = 5                  # a run that places nothing in the range keeps a token sub-bay for its anchor
SPLIT_READ = "run by run: a run that raises loses only the bars it decides; later runs name the error"

CENTRE_SITE = {
    "sc_wall_closeup": "RM_GraffitiProof.FarSideSetup builds its south-only wall at the map's centre",
    "sc_beauty_pair": "RM_GraffitiStage.Pair builds the pair at a fixed origin on the map",
    "sc_sigil": "RM_GraffitiProof.MemeGate builds its own site at the map's centre",
    "sc_scrub_protection": "v1 clause A6: RM_GraffitiProof.CleanSetup builds at the map's centre",
    "sc_player_orders": "v1 clause A7: RM_GraffitiProof's designation site at the map's centre",
    "sc_hostile_thought": "RM_GraffitiProof.HostileThought rebuilds its own site (BuildSite) at the map's centre",
    "sc_going_over": "RM_GraffitiProof.GoingOver rebuilds its own site (BuildSite) at the map's centre",
    "sc_raid_retaken": "RM_GraffitiProof.HeldExit builds the held raider's site at the map's centre",
    "sc_temperament": "RM_GraffitiProof.HeldExit at the map's centre, and Cast on the map's colonists",
    "sc_weathered_raid_mark": "RM_GraffitiProof.HeldExit at the map's centre; jawa/time_set_ticks moves the whole clock",
    "sc_exit_tag_held_pawn": "RM_GraffitiProof.HeldExit builds the held raider's site at the map's centre",
    "sc_pressure_points_read": "RM_GraffitiProof.HeldExit at the map's centre; jawa/time_set_ticks moves the whole clock",
    "sc_breach_pick_read": "RM_GraffitiProof.BreachPick builds its breach site at the map's centre",
}
RECRUITS = {r: "RM_GraffitiSocialProof.Recruit spawns its cast beside the map's first free colonist"
            for r in ("sc_spree_variety", "sc_art_skill", "sc_mockery", "sc_tribute_memorial", "sc_answer_wall",
                      "sc_visitors", "sc_wall_loss", "sc_fight_giver", "sc_mood_returns_to_zero")}
CASTS_COLONY = {r: "RM_GraffitiSocialProof.Cast edits the map's own colonists by name"
                for r in ("sc_own_fun", "sc_reread_clock")}
OWN_SAVE = {
    "sc_settings": "saves and loads the game (validation._reload) and switches the mod's settings",
    "H1_IDEO_RELOAD": "removes an ideoligion (world-level) and saves and loads the game",
    "sc_visit_orders": "saves and loads the game (validation._load)",
    "sc_marks_survive_reload": "saves and loads the game (validation._reload, _load)",
}
BAY_LIVE = {"sc_gallery": "its pages are built in its sub-bay in the read: the mod moves a hidden-face mark at a load"}
REASONS = {}
for _group, _runs in (("CENTRE_SITE", CENTRE_SITE), ("RECRUITS", RECRUITS), ("CASTS_COLONY", CASTS_COLONY),
                      ("OWN_SAVE", OWN_SAVE), ("BAY_LIVE", BAY_LIVE)):
    for _run, _why in _runs.items():
        REASONS[_run] = "%s: %s" % (_group, _why)
LIVE_START = tuple(r for runs in SCENES.values() for r in runs if r not in BAY_STAGED)
OFF_RANGE = tuple(r for r in LIVE_START if r not in BAY_LIVE)
OPEN_GATES = ("incident_gate", "mental_gate")     # calm profile controls (JawaBenchCalmProfileCore) left off in a read
CLEAR_COLONY = tuple(r for r in OFF_RANGE if r in RECRUITS or r in CASTS_COLONY)
MEMBER_ABSENT = "(member absent)"


def side(run):
    if run in OFF_RANGE:
        return NO_BAY
    return RUN_SIDE.get(run, DEFAULT_SIDE)


def layout(scene):
    """[(run, (dx, dz, side))], (width, height) of the scene's bay."""
    runs = SCENES[scene]
    cells, size = M.pack([side(r) for r in runs])
    return list(zip(runs, cells)), size


def _table():
    return json.loads((ROOT / "design/concepts/Graffiti/version/test_table.json").read_text(encoding="utf-8"))


def chain_of(run):
    """The modcheck chain of a run: test_table.json tests[run].entry."""
    return _table()["tests"][run]["entry"]


def bar_runs():
    """{bar: [runs that decide it]} from the test table."""
    return {row["id"]: list(row.get("decides") or []) for row in _table()["bars"]}


def _plan():
    """{scene: [bars]} from live_plan.md (rimflow/live_plan.parse)."""
    sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "rimflow"))
    import live_plan
    text = (ROOT / "design/concepts/Graffiti/version/live_plan.md").read_text(encoding="utf-8")
    return {row["name"]: list(row["bars"]) for row in live_plan.parse(text)["scenarios"]}


def bars(scene):
    """The live plan's bars of the scene; each is decided by at least one run of the scene (the selftest holds this)."""
    return sorted(_plan()[scene])


def _anchor(bay, cell):
    x, z, _, _ = bay["rect"]
    dx, dz, s = cell
    return (x + dx + s // 2, z + dz + s // 2)


def _sub_rect(bay, cell):
    x, z, _, _ = bay["rect"]
    dx, dz, s = cell
    return [x + dx, z + dz, s, s]


def _pin(session, rect, out=None):
    """Pin every pawn standing in the sub-bay in a long Wait. A downed or dead pawn cannot take the pin and is no cast:
    it is named in out["not_cast"]."""
    pawns = session._look("jawa/list_pawns", rect=",".join(map(str, rect)), limit=200).get("pawns") or []
    lying = [p for p in pawns if isinstance(p, dict) and (p.get("downed") or p.get("dead"))]
    if lying and out is not None:
        out["not_cast"] = [{k: p.get(k) for k in ("id", "x", "z", "downed", "dead")} for p in lying]
    pawns = [p for p in pawns if p not in lying]
    ids = [p["id"] for p in pawns if isinstance(p, dict) and p.get("id")]
    if ids:
        pinned = session._look("jawa/pen_pin", pawns=",".join(ids), includeHumanlike=True, restore=False, ticks=600000)
        waiting = {row.get("pawn") for row in pinned.get("pawns") or [] if row.get("job") == "Wait"}
        if waiting != set(ids):
            rows = {row.get("pawn"): row.get("job") for row in pinned.get("pawns") or []}
            raise M.Diverged("cast did not take Wait in %s: expected %s, waiting %s; jobs %s; skipped %s"
                             % (rect, ids, sorted(waiting), rows, pinned.get("skipped")))
    return ids


def stage(session, bay):
    name = bay["name"]
    cells, _ = layout(name)
    runs = {}
    for run, cell in cells:
        anchor = _anchor(bay, cell)
        if run in LIVE_START:
            where = "in its sub-bay" if run in BAY_LIVE else "on the green room"
            runs[run] = dict(chain=chain_of(run), anchor=list(anchor), marked=False, record=[], stage_components=[],
                             skipped="start placed in the read, %s: %s" % (where, REASONS[run]),
                             rect=_sub_rect(bay, cell))
            continue
        staged = M.stage_chain(V, session, chain_of(run), anchor, confine_to=_sub_rect(bay, cell))
        staged["rect"] = _sub_rect(bay, cell)
        staged["cast"] = _pin(session, staged["rect"], staged)
        runs[run] = staged
    session._look("jawa/map_commit")
    return {"name": name, "runs": runs}


def _green_room_anchor(session):
    """The green room's centre: the anchor these chains had before the range (modcheck runner._default_anchor)."""
    info = session._look("jawa/map_info") or {}
    if not info.get("sizeX") or not info.get("sizeZ"):
        raise M.Diverged("the green room's map_info named no size: %s" % str(info)[:200])  # cut-ok: a message that a person reads
    return [info["sizeX"] // 2, info["sizeZ"] // 2]


def _excepted(quiet):
    """The scene's `except` controls (range_live quiet: 'weather' for a scene that disturbs it) and OPEN_GATES."""
    have = [c for c in str((quiet or {}).get("except") or "").split(",") if c]
    return ",".join(have + [g for g in OPEN_GATES if g not in have])


def _current_map(session):
    tile = (session._look("jawa/map_info") or {}).get("tile")
    return next((m for m in M.loaded_maps(session) if m.get("tile") == tile), None)


def _quiet_range(session, home):
    """The range's pins and the session's profile (session.range_quiet) armed on the range map, holding the needs of the
    range's pawns; then the map that was current is current again."""
    here = _current_map(session)
    session._look("jawa/set_current_map", mapId=home["mapId"])
    M.RangeBridge(session, "live").rearm_quiet()
    if here is not None and here.get("mapId") != home["mapId"]:
        session._look("jawa/set_current_map", mapId=here["mapId"])


def _clear_colony(session):
    """-> the ids of the current map's player pawns, each vanished (the green room's own colony; see Colony above)."""
    rows = (session._look("jawa/list_pawns", faction="player", limit=500) or {}).get("pawns")
    if not isinstance(rows, list):
        raise M.Diverged("the green room's colony is unread: %s" % str(rows)[:160])  # cut-ok: a message that a person reads
    gone = []
    for p in rows:
        if not isinstance(p, dict) or not p.get("id") or p.get("dead"):
            continue
        back = session._look("jawa/pawn_force_incapacitate", pawn=p["id"], action="vanish") or {}
        if back.get("success") is False:
            raise M.Diverged("green room: %s did not vanish: %s" % (p["id"], str(back)[:160]))  # cut-ok: a message that a person reads
        gone.append(p["id"])
    return gone


def _members_absent(components):
    """-> (the run's components that decide its reading, the names of the compat rows of members the list lacks)."""
    absent = [c["name"] for c in components if str(c["name"]).startswith("compat_")
              and str(c["verdict"]).startswith("UNMEASURED") and MEMBER_ABSENT in str(c.get("detail") or "")]
    return [c for c in components if c["name"] not in absent], absent


def _reload_standing(session, save):
    """-> the save loaded again: the standing save, the one the session had loaded when the read began (scene.Session._load
    names it; a chain's own load names its own save there)."""
    if not save or str(save).startswith("fresh:"):
        raise M.Diverged("no standing save to load before an off-range run: the session loaded %r" % (save,))
    M.RangeBridge(session, "live").reload(save)
    return save


def read(session, staged):
    name = staged["name"]
    results, closed, reloaded, cleared, absent = {}, {}, {}, {}, {}
    home = M.home_map(session)
    keep = {m.get("mapId") for m in M.loaded_maps(session)}
    split = SR.Split()
    standing = getattr(session, "_loaded", None)
    quiet_before = getattr(session, "range_quiet", None)
    restore_before = getattr(session, "range_restore_scene", None)

    def rearm():
        """After a load in this read: the session's hand again (RangeBridge.reload skips it when this hook is set), then
        the pins and the profile with OPEN_GATES excepted on the range map."""
        session.range_restore_scene = None
        try:
            session._arm({"did": []}, session.contract, session._receipt("range.graffiti.rearm"))
            _quiet_range(session, home)
        finally:
            session.range_restore_scene = rearm

    def one(run, row):
        for pid in row.get("cast") or ():
            session._look("jawa/stop_job", pawnId=pid, mode="stopall")
        if run in OFF_RANGE:
            if run != SCENES[name][0]:
                reloaded[run] = _reload_standing(session, standing)
            M.go_away(session, home)
            if run in CLEAR_COLONY:
                cleared[run] = _clear_colony(session)
            row = dict(row, anchor=_green_room_anchor(session))
        return M.read_chain(V, session, row, live=run in LIVE_START,
                            confine_to=None if run in OFF_RANGE else row.get("rect"))

    session.range_quiet = dict(quiet_before or {}, **{"except": _excepted(quiet_before)})
    try:
        _quiet_range(session, home)
        session.range_restore_scene = rearm
        for run in SCENES[name]:
            row = staged["runs"][run]
            out = split.run(run, one, run, row)        # not fresh: the runs share the range map and the green room
            results[run] = out["components"] if out is not None else M.error_components(split.error(run))
            results[run], gone = _members_absent(results[run])
            if gone:
                absent[run] = gone
            if out is not None and out.get("windows_closed"):
                closed[run] = out["windows_closed"]
            if out is None or out["maps_made"] or run in OFF_RANGE:
                M.go_home(session, home, keep)
            if run in BAY_STAGED:
                step = run + ".pin"
                split.run(step, _pin, session, row["rect"])
                if split.error(step):
                    results[run].extend(M.error_components(split.error(step)))
    finally:
        session.range_quiet, session.range_restore_scene = quiet_before, restore_before
    _quiet_range(session, home)                     # the plain profile again: the gates closed
    deciders = bar_runs()
    out = {bar: M.bar_reading({r: results[r] for r in deciders[bar] if r in results}) for bar in bars(name)}
    steps = {bar: [step for run in deciders[bar] if run in results for step in (run, run + ".pin")] for bar in out}
    M.split_runs(split, steps, out)
    for bar, reading in out.items():
        if not isinstance(reading["evidence"], dict):
            continue
        left = {r: closed[r] for r in deciders[bar] if r in closed}
        if left:
            reading["evidence"]["windows_closed_after"] = left       # a pausing window the run left open, closed
        for key, per in (("standing_save_loaded_before", reloaded), ("green_room_colony_vanished_before", cleared),
                         ("members_absent", absent)):
            mine = {r: per[r] for r in deciders[bar] if r in per}
            if mine:
                reading["evidence"][key] = mine
        reading["evidence"]["quiet_profile_except"] = _excepted(quiet_before)
    return out
