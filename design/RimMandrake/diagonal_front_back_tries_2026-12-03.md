# Diagonal front and back views: tries on the long-bodied capped sets (2026-12-03)

Item `RIMMANDRAKE_ENACT_DIAGONAL_FRONT_BACK_WHEN_HEAD_ON_SHRINKS_ANIMAL`, part 3. Owner, 2026-12-02: "If the animal
doesn't lend itself to look at head-on, turning it a little diagonal helps."

## Method

`src/RimMandrake/Utils/art/diagonal_front_back.py` (skill text: `skills/rimworld-sprite-facings/SKILL.md`, section "A
long body turns a little diagonal"):

1. Level the kept side view (east) along its body axis, then turn it by the angle: head down toward the viewer for
   south, up and away for north. That picture is the layout guide.
2. Ask the image tool for an edit with two images: the kept east and the guide.
3. Fit each new view onto the east canvas at the largest size that `facing_scale_lint.truth` passes, for the body plan
   read from the def dump on Archmagi (Iliss: serpent; Klorslug: insect; Blarth: quadruped; CrimsonOpee: insect).

The art_eval runner on SteveDesktop has no def dump. So its own facing-truth step read UNMEASURED for the swimmer
sets, and the lint ran only at the fit step. A judge that did not draw (art_eval `runner.py run --test`, Opus first
pass and GPT second look) decided each round. Nothing was installed.

## Sets tried and sets left out

Tried: the long-bodied sets that stopped after three rounds in `RIMMANDRAKE_REDRAW_FACINGS_FROM_CANON_AND_SHOW_CANON_BESIDE`
and still owe pictures.

Left out:

- The other stopped sets are not long-bodied (Blixus, a crab; PekoPeko, a bird; Fambaa_j). A diagonal view does not
  apply to them.
- 26 of the 42 capped sets "need nothing" on his card of 2026-11-28.
- Four sets go to `RIMMANDRAKE_SHOW_HIM_LAST_FOUR_CAPPED_FACING_SETS_CANON_BESIDE`.

## Verdicts

| set | views tried | rounds | judge verdict of the round shown | shown |
|---|---|---|---|---|
| RM_Iliss | south, north | r1: no lint-passing size (kept east drawn on a slant; fixed by levelling); r2 | **ACCEPT** (`diag_longbody_20261203_b`) | r2 |
| RM_CrimsonOpee | north only (he kept the new south on 2026-11-28) | r1 REGEN (lure crown did not match the side view, `_a`); r2 | **ACCEPT** (`_b`) | r2 |
| RSW_Blarth swimming | south, north | r1: no lint-passing size; r2 REGEN for canon drool strands only (shared with the kept east, `_b`); r3 REGEN (front read as a side view; back skin and size changed, `_c`) | REGEN, canon only | r2 |
| RSW_Klorslug_j | south, north | r1 REGEN (size jump, front not a front, canon, `_a`); r2 REGEN (canon, south girth, `_b`); r3 at angle 24 with a lower body | REGEN, canon only (`_d`): pink skin and dark claws, tall reared arch, no eyes. Each canon miss is shared with his kept red east. | r3 |

The two REGEN sets have no fault left in the front or back views. What remains is a canon gap of the kept side view,
and only the owner may replace a kept picture.

Runs: `infrastructure/state/art_eval/runs/diag_longbody_20261203_{a,b,c,d}/`.

## Pick pictures

One sheet per set, with canon beside the creature, the installed views, and the diagonal try at true size. The sheets
are on Archmagi and SteveDesktop:

- `D:\ClaudeWork\rimmandrake\showings\diagonal_front_back_20261203\01_RM_Iliss_RM_Iliss.png`
- `D:\ClaudeWork\rimmandrake\showings\diagonal_front_back_20261203\02_RM_CrimsonOpee_CrimsonOpee.png`
- `D:\ClaudeWork\rimmandrake\showings\diagonal_front_back_20261203\03_RSW_Blarth_Blarth_Swimming.png`
- `D:\ClaudeWork\rimmandrake\showings\diagonal_front_back_20261203\04_RSW_Klorslug_Klorslug_j.png`

A second judge that did not draw (Opus, 2026-12-03) read each sheet and offers all four. Its notes are polish, not faults: Iliss's back
keeps nearly the kept side view's pose, the blarth's back is a little slimmer than its front, and the k'lor'slug's new
views are about 0.8 of the side view's size. See
`D:\ClaudeWork\rimmandrake\showings\diagonal_front_back_20261203\judge_verdicts.md`.

His pick decides each picture (his act 2 for a kept picture). Install with `art install` only after his pick.

## Open

- K'lor'slug colour: canon is pink with dark claws, and his kept east is red with pale claws. Only he can change the
  kept east.
- The art daemon's diagonal stamp covers only the swimmer module. Serpents and long low walkers get the method through
  `diagonal_front_back.py` and the `facing_regen.py` LONG BODY hint, not through the daemon.

## His picks (2026-12-11, about 9:48 AM PST)

- RM_Iliss. His pick: not taken. "For the Iliss please rotate the south and north diagonal tries to be a bit more rotated south and north, they are mostly horizontal now." A redraw of the two views is owed.
- RM_CrimsonOpee, north. His pick: the diagonal try. "CrimsonOpee approved (new view diagonal try)". Installed.
- RSW_Blarth swimming, south and north. His pick: the diagonal tries. "Blarth Swimming: Approved." Installed.
- RSW_Klorslug_j, south and north. His pick: the diagonal tries. "Klorslug approved." Installed.

## His pick on the Iliss (2026-12-12, about 12:20 AM PST)

- RM_Iliss, south and north. His pick: the diagonal tries of the sheet of 2026-12-03. "New Iliss art: Diagonal Try accepted." Installed. No redraw at a steeper turn existed when he said it; a worker had started one 12 minutes before, on his words of 2026-12-11, and had drawn nothing yet.

## Iliss redraw at a steeper turn (2026-12-12, not installed)

Drawn at 55 degrees (A) and 70 degrees (B) from horizontal, on his words of 2026-12-11. The judge accepts both
(`infrastructure/state/art_eval/runs/iliss_redraw_20261212_{r1,r2}/`). His accept above is later, so no pick is owed.
Sheet, on Archmagi and SteveDesktop, for use only if he asks for more turn:
`D:\ClaudeWork\rimmandrake\showings\iliss_diagonal_redraw_20261212\01_RM_Iliss_A_or_B.png`.
A steep angle makes the fitted body shorter on the square canvas, because `fit` keeps the side view's bottom row.

