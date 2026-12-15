# Waste scan of the pipeline and of live testing, 2026-12-14

The user's order of 2026-12-14 asks for a deep scan for thrown-away and repeated work. This page holds the
measurement. Each number says MEASURED or ESTIMATE. `unknown` means nobody measured it.

Status: sections are filled one by one; a section with no text below its heading is not yet written.

Window: 2026-12-07 4 PM to 2026-12-14 4 PM PST (7 days), and the last 48 hours apart where it differs. Sources:
491 detached run records of both machines (`D:\ClaudeWork\rimmandrake\dispatcher\detached\*.json`, deduplicated by unit),
464 of their transcripts (`~/.claude/projects` on Archmagi and SteveDesktop), the publish door's timing logs
(`D:\ClaudeWork\logs\rimmandrake\publish_door.jsonl`, both machines), the door result cache's shadow log
(`/home/mandrake/rm/door-result-cache/shadow.jsonl`, both machines), the fresh-read store
(`D:\ClaudeWork\scratch\rimmandrake\fresh_reads`, both machines), the ledger, and ten mods' `version/` records.
Eight Sonnet readers read the live-visit transcripts of ten mods (one table each, kept in
`D:\ClaudeWork\scratch\waste_scan\mod_*.md` for 14 days). Weighted tokens are `weighted_v2`; my weighting of the
transcripts gives 902 million for the week against 903 million in the run records, so the transcript sums are sound.

Scale of the week (MEASURED): 491 runs, 903 million weighted tokens, 646 run-hours of wall time, of which the model
was working 108 hours (17%). Live-testing runs (drive, visit, stage, show, port, walk, rehearse) were 176 runs, 480
million tokens (53%) and 339 run-hours. A live run spends about 1.4 million weighted tokens per wall-hour; this page
uses that rate to turn an hour of repeated live driving into tokens (ESTIMATE). An hour of pure waiting costs few
tokens: the cost of a wait is wall time and a held game, not tokens.

## Ranked findings

(filled last)

## Kinds of waste that the evidence cleared

(filled last)

## 1. Passed checks run again untouched

**At `./publish`: mostly cleared.**
- 8,941 publishes in the week (Archmagi 5,656, SteveDesktop 3,285), 220 publish-hours of wall time in all
  (median 44 s on Archmagi, 71 s on SteveDesktop). They ran 55,913 pipeline-test runs and 28,907 tree-check runs,
  153 check-hours of processor time (MEASURED, `publish_door.jsonl`).
- The door now selects only touched tests: the median publish selects 0 pipeline tests, the mean 22 to 31, and it
  defers the rest to the nightly (MEASURED). The waste found on 2026-12-02
  (`design/specs/2026-12-02-publish-wait-measured/measurement.md`: about 220 tests per wide publish, about 14 of
  them touched) is gone.
- The door result cache in shadow mode (`src/RimMandrake/Utils/door_result_cache.py`, default
  `RM_DOOR_CACHE_MODE=shadow`) re-ran 3,714 checks whose complete inputs matched a stored green and got the same
  verdict, and 23 times it disagreed (13 changed probes or folders, 10 runs with no verdict). The 3,714 identical
  re-runs cost about 1.1 check-hours in the week (MEASURED). This is the exact measure of "a passed check run again
  untouched", and at the door it is small.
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
  hours of visits (ESTIMATE from MEASURED counts). Cause: `range_live.py rehearse` keeps one record that is
  `COMPLETE` only when every scene reads in one run, and `scene_range.py` refuses rows when the range fingerprint
  changes (`range fingerprint is stale; rebuild and rehearse`, `src/RimMandrake/Utils/scene_range.py:511`).
  Per-scene fingerprints exist in the code now (`a44ed666ff`), and the map rebuild on each fingerprint change is
  repaired by a separate run (`153c50a515`, 2026-12-14 3:53 PM).
- Pyrelands: 27 checks run twice on build `03f6cb6577` with the same verdict (104 minutes); 27 checks run again
  after an edit of shared setup code only (45 minutes); four full 42-check passes in three days after DLL changes
  (about 370 minutes, ESTIMATE).
- ExplosiveKnockback: about 100 minutes of scene batches run again when only `walk_build.py` and a selftest had
  changed (ESTIMATE), and 37 scene runs that counted for nothing because they carried the `TUNED` or `EXPLORED`
  stamp (MEASURED).
- FlowWorks: 35 checks run twice on mod sha `7769d1ff6e` (about 80 minutes); already repaired by `3ba28684ea`.
- GimmeSomeSlack: `proof_all` run three times on one mod hash (61 minutes); 161 of 162 lane rows were already
  SUCCESS on that hash.
- Total of these: about 31 hours of live driving in the week, about 44 million weighted tokens (ESTIMATE, 1.4
  million per hour).

**The nightly** runs the full publish-door set on main and a sweep of finished mods by rule
(`design/RimMandrake/standing_rulings.md` §After a change, only the checks that the change touches run again). Its
cost is not measured here.

## 2. Context thrown away

**Where the wall time goes (MEASURED, 464 transcripts, 777 run-hours by first-to-last line).** The model works 17%
of the wall time. Tool calls take the rest:

| tool time | hours | share of wall |
|---|---|---|
| game and bridge calls (scenes, `range_live.py`, `game_lock.py`, `judge_beside.py`, `walk_stage.py`) | 169 | 22% |
| other long Bash, mostly `waitalive.py attach` waits on jobs already started (37 h) | 111 | 14% |
| selftests and checks | 77 | 10% |
| rimflow and ledger calls | 43 | 6% |
| `./publish` | 36 | 5% |
| fresh reads (`fresh_reader.py read`, the caller waits) | 31 | 4% |
| sleep and poll loops | 18 | 2% |

Inside those hours, at least 39 hours (272 calls in 89 runs, MEASURED lower bound) were waits for a free game
(`take_first_free.sh`, `HELD:`, `NO FREE`, `bridge take`).

**Tokens before the first useful act.** A run spends a median of about 170,000 weighted tokens and 105 seconds
before its first edit, game call, build or deploy; over the week that is 124 million tokens, 14.5% of all (MEASURED).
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
- Pyrelands: 8 runs: 4 LEFT OPEN, 1 all games held, 1 duplicate driver, 2 fleet stops; plus three whole runs with no
  Pyrelands work (a duplicate driver 89 minutes and 993,000 tokens; a visit opened by a 60-second race with no game
  loaded, 43 minutes and 1.28 million tokens; a run whose exits were already met, 485,000 tokens).
- ExplosiveKnockback: 6 runs, among them one duplicate visit driver and a port bundle stopped after 101 minutes and
  733,000 tokens with no code landed.
- GimmeSomeSlack: 6 runs ended with work left; the first ended on context ("My context was near its limit, so I
  stopped at a clean point and left exact notes").
- FlowWorks: 6, mostly dated waits for the nightly before a close.

So the main causes are stop orders, a full context, both games held and duplicate drivers, not stage boundaries.

## 3. Tickets filed for a fix the filer could do

**Counts (MEASURED, ledger `file` events of the week).** 641 tickets filed: 304 `direct` lines (known work, the
designed path), 97 with the user's words, 39 by the OWNER seat, and 213 non-direct tickets filed by a worker run or a
program (89 by the outside-review lander `rm-outside-review-land.service`, 66 by detached runs, 17 by the BENCH seat,
16 by Codex jobs, the rest by role runs and services).

**Sample of 46 of the 213 (two readers, every row in `D:\ClaudeWork\scratch\waste_scan\tickets_A.md` and
`tickets_B.md`).**
- The filer knew the fix (the ticket names the file and the change): 17. Partly: 9. Did not: 20.
- The filer knew the fix and could have made it in its own run: 3. One of the 3 was fixed in the filing run
  (no hand-off). The 2 real hand-offs were small: 8 lines landed 0.6 hours later by a Codex job, and 20 lines landed
  0.41 hours later by a run that spent 307,704 tokens.
- The other 14 known fixes were handed on because a rule barred the filer:
  - the filer may not read its own work: a fresh read ("the reader is never that run"), or `build_state.md` written
    by the run that wrote the code: 2, plus 12 program filings of independent reads;
  - the filer's brief forbids code, a game or the bridge ("ordered to change no mod file and no pipeline code";
    "Never take the bridge, start or stop a game"): 4;
  - the Conductor writes no code (`infrastructure/agents/CONDUCTOR.md`: "you write no code"): 4 tickets, about 2,485
    changed lines and 611,862 fixing tokens, of which 541,006 were spent before the first edit;
  - the Designer makes no code (`src/RimMandrake/rimflow/roles/designer.md`: "You make no code and no art"): 2;
  - the user's hold on the mod: 2; a unit that runs for days outside the run: 1.

So a worker that files a ticket for a fix it could make itself is rare: 2 of 46 (4%) in the sample, about 9 a week
over the 213 (ESTIMATE). The rule "Touching code has a cost; if you see it, do it" is followed. The cost sits in the
rules that bar the filer: each hand-off starts a run that spends a median of about 170,000 tokens before its first
edit (section 2). For the about 79 known fixes a week handed on by rule (17 of 46 over 213, ESTIMATE), that is about
13 million weighted tokens a week of context built again (ESTIMATE).

**A ticket fixed twice.** `RIMMANDRAKE_FIX_TIP_CHECK_DRAINS_DEADLINE_CUT_ONE_PER_RUN` was fixed by a Gemini worker
(`43ce98a164`, 3.2 hours after filing); a Claude helper sent afterwards changed no code and spent 146,547 tokens, 106,442
of them before its first edit.

## 4. Validating and re-reading when the act is known

Per kind: how many ran in the week, what they cost, and how often one changed an outcome (MEASURED unless marked).

| kind | ran | cost | changed an outcome | verdict |
|---|---|---|---|---|
| judge loops (`judge_beside.py`, `run_judge_loop`) | 154 loops in 7 mods; 1,094 calls in 101 runs | 100 million weighted tokens (records' `spend_tokens`); 19 hours of caller wall | 2 loops ended `validated` (5.3 million); 46 ended `real_stop` (53.8 million), 4 `circle` (31.1 million), 88 `wait` for machine load or a free slot (6.9 million) | **the biggest single sink of this section**; see below |
| fresh reads of a fix (`fresh_reader.py read`) | 742 sealed reads (Archmagi 373, SteveDesktop 369); readers are Codex (336 of 369 on SteveDesktop) and Gemini | 31 hours of caller wall; reader tokens are Codex or Gemini, not in `weighted_v2`: unknown | 717 of 742 (97%) returned FIX or TEST GAP. On SteveDesktop, 142 FIX repairs (median 66 lines) and 202 TEST GAP repairs (median 16 lines, 195 of them touch only tests); about 103 repairs changed non-test code | changes outcomes; not waste by this measure. A reader that finds something in 97% of reads is UNDECIDED: whether the TEST GAP repairs guard a real harm is not measured |
| publish door checks | 84,820 check runs at 8,941 publishes | 153 check-hours of processor | 78 publishes refused by a red content check; 3,714 identical re-runs agreed with a stored green (section 1) | worth it; the identical re-runs are cheap |
| publish refusals for form (style door, form reds) | 160 refused publishes | one more publish (about 1 minute) and one agent turn each | repaired at once by the `REPAIR:` lines | small, by rule |
| publish calls that could not land (`nothing to publish` 57, `a message is required` 15, `git add` pathspec 8) | 80 | about 1 minute each | none | agent misuse, small |
| `job_result.py check` | 1,577 calls in 450 runs (3.5 per run) | 1.8 hours | repairs the form of `RESULT.md` | small |
| filing preflight | 339 filings checked | under 20 ms each | 30 failed (9%) | cheap |
| guiding-prose checks | 87 calls in 19 runs | 0.5 hours | not measured | small |
| blind-round judge looks | 44 looks | 30.6 million weighted tokens | 33 REFUSE, 5 PASS, 3 BAR FLAWED, 1 COULD NOT LOOK, 1 LATER STAGE | changes outcomes; whether each REFUSE named a real flaw is not measured |
| live-game judge looks | 58 looks | 13.1 million | 21 REFUSE, 10 PASS, 23 COULD NOT LOOK (40%), 4 LATER STAGE | **COULD NOT LOOK is 40%**: 3.6 million tokens bought no verdict |

**The judge loops.** Of the 46 loops that ended `real_stop`, about 47 million tokens went to loops that ended on a
fault of the pipeline or the harness, not of the mod (MEASURED from each record's `why`):
- the bridge reply was lost (`jawa/running_mods: ReplyLost`): 3 loops, 14.4 million;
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
and fresh reads) do change outcomes, but the judge loops lose about half their tokens to faults of the pipeline.

## 5. Fix the test and try again in the same game load and the same agent context

## 6. One error ends the trial

## 7. Everything else of this kind

**Waits on a held game: the largest wall-time loss of live testing.** At least 39 run-hours in the week (272 calls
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
"A parallel steward run ended DirectSun visit 1 at 22:37 PST while I was driving it live" (about 53 minutes of live
work and about 4.4 million tokens that counted for nothing, ESTIMATE). Five killed runs were killed by `pipe stop
--kill` for a launch error or a duplicate launch by the Conductor (run records `ct_000055`, `ct_000061`, `ct_000062`,
`ct_000954`, MEASURED). Cause: the visit's driver is decided in more than one place (the Maturation tick, the
Conductor's launches and `left_open_continue.py`'s carry), and the lease is checked after the run starts.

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
