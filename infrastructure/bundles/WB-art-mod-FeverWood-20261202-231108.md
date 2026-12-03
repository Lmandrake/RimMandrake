# WB-art-mod-FeverWood-20261202-231108

One member, one group. State: done.

| ticket | class | outcome | commits |
|---|---|---|---|
| RIMMANDRAKE_ENLARGE_BRATHEK_NORTH_DRAWN_SMALLER_THAN_FRONT | REAL | north enlarged x1.16 about its ground point (painted area 74% -> 101% of south; ground row 185 kept); blind rm-judge passed x1.12/x1.16/x1.20 and picked x1.16; installed through art install (per-ruling: his note on the item) | 2d1ea38b523 (art), 24d1747d840 (lint fix), 078b22fe4b6 (polish), f7b8f41cdc8 (fresh reader's test-gap repair) |

- Why facing_scale_lint read ok: it judges S and N HEIGHT against east, and the N:S HEIGHT ratio. The N:S WIDTH ratio
  was read only inside a planned rescale, never as a flag. Brathek: heights in band (S/E 1.13, N/E 1.00), N:S width 0.74.
- The lint fix: N:S width outside vanilla's whole envelope (0.80-1.29; 0 of 127 vanilla animals) flags the narrower
  view when S and N are drawn from the same view; its fix widens it to vanilla's 2.5..97.5 band, height-guarded.
- What it exposed: `facing_scale_lint.py gate --repo` went 24 -> 176 open; 153 rows on N:S width alone. Filed as
  RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT (owner-act: kept pictures).
- Strip for the Conductor (east, south, north before, north after): D:\ClaudeWork\scratch\brathek\strip_for_owner.png.
  Judge record: D:\ClaudeWork\scratch\brathek\judge_verdict.md.
- No live pass: art only; the installed texture is not yet deployed to a game (the next deploy of FeverWood ships it).
