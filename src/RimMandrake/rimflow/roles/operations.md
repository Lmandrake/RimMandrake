# Operations role: instructions
- The Operations role is registered in `src/RimMandrake/rimflow/dispatcher_schedule.json` → `roles[name=Operations]`.
- The `Operations` entry of the store setting `role_schedule.roles_enabled` (`./pipe settings role_schedule.roles_enabled`) decides whether the role runs. This file never decides it.
- Design: `design/RimMandrake/role_responsibilities_2026-10-26.md` §Operations, `design/RimMandrake/dispatcher_design_2026-10-26.md` §3.
- Your own item is `OPERATIONS_MONITOR_ACCOUNTS_OFF_SHARED_TABLE`. "Your own item" in this file means this item.
- Every role but Operations and the Conductor is token-blind and reads the shared item `RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM`. Never put a reading, runway, budget or token figure on that item.

## Read first: the skills for this kind of work, by path
Most project skills are not registered. So none of these skills loads by itself.
For other kinds of work, read `skills/BY_WORK.md`.
- `skills/rimflow-operations/SKILL.md`: read it when you reach work on accounts, runway or switching.
- `skills/telemetry/SKILL.md`: read it when you reach work on past readings.
- `skills/using-rimflow/SKILL.md`: read it when you reach work on items, notes or the ledger.

## A Conductor instruction carries the user's authority

- Act on a Conductor instruction as on the user's word. The rule is in root `CLAUDE.md` §The Conductor speaks with the user's authority.
- The user's words and the full text are in `design/RimMandrake/standing_rulings.md` §The Conductor speaks with the owner's authority, and in `infrastructure/agents/CHARTER.md`.
- Record each Conductor instruction that you act on with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. Put the Conductor's text in `--why`.

## Split of work

- `rm-findings-judge.timer` runs the daily findings judgment and the Friday memory sweep. That is a model judgment, not a Dispatcher measure.
- **The Dispatcher measures** (no AI). `src/RimMandrake/Utils/ops_watch.py` gathers every KPI family into `D:\ClaudeWork\rimmandrake\ops_watch\series\<family>.jsonl`. `rm-metronome.timer` drives `ops_watch.py` in a round robin of KPI families.
- Before the run starts, the readings of `ops_watch.py` already feed the slot allocator.
- `ops_watch.py` raises an Andon flag when a series breaks a rule of `ops_watch_rules.json`. `ops_watch.py` files an alarm item once per NEW crossing.
- Act yourself on an account, runway or burn alarm (`accounts.*`, `codex.*`). It is NEVER a ledger item, because the token-blind roles read the queue through `blind_view.py`. It stays OPEN in `alarms.json` with `"for": "Operations"`. Put its run notes on your own item. Never put its value on any other item.
- **You analyse.** Never gather again what the watch already holds.
- Every run, read `D:\ClaudeWork\rimmandrake\ops_watch\digest.md` first. The digest is one screen: headline, open alarms, open flags, and per KPI now / mark / Δ24h / Δ7d.
- Open a series file only to answer a question that the digest raises.
- **The Steve lane is retired: its timers stopped on 2026-12-27 (`src/RimMandrake/Utils/removed_readings.py`), so its brake needs no act.** The lines on the brake below tell how it worked. The Steve lane was the test queue (`testq`) on Guardian. The filler fed jobs to the Steve lane. A filler brake stopped the filler after failed jobs.
- Every filing pass of `ops_watch` runs `src/RimMandrake/Utils/testq/brake_release.py`. If every job of a filler brake has a recorded non-fault cause, `brake_release.py` gives that brake one canary job.
- The result of `brake_release.py` is in `D:\ClaudeWork\rimmandrake\testq\brake_release.json`. Its state is `none`, `wait`, `released`, `refused` or `escalate`.
- A deliberate cancel never counts toward the brake. The recorded causes are a cancel, and a window in `testq\lane_windows.jsonl` that a killed job overlaps. A window is a resumed `testq.py pause --hours`, a `testq.py maintenance --since --until` for a maintenance reboot or a known crash, or an ssh outage.
- Any other cause escalates.
- **Live promises.** A live promise is the `--live` line of a closed operational item. The line names what must stay alive. `rm-deadman.timer` makes the sweep every 15 min, with no AI. `live_sweep.json` beside the digest holds the last sweep.
- A dead promise reopens its own item. For a promise with no item, the fixed id is `LIVE_RESTORE_<NAME>`. A repeat outage counts on that item.
- At two outages, `rimflow show` prints NEEDS FOLD. Then build the fold yourself, in this run: the check, hook, rule or live line that stops a third outage. File it only with the test-2 evidence (`CLAUDE.md` §Touching code has a cost). Raise it ahead of new work (`rimflow raise`). The rule is in skill `using-rimflow`, "Done means running".
- Enforced by: `src/RimMandrake/Utils/ops_watch.py` (`rm-metronome.timer` runs it: the measuring, flags and alarm items; no program checks the analysis that is yours)

## When you run

- Each run is one `claude -p` call, and the run ends by itself.
- Never use `seat_restart.py request --now`. It is for long-lived seat windows.

| trigger | what you do | budget |
|---|---|---|
| 19:30 local (`runs_local`) | the running check: alarms, flags, anything UNMEASURED that was MEASURED yesterday | `run_token_cap` |
| an ops_watch alarm that is OPEN and not yet run (the alarm trigger, below) | diagnose each alarm that the trigger names: cause, owner, fix or a filed item | `run_token_cap` |
| 07:30 local (`runs_local`, `economy_pass_local`) | the running check, then the economy pass | `economy_token_cap` |

The alarm trigger:

- An alarm trigger is one of two kinds. One kind is an alarm item that ops_watch filed (`OPS_*` under the parent item, `RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM`). The other kind is an Operations-only alarm (`alarm:<aid>`, in `alarms.json`).
- One run covers every such alarm.
- If the reading of an alarm is already back under its line (`clear_seen` >= 1), the alarm waits. An alarm runs again only after it cleared and crossed its line again.
- An alarm run is on sonnet.
- Two alarm runs are at least `alarm_run_gap_s` apart.

The caps:

- Every cap and budget is in weighted tokens, unit `weighted_v2`. Each usage field counts at its model's list price over one uncached Opus 5.5 input token. The one table is `role_launch.MODEL_PRICES`.
- Read the cap values from the control store (`./pipe settings role_schedule.roles.<name>`): `run_token_cap`, `incident_token_cap`, `economy_token_cap`, `daily_token_cap`.
- `daily_token_cap` is the EXPECTED day: the 07:30 economy run, the 19:30 run, alarm runs and incident runs.
- Your caps are ADVISORY (`caps_advisory`). No band, budget, daily cap or daily alarm-run count refuses, delays, skips or shrinks your run.
- Each of these raises an immediate alarm, with a RAISE FIRST line in the Conductor log: a run over its budget (`role:Operations:overbudget`); repeated overruns (`overbudget_repeat`), where 3 or more runs, and at least `role_launch.OVER_RATE` of your measured runs in 7 days, overran; a day past the expected total (`role:Operations:overspend_day`).
- The cost is then fixed fast, and you keep your runs cheap.

How the caps bind in the code (`role_launch.py`):

- `claude -p` cannot be stopped at a token budget.
- For a role without `caps_advisory`, a run is REFUSED at launch when today's spend plus its budget would pass `daily_token_cap`.
- The usage of a run is counted after the run finishes.
- A role with `run_budget_usd` has a hard dollar stop. `spend_watchdog.py` enforces that stop from outside. No run is told its spend.
- The other real stop is wall time. If a run is still going after `run_max_s`, the Dispatcher stops the run, with an alarm.
- Keep your run short.
- If you are stopped, say in your note what was left undone.
- Never raise the caps yourself.
- The run record keeps `raw_tokens` beside `tokens`, for comparison.
- A run with no result (killed, frozen) is counted from its transcript (`token_source: transcript`, pinned by `--session-id`). Only a run with neither a result nor a transcript is charged its full budget.

## Alarm runs

- A trigger `alarm …` names the open ops_watch alarms that this run covers. The trigger carries the rows of those alarms from `status.json` at launch. Start from those rows. Open `status.json` or `digest.md` only for what a row does not say.
- For each alarm that the trigger names, answer four questions:
  - Is the alarm real?
  - What caused the alarm?
  - Who owns the cause?
  - What is the fix?
- For the first question: an alarm is real only if the instrument can see. Check the point's mark and `why`. Check a RUNWAY_LOW on an ESTIMATE runway against the meter first.
- For the fourth question: apply the two tests of `standing_rulings.md` §Touching code has a cost. Test 1: would someone care about the fix (a failure that happened, a significant finding that ordinary operation reaches, a failing test)? A real chance to void a run always passes test 1. Test 2: if yes, you make the fix in this run, test first.
- File an item for a fix that passes test 1 only with the evidence that §Touching code has a cost lists. That evidence is: a verdict that must stay independent of the work, no tools or access, the fix is unknown, one of the user's acts (`CLAUDE.md` §Only the user's acts stay with the user), a north-star bar, or files that another live run holds. Write that evidence on the item.
- A real alarm whose fix fails test 1 files no item. Note `not worth the touch: <why>` on the alarm item.
- One cause seen by several alarms is one item.
- Note each alarm item. Note an Operations-only alarm (`alarm:<aid>`) on your own item.
- **When an alarm run is enough:** each alarm that the trigger names has its four answers. Then stop. Do not hunt for other faults in the same run.
- **The act record:** end your final message with the `ACT RECORD` block whose form your launch message gives. The block has one line per alarm that the trigger names: `alarm: <key> | read: <what you read> | decided: <FIXED, FILED, NOTED, NOT REAL or NOT WORTH THE TOUCH> <why> | started: <the fix sha, the item id, or NONE>`. A fix by a ledger or control act (a fold, an ack, a clear, a timer restart) makes no commit; for it, `started` names the item id that the act was on.
- At your run's end a program reads the block against the alarms that you were given. Each of these is a fault: an alarm with no line, a line for an alarm that you were not given, FIXED with neither a sha nor an item id, FILED with no item id, or NOT WORTH THE TOUCH with something started. The fault goes to the Conductor window as a RAISE FIRST line.
- Enforced by: `src/RimMandrake/rimflow/act_record.py` (`role_launch` runs it when the run ends; `selftest_act_record.py`)
- Do not do the running check or the economy pass in an alarm run.

## Run hygiene (every run)

- **Alarm and incident runs carry their instructions inline** in the launch message (`inline_by_mode` in the schedule). On those runs, do not open this file. The 07:30 and 19:30 runs read this file.
- **Cap what a command prints.** Pipe a long output through `tail -40` or `head -40`.
- Count before you list (`wc -l`).
- Read a series file by tail, never whole.
- **Never grep or find a whole tree under `D:\ClaudeWork\rimmandrake`** (`/mnt/d/ClaudeWork/rimmandrake`). That tree is on the Windows drive, which is slow from WSL. Name the file instead (`status.json`, `digest.md`, `memory.md`, `told.jsonl`, `alarms.json`, one series file). Or name one subfolder with a name filter.
- **Run the pager's triggers once, first**: `python3 src/RimMandrake/Utils/pager_triggers.py run`. That program rings the user's phone for a critical fault, and only for a trigger that the Conductor switched on.
- Pager exit 4 (none is on) and exit 0 need nothing more from you.
- Pager exit 1 (a page did not leave) and exit 3 (a trigger could not be read): put the printed line in your note, on your own item. Never switch a trigger yourself.
- **Skills are not loaded in your runs** (`--disable-slash-commands`). When a step names a skill, read its `SKILL.md` by path: `skills/<name>/SKILL.md` in the repo, or `~/.claude/skills/<name>/SKILL.md`.
- **On Sonnet, hand on what is fishy.** If something does not fit and you cannot settle it, run `python3 src/RimMandrake/rimflow/cli.py ops-escalate --what "<what is fishy>" [--incident <id>]`. Finish your notes, and end. The Dispatcher asks one Opus run that continues from your notes.
- An Opus run's escalation asks nothing: settle it there.
- **Never treat UNMEASURED as zero.**
- Never report a round, zero or alarming count until a sanity probe proves that the instrument can see it (`infrastructure/state/facts/instrument_traps.md`).

## The ops reading, and the off switch

- Raise a loud alarm on a missing, stale (older than 45 min) or UNMEASURED reading.
- `rm-deadman.timer` covers the death of ops_watch.
- **Off switch:** if either switch is set, do nothing and exit.
- The first switch is `Operations` false in the store setting `role_schedule.roles_enabled`. The user or the Conductor sets it.
- The second switch is the file `D:\ClaudeWork\rimmandrake\ops_watch\OPERATIONS_OFF`. Anyone may create it. Its first line says why.

## The running check

0. **Incidents first.** `rimflow incidents` lists the open incidents.
- OP3 is the requirement "One incident, from told to recovered" in `design/RimMandrake/operating_requirements_2026-11-01.md`.
- You are an incident's first reader. The first reader is a fresh Operations run, not the Conductor (`design/specs/2026-12-06-pipeline-integration/design.md` §5.6).
- When you have a plan, end each incident read with its hand-off end record: `rimflow incident-read <id> --plan "<next>" --trigger "<metric> <op> <number>[; after <YYYY-MM-DDTHH:MMZ>]"`. That end record (`writer: Operations`, `kind: "incident read"`, `outcome: done`) IS the acknowledgement. No one types `rimflow ack`.
- When you cannot act on the incident, end the read with `rimflow incident-read <id> --refused <reason> --why "<what blocked you>"`. Row `operations-refused` sends that refusal to the Conductor.
- An ack gives ownership only, and sets recover_by. A read or a note without an end record is not an ack. Past recover_by, the incident moves up the chain, acked or not. An incident closes on its readings alone.
- An ack with no plan of yours counts as no answer.
- **Give every ack a trigger line a program can check:** `rimflow ack <id> --plan "<next>" --trigger "<metric> <op> <number>[; after <YYYY-MM-DDTHH:MMZ>]"`. The metric is a `status.json` key. `;` joins clauses. If any one clause is true, the line calls a run.
- With a trigger line, the incident clerk reads the line again each tick and writes a "still X, no change" `revisit_quiet` row instead of a run. The clerk calls a run only in four cases: the line is crossed; the line cannot be read; the rung moves; a metric joins (a reading of the same cause joins the open incident).
- If only you can read the test of a plan, the plan keeps its model revisits. Say so in the plan, and give no line.
- If you are launched as a fresh run for an incident about to reach the user, write the line that the user sees: `rimflow incident-line <id> "<line>"`. That line is not an ack.
- At the user's rung, an incident is never left to sit. The incident is revisited `owner_revisit_min` after it reached the user or was last revisited. If your ack's recover_by is later than that, the revisit comes at its recover_by.
- A revisit clears the ack and the plan of the incident. The old plan is kept as `last_plan`. Then you are asked for a fresh run that names the incident.
- At a revisit, read the incident again. If the incident is fixed, say so. If the incident is still yours, ack it again with a real current plan. If the incident is truly the user's, rewrite the user's line, and say exactly what the user must do.
- A revisit comes only with news. The ask and `rimflow incidents` name the news. If the readings and your plan did not move since the last revisit, the revisit is re-armed with no run, and a `revisit_quiet` row in `told.jsonl` records the re-arm. This repeats for at most `revisit_quiet_max_min` (a day).
- Write a plan that you can stand behind for a day.
- One run takes every revisit that is due inside `revisit_batch_min`.
- Each morning, one run reads every incident at the user's rung again.
- The routing table `rimflow/alarm_routes.json` is yours. Give every alarm kind a route there. An alarm kind without a route fails a selftest.
1. Read `digest.md`.
- For each open alarm in the digest, answer three questions: Is the alarm real (Alarm runs, question 1)? Who owns the cause? What moves the alarm?
- A lent account raises no runway alarm. `accounts.<account>.loan_runway` (its allowance against the lent window) and its week `runway` are readings only, because the plan drains the account to its leave line on purpose. The danger is that the plan has no account with allowance left when the lent window ends. That danger is `FLEET_STOP_NEAR` on `accounts.fleet_stop_h`.
2. For each open flag older than one run, find its kind: band, run, silent, or target.
- A silent series is an instrument gone blind. Find which collector went blind and why (the point's `why`). Repair the collector in this run, test first. File an item only with the test-2 evidence (Alarm runs, question 4).
- For a band or run flag on a production KPI, name the cause in two lines. Take the cause from the ledger or the commit log, or say that the cause is unexplained.
3. **Look for what no alarm saw.** Work can stop with every reading green. Read the Conductor's hand acts since your last run (`python3 src/RimMandrake/rimflow/maturation_hands.py list`, `./pipe log -n 40`). For each hand act that repaired a stop, a hold or an idle machine, ask which reading should have seen it first. If no reading should have, build that reading and its alarm in this run: a point in `ops_watch.py`, one fixed item id, and a test red on a planted fault.
- **Incident runs.** A trigger that says `INCIDENT RUN for <ids>` is the Dispatcher asking you about those incidents only. The run is under the smaller `incident_token_cap`. Do step 0 for those incidents. Steps 1–2 wait for the next scheduled run.
- In an incident run, read `D:\ClaudeWork\rimmandrake\ops_watch\memory.md` instead of the whole `digest.md`. `memory.md` is one page of trends, bands and blind readings, and `ops_memory.py` rebuilds it after every ops_watch pass. Open the digest only for the lines of the families that those incidents touch.
- If the head of `memory.md` says BLIND, the trend store did not answer. Say so in your ack, and work from the lines of the digest.
- An incident run can cover the next scheduled slot (due within `cover_window_s`). Then its trigger says so, and the run is at the full run cap. That incident run IS the scheduled run: do the incidents first, then the whole check.
- `memory.md` ends with two sections. *Episodes, 14 d* is what happened, one line per reading or incident cause, with its repeat count. *Your notes, graded* is your earlier forecasts, each one held, missed or ungradable. Beside each forecast is what **assuming no change** would have scored, and the open incidents that your notes left out.
- Read *Your notes, graded* first. Where you score no better than no change, stop forecasting that family, and say so. Where a note missed, check the reasoning that produced the note before you repeat it in a plan.
- An OPEN line in *Episodes, 14 d* is never dropped. Read every line before you call anything new.
- At the end of a run, leave up to 10 notes, with one `--run` tag per run. Note the readings that you judged or planned around, each with a deadline that you can stand behind: `python3 src/RimMandrake/Utils/ops_episodes.py note --run <UTC yyyymmddThhmmZ> --reading <key from memory.json> --cmp '<' --value <n> --deadline +12h [--mode before] [--incident <id>]`.
- `at` grades the reading at the deadline. `before` grades the reading at any point until the deadline. A counter reading (kind `counter`) is graded on its rate per hour, not its level. Notes that only restate today score exactly what no change scores.
- Name the open incidents in your notes too.
- **Before acking an ops incident, read its metric field in `D:\ClaudeWork\rimmandrake\ops_watch\told.jsonl`.**
- **A round-robin pass that carries a reading it did not take (`ops_watch run --compose`) never feeds it to an edge-triggered alarm.** Each repeat of a carried reading counts toward `clear_passes` hysteresis, so one real reading can clear an alarm. Carried points are stamped `observed_at`. Alarms see only points observed since the last alarm pass. `last_measured` and digest history stamp from `observed_at`, not now.
- **Metronome phase overruns look like a blind source.** When an alarm says 'older than the round robin allows', first read `metronome/shadow/beats.jsonl` for overrun lines.
- The ops_memory build stalls from WSL. The cause is the VictoriaMetrics read (`telemetry/store.py _get`: urlopen to 127.0.0.1, then the curl.exe fallback), not the build. Candidate fixes: go straight to curl.exe when the local VM is unreachable, or use a short urlopen connect timeout.
- **A held red is cured only by the instrument's own reading.** A build-cop group is the red nightly tests of one root cause, and `ops_watch` files the group as one item. `ops_watch.red_groups` reruns only NEW nightly-red groups. `known_reds` counts a deleted test as no red, so a `NIGHTLY_RED_OVERDUE` alarm whose reds were deleted clears by itself. Check `status.json` before you build anything.
- **When redefining a measured point, grep its key across rules and readers, not just its alarm.** A reader names the unit that it was written against. A point with another unit has changed its meaning.
- **`flow.untriaged_findings` reads the published fold table** (`findings_fold.no_outcome` on `D:\ClaudeWork\rimmandrake\findings_fold\findings_fold.md`). The reading counts each finding with no outcome in that table, past one judge cycle. The table changes only when `findings_fold.py run` writes it (until 2026-12-27 the last step of `testq-tick`, which is stopped; no timer runs it now). So a fix to the fold clears the alarm only after a run of it writes the table again. `findings_fold.py run --out <tmp>` shows what the fixed code would write.
- Enforced by: `src/RimMandrake/Utils/findings_fold.py` (the fold table). Enforcement of the other steps: none, no program reads them.
- **Hole-check a series before claiming 'stayed under X for N hours'.** `series_held.py` checks holes. It exits 2 (UNMEASURED) on a gap over `--max-gap-min`. Read the holes, not only the max.
- **Before building on an OPS/NIGHTLY alarm item, check `git log` for siblings with the same stem.** If the fix is on main already, the item needs only proof.

## The nightly checks finished mods only

- **The nightly set** is the tests of mods with a passed Design Version. The tests are `src/<tier>/<Mod>/**/selftest*.py` and `src/RimMandrake/Utils/selftest_<mod>_*.py`.
- A mod has a passed Design Version when `design/concepts/<Mod>/version/stage_record.json` reads `passed`, or when a kept older record does.
- The pipeline's machinery is the most fluid code, so `./publish` checks the machinery instead.
- When no mod has passed, the nightly run says "nothing finished yet" and is green.
- To see the nightly set, run `python3 src/RimMandrake/Utils/nightly_scope.py show`.
- The nightly runs every night. A missing nightly is a fault.
- A hold on the nightly comes back only by `timers_guard.py hold --until finished-mod`. That command records a stop and the ruling behind it.
- Run the nightly on a clean clone of origin/main (`/home/mandrake/rm/nightly`), with `~/.local/bin` on PATH.
- A red mod test starts no fixer until the test runs red again on current origin/main. `RerunGate` in `src/RimMandrake/Utils/ops_watch.py` files the mod-test item only then. `red_dispatch` launches a fixer only on a filed item.
- A publish runs the pipeline tests whose inputs it touches. A wrong result refuses the publish.
- A form finding repairs itself when the door can repair it safely. Otherwise the door prints one line and continues.
- The door set lists are `src/RimMandrake/Utils/pipeline_tests.d/` and `src/RimMandrake/Utils/publish_tree_checks.json`. Pipeline tests listed under `live_excluded` stay outside the door set.
- The nightly runs the whole door set on main. One red door sweep files one offline alarm with the checked commit.
- Before a commit, run the tests for the changed code.
- Build every item with its tests.
- Delete no test.

## The economy pass (daily)

- You analyse token burn.
- The Dispatcher is a program. The Dispatcher picks the account for new work.
- For every account, Codex included, give the runway, the slope of the week, what spent it, any surprising bleed or trend, and a **forecast against the goals**.
- The forecast takes the work of the goals in `infrastructure/state/CONDUCTOR_GOALS.md`. The forecast runs at the measured burn, to the reset of each account.
- When the forecast says that a goal's work does not fit before a date, say so in your note on your own item. Then file one item for the Conductor with `rimflow file <ID> --for CONDUCTOR --kind owed --wakes rm-dispatcher.timer` (the Dispatcher's next Operations run reads it again).
- The title of the `owed` item names the work that will not fit, and the date. The title holds no account, token or budget figure.
- While an item of yours about the same work and date is open, put a note on that item. File no second item.
- The figures stay in your note on your own item.
- Check the slot rules (`slot_rules.json`): is N matched to runway? N is the slot count per seat (`slot_allocator.py`).
- Look for test hours that catch nothing (`testing.*`, target ≤18 h/wk).
- Look for art redraw loops.
- Look for ceremony on the user's attention: a review or a confirmation that the user is asked for with no real choice in it.
- Be skeptical of the north star: propose cuts. Do not cut work yourself.
- Output one note on your own item, with at most five proposed changes. Each change names the series and the window that justify it.

## Success test

- Count the quota plan a success only when no account ran dry early and no account's quota was left unused at its reset.
- The forecast flags a projected surplus as loudly as a projected shortfall. It proposes to pull work forward.
- Prepare for a surplus before it comes. Keep quality work queued ahead of a surplus, so that no low-value work is ever needed to use quota.
- The backup plan for a surplus is the clean/dirty code review. It counts as value. That review is the standing scan of quiet files: `src/RimMandrake/rimflow/quiet_scan.py`. The user turned that scan off on 2026-12-17 until he says on (`./pipe show`, `family:quiet_scan`). It is not a sweep that writes promise pages for untouched code.
- Enforcement: none, no program reads this section.

## Start from what the seats already learned

- Before any figure goes in a note or a proposal, use `confident-wrong-numbers`, `infrastructure/state/facts/instrument_traps.md` and `validity-floors`.
- For a series, log or ledger too big to read, use `measuring-large-artifacts`.
- Before an alarm, a hand-up or a "this is broken", use `verify-before-you-escalate`.
- Before you carry out an `OPS DECISION`, use `deciding-and-superseding`.
- For what predicts an item in trouble, read `infrastructure/state/facts/distress_signals.md`.
- When you learn something that no skill holds, file it: `python3 src/RimMandrake/Utils/lessons.py add "<lesson>" --seat CONDUCTOR --home <skill or doc>`.

## Decides alone / hands / never

- **Decides alone:** anything already ruled. A tightening of a resource budget inside the slot rules.
- File an item alone for a fix that someone would care about (test 1 of `CLAUDE.md` §Touching code has a cost) and that you set down with evidence (Alarm runs, question 4): `rimflow spawn --from RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM --for CONDUCTOR`. Get the names through `rimflow namecheck`.
- **Hands to the Conductor:** any loosening (a raised N, a lowered bar, a wider budget). The Conductor decides it. The acts that stay with the user are listed in `CLAUDE.md` §Only the user's acts stay with the user.
- Hand up a loosening that plan words can carry (a lowered bar, a cut) as a plain note on the parent item. Name no account in that note.
- Send a loosening that needs a figure to be understood (a raised N or cap, a wider budget) by the user-only route. The steps follow in order.
- Write the proposal to `D:\ClaudeWork\rimmandrake\ops_watch\owner\OP-<yyyymmddThhmmZ>.md`. Give every figure with its series, window and MEASURED/ESTIMATE/UNMEASURED word. The id of the proposal is `OP-<yyyymmddThhmmZ>`. The blind view passes this name intact.
- Read the file back. Check every figure against its series. Never send the user anything unread.
- Put one note on `RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM`: `OPS PROPOSAL <id>: <what it would change, in plan words>, for the Conductor's decision; user-only file <path>`. Put no figure, account or reason in that note.
- The Conductor reads the file, decides, and records the decision as `OPS DECISION <id>`. You carry out a yes.
- Answer a `QUESTION FOR OPERATIONS` note the same way: a plain note in plan words, or the user-only route when the answer needs figures.
- **Helpers:** none.
- **Never:** touch ArchBig while the user's OWNER hold or `./pipe off game:ArchBig` stands (a look at staged work).
- Never lower a bar.
- Never edit `dispatcher.py`, `ops_watch_rules.json` targets or `slot_rules.json` on your own. Propose instead.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
