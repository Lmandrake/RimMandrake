# Whole waste read: mod_owner_hold.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 63.
Read all 536 lines (27,404 bytes) at origin/main `c18763ad9efb4caab6c95dc0462246580b5e2dc2` on
2026-12-16, by detached waste worker w4 on the Work Desktop (macOS). Source SHA256 read:
`b06c895e18fa661b3fbd222775d0bb30beffe7e48a5be262747a01609488706c`; after this read's docstring repair:
`d90e47587dbe08f657cc649a5092819316ffd629a51b0e11d903177d5a49f7cb`.

## Before the read

No reads/ report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:561` (2026-12-02); the later flag at
`infrastructure/state/code_review/flags/UNSEATED.jsonl:17` (2026-12-07) remains debt. This read neither clears
the flag nor declares the component CLEAN. The source's newest commit was `919836f102` (2026-12-07).

## Recurring callers

Queue timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` (`launch_note`
reads `MOH.load`). Other recurring callers found by import search: `maturation_dispatch.py` (the tick: one
`OH.load()` per tick, then dict lookups), `list_dispatch.py` (`rm-list-dispatch.service`: `_held(m)` per advancing
mod), `role_launch.owner_held`, `ops_watch.py`, `maturation_rescue.py`, `maturation_autonomy.py`, `mod_next.py`,
`work_router.py`, `work_bundle.py`, `fresh_read_beside.py`, `quiet_scan.py`. Enabled timers were not measured
(macOS: no systemd).

## Measurements

Taken against a control store restored from `infrastructure/state/control/acts.jsonl` (1,207 acts, 13 mod-scope
rows, 46 known mods, 12 advancing):

- `load()`: 1.4 ms warm, 2 `control._q` queries.
- 20 × `held("Pyrelands")`: 22.8 ms (about 1.1 ms each; each call re-reads the store).
- `list_dispatch` advancing loop (`[m for m in known_mods(advancing_only=True) if not _held(m)]`): 19.3 ms, 12 `_q`.
- `owner_lifts()`: 7 rows, 6.7 ms. Import of `mod_owner_hold`: 12.4 ms cumulative (`-X importtime`).

## Findings

- **Stale prose about the mirror, stale-requirement, fixed (docstring only).** The module docstring said holds are
  "mirrored to mod_owner_hold.json beside this file" and "Every write below changes the store first, then rewrites
  the file". Since `7eb0839ba5` (RIMMANDRAKE_MOVE_HOLDS_AND_PAUSES_INTO_STORE_ONE_HOME, 2026-12-02) the checked-in
  file is a stub with only `_doc` and no `holds` list; `load_file()` on it raises Unreadable (measured: `no "holds"
  list`), and a file is read or mirrored only when `RM_OWNER_HOLD_FILE` names one (tests and `tick_sweep.py`).
  The docstring now says so. The AST of the code apart from docstrings is identical before and after (checked with
  `ast.dump`).
- **Readers outside this file that still read the stub, listed (not fixed: other files, and the fix changes what a
  check reads).** Two callers pass the stub path to this module and get a wrong answer:
  - `src/RimMandrake/rimflow/designer_cleanse.py:1070` `_hold_refusal` calls
    `MH.load(os.environ.get("RM_OWNER_HOLD_FILE") or MH.PATH)`. With no env set, `load(path)` reads the stub alone,
    raises Unreadable, and `_hold_refusal` refuses EVERY mod. Measured: unheld `Ignition` and held `Pyrelands` both
    return "the owner's hold file is unreadable (… no "holds" list)". Five call sites (`:1129`, `:1466`, `:1493`,
    `:1798`, `:1878`). No timer was found that runs `designer_cleanse.py`, so this is a hand/launch path. Smallest fix:
    `MH.held(mod)` (store read via `load()`), keeping the explicit file only when `RM_OWNER_HOLD_FILE` is set.
  - `src/RimMandrake/Utils/maturation_convergence.py:361` `quiet_mods` reads the stub through `MOH.load_file`,
    swallows Unreadable, and so quiets no held mod. Measured: owner-held concept `PyrelandsMechanics` is not in
    `quiet_mods`' "held by the owner" set. Called from `maturation_dispatch.py` (the tick). Its own docstring says it
    reads the "control store owner layer". Smallest fix: `MOH.load()` filtered to rows without `control`.
- **Repeated store reads per mod, wasteful, polish.** `held(name)` with no `holds` re-reads the store each call;
  `list_dispatch._held` loops 12 advancing mods → 12 store reads, 19.3 ms per pass. The cost is milliseconds per
  timer firing; not significant. A fix would pass one `load()` into the loop in `list_dispatch.py`, not here.
- **Fixture-only branches, dead, polish.** `_rewrite` and the `path=` branches of `lift` and `allow_design` are
  reached only from selftests (`selftest_mod_owner_hold.py`, `selftest_designer_cleanse.py:566-577`); search of
  `src` for `.lift(`/`.allow_design(`/`._rewrite(` callers found no production caller. Not on a timer path; they are
  the test fixture of the file contract, so left.

No duplicate-decider within this file: `conductor_window` delegates to `principal`, and `key` here and
`control.key` are the same expression (one-line twins, no input where they differ). No unbounded growth: this
module appends nothing; `lifted` in a mirror file is grown only under `RM_OWNER_HOLD_FILE`.

## Tests

`python3 src/RimMandrake/rimflow/selftest_mod_owner_hold.py`: ALL PASS before and after.
`python3 src/RimMandrake/rimflow/selftest_control.py`: FAILED 20 (look-reservation race checks) both on unchanged
origin/main `c18763ad9e` and after the repair, the same failures: pre-existing, unrelated to this file.
No new test: the change is docstring-only and behaviour cannot differ (AST equal).

## NOT READ

Enabled timers and live call rates (macOS, no systemd): COULD NOT LOOK. The SteveDesktop snapshot path
(`control_snapshot.snapshot_holds`) was read but not run. The live control store's size was not measured; the
restored copy stands in for it. No model, game or bridge action was taken.
