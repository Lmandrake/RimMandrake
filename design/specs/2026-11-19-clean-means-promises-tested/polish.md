# Polish beside `design/specs/2026-11-19-clean-means-promises-tested/boundary.md`

- `src/RimMandrake/Utils/code_review_status.py` `mod_page_state`: a test-table run row with no `result` reads as PASS (`r.get("result", "PASS")`), and a row with no `command` is not compared. risk: a hand-written run row with only `ran` and `rc: 0` reads its bar green.
- `src/RimMandrake/Utils/code_review_status.py` `_boundary_states`: a page that cannot be read makes a file UNREADABLE only when no readable page names that file. risk: a file named by an unreadable page and by a readable passing page reads CLEAN, and the promises of the unreadable page go untested.
- `src/RimMandrake/Utils/boundary_pages.json`: two rows lie outside the `design/specs/*/boundary.md` glob that `check` reads (`2026-11-19-pushover-critical-alerts/triggers_boundary.md`, `2026-11-25-stevedesktop-work-vetted/testq/boundary.md`), so `check` never reads them as naming pages.
