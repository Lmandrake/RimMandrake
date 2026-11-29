A selftest that starts real processes marked for a machine-wide scan (RM_ROLE_UNIT and /proc) must put its pid in every name that it builds into a marker. Two copies at one time (two publishes, or a publish and code_review_status check) otherwise build the same unit names and reap each other's children: selftest_detached_reap gave 11 FAILs in 8 concurrent copies and 1 false red in about 20 serial runs on a busy machine. A per-process temp folder does not isolate the scan.
item: RIMMANDRAKE_READ_FIX_28D22CC4B1_WITH_FRESH_EYES
home: skills/rimworld-modding/references/project-engine-facts.md
