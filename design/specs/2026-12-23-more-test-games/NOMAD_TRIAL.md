# Can Nomad run one headless RimWorld 1.7 test game in a container?

Trial of 2026-12-23, 8:30 PM to 8:45 PM PST. Line: `RIMMANDRAKE_NOMAD_TRIAL_OF_ONE_HEADLESS_RIMWORLD_TEST_GAME_IN`.

## Answer

Nomad is the user's work laptop, a Mac with an Apple arm64 processor and 64 GB of memory. SteveH1 is the first headless
test game on Guardian. The Conductor's order for this trial gives the verdict rule. A test sitting that takes no pictures may need three times its time on SteveH1, and no more. The
Mac must also stay usable.

**No game ran on Nomad, so "worth keeping" is not decided.** One thing blocks the trial: we do not hold the Linux
build of RimWorld 1.7, and only a signed-in Steam account that owns the game supplies it.

All that could be tested without the game passed. Steam has a **native Linux arm64 build** of RimWorld 1.7, so the
game needs no Rosetta and no qemu on this Mac. A container on Nomad started, left more than the ordered 8 GB of
the Mac's disk free, answered on a localhost port through ssh, and ran a small .NET program faster than Guardian did.

## The blocker

- Nomad has no Steam and no RimWorld. (`ls` of the Steam folder and of `/Applications`, and `mdfind -name RimWorld`,
  which found only notes and music.)
- Archmagi and Guardian hold the Windows build only, 1.7.5041 rev1065. (`Version.txt` in both installs;
  `InstalledDepots` in Archmagi's `appmanifest_294100.acf` lists the Windows 64-bit depots.) A file search of both
  machines found no Linux copy: no `libcoreclr.so` except the standard .NET one, no `depot_29*` folder, and no archive
  named for RimWorld on Linux. The search went 8 folders deep in the WSL home folders and `D:`, and in Archmagi's `E:`
  and `F:`; some folders refused the read.
- The headless game on Guardian (SteveH1) is the Windows build with `-Headless`, so that lane has no Linux files.
  (First lines of `D:\ClaudeWork\rimmandrake\instances\h\Logs\Player.log`.)

### What the user must do

Say yes to this: an agent uses the Steam window on Archmagi, which is already signed in, to download the files below.
No password is needed while that sign-in stands. The brief ordered a stop at this point, so nothing was downloaded.

To do it by hand instead: open `steam://open/console` on Archmagi and enter one line for each depot. The lines name the
manifests of Steam build 27448281, the build that Archmagi has now.

| content | console line | size on disk |
|---|---|---|
| game, Linux arm64 | `download_depot 294100 294117 5452307918941253236` | 545.5 MB |
| Royalty, Linux | `download_depot 294100 1149643 5430992929773399221` | 81.1 MB |
| Ideology, Linux | `download_depot 294100 294108 278853723290369604` | 66.0 MB |
| Biotech, Linux | `download_depot 294100 367686 5324592382709096987` | 71.7 MB |
| Anomaly, Linux | `download_depot 294100 294112 1379769951836006194` | 121.6 MB |
| Odyssey, Linux | `download_depot 294100 294116 1349310190953005557` | 108.5 MB |

The total is 994 MB on disk. Source of each number: Steam's own record of app 294100 in Archmagi's
`C:\Program Files (x86)\Steam\appcache\appinfo.vdf`, read 8:36 PM. Steam prints the target folder when a download ends;
the expected place is `C:\Program Files (x86)\Steam\steamapps\content\app_294100\`. The console lines are untested. The
Intel Linux build is depot 294103, if the arm64 build fails.

## Can the Windows files be joined with a Linux player?

No, and there is no need to.

- RimWorld 1.7 has no Unity player, so there is no Unity version to compare. The game runs on Ludeon's Waylith engine and on
  .NET 10. (`design/RimMandrake/rimworld_1_7_modder_research_2026-12-03.md`; SteveH1's log prints
  `.NET 10.0.15-waylithclr.dev`.)
- That .NET is Ludeon's own changed runtime. `RimWorld.runtimeconfig.json` sets more than 20 `WaylithClr.*` switches,
  for example the one that redirects `UnityEngine*` to `UnityStubs`. We hold this runtime and the native libraries for
  Windows only.
- The game's own code (`Assembly-CSharp.dll`, `Waylith.dll`, `UnityStubs.dll`) is plain IL with no machine code, so it
  is not tied to a processor. (PE headers of the Archmagi install.) The runtime is the missing part.
- The Linux depot brings the runtime and the game together. The five Linux expansion depots have the same byte sizes as
  the Windows ones. That suggests the same content; no file was compared.

## What was measured on Nomad

The profile `rimtest` had 4 processors, 12 GB of memory, a 5 GB system disk and a 3 GB data disk. The profile ran arm64
Linux natively. Nothing was installed on macOS.

| question | reading | source |
|---|---|---|
| First start of the profile | 55 s | `time colima start` |
| Mac disk free before, lowest reading, after removal | 16.8 GB, 14.3 GB, 16.1 GB | `df -m`; other programs also wrote to this disk |
| Memory held by the idle profile | 2.9 GB | `ps` on its virtual machine process |
| Mac memory free, before and with the profile up | 88%, 88% | `memory_pressure` |
| Mac load average (1 minute), before, highest, before removal | 10.3, 27.9, 14.9 | `uptime`; the highest came just after the start |
| Port on 127.0.0.1 before the test container | refused (curl 7) | `ssh nomad curl` |
| Same port with the test container up | page text came back | `ssh nomad curl` from Archmagi |
| Same port straight over the network | refused (curl 7) | `curl` from Archmagi to Nomad's address |

### Speed of a small .NET program

This program is not RimWorld. The program moves 20,000 toy objects on a 250 by 250 grid on one thread. The result shows
only how fast each machine runs .NET at its load of that moment. The same `bench.dll` ran on all three machines.

| machine | runtime | median toy ticks per second |
|---|---|---|
| Nomad, in the container | .NET 8.0.34 Linux arm64 | 6,125 (3 runs: 6,090 to 6,263) |
| Guardian, Windows, five RimWorld games running | .NET 8.0.34 | 2,359 (5 runs: 2,003 to 2,561) |
| Archmagi, Windows | .NET 8.0.29 | 8,421 (1 run) |

Nomad was 2.6 times as fast as the busy Guardian. The verdict rule allows Nomad to be three times slower than SteveH1.
So processor speed is unlikely to fail the trial. Loading, the real game and the bridge can still fail it. The program
is kept at `D:\ClaudeWork\scratch\nomad-trial\bench` for about 30 days.

### Not measured, because no game ran

Load time to a map, memory of the game, RimWorld ticks per second, a bridge read, and the Mac's load with the game
running. The acceptance test (a bridge read over ssh) is still red.

SteveH1 gives the mark to compare with. Its bridge connected 45 s after the start with 28 mods, and 40 s after the start
with 21 mods. SteveH1 used 2.1 GB of memory. (`Player-prev.log` and `Player.log` of instance `h`; `Get-Process`.)

## State of the Mac now

The profile `rimtest`, its disks and its images are deleted. `default` and `pillar` were not touched: their
`colima.yaml` files, `~/.colima/ssh_config`, `~/.ssh/config` and `~/.docker/config.json` have the same checksums as
before, and the tailscale container still reads "Up 11 days". Disk room was not an obstacle, so no list of files to
delete is needed.

## How to go on when the files are here

1. Make the profile again. The last three flags matter: without them Colima makes the new profile the active Docker
   context, writes to `~/.ssh/config`, and mounts the Mac's home folder in the container's machine.

   ```
   colima start -p rimtest --arch aarch64 --vm-type vz --cpus 4 --memory 12 --disk 3 --root-disk 5 \
     --activate=false --ssh-config=false --mount none
   ```

   `~/.colima/ssh_config` still gets an entry for `rimtest`; `colima delete` takes it out again. Name the context in each
   Docker command: `docker --context colima-rimtest ...`. The two disk caps add up to 8 GB, which holds the bound of 8 GB
   free only while the Mac has 16 GB free at the start.
2. Copy the depots in, start the game with `-Headless -NoCrashDialog -savedatafolder=<folder>` (SteveH1's switches), and
   publish the bridge port on 127.0.0.1 only.
3. Take the readings of §Not measured beside SteveH1 on the same save, then apply the verdict rule (§Answer).
4. Remove the trial with `colima delete -p rimtest --force --data`.

Use the parts of the headless lane on Guardian (`boundary.md` beside this page). Its bridge tool paces an idle headless
game; without the pacing, SteveH1 used one whole processor core at the menu. On Nomad that matters for the Mac's load.

Open risks: whether `-Headless` on Linux starts without a graphics driver, which system libraries the arm64 build wants,
and whether our bridge DLLs carry a Windows-only call. The name NomadH1 in the game lock
(`src/RimMandrake/rimflow/game_lock.py`, the record of who drives each game) comes only after a yes verdict.
