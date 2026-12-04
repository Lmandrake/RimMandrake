# Cut the cost of the publish gate: the merged plan after the review (2026-12-03, 5:45 PM PST)

Item `RIMMANDRAKE_CUT_PUBLISH_GATE_COST_NOW_THREE_PLANS_CODEX_REVIEW`. Inputs: `00-problem.md` (measurements),
`01-design.md` (the three possibilities, by the Conductor on Fable 5.2 at high effort), `02a-gpt-blind.md` (Codex,
before it saw the design), `02-gpt.md` (Codex's critique of the design). The re-measure is in this page, part 2.

## 1. The three possibilities after the review

Provenance marks: [D] the design, [B] Codex blind, [C] Codex critique, [M] re-measure.

### A. Capacity and admission: the gate gets the idle processors, and a repair always has a way in

- A1. SteveDesktop goes from one wide slot to two as a controlled trial, then three, with the check trees on the 1 TB
  disk [D]; first step on the fastest verified path, and observe finished checks per hour, memory and I/O, not only
  occupied trees [C]. Ordinary slots and the reserved recovery slot are counted apart [C].
- A2. A recovery route for a repair of the gate: its own tree, its own share of processors and memory, the push lock
  with priority, and a written procedure that works when the gate's code is the broken thing [D, widened by C]. A
  recovery claim names a recorded incident, and only one or two run at one time [C].
- A3. A publish job is pinned to the commit that was asked for; a later ask replaces a job that has not started,
  under a new identity [C corrects D's "take the newest HEAD"]. One wide job per run [D, C]. The cheap form checks run
  before the wait [D], and their evidence is tied to the candidate that lands [C].
- A4. The door's checks get a bounded share of the machine that the operating system enforces (a cgroup), in place of
  the load-average veto [C corrects D's "four slots cannot pile up"; M: one wide publish plus one batch of six tests
  drove SteveDesktop's load to 23.6 on 18 cores while processors were idle, so the load average is a poor signal].
- A5. A watchdog outside any agent run: oldest waiting job, no progress for two minutes, dead slot holder, oldest
  uncovered obligation of the tip verifier. Each has an automatic act and an explicit outcome; an unreachable machine
  reads "unknown", never "free" [B, C].
- A6. A durable publish job: `./publish` hands the pinned commit to a service and gets a receipt; the run may end; the
  service owns the landing and its follow-up [D's C3, moved here by C: it is useful without any train].

Pool that A attacks: 78.8 of 151.0 publish wall hours were waits for a wide slot [M confirmed]. A saves no processor
time. The forecast "at least 80 percent of SteveDesktop's 62.1 hours" is NOT established [C]; the trial measures it.

### B. Work elimination: the gate stays before the landing and does less

- B1. A publish pays for its own change [D; LIVE on main since 5:37 PM PST, see part 4]. Measured: median 222 to 170
  tests on the 35 widest (a count, not seconds) [M]. Its safety rests on the tip verifier, which was absent on
  SteveDesktop and mostly stopped by load on Archmagi [C]. Counterexample to test: an earlier landing reroutes a test
  to implementation B, the test has not run since, the candidate breaks B, and B1 skips the test [C].
- B1v. The tip verifier is a supervised service on both machines with guaranteed resources, immutable snapshots, a
  durable incident on a red, and a reading of the age of the oldest uncovered obligation [B, C].
- B2. Results keyed by a COMPLETE key: file bytes, and also missing files, directory listings, modes, arguments,
  environment, interpreter, platform [C corrects D: "same bytes read" is not enough; counterexample: a test that
  branches on a file that did not exist]. A lease per key so two askers share one run [B]. First slice: reuse of
  isolated whole-tree checks across one publish's own retries [B]. Shadow mode runs the would-be hits and compares.
- B3. A function-level grain is NOT safe with the fallback as written [C: source readers, generator checks, child
  processes, a syntax error in an unused body]. Cheaper first: take accidental imports of hub files out of tests and
  split the hubs [C].
- B4. Repair every check that is red at the tip (a worker is on it, part 4), and compare a candidate's red with the
  base's red by structured diagnosis, not by exit code [D, C].
- B5. A time budget exposes an expensive test; the harm that a test guards, not its seconds, decides where it runs
  [C corrects D's flat 60-second rule].

### C. Amortization: fewer verification passes than landings

- C1. A train must choose: each prefix is checked (GitLab, Zuul: little processor time saved), or only the batch tip
  is checked and the ref moves once (cheap, but a broken prefix is in history) [C: the design promised both]. The
  figure "1.1 to 2.4 cars" is not established [C].
- C2. A test moves after the landing by harm and containment, never by its duration [C].
- C4 (new). Separate publishing code from switching on state-changing behaviour: launchers, accounting and
  migrations use a verified release of code and state together [C]. This is the only safe base for checks after the
  landing. Not a fix for tonight.

## 2. Re-measure of the starred claims (the Conductor, 5:28 to 5:40 PM PST)

| claim | design said | re-measured | moved? |
|---|---|---|---|
| 3. `PUBLISH_KEPT_ROOT` moves the trees | assumed | `publish.py kept_root()` returns the variable for every kept-tree path (lines 2012, 2088, 2134); the slot gate and locks stay under `RM_ROOT`, so there is one semaphore namespace. Old trees are not moved or removed. No run yet. | firmer, not proven |
| 4. the 1 TB disk is fast enough | unmeasured | `dd` direct, 1.5 GB: 1 TB disk writes 1.1 GB/s, reads 632 MB/s; the 80 GB volume writes 320 MB/s, reads 292 MB/s; 3,000 small files with sync: 0.42 s against 0.36 s | measured: the big disk is not slower |
| one check tree is about 2.7 GB | from the 2026-11-29 note | `du`: two trees were 11 GB, so about 5.5 GB each; the 80 GB volume had 19 GB free at 5:40 PM | MOVED: a third tree does not fit over the 12 GB floor on the small volume |
| 5. `load_cap` already lowers slots when processors are short | assumed | it bounds concurrency only while the load average is over its line; under the line the count alone binds | MOVED: weaker than claimed |
| 6. B1 cuts tests | 222 to 170 (author's replay) | one live reading: the landing of B1 itself changed `publish.py`, selected 78 pipeline tests, 104 checks, 688 s, no slot wait | one datum, consistent |
| 9. reds on main | two lints | both exit 1 at `3edd5ff612`; the other five named checks are UNMEASURED at the tip (the worker reads them) | as claimed |
| 13. a running publish keeps its slot count | measured | `slots_n()` reads the process environment | confirmed |
| 0. "93 percent not touched" | from reason labels | the label order hides direct readers (`replay-2026-12-03.md`) | RETRACTED before the critique |

## 3. Reviewer findings and their status

- Confirmed by re-measure or by code: load average is a poor veto; tree size; B1 before a working verifier is the
  wrong order (the verifier state is measured: absent on SteveDesktop, stopped by load on Archmagi).
- Accepted on argument (a counterexample that can be a test): A3 pinning; B2 complete keys; B3 unsafe; C1's two
  promises; B5 by harm.
- Unverified: the outside sources (Codex opened them; the Conductor did not). Codex's verdicts on the design's list:
  shared caches, merge trains, post-landing checks with an owner, time budgets and priority queues exist as claimed,
  but each line of the design was overstated ("never twice", "one pass", "slow is a defect"). An added practice:
  enforce the inputs of a test with a sandbox, do not only observe them (Bazel).
- Disagreement that stays: the design would turn B1 on for every pipeline file and count harmful escapes; Codex keeps
  the old full selection for launch, spend, restore and migration code and what that code imports, from the start.

## 4. What is already done tonight (acts of the Conductor)

- 5:37 PM PST: B1 is on `main` (`bdc15e7372bf`). The repair had waited 105 minutes in SteveDesktop's queue; the
  Conductor landed Codex's commit through Archmagi's door in 11.5 minutes. Undo for any run:
  `PUBLISH_LEGACY_PIPELINE_SELECTION=1`.
- 5:35 PM PST: worker `rm-detached-bench-rimmandrake-repair-standing-reds-on-main-1796348013` repairs the checks that
  are red at the tip.
- 5:25 PM PST: one hand run of the tip verifier on SteveDesktop stopped at the load line after six tests and left a
  5.5 GB tree on the small volume; the Conductor removed that tree.

## 5. Recommendation and order

1. Tonight: A1 as a two-slot trial with trees on the 1 TB disk; B1v on both machines; A2 as a written, exercised
   procedure; B4. Until B1v runs, keep the old full selection for the hazardous files (decision 3).
2. Tomorrow: A3, A5, A6; the first slice of B2; the paired replay of B1 in test-seconds.
3. This week: A4; B2 with complete keys; hub imports out of tests; the slow tests by harm.
4. C1 and C2 only on evidence after A and B; C4 as its own design.

Never again, as a contract (Codex's words, adopted): ordinary load cannot take the repair's resources; an accepted
job keeps its identity and an owner after its author is gone; runnable work gets capacity or an explicit outcome;
two minutes without progress triggers a reconcile by an observer outside the runs; capacity exhaustion limits
admission instead of piling up silent waits.

## 6. Decisions for the owner

1. SteveDesktop's wide slots: the one check tree of 2026-11-29, or a two-slot trial now with trees on the 1 TB disk,
   then three. Both passes recommend the trial.
2. B1 for every pipeline file now, or the old full selection kept for launch, spend, restore and migration code until
   the tip verifier is proven on both machines. The Conductor now sides with Codex: keep it for those files.
3. A train (C1): not now. Both passes agree.

## Rulings

- Decisions 2 and 3, the owner, 2026-12-03 5:52 PM PST: "Use the cheap approach for now, immediately. No publish
  train." B1 stays on for every pipeline file, launch, spend, restore and migration code included. The full selection
  for those files is not built. Part 5, step 1, last sentence ("keep the old full selection for the hazardous files")
  does not apply. No train (C1) is built.
- Decision 1 was acted on before his answer, on his words of 5:42 PM PST ("It's not even CPU bound"): the two-slot
  trial, item `RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT`.
