#!/usr/bin/env python3
"""Build one evaluation CARD per subject: the panels a reviewer sees, the facts it reads as text, the numeric gates.

A card is a directory:
    card.json        every text fact (subject, template, module, description, departures, notes, sizes, gates,
                     panels, image sha256s) — given to models as TEXT, never only as pixels
    card.md          the same facts as the prompt reads them
    facings.png      south/east/north(/west) side by side on a checkerboard at ONE shared scale, labelled
    south.png …      each facing alone at full resolution;  single.png for plants/items
    scale.png        the true-scale panel (beside a vanilla human) — from scale_panel.py upstream
    living_reference.png  (catch) the living animal's facings;  siblings.png, variants_N.png
    flight_N.png     (flyers) each flight frame alone, at full size; card.md names its facing and frame
    parts_N.png      (cut-out flyers) the parts sheet: per facing, the plate and each wing layer alone
    assembled_N.png  (machines) the in-game capture(s)

Input is a SPEC (JSON) naming files; `pilot_spec()` makes one from the 2026-10-23 pilot bundle
(`Transient/art_eval_pilot_20261023/bundle/items/NN_<def>/`, built by build_pilot_bundle.py).

    python3 cards.py build <spec.json> --out <dir>
    python3 cards.py pilot RM_Huldu:C --out <dir>          # one candidate letter of a pilot subject
    python3 cards.py pilot RM_HulduCatch:C:D --out <dir>   # catch C, living reference = candidate D
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
PILOT = ROOT / "Transient/art_eval_pilot_20261023/bundle"
BRIEFS = ROOT / "infrastructure/state/art_eval/briefs"
FACINGS = ("south", "east", "north", "west")
VISIBLE_ALPHA = 16          # rimworld-sprite-facings: never measure at alpha > 0 (sub-visible export halo)
# composite reference panels: (catch items) the living animal, the owner-kept siblings, (head attachments) the head,
# the creature's canon source pictures (owner, 2026-11-28: canon stands beside every creature picture he judges)
COMPOSITES = ("living_reference", "siblings", "head_reference", "canon_pictures")
# numbered picture sets (<set>_<n>.png); `parts` is a cut-out flyer's parts sheet (flyer_eye_checks.py parts), one per set
PICTURE_SETS = ("assembled", "flight", "variants", "parts")
SPREAD_FLAG = 0.15          # cross-facing height spread that flags F_SIZE_JUMP for a look (sprite-facings audit)
MAXPX = 2000                # both reviewers downscale past ~2000 px on the long side


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pixel_hash(im: Image.Image) -> str:
    return hashlib.sha256(im.convert("RGBA").tobytes()).hexdigest()


def visible_bbox(im: Image.Image):
    if im.mode != "RGBA":
        return None
    a = im.getchannel("A").point(lambda v: 255 if v > VISIBLE_ALPHA else 0)
    return a.getbbox()


def checker(w, h, s=16):
    im = Image.new("RGB", (w, h), (200, 200, 200))
    d = ImageDraw.Draw(im)
    for y in range(0, h, s):
        for x in range(0, w, s):
            if (x // s + y // s) % 2:
                d.rectangle([x, y, x + s - 1, y + s - 1], fill=(236, 236, 236))
    return im


def _font(sz=20):
    for f in ("DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, sz)
        except OSError:
            pass
    return ImageFont.load_default()


def shrink(im: Image.Image, maxpx=MAXPX) -> Image.Image:
    if max(im.size) <= maxpx:
        return im
    k = maxpx / max(im.size)
    return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.BOX)


def strip(images: list, labels: list, tile=512, title="", same_quad=False) -> Image.Image:
    """Images side by side, each scaled by ONE factor (the largest canvas fits the tile), on a checkerboard.
    same_quad: the images are the facings of one graphic, which the game draws on one drawSize quad whatever their
    canvas size, so each canvas fills the tile."""
    ims = [Image.open(p).convert("RGBA") for p in images]
    k = tile / max(max(i.size) for i in ims)
    head = 34 if title else 0
    out = Image.new("RGB", (tile * len(ims), tile + 30 + head), (60, 50, 40))
    d = ImageDraw.Draw(out)
    if title:
        d.text((8, 6), title, fill=(240, 230, 210), font=_font(20))
    for n, (im, lab) in enumerate(zip(ims, labels)):
        f = tile / max(im.size) if same_quad else k
        r = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))), Image.BOX)
        bg = checker(tile, tile)
        bg.paste(r, ((tile - r.width) // 2, tile - r.height), r)
        out.paste(bg, (n * tile, head))
        d.text((n * tile + 8, head + tile + 4), lab, fill=(240, 230, 210), font=_font(18))
    return out


def recolour_alpha_same(facing_files: dict, adult: dict) -> bool:
    """True when every candidate facing has an adult picture of the same size and exactly the same alpha channel (the
    recolour claim, measured: policy.RECOLOUR_OF_KEPT). A missing or unreadable picture reads False."""
    try:
        return bool(facing_files) and all(
            f in adult and Image.open(p).convert("RGBA").getchannel("A").tobytes()
            == Image.open(adult[f]).convert("RGBA").getchannel("A").tobytes()
            and Image.open(p).size == Image.open(adult[f]).size for f, p in facing_files.items())
    except OSError:
        return False


def gates(facing_files: dict) -> dict:
    """Numbers code measures (models are told not to re-estimate them)."""
    g = {"alpha": {}, "visible_height_px": {}, "duplicates": []}
    seen = {}
    # facings of one graphic fill one quad in game: heights are read as if every canvas were the largest one
    ref = max((max(Image.open(p).size) for p in facing_files.values()), default=0)
    for f, p in facing_files.items():
        im = Image.open(p)
        g["alpha"][f] = im.mode == "RGBA" and im.getchannel("A").getextrema()[0] < 255
        bb = visible_bbox(im.convert("RGBA"))
        g["visible_height_px"][f] = round((bb[3] - bb[1]) * ref / max(im.size)) if bb else 0
        h = pixel_hash(im)
        if h in seen:
            g["duplicates"].append([seen[h], f])
        seen[h] = f
    hs = [v for k, v in g["visible_height_px"].items() if k in FACINGS and v]
    if len(hs) >= 2:
        g["height_spread"] = round(max(hs) / min(hs) - 1, 3)
        g["height_spread_flag"] = g["height_spread"] > SPREAD_FLAG
    return g


CANON_REFS = ROOT / "design/RimStarWars/canon_references"


def canon_for(subject: str) -> dict | None:
    """The canon entry's Must show / Engine limits for a Star Wars (RSW_) subject, read from
    design/RimStarWars/canon_references/<slug>/description.md, or None. A spec without `canon` used to reach the
    reviewers with no canon at all (race 2026-10-23: RSW_Gualaar A passed though its entry's NEGATIVE line is
    "not a slim llama or antelope, not two thin backward horns")."""
    if not subject.startswith("RSW_"):
        return None
    base = subject[4:]
    for slug in dict.fromkeys([base.lower(), base.split("_")[0].lower()]):
        f = CANON_REFS / slug / "description.md"
        if not f.is_file():
            continue
        sec, out = None, {"must_show": [], "engine_limits": [], "source": str(f.relative_to(ROOT))}
        for line in f.read_text().splitlines():
            if line.startswith("## "):
                h = line[3:].strip().lower()
                sec = "must_show" if h.startswith("must show") else "engine_limits" if h.startswith("engine limit") else None
            elif sec and line.lstrip().startswith("- "):
                out[sec].append(line.lstrip()[2:].replace("[ ]", "").replace("[x]", "").strip())
        return out if out["must_show"] else None
    return None


def source_files(spec: dict) -> dict:
    """{panel name: the file the pipeline judged} exactly as build_card names them (facings, single, scale, numbered sets)."""
    imgs = spec.get("images", {})
    out = {f: imgs[f] for f in FACINGS if imgs.get(f)}
    for one in ("single", "scale"):
        if imgs.get(one):
            out[one] = imgs[one]
    for many in PICTURE_SETS:
        for n, p in enumerate(imgs.get(many) or [], 1):
            out[f"{many}_{n}"] = p
    if imgs.get("wall_context"):
        out["wall_context"] = imgs["wall_context"]
    for comp in COMPOSITES:
        for lab, p in _comp_items(imgs.get(comp)):
            out[f"{comp}_{lab}"] = p
    return out


def _comp_items(v) -> list:
    """[(label, file)] of a composite panel's input: a dict {label: file} or a list of files (labelled by stem)."""
    if not v:
        return []
    if isinstance(v, dict):
        return list(v.items())
    return [(Path(x).stem, x) for x in v]


def build_card(spec: dict, out: Path) -> dict:
    """Write the card directory for `spec` into `out` and return card.json's content."""
    if not spec.get("canon") and canon_for(spec.get("subject", "").split("__")[0]):
        spec = dict(spec, canon=canon_for(spec["subject"].split("__")[0]))
    spec = apply_brief(dict(spec))      # a spec saved with an older brief's departures never reaches a reviewer
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    imgs = spec.get("images", {})
    panels, shas, src_shas = {}, {}, {}

    def put(name, src):
        src_shas[name] = sha256_file(src)              # the artstore/art-ledger sha of the judged picture
        im = shrink(Image.open(src))
        dst = out / f"{name}.png"
        im.save(dst)
        panels[name] = dst.name
        shas[dst.name] = sha256_file(dst)
        return dst

    facing_src = {f: imgs[f] for f in FACINGS if imgs.get(f)}
    for f, p in facing_src.items():
        put(f, p)
    if imgs.get("single"):
        put("single", imgs["single"])
    if imgs.get("scale"):
        put("scale", imgs["scale"])
    for many in PICTURE_SETS:
        for n, p in enumerate(imgs.get(many) or [], 1):
            put(f"{many}_{n}", p)
        if imgs.get(many):
            panels[many] = [k for k in panels if k.startswith(many + "_")]
    if imgs.get("wall_context"):
        put("wall_context", imgs["wall_context"])
    for comp in COMPOSITES:
        v = imgs.get(comp)
        if v:
            labs, files = [a for a, _ in _comp_items(v)], [b for _, b in _comp_items(v)]
            for lab, f in zip(labs, files):
                src_shas[f"{comp}_{lab}"] = sha256_file(f)
            im = strip(files, labs, tile=384, title=f"{comp.replace('_', ' ').upper()} — reference, not a candidate")
            im.save(out / f"{comp}.png")
            panels[comp] = f"{comp}.png"
            shas[f"{comp}.png"] = sha256_file(out / f"{comp}.png")
    if facing_src:
        im = strip([out / f"{f}.png" for f in facing_src], list(facing_src),
                   title=f"{spec['subject']} candidate {spec.get('candidate', '')} — one shared scale", same_quad=True)
        im.save(out / "facings.png")
        panels["facings"] = "facings.png"
        shas["facings.png"] = sha256_file(out / "facings.png")
    g = gates({f: out / f"{f}.png" for f in facing_src} or ({"single": out / "single.png"} if "single" in panels else {}))
    if spec.get("recolour_of"):          # a recolour of the kept adult: is every view's alpha the adult's own?
        g["recolour_alpha_same"] = recolour_alpha_same(facing_src, spec["recolour_of"])
    if spec.get("template") == "head":   # the head gate reads the SOURCE pictures (the panels are shrunk)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import head_truth as HT
        g["head_truth"] = HT.truth(spec)
    card = {k: v for k, v in spec.items() if k != "images"}
    # source canvas per facing (the shrunk panels hide it); policy.canvas_mismatch reads it, card.md does not show it
    card["canvas_px"] = {f: list(Image.open(p).size) for f, p in facing_src.items()}
    card.update({"panels": panels, "image_sha256": shas, "source_sha256": src_shas, "gates": g,
                 "card_sha": hashlib.sha256(json.dumps([card.get("description"), shas], sort_keys=True).encode()).hexdigest()[:16]})
    (out / "card.json").write_text(json.dumps(card, indent=1))
    (out / "card.md").write_text(card_md(card))
    return card


def card_md(card: dict) -> str:
    L = [f"# {card['subject']} — {card.get('label', '')}", "",
         f"- template: {card['template']} · module: {card.get('module')} · candidate: {card.get('candidate', '-')}",
         f"- tier: {card.get('tier', '-')} · invented: {'yes' if card.get('invented') else 'no'}"
         + (f" · body plan: {card['body_plan']}" if card.get("body_plan") else ""),
         f"- provenance: {card.get('provenance', '-')}"]
    if card.get("size"):
        s = card["size"]
        L.append(f"- size: {json.dumps({k: s[k] for k in s if k != 'source'})}")
    L += ["", "## Intended description (the def text)", "", (card.get("description") or "(none)").strip()]
    if card.get("departures") and card.get("template") == "creature":   # plants use only earth_body_named
        L += ["", "## Required departures from the nearest Earth animal (each must be visible)", ""]
        L += [f"{n}. {d}" for n, d in enumerate(card["departures"], 1)]
    kept = [f for f in card.get("kept_facings") or [] if f in FACINGS and (card.get("panels") or {}).get(f)]
    if kept:
        L += ["", "## Kept facings (the owner's installed pictures; this candidate does not redraw them)", "",
              f"- {', '.join(kept)}", "",
              "In each finding, `where` names every facing that shows the fault, a kept facing included."]
    if card.get("recolour_of") and (card.get("gates") or {}).get("recolour_alpha_same") is True:
        L += ["", "## A recolour of the kept adult (measured: every view has the adult's own alpha)", "",
              "Each view is the owner-kept adult's own picture (`siblings.png`), recoloured by program: silhouette, "
              "pose, anatomy, scale and linework are the adult's unchanged; only the colouring is new.",
              "On each finding, add `\"inherited\": true` only when the kept adult's views show the same fault in the "
              "same place. A fault of the colouring itself (a colour, a contrast, a lost glow, a speckle or a broken "
              "line the recolour made) is never inherited: leave the field out."]
    if card.get("invented") and card.get("template") == "creature" and "earth_body_named" in card:
        L += ["", f"- earth_body_named: {'yes — the description itself names its Earth body' if card['earth_body_named'] else 'no — it must not read as its nearest Earth animal'}"]
    if card.get("canon"):
        L += ["", "## Canon — Must show (yes/no each)", ""] + [f"- {x}" for x in card["canon"].get("must_show", [])]
        if card["canon"].get("engine_limits"):
            L += ["", "Engine limits (never a reason): " + "; ".join(card["canon"]["engine_limits"])]
    if card.get("panels", {}).get("canon_pictures"):
        L += ["", "## Canon pictures", "",
              "`canon_pictures.png` shows the creature's canon source pictures (design/RimStarWars/canon_references/). "
              "They are the design target, not a candidate. Compare each candidate with them and with the owner's kept "
              "pictures (`siblings.png`, when present). A candidate that invents a design that neither shows fails."]
    if card.get("owner_notes"):
        L += ["", "## Owner notes on this subject (verbatim, each is a requirement)", ""]
        L += [f"- {n}" for n in card["owner_notes"]]
    if card.get("ports"):
        L += ["", "## Code-defined ports (each must have a drawn connector there; no other drawn connectors)", ""]
        L += [f"- {p}" for p in card["ports"]]
    if card.get("depends_on"):
        L += ["", f"This is a catch item of `{card['depends_on']}`; `living_reference.png` shows that living animal."]
    if card.get("panels", {}).get("flight"):
        labels = card.get("flight_labels") or []
        L += ["", "## Flight frames (look at each one alone, at full size)", ""]
        L += [f"- {card['panels'].get(name, name)} = {labels[i] if i < len(labels) else 'unlabelled'}"
              for i, name in enumerate(card["panels"]["flight"])]
    if card.get("panels", {}).get("parts"):
        L += ["", "## Parts sheet (cut-out flip-book)", "",
              "`parts_N.png`: one row per facing. The first column is the plate: the body that stays on screen in every "
              "frame. Each further column is one wing layer alone, as the cut-out moves it. The plate must be a wingless "
              "body with its own natural outline, never a folded wing and never a straight sliced side. Each wing layer "
              "holds wing and nothing else, never belly or flank."]
    g = card.get("gates", {})
    L += ["", "## Measured by code (do not re-estimate)", "",
          f"- visible-alpha height per facing (px): {g.get('visible_height_px')}"]
    if "height_spread" in g:
        L.append(f"- cross-facing height spread: {g['height_spread']:.0%}"
                 + (" — FLAGGED (> 15 %): judge whether it is real or a pose" if g.get("height_spread_flag") else " (within 15 %)"))
    if g.get("duplicates"):
        L.append(f"- byte-identical pictures: {g['duplicates']}")
    L.append(f"- real alpha present: {g.get('alpha')}")
    if card.get("template") == "apparel":
        L.append(f"- tinted: {'yes — the game multiplies this picture by the material colour; it is grey by design' if card.get('tinted') else 'no — drawn in its own colours'}")
    if card.get("template") == "head":
        L.append(f"- skin_tint: {'yes — the game multiplies this picture by the skin colour' if card.get('skin_tint', True) else 'no — drawn untinted'}")
        ht = g.get("head_truth") or {}
        L.append(f"- head gate (envelope + greyscale): {ht.get('verdict', 'UNMEASURED')}"
                 + (f"; could not read {ht['unread']}" if ht.get("unread") else ""))
        if ht.get("measured", {}).get("chroma"):
            L.append(f"- chroma (mean, p95) per facing: {ht['measured']['chroma']}")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ pilot adapter
def _pilot_dir(defname: str) -> Path:
    hits = [p for p in (PILOT / "items").iterdir() if p.name.split("_", 1)[1] == defname]
    if len(hits) != 1:
        raise SystemExit(f"pilot bundle has {len(hits)} items named {defname}")
    return hits[0]


REGRESSION_IMAGES = ROOT / "infrastructure/state/art_eval/regression_images"


def load_spec(path) -> dict:
    """A spec file. A relative picture path in it is relative to the repo root, so a committed picture is found from
    every clone and every working directory."""
    spec = json.loads(Path(path).read_text())

    def rooted(v):                  # a string, or each string of a list or a dict (`flight`, `parts`)
        if isinstance(v, str):
            return str(ROOT / v)
        if isinstance(v, list):
            return [rooted(x) for x in v]
        if isinstance(v, dict):
            return {k: rooted(x) for k, x in v.items()}
        return v
    spec["images"] = {k: rooted(v) for k, v in spec.get("images", {}).items()}
    return spec


MODULE_OF_CLASS = {"fauna/walker": "walker", "fauna/walker_pack": "pack", "fauna/swimmer": "swimmer",
                   "fauna/amphibious": "amphibious", "fauna/flyer": "flyer", "item/catch": "catch",
                   "flora/ground_cover": "ground_cover", "flora/bush": "bush", "flora/tree": "tree",
                   "flora/special": "special"}


def pilot_spec(ref: str) -> dict:
    """'DEF:LETTER[:LIVING_LETTER]' -> spec. The owner's verdicts (answer_key.json) are never read here."""
    parts = ref.split(":")
    defname, letter = parts[0], parts[1]
    living = parts[2] if len(parts) > 2 else None
    d = _pilot_dir(defname)
    c = json.loads((d / "card.json").read_text())
    cand = next(x for x in c["candidates"] if x["letter"] == letter)
    module = MODULE_OF_CLASS[c["class"]]
    template = "plant" if c["class"].startswith("flora/") else "creature"
    imgs = {f: str(d / v["file"]) for f, v in cand["files"].items()}
    imgs["scale"] = str(d / cand["true_scale_panel"])
    # the bundle's pictures are untracked (Transient): a regression row reads its committed copy, in every clone
    for panel in imgs:
        kept = REGRESSION_IMAGES / f"{defname}_{letter}" / f"{panel}.png"
        if kept.is_file():
            imgs[panel] = str(kept)
    spec = {"subject": defname, "label": c.get("label"), "template": template, "module": module,
            "candidate": letter, "provenance": cand.get("provenance_label_shown_to_owner"),
            "description": c.get("description"), "tier": c.get("tier"),
            "invented": "our own design" in (c.get("tier") or "") and not c.get("canon"),
            "canon": c.get("canon"), "size": c.get("size"), "source": f"pilot bundle {d.relative_to(ROOT)}"}
    if module == "catch":
        spec["depends_on"] = defname[:-5] if defname.endswith("Catch") else None
        if living:
            lc = next(x for x in c["candidates"] if x["letter"] == living)
            imgs["living_reference"] = {f: str(d / v["file"]) for f, v in lc["files"].items()}
    spec["images"] = imgs
    apply_brief(spec)
    return spec


# ------------------------------------------------------------------ departures briefs (departures_brief.md)
# A departure the description does not state is a false REGEN (ARTEVAL_DEPARTURES_TUNE_ALMOST_EVERYTHING: the v2
# brief gave RM_Flamefang "charred ash-grey cracked scales … half-buried in ash", none of it in its description).
# Since v3 every departure carries the description words that state it, and code keeps only those whose quote is
# really in the description; a brief from an older prompt contributes NO departures until it is rewritten.
BRIEF_TAG = "departures_brief@v3"


def _norm(s: str) -> str:
    s = (s or "").lower()
    for a, b in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"),
                 ("\u2014", "-"), ("\u2026", "...")):
        s = s.replace(a, b)
    return " ".join(s.split()).strip(" .,;:'\"")


def ground_departures(departures, description: str) -> tuple[list, list]:
    """(kept, dropped): kept = the departure dicts whose `quote` occurs in `description` (case, whitespace and
    typographic quotes/dashes ignored); dropped = the rest, each with a `why`."""
    desc, kept, dropped = _norm(description), [], []
    for d in departures or []:
        q = _norm(d.get("quote")) if isinstance(d, dict) else ""
        if not isinstance(d, dict) or not (d.get("feature") or "").strip():
            dropped.append({"departure": d, "why": "not a {feature, quote} object"})
        elif not q:
            dropped.append({**d, "why": "no quote"})
        elif q not in desc:
            dropped.append({**d, "why": "quote not in the description"})
        else:
            kept.append({"feature": d["feature"].strip(), "quote": d["quote"].strip()})
    return kept, dropped


def brief_current(b: dict) -> bool:
    return ((b or {}).get("prompt_version") or {}).get("tag") == BRIEF_TAG


def apply_brief(spec: dict) -> dict:
    """Copy the subject's brief onto the spec: departures (feature strings, re-grounded against THIS spec's
    description, so a description edited since the brief drops what it no longer states), earth_body_named,
    body_plan. A brief from an older prompt sets `departures_stale` and no departures."""
    from shadow import row_id  # one subject identity for the sheet and its facing-audit card
    bf = BRIEFS / f"{row_id(spec)}.json"
    if not bf.is_file():
        return spec
    b = json.loads(bf.read_text())
    spec.pop("departures_stale", None)
    spec["earth_body_named"] = bool(b.get("earth_body_named"))
    if b.get("body_plan"):
        spec["body_plan"] = b["body_plan"]
    if brief_current(b):
        kept, _ = ground_departures(b.get("departures"), spec.get("description") or "")
        spec["departures"] = [d["feature"] for d in kept]
    else:
        spec["departures"] = []
        spec["departures_stale"] = (b.get("prompt_version") or {}).get("tag") or "UNVERSIONED"
    return spec


def brief_prompt(spec: dict, prompt_path: Path) -> str:
    return prompt_path.read_text() + "\n\n# Subject\n\n" + json.dumps(
        {"defName": spec["subject"], "label": spec.get("label"), "description": spec.get("description")}, indent=1)


def finish_brief(b: dict, spec: dict, meta: dict, prompt_version: dict, at: str) -> dict:
    """Ground a parsed model reply against the description and stamp it; the dropped departures are kept on the
    record (`dropped`) so a prompt that keeps inventing shows up in the briefs, not only in false REGENs."""
    kept, dropped = ground_departures(b.get("departures"), spec.get("description") or "")
    b.update({"departures": kept, "dropped": dropped, "by": meta.get("models_reported"),
              "prompt_version": prompt_version, "at": at, "source": "description only (no image)"})
    return b


def audit_briefs(subjects: list, descriptions: dict) -> list:
    """One problem line per subject whose brief is missing, stale, or holds a departure its description does not
    state. Empty = every brief is current and grounded."""
    bad = []
    for s in subjects:
        bf = BRIEFS / f"{s}.json"
        if s not in descriptions:
            bad.append(f"{s}: no ThingDef description found"); continue
        if not bf.is_file():
            bad.append(f"{s}: no brief"); continue
        b = json.loads(bf.read_text())
        if not brief_current(b):
            bad.append(f"{s}: brief is {(b.get('prompt_version') or {}).get('tag')}, not {BRIEF_TAG}"); continue
        kept, dropped = ground_departures(b.get("departures"), descriptions[s])
        if dropped:
            bad.append(f"{s}: {len(dropped)} departure(s) not stated by the description: "
                       + "; ".join(str(d.get("quote") or d.get("departure")) for d in dropped))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("spec"); b.add_argument("--out", required=True)
    p = sub.add_parser("pilot"); p.add_argument("ref"); p.add_argument("--out", required=True)
    au = sub.add_parser("audit-briefs", help="exit 1 unless every listed subject's brief is current and grounded")
    au.add_argument("--subjects-from", required=True, help="file: one defName per line")
    a = ap.parse_args(argv)
    if a.cmd == "audit-briefs":
        import fauna_spec  # noqa: E402  (imports this module; lazy to avoid the cycle)
        subjects = [l.strip() for l in Path(a.subjects_from).read_text().splitlines() if l.strip()]
        things, _ = fauna_spec.index_defs()
        desc = {n: " ".join((d.findtext("description") or "").split()) for n, (_, d) in things.items()}
        bad = audit_briefs(subjects, desc)
        print("\n".join(bad) if bad else f"audit-briefs: {len(subjects)} subjects, every brief {BRIEF_TAG} and grounded")
        return 1 if bad else 0
    spec = load_spec(a.spec) if a.cmd == "build" else pilot_spec(a.ref)
    card = build_card(spec, Path(a.out))
    print(f"card {card['subject']} -> {a.out} panels={sorted(card['panels'])} gates={card['gates'].get('height_spread')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
