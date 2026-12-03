# WB-art-mod-StarWarsRaces-20261203-003635

System: art:mod:StarWarsRaces. Worker clone: /home/mandrake/rm/runs/clones/SPECIES_HEADS_REDRAW_GREY_FOR_TINT.det (SteveDesktop).

## Members

| ticket | class | state |
|---|---|---|
| SPECIES_HEADS_REDRAW_GREY_FOR_TINT | REAL: 28 head sets (84 facings) are donor bytes; Togruta/Dathomirian heads and the montrals draw CutoutComplex with masks, not the skin shader | closed at efbbb0fe23 (check 31/31 met); remainder RIMMANDRAKE_REDRAW_MONTRALS_TALLER_CANON_HEIGHT |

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
- Restart 1 (2026-12-02 evening): the two fresh-read repairs were already on main (77010799 alpha paste, 1e38c1a0 stale
  spec). That 1e38c1a0 repair named the spec path `p`, which the grey loop rebinds: `spec` wrote the spec JSON over the
  north render (Gungan F r9). Fixed test-first at ac1eea8e0e; its fresh read added a test (8d5ab58663).
- gen_races_mod.py keeps the skin-shader bases, the montrals gene and the redrawn pictures on a re-run (1ae0b12201,
  selftest_gen_races_skin_heads).
- The judge rulings (OWNER-seat note 2026-12-03T05:27:35Z) installed through the new `install --ruled SUBJECT=JOB
  --ruling REF` (guard: the spec was fitted from the ruled job; the judge ruled on the job's renders; it writes a delegated verdict file of decision RULED, which art_guard needs and check reads): Togruta F0 r3,
  F1 r4, F2 r3, M2 r2, M3 r3, montrals r7, Gungan M r8 (r4 fails the fit gate). `check` counts a ruled install by its
  art-ledger live event. Dathomirian F2's r4 ACCEPT had no delegated file (run sphead_20261202_r4 cut short); written
  from its decision record with runner.write_delegated, then installed through the hash guard.
- Gungan F: r9 REGEN; a judge (rm-judge) ruled r4, then r6, but both fail the fit gate; rounds 10-11 filed (short
  stalks); a fresh judge ruled INSTALL r10; installed. Check: 31 met, 0 unmet, exit 0.
- Not re-run live: the Steve1 pass reads the skin shader on these slots (defs unchanged); the new bytes are greyscale
  (check, chroma) at the same paths.
