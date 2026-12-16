# Whole waste read: messenger.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 67.
Read all 536 lines (25,679 bytes) at origin/main `4a747fb9debb8b028a3db6bf813399789ccbe21f` on 2026-12-16
by detached waste worker w7 on the Work Desktop (macOS). Source SHA256 before:
`ef6399ab8a91c1e6687bfe8f415d9be054b8476fbf67966c51f2ca2072bd037f`; after the repair (535 lines):
`e22f147578f15bb9c78cf16084546e832239982ab3b646f988ddd474c61f34d0`.

## Before the read

No reads/ report covered this file. The newest review record is the flag
`infrastructure/state/code_review/flags/BENCH.jsonl:260` (2026-12-03), which the queue holds as debt;
no clean record after 2026-12-11 exists. The source's newest commit was
`a9aa1481cf43f99247dd017983262bb913114c15` (2026-12-05). This read neither clears that flag nor declares the file CLEAN.

## Recurring callers

The queue's timer chain (`rm-clone-return.timer` → `detached_helper.py` → `guiding_prose.py` → `role_models.py` →
`messenger_loop.sh` → this file) is a static mention chain: `role_models.py:81` names `messenger_loop.sh` in a text
string only. The real recurring callers are the messenger window itself, not a timer:

- `hook-guard`: every PreToolUse of the messenger window (`install_home` writes it, matcher `*`).
- `hook-stop`: every Stop of the messenger window.
- `install-home`: once for each window launch by `messenger_loop.sh`.

## Measurements

- **hook-guard, one call**: 0.07 s wall (`/usr/bin/time -p`, three runs: 0.11, 0.07, 0.07) against 0.03 s for a bare
  `python3 -c pass`. In-process import of the module: 0.034 s. `-X importtime` shows the module-level imports
  `owner_door` (4.5 ms cumulative), `open_front` (4.1 ms), `subprocess` (4.7 ms), `shutil` (3.3 ms), `glob` (1.9 ms),
  `pages_index` (1.5 ms), all paid by the guard although it uses none of them. About 40 ms for each tool call of a
  window run at human pace: **polish**, not significant (a hook at human pace is not a timer, landing, launch or store loop).
- **hook-stop**: reads at most the last 1 MiB of the transcript once (`run_end_wake.context_tokens`, `tail_bytes=1<<20`),
  then stops at the newest usage line. No whole read, no growth. No finding.
- **install-home**: reads Claude Code's config once and writes it only when the trust entry is missing. Measured on a
  141,879-byte config copy (the size of the real `~/.claude.json` here, 143,636 bytes): `main install-home` opened the
  config 2 times (once in `install_home`, again in `main`'s second `trust_home` call) and took 0.0037 s; one
  `trust_home` read took 0.0001 s. The second read is a repeated read of one file in one launch, about 0.1 ms each
  launch: **polish**, listed, not fixed.
- **status / stop / door / open**: one subprocess for each call, run by the window at human pace. No loop. No finding.

## Findings

- **Dead constant, `dead`, fixed.** `LOOP = os.path.join(REPO, ..., "messenger_loop.sh")` (old line 43). Search:
  `grep -rn "\bLOOP\b" src infrastructure skills` (py, sh, md) finds no reader of `messenger.LOOP`; the only other
  `LOOP` hit is `install_wt_seat_profiles.LOOP_TILES`, a different name. Deleted; behaviour unchanged.
- **Dead mutant plants in the selftest, `dead`, fixed.** `selftest_messenger.py --mutants` printed
  `MUTANT NOT PLANTED (its text is gone)` for 4 of its 19 plants: "markdown opens in another program" (the TYPORA
  literal), "a quote in his path ends the PowerShell string", "a web address opens in Edge" and "an open answer
  without its time". Their text left messenger.py in `a9aa1481c` (the openers moved to `open_front.py`), so the four
  plants test nothing and turn the mutant run red for that reason alone. The behaviours they guarded now live in
  `open_front.py` and its own selftest. The four plants are deleted; the other 15 stay.
- **Repeated config read at install-home, `wasteful`, polish (listed).** Measured above: 2 reads per launch, 0.1 ms.
- **Guard imports, `wasteful`, polish (listed).** Measured above: about 40 ms per hook call at human pace.

No duplicate decider or stale requirement met the evidence bar. `other(..., run=None)` keeps an unused `run`
argument that the selftest passes (`selftest_messenger.py:110`): polish.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_messenger.py`: before, 1 failed; after, the same 1 failed.
The failing check is `messenger-open-never-opens-under-test (the command line in a test records its opener ...)`:
on macOS there is no `/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe`, so `open_front` answers COULD
NOT LOOK. The same check fails the same way on unchanged origin/main here: **pre-existing, a host fact of this Mac**,
not a code fault. `selftest_open_front.py` fails 2 checks here for the same reason.

`selftest_messenger.py --mutants`: before, 34 PASS lines, with FAIL for the unmutated run (the macOS host fault above)
and 4 `MUTANT NOT PLANTED`; after, 34 PASS lines and only the unmutated FAIL (macOS host). Every remaining plant still turns
the checks red. The planted-fault checks were not added: the repair only deletes a dead name and four dead plants.

## NOT READ

- The WSL/Windows paths (`to_windows`, the `/mnt/<drive>` opener, `wslpath`) could not run on this Mac: COULD NOT LOOK.
- The live window's hook cadence (tool calls each day) was not measured; the window was not opened.
- The owner door's store growth belongs to `owner_door.py`, outside this read.
