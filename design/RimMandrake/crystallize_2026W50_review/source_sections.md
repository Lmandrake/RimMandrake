# Source: Crystallize 2026W50 sections 4 and 5

Read 2026-12-15 through `mandrake@archmagi-wsl` from
`/mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/CYCLE_REPORT.md` (Status: FINAL).
This is the report as written, not current instructions. Its earlier measurements are historical.

## 4 His sheet

Every row below waits for a yes. Nothing on it is one of his five acts. In this repo the Conductor decides the weekly
sheet rows (his card of 2026-11-28, "Conductor decides, digest (Recommended)"), logged `--per-ruling
RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`, and his digest tells him after. This helper decided none of them
and records no answer.

### 4a. Landed without asking, listed so the Conductor can revert any of them

Each is a false line, dead pointer or retired name corrected to what disproves it (the skill's table lands these
without asking): `d4bcaf9c9d` (11 role files, 13 skill files), `0bc5edfecc` (the weekly brief, `builder.md`),
`b5cde3b7a2` and `eaefea0776` (CLAUDE.md, 14 rows), `b87a9dd0e0` (two lines of `standing_rulings.md`), `a066aaa6bf`
(7 lessons corrected in place, 4 twins merged). Before and after of each: the commit messages and the job reports.
The code fixes (`df2365dadf`, `35aa942b8f`) and the fresh readers' repairs (`d3bc3a3f44`, `7dba751325`) are §2 rows.

### 4b. Strongest rows, in the order to decide them

1. `walk_brief.md` (roles_conductor S1): a program writes the walk brief since `6a6e084d378` (2026-12-01); the role
   still says a fresh reader writes it, and `maturation.py` still quotes his ruling of 2026-11-17 for one fresh read.
   A clash between his ruling and a later program route: the Conductor decides which stands.
2. CLAUDE.md clashes J4.1–J4.9, J4.16–J4.17, J4.20–J4.22 (below): pairs of rules that give opposite orders in one
   situation, found by the listers [each with its guess of how sure].
3. Skills_live L1–L3: a setting write taints the whole game process (five lessons, three mods); the undraft/redraft
   clash; run `lint_calls.py` before a live pass (FlowWorks lost 13 live runs).
4. Skills_modding: renaming a mod's About.xml name breaks its FindMod patches; the 1.7 ModsConfig reset and log format.
5. `using-rimflow` S2: add the `rimflow direct` verb (new ruling "Known work is done directly").

### 4c. Job 2 rows, by group, verbatim from the helper reports

### roles_conductor (report `D:\ClaudeWork\rimmandrake\conductor\crystallize_2026W50\job2\roles_conductor.md`)

#### SHEET row S1 (no edit). No LAND: every path, flag and verb resolves (maturation.py advance flags, build_match.py check — under walk_brief.md
--mod, walk_pens.py --check/--stage/--save, look_changed_labels.py show --mod --save, look_notes.py, walk_twins.py, rule
2e, WALK_BRIEF_HEADINGS = the role's four headings, clause walk_items_closed) [measured]. The one lesson that names it
(20261206T035926Z, judge calibration reset) is homed in standing_rulings.md and is not about this role [measured].

#### SHEET

S1. walk_brief.md: the role says a model reader writes the walk brief; since 2026-12-01 a program writes it.
- before (lines 6-10): "Stage 7 judges nothing. ... Stage 7 has one task left: one fresh read that writes the user's
  walk brief." and (line 19) "You are ONE fresh reader." and (lines 94-95) "Then run `python3
  src/RimMandrake/rimflow/maturation.py advance <Mod> --to his_walk --by <SEAT> ...`".
- after (proposed, a new paragraph after line 10): "Since 2026-12-01 a program writes the walk brief from the records
  (`maturation.py walk-brief <Mod> --out <path>`, `written_by: program`). The pre_human report card then advances the
  mod to his_walk. This role runs only when the Conductor launches a fresh reader by hand to write or replace a brief."
  (Or delete the role and its references, if the Conductor rules the fresh read retired.)
- evidence: commit 6a6e084d378 (2026-12-01, "slender: read the stage exits ..."); spec
  design/specs/2026-12-01-pass-and-walk/brief.md "Rule text owed: ... A program reads the stage exits and writes the
  walk brief."; maturation_autonomy.py:2183-2192 writes `M.render_walk_brief` when no brief exists; maturation.py:2558
  "NEXT (automatic): the program writes the walk brief and reads the exit to his walk"; maturation.py:7104 accepts
  `written_by: program` [measured]. Against it: maturation.py:6765-6768 still quotes the owner's 2026-11-17 ruling
  (RIMMANDRAKE_FOLD_STAGE_SEVEN_INTO_WALK_BRIEF_NO_VETO) "One fresh read, by an agent that made none of the evidence
  writes, writes his walk brief", and design/RimMandrake/maturation_pipeline.md:78 and :233 still name the role [measured].
- why it needs a yes: this is a clash between an owner ruling (a fresh read) and a later program route, and the fix
  changes the role's meaning. A reader of the role now writes a brief that the program already wrote, or waits for a
  launch that never comes [guess ~70%]. The "Rule text owed" line of the spec was never paid into the role [measured].

S2. conductor.md (the lesson's named home): a research page that names a risk files its guard the same day.
- before: no such line.
- after (proposed, a new bullet under "## Where the rest is" or in conductor_cards/design_talk.md): "- A research page
  that names a risk and its cheap guard files the guard as an item on the day that the page is written."
- evidence: lesson infrastructure/state/lessons/20261203T221115Z-CONDUCTOR-research-names-risk-file-its-guard.md (home:
  src/RimMandrake/rimflow/roles/conductor.md). The page rimworld_new_version_research_2026-10-20.md named the Steam
  auto-update risk and its pin; no item was filed; on 2026-12-03 Steam put 1.7.5028 on ArchBig, one Archmagi game was
  lost to 1.6 work, and a live pass waited on a refused launch (item RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG).
  No card or index line says it now (grep "research page|names a risk": 0 hits) [measured].
- why it needs a yes: a new rule (a lesson added to a role). Space: conductor.md is 2888 of 6000 chars; design_talk.md
  is 3998 of 4000, so that card has no room without a cut [measured].

#### lesser — under SHEET
- operations.md: lesson 20261204T043300Z (timers.failed_units rings on the third missed run of a minute oneshot; read
  awaiting_retry/units in series/timers.jsonl) is in neither operations.md nor skills/rimflow-operations (grep 0 hits);
  its home is the skill, outside this group [measured].
- operations.md:449 files items for known fixes; the new ruling "Known work is done directly" (`rimflow direct
  open|close`) may apply to Operations' own repairs; not checked against the role's runs [guess ~40%].

### roles_workers (report `D:\ClaudeWork\rimmandrake\conductor\crystallize_2026W50\job2\roles_workers.md`)

#### SHEET: row 3 (below). — under builder.md

Evidence read since the last pass [measured unless marked]:
- 25 commits since 2026-11-30 touch the file. Today's three (4d4c560367b, 83c3a8bc9f7, 956757c33f8) moved three
  standing-ruling sections into it. The stubs in standing_rulings.md point to `builder.md` §The Test Pilot is a
  permanent way of working, §When you are stuck and §The work; all three resolve. The moved text repeats no earlier
  line of the file; "its eleven-step procedure" matches steps 1 to 11. `maturation.OFFLINE_MODEL_SOURCE`,
  `maturation.brief_text`, `maturation_autonomy.fixer_brief` and `design/RimMandrake/rescue_delivery_record_2026-11-26.md`
  exist.
- Every path and tool that it names exists (14 paths checked). `holder_context_ceiling_tokens` is 400000 in
  `modledger.json`; `report_cards.py wait` returns within 50 minutes (WAIT_WAKE_MAX_S = 3000) and gives exit 5 when the
  tick waits on the run. Both match the text.
- The two non-root pointers resolve: `skills/live-debugging-proof-harness/SKILL.md` §The scene contract (heading "The
  scene contract: kinds, outcomes, hunts") and `conductor.md` §Effort.
- list_onboard.md names "setting Work Bundle, from its step 3" and "A refusal has a reason": both exist.
- Two lessons have this file as their home:
  - 20261203T190527Z-BENCH-scene-suite-that-decides-every-bar.md (census each sentence that names a thing the player
    sees against the code that draws it). The census block of 2026-12-03 (6cbef8d0bf8, 5b1d86a7517, after the lesson)
    folded it: `build_state.md` holds one row for each effect of `plan.md` with "the file and symbol that do each
    effect" [guess ~80% that this covers it]. A sharper word is under "lesser".
  - 20261206T052850Z-BENCH-fresh-reader-s-repair-can-edit.md: NOT folded. SHEET row 3.
- Owner events since (fresh judge beside the game, report cards, build then offline then live, mod-built check, the
  fresh read beside the run, the warm wait exit 5): each is already in the file by its own commit. Not evidence.
- The other 13 lessons that name "builder" have other homes (skills, instrument_traps, maturation_dispatch, using-rimflow
  traps) or no role content.
#### SHEET: row 5 (below), low rank. — under code_review.md

Evidence read since the last pass [measured]:
- The two new rules (selftest hygiene flags a file only with a concrete harm; a rare input flags no file) are already in
  the file (lines 64-75, commits 6feacd781a6 and 17b71b6d41a). Folded at filing: no evidence.
- Every CLAUDE.md and standing_rulings section pointer resolves; every named path exists; `./publish` holds the
  `risk:` polish refusal (src/RimMandrake/Utils/publish.py).
- Lesson 20261203T164049Z-BENCH-legacy-fresh-read-ticket-whose-reader.md: a reader that published its test-gap test
  cannot then `mark-clean` that test file. True of the code of now [measured: review_identity.maker_refusal refuses a
  self mark when the reader's session made the file's last commit]. Line 60-61 says the reader marks "the test file
  that gained the test included". It is not false (a mark before the publish passes the maker check), and the refusal
  text itself names the repair (`fresh_reader.py read --fix <sha> <path>`). Met once, low cost: SHEET row 5, last.
#### SHEET: rows 1 and 2 (below). — under list_shape.md

Evidence read since the last pass [measured]:
- Two lessons since the last pass are about holds that a shaping run must observe. Line 34-35 reads: "Observe the user
  holds and pipeline stops, including after a home or a requirement changes." Neither lesson is in the file or in the
  W49 diffs, and both are true of the code of now:
  - 20261203T190552Z-BENCH-pause-item-pipe-off-item-x.md: `control.run_scopes` adds only `item:<the spec item>`, so a
    pause on a parent item does not reach the items that it caused.
  - 20261206T021933Z-BENCH-owner-s-mod-hold-reaches-workshop.md: `mod_work.hold_reading` falls back to the mod heading
    only for an unplaced home, so a held mod's ticket with a `game:<need>` home reads as free.
- A third lesson (a simulated ledger, role_unit) has its home in a lane-bundle sweep, not here.
- All tools and flags in the file exist (`cli.py shape --parts --size`).
#### SHEET: row 4 (below). — under outside_reviewer.md

Evidence read since the last pass [measured]:
- The whole file (396 lines) was read. Every path and tool exists: `cli.py provider --to {claude,codex,gemini,none}`,
  `gemini_scan_census.py --list`, `new_machinery_review` (is_review, brief_text), `outside_review_lander.py`.
- The Work Desktop landing (through `./publish` after a fresh read; a branch only when publish refuses) agrees with the
  Conductor's rule of 2026-12-02.
- Line 235-236 is false now: "Write FlowWorks and Pyrelands rows first if you must stop early; they are the mods that
  advance today." `control.known_mods(advancing_only=True)` returns 11 mods [measured]. The fix changes which rows come
  first: SHEET row 4.
#### SHEET (5 rows; each needs a yes, none is edited)

| # | file, line | before | after (proposed) | evidence | why it needs a yes |
|---|---|---|---|---|---|
| 1 | list_shape.md 34-35 | "Observe the user holds and pipeline stops, including after a home or a requirement changes." | add: "A pause on an item (`./pipe off item:X`) does not reach the items that X caused. Before you work a caused item, read `./pipe show` for a switch on its parent; park the child with `rimflow block --kind owner` when the parent's pause covers its work." | lesson 20261203T190552Z-BENCH-pause-item-pipe-off-item-x.md; `control.run_scopes` adds only `item:<spec item>` [measured] | a lesson added to a role. A code fix (the pause reaches the caused items) would make the line unneeded [guess ~50% that is the better repair] |
| 2 | list_shape.md 34-35 | same line | add: "A mod hold reaches a ticket only through its home or its repo paths. When a ticket of a held mod has a `game:<need>` home, give it its `mod:<Mod>` home, or it is launched as if free." | lesson 20261206T021933Z-BENCH-owner-s-mod-hold-reaches-workshop.md; `mod_work.hold_reading` falls back to the mod heading only for an unplaced home [measured] | a lesson added to a role; same choice of a line against a code fix |
| 3 | builder.md 108-110 (step 2) or step 4 | "A run that edits a deciding test of a mod records its red run with `maturation.py red-seen` before it closes." | add: "A fresh reader's repair (`fresh_reader.py read --fix`) can edit a deciding test after your record. Pull, run the item's tests at HEAD, and record `red-seen` again on the repaired bytes before you close." | lesson 20261206T052850Z-BENCH-fresh-reader-s-repair-can-edit.md (WreckedMachines); `maturation.RED_SEEN_RULE`: "one edit to a shared test file invalidates every decider in it" [measured] | a lesson added to a role. Step 4 runs the fresh read after the red-seen of step 2, so the order in the file makes the fault [guess ~85%] |
| 4 | outside_reviewer.md 235-236 | "Write FlowWorks and Pyrelands rows first if you must stop early; they are the mods that advance today." | "If you must stop early, write first the rows of the mods that advance now (`control.known_mods(advancing_only=True)`)." | 11 mods advance [measured: control.known_mods(advancing_only=True)] | the line is false, but the repair changes which rows come first: a meaning change |
| 5 | code_review.md 59-61 | "Then the reader marks each file that it read clean (`mark-clean <path>`), the test file that gained the test included." | add: "When you published the test before the mark, `mark-clean` refuses the test file (you made it); run `fresh_reader.py read --fix <your sha> <path>` instead." | lesson 20261203T164049Z-BENCH-legacy-fresh-read-ticket-whose-reader.md; `review_identity.maker_refusal` [measured: review_identity.py:208-231] | a lesson added to a role. Low rank: the refusal text already names the same repair [measured], so a reader that meets it is not stuck |

Lesser:
- builder.md §The census beside the build: the census row of an effect that the player sees could name the code that
  draws it (a draw call, a fleck, a section layer, a sound def), not a field that a check reads (lesson
  20261203T190527Z). The block already asks for "the file and symbol that do each effect" [guess ~80% folded].

### roles_designer (report `D:\ClaudeWork\rimmandrake\conductor\crystallize_2026W50\job2\roles_designer.md`)

#### SHEET — under designer.md
- S1. Line 62. Before: "(The name "The Designer" is provisional. Only the `dispatcher_schedule.json` row depends on the
  name; see its `_rename`.)"
  After: "(The name "The Designer" is provisional. These depend on the name: the `dispatcher_schedule.json` row (see its
  `_rename`), the key `Designer` in the control store's `role_schedule.roles_enabled`, and the key
  `rm-role-designer-` in `slot_allocator.role_runs`.)"
  Evidence [measured]: steps 6 and 7 (3f71d499f3a and aa8b8bc8953, 2026-12-02) put the role name into two store keys.
  Why it needs a yes: the change widens what a rename must touch. That is a change of meaning, not only a dead path.
  A renamer who reads "Only" would leave two store keys on the old name [guess ~70% that a rename is not planned soon].

#### SHEET: none of strength. The judge_beside `source` lesson is under "lesser". Its home is the test-table writer — under designer_scene_contract.md
(`maturation.py` `_sources`), not this file [guess ~65%].

#### SHEET (all rows; at most 8)

- S1 (designer.md line 62): this is the rename-scope row above.
- S2 (designer.md, in §Mod Design Versions, after line 326, the "do not change `version/VERSION.json` ..." bullet).
  Before: nothing.
  After: "- The concept files (`plan.md`, `floor.json`, `tree.json`, `scenes.json`, `sheet.md`, `exam.json`,
  `record.json`, `stage.json`, `coverage_verdict.json`) are locked inputs of the current version. `version/bars.md` pins
  the git blob of each. Do not edit them during the version, not even to correct a stale line. Write the change on
  `version/next_version/README.md`."
  Evidence: lesson `infrastructure/state/lessons/20261206T001108Z-BENCH-mod-s-concept-files-plan-md.md` (home NONE,
  item RIMMANDRAKE_PREPARE_WRECKEDMACHINES_BY_HAND_BEFORE_IT_ADVANCES) [measured]. No designer file says it now
  (grep for `bars.md` and `locked input` finds nothing) [measured].
  Why it needs a yes: this adds a lesson to a role. A Designer that corrects a concept file during a version breaks the
  blob pin [guess ~60% that the pin check refuses it, rather than letting it pass without a word].

#### lesser

- `20261206T201038Z-BENCH-judge-beside-look-inputs-reads-each.md`: a test-table bar's `source` must name `record.json` or
  `tree.json` with the `.json`. It was met once (Graffiti). Its home is the test-table writer or `maturation.py`, which
  could check it, not a designer prose line [guess ~65%].
- `20261206T011211Z` (the live `stage.json` is under `/home/mandrake/rm/roles/Designer/` until a harvest lands it): its
  home is the using-rimflow skill, not this group.
- `20261206T004919Z`: code 7a8d9472 already fixed it. No prose is owed [measured].
- `20261206T012750Z`: coverage calibration. Its home is `coverage_calibration.py`.

### skills_live (report `D:\ClaudeWork\rimmandrake\conductor\crystallize_2026W50\job2\skills_live.md`)

#### SHEET — under skills/rimbridge
**Row R4: a 1.7 game stops rendering while it is minimized or after a display reconnect.**
- Home: `skills/rimbridge/SKILL.md:232`, after the line "🔴 **`jawa/clear_ui` before every screenshot** — see §5."
- before: (nothing)
- after (new line): "🔴 **On 1.7, a minimized window renders nothing.** `rimworld/screenshot_cell_rect` then times out with 'Timed out waiting for RimWorld to finish writing the screenshot file'. Other bridge calls still answer. Right before each capture, restore the window without focus: user32 `ShowWindowAsync(hwnd, 4)` on the game process's MainWindowHandle. A display reconnect can also stop the render. If the restore does not cure it, restart the game. Read one screenshot before you blame a scene."
- Evidence:
  - lesson 20261204T144904Z-BENCH-rimworld-1-7-waylith-stops-rendering.md: ArchBig was minimized twice in 20 minutes on 2026-12-04 [measured];
  - lesson 20261207T004301Z-BENCH-game-that-still-ticks-can-stop.md: the stall came after a display reconnect. On that game, a scene run also had no held viewer read any mark. A restart cured both [measured].
- Why a yes: this is a new rule. It was met twice. A reader of the skill sees no line about it now [measured].

**Row R5: two nested game_lock runs drive only the inner game.**
- Home: `skills/rimbridge/references/connect-and-claim.md:130`, after "Hold the lock for a Windows script with `game_lock.py run <game> --for <why> -- <cmd>` from WSL."
- before: (nothing)
- after (new line): "Never nest one `game_lock.py run` inside another. `game_lock run` aims the command's environment at the game that it holds (RM_GAME_INSTANCE, GABP_*, RM_GAME_LOGDIR). So under `run Steve1 -- game_lock.py run Steve2 -- CMD`, every step goes to Steve2. Run each game's steps under its own `game_lock run`, one phase at a time. A game stays up when its lock is released."
- Evidence: lesson 20261204T220313Z-BENCH-script-nested-under-two-driver-locks.md. Every step of a two-game proof went to Steve2, and Steve1 never started (SteveDesktop, 2026-12-04) [measured].
- Why a yes: this is a new rule. It was met once, and it spoiled a whole two-game proof [measured].

#### lesser (one line each) — under skills/rimbridge
- `start_debug_game_ready` runs past the client's 30 s limit on 1.7. Read `get_camera_state` to see if the map came up [guess ~70% that a line helps].
- `jawa/pawn_get` returns no job field (lesson 20261206T181442Z-BENCH-pawn-get-has-no-job.md) [measured].
- `order_pawn` takes a thing id only. A nickname reads false [measured from the lesson].
- `map_info` returns `sizeX`/`sizeZ`, not `size` [measured from the lesson].
- On Archmagi, a non-login ssh shell lacks the PATH entries (WindowsApps, ~/.local/bin). The 1.7 Player.log is under LocalLow ...\Logs\ [measured from the lessons].
- python.exe hits MAX_PATH on deep paths [measured from the lesson].
- Steve1 closed after a lock release. Hold one game_lock across a whole pass [measured from the lesson].
- The undraft lesson 20261206T181442Z names `skills/rimbridge` as its home. It is on the SHEET under live-debugging-proof-harness row L2, where its clash is.

---

#### SHEET — under skills/rimbridge-companion
**Row C8: on 1.7, a call to a missing Unity member throws at the caller.**
- Home: `SKILL.md` §3 "The eleven design rules", as a new rule at the end of the list.
- before: (nothing)
- after (new rule): "**Guard a Unity member that 1.7 may lack.** RimWorld 1.7 runs on UnityStubs. A method that names a member that the running engine lacks (for example `Profiler.GetAllocatedMemoryForGraphicsDriver`) does not compile. Mono throws MissingMethodException at its CALLER when the caller first runs. So a try/catch inside that method never runs. Put such a call in its own `[MethodImpl(MethodImplOptions.NoInlining)]` wrapper, and call the wrapper inside a try. Or compile against the newer engine (`JAWA_RW17`), so that the compiler refuses it."
- Evidence: lesson 20261204T174745Z-BENCH-method-that-names-unity-member-running.md. It measured 5 such references in the 1.6-built companion on Steve1, 2026-12-04 [measured]. `JAWA_RW17` occurs in the JawaBench .cs sources [measured]. The skill names neither the stubs nor the guard [measured].
- Why a yes: this is a new design rule. Each companion tool now runs on 1.7, and the failure is silent until the tool is called [guess ~75% that it recurs].

#### lesser — under skills/rimbridge-companion
- `companion_stage` RETRY_S is 30 min. A reader who waits less reads a false "not staged" [measured from the lesson].
- `waitalive` is not in the lock tree. Pass `--ignore-bridge-hold` (the flag occurs once in `bridgetools/build.py`) [measured].

---

#### SHEET — under skills/live-debugging-proof-harness
**Row L1 (strongest): a setting write taints the whole game process.**
- Home: `SKILL.md` §"The scene contract", after the paragraph that starts "**A spoiled environment is repaired.**" (line 208).
- before: (nothing)
- after (new paragraph): "**A setting write taints the game process.** Each setting write, settings overlay or keeper save through `rimworld/save_game` stamps the process (TUNED, SAVE_DIRTY or EXPLORED). After that, no scene run in that process counts for a bar, and `scene.py accept` refuses with OVERLAY_NOT_CLEAN. A mod setting is a static of the running game: a fresh quicktest map does not reset it. So: run `scene.py accept` on a fresh process; run a settings scene last in a pass; run the real run before a plant that writes a setting; restart the game before a counting rerun or a walk build that follows a settings scene. A scene that changes a setting through its own probe restores it in a `finally` through `t.session.call` (guard for `t.session` None in the declaration pass): the runner's restore does not know that setting, and a failed chain skips `t.set_setting`."
- Evidence, one trap met five times:
  - 20261204T145000Z-BENCH-scene-run-counts-for-bar-scene.md (home named: this SKILL.md): a keeper save stamps EXPLORED [measured];
  - 20261205T011250Z-BENCH-jawabench-settings-overlay-taints-whole-game.md: Ignition visit 2 lost a rerun and a walk build [measured];
  - 20261207T120056Z-BENCH-run-scene-library-check-scene-py.md: FlowWorks visit 1; ArchBig restarted twice [measured];
  - 20261206T201038Z-BENCH-mod-setting-that-scene-flips-static.md: Graffiti raiderPressureMode stayed at 1; the next preflight refused [measured];
  - 20261206T181447Z-BENCH-failed-chain-skips-setting-restore.md: Graffiti lost a whole batch [measured].
  - Three lessons name this skill as their home. The skill does not say any of it now [measured].
- Why a yes: this is a new rule. It was met five times in three mods [measured].

**Row L2: a clash about drafted holds.**
- Home: `references/classifying-and-learning.md:153`
- before: "- **AutoUndrafter undrafts a pawn idle-drafted (job null/`Wait_Combat`) for 10,000 ticks, and re-drafting an already-drafted pawn does NOT reset the timer** (`Pawn_DraftController.Drafted` returns early when the value is unchanged). A harness that drafts bystanders out of the way must undraft then draft (no tick between) or they come free mid-row and work."
- after: "- **AutoUndrafter undrafts a pawn idle-drafted (job null/`Wait_Combat`) for 10,000 ticks, and re-drafting an already-drafted pawn does NOT reset the timer** (`Pawn_DraftController.Drafted` returns early when the value is unchanged). Undrafting runs the pawn's think tree at once, before any tick, so a job giver can act in that instant: never undraft and re-draft to refresh a hold. To keep a hold, give each held pawn an ordered plain Wait at its cell (a job that is not `Wait_Combat`). Give it again right after each `jawa/time_set_ticks`: after a jump, a drafted pawn takes `Wait_Combat` with the whole jump counted, and AutoUndrafter frees it at once."
- Evidence:
  - 20261206T181442Z-BENCH-undraft-runs-think-tree-at-once.md: "never re-draft to refresh a hold". A Graffiti probe read 'job none' [measured];
  - 20261206T144218Z-BENCH-drafted-hold-auto-undrafts-after-10000.md: Graffiti visit 1 lost hours; a freed colonist spoiled the scene three runs out of three; Cauldron met it too [measured].
  - The two lessons disagree about re-drafting: the second says "Re-draft held pawns at least every 5000 ticks" and names Graffiti `validation.py _keep_holds` [measured]. The ordered plain Wait is in the second lesson and does not clash [measured].
- Why a yes: the current line tells the reader to do the act that one lesson forbids. This is a clash between rules. The parent must pick one [measured].

**Row L3: lint the bridge calls before a live pass.**
- Home: `references/run-checklists.md` §"Before the game is up", as a new checkbox after "**Hold the bridge**".
- before: (nothing)
- after: "- [ ] **Lint the calls offline.** Run `python3 src/RimMandrake/Utils/northstar_driver/lint_calls.py <scene or validation files>`. For FlowWorks, also run `src/RimMandrake/FlowWorks/northstar/selftest_bridge_args.py`. A scene that was proved only on a fake bridge can call a tool with arguments that the real bridge refuses. Each such call reads UNMEASURED live."
- Evidence: lesson 20261207T101613Z. FlowWorks 0.2.0 visit 1 spent 13 live runs on calls that the real bridge refuses, and the selftest was already red on origin [measured]. Both scripts exist [measured]. No skill in the group names them [measured].
- Why a yes: this is a new check. It was met once, at the cost of 13 live runs [measured].

#### lesser — under skills/live-debugging-proof-harness
- The ruling "The test is built with the item; the live tests come last" (`live_plan.md`, `report_cards.py live-gate`) is not named in "Writing the plan before the run" [measured].
- `waitalive` with the same `--name` writes to `<name>-2`; a reader of the old path reads old output [measured from the lesson].
- The files of a visit go in the `visit_N` folder [measured from the lesson].
- `build_match list_stale` [measured from the lesson].
- Make a fixture's map with `stage_map.py make` [measured from the lesson; the script exists].
- The scene ledger is read at the repair commit [measured from the lesson].
- A PASS that reads only constants: write the plant first [measured from the lesson].
- Knockback: the camera's inView decides the read [measured from the lesson].
- modcheck scenes share one map [measured from the lesson].
- BlindSmoke, flee-fire, stride and own_world lessons; the `selftest_*` name for maturation probes [measured from the lessons].

---

#### SHEET — under skills/rimworld-live-review
**Row V7: staging under a pipe game hold needs `--despite-hold` three times.**
- Home: `SKILL.md`, in the staging steps (a new bullet before the first launch step).
- before: (nothing)
- after: "- **A run that stages the look that a pipe game hold was set for** passes `--despite-hold \"<why>\"` to `game_lock.py claim`, `deploy_custom_mods.py --apply` and `game_instance.py launch`. Each refuses the hold on its own (exit 3 or 1). `walk_stage.py` cannot load an old review save after today's build adds a hard dependency that the save's header lacks. Then stage by hand: `modset_builder --tier joint__<tier>__mods__<tokens> --apply`, launch, `live_site.py --save`."
- Evidence: lesson 20261206T175823Z-BENCH-run-that-stages-look-pipe-game.md, home `skills/rimworld-live-review/SKILL.md` (Crown Shadow look on ArchSmall, 2026-12-06) [measured]. The flag occurs in all three tools [measured].
- Why a yes: this is a new rule. The look that a hold is set for is exactly the run that meets it [guess ~70% that it recurs].

#### lesser — under skills/rimworld-live-review
- `screenshot_mode` does not hide the name label [measured from the lesson].
- A wall that the player owns gets roofed (AutoBuildRoofAreaSetter). Use natural rock [measured from the lesson].
- An Ignition save loaded paused shows no smoke [measured from the lesson].
- A walk rebuild saved a bare map. `walk_stage.py` now guards it, so this is no evidence [measured].
- `Graphic_Random` picks its variant by thingIDNumber [measured from the lesson].

---

#### SHEET — under skills/rimworld-load-round
None in the top 8.

#### lesser — under skills/rimworld-load-round
- 1.7 opens a native NVIDIA driver dialog before the main menu on an old driver. Answer it with `TDM_CLICK_BUTTON` (lesson 20261204T021619Z-BENCH-rimworld-1-7-opens-native-task.md; it cost 25 min once; the answer writes `DriverWarningDismissed.txt`, so the dialog does not come back for that userdata) [measured].
- `SKILL.md:36-37` cites `[RimBridge] STARTUP_TIMING ... elapsedMs=12364` as the engine's clock. The 1.7 bridge never writes that line (lesson 20261205T193405Z). The line is a dated 2026-08-19 measurement, so it is not false. A note "the 1.7 bridge writes no STARTUP_TIMING line" would stop a reader who polls for it [measured].
- A plain `modcheck run` composes MINIMAL plus the mod, not the small list [measured from the lesson].
- The canonical 325-mod list does not start on 1.7 [measured from the lesson].
- `modset_builder --apply` under python.exe refuses on the lock. Use WSL python3 [measured from the lesson].

---

#### SHEET — under skills/rimworld-start-prep
**Row S6: `sync_mod_state.py` cannot see a 1.7 game, and can write under it.**
- Home 1 (code): `skills/rimworld-start-prep/scripts/sync_mod_state.py:102`
  - before: `return "RimWorldWin64.exe" in r.stdout`
  - after: match each name in `game_instance.GAME_EXES` (`RimWorldWin64.exe`, `RimWorld.exe`), or ask `telemetry/host.game_pids()`. Add a selftest case that fakes a tasklist with only `RimWorld.exe` and expects a refusal. The selftest (`scripts/selftest_sync_mod_state.py:93-98`) fakes only `RimWorldWin64.exe` now.
- Home 2 (text): `SKILL.md:426`
  - before: "- The script refuses while any `RimWorldWin64.exe` runs, ArchSmall included. If `game_instance.py status` shows that"
  - after (with the code fix): "- The script refuses while any RimWorld runs (`RimWorldWin64.exe` or `RimWorld.exe`), ArchSmall included. If `game_instance.py status` shows that"
- Evidence: lesson 20261205T013836Z says that a tasklist filter that names only the 1.6 name reads 'no game' on 1.7 with no error. The 2026-12-04 census fixed nine such readers, and sync_mod_state is not one of them [measured]. `game_is_running()` returns False on a 1.7 game, so `--apply` writes ModsConfig and the save headers while the game holds them [measured from the code; not run live].
- Why a yes: this is a code change and a new selftest, which are outside the LAND list. The line at 426 describes the code truly, so it cannot be corrected alone. A write under a live game can void a run [guess ~60% that a reader runs `--apply` with a game up].

---

#### lesser (outside the skill's scope now; the parent may extend the scope) — under skills/using-stevedesktop
- On SteveDesktop, `./pipe show`, `./pipe settings`, `fresh_reader.py` and rehearsals read a stale local `control.db` (rev 39 against Archmagi rev 658). Use `./pipe why` or run the read on Archmagi (lessons 20261206T022115Z, 20261206T024046Z-...-local-control-db-can, 20261203T144918Z) [measured]. Met three times; a scope extension would be a SHEET row.
- A SteveDesktop slim clone has no png files, so texture checks read red for the clone (20261206T024046Z-...-slim-clone-has-no-png) [measured].
- A remote command in an ssh check must be single-quoted (20261206T090211Z) [measured].

---

### skills_rimflow (report `D:\ClaudeWork\rimmandrake\conductor\crystallize_2026W50\job2\skills_rimflow.md`)

#### SHEET — under skills/using-rimflow
- S2 (new verb in the verbs list)
  Before: the verbs list has no `direct`.
  After (add to the verbs list, text from the verb's own usage, cli.py:5804-5805):
  "rimflow direct open [mine|open] \"<the job>\" [--id ID] [--for SEAT] | mark <ID> [mine|open] [why] |
  release <ID> [why] | close <ID> <sha | \"<evidence>\">   a known job in one line each way; a close sha that
  changes code waits for its one fresh read (fresh_reader.py read --fix)".
  Evidence: `cli.py direct --help` and cmd_direct docstring (cli.py:5467-5475) [measured]; the new ruling "Known
  work is done directly" (CLAUDE.md:85-104).
  Why a yes: a new verb in a skill that says "use before ANY rimflow call"; adding it is a new rule line.
- S3 (traps.md, add a row) lesson 20261206T053004Z-BENCH-pidn-lease-token-bench-pid33390-xxxx.md
  After: "- **The pidN in a lease token (BENCH.pid33390.xxxx) is the process that ran the claim; it exits at once.**
  Its absence says nothing about the holder. To judge a holder dead, read the lease event's role_unit and run
  `systemctl --user is-active <unit>`."
  Evidence: two builder runs built the same four WreckedMachines rows in parallel (2026-12-05) after a takeover on
  the pid alone. [measured, per the lesson]
  Why a yes: a lesson added; cost was a doubled build.
#### lesser (one line each; lessons whose home is using-rimflow or that touch it) — under skills/using-rimflow
- 20261205T080130Z: a rimflow --publish write can wait minutes for the publish push lock; `timeout 300` killed a
  shape write mid-wait (exit 143, nothing landed). Do not wrap it in a short timeout.
- 20261206T131729Z: `rimflow next` without --peek writes a lease; drop the unpublished lease line before a
  --publish write. SKILL.md:65 and :261 already say --peek is the read; only the recovery step is new.
- 20261130T165453Z: no Utils import at module level on the rimflow file path.
- 20261203T104501Z: `detached_helper status --all` is per host.
- 20261203T145321Z: list_dispatch on Archmagi.
- 20261205T201151Z: a claimed ticket does not stop a second run.
- 20261206T040044Z: replay versus applying tick.
- 20261206T053354Z: shape on SteveDesktop.
- 20261206T235917Z: changed_red_input.
- 20261207T040159Z: RM_DOOR_NO_LIVE_READS.
#### SHEET — under skills/clone-landing-commits
- S5 (SKILL.md § The one landing path, add after "Keep file writes and git in SEPARATE Bash calls.")
  After: "- While `fresh_reader.py read` runs on your fix, the reader commits and publishes its repair from YOUR
  clone. Make no commit, pull or sync in the clone until its publish prints PUBLISHED. A commit in `git log
  origin/main..HEAD` that you did not make is the reader's."
  Evidence: 20261202T230250Z-BENCH-fresh-reader-py-file-read-run.md (a commit made during the reader's wait landed
  with the reader's checks); 20261203T154419Z-BENCH-fresh-reader-publishes-from-fixer-clone.md (a `git pull
  --rebase` rebased the reader's commit 133f648591 to 78b34c6d5a); also 20261203T045322Z, 20261203T060255Z,
  20261203T060922Z on the same reader. Five lessons, one trap. [measured, per the lessons] CLAUDE.md:98 and :802
  now make the fresh read a step of every code close, so every fixer meets this.
  Why a yes: a lesson added (new rule).
- S6 (SKILL.md, after "Proof of publication is `git merge-base --is-ancestor <sha> origin/main` — nothing else.")
  After: "A landed fix to code that a runner clone runs (ops_watch, the ticks in /home/mandrake/rm/dispatch) is not
  running yet. The runner runs the code of the verified pointer. Read `tip_check.py show` (or `verified_pointer.py
  show`) before you call the fix running. A NEW file runs at once; an edit to an existing file waits for the pointer."
  Evidence: 20261204T171019Z-BENCH-fix-code-that-runner-clone-runs.md (an hour lost on repeats);
  20261206T081158Z-BENCH-landed-change-ticket-lane-code-reaches.md (measured twice: 23 min and 60 min lag; the old
  code stopped two mods in that hour). No skill or CLAUDE.md line names verified_pointer. [measured: grep]
  Why a yes: a lesson added; "published" and "running" differ, and the cost was met twice.
#### lesser — under skills/clone-landing-commits
- 20261204T150442Z, 20261204T164935Z: a plain `git push` from a clone behind origin is refused by the pre-tool
  hook (ledger_lint NOT_APPEND); pull in its own call, then loop pull/push; decide by exit status and
  `merge-base --is-ancestor`. Off the skill's ./publish path, so weaker than S5-S6.
- 20261201T044521Z: publish prints "nothing to publish" although sync_clone pushed (publish.py:3191 refuses on HEAD
  already on origin; the case is a race).
- 20261204T033231Z: a waiting publish.
- 20261204T150231Z: boundary_check on plain git.
- 20261204T162535Z: add-file lints.
- 20261205T111841Z: git cherry per tag.
- 20261203T074749Z: scratch clones.
- 20261203T152918Z: a selftest limit as a promise.
- 20261202T202825Z: cross-repo work lands in Lodestar first.
- 20261201T034120Z: deadman two-phase.
- 20261204T142503Z: a run record ended.
- 20261205T081942Z: stop_resume.
- 20261206T011211Z: the designer stage clone.
- New ruling "A small change can land after an offline check" (`./tweak`) is not in the skill's landing path;
  `tweak` exists at the clone root [measured]. A pointer line is a SHEET item; it is weaker than S5-S7.
#### SHEET: none (the evidence is weaker than the 8 rows kept). — under skills/rimflow-operations
#### lesser — under skills/rimflow-operations
- 20261204T043300Z-CONDUCTOR-timers-failed-units-minute-by-minute.md: timers.failed_units rings on the third failed
  run in 24 h (ops_watch.py:2632 BLIP_DAY_FAILS = 3, measured) even when the next minute repairs each miss; read the
  unit's success spacing and `awaiting_retry`/units in series/timers.jsonl before calling it an outage. Home: § 6
  Throttles and timers, next to the "A failed-timer incident can keep its unit name" line.
- 20261203T080947Z-BENCH-acct-status-acct-next-call-decide.md: `./acct status` and `./acct next` run decide() with
  the code of the clone that runs them and write nothing, so two clones compare old and new plan code on the live
  plan. A technique for a plan-code reviewer, not an operator act.
#### SHEET: none. — under skills/rimworld-deploy
#### SHEET — under skills/rimworld-review-sheets
- S8 (references/traps.md, add a row near line 32, the alternateGraphics "(none in our defs)" row)
  After: "- **A def that a patch adds (PatchOperationAdd of a ThingDef with a ParentName) inherits the parent's
  texPath.** When its own art is installed later, the def still draws the parent's picture until the patch names the
  new texPath. `art.py variants` shows such art as 'slots: (none in our defs)'. Before you queue or show art for a def
  that draws a borrowed texture, run `art.py variants <defName>` and `artpipe_state.py find <defName>`."
  Evidence: 20261205T233521Z-BENCH-def-that-patch-adds-patchoperationadd-thingdef.md: RUT_FallLineWreckHull and
  Carapace drew the vanilla ShipChunk for two months with their renders installed beside them. [measured, per the
  lesson] Not in any skill [measured: grep "none in our defs" finds only the alternateGraphics row].
  Why a yes: a lesson added; one occurrence at high cost (two months of wrong art in game).
- S7 (references/traps.md, add a row)
  After: "- **Each machine has its own art store** (`artledger.store_dir()`: SteveDesktop /mnt/d/RimTest/data/artstore,
  Archmagi /mnt/d/ClaudeWork/rimmandrake/artstore). A picture installed on one machine reaches the other only as its
  Textures file in git. Before you call store bytes lost, check which machine installed the picture.
  `art.py doctor --heal-store` puts live bytes back into the store from disk."
  Evidence: two lessons, two homes: 20261203T173354Z-BENCH-each-machine-has-its-own-art.md (an Archmagi sheet showed no
  scale panel for 217 live pictures, 2026-12-03) and 20261202T230928Z-BENCH-art-store-per-machine-stevedesktop-s.md
  (a sha "in the art store" absent on the machine in use). `--heal-store` exists in `art.py doctor --help`;
  store_dir reads ARTSTORE or the machine's data root (artledger.py:62-64) [measured]. No skill says it [measured: grep].
  Why a yes: a lesson added; the trap was met twice.
#### lesser — under skills/rimworld-review-sheets
- none beyond S7 and S8.
#### SHEET: row S7 (the per-machine art store) is written under rimworld-review-sheets and cites this skill's lesson too. — under skills/rimworld-art-evaluation
#### lesser — under skills/rimworld-art-evaluation
- 20261202T230928Z-BENCH-before-you-pass-picture-art-eval.md: before passing a picture as the 'Owner keep' sibling,
  confirm with `art.py status` that the sha is PROTECTED (the Sweetline rounds labelled non-kept pictures as keeps; the
  judge refused G for SIBLING_MISMATCH). Home: references/traps.md.
- 20261205T231752Z-BENCH-art-eval-view-only-spec-kept.md: a view-only redraw spec needs `kept_facings` and
  `target_texpath`; `fauna_spec.py build` sets neither. severity_policy.md:23 names `kept_facings` but not the build gap.
- 20261203T000541Z-BENCH-polish-when-demotion-art-eval-severity.md: a `polish_when` demotes every meaning of a code;
  narrow the meaning or add `polish_unless`. severity_policy.md:18-19 already define both; only the warning is new.
- 20261130T154404Z-BENCH-judge-may-write-corrected-second-json.md: take the LAST whole JSON object of a judge reply
  (blind.py last_json). A code fact, not a reader's act.
- 20261205T125451Z-BENCH-art-judge-cut-item-or-plain.md: FALSE NOW. It says fill_queue's eligibility gate refuses a
  slot with a bound render; d14e313335b deleted that gate (regen_eligibility.py gone) [measured]. Do not fold it in.
  Its second half (recompose a geometry-only CUT, src/RimStarWars/Bacta/art_source/recomp_tank_body.py) stays true
  [guess ~80%, the path not checked in this sparse clone].
#### SHEET — under skills/generating-rimworld-sprites
- S4 (SKILL.md, a short subsection near the `Graphic_Random` sibling-variant note at line 250, or references/traps.md)
  After: "- **Make a commissioned COLOUR variant by program, not by a drawing.** `src/RimMandrake/Utils/art/
  xart_recolour.py` reads one colour map from one drawn variant east and paints it onto the adult's kept east, south
  and north. It cannot carry a pattern-only variant (TOOCLOSE) or a variant drawn in another form (NOALIGN), and it
  keeps every design fault of the adult."
  Evidence: 20261205T083747Z-BENCH-colour-variant-by-recolour-not-redraw.md: three rounds of drawn variants
  (2026-11-27 to 2026-12-02) came back about 70 to 85 percent REGEN; the recolour passed 34 of 56 (2026-12-05). The
  tool and its docstring exist (`xart_recolour.py --help`) [measured]. No skill names it [measured: grep].
  Why a yes: a lesson added; three judged rounds at high cost that a line read beforehand would have saved.
#### lesser (not in the skill now [measured: grep]; one line each) — under skills/generating-rimworld-sprites
- 20261201T063153Z blind-art-judge: a judge that reads art_judge_brief.md answers UNSURE without the real-alpha texture
  and the true-scale human panel (7 of 12 verdicts lost in one round).
- 20261204T161119Z rear redraw: state the exact limb and tail count in the prompt (5 of 20 first drawings added limbs
  or tails; blind judges caught each one).
- 20261206T064150Z donor-copy flight frames: ask `artledger` Index.protected before planning a flyer frame redraw;
  four installs were refused after a judge passed the cut-outs.
- 20261205T053719Z small feature edit: paint by program at measured sites; the image model kept or drifted the feature.
- 20261202T233841Z: a facing turn can return 13% larger; measure each facing's alpha bbox against the accepted one.
- 20261205T230404Z: a head attachment in the top 13 px of a 512 px head canvas is cut in a zoom-1 portrait.
- 20261206T043301Z: pin a tool selftest fixture to a frozen copy beside the MANIFEST (traps.md:62 already says to
  freeze pre-fix bytes; only the "grep the slot path before an install" step is new).
- 20261206T082818Z: a plain `git rm` of a Textures PNG is refused at pre-push; retire through `artledger.retire`
  (traps.md:48 names retire for taking art out; the refusal of `git rm` is new).
- 20261206T064150Z SteveDesktop: no artpipe state dir there; `codex_image.py edit` works.
- 20261201T063153Z site table, 20261130T165432Z C-clamp, 20261130T154403Z chained edit, 20261203T032838Z
  `facing_scale_lint fix --out`: the last three are already in references/one_machine_grades_and_facings.md or
  traps.md [measured: grep]; the site table one is a technique note.
#### SHEET: none. The one lesson, 20261202T222200Z-BENCH-front-back-redraw-that-must-match.md (a layout guide made from — under skills/rimworld-sprite-facings
the kept side, a shallow guide for a long low animal), is folded in by 378f04ef41b and dfdef0a46f7: SKILL.md:48-63
gives the method, the tool `src/RimMandrake/Utils/art/diagonal_front_back.py` (subcommands guides, prompt, draw, fit,
measured in its `--help`) and the 18 deg shallow guide for Vhakk [measured]. The two rename commits (3024bb19519,
cbbac266774) changed prose only, outside the user's quoted words [measured: the diff].
#### SHEET: none. The one lesson, 20261206T004133Z-BENCH-rimworld-1-7-art-assets-zip.md (1.7 art in Assets.zip as — under skills/reading-rimworld-graphics
.dds.split; port DdsFile.TryJoin; `vanilla_art.py extract`; rebuild after a game update), is already folded in by
d569b2a4ae3, 44aa225117b and c53f5c690ae: SKILL.md:30-46 names Assets.zip, `Waylith.dll` `DdsFile.TryJoin`, the
`extract` cache and the rebuild after a game update [measured]. `vanilla_art.py --help` lists png, which, ls, census,
extract, root [measured]. The lesson's ilspycmd version note (9.1; 8.x crashes, 10.x needs a newer SDK) is not in the
skill; lesser, since the decoder is now built.
#### SHEET: row S1 (shared with effort-medium and effort-low), see below. — under skills/effort-high
#### SHEET: row S1. — under skills/effort-medium
#### SHEET — under skills/effort-low
- S1 (effort-high, effort-medium, effort-low; descriptions excluded, which I may not touch)
  Before (effort-high line 11, effort-medium line 11): "- When the hard part is done and you go on with routine work in
  this same turn, invoke `effort-low`."
  After: "- When the hard part is done and you go on with routine work in this same turn, go back to your session's own
  level: invoke `effort-low` in a Fable helper, `effort-medium` in the Conductor window."
  Also: the three `description:` lines say "(the Conductor window and Fable helpers, which start at low effort)" and
  "Go back with effort-low"; the Conductor window starts at medium now. The description fix is not mine to make.
  Evidence: effort.py `WINDOWS` ("conductor": "medium") under the user's words of 2026-12-05 "I said to make this
  window's default effort medium from now on"; commit 3db3605a71b; CONDUCTOR.md §Effort "Each turn starts at medium
  effort". [measured]
  Why a yes: the change says which skill to invoke, a new act for the Conductor window (meaning change). Also,
  effort-low's own body says "Your effort is low again", which is wrong for the Conductor window; the Conductor
  should decide whether effort-low stays valid there at all. [guess ~70% that the Conductor reads effort-low as
  "go back to medium" today]

### skills_modding (report `D:\ClaudeWork\rimmandrake\conductor\crystallize_2026W50\job2\skills_modding.md`)

#### SHEET (needs a yes; not edited). The 8 rows for the whole group are here, strongest first. — under skills/rimworld-modding (SKILL.md and references/)
1. references/patch-operations.md line 306 (the `PatchOperationFindMod` bullet).
   Before: the bullet says FindMod needs the exact About `<name>`; it says nothing about a rename.
   After (add one sentence): "A rename of a mod's About.xml `<name>` breaks every FindMod that names the old name, with no log line. Before a rename lands, grep `src` Patches for the old name."
   Evidence: lesson 20261206T121800Z; the FlowWorks rename on 2026-12-06 broke six patches in five mods, and only one test (WreckedMachines T_DISTILLATION_LOADS) saw it [measured by the lesson author].
   Why a yes: a new rule (a check step) added to the skill.
2. references/project-engine-facts.md §Patch and def behaviour (or a new "JobDrivers" section).
   Before: absent (no `ReadyForNextToil`, no `pawn.Dead` in the skill [measured, grep]).
   After: lesson text: "A JobDriver toil action that can kill or down its own pawn (a tree fall, an explosion, a self-hit) must return when ended || pawn.Dead || pawn.Destroyed before ReadyForNextToil: a killed pawn's stances are null and JobDriver.TryActuallyStartNextToil reads pawn.stances first ..."
   Evidence: lesson 20261205T155529Z; fix ef4016d936e (RM_JobDriver_GnawTreeBase); the NRE made walk_stage read NOT READY on any list that loads the job.
   Why a yes: lesson added to a skill.
3. references/traps-tooling.md, new trap "A tool that names the 1.6 paths cannot see 1.7".
   Before: absent (no `GAME_DATA`, no `game_instance` in the skill [measured, grep]). My LANDED 1-5 fix only the skill's own lines.
   After: "RimWorld 1.7 runs as `RimWorld.exe` and has no `RimWorldWin64.exe` and no `RimWorldWin64_Data`. A tool or test that names only the 1.6 names reads 'no game' or 'no assembly' with no error. Take the install from `game_paths.GAME_DATA` / `game_instance.games()`, not from a hardcoded path."
   Evidence: lessons 20261204T120737Z, 20261205T013836Z; this run found one more such tool in the group (validate_quest.py, see quests LANDED 1), so the class is live [measured].
   Why a yes: new rule.
4. references/traps-xml-and-defs.md near lines 283/296 (ModsConfig reset) and references/player-log-triage.md.
   Before: the skill covers only the Core-only reset; nothing on a version reset or the 1.7 log line format.
   After: "A ModsConfig.xml whose `<version>` major.minor differs from the game is reset to Core + 5 DLC and written to disk ('Mods config data is from version 1.6.4871 rev591 while we are running 1.7.5028 rev893. Resetting.')." and, in triage: "On 1.7 each log line is '<date> <time> LEVEL [Category] text' with a stack under every line; count only the timestamped head lines."
   Evidence: lesson 20261204T001155Z (rimworld-1-7-exe-log-modsconfig); fixed in tools at f79779bc.
   Why a yes: new rules.
5. references/project-engine-facts.md (think trees).
   Before: absent (no `ThinkNode_ConditionalDowned` [measured, grep]).
   After: lesson text: "Vanilla's Downed think subtree lets a downed pawn that can crawl flee (1.6 crawling). A sessile creature's think tree must not call that subtree: use ThinkNode_ConditionalDowned with JobGiver_IdleForever instead."
   Evidence: lesson 20261205T185213Z-BENCH-sessile-downed-subtree-crawls.
   Why a yes: lesson added to a skill.
6. SKILL.md (the lesson's own target), near the "check vanilla first" rules.
   Before: absent (no `TrainableDef`, no `AttackTarget` [measured, grep]).
   After: "Odyssey already ships animal work orders: TrainableDef Dig (only the megavole has it; it mines designated rock, slowly) and TrainableDef AttackTarget (a click order at one target). Read them before you build an animal work order."
   Evidence: lesson 20261206T004421Z; Data/Odyssey/Defs/Misc/Trainables.xml defines both, Races_Animal.xml:2582 gives the megavole `<li>Dig</li>` [measured earlier in this run].
   Why a yes: lesson added to a skill.
7. references/traps-tooling.md (About.xml reading).
   Before: the skill reads `getroot()` only for ModsConfig (traps-tooling.md line 105); no rule for About.xml.
   After: "The first `<packageId>` in About.xml can be a dependency's (inside `modDependencies`). Read the mod's own id as `ET.parse(about).getroot().findtext('packageId')`."
   Evidence: lesson 20261204T001629Z-BENCH-first-packageid-mod-s-about-xml.
   Why a yes: new rule.
8. SKILL.md §8 (build).
   Before: absent (no "No .NET SDKs" [measured, grep]).
   After: "A systemd user unit's PATH holds no `~/.dotnet`. A fallback to the Windows `dotnet.exe` (runtime only) answers msbuild with 'No .NET SDKs were found', a false red. Pick a dotnet that lists an SDK."
   Evidence: lesson 20261204T091225Z (target skills/rimworld-modding).
   Why a yes: new rule.

Lesser (one line each):
- 20261203T062142Z new-mod gates (deploy guard on repo-wide defNames; config error for a ThingDef defName that ends in a digit): fits live-proof skill better; the digit rule could join traps-xml-and-defs.md.
- 20261206T204940Z steward build-match relation: belongs to the Maturation Pipeline docs, not this skill.
- 20261205T114400Z UI/Icons missing-texture variant: traps-tooling.md line 38 already holds the rule.
- 20261204T001155Z-BENCH-judge-1-7-screens-by-bridge (PrintWindow crops a 1.7 frame): rimbridge / live-review skill, not this group.
- Mod-specific lessons (FlowWorks pipe darkening, Gaussian puff smoke, Ignition/Pyrelands angle conventions, git log -1 cost, monotonicity, selftest wall-clock timing, fcntl under Windows python): belong to their mod pages or other skills.

### 4d. Job 4 rows: CLAUDE.md clashes and repeats (from the listers' `found.jsonl`)

Pass folder `D:\ClaudeWork\rimmandrake\conductor\crystallize_2026W50\job4_claude_md\` (`a\`, `b\`: rules,
truth and found files). A repeat of a user-level rule leaves only a pointer to the rule doc's path.

**J4.1 `a one mistake not evidence`** [clash]
- Before (CLAUDE.md): One mistake, on either line, is not that evidence.
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/a/old-part-a.md: "Keep a guard, test or limit only for a negative event that has happened, or that has a concrete case in normal use, and that has a negative impact"
- Situation: one harmful event has happened once and an agent wants to add a guard for it: the guard rule allows it, the line-of-work rule calls one mistake no evidence for a guard change
- Suggested: say whether adding a cheap guard after one harmful event is allowed (the guard rule) or needs evidence of a better average (the direct-line rule)
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.2 `a form never pauses or voids`** [clash]
- Before (CLAUDE.md): A fault of form never pauses a mod, voids a run, spends a trial or waits for a hand.
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "Do not run a mod forward while an open pipeline ticket classed BLOCKS touches a component that the mod's readiness list names."
- Situation: a pipeline ticket classed BLOCKS is a fault of form (a stale stamp or a format on the status page): one rule holds the mod, the other says a fault of form never pauses a mod
- Suggested: say that a fault of form is never classed BLOCKS, or that a BLOCKS hold is not a pause of the mod
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.3 `a no game hold while away`** [clash]
- Before (CLAUDE.md): Do not hold live tests for the user's look while the user is away from the desktop.
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "Nothing reads the user's keyboard or mouse clock. The user's touching, leaving or returning to the machine never gates, delays, yields, requeues or aborts anything; only the deliberate interactions of §The bridge is passed through one file start the OWNER hold's 45 minutes."
- Situation: a look is staged and the user leaves the desk: this row acts on the user being away and back, the bridge rule says leaving or returning never yields anything
- Suggested: name the signal for away and back (the OWNER hold's 45 minutes, or ./game --said), not the user's presence at the desktop
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.4 `a stop a broken game`** [clash]
- Before (CLAUDE.md): Stop a broken game at once, on any game.
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "Under the user's OWNER hold, nobody may take the game until 45 min after the user's last deliberate interaction, `--force` included."
- Situation: a game breaks while the user's OWNER hold is on it: stop it at once on any game, or leave it untouched for 45 minutes
- Suggested: say whether stopping a broken game is allowed under the user's OWNER hold
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.5 `a file ticket with acceptance`** [clash]
- Before (CLAUDE.md): When the fix is known and the defect passes test 1ᴸ (§Touching code has a cost), file the ticket with its acceptance test.
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "Repair a wrong check or scene only if a bar would go undecided without it. Remove a check that no bar needs from the test table, and delete it when nothing else names it. Write one line that starts `record:` on the mod's `polish.md` as the record. File no ticket."
- Situation: a run finds a wrong check in pipeline tests (pipeline machinery): file the ticket with its acceptance test, or file no ticket and write a record: line
- Suggested: say that a defect fixed in the same run is filed with --did-it, and that a wrong mod check takes the record: line
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.6 `a conductor decides when away`** [clash]
- Before (CLAUDE.md): When the user is away, the Conductor decides for the user.
- With: /home/mandrake/rm/runs/clones/RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_2026W50.det/src/RimMandrake/rimflow/roles/designer.md: "**Away, you park.** To park a concept is to stop all work on it until the user's own word on its item."
- Situation: the user is away and a Designer step ends in a question for the user: this row and Evidence-for-Ask give the call to the Conductor or the obvious answer, the Designer role parks until the user's own word
- Suggested: say whether the Designer's park waits for the Conductor's act, or only for the user's five acts
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.7 `a evidence for ask scope`** [clash]
- Before (CLAUDE.md): **The Evidence-for-Ask rule** applies to every agent that would pause for the user.
- With: /home/mandrake/rm/runs/clones/RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_2026W50.det/src/RimMandrake/rimflow/roles/designer.md: "**Silence never advances.** `waiting_owner` holds until an owner event naming the item arrives."
- Situation: a Designer question outside the five acts has no evidence against the obvious answer: Evidence-for-Ask takes the obvious answer, the Designer role holds for an owner event
- Suggested: make the Designer role take the obvious answer for questions outside the five acts, or name its exception here
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.8 `a delete wrong material`** [clash]
- Before (CLAUDE.md): Delete wrong material.
- With: /home/mandrake/rm/runs/clones/RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_2026W50.det/src/RimMandrake/rimflow/roles/list_onboard.md: "- duplicate: supersede it (`cli.py supersede <ID> --by <the live twin> --seat BENCH --publish`)."
- Situation: an agent finds a duplicate ticket: the list onboarding role supersedes it, this row says delete, do not supersede
- Suggested: say whether a duplicate ticket is wrong material (delete) or a twin (supersede)
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.9 `a write limit danger beside`** [clash]
- Before (CLAUDE.md): Write a limit's danger and its evidence beside the number, on the boundary page under LIMITS, or in the brief.
- With: /home/mandrake/rm/runs/clones/RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_2026W50.det/src/RimMandrake/rimflow/roles/designer_lock.md: "The judge stops at the second `not_covered`, at a fourth judge run, or at judge spend past 4x its p90."
- Situation: the coverage judge's stop names a fourth run and 4x its p90 with no evidence beside the numbers
- Suggested: write the danger and its evidence beside the designer_lock numbers, or remove them
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.10 `a four acts name lost undo`** [repeat]
- Before (CLAUDE.md): Four Conductor acts also name `lost:` and `undo:` in the `--why`: a cut of the user's OWNER bridge hold; a change to the account order or the leave line of the shared account; a deletion or overwrite of work that is not ours; a looser or removed bar.
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "Only the Conductor window may cut the user's OWNER hold before 45 min, with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why \"…; lost: …; undo: …\"`."
- Situation: both halves state the lost and undo of a cut of the OWNER hold
- Suggested: keep the 45-minute detail in the bridge section; this row keeps the list of four acts
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.11 `a never fullscreen or focus`** [repeat]
- Before (CLAUDE.md): Never put the game in fullscreen or in focus.
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "These still bind: the user's OWNER hold, the `./bridge` override, no flyer flight, and never fullscreen or focus the game."
- Situation: both halves forbid fullscreen and focus
- Suggested: keep one; the bridge section's list may point to this row
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.12 `a bridge override tool line`** [repeat]
- Before (CLAUDE.md): ./bridge [conductor|free]                           the user's override; bare ./bridge says who has it
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "The user overrides with `./bridge conductor|free`."
- Situation: the tools table and the bridge section both state the override
- Suggested: keep the tools line as the index entry; drop the bridge section line or the reverse
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.13 `a game lock tool line`** [repeat]
- Before (CLAUDE.md): python3 src/RimMandrake/rimflow/game_lock.py query  who drives each game (claim|release|run): the one record
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "Each game's driver lock is the one record of who drives that game. Read and write the lock with `python3 src/RimMandrake/rimflow/game_lock.py`, which is cheap to call."
- Situation: the tools table and the bridge section both name game_lock.py as the one record
- Suggested: keep the tools line short as an index entry
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.14 `a game idle ok tool line`** [repeat]
- Before (CLAUDE.md): ./game --idle-ok --why "<your reason>" down|loading|up   a reboot is yours to call; do not ask. ./game --idle-ok takes the bridge;
                                                    release it after (rimflow bridge release --mine).
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "To take a free game, use `rimflow bridge take --idle-ok --for \"<what>\"` and `./game --idle-ok --why \"<what>\" ...`. Each such act goes in the user's daily digest, class `bridge idle`."
- Situation: the tools table and the bridge section both state ./game --idle-ok takes the bridge
- Suggested: keep one statement of --idle-ok
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.15 `a protect only these saves`** [repeat]
- Before (CLAUDE.md): Protect only these: the canonical world saves (`infrastructure/state/CANONICAL_SAVE.md`); a save that waits for the user's review (§Options he must LOOK at ship as a savegame); and the user's look at staged work on ArchBig or ArchSmall, which the user's OWNER hold and `./pipe off game:<name>` guard.
- With: /mnt/d/ClaudeWork/rimmandrake/conductor/crystallize_2026W50/job4_claude_md/old-part-b.md: "The user's OWNER hold and `./pipe off game:<name>` guard the game that the user looks at."
- Situation: both halves say the OWNER hold and pipe off guard the user's look
- Suggested: keep the guard named in one place
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.16 `b conductor decides at filing`** [clash]
- Before (CLAUDE.md): The Conductor decides at filing and does not ask the user, as the user-level rule also says.
- With: ~/dev/Lodestar/claude/rules/design-versions.md
- Situation: A helper files a change to a mod. The user-level rule says "The agent that files a change decides at filing whether it is Convergent or Divergent, and tells the user after"; this row gives the decision to the Conductor and says the user-level rule "also says" so, which it does not.
- Suggested: The Conductor decides at filing and does not ask the user. In this repo this narrows the user-level rule: a helper that files a change only recommends (next row).
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.17 `b helper names recommendation`** [clash]
- Before (CLAUDE.md): A helper that files a change names its recommendation: current version, next version or Polish list.
- With: ~/dev/Lodestar/claude/rules/design-versions.md
- Situation: A helper files a change. The user-level rule lets the filing agent decide current or next version; this row lets the helper only recommend.
- Suggested: Keep the row and mark it as the repo's narrowing of the user-level rule (see the Conductor-decides row).
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.18 `b push the tag`** [repeat]
- Before (CLAUDE.md): Push the tag.
- With: ~/dev/Lodestar/claude/rules/design-versions.md
- Situation: The user-level rule already says to tag the pass commit and "push the tag".
- Suggested: Drop this sentence; keep the repo-specific tag form `mod/<Mod>/v<version>` in the row before it.
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.19 `b keep next pointers`** [repeat]
- Before (CLAUDE.md): Keep every open `NEXT:` pointerᴸ, with its item ID (`` `ID` — state; NEXT: <action> ``).
- With: ~/dev/Lodestar/claude/rules/handoff-on-reboot.md
- Situation: The pointer form in the parenthesis repeats the user-level line "Every pointer reads `ID` — state; NEXT: <one imperative action>".
- Suggested: Keep every open `NEXT:` pointer with its item ID in the summary; drop the repeated form.
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.20 `b instrument fault repaired no strike`** [clash]
- Before (CLAUDE.md): The run that finds an instrument fault repairs it; the item waits without a strike.
- With: ~/dev/Lodestar/claude/rules/verifier-integrity.md
- Situation: A check that passed before fails now and the run classes it an instrument fault. The user-level rule says "When a check that passed before fails now, stop and surface both states"; this row says the same run repairs the instrument and goes on.
- Suggested: State the order: record both states and the attribution first, then the run that found the instrument fault repairs it; the item waits without a strike.
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.21 `b agents may add bars and checks`** [clash]
- Before (CLAUDE.md): Agents may add regression checks and new north-star barsᴸ (`design/RimMandrake/delegation_policy.md` §1).
- With: ~/dev/Lodestar/claude/rules/named-not-numbered.md
- Situation: The pointer cites a section by bare number (`delegation_policy.md` §1); the user-level rule wants a number cited with what it numbers.
- Suggested: Cite it as `design/RimMandrake/delegation_policy.md` §What agents now decide alone.
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.22 `b old behaviour until build lands`** [clash]
- Before (CLAUDE.md): Until a build ticket of the report-cards design lands (`design/specs/2026-12-01-stages-are-report-cards/design.md` §14), the tick and the launchers keep doing what they did.
- With: ~/dev/Lodestar/claude/rules/named-not-numbered.md
- Situation: The pointer cites `design.md` §14 by bare number; the user-level rule wants a number cited with what it numbers.
- Suggested: Cite it as `design.md` §The build, in an order that the live mod can meet at every step.
- Recommend: the Conductor decides; pick one rule for the situation and reword the other to match.

**J4.23 `b repeat judge loop via forks`** [repeat]
- Before (CLAUDE.md): For a mod's line items, repeat the judge loop via forks until a judge passes.
- With: CLAUDE.md part b row "b judge loop and pipeline read" (and "b judge loop repeats")
- Situation: The judge loop that repeats via forks until a judge passes is stated in the report-card, judge-beside and touching-code sections.
- Suggested: Keep the fullest statement (the touching-code row, with its stops) and point to it from the other two sections.
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.24 `b judge loop repeats`** [repeat]
- Before (CLAUDE.md): For a mod, the loop repeats until a judge passes the work.
- With: CLAUDE.md part b row "b judge loop and pipeline read"
- Situation: Same judge-loop rule as the touching-code row.
- Suggested: Merge into the touching-code row or point to it.
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.25 `b refusing judge fixes`** [repeat]
- Before (CLAUDE.md): A judge that refuses a mod for a fault of the mod fixes the fault, test first.
- With: CLAUDE.md part b row "b blind judge fixes fault"
- Situation: A judge that sees a fault fixes it, test first, is stated in the report-card section and again in the touching-code section.
- Suggested: Keep one statement and point to it.
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.26 `b judge beside replaces fresh read`** [repeat]
- Before (CLAUDE.md): A sealed look verdict from `judge_beside.py` that covers the fix can take the place of the fresh read.
- With: CLAUDE.md part b row "b judge beside skips second read"
- Situation: A sealed `judge_beside.py` verdict that covers the fix replaces the fresh read: stated for a fast add and again for every code fix.
- Suggested: Keep the general row in the code-clean section; drop the fast-add copy or point to it.
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.

**J4.27 `b user override command`** [repeat]
- Before (CLAUDE.md): The user overrides with `./bridge conductor|free`.
- With: CLAUDE.md part a, command table line `./bridge [conductor|free]  the user's override`
- Situation: The same override command is listed in part a's command table.
- Suggested: Keep one: the rule line here, or the table entry.
- Recommend: the Conductor decides; a repeat leaves only the pointer to the rule doc.



## 5 The skill and tool proposals

He decides each one. None is applied. Lesson paths are under `D:\Luke\dev\RimMandrake\infrastructure\state\lessons\`.
"Not in the skill" means a grep of the target skill folder for the trap's key words finds nothing [measured, 2026-12-07].

**Last week's seven proposals are decided.** His answer of 2026-11-30 7:33 AM PST ("go for it") is recorded on
`RIMMANDRAKE_RECORD_HIS_ANSWERS_ON_SEVEN_W49_SKILL_MOVES` (closed) [measured, OWNER.jsonl]. Nothing of them is carried.

**`RIMMANDRAKE_PROPOSE_PROSE_CHECK_TO_USER_TOOLS_BELOW_TWELVE` — not entered: its entry gate is still not met.**
`guiding_prose_reader.md` has no commit since 2026-11-23 and its calibration hash is unchanged; the last reading is
W48's blind Opus judge, 88% false alarms (53 of 60), against a gate under 12% [measured, the item's note of
2026-12-07 08:29Z and `git log`]. The item's shape (2026-12-07) routes the next act to the Conductor: settle what a
false alarm is (the 12% and 88% readings used two standards), then tune and recalibrate the reader. Re-measuring
without that would repeat a number that nothing has moved.

**1. `RIMMANDRAKE_MOVE_TWO_PLANT_LESSONS_TO_MUTATE_YOUR_CHECKER`** — two lessons into `mutate-your-checker`
(MandrakeWorkflows, `D:\Luke\dev\MandrakeWorkflows\skills\mutate-your-checker\SKILL.md`).
- Moves: remove a planted fault from a copy of the file taken before the plant, never with `git checkout -- <file>`:
  checkout drops an uncommitted fix with the plant (`20261205T203106Z-BENCH-remove-planted-fault-from-copy-file.md`);
  a selftest that runs a tool's command line in a subprocess bypasses every in-process fake, and `--mutants` and the
  red run then run the real tool: a tool with a live effect must swap in its own recorder under test, and the selftest
  checks the swap first (`20261204T144005Z-BENCH-selftest-that-runs-tool-s-command.md`; Typora windows opened on his
  desktop twice, 2026-12-04).
- Why general: each is about planting faults and running checkers, in any repo. Both lessons name the skill as home.
  Not in the skill.

**2. `RIMMANDRAKE_MOVE_TWO_GIT_PROCESS_LESSONS_TO_GIT_EFFICIENCY`** — two lessons into `git-efficiency`
(MandrakeWorkflows).
- Moves: `subprocess.run(timeout=N)` on a `git fetch` kills only git; its fetch-pack and index-pack children live on in
  the caller's cgroup: run git in its own session and `os.killpg` on timeout (`20261206T010044Z-BENCH-subprocess-run-timeout-n-git-fetch.md`;
  two orphans starved the Dispatcher tick for 34 min, 2026-12-06); a push retry loop that greps `main -> main` reads
  ` ! [rejected] main -> main (fetch first)` as success: decide a push by its exit code and a re-read of the remote ref
  (`20261204T164935Z-BENCH-push-retry-loop-that-greps-main.md`).
- Why general: any tool that shells out to git meets both. Not in the skill.

**3. `RIMMANDRAKE_MOVE_TWO_WSL_LESSONS_TO_WSL_WINDOWS_PLUMBING`** — two lessons into `wsl-windows-plumbing` (Hestia,
`D:\Luke\dev\Hestia\.claude\skills\wsl-windows-plumbing\SKILL.md`).
- Moves: `wsl.exe` without `--exec` hands its joined arguments to the login shell (zsh on Archmagi), which globs a git
  pathspec and splits a quoted argument (`20261203T183826Z-BENCH-wsl-exe-without-exec-hands-its.md`); `python.exe`
  reads a WSL clone as `\\wsl.localhost\...`, so a deep path passes MAX_PATH (260): use an extended-length
  `\\?\UNC\` path (`20261204T202743Z-BENCH-python-exe-reads-wsl-clone-as.md`).
- Why general: any WSL tool that calls Windows, or Windows code that calls WSL. Not in the skill. (The third WSL lesson
  of the week, WSL cannot reach Windows localhost, `20261201T143516Z`, is already in the skill's loopback lines: not
  proposed.)

**4. `RIMMANDRAKE_MOVE_CODEX_INPUT_CAP_LESSON_TO_CHATGPT_CONSULT`** — one lesson into `chatgpt-consult` (Dispatch,
`D:\Luke\dev\Dispatch\skills\chatgpt-consult\SKILL.md`).
- Moves: a Codex consult refuses an input over 1,048,576 characters (`input_too_large`, exit 1 in 2 s); the count is the
  prompt plus every `-f` file plus about 5% wrapping; total the files with `wc -m` first and split into consults of
  whole files (`20261204T150434Z-BENCH-gpt-consult-input-limit-one-megabyte.md`; also met by a fresh read of
  1,416,985 characters, `20261203T211404Z-BENCH-fresh-read-large-pipeline-file-maturation.md`).
- Why general: the door serves every project on both machines; met twice in two days. Not in the skill.

**5. `RIMMANDRAKE_MOVE_TRANSCRIPT_TOKENS_LESSON_TO_EFFICIENT_SUBAGENTS`** — one lesson into `efficient-subagents`
(MandrakeWorkflows, §Context burn).
- Moves: a Claude Code transcript (`.jsonl`) holds a measured token count of the whole context at each main-thread call
  (`usage`: input + cache_read + cache_creation) and the thinking tokens (`usage.output_tokens_details.thinking_tokens`),
  though thinking blocks store no text: measure context burn in tokens from these fields, not in characters, and never
  report thinking as UNMEASURED (`20261205T030730Z-BENCH-claude-code-transcript-jsonl-holds-measured.md`). The
  lesson's RimMandrake tool (`context_ledger.py`) stays here; only the transcript facts move.
- Why general: every project measures its sessions' context. The lesson names the skill as home. Not in the skill.

**6. `RIMMANDRAKE_MOVE_POSITIVE_COUNT_LESSON_TO_NOTHING_RULE`** — one lesson into the user-level rule doc
`D:\Luke\dev\Lodestar\claude\rules\distinguish-nothing-from-zero.md`.
- Moves: an outcome check that counts non-matching lines (`grep -vc ... = 0`) holds when the producer prints nothing;
  count the positive lines and test for the expected number, and see the check fail on a planted fault
  (`20261201T180409Z-BENCH-outcome-check-that-counts-non-matching.md`).
- Why general: a concrete case of the rule's own subject, in any shell check. Not in the rule doc.

**7. `RIMMANDRAKE_PROPOSE_SYSTEMD_USER_UNITS_SKILL_FIVE_TRAPS`** — a new user-level skill (or a reference
of an existing machine skill) for systemd user units on the WSL machines.
- Moves: five lessons of 2026-12-03..06: a child of a user service dies when the service ends (cgroup kill), even with
  `start_new_session` (`20261204T033808Z-BENCH-systemd-service-children-die-with-it.md`); a unit that fetches git in
  `ExecStartPre` gets the 90 s start limit unless `TimeoutStartSec` is set (27 kills, 22 GB of tmp_pack,
  `20261204T142112Z-BENCH-systemd-unit-that-fetches-git-execstartpre.md`); a non-Persistent timer has an empty
  `LastTriggerUSec` after a boot (`20261204T155837Z-BENCH-systemd-timer-that-not-persistent-has.md`); a timer's last
  firing is no liveness reading while its oneshot run is in flight (`20261206T012040Z-BENCH-timer-s-last-firing-no-liveness.md`);
  a user-manager environment variable is inherited by every unit started while it is set
  (`20261204T183016Z-CONDUCTOR-systemd-user-manager-variable-publish-door.md`).
- Why general: Lodestar's sweep and every project's timers on Archmagi and SteveDesktop run as systemd user units; no
  skill or rule doc holds any of the five [measured: grep of `~/dev/Lodestar/claude/rules` and
  `~/dev/MandrakeWorkflows/skills` for LastTrigger, Persistent, cgroup, ExecStartPre, TimeoutStartSec finds only the
  remote-control skill's own timer file]. The two liveness traps could instead go into
  `~/dev/Lodestar/claude/rules/done-means-running.md` [guess ~50% that he prefers that home for them].
- Evidence of cost: a Dispatcher tick starved 34 min; two fixers launched on a false outage; 22 GB of garbage; a publish
  incident.

**8. `RIMMANDRAKE_MOVE_LAST_JSON_LESSON_TO_GRADER_VALIDATION`** — one lesson into `grader-validation`
(EvidenceBoundPapers, `D:\Luke\dev\EvidenceBoundPapers\skills\grader-validation\`).
- Moves: a `claude -p` judge can write an answer, see its slip and write a corrected JSON object after it; a parser
  that takes the text from the first brace to the last reads no JSON and loses the verdict: take the last whole JSON
  object (`json.JSONDecoder.raw_decode` from each brace) (`20261130T154404Z-BENCH-judge-may-write-corrected-second-json.md`).
- Why general: any model judge parsed by a program. Better home in doubt: the lesson names the RimMandrake art skill;
  the trap is about model output, not art [guess ~60% that grader-validation is the right user-level home].

Looked at and not proposed: the two-machine census lesson (`20261130T171243Z`) is about this project's machines (its
home is `infrastructure/state/facts/instrument_traps.md`, a job-3 matter); the reboot-record lesson (`20261130T183031Z`)
is already in `claude-remote-control` (`incident-log.md`, `breakglass_reboot_check.py`) [measured]. No other open item
starts `RIMMANDRAKE_PROPOSE_` [measured, `rimflow queue`].

