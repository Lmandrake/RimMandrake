# WB-kind-HEAVY-DESERT-WRAPS-ART-COMMISSION-1-20261205-101357

One member: DESERT_WRAPS_ART_COMMISSION_1 (claimed by BENCH, 2026-12-05 PST).

## Class
REAL, in part. Parked block of 2026-10-26 ("needs the bridge, BENCH holds it") was stale: lifted (12caca29c5),
ArchBig and ArchSmall both FREE. Item homed as art (2026-12-02), so the game work pause does not hold it.

## Shape (d9de04d293)
- matrix_complete: check `check_matrix_paths.py` (b23c56f878): PASS 70 owed / 0 missing; FAIL 12 missing on planted
  `--body-types ...,Child`.
- worn_fit_look: judge route. In-game renders on ArchSmall (tier armoury), 75 portraits, 0 failed calls,
  `D:\ClaudeWork\scratch\desert_wraps_look_20261205\sheet_<Style>.png`. Fresh rm-judge verdict file there:
  `judge_worn_fit.md`.
- heads: 24 renders on ArchSmall (tier xenotypes), `sheet_heads.png`, `sheet_heads_with_beard.png`; verdict file
  `judge_heads.md`.
- tribe_wear: owner route (faction work waits his word). Measured: a wrap's 120 cloth = 180 silver of stuff; Grunt
  apparelMoney 100~120 and Heavy 150~180 cannot afford it.

## Done in this run (local commits, publish pending)
- 4a7b9611776 jawa/texture_export (companion, deployed to ArchSmall; refusal and happy paths seen live).
- 805746bc145 polish: head genes use the vanilla jaw icon (Gene_Hair did not resolve in game).
- 1620c2a4bf9 refit_to_body.py, move_head_eyes.py, head eye/beard offsets, judge records round 1 and round 2.
- fa159dc05f6 art: 60 re-fit worn wraps (round 2 judge PASS 60/60), 2 south heads with moved eyes.
- Heads round 2: renders in D:\ClaudeWork\scratch\desert_wraps_heads_r2, a fresh judge is deciding.

## Game state
ArchSmall held by BENCH (game_lock), tier xenotypes (swap owner BENCH-desertwraps), StarWarsRaces and Armoury deployed
from this clone. Driver: Transient/dw_portraits.py (phases wraps, heads, heads_nobeard, control, heads_r2).

## Next
Head round 2 verdict; publish; fresh reader of the code fix; close with remainder for tribe_wear (faction work, owner).
