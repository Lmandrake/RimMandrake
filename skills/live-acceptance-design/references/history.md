# live-acceptance-design: evidence

The active file holds the rules. This file holds the evidence that still matters. Everything else is in git.

## Where the skill came from

Item `RIMMANDRAKE_DISTILL_MOD_TESTING_LESSONS_FROM_LEANINGSCRUB_VISIT`, the user's order of 2026-12-14: extract what has
been learned about testing RimWorld mods, the LeaningScrub visit first.

## LeaningScrub 0.1.0, Stage 6, visit 1 (Steve1, 2026-12-13 to 2026-12-14)

- Item `RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE` (every PROGRESS note), and the visit's record
  `design/concepts/LeaningScrub/version/in_game/visit_1/SUMMARY.md` and `strange.jsonl`.
- The study `design/RimMandrake/leaningscrub_rehearsal_study_2026-12-14.md` (001ec96af72c) read every rehearsal's out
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

## The user's words

- 2026-12-13, about 4:36 PM PST (on items `RIMMANDRAKE_FIND_ALL_STAGING_FAULTS_IN_ONE_PASS_OFFLINE_FIRST` and two
  others): "(1) I'm horrified you weren't already doing this. I had asked you to test everything in previous feedback
  and then repair them all at once. OF COURSE you should do that! (2) is also supposed to be true... So long as the
  offline tests are fast, they should always be checked to save the expensive live testing time. ... (4) if we can have
  three games on this machine now, that's perfectly acceptable. Even 4 would be, so long as we're efficiently using the
  time. But I have a feeling this is solving the symptom. We should make more efficient use of the game, not just kludge
  it by giving everyone their own game. But sure, if it helps, do it."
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
