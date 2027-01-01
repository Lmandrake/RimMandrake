# Checkers mined from the trap files and the lessons inbox (boundary page)

Line: RIMMANDRAKE_MINE_TRAP_FILES_FOR_UNGUARDED_CHECKERS. The user's order of 2026-12-20: extract Python checkers from work
already done. His words: "Be discriminating. We aren't trying to overfit. Only generalizable lessons should be
implemented. And only sharable lessons beyond one mod should be shared with other mods."

## What was read, and how it was sorted

- `infrastructure/state/facts/instrument_traps.md` and `infrastructure/state/facts/tool_traps.md`: 240 entries, sorted by
  hand. Table: `sort_traps.tsv` (entry, kind, scope, verdict, reason).
- The lessons inbox `infrastructure/state/lessons/`: 2,056 lessons, sorted by five Sonnet readers (each lesson's first
  700 characters, the whole file when needed), then each mechanical and general row given a verdict here. Table:
  `sort_lessons.tsv` (lesson, kind, scope, verdict, reason).
- kind: MECHANICAL (a program can decide it) or JUDGEMENT. scope: GENERAL (the mistake can recur in other runs, tools or
  mods) or LOCAL (one mod, def, tool bug or incident).
- A rule was built only when its mistake was seen at least twice, independently, and a program can tell it from
  legitimate code or commands by text alone. A pattern with an existing checker is marked EXISTING and was not rebuilt.

| source | read | mechanical | mechanical and general | built from | existing | rejected |
|---|---|---|---|---|---|---|
| trap files | 240 | 33 | 24 | 6 | 9 | 225 |
| lessons | 2,056 | 272 | 210 | 20 | 11 | 2,025 |

No mod-specific lesson was shared with other mods: every rule below is about shell, Python, Windows/WSL or git, so it
applies to all code and every run. Lessons about one mod's defs stay in that mod's notes.

## The checkers

Two programs, one decider each. `trap_lint.py` decides the pgrep and taskkill rules (`command_hits`), and the hook
imports it.

| rule | sightings | where it runs |
|---|---|---|
| `pgrep-f-self`: `pgrep -f` / `pkill -f` without `-A` matches the caller's own shell | 5 (tool_traps.md; 4 lessons) | hook and lint |
| `taskkill-im`: `taskkill /IM` kills every game or every seat's python.exe | 3 (tool_traps.md; 1 lesson; the ExplosiveKnockback pilot of 2026-11-16) | hook and lint |
| `wslenv-missing`: a variable set for a Windows `.exe` but not named in WSLENV is silently ignored | 6 (tool_traps.md; 5 lessons) | hook |
| `tail-mnt`: `tail -f/-F` or `inotifywait` on `/mnt/` never sees a Windows process's appends | 3 (tool_traps.md; 2 lessons) | hook |
| `hansolo-full-clone`: a full checkout of the HanSolo repo is about 11 GB (10.6 GB tracked under `runs/`) | 7 clones on 2026-12-22, root under its alarm line | hook |
| `filter-reference-clone`: a `git clone` with both `--filter` and `--reference`; a later fetch copies the lender's objects into the clone | 1 clone on 2026-01-01: 14.8 GB of HanSolo, root under its alarm line; shown on a fixture (4,008 KiB against 448 KiB without `--filter`) | hook |
| `pool-hand-clone`: a `git clone` straight into a clone pool root skips the pool's cap (only `scratch_clone.py` makes a pool clone) | 4 HanSolo clones on 2026-12-24: 16 of 16 places full, 3 launches refused, pool read 17 | hook |
| `find-disk-root`: `find /` with no `-xdev` and no `-maxdepth` of 3 or less, or a start at `/mnt`, a whole drive or `/mnt/*` with no `-maxdepth` of 3 or less, here or as the command of an `ssh`, walks whole drives and starves the machine | 5 searches of 11 to 73 min on stevedesktop, 2026-12-23, load 44 to 90; 2 of 113 min there, 2026-12-24, one `-maxdepth 9` over ssh; `find /mnt/*/ -maxdepth 7` over ssh ran 52 min there, 2026-12-29 | hook |
| `store-grep`: a recursive search of a whole transcript store (or the whole home) by a many-threaded search (the Claude shell's own `grep`, `ugrep`, `rg`) holds 14 threads in disk wait | 2 searches on stevedesktop, 2026-12-27, one 19 minutes: load 45 of 18 CPUs, CPU pressure 1%, disk pressure 93% | hook |
| `history-search`: `git log -S` / `-G`, or `git grep` over `git rev-list`, in RimMandrake or HanSolo with no named code (`src/`, a `.py` file). `./lore` answers what it looks for | 1 run of 40 minutes on 2026-12-28 that found nothing; the answer stood on a page under another name | hook |
| `journal-glob`: `journalctl -u` with a `*` in the unit's name reads every unit name in the whole journal | 1 on 2026-12-31: 236 s of processor time against 0.05 s for a whole name; the wait was reported as a hung Nomad | hook |
| `link-delete`: `rm -r`, `find -delete` (or `-exec rm`) or `rsync --delete` that reaches a RimWorld install through a link | 1 on 2027-01-01, ordered by the Conductor after one sighting because of the harm: `rm -rf <copy>/Data/Biotech` with `<copy>/Data` linked to the Steam install deleted 260 files of the user's game | hook |
| `mktime-timezone`: `time.mktime(...) - time.timezone` is an hour off under DST | 2 (tool_traps.md; a live instance) | lint |
| `twice-defined`: a module defines one top-level name twice; the second silently wins | 2 lessons | lint |
| `case-twin-paths`: two tracked paths differ only by case; NTFS folds them in the build stage | 2 (tool_traps.md; 1 lesson) | lint |
| `help-acts`: a script that reads sys.argv with no help handling does its real work on `--help` | 5 lessons | lint (new scripts; 389 older ones on the baseline) |

- `.claude/hooks/block_trap_commands.py` is a PreToolUse Bash hook. It refuses (exit 2) an invocation of a trap in the
  agent's own command, names the route, and passes a mention (`grep`, `echo`, a quoted note) and a heredoc body. A
  command that carries `# trap-ok: <why>` passes whole. Registered in `.claude/settings.json` and in
  `bash_gate.CHECKS`. A hook added mid-session fires only in sessions that start after it lands (tool_traps.md).
- `src/RimMandrake/Utils/trap_lint.py` reads every tracked `.py`, `.sh` and `.ps1` file (selftests, fixtures and
  `infrastructure/state/` excepted) and all tracked paths. At `./publish` the style door
  (`src/RimMandrake/Utils/style_door.py`) reads only the change's own scripts and the case twins they take part in (under
  1 s); the whole-tree row in `src/RimMandrake/Utils/publish_tree_checks.json` is `nightly_only`, and runs at the door
  only when the change edits the lint or its baseline.
  Exit 0 none, 1 places named, 3 could not look. A line is allowed by a `# trap-ok: <why>` comment.

## PROMISES

Code: `src/RimMandrake/Utils/trap_lint.py`, `.claude/hooks/block_trap_commands.py`. Tests:
`src/RimMandrake/Utils/selftest_trap_lint.py` (one `t_` test for each promise).

- **each-rule-red-alone-and-clean-twin-green.** Each lint rule goes red alone on a planted instance; a tree of clean
  twins reads green.
- **command-text-read-as-invocations-not-mentions.** pgrep, pkill and taskkill count only as the command word of a
  segment (also inside `cmd.exe /c` or `ssh host`); a mention, a quoted note or a heredoc body is not read.
- **trap-ok-mark-allows-one-line.** A `# trap-ok: <why>` comment allows its line (Python) or the next line (shell).
- **baseline-holds-old-scripts-not-new-ones.** A `help-acts` script on the baseline passes; a new one is named.
- **selftests-and-fixtures-not-read.** Selftests and fixtures plant traps on purpose and are not read.
- **could-not-look-is-not-green.** A tree git cannot list, or a file that does not parse, exits 3.
  Cost, measured 2026-12-20 on SteveDesktop: the fresh read (`796b998b42`) made the lint parse every tracked Python
  file, so a whole-tree run takes 27 s (4.3 s when only files with a trap word were parsed). The door therefore reads
  only the change's own files (style door), and the whole tree is read in the nightly.
- **real-tree-read-and-green.** The lister sees more than 1,000 Python files of the real tree, and it reads green.
- **hook-refuses-each-trap-and-passes-mentions.** The hook refuses each planted command with its rule and route, and
  allows each clean twin, mention, heredoc body, `trap-ok` command, other tool and unreadable input
  (`.claude/hooks/selftest_block_trap_commands.py`).
- **delete-through-a-link-into-a-game-refused.** The hook refuses a recursive delete whose target, its parent links
  followed, lies in a game install that the typed path reached through a link. Removing the link itself passes, and so
  does a path typed inside the install (a deploy tool). Tests: `link_delete_cases` of the hook's selftest, on temporary
  installs. Not seen by the hook: a link that the same command makes, a link deeper in a tree that `find -L` or
  `rsync -K` follows, a path from a variable the text does not set, a delete inside a script, a heredoc or `ssh`, and
  any other way to delete (`xargs rm`, Python's `shutil`).

The registered hook command still refuses (`.claude/hooks/selftest_hook_registrations_refuse.py`, row
`block_trap_commands.py`), and the gate gives the same verdicts (`.claude/hooks/selftest_bash_gate.py`, case
`trap command`). Mutation check (skills `mutate-your-checker`), 2026-12-20: 22 mutants of the two checkers (each rule
off, each exception widened, the baseline, `trap-ok`, docstrings, heredocs and the could-not-look exit); the two
selftests killed all 22.

## Calibration on real commands

The hook was replayed over the Bash commands of the 400 newest Claude Code transcripts on SteveDesktop (17,111
distinct commands, 2026-12-20):

- `pgrep-f-self` 99. A sample of 15 read by hand: all 15 put the pattern in their own command text, so they matched
  their own shell (for example `until ! pgrep -f "cli.py di..."`, a wait that cannot end, and
  `pkill -f "maxdepth 6 -name"`, which kills its own shell).
- `wslenv-missing` 3, all real: `PYTHONIOENCODING` and `EMBER_LOOK_LOAD` set for `python.exe` and never seen by it.
  The seat's own WSLENV (it names the game variables) counts as crossing.
- `tail-mnt` 0 and `taskkill-im` 0 in that window.
- Two false sources found by the replay and fixed before landing: heredoc bodies read as commands, and WSL-side
  interop variables (`WSL_INTEROP`) held to the WSLENV rule.

`store-grep` was measured before it was built, 2026-12-27: the Claude shell's `grep -r` ran 14 threads, the same with
`-J1` ran 1. It passes a folder under a store, `-J1`, `-j1`, `/usr/bin/grep`, and `grep` behind `timeout`, `xargs`,
`command` or `ssh` (GNU grep, one thread). It does not read a search inside a script or a heredoc, the built-in search
tool, or a Codex or Gemini shell.

## Faults fixed in the same run

- `src/RimMandrake/Utils/windows_codex_archive.py` read its UTC start with `mktime - timezone`, so under Pacific
  summer time the delete wait of its 100 GB archive ended an hour early. Now `calendar.timegm`; test
  `test_a_summer_start_reads_the_true_utc_instant`, red before the fix.
- `src/RimMandrake/Utils/scenes/l2_bacta_20261010.py` defined `hostile_count` and `calm` twice (a pasted copy).
- `src/RimMandrake/Utils/belt_watchdog.py` `pgrep -af` keeps its form with a `trap-ok` reason: it drops its own and
  wrapper lines from the output, and `-A` would hide a runner that launched it.

## Rejected, by reason (the tables give one line for each)

- Judgement, not text: how to read or trust a measurement, what a census asked, when a count is round (most rows).
- Local: one tool's key name, one bridge tool's argument, one machine, one mod's def, a fixed incident.
- One sighting only: `grep -c ... || echo 0`, `$?` after a command substitution, `while read` without `-r`,
  `journalctl -k --since`, `grep` over `ModsConfig.xml`, most of the 210 mechanical lesson rows.
- Not separable from legitimate code by text: `glob.glob`, `except Exception: continue`, `ls | wc -l`, module-level
  `mkdtemp` (520 places), `/tmp` literals (59 files), `RimWorldWin64.exe` (84 files).

Enforced by: `src/RimMandrake/Utils/trap_lint.py` (at ./publish) and `.claude/hooks/block_trap_commands.py` (each Bash
call).
