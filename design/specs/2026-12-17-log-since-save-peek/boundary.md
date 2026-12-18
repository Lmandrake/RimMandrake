# Boundary for `log_since.py` and `save_peek.py`

Code: `src/RimMandrake/Utils/log_since.py` and `src/RimMandrake/Utils/save_peek.py`.
Selftest: `python3 src/RimMandrake/Utils/selftest_log_since_save_peek.py`.

## Accepts

`log_since.py` reads a Player.log (default `game_paths.PLAYER_LOG`) from a saved byte cursor to EOF. `save_peek.py` reads a `.rws` save (plain XML or gzip) given by path or by bare save name under `game_paths.SAVES` or `--saves-dir`.

## Does not survive

Mod attribution is a heuristic: a mod whose errors carry no bracket prefix and no stack namespace reads as `vanilla-or-unknown`. A log rewritten to the same first 256 bytes and a larger size reads as the same log. `--thing` prints at most `--context` lines after the id line, not to the matching close tag.

## Promises

- **log entries group with stack.** An error line and the trace lines that follow it are one entry.
- **log attributes to mod namespace.** An entry whose first non-engine stack frame is in namespace `Foo` is attributed to `Foo`; a `[Bar]` prefix wins over the stack.
- **log cursor advances.** A second call with no new log text reports 0 entries.
- **log restarts when truncated.** A log shorter than the cursor, or with a changed head, is read from byte 0 and the header says `log restarted`.
- **log marks.** `--set-mark` records EOF and `--mark` reports only text after it without moving the mark.
- **log unreadable exits 2.** A missing log exits 2.
- **save def counts.** `--def` counts text occurrences by enclosing tag and prints `lines_read=` and `hits=`.
- **save thing prints element.** `--thing` prints the element from its opening `<thing Class=...>` line through the id line and the context after it.
- **save field histogram.** `--field` counts opening tags and a value histogram of single-line values.
- **save gzip read.** A gzip save is read the same as a plain one.
- **save bare name resolves.** A bare save name resolves under `--saves-dir`; a missing save exits 2.
