A finished artpipe render is not in _artsrc after 14 days: artpiped prunes _artsrc/<job>/ 14 days after a job's manifest (--prune-scratch-days), so a done render that was never installed vanishes from it. Before you call a render waiting, failed or missing, or re-render it, find the picture by its job id in the art ledger (type variant, job -> sha; art backfill artpipe step) and read it from the art store (fauna_drive.stored_png), not from _artsrc.

- A judge that looked only in _artsrc read pruned renders as 'waiting' for a month.
- A census that looks only there reads it FAILED: 32 finished Alpha Biomes replacements were hidden this way, 2026-11-23.
- Filed 2026-11-27 (EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN): the artpipe daemon prunes _artsrc/<job>/ 14 days after a job's manifest (--prune-scratch-days); a done render older than that is no longer on disk. Read it from the art store by its job id (art ledger variant events carry job; art backfill artpipe step), not from _artsrc. 229 of 470 extra-art renders were found only there on 2026-11-27.
item: EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN
home: skills/generating-rimworld-sprites
