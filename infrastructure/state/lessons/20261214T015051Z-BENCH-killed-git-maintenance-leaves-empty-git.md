A killed git maintenance leaves an empty .git/objects/maintenance.lock that git never expires (unlike gc.pid, dropped after 12 h); every later auto-gc in that clone then refuses silently, and packs and loose objects pile up for good (roles/DesignerCodex: 2115 packs, 48 GB .git, from 2026-12-09). Look for that file before blaming growth on the work; clone_pack.py now removes one held 12 h in a seat clone.
item: OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF
home: skills/git-efficiency
