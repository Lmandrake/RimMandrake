# Polish beside design/specs/2026-11-27-deploy-listing/boundary.md

## (fresh read, WB-pipeline-read-utils-20261128-092119, 2026-11-28)
- `src/RimMandrake/Utils/deploy_def_guard.py` the NON_DEF_DIRS prune applies at any depth, so a Defs/Sounds/*.xml inside a non-target game copy is not walked; no repo mod has such a folder.
