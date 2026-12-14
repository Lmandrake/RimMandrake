claude_pause in list_dispatch.json has an 'until' that is prose only: no code lifts the pause at its end, and no reading sees a pause that outlived its end. Whoever owns the end (the order's own clause) must lift it by hand with list_dispatch.py pause claude off, then ./publish list_dispatch.json.

Corrected by Crystallize 2026W51 (2026-12-14): since f7d82ebe3e (2026-12-09 19:04 PST), claude_pause lives in the control store, not list_dispatch.json: `list_dispatch.py pause claude off` writes `ticket_lane.claude_pause.*` in the store and binds at once, so no ./publish follows it. The rest still holds: no code lifts the pause when its 'until' passes.
home: src/RimMandrake/rimflow/roles/operations.md
