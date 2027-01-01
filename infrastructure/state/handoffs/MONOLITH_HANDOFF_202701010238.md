# MONOLITH_HANDOFF_202701010238 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612300011`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
Jobs 1 to 8 on Monolith are DONE and landed; job 9 (MASS_AND_STRENGTH, `infrastructure/agents/MONOLITH_JOB_9.md`) runs as tmux `norm-mass-and-strength` (state `/Users/mandrake/ClaudeWork/rimmandrake/norm-mass-and-strength/`). The one-mind Opus loop of these jobs is costly: job 6 spent about 87M weighted_v2 (Opus 5.5), 1.03 of 1.05 billion input tokens being re-reads of its own ~200k context (filed: LESSONS, one-mind-loop-rereads-its-context). Job 9 got the cost rules in its inbox and a new loop.sh that waits on 429 refusals.

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Job 6 TRUTH_CHECK DONE (HanSolo `concepts/WholeGame/truth_check/INDEX.md`): 57 mods, 1,656 rules, 1,271 agree, 207 differ, 178 missing; three worst: Miasma self-taming missing, Ancient Dangers' heart rule he called "simply not true", Arms lets kinetic throws pass shield belts.
- Job 7 CREATURE_SCALE_MENDS DONE (`concepts/WholeGame/creature_scale_mends/look.html`, branch `creature-scale-mends` e597c23fc): his sizes fix the picture; four giants capped at size 13.7 by his blaster ruling; `QUESTIONS.md` 7 (does "N cells" mean canvas or beast) waits on him. No game loaded the patches.
- Job 8 STORY_TO_GROUND DONE; three questions in HanSolo `harness/story/rounds/fallen_ship/left.json`.
- Alignment taste questions 2 (trader's purse cap), 3 (sea floors) and 4 (ship curve) still wait on him; the graphs for 3 and 4 are on the walk pages.
- He has not ruled on mass as the one true number of a creature (Monolith's recommendation, Dec 29).

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `MONOLITH_JOB_9` — part A running since 6:30 PM PST Dec 31 (tmux norm-mass-and-strength); part B waits for the Conductor's line in MONOLITH_REPORT.md; NEXT: read its loop.log, PROGRESS.md and MONOLITH_REPORT.md; when DONE relay its FOR THE USER section; if it makes no progress for 60 min, land what is on disk and touch STOP.
- `MONOLITH_JOB_9_LOOP_SWAP` — the new loop.sh (429 wait) is installed but the running loop is the old process; a background `work/swap_loop.sh` restarts the loop at the next session end and writes `SWAPPED`; NEXT: check that `/Users/mandrake/ClaudeWork/rimmandrake/norm-mass-and-strength/SWAPPED` exists and loop.log lines carry `refused_in_a_row`; if not, restart the loop at a session end (never mid-session).
- `MONOLITH_ACCOUNT_LINE` — job 9's page asks Monolith for the account-left line in MONOLITH_REPORT.md; NEXT: read `python3 ~/dev/MandrakeWorkflows/augur/bin/accounts.py` and write the remaining line at job 9's first graph page milestone.
- `MONOLITH_WATCH_CRONS` — this session's crons (Conductor check :13/:43, job 9 watch :23/:53) die with it; NEXT: recreate both on wake.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- A loop guard that only counts sessions under 60 s misses 429 refusals (the CLI retries ~3 min) (see: infrastructure/state/lessons/20261230T180329Z-BENCH-loop-guard-misses-429-retries.md).
- A plain grep for 429 in a session log also hits good long sessions (their api_retry lines) (filed: LESSONS, loop-guard-waits-on-refusal).
- One long-lived Opus mind re-reads its context on every call; enforce a hand-off size (filed: LESSONS, one-mind-loop-rereads-its-context).

## Commits

```
4dce159df68 ledger: RIMMANDRAKE_ROUTE_GUARDIAN_SSH_OFF_THE_SLOW_RELAY direct
c528c2ecadf ledger: RIMMANDRAKE_BUILD_GIMME_A_HAND_WITH_REALISTIC_MASSES_EVERYWHERE direct
c48af42d07a selftest_home_path: close test gaps for retry order, watcher exit, and ConnectTimeout
54307daa6f4 seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders, map table lists)
c5186535b43 Monolith report: the plan of the masses stands, start part B of job 9
71bae8b4368 ledger: live sweep LIVE_RESTORE_RM_DEADMAN_HOME_PATH kept
ebc97918d89 Gimme A Hand: his six card answers in the Truestore; the line that starts part B of Monolith job 9
3b8ba9d1cb6 said: 1 event(s) of his words from Archmagi (said.py lander)
ce39eb0a70c said: 1 event(s) of his words from Archmagi (said.py lander)
20fa0b6f7af MASS_AND_STRENGTH: part A started (job 9)
9822afdd3b0 Monolith: jobs 6 and 7 landed; job 9 runs
af1cb9a0eef said: 1 event(s) of his words from Archmagi (said.py lander)
60f3ead5d25 said: 1 event(s) of his words from Archmagi (said.py lander)
4222c8f98f5 Lessons of the crush landing run: proofs on Guardian, a hold's child script, mods of a game folder, a pattern that drew flat
337d4136a03 home_path: an ssh killed while the ways race leaves no Windows process; the page names both ssh_ready files
34f6fd13cf7 TRUTH_CHECK: milestone DONE, correct its time and the count of rows not attacked
e68c30bb2a5 TRUTH_CHECK: milestone, DONE, all 57 built mods checked and attacked
31beef0b735 ledger: detached run on RIMMANDRAKE_ONE_JAWA_AND_STAR_WARS_LOOK_FOR_THE_WHOLE ended
d346ce6e918 Landing guide: red has real bars and hides less of the map; green draws no line along red
8b62caecb3f home_path: flush RM_HOME_PATH_SAY to stderr before send_fds and test ordering
... 2084 more: git log --oneline 3d27b944b09..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

