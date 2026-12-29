> HISTORY: retired era, see design/RimMandrake/retired_eras_index_2026-11-18.md. This file's mentions of Relentless, Artisan, Whittle, FOUNDRY, RimPulse or rimflow v3 are history (that machinery no longer runs); the rest is as current as its own status says.

# RimFlow v3 — the integrator layer (design of record, 2026-10-26)

Status: **DESIGN, approved to build.** Owner, 2026-10-26 22:2x PDT: *"Ok, we ARE going to build this, I just wanted
that review. For now, document all of this as RimFlow v3, then handoff to preserve context."*
Baseline it replaces: git tag `system-baseline-two-seat-2026-10-26`
(`design/RimMandrake/baseline_two_seat_system_2026-10-26.md`). Role diagram (the owner's view):
https://claude.ai/artifact/8dMLHJKVSRd1ci4psfaP4a — source copy `design/RimMandrake/dispatcher_roles.html`.
Responsibilities, metrics per role, the gap check, and the review of his north-star checks-and-balances proposal:
`design/RimMandrake/role_responsibilities_2026-10-26.md`.

## 1. The problem, in his words

> *"Bench and foundry aren't the problem. It's that I am the integrator. I alone hold the weekly goals. The sense
> of progress. The recognition that tickets aren't being closed fast enough or that repeat errors re being made.
> … So there's a layer of supervision missing."* (2026-10-26; full brief verbatim:
> `design/RimMandrake/csuite_brief_2026-10-26.md`)

Measured (cite; all 2026-10-26/27):
- ~40% of his messages just keep the machine moving (~31/day) — `D:\ClaudeWork\rimmandrake\orch_record\friction_census.md`.
- 27.5% of his 2,114 messages (10-02..10-27) signal a failure: broken/stale 13.5%, repeat 9.4%, should-know 6.1%,
  obvious fix 3.4%, ceremony 2.1%, slow 1.8%; all but "slow" rising — `D:\ClaudeWork\rimmandrake\csuite\frustration_census.md`.
- Instruments exist for 13 of his 19 questions, but nothing reads and acts on them: scratch reaper dry-run for 8 days
  (240 GB), 98.8% of closes with no verify level, 123 "doing" items with no lease, a TPS "collapse" recorded unread
  and then found to be a non-like-for-like comparison — `D:\ClaudeWork\rimmandrake\csuite\evidence.md`.
- Makers grading themselves fail: every independent review on 10-26 found real defects in work its author marked
  clean (leftovers: 162 of 704 "unused" pictures were in use; X-ban: a delete could skip its ban; a builder lowered its
  own recall bar 0.9→0.8). FlowWorks reviews: 0 defects in 2,744 self-reviews; 13 this week once independent.
- Since 10-26 00:00, **70% of 1,016 commits touched only process/ledger/design/tools** — above the 61% that triggered
  redesign #4 on 08-27. The design must cut process share, not add to it.

## 2. The roles (final names, owner rulings 2026-10-26)

| Role | Job (one function, no overlap) | Runs | Helpers | Decides alone | Never |
|---|---|---|---|---|---|
| **Lukas** | vision and taste; sets direction with the Conductor, back and forth | whenever | — | vision, taste, focus mods, freezes, his own rulings | — |
| **Conductor** | the one he talks to; morphs to his need. Sets the overall goals (from his vision, back and forth with him) that drive the Producer, and is the one channel up: every role's questions and status flow to it and it brings them to him. *Quick mode* (phone): a standing Remote Control window, fresh after each goodbye (light close-out, then a Dispatcher restart), answers from the metrics pack, turns his words into Dispatcher instructions. *Session mode* (he sits down): the workshop — design, hardest bugs, live testing with him (absorbs Bench) | every message / while he's there | session only: design · builder · live-test | what reaches him, when, in what form | answer from memory instead of the numbers; exempt its own builds from Arbiter/Auditor |
| **Producer** | *what and when*: turns the Conductor's goals into the plan and tickets; critical path, scenarios written before building, idea bank; drafts the replan (a cut list) when Operations' forecast misses | daily list, weekly plan, on plan-step failure or a forecast miss | none | work order, focus WIP cap | grade its own plan's work |
| **Arbiter** | *good enough*: rules whether a feature is good enough to count as done, weighing ALL the evidence: offline tests, online/live tests, code reviews and user feedback (the north star is one method of gathering evidence, not the whole bar; takes his north-star calls) | when a feature claims done | judge helpers that never built it | pass/fail with evidence | care about the schedule; limits on what it may rule alone: his proposal under review (§6) |
| **Auditor** | *"are you sure?"*: samples closed work and the Arbiter's passes; repeat-error → enforced rule; weekly fold of the lessons inbox into skills (owner 2026-10-29) | daily (Mon weekly pass): a no-AI pre-screen of every close, then risk-ranked re-checks, no count cap (`roles/auditor.md`, RIMFLOW_AUDITOR_RETHINK_DAILY_CAP) | re-check helpers | file tickets/rules | close or accept anything |
| **Innovator** | *"what could be much better?"*: **real innovation, not optimization** (owner, 2026-10-27): redesigns of agents, new game concepts, new mods or mod merges, new opportunities; optimization stays with its owners (Producer: plan; Operations: hardware, environment, accounts; FOUNDRY: sub-component behaviour). Keeps the innovations list `old-designs:design/RimMandrake/innovations.md` (proposed / accepted / running / killed / adopted) | trials 2×/week, game review weekly | trial helpers | proposals only until it proves itself (§3); then reversible agent/opportunity trials | apply anything unasked while on probation; a new concept, mod, bar or the vision (→ him) |
| **Operations** | keeps it running (stuck processes, stale helpers, disk, git, reboots, game speed) and efficient (daily economy pass: the only AI that analyses token burn on every account incl. Codex - rates, surprising bleeds, trends, forecast vs plan, and unused quota at reset counted as waste - test hours that catch nothing, art redraw loops, his attention on ceremony) | 2×/day + alarms | small fix helpers | anything already ruled; resource budgets | touch the game while he plays; lower a test bar |
| **Dispatcher** | a program, not an AI: wakes a stalled builder, hands it the next ticket, checks it happened, retries, records; enforces token caps/budgets and picks the account new work runs on before releasing it | every 2 min | — | nothing (follows plan + rules) | — |
| **Foundry** | the one autonomous builder | continuous, fed by the Dispatcher | builder · fixer · live-test | — | — |

Flow (owner, 2026-10-27, ledger note on `V3_ROLES_BUILD_EIGHT_CHAIRS_ONE_TABLE`): *"Lukas and Conductur interact back
and forth. Conductor sets overall goals that drive the Producer. And as the system produces the game, questions and
status flows back to Conductor and then to the human."* Picture of record: `design/RimMandrake/dispatcher_flows.svg`
(direction and work flow down: Mandrake → Conductor → Producer → Dispatcher → builders; questions, status and evidence
flow up to the Conductor, and only the Conductor talks to him).

Rulings behind the names (owner, 2026-10-26, at the bench): *"The one I talk to should be called the Conductor."* ·
*"I would want something to make north star calls. I only own that now because I'm the integrator, and I don't want
to be."* · *"Rename Test Economist as just Economist … Operation Steward should just be calls Operations."* (the
Economist was then merged into Operations on Bench's recommendation, split trigger in §5) · *"Instead of Inspector,
how about Auditor? And instead of Judge, let's go Arbiter."* · *"I'm not sure Bench and Conductor are different. They
could likely be collapsed to leave a single consumate builder, and Conductor can morph with me to whatever I
interactively need."* · the Innovator: *"where is the Innovator? The one who asks, 'What could we be doing much
better? What experiments could we be running to improve not just the product but the process?' … One could even
imagine a version of this for the game design itself."*

Separation of duties kept on purpose (pushback accepted by the owner's follow-ups):
- **Producer ≠ Arbiter** — the one that wants a date must not own the bar.
- **Arbiter ≠ Auditor** — the Arbiter says yes; the Auditor checks the yeses. Merging leaves the most powerful seat
  unaudited. (Lighter variant if wanted: Auditor = weekly sample of Arbiter passes against his later verdicts.)

## 3. Who decides when each runs

No AI wakes itself. The Dispatcher runs every role from **one schedule file**; agents may *request* a run by ticket.
Triggers: his message (Conductor) · clock (Operations, Producer, Auditor, Innovator) · events (feature claims done →
Arbiter; alarm → Operations; plan step fails → Producer). Token duties split by kind (owner, 2026-10-27): the Dispatcher (a program) enforces caps mechanically,
throttling in a fixed order - Innovator pauses first → Auditor weekly sample → Producer weekly → Arbiter batches daily →
Operations alarms only; Conductor never - and picks the account before releasing work. Operations is the only AI that
analyses burn (rates, bleeds, trends, forecast vs plan); when a forecast misses, the Producer drafts the replan (a cut
list) and the Conductor brings that trade-off to him to decide together. The Conductor has no closed sources (owner, 2026-10-31: *"Conductor accesses everything."*). Every other role is token-blind: caps are
enforced around it and its instructions forbid token talk and token-saving judgment. Guards: quota unused at reset is
waste like running dry, and a no-AI check flags token talk in the blind roles' reports. He sets the starting file; Operations' economy pass may propose cadence
changes as experiments judged on their metric; reversible ones apply and the Conductor reports them; silencing a role
goes to him. **The Innovator asks first until it proves itself** (owner, 2026-10-27: *"Ask first until it proves
itself"*): every change it wants is a proposal through the Conductor to him. It has proved itself (a starting rule
he can change) when at least 3 innovations he accepted reach `adopted` on `old-designs:design/RimMandrake/innovations.md` and no
trial of its own ended `revert-failed` or was reverted for a guard breach in the last 30 days; then the rule above
applies to its reversible agent and opportunity trials. A `revert-failed`, or his word, returns it to asking first;
game concepts, mods and merges are always his.

**The Dispatcher measures; Operations analyses.** The schedule's `measure` list holds the no-AI instruments the
Dispatcher runs; the first is `ops_watch` (`src/RimMandrake/Utils/ops_watch.py`, every 15 min from
`rm-ops-watch.timer`). It gathers every KPI family into append-only series, raises the Andon flags (band, run,
silent, target) and files one alarm item per NEW crossing; that filing is the "alarm → Operations" trigger above. His
words, 2026-10-27 (ledger OWNER note 05:59:41Z): *"Ops can analyze it anytime needed. ... It should just have those
things automatically gathered for it, so it's not constantly burning tokens gathering it all up for every question
considered."* The Operations agent reads the digest and never re-gathers. Detail: responsibilities doc §Operations.

### 3.1 Expiry: every clone a helper makes is reclaimable (owner order, 2026-10-31)

Clones and session dirs are capacity, not housekeeping: each helper makes them, nobody tidied them, and 300 GB piled up
while the old reaper ran and freed nothing. Expiry is a stated part of the operating design, Operations owns it, and
fan-out depends on it.

- **What runs.** `src/RimMandrake/Utils/scratch_reap.py`, from the dispatch clone so it never touches foundry:
  `rm-scratch-reap.timer` hourly, and `rm-scratch-pressure.timer` every 10 minutes, which starts a run when the root disk
  drops under its line. Niced to idle IO. A clone is judged on its own; one live clone never holds a whole session dir.
- **What it never touches.** A live session's dir (process, cwd, open files, fresh transcript), anything younger than the
  expiry age, the seat clones, arena, arena-vet, the replay root, store.git and anything a live clone borrows through
  alternates, canonical saves. Unreadable state means skip and report.
- **Unique work.** Unpushed commits or dirty files go to a restore-tested bundle under the `leftovers` archive before the
  delete, loudly, and appear in his delegated digest (`delegation_policy.md` section 2.2).
- **What proves it.** `~/.local/state/rm-scratch-reap/last_run.json` carries `last_ok_epoch`. `ops_watch` reads it as
  `disk.scratch_ok_age_h`; over 3 h, or a missing record, files `OPS_SCRATCH_EXPIRY_RESTORE` to Operations. A failed unit
  alarms through `signal_watch` in the Dispatcher tick.
- **What it asks of a builder.** Make clones under a scratch root (`scratch_clone.py`), push or leave work bundleable, and
  never put a keeper in one. A new root, or a tool that makes clones anywhere else, is added to the expiry's roots in the
  same change, or it is a leak. The replay root is the open example.

## 4. Three competing shapes (from the design pass; GPT arbiter's survivors)

Five designs went in (Rounds, COO, Producer, Board, Inspector General —
`design/RimMandrake/csuite_design_2026-10-26.md` S2.5); both GPT teardowns killed the pure watchers (Rounds, Board):
they show the problem and leave him as dispatcher. Survivors differ in which role leads:
1. **Run it** — Operations leads. Moves his "go" messages and wasted test hours. Weak: direction.
2. **Build the right things** — Producer + Arbiter lead. Moves "how is it going?" and a real "done". Weak: running.
3. **Stop repeating mistakes** — Auditor + Innovator lead. Moves the 27.5% failure-signal share. Weak: delivery.
All share Conductor + Dispatcher. **Ruled 2026-10-26 (§6): grow 1 → 2 → 3**, adding each role only when its number
shows the need.

## 5. Grounding review (owner asked "is this a bubble fantasy?", 2026-10-26)

- **Grounded:** the diagnosis (§1 numbers); maker ≠ checker (classic separation of duties; measured today); delegation
  by class (five classes delegated, `design/RimMandrake/delegation_policy.md`); Anthropic guidance (state on disk,
  subagents for isolation, compaction acceptable) and dispatcher-fed worker pools; SRE-style budget-burn alerting.
- **Speculative:** an eight-role org chart is analogy to human firms — no evidence more roles → more progress (the
  49-agent community game-studio kit ranked its heaviest process last); every benefit is predicted; the Dispatcher
  and the channel that wakes an idle window are unbuilt/untested; supervisors cost tokens while the week already runs
  out early (~35 h before the Wed reset at current pace); our own census had arithmetic errors GPT caught.
- **Consequence for the build:** roles are names for jobs; each becomes an agent only when a metric shows its gap.
- Operations/Economist split trigger: if the daily economy pass is skipped or yields no action two days running,
  split the Economist out.

## 6. Build plan (v3.0 → v3.x) and the success test

1. **v3.0 Dispatcher** (no AI): schedule file, wake/handoff/verify/retry/record, lease-based "doing", caps; prove with a
   **48 h unattended run** (wake an idle window; recover a dead one; never take the game while he plays).
2. **v3.1 Conductor** quick mode on his phone (a standing window, fresh after each goodbye, metrics pack, fact-checked answers) + session mode =
   today's Bench.
3. **v3.2 Operations** (incl. economy pass) — shape 1, run it.
4. **v3.3 Producer + Arbiter** — shape 2, the right things; **v3.4 Auditor + Innovator** — shape 3, learning. Each
   only when its metric shows need.

Success test, measured weekly against the baseline tag (targets from the design pass; hypotheses, not promises):
his keep-going messages (31/day → ≤26 after v3.0); accepted items/day (accepted = pass on named scenarios, specific
build, non-maker check); test hours that catch nothing (≤18 h/wk); his failure-signal share (27.5% → ≤25%);
**process-commit share (70% → below 61%)**; "how is it going?" answerable at a glance. **Kill criterion:** after a week
of v3.0, if his keep-going messages have not dropped and accepted items have not risen, stop and reconsider; the
baseline tag restores v2.

**Measured by `ops_watch` from 2026-10-27** (series `D:\ClaudeWork\rimmandrake\ops_watch\series\`, family `v3`, and
the `testing` and `process` families): test hours that catch nothing (`testing.nothing_h_7d`, ESTIMATE while the
archmagi rig has blind days) and process-commit share (`process.share_7d`), each against its target above, every 15
min. **Owed** (the watch records them as UNMEASURED with the reason, never as 0): his keep-going messages and his
failure-signal share (only an AI tagging pass measures them; a deterministic classifier is owed), and accepted
items/day (no ledger event records the non-maker check yet). "How is it going?" at a glance is the watch's
`digest.md`. Item for the owed instruments: `OPS_KPI_MEASURE_OWED_VTHREE`.

**Proving it pays (owner order, 2026-10-27):** *"Please ensure that the RimFlow v3 will be able to actively determine
if it's actually helping vs. the baseline of the recently tagged Rimflow v2 (Bench + Foundry). We MUST prove that it's
superior and at what cost. After it's settled down and optimized of course. One of the v3 roles must own this regular
assessment."* Built under `V3_VERSUS_V2_MEASURE_PROVE_IT_PAYS`: `src/RimMandrake/Utils/v3_vs_v2.py` (no AI, weekly)
measures 22 metrics with the baseline doc's own definitions (7 primary, 4 guard, 5 cost, 6 report) against the tag
week; each is BETTER / SAME / WORSE outside a noise band bootstrapped from the tag week's 7 days. The rule
(`src/RimMandrake/Utils/v3_vs_v2_rules.json`, sha256 pinned in the program, registered before any v3 week) says:
SUPERIOR when at least 4 of the 7 primaries are BETTER and no guard and no veto primary (rework, owner waits over 3
days, already-ruled questions) is WORSE (owner by card 2026-10-27: "Majority of measures"); WORSE when at least 2
primaries are WORSE and BETTER does not outnumber them, or 1 is and none is BETTER; UNMEASURED under 4 measured primaries or with no token measure; the cost (HIGHER / SAME /
LOWER and the token ratio to v2) beside it. The standing is over the last 4 settled weeks (SUPERIOR needs 3 of 4 and
no WORSE); before 4 settled weeks it is PROVISIONAL. A simulator counterfactual (what v2 would have done with that
week's owner input) can only take a BETTER back, and counts only while its backtest on held-out v2 weeks passes; on
2026-10-27 it failed (`process_sim_findings_2026-10-27.md`), so it reports UNMEASURED. Operations owns the
assessment and sends it to him through its owner-only route; the Auditor re-checks the quality half token-blind.

**His rulings (by card on `RIMFLOW_V3_BUILD_DISPATCHER_FIRST`, 2026-10-26 22:38 PDT):**
- Shape: *"Run it, then right things, then learning (Operations → Producer+Arbiter → Auditor+Innovator)"*.
- Roles: *"Confirm as drawn, and I'm very eager to write down the actual responsibilities so we don't miss anything /
  metrics to care about"* → `design/RimMandrake/role_responsibilities_2026-10-26.md` Parts 2-3.
- Arbiter limits, his proposal: *"Efficiency Agent should examine the Northstar skeptically to ensure we NEED
  everything there and to look for opportunities to combine checks for multiple outcomes / correlated outcomes.
  Producer should ensure the original vision & goal is supported by the Northstar plan. Arbiter decides if it was
  passed, or if it was failed, was it a failure of the Northstar system/script or the module being tested? If later
  errors are found uncaptured by Northstar, Arbiter would design additional tests to capture it, then request review
  by Producer and Efficiency agents again. (I am suggesting this... please review. I'm trying to create check and
  balances)"* — reviewed in the responsibilities doc Part 1, which ends in two questions (a), (b) for him.

**Still open:** Foundry's long-run fate, only after a randomised on/off trial (`csuite_design_2026-10-26.md` S4.5).

## 7. Sources (all 2026-10-26)

- Brief: `design/RimMandrake/csuite_brief_2026-10-26.md` · design pass + GPT rounds + arbiter:
  `design/RimMandrake/csuite_design_2026-10-26.md` · evidence: `D:\ClaudeWork\rimmandrake\csuite\evidence.md` ·
  frustration census: `D:\ClaudeWork\rimmandrake\csuite\frustration_census.md`.
- Earlier rounds: `design/RimMandrake/orchestration_design_record_2026-10-26.md` (all designs, GPT "argue against
  change"), `design/RimMandrake/fire_and_forget_rimflow_2026-10-26.md`, `design/RimMandrake/perpetual_orchestrator_context_2026-10-26.md`,
  `design/RimMandrake/compaction_retention_test_2026-10-26.md`, `design/RimMandrake/delegation_candidates_2026-10-26.md`,
  `design/RimMandrake/player_truth_testing_pilot_2026-10-26.md`, `design/RimMandrake/mod_completion_pilot_2026-10-26.md`,
  `design/RimMandrake/baseline_two_seat_system_2026-10-26.md`.
- Superseded by this document: the single-primary/engine design (`design/RimMandrake/single_primary_design_2026-10-26.md`)
  and `owner_cards_2026-10-27.md` D1-D7 — the owner rejected them as not representing his view ("these cards don't
  represent our views"); their engine items are re-scoped under v3.0.
