# WB-cause-RIMMANDRAKE-REWRITE-CONDUCTOR-IDENTITY-AND-SPLIT-ROLE-FILE-INTO-CARDS-20261205-074425

| member | class | outcome | commit |
|---|---|---|---|
| RIMMANDRAKE_APPLY_FLEET_WAKE_PROMPT_TO_TERMINAL_PROFILE | REAL (an apply on Archmagi) + a wrong count in the tool | done: `--only BENCH --apply` on Archmagi (ssh mandrake@archmagi-wsl, bench clone); the live CONDUCTOR profile equals build('BENCH') field by field (only `commandline` changed: the new wake prompt); the tool counted every existing tile as "to update", so the outcome check could never pass; it now counts only a tile that differs (selftest red then green); fresh read repaired one older test gap at 4ba6075a74 | 713ffe996fec |

Evidence: the check run on Archmagi with origin/main's script printed `PLAN: 0 profile(s) to add, 0 to update, ...`. The WT backup is `C:\Users\Mandrake\AppData\Local\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json.bak`. The check needs Archmagi: on SteveDesktop no such settings.json exists (exit 1, "settings.json not found").
