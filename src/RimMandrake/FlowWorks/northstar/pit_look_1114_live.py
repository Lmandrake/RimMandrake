"""Live bridge test for the owner's 2026-11-14 pit look fixes (RIMMANDRAKE_PROVE_UNDER_LIQUID_LAW_LIVE).

    python.exe pit_look_1114_live.py [--save SITTING_20261114_PIT_FIXES] [section ...]     sections: pour_labels pit_walk hot_tub pit_edge pit_floor (default: all;
                                                       pit_floor WRITES to station B2)

Read-only against the loaded save SITTING_20261114_PIT_FIXES (or any map with the same stations); each section prints
PASS/FAIL/UNMEASURED rows. The drowned-body cover (his 7b) is a picture with no state reader: it is decided by
his walk (LOOK_STAGE8), not here (RIMMANDRAKE_JUDGE_FLOWWORKS_DROWNED_BODY_COVER_BY_EYE). Status: UNRUN (written 2026-11-14 offline while the owner was in the game; run it with the bridge
held, after FlowWorks is deployed and the game restarted on the new DLL).
"""
import os
import re
import sys

# the Utils of THIS clone, never the read-only mirror on D: (a Windows python running the mirror's bridge client is
# not the lock holder's clone, and its changing calls are refused: visit 14, 2026-11-29)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Utils"))
import validation_core as V  # noqa: E402

B = V.Bridge()
ROWS = []


def row(name, ok, detail):
    ROWS.append((name, ok, detail))
    print("%-10s %-48s %s" % ("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED", name, str(detail)[:300]))


def static(type_, method, args=""):
    r = B.call("jawa/static_call", type=type_, method=method, args=args) or {}
    return r.get("result") if isinstance(r, dict) and "result" in r else r


def pour_labels():
    """His 9: every pour/drain amount shows metres on one tile; no Fill N wording."""
    for litres, want in (("100", "100 L (one tile 0.05 m deep)"), ("1000", "1 kL (one tile 0.5 m deep)"),
                         ("2048000", "2048 kL (one tile 1024 m deep)")):
        got = static("RimMandrake.FlowWorks.RM_GodLiquidMath", "StepLabel", litres)
        row("pour_label_" + litres, got == want if isinstance(got, str) else None, got)


def pit_walk():
    """His 1: a dry pit floor reads full speed (station A1, 4 m dry pit at 154,200; station C 0.5-4 m pits); B1 (2 m water)
    reads the swim/wading cost, never 4.2%. The walked step: CalculatedCostAt with prevCell on the same floor."""
    for cell in ("154,200", "167,199", "187,199", "180,188"):
        line = static("RimMandrake.FlowWorks.RM_Patch_MouseoverDepth", "ProofPitLabel", cell)
        ok = isinstance(line, str) and line.startswith("line=Pit") and "4.2%" not in line
        if cell != "180,188":
            ok = ok and "100%" in line
        row("pit_walk_readout_" + cell, ok if isinstance(line, str) else None, line)


def hot_tub():
    """His second 8: the geyser pit south of the B2 sign, filled with water: its vent and heated water say Hot tub. The
    G8 vent at 189,171 is the station south of B2 (geyser_pit_scene.PITS)."""
    b2 = "189,171"
    wet_b2 = False
    r = B.call("jawa/list_things", defName="SteamGeyser") or {}
    things = r.get("things") or []
    if not things:
        row("hot_tub_geyser_found", None, "no SteamGeyser listed: " + str(r)[:200])
        return
    for index, t in enumerate(things):
        cell = "%s,%s" % (t.get("x"), t.get("z"))
        if index >= 6 and cell != b2:  # Keep the original controls even if the B2 vent is listed later.
            continue
        line = static("RimMandrake.FlowWorks.RM_Patch_MouseoverDepth", "ProofPitLabel", cell)
        if isinstance(line, str) and line.startswith("line=Pit"):
            # a DRY geyser pit is not a tub (TubReadoutAt: an open pool's heated cells only): it must NOT say Hot tub
            # (Stage 6 visit 1, 2026-11-15: the dry G1/G8 pits read FAIL here while the readout was right)
            if "Water 0.00 m" in line:
                row("hot_tub_dry_pit_not_a_tub_" + cell, "ot tub" not in line, line)
            else:
                if cell == b2:
                    depth = re.search(r"Water (\d+(?:\.\d+)?) m", line)
                    if not depth or float(depth.group(1)) <= 0:
                        continue
                    wet_b2 = True
                row("hot_tub_readout_" + cell, "Hot tub" in line or "hot tub" in line, line)
    if not wet_b2:
        row("hot_tub_wet_B2", None, f"no wet geyser pit read at {b2} south of B2")


def pit_edge():
    """His 3: a butcher table (3x1) across A1's west edge (x150 is the first pit column) is refused with a plain reason; the
    same table wholly on A1's floor, and wholly on the ground, is accepted."""
    for arg, want in (("TableButcher;150;200;0", "REFUSED: Cannot hang over a pit edge"),
                      ("TableButcher;155;200;0", "ACCEPTED"), ("TableButcher;150;210;0", "ACCEPTED")):
        got = static("RimMandrake.FlowWorks.RM_PitEdgePlacement", "ProofPlace", arg)
        row("pit_edge_" + arg, got.startswith(want) if isinstance(got, str) else None, got)


def label(cell):
    return static("RimMandrake.FlowWorks.RM_Patch_MouseoverDepth", "ProofPitLabel", cell)


def pit_floor():
    """His 12 (fix half): WRITES on station B2 (dry 4 m pit x187-192 z186-191): lay a sandstone tile floor on 189,188, read
    the label (names the floor), set the pit to 1 m of water (floor named 'under the water'), drain it dry (floor back on top)."""
    GL = "RimMandrake.FlowWorks.RM_GodLiquid"
    B.call("jawa/set_terrain_batch", ops="TileSandstone:189,188,1,1")
    l0 = label("189,188")
    row("pit_floor_named_dry", isinstance(l0, str) and "Sandstone tile" in l0 and "under" not in l0, l0)
    r = static(GL, "SetLevel", "189,188|RM_Fluid_Water|1.0")
    l1 = label("189,188")
    row("pit_floor_named_sunk", isinstance(l1, str) and "Sandstone tile under the water" in l1, [r, l1])
    r = static(GL, "DrainAll", "189,188")
    l2 = label("189,188")
    row("pit_floor_back_after_drain", isinstance(l2, str) and "Sandstone tile" in l2 and "under" not in l2, [r, l2])


SECTIONS = {"pour_labels": pour_labels, "pit_walk": pit_walk, "hot_tub": hot_tub, "pit_edge": pit_edge, "pit_floor": pit_floor}

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--save" in args:       # the stations are fixed squares of this save: load it first (scene walk 2026-12-15)
        i = args.index("--save")
        save_name, args = args[i + 1], args[:i] + args[i + 2:]
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import walk_save
        got = walk_save.load(lambda t, a: B.call(t, **a), save_name)
        print("save %s: %s" % (save_name, got))
        if got["problem"]:
            row("walk_save_loaded", None, got)
            sys.exit(2)
    for name in (args or list(SECTIONS)):
        SECTIONS[name]()
    bad = [r for r in ROWS if r[1] is not True]
    print("%d/%d PASS" % (len(ROWS) - len(bad), len(ROWS)))
    # 1 only for a FAIL; a row that could not look (None) or no row at all is UNMEASURED, exit 2 (never FAIL)
    sys.exit(1 if any(r[1] is False for r in ROWS) else (2 if bad or not ROWS else 0))
