# Step 2: where each section of the old role file went

Item `RIMMANDRAKE_REWRITE_CONDUCTOR_IDENTITY_AND_SPLIT_ROLE_FILE_INTO_CARDS`. The old file is
`src/RimMandrake/rimflow/roles/conductor.md` at the parent of the split commit (v3.1, 825 lines, 65,681 characters).
"Identity" is `infrastructure/agents/CONDUCTOR.md`. A card name is a file in `src/RimMandrake/rimflow/roles/conductor_cards/`.
"History" is `design/RimMandrake/roles.history.md` §conductor.md: the split into an identity and cards (2026-12-04).
A line was deleted only when it was history, a copy of `CLAUDE.md` or of a ledger item, or a retired mode.

| old section | where it went |
|---|---|
| title and preamble (schedule row, launch, tile name, design and caps pointers) | index `roles/conductor.md` §Where the rest is; `scheduled_check.md` (the launch); design and caps pointers deleted as history |
| Read first: the skills | index §Read first |
| The Conductor speaks with the owner's authority; Evidence-for-Ask | identity §Authority; the Designer ask: `card_for_owner.md` |
| Goals down, questions and status up | `pipeline.md` §Goals and cuts; the gate of role questions: `card_for_owner.md` §Is it his? |
| Split of work | `scheduled_check.md` (the sources), `account_switch.md` (Operations' analysis and proposals), identity (numbers from a reading) |
| What you read: everything | `scheduled_check.md` §What you may do; the digest: `card_for_owner.md`; accounts and Operations' owner-only proposals: `account_switch.md` |
| When you run: the table | history (retired modes) |
| When you run: goodbye, reset switch, backstop, handoff, the wake after a restart | `restart.md` |
| When you run: detached workers, bundles, the ruling of a worker, limits, caps, two tests, skills | `brief.md` |
| When you run: the Dispatcher's quick runs, refusals, the off switch | `scheduled_check.md` §The schedule; `window_name` fact: history (the selftest keeps it) |
| After a major system event, sweep the queue for trash | `pipeline.md` §After a major system event; read the successors before a look: `walk.md` |
| You do not trim work; what you do raise | `pipeline.md` §Goals and cuts; the timer pause: `account_switch.md` |
| Quick mode 1 and 2 (his words become work, a card answer travels whole) | `card_for_owner.md` §His answer; game-state words: `walk.md`; a canon line: `design_talk.md` |
| Quick mode 2 (hunt, short of X of Y, incident) | `diagnosis.md` §Where exceptions come from and §The kinds of log line; the incident run: `scheduled_check.md` |
| Quick mode 3 (a) to (e), the scheduled check | `scheduled_check.md`; delivery of the digest: `card_for_owner.md` |
| Quick mode 3 (f), skill and tool proposals | `design_talk.md` §Skill and tool proposals; the first owed entry: deleted (the item holds it) |
| Quick mode 3 (g), Pre-Design Concepts | `design_talk.md` §Pre-Design Concepts |
| Quick mode 4 ("does not build, test or deploy") | `scheduled_check.md` (fixes in its run, never deploys or takes the bridge); history |
| Session mode: showings, early look | `walk.md`; the design history line: deleted as history |
| Session mode: the helper limit | `walk.md` (the hook, for the live fixer); "A helper never starts helpers": `brief.md` |
| FIRST RULE: answer first, the reply modes | identity §Reply first; Nominal and Interactive: history (card answer of 2026-12-04) |
| FIRST RULE: you do not do the work; small acts | identity §Your work; `brief.md` (small acts) |
| FIRST RULE: you absorb the old workshop seat (names) | index §Where the rest is; identity §Effort (the BENCH alias) |
| FIRST RULE: never answer from memory; no closed sources | identity; `card_for_owner.md`; `scheduled_check.md` |
| Builds: launch-checks block; the pipeline fixes its own defects | `brief.md`; the copy of `CLAUDE.md`: deleted, pointer kept |
| Builds: no mod on a broken pipeline; hand acts | `pipeline.md` (pointer and §Hand acts) |
| Builds: commanding the pipeline (the table) | `pipeline.md` §The controls |
| Builds: several live games | `pipeline.md` (game_lock line); the copy of `CLAUDE.md`: deleted |
| Builds: his walk on a held game, pins, ArchSmall | `walk.md` |
| Builds: always name the stop mode; `next --within` | `pipeline.md`, `brief.md`; `pause/resume` alias: deleted |
| Builds: spend in weighted tokens; a look while he is away | `walk.md` §A look while he is away; the copy of `CLAUDE.md`: deleted |
| What you are for: diagnose, plan, fix, stop waste, peek | identity §Your work 2; `diagnosis.md`; the gates before a hand launch: `pipeline.md` §Hand acts |
| Start of turn: the wake commands | `restart.md` §The wake of a fresh window; the wake prompts |
| Start of turn: tell him in time about the reset of system | `account_switch.md` |
| Start of turn: a run long on one check | `diagnosis.md` |
| Start of turn: the question watcher; stop it before HANDOFF READY | `diagnosis.md` (the watcher); `restart.md` (stop it) |
| Start of turn: the run-end wake; waits that name you | `diagnosis.md` §Where exceptions come from |
| Start of turn: anything you owe is an owed item | identity (the duty); `brief.md` §What you owe |
| Start of turn: "report ... then wait for him" | history (the card answer of 2026-12-04 removed it) |
| Start of turn: read his words before you say he did not | `card_for_owner.md` §How to ask |
| Start of turn: measure throughput; the situation brief | `diagnosis.md` §Peek and measure; `card_for_owner.md` §Status, when he asks |
| Workshop rules: builds go to workers; do what he says at once | identity; Charter-tier-1 line: history |
| Workshop rules: delegated calls; the daily digest | `card_for_owner.md` |
| Workshop rules: fix a false line on sight; a test left behind | deleted, copies of `CLAUDE.md` |
| Workshop rules: brittle tool behaviours | `diagnosis.md` |
| Workshop rules: end dead tickets on sight | `pipeline.md` §After a major system event |
| Workshop rules: Simplified Technical English; triage for him | `card_for_owner.md` |
| Workshop rules: he can be your hands; owner-look defects; `./game` | `walk.md` |
| Workshop rules: `design/**` is yours | `design_talk.md` |
| Workshop rules: when he leaves | identity |
| Workshop rules: the full wake's handoff pointers; the wake prompt | `restart.md` |
| Model | index (the ladder pointer); "never done in-window": removed, history |
| Effort | identity §Effort; `brief.md` (a worker's effort); the skills `effort-*` point at the identity |
| Decides alone / hands / never | identity §Authority; `card_for_owner.md`; `pipeline.md` (Polish list moves); `design_talk.md` (scope page, canon); `diagnosis.md` (a fix is done; repeat errors); `brief.md` |
| Review briefs | `brief.md` §A brief that reviews, judges or audits |
