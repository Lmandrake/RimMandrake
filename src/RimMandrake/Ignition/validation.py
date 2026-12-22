#!/usr/bin/env python3
"""validation.py -- first functional script for RimMandrake: Ignition (mandrake.rm.ignition).

Entry point referenced by design/concepts/Ignition/scenes.json and
design/concepts/Ignition/version/test_table.json (`sc_turning_wind` .. `sc_whole_fire`).

Offline modes (no RimWorld required):
  python3 src/RimMandrake/Ignition/validation.py             # STATIC checks
  python3 src/RimMandrake/Ignition/validation.py --mock      # stage all 19 scenes via mock driver
  python3 src/RimMandrake/Ignition/validation.py --criteria  # print L0/L1/L2/L4 validation ladder

  python3 src/RimMandrake/Ignition/validation.py --scenes-offline   # each scene's decision, green/absent/blind/planted

Live mode (a game with the Ignition small list deployed, its bridge free):
  python.exe src/RimMandrake/Ignition/validation.py --scene <scene_id> [--game ArchSmall] [--plant <feature>_off]
  runs src/RimMandrake/Ignition/scenes/<scene_id>.py through `scene.py accept` (a clean committed tree; the scene
  library's own receipts, trace and judge). Exit 0 SUCCESS; non-zero otherwise (the judge's outcome is printed).

## anti-guessing notes

Test Pilot sitting of 2026-12-04 on RIMMANDRAKE_SHOW_IGNITION_PLUME_GREY_DOWNWIND_NOT_GLOW (ArchSmall, walk save
IGNITION_0.1.0_WALK_LABELLED). Report: a big grass fire reads as an orange glow with little plume downwind.
- CAUSE (MOD, fixed at 7621b0cb): a fire-weather column's ground inflow is part of the one local vector, and the fire's
  own smoke rode it back to the fire centre. Read cellWindX and smokeHead on the fire's row: the wind is negative just
  downwind of the centre, the core reads 16 and the plume reads 0 five cells downwind. Smoke born in flame now carries
  a rising share (SmokeEmission.Rise) and rides the flow above every fire's inflow. Checks that go red for this reason:
  the offline case game_rules/fire_smoke_leaves_its_own_inflow and the live row sc_whole_fire:plume_carries_P2.
- The live rows smoke_follows_P1 and smoke_follows_P2 PASSED with the fault (north 0.026, 0.065, 0.010 against less
  east): a row that only orders two readings does not show that a plume exists. Read a share of the source's smoke.
- RULED OUT: the plume is there but painted too faint (the paint is the only fault). With fire weather switched off in
  the same save the plume read 0.50 seven cells downwind at tick 1400 (0.046 with it on): the smoke was not there.
- RULED OUT: the orange glow is the painted smoke. With the smoke paint switched off at the paused moment the picture
  kept its glow: the glow is the vanilla fire light. The paint lies under the lighting overlay, so smoke inside a
  fire's light, or under a red sky, takes the light's hue.
- RULED OUT as the repair: the ember law (1 / (1 + Loft) of a flight meets the surface flow). Loft over the burning
  cells read 0.1 to 0.76, so that share (0.57 to 0.9) leaves the inflow stronger than ordinary wind.
- SEEN, not changed (the look is the judge's and the owner's): full-strength grass smoke over ground read the same hue
  and saturation as the lit ground and 1.8 times as bright (smoke 0.535, 0.285, 0.141 against bare 0.286, 0.169,
  0.079 under a clear sky at tick 2600), so it reads as brighter ground more than as grey smoke.
- SITE: the Plumes station puts the tar source, the grass patch and both weather banks on one column (x 21). In the
  wind toward +x their lanes run side by side; after the turn north they stack in one lane, and a cell shows only its
  dominant material. Judge a grass-against-tar look before the turn. A source that must show its own material stands
  outside every larger plume (sc_whole_fire's tar source moved for this at 56218593).
- SITE: the stage and walk maps lie on the Rot. Its choking spores (RM_ToxicSpores) hit wild animals and colonists
  during a run (17 hits in 800 ticks, 3 on colonists). A bleeding animal or a hurt colonist there is not Ignition's.
- HARNESS (fixed at 843fa07a): the judge's live look stopped on a station with more than 200 things and voided every
  look on a paused game (it digested the bridge's per-call operation id).
"""
from __future__ import annotations

import argparse
from fnmatch import fnmatchcase
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SCENES_JSON = REPO / "design" / "concepts" / "Ignition" / "scenes.json"
ABOUT_XML = HERE / "About" / "About.xml"
CSPROJ = HERE / "Source" / "RimMandrake_Ignition.csproj"
KERNEL_DIR = HERE / "Source" / "Kernel"
SETTINGS_DATA_CS = KERNEL_DIR / "RM_IgnitionSettingsData.cs"
SETTINGS_UI_CS = HERE / "Source" / "RM_IgnitionSettings.cs"

# Ordered registry of all 19 scenes from design/concepts/Ignition/scenes.json:
# (scene_id, kind, bar_or_features, primary_setting_toggle)
SCENES = [
    ("sc_turning_wind", "acceptance", ("turning_wind",), "windEnabled"),
    ("sc_fire_edge", "acceptance", ("fire_edge",), "movingFireEnabled"),
    ("sc_embers", "acceptance", ("embers",), "movingFireEnabled"),
    ("sc_fire_weather", "acceptance", ("fire_weather",), "fireWeatherEnabled"),
    ("sc_fire_orders", "acceptance", ("fire_orders",), "fireOrdersEnabled"),
    ("sc_hot_wall", "acceptance", ("hot_wall",), "hotWallsEnabled"),
    ("sc_plumes", "acceptance", ("plumes",), "smokeAndVentilationEnabled"),
    ("sc_shelter", "acceptance", ("shelter",), "smokeAndVentilationEnabled"),
    ("sc_breathing", "acceptance", ("breathing",), "breathingAndEyesEnabled"),
    ("sc_cover", "acceptance", ("cover",), "smokeCoverEnabled"),
    ("sc_fan", "acceptance", ("fan",), "gasDriftAndFansEnabled"),
    ("sc_blast", "acceptance", ("blast",), "blastAftermathEnabled"),
    ("sc_ash", "acceptance", ("ash",), "ashEnabled"),
    ("sc_ash_storm", "acceptance", ("ash_storm",), "ashStormEnabled"),
    ("sc_each_effect_once", "acceptance", ("each_effect_once",), None),
    ("sc_foam_path_through_fire", "acceptance", ("foam_path_through_fire",), "foamPathEnabled"),
    ("sc_fire_sense", "acceptance", ("fire_sense",), "fireSenseEnabled"),
    ("sc_incoming_fire_upwind", "acceptance", ("incoming_fire_from_upwind",), "incomingFiresEnabled"),
    ("sc_fire_start_mark", "acceptance", ("fire_start_mark",), "fireStartMarkEnabled"),
    ("sc_black", "acceptance", ("black",), "movingFireEnabled"),
    ("sc_red_sun", "acceptance", ("red_sun",), "redSunEnabled"),
    ("sc_shimmer", "acceptance", ("shimmer",), "shimmerEnabled"),
    ("sc_settings", "acceptance", ("settings",), None),
    ("sc_whole_fire", "acceptance", ("whole_fire",), None),
]

# Expected major feature toggles (plan.md §Settings, save and load; all default ON but UI_DEFAULT_OFF).
EXPECTED_FEATURE_TOGGLES = (
    "windEnabled",
    "movingFireEnabled",
    "fireWeatherEnabled",
    "fireOrdersEnabled",
    "hotWallsEnabled",
    "smokeAndVentilationEnabled",
    "breathingAndEyesEnabled",
    "smokeCoverEnabled",
    "gasDriftAndFansEnabled",
    "blastAftermathEnabled",
    "ashEnabled",
    "redSunEnabled",
    "shimmerEnabled",
    "sootEnabled",
    "ashStormEnabled",
    "foamPathEnabled",
    "fireSenseEnabled",
    "mealBeforeFireDutyEnabled",
    "incomingFiresEnabled",
    "fireStartMarkEnabled",
    "embersEnabled",
)
# The one toggle a player starts with OFF, by the owner's word (2026-12-20: the fire-start mark "reads as a debug marker").
# Its RM_IgnitionSettingsData.cs default stays true, as for every toggle.
UI_DEFAULT_OFF = ("fireStartMarkEnabled",)

CRITERIA = [
    ("IG.sim", "L0", "Kept Python simulator passes (28/28 tests in design/specs/2026-12-01-ignition-engine-proof/sim)"),
    ("IG.tables", "L0", "All 5 kernel case tables match kept Python simulator (generate_case_tables.py --check)"),
    ("IG.kernels", "L0", "Pure C# kernel harness passes all 7 suites (wind, fire_edge, embers, plumes, rooms, contracts, settings)"),
    ("IG.static", "L0", "validation.py STATIC + --mock PASS (About.xml, 19 scenes, csproj, Verse-free kernels, settings parity)"),
    ("IG.build", "L1", "RimMandrake_Ignition.csproj builds cleanly on Windows/Archmagi (winbuild.py Ignition) with zero red errors on small list"),
    ("IG.scene_decisions", "L0", "Every scene's decision is green on a good game, red on the absent runtime and each plant (--scenes-offline)"),
    ("IG.scenes", "L2", "All 19 Stage-6 live scenes pass on Ignition small list via bridge"),
    ("IG.walk", "L4", "Owner walk (sc_whole_fire + early look) passes"),
]

_DATA_FIELD_RX = re.compile(r"public\s+(bool|float|int)\s+(\w+)\s*=\s*([^;]+);")
_UI_FIELD_RX = re.compile(r"public\s+static\s+(bool|float|int)\s+(\w+)\s*=\s*([^;]+);")
_SCRIBE_RX = re.compile(r'Scribe_Values\.Look\(\s*ref\s+(\w+)\s*,\s*"(\w+)"')
_FORBIDDEN_USING_RX = re.compile(r"^\s*using\s+(Verse|UnityEngine|RimWorld)\b", re.M)


def _camel(pascal: str) -> str:
    return pascal[0].lower() + pascal[1:] if pascal else pascal


def _compile_include_matches(path: list[str], pattern: list[str]) -> bool:
    for index, segment in enumerate(pattern):
        if segment == "**":
            return any(
                _compile_include_matches(path[depth:], pattern[index + 1:])
                for depth in range(index, len(path) + 1)
            )
        if index >= len(path) or not fnmatchcase(path[index], segment):
            return False
    return len(path) == len(pattern)


def static_checks() -> list[str]:
    findings: list[str] = []

    # 1. About.xml checks
    if not ABOUT_XML.is_file():
        findings.append(f"missing About.xml at {ABOUT_XML}")
    else:
        root = ET.parse(ABOUT_XML).getroot()
        pid = (root.findtext("packageId") or "").strip()
        name = (root.findtext("name") or "").strip()
        if pid != "mandrake.rm.ignition":
            findings.append(f"About.xml packageId={pid!r}, expected 'mandrake.rm.ignition'")
        if name != "Ignition: Fire & Air":
            findings.append(f"About.xml name={name!r}, expected 'Ignition: Fire & Air'")
        versions = [el.text.strip() for el in root.findall("./supportedVersions/li") if el.text]
        if "1.6" not in versions:
            findings.append(f"About.xml supportedVersions missing '1.6' (found {versions})")
        deps = {el.text.strip().lower() for el in root.findall("./modDependencies/li/packageId") if el.text}
        for req_dep in (
            "ludeon.rimworld",
            "ludeon.rimworld.royalty",
            "ludeon.rimworld.ideology",
            "ludeon.rimworld.biotech",
            "ludeon.rimworld.anomaly",
            "ludeon.rimworld.odyssey",
            "brrainz.harmony",
        ):
            if req_dep not in deps:
                findings.append(f"About.xml missing required dependency {req_dep}")
        # Pyrelands (composed into mandrake.rm.biomes) hard-depends on and loads after mandrake.rm.ignition;
        # Ignition finds Moving Dunes at runtime via reflection (RM_DunesAdapter) and must not create a cycle.
        if "mandrake.rm.biomes" in deps:
            findings.append("About.xml modDependencies must not name mandrake.rm.biomes (cycle with Pyrelands)")
        after = {
            el.text.strip().lower()
            for tag in ("loadAfter", "forceLoadAfter")
            for el in root.findall(f"./{tag}/li")
            if el.text
        }
        if "mandrake.rm.biomes" in after:
            findings.append("About.xml loadAfter must not name mandrake.rm.biomes (cycle with Pyrelands)")

    # 2. Scenes parity with design/concepts/Ignition/scenes.json
    if not SCENES_JSON.is_file():
        findings.append(f"missing scenes.json at {SCENES_JSON}")
    else:
        spec = json.loads(SCENES_JSON.read_text(encoding="utf-8"))
        spec_ids = [s["id"] for s in spec.get("scenes", [])]
        reg_ids = [s[0] for s in SCENES]
        missing_in_script = [sid for sid in spec_ids if sid not in reg_ids]
        extra_in_script = [sid for sid in reg_ids if sid not in spec_ids]
        if missing_in_script:
            findings.append(f"scenes.json scenes missing from validation.py: {missing_in_script}")
        if extra_in_script:
            findings.append(f"validation.py has unknown scenes not in scenes.json: {extra_in_script}")
        if len(reg_ids) != len(set(reg_ids)):
            findings.append("duplicate scene IDs in validation.py SCENES")

    # 3. Pure kernel isolation (no Verse/UnityEngine/RimWorld usings)
    kernel_files = sorted(KERNEL_DIR.glob("*.cs")) if KERNEL_DIR.is_dir() else []
    if len(kernel_files) < 6:
        findings.append(f"expected >= 6 pure kernel files in {KERNEL_DIR}, found {len(kernel_files)}")
    for kf in kernel_files:
        text = kf.read_text(encoding="utf-8")
        m = _FORBIDDEN_USING_RX.search(text)
        if m:
            findings.append(f"pure kernel {kf.name} imports forbidden namespace: {m.group(1)}")

    # 4. csproj Compile list covers all production Source/*.cs and Source/Kernel/*.cs
    if not CSPROJ.is_file():
        findings.append(f"missing csproj at {CSPROJ}")
    else:
        csproj_text = CSPROJ.read_text(encoding="utf-8")
        included = {
            m.replace("\\", "/")
            for m in re.findall(r'<Compile\s+Include="([^"]+)"', csproj_text)
        }
        prod_cs = []
        for cs in sorted((HERE / "Source").rglob("*.cs")):
            rel = cs.relative_to(HERE / "Source").as_posix()
            if rel.startswith(("SelfTest/", "obj/", "bin/")):
                continue
            prod_cs.append(rel)
        patterns = [p.split("/") for p in included if "*" in p or "?" in p]
        for rel in prod_cs:
            parts = rel.split("/")
            if rel not in included and not any(_compile_include_matches(parts, p) for p in patterns):
                findings.append(f"RimMandrake_Ignition.csproj missing <Compile Include=\"{rel}\" />")

    # 5. Settings parity between RM_IgnitionSettingsData.cs and RM_IgnitionSettings.cs
    if not SETTINGS_DATA_CS.is_file() or not SETTINGS_UI_CS.is_file():
        findings.append("missing settings source file(s)")
    else:
        data_text = SETTINGS_DATA_CS.read_text(encoding="utf-8")
        ui_text = SETTINGS_UI_CS.read_text(encoding="utf-8")
        data_fields = {_camel(m.group(2)): (m.group(1), m.group(3).strip()) for m in _DATA_FIELD_RX.finditer(data_text)}
        ui_fields = {m.group(2): (m.group(1), m.group(3).strip()) for m in _UI_FIELD_RX.finditer(ui_text)}
        scribed = {m.group(1): m.group(2) for m in _SCRIBE_RX.finditer(ui_text)}

        for toggle in EXPECTED_FEATURE_TOGGLES:
            if toggle not in data_fields:
                findings.append(f"RM_IgnitionSettingsData.cs missing toggle {toggle}")
            elif data_fields[toggle][1] != "true":
                findings.append(f"RM_IgnitionSettingsData.cs toggle {toggle} default is {data_fields[toggle][1]!r}, expected 'true'")
            if toggle not in ui_fields:
                findings.append(f"RM_IgnitionSettings.cs missing toggle {toggle}")
            else:
                want = "false" if toggle in UI_DEFAULT_OFF else "true"
                if ui_fields[toggle][1] != want:
                    findings.append(f"RM_IgnitionSettings.cs toggle {toggle} default is {ui_fields[toggle][1]!r}, expected {want!r}")
            if toggle not in scribed:
                findings.append(f"RM_IgnitionSettings.cs missing Scribe_Values.Look for {toggle}")

        for name, (ftype, _) in data_fields.items():
            if name not in ui_fields:
                findings.append(f"RM_IgnitionSettings.cs missing field {name} ({ftype}) from RM_IgnitionSettingsData")
            if name not in scribed:
                findings.append(f"RM_IgnitionSettings.cs missing Scribe_Values.Look for {name}")

        # Verify every scene's primary toggle exists
        for sid, _, _, toggle in SCENES:
            if toggle is not None and toggle not in ui_fields:
                findings.append(f"scene {sid} references unknown settings toggle {toggle}")

    return findings


def run_mock() -> int:
    spec = json.loads(SCENES_JSON.read_text(encoding="utf-8"))
    by_id = {s["id"]: s for s in spec.get("scenes", [])}
    missing = []
    staged = 0
    for sid, kind, reqs, toggle in SCENES:
        row = by_id.get(sid)
        if not row:
            missing.append(sid)
            continue
        if not row.get("action") or not row.get("expect") or not row.get("control"):
            missing.append(f"{sid}(incomplete spec)")
            continue
        staged += 1
        print(f"MOCK STAGE {sid:20s} kind={kind:11s} toggle={toggle or 'all':28s} reqs={','.join(reqs)}")

    if missing:
        print(f"MOCK: FAIL ({len(missing)} scene(s) failed: {missing})")
        return 1
    print(f"MOCK: PASS ({staged}/{len(SCENES)} scenes staged)")
    return 0


SCENES_DIR = HERE / "scenes"
SCENE_PY = REPO / "src" / "RimMandrake" / "Utils" / "scene.py"


def run_live_scene(scene_id: str, game: str | None = None, plant: str | None = None) -> int:
    """Run one scene module live through the scene library's acceptance runner."""
    import subprocess
    known = {s[0] for s in SCENES}
    if scene_id not in known:
        print(f"ERROR: unknown Ignition scene {scene_id!r}. Use --list-scenes to inspect registered scenes.")
        return 2
    script = SCENES_DIR / f"{scene_id}.py"
    if not script.is_file():
        print(f"ERROR: scene {scene_id} has no module {script.relative_to(REPO)}")
        return 2
    cmd = [sys.executable, str(SCENE_PY), "accept", str(script)]
    if plant:
        cmd += ["--plant", plant]
    if game:
        cmd += ["--game", game]
    print("RUN " + " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=str(REPO)).returncode


# The scenes.json entry points (validation.py::<scene id>): each runs its scene module live.
def sc_ash_storm(game=None, plant=None): return run_live_scene("sc_ash_storm", game, plant)
def sc_each_effect_once(game=None, plant=None): return run_live_scene("sc_each_effect_once", game, plant)
def sc_foam_path_through_fire(game=None, plant=None): return run_live_scene("sc_foam_path_through_fire", game, plant)
def sc_fire_sense(game=None, plant=None): return run_live_scene("sc_fire_sense", game, plant)
def sc_incoming_fire_upwind(game=None, plant=None): return run_live_scene("sc_incoming_fire_upwind", game, plant)
def sc_fire_start_mark(game=None, plant=None): return run_live_scene("sc_fire_start_mark", game, plant)
def sc_turning_wind(game=None, plant=None): return run_live_scene("sc_turning_wind", game, plant)
def sc_fire_edge(game=None, plant=None): return run_live_scene("sc_fire_edge", game, plant)
def sc_embers(game=None, plant=None): return run_live_scene("sc_embers", game, plant)
def sc_fire_weather(game=None, plant=None): return run_live_scene("sc_fire_weather", game, plant)
def sc_fire_orders(game=None, plant=None): return run_live_scene("sc_fire_orders", game, plant)
def sc_hot_wall(game=None, plant=None): return run_live_scene("sc_hot_wall", game, plant)
def sc_plumes(game=None, plant=None): return run_live_scene("sc_plumes", game, plant)
def sc_shelter(game=None, plant=None): return run_live_scene("sc_shelter", game, plant)
def sc_breathing(game=None, plant=None): return run_live_scene("sc_breathing", game, plant)
def sc_cover(game=None, plant=None): return run_live_scene("sc_cover", game, plant)
def sc_fan(game=None, plant=None): return run_live_scene("sc_fan", game, plant)
def sc_blast(game=None, plant=None): return run_live_scene("sc_blast", game, plant)
def sc_ash(game=None, plant=None): return run_live_scene("sc_ash", game, plant)
def sc_black(game=None, plant=None): return run_live_scene("sc_black", game, plant)
def sc_red_sun(game=None, plant=None): return run_live_scene("sc_red_sun", game, plant)
def sc_shimmer(game=None, plant=None): return run_live_scene("sc_shimmer", game, plant)
def sc_settings(game=None, plant=None): return run_live_scene("sc_settings", game, plant)
def sc_whole_fire(game=None, plant=None): return run_live_scene("sc_whole_fire", game, plant)


def run_scenes_offline() -> int:
    import subprocess
    return subprocess.run([sys.executable, str(HERE / "selftest_ignition_scenes.py")], cwd=str(REPO)).returncode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RimMandrake: Ignition first functional script")
    ap.add_argument("--static", action="store_true", help="run offline static validation (default)")
    ap.add_argument("--mock", action="store_true", help="stage every scene through offline mock driver")
    ap.add_argument("--scene", help="run a live scene module through scene.py accept")
    ap.add_argument("--game", help="the game a live scene runs on (ArchBig, ArchSmall, Steve1, Steve2); default the scene's own")
    ap.add_argument("--plant", help="the planted fault of a live scene (<feature>_off)")
    ap.add_argument("--scenes-offline", action="store_true", help="prove every scene's decision offline")
    ap.add_argument("--list-scenes", action="store_true", help="list all registered scenes")
    ap.add_argument("--criteria", action="store_true", help="print L0/L1/L2/L4 validation criteria")
    args = ap.parse_args(argv)

    if args.list_scenes:
        for sid, kind, reqs, toggle in SCENES:
            print(f"{sid}\t{kind}\t{','.join(reqs)}\t{toggle or 'all'}")
        return 0

    if args.criteria:
        for cid, level, text in CRITERIA:
            print(f"{cid} {level}: {text}")
        return 0

    if args.scene:
        return globals()[args.scene](args.game, args.plant) if args.scene in {s[0] for s in SCENES} else run_live_scene(args.scene)

    if args.scenes_offline:
        return run_scenes_offline()

    if args.mock:
        return run_mock()

    findings = static_checks()
    if findings:
        for f in findings:
            print(f"FINDING: {f}")
        print(f"STATIC: FAIL ({len(findings)} finding(s))")
        return 1
    print(f"STATIC: PASS (0 findings; {len(SCENES)} scenes, {len(EXPECTED_FEATURE_TOGGLES)} feature toggles checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
