# More test games from the machines we have

Line: `RIMMANDRAKE_MORE_TEST_GAMES_MEASURE_IDLE_HOLDS_ADD_A_HEADLESS`, 2026-12-23. The user, 7:03 PM PST: *"We are deeply
struggling waiting for live games for the current HanSolo-style build process. How can we better leverage the current moment
where we are limited by number of games? Would installing Rimworld on my laptop (in a container to avoid tripping security)
provide more test games to evaluate? Are there other things we can do on Archmagi or Guardian? (laptop = Nomad in this case)
How about Veilhearth?"* All times are PST.

## Answers

- **Guardian has two more test games now.** SteveH1 and SteveH2 run RimWorld 1.7 with no window. They serve every bar that a
  script reads from the game's state. They cannot serve a look.
- **The games are not idle in the hands of the builders.** In 24 hours the holders left 10% of the held time without a bridge
  call. The larger loss is holds that run past the time that they asked for.
- **A fifth windowed game on Guardian: not now.** Memory and graphics have room. The processor has none at its peaks.
- **Nomad has several test games, NomadH1, NomadH2 and on** (the others since 2026-12-24). They have no window, and each runs in a
  container on the laptop only while a run on Archmagi holds it. `NOMAD_TRIAL.md` beside this page has the trial and the use.
- **Veilhearth: no.** It is Steven Lewis's own computer, a MacBook Air (`machines.md` of Lodestar). Mandrake's agents do not
  configure it. Nothing was measured on it.
- **Archmagi: no more games.** It ran two games with 8 GB of its 64 GB free and the processor at 100% (read the same evening).

## 1. What the holds were used for

Window: 24 hours to 7:25 PM on 2026-12-23. Sources: each game's lock history (`DRIVER_LOCK.json.holds.jsonl`), the count of
bridge calls in each minute (`telemetry query`), and the tool calls in the transcripts of 785 runs. The scripts are
`holds/extract.py` and `holds/join.py`. A minute is silent when it lies in a gap of more than 5 minutes with no bridge call.

| game | holds | held min | silent min | share |
|---|---|---|---|---|
| ArchBig | 38 | 1,353 | 31 | 2% |
| ArchSmall | 43 | 1,299 | 26 | 2% |
| Steve1 | 33 | 1,438 | 353 | 25% |
| Steve2 | 34 | 1,437 | 104 | 7% |
| Steve3 | 29 | 1,440 | 103 | 7% |
| Steve4 | 25 | 1,282 | 230 | 18% |
| all | 202 | 8,249 | 847 | 10% |

| cause of the silent minutes | min | what it is |
|---|---|---|
| load | 316 | a deploy or a start of the game, its first 10 minutes |
| script | 289 | a script of the run's own: offline tests, picture work, a script that waits |
| code | 86 | the run read, wrote or thought |
| not matched | 58 | no transcript of the holder was found |
| hung | 49 | a start still running after 10 minutes (a good one takes 46 to 300 s) |
| nobody | 44 | the run slept or had ended |
| build | 5 | a compile |

- Three holds of Steve1 (1:32, 2:21 and 2:58 AM, 128 minutes together) made no bridge call at all. Steve1 did not come up in
  that time.
- 147 holds named a time in their purpose. 44 of them ran past it, by 1,535 minutes in all. That is 1.8 times the silent time.
- 17 holds were landers. They took 1,599 minutes. Each asked for about 50 minutes; the longest took 175, 187 and 234.
- Lost time inside the holds that this line repaired: `fresh.sh` with `NODEPLOY=1` waited 180 s for a menu that never came
  whenever a colony was loaded. 20 of 53 uses in 27 hours ran past 180 s, about 57 minutes of game time. A fresh colony and site
  now take 32 s; they took 205 s. (Transcripts; SteveH1, 9:01 PM.)
- WSL on Guardian loses starts of Windows programs under load, for about 10 s each. 35 of 240 were lost with 8 at once, and
  none of the 35 commands ran. The HanSolo tool `rb.sh` now makes such a call again; before, it answered with nothing.

## 2. The headless lane

The engine's own switch `-Headless` starts the game with no window, no graphics device and no sound. Promises:
`boundary.md`. Guide for the builders: `~/hansolo/field_guide/machines_and_games.md`, "Headless games".

**The proof with a real build.** HanSolo's Shipworks run waited for Steve3 with scripted proofs for bars 1 to 13. A copy of
that run did the sitting on SteveH1 at 8:55 PM. Shipworks got Steve3 and did the same sitting in a window at 9:00 PM. **Every
verdict was the same in both games**: the same passes, and the same two failures (`Pulse_Read`, `Shaft_Stage`). (The two
`sitting.log` files.)

| reading on SteveH1 | value | source |
|---|---|---|
| Start to bridge, 20 to 28 mods | 41 to 68 s; the first start 81 s (SteveH2: 113 s) | `rw_game.sh up --wait` |
| Fresh colony and a 200 by 200 site | 32 s | `fresh.sh`, 9:01 PM |
| The 17 proofs of Shipworks | 40 s, 0 log errors | `sitting.sh`, 8:55 PM |
| Memory | 0.7 to 1.0 GB at the menu, 1.3 to 2.1 GB on a map; a windowed game used 3.3 to 4.8 GB | `Get-Process`, private bytes |
| Graphics memory | none | `nvidia-smi` |
| Processor at rest | 0.01 core at the menu, 0.14 to 0.28 on a paused map; before the pacing, 1 to 2 cores | process time over 5 s |
| Speed of a tick run | 757 ticks per second over 111 s | `jawa/safe_advance` |

**Did the four windowed games become slower?** By about 1%. SteveH1 ran ticks at full speed and stood idle by turns for
5 minutes. The windowed games drew 58.1 to 59.5 frames per second beside a busy SteveH1 and 59.3 to 59.7 beside an idle one.
The longest frame gap in a 5 s sample grew on Steve1 (65 to 147 ms) and Steve3 (38 to 132 ms). All four were paused, so their
tick time beside a busy headless game is UNMEASURED. (Each game's own `JawaBench/tps` record.)

**Both headless games ran at the same time** at 9:50 PM and answered. Guardian then had 65 to 67 GB of memory free.

**First use by a build on its own.** Shipworks claimed SteveH1 at 10:05 PM for state proofs, and Steve3 at 10:07 PM for its
pictures and speed. Before that, Bazaar had refused the offer because its `GAMES.md` did not name SteveH1. The offer now says
that a run may take the game all the same.

How a run gets one: `harness/wait_lock.sh headless`, or by name, `GAME=SteveH1 tools/claim.sh`. No plain `--any` claim and no lane job gets a headless game. When a run
waits for a held windowed game, HanSolo's lock door prints `OFFER`, or `TAKE IT` when the run's `--for` says "no picture".

## 3. A fifth windowed game on Guardian

**It does not fit now.** The rule is that of `design/RimMandrake/stevedesktop_fourth_game_2026-12-14.md`.

| part | reading of 2026-12-23, evening | room |
|---|---|---|
| Memory | 65 to 67 GB free with four windowed and two headless games; the rule needs 47.8 GB | yes |
| Graphics memory | 4.0 to 4.8 of 11.3 GB used; one more game needs up to 2.1 GB | yes |
| Processor | 62% to 99% busy, one-second samples, while games load | no |
| Hard disk | the games' one hard disk was 97% to 100% busy in an install copy (rule page); SteveH2's copy took 5.5 min | tight |

The processor feeds every game's load, and loads are already the largest silent cause. A headless game costs less than half
the memory and no graphics, so state bars should go there first. Read the processor again when builders use both headless
games for a day. No fifth windowed game was started.

## 4. What would give more, in order

1. Use the headless games for state bars, so that a windowed game is held for looks only.
2. Give the HanSolo runs a new copy of the RimMandrake tools. Since 2026-12-23, `game_lock.py` shows each hold that runs past
   its asked time, to its holder and to the runs that wait (`design/specs/2026-12-23-hold-past-its-time/boundary.md`). The
   frozen copy that the HanSolo runs use is older.
3. Use the games on Nomad for state bars from Archmagi (`NOMAD_TRIAL.md`, "How a run uses NomadH1").
