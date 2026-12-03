# Workshop bundle replay for December 2, 2026

The Archmagi bundle store recorded 13 art bundle starts between 12:45 and 17:42 PST. The 13 bundles held 22 distinct tickets, with a median size of 1 and a maximum of 4. The store also held 18 launch refusals with no run unit. The clone disk floor accounted for 13 and the account gate for 5. No Tweak bundle had started.

The replay used the ledger as of each of those 13 starts, one slot at its recorded time and the shipped kind settings. It ran `list_dispatch.decide` with a fake clock. The replay selected 13 HEAVY singletons. Five of those tickets were among the 22 actual members. Eight came from the waiting backlog. Earlier HEAVY tickets used those available slots.

| PST | Recorded home | Actual size | Replay class and size |
|---|---|---:|---|
| 12:45 | SWBestiary | 4 | HEAVY 1 |
| 12:46 | Stillsand | 3 | HEAVY 1 |
| 14:04 | UtinniPatches | 3 | HEAVY 1 |
| 14:05 | FeverWood | 2 | HEAVY 1 |
| 14:36 | LeaningScrub | 2 | HEAVY 1 |
| 14:37 | Contagion | 1 | HEAVY 1 |
| 14:38 | Cuisine | 1 | HEAVY 1 |
| 14:55 | SleepingIce | 1 | HEAVY 1 |
| 15:24 | Graffiti | 1 | HEAVY 1 |
| 16:36 | StarWarsRaces | 1 | HEAVY 1 |
| 16:38 | TheRot | 1 | HEAVY 1 |
| 16:39 | TileFeatures | 1 | HEAVY 1 |
| 17:42 | WeepingStones | 1 | HEAVY 1 |

The bundle store supplied the launch times and actual members. The historical per-tick room, switch and check readings were unavailable. The replay models a failed outcome check for an open candidate with a check and respects the parks, routes and leases in the ledger prefix. These figures compare membership under the observed launch opportunities. They provide no estimate of throughput or token savings.

```sh
python3 src/RimMandrake/rimflow/bundle_replay.py --kind --day 2026-12-02 \
  --bundle-dir /mnt/d/ClaudeWork/rimmandrake/dispatcher/work_bundle/bundles
test -f src/RimMandrake/rimflow/selftest_kind_bundles.py && python3 src/RimMandrake/rimflow/selftest_kind_bundles.py
python3 src/RimMandrake/rimflow/selftest_kind_bundles.py --plant-wrong-cap
```

The offline test passed at the shipped caps. The planted cap of 50 made the six-install case fail with one run of six.

## First live readings

Live per-ticket readings are UNMEASURED at publication. The Work Bundle record captures main-thread messages, input context growth and weighted tokens between each ticket's start and end. A restart has its own measurement segment. Missing transcript boundaries stay UNMEASURED. The sample covers the first three INSTALL, MECH and Tweak bundles, with separate first-three samples for T2 and T3. Run `python3 src/RimMandrake/rimflow/work_bundle.py samples` with the running lane's bundle store to read those records.

Use the per-ticket messages and growth to recompute the install carry threshold in the evaluation. Read the first week of arrivals before considering a hold. The T2 and T3 readings show weighted tokens per Tweak and context growth as each mod enters the run.
