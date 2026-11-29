# A game-up item that the Dispatch step files carries its prose

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (`game_item_prose`, `write_game_item_prose`, the call in
`file_and_publish`), and `src/RimMandrake/Utils/testq/ingest.py` (`repair_prose_paths`, `PROSE_PREFIXES`).

Item `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_SHARE` (found and fixed in that run). Tests: `src/RimMandrake/rimflow/selftest_dispatch_game_item_prose.py`.

## The failure

Measured 2026-11-29: the Dispatch step filed the in-game visit item `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE`
and the share item `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_SHARE` with `--needs game-up` and no
`items/<ID>.md`. The claim preflight refused each run's first claim: `E12: a build, fix or live ticket (kind task, needs
game-up) has no confirmed ## refs line`. Each run wrote the prose by hand (1365fd1a60 and 3f68394301) and claimed again.
A fault of form that a tool can make cost each run a turn, on every in-game launch.

## ACCEPTS (the only inputs this is built for)

- `file_and_publish(item, title, why, needs, spec)` as the Dispatch step calls it; prose is written only when `needs` is
  `game-up` (an in-game driver or a share run).
- An `items/<ID>.md` that already exists is left alone (a retry, or prose a person wrote).

## PROMISES (each one is owed a test of the same name)

- **prose-passes-e12.** the prose that `game_item_prose` writes has a `## refs` block whose one line is a confirmed
  `none: <why>` line, which `ticket_preflight.parse` reads as declared, and `## spec`, `## verify` and `## criteria`
  sections.
- **written-for-game-up-only.** `write_game_item_prose` writes `items/<ID>.md` when needs is `game-up` and the file is
  absent; it writes nothing for another `needs`, and never overwrites a file that exists.
- **published-with-the-shard.** `ingest.repair_prose_paths` stages the untracked prose of an item that the RUNNER shard
  spawned with a name that starts `RIMMANDRAKE_DRIVE_`, as it does for `HARNESS_REPAIR_`; it stages no prose of an item
  that the shard did not spawn.

## DOES NOT SURVIVE

- **a-prose-write-that-fails.** A prose write that fails (a full disk, a lost mount): `file_and_publish` still files and publishes the ledger line,
  and the claim preflight then refuses as before, naming its repair.
