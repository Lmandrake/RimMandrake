# Polish beside design/specs/2026-11-29-release-live-run/boundary.md

- `design/specs/2026-11-29-release-live-run/boundary.md` **the-release-records-the-live-runs-it-read** (fresh read, WB-pipeline-read-other-20261129-134409): "A read that does not match records no `live`, and the gate refuses it stale" holds for a read below the reading's `stage_tokens`. A read more than `READ_SLACK` above the reading is not refused once the spend climbs to it. Only a mistyped number makes such a read: the pause line prints the current spend.
- `design/specs/2026-11-29-release-live-run/boundary.md` last line: "`polish.md` (none yet)" is stale now that this file exists. Drop "(none yet)" at the next change of the page. It is not changed here, so the page's fresh-read record stays on its present bytes.
