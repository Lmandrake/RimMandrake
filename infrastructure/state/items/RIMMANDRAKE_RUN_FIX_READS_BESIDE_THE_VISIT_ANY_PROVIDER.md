## spec

Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part F. Read the whole page first; the user's words are on the items that the page's last section names.
Write the boundary page before the code (`CLAUDE.md` §Code is clean when its promises are tested). Build on what
exists. A defect with a known fix that you meet is fixed in your run. Switch the built thing on; do not ship it disabled.

Today the fresh read of each mod fix that a visit makes (`fix_reviews.jsonl`) and the re-read of `build_state.md` wait for a steward run in a Claude slot after the visit, and the Stage 6 exit waits for them (Utility Creatures 0.1.0: 7 of 7 PASS at 4:20 AM PST 2026-12-10, then over 6 hours `slots_full`). Change: when a visit lands a mod fix, the work router starts its fresh read at once as its own job, on any provider with capacity and capability (name no provider in code; `CLAUDE.md` §Any provider can do any pipeline job). The reads hold the version's pass tag; they do not hold the Stage 6 exit or the walk brief. Also check that the router's order (`design/specs/2026-12-10-who-starts-next/`, switched on 11:16 AM PST 2026-12-10) starts the live loop of judge, repair and second look before every job but an emergency fix; the user: "Live judging, fixing, retesting, rejudging should get the highest priority of all jobs except emergency fixes." Repair the order if it does not.

## verify

Acceptance test: a selftest where a visit row with `mod_fix` and no fresh read (1) makes the router offer a read job that names no provider, and (2) leaves the Stage 6 exit met while the pass tag is refused; red before the change on Utility Creatures' visit 1 records. A router replay case: a waiting judge look beside a live game starts before a waiting build and a waiting review.
