# Runtime observation collection

These commands are pieces of the landed live plan, after the live gate opens. They do not stage actors or orders and do not start a live pass. The plan's holder supplies the actual pawn IDs and declared capture length. The holder keeps the same game lock throughout and stops each capture before its declared frame count overflows. A capture overflow is unreadable evidence, never a pass. Commands use `--game ArchBig`; the same commands accept ArchSmall. Steve1 and Steve2 use the test-lane submission in infrastructure/stevedesktop/RUNBOOK.md.

The native cast captures the actual pawn cells, job IDs and lifecycle events. The production route capture supplies the actual scoped job token, every-tick route frames and the production lifecycle/path-request events. The scene's independent per-tick cell/growth/damage metadata describes the observed physical hazard at each cell; `route-check` refuses a missing tick or a disagreement between that metadata, the native cast and the production capture. It never fills a missing channel from a second channel. `route-state` reads the actual saved scope before and after the scene's reload; equal invented fixture files are not live evidence.

Start route capture before the scene issues the automatic work or named expedition order:

```
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py start --kind route --game ArchBig --subjects <actual-pawn-number> --frames <declared-frames> --out design/concepts/LeaningScrub/version/evidence/runtime_observers/route.state.json
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py route-state --game ArchBig --subjects <actual-pawn-number> --out design/concepts/LeaningScrub/version/evidence/runtime_observers/route.before.json
```

After the plan's actual save/load action, take `route-state` again with `--out design/concepts/LeaningScrub/version/evidence/runtime_observers/route.after.json`. After the trip:

```
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py stop --game ArchBig --state design/concepts/LeaningScrub/version/evidence/runtime_observers/route.state.json --out design/concepts/LeaningScrub/version/evidence/runtime_observers/route.raw.json
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py route-check --input design/concepts/LeaningScrub/version/evidence/runtime_observers/route.raw.json --cast design/concepts/LeaningScrub/version/evidence/runtime_observers/route.native.json --metadata design/concepts/LeaningScrub/version/evidence/runtime_observers/route.cells.json --before-save design/concepts/LeaningScrub/version/evidence/runtime_observers/route.before.json --after-load design/concepts/LeaningScrub/version/evidence/runtime_observers/route.after.json --out design/concepts/LeaningScrub/version/evidence/runtime_observers/route.verdict.json
```

`route.cells.json` contains the actual pawn number, job identity `JobDef#loadID`, cast alias, origin (`automatic` or `ordered`), and the independent `cells`, `recalculations`, `growth` and `damage` channels. Each cell has `tick`, `[x,z]`, `hazard` and task (`travel` or `haul`). The native cast file is the generic scene writer's complete JSON record list, including its final undropped/drained close row. The scene copies those actual records without restaging or reissuing the job.

For witnesses, a separate native FireUtility tap and actual TakingEvent adapter capture the actor/source/observer positions, awake state and LOS at the act. End-of-tick frames read physical actors/trace geometry independently of the evidence service's pursuit state. Actual service contacts are captured as a separate projection. Read operations call neither `Observe` nor `Record`, create no job and grant no knowledge.

```
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py start --kind witness --game ArchBig --subjects <comma-separated-actual-observer-numbers> --frames <declared-frames> --out design/concepts/LeaningScrub/version/evidence/runtime_observers/witness.state.json
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py stop --game ArchBig --state design/concepts/LeaningScrub/version/evidence/runtime_observers/witness.state.json --out design/concepts/LeaningScrub/version/evidence/runtime_observers/witness.raw.json
python3 src/RimMandrake/LeaningScrub/collect_runtime_observers.py witness-check --input design/concepts/LeaningScrub/version/evidence/runtime_observers/witness.raw.json --out design/concepts/LeaningScrub/version/evidence/runtime_observers/witness.verdict.json
```

The offline check is `python3 src/RimMandrake/LeaningScrub/selftest_runtime_observer_collection.py`. It reads the shipped DLL's actual method metadata against native `static_call` argument arity and then supplies separate producer/cast/LOS fixtures. It refuses swapped makers, missing cells, a foreign token, a lost reload clock, false LOS, a broken predecessor, a remote identification and an incomplete capture. The existing observation readers keep their own generated corrupted-stream cases. No live reading is recorded by this offline check.
