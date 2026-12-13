#!/usr/bin/env python3
"""Damp ground round a pit comes from the one decider, and the walk station shows it (offline, no game, no dotnet).

Bar water_based_liquids_dampen_ground: "A player sees damp, darker ground round a pit of water or of slime and dry ground
round a pit of oil or fuel, and each one's inspect text says whether that liquid dampens the ground."

The sealed refusal of live look LOOK-FlowWorks-live_game-1-429df1 (judged 329c0086691e): at walk station 98 the ground
round the water pit and the slime pit was the same plain tan as round the chemfuel pit. Measured on ArchBig at 64 px a
cell: the only darkening was the 0.156-cell bank band (16% darker in the first 6 px, gone by 10 px), which reads as a
drop shadow. The damp ground he praised at station 25 ("Ooh! I see damp ground around station 25 pit") is the canal
film, about two squares of darker ground ("Damp ground: 0.99 cm water from a canal"). Two faults hid it:

  FILM_FED_BY_THE_ONE_DECIDER  RM_MapComponent_Sheet.FilmPass fed the film only from a dug square holding the map's water
                               (`e.FluidAt(c) == Water`): a second decider of "does this liquid dampen the ground",
                               beside RM_GroundSoak. A slime pit never made damp ground (station 25's slime canal has
                               none). Danger: a water-based liquid other than plain water shows dry ground, against his
                               words "The slimes should also do so"; and two deciders drift apart.
  FUEL_STAYS_DRY               the same feed takes no square whose liquid RM_GroundSoak says does not dampen (the filter
                               is the decider itself, not a list). Danger: a chemfuel or oil pit wets the ground.
  STATION_SHOWS_THE_FILM       walk_map.row_damp filled its three pits last and saved with no flow pulse after, so the
                               film never formed at station 98. The row advances the clock at least two pulses after its
                               fills, and runs with the rows that advance the clock first (TICK_ROWS: a swimmer placed
                               before a clock step drowns). Danger: the station he walks shows dry ground round every pit.
  CHEMFUEL_BANK_DRY            the pits stand far enough apart that the slime's film (RM_FilmMath.FullReachSquares) leaves
                               at least two squares of dry ground at the chemfuel pit (at a pitch of 5 the film lay against
                               its west edge), and the live scene reads the trace on the pits' own centres at that pitch.
                               Danger: the fuel pit looks damp on one side, or the scene reads bare ground and never decides.

Each check runs on the production source and on a planted copy of the source before the fix, which must fail (can-fail).

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_damp_film_feed.py [FLOWWORKS_DIR]
"""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PULSES_AFTER_FILL = 2          # danger: one pulse can land before the fills' own flow settles; two leave the film standing


def strip_comments(cs):
    cs = re.sub(r"/\*.*?\*/", "", cs, flags=re.S)
    return re.sub(r"//[^\n]*", "", cs)


def method_body(cs, name):
    """The brace-matched body of the first method `name(` in C# source with comments stripped, or None."""
    m = re.search(r"\b%s\s*\([^)]*\)\s*\{" % re.escape(name), cs)
    if not m:
        return None
    i, depth = m.end() - 1, 0
    for j in range(i, len(cs)):
        if cs[j] == "{":
            depth += 1
        elif cs[j] == "}":
            depth -= 1
            if depth == 0:
                return cs[i:j + 1]
    return None


def check_film_feed(sheet_cs):
    """-> [fault] for FilmPass's choice of the dug squares that feed the film."""
    body = method_body(strip_comments(sheet_cs), "FilmPass")
    if body is None:
        return ["FilmPass not found in RM_MapComponent_Sheet.cs"]
    faults = []
    m = re.search(r"foreach\s*\(\s*IntVec3\s+(\w+)\s+in\s+e\.ExcavatedCells\s*\)\s*\{(.*?)filmCanalCells\.Add", body, re.S)
    if not m:
        return ["FilmPass: no loop over e.ExcavatedCells that adds to filmCanalCells"]
    cell, choose = m.group(1), m.group(2)
    if re.search(r"FluidAt\(\s*%s\s*\)\s*==\s*Water\b" % cell, choose) or re.search(r"\bWater\s*==\s*\w+\.FluidAt", choose):
        faults.append("FILM_FED_BY_THE_ONE_DECIDER: FilmPass feeds the film only from the map's water (`FluidAt(%s) == Water`): "
                      "a slime pit makes no damp ground" % cell)
    if not re.search(r"RM_GroundSoak\.Dampens\(\s*\w+\.FluidAt\(\s*%s\s*\)" % cell, choose):
        faults.append("FUEL_STAYS_DRY / FILM_FED_BY_THE_ONE_DECIDER: FilmPass does not ask RM_GroundSoak.Dampens of the "
                      "square's own liquid before it feeds the film")
    if not re.search(r"WaterDlAt\(\s*%s\s*\)\s*>\s*0" % cell, choose):
        faults.append("FilmPass: a dug square feeds the film without holding any liquid")
    return faults


def _int(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, int) else None


def _consts(tree):
    """Module-level NAME = <int> of a parsed file."""
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and _int(n.value) is not None:
            out[n.targets[0].id] = _int(n.value)
    return out


def _arg(node, consts):
    v = _int(node)
    if v is None and isinstance(node, ast.Name):
        v = consts.get(node.id)
    return v or 0


def check_station(walk_py, pulse_ticks):
    """-> [fault] for walk_map.row_damp and the staging order."""
    tree = ast.parse(walk_py)
    consts = _consts(tree)
    faults = []
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "row_damp"), None)
    if fn is None:
        return ["walk_map.row_damp not found"]
    calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name) and n.func.value.id == "s"]
    calls.sort(key=lambda n: (n.lineno, n.col_offset))
    last_fill = max((n.lineno for n in calls if n.func.attr in ("fluid", "fill_m")), default=None)
    if last_fill is None:
        faults.append("row_damp fills no pit")
    after = sum(_arg(n.args[0], consts) for n in calls if n.func.attr == "ticks" and n.args and last_fill is not None
                and n.lineno > last_fill)
    if after < PULSES_AFTER_FILL * pulse_ticks:
        faults.append("STATION_SHOWS_THE_FILM: row_damp advances %d ticks after its last fill; the film needs %d pulses of %d "
                      "ticks to stand round the pits" % (after, PULSES_AFTER_FILL, pulse_ticks))
    tick_rows = next((n.value for n in tree.body if isinstance(n, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "TICK_ROWS" for t in n.targets)), None)
    names = [e.value for e in getattr(tick_rows, "elts", []) if isinstance(e, ast.Constant)]
    if "damp" not in names:
        faults.append("STATION_SHOWS_THE_FILM: row 'damp' advances the clock but is not in TICK_ROWS (staged after a swimmer "
                      "is placed, its ticks drown her)")
    return faults


def check_spacing(walk_py, scene_py, film_cs):
    """-> [fault] for the pits' spacing against the film's reach, and the live scene's centres at that spacing."""
    consts = _consts(ast.parse(walk_py))
    pitch = consts.get("DAMP_PITCH")
    m = re.search(r"const\s+int\s+FullReachSquares\s*=\s*(\d+)", film_cs)
    reach = int(m.group(1)) if m else 2
    fn = re.search(r"def row_damp\(.*?(?=\ndef )", walk_py, re.S)
    if pitch is None or not fn or "k * DAMP_PITCH" not in fn.group(0):
        return ["CHEMFUEL_BANK_DRY: row_damp spaces its pits by no DAMP_PITCH constant"]
    faults = []
    gap = pitch - 3
    if gap - reach < 2:
        faults.append("CHEMFUEL_BANK_DRY: pits %d apart leave %d squares of ground; the slime's film reaches %d, so %d dry at "
                      "the chemfuel pit (2 wanted)" % (pitch, gap, reach, max(0, gap - reach)))
    sc = _consts(ast.parse(scene_py))
    if sc.get("PITCH") != pitch:
        faults.append("CHEMFUEL_BANK_DRY: scene_water_based_damp.PITCH %r is not walk_map.DAMP_PITCH %r: the scene reads the "
                      "trace off the pits" % (sc.get("PITCH"), pitch))
    return faults


def pulse_default(mod_cs):
    m = re.search(r"public\s+static\s+float\s+pulseIntervalTicks\s*=\s*([0-9.]+)f", mod_cs)
    return int(float(m.group(1))) if m else 250


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def planted_before(sheet_cs, walk_py):
    """The source as it stood before the fix (the judged commit's choice and staging), for the can-fail run."""
    sheet = re.sub(r"if\s*\(\s*RM_GroundSoak\.Dampens\(\s*e\.FluidAt\(\s*c\s*\)[^\n]*",
                   "if (e.FluidAt(c) == Water && e.WaterDlAt(c) > 0)", sheet_cs, count=1)
    walk = re.sub(r"\n[ \t]*s\.ticks\(DAMP_SETTLE_TICKS\)", "", walk_py, count=1)
    walk = re.sub(r'("fountains"), "damp"\)', r"\1)", walk, count=1)
    walk = re.sub(r"(?m)^DAMP_PITCH = \d+", "DAMP_PITCH = 5", walk, count=1)
    return sheet, walk


def main(argv):
    root = os.path.abspath(argv[1]) if len(argv) > 1 else HERE
    sheet_cs = read(os.path.join(root, "Source", "Sheet", "RM_MapComponent_Sheet.cs"))
    walk_py = read(os.path.join(root, "northstar", "walk_map.py"))
    pulse = pulse_default(read(os.path.join(root, "Source", "RimMandrakeFlowWorksMod.cs")))
    scene_py = read(os.path.join(root, "northstar", "scene_water_based_damp.py"))
    film_cs = read(os.path.join(root, "Source", "RM_FilmMath.cs"))
    faults = check_film_feed(sheet_cs) + check_station(walk_py, pulse) + check_spacing(walk_py, scene_py, film_cs)
    for f in faults:
        print("FAIL " + f)
    if not faults:
        print("PASS FILM_FED_BY_THE_ONE_DECIDER, FUEL_STAYS_DRY: FilmPass feeds the film from a dug square only when "
              "RM_GroundSoak.Dampens its liquid")
        print("PASS STATION_SHOWS_THE_FILM: row_damp advances >= %d pulses (%d ticks) after its fills, in TICK_ROWS"
              % (PULSES_AFTER_FILL, PULSES_AFTER_FILL * pulse))
        print("PASS CHEMFUEL_BANK_DRY: the pits' spacing leaves dry ground at the chemfuel pit; the scene reads the pits")
        # can-fail: the source before the fix must fail every check
        sheet0, walk0 = planted_before(sheet_cs, walk_py)
        if sheet0 == sheet_cs or walk0 == walk_py:
            faults.append("CAN-FAIL: the planted copy of the source before the fix could not be made (the fix's text moved)")
        else:
            planted = check_film_feed(sheet0) + check_station(walk0, pulse) + check_spacing(walk0, scene_py, film_cs)
            for want in ("FILM_FED_BY_THE_ONE_DECIDER", "STATION_SHOWS_THE_FILM: row_damp", "not in TICK_ROWS",
                         "CHEMFUEL_BANK_DRY: pits 5 apart", "CHEMFUEL_BANK_DRY: scene_water_based_damp.PITCH"):
                if not any(want in p for p in planted):
                    faults.append("CAN-FAIL: the planted source before the fix passes %r" % want)
                    print("FAIL " + faults[-1])
            if not faults:
                print("PASS CAN-FAIL: the planted source before the fix fails %d checks" % len(planted))
    print("damp film feed: %s" % ("FAIL (%d)" % len(faults) if faults else "PASS"))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
