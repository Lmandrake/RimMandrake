# BOUNDARY: the scene verdict ledger (scene_verdicts.py), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/scene_verdicts.py`, and its use in `maturation.py` (`read_ingame_exit`,
`_ledger_relation`). Item `RIMMANDRAKE_BUILD_SCENE_VERDICT_LEDGER_RECEIPT_IS_NOT_VERDICT`. Design: Bridge v2 decision 12
(`design/specs/2026-11-23-bridge-v2/05_build_design.md`). The rules of kinds A, B and C are `live_kinds.py`'s
(`design/specs/2026-11-23-live-kinds-exit-reader/boundary.md`): this module decides which runs are samples that may count
for a bar and hands only those to `live_kinds.reading`. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_scene_verdicts.py`, which also plants a fault in each part of the ledger and sees a test
go red.

Words: a **run line** is one run of a scene, copied from its receipt. A **class line** classes or re-judges a run line that
is already there. The **claim** is the hash of the scene's plan. A **sample** is a run line that is not a replay and whose
receipt is not seen before. A **cluster** is a set of side-by-side copies with one `cluster` id.

## ACCEPTS (the only inputs this is built for)

- **a-ledger.** `design/concepts/<Mod>/version/scene_runs.jsonl`, one JSON object a line, appended only.
- **a-run-line.** `rec: run`, with `run`, `scene` (the test table's check id), `claim`, `build` (the mod sha), `outcome`
  (one of the seven) and `receipt` (the receipt's hash). The receipt's marks: `overlay` (`none` or the stamp), `tainted`
  (bool), `arm` (`reference`, or another arm with `compared`), `build_kind` (`RELEASE` or `PROOF`), `map_kind`. Optional:
  `cluster`, `replay_of`, `forbidden`, `spoiled_by`, `serious`, `symptom`, `hunt` (`what`, `why_it_matters`,
  `next_step`, `cost`).
- **a-class-line.** `rec: class`, with `run`, `outcome`, `why` (six words at least), `by`, `how` (`classed` or
  `rejudged`), and `spoiled_by` for an ENVIRONMENT FAULT.
- **a-test.** The test table's spec of the check: `test_kind`, `tag_evidence`, `budget`, `x_of_y`, `map_kinds` (the
  map kinds that the bar accepts; absent is `settlement`), `claim_overlay` (the name of the settings overlay that the
  check's claim is about, for a settings bar; absent: none), and `command` (a `scene.py accept <script>` command names the
  scene whose runs the ledger holds for the check).

## DOES NOT SURVIVE (not promised)

- A ledger edited by hand in place: the history is what the file holds.
- Two writers that append the same run id at the same moment: `flock` orders them, and the second is not refused.
- **An earlier overlay in the process of a claimed-overlay run.** The run's own overlay sets the taint mark, so an
  overlay written earlier in the same game process is not told apart from it: run a settings check in a fresh process.
- **One member of a dense scenario.** A run line is one run of a script; a dense scenario runs several checks, and one
  member's failure holds the check of every member of that run.
- **A run line whose receipt lacks a mark.** `scene_judge.ledger_append` copies the marks from the `s.run` receipt, which
  `scene.py` writes from what the session measured (`design/specs/2026-11-23-scene-library/boundary.md`,
  a-run-receipt-carries-the-marks-it-measured). A mark that nothing measured stays absent and the line counts for no bar;
  `compared` is written only by a comparison. Lines written before the marks (to 2026-12-04) carry none.

## PROMISES (each one is owed a test of the same name)

- **kind-a-one-success-passes.** One counted SUCCESS of a kind A scene reads PASS.
- **kind-a-one-mod-failure-fails.** One counted MOD FAILURE of a kind A scene reads FAIL, and a later SUCCESS on the same
  claim and build does not hide it. A run with a forbidden effect is a MOD FAILURE, whatever its outcome word.
- **kind-b-one-success-passes.** One counted SUCCESS of a kind B scene reads PASS.
- **kind-b-mod-failure-blocks-the-pass.** A MOD FAILURE on the same claim and build makes a kind B scene FAIL.
- **kind-b-unresolved-blocks-the-pass.** An UNRESOLVED run on the same claim and build holds a kind B pass (HELD).
- **spent-budget-is-inconclusive.** A kind B budget spent with no SUCCESS reads INCONCLUSIVE; our own faults (APPARATUS
  FAULT, COULD NOT LOOK) spend no trial.
- **x-of-y-short-is-held-for-the-conductor.** A scene that ends short of its X of Y reads SHORT, held for the Conductor's
  call (`shortfall.py`); X successes read PASS.
- **unresolved-holds-until-classed.** An UNRESOLVED run holds the pass until a class line with a why of six words or more
  classes it.
- **reclassification-keeps-the-history.** A class line is added; the run line stays as it was written, and the run shows
  every outcome in order.
- **a-replay-is-not-a-sample.** A run with `replay_of`, or a receipt hash seen before on any claim, counts as no sample.
- **a-cluster-counts-as-one.** A cluster is one sample. Each copy is read as `live_kinds` reads it (a forbidden effect
  is a MOD FAILURE; an ENVIRONMENT FAULT without `spoiled_by` is UNRESOLVED). The cluster reads MOD FAILURE if any copy
  does, then UNRESOLVED, then SUCCESS.
- **a-stamped-run-reads-tuned.** A run with an overlay stamp other than `none` reads TUNED and counts for nothing.
- **the-taint-mark-counts-for-nothing.** A run with `tainted: true`, or a taint mark that is not established, reads TUNED
  and counts for nothing, also when `overlay` reads `none`.
- **an-uncompared-arm-counts-for-nothing.** A run on an arm other than the reference counts only with `compared: true`.
- **a-proof-build-or-a-map-the-bar-refuses-counts-for-nothing.** A PROOF build, or a map kind that the test's
  `map_kinds` does not accept, counts for nothing. An empty `map_kinds` accepts no map; only an absent one defaults.
- **an-untouched-change-keeps-the-verdict.** A run on an earlier build counts only when the relation says that the
  change does not touch what the scene reads; touched and unknown count for nothing.
- **a-serious-unresolved-opens-a-hunt-notice.** A serious UNRESOLVED run, or a symptom seen on a second UNRESOLVED run,
  gives one notice with the four parts of `hunt_open.py`, the parts that are missing, and the `hunt_open.py` command.
  This module writes no log and no note.
- **exit-gives-one-hunt-notice-per-run.** When several checks run one scene, the exit gives each run's hunt notice once,
  not once per check.
- **zero-none-could-not-look-and-failed-are-four-answers.** The summary's state is NONE (no run of the scene), ZERO
  (runs, none counted), COULD NOT LOOK (the ledger cannot be read) or FAILED (the test's tag cannot be used), each with
  its own exit code and no verdict, apart from READ.
- **a-rejudged-run-shows-both-outcomes.** A re-judged run shows the first and the new outcome; the new one speaks.
- **a-line-without-identity-is-refused.** A run line without its identity, or a second run line for one run id, is
  refused by name and nothing is written.
- **a-planted-run-counts-for-nothing.** A run line whose stamps are not empty counts for no bar: a red run of `scene.py
  both-ways` (stamp `PLANTED <mutant>`) reads "NOT COUNTED: a red run", a TUNED stamp reads TUNED, any other stamp (EXPLORED)
  reads NOT COUNTED (`scene_mutants.py`, `design/specs/2026-11-23-bridge-v2/boundary.md` §MUTANTS AND SHOWN BOTH WAYS).
- **exit-reads-the-scene-its-command-runs.** The exit reads a check's runs under the scene that its command runs through
  `scene.py accept` (the script's stem, as `scene_judge.ledger_append` names the line; a dense scenario such as
  `dn_turn_north` holds several checks), never stale lines under the check's own id; a check whose command runs no
  `scene.py accept` script reads under its id. The relation of an earlier build is asked about the check's id. Measured
  2026-12-04: every Ignition check read its old solo `sc_*` lines and never its dense runs.
- **a-claimed-overlay-counts-for-its-own-check.** A check whose spec names `claim_overlay` counts a run under exactly that
  overlay. The companion stamps an overlay `<name> <12 hex of its entries>`; `claim_overlay` names the overlay (its stamp's
  name part matches), or gives the whole stamp to pin the entries. The TUNED and SAVE_DIRTY stamps and the taint mark that an overlay entry sets by construction
  (`JawaBenchDeviationCore.cs`) do not refuse it. Any other stamp, another overlay, no overlay, or the same run on a check
  that claims no overlay counts for nothing. Before it, a settings bar's live run (every switch off by its session
  overlay) could never count.
- **exit-holds-a-pass-the-ledger-refuses.** The Stage 6 exit keeps a check's `pass` only when the ledger has no line for
  its scene or reads PASS. A tuned or tainted run gives `spoiled`, an UNRESOLVED run `unresolved`, and the exit is not
  met. A check with no ledger line is not touched.
- **exit-reads-a-repaired-scene-at-its-repair-commit.** A check whose last row reruns a repaired check or scene (the
  row's `repair` names its commit; the row keeps the deployed build's `mod_sha`) is read in the ledger at the repair
  commit (`maturation.ledger_build`): the rerun on the repaired scene counts, and a run that the repair made wrong reads
  OTHER BUILD. Measured 2026-12-05 (Ignition visit 3): sc_breathing's rerun at bc6367fed8d read OTHER BUILD against
  mod_sha d51d4b67e6e, and the exit read NO VALID RUN.
- **visit-plan-reowes-a-check-the-ledger-refuses.** The next visit's check list (`maturation.ingame_to_run`) puts a
  check whose scene verdict ledger refuses its earlier PASS into `to_run` (not `counted`) with the ledger's refusal as
  its reason, matching `read_ingame_exit` so the brief and exit never disagree. A clean ledger PASS, a check with no
  ledger line, and a Conductor-asserted check stay in `counted`. Measured 2026-12-13 (ExplosiveKnockback visit 3): 9
  checks read ZERO in the ledger and were refused by the exit while `ingame_to_run` kept them in `counted` and omitted
  them from the visit brief.

## LIMITS

- None. The module reads one file and runs no command.

Later lists beside this page: `polish.md`.
