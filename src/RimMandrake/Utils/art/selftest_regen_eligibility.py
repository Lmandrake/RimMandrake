#!/usr/bin/env python3
"""selftest_regen_eligibility.py — the dregen_ eligibility gate (regen_eligibility.py; owner 2026-10-19: "I ONLY want
art queued that has either confirmed NONE, PLACEHOLDER, or DONOR art. If you can't confirm one of those three, do not
queue. If it was previously regenerated and renamed, do not queue.").

A fake repo in scratch + a synthetic art ledger + stub game-texture lookups. Covers each class (NONE, PLACEHOLDER,
DONOR by ledger, DONOR by census, KEPT, REGEN by hash, unknown bytes), the renamed cases (def repointed to a render of
ours, case twin, render registered at the path before, a finished render bound to the def+path), a mandrake-packaged
"donor" variant that is NOT donor, the stand-in ruling that is not a keep, and fail-closed (the gate cannot be built
-> submit files nothing; a row that errors is refused).
"""
from __future__ import annotations

# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_regen_eligibility_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import artledger as A  # noqa: E402
import regen_eligibility as RE  # noqa: E402

FAILS = []


def check(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond else f"  [{str(detail)[:600]}]"))
    if not cond:
        FAILS.append(msg)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


B = {k: f"{k}-bytes".encode() for k in ("donor", "donorown", "kept", "regen", "unknown", "standin", "twin", "newregen")}
B["ph"] = b"PH-geometric"
M = "src/RimMandrake/Fake"

DEFS = """<Defs>
 <ThingDef><defName>RM_None</defName><graphicData><texPath>Things/RM_None/RM_None</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Ph</defName><graphicData><texPath>Things/RM_Ph</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Donor</defName><graphicData><texPath>Things/RM_Donor</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_DonorOwn</defName><graphicData><texPath>Things/RM_DonorOwn</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Kept</defName><graphicData><texPath>Things/RM_Kept</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Regen</defName><graphicData><texPath>Things/RM_Regen</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Unknown</defName><graphicData><texPath>Things/RM_Unknown</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Standin</defName><graphicData><texPath>StandIn/Things/RM_Standin</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Twin</defName><graphicData><texPath>Things/RM_Twin</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Leather</defName><graphicData><texPath>Things/Item/Resource/Leather</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Moved</defName><graphicData><texPath>Things/RM_Moved_new/RM_Moved_new</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Repointed</defName><graphicData><texPath>Things/Item/RM_Repointed/RM_Repointed</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Was</defName><graphicData><texPath>Things/RM_Was</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Bound</defName><graphicData><texPath>Things/Item/Cloth</texPath></graphicData></ThingDef>
 <ThingDef><defName>RM_Err</defName><graphicData><texPath>Things/Item/Err</texPath></graphicData></ThingDef>
 <PawnKindDef><defName>RM_Shell</defName><alternateGraphics><li><texPath>Things/RM_Shell/OpenB</texPath>
   <stationaryTexPath>Things/RM_Shell/ClosedB</stationaryTexPath><swimmingTexPath>Things/RM_Shell/SwimB</swimmingTexPath>
 </li></alternateGraphics></PawnKindDef>
 <AlienRace.ThingDef_AlienRace><defName>RM_HarDroid</defName><alienRace><graphicPaths>
   <body><path>HAR/Droid/RM_HarDroid</path></body><head><path></path></head>
 </graphicPaths></alienRace></AlienRace.ThingDef_AlienRace>
 <AlienRace.ThingDef_AlienRace><defName>RM_HarFlat</defName><alienRace><graphicPaths>
   <body>HAR/Droid/RM_HarFlat</body>
 </graphicPaths></alienRace></AlienRace.ThingDef_AlienRace>
 <AlienRace.ThingDef_AlienRace><defName>RM_HarMask</defName><alienRace><graphicPaths>
   <bodyMasks><path>HAR/Droid/RM_HarMask</path></bodyMasks>
 </graphicPaths></alienRace><comps><li><path>HAR/Droid/RM_HarStray</path></li></comps></AlienRace.ThingDef_AlienRace>
</Defs>"""


def build_repo() -> Path:
    root = Path(tempfile.mkdtemp(prefix="regen_elig_"))
    (root / M / "Defs").mkdir(parents=True)
    (root / M / "Defs" / "d.xml").write_text(DEFS)
    tex = root / M / "Textures"
    files = {"Things/RM_Ph": "ph", "Things/RM_Donor": "donor", "Things/RM_DonorOwn": "donorown",
             "Things/RM_Kept": "kept", "Things/RM_Regen": "regen", "Things/RM_Unknown": "unknown",
             "StandIn/Things/RM_Standin": "standin", "Things/rm_twin": "twin",
             "Things/RM_Moved_new/RM_Moved_new": "newregen", "Things/Item/RM_Repointed/RM_Repointed": "newregen"}
    for rel, k in files.items():
        p = tex / (rel + ".png")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(B[k])
    return root


def var(i, s, **kw):
    return dict({"type": "variant", "id": f"v{i}", "sha": s, "ts": "2026-10-18T00:00:00-0700"}, **kw)


def events():
    return [
        var(1, sha(B["donor"]), kind="donor", donor_pkg="sarg.alphabiomes"),
        var(2, sha(B["donorown"]), kind="donor", donor_pkg="mandrake.rm.biomes"),     # our own deployed mod: NOT donor
        var(3, sha(B["kept"]), kind="donor", donor_pkg="sarg.alphabiomes"),
        {"type": "ruling", "id": "r1", "verdict": "keep", "by": "owner", "trust": "ruled",
         "target": {"sha": sha(B["kept"])}, "said": "", "via": "x_sheet.decisions.json"},
        var(4, sha(B["regen"]), kind="artpipe", job="dregen_RM_Regen_v1"),
        var(5, sha(B["standin"]), kind="donor", provenance={"kind": "donor", "standin": True}),
        {"type": "ruling", "id": "r2", "verdict": "keep", "by": "owner", "trust": "ruled",
         "target": {"sha": sha(B["standin"])}, "via": "art install (owner words)",
         "said": "Just put in placeholder art for now or donor copies and retire these mods!!! Just get it done."},
        var(6, sha(B["twin"]), kind="install", provenance={"accepted_for_now": True}),
        var(7, sha(B["newregen"]), kind="artpipe", job="dregen_RM_Moved_v1"),
        var(8, "f" * 64, kind="artpipe", job="texregen_RM_Was_v1", res="Things/RM_Was"),
        var(9, "e" * 64, kind="artpipe", job="dregen_RM_Bound_v1"),
        {"type": "binding", "id": "b1", "sha": "e" * 64, "subject": "RM_Bound", "texpath": "Things/Item/RM_Bound/RM_Bound",
         "job": "dregen_RM_Bound_v1"},
    ]


def game_classify(res):
    if res.startswith("Things/Item/Resource/Leather"):
        return {"cat": "VANILLA", "by": "ludeon.rimworld"}
    if res == "Things/Item/Err":
        raise RuntimeError("index blind")
    if res.startswith("HAR/Droid/"):
        return {"cat": "DONOR", "by": "donor.outerrim"}
    return {"cat": "MISSING", "by": None}


def gate(root, **kw):
    a = dict(repo=root, idx=A.Index(events()), game_classify=game_classify, game_file=lambda res: [],
             placeholder_reason=lambda b: "geometric circle" if bytes(b).startswith(b"PH") else None,
             allowlist={"entries": []})
    a.update(kw)
    return RE.Gate(**a)


def row(dn, **kw):
    return dict({"id": f"dregen_{dn}_v1", "target_def": dn, "facings": []}, **kw)


def it(rel):
    return f"{M}/Textures/{rel}.png"


def t_gravship_gap_slots_keep_separate_history():
    # A gravship audit gap names a Multi def. The reference south must not claim its missing north or sides.
    root = build_repo()
    owed = root / "src/RimMandrake/Utils/gravship_rotation_owed.json"
    owed.parent.mkdir(parents=True)
    owed.write_text(json.dumps({
        "groups": [{"group": "MULTI_GAP", "defs": ["RM_Vat"]},
                   {"group": "PICTURE_SPIN", "defs": ["RM_Unlisted"]}],
    }))
    (root / M / "Defs" / "vat.xml").write_text(
        "<Defs>" + "".join(f"<ThingDef><defName>{dn}</defName><graphicData><texPath>Things/{dn}</texPath>"
                           "<graphicClass>Graphic_Multi</graphicClass></graphicData></ThingDef>"
                           for dn in ("RM_Vat", "RM_Unlisted")) + "</Defs>")
    (root / M / "Textures/Things/RM_Vat_south.png").write_bytes(B["regen"])
    vat_events = events() + [
        var(30, sha(B["regen"]), kind="install", loc=it("Things/RM_Vat_south")),
        var(31, "a" * 64, kind="artpipe", job="vat_west", res="Things/RM_Vat"),
        var(32, "b" * 64, kind="artpipe", job="unlisted_south", res="Things/RM_Unlisted"),
    ]
    vat = gate(root, idx=A.Index(vat_events),
               game_classify=lambda res: {"cat": "OURS"} if res == "Things/RM_Vat" else game_classify(res),
               game_file=lambda res: [("mandrake.rm.biomes", root / it("Things/RM_Vat_south"))])
    for dn, facing, want in [("RM_Vat", "north", "NONE"), ("RM_Vat", "east", "NONE"),
                             ("RM_Vat", "south", "REFUSED_REGEN"), ("RM_Vat", "west", "REFUSED_REGEN"),
                             ("RM_Unlisted", "east", "REFUSED_REGEN")]:
        v = vat.classify(row(dn, install_to=it(f"Things/{dn}_{facing}"), facing=facing))
        check(v["verdict"] == want, f"gravship gap: {dn} {facing} is {want}", v)

    # A finished west render can have only a binding at the base texture path.
    bound_west = var(33, "c" * 64, kind="artpipe")
    binding = {"type": "binding", "id": "b33", "sha": bound_west["sha"], "subject": "RM_Vat",
               "texpath": "Things/RM_Vat", "job": "vat_west"}
    bound = gate(root, idx=A.Index([bound_west, binding]),
                 game_classify=vat.game_classify, game_file=vat.game_file)
    for facing, want in [("west", "REFUSED_REGEN"), ("east", "NONE")]:
        v = bound.classify(row("RM_Vat", install_to=it(f"Things/RM_Vat_{facing}"), facing=facing))
        check(v["verdict"] == want, f"gravship gap with a west binding: {facing} is {want}", v)


def main() -> int:
    root = build_repo()
    g = gate(root)
    cases = [
        ("NONE: nothing anywhere for a path a def draws", row("RM_None", install_to=it("Things/RM_None/RM_None")), "NONE"),
        ("PLACEHOLDER: geometric bytes", row("RM_Ph", install_to=it("Things/RM_Ph")), "PLACEHOLDER"),
        ("DONOR: ledger donor variant from a donor package", row("RM_Donor", install_to=it("Things/RM_Donor")), "DONOR"),
        ("DONOR: a StandIn/ copy with standin provenance; the stand-in ruling is not a keep",
         row("RM_Standin", install_to=it("Things/RM_Standin")), "DONOR"),
        ("DONOR: vanilla serves the path (census)", row("RM_Leather", target_texpath="Things/Item/Resource/Leather"), "DONOR"),
        ("refused: 'donor' variant recorded from our own mandrake.* deployed mod is NOT donor",
         row("RM_DonorOwn", install_to=it("Things/RM_DonorOwn")), "REFUSED_UNCONFIRMED"),
        ("refused KEPT: owner keep on donor bytes", row("RM_Kept", install_to=it("Things/RM_Kept")), "REFUSED_KEPT"),
        ("refused REGEN: bytes are an artpipe render (hash)", row("RM_Regen", install_to=it("Things/RM_Regen")), "REFUSED_REGEN"),
        ("refused UNCONFIRMED: bytes of unknown provenance", row("RM_Unknown", install_to=it("Things/RM_Unknown")),
         "REFUSED_UNCONFIRMED"),
        ("renamed: case twin holds an accepted render", row("RM_Twin", install_to=it("Things/RM_Twin")), "REFUSED_REGEN"),
        ("renamed: install_to no def draws any more; def now draws a render of ours",
         row("RM_Moved", install_to=it("Things/RM_Moved_old")), "REFUSED_REGEN"),
        ("renamed: external job whose def was repointed to a render of ours",
         row("RM_Repointed", target_texpath="Things/Item/Repointable"), "REFUSED_REGEN"),
        ("renamed: file gone but a render was registered at the path", row("RM_Was", install_to=it("Things/RM_Was")),
         "REFUSED_REGEN"),
        ("regenerated: a finished render is bound to the def's own path (awaiting install)",
         row("RM_Bound", target_texpath="Things/Item/Cloth"), "REFUSED_REGEN"),
        ("renamed/removed def: target_def gone from our XML", row("RM_Gone", install_to=it("Things/RM_Gone")),
         "REFUSED_UNCONFIRMED"),
        ("fail closed per row: a classifier error refuses the row", row("RM_Err", target_texpath="Things/Item/Err"),
         "REFUSED_UNCONFIRMED"),
        ("a row naming no destination is refused", row("RM_None"), "REFUSED_UNCONFIRMED"),
        # an alternate graphic draws its stationary and swimming pictures from their own fields (AlternateGraphic:
        # stationaryTexPath, swimmingTexPath), not a texPath tag: the oddu's closed variants read 'no def draws' (2026-12-05)
        ("alternate graphic: a stationaryTexPath picture is drawn by its kind",
         row("RM_Shell", install_to=it("Things/RM_Shell/ClosedB")), "NONE"),
        ("alternate graphic: a swimmingTexPath picture is drawn by its kind",
         row("RM_Shell", install_to=it("Things/RM_Shell/SwimB")), "NONE"),
        # HAR races draw their body from alienRace/graphicPaths/body (<path> child or bare text), not a TEXTAGS tag
        # (REGENGATE_ALIENRACE_BODYPATH_FIX_DONOR_BLIND: a donor-art race read 'def no longer exists')
        ("HAR race: graphicPaths body <path> served by a donor is DONOR",
         row("RM_HarDroid", target_texpath="HAR/Droid/RM_HarDroid", facing="south"), "DONOR"),
        ("HAR race: graphicPaths bare-text body served by a donor is DONOR",
         row("RM_HarFlat", target_texpath="HAR/Droid/RM_HarFlat", facing="south"), "DONOR"),
        ("HAR race: a path the race does not draw stays refused",
         row("RM_HarDroid", target_texpath="HAR/Droid/RM_HarOther", facing="south"), "REFUSED_UNCONFIRMED"),
        ("HAR race: a mask path is not drawn art (def reads as drawing nothing)",
         row("RM_HarMask", target_texpath="HAR/Droid/RM_HarMask", facing="south"), "REFUSED_UNCONFIRMED"),
        ("HAR race: a <path> outside graphicPaths is not drawn art",
         row("RM_HarMask", target_texpath="HAR/Droid/RM_HarStray", facing="south"), "REFUSED_UNCONFIRMED"),
    ]
    for msg, r, want in cases:
        v = g.classify(r)
        check(v["verdict"] == want and v["eligible"] == (want in RE.ELIGIBLE), msg, v)
    v = g.classify(row("RM_HarDroid", target_texpath="HAR/Droid/RM_HarOther", facing="south"))
    check("no longer draws" in v["reason"], "HAR race is seen (refused for the path, not as a missing def)", v)
    # TerrainDef / WeatherDef: the art lands at a CONTRACT path only C# names (texturePath is a vanilla stand-in)
    (root / M / "Defs" / "s.xml").write_text(
        "<Defs><TerrainDef><defName>RM_SurfT</defName><texturePath>Terrain/Surfaces/Carpet</texturePath></TerrainDef>"
        "<TerrainDef><defName>RM_SurfNoCs</defName><texturePath>Terrain/Surfaces/Carpet</texturePath></TerrainDef>"
        "<WeatherDef><defName>RM_SurfW</defName><overlayClasses><li>Foo.RM_Overlay_SurfW</li></overlayClasses></WeatherDef></Defs>")
    (root / M / "Source").mkdir(exist_ok=True)
    (root / M / "Source" / "Art.cs").write_text('class A { const string T = "Terrain/Surfaces/RM_SurfT"; '
                                                'const string W = "Weather/RM_SurfWOverlay"; class RM_Overlay_SurfW {} }')
    g3 = gate(root)
    for msg, r, want in [
        ("TerrainDef contract path named in the mod's C#: NONE (owed), not 'no def draws'",
         row("RM_SurfT", install_to=it("Terrain/Surfaces/RM_SurfT")), "NONE"),
        ("WeatherDef overlay texture named in C# beside its overlay class: NONE",
         row("RM_SurfW", install_to=it("Weather/RM_SurfWOverlay")), "NONE"),
        ("TerrainDef whose contract path no C# names stays refused",
         row("RM_SurfNoCs", install_to=it("Terrain/Surfaces/RM_SurfNoCs")), "REFUSED_UNCONFIRMED"),
        ("TerrainDef: a C# literal for ANOTHER def's path does not make this def draw it",
         row("RM_SurfNoCs", install_to=it("Terrain/Surfaces/RM_SurfT")), "REFUSED_UNCONFIRMED"),
    ]:
        v = g3.classify(r)
        check(v["verdict"] == want, msg, v)
    (root / M / "Textures/Terrain/Surfaces").mkdir(parents=True)
    (root / M / "Textures/Terrain/Surfaces/RM_SurfT.png").write_bytes(B["regen"])
    v = gate(root).classify(row("RM_SurfT", install_to=it("Terrain/Surfaces/RM_SurfT")))
    check(v["verdict"] == "REFUSED_REGEN", "TerrainDef contract path already holding a render stays refused", v)
    # flip-book: a PawnKindDef's flyingAnimationFramePathPrefix names <prefix>1..<FrameCount>, never the bare prefix
    # (before: the frames read as "no def draws it" and a NONE flight frame was refused as renamed-to-a-render)
    (root / M / "Defs" / "f.xml").write_text(
        "<Defs><ThingDef><defName>RM_Fly</defName><race><body>Bird</body></race></ThingDef>"
        "<PawnKindDef><defName>RM_Fly</defName><race>RM_Fly</race>"
        "<flyingAnimationFramePathPrefix>Things/RM_Fly/Flying/RM_Fly_Flying_</flyingAnimationFramePathPrefix>"
        "<flyingAnimationFrameCount>4</flyingAnimationFrameCount>"
        "<lifeStages><li><bodyGraphicData><texPath>Things/RM_Fly/RM_Fly</texPath></bodyGraphicData></li></lifeStages>"
        "</PawnKindDef>"
        "<ThingDef><defName>RM_FlyNoCount</defName></ThingDef>"
        "<PawnKindDef><defName>RM_FlyNoCount</defName><race>RM_FlyNoCount</race>"
        "<flyingAnimationFramePathPrefix>Things/RM_FlyNoCount/F_</flyingAnimationFramePathPrefix></PawnKindDef></Defs>")
    gf = gate(root)
    fl = "Things/RM_Fly/Flying/RM_Fly_Flying_"
    for msg, r, want in [
        ("flip-book frame 1 (install_to, per facing) the prefix names: NONE",
         row("RM_Fly", install_to=it(fl + "1_{facing}"), facings=["east", "north", "south"]), "NONE"),
        ("flip-book last frame (FrameCount) via target_texpath: NONE", row("RM_Fly", target_texpath=fl + "4"), "NONE"),
        ("flip-book frame past FrameCount is not drawn", row("RM_Fly", install_to=it(fl + "5_east"), facing="east"),
         "REFUSED_UNCONFIRMED"),
        ("flip-book prefix with no FrameCount expands nothing (fail closed)",
         row("RM_FlyNoCount", install_to=it("Things/RM_FlyNoCount/F_1_east"), facing="east"), "REFUSED_UNCONFIRMED"),
    ]:
        v = gf.classify(r)
        check(v["verdict"] == want, msg, v)
    (root / M / "Defs" / "f.xml").unlink()
    # facings: every facing must be confirmed; one regenerated facing refuses the row
    (root / M / "Textures/Things/RM_Fac").mkdir(parents=True)
    (root / M / "Textures/Things/RM_Fac/RM_Fac_east.png").write_bytes(B["donor"])
    (root / M / "Textures/Things/RM_Fac/RM_Fac_south.png").write_bytes(B["regen"])
    (root / M / "Defs" / "e.xml").write_text("<Defs><ThingDef><defName>RM_Fac</defName><graphicData>"
                                             "<texPath>Things/RM_Fac/RM_Fac</texPath></graphicData></ThingDef></Defs>")
    g2 = gate(root)
    v = g2.classify(row("RM_Fac", install_to=it("Things/RM_Fac/RM_Fac_{facing}"), facings=["east", "south"]))
    check(v["verdict"] == "REFUSED_REGEN" and not v["eligible"], "one regenerated facing refuses the whole row", v)
    v = g2.classify(row("RM_Fac", install_to=it("Things/RM_Fac/RM_Fac_east"), facing="east"))
    check(v["verdict"] == "DONOR", "a per-facing job file is judged on its own facing", v)

    # an OWED facing (CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO): a creature drawn on one picture whose texPath the facing
    # census lists in facing_art_owed.json may get its missing facings; the one picture itself stays protected, and a
    # creature the list does not name is refused as before
    owed_p = root / "src/RimMandrake/Utils/facing_art_owed.json"
    owed_p.parent.mkdir(parents=True, exist_ok=True)
    owed_p.write_text(json.dumps({"texPaths": ["Things/RM_One/RM_One"]}))
    for dn in ("RM_One", "RM_Other"):
        (root / M / "Textures/Things" / dn).mkdir(parents=True)
        (root / M / "Textures/Things" / dn / f"{dn}.png").write_bytes(f"{dn}-render".encode())
    (root / M / "Textures/Things/RM_One/RM_One_north.png").write_bytes(B["regen"])
    (root / M / "Defs" / "o.xml").write_text(
        "<Defs>" + "".join(f"<ThingDef><defName>{dn}</defName><graphicData><texPath>Things/{dn}/{dn}</texPath>"
                           "<graphicClass>Graphic_Single</graphicClass></graphicData></ThingDef>" for dn in ("RM_One", "RM_Other"))
        + "</Defs>")
    one_events = events() + [var(20, sha(b"RM_One-render"), kind="artpipe", job="chill_one_v1", res="Things/RM_One/RM_One"),
                             var(21, sha(b"RM_Other-render"), kind="artpipe", job="chill_other_v1",
                                 res="Things/RM_Other/RM_Other"),
                             var(22, "d" * 64, kind="artpipe", job="old_one_west",
                                 loc="src/RimMandrake/Fake/Textures/Things/RM_One/RM_One_west.png")]
    deployed = {"Things/RM_One/RM_One": [("mandrake.rm.biomes", root / M / "Textures/Things/RM_One/RM_One.png")]}
    go = gate(root, idx=A.Index(one_events), game_file=lambda res: deployed.get(res, []),
              game_classify=lambda res: {"cat": "OURS", "by": "mandrake.rm.biomes"} if res in deployed else game_classify(res))
    for msg, r, want in [
        ("owed facing: a missing _south of a one-picture creature the census owes is NONE",
         row("RM_One", install_to=it("Things/RM_One/RM_One_south"), facing="south"), "NONE"),
        ("owed facing: the one picture itself (no facing) stays REFUSED_REGEN",
         row("RM_One", install_to=it("Things/RM_One/RM_One")), "REFUSED_REGEN"),
        ("owed facing: a facing file that exists is judged by its bytes (a render of ours: REGEN)",
         row("RM_One", install_to=it("Things/RM_One/RM_One_north"), facing="north"), "REFUSED_REGEN"),
        ("owed facing: a render registered at the facing itself still refuses",
         row("RM_One", install_to=it("Things/RM_One/RM_One_west"), facing="west"), "REFUSED_REGEN"),
        ("not owed: a one-picture creature the list does not name is refused as before",
         row("RM_Other", install_to=it("Things/RM_Other/RM_Other_south"), facing="south"), "REFUSED_REGEN"),
    ]:
        v = go.classify(r)
        check(v["verdict"] == want, msg, v)
    for p in ("o.xml",):
        (root / M / "Defs" / p).unlink()
    owed_p.unlink()

    t_gravship_gap_slots_keep_separate_history()

    # fail closed: the gate cannot be built -> GateError, and submit files nothing
    class Blind:
        @property
        def variants(self):
            raise OSError("ledger unreadable")
    try:
        gate(root, idx=Blind())
        check(False, "a gate whose ledger is unreadable raises GateError")
    except RE.GateError:
        check(True, "a gate whose ledger is unreadable raises GateError")
    import donor_regen_jobs as DJ
    calls = []
    orig_gate, orig_run, orig_if = DJ.RE.Gate, DJ.subprocess.run, DJ.in_flight

    def boom(*a, **k):
        raise RE.GateError("synthetic")
    jf = root / "jobs.json"
    jf.write_text(json.dumps({"rows": [row("RM_None", install_to=it("Things/RM_None/RM_None"))]}))
    try:
        DJ.RE.Gate = boom
        DJ.subprocess.run = lambda *a, **k: calls.append(a)
        DJ.in_flight = lambda: 0
        rc = DJ.submit([jf], 40, True)
        check(rc == 2 and not calls, "submit with a broken gate exits 2 and calls fill_queue zero times", (rc, calls))
        # a working gate that refuses every row: submit files nothing
        DJ.RE.Gate = orig_gate
        jf.write_text(json.dumps({"rows": [row("RM_Regen", install_to=it("Things/RM_Regen"))]}))
        orig_qv = DJ.queue_view
        DJ.queue_view = lambda: ({}, set())
        rc = DJ.submit([jf], 40, True, gate=g, journal=lambda: 0, requeue_pool=False)
        check(not calls, "submit never files a refused row", calls)
        DJ.queue_view = orig_qv
    finally:
        DJ.RE.Gate, DJ.subprocess.run, DJ.in_flight = orig_gate, orig_run, orig_if
    # requeue: 429-failed + gate-eligible only, batch cap, room cap, backoff, fail closed
    art = Path(tempfile.mkdtemp(prefix="regen_art_"))
    for d in ("pending", "active", "failed"):
        (art / d).mkdir()

    def fail(dn, cause="ERROR: exceeded retry limit, last status: 429 Too Many Requests", **kw):
        j = row(dn, install_to=it(f"Things/{dn}"), **kw)
        (art / "failed" / (j["id"] + ".json")).write_text(json.dumps(j))
        (art / "failed" / (j["id"] + ".manifest.json")).write_text(json.dumps({"worker_stderr_tail": cause}))
        return j["id"]
    for i in range(12):
        fail("RM_Donor")                                   # same id rewritten: one file; vary below
    ids = []
    for i in range(12):
        j = row("RM_Donor", id=f"dregen_RM_Donor_n{i}_v1", install_to=it("Things/RM_Donor"))
        (art / "failed" / (j["id"] + ".json")).write_text(json.dumps(j))
        (art / "failed" / (j["id"] + ".manifest.json")).write_text(json.dumps({"worker_stderr_tail": "HTTP 429"}))
        ids.append(j["id"])
    kept = fail("RM_Kept")
    regen = fail("RM_Regen")
    other = fail("RM_Donor", cause="derivation impossible", id="dregen_RM_Donor_other_v1")
    g2 = gate(root)
    pool = DJ.eligible_failed(art, g2)
    pid = {j["id"] for j, _ in pool}
    check(kept not in pid and regen not in pid, "requeue pool excludes KEPT and regenerated jobs", pid)
    check("dregen_RM_Donor_other_v1" not in pid, "requeue pool excludes non-429 failures")
    check(len(pool) == 13, "requeue pool = the 429 + gate-eligible jobs", len(pool))
    check(DJ.requeue(art, 40, 10, True, g2, journal=lambda: 0) == 0 and len(list((art / "pending").iterdir())) == 0,
          "requeue dry run moves nothing")
    DJ.requeue(art, 40, 10, False, g2, journal=lambda: 0)
    npend = len([f for f in (art / "pending").iterdir()])
    check(npend == 10, "requeue moves at most 10 per run", npend)
    check(not [f for f in (art / "failed").iterdir() if f.name.startswith(sorted(pid)[0]) and f.exists()
               and (art / "pending" / (f.name)).exists()], "moved job left failed/")
    DJ.requeue(art, 40, 10, False, g2, journal=lambda: 3)
    check(len(list((art / "pending").iterdir())) == 10, "a 429 in the journal files nothing (backing off)")
    DJ.requeue(art, 12, 10, False, g2, journal=lambda: 0)
    check(len(list((art / "pending").iterdir())) == 12, "requeue honours the cap on pending+active",
          len(list((art / "pending").iterdir())))

    def unreadable():
        raise OSError("no journal")
    DJ.requeue(art, 99, 10, False, g2, journal=unreadable)
    check(len(list((art / "pending").iterdir())) == 12, "an unreadable journal backs off (fail closed)")

    def boom2(*a, **k):
        raise RE.GateError("synthetic")
    orig_g2 = DJ.RE.Gate
    DJ.RE.Gate = boom2
    try:
        rc = DJ.requeue(art, 99, 10, False, None, journal=lambda: 0)
    finally:
        DJ.RE.Gate = orig_g2
    check(rc == 2 and len(list((art / "pending").iterdir())) == 12, "requeue with a broken gate files nothing")
    DJ.in_flight = lambda: 0
    print(f"\n{'FAILED' if FAILS else 'OK'}: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
