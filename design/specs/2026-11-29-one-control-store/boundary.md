# BOUNDARY: one control store for the settings of both pipelines, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/control_settings.py` (the declarations, `setting()`, the write, the check,
the stop, the census, the migration steps and the restore), `src/RimMandrake/rimflow/work_starters.py` (the list of the
starters of work and their census), `src/RimMandrake/rimflow/control_snapshot.py` (the one copy that Archmagi sends
to SteveDesktop, and its reader there). The store that these extend is
`src/RimMandrake/rimflow/control.py` (page `design/specs/2026-11-18-pipeline-control-surface/boundary.md`). The page of
the account plan that group 3 rewires is `design/specs/2026-11-24-account-plan-one-file/boundary.md`.

Tests: each promise below is owed a test of its name in `src/RimMandrake/rimflow/selftest_control_settings.py`.
`src/RimMandrake/Utils/boundary_check.py` counts a promise whose entry says `(PLANNED: <ITEM>)` as planned until its
test exists. The item that builds the test removes the mark in the same commit. A promise built across several move
steps is marked with its first step. Each later step extends its test.

Items: written by `RIMMANDRAKE_WRITE_CONTROL_STORE_PAGE_AND_TICKETS_HE_RULED`, Mon 2026-11-30. The design and its
measurements: `options.md`, `census.md` and `02m-remeasure.md` beside this page. The owner's four answers by card, about
12:10 AM PST 2026-11-30, are in `options.md` §8: option A; all three groups; SteveDesktop stops new work when the copy
is too old; an act binds at once and reaches his digest with its undo. His requirement, typed after the card: "Please
ensure that the new central authority database is deterministic python, not just more LLM prose."

Words on this page:

- **The store**: `~/.local/state/rimmandrake/control/control.db` on Archmagi, the SQLite file that `./pipe` commands.
- **A setting**: a value that someone changes to steer the fleet. A **definition** describes the code and changes with
  the code. Only settings move into the store.
- **A declaration**: the code that names one setting: its name, its type, its allowed range, its group, the danger
  that it guards and the evidence of that danger.
- **A steering act**: one write of one or more settings. It is one row of the store's `acts` table.
- **A reader**: code that decides something from a setting. The launch decision of a tick is a reader.
- **A migration step**: one recorded act that writes the first rows of one group of settings from their old file,
  with the commit that moves the readers and removes the keys from that file.
- **The copy**: one whole snapshot of every setting, with the store's revision and the time, that Archmagi sends to
  SteveDesktop.

## ACCEPTS (the only inputs the store is built for)

- **a-declared-name.** A write or a read names a setting that has a declaration. Any other name is refused by name,
  with the nearest declared names.
- **a-value-of-the-declared-type.** A write gives a value as text on the command line, or as JSON from Python. The
  declaration parses it. The declared types are: `bool`, `int`, `float`, `str`, `enum` (a closed set of words), `list`
  of one of these, and `map` from a declared key set to one of these.
- **why-on-every-write.** Every write carries `--why`. His words go in `--owner-said`, a decision by card in
  `--by-card`, a standing ruling in `--per-ruling`, as on the ledger. A write without `--why` is a fault of form: the
  command returns the fault and its repair, and writes nothing.
- **an-expected-revision.** A write may name the revision that its writer read (`--rev N`). Then the write binds only if
  N is still the store's revision.
- **a-migration-step-name.** `control_settings.py migrate <step>` takes one step of the list in §MIGRATION, by name.
- **one-machine-holds-the-store.** The store is on the ext4 disk of Archmagi. Every agent on Archmagi runs as one Unix
  user. SteveDesktop reads only the copy.

Anything else is outside.

## DOES NOT SURVIVE (not promised; where the store notices, it says so and stops)

- **a-process-that-writes-the-store-by-hand.** A process that opens `control.db` with `sqlite3` and changes a row. The
  store is not a security wall: every agent runs as one Unix user. The census test finds code in the repo that does
  this; it cannot see a hand at a shell.
- **a-clone-on-an-older-commit.** A run that started before a migration step landed keeps reading the old file until
  the run ends. Its decisions in that time follow the old value.
- **a-value-valid-alone-and-wrong-in-the-world.** A value inside its range and its rules across settings that is still
  the wrong choice binds at once (his answer to decision 4). The guard is the check at the write and the undo in his
  digest.
- **acts-after-the-last-export.** When the store is lost, the restore replays `infrastructure/state/control/acts.jsonl`.
  The acts after the last export of `rm-control-acts-export.timer` are lost.
- **a-switch-act-before-acts-carried-the-whole-row.** A switch act written before acts carried the whole row (before
  2026-12-03) records no extra (his design allowance, a `--design-ok`, an end condition). The restore keeps his words
  and day from the act and leaves that extra empty, so the row holds as a plain switch: stricter, never fewer holds.
  `restore` names each such row. The next act on that switch records the whole row, and a later restore takes it.
- **archmagi-off.** SteveDesktop starts no new work while its copy is too old (his answer to decision 3). Work that is
  running there goes on to its end.
- **the-digest-is-once-a-day.** An act reaches his digest at the next daily digest, not at once.
- **a-rule-that-no-program-can-hold.** The rules in §RULES THAT ARE NOT PROGRAMS.
- **a-reading-that-the-census-cannot-see.** The census reads calls that the source names: a function of the same file,
  an import, a module alias, a module loaded by its path through a local loader, and a door program run by its file and
  verb (`PROGRAM_VERBS`). A reader called through a value that the graph cannot name (a dict of functions built at run
  time, `getattr`) is not seen, and the census reads that starter blind until the list names a reader that it can see.
- **a-reading-on-the-path-that-does-not-refuse.** The census proves that a reader is reachable from the starter's path,
  not that its answer stops the start. A reader reached on a side path (a page, a log) passes. Each fix's own test is
  what proves the refusal.
- **a-start-of-a-new-form.** A start is found by its call (`START_DOORS`, `START_ARGV`). A program that starts work by a
  form that neither names (an art queue job, a write into another queue's folder) is not seen.

## PROMISES (each one is owed a test of the same name)

Deterministic Python (his requirement):

- **every-act-is-a-program.** A Python program does each of these acts: the read of a setting, the write, the check of
  a write against its declaration, the stop when a setting has no row, the copy that Archmagi sends to SteveDesktop,
  the stop on SteveDesktop when the copy is too old, the copy of each act to git, the restore, and each migration step.
  No model reads, writes, checks or decides a setting. The test reads the source of the store's modules and of every
  reader that the census lists, and is red on a call of `claude`, `codex`, `gpt_consult` or a model client, and on a
  rule that the code reads from prose (a `.md` file).
  The read of every reader that the census lists runs in the background row
  `selftest_settings_legacy_readers.py` at the tip; the door test runs the same checks on the store's modules and on
  planted sources.
- **a-setting-is-declared-in-code.** Each setting has one declaration in Python, beside the code that reads it: name,
  type, allowed range, group, the danger that it guards, the evidence of the danger. A declaration with a part missing
  is refused at import. Two declarations of one name are refused at import.
- **a-write-is-checked-against-its-declaration.** A write of a value of the wrong type, or outside the range, is
  refused before it binds. The refusal names the setting, the value and the allowed range, and changes nothing.
- **a-write-checks-rules-across-settings.** A declaration may name a rule across settings (for example, the SteveDesktop
  slots are not more than all slots). A write that breaks a rule is refused like a range fault, and names the rule.
- **a-stale-write-is-refused.** A write with `--rev N`, where N is no longer the store's revision, is refused and names
  the act that came between. A write without `--rev` binds on the current revision.
- **an-act-binds-at-the-next-launch-decision.** After a write returns, the next call of `setting()` in any process on
  Archmagi returns the new value. The admission function (`control.admit`) reads the settings that decide a launch in
  its own transaction. No publish, pull or restart is between a write and its effect.
- **one-act-one-record.** Each write is one row of `acts`: who, when (UTC and Pacific), why, his words or the card or the
  ruling, the value before, the value after, the revision. A write that changes several settings is one act.
- **undo-is-a-new-act.** `./pipe undo <act>` writes a new act that puts back each value before. It passes the same
  check as a write. The target must still be the latest act on every setting it touched. An older value can be
  restored with a new `pipe set`. Nothing deletes or edits an act.
- **an-unreadable-store-starts-nothing.** When the store cannot be read (missing, locked over its limit, corrupt),
  `setting()` raises `SettingUnreadable` with the name of the setting and the cause. Each reader that decides a launch
  then starts nothing and names the setting. Named exception (`account-plan` machine-safety brake floors, the Conductor,
  2026-11-30 2:33 AM PST): see §NAMED EXCEPTIONS below — no new run starts, and the timed pass's brakes still act on
  the code-defined floors so an unreadable store never exhausts an account before its reset.
- **a-missing-row-is-a-stop.** A declared setting with no row is a stop: `setting()` raises `SettingMissing` with the
  name and the command of the migration step that writes its first row. No reader falls back to a default.
- **no-reader-falls-back-to-a-default.** The census test is red on a reader that catches `SettingUnreadable` or
  `SettingMissing` and goes on with a value, and on a declaration that carries a default.
  The census half (every reader of this tree) runs in the background row `selftest_settings_legacy_readers.py`.
- **only-a-migration-step-writes-a-first-row.** A first row of a setting is written only by `control_settings.py
  migrate <step>`, as an act of kind `import` that names the step and the file that the values came from. `./pipe set`
  on a setting with no row is refused and names the step.
- **a-test-never-reads-a-live-value.** A test process gets a store of its own (`control.db_path()`, as today), filled
  from a fixture that the test names. A test that opens the live store by its path, or reads a settings file that steers
  the fleet, is red at the door. The census test lists every such read in the tests.
  While the typed store is planned, `src/RimMandrake/Utils/selftest_tests_read_no_live_settings.py` checks the legacy
  file boundary and exercises the door's refusal of live reads.
- **the-census-names-each-unmoved-setting.** `control_settings.py census [--step S]` reads only the repo. It names each
  declared setting whose key is still in a file in git, each reader that reads such a key from a file, and each step
  that declares no setting. Exit 0 when there is none; 1 when there is one, each named; 2 when it cannot look.
- **every-setting-has-a-reader.** Each declared setting is read by a program that is not a test: a set of it changes
  what the fleet does. A setting that no program reads is wired to its reader or its declaration is deleted (its rows
  stay), unless the test's EXEMPT names it with the reason and its evidence. `selftest_store_keys_have_readers.py`
  reads only the repo (the names in the code, not data flow: its fooled_by says what that misses); a background row,
  red at the tip on an unread setting, with each one named. On 2026-12-11 it found 6 unread `testing.*` settings: 2
  wired (`art_eval.regen_rounds_before_escalate`, `mutation.workers`), 4 retired.
- **one-command-shows-every-value.** `./pipe settings [name]` prints every setting of every group with its value, who set
  it, when and why, in one call. A setting with no row prints `MISSING` and the step that writes it. On SteveDesktop
  it prints the copy that the readers there read (revision, send time, values; who and why are read on Archmagi), and
  `./pipe set` there is refused with the route to Archmagi, because a row in the local store changes nothing that a
  reader reads (`src/RimMandrake/rimflow/selftest_control_snapshot_rows.py::t_pipe_settings_on_steve_shows_the_copy_its_readers_read`).
- **every-act-reaches-the-digest-with-its-undo.** The daily digest (`src/RimMandrake/rimflow/delegated_digest.py`) has
  one line for each act of the store since the last digest: the scope, Pacific time, before, after, who, and the
  `./pipe undo <act>` command for kinds that support it. The lines go to the owner's file
  `D:\ClaudeWork\rimmandrake\ops_watch\owner\store_acts_<date>.md`; the token-blind page shows only their count and
  where they are, because a value can be an account figure (the Conductor, 2026-11-30). The acts before the first
  digest that reads the store are not listed.
- **every-act-is-copied-to-git.** `rm-control-acts-export.timer` (`src/RimMandrake/rimflow/control_acts_export.py`)
  copies every act of a setting to `infrastructure/state/control/acts.jsonl`, as it does for the switches. A line of
  that file ends only at LF: a U+2028 inside the text of an act stays inside its line.
- **the-store-is-restored-from-the-acts-file.** `control_settings.py restore --from <acts.jsonl> --to <new db>` replays
  the acts into a new store. The settings (value, revision and act of each row), the acts and the revision of the new
  store equal those of the store that wrote the file. The restore applies each settings act as the write applied it, and
  refuses by line a file that the store could not have written (a missing revision, or a value before an act that is not
  the value that the act says). The restore never writes a store in place: it refuses an existing file, the store of
  this process and the live store. The restore also rebuilds the switches table (his holds, every off and stop, and
  their undo) as each writer in `control.py` wrote it, so `owner_holds.mods` reads the holds of the store that wrote
  the file. Each switch act carries the whole row that it writes. An act that read a switch row recorded that row as
  its before; the restore refuses by line an act whose before is not the row that the replay holds. The restore does
  not rebuild the runs, reservations, grants or stops: no act holds them whole.
- **the-restore-rebuilds-the-switches.** Restored from the acts file, the switches table equals that of the store
  that wrote the file, row for row. Exception: a row that a switch act written before acts carried the whole row put
  there, and that no later act read (§DOES NOT SURVIVE, a-switch-act-before-acts-carried-the-whole-row).

Each starter of work obeys the store (his question of 2026-11-30: "Will SteveDesktop filler be connected into the 'one
authority' system we're building so that our decisions will be honored by such automated systems?"):

- **each-starter-of-work-reads-what-binds-it.** A starter of work is a program that starts a run, a job or a game visit
  with no person at the command. One list in code, `STARTERS` in `src/RimMandrake/rimflow/work_starters.py`, names each
  starter, its file and its path (the functions where its decision to start begins). The kinds of decision that stop work
  are eight (`KINDS`): his hold on a mod, the game work pause, the code review pause, the raid pause, `pipe off`, the
  SteveDesktop work switch, the load line and the account line. Each kind has its readers at its home (`READERS`). For
  each starter and each kind, the list says one of two things: the reader that the starter reads the decision through,
  or why the decision does not apply. The census (`work_starters.py census`) reads the call graph from the source, and
  is red for a starter with neither entry or both, for a named function that is not a reader of the kind, for a reader
  that the starter's path never calls, and for a function that makes a start call (a detached launch, a systemd unit
  start, a test queue job, a game launch, a call of a launch door) that no starter's path reaches, in a file that
  `NOT_STARTERS` does not name with its reason. A stale `NOT_STARTERS` entry is red too. The store gives a decision one
  home. The store does not make a program read the decision. This promise does. The case behind it: the idle filler never
  read the game work pause, and queued one Scarlands test 37 times in two days
  (`RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY`); on the commit before its repair (cfcc983735) the census
  reads the filler and the fault-window rerun blind to the game work pause. Its first run found three more starters blind
  to a decision that applies to them, each fixed with the decision's own reader: the quiet scan (the code review pause
  and the game work pause), the nightly red dispatcher (the game work pause) and the test lane steward's repair wake (the
  account line). Tests: `src/RimMandrake/rimflow/selftest_work_starters_census.py`, which the test of this name runs.

The copy to SteveDesktop (his answer to decision 3):

- **archmagi-sends-one-whole-copy.** At each act and each minute, `control_snapshot.py push` sends SteveDesktop one file
  that holds every setting, the store's revision and the time of the send. The file is written whole (a temp file,
  then a rename), so a reader never reads half a copy. The same document (`control_snapshot.build`) also carries every
  live switch of every scope with its `until` (`switches`) and the time of the last act (`last_act_at`); the acts
  export lands it in git beside the acts (`design/specs/2026-11-19-control-acts-export/boundary.md`,
  `snapshot-rides-with-acts`).
- **a-stale-copy-stops-new-work-on-stevedesktop.** On SteveDesktop, the reader of the copy raises
  `SettingUnreadable` when the copy is missing, unreadable or older than `STALE_COPY_S`. The test lane there then starts
  no new work and writes one line that names the age of the copy. It never uses the old values.
- **a-windows-reader-reads-the-copy.** On SteveDesktop, modcheck runs as Windows python (`python.exe`), which has no
  `fcntl` and whose `~` is the Windows home. `control_snapshot.py` imports there: only Archmagi's push lock takes
  `fcntl`. The test lane's worker (`control_copy_env` in `infrastructure/stevedesktop/worker.py`) hands each command
  the path of the copy through `WSLENV` with `/p`, so Windows python reads the same copy. A missing copy is
  `SettingUnreadable`, never a crash. The worker's half is tested in
  `infrastructure/stevedesktop/selftest_steve_worker_wsl_proof.py`.

The migration (each step in §MIGRATION):

- **each-migration-step-keeps-every-launch-decision.** Before a step lands, the offline sweeps run the real tick code
  against a fake clock twice, once with the old file and once with the store after the step. The launch decisions are
  equal (§OFFLINE SIMULATION). A step whose decisions differ does not land.
- **a-migrated-key-leaves-its-file-in-the-same-commit.** The commit of a step removes each key of the step from its old
  file, and moves each reader of the key to `setting()`. The census of the step then exits 0.

Group 3 (his answer to decision 2: all three groups):

- **the-slot-allocator-reads-the-store.** `src/RimMandrake/Utils/slot_allocator.py` reads its settings of
  `src/RimMandrake/Utils/slot_rules.json` through `setting()`.
- **the-role-schedule-reads-the-store.** `src/RimMandrake/rimflow/dispatcher.py` and the other readers of
  `src/RimMandrake/rimflow/dispatcher_schedule.json` read its settings through `setting()`. The role rows (what a role is)
  are definitions and stay in git; each role's caps, run lengths, run times and alarm-run limits are store rows (step
  `role-caps`), and `role_launch.py` keeps no code default for them.
- **the-account-plan-reads-and-writes-the-store.** `src/RimMandrake/Utils/account_plan.py` reads and writes its plan
  (account order, lines, steps, holds, pins, requests, numbers) in the store, not in
  `~/.local/state/rimmandrake/account_plan/plan.json`. Each `./acct` write is one act.
- **acct-stays-a-command-on-the-store.** Every command of `./acct` that exists today does the same thing after the step,
  with the same output form. `./pipe settings` also shows the plan.
- **each-group-3-step-shows-equal-decisions-before-it-lands.** For the slot allocator, the role schedule and the account
  plan, the offline replay of the step gives the same decisions with the store as with the old file (§OFFLINE
  SIMULATION), before the step lands.
- **each-group-3-step-has-a-tested-undo.** Each group 3 step has an undo command, `control_settings.py unmigrate <step>`.
  It writes the current values of the step back into the old file form, and the revert of the step's commit then puts
  back the old readers. The test runs the step, sets a value, runs the undo, and shows decisions equal to the
  decisions before the step, with the value set.
- **a-canonical-write-keeps-derived-rows-for-deployed-readers.** A canonical presence write updates existing physical
  alias rows in the same store transaction, including each unit conversion. A work clone never deletes those rows.
  Older deployed readers continue to read the derived mirrors while current readers resolve the canonical value.
  A write through an alias changes the canonical value and the other existing mirrors; an alias is no independent
  control. The mirror rows may remain when the published source, the deployed reader, or an in-flight reader differs.
  `src/RimMandrake/rimflow/selftest_control_settings.py::t_a_canonical_write_keeps_derived_rows_for_deployed_readers`
  stages old, empty-map and current origin revisions in a work clone, then changes the canonical and alias values.

- **a-canonical-only-journal-materializes-legacy-mirrors.** After replaying the journal in order, restore derives
  existing physical alias rows from the canonical row. Mirror metadata follows the latest relevant canonical write
  or identical compatibility restoration. Historical states are not rewritten during ordinary act replay.
  `src/RimMandrake/rimflow/selftest_control_settings.py::t_a_canonical_only_journal_materializes_legacy_mirrors`
  checks the physical values and metadata after a canonical-only journal write.
- **derived-mirror-restorations-preserve-ordinary-before-checks.** A settings set that only restores aliases may have
  an empty or null before map after historical unrecorded row deletion. Restore accepts that form only when every
  restored value exactly matches its current canonical row and unit conversion. Other sets keep exact before checks.
  `src/RimMandrake/rimflow/selftest_control_settings.py::t_derived_mirror_restorations_preserve_ordinary_before_checks`
  checks both historical restoration forms and rejects wrong ordinary before values, wrong mirrors and non-null
  mismatches in alias before values.

## NAMED EXCEPTIONS

- **account-plan-machine-safety-brake-floors** (the Conductor's call, 2026-11-30 2:33 AM PST, on
  `RIMMANDRAKE_MOVE_ACCOUNT_PLAN_INTO_STORE_ACCT_STAYS_UNDO_TESTED`). The two end lines of a Claude account — no new
  run at the leave line (`SAFETY_LEAVE_FLOOR_PCT = 1%`) and pause/stop at the last line
  (`SAFETY_LAST_ACCOUNT_FLOOR_PCT = 2%`, emergency pause `SAFETY_EMERGENCY_FLOOR_PCT = 1%`) — keep a floor in code
  (`src/RimMandrake/Utils/account_plan.py`) after the move. The floor is a machine-safety brake, a definition and not a
  setting; the store's value may only be stricter (`>=` the floor). When the store cannot be read, no new run starts
  (this page), and the timed pass's brakes act on the floor (refusing new starts, draining/stopping at the 2% floor,
  emergency pause at 1%, with no blind account switch). Reason: a brake that an unreadable store switches off can end
  the account before its reset. Lost: these brake floor definitions live outside the store. Undo: remove the code floors
  and let an unreadable store stop the brake pass.

## RULES THAT ARE NOT PROGRAMS (named, with the reason)

- **Who may write.** Every agent runs as one Unix user, so no program can tell a helper from the Conductor at the
  store. The tools keep today's marks: his hold is lifted only with his words or the Conductor's lift
  (`control.py`). A process that forges the marks passes (`design/specs/2026-11-18-pipeline-control-surface/boundary.md`
  §a-forged-conductor-window).
- **Setting or definition.** Whether a key is a setting is a choice that the author of the declaration makes. The census
  can check only keys that a declaration names. A key that nobody declares stays in its file, and the census does not
  see it.
- **The words of a declaration.** The danger and the evidence are text that a person or an agent writes. A program
  checks that both are there, never that they are true.
- **The choice of a range.** A range is a choice of its author. A program enforces it; no program chooses it.

## LIMITS

- **stale-copy-age.** `STALE_COPY_S` = 180 s (code constant in `control_snapshot.py`). Danger: SteveDesktop starts work
  that a stop on Archmagi forbade (his answer to decision 3). Evidence: the copy is sent each minute, so 180 s is three
  missed sends; one SSH call from Archmagi to SteveDesktop took 0.43 to 2.05 s [MEASURED, `02m-remeasure.md`]. A shorter
  age stops SteveDesktop on one slow send. A delegated choice.
- **snapshot-send-deadline.** 300 s for one send (`SEND_DEADLINE_S`). A hang guard: at least 10 times the longest
  measured SSH call (29.98 s on 2026-12-04, with SteveDesktop at load 20).
  When it stops a send, the send is UNMEASURED and the next minute sends again.
- **store-lock-wait.** 3 s, as `control.connect` today. A hang guard. When it stops a read, the read is
  `SettingUnreadable` (a stop), never a default.
- **the range of each setting.** Each declaration names its own range, with its danger and evidence beside it
  (a-setting-is-declared-in-code). A range with no danger is refused at import.

## LIFE CYCLES (a move not listed here is a defect)

- **a setting:** declared (no row: a stop) → imported by its migration step (first row) → set by acts → retired (its
  declaration is removed; its row stays; `setting()` and `settings()` do not expose it. The census checks only the repo). An existing physical alias row remains
  a derived mirror for older deployed readers; a canonical write keeps the mirror current.
- **the copy on SteveDesktop:** fresh → stale after `STALE_COPY_S` (new work stops) → fresh at the next send.
- **a group 3 step:** not moved → moved (the store decides; the old file is kept beside it as `<file>.pre-store`) →
  undone by `unmigrate` and a revert (the old file decides again) or kept.

## MIGRATION (the steps, in order; each step is one ticket)

1. `ticket-lane-steering`: `list_dispatch.json` on/off, the two pauses with his words, slots, the SteveDesktop slots, the
   load line and the narrowed list.
2. `mod-pipeline-steering`: `maturation_dispatch.json` on/off, the advancing list (one home: the store's `queue`
   table), slots.
3. `holds-and-pauses`: `mod_owner_hold.json` (the store's `owner` layer becomes the one home), `host_work_switch.json`,
   `raid_pause.json`, the on/off of `red_dispatch.json` and `quiet_scan.json`.
4. The copy to SteveDesktop (no settings move; its readers move to the copy).
5. `caps-and-limits` (group 2): run caps, the stage ceiling, runs per visit, bundle sizes, retry bounds of the two
   pipelines and their side lanes.
6. `slot-allocator` (group 3): the settings of `slot_rules.json`.
7. `role-schedule` (group 3): the settings of `dispatcher_schedule.json`.
8. `account-plan` (group 3, last): the plan of `plan.json`.
9. `role-caps` (group 3, after the eight): each role's quotas, token caps, run lengths, run times and alarm-run limits
   of `dispatcher_schedule.json`, and its `alarm_worse` rows (`role_schedule.roles.<key>`, a map of role name to value;
   item RIMMANDRAKE_MOVE_ROLE_CAPS_INTO_STORE_ONE_HOME). `golive.roles` stays in git: it bounds which roles a store
   write may switch on. The store rows were imported on Archmagi before the commit that removed the keys from the file.

Group 3 moves last, because a fault in the account plan stops the fleet. Each step of group 3 lands alone, after its
replay is equal, with its undo tested.

## OFFLINE SIMULATION: yes

- **What it covers.** Each migration step. Each step must leave every launch decision as it was.
- **Its form.** The real code against a fake clock. The sweeps that exist:
  - `src/RimMandrake/Utils/tick_sweep.py`: the Maturation tick (page `design/specs/2026-11-27-tick-sweep/boundary.md`);
  - `src/RimMandrake/rimflow/lane_sweep.py`: the Workshop tick and the work bundles;
  - `src/RimMandrake/Utils/testq/steve_lane_sweep.py`: the SteveDesktop test lane;
  - `src/RimMandrake/Utils/account_plan_sweep.py`: the account plan's timed pass, the gate and the hook (page
    `design/specs/2026-11-25-account-plan-sweep/boundary.md`).
  Each runs once with the old file and once with a scratch store after the step. The decisions are equal.
- **What it adds.** The slot allocator and the role schedule have no sweep today. Their steps build a replay: the real
  `slot_allocator` decision and the real `dispatcher` tick over recorded readings, on a fake clock, once with the old file
  and once with the store.
- **Also by simulation.** The stop when the store cannot be read, a missing row, a stale write, and a copy on
  SteveDesktop that is too old. Each is a case of a sweep with a stand-in store.
- **Not by simulation.** The real send of the copy to SteveDesktop over SSH. One live reading checks it, and the
  ticket of the copy records it.
- The settings table alone is not a state machine. Its promises get plain tests.

## PROMISE → TICKET

| promise | ticket |
|---|---|
| every-act-is-a-program, a-setting-is-declared-in-code, a-write-is-checked-against-its-declaration, a-write-checks-rules-across-settings, a-stale-write-is-refused, an-act-binds-at-the-next-launch-decision, one-act-one-record, undo-is-a-new-act, an-unreadable-store-starts-nothing, a-missing-row-is-a-stop, no-reader-falls-back-to-a-default, only-a-migration-step-writes-a-first-row, the-census-names-each-unmoved-setting, one-command-shows-every-value | `RIMMANDRAKE_BUILD_TYPED_SETTINGS_IN_STORE_STOP_BY_NAME` |
| a-test-never-reads-a-live-value | `RIMMANDRAKE_FEED_TESTS_FIXTURES_NOT_LIVE_SETTINGS_FILES` |
| every-setting-has-a-reader | `RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK` |
| each-starter-of-work-reads-what-binds-it | `RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT` |
| every-act-is-copied-to-git, the-store-is-restored-from-the-acts-file | `RIMMANDRAKE_RESTORE_STORE_FROM_ACTS_FILE_BEFORE_ANY_MOVE` |
| every-act-reaches-the-digest-with-its-undo | `RIMMANDRAKE_SEND_STORE_ACTS_TO_DAILY_DIGEST_WITH_UNDO` |
| each-migration-step-keeps-every-launch-decision, a-migrated-key-leaves-its-file-in-the-same-commit | each move ticket: `RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE`, `RIMMANDRAKE_MOVE_MOD_PIPELINE_STEERING_INTO_STORE`, `RIMMANDRAKE_MOVE_HOLDS_AND_PAUSES_INTO_STORE_ONE_HOME`, `RIMMANDRAKE_MOVE_CAPS_AND_LIMITS_INTO_STORE_SECOND_GROUP` |
| archmagi-sends-one-whole-copy, a-stale-copy-stops-new-work-on-stevedesktop | `RIMMANDRAKE_PUSH_STORE_SNAPSHOT_TO_STEVEDESKTOP_STALE_STOPS` |
| the-slot-allocator-reads-the-store, and the two group 3 step promises for it | `RIMMANDRAKE_MOVE_SLOT_ALLOCATOR_RULES_INTO_STORE_REPLAY_EQUAL` |
| the-role-schedule-reads-the-store, and the two group 3 step promises for it | `RIMMANDRAKE_MOVE_ROLE_SCHEDULE_INTO_STORE_REPLAY_EQUAL` |
| the-account-plan-reads-and-writes-the-store, acct-stays-a-command-on-the-store, and the two group 3 step promises for it | `RIMMANDRAKE_MOVE_ACCOUNT_PLAN_INTO_STORE_ACCT_STAYS_UNDO_TESTED` |
