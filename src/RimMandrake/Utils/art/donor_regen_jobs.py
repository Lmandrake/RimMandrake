#!/usr/bin/env python3
"""donor_regen_jobs.py — artpipe regeneration jobs for every art-bearing def of ours that still WEARS borrowed art:
a donor copy, a StandIn/ stand-in, a geometric placeholder, a vanilla/donor texPath, or nothing. Then feeds them to
the artpipe pending queue in capped batches, so the Artist daemon (artpiped.py) drains them in the background.

Owner, 2026-10-18: "Just put in placeholder art for now or donor copies and retire these mods!!! Just get it done."
then "Yes. Simply accept all art as currently rendered to get this done. We will re review at a later time. No more
art blockers."  Stand-ins were installed so the donor mods could retire; every one still owes a render of ours
(no-donor-art ruling 2026-10-05; vanilla counts as donor). Item: DONOR_COATS_REDRAW_SIX_HUNDRED_TO_GO.

    # 1. measure (background, ~5 + ~3 min)
    python3 src/RimMandrake/Utils/art/biome_census.py --no-wookiee --out <dir>
    python3 src/RimMandrake/Utils/art/texture_regen_audit.py --census <dir>/census.json --out <audit.json>
    # 2. build the ordered job list (writes nothing to the queue)
    python3 src/RimMandrake/Utils/art/donor_regen_jobs.py build --audit <audit.json> --census <dir>/census.json \
        --out design/RimMandrake/donor_regen_jobs_2026-10-18.json
    # 3. feed: file the next rows until pending+active reaches --cap (default 40). Safe to re-run any time.
    python3 src/RimMandrake/Utils/art/donor_regen_jobs.py submit --jobs design/RimMandrake/donor_regen_jobs_2026-10-18.json
    # 4. later, install what finished (accept-for-now):  src/RimMandrake/Utils/art/art_accept_finished.py
    # stand-ins the audit cannot see (pollutedTexturePath / leaflessGraphicPath twins, patch-added defs): one row per
    # file of every StandIn/ text `donor_retire_census.py standin` reports UNCOVERED, then `submit` as usual
    python3 src/RimMandrake/Utils/art/donor_regen_jobs.py standin --out <jobs.json>

Targets (a def is a target when the picture it draws today is not ours):
  roster rows of texture_regen_audit (DONOR, PLACEHOLDER, NO_LIVE_DONOR_ONLY, NO_LIVE_ART) whose defName is a def
  of ours; def-view rows of the biome/engine/kit mods (DONOR, PLACEHOLDER, EXTERNAL); SWBestiary/UtinniPatches twin
  rows only when a biome roster casts that def; every def whose XML draws a StandIn/ path.
Never targeted: REGEN, DERIVED, UNPROVEN (owner-sheet picks), a picture that the user kept (listed under `skipped`), src/RimMandrake/FlowWorks, donor defNames cast on a
roster with no def of ours (a port is owed first; listed under `gaps`).
Binding: a file that exists in src/ gets an exact `install_to` (a StandIn/<p> file -> <p>, so the stand-in stays as
past art); a vanilla/donor texPath gets target_def + target_texpath (bulk_accept_renders repoints it to a path of
our own). Dedupe: a target whose def already has a pending/active job, or a done job the installer can still place,
is skipped; job ids are `dregen_<def>[_<file>]_v1` so a re-run never re-files (fill_queue/registry dedupe too).
Order (lower priority claims sooner): creatures of the arid start region (the Utinni lands on RM_Stillsand,
tile 17007), other creatures, plants, terrain, buildings, items, icons.
Never runs image generation itself.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bulk_accept_renders as BA  # noqa: E402

REPO = BA.REPO
ART = BA.ART
CANON = REPO / "design/RimStarWars/canon_references"
ITEM = "DONOR_COATS_REDRAW_SIX_HUNDRED_TO_GO"
SW_ITEM = "TEXREGEN_SWBESTIARY_DECIDE_NO_ROSTER_OWNS_IT"
HOUSE = ("Painterly vanilla-RimWorld house style, matte, no outlines, never cute; one centred subject on a "
         "transparent background, no ground, no props, no baked shadow.")
# The arid region the colony starts in (canonical start tile 17007 is RM_Stillsand, region The Breaks) and the
# desert biomes of ours that share its register. A judgment for ORDERING only, never a tile count.
START = ["RM_Stillsand", "RM_LeaningScrub", "RM_LongShade", "RM_Wastes", "RM_BlueDesert",
         "RM_FloodedCanyon", "RM_Pyrelands"]
KIND_PRIO = {"creature_start": 20, "creature": 30, "plant_start": 40, "plant": 45, "terrain": 55, "building": 65,
             "item": 75, "icon": 85}
BAD = {"DONOR", "PLACEHOLDER", "MISSING"}


def pow2(px: float, lo=128, hi=1024) -> int:
    n = lo
    while n < px and n < hi:
        n *= 2
    return n


def clean(s):
    return re.sub(r"\s+", " ", (s or "").replace("\\n", " ")).strip()


def rel_posix(p, root) -> str:
    """Repo-relative path with forward slashes on every OS: str() of a Windows path has backslashes, so "/Defs/" never
    matched and a native-Windows build saw no defs at all (GPT review 2026-10-19 #18)."""
    return p.relative_to(root).as_posix()


def load_xml_defs():
    """defName -> (element, deftype, repo-rel file); race -> PawnKindDef element. Defs folders only, no FlowWorks."""
    defs, kinds = {}, {}
    for x in (REPO / "src").rglob("*.xml"):
        r = rel_posix(x, REPO)
        if "/Defs/" not in r or BA.excluded(r):
            continue
        try:
            root = ET.parse(x).getroot()
        except (ET.ParseError, OSError):
            continue
        for d in root:
            if not isinstance(d.tag, str):
                continue
            dn = (d.findtext("defName") or "").strip()
            if not dn:
                continue
            defs.setdefault(dn, (d, d.tag, r))
            if d.tag == "PawnKindDef" and (d.findtext("race") or "").strip():
                kinds.setdefault(d.findtext("race").strip(), d)
    return defs, kinds


def kind_of(el, tag, kinds, dn):
    if tag == "TerrainDef":
        return "terrain"
    if tag == "PawnKindDef" or (el is not None and el.find("race") is not None) or dn in kinds:
        return "creature"
    if el is not None and el.find("plant") is not None:
        return "plant"
    if el is not None:
        cat = (el.findtext("category") or "").strip()
        tc = (el.findtext("thingClass") or "")
        if cat == "Building" or "Building" in tc or el.find("building") is not None:
            return "building"
        if el.find("graphicData") is None and el.find("uiIconPath") is not None:
            return "icon"
        if tag not in ("ThingDef",):
            return "icon"
    return "item"


def draw_size(*els) -> float:
    for e in els:
        if e is None:
            continue
        for ds in e.iter("drawSize"):
            m = re.findall(r"[\d.]+", ds.text or "")
            if m:
                return max(float(v) for v in m)
    return 1.0


def canon_slug(dn: str) -> str | None:
    if not dn.startswith("RSW_"):
        return None
    s = dn[4:].lower()
    p = CANON / s / "description.md"
    if p.is_file() and "## Must show" in p.read_text(errors="replace"):
        return s
    return None


# ───────────────────────────────────────────────────────────── the queue view ──

def queue_view(unreadable: list | None = None):
    """target_def -> set of states ('pending','active','done-installable') and every id ever filed.
    A pending/active job that cannot be parsed targets an UNKNOWN def: it is appended to `unreadable` (when given) so
    the caller can refuse, never read as "targets nothing" (that re-filed its def as a duplicate job). A file that
    vanished between listing and reading moved on (daemon claim/finish) and is not an error."""
    by_def = defaultdict(set)
    ids = set()
    for st in ("pending", "active", "done", "failed"):
        d = ART / st
        if not d.is_dir():
            continue
        for f in d.iterdir():
            if not f.name.endswith(".json") or f.name.endswith(".manifest.json"):
                continue
            ids.add(f.stem)
            if st in ("pending", "active"):
                try:
                    j = json.loads(f.read_text())
                except FileNotFoundError:
                    continue
                except (OSError, ValueError) as e:
                    if unreadable is not None:
                        unreadable.append(f"{st}/{f.name}: {e}")
                    continue
                if j.get("target_def"):
                    by_def[j["target_def"]].add(st)
    return by_def, ids


def installable_defs(plan_path: Path | None) -> set:
    """Defs a finished render can already be installed on (a bulk_accept_renders plan's rows)."""
    if not plan_path or not plan_path.is_file():
        return set()
    P = json.loads(plan_path.read_text())
    return {r["dest"] for r in P.get("rows", [])}


# ──────────────────────────────────────────────────────────────── targets ──

def files_for(repo: BA.Repo, tp: str):
    """(mod, texrel-without-.png) files under src Textures that the texPath text `tp` draws: single, facings, or a
    Graphic_Random folder. StandIn/ copies are returned at their StandIn path."""
    out = []
    for k in (tp, tp + "_east", tp + "_south", tp + "_north", tp + "_west"):
        for m in repo.mods_with(k):
            out.append((m, k))
    if not out:
        for k, ms in repo.tex.items():
            if k.startswith(tp + "/") and "/" not in k[len(tp) + 1:] and not k.endswith("_m"):
                for m in ms:
                    out.append((m, k))
    return sorted(set(out))


def textures_of(repo, dn, el, ke):
    """Every texture text def `dn` (and its PawnKindDef) names: (tag, text, largest drawSize of the elements holding it).
    Mask paths and duplicate texts are dropped."""
    out, seen, size = [], set(), {}
    for node in [x for x in (el, ke) if x is not None]:
        for par in node.iter():
            for c in par:
                if isinstance(c.tag, str) and c.tag in BA.TEXTAGS and (c.text or "").strip() and not list(c):
                    t = c.text.strip()
                    if t.endswith("_m") or "maskPath" in c.tag:
                        continue
                    m = re.findall(r"[\d.]+", par.findtext("drawSize") or "")
                    if m:                            # one corpse picture serves every life stage: the adult's size
                        size[t] = max([float(v) for v in m] + [size.get(t) or 0])
                    if t not in seen:
                        seen.add(t)
                        out.append((c.tag, t, par.tag))
    return [(tag, t, size.get(t), ptag) for tag, t, ptag in out]


def living_picture(repo: BA.Repo, dn: str) -> str | None:
    """The side view of the living adult that def `dn` draws, or its one picture; None when it has no file of ours."""
    for t in BA.def_texpaths(repo, dn):                 # its young, corpse and pack pictures are left out there
        files = files_for(repo, t)
        for m, k in sorted(files, key=lambda x: (not x[1].endswith("_east"), x[1])):
            return f"{m}/Textures/{k}.png"
    return None


# Graphic_StackCount draws the first picture of its folder for one item, the last for a full stack, the rest between.
STACK = ("This picture shows a single one.", "This picture shows a small loose pile of three or four of them.",
         "This picture shows a full heap of many of them, in the same look and colours as a single one.")


def corpse_prompt(label: str, ds: float) -> str:
    """The wording that drew the accepted corpses of 2026-10 (dessic_*), with the living animal's picture beside it. The
    first wording ("dried hide, lying on its side", no picture) drew three plump sleeping animals on 2026-10-19."""
    return (f"RimWorld creature corpse sprite, dessicated stage: the long-dead, sun-dried remains of the adult {label}. The "
            f"attached image shows the living animal: keep its exact proportions, limb count, head shape and every horn, "
            f"crest, shell and tail it has, and draw only its dried remains. VIEW: orthographic side view, head toward the "
            f"right (east), the whole carcass slumped on its belly and filling the frame width, centred. SUBJECT: bleached "
            f"bone, dry plate and parchment-tan skin drawn tight over the frame; hollow eye sockets, a caved-in hollow "
            f"flank, empty split shell or ribs standing out one by one as the animal's build has them, a few brittle strips "
            f"of dried hide in faded, dusty tones of the animal's own colours. SCALE: {ds:g} cells wide (a colonist is about "
            f"1 cell); the carcass spans the frame as the living animal would. Matte, dry, weathered, quiet.")


def dest(m, k):
    return f"{m}/Textures/{k.removeprefix('StandIn/')}.png"


def build(audit_p: Path, census_p: Path, plan_p: Path | None, out: Path, sw_only: bool = False,
          exclude_jobs: Path | None = None):
    audit = json.loads(audit_p.read_text())
    census = json.loads(census_p.read_text())
    unreadable = []
    by_def, filed_ids = queue_view(unreadable)
    if unreadable:                       # their defs are unknown: every one could be re-filed as a duplicate
        print("REFUSED: cannot tell which defs these queued jobs target; fix or remove them, then re-run:\n  "
              + "\n  ".join(unreadable[:20]), file=sys.stderr)
        return 2
    repo = BA.Repo()
    cls = BA.Cls()
    defs, kinds = load_xml_defs()
    inst = installable_defs(plan_p)

    roster_biomes = defaultdict(set)              # def -> biomes casting it
    labels = {}
    for bd in census["biome_order"]:
        for r in census["biomes"][bd]["rows"]:
            for dn in (r.get("defNames") or [r["key"]]):
                roster_biomes[dn].add(bd)
                labels.setdefault(dn, r.get("label"))

    targets, gaps = {}, defaultdict(list)       # def -> {why:set, src}
    borrowed = {(r["defName"], z.split(": BORROWED", 1)[0]) for rs in audit["roster"].values() for r in rs
                for z in r.get("placeholder_reasons") or () if ": BORROWED" in z}
    skip_defs = set()
    if exclude_jobs and exclude_jobs.is_file():
        skip_defs = {r["target_def"] for r in json.loads(exclude_jobs.read_text())["rows"]}

    def add(dn, why):
        targets.setdefault(dn, set()).add(why)

    for bd, rows in ([] if sw_only else audit["roster"].items()):
        for r in rows:
            if r["class"] in ("DONOR", "PLACEHOLDER", "NO_LIVE_DONOR_ONLY", "NO_LIVE_ART", "VANILLA_BORROWED"):
                dn = r["defName"]
                if dn not in defs:
                    gaps["roster casts a donor/vanilla def with no def of ours (port owed first)"].append(f"{bd}:{dn}")
                    continue
                add(dn, f"roster {bd}: {r['class']}")
    for key, v in audit["defs"].items():
        twin = v["group"] == "twin"
        if sw_only and "SWBestiary" not in key:
            continue
        for r in v["rows"]:
            lent = r.get("ext_texpaths") and any("essicated" in t for t in r["texPaths"])   # our body, a game animal's corpse
            if r["class"] not in ("DONOR", "PLACEHOLDER", "EXTERNAL") and not lent:
                continue
            dn = r["def"]
            if twin and (dn in roster_biomes) == sw_only:   # sw_only: the no-roster twin defs; else: roster-cast only
                continue
            if dn in skip_defs:
                continue
            if dn not in defs:
                continue
            add(dn, f"{key}: {r['class']}")
    for dn, ents in ([] if sw_only else repo.defs.items()):
        if any(t.startswith("StandIn/") for e in ents for vs in e[2].values() for t in vs):
            add(dn, "draws a StandIn/ copy")

    rows, skipped = [], defaultdict(list)
    for dn in sorted(targets):
        el, tag, xfile = defs.get(dn, (None, "", ""))
        if xfile and BA.excluded(xfile):
            continue
        if by_def.get(dn):
            skipped["a pending/active job already targets it"].append(dn)
            continue
        ke = kinds.get(dn)
        kind = kind_of(el, tag, kinds, dn)
        biomes = sorted(roster_biomes.get(dn, ()))
        start = any(b in START for b in biomes)
        texs = textures_of(repo, dn, el, ke)            # [(tag, text, drawSize or None, parent tag)]
        if not texs:
            skipped["names no texture (inherited or set in C#): UNMEASURED"].append(dn)
            continue
        label = clean((el.findtext("label") if el is not None else None) or labels.get(dn) or dn)
        desc = clean(el.findtext("description") if el is not None else "")
        if not desc and ke is not None:
            desc = clean(ke.findtext("description"))
        ds_def = draw_size(ke, el)
        base = {"rimflow_item_id": SW_ITEM if sw_only else ITEM, "target_def": dn, "channel": "codex", "style_notes": HOUSE,
                "biome_register": BA_REG(biomes), "ask": "new", "why": "; ".join(sorted(targets[dn])),
                "kind": kind, "biomes": biomes}
        any_row = False
        for ttag, t, ds_t, ptag in texs:
            if "flyingAnimationFramePath" in ttag:
                gaps["flight flip-book frames (flight.md; never commissioned blind)"].append(f"{dn}:{t}")
                continue
            files = [(m, k) for m, k in files_for(repo, t)]
            orig = t.removeprefix("StandIn/")
            bad = [(m, k) for m, k in files if t.startswith("StandIn/") or cls.of(f"{m}/Textures/{k}.png") in BAD]
            kept = [(m, k) for m, k in bad if cls.kept(f"{m}/Textures/{k}.png")]
            if kept:                                    # a row draws a whole set: one kept view keeps the set
                skipped["a borrowed or placeholder picture that the user kept (his act)"].append(f"{dn}:{t}")
                if len(kept) == len(bad) or any(re.search(r"_(east|south|north|west)$", k) for _, k in kept):
                    any_row = True
                    continue
                bad = [x for x in bad if x not in kept]
            ext = not files
            if not ext and not bad:
                if (dn, t) in borrowed:             # the files are ours, but they show another subject
                    gaps["draws another subject's picture (give it a folder of its own first)"].append(f"{dn}:{t}")
                    any_row = True
                continue
            if bad and all(dest(m, k) in inst for m, k in bad):
                skipped["a finished render is installable now (run the installer)"].append(f"{dn}:{t}")
                continue
            role = ("desiccated" if "essicated" in t else "juvenile" if BA.JUV.search(t) or re.search(r"(^|_)j$", t)
                    else "swimming" if "Swim" in t else "icon" if ttag in ("uiIconPath", "iconPath")
                    else "alt" if ptag == "li" and kind == "creature" else "body")
            k2 = "icon" if role == "icon" else kind
            ds = ds_t or ds_def
            slug = re.sub(r"[^A-Za-z0-9]", "", orig.rsplit("/", 1)[-1])
            rid = f"dregen_{dn}_{slug}_v1"
            prio = KIND_PRIO.get(k2 + ("_start" if start and k2 in ("creature", "plant") else ""), 80)
            if role in ("juvenile", "swimming"):
                prio += 5
            elif role == "desiccated":
                prio += 8
            elif role == "alt":
                prio += 10
            row0 = dict(base, priority=prio, kind=k2)
            if k2 == "creature":
                alive = living_picture(repo, dn) if role == "desiccated" else None
                canon = None if alive else canon_slug(dn)      # a canon must-show list asks for the living colours
                px = pow2(ds * 128, 256, 1024)
                what = {"juvenile": f"a juvenile {label}, young proportions",
                        "desiccated": f"the desiccated corpse of a {label}: dried, shrunken hide over the skeleton, "
                                      f"lying on its side, muted dusty colours",
                        "swimming": f"the {label} swimming, body low and stretched",
                        "alt": f"the {label} in an alternate natural coat colouring (a colour variant of the same "
                               f"animal, same anatomy)",
                        "body": f"the {label}"}[role]
                scale = (f"In game it is drawn {ds:g} cells wide against a vanilla human's 1 cell; the body fills "
                         f"most of the canvas, whole, never shrunk inside the frame.")
                if alive:
                    prompt = corpse_prompt(label, ds)
                elif canon:
                    prompt = (f"RimWorld creature sprite, side view (east): the Star Wars canon creature {dn}, shown as "
                              f"{what}. Highly realistic painted natural-history illustration in the painterly "
                              f"vanilla-RimWorld house style, matte, no outlines. Follow canon anatomy, colouring and "
                              f"proportions precisely: satisfy every item of the Must show list below. Single creature, "
                              f"centred, transparent background, no ground shadow, no scenery. {scale}")
                else:
                    prompt = (f"RimWorld creature sprite, side view (east), painterly: {what}. {desc} Our own original "
                              f"design, drawn fresh; no recognisable Earth animal. One animal, whole body, centred. {scale}")
                row = dict(row0, prompt=prompt, canvas_w=px, canvas_h=px, drawsize=ds, background="transparent")
                if canon:
                    row["canon"] = canon
                if alive:
                    row["canon_reference"] = [str(REPO / alive)]
                fac = [f for f in ("east", "south", "north") if any(k.endswith("_" + f) for _, k in bad)]
                if ext:
                    fac = ["east", "south", "north"]
                if fac:
                    row["facings"] = fac
                    if not ext:
                        m, k = next((m, k) for m, k in bad if re.search(r"_(east|south|north)$", k))
                        row["install_to"] = dest(m, BA.strip_facing(k) + "_{facing}")
                else:
                    row["facings"] = []
                    row["prompt"] = prompt.replace("side view (east)", "three-quarter view")
                if ext:
                    row["target_texpath"] = orig
                if not ext and not fac:
                    m, k = bad[0]
                    row["install_to"] = dest(m, k)
                rows.append(dict(row, id=rid))
                any_row = True
                continue
            if k2 == "terrain":
                px, bg = 1024, "opaque"
                prompt = (f"A seamless square terrain texture seen straight down from above: {label}. {desc} Even, "
                          f"flat lighting, no single dominant feature.")
                notes = ("Ground texture for a RimWorld floor: fully opaque, tiles seamlessly in both directions, no "
                         "vignette and no edge darkening; mid-value overall so the game's tint and rough edge blend.")
            elif k2 == "plant":
                tree = el is not None and el.find("plant/treeCategory") is not None
                px, bg = (512 if tree or ds >= 1.9 else 256), "transparent"
                prompt = (f"RimWorld {'tree' if tree else 'plant'} sprite, painterly: the {label}. {desc} Our own "
                          f"original design, drawn fresh; not a recognisable Earth plant. One plant, centred, base at "
                          f"bottom centre.")
                notes = HOUSE
            elif k2 == "building":
                px, bg = pow2(ds * 128, 256, 1024), "transparent"
                prompt = (f"RimWorld building sprite, seen from above in the vanilla three-quarter view: the {label}. "
                          f"{desc} Our own original design, drawn fresh. One object, centred, silhouette inside its "
                          f"footprint.")
                notes = HOUSE
            elif k2 == "icon":
                px, bg = 256, "transparent"
                prompt = f"RimWorld UI icon, painterly: the {label}. {desc} One clear symbol, centred, readable small."
                notes = HOUSE
            else:
                px, bg = pow2(ds * 128, 256, 512), "transparent"
                prompt = (f"RimWorld item sprite, painterly: the {label}. {desc} Our own original design, drawn fresh. "
                          f"One subject, centred.")
                notes = HOUSE
            common = dict(row0, canvas_w=px, canvas_h=px, background=bg, style_notes=notes, facings=[])
            if ext:                                 # a thing that turns needs its three views, or it stays borrowed
                turns = k2 == "building" and repo.gclass.get((dn, t)) == "Graphic_Multi"
                rows.append(dict(common, id=rid, prompt=prompt, target_texpath=orig,
                                 facings=["east", "south", "north"] if turns else []))
                any_row = True
                continue
            multi = [(m, k) for m, k in bad if re.search(r"_(east|south|north)$", k)]
            if multi:
                m, k = multi[0]
                fac = [f for f in ("south", "east", "north") if any(kk.endswith("_" + f) for _, kk in bad)]
                rows.append(dict(common, id=rid, prompt=prompt, facings=fac,
                                 install_to=dest(m, BA.strip_facing(k) + "_{facing}")))
                any_row = True
                continue
            many, stack = len(files) > 1, repo.gclass.get((dn, t)) == "Graphic_StackCount"
            for m, k in bad:
                i = files.index((m, k))
                vs = re.sub(r"[^A-Za-z0-9]", "", k.rsplit("/", 1)[-1])
                p = prompt + ("" if not many else " " + STACK[min(i, 2) if len(files) > 2 else 2 * i] if stack else
                              f" Variant {i + 1} of {len(files)}: a clearly different silhouette from the others.")
                rows.append(dict(common, id=f"dregen_{dn}_{vs}_v1", prompt=p, install_to=dest(m, k),
                                 slot=k.removeprefix("StandIn/")))
                any_row = True
        if not any_row:
            skipped["every file it draws is already ours (REGEN/UNPROVEN/DERIVED)"].append(dn)
    seen_dest, uniq = set(), []
    for r in rows:                                   # one shared texture is one job (FeralNerfDessicated)
        d = r.get("install_to") or ("ext:" + r["target_def"] + ":" + r.get("target_texpath", ""))
        if d in seen_dest:
            skipped["shares a destination with another row"].append(r["id"])
            continue
        seen_dest.add(d)
        uniq.append(r)
    rows = uniq
    for r in rows:
        ids = [r["id"]] if not r["facings"] else [f"{r['id']}_{f}" for f in r["facings"]]
        if all(i in filed_ids for i in ids):
            r["_already_filed"] = True
    rows.sort(key=lambda r: (r["priority"], r["id"]))
    out.write_text(json.dumps({"generated": BA.A.now(), "git_head": subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "item": SW_ITEM if sw_only else ITEM, "audit": str(audit_p), "rows": rows, "skipped": skipped, "gaps": gaps}, indent=1))
    kc = Counter((r["kind"], r["priority"]) for r in rows)
    nj = sum(max(1, len(r["facings"])) for r in rows)
    print(f"targets {len(targets)}; rows {len(rows)} ({nj} job files); by kind/prio {sorted(kc.items())}")
    print("skipped: " + ", ".join(f"{k}={len(v)}" for k, v in skipped.items()))
    print("gaps: " + ", ".join(f"{k}={len(v)}" for k, v in gaps.items()))
    return 0


def BA_REG(biomes):
    try:
        import placeholder_jobs as PJ
    except Exception:                                     # noqa: BLE001
        return "the subject keeps its own colours in the biome's natural light; muted, matte, painterly"
    for b in biomes:
        if b in PJ.REGISTER:
            return PJ.REGISTER[b]
    return PJ.DEFAULT_REG


# ──────────────────────────────────────────────────────────────── submit ──

def in_flight() -> int:
    return sum(1 for st in ("pending", "active") for f in (ART / st).iterdir()
               if f.name.endswith(".json") and not f.name.endswith(".manifest.json"))


def submit(jobs_ps, cap: int, dry: bool, journal=None, requeue_pool: bool = True):
    """Feed the job files in order (earlier files claim the room first); one shared cap."""
    try:
        n429 = (journal or recent_429s)()
    except Exception as e:                                # noqa: BLE001
        print(f"backing off: cannot read the artpipe journal ({e})")
        return 0
    if n429:
        print(f"backing off: {n429} 429 lines in the artpipe journal in the last {BACKOFF_MIN} min; filing nothing")
        return 0
    rc = 0
    for jp in jobs_ps:
        if cap - in_flight() <= 0:
            print(f"queue at cap before {jp.name}")
            break
        rc = submit_one(jp, cap, dry) or rc
    if requeue_pool:                       # the journal is read AGAIN: a 429 during the submits stops the retries (#15)
        rc = requeue(ART, cap, REQUEUE_BATCH, dry, journal=journal) or rc
    return rc


def submit_one(jobs_p: Path, cap: int, dry: bool):
    J = json.loads(jobs_p.read_text())
    _, filed = queue_view()
    room = cap - in_flight()
    print(f"in flight {cap - room} / cap {cap}")
    batch = []
    for r in J["rows"]:
        if room <= 0:
            break
        ids = [r["id"]] if not r["facings"] else [f"{r['id']}_{f}" for f in r["facings"]]
        n = sum(i not in filed for i in ids)
        if n == 0:
            continue
        if n > room:                       # every facing counts against the cap, the first row too (#14)
            break
        # Keep the full facing list so fill_queue still derives from an east master already filed.
        batch.append({k: v for k, v in r.items() if not k.startswith("_") and k not in ("kind", "biomes", "why")})
        room -= n
    if not batch:
        print("nothing to file (queue at cap, or every row already filed)")
        return 0
    tmp = ART / "_refs" / f"donor_regen_batch_{BA.A.now().replace(':', '')}.json"
    tmp.parent.mkdir(exist_ok=True)
    tmp.write_text(json.dumps(batch, indent=1))
    cmd = [sys.executable, str(REPO / "src/RimMandrake/Utils/artpipe/fill_queue.py"), "--input", str(tmp), "--skip-existing"]
    if dry:
        cmd.append("--dry-run")
    print(f"filing {len(batch)} rows from {jobs_p.name}: {batch[0]['id']} .. {batch[-1]['id']}  (batch file {tmp})")
    res = subprocess.run(cmd, capture_output=True, text=True)
    print("\n".join((res.stdout + res.stderr).strip().splitlines()[-(40 if dry else 6):]))
    if dry:
        tmp.unlink()
        return res.returncode
    with (ART / "_refs" / (jobs_p.stem + ".submitted.log")).open("a") as fh:
        fh.write(json.dumps({"ts": BA.A.now(), "dry": dry, "rows": [b["id"] for b in batch], "rc": res.returncode,
                             "batch_file": str(tmp)}) + "\n")
    return res.returncode


# ─────────────────────────────────────────────────────────── requeue ──
# Owner 2026-10-19 ("Requeue them gently"): failed dregen_ jobs whose only fault was an HTTP 429 go back to pending/,
# in small batches, below the cap, and never while the daemon journal shows a 429 in the last 30 minutes.

REQUEUE_BATCH = 10
BACKOFF_MIN = 30


UNIT = "rm-artpiped"


def recent_429s(minutes: int = BACKOFF_MIN) -> int:
    """Refusals for rate in the artpipe daemon journal, never a bare "429": a line number 74429 in a warning stopped the
    feeder on 2026-12-25. Raises OSError when the journal cannot be read (caller backs off).
    journalctl exits 0 with no lines for a unit systemd does not know (renamed, never installed), so an empty journal
    counts as "no 429s" only once systemd confirms the unit is loaded; otherwise the search was blind."""
    s = subprocess.run(["systemctl", "--user", "show", "-p", "LoadState", "--value", UNIT],
                       capture_output=True, text=True, timeout=60)
    if s.returncode != 0 or s.stdout.strip() != "loaded":
        raise OSError(f"systemd unit {UNIT} not loaded (rc={s.returncode}, LoadState={s.stdout.strip()!r}): "
                      f"its journal would read empty, not 429-free")
    r = subprocess.run(["journalctl", "--user", "-u", UNIT, "--since", f"{minutes} min ago", "--no-pager"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise OSError(f"journalctl rc={r.returncode}: {r.stderr.strip()[:120]}")
    return sum(1 for ln in r.stdout.splitlines() if _REFUSED.search(ln))


_RATE = re.compile(r"\bstatus:?\s*429\b|\bHTTP(?:/[\d.]+)?\s+429\b|\b429 Too Many Requests\b", re.I)
_REFUSED = re.compile(_RATE.pattern + r"|\bFAIL\s+rate_limited\b", re.I)      # the second is the daemon's own line for the job


def rate_limited(man: dict) -> bool:
    """A failure manifest whose worker hit HTTP 429. Read from the worker's own error fields, never the raw manifest
    text: `elapsed_s` 43.6429... or a request id holding "429" is not a rate limit (#16). The daemon's `status` field
    says only "failed"; the HTTP status the worker saw is in its stderr/stdout tail ("last status: 429 Too Many
    Requests")."""
    if not isinstance(man, dict) or man.get("status") not in (None, "failed"):
        return False
    return any(_RATE.search(str(man.get(k) or "")) for k in ("worker_stderr_tail", "worker_stdout_tail", "note"))


def rate_limited_failed(art: Path) -> list:
    """-> [job dict] for failed dregen_ jobs that failed on a 429 and are not back in pending/ or active/."""
    out = []
    for f in sorted((art / "failed").glob("dregen_*.json")):
        if f.name.endswith(".manifest.json"):
            continue
        man = art / "failed" / (f.stem + ".manifest.json")
        try:
            if not rate_limited(json.loads(man.read_text())):
                continue
            j = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if (art / "pending" / f.name).exists() or (art / "active" / f.name).exists():
            continue
        out.append(j)
    return out


def requeue(art: Path = None, cap: int = 40, batch: int = REQUEUE_BATCH, dry: bool = False, journal=None) -> int:
    art = art or ART
    try:
        n429 = (journal or recent_429s)()
    except Exception as e:                                # noqa: BLE001 — cannot see the journal: do not file
        print(f"backing off: cannot read the artpipe journal ({e})")
        return 0
    if n429:
        print(f"backing off: {n429} 429 lines in the artpipe journal in the last {BACKOFF_MIN} min; filing nothing")
        return 0
    pool = rate_limited_failed(art)
    inflight = sum(1 for st in ("pending", "active") for f in (art / st).iterdir()
                   if f.name.endswith(".json") and not f.name.endswith(".manifest.json"))
    room = min(batch, cap - inflight)
    print(f"rate-limited failed pool {len(pool)}; in flight {inflight} / cap {cap}; this run up to {max(room, 0)}")
    if room <= 0 or not pool:
        return 0
    park = art / "_requeued_manifests"
    n = 0
    for j in pool[:room]:
        if dry:
            print(f"would requeue {j['id']}")
            n += 1
            continue
        park.mkdir(parents=True, exist_ok=True)
        r = requeue_one(art, j["id"], park)
        if r == "ok":
            n += 1
        else:
            print(f"  skipped {j['id']}: {r}")
    print(f"requeued {n}" + (" (dry run)" if dry else ""))
    return 0


_after_publish = None                       # selftest hook: called(pending path) right after the job becomes visible


def requeue_one(art: Path, jid: str, park: Path) -> str:
    """Move failed/<jid>.json back to pending/ without ever losing a manifest or replacing a job (#12, #13):
    1. take the job out of failed/ under a private name (a worker's next failure cannot be mistaken for it);
    2. ARCHIVE its failure manifest (rename to a unique name under _requeued_manifests/) BEFORE the job is visible;
    3. publish with os.link (atomic, never replaces: an existing pending/<jid>.json wins and we put everything back);
    4. drop the private name. A worker may claim, fail and rewrite failed/<jid>.* at any moment after step 3."""
    name = jid + ".json"
    src, man = art / "failed" / name, art / "failed" / (jid + ".manifest.json")
    stage = art / "failed" / f".{jid}.requeue-{os.getpid()}-{time.time_ns()}"
    dst = art / "pending" / name
    if (art / "active" / name).exists():
        return "already active"
    try:
        os.rename(src, stage)
    except FileNotFoundError:
        return "gone from failed/ (another requeuer or the owner moved it)"
    parked = None
    if man.is_file():
        parked = park / f"{jid}.manifest.{time.time_ns()}.json"
        try:
            os.rename(man, parked)
        except OSError as e:               # the job is staged under a hidden name: never strand it there
            _put_back(stage, src, None, man)
            return f"could not archive its manifest ({e}); job restored to failed/"
    try:
        os.link(stage, dst)
    except FileExistsError:
        _put_back(stage, src, parked, man)
        return "pending/ already holds this id (left as it was; job and manifest restored to failed/)"
    except OSError as e:
        _put_back(stage, src, parked, man)
        return f"could not publish ({e}); restored to failed/"
    if _after_publish:
        _after_publish(dst)
    os.unlink(stage)
    return "ok"


def _put_back(stage: Path, src: Path, parked, man: Path):
    for a, b in ((stage, src), (parked, man)):
        if a is None:
            continue
        try:
            os.link(a, b)                   # never over a newer file of the same name
            os.unlink(a)
        except FileExistsError:
            print(f"  left {a} (a newer {b.name} exists)")


TERRAIN_STYLE = ("Ground texture for a RimWorld floor: fully opaque, tiles seamlessly in both directions, no vignette "
                 "and no edge darkening; mid-value overall so the game's tint and rough edge blend.")
GENE_ICON_STYLE = ("Vanilla RimWorld Biotech gene icon: pale monochrome glyph, soft painted shading, matte, centred "
                   "on a transparent background, no outline box, no text.")
STANDIN_ITEM = "STANDINS_RETIRE_AS_OUR_COATS_ARRIVE"


def _def_words(defs: list) -> tuple[str, str]:
    """(label, description) of the first def of ours that has one, read from the XML."""
    D, _ = load_xml_defs()
    for dn in defs:
        if dn in D:
            el = D[dn][0]
            lab = clean(el.findtext("label") or "")
            if lab:
                return lab, clean(el.findtext("description") or "")
    return "", ""


def standin_rows() -> list:
    """Job rows for every StandIn/ text no dregen_ job covers (donor_retire_census.standin): install_to is the
    un-StandIn path in the same mod, so the installer draws ours and points the XML back."""
    sys.path.insert(0, str(REPO / "src/RimMandrake/Utils"))
    import donor_retire_census as DRC
    from PIL import Image
    rows = []
    for r in DRC.standin()["rows"]:
        if r["state"] != "UNCOVERED":
            continue
        t, tags = r["text"], set(r["tags"])
        mods = sorted({f.split("/Defs/")[0].split("/Patches/")[0] for f in r["files"]})
        label, desc = _def_words(r["defs"])
        leaf = t.rsplit("/", 1)[-1]
        name = label or re.sub(r"([a-z])([A-Z])", r"\1 \2", re.sub(r"^(AB|GU|RM)_", "", leaf)).replace("_", " ").lower()
        for mod in mods:
            fs = DRC.standin_files(mod, t)
            facings = [f for _, f in fs if f]
            files = [(k, None) for k, f in fs if not f] + ([(t, "facings")] if facings else [])
            for k, how in files:
                orig = k.removeprefix("StandIn/")
                pics = [f"{orig}_{f}" for f in facings] if how else [orig]
                if all(r.get("pictures", {}).get(q) in ("QUEUED", "RENDERED", "LANDED") for q in pics):
                    continue                    # this picture is covered; only the owed ones of the text get a job
                one = REPO / mod / "Textures" / (k + (f"_{facings[0]}" if how else "") + ".png")
                w, h = Image.open(one).size
                polluted = "pollutedTexturePath" in tags
                if t.startswith("StandIn/Terrain/") or "texturePath" in tags or polluted:
                    kind, bg, style = "terrain", "opaque", TERRAIN_STYLE
                    prompt = (f"A seamless square terrain texture seen straight down from above: {name}"
                              + (", fouled by industrial pollution: the same ground gone sickly, oily and drab, "
                                 "grey-brown scum in the low places" if polluted else "")
                              + f". {desc} Even, flat lighting, no single dominant feature.")
                elif "leaflessGraphicPath" in tags:
                    kind, bg, style = "plant", "transparent", HOUSE
                    prompt = (f"RimWorld plant sprite, painterly: the {name} in its leafless state — bare stems and "
                              f"branches, no foliage, the same plant out of season. {desc} One plant, centred, base at "
                              "bottom centre.")
                elif "/Eyes/" in t:
                    kind, bg, style = "icon", "transparent", HOUSE
                    # HuttEyes_DrawSize.xml: the donor's wide flat oval makes two Hutt eyes read as one
                    # mass at any drawSize; "THE REAL FIX IS ART": a NARROWER, TALLER eye opens the gap
                    prompt = (f"A single stylised eye overlay for a RimWorld pawn head, front view: {name} — a "
                              f"{'vertical slit-pupil feline' if 'Feline' in t else 'reptilian slit-pupil'} iris in a "
                              "NARROW, TALL upright oval (about twice as tall as wide), thin dark outline, the slit "
                              "pupil thin; drawn small and readable, centred, nothing else on the canvas.")
                elif "/Icons/Genes/" in t:
                    kind, bg, style = "icon", "transparent", GENE_ICON_STYLE
                    prompt = (f"RimWorld gene icon in the vanilla Biotech gene-icon style: one flat, readable glyph "
                              f"for the gene '{name}'. {desc} Pale grey-white glyph, soft shading, centred, no text, "
                              "no frame.")
                elif "/Plants/" in t:
                    kind, bg, style = "plant", "transparent", HOUSE
                    prompt = (f"RimWorld plant sprite, painterly: the {name}. {desc} Our own original design, drawn "
                              "fresh; not a recognisable Earth plant. One plant, centred, base at bottom centre.")
                elif "/Projectile" in t:
                    kind, bg, style = "item", "transparent", HOUSE
                    prompt = (f"RimWorld projectile sprite seen from above, painterly: a {name} — a small glowing "
                              "mass-driver slug with a short bright streak, pointing up the canvas, centred.")
                else:
                    kind, bg, style = "item", "transparent", HOUSE
                    prompt = f"RimWorld sprite, painterly: the {name}. {desc} One subject, centred."
                # a Random-folder picture is named by its folder too: AB_JungleTreeLeafless/AB_JungleTreeB must not
                # take the id of the main tree's AB_JungleTree/AB_JungleTreeB job (submit skips a filed id silently)
                slug = re.sub(r"[^A-Za-z0-9]", "", "_".join(orig.split("/")[-2:]) if k != t else orig.rsplit("/", 1)[-1])
                tgt = r["defs"][0] if r["defs"] else re.sub(r"[^A-Za-z0-9_]", "", mod.rsplit("/", 1)[-1])
                row = {"rimflow_item_id": STANDIN_ITEM, "target_def": tgt, "channel": "codex",
                       "style_notes": style, "biome_register": "the subject keeps its own colours in the biome's "
                       "natural light; muted, matte, painterly", "ask": "new",
                       "why": f"{mod.rsplit('/', 1)[-1]}: draws a StandIn/ copy ({','.join(sorted(tags))})",
                       "kind": kind, "biomes": [], "priority": KIND_PRIO.get(kind, 75),
                       "prompt": re.sub(r"\s+", " ", prompt).strip(), "canvas_w": pow2(w), "canvas_h": pow2(h),
                       "background": bg, "facings": facings if how else [],
                       "id": f"dregen_{tgt}_{slug}_v1",
                       "install_to": f"{mod}/Textures/{orig}" + ("_{facing}" if how else "") + ".png"}
                rows.append(row)
    return rows


def build_standin(out: Path) -> int:
    rows = standin_rows()
    ids = Counter(r["id"] for r in rows)
    _, filed = queue_view()
    dup = [i for i, n in ids.items() if n > 1] + sorted(i for i in ids if i in filed)
    if dup:
        print(f"REFUSED: duplicate job ids {dup}", file=sys.stderr)
        return 2
    out.write_text(json.dumps({"generated": BA.A.now(), "item": STANDIN_ITEM, "rows": rows}, indent=1))
    print(f"{len(rows)} stand-in job rows -> {out}")
    for k, n in Counter(r["kind"] for r in rows).most_common():
        print(f"  {k:8} {n}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build")
    b.add_argument("--audit", required=True, type=Path)
    b.add_argument("--census", required=True, type=Path)
    b.add_argument("--plan", type=Path, help="a bulk_accept_renders plan: defs it can install now are skipped")
    b.add_argument("--out", required=True, type=Path)
    b.add_argument("--sw-only", action="store_true", help="only SWBestiary twin defs in NO biome roster "
                   "(owner 2026-10-18: redraw all)")
    b.add_argument("--exclude-jobs", type=Path, help="skip defs already in this job file")
    s = sp.add_parser("submit")
    s.add_argument("--jobs", required=True, type=Path, nargs="+", help="fed in order, one shared cap")
    s.add_argument("--cap", type=int, default=40, help="max job files pending+active after filing")
    s.add_argument("--dry-run", action="store_true")
    q = sp.add_parser("requeue", help="move 429-failed dregen_ jobs back to pending/, <=10 per run")
    q.add_argument("--cap", type=int, default=40)
    q.add_argument("--batch", type=int, default=REQUEUE_BATCH)
    q.add_argument("--dry-run", action="store_true")
    st = sp.add_parser("standin", help="job rows for every UNCOVERED StandIn/ text (donor_retire_census standin)")
    st.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if a.cmd == "standin":
        sys.exit(build_standin(a.out))
    if a.cmd == "requeue":
        sys.exit(requeue(ART, a.cap, a.batch, a.dry_run))
    if a.cmd == "build":
        sys.exit(build(a.audit, a.census, a.plan, a.out, a.sw_only, a.exclude_jobs))
    else:
        sys.exit(submit(a.jobs, a.cap, a.dry_run))


if __name__ == "__main__":
    main()
