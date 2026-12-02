# Tweak process

Item `RIMMANDRAKE_BUILD_TWEAK_PROCESS_ONE_COMMAND_NO_FULL_REVIEW`. Owner, about 2:33 PM PST, 2026-12-01:

> Launch a CODEX run on the Slim route for small changes (relevant offline checks that were touched, blind review of
> ONLY the touched code for significant issues, and that's it. Optional human walk when a few of these are gathered
> together). We need this to be TRIVIAL to run, scripted and smooth, a formal part of the pipeline so we're not
> hand-inserting work into the pipeline and messing things up all the time. Use the CODEX design pass to make this robust
> given our current pipeline. How can we implement this properly, rigorously, and avoid the myriad niggling detail
> problems that plague us today? I don't want a review just saying 'oh you need more ceremony, tokens, and rigor.' I want
> to know how we can instead make this fast, reliable, and not break pipeline/ticketing/tracking/review processes. Worst
> case scenario: it keeps triggering full review cycles or reversions of version number or other utter nonsense. We
> should formally name this Verb/action: I'd like to call it a Tweak process, intended for art changes, parameter tuning,
> very small bug fixes with very clear code changes (obvious issues that jump out to a reviewer), dropping in one small
> check/test, etc.

## Route

`./tweak <Mod> -m "<change>" <edited paths…>` takes one prepared edit from the caller's clone. Use the existing art install and independent art decision for PNGs. The command determines its evidence from the edit and the current mod records. A Tweak has zero bars. An idea of his eligible for one new bar and one walk station goes through a fast add. An edit to a locked promise, a deciding test, a failed bar, shared machinery or an edit needing live evidence goes through the full pipeline. The refusal names the reason and the applicable route. The implementation item itself changes shared machinery and uses its normal publish and review rules.

Accept existing same-path artwork with a matching art install, a same-shape scalar tuning change, a local implementation fix with an offline check that reads it, or a small standalone offline check. Use shape and check reach, never a line count. Preserve existing checks and their red proof. For a new standalone check, use `design/concepts/<Mod>/checks/selftest_<name>.py` outside the deploy tree and the any-change pipeline globs, with its inputs in a literal `READS` declaration. Later Tweaks rerun the check when they change one of those inputs. When the live relation is unreadable, the Slim route cannot prove the change is offline. Unknown offline relation runs that check, unless the check is itself unmeasurable or already red. Read the change against other registered mod checks when their declarations can reach it. This catches shared imports and declared cross-mod inputs without claiming to infer all RimWorld runtime effects.

A polish Tweak includes its edited `version/polish.md` among the paths and gives a subject starting with `polish:`. The door keeps that prefix and allows only list-entry deletions in the polish file.

Pin the edit, use the same relation as the full lane, and run the selected offline commands in an isolated checkout. Use the certificate's content fingerprints too, since a file can be an input to the certificate even when symbol reach calls it untouched. A passing selected check can renew its exact content-bound evidence from the Tweak record. The existing test table, red proof and pass evidence stay where they were. Already-red evidence keeps its meaning. Existing publish checks run under the normal door.

Start Gemini in a fresh session for a Codex maker, with a zero-context patch and named promises. For a Gemini maker use a fresh Codex session. The first reader gives a pass, or fixes a concrete significant case and gives the smallest fix with a planted regression. Apply the plant in isolation, watch the relevant command go red, remove the plant, apply the fix and watch it go green. A new session on the other provider sees only that repair. If it finds another significant problem, it fixes it test first and the change leaves the Slim route with a flag. No third read. An incomplete or unmeasured read earns no receipt. Polish in changed code goes in the same work. A nit elsewhere is for that file's existing polish page. No review ticket is created by a Tweak.

The Scoped Tweak Door uses a temporary Git index, the shared push lock, the Git pre-push hooks and the same-mod landing fence. It takes no whole-tree slot. The offline proof and door checks read a checkout of their inputs from the candidate commit. Parse changed XML, run the static-state check for ratchet C#, the settings check for its named C#, the launch gate for a changed namespace line and both texture checks for a changed PNG under Textures. Run checks one at a time. Refuse pipeline paths by name and direct them to `./publish`.

Publish the patch and a single `design/concepts/<Mod>/version/tweaks/<id>.json` receipt together. Compute the ID from the change so replay cannot double-count it. The receipt carries current Design Version, paths, check readings, readers, date, and any deferred observations. The receipt is an annotation to the checked-in version. The pass tag remains the exact snapshot that passed, and the current work branch can have Tweaks beyond it. A Tweak cannot reopen a pass or change any version, round, pin, exam or station. A push attempt checks the tested content and fences same-mod or check-input drift before pushing. Recovery after an uncertain push reads the receipt on origin before it runs anything again. A local per-mod lock avoids paying twice for competing Tweaks, and current controls are read again at the landing fence.

`--deploy <Game>` uses the landed revision. It runs the deployment plan
and applies it after a completed plan that allows a write. The deploy tool reports planned copies with exit 1.
A retry after a sync uses the commit that carries the matching receipt and checks for newer payload or hold changes. A folded biome deploy uses `--compose biomes`. The deploy copies Mods files and respects the game hold. The status page reads receipts. `walk_stage.py tweaks <Mod>` lists a group of visual Tweaks in the current version for an optional look at existing stations. An offer creates no station, save, stage transition or exit condition. A later large change can read deferred observations in the same receipt directory. No alarm, ticket, new priority or timer consumes them.

## Trap census

Ran the named fixtures in the work clone and used small independent git fixtures for art, offline edits, and version reads. The repository tests supply fake installs, control stores, clocks and games. Rows marked **read** cover the remaining edge of a call chain.

| Current path | Current result and evidence | Tweak treatment |
|---|---|---|
| `rerun_relation.py:relate`, `build_match.py:judge_row` | Ran 156 relation and 95 build-match checks. In a git fixture a replaced PNG selected the check that named it, preserved the whole-mod row and preserved an unrelated offline row. An offline test edit inside the mod selected the whole-mod row, reproducing the 2026-11-24 lesson. | Refuse if any live row relates or cannot be read. Keep unaltered rows on their original hashes. Put new standalone checks outside shipped folders. |
| `judge_certificate.py:test_build,certify,run_offline` | Ran `test_build` on the art fixture. One input byte changed the hash. **Read** `certify` then refuses its old fingerprint, and **read** `run_offline` without resume would run the roster. | Run only related checks and refresh only a green stamp of that exact content from the receipt. Preserve red proofs and the table. |
| `designer_stage.py:stale_stage,repin`, `exam_retake.py:plan` | Ran `selftest_designer_repin.py`. The root can stale its own card and the re-pin fixture includes a voided exam. The ledger records `RIMMANDRAKE_REPIN_LOCKED_CHANGE_STAGES_CARD_REOPENS_STAGE_ONE` and `RIMMANDRAKE_UNLOCK_REPIN_VOIDED_EXAM_NEXT_OPEN_REFUSED`. | Reject changes to tree, sheet, pins, exam and locked bars before a reader starts. |
| `maturation.py:advance,round_scope,read_exit,landed_at_walk` | **Read**. Round scope reads changed bar or test definitions. A Stage 7/8 backwards move can also look for shipped source commits and demand a fresh read. | Keep bar and test definitions and stage records byte-identical. Qualify against live checks before landing. Recognize the recorded blind read when later scanning out-of-sitting commits. |
| `maturation.py:load,next_version,tag_pass`, `nightly_scope.py:finished_mods` | Ran `load` and `finished_mods` in a passed fixture after an art commit. Both still read passed. Nightly's fixture also kept an older passed version while the next was in production. **Read** next-version scope gating and tag writing. The 2026-11-25 pins lesson recorded four false C12 refusals after opening the next version. | No next-version action, no scope answer, no re-pin, no RC increment or tag write. |
| `maturation.py:walk_owed`, `walk_stage.py:save_decision,restart_why,joint_offer` | Ran `selftest_walk_stage.py`. A new deploy restarts before a look, a list mismatch can rebuild a save and station numbering is preserved in the grid. **Read** the tick path from owed rows to Stage 6. | Require zero related live checks, keep the normal save/build checks when a person chooses a look. |
| `fresh_reader.py:file_argv`, `new_machinery_review.py:file_review`, `filing_gate.py` | Ran the filing gate suite. A helper's ordinary fix ticket was refused without evidence and a live holder was accepted as evidence. **Read** the two review filers. | Receipt is the completed read of a mod Tweak. Pipeline changes stay on the usual review route. |
| `publish.py:text_only,tree_checks,pipeline_selection,land`, `polish_door.py` | Ran publish selection in the nightly fixtures and the polish suite, plus 80 publish fixtures. An `any_change` check can run on a mod path, and polish on the helper's own edit was returned and the commit undone. The 2026-11-17 and 2026-11-22 lessons record peer dirt and whole-tree checks. | Use the scoped checks and Git guards. Apply the landing fence again on push retry. |
| `control.py:blocked,admit`, `mod_owner_hold.py:held`, `maturation_dispatch.py:tick` | Ran the fast-add fixture, including held and passed refusals. Ran the control store suite and the fake tick suite, including OFF, an owner hold, one builder and a blocked certificate. | Read owner holds and current OFF switches, refuse on an admitted or started mod run, and recheck before publication. No tick entry or alarm is minted. |
| `maturation_now.py:fast_add_lines`, `fast_add.py:mod_place,open_fast_add` | Ran `selftest_fast_add.py`. A fast add on a passed version goes to its next-version list and the lane requires an eligible idea and one bar. **Read** the page projection. | Render Tweak receipts in the status view without adding acceptance criteria. |
| `publish.py:land` and overlapping writers | **Read** the ordinary replay path and retry loop. A clean git replay alone can carry a stale reading across a non-overlapping same-mod edit. | Recheck inputs, control and the complete candidate before each push. Another same-mod landing invalidates the attempt. |


## End-to-end proof

ExplosiveKnockback's 2026-11-25 polish notes identified a gap in the existing offline sweep. A hardcoded
`goodsReboundKeepPercent` could pass it. The live rules adapter still forwards that setting on the current source.
The new standalone check goes red with `100f` planted in the adapter and green against the shipped code.

```sh
./tweak ExplosiveKnockback -m 'Check that live rules forward the rebound setting' design/concepts/ExplosiveKnockback/checks/selftest_rebound_setting_passthrough.py
```

The proof used the finished command from a separate input checkout while the implementation's wider publish gate ran.
It landed `9d89575a1c989fb5fd4b92d1cfc6cb05c362140f`. The command ran one offline check and one Gemini session.
The ordinary publish counted 32 green checks. The 8.97-minute wall included 355 seconds waiting for a tree-check
slot, 35 seconds for the publish checks, and 23.4 seconds for the offline proof checkout while both kept trees were busy.
The commit changed the check and its receipt. Its parent and tip have the same stage, VERSION, test table and walk files.
