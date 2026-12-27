Loose git objects are measured in bytes, not only counted: each commit of a ledger shard leaves a whole new loose copy, so a clone can hold 4.8 GB in 5317 loose objects while git's own 6700-object line reads fine. Read size and size-pack of git count-objects -v before you look for another holder of the disk.
item: OPS_DISK_DRAIN_XPPR_XYMP
