# Ignition certificate follow-through

Item: `RIMMANDRAKE_WHEN_THE_IGNITION_CERTIFICATE_FIX_RIMMANDRAKE_FIX`.
Measured on Archmagi at 2026-12-15T22:08:27.674798-08:00.

The requested outcomes hold. The certificate-loop fix is closed at
`a0c69bcdf529d0102315feb2dd6c3165f7f04b27`, on origin/main. Ignition received a calibrated,
substantive blind judge look after that fix. The stale calibration waiters are now absent.
No repository code, control setting, game or bridge changed in this job.

## Commands and deciding output

`python3 /home/mandrake/rm/runs/conductor_jobs/a605f899f44646adba70d946081097ec/check_outcome.py` read
`/mnt/d/ClaudeWork/rimmandrake/dispatcher/waiting_starts.json` over SSH on Archmagi
and the judge records directly from origin/main. The source of the eleven exact
Lanterns target names is `coverage_calibration.py`'s `CASES`, excluding its Pyrelands case.

Before repair (exit 1):

```text
STALE FIXTURE WAITERS 10
IGNITION REAL JUDGE LOOK-Ignition-blind_round-1-1851c3 2026-12-11T07:12:12Z REFUSE passed clauses 8 refusals 1
FAIL
```

The ticket's historical eleven names had nine remaining waiters. Two were already absent:
`coverage:Lanterns_good_lanterns_tuning`, `coverage:Lanterns_good_round2_repaired`. One extra planted fixture,
`coverage:good_lanterns`, also remained. The exact before/after keys and removed
records are in `evidence.json` beside this file. `coverage:Cauldron` names a real
held design and was preserved.

`python3 /home/mandrake/rm/runs/conductor_jobs/a605f899f44646adba70d946081097ec/check_outcome.py --repair` removed only those ten confirmed fixture
waiters inside `waiting_starts.transaction`, using its existing file lock. Every
removed record had kind judge, stage coverage, work design, and no matching
production concept directory. The SHA-256 of all unrelated state was identical
before and after the transaction: `1a42be196e470af66db0fbc8dbbfa87e18f17873339fd17c7940fa16ace1e10b`. This includes
other waiting entries, granted starts, running jobs and freeze records.

After repair, the same check exited 0:

```text
STALE FIXTURE WAITERS 0 []
IGNITION REAL JUDGE LOOK-Ignition-blind_round-1-1851c3 2026-12-11T07:12:12Z REFUSE passed clauses 8 refusals 1
PASS
```

## A real judge look

`git show origin/main:design/concepts/Ignition/version/judge_looks/verdicts.jsonl`
contains `LOOK-Ignition-blind_round-1-1851c3` at 2026-12-11T07:12:12Z, on
`b8587e7953d762bcdee584a7555316652b188759`. `git merge-base --is-ancestor`
confirmed the certificate fix precedes that build and both are on origin/main.
The record is CALIBRATED, has a given packet and returned verdict, and identifies
judge session `be8d8d0f-6e13-4624-971f-72e4835f01af`. Eight clauses passed;
`ash_storm` was refused with a measured upwind-edge burial defect and a concrete
repair. The calibrated verdict records completed judging.
The ticket asks for a real look; a passing mod verdict is outside this ticket.

## Scope and repeatability

`./pipe settings router.waiting_starts` on Archmagi read false, revision 1192,
act ct_000931, before the repair; the job did not change that setting. The existing
calibration/queue policy was left alone. This job repairs stale operational records,
so the repository's fresh-code-reader requirement does not apply. Future coverage
calibrations and router enablement were not exercised. To recheck, rerun the
acceptance command above; the full one-off measurements and checker are at
`/home/mandrake/rm/runs/conductor_jobs/a605f899f44646adba70d946081097ec/evidence.json` and `/home/mandrake/rm/runs/conductor_jobs/a605f899f44646adba70d946081097ec/check_outcome.py`.
