# RIMMANDRAKE_PROVE_LANDED_CLONES_THE_REAPER_REFUSES

## What is wrong
- `scratch_reap.py` refuses a clean clone whose work is all on GitHub, because `unique_commits` trusts only the mirrors of RimMandrake. Three such clones held 28.4 GB of the 30.4 GB refused on 2026-12-30 (line 25 GB, `scratch_reap_sanity.json`).
- Three shapes fail: a full clone of HanSolo (its bundle is over the 5 GB cap), a shallow clone of HanSolo (`git bundle create`: could not read a parent), and a `blob:none` clone of RimMandrake with work branches (`git bundle create`: unable to read a blob).

## What to build
- Ask the clone's own GitHub origin for its refs (`ls-remote`). Count a commit that those refs reach as pushed. An origin that is a local path proves nothing.
- Drop a local commit whose patch-id twin is on the origin's main (a rebase or `git am` leaves such commits).
- What cannot be read stays REFUSE. `foreign_kept` in `scratch_clone.py` holds a near proof for the pool folders: use one decider, not two.

## Done when
- Acceptance test: one new selftest of `scratch_reap` with the three shapes, each landed (taken) and each with one unlanded commit (refused); red before, green after.
- A live run of `rm-scratch-reap` ends with `refused_gb` under 25.

## Filing
- The filing class says `independent`; the real reason is that Operations starts no helper, and a change to the program that deletes clones needs a fresh reader.
