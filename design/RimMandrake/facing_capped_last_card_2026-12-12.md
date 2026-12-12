# The last card of the capped facing sets: one pick sheet, with canon beside (2026-12-12)

Item: `RIMMANDRAKE_BUILD_PICK_SHEET_CAPPED_FACING_SETS_CANON_BESIDE` (took over
`RIMMANDRAKE_SHOW_HIM_LAST_FOUR_CAPPED_FACING_SETS_CANON_BESIDE`). Parent: `FACING_CAPPED_REDRAW_STUBBORN_NORTHS`.
Earlier records: `design/RimMandrake/facing_capped_sets_2026-11-26.md` (the 42 sets),
`design/RimMandrake/facing_capped_sets_review_2026-11-28.md` (the recommendation for each set).

## Which sets never reached him

On 2026-11-28 the owner answered a first card of three sets and then two cards of four ("12 more sets need you, in
three cards of four"). The third card of four was never shown. Its sets are the ones the review of 2026-11-28 sends
to him that no card carried: 09 RM_Iliss, 29 RSW_Fambaa__Fambaa_j, 34 RSW_Klorslug__Klorslug_j and 36
RSW_PekoPeko__PekoPeko_m_ns. Set 28 RSW_Falumpaset is not one of them: its front and back views are not kept, so
replacing them is agent work.

## Which still need him, against the art of 2026-12-12

| set | state of the art on 2026-12-12 | still needs him |
|---|---|---|
| 09 RM_Iliss | He saw the diagonal front and back tries on the sheet of 2026-12-03 and ordered them turned further on 2026-12-11 (`design/RimMandrake/diagonal_front_back_tries_2026-12-03.md`, His picks). The redraw is owed by `RIMMANDRAKE_QUEUE_THE_ILISS_SOUTH_AND_NORTH_REDRAW_IN_THE`. | no (answered) |
| 34 RSW_Klorslug_j | He approved the diagonal front and back views on 2026-12-11; installed at dfe9272ce8. | no (answered) |
| 36 RSW_PekoPeko_m | He accepted the whole canon redraw on 2026-12-06 ("PekoPeko round2 superior, accept"); installed at 34fe4d8194. | no (answered) |
| 29 RSW_Fambaa_j | Unchanged since 2026-11-01. `art.py status swanimals/Fambaa/Fambaa_j`: all three views PROTECTED (kept). | **yes** |

## The judge, and the sheet

Four whole-set redraws of the young fambaa exist: the round-3 redraw of the facing batch (2026-11-05) and the three
canon rounds of `RIMMANDRAKE_REDRAW_FACINGS_FROM_CANON_AND_SHOW_CANON_BESIDE` (runs `rfc_canon_r1..r3`). A fresh Opus
judge that drew none of them read them against `design/RimMandrake/art_judge_brief.md`, the canon folder
`design/RimStarWars/canon_references/fambaa/` and the adult fambaa that the game ships:

- Offered: canon round 2, whole (one young fambaa from every side, canon lower tusks and yellow eyes, one size and
  colour; polish only). Also offered: the open-mouth front view of canon round 1, in place of round 2's front.
- Cut: the batch round 3 (an invented leafy crest in every view, a back view narrower than the front); canon round
  1's back view (far too narrow); canon round 3's back view (pink and red tail and feet that no other view has).
- His kept set, for context: a flat cartoon with a black outline (brief B1, B1a), no pebbled hide or tusks (canon),
  and a back view about twice as tall as the side and front views.

A second fresh Opus run read the finished sheet (canon beside, every statement true, every offered picture fit,
the choice clear, nothing broken) and answered SERVE.

The sheet, on Archmagi and SteveDesktop:
`D:\ClaudeWork\rimmandrake\showings\RIMMANDRAKE_BUILD_PICK_SHEET_CAPPED_FACING_SETS_CANON_BESIDE\29_RSW_Fambaa__Fambaa_j.png`.
Beside it: `files\` (the offered PNGs and `SHA256SUMS.txt`), `spec.json`, `judge_verdicts_candidates.md`,
`sheet_review.md`.

His choices: keep his three pictures; take the new set; or take the new set with the open-mouth front view. A
choice that replaces a kept picture is his act 2. Serving the sheet is the Conductor's act. After his pick, install
with `art install` and `--owner-said` (his words) or `--by-card`; the swimming young fambaa
(`Fambaa_j_Swimming`, also cartoon and kept) is not changed by any choice on this sheet.

## The true count of the 42 capped sets with a kept picture

- 26 need nothing from him (his card of 2026-11-28 left them as installed).
- 11 he answered by card on 2026-11-28.
- 3 he answered later: RSW_PekoPeko_m (2026-12-06), RSW_Klorslug_j and RM_Iliss (2026-12-11).
- 1 holds no kept front or back view: RSW_Falumpaset (agent work; its back view was redrawn on 2026-12-04).
- 1 waits for his pick on the sheet above: RSW_Fambaa_j.
