# Independent Inspection Report (`trial_inspect_a`)

Inspected all 482 rows of `old_rules.jsonl` (lines 2–483, skipping line 1 `{"format": 2}`) against all six files in `new_files/`:
- `CLAUDE.md` (413 lines)
- `design/RimMandrake/standing_rulings.md` (1,025 lines)
- `design/RimMandrake/biome_rulings.md` (146 lines)
- `design/RimMandrake/delegation_policy.md` (146 lines)
- `infrastructure/agents/Agent_Policy.md` (153 lines)
- `infrastructure/agents/CHARTER.md` (143 lines)

## 1. Summary of `not found`, `found, meaning changed`, and Cross-File Disagreements

### Overall Verdict Counts (482 rows)
- **`not found`**: **1** row (Row 334)
- **`found, meaning changed`**: **5** rows (Rows 34, 78, 300, 380, 455)
- **`found, same meaning`**: **476** rows (375 verbatim in `CLAUDE.md`; 101 reworded or condensed into `standing_rulings.md` with equivalent meaning; 3 of the verbatim rows also have pre-existing cross-file disagreements noted in §1.3 below)

### 1.1 `not found` (1 row)

#### Row 334 — `later stage and walked bars pointer` (`pointer`)
- **OLD:** "For a thing only a later stage can decide, and keeping untouched walked bars out of another look, see `design/RimMandrake/standing_rulings.md` §The Conductor advances past gates on evidence and §A stage is a report card."
- **NEW:** *(not found in `CLAUDE.md` or in `design/RimMandrake/standing_rulings.md` §A stage is a report card)*
- **Detail:** Deleted completely from `CLAUDE.md` L330–L335. While `standing_rulings.md` L981 still contains the untouched walked-bars rule inside `§A stage is a report card`, neither `CLAUDE.md` nor `standing_rulings.md` L974–L986 points to `§The Conductor advances past gates on evidence` (at `standing_rulings.md` L997–L1003, which still claims `Root line: CLAUDE.md §A stage is a report card; a run does not end for a stage.`). That section is now orphaned with zero inbound pointers from `CLAUDE.md`.

### 1.2 `found, meaning changed` (5 rows)

#### Row 34 — `send design work to designer` (`act`)
- **OLD:** "Send design work to the Designerᴸ (`src/RimMandrake/rimflow/roles/designer.md`)."
- **NEW:** CLAUDE.md L38: "Send the formal design pass of commissioned work, a concept that the pipeline will build, to the Designerᴸ (`src/RimMandrake/rimflow/roles/designer.md`). Send other design work by `infrastructure/agents/Agent_Policy.md`." | standing_rulings.md L885 (pointed to by CLAUDE.md L39): "Route design to the Designer (`src/RimMandrake/rimflow/roles/designer.md`)"
- **Location:** CLAUDE.md L38; Agent_Policy.md L15-L20; CONTRADICTS standing_rulings.md L885
- **Why meaning changed:** Narrows Designerᴸ from all design work to only the formal design pass of commissioned work, routing other design work via `Agent_Policy.md`. Cross-file contradiction: `standing_rulings.md` L885 still unconditionally routes design to the Designer.

#### Row 78 — `pause only with concrete evidence` (`prohibition`)
- **OLD:** `Pause only with concrete evidence against the obvious answer.`
- **NEW:** CLAUDE.md L82: "Pause for the user only with concrete evidence against the obvious answer that shows the user would answer much better than the Conductor." | delegation_policy.md L29: "Pause for the user only with concrete evidence against the obvious answer: a record, a measurement, or the user's earlier words. The evidence shows that the user's insight, ability, knowledge or judgment would give a much better answer than the Conductor's."
- **Location:** CLAUDE.md L82; delegation_policy.md L29
- **Why meaning changed:** Tightens the pause condition: concrete evidence against the obvious answer alone is no longer enough; it must also show that the user would answer much better than the Conductor.

#### Row 300 — `fast add open actions` (`fact`)
- **OLD:** `The command files the ticket, writes the brief and launches one detached worker.`
- **NEW:** standing_rulings.md L930: "`open` lands `infrastructure/state/fast_adds/<ID>.json`, files the ticket with outcome check `fast_add.py status <ID>`, and launches one detached worker."
- **Location:** Removed from CLAUDE.md; standing_rulings.md L930
- **Why meaning changed:** Removed from `CLAUDE.md`. In `standing_rulings.md` L930, 'writes the brief' is absent and replaced by 'lands `infrastructure/state/fast_adds/<ID>.json`' and 'with outcome check `fast_add.py status <ID>`'.

#### Row 380 — `live gate open requirements` (`fact`)
- **OLD:** "`python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>` reads OPEN only when three things are true: the Offline build card is complete, the Blind challenge card is complete, and the live plan is landed and decides every locked bar."
- **NEW:** CLAUDE.md L349: "Take a mod version through four steps, each only after the step before it is complete: the build; the offline tests, all green; the live plan (`design/concepts/<Mod>/version/live_plan.md`, `live_plan.py draft|check <Mod>`), landed; the live pass on `small_list.json`, recorded with `maturation.py live-row` (UNRUN with its command when no game can take it). `report_cards.py live-gate <Mod>` reads OPEN only when the first three steps are complete." | standing_rulings.md L471: "`report_cards.py live-gate <Mod>` reads `OPEN` only once the Offline build and Blind challenge cards are complete and `live_plan.md` decides every locked bar" (script path only in Checked by: L480 `src/RimMandrake/rimflow/report_cards.py`)
- **Location:** CLAUDE.md L349 (DISAGREES WITH standing_rulings.md L466, L471)
- **Why meaning changed:** In `CLAUDE.md` L349, 'the first three steps' omits the Blind challenge card and 'decides every locked bar', weakening the `live-gate` OPEN condition and contradicting both OLD and `standing_rulings.md` L466 & L471. Also drops the runnable command path `python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>` from both `CLAUDE.md` L349 and `standing_rulings.md` L471.

#### Row 455 — `no page status behavior` (`fact`)
- **OLD:** `Code with no page reads NO PAGE, not DIRTY, and gets its page when someone next changes it, or when it is on a mod's next-step path.`
- **NEW:** CLAUDE.md L391: "Code with no page reads NO PAGE, not DIRTY. Mod code gets its page when someone next changes it, or when the next step of the mod's work runs through it. Pipeline code gets its page when someone next extends it: a new state, input form, read of the outside world, or verb that kills, deletes, locks or launches. A one-line fix owes no page. Do not write pages for untouched code." | standing_rulings.md L814: "Pipeline machinery owes a page when the machinery is new. Pipeline machinery also owes a page when a change adds a state, an input form, a read of the outside world, or a verb that kills, deletes, locks or launches. A one-line fix owes none. An existing component gets its page when it is next extended, never in a sweep."
- **Location:** CLAUDE.md L391; standing_rulings.md L148, L814
- **Why meaning changed:** Previously all code with no page owed a page when next changed; now only mod code owes a page on any change/next step, while pipeline code owes a page only when next extended (a new state, input form, read of the outside world, or verb that kills, deletes, locks or launches), and a one-line fix owes no page.

### 1.3 Cross-File Disagreements on Unchanged `CLAUDE.md` Rows & Notable `CLAUDE.md`-Only Condensations

The following rows keep the same meaning overall (marked `found, same meaning` in §3) but exhibit a cross-file contradiction between `CLAUDE.md` and a pointed-to file, or a condition/actor condensed out of `CLAUDE.md` alone:

1. **Row 45 (`file tickets for findout only`) — Cross-file tension:**
   - **OLD / NEW `CLAUDE.md` L51:** `file tickets only for find-out work.` (matches `CHARTER.md` L24: `Tickets are only for work that must still be found out by the pipeline.`)
   - **Pointed-to `standing_rulings.md` L657–L659 & L367:** Instructs every pipeline agent, program, and Conductor helper encountering a pipeline defect that `has a clear cause and a known fix` (or a limit in pipeline machinery without a named danger) to `File the ticket with its acceptance test. Then do the fix in the same run, tests first.` (Contrasts with `CLAUDE.md` L51's blanket rule and with `standing_rulings.md` L174 Test 2, which restricts ticket filing to hand-offs with Test-2 evidence.)
2. **Row 64 (`conductor decides remaining calls mindfully`) — Cross-file `--per-ruling` & digest-class mismatch:**
   - **OLD / NEW `CLAUDE.md` L69:** "and the Conductor may decide all other calls mindfully (`--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`)," (matches `delegation_policy.md` L53 & L58, which list `lifting a Hold` as a Conductor act logged with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`, class `conductor act`)
   - **Pointed-to `standing_rulings.md` L836 (`§Owner hold`):** Instructs lifting a hold with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE --why "<reason>"`, logged as `delegated: scope`.
3. **Row 120 (`fresh opus reviews user outputs`) — Cross-file contradiction:**
   - **OLD / NEW `CLAUDE.md` L123:** `Review every sheet, capture, walkthrough, or report with a fresh Opus judge before showing it to the user, fixing or dropping broken items first.`
   - **Pointed-to `standing_rulings.md` L234 (`§Nothing reaches the owner unread`):** `the presenter inspects every item an agent can judge, either directly or via a naive judge (a fresh-context Opus that did not make the item; for a large sheet, use src/RimMandrake/Utils/gpt_consult.py).` (`CLAUDE.md` requires a fresh Opus judge; `standing_rulings.md` permits direct inspection by the presenter OR a fresh Opus judge.)
4. **Row 299 (`conductor opens fast add command`) — Actor dropped from `CLAUDE.md` alone:**
   - **OLD:** "The Conductor opens a fast add with one command: `python3 src/RimMandrake/rimflow/fast_add.py open <Mod> --owner-said "<the user's words>" --design-file <F>`."
   - **NEW `CLAUDE.md` L319:** `Open it with python3 src/RimMandrake/rimflow/fast_add.py open <Mod> --owner-said "<the user's words>" --design-file <F> (--dry-run changes nothing).` (Drops `The Conductor` from `CLAUDE.md`; preserved in `standing_rulings.md` L930: `the Conductor writes a design file ... and runs ...`.)
5. **Row 302 (`fast add lane refusals`) — Refusal list & `VERSION.json` dropped from `CLAUDE.md` alone:**
   - **OLD:** "The fast add lane refuses a current Design Version that is not locked (`VERSION.json` state), a held mod, a passed version and a bar with a number."
   - **NEW:** `CLAUDE.md` L318 keeps only `for a locked mod`; `standing_rulings.md` L931 keeps all four refusal classes (unlocked, held/`pipe off`, passed version, bar with tuning numbers) without explicitly naming `VERSION.json`.
6. **Row 319 (`pipeline runs one blind round`) — Scope dropped from `CLAUDE.md` L328 alone:**
   - **OLD:** `The full pipeline runs one blind round (Stages 4 and 5) for each mod version.`
   - **NEW `CLAUDE.md` L328:** `Run one blind round (Stages 4 and 5) for each mod version.` (Drops `The full pipeline`; fast add L320 and Tweak L339 still state their exemptions.)
7. **Row 336 (`refusing judge fixes fault first`) — Permissive vs mandatory phrasing across files:**
   - **OLD:** `A judge that refuses a mod for a fault of the mod fixes the fault, test first.`
   - **NEW:** `CLAUDE.md` L385 & `standing_rulings.md` L186 keep mandatory `fixes ... test first`, whereas `standing_rulings.md` L953 & L978 phrase it permissively (`may question the builder, make the fix test-first` / `may ask the builder, fix test-first`).

## 2. Terms I Could Not Place and Lines I Could Not Act On

### 2.1 Unplaced Terms & External References
The following terms and external documents are relied upon by the six inspected files without being defined inside `new_files/`:
- **Precision terms marked `ᴸ` (defined externally in `LEXICON.md` and its inherited fleet tier, not present here):** `Conductorᴸ`, `Maturation Pipelineᴸ`, `Operationsᴸ`, `Designerᴸ`, `Pyrelandsᴸ`, `on holdᴸ`, `judgeᴸ`, `NEXT:` pointerᴸ, `seatᴸ`, `helperᴸ`, `subagentᴸ`, `standing rulingᴸ`, `itemᴸ`, `liveᴸ`, `Baroque Biomesᴸ`, `Utinni layerᴸ`, `Design Versionᴸ`, `bridgeᴸ`, `walkᴸ`, `tickᴸ`, `locked barᴸ`, `OWNER bridge holdᴸ`, `CALIBRATED briefᴸ`, `offlineᴸ`, `barᴸ`, `holdsᴸ`, `Test Pilotᴸ`, `Dispatcherᴸ`, `rulingsᴸ`, `seat handoffᴸ`.
- **Undefined project shorthand / identifiers:** `<tsn>` (`CONDUCTOR:<tsn>` in `delegation_policy.md` L32, `OWNER:<tsn>` in `standing_rulings.md` L623 & L933); `seat BENCH` and `RM_ROLE_UNIT` (`delegation_policy.md` L52); `Artifact/ArtifactData` (`Agent_Policy.md` L108); `RimSage` (`mcp__rimsage__*`); `Lodestar` / `Lodestar Burning` / `Hestia`; `MandrakeWorkflows`; `Utinni` vs `RimUtinni`; `Ashkarr` (`ASHKARR_WORLDMAP_tiles.csv`); `Gimme Some Slack` (`CHARTER.md` L17); `Fable 5.2` / `Opus 5.5` / `Sonnet 5.5` (gateway reachability deferred to `~/dev/Dispatch/bin/delegate where`).
- **External documents required before acting (not in `new_files/`):** `LEXICON.md`, `PURPOSE.md`, `GUIDING_PRINCIPLES.md`, `infrastructure/agents/CONDUCTOR.md`, `infrastructure/GAME_STATE_WORKFLOW.md`, `design/RimMandrake/GIT_WORKFLOW.md`, `skills/README.md`, `~/dev/Lodestar/claude/rules/subagents.md`, `infrastructure/state/facts/instrument_traps.md`, `infrastructure/state/facts/tool_traps.md`, `src/RimMandrake/rimflow/roles/builder.md`, `src/RimMandrake/rimflow/roles/designer.md`, `src/RimMandrake/rimflow/roles/code_review.md`, and the numerous `design/specs/.../boundary.md` pages.

### 2.2 Ambiguous, Contradictory, or Unactable Lines Across the New Files
1. **Contradictory design routing (`CLAUDE.md` L38 & `Agent_Policy.md` L15–L20 vs `standing_rulings.md` L885):** `CLAUDE.md` L38 and `Agent_Policy.md` L15–L20 route only the formal design pass of commissioned work to `Designerᴸ` and route all other design work via `Agent_Policy.md` (Opus/Fable helpers, detached Fable for blank-page whole-mod design, or user+Conductor window). Meanwhile `standing_rulings.md` L885 (linked as full text from `CLAUDE.md` L39) still says unconditionally `Route design to the Designer (src/RimMandrake/rimflow/roles/designer.md)`.
2. **Contradictory `live-gate` OPEN criteria & truncated command (`CLAUDE.md` L349 vs `standing_rulings.md` L466 & L471):** `CLAUDE.md` L349 states `report_cards.py live-gate <Mod> reads OPEN only when the first three steps are complete`, where the three steps listed omit the Blind challenge card and `decides every locked bar`, contradicting `standing_rulings.md` L466 & L471. Neither line includes the full runnable path `python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>` (the path appears only in `Checked by:` at `standing_rulings.md` L480).
3. **Orphaned full-text section (`standing_rulings.md` L997–L1003):** `## The Conductor advances past gates on evidence; a later test phase never holds a stage back` cites `Root line: CLAUDE.md §A stage is a report card; a run does not end for a stage`, but `CLAUDE.md` L330–L335 dropped Row 334 and no longer mentions or links to it.
4. **Contradictory ticket-filing rule for known pipeline defects (`CLAUDE.md` L51 & `CHARTER.md` L24 vs `standing_rulings.md` L657–L659, L367 & L174):** `CLAUDE.md` L51 and `CHARTER.md` L24 forbid filing tickets for known work (`file tickets only for find-out work`), and `standing_rulings.md` L174 (Test 2) restricts filing tickets to hand-offs with Test-2 evidence; yet `standing_rulings.md` L657–L659 and L367 tell pipeline agents and Conductor helpers finding a pipeline defect with a clear cause and known fix to file a ticket with its acceptance test and fix it in the same run.
5. **Conflicting `--per-ruling` ID and digest class for lifting an owner hold (`delegation_policy.md` L53/L58 vs `standing_rulings.md` L836):** `delegation_policy.md` L53 & L58 put lifting a Hold under `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS` (digest class `conductor act`), while `standing_rulings.md` L836 prescribes `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE` (logged `delegated: scope`). Also note the legacy ID suffix `FIVE_ACTS` despite the rule enumerating six user acts.
6. **Contradictory pre-user review requirement (`CLAUDE.md` L123 vs `standing_rulings.md` L234):** `CLAUDE.md` L123 requires `a fresh Opus judge` for every sheet, capture, walkthrough, or report, while `standing_rulings.md` L234 permits the presenter to inspect `either directly or via a naive judge (a fresh-context Opus...)`.
7. **Mandatory vs permissive judge self-fix rule (`CLAUDE.md` L385 & `standing_rulings.md` L186 vs `standing_rulings.md` L953 & L978):** The former state that a blind judge seeing a fault `fixes` it test-first; the latter state that a refusing judge `may` ask the builder and fix test-first.
8. **Provider-agnostic rule vs hard-named models (`CLAUDE.md` L107 & `standing_rulings.md` L1005–L1010 vs `Agent_Policy.md`, `CLAUDE.md` L123 & `standing_rulings.md` L234/L707):** `standing_rulings.md` L1010 says reserving a job for one model/harness requires measured evidence recorded in both the enforcing guard and boundary page, yet `CLAUDE.md` L123 (`fresh Opus judge`), `Agent_Policy.md` (`Fable 5.2`, `Opus 5.5`, `Sonnet 5.5`), and `standing_rulings.md` L707 (`one fresh Opus call`) pin specific models without citing reservation records.
9. **Eleven stale `Root line:` back-pointers in `standing_rulings.md` and `biome_rulings.md`:** These cite `CLAUDE.md` headings that do not exist under those names:
   - `standing_rulings.md` L22 (`§Where the full text lives` -> should be `§North-star validation`)
   - `standing_rulings.md` L79 & `biome_rulings.md` L87 (`§Direct Sun — one model, a pure function of geometry` -> `CLAUDE.md` L236 is `§One Direct Sun, a pure function of geometry`)
   - `standing_rulings.md` L284 (`§Account and capacity budget` -> `CLAUDE.md` L368 is `§Spare capacity: finish, then strengthen, then explore`)
   - `standing_rulings.md` L554 & L564 (`§The cheapest test that decides the bar`, `§Season-long play is play testing` -> folded under `CLAUDE.md` L361 `§A live test declares its kind`)
   - `standing_rulings.md` L606 (`§What Python cannot reach goes into the bridge's C#` -> folded under `CLAUDE.md` L270 `§How we debug`)
   - `standing_rulings.md` L872 (`§Where the full text lives` -> `CLAUDE.md` L398 is `§Rule prose can change without stopping a landing`)
   - `standing_rulings.md` L938 (`§A fast add takes one small idea of his to the game` -> `CLAUDE.md` L316 uses `the user's`)
   - `standing_rulings.md` L947 (`§One blind round per mod version, new tests only` -> `CLAUDE.md` L326 is `§Each mod version gets one blind round, on new tests only`)
   - `standing_rulings.md` L959 (`§A fresh judge beside the live game` -> `CLAUDE.md` L352 is `§A fresh judge may judge beside the live game`)
   - `standing_rulings.md` L972 (`§The opportunistic early look` -> `CLAUDE.md` L342 is `§A version heavy in visuals or UI offers the user an early look`)
10. **Style/terminology inconsistency (`standing_rulings.md` L860 vs `CHARTER.md` L100; `owner`/`his` vs `user`):** `standing_rulings.md` L860 bans emoji shouting in guiding docs, yet `CHARTER.md` L100 retains `## 🔴 The Conductor speaks with the owner's authority`; several `standing_rulings.md` headings also retain `owner`/`his` while `CLAUDE.md` uses `the user`.

## 3. Complete Row-by-Row Verdict Table (All 482 Rows of `old_rules.jsonl`)

| Row | Name | Verdict | Location / Details (OLD & NEW quoted for non-identical verdicts) |
|---:|---|---|---|
| 1 | `project title heading` | `found, same meaning` | Verbatim in CLAUDE.md L1. |
| 2 | `lexicon precision term mark` | `found, same meaning` | Verbatim in CLAUDE.md L2. |
| 3 | `root file rules and pointers only` | `found, same meaning` | Verbatim in CLAUDE.md L3. |
| 4 | `root file contents full text` | `found, same meaning` | Verbatim in CLAUDE.md L3. |
| 5 | `read these first heading` | `found, same meaning` | Verbatim in CLAUDE.md L5. |
| 6 | `read purpose doc first` | `found, same meaning` | Verbatim in CLAUDE.md L7. |
| 7 | `read charter rulebook first` | `found, same meaning` | Verbatim in CLAUDE.md L8. |
| 8 | `read own window file` | `found, same meaning` | Verbatim in CLAUDE.md L9. |
| 9 | `conductor reads conductor doc` | `found, same meaning` | Verbatim in CLAUDE.md L9. |
| 10 | `read game state workflow` | `found, same meaning` | Verbatim in CLAUDE.md L10. |
| 11 | `read agent policy model ladder` | `found, same meaning` | Verbatim in CLAUDE.md L11. |
| 12 | `never restate model ladder` | `found, same meaning` | Verbatim in CLAUDE.md L11. |
| 13 | `read guiding principles before design` | `found, same meaning` | Verbatim in CLAUDE.md L12. |
| 14 | `where full text lives heading` | `found, same meaning` | Verbatim in CLAUDE.md L14. |
| 15 | `full text table header` | `found, same meaning` | Verbatim in CLAUDE.md L16. |
| 16 | `biome rulings full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L18. |
| 17 | `delegation policy full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L19. |
| 18 | `standing rulings full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L20. |
| 19 | `history doc full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L21. |
| 20 | `instrument traps full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L22. |
| 21 | `tool traps full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L23. |
| 22 | `creature flight full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L24. |
| 23 | `engine facts full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L25. |
| 24 | `always section heading` | `found, same meaning` | Verbatim in CLAUDE.md L27. |
| 25 | `always section scope note` | `found, same meaning` | Verbatim in CLAUDE.md L29. |
| 26 | `every expansion assumed heading` | `found, same meaning` | Verbatim in CLAUDE.md L31. |
| 27 | `assume all five expansions present` | `found, same meaning` | Verbatim in CLAUDE.md L33. |
| 28 | `every expansion assumed full text` | `found, same meaning` | Verbatim in CLAUDE.md L33. |
| 29 | `builds in maturation pipeline heading` | `found, same meaning` | Verbatim in CLAUDE.md L35. |
| 30 | `run builds in maturation pipeline` | `found, same meaning` | Verbatim in CLAUDE.md L37. |
| 31 | `run helpers via detached helper` | `found, same meaning` | Verbatim in CLAUDE.md L37. |
| 32 | `route ops alarms via operations` | `found, same meaning` | Verbatim in CLAUDE.md L37. |
| 33 | `older pipelines are retired` | `found, same meaning` | Verbatim in CLAUDE.md L37. |
| 34 | `send design work to designer` | `found, meaning changed` | **Location:** CLAUDE.md L38; Agent_Policy.md L15-L20; CONTRADICTS standing_rulings.md L885. **OLD:** "Send design work to the Designerᴸ (`src/RimMandrake/rimflow/roles/designer.md`)." **NEW:** CLAUDE.md L38: "Send the formal design pass of commissioned work, a concept that the pipeline will build, to the Designerᴸ (`src/RimMandrake/rimflow/roles/designer.md`). Send other design work by `infrastructure/agents/Agent_Policy.md`." \| standing_rulings.md L885 (pointed to by CLAUDE.md L39): "Route design to the Designer (`src/RimMandrake/rimflow/roles/designer.md`)" **Note:** Narrows Designerᴸ from all design work to only the formal design pass of commissioned work, routing other design work via `Agent_Policy.md`. Cross-file contradiction: `standing_rulings.md` L885 still unconditionally routes design to the Designer. |
| 35 | `retired pipelines full text` | `found, same meaning` | Verbatim in CLAUDE.md L39. |
| 36 | `facts you cannot guess heading` | `found, same meaning` | Verbatim in CLAUDE.md L41. |
| 37 | `read live facts before acting` | `found, same meaning` | Verbatim in CLAUDE.md L43. |
| 38 | `facts you cannot guess full text` | `found, same meaning` | Verbatim in CLAUDE.md L43. |
| 39 | `queue items named heading` | `found, same meaning` | Verbatim in CLAUDE.md L45. |
| 40 | `name new queue items format` | `found, same meaning` | Verbatim in CLAUDE.md L47. |
| 41 | `keep legacy queue ids valid` | `found, same meaning` | Verbatim in CLAUDE.md L47. |
| 42 | `queue item naming full text` | `found, same meaning` | Verbatim in CLAUDE.md L47. |
| 43 | `known work done directly heading` | `found, same meaning` | Verbatim in CLAUDE.md L49. |
| 44 | `do known work directly` | `found, same meaning` | Verbatim in CLAUDE.md L51. |
| 45 | `file tickets for findout only` | `found, same meaning` | Verbatim in CLAUDE.md L51. Cross-file tension: `CLAUDE.md` L51 & `CHARTER.md` L24 say 'file tickets only for find-out work', while `standing_rulings.md` L657-L659 & L367 instruct pipeline agents/Conductor helpers to file a ticket with an acceptance test for a known pipeline defect ('clear cause and a known fix') and fix it in the same run. |
| 46 | `fresh read for direct code` | `found, same meaning` | Verbatim in CLAUDE.md L52. |
| 47 | `noncode known jobs skip read` | `found, same meaning` | Verbatim in CLAUDE.md L52. |
| 48 | `known work full text` | `found, same meaning` | Verbatim in CLAUDE.md L53. |
| 49 | `mods keep own state heading` | `found, same meaning` | Verbatim in CLAUDE.md L55. |
| 50 | `keep mod open work in folder` | `found, same meaning` | Verbatim in CLAUDE.md L57. |
| 51 | `keep other owed work in ledger` | `found, same meaning` | Verbatim in CLAUDE.md L57. |
| 52 | `keep undesigned ideas in concepts` | `found, same meaning` | Verbatim in CLAUDE.md L57. |
| 53 | `mod state location full text` | `found, same meaning` | Verbatim in CLAUDE.md L57. |
| 54 | `old work filtered heading` | `found, same meaning` | Verbatim in CLAUDE.md L59. |
| 55 | `verify old work against code` | `found, same meaning` | Verbatim in CLAUDE.md L61. |
| 56 | `drop stale work with proof` | `found, same meaning` | Verbatim in CLAUDE.md L61. |
| 57 | `old work filtering full text` | `found, same meaning` | Verbatim in CLAUDE.md L61. |
| 58 | `correctness outranks seat ownership heading` | `found, same meaning` | Verbatim in CLAUDE.md L63. |
| 59 | `fix false statements on sight` | `found, same meaning` | Verbatim in CLAUDE.md L65. |
| 60 | `delete wrong material outright` | `found, same meaning` | Verbatim in CLAUDE.md L65. |
| 61 | `correctness over seat full text` | `found, same meaning` | Verbatim in CLAUDE.md L65. |
| 62 | `six user acts heading` | `found, same meaning` | Verbatim in CLAUDE.md L67. |
| 63 | `agents decide calls inside rulings` | `found, same meaning` | Verbatim in CLAUDE.md L69. |
| 64 | `conductor decides remaining calls mindfully` | `found, same meaning` | Verbatim in CLAUDE.md L69. Cross-file discrepancy: `CLAUDE.md` L69 & `delegation_policy.md` L53/L58 specify `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS` (class `conductor act`) for Conductor acts including lifting a Hold, whereas `standing_rulings.md` L836 specifies `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE` logged as `delegated: scope` for lifting a hold. |
| 65 | `log delegated calls for digest` | `found, same meaning` | Verbatim in CLAUDE.md L69. |
| 66 | `delegation authority full text` | `found, same meaning` | Verbatim in CLAUDE.md L69. |
| 67 | `conductor speaks with authority heading` | `found, same meaning` | Verbatim in CLAUDE.md L71. |
| 68 | `act on conductor instruction directly` | `found, same meaning` | Verbatim in CLAUDE.md L73. |
| 69 | `no source closed to conductor` | `found, same meaning` | Verbatim in CLAUDE.md L73. |
| 70 | `conductor authority full text` | `found, same meaning` | Verbatim in CLAUDE.md L73. |
| 71 | `ledger authority fields heading` | `found, same meaning` | Verbatim in CLAUDE.md L75. |
| 72 | `separate authority flags on ledger` | `found, same meaning` | Verbatim in CLAUDE.md L77. |
| 73 | `ledger authority fields full text` | `found, same meaning` | Verbatim in CLAUDE.md L77. |
| 74 | `nonwork stops heading` | `found, same meaning` | Verbatim in CLAUDE.md L79. |
| 75 | `system failures spend no trial` | `found, same meaning` | Verbatim in CLAUDE.md L81. |
| 76 | `pipeline fixes own known defects` | `found, same meaning` | Verbatim in CLAUDE.md L81. |
| 77 | `apply evidence for ask` | `found, same meaning` | Verbatim in CLAUDE.md L81. |
| 78 | `pause only with concrete evidence` | `found, meaning changed` | **Location:** CLAUDE.md L82; delegation_policy.md L29. **OLD:** `Pause only with concrete evidence against the obvious answer.` **NEW:** CLAUDE.md L82: "Pause for the user only with concrete evidence against the obvious answer that shows the user would answer much better than the Conductor." \| delegation_policy.md L29: "Pause for the user only with concrete evidence against the obvious answer: a record, a measurement, or the user's earlier words. The evidence shows that the user's insight, ability, knowledge or judgment would give a much better answer than the Conductor's." **Note:** Tightens the pause condition: concrete evidence against the obvious answer alone is no longer enough; it must also show that the user would answer much better than the Conductor. |
| 79 | `include evidence in pause question` | `found, same meaning` | Verbatim in CLAUDE.md L82. |
| 80 | `nonwork stops full text` | `found, same meaning` | Verbatim in CLAUDE.md L83. |
| 81 | `fault of form heading` | `found, same meaning` | Verbatim in CLAUDE.md L85. |
| 82 | `repair faults of form immediately` | `found, same meaning` | Verbatim in CLAUDE.md L87. |
| 83 | `never refuse acts missing provenance` | `found, same meaning` | Verbatim in CLAUDE.md L87. |
| 84 | `only calibrated brief refusal counts` | `found, same meaning` | Verbatim in CLAUDE.md L87. |
| 85 | `fault of form full text` | `found, same meaning` | Verbatim in CLAUDE.md L87. |
| 86 | `no limit without danger heading` | `found, same meaning` | Verbatim in CLAUDE.md L89. |
| 87 | `guards state danger and evidence` | `found, same meaning` | Verbatim in CLAUDE.md L91. |
| 88 | `remove unjustified limits` | `found, same meaning` | Verbatim in CLAUDE.md L91. |
| 89 | `challenge older limits` | `found, same meaning` | Verbatim in CLAUDE.md L91. |
| 90 | `limits and guards full text` | `found, same meaning` | Verbatim in CLAUDE.md L91. |
| 91 | `no launched agent spend heading` | `found, same meaning` | Verbatim in CLAUDE.md L93. |
| 92 | `hide spend from launched agents` | `found, same meaning` | Verbatim in CLAUDE.md L95. |
| 93 | `ban max budget flag` | `found, same meaning` | Verbatim in CLAUDE.md L95. |
| 94 | `spend watchdog enforces caps outside` | `found, same meaning` | Verbatim in CLAUDE.md L95. |
| 95 | `account end orders sole exception` | `found, same meaning` | Verbatim in CLAUDE.md L95. |
| 96 | `hide spend full text` | `found, same meaning` | Verbatim in CLAUDE.md L95. |
| 97 | `weighted token spend heading` | `found, same meaning` | Verbatim in CLAUDE.md L97. |
| 98 | `report spend in weighted tokens` | `found, same meaning` | Verbatim in CLAUDE.md L99. |
| 99 | `save staged looks when away` | `found, same meaning` | Verbatim in CLAUDE.md L99. |
| 100 | `weighted spend full text` | `found, same meaning` | Verbatim in CLAUDE.md L99. |
| 101 | `account capacity budget heading` | `found, same meaning` | Verbatim in CLAUDE.md L101. |
| 102 | `obey single account plan` | `found, same meaning` | Verbatim in CLAUDE.md L103. |
| 103 | `account budget full text` | `found, same meaning` | Verbatim in CLAUDE.md L103. |
| 104 | `any provider pipeline job heading` | `found, same meaning` | Verbatim in CLAUDE.md L105. |
| 105 | `build provider agnostic pipeline components` | `found, same meaning` | Verbatim in CLAUDE.md L107. |
| 106 | `record provider reservations where enforced` | `found, same meaning` | Verbatim in CLAUDE.md L107. |
| 107 | `provider agnostic full text` | `found, same meaning` | Verbatim in CLAUDE.md L107. |
| 108 | `standalone component record heading` | `found, same meaning` | Verbatim in CLAUDE.md L109. |
| 109 | `write standalone component records` | `found, same meaning` | Verbatim in CLAUDE.md L111. |
| 110 | `standalone record full text` | `found, same meaning` | Verbatim in CLAUDE.md L111. |
| 111 | `one codex door heading` | `found, same meaning` | Verbatim in CLAUDE.md L113. |
| 112 | `route codex through dispatch` | `found, same meaning` | Verbatim in CLAUDE.md L115. |
| 113 | `obey codex leave line` | `found, same meaning` | Verbatim in CLAUDE.md L115. |
| 114 | `codex door full text` | `found, same meaning` | Verbatim in CLAUDE.md L115. |
| 115 | `todoist for lists only heading` | `found, same meaning` | Verbatim in CLAUDE.md L117. |
| 116 | `never post alarms to todoist` | `found, same meaning` | Verbatim in CLAUDE.md L119. |
| 117 | `send critical alerts via pushover` | `found, same meaning` | Verbatim in CLAUDE.md L119. |
| 118 | `todoist alarms full text` | `found, same meaning` | Verbatim in CLAUDE.md L119. |
| 119 | `nothing reaches user unread heading` | `found, same meaning` | Verbatim in CLAUDE.md L121. |
| 120 | `fresh opus reviews user outputs` | `found, same meaning` | Verbatim in CLAUDE.md L123. Cross-file discrepancy: `CLAUDE.md` L123 requires 'a fresh Opus judge', whereas pointed-to `standing_rulings.md` L234 allows 'either directly or via a naive judge (a fresh-context Opus that did not make the item...)'. |
| 121 | `use gpt consult for big sheets` | `found, same meaning` | Verbatim in CLAUDE.md L124. |
| 122 | `nothing unread full text` | `found, same meaning` | Verbatim in CLAUDE.md L125. |
| 123 | `operational item running heading` | `found, same meaning` | Verbatim in CLAUDE.md L127. |
| 124 | `close ops items with live promise` | `found, same meaning` | Verbatim in CLAUDE.md L129. |
| 125 | `deadman rechecks live promises` | `found, same meaning` | Verbatim in CLAUDE.md L129. |
| 126 | `operational item live full text` | `found, same meaning` | Verbatim in CLAUDE.md L129. |
| 127 | `git section heading` | `found, same meaning` | Verbatim in CLAUDE.md L131. |
| 128 | `work in seat or helper clone` | `found, same meaning` | Verbatim in CLAUDE.md L133. |
| 129 | `never edit mirror or worktrees` | `found, same meaning` | Verbatim in CLAUDE.md L133. |
| 130 | `land with publish separate call` | `found, same meaning` | Verbatim in CLAUDE.md L133. |
| 131 | `commit mod binaries with srchash` | `found, same meaning` | Verbatim in CLAUDE.md L133. |
| 132 | `git rules full text` | `found, same meaning` | Verbatim in CLAUDE.md L133. |
| 133 | `what is where heading` | `found, same meaning` | Verbatim in CLAUDE.md L135. |
| 134 | `src directory layout entry` | `found, same meaning` | Verbatim in CLAUDE.md L138. |
| 135 | `design directory layout entry` | `found, same meaning` | Verbatim in CLAUDE.md L139. |
| 136 | `skills directory layout entry` | `found, same meaning` | Verbatim in CLAUDE.md L140. |
| 137 | `state directory layout entry` | `found, same meaning` | Verbatim in CLAUDE.md L141. |
| 138 | `live items directory entry` | `found, same meaning` | Verbatim in CLAUDE.md L142. |
| 139 | `closed items directory entry` | `found, same meaning` | Verbatim in CLAUDE.md L143. |
| 140 | `handoffs directory layout entry` | `found, same meaning` | Verbatim in CLAUDE.md L144. |
| 141 | `transient directory layout entry` | `found, same meaning` | Verbatim in CLAUDE.md L145. |
| 142 | `transient subsection heading` | `found, same meaning` | Verbatim in CLAUDE.md L148. |
| 143 | `put once read output in transient` | `found, same meaning` | Verbatim in CLAUDE.md L150. |
| 144 | `commit later read output outside transient` | `found, same meaning` | Verbatim in CLAUDE.md L150. |
| 145 | `transient file lifetime` | `found, same meaning` | Verbatim in CLAUDE.md L151. |
| 146 | `never keep only copy in transient` | `found, same meaning` | Verbatim in CLAUDE.md L151. |
| 147 | `never cite transient in committed doc` | `found, same meaning` | Verbatim in CLAUDE.md L151. |
| 148 | `transient untracked except decisions` | `found, same meaning` | Verbatim in CLAUDE.md L152. |
| 149 | `pin transient files with tool` | `found, same meaning` | Verbatim in CLAUDE.md L152. |
| 150 | `art subsection heading` | `found, same meaning` | Verbatim in CLAUDE.md L154. |
| 151 | `judge art against canon references` | `found, same meaning` | Verbatim in CLAUDE.md L156. |
| 152 | `install art only via tool` | `found, same meaning` | Verbatim in CLAUDE.md L156. |
| 153 | `check artpipe state before queuing` | `found, same meaning` | Verbatim in CLAUDE.md L156. |
| 154 | `show canon beside creature review` | `found, same meaning` | Verbatim in CLAUDE.md L156. |
| 155 | `art rules full text` | `found, same meaning` | Verbatim in CLAUDE.md L156. |
| 156 | `visual options savegame heading` | `found, same meaning` | Verbatim in CLAUDE.md L158. |
| 157 | `ship visual options on savegame` | `found, same meaning` | Verbatim in CLAUDE.md L160. |
| 158 | `visual options savegame full text` | `found, same meaning` | Verbatim in CLAUDE.md L160. |
| 159 | `tools subsection heading` | `found, same meaning` | Verbatim in CLAUDE.md L162. |
| 160 | `deploy custom mods tool` | `found, same meaning` | Verbatim in CLAUDE.md L165. |
| 161 | `winbuild tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L166. |
| 162 | `mirror sync tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L167. |
| 163 | `gpt consult tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L168. |
| 164 | `pipe command tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L169. |
| 165 | `scene helper tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L170. |
| 166 | `refresh tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L171-L172. |
| 167 | `measure artifact tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L173-L174. |
| 168 | `validate patch tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L175. |
| 169 | `show in explorer tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L176. |
| 170 | `open front tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L177-L178. |
| 171 | `game said tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L179. |
| 172 | `game idle reboot authorization` | `found, same meaning` | Verbatim in CLAUDE.md L180. |
| 173 | `game idle bridge release` | `found, same meaning` | Verbatim in CLAUDE.md L180-L181. |
| 174 | `bridge override tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L182. |
| 175 | `game lock query tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L183. |
| 176 | `rimflow ledger tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L184. |
| 177 | `rimflow test pilot trigger` | `found, same meaning` | Verbatim in CLAUDE.md L185. |
| 178 | `run selftests before commit` | `found, same meaning` | Verbatim in CLAUDE.md L186. |
| 179 | `nightly checks finished mods only` | `found, same meaning` | Verbatim in CLAUDE.md L187. |
| 180 | `pipeline tests run at publish` | `found, same meaning` | Verbatim in CLAUDE.md L188. |
| 181 | `system screenshot tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L189. |
| 182 | `system click tool entry` | `found, same meaning` | Verbatim in CLAUDE.md L190-L191. |
| 183 | `reach computer yourself heading` | `found, same meaning` | Verbatim in CLAUDE.md L194. |
| 184 | `reach other machine over tailscale` | `found, same meaning` | Verbatim in CLAUDE.md L196. |
| 185 | `skills subsection heading` | `found, same meaning` | Verbatim in CLAUDE.md L198. |
| 186 | `read skill roster readme` | `found, same meaning` | Verbatim in CLAUDE.md L200. |
| 187 | `file lessons with lessons tool` | `found, same meaning` | Verbatim in CLAUDE.md L200. |
| 188 | `edit skills only fresh curation` | `found, same meaning` | Verbatim in CLAUDE.md L200. |
| 189 | `design content section heading` | `found, same meaning` | Verbatim in CLAUDE.md L202. |
| 190 | `no worldgen feature heading` | `found, same meaning` | Verbatim in CLAUDE.md L204. |
| 191 | `never build programmatic worldgen` | `found, same meaning` | Verbatim in CLAUDE.md L206. |
| 192 | `ship frozen hand authored savegame` | `found, same meaning` | Verbatim in CLAUDE.md L206. |
| 193 | `no worldgen full text` | `found, same meaning` | Verbatim in CLAUDE.md L206. |
| 194 | `zero tile biome heading` | `found, same meaning` | Verbatim in CLAUDE.md L208. |
| 195 | `zero biome tiles expected` | `found, same meaning` | Verbatim in CLAUDE.md L210. |
| 196 | `worldmap tiles csv is export` | `found, same meaning` | Verbatim in CLAUDE.md L210. |
| 197 | `zero tile biome full text` | `found, same meaning` | Verbatim in CLAUDE.md L210. |
| 198 | `biome mods on hold heading` | `found, same meaning` | Verbatim in CLAUDE.md L212. |
| 199 | `check held mods control store` | `found, same meaning` | Verbatim in CLAUDE.md L214. |
| 200 | `only user or conductor lifts hold` | `found, same meaning` | Verbatim in CLAUDE.md L214. |
| 201 | `design and art may run held` | `found, same meaning` | Verbatim in CLAUDE.md L214. |
| 202 | `owner hold full text` | `found, same meaning` | Verbatim in CLAUDE.md L214. |
| 203 | `no faction work heading` | `found, same meaning` | Verbatim in CLAUDE.md L216. |
| 204 | `starting faction work stays user` | `found, same meaning` | Verbatim in CLAUDE.md L218. |
| 205 | `pyrelands mechanics held no design` | `found, same meaning` | Verbatim in CLAUDE.md L218. |
| 206 | `park faction tickets blocked owner` | `found, same meaning` | Verbatim in CLAUDE.md L218. |
| 207 | `faction hold full text` | `found, same meaning` | Verbatim in CLAUDE.md L218. |
| 208 | `biomes rosters seas heading` | `found, same meaning` | Verbatim in CLAUDE.md L220. |
| 209 | `follow biome rulings before editing` | `found, same meaning` | Verbatim in CLAUDE.md L222. |
| 210 | `twin rosters source path` | `found, same meaning` | Verbatim in CLAUDE.md L222. |
| 211 | `biome rulings full text` | `found, same meaning` | Verbatim in CLAUDE.md L222. |
| 212 | `star wars style naming heading` | `found, same meaning` | Verbatim in CLAUDE.md L224. |
| 213 | `place names by ownership tier` | `found, same meaning` | Verbatim in CLAUDE.md L226. |
| 214 | `check tier need before subquestions` | `found, same meaning` | Verbatim in CLAUDE.md L226. |
| 215 | `star wars naming full text` | `found, same meaning` | Verbatim in CLAUDE.md L226. |
| 216 | `ingame llm access heading` | `found, same meaning` | Verbatim in CLAUDE.md L228. |
| 217 | `shell out to claude cli` | `found, same meaning` | Verbatim in CLAUDE.md L230. |
| 218 | `ingame llm full text` | `found, same meaning` | Verbatim in CLAUDE.md L230. |
| 219 | `pit superdeep cell heading` | `found, same meaning` | Verbatim in CLAUDE.md L232. |
| 220 | `read pit collapse doc first` | `found, same meaning` | Verbatim in CLAUDE.md L234. |
| 221 | `pit superdeep full text` | `found, same meaning` | Verbatim in CLAUDE.md L234. |
| 222 | `direct sun geometry heading` | `found, same meaning` | Verbatim in CLAUDE.md L236. |
| 223 | `compute sun heat from geometry` | `found, same meaning` | Verbatim in CLAUDE.md L238. |
| 224 | `treat hot water as physics` | `found, same meaning` | Verbatim in CLAUDE.md L238. |
| 225 | `direct sun full text` | `found, same meaning` | Verbatim in CLAUDE.md L238. |
| 226 | `shipping names tiers heading` | `found, same meaning` | Verbatim in CLAUDE.md L240. |
| 227 | `follow three shipping tiers` | `found, same meaning` | Verbatim in CLAUDE.md L242. |
| 228 | `shipping names full text` | `found, same meaning` | Verbatim in CLAUDE.md L242. |
| 229 | `cross mod contract heading` | `found, same meaning` | Verbatim in CLAUDE.md L244. |
| 230 | `acting mod owns contract census` | `found, same meaning` | Verbatim in CLAUDE.md L246. |
| 231 | `item mod declares against contract` | `found, same meaning` | Verbatim in CLAUDE.md L246. |
| 232 | `neither mod names other defs` | `found, same meaning` | Verbatim in CLAUDE.md L246. |
| 233 | `cross mod contract full text` | `found, same meaning` | Verbatim in CLAUDE.md L246. |
| 234 | `mechanic physical conditions heading` | `found, same meaning` | Verbatim in CLAUDE.md L248. |
| 235 | `build mechanics by physical conditions` | `found, same meaning` | Verbatim in CLAUDE.md L250. |
| 236 | `test mechanic on home biome` | `found, same meaning` | Verbatim in CLAUDE.md L250. |
| 237 | `remove meaningless visible effects` | `found, same meaning` | Verbatim in CLAUDE.md L250. |
| 238 | `physical conditions full text` | `found, same meaning` | Verbatim in CLAUDE.md L250. |
| 239 | `mod settings heading` | `found, same meaning` | Verbatim in CLAUDE.md L252. |
| 240 | `ship real mod settings screen` | `found, same meaning` | Verbatim in CLAUDE.md L254. |
| 241 | `mod settings full text` | `found, same meaning` | Verbatim in CLAUDE.md L254. |
| 242 | `fiction flight heading` | `found, same meaning` | Verbatim in CLAUDE.md L256. |
| 243 | `give touched flyers real flight` | `found, same meaning` | Verbatim in CLAUDE.md L258. |
| 244 | `live flight tests stay human` | `found, same meaning` | Verbatim in CLAUDE.md L258. |
| 245 | `creature flight full text` | `found, same meaning` | Verbatim in CLAUDE.md L258. |
| 246 | `draw order heading` | `found, same meaning` | Verbatim in CLAUDE.md L260. |
| 247 | `southern large objects draw front` | `found, same meaning` | Verbatim in CLAUDE.md L262. |
| 248 | `draw order full text` | `found, same meaning` | Verbatim in CLAUDE.md L262. |
| 249 | `playable version reuse heading` | `found, same meaning` | Verbatim in CLAUDE.md L264. |
| 250 | `work toward version promise` | `found, same meaning` | Verbatim in CLAUDE.md L266. |
| 251 | `build on existing mechanisms first` | `found, same meaning` | Verbatim in CLAUDE.md L266. |
| 252 | `playable version full text` | `found, same meaning` | Verbatim in CLAUDE.md L266. |
| 253 | `live game bridge section heading` | `found, same meaning` | Verbatim in CLAUDE.md L268. |
| 254 | `how we debug heading` | `found, same meaning` | Verbatim in CLAUDE.md L270. |
| 255 | `debug script first` | `found, same meaning` | Verbatim in CLAUDE.md L272. |
| 256 | `keep tests python add generic bridge` | `found, same meaning` | Verbatim in CLAUDE.md L272. |
| 257 | `escalate to test pilot` | `found, same meaning` | Verbatim in CLAUDE.md L272. |
| 258 | `how we debug full text` | `found, same meaning` | Verbatim in CLAUDE.md L272. |
| 259 | `sittings keep advanced zoom heading` | `found, same meaning` | Verbatim in CLAUDE.md L274. |
| 260 | `include advanced zoom in sittings` | `found, same meaning` | Verbatim in CLAUDE.md L276. |
| 261 | `advanced zoom sittings full text` | `found, same meaning` | Verbatim in CLAUDE.md L276. |
| 262 | `mod development small lists heading` | `found, same meaning` | Verbatim in CLAUDE.md L278. |
| 263 | `use mod small list before integration` | `found, same meaning` | Verbatim in CLAUDE.md L280. |
| 264 | `small lists full text` | `found, same meaning` | Verbatim in CLAUDE.md L280. |
| 265 | `joint walk heading` | `found, same meaning` | Verbatim in CLAUDE.md L282. |
| 266 | `combine ready mods joint walk` | `found, same meaning` | Verbatim in CLAUDE.md L284. |
| 267 | `joint walk full text` | `found, same meaning` | Verbatim in CLAUDE.md L284. |
| 268 | `several live games heading` | `found, same meaning` | Verbatim in CLAUDE.md L286. |
| 269 | `name live game instances explicitly` | `found, same meaning` | Verbatim in CLAUDE.md L288. |
| 270 | `send work to free game` | `found, same meaning` | Verbatim in CLAUDE.md L288. |
| 271 | `never write waiting for game` | `found, same meaning` | Verbatim in CLAUDE.md L288. |
| 272 | `several live games full text` | `found, same meaning` | Verbatim in CLAUDE.md L288. |
| 273 | `bridge one file heading` | `found, same meaning` | Verbatim in CLAUDE.md L290. |
| 274 | `claim bridge through lock tools` | `found, same meaning` | Verbatim in CLAUDE.md L292. |
| 275 | `bridge lock full text` | `found, same meaning` | Verbatim in CLAUDE.md L292. |
| 276 | `pipeline testing section heading` | `found, same meaning` | Verbatim in CLAUDE.md L294. |
| 277 | `broken pipeline blocks mod heading` | `found, same meaning` | Verbatim in CLAUDE.md L296. |
| 278 | `never advance on broken pipeline` | `found, same meaning` | Verbatim in CLAUDE.md L298. |
| 279 | `broken pipeline full text` | `found, same meaning` | Verbatim in CLAUDE.md L298. |
| 280 | `north star validation heading` | `found, same meaning` | Verbatim in CLAUDE.md L300. |
| 281 | `keep north star prose independent` | `found, same meaning` | Verbatim in CLAUDE.md L302. |
| 282 | `fix false north star immediately` | `found, same meaning` | Verbatim in CLAUDE.md L302. |
| 283 | `measure validation via modcheck floor` | `found, same meaning` | Verbatim in CLAUDE.md L302. |
| 284 | `north star validation full text` | `found, same meaning` | Verbatim in CLAUDE.md L302. |
| 285 | `passing bar experience heading` | `found, same meaning` | Verbatim in CLAUDE.md L304. |
| 286 | `state bars as player experience` | `found, same meaning` | Verbatim in CLAUDE.md L306. |
| 287 | `passing bar full text` | `found, same meaning` | Verbatim in CLAUDE.md L306. |
| 288 | `judge refuses flaws heading` | `found, same meaning` | Verbatim in CLAUDE.md L308. |
| 289 | `judge flaws rather than polish` | `found, same meaning` | Verbatim in CLAUDE.md L310. |
| 290 | `close named hole not number` | `found, same meaning` | Verbatim in CLAUDE.md L310. |
| 291 | `judge refuses flaws full text` | `found, same meaning` | Verbatim in CLAUDE.md L310. |
| 292 | `mod design version heading` | `found, same meaning` | Verbatim in CLAUDE.md L312. |
| 293 | `version mods with semver tags` | `found, same meaning` | Verbatim in CLAUDE.md L314. |
| 294 | `mod design version full text` | `found, same meaning` | Verbatim in CLAUDE.md L314. |
| 295 | `fast add lane heading` | `found, same meaning` | Verbatim in CLAUDE.md L316. |
| 296 | `fast add definition` | `found, same meaning` | CLAUDE.md L318; standing_rulings.md L929. Condenses wording ('for a locked mod... to one tested bar. The bar gets one station...'). |
| 297 | `fast add keeps mod stage` | `found, same meaning` | Verbatim in CLAUDE.md L320. |
| 298 | `fast add skipped stages` | `found, same meaning` | CLAUDE.md L320; standing_rulings.md L929. Drops parenthetical stage numbers ('Stage 1', 'Stages 4 and 5'); same skipped stages. |
| 299 | `conductor opens fast add command` | `found, same meaning` | CLAUDE.md L319; standing_rulings.md L930. `CLAUDE.md` L319 drops 'The Conductor' actor ('Open it with...'); `standing_rulings.md` L930 retains 'the Conductor writes a design file ... and runs ...'. |
| 300 | `fast add open actions` | `found, meaning changed` | **Location:** Removed from CLAUDE.md; standing_rulings.md L930. **OLD:** `The command files the ticket, writes the brief and launches one detached worker.` **NEW:** standing_rulings.md L930: "`open` lands `infrastructure/state/fast_adds/<ID>.json`, files the ticket with outcome check `fast_add.py status <ID>`, and launches one detached worker." **Note:** Removed from `CLAUDE.md`. In `standing_rulings.md` L930, 'writes the brief' is absent and replaced by 'lands `infrastructure/state/fast_adds/<ID>.json`' and 'with outcome check `fast_add.py status <ID>`'. |
| 301 | `fast add dry run behavior` | `found, same meaning` | CLAUDE.md L319; standing_rulings.md L930. Condensed to '(`--dry-run` changes nothing)' in `CLAUDE.md` L319. |
| 302 | `fast add lane refusals` | `found, same meaning` | CLAUDE.md L318 (locked mod); standing_rulings.md L931. Refusals list condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L931 (unlocked, held/`pipe off`, passed version, bar with tuning numbers; omits explicit `VERSION.json` mention). |
| 303 | `passed version idea next list` | `found, same meaning` | standing_rulings.md L931. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L931 ('passed versions (records idea on `version/next_version/README.md`)'). |
| 304 | `small idea definition` | `found, same meaning` | CLAUDE.md L321; standing_rulings.md L929. Minor wording change: 'the check of another bar' -> 'another bar's check'. |
| 305 | `line count never decides smallness` | `found, same meaning` | Verbatim in CLAUDE.md L321. |
| 306 | `worker stops oversized fast add` | `found, same meaning` | Verbatim in CLAUDE.md L321. |
| 307 | `stopped fast add goes designer` | `found, same meaning` | standing_rulings.md L932. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L932 ('puts the idea, with the user's words, on the mod's next-version list for the Designer'). |
| 308 | `fast add offline red first` | `found, same meaning` | standing_rulings.md L933. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L933 ('write red-first offline tests'). |
| 309 | `fast add live scene table` | `found, same meaning` | CLAUDE.md L322 (summary); standing_rulings.md L933. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L933 ('a live scene proven PASS on the build and FAIL on a planted fault ... tag `test_table.json` rows "fast_add": "<ID>"'; slightly condenses 'with a row for each'). |
| 310 | `fast add sealed fresh read` | `found, same meaning` | CLAUDE.md L322; standing_rulings.md L933-L934. Folded into five closing records in `CLAUDE.md` L322 and `standing_rulings.md` L933-L934. |
| 311 | `user walk look decides fast add` | `found, same meaning` | Verbatim in CLAUDE.md L323. |
| 312 | `two writers per mod expected` | `found, same meaning` | standing_rulings.md L933. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L933 ('Concurrent writers do not wait on each other...'). |
| 313 | `fast add worker does not wait` | `found, same meaning` | standing_rulings.md L933. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L933 ('Concurrent writers do not wait on each other'). |
| 314 | `fast add status close conditions` | `found, same meaning` | CLAUDE.md L322; standing_rulings.md L934. Same five closing conditions phrased concisely in `CLAUDE.md` L322 and `standing_rulings.md` L934. |
| 315 | `sealed look verdict replaces read` | `found, same meaning` | CLAUDE.md L322; standing_rulings.md L934. Same meaning in `CLAUDE.md` L322 ('or of a `judge_beside.py` look that covers the fix') and `standing_rulings.md` L934. |
| 316 | `fast add full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L324. |
| 317 | `fast add boundary page pointer` | `found, same meaning` | Verbatim in CLAUDE.md L324. |
| 318 | `one blind round heading` | `found, same meaning` | Verbatim in CLAUDE.md L326. |
| 319 | `pipeline runs one blind round` | `found, same meaning` | CLAUDE.md L328; standing_rulings.md L942. `CLAUDE.md` L328 drops 'The full pipeline' ('Run one blind round...'); fast add (L320) and Tweak (L339) still state their exemptions. |
| 320 | `blind round scopes new bars` | `found, same meaning` | CLAUDE.md L328; standing_rulings.md L942. Minor rewording: 'bars that are new or changed in that version' -> 'the version's new or changed bars'. |
| 321 | `full scope blind round cases` | `found, same meaning` | standing_rulings.md L942. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L942 ('a first version or unreadable prior tag puts every bar in scope'). |
| 322 | `blind judge repairs test first` | `found, same meaning` | CLAUDE.md L385; standing_rulings.md L943. Condensed out of `CLAUDE.md` §blind round; preserved in `standing_rulings.md` L943 and `CLAUDE.md` L385. |
| 323 | `blind round exit condition` | `found, same meaning` | standing_rulings.md L943. Condensed out of `CLAUDE.md`; preserved verbatim in `standing_rulings.md` L943. |
| 324 | `second blind round conductor only` | `found, same meaning` | Verbatim in CLAUDE.md L328. |
| 325 | `returning to stage opens none` | `found, same meaning` | standing_rulings.md L944. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L944 ('A road back into `blind_challenge` after the version's round is finished opens no new round'). |
| 326 | `blind round full text` | `found, same meaning` | Verbatim in CLAUDE.md L328. |
| 327 | `stage report card heading` | `found, same meaning` | Verbatim in CLAUDE.md L330. |
| 328 | `use report cards every version` | `found, same meaning` | CLAUDE.md L332; standing_rulings.md L976-L977. Reworded in `CLAUDE.md` L332 ('Each stage of the full pipeline is a report card...') and `standing_rulings.md` L976-L977 ('Build cards for all versions'). |
| 329 | `report card programmatic exit check` | `found, same meaning` | CLAUDE.md L332; standing_rulings.md L976. Merged into `CLAUDE.md` L332 ('is a report card with an exit check that a program reads'). |
| 330 | `complete card never ends run` | `found, same meaning` | Verbatim in CLAUDE.md L332. |
| 331 | `one builder holds version through` | `found, same meaning` | CLAUDE.md L333; standing_rulings.md L977. Verbatim in `CLAUDE.md` L333 except trailing period became colon introducing the real-stop list. |
| 332 | `real stop definition` | `found, same meaning` | CLAUDE.md L333; standing_rulings.md L977. Inline in `CLAUDE.md` L333 (adds '(the spend limit of one stage)', drops 'in `./acct`'); preserved verbatim in `standing_rulings.md` L977. |
| 333 | `full context saves and continues` | `found, same meaning` | standing_rulings.md L977. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L977 ('saving state to continue in a fresh session if context fills'). |
| 334 | `later stage and walked bars pointer` | `not found` | **Location:** Not found in CLAUDE.md or in standing_rulings.md §A stage is a report card. **OLD:** "For a thing only a later stage can decide, and keeping untouched walked bars out of another look, see `design/RimMandrake/standing_rulings.md` §The Conductor advances past gates on evidence and §A stage is a report card." **NEW:** (absent — deleted from CLAUDE.md L330-L335; standing_rulings.md L974-L986 holds the walked-bars rule at L981 but contains no pointer to §The Conductor advances past gates on evidence at L997-L1003, which still claims `Root line: CLAUDE.md §A stage is a report card; a run does not end for a stage.`) **Note:** Lost pointer: `§The Conductor advances past gates on evidence` (and `CLAUDE.md` signposting of later-stage decisions and untouched walked bars) was deleted completely, leaving `standing_rulings.md` L997-L1003 orphaned from `CLAUDE.md`. |
| 335 | `start judge separate context beside` | `found, same meaning` | CLAUDE.md L334; standing_rulings.md L978. Minor rewording: 'Start a judgeᴸ' -> 'Start each judgeᴸ'. |
| 336 | `refusing judge fixes fault first` | `found, same meaning` | CLAUDE.md L385; standing_rulings.md L186, L978. Condensed out of `CLAUDE.md` §report cards; mandatory in `CLAUDE.md` L385 & `standing_rulings.md` L186 (note: `standing_rulings.md` L978 & L953 use permissive 'may ... fix test-first'). |
| 337 | `fresh judge validates repair` | `found, same meaning` | CLAUDE.md L385; standing_rulings.md L978. Condensed out of `CLAUDE.md` §report cards; preserved in `standing_rulings.md` L978 and `CLAUDE.md` L385. |
| 338 | `mod line items judge loop` | `found, same meaning` | standing_rulings.md L408, L954, L978. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L408, L954, L978. |
| 339 | `pipeline and coverage single check` | `found, same meaning` | standing_rulings.md L409, L954. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L409 and L954. |
| 340 | `new judge may fork prepared` | `found, same meaning` | standing_rulings.md L954, L978. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L978 ('built cheaply as a fork of a prepared judge session'). |
| 341 | `prepared judge session definition` | `found, same meaning` | standing_rulings.md L978. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L978 ('a prepared judge session holding brief, bars, and rules only ... no pre-verdict reasoning shared'). |
| 342 | `blind review independence unchanged` | `found, same meaning` | CLAUDE.md L334. Verbatim except lowercase 'b' after semicolon. |
| 343 | `report cards design pointer` | `found, same meaning` | Verbatim in CLAUDE.md L335. |
| 344 | `report cards full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L335. |
| 345 | `small change tweak heading` | `found, same meaning` | Verbatim in CLAUDE.md L337. |
| 346 | `land tweak with command` | `found, same meaning` | CLAUDE.md L339; standing_rulings.md L990. Folded with zero-bar definition in `CLAUDE.md` L339; exact command preserved. |
| 347 | `tweak runs offline no blind` | `found, same meaning` | CLAUDE.md L339; standing_rulings.md L990. Reworded in `CLAUDE.md` L339 ('runs only the offline checks that its changed inputs need and lands with no blind read, code included'). |
| 348 | `tweak marks csharp unread` | `found, same meaning` | standing_rulings.md L200, L990. Condensed out of `CLAUDE.md`; preserved verbatim in `standing_rulings.md` L990 and L200. |
| 349 | `tweak checks only needed inputs` | `found, same meaning` | CLAUDE.md L339 (summary); standing_rulings.md L991. Summarized in `CLAUDE.md` L339; preserved verbatim in `standing_rulings.md` L991. |
| 350 | `tweak landing lock behavior` | `found, same meaning` | standing_rulings.md L991. Condensed out of `CLAUDE.md`; preserved verbatim in `standing_rulings.md` L991. |
| 351 | `use publish for pipeline files` | `found, same meaning` | CLAUDE.md L339; standing_rulings.md L991. Lowercase 'use `./publish` for pipeline files.' in `CLAUDE.md` L339; 'Pipeline files use `./publish`.' in `standing_rulings.md` L991. |
| 352 | `deploy tweak with flag` | `found, same meaning` | CLAUDE.md L339; standing_rulings.md L991. Condensed in `CLAUDE.md` L339 ('`--deploy <Game>` copies the landed mod to that game'); `standing_rulings.md` L991 retains 'plans and applies'. |
| 353 | `tweak preserves mod state` | `found, same meaning` | CLAUDE.md L339; standing_rulings.md L990-L991. `CLAUDE.md` L339 keeps 'adds zero bars'; `standing_rulings.md` L991 keeps 'The Design Version, pass tag, stage, exam and walk stations stand.' |
| 354 | `tweak receipt format` | `found, same meaning` | standing_rulings.md L991. Condensed out of `CLAUDE.md`; preserved verbatim in `standing_rulings.md` L991. |
| 355 | `visual tweaks look optional` | `found, same meaning` | standing_rulings.md L991. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L991. |
| 356 | `route eligible bar to fast add` | `found, same meaning` | standing_rulings.md L992. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L992. |
| 357 | `route risky changes to full pipeline` | `found, same meaning` | standing_rulings.md L992. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L992. |
| 358 | `tweak full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L340. |
| 359 | `tweak command boundary pointer` | `found, same meaning` | Verbatim in CLAUDE.md L340. |
| 360 | `early look heading` | `found, same meaning` | Verbatim in CLAUDE.md L342. |
| 361 | `mark visual version early look` | `found, same meaning` | Verbatim in CLAUDE.md L344. |
| 362 | `early look faults batch fix` | `found, same meaning` | Verbatim in CLAUDE.md L344. |
| 363 | `early look full text` | `found, same meaning` | Verbatim in CLAUDE.md L344. |
| 364 | `test built with item heading` | `found, same meaning` | Verbatim in CLAUDE.md L346. |
| 365 | `builder writes offline and readings` | `found, same meaning` | CLAUDE.md L348; standing_rulings.md L459. `CLAUDE.md` L348 condenses 'for the live plan's matrix' to 'for the live plan'; `standing_rulings.md` L459 keeps 'for the live plan's matrix'. |
| 366 | `dense live plan holds scenarios` | `found, same meaning` | standing_rulings.md L459. Condensed out of `CLAUDE.md`; preserved verbatim in `standing_rulings.md` L459. |
| 367 | `four ordered version steps` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L464. Merged into `CLAUDE.md` L349 ('Take a mod version through four steps, each only after the step before it is complete'). |
| 368 | `finish prior step before starting` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L464. Merged into `CLAUDE.md` L349 ('each only after the step before it is complete'). |
| 369 | `step build code defs settings` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L465. Summarized as 'the build' in `CLAUDE.md` L349; full detail in `standing_rulings.md` L465. |
| 370 | `step offline tests all green` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L466. Summarized as 'the offline tests, all green' in `CLAUDE.md` L349; `standing_rulings.md` L466 adds 'and the Blind challenge card is complete'. |
| 371 | `step live plan page landed` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L467. Condensed into `CLAUDE.md` L349 ('the live plan (`design/concepts/<Mod>/version/live_plan.md`, `live_plan.py draft\|check <Mod>`), landed'). |
| 372 | `step live pass runs scenarios` | `found, same meaning` | CLAUDE.md L349, L365; standing_rulings.md L468. Split between `CLAUDE.md` L349 and L365; full wording in `standing_rulings.md` L468. |
| 373 | `beside judge fixes inside pass` | `found, same meaning` | standing_rulings.md L468. Condensed out of `CLAUDE.md` §test built with item; preserved verbatim in `standing_rulings.md` L468. |
| 374 | `live plan required three contents` | `found, same meaning` | standing_rulings.md L467. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L467. |
| 375 | `live plan draft command` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L467. Merged as `live_plan.py draft\|check <Mod>` in `CLAUDE.md` L349; full sentence in `standing_rulings.md` L467. |
| 376 | `live plan check command` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L467. Merged as `live_plan.py draft\|check <Mod>` in `CLAUDE.md` L349; full sentence in `standing_rulings.md` L467. |
| 377 | `make each scenario dense` | `found, same meaning` | standing_rulings.md L469. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L469 ('Make scenarios dense'). |
| 378 | `dense scenario definition` | `found, same meaning` | standing_rulings.md L467, L469. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L467 & L469 ('staging many bars together ... deciding every locked bar'). |
| 379 | `scenarios may overlap` | `found, same meaning` | standing_rulings.md L469. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L469 ('scenarios may overlap'). |
| 380 | `live gate open requirements` | `found, meaning changed` | **Location:** CLAUDE.md L349 (DISAGREES WITH standing_rulings.md L466, L471). **OLD:** "`python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>` reads OPEN only when three things are true: the Offline build card is complete, the Blind challenge card is complete, and the live plan is landed and decides every locked bar." **NEW:** CLAUDE.md L349: "Take a mod version through four steps, each only after the step before it is complete: the build; the offline tests, all green; the live plan (`design/concepts/<Mod>/version/live_plan.md`, `live_plan.py draft\|check <Mod>`), landed; the live pass on `small_list.json`, recorded with `maturation.py live-row` (UNRUN with its command when no game can take it). `report_cards.py live-gate <Mod>` reads OPEN only when the first three steps are complete." \| standing_rulings.md L471: "`report_cards.py live-gate <Mod>` reads `OPEN` only once the Offline build and Blind challenge cards are complete and `live_plan.md` decides every locked bar" (script path only in Checked by: L480 `src/RimMandrake/rimflow/report_cards.py`) **Note:** In `CLAUDE.md` L349, 'the first three steps' omits the Blind challenge card and 'decides every locked bar', weakening the `live-gate` OPEN condition and contradicting both OLD and `standing_rulings.md` L466 & L471. Also drops the runnable command path `python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>` from both `CLAUDE.md` L349 and `standing_rulings.md` L471. |
| 381 | `live row enforces live gate` | `found, same meaning` | standing_rulings.md L471. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L471 ('`maturation.py live-row` refuses early or unlisted checks'). |
| 382 | `tick requires landed live plan` | `found, same meaning` | standing_rulings.md L471. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L471 ('the tick waits on `live_plan_owed` until the plan lands'). |
| 383 | `batch offline repairs after pass` | `found, same meaning` | standing_rulings.md L470. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L470 ('Fixes not made beside the game run offline as one batch in the same run after the pass'). |
| 384 | `deploy small list for live pass` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L476. `CLAUDE.md` L349 says 'the live pass on `small_list.json`'; `standing_rulings.md` L476 gives full path `design/concepts/<Mod>/version/small_list.json`. |
| 385 | `record live run via tool` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L477. In `CLAUDE.md` L349 ('recorded with `maturation.py live-row`') and `standing_rulings.md` L477. |
| 386 | `stage six counts recorded runs` | `found, same meaning` | CLAUDE.md L365; standing_rulings.md L477. Condensed out of `CLAUDE.md` L349; preserved in `standing_rulings.md` L477 ('A run counts toward Stage 6 while its game build and deployed mod hash match'). |
| 387 | `record unrun when no game` | `found, same meaning` | CLAUDE.md L349; standing_rulings.md L478. In `CLAUDE.md` L349 ('UNRUN with its command when no game can take it') and `standing_rulings.md` L478. |
| 388 | `fast add tweak keep own rules` | `found, same meaning` | standing_rulings.md L472. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L472. |
| 389 | `fast add scene joins live plan` | `found, same meaning` | standing_rulings.md L472. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L472. |
| 390 | `test built with item full text` | `found, same meaning` | Verbatim in CLAUDE.md L350. |
| 391 | `fresh judge beside game heading` | `found, same meaning` | Verbatim in CLAUDE.md L352. |
| 392 | `staged run starts fresh judge` | `found, same meaning` | CLAUDE.md L354; standing_rulings.md L951. In `CLAUDE.md` L354 (drops inline gloss ': a run that did not make the work'; preserved via blind-review rules in L334 & `delegation_policy.md` §4). |
| 393 | `do not reload staged game` | `found, same meaning` | CLAUDE.md L354; standing_rulings.md L951. In `CLAUDE.md` L354 ('without a reload') and `standing_rulings.md` L951. |
| 394 | `do not restage scene` | `found, same meaning` | CLAUDE.md L354; standing_rulings.md L951. In `CLAUDE.md` L354 ('or a second staging') and `standing_rulings.md` L951. |
| 395 | `fresh judge gets beside packet` | `found, same meaning` | CLAUDE.md L354; standing_rulings.md L952. Merged into `CLAUDE.md` L354 ('through `judge_beside.py` ... the judge gets the captures, the state reads and the bar'). |
| 396 | `judge beside builds evidence packet` | `found, same meaning` | standing_rulings.md L952. Condensed out of `CLAUDE.md`; preserved verbatim in `standing_rulings.md` L952. |
| 397 | `no builder words enter packet` | `found, same meaning` | standing_rulings.md L952. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L952 ('so no builder words enter'). |
| 398 | `hide builder reasoning from judge` | `found, same meaning` | CLAUDE.md L354; standing_rulings.md L952. `CLAUDE.md` L354 condenses to 'nothing of the builder's reasoning before its decision'; `standing_rulings.md` L952 retains 'never the builder's reasoning, theory, or verdict'. |
| 399 | `refusing beside judge may fix` | `found, same meaning` | standing_rulings.md L953. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L953. |
| 400 | `new fresh judge checks repair` | `found, same meaning` | standing_rulings.md L953. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L953. |
| 401 | `builder keeps game until decided` | `found, same meaning` | Verbatim in CLAUDE.md L354. |
| 402 | `repeat beside judge loop forks` | `found, same meaning` | standing_rulings.md L954. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L954. |
| 403 | `beside judge loop stop conditions` | `found, same meaning` | standing_rulings.md L954. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L954 (all three stop conditions including `stage_ceiling_tokens`). |
| 404 | `beside judge preserves blind boundaries` | `found, same meaning` | standing_rulings.md L955. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L955 ('All blind boundaries remain intact... replaces no stage'). |
| 405 | `beside judge mechanics pointer` | `found, same meaning` | CLAUDE.md L355; standing_rulings.md L956. `CLAUDE.md` L355 condenses label to 'Mechanics:'; `standing_rulings.md` L956 keeps verbatim wording. |
| 406 | `beside judge full text pointer` | `found, same meaning` | Verbatim in CLAUDE.md L355. |
| 407 | `offline simulation question heading` | `found, same meaning` | Verbatim in CLAUDE.md L357. |
| 408 | `answer offline simulation in designs` | `found, same meaning` | Verbatim in CLAUDE.md L359. |
| 409 | `offline simulation full text` | `found, same meaning` | Verbatim in CLAUDE.md L359. |
| 410 | `live test kind heading` | `found, same meaning` | Verbatim in CLAUDE.md L361. |
| 411 | `live scene contract and kind` | `found, same meaning` | Verbatim in CLAUDE.md L363. |
| 412 | `raid tests are paused` | `found, same meaning` | Verbatim in CLAUDE.md L363. |
| 413 | `season play not acceptance` | `found, same meaning` | Verbatim in CLAUDE.md L363. |
| 414 | `mark random result opportunities` | `found, same meaning` | Verbatim in CLAUDE.md L364. |
| 415 | `marked shortfall decides itself` | `found, same meaning` | Verbatim in CLAUDE.md L364. |
| 416 | `unmarked shortfall escalates conductor` | `found, same meaning` | Verbatim in CLAUDE.md L364. |
| 417 | `live test order counting pointer` | `found, same meaning` | Verbatim in CLAUDE.md L365. |
| 418 | `live test kinds full text` | `found, same meaning` | Verbatim in CLAUDE.md L366. |
| 419 | `spare capacity heading` | `found, same meaning` | Verbatim in CLAUDE.md L368. |
| 420 | `spare capacity priority order` | `found, same meaning` | Verbatim in CLAUDE.md L370. |
| 421 | `conditional pass never passes version` | `found, same meaning` | Verbatim in CLAUDE.md L370. |
| 422 | `spare capacity full text` | `found, same meaning` | Verbatim in CLAUDE.md L370. |
| 423 | `broken tests expected heading` | `found, same meaning` | Verbatim in CLAUDE.md L372. |
| 424 | `suspect instrument alongside code` | `found, same meaning` | Verbatim in CLAUDE.md L374. |
| 425 | `attribute failure before rework` | `found, same meaning` | Verbatim in CLAUDE.md L374. |
| 426 | `repair instrument without penalizing item` | `found, same meaning` | Verbatim in CLAUDE.md L374. |
| 427 | `broken tests full text` | `found, same meaning` | Verbatim in CLAUDE.md L374. |
| 428 | `code writing review section heading` | `found, same meaning` | Verbatim in CLAUDE.md L376. |
| 429 | `only touched checks rerun heading` | `found, same meaning` | Verbatim in CLAUDE.md L378. |
| 430 | `rerun only touched checks` | `found, same meaning` | Verbatim in CLAUDE.md L380. |
| 431 | `no wildcard reads explicit full` | `found, same meaning` | Verbatim in CLAUDE.md L380. |
| 432 | `touched checks full text` | `found, same meaning` | Verbatim in CLAUDE.md L380. |
| 433 | `touching code cost heading` | `found, same meaning` | Verbatim in CLAUDE.md L382. |
| 434 | `apply worth the touch test` | `found, same meaning` | Verbatim in CLAUDE.md L384. |
| 435 | `fix what you see same sitting` | `found, same meaning` | Verbatim in CLAUDE.md L384. |
| 436 | `never ticket without evidence` | `found, same meaning` | Verbatim in CLAUDE.md L384. |
| 437 | `blind judge fixes seen fault` | `found, same meaning` | CLAUDE.md L385; standing_rulings.md L186. Merged into `CLAUDE.md` L385 (trailing period became comma). |
| 438 | `new blind judge validates fix` | `found, same meaning` | CLAUDE.md L385; standing_rulings.md L186. Merged into `CLAUDE.md` L385 ('and a new blind judge validates the fix.'). |
| 439 | `fixing judge no longer blind` | `found, same meaning` | standing_rulings.md L186. Condensed out of `CLAUDE.md`; preserved verbatim in `standing_rulings.md` L186. |
| 440 | `mod judge loop repeats forks` | `found, same meaning` | standing_rulings.md L192, L408, L954, L978. Condensed out of `CLAUDE.md`; preserved via `standing_rulings.md` L192 -> L408/L954/L978. |
| 441 | `pipeline fix gets single read` | `found, same meaning` | CLAUDE.md L390; standing_rulings.md L152-L154. Condensed out of `CLAUDE.md` §Touching code; preserved in `CLAUDE.md` L390 and `standing_rulings.md` L152-L154. |
| 442 | `touching code full text` | `found, same meaning` | Verbatim in CLAUDE.md L385. |
| 443 | `clean code promises heading` | `found, same meaning` | Verbatim in CLAUDE.md L387. |
| 444 | `clean code definition` | `found, same meaning` | Verbatim in CLAUDE.md L389. |
| 445 | `write pipeline pages before code` | `found, same meaning` | Verbatim in CLAUDE.md L389. |
| 446 | `keep gemini scanning unread pipeline` | `found, same meaning` | Verbatim in CLAUDE.md L389. |
| 447 | `fresh reader before fix ends` | `found, same meaning` | CLAUDE.md L390; standing_rulings.md L152. Pluralized 'fixed file' -> 'fixed files' and joined with command via colon in `CLAUDE.md` L390. |
| 448 | `run fresh reader longer limit` | `found, same meaning` | CLAUDE.md L390; standing_rulings.md L152. Command and '>10 minutes' limit in `CLAUDE.md` L390; 'waits for the sealed record' in `standing_rulings.md` L152. |
| 449 | `beside verdict skips second read` | `found, same meaning` | standing_rulings.md L152 (and CLAUDE.md L322 for fast add). Condensed out of `CLAUDE.md` §Code is clean; preserved verbatim in `standing_rulings.md` L152. |
| 450 | `clean fresh read ends review` | `found, same meaning` | standing_rulings.md L153. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L153 ('If the reader finds nothing significant, the review ends.'). |
| 451 | `fresh reader fixes significant finding` | `found, same meaning` | CLAUDE.md L390 (condensed); standing_rulings.md L154. `CLAUDE.md` L390 condenses to 'A reader that also fixes...'; `standing_rulings.md` L154 preserves 'If the reader also finds a significant fault, the reader fixes it test-first'. |
| 452 | `fresh reader flags fixed file` | `found, same meaning` | CLAUDE.md L390; standing_rulings.md L154. Merged into `CLAUDE.md` L390 and `standing_rulings.md` L154. |
| 453 | `nobody reviews flagged file again` | `found, same meaning` | CLAUDE.md L390; standing_rulings.md L154. Merged into `CLAUDE.md` L390 ('and nobody reviews a FLAGGED file again') and `standing_rulings.md` L154. |
| 454 | `no third review read` | `found, same meaning` | CLAUDE.md L390; standing_rulings.md L154. Merged into `CLAUDE.md` L390 ('; there is no third read.') and `standing_rulings.md` L154. |
| 455 | `no page status behavior` | `found, meaning changed` | **Location:** CLAUDE.md L391; standing_rulings.md L148, L814. **OLD:** `Code with no page reads NO PAGE, not DIRTY, and gets its page when someone next changes it, or when it is on a mod's next-step path.` **NEW:** CLAUDE.md L391: "Code with no page reads NO PAGE, not DIRTY. Mod code gets its page when someone next changes it, or when the next step of the mod's work runs through it. Pipeline code gets its page when someone next extends it: a new state, input form, read of the outside world, or verb that kills, deletes, locks or launches. A one-line fix owes no page. Do not write pages for untouched code." \| standing_rulings.md L814: "Pipeline machinery owes a page when the machinery is new. Pipeline machinery also owes a page when a change adds a state, an input form, a read of the outside world, or a verb that kills, deletes, locks or launches. A one-line fix owes none. An existing component gets its page when it is next extended, never in a sweep." **Note:** Previously all code with no page owed a page when next changed; now only mod code owes a page on any change/next step, while pipeline code owes a page only when next extended (a new state, input form, read of the outside world, or verb that kills, deletes, locks or launches), and a one-line fix owes no page. |
| 456 | `no pages for untouched code` | `found, same meaning` | Verbatim in CLAUDE.md L391. |
| 457 | `codex gpt may review pipeline` | `found, same meaning` | CLAUDE.md L392; standing_rulings.md L820. `CLAUDE.md` L392 notes `(Codex and GPT reviews use src/RimMandrake/rimflow/roles/code_review.md)`; full authorization in `standing_rulings.md` L820. |
| 458 | `pipeline review uses prompt standard` | `found, same meaning` | CLAUDE.md L392; standing_rulings.md L820. `CLAUDE.md` L392 names `roles/code_review.md` only; `standing_rulings.md` L820 preserves the alternative prompt standard ('or a prompt stating the significance rule, one full read + one fresh fix read with no third read, and the polish.md route'). |
| 459 | `minor finding goes on polish` | `found, same meaning` | standing_rulings.md L157, L820. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L157 and L820. |
| 460 | `minor finding never a ticket` | `found, same meaning` | standing_rulings.md L157, L173. Condensed out of `CLAUDE.md`; preserved in `standing_rulings.md` L157 ('never a ticket') and L173. |
| 461 | `clean code full text` | `found, same meaning` | CLAUDE.md L392. Exact match plus parenthetical `(Codex and GPT reviews use src/RimMandrake/rimflow/roles/code_review.md)`. |
| 462 | `wrapup script heading` | `found, same meaning` | Verbatim in CLAUDE.md L394. |
| 463 | `script required wrapup checks` | `found, same meaning` | Verbatim in CLAUDE.md L396. |
| 464 | `wrapup script full text` | `found, same meaning` | Verbatim in CLAUDE.md L396. |
| 465 | `rule prose change heading` | `found, same meaning` | Verbatim in CLAUDE.md L398. |
| 466 | `drop prose pinning tests` | `found, same meaning` | Verbatim in CLAUDE.md L400. |
| 467 | `rule prose change full text` | `found, same meaning` | Verbatim in CLAUDE.md L400. |
| 468 | `compact instructions heading` | `found, same meaning` | Verbatim in CLAUDE.md L402. |
| 469 | `compaction summary keeps seven items` | `found, same meaning` | Verbatim in CLAUDE.md L404. |
| 470 | `compaction keeps quotes verbatim` | `found, same meaning` | Verbatim in CLAUDE.md L404. |
| 471 | `compaction keeps open next pointers` | `found, same meaning` | Verbatim in CLAUDE.md L405. |
| 472 | `compaction keeps unfiled lessons` | `found, same meaning` | Verbatim in CLAUDE.md L406. |
| 473 | `compaction keeps quoted user rulings` | `found, same meaning` | Verbatim in CLAUDE.md L407. |
| 474 | `compaction keeps bridge and state` | `found, same meaning` | Verbatim in CLAUDE.md L408. |
| 475 | `bridge holds definition` | `found, same meaning` | Verbatim in CLAUDE.md L408. |
| 476 | `compaction keeps running subagents` | `found, same meaning` | Verbatim in CLAUDE.md L409. |
| 477 | `compaction keeps uncommitted paths` | `found, same meaning` | Verbatim in CLAUDE.md L410. |
| 478 | `compaction writes handoff owed` | `found, same meaning` | Verbatim in CLAUDE.md L411. |
| 479 | `take ruling date from disk` | `found, same meaning` | Verbatim in CLAUDE.md L412. |
| 480 | `never take date from summary` | `found, same meaning` | Verbatim in CLAUDE.md L412. |
| 481 | `write owed handoff on resume` | `found, same meaning` | Verbatim in CLAUDE.md L413. |
| 482 | `write owed handoff from transcript` | `found, same meaning` | Verbatim in CLAUDE.md L413. |
