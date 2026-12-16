# SteveDesktop runner-pointer disposition

Item: `RIMMANDRAKE_DECIDE_WHETHER_THE_RUNNER_CLONE_ON_STEVEDESKTOP`.
Read on SteveDesktop, 2026-12-15 at 22:11 PST, against origin/main
`be041dbb8207c56a91bf83091be220a1394edebe`.

## Decision

The launch environment comes from `/home/mandrake/rm/runner`, which follows
origin/main by ordinary pulls. That clone does not follow the verified pointer.
The installed pointer timer syncs `/home/mandrake/rm/dispatch`, a different clone.
`infrastructure/stevedesktop/testcentre_env.sh` is outside the verified code overlay
in either clone. The environment file is current at this reading: its working-file
blob in runner equals origin/main. No launcher or placement change is needed to
answer this decision item; no pointer protection for that file is claimed.

## Commands and output

The read-only acceptance command was:

```sh
python3 /home/mandrake/rm/runs/conductor_jobs/e0a131c996744cabadbf46c9116172dc/read_evidence.py
```

The acceptance script read the installed units, Git configuration, launcher source, blob identity,
first helper archive, run-speed row and prior ledger close. All 13 assertions
passed. No running clone was synced, marked, moved or restored.

- `head -1 /home/mandrake/.bashrc` returned
  `[ -f ~/rm/runner/infrastructure/stevedesktop/testcentre_env.sh ] && . ~/rm/runner/infrastructure/stevedesktop/testcentre_env.sh  # rm-testcentre`.
- `git -C /home/mandrake/rm/runner config --get rm.runsVerified` returned rc 1, no value.
- `git -C /home/mandrake/rm/dispatch config --get rm.runsVerified` returned rc 0, `true`.
- `systemctl --user show rm-verified-pointer.service -p ExecStart -p Result -p ExecMainStatus -p ExecMainExitTimestamp`
  returned `--runner /home/mandrake/rm/dispatch`, `Result=success`,
  `ExecMainStatus=0`, last exit `Tue 2026-12-15 22:07:02 PST`.
- `systemctl --user is-active rm-verified-pointer.timer` and
  `systemctl is-active runner-selfupgrade.timer` both returned `active`.
- Reading `/opt/stevedesktop/selfupgrade.sh` showed the runner update is
  `git -C "$RUNNER" pull --ff-only`, with a busy-test guard. The self-upgrade script calls no
  verified-pointer program. `/var/lib/runner/last_selfupgrade.json` recorded
  `utc=2026-12-15T13:39:03Z`, `git_pull=0`.
- `verified_pointer.is_code("infrastructure/stevedesktop/testcentre_env.sh")`
  returned `False`: `CODE_DIRS` is `src/`, `.claude/`, `infrastructure/githooks/`.
  A shell suffix alone does not include this environment file.
- `git -C /home/mandrake/rm/runner hash-object infrastructure/stevedesktop/testcentre_env.sh`
  and `git rev-parse origin/main:infrastructure/stevedesktop/testcentre_env.sh`
  both returned `8642ae0316438c5f5d7fb7c1b1971a12235b1692`.

## First real helper and the existing close

The original clone has been returned to the pool. Its saved
`Transient/RESULT.md` was read directly from the orphan archive with
`tarfile.open(...).extractfile("Transient/RESULT.md")`, without restoring a clone:

`/home/mandrake/rm/runs/store/orphans/bundles/20261212T001400Z-RIMMANDRAKE_FIX_SELFTEST_DELEGATED_DIGEST_HANG_ON_STEVEDESKTOP_LARGE_DISK.det/ignored.tar`.

The archived result says `STATUS: DONE`, `LANDED: 2459d182ad2b0db4840bfe8124ab6295367c2d07`,
and records the delegated-digest check as rc 0, 64 ok, 0 failures, 37.98 s wall
after the fix and reader repair. The original completion event in
`infrastructure/state/ledger/events/BENCH.jsonl` records the actual clone path
`/home/mandrake/rmbig/runs/clones/RIMMANDRAKE_FIX_SELFTEST_DELEGATED_DIGEST_HANG_ON_STEVEDESKTOP_LARGE_DISK.det`,
`/dev/sdd`, 893 GB free, first git status 0.54 s, and no disk failure.

The independent row in `/mnt/d/ClaudeWork/logs/rimmandrake/run_speed.jsonl`,
selected by exact unit name
`rm-detached-bench-rimmandrake-fix-selftest-delegated-diges-1797031911`, says:

```json
{
  "clone_s": "UNMEASURED: the run record has no clone_s (the run began before the field)",
  "disk": "large",
  "ended": 1797034364.2487307,
  "host": "stevedesktop",
  "host_how": "the run record names no host; found in this machine's own dispatcher folder, where a launcher writes only its own runs",
  "item": "RIMMANDRAKE_FIX_SELFTEST_DELEGATED_DIGEST_HANG_ON_STEVEDESKTOP_LARGE_DISK",
  "kind": "helper",
  "layout": "before",
  "medium": "hdd",
  "model_seconds": 195.09,
  "publish_max_s": 175.4,
  "publish_s": 255.45,
  "publishes": 3,
  "started": 1797031911.7637465,
  "tool_seconds": 2215.68,
  "tree_check_s": "UNMEASURED: no tree check ran in this run's publishes",
  "tree_wait_max_s": 0.0,
  "tree_wait_s": 0.0,
  "unit": "rm-detached-bench-rimmandrake-fix-selftest-delegated-diges-1797031911",
  "volume": "rmbig"
}
```

`rimflow show RIMMANDRAKE_STEVEDESKTOP_TWO_DISKS_MEASURE_THEN_PLACE`
returns `done`, closed at `1a9417702939` on `2026-12-12T00:24:59Z`, citing
this helper and the environment-file fresh read seal `71ed8a8a`. This job keeps
that completed close and does not repeat it.
`git merge-base --is-ancestor 1a9417702939 origin/main` and the same command
for `2459d182ad2b` both returned rc 0.

The large-volume reading is historical: `/home/mandrake/rmbig` moved to its
own NVMe disk after this helper completed. The current layout is documented in
`infrastructure/stevedesktop/RUNBOOK.md`; this disposition changes no disk layout.

Not read: the returned original clone as a live directory; the archive supplies
its saved result. No new helper, game, bridge visit or independent code read was
needed for this records-only disposition.
