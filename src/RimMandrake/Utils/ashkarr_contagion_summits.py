#!/usr/bin/env python3
"""Widen the Contagion (AB_OcularForest) onto every rain-receiving non-green
high on the dayside, per design/concepts/Contagion/rewrite_choices.md (old Contagion sheet; deleted 2026-11-28)'s Owed-section ruling (owner,
2026-09-06, Badlands sitting) and CONTAGION_BIOME_PLACEMENT_1.

⛔ NOT a generator. One deterministic pass over the fixed tile list already
computed and reviewed in design/Jawa/worldbuilding/contagion_placement_candidates.md
and contagion_tile_candidates.csv (173 tiles: Scald Spine's 38-tile core,
unconditional, plus 135 tiles elsewhere on the dayside at elev>=1200m,
non-green, rain_mm>0). This script reads that CSV's tile column as its input
list; it does not re-derive it.

    python3 src/RimMandrake/Utils/ashkarr_contagion_summits.py
    python3 src/RimMandrake/Utils/ashkarr_contagion_summits.py --apply
"""
from __future__ import annotations
import argparse, collections, csv, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TILES = os.path.join(ROOT, 'world', 'ASHKARR_WORLDMAP_tiles.csv')
CANDIDATES = os.path.join(ROOT, 'design', 'Jawa', 'worldbuilding', 'contagion_tile_candidates.csv')

TO = 'AB_OcularForest'
OWNED_BIOME = 'RUT_Contagion'


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    from verify_frozen import warn_if_stale
    warn_if_stale(TILES)

    with open(CANDIDATES, encoding='utf-8') as fh:
        cand_ids = {row['tile'] for row in csv.DictReader(fh)}
    print(f"{len(cand_ids)} candidate tiles read from {CANDIDATES}")

    with open(TILES, encoding='utf-8') as fh:
        rd = csv.DictReader(fh)
        rows = list(rd)
        cols = rd.fieldnames

    biome_counts = collections.Counter(r['biome'] for r in rows)
    # 🔴 SUPERSEDED SINCE THIS SCRIPT WAS WRITTEN (2026-09-06) — refuse rather than
    # downgrade owned RUT_Contagion tiles back onto the retired donor biome
    # AB_OcularForest. BIOME_WORLD_SWITCH_WAVE_1 (e53701e5d4) switched Ash'karr's
    # worldmap to owned RUT_ biomes, so AB_OcularForest holds 0 tiles today.
    # Sibling precedent: ashkarr_layer_nightside.py (3dad8a3061).
    if biome_counts.get(TO, 0) == 0 and biome_counts.get(OWNED_BIOME, 0) > 0:
        if a.apply:
            print(
                f"🔴 REFUSED: {TO} holds 0 tiles today while {OWNED_BIOME} holds "
                f"{biome_counts[OWNED_BIOME]} tiles - this script is superseded by "
                f"BIOME_WORLD_SWITCH_WAVE_1 (owned RUT_ biomes replaced donor biomes). "
                f"Cannot --apply without downgrading {OWNED_BIOME} back to donor {TO}.",
                file=sys.stderr,
            )
            return 1
        print(
            f"⚠️  {TO} holds 0 tiles while {OWNED_BIOME} holds {biome_counts[OWNED_BIOME]} "
            f"tiles - this script's donor target is superseded by BIOME_WORLD_SWITCH_WAVE_1. "
            f"Report below is informational only; --apply is refused.\n"
        )

    by_id = {r['tile']: r for r in rows}
    missing = cand_ids - set(by_id)
    if missing:
        print(f"REFUSING: {len(missing)} candidate tile id(s) not found in {TILES}: "
              f"{sorted(missing)[:10]}")
        return 1

    moved = [by_id[t] for t in cand_ids]
    already = [r for r in moved if r['biome'] == TO]
    to_move = [r for r in moved if r['biome'] != TO]
    before = collections.Counter(r['biome'] for r in moved)
    for r in to_move:
        r['biome'] = TO

    print(f"{len(to_move)} tiles repainted -> {TO}  ({len(already)} already were {TO})")
    print("  from biomes: " + ", ".join(f"{b} ({n})" for b, n in before.most_common()))
    print("  regions: " + ", ".join(
        f"{n} ({c})" for n, c in collections.Counter(r['region'] for r in moved).most_common(10)))

    if not a.apply:
        print("\n(dry run — pass --apply to write)")
        return 0

    if not to_move:
        print("\nnothing to write — every candidate tile is already %s." % TO)
        return 0

    with open(TILES, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {TILES}")
    print("⚠️ Now restamp the freeze:  python3 src/RimMandrake/Utils/verify_frozen.py "
          "--restamp world/ASHKARR_WORLDMAP_tiles.csv")
    return 0


if __name__ == '__main__':
    sys.exit(main())
