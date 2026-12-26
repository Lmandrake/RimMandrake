# Can Nomad run one headless RimWorld 1.7 test game in a container?

Trial of 2026-12-23, 8:30 PM to 10:15 PM PST, in two parts. Lines:
`RIMMANDRAKE_NOMAD_TRIAL_OF_ONE_HEADLESS_RIMWORLD_TEST_GAME_IN` (part one, no game) and
`RIMMANDRAKE_NOMAD_TRIAL_PART_TWO_GET_THE_LINUX_RIMWORLD_FILES` (part two, the game).

## Answer

**Yes, the game on Nomad is worth keeping.** Nomad is the user's work laptop, a Mac with an Apple arm64 processor (10
cores) and 64 GB of memory. SteveH1 is the first headless test game on Guardian. The Conductor's order gives the verdict
rule: a test sitting that takes no pictures may need three times its time on SteveH1, and no more, and the Mac must stay
usable.

- **Time.** The same scripted sitting took 12.6 s and 14.6 s on Nomad and 28.3 s on SteveH1. A shorter course of the same
  sitting took 12.1 s on Nomad and 16.0 s on SteveH1. Guardian ran four other RimWorld games at that time and Nomad ran one.
  So the numbers compare the machines as they are used, not the two processors.
- **The Mac.** With the game at full test speed, 80% of the Mac's memory and at least 88 GB of its disk stayed free, and the
  game used about half of one core. No person used the Mac during the test, so how it feels is not tested.

The game is the native Linux arm64 build. That build needed no change of ours, no graphics driver, no Rosetta and no qemu. The
bridge DLLs that run on Guardian loaded as they are, with the same 478 JawaBench tools and the same build name
(`c5caad5ea6fa`).

The game's container is in the Colima profile `rimtest`, a virtual machine on Nomad that runs only while a run holds the
game. The profile uses 3.4 GB of the Mac's disk. The game's lock name is NomadH1 (§How a run uses NomadH1).

## The files

The game's files are in `D:\ClaudeWork\rimmandrake\instances\j\` on Archmagi, and the readings of the trial are in
`D:\ClaudeWork\rimmandrake\linux-rimworld\`. The game files are licensed: never commit or publish the game files.

| folder | content |
|---|---|
| `instances\j\game` | RimWorld 1.7.5041 rev1065 for Linux arm64 with the five expansions, 994 MB, the mods in `Mods` and the bridge DLL in `BridgeTools`. (`Version.txt`; Archmagi's Windows install has the same version.) |
| `instances\j` | the settings, the saves, the log, the lock and the bridge password |
| `linux-rimworld\tools` | `h_compare.py`, the program that took the readings on both games |
| `linux-rimworld\readings` | its results, the load of the Mac, and both logs |

The `Data` folder of the Linux files is the same as the Windows one, file for file (`diff -rq`). The DLLs differ.

**How to get a new version.** Steam on Archmagi takes the download on its command line, with no typing in its console. The
Steam window comes to the front, so minimize it after. The Windows install, its branch and its update setting did not change
(`appmanifest_294100.acf` before and after).

```
steam.exe +download_depot 294100 <depot> <manifest>
```

The depots are 294117 (game, Linux arm64), 1149643 (Royalty), 294108 (Ideology), 367686 (Biotech), 294112 (Anomaly) and
294116 (Odyssey). The manifests of a new version stand in Steam's own record,
`C:\Program Files (x86)\Steam\appcache\appinfo.vdf`; the six used here are those of Steam build 27448281. Each download took
less than 10 s. Steam puts the files in `steamapps\content\app_294100`; move them into `instances\j\game` over the old ones
(leave `Mods` and `BridgeTools`) and delete that folder. The next start of NomadH1 sends the new files to Nomad.

## What was measured

Both games ran the same 21 mods and the same saves, and the same program gave the orders. The orders to SteveH1 came from
Guardian itself. The orders to Nomad came from Archmagi through ssh. SteveH1 was taken through its lock and then put back.
Sources: `readings\steveh1.log` for SteveH1, the `nomad_*.json` files and `load2.log` for Nomad.

| question | Nomad | SteveH1 |
|---|---|---|
| Start to bridge, 21 mods | 16 s | 37 s |
| Start to bridge, 28 mods | 26 s | 66 s |
| Load of the save `RM_TestSite_calm_v3` | 6.0 s | 8.1 s |
| Load of the save `RM_TestSite_river_v3` | 8.0 s | 25.0 s |
| Ticks per second at speed Ultrafast, calm save (3 readings) | 867 to 888 | 894 to 897 |
| Ticks per second at speed Ultrafast, river save (3 readings) | 881 to 891 | 603 to 898 |
| Ticks per second in one `jawa/safe_advance` of 3,000 ticks, calm save | 4,071 and 4,093 | 1,736 to 2,053 |
| The same, river save | 3,936 to 4,208 | 2,587 (one reading) |
| Shipworks sitting, full course | 12.6 s and 14.6 s | 28.3 s |
| Shipworks sitting, short course | 12.1 s | 16.0 s |
| Memory of the game after the river save | 1.6 GB | 2.1 GB |

- Ultrafast has a ceiling of about 900 ticks per second, and both games were near it. `jawa/safe_advance` has no such
  ceiling, so it shows the speed better.
- The sitting makes a debug colony and a 200 by 200 map, then runs the 17 scripted proofs of the mod
  Shipworks (`RM_ShipworksProof`, called through the bridge). The
  short course occurs when a danger on the map stops the longest wait early. In each course the same steps passed
  and the same steps failed on both games.
- One bridge call from Archmagi to Nomad takes about 41 ms (median of 60). The network makes most of that: a ping takes 28
  to 46 ms. A test with thousands of single calls is slowed by it. The same reading on SteveH1 is missing, because WSL on
  Guardian failed to start the program.
- A save written by the container's game succeeded (24 MB).
- The profile was stopped and started again: 25 s for the profile, then 12 s until the bridge was up.

### The bridge read over ssh (the acceptance test)

Before the start, port 5191 on Nomad's localhost refused the connection (curl 7). With the game up,
calls of `rimworld/get_game_info` from Archmagi were answered through an ssh tunnel, and the
bridge listed 614 tools. After the stop, the port refuses again. The port is on 127.0.0.1 of the Mac only.

### The load on the Mac

| state | processor use of the container | memory of its virtual machine |
|---|---|---|
| Game at the menu | 2% to 3% of one core | 4.0 GB |
| Map open, paused | 24% to 26% of one core | 5.3 GB |
| Ultrafast | 39% to 53% of one core | 4.1 to 4.5 GB |
| Start and map making | up to 178% (1.8 cores) for some seconds | up to 7.3 GB with 28 mods |

The load average of the Mac fell from 17.7 to 7.9 during the measurement, so other programs made most of it. The whole
processor was 40% to 71% idle. The profile may take 12 GB of memory at most.

## The profile

`default` was not touched: its `colima.yaml`, `~/.ssh/config` and `~/.docker/config.json` have the checksums from before, and
the tailscale container still reads "Up 11 days". `~/.colima/ssh_config` has an entry for `rimtest` only while the profile
runs. The profile `pillar` is gone, but not by this trial: the Conductor's window deleted it at 9:22 PM, in the cleaning of
Nomad's disk.

`src/RimMandrake/Utils/nomad_game.py` holds every command: the flags of the profile, the Dockerfile, the container's start
script and the copy. Without the flags `--activate=false --ssh-config=false --mount none` Colima makes the profile the active
Docker context, writes to `~/.ssh/config` and mounts the Mac's home folder. A start makes the profile, the image and the
volume again when they are gone. Remove all with `colima delete -p rimtest --force --data` on Nomad.

## How many games Nomad carries

**Six: NomadH1 to NomadH6.** Read 2026-12-24, 12:30 PM to 2:00 PM PST, on the user's order of that day ("as many instances as you'd
like"). The user's own programs ran all the time. Every game ran the same save (`RM_TestSite_river_v3`, 28 mods) with
`jawa/safe_advance` without a pause for 40 s, which is the hardest load that a sitting makes. NomadH1 and NomadH2 were in the hands of
HanSolo runs meanwhile. Program: `linux-rimworld\tools\burn.py`; results: `linux-rimworld\readings\many\`.

| games up | busy games of this reading | ticks per second of each | sum | processor idle |
|---|---|---|---|---|
| 5 | 1 | 3,700 | 3,700 | 3% |
| 5 | 2 | 2,980 to 3,041 | 6,021 | 8% |
| 5 | 3 | 2,840 to 2,983 | 8,715 | 16% |
| 6 | 4 (three times) | 2,099 to 2,849 | 8,798 to 10,663 | 2% to 7% |
| 7 | 5 (two times) | 1,480 to 2,213 | 7,678 and 9,848 | 1% |

- With a seventh game each game lost 12% to 42% of its speed, the sum grew by 10% or fell, a load took up to 14 s for 5 s, and the
  Mac's compressed memory went from 9 to 19 GB. With six games, a sitting that does not run ticks without a pause lost nothing that
  could be read: 865 to 900 ticks per second at Ultrafast, 41 to 45 ms for a call.
- **The processor is the limit.** A busy game takes about one core. The user's programs took 3 to 4 of the 10 cores; the largest was
  the app Sprites with 2.3 cores (its page draws all the time), then the security programs of the Mac with about 1. Sprites is the
  user's and was left alone. The load average (11 to 140) says little here: it was 11 with the processor 69% idle.
- Memory: the virtual machine of a game takes 4.6 to 6.0 GB of the Mac (its limit is 5 GB; NomadH1 had 12). The largest game of a
  real sitting needed 3.6 GB. No memory was swapped out.
- Disk: about 3 GB for each game on the first day. 71 GB were free after the sixth. A long mod list needs more: §Disk.
- Each virtual machine runs at a low priority (`renice 10`), so that the user's programs come first. It cost the games no speed.
- The first start of a game makes its virtual machine and copies its files: 3 to 8 minutes from a game that is up on Nomad, 17 minutes
  over the network. Each later start took 29 to 69 s.
- **The network was the slowest part of a deploy.** `ssh nomad` goes through a relay in another city: 1 to 2 MB/s, so 188 MB took
  5 minutes. Since 2:35 PM the copies and the bridge calls go over the home network when it reaches Nomad: 50 MB/s, read from Archmagi.
- **In real use,** at 4:02 PM five HanSolo runs held five of the games: the processor was 22% to 36% idle and nothing was swapped out.

### Disk

Read 2026-12-25, 8:45 PM PST. NomadH6 had the longest mod list of the six games (38 active mods). Each virtual machine has two disks on
the Mac: one for the game, and one for its system. Both take from the Mac only what is written on them, and room that a deleted file
leaves is not given back at once.

| what | size |
|---|---|
| Texture cache of the longest mod list, after a whole load (39 files; the mod RimMandrake.Biomes alone 1.7 GB) | 3.3 GB |
| Texture cache of NomadH3, 20 mods | 0.4 GB |
| Everything else on the disk of NomadH6: the image, the game with its mods (3.1 GB), the saves | 3.9 GB |
| Room that a start wants free, or it deletes the texture cache | 4.3 GB (4 GiB) |
| **Sum, so the disk size in `VM`** | **11.5 GB: `--disk 12` (GiB; 12.0 GB of it can be used)** |
| System disk of each virtual machine | 1.6 GB |

| the Mac's room for six games | size |
|---|---|
| Used on 2026-12-25 | 32 GB, with 78 GB (73 GiB) more free |
| All six with the longest mod list | 54 GB, so 56 GB stay free |
| All six disks full to the last byte (NomadH6 has 14 GiB, and a disk never shrinks) | 89 GB, so 21 GB stay free |

The cache on Nomad is larger than on Windows for the same mods: 1.7 GB against 0.9 GB for RimMandrake.Biomes. The cache of the full
mod list on Archmagi has 2.4 GB for 323 packs. A full list was never loaded on Nomad and would need a larger disk.

Proof on NomadH5 the same day, 8:53 PM to 8:57 PM PST: its disk grew from 6 to 12 GiB at the start and its saves stayed. With 1.0 GB
free, a start deleted the texture cache and the bridge was up after 54 s. A disk that was filled by hand during a load ended the
launch 4 s later, with the cause and the repair.

To add or remove one: a line in `game_names.HEADLESS`, then `python3 src/RimMandrake/Utils/nomad_game.py install <Game>`. Remove it with
`colima delete -p <profile> --force --data` on Nomad and its folder in `instances\`.

### Could Monolith carry headless games in the same way?

**Yes, in the same way, but only while our other work there is small.** Read by ssh at 1:35 and 2:00 PM PST the same day; nothing was
installed.

| part | reading | room |
|---|---|---|
| Processor (Apple M4 Max, 16 cores) | 4% idle at 2:00 PM: browsers of our own agents took 7 to 10 cores, git and the security programs 2 to 3 | none at that moment; about 10 cores without the browsers |
| Memory (128 GB) | 66% free by its pressure, 36 GB compressed, 6.4 GB swapped out | four games (20 GB) are safe to try |
| Disk | 5.2 TB free | yes |
| Programs | Colima 0.10.3, lima and docker are there | yes |

The steps:

1. Colima on Monolith has the profiles `default` and `pillar`. Use neither.
2. In `game_names.py`: rows `MonolithH1` and on in `HEADLESS`, the next letters, machine `archmagi`, and `RUNS_ON` to `Monolith`.
3. In `nomad_game.py`: `MACHINE` and `SSH_HOST` come from the row and no longer from a constant; `ssh monolith` works from Archmagi.
   `every()`, the shared answer file and the copy between games then go by machine.
4. In HanSolo: the name pattern `NomadH[1-9]` in `lock_guard.py`, `env.sh`, `deploy_check.py`, `toolbox.py` and the door.
5. `nomad_game.py install MonolithH1`, claim it, launch it, one bridge call. The first start sends 1.3 GB over the network.
6. Run `burn.py` with one more game at a time, as above, and stop where one more slows the others.

Monolith builds and compiles for this project too, and each busy game takes a core from that work.

## How a run uses NomadH1

NomadH2 to NomadH6 work in the same way. `game_lock.py wait --any --list headless --for "..."` takes the first free one.

Promises: `nomad_boundary.md`. All commands run on Archmagi, in WSL.

```
python3 src/RimMandrake/rimflow/game_lock.py claim NomadH1 --for "<what>, about <N> min, no picture"
eval "$(python3 src/RimMandrake/Utils/game_instance.py env NomadH1)"        deploy tools, bridge client and log checks follow it
python3 src/RimMandrake/Utils/game_instance.py launch NomadH1 --wait        copies what changed, starts, waits for the bridge
python3 src/RimMandrake/Utils/game_instance.py stop --instance NomadH1      before a deploy; brings settings and saves back
python3 src/RimMandrake/rimflow/game_lock.py release NomadH1                stops the game, the container and the profile
```

- A HanSolo run on Archmagi takes the game with its own kit (`GAME=NomadH1 tools/claim.sh`). When it takes the game, and what the game
  cannot show, is in HanSolo's `field_guide/machines_and_games.md`, "Headless games".
- Deploy into `instances/j/game/Mods` and write `instances/j/Config/ModsConfig.xml` as for ArchSmall, while the game is down.
  The next start sends the change. The log is `instances/j/Player.log`, while the game runs too.
- The bridge is on port 5183 of Archmagi, for WSL Python and Windows Python.
- "Nomad does not answer" is COULD NOT LOOK: the laptop is closed, away or on another network. No test failed. Take another
  game.
- NomadH1 has no Steam. A Workshop mod must be a folder in `instances/j/game/Mods`.
- After new Linux files are in NomadH1's folder, run `nomad_game.py install` for each other game.
- `./pipe off game:NomadH1 --why "..."` keeps the game off the laptop.

**Readings of the first claims, 2026-12-23, 10:41 PM to 10:59 PM PST.**

| step | reading |
|---|---|
| Start to bridge, 28 mods, with 76 MB of changed files | 50 s |
| Start to bridge again, one changed file | 29 s |
| Shipworks sitting, 17 proofs, two times | 20.5 s and 20.7 s; the same verdicts as in the trial |
| One bridge call from Archmagi, median of 60 | 37 ms |
| The ssh connection cut by hand | back by itself in less than 12 s, with the same map loaded |
| Release to a stopped profile | 17 s |
| A holder killed with SIGKILL to a stopped profile | 30 s |
| The keeper killed at 10:49:02 PM, no sign of life | the guard on Nomad stopped the game and the profile at 10:59:19 PM |
