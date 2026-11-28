# Polish beside design/specs/2026-11-23-owner-one-view/boundary.md

## (fresh read, WB-pipeline-read-utils-20261128-092119, 2026-11-28)
- `src/RimMandrake/Utils/owner_queue.py` the html form of `one_view` does not collapse newlines in `q`; the md form clips through `_clip` (0 of 1137 open items hold a newline, measured 2026-11-28).
- `src/RimMandrake/Utils/owner_queue.py` the md form of `one_view` prints `not filed anywhere: N` in the header; page entry `one-view-shows-his-ours-and-the-count` says after the others.

## (fresh read, WB-pipeline-read-rimflow-20261128-092425, 2026-11-28)

- `src/RimMandrake/Utils/maturation_now.py` phone overview: prints "Needs Mandrake (0)" when the ledger was not read, where needs_panel prints UNMEASURED.
- `src/RimMandrake/Utils/maturation_now.py` page writers: every writer uses the same `<path>.tmp` name, so a hand `tick --page` during the page timer can race (the PNG writer already uses its own name).
- src/RimMandrake/Utils/no_home.py: 194 the parameter `fresh` of `reading()` shadows the module function `fresh()` (line 187).
