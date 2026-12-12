# BOUNDARY: art install reads recorded state beside physical bytes

Code: `src/RimMandrake/Utils/art/artledger.py` (`install`) and
`src/RimMandrake/Utils/art/selftest_art_install_recorded_state.py` (explicit promise suites).
Tests: `src/RimMandrake/Utils/art/selftest_art_install_recorded_state.py`.

## ACCEPTS

An authorized install of identical physical bytes with no live entry records the
first live event. An identical recorded live picture remains an idempotent call.
A tracked absent slot can restore the exact picture explicitly retired by the
latest mechanical retirement. Other install guards still apply.

## DOES NOT SURVIVE

Concurrent raw texture writes are outside this writer's atomic operation.
A torn ledger requires ledger repair before an install.

## PROMISES

- **exact-live-rehydration-keeps-the-record.** An absent untracked path may recover the exact live SHA in the folded ledger atomically. No new live event or owner selection is invented. Tracked sparse absence and different incoming pictures remain refused.

- **first-install-records-identical-bytes.** An authorized first install records `prev: null`, even when identical bytes already occupy the destination.
- **recorded-match-stays-idempotent.** A repeated recorded install writes no extra events. Dry runs write no files or events.
- **recorded-physical-drift-refuses.** Present bytes that disagree with the recorded live picture refuse installation before any write. Identical incoming physical bytes cannot adopt drift.
- **mechanical-retirement-restores-exact-picture.** A tracked absent slot restores when its latest retirement has a valid mechanical reason, no owner authority, and the incoming SHA matches `prev`.
- **unknown-absence-stays-refused.** Tracked absence without that exact retirement, a different incoming picture, an owner retirement, and an invalid mechanical tag remain refused.
- **normal-art-guards-remain.** Missing authorization, a ban, a purge, a rejection and displacement of a protected keep still refuse before writes.
- **publication-chain-stays-valid.** The first installation and explicit retire/restore transitions form authorized chains accepted by the existing art publication guard.

## SITUATIONS

The temporary-repository sweep varies physical presence and SHA, tracked state,
current live state, latest retirement reason and authority, incoming SHA, dry run,
and rejection or keep protections. Each case invokes the real install writer.
The sweep checks refused calls for unchanged texture and ledger bytes.
The sweep generates no artwork for the repository and uses no real ledger files.
