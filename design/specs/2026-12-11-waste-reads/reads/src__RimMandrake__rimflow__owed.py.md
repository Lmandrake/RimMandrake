# Whole waste read: owed.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 47.
Read all 659 lines at origin/main `d4bbf5d0b3788927f0fe252e9afce0746d37bbdf` on 2026-12-16 by detached
waste worker w7 (owner card 2026-12-16: "load the machine up! Let's see how much we can do").
Source SHA256 before: `eb9c52e746327d7956d16e5bf8d444bc2c5ca1e4134a305f06caff94d85b0ae5`
(newest source commit `2340ce60e8be30306f23e2426b86cb524273f379`); after the fix:
`aa00a9774f73899fd37c716f47e93934a5b64c361034a76a4997a8fc17d382bf`.

## Before the read

The newest clean record was `infrastructure/state/code_review/BENCH.jsonl` (2026-11-29), before the rule date.
The flag of `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl` (2026-12-03, Order 17 Wave 2) remains
debt. This waste read neither clears that flag nor marks the component CLEAN. No `reads/` report covered the file.

## Callers

- Per prompt: `.claude/hooks/conductor_goodbye.py` `owed_reading` -> `safe_banner_and_items` (one ledger replay).
- Wake: `seat_restart.py` (`_compact_owed`, `_wake_direct`, `wake_lines` via `handoff.py --wake`).
- Landing/handoff gate: `handoff.py --check` -> `owed.py check-pointers`.
- Timer reachable: `list_dispatch.py` gather (`names_conductor`, `window_act` per open item);
  `follow_through.py` (`rm-follow-through.service`) -> `split`; `take_check.py` -> `take_check_main`.
- By hand or at a wake: `rimflow queue CONDUCTOR --owed` (cli.py) -> `view`, `read_holds`, `known_mods`,
  `open_direct`, `direct_block`, `read_live_runs`, `direct_full_path`.

## Measured findings

Measured on this clone's live ledger (13,484 items) on macOS with `time.perf_counter` and `cProfile`.

- **Two functions that no caller reaches, dead, fixed.** `safe_banner` and `safe_banner_and_ids` (18 lines).
  `git grep -nw -e safe_banner -e safe_banner_and_ids -- '*.py'` outside owed.py found 0 call sites. The only other
  mentions are two closed ledger events of 2026-11-19 that name the earlier fix (its guard moved to
  `safe_banner_and_items`, and `selftest_role_start_package.py` `test_owed_blind` still exercises that guard
  through the hook). The deleted functions' docstring promise, that a per-prompt caller never fails, now sits on
  `safe_banner_and_items`. After the deletion the same search returns exit 1 (no match).
- **Repeated `split` and `named_waits` in one view, wasteful, polish.** `view` calls `split` twice (once directly
  and once through `banner`), and calls `named_waits` twice. Each call scans every item. The per-prompt hook calls
  `split` twice in the same way. Counted with wrappers: one `view` = 2 `split` + 2 `named_waits` + 1 `open_direct`.
  Measured: `banner` + `split` x20 = 75 ms (about 3.8 ms each); a whole `view` = 6 ms, or 25 ms with the hold check
  over 46 mods. One ledger replay that the same caller must pay first takes 1.47 s, so the repeat is under 0.5% of
  the call. It is not worth the touch.
- **`read_live_runs` starts one `systemctl` for each launching or running record, wasteful, listed.** Counted in
  the source: `DH.unit_reading` -> `role_launch.unit_state` makes one `systemctl --user show` per record.
  The callers are the wake and the by-hand view, not a timer. Wall time: COULD NOT LOOK (macOS has no systemd;
  the docstring's "about 5 s" is unmeasured here). One batched `systemctl show` would answer for all records, but
  that change belongs in `detached_helper`/`role_launch`, not in this file.

## Other categories and unknowns

- Growth with no bound: none. The only write, `direct_block`'s `open_direct_lines.<seat>.txt`, overwrites the file
  whole on each call.
- Two deciders: `check_pointers`' pointer shape follows `handoff.pointer_ids`/`handoff._bullets` by its own regex
  (the comment names the twin). No input was found where they differ; a differential test was NOT RUN.
- Stale requirement: the `__main__` refusal names the retired `sync-sources` verb only as a message; no code serves it.
- The control store was not initialised on this Mac, so `read_holds` returned a named could-not-look. The real
  hold check was timed only with an empty store.
- The cost of the `list_dispatch` gather and of `follow_through` was not timed here: each per-item call is a regex
  over one wait reason, which is cheap, but the call count per tick is NOT READ.

## Tests

Before and after the fix, all pass: `selftest_owed_view.py`, `selftest_owed_lines_named_trigger.py` (37/37),
`selftest_owed_sources.py` (14/14), `selftest_conversion_owed.py`, `selftest_role_start_package.py` (30/30,
including `test_owed_blind` through the hook), `selftest_open_direct_lines.py`, `selftest_wake_reads_once.py` (27/27).
The deletion is dead code only and adds no test, per `roles/code_review.md` (the other four kinds: existing tests stay green and
the search shows no reference left).
