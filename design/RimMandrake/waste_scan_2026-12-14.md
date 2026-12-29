# Waste scan of the pipeline and of live testing, 2026-12-14

The user's order of 2026-12-14 asks for a deep scan for thrown-away and repeated work. This page holds the
measurement. Each number says MEASURED or ESTIMATE. `unknown` means nobody measured it.

Status: complete. The readers' tables stay in `D:\ClaudeWork\scratch\waste_scan\` on SteveDesktop for 14 days.

Window: 2026-12-07 4 PM to 2026-12-14 4 PM PST (7 days), and the last 48 hours apart where it differs. Sources:
491 detached run records of both machines (`D:\ClaudeWork\rimmandrake\dispatcher\detached\*.json`, deduplicated by unit),
464 of their transcripts (`~/.claude/projects` on Archmagi and SteveDesktop), the publish door's timing logs
(`D:\ClaudeWork\logs\rimmandrake\publish_door.jsonl`, both machines), the door result cache's shadow log
(`/home/mandrake/rm/door-result-cache/shadow.jsonl`, both machines), the fresh-read store
(`D:\ClaudeWork\scratch\rimmandrake\fresh_reads`, both machines), the ledger, and ten mods' `version/` records.
Eight Sonnet readers read the live-visit transcripts of ten mods (one table each, kept in
`D:\ClaudeWork\scratch\waste_scan\mod_*.md` for 14 days). Weighted tokens are `weighted_v2`; my weighting of the
transcripts gives 902 million for the week against 903 million in the run records, so the transcript weighting is
sound. Counted once per transcript file (a continuation run can resume another run's session file), the transcripts
hold 851 million; the shares below use that base.

Scale of the week (MEASURED): 491 runs, 903 million weighted tokens, 646 run-hours of wall time, of which the model
was working 108 hours (17%). Live-testing runs (drive, visit, stage, show, port, walk, rehearse) were 176 runs, 480
million tokens (53%) and 339 run-hours. A live run spends about 1.4 million weighted tokens per wall-hour; this page
uses that rate to turn an hour of repeated live driving into tokens (ESTIMATE). An hour of pure waiting costs few
tokens: the cost of a wait is wall time and a held game, not tokens.

Words used on this page:
- `weighted_v2`: the project's token unit, input and output tokens weighted by their price.
- A visit: one in-game test pass of a mod version; its driver is the run that holds the game for it.
- `LEFT OPEN`: a run's note that it ended with work left; `left_open_continue.py` then starts the next run.
- SITE, HARNESS, MOD: the class of a non-pass. SITE is a fault of the staged map, HARNESS a fault of the test code,
  MOD a fault of the mod.
- `TUNED`, `EXPLORED`: stamps on a scene run that was changed by hand or run by `scene.py explore`; such a run counts
  for no bar.
- The test lane (testq): a program that runs owed scenes on a free game between agent runs.
- A judge loop's end: `validated` (the look decided), `real_stop` (a stop that the loop cannot pass), `circle` (the
  loop came back to a state it had seen and needs the Conductor), `wait` (no machine or slot was free).
- REFUSE, BAR FLAWED, LATER STAGE, COULD NOT LOOK: a judge's verdicts. The bar fails; the bar itself is wrong; a later
  stage decides it; the judge could not see enough to decide.

## Ranked findings

Ranked by weighted tokens lost in the week. Rows may overlap: row 3's continuation runs include some of row 8's
duplicate drivers, and row 9's extra loads come partly from row 2's loaded-DLL check and row 1's rehearsals. Only the
DirectSun range reruns were taken out of row 7.
An hour of repeated live driving is priced at 1.4 million tokens (ESTIMATE, from the scale paragraph above). Code
lines are cited at `03bf4b5de7`. The identical re-runs at the publish door (3,714 runs, 1.1 check-hours, no tokens)
are not a finding: see the cleared kinds.

| # | finding | count in the week | tokens lost (week) | wall time lost | cause | smallest change that ends it |
|---|---|---|---|---|---|---|
| 1 | The whole-range rehearsal ended at its first fault, and any edit made the whole range stale. **Mostly repaired during the week**: since `c7e479e279` (12-13 5:36 PM) a failing scene is recorded and the rehearsal goes on; since `153c50a515` (12-14 3:53 PM) the saved test maps stand | LeaningScrub 61 attempts; WreckedMachines at least 27 rehearsals; DirectSun about 12 | up to about 78 million (ESTIMATE: WreckedMachines' whole port item 31.4 million, which ended REFUSED; DirectSun about 18 hours and LeaningScrub about 15 hours of driving at 1.4 million an hour) | DirectSun about 18 h and LeaningScrub about 15 h of driving; WreckedMachines' port chain held 40 h of wall | before the repairs: `scene_range.py` `rehearse` stopped at the first fault, and one range fingerprint covered every scene. Still today: a range that is not quiet ends the rehearsal for every scene ("One interferer anywhere ... refuses the whole range, so all 80 checks wait", LeaningScrub study), and a lost game or map (`Poisoned`) ends it | let a map that is not quiet fail only the scenes staged on it (the LeaningScrub study's route c). The WreckedMachines reader's merge of `--scene` readings is its own inference, not tested |
| 2 | Judge loops ended on faults of the pipeline, not of the mod | 154 loops, 2 ended `validated`; 18 ended on a pipeline fault | 45.1 million (MEASURED `spend_tokens` of those 18 loops); 14.4 million of it (3 loops that lost a bridge reply) is repaired by `c62f6d746a` (12-11 1:31 PM); **30.7 million still open**. How much of it bought looks that still stand is unknown | part of 19 h of caller wall for all judge calls | `judge_beside.py` `run_judge_loop` stops when the loaded DLL is not the committed build (7 loops, 12.3 million), on a malformed verdict (6.6 million), when a repair must publish from its assigned clone (4.7 million), when the look prompt is over the size guard (3.6 million), when a fixer's lease holds the builder's publish (3.5 million) | before a loop starts, check the loaded build against the commit and the packet against the size guard: both are known before the first look |
| 3 | Context re-read by a run that continues another run's work | 62 continuation runs | 13.7 million (MEASURED) | 6 h before first acts | runs end with work left on a stop order, a full context, both games held or a duplicate launch (section 2) | fewer such ends (rows 7 and 10) |
| 4 | Runs started only to repair a pipeline fault or refresh a page | FlowWorks 4, WreckedMachines 8, ExplosiveKnockback 2, Ignition 4, UtilityCreatures 1 | 11.7 million (MEASURED) | about 6 h | gates that name their own repair still start an agent run (Ignition: "the gate names its own repair (reread ... update build_state.md)") | a gate that can name its repair runs it as a program (`CLAUDE.md` §Wrap-up is a script) |
| 5 | Known fixes handed to a new run because a rule bars the filer | about 65 a week (14 of 46 sampled) | about 11 million (ESTIMATE, at about 170,000 tokens per new run's first act) | unknown | the Conductor writes no code (4 of 14); briefs that forbid code, a game or the bridge (4); independence rules (2); the user's hold (2); the Designer makes no code (1); a unit outside the run (1) | none for the independence rules and the user's hold, which guard a named harm; the others are rules of the user's design |
| 6 | Walk saves staged again and again | FlowWorks at least 17, ExplosiveKnockback at least 12, Ignition 12 NOT READY, GimmeSomeSlack 5, UtilityCreatures 5 | about 10 million (ESTIMATE, about 7 h) | about 7 h | a tuned setting taints the game process and `walk_twins.py` refuses a tuned save; one failing walk member fails the whole rebuild | `scene.py accept` restores the settings and clears the taint; a failed walk member fails its station only |
| 7 | Scene batches run again on unchanged inputs (outside the range rehearsal) | Pyrelands, ExplosiveKnockback, FlowWorks, GimmeSomeSlack | about 9 million (ESTIMATE, about 6.5 h) | about 6.5 h | files outside the mod's code (`walk_build.py`, selftests) counted as changed (ExplosiveKnockback reader); a pass run again on the same build (Pyrelands, GimmeSomeSlack); a builder pass and a lane pass on one mod sha (FlowWorks, repaired by `3ba28684ea`) | `build_match.py` lists only the checks whose declared reads the change touched before a pass starts, and a driver runs only those |
| 8 | Two runs drive one visit, or a launch is killed as a duplicate | Pyrelands 2, DirectSun 1, ExplosiveKnockback 1, WreckedMachines 1; 4 runs killed for a Conductor launch error | about 7 million (ESTIMATE; the killed runs' tokens are unknown) | at least 4 h | the visit's driver is decided in several places (the Maturation tick, the Conductor, `left_open_continue.py`), and the ledger lease on the visit is checked only after the run starts | one decider of a visit's driver, read before the launch |
| 9 | Game loads beyond the needed | about 120 loads against about 70 needed | about 5 million (ESTIMATE) | about 3 h | restart gates (`WRONG_BUILD`, the deployed payload against HEAD, defs that load only at game start) and other runs taking the game | row 2's pre-check of the loaded build; row 10 |
| 10 | Waits for a held game | at least 272 waits in 89 runs | small in tokens (a wait costs few); unknown | at least 39 h (MEASURED lower bound) | `game_lock.py` has no wait or queue verb; each run polls its own way and a released game goes to whoever polls first | `game_lock.py wait --any` with a first-come queue |
| 11 | The publish before a scene may run again | about 196 retries | small | about 6 h | `scene.py accept` refuses an unpublished commit (`scene.py:1481`, `:1492`, `:1499` at `03bf4b5de7`): a real danger | none needed; the pause is cheap |
| 12 | The offline C# gate runs while a held game waits | GimmeSomeSlack 5 runs | small | about 64 min | `proof_all` runs the gate first | run the gate before taking the game |

## Kinds of waste that the evidence cleared

- **The publish door re-running untouched tests (with a blind spot).** The median publish selects 0 tests; the door's own result cache
  found 3,714 identical re-runs in the week, 1.1 check-hours (section 1). The waste found on 2026-12-02 (about 220 tests per wide publish, about 14 of them touched) is gone. The blind spot:
  21,136 runs the cache could not judge.
- **Prompt cache thrown away by long waits.** 18 cache re-writes after a miss in the week, 4.6 million tokens; the
  55-minute cap of `waitalive.py` works (section 2).
- **Workers filing tickets for fixes they could do themselves.** 2 of 46 sampled tickets (section 3).
- **The fear that a run never fixes a test and retries it in the same game and context: not so.** Fix-and-retry in
  the same game happens about 196 times in 254 (section 5); the pause is one publish of about 2 minutes, which guards a
  real harm.
- **The fear that one failing scene stops the rest of a plain batch: not so.** The drivers' loops over the scenes of a batch go on (section 6). The
  range rehearsal was the exception until 2026-12-13 (finding 1).
- **Making a clone for each run.** 2.3 hours in the week, median 23 s (section 7).

## Not measured

- The tokens of Codex and Gemini runs (fresh readers, some fixers): they are not in `weighted_v2`.
- The tokens of the 14 killed runs: their records keep no session id.
- The cost of the nightly full set.
- How many judge tokens bought looks that still stand; whether each judge REFUSE named a real flaw.
- Records written that nobody reads: not scanned.
- Whether fresh reads are worth their cost: 717 of 742 reads (97%) returned FIX or TEST GAP; on SteveDesktop 344 of
  369 led to a repair commit, Archmagi's 373 were not checked, and whether the TEST GAP repairs guard a real harm is
  not measured. UNDECIDED.
- At Archmagi's publish door, how many test runs were selected only because the test lists a folder or the whole
  tree (measured on SteveDesktop only, section 1).

## 1. Passed checks run again untouched

**At `./publish`: mostly cleared, with a blind spot.**
- 8,941 publishes in the week (Archmagi 5,656, SteveDesktop 3,285), 220 publish-hours of wall time in all
  (median 44 s on Archmagi, 71 s on SteveDesktop). The publishes ran 55,913 pipeline-test runs and 28,907 tree-check runs,
  153 check-hours of processor time (MEASURED, `publish_door.jsonl`).
- The door now selects only touched tests: the median publish selects 0 pipeline tests, the mean 22 to 31, and it
  defers the rest to the nightly (MEASURED). The waste found on 2026-12-02
  (`design/specs/2026-12-02-publish-wait-measured/measurement.md`: about 220 tests per wide publish, about 14 of
  them touched) is gone.
- The door result cache in shadow mode (`src/RimMandrake/Utils/door_result_cache.py`, default
  `RM_DOOR_CACHE_MODE=shadow`) re-ran 3,714 checks whose complete inputs matched a stored green and got the same
  verdict, and 23 times it disagreed (13 changed probes or folders, 10 runs with no verdict). The 3,714 identical
  re-runs cost about 1.1 check-hours in the week (MEASURED). These 3,714 runs are a lower bound of "a passed check run again
  untouched": the cache cannot judge the runs in the next bullet.
- What the cache cannot see: 21,136 check runs were uncacheable (a `git` child it cannot trace, or reads under
  `/mnt/c` and `/mnt/d`). For those, how many were untouched re-runs is unknown.
- Small residue: on SteveDesktop, 1,373 test runs (about 5 hours) were selected only by a coarse relation: the test
  lists a folder that gained a file, or runs `git ls-files` on the whole tree (MEASURED). Archmagi's split is not
  measured.

**At the live stages: not cleared.** The readers found scene runs repeated on a build whose inputs were the same, or
whose change could not reach the scene (counts and minutes from each mod's `in_game/visit_*/rows.jsonl`,
`scene_runs.jsonl` and transcripts):
- DirectSun: about 9 hours of whole-range reruns where 4 of 5 scenes had not changed; a commit of two attribute lines
  (`7818ec4a73`) made all 18 rows stale (about 4 hours); a stale range fingerprint after a publish voided about 5
  hours of visits (ESTIMATE from MEASURED counts). Cause, for most of the week: a rehearsal ended at
  its first fault, and one range fingerprint made every scene's rows stale after any edit. Since `c7e479e279`
  (2026-12-13 5:36 PM) the rehearsal goes on past a failing scene, per-scene fingerprints exist (`a44ed666ff`), and
  since `153c50a515` (2026-12-14 3:53 PM, a separate run) the saved test maps stand; the stale message is now
  `src/RimMandrake/Utils/scene_range.py:644` at `03bf4b5de7`. See section 6 for what is left.
- Pyrelands: 27 checks run twice on build `03f6cb6577` with the same verdict (104 minutes); 27 checks run again
  after an edit of shared setup code only (45 minutes). Full 42-check passes after DLL changes ran four times in
  three days; how many of their checks the changes could reach is unknown, so they are not counted here.
- ExplosiveKnockback: about 100 minutes of scene batches run again when only `walk_build.py` and a selftest had
  changed (ESTIMATE), and 37 scene runs that counted for nothing because they carried the `TUNED` or `EXPLORED`
  stamp (MEASURED).
- FlowWorks: 35 checks run twice on mod sha `7769d1ff6e` (about 80 minutes); already repaired by `3ba28684ea`.
- GimmeSomeSlack: `proof_all` run three times on one mod hash (61 minutes); 161 of 162 lane rows were already
  SUCCESS on that hash.
- Total of these: about 24 hours of live driving in the week (DirectSun about 18, the others about 6.5), about 34
  million weighted tokens (ESTIMATE, 1.4 million per hour). The DirectSun part is counted in finding 1, the rest in
  finding 7.

**The nightly** runs the full publish-door set on main and a sweep of finished mods by rule
(`design/RimMandrake/standing_rulings.md` §After a change, only the checks that the change touches run again). Its
cost is not measured here.

## 2. Context thrown away

**Where the wall time goes (MEASURED).** The run records give 646 run-hours of wall time and 108 hours of model time:
the model works 17% of the wall time. The 464 transcripts, read from first line to last, give 777 run-hours (a
continuation can resume after a gap); their tool calls split as below, as a share of the 777 hours:

| tool time | hours | share of wall |
|---|---|---|
| game and bridge calls (scenes, `range_live.py`, `game_lock.py`, `judge_beside.py`, `walk_stage.py`) | 169 | 22% |
| other long Bash, including 37 h of `waitalive.py attach` waits on jobs already started | 111 | 14% |
| selftests and checks | 77 | 10% |
| rimflow and ledger calls | 43 | 6% |
| `./publish` | 36 | 5% |
| fresh reads (`fresh_reader.py read`, the caller waits) | 31 | 4% |
| sleep and poll loops | 18 | 2% |

Inside those hours, at least 39 hours (272 calls in 89 runs, MEASURED lower bound) were waits for a free game
(`take_first_free.sh`, `HELD:`, `NO FREE`, `bridge take`).

**Tokens before the first useful act.** A run spends a median of about 170,000 weighted tokens and 105 seconds
before its first edit, game call, build or deploy; over the week that is 124 million tokens, 14.5% of the 851 million
tokens in the transcripts (MEASURED).
Much of it is the brief and the code a run must read once. The part that is thrown away is the re-read by a run that
continues work another run held:
- 62 continuation runs (a second or later run on the same item) spent 13.7 million tokens and 6 hours before their
  first act (MEASURED).
- The readers counted 2.3 million (DirectSun), 1.5 million (GimmeSomeSlack), 1.3 million (ExplosiveKnockback,
  ESTIMATE), 1.2 million (Pyrelands) and 0.7 million (FlowWorks) re-read by the next run of a visit.
- The prompt cache is not thrown away by long waits: only 18 cache re-writes after a miss in the week, 4.6 million
  tokens (MEASURED). The 55-minute cap of `waitalive.py` (`MAX_WAIT_S = 3300`) does its job.

**Runs that ended with work left, for a reason that is not a real stop.** 69 runs ended `work left:
left_open_continue carries it on` (MEASURED, run records). The readers named the causes per visit run:
- DirectSun: 12 of 20 runs: 4 context or segment ends, 4 stop orders, 1 account line, 1 account switch, 1 both games
  held, 1 bundle landing only.
- Pyrelands: 8 runs: 4 LEFT OPEN, 1 all games held, 1 duplicate driver, 2 stop orders to the whole fleet; plus three whole runs with no
  Pyrelands work (a duplicate driver 89 minutes and 993,000 tokens; a visit opened by a 60-second race with no game
  loaded, 43 minutes and 1.28 million tokens; a run whose visit exit conditions were already met, 485,000 tokens).
- ExplosiveKnockback: 6 runs, among them one duplicate visit driver and a port bundle stopped after 101 minutes and
  733,000 tokens with no code landed.
- GimmeSomeSlack: 6 runs ended with work left; the first ended on context ("My context was near its limit, so I
  stopped at a clean point and left exact notes").
- FlowWorks: 6, mostly dated waits for the nightly before a close.

So the main causes are stop orders, a full context, both games held and duplicate drivers, not stage boundaries.

## 3. Tickets filed for a fix the filer could do

**Counts (MEASURED, ledger `file` events of the week in `infrastructure/state/ledger/events/*.jsonl`).** 641 tickets
filed: 97 carry the user's words (`ownerSaid` or `byCard`), 230 name a worker run or a program in `role_unit` or
`ranBy`, and 314 were filed by the Conductor seat with neither. The filer split below reads `role_unit` or `ranBy`. 304 of the 641 are
`direct` lines (known work, the designed path). 213 of the 230 are not direct lines: 89 by the outside-review lander
`rm-outside-review-land.service`, 66 by detached runs, 17 by the BENCH seat, 16 by Codex jobs, the rest by role runs
and services.

**Sample of 46 of the 213 (two readers, every row in `D:\ClaudeWork\scratch\waste_scan\tickets_A.md` and
`tickets_B.md`).**
- The filer knew the fix (the ticket names the file and the change): 17. Partly: 9. Did not: 20.
- The filer knew the fix and could have made it in its own run: 3. One of the 3 was fixed in the filing run
  (no hand-off). The 2 real hand-offs were small: 8 lines landed 0.6 hours later by a Codex job, and 20 lines landed
  0.41 hours later by a run that spent 307,704 tokens.
- The other 14 known fixes were handed on because a rule barred the filer:
  - an independence rule: the filer may not read or certify its own work ("this run wrote that code, so it may not
    write the page"; a fresh reader "must not change it"): 2;
  - the filer's brief forbids code, a game or the bridge ("ordered to change no mod file and no pipeline code";
    "Never take the bridge, start or stop a game"): 4;
  - the Conductor writes no code (`infrastructure/agents/CONDUCTOR.md`: "you write no code"): 4 tickets, about 2,485
    changed lines and 611,862 fixing tokens, of which 541,006 were spent before the first edit;
  - the Designer makes no code (`src/RimMandrake/rimflow/roles/designer.md`: "You make no code and no art"): 1;
  - the user's hold on the mod: 2; a unit that runs for days outside the run: 1.
- The 12 program filings in the sample (independent reads filed by `rm-outside-review-land.service` and
  `visit_fix_reads.py`) knew no fix: each asks a reader to look.

So a worker that files a ticket for a fix it could make itself is rare: 2 of 46 (4%) in the sample, about 9 a week
over the 213 (ESTIMATE). The rule "Touching code has a cost; if you see it, do it" is followed. The cost sits in the
rules that bar the filer: each hand-off starts a run that spends a median of about 170,000 tokens before its first
edit (section 2). For the about 65 known fixes a week handed on by rule (14 of 46 over 213, ESTIMATE), that is about
11 million weighted tokens a week of context built again (ESTIMATE).

**A ticket fixed twice.** `RIMMANDRAKE_FIX_TIP_CHECK_DRAINS_DEADLINE_CUT_ONE_PER_RUN` was fixed by a Gemini worker
(`43ce98a164`, 3.2 hours after filing); a Claude helper sent afterwards changed no code and spent 146,547 tokens, 106,442
of them before its first edit.

## 4. Validating and re-reading when the act is known

Per kind: how many ran in the week, what they cost, and how often one changed an outcome (MEASURED unless marked).

| kind | ran | cost | changed an outcome | verdict |
|---|---|---|---|---|
| judge loops (`judge_beside.py`, `run_judge_loop`) | 154 loops in 7 mods; 1,094 calls in 101 runs | 100 million weighted tokens (records' `spend_tokens`); 19 hours of caller wall | 2 loops ended `validated` (5.3 million); 46 ended `real_stop` (53.8 million), 4 `circle` (31.1 million), 88 `wait` for machine load or a free slot (6.9 million) | **the biggest single sink of this section**; see below |
| fresh reads of a fix (`fresh_reader.py read`) | 742 sealed reads (Archmagi 373, SteveDesktop 369); readers are Codex (336 of 369 on SteveDesktop) and Gemini | 31 hours of caller wall; reader tokens are Codex or Gemini, not in `weighted_v2`: unknown | 717 of 742 (97%) returned FIX or TEST GAP. On SteveDesktop only: 142 FIX repairs (median 66 lines) and 202 TEST GAP repairs (median 16 lines, 195 of them touch only tests); about 103 repairs changed non-test code | UNDECIDED: the reads change outcomes, but a reader that finds something in 97% of reads may find work that guards no harm; not measured |
| publish door checks | 84,820 check runs at 8,941 publishes | 153 check-hours of processor | 78 publishes refused by a red content check; 3,714 identical re-runs agreed with a stored green (section 1) | worth it; the identical re-runs are cheap |
| publish refusals for form (style door, form reds) | 160 refused publishes | one more publish (about 1 minute) and one agent turn each | repaired at once by the `REPAIR:` lines | small, by rule |
| publish calls that could not land (`nothing to publish` 57, `a message is required` 15, `git add` pathspec 8) | 80 | about 1 minute each | none | agent misuse, small |
| `job_result.py check` | 1,577 calls in 450 runs (3.5 per run) | 1.8 hours | repairs the form of `RESULT.md` | small |
| filing preflight | 339 filings checked | under 20 ms each | 30 failed (9%) | cheap |
| guiding-prose checks | 87 calls in 19 runs | 0.5 hours | not measured | small |
| blind-round judge looks | 44 looks | 30.6 million weighted tokens | 33 REFUSE, 5 PASS, 3 BAR FLAWED, 1 COULD NOT LOOK, 1 LATER STAGE | changes outcomes; whether each REFUSE named a real flaw is not measured |
| live-game judge looks | 58 looks | 13.1 million | 21 REFUSE, 10 PASS, 23 COULD NOT LOOK (40%), 4 LATER STAGE | **COULD NOT LOOK is 40%**: 3.6 million tokens bought no verdict |

**The judge loops.** Of the 46 loops that ended `real_stop`, 18 loops and 45.1 million tokens ended on a fault of the
pipeline or the harness, not of the mod (MEASURED from each record's `why`):
- the bridge reply was lost (`jawa/running_mods: ReplyLost`): 3 loops, 14.4 million, all on 2026-12-11 before the
  retry of `c62f6d746a` landed at 1:31 PM;
- the loaded DLL was not the committed build (`the loaded code (MVID ...) is not in the committed file`): 7 loops,
  about 12.3 million;
- a malformed verdict after a re-ask: 1 loop, 6.6 million;
- `the repair must publish from its assigned clone`: 2 loops, 4.7 million;
- the look prompt over the size guard: 4 loops, 3.6 million;
- `builder publish held back` by a fixer's lease: 1 loop, 3.5 million;
- a missing path (`git show <sha>:design/concepts/DirectSun/record exited 128`): several loops at 0 tokens.

How much of those tokens bought looks that still stand is not measured. 88 loops ended at once because the pinned
machine was over its load line (`pinned machine Archmagi is closed: ... at or over the machine's line of 17.5`) or had
no free Claude slot; they cost little in tokens but each ended a look that the run then had to take again
(GimmeSomeSlack: about 90 minutes of judge retries with no verdict).

**Kinds that almost never change an outcome:** identical re-runs at the publish door (99.4% agree), the filing
preflight (91% pass), and the form checks of results and prose. All three are cheap. The expensive kinds (judge loops
and fresh reads) do change outcomes, but 45.1 million of the judge loops' 100 million tokens went to loops that ended
on a fault of the pipeline (14.4 million of that is repaired).

## 5. Fix the test and try again in the same game load and the same agent context

**Does it ever happen? Yes, most of the time.** A live run often finds that the Python of a scene, check or harness
is wrong. The same run then corrected the Python and ran the scene again in the same game process about 196 times.
"Same game process" means no restart and no mod-list swap. About 58 times the run did not (counts by the readers,
floors, partly ESTIMATE):

| mod | same run, same game | not | the usual minutes from finding to retry |
|---|---|---|---|
| DirectSun | about 57 | 8 | 1 to 20 |
| LeaningScrub | about 53 | about 11 | 1 to 17 |
| GimmeSomeSlack | 19 | 9 | under 1 to 25 |
| Pyrelands | 16 | 6 | 4 to 90 |
| ExplosiveKnockback | 14 | 2 | 1 to 11 |
| Ignition | 13 | 4 | 1 to 15 |
| UtilityCreatures | about 11 | 1 | 1 to 5 |
| FlowWorks | 8 | 9 | under 1 to 6 |
| WreckedMachines | 5 | 8 | 2 to 8 |

**The pause is a publish, not a rebuild.** Every retry that edits a scene pays one `./publish` (73 to 138 s, five
timed) before the scene may run again, because `scene.py accept` refuses a script that is not committed and on
origin/main (`src/RimMandrake/Utils/scene.py:1481`, `:1492`, `:1499` at `03bf4b5de7`): "the starting commit ... is not on origin/main,
so the run's build could not be read later. Land it (./publish), level the clone (./sync), then accept", and "...
differs from the starting commit. Commit it, then accept". `scene.py explore` runs at once but counts for no bar. The
danger it guards is real (a row whose build no reader can resolve; Ignition read ZERO on 2026-12-04). About 6 hours of
wall time in the week (ESTIMATE, about 196 publishes of about 2 minutes); few tokens.

**Why the other 58 did not retry in the same game and context** (the quoted cause for each is in the reader's table):
- The game had to restart, redeploy or swap lists: about 20. Defs and the bridge companion load only at game start
  ("The companion only loads at game start, so this needs a build, a deploy and a restart of Steve1"); the loaded DLL
  was not the committed build (`WRONG_BUILD`, "the loaded code (MVID ...) is not in the committed file"); the deployed
  payload's file list differed from HEAD (LeaningScrub: about 8 restarts from this gate alone); a tuned or overlay
  setting tainted the process (FlowWorks).
- The run ended: about 13. A full context ("My context was near its limit, so I stopped at a clean point"), a stop
  order, the account's line, a host out-of-memory error.
- The game was held or taken the moment it was released: about 7 ("A RUNNER testq job took Steve1 the moment I
  released it"; "Steve2 was taken by the test lane a minute later").
- An independence rule: about 4. "the hoard fix changed mod Source, so `build_state.md` must be brought up to date by
  a run that did not write the change"; "The scene needs a clean tree, so it waits for the fresh reader to land its
  edits".
- The whole-range rehearsal had to be redone from the start (section 6): several in DirectSun, WreckedMachines and
  LeaningScrub.
- A decision of the Conductor or a judge rule: about 4 ("A second judge does not cancel a sealed refusal").
- A brief that bars the game: 1 ("Everything still open needs a live game, which this run may not touch").

## 6. One error ends the trial

**In a plain scene batch, no.** One scene's FAIL did not stop the other scenes in ExplosiveKnockback, FlowWorks,
Ignition, Pyrelands (after visit 1), GimmeSomeSlack and UtilityCreatures: the drivers loop over scenes. Most later
visits read every claim they planned (ExplosiveKnockback visits 5 and 6, FlowWorks visits 2 to 4, Pyrelands visits 2,
3 and 5, GimmeSomeSlack visit 3, UtilityCreatures visits 2 and 3).

**In the whole-range rehearsal, yes for most of the week; partly repaired now.** The whole-range rehearsal
(`range_live.py rehearse`, the "quiet range") stages all of one mod's scenes on one saved set of maps and reads them in
one run.
- Until `c7e479e279` (2026-12-13 5:36 PM) a rehearsal ended at its first fault. Since then a scene whose staging,
  read or restore fails is recorded in `fault_list` and the rehearsal goes on to the next scene
  (`src/RimMandrake/Utils/scene_range.py` `rehearse`, at `03bf4b5de7`). What still ends it for every scene: a lost game
  or map (`Poisoned`) and a range that is not quiet. A reading must still hold an attempt of every scene ("check proof
  requires every original scenario attempt").
- Most of the counts below come from before that commit, so they show what the repair was worth, not what is left.
- LeaningScrub: 61 attempts in one visit, each ended at its first fault, about 902 minutes (MEASURED by
  `old-designs:design/RimMandrake/leaningscrub_rehearsal_study_2026-12-14.md`); 0 of 126 bar slots had a value in attempts 49 to
  52; "One interferer anywhere ... refuses the whole range, so all 80 checks wait".
- WreckedMachines: at least 27 named rehearsal jobs over a 40-hour port chain whose six runs spent 31.4 million
  tokens (half of the mod's week), and the gate still read REFUSED (the reader read five of the six runs from their
  narration only).
- DirectSun: about 12 rehearsals redone for 1 to 3 scene faults each; a staging fault of the site (class SITE) at scene 1 after 904 s
  left 4 scenes unrun; a stale fingerprint after a publish voided about 5 hours.
- Smallest change for what is left: a map that is not quiet fails only the scenes staged on it (the LeaningScrub
  study's route c), so one interferer no longer holds all 80 checks. The saved test maps now stand until a listed
  reason (`153c50a515`, a separate run, today).

**A shared staging fault spoils many scenes at once.** Pyrelands: a settle that left the fire clock on invalidated
about 26 scenes (76 minutes). DirectSun visit 1: 8 shared harness faults spoiled 78 of 94 rows. WreckedMachines: one
dead colonist made "every chain of the job" UNMEASURED; in a journey, the first failed part leaves the rest
"UNMEASURED upstream failed". FlowWorks: one site read-back ABORT dropped every later row of a 62-row job. Ignition:
one walk member or one load exception fails the whole walk rebuild (12 NOT READY, 98 minutes). A check that the site
is clean, run once before the first scene, would end these at the first minute (Pyrelands' reader: "Run gate B (fires
equal 0 after reload) before every first pass").

**Game loads per visit.** The readers counted about 120 game starts and list swaps over the visits they read, where
about 70 were needed (ESTIMATE). The extra loads came from the restart gates of section 5 and from other runs taking
the game.

## 7. Everything else of this kind

**Waits on a held game.** At least 39 run-hours in the week (272 calls
in 89 runs, MEASURED lower bound from calls of 30 s or more that name a held game). The readers found: Ignition 445
minutes over 6 runs (one run waited 225 minutes, saw nothing live and ended BLOCKED: "every free game was held by
other runs"); ExplosiveKnockback 150 + 102 minutes, mostly for `sc_barrage_perf`, whose bar named Archmagi so a
SteveDesktop reading was refused; Pyrelands 188 minutes (a game lost "by seconds") plus 36; FlowWorks 79;
GimmeSomeSlack 58. Cause: `src/RimMandrake/rimflow/game_lock.py` has no wait or queue verb (its verbs are query,
mine, give-back, take-back, keep, claim, release, run), so each run writes its own poll loop (`take_first_free.sh`,
`wait_game.py`, `until` loops), and a game released for a moment goes to whichever poll wakes first. Smallest
change: a `game_lock.py wait <run> --any` verb with a first-come queue, so a released game goes to the run that
waited longest, and a run that holds no game ends its wait at a known time.

**Two runs driving one visit.** Pyrelands: a duplicate driver ran 89 minutes and spent 993,000 tokens with no
Pyrelands check, and a visit was opened by a 60-second race with no game loaded (43 minutes, 1.28 million tokens).
ExplosiveKnockback: a duplicate visit run, closed 3 hours later because another run had done the visit. DirectSun:
"A parallel steward run ended DirectSun visit 1 at 22:37 PST while I was driving it live" (a steward run is the run
that closes a visit and reads its fixes; about 53 minutes of live work and about 4.4 million tokens counted for
nothing, ESTIMATE). Four runs were killed by `pipe stop --kill` for a launch
error or a duplicate launch by the Conductor (stop orders `ct_000055`, `ct_000061`, `ct_000062`, `ct_000954`,
MEASURED). Cause: the visit's driver is decided in more than one place (the Maturation tick, the
Conductor's launches and `left_open_continue.py`'s carry), and the ledger lease on the visit is checked only after the run starts.

**Pipeline faults that start whole runs.** FlowWorks: four repair runs for pipeline faults (3.93 million tokens, 113
minutes). ExplosiveKnockback: two form-refusal repair runs (1.36 million tokens, 50 minutes); one says "The real cost
was a second Opus repair run (this one) for a fault already fixed". Ignition: four runs only refreshed
`build_state.md` before a look (715,000 tokens, 19 minutes), and the gate names that repair itself ("the gate names
its own repair (reread ... update build_state.md)"). A refresh that a gate can name is a script, not a run
(`CLAUDE.md` §Wrap-up is a script, never a request).

**Offline gates run while a held game sits idle.** GimmeSomeSlack: `proof_all` runs the offline C# gate first, 605,
1,050, about 660, 940 and 582 seconds, with the game held and idle (about 64 minutes, MEASURED). A flag
`--skip-offline` exists. The control rerun of UtilityCreatures (`design/RimMandrake/control_rerun_utilitycreatures_2026-12-14.md`)
found that a new offline stage gate (`c7e479e279`, 2026-12-13) refused a mod that had passed, on its staging code.

**Walk saves staged again and again.** FlowWorks: at least 17 stagings of 6 to 19 minutes each (MEASURED count);
ExplosiveKnockback: at least 12 walk saves rebuilt (9 in one run, 96 minutes); GimmeSomeSlack 5; Ignition: about 25
`walk_stage.py` calls, 12 NOT READY (98 minutes). Causes: a tuned or overlay setting taints the process and
`walk_twins.py` refuses a tuned save; one failing walk member fails the whole rebuild.

**The publish push lock.** Ignition: two publishes waited 69 and 76 minutes "queued behind about eight other
publishers" (MEASURED in the transcripts).

**Cleared in this section.** Making a run's clone: 2.3 hours in the week, median 23 s (MEASURED): small. Cache
re-writes after a miss: section 2: small. A killed run's record keeps no session id, so its tokens cannot be read:
14 killed runs, 38.6 wall-hours, tokens unknown (a gap in the record, `detached_helper.py`).
