#!/usr/bin/env python3
"""Selftest for src/RimMandrake/Utils/ashkarr_contagion_summits.py.

Covers:
  1. Against a temp copy of the post-switch worldmap CSV (0 AB_OcularForest,
     candidate tiles already RUT_Contagion): `--apply` MUST refuse (rc=1,
     REFUSED on stderr) and leave the CSV byte-for-byte unchanged.
  2. Against the same post-switch CSV in dry-run (report-only) mode: returns 0,
     prints a superseded warning, and leaves the CSV unchanged.
  3. Against a pre-switch synthetic CSV (AB_OcularForest present, 0 RUT_Contagion):
     `--apply` repaints candidate tiles to AB_OcularForest and returns 0.
  4. Missing candidate tile id is refused (rc=1) without writing.
"""
from __future__ import annotations

import contextlib
import csv
import io
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import ashkarr_contagion_summits as acs  # noqa: E402


def _call_main(tiles: Path, candidates: Path, argv: list[str]) -> tuple[int, str, str]:
    orig_tiles, orig_cand, orig_argv = acs.TILES, acs.CANDIDATES, sys.argv
    out_buf, err_buf = io.StringIO(), io.StringIO()
    try:
        acs.TILES = str(tiles)
        acs.CANDIDATES = str(candidates)
        sys.argv = ["ashkarr_contagion_summits.py", *argv]
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = acs.main()
    finally:
        acs.TILES, acs.CANDIDATES, sys.argv = orig_tiles, orig_cand, orig_argv
    return rc, out_buf.getvalue(), err_buf.getvalue()


def main() -> int:
    ok = fail = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"  PASS  {name}")
        else:
            fail += 1
            print(f"  FAIL  {name}  ({detail})")

    real_tiles = REPO / "world" / "ASHKARR_WORLDMAP_tiles.csv"
    real_cand = REPO / "design" / "Jawa" / "worldbuilding" / "contagion_tile_candidates.csv"

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        # 1. Post-switch real CSV copy: --apply MUST REFUSE and leave CSV untouched
        copy_tiles = tmp / "tiles_live_copy.csv"
        shutil.copy2(real_tiles, copy_tiles)
        before_bytes = copy_tiles.read_bytes()
        rc, out, err = _call_main(copy_tiles, real_cand, ["--apply"])
        after_bytes = copy_tiles.read_bytes()
        check(
            "post-switch worldmap: --apply refuses instead of downgrading RUT_Contagion to AB_OcularForest",
            rc == 1 and "REFUSED" in err and after_bytes == before_bytes,
            f"rc={rc} unchanged={after_bytes == before_bytes} err={err!r} out={out[:200]!r}",
        )

        # 2. Post-switch real CSV copy: dry-run warns superseded and exits 0
        copy_tiles2 = tmp / "tiles_live_copy2.csv"
        shutil.copy2(real_tiles, copy_tiles2)
        rc, out, err = _call_main(copy_tiles2, real_cand, [])
        check(
            "post-switch worldmap: report mode prints superseded warning and exits 0",
            rc == 0 and "superseded" in out.lower() and "--apply is refused" in out,
            f"rc={rc} out={out[:300]!r} err={err!r}",
        )

        # 3. Pre-switch synthetic CSV: --apply still repaints candidates to AB_OcularForest
        pre_tiles = tmp / "tiles_preswitch.csv"
        pre_cand = tmp / "cand_preswitch.csv"
        with pre_tiles.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["tile", "biome", "region"])
            w.writeheader()
            w.writerow({"tile": "1", "biome": "AB_OcularForest", "region": "Cratercrown"})
            w.writerow({"tile": "2", "biome": "AB_RockyCrags", "region": "Dew Horn"})
            w.writerow({"tile": "3", "biome": "AB_RockyCrags", "region": "Dune Sea"})
        with pre_cand.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["tile"])
            w.writeheader()
            w.writerow({"tile": "1"})
            w.writerow({"tile": "2"})
        rc, out, err = _call_main(pre_tiles, pre_cand, ["--apply"])
        with pre_tiles.open(encoding="utf-8") as fh:
            after = {r["tile"]: r["biome"] for r in csv.DictReader(fh)}
        check(
            "pre-switch CSV: --apply repaints candidate tile 2 to AB_OcularForest",
            rc == 0 and after == {"1": "AB_OcularForest", "2": "AB_OcularForest", "3": "AB_RockyCrags"},
            f"rc={rc} after={after} out={out!r} err={err!r}",
        )

        mixed_tiles = tmp / "tiles_mixed.csv"
        mixed_tiles.write_text("tile,biome,region\n1,AB_OcularForest,Cratercrown\n2,RUT_Contagion,Dew Horn\n",
                               encoding="utf-8")
        mixed_before = mixed_tiles.read_bytes()
        rc, out, err = _call_main(mixed_tiles, pre_cand, ["--apply"])
        check("mixed migration: one remaining donor tile never unlocks a downgrade",
              rc == 1 and "REFUSED" in err and mixed_tiles.read_bytes() == mixed_before, f"rc={rc}: {err}")

        # 4. Missing candidate tile id is refused without writing
        bad_cand = tmp / "cand_missing.csv"
        with bad_cand.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["tile"])
            w.writeheader()
            w.writerow({"tile": "999999"})
        before_pre = pre_tiles.read_bytes()
        rc, out, err = _call_main(pre_tiles, bad_cand, ["--apply"])
        check(
            "missing candidate tile id is refused (rc=1) without writing",
            rc == 1 and "REFUSING" in out and pre_tiles.read_bytes() == before_pre,
            f"rc={rc} out={out!r} err={err!r}",
        )

    print(f"\n  {ok}/{ok + fail} passed")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
