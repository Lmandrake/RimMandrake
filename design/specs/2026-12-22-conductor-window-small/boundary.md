# BOUNDARY: the Conductor window starts small, and one command cannot fill it, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/conductor_window.py`, and the block in `src/RimMandrake/Utils/claude_bounded.sh` that passes
its settings file. Tests: `src/RimMandrake/rimflow/selftest_conductor_window.py` (each promise has a test of its name).
Item: `RIMMANDRAKE_MAKE_THE_CONDUCTOR_WINDOW_SMALLER_FEWER_TOOLS_AND`. The wake page is on
`design/specs/2026-11-26-wake-reads-once/boundary.md`.

The user, 2026-12-22 9:01 AM PST: "how can we reduce the starting context size of Conductor? It's ridiculous! 300k often?!"

READINGS of 2026-12-22, Claude Code 2.1.352, Opus 5.6, starts in the seat's folder with the seat's environment
and launch options. An interactive start (a real terminal, no Remote Control) has the artifact tools and AskUserQuestion; a
headless start has neither:

| start | headless, tokens at the first call | interactive, tokens at the first call |
|---|---|---|
| before | 61,100 | 67,700 |
| without the five tools | 52,900 | not read |
| without the five tools, 12 skills listed | 45,000 | 51,400 |

A denied tool leaves the request: the tool list went from 32,253 to 13,613 characters, and the list of agent types went
with `Agent`. A denied skill (`Skill(name)` under `permissions.deny`) stays in the skill list; `skillOverrides` removes it.

Offline simulation: no. The savings are a reading of a real start; the tests use a fake claude.

## ACCEPTS

- **the-conductor-window.** A launch through `claude_bounded.sh` with `AGENT_SEAT` BENCH, `--name CONDUCTOR`, no
  `RM_ROLE_UNIT` and no `--settings` of its own. Three doors open that window, and all three pass there: the Windows Terminal
  profile of `install_wt_seat_profiles.py`, the relaunch by `seat_loop.sh`, and `launch_fleet.ps1`.

## DOES NOT SURVIVE

- **a-new-skill-inside-claude-code.** `BUNDLED` names the skills of 2.1.352. A later one is listed until it is added.
- **the-user-types-a-plugin-skill.** A plugin that holds only skills is off in this window, so `/pythia` does not run
  here. The same command runs in every other window. `skillOverrides` does not reach a plugin's skill.
- **a-failed-command.** Claude Code itself shows 10,000 characters of a command that failed, its start and its end, and no
  hook can change that result.
- **an-output-past-30000-characters.** Claude Code itself saves it to a file and shows the first 2,000 characters.

## PROMISES

- **the-window-starts-without-the-tools-it-does-not-use.** `Agent`, `Workflow`, `ScheduleWakeup`, `ReportFindings` and
  `NotebookEdit` are denied. `CronCreate` still gives a timed wake.
- **only-the-kept-skills-are-listed-and-none-is-switched-off.** Every skill that stands on the machine and is not in
  `KEEP_SKILLS` is `user-invocable-only`: out of the list, and its /name still runs. A skill that a settings file sets
  already keeps that setting.
- **every-skill-a-conductor-page-names-is-kept.** A skill that `infrastructure/agents/CONDUCTOR.md`
  or a page of `src/RimMandrake/rimflow/roles/conductor_cards/` names is in `KEEP_SKILLS`.
- **every-door-to-the-window-passes-the-settings-and-no-other-seat-gets-them.** A detached run or role
  run (`RM_ROLE_UNIT` set) keeps every tool and skill. So does the window of the seat MESSENGER, and so does a `claude -p` that a
  command of the Conductor window starts.
- **a-kept-skill-the-window-will-not-have-is-named.** At each start, a skill of `KEEP_SKILLS` that stands neither in the
  `skills` folder of the account that the window starts on nor in the repo is named in a red line in the terminal and in
  one NEEDS CONDUCTOR line in the Conductor log, with the folder and the repair. The window still starts.
  `conductor_window.py check` exits 1 on the same reading.
- **a-window-with-no-settings-file-still-starts-and-says-so.** When `conductor_window.py settings` fails, the window
  starts with every tool and skill, and a red line in its terminal says so.
- **a-long-result-keeps-its-start-its-end-and-a-path-to-the-whole.** A Bash result past `OUTPUT_CAP` (8,000 characters)
  becomes its first 5,000 and last 2,300 characters. Between them stand the count of characters left out and the path of
  the whole output.
- **a-result-is-left-alone-when-a-cut-would-lose-or-gain-nothing.** A short result, one that Claude Code put in a file,
  and one whose file could not be written.
- **the-wake-page-and-his-words-are-never-cut.** `seat_restart.py wake`, `words` and `last-reply`, and `handoff.py --wake`.
- **the-hook-reads-an-event-and-never-fails-the-command.** An event that the hook cannot read leaves the result whole.

## Why a hook, and not the setting `bashOutputMaxChars`

`BASH_MAX_OUTPUT_LENGTH` alone does not lower what the window gets. `bashOutputMaxChars` does. MEASURED with that setting at
8,000: a command that failed after 21,000 characters showed only its first 8,000, with no path, so its last line
(`REFUSED: ...`) was lost. Without the setting the same command shows its start and its end. The setting also shows only
the first 2,000 characters of a long result.

## LIMITS

- `OUTPUT_CAP` 8,000 characters: danger, one command fills the window (194 of 585 results of the last 14 windows were
  longer, and held 2.97M of 3.69M characters). The cap cuts what is shown and ends no work.
