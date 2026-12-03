# Skeptical review of the publish checks

The price of a check is its execution, its share of contention and the risk of a wrong refusal. Its value is a
decision it can change. This review keeps the existing decision for a touched behavioural promise. It gives advisory
checks credit for reaching the author while a fix is cheap. Advisory status still costs time at the door.

## Evidence and verdicts

I used the 32 rows of `src/RimMandrake/Utils/publish_tree_checks.json`, the 349 pipeline rows at `4255be0b058`, the
timing snapshot described in the [analysis](analysis_codex.md), and origin history beginning Nov 3. I checked the
seven-day [refusal census](../2026-11-29-one-control-store/refusals_7d.md), the [delta refusal
cases](../2026-12-01-publish-door-delta/refusal_paths.json), the [door-form
replay](../2026-12-01-door-form/one_page.md), `rimflow incidents --all` and the [brittle tools
record](../2026-12-02-brittle-tools-cleanup/record.md). The census has 337 distinct refusal texts across 7,568
landings. Fifteen cases were evidenced as substantive in the form replay. Missing original outputs and candidate
trees limit that number. A named test in a multi-red row is weaker evidence than a test with an attributable
failure. The two recorded Alpha census refusals were apparatus failures according to the delta replay.

**Reading the tables.** Costs are median / maximum elapsed seconds per invocation, MEASURED at the door unless
marked U for UNMEASURED. Counts are invocations where shown. A listed historical calibration can be used as a rough
scale. For unobserved checks, a timed call in the full check tree under the same door environment supplies an actual
cost. The "latest evidence found" column distinguishes a caught fault, a fault observed before a guard existed, and
a test defect. "No record found" means no attributable catch in these sources. It gives no probability of zero. KEEP
AT THE DOOR retains the row's current advisory, mixed or refusal semantics. MERGE shares work and retains each
condition and fix diagnostic.

### Whole-tree checks, all 32

Paths in the first table are relative to `src/RimMandrake/`. A and M mean fully advisory and mixed diagnostics. B
means the row can refuse on a failure.

| Check | What it reads and guards | Latest evidence found | Seconds | Verdict |
| --- | --- | --- | --- | --- |
| `Utils/selftest_tests_read_no_live_settings.py` B | Audits test ASTs for real fleet settings and control DB paths. Child fixtures check that the hook sees dynamic reads, aliases and caught exceptions. | `907198bc0d0` replaced known live setting reads with fixtures. `c506cbed133` caught a wrong dependency declaration in the companion selection test. No attributable later catch by this executable found. | 17.32 / 26.23 (12) | KEEP AT THE DOOR. The static sweep can see a dormant branch before a selected dynamic test hits it. |
| `Utils/selftest_proof_restore_check.py` M | Parses Python/C# proof setters and restore paths. Restores the prior value even when a scene fails. Stale baseline entries advise. | Nov 26 23:20, `RM_SuspensionProofs.cs` (`20db3d2b182a` candidate); Nov 28 02:04 is a truncated multi-red. ExplosiveKnockback's unrelated restore failures and `44bf0e6b6f6` show the harm. | 20.28 / 30.98 (19) | KEEP AT THE DOOR. Leaked settings poison later game verdicts. |
| `Utils/art/selftest_standin_shadowed.py` M | Textures, references in C#/XML and path inventory distinguish unused `StandIn/` copies and still-named or unique assets. | Nov 25 03:54 `1f8629ddd888` candidate, dead shadow. Nov 28 02:04 names the test but gives no attributable result. | 2.93 / 3.13 (5) | KEEP AT THE DOOR. The current dead-copy form line advises. Other results keep their meaning. |
| `Utils/selftest_exec_bits.py` B | Tracked modes and service/launcher paths used directly. An executable bit is a functional input. | `66512f784d` lost the bit on `findings_judge.sh`; actual 203/EXEC next morning, repaired and guarded in `c0e592b855b`. No later catch found. | 0.18 / 0.28 (11) | KEEP AT THE DOOR. |
| `Utils/selftest_canonical_saves_current.py` M | `canon.yml`, the canonical save guard block and generated C# list must agree. | `8851132b5a6` records the original guard gap. No later caught fault found. `841e265627d` shows the live start can change. | U (0.1 s listed) | KEEP AT THE DOOR. A save name slipping outside protection is expensive. |
| `rimflow/selftest_modledger_tree.py` M | Appended mod ledgers, true ancestry and generated views across concepts. | Nov 29 07:03 stale view. Earlier Nov 22 stale-clone refusals were false after origin repaired source lines. | 2.92 / 4.12 (10) | KEEP AT THE DOOR. Keep immediate mechanical view repair and substantive ledger lint. |
| `rimflow/selftest_game_names_prose.py` A | Active game names in roles, rules and runbook with aliases in code and owner quotes allowed. | No record found after the Nov 22 naming decision; wrong game labels in status are a separate defect. | U (0.1 s listed) | KEEP AT THE DOOR. A timely 0.1 s-scale cue has a plausible author benefit. |
| `rimflow/selftest_bench_word_prose.py` A | Tracked prose and allowlist. Distinguishes the reader's seat name from retained keys. | Nov 24 03:41 clear census hit; Nov 28 multi-red unclear. `d4370081665` fixes a real history/prose misclassification, a false red. | 5.86 / 12.67 (29) | KEEP AT THE DOOR. Candidate for shared path enumeration only. |
| `Utils/selftest_biome_twins_retired.py` M | Defs, XML, C#, tools, kept biome names, frozen save scan and ShortHash simulation. | Nov 26 13:15 `2ba62d7f03ed` candidate, a retired name in creature selftest code. Nov 12 `957880444d6` repaired an actual twin-name path in a fauna generator. | 2.73 / 8.44 (19) | KEEP AT THE DOOR. Keep safe hashes and live def absence. Tool-name form cases remain advisory. |
| `rimflow/selftest_retired_era_gone.py` A | Live entry points, path names and prose, with history and exemptions. | Nov 27 06:31 census hit, last of 17 name mentions in the census. `e0a979ce9f9` is a real role retirement. | 3.96 / 5.07 (21) | KEEP AT THE DOOR. A new entry point for a dead loop has actual operating cost. |
| `rimflow/selftest_retired_word_gone.py` A | Broad tracked source, settings, printed lines and role prose, excluding known history and proofs. | `178a7ed3efc` measured 204 pre-rename hits. Owner saw the retired launch family in active status on Nov 30. No later attributable catch found. | 16.98 / 26.01 (21) | KEEP AT THE DOOR. Share enumeration with the era scanner only if the two vocabularies, scopes and exemptions keep their verdicts. |
| `Utils/selftest_one_path_seam.py` A | Python local game path literals that should use `game_paths`. | `68aa577a04e` repaired the fake LogDir literal after the outside-review branch. The real portability problem is older, e.g. `def3c6139fc`. | 1.92 / 3.41 (16) | KEEP AT THE DOOR. Fixture-only matching is a reason to use an advisory, as now. |
| `rimflow/selftest_liveproofs_wrappers_ruling.py` A | Proof-line grammar and wrapper ownership, the concrete cloud-cost wrapper, stale instructions and supersession. | `985ee7efd31` records the repro for the earlier wrapper refusal and the fix in `612416958f`. No newer catch found. | 3.72 / 5.66 (14) | KEEP AT THE DOOR for mutable evidence. REMOVE only the ancestry assertion, as described below. |
| `Utils/selftest_rmpaths.py` M | Source and instructions use the one data-root seam. | Nov 27 04:34 path lint. Nov 30 repeat under high load was a false refusal per the Tweak study, not proof of a new root fault. | 1.10 / 2.37 (20) | KEEP AT THE DOOR. Root resolution semantics and path wording have different stakes. |
| `Utils/modcheck/selftest_launch_gate.py` B | Namespace census from C# and fixture assembly inputs. A project namespace missing the gate can escape a launch decision. | `32b27c6b584` and `def3c6139fc` fix false positives from engine stubs. No recent attributable real namespace catch found. | 0.35 / 0.93 (15) | KEEP AT THE DOOR. Scope excludes fixture-only roots. |
| `Utils/selftest_fauna_normalization.py` B | Roster snapshot and regeneration of patches and manifest, plus simulated tolerance checks. | No attributable catch found in the month. The real live hazard is a normalization value that no longer supports its roster, or a regenerated patch that differs from what ships. | 0.37 / 0.51 (10) | KEEP AT THE DOOR. Low cost. |
| `Utils/selftest_modlist_order_lint.py` B | Full list and About.xml edges, with separate sort and cycle fixtures. | `7d4d370ca23` found and corrected real dependency order. `62c8f5e1cf6` moved injections after biomes. Recent door refusals absent. | 0.26 / 0.48 (10) | KEEP AT THE DOOR. The full list still changes, even while development uses small lists. |
| `Utils/selftest_fuelsnows_name_cull.py` B | Live text for a retired biome name and label parity between paint rows and parsed BiomeDefs. | October biome-name audit records actual wrong instructions. No attributable catch in the past month found. | 4.83 / 15.79 (27) | KEEP AT THE DOOR. A prose only timing cut cannot also drop the XML and paint parity check. |
| `Utils/art/selftest_drawn_art_ruled.py` B | Def and alternate texture bytes, art ruling records and judgment baseline. | `86e98ee5590` removed the Gembug Yellow east baseline after fresh KEEP. `4f6c2f7733e` fixed 33 false unruled results. Original real fault is the unapproved Gizka frog. | U (4.6 s listed) | KEEP AT THE DOOR. The ledger hook and this draw proof answer different questions. |
| `rimflow/selftest_entrypoint_inventory.py` B | Units, scripts, code, configs, role entry points and retired paths. | `640c35823de` repaired a census false reading (prompt vs latency corpus). Nov 23 retirement history shows live wiring is mutable. No cleanly attributable behaviour refusal found. | 9.82 / 12.43 (18) | KEEP AT THE DOOR. Do not merge the wire census into a text vocabulary scan. |
| `Utils/selftest_time_budget_lint.py` A | Synthetic cases plus real tree/fixture settings budget census. It is also a pipeline row. | `d83dde44ab3` restored green after `87693986ee0`; 27 named seven-day form refusal texts, some shared. | Tree and pipeline pooled 11.02 / 16.82 (25) | MERGE WITH `time_budget_lint.py`. Run the synthetic cases once and use the real scan result as evidence. |
| `Utils/time_budget_lint.py` A | Pipeline timeout declarations, code/JSON/units/scripts and prior evidence. Reports unclassified or too-tight budgets. | `68aa577a04e` repaired untagged or inappropriate deadlines. `87693986ee0` is the historical shared red. | 10.21 / 11.86 (16) | MERGE WITH `selftest_time_budget_lint.py` into one real scan and existing fixture checks. Preserve both settings views where necessary. |
| `Utils/selftest_call_deadline_lint.py` A | External Python and shell/Windows calls and exception data. Guard against calls with no hang exit. | Last clear census hit Nov 28 10:31. `bad642cdd21` records a real missing-deadline red in `tool_snapshot_guard`. | 18.62 / 22.72 (14) | KEEP AT THE DOOR. A budget with a bad value and a call with no timeout are independent findings. |
| `Utils/failure_counter_lint.py` A | Counter sites and allowed cases. Apparatus errors must not spend work trials or escalate as mod failures. | Nov 29 15:50 census. `5f864e44a81` repaired a related real class failure: 23 successful SteveDesktop ends were relaunched after an UNCLASSED result. | 4.04 / 4.63 (11) | KEEP AT THE DOOR. Share parsing with other lints only if their different input scopes and verdicts survive. |
| `Utils/could_not_look_lint.py` A | Pipeline Python and allowed exceptions. Read failure must not become empty data. | `0e34bbcf2e1` repaired three sites on main. The 09:02 UTC refusal also shows an advisory red from this row. | 2.03 / 2.78 (11) | KEEP AT THE DOOR. The 55 census mentions include form and have no denominator per selection. |
| `Utils/selftest_alpha_biomes_census.py` B | Def/patch token census and the retired donor facts and port list. | The Nov 23 and Nov 28 items listed as catches in the older Tweak study were out-of-memory cases in the delta replay. No attributable recent substantive door catch found. | 7.27 / 15.71 (21) | KEEP AT THE DOOR. Avoid confusing scanner setup cost with lack of a promise. Scope only by the real inputs. |
| `rimflow/scene_size_tree_check.py` A | Scene code, the test tables and limits with cheaper-why exceptions. | Nov 27 05:36, WreckedMachines table `8dc048068681`; Nov 24 GimmeSomeSlack was another. | 1.15 / 1.73 (16) | KEEP AT THE DOOR. A timely small reading on a very expensive later scene. |
| `rimflow/selftest_stage_folders_in_record.py` A | Stage record and visit evidence folders. Only the driver opens a visit. | No record found. A fixer writing to a future visit could leave the steward with proof attributed to the wrong visit. | 0.29 / 0.43 (10) | KEEP AT THE DOOR. |
| `rimflow/selftest_designer_first_version_rules.py` A | Role files and stage packets carry the owner's chosen first-version scope and checks. | Nov 17 answers were present only in the cleanse role page, which ordinary Designer stages did not read. No newer attributable catch found. | 0.11 / 0.14 (10) | KEEP AT THE DOOR. This is packet content, with low recurring cost. |
| `Utils/selftest_static_game_state.py` B | Ratcheted C# and known regression paths. A session-static table can leak per-save state on reload. | Nov 27 07:59, `JawaBenchRandTrace.cs`; 01:49 `CompWithersUnderRoof.cs` candidate `c40f2da5118a`. | U (0.2 s listed) | KEEP AT THE DOOR. Deferring a new stale-state defect leaves a window for live work to read it. |
| `Utils/selftest_chain_rows_left_table.py` B | Test tables, scene index and chain calls. The SteveDesktop filler still drives chains directly. | `ad621563cf0` ran red on four old Pyrelands rows at `44e068b556`, then removed the calls. | 0.43 / 0.51 (12) | KEEP AT THE DOOR. |
| `Utils/selftest_settings_screens.py` B | Scribed fields, groups, csproj, and labels. Every setting has one usable reset/search group. | Nov 27 08:58 `WreckedMachinesMod.cs`; `a93da1c6243` records a real dropped Pyrelands group. `5d28a31ed20` fixed a cross-mod test refusal by scoping the mod's decider. | 2.61 / 2.89 (5) | KEEP AT THE DOOR. Keep localized labels and project selection in scope. |

The sole REMOVE verdict concerns the ancestry query in `selftest_liveproofs_wrappers_ruling.py`. The lapse would be
a full check tree with HEAD outside the history that legalized wrappers, even though the other wrapper fixtures
still pass. From `612416958f` there are 40,333 first-parent advances through the census checkout, all still
descendants. No such history rewrite was found. Ordinary forward replays cannot remove the ancestor. The normal
fetch/replay/fast-forward path sees a broken ref or unreadable object at publish time, and the other wrapper cases
still catch a substantive regression in the rule on relevant inputs, in the same publish. An external rewrite to an
unrelated, readable history could escape indefinitely unless someone inspected the ancestry. If that ability becomes
part of normal operations, retain this query. Its individual cost is UNMEASURED and too small to justify a separate
change.

Two boundaries deserve explicit defence. The project-file wildcard refusal was the separate
`DLL_SOURCE_STAMP_GUARD_1` pre-push hook, and the false PUBLISHED receipt was in the landing state machine. Neither
is a reason to run a broader test list. `polish_door.py` is an advisory on the current helper's own delta. Moving
that advisory away from the author loses what gives it value. `land_door.py` is routing against the candidate's
pipeline list, not a second test pass. Keep these and the current Git hooks at their call sites. Their standalone
duration was UNMEASURED in the door record. [Brittle tools record](../2026-12-02-brittle-tools-cleanup/record.md).

### Pipeline test classes

The inventory is complete by class. I grouped every pipeline row once by its primary machinery or fixture, using its
test filename and the TestQ directory to assign tool families. Precedence is publication/test apparatus,
fleet/work/host scheduling, controls and ledger, mod progression and evidence, game/build/art, then remaining rule,
status and tool contracts. The class is for cost review. Tests with both a ledger fixture and a launch path still
have both inputs. Per-class costs below pool observed invocations (MEASURED); the median is not a suite total.
Counts in parentheses give distinct rows timed and executions. A class whose member never ran in the sample has an
unmeasured cost for that member.

| Class and registry count | Reads and promise | Latest attributable evidence found | Individual seconds median / max | Verdict |
| --- | --- | --- | --- | --- |
| Publication and test apparatus (24) | Commits, Git trees/refs, hooks, read records, check locks, test rows and boundary text. `selftest_publish_delta.py`, `selftest_treecheck_slots.py`, `selftest_door_reads.py`, `selftest_publish_one_setting_selects_few.py`, `selftest_tweak.py` and related rows preserve tested inputs and valid receipts. | Dec 3 `publish-20261203095508`, repaired the fixture-row selector in `c506cbed133`. `9dc9a37ab2` fixed a real fixture alarm leak. `e798ca85703` repaired false receipt success, with its own conflict fixture. | 9.14 / 155.18 (23, 207) | KEEP AT THE DOOR. MERGE the single repeated budget selftest (above). Shorten setup without deleting process and Git behaviour. |
| Fleet, accounts and work queues (82) | Lane fixtures, account state, launch limits, subprocess status and end records. `selftest_list_dispatch.py`, `selftest_steve_lane_sweep.py`, `selftest_ask_lane.py` and host/worker/runner families guard claims, scheduling, stops and real exit causes. | Dec 2 `6ee8606ebeb` fixed the idle-room false alarm by using eligibility. Nov 27 14:28/14:29 `selftest_steve_lane_sweep.py` refused. `5f864e44a81` measured successful host ends read as UNCLASSED and rerun. | 4.94 / 264.30 (73, 491) | KEEP AT THE DOOR. Keep the small lane and make quiet-host fixture evidence portable. |
| Controls, ledger and ownership (59) | Temporary control DB, acts, ledger fixtures, leases, holds, lock files and permission language. `selftest_control_settings.py`, `selftest_conductor_authority.py`, `selftest_art_passes_game_pause.py`, `selftest_game_lock.py` protect allowed writes and stops. | Dec 3 incident found comparable reds in art/pause and Conductor authority. The recorded authority case flags `bundle_replay.py` comparing to OWNER with no route or exception, a test finding requiring diagnosis. Nov 30 `56628993a6b` is a confirmed restore ordering failure. | 9.00 / 228.45 (50, 350) | KEEP AT THE DOOR. Retain the real locked/concurrent and authority cases when optimizing setup. |
| Mod progression and check evidence (93) | Mod/stage/table fixtures, evidence relations, scene libraries, judge packets and verdicts. `selftest_maturation_dispatch.py`, `selftest_maturation_autonomy.py`, `scene_library_mutants.py`, `selftest_mod_next_equivalence.py` prevent advancing the wrong version or counting wrong proof. | Nov 29 `f5735eb259d` found FlowWorks displaying an incomplete set of visit-exit reasons. Dec 1 `2629101605b` fixed eight red cases on main. Nov 26 15:28 and 15:41 dispatch refusals are evidenced. | 2.11 / 285.03 (82, 406) | KEEP AT THE DOOR. The oldest expensive part of a suite is an optimization candidate only after measuring the case cost. |
| Game, bridge, build and art (19) | Build fingerprints, mod lists, launch/scene adapters, bridge stubs and deployment files. Keep the right environment, deployment and work routing. Distinct from checks run on a live game. | `2e5b726a04a` repaired the adjacent restart-on-list host name case, with the red on SteveDesktop at `e88f00fe89`. The strongest real harm here is seen in the Dec 2 misattributed OWNER bridge hold fixed in `3e299c94e408`. No later attributable catch by a member of this group found. | 8.45 / 33.02 (16, 99) | KEEP AT THE DOOR. Run the present Linux-dependent members in Linux where those promises apply. |
| Rules, status and other tool contracts (72) | Status, briefs, provenance, probes, forms and recorded text. Examples are `selftest_guiding_prose.py`, `selftest_refusal_contract.py`, `selftest_no_bare_cuts.py` and work identity fixtures. Preserve the author's inputs and readable decisions. | The Dec 2 calibration record ending at `0df1f0d9327` records repairs after a sentence before fenced JSON hid a correct verdict. `b8e011ddaa4` found the guiding-prose fixture red on origin after the cited item moved, a test defect found by another publish. | 2.35 / 123.25 (59, 348) | KEEP AT THE DOOR with existing form advisories. Prefer the focused fixture over repeated whole-tree setup where it decides the same promise. |

Across these classes, eight `any_change` rows can run for a relevant change outside the normal pipeline file scope.
They include `boundary_check.py`, `selftest_no_bare_cuts.py`, `selftest_conductor_authority.py` and
`selftest_block_orphan_item_prose.py`. Keep that relation. A named input can be a boundary page or row, a fixture,
or whole-tree metadata. An unchanged module blob alone does not excuse its changed data. The two absent live
exceptions (`selftest_maturation_now.py` and `selftest_conductor_closeout.py`) are already excluded because they use
the real state. They remain with their existing live/manual readers. Their door cost is zero and their runtime
outside the door is UNMEASURED. The pipeline's *test* of the live-read guard is separate from the guard imposed
during each normal run.

### What a count of reds actually says

- The Dec 3 ten-file publish logged four comparable origin reds. The refresh independently repeated three on its
  sampled sha and the incident names them. The kind-bundle row and the one-setting test were repaired by
  `c506cbed133`. The log also shows a game-lock line-event budget of 852 against 850. That is a red assertion, with
  insufficient evidence here of a functional lock failure. An alarm being open, closed or aggregated says little
  about the count of distinct product failures.
- `19836b38c778` and `56628993a6b` show a bad order that reached main for 8m39s. `b128a098d37` explicitly repairs
  two FlowWorks tests red on main. `e798ca85703` is a bug in the publish apparatus. `87693986ee0` reached main
  through `land.sh` and made other publishes fail because two time constants lacked classification. These are
  different exposures and should stay distinct in any evaluation. A month of first-parent repair and revert subjects
  yields documented examples and a lower bound. It cannot measure a full red-main rate or establish how each
  original change passed.
- The failed Mac checks, the Alpha out-of-memory entries and the fixture incident `publish-20261203015639` are false
  opportunities to claim the guard prevented a true regression. They still cost the fleet. Future comparison should
  use the same scope of causal fault, label refusals that are judged wrong, and follow an actual main red from
  landed sha through first detection to the repair sha.

## Skeptical review of the ranked proposals

| Analysis proposal | Strongest objection and concrete loss | Verdict |
| --- | --- | --- |
| 1. Consolidate the budget evidence | The two real scans can read different settings views. A fixture can stay green while a production unit or JSON field contains a too-tight wait. Also the shared selftest still owes its count sanity and the API probe failures. A union of path scopes with one wrongly chosen view can give a green that neither old combined route would give. | **Do first**, if differential evidence preserves both views and both kinds of red. Sharing parsing is enough if one verdict cannot serve both. Roughly 20 seconds of work is a modest prize, but easy to attribute and undo. |
| 2. Reduce fixture cost and opaque reads | The deliberate opaque child in `t_a_read_the_hook_cannot_see_is_unknown` has to stay opaque. Stub out Git, or repoint a real clone at the wrong root, and a Git subtree reader becomes a green skip when membership changes. Reusing a mutable fixture can also make a later test pass only after an earlier one ran. | **Do second**, starting with one profiled suite and an old-vs-new red case. Preserve clean case starts, subprocess identity and true unknown fallback. Count only CPU that went away. |
| 3. Make refresh earn its time | A `detached_helper.py` edit invalidated records repeatedly tonight. Refreshing right before the edit pays for evidence that is obsolete as soon as main moves. Running the timer in a quieter machine's checkouts also needs evidence that the produced record represents this host's checks. A 34.95 CPU-minute refresh for 54 fresh records can be a net loss. | **Measure before changing the timer.** Look for reuse before invalidation and account for the combined CPU. The live partial refresh already demonstrated detection on three tests and actual contention. No stale reuse or higher load ceiling. |
| 4. Use the Linux door on a different host | Room is a live state. SteveDesktop measured 9.8 GB free against a 12 GB floor, and a second kept tree used about 5.5 GB. Two failed launches were booked against innocent work. Exchanging this for a remote queue with stale room data could slow both sites. The Work Desktop flag-only case also shows why a success line must identify landed code. | **Try one Mac-stopped branch only if there is already room.** Use the current branch lander's control, ancestry and Linux checks. An additional remote daemon is premature if the existing path covers the case. |
| 5. Area lanes | A pipeline settings fixture and a row or imported hub cross the areas in precisely the expensive jobs. An art asset and a PawnKindDef can interact without sharing a path. Declaring them independent based on directories produces two greens and a bad combined draw. Little new parallelism is left after the existing small lane. | **Defer**. It needs data proving independent wide read sets and available CPU. Preserve the common lane for an unreadable relationship. |
| 6. Batch queue | A's restore is red alone and B's settings table rescues it on the batch tip. The history contains a bad standalone A. In the converse case each is green but the pair is wrong. Ordinary bisection cannot attribute a pair-induced red. Preserving prefixes, refreshing after a racing external push and rescanning split candidates eat the predicted savings. A text item can also wait behind the whole batch. | **Defer**. Use the existing one-wide-publication habit for one coherent unit. Reconsider a queue with evidence of repeatedly overlapping expensive checks and compatible consumption of candidate tips. |
| 7. Carry the run's result | A PASS from a developer shell omits the door's live-read guard. A green fixture row against matching Python can still read changed JSON, directory membership, mode, or Git context. There is also an incentive to run early and then pay again after a base move. `selftest_publish_one_setting_selects_few.py` and the stale-read fixture demonstrate how a plain result file can lie about relevance. | **Defer**. A bounded receipt could work if the test already runs with the same door contract and a move of a real input makes it run again. Count CPU here or in refresh, once. |
| 8. Land first or use a timer | `19836b38c778` gave readers eight minutes with a half-migration. A restore run can change state during that window and a Git revert cannot undo it. A mod live visit on a changed static table can similarly record misleading proof. The refresh samples one head, can stop under load, and the nightly wrapper may never reach its checks when the finished-mod scope is empty. | **Reject**. Equality of eventual alarms cannot preserve the number of reds reaching main or first detection time. For purely advisory work it also delays the chance to repair in context. |
| 9. Launch from last known green | A stage launch can read checked code and a newer control copy, ledger or deployment. A prefix skew like the restore/settings order can persist even while the green ref itself has a green test record. To cover every consumer would turn the checkout, build, control and receipt systems into one coordinated migration. | **Reject as a separate model**. Hold unchecked candidates off main. A read-only pin for a specific live run already addresses a smaller use case. |

## Order of work

1. Consolidate the time-budget duplicate while keeping the distinct diagnostic cases. If the input views genuinely
   differ, share the parsing and leave the verdicts separate.
2. Profile the slow door and fixture suites, then remove redundant fixture work in one of them and verify the same
   historical and planted failures.
3. Compare actual refresh CPU with reused records before spending more refresh time. Use the existing Linux handoff
   for Mac-stopped work and try SteveDesktop only when measured room makes that a credible saving.
4. Leave broad post-landing checking, an unchecked main, unconditional stale record reuse, larger slots, and new
   area or batching machinery out of this change. Keep the cheap behavioural guards that have attributable catches
   and the ones protecting severe losses. Remove a historical invariant only when its premise is demonstrably fixed
   and the live promise is still checked.
