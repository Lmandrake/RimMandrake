# BOUNDARY: resolve committed replay conflicts against observed blobs

Code: `src/RimMandrake/Utils/publish_replay_resolution.py`, `src/RimMandrake/Utils/selftest_publish_replay_resolution.py`, `src/RimMandrake/Utils/publish.py` and `src/RimMandrake/Utils/publish_job.py`.

`./publish --resolve-replay <manifest.json>` accepts an investigator's already reconciled committed HEAD bytes for explicitly named replay conflicts. The manifest records full origin and HEAD revisions, their exact per-path blob and mode, and a reason. Only actual conflicts in paths changed by the replayed local commit can use those bytes. Missing paths, uncommitted desired bytes, changed origin or HEAD snapshots, malformed manifests and unexpected conflicts refuse. Unrelated remote files are preserved. No working tree, index or ref is changed while constructing the candidate.

A candidate which used the manifest carries its content identity. Before push, after any prepared repair, the same manifest must still match the final candidate and current upstream blobs. An origin retry can preserve unrelated changes; a changed observed path requires a fresh reconciliation. Normal candidate checks and the automatic ejection's original check remain mandatory. The manifest waives no check and performs no semantic merge itself.

Offline simulation: yes. Throwaway repositories reproduce the four-conflict source/record pattern, real committed resolution, extra remote changes, deleted files, changed snapshots, missing/unused rows and a repaired candidate admitted by the normal publisher.

## ACCEPTS

Explicit reconciled committed bytes for observed local replay conflicts, with unchanged compared snapshots and normal checks.

## DOES NOT SURVIVE

An unobserved edit, uncommitted resolution, unexpected conflict, malformed or stale manifest, or a candidate whose resolved bytes changed. Those refuse.

## PROMISES

- **observed-resolution.** Observed local conflicts can use the declared committed resolution without losing unrelated upstream edits; stale, uncommitted, unexpected or changed candidate resolutions cannot push.
