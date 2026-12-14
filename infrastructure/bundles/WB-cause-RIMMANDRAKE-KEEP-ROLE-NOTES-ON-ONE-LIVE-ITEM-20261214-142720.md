# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-142720

Unit: the nightly reds of 2026-12-14 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM). Seat BENCH, SteveDesktop clone /home/mandrake/rmbig/runs/clones/SELFTEST_FIX_FIRE_START_MARK_FOUND_CUMF.det, unit rm-detached-bench-selftest-fix-fire-start-mark-found-cumf-1797258465.

## Members

| ticket | class | evidence | state |
|---|---|---|---|
| SELFTEST_FIX_FIRE_START_MARK_FOUND_CUMF | REAL (stale test) | 1f09f4e22a redrew the fire-start mark as a scorched ember ring and rewrote the station text; the test still asked for "orange ring" + "flame" and "west end". RED at 9b7129d041, GREEN at 5e30517d1c; a planted text without look or place words reads red. Fresh reader repaired a test gap (ActorLabel stubbed) at 37222cea73 | FIXED at 5e30517d1c; dated wait to 2026-12-15T14:00Z for the nightly to read the alarm clear, then close --ring-class true-reading |
| SELFTEST_FIX_EXPLOSIVEKNOCKBACK_NINE_COUNTING_SCENES_EJVN | REAL (stale fakes) | 82b8c89b75 added the he_mid/he_far/he_none lanes and Ignition soot rows to scene_blast_show.py; four hand-copied fake drivers knew none. This run built the same fix, but a red_dispatch fixer landed it first at 0710cad926; this run's copy was dropped unlanded | CLOSED by rm-detached-bench-selftest-fix-explosiveknockback-nine-cou-1797259659 at 0710cad926 |
| SELFTEST_FIX_MODERN_BRIDGE_ART_GOTO | REAL | the 2026-12-13 winch redraw (76a20926d1) drew the Modern winch east and peg in a blue-grey that the pipe-blue check reads as pipe blue. A red_dispatch fixer held it; this run refused files-held and handed over its measured chroma-floor option as a note (b7114331c6) | CLOSED by rm-detached-bench-selftest-fix-modern-bridge-art-goto-1797259051 at bc6371a8da |
| SELFTEST_FIX_FLOWWORKS_DRAWBRIDGE_FRAME_ARUL | REAL | a47fc1e7d5 bound Steel_Industrial/east's line attachment in the game, not in the art preview or the test. A red_dispatch fixer landed the same fix at 527a1ffb68; GREEN on the tip in this run | that run's dated wait to 2026-12-15T08:00Z, then close at 527a1ffb68 |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_28BA2C72 | ALREADY FIXED (333bd3e22e) | 741694b0c1 was ejected (902ff36df3) and re-landed with repaired tests at 333bd3e22e; selftest_weekly_reds.py and selftest_test_budgets.py rc=0 at 9b7129d041 | dated wait to 2026-12-15T14:00Z: the close's live line needs a nightly reading newer than 333bd3e22e |
| RIMMANDRAKE_FIX_NIGHTLY_DOOR_C741694B0C155 | ALREADY FIXED (333bd3e22e) | the same two checks, same reading | dated wait to 2026-12-15T14:00Z, same live line |

## Groups done

- Fire-start text test: landed 5e30517d1c; fresh read sealed, its repair 37222cea73.
- Fault with no ticket, fixed: red_dispatch.py launched a second fixer on a member of a live work bundle (the bundle claims only its lead). Three such fixers ran beside this bundle (ARUL, GOTO, EJVN). red_dispatch now reads its machine's bundle store (row `bundle`; an unreadable store reads `blind`); boundary promises added on design/specs/2026-11-28-red-dispatch-rerun-and-live-build/boundary.md. Landed 1ce422b069; fresh read sealed, its repair 41ecb29e23. A dry tick on Archmagi read CUMF as `bundle`.

## Outcome

Every member has an outcome. Close commands for the waiting members are in their wait reasons.
