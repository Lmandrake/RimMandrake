# Publish checks on Archmagi and the Work Desktop

Evidence through 02:07 PST on 2026-12-03. The list and code census uses checkout `4255be0b058` and includes the
fixture-row repair `c506cbed133`. The subsequent origin changes through `c87f8851aa2` leave both check registries as
counted. This page and the [skeptical review](skeptical_review_codex.md) are for the owner's decision.

**Decision.** Collapse the repeated time-budget scan first. Then spend on tests that run expensive fixtures or keep
showing up because their inputs could not be read. Measure the refresh's net cost before giving it more capacity.
Keep the current behaviour verdict before the push. A remote Linux publisher is worth considering for the Mac
handoffs. A queue of unchecked commits on main would trade away the outcome this work is meant to preserve.

## 1. Where the time goes

The first metric is work complete to main, for small and wide work separately. The start of `./publish` is the
available proxy for work complete. It omits any time the author spends finishing local tests or waiting to ask for
publication. The second metric is processor-minutes spent by the check process trees, including refresh or another
host when used. The third is new substantive reds that reach main, and detection and repair delay. Red cases of
form, false refusals and infrastructure failures are distinct observations. The cost and the effect on a decision
both matter. See the Principle of Impactful Evidence and the test strictness rule in
[CHARTER.md](../../../infrastructure/agents/CHARTER.md), the rules on changed inputs, limits, promises and code
touches in [standing_rulings.md](../../RimMandrake/standing_rulings.md), and the publication contract in
[GIT_WORKFLOW.md](../../RimMandrake/GIT_WORKFLOW.md).

Seconds below are median / maximum, independently by column. An observed maximum is a sample maximum. **M** means
MEASURED and **U** means UNMEASURED. Historical rows use the December 2 transcript and job records from the
[measurement page](../2026-12-02-publish-wait-measured/measurement.md), split from its saved parsed rows. Cohorts
require a recorded slot acquisition and at least a selection count. The historical small cohort uses 1–11 named
tests, the wide cohort at least 100. The current small cohort uses 1–19 selected tests and wide uses the actual wide
lane. The result lines in the older records can be missing even when the slot take and selection were printed.

| Archmagi cohort (PST) | Runs | Wide-slot wait | Tree checks | Pipeline tests | Replay | Push | Door total |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| Dec 2, small, before independent lane | 13 | M 2,920 / 4,830 | M 86.1 / 377.6 wall | M 55.3 / 120.1 wall | U | U | U |
| Dec 2, wide | 18 | M 2,209 / 4,896 | M 79.3 / 325.4 wall | M 1,419.0 / 2,876.2 wall (15 readings) | U | U | U |
| Dec 2 22:16 to Dec 3 02:00, no check lane | 80 | M 0 / 0 | M 0 / 0 | M 0 / 0 | U | U | M 19.16 / 80.76 |
| Same window, independent with zero pipeline tests | 15 | M 0 / 0 | M 18.67 / 149.86 summed check seconds | M 0 / 0 | U | U | M 107.19 / 412.54 |
| Same window, small | 6 | M 0 / 0 | M 129.50 / 156.46 summed check seconds | M 205.06 / 466.33 summed check seconds | U | U | M 536.81 / 915.31 |
| Same window, wide | 8 | M 1,058.69 / 2,850.90 | M 149.58 / 184.71 summed check seconds | M 3,684.02 / 4,210.69 summed check seconds | U | U | M 2,625.95 / 4,354.31 |
| Dec 3 01:11, ten pipeline files, `0e34bbcf2e1` | 1 | M 1,162.47 | M 180.6 wall (25 checks) | M 1,740.1 wall (197 of 325 selected, 193 green and four comparable reds) | U | U | M 3,265.79 |

The new sample contains 113 complete JSON lines at the read cutoff, including 109 PUBLISHED lines, two refusals and
two SystemExit rows. The table uses successful rows from the new sample. Its per-check `s` is elapsed inside the
check slot, including setup, child processes, I/O and recording. The sums include compared and retried tests. They
can exceed the publish's wall time. All three active cohorts had zero observed independent-tree wait. Individual
phase completion lines and per-check wait records have different meanings: six threads can wait concurrently, and
the phase completion line excludes the later red comparison. Replay, push lock, hooks, remote push and fetch cannot
be recovered by subtracting the sums from total. Measure them with separate monotonic spans for selection checkout,
candidate and retry replay, lock wait, push (including hooks), and post-push fetch. Recover phase wall from
timestamped job output where retained. To get processor-minutes, use descendant CPU accounting in a disposable
per-job unit or equivalent, then compare by charged host. Door timing alone cannot supply this quantity.

The December 2 full baseline had 32 observed takes at 40 minutes median and 82 minutes maximum. Two slots were
nearly full for 8 h 21 min (924 slot-minutes seen, a lower bound). Twenty-five long holders occupied 742 of those
minutes. The median wide job selected 219 pipeline tests, about 24 minutes of pipeline wall. The estimated number
whose inputs changed was 14 at the median, range 5–68. At the 17.5 load line, 103 of 117 newer readings allowed one
check and the median measured idle share was 30%. More tree slots would do little there. The brief records a
nine-hour launch drought with 34–43 startable items, a 47-minute helper wait, and roughly 20 seconds of tree checks
for the 2–4-check ledger examples. The newer no-lane or zero-pipeline samples are separate cohorts. These
observations put a price on competing with agent work.

The current door record resolves to the agent storage root through `door_timing.log_path`, or to
`PUBLISH_TIMING_LOG` when given. On Archmagi the file read was
`/mnt/d/ClaudeWork/logs/rimmandrake/publish_door.jsonl`. The ten-file example used
`/home/mandrake/rm/bench/.git/publish-jobs/1796289081432930255-669986/out.log` for phase wall. It spent 3.4 s
reusing its full check tree and wrote 70 MB. Its JSON has 205 pipeline executions for 197 selections. Of the
selections, 92 named a stale record, 32 an opaque child, 72 a touched read, and one a declared input. This job fixed
three sites where an unreadable result looked empty. A successful landing can still reveal pre-existing failures.
Four comparable reds on main were discovered during the landing, and the later refresh independently reproduced
three on `5e86e178ce75`. Across all eight successful wide publishes the median selection was 199 tests. The medians
by recorded reason were 115.5 stale, 31.5 opaque and 8.5 touched. Stale and opaque tests accounted for median summed
execution times of about 2,852 and 510 seconds respectively, including reruns. Those are costs attributed to
fallback reasons. They do not measure how many would still need to run with a fresh record.

The 20 slowest observed checks by median single invocation. These are MEASURED elapsed seconds at the door, from the
113-line sample, including retries and both check lists. Paths start at `src/RimMandrake/`.

| Check | Invocations | Median s | Max s |
| --- | ---: | ---: | ---: |
| `rimflow/selftest_maturation_dispatch.py` | 9 | 248.54 | 285.03 |
| `rimflow/selftest_list_dispatch.py` | 10 | 247.36 | 264.30 |
| `rimflow/selftest_control_settings.py` | 9 | 182.09 | 228.45 |
| `rimflow/selftest_maturation_autonomy.py` | 8 | 180.59 | 223.89 |
| `Utils/scene_library_mutants.py` | 9 | 138.84 | 150.73 |
| `Utils/selftest_door_reads.py` | 9 | 135.14 | 155.18 |
| `rimflow/selftest_one_live_run_per_mod.py` | 9 | 112.76 | 123.25 |
| `Utils/selftest_treecheck_slots.py` | 13 | 111.73 | 136.08 |
| `Utils/testq/selftest_ask_lane.py` | 9 | 106.96 | 142.84 |
| `rimflow/selftest_mod_model_pin.py` | 9 | 81.19 | 121.42 |
| `Utils/selftest_publish_delta.py` | 10 | 78.92 | 104.72 |
| `rimflow/selftest_pipeline_pause.py` | 9 | 78.57 | 109.95 |
| `rimflow/selftest_mod_next_equivalence.py` | 4 | 77.89 | 91.89 |
| `Utils/selftest_guiding_prose.py` | 9 | 70.94 | 94.09 |
| `rimflow/selftest_new_machinery_review.py` | 9 | 70.01 | 105.93 |
| `rimflow/selftest_holder_live_brief.py` | 9 | 68.79 | 110.80 |
| `rimflow/selftest_control.py` | 9 | 63.91 | 94.76 |
| `rimflow/selftest_live_kinds.py` | 6 | 53.95 | 92.82 |
| `rimflow/selftest_fresh_reader.py` | 9 | 52.82 | 70.76 |
| `rimflow/selftest_lane_sweep.py` | 9 | 50.33 | 58.73 |

### What the first cut already bought

The cut-wait ticket closed with `e4b43b7b7588`. `59d1e5a234cd` put fewer than 20 selected pipeline tests into the
independent lane and added timing. `ac3a53ae852f` made timing write outcomes explicit. `e4b43b7b7588` added the
refresh and once-per-run footer, `6bad567d540a` set five minutes after inactivity, and `40edf69d3ae2` and
`951460b477a9` repaired or covered its edges. The four independent trees still use the same per-check line. A
machine configured for one kept tree retains the wide lane for publishes selecting any pipeline tests.
`903243d9cd24` and `5276eacaadbb` selected eight and nine tests, respectively, while both wide slots were held. They
took 643.73 and 545.65 seconds end to end with zero wide wait. The former 48-minute small wait is already addressed
on Archmagi.

The refresh keeps fresh green reads of main. It stops between six-test batches under load, retains usable records,
skips records already known blind, and reports a repeat red through the existing incident route. The first systemd
run in the ticket made four records fresh out of six attempts and stopped at the load line. At 02:06:50 PST a later
run finished 72 attempts and made 54 records fresh before stopping. It started with 198 fresh, 113 stale or absent
and 38 blind out of 349. It took 1,393.5 s and systemd reported **34.95 processor-minutes**, with three repeated
reds. The reading is in `/home/mandrake/rm/door-reads-refresh/reading.json` and the CPU reading is from the service
journal. A sample before/after those same fresh records on comparable wide landings, including CPU spent refreshing
them again after hub churn, is still UNMEASURED. Speeding up the refresh blindly could raise demand on the line it
is intended to clear.

### What the door actually compares

- `publish.py` creates an explicit-path commit, computes a candidate using `landing_rev` and `replay`, plans on
  candidate Python/JSON as needed, and checks the full landing checkout. The delta includes earlier unlanded local
  commits and both names of a rename. `tree_selection` uses declared inputs and exclusions, file mode changes,
  pipeline suffix scope and check/import changes. Unknown declarations keep the check in scope.
- `pipeline_selection` combines the 370 registered file globs, imports and same-stem data, named inputs and the
  `any_change` cases. It excludes automatic matches on fleet settings, whose tests should read fixtures.
  `narrow_by_reads` lets a green record with matching Python blobs on the base discharge an untouched import
  candidate. Explicit inputs still select. `door_reads.py` and its audit hook record files, directory membership and
  Git reads separately. Unreadable, stale and opaque evidence keeps work in scope. Data that steers a new path,
  stat-only reads and import shadowing remain the documented limits. The static reader and runtime record are both
  needed in the current design.
- `treecheck_slots.py` bounds full working trees and separately bounds check processes across publishes.
  `publish_job.py` persists job output and the result under each clone's Git directory, follows an identical
  in-flight call and lets a publish survive caller death. That is already a way to overlap author work using another
  checkout. The same clone remains a bad place for a second writer. The late HEAD check and `e798ca85703` guard the
  success receipt after a fresh reader switched a branch under a publish.
- `publish.py` repairs certain generated files or prints a finding of form. It compares new substantive failures
  against the origin base and treats a failed comparison conservatively. A comparable whole-tree red on an unrelated
  input alarms and lets the change proceed. A comparable pipeline red warns and a flaky committed rerun can be
  classed separately. This matters for any proposal to merge outputs or reuse a verdict. An ended check is reported
  UNMEASURED and publication can continue, so current rigour includes an explicit distinction between an apparatus
  failure and a substantive red. On an ordinary publish `land()` can replay on a newer origin after checks, under
  the short push lock, without routinely rechecking. The mechanical repair route does recheck its new candidate as
  needed. The same-host lock does not serialize another host's push. Any proposed relocation of existing checks must
  describe how its evidence still applies when the base moves. See the
  [delta](../2026-12-01-publish-door-delta/boundary.md),
  [landing-tree](../2026-11-22-publish-door-judges-landing-tree/boundary.md),
  [reads](../2026-11-26-door-reads/boundary.md), [detached
  job](../2026-11-29-publish-outlives-its-caller/boundary.md),
  [live-read](../2026-11-30-door-live-read-guard/boundary.md), and [form](../2026-12-01-door-form/boundary.md)
  pages.
- `run_selftests.py --only` is the author's runner. Its discovery, memory slice, isolated lanes and `--quick`
  pre-check cache are different from the production door's runner. A locally green `--only` run does not
  automatically leave door-read evidence. `shared_lists.py` assembles one file per row. The 356 `boundary_pages.d`
  rows map promises to tests in 338 distinct files, 222 also present in the pipeline roster. A boundary registry
  entry does not schedule an additional run on its own. `polish_door.py` advises about a helper moving its own
  polish to later and contributes no pipeline slot. `land_door.py` sends helper pipeline changes from `land.sh` back
  to `./publish`. The ledger path and `./tweak` are specialized routes, so the ordinary door's timing sample does
  not stand for every update of origin/main.
- `./tweak` calls `rimflow/tweak.py`. It restricts mod edits, runs related offline evidence and up to five scoped
  checks (static state, settings, launch namespace, stand-ins and approved drawings), and lands through
  `publish.land` with its control, drift, blob and receipt fence. This is a real precedent for a bounded receipt.
  Its narrow accepted edits, preserved version and evidence bytes, and small set of readers make that practical. It
  rejects pipeline edits. The actual scoped ExplosiveKnockback run at `3829381a761d` landed a check and receipt in
  103.57 s with no wide slot or pipeline test. The earlier proof took 8.97 min and paid 355 s of slot wait before
  the scoped door. These are different changes and readers, so the timings demonstrate feasible routing rather than
  a controlled speedup. See the [Tweak boundary](../2026-12-01-tweak-process/boundary.md) and [cost and refusal
  study](../2026-12-01-tweak-process/publish_door.md).

## 2. What can be compressed

The 32 whole-tree entries fall into four groups by what they read and what a failure changes. The detailed inventory
and time for each is on the [second page](skeptical_review_codex.md).

| Input and harm | Count | Examples |
| --- | ---: | --- |
| Mod source, assets and durable game records. Protect saved state, settings, load order and art identity. | 10 | `selftest_canonical_saves_current.py`, `selftest_static_game_state.py`, `selftest_settings_screens.py`, `selftest_standin_shadowed.py`, `selftest_drawn_art_ruled.py`, launch gate, fauna, full list, biome twins and Alpha census |
| Pipeline callers, files, modes and budgets. Protect launch, resource accounting and decisions on missing evidence. | 8 | Exec bits, entrypoint inventory, live settings tests, two time budget entries, call deadlines, failure counters and could-not-look |
| Live evidence, stage records and generated views. Protect restored settings, valid chains and evidence attribution. | 6 | Restore, mod ledger, scene size, visit folder, live-proof wrapper and chain rows |
| Names, paths and instructions. Keep retired names and bad directions out of active use. | 8 | Game and seat names, retired era and word, path seam, data roots, FuelSnows and Designer packet clauses |

There are 349 pipeline registrations, 238 with explicit inputs and eight with `any_change`. Two extra named live
exclusions are absent from the roster. Two pipeline rows are entirely advisory and three mix form and behaviour. The
second page assigns the roster to six classes by the tool or workflow exercised. Read boundaries cross these
classes: `maturation_dispatch` exercises launching and controls, and a changed `settings_source.py` can reach tests
in all six. The class name never licenses a skip.

- **Same promise and same executable.** `selftest_time_budget_lint.py` is both a whole-tree and a pipeline row. In
  all eight successful wide samples the same script ran in both phases, and `time_budget_lint.py` ran as a third
  entry. Its `t_the_tree` and the CLI call `scan` and `judge` over the budget corpus, one using `settings_path`; the
  selftest also checks witness fixtures, class counts and scan visibility. Keep both verdicts and fixture coverage
  while doing one real scan. Keep the union of selection inputs and each input view until equivalence has been
  established. Past red on `lane_sweep.py` at `87693986ee0` is the concrete failure to preserve. It came through
  `land.sh`, then affected other publishes until `d83dde44ab3`.
- **Cost far above the decision on the common input.** The retired-word scan took 16.98 s median across 21
  invocations. On a code or role edit that introduces an active retired name, one immediate advisory is useful. On
  broad ordinary source changes its cost is high for a wording-only verdict. Its historic 204 pre-rename matches
  included live unit, settings and status paths (`178a7ed3efc`). The word check and era check share some candidates
  but differ in exceptions and in which active names, paths and readers they guard. Keep their rules. Share tracked
  text enumeration or check only proven changed inputs while preserving file moves, exceptions and whole-tree
  fallback. No gain from moving that scan to an unreliable timer is counted.
- **An assertion that no later change in the month could make red.**
  `selftest_liveproofs_wrappers_ruling.py:t_ruling_on_head` only asks whether `612416958f` is an ancestor of HEAD.
  That commit is from Nov 3 at 10:33 PST. Every following first-parent main commit in the month descends from it. A
  replay on that main establishes the same fact, including on a reverted patch. This one subcheck can be retired
  from ordinary publication with the commit as its record. A broken Git store or a rewritten main could fail the
  query. A rewritten main is outside the current no-force workflow. The same script's proof wrapper, ledger and
  malformed-line checks can still go red. Similarly, the frozen scan subcase of the biome twins check reads a dated
  JSON record, while its live definition and hash census still earns a run. Zero recorded catches for a whole
  executable is weaker than either argument.
- **Faster evidence for the same promise.** `t_the_tree` can consume the real-scan result instead of doing a third
  scan. For more substantial savings, `selftest_door_reads.py` has dozens of separate child probes, including named
  Git reads, opaque Git reads and Python children that do and do not install the hook. Keep the real child and
  publish fixtures that distinguish those behaviours. Use small isolated fixtures and reuse immutable base setup
  within that suite where the same real child can observe the same contents. A putative pure mock would miss the
  real listing-versus-subtree failure fixed in the delta work. The Dev/Door settings pair likewise overlaps on five
  evidence cases about live settings, but `selftest_tests_read_no_live_settings.py` also audits dormant literal
  reads and `selftest_live_read_guard.py` covers runtime load, account and bridge seams. Neither replaces the other.
  The repeated fixture mechanics are a target. The separate claims stay.

## 3. Parallel publication designs

The current door already runs checks from different publishers concurrently and serializes same-host final pushes. A
publish worker can outlive its caller. The issue is capacity and when evidence becomes available for the tree that
advances main.

| Design | How it would run here | What can break and what catches it |
| --- | --- | --- |
| Land first with automatic revert or repair alarm | Keep push hooks, record the landed sha, and run its current affected set after the push. Use comparable-red handling and the existing publish incident for a repeat red. Issue forward repair or revert through the ordinary door. | `19836b38c778` landed a restore ahead of its settings prerequisite and was reverted by `56628993a6b` after 8m39s. A launcher can consume a half-installed settings migration in that interval. A late revert may conflict, remove a follow-up's dependency, or fail to undo an external act. The alarm finds the red after exposure. This design fails the red-main constraint for behaviour. |
| Merge queue with check union and bisection | Submit explicit commits to a candidate ref, replay in order, run the union and compare with the same base, then push the checked candidate once. The queue owns the retry on moved main. A red batch is held; recheck prefixes or split subsets and check the new combined tree before sending it. | A final-head-only batch can mask a broken prefix. A failure can also require two individually green commits, so ordinary bisection can miss the pair. Publishing all prefix commits exposes their SHAs to history readers. Squashing avoids those reachable prefixes but changes maker, ledger, receipt and closing semantics. Keep commit identity and attest the relevant prefixes, or prove the use of a batch tip is sufficient for these readers. Both take away part of the saving. Never put tiny landings behind a wide batch. |
| Other machine or second checkout | Queue the committed patch and explicit paths to the existing Linux publishing route for Work Desktop submissions. Use a private worker checkout, run the existing door and return its real receipt. Author can continue in another checkout. Compare SteveDesktop capacity and Archmagi capacity with the same tests and platform inputs. | Six tests fail on macOS because they depend on Linux or local absolute paths. Mac positives or skips cannot replace them. A receipt without the code bytes falsely accepted the flag-only landing `bbae8720c1d` for the `pipeline-o17` batches. A genuine Linux check and commit-ancestry reading catch that case. SteveDesktop's one-tree and disk conditions can move the bottleneck. Same-host extra trees still compete for the existing check slots. |
| Per-area lanes | Derive areas from declared and observed reads. Isolate disjoint candidates and let shared dependencies fall back to the existing common lane. A disjoint declaration has to cover selection, fixture inputs, renames and generated, cross-area data. The one remote ref still moves serially. | `list_dispatch.json` is fleet data and the kind-bundle test should use a fixture, yet one bad row selected it and fell foul of `selftest_publish_one_setting_selects_few.py` (`c506cbed133`). The proper shard is the read set, which often crosses owners' areas. An art PNG and a separate PawnKindDef edit can together draw a wrong alternate. A joint replay with the same art evidence catches it. A lane based on folder of the edit alone misses it. The independent lane already serves many genuinely narrow changes. |

## 4. Other publication models, first week and failure limit

| Paradigm | First week and build cost | Failure it does not survive |
| --- | --- | --- |
| **Timer on origin/main.** Move current checks from the synchronous door to scheduled committed-head work. | Large for substantive coverage: verify which service runs, bind the original delta to the exact checked sha, and exercise the current incident and forward repair paths on temporary remotes. The existing refresh is a partial scheduled check, and the older nightly wrapper skips when there is no finished-mod scope. Some rule prose says the pipeline set is excluded (`nightly: false`), while current `run_selftests.py --nightly` calls `nightly_door_checks`, which assembles pipeline rows without consulting that flag. Confirm live execution and CPU cost before relying on either reading. At best a daily timer has almost a day of detection delay before its own queue and test time. The five-minute refresh has neither a guaranteed five-minute detection time nor coverage of all changes. | A red slips through between timer samples and can be hidden by a later commit or trigger work before the alarm. The refresh itself just spent 23 wall minutes and stopped partway. |
| **Carry evidence with the run.** Work on a committed candidate and carry existing check results and inputs to the door. | Medium for one deterministic suite, large for general use. In week one compare recorded verdicts on a Linux candidate to the same verdict in a fresh publish tree. Use the existing door runner, environment and base comparison and keep explicit paths, checker and input identities. `door_reads.py` provides input evidence and `tweak.py` shows a narrow receipt. If the evidence does not decide for the replay or its environment, execute the existing check on the current candidate. | `selftest_door_reads.py` explicitly checks that a record from different code does not decide. If a changed fixture steers into a new branch or an opaque child reads unexpected bytes, a cached green can be wrong. A matching patch ID or author-reported PASS cannot carry the larger proof. A rapidly advancing main makes many receipts inapplicable. |
| **Last known green for launches.** Have a candidate head and a ref to a checked head read by launches. | Large. In week one inventory `role_launch`, `list_dispatch`, mirror, deploy, close and read-only run consumers of main, using bare remotes for the two-ref exercise. The rules already pin a live trial to selected bytes. The ref could provide similar isolation for adopters. Advancing launch visibility now depends on ref coordination, not fewer CPU cycles. If main is the candidate ref the red-main metric has already worsened. If main is the green ref, this is a candidate merge queue with another name. | A dispatcher can check out green code while reading a newer ledger, settings copy, DLL pair or deployed tree. An unchecked origin edit with a control effect can take effect through a consumer that missed the ref change. A mixed-era migration is an example. |

## 5. Ranked decisions

Savings below are opportunities against the readings in §1. Where a CPU value is shown as a scenario, it assumes one
busy processor for the eliminated elapsed work. Measure descendant CPU before treating it as a saving. Parallel
overlap means elapsed savings can be smaller, and a reduction in queue wait can be larger. Acceptance refers to
replaying current checks and recorded cases for a later implementation decision. These proposals add no publication
bar.

1. **Consolidate the budget evidence (small).** Collapse the duplicate registration and share one real budget scan
   and verdict across the two entry points. Keep synthetic tight, untethered, blind and lowered-budget cases, both
   input views where they differ, and existing advisories. The eight wide records paid about **20–23 single-check
   seconds** for the redundant selftest and separate scan, or **0–0.4 min wall** at a quiet-to-serial line before
   effects on queueing (ESTIMATE). One-core scenario **0.3–0.4 processor-minutes** per affected wide landing. A
   small publish running both whole-tree entries could save about 0–0.2 min wall, with the second scan about 0.17
   processor-minutes in that scenario. Files: `selftest_time_budget_lint.py`, `time_budget_lint.py`, its pipeline
   row and `publish_tree_checks.json`. Replay `87693986ee0` and the existing fixture cases, fixture-vs-live settings
   and one-list-only inputs, and compare the original diagnostics. Undo by restoring the two entries and their
   original commands.
2. **Reduce cost of the expensive fixture suites and their opaque reads (medium).** Start with
   `selftest_door_reads.py`, `selftest_treecheck_slots.py` and `selftest_publish_delta.py`. Identify duplicate
   fixture builds, keep real fork/lock and check-tree cases, and use isolated fixtures when a child reads only
   fixture data. Preserve the runtime read hook's unknown answer for genuine whole-checkout reads. Measured medians
   sum to 325.79 s for one run of each. A 25% cut gives **1.36 summed test minutes**, or **0–1.36 wall min** per
   wide landing that selects all three before queue effects. One-core scenario **1.36 processor-minutes**. Small
   gain UNMEASURED and zero where the three are untouched. The eight wide successes reported 9–45 opaque selections
   each, but the portion these files can resolve is UNMEASURED. Changes stay within the named test files, their
   existing fixture helpers, and the applicable input rows. Replay real killed holders, lost listings, directory
   additions, and red comparison fixtures with old and new runners. Restore the original fixture setup if any
   evidence disappears.
3. **Make the existing refresh earn its processor time (small measurement, medium if the implementation needs a
   change).** Use its journal, reading and the existing door timings over comparable landings. Follow a fresh record
   through its first safe skips, hub invalidation and next refresh. Improve reuse first by keeping the existing
   once-per-run landing discipline and letting the door's own successful records be reused on matching code.
   Consider directing the existing refresh toward records whose recent reuse and cost justify a batch, still
   stopping at the same load reading. Files for a change would be `door_reads_refresh.py` and its existing service
   or timer if the measurement warrants it. The historical upper opportunity is about **16 min pipeline wall**
   before queue effects (144 of ~220 tests), with typical small direct savings **0 min**. Net processor-minutes and
   current wall effect are **UNMEASURED**. The 02:06 run cost 34.95 processor-minutes. If a refresh and one later
   door would each run the same test once, combined CPU saving is roughly zero before extra checkout cost. Require a
   useful skip before the next invalidation and compare net CPU over the same number of landings. Keep stale and
   opaque fallback. Undo any changed ordering or placement by restoring the current refresh. The completed ticket
   already built the lane, timer and footer.
4. **Run the ordinary Linux door on another host for Mac submissions (medium).** Start from
   `outside_review_lander.py`, `publish_job.py`, the SteveDesktop WSL route in `run_host.py` and its host room
   policy. A private Linux checkout performs the same publication and confirms its result. The author's wait can
   overlap work today. The possible time to main saved is the present handoff and queue time minus the remote queue
   and transfer time, all **UNMEASURED** for a like-for-like cohort. Fleet processor saving is **0** if it just
   moves the tests, with additional remote overhead UNMEASURED. For scale, the Archmagi sample spent 17.6 median
   minutes on wide admission alone. Verify an actual Mac-stopped branch, an intervening origin move and a remote
   worker loss with no false PUBLISHED receipt. Restore the Archmagi branch lander on failover. Avoid a second
   same-host checkout as a promise of new capacity.
5. **Area lanes (large, defer).** Files: `publish.py`, `treecheck_slots.py` and the existing read and list inputs.
   At most recover the avoided wait for a truly independent *wide* change (17.6 median sample minutes as a
   reference, actual savings UNMEASURED). CPU saving is **0** from routing alone. Keep the common per-check
   resources and existing red decision, and replay a Def/PNG pair and a shared fixture update. Restore common
   scheduling if dependency coverage or elapsed time fails. Most small work is already independent. The independent
   lane's anti-starvation effect came from a separate checkout, while the check line still schedules the CPU.
6. **Batch queue (large, defer).** Files: `publish_job.py`, `publish.py`, `land_door.py`, and receipt and retry
   consumers. Two similar wide landings could share up to one old single-job pipeline phase, roughly **24 min wall
   of work** or **24 processor-minutes** under the historical single-busy-core scenario. Per-landing wall savings,
   pass frequency, base turnover and bisection overhead are UNMEASURED. Replay an overlapping second edit, a bad
   prefix masked by a later commit and two individually green edits whose union is red. A usable design must
   preserve the evidence for the versions consumers can use. Undo by draining unpushed submissions back through
   ordinary `./publish`.
7. **Reuse author evidence for one bounded deterministic check (medium, defer).** Files: `publish.py`,
   `door_reads.py` and the producer in `run_selftests.py`. A 135 s check such as `selftest_door_reads.py` sets the
   scale of one prospective reuse, **0–2.25 min** wall and up to **2.25 processor-minutes** under the one-core
   scenario if the author already pays for it. That test itself contains opaque cases, and a genuinely eligible
   representative and hit rate are UNMEASURED. Preserve the existing verdict and base comparison on the same inputs,
   and rerun on a changed or unreadable input. Demonstrate a valid receipt and its invalidation on a moved base,
   changed fixture and host mismatch. Undo by ignoring receipts and running the original selected checks.
8. **Land first or replace the door with a timer (large, reject for behaviour).** Files would include `publish.py`,
   `nightly_scope.py`, `run_selftests.py`, the timer units and incident / repair consumers. The apparent win is most
   of the measured **8.95 small / 43.77 wide** median door minutes, minus fetch and push. Processor saving is **0**
   for the same work plus extra repair or timer work. Test against `19836b38c778`, the real C# static-state refusals
   and an origin advance during revert. Main would already be red when any of those tests decides. Undo by restoring
   the synchronous check path and repairing main forward.
9. **Last known green ref (large, reject as a separate launch paradigm).** Files would include `role_launch.py`,
   `list_dispatch.py`, `mirror.py`, `deploy_custom_mods.py`, publication and close readers. It could advance a
   candidate early but time to green main is **UNMEASURED** with **0 inherent CPU saving**. Replay a newer ledger or
   DLL input paired with older code. Restore the single checked ref for launch and reconcile pending candidates. Use
   the ordinary candidate queue model if main must remain green.

Items 1 and 2 can run together. Item 3 competes with item 7 for the same cache hit and their savings cannot be
added. Item 4 can host item 3 or item 6, but offloading the same check does not remove its processor cost. At this
scale, per-area queues and one shared batch queue compete to own admission. Land-first main and checked main are
exclusive policies. No estimate in this ranking assumes the already landed small lane will save its old wait a
second time.
