queue position 362: `pipe`

- source sha256: `4e956eed5a8b5f4c373f7ddc684a3318a0851ff0dfef528f61e31e6fa99a05cb`
- origin/main sha (at pull): `fb5b5d8b680dec18797c8fd8d673390f7d6d73b4`
- file's own last commit: `6f35226887bdf14d29ada32bb229860c012dced7`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: checked
  `.claude/settings.json` hooks (none name `./pipe`), `src/RimMandrake/Utils/systemd/*.service`,
  `*.timer` ExecStart lines (none name `./pipe`; two `artpipe`/`artpiped` services match only the
  substring "pipe" inside "artpipe", not this wrapper), and grepped the whole tree for `\./pipe\b`
  outside `design/specs` and the file itself. Every hit is either: prose in ledger/audit JSON and
  design docs telling the Conductor to run `./pipe <verb>` by hand (not a program calling it), or
  two selftests (`src/RimMandrake/Utils/selftest_seat_model_from_store.py`,
  `selftest_role_models_from_store.py`) that invoke it via `subprocess` as a test fixture — these
  are selftests/acceptance scripts, explicitly not a "recurring caller" under this ticket's rule.
  No timer, hook, publish/landing/launch path or loop-over-a-store calls it.

Findings: none. The file is an 8-line exec shim with one `exec python3 .../control.py "$@"` line
and a comment block; there is no unused import/function/parameter/constant to remove — the whole
body is the shebang, the comment, and the single exec line.

Tests: ran `./pipe show` live in this clone as a smoke check; it reached `control.py` and printed
`CONTROL UNREADABLE: not initialised` (expected — this worker clone has no
`~/.local/state/rimmandrake/control/control.db`), confirming the dispatch path works. No selftest
exists for this file specifically (it has no logic to test); not altering it.

NOT READ: `src/RimMandrake/rimflow/control.py` itself (the real logic this wrapper execs into) —
out of scope for this queue item.
