On Monolith a 0-byte ~/dev/HanSolo/.git/index.lock with no git process left (2026-12-23 3:15 PM and 2026-12-24 2:08 AM) made every git pull there fail quietly, freezing the Mac clone up to 1,226 commits behind, so fix folders copied stale source. Check pull's exit status; when it fails on index.lock and no git process runs, remove the lock.
home: NONE
