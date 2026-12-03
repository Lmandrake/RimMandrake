# Kind bundles in the Workshop Pipeline

Code: `src/RimMandrake/rimflow/kind_bundles.py`, `src/RimMandrake/rimflow/list_dispatch.py`,
`src/RimMandrake/rimflow/list_dispatch.json`, `src/RimMandrake/rimflow/list_home.py`,
`src/RimMandrake/rimflow/mod_work.py`, `src/RimMandrake/rimflow/codex_lane.py`,
`src/RimMandrake/rimflow/work_bundle.py`, `src/RimMandrake/rimflow/bundle_replay.py`.
Tests: `src/RimMandrake/rimflow/selftest_kind_bundles.py`.
Rule and measured starting values: [evaluation.md](evaluation.md).

## ACCEPTS

- An art ticket has a ledger home with group `art`. Its home supplies its mod when it has a mod home.
- A Tweak has ledger home `mod:<Mod>` and group `tweak`. Each ticket uses the Tweak door for its own edit, check, review and receipt.
- Existing ticket eligibility, claims, provider orders, checks, owner holds and pipe switches still apply.
- The offline replay uses the ledger as of each recorded launch and runs the same planner with the recorded time.

## DOES NOT SURVIVE

- Missing historical switch and room readings limit the replay to observed launch opportunities. It cannot measure savings in live tokens.
- A missing transcript or missing ticket boundary produces an unmeasured observation.

## PROMISES

- **install-crosses-homes-up-to-its-cap.** An OWNER event with a strictly later ledger stamp releases the matching install route. A later nanosecond stamp can distinguish events within one second. Ready installs bundle across mods, in mod order.
- **picture-work-and-unreadable-shapes-run-alone.** A move is HEAVY when its part name or route ask matches the picture-work pattern in the evaluation.
- **unreadable-shape-runs-as-heavy.** An art ticket whose shape cannot be read is HEAVY.
- **one-class-per-run.** A HEAVY ticket never shares a run. MECH fills from one mod before adding moves from other mods.
- **ready-kind-bundles-have-no-hold.** A ready singleton takes an available slot in the current tick with the shipped kind settings.
- **tweak-runs-share-one-mod-first.** A mod with multiple ready Tweaks uses T2. T3 uses one ready Tweak per mod. Tweak bundles stay offline and honor stops.
- **wrong-install-cap-fails-the-six-ticket-case.** Planting an install cap of 50 fails the same case that passes at the shipped cap.
- **kind-readings-have-ticket-boundaries.** Bundle records keep message count, context growth and weighted tokens by member when the transcript can supply both boundaries.
