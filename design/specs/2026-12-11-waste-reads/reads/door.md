# waste read 359 (light): `door`

- source sha256: `a41deb8026c613ee2c0eefbc001389318ca120520e89c098600d0ee947ba2a31`
- origin/main sha: `c2753db66ea37668dd000ab92fdc28aeea81a4e5`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: checked `.claude/settings.json`
  hooks (no match), `src/RimMandrake/Utils/systemd/*` (the `rm-door-*` units found there are the unrelated
  `door_reads_refresh.py` pipeline-read-record machinery, not this script), `land_door.py`/`publish.py` (they read
  `pipeline_files/door.json`'s glob to pick which tests to re-run, they do not invoke `./door`), and grepped the
  whole tree for `./door` / `[door]`-style invocations: only the owner's own interactive use and
  `src/RimMandrake/rimflow/selftest_owner_door.py` (a selftest, not a recurring caller) call it.

## Findings

- 17 lines, a thin `set -euo pipefail` dispatcher to `owner_door.py` (`unread` with no args, `say -- "$@"`
  otherwise). Every line is read: the shebang, the comment block, `cd "$(dirname "$0")"`, the arg-count branch,
  and the two `exec` calls. No unused import, function, parameter, or constant — there is nothing to prune.
  No growth, no duplicate decider, no dead branch. Clean, nothing to fix or flag as polish.

## Tests

- No change made; selftest not re-run (nothing touched). `selftest_owner_door.py` already exercises this script
  via subprocess in `t_one_command_one_line_edges` (the `--help` and dash-prefixed-argument cases).

NOT READ: nothing — the whole 17-line file was read.
