# WB-art-mod-StarWarsRaces-20261203-003635

System: art:mod:StarWarsRaces. Worker clone: /home/mandrake/rm/runs/clones/SPECIES_HEADS_REDRAW_GREY_FOR_TINT.det (SteveDesktop).

## Members

| ticket | class | state |
|---|---|---|
| SPECIES_HEADS_REDRAW_GREY_FOR_TINT | REAL: 28 head sets (84 facings) are donor bytes; Togruta/Dathomirian heads and the montrals draw CutoutComplex with masks, not the skin shader | in progress |

## Group 1: SPECIES_HEADS_REDRAW_GREY_FOR_TINT

- Driver and outcome check: `src/RimMandrake/Utils/art/species_heads_redraw.py` (published 892b58c462); selftest
  `src/RimMandrake/Utils/art/selftest_species_heads_redraw.py`. Check red at start: 0 met, 31 unmet.
- The art queue is on Archmagi (`/mnt/d/ClaudeWork/rimmandrake/artpipe`, rm-artpiped); the driver files and reads it
  over ssh. Renders, fitted pictures and specs: `/mnt/d/ClaudeWork/rimmandrake/species_heads/` (this machine).
- Round 1: jobs `sphead_<Species>_<Variant>_v1_<facing>`, all 28 sets. Montrals north refiled as v2 (reskin validator
  refused v1 at -6% width).
- Pilot judge run `sphead_20261202_pilot`: Togruta Female0 REGEN (human nose bridge, neck stub).
- Rounds 1-4 judged (runs `sphead_20261202_r1`, `_r2`, `_r2b`, `_r3`, `_r4`, `_r4b`, `_r5`). ACCEPTed and installed:
  Bothan Male; Dathomirian F0, F1, F2, F3, M0, M1, M3; Duros F, M; Herglic; Twi'lek F/M normal and striped.
- `wire` done: the Togruta and Dathomirian head bases lose `useSkinShader false` + CutoutComplex; the montrals gene is
  colorType Skin with the skin shader; 51 colour masks retired. RimSage source: `HeadTypeDef.GetGraphic` takes
  `ShaderUtility.GetSkinShader`, and a render node with `useSkinShader` and no `shaderTypeDef` takes it too.
- Togruta Female0: ESCALATE after 3 regen rounds (face features painted finer than the skull, STYLE_OFF; canon nose).
- Driver fixes found in the run (each with a selftest): the gate before the judge, an opaque-backdrop guard, a 2 px
  spare on ratio-clamped fits (fit_head_canvas), the `--fix` text for a code-gate FLAG, the montrals head_reference
  as a {label: file} composite, and one round per head set (a v4 east never beside a v3 south).
- Live pass PASS on Steve1 (testq job J20261203T041612Z-335732, tier xenotypes, `--deploy StarWarsRaces`): Togruta and
  Dathomirian heads and the montrals draw with Custom/CutoutSkinOverride in the skin colour (difference 0.0000); no
  Player.log error names the heads, the montrals, a mask or the defs. Capture:
  `D:\ClaudeWork\rimmandrake\Transient\species_tint_20261202_201927\close_crop_job3.png`.
- 22 of 31 met. ESCALATE at the 3-round cap: Togruta F0, F1, F2, M2, M3 (face features painted finer than the skull,
  STYLE_OFF), the montrals (CANON_MISS: canon montrals taller), Gungan M. Gungan F: round 9 filed (gate flags so far).
- Fresh reads (sealed, scratch/rimmandrake/fresh_reads): fit_head_canvas FIX (a translucent tip loses alpha in
  `_place`); driver TEST GAP (no selftest drives `cmd_install`'s hash guard). Neither repair is applied.
- Next: the Conductor rules on the 7 escalations; judge Gungan F r9; apply the two fresh-read repairs, test first.
