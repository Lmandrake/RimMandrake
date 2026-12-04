# Hold an outcome close during a Codex host job

Code: `src/RimMandrake/rimflow/list_effect.py` (the live-run read for the outcome tick).
Item RIMMANDRAKE_HOLD_OUTCOME_CLOSE_DURING_CODEX_HOST_RUN. Tests in
`src/RimMandrake/rimflow/selftest_codex_host_outcome_hold.py`.

## ACCEPTS

- The Workshop lane's saved sent attempt for an open item's outcome check. The host reports its unit's
  current state in the attempt receipt.

## DOES NOT SURVIVE

- Removal of the dispatcher's attempt record while its host job still runs.

## PROMISES

- **a-live-codex-host-job-holds-the-close.** A passing outcome reads `run_live` with the host unit's name.
  The tick sends no close while that unit is live, including during publication.
- **an-ended-host-receipt-releases-the-run-hold.** The tick may close on a passing outcome once the host confirms
  that the unit ended and the item has no other hold. The tick reads the host again even if the saved lane
  record still says the attempt was sent.
- **an-unmeasured-host-attempt-holds-the-close.** If a sent attempt has no current liveness reading,
  the outcome row reads `blind` and the tick sends no close.

Offline simulation uses the real outcome tick, Workshop state and host receipt reader with a fake systemd
response and a local stand-in for SSH. It observes close calls against a disposable item.
