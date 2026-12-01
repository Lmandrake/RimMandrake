# Polish beside design/specs/2026-11-19-run-return-reap/boundary.md

- `src/RimMandrake/Utils/systemd/rm-clone-return.service`: its budget comment derives `TimeoutStartSec=46240` from returns only (289 s x 16 clones x 10); `return --all` now also runs one `finish --unit` per dead run (`finish_dead`, its own 21600 s deadline) inside that limit, and no finish duration is measured there. Measure a sweep's finish from the journal and restate the derivation.
