A run launched with detached_helper.py launch --host lost its env in Archmagi's record (fixed ea8b167ace), and SteveDesktop has no rm-run-alive.timer (measured 2026-11-29 4:13 AM PST), so a mod holder placed there must renew its own lease: ledger_open(remote=True) keeps the renewal line. Before sending any new kind of run to SteveDesktop, check what Archmagi's timers do for it that the host does not.
item: RIMMANDRAKE_PLACE_OFFLINE_MOD_STAGES_ON_STEVEDESKTOP_HE_RELEASED
home: design/specs/2026-11-29-stage-host/boundary.md
