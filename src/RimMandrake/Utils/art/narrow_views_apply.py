#!/usr/bin/env python3
"""narrow_views_apply.py: carry out his answers on the narrow-view pick images (item
RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT, look of 2026-12-11).

    narrow_views_apply.py --map <pick_map.json> (--owner-said "<his words>" | --per-ruling <ruling> --why "<text>") [--answers "7=K,9=R,12=W"] [--apply]

pick_map.json is written by Transient/nsw_kept_candidates/_record/2026-12-11/build_pick_images.py (kept in git beside
it). Each row has a number (the # on the image), a group (1 = A, widened view for every narrow picture; 2 = B, widened for
some; 3 = C, redraw only) and candidate files (mod, rel, art-store sha, and `base`, the sha of the picture the candidate
was made from). An answer is W (take the widened view; in group B, redraw the pictures that have none), R (redraw) or
K (keep as is). A row he does not mention takes its group's default: A and B take W, C takes R.

W installs each candidate file with `art.py install --owner-said` (his words, his pick: a replacement of a kept
picture). A target whose bytes are no longer `base` was changed after the look: that row is skipped and named, never
overwritten. R and the redraw part of W go to redraw_list.json beside the map: a redraw is new art for Codex and is filed
by a run (nsw.py in the 2026-12-10 record), not here. K installs nothing. Without --apply it is a dry run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from itertools import groupby
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
DEFAULT = {1: "W", 2: "W", 3: "R"}


class AnswerError(Exception):
    pass


def _sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def _stale_reason(candidates, root):
    stale = [c["rel"] for c in candidates if _sha(Path(root) / "src" / c["mod"] / c["rel"]) != c["base"]]
    return "changed after the look: " + ", ".join(stale) if stale else None


def plan(rows: list, answers: dict, root: Path) -> dict:
    by_n = {r["n"]: r for r in rows}
    for n, a in answers.items():
        if n not in by_n:
            raise AnswerError(f"#{n} is not on the images")
        if a not in ("W", "R", "K"):
            raise AnswerError(f"#{n}: {a!r} is not W, R or K")
        if a == "W" and not by_n[n]["candidates"]:
            raise AnswerError(f"#{n} {by_n[n]['label']} has no widened view; answer R or K")
    out = {"install": [], "redraw": [], "keep": [], "skipped": []}
    for r in sorted(rows, key=lambda r: r["n"]):
        a = answers.get(r["n"]) or DEFAULT[r["group"]]
        if a == "K":
            out["keep"].append(r["row"])
            continue
        if a == "W":
            if why := _stale_reason(r["candidates"], root):
                out["skipped"].append({"row": r["row"], "why": why})
                continue
            out["install"].extend({**c, "row": r["row"]} for c in r["candidates"])
            red = [t["name"] for t in r["textures"] if t["kind"] == "redraw"]
        else:
            red = [t["name"] for t in r["textures"]]
        if red:
            out["redraw"].append({"row": r["row"], "label": r["label"], "textures": red,
                                  "facings": {t["name"]: t["facing"] for t in r["textures"] if t["name"] in red}})
    return out


def apply_plan(p: dict, owner_said: str, run, dry_run: bool, *, root: Path, per_ruling: str = "", why: str = "") -> int:
    """Authority for art.py install: his words, or the Conductor's --per-ruling with --why."""
    auth = ["--per-ruling", per_ruling, "--why", why] if per_ruling else ["--owner-said", owner_said]
    rc = 0
    skipped = set()
    for row, candidates in groupby(p["install"], key=lambda a: a["row"]):
        candidates = list(candidates)
        if why := _stale_reason(candidates, root):
            p["skipped"].append({"row": row, "why": why})
            skipped.add(row)
            continue
        for a in candidates:
            argv = [sys.executable, str(HERE / "art.py"), "install", a["mod"], a["rel"], a["sha"], *auth]
            if dry_run:
                argv.append("--dry-run")
            rc |= int(bool(run(argv)))
    p["install"] = [a for a in p["install"] if a["row"] not in skipped]
    p["redraw"] = [r for r in p["redraw"] if r["row"] not in skipped]
    return rc


INSTALL_TIMEOUT_S = 1800   # guards a hung art.py install (store or disk lock) holding the Conductor; an install takes seconds


def _run(argv):
    return subprocess.run(argv, cwd=REPO, timeout=INSTALL_TIMEOUT_S).returncode


def parse_answers(s: str) -> dict:
    out = {}
    for part in [x for x in (s or "").replace(" ", "").split(",") if x]:
        n, _, a = part.partition("=")
        try:
            out[int(n.lstrip("#"))] = a.upper()
        except ValueError:
            raise AnswerError(f"{part!r}: write it as number=letter, e.g. 7=K")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--map", required=True)
    ap.add_argument("--owner-said", default="", help="his typed words")
    ap.add_argument("--per-ruling", default="", help="the Conductor's route: a standing ruling (item id or ledger event); needs --why")
    ap.add_argument("--why", default="", help="with --per-ruling: the Conductor's text")
    ap.add_argument("--answers", default="", help="number=letter pairs, e.g. 7=K,9=R,12=W")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    if bool(a.owner_said) == bool(a.per_ruling) or (a.per_ruling and not a.why):
        print("REFUSED: give --owner-said \"<his words>\", or --per-ruling <ruling> --why \"<the Conductor's text>\" (not both)")
        return 2
    rows = json.loads(Path(a.map).read_text())
    try:
        p = plan(rows, parse_answers(a.answers), REPO)
    except AnswerError as e:
        print(f"REFUSED: {e}")
        return 2
    redraw = Path(a.map).with_name("redraw_list.json")
    rc = apply_plan(p, a.owner_said, _run, dry_run=not a.apply, root=REPO, per_ruling=a.per_ruling, why=a.why)
    print(f"install {len(p['install'])} file(s) in {len({x['row'] for x in p['install']})} row(s); redraw {len(p['redraw'])} row(s); "
          f"keep {len(p['keep'])}; skipped {len(p['skipped'])}")
    for s in p["skipped"]:
        print(f"SKIPPED {s['row']}: {s['why']}")
    if a.apply:
        redraw.write_text(json.dumps({"redraw": p["redraw"], "keep": p["keep"], "skipped": p["skipped"]}, indent=1))
        print(f"wrote {redraw}")
    else:
        print("DRY RUN: nothing installed; add --apply")
    return rc


if __name__ == "__main__":
    sys.exit(main())
