# Designer packet: the proof-scene contract
- The launcher injects this packet at stage 0 (the script audit) and stage 3 (planning).
- Write the proof-scene contract as data in `scenes.json`. `designer_stage.py` checks that data.
- Write no proof-scene contract field in `tree.json`. The schema of `tree.json` rejects unknown fields.

## Exploration versus acceptance

- **Exploration** (`kind: exploration`): a scene may be a labelled mock or a hand-staged demonstration, the Conductor's included. An exploration scene names the `question` that it explores. Whatever its labels, an exploration scene accepts no leaf.
- **Acceptance** (`kind: acceptance`): a named entry point in the mod's proof script creates the scene. Its fields are `staged_by: script` and `entry_point: "<repo path>::<function or scene name>"`.
- If the entry point of an acceptance scene does not exist, file its implementation as a build item. Name that item in `entry_point_item` before the acceptance review is scheduled.
- The check refuses a hand or mock scene with `kind: acceptance`.
- **Interaction** (`kind: interaction`): the scene joins two or more features. List their leaf ids in `features`. The scene accepts the joint behaviour of those features.
- Each feature has its own acceptance scene.

## Each acceptance or interaction scene

```
{"id": "ladder_climb", "kind": "acceptance", "requirement": ["<leaf id>"], "staged_by": "script",
 "entry_point": "src/.../validation.py::scene_ladder_climb", "entry_point_item": "<item, if the entry point is missing>",
 "start": ["pit depth 3, walls unclimbable without a ladder (asserted)", "pawn can climb ladders"],
 "action": "order the pawn into the pit", "expect": "the pawn uses the ladder: its path crosses the ladder cell",
 "control": {"case": "the same pit with the ladder removed", "expect": "the order is refused: no path",
             "rules_out": "the pawn climbing the wall without the ladder"},
 "restore": "remove pit and ladder, restore terrain from the recorded snapshot", "hold": "immediate | owner_review"}
```

- **Start**: give the scene a known, asserted starting state that suits it. "Cleared and dry" is one recipe. Do not use that recipe for flooding, vegetation, obstruction, fire or integration behaviour.
- **Control**: the control passes when the expected rejection or absence occurs. The control distinguishes the intended mechanism from a plausible alternative explanation, named in `rules_out`. A control that removes the object counts only when it rules out that alternative.
- Give the positive case evidence that it used the mechanism.
- **Hold**: `immediate` ends the scene at once. `owner_review` keeps the scene up for the user's review.
- **Recovery**: before a scene changes persistent state, the runner records how to restore that state with `designer_stage.py scene-begin <dir> --scene <id> --recovery "<what to put back>"`.
- A normal exit restores the state and closes the entry (`scene-end`). An `owner_review` scene is held instead (`scene-hold --until "<when>"`).
- After an interrupted run, the open entry stays. The launcher refuses every further run on the concept until the entry is restored or held.
- **Reset is housekeeping**. To reset or clean up a scene is the harness's job (save before, reload after). A reset is never a mod deliverable, a build item for the mod, a coverage gap, or a Problem or Polish finding.
- Write the `restore` line. No judge (coverage, blind Judge, scene look) refuses, fails or files anything for the `restore` line or for how a scene is reset. A judgement of reset per mod spends rewrite, exam and judge rounds on work that no player ever sees. Judges judge the asserted start and the control.
- A mod effect that persists in a real game (a scar that never fades, terrain that a mod corrupts) is a mod finding.
- On the quiet range, the range save is the reset (§Each scene on the quiet range, below). A scene outside a range uses `src/RimMandrake/Utils/modcheck/scene_snapshot.py`, which saves before and reloads after the scene.
- Mod settings are not in a save. A scene puts back the settings that it changed.
- If the mod's script lacks a part of a scene (a start assertion, a control), the stage 0 audit lists the part. Stage 3 files the build item. You write no code.
- Decide each live-only bar (`live_only: true`), and each experience or walk leaf of an old tree off the offline tier, by at least one acceptance scene. A showcase never stands in for that scene.
- **The four rules of a live scene** (`design/specs/2026-12-10-lean-live-visits/design.md` §The rules of a live scene; the user, 2026-12-10). Apply all four to the set of scenes:
  1. **Cover.** The scenes cover the mod's capabilities. Where a capability has a range, the scene is a grid over that range (water depths against pit depths).
  2. **Diagnostic.** Each bar has its own reading in its scene. A red reading names one bar. A scene whose one reading decides many bars is refused.
  3. **Few.** Write the fewest scenes that satisfy rules 1 and 2. One scene that decides several bars, each with its own reading, is preferred. Two scenes that only walk the same code path are a fault: cut one.
  4. **Spoiled is not failed.** Put independent readings first. When an early reading fails and a later reading can no longer be read, record the later reading `spoiled_by` the earlier one, never FAIL.
- After the build and the offline tests are complete, and before any live test, the builder lands this set as the version's live plan (`design/concepts/<Mod>/version/live_plan.md`) (`design/RimMandrake/maturation_context.md` §The test is built with the item; the live tests come last).

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Each scene on the quiet range

- Every live scene runs in its own **bay** of the mod's quiet range: one saved map for the mod and its small list (`design/specs/2026-12-10-quiet-range/boundary.md`). The range declaration is `design/concepts/<Mod>/version/range.json`; its scene names and bars equal the live plan's.
- Each scene of `range.json` writes these fields: `name`, `bars`, `size` (the bay, `[width, height]`), `disturbs`, `interferers`, `reads_needs`, and `module` (the repo path of the mod's adapter, which supplies `stage(session, bay)` and `read(session, staged)`).
- **`disturbs`** names what the scene changes beyond its bay: one or more of `fire`, `smoke`, `wind`, `weather`, `time`, `temperature`, `explosion`, `liquid`, or `none` alone. A `fire`, `smoke` or `explosion` bay gets a firebreak ring and stands apart. Weather, season, time of day and outdoor temperature stay pinned unless the scene names them here.
- **`interferers`** names what must be absent before the scene stages: `fire`, `hostile`, `downed`, `error`, `weather`. `scene.open` reads them and refuses with the interferer's name; it never clears one. A missing interferer reading refuses too.
- **`reads_needs`** is `true` only when a bar reads a need. Otherwise the cast's needs stay frozen.
- The range runs a **null run** (`null_ticks`, no scene act) before it is saved and after each load. Any fire, hostile, downed pawn, new or removed thing, error line or weather change fails it as a SITE fault before any scene runs. A scene never repairs its own site.
- **The reset is the range save.** A rehearsed range is saved once; each scene is read from that save and the save is loaded again after it. `restore` stays housekeeping: no judge judges it.
- Take the intent behind a scene from the approved requirement that the scene cites (`requirement`), or from the `question` of an exploration.

## The kind of a scene, in the test table

- The rule is in `design/RimMandrake/standing_rulings.md` §Live tests have three kinds. A Stage 6 check with no tag is kind A.
- In a check's `reads` and `exercises`, name the files that the check reads. Name a C# file by its parts (`F.cs::Type,member`). Never name a whole folder or `*`.
- Write the fields below on `tests.<id>` of `version/test_table.json`. The Stage 6 exit reads them.
- `test_kind`: `"A"`, `"B"` or `"C"`.
- For a kind B or C scene, write a `tag_evidence`. An empty one is refused. For B, write the things that spoil the run, what was tried to control each thing, and why that was not enough. For C, write the symptom, how many times it was seen out of how many chances, and where the trace is.
- For a kind B scene, write `budget`, the runs to spend on the scene. Write a whole number, before the first run.
- A check that reads a quantity (a share, a distance, a temperature, a rate) never decides on one bare number. Write the two readings it tells apart: the reading when the player sees the thing work and the reading when the player sees it fail, taken from the scene's own control or planted fault where it has them. The check decides with `src/RimMandrake/Utils/two_readings.py` `decide`: PASS or FAIL only when the reading stands clearly on one side, UNDECIDED in the band between, with the look (captures and a fresh judge) that decides it. A reading of 0.51 against a number of 0.50 is never a FAIL by itself (the user, 2026-12-10; `design/RimMandrake/standing_rulings.md` §A passing bar is an experience).
- Use `x_of_y` (`[X, Y]`) only for a result that is random by design (a yield, a drop chance). Write it before the first run, and write `x_of_y_mark` (`"needed"` or `"guard"`) beside it before the first run.
- With `x_of_y_mark: "needed"`, a shortfall decides itself as MOD FAILURE (the scene does not pass). With `x_of_y_mark: "guard"`, the shortfall is recorded and the scene's other readings decide (a standing SUCCESS passes when no MOD FAILURE or UNRESOLVED run exists). Only a shortfall on a scene with no `x_of_y_mark` escalates to the Conductor (`shortfall.py call`).
- Do not write `x_of_y_calls`. The `x_of_y_calls` field is the Conductor's record for an unmarked shortfall.
- Never put a kind C scene in a bar's `decides` alone.
- The tester tags a new scene B or C only on evidence.

## The cheapest scene that decides the bar

- Write the cheapest test that decides the bar (`design/RimMandrake/standing_rulings.md` §The cheapest test that decides the bar). The cost order, cheapest first, is: an offline test; a state read; one spawned or held pawn and one order; a staged event; a scene with many pawns; a raid. A game loaded with fewer mods than the full mod list is cheaper than a game with the full list.
- A scene that is not the cheapest carries `cheaper_why` on `tests.<id>` of the test table. That field says why a test earlier in this list, or a game with fewer mods, cannot decide the same bar.
- **`declared`** names the one interferer a scene needs (`[{"kind": "hostile", "def": "<defName>", "why": "<what the scene needs it for>"}]`; kinds in `site_watch.KINDS`), in a judge scene of `judge_look_scenes.json`, a `scene.open(needs={"declared": [...]})` and a live row. The quiet reading excuses only that thing; every other hostile (asleep, dormant or fogged too), lord, fire, downed colonist, storyteller left on or queued incident makes the run SITE (`design/RimMandrake/quiet_enforcement_2026-12-14.md`).
- Do not write a raid into a scene unless the mod's own function is about raiders. A hostile pawn that the scene spawns, holds or orders is not a raid.
- Run no scene that stages a raid until the tools can hold a raid still. A scene that must stage a raid carries `stages_raid` in the test table. That field says what the scene stages. The bar of that scene stays open until the tools can hold a raid still. Move each part of the bar that one ordered pawn can decide into a cheaper scene.

Enforced by: `src/RimMandrake/Utils/selftest_site_watch.py` (./publish and the nightly) for `declared`: `judge_beside.check_scene_contract` refuses a malformed list, and an undeclared interferer makes the run SITE; the section's older lines keep their own checks.

## The showcase set

- A mod's face is an **ordered list of showcases**. A showcase is a group of scenes from this file that the user judges as the mod's face. In `scenes.json`, write `"showcases"` and `"coverage_rest"` beside `scenes`:

```
"showcases": [
 {"id": "moat", "scenes": ["<scene id>", ...], "exercises": ["<inventory id>", ...], "source": ["OWNER:<tsn>"],
  "decision": "<record.json decision id>"},
 {"id": "...", "scenes": [...], "exercises": [...], "overlap_why": {"<inventory id>": "why staging needs it"}}],
"coverage_rest": [{"capability": "<inventory id>", "by": ["<scene id or leaf id>"], "why": "why an ordinary check is cheaper"}]
```

- **The unit** is a record.json inventory capability. Count as units every built entry (`impl: present`, whatever its scope) and every entry in scope (`approved`, `opened_by_owner`, `opened_by_conductor`).
- Only `coverage_rest` covers a built entry scoped `out`, by its removal or absence check.
- In `exercises`, name only the capabilities that the showcase's scenes use in play.
- **Showcase 1 is the flagship the user picked.** The first two bullets are the two routes to that pick.
  - The user's own pick: the showcase's `decision` names the record.json decision (speaker `owner`) that records the user's pick, with `"flagship": "<this showcase id>"`. The showcase's `source` shares that decision's `OWNER:<tsn>`.
  - Or the pick is a recorded delegated call, under the Evidence-for-Ask rule (designer.md, `RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME`). The call is an OWNER.jsonl event, per-ruling that item, about THIS concept. The event's why starts with `delegated: evidence-for-ask`. A decision records the event, with speaker `conductor`, `delegated: "evidence-for-ask"`, `"flagship": "<this showcase id>"` and source `CONDUCTOR:<tsn>`. The showcase's `source` shares that source. A decision that `answers` an ask names one in `record.asks` whose `evidence_against` is empty. (An ask that carries evidence waits for the user.)
  - Once recorded, that pick is settled: never ask the same choice again. Changed the user input reopens work, as designer.md says. The user's root approval is not a pick, by either route.
  - With no pick recorded, take the obvious pick by that delegated call. The Conductor writes the event of the call. In that case, ask the user at stage 2 only with concrete evidence against it, written in the ask's `evidence_against`.
  - Lock's first-touch certification is the Conductor window's act (`design/RimMandrake/delegation_policy.md` §2), never another agent's.
  - A mod whose only units are built but scoped out has no showcase. `coverage_rest` covers those units.
- **Each next showcase is chosen greedily.** Of the candidates, pick the one that newly exercises the most capabilities that no earlier showcase exercised. That showcase features only very different functionality. It shares with earlier showcases only the minimum needed to stage it.
- Take the overlap limit and the minimum new count from `src/RimMandrake/rimflow/showcase_rules.json`. `max_overlap` is the share of a showcase's exercised capabilities that earlier showcases already exercised. `min_new_after_first` is the minimum count of newly exercised capabilities for a showcase after showcase 1.
- When a showcase's overlap is above `max_overlap`, give every shared capability its staging reason in `overlap_why`.
- A scene the user named that is not orthogonal to earlier showcases stays a scene. It becomes a showcase only if it passes these rules.
- **Stop criterion: efficient coverage.** Add showcases until no candidate newly exercises at least `min_new_after_first` capabilities within the overlap limit. Then stop.
- List every capability left over in `coverage_rest`. Each entry names the cheaper ordinary scene or leaf check that covers the capability (`by`: a scene id here or a tree leaf id), and a `why`.
- **Interactions stay.** Orthogonality chooses showcases and deletes no check. Keep three things, whatever they share with a showcase: the per-mod `walk` leaf, every leaf whose point IS an interaction, and every `interaction` scene.
- `designer_stage.py showcases <dir>` prints each showcase's new-coverage count and overlap. Stage 3 and stage 5 refuse a showcase set that breaks these rules. The checks are these: showcase 1 must be bound to the user's recorded pick; a later showcase must newly exercise at least `min_new_after_first`; no later showcase offered more new capabilities at an earlier position; an overlap over the limit needs a staging reason for each shared capability; each `coverage_rest` entry must name a real scene or leaf and a why; every unit must be covered.
- The program does not judge whether two showcases are "very different" in play. The stage 4 exam and the user's review judge that.
- A Conductor instruction carries the user's authority. Record it with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`, never as the user's quoted words (`--owner-said`). The authority rules are in `designer.md`.

## TO HIS EYE: the eighth live outcome

A judge or the Conductor may grant `TO HIS EYE` after all program readings pass, with
no open error or unresolved cause. The run that built the check or scene cannot grant it.
The outcome completes automation; his walk decides the bar and the version.
Record `built_by` (all check and scene maker run identities), `program_readings`
(nonempty objects with id, verdict and evidence), `open_errors: []` and `cause_known: true`
on the source live row. Keep program readings separate from the picture judgement.
Use `to_his_eye.py grant <Mod> <check> --details <json> --judge <sealed-look-id>` for a
judge grant; omit `--judge` only in the Conductor window. The details contain category
(taste, tuning, art or behaviour), one yes-or-no question, measured, leaning, reason,
runs, hours, look_seconds (under 60) and pictures. The command supplies authority and
measurements from the recorded source, and refuses FAIL or UNRESOLVED readings.
The grant has verdict and outcome `TO HIS EYE`. The Exit block may say `to_his_eye`.
The walk station and brief retain the question, measurements and judge's leaning.
After his answer, use `to_his_eye.py answer <Mod> <check> --answer yes|no --owner-event
<tsn> --pictures <paths...>`. For no, record the walk's live fixer first and supply its
`--fix-item`; the normal walk-fault driver starts that fixer. The answer and pictures
stay in `design/concepts/<Mod>/eye_reference_pairs.jsonl` for the next version's judge.
Boundary and exact details: `design/specs/2026-12-10-to-his-eye/boundary.md`.
