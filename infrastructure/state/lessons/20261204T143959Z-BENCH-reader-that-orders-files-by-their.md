A reader that orders files by their last git commit (git log -1 -- <file>) pays about 0.66 s per file on this repo (measured 2026-12-04), because git walks history until it finds the file. A tick simulation that calls the reader many times in one process then runs for minutes: two selftests ran past 18 min in one publish. Cache the commit time per (path, file time, size). An edit or a pull rewrites the file, so the key misses when the answer can change.
item: RIMMANDRAKE_FIX_READINESS_READER_MISSES_IGNITION_LIST_PAGE_SAYS_NONE
home: skills/rimworld-modding/references/project-engine-facts.md
