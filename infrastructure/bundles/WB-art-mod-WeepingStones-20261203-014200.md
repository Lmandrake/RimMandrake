# WB-art-mod-WeepingStones-20261203-014200

Unit: art:mod:WeepingStones. Seat BENCH. Clone MURRINCATCH_REDRAW_KEPT_BUT_OUTSHONE.det (SteveDesktop).

| member | class | outcome |
|---|---|---|
| MURRINCATCH_REDRAW_KEPT_BUT_OUTSHONE | REAL: kept catch (silver perch heap 94ddb6a0) is not the settled murrin (blue-orange twin comb-fin, south/north kept 2026-12-02) | redrawn: judge REGEN on kept 94ddb6a0 (run murrincatch_kept_20261202: CATCH_WRONG +6), redraw r1 b9104858 ACCEPT (run murrincatch_redraw_20261202, GPT strong_accept), installed --by-card; descriptions fixed at 086f0e1b |

Route: art-eval kept-art redraw exception (owner card 2026-10-23 "Yes, but show me after"), per the Conductor note of 2026-11-02.
Red run: list_shape holds rc=1 (both parts unmet) before any change.
Plan: (1) descriptions say twin comb-fins (./tweak); (2) art-eval judges the kept catch vs living murrin;
(3) redraw from the murrin's kept pictures via the Codex image door (no artpipe on SteveDesktop);
(4) art-eval judges the redraw; ACCEPT -> art.py install --by-card; shadow sheet.
Scratch: /mnt/d/ClaudeWork/scratch/wb_murrincatch/

Done so far: descriptions 086f0e1b; kept judged REGEN; redraw drawn by the Codex image door from the murrin's east+south,
placed on 256x256 like the sibling catches (236 px span); ACCEPT; art.py install --by-card (live event dfec2357c9c448269c8e,
ruling 4877abee8bb65670b5aa); selftest_weepingstones_followups.py repinned to the redraw with the ledger chain
(red on the kept picture and on a foreign picture, green on the redraw).
Green run: list_shape holds rc=0.
Left: the shadow sheet (shadow.py build murrincatch_redraw_20261202) needs the def dump and vanilla textures that
only Archmagi has; filed as RIMMANDRAKE_SHOW_MURRINCATCH_SWAP_SHEET_ON_ARCHMAGI.
Closed at 563e164d (remainder named). Fresh reader: TEST GAP in source_of, repaired by the reader at 2e107665.
Live pass: texture and description text only; no in-game check reads them; not deployed (rides the next Biomes deploy).
Offline model: art only, no decision logic, so no generator.
