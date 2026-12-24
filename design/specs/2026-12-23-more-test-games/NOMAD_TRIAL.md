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

The game's container is in the Colima profile `rimtest`, a virtual machine on Nomad that is now stopped. The profile uses 3.4 GB of the Mac's disk. The game has no lock name yet, so no run can
claim it (§What NomadH1 still needs).

## The files

The Linux files are in `D:\ClaudeWork\rimmandrake\linux-rimworld\` on Archmagi. The game files are licensed: never commit
or publish the game files.

| folder | content |
|---|---|
| `game` | RimWorld 1.7.5041 rev1065 for Linux arm64 with the five expansions, 994 MB. (`Version.txt`; Archmagi's Windows install has the same version.) |
| `h1` | SteveH1's 22 mods from outside the game, its bridge DLL, its settings and three test saves, 328 MB |
| `image` | the two files that build the container |
| `tools` | `h_compare.py`, the program that took the readings on both games |
| `readings` | its results, the load of the Mac, and both logs |
| `token` | the bridge password of the container's game |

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
less than 10 s. Steam puts the files in `steamapps\content\app_294100`; move them out and delete that folder.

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

## The profile and its use

`default` was not touched: its `colima.yaml`, `~/.ssh/config` and `~/.docker/config.json` have the checksums from before, and
the tailscale container still reads "Up 11 days". `~/.colima/ssh_config` has an entry for `rimtest` only while the profile
runs. The profile `pillar` is gone, but not by this trial: the Conductor's window deleted it at 9:22 PM, in the cleaning of
Nomad's disk.

Start, on Nomad (keep the last three flags of the first line: without them Colima makes the profile the active Docker
context, writes to `~/.ssh/config` and mounts the Mac's home folder):

```
colima start -p rimtest --activate=false --ssh-config=false --mount none
docker --context colima-rimtest start nomadh1
```

Reach the bridge from Archmagi with `ssh -N -L 127.0.0.1:5191:127.0.0.1:5191 nomad`, host 127.0.0.1, port 5191 and the
password in `token`. Stop with `docker --context colima-rimtest stop nomadh1`, then `colima stop -p rimtest`. Remove all with
`colima delete -p rimtest --force --data`.

To make it again from nothing, add `--arch aarch64 --vm-type vz --cpus 4 --memory 12 --disk 3 --root-disk 5` to the first
line. Build the image from this Dockerfile, send `game`, the mods and the settings into the Docker volume `rw` with `tar`
over ssh (9 minutes for 1.3 GB), and run the container with `-v rw:/rw -p 127.0.0.1:5191:5192`.

```
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends libicu76 libssl3t64 libstdc++6 libgcc-s1 libvulkan1 \
    zlib1g socat procps ca-certificates && rm -rf /var/lib/apt/lists/*
ENV HOME=/rw/home LANG=C.UTF-8
CMD ["/rw/start.sh"]
```

`start.sh` in the volume. The bridge listens on the container's own localhost only, so `socat` hands it to the open port:

```
#!/bin/sh
mkdir -p /rw/home /rw/save
socat TCP-LISTEN:5192,fork,reuseaddr TCP:127.0.0.1:5191 &
cd /rw/game
export GABP_SERVER_PORT=5191 GABP_TOKEN="$(cat /rw/token)"
exec ./RimWorld -savedatafolder=/rw/save -logfile /rw/save/Player.log -Headless -NoCrashDialog
```

The game writes its log to the container's output: `docker --context colima-rimtest logs nomadh1`.

## What NomadH1 still needs

The name NomadH1 in the game lock (`src/RimMandrake/rimflow/game_lock.py`, the record of who drives each game) needs:

1. **A machine in the list of games.** `src/RimMandrake/rimflow/game_names.py` knows two machines, `archmagi` and
   `stevedesktop`. Add `nomad` and the row for NomadH1 in `HEADLESS`. Give NomadH1 the game letter `j` in that
   row. For that letter the port rule of
   `rimbridge_client.py` gives port 5183, so change 5191 to 5183 in the container.
2. **A place for the lock file.** Nomad has no clone of this repo. The lock can live on Archmagi, because the orders come from
   there through the tunnel.
3. **Start and stop in `game_instance.py`.** Start the profile and the container, open the tunnel and wait for the bridge.
   Stop all three at the end, so that the Mac gets its memory back.
4. **Mods in, log out.** The deploy tools and the log checks use a folder on their own machine. Nomad needs a copy step over
   ssh for a mod before the start, and the log as a file on Archmagi.
5. **The answer when the laptop is away.** The Mac sleeps, travels and changes networks. A Nomad that does not answer must
   read "could not look", never "free", and a run must lose no more than its sitting.
6. **The version check.** Steam updates Archmagi and Guardian, but not these files. Before a start, compare `Version.txt` with
   the install on Archmagi.
