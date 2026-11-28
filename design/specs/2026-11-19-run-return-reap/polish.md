# Polish beside design/specs/2026-11-19-run-return-reap/boundary.md

## (fresh read, WB-pipeline-read-rimflow-20261128-232156, 2026-11-28)

- `src/RimMandrake/Utils/systemd/rm-clone-return.service`: git holds it as mode 100755 and `systemd-analyze verify` warns that the unit is executable; its sibling units are 100644.
