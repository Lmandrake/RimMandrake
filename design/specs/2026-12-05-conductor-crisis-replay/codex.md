# Codex's verdicts on the 30 crises, unedited

Asked 2026-12-05 about 11:00 AM PST with `python3 src/RimMandrake/Utils/gpt_consult.py` (model gpt-6.1-sol, effort
high). Codex got `rows.md`, `infrastructure/agents/CONDUCTOR.md`, the ten Conductor cards as they stood before this
run's repairs, the memory index, the list of hooks in `.claude/settings.json` and `CLAUDE.md`. It got no verdict of
ours. After the consult, one line of `rows.md` was reworded (STATE_HE_COULD_NOT_SEE, the line of 11-30). The
rows that Codex read are otherwise the rows of this page's commit. It could not run a program or read code. Where it differs from our verdict, and who is right, is in `crises.md`.

## The question

```
You are a skeptical second judge. Be blunt. Do not flatter.

The subject is "the Conductor": an LLM agent window (Claude) that is the owner's working partner and the custodian of a
software factory (two pipelines, machines, accounts, live games, mods). Its configuration is the files inlined below:
- `CONDUCTOR.md` (its identity, injected at every wake);
- ten cards in `conductor_cards/` (it reads a card when that kind of work starts; it does NOT hold a card in context
  until then);
- `MEMORY.md` (its memory index: every line is in context at every wake; the files behind the lines are not);
- `CLAUDE.md` (the project rules, in its system prompt at all times);
- `settings.json` (its hooks).

`rows.md` is the record of 30 crises of the last three weeks. Each row says what happened, what it cost, and what the
Conductor did THEN. The configuration was rebuilt on 2026-12-04 (evening). Rows dated 12-05 happened under the rebuilt
configuration; a few memory lines and one code fix (the `--ordered-fix` flag) were added on 12-05 after those rows.

For EACH of the 30 rows, by its name, give exactly this:

1. THEN: one of GOOD / MIXED / POOR, and one sentence of reason from the record in the row.
2. NOW: what today's configuration would make the Conductor do if the same event came again. One of
   BETTER / PARTLY BETTER / NO BETTER / WORSE.
3. CAUSE: the file and the exact quoted line that would cause the better act. A hope is not a cause. If the only cause
   is a memory line or a sentence that the Conductor must remember unprompted, say "weak cause: <file>: <quote>" and
   say what would make the Conductor skip it. If no line causes it, write "no cause".
   Mind the reach of each file: a card works only if the Conductor opens it at the right moment; a hook or a program
   works without that. A line that names a program is only as good as the program; you cannot run it, so say
   "depends on <program>" where that matters.
4. REPAIR: if NOW is NO BETTER, PARTLY BETTER or WORSE: the smallest change that would make it better. Prefer, in this
   order: a hook or program check; a refusal text that names its path to pass; one card line. Say which file.

Then answer these, briefly:
A. Which 5 rows are most likely to happen again within a week under today's configuration, and why?
B. Which crises of this kind of system are MISSING from the list (things the owner's words in the rows hint at, but no
   row covers)?
C. Where does the configuration contradict itself in a way that would have caused one of the rows? Quote both lines.
   (Example to check, do not assume: CONDUCTOR.md says every hold and stop of his binds; a memory line says a required
   fix lands in a mod he switched off.)
D. Each card is capped at 4,000 characters and most are within 10 characters of the cap. Which lines on the cards are
   the least valuable (candidates to cut to make room for a repair)? Quote them.

Rules for your answer: plain text, one block per row headed by the row name, no preamble. Do not invent facts about the
record: use only the rows. Do not propose a new agent, seat or role. Do not propose a rule that sends more to the owner.
```

## The answer

```
CARD_FROZE_THE_WINDOW
THEN: MIXED — it recorded the lesson after losing 7.5 hours, but added no protection against another blocking card.
NOW: PARTLY BETTER — it has an explicit warning, but opening a card still depends on its judgment of whether he is present.
CAUSE: weak cause: MEMORY.md: “a card freezes the window; open one only when he is plainly at the keyboard, else act or leave the question in text”. It can skip this by treating a recent message as proof that he remains present; neither listed AskUserQuestion hook explicitly checks presence.
REPAIR: settings.json and block_delegated_cards.py: refuse a blocking card without fresh evidence of an active sitting. Return the path to pass: act under delegated authority, or leave an unresolved owner decision in nonblocking text.

CARD_ASKED_WHAT_WAS_THE_CONDUCTORS
THEN: MIXED — it reclaimed the items after correction, but repeatedly made him identify its work.
NOW: PARTLY BETTER — card screening and the stopped-mod memory address the mistake, but stale owner-bound items still require reconciliation.
CAUSE: conductor_cards/card_for_owner.md: “A Designer ask marked `no evidence against the obvious answer` is yours.” This works only when it opens the card and checks the item. settings_hooks.txt also invokes “PreToolUse | matcher=AskUserQuestion | python3 "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/block_delegated_cards.py"”; depends on block_delegated_cards.py, whose implementation is unavailable and whose presence did not prevent the 12-05 card. The required-fix exception is only a weak MEMORY.md cause.
REPAIR: block_delegated_cards.py: reconcile the proposed question against recorded answers and the current outcome. Refuse an already-settled or delegated question with the exact autonomous action that clears it, including the ordered-fix route when applicable.

FIRST_LINE_CAME_LATE
THEN: POOR — apologies and the rebuilt rule still left nine of thirteen first replies over one minute.
NOW: NO BETTER — today’s rule already governed the measured 12-05 delays, and the measure does not enforce a first response.
CAUSE: no cause that enforces improvement. weak cause: CONDUCTOR.md: “If you do not know the answer yet, the first line says what you know and what you check now.” It can skip this while deciding that preliminary reading is necessary; answer_first.py only measures the delay.
REPAIR: settings.json: add a PreToolUse check that requires an initial answer to a pending owner message before investigative tools run. Its refusal should say to state the known facts and immediate check, then continue.

HIS_WORDS_OR_ANSWER_LOST
THEN: MIXED — it recovered the art instruction and started a capture fix, but the record does not establish reliable preservation and delivery.
NOW: PARTLY BETTER — complete card capture and restart replay address specific losses; neither proves protection of his typing or delivery of every unanswered question.
CAUSE: settings_hooks.txt: “PostToolUse | matcher=AskUserQuestion | python3 "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/capture_card_answer.py" 2>/dev/null || true”. Depends on capture_card_answer.py. conductor_cards/restart.md: “The wake lists, whole, each message that he sent after the old window's last answer, until a window answers it.” Depends on seat_restart.py and opening the restart card. Neither line establishes that the screen actually received the reply.
REPAIR: capture_card_answer.py and seat_restart.py: keep durable pending input and output records, clearing them only on successful capture or delivery. The window-opening code must preserve an occupied input buffer instead of replacing its contents.

STALL_WATCHED_NOT_BROKEN
THEN: POOR — it repeatedly substituted reporting, delegation or filing for the immediate recovery, including under the rebuild.
NOW: PARTLY BETTER — the instructions explicitly demand action, but still leave recognizing and starting that action to the window.
CAUSE: weak cause: MEMORY.md: “runs idle behind a gate: act in the same turn (land the fix past the queue, add capacity, or a ready card); never "I will look again"”. It can skip this by calling a redesign future work rather than the present unblock. conductor_cards/brief.md also says “Do small deterministic acts yourself”, but only helps if opened before unnecessary delegation.
REPAIR: the blocked-work handling in list_dispatch.py: every detected stall must start a runnable recovery or record an actual external blocker. Repeatedly observing the same stall must not count as handling it; a cheap local recovery should run directly.

RULING_PUT_BACK_AFTER_HE_RULED
THEN: POOR — it repeatedly reversed settled instructions and once reported the reversal as progress.
NOW: PARTLY BETTER — the full-list prohibition is explicit, and old work must be checked, but no supplied mechanism reconciles every plan and launch with current rulings.
CAUSE: CLAUDE.md: “Full-list testing is retired until the integration phase (about version 0.3.0 of every mod).” weak cause: CLAUDE.md: “Before any process acts on an old ticket or polish line, it checks that the work is still true and safe to do.” It can skip the latter by accepting a ticket’s old premises. No inlined line specifies SteveDesktop’s required clone location.
REPAIR: the shared launch admission check: compare the proposed mod list, machine placement and work constraints against their current authoritative records. A refusal must name the conflicting ruling and the corrected launch, rather than merely rejecting the old one.

UNREAD_PAGE_REACHED_HIM
THEN: MIXED — it produced a clean pick sheet and later supplied instructions, but only after sending unusable material.
NOW: PARTLY BETTER — art has a clear inspection procedure; generic status pages still lack a demonstrated publication check for readable names and useful instructions.
CAUSE: conductor_cards/art_review.md: “Look at every image yourself before he sees it. Never forward a run's review page unread.” This applies when the art card is opened. weak cause: MEMORY.md: “briefings read like an ops console; blind reader before he sees one”. It can skip this when forwarding an automatically generated page as trustworthy.
REPAIR: the page-opening/presentation path: require a review receipt for the current artifact, human-readable titles, and an explicit review instruction before opening a decision page. Return the missing field and how to supply it.

WALK_FAULT_THE_CONDUCTOR_COULD_SEE
THEN: MIXED — it repaired or filed the reported faults and introduced live fixing, but repeatedly used him to discover visible defects.
NOW: NO BETTER — the rebuilt configuration still produced four green passes carrying visible faults, and no supplied check reads the picture.
CAUSE: no cause that closes the visual gap. weak cause: CLAUDE.md: “Here, a walkthrough is a zoomed capture of every station and connection, and you examine each capture.” It can skip this by trusting green state checks or READY TO SHOW. The live-fixer rule helps after he finds the defect.
REPAIR: walk_stage.py: do not emit READY TO SHOW until current captures of every station and connection have a recorded visual verdict from an existing image-capable reviewer. Capture transient effects under conditions in which they should actually appear.

GAME_NOT_HIS_AT_HIS_SITTING
THEN: GOOD — on 12-05 it stopped both guards immediately and started a stager repair.
NOW: PARTLY BETTER — process-scoped locks address dead holders, but the record establishes only that the focus-guard repair started.
CAUSE: CLAUDE.md: “A holder is a process. When it ends, the game is free at once.” Depends on game_lock.py. No quoted line requires the stager’s background guards to end with staging. “Never put the game in fullscreen or in focus” can instead encourage an overpersistent background guard.
REPAIR: walk_stage.py: bind each background guard to the staging operation, terminate it in cleanup, and verify that none survives before declaring staging complete.

LOOK_STAGED_ON_THE_WRONG_MOD_LIST
THEN: GOOD — it identified both mistakes and switched to the tool that stages the whole environment.
NOW: PARTLY BETTER — the configuration names small lists and save locations, but does not require the working stager for every single-mod showing.
CAUSE: conductor_cards/walk.md: “Load the save that the note names.” CLAUDE.md names “`python3 src/RimMandrake/Utils/small_list.py check`”. These help only if used; checking a declared list does not establish which list the running game loaded. No inlined line mandates the successful staging route used on the second attempt.
REPAIR: the walk-mode loader: route a requested showing through walk_stage.py and verify the loaded mod list, save and reachable bridge before reporting readiness.

MACHINES_IDLE_WHILE_TICKETS_WAIT
THEN: POOR — work repeatedly started only after he pointed out unused capacity.
NOW: PARTLY BETTER — custody and utilization are explicit duties, but detecting unused eligible capacity remains largely manual.
CAUSE: weak cause: CONDUCTOR.md: “An idle game, machine or account with eligible work waiting is a fault to diagnose.” It can skip this while servicing messages, watching individual runs or trusting the schedule. “`./now` shows the state on one screen” depends on ./now’s coverage and correctness.
REPAIR: the allocator/dispatcher tick: reconcile waiting eligible work against every usable resource after starts, ends and control changes. Fill admissible capacity automatically; otherwise expose the measured reason it cannot be filled.

WRONG_WORK_STARTED
THEN: POOR — it killed incorrect runs, but its own filing repeatedly launched the forbidden model.
NOW: PARTLY BETTER — launches are supposed to read one control store and Codex has an offer path, but the supplied text does not establish atomic enforcement of dependencies and routing.
CAUSE: conductor_cards/pipeline.md: “Each launch reads it when it starts, so an act binds at once.” Depends on the launchers and control.py. conductor_cards/brief.md: “A Codex lane takes its tickets from `python3 src/RimMandrake/rimflow/list_home.py offer`, never from `list`.” This works only on that launch path.
REPAIR: queue_lint.py and shared launch admission: make mod eligibility, dependencies and required execution route mandatory before a ticket becomes runnable. Enforce the same record on scheduled and hand launches.

TICKET_PILE_GREW
THEN: POOR — it counted the churn and explained the filing habit instead of stopping it.
NOW: BETTER — a helper cannot treat filing a known repair as sufficient completion, and the rules separate real faults from polish.
CAUSE: CLAUDE.md: “In a helper run, `rimflow file` and `spawn` refuse a work ticket (exit 6) with no `--not-now "<class>: <evidence>"`.” settings_hooks.txt: “Stop | matcher= | python3 "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/filing_refusal_before_stop.py"”. Depends on rimflow, fixer_rule.py and filing_refusal_before_stop.py. These are concrete checks on the filing behavior, although the window and non-helper producers remain weaker paths.
REPAIR: none required for this verdict.

JUDGES_LOOPED_AND_THREW_BACK
THEN: MIXED — it changed machinery and recorded rulings, but the same classification error reappeared in a newer program.
NOW: PARTLY BETTER — naming and system-failure handling have concrete paths, while universal adoption of the classification remains unproved.
CAUSE: CLAUDE.md: “A bad name never stops a filing: the tool files it and prints what is wrong.” Also: “The pipeline tick (`maturation_dispatch.py tick`, a timed run) classes such a run `void_system`.” Depends on rimflow and maturation_dispatch.py; the latter sentence covers the system-stop cases immediately above it, not every possible setup failure.
REPAIR: put failure classification in one shared result-finalization function used by every runner. Apparatus failures must route to apparatus repair without spending a mod trial or returning the mod.

TEST_TOO_ORNATE_FOR_ITS_BAR
THEN: MIXED — it started reconsidering scenes and proposed judge rules, but the record does not show the excessive tests eliminated.
NOW: PARTLY BETTER — numeric bars, season-long acceptance and redundant scene coverage are explicitly opposed; minimum cost still depends on judgment.
CAUSE: CLAUDE.md: “The cheapest test that decides the bar is the test.” weak cause unless the scene author or reviewer applies it; elaborate tests can survive behind an unchallenged cheaper_why. “Gate: `src/RimMandrake/rimflow/bar_rule.py`” depends on bar_rule.py and addresses bar form, not all test cost.
REPAIR: live_plan.py check: reject acceptance scenarios that add no unique bar coverage, season-long acceptance, and missing cheaper-test evidence. Each refusal should identify the redundant scenario or the cheaper existing alternative.

SMALL_CHANGE_RERAN_EVERYTHING
THEN: MIXED — it landed a real ordering improvement and reported its limitation, but the measured replay still invalidated every scene.
NOW: PARTLY BETTER — fixing before the counted pass avoids some waste; it does not make Ignition’s 17 scenes or Graffiti’s 31 scenes independent.
CAUSE: CLAUDE.md: “After a pass, make all the repairs offline, as one batch.” Depends on the stage implementation; rows.md records that the ordering fix landed. No supplied cause reduces the actual dependency breadth. CLAUDE.md also says: “When the relation cannot be read for a check, that check runs again.”
REPAIR: report_cards.py and the scene-input declarations: fingerprint per-scene parts and their transitive shared inputs. Split shared staging code where it creates unnecessary coupling. A genuinely shared change must still invalidate its actual readers.

ONE_STAGE_ATE_THE_GAME
THEN: POOR — it handled rescues individually while its own brief drove the repeated expensive loop.
NOW: PARTLY BETTER — offline completion and a live plan now precede counted passes, but early recognition of a pathological stage still relies on remembering to intervene.
CAUSE: CLAUDE.md: “Do not run a live test beside each change. Do not fix the mod and run live again inside one pass.” Depends on report_cards.py’s live gate for the enforceable portion. weak cause: MEMORY.md: “third run at one stage = many hands plus an adversary”. It can skip that trigger by treating each rescue or resumed run as a different problem.
REPAIR: report_cards.py: detect a third unsuccessful attempt at the same stage and require stage-level diagnosis before another expensive pass. The path to pass is a repaired cause with offline red/green evidence, not another small rescue.

GATES_REFUSED_HIS_ORDER
THEN: GOOD — it found an alternate route and landed changes to all three gates.
NOW: PARTLY BETTER — ordered-fix routes now exist, but their discovery and applicability are not taught by the inlined configuration.
CAUSE: rows.md records “the launch flag `--ordered-fix "<why>"`, `./tweak --ordered`, `fresh_reader.py read --ordered`”. Depends on detached_helper.py, ./tweak and fresh_reader.py. weak cause: MEMORY.md: “a gate that refuses the Conductor's act is a defect: act by another route and repair the gate at once”. It can skip the new route because neither that line nor brief.md names its flags.
REPAIR: each affected refusal must print its exact ordered-fix command, its permitted scope, and the requirement to retain unrelated holds. Put the route in the refusal, where it will be encountered.

PUBLISH_DOOR_CHOKED
THEN: MIXED — it eventually landed a fix in the sitting, after spending a day measuring and naming the obstruction.
NOW: PARTLY BETTER — selective checks and a stated budget are concrete improvements, but the supplied record does not establish that queue waiting is inside the budget.
CAUSE: rows.md: “The door now has a 120-second budget.” Depends on ./publish. CLAUDE.md: “A check runs when its inputs, its file or an import changes, or when the relation cannot be read.” Depends on publish selection. Neither quoted line proves that a repair can land while the ordinary door is jammed.
REPAIR: ./publish: start the budget at enqueue, run each selected check once, and provide a repair path that does not wait behind the broken queue. An exhausted budget must name that path.

SPEND_BEFORE_A_CHEAP_CHECK
THEN: MIXED — it started repairs and eventually added a built-mod gate, but only after avoidable spending exposed the omission.
NOW: PARTLY BETTER — some cheap checks exist; the configuration does not establish one admission check covering target existence and executable test validity before scheduling.
CAUSE: rows.md records a “"mod is built" gate”; depends on its implementation. CLAUDE.md: “Ask "is this def in the game" through `game_defs.in_game(<Type>, <defName>)`”. Depends on game_defs.py and callers actually using it. Neither validates a poorly formulated request.
REPAIR: job admission and report_cards.py live-gate: verify the target exists, required build/deploy inputs are present, and the acceptance command can execute before allocating expensive work. Refusals should identify the missing prerequisite and its repair command.

LIMIT_OR_TARGET_CUT_THE_WORK
THEN: MIXED — it resumed unfinished work and investigated budgets, but arbitrary caps still stopped two 12-05 runs.
NOW: PARTLY BETTER — unsupported limits are prohibited, but default turn limits, art round caps and target-based premature completion are not shown to be checked.
CAUSE: conductor_cards/brief.md: “Each limit that you set (a cap, `--max-s`, a count, a cut of text) names the danger that it guards and the evidence that the danger happens, in the brief or the launch note. Else leave it off.” This works only when that card is opened and the limit is recognized as one it sets. Defaults and inherited targets can escape it.
REPAIR: detached_helper.py and artpiped.py: classify cap exits as checkpoints rather than completion while known work remains. Continue automatically within authorized spend and account lines; require a named danger for inherited turn or round caps too.

NIGHTLY_REDS_NOBODY_FIXED
THEN: GOOD — it launched work on all 52 within a minute; the later pause was his decision.
NOW: PARTLY BETTER — nightly scope is narrower and reading results is required, but neither guarantees that recurring red outcomes cause repair.
CAUSE: CLAUDE.md: “the nightly checks FINISHED mods only (`nightly_scope.py show`)”. Depends on nightly_scope.py. conductor_cards/diagnosis.md says to read “the nightly result”, but only after the diagnosis card is opened. A healthy timer promise does not by itself prove healthy test results.
REPAIR: nightly result handling: reopen one stable incident for each recurring failure cause and start its repair. Prevent another unchanged red run from being treated as a newly handled result.

ACCOUNT_SWITCH_STALLED_THE_FLEET
THEN: POOR — it identified flawed logic and explained the fleet stop without establishing a working automatic recovery.
NOW: PARTLY BETTER — alternative capacity is explicitly recognized, but the inlined files do not demonstrate a router that prevents a local preference from stopping the fleet.
CAUSE: weak cause: MEMORY.md: “never park Claude-class work for a Claude reset while Gemini or agy has room”. It can skip this by trusting the account plan’s fleet-wide refusal or failing to inspect another provider. Account reports “from accounts.py” depend on accounts.py; reporting capacity is not routing work.
REPAIR: accounts.py and launch admission: test every eligible account/provider before declaring a fleet stop. Apply leave lines to their actual account, and distinguish a preferred switch from a mandatory stop.

MACHINE_OVERLOADED_BY_LAUNCHES
THEN: MIXED — it introduced a hand-launch rule and measured bottlenecks, but nine hand launches still overloaded Archmagi on 12-04.
NOW: NO BETTER — the supplied hook list does not establish load admission for the prescribed detached Bash launch path.
CAUSE: no demonstrated cause for that path. settings_hooks.txt attaches block_agent_over_slots.py to “matcher=Agent”; brief.md normally forbids that tool. CLAUDE.md preserves “the machine-safety brakes”, but naming brakes does not establish which launches they cover.
REPAIR: detached_helper.py and the common allocator: make measured CPU, memory and disk admission mandatory and atomic for hand and scheduled starts. Route work to another eligible machine or wait for an admissible slot.

STEVEDESKTOP_NOT_USEFUL
THEN: MIXED — it launched two repairs, but twenty minutes after a direct request about a machine already underused for days.
NOW: PARTLY BETTER — it must use SteveDesktop and diagnose idle resources, but no supplied check establishes useful disk capacity or working throughput there.
CAUSE: weak cause: MEMORY.md: “no step may need a hand at its keyboard; DRIVE IT every session via testq submit”. It can satisfy that superficially by submitting something without establishing useful execution. CONDUCTOR.md’s idle-resource duty likewise depends on an unsolicited check.
REPAIR: scratch_clone.py and SteveDesktop’s lane admission: measure free space on the actual target disk and require a recent successful lane smoke job before reporting usable capacity. Failed capacity checks should start the existing repair path.

STATE_HE_COULD_NOT_SEE
THEN: MIXED — the Restricted now section improved visibility, but covered only part of the hidden or misleading state.
NOW: PARTLY BETTER — wake summaries and deadman promises expose some failures; effective hold scope, disabled switches and progress health are not proved complete.
CAUSE: CONDUCTOR.md: “`./now` shows the state on one screen.” Depends on ./now. CLAUDE.md: “If the promise dies, it reopens the same item”. Depends on deadman_check.py and what each promise actually measures. Neither establishes that a five-hour “running” job is healthy.
REPAIR: ./now and wake_screen.py: show effective controls with inherited scope and reason, plus last observed progress for running work. Flag stale progress and show which specific work each restriction prevents.

WRONG_NUMBER_TOLD_TO_HIM
THEN: POOR — it corrected numbers after he challenged them instead of checking their meaning first.
NOW: PARTLY BETTER — fresh readings reduce stale-note errors, but fresh tools can still return the wrong duration, category or interpretation.
CAUSE: weak cause: CONDUCTOR.md: “Answer from a reading that you take now, never a number from memory.” It can skip verification by treating a fresh tool result as truth. conductor_cards/diagnosis.md: “A round, zero or alarming number is a query bug until a probe shows that the instrument can see”. Plausible wrong numbers can escape that trigger.
REPAIR: account_usage.py and the numerical status generators: return typed readings with unit, scope, timestamp and source. Compute age from the actual run start, distinguish caps from expenditure, and reconcile category totals against distinct item IDs.

ACCESS_HE_HAD_TO_GIVE
THEN: MIXED — it eventually used the available access, but repeatedly waited for him to insist.
NOW: PARTLY BETTER — remote access, desktop capture and self-renewed login are explicitly permitted; no supplied recovery wrapper guarantees they are tried.
CAUSE: CLAUDE.md: “Never send him to a computer you can reach yourself”. weak cause: MEMORY.md: “revoked Codex/ChatGPT login: start the flow, open his Chrome, click through; never block or ask first”. It can skip this by accepting an authentication error as terminal. The screenshot command’s “always allowed, do not ask” permission does not itself invoke capture.
REPAIR: gpt_consult.py: on an expired-login result, start the authorized Chrome renewal flow and retry before reporting blocked access. Apply the same recover-before-escalation pattern to the existing opener and remote-access wrappers.

WINDOW_BURNED_ITS_CONTEXT
THEN: MIXED — the rebuild reduced standing context and added restart machinery, but the soft restart had not fired live.
NOW: PARTLY BETTER — goodbye hooks and durable wake records are concrete improvements; a live watcher can still defeat the quiet restart.
CAUSE: settings_hooks.txt invokes conductor_goodbye.py on UserPromptSubmit and handoff_restart.py on Stop; depends on those programs. conductor_cards/restart.md specifies “quiet: over 250k tokens, turn ended 10 min ago, his last message answered, no helper alive”. Depends on seat_restart.py and its actual scheduler. The same card says background commands hold that restart.
REPAIR: seat_restart.py: automatically checkpoint or stop restart-safe watchers when the quiet threshold is reached, then restart once pending answers are durably preserved. Do not require the window to remember to dismantle its own backstop obstruction.

HAND_WORK_NOT_MOVED_INTO_THE_PIPELINE
THEN: POOR — it agreed with the requirement while weekly launch counts stayed essentially unchanged.
NOW: PARTLY BETTER — repeated hand work explicitly owes machinery repair, but recording and pursuing that debt remain discretionary.
CAUSE: weak cause: CONDUCTOR.md: “A thing that you do by hand a second time is a defect of the machinery: start its fix.” It can skip this by treating related rescues as distinct tasks. conductor_cards/pipeline.md makes a hand act owe an item “within a day”, but only if the card is opened and the act is recorded; depends on maturation_hands.py where used.
REPAIR: maturation_hands.py, called obligatorily by launch and control wrappers: record every hand intervention, group repeated causes, and start one machinery repair on the second occurrence. Keep that repair open until the automated path succeeds on main.

A. Five most likely within a week

1. FIRST_LINE_CAME_LATE — the rebuilt rule already failed on nine of thirteen measured messages; nothing enforces an early response.
2. WALK_FAULT_THE_CONDUCTOR_COULD_SEE — the current pipeline can report green without inspecting the image.
3. SMALL_CHANGE_RERAN_EVERYTHING — real replay still invalidates 17/17 and typically 31/31; ordering improved, dependency breadth did not.
4. MACHINE_OVERLOADED_BY_LAUNCHES — detached hand launches have no demonstrated shared load check, while utilization instructions encourage immediate starts.
5. HAND_WORK_NOT_MOVED_INTO_THE_PIPELINE — hundreds of weekly hand launches meet a repair obligation that still depends on voluntary recognition and follow-through.

B. Missing crises

These are gaps in the record, not claims that they happened:

- Save corruption and failed restoration. “Save the game now” exposes the dependence on saving, but no row tests backup recovery or protection of a canonical save.
- A bad change escaping bypassed checks, followed by rollback. “Bypass all publish tests” appears; its downstream failure and recovery do not.
- Hard account exhaustion stranding unlanded work. “Will you get stuck?” hints at it; the account row covers routing and stops rather than proven recovery of interrupted work.
- Complete machine, disk or network loss. The rows cover slowness, capacity and access friction, not recovery after losing a host or its working state.
- Recovery overwriting another live change. “You just clobbered what I was typing” and the reversed clone move hint at displacement; no row follows lost software work through detection and restoration.
- An authority bypass admitting an act that should remain forbidden. The record demands bypassing foolish refusals, but never tests whether the bypass still respects a genuine hold or one of the five reserved acts.

C. Configuration conflicts

1. Stopped-mod fixes versus binding stops.

CONDUCTOR.md: “every hold and stop of his: a mod hold, a `./pipe` stop, his OWNER bridge hold, the account order and leave lines”.

MEMORY.md: “a required fix of a real failure lands at once even in a mod he switched off; never card him for it”.

The later, specific ruling can resolve this, but the configuration does not state its narrow precedence at the gate. That is the exact ambiguity behind CARD_ASKED_WHAT_WAS_THE_CONDUCTORS and GATES_REFUSED_HIS_ORDER. “Required repair without advancement” needs an explicit executable exception; blanket authority is too broad.

2. Reply first versus diagnose before writing.

CONDUCTOR.md: “If you do not know the answer yet, the first line says what you know and what you check now.”

conductor_cards/diagnosis.md: “## Five questions, before you write to him”.

The second instruction tells it to read, probe, stop work and launch a fix before writing. Distinguish the immediate acknowledgment from the completed diagnosis. Otherwise FIRST_LINE_CAME_LATE follows directly.

3. Direct cheap acts versus mandatory code delegation.

conductor_cards/brief.md: “Do small deterministic acts yourself (a close, a one-file fix, a resume): never launch a worker for an act that costs less than its brief.”

MEMORY.md: “"work it yourself" = design in the window, Opus/Sonnet subagent writes and lands the code”.

The memory presents delegation as categorical; the card provides the exception only after it is opened. This encourages the unnecessary delegation in STALL_WATCHED_NOT_BROKEN.

4. A finite judge review versus a repeating mod judge loop.

conductor_cards/brief.md: “A judge refuses flaws, not polish; one full look, then one check of the repairs, never a third look.”

CLAUDE.md: “For a mod's line items, the judge loop repeats via forks until a judge passes”.

The card does not limit “never a third look” to pipeline code. The always-loaded rule permits repeated mod validation. That unresolved scope can reproduce TEST_TOO_ORNATE_FOR_ITS_BAR or ONE_STAGE_ATE_THE_GAME.

5. Soft restart versus continuously renewed watchers.

conductor_cards/diagnosis.md: “A Monitor ends after 30 minutes: arm it again”.

conductor_cards/restart.md: “A background command of the window (a watcher, a poll) holds every restart but a goodbye.”

This is an operational conflict rather than a logical impossibility: obeying the monitoring routine can continuously suppress the intended quiet restart. It reproduces WINDOW_BURNED_ITS_CONTEXT unless the program resolves the collision.

The account lines also need clarification, but are not necessarily contradictory: a leave line can bind until the Conductor deliberately changes it with the required provenance. The missing distinction is between obeying the current line and having authority to amend it.

D. Card lines to cut first

walk.md:
“You may set or clear the mark: `early_look.py mark|unmark <Mod> <version> --why "..."`.”
Low-frequency command reference; available from tool help.

art_review.md:
“A taste call that is not his is a delegated call: a judge agent makes it, logged `--why "delegated: <class>"`.”
Duplicates the always-loaded delegation rule.

design_talk.md:
“Say so when you disagree, with your reason.”
Already explicit in CONDUCTOR.md.

diagnosis.md:
“Record each brittle tool behaviour in `design/specs/2026-12-02-brittle-tools-cleanup/record.md`, in its form.”
A secondary recording destination is less valuable than an enforced recovery or watcher lifecycle.

card_for_owner.md:
“A bare `--by-card` takes the card that he just answered.”
Convenience syntax; explicit card IDs are less ambiguous.

account_switch.md:
“A question that needs the standing analysis (rates, bleeds, a forecast) goes to Operations: a note headed `QUESTION FOR OPERATIONS` on the item `RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM`.”
Move this routing detail to the already-referenced operations skill.

pipeline.md:
“`./pipe model <Mod> fable|default --why "..."`: that mod's builders on Fable 5.2.”
Tool-help material, less valuable than launch admission and hold precedence.

brief.md:
“Count the findings of the first three such reviews; until then, that Codex keeps the rule is UNMEASURED.”
An initial measurement instruction that will age; the always-loaded rule already requires adjudicating Codex findings.

restart.md:
“The first prompt of a fleet launch and the prompt of a relaunch say this.”
Implementation commentary. The following source-location detail can live in conductor_restart.md too.

scheduled_check.md:
“The Dispatcher launches this run from the `Conductor` row of `src/RimMandrake/rimflow/dispatcher_schedule.json`”.
Schedule-location reference rather than an action the triggered run needs to perform.
```
