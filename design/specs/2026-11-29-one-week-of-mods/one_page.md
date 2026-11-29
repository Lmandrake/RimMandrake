# One week on mods (2026-11-22 to 2026-11-29): what it taught about the pipeline

Item `RIMMANDRAKE_STUDY_WHAT_ONE_WEEK_OF_MODS_TAUGHT_ON_NOV_TWENTY_NINE`. For Mandrake, through the Conductor. Read
between 3:05 AM and 3:35 AM PST on 2026-11-29 on Archmagi. Window: 12:00 AM PST 11-22 to 3:00 AM PST 11-29. Each number
is MEASURED unless it says ESTIMATE or UNMEASURED. Scripts and extracts: `D:\ClaudeWork\scratch\week_study\` (not kept
for good). Main inputs, not measured again: the Operations grill, the Dispatcher grill and the stuck-work hunt
(`design/specs/2026-11-29-*/one_page.md`).

## 1. The decision

Do we keep the Maturation Pipeline that exists and repair each stop at its cause, in the code that already does that
job, or do we start one bounded replacement (an outside runtime or a small core) beside it? His ruling of 2026-11-22
("One week focusing on mods. At the end of the week, we study what we know.") put that choice on this study, which
may say continue, widen one repair, start a bounded replacement, or still unknown.

**The week's answer: continue, and widen two repairs (§5):** stamp each in-game check row with its time, so that a
stalled visit can be read; and make the stage ceiling and the run counts name their danger or go. No failure that
crossed two homes (a host and the record of it, or a result and a stage) came back after its first repair in its own
code; the watch since each repair is hours to days, so this is a short reading.

## 2. What the four mods did

Source: each mod's `version/stage_record*.json` (every move, with its reason) and the Maturation tick's own record
`D:\ClaudeWork\rimmandrake\dispatcher\maturation\ticks.jsonl` (7,320 ticks in the window; a stop is a run of ticks in
one state that is not "live" or "launched").

| mod | the week | where it is now |
|---|---|---|
| GimmeSomeSlack | 0.1.1 passed his walk (11-23); 0.2.0 opened, Stages 2 to 6, passed his walk 11-24 | passed; rests |
| ExplosiveKnockback | 0.1.0 Stage 6 to his walk, passed 11-24; 0.2.0 opened, one road back from visit 1, passed his walk 11-26 9:35 AM | passed; rests |
| Pyrelands | 0.1.0 visits 4 to 9, one road back from visit 7, passed his walk 11-24; 0.2.0 opened 11-26, Stages 2 to 5 | Stage 6 since 2:29 AM 11-29 |
| FlowWorks 0.1.0 | visits 6 to 13, his walk failed twice (11-22, 11-25), back to Stage 3, blind cycle 5, visit 14 | Stage 6, visit 14 live |

Five versions passed his walk in the week (GimmeSomeSlack 0.1.1 and 0.2.0, ExplosiveKnockback 0.1.0 and 0.2.0,
Pyrelands 0.1.0). FlowWorks 0.1.0 did not.

**Each stop of 1 h or more inside a version:**

| mod | from, to (PST) | h | what held it | class |
|---|---|---|---|---|
| FlowWorks | 11-22 03:46 to 16:09 | 12.4 | at his walk (arrival 2); he sat from 11:20 AM | waited for him |
| FlowWorks | 11-23 12:18 to 13:42 | 1.4 | Stage 6 spend ceiling | limit |
| FlowWorks | 11-23 18:55 to 22:57 | 4.0 | steward run count spent | limit |
| FlowWorks | 11-25 01:10 to 02:13 | 1.1 | offered to him with 25 checks owed (change relation blind to C#) | machinery |
| FlowWorks | 11-25 12:42 to 20:18 | 7.6 | at his walk (arrival 4); he sat 5:15 to 6:50 PM | waited for him |
| FlowWorks | 11-27 16:48 to 11-28 17:47 | 25.0 | visit 14 owed, no driver: the spent Stage 6 ceiling held its run while two games sat free; the tick read "live" throughout, and no alarm rang for 23 h (Operations grill, row 1) | limit, with machinery blind |
| Pyrelands | 11-22 10:16 to 12:30 | 2.2 | steward run count spent | limit |
| Pyrelands | 11-22 14:05 to 15:33 | 1.5 | fixer run count spent (the Conductor's first raise wrote the used count, ct_000096) | limit |
| Pyrelands | 11-22 19:31 to 21:03 | 1.5 | slots full (`max_live` 2) | limit |
| Pyrelands | 11-23 15:57 to 17:41 | 1.7 | the game's driver busy with other work | machine |
| Pyrelands | 11-24 04:54 to 07:08 | 2.2 | the Conductor's OFF: offered to him with 10 checks UNRUN (same relation fault) | machinery |
| Pyrelands | 11-24 15:23 to 19:17 | 3.9 | at his walk | waited for him |
| Pyrelands | 11-27 09:48 to 11-28 23:43 | 37.9 | his order of 9:47 AM 11-27: one advancing mod (ct_000271 to ct_000321) | his hold |
| ExplosiveKnockback | 11-22 00:00 to 11-23 02:27 | 26.5 | OFF since 11-18 on his "slow the work" (ct_000026); lifted on a READY list | his hold |
| ExplosiveKnockback | 11-23, three stops | 4.7 | the game's driver or bridge held by other work (1.1, 1.7, 1.9) | machine |
| ExplosiveKnockback | 11-24 09:48 to 11:11 | 1.4 | a launched run that did not start; cause not read | machinery [guess ~60%] |
| ExplosiveKnockback | 11-24 11:43 to 14:48 | 3.1 | steward run count spent (raised 12 to 13, ct_000187) | limit |
| ExplosiveKnockback | 11-26 06:48 to 10:05 | 3.3 | at his walk | waited for him |
| GimmeSomeSlack | 11-22 00:00 to 11-23 00:23 | 24.4 | at his walk (0.1.1); he passed it 9:56 PM, recorded 00:21 | waited for him |
| GimmeSomeSlack | 11-23 07:52 to 10:34 | 2.7 | slots full (`max_live` 2) | limit |
| GimmeSomeSlack | 11-23 19:21 to 21:51 | 2.5 | the tick's no-second-try stop after a run that resolved nothing | limit |
| GimmeSomeSlack | 11-24 08:22 to 10:47 | 2.4 | offered to him with 196 checks owed (same relation fault) | machinery |

Not counted as stops: time between versions (Pyrelands 42.2 h waiting for his scope cards, then the next version opened
on them; ExplosiveKnockback 64.9 h and GimmeSomeSlack about 108 h rested after their passes, under his two-mod order), and
GimmeSomeSlack 11-24 11:00 to 15:01, when one hand run did its 208 checks under the Conductor's OFF and he walked it.

**Road backs (rework, not idle):** FlowWorks his walk 2 to visit 12, 56.5 h, and his walk 4 to visit 14, 44.5 h (the mod
was wrong: faults that only the game and his eyes showed, in draw, pathing, UI, fire and art); ExplosiveKnockback 0.2.0
visit 1 to Stage 3, 10.7 h, and 0.1.0 before his walk, 16.2 h (the mod was wrong); Pyrelands visit 7 to Stage 3, 5.9 h
(the mod was wrong); Pyrelands visits 4 to 6, 33.9 h, ExplosiveKnockback 0.1.0 visit 4 and 0.2.0 visit 2, 16.3 h (a check
or scene was wrong: SITE, HARNESS, UNMEASURED walk); GimmeSomeSlack visits 1 and 2, 18.3 h, its checks run again after
mod fixes (the mod was wrong); three walks offered too early, 21.2 h of visits (machinery).

## 3. Stop hours by class

| class | idle stops (§2) | road backs | total |
|---|---|---|---|
| waited for him (his walk) | 51.6 | - | 51.6 |
| his hold or order | 64.4 | - | 64.4 |
| a pipeline limit (ceiling, run counts, slots, no-second-try) | 43.9 | - | 43.9 |
| the pipeline's machinery was wrong | 7.1 | 21.2 | 28.3 |
| the mod was wrong | - | 152.1 | 152.1 |
| a check or scene was wrong | - | 50.2 | 50.2 |
| a machine (a game held by other work) or account | 6.4 | - | 6.4 |

**The mod being wrong cost the most** (152.1 h), and 101.0 h of it is FlowWorks, sent back twice by his walk. Of what the
pipeline caused, its own limits (43.9 h) cost more than its machinery faults (28.3 h). A machine or an account cost
little: no account stop reached an hour for any of the four mods. The road-back hours are ESTIMATE: they are stage
dwell times, and some of them overlap the idle stops above.

## 4. Which machinery mattered (counted from the stage records and the cycle and visit records)

| part | in the week | real mod faults it caught before him | cost |
|---|---|---|---|
| In-game acceptance (Stage 6) | 25 visits | **at least 15**: FlowWorks solid deck saturates in one burn, fill job holds gravel, moat raider escapes, line look throws when a tank touches a pipe, sluice seals the wrong edge, Pyrelands' ash patch removes vanilla ash (another mod); Pyrelands lone fire never a front, furnace roof destroyed by the titan's wake, one fix `4a9d62cae0`; ExplosiveKnockback scar defs fail to load, IED scar missing, fix `2590111487`; GimmeSomeSlack fixes `01c8191ac9`, `37c34e81fc`, `5bfe7b4d0e` | most of the stage spend; 50.2 h of check and scene repairs |
| His walk | 7 walks | (his own look) 2 failed, both FlowWorks, each after a Stage 6 exit with every check PASS | his time |
| Blind challenge (Stages 4, 5) | 5 cycles | **0**: 9 Problems, all against a check (each repaired, test first); 13 Polish lines, 8 against the mod | 2 to 12 h each |
| Preflight (Stage 2) | 3 runs | 0 (two spec facts repaired) | small: one ran 14 s with no model |
| Fresh readers of mod fixes | every one in the records | 0: each read its fix sound | small |
| Pipeline limits (ceiling, steward, fixer, holder counts) | 15 tick-visible stops, 16.0 h, plus visit 14's 25.0 h | 0: every stop ended with a raise or release and a launch; none ended a runaway (trial B) | 41.0 h |
| Change relation (which checks to run again) | 2 faults: blind to C# (3 early walk offers), a 64-check over-count (`d36a6d272c`) | 0 | 21.2 h of visits |

## 5. Trials that the evidence supports

- **Trial A, run now, offline: how much "live" time hid a stall.** Result: UNMEASURED. Both progress signals failed the
  sanity probe (visit 14's known 25 h stall): commits read it as busy (469 FlowWorks commits in the week), and most check
  rows carry no time (FlowWorks 560 of 650 rows, ExplosiveKnockback 248 of 254, GimmeSomeSlack 1,885 of 2,287). So no
  record can show after the fact when a visit stopped. This is what the stop table in the debate plan needs, and it is a
  repair, not a reason to replace (found, not fixed, below).
- **Trial B, run now, offline: did any pipeline limit stop a real danger?** Result: 15 stops by a ceiling or a run count,
  16.0 h; each ended with the mod launched or live again; 6 ceiling releases, none refused (`releases.jsonl`); 4 count
  raises by the Conductor (ct_000092, 098, 187, 188). The limits cost 41.0 h with visit 14 and stopped nothing.
  Decision it moves: widen one repair, apply the rule that a limit names its danger to the stage ceiling and the run
  counts. The item exists: `RIMMANDRAKE_NAME_STAGE_CEILING_DANGER_OR_REMOVE_THE_LIMIT` (proposed since 11-20).
- **Trial C, not run: lose an acknowledgement on purpose.** At the launch, result and stage boundary, in a scratch
  path: a run that succeeds while its result is lost, a stale worker after its authority ends, a duplicate result. The
  week reproduced this kind of failure in ordinary use: 23 SteveDesktop runs succeeded and Archmagi read "no result" and
  ran them again (Dispatcher grill 2.1), and 84 SteveDesktop spend records read UNMEASURED (stuck-work hunt). Both were
  repaired in their own code (`5f864e44a8`, `943658365e`). What it would change: a doubled stage move or a lost result
  after those repairs earns the bounded replacement comparison; none means continue. Size: one helper run, 5 to 15 M
  weighted tokens [ESTIMATE, guess ~50%]. Not run here: it builds a harness, more than this offline reading.
- Not supported, so not on the list: a helper cap or a placement trial. Contention (a game or slots held by other work)
  cost 10.6 h of the 173.4 h of idle stops.

## 6. The cutover of the three pilot mods to their mod ledgers

Measured now (3:12 to 3:27 AM PST): `modledger_cutover_accept.py ExplosiveKnockback GimmeSomeSlack FlowWorks` reads
**FAIL 7 of 10** (14.5 min): `journal.md` and `version/stage_record.json` are still the written stores in all three
mods, 7 programs write them, and the three mod ledgers lint clean. `modledger_backfill.py compare --mod <Mod>` agrees
**4 of 8** for each of the three (it was 3, 3 and 4 on 11-23). Where they differ, the mod ledger is the one that is
behind: it says GimmeSomeSlack must "Run Stage 6 in-game acceptance" and ExplosiveKnockback must rerun 16 checks, but
both passed his walk (11-24 and 11-26), and it counts 1 FIXED blind fault for FlowWorks against 22.

What the week says: no stop of the week was caused by the old stores, and every stage move of the four mods was
readable from `stage_record.json` with its reason (this page was built from it). The switch would rewire the store of
the live state machine (`maturation.py` writes it 164 times in the tests), and nothing in the week needed it.
**Obvious answer: do not finish the cutover.** Drop the item with the reason "not worth the touch: no stop of the week
came from the old stores, and the ledger copy is behind them". Keep `stage_record.json` as the state machine's own
store, as the 2026-11-18 ruling already did for `stage.json`. The Conductor makes the call; it is not one of his five
acts.

## 7. The two plans he asked to review

Found: the two options of his card of 7:55 PM PST 2026-11-23 ("which plan did you mean by ledger upgrade"): **the one
list** and **one record per mod**. Sources: the OWNER shard (`owner_rulings.py --grep "ledger upgrade"`) and
`D:\ClaudeWork\rimmandrake\conductor\studies_20261123\deterministic_ledger_nonmod_plan_one_page.md`.

- **The one list** (`design/specs/2026-11-22-coordination-every-agent-must-use/plan.md`; the List Pipeline). For: ready
  work starts at the first tick that sees it (median 0 s over 588 launches), and the outcome checks close work without a
  hand. Against: the cost is in its waits and its weight: the chain limit held four tickets 26 to 52 h with room free, a
  24 h grace window held a window's tickets, waits that name the Conductor park on one window, and the lane tick sat at
  its 2 GB limit for two days (Dispatcher grill 2.2, 2.4; hunt §2). Obvious answer: keep it, and repair those waits.
  Fold no more stores into it until a need is shown.
- **One record per mod** (the mod ledger, ordered 2026-11-15; `design/specs/2026-11-15-holder-pipeline-fusion.md`). For:
  one mod, one record. Against: no stop of the week came from the old stores; every stage move of the week was readable
  from `stage_record.json` with its reason, and this study was built from it. The switch rewires the live state machine.
  Obvious answer: do not finish the switch now (§6).
- His question of 11-23, "leave items in place for mods but have all non-mod work on the existing ledger, is that
  right?": yes. That is the rule in force (CLAUDE.md, "Mods keep their own state"), and the week supports it.

## 8. Not looked at

- What each stop cost in weighted tokens, and the Conductor window's spend: UNMEASURED.
- The cause of ExplosiveKnockback's 1.4 h launch that did not start, and the detail of GimmeSomeSlack's no-second-try
  stop: the tick record names the state only.
- When visit 14's driver started and what started it: the visit summary says 5:47 PM PST 11-28; the act that started it
  was not traced.
- Whether each fresh reader's "sound" verdict was right; his walk notes for FlowWorks (only the stage reasons were read).
- SteveDesktop's own records, and account stops under 1 h.

## Found, not fixed (for the Conductor to launch)

- In-game check rows carry no time (counts in trial A), so a stalled visit cannot be told from a working one after the
  fact. Known fix: the row writers stamp each row with its time. Evidence: `D:\ClaudeWork\scratch\week_study\stage6_stalls.txt`.
- The stuck-work hunt said ExplosiveKnockback waits at his walk; it passed 0.2.0 at 9:35 AM PST 11-26. Corrected in that page.
