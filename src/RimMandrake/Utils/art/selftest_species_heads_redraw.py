#!/usr/bin/env python3
"""Selftest of species_heads_redraw.py (SPECIES_HEADS_REDRAW_GREY_FOR_TINT): the scope read from the defs, the rows
it files, the canon lines a head card answers, the outcome check and the install guard. Offline, no queue, no model.
Exit 0 all pass, 1 a failure."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import species_heads_redraw as D  # noqa: E402

FAILS = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {info}"))
    if not ok:
        FAILS.append(name)


def head_png(p: Path, fill=(200, 200, 200), size=512):
    """A head-shaped oval sized like a vanilla head (the envelope's centre half of the canvas)."""
    from PIL import ImageDraw
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((size * 0.30, size * 0.27, size * 0.70, size * 0.72), fill=fill + (255,))
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p)


def main() -> int:
    # --- scope: read from the defs
    s = D.sets()
    subj = [x["subject"] for x in s]
    check("28 sets", len(s) == 28, len(s))
    check("subjects unique", len(set(subj)) == len(subj))
    check("montrals are an attachment", any(x["subject"] == "RSW_Togruta__Montrals" and x["module"] == "attachment"
                                           for x in s))
    check("every species of the ticket is in scope", {x["species"] for x in s} == set(D.SPECIES))
    check("canon_for finds each species (subject prefix)", all(D.canon_card(x) for x in s), [x["subject"] for x in s
                                                                                          if not D.canon_card(x)])

    # --- rows: no retired outline words; the attachment repaints its donor facing, heads draw fresh
    rows = {x["subject"]: D.row_for(x, 1, None) for x in s}
    words = [k for k, r in rows.items() if any(w in (r["prompt"] + r["style_notes"]).lower()
                                               for w in ("black outline", "keyline"))]
    check("no row asks for an outline (fill_queue refuses one)", not words, words)
    m = rows["RSW_Togruta__Montrals"]
    check("montrals row repaints the donor per facing", "{facing}" in m.get("reference", "") and "canon_reference" not in m)
    check("a head row has no reference (east master, derived facings)",
          all("reference" not in r for k, r in rows.items() if k != "RSW_Togruta__Montrals"))
    check("variant text reaches the prompt", "diamond" in rows["RSW_Togruta__Female1"]["prompt"]
          and "diamond" not in rows["RSW_Togruta__Female0"]["prompt"])
    check("Dathomirian variants differ", rows["RSW_Dathomirian__Male0"]["prompt"] != rows["RSW_Dathomirian__Male1"]["prompt"])
    check("install_to is the shipped texture", rows["RSW_Herglic__Head"]["install_to"].endswith(
        "Heads/Herglic/Herglic_{facing}.png"))

    # --- canon card: the head card does not answer for the montrals layer; the montrals card does
    th = D.canon_card(next(x for x in s if x["subject"] == "RSW_Togruta__Female0"))
    tm = D.canon_card(next(x for x in s if x["subject"] == "RSW_Togruta__Montrals"))
    check("Togruta head card: no montral/lek must-show line (NEGATIVE kept)",
          not [l for l in th["must_show"] if ("montral" in l.lower() or "lek" in l.lower())
               and not l.lower().startswith("negative")], th["must_show"])
    check("Togruta head card: the moved lines are kept as engine limits", any("montrals attachment" in l
                                                                               for l in th["engine_limits"]))
    check("montrals card answers the lekku lines", any("lek" in l.lower() for l in tm["must_show"]))
    check("colour layout is an engine limit on a skin-tinted head",
          not any(l.lower().startswith("colour layout") for l in th["must_show"]))

    # --- the outcome check, on a planted tree
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        tex, runs = td / "Textures", td / "runs"
        prov = td / "prov.json"
        old = (D.TEX, D.RUNS, D.PROVENANCE, D.DELEGATED)
        D.TEX, D.RUNS, D.PROVENANCE, D.DELEGATED = tex, runs, prov, td / "delegated"
        try:
            for x in s:
                for f in D.FACINGS:
                    head_png(tex / f"{x['tex']}_{f}.png")
            donor = tex / f"{s[0]['tex']}_south.png"
            prov.write_text(json.dumps({"rows": [{"sha": D.sha(donor)}]}))
            rows1 = {r["subject"]: r for r in D.check_rows()}
            check("donor bytes -> UNMET", rows1[s[0]["subject"]]["state"] == "UNMET"
                  and "donor" in rows1[s[0]["subject"]]["why"], rows1[s[0]["subject"]])
            # an ACCEPT that judged these exact bytes, and the donor gone
            prov.write_text(json.dumps({"rows": [{"sha": "0" * 64}]}))
            (runs / "r1").mkdir(parents=True)
            recs = [dict(subject=x["subject"], decision="ACCEPT",
                         source_sha256={f: D.sha(tex / f"{x['tex']}_{f}.png") for f in D.FACINGS}) for x in s]
            (runs / "r1" / "decisions.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n")
            rows2 = {r["subject"]: r for r in D.check_rows()}
            check("ours, judged, grey -> MET", rows2[s[0]["subject"]]["state"] == "MET", rows2[s[0]["subject"]])
            # a picture changed after its ACCEPT
            head_png(tex / f"{s[1]['tex']}_east.png", fill=(190, 190, 190))
            rows3 = {r["subject"]: r for r in D.check_rows()}
            check("bytes the ACCEPT did not judge -> UNMET", rows3[s[1]["subject"]]["state"] == "UNMET"
                  and "east" in rows3[s[1]["subject"]]["why"], rows3[s[1]["subject"]])
            # a coloured picture under the skin shader
            x2 = s[2]
            for f in D.FACINGS:
                head_png(tex / f"{x2['tex']}_{f}.png", fill=(220, 120, 40))
            recs.append(dict(subject=x2["subject"], decision="ACCEPT",
                             source_sha256={f: D.sha(tex / f"{x2['tex']}_{f}.png") for f in D.FACINGS}))
            (runs / "r1" / "decisions.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n")
            rows4 = {r["subject"]: r for r in D.check_rows()}
            check("a coloured head -> UNMET (not greyscale)", "greyscale" in rows4[x2["subject"]]["why"],
                  rows4[x2["subject"]])
            # a mask left beside a redrawn head
            (tex / f"{s[0]['tex']}_southm.png").write_bytes(b"x")
            rows5 = {r["subject"]: r for r in D.check_rows()}
            check("a colour mask left beside it -> UNMET", "mask" in rows5[s[0]["subject"]]["why"])
            # a missing facing reads UNMEASURED, never MET
            (tex / f"{s[3]['tex']}_north.png").unlink()
            rows6 = {r["subject"]: r for r in D.check_rows()}
            check("a missing facing -> UNMEASURED", rows6[s[3]["subject"]]["state"] == "UNMEASURED")
        finally:
            D.TEX, D.RUNS, D.PROVENANCE, D.DELEGATED = old

    # --- wire: the def edit on the real defs (text only), and idempotent
    h0, g0 = D.HEADS_XML.read_text(), D.GENES_XML.read_text()
    h1, g1, _n = D.wire_defs(h0, g0)
    tb = __import__("re").search(r'<HeadTypeDef Name="RimMandrake_TogrutaHeadBase".*?</HeadTypeDef>', h1, 16).group(0)
    check("wire: Togruta base loses its skin-shader override", "useSkinShader>false" not in tb and "CutoutComplex" not in tb, tb)
    mg = __import__("re").search(r"<defName>RSW_TogrutaMontrals</defName>.*?</GeneDef>", g1, 16).group(0)
    check("wire: montrals skin-coloured with the skin shader", "<colorType>Skin</colorType>" in mg
          and "<useSkinShader>true</useSkinShader>" in mg and "CutoutComplex" not in mg, mg)
    h2, g2, n2 = D.wire_defs(h1, g1)
    check("wire is idempotent", (h2, g2) == (h1, g1) and all("already" in x for x in n2), n2)
    other = lambda t: __import__("re").sub(r'<HeadTypeDef Name="RimMandrake_(Togruta|Dathomirian)HeadBase".*?</HeadTypeDef>', "", t, flags=16)
    check("wire touches no other head def", other(h1) == other(h0))

    print(f"selftest_species_heads_redraw: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
