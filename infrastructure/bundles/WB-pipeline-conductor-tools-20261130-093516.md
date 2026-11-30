# WB-pipeline-conductor-tools-20261130-093516 (onboarding of pipeline:conductor-tools), state

Done. Nothing is next.

| member | outcome | commit |
|---|---|---|
| RIMMANDRAKE_OFFER_EARLY_LOOK_ON_VISUAL_MODS_HE_MAY_SKIP | closed, done already (a Conductor detached run on Archmagi landed it while this bundle built a twin; the twin was discarded unlanded) | 4e14afb86c, 97d996f1a6 |

Found and fixed with no ticket of its own: the cause of the duplicate work. A launched run's lease lapses at 45 min and its
record is on its own machine, so this bundle took a ticket that a live Archmagi run held. `work_bundle.lease_hold` now
holds such a ticket until the run's end note (8f53feb940; test `t_a_lapsed_run_lease_holds_its_ticket`, red on the base).
Polish: b309171756. Lesson: `infrastructure/state/lessons/20261130T104624Z-BENCH-launched-detached-run-never-renews-its.md`.
