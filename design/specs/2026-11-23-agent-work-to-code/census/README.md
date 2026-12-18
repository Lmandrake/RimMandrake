# The census scripts

They read the transcripts in `~/.claude/projects` and the run records in `D:\ClaudeWork\rimmandrake\dispatcher`.
They write to the scratch folder `D:\ClaudeWork\rimmandrake\scratch\a2c` (their paths are fixed). Window: 7 days to
2026-11-23 7:56 PM PST. Run order: `runs.py`, `scan.py`, `det.py`, `scan3.py`, then any report. Do not run `scan.py`, `det.py` or
`scan3.py` again: they write over the baseline's data, and `scan.py`, `scan3.py` and `outc.py` import from a clone that is
gone.

For any other week, run `window.py --end <ISO time with zone> --days 7 --out <new folder>`. It reads the transcripts
itself, writes `rates.json`, and refuses a folder that holds another reading. It reads only the transcripts of the machine it runs on. Since
2026-11-24 the runs are on Archmagi and SteveDesktop: run it on both and sum turns, weighted and runs before the per-100-run
rates (`../small_items_measured.md` §How it was read). Its rules are those of `p3.py`, `p5.py`, `p6.py`,
`cond.py`, `pure.py` and `pure2.py`; over the baseline's `scan3.pkl` it gives the same 18 counts.
Test: `../acceptance/census_window_accept.py`.

| script | prints |
|---|---|
| `window.py` | the 18 counts of any window, in turns, weighted tokens and per 100 runs |
| `ctx_turns.py` | one row for each main-thread turn of any window: its usage and the characters of each block that entered the context since the turn before (run it on the machine that holds the transcripts) |
| `ctx_split.py` | the mean context of a turn split by block for two windows of `ctx_turns.py` rows, at fixed model with `--model` (`../conductor_context_cause.md`; test `../acceptance/ctx_split_accept.py`) |
| `runs.py` | the detached run records of the week |
| `scan.py`, `det.py`, `scan3.py` | one row for each model turn: weighted cost, tool calls, head of each result; duplicate turns removed |
| `kinds.py`, `kinds2.py` | cost by role and by kind of act |
| `launch.py` | detached runs by what launched them |
| `drv.py` | phases of the in-game driver runs (the phase rule fails on FlowWorks: use `p5.py`) |
| `pure2.py` | turns that only land work or write the ledger |
| `pure.py` | refused publishes, red/green turns, table reads (its ledger-grep line is too high: use `p6.py`) |
| `p3.py` | waits and `--help` turns |
| `p4.py` | copied scripts, records, pictures, Operations reads |
| `p5.py` | driver union, refused publishes by cause, test turns |
| `p6.py` | item lookups, progress notes, lease renewals |
| `cond.py` | the Conductor window's turns |
| `outc.py` | what Operations, Conductor and Designer role runs ended with |
| `reopens.py` | closes and reopens of the ledger per window, alarm items apart, and those that `finish.py` closed |
| `finish_use.py` | tool calls and sessions that run `finish.py`, `./publish` or `cli.py close`, from this machine's transcripts |
