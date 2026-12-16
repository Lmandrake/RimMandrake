# Offline whole-job routing disposition

Line: `RIMMANDRAKE_SEND_A_JOB_THAT_NEEDS_NO_SSH_GAME_OR`.
Reading: 2026-12-15. Origin read: `b4b6b4d07871031a530680652717eead2fee96c5`.

## Deciding evidence

The requested send already ran on 2026-12-01. The original command was:

```sh
python3 src/RimMandrake/rimflow/work_router.py send RIMMANDRAKE_PROVE_WHOLE_GEMINI_ROUTE_ARCHMAGI --provider gemini --brief /home/mandrake/rm/runs/conductor_jobs/router_roomy_machine/gemini-canary-brief.md
```

The original command trace records exit 0. The send receipt records:

```json
{"item":"RIMMANDRAKE_PROVE_WHOLE_GEMINI_ROUTE_ARCHMAGI","decision":"gemini_sent","host":"Archmagi","unit":"rm-gemini-job-0fc9008236074f23a10f093617faf57e","attempt":"RIMMANDRAKE_PROVE_WHOLE_GEMINI_ROUTE_ARCHMAGI-0fc9008236074f23a10f093617faf57e"}
```

The returned Gemini result names the same unit and checkout
`ac1610ca159ed40f80333064980606af51491f73`. The result records
`python3 src/RimMandrake/rimflow/selftest_whole_jobs.py`, exit 0, and three PASS readings.
`git merge-base --is-ancestor ac1610ca159ed40f80333064980606af51491f73 origin/main`
returned 0 in this disposition run.

The canary performed offline checks on Archmagi. No game, bridge or SSH work was needed by that canary.
The canary brief requested a read-only `rimflow show`; the returned result says
"Ledger and Git left untouched as instructed." This disposition interprets "needs no ledger" as
no ledger mutation in the delegated work; the historical canary did read the ledger.
The parent owned the canary close. The worker used the Gemini whole-job door, not a Claude hand launch.

## Source files

- Command trace: `/home/mandrake/rm/runs/conductor_jobs/router_roomy_machine/events.jsonl`.
- Send receipt: `/home/mandrake/rm/runs/conductor_jobs/router_roomy_machine/gemini-final-send.json`.
- Returned result: `/home/mandrake/rm/runs/conductor_jobs/router_roomy_machine/gemini-final-result.md`.
- Scope: `/home/mandrake/rm/runs/conductor_jobs/router_roomy_machine/gemini-canary-brief.md`.

A read-only Python check in this disposition run matched the completed command trace to the receipt,
required exit 0, matched the expected Gemini unit, and required the returned PASS and untouched-ledger readings.
Output: `PASS: original work_router.py send exited 0; receipt gemini_sent; matching unit and passing offline result; ledger unchanged.`

## Current regression reading

At local checkout `f3cb03a0f28ab8dbf60d67df8a0d3d351152a055`,
`python3 src/RimMandrake/rimflow/selftest_whole_jobs.py` returned 0 with 31 PASS readings.
The checkout differs from the inspected origin only in ledger events; the routing code is identical.
The suite includes measured placement, provider order, duplicate-claim prevention, queue persistence,
remote authority, whole-job pickup and result retrieval.

No new worker was started. No implementation changed. This evidence-only disposition owes no fresh code read.
