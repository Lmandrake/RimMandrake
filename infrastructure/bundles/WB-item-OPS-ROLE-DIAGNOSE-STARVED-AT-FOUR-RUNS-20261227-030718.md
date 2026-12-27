# WB-item-OPS-ROLE-DIAGNOSE-STARVED-AT-FOUR-RUNS-20261227-030718 state

State on 2026-12-26 at 20:20 PST: done.

| member | class | state |
|---|---|---|
| OPS_ROLE_DIAGNOSE_STARVED_AT_FOUR_RUNS | REAL | closed at d6e210de68cf |

- The alarm was true. Archmagi restarted at 6:53 PM PST on 2026-12-25 while the Operations run rm-role-operations-1798251953 was live. The marker scan was blind after the restart, so the dead run held the role for 25 hours. `role_launch.ended` now reads the boot id of the run (d6e210de68cf).
- The clone of Operations held one commit that the restart kept from landing. It landed as 3cf7aa2477cf.
- Each alarm that Operations was down went to nobody, because the ledger ticket of the role is closed. A role alarm now goes to the Conductor (83950e9d3be3).
- The one stuck run had no boot id. Its boot id was written to `state.json` by hand from `journalctl --list-boots`. The copy from before is `D:\ClaudeWork\rimmandrake\ops_diag\state_before_boot_amend.json`.
