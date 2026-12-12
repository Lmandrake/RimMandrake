# Named publication from a sparse clone

Code: `src/RimMandrake/Utils/publish.py`, `src/RimMandrake/Utils/selftest_publish_sparse_paths.py`.
Test: `python3 src/RimMandrake/Utils/selftest_publish_sparse_paths.py`.

Offline simulation: yes. A temporary Git repository reproduces sparse path staging and exact commit membership; no game or network is needed. The test does not certify remote push availability.

## PROMISES

- **named_sparse_paths_commit**: Explicitly named new artwork and an already-staged deletion outside the sparse checkout commit together. An unrelated omitted tracked file remains in the commit tree, and a staged peer edit stays outside this commit. An ordinary named edit still commits.

The range is a cone-sparse repository with an included source folder and an excluded artwork folder. The fixture includes new artwork and an already-staged deletion. Unrelated omitted artwork and a separately staged peer edit must survive. This fixes the observed refusal on LeaningScrub's native thunderstep artwork move. The escaped or unintended path count has limit zero. This boundary does not change which paths a caller authorizes.
