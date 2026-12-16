# Waste and rot: `tweak` (queue position 365)

Source sha256 `4060589d0503770aadc46f08c73ec1f1b94c8abe5d5e06e839e27afbb26e0b80`; origin/main
`60843fe0b66c255d74cfbbbd301a4ca833ffeb16`; file last touched at `cf81f3d1b8024c03ddd0644cd805df16037fb000`.

light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped the whole
repo for `./tweak` as an invoked command — only hits are doc/comment prose (`CLAUDE.md`,
`design/specs/2026-12-01-tweak-process/*`, comments in `control.py`, `detached_helper.py`,
`conductor_assert.py`, `selftest_*`) and `tweak.py`'s own `--help`/retry-command string
(`src/RimMandrake/rimflow/tweak.py:811,1484`), which only prints the text `./tweak ...` for a
human, never execs it. No systemd/timer file, `.claude/settings.json` hook, publish/landing/launch
path, or store-iterating loop execs this wrapper. A run invokes it only by the user/agent typing
`./tweak <Mod> ...` at a shell.

## Read

Whole file (2 lines): a `bash` shebang that `exec`s
`src/RimMandrake/rimflow/tweak.py` with `$@`, resolving its own directory via
`dirname "$(readlink -f "$0")"` so it works from any cwd/symlink. No unused import, function,
parameter or constant — the file has none to be unused.

## Findings

None. Two-line wrapper; nothing to fix, nothing to flag as polish.

## Tests

None run: no code changed, so no selftest needed. `bash -n ./tweak` confirms syntax is valid.

NOT READ: `src/RimMandrake/rimflow/tweak.py` itself (queue position 13, already read separately —
see `src__RimMandrake__rimflow__tweak.py.md` in this same folder).
