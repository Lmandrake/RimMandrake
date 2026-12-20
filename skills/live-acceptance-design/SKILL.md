---
name: live-acceptance-design
description: Design and steer a RimWorld mod's live acceptance pass (Stage 6, the quiet range, scene chains, a visit) so that its faults are seen, explained and fixed fast - each fault printed with its reason when it happens, the reading that names a cause taken at the fault, each fix proven by the smallest live probe before the next full pass, a person who knows RimWorld asked when the cause is how the game behaves, one pass that lists every fault, a fixed and healed cast, the mod's hazards held between scenes, a frozen process, the cheap offline checks first and a stop rule. Use when planning a live plan or range.json, before the first rehearsal of a mod, when a rehearsal or visit has failed more than once on staging, harness or site faults, when a live pass has run for hours with no counted row, when a fault's cause is game behaviour and not our code, and when deciding which live checks to run or skip.
---

# A live acceptance pass whose faults are seen, explained and fixed fast

A live acceptance pass is the set of live scenes that decides a mod version's locked bars in a running game. This skill
is about the design and the steering of the whole pass. The mechanics of one proof, one row and one scene contract are
in `skills/live-debugging-proof-harness/SKILL.md`. Read that skill too.

**Words.** A **pass** is one run over the whole shared range: a rehearsal
(`python3 src/RimMandrake/Utils/range_live.py rehearse <Mod> --game <Game>`), which stages and reads every scene, lists
its faults and saves the range, or a visit (`range_live.py visit <Mod> --game <Game>`), which replays a saved range that
read FIXTURE_READY and gives the verdict rows. An **attempt** is one pass or one probe. A **root** is one cause of
fault; one root can show as several fault lines. A read group that shows `worst=None` returned no reading (UNMEASURED).

**The shared range is the user's design.** The scenes share the range, its save and its maps, so that the game is used
efficiently (the user, 2026-12-14: "I told it to make efficient use of scenes so I caused that by design"). The verdict
comes from the full shared range. A mod advances only when every check passes, so one stopped check and all stopped
checks stop the mod alike. Never treat the sharing as the fault, and never write verdict rows for some scenes while
the others are repaired: the `--scene` options of `rehearse` and `visit` are repair aids, not a way to the verdict. The
order of scenes inside one pass is free (settings scenes last, judged scenes' looks first). The fault is slow diagnosis and slow response (the
user, 2026-12-14: "What is wrong is the inability to swiftly diagnose what's wrong and do something about it").

**The measure is three times for every fault:**

- **seen:** from the start of the attempt to the moment the fault is seen;
- **explained:** from seen to the moment the cause is known;
- **fixed:** from cause known to the moment a run on the game proves the fix.

LeaningScrub visit 1 (64 faults timed from the out folders and the driver's transcript, table in
`references/history.md`):

| era | faults | seen: median, worst | explained: median, worst | fixed: median, worst |
|---|---|---|---|---|
| stop at the first fault (r1 to r48) | 43 | 7 min, 21 min | 1 min, 113 min (1 not explained at the time) | 10 min, 440 min (4 not yet proven or not timed) |
| one pass that lists every fault (r49 to r54) | 21 | 68 min, 154 min | 10.5 min, 133 min (1 not explained at the time) | 224 min, 295 min (10 not yet proven or not timed) |

Each fault of the first era was fast, but the attempts found them one at a time: the first 34 roots took 7 hours. The
one-pass era found 1 to 7 faults per pass, but saw each fault about an hour late and proved each fix nearly 4 hours late. Cut all
three times; the sections below say how.

The evidence behind every number below is in `references/history.md`.

**Telemetry first.** Before you measure a pass, a fault or the game again, query the recorded telemetry (`skills/telemetry/SKILL.md`; the command runs on Archmagi and on SteveDesktop):

- where the bridge time of a pass went: `src/RimMandrake/Utils/telemetry/telemetry bridge --since 3h --game <Game>`;
- who was downed or hurt, at which tick: `src/RimMandrake/Utils/telemetry/telemetry events --kind vitals_trigger --since 3h --game <Game>`;
- the game's tick time and events around a fault: `src/RimMandrake/Utils/telemetry/telemetry at "<HH:MM>" --span 2m --game <Game>`.

Telemetry does not yet record a pass's phases, its faults' clock times or a settings revert
(`skills/telemetry/SKILL.md` §What telemetry cannot answer yet).

## Where these rules hold

- These rules hold for every mod whose live checks run on the quiet range or in scene chains, and most strongly for a
  mod with many scenes, many maps and hazards that act by themselves (venom, fire, sleepers, lures, spreading plants).
- For a mod with one or two scenes and no hazard of its own, the gain is small: DirectSun's rehearsal 9 read 0 range
  faults in about 65 minutes.

## The lessons

- **The apparatus fails far more often than the mod.** LeaningScrub visit 1: 60 rehearsal attempts in 26 hours on one
  game and one Opus run gave 0 counted rows. The 60 attempts found 66 root faults: 2 in the mod (a 99.7 s tick and a
  save that wrote null keys), 61 in our scripts or staging, 1 reading, 2 environment stops. GimmeSomeSlack and FlowWorks
  on 2026-10-11: 1 mod fault in 12 findings. Plan a first pass to find apparatus faults fast. The mod faults come after.
- **Random staging is a fault source, not a test.** 12 of 66 roots came from a generated cast, generated wildlife or a
  generated map: a backstory that disables Hauling or Hunting, a teenager whose body size equals a threshold, a frail
  pawn with an old gunshot, a Hare with an old wound, wild animals on side maps, flying wildlife.
- **The mod's own hazards act on the staging between scenes.** Contact venom scratched residents standing on their own
  vines, a lash killed immune residents, lure fruit grew and a Sleeper woke, all while nobody read.
- **State is lost at every load and every map switch.** 8 of 66 roots. A bridge load closes the session, and the
  bridge then puts back every mod setting that the session's driver wrote. A multi-map driver closes the session at each
  map switch. RimWorld ticks once after every load under the shipped settings: on the vine range that tick scratched 30
  of 48 residents per load until the hold was written over the load.
- **Our own process moves under a running pass.** The run's own publishes synced its clone past the deployed build, and
  the judge payload was refused for 4 scenes. A deploy shipped `.pytest_cache`, and the payload was refused for 6 of 7
  scenes. A test-lane job took the kept game during a 4-minute release. Stale derived records (`build_state.md`, phase
  producer hashes) refused gates.
- **A full pass takes 1 to 2.5 hours, and most of it is loading.** In rehearsal 50 the reads took 103 of 136 minutes,
  because each read loads the 115 MB range save. So a fault seen only at the end of a pass is seen about an hour late,
  and a fix proven only by the next pass is proven hours late (§Fast to see, §Fast to fix).
- **The user's rule (2026-12-13):** test everything, then repair all the faults at once; while the offline tests are
  fast, always run them first, to save the expensive live time; use the game more efficiently rather than give every
  run its own game.

## Fast to see

- **A pass prints each step and each fault as it happens.** Each staging step, each null and each read writes a line
  to its out file at once: the phase, the scene, the map and the time. Each fault writes its class and its reason at the
  moment it happens, not with the record at the end. On LeaningScrub the rehearsal printed almost nothing while it ran (a pass took
  64 to 153 minutes), and the driver wrote "The rehearsal prints nothing while it stages, which is normal" at 74 minutes. In
  rehearsals 50 and 51b a scene family read `worst=None` at 55 and 57 minutes, and its reason came with the record 81 and
  97 minutes later.
- **Silence is a fault of the instrument, not a sign of health and not a sign of a hang.** On 2026-12-14
  `range_live.py rehearse` still prints its record only at the end (the page's machinery list). Until it prints as it
  goes, do not stop a silent run (§NEVER: read the clock twice); read the out file so far and make read-only reads of
  the live game (`jawa/list_pawns includeHealth`, the mod's settings read, a screenshot; nothing that writes, saves or
  advances), and put the instrument's repair in the next repair batch. The machinery list is in
  `design/RimMandrake/mod_testing_lessons.md` §Machinery that still lets this happen.
- **One pass lists every fault it can reach.** Only a fault that poisons what follows (the game or a range map gone,
  the save not made or not loaded) ends a pass. Stopping at the first fault found one fault per attempt: 40 attempts.
  The one-pass rehearsals found 6, 7, 2, at least 4, 2 and 1 faults per pass.
- **An attempt that can no longer give a verdict still lists faults.** Rehearsals 50 and 51b went on after their first
  failed family and found 6 more faults and 1 more fault. Ending them at the first failed family would have lost those.
  Explain the seen fault while the pass goes on (§Fast to explain).

## Fast to explain

- **Take the reading that names the cause at the moment of the fault, and put it in the fault line.** Where the reading
  came with the fault, the cause was known in 0 to 4 minutes: the damage log named the tick of the venom pass (4 min),
  stale producer hashes (2 min), the size of a look packet (4 min). Where it had to be rebuilt after, the cause took
  57 minutes, 13 hours, or 14 hours across five attempts:
  - a downed or hurt pawn: what hurt it, at which tick, and its hediffs (rehearsal 47d's refusal named no pawn; the
    frail generated resident behind it was found on rehearsal 52, 13 hours later);
  - a setting that changed: which write or which session close put it back, and when (the venom hold was lost at a
    stage reload, at a map switch, at later stages' reloads, and at the load tick; each place was found by one more
    attempt of 20 to 154 minutes, 14 hours from first seen to the last proof);
  - a refusal: its own failure text, the files that differ, the pawn and its state (rehearsal 50's vine refusal dropped
    the frame's failure text, so its cause could not be read from the record);
  - a slow tick: the time of each component (rehearsal 47c's first error was hidden by the cleanup's error; three
    companion builds of timing tools came before the cause, 57 minutes).
- **Explain a seen fault while the pass goes on.** Read the out file so far and make read-only bridge reads on the live
  game (one read of the static error set took one call). Never wait for the record at the end to explain a fault you
  have already seen.
- **Read a finished attempt at once.** Never put the read of an attempt behind another long wait. Rehearsal 47's gate
  refusal waited 56 minutes behind a fresh read launched beside it; rehearsal 47b's orphan session waited 113 minutes
  behind four fresh reads; the driver once sat idle 48 minutes waiting for readers before a redeploy.
- **Read the first fault, not the last traceback.** A rehearsal's cleanup can raise a second error that hides the first.
  Read the record's `why` and the null readings' interferers.
- **When the cause is how the game behaves, ask a person who knows RimWorld** (§Call in a person who knows the game).

## Fast to fix

- **Prove each fix with the smallest live reproduction first.** Probe the fault itself on the live game: time the slow
  tick again, load once and count the hurt residents, stage one scene alone (`rehearse <Mod> --game <Game> --scene <S>`,
  a repair tool; 51 of 66 roots were local to one scene). Then the next full shared pass gives the verdict. A direct
  probe proved the 99.7 s tick fix in 10 minutes (1.9 s after) and the load-tick hold in about 10 minutes (30 of 48
  residents hurt, then 0 of 48). A fix proven only by the next full pass took 185 to 440 minutes. A one-scene
  `--scene` staging was not yet timed live on 2026-12-14 (before a44ed666ff it cost 35 to 70 minutes): prefer a direct
  probe of the fault, and time your first `--scene`.
- **Probes and repairs run between passes,** on the game you already hold, inside the same game lock: a pass holds the
  game while it runs, so you diagnose during it (read-only) and probe and repair after it ends.
- **Repair every fault of a pass in one batch**, each repair test first (red on the parent, green after). Then one
  publish, one deploy, and the next pass. Repair the class of a fault, not its instance: a family that comes back after
  its fix (generated cast, state lost at a reload) was repaired as an instance.
- **Bring the gate's records current inside the batch.** Rehearsal 49's six fixes waited about 70 minutes on a stale
  `build_state.md` that the gate refused and on fresh reads before the redeploy. Read `report_cards.py live-gate <Mod>`
  right after the publish, and start the fresh code reads (`fresh_reader.py`) in a scratch clone beside the next pass, not before it.

## Call in a person who knows the game

RimWorld is a complex game, and the user knows it as a long-time player and as the designer of our mods (the user,
2026-12-14: "This is a complex game. I'm sure I could have helped."). On LeaningScrub visit 1 nobody asked. These
questions would have saved attempts:

| attempts | the question | what it would have saved |
|---|---|---|
| r11 (a generated colonist could not haul), then r15, r28 to r29, r33, r44 to r45, r47d, r52 | "What about a generated colonist or animal can differ in a way that stops a staged job?" A player lists backstories and traits that disable work, Biotech ages, old wounds and chronic conditions, old animals. | 7 stop-at-first attempts (r15, r28, r29, r33, r44, r45, r47d, about 80 min) and two of rehearsal 52's four roots; the fixed cast of c7e479e279 covered backstory, age and traits but not hediffs |
| r17 to r19 (an ordered Sow fails on a reachable soil cell) | "Why would a colonist refuse to sow a cell beside a tree?" Trees block sowing in the cells next to them. | r18 and r19 (13 min) and two wrong guesses |
| r23 to r25 (a killed pawn's knife is missing) | "When a pawn dies, where does its weapon go?" It drops beside the corpse. | r24 and r25 (14 min) and one wrong guess |
| r41 to r42 (power armor is never worn; then `Gun_HuntingRifle` is no def) | "Which armor and guns does our Cherry Picker list cut, and what does vanilla call its rifle?" The user curates that list. | r42 (17 min) |
| r9, then r49 (wild animals on generated maps hurt or fly) | "What does a generated map bring that acts by itself?" Wildlife, flyers, ruins with traps, storyteller events. | the r49 wildlife root [guess ~60%] |

For the venom hold lost at loads (5 attempts, 14 hours), the cause was engine and bridge internals (a session close
reverts settings; `PauseOnLoad` ticks once after a load). Whether a person would have named those is unknown.

**The trigger.** Ask the user when one of these readings holds:

- the cause of a fault lies in how the game behaves (vanilla, a DLC, a list-mate mod or our curated lists, or the mod's
  design intent), not in our code, **and** the first explanation failed: one wrong guess, or the same fault on the next
  attempt;
- a family of faults comes back after its fix: ask "what else of this kind is there?";
- three attempts in a row found no MOD root (§The stop rule).

**The question holds:**

- what we saw, in plain words, with its evidence;
- one picture (a capture, by its full native path) or one reading;
- two or three options in plain words, what each would change, and our recommendation;
- `IF NO ANSWER I WILL: <a default inside our authority>`.

**The route.** Post the question as a note on the item that your brief names, from the scratch clone, starting
`QUESTION FOR HIM:`
(the visit's item; `python3 src/RimMandrake/rimflow/cli.py note <ID> --text "QUESTION FOR HIM: …" --why "<the trigger>" --publish`). The Conductor puts it to the user
as a card (`src/RimMandrake/rimflow/roles/conductor_cards/card_for_owner.md`). The form is the builder's
(`src/RimMandrake/rimflow/roles/builder.md`, "Ask the user when the user's answer would change what you build").

**The run goes on while it waits.** Act on the default at once. The default is an act that does not rest on the failed
guess (go on with the other faults, skip that job in the staging), never a second guess. Work the other faults of the pass, the offline checks
and the next batch. Read the answer before each new attempt, and say in the next note what it changed.

**Why the runs did not ask, and why this is allowed.** `design/RimMandrake/delegation_policy.md` §1 makes a MOD, SITE or
HARNESS call `technical`, a class that agents decide alone, and its Evidence-for-Ask rule says to take the obvious answer
instead of pausing. The runs read a question as a pause and their own guess as the obvious answer. The same rule allows an
ask with "concrete evidence against the obvious answer: a record, a measurement" that shows that "the user's insight,
ability, knowledge or judgment would give a much better answer". The record of a failed explanation (a wrong guess, a
returning family) whose cause lies in game behaviour is that evidence: put it on the question. The question is not a
pause, because the run goes on.

## ALWAYS, in the order of a pass

1. **Run the cheap offline checks before you take a game** (table §Cheap checks). The live gate
   (`python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>`) refuses while the offline stage check is red.
2. **Use a fixed cast, never a random one.** The scene library's fixed cast (`src/RimMandrake/Utils/scene_cast.py`)
   gives each humanlike two backstories that disable no work, age 30 and no work-disabling trait. Heal every cast pawn
   and every staged animal at stage: generated hediffs (old gunshots, frail, bad back, cataracts) are not covered by the
   backstory fix; a range saved before the heal is staged again by the next full rehearsal. Lock the apparel of a pawn whose apparel a null census counts. Clear wild animals on every range map
   after its census. Stage later rehearsals from the saved cast fixture. A scene keeps a random pawn (`story='random'`)
   only when its bar is about pawn variety, and says so in its contract.
3. **Hold the mod's hazards between scenes and lift them for each read.** Declare the held switches (`hold_settings`)
   and the natural churn (filth, plant spread on side maps) in `design/concepts/<Mod>/version/range.json`; never
   hand-clear them. Write the hold again after every load and every map switch, and hold it over the tick that every
   load runs (`range_live.guard_load_tick`). A settings write carries the session driver, or the bridge refuses it
   NOT_THE_DRIVER. This hold is the range's own, declared and lifted for each read; it is not a settings scene in the
   sense of §NEVER (a scene whose bar writes a setting).
4. **Rehearse the staging before any judge.** A rehearsal gives no verdict on the mod
   (`python3 src/RimMandrake/Utils/range_live.py rehearse <Mod> --game <Game>`). The rehearsal lists every fault with its class
   and goes on. Start a judge (`judge_beside.py`) only on a range whose rehearsal reads FIXTURE_READY.
5. **Explain each fault from the reading taken at the fault** (§Fast to explain), while the pass goes on.
6. **Prove each fix by the smallest live reproduction, then repair in one batch** (§Fast to fix). The verdict comes from
   the visit on the next FIXTURE_READY rehearsal of the full shared range.
7. **Ask a person who knows RimWorld when the trigger holds** (§Call in a person who knows the game), and go on.
8. **Freeze your own process while a pass runs.** Hold the game through one `game_lock.py run` over the whole sequence
   of scripts (repair, build, deploy, list swap, launch, rehearse), and never release it for a short gap. Write notes,
   bridge takes and summary lines from a separate scratch clone, never from the run clone. Make no publish from the run
   clone, and start no fresh code reader in it (`fresh_reader.py` commits its repair into the clone it runs in), while a
   pass runs, and from the start of the rehearsal that the visit uses until the visit's rows are written
   (`maturation.py live-row`). The repair batch publishes between passes, after one pass ends and before the next
   starts. Make the scratch clone with `python3 src/RimMandrake/Utils/scratch_clone.py clone <purpose>`, never
   as a worktree.
9. **Check what the game runs before you write a row.** `scene.py` refuses a missing mod or a wrong build by itself
   (MOD_NOT_LOADED, WRONG_BUILD), and `range_live.py` refuses a loaded list that differs from the configured one. A
   modcheck chain or a hand script checks nothing: read the list
   (`python3 src/RimMandrake/Utils/testq/tier_load.py check --tier <tier>`) and the build
   (`python3 src/RimMandrake/rimflow/build_match.py loaded`) yourself. After a hand-swapped list, run
   `maturation.py game-repair <Mod> --game <Game> --kind visit`. Before a rerun batch after a change to shared scene
   code, deploy (`maturation.py game-repair`) and take a fresh build identity (`build_match.py identity`), or the reruns
   do not count.
10. **Write a first-pass FAIL row of a visit as UNRESOLVED until it is diagnosed.** The Stage 6 reader counts a MOD FAILURE row against
    the check under any later PASS.
11. **Write one line per fault in the visit's `SUMMARY.md`:** the attempt, its class (MOD, SITE, HARNESS) and family,
    and the four clock times (attempt start, seen, cause known, fix proven). Then apply §The stop rule.

## NEVER

- Never stage an acceptance scene on generated pawns, animals or map content that you have not fixed, healed or
  cleared. A generated map is acceptable only when the generation is what the bar reads, and then the scene reads it as
  a reading, not as a staging gate (the venomvine island regenerated 8196 against 8243 plants on the same tile).
- Never wait for the end of a pass to learn why a fault you have already seen happened.
- Never let a refusal drop the reading that names its cause (the pawn, the failure text, the differing files).
- Never wait for the next full pass to learn whether a fix works. Probe it or stage its scene alone first.
- Never guess the same piece of game behaviour twice. After one wrong guess, ask (§Call in a person who knows the game).
- Never restart a long attempt for each single fault. List every fault in one pass.
- Never publish from the run clone while a rehearsal or visit depends on its HEAD. Start no fresh code reader there
  either: `fresh_reader.py` commits its repair into the clone it runs in.
- Never trust a settings hold across a load or a map switch.
- Never chain a game-state change after a command that can refuse with `;` (`./game down; modset_builder --apply`):
  chain with `&&`, and take the game before any ModsConfig write.
- Never stage a def by a guessed name, or a def that the Cherry Picker SHIP list cuts. A cut def fails with no log line
  (a cut armor was never worn) or passes live and then never ships. `stage_check.py` refuses both.
- Never rerun live rows only because a record, hash or stamp voided them. First compare what the game returned.
- Never land a fix to a shared scene wrapper in the middle of a visit unbudgeted. Such a fix reruns every check that
  the wrapper reaches. Read `maturation.py next <Mod>` after a trial build to see which rows the fix voids. Repair in
  the chain's own functions, and put the shared fix in `polish.md` until the visit is decided. A fix outside every
  locked bar goes to the next-version list.
- Never send a judge to a range whose staging has not rehearsed clean.
- Never run a scene that writes a mod setting before scenes that must run clean in the same game process: settings
  scenes go last, `scene.py accept` and walk saves run on a fresh process, and a check's real run goes before its plant
  when the plant writes a setting.
- Never stop a long run as hung on silence alone. Read the game clock twice and `jawa/safe_advance action=status` first.
- Never put two long blocking calls in one parallel tool batch when the next step needs only one of them: the batch
  returns when the slowest call ends (about 55 minutes lost once).

## Cheap checks: run them every time

Each costs seconds and has caught a fault that a live attempt then did not have to find. Run the offline ones before
taking a game, the game reads (the list, the lock) before the first pass, and all of them again after any repair
batch.

| check | cost (measured) | what it catches |
|---|---|---|
| `python3 src/RimMandrake/Utils/stage_check.py run <Mod>` | 10.4 s (LeaningScrub, 49 scene sources), 6.2 s (DirectSun) | defs that are cut or do not exist, bridge tools that do not exist, argument shapes and ranges that the companion refuses, plant, terrain, race and backstory facts; found Gun_Revolver, Sheep, Plant_TreePine, Deer and `get_game_info` called under the wrong tool prefix on its first run |
| `python3 src/RimMandrake/Utils/northstar_driver/lint_calls.py <scene files>`, and the mod's `northstar/selftest_bridge_args.py` where it has one | 0.1 s | calls that the real bridge refuses; FlowWorks visit 1 spent 13 live runs reading UNMEASURED on such calls |
| the mod's offline selftests, the range adapter's selftest included | seconds | scene and bar lists that differ from the live plan, staging geometry (a conduit under a turbine is wiped at the next load) |
| the count of cases that a selftest ran | none: read its `Ran N` line | a runner that counts cases and runs none (`selftest_saved_range.py` printed 24 and ran 0) |
| `python3 src/RimMandrake/<Mod>/selftest_phase_producers_current.py` (where the mod has one) | 0.1 s, 149 cases | stale producer hashes in `judge_look_scenes.json`; 16 of 17 were stale and poisoned rehearsal 52. Regenerate with `saved_family_frames.py --merge-existing --phase-matrix` after any producer edit |
| `python3 src/RimMandrake/Utils/range_live.py check <Mod>` | 22 s | a stale range fingerprint before you spend a visit on it |
| `python3 src/RimMandrake/Utils/testq/tier_load.py check --tier <tier>` | not measured; one bridge read | a game left on another list (a FlowWorks row on a 28-mod list decided nothing) |
| `python3 src/RimMandrake/rimflow/game_lock.py query <Game> --json` | under 1 s | a game kept for another visit; your hold read as true |
| one planted fault per new check, seen red before the counted row | one extra run of one scene | a proof that computes from constants or defs and cannot go red (5 FlowWorks proofs) |
| one screenshot before blaming a scene | seconds | a game that ticks but no longer renders; a capture of bare ground because the walk save was not loaded |
| `python.exe -c "import <module>"` from the mod folder | seconds | a verdict that imports an offline model the game host lacks (numpy) |

## Checks not worth their cost

| check | cost (measured) | what it bought | do instead |
|---|---|---|---|
| the next full rehearsal as the only proof of a fix | 64 to 153 min a pass; 185 to 440 min from cause known to proof | the proof came hours after the fix | a live probe of the fault, or `rehearse --scene <S>`; then the full pass for the verdict |
| stop-at-first-fault attempts | 3 to 21 min each, 40 attempts | one root each | one pass that lists every fault |
| waiting for the record to explain a fault already seen | 81 and 97 min (rehearsals 50 and 51b) | nothing the fault line could not have printed | the reason in the fault line; read-only reads of the live game |
| rerunning rows that a stamp voided | Ignition: 1,047 reruns | 0 verdicts changed; 77% of readings bit-identical | compare the returned readings first |
| a full rerun after a fix to a shared wrapper mid-visit | Graffiti: 30 counted rows voided by one small fix | nothing the fix's bar needed | repair in the chain's own function; shared fix after the visit |
| a guard job that reruns though nothing it reads changed | Steve2: 4 runs in 100 min, each PASS 9 | nothing new | rerun only the checks a change touches (`CLAUDE.md` §After a change) |
| a second walk look of a build already known flawed | one game | nothing; the user stopped it on 2026-12-13 | fix, then one look |
| a judge on a range that has not rehearsed clean | a fresh judge per scene | refusals of the staging, not the mod | rehearse first |
| a flight smoothness verdict from stills | any | stills show airborne state, track and speed, not animation smoothness | a state read, plus the user's eye for smoothness |
| another game for every run | a machine's capacity | the user: this "is solving the symptom" | spend fewer game hours per verdict |

## Bad outcomes and the mechanism that avoids each

| outcome | how it came about | mechanism |
|---|---|---|
| a day of rehearsals with no counted row | each fault was seen at the end of a pass of 1 to 2.5 hours, its reason came only with the record, its cause was rebuilt after, and its fix was proven only by the next full pass | faults printed with their reason as they happen; the cause reading taken at the fault; each fix proven by a probe first; a person asked on game behaviour |
| a staged scene poisoned by its own cast | generated backstories, teens, wounds, old animals | fixed cast, heal at stage, saved cast fixture |
| the null readings spoiled by the mod working | hazards left on between scenes | `hold_settings` in range.json, lifted for reads |
| the hold silently lost | a load or a map switch closes the session and puts settings back; the load tick runs under shipped settings | write the hold after every load and map switch; `guard_load_tick` |
| a fixture that replays a once-only event at every reload | Pyrelands' opening front saved before it fired | settle with the event's switch off; probe the fixture's fire and threat count before a pass |
| a long scene meets the site's own hazard | Pyrelands' Burn arrived about two game days in: 2,420 fires, 60 s call timeouts | hold the whole hazard set off in any long scene whose bar is not that hazard (one clock switch alone was not enough); find a stall's cause with a bare-fixture timing probe before touching chunk sizes |
| a hold that changes what the scene reads | a weather lock held off the fire's own rain: share 0.95 held, 0.58 on the biome's weather | hold only what the scene does not read; read a clause only on hours the hold does not decide; list each hold on the row |
| rows refused because our own clone moved | notes published from the run clone; a reader's repair committed into it | scratch clone for notes; fresh reads after the rehearsal the visit uses; rows before any publish |
| the kept game taken by another queue | a 4-minute release between two scripts | one lock over the whole sequence; read `query` for "kept for" |
| rows that do not count | a list-mate rebuilt mid-visit; reruns on an old deploy | read the build and the list before rows; deploy before a rerun batch |
| every later scene stamped TUNED | one settings overlay taints the whole game process | settings scenes last; fresh process for `accept` and walk saves |
| a setting left changed after a failed chain | the suite skips its restore after a failure | restore in a `finally` through the session |
| a random biome read as the mod's FAIL | a lane route on "whatever quicktest map comes up" | site `biome:<BiomeDef>` with a sweep |
| a game-wide pause mid-scene | the faction-naming dialog, a research letter | name the colony; close the letter only when the project reads finished |
| a healthy run killed as hung | a long chain prints nothing until it ends (an instrument fault, §Fast to see) | read the clock twice before stopping |
| attempts spent on wrong guesses about the game | the run decided game behaviour alone | §Call in a person who knows the game |

## What acts on a staged map by itself

A null reading or a long scene meets each of these unless the staging removes it. Remove it at stage, or declare it.

- Wild animals that map generation spawns, on the primary map and on every side map; flying wildlife on Scrub maps.
- Odyssey's ancient drone traps in generated ruins (`HunterDroneTrap`, `WaspDroneTrap`): the isolated quiet-site profile
  keeps them, and hostile drones stopped a 20-day journey after 420 ticks. A site that sends colonists into ruins
  removes the traps itself.
- The storyteller: a calm site load leaves it running. Hold it off inside the scene's settings transaction for any
  advance.
- Pausing windows: the faction-naming dialog of an unnamed generated map (it also moves the current map), and the
  letter of a finished research project.
- Leftovers of an earlier chain on the same map. `modcheck run` starts a quicktest only when no map is Playing, so its
  chains, and runs one after another, meet the earlier chains' pawns, settings and leftovers: on WreckedMachines a
  leftover failed 6 of 7 chains of one batch, and each passed on a fresh map. Clear the leftovers at stage, or start the
  run on a fresh debug map (`rimworld/go_to_main_menu`, then `rimworld/start_debug_game_ready`).
- Vanilla removes a Camp map that holds no free colonist within about 900 ticks. A drafted colonist holds it; a player
  animal does not.
- A drafted pawn that only waits is undrafted after 10,000 ticks with no threat (details:
  `skills/live-debugging-proof-harness/references/sites-and-timing.md`).
- Since Ignition 0.3.0, every lit hearth throws sparks: torches in a roofed room of dry grass set it alight about 24,000
  ticks later. Light a capture with torches spawned just before it and destroyed after.
- A mod setting is a static of the game process, not of the map or the config file. A fresh quicktest map does not
  reset it, and `scene.open` resets settings to defaults, so a setting written before `scene.py accept` does not hold:
  put it in the scene's needs overlay and read it back at the deciding tick.

## Judges in a pass

- A judge's refusal of a scene costs a judge and a retry. Send judges only to a range that rehearsed clean.
- Inside a visit, stage the judged scenes and start their looks first: a look starts only when the host is under its
  load line and has a free Claude slot, and on 2026-12-10 no try started for 50 minutes.
- Retry a look only on `loop.cause == 'wait'`. A STOPPED after a sealed refusal is a verdict; a retry on it starts a
  second judge on unchanged evidence. Retry no more often than every 90 seconds, and keep the game staged: each try
  writes a row to `version/judge_looks/verdicts.jsonl` (30 tries, 30 rows to land). Read the `why` text, not the load,
  to know which gate refused.
- Check the size of a look's packet before a long wait: four reads of a walled 40 x 40 yard came to 129,923 characters,
  and a whole-bay station census came to 280,573, over the 120,000 guard.

## The stop rule

After each attempt, compare the attempt with the attempts before it.

- **Converging:** two passes in a row that reach every scene unpoisoned, each with at most one new root, and no root of
  a family that was already fixed once. Go on.
- **Early passes:** two or more new roots per pass, fewer than the pass before, and no family that comes back. Go on.
- **Not converging:** two or more new roots per pass and not fewer than the pass before, or a family that comes back as
  a new instance. Stop repairing
  instances. Change how the pass is run: fix the random source, add the missing settings hold, add the reading that
  names the cause at the fault, and ask a person who knows the game what else of that family there is.
- **Not finding the mod:** three passes in a row with no MOD root. The pass is now testing our apparatus. Write a
  PROGRESS note with the root table (attempt, class, family, the three times), ask the user (§Call in a person who knows
  the game), and run `rimflow pilot <ID>`: three non-pass runs in a row send the item to a Test Pilot (`CLAUDE.md` §How
  we debug).
- **A rehearsal failed three times on staging faults:** list the roots by family. A family seen twice is a class: fix
  the class (the cast, the hold, the reload), not the instance. Prove the fix on the failing scene alone with `--scene`.
  Look for a cheap offline check that would have caught each root, and add it before the next game hour.
- When "not finding the mod" holds, it wins over every other case.
- The stop rule decides how the pass is run, never a mod's bar: a looser bar is the Conductor's act.

## Related skills

- `skills/live-debugging-proof-harness/SKILL.md`: one proof, one row, the scene contract, the outcomes, the quiet range.
- `skills/rimbridge/references/traps/lifecycle.md`: what a load, a map switch and a session close do to held state.
- `skills/live-debugging-proof-harness/references/quiet-range.md`: the range commands, the save, the load and the
  mechanics of a rehearsal.
- `~/dev/MandrakeWorkflows/skills/test-pilot-sitting/SKILL.md`: the method of one live sitting, and when the apparatus
  is the subject.
- `~/dev/MandrakeWorkflows/skills/mutate-your-checker/SKILL.md`: see a check go red before you count its PASS.
