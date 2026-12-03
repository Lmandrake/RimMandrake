# Polish beside design/specs/2026-11-23-owner-one-view/boundary.md

## (fresh read, WB-pipeline-read-utils-20261128-092119, 2026-11-28)
- `src/RimMandrake/Utils/owner_queue.py` the html form of `one_view` does not collapse newlines in `q`; the md form clips through `_clip` (0 of 1137 open items hold a newline, measured 2026-11-28).
- `src/RimMandrake/Utils/owner_queue.py` the md form of `one_view` prints `not filed anywhere: N` in the header; page entry `one-view-shows-his-ours-and-the-count` says after the others.

## (fresh read, WB-pipeline-read-rimflow-20261128-092425, 2026-11-28)

- src/RimMandrake/Utils/no_home.py: 194 the parameter `fresh` of `reading()` shadows the module function `fresh()` (line 187).
