# build_id reads a file again only when its stat stamp moved

Code: `src/RimMandrake/rimflow/judge_certificate.py`, the functions `build_id`, `_file_hash`, `_hash_store` and
`flush_hashes`. Tests: `src/RimMandrake/rimflow/selftest_build_id_reads_once.py`. Item:
`RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG`.

`build_id(root, paths)` is the content hash of a test's reads and its own file. A certificate stores it, and a later
reading compares it, so its value must not change with how it is computed. The Maturation Pipeline tick calls it for
every deciding test of every advancing mod, each tick (`certificate` -> `certify` -> `test_build`). On Archmagi at
3:00 AM PST 2026-12-05 one dry tick hashed 1,835 mod files (452 MB: textures, art sources, defs). The pages that the WSL
VM had evicted came back as page cache charged to the tick's 1G cgroup, up to 150 MB in under a second.

## What it accepts

- A root (a clone's top, or any folder) and repo-relative paths, as before.
- The stamps file `<root>/.git/rm-content-hashes-v1.json`, when `<root>/.git` is a directory. Another root keeps its
  stamps in the process only.

## Failures it does not survive

- A write that keeps a file's size, inode, mtime and ctime to the nanosecond. Git's index has the same limit.

## Promises

- **build-id-is-the-content-hash.** The id equals the plain content hash that `build_id` gave before the stamps
  existed, on the first call, a second call and in a new process.
- **build-id-reads-an-unchanged-file-once.** A second `build_id` over unchanged files opens none of them, in the same
  process and in a new process (the stamps persist in the clone's git dir, written at process exit).
- **build-id-reads-a-changed-file.** A file whose content changed, with the same size, gives the new content's id.
- **build-id-never-trusts-a-racy-stamp.** A file modified or changed within `RACY_S` of its hash is not kept, so the
  next call reads it again.

A torn or unreadable stamps file is said on stdout and every file is hashed. A stamps file that cannot be written is
said, and the next process hashes again: slower, never a wrong id.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
