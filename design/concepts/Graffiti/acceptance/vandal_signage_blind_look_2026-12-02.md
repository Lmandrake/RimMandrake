# RM_Graffiti_Vandal: blind look for signage, 2026-12-02

Item `GRAFFITI_VANDAL_REDRAW_TWO_SIGNS_GONE_LEGIT` (bars `mark_carries_no_earth_signage`, `mark_register_is_punk_urban`).

## What changed since the sighting
The sighting (test pilot gen 19, 2026-11-05) read the regen of 2869c15750: vandal_0 blob 0b9a9d8072 (green hazard bolt),
vandal_1 blob 87401aed97 (pink prohibition sign). Commit b967d9e9cb (2026-11-08, the Artisan loop's art through the art
ledger) replaced all six variants with 512x256 two-colour wildstyle scrawls (vandal_0 e52cee1bef, vandal_1 f5c1b95215).

## Method
One blind Opus judge (rm-judge, did not make the art) read 8 marks, letters A-H, shuffled with seed 20261202: the 6 shipped
variants and the 2 old flagged textures as planted controls, each at 512x256 and at play size 128x64 (2 cells at 64 px per
cell, drawSize (2,1)). The judge got only the images and the two bar sentences. Packet and sealed key:
`D:\ClaudeWork\scratch\graffiti_vandal\` (derived; rebuild from the git blobs above).

## Readings
| letter | texture | signage | punk_urban |
|---|---|---|---|
| A | vandal_3 (HEAD) | NO | YES |
| B | old vandal_0 (2869c15750, planted control) | YES, electrical-hazard bolt | NO |
| C | vandal_5 (HEAD) | NO | YES |
| D | vandal_1 (HEAD) | NO | YES |
| E | vandal_0 (HEAD) | NO | YES |
| F | old vandal_1 (2869c15750, planted control) | YES, prohibition sign | NO |
| G | vandal_4 (HEAD) | NO | YES |
| H | vandal_2 (HEAD) | NO | YES |

The look FAILs the planted faults (both controls called signage) and PASSes all six shipped variants.
Not covered here: the live gallery run `sc_gallery` (Stage 6 row of the mod) and the other mark defs; this look reads the
vandal set only.
