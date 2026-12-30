# Clone movement preserves unrelated staged deletions and unlanded appends

Code: `src/RimMandrake/Utils/seat_sync.py`, `src/RimMandrake/Utils/selftest_seat_sync_sparse_deletions.py`.
Tests: `src/RimMandrake/Utils/selftest_seat_sync_sparse_deletions.py`.
Command: `python3 src/RimMandrake/Utils/selftest_seat_sync_sparse_deletions.py`.

Offline simulation: temporary real Git repositories, cone sparse checkouts with
ordinary and sparse indexes, actual seat_sync and publish branch-move primitives.
No production branch, remote, game or publication is changed.

## PROMISES

- **sparse_deletion_survives_reset_keep**: An already-staged deletion outside the
  sparse cone remains staged after an unrelated target advance. Unstaged peer
  text and binary bytes survive; omitted unrelated entries remain omitted.
- **sparse_deletion_survives_merge_and_protection**: The same deletion survives
  dirty carry and protected-path transport while those paths retain their proper
  merged/held bytes.
- **sparse_deletion_survives_publish_move**: publish's real clone-move delegation
  retains the already-staged deletion beside the unrelated published unit.
- **changed_deleted_path_refuses**: A staged deletion which overlaps changed
  upstream content refuses; an unrelated deletion is not silently dropped or
  substituted for changed content.

- **concurrent_staged_binary_is_never_overwritten**: If a peer stages different
  binary bytes between inspection and restoration, Git's native cached-apply
  old-blob check refuses atomically and keeps that new index blob. The captured
  full staged tree is retained at a named local rescue ref, so earlier deletion
  intentions remain inspectable.
- **included_cached_delete_and_refused_move_keep_index_intent**: An included
  cached-only deletion retains its working file and staged intent. A refused
  move preserves HEAD, the original deletion patch and peer bytes.
- **clean_union_file_takes_upstreams_mode**: A clean `merge=union` file whose mode
  upstream changed, with or without its bytes, moves by the plain reset: the branch
  reaches the target, the file holds upstream's bytes and mode, and the tree is clean.
- **unlanded_append_under_a_mode_change_is_kept**: The same file with an append that is
  not landed (unstaged, staged, or written after the last look for dirt) refuses the
  move. HEAD, the index entry, the appended line and the mode stay as they were.

The range covers nine binary deletions, literal bracket/space/tab/newline path
names, included and excluded paths, normal/sparse indexes, native reset_keep,
reset_merging carry, protected overlays and publish._move_branch. Staged deletion
is an index fact; absence caused solely by skip-worktree is never invented as a
deletion. Upstream's already-committed deletion needs no local deletion restored.
The allowed count of lost paths, overwritten bytes and false successful moves
is zero. Concurrent index changes are guarded before restoring a deletion.

## Evidence,2026-12-12

Before the fix, the isolated regression observed all nine staged deletions lost
through reset_keep, merge/protected transport and actual publish._move_branch:
three promises RED. The first restoration then observed a race which silently
removed a peer's replacement index blob: RED. Replacing blind removal with Git's
own cached binary-patch validation made the complete12-case matrix GREEN,
worst0 lost paths/overwritten bytes/false successful moves, limit0 (~1.2seconds).

Existing selftest_seat_sync.py, selftest_seat_sync_head_moved_under_carry.py,
selftest_seat_sync_non_utf8_patch.py, selftest_seat_sync_unindexed_shard.py and
selftest_publish_sparse_paths.py remained green. Tests only move temporary
repositories; no real clone, remote or publication was touched.
