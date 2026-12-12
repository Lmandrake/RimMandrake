# Original route and witness observations

`../collect_runtime_observers.py` reads the shipped
`RimMandrake.EnvironmentalHazards.RM_RuntimeEvidenceExports` through native
`jawa/static_call`. EnvironmentalHazards is loaded through the existing composed
Baroque Biomes package. Capture taps record actual original actors, cells, job
lifetimes and native perception. They do not order work, grant route permission,
call the witness service with a hidden target, or create successful evidence.

Live operations belong to one authorized immutable pass. Before any bridge
operation, finish the build and offline checks, land the live plan, require
`python3 src/RimMandrake/rimflow/report_cards.py live-gate LeaningScrub` to read
OPEN, and hold the named game. These commands neither acquire a game nor deploy
or stage anything. The saved family adapters own real stimuli and all cleanup.

The route subject is the original pawn's measured numeric `thingIDNumber`.
Witness subjects are comma-separated original observer numeric IDs. `--frames`
is the declared phase's measured capture bound; no example number substitutes
for that bound. The Python adapter supplies the native separator and frame
argument. Preserve the returned start state and stop the same capture:

```text
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py start --kind route --game <held-game> --subjects <original-numeric-pawn-id> --frames <declared-bound> --out <route-start.json>
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py stop --game <held-game> --state <route-start.json> --out <route-capture.json>
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py route-state --game <held-game> --subjects <original-numeric-pawn-id> --out <before-save.json>
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py start --kind witness --game <held-game> --subjects <original-observer-numeric-ids> --frames <declared-bound> --out <witness-start.json>
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py stop --game <held-game> --state <witness-start.json> --out <witness-capture.json>
```

Route reconciliation also needs independently collected per-tick native cast
records, exact job/cell/growth/damage metadata, and the two original production
state reads surrounding save/reload. Supply the decoded cast as a JSON array,
not an unparsed JSONL trace. Neither channel can fill gaps in the other:

```text
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py route-check --input <route-capture.json> --cast <decoded-native-cast.json> --metadata <independent-metadata.json> --before-save <before-save.json> --after-load <after-load.json> --out <route-verdict.json>
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py witness-check --input <witness-capture.json> --out <witness-verdict.json>
```

The two `*-check` commands only read files and can run offline. A missing or
malformed channel is UNMEASURED. Overflow, discontinuous original identity,
missing actual job endpoints or a projection inconsistent with independent
perception refuses. Every completed numerical reconciliation prints its worst
fault count, zero-fault limit and actual case count. PASS here establishes the
observation reconciliation; required original visual judgments remain separate.

Offline instrument challenge:
`python3 src/RimMandrake/LeaningScrub/selftest_runtime_observer_collection.py`.
Shipped export and direct-writer guard:
`python3 src/RimMandrake/LeaningScrub/selftest_observer_packaging.py`.
Saved original production consumers are `../home_routes_range.py`,
`../fire_accountability_range.py` and `../property_witness_protocol.py`; they
retain the full native records beside their normalized readings.
