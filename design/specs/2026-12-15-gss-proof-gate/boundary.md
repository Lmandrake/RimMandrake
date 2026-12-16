# BOUNDARY: Gimme Some Slack proof gate per commit

Code: `src/RimMandrake/GimmeSomeSlack/northstar/proof_all.py`.
Tests: `src/RimMandrake/GimmeSomeSlack/northstar/selftest_proof_gate_cache.py`.

## ACCEPTS

The proof CLI in a Git checkout. `--offline-gate` prepares the offline result before the caller takes a game.
`--live` consumes that result. Debug `--skip-offline` and `--rows-of` keep their existing partial-run meaning.
Enforced by: `proof_all.py:main`.

## PROMISES

- **same_clean_commit_reuses_gate.** Offline preparation retains the raw gate result and its generated design spec under the full HEAD commit in scratch; another preparation or live proof reads that result without rerunning the checks.
- **changed_inputs_cannot_reuse_gate.** A changed commit, dirty checkout, missing spec or changed spec cannot supply a cached pass. A gate whose checkout changes during computation is not saved.
- **live_requires_prepared_gate.** A live route without a prepared result refuses before constructing Proof or connecting to the bridge; Windows reads through WSL without running the offline checks.
- **cached_red_stays_red.** Failed and unmeasured offline results retain their original verdict. A live invocation's `--allow-red` changes only that invocation.

Enforced by: `proof_all.py:prepared_offline_gate`, `proof_all.py:main`, and `selftest_proof_gate_cache.py`.

## LIFE CYCLES

Absent -> computed offline -> retained for an unchanged clean commit -> reused. Dirty inputs compute offline without storage. A later commit prepares its own entry. A missing or changed spec needs offline preparation again. The cache is derived scratch data and can be deleted.

## DOES NOT SURVIVE

A corrupt cache file is a miss. Failed Git or disk operations can stop preparation. Concurrent preparation of the same commit is not serialized. Ignored build outputs and external dependencies are outside the clean-tree identity.

Offline simulation: yes. Temporary Git repositories, fake gate results and a Proof sentinel decide the cache identity, verdict preservation and ordering without a game.
