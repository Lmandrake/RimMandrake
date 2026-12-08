# RimMandrake: the pipeline interfaces and escalations discussion, prepared

Read from origin/main at 938563f487 (Tue 2026-12-08, 6:45 AM PST). Every `file:line` is under
`/Users/mandrake/dev/RimMandrake/`. Nothing was written in that checkout. The labels come from
`docs/crystallize/CARRIED.md` (last bullet); the full slugs are in
`/Users/mandrake/ClaudeWork/crystallize/RimMandrake/2026-12-08-reconcile/parts/BRIEF.md`. The original paradox
write-up is not on this machine, so each clash was rebuilt from today's text.

Five decisions settle all 14. They come first. The items follow, in CARRIED order.

## The five decisions

**How many looks a judge gets** settles judge-two-looks-vs-loop-until-pass and false-never-a-third-look-for-mods.
Recommended: for a mod's line items, the loop runs until a judge passes. It stops on a circle or on the stage's spend
line, which is what `judge_beside.py` does. Pipeline code and the coverage judge keep one look plus one check of the
repairs. Cut "then the judge stops; what is left goes to the user" for mods. The danger behind the two-look rule (a
judge that keeps asking for polish) is already guarded by "flaws, not polish" and by the circle stops.

**Which change gets a blind read, and by whom** settles tweak-blind-review-vs-no-judge-for-small-change,
small-change-never-judged-vs-tweak-blind-reader and gpt-misses-defects-trap-vs-gpt-fresh-reader. Recommended: a change
to code gets one blind read by a provider that did not make it. Defs, art, settings and text get only their offline
checks, which is the user's direct-line card of 2026-12-05 ("Code yes, the rest no") applied to the Tweak too. The
reader's provider follows the router; a reservation is made only on a measured calibration.

**Live-test order and counting** settles stage6-every-scene-one-visit-vs-live-pass-every-scene,
every-scenario-in-one-pass-vs-no-exit-asks-every and live-test-with-item-vs-dense-plan-after-offline. Recommended: the
item writes its offline test and the PASS/FAIL readings of its bar. The dense live plan holds the scenarios. The first
pass runs every scenario once. The Stage 6 exit counts each check's newest standing verdict from any visit.

**Routine events never need the Conductor** (`CLAUDE.md:91`) settles x-of-y-shortfall-to-conductor,
numeric-calibration-by-conductor, first-touch-certification-by-conductor and outside-review-code-landing-by-conductor.
Recommended: decide each one at the earliest point, by a program or a role. X of Y gets marked "needed" or "guard"
when the scene contract is written. Numeric lines stay advisory and nothing is owed. Outside-review code branches land
through the reader ticket the lander already files. First-touch certification stays the Conductor's, and the code stops
routing it to the user.

**A lane's exception is written in the general rule it breaks** settles fast-add-bar-on-locked-current-version and
helper-does-not-work-direct-line-vs-direct-launch. Recommended: the Design Version rule names the fast add as the one
way a bar joins a locked version. The helper rule reads "a helper works only the direct line it was launched on".

Where the rules should live: in the pipeline spec (`design/specs/2026-11-13-maturation-pipeline.md`) or on the
component's boundary page. `CLAUDE.md` and `standing_rulings.md` keep a one-line pointer. None of the 14 is a control-store
setting today. The look count could become one (a declared `judge.looks.<kind>`) if the user wants a dial; Rule 2 of
`standing_rulings.md:1430-1433` already calls it "the number of looks (starts at 2)".

---

## judge-two-looks-vs-loop-until-pass

- **Rule A:** `standing_rulings.md:1415-1419`: "Rule 2, one full inspection, then one check of the repairs … Then the judge stops. What is left goes to the user as a short list, not to another judge." `:1433`: "the number of looks (starts at 2)."
- **Rule B:** `CLAUDE.md:659`: "For a mod, the loop repeats until a judge passes the work." Also `CLAUDE.md:711-714`, `builder.md:161-164`.
- **Still a clash.** `CLAUDE.md:788` and `conductor_cards/brief.md:40` split the two cases correctly, but Rule 2 and the fresh-judge section still say two looks for everything.
- **Code:** `judge_beside.py:2383` `run_judge_loop` says "no count of rounds ends it". It stops on a PASS, on three circle stops, or on the spend line `mod_pipeline.stage_ceiling_tokens` (`control_settings.py:583`). At a bar's third refusal it calls the neutral fixer. The coverage judge stops at `NOT_COVERED_LIMIT = 2` and `JUDGE_RUNS_MAX = 4` (`coverage_judge.py:100-101`), which can be overridden per mod through `pipeline_control.limit`.
- **Home:** the judge_beside boundary page, plus one line in the spec's Stage 4/5 and Stage 6 rows. The guiding files keep a pointer.
- **Options:**
  - (a) Loop until pass for mods; two looks for code and coverage. **Recommended:** it is what runs, and the circle stops guard the danger.
  - (b) Two looks everywhere, with the leftovers going to the user. This needs a code change and brings back user asks.
  - (c) A per-kind look count in the control store. This gives a dial, but it is new machinery.

## false-never-a-third-look-for-mods

- **The false lines:** `standing_rulings.md:3149`: "The stop level: one inspection, then one check of each repair by a new judge; never a third look at the same picture." `design/RimMandrake/scene_look_judge_brief.md:86`: "There is no third look. What is still open goes to the user as a short list." `standing_rulings.md:1419` (Rule 2).
- **Already fixed:** `CLAUDE.md:711`, `builder.md:161-164` and `conductor_cards/brief.md:40` all say "for a mod, until a judge passes".
- **Code:** as in the item above. For mods the loop has no look count. The scene-look brief's stop rule is marked UNTESTED (`scene_look_judge_brief.md:92`).
- **Home:** the same as the item above. The fix is one edit at each of the three false lines.
- **Options:**
  - (a) Fix the three lines to the split rule. **Recommended:** they are false against the running code.
  - (b) Keep "no third look" for the scene-look brief only, as a judge of pictures rather than line items. This is defensible, but the brief must then say it is not the line-item loop.
  - (c) Change the code to two looks. See option (b) of the item above.

## stage6-every-scene-one-visit-vs-live-pass-every-scene

- **Rule A:** `CLAUDE.md:751`: "When you judge the exit condition of Stage 6 … never ask for every scene in one in-game visit, or for one scene several times in a row."
- **Rule B:** `CLAUDE.md:692`: "Last, the live pass: one run of every scenario of the plan, as one batch."
- **Wording clash only.** Rule B tells the builder what to run. Rule A tells the exit what it may demand.
- **Code:** `build_match.py:1345` `_visit_rows` counts rows across visits and games. `maturation.py:6473` `read_ingame_exit` reads them. `builder.md:125` says later passes run only the changed scenarios. Neither rule has a setting.
- **Home:** the spec's Stage 6 exit row (`design/specs/2026-11-13-maturation-pipeline.md:329`), which already says "verdicts come from any visit". `CLAUDE.md` keeps the pointer.
- **Options:**
  - (a) Join the two rules into one line: "The builder runs every scenario once; the exit counts each check's newest standing verdict from any visit." **Recommended:** it matches the code.
  - (b) Cut `CLAUDE.md:751`, since the spec already covers it.
  - (c) Leave both as they are. Readers keep reading them as a clash.

## every-scenario-in-one-pass-vs-no-exit-asks-every

- **The same pair in `standing_rulings.md`:** `:1534`: "The live pass. One run of every scenario of the plan, as one batch." `:1719`: "No exit asks for every scene in one visit, or for one scene several times in a row." `skills/live-debugging-proof-harness/SKILL.md:230-231` and the brief text `maturation.py:2982` carry Rule A as well.
- **Code:** the same as the item above.
- **Home and options:** the same as the item above. The decision for both is one decision. Recommended: option (a), written once in the spec. `standing_rulings.md` §The test is built with the item and §Live tests (section 8) then point at it.

## live-test-with-item-vs-dense-plan-after-offline

- **Rule A:** `CLAUDE.md:691`: "The run that builds an item also writes its offline selftest and its live scenarios, which later join the formal tests." `standing_rulings.md:1510-1512`: "…writes its two tests: the offline test…; the live test, a bridge script that stages the case and reads state."
- **Rule B:** `standing_rulings.md:1536-1538`: "A scenario is dense… the plan is the smallest set. The Designer and the Stage 3 builder do not write one live scene for each bar." `:1544-1545` keeps Rule A and adds "It does not run the live scenario beside its change."
- **Code:** `live_plan.py:190` refuses a scenario whose bars other scenarios already decide. `maturation.py live-row` refuses a row whose check is in no scenario of the plan. `report_cards.py live-gate` reads OPEN only after the build and offline cards are complete and the plan has landed. So a live scene written for one item, outside the plan, cannot be recorded.
- **Home:** the spec's Stage 3 row and the live-plan boundary page (`design/specs/2026-12-03-live-plan-before-live-card/`).
- **Options:**
  - (a) The item writes its offline test and its bar's PASS/FAIL readings, which go into the plan's matrix. **Recommended:** it fits the gate.
  - (b) The item writes a draft scene that the plan absorbs or drops. This does extra work.
  - (c) Keep both rules. The clash stays.

## tweak-blind-review-vs-no-judge-for-small-change

- **Rule A:** `CLAUDE.md:667`: "A Tweak runs the related offline checks and one blind review of the change. A review repair gets one fresh read."
- **Rule B:** `infrastructure/agents/CHARTER.md:52`: "The pipeline never 'blesses' a small change. Never queue a small change for a Judge." `standing_rulings.md:811`: "A small change is a change whose check is a quick manual validation: an installed picture equals the user's pick, a value reads back, a file is deployed."
- **Partly a clash of words.** "Small change" (a read-back) is not "Tweak" (an art edit, a tune or a small fix).
- **Code:** `tweak.py:525` `pick_reader` takes the first provider in `READERS = ("codex","gemini","claude")` (`:503`) that is not the maker. The receipt needs one or two readers (`:425-435`). The read runs inline; nothing is queued.
- **Home:** the Tweak boundary page (`design/specs/2026-12-01-tweak-process/`). `CHARTER.md` keeps a pointer.
- **Options:**
  - (a) Rename the CHARTER's class to "a check-on-the-spot change" and keep the Tweak's read. This is the cheapest fix.
  - (b) The Tweak reads only code. Defs, art, settings and text get the offline checks only. **Recommended:** it is one rule across the direct line and the Tweak, from the user's card of 2026-12-05.
  - (c) Leave both rules as they are.

## small-change-never-judged-vs-tweak-blind-reader

- **The same pair from the other side:** `standing_rulings.md:806`: "A small change is checked by the agent that made it, and never waits for a run." `standing_rulings.md:3285-3287`: "…sends the changed patch to one blind reader. The reader fixes significant findings test first. One fresh reader reads the repair."
- **A third rule that bears on it:** `CLAUDE.md:98`: a known job that changes code gets one fresh read; one that changes "only text, data, art or records closes with no read".
- **Code:** the same as the item above.
- **Decision:** one decision with the item above. Recommended: option (b). Writing option (b) means a change to `tweak.py`, which is Divergent for the Tweak lane.

## x-of-y-shortfall-to-conductor

- **The rule:** `CLAUDE.md:735`: "When an X of Y scene ends short of X, escalate it to the Conductor. The Conductor decides if the mod needs X of Y or X was a guess. Hold the scene's pass until the Conductor records the call (`shortfall.py call`)."
- **The question is who decides.** `CLAUDE.md:91` says normal operations never need the Conductor.
- **Code:** `shortfall.py` says "The Conductor window only". It checks the act through `conductor_acts.check("x of y call")` (`:117`) and needs a why of at least `LK.WHY_WORDS` words. The tick writes "SHORT OF X OF Y (RAISE FIRST)" to the Conductor log (`:89`). There is no setting.
- **Home:** the scene contract (the `designer_scene_contract.md` role page) and the live-kinds boundary page (`design/specs/2026-11-23-live-kinds-exit-reader/`).
- **Options:**
  - (a) Keep the Conductor. Every shortfall interrupts the Conductor.
  - (b) A fresh judge decides, and the Conductor gets it only on a circle.
  - (c) The scene contract marks X as "needed" or "guard" before the first run (`CLAUDE.md:734` already writes X before the first run), so a shortfall decides itself. **Recommended:** no escalation is needed.

## fast-add-bar-on-locked-current-version

- **The rule:** `CLAUDE.md:631`: "The fast add lane refuses a current Design Version that is not locked (`VERSION.json` state), a held mod, a passed version and a bar with a number." `standing_rulings.md:3087`: "A fast add adds to the mod's records: one bar on the locked current version, recorded as the user's words."
- **The clash:** this crosses the Design Version rule that a Divergent change goes to the next version and never changes the version being built. `delegation_policy.md:48` makes "add a locked bar" a Conductor act.
- **Code:** `fast_add.py:251` refuses unless the stage is in `LOCKED_STAGES` (`:68`) and the state reads `locked`. The bar is added through `maturation.py lock-bars --add --source OWNER:<tsn>`. There is no setting.
- **Home:** the fast-add boundary page (`design/specs/2026-11-28-fast-add-lane/boundary.md`), plus one exception line in §Mod Design Versions.
- **Options:**
  - (a) Keep it, and write the exception into the version rule: the user's own fast-add idea is the one way a bar joins a locked version. **Recommended:** that is the purpose of the lane.
  - (b) Each fast add opens a MINOR version that holds only its bar. This adds version ceremony for one bar.
  - (c) Fast-add bars go to the next version. This kills the lane's speed.

## numeric-calibration-by-conductor

- **The rule:** `src/RimMandrake/rimflow/roles/designer_write.md:81`: "Numeric lines stay advisory until calibrated. The Conductor calibrates each line, on measured runs."
- **Code:** every numeric floor line in `src/RimMandrake/rimflow/concept_floor.json:7-12` carries `"advisory": true`. Its `_doc` reads "PROVISIONAL … advisory (reported, never blocking) until the five-mod calibration; Arbiter owns them", which names a different owner than the role page. `designer_stage.py:1506` checks only `evidence_mode`. No program calibrates a numeric line or clears `advisory`, and no setting exists. Whether the five-mod calibration ever ran: unknown.
- **Home:** `concept_floor.json`'s `_doc` and the Designer page. The guiding files keep nothing.
- **Options:**
  - (a) Build a calibration program, as for the judges, with the Conductor approving each line. This is new machinery.
  - (b) The Conductor edits the floor by hand, with evidence.
  - (c) Numeric lines stay advisory and reported, and no calibration is owed until a measured failure asks for one. **Recommended:** nothing has ever calibrated a line, and a limit needs its named danger.

## first-touch-certification-by-conductor

- **The rule:** `design/RimMandrake/delegation_policy.md:48`: "Among the rest, the Conductor does these acts: certify the first-touch Designer pass of a mod; …". Also `designer.md:181`, `designer_grounding.md:43` ("Certify with the user, or with the Conductor window") and `designer_scene_contract.md:86`.
- **Clash between the code and the docs:**
  - `first_touch.py:9` files the pass `needs=owner`, and its title reads "certify with the owner" (`:115`).
  - `Utils/owner_queue.py:380` counts the pass item as the user's, with the note "it stays his".
  - `concept_tree.py:915` `conductor_word` does take a Conductor act for the coverage certification.
- **Home:** the code and the designer role pages. `delegation_policy.md` keeps the line.
- **Options:**
  - (a) The code follows the docs: file the pass for the Conductor and take it off the user's queue. **Recommended:** certification is not one of the six acts, so it is not the user's.
  - (b) The docs follow the code. That makes a seventh act for the user.
  - (c) Drop first-touch certification and let the Lock stage and the coverage judge certify.

## outside-review-code-landing-by-conductor

- **The rule:** `src/RimMandrake/rimflow/roles/outside_reviewer.md:291`: "The Conductor lands each branch that changes code or a test, after a read."
- **Same file, other lines:** `:252`: "A reader on Archmagi lands that branch." `:249`: "…one fresh session that did not make the change reads the changed files once before the publish. No reader on Archmagi reads the result again."
- **Code:** `outside_review_lander.py:9-10` holds a code branch and files "one Workshop ticket per tip … for a reader who runs the changed test on Archmagi on the real code and on a planted fault". It writes a NEEDS CONDUCTOR line only when that filing fails (`:349-365`). It runs every 15 minutes as unit `rm-outside-review-land.service`. So the reader ticket lands the branch, not the Conductor.
- **Home:** the lander boundary page (`design/specs/2026-11-30-outside-review-lander/`).
- **Options:**
  - (a) Fix `:291` to match the code: the reader ticket runs the tests and lands. **Recommended:** it matches the running unit.
  - (b) The Conductor lands. This is routine work going to the Conductor.
  - (c) The lander runs the changed tests itself and lands, with no ticket. This is a later build.

## helper-does-not-work-direct-line-vs-direct-launch

- **Rule A:** `CLAUDE.md:103`: "A helper does not work the direct line. A helper fixes what it sees in its own run." Also `CHARTER.md:40`.
- **Rule B:** `CLAUDE.md:97`: "A `--direct` launch makes it `mine`… Launch an `open` line once, by one worker." `LEXICON.md:84` defines a helper as any run started with `detached_helper.py`.
- **Still a clash.** The worker of a direct launch is a helper by that definition.
- **Code:** `detached_helper.py:10-13` (`launch --direct` starts "its one worker"), `:4579-4588` and `direct_message` (`:2186`). The boundary page `design/specs/2026-12-05-direct-launch/boundary.md:30` already says "a worker never launches; it opens an open line".
- **Home:** that boundary page. `CLAUDE.md` and `CHARTER.md` keep one corrected line.
- **Options:**
  - (a) Reword to "A helper works only the direct line it was launched on; it never takes or opens another." **Recommended:** it is true to the code.
  - (b) Call the direct worker "the Conductor's hand" and not a helper. This adds a new term.
  - (c) Cut the line.

## gpt-misses-defects-trap-vs-gpt-fresh-reader

- **Rule A:** `infrastructure/state/facts/tool_traps.md:83-90`: "GPT review misses most defects and times out often; Opus is the second reader." It was measured with `gpt_consult` on diffs only, n=4, "indicative".
- **Rule B:** `CLAUDE.md:833`: "Codex and GPT may review pipeline code." `CLAUDE.md:240`: "Reserve a job for one model or harness only on evidence… Record the reservation in the guard that enforces it."
- **Code:**
  - `fresh_reader.py:366` falls back to provider Codex with `READER_MODEL` (`fresh_read_beside.py:32`) when `router.binds` is off, and `:419` reads with Codex by default.
  - `tweak.py:503` puts Codex first among readers.
  - The control store holds reservations (`router.reservations`, `control_settings.py:288`) for graphics and audio only.
  - The code_review calibration (`infrastructure/state/judge_calibration/code_review.json`) last ran at 11:47 PM PST on 2026-12-07 and exited 4 with no verdict.
- **Home:** a `router.reservations` row if a measurement supports it. Otherwise the trap file only.
- **Options:**
  - (a) Run the code-review calibration on each provider and reserve the fresh reader only if GPT measures worse. **Recommended:** the ruling demands this.
  - (b) Reserve Claude now on n=4. The evidence is thin and came from a different prompt.
  - (c) Retire the trap as stale.
