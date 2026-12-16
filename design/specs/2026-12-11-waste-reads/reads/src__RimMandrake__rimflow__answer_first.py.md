# Whole waste read: answer_first.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 147.
Read all 201 lines (8,113 bytes) at origin/main `a9fdac40003c2b92882c43cb9e12cbafb6834c30` on
2026-12-16 at about 09:05 PST, on the Work Desktop (macOS). Source SHA256:
`ceefbe9db4da6cb810439d45f9af8eddd6336628d3ce6c529cbf4e748c17c466`. The source's newest commit is
`c012092a876cc0e84f2528d13ae80ec833509579`.

## Before the read

The file exists on origin/main. No `reads/` report covers it. The older record is the flag
`infrastructure/state/code_review/flags/BENCH.jsonl:392` (2026-12-05, sha256 `cab332c9…`), so no clean
record dated after 2026-12-11 settles this read. That flag remains debt; this historical waste read neither
clears the flag nor declares the component CLEAN.

## Callers

- `delegated_digest.py::answer_read` calls `digest_fields(digest_day(date))` once per digest date. The
  Dispatcher's pre-launch for the Conductor's scheduled check (`dispatcher_schedule.json`, after an
  Operations run) builds at most one digest per date, so this path runs at most once a day.
- `wake_screen.py::_answer` calls `report()` once per wake screen, which an agent or a person runs by hand.
- `quiet_restart_replay.py` imports this module only for `default_dir()`. The queue's static timer chain
  (`rm-clone-return.timer` → `detached_helper.py` → `account_plan.py` → `control_settings.py` →
  `quiet_restart_replay.py`) ends at that import. `control_settings.py` names `quiet_restart_replay.py`
  only inside a recorded-measurement string (line 642), so the chain grants no recurring call of
  `measure`. Enabled timers: COULD NOT LOOK (macOS, no systemd).

## Measured findings

No finding is significant. The only recurring call path runs at most once a day.

- **Per-message slice copy, listed (polish).** `measure` scans `recs[i + 1:]` for each typed message, which
  copies the tail of the list each time. On the largest local transcript (46.5 MB, 2,373 records,
  29 typed messages), the slices copied 43,459 list elements in 0.0001 s. Parsing that file took 0.069 s,
  and the whole `measure` call took 0.17 s. The copy costs about 0.06% of the call. No fix was made.
- **Re-read of transcripts per day, listed.** `day_rows` parses every transcript written within two days
  before the asked date, with no upper bound. A transcript written later can still hold the asked day's
  messages, so the missing upper bound is correct. A once-a-day digest reads each Conductor transcript on
  every day it is recent. The Conductor's transcript folder
  (`/home/mandrake/rm/bench`'s project folder) is not on this Mac, so its file count and bytes are
  COULD NOT LOOK. Without those numbers, the extra parse is not shown to be significant.
- **`_day` sets the process `TZ`, listed.** Each `_day` call writes `os.environ["TZ"]` and calls
  `time.tzset()`. Measured: `TZ` was unset before the first call and `America/Los_Angeles` after it. In
  the digest's process, a later `time.localtime` therefore reads Pacific. `delegated_digest.py` formats its
  stamps with `strftime` on `datetime` objects (line 123), not with `time.localtime`, so no wrong reading was
  found. This is a side effect on a shared process, not waste. No fix was made, because changing it would
  change what the day check reads.
- Dead code, two deciders of one fact, a requirement that is gone: none found. `line` and `digest_fields`
  each compute the median and p90 by the same formula. They serve two outputs (prose and closed fields), and
  `selftest_answer_first.py` covers both, so this was not counted as two deciders.

## Tests

`python3 src/RimMandrake/rimflow/selftest_answer_first.py`: `PASS: 0 failure(s)` (17 ok lines). No code
changed, so there is no after-run.

## NOT READ

- `seat_restart.py` helpers (`_parse_line`, `_is_human_input`, `_queued_as_user`, `_text`, `peer_names`)
  were read only where `measure` calls them.
- The real Conductor transcript folder was not measured (it is not on this machine).
- The digest's live cadence and the live wake-screen use were not measured.
