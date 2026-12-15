"""DirectSun on its quiet range: the modcheck chains of live_direct_sun_scenes.py, each started in the range's read.

Range: design/concepts/DirectSun/version/range.json. Plan: design/concepts/DirectSun/version/live_plan.md.
Library: src/RimMandrake/Utils/scene_modcheck.py. Tests: src/RimMandrake/CreatureBehaviors/selftest_direct_sun_range.py.
Item: RIMMANDRAKE_PORT_DIRECTSUN_SCENES_ONTO_QUIET_RANGE.

Every run of DirectSun places its start in its read, every call live (scene_modcheck `read_chain(live=True)`): each
run generates its own map on a world tile chosen for the sun's elevation there (E high, low, mid, gentle, a cold tile;
the bars read how sun heat and shade change with E), and a saved range is one map on one tile with one E. So no run
stages in a bay: each scene's bay is a token square, the stage records nothing, and the range's save holds no DirectSun
fixture. What the range gives these runs is the shared session, the quiet profile, the null interval before and after
each scene and the restore of the saved range after it.

A run never takes the tiles of the maps loaded before it (the range's map and the green room): `S.KEEP_TILES` holds
them for the run, so the run's tile search and its map drops leave them alone. After each run the maps it made are
dropped and the range map is current again (scene_modcheck.go_home).

The planted fault of a both-ways showing (a repaired check reads FAIL with its mechanism off, PASS on the real build, in
the same sitting): DIRECTSUN_PLANT="<run>:<settings row>[,<run>:<row>...]" turns that Direct Sun settings row off for
that run only and puts it back after; "<run>:keep_tree" is the crowns run's fault (the tree is not felled). Each
reading that a planted run decides names the plant in its evidence (`planted`), so it never reads as the real build.
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _p in (str(HERE), str(ROOT / "src" / "RimMandrake" / "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import scene_modcheck as M  # noqa: E402
import split_read as SR  # noqa: E402
import live_direct_sun_scenes as S  # noqa: E402

SCENES = {
    "ds_mountain_camp_and_light": ("sc_mountain_bulk_and_height", "sc_mountain_band_drawn", "sc_crops_in_shade",
                                   "sc_panels_in_shade", "sc_band_takes_heat_and_light", "sc_readouts_name_cause",
                                   "sc_whole_mountain_camp"),
    "ds_sun_cover_and_casters": ("sc_sun_by_height", "sc_cover_at_two_heights", "sc_lee_of_solids",
                                 "sc_creature_lee_moves", "sc_colonist_shade_path", "sc_sand_glare"),
    "ds_forest_crowns_and_herds": ("sc_crown_disc_and_felling", "sc_animals_dash"),
    "ds_fixed_sun_and_biomes": ("sc_sun_stands_still", "sc_air_heat_not_cooled"),
    "ds_settings_switches": ("sc_settings_each_off",),
    "ds_drawn_shade": ("sc_drawn_shade",),
}
SPLIT_READ = "run by run: each run makes its own map, so a run that raises loses only the bars it decides"
BAY = 5             # the token square of a scene that stages nothing in the range
PLANT_ENV = "DIRECTSUN_PLANT"


def chain_of(run):
    return "scene_" + run[len("sc_"):]


def bar_runs():
    """{bar: [checks that decide it]} from the test table."""
    table = json.loads((ROOT / "design/concepts/DirectSun/version/test_table.json").read_text(encoding="utf-8"))
    return {row["id"]: list(row.get("decides") or []) for row in table["bars"]}


def bars(scene):
    deciders = bar_runs()
    runs = set(SCENES[scene])
    return sorted(bar for bar, by in deciders.items() if runs & set(by))


def plants(text=None):
    """DIRECTSUN_PLANT -> {run: [row, ...]}; a word that is not run:row is refused (a plant that silently did not
    happen would show a PASS as the plant's FAIL side)."""
    text = os.environ.get(PLANT_ENV, "") if text is None else text
    out = {}
    for part in [p.strip() for p in text.split(",") if p.strip()]:
        run, _, row = part.partition(":")
        if not run.startswith("sc_") or not row:
            raise ValueError("%s: %r is not <run>:<settings row>" % (PLANT_ENV, part))
        if row == "keep_tree" and run != "sc_crown_disc_and_felling":
            raise ValueError("%s: keep_tree only applies to sc_crown_disc_and_felling" % PLANT_ENV)
        out.setdefault(run, []).append(row)
    return out


def stage(session, bay):
    """Nothing is placed: every run makes its own map in its read (module doc)."""
    name = bay["name"]
    runs = {run: dict(chain=chain_of(run), anchor=[bay["rect"][0] + BAY // 2, bay["rect"][1] + BAY // 2], marked=False,
                      record=[], stage_components=[], skipped="start placed in the read")
            for run in SCENES[name]}
    return {"name": name, "runs": runs}


class _planted(object):
    """The plant of one run: its settings rows off (or the crowns run's tree kept), each put back after the run."""

    def __init__(self, session, anchor, rows):
        self.rows, self.t, self.session, self.anchor = list(rows), None, session, anchor

    def __enter__(self):
        for row in self.rows:
            if row == "keep_tree":
                S.CROWNS_KEEP_TREE = True
                continue
            self.t = self.t or M.context(S, M.RangeBridge(self.session, "live"), self.anchor)
            S.bind(self.t)
            S.set_rows(self.t, **{row: False})
        return self

    def __exit__(self, *exc):
        S.CROWNS_KEEP_TREE = False
        for row in self.rows:
            if row != "keep_tree":
                S.set_rows(self.t, **{row: True})
        return False


def read(session, staged):
    name = staged["name"]
    planted = plants()
    results = {}
    home = M.home_map(session)
    loaded = M.loaded_maps(session)
    keep = {m.get("mapId") for m in loaded}
    split = SR.Split()

    def one(run):
        row = staged["runs"][run]
        S.KEEP_TILES = {m.get("tile") for m in M.loaded_maps(session) if m.get("tile") is not None}
        try:
            with _planted(session, row["anchor"], planted.get(run, ())):
                return M.read_chain(S, session, row, live=True)["components"]
        finally:
            S.KEEP_TILES = set()

    for run in SCENES[name]:
        components = split.run(run, one, run)       # not fresh: a raised run may leave a settings row off
        results[run] = components if components is not None else M.error_components(split.error(run))
        M.go_home(session, home, keep)
    deciders = bar_runs()
    out = {bar: M.bar_reading({r: results[r] for r in deciders[bar] if r in results}) for bar in bars(name)}
    M.split_runs(split, deciders, out)
    for bar, reading in out.items():
        hit = {r: planted[r] for r in deciders[bar] if r in planted and r in results}
        if hit and isinstance(reading.get("evidence"), dict):
            reading["evidence"]["planted"] = hit
    return out
