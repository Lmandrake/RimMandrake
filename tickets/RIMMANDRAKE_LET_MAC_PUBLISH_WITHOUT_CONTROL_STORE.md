---
id: RIMMANDRAKE_LET_MAC_PUBLISH_WITHOUT_CONTROL_STORE
title: ./publish on a Mac crashes when the pipeline control store is absent
project: rimmaster
type: note
status: open
owner: lukas
created: 2026-12-17T16:32:55-08:00
updated: 2026-12-17T16:32:55-08:00
effort: 15m
source: manual
check: "{\"reason\":\"a reading, not a code check\",\"review_by\":\"2026-12-31\",\"type\":\"gap\"}"
---

Measured 2026-12-17 on the Desktop: ./publish of pipeline paths reached the door checks, then crashed in treecheck_slots.load_over -> control_settings.overlay_step: SettingUnreadable 'ticket-lane-steering: not initialised: ~/.local/state/rimmandrake/control/control.db does not exist'. The commit stayed local; landed instead from an Archmagi scratch clone (b3074d60). Either the Mac route is documented as 'publish pipeline code from Archmagi', or load_over treats a missing store as the default cap. Acceptance test: none, the route choice is the owner's.

## Log
- 2026-12-17T16:32 mt-515497/ticket: new (manual)
