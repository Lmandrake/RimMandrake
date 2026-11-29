# Human OK skips automated checks

- **Name:** Human OK skips automated checks
- **Kind:** new pipeline
- **Gets:** A human who oversees a mod can say "this is ok", and the pipeline counts the named checks as decided by him, so that a mod does not wait for long automated steps that he has already judged.
- **Added:** 2026-11-29
- **From ticket:** RIMMANDRAKE_RETURN_TO_ONE_MOD_SO_TOKENS_LAST_UNTIL_WEDNESDAY (his words came in the same sitting)
- **Code:** partly, MEASURED 2026-11-29 by reading `src/RimMandrake/rimflow/maturation.py`: `maturation.py advance <Mod> --owner-said OWNER:<tsn>` lets his OWNER event, when it is newer than the stage's exit reading, override the clause `exit_met`. No override exists for the clauses `build_match` and `steward_confirms`, and no command records "these named checks are passed by his word".
- **Last offered:** never
- **His answer:** none yet

## His words

2026-11-29, about 6:24 AM PST, typed in the Conductor window:

> I am interested in incorporating a human component into the pipeline so that a human overseeing something in mod
> development can shortcut long slow automated steps. Especially if they have already gotten repeatedly stuck. A human
> "this is ok" should be sufficient to skip many automated checks. Not merely "a different later check." For FlowWorks
> right now what is having trouble passing that I might help with by being a superior judge and live repair support if
> any?

## What the idea is

- A human looks at the mod (in the game, or at a result) and says that a thing is ok.
- His word decides the named checks. The pipeline does not run them, and does not replace them with a later check of
  the same thing.
- The idea matters most where an automated step is long, slow or has been stuck several times.
- The human can also be a judge that is better than the automated one, and can give repair support in a live sitting.

## The case that showed it: FlowWorks on 2026-11-29

MEASURED with `maturation.py next FlowWorks` at 6:27 AM PST 2026-11-29:

- In-game visit 14 ended with 41 of 41 checks PASS at 4:07 AM PST.
- The stage exit still read not met. Three clauses refused:
  - `exit_met`: two mod fixes made in the sitting (for the checks `sc_one_surface` and `sc_canal_fire`) each owed one
    fresh reader. A follow-on run had worked on those records for over 2 hours.
  - `build_match`: 41 cases read, 6 counted, 35 "to run" again, and first a deploy of the walk folder, because the
    deployed build was not the source at `fa179cafc1`.
  - `steward_confirms`: none in the request.
- No check of the mod was failing in the game. All that stood between the mod and his walk was record work and reruns.

A second case of the same morning: the signed long-play cuts. A run found that an edit of a locked mod's `tree.json`
voids its whole Cold Reader exam (`design/specs/2026-11-24-oversized-scenes/locked_mods_recipe.md`), although he ruled
the cut himself.

## What is known about a design (the Conductor's first thoughts, not a design)

- His word must count as the result of a check, not as a pause of it: a row "PASSED BY HIS WORD", with his words and
  their time, that every stage exit and the build match count like a PASS.
- Scope: his word names what it covers (this mod, this build, these checks or "all in-game checks of this visit").
- The rule "After a change, only the checks that the change touches run again" already says when a row stops
  counting. The same rule can end his word: it stands until a change touches what the check reads or exercises.
- The pipeline must never wait for him. His ok is an accelerator that he may use; a stage that needs it is a defect
  (`CLAUDE.md` §Mods keep their own state: do not make the owner the memory of the list).
- An offer: when a check is stuck (three non-pass runs in a row, or a run long on one check), the pipeline could offer
  him the choice "look at it yourself and rule" beside the Test Pilot route.
- His ok can be wrong. A waived check's fault can reach a passed version. A list of what stands on his word, per mod
  and version, keeps that visible.
- What exists to build on: the owner override of `exit_met`; `./pipe grant <Mod> look`; ceiling releases; the rule
  "His word and the Conductor's act are not refused"; the fast add lane; the joint walk.

## Open questions

- Which checks may his word never cover (a load with errors, a save that does not load)?
- May the Conductor's act do the same, or his word only?
- Is his word per check, per bar, per visit or per stage?
