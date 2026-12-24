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

## How a run uses NomadH1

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
