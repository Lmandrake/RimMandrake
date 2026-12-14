---
name: live-acceptance-design
description: Design and steer a RimWorld mod's live acceptance pass (Stage 6, the quiet range, scene chains, a visit) so that it is cheap to fail and each game hour buys verdict rows - small independent scenes, a fixed cast instead of random pawns, the mod's hazards held between scenes, a fault that blocks only its own scene, a rehearsal of the staging alone before any judge, the cheap offline checks first, a stop rule when attempts stop finding mod faults, and cost per verdict as the measure. Use when planning a live plan or range.json, before the first rehearsal of a mod, when a rehearsal or visit has failed more than once on staging, harness or site faults, when a live pass has run for hours with no counted row, and when deciding which live checks to run or skip.
---

# Designing a live acceptance pass that is cheap to fail

A live acceptance pass is the set of live scenes that decides a mod version's locked bars in a running game. This skill
is about the design and the steering of the whole pass. The mechanics of one proof, one row and one scene contract are
in `skills/live-debugging-proof-harness/SKILL.md`. Read that skill too.

**The measure is cost per verdict.** A verdict is a PASS or FAIL row that the Stage 6 exit counts. The cost is the game
hours that the pass held a game, and the weighted tokens of the run that drove it. A pass that runs all night and
writes no counted row has an infinite cost per verdict, however many faults it repaired.

The evidence behind every number below is in `references/history.md`.

## Where these rules hold

- These rules hold for every mod whose live checks run on the quiet range or in scene chains, and most strongly for a mod with
  many scenes, many maps and hazards that act by themselves (venom, fire, sleepers, lures, spreading plants).
- For a mod with one or two scenes and no hazard of its own, the coupling and the randomness cost little: DirectSun's
  rehearsal 9 read 0 range faults in about 65 minutes. The rules still hold there, but the gain is small.
- A range whose scenes share one map (WreckedMachines: bays on one map) needs isolation by bay rect, not by map. A
  leftover of one chain on a shared map failed 6 of 7 chains of one batch; each passed alone on a fresh map.
  `modcheck run` starts a quicktest only when no map is Playing, so its chains, and runs one after another, share one
  map with the earlier chains' pawns, settings and leftovers. Run each chain after a fresh debug map
  (`rimworld/go_to_main_menu`, then `rimworld/start_debug_game_ready`) or in its own bay of the quiet range.

## The lessons

- **The apparatus fails far more often than the mod.** LeaningScrub visit 1: 60 rehearsal attempts in 26 hours on one
  game and one Opus run gave 0 counted rows. The 60 attempts found 66 root faults: 2 in the mod (a 99.7 s tick and a save that
  wrote null keys), 61 in our scripts or staging, 1 reading, 2 environment stops. GimmeSomeSlack and FlowWorks on
  2026-10-11: 1 mod fault in 12 findings. Plan a first pass to find apparatus faults cheaply. The mod faults come after.
- **A fault that blocks everything multiplies the cost.** One downed pawn on one of 24 maps, in one of 11 null
  readings, refused all 80 checks. One fingerprint over every scene module made all seven scenes stale for a fix to one.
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
- **Stopping at the first fault finds one fault per attempt.** 40 attempts of 3 to 21 minutes found the scene-local
  faults one at a time. The one-pass rehearsal found 6, 5, 2 and at least 4 roots per pass.
- **A whole-range pass is slow, and most of it is loading.** A one-pass rehearsal took 64 to 153 minutes; in one, the
  reads took 103 of 136 minutes, because each read loads the 115 MB range save. One cycle of pass, repair, publish,
  deploy and fresh reads took about 2.5 hours.
- **The user's rule (2026-12-13):** test everything, then repair all the faults at once; while the offline tests are
  fast, always run them first, to save the expensive live time; use the game more efficiently rather than give every
  run its own game.

## ALWAYS, in the order of a pass

1. **Run the cheap offline checks before you take a game** (table §Cheap checks). The live gate
   (`python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>`) refuses while the offline stage check is red.
2. **Design the scenes independent of one another.** Each scene owns its own maps or bay rect, stages its own cast, and
   reads nothing that another scene wrote. A fault blocks only its own scene: `range_live.py` reads the gate and the
   fingerprint for each scene (since a44ed666ff, 2026-12-14). Pack many bars into one scene when one place makes them act
   together (`src/RimMandrake/rimflow/roles/builder.md` §The live plan): dense inside a scene, independent between scenes.
   A dense scene carries many bars on one staging, so its staging must be the most deterministic.
3. **Use a fixed cast, never a random one.** The scene library's fixed cast (`src/RimMandrake/Utils/scene_cast.py`)
   gives each humanlike two backstories that disable no work, age 30 and no work-disabling trait. Heal every cast pawn
   and every staged animal at stage. Lock the apparel of a pawn whose apparel a null census counts. Clear wild animals
   on every range map after its census. Stage later rehearsals from the saved cast fixture. A scene keeps a
   random pawn (`story='random'`) only when its bar is about pawn variety, and says so in its contract.
4. **Hold the mod's hazards between scenes and lift them for each read.** Declare the held switches (`hold_settings`)
   and the natural churn (filth, plant spread on side maps) in `design/concepts/<Mod>/version/range.json`; never
   hand-clear them. Write the hold again after every load and every map switch, and hold it over the tick that every
   load runs (`range_live.guard_load_tick`). A settings write carries the session driver, or the bridge refuses it
   NOT_THE_DRIVER.
5. **Rehearse the staging alone, before any judge.** A rehearsal gives no verdict on the mod
   (`python3 src/RimMandrake/Utils/range_live.py rehearse <Mod> --game <Game>`). One rehearsal lists every fault with its
   class and goes on; only a fault that poisons what follows stops it. To diagnose one scene, run
   `rehearse <Mod> --game <Game> --scene <S>`, which builds, stages and saves only that scene's maps (since a44ed666ff;
   not yet run live on 2026-12-14). Start a judge (`judge_beside.py`) only on a scene whose gate reads FIXTURE_READY.
   **Visit the clean scenes while the others are repaired; never wait for the whole range.** A visit of selected scenes
   (`range_live.py visit <Mod> --game <Game> --scene <S>`) reads only those scenes' fingerprints and the null readings
   that touch them. The selected visit still needs the saved range, with every scene attempted and timed in the rehearsal. So once one
   full rehearsal has run, write rows for every scene whose own gate reads FIXTURE_READY, then repair the rest. On the
   recorded LeaningScrub passes r50 and r51b, 6 of 7 scenes had clean gates of their own.
6. **Repair every fault of a pass in one batch.** Each repair is test first (red on the parent, green after). Then one
   publish, one deploy, one round of fresh reads, and the next pass. Repair the class of a fault, not its instance: a
   family that comes back after its fix (generated cast, state lost at a reload) was repaired as an instance.
7. **Freeze your own process while a pass runs.** Hold the game through one `game_lock.py run` over the whole sequence
   of scripts (repair, build, deploy, list swap, launch, rehearse), and never release it for a short gap. Write notes, bridge
   takes and summary lines from a separate scratch clone, never from the run clone. Make no publish from the run clone,
   and start in it no a fresh code reader (`fresh_reader.py`, which commits its repair into the clone it runs in), between the rehearsal that the visit uses and the last `maturation.py live-row`.
   Start fresh reads of range or scene code after that rehearsal.
8. **Check what the game runs before you write a row.** `scene.py` refuses a missing mod or a wrong build by itself
   (MOD_NOT_LOADED, WRONG_BUILD), and `range_live.py` refuses a loaded list that differs from the configured one. A
   modcheck chain or a hand script checks nothing: read the list
   (`python3 src/RimMandrake/Utils/testq/tier_load.py check --tier <tier>`) and the build
   (`python3 src/RimMandrake/rimflow/build_match.py loaded`) yourself. After a hand-swapped list,
   run `maturation.py game-repair <Mod> --game <Game> --kind visit`. Before a rerun batch after a change to shared scene
   code, deploy (`maturation.py game-repair`) and take a fresh build identity (`build_match.py identity`), or the reruns do not count.
9. **Write a first-pass FAIL as UNRESOLVED until it is diagnosed.** The Stage 6 reader counts a MOD FAILURE row against
   the check under any later PASS.
10. **Read the first fault, not the last traceback.** A rehearsal's cleanup can raise a second error that hides the
    first. Read the record's `why` and the null readings' interferers.
11. **Write one line per attempt in the visit's `SUMMARY.md`:** minutes, roots found by class (MOD, SITE, HARNESS) and by
    family, rows that count. Then apply §The stop rule.

## NEVER

- Never stage an acceptance scene on generated pawns, animals or map content that you have not fixed, healed or
  cleared. A generated map is acceptable only when the generation is what the bar reads, and then the scene reads it as
  a reading, not as a staging gate (the venomvine island regenerated 8196 against 8243 plants on the same tile).
- Never let one scene's fault hold another scene's checks: no shared null over all maps, no single fingerprint over all
  scene modules, no chain that builds on another chain's leftovers.
- Never rerun the whole range to test a fix to one scene. Use `--scene`.
- Never restart a long attempt for each single fault. List every fault in one pass.
- Never publish, and never let a fresh code reader (`fresh_reader.py`, which commits its repair into the clone it runs in) commit, in the run clone while a rehearsal or visit depends on its HEAD.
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
- Never send a judge to a scene whose staging has not rehearsed clean.
- Never run a scene that writes a mod setting before scenes that must run clean in the same game process: settings
  scenes go last, `scene.py accept` and walk saves run on a fresh process, and a check's real run goes before its plant
  when the plant writes a setting.
- Never stop a long run as hung on silence alone. Read the game clock twice and `jawa/safe_advance action=status` first.
- Never put two long blocking calls in one parallel tool batch when the next step needs only one of them: the batch
  returns when the slowest call ends (about 55 minutes lost once).

## Cheap checks: run them every time

Each costs seconds and has caught a fault that a live attempt then did not have to find. Run them before taking a game,
and again after any repair batch.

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
| a whole-range rehearsal to test a fix to one scene | 64 to 153 min a pass; 2.5 h a cycle | 51 of 66 roots were local to one scene | `rehearse --scene <S>` |
| stop-at-first-fault attempts | 3 to 21 min each, 40 attempts | one root each | one pass that lists every fault |
| rerunning rows that a stamp voided | Ignition: 1,047 reruns | 0 verdicts changed; 77% of readings bit-identical | compare the returned readings first |
| a full rerun after a fix to a shared wrapper mid-visit | Graffiti: 30 counted rows voided by one small fix | nothing the fix's bar needed | repair in the chain's own function; shared fix after the visit |
| a guard job that reruns though nothing it reads changed | Steve2: 4 runs in 100 min, each PASS 9 | nothing new | rerun only the checks a change touches (`CLAUDE.md` §After a change) |
| a second walk look of a build already known flawed | one game | nothing; the user stopped it on 2026-12-13 | fix, then one look |
| a judge on a scene that has not rehearsed clean | a fresh judge per scene | refusals of the staging, not the mod | rehearse first |
| an automated live flight test | any | the bridge cannot capture it | a human look |
| another game for every run | a machine's capacity | the user: this "is solving the symptom" | spend fewer game hours per verdict |

## Bad outcomes and the mechanism that avoids each

| outcome | how it came about | mechanism |
|---|---|---|
| a day of rehearsals with no counted row | one range-wide null gate and one fingerprint held all 80 checks | gate and fingerprint by scene (a44ed666ff); independent scenes |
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
| a healthy run killed as hung | a long chain prints nothing until it ends | read the clock twice before stopping |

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

- A judge's refusal of a scene costs a judge and a retry. Send judges only to scenes that rehearsed clean.
- Inside a visit, stage the judged scenes and start their looks first: a look starts only when the host is under its
  load line and has a free Claude slot, and on 2026-12-10 no try started for 50 minutes.
- Retry a look only on `loop.cause == 'wait'`. A STOPPED after a sealed refusal is a verdict; a retry on it starts a
  second judge on unchanged evidence. Retry no more often than every 90 seconds, and keep the game staged: each try
  writes a row to `version/judge_looks/verdicts.jsonl` (30 tries, 30 rows to land). Read the `why` text, not the load,
  to know which gate refused.
- Check the size of a look's packet before a long wait: four reads of a walled 40 x 40 yard came to 129,923 characters,
  over the 120,000 guard.

## The stop rule

After each attempt, compare the attempt with the attempts before it.

- **Converging:** two passes in a row that reach every scene unpoisoned, each with at most one new root, and no root of
  a family that was already fixed once. Go on.
- **Not converging:** two or more new roots per pass, with families that come back as new instances. Stop repairing
  instances. Change the design of the pass instead: split the coupled scenes, fix the random source, add the missing
  settings hold of the mod's hazards, or move the scene to a smaller save.
- **Not finding the mod:** three passes in a row with no MOD root. The pass is now testing our apparatus. Write a
  PROGRESS note with the root table (attempt, class, family) and the design change, and run `rimflow pilot <ID>`: three
  non-pass runs in a row send the item to a Test Pilot (`CLAUDE.md` §How we debug).
- **A rehearsal failed three times on staging faults:** list the roots by family. A family seen twice is a class: fix
  the class (the cast, the hold, the reload), not the instance. Rehearse only the failing scene with `--scene`. Look
  for a cheap offline check that would have caught each root, and add it before the next game hour.
- The stop rule decides the design of the pass, never a mod's bar: a looser bar is the Conductor's act.

## Related skills

- `skills/live-debugging-proof-harness/SKILL.md`: one proof, one row, the scene contract, the outcomes, the quiet range.
- `skills/rimbridge/references/traps/lifecycle.md`: what a load, a map switch and a session close do to held state.
- `skills/rimworld-load-round/SKILL.md` §Quiet range saves: the range commands and the load.
- `~/dev/MandrakeWorkflows/skills/test-pilot-sitting/SKILL.md`: the method of one live sitting, and when the apparatus
  is the subject.
- `~/dev/MandrakeWorkflows/skills/mutate-your-checker/SKILL.md`: see a check go red before you count its PASS.
