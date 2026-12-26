#!/usr/bin/env python3
"""selftest_bulk_accept_kept.py -- bulk_accept_renders.apply never passes his words for him: an install the art ledger
refuses (owner-KEPT, rejected, redo) is reported and nothing else is tried. The tool used to retry with his 2026-10-18
"accept all" quote, which replaced a kept picture on any later run (155 of 271 planned rows were owner-KEPT on
2026-10-19). Also: the artpipe queue is found under ARTPIPE_STATE_DIR, the name state_dir.py reads.

    python3 src/RimMandrake/Utils/art/selftest_bulk_accept_kept.py      exit 0 PASS, 1 FAIL
"""
from __future__ import annotations

import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="selftest_bak_"))      # hermetic: no real queue, store or ledger is touched
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_DATA_ROOT"] = str(TMP / "data")
os.environ["ARTPIPE_STATE"] = str(TMP / "artpipe")
os.environ.pop("BULK_ACCEPT_NO_OWNER_OVERRIDE", None)      # the manual run the docstring documents
sys.path.insert(0, str(HERE))
import bulk_accept_renders as BA  # noqa: E402

FAILS = []


def check(cond, what, detail=""):
    print(("PASS " if cond else "FAIL ") + what + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(what)


def refused_install(message):
    """Run apply() on a one-row plan whose install the ledger refuses with `message` -> (install calls, applied log)."""
    calls = []

    def install(mod, rel, sha, **kw):
        calls.append(kw)
        if kw.get("owner_said"):
            return {"status": "installed"}                 # his words WOULD get past the ledger
        raise BA.A.Refused(message)

    png = TMP / "render.png"
    png.write_bytes(b"render")
    plan = TMP / "plan.json"
    plan.write_text(json.dumps({"rows": [{"dest": "src/T/M/Textures/a.png", "job": "j1", "png": str(png)}],
                                "repoint": [], "retire": []}))
    (TMP / "artpipe").mkdir(exist_ok=True)
    real = (BA.A.install, BA.A.locate, BA.A.store_put_bytes, BA.sha_of)
    BA.A.install, BA.A.locate = install, lambda p: ("src/T/M", "a.png")
    BA.A.store_put_bytes, BA.sha_of = lambda b: "0" * 64, lambda p: "0" * 64
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            BA.apply(plan, None, False)
    finally:
        BA.A.install, BA.A.locate, BA.A.store_put_bytes, BA.sha_of = real
    return calls, json.loads(plan.with_suffix(".applied.json").read_text())


def check_external_repoint():
    source = ("<Defs>\n"
              "  <ThingDef><graphicData><texPath>Things/Shared</texPath></graphicData>"
              "<defName>RM_First</defName></ThingDef>\n"
              "  <ThingDef><defName>RM_Second</defName><graphicData>"
              "<texPath>Things/Shared</texPath></graphicData></ThingDef>\n"
              "</Defs>")
    repoint = {"kind": "external", "def": "RM_First", "from": "Things/Shared", "to": "Things/RM_First"}
    root = ET.fromstring(BA.repoint_text(source, repoint))
    paths = {d.findtext("defName"): d.findtext("graphicData/texPath") for d in root}
    check(paths == {"RM_First": "Things/RM_First", "RM_Second": "Things/Shared"},
          "external repoint changes only the named def in compact XML", paths)


def check_repoint_drops_the_borrowed_tint():
    """Our drawing is in its own colours; the def's <color> was there to tint the borrowed picture and would tint ours
    a second time (RM_SkellarnChitin (40,34,30) draws a black lump). Alpha stays, and the rest of the file is untouched."""
    source = ('<?xml version="1.0" encoding="utf-8"?>\n<!-- the file\'s own note -->\n<Defs>\n'
              '  <ThingDef ParentName="X"  Name="Y">\n    <defName>RM_A</defName>\n    <graphicData>\n'
              '      <texPath>Things/Shared</texPath>\n      <graphicClass>Graphic_MealVariants</graphicClass>\n'
              '      <color>(40, 34, 30, 200)</color>\n    </graphicData>\n  </ThingDef>\n'
              '  <TerrainDef><defName>RM_T</defName><texturePath>Things/Shared</texturePath>'
              '<color>(0.7, 0.7, 0.7)</color></TerrainDef>\n'
              '  <ThingDef><defName>RM_I</defName><graphicData><texPath>Things/Shared</texPath></graphicData>'
              '<color>(1,2,3)</color></ThingDef>\n</Defs>\n')
    rp = {"kind": "external", "from": "Things/Shared", "to": "Things/New"}
    a = BA.repoint_text(source, dict(rp, **{"def": "RM_A", "cls": "Graphic_StackCount"}))
    want = (source.replace("<texPath>Things/Shared</texPath>\n", "<texPath>Things/New</texPath>\n", 1)
            .replace("Graphic_MealVariants", "Graphic_StackCount").replace("(40, 34, 30, 200)", "(255,255,255,200)"))
    check(a == want, "a repoint changes the path, the class and the tint of one def, and no other byte", a)
    b = BA.repoint_text(source, dict(rp, **{"def": "RM_T"}))
    check("<texturePath>Things/New</texturePath><color>(1,1,1)</color>" in b, "a terrain tint goes with its borrowed picture", b)
    c = BA.repoint_text(source, dict(rp, **{"def": "RM_I", "tint": True}))
    check("<texPath>Things/New</texPath><color>(255,255,255)</color></graphicData><color>(1,2,3)</color>" in c,
          "a tint inherited from a parent def is overridden in the def", c)


def check_repoint_keeps_to_the_graphic():
    """The game reads a colour as 0-to-1 only when no channel is over 1, alpha too; and a class or a tint belongs beside
    texPath, never in the def itself or in <apparel>, which have no such field."""
    whites = [BA.RS.white(c) for c in ("(0, 0, 0, 0.5)", "RGBA(1, 0, 0, 1)", "(0.2,0.3,0.4)", "(0, 0, 0, 200)", "(40,34,30,200)")]
    check(whites == ["(1,1,1,0.5)", "(1,1,1,1)", "(1,1,1)", "(255,255,255,200)", "(255,255,255,200)"],
          "white keeps the tint's own scale", whites)
    src = ("<Defs><ThingDef><defName>RM_A</defName><uiIconPath>A</uiIconPath><uiIconColor>(9,9,9)</uiIconColor>"
           "<graphicData><texPath>A</texPath></graphicData><apparel><wornGraphicPath>A</wornGraphicPath></apparel></ThingDef></Defs>")
    out = BA.repoint_text(src, {"kind": "external", "def": "RM_A", "from": "A", "to": "B", "cls": "Graphic_Single", "tint": True})
    check(out == src.replace(">A<", ">B<").replace("(9,9,9)", "(255,255,255)").replace(
        "</texPath>", "</texPath><graphicClass>Graphic_Single</graphicClass><color>(255,255,255)</color>"),
        "class and tint go in beside texPath only", out)


def check_one_picture_for_a_shared_slot():
    """One drawing with no facing is installable wherever the game draws one picture: a terrain, an icon, an inherited
    Graphic_Single, and as the only file of a stack or cluster folder. A Graphic_Multi still needs its facings."""
    root = TMP / "slots"
    (root / "src/T/M/Defs").mkdir(parents=True, exist_ok=True)
    (root / "src/T/M/Textures").mkdir(parents=True, exist_ok=True)
    g = "<graphicData><texPath>Things/{0}</texPath>{1}</graphicData>"
    cls = "<graphicClass>{}</graphicClass>".format
    (root / "src/T/M/Defs/a.xml").write_text(
        "<Defs><TerrainDef><defName>RM_Ter</defName><texturePath>Terrain/Soil</texturePath></TerrainDef>"
        "<GeneDef><defName>RM_Gen</defName><iconPath>UI/Gene</iconPath></GeneDef>"
        "<ThingDef Name='Base'><graphicData><graphicClass>Graphic_Single</graphicClass><color>(9,9,9)</color></graphicData></ThingDef>"
        "<ThingDef ParentName='Base'><defName>RM_Inh</defName>" + g.format("Inh", "") + "</ThingDef>"
        "<ThingDef><defName>RM_Stk</defName>" + g.format("Stk", cls("Graphic_StackCount")) + "</ThingDef>"
        "<ThingDef><defName>RM_Meal</defName>" + g.format("Fine", cls("Graphic_MealVariants")) + "</ThingDef>"
        "<ThingDef><defName>RM_Mul</defName>" + g.format("Mul", cls("Graphic_Multi")) + "</ThingDef></Defs>")
    real = (BA.REPO, BA.SRC, BA.GAME_DEFS)
    BA.REPO, BA.SRC, BA.GAME_DEFS = root, root / "src", TMP / "no_game_here"
    try:
        repo = BA.Repo()
        got = {}
        for dn, tp in (("RM_Ter", "Terrain/Soil"), ("RM_Gen", "UI/Gene"), ("RM_Inh", "Things/Inh"),
                       ("RM_Stk", "Things/Stk"), ("RM_Meal", "Things/Fine"), ("RM_Mul", "Things/Mul")):
            dest, how, fix = BA.resolve_texpath(repo, tp, {"id": "x_v1", "target_def": dn})
            got[dn] = (dest and dest.split("/Textures/")[1], fix and fix["to"], fix and fix.get("cls"), bool(fix and fix.get("tint")))
    finally:
        BA.REPO, BA.SRC, BA.GAME_DEFS = real
    check(got["RM_Ter"][:3] == ("Terrain/RM_Ter/RM_Ter.png", "Terrain/RM_Ter/RM_Ter", None), "one drawing fills a terrain", got["RM_Ter"])
    check(got["RM_Gen"][0] == "UI/RM_Gen/RM_Gen.png", "one drawing fills an icon", got["RM_Gen"])
    check(got["RM_Inh"] == ("Things/RM_Inh/RM_Inh.png", "Things/RM_Inh/RM_Inh", None, True),
          "an inherited Graphic_Single is found, with its inherited tint", got["RM_Inh"])
    check(got["RM_Stk"][:3] == ("Things/RM_Stk/RM_Stk_a.png", "Things/RM_Stk", None), "one drawing fills a stack folder", got["RM_Stk"])
    check(got["RM_Meal"][:3] == ("Things/RM_Meal/RM_Meal_a.png", "Things/RM_Meal", "Graphic_StackCount"),
          "a meal with one picture is no longer Graphic_MealVariants, which needs three", got["RM_Meal"])
    check(got["RM_Mul"][0] is None, "a Graphic_Multi with one drawing stays out", got["RM_Mul"])


def check_ground_tile_is_healed_before_it_is_judged_or_installed():
    import numpy as np
    from PIL import Image
    a = np.random.default_rng(1).integers(90, 130, (128, 128, 3)).astype("uint8")
    a[0], a[-1], a[:, 0], a[:, -1] = 20, 20, 20, 20                 # the 1-px dark frame that the drawings carry
    png, real = TMP / "ground.png", BA.ART
    Image.fromarray(a).save(png)
    BA.ART = TMP / "queue_h"
    try:
        ground = BA.wrapped(png, {"target_texpath": "Terrain/Surfaces/Soil"})
        again = BA.wrapped(png, {"install_to": "src/T/M/Textures/Terrain/X.png"})
        item = BA.wrapped(png, {"target_texpath": "Things/Item/X"})
    finally:
        BA.ART = real
    check(ground != png and not BA.TW.problems(ground), "a framed ground tile is healed", BA.TW.problems(ground))
    check(again == ground and item == png, "the healed ground is the same file each time, and an item is left alone", (again, item))


def check_judged_install():
    """Only the picture a verdict names (job AND bytes) goes in, under that verdict and with no words of his."""
    calls, pngs = [], {n: TMP / f"{n}.png" for n in ("kept", "refused", "changed", "unjudged")}
    for n, p in pngs.items():
        p.write_bytes(n.encode())
    plan = TMP / "judged.json"
    plan.write_text(json.dumps({"rows": [{"dest": f"src/T/M/Textures/{n}.png", "job": n, "png": str(p)}
                                         for n, p in pngs.items()], "repoint": [], "retire": []}))
    root = TMP / "clone"
    vf = root / "infrastructure/state/delegated/2026-12-25/x.json"
    vf.parent.mkdir(parents=True, exist_ok=True)
    said = {"kept": "KEEP", "refused": "REDO", "changed": "KEEP"}
    shas = {n: BA.sha_of(p) for n, p in pngs.items()}
    shas["changed"] = "f" * 64                      # the judge saw other bytes under this job id
    vf.write_text(json.dumps({"verdicts": [{"job": n, "sha256": shas[n], "verdict": v} for n, v in said.items()]}))
    (TMP / "artpipe").mkdir(exist_ok=True)
    real = (BA.A.install, BA.A.locate, BA.A.store_put_bytes, BA.REPO)
    BA.A.install = lambda mod, rel, sha, **kw: calls.append((rel, kw)) or {"status": "refused-by-test"}
    BA.A.locate, BA.A.store_put_bytes, BA.REPO = lambda p: ("src/T/M", p.name), lambda b: "0" * 64, root
    (root / "src/T/M/Textures").mkdir(parents=True, exist_ok=True)
    (root / "src/T/M/Textures/kept.png").write_bytes(b"kept")
    (root / "src/T/M/Textures/unjudged.png").write_bytes(b"unjudged")
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            BA.apply(plan, None, False, vf)
    finally:
        BA.A.install, BA.A.locate, BA.A.store_put_bytes, BA.REPO = real
    check([c[0] for c in calls] == ["kept.png"], "a judged install takes only the picture the verdict keeps", calls)
    check(calls and calls[0][1].get("why") == "delegated: art infrastructure/state/delegated/2026-12-25/x.json"
          and "owner_said" not in calls[0][1]["provenance"] and "reason" not in calls[0][1],
          "a judged install carries its verdict and no words of his", calls)


def check_pruned_picture_is_read_from_the_store():
    q, real, was = TMP / "queue_p", BA.ART, os.environ.get("ARTSTORE")
    os.environ["ARTSTORE"] = str(TMP / "store")
    (q / "done").mkdir(parents=True, exist_ok=True)
    for j in ("pruned", "lost"):
        (q / "done" / f"{j}.json").write_text(json.dumps({"id": j}))
        (q / "done" / f"{j}.manifest.json").write_text("{}")
    sha = BA.A.store_put_bytes(b"the drawing")
    idx = type("Idx", (), {"variants": {sha: [{"kind": "artpipe", "job": "pruned", "date": "2026-12-05"}]}})()
    BA.ART, out = q, io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            jobs = BA.load_jobs(["pruned", "lost"], idx)
    finally:
        BA.ART = real
        os.environ.pop("ARTSTORE") if was is None else os.environ.__setitem__("ARTSTORE", was)
    check([Path(j["_png"]).read_bytes() for j in jobs] == [b"the drawing"], "a pruned drawing is read from the art store", jobs)
    check("NO PICTURE: lost" in out.getvalue(), "a drawing that is nowhere is named, not dropped", out.getvalue())


def check_each_pose_gets_a_path_of_its_own():
    """The piinnok's resting picture was dropped as a second copy of its body: both got the path RM_X/RM_X."""
    crab = "Things/Pawn/Animal/HermitCrab/"
    got = [BA.own_path(crab + n, "RM_X").rsplit("/", 2)[1:] for n in
           ("HermitCrabA", "HermitCrabA_Stationary", "Dessicated_HermitCrabA", "HermitCrab_Swimming")]
    got += [BA.own_path("Things/Plant/Grass", "RM_X").split("/")]
    check(got == [["RM_X", n] for n in ("RM_X", "RM_X_Stationary", "Dessicated_RM_X", "RM_X_Swimming")]
          + [["Things", "Plant", "RM_X", "RM_X"]], "a corpse and a second pose never take the living body's path", got)


def main() -> int:
    check_external_repoint()
    check_each_pose_gets_a_path_of_its_own()
    check_repoint_drops_the_borrowed_tint()
    check_repoint_keeps_to_the_graphic()
    check_one_picture_for_a_shared_slot()
    check_ground_tile_is_healed_before_it_is_judged_or_installed()
    check_judged_install()
    check_pruned_picture_is_read_from_the_store()
    for label, msg in (("kept", "x holds abc, an owner-KEPT picture"),
                       ("rejected", "abc was REJECTED by the owner on sheet"),
                       ("redo", "abc is a picture the owner sent back for redo on sheet")):
        calls, log = refused_install(msg)
        check(len(calls) == 1, f"{label}: a refusal ends the install attempt", len(calls))
        check(not any(k.get("owner_said") or k.get("by_card") or k.get("per_ruling") or k.get("ruling_id")
                      for k in calls), f"{label}: no owner authority is passed for him", calls)
        check(log["installed"] == [] and [r["why"] for r in log["refused"]] == [msg],
              f"{label}: the refusal is reported and nothing installed", log)

    env = dict(os.environ, ARTPIPE_STATE_DIR=str(TMP / "queue_b"))
    env.pop("ARTPIPE_STATE")
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                        "import bulk_accept_renders as B; print(B.ART)", str(HERE)],
                       env=env, capture_output=True, text=True, timeout=300)   # hang guard: an import takes ~1 s
    check(r.returncode == 0 and r.stdout.strip() == str(TMP / "queue_b"),
          "the queue is found under ARTPIPE_STATE_DIR", (r.returncode, r.stdout, r.stderr[-300:]))
    print("selftest_bulk_accept_kept: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
