# In-game acceptance (Stage 6): the four attacks read against each other, and the root

Item: `RIMMANDRAKE_READ_FOUR_GRILL_RESULTS_AGAINST_EACH_OTHER_THEN_BRING_HIM_THE_ROOT`. Written 2026-12-05, about 7 PM
PST, by a detached helper for the Conductor. Read whole once: `adversary.md`, `codex.md`, `simulation.md`,
`mutation.md`. Checked against origin/main at `1e8d081342` (6:23 PM PST 2026-12-05). No new experiment ran. Three
existing acceptance tests ran again to show what is fixed (named in Part 4).

Tags: MEASURED (a named record, run or commit), CASE (predicted with a concrete case: this input, this wrong result),
GUESS with a percent, or NONE (no case and no measurement: not significant, listed and not argued).

## The root in five lines

1. Stage 6 was used to find faults, but its instrument is a replay: scripted rows that read a few staged cells as numbers.
2. After first contact (live passes 1 to 3), the replay found no fault of the mod. Eight more passes stayed green.
3. The faults that were left lay where no row reads: in the game-side wiring outside the staged cells, and in the picture.
4. Cheap readers found each of them (a fresh read of a fix, the owner's look, an offline check), but they ran after or
   beside the pass. Ignition is one coupled simulation, so each of their fixes voided the whole pass.
5. Belief that this overturns: "a green full pass means the mod is right, and one more pass adds assurance".

## Part 1. Each attack: its main claim and the evidence under it

**The blind adversary (`adversary.md`).** The stage makes a certificate before the cheap things that change the mod are
done, and each of those changes voids the certificate. A pass is a replay, so after first contact no game minute found
a fault of the mod.
- MEASURED: 485.8 scene minutes on 2026-12-04, 0 that found a fault of the mod (77 run folders; the class of each run is
  one reader's judgment, but the count 0 holds under any reclass).
- MEASURED: 4 of 4 changes that voided a pass came from a reader that was open before the pass started (b7f57b81, the
  sky, 7621b0cb, 5893d433).
- MEASURED: void twins, 1,047 voided rows against their clean replacements, 0 verdicts changed.
- MEASURED: the relation sent back a median of 17 of 17 checks for the 39 commits that changed shipped code.
- MEASURED: the old dn_turn_north readings through the new rows: every row that existed passed with the smoke fault
  present; the new row `plume_carries_P2` reads UNMEASURED on all eight old runs.
- MEASURED: a wrong scene (stacks in the home area) caused a wrong mod change (0187fe65), its undo (b7f57b81) and one
  full extra visit.

**The Codex review (`codex.md`).** The stage spent its day to establish that its experiments were valid, and to earn
again evidence that its own bookkeeping had disqualified. The ranked causes: evidence validity depends on mutable
repository state; scenes lack an experimental contract; proof is allocated to live scenes where a kernel test would
decide; the controller admits work before it knows the result will count; numbers accept a visual bar.
- MEASURED (from the visit summaries): visit 1's first full set was discarded for a list-mate's DLL; visit 2 runs were
  stamped TUNED and EXPLORED by settings and walk work in the same process; the judge's live look could not reach a
  game until after the work.
- CASE: three scene faults with one shape: a refused sweep passes through spontaneous uncovering; a payload outside its
  exclusion rectangle; a later warning hides the first.
- CASE: `live_plan.check` accepts a scenario that runs only `sc_settings` and claims to decide `cover` (Codex ran the
  pure function; the code at `src/RimMandrake/rimflow/live_plan.py` lines 128 to 195 still reads no bar of a check).
- MEASURED: three invalid worker attempts in the game, then an offline kernel test found the real fault at once.
- Its own counter-evidence: `build_match.py` already carries rows whose inputs did not change; the afternoon candidate
  really changed; the fresh reads stopped a wrong mod change; the stage did rejudge stored readings once.

**The simulation (`simulation.md`).** Policy, not keying, is the lever: the present order (full pass, then a look, one
fix, then a rerun of what that fix voids) costs about 4.4 times the game minutes of "looks first, one batch of fixes,
one pass". Scripted passes cannot see experience faults.
- MEASURED: under the present keying, 40 of 40 Ignition commits that changed C# sent 15 to 18 checks back; the cause is
  that every check declares the shared frame (Wind.cs, RM_WindKernel.cs, Fixtures.cs, the map component, settings).
- MEASURED: the narrowest keying from scene code sends back 104 checks over 70 commits, but sent 0 for 7621b0cb, which
  changed what `sc_plumes` observes. So a narrow keying is blind on the real fault.
- SIMULATED, and checked against the records (172 scenario runs and 126.1M weighted tokens measured; 179 and 122M
  simulated): present 1228 game minutes, batch 276. The ranking holds at every swept rate. At a void share of 0.1 the
  present order still costs 340 minutes against batch 164.
- SIMULATED: batch lets 0.15 faults escape on average, present 0.02. This is the cost of batch.
- MEASURED: finding F1, an edit of a scene's own `decide()` read as untouched (0cff8e86).
- GUESS 85%: no file or member keying separates the checks of one coupled simulation.

**The mutation run (`mutation.md`).** The offline tests reach the kernels and nothing else. The game-side code
(`Source/Game/*.cs`, which decides each tick what feeds the kernels) has no offline test of its behaviour, and the
live rows read only the cells that their scenes stage.
- MEASURED: 12 of 13 faults planted only in a kernel went red offline in about 12 s each; 0 of 10 faults planted only in
  the game side went red.
- MEASURED: fault P2, one character in `Game/Air.cs`, brings the real smoke fault of 2026-12-04 back, and the whole
  offline suite stays green, the test written for that fault included (that test sets `Rise = 1` itself).
- MEASURED: `selftest_ignition_scenes.py` caught 0 of 24; it proves the scenes' `decide()` on made-up readings, so it
  guards the rows, never the mod.
- GUESS 75%, from the scene code: the 17 live rows catch about 3 of the 12 survivors (P5, W4, H1); 8 or 9 reach the
  walk. P1 MEASURED by history: two visits passed 17 of 17 with it.
- GUESS 80%: a step test over a fake grid would catch all 10 game-side plants, once the per-tick step moves out of the
  Verse-bound files.

## Part 2. Where the four agree and where they disagree

**All four agree on these points.**
- The scripted pass did not find the faults that mattered after first contact. Adversary: 0 minutes. Simulation:
  experience detect 0 of 2 across 4 passes. Mutation: P1 passed two visits. Codex: "no new mod fault" in either visit.
- The faults came from somewhere cheaper: a look, a fresh read, a kernel test.
- Each fix voided too much, because in Ignition almost every change reaches every check.
- A row that reads numbers accepted a picture that a person refused in five minutes (red sky, glowing plume).

**Disagreement 1: is the void rule the cause, or a multiplier?**
- Adversary and Codex rank "void by identity, not by readings" first or near the top.
- Simulation: with the order fixed, keying moves little (batch 276 minutes at void share 1.0, 164 at 0.1); with the
  order unfixed, even a void share of 0.1 costs 340. And a narrow keying is blind on the real fault (MEASURED).
- Codex itself: `build_match.py` already carries untouched rows; the fault is a wrong relation and mutable reference
  state, not an equality-only rule.
- Reading the evidence supports: the order is the cause; the void rule is a multiplier. The identity voids (commits not
  on origin, a list-mate's DLL, a declaration-only table edit) were real and measured, and they are now mostly fixed
  (Part 4). The coupled C# void stays, and on a coupled mod it is correct on the safe side.

**Disagreement 2: do the scenes find faults or not?**
- Adversary: 0 minutes found a fault on 2026-12-04. Its own Part 6, Codex and the simulation: live passes 1 to 3 found
  7 real faults (scene detect 0.78 for physics, 0.80 for integration, MEASURED).
- Mutation: the live rows reach about 3 of the 12 faults that offline misses.
- Reading the evidence supports: both are true at different times. Scenes find faults at first contact, inside the
  cells they stage. A repeated pass on the same code finds nothing about the mod (1,047 rows, 0 changed). A fault
  outside the staged cells, or in the picture, is never found by any number of passes.

**Disagreement 3: where should the game-side faults be found?**
- Adversary: in a "sitting" in the game, with a judge that looks at the captures.
- Mutation and Codex cause 3: offline, with the game-side step run over a fake grid. Simulation: kernel first saves
  another 41 game minutes.
- Reading the evidence supports: offline for logic, a look for the picture. Mutation's 24 plants are all plain logic
  (no rendering, no pawn AI). The two experience faults were each decided offline once named (SkyTests, c98c4c4f;
  `fire_smoke_leaves_its_own_inflow`, 7621b0cb). A look stays the only instrument that names a picture fault first.

**Disagreement 4: should Stage 6 decide visual bars?**
- Adversary: the judge's sealed look decides the experience. Codex: earlier visual resolution, but the walk keeps taste
  and gameplay; the test table puts whole fire at Stage 8.
- Reading: no measurement separates these. Both live judge looks of 2026-12-04 read REFUSE while the rows read 17 of
  17, and neither look was calibrated. The judge as a Stage 6 decider is not proven.

**Claims placed as not significant (NONE: no case, no measurement).**
- Codex, loss: "incidental discovery through repetition". The only thing a repetition found was a weak check
  (sc_breathing, 1 row in 876); no mod fault.
- Codex: "unknown dependency relations block acceptance until resolved". A prescription with no case.
- Adversary: the 23% of readings that differ between two runs are pawn ids and behaviour (GUESS 70%, unclassed).
- Simulation: owner availability, tainted-process restarts and cross-scenario breaks do not move the ranking (GUESS 70%).
- Adversary: the scenes changed in more lines than the shipped code (1,215 against 639). A count, not a defect; the
  concrete case under it is 0187fe65, which is placed above.

## Part 3. The root

Stage 6 was built as a certificate (every row green on one exact build) and was used as a fault finder. Those are two
different jobs.

A scripted pass replays chosen cells of a chosen scene and reads numbers. At first contact this finds real faults. After
that, a pass on the same code returns the same rows, so it finds nothing about the mod. It can never find a fault that
lies outside the staged cells or in the picture. For Ignition, those were the faults that were left: the smoke that
could not leave its own fire (game-side wiring and a kernel), the red sky (the picture).

The cheap readers (the fresh read of each fix, the owner's look, an offline check) found every fault after live pass 3.
On 2026-12-04 those readers ran after or beside the pass, not before it. Ignition is one coupled simulation (wind moves
smoke, smoke reaches every bar), so each of their fixes sent 15 to 17 of 17 checks back. Each fix therefore bought one
full pass of about 60 minutes. That is the 485.8 minutes with 0 faults found.

**The belief it overturns.** "A green full pass means the mod is right, and one more pass adds assurance." A pass is a
regression certificate. It says the staged behaviour did not move. It does not say that the mod is right.

The root has three parts:

- **Part A, order.** The cheap readers ran after the pass, so each of their fixes voided a pass.
- **Part B, blind instruments.** Two places have no instrument before the walk:
  - B1: the game-side wiring (`Source/Game/*.cs` in Ignition) has no offline test of its behaviour, and the live rows
    read only the staged cells;
  - B2: no instrument that counts at Stage 6 reads the picture.
- **Part C, the void is coarse.** It was a multiplier, not a cause. Some voids were on identity alone, and the relation
  sent almost everything back.

## Part 4. What is fixed on origin/main today

| part | state | commits | test that shows it (run again 2026-12-05 for this page, MEASURED) |
|---|---|---|---|
| A, order | **fixed** | 6a0084964b (the open set holds the counted pass until one batch fix run fixes it all: owed fresh reads, an unresolved early look, an open fix ticket); 237d7542de (an early-look fault starts its fix the same day; the counted pass waits for the resolve); CLAUDE.md §The test is built with the item (no change inside a live pass; one batch of repairs after it) | `src/RimMandrake/rimflow/selftest_batch_fix.py`: 18 of 18 promises hold, among them `an-owed-fresh-read-holds-the-counted-pass`, `an-unresolved-look-holds-the-counted-pass`, `an-open-fix-ticket-holds-the-counted-pass`, `road-back-from-in-game-one-fixer-takes-all`. `selftest_early_look.py`: 0 failed. In the field: Ignition visit 3 (4:05 to about 6:15 AM PST 2026-12-05) ran after the batch fix 726c61104f, one pass, one scene repair, 17 of 17, the card completed at 8:00 AM and 0.1.0 passed his walk the same day. One visit is one sample. |
| B1, game-side wiring | **open** | none. The mutation run's step-harness recommendation is on no list (its close says "for the Conductor to class") | none |
| B2, the picture | **partly fixed** | a970fd0e01 (the judge's live look reaches the game from WSL); ba57b1886b (a live look owes coverage of its evidence, not of the mod tree); 237d7542de (his early look holds the counted pass) | `selftest_report_cards.py` `t_a_live_look_cites_its_evidence_not_the_mod_tree`. The look now runs (sealed looks of 2026-12-05 09:53Z and 10:14Z). Still open: no Stage 6 exit reads a sealed look for a picture bar, and the `live_game` judge brief reads UNTESTED (`refusal_contract.status`, per `design/concepts/WreckedMachines/version/readiness.md`). Evidence that the gap is live: the six smoke faults of 2026-12-05 (36736be2b9) were found by the staging of his second look, and his second look after the pass gave the drift work (0a42cea857). No row found either. |
| C, the void | **partly fixed** | a84c6594b5 (a scene-only or declaration-only edit voids only the scenes it touches; c3c3acdd 17 to 0); 2ee64fee2f, c6606f53f9, 50a5935c20 (C# reach by member and part); the list-mate void fixed on 12-04 (25bab71a62, `RIMMANDRAKE_FIX_STALE_LIST_MATE_VOIDS_ALL_LIVE_ROWS`); ac2c236fb2 (the exit reads a repaired scene at its repair commit) | `sim/test_replay.py --strict`: PASS 5 of 5, F1 included (it was red while F1 stood). `selftest_rerun_relation.py`: 0 of 187 checks failed. Still open: a C# change in a coupled mod sends back 15 to 17 of 17 (Graffiti: a median of 31 of 31, `design/concepts/Graffiti/version/read_keys_plan.md`). No rerun compares its readings with the stored readings. |

Before the grill, one more cause of the adversary was already fixed: "first contact happens under certificate rules"
(a mod could leave Stage 3 with no game-side code). 23db798b43 (12-02 8:46 PM PST) makes the Offline build exit refuse a
mod that no game can load (`report_cards.reread_met`, clause `game_side_build`).

### The open parts: smallest fix and acceptance test

**B1, the game-side wiring has no offline test.**
- Smallest fix, for the pipeline: the Offline build card owes one mutation census of the mod's game-side files. That is
  a planted fault in each per-tick step file, run through the mod's offline selftest, with the share that goes red
  recorded on the card. A game-side step that no offline test turns red is named on the card. That names the seam for
  every mod; it does not build the step test for any mod.
- Smallest fix, for Ignition: move the per-tick step logic (which emission is flame-born, which wind a puff reads, the
  lee and wall arguments, when an inflow source ends, the hot-wall hold counter, the switch gates) out of
  `src/RimMandrake/Ignition/Source/Game/*.cs` into one kernel-side step over `IIgnitionMap`. Then a fake-grid test runs
  the same step that the game runs. This is a mod change. It goes on Ignition's next-version list, not into 0.1.0.
- Acceptance test (Ignition): `git apply design/specs/2026-12-05-in-game-acceptance-grill/mutation_faults/<ID>.diff` for
  each of P2, P5, P6, W3, W4, W6, F3, F5, H1, H3 in a copy, then `python3 src/RimMandrake/Ignition/selftest_ignition.py`
  reads red for each. Today it reads green for each (MEASURED, `mutation.md`).
- Acceptance test (pipeline census): a fixture mod whose game-side file has a fault that its offline tests miss; the
  Offline build card names that file as unguarded. A fixture where the fault goes red names nothing.

**B2, no counted reading of the picture.**
- Smallest fix: the live plan marks each bar whose sentence is about what the player sees with `look:` and a committed
  scene in `judge_look_scenes.json`. The Stage 6 exit then owes one sealed `judge_beside.py` look of that scene on the
  counted build. The rows still decide that the staged opportunity was valid. His walk still decides last.
- Precondition: the `live_game` judge brief must read CALIBRATED first. Without that, a look's refusal sends no work
  back (§A refusal carries its path to pass). That calibration is already owed under
  `RIMMANDRAKE_CALIBRATE_JUDGE_BRIEFS_THEN_BUILD_IGNITION_AT_RESET`.
- Acceptance test: a selftest fixture where a plan has one `look:` bar, its rows read 17 of 17 PASS, and no sealed look
  exists: `read_ingame_exit` reads not met and names the look. The same fixture with a sealed PASS look reads met.

**C, the coarse void on a coupled mod.**
- Smallest fix: none is worth its cost now. With Part A fixed, the simulation gives batch 276 minutes at void share 1.0
  against 164 at 0.1: one pass of about 60 minutes for each batch. A narrower file or member keying was blind on the
  real fault (MEASURED). A reading fingerprint (the adversary's proposal) needs readings that repeat, and about 23% of
  the readings differ between two runs on the same code (MEASURED); nobody showed that a stable part can be cut out.
- If the cost of a pass becomes the limit: a rerun compares the readings of its declared fields with the stored
  readings; equal readings keep every earlier verdict. Acceptance test: replay visit 1 pass B against visit 2 through
  the comparison; the fire and smoke fields read equal (adversary: 1,539 of 1,992 bit-identical).

**Placed, not part of the root: the live plan gate does not bind a scenario's checks to the bars it claims.**
- CASE (Codex): a scenario that runs only `sc_settings` and claims to decide `cover` passes `live_plan.check`.
- No plan on record was wrong this way. RARE.
- Smallest fix: `live_plan.check` refuses a scenario that names bar B when none of its checks has B in its test table
  row. Acceptance test: Codex's case reads REFUSED; the landed Ignition plan still reads OK.

## Part 5. Verdict line for readiness lists

**No open part of the root BLOCKS a mod at Stage 6.**
- Part A (the cause of the waste) is fixed on origin/main, and its test is green.
- Part C costs minutes on the safe side. It never makes a pass wrong. NOT ON PATH.
- Part B1 and Part B2 let a fault reach his early look or his walk, which exist to catch it. They do not make a Stage 6
  run void or wrong, and they cost one round to the walk and back. For the stage machinery they are NOT ON PATH.
- For a mod with game-side code (WreckedMachines, Graffiti), B1 is mod work, not pipeline work. Name the step test of
  its game-side wiring in its bundle, as Stage 3 work. Then no fault of that layer waits for the walk.
- The live-plan binding hole is RARE: there is no case on record.
- A readiness row that marks this reading BLOCKS at Stage 6 can read NOT ON PATH, with this page as its evidence.
- Two separate rows keep their own reading: the UNTESTED judge briefs (WreckedMachines row 1) are not cleared by this
  page, and B2's fix waits on them.
