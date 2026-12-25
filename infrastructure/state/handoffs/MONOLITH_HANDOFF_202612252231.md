# MONOLITH_HANDOFF_202612252231 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612251716`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
The Monolith window was closed by the owner (2026-12-25 2:2x PM: context too large). The full account of the night is MONOLITH_HANDOFF_202612251716; since then Watchers 0.1.9, Inhabited 0.1.1 and SmallThings 0.2.3 went READY FOR A LANDER, and his card of Dec 25 9:49 AM (only Greentide, Contagion, SmallThings, ExpertOffers, Warscar until Wed Dec 30 noon) holds every other mod. (see: MONOLITH_HANDOFF_202612251716)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- His card of Dec 25 9:49 AM is in force; LeaningScrub 0.1.5's fix pass (20 of 20 in source) sits held with HOLD_BLIND until Dec 30 noon or a Conductor line.
- Picks owed to him are listed in MONOLITH_HANDOFF_202612251716 (What the owner should see), plus Watchers WA1-11 (review_outbox/questions.md).

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `Monolith sweep` — the in-session cron 2cf1556c is deleted and nothing runs on Monolith; NEXT: a new window recreates it from the prompt in MONOLITH_HANDOFF_202612241840, taking only passes of the five active mods until Dec 30 noon.
- `LeaningScrub-review1` — fixer done, blind read held by HOLD_BLIND under his card; NEXT: after Dec 30 noon or a Conductor line, delete HOLD_BLIND and run bin/pass_pipeline.sh LeaningScrub-review1 under a Monitor, then its READY line.
- `Monolith control store` — fresh reads of 2026-12-24's two code fixes still owed (no control.db); NEXT: ask the Conductor whether Monolith runs `pipe init --import`.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- (none new since MONOLITH_HANDOFF_202612251716; its traps are filed there) (filed: lessons)

## Commits

```
1a88f1c7a0 said: 1 event(s) of his words from Archmagi (said.py lander)
5638e8615a said: 1 event(s) of his words from Archmagi (said.py lander)
db6f593c14 ledger: RUNNER ingest of 1 testq job(s)
72dbc96af2 said: 1 event(s) of his words from Archmagi (said.py lander)
c0482785d4 ledger: RUNNER ingest of 1 testq job(s)
5a65f9f44a ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
7ede7c2bbb ledger: RUNNER ingest of 1 testq job(s)
637241e732 ledger: DISPATCHER notes (1)
9f77218e02 ledger: RUNNER ingest of 1 testq job(s)
9f23348385 ledger: RUNNER ingest of 1 testq job(s)
c5622fced7 seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
71f2a9f46c ledger: RUNNER ingest of 1 testq job(s)
72dcf3527d ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
ca882aa7bf ledger: DISPATCHER notes (1)
73abed2195 said: 1 event(s) of his words from Archmagi (said.py lander)
9ea8ea0665 said: 1 event(s) of his words from Archmagi (said.py lander)
5efec821a9 ledger: BENCH role run (role clone Operations)
152fd15891 said: 1 event(s) of his words from Archmagi (said.py lander)
494e18095b said: 1 event(s) of his words from Archmagi (said.py lander)
e3c3996dbc Jawa warren living: his four card answers
... 188 more: git log --oneline d358acf0a2..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

