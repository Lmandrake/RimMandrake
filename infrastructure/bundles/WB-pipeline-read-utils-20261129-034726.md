# WB-pipeline-read-utils-20261129-034726: state

Five fresh-reader tickets, 13 files. Each file is read once on origin/main bytes; one mark-clean or flag covers every
ticket that names the file.

## Done

| ticket | outcome | commit |
|---|---|---|
| RIMMANDRAKE_READ_FIX_5FFA7DC502_WITH_FRESH_EYES | closed: selftest_ingame_visit_owed.py nothing significant, mark-clean | 3946eb3747 |

Also marked clean (ticket AD621563CF, half): `src/RimMandrake/Utils/selftest_chain_rows_left_table.py`. Its fixtures
and run PASS. Polish, no ticket: the check walks only the top level of `src/RimMandrake/<Mod>/`. FlowWorks has 60
chains in `northstar/`; measured 0 reached scene rows there today.

## In hand

Four fresh Opus readers (rm-builder, read-only) read: mapgen_v0 + Cauldron + old-biome check (12BAEA4AFA); flyer
flutter/gate + Contagion fauna xml (3D27AE3A0D); Pyrelands/validation.py (AD621563CF); modset_builder + its mods-tier
selftest (EF1B3319B9). This worker marks or flags each file and closes each ticket from their findings.

## Next

On a restart: run `fresh_reader.py holds` for each open ticket; read again only the files that still read DIRTY.
