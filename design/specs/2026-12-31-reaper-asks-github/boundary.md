# BOUNDARY: the reaper asks a clone's own GitHub origin what is landed, Design Version 0.1.0

Code: `landed_on_github`, `github_commits` and `_github_git` in `src/RimMandrake/Utils/scratch_reap.py`, called by
`unique_commits`. Readers of `unique_commits`: the reaper (`clone_state`), `src/RimMandrake/Utils/family_clean.py`, and the
pool's return sweep (`foreign_kept` in `src/RimMandrake/Utils/scratch_clone.py`). Item:
`RIMMANDRAKE_PROVE_LANDED_CLONES_THE_REAPER_REFUSES`, written 2026-12-31.

## The failure

The reaper proved a push only by the two mirrors of RimMandrake. On 2026-12-30 three clean, finished clones held 28.4 GB
that it could not take: a full clone of HanSolo (the bundle of 19,563 "unique" commits passed the 5 GB cap), a shallow
clone of HanSolo (`git bundle create` could not read a parent), and a `blob:none` clone of RimMandrake with work branches
(`git bundle create` could not read a blob). `foreign_kept` had a second, weaker proof: it trusted the clone's own tracking refs.

## The design

- When the mirrors leave a commit or an annotated tag that the clone alone seems to hold, `github_commits` fetches every
  branch and tag of the clone's GitHub origin, commits only (`--filter=tree:0`), into a bare repo of the reaper's own:
  `github_proof/` in its state dir, one repo for each address. It is asked once a process.
- A commit is landed when a branch or tag of GitHub reaches it, or when GitHub holds its twin: the same author, author time
  and subject, and each changed path left with the same mode and the same blob. A rebase leaves such a pair. A twin
  whose file differs, also only because someone else changed that file in between, is no proof, so the clone stays.
- It is all or nothing: one commit, stash, reflog entry or annotated tag that GitHub lacks, and the old way stands
  (a bundle, or a refusal).
- The clone is only read. Its refs, its config beyond the address of `origin`, and an origin that is a path prove nothing.

## ACCEPTS (the only inputs this is built for)

- **a-clone-whose-origin-is-github.** One `remote.origin.url` in the clone's own config, in one of the forms of `GITHUB_URL`.

## DOES NOT SURVIVE (not promised)

- **a-branch-that-github-drops-later.** A commit that only a work branch of GitHub holds counts as landed on the day it is read.

## PROMISES (each one is owed a test of the same name)

- **landed-clone-of-any-shape-goes.** A full, a shallow and a `blob:none` clone of any repo go with no archive when
  GitHub holds their commits, also when a rebase gave them other hashes there.
- **unlanded-work-stays.** Each shape stays when one commit is on no remote; so does a twin with other content, a commit
  that only the reflog names, a stash, an annotated tag that GitHub lacks, a branch that GitHub dropped before the pass,
  and a clone whose origin is a local path, also when its own config redirects a GitHub address there. An uncommitted
  file in a landed clone is archived first.
- **a-pushed-branch-is-landed.** A commit that only a branch of GitHub holds is landed.
- **github-unread-proves-nothing.** With GitHub out of reach, every such clone stays.
- **asking-writes-nothing-in-the-clone.** A clone that stays has the same files after the pass.
- **the-proof-repo-holds-no-copy-of-the-clone.** The proof repo runs no maintenance and borrows nothing while it fetches.
  In the trial of 2026-12-31, a fetch with the mirror borrowed packed 14 GB of borrowed objects into the proof repo.

## LIMITS

- `GITHUB_PROOF_S` (600 s for each git call) is a hang guard; its danger and measurement stand beside it.

## PROOF

- 2026-12-31, the selftest: red on the base for all three shapes; red for each planted fault (a twin's content not
  compared, an own tag not compared, no `--prune`, any origin taken as GitHub); green on the fix.
- 2026-12-31, the three real clones of the failure, read only: each reads no unique commit. First fetch: 28 s and 33 MB for
  RimMandrake (103,159 commits), 14 s and 6.5 MB for HanSolo. The full HanSolo clone was held by one annotated tag that
  GitHub lacked, `FlowWorks/v0.4.3`, rightly; the tag was pushed.
