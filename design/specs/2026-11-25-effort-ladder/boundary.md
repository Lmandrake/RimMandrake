# BOUNDARY: every launch states its effort, Fable starts low and raises itself, and a stuck worker tries harder before anyone files, Design Version 0.2.0

Code: `src/RimMandrake/rimflow/effort.py` (the one table and the ladder's steps); the effort reader in
`src/RimMandrake/Utils/launch_permissions.py` (`effort_scan`); `--effort` on `detached_helper.py launch` and its
`effort_of`; the ladder in `src/RimMandrake/rimflow/left_open_continue.py` (`ladder_step`, `stuck_why`, `refused_why`);
the window launch lines in `src/RimMandrake/Utils/install_wt_seat_profiles.py` (`LAUNCH`, `seat_effort`),
`src/RimMandrake/rimflow/seat_restart.py` (`relaunch_argv`) and `src/RimMandrake/rimflow/dispatcher.py`
(`DEFAULT_RECOVER`); the three effort skills `skills/effort-high/`, `skills/effort-medium/` and `skills/effort-low/`.
Items: `RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM` (0.1.0),
`RIMMANDRAKE_ENACT_FABLE_EFFORT_LOW_BY_DEFAULT_RAISES_ITSELF` (0.2.0).
Each promise has a check of the same name in `src/RimMandrake/rimflow/selftest_effort_ladder.py`.

The owner, by card 2026-11-25: "No medium anywhere"; a stuck worker: "Effort up, then model up"; a Fable run on stuck
work: "High".

The owner, 2026-12-03 1:57 PM and 1:58 PM PST, in the Messenger window: "Please ask Conductor to change the default
Fable 5.2 effort to Low for routine work, with the ability to escalate itself to Med or High when needing to think
deeply on a hard problem, then switch back to Low after complex results are done. Please change the default effort of
this window to low"

His words of 2026-12-03 replace the card of 2026-11-25 for Fable 5.2 and for the Messenger window. Opus and Sonnet
runs keep the floor of high.

What happened (measured by the Conductor 2026-11-25). No launcher passed `--effort`, so each run took the effort of its
machine's settings file. In three days SteveDesktop ran all 32 Opus runs at medium, and Archmagi ran 134 Sonnet and 44
Fable runs at medium. A launch with `--setting-sources ""` reads no settings file, so a settings line alone does not
cover it.

## How a window raises and lowers its own effort (measured 2026-12-03, Claude Code 2.1.335)

A skill whose frontmatter sets `effort:` sets the effort of the session that invokes it, from that call to the end of
the turn. A later effort skill in the same turn replaces it. The next turn starts at the session's own level again.

- Read in the CLI itself: the skill frontmatter field `effort` ("Thinking effort for the model: `low`, `medium`,
  `high`, `max`, or an integer"); the Skill tool's result pushes a `{kind: "effort"}` layer, which is the turn's effort;
  the model `claude-fable-5-2` has the capability `per_turn_effort`.
- Measured in a real interactive window (Fable 5.2, `--effort low`, in tmux), with a hook that logs the `effort` field
  that every hook input carries: before the skill, low; after `effort: high` in the same turn, high; the next turn,
  low; `effort: high` then `effort: low` in one turn, high then low. A headless `claude -p` run read the same: low, high,
  low. Logs: `D:\ClaudeWork\scratch\effort_probe_20261203\effort_log_interactive.jsonl` and
  `effort_log_headless.jsonl` (scratch, not a test input).
- So a headless run, which is one long turn, goes back to low with `effort-low`. A window goes back to low by itself at
  its next turn, or at once with `effort-low`.
- The other ways, not chosen: a subagent with `effort` on its definition or on the Agent call does the hard part in
  another context, not in the window's own; the `effortLevel` setting is the window's start level, changed over Remote
  Control or by `/effort`, which the model cannot type.

## A hard Fable run starts at high (the decision of 2026-12-03)

A Fable launch whose work is a hard problem by definition states high from its start: the stuck-worker ladder's step
to Fable 5.2, a Test Pilot sitting (`--agent rm-testpilot`) and a Fable Rescue (the Conductor passes `--effort high`).
Reason: each of these launches exists because easier tries failed, so the hard part is the whole run, not one step of
it. A start at low would spend the first steps below the level that the work needs, and the run could forget to raise.
The card of 2026-11-25 ("a Fable run on stuck work: High") still holds for these launches. A Fable run for any other work
(the Conductor window, a design helper, a builder) starts at low and raises itself with the effort skills.

## ACCEPTS (the only inputs this is built for)

- **a-tracked-launch.** Each launch that the launch reader of `launch_permissions.py` finds: an argv, a command line or a
  command in a brief, in a file that git tracks.
- **a-finished-detached-run.** A record of `detached_helper.py` whose run ended success with its item open and a
  `LEFT OPEN:` note written since the run began.

## DOES NOT SURVIVE (not promised)

- **the-remote-control-server.** `claude remote-control` takes no `--effort`. Its sessions take the effort of the
  machine's settings file (`effortLevel`, high on Archmagi and SteveDesktop since 2026-11-25).
- **the-shipped-game.** The game's own call on a player's machine (`OracleKernel.cs`) is the player's CLI. We do not set
  its effort.
- **a-note-in-other-words.** Whether a `LEFT OPEN:` note names a cause outside the work is read from its words
  (`OUTSIDE_RX`). A cause in words that the pattern does not know reads as stuck, and the run climbs one step.
- **a-blind-role-or-no-tier.** A blind role (a judge, reader, examiner, challenger) and a run whose model names no tier
  do not climb. A blind verdict is calibrated for its model and effort. No step is guessed for an unknown model.
- **a-work-bundle-or-a-list-run.** A run with `RM_WORK_BUNDLE`, or one whose next act belongs to another program
  (`next_act_owner`), follows that program's own rule. The ladder does not climb it.
- **a-run-that-does-not-raise.** Whether a Fable run invokes `effort-high` for a hard part is the run's own judgment.
  No program reads it. A later CLI that drops the skill `effort` field would leave the skills without effect; the
  measurement above names the version that was read.
- **an-opus-or-sonnet-run-that-lowers-itself.** The effort skills cannot see the model. An Opus or Sonnet run that
  invokes `effort-low` or `effort-medium` drops under its floor for that turn. The skills' descriptions forbid it.

## PROMISES (each one is owed a check)

- **one-table-fable-low-others-high.** `effort.py` holds the one table. Fable reads low. Opus, Sonnet and a model of no
  tier read high, and a level under high for them is refused by name, in the table and at a call. The floor of high for
  Opus, Sonnet and the default is itself checked: a table that lowers it is refused.
- **the-messenger-window-is-low.** The Messenger window is a named exception at low (`WINDOWS` in `effort.py`). A window
  that the table does not name is refused by name.
- **a-hard-fable-run-starts-high.** `level(model, hard=True)` is at least high. The ladder's step to Fable 5.2 and a
  Test Pilot sitting state high. A Fable launch with no hard mark states low.
- **the-window-launch-lines-state-their-level.** The Conductor's tile line (`install_wt_seat_profiles.py`, seat BENCH),
  its in-tile relaunch (`seat_restart.relaunch_argv`) and the Dispatcher's recovery of the Conductor window carry
  `--effort medium`. The Dispatcher's recovery of any other Fable window carries `--effort low`. The Messenger's tile
  line carries `--effort low`. An Opus tile line carries `--effort high`.
- **the-conductor-window-is-medium.** The Conductor window is a named exception at medium, under its seat name `bench`
  and its role name `conductor` (`WINDOWS` in `effort.py`). The owner, 2026-12-05, in the Conductor window: "I said to
  make this window's default effort medium from now on". A Fable helper has no window and starts at low. A hard launch
  in the Conductor window starts at high.
- **the-effort-skills-set-their-level.** `skills/effort-high`, `skills/effort-medium` and `skills/effort-low` each set
  `effort:` in their frontmatter to the level of their name, are linked in `.claude/skills/`, and say that they are for
  Fable 5.2 runs only.
- **a-launch-without-effort-is-red.** A launch that is not sure to carry `--effort` reads NO EFFORT, exit 1. The planted
  launches of 2026-11-25 (no `--effort`) read NO EFFORT; the same launches with it read EFFORT.
- **every-launch-in-this-tree-states-effort.** At `./publish` the style door reads the changed files' launches
  (`style_door.launches`); a change to `launch_permissions.py` or to a module the launches call into for their flags
  (`launch_permissions.FOLLOWED`) runs the whole-tree row `launch_permissions.py launches`, which the nightly also runs.
  Each is red on a NO EFFORT or a COULD NOT LOOK. The selftest reads the launches its brief named; with `--effort` taken
  out of a file whose launches state it, that file reads red.
- **the-detached-record-keeps-effort.** `detached_helper.py launch --effort L` puts `--effort L` on the run's command
  and `effort: L` on its record. With no `--effort`, the level comes from the table. A level under the floor of the
  run's model is refused.
- **the-one-launcher-adds-a-forgotten-effort.** `claude_bounded.sh` adds `--effort` from the table when its caller gave
  none. It adds nothing to `auth`, `update`, `/usage` or `remote-control`.
- **a-refused-set-down-is-stuck.** A run that ends with a filing refusal that it did not resolve
  (`filing_gate.read_refusals` on its unit) is stuck, whatever its note says. A refusal that the run resolved (filed,
  did, dropped) makes nothing stuck. A refusal record that cannot be read decides nothing here; the run-end text names
  it.
- **a-stuck-worker-climbs-effort-first.** A run at high that ended stuck is continued in the same session at xhigh,
  when the resume rule allows a resume. A note that names a cause outside the work, a lane hand-on and a spend stop are
  not stuck: those continue as before, at the same effort.
- **then-a-higher-model-fresh-from-the-note.** A run at xhigh that ended stuck is continued FRESH on the next model at
  high: Sonnet to Opus, Opus to Fable 5.2 by its full name. The brief carries the run's progress record. The resume
  header of the xhigh step asks the worker to write that record.
- **then-the-conductor-raise-first.** A Fable run that ended stuck launches nothing. One line that starts `RAISE FIRST`
  goes to the Conductor log, with the note. Nothing files a ticket before this step.
- **a-ladder-step-spends-no-counted-run.** A ladder step is a continuation (`continued_from`, read by
  `maturation_hands.continued_from` as a program's launch). It writes no failed verify on the item, and the landing
  guard of `left_open_continue.plan` (a continuation that landed no work commit is not continued again) does not stop
  it: a stuck run lands nothing by its nature, and the ladder's own end is the Conductor.

## LIMITS

- The ladder's end is its own guard. Danger: a run that climbs without end on a fault that needs the owner. The ladder
  has at most four steps (Sonnet high, Sonnet xhigh, Opus high, Opus xhigh, then Fable high), and the step after Fable
  is the Conductor, never a launch.
- The ladder stops at xhigh, never max. The fleet rule says that max effort rarely pays. This is a rule of the owner's
  fleet ladder, not a speed bar.

## Offline simulation: yes

The selftest runs the real table, the real launch lines and the real ladder against a temp run-record dir and a fake
launch. The way a window raises its own effort is a CLI behaviour; it was measured once in a real window (above), and
the selftest checks only the skills' frontmatter, not the CLI.
