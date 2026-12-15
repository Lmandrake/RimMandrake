"""WreckedMachines bays on its quiet range: the modcheck chains of validation.py, split at their START_MARK.

Range: design/concepts/WreckedMachines/version/range.json. Plan: design/concepts/WreckedMachines/version/live_plan.md.
Library: src/RimMandrake/Utils/scene_modcheck.py (the stage and read halves of a modcheck chain).
Tests: src/RimMandrake/WreckedMachines/selftest_wm_range.py.

Each scene of the plan is one bay. Each run of the scene has its own square sub-bay in the bay, its chain's anchor at
the sub-bay's centre (the chains build within RUN_SIDE // 2 - 2 cells of the anchor). A run's colonists work only in
its sub-bay (scene_modcheck `confine_to`), in its stage and in its read. Each bar's reading joins the runs
of the scene that decide it (test_table.json `bars[].decides`), each run read by "spoiled is not failed".

Runs that cannot stage in a bay of this range (LIVE_START: the start is placed in the read, every call live):
- FOREIGN_START: the run's start loads a save that this range does not make (a save of play, a save made before the mod).
  Its stage places nothing; its read loads that save, and the scene's restore puts the range back.
- OTHER_LIST: the run needs a mod list without a mod that this range loads. This range does not read it: its bars take
  their readings from the scene's other runs, and its evidence names the list. Its modcheck chain reads it on that list
  (test_table.json `tier`).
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

# LibraryDriver loads scene files by path. Other mods also have a validation.py.
_VALIDATION = importlib.util.spec_from_file_location("wm_validation", HERE / "validation.py")
V = importlib.util.module_from_spec(_VALIDATION)
_VALIDATION.loader.exec_module(V)

SCENES = {
    "smelter_comes_home": ("sc_no_handouts", "sc_carry_wreck_home", "sc_study_opens_first_project", "sc_second_study",
                           "sc_repair_on_machine", "sc_repair_cancelled", "sc_uninstall_during_repair",
                           "sc_repair_needs_ground", "sc_component_gate", "sc_study_without_research_reinvented"),
    "wrecks_in_the_world": ("sc_ruin_holds_wrecks", "sc_rare_wreck_ordinary_map", "sc_caravan_wreck_home"),
    "ancient_factory_floor": ("sc_menu_and_research", "sc_every_machine_onboarded", "sc_levels_do_their_work",
                              "sc_levels_under_settings", "sc_three_looks_rows", "sc_marks_agree",
                              "sc_cell_and_emanator", "sc_cannery_tier"),
    "switches_off": ("sc_switch_machine_off", "sc_all_switches_off", "sc_forge_plasteel"),
    "from_saves_of_play": ("sc_whole_journey", "sc_whole_second_order", "sc_old_save"),
}
# The chains build within side // 2 - 2 cells of the anchor (validation.py offsets: +-44 in sc_no_handouts and
# sc_cell_and_emanator, +-50 in sc_every_machine_onboarded, +-32 at most elsewhere). selftest_wm_range reads every staged
# write against its sub-bay (test_every_staged_write_lies_in_its_sub_bay).
RUN_SIDE = {"sc_no_handouts": 92, "sc_every_machine_onboarded": 104, "sc_cell_and_emanator": 92}
DEFAULT_SIDE = 68
SPLIT_READ = "run by run: a run that raises loses only the bars it decides; later runs name the error"
NO_BAY = 5          # a run that places nothing in the range keeps a token sub-bay for its anchor
FOREIGN_START = {"sc_whole_journey": V.WHOLE_START_SAVE, "sc_whole_second_order": V.WHOLE_START_SAVE,
                 "sc_old_save": V.OLD_SAVE_NAME}
MAKES_MAPS = ("sc_ruin_holds_wrecks", "sc_rare_wreck_ordinary_map", "sc_caravan_wreck_home")
# Runs that place their start in their read, every call live: their start generates a world map or loads a save, which
# a saved range cannot hold. The two placement runs start on the green room: their start counts this mod's things on
# the current map, and the range's bays hold many.
LIVE_START = tuple(FOREIGN_START) + MAKES_MAPS
OFF_RANGE = ("sc_ruin_holds_wrecks", "sc_rare_wreck_ordinary_map")
# A start that the row names and the chain does not make: "the row starts from a load with every line off".
LINES_OFF = ("sc_all_switches_off",)
OTHER_LIST = {"sc_study_without_research_reinvented": "wreckedmachines_no_research_reinvented"}
# Staged before every other run of its scene: PlantLighterWrecked (the mod's proof type) plants the FIRST spawned Kludged machine
# of the control row's line on the map, and on the range every bay of a scene shares one map; staged fifth, the plant took
# another run's Kludged alloy forge (ArchSmall rehearsal 2026-12-13). The layout and the order of the reads do not move.
# The range is one map for every scene and scene_range stages them in range.json's order, so its scene,
# ancient_factory_floor, stands first in range.json (selftest_wm_range).
STAGE_FIRST = ("sc_three_looks_rows",)


def side(run):
    if run in FOREIGN_START or run in OTHER_LIST or run in ("sc_ruin_holds_wrecks", "sc_rare_wreck_ordinary_map"):
        return NO_BAY
    return RUN_SIDE.get(run, DEFAULT_SIDE)


def layout(scene):
    """[(run, (dx, dz, side))], (width, height) of the scene's bay."""
    runs = SCENES[scene]
    cells, size = M.pack([side(r) for r in runs])
    return list(zip(runs, cells)), size


def chain_of(run):
    return "scene_" + run[len("sc_"):]


def bar_runs():
    """{bar: [runs that decide it]} from the test table."""
    table = json.loads((ROOT / "design/concepts/WreckedMachines/version/test_table.json").read_text(encoding="utf-8"))
    return {row["id"]: list(row.get("decides") or []) for row in table["bars"]}


def bars(scene):
    deciders = bar_runs()
    runs = set(SCENES[scene])
    return sorted(bar for bar, by in deciders.items() if runs & set(by))


def _anchor(bay, cell):
    x, z, _, _ = bay["rect"]
    dx, dz, s = cell
    return (x + dx + s // 2, z + dz + s // 2)


def _pin(session, rect, out=None):
    """Pin every pawn standing in the sub-bay in a long Wait. A downed or dead pawn cannot take the pin and is no cast:
    it is named in out["not_cast"] (a downed colonist stood in sc_repair_on_machine's sub-bay, 2026-12-11)."""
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
            raise M.Diverged("cast did not take Wait in %s: expected %s, waiting %s; jobs %s; skipped %s; pawns %s"
                             % (rect, ids, sorted(waiting), rows, pinned.get("skipped"),
                                [{k: p.get(k) for k in ("id", "x", "z", "downed", "dead", "stunned")} for p in pawns
                                 if p.get("id") not in waiting]))
    return ids


def _sub_rect(bay, cell):
    x, z, _, _ = bay["rect"]
    dx, dz, s = cell
    return [x + dx, z + dz, s, s]


def stage(session, bay):
    name = bay["name"]
    cells, _ = layout(name)
    runs = {}
    for run, cell in sorted(cells, key=lambda rc: rc[0] not in STAGE_FIRST):   # stable: the rest keep the scene's order
        anchor = _anchor(bay, cell)
        if run in LIVE_START or run in OTHER_LIST:
            runs[run] = dict(chain=chain_of(run), anchor=list(anchor), marked=False, record=[], stage_components=[],
                             skipped="other list" if run in OTHER_LIST else "start placed in the read",
                             rect=_sub_rect(bay, cell))
            continue
        with _lines_off(session, anchor, run in LINES_OFF):
            staged = M.stage_chain(V, session, chain_of(run), anchor, confine_to=_sub_rect(bay, cell))
        staged["rect"] = _sub_rect(bay, cell)
        staged["cast"] = _pin(session, staged["rect"], staged)
        runs[run] = staged
    # Research is not the bay's: each read sets its own. A staged finish leaves a knowledge key of a project that Cherry
    # Picker cut, and the saved range then logs "Could not load reference to ... AdvancedPsychicRituals" on each load
    # (read live 2026-12-11 in RM_Range_WreckedMachines_DIAGNOSTIC).
    session._look("jawa/research_bulk", mode="reset_all")
    session._look("jawa/map_commit")
    return {"name": name, "runs": runs}


class _lines_off(object):
    """Every machine line off and applied for the run, each put back after it (Mod Settings are not in a save)."""

    def __init__(self, session, anchor, on):
        self.on, self.t, self.off = on, None, []
        if on:
            self.t = M.context(V, M.RangeBridge(session, "live"), anchor)

    def __enter__(self):
        if self.on:
            for key, m in sorted(V._machines(self.t).items()):
                if m.get("on") == "true":
                    V._set_line(self.t, key, False)
                    self.off.append(key)
        return self

    def __exit__(self, *exc):
        for key in self.off:
            V._set_line(self.t, key, True)
        return False


def read(session, staged):
    name = staged["name"]
    results, closed = {}, {}
    home = M.home_map(session)
    keep = {m.get("mapId") for m in M.loaded_maps(session)}
    split = SR.Split()

    def one(run, row):
        for pid in row.get("cast") or ():
            session._look("jawa/stop_job", pawnId=pid, mode="stopall")
        if run in OFF_RANGE:
            M.go_away(session, home)
        with _lines_off(session, row["anchor"], run in LINES_OFF):
            return M.read_chain(V, session, row, live=run in LIVE_START,
                                confine_to=None if run in LIVE_START else row.get("rect"))

    for run in SCENES[name]:
        row = staged["runs"][run]
        if run in OTHER_LIST:
            continue
        out = split.run(run, one, run, row)        # not fresh: the runs share the range map
        results[run] = out["components"] if out is not None else M.error_components(split.error(run))
        if out is not None and out.get("windows_closed"):
            closed[run] = out["windows_closed"]
        # A foreign-start run loads its own save at its start; the scene's restore puts the range back after the scene.
        # A run that raised may have made a map or left the range: it goes home too.
        if run not in FOREIGN_START and (out is None or out["maps_made"] or run in OFF_RANGE):
            M.go_home(session, home, keep)
        if row.get("rect") and run not in FOREIGN_START:
            step = run + ".pin"
            split.run(step, _pin, session, row["rect"])
            if split.error(step):
                results[run].extend(M.error_components(split.error(step)))
    deciders = bar_runs()
    out = {bar: M.bar_reading({r: results[r] for r in deciders[bar] if r in results}) for bar in bars(name)}
    steps = {bar: [step for run in deciders[bar] for step in (run, run + ".pin")] for bar in out}
    M.split_runs(split, steps, out)
    for bar, reading in out.items():
        elsewhere = [r for r in deciders[bar] if r in OTHER_LIST and r in SCENES[name]]
        if elsewhere and isinstance(reading["evidence"], dict):
            reading["evidence"]["read_on_another_list"] = {r: OTHER_LIST[r] for r in elsewhere}
        left = {r: closed[r] for r in deciders[bar] if r in closed}
        if left and isinstance(reading["evidence"], dict):
            reading["evidence"]["windows_closed_after"] = left       # a pausing window the run left open, closed
    return out
