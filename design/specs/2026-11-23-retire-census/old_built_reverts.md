# The old built and validated items: were the landed ones reverted later? (2026-11-24, part 1 of the sort)

Item: `RIMMANDRAKE_SORT_OLD_BUILT_ITEMS_CHECK_REVERTS_BEFORE_CLOSING_212`. Rows: `old_built_rows.tsv` beside this page.
Nothing was closed, dropped or routed. The scripts (hard-wired paths, not kept in the repo) are
`D:\ClaudeWork\scratch\sort212\{c2,surv,plant,dead}.py`.

1. **The set is 355 now** [measured]: 248 built, 107 validated, last event before 2026-11-14 UTC; the `home` and `shape`
   events of 2026-11-23 are not counted as a touch. The revive run had 362.
2. **The groups** [measured]: 205 landed with no run or a last pass (the revive run had 212); 43 with a last fail or partial
   (44); 107 with no `src/` commit that names them (106). "Landed" counts a commit that names the item in its message or
   touches its item page, and touches `src/`. A commit that names more than 15 of the items is not counted.
3. **Each of the 355 owes at least one criterion** [measured, `model.close_refusals`]. `owed` is refused as the work, not
   as form, in `_close_gate`, so a helper cannot close the 205. By reading the code, the words of the owner or the
   Conductor window do not lift `owed` either, although the refusal text says that they do (not tried).
   `revive_rows.md` point 7 (no level-tagged pass is needed) is about `unchecked`, which is a different refusal.
4. **Reverts: none shown, none ruled out.** Instrument: for each landed commit, the share of its added text lines (24
   characters or more) that still stand anywhere in `src/`.
   - It sees a planted revert: for 12 sampled commits, the parent tree in place of main reads 0.00 to 0.15.
   - Of the 205: 162 have every commit at 0.80 or more. 43 have one commit below 0.80 or no text lines at all (art or a
     DLL), column `suspect`. No whole item reads 0.20 or less. The lowest whole items: `LANTERNDEEPS_ANSWERING_RITE_BUILD_1`
     0.23; `FLAME_STATUES_MOD_BUILD_1`, `RECKONING_HISTORYEVENT_REWIRE_OFF_QUESTEND` and
     `VEE_SOLAR_REWIRE_GEOMETRY_PAINTS_IT` 0.31 (one shared commit, `023b74ba85`).
   - A low share is a rewrite or a revert. Nobody has read the 43, so the number of reverts among them is UNMEASURED.
   - 0.80 was picked, not calibrated. The instrument cannot see a revert of a small part, of art, or of a removal.
   - 2 commits name the sha they revert; neither is a landed commit of the 205. 4 of the 205 are named in a commit that
     holds the word revert: `RUST_CATHEDRAL_MECHANICS_1` (`4199580f21`), `FISH_BESTIARY_BUILD_1` (`414378968f`),
     `CUT_FALLOUT_GENERATED_DATA_1` (`072d332c62`), `TERMINALBIOMES_REVIEW_FIXES_1` (`6ae1181532`). Not read.
5. **The owner's later ruling is on the same items.** After this item was filed he asked for grouping by home and a kept
   list (2026-11-23, 8:35 PM PST, `RIMMANDRAKE_GROUP_OLD_TICKETS_BY_HOME_AND_KEEP_THE_LIST_FOR_GOOD`), and no one-by-one
   Shape runs. That page still waits for him. 282 of the 355 carry a home there; the other 73 have none. Mod tickets wait for
   the mod's Designer and do not enter Shape.

## Part 2, 2026-12-08: the reverts are measured, and the sort is done

Rows: `old_built_sorted.tsv` (one row per item of the 355), revert reads: `old_built_kills.jsonl`. Ledger replay and
git reads of origin/main on 2026-12-08 (Opus session on the Work Desktop; git searches ran on Archmagi).

1. **Still open: 287 of 355** [measured]: 198 built, 89 validated. The other 68 closed since 2026-11-24 (29 dropped, 28
   done, 7 ready, 3 superseded, 1 doing). Groups of the 287: 166 landed, 22 last fail or partial, 99 with no commit naming them.
2. **Reverts: 0** [measured]. The 30 suspects still open (of the 43) were read commit by commit: 46 low-survival
   commits, each searched only in its own files (deleted files: the commit that deleted them; surviving files: `git log -S`
   on three dead lines, pathspec = that commit's files; 8.5 min on Archmagi). Every loss is a later move, rename,
   rewrite or owner cut: the RUT_ to RM_ tier moves (`27e5a30aaa`, `85778604198`, `ee7c219b70`), mod moves
   (`5bd6b22a43`, `7220e94df2`, `8ce9d3a9de`), owner cuts (`f100b170dc` the Nine's rites to v2, `67aaa14ef8` Stillsand
   fluff, `9ebc811736` Webwork front creep, `0830cd681d` wet-bulb into heat, `f8d58ede58` 15 cut creatures) and the
   Relentless retirement (`b28e0d6975`, which removed only the proof-line tool, not mod work). No commit says it reverts one.
   The 4 commits worded "revert" (part 1 point 4) are of this kind: `6ae1181532` says the silt trap "reverted" cells (a code
   behaviour); `072d332c62` repairs an earlier overwrite; `RUST_CATHEDRAL_MECHANICS_1` and `FISH_BESTIARY_BUILD_1` closed
   since. The instrument still cannot see a revert of art or of a removal.
3. **Group 3 is not "no commit on main"** [measured]. Each of the 287 built shas was read: 36 are on main; 251 are
   pre-rebase shas whose commit sits on main under the same subject, or the same `src` patch-id, as a twin (248
   patch-id identical, 2 matched by `src` patch-id only: `087be85f1c`, `ce82d8041d`; 1, `GARDEN_ESCALATION_PROGRESS_FIX_1`,
   has a subject twin `6a5d90dadf` with no `src` part, so its code on main is UNMEASURED). The 99 had no commit *naming*
   them; their work is on main all the same. No reader is owed for "is it on main".
4. **Nothing closes by evidence** [measured]. Every one of the 287 owes a criterion at L1 or above (L2 369, L1 87,
   GREEN-MIN 79, L4 46, L3 31, GREEN-FULL 4 criteria). `close_refusals` refuses `owed` to every closer, his word
   included ("Owed is a fact"); the only honest ends are a live verify at the level, a re-written criterion
   (`implemented --criteria-file`), or a drop with proof. Old-work rule (standing_rulings.md §Old work is filtered): a
   program drops only on proof the target is gone or the check holds on main. `dead_ticket_drop.py plan` on origin/main
   names none of the 287. Of the defNames the owed criteria name, none is gone from `src`.
5. **Where they go** [read from code; `mod_members` run on Archmagi for 4 mods: Stillsand 20, TerminalBiomes 17,
   EnvironmentalHazards 13, Scarlands 13 of these items join their bundle]: 275 of 287 are one mod's work (`mod_work.reading`). The store has
   `ticket_lane.onboard_classes.mod = on`, and `work_bundle.mod_members` joins an old open ticket of a mod (any state but
   done/dropped/superseded; `is_old` reads true for 286 of the 287) to that mod's road-back bundle, worked by
   `roles/list_onboard.md` step A (read against code, close, drop, supersede). So the List Pipeline does not take them,
   and a Shape run per item is not owed. 12 are list work: 9 are blocked (full-list until the integration phase, the raid
   pause, a held mod or an unproven seabed descent) and 3 are free (`PROPANE_LAKE_MECHANICS_FIRST_SCRIPT_1` GREEN-MIN,
   `SCRUB_WIND_BUILD_LEAN_ON_PURPOSE` L4, `WORLD_STARS_REPAIR_STILL_SPINNING_FOR_NOBODY` L2, which the game-work pause holds).
6. **Dropped on proof: 1.** `LANTERNDEEPS_ANSWERING_RITE_BUILD_1`: the owner moved the Nine's rites to v2 and
   `f100b170dc` removed the Answering from the game; no Answering file is on main; the spec is kept in
   `design/RimMandrake/v2_nine_rituals.md`.
7. **For the Conductor to judge (not dropped here):** 40 open items owe only GREEN-MIN or GREEN-FULL, the north-star bars.
   The north-star trial is retired by drops of 2026-11-17 (Pyrelands) and 2026-12-05 (Graffiti), but no standing ruling
   says so, so a program may not drop them on that ground. Each is one mod's `*_FIRST_SCRIPT_1` or like it (column `action`).
   `STILLSAND_SKELETONS_REMAINDER_1` A3 names dune burial, which the owner cut (`67aaa14ef8`).
