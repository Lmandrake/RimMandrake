# Flight publish baseline

Code: `src/RimMandrake/rimflow/selftest_close_remainder.py`, `src/RimMandrake/rimflow/selftest_lease.py`,
`src/RimMandrake/rimflow/selftest_maturation_dispatch.py` and `design/specs/2026-12-03-flight-publish-baseline/accept.py`.

Check `python3 design/specs/2026-12-03-flight-publish-baseline/accept.py` from the repo root.

## ACCEPTS

- A checkout of current main or a candidate fix with the publish-gate fixtures and lint data.
- The publish door's environment with a temporary dispatcher directory and a caller control DB carrying two fixture holds.
- Temporary ledgers and dispatch fixtures. The dispatch selftest uses a fake launcher and its own control store.

## DOES NOT SURVIVE

- A missing checkout input or a fixture process that cannot finish fails the check. Live games and providers are outside its scope.

## PROMISES

- **close_remainder_fixtures_pass.** The close selftest reaches its cases and enforces the remainder rule on the fixture ledger.
- **lease_fixtures_pass.** A second run's drop is refused while another run's lease is live and allowed after it lapses.
- **dispatch_fixtures_pass.** The offline-build tick reaches the Designer and intake no-launch cases even when the caller's control store carries holds on those fixture mods.
- **slot_fixture_time_budgets_pass.** The slot selftest's wait guards satisfy the time budget lint.
- **pending_messages_distinguish_absence_from_failure.** An absent journal reads as empty. An unreadable or invalid journal raises before the worker can treat it as an empty queue. The worker file passes the could-not-look lint.
