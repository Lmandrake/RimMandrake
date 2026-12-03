# BOUNDARY: Same-run repair of a refused close (`list_dispatch.py`, `list_effect.py`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/list_dispatch.py` (`closing_run_hold`, the `verdict == "holds"` / `close_fix` gate in
`decide`, `facts`'s `run_hold` check across open states, and the close-repair instructions in `brief_text`,
`take_brief_text`, `lane_cause_brief_text` and `CLOSE_FIX`), `src/RimMandrake/rimflow/list_effect.py` (`CLOSE_CAUSES`,
`same_run_refusal`, `run_hold` for live leases on open states, and `tick`'s refusal row), and
`src/RimMandrake/rimflow/selftest_close_repaired_in_run.py`.

Item: `RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX` (slender pipeline plan,
`design/specs/2026-12-01-slender-pipeline/report.md` row `close`: "the same run repairs a refused close";
`design/specs/2026-12-01-slender-pipeline/cold_read_archmagi.md` section 2; `CLAUDE.md` §A fault of form is repaired
where it is found).

Offline simulation: **yes**. Pure `list_dispatch.decide` / `closing_run_hold` / `brief_text` calls over synthetic item
facts, run records, lease holds, and `close_refused` state, plus `list_effect.same_run_refusal`, `run_hold`, and
`list_effect.tick` with fake `close` / `need` / `pause` / `blocked` / `live_runs` hooks on a throwaway ledger, decide
every branch without touching the live ledger, live runs, systemd units, `/proc`, models, or games.

## ACCEPTS (the only inputs this is built for)

- **A refused close text (`said`) and item ID (`iid`)** passed to `list_effect.same_run_refusal(iid, said)`: either the
  raw stderr/stdout of `cli.py close` or a `list_effect.refusal_line(...)` string.
- **Workshop Pipeline tick facts** passed to `list_dispatch.decide(cfg, st, facts, now, account)` where `verdict ==
  "holds"` and `st["items"][iid]["close_refused"]` holds `{"fp": [effect, events], "why": <str>, "at": <epoch>}`, with
  `facts["runs"]` (or `None` when unreadable), `it["run_hold"]`, `it["run_hold_blind"]`, `it["claimed"]`, and
  `st["items"][iid]["attempts"]`.
- **An open ledger item with a live lease** passed to `list_effect.run_hold(it, now, ended, units=..., bundle=...)` in
  any open state (`doing`, `built`, `validated`, `ready`, `proposed`).

## DOES NOT SURVIVE (not promised)

- **An unknown refusal cause:** A close refusal whose text matches no entry in `CLOSE_CAUSES` / `same_run_refusal`
  returns `None` from `same_run_refusal`, stays `close_refused` in `list_dispatch.decide`, and launches no cold
  `close_fix` run. It is never guessed into a synthetic repair command.
- **Unreadable run-record or lease stores:** When `runs_blind` or `it["run_hold_blind"]` is set, the tick cannot tell
  whether the closing run has ended. It reports `blind` and launches no close and no cold `close_fix` run.
- **Direct `cli.py close` refusals keep their own text.** Each one already names its path to pass (the command to
  run, the flag to add). The Gates job weighed the change below on 2026-12-03 and did not make it: a second
  `REFUSED (form)` block would repeat a repair that the text already names, and no failure was recorded.

## LIMITS

- No new numeric timeout, retry limit, or spend cap is introduced. The existing `max_runs_per_item` and single
  `close_fix` fallback limit (at most one cold `close_fix` run after the closing run has ended, guarding against an
  infinite close-refusal launch loop) remain unchanged in `list_dispatch.py`.

## PROMISES (each one is owed a test of the same name)

- **same-run-refusal-returns-form-refusal-with-path-to-pass.** `list_effect.same_run_refusal(iid, said)` formats every
  repairable close refusal (guard owed even when wrapped in `has not earned its close`, missing or failing `--live`
  line, unaccounted card work, unbuilt remainder, missing/unpublished/wrong `--sha`, owed criterion) via
  `form_fault.refusal(...)` (`REFUSED (form): ...` + `REPAIR: ...` naming `iid`, the concrete repair command/action,
  and repeating `cli.py close` in the same run). It strips `NOTHING_TO_PUBLISH`, parses cleanly with
  `form_fault.repair_of(...)`, and returns `None` without raising for unknown causes or empty input.
- **active-closing-run-gets-refusal-back-never-cold-close-fix.** While a closing run still holds the item via a live
  detached run (`run["live"]`), a live work bundle (`run["bundle"]`), a lease or launched run's lapsed lease without an
  end note (`it["run_hold"]`), or an external live lease (`claimed`), `list_dispatch.decide` NEVER starts a cold
  `close_fix` run on a matching `close_refused`. It returns `live` or `in_bundle` with `launches == []`, attaches
  `row["close_repair"]` carrying `list_effect.same_run_refusal(iid, ref["why"])`, and puts the repair path in
  `row["why"]`. `list_effect.run_hold` also honors a live lease on open post-doing states (`built`, `validated`).
- **unknown-or-unseen-closing-run-never-starts-cold-close-fix.** When whether the closing run has ended cannot be read
  (`runs_blind` or `it["run_hold_blind"]`), `list_dispatch.decide` returns `blind` with `launches == []` and starts no
  cold `close_fix` run. When a prior lane closing run (`done[-1]`) is neither live nor in `run["ended"]`,
  `list_dispatch.decide` returns `unseen` with `launches == []` and starts no cold `close_fix` run until that run has
  been seen ended.
- **cold-close-fix-starts-only-after-closing-run-ended.** Only when no run, bundle, or lease holds the item, liveness
  was read cleanly, and any prior lane closing run is seen in `run["ended"]`, `list_dispatch.decide` starts ONE cold
  `close_fix` fallback run (`kind="close_fix"`, `row["close_repair"]` set) for a repairable refusal. After one
  `close_fix` run ends and the close still refuses, it returns `stopped` with a Needs Conductor line quoting the
  refusal; an unknown cause stays `close_refused` with no launch.
- **work-briefs-instruct-same-run-close-repair.** `list_dispatch.brief_text`, `take_brief_text`,
  `lane_cause_brief_text`, and `CLOSE_FIX` explicitly instruct the run that when `cli.py close` refuses, it repairs
  what the refusal's path to pass names in the same run and runs `cli.py close` again rather than ending the run, and
  that a cold `close_fix` run starts only as a fallback if the closing run ends without closing.
- **list-effect-tick-records-same-run-repair-without-ringing.** On a repairable close refusal for a lane item,
  `list_effect.tick` attaches `row["close_repair"]` (`REFUSED (form): ...` / `REPAIR: ...`), writes no Needs Conductor
  line, and explains same-run repair first with `list_dispatch` fallback only after the closing run has ended.
- **planted-faults-turn-checks-red.** Planting the pre-fix faults (omitting `run_hold` / `run_hold_blind` from the
  close-refusal hold check in `list_dispatch`, or omitting `REPAIR:` from `list_effect.same_run_refusal`) turns the
  corresponding assertions red while the fixed code passes green.

## A change to `cli.py` that was weighed and not made

When this page was written, `src/RimMandrake/rimflow/cli.py` was held by another job, so this ticket did not modify it. The change proposed to complete the
same-run close refusal loop directly inside the `rimflow close` verb so every closing run immediately receives the
canonical `REFUSED (form): ...` / `REPAIR: ...` return on stderr without losing any existing gate text, was this
change in `src/RimMandrake/rimflow/cli.py`:

1. Add one small helper right above `cmd_close` (near line 3404 of `src/RimMandrake/rimflow/cli.py`):

```python
def _close_die(iid, msg):
    """Refuse a close and return its form-fault repair line to the calling run so the same run repairs and closes again
    (CLAUDE.md §A fault of form is repaired where it is found; list_effect.same_run_refusal)."""
    import list_effect as LE
    form = LE.same_run_refusal(iid, msg)
    if form and "REFUSED (form):" not in str(msg):
        die("%s\n\n%s" % (msg, form))
    die(msg)
```

2. Route every repairable close-gate refusal in `cli.py` through `_close_die(args.id, ...)`:
   - `_card_owed_or_die` (lines 2487-2494): change `die(...)` to `_close_die(args.id, ...)`.
   - `_live_gate` (lines 3026, 3032, 3036): when `verb == "close"`, call `_close_die(args.id, ...)` instead of `die(...)`
     (keep `die(...)` unchanged for other verbs).
   - `_close_gate` (lines 3298-3306): change `die(...)` to `_close_die(args.id, ...)`.
   - `_remainder_gate` (lines 3338, 3342, 3368): change `die(...)` to `_close_die(iid, ...)`.
   - `cmd_close` (lines 3413, 3415, 3417, 3428): change `die(...)` to `_close_die(args.id, ...)` (missing/local `--sha`
     or empty `--no-code`).

3. Why this preserves all existing tests while enabling same-run repair:
   - The original gate text is printed verbatim first, so every existing selftest matching verbatim `cli.py` refusal
     text stays green.
   - Appending `list_effect.same_run_refusal(args.id, msg)` guarantees every repairable close refusal ends with
     `REFUSED (form): ...` and `REPAIR: ...` (parsed by `form_fault.repair_of`), explicitly naming the concrete command
     to run and telling the calling run to run `cli.py close` again in the same run.
   - For any unknown or non-form refusal (e.g. a torn ledger or non-repairable error), `same_run_refusal` returns
     `None`, so `_close_die` falls back to plain `die(msg)`.
