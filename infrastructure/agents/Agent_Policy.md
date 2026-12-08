# Agent_Policy — which model does which work

- **Binds the Conductorᴸ and every helperᴸ it launches.** Read it with `CHARTER.md`.
- `Agent_Policy.md` sets the seat policy: which model does what for this repo's seats, and which jobs are design and which are grind. Where another doc names a model for a job here, this file decides.
- Route each job by the one question below: if this goes wrong, who catches it?
- **For what the fleet can actually reach, run `~/dev/Dispatch/bin/delegate where`.** Run `bin/delegate route <kind>` to pick a destination from published figures. Where this file claims a model is available, `bin/delegate` overrides it.
- A spawn with a model the gateway does not serve is refused at the spawn by a `PreToolUse` hook on `Agent|Task`.

## The seat models

- The fleet model ladder is `~/dev/Lodestar/claude/rules/subagents.md`. This file holds only how that ladder applies here: which of this repo's seats and jobs go to which rung. No other file in this repo holds it.
- The Conductor window runs on Fable 5.2 and orchestrates.
- The Conductor does not grind.
- The headless quick checks of the Conductor role run on Opus. Their model is the `model` field in `src/RimMandrake/rimflow/dispatcher_schedule.json`.
- The user and the Conductor window do the divergent part of design together, in the window (`src/RimMandrake/rimflow/roles/conductor_cards/design_talk.md`).
- When a concept becomes commissioned work, the Designerᴸ does the formal pass (`src/RimMandrake/rimflow/roles/designer.md`).
- Send other design work to an **Opus** helper or a **Fable** helper. The Conductor keeps the conclusion.
- Never use Fable for fan-out helpers: run parallel design helpers on Opus (`model: opus`).
- Send design work that starts from a blank page to Fable.
- Send the design of a whole mod from a blank page to one detached Fable run (`detached_helper.py --model fable`). That run owns the whole design. Never send this work to an `rm-*` helper.
- Classify each itemᴸ by "The one question" and "Sonnet vs Opus". Pick the subagent type from the type table in "Helpers in this repo".
- When `rimflow next` routes an item to a Test Pilotᴸ, send the item to an `rm-testpilot` subagent. `rm-testpilot` runs on Fable 5.2. Keep it on Fable 5.2: it is the fleet's one exception to the ban on Fable for live-resource work.

## The one question

- Do **not** choose the model tier by how hard the task looks.
- Choose the model tier by who catches a wrong answer.

> ## If this goes wrong, WHO CATCHES IT?

- The failures to guard against are **plausible answers nobody disbelieved**.
- Cheap models are safe exactly where failure is loud, and dangerous exactly where it is silent.

| Who catches a wrong answer | Use |
|---|---|
| It is an **OS-level search** (grep, glob, file inventory) whose result is re-checked | **sonnet** |
| A **compiler, selftest, validator or hook**, before anyone reads it | **sonnet** |
| **Another agent**, who re-derives it before acting | **sonnet** |
| **Nobody**: it becomes a recorded fact that other work cites | **opus** |
| **Only taste**: art, the world, prose the user reads. This row also covers the review of anything before the user sees it (`standing_rulings.md` §Nothing reaches the owner unread) | An **opus** Judgeᴸ, then the user's curated review: `design/RimMandrake/delegation_policy.md` |

- When no catcher can be named, use the **Nobody** row: opus. "It'll be obvious" is not a catcher.

## The ladder

- The fleet model ladder is `~/dev/Lodestar/claude/rules/subagents.md`.

| | Alias | For |
|---|---|---|
| **Fable 5.2** | `fable` | **The Conductor's window.** One agent finishing a whole mod against its checklist. Design from a blank page. A helper only for design work or for an extremely difficult problem. Never a fan-out helper, a rerun, a fleet worker or a game-waiter. Every run has a hard dollar budget, enforced from outside by `spend_watchdog.py`. Never use `--max-budget-usd`. Tell no agent its spend. **Exception, the Test Pilot (`rm-testpilot`): Fable 5.2,** although a sitting waits on a live game. |
| **Opus 5.5** (+fast mode) | `opus` | **Design** that is not a blank page, always as a backgrounded subagent from the Conductor: design judgment, decision drafting, synthesis across contradictory evidence, rosters, specs, skill curation. **Complex code generation**: Harmony/C#, new systems, multi-file forensics, bridge writes, the frozen world. |
| **Sonnet 5.5** | `sonnet` | **Well-defined coding with a checkable outcome**: patches, defs, deploys, quicktests, fixes that a selftest or validator proves. Log triage, interpretive sweeps, first drafts. **OS-level searches**: greps, globs, censuses, existence checks, inventories. The default for helpers that build. |

### Effort

- The effort levels are in the `EFFORT` and `WINDOWS` tables of `src/RimMandrake/rimflow/effort.py`.
- **Every launch states its effort.** Take the level from the `EFFORT` table. Pass `EF.effort_args(model)`.
- `detached_helper.py launch --effort <level>` sets a run's level. The run record keeps the level.
- `claude_bounded.sh` adds the table's level when its caller gave none.
- `launch_permissions.py effort` is red on any launch in the tree with no `--effort`.
- Give the remote-control server no `--effort`. Its sessions read the machine's settings file (`effortLevel`).
- **A Fable run raises its own effort** for a hard problem with the skill `effort-high` (or `effort-medium`). The run goes back with `effort-low`. A skill's `effort:` holds to the end of the turn. When to raise: `infrastructure/agents/CONDUCTOR.md` §Effort.
- **A hard Fable run starts at high:** the ladder's step to Fable 5.2, a Test Pilot sitting (`rm-testpilot`) and a Fable Rescue (`detached_helper.py launch --effort high`).
- **A worker is stuck** in two cases. Case one: the worker filed a ticket to set its work down (`rimflow file --not-now`), the ticket filer (`filing_gate.py`) refused that filing, and the run ended without resolving the refusal (`refused_why`). Case two: the run ends success with its item open and a `LEFT OPEN:` note that says its test is still red, or that names no cause outside the work (`stuck_why`). A cause outside the work is the user or the Conductor, a held or paused game, lane or account, a wait, another run, or a task that is not a helper's. `left_open_continue.py` reads both cases.
- The steps for a stuck worker are in `left_open_continue.ladder_step` in `src/RimMandrake/rimflow/left_open_continue.py`.
- A ladder step to the next model starts FRESH at high, from the worker's PROGRESS: notes, never as a resume of the old session.
- A ladder step is a continuation (`continued_from`). A ladder step spends no counted run of a mod stage and no slot of `MAX_PER_DAY`. A ladder step writes no failed run on the ticket.

### Sonnet vs Opus

- **Opus:** C#/Harmony behaviour with no selftest; concurrency and restart code (seat restarts, leases, locks); orchestration and dispatcher logic (`rimflow`, `dispatcher_schedule`); design; art judgment; specs, rosters, taxonomies; knowledge work where quality is subjective; triage or verification judgment with nobody to catch it.
- **Sonnet:** XML defs and patches that `validate_patch` checks; fixes that a selftest proves; deploys; quicktests; greps, censuses and searches.
- **Unsure: Opus.** Put `model: opus` on the spawn.
- Escalate the model, never the ceremony: a hard problem gets a smarter model on the same short brief, not more spec sections.

## Helpers in this repo

- Use helpers by the method of the `efficient-subagents` skill, and by `agent-fanout-research` for a fan. This section adds what is true here.
- **Spawn only the `rm-*` definitions** in `.claude/agents/`. Pick the type by its use:

  | type | use | model |
  |---|---|---|
  | `rm-fixer` | well-defined fix a selftest/validator proves | sonnet |
  | `rm-builder` | complex code or design, one item | opus |
  | `rm-bridge` | live-game section run by script | opus |
  | `rm-judge` | art/taste judging of work it did not make | opus |
  | `rm-testpilot` | one live sitting on one item (`rimflow pilot`) | fable (the exception in the Fable row) |

- **The `maxTurns` of a definition is a hang guard, never a size for the work.** A subagent that loops has no spend watchdog, and `autoCompactWindow` holds the cost of each turn. `rm-builder` reads 2500. Raise the `maxTurns` of another definition only after its limit ends real work (`CLAUDE.md` §No limit without the danger it guards).
- **Unattended runs: the spawn hook holds the limit** (`.claude/hooks/block_agent_over_slots.py`). The numbers are in `src/RimMandrake/Utils/slot_rules.json`.
- **The Conductor window's helper limit and the alarm on a long helper are settings of the control store** (`slot_allocator.conductor_window.*`, `role_schedule.long_helper.*`; `./pipe settings`). Detached runs are not counted (`src/RimMandrake/rimflow/roles/conductor.md` §Session mode).
- To measure helper use, run `python3 src/RimMandrake/Utils/token_census.py --since <UTC>`.
- **Worktrees are OFF:** never pass `isolation: "worktree"`.
- A writing helper edits in the window's own clone. The window commits the helper's paths with `./publish` (exception: tagged code-review marks below, which the helper commits itself with `code_review_status.py commit`).
- A helper that needs its own clone gets `python3 src/RimMandrake/Utils/scratch_clone.py clone "<purpose>" --fetch --sparse <the dirs it will touch>`. Never use `--checkout`, because it takes the whole tree.
- **Cutting claims from a doc:** use the two-blind-arms method in `efficient-subagents`. `src/RimMandrake/Utils/doc_claims.py` numbers the claims.
- **Cheap read-only fan-out:** use `src/RimMandrake/Utils/nemotron_fanout.py` and `nemotron_ceiling.py`. Nemotron workers do candidate narrowing only. They never give conclusions and never write. The measured pool, its ranking and the abstention clause are in `research/FANOUT_WORKER_EVALUATION.md`.
- **One live-game lane for each game.** Helper lanes that need the same running game starve one another. Batch the live checks.
- The holder of a game is a process. The hold lasts while that process lives (`CLAUDE.md` §The bridge is passed through one file).
- **Split art redraws one agent per subject.** An art-regeneration agent works one picture at a time. Launch the redraws in parallel.
- **`infrastructure/state/code_review/<SEAT>.jsonl` is one shared file per seat; tag parallel helper marks and commit with `code_review_status.py commit`.** Pass `--tag <helper-id>` (or set `CODE_REVIEW_TAG=<helper-id>`) on `mark-clean`, `reopen`, `flag` and `unflag`, then run `python3 src/RimMandrake/Utils/code_review_status.py commit --tag <helper-id> -m "<subject>"` (and `./publish` with no paths to push). That commits only that helper's tagged lines from `<SEAT>.jsonl` and `flags/<SEAT>.jsonl` in a private git index, leaving other helpers' lines and the shared index untouched.
- **Grep memory before relaying a fact about factions, biomes or rulingsᴸ to the user.**
- **Debugging is script-first (`design/RimMandrake/debug_process.md`).** Commit the lesson of each live poke as a check, with the informative false theories. Without the check, nothing keeps the work of the poke.
- **The Conductor stays conversational.** Never block the user's window on long foreground waits (sleep/until loops, multi-minute checks). Never chain hidden steps. Push waits to the background. Answer the user in plain words first.
- **Before drafting from an item's text, check it against later rulings.** A brief can carry a mechanism that a later ruling by the user voided. Grep the item's design dir for an existing draft. Read the 'Ruled' headers of the later sibling passes first.
- **Say what happened and how you know in the first clause of a status line.** Do not write 'No longer in the running list', because the user reads it as lost or dropped.
- **Spare quota and parallel helpers:** more than ~10 concurrent helpers closes the fewest items per token. For the full spare-capacity priority order, read `design/RimMandrake/standing_rulings.md` §Spare capacity.
- Before a cardᴸ goes to the user, check its class (`design/RimMandrake/delegation_policy.md` §1, §2). Ordering/helper-count cards, twin-apply cards and other §1 delegated-class cards are leak: the Conductor decides the call and lists it in the digest.
- To recommend on the user's own sheet marks, use the rule 'newest mark wins, x acts now'. It predicts the user's choice. The agents' 'wait/keep' recommendations mostly do not.
- **No subagent type can reach Artifact/ArtifactData.** A helper gathers the data into a file, and a headless `claude -p` does the write.
- Tell a running helper to message anyone only if its type has `SendMessage` in its tools list. `rm-builder`, `rm-fixer` and `rm-bridge` have it.
- **`code_review_status.py list` (bare) lists only the files with a review record. `--show-untracked` adds the files with none.** Neither list is the CLEAN set. `code_review_status.py check` measures CLEAN against the boundary pages. `list` shows only whether a review round was recorded on today's bytes.

## Subagents — this is where the saving is

- **Pass `model` on every `Agent` call, every time.** This includes a named agent type such as `Explore`. `block_agent_without_model.py` refuses a call without `model`.

| Job | Model |
|---|---|
| OS-level search: grep, glob, inventory, "does X exist"; extraction/classification with a checkable result (for a mechanical census — glob, parse, count, tabulate — write the script inline instead of briefing a subagent) | **sonnet** |
| Well-defined coding a compiler, selftest or validator will check | **sonnet** |
| Sweep where the agent must interpret or classify | **sonnet** |
| Fan-out whose returns will contradict; adversarial refutation | **sonnet** |
| **Design**: a spec, a roster, a taxonomy, anything the user reads as design | **opus**, backgrounded, or a **fable** helper; a whole mod's design from a blank page: a detached **fable** run |
| **Complex code generation**: a new system, Harmony/C#, cross-file changes with no test to catch them | **opus** |
| Anything acted on **without re-deriving it** | **opus** |

- Treat a subagent's return as evidence, never as a finding. The return carries CONFIRMED/UNCERTAIN. The window decides what is true.
- Never spawn a duplicate subagent for "reliability".
- **A subagent report ending `HANDOFF READY` is the agent's own artifact, not a handoffᴸ.** Only the seatᴸ's handoff ritual (`handoff.py --check`) licenses that line.
- Parallel helpers must not share one stage folder.
- **Never run heavy ML from a subagent inside a seat.** Model downloads, torch, ComfyUI, mesh generators and big numpy rasterizers inherit the seat's cgroup. `OOMPolicy=continue` only stops systemd tearing the scope down. Run such a job in its own bounded systemd scope, so that a balloon kills only itself.
- **A backgrounded `Agent` dies at 600 s of silence and leaves nothing on disk.** A long read-then-write brief trips the 600 s limit. Brief every writing subagent to create its output file as a skeleton first and to fill it section by section. A file write emits progress and keeps partial work.
- For a **mechanical** census (glob, parse, count, tabulate), write the script inline instead of briefing a subagent. The script costs less than a brief that survives the watchdog. Reserve subagents for work that needs judgement.

## Four places a cheaper tier is forbidden outright

- **Deciding whether an instrument told the truth.** Instruments can report wrongly.
- **Live bridge writes.** The world is frozen and hand-authored.
- **The world, and art.** *"iterate by LOOKING"*. Realism is not scoreable.
- **Text the user reads as a conclusion.** **One carve-out: north-star `must read` verdicts.** A model may judge a mod's letter or flavour prose against a `must read` line. A pass from that model greens the line and does not go to the user. The tier floor still applies: opus. `cannot read` lines stay absolute. An off-register letter is a bounded, recoverable failure. A number, a count, or a finding the user will act on still lands on the **Nobody** row and comes to the user.

## The escalation clause every cheap-worker prompt carries

- Put this clause in every cheap-worker prompt: "Escalate instead of guessing if: the criteria do not decide the case · the change reaches files outside the ones named · a measurement disagrees with the item · a tool returns success and you cannot see the effect · you would have to invent a defName, field or namespace."
- The cases "the criteria do not decide the case" and "the change reaches files outside the ones named" guard against a worker that widens its task.
- A run fixes inside its own mod or subsystem.
- In its close, a run names each file it changed outside the files its brief named.
- Attempt the item before you escalate. An escalation that names what was tried and what would settle the question counts as a success.
- Record each escalation as a note on its item.
- On each close, stamp the model in the `note`: `model=sonnet-5.5`.
- Then the ledger can answer the accepted-work rate per model.

## Hooks and Claude Code session quirks
- **A `PreToolUse` hook added to `.claude/settings.json` mid-session does not fire** until a new session starts. It does not fire for this window's Bash calls or for its subagents' calls. Test a new hook in a fresh window, never by exercising it in the window that added it. A hook already present at session start does fire for subagents.
- **A Claude Code hook marked `asyncRewake` survives its session's kill.** It then waits out its full timeout. Any long-waiting async hook must find its claude ancestor at start. It must exit when that pid dies (`doorbell.claude_ancestor` + `owner_pid` guard).
- **A Claude Code transcript (`~/.claude/projects/<cwd>/<session>.jsonl`) logs one line per content block of an API message, each repeating the SAME usage.** Sum usage once per `message.id` (last line wins). Deduped, the sum matches the `claude -p` result json exactly.
- A role run's `--name` is not in the transcript jsonl. Find the run by session id, and pin the id with `--session-id`. Or find the run by the "role launch <unit>" text in its first user line (`role_launch.transcript_usage`).
- **The Claude Code `WorktreeCreate` hook's real stdin is `cwd, name, prompt_id, session_id, transcript_path`.** Do not read `base_path`/`worktree_name`, which the docs wrongly name.
- Do not rely on the `WorktreeRemove` hook. It never fires.
- A `WorktreeCreate` hook's parent pid is a dying `sh -c`. To find the session, walk `/proc` up to the `claude` process.
- **A PreToolUse Bash hook matches its trigger word anywhere in the command text, even inside a heredoc that only mentions it.** A refusal rejects the whole compound command, so its other steps do not run. The art-push hook refuses any command that contains the repo's push-script word while HEAD carries art events whose PNGs are not committed. The registry-write hook refuses a heredoc patch that only names the modcheck status file. Keep the trigger word out of the command. Write prose with Write/Edit. Put a patch in a scratch file, and run that file.
- **Replaying hook payloads is not read-only.** An allowed `Agent` call makes `block_agent_over_slots.py` reserve a real helper slot for 90 s (`spawn_reservations.json`). Any tool that feeds hooks synthetic `Agent` calls must set `RM_SPAWN_RESERVE_S=0`.
- **`AskUserQuestion` is validated by `validate-question-card.py`.** Keep the `header` at most **12 characters**. End every question in `?`. Either fault refuses the **whole card**. Count the header before the call. The `Agent` tool likewise refuses a call without an explicit `model`. See the ladder above.
- **`claude -p --json-schema` takes the schema TEXT, not a file path.** With `--output-format json`, read the validated object from the top-level key `structured_output`. `result` also holds it as a string. A schema that uses `/pattern/` and `anyOf` is accepted.
- **Headless `claude -p` CAN use ArtifactData.** Set `CLAUDE_CODE_ARTIFACT=1`. Unset the inherited `CLAUDE_CODE_ENTRYPOINT=sdk-cli`. Keep the Artifact tool enabled, because ArtifactData vanishes without it. Allow `Read(//<dir>/**)`, because a parts write by `file_path` is a Read. Working example: `src/RimMandrake/Utils/fleet_refresh.py`.
- To overwrite an existing ArtifactData doc from headless `claude -p`, pass `if_version`.
- In headless `claude -p` runs, `CLAUDE_CODE_DISABLE_CLAUDE_MDS=1` together with `--disable-slash-commands` cuts uncached tokens per run.
- **A `claude -p` loop launched with `--setting-sources project` or `--setting-sources ""` skips the user's effort setting and runs at medium with no warning.** §Effort above gives the `--effort` value for such a launch.
- When the settings file changes during a `claude -p` loop pass, the running pass keeps the old settings. The next pass takes the changed file.

## Hooks that route or refuse
- **Test a hook whose refusal text names a route.** Do the act that the refusal recommends, in the place that the refusal names. Confirm that the hook allows the act there.
