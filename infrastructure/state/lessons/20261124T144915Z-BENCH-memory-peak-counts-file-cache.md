A systemd 'memory peak' line counts file cache. The Dispatch tick's peaks of 800-900 MB on 2026-11-24 were at most 421 MB anon; the rest was git log reading the dispatch clone's 10.6 GB pack, which the kernel takes back. Split anon from file (memory.stat every 0.5 s, with the cgroup's processes) before you blame a unit's memory, and read swap peak and a hit limit as the harm.

Again on rm-scratch-reap, 2026-12-01: systemd memory peak 5.4-10.7 GB an hour, of which anon 0.06-0.54 GB and Python heap 70 MB (git ls-tree maps 850 MB of pack; find and walks charge 1 GB of dentries). Here the cache did harm: 70 of 103 drvfs ENOMEM minutes of other processes fell inside its runs (38 % of the time). MemoryHigh=2G on the unit held the cache to the line at no time cost (A/B dry pass on the live tree: 201 s vs 213 s, same rows).

Seen again 2026-12-05: a Gemini unit with a 9.2G journal peak held at most 0.70 GiB anon and 0.34 GiB kernel across its ./publish; the Gemini cap had been sized from the journal peaks (6-12.5 GB) and was set again from anon (codex_lane.GEMINI_MAX_LIVE).

2026-12-11: the same tick reached its 1G MemoryMax in 1,214 of 16,891 ticks (14 days) and failed with ENOMEM 15 times, at 773 MB RSS while reading 2 GB of files a tick; cutting the reads (design/specs/2026-12-11-dispatch-tick-reads/boundary.md) brought RSS to 278 MB, and the cap went to 3G.
item: RIMMANDRAKE_SLIM_TICK_MEMORY_PAGE_BUILD_HITS_ONE_GIG_TICK_TOOK_FIVE_MIN
