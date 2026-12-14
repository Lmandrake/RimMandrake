# Work bundle WB-cause-RIMMANDRAKE-FIX-EXPLOSIVEKNOCKBACK-WALK-LOOK-FAULTS-BEFORE-HIS-20261214-071641 (cause:RIMMANDRAKE_FIX_EXPLOSIVEKNOCKBACK_WALK_LOOK_FAULTS_BEFORE_HIS)

## Members
- `RIMMANDRAKE_RECORD_KNOCKBACK_WALK_LOOK_JUDGE_ERRORS_ARRIVAL_TWO`: class REAL. The four judge errors of walk_look_arrival_2.json would recur at the next look and hold the walk NOT READY. Claimed c2bac23796; split 0e8211742b.

## Outcome (2026-12-13)
- Facts verified: no XML under src/RimMandrake touches Shell_AntigrainWarhead; ExplosiveKnockback throws pawns with vanilla PawnFlyer (no draw patch), and vanilla PawnFlyer.DrawAt draws no label; vanilla PawnRenderer.DrawShadowInternal draws the pawn shadow; station 7's freshly spawned colonist casts the same shadow (tile viewed).
- Fix 4d6908ff99: walk_look.py BRIEF names the base game's pawn shadow, touching labels and no label in flight as never a fault (selftest_walk_look.py red, then green; boundary promise the-brief-exempts-base-game-pawn-draws); EK walk_stage.json stations 1 and 3 name both shells as base-game items in base-game pictures.
- Reading: re-judge of arrival-2 stations 3, 5, 6 and 7 with the new brief (/mnt/d/ClaudeWork/scratch/ekjudge/rejudge.log): faults 7, 10, 11, 12 and 13 did not recur. Station 7 spacing came up again; the steward fixed it on the new build (0dd86dd834). Station 5 flyer body over head and a mark on Lang are vanilla PawnFlyer/pawn draws on old-build captures; the next real look on the new build judges them.
- Sealed fresh read: 4d6908ff99 (Codex); one older test gap that the reader repaired in d330a0e2e8.
