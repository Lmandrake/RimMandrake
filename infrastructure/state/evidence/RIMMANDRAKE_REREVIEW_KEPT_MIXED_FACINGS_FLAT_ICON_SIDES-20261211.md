# RIMMANDRAKE_REREVIEW_KEPT_MIXED_FACINGS_FLAT_ICON_SIDES: state of the three sets on 2026-12-11

Made while preparing the owner look of 2026-12-11 (seat BENCH, Archmagi).

## PekoPeko_m_Flying_1: already replaced, nothing to ask

All four male flight frames (`swanimals/PekoPeko/PekoPeko_m_Flying_1..4`, south, east, north) are painted since
34fe4d81945 (2026-12-06, "His words 2026-12-06: ... PekoPeko round2 superior, accept"; art ledger install events in
`infrastructure/state/art/events/BENCH.jsonl`). The female frames were installed in the same run (0a3d99d3ee2). Looked at
all twelve male pictures on 2026-12-11: every facing is the same painted blue creature. Item text names a state that no
longer holds for this set.

## Klorslug_j (wisp) and Blixus_Swimming: still mixed

Klorslug_j: east painted red banded worm (05e96cefd15c); south 4182050e7bf7 and north 528d4d2a5e5c flat brown icons.
Blixus_Swimming: south 3e25e3e6f445 and north bca041ce2e25 painted; east 4107efe335c3 a small flat donor icon.
Both carry his 2026-10-19 keep.

## Painted pictures that already exist, and the art judge on them (art_eval --test, no regen filed)

The art store holds drawn but never installed pictures:
- Klorslug_j south 2022c9994ee6 and north 4c4cfe7e2469 (and 5dab7aa5c360): regen_gt_canon_klorslug_juv_v1 (2026-10-08,
  the family of the installed painted east). Judge: REGEN (run owner_looks_mixed_20261211c): north reads top-down, south's
  forebody and claws larger than east (GPT confirmed K1 K2 K3).
- Klorslug_j south cc640164179d and north 0f0ee7388d5f: standtall_b1_klorslug_j. Judge: weak, blocking CANON_MISS,
  STYLE_OFF, F_INCONSISTENT, STYLE_CARTOON (run owner_looks_mixed_20261211d, after the canvas fix below).
- Blixus_Swimming east 6cd27a826578 (dregen_RSW_Blixus_BlixusSwimming_v1_east, 2026-10-19), shifted 13 px up to the
  south/north feet row (nothing else changed): Judge REGEN (run owner_looks_mixed_20261211d): GPT F_INCONSISTENT 0.82, the
  east gains a long ringed upper snout that south does not show.
None is offered to him. If he orders a redraw, the method is the one in
`RIMMANDRAKE_REDRAW_MIXED_FACING_SETS_FLAT_ICON_BESIDE_PAINT-20261205.md`; these three are starting points, not
accepted art.

## Tool fault found and fixed (df5cb6877d8)

The art judge's facing panel and height gate compared canvases pixel for pixel: a 256 px east beside 512 px south/north
read as half size (F_SIZE_JUMP, "height spread 81%"). The game draws every facing on one drawSize quad. `cards.strip`
(same_quad) and `cards.gates` now normalise each canvas to the largest. Test: `selftest_art_eval.py canvas_size_checks`,
red before the fix. The runs `owner_looks_mixed_20261211`, `...b` and `...c` were judged before it (run `c` is still
valid for Klorslug canonredo, whose three canvases are all 512 px); `...d` after it.
