#!/usr/bin/env python3
"""selftest_species_parts.py — the parts, signs and icons of the Star Wars species (species_parts.py, species_icons.py): what they
write into the defs, and what they cut from a drawing. No network, no queue, nothing installed."""
from __future__ import annotations

import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import species_heads_own as O  # noqa: E402
import species_icons as I  # noqa: E402
import species_parts as P  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

bad = 0


def check(name: str, ok, detail="") -> None:
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else str(detail)[:400])


def main() -> int:
    defs = {f: f.read_text(encoding="utf-8") for f in sorted(O.REPO.glob("src/RimStarWars/*/Defs/**/*.xml"))}
    real_shown, real_tex = P.shown, O.TEX
    # --- every part installed: no def draws the other author's part, and a second run changes nothing
    P.shown = lambda path: True
    try:
        new = {f: P.wire_text(t) for f, t in defs.items()}
        left = sorted({(f.name, old) for f, t in new.items() for old in P.SWAP if re.search(re.escape(old) + "(?=<)", t)})
        check("wire: no def names a donor part that ours replace", not left, left)
        check("wire: a second run changes nothing", all(P.wire_text(t) == t for t in new.values()))
        for f, t in new.items():
            if t != defs[f]:
                r = ET.fromstring(t.encode())
                twice = [x.tag for x in r.iter() if x.tag in ("texPaths", "texturePaths")
                         and len({li.text for li in x}) != len(list(x)) and any("/Parts/" in (li.text or "") for li in x)]
                check(f"wire: {f.name} is whole XML and names a picture once", not twice, twice)
    finally:
        P.shown = real_shown
    # --- nothing installed: nothing changes, so no def ever points at a missing picture
    P.shown = lambda path: False
    try:
        check("wire: without our pictures no def changes", all(P.wire_text(t) == t for t in defs.values()))
    finally:
        P.shown = real_shown
    # --- every gene that shows a part, a sign, a frame or a lifespan is a gene we ship
    genes = {g.findtext("defName") for t in defs.values() for g in ET.fromstring(t.encode()).iter("GeneDef")}
    named = {*I.SIGN_OF, *I.PART_OF, *(f"RSW_BodySizeGene_{k}" for k in I.FRAMES), *(f"RSW_lifespan_{k}" for k in I.YEARS)}
    check("icons: every gene with a sign is a gene of ours", named <= genes, sorted(named - genes))
    signs = {p.split("_")[1].title() for p in P.SIGNS if p.startswith("sign_")}
    check("icons: every sign that a gene shows is drawn", {*I.SIGN_OF.values(), "Figure", "Hourglass"} <= signs, set(I.SIGN_OF.values()) - signs)
    labels = {g.findtext("defName"): g.findtext("label") for t in defs.values() for g in ET.fromstring(t.encode()).iter("GeneDef")}
    wrong = {k: labels[f"RSW_lifespan_{k}"] for k, y in I.YEARS.items() if str(y) not in labels[f"RSW_lifespan_{k}"]}
    check("icons: the years on a lifespan icon are the years of its label", not wrong, wrong)
    # --- a Gungan bill frame is an edit of the head that the game shows, in the view it is laid over
    for part, (head, n) in P.BILLS.items():
        rr = P.rows(part, 1)
        check(f"{part}: three frames, each edits its own view of the shipped head",
              [r["derive_from"] for r in rr] == [f"sphead_{head}_v{n}_{v}" for v in ("east", "east", "south")] and len({r["id"] for r in rr}) == 3,
              [(r["id"], r["derive_from"]) for r in rr])
    # --- pointing: only at a picture that stands, the old tint goes, the def stays whole, twice is once
    with tempfile.TemporaryDirectory() as td:
        O.TEX = Path(td)
        try:
            check("icons: without our icons no def changes", all(I.point_all(t) == t for t in defs.values()))
            for g, path in (("RSW_Tail_hutt", f"{I.GENE_DIR}/Gene_HuttTail"), ("RSW_statgene_predator", I.SIGN.format("Predator"))):
                f = O.TEX / f"{path}.png"
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b"x")
            out = {f: I.point_all(t) for f, t in defs.items()}
            got = {g.findtext("defName"): (g.findtext("iconPath"), g.find("iconColor") is not None)
                   for t in out.values() for g in ET.fromstring(t.encode()).iter("GeneDef")}
            check("icons: a gene points at our icon and loses the donor's tint", got["RSW_Tail_hutt"] == (f"{I.GENE_DIR}/Gene_HuttTail", False), got["RSW_Tail_hutt"])
            check("icons: a drawn sign is used as it is", got["RSW_statgene_predator"] == (I.SIGN.format("Predator"), False), got["RSW_statgene_predator"])
            check("icons: a second run changes nothing", all(I.point_all(t) == t for t in out.values()))
            gene = "<GeneDef>\n<defName>G</defName>\n<iconPath>{}</iconPath>\n</GeneDef>"
            (O.TEX / "UI/Icons/Genes").mkdir(parents=True, exist_ok=True)
            (O.TEX / "UI/Icons/Genes/AG_Ours.png").write_bytes(b"x")
            check("icons: a redraw of ours at the donor's path is never replaced; the game's own icon is",
                  I.point(gene.format("UI/Icons/Genes/AG_Ours"), "GeneDef", "G", "New") == gene.format("UI/Icons/Genes/AG_Ours")
                  and "New" in I.point(gene.format("UI/Icons/Genes/Gene_Game"), "GeneDef", "G", "New"))
            was = {g.findtext("defName"): g.findtext("iconPath") for t in defs.values() for g in ET.fromstring(t.encode()).iter("GeneDef")}
            changed = {g for g in was if was[g] != got[g][0]}
            check("icons: no other gene changed", changed <= {"RSW_Tail_hutt", "RSW_statgene_predator"} and len(was) == len(got) > 100, changed)
        finally:
            O.TEX = real_tex
    # --- a mask on a magenta mannequin comes off it in its own colours, with nothing pink at its edge
    im = Image.new("RGBA", (200, 200))
    d = ImageDraw.Draw(im)
    d.ellipse((30, 30, 170, 170), fill=(255, 0, 255, 255))
    d.rectangle((70, 90, 130, 150), fill=(150, 120, 80, 255))
    big = im.resize((400, 400), Image.LANCZOS).resize((200, 200), Image.LANCZOS)
    layer, man = P.unmix_colour(big)
    c = layer.getpixel((100, 120))
    check("mask: the paint keeps its colour", all(abs(a - b) <= 12 for a, b in zip(c, (150, 120, 80, 255))), c)
    check("mask: the mannequin is gone from the layer", layer.getpixel((45, 100))[3] == 0, layer.getpixel((45, 100)))
    pink = [p for p in layer.get_flattened_data() if p[3] > 60 and min(p[0], p[2]) > 1.9 * p[1] + 30]
    check("mask: no pink is left at its edge", not pink, pink[:4])
    check("mask: the mannequin is measured where the head is", man.getpixel((45, 100)) > 200 and man.getpixel((100, 120)) < 30)
    # --- the frame icon: a bigger gene is a taller figure on the same ground
    fig = Image.new("RGBA", (100, 200))
    ImageDraw.Draw(fig).rectangle((35, 10, 65, 190), fill=(230, 200, 160, 255))
    tops = []
    for k in ("smaller", "small", "big", "bigger", "biggest"):
        ic = I.frame_icon(fig, I.FRAMES[k])
        bright = ic.point(lambda v: v).convert("L").point(lambda v: 255 if v > 150 else 0).getbbox()
        tops.append(bright[1])
        check(f"frame {k}: it stands on the ground inside the icon", bright[3] == I.SIZE - I.MARGIN and bright[0] >= 0, bright)
    check("frame: each size is taller than the last", tops == sorted(tops, reverse=True) and len(set(tops)) == 5, tops)
    # --- a second round of one view: the build takes the other views from the round before
    with tempfile.TemporaryDirectory() as td, mock.patch.object(P, "data", lambda: Path(td)):
        (Path(td) / "renders").mkdir()
        for n in ("swpart_x_v1_south", "swpart_x_v1_north", "swpart_x_v2_north", "swpart_y_v1"):
            (Path(td) / "renders" / f"{n}.png").write_bytes(b"")
        got = [P.picture(j).stem for j in ("swpart_x_v2_north", "swpart_x_v2_south", "swpart_y_v2", "swpart_x_v1_north", "swpart_x_v2_east")]
        check("picture: the newest round that drew the view", got == ["swpart_x_v2_north", "swpart_x_v1_south", "swpart_y_v1", "swpart_x_v1_north",
                                                                      "swpart_x_v2_east"], got)
    # --- the Hutt tail ends along the body's outline, never in a straight edge laid over the body
    block = Image.new("RGBA", (400, 220), (200, 200, 200, 255))
    for view in ("east", "north"):
        a = P.tail(block, view).getchannel("A").point(lambda v: 255 if v > 128 else 0)
        ends = [a.crop((0, y, 512, y + 1)).getbbox() for y in range(300, 440, 20)] if view == "east" else [a.crop((x, 0, x + 1, 512)).getbbox() for x in (110, 180, 256)]
        got = [b[2] if view == "east" else b[1] for b in ends if b]
        check(f"tail {view}: the root is cut to a curve", len(set(got)) == len(got) >= 3, got)
    # --- a people whose whole body is one picture (RSW_OneBody) has signs made from that picture: this maker must not draw a head over them
    with mock.patch.object(I, "picture", lambda *a: Image.new("RGBA", (512, 512), (200, 200, 200, 255))):
        made = {r[0] for r in I.every()}
    check("icons: the one-body Hutt is left alone, a head people is not", "Hutt" not in made and "Duros" in made, sorted(made))
    with tempfile.TemporaryDirectory() as td:
        O.TEX = Path(td)
        try:
            for path in (f"{I.XENO_DIR}/Xeno_Hutt", f"{I.GENE_DIR}/Gene_HuttHead"):
                f = O.TEX / f"{path}.png"
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b"x")
            check("icons: the defs of the Hutt still point at its signs",
                  any(p.endswith("Xeno_Hutt") for p in I.icon_paths().values())
                  and I.gene_paths().get("RSW_Head_hutt") == f"{I.GENE_DIR}/Gene_HuttHead")
        finally:
            O.TEX = real_tex
    # --- a talking frame lands where the shipped head stands: the move is read back from the two closed pictures
    raw = Image.new("RGBA", (512, 512))
    ImageDraw.Draw(raw).ellipse((100, 120, 400, 440), fill=(180, 180, 180, 255))
    want = (0.6, 90.0, 70.0)
    got = P.shipped_move(raw, P.HH.move(raw, want))
    check("bills: the move of the shipped head is found again", all(abs(g - w) < t for g, w, t in zip(got, want, (0.005, 1.5, 1.5))), got)
    # --- a mark painted on one eye is on the same eye from the front as in the side view, which shows the pawn's right eye
    head = Image.new("RGBA", (512, 512))
    ImageDraw.Draw(head).ellipse((120, 150, 420, 400), fill=(180, 180, 180, 255))
    mark = Image.new("RGBA", (512, 512))
    ImageDraw.Draw(mark).ellipse((340, 200, 380, 240), fill=(200, 0, 0, 255))
    box = P.HH.mirrored(mark, head).getchannel("A").getbbox()
    check("mirror: the mark moves to the other eye, about the middle of the head", box and abs(box[0] - 160) <= 1 and abs(box[2] - 201) <= 1 and box[1] == 200, box)
    check("mirror: the one-eyed Kaleesh mask is mirrored from the front only", P.MIRRORED == {("mask_kaleesh_eye", "south")})
    check("build: a passed round is named only for a part that is drawn", set(P.PASSED_ROUND) <= {p for g in P.GROUPS.values() for p in g} | {"item_keldor_mask"}
          and min(P.PASSED_ROUND.values()) > 1, P.PASSED_ROUND)
    # --- an install names the program that made the picture: art install refuses a --why with no file behind it
    cmd = P.install_command("RimMandrakeSW/Parts/Tail_east.png", Path("/x/Tail_east.png"), "the painted tail")
    check("install: the maker is named as a script", "--reason" in cmd and cmd[cmd.index("--reason") + 1] == f"script:{P.SELF}"
          and (P.SH.REPO / P.SELF).is_file(), cmd)
    with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as clone, mock.patch.object(P.SH, "REPO", Path(clone)):
        made = Path(td) / "RimMandrakeSW/Parts/Tail_east.png"
        made.parent.mkdir(parents=True)
        made.write_bytes(b"picture")
        f = P.staged(made, Path(td))
        check("install: the picture is handed over from inside the clone", f.is_relative_to(clone) and f.read_bytes() == b"picture", f)
    check("install: every part that is built can be installed, and only those", set(P.INSTALLS) == set(P.GROUPS) - {"bills"} | {"keldor"},
          sorted(P.INSTALLS))
    print(f"selftest_species_parts: {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
