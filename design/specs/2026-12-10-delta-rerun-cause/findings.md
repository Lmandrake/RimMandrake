# Visit reruns after one fix

The extra GimmeSomeSlack reruns came from using the walk-build gate before the walk save existed: an unreadable
walk marked every check RERUN before consulting the source relation. Shared proof commands enlarged the actual work
again, but do not explain the order to run the unrelated one-off checks.

## Scope and method

Item: `RIMMANDRAKE_FIND_WHY_VISITS_RERUN_ALL_CHECKS_AFTER_FIX`. This investigation reads committed visit records and
source history. The investigation touches no game and stops no run. Offline simulation: yes; recorded commits and temporary build
identities decide the rerun list. The cover alternatives below are a read-only study, not an enabled policy.

Reproduce the source reading:

```
python3 src/RimMandrake/rimflow/rerun_relation.py --mod GimmeSomeSlack --old faba43d998~1 --new faba43d998
python3 src/RimMandrake/rimflow/selftest_visit_delta_rerun.py
python3 design/specs/2026-12-10-delta-rerun-cause/test_study.py
python3 design/specs/2026-12-10-delta-rerun-cause/study.py
```

The first command reads 234 checks: 159 touched, 75 untouched, zero unreadable and zero without a row. Its three
undeclared files are changes outside the shipped CordBuilder fix, not three extra production members. The fix also
changed offline selftests and DLL build records; CordBuilder.cs is its one changed shipped source file.

## GimmeSomeSlack 0.4.0, visit 1: why 234 rather than 159

The causal chain is visible in these files and functions:

1. `src/RimMandrake/rimflow/maturation.py`, `ingame_brief_text`, sent an in-sitting fix to
   `build_match.py check --mod GimmeSomeSlack` in both the first-visit instructions and the MOD repair paragraph.
2. `src/RimMandrake/rimflow/build_match.py`, `main`, reads the walk save only from the visit SUMMARY.md Exit block.
   `walk_build` reports `the walk savegame (none named) is not on disk` when that block has no save.
3. Before the repair, `judge_row` returned false on `walk.why` before reaching the change relation.
   `compare` appended every false row to `rerun`. `main` printed each of those 234 rows as RERUN.
4. `design/concepts/GimmeSomeSlack/version/in_game/visit_1/SUMMARY.md:37` explicitly says build_match names all 234
   after faba43d998, then orders the whole visit. The same SUMMARY's pre-walk state says the walk save and Exit block
   are not written yet. The first walk save appears only in continuation 2, after the fixed-build pass.

The old command's raw terminal output was not preserved in the visit. The missing-save cause is reconstructed from
that recorded state and the program, and reproduced by the regression. It is not a claim to have read the lost output.
The 159/75 comparison isolates faba43d998 against its parent; actual earlier rows can also owe other accumulated changes.

### What the shared command explains

The table has 178 checks with the command `python3 src/RimMandrake/GimmeSomeSlack/northstar/proof_all.py --live`.
The visit's rows record exactly 178 rows from `gss_v1_i/proof.json` on the fixed build, plus 26 scene rows from
`gss_v1_i/scenes.log` and separate one-off commands. A proof invocation therefore performs checks beyond a selected
member cover. `proof_all.py` already has `--only` block selection, with preflight and log_budget always run; this work
adds no selector and measures no live saving from it. Sharing that command does not require running all the separate
one-off scripts. The missing-walk gate, followed by the driver following its output, explains that larger obligation.

### Repair and evidence

`a880ffcc5aa` changes the build match and sitting brief. `a40a94b2c433` registers the boundary and explicit test entry
point. The first landing attempt found a missing boundary registration; the same run repaired that form fault.

The build match now keeps unreadable-walk rows uncounted, prints one WAIT reason, and separates rows waiting for the
walk from known source-related reruns. A missing relation also waits for a reading. Touched or unreadable relations,
and missing rows, still name their checks. The command still exits nonzero when the walk is unreadable. The Stage 6
reader still blocks the exit and does not stamp the current build while waiting. The sitting brief uses
`rerun_relation.py --mod <Mod>` after a fix and keeps the walk-build gate for the exit; failed and unrun checks remain
separately owed. The brief also distinguishes shared command selectors from unrelated one-off checks.

`selftest_visit_delta_rerun.py` failed three of four cases before the repair. After the repair all four pass, including
the real faba43d998 relation through `build_match.compare`: 159 reruns, 75 waiting, zero counted until the walk is read.
The CLI test checks that WAIT never passes the gate. The unchanged readable-walk case still rejects a different game
build or mod list. `selftest_build_match.py` also passes all 101 checks.

A follow-up read found two shared paragraphs that still sent an in-sitting fix to the walk reader:
`FIX_IN_SITTING_RULE` and `SHARE_SKIP_RULE` in `maturation.py`. Both paragraphs appear later in the rendered driver
brief than the repaired instructions. The regression now reads those rendered duties too; it fails on the remaining
`build_match.py check` commands before their replacement with `rerun_relation.py --mod <Mod>`, then passes. The shared
fix rule also supplies the steward brief. The earlier regression read only the first-visit and MOD repair paragraphs,
so it did not catch these contradictory commands.

## The alleged second full GimmeSomeSlack rerun

The committed record does not show a second full 234-check execution. The phrase “233 of 234 count on the walk build”
is a standing-verdict count, not a count of new executions. `build_match.carried_rows` carries the newest usable row of
each check, including earlier source builds when the relation leaves that check untouched.

After 04:50 PST, the rows file contains 17 new entries for 11 distinct checks. Those entries include corrected records
of earlier evidence, not just new executions. The walk-build identity `b6b05a36b71` appears on two rows:
`sc_look_menu_icons` and `sc_wall_lamp_looks`. Continuation 3 also says the `P_D2_fresh_builder_same` and `sc_true_to_grid` rows re-record the 04:12
run with its before/after test; they are not new live runs. The later fallen-wire entries likewise reuse the staged
scene and judge evidence. No second `proof_all` batch appears after the fixed-build `gss_v1_i` batch. This reading does
not justify claiming another whole pass or inventing its wall time.

## Pyrelands 0.3.0, visit 1: why the site repair repeated the pass

`design/concepts/Pyrelands/version/in_game/visit_1/SUMMARY.md:11` explicitly orders the whole pass again on the repaired
site. The Pyrelands SUMMARY records a shared apparatus fault: every fixture reload settled 1,500 ticks with the opening fire clock on.
On 0.3.0 that lit a wildfire; scenes that lit no fire still burned and killed colonists. The Pyrelands SUMMARY also records a stale drug
policy in the registered save, and replacement of that save with the current-defs site. The repair b976f869bd changes
`northstar_site.settle_site` to hold the opening front off during settlement, and repairs the Player.log readers.

This rerun was chosen by the driver because the shared site spoiled the scenes, not because a mod DLL changed or
because the source relation ordered a pass. The recorded 110 then 1,497 fires and dead colonists are evidence against
carrying those scenes as clean-site results. No preserved per-scene first-pass identity proves a smaller safe set, so
this investigation cannot label every repeated Pyrelands scene unnecessary. The brief now says a site repair reruns
only scenes using the faulty site; a generic site fix alone creates no full-pass obligation.

## Last ten recorded mod fixes: one table

`study.py` discovers `mod_fix.commit` in `design/concepts/*/version/in_game/visit_*/rows.jsonl`, resolves and deduplicates
commits per mod, and sorts by git commit time, newest first. The data and check names are in `study.json` beside this
page. The study uses the current test table and exercises declarations, with each check's baseline set to the fix's
first parent, and NEW set to the fix. The study compares isolated source changes, without reconstructing of every obligation
held by the original sitting.

(a) is today's touched plus unreadable checks. (b) keeps the checks carrying the fix record and greedily adds the check
covering the most remaining changed production members, with deterministic name ties. The greedy algorithm is an approximation,
without a proof of a globally smallest set. (c) charges one cost for each complete identical executable table command and
covers by its union of rows. The c column gives **executed rows / command costs**; a bare script without an executable
command is kept separate per check, rather than assumed to be a batch. Existing command selectors are not inferred.

The production universe is changed C# members under Source, excluding offline SelfTest projects, plus changed Def/Patch
XML files as file units. Mixed-in harness repairs, build products, and documentation are listed in `study.json.excluded`.
C# part coverage uses the relation's `part_hits`; whole-file touches cover the file's changed units. “No cover” means
some changed production unit is absent from the declarations: a selection count is shown, but it cannot meet the cover
rule. The mandatory red-check obligation can make b exceed a.

| Mod and fix | Total checks | (a) relation | (b) greedy checks | (c) rows / commands | Uncovered units (b,c) | Recorded wall seconds a / b / c |
|---|---:|---:|---:|---:|---:|---|
| Pyrelands `baa256ee4ae2` | 41 | 3 | 1 | 1 / 1 | 0, 0 | not recorded |
| Pyrelands `3173039dc25c` | 41 | 1 | 2 | 2 / 2 | 0, 0 | not recorded |
| Pyrelands `57744f672020` | 41 | 2 | 2 | 2 / 2 | 0, 0 | not recorded |
| UtilityCreatures `018ba695082f` | 7 | 7 | 4 | 5 / 3 | 0, 0 | not recorded |
| UtilityCreatures `18876c47c03b` | 7 | 0 | 1 (no cover) | 2 / 1 (no cover) | 1, 1 | not recorded |
| GimmeSomeSlack `faba43d998b3` | 234 | 159 | 2 | 179 / 2 | 0, 0 | not recorded |
| UtilityCreatures `c830b2e83c0f` | 7 | 7 | 1 (no cover) | 2 / 1 (no cover) | 1, 1 | not recorded |
| UtilityCreatures `40b11bd165ba` | 7 | 7 | 1 (no cover) | 2 / 1 (no cover) | 8, 8 | not recorded |
| FlowWorks `895dafde2346` | 62 | 33 | 5 | 5 / 5 | 0, 0 | 920.1 / 102.0 / 102.0 |
| Graffiti `32c1425ef5b8` | 30 | 27 | 1 | 1 / 1 | 0, 0 | not recorded |

Only FlowWorks rows carry `wall_s` for these selections. The numbers sum each selected check's newest recorded sample;
they are not timed counterfactual runs and omit setup, deployment, judging and reload costs. All other durations are
unavailable. Row timestamps and SUMMARY progress intervals are not per-check timings.

For every omitted touched check, `study.json.witnesses` names the retained b check or checks covering each changed
member it declared. An empty witness map means the relation supplied no declared production member; it is not proof
of a safe substitution. A cover can cover changed members and still miss a check's different gameplay consequence.
No candidate cover is enabled or recommended by these measurements.

### Broad declarations and the meaning of narrower

GimmeSomeSlack has 234 exercises lists averaging 37.81 entries; 157 name CordBuilder.cs. `P_D2_fresh_builder_same`, for
example, reaches the same three changed CordBuilder members as `sc_true_to_grid`: Build, RunLays and WatchKeyCells.
Its runtime type roots and `~` entries make this a connected declaration rather than independent observations.
`P_Z_log_budget` and `sc_save_reload_wire_down` explicitly read the whole mod. A narrower declaration would replace a
whole type root with the actual observed member roots and retain the dependencies those members call. For the poll
comparison the measured changed-member slice is `CordBuilder.cs::Build,RunLays,WatchKeyCells`; the study has not proved
that slice sufficient for every part of the live `P_D2_fresh_builder_same` scene. Removing the other paths without that proof is untested.

Pyrelands `P_mapgen_log` declares the whole mod and is touched by all three sampled Pyrelands fixes. A narrower log
check would declare only the log-reader and named load/def inputs, and would no longer promise to catch runtime errors
from the rest of the mod. Removing those inputs changes the log check's promise and needs a separate decision.

Graffiti's `sc_answer_wall` has 21 normalized declared paths and type/member roots reaching painting, orders, social
answers, temperament and proof helpers. The breach fix touches 27 of its 30 checks, including this one. A narrower
answer-only declaration would root in `JobDrivers_AnswerMark` answer jobs and the specific GraffitiSocial answer
members, instead of broad type roots that include unrelated operations. The shared painter used to stage the marks
still needs its dependency paths; the study has not measured a safe removal.

UtilityCreatures is a different source of correlation: every one of its seven live checks is selected by three of the
four sampled fixes, but `LIVE_SETTINGS_PAGE` declares only validation.py. The relation falls back to unreadable for
changed shipped C# when a live check declares none. The useful declaration would add the actual C# settings, command
and nature members each scene exercises, not shorten that one Python path. The wild-biome XML fix touches
zero live checks in `study.json`, and the command fixes leave the XML and eight C# members listed in `study.json` uncovered. The coverage gaps are
read-only study findings; the ticket assigns cover-policy decisions to the Conductor and the user.

## Required fresh read: admission repair

The first `fresh_reader.py read` attempt crashed in `work_router.route_start`: `waiting_starts.admit` added the
current generated fresh-read request, then removed it because its RIM-prefixed ID was not an open ledger ticket.
Indexing the resulting empty list failed before a reader started. The same run adds
`current_synchronous_offer_survives_ledger_prune`, observes that IndexError first, and preserves current offers while
continuing to prune abandoned waits for closed tickets. All 21 waiting-start checks pass, including the existing
hold, stop, account, load and slot cases. Publishing exposed an existing handler that returned no cause when the freeze store could not be read. A second
red-first regression keeps that system failure explicit, so a missing attribution does not charge a review trial.
The admission and attribution repairs landed through `8e4a288fc82c`. The repair changes no setting or limit.

## Limits and untested behaviour

No live game, full pass, or cover-policy experiment ran in this job. The exact original build_match terminal output
was unavailable. The second alleged GimmeSomeSlack full pass is not supported by the rows. The cover study does not
validate equivalence of gameplay consequences, declare previously missing dependencies, or predict wall time where
none was recorded. The close records the findings-page commit after the cause repair is on origin/main.
