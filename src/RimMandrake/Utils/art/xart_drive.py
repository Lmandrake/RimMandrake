#!/usr/bin/env python3
"""Judge, install and wire the commissioned extra looks and the owed creature facings.

Two items share this driver: EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN (each row of
design/RimMandrake/extra_art_commission/commission.csv: female -> femaleGraphicData, variant -> alternateGraphics,
young -> the baby and juvenile lifeStages' bodyGraphicData) and CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO (a creature on
one picture gets east, north and south, wired Graphic_Multi).

    xart_drive.py looks [--all]                 each look: COMPLETE (every facing rendered) | RECOLOURED | PART | HELD | DEFERRED | INSTALLED | WIRED
    xart_drive.py spec <subject>...|--complete  art_eval specs for complete looks / drawn facing sets -> <data>/specs/
    xart_drive.py judge <run-id> <subject>...   art_eval runner.py run --record over those specs (resumable by run id)
    xart_drive.py install <run-id> [subject...] art.py install of every facing of each ACCEPTed subject of that run
    xart_drive.py wire [subject...] [--dry-run] write the def edits of every installed, unwired subject
    xart_drive.py faces-file [--dry-run]        file the owed facings' north/south (east) jobs with fill_queue
    xart_drive.py refile [--from-run RUN...] [--failed] [--dry-run]
                                                the next version of each look the judge sent back (REGEN in RUN: every
                                                facing, the judge's fix appended) and of each failed facing rescue
                                                could not save (that facing alone); canvas = the reference's own
    xart_drive.py recolour [subject...] [--dry-run] [--again]
                                                a variant made by program: the adult's kept east/south/north recoloured
                                                with the colouring of the variant's drawn east (xart_recolour.py); the
                                                look then reads RECOLOURED and spec/judge/install use those pictures
    xart_drive.py rescue [--dry-run]            a failed look facing whose render is an exact multiple of the reference
                                                canvas or overflows its footprint by a few percent: conform it to the
                                                reference (canvas, then the reference's subject box) and re-run
                                                validate_sprite; a pass is a candidate like a done render

Subjects: `<race>__<look>` for a look (RM_Aurrok__young, RSW_Kybuck__female_pack) and `<kind>__faces` for a facing set.
A slot is never wired before every facing of it is installed under src/ (the item's rule: no magenta). Held mods
(src/RimMandrake/rimflow/mod_owner_hold.json) are left out. Judging is the art_eval pipeline (skill
rimworld-art-evaluation); its delegated verdict file is cited in each install (`--why "delegated: art <file>"`).
State lives in the artpipe queue, the art ledger, the runner's decision logs and the defs; this driver keeps none.
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from rmpaths import rm_path  # noqa: E402

COMMISSION = REPO / "design/RimMandrake/extra_art_commission/commission.csv"
ROUTES = REPO / "design/RimMandrake/extra_art_commission/deferred.json"   # deferred looks; looks made by recolour
OWED = REPO / "src/RimMandrake/Utils/facing_art_owed.json"
ART_EVAL = REPO / "src/RimMandrake/Utils/art_eval"
DELEGATED = REPO / "infrastructure/state/delegated"
FACES_ITEM = "CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO"
LOOKS_ITEM = "EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN"
VARIANT_CHANCE = "0.35"   # about a third of a herd in the variant's colours: breaks up a herd, the base look stays the norm


def data() -> Path:
    d = rm_path("xart")
    d.mkdir(parents=True, exist_ok=True)
    return d


def artpipe() -> Path:
    sys.path.insert(0, str(HERE.parent / "artpipe"))
    import state_dir
    return Path(state_dir.require())


def held() -> set:
    rf = str(REPO / "src/RimMandrake/rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import mod_owner_hold as MOH
    return {m for m, h in MOH.load().items() if not h.get("control")}


# ---------------------------------------------------------------------------------------------------------- looks
def commission_rows() -> list[dict]:
    return list(csv.DictReader(COMMISSION.open()))


def routes() -> dict:
    """{"deferred": {subject: {why, since, by}}, "recolour": [subject]} (deferred.json; absent reads empty).
    A deferred look is not wired: the game draws the kind's own art for it (a young look: the adult's art at the young
    stage's drawSize). A `recolour` subject of another slot than variant is made like a variant (xart_recolour)."""
    j = json.loads(ROUTES.read_text()) if ROUTES.is_file() else {}
    return {"deferred": j.get("deferred") or {}, "recolour": list(j.get("recolour") or [])}


def by_recolour(row: dict) -> bool:
    return row["slot"] == "variant" or subject_of(row) in routes()["recolour"]


def subject_of(row: dict) -> str:
    return f"{row['race']}__{row['slot']}"


def look_jobs(row: dict, q: Path | None = None) -> list[tuple[str, str]]:
    """[(facing or '', job id)] of one commission row: per facing the newest version the queue holds (a refiled facing
    is `..._v2_<facing>`; `refile`), else the commissioned v1."""
    fac = [f for f in row["facings"].split(";") if f] or [""]
    base = row["job_id"][:-len("_v1")] if row["job_id"].endswith("_v1") else row["job_id"]
    out = []
    for f in fac:
        ids = [f"{base}_v{n}" + (f"_{f}" if f else "") for n in range(1, 10)]
        have = [i for i in ids if q is not None and job_state(q, i) != "none"]
        out.append((f, have[-1] if have else ids[0]))
    return out


def rescued_dir() -> Path:
    d = data() / "rescued"
    d.mkdir(exist_ok=True)
    return d


def recoloured_images(subj: str) -> dict | None:
    """facing -> png of the colour variant `recolour` made for this look by program, or None when none was made."""
    d = data() / "recoloured" / subj
    imgs = {f: d / f"{f}.png" for f in ("east", "south", "north")}
    return {f: str(p) for f, p in imgs.items()} if all(p.is_file() for p in imgs.values()) else None


def write_recoloured(subj: str, views: dict, meta: dict) -> Path:
    from PIL import Image
    d = data() / "recoloured" / subj
    d.mkdir(parents=True, exist_ok=True)
    for f, a in views.items():
        Image.fromarray(a).save(d / f"{f}.png")
    (d / "made.json").write_text(json.dumps(meta, indent=1))
    return d


def derived_file(jid: str) -> Path:
    """The candidate of an owed facing that `faces-derive` made without a draw (a mirror of an accepted facing, or a
    queue render taken as it was drawn); its sidecar `<jid>.json` says how."""
    return data() / "faces" / "derived" / f"{jid}.png"


def face_state(q: Path | None, jid: str) -> str:
    """job_state, with a derived candidate counted as done."""
    if derived_file(jid).is_file():
        return "done"
    return job_state(q, jid) if q is not None else "none"


def job_state(q: Path, jid: str) -> str:
    for d in ("done", "failed", "active", "pending"):
        if (q / d / f"{jid}.json").is_file():
            return d
    return "none"


def render_file(q: Path, jid: str, shas: dict | None = None) -> Path | None:
    """The render of a job to judge: a failed render that `rescue` fitted to its reference; else a done job's _artsrc PNG;
    else the art store's copy (the daemon prunes _artsrc after 14 days; the art ledger's artpipe backfill keeps every
    render by its job id)."""
    r = rescued_dir() / f"{jid}.png"       # a failed render fitted to its reference: never the raw that failed
    if r.is_file():
        return r
    d = derived_file(jid)                   # an owed facing made without a draw (faces-derive)
    if d.is_file():
        return d
    p = q / "_artsrc" / jid / f"{jid}.png"
    if p.is_file() and job_state(q, jid) == "done":
        return p
    shas = job_shas() if shas is None else shas
    if jid in shas:
        import artledger as L
        sp = L.store_path(shas[jid])
        return sp if sp.is_file() else None
    return None


_SHAS: dict | None = None


def job_shas() -> dict:
    global _SHAS
    if _SHAS is None:
        import artledger as L
        _SHAS = {}
        for ev in L.read_events():
            j = ev.get("job") or (ev.get("extra") or {}).get("job")
            if j and ev.get("sha") and j not in _SHAS:
                _SHAS[j] = ev["sha"]
    return _SHAS


def tex_file(mod: str, tex: str, facing: str) -> Path:
    return REPO / "src" / mod / "Textures" / (f"{tex}_{facing}.png" if facing else f"{tex}.png")


def wired(tex: str) -> bool:
    return subprocess.run(["grep", "-rqF", f"<texPath>{tex}</texPath>", str(REPO / "src"), "--include=*.xml"],
                          timeout=120).returncode == 0   # hang guard: a grep of src/ takes about a second


def look_status(row: dict, q: Path, hold: set) -> str:
    mod = row["install_mod"]
    if mod.split("/")[1] in hold:
        return "HELD"
    jobs = look_jobs(row, q)
    if all(tex_file(mod, row["tex_path"], f).is_file() for f, _ in jobs):
        return "WIRED" if wired(row["tex_path"]) else "INSTALLED"
    if subject_of(row) in routes()["deferred"]:
        return "DEFERRED"       # deferred.json: not wired; the game draws the kind's own art for this look
    if by_recolour(row) and recoloured_images(subject_of(row)):
        return "RECOLOURED"     # made by program from the adult's kept views (xart_recolour.py): judgeable as it stands
    st = [job_state(q, j) if job_state(q, j) != "failed" or not (rescued_dir() / f"{j}.png").is_file() else "done"
          for _, j in jobs]
    if all(s == "done" for s in st):
        return "COMPLETE"
    return "PART:" + ",".join(sorted(set(st)))


def cmd_looks(a) -> int:
    q, hold = artpipe(), held()
    import collections
    c = collections.Counter()
    for r in commission_rows():
        s = look_status(r, q, hold)
        c[(r["look"], s.split(":")[0])] += 1
        if a.all or s.startswith(("COMPLETE", "RECOLOURED", "INSTALLED")):
            print(f"{subject_of(r):40s} {r['look']:8s} {s}")
    for k, v in sorted(c.items()):
        print("#", v, *k)
    return 0


# ---------------------------------------------------------------------------------------------------------- specs
def base_spec(race: str) -> dict:
    # The base card contains absolute source paths into the clone that built it.
    clone_key = hashlib.sha256(str(REPO.resolve()).encode()).hexdigest()[:16]
    bd = data() / "base" / clone_key
    bd.mkdir(parents=True, exist_ok=True)
    p = bd / f"{race}.spec.json"
    if not p.is_file():
        r = subprocess.run([sys.executable, "fauna_spec.py", "build", race, "--out", str(bd)], cwd=ART_EVAL,
                           capture_output=True, text=True, timeout=600)   # hang guard: one build takes ~20 s
        if not p.is_file():
            hits = list(bd.glob(f"**/{race}.spec.json"))
            if not hits:
                raise SystemExit(f"{race}: fauna_spec made no spec: {(r.stdout + r.stderr)[-400:]}")
            p = hits[0]
    return json.loads(p.read_text())


def kind_index() -> dict:
    """defName -> (file, element) of every PawnKindDef under src/."""
    import xml.etree.ElementTree as ET
    out = {}
    for p in glob.glob(str(REPO / "src/**/Defs/**/*.xml"), recursive=True):
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        for d in root:
            if d.tag == "PawnKindDef" and d.findtext("defName"):
                out[d.findtext("defName")] = (Path(p), d)
    return out


def stage_draw(kind_el, stage: int) -> float | None:
    ls = kind_el.find("lifeStages")
    if ls is None or len(ls) <= stage:
        return None
    g = ls[stage].find("bodyGraphicData")
    ds = g.findtext("drawSize") if g is not None else None
    if not ds:
        return None
    return float(ds.strip("() ").split(",")[0])


NOTES = {
    "variant": ("This is the COLOUR VARIANT of the {label}: a second look drawn by the game for some of the herd, to "
                "break up a herd of identical animals. It must read as the same species as the adult in the siblings "
                "panel: same anatomy, pose, size and silhouette on the canvas, painted in a distinct colouring. Judge it "
                "as that variant, not against the adult's colours."),
    "female": ("This is the FEMALE look of the {label} (canon says the sexes look different). It must read as the same "
               "species as the male in the siblings panel, with the female's own features."),
    "female_pack": ("This is the FEMALE look of the {label} carrying its pack gear. It must read as the same species as the "
                    "male in the siblings panel, with the female's own features and the pack."),
    "young": ("This is the YOUNG look of the {label}: the baby and juvenile stages draw it, smaller in game than the adult "
              "in the siblings panel. A young animal's proportions are expected: larger head for its body, shorter legs, "
              "softer features, horns or crests small or budding. It must read as the same species as the adult."),
}


YOUNG_RECOLOUR_NOTE = ("This is the YOUNG look of the {label}. Canon says its young differ from the adult by colouring only "
                       "(read the canon lines); the game draws the young stages smaller than the adult. Judge whether "
                       "the colouring reads as the canon young of the same species.")
RECOLOUR_NOTE = ("This look was made by program: the adult's own kept east, south and north views, recoloured with one "
                 "colouring (read from a drawn picture of the look, or a darker or paler morph of the adult). Anatomy, "
                 "silhouette, scale and linework are the adult's by construction, and every view carries the same "
                 "colouring. Judge whether it reads as the look named above, of the same species.")


def recolour_siblings(meta: dict) -> list[str]:
    """The siblings panel of a recolour: the adult views it was made from (made.json `adult`), south, east, north. The
    judge then compares the recolour with the very pictures it copies (a Juv kind is not judged against its adult)."""
    ad = meta.get("adult") or {}
    return [str(REPO / ad[f]) for f in ("south", "east", "north") if ad.get(f)]


def adult_files(spec: dict) -> list[str]:
    return [spec["images"][f] for f in ("south", "east", "north", "single") if spec.get("images", {}).get(f)]


def look_spec(row: dict, q: Path, kinds: dict, out: Path) -> Path:
    sys.path.insert(0, str(ART_EVAL))
    sys.path.insert(0, str(HERE))
    import scale_panel as SP
    sp = base_spec(row["race"])
    subj = subject_of(row)
    imgs = {}
    made = recoloured_images(subj) if by_recolour(row) else None
    if made:            # the adult's own views, recoloured: one form and one scale by construction, nothing to fit
        imgs.update(made)
    for f, j in ([] if made else look_jobs(row, q)):
        p = render_file(q, j)
        if p is None:
            raise SystemExit(f"{subj}: render of {j} not found (artpipe _artsrc, rescued or art store)")
        imgs[f or "single"] = str(p)
    if not made and {"east", "south", "north"} <= set(imgs):
        # derived views drift in scale from their east (F_SIZE_JUMP): fit them by the facing lint's own size rule, as the
        # facing-audit batch does (shrinks an oversize view only; a view the lint calls regenerate goes to the judge raw)
        import facing_view_fit as FV
        try:
            fitted, _rep = FV.fit_new_views(dict(imgs), ["south", "north"], out / "fitted" / subj, kind=row["race"])
            imgs.update({f: fitted[f] for f in ("south", "north")})
        except Exception as e:                       # noqa: BLE001 — an unmeasurable set is judged as drawn
            print(subj, "facing fit UNMEASURED:", e)
    sib = recolour_siblings(json.loads((Path(made["east"]).parent / "made.json").read_text())) if made else adult_files(sp)
    k = kinds.get(row["kind"])
    ds = None
    if k is not None:
        ds = stage_draw(k[1], 1) if row["slot"] == "young" else None   # the juvenile's size: the larger young stage
    size = dict(sp.get("size") or {})
    if ds:
        size["drawSize"] = [ds, ds]
    pan = out / "panels"
    pan.mkdir(parents=True, exist_ok=True)
    key = imgs.get("east") or imgs.get("single") or next(iter(imgs.values()))
    cp = pan / f"{subj}_scale.png"
    SP.render_panel(Path(key).read_bytes(), {"kind": "animal", "drawSize": tuple(size.get("drawSize") or (1.0, 1.0))},
                    cp, pan / f"{subj}_scale_full.png")
    imgs["scale"] = str(cp)
    if sib:
        imgs["siblings"] = sib
    ver = max(int(re.search(r"_v(\d+)", j).group(1)) for _, j in look_jobs(row, q))
    made_by = ""
    if made:
        meta = json.loads((Path(made["east"]).parent / "made.json").read_text())
        made_by = (f"; made by program (src/RimMandrake/Utils/art/xart_recolour.py): the adult's kept east, south and "
                   f"north recoloured ({meta.get('colouring', 'map')}) with the colouring of {meta.get('east_job')}"
                   f" (overlap {meta.get('overlap', 0):.2f})")
    sp.update(subject=subj, candidate=f"rc{ver}" if made else f"r{ver}", images=imgs, size=size, owner_kept=False, kept_install=[],
              artpipe_job=look_jobs(row, q)[0][1].rsplit("_", 1)[0] if row["facings"] else row["job_id"],
              target_texpath=row["tex_path"], previous_prompt=None,
              provenance=(f"extra-art commission ({LOOKS_ITEM}; commission.csv row {row['race']} {row['slot']}): "
                          f"{row['evidence']}; artpipe jobs {', '.join(j for _, j in look_jobs(row, q))}{made_by}"))
    sp.setdefault("owner_notes", [])
    sp["owner_notes"] = list(sp["owner_notes"]) + [NOTES[row["slot"]].format(label=sp.get("label") or row["label"])]
    if made:
        if row["slot"] == "young":   # a young routed to the recolour: canon says its young differ by colour only
            sp["owner_notes"][-1] = YOUNG_RECOLOUR_NOTE.format(label=sp.get("label") or row["label"])
        sp["owner_notes"].append(RECOLOUR_NOTE)
        # the adult's kept views it was made from: the card measures their alpha against the recolour's, and a fault
        # the reviewer marks inherited from them is polish (art_eval policy RECOLOUR_OF_KEPT; Conductor 2026-12-05)
        sp["recolour_of"] = {f: str(REPO / rel) for f, rel in (meta.get("adult") or {}).items()}
    sp.pop("images_flight_note", None)
    for k in ("flight_labels", "flight_frames_unmeasured"):     # stills only: a look has no flight frames of its own
        sp.pop(k, None)
    if sp.get("module") == "flyer":
        sp["module"] = "walker"
        sp["owner_notes"].append("The kind flies, but this look is judged from its standing stills only: flight frames "
                                 "are drawn per kind, not per look.")
    p = out / f"{subj}.spec.json"
    p.write_text(json.dumps(sp, indent=1))
    return p


def cmd_spec(a) -> int:
    q, hold = artpipe(), held()
    out = data() / "specs"
    out.mkdir(exist_ok=True)
    kinds = kind_index()
    rows = {subject_of(r): r for r in commission_rows()}
    want = ([s for s, r in rows.items() if look_status(r, q, hold) in ("COMPLETE", "RECOLOURED")] if a.complete
            else a.subjects)
    bad = 0
    for s in want:
        if s.endswith("__faces"):
            try:
                print(s, faces_spec(s[:-len("__faces")], q, out))
            except SystemExit as e:
                print(s, "NOT READY:", e); bad += 1
            continue
        try:
            print(s, look_spec(rows[s], q, kinds, out))
        except SystemExit as e:
            print(s, "NO SPEC:", e); bad += 1
    return 1 if bad else 0


def cmd_recolour(a) -> int:
    """Make each open commissioned variant by program (xart_recolour.py) from the adult's kept views and the colouring
    of the variant's drawn east. A refusal (NOALIGN, TOOCLOSE, no east render, no adult views) leaves the look as drawn."""
    import xart_recolour as XR
    q, hold = artpipe(), held()
    rows = {subject_of(r): r for r in commission_rows()}
    done = refused = 0
    for subj, r in sorted(rows.items()):
        if not by_recolour(r) or not r["facings"] or (a.subjects and subj not in a.subjects):
            continue
        st = look_status(r, q, hold)
        if st in ("HELD", "INSTALLED", "WIRED", "DEFERRED") or (st == "RECOLOURED" and not a.again):
            continue
        east = render_file(q, dict(look_jobs(r, q)).get("east", ""))
        stem = REPO / r["reference"]
        stem = stem.with_name(stem.name[:-len("_east.png")]) if stem.name.endswith("_east.png") else None
        adult = {f: Path(f"{stem}_{f}.png") for f in XR.FACINGS} if stem else {}
        if east is None or not adult or not all(p.is_file() for p in adult.values()):
            print(f"{subj:40s} NOT MADE: {'no east render' if east is None else 'no adult east/south/north'}")
            refused += 1
            continue
        try:
            views, info = XR.recolour_any(adult, east)
        except XR.Refused as e:
            print(f"{subj:40s} {type(e).__name__.upper()}: {e}")
            refused += 1
            continue
        ov = info["overlap"] or 0.0
        meta = {"overlap": round(ov, 3), "delta_e": round(XR.delta_e(XR.load(adult["east"]), views["east"]), 2),
                "colouring": info["method"], "colouring_why": info["why"],
                "east_job": dict(look_jobs(r, q)).get("east"), "east_sha256": _sha(east),
                "adult": {f: str(p.relative_to(REPO)) for f, p in adult.items()},
                "adult_sha256": {f: _sha(p) for f, p in adult.items()}, "method": "xart_recolour.py " + info["method"]}
        if not a.dry_run:
            write_recoloured(subj, views, meta)
        print(f"{subj:40s} MADE {info['method']} overlap {ov:.2f} delta_e {meta['delta_e']:.1f} {info['why']}")
        done += 1
    print(f"# made {done}, not made {refused}{' (dry run)' if a.dry_run else ''}")
    return 0


# ---------------------------------------------------------------------------------------------------------- judge
def cmd_judge(a) -> int:
    specs = [str(data() / "specs" / f"{s}.spec.json") for s in a.subjects]
    miss = [s for s in specs if not Path(s).is_file()]
    if miss:
        print("no spec:", miss)
        return 2
    # hang guard: one subject takes 1-3 min (Opus, then GPT); a batch of a few subjects is far under the 3 h guard
    r = subprocess.run([sys.executable, "runner.py", "run", "--spec", *specs, "--run-id", a.run_id, "--record"],
                       cwd=ART_EVAL, timeout=3 * 3600)
    return r.returncode


def decisions(run_id: str) -> dict:
    """subject -> last decision record of a run."""
    p = REPO / "infrastructure/state/art_eval/runs" / run_id / "decisions.jsonl"
    out = {}
    if p.is_file():
        for line in p.read_text().splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            out[d.get("subject")] = d
    return out


def verdict_file(subj: str, candidate: str | None = None) -> str | None:
    """The newest delegated verdict file the runner wrote for this subject (and candidate, when named)."""
    pat = f"{subj}__{candidate}.json" if candidate else f"{subj}__*.json"
    hits = sorted(glob.glob(str(DELEGATED / "*" / pat)))
    return str(Path(hits[-1]).relative_to(REPO)) if hits else None


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------------------------------------------------- install
def install_png(mod: str, rel: str, png: Path, why: str, dry: bool, reason: str | None = None) -> tuple[int, str]:
    stage = REPO / "Transient" / "xart_stage" / Path(rel).name
    stage.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(png, stage)
    cmd = [sys.executable, "src/RimMandrake/Utils/art/art.py", "install", mod, rel, "--file", str(stage), "--why", why]
    if reason:          # a mechanical copy names its writer (art_guard: script:<repo path>), never a free --why alone
        cmd += ["--reason", reason]
    if dry:
        cmd.append("--dry-run")
    r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=600)  # hang guard: an install is ~5 s
    stage.unlink(missing_ok=True)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1][:200] if (r.stdout + r.stderr).strip() else ""


def pack_sources(row: dict, rows: dict) -> dict:
    """{facing: adult Pack PNG} a young or female look must also carry as `<look texPath>Pack_<facing>`: the game draws a
    pack animal's load from the CURRENT stage's body (or female) texPath + "Pack" (PawnRenderNode_AnimalPack), so a
    young or female look on a pack animal with no Pack texture shows a missing texture under a load. Vanilla's young pack
    animals draw the adult's pack at their own drawSize; the same bytes give that parity. A commissioned female pack
    set (female_pack row) is the female's own and wins."""
    if row["slot"] not in ("young", "female") or f"{row['race']}__female_pack" in rows:
        return {}
    ref = REPO / row["reference"]
    stem = ref.name.rsplit("_", 1)[0] if ref.name.rsplit("_", 1)[-1][:-4] in ("east", "south", "north") else ref.stem
    out = {}
    for f in ("east", "south", "north"):
        p = ref.parent / f"{stem}Pack_{f}.png"
        if p.is_file():
            out[f] = p
    return out


def cmd_install(a) -> int:
    dec = decisions(a.run_id)
    specs = data() / "specs"
    rows = {subject_of(r): r for r in commission_rows()}
    bad = 0
    for subj, d in sorted(dec.items()):
        if a.subjects and subj not in a.subjects:
            continue
        if d.get("decision") != "ACCEPT":
            print(subj, "not ACCEPT:", d.get("decision"))
            continue
        vf = verdict_file(subj, d.get("candidate"))
        if not vf:
            print(subj, "ACCEPT but no delegated verdict file; not installed")
            bad += 1
            continue
        sp = json.loads((specs / f"{subj}.spec.json").read_text())
        if subj.endswith("__faces"):
            mod, tex = sp["install_mod"], sp["target_texpath"]
            files = {f: sp["images"][f] for f in ("east", "south", "north") if f in sp["images"]}
            files = {f: p for f, p in files.items() if f not in sp.get("installed_facings", [])}
        else:
            r = rows[subj]
            mod, tex = r["install_mod"], r["tex_path"]
            files = {f: sp["images"][f or "single"] for f, _ in look_jobs(r)}
        judged = d.get("source_sha256") or {}
        moved = [f or "single" for f, p in files.items() if judged.get(f or "single") != _sha(p)]
        if moved:       # the spec was rebuilt (a later version) since this ACCEPT: never install what was not judged
            print(subj, "NOT INSTALLED: the spec's pictures are not the ones this ACCEPT judged", moved)
            bad += 1
            continue
        for f, p in files.items():
            rel = f"{tex}_{f}.png" if f else f"{tex}.png"
            rc, line = install_png(mod, rel, Path(p), f"delegated: art {vf}", a.dry_run)
            print(subj, f or "single", "rc", rc, line)
            bad += rc != 0
        if not subj.endswith("__faces"):
            for f, p in pack_sources(rows[subj], rows).items():
                rc, line = install_png(mod, f"{tex}Pack_{f}.png", p, f"mechanical: the adult pack drawn on the {rows[subj]['slot']} "
                                       f"look of a pack animal (vanilla parity; xart_drive.pack_sources)", a.dry_run,
                                       reason="script:src/RimMandrake/Utils/art/xart_drive.py")
                print(subj, "pack", f, "rc", rc, line)
                bad += rc != 0
    return 1 if bad else 0


# ---------------------------------------------------------------------------------------------------------- wire
def _block(text: str, kind: str) -> tuple[int, int]:
    """(start, end) of the <PawnKindDef> element whose defName is `kind`, as text offsets. A race ThingDef often shares
    the defName, so only PawnKindDef elements are searched."""
    for m in re.finditer(r"<PawnKindDef\b", text):
        e = text.find("</PawnKindDef>", m.end())
        if e < 0:
            break
        if re.search(r"<defName>\s*%s\s*</defName>" % re.escape(kind), text[m.start():e]):
            return m.start(), e
    raise ValueError(f"{kind}: no PawnKindDef of that defName")


def _stages(block: str) -> list[tuple[int, int]]:
    """Offsets (inside block) of each top-level <li>...</li> of <lifeStages>."""
    m = re.search(r"<lifeStages>", block)
    end = block.find("</lifeStages>")
    if not m or end < 0:
        raise ValueError("no <lifeStages>")
    out, i, depth, start = [], m.end(), 0, None
    for t in re.finditer(r"<(/?)li\b[^>]*?(/?)>", block[m.end():end]):
        pos = m.end() + t.start()
        if t.group(2):
            continue
        if not t.group(1):
            if depth == 0:
                start = pos
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                out.append((start, m.end() + t.end()))
    return out


def _indent_of(text: str, pos: int) -> str:
    ls = text.rfind("\n", 0, pos) + 1
    return re.match(r"[ \t]*", text[ls:]).group(0)


def wire_variant(text: str, kind: str, tex: str) -> str:
    s, e = _block(text, kind)
    blk = text[s:e]
    if "<alternateGraphics>" in blk:
        if f"<texPath>{tex}</texPath>" in blk:
            return text
        i = blk.find("</alternateGraphics>")
        ind = _indent_of(blk, i)
        new = blk[:i] + f"  <li><texPath>{tex}</texPath></li>\n{ind}" + blk[i:]
    else:
        ind = _indent_of(text, s) + "  "
        tail = blk.rstrip()
        add = (f"\n{ind}<!-- {LOOKS_ITEM}: the commissioned colour variant (commission.csv) -->"
               f"\n{ind}<alternateGraphicChance>{VARIANT_CHANCE}</alternateGraphicChance>"
               f"\n{ind}<alternateGraphics>\n{ind}  <li><texPath>{tex}</texPath></li>\n{ind}</alternateGraphics>\n"
               + _indent_of(text, s))
        new = tail + add
    return text[:s] + new + text[e:]


def wire_young(text: str, kind: str, tex: str) -> str:
    s, e = _block(text, kind)
    blk = text[s:e]
    st = _stages(blk)
    if len(st) < 3:
        raise ValueError(f"{kind}: {len(st)} life stages; young wiring needs baby, juvenile, adult")
    for a, b in reversed(st[:-1]):        # baby and juvenile; the adult stays
        li = blk[a:b]
        g = re.search(r"<bodyGraphicData>.*?</bodyGraphicData>", li, re.S)
        if not g:
            raise ValueError(f"{kind}: a young stage has no bodyGraphicData")
        # a comment on the replaced line spoke of the adult art: the young look gets its own
        body = re.sub(r"<texPath>[^<]*</texPath>(?:[ \t]*<!--.*?-->)?",
                      f"<texPath>{tex}</texPath>   <!-- {LOOKS_ITEM}: the commissioned young look -->",
                      g.group(0), count=1)
        li = li[:g.start()] + body + li[g.end():]
        # a female adult picture on a young stage would hide the young look for every female
        li = re.sub(r"\s*<femaleGraphicData>.*?</femaleGraphicData>", "", li, flags=re.S)
        blk = blk[:a] + li + blk[b:]
    return text[:s] + blk + text[e:]


def wire_female(text: str, kind: str, tex: str) -> str:
    s, e = _block(text, kind)
    blk = text[s:e]
    a, b = _stages(blk)[-1]
    li = blk[a:b]
    if "<femaleGraphicData>" in li:
        li = re.sub(r"(<femaleGraphicData>.*?<texPath>)[^<]*(</texPath>)", r"\g<1>%s\g<2>" % tex, li, count=1, flags=re.S)
    else:
        g = re.search(r"<bodyGraphicData>.*?</bodyGraphicData>", li, re.S)
        if not g:
            raise ValueError(f"{kind}: the adult stage has no bodyGraphicData")
        fem = g.group(0).replace("bodyGraphicData>", "femaleGraphicData>")
        fem = re.sub(r"<texPath>[^<]*</texPath>", f"<texPath>{tex}</texPath>", fem, count=1)
        li = li[:g.end()] + "\n" + _indent_of(li, g.start()) + fem + li[g.end():]
    blk = blk[:a] + li + blk[b:]
    return text[:s] + blk + text[e:]


def wire_multi(text: str, kind: str, tex: str) -> str:
    """Every bodyGraphicData of the kind that draws `tex` as Graphic_Single becomes Graphic_Multi."""
    s, e = _block(text, kind)
    blk = text[s:e]

    def fix(m):
        g = m.group(0)
        if f"<texPath>{tex}</texPath>" not in g:
            return g
        return g.replace("Graphic_Single", "Graphic_Multi")
    blk = re.sub(r"<bodyGraphicData>.*?</bodyGraphicData>", fix, blk, flags=re.S)
    return text[:s] + blk + text[e:]


def cmd_wire(a) -> int:
    kinds = kind_index()
    rows = {subject_of(r): r for r in commission_rows()}
    hold = held()
    q = artpipe()
    todo = []
    for subj, r in rows.items():
        if a.subjects and subj not in a.subjects:
            continue
        if look_status(r, q, hold) == "INSTALLED":
            todo.append((subj, r))
    # female_pack rides on the female's texPath (the game reads <texPath>Pack): it is installed, never wired itself
    bad = 0
    for subj, r in todo:
        if r["slot"] == "female_pack":
            continue
        if r["slot"] == "female" and f"{r['race']}__female_pack" in rows:
            pk = rows[f"{r['race']}__female_pack"]
            if look_status(pk, q, hold) not in ("INSTALLED", "WIRED"):
                print(subj, "waits for its female pack set"); continue
        lack = [f for f in pack_sources(r, rows) if not tex_file(r["install_mod"], r["tex_path"] + "Pack", f).is_file()]
        if lack:
            print(subj, "NOT WIRED: a pack animal; its Pack facings are not installed", lack); bad += 1; continue
        f, _ = kinds[r["kind"]]
        text = f.read_text()
        fn = {"variant": wire_variant, "young": wire_young, "female": wire_female}[r["slot"]]
        try:
            new = fn(text, r["kind"], r["tex_path"])
        except ValueError as e:
            print(subj, "NOT WIRED:", e); bad += 1; continue
        if r["slot"] == "variant" and not r["facings"] and r["kind"] in FACE_KINDS:
            # the kind is about to turn (Graphic_Multi): a one-picture variant would then load as missing facings
            print(subj, "waits: its kind's facings are owed, and a one-picture variant cannot follow it"); continue
        if r["slot"] == "variant" and not r["facings"]:
            body = re.search(r"<graphicClass>(\w+)</graphicClass>", text[slice(*_block(text, r["kind"]))])
            if body and body.group(1) != "Graphic_Single":
                print(subj, "NOT WIRED: a one-picture variant on a", body.group(1), "body"); bad += 1; continue
        print(subj, "->", f.relative_to(REPO), "(dry run)" if a.dry_run else "")
        if not a.dry_run:
            f.write_text(new)
    return 1 if bad else 0


# ---------------------------------------------------------------------------------------------------------- faces
FACE_KINDS = {   # kind -> (the one picture's view, the facings to draw); a west-facing picture's mirror is the east
    "RM_Fessu": ("east", ["south", "north"]),
    "RM_Krellik": ("east", ["south", "north"]),
    "RM_Oovanam": ("east", ["south", "north"]), "RM_Oovu": ("east", ["south", "north"]),
    "RM_Zhiil": ("east", ["south", "north"]),
    "RSW_Moornak": ("west", ["south", "north"]), "RSW_Onnik": ("west", ["south", "north"]),
    "RSW_SandStalker": ("west", ["south", "north"]), "RM_Tarruq": ("south", ["east"]),
}
# Not here, on purpose: RM_Oddu and RM_Tarnn draw no facings (owner, 2026-12-05: "No facings", "Facings here make no
# sense"); their kinds pin one facing (useFixedRotation) and the census owes them nothing. RM_Hesuun left too: its
# three facings landed (owner, 2026-12-05: "Make the different facings consistent ... and you're done").
# How a later version of a refused owed facing is drawn (faces-file --from-verdict). "draw" (the default): a new picture
# from the one picture as canon_reference. "previous": an edit of the refused render of the same facing (derive_from),
# for a set whose renders were right but for a named fault. "master": an edit of the one picture itself (reference),
# for a body whose one picture already shows that view's outline. Hesuun: v1 and v2 both drew a front and rear right in
# size and segments but stood them on invented legs. "whole": a new east (drawn from the one picture as canon_reference)
# and the other facings derived from it, for a one picture that is not owner-kept and that the judge's demands contradict
# (the one picture stays, unused once the kind turns). Oddu: v1 and v2 drew rock; the v3 edits of the one picture drew
# its shell, and the judge then refused them for what the one picture itself lacks (the jelly sac, an outline, an
# earthly scallop): owedfaces_20261205; the owner then ruled it has no facings at all (2026-12-05), so it left this map.
FACE_REDRAW_FROM = {}
# What the one picture shows where the def's words led the earlier draws away from it.
FACE_NOTES = {
    "RSW_SandStalker": ("THE ACCEPTED PICTURE WINS OVER THE WORDS: it is a lean, deep-chested, greyhound-like dark-purple "
                        "hunter with thin straight legs. Its shoulders are only the modest ridge the side view shows; "
                        "never bulging gorilla shoulders, deltoids or upper arms. Same height as the side view."),
}
FACE_PROMPT = ("Draw the SAME individual animal as the attached reference image (its accepted {view} view): same anatomy, "
               "same proportions, same colours and markings, same size on the canvas, seen from the view this job asks "
               "for. A creature sprite for RimWorld: the {label}. {desc} Visible features it must show: {feat}. "
               "Realistic painterly vanilla RimWorld sprite style, soft painted edges in a deeper shade of the local "
               "colour. Exactly ONE creature, centred, the whole body visible with nothing cut off. Fully transparent "
               "background: no ground, no water, no shadow, no text, no border.")


def face_row(kind: str) -> dict:
    sys.path.insert(0, str(HERE.parent))
    import facing_art_census as F
    rows, _ = F.census()
    hit = [r for r in rows if r["kindDef"] == kind and r["class"]]
    if not hit:
        raise SystemExit(f"{kind}: the census owes it nothing")
    return hit[0]


def face_master(kind: str, out: Path) -> tuple[str, str, Path]:
    """(mod, texPath, east master PNG): the one picture, mirrored when it faces west; Tarruq's south."""
    r = face_row(kind)
    tex = r["texPath"]
    mod = r["file"].split("/Defs/")[0][len("src/"):]
    view, _ = FACE_KINDS[kind]
    if view == "south":
        return mod, tex, REPO / "src" / mod / "Textures" / f"{tex}_south.png"
    one = REPO / "src" / mod / "Textures" / f"{tex}.png"
    if view == "east":
        return mod, tex, one
    from PIL import Image
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{kind}_east_mirrored.png"
    Image.open(one).transpose(Image.FLIP_LEFT_RIGHT).save(p)
    return mod, tex, p


def face_version(kind: str, q: Path | None) -> int:
    """The newest owedface version the queue (or a derived candidate) holds for the kind (1 when none)."""
    n = 1
    for v in range(2, 10):
        if any(face_state(q, f"owedface_{kind}_v{v}_{f}") != "none" for f in {"east", *FACE_KINDS[kind][1]}):
            n = v
    return n


def face_jobs(kind: str, q: Path | None = None, installed=()) -> list[tuple[str, str]]:
    """[(facing, job id)] of the kind's newest version. A later version redraws only the facings the judge refused: a
    facing with no job at that version that is already installed (`installed`, accepted at an earlier version) is left
    out, and the set is judged with the installed picture in its place."""
    n = face_version(kind, q)
    out = []
    east = [] if "east" in FACE_KINDS[kind][1] or face_state(q, f"owedface_{kind}_v{n}_east") == "none" else ["east"]
    for f in east + FACE_KINDS[kind][1]:
        jid = f"owedface_{kind}_v{n}_{f}"
        if n > 1 and f in installed and face_state(q, jid) == "none":
            continue
        out.append((f, jid))
    return out


SAME_SCALE = (" SCALE: draw the animal at the SAME scale as the reference: the body as tall on the canvas as in the "
              "reference, feet (or lowest point) on the same row; a front or rear view is narrower than a side view, "
              "never smaller.")


def cmd_faces_file(a) -> int:
    import artledger as L
    out = data() / "faces"
    rows = []
    fixes = {}
    if a.regen_from:
        rj = REPO / "infrastructure/state/art_eval/runs" / a.regen_from / "regen_jobs.json"
        by = {g["target_def"]: g["prompt"] for g in (json.loads(rj.read_text()) if rj.is_file() else [])}
        for subj, d in decisions(a.regen_from).items():
            if d.get("decision") == "REGEN" and subj.endswith("__faces"):
                fixes[subj[:-len("__faces")]] = (by.get(subj) or "; ".join(d.get("reasons") or [])[:600],
                                                 d.get("candidate"))
    q = artpipe()
    if a.from_verdict:
        rows = []
        for kind in a.kinds or []:
            rows += verdict_rows(kind, q, out)
        return file_rows(rows, out, a.dry_run)
    if a.regen_from:
        # the art-eval REGEN of a set: the facings not yet installed are drawn again with the run's regen prompt as
        # the fix (an installed facing was accepted at an earlier version and stays)
        for kind, (fix, cand) in fixes.items():
            if kind not in FACE_KINDS or a.kinds and kind not in a.kinds:
                continue
            if cand != f"r{face_version(kind, q)}":
                print(kind, f"the run judged {cand}, the newest version is r{face_version(kind, q)}: not filed")
                continue
            mod, tex, _ = face_master(kind, out)
            have = {f for f in FACE_KINDS[kind][1] if (REPO / "src" / mod / "Textures" / f"{tex}_{f}.png").is_file()}
            rows += redraw_rows(kind, q, out, {f: _clean_fix(fix) for f in FACE_KINDS[kind][1] if f not in have},
                                source_run=a.regen_from)
        return file_rows(rows, out, a.dry_run)
    for kind, (view, fac) in FACE_KINDS.items():     # the first version of each owed set
        if a.kinds and kind not in a.kinds or face_version(kind, q) > 1:
            continue
        mod, tex, master = face_master(kind, out)
        sp = base_spec(kind)
        ref = str(L.store_path(L.store_put_file(master)))     # pinned: the daemon never reads a clone
        rows.append({
            "id": f"owedface_{kind}_v1", "rimflow_item_id": FACES_ITEM, "target_def": kind, "target_texpath": tex,
            "facings": fac, "priority": 40, "biome_neutral": True, "canvas_w": 256, "canvas_h": 256,
            "drawsize": (sp.get("size") or {}).get("drawSize", [1.0])[0],
            "install_to": f"src/{mod}/Textures/{tex}" + "_{facing}.png", "canon_reference": ref,
            "prompt": FACE_PROMPT.format(view="front" if view == "south" else "side", label=sp.get("label") or kind,
                                         desc=sp.get("description", ""), feat="; ".join(sp.get("departures") or [])),
        })
    return file_rows(rows, out, a.dry_run)


def file_rows(rows: list[dict], out: Path, dry: bool) -> int:
    if not rows:
        print("0 rows: nothing to file")
        return 1
    p = out / "rows.json"
    p.write_text(json.dumps(rows, indent=1))
    cmd = [sys.executable, "fill_queue.py", "--input", str(p), "--no-derive-facings"] + (["--dry-run"] if dry else [])
    r = subprocess.run(cmd, cwd=HERE.parent / "artpipe", timeout=600)   # hang guard: filing 12 rows takes ~30 s
    return r.returncode


def verdict_fixes(kind: str, q: Path | None) -> dict:
    """{facing: the judge's fix} of the facings the newest delegated verdict of the kind's set sent back (REDO). The
    verdict must have judged the newest version (candidate r<n>): a verdict on an older version names faults a later
    draw may not have, so it is refused."""
    subj = f"{kind}__faces"
    vf = verdict_file(subj)
    if not vf:
        raise SystemExit(f"{subj}: no delegated verdict file")
    d = json.loads((REPO / vf).read_text())
    n = face_version(kind, q)
    if d.get("candidate") != f"r{n}":
        raise SystemExit(f"{subj}: the newest verdict ({vf}) judged {d.get('candidate')}, the newest version is r{n}")
    return {v["facing"]: _clean_fix(v.get("would_pass") or v.get("redo_brief") or v.get("seen") or "")
            for v in d.get("verdicts") or []
            if v.get("verdict") == "REDO" and v.get("facing") in FACE_KINDS[kind][1]}


def verdict_rows(kind: str, q: Path | None, out: Path) -> list[dict]:
    """The fill_queue rows of the next version of the facings the newest verdict refused (each carries its own fix).
    The accepted facings are not drawn again."""
    fixes = verdict_fixes(kind, q)
    if not fixes:
        print(kind, "the newest verdict refused no facing: nothing to redraw")
        return []
    return redraw_rows(kind, q, out, fixes)


def redraw_rows(kind: str, q: Path | None, out: Path, fixes: dict, source_run: str | None = None) -> list[dict]:
    """One fill_queue row a facing of the kind's next version, each with its own fix. How a facing is drawn:
    FACE_REDRAW_FROM. `source_run`: the art-eval run whose REGEN sends the set back (provenance on the job)."""
    import artledger as L
    view, _ = FACE_KINDS[kind]
    n = face_version(kind, q)
    mod, tex, master = face_master(kind, out)
    sp = base_spec(kind)
    how = FACE_REDRAW_FROM.get(kind, "draw")
    rows = []
    if how == "whole" and view != "south":
        fixes = {"east": next(iter(fixes.values()), ""), **{f: x for f, x in fixes.items() if f != "east"}}
    for f, fix in fixes.items():
        base = FACE_PROMPT.format(view="front" if view == "south" else "side", label=sp.get("label") or kind,
                                  desc=sp.get("description", ""), feat="; ".join(sp.get("departures") or []))
        row = {"id": f"owedface_{kind}_v{n + 1}", "rimflow_item_id": FACES_ITEM, "target_def": kind,
               "target_texpath": tex, "facings": [f], "priority": 40, "biome_neutral": True,
               "canvas_w": 256, "canvas_h": 256, "drawsize": (sp.get("size") or {}).get("drawSize", [1.0])[0],
               "install_to": f"src/{mod}/Textures/{tex}" + "_{facing}.png"}
        if source_run:
            row["source_run"] = source_run
        tail = (" " + FACE_NOTES[kind] if kind in FACE_NOTES else "") + SAME_SCALE + f" FIX from review ({f}): {fix}"
        if how in ("previous", "master") or how == "whole" and f != "east":
            base = base.split("asks for. ", 1)[-1]  # an edit: the attached image is the picture to edit, not the side view
        if how == "previous":           # an edit of the refused render of this facing: right but for the named fault
            row["derive_from"] = f"owedface_{kind}_v{n}_{f}"
            row["prompt"] = (f"The attached render is already the {f} view of this animal; keep its view, size, place on "
                             "the canvas and everything else, and change only what the FIX below names. " + base + tail)
        elif how == "whole" and f != "east":    # derived from the new east of the same version (filed first)
            row["derive_from"] = f"owedface_{kind}_v{n + 1}_east"
            row["prompt"] = base + tail
        elif how == "master":           # an edit of the one picture: its outline is already the view's outline
            row["reference"] = str(L.store_path(L.store_put_file(master)))
            row["prompt"] = (f"The attached picture is the accepted picture of this animal. Repaint it as the {f} "
                             "view: keep its outline, size and place on the canvas. " + base + tail)
        else:
            row["canon_reference"] = str(L.store_path(L.store_put_file(master)))   # pinned: the daemon never reads a clone
            if how == "whole":          # the new east: the one picture is a first draft, the FIX says what changes
                base = ("The attached image is this species as first drawn; draw a NEW side (east) view of it that "
                        "makes every change the FIX below names. " + base.split("asks for. ", 1)[-1])
            row["prompt"] = base + tail
        rows.append(row)
    return rows


def _made(q: Path, jid: str) -> str:
    """How a job of an owed facing was drawn, read from its job file."""
    if derived_file(jid).is_file():
        return "made without a draw"
    j = _job_json(q, jid) or {}
    return ("an edit of the refused render of the same facing" if j.get("derive_from") else
            "an edit of the one picture" if j.get("reference") not in (None, "", "None") else "canon_reference")


def cmd_faces_derive(a) -> int:
    """An owed facing made without a draw, as the candidate of the kind's next version: the installed picture of
    another facing mirrored (the rear of a radially symmetric colony is its front mirrored), or a queue render as it was
    drawn (one a later repair spoiled). It goes to the judge like a render; the sidecar says how it was made."""
    from PIL import Image
    kind, f = a.kind, a.facing
    extra = {}
    if kind not in FACE_KINDS or f not in FACE_KINDS[kind][1]:
        print(f"{kind} {f}: not an owed facing of FACE_KINDS"); return 2
    q = artpipe()
    out = data() / "faces"
    mod, tex, _ = face_master(kind, out)
    if a.mirror:
        src = REPO / "src" / mod / "Textures" / f"{tex}_{a.mirror}.png"
        if not src.is_file():
            print(f"{kind}: no installed {a.mirror} picture to mirror ({src.relative_to(REPO)})"); return 2
        how = f"mirror of the installed {a.mirror} picture ({src.relative_to(REPO)})"
    else:
        st = face_state(q, a.render) if a.render.startswith(f"owedface_{kind}_v") else "none"
        src = render_file(q, a.render) if st == "done" else None
        if st == "failed" and FACE_REDRAW_FROM.get(kind) == "master":
            # a master edit carries the one picture of ANOTHER view as its `reference`, and the daemon validates a
            # reference job as a reskin of that same view: its aspect and footprint verdicts do not apply to a front or
            # rear view. The judge decides that render; the validator's findings ride in the sidecar.
            man = q / "failed" / f"{a.render}.manifest.json"
            raw = q / "_artsrc" / a.render / f"{a.render}.png"
            m = json.loads(man.read_text()) if man.is_file() else {}
            if m.get("validator") == "REJECT" and raw.is_file():
                src = raw
                extra["validator_cross_view"] = [x for x in m.get("validator_findings") or [] if x.startswith("REJECT")]
        if src is None:
            print(f"{a.render}: not a done owedface job of {kind}, nor a master edit refused only by the validator")
            return 2
        how = f"the render of {a.render} as drawn" + (" (validated against another view)" if extra else "")
    n = face_version(kind, q)          # the newest version takes it when that version has nothing for this facing
    jid = f"owedface_{kind}_v{n if n > 1 and face_state(q, f'owedface_{kind}_v{n}_{f}') == 'none' else n + 1}_{f}"
    dst = derived_file(jid)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGBA")
    (im.transpose(Image.FLIP_LEFT_RIGHT) if a.mirror else im).save(dst)
    dst.with_suffix(".json").write_text(json.dumps({"job": jid, "how": how, "source_sha256": _sha(src),
                                                    "sha256": _sha(dst), "why": a.why, **extra}, indent=1) + "\n")
    print(jid, "->", dst, "|", how)
    return 0


def _feet_row(p: Path) -> int | None:
    """The lowest row with an opaque pixel (alpha >= 16), as facing_scale_lint measures the feet."""
    from PIL import Image
    a = Image.open(p).convert("RGBA").getchannel("A").point(lambda v: 255 if v >= 16 else 0)
    b = a.getbbox()
    return b[3] - 1 if b else None


def _align_feet(p: Path, row: int, out: Path) -> Path:
    """A new facing moved up or down (never scaled) so its feet stand on `row`, the accepted view's feet row; the
    lint's feet band is +-3% of the canvas. Nothing is cut: a shift that would push opaque pixels off the canvas is not
    made, and the render goes to the judge as drawn."""
    from PIL import Image
    im = Image.open(p).convert("RGBA")
    b = im.getchannel("A").point(lambda v: 255 if v >= 16 else 0).getbbox()
    if not b:
        return p
    dy = row - (b[3] - 1)
    if dy == 0 or b[1] + dy < 0 or b[3] + dy > im.height:
        return p
    canvas = Image.new("RGBA", im.size, (0, 0, 0, 0))
    canvas.alpha_composite(im, (0, dy))
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return out


def faces_spec(kind: str, q: Path, out: Path) -> Path:
    sys.path.insert(0, str(HERE))
    import scale_panel as SP
    mod, tex, master = face_master(kind, data() / "faces")
    installed = {f for f in ("east", "south", "north") if (REPO / "src" / mod / "Textures" / f"{tex}_{f}.png").is_file()}
    jobs = face_jobs(kind, q, installed)
    imgs = {}
    for f, j in jobs:
        if face_state(q, j) != "done":
            raise SystemExit(f"{j}: {face_state(q, j)}")
        p = render_file(q, j)
        if p is None:
            raise SystemExit(f"{j}: render not found")
        imgs[f] = str(p)
    view = FACE_KINDS[kind][0]
    imgs.setdefault("east", str(master))
    drawn_new = [f for f, j in jobs if f != "east" and not derived_file(j).is_file()]
    if drawn_new and view != "south":
        # a drawn view drifts in scale from the one picture (F_SIZE_JUMP, the first refusal of most sets): fit it by the
        # facing lint's own size rule, as look_spec does (shrinks an oversize view only; never a derived candidate)
        import facing_view_fit as FV
        full = dict(imgs, **{f: str(REPO / "src" / mod / "Textures" / f"{tex}_{f}.png") for f in ("south", "north")
                             if f not in imgs and f in installed})
        try:
            fitted, _rep = FV.fit_new_views(full, drawn_new, out / "fitted" / f"{kind}__faces", kind=kind)
            imgs.update({f: fitted[f] for f in drawn_new})
        except Exception as e:                       # noqa: BLE001 — an unmeasurable set is judged as drawn
            print(kind, "facing fit UNMEASURED:", e)
    anchor_files = [imgs["east"]] if view != "south" else [
        str(REPO / "src" / mod / "Textures" / f"{tex}_{f}.png") for f in ("south", "north")]
    feet = [_feet_row(Path(p)) for p in anchor_files]
    feet = [x for x in feet if x is not None]
    if feet:
        for f, j in jobs:
            if derived_file(j).is_file():
                continue
            imgs[f] = str(_align_feet(Path(imgs[f]), round(sum(feet) / len(feet)), out / "aligned" / f"{kind}_{f}.png"))
    for f in ("south", "north"):
        if f not in imgs:
            imgs[f] = str(REPO / "src" / mod / "Textures" / f"{tex}_{f}.png")
    sp = base_spec(kind)
    subj = f"{kind}__faces"
    pan = out / "panels"
    pan.mkdir(parents=True, exist_ok=True)
    cp = pan / f"{subj}_scale.png"
    SP.render_panel(Path(imgs["east"]).read_bytes(), {"kind": "animal",
                    "drawSize": tuple((sp.get("size") or {}).get("drawSize") or (1.0, 1.0))}, cp, pan / f"{subj}_scale_full.png")
    imgs["scale"] = str(cp)
    drawn = [f for f, _ in jobs]
    sp.update(subject=subj, candidate=f"r{face_version(kind, q)}", images=imgs, owner_kept=False, kept_install=[],
              install_mod=mod,
              target_texpath=tex, artpipe_job=f"owedface_{kind}_v{face_version(kind, q)}",
              installed_facings=[f for f in ("east", "south", "north") if f not in drawn and
                                 (REPO / "src" / mod / "Textures" / f"{tex}_{f}.png").is_file()],
              provenance=(f"{FACES_ITEM}: the creature was drawn on one picture ({view} view); "
                          f"{'/'.join(drawn)} drawn from it ({', '.join(sorted({_made(q, j) for f, j in jobs}))}), artpipe jobs owedface_{kind}_v{face_version(kind, q)}_*"
                          + "".join(f"; {f} made without a draw: "
                                    + json.loads(derived_file(j).with_suffix('.json').read_text()).get("how", "?")
                                    for f, j in jobs if derived_file(j).is_file())))
    sp.setdefault("owner_notes", [])
    sp["owner_notes"] = list(sp["owner_notes"]) + ([
        "Every facing (east, south, north) is new: the creature's one picture is not kept and leaves the game when "
        "this set turns. Each facing must show the same individual from its own side."] if "east" in drawn else [
        f"Only the {'/'.join(drawn)} facing(s) are new; judge them against the "
        f"{'accepted front view' if view == 'south' else 'accepted one picture, shown as the east view'}, which is not "
        "being redrawn. Each new facing must show the same individual from its own side."])
    p = out / f"{subj}.spec.json"
    p.write_text(json.dumps(sp, indent=1))
    return p


def cmd_faces_wire(a) -> int:
    """Install the east master of each ACCEPTed facing set, wire the kind Graphic_Multi, drop its owed line."""
    kinds = kind_index()
    owed = json.loads(OWED.read_text())
    bad = 0
    for kind in a.kinds:
        if kind not in kinds:
            print(kind, "no PawnKindDef"); bad += 1; continue
        kf, kel = kinds[kind]
        ls = kel.find("lifeStages")
        tex = (ls[-1].findtext("bodyGraphicData/texPath") or "").strip() if ls is not None and len(ls) else ""
        mod = str(kf.relative_to(REPO / "src")).split("/Defs/")[0]   # the census may owe it nothing once east lands
        need = [REPO / "src" / mod / "Textures" / f"{tex}_{f}.png" for f in ("east", "south", "north")]
        if not all(p.is_file() for p in need):
            print(kind, "NOT WIRED: facings missing", [p.name for p in need if not p.is_file()]); bad += 1; continue
        f = kf
        text = f.read_text()
        new = wire_multi(text, kind, tex)
        if not a.dry_run:
            f.write_text(new)
            if tex in owed["texPaths"]:
                owed["texPaths"].remove(tex)
        print(kind, "->", f.relative_to(REPO), "changed" if new != text else "unchanged")
    if not a.dry_run:
        OWED.write_text(json.dumps(owed, indent=1) + "\n")
    return 1 if bad else 0


# ---------------------------------------------------------------------------------------------------------- rescue
def cmd_rescue(a) -> int:
    """A failed look facing whose render is good art on the wrong canvas or a few percent over its reference's footprint:
    fit it to the reference (same canvas; subject box scaled to fit inside the reference's box, bottom-centre anchored)
    and validate it again. Only a validator pass is kept, in <data>/xart/rescued/<job>.png."""
    from PIL import Image
    q = artpipe()
    vs = REPO / "skills/generating-rimworld-sprites/scripts/validate_sprite.py"
    outd = rescued_dir()
    hold = held()
    n_ok = n_bad = 0
    for r in commission_rows():
        if r["install_mod"].split("/")[1] in hold:
            continue
        for f, j in look_jobs(r, q):
            if job_state(q, j) != "failed" or (outd / f"{j}.png").is_file():
                continue
            job = json.loads((q / "failed" / f"{j}.json").read_text())
            raw = q / "_artsrc" / j / f"{j}.png"
            ref = job.get("reference")
            if not raw.is_file() or not ref or not Path(ref).is_file():
                print(j, "no render or no reference: refile"); n_bad += 1
                continue
            im, rf = Image.open(raw).convert("RGBA"), Image.open(ref).convert("RGBA")
            rb, ib = rf.getchannel("A").point(lambda v: 255 if v >= 32 else 0).getbbox(), \
                im.getchannel("A").point(lambda v: 255 if v >= 32 else 0).getbbox()
            if not rb or not ib:
                print(j, "empty alpha"); n_bad += 1
                continue
            sub = im.crop(ib)
            k = min((rb[2] - rb[0]) / sub.width, (rb[3] - rb[1]) / sub.height)
            sub = sub.resize((max(1, round(sub.width * k)), max(1, round(sub.height * k))), Image.LANCZOS)
            canvas = Image.new("RGBA", rf.size, (0, 0, 0, 0))
            cx = (rb[0] + rb[2]) // 2
            canvas.alpha_composite(sub, (max(0, cx - sub.width // 2), max(0, rb[3] - sub.height)))
            cand = data() / "rescue" / f"{j}.png"
            cand.parent.mkdir(exist_ok=True)
            canvas.save(cand)
            v = subprocess.run([sys.executable, str(vs), "--reference", str(ref), "--candidate", str(cand)], capture_output=True, text=True,
                               timeout=120)   # hang guard: one validation takes ~1 s
            ok = v.returncode == 0
            print(j, "rescued" if ok else "still rejected", f"scale {k:.3f}",
                  "" if ok else [l for l in v.stdout.splitlines() if l.startswith("REJECT")][:2])
            if ok and not a.dry_run:
                shutil.copyfile(cand, outd / f"{j}.png")
            n_ok += ok
            n_bad += not ok
    print(f"rescued {n_ok}, not rescued {n_bad}")
    return 0


# ---------------------------------------------------------------------------------------------------------- refile
def _job_json(q: Path, jid: str) -> dict | None:
    for d in ("done", "failed", "active", "pending"):
        p = q / d / f"{jid}.json"
        if p.is_file():
            return json.loads(p.read_text())
    return None


def refile_row(q: Path, jid: str, fix: str = "") -> dict:
    """The fill_queue row of the next version of one look facing: the same job (prompt, reference, paths), its canvas the
    reference's own (a reference rescaled since the commission otherwise fails the validator), and the judge's fix."""
    from PIL import Image
    j = _job_json(q, jid)
    if j is None:
        raise SystemExit(f"{jid}: no job file")
    m = re.match(r"^(.*)_v(\d+)(?:_(north|south|east|west))?$", jid)
    base, n, f = m.group(1), int(m.group(2)), m.group(3)
    row = {"id": f"{base}_v{n + 1}", "rimflow_item_id": LOOKS_ITEM, "prompt": j["prompt"] + (f" FIX from review: {fix}" if fix else ""),
           "facings": [f] if f else [], "target_def": j.get("target_def"), "target_texpath": j.get("target_texpath"),
           "install_to": j["install_to"], "priority": 45, "biome_neutral": True,
           "style_notes": _clean_fix(j.get("style_notes") or "")}     # no drawsize: fill_queue measures the def's
    w = h = (j.get("canvas") or {}).get("width", 256)
    if j.get("reference") and Path(j["reference"]).is_file():
        row["reference"] = j["reference"]
        w, h = Image.open(j["reference"]).size
    row["canvas_w"], row["canvas_h"] = w, h
    return row


ADULT_REF = ("The attached image is the ADULT of this species, as accepted in the game. Draw the {what} of exactly this "
             "species: the same colours, markings, materials, surface and body plan, so a player sees at once that it "
             "is the same animal. ")
ONE_COAT = ("Paint ONE colouring and pattern and keep it identical in every view of this animal. ")


def _clean_fix(fix: str) -> str:
    """The judge's fix without a sentence that mentions an outline or keyline (retired, owner 2026-10-04; fill_queue
    refuses a row that still asks for one, even when the judge asked to remove it)."""
    return " ".join(x for x in re.split(r"(?<=[.!?])\s+", fix) if not re.search(r"outline|keyline", x, re.I))


def regen_rows(q: Path, row: dict, fix: str, run: str | None = None) -> list[dict]:
    """The next version of a whole look the judge sent back, built against the cause the first renders showed: a young or
    female look drawn from text alone came out as another species (its east master now carries the adult's east as
    anatomy guidance; north/south derive from that east), and a variant's facings reskinned one by one drifted apart in
    colour (its east is a reskin of the adult's east; north/south derive from that one east, so one coat)."""
    import artledger as L
    jobs = look_jobs(row, q)
    if [f for f, _ in jobs] == [""]:
        return [dict(refile_row(q, jobs[0][1], _clean_fix(fix)), **({"source_run": run} if run else {}))]
    east = dict(jobs).get("east")
    rows = []
    r0 = refile_row(q, east, _clean_fix(fix))
    if run:
        r0["source_run"] = run          # the art-eval REGEN that sends it back (provenance on the job)
    base = r0["id"]
    tmpl = r0["install_to"].replace("_east.png", "_{facing}.png")
    if row["slot"] in ("variant", "female_pack"):
        r0["prompt"] = ONE_COAT + r0["prompt"]
        rows.append(dict(r0, facings=["east"], install_to=tmpl))
        rows.append({k: v for k, v in dict(r0, facings=[f for f, _ in jobs if f != "east"], install_to=tmpl,
                                         derive_from=f"{base}_east").items() if k != "reference"})
    else:
        sp = base_spec(row["race"])
        adult = (sp.get("images") or {}).get("east") or (sp.get("images") or {}).get("single")
        if adult:
            r0["canon_reference"] = str(L.store_path(L.store_put_file(Path(adult))))   # pinned: the daemon never reads a clone
            r0["prompt"] = ADULT_REF.format(what="young" if row["slot"] == "young" else "female") + r0["prompt"]
        rows.append(dict(r0, facings=[f for f, _ in jobs], install_to=tmpl))    # fill_queue derives north/south from east
    return rows


def cmd_refile(a) -> int:
    q, hold = artpipe(), held()
    rows = []
    fixes, src_run = {}, {}
    for run in a.from_run or []:
        rj = REPO / "infrastructure/state/art_eval/runs" / run / "regen_jobs.json"
        by = {g["target_def"]: g["prompt"] for g in (json.loads(rj.read_text()) if rj.is_file() else [])}
        for subj, d in decisions(run).items():
            if d.get("decision") == "REGEN":
                fixes[subj] = by.get(subj) or "; ".join(d.get("reasons") or [])[:600]
                src_run[subj] = run
            else:
                fixes.pop(subj, None)
                src_run.pop(subj, None)
    for r in commission_rows():
        if r["install_mod"].split("/")[1] in hold:
            continue
        subj = subject_of(r)
        st = look_status(r, q, hold)
        if subj in fixes and st == "COMPLETE":
            rows += regen_rows(q, r, fixes[subj], src_run.get(subj))
            continue
        if st in ("RECOLOURED", "INSTALLED", "WIRED", "DEFERRED"):   # its pictures exist, or it is not owed: no redraw
            continue
        for f, j in look_jobs(r, q):
            if a.failed and job_state(q, j) == "failed" and not (rescued_dir() / f"{j}.png").is_file():
                rows.append(refile_row(q, j))
    p = data() / "refile_rows.json"
    p.write_text(json.dumps(rows, indent=1))
    print(len(rows), "rows ->", p)
    if not rows:
        return 0
    cmd = [sys.executable, "fill_queue.py", "--input", str(p)] + (["--dry-run"] if a.dry_run else [])
    return subprocess.run(cmd, cwd=HERE.parent / "artpipe", timeout=900).returncode   # hang guard: filing takes ~1 min

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("looks"); p.add_argument("--all", action="store_true"); p.set_defaults(fn=cmd_looks)
    p = sub.add_parser("spec"); p.add_argument("subjects", nargs="*"); p.add_argument("--complete", action="store_true")
    p.set_defaults(fn=cmd_spec)
    p = sub.add_parser("judge"); p.add_argument("run_id"); p.add_argument("subjects", nargs="+"); p.set_defaults(fn=cmd_judge)
    p = sub.add_parser("install"); p.add_argument("run_id"); p.add_argument("subjects", nargs="*")
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_install)
    p = sub.add_parser("wire"); p.add_argument("subjects", nargs="*"); p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_wire)
    p = sub.add_parser("faces-file"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--regen-from", help="file the next version of each set this art_eval run sent back (REGEN)")
    p.add_argument("--from-verdict", action="store_true",
                   help="with --kinds: file the next version of only the facings the newest delegated verdict refused")
    p.add_argument("--kinds", nargs="*"); p.set_defaults(fn=cmd_faces_file)
    p = sub.add_parser("faces-derive"); p.add_argument("kind"); p.add_argument("facing")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--mirror", metavar="FACING", help="the installed picture of this facing, mirrored left to right")
    g.add_argument("--render", metavar="JOB", help="this queue job's render, as drawn")
    p.add_argument("--why", required=True); p.set_defaults(fn=cmd_faces_derive)
    p = sub.add_parser("faces-wire"); p.add_argument("kinds", nargs="+"); p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_faces_wire)
    p = sub.add_parser("recolour"); p.add_argument("subjects", nargs="*"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--again", action="store_true", help="make a look again that was already made")
    p.set_defaults(fn=cmd_recolour)
    p = sub.add_parser("rescue"); p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_rescue)
    p = sub.add_parser("refile"); p.add_argument("--from-run", nargs="*"); p.add_argument("--failed", action="store_true")
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_refile)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
