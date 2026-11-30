# BOUNDARY: a check at the door that reads the live machine is red at its first run

Code: `src/RimMandrake/rimflow/test_process.py` (`DOOR_MARK`, `TestReadLiveState`, `refuse_live_read`), the readers that
ask it (`src/RimMandrake/rimflow/machine_line.py` `loadavg`, `src/RimMandrake/Utils/account_live.py` `read`,
`src/RimMandrake/Utils/rimbridge_client.py` `RimBridge.connect`) and the door that sets the flag
(`src/RimMandrake/Utils/publish.py` `door_env`). Tests: `src/RimMandrake/rimflow/selftest_live_read_guard.py`.

Item: `RIMMANDRAKE_GUARD_LIVE_READS_IN_TESTS_FAIL_AT_AUTHOR`. Evidence: 3 door tests seen red from the live load in 7
days, and 188 of 291 door tests load code that can read the load (`design/specs/2026-11-29-one-control-store/census.md`
table 5). Such a test passes on a quiet machine and fails on a busy one, so its fault lands on another run's publish.

## ACCEPTS

- **the-door-flag.** `RM_DOOR_NO_LIVE_READS` set to a non-empty value in the environment of a check. `./publish` sets it
  on every check that it runs. Nothing else sets it.
- **a-reading-the-test-brings.** A stubbed `os.getloadavg` (set before or after the code is imported), a `getloadavg=`
  argument, an account reader's `run=` or `exe_path`, `RM_CLAUDE_ACCOUNT`, a bridge on a port that is not a live game's.

## DOES NOT SURVIVE

- **a-read-outside-these-readers.** A test that reads `/proc/loadavg` itself, the network, `ssh`, the time of day or a
  settings file that steers the fleet. These stay UNMEASURED (census.md table 5).
- **a-live-game-on-another-port.** The live ports are ArchBig's and ArchSmall's (`rimbridge_client.LIVE_GAME_PORTS`). A
  bridge on a port moved by hand is not seen.
- **a-run-by-hand.** `run_selftests.py` by hand does not set the flag: the author sees the refusal at the first publish.

## PROMISES (each one is owed a test of the same name)

- **the-load-reader-refuses-under-the-door.** Under the flag, `machine_line.loadavg()` and `machine_line.read_local()`
  raise `TestReadLiveState`, whose text starts `TEST READ LIVE STATE: `. A reading that the test brings passes. Without
  the flag the live load reads.
- **the-lane-reads-the-load-through-the-one-reader.** `list_dispatch.load_now` reads the load through
  `machine_line.loadavg`, so it raises under the flag.
- **no-other-code-reads-the-load.** No code in `rimflow`, `Utils` or `contracts` but `machine_line.py` calls
  `os.getloadavg()` (tests and acceptance scripts aside).
- **the-account-reader-refuses-under-the-door.** Under the flag, `account_live.read` of this machine's switcher or of
  another machine raises `TestReadLiveState`. A switcher that the test brings passes.
- **the-game-reader-refuses-under-the-door.** Under the flag, `RimBridge.connect` to a live game's port raises
  `TestReadLiveState` before it opens a socket. A test's own port is not refused.
- **the-door-sets-the-flag.** `publish.door_env()`, the environment of each door check, carries the flag and still drops
  the publisher's game choice and ledger identity.

## OFFLINE SIMULATION: no

The guard is a check of one flag at four readers. Plain tests decide each promise.
