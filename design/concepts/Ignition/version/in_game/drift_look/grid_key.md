# Grid key: IGNITION_SMOKE_DRIFT_LOOK (Ignition's smoke that drifts, and the smoky-sky sign)

Item: RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL (2026-12-05).

- **Game:** ArchBig, on Ignition's small list (17 mods, with SimpleCameraSetting for zoom).
- **Save:** `C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_SMOKE_DRIFT_LOOK.rws`.
  This key is also beside the save. The Saves folder was backed up first, to
  `D:\ClaudeWork\rimmandrake\smokedrift\saves_backup_20261205_120949` (418 files).
- **Time and weather:** midday. The weather is Clear, locked by a permanent forced-weather condition. The game is paused.
- **Wind:** one steady wind toward the east (+x, to the right on screen), strength 3, on the whole map. Each row has blue
  `WIND ---> east` labels, a white title label and a sign at its top-left corner.

## The smoke colours (your pick)

- Grass fire smoke and ordinary fire smoke: mid grey (0.47, the grey of column C at your second look).
- Tar smoke: near-black at every density and at all times.

## Rows (one column, map x 70 to 129; each row is 60 x 44 cells)

| row | map z | what burns | where the plume starts |
|---|---|---|---|
| grass | 100 to 143 | a broad grass fire, lit on its west edge; it burns east, with the wind | about x 87, z 121 |
| tar | 52 to 95 | a tar smoke source (the `RM_IgnitionFixture_TarSmoke` fixture), no grass fire | about x 80, z 73 |

## What to watch

1. **Paused, at load:** the plumes show at once. The condition list at the top right shows **Smoky sky**, as vanilla
   shows a volcanic winter; its tooltip gives the share of the sky covered by smoke (about 2% here). The smoke tints the
   whole map's light a little warmer; the sign names that tint. Around the grass fire, the ground under the smoke glows
   a soft warm orange that fades smoothly away from the fire, with no steps along the cell grid.
2. **Unpause (speed 1):** the smoke drifts to the right and slowly changes shape. The grass plume is mid grey and grows
   as the fire front moves east. The tar plume stays extremely black, thick or thin.
3. **Pause again:** the smoke stops moving.

The Smoky sky sign comes on when the smoke's tint changes the map's light by a step you can just see (2% in one colour
channel), and clears when the change falls under half that step, so it does not blink at the edge.
