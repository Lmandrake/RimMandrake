#!/usr/bin/env python3
"""selftest_xart_wired.py - the outcome check of EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN counts a look as owed until it is
installed and wired, and never counts a look that design/RimMandrake/extra_art_commission/deferred.json defers.

A hand-made artpipe queue and repo (no live queue, no repo art):
  - an installed and wired look is in; an installed, unwired look is owed; a look with a facing missing is owed;
  - a deferred look (deferred.json `deferred`) is neither counted nor owed (2026-12-08: the young looks with no canon
    young difference draw the adult's art at the young stage's size);
  - with no deferred.json the reading is as before.

    python3 src/RimMandrake/Utils/artpipe/selftest_xart_wired.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xart_wired as W  # noqa: E402

FAILS = []
HEAD = "biome,order,race,kind,label,rule,look,slot,tex_path,install_mod,reference,canvas,facings,jobs,evidence,job_id\n"


def check(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond else f"  [{detail}]"))
    if not cond:
        FAILS.append(msg)


def build(td: Path, defer: bool | None):
    repo, q = td / "repo", td / "q"
    (q / "done").mkdir(parents=True)
    hold = repo / "src/RimMandrake/rimflow"
    hold.mkdir(parents=True)
    rows = []
    for race, slot, state in (("RM_A", "variant", "wired"), ("RM_B", "variant", "unwired"), ("RM_C", "young", "part"),
                              ("RM_D", "young", "unwired")):
        tex = f"Things/Pawn/Animal/{race}/{race}{slot.title()}"
        rows.append(f"RM_X,1,{race},{race},x,HERD,{slot},{slot},{tex},RimMandrake/Modx,ref,256,east;south;north,3,ev,"
                    f"xart_{race}_{slot}_v1\n")
        for f in ("east", "south", "north"):
            inst = f"src/RimMandrake/Modx/Textures/{tex}_{f}.png"
            (q / "done" / f"xart_{race}_{slot}_v1_{f}.json").write_text(json.dumps(
                {"install_to": inst, "target_texpath": tex}))
            if not (state == "part" and f == "north"):
                (repo / inst).parent.mkdir(parents=True, exist_ok=True)
                (repo / inst).write_bytes(b"png")
        if state == "wired":
            (repo / "src/RimMandrake/Modx/Defs").mkdir(parents=True, exist_ok=True)
            (repo / "src/RimMandrake/Modx/Defs/a.xml").write_text(f"<x><texPath>{tex}</texPath></x>")
    c = repo / "design/RimMandrake/extra_art_commission"
    c.mkdir(parents=True)
    (c / "commission.csv").write_text(HEAD + "".join(rows))
    if defer is not None:
        (c / "deferred.json").write_text(json.dumps(
            {"deferred": {"RM_D__young": {"why": "test"}} if defer else {}, "recolour": []}))
    return repo, q


def main() -> int:
    sys.path.insert(0, str(HERE.parents[1] / "rimflow"))
    import mod_owner_hold  # noqa: F401  -- the real hold list, imported first: the fake repo holds no rimflow
    for defer, want_n, want_bad in ((None, 4, ["RM_B", "RM_C", "RM_D"]), (False, 4, ["RM_B", "RM_C", "RM_D"]),
                                    (True, 3, ["RM_B", "RM_C"])):
        with tempfile.TemporaryDirectory() as td:
            repo, q = build(Path(td), defer)
            n, bad = W.reading(q, repo)
            races = sorted(b.split("/")[-2] for b in bad)
            check((n, races) == (want_n, want_bad),
                  f"deferred.json {'absent' if defer is None else 'defers RM_D young' if defer else 'empty'}: "
                  f"{want_n} looks, owed {want_bad}", (n, races))
    with tempfile.TemporaryDirectory() as td:
        repo, q = build(Path(td), None)
        for job in (q / "done").glob("xart_*.json"):
            if not job.name.startswith("xart_RM_A_"):
                job.unlink()
        tex = "Things/Pawn/Animal/RM_A/RM_AVariant"
        defs = repo / "src/RimMandrake/Modx/Defs/a.xml"
        defs.write_text(f"<Defs><!-- <ThingDef><texPath>{tex}</texPath></ThingDef> --></Defs>")
        n, bad = W.reading(q, repo)
        check((n, bad) == (1, [tex]), "a commented-out def does not wire an installed look", (n, bad))
    print(f"\n{'FAIL' if FAILS else 'PASS'}: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
