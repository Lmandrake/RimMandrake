# RIMMANDRAKE_ASK_KEPT_FLIGHT_FRAMES_REPLACE_BY_BODY_LOCK

## question for the owner

Five flyers fly on flight frames that he kept, and those frames fail his own rule of 2026-10-20 ("Their bodies should
be kept static while the wings flap."). For four of them, a body-locked cut-out of his kept grounded static is built.
Each cut-out passes every gate, and a fresh Opus judge passed every facing. Replacing a kept picture is his act, so
`art.py install` refused.

- **Neebray**: the kept frames are the donor's flat cartoon (dark red body, flat grey fins, yellow dot eyes). His kept
  static is a painted red fish with blue membrane fins. The cut-out flies that painted Neebray.
- **PekoPeko male**: the kept frames are the donor's flat cartoon, except kept east frame 1, which is a 512 px painted
  phoenix, a different bird from the male static. The cut-out flies the male static (the cartoon look he kept on the
  ground).
- **Convor male and Convor female**: the kept frames are the donor's flat cartoon (plain tan and brown, black outline,
  thin straight tail). His kept statics are painted owls with a curled, ringed tail. The cut-out flies those painted
  owls. Their folded wings open and close by scale about the shoulder. No wing rotates, because any rotation bared an
  unpainted flank, so the beat is smaller than the cartoon's.
- **Beldon female (BeldonC)**: no cut-out. His kept static is the donor cartoon, whose north and south draw no fin to
  beat. The kept flip-book has the same outline in all 3 frames (0 alpha pixels differ): only the surface shimmer
  changes, so nothing beats. On 2026-10-07 he wrote on this keep: "This is a tricky one. Please regenerate the Canon
  creature based on the current donor art. I know it's low quality..." The male Beldon set is body-locked.

Pictures (for each facing, the kept frames above and the cut-out below), committed in
`design/RimMandrake/flyer_kept_vs_cutout/`:
- `Neebray_kept_vs_cutout.png`, `PekoPeko_m_kept_vs_cutout.png`, `Convor_kept_vs_cutout.png`,
  `Convor_f_kept_vs_cutout.png`
- `BeldonC_kept_vs_male_set.png`: the male Beldon set at left, then the 3 kept BeldonC frames.

The choice, per creature:
- **Install the cut-out** (recommended for Neebray, PekoPeko male, Convor and Convor_f: his rule, his kept static, a
  fresh judge's pass). The cut-out replaces the kept frames. The old frames stay in the art store (`art.py variants`).
- **Keep the kept frames.** Then the creature is recorded as an exception that he ruled (as `flyer_gate.WHOLE_BODY`
  records Skinflap), and the plan stops sending it to tier 1.
- For BeldonC only: **keep as a ruled exception** (the obvious answer: he kept it), or **regenerate the canon
  creature** as he asked on 2026-10-07. A regeneration is new art (a body master and fin layers), not a cut-out.

Evidence against the obvious answer (keep what he kept): the frames fail his own rule. For Neebray, PekoPeko male and
both Convors, the kept frames are not the creature he kept on the ground.

Judge records: `infrastructure/state/delegated/2026-12-05/FLYER_TIER_ONE_REBUILD_REDO_ROWS_FIRST__cutouts__r1.json`
(Neebray, PekoPeko male, Convor east, Convor_f east and north), `__r3.json` (Convor south and north), `__r4.json`
(Convor_f south).

## on his answer

For each set he picks: build the frames with `python3 src/RimMandrake/Utils/art/flyer_cutout.py build
src/RimMandrake/Utils/art/flyer_cutout_sets/<Set>.json --out <dir>`. Neebray, Convor and Convor_f re-bake from the
`source` that each config records. PekoPeko_m needs `--src` with its padded seed; the judged frames and the seed are
in `D:\ClaudeWork\rimmandrake\flyer_t1\PekoPeko_m\` on SteveDesktop. Copy the frames into the clone. Then, for each
frame, run `python3 src/RimMandrake/Utils/art/art.py install src/RimStarWars/SWBestiary
swanimals/<Folder>/<prefix><n>_<facing>.png --file <frame> --owner-said "<his words>"`. Then add the DEF_SETS row in
`flyer_gate.py` (`RSW_Neebray`; `RSW_PekoPeko` already lists PekoPeko_m; `RSW_Convor`: Convor and Convor_f). Set
the def's `flyingAnimationDrawSize` to the pad factor, as a multiplier (Neebray 1.15625; Convor and Convor_f 1.21875;
PekoPeko_m 1.0625), and run `flyer_stage_colours.py`. Run `flyer_gate.py flipbook <Set>` on the
installed frames (exit 0), then `flyer_gate.py refresh`.

Never live-test or capture flight.

## What the card said

<!-- answered 2026-12-06T17:11:27Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** The female Beldon (the gas-bag flyer) has its own three kept flight frames, which you called horrible, while the male Beldon set looks good. You said a gas cloud needs no male and female. Replacing a picture you kept is your act, so I ask. (Hard to read? Type STE, Binding or Both for a rewrite.) What should the female Beldon fly on?
**Picked:** Use the male set (Recommended)
**Its description:** Why: one creature, one look. The female flies and stands on the male pictures; no new art, done today. Costs: your kept female pictures leave the game (they stay in the art store). Recommended: the male set is the one you call good.
**Other options:** Redraw a female set · Leave as it is
