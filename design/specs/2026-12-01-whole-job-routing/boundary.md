# Whole-job routing

Code: `src/RimMandrake/rimflow/work_router.py`, `src/RimMandrake/rimflow/whole_jobs.py`,
`src/RimMandrake/rimflow/codex_lane.py`, `src/RimMandrake/Utils/maturation_now.py`,
`src/RimMandrake/Utils/maturation_nonmod.py`, `src/RimMandrake/Utils/maturation_trend.py`.

## Accepts

An open offline ledger item, Codex or Gemini, an optional brief file and an optional pinned host.
Archmagi owns the Workshop send lock and records the attempt before transport. Each host measures its
load, clone room and provider tools. The selected host checks admission again. The Codex account gate
stays with the Workshop lane. An explicit Gemini send uses the existing named-job authority and sign-in.
A job finishes by its own published result or the runner's returned work.

The page reads unit starts and job receipts from both machines. An ended job has a time from its
receipt or unit. The graph counts a ticket once per sample and puts the live job's provider and
machine beside the work-in-hand reading.

## Failures outside the boundary

A missing provider login or an unread host may leave no available route. An unread launch receipt
holds its claim until the host reports what happened. If a manually launched legacy job left neither
a receipt nor a current unit, its exact span may be unreadable. The page reports failed host reads.

## PROMISES

- **whole_send_uses_measured_room_and_ticket_order.** An open Codex-ordered item with a non-selftest
  check reaches the whole runner. An over-line host, missing tools, a conflicting order, a stop or
  an existing claim keeps it from starting there.
- **an_uncertain_send_keeps_one_claim.** Losing the launch reply leaves the attempt claimed. A definite
  refusal permits a later attempt. Another start cannot replace a possibly live attempt.
- **whole_jobs_appear_in_work_in_hand.** A provider job appears on the Maturation page and in the
  tickets-by-hour reading with the job's item, provider and host. The graph's work count uses each
  measured span once per ticket. A failed host read is visible.

- **owner_hold_requires_mod_home_or_path.** The two December evening tickets that mention FlowWorks in passing clear the FlowWorks hold check. Its mod home or a path in its mod folders still binds, including on a ticket with a pipeline home.

## LIMITS

Use the existing load line and clone pool admission. Load above the line caused false reds and memory
failures on Archmagi at 37 to 50 on 14 cores on November 29. Four large clones filled SteveDesktop's
disk on November 30. The service carries the host's configured pool and check settings. SteveDesktop's
80 GiB work disk needs the local settings named in `infrastructure/stevedesktop/testcentre_env.sh`.
The provider guard is in the Conductor jobs boundary.
