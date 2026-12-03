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
- Next: spec + judge all round-1 sets (run `sphead_20261202_r1`), refile REGENs with `file --round 2 --from-run`,
  install ACCEPTs (`install --run-id`), then `wire`, then the live look.
