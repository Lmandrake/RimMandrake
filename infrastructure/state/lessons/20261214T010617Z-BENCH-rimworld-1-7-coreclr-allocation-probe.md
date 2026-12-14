On RimWorld 1.7 (CoreCLR) an allocation probe must trust GC.GetAllocatedBytesForCurrentThread, which is monotonic across collections; the heap counter drops bytes of any call a collection lands in, so a 108 GB allocating call read near zero (5dcd294fbd).
item: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE
