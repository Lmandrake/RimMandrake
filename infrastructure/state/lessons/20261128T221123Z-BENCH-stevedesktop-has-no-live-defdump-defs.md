SteveDesktop has no live DefDump (defs.sqlite is only on Archmagi, under C:\Users\Mandrake\...\DefDump), so every scale_panel.Resolver() test fails here with 'unable to open database file'. Read the live dump read-only over Tailscale SSH (ssh mandrake@archmagi-wsl, sqlite3 uri mode=ro), or copy the few .py files to /mnt/d/ClaudeWork/scratch there and run them. Tests that need only the Resolver logic build a fixture defs.sqlite (selftest_scale_style_defs.py).
item: RIMMANDRAKE_SIZE_STYLE_DEF_ROWS_TANKS_SHRANK_TO_ONE_CELL
home: infrastructure/state/facts/instrument_traps.md
