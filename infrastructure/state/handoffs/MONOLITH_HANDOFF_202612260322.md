# MONOLITH_HANDOFF_202612260322 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612260233`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
rimflow's `model.registry_path()` now finds Lodestar's registry the way Lodestar's own `lib/paths.data_root()` does (13f4dae35a); any other RimMandrake reader that still hard-wires `~/dev/Lodestar` for DATA (not code) is broken the same way since the 2026-12-25 move to `~/dev/MandrakePrivateData/lodestar`. Known and left on purpose: `Utils/rmpaths.py` `_cache_key` (machines.md; only loses its cache) and `Utils/statusline.py` `BUDGET_READ` (code, did not move). (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- `RIMMANDRAKE_REPAIR_NAMECHECK_REGISTRY_PATH_AFTER_DATA_MOVE` is fixed and landed but still open in the ledger: `rimflow close` refused from this Mac (see traps). Its `--effect` acceptance command now exits 0, so the list_effect tick should close it.
- Two pipeline selftests are red on origin/main before this session's work and stay red: `selftest_filing_gate.py` and `selftest_never_refuse_conductor.py` (the second wants Linux `systemd-run`). The door names both as defects to fix; not started.
- Still open from the incident check (MONOLITH_HANDOFF_202612260233): Homebrew node on Monolith reinstalled at 16:10 PST by an unknown actor; repo write access held by `bannigan` and the SteveDesktop deploy key; Homebrew zsh absent on both Macs.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `RIMMANDRAKE_REPAIR_NAMECHECK_REGISTRY_PATH_AFTER_DATA_MOVE` — fix 13f4dae35a landed, item open; NEXT: run `python3 src/RimMandrake/rimflow/cli.py show RIMMANDRAKE_REPAIR_NAMECHECK_REGISTRY_PATH_AFTER_DATA_MOVE` and, if the tick has not closed it, close it from a Linux seat with `--sha 13f4dae35a`
- Linux run of the new hook case — the default-pool-root case in `.claude/hooks/selftest_block_trap_commands.py` runs only where home is /home/mandrake, never yet run; NEXT: run `python3 .claude/hooks/selftest_block_trap_commands.py` on a Guardian or Archmagi seat
- `RIMMANDRAKE_REPAIR_RIMSAGE_LOCAL_SERVER_PATHS` — `.mcp.json` rimsage16/17 paths exist on neither Mac; NEXT: ask him whether to clone RimSage16/17 into ~/checkout and fix the bun path, or drop the two local servers

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- `rimflow close` on a Mac seat misreads a selftest under `.claude/hooks/` as a hook and refuses (filed: LESSONS)
- `fresh_reader.py read` on Monolith returns COULD NOT LOOK: `~/.local/state/rimmandrake/control/control.db` does not exist here; a fresh Opus rm-consult reader stood in (filed: LESSONS)

## Commits

```
92ee5fc167 ledger: RIMMANDRAKE_BRING_THE_REDRAWN_EXPERTOFFERS_ASK_BUTTON_HSW direct
54b847c041 ledger: RIMMANDRAKE_RESERVE_OLD_TICKETS_F56B3314039FE121 renew
c769acd2bd RIMMANDRAKE_HIS_WORDS_OF_2_20_PM_PST_2026_12: record deferred vanilla tech branch re-imaging (Scrapper battery charge bar) in design/pre_design_concepts/
03d81f96bd said: 1 event(s) of his words from Archmagi (said.py lander)
46fad9696d ledger: RIMMANDRAKE_CANON_PAGE_FOR_GEYSERS_AND_GAS_VENTS_AND_EVERY direct
ebae7c6eba said: 1 event(s) of his words from Archmagi (said.py lander)
526e1866f7 ledger: RIMMANDRAKE_FINISH_SEVEN_SMALL_OLD_DIRECT_LINES_OFFLINE renew
b21333f691 ledger: spawn
35e62ed120 ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_29EC5267 note
ce713c3975 machine load: a disk stall counts only beside a jammed disk; a queued launch that its host holds stays queued
ea4fdeab9a machine load: a disk stall counts only beside a jammed disk; a queued launch that its host holds stays queued
61269fa48a ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_91DE5070 note
4266ddca5d said: 1 event(s) of his words from Archmagi (said.py lander)
2b664dc492 said: 1 event(s) of his words from Archmagi (said.py lander)
e959f27cc9 ledger: RIMMANDRAKE_RESERVE_OLD_TICKETS_F56B3314039FE121 claim
8b10e4e56e ledger: RIMMANDRAKE_RUN_THE_FRESH_READ_OF_THE_CHRONICLE_RESEND_FIX direct
2f5f02ba2d ledger: RIMMANDRAKE_CORRECT_THE_FALSE_STATEMENT_IN_SRC_RIMMANDRAKE direct
6a86c77726 said: 1 event(s) of his words from Archmagi (said.py lander)
dd2461d4a0 said: 1 event(s) of his words from Archmagi (said.py lander)
abc65c68dd said: 1 event(s) of his words from Archmagi (said.py lander)
... 46 more: git log --oneline f140ed2860..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

