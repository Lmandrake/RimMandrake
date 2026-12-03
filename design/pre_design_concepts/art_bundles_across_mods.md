# Art bundles across mods

- **Name:** Art bundles across mods
- **Kind:** new pipeline
- **Gets:** Art tickets of one kind of work (for example every facing reseat, or every one-plant split) run in one worker context, whatever mod they belong to, so that fewer art runs start for the same pictures.
- **Added:** 2026-12-02
- **From ticket:** none
- **Code:** Art tickets already run as work bundles, grouped by mod (the home `art:mod:<Mod>`); no grouping across mods exists (measured 2026-12-02 from the bundle names in the Conductor log).
- **Last offered:** never
- **His answer:** none yet
- **Went to:** the item `RIMMANDRAKE_EVALUATE_ART_AND_TWEAK_BUNDLE_OPTIONS_SET_THRESHOLDS` (he picked the idea on 2026-12-02, about 7:20 PM PST: "I like it." and "yes for Art, we should have options on how to bundle joint requests for art"); the evaluation page will be `design/specs/2026-12-02-bundle-options/evaluation.md`

## His words

2026-12-02, about 6:55 PM PST, in the Conductor window:

> Question: would it make sense to make Art Bundles as well that all share a single context and get processed together, like we do work bundles? That's worth a quick historical calculation... I sure do see a lot of art workers and installation business on Archmagi right now for just a few images.

## The measurement of 2026-12-02 (the Conductor, from `D:\ClaudeWork\rimmandrake\conductor\log.md`)

The window is 1:23 PM to 6:44 PM PST 2026-12-02: the art runs that ended after his ruling that art runs on its own
schedule. Each figure is MEASURED from the `DETACHED RUN ENDED` and `WORK BUNDLE ... ENDED` lines of the log.

- 11 art runs ended. Together they spent 13.5 million weighted tokens. The median run took 27 minutes and 1.38 million
  weighted tokens.
- The 29 other detached runs that ended since midnight spent 17.3 million weighted tokens together, with a median of 0.4 million.
- 6 art work bundles ended. They held 3, 1, 2, 1, 1 and 2 tickets: 10 tickets in 6 bundles, and 3 of the 6 bundles
  held one ticket.
- The tickets were spread over many mods (WeepingStones, FeverWood, TerminalBiomes, TheRot, ColdStorage and others), so
  a grouping by mod found little to put together.
- Six of the 11 runs were on facing-reseat tickets. Their runs cost 1.53, 0.50, 0.28, 0.40, 1.67 and 0.39 million
  weighted tokens: 4.77 million together. Two of them (1.53 and 1.67) made new front and back views for his pick, so
  they were redraw tries, not moves (`design/specs/2026-12-02-bundle-options/evaluation.md`).
- A run with a small reseat and nothing else cost 0.28 to 0.5 million weighted tokens. That is near the floor of one
  art run: the worker reads the art rules, the art ledger tools and the ticket before it touches a picture.

## What is known against one large context

- A redraw fills a context with pictures and judge rounds. The run that redrew one picture, the Murrin catch
  (`MURRINCATCH_REDRAW_KEPT_BUT_OUTSHONE`), ended at about 217 thousand tokens of context for one ticket (its own report,
  2026-12-02). A restart is not the limit: the window is 1 million and no finished run compacted. The limit is the cost
  of the carried context on every later message (`design/specs/2026-12-02-bundle-options/evaluation.md`).
- What he saw on Archmagi as "a lot of art workers" is in part the art daemon (`artpiped.py -N 5`): five image
  generation jobs of the Codex image tool at one time. Those are picture generators, not Claude workers.

## The Conductor's first reading (an estimate, not a design)

- Group by the kind of art work, across mods, for the mechanical kinds: reseats, rescales, splits, installs and
  waivers. The evaluation of 2026-12-02 measured this against the runs: see
  `design/specs/2026-12-02-bundle-options/evaluation.md`.
- Keep a redraw as one ticket, or a few of one creature, in its own context, because of the pictures.
- The evaluation found about 1% to 2.5% of the day's art tokens saved (ESTIMATE), not one fifth. The larger part of an art run's cost is the work
  on each picture (generation, judging, install), which a shared context does not remove.

## Offers
