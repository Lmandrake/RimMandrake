# BOUNDARY: restore an owned automatic ejection with its repair

Code: `src/RimMandrake/Utils/publish_ejected_repair.py`, `src/RimMandrake/Utils/selftest_publish_ejected_repair.py`, `src/RimMandrake/Utils/publish.py` and `src/RimMandrake/Utils/publish_job.py`.

`./publish --restore-ejected <revert SHA>` asks to restore one recorded automatic tip-check ejection into the replay candidate before replaying this clone's follow-ups. It does not change the general landed-twin skip rule. The canonical ejection record, full commit IDs, exact automatic revert tree and trailer, upstream ancestry, and a retained local original or proved landed twin must all agree. A local commit-creation reflog event must also identify the original patch: inheriting a foreign original at clone creation is not ownership. Missing creation provenance refuses. An unknown record, human revert, foreign unit or conflicting restoration refuses. Later upstream edits to any restored path refuse, including a human restore and reversion whose final bytes equal the automatic ejection. The working tree and refs are untouched by candidate construction.

The final candidate must contain a changed code/data file from the restored unit, beyond merely restoring it. Every check that caused the ejection must remain registered with its original arguments and unchanged executable source. Those checks run on the final committed candidate after any prepared repair and before pushing; red, missing or unreadable checks refuse. A retry validates the new candidate again. This is not permission to undo human decisions or waive a check.

Offline simulation: yes. Throwaway repositories reproduce automatic ejection, modify/delete replay failure, local twins, repairs, peer changes and failing admission without contacting the real remote.

## ACCEPTS

One explicit recorded automatic ejection whose original is retained locally; its later repair and normal follow-ups; clean nonoverlapping upstream changes.

## DOES NOT SURVIVE

Unrecorded/human/foreign reversions, modified ejecting checks, absent repairs, overlapping restoration conflicts or missing check registration. These refuse rather than infer authority.

## PROMISES

- **ejected-repair.** An owned automatic ejection can be restored with its real repair and follow-ups, while unsupported restoration and a red or altered ejecting check cannot push.
