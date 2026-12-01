# Router invariants

Apply safety checks at pickup, including retries and every member of a bundle.
Compare opportunity and outcome separately in replay. A queue can be empty because the
source was unreadable, because work was ineligible, or because everything eligible ran.

| Invariant | Observable check | Source |
| --- | --- | --- |
| Provider order binds every starter. | When an owner order is effective before pickup, the attempt's provider matches the order. A lander uses its result's route authority for the named ticket. Codex-first is a preference on unordered work. An explicit exception must carry the owner's authority and its scope. | `0513dd6254`, `start_check.py`, Fable reading §3 step 1 and §5 |
| Owner holds, pauses, pipe off and account lines gate starts. | Every pickup reads the effective control and plan state. A release or line move changes later admission. A prior writing stop retains its disposition. A short-window, reserve or host refusal is visible. | `CLAUDE.md` §§Owner hold, Stops that the work did not cause, A stage is a report card, Work Router design §Allowance |
| One driver holds each game. | For each game, at most one confirmed active process holds it. An unread lock keeps the start pending. A dead holder releases that process's lock. An owner hold has its own authority and lifetime. | `CLAUDE.md` §§There are several live games, The bridge is passed through one file |
| Use measurable capacity that would expire. | At reset collect erased points for that pool. If a compatible, backfilled job could have used the room within the observed time and limits, produce its lost opportunity and reason. Keep each pool's units distinct and retain the owner's reserve. | Owner's Dec 1 burn card in `list_dispatch.json`, Work Router design §§Decision order, Allowance, account plan Burn Mode |
| Every scope stop has host evidence. | Each configured machine returns an explicit result. Transport failure or a lost reply leaves COULD NOT LOOK. A stop receipt and a run-end receipt answer different questions. A writing stop may leave a run saving. | `0513dd6254`, `ct_000415`, run-on-Steve boundary, `control.stop_then` |
| Unknown stays visible. | The page shows each unread input and its cause. Old percentages can be shown with their age and last-known status. Usable room or an empty count requires a usable observation. | `CLAUDE.md` §Facts you cannot guess, Work Router boundary, `instrument_traps.md` §Unread is not empty |
| A continuously eligible ticket gets a turn when fitting capacity recurs. | Measure the time from readiness to pickup. When an earlier ticket stays eligible across repeated admission opportunities, record the priority, gate, claim or next actor that accounts for the wait. Permanent holds and resource outages remove the opportunity. | Work Router design §Decision order, `list_dispatch.json` `_max_live_doc`, simulation census rank 2 |
| Start only for a remaining act with room to do it. | A passed outcome closes through the existing closure path. A live stop or unconfirmed attempt keeps the work pending. A continuation retains the remaining act and its session restrictions. | Owner's Dec 1 12:10 instruction, `CLAUDE.md` §§A stage is a report card, Stops that the work did not cause |
| The page matches the decision evidence. | Each route names its provider, host and account or its missing input. A suggestion and a confirmed start have distinguishable receipts. Last-contact age and wait causes remain visible while the page refreshes. | Work Router design §§The small page, Claims, apply and failure, Fable reading §3 step 3 |

A line limits admissions and the account actuator's drain. An owner's spend, a wrong
meter or work already in flight can still consume protected points. The replay measures
that exposure independently of the admission verdict. None of the safety checks imply
a guaranteed time to finish in an externally unavailable window.
