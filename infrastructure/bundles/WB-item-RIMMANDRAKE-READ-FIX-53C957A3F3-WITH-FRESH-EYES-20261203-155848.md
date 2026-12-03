# WB-item-RIMMANDRAKE-READ-FIX-53C957A3F3-WITH-FRESH-EYES-20261203-155848

One member, `RIMMANDRAKE_READ_FIX_53C957A3F3_WITH_FRESH_EYES`. State: work done, ticket closing.

| part | commit | reading |
|---|---|---|
| test gap (ID and kind halves of step 1, spawn's `id` key) and polish | `67923d9fe5a1` | 3 planted faults green before, red after |
| sealed read of that: volley wait search skipped a window (fixed, proof FLAGGED), selectedCount test gap | `103f2fc24081` | selftest PASS |
| live: proof spawned on rock, volley never fired; now clears its plot | `a83c7f2bbd62` | 2 cases red then green; live 5/5, ArchSmall, tier beastmechanics |
| sealed read of that: extra-row test gap | `bf6be2c2ce6` | selftest PASS; `fresh_reader.py holds` exit 0 |

Not run: step 5 of the proof (`--drop-map`), unchanged by this work.
