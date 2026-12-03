# BOUNDARY: the control store's copy in git and its reader, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/control_copy.py`. Item: `RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP`. Written
2026-12-03. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_control_copy.py`.

Why it exists: the holds, the switches and the settings live in Archmagi's control store. The Work Desktop has git and
no copy of the store, and Archmagi may not connect to it (the owner, 2026-12-02). Its Gemini worker stopped at 9:42 AM
PST 2026-12-02 (`WORK_DESKTOP_CONTROL_SNAPSHOT_BLOCKER`, `infrastructure/agents/outside_reviewer_log.md`). Its
endpoint security removed `control_snapshot.py`, which holds ssh code, from its checkout. The acts export
(`control_acts_export.py`, page `design/specs/2026-11-19-control-acts-export/boundary.md`, promise
`snapshot-rides-with-acts`) now lands one whole copy of the store beside the acts. This reader reads that copy on a
machine with git and nothing else.

Offline simulation: yes. The tests build real stores with `control.py`, take the copy that `control_snapshot.build`
makes of them, and read it with the shipped reader. Planted faults show each test red.

## ACCEPTS (the only inputs the reader is built for)

- **one-tree-or-one-commit.** `infrastructure/state/control/snapshot.json` and `infrastructure/state/control/acts.jsonl`
  of one working tree, or of one commit read with local `git show`. The reader never fetches. The caller syncs.
- **a-copy-of-schema-1.** The document that `control_snapshot.build` writes, with its `switches` list.

## DOES NOT SURVIVE (not promised; where the reader notices, it refuses)

- **a-copy-older-than-the-switches-list.** A copy from a build before the `switches` list is refused. The door's copy
  from such a build is read by the worker's own fallback (`gemini_worker._door_switches`), never by this reader.
- **an-act-not-yet-exported.** The copy is the store as of its last exported act. The act-to-landing lag and its
  danger are on the export page (`act-to-landing-lag`). The reader cannot see an act that has not landed.
- **a-clock-far-from-archmagis.** A timed switch ends by the reader's clock. A clock that is wrong by more than a
  switch's remaining time ends that switch early or late.

## PROMISES (each one is owed a test of the same name)

- **copy-reads-whole.** A copy at the revision of the acts beside it reads whole. `view` gives the revision, the
  export time, `last_act_at`, the held mods (every mod with a live switch of any layer: the owner holds and
  `./pipe off <Mod>`, as `mod_owner_hold.load` reads them on Archmagi), the owner holds, the stops (each live `all`
  switch), every other live OFF scope, and the advancing list. Tested by `t_copy_reads_whole`.
- **refuses-a-copy-off-the-acts-revision.** A copy whose revision is not the revision of the last act in the acts file
  of the same tree or commit is refused, naming both. So is an acts file whose line n does not hold revision n. Tested
  by `t_refuses_a_copy_off_the_acts_revision`.
- **refuses-a-malformed-copy.** A missing, truncated or malformed copy is refused, with its cause. The reader never
  gives an empty hold list or a default in its place. Refused: not JSON, another schema, no switch list, a malformed
  switch row, no settings, an owner hold that the setting `owner_holds.mods` lacks, an owner hold with no owner switch
  row, no advancing list, and an empty acts file. Tested by `t_refuses_a_malformed_copy`.
- **a-timed-switch-ends-by-the-reader-clock.** A switch with an `until` that has passed on the reader's clock is not
  held, not a stop and not OFF. A switch with no `until` stays. Tested by `t_a_timed_switch_ends_by_the_reader_clock`.
- **no-network-code.** The reader imports only `argparse`, `json`, `math`, `os`, `subprocess`, `sys` and `time`, and
  its code names no ssh, socket, url or fetch. It runs no process but local `git show`. Tested by `t_no_network_code`.
- **check-exits.** `control_copy.py check [--repo R] [--commit C]` prints one line and exits 0 for a copy that reads
  whole (`COPY rev N exported <UTC>: held=…; stops=…; advancing=…`), 1 with `REFUSED: <cause>` (no copy at that
  commit included), and 2 with `COULD NOT LOOK: <cause>` when git cannot read the commit. Tested by `t_check_exits`.

## LIMITS

- **GIT_S = 30 s** for one local `git show`. Danger: a hung git holds the caller's pass. A hang guard, at least 10
  times the slowest local `git show` measured here (under 1 s on a 3 GB clone). The caller then reads COULD NOT LOOK
  and takes nothing.

## LIFE CYCLES (a move not listed here is a defect)

- **a read:** read the two files (missing: REFUSED; git fails: COULD NOT LOOK) → check that each line n holds revision n →
  take the last act's revision → parse the copy and check it whole against that revision (any fault: REFUSED) → `view` at the reader's clock.
