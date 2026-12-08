# RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES

## spec

Fourteen pipeline rules are stated two ways in the guiding documents, the role pages and the code. The read-only brief `docs/crystallize/2026-12-08-pipeline-brief.md` quotes each pair, says what the code does and gives options. The Conductor ruled on all fourteen on 2026-12-08. This ticket applies the rulings: it corrects each false or clashing line and changes the code where a ruling says so. Read the brief first; its line numbers are from origin/main 938563f487, so find each line by its quoted text.

The rulings:

1. **Looks of a judge.** For a mod's line items the judge loop runs until a judge passes; it stops on a circle, on the stage's spend line or on a real stop, as `judge_beside.py` does. Pipeline code and the coverage judge keep one look and one check of the repairs. Correct the lines that say two looks or "no third look" for a mod (`standing_rulings.md` Rule 2 and its "starts at 2" line, the stop-level line, and `design/RimMandrake/scene_look_judge_brief.md`). The scene-look brief keeps a stop rule only if the brief says that it judges pictures and is not the line-item loop.
2. **Which change gets a blind read.** A change to code gets one blind read by a provider that did not make it. A change to defs, art, settings or text gets its offline checks and no read. This is the rule of the direct line (`CLAUDE.md` §Known work is done directly), now applied to the Tweak: change `tweak.py` so that a Tweak with no code path asks for no reader, and correct the Tweak lines and the CHARTER "small change" lines to this one rule. The reader's provider follows the router. A provider is reserved only on a measured calibration (ticket RIMMANDRAKE_FIX_CODE_REVIEW_CALIBRATION_EXIT_FOUR_NO_VERDICT); leave the GPT trap in `tool_traps.md` and add that its evidence is four diffs with another prompt.
3. **Order and count of live tests.** The run that builds an item writes the item's offline test and the PASS and FAIL readings of its bar; those readings go into the matrix of the live plan. The dense live plan holds the scenarios. The first live pass runs every scenario once. The Stage 6 exit counts the newest standing verdict of each check, from any visit. Write this once in the pipeline spec; the other homes point at it.
4. **Routine events decide themselves.** X of Y: the scene contract marks X as needed or as a guard before the first run, and a shortfall then decides itself (needed: the scene does not pass; guard: the shortfall is recorded and the scene's other readings decide). Change `shortfall.py`, the tick line and the scene contract page; the Conductor gets a shortfall only when the mark is absent. Numeric floor lines stay advisory and reported; no calibration is owed until a measured failure asks for one; correct the owner named in `concept_floor.json` `_doc` and the Designer page. First-touch certification is the Conductor's: `first_touch.py` files the pass for the Conductor and `owner_queue.py` no longer counts it as the user's. Outside-review code branches land through the reader ticket that the lander files; correct `outside_reviewer.md`.
5. **An exception is written in the rule it breaks.** The Design Version rule names the fast add as the one way a bar joins a locked version. The helper rule reads: a helper works only the direct line it was launched on; it never takes or opens another line.

Home of each rule: the pipeline spec `design/specs/2026-11-13-maturation-pipeline.md` or the boundary page of the component. `CLAUDE.md`, `CHARTER.md` and `standing_rulings.md` keep one line and a pointer. Write no date, no quote of the user and no ticket id into a guiding document. A number that someone will change more often than a software version does not go into a document: leave it for the ticket RIMMANDRAKE_MOVE_STEERING_NUMBERS_TO_STORE_BRIEFS_POINT_THERE and point at the control store.

## verify

For each code change, a selftest that is red on the parent commit and green on the fix: a Tweak of one def file asks for no reader and a Tweak with a code path asks for one; a first-touch pass is filed for the Conductor and is absent from the user's queue; an X of Y scene with a mark decides its shortfall with no Conductor line, and one without a mark raises it. For the text, `python3 src/RimMandrake/Utils/check_doc_links.py` and the selftests that pin the edited files pass.

## criteria

- Each of the fourteen clashes of the brief has one statement of its rule, in the home named above; each other place holds a pointer or nothing.
- No line in the guiding documents says two looks, or no third look, for a mod's line items.
- The three code changes (Tweak reader, first-touch owner, X of Y mark) have their red-then-green selftests.
- One fresh reader reads the code fix once.

## refs

file: src/RimMandrake/rimflow/tweak.py
file: src/RimMandrake/rimflow/shortfall.py
file: src/RimMandrake/rimflow/first_touch.py
file: src/RimMandrake/Utils/owner_queue.py
file: design/RimMandrake/standing_rulings.md
file: design/specs/2026-11-13-maturation-pipeline.md
file: docs/crystallize/2026-12-08-pipeline-brief.md
