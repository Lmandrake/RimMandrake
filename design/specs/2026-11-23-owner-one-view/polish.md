# Polish beside design/specs/2026-11-23-owner-one-view/boundary.md

## (fresh read, WB-pipeline-read-rimflow-20261128-092425, 2026-11-28)

- src/RimMandrake/Utils/no_home.py: 194 the parameter `fresh` of `reading()` shadows the module function `fresh()` (line 187).

## (outside-reviewer scan, 2026-12-12)

- design/specs/2026-11-23-owner-one-view/boundary.md: 102-103 and 113-114 still say `maturation_now.live_facts` writes the shared view (`write_view`), whereas `maturation_now.main()` now calls `owner_queue.write_view` so `--print`/`--json` and other `live_facts` callers write nothing (`2d7b24ebff`).
