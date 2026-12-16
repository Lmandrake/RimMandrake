# Whole waste read: messenger_loop.sh

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 182.
Read all 60 lines (2,720 bytes) at origin/main `5a7d842ce023b27a21c3cae612e40adbb707671c` on 2026-12-16
(Work Desktop, macOS, detached worker w11). Source SHA256:
`ca6c952b9b168d738f0465dd2f6dd64ca4f248c9672994c326da9d37e4ba5474`.

## Before the read

The file exists. Its newest commit is `fab27f6b5d` (2026-12-09). The newest review evidence is the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:587` (2026-12-10, sha256 equal to the source read here). The flag
is older than the rule date, and a flag alone does not settle the read. No `reads/` report named this file. The read
was owed.

## Callers

- **Launch path (the only runtime caller).** `install_wt_seat_profiles.py:251` (`LOOP_TILES["MESSENGER"]`) and `:403`
  put the loop in front of the MESSENGER tile's LAUNCH line, with `export MESSENGER_HOME=<home>` first. The tile
  runs the loop once for each Windows Terminal tab start. Inside one tab, the loop runs once more for each restart
  that the Stop hook asks for, when the window's context passes `messenger.RESTART_TOKENS`. No timer, landing or
  store loop reaches the file. Search: `grep -rn messenger_loop` over the tree. The hits were the installer, two
  selftests, `role_models.py:81` (a text label), the pipeline-files glob, boundary pages, records and conversations.
- **Tests.** `src/RimMandrake/rimflow/selftest_messenger.py:408-428` (restart once, unwritable home starts no window).
  `src/RimMandrake/Utils/selftest_seat_model_from_store.py:242-263` and `:360-380` (the store model and effort are
  substituted; a corrupt or missing store fails closed).

## Findings

- **Per-launch subprocesses, wasteful: not significant, listed.** Each window launch starts two `python3`
  processes: `messenger.py install-home` (line 17) and `seat_model.py values --seat messenger` (line 27). Measured
  here (3 runs each, `/usr/bin/time -p`, temp home and restored temp control store): install-home 0.06–0.15 s real,
  values 0.09–0.11 s real. That is about 0.2 s per window launch. The cadence is one tab start plus one start per
  context restart. Three quick restarts in a row stop the loop. Both calls read state that can change between
  launches: the role text, and the store's model. So neither is a fact rebuilt in vain. No fix.
- **Home decided in two places, duplicate-decider: polish (no call site produces the input).** The loop decides
  the home as `${MESSENGER_HOME:-$PWD}` (lines 13 and 18). `messenger.py:93-100` (`home_dir`) decides it as
  `MESSENGER_HOME`, else `rm_str("messenger")` under the agent storage root. Measured input where they differ:
  `MESSENGER_HOME` unset, run in a cwd other than the storage home. messenger.py named
  `<AGENT_STORAGE_ROOT>/rimmandrake/messenger/restart.flag`, and the loop would watch `<cwd>/restart.flag`. Then the
  Stop hook's flag is never seen, so no restart happens, and the guard check on line 18 looks in the wrong folder.
  The one runtime caller always exports `MESSENGER_HOME` (`install_wt_seat_profiles.py:403`), and so do both
  selftests. No call site produces the diverging input, so the method classes it rare (polish). The smallest fix
  if a caller ever appears: refuse to start when `MESSENGER_HOME` is unset, in place of the `$PWD` fallback.
- **Single-argument branch, dead: listed.** Lines 48-49 (`else "$@"`) run only when the loop gets one argument
  or none. The tile always passes the full LAUNCH line (10 arguments, measured in the `launch_line` output of
  `selftest_seat_model_from_store.py`). Only `selftest_messenger.py:415` (a stub with no arguments) reaches the
  branch. No call site, command, timer or hook does. Deleting the branch would make that restart test read the
  control store, so the test fixture would have to change. The branch is 2 lines on a path that is paid once per
  launch. Listed, not deleted.
- **Unbounded growth: none.** The loop appends to no file. It writes only `restart.flag` and deletes it on line 53.
- **Stale requirement: none found.** The MESSENGER tile is current (`role_models.py:81`, the owner-messenger
  boundary page). `--remote-control`, `claude_bounded.sh` and the store-model refresh (2026-12-09 seat-model page)
  are all live requirements.
- **Note outside waste (header text).** The header (lines 2-10) does not describe the store-model refresh of
  lines 26-47. The header also says that any non-143 status drops to a login shell, but the store refusal (lines
  29-33) exits with no shell. The behaviour matches the seat-model page's fail-closed promise. Only the header
  comment lags.

## Tests

Before (unchanged origin/main, macOS): `python3 src/RimMandrake/rimflow/selftest_messenger.py` gave 1 failed.
The failure is `messenger-open-never-opens-under-test`: PowerShell is missing under `/mnt/c` (a Windows-only path).
`python3 src/RimMandrake/Utils/selftest_seat_model_from_store.py` gave 2 failures. They are
`launch_line(MESSENGER)` and `HESTIA`: the macOS environment expands model names to `us.anthropic.*` ids. All 5
`messenger-restarts-small` checks and all 3 `messenger_loop.sh` checks passed. The failures are pre-existing and
come from the platform; none involves this file. No code changed, so there is no after run.

## NOT READ / COULD NOT LOOK

The live Windows Terminal tab, WSL and a real `claude` window were not started (macOS desktop, no WSL or Windows
Terminal): the real per-tab start cadence and the restart count per day are COULD NOT LOOK. No restart log exists
to count from.
