# Production economy observation

Offline simulation: yes for the shipped capture buffer and Python packet normalization; no for loaded save/holder identity, actual job scheduling and engine event ordering, which belong to the gated live pass. The finite generator varies requested event/object capacities from 1 through 32, exact-full/overflow boundaries, active-capture replacement, stopping/restarting, invalid requests and JSON control characters. Python challenge packets vary independent item/resource snapshots, missing and duplicated events, claim due/duration changes, saved fields, bank/coat fractions, anatomical timer links, material segments and reload ticks.

Capture starts only on the investigator's explicit `Begin` call and stops on `Stop`; no game time is advanced and no gameplay field is written. Caller-selected positive capacities bound retained data; overflow marks evidence incomplete and never drops the oldest event. Actor IDs select resource holders. Existing physical items on the map and in nested holders are independently snapshotted so merged/split original arm identities are conserved rather than replaced by aggregate counts. Newly created tracked items are bounded by the same caller capacity. No scene, raid, map, save, resource or actor is created by this instrument.

The actual event taps read native split, absorb, spawn, destruction, holder transfer, body-resource growth and faction changes. Production resource hooks read completed claims, rubbing/bank debit, finite anatomical loss/restoration and actual refuel/consumption. Snapshot readers re-read the actual saved fields and material segments independently from the event log. Capture state and IDs are saved solely to link current-schema reload observations. External changes outside those event taps cause an accounting refusal; an absent or overflowing channel cannot pass. No observation of a long colony run or unsupported third-party resource mutation is claimed by offline fixtures.

During the landed live pass, use actual holder IDs read from the scene:

```
python3 src/RimMandrake/LeaningScrub/economy_capture.py begin --id CAPTURE_ID --events DECLARED_EVENTS --objects DECLARED_OBJECTS --actors HOLDER_IDS --required claims coat bank arms fuel --output BEGIN_PACKET
python3 src/RimMandrake/LeaningScrub/economy_capture.py collect --id CAPTURE_ID --output CAPTURE_PACKET
LSCRUB_ECONOMY_CAPTURE=CAPTURE_PACKET python3 src/RimMandrake/LeaningScrub/validation_economy_capture.py
```

`CAPTURE_ID`, positive bounds, actual holder ThingIDs and packet destinations are the scenario's declared inputs, not invented game names. Collection does not stage or run the scenario. For a reload-only arm, begin immediately before the save/load action, then collect and run `economy_capture.py check CAPTURE_PACKET --reload`: the capture must actually have reloaded, preserve the tick and retain the same saved IDs/material order. Smother rows report actual start, uncompressed duration, scheduled duration, due time and current proof scale; the observer never changes those clocks.
# Native compressed objects are outside the item channel

The shipped scope predicate excludes only Item defs whose loaded
`saveCompressible` flag is true. Native `MapFileCompressor` recreates these
without their original ThingID; stone chunks are the current example. The
packet declares this policy and the actual excluded definitions. They are not
promised resource identities. Selected holders, selected coat/felt products,
accepted fuel definitions and the mod's actual craft/claim/arm products must
all have identity-preserving definitions; any loaded change that makes one
compressible refuses the capture. Counts and original IDs of observed resources
remain exact. The four boolean scope regimes run the shipped predicate offline;
the parser refuses missing/altered policy and a resource named in the exclusion.

