# Boundary: the mirror writes what changed

Code: `src/RimMandrake/Utils/mirror.py`. Tests: `src/RimMandrake/Utils/selftest_mirror_delta.py` (offline; each `t_`
function is one promise below, by name). Version 0.1.0.

`./mirror sync` keeps `D:\Luke\dev\RimMandrake` as an export of origin/main with no writer. Until 2026-12-27 each sync ran
`git checkout -f` on the whole tree. That checkout looks at each of the 96,000 files over the Windows mount before it
writes the few that changed: 43 s of processor time a sync, 87 syncs in the day to 2026-12-27 1:25 PM PST, on Archmagi.

## ACCEPTS

- **the-commit-that-the-export-holds.** The first word of `MIRROR_HEAD` in the export.
- **the-new-tip.** `refs/remotes/origin/main` of the mirror's bare repo, after its fetch.

## DOES NOT SURVIVE (not promised)

- **a-hand-edit-for-less-than-a-day.** An edit by hand in the export stays until the next look at every file, at most
  `FULL_EVERY_S` (24 h) and one sync later. Before this page it stayed until the next landing. The export is no place to
  write.

## PROMISES (each one is owed a test of the same name)

- **a-sync-writes-only-what-changed.** A sync writes and deletes the paths that `git diff` names between the two commits,
  and looks at no other file. A renamed file, a change of case alone, a folder that becomes a file and a file that
  becomes a folder come out as origin/main has them. The index, `HEAD` and `MIRROR_HEAD` then name the new commit. A sync
  that is cut leaves `MIRROR_HEAD` at the old commit, and the next sync writes the same paths again.
- **a-whole-look-comes-back-each-day-and-when-the-delta-cannot-be-trusted.** The whole checkout runs when the last one is
  older than `FULL_EVERY_S`, after a failed sync (`MIRROR_STALE`), when the old commit or the index is missing, and when a
  `.gitattributes` changed. Danger: a delta alone would keep a wrong file in the export for good, and agents read the export
  as main.

Offline simulation: yes. A temporary origin, a bare repo and an export folder on the local disk; no network and no live mirror.
