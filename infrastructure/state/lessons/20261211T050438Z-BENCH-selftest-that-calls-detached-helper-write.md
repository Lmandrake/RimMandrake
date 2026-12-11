A selftest that calls detached_helper.write_record or read_record writes the REAL run-record folder unless its env sets RM_DISPATCHER_STATE (doorbell.state_dir); RM_DATA_ROOT does not redirect it. A test that wrote then removed a record named like a live unit deleted the live FlowWorks driver's record on Archmagi (2026-12-10), and dispatch status read the run DEAD. Set RM_DISPATCHER_STATE to the temp folder and assert DH.runs_dir() is inside it before any write.
item: OPS_INGAME_VISIT_DRIVE_DPOF
home: skills/live-debugging-proof-harness/SKILL.md
