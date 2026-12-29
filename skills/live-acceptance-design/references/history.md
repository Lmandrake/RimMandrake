# live-acceptance-design: evidence

The active file holds the rules. This file holds the evidence that still matters. Everything else is in git.

## Where the skill came from

Item `RIMMANDRAKE_DISTILL_MOD_TESTING_LESSONS_FROM_LEANINGSCRUB_VISIT`, the user's order of 2026-12-14: extract what has
been learned about testing RimWorld mods, the LeaningScrub visit first.

## LeaningScrub 0.1.0, Stage 6, visit 1 (Steve1, 2026-12-13 to 2026-12-14)

- Item `RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE` (every PROGRESS note), and the visit's record
  `old-designs:design/concepts/LeaningScrub/version/in_game/visit_1/SUMMARY.md` and `strange.jsonl`.
- The study `old-designs:design/RimMandrake/leaningscrub_rehearsal_study_2026-12-14.md` (001ec96af72c) read every rehearsal's out
  file: 60 finished attempts from 2026-12-13 02:57 to 2026-12-14 04:45 PST, 902 minutes of run time in 26 hours, 66
  roots (MOD 2, reading 1, environment 2, HARNESS or SITE 61). Families: generated cast, wildlife or map 12; state lost
  at a reload or map switch 8; stale record 2; own publish or deploy 2; environment 3; MOD 2; other 37. Scene-local 51,
  whole-range 8, process 7. Stop-at-first-fault attempts took 3 to 21 minutes; one-pass rehearsals 64, 136, 153 and 76
  minutes, finding 6, 5, 2 and at least 4 roots. In r50 the reads took 103 of 136 minutes (each read loads the 115 MB
  save). A cycle took about 2.5 hours (4 cycles in 10.2 h). The four one-pass records held 0 bar readings with a value
  in 126 bar slots. The visit's gate needed 11 clean nulls over all 24 maps.
- The two MOD faults found live: the EnvironmentalHazards route filters (a 79.6 to 99.7 s tick, 785M per-cell calls,
  fixed 3192edab8c, tick 1.9 s after) and the hoard save of null dictionary keys (e951752d0c; a fresh read of that fix
  found it reset chunk clocks at every save, fixed 583bdde630). One more MOD fault (cut bark-wardens still promised in
  About.xml) was found by a new offline text check before any rehearsal.
- The load tick: `Game.LoadGame` runs `TickManager.DoSingleTick` when `Prefs.PauseOnLoad` is on, after the session's
  settings hold is reverted. Unguarded load: 30 of 48 vine residents scratched; guarded (`range_live.guard_load_tick`,
  cd12be5026): 0 of 48.
- Process faults: four judge-payload refusals from the run's own ledger publishes (r50); `.pytest_cache` shipped in the
  deploy, payload refused for 6 of 7 scenes (r51b, fixed 9dcfded631); a FlowWorks test-lane job took Steve1 in a
  4-minute release and left it down (r51, worker fix in 9dcfded631); phase producer hashes stale since 2026-12-12, 16 of
  17 (r52, cb7726ad2c).
- The machinery that the visit led to: one-pass rehearsal, the offline stage check and the fixed cast (c7e479e279, the
  user's order of 2026-12-13); the quiet-range settings hold and churn (c424a09de6, f46752dce0); the gate and the
  fingerprint by scene, `--scene` that stages one scene, the saved cast (a44ed666ff, b79e589202). None of the last was
  run live by 2026-12-14 07:40 PST.

## The three times, fault by fault (LeaningScrub visit 1, read 2026-12-14 08:30 PST)

Sources: the start (`spec.json`) and end (`out`) times of every attempt folder under
`/mnt/d/RimTest/data/waitalive/rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-*/` on SteveDesktop, and the
time of each message of the driver's two transcripts (`~/.claude/projects/*DRIVE-LEANINGSCRUB*`, 561 messages). "Seen" is
the end of the attempt, or an earlier progress line where the fault showed before the end (rehearsals 50 and 51b).
"Cause" is the first message that names the cause. "Proven" is the end of the first attempt that got past the fault, or a
direct live probe of it. A dash: not timed (the cause was never named at the time, or no later attempt had proven the fix
by 08:27). Minutes; a root that took several attempts is timed from its first.

| fault | start to seen | seen to cause | cause to proven |
|---|---|---|---|
| r1 get_game_info | 1 | 1 | 1 |
| r2 load tick+1 | 1 | 1 | 2 |
| r3 load filth wipe | 1 | 2 | 2 |
| r4 hidden field | 1 | 0 | 2 |
| r5 bark-warden text | 1 | 0 | 11 |
| r6-7 lean plant facts | 4 | 1 | 11 |
| r8 mech Food | 4 | 0 | 4 |
| r9 flying wildlife | 3 | 1 | 4 |
| r10 arg shapes | 3 | 1 | 4 |
| r11 no Hauling | 4 | 1 | 4 |
| r12 battery row | 4 | 0 | 5 |
| r15 no Plants | 3 | 1 | 7 |
| r16 edge granite | 4 | 0 | 4 |
| r17 Sow false | 3 | 1 | 7 |
| r18-19 adjacent sow | 6 | 8 | 9 |
| r20 set_plants | 7 | 0 | 6 |
| r21-22 island regen | 5 | 8 | 9 |
| r23-25 dropped knife | 6 | 15 | 9 |
| r26-27 same Wait | 8 | 8 | 8 |
| r28-29 teenager | 7 | 10 | 8 |
| r30 shell | 8 | 1 | 10 |
| r31 selftest ran none | 9 | 1 | 11 |
| r32 pen_pin ticks | 11 | 0 | 11 |
| r33 old animal | 10 | 0 | 11 |
| r34 float stack | 10 | 0 | 13 |
| r35 seed tiles | 11 | 0 | 15 |
| r36-37 herd faction | 13 | 14 | 16 |
| r38 thing_read | 14 | 0 | 20 |
| r39 arm-eaters | 16 | 1 | 16 |
| r40 fuzz on Sand | 16 | 0 | 20 |
| r41-42 cut armor, guessed def | 19 | 2 | 37 |
| r43 negative alias | 18 | 0 | 18 |
| r44 no Hunting | 17 | 0 | — |
| r45 census order | 16 | 1 | — |
| 47 gate NOT BUILT | 0 | 56 | 5 |
| 47b orphan session | 0 | 113 | 24 |
| r47c MOD 99.7 s tick | 21 | 57 | 10 |
| r47d unhealthy cast | 17 | — | — |
| r47e Camp removed | 19 | 6 | 34 |
| r47f hazards in null | 20 | 4 | 440 |
| r47g NOT_THE_DRIVER | 3 | 20 | 24 |
| r47h stage reload drops hold | 20 | 2 | — |
| r48 map switch drops hold | 20 | 3 | 349 |
| r49 hoard keys MOD | 65 | 1 | 242 |
| r49 census nulls | 65 | 3 | 240 |
| r49 conduits | 65 | 6 | 237 |
| r49 wildlife | 65 | 14 | 229 |
| r49 pin expiry | 65 | 19 | 224 |
| r49 bind timeout | 65 | 20 | 223 |
| r50 identity Steve1/a | 55 | 88 | — |
| r50 own publishes | 136 | 2 | 295 |
| r50 StartRoute N.0 | 136 | 10 | — |
| r50 vine idle | 136 | 12 | — |
| r50 wrap | 136 | 15 | 185 |
| r51 NO_GAME | 2 | 12 | — |
| r51b .pytest_cache | 57 | 100 | 94 |
| r51b reloads drop vine hold | 154 | 11 | 194 |
| r52 producer hashes | 77 | 2 | — |
| r52 frail resident | 77 | 1 | — |
| r52 Hare gunshot | 77 | 2 | — |
| r52 scene moved | 77 | — | — |
| r53 load tick | 68 | 5 | 10 |
| r53 slow read, pins | 68 | 133 | — |
| r54 packet size | 100 | 4 | — |

- All 64: seen median 15 min (64 timed); explained median 2 min (62 timed, 2 not); proven median 11 min (50 timed, 14 not).
- Stop-at-first era (r1 to r48, the study's eras), 43 faults: 7 / 1 / 10 min medians; worst 21 / 113 / 440. One-pass era
  (r49 to r54), 21 faults: 68 / 10.5 / 224 min medians; worst 154 / 133 / 295. The first 34 (r1 to r45, 02:57 to 10:00
  PST): 6.5 / 1 / 9; worst 19 / 15 / 37. An earlier split put 47 to r48 in the one-pass era; they stopped at their first
  fault.
- Full-pass proofs (the end of the next full pass): 185 (r50 wrap) to 440 (r47f) min.
- The slow "explained" times share one of: the reason was held until the record at the end (r50 identity 88 min, r51b
  `.pytest_cache` 100); the reading that names the cause was not taken at the fault (r47c 57, r47d never, r53 slow read
  133); the read of a finished attempt waited behind another wait (47 gate 56, 47b orphan session 113, r47g 20); a wrong
  guess about game behaviour (sow, knife, herd faction, teenager: 8 to 15).
- The slow "proven" times share one thing: the next full pass was the only proof, after a cycle of publish, deploy, gate
  records, fresh reads and redeploy (r49's six fixes: publish 20:06, deploy 20:13, gate refused on `build_state.md` 20:14,
  idle 20:26 to 21:14 waiting for readers, rehearsal 50 21:25 to 23:41). The two faults proven by a direct probe took 10
  minutes each.
- Faults per attempt: 1 in the stop-at-first era by construction; 6 (r49), 7 (r50), 1 and 2 (r51, r51b), at least 4 (r52,
  poisoned), 2 (r53), 1 (r54, poisoned) in the one-pass era.

## The user's words

- 2026-12-13, about 4:36 PM PST (on items `RIMMANDRAKE_FIND_ALL_STAGING_FAULTS_IN_ONE_PASS_OFFLINE_FIRST` and two
  others): "(1) I'm horrified you weren't already doing this. I had asked you to test everything in previous feedback
  and then repair them all at once. OF COURSE you should do that! (2) is also supposed to be true... So long as the
  offline tests are fast, they should always be checked to save the expensive live testing time. ... (4) if we can have
  three games on this machine now, that's perfectly acceptable. Even 4 would be, so long as we're efficiently using the
  time. But I have a feeling this is solving the symptom. We should make more efficient use of the game, not just kludge
  it by giving everyone their own game. But sure, if it helps, do it."
- 2026-12-14, on `RIMMANDRAKE_DISTILL_MOD_TESTING_LESSONS_FROM_LEANINGSCRUB_VISIT`: "Sounds like human review or
  assistance was also not called in appropriately. This is a complex game. I'm sure I could have helped."
- 2026-12-14, on the same item: "I'm not convinced learning that large test scores are bad is the right idea. Stopping
  one or stopping all tests does the same thing: the mod can't advance. You're treating one vs all stopped as
  comparable. It's not. And I told it to make efficient use of scenes so I caused that by design. What is wrong is the
  inability to swiftly diagnose what's wrong and do something about it." The first version of this skill made scene
  independence a goal; that text was deleted on this ruling.
- 2026-12-14, about 7:30 AM PST: "Leaning scrub seems totally messed up. Tell me why we shouldn't shut it down."
- 2026-12-13, 10:30 PM PST: "Please stop the redundant game that's looking at what's already know flawed."

## Sibling visits (what generalises)

- DirectSun visit 2: rehearsal 9 on ArchBig, about 65 minutes at Superfast, 0 range faults; its roots were scene-local
  world and clock facts. A note published after the last visit made the range fingerprint stale, and live-row refused
  five visits' rows until a 2.5-hour rehearsal (2026-12-13).
- WreckedMachines: 6 of 7 chains of one batch failed on another chain's leftovers on one shared map, and each passed
  alone on a fresh map (visit 1, 2026-12-13). Its range port converged: bars read per scene rose 9, 11, 12 of 12.
- Ignition 0.1.0 (2026-12-04): 1,047 voided rows rerun, 0 verdicts changed, about 77% of readings bit-identical
  (`design/specs/2026-12-05-in-game-acceptance-grill/adversary.md`). A list-mate's DLL rebuild mid-visit made a whole pass
  of SUCCESS rows not count. A settings overlay stamped every later scene in the process TUNED.
- Graffiti visit 1 (2026-12-06): one small fix to a shared file voided all 30 visit rows (eb541a2734, reverted
  4de049a8a6).
- Pyrelands visit 1 (2026-12-10): 27 reruns counted only after the next deploy; the site's Burn reached a long scene at
  tick about 802,000 with 2,420 fires; a weather lock held off the Burn's rain (share 0.95 held, 0.58 on the biome's
  weather).
- FlowWorks visit 1 (2026-12-07): 13 live runs read UNMEASURED on calls that the bridge refuses, which the call lint
  finds offline; five proofs computed from constants and could not go red.
- GimmeSomeSlack visit 1 (2026-12-10): no judge look started for 50 minutes; a retry on a STOPPED after a sealed
  refusal started a second judge on unchanged evidence.
- Steve2 ran the LeaningScrub guard job four times in 100 minutes, each PASS 9 (Conductor reading, 2026-12-13 5:45 PM
  PST).

## Costs measured for this skill (2026-12-14, SteveDesktop, clone at be553693a2)

- `stage_check.py run LeaningScrub`: 10.36 s, GREEN, 49 sources. `stage_check.py run DirectSun`: 6.19 s, GREEN, 4 sources.
- `lint_calls.py src/RimMandrake/FlowWorks/validation.py`: 0.10 s.
- `src/RimMandrake/LeaningScrub/selftest_phase_producers_current.py`: 0.10 s, 149 cases.
- `range_live.py check LeaningScrub`: 21.73 s (exit 1: the range needs a new rehearsal).

## Lessons folded here (files deleted from the inbox)

The quiet-range null over a living biome; the bridge load that puts settings back; the load tick; publishes and fresh
readers moving the run clone; rows before any publish; phase producer hashes; the cleanup that hides the first fault;
voided reruns; the call lint; proofs that cannot go red; Cherry Picker cuts in scenes; chains on one shared map; shared
wrappers mid-visit (Pyrelands, Graffiti); reruns on an old deploy; list-mates rebuilt mid-visit; first-pass FAIL rows;
settings overlays and `scene.py accept` on a tainted process; walk saves on a fresh process; one lock over a script
sequence; claiming a kept game; `;` after a refusable command; reading the running list; two long calls in one batch;
the once-only fixture event; the site's Burn in a long scene; the weather lock that held off the rain; HUNG on a
silent chain; Odyssey drone traps; the storyteller on a calm site load; a setting left after a failed chain; a setting
as a static of the process; scene.open resetting settings; a lane route on a random biome; judge looks started first,
retried on wait only, packet size.
