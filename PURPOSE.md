<!-- status: live -->
# What this repository is
- **RimMandrake is an agentic experimental software factory, and the thing it is building is a game.** Both halves of that sentence are the point. Read this page before any other document in the repo.
- Hold the repo's two intentions at the same time, on purpose.
- **To build the most comprehensive remake of RimWorld ever attempted.** Do not build the remake as a mod list. Build a coherent, hand-authored world with its own biomes, creatures, physics, factions, lore and fiction. Judge the remake on whether a player's experience is right.
- **To be an experiment in whether agentic factory pipelines can expand a *creative* project.** Almost every agent pipeline in the world works where the answer is known in advance. There, the only question is whether the code matches the spec. This pipeline works where the spec itself is the hard part. Taste is the acceptance criterion. Someone must *look at* the result to judge whether it is "correct".
- The repo is the user's passion project and laboratory. Here the user tries new ideas for agents, factories, orchestration strategies, workflows, delegation boundaries, judging, refusal, memory and measurement. The ideas that survive here inform the user's research elsewhere. Treat work here as deliberate experimentation: intellectual play, done on purpose.

## The declaration

This repo is an agentic experimental software factory pipeline.
This is not merely a game.
It builds the most comprehensive remake of RimWorld and is an experiment in using such pipelines to expand creative projects, not only requirements-driven software.
Its low consequence and step-by-step legibility make agent behaviour more understandable, interpretable and trustable.

## Why a game, and why this game

- Treat the choice of domain as the experimental design, not as a hobby that happened to need tooling. A colony sim on a desert world has three properties at once. Few other domains have all three; that combination is extraordinarily hard to buy anywhere else.
- **It is low-consequence.** An agent here cannot hurt a person or lose money that matters. An agent here cannot leak anything or break a system that someone depends on.
- Agents can get real autonomy here: the authority to decide, deploy, restart, judge each other and refuse. A wrongly drawn autonomy boundary costs little time and harms no one.
- Try dangerous ideas here *because* failures here are cheap.
- **It is deeply, intuitively understandable at every step.** A human can look at a screen and know instantly whether something is wrong: whether a creature moves wrong, whether the light is wrong, whether a biome feels dead, whether an explosion threw the right things. No expert gap lies between the work and the judgment of the work.
- Use the game as the instrument. The game renders agent behaviour into something that a person can see. So a person can catch an agent that is subtly, confidently wrong. That failure mode matters most. In a domain where only a specialist can tell, that failure is nearly invisible.
- **It is unbounded and creative.** No one outside hands down a finish line. So the pipeline must generate its own intent and argue the intent out.
- The actual research question is whether a pipeline can set its own intent and hold to it.
- Earn trust by watching, not by assertion. Together, the three properties make agentic behaviour more **understandable**, more **interpretable** (a person can see what the agent believed, and where the agent went wrong) and more **trustable**.

## What is actually being experimented on

- Read the machinery here as the subject of study, not as a mod repo plus some scripts. A visitor who expects "a mod repo plus some scripts" misreads almost everything here. Much of the machinery makes agent work legible and checkable. It does not exist to produce mod content faster.
- The recurring experiments follow.
- **Seats and roles instead of one assistant.** Named roles do the work. Each role has its own job, authority and context. The roles are the Conductorᴸ, the Designerᴸ, Operationsᴸ, the Dispatcherᴸ and the Test Pilotᴸ. The Dispatcher is the clock, with no AI in it.
- The role files are in `src/RimMandrake/rimflow/roles/`. The charter, the model policy and the Conductor's file are in `infrastructure/agents/`.
- **An append-only ledger as the memory of record.** Record every claim, close, finding, refusal and delegated decision as an event on disk (`rimflow`). The ledger is not a thing that an agent remembers. Sessions die; the ledger does not.
- **Blind judging and separation of maker from marker.** Keep maker and marker separate (`design/RimMandrake/delegation_policy.md` §4).
- **Written-down intent before the build.** Write each mod's *north star*ᴸ and **bars**ᴸ before the work rather than fitting them afterwards (`design/RimMandrake/standing_rulings.md` §A passing bar is an experience, never a tuning number).
- **Design Versionsᴸ.** Separate Convergentᴸ refinements from Divergentᴸ vision shifts per mod (`design/RimMandrake/standing_rulings.md` §Mod Design Versions use Semantic Versioning) so a pipeline cannot quietly redefine success.
- **Refusal as a first-class artifact.** Require structured refusals with repair paths (`design/RimMandrake/standing_rulings.md` §A fault of form is repaired where it is found).
- **Delegation boundaries, explicitly.** Test where human vs agent authority belongs (`design/RimMandrake/delegation_policy.md` §1–§3), keeping delegated calls distinct from user approvals.
- **Instrument distrust.** Treat a confident wrong measurement tool as the primary hazard (`infrastructure/state/facts/instrument_traps.md`; `design/RimMandrake/standing_rulings.md` §Broken tests are expected).
- **Proof over assertion.** Prove changes with functional scripts and offline checks first, then liveᴸ via the Bridgeᴸ and scripted sittings on two machines where offline checks cannot observe the fault, including screenshots a human can inspect.
- **Pipelines that fix themselves.** Let the pipeline repair defects in its own machinery rather than handing them off (`design/RimMandrake/standing_rulings.md` §Stops that the work did not cause).
- The orchestration strategy in use is the **Maturation Pipeline**ᴸ, whose work unit is a whole versioned mod (`design/specs/2026-11-13-maturation-pipeline.md`).

## What this is not

- **Not merely "a game."** Judge this repo and its work both as a game and as an agent experiment. The game must be genuinely good. An experiment whose output nobody cares about cannot test taste.
- **Not a requirements-driven software shop.** There is no external customer, no deadline and no scope document from outside.
- **Not a product, and not commercial.** The repo is a private passion project. It is built on RimWorld (© Ludeon Studios), played with all its expansions.
- **Not a worldgen toolkit.** Ship one fixed, hand-authored world (`design/RimMandrake/standing_rulings.md` §There is no worldgen feature, in any version).
- **Not a demonstration that agents are trustworthy.** The repo is an attempt to find out *when* agents are trustworthy. The attempt runs in the one environment where being wrong is affordable and being wrong is visible.

## Where to go next

| You want | Read |
|---|---|
| the rules every agent here obeys | `CLAUDE.md`, then `infrastructure/agents/CHARTER.md` |
| the words this project protects | `LEXICON.md` |
| the current pipeline design | `design/specs/2026-11-13-maturation-pipeline.md` |
| what we intend to exist | `design/README.md` and `design/INDEX.md` |
| what has been measured in a running game | `observed/` |
| the user's standing rulings | `design/RimMandrake/standing_rulings.md` |
| how the live game is driven | `infrastructure/GAME_STATE_WORKFLOW.md` |
| how debugging is done here | `design/RimMandrake/debug_process.md` |
| the ledger | `rimflow` (`src/RimMandrake/rimflow/`) |

**The tier rule, which governs every document here:** put each sentence in the tier that matches its kind. A sentence in the wrong tier makes the repo lie to itself. Keep the tiers apart. That is part of the experiment too.
- Put intent in `design/`.
- Put measurement in `observed/`.
- Put what a game can actually load in `deployed/`.
- Put material that we did not write in `research/` or `vendor/`.
