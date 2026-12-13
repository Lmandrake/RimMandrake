# Boundary: the fixing run files the fresh reader of its fix (`src/RimMandrake/rimflow/fresh_reader.py`)


The steps below describe already filed reader tickets. New fixes use the beside reader in
`design/specs/2026-12-01-fresh-read-beside-run/boundary.md`. The legacy lane and effect checks still read their tickets.

Code: `src/RimMandrake/rimflow/fresh_reader.py` (all of it), `src/RimMandrake/rimflow/fixer_rule.py` (`READER_LINE`,
`READER_RULE`), `src/RimMandrake/rimflow/list_dispatch.py` (`_reader`).

## ACCEPTS

- **a-fix.** The published sha of the fix and the repo paths of the files it fixed; the fixing run's unit
  (`RM_ROLE_UNIT`, else `RM_DETACHED_UNIT`).

## DOES NOT SURVIVE

- **a-run-that-does-not-file.** The rule binds by brief; a run that ignores it files no reader. The footer carries it to
  every detached brief.

## PROMISES

- **existing-reader-checks-still-work.** The historic effect command accepts the commit and paths, and the lane
  can still parse the maker, commit and paths from the historic title.
- **the-lane-offers-the-reader-ticket.** The lane decides `launch` on a reader ticket whose check fails, and its Work
  brief carries the reader part: each file with its boundary page and tests, "You are not <maker>", and "Do NOT read
  the diff" and the earlier findings.
- **the-check-holds-on-a-review-record.** `holds` exits 0 when each file has a review record: READ-CLEAN on its present
  bytes, or FLAGGED (by the reader that fixed, on its present bytes; or before a later fix changed it, since nobody
  reviews a FLAGGED file again and its weekly examination reads it), 1 when one lacks it, 2 when the record could not be
  read.
- **the-rule-is-in-every-brief.** `detached_helper.FOOTER` renders the reader command from
  `fixer_rule.READER_RULE`.
- **a-read-with-wait-waits-for-a-reader-and-then-reads.** `read --wait` tries again every `WAIT_S` seconds while no
  reader can look, and reads when one can; without `--wait` one try, exit 2.
- **a-read-with-wait-never-retries-a-packet-over-the-cap.** A packet whose requested files and pages alone pass the
  reader's input cap (`PacketTooLarge`) ends `read --wait` at once with exit 2 and the words "read the files in
  smaller sets": waiting never shrinks a packet.

## LIFE CYCLES

- Existing tickets still reach the lane, which reads their briefs and review records. The `file` spelling now calls
  the inline reader. The rules for that reader live in the [Read beside boundary](../2026-12-01-fresh-read-beside-run/boundary.md).
