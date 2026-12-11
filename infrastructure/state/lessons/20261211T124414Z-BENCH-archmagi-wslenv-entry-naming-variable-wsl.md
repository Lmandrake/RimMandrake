On Archmagi a WSLENV entry naming a variable the WSL shell does not set (RM_DATA_ROOT/p) erases the value python.exe would inherit from Windows
item: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO

Measured 2026-12-11 (Pyrelands visit 1, continuation 4): with RM_DATA_ROOT/p in .claude/settings.json's WSLENV (72db3c89784) and RM_DATA_ROOT unset in the WSL shell, python.exe read RM_DATA_ROOT None; with WSLENV empty it read D:\ClaudeWork\rimmandrake from the Windows user environment. Every python.exe tool that resolves the data root (northstar_site.py --reload-only via rimbridge_client) died RmDataRootUnset. rmpaths now reads HKCU\Environment when both names are empty (77620cee2f, reader repair 8c00779b48). Check a new WSLENV name on both machines before landing it.
Proposed home: infrastructure/state/facts/tool_traps.md
