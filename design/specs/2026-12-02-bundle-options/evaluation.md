# How to bundle art tickets and Tweaks: an evaluation from the history of runs

Item: `RIMMANDRAKE_EVALUATE_ART_AND_TWEAK_BUNDLE_OPTIONS_SET_THRESHOLDS`. Written 2026-12-02 (PST) by a detached BENCH run.
The owner's order is in the item's first note. The first figures were in
`design/pre_design_concepts/art_bundles_across_mods.md`. This page builds nothing.

Units: weighted tokens (`weighted_v2`), written as M for a million. "F" is the fixed cost of one run. "Carry" is the
extra cost that earlier tickets' context adds to a later ticket in the same run.

## The verdicts

| option | verdict | the numbers behind it |
|---|---|---|
| A1: one art ticket alone | **Use it** for every redraw, every ticket that makes or judges new pictures, and every group of one. | A redraw run cost 1.23 to 3.03M and added 94k to 173k of context (8 runs, MEASURED). One more redraw in that context would cost more in carry than F saves. |
| A2: art bundle by mod (today) | **Do not use it as the rule.** Use the mod only as the order inside a kind bundle. | At the first art launch, 12 of 19 homes had one ready ticket (MEASURED). A mod bundle mixes redraws with installs: one held 1 install and 2 redraw tries, cost 1.53M and peaked at 254k. |
| A3: art bundle by kind, across mods | **Use it for two kinds only:** installs after his answer (up to 5) and mechanical moves (up to 3). | Three of his nine art answers released 5 tickets over 2 to 4 mods at once (MEASURED). An install run cost 0.28 to 0.53M; F is about 0.20M. |
| A4: a mixed rule | **Use it.** It is the rule below: kind first, mod as the order, size caps from carry. | ESTIMATE of its saving on 2026-12-02: 0.2 to 0.6M of the 24.2M that 20 art runs spent, so 1% to 2.5%. |
| T1: one Tweak alone | **Use it** when a mod has one ready Tweak and no other mod has one. | The door took 104 to 154 s per Tweak (MEASURED, 4 Tweaks). The run's own cost in weighted tokens is UNMEASURED: every Tweak so far ran in Codex. |
| T2: several Tweaks of one mod in one run | **Use it**, up to 5 Tweaks in a run (a starting value). | One Codex run landed 3 Pyrelands Tweaks and 2 cleanups in 87 minutes. No Tweak failed another (MEASURED). The Tweaks share the mod's reading: polish list, bars and test table. |
| T3: Tweaks of different mods in one run, one joint game | **Split it.** One context: use it only under the rule's condition. One joint game: do not use it now. | A Tweak has no in-game check: the door refuses an edit that needs live proof. So a joint game has nothing to batch. One context saves at most F, about 0.20M, per extra mod. |

The Conductor's first estimate saved "about one fifth" of the art tokens. The history does not support that figure. Two
of the six "reseat" runs were redraw tries that made new pictures, not moves. Installs arrive with his answers, at
different hours. And F, the only part that a shared context removes, is about 0.20M against a median art run of 1.35M.

## The rule

The rule runs each tick over the tickets that wait now. It reads only the ledger and the lane's facts. It needs no model.

```
For each waiting art ticket t (its home event has group "art"):
  mod(t)      = the mod in its home (art:mod:<Mod>)
  answered(t) = its newest shape has a part with route.who == "owner" whose route.resumes names "art.py install",
                and an OWNER-seat event on t is newer than that shape
  moves(t)    = a word of its id is RESEAT, RESCALE, SPLIT, RETIRE or WAIVE
  makes(t)    = a part text of its newest shape matches /redraw|regenerat|generate|new (front|back)|pick picture|draw/i
  class(t)    = INSTALL if answered(t)
                MECH    if moves(t) and not makes(t)
                HEAVY   otherwise (and when the shape cannot be read)

Art:
  1. HEAVY: one ticket in each run (A1).
  2. INSTALL: one run takes up to N_INSTALL tickets of any mods, sorted by mod (A3).
  3. MECH: one run takes up to N_MECH tickets; it takes one mod's tickets first, then other mods (A3, mod as order).
  4. One run holds one class only. A group of one runs alone.
  5. No hold: a bundle starts with the tickets that are ready now.

Tweaks (a lane ticket for the Tweak door; no such ticket class exists today):
  6. One mod with 2 or more ready Tweaks: one run takes up to N_T2 of them (T2).
  7. Two or more mods with one ready Tweak each: one run takes up to N_T3 of them, offline only (T3, one context).
  8. A Tweak never opens a game for another Tweak. There is no joint game for Tweaks.
  9. No hold, as in step 5.
```

### The thresholds

| threshold | value | measurement behind it | the danger that it guards | evidence that the danger happens | the reading that corrects it |
|---|---|---|---|---|---|
| N_INSTALL | 5 | Install runs: 19 to 32 messages and 22k to 53k of context growth for each ticket. F = 0.20M. | The 6th install pays more in carry than a fresh run costs. | The carry model below (MODEL). Its inputs are MEASURED on 5 install runs. The 3-ticket install run fits them: 35k and 28 messages for each ticket. | Messages and growth for each ticket in the first 3 install bundles. Recompute F / (0.05 x messages x growth). |
| N_MECH | 3 | One mechanical run: 38 messages, 48k growth. | The 4th move pays more in carry than a fresh run; the 3rd is near even. | MODEL, from one MEASURED run only. | Messages and growth for each ticket in the first 3 MECH bundles. |
| HEAVY alone | 1 | 8 redraw runs: 74 to 115 messages, 94k to 173k growth, 3 to 14 pictures read. | A second redraw costs 0.5M to 0.9M more in carry than alone. | MODEL, from 8 MEASURED runs. The heaviest run, Cuisine, cost 3.03M for one ticket. | None is owed. A second redraw pays only if a redraw grows the context by under 40k. The least measured was 94k. |
| hold | 0 hours | The earlier replay found no hold from 0 to 24 h that raised the median bundle above 2.5 members. | A hold delays a ticket and fills no bundle. | `large_bundles_check_2026-11-27.md` (MEASURED). Art arrived in bursts: 37 ready at the first art launch. | The first week of kind bundles at hold 0. Try a 1-hour hold only if a second ticket of the kind often arrives within the hour. |
| N_T2 | 5 | Codex run: 3 Tweaks in 87 minutes, no failure between them. Analog: 5-member fresh-reader bundles, median 2.22M. | One long context. The analog tail: a 6-member bundle cost 18.13M over 341 minutes and peaked at 440k. | MEASURED on the analog. No Claude Tweak run exists. | Weighted tokens of the first 3 T2 runs, by Tweak. |
| N_T3 | 3 | A starting value. No moment had ready Tweaks of two mods. | One long context, and each mod adds its own reading to it. | The analog tail of N_T2 (MEASURED). | The first 3 T3 runs: tokens by Tweak, and the context growth of each mod's reading. |

Two limits stay as they are. The per-run spend stop (`opus_cap_usd`) is 30M weighted. The largest art run used 3.03M, so
the stop does not bind. A context restart does not bind either: no finished run compacted.

### The carry model (MODEL)

- Each message reads the whole context from the cache.
- An Opus 5.5 cache read costs 0.05 weighted for each token: 0.20 against 4.00 dollars a million.
- So each carried token costs 0.05 for each later message.
- A ticket of m messages after a carried context G costs 0.05 x G x m more than it would alone.
- A shared run saves F for each ticket after the first.
- So the n-th ticket of a kind pays while 0.05 x (n-1) x g x m < F. Here g is the growth for each ticket.
- With F = 0.20M: an install pays while n-1 < 4.6; a move while n-1 < 2.0; a redraw while n-1 < 0.3.
- The saving of a bundle of n installs peaks at n = 5, at about 0.36M.
- The 3rd move saves about nothing at F = 0.20M, and about 0.06M at F = 0.26M. So N_MECH = 3 is the break-even.

### The two questions

**Does a ticket ever wait so that a bundle can fill?** No. A wait saves at most F, about 0.20M, for each ticket that
joins. The replay of 2026-11-25 to 27 found that no hold from 0 to 24 h raised the median bundle above 2.5 members.
Art tickets arrive in bursts: a backlog (37 ready at the first art launch) or one answer from him (5 tickets at once).
A burst fills a bundle at once. A ticket that arrives alone gains nothing by a wait. The lane's hold today is 4 hours
for 5 members (`ticket_lane.bundle_hold_h`, `bundle_full_n`). This page recommends 0 hours for art and Tweak homes.
The hold yields to a free lane slot, so its cost today is the latency on a busy lane.

**At what size or kind does one context stop paying?** The kind decides, not the size. Context does not run out: no
finished run of 1,828 compacted, and the 99th percentile peak was 593k of a 1M window. The cost is the carry. A redraw
adds about 135k of context, so one redraw makes every later ticket cost more than a fresh run. Pictures drive the
growth: the runs that read 6 or more pictures all peaked above 190k. Judge rounds add messages, and messages multiply
the carry. So: a redraw runs alone; installs pay to 5; mechanical moves pay to 3.

## Offline simulation: yes

The rule is a pure function of ledger events and the lane's facts. So it can run on the recorded history with no game.
`src/RimMandrake/rimflow/bundle_replay.py` already replays arrivals against hold settings. Extend it with the class
function and the size caps. Then replay 2026-12-02 and compare its bundles with the runs that happened. Use the real
functions against a fake clock. Do not copy the logic.

A test of the built rule would check these cases:

- 5 tickets of 4 mods, answered by one OWNER event: one INSTALL run of 5. With 6 tickets: a run of 5 and a run of 1.
- A RESEAT ticket whose shape asks for new front and back views: class HEAVY, alone.
- A HEAVY and an INSTALL ticket of one mod: two runs.
- One ready INSTALL ticket with no other: it starts in this tick, with no hold.
- A ticket whose shape cannot be read: class HEAVY.
- Two Tweaks of one mod: one T2 run. One Tweak in each of two mods: one T3 run with no game.
- Plant a wrong cap (N_INSTALL = 50). The 6-ticket case must go red.

## Measurements

Each figure below is MEASURED unless it says ESTIMATE or UNMEASURED. The scripts are in `measure/`. Run them in an
empty scratch folder under the agent storage root, in this order:

```
python3 <repo>/design/specs/2026-12-02-bundle-options/measure/runs.py            # Archmagi run records -> runs.json
python3 <repo>/design/specs/2026-12-02-bundle-options/measure/sess.py runs.json > sess_A.json   # transcripts
# SteveDesktop: run runs.py and sess.py there the same way (ssh stevedesktop-wsl, read only);
#   save their output here as runs_steve.json and sess_S.json
python3 <repo>/design/specs/2026-12-02-bundle-options/measure/report.py          # art table, context, MODEL; writes all.json
python3 <repo>/design/specs/2026-12-02-bundle-options/measure/bundles.py         # bundle size against cost; member close times
python3 <repo>/design/specs/2026-12-02-bundle-options/measure/arrivals.py        # ready art tickets at each art launch
```

The sources: 2,616 run records (Archmagi 2,238, SteveDesktop 378) in `dispatcher/detached/*.json`. 1,779 session
transcripts in `~/.claude/projects/` on both machines. 140 `WORK BUNDLE ... ENDED` lines of the Conductor log. The
ledger. The Tweak receipts and the two Codex job folders in `/home/mandrake/rm/runs/conductor_jobs/`.

### The check of the Conductor's figures

His six reseat figures were 1.53, 0.50, 0.28, 0.40, 1.67 and 0.39M. The log's `DETACHED RUN ENDED` lines read
1,529,429; 502,409; 284,271; 397,526; 1,672,408 and 385,827. All six match. The log line and the run record agree on
the one run checked: 1,519,300 for the Brathek enlarge, from `.json` field `tokens`. So the figures are the launcher's
`weighted_v2` sums of each run's whole process, subagents included.

### Fixed cost of one run (question 1)

| what | value | instrument |
|---|---|---|
| launch to session start | median 41 s | first transcript time minus the record's `at`, 20 art runs |
| session start to first touch of a picture or art tool | median 2.5 min (1.8 to 4.0) | first tool call that names `art.py`, `.png`, `facing_` and the like |
| cost before the first touch | median 0.12M (p10 0.09, p90 0.19) | the transcript's cost curve up to that call |
| context at session start | median 68k (p10 63k, p90 83k), 1,828 runs | first message's input plus cache reads plus cache writes |
| a run with no work (one refused, one already fixed) | 0.26M and 0.40M | Contagion and Graffiti art runs |
| F from all bundles: tokens = F + b x members | F = 0.20M, b = 0.35M (Theil-Sen, 140 bundles) | `bundles.py` |
| return step after the session | median 56 s, 7 Archmagi runs | `returned` minus `ended` |

F covers the reading before the first touch and the closing ritual after the last. Two instruments agree on 0.20 to 0.26M.

### Added cost of each ticket in one context (question 2)

| kind | runs | weighted M | messages | growth after the first touch | pictures read |
|---|---|---|---|---|---|
| install after his answer, 1 ticket | 2 | 0.28, 0.39 | 23, 27 | 37k, 22k | 0 |
| install after his answer, 2 tickets | 2 | 0.40, 0.53 | 28, 45 | 29k, 53k | 0, 1 |
| install after his answer, 3 tickets | 1 | 1.24 | 91 | 104k | 6 |
| mechanical move, 2 tickets | 1 | 0.50 | 45 | 48k | 2 |
| redraw or redraw try | 8 | 1.23 to 3.03 | 85 to 125 | 94k to 173k | 3 to 14 |
| mixed bundles with redraws | 3 | 1.32, 1.53, 1.59 | 90 to 100 | 127k to 153k | 6 to 12 |

Over all 140 ended bundles, each added member cost 0.35M (Theil-Sen). Fresh-reader bundles cost 0.41M for each member.
Single-member bundles: 90 bundles, median 0.55M and 28 minutes.

### Context at the end of a run (question 3)

- Peak context over 1,828 finished runs: p50 195k, p90 393k, p99 593k, max 805k. The window is 1M.
- Runs that compacted: 0 of 1,828. The detector found the compaction in each of 5 known compacted sessions, so its zero is real.
- The three detached runs that ever compacted ran in retired-era clones, from 2026-11-15 to 2026-11-18.
- A run of 1 or 2 installs ended at 115k to 146k. The run of 3 installs ended at 203k.
- A redraw run ended at 190k to 265k. Every run that read 6 or more pictures
  peaked above 190k.
- So a restart is not the limit on bundle size. The carry is.

### Tickets that waited at the same moment (question 4)

- The art class began on 2026-12-02 at 08:39 UTC. That morning 46 tickets got an art home in one pass.
- At the first art launch (20:45 UTC), 37 art tickets were ready and 6 were parked.
- By the id's word: 15 REDRAW, 12 RESEAT, 4 FIX, 2 INSTALL, 1 RESCALE, 3 other.
- By home: 19 homes. 12 homes had 1 ticket. The largest held 6 (`game:art-canon`) and 5 (WeepingStones).
- His answers on art tickets on 2026-12-02 and 03, grouped within 15 minutes: 9 answers. Six touched 1 ticket. Three
  touched 5 tickets each, over 3, 4 and 2 mods.
- The two installs of his 22:33 answer ran as two runs: 0.40M and 0.28M. ESTIMATE: one run would have cost about 0.50M.
- The counts include tickets that a running bundle already held. So they are an upper bound after the first launch.
- Tweaks: 7 receipts exist, on 2 mods, from 2 Codex runs that were ordered to work one mod's polish list.
  No moment had ready Tweaks of two mods. The lane has no Tweak class (no "tweak" in `list_dispatch.py`,
  `work_bundle.py` or `list_home.py`).
- The stock of possible Tweaks is small. The Pyrelands run read about 106 polish lines and found 3 Tweaks.

### What a larger bundle costs when one member fails or stalls (question 5)

- 140 bundles have an ENDED line. Each member of each has an outcome: fixed, dropped, waits, refused or routed.
- A member that needs him gets a dated wait inside the run. It does not hold the others. In the WeepingStones bundle
  the install closed at 11 minutes; the two members that needed his pick took their waits at 44 minutes.
- Members of a bundle mostly close near the end of the run. Over 38 multi-member bundles, the median spread from the
  first close to the last was 8 minutes; the maximum was 195 minutes.
- So a member waits for about the whole run. Bundles of 2 to 5 members ran a median of 44 to 86 minutes; one member ran 28.
- That latency costs nothing for art or a Tweak: the next deploy of the mod ships the change.
- So no size cap is owed for stalls. The caps come from carry.

### One deploy and one game load for T3 (question 6)

- A Tweak's optional deploy to ArchSmall took 18.11 s (plan, apply and check; `design/specs/2026-12-01-tweak-process/one_page.md`).
- A deploy plan of one mod took 64 to 106 s (`design/specs/2026-11-26-slow-actions/one_page.md`).
- On a small list, a game start took 39 s and a save load 4 s (the walk stage record of 2026-11-26).
- A 13-mod list loaded in 22 s (2026-08-19, `skills/rimworld-load-round`).
- A joint list's load time: UNMEASURED.
- How a load error in a joint game traces to one mod: UNMEASURED. Each mod keeps its own stations and verdicts in a
  joint walk (`maturation.py joint-walk`). No record shows a load error traced to one mod of a joint list.
- None of this applies today, because a Tweak carries no in-game check.

## UNMEASURED, each with its cheapest experiment

| number | cheapest experiment |
|---|---|
| A Tweak's cost in weighted tokens, alone and in T2 | Launch the next Pyrelands or FlowWorks polish sweep as one Claude run of 3 Tweaks. Read `.out.json` and the transcript's cost curve at each Tweak. |
| The marginal cost of one Tweak in a T3 context | The first T3 run that the built rule launches. Read the cost curve at each Tweak. |
| A joint list's load time against two small lists | On ArchSmall, load the union of two small lists once (`small_list.py check-joint`). Read `Player.log` for the load time. Compare with each list's own load. |
| Whether a load error in a joint game names its mod | On the same load, plant one bad def in one mod. Read the first exception in `Player.log`. |
| The real saving of A4 | The offline replay of 2026-12-02 above, with the carry model. Then the first week of runs under the built rule. |
| N_MECH from more than one run | The first 3 MECH bundles. |

## Notes

- The id's verb is not a reliable kind. Two "RESEAT" tickets became redraw tries, because he asked for new front and
  back views. So the class reads the shape, not the id alone.
- Two art runs found no work: one ticket was refused and one was already fixed. They cost 0.26M and 0.40M. A cheap
  check before launch would save them. That is outside this page.
