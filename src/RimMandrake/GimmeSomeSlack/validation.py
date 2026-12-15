"""validation.py -- Gimme Some Slack functional script (debug_process.md section 2), phase 1a.

Walk: design/validation_walks/RimMandrake/GimmeSomeSlack.md (## must be true lines M1..M9).
Design: design/RimMandrake/messy_conduit_design_2026-10-02.md (section 5 "First functional script").

    python3    src/RimMandrake/GimmeSomeSlack/validation.py                 # offline tier, 0 ticks
    python.exe src/RimMandrake/GimmeSomeSlack/validation.py --live --fresh-map   # gimmesomeslack tier, bridge held
    python.exe src/RimMandrake/GimmeSomeSlack/validation.py --save-load NAME     # save a NEW file for --removal-check (after --live)
    python.exe src/RimMandrake/GimmeSomeSlack/validation.py --triplet            # live/load/reload arms (after --live)
    python.exe src/RimMandrake/GimmeSomeSlack/validation.py --removal-check NAME # M9: a tier WITHOUT the mod (e.g. flowworks)
    python.exe src/RimMandrake/Utils/modcheck/cli.py run GimmeSomeSlack           # the same checks as a modcheck suite

MODCHECK SUITE (module-level `suite`, 2026-10-03). The standalone modes above and the suite run the SAME
functions; the CLI is a thin wrapper. Every standalone row becomes one component of the same id (FAIL raises;
UNMEASURED/UNBUILT/UNCOVERED read UNMEASURED, never PASS).
  * chain `offline_O1_O5`: run_offline(). Under python.exe (no numpy) it runs in WSL python3 via `--rows-json -`.
  * chain `live_battery`: live_battery() on the runner's map and Session. The scene is built around the runner's
    anchor (clamped inside the map), every tick goes through t.wait_ticks (clockgate + detector sweeps when the
    run is situational), the runner's map stands in for L0 (--fresh-map), and the SITE rect is destroyed at the end.
  Separate lanes, NOT chains, and why:
  * --save-load: it loads a save, which replaces the map the runner's Session, anchor, fixture ledger and
    bland-world proof belong to; every later chain would run on a map the runner did not prepare.
  * M9 --removal-check: needs a cold load onto a mod list WITHOUT this mod; a suite runs inside one list.
  * northstar_matrix/run_live.py: places 100 scenes over an absolute 226x100 REGION with map-wide clears
    (non-colonists destroyed, weather/clock pinned), which the anchor/teardown model and the bland world cannot
    contain; it reads a spec JSON precomputed by design_spec.py (numpy, absent under python.exe); ~26 min wall.

--save-load: save as a NEW name with the Saves folder stat'd before/after (only NAME.rws may
appear, nothing else may change), assert the save holds nothing of ours, load it. (Bar M4, cord polylines identical
after load, was STRUCK by the owner 2026-10-22.) M9 (--removal-check): load_game NAME with
ignoreModCompatibility on a list without the mod, step 60 ticks, no warning+ log entry or Player.log line may
name the mod. Batch: --live, then --save-load, then ONE cold load onto the other tier for --removal-check.

Offline tier: O1 mod files (About, csproj Compile list == every Source/*.cs outside SelfTest, DLL +
.srchash, textures, the transparent conduit PNG all-zero), O2 settings defaults == shipped table,
O3 C# core SelfTest against the Python oracle (selftest_gimmesomeslack.py) + its --probe (a planted
mismatch must turn every scene red), O4 the Python oracle's own selftest.

Live tier (one fresh quicktest map, ~270 ticks total): a battery, a 9x7 walled room with a door,
a conduit run through the doorway and into the room, a branch, a lamp, a run INTO the east wall,
and a far-away isolated conduit run for the local-invalidation check. State is read through
GimmeSomeSlackProbe (written and read with the existing jawa/mod_settings_field tool; the mod's map
component answers on its next frame), never from screenshots.

LEARNED (seed; each line is a check below, not prose only):
  * Station 47 (2026-12-01): the old footprint check passed both pumps at 0.131 cell from a corner, even
    though the cords met a pipe arm inside the cell (gap 0.001). The trace first blamed Unbend. The fixer
    ruled it out: SeatPlugTails followed the cardinal Snap4 plug axis. The corner branch of IntoArt and the
    diagonal EndDecor plug seat the tail between arms. DLL mismatch, a missing Corners declaration and stale
    saved cords were proposed but not tested as separate causes. The O3 check "corners, inside" caught 12/12
    old lays. The arm-gap read on ArchSmall measured 0.121 on both fixed pumps, and the owner passed 47.
    Reads: /mnt/d/ClaudeWork/rimmandrake/testpilot_gss_47_48/{su_red.txt,su_fix4.txt,armgap_old.json,armgap_fix.txt}.
    The staged live_probes/cord_entry_pump_live.py command with its heater control is UNRUN on this fix.
  * HARNESS (lane F 2026-10-02): a fresh map can put a SteamGeyser inside the scene; the clear's destroy_batch then
    logs a red "Tried to destroy non-destroyable thing" that Z_log_budget charged to the mod. Counted separately now.
  * Power nets and connector hookups are made on the next TICK (PowerNetManager in MapPreTick), so
    every build is followed by step_game_ticks 2 before a census; a census on a paused fresh build
    sees no nets and every cord edge reads "without net".
  * A spawned battery is EMPTY and an empty battery is not an active power source: battery_set
    setPct 1 makes the net live, setPct 0 makes it dead (the source-off negative, M8).
  * Run 1 (2026-10-02) FAILED M1_node_census with the MOD right and the SCENE wrong: the lamp hooked
    onto the main run, so the 2-cell branch was a needless spur (design 8.7.5, pruned into a loop) and
    the into-wall run touched the main run only diagonally (a separate dead net). Scene fixed; the
    census row now also requires a wall terminal on the LIVE net.
  * Run 2: layerVerts 0 and overlayConnectorVerts 0 with every graph row green -- the camera was
    elsewhere and off-screen sections never regenerate. The script now frames the scene first.
  * First screenshots (run 3): every decal (plug, junction, grommet, frayed end) printed but at a third
    of a cell they read as specks; the art fills ~60% of its canvas. Scales doubled; M1c counts them.
  * HARNESS: status.mod_hash takes the mod DIRECTORY (a bare "GimmeSomeSlack" hashed nothing:
    e3b0c442...), and results must land in northstar/ (excluded from the hash) or each run's own
    output makes the next record STALE.
  * Live pass 2 (2026-10-02), two MOD defects found by the new modes and fixed in RM_MapComponent_CordGraph.cs:
    (1) M4 FAILED: after a load the graph had 8 edges but 0 laid pieces -- no cords on ANY loaded save. Log:
    "Could not regenerate layer SectionLayer_RM_MessyCords: NRE at MapDrawer.MapMeshDirty". MapDrawer.
    RegenerateEverythingNow creates its Sections one by one inside the regen loop, so dirtying a later section
    hit a null slot, and pieces were published after the dirty loop so the throw lost them. A fresh quicktest
    map never shows it (no conduit exists at its first regenerate) -- only a load does.
    (2) M9 FAILED: the save held <li Class="RimMandrake.GimmeSomeSlack.RM_MapComponent_CordGraph" /> (every
    MapComponent is written, ExposeData or not); a mod-less load logged "Could not find class ..." + "Can't load
    abstract class Verse.MapComponent". Fixed by keeping the component out of Map.ExposeComponents while saving.
    Both re-proven: M4 PASS (hash d957f9fa758583d6 before == after), M9 PASS (0 errors naming the mod).
  * The same scene on two different fresh quicktest maps gave the same geometry hash (d957f9fa758583d6).
  * HARNESS: modset_builder --apply writes its "before" backup per tier name, so swapping A->B->A overwrites
    the earlier backup of the same name; the pre-pass list is whatever tier you swap back to by name.
  * HARNESS: sparks are flecks thrown on ticks, so a paused screenshot never shows them (look, do not hunt).
  * Phase 1b lane A (2026-10-02): frame_cell_rect moves the camera but KEEPS the zoom, so after the far-zoom LOD
    read the camera stayed Furthest and every later read/screenshot was far (B8 FAILED in harness, fixed by
    set_camera_zoom back). screenshot_cell_rect does NOT capture per-frame Graphics.DrawMesh draws (selection
    highlight, whip, sway): the highlight was on screen (OS capture) yet absent from the cell-rect capture.
    The first highlight material tinted the near-black strand texture and stayed near-black; it is now a warm
    band on a white texture.
  * Lane C art styles (2026-10-02): ST1-ST5 run inside --live (after the 1b block); --style-shots repeats them on the
    current map with a screenshot per style. A style switch is set:style=X (Apply rebuilds the materials and regenerates
    every map mesh); ST2 proves the PRINTED section meshes carry only that style's strands, not just the material table.
    The settings round trip (ST4) writes the real Config/Mod_GimmeSomeSlack_GimmeSomeSlackMod.xml; when that file did not
    exist before a session, delete it afterwards. At ~26 px/cell Star Wars reads as Jawa and Cybertek as dull grey-green
    (look, README), which no state row can catch.
  * RimWorld 1.7 sitting (2026-12-04, ArchBig 1.7.5028, item RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN): the cords
    drew flat because 1.7's ShaderDef Transparent declares `_MainTex` wrap Clamp, which overrides a texture's wrapMode (1.7 UnityStubs
    Material.CurrentShaderDeclaresWrap): every strand sampled its picture's last column. Checks: C# T_RIBBON_NEVER_WRAPS_OFFLINE,
    live_probes/cord_texture_capture.py (red on the old build, green on the fix). The holes and the Modern outlets were gone because the
    Patches mod's South-draws-front (on the joint sitting list, not on the 1.6 walk list) prints walls up to BuildingOnTop + 0.30, over
    the face pieces at BuildingOnTop - 0.02. Checks: C# T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE, live_probes/wall_face_over_wall_live.py.
    Wiring of both: selftest_gss_cords_draw_on_one_seven.py. Live traps met: 1.7 does not render while its window is minimized, so every
    bridge capture times out (restore the window with ShowWindowAsync SW_SHOWNOACTIVATE: no focus taken); rootSize 0 keeps the current
    camera zoom (a loaded save starts far out, 23 px a cell, where no cord band can be seen); 1.7 has no TPS sampler in JawaBench, so the
    companion cannot name the loaded save and refuses every test-only tool (the GimmeSomeSlackProbe mailbox included); plain field reads
    (jawa/mod_settings_field get, list) and jawa/cell_draw_census still answer; the census prints y to 4 decimals, too coarse for the
    LayerTie (4e-5) steps of South-draws-front.
RULED OUT (2026-12-04 1.7 sitting): a changed render queue on 1.7 (CordMaterials reads 2899/2900/2901/2903 as on 1.6); the far-zoom LOD
    strand (Steve1, lod off, still flat); the v axis landing on a flat row (the flat cord kept its shading across its width); the station 3
    cord angle off the switch stump as a 1.7 fault (the 1.6 walk capture shows the same cord path; it is inside the bar's 12 degrees).
"""
import glob
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
# budget: danger=a hung selftest or art check holds the offline gate, and the game of a live run, for ever; evidence=none
# recorded, a hang guard only; longest=533s (selftest_gimmesomeslack.py on Archmagi; on SteveDesktop it ran past the old
# 600 s in 4 jobs of 2026-11-24 and made 196 rows UNMEASURED: RIMMANDRAKE_RAISE_SLACK_GATE_DEADLINE_SIXTY_SECONDS_FROM_ITS_RUN)
OFFLINE_CALL_S = 6000
# budget: danger=a hung WSL hop holds the bridge-side gate for ever; it wraps every OFFLINE_CALL_S call of the tier, so it
# is twice that guard and never cuts a slow, live call first; longest=473s (the whole offline tier, Archmagi, 2026-11-27)
OFFLINE_TIER_S = 2 * OFFLINE_CALL_S
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)
from modcheck import Suite, ExpectationFailed  # noqa: E402
# mod-neutral support lives in Utils/validation_core.py since the hose port (shared with FlowWorks' hose harness)
import validation_core as VC  # noqa: E402
from validation_core import Row, row, perimeter, ops, _saves_stat, _wait_saved, _wait_playing  # noqa: E402,F401

MOD = "GimmeSomeSlack"
PKG = "mandrake.rm.gimmesomeslack"
TIER = "gimmesomeslack"
PROBE = "RimMandrake.GimmeSomeSlack.GimmeSomeSlackProbe"
SETTINGS = "RimMandrake.GimmeSomeSlack.GimmeSomeSlackSettings"
TRANSPARENT = "RimMandrake/GimmeSomeSlack/ConduitTransparent"

SHIPPED = {"enabled": "true", "style": "CordStyle.StarWarsJawa", "slack": "1f", "loopBudget": "16f",
           "cordsPerConnection": "1", "tangles": "true", "needlessLoops": "true", "diveThrough": "true", "slideUnder": "true", "breakReadout": "true",
           "sparkIntensity": "1f", "hideHookupWires": "true", "debugDraw": "false",
           # phase 1b lane A
           "tangleMin": "9", "whip": "true", "sparksOnlyOverlay": "false",
           "maxSparkingEnds": "24", "highlight": "true", "switchLight": "true", "lod": "true",
           # lane C art styles
           "extCordColorMode": "ExtCordColorMode.Mixed", "extCordColor": "0"}

# The UNBUILT/UNCOVERED placeholder rows (U_motion_look, U_style_missing_art, M9_remove_mod_clean) are
# GONE (owner 2026-10-05 densification, design/RimMandrake/gimmesomeslack_verification_consolidation_2026-10-05.md
# section 2 "Core" + section 7 items 3-4): the two U looks are taste and live on the human review sheet as notes
# (human_review.py), M9 is the walk's extended E1 (paused by the owner).

# SHARED (set by proof_all.py): one session, one map. The per-script harness/site rows collapse into proof_all's
# P1-P3 (doc section 2 "Harness/site rows"): a harness row is then written only when it is NOT PASS (a fault still
# surfaces under its own id; a green one becomes a site note), and per-script log budgets / determinism / save rows
# are proof_all's session rows (Z, D1/D2, SL1-SL4).
SHARED = False
SITE_NOTES = []


def m5_verdict(changed, gone, far_keys, last_planned, build_resp):
    """M5 (review 9.3): local invalidation needs the far run to HAVE changed (else a build that did nothing passes), the
    build to have succeeded, and nothing outside the far run to have changed."""
    if not (build_resp or {}).get("success"):
        return False
    if not far_keys:
        return False
    return not [k for k in list(changed) + list(gone) if k not in far_keys] and (last_planned or 0) <= 2


_PLOG_BAD = ("error", "exception", "failed", "could not", "cannot", "stack trace", "nullreference")


def m9_bad_log_lines(plog):
    """M9 (review 9.2): Player.log lines naming the mod that read as failures. The row once passed on bridge errors alone
    and ignored the log the mod's own load errors land in."""
    return [ln for ln in plog or [] if any(w in ln.lower() for w in _PLOG_BAD)]


OFF_SITE_RECTS = []      # scenes built OUTSIDE SITE (B4d's powered stub ~70 cells away); SITE's teardown never reached them


def clear_off_site(call):
    """Destroy every registered off-SITE scene (review 9.8: the stub was left standing when a row threw before its own
    teardown, and the finally cleared SITE only). Returns the rects it tried."""
    done = []
    while OFF_SITE_RECTS:
        r = OFF_SITE_RECTS.pop()
        done.append(r)
        try:
            call("jawa/destroy_batch", rects=r, categories="All")
        except Exception:                    # noqa: BLE001 - best effort, the rest still go
            pass
    return done


def hrow(rows, rid, status, cls, detail):
    """A harness/site row: a row of its own standalone; in SHARED mode only when it is not PASS."""
    if SHARED and status == "PASS":
        SITE_NOTES.append({"id": rid, "detail": detail})
        return
    row(rows, rid, status, cls, detail)


SAVES = VC.SAVES
PLAYER_LOG = VC.PLAYER_LOG
MOD_MARKERS = ("GimmeSomeSlack", "RM_MessyCords", "CordGraph", "ConduitTransparent")




# ============================================================================ offline
def o1_files(rows):
    probs = []
    about = open(os.path.join(HERE, "About", "About.xml"), encoding="utf-8").read()
    if "<packageId>%s</packageId>" % PKG not in about:
        probs.append("About packageId")
    if "brrainz.harmony" not in about:
        probs.append("About lacks Harmony dependency")
    csproj = open(os.path.join(HERE, "Source", "RimMandrake_GimmeSomeSlack.csproj"), encoding="utf-8").read()
    srcs = sorted(os.path.relpath(p, os.path.join(HERE, "Source")).replace("/", "\\")
                  for p in glob.glob(os.path.join(HERE, "Source", "**", "*.cs"), recursive=True)
                  if "SelfTest" not in p and "/obj/" not in p and "/bin/" not in p)
    missing = [s for s in srcs if '<Compile Include="%s" />' % s not in csproj]
    if missing:
        probs.append("csproj misses Compile lines (they would compile into nothing): %s" % missing)
    dll = os.path.join(HERE, "Assemblies", "RimMandrakeGimmeSomeSlack.dll")
    if not (os.path.exists(dll) and os.path.exists(dll + ".srchash")):
        probs.append("DLL or .srchash missing")
    tex = os.path.join(HERE, "Textures", "RimMandrake", "GimmeSomeSlack")
    want = ["ConduitTransparent", "Strand_Jawa", "StrandShadow", "Plug", "Junction_Tape", "Junction_Tin",
            "StubWall", "StubRock", "PowerStrip", "EndFrayed_Dead", "EndFrayed_Live"]
    gone = [w for w in want if not os.path.exists(os.path.join(tex, w + ".png"))]
    if gone:
        probs.append("textures missing: %s" % gone)
    try:
        from PIL import Image
        im = Image.open(os.path.join(tex, "ConduitTransparent.png")).convert("RGBA")
        if any(hi != 0 for _, hi in im.getextrema()):
            probs.append("ConduitTransparent.png is not all-zero: %s" % (im.getextrema(),))
    except Exception as ex:  # noqa: BLE001
        probs.append("transparent PNG unreadable: %s" % ex)
    row(rows, "O1_mod_files", "PASS" if not probs else "FAIL", "MOD", probs or "%d sources compiled, %d textures" % (len(srcs), len(want)))


def o2_defaults(rows):
    src = open(os.path.join(HERE, "Source", "GimmeSomeSlackMod.cs"), encoding="utf-8").read()
    bad = []
    for f, v in SHIPPED.items():
        needle = " %s = %s;" % (f, v)
        if needle not in src:
            bad.append("%s != %s" % (f, v))
    row(rows, "O2_settings_defaults", "PASS" if not bad else "FAIL", "MOD", bad or "%d defaults match the shipped table" % len(SHIPPED))


def o3_csharp_selftest(rows):
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_gimmesomeslack.py")], capture_output=True, text=True,
                       timeout=OFFLINE_CALL_S)
    tail = [ln for ln in r.stdout.splitlines() if "checks passed" in ln or ln.startswith("FAIL")]
    row(rows, "O3_core_selftest", "PASS" if r.returncode == 0 else "FAIL", "MOD", tail[-6:] or r.stderr[-300:])
    r2 = subprocess.run([sys.executable, os.path.join(HERE, "selftest_gimmesomeslack.py"), "--probe", "--no-export"],
                        capture_output=True, text=True, timeout=OFFLINE_CALL_S)
    pl = [ln for ln in r2.stdout.splitlines() if ln.startswith("PROBE")]
    row(rows, "O3n_selftest_can_fail", "PASS" if r2.returncode == 0 and pl else "FAIL", "HARNESS", pl or r2.stdout[-300:])


def o4_oracle(rows):
    r = subprocess.run([sys.executable, os.path.join(UTILS, "mockups", "messy_conduit", "selftest.py")],
                       capture_output=True, text=True, timeout=OFFLINE_CALL_S)
    last = (r.stdout.strip().splitlines() or ["?"])[-1]
    row(rows, "O4_python_oracle", "PASS" if r.returncode == 0 else "FAIL", "HARNESS", last)


# ---------------------------------------------------------------- lane C: art styles (offline)
# Every style's required PNGs (paths relative to Textures/RimMandrake/GimmeSomeSlack), canvas, and kind. Wired by
# src/RimMandrake/Utils/mockups/messy_conduit/wire_style_art.py; slots not listed fall back to the Jawa root set.
STYLE_FILES = {
    "StarWarsJawa": ["Strand_Jawa", "Strand_ScrapTaped", "Junction_Tape", "Junction_Tin", "Plug", "StubWall", "StubRock", "EndFrayed_Dead"],
    "Cybertek": ["Styles/Cybertek/" + n for n in ("Strand", "Junction_T", "Junction_X", "Plug", "StubWall", "StubRock", "EndFrayed_Dead")],
    "ExtensionCord": ["Styles/ExtCord/Strand_" + c for c in ("Orange", "Green", "Brown", "Yellow", "Blue")] +
                     ["Styles/ExtCord/" + n for n in ("Junction_T", "Junction_X", "Plug", "StubWall", "StubRock", "EndFrayed_Dead")],
    "StarWars": ["Styles/StarWars/Strand_" + v for v in ("BlackRubber", "CorrugatedSteel", "CoiledBlack")] +
                ["Styles/StarWars/" + n for n in ("Junction_T", "Junction_X", "Plug", "StubWall", "StubRock", "EndFrayed_Dead")],
}
SHARED_FILES = ["StrandShadow", "SparkGlow", "EndFrayed_Live", "PowerStrip", "Aerial/AerialMast", "Aerial/AerialMastTop",
                "Aerial/AerialLampMast", "Aerial/AerialLampMastTop", "Aerial/WallBracket", "Aerial/TapClamp", "Aerial/SpanShadow"]
# (the staged hose art moved with the hose to FlowWorks: FlowWorks/validation_hose_offline.py HO5)
# owner review round 1 (2026-10-04): the margin-safe switch (B3) and the extension-cord pieces in every cord colour (B14)
SHARED_FILES += ["PowerSwitch", "PowerSwitch_Off"]
STYLE_FILES["ExtensionCord"] += ["Styles/ExtCord/%s/%s" % (c, n) for c in ("Green", "Brown", "Yellow", "Blue")
                                 for n in ("Plug", "Junction_T", "Junction_X", "StubWall", "StubRock", "EndFrayed_Dead")]
# ST1: the Jawa root slots no other family draws (selftest_gss_review_leftovers keeps it so). CableTie came with the approved
# look (2026-11-09) in Jawa art only. EndFrayed_Live was taken off on 2026-11-12: every family draws its own.
def _with_gss_frames(head, text, n=2):
    """`head` plus the first n stack lines of `text` naming GimmeSomeSlack (L2's evidence of where the error came from)."""
    frames = [ln.strip()[:200] for ln in text.splitlines() if "GimmeSomeSlack" in ln and ln.strip().startswith("at ")][:n]
    return head + "".join("  @ " + f for f in frames if f not in head)


ALLOWED_FALLBACKS = {"CableTie", "PowerStrip", "PowerStripDark"}


def _canvas_for(rel):
    n = rel.split("/")[-1]
    if n == "Strand_ScrapTaped":
        return (1024, 32)          # pass 12: a 2.56-cell repeat; the ribbon's repeat follows the texture's aspect (CordMaterials.Aspect)
    if n.startswith("Strand") or n in ("SpanShadow", "SpanWire"):
        return (128, 32)
    if n == "TapClamp":
        return (256, 256)          # art r5 (9245c831b): "256 px tap clamps"
    if n in ("EndFrayed_Dead", "EndFrayed_Live", "SparkGlow"):
        return (64, 64)
    if n == "PowerStrip":
        return (256, 128)          # owner-approved cord look (b05e9ce45d): authored at 4x, still 2:1 (DecalAspect 0.5; O7 A19 checks the ratio)
    if n in ("AerialMast", "AerialLampMast"):
        return (128, 256)
    return (128, 128)


def png_sanity(rel):
    """None if the PNG is sane, else why: RGBA, exact canvas, real transparency, not empty, not magenta; a strip
    (Strand*, SpanShadow) must tile: edge-column diff <= max(1.5 x mean adjacent diff, +4)."""
    from PIL import Image
    import numpy as np
    p = os.path.join(HERE, "Textures", "RimMandrake", "GimmeSomeSlack", rel + ".png")
    if not os.path.exists(p):
        return "missing"
    im = Image.open(p)
    if im.mode != "RGBA":
        return "mode %s" % im.mode
    want = _canvas_for(rel)
    if im.size != want:
        return "size %s != %s" % (im.size, want)
    a = np.asarray(im).astype(np.float32)
    al = a[:, :, 3]
    if (al > 8).mean() < 0.01:
        return "empty"
    if (al < 8).mean() < 0.02 and not rel.split("/")[-1].startswith("Strand"):
        return "no transparency"
    vis = a[al > 128][:, :3]
    if len(vis) and ((vis[:, 0] > 200) & (vis[:, 1] < 60) & (vis[:, 2] > 200)).mean() > 0.2:
        return "magenta"
    n = rel.split("/")[-1]
    if n.startswith("Strand") or n == "SpanShadow":
        pm = np.concatenate([a[:, :, :3] * (a[:, :, 3:4] / 255.0), a[:, :, 3:4]], axis=2)
        edge = float(np.abs(pm[:, 0] - pm[:, -1]).mean())
        adj = float(np.abs(np.diff(pm, axis=1)).mean())
        if edge > max(1.5 * adj, adj + 4.0):
            return "seam %.1f vs adjacent %.1f" % (edge, adj)
    return None


def o5_style_art(rows):
    probs = {}
    n = 0
    for style, files in STYLE_FILES.items():
        for rel in files:
            n += 1
            why = png_sanity(rel)
            if why:
                probs.setdefault(style, []).append("%s: %s" % (rel, why))
    for rel in SHARED_FILES:
        n += 1
        why = png_sanity(rel)
        if why:
            probs.setdefault("shared", []).append("%s: %s" % (rel, why))
    # the sanity check must be able to fail: a planted magenta strip and a seam-broken strip are refused
    import tempfile
    from PIL import Image
    import numpy as np
    plant = np.zeros((32, 128, 4), np.uint8)
    plant[8:24, :, :] = (255, 0, 255, 255)
    seam = np.zeros((32, 128, 4), np.uint8)
    seam[8:24, :64] = (20, 20, 20, 255)
    seam[8:24, 64:] = (220, 220, 220, 255)
    tdir = os.path.join(HERE, "Textures", "RimMandrake", "GimmeSomeSlack", "_o5probe")
    can_fail = False
    try:
        os.makedirs(tdir, exist_ok=True)
        Image.fromarray(plant).save(os.path.join(tdir, "Strand_magenta.png"))
        Image.fromarray(seam).save(os.path.join(tdir, "Strand_seam.png"))
        can_fail = png_sanity("_o5probe/Strand_magenta") == "magenta" and (png_sanity("_o5probe/Strand_seam") or "").startswith("seam")
    finally:
        import shutil
        shutil.rmtree(tdir, ignore_errors=True)
    row(rows, "O5_style_art_sane", "PASS" if not probs and can_fail else "FAIL", "MOD",
        probs or "%d PNGs sane (4 styles + shared/aerial); planted magenta+seam refused=%s" % (n, can_fail))


def _band_px(path, xs=(10, 20)):
    from PIL import Image
    a = Image.open(path).convert("RGBA").getchannel("A")
    return max(sum(1 for y in range(a.size[1]) if a.getpixel((x, y)) > 128) for x in xs)


OWNER_WORDS = ("fire hoses they use", "firehose is shown as going OVER")   # the owner's words, quoted verbatim


def visible_fire_hose(paths):
    """Case-insensitive 'fire hose' / 'firehose' / 'fire-hose' hits in player- or reviewer-visible text (B20): every line
    of the given files except C#/Python identifiers. Returns [(path, line_no, text)]."""
    import re
    rx = re.compile(r"fire[\s_-]?hoses?", re.I)
    hits = []
    for p in paths:
        try:
            lines = open(p, encoding="utf-8").read().splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for i, ln in enumerate(lines, 1):
            if any(q in ln for q in OWNER_WORDS):
                continue                         # the owner's verbatim words are quoted, never reworded
            for m in rx.finditer(ln):
                pre, post = ln[m.start() - 1:m.start()], ln[m.end():m.end() + 1]
                if "_" in m.group(0) or (pre and (pre.isalnum() or pre == "_")) or (post and (post.isalnum() or post == "_")):
                    continue                     # an identifier (FireHosesMod, fire_hose_x), not text
                hits.append((os.path.relpath(p, REPO), i, ln.strip()[:120]))
    return hits


def fire_hose_sweep_paths():
    out = []
    for ext in ("*.cs", "*.xml", "*.py", "*.md", "*.html"):
        out += [p for p in glob.glob(os.path.join(HERE, "**", ext), recursive=True) if "/obj/" not in p and "/bin/" not in p and "__pycache__" not in p]
    for rel in ("design/validation_walks/RimMandrake/GimmeSomeSlack.md", "design/RimMandrake/northstar_human_review.md",
                "design/RimMandrake/debug_process.md", "Transient/mc_human_review/KEYSHEET.md", "Transient/mc_human_review/keysheet.html"):
        p = os.path.join(REPO, rel)
        if os.path.exists(p):
            out.append(p)
    # a test plants the words it must catch (selftest_gss_no_hose.py's _plant_description, 650bdab37b): no player or reviewer reads it
    return [p for p in out if not p.endswith("validation.py") and not os.path.basename(p).startswith("selftest_")]


def o6_review_round1(rows):
    """Owner review round 1 (2026-10-04), the offline half: one load-bearing measurement per art/def bar.
    B3 switch art margin, B7 bracket is a vanilla wall attachment, B14 every
    extension-cord piece takes its cord colour, B6/B16/B19 per-look pole table current, B20 no visible 'fire hose'."""
    import colorsys
    import xml.etree.ElementTree as ET
    from PIL import Image
    probs, info = [], []
    tex = os.path.join(HERE, "Textures", "RimMandrake", "GimmeSomeSlack")
    # B3: the switch art keeps a fully transparent 6 px margin (of 128): nothing can be sampled at the tile edge
    for n in ("PowerSwitch", "PowerSwitch_Off"):
        im = Image.open(os.path.join(tex, n + ".png")).convert("RGBA")
        a = im.getchannel("A")
        edge = max(a.getpixel((x, y)) for x in range(128) for y in range(128) if x < 6 or y < 6 or x >= 122 or y >= 122)
        if edge != 0:
            probs.append("B3 %s: alpha %d inside the 6 px margin" % (n, edge))
    cv = open(os.path.join(HERE, "Source", "ConduitVisuals.cs"), encoding="utf-8").read()
    if 'SwitchTexPathOurs = "RimMandrake/GimmeSomeSlack/PowerSwitch"' not in cv or "ApplySwitch(invisible)" not in cv:
        probs.append("B3: ConduitVisuals does not swap the switch art")
    # B7: the bracket is placed the vanilla way (Core TorchWallLamp): attachment, not an edifice, drawn 0.9 onto the wall
    root = ET.parse(os.path.join(HERE, "Defs", "Aerial", "RM_AerialAnchors.xml")).getroot()
    br = next(d for d in root.iter("ThingDef") if d.findtext("defName") == "RM_AerialWallBracket")
    pw = [li.text for li in br.findall("placeWorkers/li")]
    gd = br.find("graphicData")
    offs = {k: gd.findtext("drawOffset" + k) for k in ("North", "South", "East", "West")}
    want = {"North": "(0,0,0.9)", "South": "(0,0,-0.9)", "East": "(0.9,0,0)", "West": "(-0.9,0,0)"}
    if br.findtext("building/isAttachment") != "true" or br.findtext("building/isEdifice") != "false" or pw != ["Placeworker_AttachedToWall"] \
            or offs != want or br.findtext("rotatable") != "true":
        probs.append("B7 bracket def: attachment=%s edifice=%s placeWorkers=%s offsets=%s" % (
            br.findtext("building/isAttachment"), br.findtext("building/isEdifice"), pw, offs))
    if "PlaceWorker_AerialWallBracket" in open(os.path.join(HERE, "Source", "Aerial", "PlaceWorkers_Aerial.cs"), encoding="utf-8").read():
        probs.append("B7: the old in-front-of-the-wall placeworker is still in the source")
    # B8/B22 (hose fittings and binding wrap) moved with the hose to FlowWorks/validation_hose_offline.py HO6 (hose port)
    # B14: the recoloured pieces are current, and their cord pixels carry the cord colour (hue within 15 deg)
    rc = subprocess.run([sys.executable, os.path.join(UTILS, "mockups", "messy_conduit", "recolor_extcord_pieces.py"), "--check"],
                        capture_output=True, text=True, timeout=OFFLINE_CALL_S)
    if rc.returncode != 0:
        probs.append("B14: recoloured pieces stale: %s" % rc.stdout.strip()[-200:])
    ext = os.path.join(tex, "Styles", "ExtCord")

    def hue(rgb):
        return colorsys.rgb_to_hsv(*[v / 255.0 for v in rgb])[0] * 360

    for c in ("Green", "Brown", "Yellow", "Blue"):
        st = Image.open(os.path.join(ext, "Strand_%s.png" % c)).convert("RGBA")
        sp = [p for p in st.getdata() if p[3] > 128]
        th = hue(tuple(sum(p[i] for p in sp) / len(sp) for i in range(3)))
        src = Image.open(os.path.join(ext, "Junction_T.png")).convert("RGBA")
        var = Image.open(os.path.join(ext, c, "Junction_T.png")).convert("RGBA")
        ch = [q for p, q in zip(src.getdata(), var.getdata()) if p != q and q[3] > 128]
        if not ch:
            probs.append("B14 %s: nothing recoloured" % c)
            continue
        mh = hue(tuple(sum(q[i] for q in ch) / len(ch) for i in range(3)))
        d = min(abs(mh - th), 360 - abs(mh - th))
        if d > 15:
            probs.append("B14 %s: cord pixels hue %.0f vs cord %.0f" % (c, mh, th))
    cm = open(os.path.join(HERE, "Source", "CordMaterials.cs"), encoding="utf-8").read()
    # HARNESS 2026-10-05: style stage 2 draws each piece with its GLOBAL material index (look x variant), DecalG(kind, g),
    # which falls back to Decal(kind); the per-variant table itself is still Decal(kind, variant)
    sl = open(os.path.join(HERE, "Source", "SectionLayer_RM_MessyCords.cs"), encoding="utf-8").read()
    if "public static Material Decal(DecalKind k, int variant)" not in cm or not (
            "CordMaterials.Decal(d.Kind, variant)" in sl
            # (2026-11-16: the decal's material key now also carries a switch's stub mask, CordMaterials.MatKey(d); still drawn by look x variant, g)
            or (("CordMaterials.DecalG(d.Kind, g)" in sl or "CordMaterials.DecalG(CordMaterials.MatKey(d), g)" in sl) and "public static Material DecalG(" in cm)):
        probs.append("B14: the section layer does not draw pieces per cord variant")
    # B6/B16/B19: the per-look pole geometry table matches the wired art
    rp = subprocess.run([sys.executable, os.path.join(UTILS, "mockups", "messy_conduit", "wire_pole_art.py"), "--check"],
                        capture_output=True, text=True, timeout=OFFLINE_CALL_S)
    if rp.returncode != 0:
        probs.append("B6: pole geometry table stale (re-run wire_pole_art.py)")
    wired = [ln.split(":")[0] for ln in rp.stdout.splitlines() if "crossarm row" in ln]
    info.append("real pole art: %s" % (wired or "none yet (tinted stand-ins)"))
    # per-build style stage 1: the 12 pole style defs, their art on disk, no ideo category lists them, no shared-def edit
    # budget: danger=a hung style check holds the gate; longest=1s (validation_style.py --offline, Archmagi, 2026-11-27)
    rs = subprocess.run([sys.executable, os.path.join(HERE, "validation_style.py"), "--offline"], capture_output=True, text=True, timeout=300)
    if rs.returncode != 0:
        probs.append("style stage 1 (validation_style.py --offline): %s" % rs.stdout.strip()[-200:])
    # B7 round 2: the wall bracket's per-look, per-facing art and its measured insulator table are current
    rb = subprocess.run([sys.executable, os.path.join(UTILS, "mockups", "messy_conduit", "wire_bracket_art.py"), "--check"],
                        capture_output=True, text=True, timeout=OFFLINE_CALL_S)
    if rb.returncode != 0:
        probs.append("B7: bracket art / geometry table stale (re-run wire_bracket_art.py): %s" % rb.stdout.strip()[-200:])
    info.append("bracket art: %s" % [ln.split(":")[0] for ln in rb.stdout.splitlines() if ": wired" in ln])
    # B20: no visible 'fire hose' text, and the sweep can see one (sanity probe)
    hits = visible_fire_hose(fire_hose_sweep_paths())
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write("a Fire Hose here\nand fire_hose_id there\n")
    probe = visible_fire_hose([f.name])
    os.unlink(f.name)
    if hits:
        probs.append("B20: visible 'fire hose' text: %s" % hits[:4])
    if len(probe) != 1:
        probs.append("B20 sweep cannot see a planted 'Fire Hose' (%d hits)" % len(probe))
    row(rows, "O6_review_round1", "PASS" if not probs else "FAIL", "MOD", probs or "; ".join(info))


# GPT source read 2026-10-06 (design/RimMandrake/gss_gpt_source_read_2026-10-06.md): the Verse-bound fixes, checked by the
# shape of the shipped source (the Verse-free halves are C# selftest rows, SelfTest/GptReadFixChecks.cs). One (finding, file,
# fragment that must be present) per fix; the can-fail is the planted probe below, which must be reported missing.
GPT_READ_FIX_SHAPES = [   # the hose shapes (B1-B14) moved with the hose to FlowWorks/validation_hose_offline.py HO7
    ("A1 taps share one surplus", "Aerial/CompPowerTap.cs", "TapRegistry.TakenThisTick(victim)"),
    ("A2 switched-off tap drains nothing", "Aerial/CompPowerTap.cs", "if (victim != null && ours != null && working)"),
    ("A4 auto-link selected is player-only", "Aerial/CompAerialAnchor.cs", "b.Faction == Faction.OfPlayer"),
    ("A5 link verdict refuses a despawned end", "Aerial/CompAerialAnchor.cs", "return LinkVerdict.Gone;"),
    ("A6 queued auto-link saved", "Aerial/CompAerialAnchor.cs", '"rmAerialAutoLinkPending"'),
    ("A8 fallen lays watch the ground", "Aerial/RM_MapComponent_Aerial.cs", "FallenGroundCheck();"),
    ("A10 whip tails past the cap drawn still", "RM_MapComponent_CordGraph.cs", "else WhipStillDraws++;"),
    ("A15 restyle never crosses a cut span", "Aerial/RM_MapComponent_ConduitRuns.cs", "s.state == SpanState.Up &&"),
    ("A17 wall home for transmitter buildings", "CordWorldAdapter.cs", "SetWallHome(th, m);   // GPT source read"),
    # A18/C11 re-shaped 2026-10-22: the pipe-pole commits (681d39c09, f511ec319) turned Notify_SpansChanged into a block and
    # routed the ghost's look through AerialLineProfiles.LookOfPick; the fixes stand (read), the old literals no longer match
    ("A18 span meshes destroyed", "Aerial/RM_MapComponent_Aerial.cs", "public void Notify_SpansChanged()\n        {\n            ClearSpanMeshes();"),
    ("A18b the clear destroys each mesh", "Aerial/RM_MapComponent_Aerial.cs", "if (m?.mesh != null) UnityEngine.Object.Destroy(m.mesh);"),
    ("A19 dark strip aspect", "SectionLayer_RM_MessyCords.cs", "DecalAspect.Of(d.Kind)"),
    ("A20 unhooked lamp message shown", "Aerial/RM_MapComponent_ConduitRuns.cs", "this used to return before any message was shown"),
]


# GSS pre-release GPT consult 2026-10-15 (Transient/release_push_2026-10-15/gpt_GSS/TRIAGE.md): the same shape check for
# that round's Verse-bound fixes (Verse-free halves: SelfTest/GptPreReleaseChecks.cs). Read by O7 with the list above.
GPT_PRERELEASE_FIX_SHAPES = [
    ("C2 shock contacts follow a lay change at once", "Aerial/RM_MapComponent_Aerial.cs", "contactsDirty = true;"),
    # the master gates GSS's own downed spans only since the blind cycle-1 fix 6d2aeb9c3f (RIMMANDRAKE_UNGATE_GSS_DROPPED_CORDS_FROM_OVERHEAD_MASTER: FlowWorks'
    # dropped deck cords bite with overhead lines off); the old shape pinned the superseded whole-check gate and held T_GATE red from that fix on
    ("C2 aerial master gates the shock check", "Aerial/RM_FallenWireShock.cs", "kind == LineKind.DownedSpan && !AerialSettings.enabled"),
    # 0.3.0 (bar shock_switch_plain): the reach in force is ShockRule.Now(shockOn, shockReach), None with the switch off; same gate
    ("C2 shock reach None gates the shock check", "Aerial/RM_FallenWireShock.cs",
     "contacts.Count == 0 || ShockRule.Now(AerialSettings.shockOn, AerialSettings.shockReach) == ShockReach.None"),
    # 0.3.0 (bar fallen_wire_curves_onto_ground): the contacts are every cell the drawn ground wire crosses, AerialMath.GroundCells, which
    # starts at the touchdown as GroundPts did; the rule (never the hanging part) is the same, pinned on both sides
    ("C3 contacts from the grounded part only", "Aerial/RM_FallenWireShock.cs", "AerialMath.GroundCells(l)"),
    ("C3 ground cells start at the touchdown", "Aerial/AerialMath.cs", "for (int i = l.GroundFrom; i < l.Pts.Count; i++)\n            {\n                P2 a = l.Pts[i]"),
    ("C6 knockback leaves the wire", "Aerial/RM_FallenWireShock.cs", "AerialMath.KnockbackDir("),
    ("D3 master off: lamps draw vanilla art", "Aerial/ConduitStylePicker.cs", "class Patch_Thing_Graphic_LampMasterOff"),
    ("D3 master off: no new GSS style", "Aerial/ConduitStylePicker.cs", "if (!GimmeSomeSlackSettings.enabled) { if (ConduitStylePicker.IsOurStyle(__result)) __result = null; return; }"),
    ("C1 tap debit keyed by the bitten transmitter", "Aerial/CompPowerTap.cs", "TapRegistry.Debit((vt as Building)?.PowerComp, stolenWd)"),
    ("C7 goodwill clock counts draining ticks", "Aerial/PowerTheftConsequences.cs", "TheftGoodwillAccrue(ref acc, comp.drainTicksSinceEvent,"),
    ("C8 caught once per victim faction", "Aerial/PowerTheftConsequences.cs", "int ci = comp.CaughtIndex(victim);"),
    ("C14 tap ledger cleared per game", "GssSessionReset.cs", "Aerial.TapRegistry.Clear();"),
    ("C14 tap ledger pruned on the sweep", "Aerial/RM_MapComponent_Aerial.cs", "TapRegistry.Prune();"),
    ("B16 printed-strand read cleared per game", "GssSessionReset.cs", "SectionLayer_RM_MessyCords.PrintedStatic.Clear();"),
    ("B16 printed-strand read forgets a removed map", "RM_MapComponent_CordGraph.cs", "SectionLayer_RM_MessyCords.ForgetMap(map);"),
    ("D11 last picks cleared per game", "GssSessionReset.cs", "Aerial.ConduitStylePicker.ClearPicks();"),
    # T_LINE_RESTYLE_OFFLINE: the drawn hookup decides first, with the power parent as fallback.
    ("D2 a lamp's run is its connection's", "Aerial/ConduitStyles.cs", "if (LampHooked(parent != null, parent != null && wired.Contains(parent), touches)) o.Add(l);"),
    ("D2 the map hands each lamp its drawn connection", "Aerial/RM_MapComponent_ConduitRuns.cs", "l => CordWorldAdapter.DrawnConnection(l),"),
    # A buried conduit end does not replace the lamp's exposed hookup for restyling.
    ("D2 a lamp without a picked end keeps its power parent", "CordWorldAdapter.cs", "return drawn != null && !ConduitVisuals.IsOtherConduit(drawn.def) ? drawn : parent;"),
    # the restyle reach work (c3633a8f30) passes the flag by position: LampFollowsRun(raw, looks, restyle, foreignStyle)
    ("D9 restyle keeps a foreign-styled lamp", "Aerial/RM_MapComponent_ConduitRuns.cs", "drewBefore.Looks, true, ForeignStyled(l))"),
    ("B15 whip resumes its snap cursor", "RM_MapComponent_CordGraph.cs", "CordMotion.WhipInto(tail, now, seed, CordMotion.WhipAmp, bentBuf, ref cur, roomPos, roomNeg);"),
    ("B24 unchanged settings close re-prints nothing", "GimmeSomeSlackMod.cs", "if (GimmeSomeSlackSettings.ChangedSinceApply) GimmeSomeSlackSettings.Apply();"),
    # "a pole's lead lies from its foot" (owner 2026-11-08) is no text pin: SittingChecks.FootDrop (run by the core selftest, O3) lays LayFootDrop
    # and reads that the lead starts at the foot, never climbs, ends at the device, and still starts at the foot with a wall between.
    # A pin of the call's text went stale at ad9edb1960 (the call gained an exitDir argument) and refused the proof route for 582 s.
    ("C12 the re-string gizmo only places the order", "Aerial/CompAerialAnchor.cs", "action = () => Restringing.SetDesignated(parent, !Restringing.Designated(parent)),"),
    ("C12 the colonist job restores the span", "Aerial/RestringJob.cs", "int n = Restringing.RestringAll(a, out int refused);"),
    ("re-string worker never shocked by the wire he fixes", "Aerial/RM_FallenWireShock.cs", "AlreadyOut(p), OnOwnCut(p, map, c))"),
    ("... and only by the wires of the cut his job splices", "Aerial/RM_FallenWireShock.cs", "if (AerialMath.LayTouches(lay, c.x, c.z)) return true;"),
    ("C4 a fallen wire's grounded tail draws under pawns", "Aerial/RM_MapComponent_Aerial.cs", "AppendFallenRibbon(pts, split, pts.Count - 1, groundY, w, false, gVerts, gUvs, gTris);"),
    ("C10 wire-down alert counts every map", "Aerial/Alert_WireDown.cs", "            foreach (Map m in Find.Maps)\n                foreach (CompAerialAnchor a in Down(m)) culprits.Add(a.parent);"),
    ("C11 placement ghost picks like auto-link", "Aerial/PlaceWorkers_Aerial.cs", "comp.AutoLinkCandidates(AerialLineProfiles.LookOfPick(def, picked), null, center, kind)"),
    ("C11b a power pole's ghost look is the picked style or the default", "Aerial/AerialLineProfiles.cs", "return StylePicker.LookOfStyle(picked) ?? StylePicker.DefaultLook;"),
    ("D13 join hint cache keyed by map", "Aerial/ConduitStylePicker.cs", "map.uniqueID == hintMap"),
    ("B22 probe requests cleared per game", "GssSessionReset.cs", "GimmeSomeSlackProbe.request = \"\";"),
    ("C15 skip-reseed control cleared per game", "GssSessionReset.cs", "Aerial.CompAerialAnchor.debugSkipReseed = false;"),
    ("B23 rect audit sees incoming cords", "GimmeSomeSlackProbe.cs", "F(\"incomingPieces\", incoming.ToString());"),
    ("B25 unknown command keeps valid JSON", "GimmeSomeSlackProbe.cs", "\",\\\"error\\\":\\\"unknown command\\\"}\";"),
    ("B26 census lists list settings by element", "GimmeSomeSlackProbe.cs", ".Select(f => J.S(f.Name) + \":\" + SettingJson(f.GetValue(null)))"),
    ("C17 ground counts per map", "Aerial/AerialProbe.cs", "comp.groundPrinted.Values.Sum(v => v.verts)"),
    ("aerial census excludes planned links and unlinks from spansCut", "Aerial/AerialProbe.cs",
     "if (l.state == SpanState.Up) up++; else if (l.state == SpanState.Cut) cut++;"),
    ("D12 placement made nothing is a failure", "Aerial/ConduitStyleProbe.cs", "if (made == null) return AerialProbe.Fail(cmd,"),
    ("D14 cline refuses an unequal diagonal", "Aerial/ConduitStyleProbe.cs", "ConduitStyles.StraightOrDiagonal(b.x - a.x, b.z - a.z)"),
    ("D8 a modded conduit joins a run without becoming a member", "Aerial/ConduitStyles.cs", "if (x == seed || !isBridgeConduit(x)) res.Add(x);"),
    ("A4 felling or planting a tree re-plans the cords", "RM_MapComponent_CordGraph.cs", "if (had != has && (tc.Reach == null || tc.Reach.Reaches(CordWorldAdapter.C(loc)))) tc.StaleOffscreen = true;"),
    ("C9 a lay change drops only that anchor's lays", "Aerial/RM_MapComponent_Aerial.cs", "kv.Value.a.Position == c || !kv.Value.a.Spawned || !kv.Value.a.fallen.Contains(kv.Key)"),
]


def tap_letter_problems(anchors_xml, theft_cs):
    """GPT pre-release C5: the theft letter may only offer what the clamp has. 'switch off' needs a CompFlickable on
    RM_PowerTapClamp."""
    import re
    import xml.etree.ElementTree as ET
    clamp = next((d for d in ET.parse(anchors_xml).getroot() if d.findtext("defName") == "RM_PowerTapClamp"), None)
    if clamp is None:
        return ["RM_PowerTapClamp not found in %s" % os.path.basename(anchors_xml)]
    flick = any(li.get("Class") == "CompProperties_Flickable" for li in clamp.iter("li"))
    body = open(theft_cs, encoding="utf-8").read()
    advice = re.search(r'StopAdvice\s*=\s*"([^"]*)"', body)
    if not advice:
        return ["PowerTheftConsequences.StopAdvice not found"]
    if "switch" in advice.group(1).lower() and not flick:
        return ["C5: the theft letter says %r but the clamp has no CompFlickable" % advice.group(1)]
    return []


def unsaved_component_problems(src_dir):
    """SL2 offline (GSS_SESSION_RESET_REPAIR_SNEAKS_INTO_SAVES, L1 2026-10-15): every Game/Map/WorldComponent GSS
    defines is written into the save as <li Class=...> unless an Expose* patch drops it while saving. So each such class
    must be named by a `c is <Class>` in a [HarmonyPatch(typeof(Game|Map|World), "Expose...")] class. GssSessionReset
    (e42ac437f0) had none and every save named it."""
    import re
    bodies = {}
    for path in glob.glob(os.path.join(src_dir, "**", "*.cs"), recursive=True):
        if os.sep + "SelfTest" + os.sep in path:
            continue
        bodies[path] = open(path, encoding="utf-8").read()
    comps = set()
    skipped = set()
    for body in bodies.values():
        comps.update(re.findall(r"class\s+(\w+)\s*:\s*(?:GameComponent|MapComponent|WorldComponent)\b", body))
        for m in re.finditer(r'HarmonyPatch\(typeof\((?:Game|Map|World)\),\s*"Expose\w*"\)\]', body):
            nxt = body.find("HarmonyPatch(", m.end())
            skipped.update(re.findall(r"c is (\w+)\)", body[m.end():nxt if nxt > 0 else len(body)]))
    return ["%s is saved (no Expose* patch drops it while saving)" % c for c in sorted(comps - skipped)]


def gpt_read_fix_missing(shapes, src_dir):
    miss = []
    for name, rel, frag in shapes:
        path = os.path.join(src_dir, rel)
        body = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        if frag not in body:
            miss.append(name)
    return miss


def o7_gpt_read_fixes(rows):
    src = os.path.join(HERE, "Source")
    miss = gpt_read_fix_missing(GPT_READ_FIX_SHAPES + GPT_PRERELEASE_FIX_SHAPES, src)
    probe = gpt_read_fix_missing([("planted", "Aerial/AerialMath.cs", "this fragment is not in the source 7f3a")], src)
    import struct
    sizes = {}
    for rel in ("PowerStrip.png", "Styles/ExtCord/PowerStrip_Off.png"):
        with open(os.path.join(HERE, "Textures", "RimMandrake", "GimmeSomeSlack", rel), "rb") as f:
            sizes[rel] = struct.unpack(">II", f.read(24)[16:24])
    if any(w != 2 * h for w, h in sizes.values()):
        miss.append("A19 power strip art is not 2:1 (DecalAspect 0.5 assumes it): %s" % sizes)
    if probe != ["planted"]:
        miss.append("probe: the shape check cannot see a missing fragment")
    anchors = os.path.join(HERE, "Defs", "Aerial", "RM_AerialAnchors.xml")
    miss += tap_letter_problems(anchors, os.path.join(src, "Aerial", "PowerTheftConsequences.cs"))
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".cs", delete=False, encoding="utf-8") as f:
        f.write('public const string StopAdvice = "Remove or switch off the clamp to stop it.";\n')
    if not tap_letter_problems(anchors, f.name):
        miss.append("probe: the C5 letter check cannot see a planted 'switch off'")
    os.unlink(f.name)
    miss += unsaved_component_problems(src)
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "Planted.cs"), "w", encoding="utf-8") as f:
            f.write("public class PlantedReset : GameComponent { }\n")
        if unsaved_component_problems(td) != ["PlantedReset is saved (no Expose* patch drops it while saving)"]:
            miss.append("probe: the SL2 offline check cannot see a planted unsaved GameComponent")
    row(rows, "O7_gpt_read_fixes", "PASS" if not miss else "FAIL", "MOD",
        miss or "%d fix shapes present; planted probe reported missing" % len(GPT_READ_FIX_SHAPES + GPT_PRERELEASE_FIX_SHAPES))


# The game install this machine has (Utils/game_paths.py: SteveDesktop's is on D:\SteamLibrary, not the C:\ Steam path the
# row once hard-coded and read UNMEASURED there, 2026-11-12).
from game_paths import GAME_DATA  # noqa: E402
VANILLA_FURNITURE = os.path.join(GAME_DATA, "Core", "Defs", "ThingDefs_Buildings", "Buildings_Furniture.xml")


def lamp_register_problems(ours, vanilla):
    """What differs between our lamp mast's light and vanilla's standing lamp (both ThingDef elements). Owner by card
    2026-10-11: "They should be registered just like vanilla Rimworld handles wall lights. Same register." 1.6 code finds
    a light by CompGlower alone, and AtmosphericBase discovers emitters by Building + CompGlower, so the register is:
    category Building, the CompGlower's fields, the ColoredLights power upgrade, Flickable and PlaceWorker_GlowRadius."""
    def glower(d):
        return next((li for li in d.iter("li") if li.get("Class") == "CompProperties_Glower"), None)
    probs = []
    go, gv = glower(ours), glower(vanilla)
    if go is None:
        return ["no CompProperties_Glower on the mast"]
    for f in ("glowRadius", "glowColor", "colorPickerEnabled", "darklightToggle"):
        a, b = (go.findtext(f) or "").replace(" ", ""), (gv.findtext(f) or "").replace(" ", "") if gv is not None else None
        if a != b:
            probs.append("glower %s %r != vanilla %r" % (f, a, b))
    if not any(li.findtext("researchProject") == "ColoredLights" for li in ours.iter("li")):
        probs.append("no ColoredLights power upgrade")
    if not any(li.get("Class") == "CompProperties_Flickable" for li in ours.iter("li")):
        probs.append("not Flickable")
    if "PlaceWorker_GlowRadius" not in [li.text for li in ours.iter("li")]:
        probs.append("no PlaceWorker_GlowRadius")
    return probs


def o8_lamp_mast_register(rows):
    """The lamp mast's light is registered exactly as vanilla's lamps are (owner by card 2026-10-11), read against the
    game's own Core def (RimSage-confirmed: StandingLamp radius 12, colour (214,148,94), picker + darklight)."""
    import xml.etree.ElementTree as ET
    if not os.path.exists(VANILLA_FURNITURE):
        row(rows, "O8_lamp_mast_vanilla_register", "UNMEASURED", "HARNESS", "no game Core defs at " + VANILLA_FURNITURE)
        return
    van = next(d for d in ET.parse(VANILLA_FURNITURE).getroot().iter("ThingDef") if d.findtext("defName") == "StandingLamp")
    root = ET.parse(os.path.join(HERE, "Defs", "Aerial", "RM_AerialAnchors.xml")).getroot()
    ours = next(d for d in root.iter("ThingDef") if d.findtext("defName") == "RM_AerialLampMast")
    base = next(d for d in root.iter("ThingDef") if d.get("Name") == "RM_AerialAnchorBase")
    probs = lamp_register_problems(ours, van)
    if base.findtext("category") != "Building":
        probs.append("anchor base category is not Building (AtmosphericBase would not discover it)")
    # planted: the pre-ruling colour must read as a difference, or the check is blind
    import copy
    bad = copy.deepcopy(ours)
    next(li for li in bad.iter("li") if li.get("Class") == "CompProperties_Glower").find("glowColor").text = "(217,217,208,0)"
    if not any("glowColor" in p for p in lamp_register_problems(bad, van)):
        probs.append("probe: a planted off-vanilla colour was not caught")
    row(rows, "O8_lamp_mast_vanilla_register", "PASS" if not probs else "FAIL", "MOD",
        probs or "glower, ColoredLights, Flickable, GlowRadius match vanilla StandingLamp; planted colour caught")


def run_offline():
    rows = []
    o8_lamp_mast_register(rows)
    o7_gpt_read_fixes(rows)
    o1_files(rows)
    o2_defaults(rows)
    o5_style_art(rows)
    o6_review_round1(rows)
    o3_csharp_selftest(rows)
    o4_oracle(rows)
    return rows


# ============================================================================ live
# GimmeSomeSlackProbe answers on the next frame (its map component's update): poll for it at 50 ms, not 300 ms
# (RIMMANDRAKE_PROVE_GSS_SWITCHBOARD_DENSE: a missed poll slept 0.3 s across hundreds of probes a proof_all).
PROBE_POLL_S = 0.05

class _BridgeBase(VC._BridgeBase):
    probe_type = PROBE
    probe_poll_s = PROBE_POLL_S


class Bridge(VC.Bridge):
    """Standalone: its own socket to the bridge."""
    probe_type = PROBE
    probe_poll_s = PROBE_POLL_S


class SuiteBridge(VC.SuiteBridge):
    """Suite: calls ride the runner's Session; game time goes through t.wait_ticks (clock-verified)."""
    probe_type = PROBE
    probe_poll_s = PROBE_POLL_S


# The scene, cells relative to an origin (X0, Z0). Standalone: absolute 150,150 on a fresh quicktest map (centre
# 125,125 avoided: colonists stand there). Suite: the runner's anchor, clamped inside the map (_set_origin).
SCENE_EXTENT = (-2, -2, 32, 12)                   # min dx, min dz, max dx, max dz of everything built (== SITE)


def _set_origin(x0, z0):
    g = globals()
    X0, Z0 = x0, z0                                         # locals here; published below
    g["X0"], g["Z0"] = X0, Z0
    g["SITE"] = (X0 - 2, Z0 - 2, 34, 14)                   # cleared + painted Soil + unfogged
    g["ROOM"] = (X0 + 10, Z0, X0 + 18, Z0 + 6)              # wall perimeter x0,z0,x1,z1
    g["DOOR"] = (X0 + 10, Z0 + 3)
    g["BATTERY"] = (X0 + 2, Z0 + 3)                         # Battery 1x2, rot N: cells z..z+1
    g["MAIN"] = [(x, Z0 + 3) for x in range(X0 + 3, X0 + 18)]        # through the door, across the room
    g["BRANCH"] = [(X0 + 13, Z0 + 4), (X0 + 13, Z0 + 5)]               # north branch -> lamp (its hookup keeps it)
    g["INTO_WALL"] = [(X0 + 17, Z0 + 2), (X0 + 18, Z0 + 2)]            # off the main run's end, INTO the east wall
    g["LAMP"] = (X0 + 12, Z0 + 5)                                      # nearest conduit = the branch end
    g["FAR"] = [(X0 + 28, Z0 + 9), (X0 + 29, Z0 + 9)]                  # isolated far-away run (local invalidation)
    g["GAP"] = (X0 + 7, Z0 + 3)                                        # the conduit cell destroyed for the break
    # phase 1b lane A plot (see lane_a_live)
    g["BAT2"] = (X0 + 19, Z0 + 8)
    g["FIELD"] = [(x, z) for x in range(X0 + 20, X0 + 24) for z in range(Z0 + 8, Z0 + 11)]
    g["RUN2"] = [(X0 + 24, Z0 + 9), (X0 + 25, Z0 + 9), (X0 + 26, Z0 + 9)]
    g["WALL2"] = [(X0 + 26, Z0 + 8), (X0 + 26, Z0 + 9), (X0 + 26, Z0 + 10)]
    # M11 diveThrough: a heater sealed in a 5x5 steel ring (3x3 open floor inside), wired (6 cells, the engine's 13x13
    # reach, BestTransmitterForConnector) to the main run at (X0+5, Z0+3); its cord has no walkable way out, so it must
    # dive through the ring (on) or be unroutable (off). NOT a 3x3 ring: the heater's plug point sits just outside its
    # footprint on the hookup side (CordGraph.PlugPoint), i.e. ON the wall cell, and A* always admits its start cell, so
    # a cord from a heater boxed in at distance 1 walks out over the floor beyond the wall and never dives.
    g["POCKET_HEATER"] = (X0 + 5, Z0 + 9)
    g["POCKET_RECT"] = (X0 + 3, Z0 + 7, 5, 5)                               # x, z, w, h of the ring (cleared after M11)
    g["POCKET_RING"] = perimeter(X0 + 3, Z0 + 7, X0 + 7, Z0 + 11)


def origin_for_anchor(anchor, size_x, size_z, margin=3):
    """The scene origin that centres the scene on `anchor`, clamped so the whole SITE (+margin) is on the map."""
    mx0, mz0, mx1, mz1 = SCENE_EXTENT
    x = anchor[0] - (mx0 + mx1) // 2
    z = anchor[1] - (mz0 + mz1) // 2
    x = max(margin - mx0, min(size_x - 1 - margin - mx1, x))
    z = max(margin - mz0, min(size_z - 1 - margin - mz1, z))
    return x, z


_set_origin(150, 150)


def run_live(args):
    return live_battery(Bridge(), fresh_map=args.fresh_map)


def _reraise_harness_stop(ex):
    """A detector / clock abort (watch.SurpriseAbort) or a failed clock-verified wait must end the suite
    component, never be folded into a block's own FAIL row (that would charge the environment to the mod)."""
    if getattr(ex, "is_surprise_abort", False) or isinstance(ex, ExpectationFailed):
        raise ex


def _inwall_cord_seen(c):
    """A cord out of the wall's face in a rect probe: an edge and a face decal. The Modern look seats its cord in a WallOutlet
    where the others draw a StubWall (approved look 2026-11-09; CordMaterials.IsFace counts both)."""
    d = c.get("decals") or {}
    return (c.get("cordEdges") or 0) >= 1 and d.get("StubWall", 0) + d.get("WallOutlet", 0) >= 1


def inwall_hookup_rows(B, rows):
    """A run wholly inside a wall is how many colonies are wired. Two rooms: a lamp across the floor from the walled run draws one
    cord out of the wall's face (M1e); the same room on HiddenConduit draws nothing (M3 is why: hidden conduit stays hidden)."""
    fx, fz = (X0 - 70, Z0 + 12) if X0 >= 80 else (X0 + 70, Z0 + 12)
    for did, conduit, want in (("M1e_machine_on_inwall_run_draws_a_cord", "PowerConduit", True),
                               ("M1f_machine_on_hidden_conduit_draws_none", "HiddenConduit", False)):
        frect = "%d,%d,12,10" % (fx - 1, fz - 1)
        OFF_SITE_RECTS.append(frect)
        B.call("jawa/destroy_batch", rects=frect, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:" + frect)
        B.call("jawa/set_fog", action="unfog", rect=frect)
        ring = [(fx + i, fz + j) for i in range(10) for j in range(8) if i in (0, 9) or j in (0, 7)]
        walls = B.call("jawa/build_batch", ops=ops("Wall", ring), faction="player", stuff="Steel", wipeExisting=False)
        run = B.call("jawa/build_batch", ops=ops(conduit, ring), faction="player", wipeExisting=False)
        lamp = B.call("jawa/build_batch", ops="StandingLamp:%d,%d" % (fx + 4, fz + 4), faction="player", wipeExisting=False)
        B.ticks(3)
        B.probe("rebuild")
        built = walls.get("survived") == len(ring) and run.get("survived") == len(ring) and lamp.get("survived") == 1
        c = B.probe("rect:%s" % frect)
        pos = [n["t"] for n in c.get("nodes") or []]
        got = _inwall_cord_seen(c)
        row(rows, did, "UNMEASURED" if not built else ("PASS" if got == want and c.get("verticesInUnwalkable") == 0 else "FAIL"),
            "SITE" if not built else "MOD",
            {"built": built, "cordEdges": c.get("cordEdges"), "decals": c.get("decals"), "nodeTypes": sorted(set(pos)), "unwalkable": c.get("verticesInUnwalkable"), "wantCord": want})
        B.call("jawa/destroy_batch", rects=frect, categories="All")
        OFF_SITE_RECTS.remove(frect)
        fz += 12


def live_battery(B, fresh_map=False, rows=None):
    """The live tier on B's map. `rows` (optional) is filled in place, so a caller sees every row measured
    before an abort."""
    rows = [] if rows is None else rows
    log = []
    res = {"mod": MOD, "mode": "live", "tier": TIER, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}
    if fresh_map:
        import bridge_concurrency_guard as _G
        _G.refuse_if_foreign_activity("rimworld/go_to_main_menu")
        B.call("rimworld/go_to_main_menu")
        r = B.call("rimworld/start_debug_game_ready", readiness="mapData", pauseIfNeeded=True, timeoutMs=280000)
        from await_lifecycle import await_lifecycle  # noqa: E402  (READYWAITS_MIGRATE_REMAINING_52_COPIES)
        lc = await_lifecycle(B.call, "map_ready", 180, poll_s=2.0)
        st = lc.last.get("programState")
        hrow(rows, "L0_fresh_map", "PASS" if lc.ok else "FAIL", "SITE",
             {"start": r.get("success"), "programState": st, "wait": lc.reason})
        if not lc.ok:
            res["aborted"] = "no fresh map: %s" % lc.reason
            return res
    # environment fingerprint for `modcheck record`
    env = {}
    rm = B.call("jawa/running_mods", assembly="RimMandrakeGimmeSomeSlack", details=False)
    if rm.get("success"):
        import hashlib
        env["running"] = [p.lower() for p in rm.get("packageIds") or []]
        env["running_sha256"] = hashlib.sha256("\n".join(env["running"]).encode("utf-8")).hexdigest()
        ms = (rm.get("assembly") or {}).get("matches") or []
        env["assembly_matches"] = len(ms)
    res["env"] = env
    try:
        sys.path.insert(0, os.path.join(UTILS, "modcheck"))
        import status as _mc  # noqa: E402
        res["mod_hash"] = _mc.mod_hash(HERE)          # the mod DIR; a bare name hashes nothing
    except Exception as ex:  # noqa: BLE001
        res["mod_hash"] = None
        log.append("mod_hash unavailable: %s" % ex)
    hrow(rows, "L1_tier_running", "PASS" if PKG in env.get("running", []) else "FAIL", "SITE",
        "%d mods running, gimmesomeslack %s" % (len(env.get("running", [])), PKG in env.get("running", [])))
    lg0 = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning")
    logs0 = lg0.get("logs") or []
    log_base = max([x.get("Sequence", 0) for x in logs0] or [0])
    bridge_line = any("[RimBridge]" in (x.get("Message") or "") for x in logs0)
    # the message is cut at 200 chars; the first frames naming the mod ride along, or a deep stack loses its attribution
    pre = [_with_gss_frames(x.get("Message", "")[:200], x.get("Message", "") + "\n" + x.get("StackTrace", "")) for x in logs0
           if "GimmeSomeSlack" in (x.get("Message", "") + x.get("StackTrace", "")) and (x.get("Level") or "").lower() in ("error", "exception")]
    if not bridge_line:
        # 2026-10-10 (550-mod list): chatty mods push the startup out of the bridge's last 500 entries; Player.log has it
        # (same fallback as proof_all P2)
        try:
            with open(PLAYER_LOG, "r", encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
            bridge_line = any("[RimBridge]" in ln for ln in lines)
            pre = [ln[:200] for ln in lines if "GimmeSomeSlack" in ln and ("Exception" in ln or "rror" in ln)][:6]
        except OSError:
            pass
    hrow(rows, "L2_startup_log_clean", ("PASS" if not pre else "FAIL") if bridge_line else "UNMEASURED", "MOD",
        pre or "no GimmeSomeSlack error in %d warn+ startup entries (sanity: [RimBridge] line seen=%s)" % (len(logs0), bridge_line))
    pd = B.probe("defaults")
    if not pd.get("success"):
        res["aborted"] = "probe channel dead: %s" % pd
        row(rows, "L3_probe_channel", "FAIL", "HARNESS", pd)
        return res
    t_start = B.probe("census").get("ticksGame")

    # ---------------------------------------------------------------- site and scene
    x, z, w, h = SITE
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % SITE, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % SITE)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % SITE)
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % SITE)      # a quicktest map can land on roofed ruins
    walls = [c for c in perimeter(*ROOM) if c != DOOR]
    b1 = B.call("jawa/build_batch", ops=ops("Wall", walls), stuff="Steel", faction="player")
    b2 = B.call("jawa/build_batch", ops="Door:%d,%d" % DOOR, stuff="Steel", faction="player")
    b3 = B.call("jawa/build_batch", ops="Battery:%d,%d,0" % BATTERY, faction="player")
    cond = MAIN + BRANCH + INTO_WALL + FAR
    b4 = B.call("jawa/build_batch", ops=ops("PowerConduit", cond), faction="player", wipeExisting=False)
    b5 = B.call("jawa/build_batch", ops="StandingLamp:%d,%d" % LAMP, faction="player")
    built = {k: (v.get("survived"), len(v.get("failed") or [])) for k, v in
             dict(walls=b1, door=b2, battery=b3, conduit=b4, lamp=b5).items()}
    bat_id = None
    for t in (b3.get("things") or b3.get("readBack") or []):
        if "Battery" in str(t.get("defName", "")):
            bat_id = t.get("id") or t.get("thingId")
    if not bat_id:
        lt = B.call("jawa/list_things", defName="Battery", limit=5)
        for t in lt.get("things") or []:
            bat_id = t.get("id") or t.get("thingId")
    bs = B.call("jawa/battery_set", thing=bat_id, mode="setPct", value=1.0) if bat_id else {}
    B.call("jawa/map_commit")
    # Section meshes regenerate only when a section is in VIEW (Section.TryUpdate / DrawSection), so a
    # census of the drawer's sub-meshes needs the camera on the scene (run 2: layerVerts 0 off-screen).
    B.call("rimworld/jump_camera_to_cell", x=X0 + 14, z=Z0 + 4)
    frame_fit(B, SITE)   # 2026-10-10: the kept zoom can be a 12x6 view on the full list (B7 swayDraws 0, R2)
    B.ticks(2)
    time.sleep(1.0)
    ok_scene = b4.get("survived") == len(cond) and bs.get("storedEnergyAfter", 0) > 0
    hrow(rows, "S0_scene_built", "PASS" if ok_scene else "FAIL", "SITE", dict(built, battery=bat_id, stored=bs.get("storedEnergyAfter")))
    c0 = B.probe("census")
    log.append({"census0": c0})

    # ---------------------------------------------------------------- M3 / M1: invisible conduit
    tp = c0.get("texPaths") or {}
    inv = c0.get("invisibleApplied") and tp and all(v == TRANSPARENT for v in tp.values()) and \
        c0.get("spawnedConduitTexture") == "ConduitTransparent"
    row(rows, "M1_conduit_transparent", "PASS" if inv else "FAIL", "MOD",
        {"texPaths": tp, "spawned": c0.get("spawnedConduitTexture")})
    # ---------------------------------------------------------------- M1: cords exist for the network
    nt = c0.get("nodeTypes") or {}
    cords_ok = (c0.get("cordEdges") or 0) >= 4 and (c0.get("layerVerts") or 0) > 0 and c0.get("layerVisible")
    row(rows, "M1_cords_exist", "PASS" if cords_ok else "FAIL", "MOD",
        {k: c0.get(k) for k in ("conduitCells", "cordEdges", "hiddenEdges", "strands", "layerVerts", "layerSectionsWithCords")} | {"nodes": nt})
    # owner 2026-11-16 ("simply not show sparking ends that are inside walls"; "Rock and wall should act the same"): a run that ends
    # inside a wall enters its face with no loose or sparking end. The row asked for a live wall terminal, the thing that ruling removed;
    # it now refuses one (a planted sparking wall end turns it red: selftest_gss_wall_end_rows.py)
    st_m1, why_m1 = node_census_verdict(nt, c0.get("ends") or [])
    row(rows, "M1_node_census", st_m1, "MOD", why_m1)
    dc = c0.get("decals") or {}
    row(rows, "M1c_end_pieces", "PASS" if dc.get("Plug", 0) > 0 and dc.get("StubWall", 0) > 0 and
        (dc.get("JunctionTape", 0) + dc.get("JunctionTin", 0)) > 0 and (dc.get("FrayDead", 0) + dc.get("FrayLive", 0)) > 0 else "FAIL",
        "MOD", {"decals": dc})
    # owner's walk of 2026-11-24 (stations 33 and 12): a cord at a wall plate or rock hole is DRAWN into its black, not cut off at the plate
    st_h, why_h = holes_verdict(B.probe("holes"))
    row(rows, "M1h_cords_drawn_into_holes", st_h, "MOD" if st_h in ("PASS", "FAIL") else "HARNESS", why_h)
    # ---------------------------------------------------------------- M2: connected only, floor rule
    # M2 is written after the break (M8) so it is evaluated on the post-break census too -- see there.
    row(rows, "M2b_no_vertex_unwalkable", "PASS" if c0.get("verticesInUnwalkable") == 0 and c0.get("interiorVertices", 0) > 0 else "FAIL",
        "MOD", {k: c0.get(k) for k in ("verticesInUnwalkable", "interiorVertices", "fellBack", "unroutable")})
    # never_taut_straight_cord (owner 2026-11-07 7:07 PM, Conductor pass rule 2026-11-08 1:18 AM): no turn tighter than 90 degrees within one cell
    # anywhere on a cord, ends included, that no wall, building, door or socket forces (CordShapeAudit.Bends; broad loops are the north star's own)
    kk = (B.probe("bends") or {}).get("tally") or {}
    row(rows, "M2c_no_sharp_bends", "UNMEASURED" if not kk.get("strands") else ("PASS" if kk.get("unforced", 1) == 0 else "FAIL"),
        "MOD" if kk.get("strands") else "HARNESS",
        {"strands": kk.get("strands"), "bends": kk.get("bends"), "unforced": kk.get("unforced"), "why": kk.get("why"),
         "where": [r for r in (kk.get("rows") or []) if r.get("why") == "unforced"][:8], "bar": "zero unforced"})
    # ---------------------------------------------------------------- M6: hookup wire hidden, overlay intact
    m6 = (c0.get("hookupWiresSuppressed") or 0) > 0 and (c0.get("overlayConnectorVerts") or 0) > 0
    row(rows, "M6_overlay_lines_intact", "PASS" if m6 else "FAIL", "MOD",
        {k: c0.get(k) for k in ("hookupWiresSuppressed", "overlayWiresPrinted", "overlayConnectorVerts")})
    # ---------------------------------------------------------------- determinism (fresh builder, same map)
    # D1 (fresh builder reproduces every edge) is the same predicate as the matrix's D2 on a superset of boards; in a
    # SHARED (proof_all) session D2 carries it (consolidation doc section 2 "Determinism"); standalone it stays here.
    if not SHARED:
        fr = B.probe("fresh")
        # IDENTITY IS THE PROMISE (CHARTER §A test is as strict as the harm it guards): the cached lay and a fresh builder must agree
        row(rows, "D1_determinism_fresh_build", "PASS" if fr.get("edges", 0) > 0 and fr.get("different") == 0 and fr.get("missing") == 0 else "FAIL",
            "MOD", fr)
    # M5: IDENTITY IS THE PROMISE for the far cords: a conduit built here must not re-lay (move on screen) a cord the player did not touch
    # ---------------------------------------------------------------- M5: local invalidation
    hashes0 = c0.get("edgeHashes") or {}
    m5_build = B.call("jawa/build_batch", ops=ops("PowerConduit", [(FAR[-1][0] + 1, FAR[-1][1])]), faction="player", wipeExisting=False)
    B.ticks(2)
    c1 = B.probe("census")
    hashes1 = c1.get("edgeHashes") or {}
    changed = sorted(k for k in hashes0 if k in hashes1 and hashes0[k] != hashes1[k])
    gone = sorted(k for k in hashes0 if k not in hashes1)
    far_keys = [k for k in gone + changed if ("%d," % FAR[0][0]) in k or ("%d," % FAR[-1][0]) in k]
    m5 = m5_verdict(changed, gone, far_keys, c1.get("lastPlanned"), m5_build)
    row(rows, "M5_local_invalidation", "PASS" if m5 else "FAIL", "MOD",
        {"changed": changed, "gone": gone, "farKeys": far_keys, "buildSuccess": (m5_build or {}).get("success"), "lastPlanned": c1.get("lastPlanned"), "lastReused": c1.get("lastReused")})
    # ---------------------------------------------------------------- M8: a break -> two dangling ends
    B.call("jawa/destroy_batch", rects="%d,%d,1,1" % GAP, categories="Building")
    B.ticks(2)
    B.probe("poll")
    c2 = B.probe("census")
    ends = {tuple(e["cell"]): e for e in c2.get("ends") or []}
    west, east = (GAP[0] - 1, GAP[1]), (GAP[0] + 1, GAP[1])
    ew, ee = ends.get(west), ends.get(east)
    m8 = bool(ew and ee and ew.get("registryLive") is True and ee.get("registryLive") is False and
              ew.get("netLive") is True and ee.get("netLive") is False)
    row(rows, "M8_break_two_ends_live_dead", "PASS" if m8 else "FAIL", "MOD",
        {"west(battery side)": ew, "east": ee, "cordsAcrossNets": c2.get("cordsAcrossNets"),
         "endsListed": sorted(ends) if not m8 else len(ends), "frays": (c2.get("decals") or {}).get("FrayDead")})
    # M2 on BOTH the built scene (c0) and the post-break census (c2). The one-cell gap splits the PowerNet, so a cord
    # across it IS a cross-net edge: M8b ("no cord across the gap") is this predicate on c2 and is cut as a row
    # (consolidation doc section 2 "Core": "cut M8b after that one-line harness change").
    m2 = all(c.get("cordsAcrossNets") == 0 and c.get("cordEndsWithoutNet") == 0 for c in (c0, c2))
    row(rows, "M2_cords_only_within_net", "PASS" if m2 else "FAIL", "MOD",
        {"built": {k: c0.get(k) for k in ("cordsAcrossNets", "cordsAcrossNetsList", "cordEndsWithoutNet")},
         "afterBreak": {k: c2.get(k) for k in ("cordsAcrossNets", "cordsAcrossNetsList", "cordEndsWithoutNet")}})
    try:
        lane_a_live(B, rows, log)
    except Exception as ex:  # noqa: BLE001
        _reraise_harness_stop(ex)
        row(rows, "P1B_block", "FAIL", "HARNESS", "lane A block raised: %r" % ex)
    try:
        style_live(B, rows, log)
    except Exception as ex:  # noqa: BLE001
        _reraise_harness_stop(ex)
        row(rows, "ST_block", "FAIL", "HARNESS", "lane C style block raised: %r" % ex)
    # source off -> the live end reads dead within one 250-tick poll, no manual poll
    if bat_id:
        B.call("jawa/battery_set", thing=bat_id, mode="setPct", value=0.0)
    B.ticks(260)
    c3 = B.probe("census")
    e3 = {tuple(e["cell"]): e for e in c3.get("ends") or []}.get(west)
    m8c = bool(e3 and e3.get("netLive") is False and e3.get("registryLive") is False)
    row(rows, "M8c_source_off_reads_dead_250", "PASS" if m8c else "FAIL", "MOD", {"west": e3})
    if bat_id:
        B.call("jawa/battery_set", thing=bat_id, mode="setPct", value=1.0)
    B.ticks(2)
    # ---------------------------------------------------------------- M7: master off -> vanilla art
    B.probe("set:enabled=False")
    c4 = B.probe("census")
    tp4 = c4.get("texPaths") or {}
    m7 = (not c4.get("invisibleApplied")) and tp4 and all(v != TRANSPARENT for v in tp4.values()) and \
        c4.get("spawnedConduitTexture") not in (None, "ConduitTransparent") and not c4.get("layerVisible")
    row(rows, "M7_off_restores_vanilla", "PASS" if m7 else "FAIL", "MOD",
        {"texPaths": tp4, "spawned": c4.get("spawnedConduitTexture"), "layerVisible": c4.get("layerVisible")})
    B.probe("set:enabled=True")
    c5 = B.probe("census")
    row(rows, "M7b_on_again_invisible", "PASS" if c5.get("spawnedConduitTexture") == "ConduitTransparent" and c5.get("layerVerts", 0) > 0 else "FAIL",
        "MOD", {"spawned": c5.get("spawnedConduitTexture"), "layerVerts": c5.get("layerVerts")})
    B.probe("defaults")
    # ---------------------------------------------------------------- log budget
    lg = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning")
    new = [e for e in lg.get("logs") or [] if (e.get("Sequence") or 0) > log_base]
    errs = [e for e in new if str(e.get("Level", "")).lower() in ("error", "exception")]
    # the scene clear's own destroy_batch over a map geyser/monolith ("Tried to destroy non-destroyable thing
    # SteamGeyser..."): the harness, not the mod -- counted, never charged to the mod (run_live.py does the same)
    site = [e for e in errs if "non-destroyable" in str(e.get("Message", ""))]
    errs = [e for e in errs if e not in site]
    if not SHARED:                   # SHARED: one run-end log budget over the whole session (proof_all Z)
        row(rows, "Z_log_budget", "PASS" if not errs else "FAIL", "MOD",
            {"errors": [str(e.get("Message", ""))[:200] for e in errs[:6]], "newWarnings": len(new), "siteClearErrors": len(site)})
    t_end = B.probe("census").get("ticksGame")
    res["ticks"] = (t_end - t_start) if isinstance(t_end, int) and isinstance(t_start, int) else None
    res["log"] = log
    return res


# ============================================================================ phase 1b lane A (live)
# A second plot north-east of the room: battery 2, a 4x3 conduit field (a TANGLE at the default threshold 9),
# a run east into a wall that carries one buried conduit cell (a live WALL terminal = downed wire; since 2026-11-16 one
# loose end at the wall's face, nothing hanging out of it to sway). Run after M8 (the break), so the west end of the gap is a LIVE floor terminal (whip) on screen.
# BAT2 / FIELD / RUN2 / WALL2 are set by _set_origin with the rest of the scene.
SHOTS = os.path.join(REPO, "Transient", "messy_conduit_live_20261002")


def holes_verdict(r):
    """The probe "holes" -> (status, detail): every cord that ends at a wall plate or a rock hole is drawn into its black. No hole or no printed lead read: UNMEASURED."""
    r = r or {}
    d = {k: r.get(k) for k in ("holes", "ends", "notIn", "noBlack", "bare", "leadsPrinted", "by", "bad", "error")}
    if not r.get("success") or not r.get("ends"):
        return "UNMEASURED", d
    return ("PASS" if r.get("notIn") == 0 and r.get("noBlack") == 0 and r.get("bare") == 0 and (r.get("leadsPrinted") or 0) > 0 else "FAIL"), d


def node_census_verdict(node_types, ends):
    """M1_node_census: the scene's node kinds are all there, two far run ends, and no end on a wall is live (owner 2026-11-16)."""
    want_types = {"battery", "consumer", "junction", "stub_wall"}
    wall_live = [e for e in ends if e.get("wall") and e.get("netLive")]
    ok = want_types <= set(node_types) and node_types.get("terminal", 0) >= 2 and not wall_live
    return ("PASS" if ok else "FAIL"), "need %s + >=2 terminals (FAR run ends) and no live end on a wall; got %s, live wall ends %d" % (
        sorted(want_types), node_types, len(wall_live))


def spark_budget_verdict(bud):
    """B4d_spark_budget_shared_visible_first: with the cap at 1 the one sparking end is the one on screen, framed on the far stub and
    framed on the scene; with the cap at 24 every live end sparks. Two live ends in all are enough to tell (one per frame): the row
    asked for three, the third being the scene's live wall end the owner's ruling of 2026-11-16 removed."""
    st_, s_, c_ = bud.get("stub") or {}, bud.get("scene") or {}, bud.get("cap24") or {}
    return bool((st_.get("liveEndsAll") or 0) >= 2 and st_.get("liveEndsOnScreen") == 1 and st_.get("sparkSet") == 1
                and st_.get("sparkSetOnScreen") == 1 and s_.get("liveEndsOnScreen") == 1 and s_.get("sparkSet") == 1 and s_.get("sparkSetOnScreen") == 1
                and c_.get("sparkSet") == min(24, c_.get("liveEndsAll") or 0) and (c_.get("liveEndsAll") or 0) >= 2)


def shot(B, name, rect, log, pad=1, root=None):
    import shutil
    kw = {} if root is None else {"rootSize": root}
    # a name the game has not written: the cell-rect crop is made before the new picture lands, so a name used before gives a
    # crop of the OLD picture (in-game visit 2 of 0.2.0, 2026-11-23: crop stamped 22 ms before its picture, the earlier site in it)
    r = B.call("rimworld/screenshot_cell_rect", x=rect[0], z=rect[1], width=rect[2], height=rect[3], paddingCells=pad,
               fileName="%s_%d" % (name, time.time_ns() // 1000000), suppressMessage=True, **kw)
    src = r.get("path") or r.get("filePath")
    dst = None
    try:
        if src and os.path.exists(src):
            os.makedirs(SHOTS, exist_ok=True)
            dst = os.path.join(SHOTS, name + os.path.splitext(src)[1])
            shutil.copyfile(src, dst)
    except Exception as ex:  # noqa: BLE001
        log.append("screenshot copy failed %s: %r" % (name, ex))
    log.append({"shot": name, "src": src, "dst": dst, "ok": r.get("success")})
    return dst


def motion(B, frames=2):
    """The motion counters describe the LAST drawn frame: read twice so a setting change has been drawn."""
    m = {}
    for _ in range(frames):
        m = B.probe("motion")
        time.sleep(0.25)
    return m


def lane_a_live(B, rows, log):
    b1 = B.call("jawa/build_batch", ops=ops("Wall", WALL2), stuff="Steel", faction="player")
    b2 = B.call("jawa/build_batch", ops="Battery:%d,%d,0" % BAT2, faction="player")
    b3 = B.call("jawa/build_batch", ops=ops("PowerConduit", FIELD + RUN2), faction="player", wipeExisting=False)
    bat2 = None
    for t in B.call("jawa/list_things", defName="Battery", limit=10).get("things") or []:
        pos = t.get("position") or t.get("pos") or t.get("cell")
        xz = (pos.get("x"), pos.get("z")) if isinstance(pos, dict) else (tuple(pos[:1]) + tuple(pos[-1:]) if pos else None)
        if xz == BAT2:                       # a dict pos used to be sliced first (TypeError) before its own branch
            bat2 = t.get("id") or t.get("thingId")
    if not bat2:
        lst = B.call("jawa/list_things", defName="Battery", limit=10).get("things") or []
        bat2 = (lst[-1].get("id") or lst[-1].get("thingId")) if lst else None
    bs = B.call("jawa/battery_set", thing=bat2, mode="setPct", value=1.0) if bat2 else {}
    frame_fit(B, SITE)   # 2026-10-10: the kept zoom can be a 12x6 view on the full list (B7 swayDraws 0, R2)
    B.ticks(2)
    time.sleep(1.0)
    B.probe("poll")
    m0 = motion(B)
    log.append({"lane_a_m0": m0, "plot": {"walls": b1.get("survived"), "battery": bat2, "conduit": b3.get("survived"),
                                          "stored": bs.get("storedEnergyAfter")}})
    hrow(rows, "P1B_plot_built", "PASS" if b3.get("survived") == len(FIELD + RUN2) and bs.get("storedEnergyAfter", 0) > 0 else "FAIL",
        "SITE", {"conduit": b3.get("survived"), "battery2": bat2, "stored": bs.get("storedEnergyAfter")})
    # owner review 2026-10-04 B1: power strips are the Modern (ExtensionCord) look only; the default Scrapper look's
    # pile is junction boxes. So the strip rows (B6, B6b) read the field in the Modern look; settle is look-agnostic.
    B.probe("set:style=ExtensionCord")
    B.ticks(2)
    time.sleep(1.0)
    m0 = motion(B)
    # B1 settle
    row(rows, "B1_rope_settle", "PASS" if m0.get("settledStrands", 0) > 0 and m0.get("settleMaxStretch", 1) < 0.03 and
        m0.get("settleMaxLenDev", 1) <= 0.05 else "FAIL", "MOD",
        {k: m0.get(k) for k in ("settledStrands", "settleMaxStretch", "settleMaxLenDev", "endHeaps", "laidPoints", "lastRebuildMs")})
    # L2 tangle entity + lit strips
    row(rows, "B6_tangle_lit_strips", "PASS" if m0.get("tangles", 0) >= 1 and m0.get("tangleLitStrips", 0) > 0 and m0.get("tangleDarkStrips", 1) == 0 else "FAIL",
        "MOD", {k: m0.get(k) for k in ("tangles", "tangleMinUsed", "tangleLitStrips", "tangleDarkStrips", "litStrips", "darkStrips", "stubs", "mergedStubs")})
    shot(B, "p1b_01_wide", SITE, log)
    shot(B, "p1b_02_tangle_lit_and_downed_wire", (X0 + 18, Z0 + 6, 10, 6), log, root=7)
    # B3 whip
    w_on = m0.get("whipDraws", 0)
    B.probe("set:whip=False")
    frame_fit(B, SITE)   # the shots above re-centred the camera; whip draws count only what is on screen
    m1 = motion(B)
    B.probe("set:whip=True")
    m1b = motion(B)
    # the spark rides the whip (owner 2026-11-07): the glow's point differs from the laid tip and moves between two looks, paused or not
    tips0 = (motion(B).get("sparkTips") or [])
    time.sleep(0.4)
    tips1 = (motion(B).get("sparkTips") or [])
    rode = [a for a, b in zip(tips0, tips1) if a["laid"] == b["laid"] and a["now"] != b["now"] and (a["now"] != a["laid"] or b["now"] != b["laid"])]
    row(rows, "B3c_spark_rides_whip", "PASS" if tips0 and len(rode) == len(tips0) else "FAIL", "MOD",
        {"ends": len(tips0), "rode": len(rode), "first": tips0[:2], "then": tips1[:2], "meaning": "PASS = every live floor end's spark point moves with its tail"})
    row(rows, "B3_whip_live_ends", "PASS" if w_on > 0 and m0.get("whipTails", 0) > 0 and m1.get("whipDraws") == 0 and m1b.get("whipDraws", 0) > 0 else "FAIL",
        "MOD", {"whipDraws_on": w_on, "whipTails": m0.get("whipTails"), "liveFloorEnds": m0.get("liveFloorEnds"),
                "deadFloorEnds": m0.get("deadFloorEnds"), "whipDraws_off": m1.get("whipDraws"), "whipDraws_on_again": m1b.get("whipDraws"),
                "switch": "whip"})
    # SW3/SW4 (GSS dense proofs 2026-11-12): one key flipped each, whip left ON; the control is m1b (every switch on)
    B.probe("deselect")
    sw_glow_rows(B, rows, m1b)
    # (B4_downed_wire_bursts is retired: it read the burst schedule of a live wire hanging out of a wall, and the owner's ruling of
    # 2026-11-16 ("simply not show sparking ends that are inside walls") took that wire, its schedule and its setting out of the mod.
    # M1_node_census holds the ruling instead: no live wall end at all.)
    B.probe("motionreset")
    m2 = B.probe("motion")
    s0 = m2.get("sparksThrown", 0)
    B.ticks(160)
    m3 = B.probe("motion")
    row(rows, "B4b_sparks_thrown_ticking", "PASS" if m3.get("sparksThrown", 0) > s0 else "FAIL", "MOD",
        {"sparksBefore": s0, "sparksAfter160Ticks": m3.get("sparksThrown")})
    # B4c SPARK_EFFECT_BUDGET_REWORK_1 A2: sparkIntensity scales the sparks thrown by downed wall wires (credit k per event)
    spk = {}
    for k in ("0.5", "2"):
        B.probe("set:sparkIntensity=%s" % k)
        B.probe("motionreset")
        B.ticks(900)
        spk[k] = B.probe("motion").get("sparksThrown", 0)
    B.probe("set:sparkIntensity=1")
    row(rows, "B4c_spark_intensity_scales_downed", "PASS" if spk["2"] > 0 and spk["2"] >= 2 * max(spk["0.5"], 1) else "FAIL", "MOD",
        {"sparksThrown900": spk, "liveWallEnds": m2.get("liveWallEnds")})
    # B4d SPARK_EFFECT_BUDGET_REWORK_1 A1: ONE shared spark set, capped at maxSparkingEnds in total, on-screen ends first.
    # The scene has only 2 live ends ~11 cells apart (one camera view holds both), so a powered 3-cell stub is built ~70 cells
    # away and the cap set to 1 (the same rule as "8 of many"): framed on the stub, the one chosen end must be ITS end (1 of 3
    # live ends on screen); framed on the scene, one of the scene's. Measured 2026-10-09: a whole-scene frame alone could not tell.
    fx, fz = (X0 - 70, Z0) if X0 >= 80 else (X0 + 70, Z0)
    frect = "%d,%d,8,6" % (fx - 1, fz - 1)
    OFF_SITE_RECTS.append(frect)         # review 9.8: torn down by the suite's finally even if a row below throws
    B.call("jawa/destroy_batch", rects=frect, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:" + frect)
    B.call("jawa/set_fog", action="unfog", rect=frect)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (fx, fz), faction="player")
    B.call("jawa/build_batch", ops=ops("PowerConduit", [(fx + 1, fz), (fx + 2, fz), (fx + 3, fz)]), faction="player", wipeExisting=False)
    flt = B.call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % (fx, fz), limit=3)
    fbid = next((t.get("id") or t.get("thingId") for t in flt.get("things") or []), None)
    if fbid:
        B.call("jawa/battery_set", thing=fbid, mode="setPct", value=1.0)
    B.ticks(3)
    B.probe("poll")
    B.ticks(2)
    bud = {}
    B.probe("set:maxSparkingEnds=1")
    # 2026-10-10 (full 550-mod list): frame_cell_rect KEEPS the zoom, and the camera's root size was 24 there, a view 149
    # cells wide -- framed on the stub, the scene's ends ~80 cells away were on screen too (liveEndsOnScreen 2). The 11-mod
    # tier's camera mod starts zoomed in, so it never showed. Zoom in until the view is ~40-60 cells wide (the view rect is
    # recorded): wide enough to hold both scene ends (~11 apart) round the frame point, far narrower than the stub's ~80-cell
    # distance. Not simply the closest zoom: on that list it is an 11-cell view that held neither scene end (measured root ->
    # width 11->11, 15->53, 20->107, 24->149; nonlinear, so it is searched, not computed).
    cam0 = B.call("rimworld/get_camera_state")
    rng = cam0.get("sizeRange") or {}
    for root in range(int(rng.get("min") or 11), int(rng.get("max") or 60) + 1):
        B.call("rimworld/set_camera_zoom", rootSize=root)
        if ((B.call("rimworld/get_camera_state").get("viewRect") or {}).get("width") or 0) >= 40:
            break
    for name, (cx, cz) in (("stub", (fx + 2, fz)), ("scene", (X0 + 14, Z0 + 2))):
        B.call("rimworld/frame_cell_rect", x=cx, z=cz, width=1, height=1, paddingCells=0)
        time.sleep(1.5)
        mm = B.probe("motion")
        bud[name] = {k: mm.get(k) for k in ("liveEndsAll", "liveEndsOnScreen", "sparkSet", "sparkSetOnScreen", "maxSparkingEnds")}
        bud[name]["viewWidth"] = (B.call("rimworld/get_camera_state").get("viewRect") or {}).get("width")
    B.call("rimworld/set_camera_zoom", rootSize=cam0.get("rootSize") or 24)
    B.probe("set:maxSparkingEnds=24")
    mm = B.probe("motion")
    bud["cap24"] = {k: mm.get(k) for k in ("liveEndsAll", "sparkSet", "maxSparkingEnds")}
    b4d = spark_budget_verdict(bud)
    row(rows, "B4d_spark_budget_shared_visible_first", "PASS" if b4d else "FAIL", "MOD", bud)
    B.call("jawa/destroy_batch", rects=frect, categories="All")
    if frect in OFF_SITE_RECTS:
        OFF_SITE_RECTS.remove(frect)
    inwall_hookup_rows(B, rows)
    B.ticks(2)
    B.probe("poll")
    frame_fit(B, SITE)   # 2026-10-10: the kept zoom can be a 12x6 view on the full list (B7 swayDraws 0, R2)
    # B7 (owner 2026-11-16: "Wind wasn't supposed to mess with conduit-based wiring at all"): with wind blowing, every
    # ground strand in SITE is printed once in the static mesh and none is drawn per frame, and the census geometry hash
    # is the same 30 ticks later. Calm (< 0.01) proves nothing about wind and reads UNMEASURED.
    s1 = B.probe("strands:%d,%d,%d,%d" % SITE)
    g1 = B.probe("rect:%d,%d,%d,%d" % SITE)
    B.ticks(30)
    s2 = B.probe("strands:%d,%d,%d,%d" % SITE)
    g2 = B.probe("rect:%d,%d,%d,%d" % SITE)
    wind = s1.get("windSpeed")
    dyn = sum(1 for r in (s1.get("strands") or []) + (s2.get("strands") or []) if r.get("dynamic"))
    still = (s1.get("strandCount", 0) > 0 and s1.get("badPaths") == 0 and s2.get("badPaths") == 0 and dyn == 0 and
             g1.get("geometryHash") is not None and g1.get("geometryHash") == g2.get("geometryHash"))
    row(rows, "B7_ground_cords_never_sway", ("PASS" if still else "FAIL") if (wind or 0) >= 0.01 else "UNMEASURED", "MOD",
        {"wind": wind, "strands": s1.get("strandCount"), "badPaths": [s1.get("badPaths"), s2.get("badPaths")], "dynamic": dyn,
         "geometryHash": [g1.get("geometryHash"), g2.get("geometryHash")],
         "meaning": "PASS = in wind, no ground cord in SITE is drawn per frame and its laid geometry is unchanged 30 ticks on"})
    # B5 selection highlight
    sa = B.probe("select:%d,%d" % (X0 + 5, Z0 + 3))
    h1 = motion(B, 3)
    # (no screenshot here: screenshot_cell_rect renders its own camera pass and does NOT include the per-frame
    #  Graphics.DrawMesh calls -- highlight, whip, sway -- LEARNED live 1b; an OS capture does show them)
    sb = B.probe("select:%d,%d" % (X0 + 24, Z0 + 9))
    h2 = motion(B, 3)
    B.probe("deselect")
    h3 = motion(B)
    per1, per2 = h1.get("cordsPerNet") or {}, h2.get("cordsPerNet") or {}
    hl_ok = (sa.get("success") and sb.get("success") and h1.get("highlightCords", 0) > 0 and
             h1.get("highlightCords") == per1.get(str(h1.get("selectedNet"))) and
             h2.get("highlightCords") == per2.get(str(h2.get("selectedNet"))) and h1.get("selectedNet") != h2.get("selectedNet") and
             h3.get("highlightCords") == 0)
    row(rows, "B5_selection_highlight", "PASS" if hl_ok else "FAIL", "MOD",
        {"net1": [h1.get("selectedNet"), h1.get("highlightCords"), per1.get(str(h1.get("selectedNet")))],
         "net2": [h2.get("selectedNet"), h2.get("highlightCords"), per2.get(str(h2.get("selectedNet")))],
         "stubRings": [h1.get("highlightStubs"), h2.get("highlightStubs")], "deselected": h3.get("highlightCords")})
    # SW1 (GSS dense proofs 2026-11-12): highlight off, the same net 1 selected; control h1 (highlight on)
    sw_highlight_row(B, rows, h1, X0 + 5, Z0 + 3)
    # B8 LOD by zoom
    cam = B.call("rimworld/get_camera_state")
    # HARNESS (proof_all runs 1-2, 2026-10-05): root 58 is NOT the far zoom on every camera setup -- with the tier's camera
    # mod the root range is 0.5..100 and 58 reads CurrentZoom "Middle" (measured: 58 and 60 Middle, 100 Furthest). FALSE
    # THEORY first tried: the camera was still easing (polling 5 s at 58 stayed Middle). Zoom to the camera's own maximum.
    far_root = max(58, int(((cam.get("sizeRange") or {}).get("max")) or 58))
    B.call("rimworld/set_camera_zoom", rootSize=far_root)
    t_z = time.time()
    f1 = motion(B, 3)
    while f1.get("zoom") != "Furthest" and time.time() - t_z < 5.0:
        f1 = motion(B, 2)
    # SW2 (GSS dense proofs 2026-11-12): lod off at the same far zoom; control f1 (lod on). Read before the shot moves the camera.
    sw_lod_row(B, rows, f1)
    shot_far = shot(B, "p1b_04_far_zoom_lod", (SITE[0] - 10, SITE[1] - 10, SITE[2] + 20, SITE[3] + 20), log, pad=0)
    # LEARNED run 1b-1: frame_cell_rect moves the camera but keeps a Furthest zoom; set the root back explicitly
    B.call("rimworld/set_camera_zoom", rootSize=cam.get("rootSize") or 24)
    frame_fit(B, SITE)   # 2026-10-10: the kept zoom can be a 12x6 view on the full list (B7 swayDraws 0, R2)
    f2 = motion(B, 3)
    lod_ok = f1.get("lodFarNow") and f1.get("lodEnabled", 0) > 0 and f1.get("fullEnabled") == 0 and \
        (not f2.get("lodFarNow")) and f2.get("lodEnabled") == 0 and f2.get("fullEnabled", 0) > 0
    row(rows, "B8_lod_far_zoom", "PASS" if lod_ok else "FAIL", "MOD",
        {"far": {k: f1.get(k) for k in ("zoom", "lodFarNow", "lodSubMeshes", "lodEnabled", "fullSubMeshes", "fullEnabled")},
         "close": {k: f2.get(k) for k in ("zoom", "lodFarNow", "lodEnabled", "fullEnabled")}, "camera0": cam.get("rootSize"), "farRoot": far_root, "shot": bool(shot_far)})
    # B9 cutscene guard (state read; a gravship launch is not staged here)
    row(rows, "B9_cutscene_guard_idle", "PASS" if f2.get("cutsceneInProgress") is False and f2.get("cutsceneHides") is False else "FAIL",
        "MOD", {k: f2.get(k) for k in ("cutsceneInProgress", "cutsceneHides", "cutsceneSkips")})
    shot(B, "p1b_05_downed_wire_close", (X0 + 23, Z0 + 7, 5, 4), log, root=4)
    # B6 strips go dark when the field's net is dead (one 250-tick poll, no manual poll)
    if bat2:
        B.call("jawa/battery_set", thing=bat2, mode="setPct", value=0.0)
    B.ticks(260)
    frame_fit(B, SITE)
    d1 = motion(B)
    shot(B, "p1b_06_tangle_dark", (X0 + 18, Z0 + 6, 10, 6), log, root=7)
    row(rows, "B6b_strips_dark_when_dead", "PASS" if d1.get("tangleDarkStrips", 0) > 0 and d1.get("tangleLitStrips") == 0 else "FAIL", "MOD",
        {k: d1.get(k) for k in ("tangleLitStrips", "tangleDarkStrips", "litStrips", "darkStrips", "liveWallEnds")})
    if bat2:
        B.call("jawa/battery_set", thing=bat2, mode="setPct", value=1.0)
    B.probe("set:style=StarWarsJawa")              # back to the shipped default look for the rows after lane A
    B.ticks(2)
    B.ticks(2)
    # M10 the messiness (tangle threshold) setting changes the census on the same field
    B.probe("set:tangleMin=20")
    t20 = motion(B)
    B.probe("set:tangleMin=6")
    t6 = motion(B)
    B.probe("set:tangleMin=9")
    row(rows, "M10_tangle_threshold_setting", "PASS" if t20.get("tangles") == 0 and t6.get("tangles", 0) >= 1 else "FAIL", "MOD",
        {"tangleMin20": t20.get("tangles"), "tangleMin6": t6.get("tangles")})
    dive_through_live(B, rows, log)
    slide_under_live(B, rows, log)
    hidden_conduit_hookup_live(B, rows)
    row(rows, "P1B_perf_rebuild", "PASS" if (m0.get("lastRebuildMs") or 0) > 0 else "UNMEASURED", "MOD",
        {"lastRebuildMs": m0.get("lastRebuildMs"), "laidPoints": m0.get("laidPoints"), "note": "first C# rebuild timing; no bar set"})
    same_frame_dirty_live(B, rows)


def same_frame_dirty_live(B, rows):
    """GPT pre-release A8 (PLAUSIBLE): a visible dirty event landing after this frame's rebuild may be dropped by the
    builtFrame latch (PiecesForSection rebuilds only when Time.frameCount != builtFrame). The probe's sameframe: verb does
    it all inside ONE frame (it runs in MapComponentUpdate): Rebuild(), one steel wall on a plain floor strand's middle
    cell in SITE (on screen), then vanilla Section.TryUpdate on the sections around it, which regenerates our layer and
    consumes the dirty flags. Two frames later `fresh` (a from-scratch build) must match the laid pieces and `strands:`
    must show every strand drawn by exactly one path. A wall that does not change the route proves nothing: SITE."""
    frame_fit(B, SITE)                        # on screen: the dirty patch leaves on-screen sections to the layer itself
    B.ticks(2)
    try:
        sf = B.probe("sameframe:%d,%d,%d,%d" % SITE)
        B.ticks(2)
        motion(B, 2)                          # >= 2 drawn frames after the probe frame (B.ticks alone may not render)
        fr = B.probe("fresh")
        st = B.probe("strands:%d,%d,%d,%d" % SITE)
    finally:                                  # review: the wall never outlives the row
        cl = B.probe("sameframe:clear")
    B.ticks(2)
    d = {k: sf.get(k) for k in ("success", "error", "cell", "oneFrame", "onScreen", "sectionsTried", "sectionsRegenerated",
                                "wallChangesRoute", "inFrameStale", "preHash", "afterRegenHash", "freshHash")}
    d.update({"fresh": {k: fr.get(k) for k in ("edges", "same", "different", "missing", "extra")},
              "badPaths": st.get("badPaths"), "cleared": cl.get("destroyed")})
    if not sf.get("success") or not sf.get("oneFrame") or not sf.get("onScreen") or not sf.get("wallChangesRoute") \
            or not sf.get("sectionsRegenerated") or not fr.get("success") or not fr.get("edges"):
        row(rows, "A8_same_frame_dirty_not_dropped", "UNMEASURED", "SITE", d)
        return
    ok = fr.get("different") == 0 and fr.get("missing") == 0 and fr.get("extra") == 0 and st.get("badPaths") == 0
    row(rows, "A8_same_frame_dirty_not_dropped", "PASS" if ok else "FAIL", "MOD", d)


def dive_through_live(B, rows, log):
    """M11 (diveThrough, default on; review 2026-10-11: the one Mod Settings field no live row flipped). A heater sealed
    in a steel ring has no walkable cord route to its conduit: ON its cord dives through the ring (census `dives` up,
    a StubWall plate each side); OFF the same lead is drawn unroutable and dives nothing. A planted control: the ring
    must survive and the heater must have joined the graph as a consumer (it hooks up to the main run on the next tick),
    or the row is SITE, never a MOD pass or fail."""
    hx, hz = POCKET_HEATER
    base = B.probe("census")
    w = B.call("jawa/build_batch", ops=ops("Wall", POCKET_RING), stuff="Steel", faction="player")
    h = B.call("jawa/build_batch", ops="Heater:%d,%d,0" % (hx, hz), faction="player", wipeExisting=False)
    B.ticks(2)                       # the connector hooks up on the next tick (LEARNED, seed): rebuild only after it has
    try:
        B.probe("set:diveThrough=True")
        B.probe("rebuild")
        B.ticks(2)
        on = B.probe("census")
        B.probe("set:diveThrough=False")
        B.probe("rebuild")
        B.ticks(2)
        off = B.probe("census")
    finally:
        B.probe("set:diveThrough=True")
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % POCKET_RECT, categories="Building")
        B.probe("rebuild")
    keys = ("dives", "unroutable", "pieces", "decals")
    cons = [(c.get("nodeTypes") or {}).get("consumer", 0) for c in (base, on)]
    d = {"on": {k: on.get(k) for k in keys}, "off": {k: off.get(k) for k in keys},
         "ring": w.get("survived"), "heater": h.get("survived"), "consumers": cons}
    log.append({"M11_dive_through": d})
    if w.get("survived") != len(POCKET_RING) or not h.get("survived") or on.get("dives") is None or cons[1] <= cons[0]:
        # no sealed pocket, a heater that never hooked up, or an old probe without `dives`
        row(rows, "M11_dive_through_setting", "FAIL", "SITE", d)
        return
    ok = (on.get("dives", 0) - off.get("dives", 0) >= 1) and (off.get("unroutable", 0) - on.get("unroutable", 0) >= 1)
    row(rows, "M11_dive_through_setting", "PASS" if ok else "FAIL", "MOD", d)


SLIDE_FRAC = 0.18                    # CordGraph.SlideFrac
PLUG_OUT = 0.08                      # CordGraph.PlugPoint: the plug sits 0.08 outside the footprint side
FRAC_TOL = 0.025                     # 0.18+tol < 0.25-tol: the ON and OFF fraction sets never overlap


def plug_tip(poly, fp):
    """The plug point of one laid cord strand into a machine of footprint fp = (x0, z0, w, h), from the rect census
    polyline (stride 1). IntoArt appends the run from the plug point on into the centroid, so walk from the end that
    sits on the centroid outward; the first vertex at least 0.07 outside the footprint is the plug point (the slide's
    carry samples reach only 0.045 outside, the straight run's last sample 0.03). None when no end is on the centroid.
    Returns (x, z, side, frac): side 'x' when the plug is off an x side (its along coordinate is z), frac = the along
    coordinate's fraction within its cell."""
    if not poly or len(poly) < 2:
        return None
    x0, z0, w, h = fp
    x1, z1 = x0 + w, z0 + h
    cx, cz = x0 + w / 2.0, z0 + h / 2.0

    def near_c(p):
        return abs(p[0] - cx) < 0.06 and abs(p[1] - cz) < 0.06
    if near_c(poly[-1]):
        walk = list(reversed(poly))
    elif near_c(poly[0]):
        walk = list(poly)
    else:
        return None
    for x, z in walk:
        ox, oz = max(x0 - x, x - x1, 0.0), max(z0 - z, z - z1, 0.0)
        if max(ox, oz) >= 0.07:
            side = "x" if ox >= oz else "z"
            along = z if side == "x" else x
            return (x, z, side, round(along - math.floor(along), 4))
    return None


def slide_under_verdict(tips, slide_on):
    """M12 slideUnder, one side. ON every plug point sits SlideFrac (0.18) in from a corner of its cell along the side
    (0.18 or 0.82); OFF it sits on the hookup's cell centre clamped 0.25 in from the footprint corners (0.25, 0.5 or
    0.75). No tip -> (UNMEASURED, SITE): the heater never hooked up, the row could not ask."""
    if not tips:
        return "UNMEASURED", "SITE"
    targets = (SLIDE_FRAC, 1 - SLIDE_FRAC) if slide_on else (0.25, 0.5, 0.75)
    ok = all(any(abs(t[3] - g) <= FRAC_TOL for g in targets) for t in tips)
    return ("PASS" if ok else "FAIL"), "MOD"


def slide_under_live(B, rows, log):
    """M12a/M12b (slideUnder, default on; GSS_SWITCHES_PROVE_LAST_FOUR_STANDING). A lone heater north of the main run
    (the M11 pocket cell, ring gone) cords to the conduit.
    PROVE  set:slideUnder=False / True, rebuild, rect census polylines (stride 1) -> plug_tip() of every strand that ends
           on the heater's centroid; geometryHash of the rect each way.
    EXPECT OFF: every plug fraction in {0.25, 0.5, 0.75} (+-0.025); ON: every one in {0.18, 0.82}; the hash differs
           ON vs OFF and the restored setting reads back (census settings) as it was before the row.
    LIES   a deployed build whose CordGraph.PlugPoint changed its constants reads FAIL, not a lie; a cord into some other
           machine whose end also lies on the heater centre would be counted (none in this rect); fewer than one strand
           each way is UNMEASURED/SITE, never a pass. It reads the laid geometry, not the drawn picture."""
    hx, hz = POCKET_HEATER
    rect = "%d,%d,%d,%d,200000" % (X0 + 3, Z0 + 3, 5, 9)
    fp = (hx, hz, 1, 1)
    prior = (B.probe("census").get("settings") or {}).get("slideUnder")
    h = B.call("jawa/build_batch", ops="Heater:%d,%d,0" % (hx, hz), faction="player", wipeExisting=False)
    B.ticks(2)                       # the connector hooks up on the next tick (as M11)
    res = {}
    try:
        for val in ("False", "True"):
            s = B.probe("set:slideUnder=%s" % val)
            B.probe("rebuild")
            B.ticks(2)
            rc = B.probe("rect:" + rect)
            tips = [t for t in (plug_tip(p, fp) for p in rc.get("polylines") or []) if t]
            res[val] = {"readback": s.get("value"), "hash": rc.get("geometryHash"), "stride": rc.get("polyStride"),
                        "tips": tips, "rectOk": bool(rc.get("success"))}
    finally:
        back = "True" if prior not in ("True", "False") else prior
        B.probe("set:slideUnder=%s" % back)
        B.call("jawa/destroy_batch", rects="%d,%d,1,1" % (hx, hz), categories="Building")
        B.probe("rebuild")
        after = (B.probe("census").get("settings") or {}).get("slideUnder")
    off, on = res.get("False", {}), res.get("True", {})
    d = {"heater": h.get("survived"), "off": off, "on": on, "prior": prior, "restored": after}
    log.append({"M12_slide_under": d})
    if after != back:
        row(rows, "M12_restore_setting", "FAIL", "HARNESS", {"prior": prior, "restored": after})
    ids = (("M12a_slide_under_off_plug_on_cell_centre", off, False, "False"),
           ("M12b_slide_under_on_plug_off_centre", on, True, "True"))
    stride1 = all(str(x.get("stride")) == "1" for x in (off, on))
    for rid, side, slide_on, want in ids:
        if not h.get("survived") or not side.get("rectOk") or not stride1:
            row(rows, rid, "UNMEASURED", "SITE" if not h.get("survived") else "HARNESS", d)
            continue
        st, cl = slide_under_verdict(side.get("tips"), slide_on)
        if st == "PASS" and (side.get("readback") != want or on.get("hash") == off.get("hash")):
            st = "FAIL"              # the switch did not take, or the geometry did not move
        row(rows, rid, st, cl, {"readback": side.get("readback"), "fracs": [t[3] for t in side.get("tips") or []],
                                "hashOff": off.get("hash"), "hashOn": on.get("hash"), "tips": side.get("tips")})


# ---- SW rows (GSS dense proofs 2026-11-12, plan D:\ClaudeWork\rimmandrake\conductor\proofs_20261112\GSS\plan.md) ----
# Each row flips ONE settings key, reads the game, restores the key and reads the restore back. The control is a read
# the block already took with every switch on (h1, f1, m1b, the ON arm), so each row can fail by itself. A control that
# saw nothing, or a readback that did not take, is UNMEASURED/HARNESS, never PASS. The detail names the key ("switch"),
# which is how mod_completion credits the switch.

def sw_set(B, key, val):
    """set:key=val; the game's own readback of the field ("True"/"False"), or None when the probe refused."""
    r = B.probe("set:%s=%s" % (key, val))
    return r.get("value") if r.get("success") else None


def sw_restore(B, rows, rid, key, val):
    """Put the key back; a restore that does not read back is a HARNESS row (every later row would run on it)."""
    got = sw_set(B, key, val)
    if got != str(val):
        row(rows, rid + "_restore", "FAIL", "HARNESS", {"switch": key, "want": str(val), "readback": got})
    return got == str(val)


def sw_row(rows, rid, ok, control_ok, readback_ok, d):
    if not control_ok or not readback_ok:
        row(rows, rid, "UNMEASURED", "HARNESS", dict(d, why="control saw nothing" if not control_ok else "setting did not read back"))
    else:
        row(rows, rid, "PASS" if ok else "FAIL", "MOD", d)


def sw_glow_rows(B, rows, m_on):
    """SW3 breakReadout off: no spark glow AND no whip. SW4 sparksOnlyOverlay on, overlay shut: no glow, but the whip
    still draws (its gate is whip && breakReadout), so SW4 cannot pass by the readout being dead as a whole."""
    ctl = m_on.get("glowDraws", 0) > 0 and m_on.get("whipDraws", 0) > 0
    rb = sw_set(B, "breakReadout", False)
    off = motion(B)
    back = sw_restore(B, rows, "SW3_break_readout_off_no_glow_no_whip", "breakReadout", True)
    again = motion(B)
    sw_row(rows, "SW3_break_readout_off_no_glow_no_whip",
           off.get("glowDraws") == 0 and off.get("whipDraws") == 0 and again.get("glowDraws", 0) > 0, ctl, rb == "False" and back,
           {"switch": "breakReadout", "control_glow_whip": [m_on.get("glowDraws"), m_on.get("whipDraws")],
            "off_glow_whip": [off.get("glowDraws"), off.get("whipDraws")], "restored_glow": again.get("glowDraws"),
            "meaning": "PASS = readout off draws no spark and no whip; on again, sparks return"})
    rb = sw_set(B, "sparksOnlyOverlay", True)
    only = motion(B)
    back = sw_restore(B, rows, "SW4_sparks_only_overlay_shut_no_glow", "sparksOnlyOverlay", False)
    again = motion(B)
    sw_row(rows, "SW4_sparks_only_overlay_shut_no_glow",
           only.get("glowDraws") == 0 and only.get("whipDraws", 0) > 0 and again.get("glowDraws", 0) > 0, ctl, rb == "True" and back,
           {"switch": "sparksOnlyOverlay", "control_glow_whip": [m_on.get("glowDraws"), m_on.get("whipDraws")],
            "only_glow_whip": [only.get("glowDraws"), only.get("whipDraws")], "restored_glow": again.get("glowDraws"),
            "untested": "the overlay-OPEN half (no bridge tool opens the power overlay)",
            "meaning": "PASS = with the overlay shut no spark draws, the whip still does; option off, sparks return"})


def sw_highlight_row(B, rows, h_on, x, z):
    """SW1 highlight off: the same cell selected, the same net reported, and no ring drawn. Control h_on (highlight on)."""
    ctl = h_on.get("highlightCords", 0) > 0 and h_on.get("selectedNet") is not None
    rb = sw_set(B, "highlight", False)
    sel = B.probe("select:%d,%d" % (x, z))
    off = motion(B, 3)
    B.probe("deselect")
    back = sw_restore(B, rows, "SW1_highlight_off_draws_no_ring", "highlight", True)
    sw_row(rows, "SW1_highlight_off_draws_no_ring",
           off.get("highlightCords") == 0 and off.get("selectedNet") == h_on.get("selectedNet"),
           ctl and bool(sel.get("success")), rb == "False" and back,
           {"switch": "highlight", "control": [h_on.get("selectedNet"), h_on.get("highlightCords")],
            "off": [off.get("selectedNet"), off.get("highlightCords")],
            "meaning": "PASS = the same net is selected and no cord is ringed"})


def sw_lod_row(B, rows, f_on):
    """SW2 lod off at the far zoom: the full mesh draws and no LOD mesh does; on again, LOD returns. Control f_on.
    FarNow is gated on the setting (SectionLayer_RM_MessyCords.FarNow), so with lod off it reads false at the same zoom.
    (mod_completion skips keys under 4 letters, so this row cannot credit 'lod'; lesson filed 2026-11-12.)"""
    ctl = bool(f_on.get("lodFarNow")) and f_on.get("lodEnabled", 0) > 0 and f_on.get("fullEnabled") == 0
    rb = sw_set(B, "lod", False)
    off = motion(B, 3)
    back = sw_restore(B, rows, "SW2_lod_off_far_zoom_draws_full", "lod", True)
    again = motion(B, 3)
    sw_row(rows, "SW2_lod_off_far_zoom_draws_full",
           off.get("zoom") == f_on.get("zoom") and not off.get("lodFarNow") and off.get("lodEnabled") == 0 and off.get("fullEnabled", 0) > 0 and
           again.get("lodEnabled", 0) > 0 and again.get("fullEnabled") == 0, ctl, rb == "False" and back,
           {"switch": "lod", "control": {k: f_on.get(k) for k in ("zoom", "lodFarNow", "lodEnabled", "fullEnabled")},
            "off": {k: off.get(k) for k in ("zoom", "lodFarNow", "lodEnabled", "fullEnabled")},
            "restored": {k: again.get(k) for k in ("lodEnabled", "fullEnabled")},
            "meaning": "PASS = far zoom with lod off draws the full cord, none of the LOD cord; on again, LOD only"})


def _sw_hookup_arm(B, x0, z0):
    """One ordinary conduit line and a lamp in the pocket; the census hookup counters before and after, then cleared."""
    before = B.probe("census")
    try:
        c = B.call("jawa/build_batch", ops=";".join("PowerConduit:%d,%d" % (x0 + i, z0) for i in range(5)), faction="player", wipeExisting=False)
        lamp = B.call("jawa/build_batch", ops="StandingLamp:%d,%d,0" % (x0 + 2, z0 + 3), faction="player", wipeExisting=False)
        frame_fit(B, POCKET_RECT)
        B.ticks(3)
        after = B.probe("census")
    finally:
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % POCKET_RECT, categories="Building")
    built = bool(c.get("survived")) and bool(lamp.get("survived")) and after.get("hookupWiresSuppressed") is not None
    return built, {k: int(after.get(k) or 0) - int(before.get(k) or 0) for k in ("hookupWiresSuppressed", "hookupCablesPrinted")}


def sw_hookup_row(B, rows):
    """SW5 hideHookupWires off: the same pocket recipe moves neither hookup counter (vanilla's wire prints). The ON arm,
    run first on the same recipe, must have suppressed at least one hookup, or the OFF arm exercised nothing."""
    x0, z0 = POCKET_RECT[0], POCKET_RECT[1]
    built_on, on = _sw_hookup_arm(B, x0, z0)
    rb = sw_set(B, "hideHookupWires", False)
    try:
        built_off, off = _sw_hookup_arm(B, x0, z0)
    finally:
        back = sw_restore(B, rows, "SW5_hide_hookup_off_leaves_vanilla_wire", "hideHookupWires", True)
    sw_row(rows, "SW5_hide_hookup_off_leaves_vanilla_wire",
           off["hookupWiresSuppressed"] == 0 and off["hookupCablesPrinted"] == 0,
           built_on and built_off and on["hookupWiresSuppressed"] >= 1, rb == "False" and back,
           {"switch": "hideHookupWires", "on_arm": on, "off_arm": off,
            "meaning": "PASS = with the option off the mod neither hides nor redraws a conduit hookup"})


def _sw_dump_opt(B, name):
    r = B.probe("worlddump:" + name)
    try:
        with open(r.get("path") or "", encoding="utf-8") as f:
            opt = json.load(f).get("opt") or {}
    except (OSError, ValueError):
        return None, r.get("path")
    try:
        os.remove(r["path"])           # a scratch dump: leave GssWorlds as it was
    except OSError:
        pass
    return opt, r.get("path")


def sw_needless_row(B, rows):
    """SW6 needlessLoops off reaches the cord builder's options (opt.needless). The drawing effect (no spur) is the
    offline SelfTest's; this row proves the live switch is the one the builder reads. Control: the dump with it on."""
    on, p_on = _sw_dump_opt(B, "gss_sw6_on")
    rb = sw_set(B, "needlessLoops", False)
    try:
        off, p_off = _sw_dump_opt(B, "gss_sw6_off")
    finally:
        back = sw_restore(B, rows, "SW6_needless_loops_off_reaches_builder", "needlessLoops", True)
    sw_row(rows, "SW6_needless_loops_off_reaches_builder",
           off is not None and off.get("needless") is False,
           on is not None and on.get("needless") is True, rb == "False" and back,
           {"switch": "needlessLoops", "on": (on or {}).get("needless"), "off": (off or {}).get("needless"), "dumps": [p_on, p_off],
            "untested": "the spur's absence in the drawing (offline SelfTest)",
            "meaning": "PASS = the builder's options read needless false with the switch off, true with it on"})


def hidden_conduit_hookup_live(B, rows):
    """GSS_HOOKUP_CABLE_PROBE_HIDDEN_CONDUIT, GPT pre-release B13 (PLAUSIBLE): a device hooked to a HIDDEN conduit is classed
    PatchCable, and the hookup patch then PRINTS the look's thick cable to it, if vanilla reaches PrintWirePieceConnecting for
    hidden conduit at all. A lamp 3 cells from a hidden-conduit line (the M11 pocket, cleared by then): the census counter
    hookupCablesPrinted must not move. A rise confirms B13 (a cosmetic call for the owner); no HiddenConduit def is UNMEASURED.
"""
    x0, z0 = POCKET_RECT[0], POCKET_RECT[1]
    before = B.probe("census")
    try:
        hc = B.call("jawa/build_batch", ops=";".join("HiddenConduit:%d,%d" % (x0 + i, z0) for i in range(5)), faction="player", wipeExisting=False)
        lamp = B.call("jawa/build_batch", ops="StandingLamp:%d,%d,0" % (x0 + 2, z0 + 3), faction="player", wipeExisting=False)
        frame_fit(B, POCKET_RECT)    # the hookup is PRINTED on section regeneration, which needs the section on screen
        B.ticks(3)
        after = B.probe("census")
    finally:                         # review: never leave the line or the lamp in later rows' pocket
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % POCKET_RECT, categories="Building")
    d = {"hidden": hc.get("survived"), "lamp": lamp.get("survived"),
         "printed": [before.get("hookupCablesPrinted"), after.get("hookupCablesPrinted")],
         "suppressed": [before.get("hookupWiresSuppressed"), after.get("hookupWiresSuppressed")]}
    # review: the hookup must have been printed at all (cable printed or wire suppressed), or the row exercised nothing
    hooked = (int(after.get("hookupCablesPrinted") or 0) + int(after.get("hookupWiresSuppressed") or 0)) - \
             (int(before.get("hookupCablesPrinted") or 0) + int(before.get("hookupWiresSuppressed") or 0))
    d["hookupPrints"] = hooked
    if not hc.get("survived") or not lamp.get("survived") or after.get("hookupCablesPrinted") is None or hooked < 1:
        row(rows, "B13_hidden_conduit_hookup_not_drawn", "UNMEASURED", "SITE", d)
    else:
        moved = int(after["hookupCablesPrinted"]) - int(before.get("hookupCablesPrinted") or 0)
        row(rows, "B13_hidden_conduit_hookup_not_drawn", "PASS" if moved == 0 else "FAIL", "MOD", dict(d, moved=moved))
    sw_hookup_row(B, rows)
    sw_needless_row(B, rows)


# ============================================================================ lane C: art styles (live)
STYLES = ["StarWarsJawa", "StarWars", "ExtensionCord", "Cybertek"]


def style_live(B, rows, log, shots_prefix=None):
    """ST rows: every style loads every texture it needs (no null / bad / missing material, fallbacks only to
    the Jawa slots no family has art for), switching re-prints the section meshes with that style's strand,
    the extension-cord colour modes, the settings file round trip, and a clean return to the default."""
    per, st1 = {}, {}
    for st in STYLES:
        B.probe("set:style=%s" % st)
        B.ticks(1)
        time.sleep(0.5)
        c = B.probe("census")
        sp = B.probe("styles")
        per[st] = sp
        log.append({"style": st, "styles": sp})
        fb = set(sp.get("fallbacks") or [])
        allowed = set() if st == "StarWarsJawa" else ALLOWED_FALLBACKS
        ok = (sp.get("success") and not sp.get("nulls") and not sp.get("bad") and not sp.get("missing") and fb <= allowed and
              sp.get("builtKey") == sp.get("currentKey") and (sp.get("installed") or {}).get(st) and (c.get("layerVerts") or 0) > 0)
        st1[st] = {"ok": bool(ok), "strandTex": sp.get("strandTex"), "fallbacks": sorted(fb), "nulls": sp.get("nulls"),
                   "bad": sp.get("bad"), "missing": sp.get("missing"), "layerVerts": c.get("layerVerts")}
        if shots_prefix:
            shots_prefix(st)
    # ST1 x4 -> ONE row (consolidation doc section 2 "Core": "ST1 x4 (each look's textures load) -> 1 consolidated
    # row"); the detail names every look and the failing one(s), so no detection is lost.
    row(rows, "ST1_styles_textures_load", "PASS" if all(v["ok"] for v in st1.values()) else "FAIL", "MOD",
        {"failing": [k for k, v in st1.items() if not v["ok"]], "perStyle": st1})
    strand_sets = {st: tuple(per[st].get("strandTex") or []) for st in STYLES}
    distinct = len(set(strand_sets.values())) == len(STYLES)
    printed_ok = {st: any(t in (per[st].get("printedTex") or {}) for t in strand_sets[st]) and
                  not any(t in (per[st].get("printedTex") or {}) for o in STYLES if o != st for t in strand_sets[o] if t not in strand_sets[st])
                  for st in STYLES}
    plug_ids = {st: ((per[st].get("slots") or {}).get("Plug") or {}).get("id") for st in STYLES}
    # owner review 2026-10-04 B12: the Modern (ExtensionCord) look's overhead lines stay BLACK while its floor cords are
    # multi-coloured, so its span cable is the black rubber strand, not its first floor strand
    # f3be8bcd3a: the Scrapper (StarWarsJawa) floor cord became spliced salvage (Strand_ScrapTaped); its overhead and fallen wires keep Strand_Jawa
    span_want = {st: ("Strand_BlackRubber" if st == "ExtensionCord" else "Strand_Jawa" if st == "StarWarsJawa"
                      else (strand_sets[st][0] if strand_sets[st] else None)) for st in STYLES}
    span_ok = {st: per[st].get("aerialSpanTex") == span_want[st] for st in STYLES}
    row(rows, "ST2_switch_changes_textures", "PASS" if distinct and all(printed_ok.values()) and len(set(plug_ids.values())) == len(STYLES)
        and all(span_ok.values()) else "FAIL", "MOD",
        {"strandTex": strand_sets, "printedOnlyOwnStrand": printed_ok, "plugTexIds": plug_ids, "aerialSpanFollows": span_ok,
         "rebuilds": [per[st].get("rebuilds") for st in STYLES]})
    # extension cords: mixed = 5 colours, one per net (every piece of one net the same colour); single = one colour
    B.probe("set:style=ExtensionCord")
    B.probe("set:extCordColorMode=Mixed")
    B.ticks(1)
    mx = B.probe("styles")
    B.probe("set:extCordColor=2")
    B.probe("set:extCordColorMode=Single")
    B.ticks(1)
    time.sleep(0.5)
    sg = B.probe("styles")
    pt = sg.get("printedTex") or {}
    other = [k for k in pt if k.startswith("Strand_") and k != "Strand_Brown" and "(lod)" not in k]
    nets_ok = sum((mx.get("netsPerVariant") or {}).values()) == mx.get("cordNets")   # each net in exactly one variant
    row(rows, "ST3_extcord_colour_modes", "PASS" if mx.get("variantCount") == 5 and nets_ok and sg.get("variantCount") == 1 and
        sg.get("strandTex") == ["Strand_Brown"] and "Strand_Brown" in pt and not other else "FAIL", "MOD",
        {"mixed": {k: mx.get(k) for k in ("variantCount", "piecesPerVariant", "netsPerVariant", "cordNets")},
         "single": {"strandTex": sg.get("strandTex"), "printed": pt}})
    B.probe("set:extCordColorMode=Mixed")
    B.probe("set:extCordColor=0")
    # the settings file round trip (written, reset in memory, read back), then the pre-test values restored
    rt = B.probe("settingsroundtrip")
    row(rows, "ST4_settings_roundtrip", "PASS" if rt.get("readBack") == "Cybertek/Single/3" and rt.get("afterReset") != rt.get("readBack")
        and rt.get("fileHadStyle") and rt.get("fileHadMode") and not rt.get("restoredFileHasCybertek") else "FAIL", "MOD", rt)
    # restore cleanly: the default style is back, same textures as the first read, master switch still works
    B.probe("set:style=StarWarsJawa")
    B.probe("set:enabled=False")
    off = B.probe("census")
    B.probe("set:enabled=True")
    B.ticks(1)
    time.sleep(0.5)
    on = B.probe("census")
    back = B.probe("styles")
    row(rows, "ST5_restore_default_and_master", "PASS" if back.get("strandTex") == list(strand_sets["StarWarsJawa"]) and
        not off.get("layerVisible") and on.get("layerVisible") and (on.get("layerVerts") or 0) > 0 and not back.get("nulls") else "FAIL",
        "MOD", {"strandTex": back.get("strandTex"), "offVisible": off.get("layerVisible"), "onVerts": on.get("layerVerts"),
                "printed": back.get("printedTex")})
    return per


AERIAL_RECT = (88, 178, 46, 20)        # validation_aerial.SITE (kept literal: that module imports this one)
SHOT_NAMES = {"StarWarsJawa": "jawa", "StarWars": "starwars", "ExtensionCord": "extcord", "Cybertek": "cybertek"}


def run_style_shots():
    """Screenshot each style on the same scenes from the same rects: the cord site and the aerial site."""
    B = Bridge()
    log, rows = [], []

    def snap(st):
        n = SHOT_NAMES[st]
        shot(B, "style_" + n, SITE, log)
        shot(B, "style_" + n + "_aerial", AERIAL_RECT, log)
    style_live(B, rows, log, shots_prefix=snap)
    B.probe("set:style=ExtensionCord")
    B.probe("set:extCordColor=2")
    B.probe("set:extCordColorMode=Single")
    B.ticks(1)
    shot(B, "style_extcord_single_brown", SITE, log)
    B.probe("defaults")
    B.ticks(1)
    out = os.path.join(HERE, "northstar", "validation_styles_%s.json" % time.strftime("%Y%m%dT%H%M%S"))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"mode": "style-shots", "rows": rows, "log": log}, f, indent=1, default=str)
    bad = [r for r in rows if r["status"] != "PASS"]
    print("style-shots: %d rows, %d not PASS -> %s" % (len(rows), len(bad), out))
    return 1 if bad else 0


# ============================================================================ save-load / M9 (own modes)
def reveal(B, rect, ticks=30):
    """validation_core.reveal (moved at the hose port: it now walks the colonist through B's OWN probe, so Gimme Some
    Slack's harness no longer needs FlowWorks' HoseProbe)."""
    return VC.reveal(B, rect, ticks)


def frame_fit(B, rect, pad=1):
    """frame_cell_rect, then zoom OUT until the camera's view rect holds the whole rect. 2026-10-10 (550-mod list):
    frame_cell_rect keeps the zoom, and that list's camera sat at root 11 = a 12x6-cell view, so a 46x20 site showed two
    of its four masts (R2 topDraws 2). Returns the camera state read last."""
    x, z, w, h = rect
    B.call("rimworld/frame_cell_rect", x=x, z=z, width=w, height=h, paddingCells=pad)
    cam = B.call("rimworld/get_camera_state")
    rng = cam.get("sizeRange") or {}
    root = int(cam.get("rootSize") or rng.get("min") or 11)
    top = int(rng.get("max") or 60)
    while root < top:
        v = cam.get("viewRect") or {}
        if v and v.get("minX", 1e9) <= x - pad and v.get("minZ", 1e9) <= z - pad and \
                v.get("maxX", -1) >= x + w - 1 + pad and v.get("maxZ", -1) >= z + h - 1 + pad:
            break
        root += 1
        B.call("rimworld/set_camera_zoom", rootSize=root)
        B.call("rimworld/frame_cell_rect", x=x, z=z, width=w, height=h, paddingCells=pad)
        cam = B.call("rimworld/get_camera_state")
    return cam


def _frame_poll_census(B):
    B.call("rimworld/frame_cell_rect", x=SITE[0], z=SITE[1] - 6, width=SITE[2], height=SITE[3] + 6, paddingCells=1)
    B.ticks(2)                       # nets + hookups form on the next tick (LEARNED, seed)
    time.sleep(1.0)
    B.probe("poll")
    return B.probe("census")


# CableTie: the tie on a slack lead, placed along the lay's own curve (CordBuilder slackTies), so its count follows the curve.
LAY_ONLY_DECALS = ("CableTie",)


def _cord_set(c):
    """What a save and load of laid cords must keep, at the level of play (CHARTER §A test is as strict as the harm it guards):
    which cords exist (each edge by its two ends), the grid's node kinds and conduit cells, the cord count, each end's cell, wall
    and live state, and the decals that carry meaning (plugs, junctions, stubs, strips, frays, outlets). May differ: the lay, which
    GSS makes again after every load (geometryHash, each edge's hash value, the strand count, the CableTie count). Owner 2026-10-22
    on identical polylines after a load: "Strike that"; 2026-11-27: "the precise curves chosen by GSS" do not matter. A field not
    named here is not read."""
    return {"cords": sorted(c.get("edgeHashes") or {}), "nodeTypes": c.get("nodeTypes"),
            "decals": {k: v for k, v in sorted((c.get("decals") or {}).items()) if k not in LAY_ONLY_DECALS},
            "conduitCells": c.get("conduitCells"), "cordEdges": c.get("cordEdges"),
            "ends": sorted((tuple(e["cell"]), e.get("wall"), e.get("netLive"), e.get("registryLive")) for e in c.get("ends") or [])}


def run_save_load(args):
    """On whatever scene the current map holds (run after --live): census, save under a NEW name with the Saves
    folder stat'd before/after (save_game has written the current slot instead of the name), load it."""
    B = Bridge()
    rows = []
    res = {"mod": MOD, "mode": "save-load", "tier": TIER, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}
    name = args.save_load
    ca = _frame_poll_census(B)
    if not ca.get("edgeHashes"):
        row(rows, "SAVE_precondition", "FAIL", "SITE", "no cords on the current map to compare: %s" % str(ca)[:200])
        return res
    before = _saves_stat()
    if name + ".rws" in before:
        row(rows, "SAVE_precondition", "FAIL", "HARNESS", "%s.rws already exists; pick a new name" % name)
        return res
    sv = B.call("rimworld/save_game", saveName=name)
    _wait_saved(name)
    after = _saves_stat()
    new = sorted(set(after) - set(before))
    changed = sorted(n for n in before if n in after and after[n] != before[n])
    gone = sorted(set(before) - set(after))
    ok_save = new == [name + ".rws"] and not changed and not gone
    row(rows, "SAVE_landed_new_file_only", "PASS" if ok_save else "FAIL", "HARNESS",
        {"new": new, "changed": changed, "gone": gone, "size": after.get(name + ".rws"), "tool": sv.get("success")})
    if not ok_save:
        res["aborted"] = "save did not land as a new file only -- not loading"
        return res
    with open(os.path.join(SAVES, name + ".rws"), "rb") as f:
        blob = f.read()
    hits = [blob[max(0, i - 120):i + 80].decode("utf-8", "replace") for i in _find_all(blob, b"GimmeSomeSlack")]
    res["save_mentions"] = hits
    # Run 2026-10-02: the save held <li Class="RimMandrake.GimmeSomeSlack.RM_MapComponent_CordGraph" />, which made a
    # mod-less load log two red errors (M9). Nothing of ours may be in a save; the packageId in the mod list is
    # lowercase and does not match this needle.
    row(rows, "M9a_save_holds_nothing_of_ours", "PASS" if not hits else "FAIL", "MOD",
        {"count": len(hits), "first": [h.strip()[-160:] for h in hits[:4]]})
    ld = B.call("rimworld/load_game", saveName=name)
    ok, waited = _wait_playing(B)
    if not ok:
        row(rows, "SAVE_load", "FAIL", "SITE", {"load": ld.get("success"), "state": waited})
        return res
    row(rows, "SAVE_load", "PASS", "HARNESS", {"loadSeconds": waited})
    return res


def run_triplet(args):
    """--triplet (PROOF_HARNESS_BUILD_SAVELOAD_TRIPLET): on whatever scene the current map holds (run after --live), one save and
    three arms -- live, load, reload -- read at the same measured tick (validation_core.saveload_triplet). The reading is
    _cord_set of a framed census (the cords at the level of play; the lay may differ); verdict IDENTICAL is PASS,
    SAVE_DROPS_STATE / LOAD_NONDETERMINISTIC are MOD FAILs that say WHICH side lost the state, anything unread is UNMEASURED."""
    B = Bridge()
    rows = []
    res = {"mod": MOD, "mode": "triplet", "tier": TIER, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}
    ca = _frame_poll_census(B)
    if not ca.get("edgeHashes"):
        row(rows, "TRIPLET_precondition", "UNMEASURED", "SITE", "no cords on the current map to compare: %s" % str(ca)[:200])
        return res

    def read(b):
        # _frame_poll_census without its 2 ticks: the triplet reads AT its target tick (a ticking reader hides when it
        # sampled); every arm has run >= 50 ticks since the save/load, so nets and hookups have long formed
        # LEARNED live 2026-11-06 (LOAD_NONDETERMINISTIC on a sound save): after a load GSS lays cords over render frames
        # (FrameBudgetMs, unlaid edges wait), so a bare census sampled a different partial lay per load (B, C strict subsets
        # of A). The probe's "rebuild" is the complete Rebuild(true); a lay still pending after it is unread, never a verdict.
        b.call("rimworld/frame_cell_rect", x=SITE[0], z=SITE[1] - 6, width=SITE[2], height=SITE[3] + 6, paddingCells=1)
        time.sleep(1.0)
        b.probe("poll")
        rb = b.probe("rebuild")
        c = b.probe("census")
        if not rb.get("success") or str(c.get("pending", "")) != "0":
            return None
        return _cord_set(c) if c.get("success") and c.get("edgeHashes") else None

    name = args.triplet_name or "RM_gss_triplet_%s" % time.strftime("%Y%m%d%H%M%S")
    t = VC.saveload_triplet(B, read, ticks=args.triplet_ticks, save_name=name)
    res["triplet"] = {k: t[k] for k in ("verdict", "why", "save", "target", "AB", "BC", "AC")}
    res["triplet"]["ticks"] = {k: (v.get("loadedAt"), v.get("tick")) for k, v in t["arms"].items()}
    status = {VC.TRIPLET_IDENTICAL: "PASS", VC.TRIPLET_SAVE_DROPS: "FAIL", VC.TRIPLET_LOAD_NONDET: "FAIL"}.get(t["verdict"],
                                                                                                               "UNMEASURED")
    row(rows, "TRIPLET_live_load_reload_identical", status, "MOD" if status == "FAIL" else "HARNESS",
        {"verdict": t["verdict"], "why": t["why"], "save": t["save"], "AB": t["AB"], "BC": t["BC"]})
    return res


def _find_all(blob, needle):
    i = blob.find(needle)
    while i >= 0:
        yield i
        i = blob.find(needle, i + 1)


def run_removal_check(args):
    """M9: load a save made WITH the mod on a tier WITHOUT it; no red error may name the mod."""
    B = Bridge()
    rows = []
    res = {"mod": MOD, "mode": "removal-check", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}
    rm = B.call("jawa/running_mods", details=False)
    running = [p.lower() for p in rm.get("packageIds") or []]
    if not running or PKG in running:
        row(rows, "M9_remove_mod_clean", "UNMEASURED", "SITE", "mod list unreadable or %s still running" % PKG)
        return res
    lg0 = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning")
    base = max([x.get("Sequence", 0) for x in lg0.get("logs") or []] or [0])
    log_off = os.path.getsize(PLAYER_LOG)
    ld = B.call("rimworld/load_game", saveName=args.removal_check, ignoreModCompatibility=True)
    ok, waited = _wait_playing(B)
    if not ok:
        row(rows, "M9_remove_mod_clean", "FAIL", "MOD", {"load": ld, "state": waited})
        return res
    B.call("rimworld/jump_camera_to_cell", x=X0 + 14, z=Z0 + 4)
    B.ticks(60)                                   # a second of play: ticks, nets, a section regenerate in view
    time.sleep(1.0)
    lg = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning")
    new = [e for e in lg.get("logs") or [] if (e.get("Sequence") or 0) > base]
    errs = [e for e in new if str(e.get("Level", "")).lower() in ("error", "exception")]
    ours = [e for e in errs if any(m in (str(e.get("Message", "")) + str(e.get("StackTrace", ""))) for m in MOD_MARKERS)]
    with open(PLAYER_LOG, "rb") as f:
        f.seek(log_off)
        tail = f.read().decode("utf-8", "replace").splitlines()
    plog = [ln.strip()[:240] for ln in tail if any(m in ln for m in MOD_MARKERS)]
    lt = B.call("jawa/list_things", defName="PowerConduit", limit=3)
    plog_bad = m9_bad_log_lines(plog)
    row(rows, "M9_remove_mod_clean", "PASS" if not ours and not plog_bad and lt.get("things") else "FAIL", "MOD",
        {"running": len(running), "loadSeconds": waited, "errorsNamingMod": [str(e.get("Message", ""))[:240] for e in ours[:6]],
         "playerLogLinesNamingMod": plog[:8], "playerLogErrorLines": plog_bad[:8], "otherErrors": [str(e.get("Message", ""))[:160] for e in errs if e not in ours][:6],
         "newWarnings": len(new) - len(errs), "conduitStillThere": len(lt.get("things") or [])})
    return res


# ============================================================================ modcheck suite
suite = Suite("GimmeSomeSlack")
suite.toggles = list(SHIPPED)          # every Mod Settings field; floor.uncovered() names the ones no row flips

# rows whose check flips a Mod Settings field (the component's `toggle`)
ROW_TOGGLES = {"M7_off_restores_vanilla": "enabled", "M7b_on_again_invisible": "enabled",
               "B3_whip_live_ends": "whip", "M10_tangle_threshold_setting": "tangleMin", "M11_dive_through_setting": "diveThrough",
               "ST2_switch_changes_textures": "style", "ST3_extcord_colour_modes": "extCordColorMode"}
ROW_TOGGLES["ST1_styles_textures_load"] = "style"
NOT_MEASURED = ("UNMEASURED", "UNBUILT", "UNCOVERED")

# North star (DRAFT, agent-seeded 2026-10-05; design/validation_walks/RimMandrake/GimmeSomeSlack.md `## north star`):
# which must-show / cannot-show ids each row is evidence for (`shows=`, north_star_validation_spec.md section 2).
# Every id named here is a row that already exists; no check was added or relaxed to claim a bar. Binds nothing
# in the floor until the owner validates the section (a DRAFT bar is empty by design).
ROW_SHOWS = {
    # offline tier (this suite's offline chain)
    "O5_style_art_sane": ["four_styles_distinguishable"],
    # core (validation.live_battery: this suite's live chain, and proof_all's core block)
    "M1_conduit_transparent": ["conduit_reads_invisible"],
    "M7b_on_again_invisible": ["conduit_reads_invisible"],
    "B1_rope_settle": ["cord_lies_slack_in_loops", "never_taut_straight_cord"],
    "M1c_end_pieces": ["cord_meets_wall_at_its_face"],
    "M1h_cords_drawn_into_holes": ["cord_meets_wall_at_its_face"],
    "M2b_no_vertex_unwalkable": ["never_cord_across_impassable"],
    "M1e_machine_on_inwall_run_draws_a_cord": ["conduit_reads_invisible", "cord_meets_wall_at_its_face"],
    "B6_tangle_lit_strips": ["dense_grid_reads_as_tangle"],
    "M8_break_two_ends_live_dead": ["break_live_and_dead_ends_differ"],
    "B6b_strips_dark_when_dead": ["break_live_and_dead_ends_differ"],
    "ST1_styles_textures_load": ["four_styles_distinguishable"],
    "ST2_switch_changes_textures": ["four_styles_distinguishable"],
    # rows only proof_all.py produces (matrix, aerial, style blocks; the hose rows moved to FlowWorks/validation.py)
    "MX_F00_T0_S0": ["cord_lies_slack_in_loops", "never_taut_straight_cord"],
    "MX_F21_T5_S1": ["cord_lies_slack_in_loops"],
    "MX_D15_n1000_S3": ["dense_grid_reads_as_tangle"],
    "R1_span_altitude_above_pawns_below_blueprints": ["overhead_span_above_everything"],
    "R2_spans_and_heads_drawn": ["overhead_span_above_everything"],
    "M14b_dead_pole_drops_live_and_dead_cords": ["downed_span_lies_on_ground"],
    "M15_explosion_cuts_span": ["downed_span_lies_on_ground"],
    "MX_A04_N3_R12_fallen": ["downed_span_lies_on_ground"],
    "S6_spans_in_pole_look": ["four_styles_distinguishable"],
    "S9a_two_runs_two_styles": ["one_run_one_style"],
    "S9b_bridge_largest_wins": ["one_run_one_style"],
    "S9c_split_keeps_styles": ["one_run_one_style"],
    "S9d_restyle_and_materials": ["one_run_one_style"],
}
CORE_SHOW_IDS = ["M1_conduit_transparent", "M7b_on_again_invisible", "B1_rope_settle", "M1c_end_pieces",
                 "M2b_no_vertex_unwalkable", "B6_tangle_lit_strips", "M8_break_two_ends_live_dead",
                 "B6b_strips_dark_when_dead", "ST1_styles_textures_load",
                 "ST2_switch_changes_textures"]
OFFLINE_SHOW_IDS = ["O3_core_selftest", "O5_style_art_sane", "O6_review_round1"]
PROOF_ALL_SHOW_IDS = [r for r in ROW_SHOWS if r not in CORE_SHOW_IDS and r not in OFFLINE_SHOW_IDS]
MIRROR_POSIX = "/mnt/d/Luke/dev/RimMandrake"       # read-only origin/main mirror: the offline tier writes exports


def _report_rows(t, rows, declare=()):
    """One component per standalone row, same id. FAIL raises (-> FAIL + finding); UNMEASURED/UNBUILT/UNCOVERED
    record UNMEASURED with the status in the detail. The rows are already-measured, independent results, so a
    FAIL row does not blank the rows after it (it would under the chain's upstream rule, which exists for
    components that still drive the game). Under the declaration probe (no game) `declare` lists the ids to
    declare, so toggle coverage is answerable offline."""
    if not t._guard() and not rows:
        for rid in declare:
            with t.component(rid, toggle=ROW_TOGGLES.get(rid), shows=ROW_SHOWS.get(rid)):
                pass
        return
    for r in rows:
        st = r["status"]
        with t.component(r["id"], toggle=ROW_TOGGLES.get(r["id"]), shows=ROW_SHOWS.get(r["id"])):
            if t._guard() and st == "FAIL":
                raise ExpectationFailed("[%s] %s" % (r.get("class"), str(r.get("detail"))[:600]))
        c = t.components[-1]
        c.evidence.append({"call": "row %s" % r["id"], "result": r})
        if c.verdict == "FAIL":
            t.upstream_failed = False        # this row only; it touched nothing
        elif c.verdict == "PASS":
            if st in NOT_MEASURED or st not in ("PASS", "FAIL"):
                c.verdict, c.detail = "UNMEASURED", "%s: %s" % (st, str(r.get("detail"))[:400])
            else:
                c.detail = str(r.get("detail"))[:400]


def _posix(p):
    import re
    m = re.match(r"^\\\\wsl(?:\.localhost|\$)\\[^\\]+\\(.*)$", p)
    if m:
        return "/" + m.group(1).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", p)
    if m:
        return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/"))
    return p


def offline_rows():
    """run_offline()'s rows. Under python.exe (the bridge side: no numpy, no WSL selftest toolchain) the same
    function runs in WSL python3 through `--rows-json -`."""
    if os.name != "nt":
        return run_offline()
    me = _posix(os.path.abspath(__file__))
    if me.startswith(MIRROR_POSIX):
        rows = []
        row(rows, "O0_offline_tier_reachable", "UNMEASURED", "HARNESS",
            "validation.py was loaded from the read-only mirror (%s); the offline tier re-exports into its own tree, "
            "so it runs only from a seat clone" % me)
        return rows
    r = subprocess.run(["wsl.exe", "python3", me, "--rows-json", "-"], capture_output=True, text=True, timeout=OFFLINE_TIER_S)
    for ln in reversed(r.stdout.splitlines()):
        if ln.startswith("ROWS_JSON "):
            return json.loads(ln[len("ROWS_JSON "):])
    raise ExpectationFailed("offline tier in WSL printed no ROWS_JSON (exit %s): %s"
                            % (r.returncode, (r.stdout + r.stderr).strip()[-400:]))


OFFLINE_IDS = ["O1_mod_files", "O2_settings_defaults", "O5_style_art_sane", "O6_review_round1", "O3_core_selftest",
               "O3n_selftest_can_fail", "O4_python_oracle", "O7_gpt_read_fixes", "O8_lamp_mast_vanilla_register"]


@suite.chain("offline_O1_O5")
def offline_O1_O5(t):
    """O1 files/csproj/DLL/textures, O2 shipped defaults, O5 style art sanity (+ planted negatives), O3 the C#
    core SelfTest against the Python oracle (+ --probe must turn red), O4 the oracle's own selftest. 0 ticks."""
    rows = []
    with t.component("offline_tier_ran"):
        if t._guard():
            rows = offline_rows()
    if t.components and t.components[-1].verdict == "PASS":
        _report_rows(t, rows, declare=OFFLINE_IDS)


@suite.chain("live_battery")
def live_battery_chain(t):
    """validation.py --live on the runner's map: scene built around the anchor, M1-M3, M5-M8, D1, phase-1b lane A
    (B1-B9, M10), lane C styles (ST1-ST5), log budget."""
    rows = []
    built = False
    try:
        with t.component("live_battery_ran"):
            if t._guard():
                info = t.session.call("jawa/map_info") or {}
                if isinstance(info, dict) and info.get("content"):
                    info = json.loads(info["content"][0]["text"])
                ox, oz = origin_for_anchor(t.anchor, int(info.get("sizeX", 250)), int(info.get("sizeZ", info.get("sizeX", 250))))
                _set_origin(ox, oz)
                built = True
                res = live_battery(SuiteBridge(t), fresh_map=False, rows=rows)
                if res.get("aborted"):
                    raise ExpectationFailed("live tier aborted: %s" % res["aborted"])
        ran = t.components[-1] if t.components else None
        if ran is not None and ran.verdict in ("PASS", "FAIL") and ran.surprises is None:
            t.upstream_failed = False        # the rows measured before a crash/abort are still real results
            _report_rows(t, rows, declare=sorted(set(ROW_TOGGLES) | set(CORE_SHOW_IDS)))
    finally:
        if built and t.session is not None:
            try:                             # teardown is absolute: the whole scene (SITE holds every build)
                t.session.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % SITE, categories="All")
            except Exception:                # noqa: BLE001 - the runner's own sweep still follows
                pass
            clear_off_site(t.session.call)
            _set_origin(150, 150)


@suite.chain("proof_all_only_rows")
def proof_all_only_rows(t):
    """North-star coverage for rows that only proof_all.py measures (matrix, aerial, style blocks). This suite's own chains never measure them, so on a live
    `modcheck run` each records UNMEASURED naming where its measurement lives -- never PASS. 0 ticks."""
    rows = []
    if t._guard():
        rows = [{"id": rid, "status": "UNMEASURED", "class": "HARNESS",
                 "detail": "measured only by proof_all.py --live (block row); record that result with `modcheck record`"}
                for rid in PROOF_ALL_SHOW_IDS]
    _report_rows(t, rows, declare=PROOF_ALL_SHOW_IDS)


# ---------------------------------------------------------------- the acceptance scenes (design/concepts/GimmeSomeSlack/scenes.json)
# GimmeSomeSlack 0.1.0 Maturation Stage 3 (2026-11-14): each scenes.json entry point is defined here. A scene is decided by the
# rows that are evidence for its requirement leaves (northstar/proof_leaves.ROW_LEAVES), measured by ONE dense live proof
# (northstar/proof_all.py --live, Stage 6) rather than by a load of its own: scene_<x>(B, V, rows) stages nothing that run
# has not staged, reads `rows` and appends one SCENE_<id> row. A scene is PASS only when every one of its rows PASSes, FAIL
# when one FAILs, UNMEASURED when one is missing or unmeasured (a row the run never made is never a pass). The floor-end and
# shock-reach scenes stage their own rows (northstar/scene_rows.floor_end_shock / shock_reach, in proof_all's scenes block).
# UNRUN until Stage 6:  python.exe src\RimMandrake\GimmeSomeSlack\northstar\proof_all.py --live --no-shots
#                       then  python3 src/RimMandrake/GimmeSomeSlack/validation.py --scenes-from <proof result json>
SCENE_EXTRA_ROWS = {   # scenes with no requirement leaf, or rows the leaf map does not reach
    "sc_shock_restring": ["SC_splicer_spared_bystander_shocked", "M15e_restring_is_a_colonist_job"],
    "sc_removal_consequence": ["M9*"],
}
# scenes decided by their own rows only, not every row of their requirement leaf (a northstar/scene_rows list name)
SCENE_OWN_ROWS = {"sc_cords_under_items": "UNDER_ROWS",
                  # 0.1.1 PATCH (his walk of 2026-11-20): each new scene is decided by its own rows in northstar/scene_rows.py
                  "sc_switch_off_ends": "SWITCH_OFF_ROWS", "sc_pole_icons_loaded": "POLE_ICON_ROWS",
                  "sc_pole_south_of_tree": "POLE_SOUTH_ROWS", "sc_no_roof_over_pole": "NO_ROOF_ROWS",
                  # RIMMANDRAKE_LIGHT_SLACK_SWITCH_GREEN_RED_DARK_WHEN_UNPOWERED (bar switch_light_reads_state)
                  "sc_switch_light": "SWITCH_LIGHT_ROWS",
                  # 0.2.0 MINOR (bars restyle_whole_line, look_menu_icons, wall_lamp_takes_looks)
                  "sc_restyle_whole_line": "RESTYLE_LINE_ROWS", "sc_look_menu_icons": "LOOK_ICON_ROWS",
                  "sc_wall_lamp_looks": "WALL_LAMP_ROWS",
                  # 0.3.0 MINOR (bar every_switch_off_vanilla_power)
                  "sc_every_switch_off": "EVERY_OFF_ROWS"}


def scene_rows_for(sid, scenes=None, row_leaves=None):
    """The row ids (a trailing * is a prefix) that decide scene `sid`."""
    import json as _json
    sys.path.insert(0, os.path.join(HERE, "northstar"))
    if sid in SCENE_OWN_ROWS:
        import scene_rows
        return list(getattr(scene_rows, SCENE_OWN_ROWS[sid]))
    if row_leaves is None:
        import proof_leaves
        row_leaves = proof_leaves.ROW_LEAVES
    if scenes is None:
        scenes = _json.load(open(os.path.join(HERE, "..", "..", "..", "design", "concepts", "GimmeSomeSlack", "scenes.json")))["scenes"]
    sc = next((x for x in scenes if x["id"] == sid), None)
    if sc is None:
        raise KeyError("no scene %s in scenes.json" % sid)
    req = set(sc.get("requirement") or [])
    out = sorted(r for r, leaves in row_leaves.items() if req & set(leaves or ()))
    return out + [r for r in SCENE_EXTRA_ROWS.get(sid, []) if r not in out]


def scene_verdict(sid, rows, want=None):
    """-> (status, detail) of scene `sid` over measured `rows` (validation_core row dicts)."""
    want = scene_rows_for(sid) if want is None else want
    got = {}
    for w in want:
        hits = [r for r in rows if (r["id"].startswith(w[:-1]) if w.endswith("*") else r["id"] == w)]
        got[w] = sorted({r["status"] for r in hits}) or ["MISSING"]
    flat = [x for v in got.values() for x in v]
    if not want:
        status = "UNMEASURED"
    elif "FAIL" in flat:
        status = "FAIL"
    elif all(x == "PASS" for x in flat):
        status = "PASS"
    else:
        status = "UNMEASURED"
    return status, {"rows": got}


def _scene_row(sid, B, V, rows):
    status, detail = scene_verdict(sid, rows)
    V.row(rows, "SCENE_" + sid, status, "MOD" if status in ("PASS", "FAIL") else "HARNESS", detail)
    return status

def scene_conduit_invisible(B, V, rows):
    """scenes.json sc_conduit_invisible: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_conduit_invisible", B, V, rows)

def scene_cords_under_items(B, V, rows):
    """scenes.json sc_cords_under_items (bar cords_draw_under_things, owner by card 2026-11-14: "the cords bar gets a scene"):
    decided by its own rows, northstar/scene_rows.UNDER_ROWS (SCENE_OWN_ROWS), which proof_all's scenes block stages (scene_rows.cords_under_items).
    UNRUN until Stage 6: python.exe src\\RimMandrake\\GimmeSomeSlack\\northstar\\proof_all.py --live --no-shots (tier
    gimmesomeslack_flowworks for its pit row), then validation.py --scenes-from <proof result json>."""
    sys.path.insert(0, os.path.join(HERE, "northstar"))
    return _scene_row("sc_cords_under_items", B, V, rows)

def scene_cords_slack(B, V, rows):
    """scenes.json sc_cords_slack: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_cords_slack", B, V, rows)

def scene_no_sharp_turn(B, V, rows):
    """scenes.json sc_no_sharp_turn: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_no_sharp_turn", B, V, rows)

def scene_walls(B, V, rows):
    """scenes.json sc_walls: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_walls", B, V, rows)

def scene_junction_strips(B, V, rows):
    """scenes.json sc_junction_strips: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_junction_strips", B, V, rows)

def scene_dense_tangle(B, V, rows):
    """scenes.json sc_dense_tangle: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_dense_tangle", B, V, rows)

def scene_no_repeat(B, V, rows):
    """scenes.json sc_no_repeat: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_no_repeat", B, V, rows)

def scene_true_to_grid(B, V, rows):
    """scenes.json sc_true_to_grid: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_true_to_grid", B, V, rows)

def scene_cut_ends(B, V, rows):
    """scenes.json sc_cut_ends: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_cut_ends", B, V, rows)

def scene_rewire_cost(B, V, rows):
    """scenes.json sc_rewire_cost: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_rewire_cost", B, V, rows)

def scene_spans(B, V, rows):
    """scenes.json sc_spans: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_spans", B, V, rows)

def scene_fallen_span(B, V, rows):
    """scenes.json sc_fallen_span: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_fallen_span", B, V, rows)

def scene_shock(B, V, rows):
    """scenes.json sc_shock: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_shock", B, V, rows)

def scene_floor_end_shock(B, V, rows):
    """scenes.json sc_floor_end_shock: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_floor_end_shock", B, V, rows)

def scene_shock_reach(B, V, rows):
    """scenes.json sc_shock_reach: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_shock_reach", B, V, rows)

def scene_restring(B, V, rows):
    """scenes.json sc_restring: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_restring", B, V, rows)

def scene_tap_theft(B, V, rows):
    """scenes.json sc_tap_theft: its rows of the one dense live proof decide it (scene_verdict): the net rows M19* and the goodwill rows
    of northstar/tap_goodwill.py (proof_all's block tap_goodwill; needs the companion's jawa/comp_set)."""
    return _scene_row("sc_tap_theft", B, V, rows)

def scene_save_reload_wire_down(B, V, rows):
    """scenes.json sc_save_reload_wire_down (bar walk_scavenger_base): the proof's one save and load with a wire down. Its rows: the seven
    the old sc_walk was read from, and northstar/save_wire_down.ROWS (scene_verdict). Offline: northstar/selftest_gss_small_scenes.py."""
    return _scene_row("sc_save_reload_wire_down", B, V, rows)

def scene_four_looks(B, V, rows):
    """scenes.json sc_four_looks: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_four_looks", B, V, rows)

def scene_settings(B, V, rows):
    """scenes.json sc_settings: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_settings", B, V, rows)

def scene_gravship(B, V, rows):
    """scenes.json sc_gravship: its proof rows and the three flights of northstar/gravship_scene.py (on, off, off_autolink) decide it."""
    return _scene_row("sc_gravship", B, V, rows)

def scene_shock_restring(B, V, rows):
    """scenes.json sc_shock_restring: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_shock_restring", B, V, rows)

def scene_owner_change(B, V, rows):
    """scenes.json sc_owner_change: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_owner_change", B, V, rows)

def scene_fuel_ignition(B, V, rows):
    """scenes.json sc_fuel_ignition: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_fuel_ignition", B, V, rows)

def scene_statics_new_game(B, V, rows):
    """scenes.json sc_statics_new_game: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_statics_new_game", B, V, rows)

def scene_removal_consequence(B, V, rows):
    """scenes.json sc_removal_consequence: its rows of the one dense live proof decide it (scene_verdict)."""
    return _scene_row("sc_removal_consequence", B, V, rows)



# 0.1.1 PATCH live halves (his walk of 2026-11-20). Each builds its own site and reads it: run one with
#   python.exe src\RimMandrake\GimmeSomeSlack\validation.py --scene <entry>   (game up, minimal gimmesomeslack tier, bridge held)
# UNRUN until Stage 6. sc_pole_icons_loaded reads the Player.log of the load: run it first after a cold load.
def _own_scene(sid, fn, B, V, rows, *extra):
    sys.path.insert(0, os.path.join(HERE, "northstar"))
    import scene_rows
    getattr(scene_rows, fn)(B, V, rows, *extra)
    return _scene_row(sid, B, V, rows)

def scene_switch_off_ends(B, V, rows):
    """scenes.json sc_switch_off_ends (bar switch_off_cords_stay_connected): scene_rows.switch_off_ends, decided by SWITCH_OFF_ROWS."""
    return _own_scene("sc_switch_off_ends", "switch_off_ends", B, V, rows)

def scene_pole_icons_loaded(B, V, rows):
    """scenes.json sc_pole_icons_loaded (bar pole_buttons_show_icons): scene_rows.pole_icons_loaded over Player.log, decided by POLE_ICON_ROWS."""
    return _own_scene("sc_pole_icons_loaded", "pole_icons_loaded", B, V, rows, PLAYER_LOG)

def scene_pole_south_of_tree(B, V, rows):
    """scenes.json sc_pole_south_of_tree (bar poles_draw_in_front_when_south): scene_rows.pole_south_of_tree, decided by POLE_SOUTH_ROWS
    (its shot row stays UNMEASURED until a judge reads the capture)."""
    log = []
    st = _own_scene("sc_pole_south_of_tree", "pole_south_of_tree", B, V, rows, log)
    return st

def scene_no_roof_over_pole(B, V, rows):
    """scenes.json sc_no_roof_over_pole (bar no_roof_over_pole): scene_rows.no_roof_over_pole, decided by NO_ROOF_ROWS."""
    return _own_scene("sc_no_roof_over_pole", "no_roof_over_pole", B, V, rows)

def scene_switch_light(B, V, rows):
    """scenes.json sc_switch_light (bar switch_light_reads_state): scene_rows.switch_light, decided by SWITCH_LIGHT_ROWS."""
    return _own_scene("sc_switch_light", "switch_light", B, V, rows)

def scene_restyle_whole_line(B, V, rows):
    """0.2.0 sc_restyle_whole_line (bar restyle_whole_line): scene_rows.restyle_whole_line, decided by RESTYLE_LINE_ROWS."""
    return _own_scene("sc_restyle_whole_line", "restyle_whole_line", B, V, rows)

def scene_look_menu_icons(B, V, rows):
    """0.2.0 sc_look_menu_icons (bar look_menu_icons): scene_rows.look_menu_icons, decided by LOOK_ICON_ROWS (its shot row stays
    UNMEASURED until a judge reads the capture)."""
    return _own_scene("sc_look_menu_icons", "look_menu_icons", B, V, rows, [])

def scene_wall_lamp_looks(B, V, rows, phase="all"):
    """0.2.0 sc_wall_lamp_looks (bar wall_lamp_takes_looks): scene_rows.wall_lamp_looks, decided by WALL_LAMP_ROWS (its shot row stays
    UNMEASURED until a judge reads the capture). --phase stage stops before the line's restyle, where the live look's earlier state
    line_industrial is sealed; --phase finish then restyles the line and reads the rest. A phase is decided by its own rows."""
    if phase == "all":
        return _own_scene("sc_wall_lamp_looks", "wall_lamp_looks", B, V, rows, [])
    sys.path.insert(0, os.path.join(HERE, "northstar"))
    import scene_rows
    scene_rows.wall_lamp_looks(B, V, rows, [], phase=phase)
    want = scene_rows.WALL_LAMP_STAGE_ROWS if phase == "stage" else scene_rows.WALL_LAMP_FINISH_ROWS
    status, detail = scene_verdict("sc_wall_lamp_looks", rows, want=want)
    V.row(rows, "SCENE_sc_wall_lamp_looks_" + phase, status, "MOD" if status in ("PASS", "FAIL") else "HARNESS", detail)
    return status

def ST5_every_switch_off_vanilla_power(B, V, rows):
    """0.3.0 sc_every_switch_off (bar every_switch_off_vanilla_power): scene_rows.every_switch_off, decided by EVERY_OFF_ROWS.
    validation.py --scene ST5_every_switch_off_vanilla_power (game up on the gimmesomeslack tier, bridge held)."""
    return _own_scene("sc_every_switch_off", "every_switch_off", B, V, rows)

def ST6_shock_switch(B, V, rows):
    """0.3.0 sc_shock_reach (bars shock_reach_setting, shock_switch_plain) run alone: scene_rows.shock_reach builds its own site and
    writes all five rows that decide the scene. validation.py --scene ST6_shock_switch (game up on the gimmesomeslack_flowworks
    tier for the deck cord row, bridge held). Planted: GSS_PLANT_SHOCK=ignored | dropreach."""
    return _own_scene("sc_shock_reach", "shock_reach", B, V, rows)


def _st6_shock_floor(B, V, rows, site):
    import validation_aerial as VA

    battery = (site[0] + 2, site[1] + 12)
    cells = [(battery[0] + dx, battery[1]) for dx in range(1, 5)]
    B.call("jawa/build_batch", ops=V.ops("Battery", [battery], rot=0), faction="player")
    B.call("jawa/build_batch", ops=V.ops("RM_ShockFloor", cells), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    bats = B.call("jawa/list_things", defName="Battery", rect="%d,%d,2,2" % battery, limit=1).get("things") or []
    bid = (bats[0].get("id") or bats[0].get("thingId")) if bats else None
    charged = B.call("jawa/battery_set", thing=bid, mode="setPct", value=1.0) if bid else {}
    detail = {"battery": bid, "stored": charged.get("storedEnergyAfter")}

    def set_floor(enabled):
        reply = B.ap("set:shockFloorsEnabled=" + str(enabled).lower())
        return reply.get("value") if reply.get("success") else None

    try:
        for enabled, cell in ((True, cells[0]), (False, cells[-1])):
            readback = set_floor(enabled)
            B.ticks(20)
            before = VA._floor_zaps(B)
            spawn = VA._spawn_one(B, "Muffalo", cell, "none") if readback == str(enabled) and (detail["stored"] or 0) > 0 else {}
            B.ticks(16)
            after = VA._floor_zaps(B)
            detail["on" if enabled else "off"] = {"readback": readback, "before": before, "after": after,
                                                 "spawn": spawn}
    finally:
        detail["restored"] = set_floor(True)
    on, off = detail["on"], detail["off"]
    measured = detail["restored"] == "True" and all(
        ((arm["spawn"].get("pawns") or [{}])[0]).get("id")
        and isinstance(arm["before"], int) and isinstance(arm["after"], int) for arm in (on, off))
    status = ("PASS" if on["after"] > on["before"] and off["after"] == off["before"] else "FAIL") if measured else "UNMEASURED"
    V.row(rows, "ST6_040_shock_floors_switch", status, "MOD" if measured else "HARNESS", detail)
    return status


def _st6_live_tips_in_water(B, site):
    """ST6's liquid opportunity: a battery-fed mast pair on row site.z + 8 over WaterShallow three rows deep
    (x + 4 .. x + 17), linked by the probe's link: and cut as EL1 does, so the live mast's fallen wire lays its tips in
    the water. -> what was staged (anchor ids, the live mast's tips)."""
    import validation_aerial as VA
    mz = site[1] + 8
    B.call("jawa/set_terrain_batch", ops="WaterShallow:%d,%d,14,3" % (site[0] + 4, mz - 1))
    # the battery touches the live mast (x + 2 beside x + 3, as EL1's sea strip): at x + 1 the mast stood unpowered
    B.call("jawa/build_batch", ops="Battery:%d,%d,0;RM_AerialMast:%d,%d,0;RM_AerialMast:%d,%d,0" % (
        site[0] + 2, mz, site[0] + 3, mz, site[0] + 9, mz), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,2,2" % (site[0] + 2, mz), limit=3).get("things") or []:
        B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)
    B.ticks(4)
    ab = VA.anchors_by_pos(B.ap("census"))
    a, b = (site[0] + 3, mz), (site[0] + 9, mz)
    if a not in ab or b not in ab:
        return {"anchors": sorted(ab)}
    B.ap("link:%d,%d" % (ab[a]["id"], ab[b]["id"]))
    B.ticks(3)
    B.ap("cut:%d,%d" % (ab[a]["id"], ab[b]["id"]))
    B.ticks(4)
    B.ap("poll")
    B.ticks(10)
    abt = VA.anchors_by_pos(B.ap("census"))
    tips = [we.get("now") or we.get("laid") for f in (abt.get(a) or {}).get("fallen") or [] for we in f.get("wireEnds") or []]
    return {"masts": [ab[a]["id"], ab[b]["id"]], "liveMast": (abt.get(a) or {}).get("fallenLive"), "tips": tips}


def ST6_zero_four_switches_live(B, V, rows):
    """0.4.0 sc_zero_four_switches_live (bar new_switches_plain_default_on): flip each of the three new switches
    (wireWorkIsJob, shockFloorsEnabled, electrifiedLiquidEnabled) and shockOn off and back on without reloading on a
    running small-list colony, verifying immediate current-map effect and clean restoration.
    Run: python3 src/RimMandrake/GimmeSomeSlack/validation.py --scene ST6_zero_four_switches_live"""
    lg0 = B.call("rimbridge/list_logs", limit=1, minimumLevel="warning").get("logs") or []
    base = max([e.get("Sequence") or 0 for e in lg0] or [0])
    B.ap("defaults")
    B.ap("set:autoLink=false")
    # 1. wireWorkIsJob: off -> handlink is instant Up; on -> handlink is Planned
    site = (V.X0, V.Z0, 24, 16)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
    # SITE (GSS visit 2, 2026-12-12): a thin rock roof left on (152, 152) made every hand link answer "Roofed", read as a
    # MOD FAIL; the site is cleared of roof and read back like live_battery's (a roofed mast is refused by design)
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d;WaterShallow:%d,%d,8,1" % (site[0], site[1], site[2], site[3], site[0] + 4, site[1] + 8))
    p1, p2 = (site[0] + 2, site[1] + 2), (site[0] + 10, site[1] + 2)
    roofed = [c for c in (p1, p2) if (B.call("rimworld/get_cell_info", x=c[0], z=c[1]).get("cell") or {}).get("roofDefName")]
    if roofed:
        V.row(rows, "ST6_040_staged", "UNMEASURED", "SITE", {"roofedMastCells": roofed})
        return "UNMEASURED"
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [p1, p2]), faction="player")
    B.call("jawa/map_commit")
    B.ticks(4)
    import validation_aerial as VA
    ab = VA.anchors_by_pos(B.ap("census"))
    if p1 not in ab or p2 not in ab:
        V.row(rows, "ST6_040_staged", "UNMEASURED", "SITE", {"anchors": sorted(ab)})
        return "UNMEASURED"
    id1, id2 = ab[p1]["id"], ab[p2]["id"]
    B.ap("set:wireWorkIsJob=false")
    hl_off = B.ap("handlink:%d,%d" % (id1, id2))
    hu_off = B.ap("handunlink:%d,%d" % (id1, id2))
    B.ap("set:wireWorkIsJob=true")
    hl_on = B.ap("handlink:%d,%d" % (id1, id2))
    B.ap("cancelorder:%d,%d" % (id1, id2))
    wire_ok = hl_off.get("state") == "Up" and hu_off.get("state") == "Removed" and hl_on.get("state") == "Planned"
    V.row(rows, "ST6_040_wire_jobs_switch", "PASS" if wire_ok else "FAIL", "MOD",
          {"off_link": hl_off, "off_unlink": hu_off, "on_link": hl_on})
    # 2. electrifiedLiquidEnabled and shockOn toggle on current map
    # HARNESS (GSS visit 3, 2026-12-13): the row read the switches with no live wire in any water, so the water count was
    # 0 with every switch on as well as off and a switch that cleared nothing read PASS. A cut powered span now lays its
    # live tips in a water strip three rows deep (EL1's geometry: a one-row strip left every tip on dry ground in 2 of 8
    # runs); the valid opportunity is electrified water with every switch on.
    liq_cut = _st6_live_tips_in_water(B, site)
    liq_on0 = B.ap("liquid")
    B.ap("set:electrifiedLiquidEnabled=false")
    B.ticks(4)
    liq_off = B.ap("liquid")
    B.ap("set:electrifiedLiquidEnabled=true")
    B.ticks(4)
    liq_on = B.ap("liquid")
    B.ap("set:shockOn=false")
    B.ticks(4)
    liq_shock_off = B.ap("liquid")
    B.ap("set:shockOn=true")
    B.ticks(4)
    liq_on2 = B.ap("liquid")
    ldet = {"staged": liq_cut, "on_before": liq_on0, "off": liq_off, "on": liq_on, "shock_off": liq_shock_off,
            "on_after": liq_on2}
    if not ((liq_on0.get("count") or 0) > 0 and liq_on0.get("enabled") is True):
        V.row(rows, "ST6_040_liquid_and_shock_switches", "UNMEASURED", "SITE",
              dict(ldet, why="no electrified water with every switch on: no valid opportunity"))
        liq_ok = False
    else:
        liq_ok = (liq_off.get("enabled") is False and liq_off.get("count") == 0 and
                  liq_on.get("enabled") is True and (liq_on.get("count") or 0) > 0 and
                  liq_shock_off.get("enabled") is False and liq_shock_off.get("count") == 0 and
                  (liq_on2.get("count") or 0) > 0)
        V.row(rows, "ST6_040_liquid_and_shock_switches", "PASS" if liq_ok else "FAIL", "MOD", ldet)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,4" % (site[0], site[1] + 6, site[2]), categories="All")
    B.ticks(4)
    floor_status = _st6_shock_floor(B, V, rows, site)
    B.ap("defaults")
    lg1 = B.call("rimbridge/list_logs", limit=50, minimumLevel="error").get("logs") or []
    errs = [e for e in lg1 if (e.get("Sequence") or 0) > base]
    V.row(rows, "ST6_040_no_log_errors", "PASS" if not errs else "FAIL", "MOD", {"errors": len(errs)})
    return floor_status if wire_ok and liq_ok and not errs else "FAIL"


ONE_SCENES = ("ST5_every_switch_off_vanilla_power", "ST6_shock_switch", "ST6_zero_four_switches_live", "scene_switch_off_ends", "scene_pole_icons_loaded", "scene_pole_south_of_tree", "scene_no_roof_over_pole", "scene_switch_light",
              "scene_restyle_whole_line", "scene_look_menu_icons", "scene_wall_lamp_looks")


PHASED_SCENES = ("scene_wall_lamp_looks",)   # scenes whose live look seals an earlier state between two phases


def run_one_scene(name, out=None, phase=None):
    """--scene NAME: run one scene that builds its own site, on the live game; rows to northstar/validation_scene_<name>_<stamp>.json."""
    if name not in ONE_SCENES:
        print("no such self-built scene %r; one of %s" % (name, ", ".join(ONE_SCENES)))
        return 2
    if phase and name not in PHASED_SCENES:
        print("--phase is for %s only" % ", ".join(PHASED_SCENES))
        return 2
    import validation_aerial as VA
    import validation as V_self
    rows = []
    status = globals()[name](VA.A(), V_self, rows, *([phase] if phase else []))
    os.makedirs(os.path.join(HERE, "northstar"), exist_ok=True)
    out = out or os.path.join(HERE, "northstar", "validation_scene_%s_%s.json" % (name, time.strftime("%Y%m%dT%H%M%S")))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"scene": name, "status": status, "rows": rows}, f, indent=1, default=str)
    print("%s: %s, %d rows -> %s" % (name, status, len(rows), out))
    return 0 if status == "PASS" else 1


def scenes_from(path):
    """Every scene's verdict over a saved proof result (its "rows"): one line each, the scene rows appended to nothing."""
    import json as _json
    res = _json.load(open(path))
    rows = list(res.get("rows") or [])
    # a shared session keeps its S7 re-read in d4_save_notes (proof_all.d4_save): a row-shaped note is that row
    have = {r["id"] for r in rows}
    rows += [r for k, v in res.items() if k.endswith("_notes") and isinstance(v, list) for r in v
             if isinstance(r, dict) and r.get("status") and r.get("id") and r["id"] not in have]
    # the offline gate's rows (O1..O8) as proof_all recorded them; a live row of the same id wins
    # (RIMMANDRAKE_CARRY_GSS_GATE_ROWS_SCENES_NEVER_SAW)
    gate = ((res.get("offline") or {}).get("steps") or {}).get("validation_offline") or {}
    live_ids = {r["id"] for r in rows}
    rows += [{"id": k, "status": v} for k, v in sorted((gate.get("statuses") or {}).items()) if k not in live_ids]
    scn = _json.load(open(os.path.join(HERE, "..", "..", "..", "design", "concepts", "GimmeSomeSlack", "scenes.json")))["scenes"]
    bad = 0
    for sc in scn:
        if not (sc.get("entry_point") or "").startswith("src/RimMandrake/GimmeSomeSlack/validation.py::"):
            continue
        status, detail = scene_verdict(sc["id"], rows)
        bad += status != "PASS"
        print("%-24s %-10s %s" % (sc["id"], status, ", ".join("%s=%s" % (k, "/".join(v)) for k, v in detail["rows"].items())))
    return 1 if bad else 0


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--scenes-from", default=None, metavar="JSON", help="print every scenes.json scene's verdict over a proof result's rows")
    ap.add_argument("--fresh-map", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--save-load", default=None, metavar="NAME", help="census, save as NAME (new), load, census, compare")
    ap.add_argument("--triplet", action="store_true",
                    help="after --live: save once, read live/load/reload arms at one tick (validation_core.saveload_triplet)")
    ap.add_argument("--triplet-name", default=None, metavar="NAME", help="--triplet save name (default RM_gss_triplet_<stamp>)")
    ap.add_argument("--triplet-ticks", type=int, default=60, help="--triplet: ticks from the save to the read (>= 2)")
    ap.add_argument("--removal-check", default=None, metavar="NAME", help="M9: load NAME on a tier WITHOUT the mod, read the log")
    ap.add_argument("--style-shots", action="store_true",
                    help="lane C: on the current map (after --live and validation_aerial --live) screenshot every style, same rects")
    ap.add_argument("--rows-json", default=None, metavar="-",
                    help="offline tier, then print its rows as one 'ROWS_JSON <json>' line (the suite's WSL hop)")
    ap.add_argument("--scene", default=None, metavar="ENTRY", help="run one self-built 0.1.1 scene live (%s)" % ", ".join(ONE_SCENES))
    ap.add_argument("--phase", default=None, choices=("stage", "finish"),
                    help="with --scene %s: stage = up to the line's restyle (seal line_industrial then), finish = the rest" % ", ".join(PHASED_SCENES))
    ap.add_argument("--standing", action="store_true",
                    help="with --scene: load the scene's standing save GSS_STAND_<scene> instead of building its site (northstar/standing.py)")
    ap.add_argument("--make-standing", action="store_true",
                    help="with --scene: build the site on the map in hand (load the calm site first) and save it as GSS_STAND_<scene>")
    a = ap.parse_args(argv)
    if a.standing or a.make_standing:
        os.environ["GSS_STANDING"] = "use" if a.standing else "make"
    if a.scene:
        return run_one_scene(a.scene, a.out, a.phase)
    if a.scenes_from:
        return scenes_from(a.scenes_from)
    if a.rows_json:
        rows = run_offline()
        print("ROWS_JSON " + json.dumps(rows, default=str))
        return 0
    if a.style_shots:
        return run_style_shots()
    if a.save_load or a.removal_check or a.triplet:
        res = run_triplet(a) if a.triplet else run_save_load(a) if a.save_load else run_removal_check(a)
        os.makedirs(os.path.join(HERE, "northstar"), exist_ok=True)
        out = a.out or os.path.join(HERE, "northstar", "validation_%s_%s.json" % (res["mode"], time.strftime("%Y%m%dT%H%M%S")))
        with open(out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)
        bad = [r for r in res["rows"] if r["status"] not in ("PASS", "INFO")]
        print("%s: %d rows, %d not PASS -> %s" % (res["mode"], len(res["rows"]), len(bad), out))
        return 1 if bad or res.get("aborted") else 0
    if not a.live:
        rows = run_offline()
        bad = [r for r in rows if r["status"] != "PASS"]
        print("offline: %d/%d PASS" % (len(rows) - len(bad), len(rows)))
        return 1 if bad else 0
    res = run_live(a)
    os.makedirs(os.path.join(HERE, "northstar"), exist_ok=True)       # excluded from status.mod_hash
    out = a.out or os.path.join(HERE, "northstar", "validation_result_%s.json" % time.strftime("%Y%m%dT%H%M%S"))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, default=str)
    t = {}
    for r in res["rows"]:
        t[r["status"]] = t.get(r["status"], 0) + 1
    print("live: %s ticks=%s -> %s" % (t, res.get("ticks"), out))
    return 0 if not res.get("aborted") and t.get("FAIL", 0) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
